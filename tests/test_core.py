from __future__ import annotations

import json
import shutil
import subprocess
import sys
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

    def test_pasted_text_becomes_a_url(self):
        watch = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        for text, want in (
            ("dQw4w9WgXcQ", watch),
            ("youtube.com/watch?v=dQw4w9WgXcQ", "https://youtube.com/watch?v=dQw4w9WgXcQ"),
            ("Never Gonna Give You Up https://youtu.be/dQw4w9WgXcQ?si=abc", "https://youtu.be/dQw4w9WgXcQ?si=abc"),
            ("「https://www.youtube.com/shorts/abcdefghijk」", "https://www.youtube.com/shorts/abcdefghijk"),
            ("https://evil.com/youtube.com/x", ""),
            ("nothing here", ""),
            ("", ""),
        ):
            self.assertEqual(core.normalize_url(text), want, text)

    def test_video_id_of(self):
        for url in (
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10",
            "https://youtu.be/dQw4w9WgXcQ",
            "https://www.youtube.com/shorts/dQw4w9WgXcQ",
            "https://www.youtube.com/live/dQw4w9WgXcQ?si=x",
        ):
            self.assertEqual(core.video_id_of(url), "dQw4w9WgXcQ", url)
        self.assertEqual(core.video_id_of("https://www.youtube.com/watch?v=short"), "")

    def test_sizes(self):
        formats = [
            {"ext": "m4a", "acodec": "mp4a", "vcodec": "none", "filesize": 3_000_000},
            {"ext": "webm", "acodec": "opus", "vcodec": "none", "filesize": 3_500_000},
            {"height": 1080, "vcodec": "avc1", "acodec": "none", "filesize": 40_000_000},
            {"height": 1080, "vcodec": "vp9", "acodec": "none", "filesize_approx": 30_000_000},
            {"height": 720, "vcodec": "avc1", "acodec": "none", "tbr": 1000},
            {"height": 360, "vcodec": "avc1", "acodec": "mp4a", "filesize": 9_000_000},
            {"height": 240, "vcodec": "avc1", "acodec": "none"},
        ]
        audio, sizes = core.estimate_sizes(formats, 200)
        self.assertEqual(audio, 3_000_000)
        self.assertEqual(sizes, {1080: 43_000_000, 720: 28_000_000, 360: 9_000_000})
        self.assertEqual(list(sizes), [1080, 720, 360])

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

    def test_tags_and_a_square_cover_for_audio(self):
        o = core.build_opts("mp3", self.folder, split_artist=True, square_cover=True)
        keys = [p["key"] for p in o["postprocessors"]]
        self.assertLess(keys.index("MetadataParser"), keys.index("FFmpegMetadata"))
        self.assertEqual(o["postprocessors"][keys.index("MetadataParser")]["when"], "post_process")
        self.assertIn("crop=", " ".join(o["postprocessor_args"]["thumbnailsconvertor+ffmpeg_o"]))
        video = core.build_opts("mp4", self.folder, split_artist=True, square_cover=True)
        self.assertNotIn("MetadataParser", [p["key"] for p in video["postprocessors"]])
        self.assertNotIn("postprocessor_args", video)
        import re

        found = re.match(core.ARTIST_TITLE, "YOASOBI – アイドル (Official Video)")
        self.assertEqual((found["artist"], found["title"]), ("YOASOBI", "アイドル (Official Video)"))
        self.assertIsNone(re.match(core.ARTIST_TITLE, "Song-Title"))

    def test_mp4_height_and_compat(self):
        o = core.build_opts("mp4", self.folder, max_height=1080)
        self.assertIn("[height<=1080]", o["format"])
        self.assertEqual(o["merge_output_format"], "mp4")
        self.assertIn("[vcodec^=avc]", core.build_opts("mp4", self.folder, max_height=1080, compat=True)["format"])

    def test_no_limits_but_never_a_live_stream(self):
        o = core.build_opts("mp3", self.folder)
        self.assertNotIn("max_filesize", o)
        self.assertIsNone(o["match_filter"]({"duration": 99999, "is_live": False}))
        self.assertIsNotNone(o["match_filter"]({"duration": 10, "is_live": True}))

    def test_the_sound_of_an_mp3(self):
        """声（モノラル）、音量をそろえる、フェード: ブラウザーの中の変換と同じ指定。"""
        o = core.build_opts("mp3", self.folder, bitrate=64, mono=True)
        self.assertEqual(o["postprocessor_args"]["extractaudio+ffmpeg_o"], ["-ac", "1"])
        o = core.build_opts("mp3", self.folder, bitrate=192, level=True, fade=30.0, square_cover=True)
        said = o["postprocessor_args"]["extractaudio+ffmpeg_o"]
        self.assertEqual(said[:1] + said[2:], ["-af", "-ar", "44100"])
        self.assertIn("loudnorm=I=-14", said[1])
        self.assertIn("afade=t=out:st=28.000:d=2.0", said[1])
        self.assertIn("thumbnailsconvertor+ffmpeg_o", o["postprocessor_args"])
        # 短すぎる音はフェードしない。長さがわからないときも
        for length in (2.0, None):
            self.assertNotIn("postprocessor_args", core.build_opts("mp3", self.folder, fade=length))

    def test_m4a_keeps_the_audio(self):
        o = core.build_opts("m4a", self.folder)
        self.assertTrue(o["format"].startswith("bestaudio[ext=m4a]"))
        extract = next(p for p in o["postprocessors"] if p["key"] == "FFmpegExtractAudio")
        self.assertEqual(extract["preferredcodec"], "m4a")
        self.assertNotIn("preferredquality", extract)

    def test_section(self):
        o = core.build_opts("mp3", self.folder, section=(600.0, 630.0))
        ranges = list(o["download_ranges"]({}, None))
        self.assertEqual([(r["start_time"], r["end_time"]) for r in ranges], [(600.0, 630.0)])
        with self.assertRaises(core.ConvertError):
            core.build_opts("mp3", self.folder, section=(30.0, 10.0))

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

    def test_m4a(self):
        out = core.convert(self.media.url, "m4a", self.folder)
        self.assertEqual(out.suffix, ".m4a")
        audio = [s for s in probe(out)["streams"] if s["codec_type"] == "audio"][0]
        self.assertEqual(audio["codec_name"], "aac")

    def test_section_is_cut(self):
        out = core.convert(self.media.url, "mp3", self.folder, section=(1.0, 3.0))
        self.assertAlmostEqual(float(probe(out)["format"]["duration"]), 2.0, delta=0.5)

    def test_a_title_of_ones_own_and_the_sound(self):
        out = core.convert(
            self.media.url,
            "mp3",
            self.folder,
            bitrate=64,
            mono=True,
            level=True,
            fade=3.0,
            title="100% 自作",
            artist="だれか",
        )
        found = probe(out)
        audio = [s for s in found["streams"] if s["codec_type"] == "audio"][0]
        self.assertEqual((audio["channels"], int(audio["bit_rate"])), (1, 64000))
        self.assertEqual((found["format"]["tags"]["title"], found["format"]["tags"]["artist"]), ("100% 自作", "だれか"))

    def test_error_is_clean(self):
        with self.assertRaises(core.ConvertError) as caught:
            core.convert("http://127.0.0.1:9/nothing.mp4", "mp3", self.folder)
        self.assertIn(caught.exception.code, ("network", "other", "not_found"))


class Startup(unittest.TestCase):
    def test_the_site_starts_without_yt_dlp_and_reads_it_when_a_video_is_looked_up(self):
        # 0.6 秒・数十 MB の読み込みは、変換しない公開サーバーと PC アプリの起動に要らない
        code = "import sys, y2conv.web; print('yt_dlp' in sys.modules)"
        started = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
        self.assertEqual(started.stdout.strip(), "False")
        self.assertTrue(hasattr(core._yt_dlp(), "YoutubeDL"))
