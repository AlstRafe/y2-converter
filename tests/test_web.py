from __future__ import annotations

import gzip
import hashlib
import json
import re
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from y2conv import PACKAGE, ROOT, changes, core, find, i18n, jobs
from y2conv.texts import ERRORS, TEXTS
from y2conv.web import create_app

URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
#: 日本語の仮名（訳のページに出てはいけない）
KANA = re.compile(r"[ぁ-ヿ]")


def in_big5(char: str) -> bool:
    try:
        char.encode("cp950")
    except UnicodeEncodeError:
        return False
    return True


def fake_info(url: str) -> core.VideoInfo:
    if "live" in url:
        return core.VideoInfo("liveliveliv", "Live", "Ch", None, None, is_live=True)
    if "long" in url:
        return core.VideoInfo("longlonglon", "Long", "Ch", 3 * 3600, None)
    return core.VideoInfo(
        "dQw4w9WgXcQ",
        "Song",
        "Ch",
        213,
        "https://i.ytimg.com/vi/dQw4w9WgXcQ/mqdefault.jpg",
        heights=[1080, 720],
        best_audio_kbps=129,
    )


class Fake:
    """変換の代わり: 少し待ってファイルを作る（max_seconds などを覚えておく）。"""

    def __init__(self):
        self.calls = []
        self.hold = 0.0

    def __call__(self, url, kind, folder, progress=None, **options):
        self.calls.append((url, kind, options))
        progress({"stage": "download", "percent": 50.0, "speed": 1.0, "eta": 3})
        time.sleep(self.hold)
        folder.mkdir(parents=True, exist_ok=True)
        out = folder / f"Song [dQw4w9WgXcQ].{kind}"
        out.write_bytes(b"x" * 2048)
        return out


