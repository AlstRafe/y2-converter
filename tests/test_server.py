import time

from fastapi.testclient import TestClient

import y2conv.server as server

from .conftest import needs_ffmpeg

client = TestClient(server.app)


def test_index_served():
    r = client.get("/")
    assert r.status_code == 200 and "y2" in r.text


def test_rejects_non_youtube():
    r = client.post("/api/info", json={"url": "https://example.com/video"})
    assert r.status_code == 400
    r = client.post("/api/convert", json={"url": "https://example.com/video", "format": "mp3"})
    assert r.status_code == 400


def test_unknown_job():
    assert client.get("/api/jobs/nope").status_code == 404


@needs_ffmpeg
def test_full_flow(media_server, tmp_path, monkeypatch):
    monkeypatch.setattr(server, "ALLOW_ANY_SITE", True)
    monkeypatch.setattr(server, "WORK_DIR", tmp_path)
    info = client.post("/api/info", json={"url": media_server}).json()
    assert info["title"] == "sample" and info["mp3_bitrates"][0] == 320
    job_id = client.post("/api/convert", json={"url": media_server, "format": "mp4", "max_height": 720}).json()["job_id"]
    for _ in range(120):
        st = client.get(f"/api/jobs/{job_id}").json()
        if st["status"] in ("done", "error"):
            break
        time.sleep(0.25)
    assert st["status"] == "done", st
    r = client.get(f"/api/jobs/{job_id}/file")
    assert r.status_code == 200 and r.headers["content-type"] == "video/mp4"
    assert len(r.content) == st["size"]
