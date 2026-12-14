"""Conversion engine built on yt-dlp + ffmpeg.

MP3: best available audio stream -> ffmpeg LAME encode (default 320 kbps CBR),
     with title/artist metadata and the video thumbnail embedded as cover art.
MP4: best video stream (up to the requested height) + best audio, merged into
     an .mp4 container by ffmpeg. "compat" mode prefers H.264 + AAC so the file
     plays everywhere (QuickTime, older TVs), at the cost of 1080p max on YouTube.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

import yt_dlp

MP3_BITRATES = (320, 256, 192, 128)
MP4_HEIGHTS = (4320, 2160, 1440, 1080, 720, 480, 360, 240, 144)

_YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtube-nocookie.com",
    "youtube-nocookie.com",
}


class ConvertError(Exception):
    """Raised when a URL can't be processed."""


def is_youtube_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and (parsed.hostname or "").lower() in _YT_HOSTS


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


@dataclass
class VideoInfo:
    id: str
    title: str
    uploader: str | None
    duration: int | None
    thumbnail: str | None
    heights: list[int] = field(default_factory=list)
    best_audio_kbps: int | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "uploader": self.uploader,
            "duration": self.duration,
            "thumbnail": self.thumbnail,
            "heights": self.heights,
            "best_audio_kbps": self.best_audio_kbps,
            "mp3_bitrates": list(MP3_BITRATES),
        }


def _base_opts() -> dict:
    return {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "noprogress": True,
        "socket_timeout": 30,
        "retries": 5,
        "fragment_retries": 5,
        "concurrent_fragment_downloads": 4,
    }


def fetch_info(url: str) -> VideoInfo:
    """Look up title, thumbnail and the resolutions actually available."""
    try:
        with yt_dlp.YoutubeDL(_base_opts()) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as e:
        raise ConvertError(_clean_error(e)) from e
    if info is None:
        raise ConvertError("動画情報を取得できませんでした")
    if info.get("_type") == "playlist":
        entries = [e for e in info.get("entries") or [] if e]
        if not entries:
            raise ConvertError("プレイリストに動画がありません")
        info = entries[0]

    formats = info.get("formats") or []
    heights = sorted(
        {f["height"] for f in formats if f.get("height") and f.get("vcodec") not in (None, "none")},
        reverse=True,
    )
    abrs = [f.get("abr") for f in formats if f.get("acodec") not in (None, "none") and f.get("abr")]
    return VideoInfo(
        id=str(info.get("id") or ""),
        title=info.get("title") or "untitled",
        uploader=info.get("uploader") or info.get("channel"),
        duration=int(info["duration"]) if info.get("duration") else None,
        thumbnail=info.get("thumbnail"),
        heights=heights,
        best_audio_kbps=int(max(abrs)) if abrs else None,
    )


def build_opts(
    kind: str,
    outdir: Path,
    *,
    bitrate: int = 320,
    max_height: int | None = None,
    compat: bool = False,
    embed_thumbnail: bool = True,
) -> dict:
    """Build yt-dlp options for an MP3 or MP4 job."""
    opts = _base_opts()
    opts["outtmpl"] = {"default": str(outdir / "%(title).150B [%(id)s].%(ext)s")}
    opts["windowsfilenames"] = True
    postprocessors: list[dict] = []

    if kind == "mp3":
        if bitrate not in MP3_BITRATES:
            raise ConvertError(f"MP3のビットレートは {MP3_BITRATES} から選んでください")
        opts["format"] = "bestaudio/best"
        postprocessors.append(
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": str(bitrate)}
        )
        postprocessors.append({"key": "FFmpegMetadata", "add_metadata": True, "add_chapters": True})
        if embed_thumbnail:
            opts["writethumbnail"] = True
            postprocessors.append({"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
            postprocessors.append({"key": "EmbedThumbnail", "already_have_thumbnail": False})
    elif kind == "mp4":
        h = f"[height<={max_height}]" if max_height else ""
        if compat:
            # H.264 + AAC: plays everywhere. Fall back to anything if not offered.
            opts["format"] = (
                f"bv*{h}[vcodec^=avc]+ba[ext=m4a]/bv*{h}+ba[ext=m4a]/bv*{h}+ba/b{h}/bv*+ba/b"
            )
        else:
            # Highest resolution/fps first (VP9/AV1 allowed), AAC audio preferred for MP4.
            opts["format"] = f"bv*{h}+ba[ext=m4a]/bv*{h}+ba/b{h}/bv*+ba/b"
            opts["format_sort"] = ["res", "fps", "hdr:12", "vcodec", "vbr", "acodec"]
        opts["merge_output_format"] = "mp4"
        postprocessors.append({"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"})
        postprocessors.append({"key": "FFmpegMetadata", "add_metadata": True, "add_chapters": True})
        if embed_thumbnail:
            opts["writethumbnail"] = True
            postprocessors.append({"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
            postprocessors.append({"key": "EmbedThumbnail", "already_have_thumbnail": False})
    else:
        raise ConvertError("形式は mp3 か mp4 を指定してください")

    opts["postprocessors"] = postprocessors
    return opts


ProgressFn = Callable[[dict], None]


def convert(
    url: str,
    kind: str,
    outdir: str | Path,
    *,
    bitrate: int = 320,
    max_height: int | None = None,
    compat: bool = False,
    embed_thumbnail: bool = True,
    progress: ProgressFn | None = None,
) -> Path:
    """Download + convert. Returns the path of the finished .mp3/.mp4 file."""
    if not ffmpeg_available():
        raise ConvertError("ffmpeg / ffprobe が見つかりません。インストールしてください")
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    opts = build_opts(
        kind, outdir, bitrate=bitrate, max_height=max_height, compat=compat, embed_thumbnail=embed_thumbnail
    )

    if progress:
        def _dl_hook(d: dict) -> None:
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                done = d.get("downloaded_bytes") or 0
                progress({
                    "stage": "download",
                    "percent": round(done * 100 / total, 1) if total else None,
                    "speed": d.get("speed"),
                    "eta": d.get("eta"),
                    "filename": Path(d.get("filename", "")).name,
                })
            elif d.get("status") == "finished":
                progress({"stage": "download", "percent": 100.0})

        def _pp_hook(d: dict) -> None:
            if d.get("status") == "started":
                progress({"stage": "convert", "postprocessor": d.get("postprocessor")})

        opts["progress_hooks"] = [_dl_hook]
        opts["postprocessor_hooks"] = [_pp_hook]

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
    except yt_dlp.utils.DownloadError as e:
        raise ConvertError(_clean_error(e)) from e

    ext = "." + kind
    results = sorted(outdir.glob(f"*{ext}"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not results:
        raise ConvertError("変換後のファイルが見つかりませんでした")
    return results[0]


def _clean_error(e: Exception) -> str:
    msg = re.sub(r"\x1b\[[0-9;]*m", "", str(e))
    return msg.removeprefix("ERROR: ").strip()
