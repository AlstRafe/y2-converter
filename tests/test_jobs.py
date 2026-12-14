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

    def test_queue_full_and_order(self):
        def slow(url, kind, folder, progress=None, **options):
            time.sleep(0.2)
            raise core.ConvertError("other")

        runner = jobs.Jobs(self.work, convert=slow, fetch=None)
        made = [runner.start("u", "mp3", f"c{n}", jobs.VISITOR) for n in range(jobs.QUEUE + jobs.WORKERS)]
        with self.assertRaises(jobs.Busy) as caught:
            runner.start("u", "mp3", "late", jobs.VISITOR)
        self.assertEqual(caught.exception.code, "queue_full")
        self.assertEqual(runner.ahead(made[-1]), len(made) - 1)
        runner.start("u", "mp3", "owner", jobs.OWNER)  # the owner always gets in

    def test_old_files_are_deleted(self):
        def done(url, kind, folder, progress=None, **options):
            folder.mkdir(parents=True)
            (folder / "a.mp3").write_bytes(b"1")
            return folder / "a.mp3"

        runner = jobs.Jobs(self.work, convert=done, fetch=None)
        job = runner.start("u", "mp3", "c", jobs.OWNER)
        for _ in range(100):
            if job.status == "done":
                break
            time.sleep(0.01)
        job.finished -= jobs.FILE_TTL + 1
        runner.cleanup()
        self.assertIsNone(runner.get(job.id))
        self.assertFalse((self.work / job.id).exists())