class Web(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work, True)
        self.fake = Fake()
        self.app = create_app(runner=jobs.Jobs(self.work, convert=self.fake, fetch=fake_info))
        self.client = self.app.test_client()

    def post(self, path, body, **extra):
        return self.client.post(path, json=body, **extra)

    def wait(self, job_id, environ=None):
        for _ in range(200):
            state = self.client.get(f"/api/jobs/{job_id}", environ_overrides=environ or {}).get_json()
            if state["status"] in ("done", "error"):
                return state
            time.sleep(0.02)
        self.fail("終わらない")

    # --- ページ ---

    def test_pages_in_every_language(self):
        for lang in i18n.LANGS:
            self.client.set_cookie("lang", lang)
            for path in ("/", "/survey", "/changes", "/nothing"):
                page = self.client.get(path)
                self.assertEqual(page.status_code, 404 if path == "/nothing" else 200, (lang, path))
                html = page.get_data(as_text=True)
                self.assertIn(f'<html lang="{lang}">', html)
                if lang != "ja":
                    visible = re.sub(r"<script.*?</script>|<[^>]+>", " ", html, flags=re.S)
                    self.assertIsNone(KANA.search(visible), (lang, path, KANA.findall(visible)[:10]))
                    words = (
                        json.loads(
                            re.search(r'<script type="application/json" id="words">(.*?)</script>', html, re.S).group(1)
                        )
                        if path == "/"
                        else {}
                    )
                    for key, said in words.items():
                        self.assertIsNone(KANA.search(said), (lang, key, said))

    def test_the_survey_page_and_its_choices(self):
        page = self.client.get("/survey", environ_overrides={"SCRIPT_NAME": "/y2"}).get_data(as_text=True)
        self.assertIn('data-summary="/survey"', page)
        self.assertIn('data-summary=""', self.client.get("/survey").get_data(as_text=True))
        data = (PACKAGE / "static" / "js" / "survey-data.js").read_text(encoding="utf-8")
        form = self.client.get("/").get_data(as_text=True)
        uses = set(re.findall(r'name="use" value="(\w+)"', form))
        self.assertEqual(uses, {"mp3", "m4a", "voice", "ring", "wav", "mp4", "send", "tv"})
        for address in set(re.findall(r'href: "([^"#]+)', data)):
            self.assertEqual(self.client.get(address).status_code, 200, address)
            for use in re.findall(r"[?&]use=(\w+)", address):
                self.assertIn(use, uses, address)
        # 結果の「最初から選んでおく」は、変換の欄にある使いみちと音質だけ
        choices = re.findall(r'choice: \{ use: "(\w+)", bitrate: (\d+)', data)
        self.assertEqual(len(choices), 5)
        for use, kbps in choices:
            self.assertIn(use, uses)
            self.assertIn(f'name="bitrate" value="{kbps}"', form)
        # 7 日間の課題: どの答えでも 6 つはあり（when の無いもの）、文と終わりの目安が 4 言語ある
        tasks = re.findall(r'^    \{ id: "(\w+)",( when:)? .*?text: (\[.*?\]), pass: (\[.*?\]) \},$', data, re.M)
        self.assertEqual(len(tasks), len({task[0] for task in tasks}))
        self.assertGreaterEqual(sum(not when for _, when, _, _ in tasks), 6)
        for name, _, text, done in tasks:
            self.assertEqual((len(json.loads(text)), len(json.loads(done))), (4, 4), name)

    def test_tos_note_is_on_the_page(self):
        html = self.client.get("/").get_data(as_text=True).replace("<wbr>", "")
        self.assertIn("利用規約", html)
        self.assertNotIn('id="limits"', html)

    def test_headers_and_gzip(self):
        page = self.client.get("/", headers={"Accept-Encoding": "gzip"})
        self.assertIn("i.ytimg.com", page.headers["Content-Security-Policy"])
        self.assertEqual(page.headers["X-Frame-Options"], "DENY")
        self.assertEqual(page.headers["Content-Encoding"], "gzip")
        self.assertIn("<!doctype html>", gzip.decompress(page.get_data()).decode())
        css = re.search(r'href="(/static/css/site\.css\?v=\w+)"', gzip.decompress(page.get_data()).decode()).group(1)
        style = self.client.get(css)
        self.assertIn("immutable", style.headers["Cache-Control"])
        style.close()

    def test_the_font_is_kept_a_year_under_the_address_the_styles_give(self):
        early = re.findall(
            r'<link rel="preload" href="([^"]+)" as="font" type="font/woff2" crossorigin>',
            self.client.get("/").get_data(as_text=True),
        )
        with self.client.get("/static/css/site.css") as styles:
            named = re.findall(r'url\("\.\./(fonts/[^"]+\.woff2)"\)', styles.get_data(as_text=True))
        self.assertEqual(early, [f"/static/{name}" for name in named])  # アドレスが CSS と違うと 2 回読む
        with self.client.get(early[0]) as font:
            self.assertIn("immutable", font.headers["Cache-Control"])
            # ブラウザは 1 年聞き直さない: 書体の中身を変えたら、名前も変える
            self.assertEqual(hashlib.sha256(font.get_data()).hexdigest()[:12], "00ffa61fea9e")

    def test_only_the_chosen_uses_options_show_before_the_script_runs(self):
        for side in ("file", "link"):
            html = self.client.get(f"/?side={side}").get_data(as_text=True)
            rows = re.findall(r'<div class="use" data-sides="([^"]*)"( hidden)?>', html)
            self.assertEqual(len(rows), 8)
            for sides, hidden in rows:
                self.assertEqual(bool(hidden), side not in sides, (side, sides))
            options = re.findall(r'<div class="option" data-use="(\w+)"[^>]*?( hidden)?>', html)
            self.assertEqual([name for name, hidden in options if not hidden], ["mp3"])
        # 公開サイトのリンクの面は PC アプリへの案内だけ。使いみちの表が先に見えて、消えると下が跳ぶ
        guide = create_app(mode="guide", work=tempfile.mkdtemp()).test_client()
        for side in ("file", "link"):
            html = guide.get(f"/?side={side}").get_data(as_text=True)
            self.assertEqual('id="choose" hidden>' in html, side == "link")
            self.assertEqual('id="app-only" hidden>' in html, side == "file")

    def test_lang_query_sets_the_cookie(self):
        answer = self.client.get("/?lang=ko&url=x")
        self.assertEqual(answer.status_code, 303)
        self.assertIn("lang=ko", answer.headers["Set-Cookie"])
        self.assertTrue(answer.headers["Location"].endswith("/?url=x"))

    def test_url_from_the_portal_card(self):
        html = self.client.get("/", query_string={"url": URL}).get_data(as_text=True)
        self.assertIn(f'value="{URL}"', html)

    def test_shared_text_and_youtube_style_addresses(self):
        html = self.client.get("/", query_string={"text": "Song https://youtu.be/dQw4w9WgXcQ"}).get_data(as_text=True)
        self.assertIn('value="https://youtu.be/dQw4w9WgXcQ"', html)
        for path in ("/watch?v=dQw4w9WgXcQ&t=5", "/shorts/dQw4w9WgXcQ", "/live/dQw4w9WgXcQ", "/dQw4w9WgXcQ"):
            moved = self.client.get(path)
            self.assertEqual(moved.status_code, 302, path)
            self.assertTrue(moved.headers["Location"].endswith("/?url=https://www.youtube.com/watch?v%3DdQw4w9WgXcQ"))
        self.assertEqual(self.client.get("/watch?v=bad").headers["Location"], "/")
        self.assertIn("/watch?v=", self.client.get("/").get_data(as_text=True))

    def test_manifest(self):
        answer = self.client.get("/manifest.webmanifest")
        self.assertEqual(answer.mimetype, "application/manifest+json")
        data = json.loads(answer.get_data(as_text=True))
        self.assertEqual(data["share_target"]["params"]["text"], "text")
        for icon in data["icons"]:
            with self.client.get(icon["src"]) as file:
                self.assertEqual(file.status_code, 200, icon["src"])
        # Cookie と一緒に頼ませる（crossorigin）: 選んだ言語の名前と説明になる
        page = self.client.get("/").get_data(as_text=True)
        self.assertRegex(page, r'<link rel="manifest" href="[^"]+" crossorigin="use-credentials">')

    def test_scroll_motion_starts_readable(self):
        """iPhone の「フルページ」のスクリーンショットは、まだ見ていない部分を動きの始まりの姿で写す: 薄い所から
        始めると、よくある質問と形式の表が白く抜ける（2026-12-26）。"""
        css = (ROOT / "y2conv" / "static" / "css" / "deck.css").read_text(encoding="utf-8")
        frames = dict(re.findall(r"@keyframes ([\w-]+) \{\n(.*?)\n\}", css, re.S))
        tied = [
            name
            for block in re.findall(r"\{([^{}]*animation-timeline:[^{}]*)\}", css)
            for name in re.findall(r"animation: ([\w-]+)", block)
        ]
        self.assertGreater(len(tied), 1)
        for name in tied:
            self.assertNotRegex(frames[name], r"opacity|clip-path|visibility|filter", name)

    # --- API ---

    def test_info(self):
        answer = self.post("/api/info", {"url": URL})
        self.assertEqual(answer.status_code, 200)
        data = answer.get_json()
        self.assertEqual(data["title"], "Song")
        self.assertNotIn("limits", data)

    def test_bad_requests(self):
        self.assertEqual(self.post("/api/info", {"url": "https://example.com/v"}).get_json()["error"], "bad_url")
        self.assertEqual(self.client.post("/api/info", data="url=" + URL).status_code, 415)
        self.assertEqual(
            self.post("/api/info", {"url": URL}, headers={"Sec-Fetch-Site": "cross-site"}).status_code, 403
        )
        self.assertEqual(self.post("/api/convert", {"url": URL, "format": "wav"}).status_code, 400)
        self.assertEqual(self.post("/api/convert", {"url": URL, "bitrate": 999}).status_code, 400)
        self.assertEqual(self.post("/api/convert", {"url": URL, "format": "mp4", "max_height": 1000}).status_code, 400)
        self.assertEqual(self.client.get("/api/jobs/nope").get_json()["error"], "gone")
        self.assertEqual(self.client.get("/api/jobs/nope/file").status_code, 404)

    def test_error_message_in_the_visitors_language(self):
        self.client.set_cookie("lang", "en-GB")
        answer = self.post("/api/info", {"url": "x"})
        self.assertEqual(answer.get_json()["message"], TEXTS[ERRORS["bad_url"]]["en-GB"])

    def test_a_running_conversion_is_found_again_and_stopped(self):
        import threading

        going = threading.Event()

        def endless(url, kind, folder, progress=None, **options):
            while True:
                progress({"stage": "download", "percent": 40.0})
                going.set()

        self.app.extensions["y2conv.jobs"]._convert = endless
        job = self.post("/api/convert", {"url": URL, "format": "mp3"}).get_json()["id"]
        self.post("/api/convert", {"url": URL, "format": "mp3"})
        self.assertTrue(going.wait(5))
        now = self.client.get("/api/jobs/").get_json()["jobs"]
        self.assertEqual([item["status"] for item in now], ["downloading", "queued"])
        self.assertEqual(self.client.get(f"/api/jobs/{job}").get_json()["waiting"], 1)
        self.assertEqual(
            self.client.post(f"/api/jobs/{job}/stop").status_code, 415
        )  # JSON only: never another site's form
        for item in reversed(now):
            self.assertEqual(self.post(f"/api/jobs/{item['id']}/stop", {}).status_code, 200)
        self.assertEqual(self.client.get("/api/jobs/").get_json()["jobs"], [])
        state = self.wait(job)
        self.assertEqual((state["error"], state["message"]), ("stopped", "やめました"))
        self.assertEqual(self.post(f"/api/jobs/{job}/stop", {}).status_code, 404)

    def test_full_flow(self):
        self.post("/api/info", {"url": URL})
        made = self.post("/api/convert", {"url": URL, "format": "mp4"})
        self.assertEqual(made.status_code, 202)
        state = self.wait(made.get_json()["id"])
        self.assertEqual(state["status"], "done")
        self.assertEqual(state["size"], 2048)
        self.assertGreater(state["expires_in"], 0)
        _, kind, options = self.fake.calls[0]
        self.assertEqual((kind, options["max_height"]), ("mp4", None))
        self.assertNotIn("max_seconds", options)
        file = self.client.get(f"/api/jobs/{state['id']}/file")
        self.assertEqual((file.status_code, file.mimetype, len(file.get_data())), (200, "video/mp4", 2048))
        self.assertIn("attachment", file.headers["Content-Disposition"])
        file.close()

    def test_m4a_and_a_cut(self):
        made = self.post("/api/convert", {"url": URL, "format": "m4a", "start": 10, "end": 70.5})
        self.assertEqual(made.status_code, 202)
        state = self.wait(made.get_json()["id"])
        _, kind, options = self.fake.calls[0]
        self.assertEqual((kind, options["section"]), ("m4a", (10.0, 70.5)))
        self.assertNotIn("bitrate", options)
        file = self.client.get(f"/api/jobs/{state['id']}/file")
        self.assertEqual(file.mimetype, "audio/mp4")
        file.close()
        for start, end in ((70, 10), (-1, 5), ("1", 5), (True, 5), (0, None), (0, 10**6)):
            answer = self.post("/api/convert", {"url": URL, "start": start, "end": end})
            self.assertEqual(answer.status_code, 400, (start, end))

    def test_a_title_of_ones_own_and_the_sound_of_an_mp3(self):
        body = {"url": URL, "format": "mp3", "bitrate": 192, "level": True, "fade": True, "start": 5, "end": 35}
        self.assertEqual(self.post("/api/info", {"url": URL}).status_code, 200)
        made = self.post("/api/convert", body | {"title": "  自作の\n曲 ", "artist": ""})
        self.wait(made.get_json()["id"])
        options = self.fake.calls[0][2]
        self.assertEqual((options["title"], options["level"], options["fade"]), ("自作の 曲", True, 30.0))
        self.assertNotIn("artist", options)
        self.assertNotIn("mono", options)
        # 終わりを決めなければ、動画の長さまで。M4A と MP4 には音の指定を渡さない
        self.wait(self.post("/api/convert", {"url": URL, "fade": True, "mono": True}).get_json()["id"])
        self.assertEqual(self.fake.calls[1][2]["fade"], fake_info(URL).duration)
        self.wait(self.post("/api/convert", {"url": URL, "format": "mp4", "fade": True}).get_json()["id"])
        self.assertNotIn("fade", self.fake.calls[2][2])
        for title in (5, "x" * 201, ["a"]):
            self.assertEqual(self.post("/api/convert", {"url": URL, "title": title}).status_code, 400, title)

    def test_the_first_side_and_the_browser_converter(self):
        """変換できる場所ではリンクの面から、?side= があればその面から。部品（WASM と Worker）は CSP が許す。"""
        for address, side in (("/", "link"), ("/?side=file", "file"), ("/?side=x", "link")):
            page = self.client.get(address)
            self.assertIn(f'data-side="{side}"', page.get_data(as_text=True))
        policy = page.headers["Content-Security-Policy"]
        for part in ("'wasm-unsafe-eval'", "worker-src 'self'", "media-src 'self' blob:"):
            self.assertIn(part, policy)
        for name in ("engine", "help", "mp3", "aac"):
            address = re.search(rf'data-{name}="([^"]+)"', page.get_data(as_text=True)).group(1)
            with self.client.get(address) as file:
                self.assertEqual((file.status_code, file.mimetype), (200, "text/javascript"))
        # できあがった部品の版は package.json と同じ（違えば npm run vendor）
        wanted = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["devDependencies"]
        notes = (PACKAGE / "static/vendor/media.js").read_text(encoding="utf-8")[:200]
        for part in ("mediabunny", "@mediabunny/mp3-encoder", "@mediabunny/aac-encoder"):
            self.assertIn(f"@{wanted[part]} |", notes, part)

    def test_what_only_the_browser_converter_does(self):
        """上限の MB に収める動画と WAV は手元のファイルだけ（リンクの変換には無い）。上限は 1 つ選んである。"""
        form = self.client.get("/").get_data(as_text=True)
        uses = re.findall(
            r'class="use" data-sides="([\w ]+)"(?: hidden)?><input type="radio" name="use" value="(\w+)"', form
        )
        self.assertEqual({use for sides, use in uses if sides == "file"}, {"wav", "send"})
        limits = re.findall(r'name="limit" value="(\d+)"( checked)?', form)
        self.assertEqual(limits, [("10", ""), ("20", " checked"), ("25", ""), ("50", "")])
        answer = self.post("/api/convert", {"url": URL, "format": "send"})
        self.assertEqual(answer.status_code, 400)

    def test_a_long_video_a_cut_past_its_end_and_a_live_stream(self):
        self.post("/api/info", {"url": URL + "long"})
        self.assertEqual(self.post("/api/convert", {"url": URL + "long"}).status_code, 202)
        past_the_end = {"url": URL + "long", "start": 4 * 3600, "end": 4 * 3600 + 10}
        self.assertEqual(self.post("/api/convert", past_the_end).get_json()["error"], "bad_option")
        self.post("/api/info", {"url": URL + "live"})
        self.assertEqual(self.post("/api/convert", {"url": URL + "live"}).get_json()["error"], "live")


