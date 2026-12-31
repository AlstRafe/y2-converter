"""変換の順番待ち。

変換するのは PC アプリ（Home Page の Hangar）か、自分で動かすサーバー（python -m y2conv web）。使うのは持ち主だけ
なので上限は無い。公開のサイト（VM）は変換しない（web.py の mode "guide"）。

- 変換は 1 度に ``WORKERS`` 件（既定 1）。残りは順番待ち
- できたファイルは ``FILE_TTL`` 秒で消す。起動時には前の回の残りを消す
- 動画の情報は ``INFO_TTL`` 秒覚えておく（調べるたびに YouTube のスクリプトを解くので重い）
- 初めての変換では、PC アプリが変換の道具を取ってくる（tools.py、status "preparing"）
- PC アプリでは（``keep``）、できたファイルをすぐ保存先（既定はダウンロード）に移し、消さない。作ったものは
  ``made.json`` に覚えておく（新しい順に ``MADE_KEPT`` 件）
"""

from __future__ import annotations

import json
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
#: PC アプリが覚えておく作ったファイルの数（一覧は検索できる）。
MADE_KEPT = 2000
#: PC アプリの持ち主の選択（work/prefs.json）と、選ぶまでの値。保存先は "keep"（全部）、"keep_audio"、"keep_video"。
PREFS = {
    "auto_open": False,  # 変換が終わったらフォルダーで見せる（ゲームが前面のときは見せない）
    "thumbnail": True,  # サムネをファイルに埋め込む
    "square_cover": True,  # 音声のサムネは正方形（ジャケット）に
    "split_artist": True,  # 「アーティスト - 曲名」をタグに分ける（音声）
    "game_wait": True,  # 試合中・ゲームが前面の間は、次の変換を始めない
}
FOLDER_KEYS = {"all": "keep", "audio": "keep_audio", "video": "keep_video"}
#: 試合が終わるのを待つ間に見る間隔（秒）。
BUSY_LOOK = 5.0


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
    #: 保存先に移した（PC アプリ）: 消さない
    kept: bool = False
    #: 試合が終わるのを待っている（PC アプリの低負荷モード）
    paused: bool = False
    #: どこから来たか（"watch": 再生リストの見回り）
    source: str = ""
    #: 「やめる」と言われた（error は "stopped"。知らせも一覧にも出さない）
    stopping: bool = False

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
            "title": self.title,
            "size": size,
            "expires_in": None if self.kept else left,
            "saved": str(self.file) if self.kept and self.file else None,
            "paused": self.paused,
        }


