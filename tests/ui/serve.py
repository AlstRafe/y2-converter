"""ブラウザーの確認（tests/ui/check.js）用のサーバー: YouTube にはつながず、作りものの情報と変換で答える。

    python tests/ui/serve.py 5077 [--mode pc|guide]

``--mode``: PC アプリの中（pc）か公開のサイト（guide）として。既定は自分で動かすサーバー（server）。"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from waitress import serve

from y2conv import core, jobs
from y2conv.web import create_app


def fetch(url: str) -> core.VideoInfo:
    return core.VideoInfo(
        "dQw4w9WgXcQ",
        "見本の動画 · Sample video with a rather long title to see how it wraps",
        "Sample channel",
        213,
        None,
        heights=[2160, 1440, 1080, 720, 480, 360],
        best_audio_kbps=129,
        sizes={
            2160: 1_450_000_000,
            1440: 520_000_000,
            1080: 98_000_000,
            720: 41_000_000,
            480: 18_000_000,
            360: 11_000_000,
        },
        audio_bytes=3_450_000,
    )


def convert(url, kind, folder, progress=None, **options):
    for percent in (10.0, 45.0, 80.0, 100.0):
        progress({"stage": "download", "percent": percent, "speed": 1e6, "eta": 2})
        for _ in range(40 if "slowslowslo" in url else 1):  # 途中でやめる・離れて戻るための、遅い動画
            time.sleep(0.3)
            progress({"stage": "download", "percent": percent, "speed": 1e6, "eta": 2})
    progress({"stage": "convert"})
    time.sleep(0.3)
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"Sample [dQw4w9WgXcQ].{kind}"
    out.write_bytes(b"0" * 3_400_000)
    return out


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5077
    mode = sys.argv[sys.argv.index("--mode") + 1] if "--mode" in sys.argv else "server"
    work = Path(tempfile.mkdtemp())
    keep = work / "Downloads" if mode == "pc" else None  # PC アプリ: 保存先は作りもの、開くのは記録だけ
    app = create_app(
        runner=jobs.Jobs(work, convert=convert, fetch=fetch, keep=keep),
        mode=mode,
        keep=keep,
        opener=lambda path, how: print(f"open {how}: {path}", flush=True),
        pick_folder=lambda start: str(work / "Music"),
        playlist=lambda url: [
            {"url": f"https://www.youtube.com/watch?v={n * 11}", "title": f"Sample {n}"} for n in "abc"
        ],
    )
    inner = app.wsgi_app

    def wrapped(environ, start_response):
        environ["homepage.home"] = "/"
        return inner(environ, start_response)

    app.wsgi_app = wrapped
    serve(app, host="127.0.0.1", port=port, threads=8)


if __name__ == "__main__":
    main()
