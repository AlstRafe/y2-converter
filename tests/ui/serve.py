"""ブラウザーの確認（tests/ui/check.js）用のサーバー: YouTube にはつながず、作りものの情報と変換で答える。

    python tests/ui/serve.py 5077 [--visitor]

``--visitor``: 公開の名前から来た訪問者として扱う（上限つき）。"""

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
        time.sleep(0.3)
    progress({"stage": "convert"})
    time.sleep(0.3)
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"Sample [dQw4w9WgXcQ].{kind}"
    out.write_bytes(b"0" * 3_400_000)
    return out


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5077
    visitor = "--visitor" in sys.argv
    app = create_app(runner=jobs.Jobs(Path(tempfile.mkdtemp()), convert=convert, fetch=fetch))
    inner = app.wsgi_app

    def wrapped(environ, start_response):
        if visitor:
            environ["homepage.visitor"] = True
        environ["homepage.home"] = "/"
        return inner(environ, start_response)

    app.wsgi_app = wrapped
    serve(app, host="127.0.0.1", port=port, threads=8)


if __name__ == "__main__":
    main()