class Jobs:
    def __init__(
        self,
        work: Path,
        workers: int = WORKERS,
        convert=core.convert,
        fetch=core.fetch_info,
        keep: Path | None = None,
        on_done=None,
        busy=None,
        sleep=None,
    ):
        """``on_done(job)``: 仕事が終わったら（完成も失敗も）。PC アプリが Windows の通知を出す。
        ``busy()``: いま変換を始めると持ち主のゲームの邪魔になるか（PC アプリ: 試合中・ゲームが前面）。"""
        self.work = Path(work)
        self.on_done = on_done
        self.busy = busy
        self._sleep = sleep or threading.Event().wait
        self.keep = Path(keep) if keep else None
        if self.keep is not None:  # 持ち主が前に選んだ保存先（/api/folder/choose）
            chosen = self._prefs().get("keep")
            if isinstance(chosen, str) and chosen and Path(chosen).is_absolute():
                self.keep = Path(chosen)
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
        if options.pop("fade", False):  # 終わりのフェードには、できる音の長さが要る
            whole = known.duration if known is not None else None
            end = min(section[1], whole or section[1]) if section else whole
            options["fade"] = end - section[0] if section else end
        with self._lock:
            job = Job(uuid.uuid4().hex, url, kind, title=options.get("title") or (known.title if known else ""))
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

    def active(self) -> list[Job]:
        """待っている・動いている仕事（始める順）: ページを開き直しても、続きが見えてやめられるように。"""
        with self._lock:
            found = [self._jobs.get(key) for key in self._order]
        return [job for job in found if job is not None and job.active and not job.stopping]

    def stop(self, job_id: str) -> bool:
        """やめる。待っている仕事はすぐ、動いている仕事は次の知らせ（1 秒ほど）か、動いている ffmpeg を止めて終わる。"""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or not job.active:
                return False
            job.stopping = True
            if job.status == "queued":
                job.status, job.error, job.finished = "error", "stopped", time.time()
        return True

    def load(self) -> dict:
        """今の混み具合（ページの「待ち」の表示用）。"""
        with self._lock:
            active = [job for job in self._jobs.values() if job.active]
        return {
            "running": sum(job.status != "queued" for job in active),
            "waiting": sum(job.status == "queued" for job in active),
        }

    def _run(self, job: Job, options: dict) -> None:
        def going() -> None:
            if job.stopping:
                raise core.ConvertError("stopped")

        def progress(d: dict) -> None:
            going()
            if d["stage"] == "download":
                job.status = "downloading"
                job.percent = d.get("percent")
                job.speed = d.get("speed")
                job.eta = d.get("eta")
            else:
                job.status = "converting"

        def preparing(part: float) -> None:
            going()
            job.percent = round(part * 100, 1)

        prefs = self.prefs()
        while not job.stopping and self.busy is not None and prefs["game_wait"] and self._busy():
            job.paused = True  # 試合が終わったら始める（ゲームの CPU・回線・ディスクを取らない）
            self._sleep(BUSY_LOOK)
            prefs = self.prefs()
        job.paused = False
        with self._lock:
            if not job.active:  # 待っている間にやめた
                return
            job.status = "downloading"
        if self.keep is not None:
            options.setdefault("embed_thumbnail", prefs["thumbnail"])
            options.setdefault("square_cover", prefs["square_cover"])
            options.setdefault("split_artist", prefs["split_artist"])
        core.STOP.asked = lambda: job.stopping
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
            going()
            if self.keep is not None:
                job.file = self._put_away(job)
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
            core.STOP.asked = None
            job.finished = time.time()
            if job.stopping and job.status == "error":
                job.error, job.file = "stopped", None
                shutil.rmtree(self.work / job.id, ignore_errors=True)
            elif self.on_done is not None:
                try:
                    self.on_done(job)
                except Exception:  # 知らせられなくても変換は終わっている
                    log.exception("y2conv: on_done")

    # --- PC アプリ: 保存先と、作ったものの一覧 ----------------------------------

    def _busy(self) -> bool:
        try:
            return bool(self.busy())
        except Exception:  # わからない: 待たない
            return False

    def folder_for(self, kind: str) -> Path | None:
        """``kind`` のファイルの保存先: 音声（MP3・M4A）と動画（MP4）に別の場所を選んでいればそこ、無ければ全部の保存先。"""
        if self.keep is None:
            return None
        own = self._prefs().get(FOLDER_KEYS["video" if kind == "mp4" else "audio"])
        if isinstance(own, str) and own and Path(own).is_absolute():
            return Path(own)
        return self.keep

    def folders(self) -> dict:
        """保存先: {"all", "audio", "video"}（別に選んでいないものは None）。"""
        saved = self._prefs()
        found = {"all": str(self.keep or "") or None}
        for name in ("audio", "video"):
            own = saved.get(FOLDER_KEYS[name])
            found[name] = own if isinstance(own, str) and own and Path(own).is_absolute() else None
        return found

    def _put_away(self, job: Job) -> Path:
        """できたファイルを保存先に移す（同じ名前があれば「名前 (2).mp3」）。移せなければ作業フォルダーのまま。"""
        source = job.file
        folder = self.folder_for(job.kind)
        assert source is not None and folder is not None
        try:
            folder.mkdir(parents=True, exist_ok=True)
            target = free_name(folder / source.name)
            shutil.move(str(source), str(target))
        except OSError as e:
            log.warning("y2conv: could not save to %s: %s", folder, e)
            return source
        job.kept = True
        self._remember(job, target)
        return target

    def _prefs(self) -> dict:
        try:
            found = json.loads((self.work / "prefs.json").read_text(encoding="utf-8"))
        except OSError, ValueError:
            return {}
        return found if isinstance(found, dict) else {}

    def prefs(self) -> dict:
        """持ち主の選択（PREFS の形。保存先は folders）。"""
        saved = self._prefs()
        return {key: saved[key] if isinstance(saved.get(key), bool) else default for key, default in PREFS.items()}

    def save_prefs(self, **values) -> dict:
        """選択を覚える（PREFS のキーは bool だけ、保存先は FOLDER_KEYS の値の文字列か None）。"""
        with self._lock:
            saved = self._prefs()
            for key, value in values.items():
                if key in PREFS and isinstance(value, bool):
                    saved[key] = value
                elif key in FOLDER_KEYS.values() and (value is None or isinstance(value, str)):
                    if value:
                        saved[key] = value
                    else:
                        saved.pop(key, None)
            try:
                self.work.mkdir(parents=True, exist_ok=True)
                temporary = self.work / "prefs.tmp"
                temporary.write_text(json.dumps(saved, ensure_ascii=False), "utf-8")
                temporary.replace(self.work / "prefs.json")
            except OSError as e:
                log.warning("y2conv: could not remember the choice: %s", e)
        return self.prefs()

    def set_keep(self, folder: Path, which: str = "all") -> None:
        """保存先を変えて覚える（PC アプリ）。``which``: "all"、"audio"、"video"。"""
        if which == "all":
            self.keep = Path(folder)
        self.save_prefs(**{FOLDER_KEYS[which]: str(folder)})

    @property
    def _made_file(self) -> Path:
        return self.work / "made.json"

    def _remember(self, job: Job, path: Path) -> None:
        with self._lock:
            items = [item for item in self._read_made() if item.get("path") != str(path)]
            try:
                size = path.stat().st_size
            except OSError:
                size = None
            items.insert(
                0,
                {
                    "id": job.id,
                    "title": job.title,
                    "kind": job.kind,
                    "path": str(path),
                    "size": size,
                    "at": time.time(),
                },
            )
            try:
                self.work.mkdir(parents=True, exist_ok=True)
                temporary = self._made_file.with_suffix(".tmp")
                temporary.write_text(json.dumps(items[:MADE_KEPT], ensure_ascii=False), encoding="utf-8")
                temporary.replace(self._made_file)
            except OSError as e:
                log.warning("y2conv: could not write %s: %s", self._made_file, e)

    def _read_made(self) -> list[dict]:
        try:
            items = json.loads(self._made_file.read_text(encoding="utf-8"))
        except OSError, ValueError:
            return []
        good = []
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict) and isinstance(item.get("path"), str) and JOB_ID.fullmatch(str(item.get("id"))):
                good.append(item)
        return good

    def made(self, query: str = "", limit: int | None = None) -> list[dict]:
        """PC アプリで作ったもの（新しい順）。消えたり移されたりしたファイルは ``exists`` が False。
        ``query``: 題かファイル名にすべての語を含むものだけ（大文字小文字・全角半角を区別しない）。"""
        with self._lock:
            items = self._read_made()
        words = [word for word in _fold(query).split() if word]
        if words:
            items = [
                item
                for item in items
                if all(word in _fold(f"{item.get('title') or ''} {Path(item['path']).name}") for word in words)
            ]
        if limit is not None:
            items = items[:limit]
        for item in items:
            item["name"] = Path(item["path"]).name
            item["exists"] = Path(item["path"]).is_file()
        return items

    def made_file(self, made_id: str) -> Path | None:
        """一覧にある ``made_id`` のファイル（あるときだけ）。一覧に無いパスは決して返さない。"""
        with self._lock:
            items = self._read_made()
        for item in items:
            if item["id"] == made_id and Path(item["path"]).is_file():
                return Path(item["path"])
        return None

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