class Translations(unittest.TestCase):
    def test_every_text_has_three_translations(self):
        found = set(ERRORS.values())
        for template in (PACKAGE / "templates").glob("*.html"):
            found |= set(re.findall(r"\bt\('([^']+)'", template.read_text(encoding="utf-8")))
        source = (PACKAGE / "web.py").read_text(encoding="utf-8")
        block = source.split('"loading":', 1)[1].split("}.items()", 1)[0]
        found |= set(re.findall(r'": "([^"]+)"', '"loading": ' + block))
        found |= {"自動", "オフ", "オン", "ダークモード {state}", "ダークモード: 自動 → オフ → オン", "言語"}
        missing = sorted(said for said in found if set(TEXTS.get(said, {})) != {"ko", "en-GB", "zh-TW"})
        self.assertEqual(missing, [])

    def test_translations_keep_their_placeholders(self):
        for ja, said in TEXTS.items():
            wanted = sorted(re.findall(r"\{\w+\}", ja))
            for lang, text in said.items():
                self.assertEqual(sorted(re.findall(r"\{\w+\}", text)), wanted, (ja, lang))
                self.assertIsNone(KANA.search(text), (ja, lang))  # かなも中黒「・」も残さない
                if lang == "zh-TW":  # 繁体字（Big5）の漢字だけ: 簡体字や日本の新字体を混ぜない
                    self.assertEqual([c for c in text if re.match(r"[㐀-鿿]", c) and not in_big5(c)], [], ja)


