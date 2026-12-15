"""変換の順番待ち。

変換するのは PC アプリ（Home Page の Hangar）か、自分で動かすサーバー（python -m y2conv web）。使うのは持ち主だけ
なので上限は無い。公開のサイト（VM）は変換しない（web.py の mode "guide"）。

- 変換は 1 度に ``WORKERS`` 件（既定 1）。残りは順番待ち
- できたファイルは ``FILE_TTL`` 秒で消す。起動時には前の回の残りを消す
- 動画の情報は ``INFO_TTL`` 秒覚えておく（調べるたびに YouTube のスクリプトを解くので重い）
- 初めての変換では、PC アプリが変換の道具を取ってくる（tools.py、status "preparing"）
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from y2conv import core, tools

log = logging.getLogger("y2conv")
JOB_ID = re.compile(r"[0-9a-f]{32}")
#: Failures of this machine, not of the link (logged as warnings, with yt-dlp's own words).
SERVER_TROUBLE = frozenset({"bot", "network", "ffmpeg", "tools", "other"})


def _number(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


WORKERS = max(1, _number("Y2CONV_WORKERS", 1))
FILE_TTL = _number("Y2CONV_FILE_TTL", 1800)
INFO_TTL = 600
INFO_KEPT = 64


@dataclass
class Job:
    id: str
    url: str
    kind: str
    title: str = ""
    status: str = "queued"  # queued / preparing / downloading / converting / done / error
    percent: float | None = None
    speed: float | None = None
    eta: int | None = None
    error: str | None = None
    file: Path | None = None
    created: float = field(default_factory=time.time)
    finished: float | None = None

    @property
    def active(self) -> bool:
        return self.status not in ("done", "error")

    def public(self, ahead: int = 0) -> dict:
        size = None
        if self.file is not None:
            try:
                size = self.file.stat().st_size
            except OSError:
                size = None
        left = None
        if self.finished is not None:
            left = max(0, int(self.finished + FILE_TTL - time.time()))
        return {
            "id": self.id,
            "status": self.status,
            "ahead": ahead,
            "percent": self.percent,
            "speed": self.speed,
            "eta": self.eta,
            "error": self.error,
            "filename": self.file.name if self.file else None,
            "size": size,
            "expires_in": left,
        }


class Jobs:
    def __init__(self, work: Path, workers: int = WORKERS, convert=core.convert, fetch=core.fetch_info):
        self.work = Path(work)
        self._convert = convert
        self._fetch = fetch
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="y2conv")
        self._lock = threading.Lock()
        self._jobs: dict[str, Job] = {}
        self._order: list[str] = []
        self._info: OrderedDict[str, tuple[float, core.VideoInfo]] = OrderedDict()
        self._sweep()

    def _sweep(self) -> None:
        """前の回の仕事のフォルダー（名前が仕事の ID のものだけ）を消す。"""
        try:
            left = [item for item in self.work.iterdir() if item.is_dir() and JOB_ID.fullmatch(item.name)]
        except OSError:
            return
        for item in left:
            shutil.rmtree(item, ignore_errors=True)

    # --- 情報 ---------------------------------------------------------------

    def info(self, url: str) -> core.VideoInfo:
        with self._lock:
            kept = self._info.get(url)
            if kept and time.time() - kept[0] < INFO_TTL:
                self._info.move_to_end(url)
                return kept[1]
        try:
            tools.ensure(("deno",))  # PC アプリの初回: YouTube のスクリプトを解く deno から
        except tools.ToolError as e:
            raise core.ConvertError("tools", str(e)) from e
        found = self._fetch(url)
        with self._lock:
            self._info[url] = (time.time(), found)
            while len(self._info) > INFO_KEPT:
                self._info.popitem(last=False)
        return found

    def known(self, url: str) -> core.VideoInfo | None:
        with self._lock:
            kept = self._info.get(url)
        return kept[1] if kept and time.time() - kept[0] < INFO_TTL else None

    # --- 仕事 ---------------------------------------------------------------

    def start(self, url: str, kind: str, **options) -> Job:
        """順番待ちに入れる。変換できないとわかっているもの（生放送中、動画の後ろから始まる切り出し）は
        core.ConvertError。"""
        self.cleanup()
        known = self.known(url)
        section = options.get("section")
        if known is not None:
            if known.is_live:
                raise core.ConvertError("live")
            if section and known.duration and section[0] >= known.duration:
                raise core.ConvertError("bad_option")
        with self._lock:
            job = Job(uuid.uuid4().hex, url, kind, title=known.title if known else "")
            self._jobs[job.id] = job
            self._order.append(job.id)
        self._pool.submit(self._run, job, options)
        return job

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def ahead(self, job: Job) -> int:
        """この仕事より前に待っている・動いている仕事の数。"""
        with self._lock:
            if job.status != "queued":
                return 0
            count = 0
            for key in self._order:
                if key == job.id:
                    break
                other = self._jobs.get(key)
                if other is not None and other.active:
                    count += 1
            return count

    def load(self) -> dict:
        """今の混み具合（ページの「待ち」の表示用）。"""
        with self._lock:
            active = [job for job in self._jobs.values() if job.active]
        return {
            "running": sum(job.status != "queued" for job in active),
            "waiting": sum(job.status == "queued" for job in active),
        }

    def _run(self, job: Job, options: dict) -> None:
        def progress(d: dict) -> None:
            if d["stage"] == "download":
                job.status = "downloading"
                job.percent = d.get("percent")
                job.speed = d.get("speed")
                job.eta = d.get("eta")
            else:
                job.status = "converting"

        def preparing(part: float) -> None:
            job.percent = round(part * 100, 1)

        try:
            if tools.missing():  # PC アプリの初回: ffmpeg（と deno）を取ってくる
                job.status = "preparing"
                tools.ensure(progress=preparing)
            job.status = "downloading"
            job.percent = None
            job.file = self._convert(
                job.url,
                job.kind,
                self.work / job.id,
                progress=progress,
                **options,
            )
            job.percent = 100.0
            job.status = "done"
        except tools.ToolError as e:
            log.warning("y2conv tools: %s", e)
            job.status, job.error = "error", "tools"
        except core.ConvertError as e:
            if e.detail:
                # This machine's own trouble (YouTube refusing it, the network) is a warning; a bad
                # link does not.
                (log.warning if e.code in SERVER_TROUBLE else log.info)("y2conv %s: %s", e.code, e.detail)
            job.status, job.error = "error", e.code
        except Exception:  # 予期しない失敗も画面に出す（ログに詳しく）
            log.exception("y2conv: 変換に失敗")
            job.status, job.error = "error", "other"
        finally:
            job.finished = time.time()

    def cleanup(self) -> None:
        """``FILE_TTL`` を過ぎた仕事とファイルを消す。"""
        now = time.time()
        with self._lock:
            old = [key for key, job in self._jobs.items() if job.finished and now - job.finished > FILE_TTL]
            for key in old:
                self._jobs.pop(key, None)
                self._order.remove(key)
        for key in old:
            shutil.rmtree(self.work / key, ignore_errors=True)


def default_work() -> Path:
    return Path(os.environ.get("Y2CONV_WORK_DIR") or Path(tempfile.gettempdir()) / "y2conv")
