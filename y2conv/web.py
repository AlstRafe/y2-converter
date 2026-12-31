"""Web の画面と API（Flask、WSGI）。Home Page のサーバーの 1 サイト（hosting.py）としても、単独（``y2conv serve``）でも動く。

    GET  /                          変換のページ（``?url=`` で最初から読み込む。サイト一覧のカードの欄から来る）
    GET  /changes                   リリースノート
    GET  /watch?v=… /shorts/… /live/… /embed/… /<動画 ID>
                                    YouTube のアドレスの「www.youtube.com」をこのサイトに置き換えて来たとき → /?url=
    GET  /manifest.webmanifest      ホーム画面に追加したとき用。スマホの「共有」から ``/?text=…`` で開ける
    POST /api/info      {url}                                   -> 題名・サムネイル・長さ・選べる画質・大きさの目安
    POST /api/convert   {url, format, bitrate, max_height, compat, start, end} -> {"id": …}
    GET  /api/jobs/<id>                                         -> 進み具合（順番待ち・%・残り時間）
    GET  /api/jobs/<id>/file                                    -> できたファイル

API の失敗は ``{"error": 種類, "message": 画面の言語の文}``。POST は JSON だけ受け付け、ほかのサイトからの
リクエスト（Sec-Fetch-Site: cross-site）は断る。変換するのは持ち主だけ（PC アプリか、自分で動かすサーバー）なので
上限は無い。公開のサイトは mode "guide" で、API は app_only を返す。
"""

from __future__ import annotations

import gzip
import hashlib
import html
import json
import logging
import mimetypes
import re
import threading
from functools import cache
from pathlib import Path

from flask import Flask, Response, abort, g, jsonify, redirect, render_template, request, send_file, url_for
from markupsafe import Markup
from werkzeug.exceptions import HTTPException
from werkzeug.routing import BaseConverter

from y2conv import NAME, PACKAGE, ROOT, changes, core, i18n, jobs, phrases, theme
from y2conv.texts import ERRORS
from y2conv.watch import HOURS, Watcher

log = logging.getLogger("y2conv")

