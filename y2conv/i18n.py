"""サイトの言語。このホストの全サイトと同じ選び方（Home Page の homepage/i18n.py）。

訪問者はどのアドレスでも ``?lang=<code>`` を付けるか（Home Page のサーバーがホスト全体の ``lang`` cookie で答える。
単独で動かすときはこのアプリが同じことをする）、ヘッダーのメニューで言語を選ぶ。
選んでいなければブラウザーの言語（Accept-Language）で決め、何も送ってこなければ日本語。

文は日本語で書き、その日本語で引く（``text(lang, "読み込む")``）。訳の無い文は日本語で出す。訳は texts.py に 1 文ずつ。
VAL Tracker の valtracker/i18n.py と同じ選び方。"""

from __future__ import annotations

from html import escape
from http.cookies import SimpleCookie
from urllib.parse import parse_qsl, urlencode

from y2conv.texts import TEXTS

LANGS = ("ja", "ko", "en-GB", "zh-TW")
DEFAULT = "ja"
#: 各言語の自称（メニュー用）。
NAMES = {"ja": "日本語", "ko": "한국어", "en-GB": "English (UK)", "zh-TW": "中文（台灣）"}
#: og:locale
LOCALES = {"ja": "ja_JP", "ko": "ko_KR", "en-GB": "en_GB", "zh-TW": "zh_TW"}
COOKIE = "lang"
COOKIE_SECONDS = 365 * 24 * 3600


def text(lang: str, ja: str, **values) -> str:
    """``ja`` の ``lang`` での訳（無ければ日本語）。``{name}`` を埋める。"""
    said = TEXTS.get(ja, {}).get(lang, ja) if lang != DEFAULT else ja
    return said.format(**values) if values else said


def chosen(environ) -> str:
    """訪問者の言語: ``lang`` cookie、無ければブラウザーの言語のうちこちらにある最初のもの、それも無ければ日本語。"""
    cookie = SimpleCookie()
    try:
        cookie.load(environ.get("HTTP_COOKIE", ""))
    except Exception:  # 壊れた cookie ヘッダーは選択ではない
        cookie = SimpleCookie()
    value = cookie[COOKIE].value if COOKIE in cookie else ""
    return value if value in LANGS else from_browser(environ.get("HTTP_ACCEPT_LANGUAGE", ""))


def from_browser(header: str) -> str:
    """Accept-Language を LANGS のどれかに: zh-* は繁体字中国語、en-* はイギリス英語。
    こちらの言語をどれも挙げないブラウザーには英語（日本語より読まれやすい）、何も送らなければ日本語。"""
    if not header.strip():
        return DEFAULT
    ranked = []
    for number, part in enumerate(header.split(",")):
        tag, _, rest = part.strip().partition(";")
        try:
            weight = float(rest.strip()[2:]) if rest.strip().startswith("q=") else 1.0
        except ValueError:
            weight = 0.0
        ranked.append((-weight, number, tag.strip().lower()))
    for weight, _, tag in sorted(ranked):
        if weight >= 0:
            continue
        for prefix, lang in (("ja", "ja"), ("ko", "ko"), ("zh", "zh-TW"), ("en", "en-GB")):
            if tag == prefix or tag.startswith(prefix + "-"):
                return lang
    return "en-GB"


def asked(environ) -> tuple[str, str] | None:
    """GET の ``?lang=<code>``: （コード, それを除いたクエリ）、無ければ None。"""
    if environ.get("REQUEST_METHOD", "GET") not in ("GET", "HEAD"):
        return None
    pairs = parse_qsl(environ.get("QUERY_STRING", ""), keep_blank_values=True)
    values = [value for key, value in pairs if key == COOKIE]
    if not values or values[-1] not in LANGS:
        return None
    return values[-1], urlencode([(key, value) for key, value in pairs if key != COOKIE])


def cookie_header(lang: str, secure: bool = False) -> str:
    """このホストの全サイトで ``lang`` を覚える Set-Cookie の値。"""
    return f"{COOKIE}={lang}; Path=/; Max-Age={COOKIE_SECONDS}; SameSite=Lax" + ("; Secure" if secure else "")


def menu(lang: str) -> str:
    """全サイトのヘッダーにある言語メニュー: スクリプト不要の <details>（各選択肢は ?lang= のリンク）。今の言語に印。"""
    current = ' aria-current="true"'
    items = "".join(
        f'<li><a href="?{COOKIE}={code}" lang="{code}" hreflang="{code}"{current if code == lang else ""}>'
        f"{escape(NAMES[code])}</a></li>"
        for code in LANGS
    )
    label = escape(text(lang, "言語"))
    return (
        f'<details class="lang"><summary title="{label}" aria-label="{label}: {escape(NAMES[lang])}">'
        '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/>'
        '<path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/></svg>'
        f"<span>{escape(NAMES[lang])}</span></summary><ul>{items}</ul></details>"
    )