class FindTests(unittest.TestCase):
    """全サイトの検索（Home Page）への答え: y2conv/find.py。"""

    def test_what_people_type_in_each_language(self):
        first = lambda words, lang: find.find(words, lang)[0][1]  # noqa: E731
        wanted = {
            "/?side=file&use=ring": {"ja": "着信音", "ko": "벨소리", "en-GB": "ringtone", "zh-TW": "鈴聲"},
            "/?side=file&use=mp3&level=1": {"ja": "音量", "ko": "볼륨", "en-GB": "volume", "zh-TW": "音量"},
            "/?side=file&use=mp3&join=1": {"ja": "結合", "ko": "합치기", "en-GB": "merge", "zh-TW": "合併"},
            "/?side=file&use=mp3": {"ja": "カット", "ko": "MP3", "en-GB": "trim", "zh-TW": "剪切"},
            "/?side=file&use=mp4": {"ja": "ＭＰ４", "ko": "mp4", "en-GB": "MP4", "zh-TW": "mp4"},
            "/?side=link": {"ja": "youtube", "ko": "유튜브", "en-GB": "YouTube download", "zh-TW": "youtube"},
            "/#help-quiet": {"ja": "音が小さい", "ko": "소리가 작음", "en-GB": "too quiet", "zh-TW": "聲音太小"},
        }
        for address, asked in wanted.items():
            for lang, words in asked.items():
                self.assertEqual(first(words, lang), address, (lang, words))
        self.assertEqual(first("ふぇーど", "ja"), "/?side=file&use=mp3&fade=1")  # 変換する前のひらがな
        self.assertEqual(find.find("cording", "en-GB"), [])  # 英字は語の頭だけ
        self.assertEqual(find.find("天気", "ja"), [])
        self.assertLessEqual(len(find.find("mp", "ja")), find.FOUND)

    def test_every_answer_opens_and_is_in_the_readers_language(self):
        client = create_app(mode="guide", work=tempfile.mkdtemp()).test_client()
        shown = client.get("/").get_data(as_text=True)
        for title, address, (_, note), _ in (*find.ROWS, find.GUIDE, find.HERE):
            self.assertEqual(client.get(address.partition("#")[0]).status_code, 200, address)
            if "#" in address:
                self.assertIn(f'id="{address.partition("#")[2]}"', shown)
            for lang in ("ko", "en-GB", "zh-TW"):
                for said in filter(None, (title, note)):
                    self.assertIn(lang, TEXTS.get(said, {}), said)
        # アプリの中では、ここで変換できる
        self.assertIn("アプリ", find.find("youtube", "ja")[0][0])
        self.assertEqual(find.find("youtube", "ja", mode="pc")[0][0], "YouTube のリンクを貼る")

    def test_the_marks_an_address_can_set(self):
        """level=1 などは、ページの印（変換する前の欄）の名前と同じ（deck.js の marked）。"""
        script = (PACKAGE / "static/js/deck.js").read_text(encoding="utf-8")
        names = re.search(r"for \(const name of (\[.+?\])\) if \(asked", script).group(1)
        page = (PACKAGE / "templates/index.html").read_text(encoding="utf-8")
        for name in json.loads(names):
            self.assertIn(f'<input type="checkbox" name="{name}">', page)
        used = {name for row in find.ROWS for name in re.findall(r"&(\w+)=1", row[1])}
        self.assertEqual(used, set(json.loads(names)))


