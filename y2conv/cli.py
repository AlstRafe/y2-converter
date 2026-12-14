"""Command line interface.

y2conv URL                 # MP3 320kbps
y2conv URL -f mp4          # MP4, highest resolution available
y2conv URL -f mp4 -r 1080 --compat
y2conv serve               # start the web UI
"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .core import MP3_BITRATES, MP4_HEIGHTS, ConvertError, convert, is_youtube_url
from .texts import ERRORS


def _progress(d: dict) -> None:
    if d["stage"] == "download":
        pct = d.get("percent")
        line = f"\rダウンロード中 {pct:5.1f}%" if pct is not None else "\rダウンロード中..."
        sys.stderr.write(line)
        if pct == 100.0:
            sys.stderr.write("\n")
    elif d["stage"] == "convert":
        sys.stderr.write(f"変換中 ({d.get('postprocessor')})\n")
    sys.stderr.flush()


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "serve":
        return _serve(argv[1:])

    p = argparse.ArgumentParser(prog="y2conv", description="YouTube → 高品質 MP3 / MP4")
    p.add_argument("url", help="YouTube の URL")
    p.add_argument("-f", "--format", choices=["mp3", "mp4"], default="mp3", help="出力形式 (既定: mp3)")
    p.add_argument(
        "-b", "--bitrate", type=int, choices=MP3_BITRATES, default=320, help="MP3 ビットレート kbps (既定: 320)"
    )
    p.add_argument(
        "-r", "--resolution", type=int, choices=MP4_HEIGHTS, default=None, help="MP4 の最大解像度 (既定: 最高)"
    )
    p.add_argument(
        "--compat", action="store_true", help="MP4 を H.264+AAC 優先にする (互換性重視、YouTubeでは最大1080p)"
    )
    p.add_argument("--no-thumbnail", action="store_true", help="サムネイルを埋め込まない")
    p.add_argument("-o", "--output", default=".", help="保存先フォルダ (既定: カレント)")
    p.add_argument("--any-site", action="store_true", help="YouTube 以外の URL も許可する")
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    a = p.parse_args(argv)

    if not a.any_site and not is_youtube_url(a.url):
        p.error("YouTube の URL を指定してください (他サイトは --any-site)")
    try:
        path = convert(
            a.url,
            a.format,
            a.output,
            bitrate=a.bitrate,
            max_height=a.resolution,
            compat=a.compat,
            embed_thumbnail=not a.no_thumbnail,
            progress=_progress,
        )
    except ConvertError as e:
        print(
            f"エラー: {ERRORS.get(e.code, ERRORS['other']).format(minutes='-')}\n{e.detail}".rstrip(), file=sys.stderr
        )
        return 1
    print(path)
    return 0


def _serve(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="y2conv serve", description="Web UI を起動")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    a = p.parse_args(argv)
    from waitress import serve

    from y2conv.web import create_app

    print(f"http://{a.host}:{a.port}/ で開いています（Ctrl+C で終了）", file=sys.stderr)
    serve(create_app(), host=a.host, port=a.port, threads=8, ident="y2conv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
