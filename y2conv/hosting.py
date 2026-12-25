"""Home Page のサーバー（homepage/server.py）の 1 サイトとしての Y2 Converter。sites.toml で次のように指定する:

[[site]]
mount = "/y2"
python = "../y2-converter"
entry = "y2conv.hosting:site"

VM では別のプロセス（Home Page の deploy/systemd/homepage-y2.service、優先度を下げてある）で動く。
変換したファイルは ``instance/work``（git の外）に置き、30 分で消す（jobs.py）。"""

from __future__ import annotations

import os
from functools import partial

from y2conv import NAME, ROOT, deployed_version, find, i18n
from y2conv.web import create_app

#: クローラーに触らせないマウント下のパス（API は YouTube を呼ぶ）。
DISALLOW = ("/api/",)


#: サイト一覧の欄に出す使いみち: 何のためか、変換のページで選ばれる値、形式。
USES = (
    ("スマホや車で聴く", "mp3", "MP3"),
    ("講義や会話を小さく", "voice", "声"),
    ("着信音や合図に", "ring", "着信"),
    ("Discord やメールで送る", "send", "送る"),
)


def preview(lang: str = i18n.DEFAULT) -> dict:
    """サイト一覧の欄: 使いみちを選ぶと、その形式が選ばれた状態で開く。"""
    return {
        "title": i18n.text(lang, "手元のファイルを変換"),
        "items": [(i18n.text(lang, what), f"/?side=file&use={use}", i18n.text(lang, code)) for what, use, code in USES],
    }


def site(mount: str = "/y2", host: dict | None = None) -> dict:
    """WSGI の ``app`` と、Home Page のトップに出すもの。``host`` は使わない。"""
    work = os.environ.get("Y2CONV_WORK_DIR") or str(ROOT / "instance" / "work")
    # 公開サイト（VM）は既定で案内だけ: YouTube は VM（と Cloudflare WARP）を bot として断る。変換は PC アプリで
    mode = os.environ.get("Y2CONV_MODE") or "guide"
    return {
        "app": create_app(mount=mount, work=work, mode=mode),
        "name": NAME,
        "subtitle": "動画と音声を MP3・WAV・MP4 に",
        "preview": preview,
        "find": partial(find.find, mode=mode),  # 全サイトの検索（Home Page）への答え
        "disallow": DISALLOW,
        "version": deployed_version,
    }