class Changes(unittest.TestCase):
    def test_changes_json(self):
        data = json.loads((ROOT / "changes.json").read_text(encoding="utf-8"))
        self.assertEqual(changes.problems(data), [])


class Modes(unittest.TestCase):
    """Where the copy converts: the public site only guides to the PC app; the PC app converts with no limits."""

    def make(self, mode: str):
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        return create_app(mode=mode, runner=jobs.Jobs(work, convert=Fake(), fetch=fake_info)).test_client()

    def test_the_public_site_guides_to_the_app(self):
        client = self.make("guide")
        page = client.get("/").get_data(as_text=True)
        self.assertIn('id="app-only"', page)
        # 手元のファイルはブラウザーの中で変換できる。YouTube の API の場所は渡さない
        self.assertIn('data-mode="guide" data-side="file"', page)
        self.assertNotIn("data-convert", page)
        self.assertIn('data-side="link"', client.get("/?url=https://youtu.be/aaaaaaaaaaa").get_data(as_text=True))
        self.assertNotIn('id="limits"', page)
        self.assertIn("https://github.com/AlstRafe/home-page/releases/tag/app", page)
        under = client.get("/", environ_overrides={"homepage.home": "/"}).get_data(as_text=True)
        self.assertIn('href="/app"', under)
        for path in ("/api/info", "/api/convert"):
            answer = client.post(path, json={"url": "https://youtu.be/aaaaaaaaaaa"})
            self.assertEqual((answer.status_code, answer.get_json()["error"]), (403, "app_only"))
        self.assertEqual(client.get("/api/jobs/" + "a" * 32).status_code, 403)
        self.assertEqual(client.get("/api/health").status_code, 200)

    def test_a_link_to_another_site_never_replaces_the_page(self):
        """GitHub in place of the page left a visitor (and the PC app's window) with no way back: always a new tab."""
        import re

        seen = 0
        for mode in ("guide", "pc", "server"):
            client = self.make(mode)
            for path in ("/", "/changes", "/survey", "/nope"):
                page = client.get(path, headers={"Accept": "text/html"}).get_data(as_text=True)
                for link in re.findall(r'<a [^>]*href="https?://[^>]*>', page):
                    seen += 1
                    self.assertIn('target="_blank"', link, f"{mode} {path}")
        self.assertGreater(seen, 10)

    def test_the_pc_app_converts_without_the_server_notes(self):
        page = self.make("pc").get("/").get_data(as_text=True)
        self.assertIn('id="tool"', page)
        self.assertNotIn('id="limits"', page)
        self.assertNotIn("30 分でサーバーから消えます", page)

    def test_the_pc_app_saves_to_the_folder_and_opens_only_listed_files(self):
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        fake = Fake()
        keep = work / "Downloads"
        opened = []
        finished = []
        app = create_app(
            runner=jobs.Jobs(work, convert=fake, fetch=fake_info, keep=keep, on_done=finished.append),
            mode="pc",
            keep=keep,
            opener=lambda path, how: opened.append((path, how)),
        )
        client = app.test_client()
        keep.mkdir()
        (keep / "Song [dQw4w9WgXcQ].mp3").write_bytes(b"old")  # 同じ名前があっても上書きしない
        job_id = client.post("/api/convert", json={"url": URL, "format": "mp3"}).get_json()["id"]
        for _ in range(200):
            state = client.get(f"/api/jobs/{job_id}").get_json()
            if state["status"] in ("done", "error"):
                break
            time.sleep(0.02)
        self.assertEqual(state["status"], "done")
        self.assertIsNone(state["expires_in"])
        self.assertEqual([job.id for job in finished], [job_id])  # PC アプリの通知
        saved = Path(state["saved"])
        self.assertEqual(saved, keep / "Song [dQw4w9WgXcQ] (2).mp3")
        self.assertEqual((keep / "Song [dQw4w9WgXcQ].mp3").read_bytes(), b"old")
        listed = client.get("/api/made").get_json()
        self.assertEqual(listed["folder"], str(keep))
        self.assertEqual([(i["id"], i["exists"], i["name"]) for i in listed["items"]], [(job_id, True, saved.name)])
        self.assertNotIn("path", listed["items"][0])
        for how in ("open", "show"):
            self.assertEqual(client.post(f"/api/made/{job_id}/open", json={"how": how}).status_code, 200)
        self.assertEqual(client.post(f"/api/made/{job_id}/open", json={"how": "run"}).status_code, 400)
        self.assertEqual(client.post("/api/made/" + "b" * 32 + "/open", json={"how": "open"}).status_code, 404)
        self.assertEqual(client.post("/api/folder/open", json={}).status_code, 200)
        self.assertEqual(client.post("/api/folder/open", data="x").status_code, 415)  # フォームからは来ない
        self.assertEqual(opened, [(saved, "open"), (saved, "show"), (keep, "folder")])
        # 前の回の仕事を片付けても、保存したファイルと一覧は残る。消されたファイルはそう出る
        jobs.Jobs(work, convert=fake, fetch=fake_info, keep=keep)
        self.assertTrue(saved.exists())
        saved.unlink()
        self.assertFalse(client.get("/api/made").get_json()["items"][0]["exists"])
        self.assertEqual(client.post(f"/api/made/{job_id}/open", json={"how": "open"}).status_code, 404)

    def test_the_pc_app_converts_several_links_and_playlists(self):
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        lists = []

        def playlist(url):
            lists.append(url)
            return [{"url": "https://www.youtube.com/watch?v=aaaaaaaaaaa", "title": "A"}, {"url": URL, "title": "B"}]

        picked = work / "Music"
        app = create_app(
            runner=jobs.Jobs(work, convert=Fake(), fetch=fake_info, keep=work / "Downloads"),
            mode="pc",
            keep=work / "Downloads",
            opener=lambda path, how: None,
            pick_folder=lambda start: str(picked),
            playlist=playlist,
        )
        client = app.test_client()
        text = f"{URL}\nhttps://www.youtube.com/playlist?list=PL123\n  dQw4w9WgXcQ  \nnot a link"
        videos = client.post("/api/batch", json={"text": text}).get_json()["videos"]
        self.assertEqual([v["url"] for v in videos], [URL, "https://www.youtube.com/watch?v=aaaaaaaaaaa"])
        self.assertEqual(lists, ["https://www.youtube.com/playlist?list=PL123"])
        self.assertEqual(client.post("/api/batch", json={"text": "nothing"}).status_code, 400)
        # 保存先を変えると覚える（次に開いても）
        chose = client.post("/api/folder/choose", json={}).get_json()
        self.assertEqual((chose["folder"], chose["changed"]), (str(picked), True))
        self.assertEqual(jobs.Jobs(work, convert=Fake(), fetch=fake_info, keep=work / "Downloads").keep, picked)
        self.assertEqual(self.make("server").post("/api/batch", json={"text": URL}).status_code, 404)

    def pc_app(self, **more):
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        fake = Fake()
        opened = []
        runner = jobs.Jobs(work, convert=fake, fetch=fake_info, keep=work / "Downloads", busy=more.pop("busy", None))
        runner._sleep = lambda seconds: time.sleep(0.01)
        app = create_app(
            runner=runner,
            mode="pc",
            keep=work / "Downloads",
            opener=lambda path, how: opened.append((path, how)),
            watch=False,
            **more,
        )
        return app.test_client(), work, fake, opened

    def wait(self, client, job_id):
        for _ in range(300):
            state = client.get(f"/api/jobs/{job_id}").get_json()
            if state["status"] in ("done", "error"):
                return state
            time.sleep(0.02)
        return state

    def test_audio_and_video_go_to_their_own_folders(self):
        picks = []
        client, work, fake, _ = self.pc_app(pick_folder=lambda start: picks.pop(0))
        picks += [str(work / "Music"), str(work / "Videos")]
        self.assertEqual(client.post("/api/folder/choose", json={"for": "audio"}).status_code, 200)
        folders = client.post("/api/folder/choose", json={"for": "video"}).get_json()["folders"]
        self.assertEqual(
            folders, {"all": str(work / "Downloads"), "audio": str(work / "Music"), "video": str(work / "Videos")}
        )
        self.assertEqual(client.post("/api/folder/choose", json={"for": "x"}).status_code, 400)
        made = {}
        for kind in ("mp3", "mp4"):
            job_id = client.post("/api/convert", json={"url": URL, "format": kind}).get_json()["id"]
            made[kind] = Path(self.wait(client, job_id)["saved"]).parent
        self.assertEqual(made, {"mp3": work / "Music", "mp4": work / "Videos"})
        folders = client.post("/api/folder/reset", json={"for": "audio"}).get_json()["folders"]
        self.assertIsNone(folders["audio"])
        # 選択は bool だけ。変換に渡る
        prefs = client.post("/api/prefs", json={"thumbnail": False, "split_artist": False}).get_json()["prefs"]
        self.assertEqual((prefs["thumbnail"], prefs["split_artist"], prefs["game_wait"]), (False, False, True))
        self.assertEqual(client.post("/api/prefs", json={"thumbnail": "no"}).status_code, 400)
        self.assertEqual(client.post("/api/prefs", json={"keep": "/etc"}).status_code, 400)
        job_id = client.post("/api/convert", json={"url": URL, "format": "mp3"}).get_json()["id"]
        self.wait(client, job_id)
        options = fake.calls[-1][2]
        self.assertEqual((options["embed_thumbnail"], options["split_artist"]), (False, False))
        self.assertEqual(self.wait(client, job_id)["status"], "done")
        self.assertEqual(Path(self.wait(client, job_id)["saved"]).parent, work / "Downloads")

    def test_what_was_made_can_be_searched(self):
        client, work, _, _ = self.pc_app()
        runner = client.application.extensions["y2conv.jobs"]
        for number, title in enumerate(("Ｙｏａｓｏｂｉ アイドル", "Other song", "yoasobi 夜に駆ける")):
            job = jobs.Job(f"{number:032x}", URL, "mp3", title=title)
            path = work / f"{number}.mp3"
            path.write_bytes(b"x")
            runner._remember(job, path)
        found = client.get("/api/made?q=YOASOBI").get_json()["items"]
        self.assertEqual([item["title"] for item in found], ["yoasobi 夜に駆ける", "Ｙｏａｓｏｂｉ アイドル"])
        self.assertEqual(len(client.get("/api/made?q=yoasobi 夜").get_json()["items"]), 1)
        self.assertEqual(client.get("/api/made?q=nothing").get_json()["items"], [])
        self.assertEqual(len(client.get("/api/made").get_json()["items"]), 3)

    def test_conversions_wait_for_the_match_and_the_folder_opens_after(self):
        playing = [True]
        in_front = [True]
        client, _, _, opened = self.pc_app(busy=lambda: playing[0], in_front=lambda: in_front[0])
        client.post("/api/prefs", json={"auto_open": True})
        job_id = client.post("/api/convert", json={"url": URL, "format": "mp3"}).get_json()["id"]
        time.sleep(0.1)
        state = client.get(f"/api/jobs/{job_id}").get_json()
        self.assertEqual((state["status"], state["paused"]), ("queued", True))
        playing[0] = False
        self.assertEqual(self.wait(client, job_id)["status"], "done")
        self.assertEqual(opened, [])  # ゲームが前面: フォルダーを出さない
        in_front[0] = False
        job_id = client.post("/api/convert", json={"url": URL, "format": "mp3"}).get_json()["id"]
        saved = Path(self.wait(client, job_id)["saved"])
        time.sleep(0.05)
        self.assertEqual(opened, [(saved, "show")])

    def test_playlists_are_watched_for_new_videos(self):
        videos = [{"url": "https://www.youtube.com/watch?v=aaaaaaaaaaa", "title": "A", "playlist": "Mix"}]
        client, _, fake, _ = self.pc_app(playlist=lambda url: list(videos))
        listed = "https://www.youtube.com/playlist?list=PL123"
        self.assertEqual(client.post("/api/watch", json={"url": URL}).status_code, 400)
        self.assertEqual(client.post("/api/watch", json={"url": listed, "hours": 5}).status_code, 400)
        items = client.post("/api/watch", json={"url": listed, "hours": 6}).get_json()["items"]
        self.assertEqual((items[0]["title"], items[0]["count"], items[0]["kind"]), ("Mix", 1, "mp3"))
        watch_id = items[0]["id"]
        self.assertEqual(client.post(f"/api/watch/{watch_id}/check", json={}).get_json()["started"], 0)
        videos.insert(0, {"url": URL, "title": "New", "playlist": "Mix"})
        self.assertEqual(client.post(f"/api/watch/{watch_id}/check", json={}).get_json()["started"], 1)
        self.assertEqual(client.post(f"/api/watch/{watch_id}/check", json={}).get_json()["started"], 0)
        time.sleep(0.2)
        self.assertEqual([call[0] for call in fake.calls], [URL])
        self.assertEqual(client.post(f"/api/watch/{watch_id}/remove", json={}).get_json()["items"], [])
        self.assertEqual(client.post(f"/api/watch/{watch_id}/remove", json={}).status_code, 404)

    def test_the_watcher_skips_while_busy(self):
        from y2conv.watch import Watcher

        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        clock = [1000.0]
        started = []
        runner = jobs.Jobs(work, convert=Fake(), fetch=fake_info, keep=work / "D")
        runner.start = lambda url, kind: started.append(url) or jobs.Job("a" * 32, url, kind)
        videos = [{"url": "https://www.youtube.com/watch?v=aaaaaaaaaaa", "title": "A"}]
        watcher = Watcher(runner, playlist=lambda url: list(videos), clock=lambda: clock[0])
        watcher.add("https://www.youtube.com/playlist?list=PL1", "mp3", 1)
        videos.append({"url": URL, "title": "B"})
        self.assertEqual(watcher.check(), 0)  # まだ 1 時間経っていない
        clock[0] += 3600
        self.assertEqual(watcher.check(), 1)
        self.assertEqual(started, [URL])

    def test_only_the_pc_app_opens_files(self):
        for mode in ("server", "guide"):
            client = self.make(mode)
            self.assertEqual(client.get("/api/made").status_code, 404)
            self.assertEqual(client.post("/api/folder/open", json={}).status_code, 404)

    def test_the_hosted_site_guides_unless_told(self):
        from unittest import mock

        from y2conv import hosting

        with mock.patch.dict("os.environ", {"Y2CONV_MODE": "", "Y2CONV_WORK_DIR": tempfile.mkdtemp()}):
            app = hosting.site()["app"]
        self.assertIn('id="app-only"', app.test_client().get("/").get_data(as_text=True))
        # サイト一覧の欄: どの行も、選んだ形式で開くページへ
        for lang in i18n.LANGS:
            said = hosting.preview(lang)
            for words, address, code in said["items"]:
                self.assertEqual(app.test_client().get(address).status_code, 200)
                if lang != "ja":
                    self.assertIsNone(KANA.search(said["title"] + words + code), (lang, words))
        with self.assertRaises(ValueError):
            create_app(mode="elsewhere")
