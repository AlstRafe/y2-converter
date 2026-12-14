"""Y2 Converter: YouTube のリンクから高品質の MP3・MP4 を作る（yt-dlp + ffmpeg）。Web の画面とコマンドライン。"""

from __future__ import annotations

from pathlib import Path

__version__ = "0.2.0"
NAME = "Y2 Converter"
#: このパッケージ（テンプレート・静的ファイル・BudouX のモデル）と、リポジトリの最上位（changes.json・.git）。
PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parent


def deployed_version() -> str:
    """チェックアウトしているコミット（VM は master に合わせる）。これが変わると Home Page のサーバーが新しいコードで
    起動し直す。数秒ごとに git を起動しないよう、.git を直接読む（VAL Tracker の paths.deployed_version と同じ）。"""
    git = ROOT / ".git"
    try:
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            return head
        ref = head[5:]
        loose = git / ref
        if loose.is_file():
            return loose.read_text(encoding="utf-8").strip()
        for line in (git / "packed-refs").read_text(encoding="utf-8").splitlines():
            if line.endswith(" " + ref):
                return line.split(" ", 1)[0]
    except OSError:
        pass
    return ""