REPOSITORY = "https://github.com/AlstRafe/y2-converter"
#: サムネイルは YouTube の画像サーバーから（core.thumbnail_for）。手元のファイルの変換（static/js/local.js）は
#: WebAssembly（MP3 のエンコーダー）を Web Worker で動かし、選んだファイルとできたファイルを blob: で鳴らす。
CSP = "; ".join(
    [
        "default-src 'self'",
        f"script-src 'self' 'wasm-unsafe-eval' {theme.THEME_HASH}",
        "worker-src 'self'",
        "style-src 'self'",
        "img-src 'self' data: blob: https://i.ytimg.com",
        "connect-src 'self'",
        "font-src 'self'",
        "media-src 'self' blob:",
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
# Windows はレジストリの値を使い、text/plain のことがある。nosniff なので、それではスクリプトが動かない
mimetypes.add_type("text/javascript", ".js")

#: gzip にするもの（これより小さいものはそのまま）。
GZIP_TYPES = ("text/html", "text/css", "text/javascript", "application/javascript", "application/json", "image/svg+xml")
GZIP_MIN = 1024
URL_CHARACTERS = 2000
TAG_CHARACTERS = 200
#: リリースノートの「最近の変更」に出す行数。
RECENT = 3
#: これより短い文は、ボタンや欄の名前（1 行に収めるもの）。
SENTENCE = 15


class VideoIdConverter(BaseConverter):
    """``/<video:id>``: YouTube の動画 ID（11 文字）だけ。"""

    regex = r"[A-Za-z0-9_-]{11}"


#: どこで変換するか（create_app の ``mode``）:
#: "server" ここ（自分で動かすサーバー、python -m y2conv web）。"pc" PC アプリ（Home Page の Hangar）の中で、この PC
#: で。"guide" 公開サイト（VM）: YouTube がデータセンターからの取得を bot として断るので変換せず、PC アプリへ案内する。
MODES = ("server", "pc", "guide")
#: PC アプリのダウンロードページ（Home Page の /app）。サイト一覧の外で動くときはリリースのページ。
APP_PAGE = "/app"
APP_RELEASE = "https://github.com/AlstRafe/home-page/releases/tag/app"


def create_app(
    mount: str = "",
    work: Path | None = None,
    runner: jobs.Jobs | None = None,
    mode: str = "server",
    keep: Path | None = None,
    opener=None,
    on_done=None,
    pick_folder=None,
    playlist=core.playlist_videos,
    busy=None,
    in_front=None,
    watch: bool = True,
) -> Flask:
    """``keep``（PC アプリ）: できたファイルを移す保存先（既定はこの PC のダウンロード）。``opener(path, how)``: ファイルを
    開く（how "open"）か、エクスプローラーで選んだ状態で見せる（"show"）か、フォルダーを開く（"folder"）。
    ``on_done(job)``: 変換が終わったら（PC アプリの通知。jobs.Jobs）。``pick_folder(start)``: Windows のフォルダーを
    選ぶ画面（PC アプリ）: 選んだフォルダーか None。``playlist(url)``: 再生リストの動画（まとめて変換）。
    ``busy()``（PC アプリ）: 試合中かゲームが前面: 次の変換と再生リストの見回りを待たせる。``in_front()``: ゲームが前面
    （変換後にフォルダーを自動で開かない）。``watch``: 再生リストの見回りを動かす（PC アプリ）。"""
    if mode not in MODES:
        raise ValueError(f"mode: {mode}")
    if mode == "pc":
        keep = keep or jobs.downloads()
        opener = opener or open_on_pc
    app = Flask(__name__, static_folder=str(PACKAGE / "static"), template_folder=str(PACKAGE / "templates"))
    app.config.update(
        MAX_CONTENT_LENGTH=16 * 1024,
        SEND_FILE_MAX_AGE_DEFAULT=None,
        JSON_AS_ASCII=False,
    )
    app.json.ensure_ascii = False
    app.url_map.converters["video"] = VideoIdConverter
    queue = runner or jobs.Jobs(
        work or jobs.default_work(),
        keep=keep if mode == "pc" else None,
        on_done=on_done,
        busy=busy if mode == "pc" else None,
    )
    if mode == "pc":
        told = queue.on_done

        def finished(job) -> None:
            """変換が終わった: 選んでいればフォルダーで見せ（ゲームが前面のときは見せない）、アプリに知らせる。"""
            if job.status == "done" and job.kept and job.file is not None and opener is not None:
                if queue.prefs()["auto_open"] and not (in_front is not None and in_front()):
                    opener(job.file, "show")
            if told is not None:
                told(job)

        queue.on_done = finished
    app.extensions["y2conv.jobs"] = queue
    watcher = Watcher(queue, playlist=playlist, busy=busy) if mode == "pc" else None
    app.extensions["y2conv.watch"] = watcher
    if watcher is not None and watch:
        watcher.start()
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
            # label の中の短い文は 1 行のままにする（mark_page）。それでも折り返してよい見出しだけ、これを通す
            "phrased": lambda text: Markup(phrases.mark(text, lang)),
            "site_name": NAME,
            "home": request.environ.get("homepage.home", ""),
            "theme_script": theme.THEME_SCRIPT,
            "theme_button": theme.button(lang),
            "language_menu": i18n.menu(lang),
            "asset": asset,
            "repository": REPOSITORY,
            "mode": mode,
            "can_choose": pick_folder is not None,
        }

    # --- ページ -------------------------------------------------------------

    @app.get("/")
    def top():
        lang = g.lang
        # アプリだけの変更は、アプリの中で（全部はリリースノートのページに）
        lines = [line for line in changes.read(ROOT) if mode == "pc" or not line["app"]][:RECENT]
        words = {key: say(lang, key) for key in ERRORS}
        words.update(
            {
                key: i18n.text(lang, ja)
                for key, ja in {
                    "loading": "動画の情報を読み込んでいます（数秒〜30 秒）",
                    "reading": "ファイルを読んでいます",
                    "listen": "聴く",
                    "pause": "止める",
                    "convert": "変換する",
                    "convert_n": "{n} 本を変換する",
                    "convert_joined": "{n} 本をつないで変換する",
                    "no_room": "長すぎます",
                    "level_now": "いま {n} LUFS",
                    "took": "{n} 秒で変換",
                    "save": "保存",
                    "share": "共有",
                    "sample_name": "見本の音",
                    "no_sound": "音声なし",
                    "no_picture": "映像なし",
                    "no_encoder": "このブラウザは非対応",
                    "no_fit": "MP4 に入らない映像",
                    "no_decoder": "音声を読めません",
                    "no_preview": "このファイルは、このブラウザでは再生できません。変換はできます。",
                    "unreadable": "動画か音声のファイルとして読めませんでした。",
                    "readable": "読めるファイル",
                    "too_big": "大きすぎて、このブラウザでは作れません。範囲を短くしてください。",
                    "too_long": "この長さでは、選んだ MB に収まりません。範囲を短くするか、上限を大きくしてください。",
                    "bad_image": "画像として読めませんでした。",
                    "copy": "リンクをコピー",
                    "copied": "コピーしました",
                    "hand_empty": "リンクの欄に貼ると、動画のリンクだけにして写せます。",
                    "queued": "順番待ち",
                    "queued_n": "順番待ち（前に {n} 件）",
                    "waiting": "ほかに {n} 件が順番待ち",
                    "preparing": "初回の準備中（変換の道具を取ってきています）",
                    "downloading": "ダウンロード中",
                    "converting": "変換中",
                    "left": "残り {time}",
                    "done": "完成しました",
                    "download": "ダウンロード",
                    "expires": "{minutes} 分後に消えます。保存してください",
                    "best": "最高",
                    "source_kbps": "もとの音声は約 {kbps} kbps。320 kbps にすると、変換で失うものがいちばん少なくなります。",
                    "busy": "今 {n} 件が変換中か順番待ちです",
                    "bad_range": "終わりは始まりより後にしてください",
                    "range_note": "{length} を切り出します",
                    "paste_failed": "貼り付けを読めませんでした。欄に長押しで貼ってください。",
                    "saved": "保存しました",
                    "open": "開く",
                    "show": "フォルダーで表示",
                    "missing": "移動か削除されています",
                    "batch_found": "{n} 本を順に変換します",
                    "batch_done": "{done} / {n} 本が終わりました",
                    "folder_changed": "保存先を変えました",
                    "paused": "試合が終わったら始めます",
                    "same_as_all": "全部と同じ",
                    "watch_added": "見回りに加えました",
                    "watch_checked": "{n} 本を変換に回しました",
                    "watch_next": "次は {time}",
                    "watch_seen": "{n} 本を確認済み",
                    "check_now": "今すぐ見る",
                    "remove": "外す",
                    "move_up": "上へ",
                    "saved_choice": "保存しました",
                }.items()
            }
        )
        return render_template(
            "index.html",
            app_page=(request.environ.get("homepage.home", "").rstrip("/") + APP_PAGE)
            if request.environ.get("homepage.home")
            else APP_RELEASE,
            words=json.dumps({key: broken(text, lang) for key, text in words.items()}, ensure_ascii=False).replace(
                "</", "<\\/"
            ),
            start_url=start_url(),
            first_side=first_side(mode),
            shortcut_host=request.host + request.script_root,
            recent=[(line, changes.text(line, lang), changes.KIND_NAMES[line["kind"]][lang]) for line in lines],
        )

    # 「www.youtube.com」をこのサイトに置き換えたアドレス（…/y2/watch?v=…）。読み込んだ状態のページへ
    @app.get("/watch")
    def watch():
        found = core.video_id_of("https://www.youtube.com/watch?" + request.query_string.decode("latin-1"))
        return to_top(found)

    @app.get("/shorts/<video:video_id>")
    @app.get("/live/<video:video_id>")
    @app.get("/embed/<video:video_id>")
    @app.get("/<video:video_id>")
    def by_id(video_id: str):
        return to_top(video_id)

    def to_top(video_id: str):
        if not video_id:
            return redirect(url_for("top"), 302)
        return redirect(url_for("top", url=f"https://www.youtube.com/watch?v={video_id}"), 302)

    @app.get("/manifest.webmanifest")
    def manifest():
        lang = g.lang
        top_url = url_for("top")
        body = {
            "name": NAME,
            "short_name": "Y2",
            "description": i18n.text(lang, "動画と音声を MP3・WAV・MP4 に"),
            "lang": lang,
            "start_url": top_url,
            "scope": top_url,
            "display": "standalone",
            "background_color": "#f1f2ee",
            "theme_color": "#ffd400",
            "icons": [
                {"src": asset("icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any maskable"},
                {"src": asset("icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
                {"src": asset("favicon.svg"), "sizes": "any", "type": "image/svg+xml"},
            ],
            # スマホの YouTube アプリの「共有」→ Y2 Converter（題名と URL が text に入る）
            "share_target": {
                "action": top_url,
                "method": "GET",
                "enctype": "application/x-www-form-urlencoded",
                "params": {"title": "title", "text": "text", "url": "url"},
            },
        }
        response = jsonify(body)
        response.mimetype = "application/manifest+json"
        response.headers["Cache-Control"] = "private, no-cache"  # 言語は Cookie で決まる
        return response

    @app.get("/survey")
    def survey_page():
        """変換のしかた診断: 設問・採点・結果はどれもブラウザの中（static/js/survey.js）。"""
        return render_template("survey.html")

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

    @app.before_request
    def _app_only():
        # 公開サイトは YouTube に触れない（案内だけ）: 調べる・変換するは PC アプリで
        if mode == "guide" and request.path.startswith(("/api/info", "/api/convert", "/api/jobs/")):
            return failure("app_only", 403)
        return None

    @app.post("/api/info")
    def info():
        url = _url()
        try:
            found = queue.info(url)
        except core.ConvertError as e:
            if e.detail:
                (log.warning if e.code in jobs.SERVER_TROUBLE else log.info)("y2conv info %s: %s", e.code, e.detail)
            return failure(e.code, 422)
        answer = found.to_dict()
        answer["load"] = queue.load()
        return jsonify(answer)

    @app.post("/api/convert")
    def convert():
        url = _url()
        body = _body()
        kind = body.get("format", "mp3")
        bitrate = body.get("bitrate", 320)
        height = body.get("max_height")
        if kind not in core.KINDS or bitrate not in core.MP3_BITRATES:
            return failure("bad_option", 400)
        if height is not None and height not in core.MP4_HEIGHTS:
            return failure("bad_option", 400)
        section = _section(body)
        if section is False:
            return failure("bad_option", 400)
        options: dict = {"section": section} if section else {}
        if kind == "mp3":
            options["bitrate"] = bitrate
            options.update({key: True for key in ("mono", "level", "fade") if body.get(key) is True})
        elif kind == "mp4":
            options.update(max_height=height, compat=body.get("compat") is True)
        for key in ("title", "artist"):  # 直した曲名とアーティスト（タグに書く）
            said = body.get(key)
            if said is None:
                continue
            if not isinstance(said, str) or len(said) > TAG_CHARACTERS:
                return failure("bad_option", 400)
            if said.strip():
                options[key] = " ".join(said.split())
        try:
            job = queue.start(url, kind, **options)
        except core.ConvertError as e:
            return failure(e.code, 422)
        return jsonify({"id": job.id}), 202

    @app.get("/api/jobs/")
    def jobs_now():
        """待っている・動いている変換。ほかのサイトへ移って戻ったページが、続きを出す。"""
        return jsonify({"jobs": [job.public(queue.ahead(job)) for job in queue.active()]})

    @app.post("/api/jobs/<job_id>/stop")
    def job_stop(job_id: str):
        _body()
        if not queue.stop(job_id):
            return failure("gone", 404)
        return jsonify({"stopped": True})

    @app.get("/api/jobs/<job_id>")
    def job_state(job_id: str):
        queue.cleanup()
        job = queue.get(job_id)
        if job is None:
            return failure("gone", 404)
        state = job.public(queue.ahead(job)) | {"waiting": queue.load()["waiting"] - (job.status == "queued")}
        if job.error:
            state["message"] = say(g.lang, job.error)
        return jsonify(state)

    @app.get("/api/jobs/<job_id>/file")
    def job_file(job_id: str):
        job = queue.get(job_id)
        if job is None or job.status != "done" or job.file is None or not job.file.exists():
            return failure("gone", 404)
        response = send_file(
            job.file, mimetype=core.KINDS[job.kind], as_attachment=True, download_name=job.file.name, max_age=0
        )
        response.headers["Cache-Control"] = "private, no-store"
        return response

    # --- PC アプリ: 保存したファイル --------------------------------------------

    def _pc_only() -> None:
        if mode != "pc" or opener is None:
            abort(404)
        if request.headers.get("Sec-Fetch-Site", "") == "cross-site":
            abort(403)

    @app.get("/api/made")
    def made_list():
        """作ったもの（新しい順に 10 件、``?q=`` なら題・ファイル名で探して 100 件まで）。"""
        _pc_only()
        query = (request.args.get("q") or "")[:200]
        items = [
            {key: item.get(key) for key in ("id", "title", "kind", "name", "size", "at", "exists")}
            for item in queue.made(query, limit=100 if query.strip() else 10)
        ]
        return jsonify({"folder": str(queue.keep or ""), "folders": queue.folders(), "items": items, "q": query})

    @app.post("/api/made/<made_id>/open")
    def made_open(made_id: str):
        _pc_only()
        how = _body().get("how")
        if how not in ("open", "show") or not jobs.JOB_ID.fullmatch(made_id):
            return failure("bad_option", 400)
        path = queue.made_file(made_id)
        if path is None:
            return failure("gone", 404)
        opener(path, how)
        return jsonify({"ok": True})

    @app.post("/api/batch")
    def batch():
        """まとめて変換（PC アプリ）: 貼られた文のリンクを動画の並びに（再生リストは中の動画に）。変換は 1 本ずつ
        /api/convert で（順番待ちは 1 つ）。"""
        _pc_only()
        text = _body().get("text")
        if not isinstance(text, str) or len(text) > 64 * 1024:
            return failure("bad_url", 400)
        videos: list[dict] = []
        for url in core.links_in(text):
            if core.is_playlist_url(url):
                try:
                    videos += playlist(url)
                except core.ConvertError as e:
                    return failure(e.code, 422)
            else:
                videos.append({"url": url, "title": ""})
        seen: set[str] = set()
        unique = [v for v in videos if not (v["url"] in seen or seen.add(v["url"]))][: core.BATCH_MAX]
        if not unique:
            return failure("bad_url", 400)
        return jsonify({"videos": unique})

    @app.post("/api/folder/choose")
    def folder_choose():
        """保存先を選ぶ（Windows のフォルダーの画面）。選んだら覚えて、次の変換から。``for``: "all"（既定）、
        "audio"（MP3・M4A だけ）、"video"（MP4 だけ）。"""
        _pc_only()
        which = _body().get("for", "all")
        if which not in jobs.FOLDER_KEYS:
            return failure("bad_option", 400)
        if pick_folder is None:
            return failure("gone", 404)
        start = queue.folders().get(which) or str(queue.keep or "")
        chosen = pick_folder(start)
        if chosen:
            queue.set_keep(Path(chosen), which)
        return jsonify({"folder": str(queue.keep or ""), "folders": queue.folders(), "changed": bool(chosen)})

    @app.post("/api/folder/reset")
    def folder_reset():
        """音声・動画の別の保存先をやめる（全部の保存先に戻す）。"""
        _pc_only()
        which = _body().get("for")
        if which not in ("audio", "video"):
            return failure("bad_option", 400)
        queue.save_prefs(**{jobs.FOLDER_KEYS[which]: None})
        return jsonify({"folders": queue.folders()})

    @app.route("/api/prefs", methods=["GET", "POST"])
    def prefs():
        """PC アプリの選択（jobs.PREFS）: 自動でフォルダーを開く、サムネ、正方形、アーティストと曲名、ゲーム中は待つ。"""
        _pc_only()
        if request.method == "POST":
            body = _body()
            if any(key not in jobs.PREFS or not isinstance(value, bool) for key, value in body.items()):
                return failure("bad_option", 400)
            queue.save_prefs(**body)
        return jsonify({"prefs": queue.prefs(), "folders": queue.folders()})

    # --- PC アプリ: 再生リストの見回り -------------------------------------------

    @app.route("/api/watch", methods=["GET", "POST"])
    def watch_list():
        _pc_only()
        if watcher is None:
            return failure("gone", 404)
        if request.method == "POST":
            body = _body()
            url = body.get("url")
            url = core.normalize_url(url[:URL_CHARACTERS]) if isinstance(url, str) else ""
            hours, kind = body.get("hours", 6), body.get("format", "mp3")
            if not url or not core.is_playlist_url(url):
                return failure("bad_url", 400)
            if hours not in HOURS or kind not in core.KINDS:
                return failure("bad_option", 400)
            try:
                watcher.add(url, kind, hours, everything=body.get("everything") is True)
            except core.ConvertError as e:
                return failure(e.code, 422)
        return jsonify({"items": watcher.items(), "hours": list(HOURS)})

    @app.post("/api/watch/<watch_id>/<what>")
    def watch_one(watch_id: str, what: str):
        _pc_only()
        _body()
        if watcher is None or not jobs.JOB_ID.fullmatch(watch_id) or what not in ("check", "remove"):
            return failure("bad_option", 400)
        if what == "remove":
            if not watcher.remove(watch_id):
                return failure("gone", 404)
            return jsonify({"items": watcher.items()})
        started = watcher.check(watch_id)
        return jsonify({"items": watcher.items(), "started": started})

    @app.post("/api/folder/open")
    def folder_open():
        _pc_only()
        _body()
        if queue.keep is None:
            return failure("gone", 404)
        queue.keep.mkdir(parents=True, exist_ok=True)
        opener(queue.keep, "folder")
        return jsonify({"ok": True})

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True, "mode": mode, "ffmpeg": core.ffmpeg_available(), "load": queue.load()})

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
        url = core.normalize_url(url[:URL_CHARACTERS]) if isinstance(url, str) else ""
        if not url:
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
        # 書体は CSS が版なしで書くので、名前だけで 1 年残す（中身を変えたら名前も変える。tests/ が中身の指紋を見る）
        if request.endpoint == "static" and (request.args.get("v") or request.path.endswith(".woff2")):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return _gzip(response, zipped, zipped_lock)

    return app


# --- 補助 -------------------------------------------------------------------


def open_on_pc(path: Path, how: str) -> None:
    """持ち主が押したときだけ: Windows でファイルを開く・エクスプローラーで選んで見せる・フォルダーを開く。"""
    import os
    import subprocess

    if how == "show" and os.name == "nt":
        subprocess.Popen(["explorer", f"/select,{path}"])  # noqa: S603, S607 (一覧にあるパスだけ)
        return
    start = getattr(os, "startfile", None)
    if start is not None:
        start(str(path))


def start_url() -> str:
    """最初から読み込むアドレス: ``?url=``（サイト一覧のカード）か、スマホの「共有」から来た ``?text=``・``?url=``。"""
    for name in ("url", "text"):
        found = core.normalize_url((request.args.get(name) or "")[:URL_CHARACTERS])
        if found:
            return found
    return (request.args.get("url") or "")[:URL_CHARACTERS]


def first_side(mode: str) -> str:
    """最初に出す面: "file"（手元のファイル）か "link"（YouTube）。変換できる場所ではリンク、公開サイトではファイル。
    リンクを持って来た人にはいつもリンク、``?side=`` があればそのとおりに。"""
    asked = request.args.get("side")
    if asked in ("file", "link"):
        return asked
    return "link" if start_url() or mode != "guide" else "file"


def _section(body: dict):
    """``start``・``end``（秒）。両方無ければ None（全部）、正しくなければ False。"""
    start, end = body.get("start"), body.get("end")
    if start is None and end is None:
        return None
    numbers = all(isinstance(value, int | float) and not isinstance(value, bool) for value in (start, end))
    if not numbers or not (0 <= start < end <= 24 * 3600):
        return False
    return (float(start), float(end))


def say(lang: str, code: str) -> str:
    return i18n.text(lang, ERRORS.get(code, ERRORS["other"]))


def broken(text: str, lang: str) -> str:
    """スクリプトが textContent に入れる文（ボタンや名前より長いもの）に、文節の間で改行できる印（幅のない空白）を。"""
    if len(text) < SENTENCE:
        return text
    held = re.sub(r"\} (?=[^\x00-\x7f])", "}\u00a0", text)  # 数と単位の間（「{n} 本」）では改行しない
    return html.unescape(phrases.mark(held, lang).replace("<wbr>", "\u200b"))


def failure(code: str, status: int):
    lang = g.get("lang") or i18n.chosen(request.environ)
    response = jsonify({"error": code, "message": say(lang, code)})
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
