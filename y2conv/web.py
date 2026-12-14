"""Web の画面と API（Flask、WSGI）。Home Page のサーバーの 1 サイト（hosting.py）としても、単独（``y2conv serve``）でも動く。

    GET  /                          変換のページ（``?url=`` で最初から読み込む。サイト一覧のカードの欄から来る）
    GET  /changes                   リリースノート
    POST /api/info      {url}                                   -> 題名・サムネイル・長さ・選べる画質
    POST /api/convert   {url, format, bitrate, max_height, compat} -> {"id": …}
    GET  /api/jobs/<id>                                         -> 進み具合（順番待ち・%・残り時間）
    GET  /api/jobs/<id>/file                                    -> できたファイル

API の失敗は ``{"error": 種類, "message": 画面の言語の文}``。POST は JSON だけ受け付け、ほかのサイトからの
リクエスト（Sec-Fetch-Site: cross-site）は断る。訪問者か持ち主かは Home Page のサーバーが付ける印
（``homepage.visitor``）で見分ける。単独で動かすときは開いた人が持ち主。
"""

from __future__ import annotations

import gzip
import hashlib
import ipaddress
import json
import logging
import threading
from functools import cache
from pathlib import Path

from flask import Flask, Response, abort, g, jsonify, redirect, render_template, request, send_file, url_for
from werkzeug.exceptions import HTTPException

from y2conv import NAME, PACKAGE, ROOT, changes, core, i18n, jobs, phrases, theme
from y2conv.texts import ERRORS

log = logging.getLogger("y2conv")

VISITOR_KEY = "homepage.visitor"
REPOSITORY = "https://github.com/AlstRafe/y2-converter"
#: サムネイルは YouTube の画像サーバーから（core.thumbnail_for）。
CSP = "; ".join(
    [
        "default-src 'self'",
        f"script-src 'self' {theme.THEME_HASH}",
        "style-src 'self'",
        "img-src 'self' data: https://i.ytimg.com",
        "connect-src 'self'",
        "font-src 'self'",
        "media-src 'none'",
        "object-src 'none'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
        "form-action 'self'",
    ]
)
HEADERS = (
    ("Content-Security-Policy", CSP),
    ("X-Content-Type-Options", "nosniff"),
    ("X-Frame-Options", "DENY"),
    ("Referrer-Policy", "same-origin"),
    ("Cross-Origin-Opener-Policy", "same-origin"),
    ("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=()"),
)
#: gzip にするもの（これより小さいものはそのまま）。
GZIP_TYPES = ("text/html", "text/css", "text/javascript", "application/javascript", "application/json", "image/svg+xml")
GZIP_MIN = 1024
URL_CHARACTERS = 2000
#: リリースノートの「最近の変更」に出す行数。
RECENT = 3