def _fold(text: str) -> str:
    import unicodedata

    return unicodedata.normalize("NFKC", text or "").casefold()


def free_name(path: Path) -> Path:
    """``path`` か、まだ無い「名前 (2).拡張子」「名前 (3).拡張子」…（Windows のエクスプローラーと同じ付け方）。"""
    if not path.exists():
        return path
    for number in range(2, 10000):
        other = path.with_name(f"{path.stem} ({number}){path.suffix}")
        if not other.exists():
            return other
    return path.with_name(f"{path.stem} ({uuid.uuid4().hex[:8]}){path.suffix}")


def downloads() -> Path:
    """この PC の「ダウンロード」フォルダー（Windows では場所を移していてもその場所）。"""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

        # FOLDERID_Downloads {374DE290-123F-4565-9164-39C4925E467B}
        folder_id = GUID(
            0x374DE290, 0x123F, 0x4565, (ctypes.c_ubyte * 8)(0x91, 0x64, 0x39, 0xC4, 0x92, 0x5E, 0x46, 0x7B)
        )
        found = ctypes.c_wchar_p()
        try:
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(folder_id), 0, None, ctypes.byref(found)) == 0:
                try:
                    return Path(found.value or "")
                finally:
                    ctypes.windll.ole32.CoTaskMemFree(found)
        except OSError:
            pass
    return Path.home() / "Downloads"


def default_work() -> Path:
    return Path(os.environ.get("Y2CONV_WORK_DIR") or Path(tempfile.gettempdir()) / "y2conv")
