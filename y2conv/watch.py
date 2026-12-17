"""再生リストの見回り（PC アプリ）: 持ち主が登録した再生リストを決まった時間ごとに見て、新しく入った動画だけを変換する。

- 登録したときにある動画は「見たもの」にする（新しいものだけ。持ち主が「今ある動画も」を選べば全部）
- 見回りは HOURS 時間ごと（持ち主が選ぶ）。アプリが動いている間だけ、1 分に 1 回、時間の来たものを見る
- 試合中・ゲームが前面の間は見ない（``busy``。YouTube に聞くのも回線と CPU を使う）
- 1 回に変換するのは NEW_MAX 本まで（残りは次の回）
- 一覧は work/watch.json（設定のバックアップに入る）"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from pathlib import Path

from y2conv import core

log = logging.getLogger("y2conv")
#: 選べる見回りの間隔（時間）と、登録できる数、1 回に変換する数、覚えておく見た動画の数。
HOURS = (1, 3, 6, 12, 24)
MAX_WATCHED, NEW_MAX, SEEN_KEPT = 20, 50, 5000
#: 時間の来たものを見る間隔（秒）。
TICK = 60.0


class Watcher:
    """``queue``: jobs.Jobs。``playlist(url)``: 再生リストの動画（core.playlist_videos）。``busy()``: いま見ない。"""

    def __init__(self, queue, playlist=core.playlist_videos, busy=None, clock=time.time):
        self.queue, self.playlist, self.busy, self.clock = queue, playlist, busy, clock
        self.path = Path(queue.work) / "watch.json"
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # --- 一覧 ---------------------------------------------------------------

    def _read(self) -> list[dict]:
        try:
            items = json.loads(self.path.read_text(encoding="utf-8"))
        except OSError, ValueError:
            return []
        good = []
        for item in items if isinstance(items, list) else []:
            if (
                isinstance(item, dict)
                and isinstance(item.get("id"), str)
                and isinstance(item.get("url"), str)
                and item.get("kind") in core.KINDS
                and item.get("hours") in HOURS
            ):
                item["seen"] = [str(v) for v in item.get("seen") or [] if isinstance(v, str)][-SEEN_KEPT:]
                good.append(item)
        return good

    def _write(self, items: list[dict]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
            temporary.replace(self.path)
        except OSError as e:
            log.warning("y2conv: could not write %s: %s", self.path, e)

    def items(self) -> list[dict]:
        """登録した再生リスト（見た動画の ID は数だけ）。"""
        with self._lock:
            items = self._read()
        return [
            {key: item.get(key) for key in ("id", "url", "title", "kind", "hours", "last", "added", "problem")}
            | {"count": len(item["seen"]), "next": (item.get("last") or 0) + item["hours"] * 3600}
            for item in items
        ]

    def add(self, url: str, kind: str, hours: int, everything: bool = False) -> dict:
        """再生リストを登録する。今ある動画を読む（YouTube に 1 回聞く）。読めなければ core.ConvertError。"""
        if not core.is_playlist_url(url) or kind not in core.KINDS or hours not in HOURS:
            raise core.ConvertError("bad_url")
        videos = self.playlist(url)
        with self._lock:
            items = [item for item in self._read() if item["url"] != url]
            if len(items) >= MAX_WATCHED:
                raise core.ConvertError("bad_option")
            item = {
                "id": uuid.uuid4().hex,
                "url": url,
                "title": next((v.get("playlist") for v in videos if v.get("playlist")), "") or "",
                "kind": kind,
                "hours": hours,
                "added": self.clock(),
                "last": self.clock(),
                "seen": [] if everything else [core.video_id_of(v["url"]) or v["url"] for v in videos],
                "problem": "",
            }
            items.append(item)
            self._write(items)
        if everything:
            self.check(item["id"])
        return item

    def remove(self, watch_id: str) -> bool:
        with self._lock:
            items = self._read()
            kept = [item for item in items if item["id"] != watch_id]
            if len(kept) == len(items):
                return False
            self._write(kept)
        return True

    # --- 見回り -------------------------------------------------------------

    def check(self, watch_id: str | None = None) -> int:
        """時間の来たもの（``watch_id`` ならそれだけ、今すぐ）を見て、新しい動画を変換に回す。回した数。"""
        now = self.clock()
        with self._lock:
            due = [
                item
                for item in self._read()
                if (item["id"] == watch_id if watch_id else now >= (item.get("last") or 0) + item["hours"] * 3600)
            ]
        started = 0
        for item in due:
            try:
                videos = self.playlist(item["url"])
                problem = ""
            except core.ConvertError as e:
                videos, problem = [], e.code
            seen = set(item["seen"])
            fresh = [v for v in videos if (core.video_id_of(v["url"]) or v["url"]) not in seen][:NEW_MAX]
            done_ids = []
            for video in fresh:
                try:
                    job = self.queue.start(video["url"], item["kind"])
                    job.title = job.title or video.get("title") or ""
                    job.source = "watch"
                    started += 1
                    done_ids.append(core.video_id_of(video["url"]) or video["url"])
                except core.ConvertError:
                    done_ids.append(core.video_id_of(video["url"]) or video["url"])  # 変換できない（生放送など）
            with self._lock:
                items = self._read()
                for kept in items:
                    if kept["id"] == item["id"]:
                        kept["seen"] = (kept["seen"] + done_ids)[-SEEN_KEPT:]
                        kept["last"] = now
                        kept["problem"] = problem
                self._write(items)
        return started

    def start(self, tick: float = TICK) -> None:
        """アプリが動いている間の見回り（デーモンのスレッド）。"""
        if self._thread is not None:
            return

        def run():
            while not self._stop.wait(tick):
                try:
                    if self.busy is not None and self.busy():
                        continue
                    self.check()
                except Exception:  # 見回りは決して止めない
                    log.exception("y2conv: watch")

        self._thread = threading.Thread(target=run, name="y2conv-watch", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
