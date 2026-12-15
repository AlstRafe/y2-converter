"""変換の道具（ffmpeg・ffprobe と、YouTube のスクリプトを解く deno）を、初めて使うときに取ってくる。

PC アプリ（Home Page の Hangar）のためのもの: アプリは ``Y2CONV_TOOLS`` に自分のデータのフォルダーを渡す。
VALORANT だけ使う人のダウンロードを重くしないよう、道具はアプリに入れず、最初の変換のときにここへ置く。
VM と自分で動かす人は今まで通り（ffmpeg は PATH か ``Y2CONV_FFMPEG``、deno は PyPI の deno）。

取ってくるのはそれぞれの最新のリリース（yt-dlp の FFmpeg-Builds、Deno の GitHub リリース）。どちらも同じリリースの
SHA-256 と照らしてから展開する。Windows（x86-64）だけ。
"""

from __future__ import annotations

import hashlib
import logging
import os
import platform
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

log = logging.getLogger(__name__)

ENV = "Y2CONV_TOOLS"
AGENT = "Y2Converter-tools"
#: 道具 -> (zip, その SHA-256 が書いてあるファイル, zip の中から取り出すファイル名)
SOURCES = {
    "ffmpeg": (
        "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip",
        "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/checksums.sha256",
        ("ffmpeg.exe", "ffprobe.exe"),
    ),
    "deno": (
        "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip",
        "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip.sha256sum",
        ("deno.exe",),
    ),
}
#: 大きさの上限（壊れた・違うものを延々と読まない）。ffmpeg の zip は 2026-12 で約 200 MB。
MOST = {"ffmpeg": 600 << 20, "deno": 300 << 20}
CHUNK = 1 << 20
HASH = re.compile(r"\b[0-9a-fA-F]{64}\b")
_locks = {name: threading.Lock() for name in SOURCES}


class ToolError(Exception):
    """道具を用意できなかった（ネット、照合の失敗、ディスク）。"""


def folder() -> Path | None:
    """道具を置くフォルダー（``Y2CONV_TOOLS``）。取ってこられる PC（Windows x86-64）でなければ None。"""
    found = os.environ.get(ENV)
    if not found or sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64"):
        return None
    return Path(found)


def place(name: str) -> Path | None:
    """道具のフォルダー（中身があれば）。"""
    base = folder()
    if base is None:
        return None
    here = base / name
    return here if all((here / file).is_file() for file in SOURCES[name][2]) else None


def missing() -> list[str]:
    """取ってこられるのにまだ無い道具。"""
    return [name for name in SOURCES if folder() is not None and place(name) is None]


def _get(url: str, limit: int, sink, progress=None) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=60) as answer:  # 決まった https のアドレス
        if not answer.geturl().startswith("https://"):
            raise ToolError(f"not https: {answer.geturl()}")
        total = int(answer.headers.get("Content-Length") or 0)
        if total > limit:
            raise ToolError(f"too large: {total}")
        done = 0
        while chunk := answer.read(CHUNK):
            done += len(chunk)
            if done > limit:
                raise ToolError("too large")
            sink(chunk)
            if progress and total:
                progress(done / total)


def expected(name: str, text: str) -> str:
    """SHA-256 のファイル（``<hash>  <name>`` の行、または PowerShell の Get-FileHash の表）からこの zip の値。"""
    zip_name = SOURCES[name][0].rsplit("/", 1)[1]
    lines = text.splitlines()
    named = [line for line in lines if line.strip().endswith(zip_name) and HASH.search(line)]
    for line in named or lines:
        found = HASH.search(line)
        if found:
            return found[0].lower()
    raise ToolError("no checksum")


def fetch(name: str, progress=None) -> Path:
    """道具を取ってきて照らし、展開して置く（もうあればそれ）。置いた場所を返す。"""
    base = folder()
    if base is None:
        raise ToolError("tools are fetched on Windows x86-64 only")
    with _locks[name]:
        here = place(name)
        if here:
            return here
        url, sums, files = SOURCES[name]
        listing = bytearray()
        _get(sums, 1 << 20, listing.extend)
        want = expected(name, listing.decode("utf-8", "replace"))
        base.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        with tempfile.TemporaryDirectory(dir=base, prefix=f".{name}-") as scratch:
            archive = Path(scratch) / "download.zip"
            digest = hashlib.sha256()
            with archive.open("wb") as out:

                def sink(chunk: bytes) -> None:
                    digest.update(chunk)
                    out.write(chunk)

                _get(url, MOST[name], sink, progress)
            if digest.hexdigest() != want:
                raise ToolError(f"{name}: checksum differs")
            staged = Path(scratch) / name
            staged.mkdir()
            with zipfile.ZipFile(archive) as packed:
                for file in files:
                    entry = next(
                        (
                            item
                            for item in packed.infolist()
                            if item.filename.endswith("/" + file) or item.filename == file
                        ),
                        None,
                    )
                    if entry is None or entry.is_dir():
                        raise ToolError(f"{name}: {file} not in the zip")
                    with packed.open(entry) as source, (staged / file).open("wb") as target:
                        shutil.copyfileobj(source, target, CHUNK)
            target = base / name
            shutil.rmtree(target, ignore_errors=True)
            staged.replace(target)
        log.info("y2conv: %s ready in %.0f s", name, time.monotonic() - started)
        return target


def ensure(names=tuple(SOURCES), progress=None) -> None:
    """``names`` の道具のうち、取ってこられるのにまだ無いものを用意する。progress(割合 0-1) は全体の進み。"""
    wanted = [name for name in names if name in missing()]
    for index, name in enumerate(wanted):
        step = (lambda part, index=index: progress((index + part) / len(wanted))) if progress else None
        try:
            fetch(name, step)
        except (OSError, zipfile.BadZipFile) as e:
            raise ToolError(f"{name}: {e}") from e
