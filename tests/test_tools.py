"""The PC app fetches ffmpeg and deno at the first conversion (y2conv/tools.py). No network: answers are made here."""

from __future__ import annotations

import hashlib
import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from y2conv import core, jobs, tools


def packed(files: dict[str, bytes]) -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as out:
        for name, body in files.items():
            out.writestr(name, body)
    return data.getvalue()


FFMPEG = packed(
    {"ffmpeg-master/bin/ffmpeg.exe": b"ff", "ffmpeg-master/bin/ffprobe.exe": b"fp", "ffmpeg-master/LICENSE": b"l"}
)
DENO = packed({"deno.exe": b"deno"})


class Answer:
    def __init__(self, url: str, body: bytes):
        self.url, self.body, self.headers = url, io.BytesIO(body), {"Content-Length": str(len(body))}

    def geturl(self):
        return self.url

    def read(self, size=-1):
        return self.body.read(size)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def web(answers: dict[str, bytes]):
    def urlopen(request, timeout=None):
        url = request.full_url
        if url not in answers:
            raise OSError(f"no answer for {url}")
        return Answer(url, answers[url])

    return mock.patch.object(tools.urllib.request, "urlopen", side_effect=urlopen)


def good() -> dict[str, bytes]:
    ffmpeg, ffmpeg_sums, _ = tools.SOURCES["ffmpeg"]
    deno, deno_sums, _ = tools.SOURCES["deno"]
    return {
        ffmpeg: FFMPEG,
        ffmpeg_sums: (
            f"{'0' * 64}  ffmpeg-master-latest-win64-gpl-shared.zip\n"
            f"{hashlib.sha256(FFMPEG).hexdigest()}  ffmpeg-master-latest-win64-gpl.zip\n"
        ).encode(),
        deno: DENO,
        # Deno publishes PowerShell's Get-FileHash table, the hash in capitals
        deno_sums: f"\nAlgorithm : SHA256\nHash      : {hashlib.sha256(DENO).hexdigest().upper()}\nPath : x\n".encode(),
    }


class OnWindows(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        for patch in (
            mock.patch.dict(os.environ, {tools.ENV: str(self.base)}),
            mock.patch.object(tools.sys, "platform", "win32"),
            mock.patch.object(tools.platform, "machine", return_value="AMD64"),
        ):
            patch.start()
            self.addCleanup(patch.stop)


class ToolsTests(OnWindows):
    def test_fetched_checked_and_placed(self):
        seen = []
        with web(good()):
            tools.ensure(progress=seen.append)
        self.assertEqual((self.base / "ffmpeg" / "ffprobe.exe").read_bytes(), b"fp")
        self.assertEqual((self.base / "deno" / "deno.exe").read_bytes(), b"deno")
        self.assertFalse((self.base / "ffmpeg" / "LICENSE").exists())
        self.assertEqual(tools.missing(), [])
        self.assertEqual(seen[-1], 1.0)
        self.assertEqual(core.ffmpeg_folder(), str(self.base / "ffmpeg"))
        self.assertEqual(core._base_opts()["js_runtimes"], {"deno": {"path": str(self.base / "deno" / "deno.exe")}})

    def test_a_different_file_is_not_placed(self):
        answers = good()
        answers[tools.SOURCES["deno"][0]] = packed({"deno.exe": b"something else"})
        with web(answers), self.assertRaises(tools.ToolError):
            tools.ensure(("deno",))
        self.assertIsNone(tools.place("deno"))
        self.assertEqual([item.name for item in self.base.iterdir()], [])  # no half-unpacked folder left

    def test_offline(self):
        with web({}), self.assertRaises(tools.ToolError):
            tools.ensure(("ffmpeg",))
        self.assertEqual(tools.missing(), ["ffmpeg", "deno"])

    def test_once_there_nothing_is_fetched(self):
        with web(good()):
            tools.ensure()
        with web({}):
            tools.ensure()  # would fail if it asked again


class ElsewhereTests(unittest.TestCase):
    def test_nothing_is_fetched_off_the_pc_app(self):
        with mock.patch.dict(os.environ, {tools.ENV: ""}):
            self.assertIsNone(tools.folder())
            self.assertEqual(tools.missing(), [])
            self.assertNotIn("js_runtimes", core._base_opts())


class JobTests(OnWindows):
    def test_the_job_says_it_prepares_then_converts(self):
        states = []

        def convert(url, kind, outdir, progress=None, **options):
            states.append(job.status)
            return Path(outdir) / "a.mp3"

        queue = jobs.Jobs(self.base / "work", convert=convert)
        job = jobs.Job(id="a" * 32, url="https://youtu.be/aaaaaaaaaaa", kind="mp3", client="c")
        fetch = tools.fetch

        def fetching(name, progress=None):
            states.append(job.status)
            return fetch(name, progress)

        with web(good()), mock.patch.object(tools, "fetch", side_effect=fetching):
            queue._run(job, jobs.Limits(), {})
        self.assertEqual(states, ["preparing", "preparing", "downloading"])
        self.assertEqual(job.status, "done")

    def test_tools_that_cannot_be_fetched(self):
        queue = jobs.Jobs(self.base / "work", convert=mock.Mock())
        job = jobs.Job(id="b" * 32, url="https://youtu.be/aaaaaaaaaaa", kind="mp3", client="c")
        with web({}):
            queue._run(job, jobs.Limits(), {})
        self.assertEqual((job.status, job.error), ("error", "tools"))
        with web({}), self.assertRaises(core.ConvertError) as caught:
            queue.info("https://youtu.be/aaaaaaaaaaa", "c", owner=True)
        self.assertEqual(caught.exception.code, "tools")


if __name__ == "__main__":
    unittest.main()
