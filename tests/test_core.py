import json
import subprocess

import pytest

from y2conv.core import ConvertError, build_opts, convert, fetch_info, is_youtube_url

from .conftest import needs_ffmpeg


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ",
    "https://m.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://www.youtube.com/shorts/abcdefghijk",
    "  https://youtube.com/watch?v=dQw4w9WgXcQ  ",
])
def test_youtube_urls_accepted(url):
    assert is_youtube_url(url)


@pytest.mark.parametrize("url", [
    "", "not a url", "ftp://youtube.com/x", "https://evil.com/youtube.com",
    "https://youtube.com.evil.com/watch?v=x", "file:///etc/passwd",
])
def test_other_urls_rejected(url):
    assert not is_youtube_url(url)


def test_mp3_opts(tmp_path):
    o = build_opts("mp3", tmp_path, bitrate=320)
    assert o["format"] == "bestaudio/best"
    ext = next(p for p in o["postprocessors"] if p["key"] == "FFmpegExtractAudio")
    assert ext["preferredcodec"] == "mp3" and ext["preferredquality"] == "320"
    assert o["noplaylist"] is True


def test_mp4_opts_height_and_compat(tmp_path):
    o = build_opts("mp4", tmp_path, max_height=1080)
    assert "[height<=1080]" in o["format"] and o["merge_output_format"] == "mp4"
    c = build_opts("mp4", tmp_path, max_height=1080, compat=True)
    assert "[vcodec^=avc]" in c["format"]


def test_bad_options(tmp_path):
    with pytest.raises(ConvertError):
        build_opts("wav", tmp_path)
    with pytest.raises(ConvertError):
        build_opts("mp3", tmp_path, bitrate=999)


def _probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout
    return json.loads(out)


@needs_ffmpeg
def test_info(media_server):
    info = fetch_info(media_server)
    # Direct file URLs carry no format list; YouTube URLs do.
    assert info.title == "sample"
    assert info.heights in ([], [720])


@needs_ffmpeg
def test_convert_mp3_320(media_server, tmp_path):
    events = []
    out = convert(media_server, "mp3", tmp_path, bitrate=320, progress=events.append)
    assert out.suffix == ".mp3"
    p = _probe(out)
    audio = [s for s in p["streams"] if s["codec_type"] == "audio"][0]
    assert audio["codec_name"] == "mp3"
    assert int(audio["bit_rate"]) == 320000
    assert any(e["stage"] == "convert" for e in events)


@needs_ffmpeg
def test_convert_mp4(media_server, tmp_path):
    out = convert(media_server, "mp4", tmp_path)
    assert out.suffix == ".mp4"
    p = _probe(out)
    kinds = {s["codec_type"] for s in p["streams"]}
    assert {"video", "audio"} <= kinds
    video = [s for s in p["streams"] if s["codec_type"] == "video"][0]
    assert video["height"] == 720


def test_convert_error_is_clean(tmp_path):
    with pytest.raises(ConvertError):
        convert("http://127.0.0.1:9/nothing.mp4", "mp3", tmp_path)
