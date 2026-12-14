"""Home Page のサーバー（homepage/server.py）の 1 サイトとしての Y2 Converter。sites.toml で次のように指定する:

[[site]]
mount = "/y2"
python = "../y2-converter"
entry = "y2conv.hosting:site"

VM では別のプロセス（Home Page の deploy/systemd/homepage-y2.service、優先度を下げてある）で動く。
変換したファイルは ``instance/work``（git の外）に置き、30 分で消す（jobs.py）。"""

from __future__ import annotations

import os

from y2conv import NAME, ROOT, deployed_version
from y2conv.web import create_app

#: クローラーに触らせないマウント下のパス（API は YouTube を呼ぶ）。
DISALLOW = ("/api/",)


def site(mount: str = "/y2", host: dict | None = None) -> dict:
    """WSGI の ``app`` と、Home Page のトップに出すもの。``host`` は使わない。"""
    work = os.environ.get("Y2CONV_WORK_DIR") or str(ROOT / "instance" / "work")
    return {
        "app": create_app(mount=mount, work=work),
        "name": NAME,
        "subtitle": "YouTube を MP3・MP4 に",
        "disallow": DISALLOW,
        "version": deployed_version,
    }
