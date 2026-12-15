from __future__ import annotations

import gzip
import json
import re
import shutil
import tempfile
import time
import unittest
from pathlib import Path

from y2conv import PACKAGE, ROOT, changes, core, i18n, jobs
from y2conv.texts import ERRORS, TEXTS
from y2conv.web import create_app

URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
VISITOR = {"homepage.visitor": True, "REMOTE_ADDR": "127.0.0.1"}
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
            for path in ("/", "/changes", "/nothing"):
                page = self.client.get(path, environ_overrides=VISITOR)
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

    def test_tos_note_and_limits_are_on_the_page(self):
        html = self.client.get("/", environ_overrides=VISITOR).get_data(as_text=True).replace("<wbr>", "")
        self.assertIn("利用規約", html)
        self.assertIn("20 分", html)
        self.assertIn("1080p", html)
        self.assertNotIn("持ち主としてサインイン", html)
        owner = self.client.get("/").get_data(as_text=True).replace("<wbr>", "")
        self.assertIn("持ち主としてサインイン", owner)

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
            self.assertEqual(self.client.get(icon["src"]).status_code, 200, icon["src"])
        self.assertIn('rel="manifest"', self.client.get("/").get_data(as_text=True))

    # --- API ---

    def test_info(self):
        answer = self.post("/api/info", {"url": URL}, environ_overrides=VISITOR)
        self.assertEqual(answer.status_code, 200)
        data = answer.get_json()
        self.assertEqual((data["title"], data["limits"]["height"]), ("Song", 1080))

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

    def test_full_flow_for_a_visitor(self):
        self.post("/api/info", {"url": URL}, environ_overrides=VISITOR)
        made = self.post("/api/convert", {"url": URL, "format": "mp4"}, environ_overrides=VISITOR)
        self.assertEqual(made.status_code, 202)
        state = self.wait(made.get_json()["id"])
        self.assertEqual(state["status"], "done")
        self.assertEqual(state["size"], 2048)
        self.assertGreater(state["expires_in"], 0)
        _, kind, options = self.fake.calls[0]
        self.assertEqual((kind, options["max_height"], options["max_seconds"]), ("mp4", 1080, jobs.VISITOR_SECONDS))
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

    def test_a_short_cut_of_a_long_video_is_fine_for_a_visitor(self):
        self.post("/api/info", {"url": URL + "long"}, environ_overrides=VISITOR)
        cut = {"url": URL + "long", "start": 3600, "end": 3600 + 300}
        self.assertEqual(self.post("/api/convert", cut, environ_overrides=VISITOR).status_code, 202)
        too_long = dict(cut, end=3600 + jobs.VISITOR_SECONDS + 1)
        other = dict(VISITOR, HTTP_X_FORWARDED_FOR="203.0.113.9")
        self.assertEqual(self.post("/api/convert", too_long, environ_overrides=other).get_json()["error"], "too_long")
        past_the_end = dict(cut, start=4 * 3600, end=4 * 3600 + 10)
        self.assertEqual(self.post("/api/convert", past_the_end, environ_overrides=other).status_code, 422)

    def test_owner_has_no_limits(self):
        made = self.post("/api/convert", {"url": URL, "format": "mp4"}).get_json()
        self.wait(made["id"])
        _, _, options = self.fake.calls[0]
        self.assertIsNone(options["max_height"])
        self.assertIsNone(options["max_seconds"])

    def test_visitor_limits(self):
        self.post("/api/info", {"url": URL + "long"}, environ_overrides=VISITOR)
        too_long = self.post("/api/convert", {"url": URL + "long"}, environ_overrides=VISITOR)
        self.assertEqual(too_long.get_json()["error"], "too_long")
        self.post("/api/info", {"url": URL + "live"}, environ_overrides=VISITOR)
        self.assertEqual(
            self.post("/api/convert", {"url": URL + "live"}, environ_overrides=VISITOR).get_json()["error"], "live"
        )
        self.fake.hold = 0.3
        first = self.post("/api/convert", {"url": URL}, environ_overrides=VISITOR)
        self.assertEqual(first.status_code, 202)
        again = self.post("/api/convert", {"url": URL}, environ_overrides=VISITOR)
        self.assertEqual(again.get_json()["error"], "one_at_a_time")
        other = dict(VISITOR, HTTP_X_FORWARDED_FOR="203.0.113.9")
        self.assertEqual(self.post("/api/convert", {"url": URL}, environ_overrides=other).status_code, 202)
        self.wait(first.get_json()["id"])

    def test_info_rate_limit(self):
        for number in range(jobs.INFO_PER_MINUTE):
            self.assertEqual(
                self.post("/api/info", {"url": f"{URL}&t={number}"}, environ_overrides=VISITOR).status_code, 200
            )
        self.assertEqual(
            self.post("/api/info", {"url": URL + "&t=x"}, environ_overrides=VISITOR).get_json()["error"], "slow_down"
        )
        self.assertEqual(self.post("/api/info", {"url": URL + "&t=x"}).status_code, 200, "the owner is not limited")

    def test_owner_only_mode(self):
        saved = jobs.VISITORS
        jobs.VISITORS = "off"
        self.addCleanup(setattr, jobs, "VISITORS", saved)
        self.assertEqual(
            self.post("/api/convert", {"url": URL}, environ_overrides=VISITOR).get_json()["error"], "owner_only"
        )
        self.assertEqual(self.post("/api/convert", {"url": URL}).status_code, 202)
        self.assertIn('data-can="0"', self.client.get("/", environ_overrides=VISITOR).get_data(as_text=True))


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
        self.assertNotIn('id="tool"', page)
        self.assertNotIn('id="limits"', page)
        self.assertIn("https://github.com/AlstRafe/home-page/releases/tag/app", page)
        under = client.get("/", environ_overrides={"homepage.home": "/"}).get_data(as_text=True)
        self.assertIn('href="/app"', under)
        for path in ("/api/info", "/api/convert"):
            answer = client.post(path, json={"url": "https://youtu.be/aaaaaaaaaaa"})
            self.assertEqual((answer.status_code, answer.get_json()["error"]), (403, "app_only"))
        self.assertEqual(client.get("/api/jobs/" + "a" * 32).status_code, 403)
        self.assertEqual(client.get("/api/health").status_code, 200)

    def test_the_pc_app_converts_without_the_server_notes(self):
        page = self.make("pc").get("/").get_data(as_text=True)
        self.assertIn('id="tool"', page)
        self.assertNotIn('id="limits"', page)
        self.assertNotIn("30 分でサーバーから消えます", page)

    def test_the_hosted_site_guides_unless_told(self):
        from unittest import mock

        from y2conv import hosting

        with mock.patch.dict("os.environ", {"Y2CONV_MODE": "", "Y2CONV_WORK_DIR": tempfile.mkdtemp()}):
            app = hosting.site()["app"]
        self.assertIn('id="app-only"', app.test_client().get("/").get_data(as_text=True))
        with self.assertRaises(ValueError):
            create_app(mode="elsewhere")
