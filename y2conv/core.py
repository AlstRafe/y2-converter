"""変換のエンジン: yt-dlp で取り出し、ffmpeg で MP3 に変換するか MP4 にまとめる。

- MP3: いちばん良い音声を取り出し、ffmpeg（LAME）で固定ビットレート（既定 320 kbps）に。題名・投稿者・
  チャプターとサムネイル（カバー画像）を埋め込む。
- M4A: YouTube の音声（AAC）を再エンコードせずに取り出す。音質は元のまま、CPU もほとんど使わない。
- MP4: 指定の高さまででいちばん良い映像と音声を取り、ffmpeg で再エンコードせずに .mp4 にまとめる。
  ``compat`` は H.264 + AAC を選ぶ（QuickTime や古いテレビでもそのまま再生できる。YouTube では 1080p まで）。

どれも ``section``（開始・終了の秒）で一部だけを切り出せる（MP4 はキーフレームで切るので数秒ずれることがある）。

失敗は ``ConvertError``（``code`` は画面の言語で出す文の種類、texts.py の ERRORS）。
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from y2conv import tools

log = logging.getLogger("y2conv")


def _yt_dlp():
    """yt-dlp は最初に動画を調べるときに読み込む（読み込みだけで 0.6 秒・数十 MB。変換しない公開サーバーと、
    PC アプリの起動を待たせない）。PyInstaller はこの import を見つけて同梱する。"""
    import yt_dlp

    _stoppable(yt_dlp)
    return yt_dlp


#: 今のスレッドの変換を「やめる」と言われたか（``STOP.asked``: 引数なしの関数。jobs.py が入れる）。
STOP = threading.local()


def _stoppable(yt_dlp) -> None:
    """yt-dlp が動かす ffmpeg を、やめると言われたらすぐ止められるように（長い動画の作り直しは何分もかかり、
    yt-dlp は終わるまで待つ）。ダウンロード中は進み具合の知らせ（progress_hooks）で止まる。"""
    module = yt_dlp.postprocessor.ffmpeg
    before = module.Popen
    if getattr(before, "stoppable", False):
        return

    class Popen(before):
        stoppable = True

        @classmethod
        def run(cls, *args, timeout=None, **kwargs):
            asked = getattr(STOP, "asked", None)
            if asked is None:
                return before.run(*args, timeout=timeout, **kwargs)
            with cls(*args, **kwargs) as process:
                while True:
                    try:
                        out, err = process.communicate(timeout=0.3)
                        break
                    except subprocess.TimeoutExpired:
                        if asked():
                            process.kill()
                            process.communicate()
                            raise ConvertError("stopped") from None
            nothing = "" if kwargs.get("text") else b""
            return out or nothing, err or nothing, process.returncode

    module.Popen = Popen


MP3_BITRATES = (320, 256, 192, 128, 64)
MP4_HEIGHTS = (4320, 2160, 1440, 1080, 720, 480, 360, 240, 144)
#: 作れる形式と、ダウンロードのときの MIME。
KINDS = {"mp3": "audio/mpeg", "m4a": "audio/mp4", "mp4": "video/mp4"}

_YT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtube-nocookie.com",
    "youtube-nocookie.com",
}
#: YouTube の動画 ID（サムネイルのアドレスに使う）。
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")

#: yt-dlp の英語のエラーから、画面に出す文の種類を決める（上から順に見る）。
_CAUSES = (
    ("age", ("age-restricted", "confirm your age", "inappropriate for some users")),
    ("bot", ("not a bot", "sign in to confirm", "http error 429", "too many requests", "http error 403")),
    ("private", ("private video", "members-only", "join this channel")),
    ("live", ("live event", "is live", "premieres in", "this live", "does not pass filter")),
    ("unavailable", ("video unavailable", "not available", "has been removed", "is unavailable", "copyright")),
    ("not_found", ("http error 404", "unsupported url", "incomplete youtube id", "no video formats")),
    ("network", ("timed out", "connection", "name or service", "temporary failure", "unreachable")),
)


class ConvertError(Exception):
    """処理できなかった URL。``code``: 種類（texts.ERRORS のキー）、``detail``: yt-dlp の元の文（ログ用）。"""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code
        self.detail = detail


#: 共有の文（「… https://youtu.be/xxx」）の中のアドレス。
_LINK = re.compile(
    r"(?<![\w./@-])(?:https?://)?(?:[a-z0-9-]+\.)*(?:youtube(?:-nocookie)?\.com|youtu\.be)/\S*", re.IGNORECASE
)


def normalize_url(text: str) -> str:
    """貼られた文から YouTube のアドレスを取り出す。``https://`` の無いものや、動画 ID だけ（11 文字）も受け付ける。
    見つからなければ空の文字列。"""
    text = (text or "").strip()
    if VIDEO_ID.fullmatch(text):
        return "https://www.youtube.com/watch?" + urlencode({"v": text})
    found = _LINK.search(text)
    if not found:
        return ""
    url = found.group(0).rstrip(".,;:!?)]}>\"'」』）")
    if not re.match(r"https?://", url, re.IGNORECASE):
        url = "https://" + url
    return url if is_youtube_url(url) else ""


def video_id_of(url: str) -> str:
    """アドレスの中の動画 ID（watch?v=・youtu.be/・shorts/・live/・embed/）。無ければ空。"""
    try:
        parsed = urlparse(url)
    except ValueError:
        return ""
    found = (parse_qs(parsed.query).get("v") or [""])[0]
    if not found:
        parts = [part for part in parsed.path.split("/") if part]
        if (parsed.hostname or "").endswith("youtu.be") and parts:
            found = parts[0]
        elif len(parts) >= 2 and parts[0] in ("shorts", "live", "embed", "v"):
            found = parts[1]
    return found if VIDEO_ID.fullmatch(found) else ""


def is_youtube_url(url: str) -> bool:
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return False
    return parsed.scheme in ("http", "https") and (parsed.hostname or "").lower() in _YT_HOSTS


def ffmpeg_folder() -> str | None:
    """ffmpeg・ffprobe のあるフォルダー（``Y2CONV_FFMPEG``、PC アプリでは取ってきたもの、無ければ PATH から探す）。"""
    fetched = tools.place("ffmpeg")
    return os.environ.get("Y2CONV_FFMPEG") or (str(fetched) if fetched else None)


def ffmpeg_available() -> bool:
    folder = ffmpeg_folder()
    if folder:
        return all(shutil.which(name, path=folder) for name in ("ffmpeg", "ffprobe"))
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


@dataclass
class VideoInfo:
    id: str
    title: str
    uploader: str | None
    duration: int | None
    thumbnail: str | None
    is_live: bool = False
    heights: list[int] = field(default_factory=list)
    best_audio_kbps: int | None = None
    #: 画質ごとの MP4 の大きさの目安（バイト、映像 + 音声）。高さ → バイト。
    sizes: dict[int, int] = field(default_factory=dict)
    #: 元の音声（M4A）の大きさの目安（バイト）。
    audio_bytes: int | None = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "uploader": self.uploader,
            "duration": self.duration,
            "thumbnail": self.thumbnail,
            "is_live": self.is_live,
            "heights": self.heights,
            "best_audio_kbps": self.best_audio_kbps,
            "mp3_bitrates": list(MP3_BITRATES),
            "sizes": {str(height): size for height, size in self.sizes.items()},
            "audio_bytes": self.audio_bytes,
        }


class _Quiet:
    """yt-dlp の出力は画面（標準エラー）でなく logging へ。失敗は例外として届くので、ここでは記録だけ。"""

    def debug(self, message: str) -> None:
        pass

    info = debug

    def warning(self, message: str) -> None:
        log.debug("yt-dlp: %s", message)

    def error(self, message: str) -> None:
        log.info("yt-dlp: %s", clean_error(Exception(message)))


def _base_opts() -> dict:
    opts = {
        "logger": _Quiet(),
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "noprogress": True,
        "socket_timeout": 30,
        "retries": 5,
        "fragment_retries": 5,
        "concurrent_fragment_downloads": 2,
    }
    folder = ffmpeg_folder()
    if folder:
        opts["ffmpeg_location"] = folder
    deno = tools.place("deno")
    if deno:  # PC アプリが取ってきた deno（それ以外は yt-dlp が PATH と PyPI の deno から探す）
        opts["js_runtimes"] = {"deno": {"path": str(deno / "deno.exe")}}
    return opts


def thumbnail_for(video_id: str, found: str | None) -> str | None:
    """YouTube の動画なら i.ytimg.com の 320×180 の絵（ページの CSP はここだけ許す）。それ以外は出さない。"""
    if VIDEO_ID.fullmatch(video_id or "") and found and "ytimg.com/" in found:
        return f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg"
    return None


#: まとめて変換で 1 度に受け付ける動画の数（再生リストもここまで）。
BATCH_MAX = 200


def links_in(text: str) -> list[str]:
    """貼られた文（1 行に 1 つ、空白区切りでも）の YouTube のアドレス。重複は 1 つに。"""
    found: list[str] = []
    for word in re.split(r"\s+", text or ""):
        url = normalize_url(word)
        if url and url not in found:
            found.append(url)
    return found[:BATCH_MAX]


def is_playlist_url(url: str) -> bool:
    """再生リスト（list= があり動画が無いもの、/playlist）か。"""
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    return bool(parse_qs(parsed.query).get("list")) and (parsed.path == "/playlist" or not video_id_of(url))


def playlist_videos(url: str) -> list[dict]:
    """再生リストの動画（{"url", "title"}、並び順、BATCH_MAX まで）。1 本ずつは調べない（extract_flat）。"""
    yt_dlp = _yt_dlp()
    opts = _base_opts() | {"noplaylist": False, "extract_flat": "in_playlist", "playlistend": BATCH_MAX}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as e:
        raise ConvertError(cause(e), clean_error(e)) from e
    videos = []
    for entry in (info or {}).get("entries") or []:
        video_id = str((entry or {}).get("id") or "")
        if VIDEO_ID.fullmatch(video_id):
            videos.append(
                {
                    "url": f"https://www.youtube.com/watch?v={video_id}",
                    "title": str(entry.get("title") or ""),
                    "playlist": str((info or {}).get("title") or ""),
                }
            )
    if not videos:
        raise ConvertError("not_found")
    return videos[:BATCH_MAX]


def fetch_info(url: str) -> VideoInfo:
    """題名・サムネイル・長さと、実際に選べる解像度を調べる。"""
    yt_dlp = _yt_dlp()
    try:
        with yt_dlp.YoutubeDL(_base_opts()) as ydl:
            info = ydl.extract_info(url, download=False)
    except yt_dlp.utils.DownloadError as e:
        raise ConvertError(cause(e), clean_error(e)) from e
    if not isinstance(info, dict):
        raise ConvertError("not_found")
    if info.get("_type") == "playlist":
        entries = [e for e in info.get("entries") or [] if e]
        if not entries:
            raise ConvertError("not_found")
        info = entries[0]

    formats = info.get("formats") or []
    heights = sorted(
        {int(f["height"]) for f in formats if f.get("height") and f.get("vcodec") not in (None, "none")},
        reverse=True,
    )
    abrs = [f.get("abr") for f in formats if f.get("acodec") not in (None, "none") and f.get("abr")]
    duration = int(info["duration"]) if info.get("duration") else None
    audio_bytes, sizes = estimate_sizes(formats, duration)
    video_id = str(info.get("id") or "")
    return VideoInfo(
        id=video_id,
        title=str(info.get("title") or "untitled"),
        uploader=info.get("uploader") or info.get("channel"),
        duration=duration,
        thumbnail=thumbnail_for(video_id, info.get("thumbnail")),
        is_live=bool(info.get("is_live")),
        heights=heights,
        best_audio_kbps=int(max(abrs)) if abrs else None,
        sizes=sizes,
        audio_bytes=audio_bytes,
    )


def _bytes(f: dict, duration: int | None) -> int | None:
    """1 つの形式の大きさ。分かっていなければビットレート × 長さから。"""
    found = f.get("filesize") or f.get("filesize_approx")
    if not found and f.get("tbr") and duration:
        found = f["tbr"] * 125 * duration  # kbps → バイト/秒
    return int(found) if found else None


def estimate_sizes(formats: list[dict], duration: int | None) -> tuple[int | None, dict[int, int]]:
    """(元の音声 M4A の大きさ, 高さごとの MP4 の大きさ)。MP4 はその高さでいちばん大きい映像 + 音声（多めの目安）。"""
    audio = [
        size
        for f in formats
        if f.get("acodec") not in (None, "none")
        and f.get("vcodec") in (None, "none")
        and f.get("ext") == "m4a"
        and (size := _bytes(f, duration))
    ]
    audio_bytes = max(audio) if audio else None
    sizes: dict[int, int] = {}
    for f in formats:
        height = f.get("height")
        if not height or f.get("vcodec") in (None, "none"):
            continue
        size = _bytes(f, duration)
        if not size:
            continue
        if f.get("acodec") in (None, "none"):
            size += audio_bytes or 0
        sizes[int(height)] = max(sizes.get(int(height), 0), size)
    return audio_bytes, dict(sorted(sizes.items(), reverse=True))


def build_opts(
    kind: str,
    outdir: Path,
    *,
    bitrate: int = 320,
    max_height: int | None = None,
    compat: bool = False,
    embed_thumbnail: bool = True,
    section: tuple[float, float] | None = None,
    split_artist: bool = False,
    square_cover: bool = False,
    mono: bool = False,
    level: bool = False,
    fade: float | None = None,
) -> dict:
    """MP3・M4A・MP4 の仕事の yt-dlp の設定。``section``: 切り出す範囲（秒）。
    ``split_artist``（音声）: 「アーティスト - 曲名」の題をタグのアーティストと曲名に分ける（ファイル名はそのまま）。
    ``square_cover``（音声）: 埋め込むサムネを真ん中の正方形に切る（音楽プレーヤーのジャケット）。
    MP3 だけ: ``mono`` 1 チャンネルに、``level`` 音量をそろえる（-14 LUFS）、``fade`` できる音の長さ（秒）で、
    始めと終わりをフェードする。"""
    yt_dlp = _yt_dlp()
    opts = _base_opts()
    opts["outtmpl"] = {"default": str(outdir / "%(title).150B [%(id)s].%(ext)s")}
    opts["windowsfilenames"] = True
    # 生放送は終わらないので取らない
    opts["match_filter"] = yt_dlp.utils.match_filter_func("!is_live")
    if section:
        start, end = section
        if not (0 <= start < end):
            raise ConvertError("bad_option")
        opts["download_ranges"] = yt_dlp.utils.download_range_func(None, [(start, end)])
    postprocessors: list[dict] = []

    if kind == "mp3":
        if bitrate not in MP3_BITRATES:
            raise ConvertError("bad_option")
        opts["format"] = "bestaudio/best"
        postprocessors.append({"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": str(bitrate)})
        shape = sound_shape(mono, level, fade)
        if shape:
            opts["postprocessor_args"] = {"extractaudio+ffmpeg_o": shape}
    elif kind == "m4a":
        # AAC のまま（ffmpeg は入れ物を替えるだけ）。AAC が無い動画だけ変換になる
        opts["format"] = "bestaudio[ext=m4a]/bestaudio/best"
        postprocessors.append({"key": "FFmpegExtractAudio", "preferredcodec": "m4a"})
    elif kind == "mp4":
        if max_height is not None and max_height not in MP4_HEIGHTS:
            raise ConvertError("bad_option")
        h = f"[height<={max_height}]" if max_height else ""
        if compat:
            # H.264 + AAC: どこでも再生できる。無ければほかのもの。
            opts["format"] = f"bv*{h}[vcodec^=avc]+ba[ext=m4a]/bv*{h}+ba[ext=m4a]/bv*{h}+ba/b{h}/bv*+ba/b"
        else:
            # 解像度・フレームレートの高いものから（VP9・AV1 も可）。音声は MP4 に合う AAC を先に。
            opts["format"] = f"bv*{h}+ba[ext=m4a]/bv*{h}+ba/b{h}/bv*+ba/b"
            opts["format_sort"] = ["res", "fps", "hdr:12", "vcodec", "vbr", "acodec"]
        opts["merge_output_format"] = "mp4"
        postprocessors.append({"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"})
    else:
        raise ConvertError("bad_option")

    audio = kind in ("mp3", "m4a")
    if split_artist and audio:
        # ファイル名が決まったあと（post_process）、タグを書く前に。合わない題はそのまま
        from yt_dlp.postprocessor.metadataparser import MetadataParserPP

        postprocessors.append(
            {
                "key": "MetadataParser",
                "when": "post_process",
                "actions": [(MetadataParserPP.Actions.INTERPRET, "title", ARTIST_TITLE)],
            }
        )
    postprocessors.append({"key": "FFmpegMetadata", "add_metadata": True, "add_chapters": True})
    if embed_thumbnail and square_cover and audio:
        opts.setdefault("postprocessor_args", {})["thumbnailsconvertor+ffmpeg_o"] = ["-c:v", "mjpeg", "-vf", SQUARE]
    if embed_thumbnail:
        opts["writethumbnail"] = True
        postprocessors.append({"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
        postprocessors.append({"key": "EmbedThumbnail", "already_have_thumbnail": False})
    opts["postprocessors"] = postprocessors
    return opts


def sound_shape(mono: bool, level: bool, fade: float | None) -> list[str]:
    """MP3 を作るときの ffmpeg の指定。ブラウザーの中の変換（static/js/local.js）と同じ大きさと長さ。"""
    filters = []
    if level:
        filters.append("loudnorm=I=-14:TP=-1:LRA=11")
    if fade and fade > FADE_IN + FADE_OUT:
        filters.append(f"afade=t=in:d={FADE_IN},afade=t=out:st={fade - FADE_OUT:.3f}:d={FADE_OUT}")
    found = ["-af", ",".join(filters)] if filters else []
    if level:
        found += ["-ar", "44100"]  # loudnorm は 192 kHz で答える
    if mono:
        found += ["-ac", "1"]
    return found


#: フェードの長さ（秒）。
FADE_IN, FADE_OUT = 0.5, 2.0
#: 「アーティスト - 曲名」（区切りは - – — のどれか、前後に空白）。
ARTIST_TITLE = r"^(?P<artist>.+?)\s+[-–—]\s+(?P<title>.+)$"
#: 真ん中の正方形に切る ffmpeg のフィルター。
SQUARE = "crop='min(iw,ih)':'min(iw,ih)'"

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
    section: tuple[float, float] | None = None,
    progress: ProgressFn | None = None,
    split_artist: bool = False,
    square_cover: bool = False,
    mono: bool = False,
    level: bool = False,
    fade: float | None = None,
    title: str = "",
    artist: str = "",
) -> Path:
    """取り出して変換し、できた .mp3 / .m4a / .mp4 のパスを返す。``title``・``artist``: タグに書く曲名とアーティスト
    （空なら動画のもの）。"""
    if not ffmpeg_available():
        raise ConvertError("ffmpeg")
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    opts = build_opts(
        kind,
        outdir,
        bitrate=bitrate,
        max_height=max_height,
        compat=compat,
        embed_thumbnail=embed_thumbnail,
        section=section,
        split_artist=split_artist and not (title or artist),
        square_cover=square_cover,
        mono=mono,
        level=level,
        fade=fade,
    )

    if progress:

        def _dl_hook(d: dict) -> None:
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                done = d.get("downloaded_bytes") or 0
                progress(
                    {
                        "stage": "download",
                        "percent": min(100.0, round(done * 100 / total, 1)) if total else None,
                        "speed": d.get("speed"),
                        "eta": d.get("eta"),
                    }
                )
            elif d.get("status") == "finished":
                progress({"stage": "download", "percent": 100.0})

        def _pp_hook(d: dict) -> None:
            if d.get("status") == "started":
                progress({"stage": "convert", "postprocessor": d.get("postprocessor")})

        opts["progress_hooks"] = [_dl_hook]
        opts["postprocessor_hooks"] = [_pp_hook]

    yt_dlp = _yt_dlp()
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            if title or artist:
                ydl.add_post_processor(_tags(title, artist), when="before_dl")
            failed = ydl.download([url])
    except yt_dlp.utils.DownloadError as e:
        raise ConvertError(cause(e), clean_error(e)) from e

    results = sorted(outdir.glob(f"*.{kind}"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not results:
        # match_filter で飛ばされたとき（生放送）は例外にならず、ファイルが無いだけ
        raise ConvertError("live" if not failed else "other")
    return results[0]


def _tags(title: str, artist: str):
    """タグの曲名とアーティストを、直したものにする（yt-dlp は meta_ の付いたものを先に使う）。"""
    from yt_dlp.postprocessor.common import PostProcessor

    class Tags(PostProcessor):
        def run(self, information: dict):
            if title:
                information["meta_title"] = title
            if artist:
                information["meta_artist"] = artist
            return [], information

    return Tags()


def cause(e: Exception) -> str:
    """yt-dlp のエラーの種類（texts.ERRORS のキー）。"""
    said = clean_error(e).lower()
    for code, words in _CAUSES:
        if any(word in said for word in words):
            return code
    return "other"


def clean_error(e: Exception) -> str:
    msg = re.sub(r"\x1b\[[0-9;]*m", "", str(e))
    return msg.removeprefix("ERROR: ").strip()
