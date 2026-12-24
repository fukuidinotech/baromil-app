#!/usr/bin/env python3
"""baromil-app の共通部分（canonical・hreflang・言語切替）を全言語ぶん書き戻す。

各 HTML は次の2つの目印を持つ。目印のあいだはこのスクリプトが上書きするので、手で書かない。

    <!--chrome:alt-->  ... <!--/chrome:alt-->    canonical / hreflang / アイコン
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


def share_tags(lang: str, page: str) -> list[str]:
    """SNS で共有されたときの題名・説明・画像。

    題名と説明は**そのページの `<title>` と description から作る**（二重に書かない）。
    ページに手書きの og: があれば、それを残して足さない。画像は ja と、それ以外（英語）の2枚。
    元と撮り直し方は ~/work/apps/tools/ogp/（この repo の外）
    """
    text = (ROOT / LANGS[lang]["dir"] / page).read_text(encoding="utf-8")
    head = re.sub(r"<!--chrome:alt-->.*?<!--/chrome:alt-->", "", text.split("</head>")[0], flags=re.S)
    title = re.search(r"<title>(.*?)</title>", head, re.S)
    about = re.search(r'<meta name="description" content="([^"]*)"', head)
    image = f'{BASE}og-{"ja" if lang == "ja" else "en"}.png'
    tags = [("property", "og:type", "website"), ("property", "og:url", url(lang, page))]
    if title:
        tags.append(("property", "og:title", title.group(1).strip().replace('"', "&quot;")))
    if about:
        tags.append(("property", "og:description", about.group(1)))
    tags += [("property", "og:image", image), ("property", "og:image:width", "1200"),
             ("property", "og:image:height", "630"), ("name", "twitter:card", "summary_large_image")]
    return [f'<meta {kind}="{name}" content="{value}">' for kind, name, value in tags
            if f'{kind}="{name}"' not in head]


def chrome_alt(lang: str, page: str) -> str:
    lines = [f'    <link rel="canonical" href="{url(lang, page)}">']
    for other in LANGS:
        lines.append(f'    <link rel="alternate" hreflang="{other}" href="{url(other, page)}">')
    lines.append(f'    <link rel="alternate" hreflang="x-default" href="{url(DEFAULT, page)}">')
    # アプリのアイコンから作ったもの。repo 直下に1組だけ置く
    up = "../" if LANGS[lang]["dir"] else ""
    lines.append(f'    <link rel="icon" href="{up}favicon.ico" sizes="16x16 32x32 48x48">')
    lines.append(f'    <link rel="icon" type="image/png" href="{up}favicon.png" sizes="192x192">')
    lines.append(f'    <link rel="apple-touch-icon" href="{up}apple-touch-icon.png">')
    lines += [f"    {tag}" for tag in share_tags(lang, page)]
    return "\n" + "\n".join(lines) + "\n    "


def chrome_lang(lang: str, page: str) -> str:
    # 右上に固定の切替（選択中は塗り、もう一方はリンク）。トップページはナビの右を空けて重ならないようにする。
    # 色は直書き（下層ページには CSS 変数が無い）。JS は使わない
    item = "display:inline-block;padding:5px 14px;border-radius:999px;text-decoration:none;line-height:1.4;"
    links = []
    for other, info in LANGS.items():
        if other == lang:
            links.append(f'<span aria-current="true" style="{item}background:#3A2A26;color:#fff;">{info["native"]}</span>')
        else:
            links.append(f'<a href="{rel(lang, other, page)}" hreflang="{other}" lang="{other}" style="{item}color:#3A2A26;">{info["native"]}</a>')
    return ('\n    <style>#nav{padding-right:200px}@media (max-width:768px){#nav{padding-right:20px}}</style>'
            '\n    <p class="lang-switch" role="navigation" aria-label="Language" style="position:fixed;top:10px;right:16px;margin:0;padding:3px;'
            'font-size:13px;font-weight:600;font-family:system-ui,-apple-system,sans-serif;background:#fff;border:1px solid #D9C5C0;'
            'border-radius:999px;box-shadow:0 2px 8px rgba(58,42,38,.12);z-index:200;white-space:nowrap;">'
            + "".join(links) + "</p>\n    ")


def render(text: str, lang: str, page: str) -> str:
    for key, body in (("alt", chrome_alt(lang, page)), ("lang", chrome_lang(lang, page))):
        pat = re.compile(rf"(<!--chrome:{key}-->)(.*?)(<!--/chrome:{key}-->)", re.S)
        if len(pat.findall(text)) != 1:
            raise SystemExit(f"目印が無い／重複: chrome:{key} in {lang}/{page}")
        text = pat.sub(lambda m: m.group(1) + body + m.group(3), text)
    return text


def sitemap() -> str:
    """Search Console に渡す一覧。URL は各ページの canonical と同じにする（転送ページは入れない）"""
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for lang in LANGS:
        for page in PAGES:
            out.append(f"  <url><loc>{url(lang, page)}</loc></url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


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
    sm, want = ROOT / "sitemap.xml", sitemap()
    if not sm.exists() or sm.read_text(encoding="utf-8") != want:
        if check:
            print(f"ずれ: {sm.name}")
            bad += 1
        else:
            sm.write_text(want, encoding="utf-8")
            print(f"書き戻し: {sm.name}")
    return 1 if (check and bad) else 0


if __name__ == "__main__":
    sys.exit(main())
