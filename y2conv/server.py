"""FastAPI web server: paste a URL, pick MP3/MP4 quality, download.

Flow (same as y2mate-style sites):
  POST /api/info            {url}                     -> title, thumbnail, available qualities
  POST /api/convert         {url, format, quality...} -> {job_id}
  GET  /api/jobs/{job_id}                             -> status / progress
  GET  /api/jobs/{job_id}/file                        -> the finished file
"""

from __future__ import annotations

import os
import shutil
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__
from .core import MP3_BITRATES, ConvertError, convert, fetch_info, ffmpeg_available, is_youtube_url

WORK_DIR = Path(os.environ.get("Y2CONV_WORK_DIR") or Path(tempfile.gettempdir()) / "y2conv")
FILE_TTL = int(os.environ.get("Y2CONV_FILE_TTL", "3600"))  # seconds a finished file is kept
MAX_WORKERS = int(os.environ.get("Y2CONV_WORKERS", "2"))
ALLOW_ANY_SITE = os.environ.get("Y2CONV_ANY_SITE") == "1"

app = FastAPI(title="y2-converter", version=__version__)
_pool = ThreadPoolExecutor(max_workers=MAX_WORKERS)
_lock = threading.Lock()


@dataclass
class Job:
    id: str
    url: str
    format: str
    status: Literal["queued", "downloading", "converting", "done", "error"] = "queued"
    percent: float | None = None
    speed: float | None = None
    eta: int | None = None
    error: str | None = None
    file: Path | None = None
    created: float = field(default_factory=time.time)

    def public(self) -> dict:
        return {
            "id": self.id,
            "status": self.status,
            "percent": self.percent,
            "speed": self.speed,
            "eta": self.eta,
            "error": self.error,
            "filename": self.file.name if self.file else None,
            "size": self.file.stat().st_size if self.file and self.file.exists() else None,
        }


_jobs: dict[str, Job] = {}


class InfoRequest(BaseModel):
    url: str


class ConvertRequest(BaseModel):
    url: str
    format: Literal["mp3", "mp4"] = "mp3"
    bitrate: int = 320
    max_height: int | None = None
    compat: bool = False


def _check_url(url: str) -> str:
    url = url.strip()
    if not url:
        raise HTTPException(400, "URL を入力してください")
    if not ALLOW_ANY_SITE and not is_youtube_url(url):
        raise HTTPException(400, "YouTube の URL を入力してください")
    return url


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "ffmpeg": ffmpeg_available(), "version": __version__}


@app.post("/api/info")
def info(req: InfoRequest) -> dict:
    url = _check_url(req.url)
    try:
        return fetch_info(url).to_dict()
    except ConvertError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/convert")
def start_convert(req: ConvertRequest) -> dict:
    url = _check_url(req.url)
    if req.format == "mp3" and req.bitrate not in MP3_BITRATES:
        raise HTTPException(400, f"bitrate は {MP3_BITRATES} のいずれか")
    _cleanup()
    job = Job(id=uuid.uuid4().hex, url=url, format=req.format)
    with _lock:
        _jobs[job.id] = job
    _pool.submit(_run, job, req)
    return {"job_id": job.id}


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str) -> dict:
    return _get(job_id).public()


@app.get("/api/jobs/{job_id}/file")
def job_file(job_id: str) -> FileResponse:
    job = _get(job_id)
    if job.status != "done" or not job.file or not job.file.exists():
        raise HTTPException(409, "ファイルはまだ準備できていません")
    media = "audio/mpeg" if job.format == "mp3" else "video/mp4"
    return FileResponse(job.file, media_type=media, filename=job.file.name)


def _get(job_id: str) -> Job:
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(404, "ジョブが見つかりません")
    return job


def _run(job: Job, req: ConvertRequest) -> None:
    outdir = WORK_DIR / job.id

    def progress(d: dict) -> None:
        if d["stage"] == "download":
            job.status = "downloading"
            job.percent = d.get("percent")
            job.speed = d.get("speed")
            job.eta = d.get("eta")
        else:
            job.status = "converting"

    try:
        job.status = "downloading"
        job.file = convert(
            req.url, req.format, outdir,
            bitrate=req.bitrate, max_height=req.max_height, compat=req.compat, progress=progress,
        )
        job.percent = 100.0
        job.status = "done"
    except ConvertError as e:
        job.status, job.error = "error", str(e)
    except Exception as e:  # noqa: BLE001 - surface anything unexpected to the UI
        job.status, job.error = "error", f"予期しないエラー: {e}"


def _cleanup() -> None:
    """Drop jobs (and their files) older than FILE_TTL."""
    now = time.time()
    with _lock:
        for jid in [j for j, job in _jobs.items() if now - job.created > FILE_TTL]:
            _jobs.pop(jid, None)
            shutil.rmtree(WORK_DIR / jid, ignore_errors=True)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
