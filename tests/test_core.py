from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.support import MediaServer, needs_ffmpeg
from y2conv import core


class Urls(unittest.TestCase):
    def test_youtube_urls_accepted(self):
        for url in (
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtu.be/dQw4w9WgXcQ",
            "https://m.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://www.youtube.com/shorts/abcdefghijk",
            "  https://youtube.com/watch?v=dQw4w9WgXcQ  ",
        ):
            self.assertTrue(core.is_youtube_url(url), url)

    def test_other_urls_rejected(self):
        for url in (
            "",
            "not a url",
            "ftp://youtube.com/x",
            "https://evil.com/youtube.com",
            "https://youtube.com.evil.com/watch?v=x",
            "file:///etc/passwd",
            "http://[::1",
        ):
            self.assertFalse(core.is_youtube_url(url), url)

    def test_thumbnail_only_from_youtube(self):
        self.assertEqual(
            core.thumbnail_for("dQw4w9WgXcQ", "https://i.ytimg.com/vi_webp/dQw4w9WgXcQ/maxresdefault.webp"),
            "https://i.ytimg.com/vi/dQw4w9WgXcQ/mqdefault.jpg",
        )
        self.assertIsNone(core.thumbnail_for("sample", "http://127.0.0.1/x.jpg"))
        self.assertIsNone(core.thumbnail_for("dQw4w9WgXcQ", None))


class Options(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)

    def test_mp3(self):
        o = core.build_opts("mp3", self.folder, bitrate=320)
        self.assertEqual(o["format"], "bestaudio/best")
        extract = next(p for p in o["postprocessors"] if p["key"] == "FFmpegExtractAudio")
        self.assertEqual((extract["preferredcodec"], extract["preferredquality"]), ("mp3", "320"))
        self.assertTrue(o["noplaylist"])

    def test_mp4_height_and_compat(self):
        o = core.build_opts("mp4", self.folder, max_height=1080)
        self.assertIn("[height<=1080]", o["format"])
        self.assertEqual(o["merge_output_format"], "mp4")
        self.assertIn("[vcodec^=avc]", core.build_opts("mp4", self.folder, max_height=1080, compat=True)["format"])

    def test_limits(self):
        o = core.build_opts("mp3", self.folder, max_seconds=1200, max_bytes=10)
        self.assertEqual(o["max_filesize"], 10)
        self.assertIsNone(o["match_filter"]({"duration": 1200, "is_live": False}))
        self.assertIsNotNone(o["match_filter"]({"duration": 1201, "is_live": False}))
        self.assertIsNotNone(o["match_filter"]({"duration": 10, "is_live": True}))
        self.assertIsNone(core.build_opts("mp3", self.folder)["match_filter"]({"duration": 99999}))

    def test_bad_options(self):
        for kind, extra in (("wav", {}), ("mp3", {"bitrate": 999}), ("mp4", {"max_height": 1000})):
            with self.assertRaises(core.ConvertError) as caught:
                core.build_opts(kind, self.folder, **extra)
            self.assertEqual(caught.exception.code, "bad_option")

    def test_causes(self):
        for said, code in (
            ("ERROR: [youtube] x: Sign in to confirm you’re not a bot", "bot"),
            ("ERROR: [youtube] x: Private video. Sign in if you've been granted access", "private"),
            ("ERROR: [youtube] x: Sign in to confirm your age", "age"),
            ("ERROR: [youtube] x: Video unavailable", "unavailable"),
            ("ERROR: Unsupported URL: https://www.youtube.com/", "not_found"),
            ("ERROR: something new", "other"),
        ):
            self.assertEqual(core.cause(Exception(said)), code, said)


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return json.loads(out)


@needs_ffmpeg
class Convert(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.media = MediaServer()

    @classmethod
    def tearDownClass(cls):
        cls.media.close()

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, True)

    def test_info(self):
        info = core.fetch_info(self.media.url)
        self.assertEqual(info.title, "sample")
        self.assertIsNone(info.thumbnail)

    def test_mp3_320(self):
        events = []
        out = core.convert(self.media.url, "mp3", self.folder, bitrate=320, progress=events.append)
        self.assertEqual(out.suffix, ".mp3")
        audio = [s for s in probe(out)["streams"] if s["codec_type"] == "audio"][0]
        self.assertEqual(audio["codec_name"], "mp3")
        self.assertEqual(int(audio["bit_rate"]), 320000)
        self.assertTrue(any(e["stage"] == "convert" for e in events))

    def test_mp4(self):
        out = core.convert(self.media.url, "mp4", self.folder)
        self.assertEqual(out.suffix, ".mp4")
        streams = probe(out)["streams"]
        self.assertLessEqual({"video", "audio"}, {s["codec_type"] for s in streams})
        self.assertEqual([s for s in streams if s["codec_type"] == "video"][0]["height"], 720)

    def test_too_big_for_a_visitor(self):
        with self.assertRaises(core.ConvertError) as caught:
            core.convert(self.media.url, "mp4", self.folder, max_bytes=1000)
        self.assertEqual(caught.exception.code, "too_long")

    def test_error_is_clean(self):
        with self.assertRaises(core.ConvertError) as caught:
            core.convert("http://127.0.0.1:9/nothing.mp4", "mp3", self.folder)
        self.assertIn(caught.exception.code, ("network", "other", "not_found"))
