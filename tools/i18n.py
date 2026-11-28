#!/usr/bin/env python3
"""baromil-app の共通部分（canonical・hreflang・言語切替）を全言語ぶん書き戻す。

各 HTML は次の2つの目印を持つ。目印のあいだはこのスクリプトが上書きするので、手で書かない。

    <!--chrome:alt-->  ... <!--/chrome:alt-->    canonical / hreflang
    <!--chrome:lang--> ... <!--/chrome:lang-->   言語切替（JS を使わないただのリンク）

en は repo 直下、ja は ja/（ほかのアプリの LP と同じ形。2026-11-29 に直下を ja から en に替えた）。
文章の正本は日本語。英語の法務ページには「相違があれば日本語版が優先」を置く。

使い方: python3 tools/i18n.py         （全ファイルを書き戻す）
        python3 tools/i18n.py --check （差分が出るなら異常終了）
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://fukuidinotech.github.io/baromil-app/"

PAGES = ["index.html", "privacy-policy.html", "terms.html", "contact.html"]

LANGS = {
    "en": {"dir": "", "native": "English"},
    "ja": {"dir": "ja", "native": "日本語"},
}
DEFAULT = "en"


def url(lang: str, page: str) -> str:
    d = LANGS[lang]["dir"]
    tail = "" if page == "index.html" else page
    return BASE + (f"{d}/" if d else "") + tail


def rel(src: str, dst: str, page: str) -> str:
    """src 言語のページから dst 言語の同じページへの相対リンク"""
    up = "../" if LANGS[src]["dir"] else ""
    d = LANGS[dst]["dir"]
    return up + (f"{d}/" if d else "") + page


def chrome_alt(lang: str, page: str) -> str:
    lines = [f'    <link rel="canonical" href="{url(lang, page)}">']
    for other in LANGS:
        lines.append(f'    <link rel="alternate" hreflang="{other}" href="{url(other, page)}">')
    lines.append(f'    <link rel="alternate" hreflang="x-default" href="{url(DEFAULT, page)}">')
    return "\n" + "\n".join(lines) + "\n    "


def chrome_lang(lang: str, page: str) -> str:
    links = []
    for other, info in LANGS.items():
        if other == lang:
            links.append(f'<span aria-current="true">{info["native"]}</span>')
        else:
            links.append(f'<a href="{rel(lang, other, page)}" hreflang="{other}" lang="{other}">{info["native"]}</a>')
    return ('\n    <p class="lang-switch" style="position:absolute;top:8px;right:16px;margin:0;font-size:12px;z-index:200;">'
            + " · ".join(links) + "</p>\n    ")


def render(text: str, lang: str, page: str) -> str:
    for key, body in (("alt", chrome_alt(lang, page)), ("lang", chrome_lang(lang, page))):
        pat = re.compile(rf"(<!--chrome:{key}-->)(.*?)(<!--/chrome:{key}-->)", re.S)
        if len(pat.findall(text)) != 1:
            raise SystemExit(f"目印が無い／重複: chrome:{key} in {lang}/{page}")
        text = pat.sub(lambda m: m.group(1) + body + m.group(3), text)
    return text


def main() -> int:
    check = "--check" in sys.argv
    bad = 0
    for lang, info in LANGS.items():
        for page in PAGES:
            path = ROOT / info["dir"] / page if info["dir"] else ROOT / page
            if not path.exists():
                print(f"無い: {path.relative_to(ROOT)}")
                bad += 1
                continue
            old = path.read_text(encoding="utf-8")
            new = render(old, lang, page)
            if new != old:
                if check:
                    print(f"ずれ: {path.relative_to(ROOT)}")
                    bad += 1
                else:
                    path.write_text(new, encoding="utf-8")
                    print(f"書き戻し: {path.relative_to(ROOT)}")
    return 1 if (check and bad) else 0


if __name__ == "__main__":
    sys.exit(main())
