from __future__ import annotations

import shutil
import tempfile
import time
import unittest
from pathlib import Path

from y2conv import core, jobs


class Jobs(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, True)

    def test_leftovers_from_the_last_run_go_but_nothing_else(self):
        (self.work / ("a" * 32)).mkdir()
        (self.work / "keep").mkdir()
        jobs.Jobs(self.work, convert=None, fetch=None)
        self.assertEqual([item.name for item in self.work.iterdir()], ["keep"])

    def test_order(self):
        def slow(url, kind, folder, progress=None, **options):
            time.sleep(0.2)
            raise core.ConvertError("other")

        runner = jobs.Jobs(self.work, convert=slow, fetch=None)
        made = [runner.start("u", "mp3") for _ in range(4)]
        self.assertEqual(runner.ahead(made[-1]), len(made) - 1)

    def test_stopping(self):
        """A running conversion ends at its next word about its progress, a waiting one at once; neither is told
        about (on_done), and nothing of them stays on the disk."""
        told = []

        def endless(url, kind, folder, progress=None, **options):
            folder.mkdir(parents=True)
            (folder / "a.part").write_bytes(b"1")
            while True:
                progress({"stage": "download", "percent": 1.0})
                time.sleep(0.01)

        runner = jobs.Jobs(self.work, convert=endless, fetch=None, on_done=told.append)
        running, waiting = runner.start("u", "mp3"), runner.start("v", "mp3")
        for _ in range(100):
            if running.status == "downloading" and (self.work / running.id).exists():
                break
            time.sleep(0.01)
        self.assertEqual([job.id for job in runner.active()], [running.id, waiting.id])
        self.assertTrue(runner.stop(waiting.id))
        self.assertEqual((waiting.status, waiting.error), ("error", "stopped"))
        self.assertTrue(runner.stop(running.id))
        self.assertEqual(runner.active(), [])
        for _ in range(200):
            if running.finished:
                break
            time.sleep(0.01)
        self.assertEqual((running.status, running.error), ("error", "stopped"))
        self.assertFalse(runner.stop(running.id))  # over already
        self.assertFalse(runner.stop("f" * 32))
        runner._pool.shutdown(wait=True)
        self.assertFalse((self.work / running.id).exists())
        self.assertEqual(told, [])

    def test_ffmpeg_is_stopped_too(self):
        """A long re-encoding says nothing until it is over: its process is ended."""
        import sys

        from yt_dlp.postprocessor import ffmpeg

        core._yt_dlp()
        code = [sys.executable, "-c", "import time; print('on', flush=True); time.sleep(30)"]
        asked = iter((False, True))
        core.STOP.asked = lambda: next(asked)
        self.addCleanup(setattr, core.STOP, "asked", None)
        began = time.time()
        with self.assertRaises(core.ConvertError) as stopped:
            ffmpeg.Popen.run(code, text=True, stdout=-1, stderr=-1, stdin=-1)
        self.assertEqual(stopped.exception.code, "stopped")
        self.assertLess(time.time() - began, 10)
        core.STOP.asked = lambda: False
        out, err, code = ffmpeg.Popen.run(
            [sys.executable, "-c", "print('x' * 200000)"], text=True, stdout=-1, stderr=-1, stdin=-1
        )
        self.assertEqual((len(out.strip()), err, code), (200000, "", 0))

    def test_old_files_are_deleted(self):
        def done(url, kind, folder, progress=None, **options):
            folder.mkdir(parents=True)
            (folder / "a.mp3").write_bytes(b"1")
            return folder / "a.mp3"

        runner = jobs.Jobs(self.work, convert=done, fetch=None)
        job = runner.start("u", "mp3")
        for _ in range(100):
            if job.status == "done":
                break
            time.sleep(0.01)
        job.finished -= jobs.FILE_TTL + 1
        runner.cleanup()
        self.assertIsNone(runner.get(job.id))
        self.assertFalse((self.work / job.id).exists())
