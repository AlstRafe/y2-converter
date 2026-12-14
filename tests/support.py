"""テストの共通部品: ffmpeg で作った見本の動画をこの PC の HTTP で配る（YouTube にはつながない）。"""

from __future__ import annotations

import functools
import http.server
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

needs_ffmpeg = unittest.skipIf(shutil.which("ffmpeg") is None, "ffmpeg がない")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass  # yt-dlp closes the connection early on purpose (BrokenPipeError)


class MediaServer:
    """1280×720・3 秒の H.264 + AAC の動画を配る。yt-dlp の汎用の読み取りでファイルの URL をそのまま扱える。"""

    def __init__(self):
        self.folder = tempfile.TemporaryDirectory()
        root = Path(self.folder.name)
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=1280x720:rate=30:duration=3",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:duration=3:sample_rate=48000",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-c:a",
                "aac",
                "-shortest",
                # 索引を先頭に: この HTTP は Range に答えないので、切り出し（ffmpeg が読む）は頭から順に読む
                "-movflags",
                "+faststart",
                str(root / "sample.mp4"),
            ],
            check=True,
        )
        handler = functools.partial(Quiet, directory=str(root))
        self.server = Server(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/sample.mp4"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.folder.cleanup()
