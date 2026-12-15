"""変換の順番待ちと上限。

公開の VM は CPU が 1/8 しかなく、ほかのサイト（ニュース、CoreLab、VAL Tracker）と同じ機械で動く。だから:

- 変換は 1 度に ``WORKERS`` 件（既定 1）。残りは順番待ち（訪問者の待ちは ``QUEUE`` 件まで）
- 訪問者 1 人（アドレス）が持てる仕事は 1 件、長さ（切り出すならその長さ）は ``VISITOR_SECONDS`` 秒、MP4 は ``VISITOR_HEIGHT``p まで、
  1 ファイル ``VISITOR_BYTES`` まで。持ち主（Home Page に持ち主としてサインインした端末と、この PC）は無制限
- できたファイルは ``FILE_TTL`` 秒で消す。起動時には前の回の残りを消す
- 動画の情報は ``INFO_TTL`` 秒覚えておく（調べるたびに YouTube のスクリプトを解くので重い）

systemd のユニット（Home Page の deploy/systemd/homepage-y2.service）が、このプロセスごと優先度を下げている
（Nice=19、CPUWeight）。ffmpeg も子プロセスなので同じ優先度で動く。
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
#: Failures that are this server's, not the visitor's (logged as warnings: they reach the VM's journal and /_ops).
SERVER_TROUBLE = frozenset({"bot", "network", "ffmpeg", "tools", "other"})


def _number(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


WORKERS = max(1, _number("Y2CONV_WORKERS", 1))
QUEUE = _number("Y2CONV_QUEUE", 4)
FILE_TTL = _number("Y2CONV_FILE_TTL", 1800)
INFO_TTL = 600
INFO_KEPT = 64
VISITOR_SECONDS = _number("Y2CONV_VISITOR_SECONDS", 20 * 60)
VISITOR_HEIGHT = _number("Y2CONV_VISITOR_HEIGHT", 1080)
VISITOR_BYTES = _number("Y2CONV_VISITOR_BYTES", 1024 * 1024 * 1024)
#: "limited"（訪問者も上の上限つきで変換できる）か "off"（変換は持ち主だけ）。
VISITORS = os.environ.get("Y2CONV_VISITORS", "limited")
#: 訪問者が情報を調べられる回数（1 アドレス、1 分あたり）。
INFO_PER_MINUTE = 6


@dataclass
class Limits:
    """1 つの仕事にかかる上限（None は無制限）。"""

    seconds: int | None = None
    height: int | None = None
    bytes: int | None = None

    def to_dict(self) -> dict:
        return {"seconds": self.seconds, "height": self.height, "bytes": self.bytes}


OWNER = Limits()
VISITOR = Limits(VISITOR_SECONDS, VISITOR_HEIGHT, VISITOR_BYTES)


@dataclass
class Job:
    id: str
    url: str
    kind: str
    client: str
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


class Busy(Exception):
    """今は受け付けられない（``code``: texts.ERRORS のキー）。"""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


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
        self._asked: dict[str, list[float]] = {}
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

    def info(self, url: str, client: str, owner: bool) -> core.VideoInfo:
        now = time.time()
        with self._lock:
            kept = self._info.get(url)
            if kept and now - kept[0] < INFO_TTL:
                self._info.move_to_end(url)
                return kept[1]
            if not owner:
                recent = [moment for moment in self._asked.get(client, []) if now - moment < 60]
                if len(recent) >= INFO_PER_MINUTE:
                    raise Busy("slow_down")
                recent.append(now)
                self._asked[client] = recent
                if len(self._asked) > 1000:
                    self._asked = {key: value for key, value in self._asked.items() if now - value[-1] < 60}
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

    def start(self, url: str, kind: str, client: str, limits: Limits, **options) -> Job:
        """順番待ちに入れる。上限を超えるものは Busy か core.ConvertError。"""
        self.cleanup()
        known = self.known(url)
        section = options.get("section")
        if section and limits.seconds and section[1] - section[0] > limits.seconds:
            raise core.ConvertError("too_long")  # 長い動画も、切り出す長さが上限内なら変換できる
        if known is not None:
            if known.is_live:
                raise core.ConvertError("live")
            if section and known.duration and section[0] >= known.duration:
                raise core.ConvertError("bad_option")
            if not section and limits.seconds and known.duration and known.duration > limits.seconds:
                raise core.ConvertError("too_long")
        if kind == "mp4" and limits.height:
            height = options.get("max_height")
            options["max_height"] = min(height, limits.height) if height else limits.height
        limited = limits is not OWNER
        with self._lock:
            waiting = [job for job in self._jobs.values() if job.active]
            if limited:
                if any(job.client == client for job in waiting):
                    raise Busy("one_at_a_time")
                if len(waiting) >= QUEUE + WORKERS:
                    raise Busy("queue_full")
            job = Job(uuid.uuid4().hex, url, kind, client, title=known.title if known else "")
            self._jobs[job.id] = job
            self._order.append(job.id)
        self._pool.submit(self._run, job, limits, options)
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

    def _run(self, job: Job, limits: Limits, options: dict) -> None:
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
                max_seconds=limits.seconds,
                max_bytes=limits.bytes,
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
                # The server's own trouble (YouTube refusing it, the network) goes to the journal; a visitor's bad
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