def create_app(mount: str = "", work: Path | None = None, runner: jobs.Jobs | None = None) -> Flask:
    app = Flask(__name__, static_folder=str(PACKAGE / "static"), template_folder=str(PACKAGE / "templates"))
    app.config.update(
        MAX_CONTENT_LENGTH=16 * 1024,
        SEND_FILE_MAX_AGE_DEFAULT=None,
        JSON_AS_ASCII=False,
    )
    app.json.ensure_ascii = False
    queue = runner or jobs.Jobs(work or jobs.default_work())
    app.extensions["y2conv.jobs"] = queue
    zipped: dict = {}
    zipped_lock = threading.Lock()

    # --- 言語・持ち主 ------------------------------------------------------

    @app.before_request
    def _language():
        asked = i18n.asked(request.environ)
        if asked:  # Home Page のサーバーがこちらより先に答える。単独で動かすときは同じようにする
            code, rest = asked
            response = redirect(request.base_url + (f"?{rest}" if rest else ""), 303)
            response.headers.add("Set-Cookie", i18n.cookie_header(code, request.is_secure))
            return response
        g.lang = i18n.chosen(request.environ)
        return None

    @app.context_processor
    def _page():
        lang = g.get("lang", i18n.DEFAULT)
        return {
            "lang": lang,
            "locale": i18n.LOCALES[lang],
            "t": lambda ja, **values: i18n.text(lang, ja, **values),
            "site_name": NAME,
            "home": request.environ.get("homepage.home", ""),
            "theme_script": theme.THEME_SCRIPT,
            "theme_button": theme.button(lang),
            "language_menu": i18n.menu(lang),
            "asset": asset,
            "repository": REPOSITORY,
        }

    # --- ページ -------------------------------------------------------------

    @app.get("/")
    def top():
        lang = g.lang
        owner = is_owner()
        limits = jobs.OWNER if owner else jobs.VISITOR
        lines = changes.read(ROOT)[:RECENT]
        words = {key: say(lang, key, limits) for key in ERRORS}
        words.update(
            {
                key: i18n.text(lang, ja)
                for key, ja in {
                    "loading": "動画の情報を読み込んでいます（数秒〜30 秒）",
                    "queued": "順番待ち",
                    "queued_n": "順番待ち（前に {n} 件）",
                    "downloading": "ダウンロード中",
                    "converting": "変換中",
                    "left": "残り {time}",
                    "done": "完成しました",
                    "download": "ダウンロード",
                    "expires": "{minutes} 分後にサーバーから消えます",
                    "best": "最高",
                    "source_kbps": "元の音声は約 {kbps} kbps です。320 kbps にしても元より良くはなりませんが、変換で失うものがいちばん少なくなります。",
                    "busy": "今 {n} 件が変換中か順番待ちです",
                }.items()
            }
        )
        return render_template(
            "index.html",
            owner=owner,
            can_convert=owner or jobs.VISITORS != "off",
            limits=limits,
            visitor_limits=jobs.VISITOR,
            minutes=(jobs.VISITOR.seconds or 0) // 60,
            words=json.dumps(words, ensure_ascii=False).replace("</", "<\\/"),
            start_url=(request.args.get("url") or "")[:URL_CHARACTERS],
            recent=[(line, changes.text(line, lang), changes.KIND_NAMES[line["kind"]][lang]) for line in lines],
        )

    @app.get("/changes")
    def changes_page():
        lang = g.lang
        lines = changes.read(ROOT)
        days = [
            (day, [(changes.text(line, lang), changes.KIND_NAMES[line["kind"]][lang], line["pr"]) for line in found])
            for day, found in changes.by_day(lines)
        ]
        return render_template("changes.html", days=days, title=changes.TITLE[lang])

    # --- API ----------------------------------------------------------------

    @app.post("/api/info")
    def info():
        url = _url()
        try:
            found = queue.info(url, client(), is_owner())
        except jobs.Busy as e:
            return failure(e.code, 429)
        except core.ConvertError as e:
            if e.detail:
                log.info("y2conv info %s: %s", e.code, e.detail)
            return failure(e.code, 422)
        answer = found.to_dict()
        limits = jobs.OWNER if is_owner() else jobs.VISITOR
        answer["limits"] = limits.to_dict()
        answer["load"] = queue.load()
        return jsonify(answer)

    @app.post("/api/convert")
    def convert():
        url = _url()
        if not is_owner() and jobs.VISITORS == "off":
            return failure("owner_only", 403)
        body = _body()
        kind = body.get("format", "mp3")
        bitrate = body.get("bitrate", 320)
        height = body.get("max_height")
        if kind not in ("mp3", "mp4") or bitrate not in core.MP3_BITRATES:
            return failure("bad_option", 400)
        if height is not None and height not in core.MP4_HEIGHTS:
            return failure("bad_option", 400)
        options = {"bitrate": bitrate}
        if kind == "mp4":
            options.update(max_height=height, compat=body.get("compat") is True)
        try:
            job = queue.start(url, kind, client(), jobs.OWNER if is_owner() else jobs.VISITOR, **options)
        except jobs.Busy as e:
            return failure(e.code, 429)
        except core.ConvertError as e:
            return failure(e.code, 422)
        return jsonify({"id": job.id}), 202

    @app.get("/api/jobs/<job_id>")
    def job_state(job_id: str):
        queue.cleanup()
        job = queue.get(job_id)
        if job is None:
            return failure("gone", 404)
        state = job.public(queue.ahead(job))
        if job.error:
            state["message"] = say(g.lang, job.error, jobs.OWNER if is_owner() else jobs.VISITOR)
        return jsonify(state)

    @app.get("/api/jobs/<job_id>/file")
    def job_file(job_id: str):
        job = queue.get(job_id)
        if job is None or job.status != "done" or job.file is None or not job.file.exists():
            return failure("gone", 404)
        kind = "audio/mpeg" if job.kind == "mp3" else "video/mp4"
        response = send_file(job.file, mimetype=kind, as_attachment=True, download_name=job.file.name, max_age=0)
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True, "ffmpeg": core.ffmpeg_available(), "load": queue.load()})

    def _body() -> dict:
        if not request.is_json:
            abort(415)
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            abort(400)
        return body

    def _url() -> str:
        if request.headers.get("Sec-Fetch-Site", "") == "cross-site":
            abort(403)
        url = _body().get("url")
        url = url.strip() if isinstance(url, str) else ""
        if not url or len(url) > URL_CHARACTERS or not core.is_youtube_url(url):
            abort(failure("bad_url", 400))
        return url

    # --- 失敗のページ --------------------------------------------------------

    @app.errorhandler(HTTPException)
    def _http_error(error: HTTPException):
        if request.path.startswith("/api/"):
            return failure("bad_option" if error.code != 404 else "gone", error.code or 400)
        lang = g.get("lang") or i18n.chosen(request.environ)
        g.lang = lang
        return render_template("error.html", code=error.code), error.code

    # --- すべての答えに ------------------------------------------------------

    @app.after_request
    def _finish(response: Response):
        for name, value in HEADERS:
            response.headers.setdefault(name, value)
        if response.mimetype == "text/html" and response.status_code != 304:
            response.set_data(phrases.mark_page(response.get_data(as_text=True), g.get("lang", i18n.DEFAULT)))
        if request.endpoint == "static" and request.args.get("v"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return _gzip(response, zipped, zipped_lock)

    return app


# --- 補助 -------------------------------------------------------------------


def is_owner() -> bool:
    return not request.environ.get(VISITOR_KEY, False)


def client() -> str:
    """訪問者を見分けるアドレス。Caddy の後ろでは X-Forwarded-For の最後（Caddy が付けたもの）。"""
    remote = request.environ.get("REMOTE_ADDR", "")
    forwarded = request.headers.get("X-Forwarded-For", "")
    try:
        loopback = ipaddress.ip_address(remote).is_loopback
    except ValueError:
        loopback = False
    if loopback and forwarded:
        return forwarded.split(",")[-1].strip()[:64]
    return remote


def say(lang: str, code: str, limits: jobs.Limits) -> str:
    minutes = (limits.seconds or jobs.VISITOR_SECONDS) // 60
    return i18n.text(lang, ERRORS.get(code, ERRORS["other"]), minutes=minutes)


def failure(code: str, status: int):
    lang = g.get("lang") or i18n.chosen(request.environ)
    limits = jobs.OWNER if is_owner() else jobs.VISITOR
    response = jsonify({"error": code, "message": say(lang, code, limits)})
    response.status_code = status
    return response


def asset(name: str, external: bool = False) -> str:
    return url_for("static", filename=name, v=_stamp(name), _external=external)


@cache
def _stamp(name: str) -> str:
    try:
        return hashlib.sha256((PACKAGE / "static" / name).read_bytes()).hexdigest()[:10]
    except OSError:
        return "0"


def _gzip(response: Response, kept: dict, lock: threading.Lock) -> Response:
    if (
        response.status_code != 200
        or response.mimetype not in GZIP_TYPES
        or "gzip" not in request.headers.get("Accept-Encoding", "")
        or "Content-Encoding" in response.headers
    ):
        return response
    response.direct_passthrough = False
    data = response.get_data()
    response.close()  # a file's handle (send_file)
    if len(data) < GZIP_MIN:
        return response
    key = (request.path, request.args.get("v")) if request.endpoint == "static" else None
    with lock:
        packed = kept.get(key) if key else None
    if packed is None:
        packed = gzip.compress(data, 6, mtime=0)
        if key:
            with lock:
                kept[key] = packed
    response.set_data(packed)
    response.headers["Content-Encoding"] = "gzip"
    response.headers.add("Vary", "Accept-Encoding")
    return response
