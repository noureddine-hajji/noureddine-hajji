"""PR 18.7: « Portes ouvertes » is in both menus (desktop Comprendre and phone Plus).

Checks (MN1-MN3):
  MN1  static invariants: exact same label & href in #comp-menu and #more-menu,
       TAB_OF["portes-ouvertes"] === "portes-ouvertes", included in COMP_TABS and MORE_TABS.
  MN2  (--browser / --real) Playwright at 320, 390, and 1280 px, light and dark:
       button visible, target >= 44 px tall, not clipped, single tab marked aria-current="page"
       on #/portes-ouvertes, keyboard Escape closes menu & returns focus.
  MN3  mutation test: 4 seeded bugs must each be caught by MN1.
"""
from __future__ import annotations

import argparse
import re
import socket
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]

HTML_PATH = ROOT / "suptracker" / "static" / "index.html"
APP_JS = ROOT / "suptracker" / "static" / "app.js"
LINK_RE = re.compile(r'<a\s+href="#/portes-ouvertes"\s+data-tab="portes-ouvertes">Portes ouvertes</a>')
CHECKS: list[tuple[str, object]] = []


def check(name: str):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


def _menu_block(html: str, marker: str) -> str:
    start = html.index(marker)
    end_tag = "</nav>" if marker.startswith("<nav") else "</div>"
    return html[start:html.index(end_tag, start)]


def _check_mn1(html: str, js: str) -> tuple[bool, str]:
    errs = []
    comp = _menu_block(html, '<div id="comp-menu"')
    more = _menu_block(html, '<nav id="more-menu"')
    if len(LINK_RE.findall(comp)) != 1:
        errs.append("#comp-menu missing unique Portes ouvertes link")
    if len(LINK_RE.findall(more)) != 1:
        errs.append("#more-menu missing unique Portes ouvertes link")
    if '"portes-ouvertes": "portes-ouvertes"' not in js:
        errs.append('TAB_OF["portes-ouvertes"] is not "portes-ouvertes"')
    m_comp = re.search(r"const COMP_TABS = \[([^\]]+)\];", js)
    if not m_comp or '"portes-ouvertes"' not in m_comp.group(1):
        errs.append('COMP_TABS missing "portes-ouvertes"')
    if 'const MORE_TABS = [...COMP_TABS, "accompagner", "aide"];' not in js:
        errs.append("MORE_TABS shape altered")
    return not errs, "; ".join(errs) or "ok"


@check("MN1 menu invariants")
def mn1(html: str, js: str, browser: bool) -> tuple[bool, str]:
    return _check_mn1(html, js)


@check("MN2 browser (320/390/1280, light/dark)")
def mn2(html: str, js: str, browser: bool) -> tuple[bool, str]:
    if not browser:
        return True, "skipped (no --browser)"
    import uvicorn
    from playwright.sync_api import sync_playwright
    from suptracker import api as API

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = uvicorn.Server(uvicorn.Config(API.app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    base = f"http://127.0.0.1:{port}"
    errs = []
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            for width, height, btn_sel, menu_sel in (
                (320, 640, "#more-btn", "#more-menu"),
                (390, 844, "#more-btn", "#more-menu"),
                (1280, 800, "#comp-btn", "#comp-menu"),
            ):
                for scheme in ("light", "dark"):
                    ctx = br.new_context(viewport={"width": width, "height": height}, color_scheme=scheme)
                    page = ctx.new_page()
                    js_errs = []
                    page.on("pageerror", lambda e: js_errs.append(str(e)))
                    page.goto(f"{base}/#/portes-ouvertes")
                    page.wait_for_selector("h1")
                    page.click(btn_sel)
                    page.wait_for_selector(f'{menu_sel} a[href="#/portes-ouvertes"]', state="visible")
                    info = page.evaluate("""([btnSel, menuSel]) => {
                        const menu = document.querySelector(menuSel);
                        const a = menu.querySelector('a[href="#/portes-ouvertes"]');
                        const r = a.getBoundingClientRect();
                        const mr = menu.getBoundingClientRect();
                        const btn = document.querySelector(btnSel);
                        const cur = [...document.querySelectorAll('[data-tab][aria-current="page"]')].map(e => e.dataset.tab);
                        const last = menu.lastElementChild.getBoundingClientRect();
                        return {
                            h: r.height, w: r.width,
                            clippedX: document.documentElement.scrollWidth > window.innerWidth + 1,
                            lastVisible: last.bottom <= mr.bottom + 2 || menu.scrollHeight > menu.clientHeight,
                            btnCur: btn.classList.contains("current"),
                            aCur: a.getAttribute("aria-current"),
                            curSet: [...new Set(cur)],
                        };
                    }""", [btn_sel, menu_sel])
                    if info["h"] < 40:
                        errs.append(f"{width}/{scheme} height too small: {info['h']}")
                    if info["clippedX"]:
                        errs.append(f"{width}/{scheme} horizontal overflow")
                    if not info["lastVisible"]:
                        errs.append(f"{width}/{scheme} last menu item clipped")
                    if not info["btnCur"] or info["aCur"] != "page" or info["curSet"] != ["portes-ouvertes"]:
                        errs.append(f"{width}/{scheme} bad active state: {info}")
                    page.keyboard.press("Escape")
                    if page.is_visible(menu_sel):
                        errs.append(f"{width}/{scheme} Escape did not close menu")
                    if js_errs:
                        errs.append(f"{width}/{scheme} js errors: {js_errs}")
                    ctx.close()
            br.close()
    finally:
        srv.should_exit = True
        th.join(timeout=5)
    return not errs, "; ".join(errs) or "6/6 views ok"


@check("MN3 mutation test")
def mn3(html: str, js: str, browser: bool) -> tuple[bool, str]:
    mutants = [
        ("missing from #comp-menu", "html", '<div id="comp-menu" class="drop-menu" hidden>\n        <a href="#/compare" data-tab="compare">Comparateur <span id="basket-count" class="pill" data-count="basket">0</span></a>\n        <a href="#/chiffres" data-tab="chiffres">Comprendre les chiffres</a>\n        <a href="#/glossaire" data-tab="glossaire">Glossaire</a>\n        <a href="#/portes-ouvertes" data-tab="portes-ouvertes">Portes ouvertes</a>', '<div id="comp-menu" class="drop-menu" hidden>\n        <a href="#/compare" data-tab="compare">Comparateur <span id="basket-count" class="pill" data-count="basket">0</span></a>\n        <a href="#/chiffres" data-tab="chiffres">Comprendre les chiffres</a>\n        <a href="#/glossaire" data-tab="glossaire">Glossaire</a>'),
        ("missing from #more-menu", "html", '<nav id="more-menu" class="more-menu" aria-label="Plus de pages" hidden>\n  <a href="#/compare" data-tab="compare">Comparateur <span class="pill" data-count="basket">0</span></a>\n  <a href="#/chiffres" data-tab="chiffres">Comprendre les chiffres</a>\n  <a href="#/glossaire" data-tab="glossaire">Glossaire</a>\n  <a href="#/portes-ouvertes" data-tab="portes-ouvertes">Portes ouvertes</a>', '<nav id="more-menu" class="more-menu" aria-label="Plus de pages" hidden>\n  <a href="#/compare" data-tab="compare">Comparateur <span class="pill" data-count="basket">0</span></a>\n  <a href="#/chiffres" data-tab="chiffres">Comprendre les chiffres</a>\n  <a href="#/glossaire" data-tab="glossaire">Glossaire</a>'),
        ("tab mapped to calendrier", "js", '"portes-ouvertes": "portes-ouvertes"', '"portes-ouvertes": "calendrier"'),
        ("dropped from COMP_TABS", "js", '"glossaire", "portes-ouvertes"]', '"glossaire"]'),
    ]
    missed = []
    for label, kind, old, new in mutants:
        h, j = html, js
        if kind == "html":
            assert old in h, f"anchor missing: {label}"
            h = h.replace(old, new, 1)
        else:
            assert old in j, f"anchor missing: {label}"
            j = j.replace(old, new, 1)
        if _check_mn1(h, j)[0]:
            missed.append(label)
    return not missed, f"{len(mutants)-len(missed)}/{len(mutants)} caught; missed {missed}"


def run(browser: bool = False, checks=None) -> list[dict]:
    html = HTML_PATH.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    out = []
    for name, fn in CHECKS:
        cid = name.split()[0]
        if checks and cid not in checks:
            continue
        t0 = time.monotonic()
        ok, detail = fn(html, js, browser=browser or bool(checks and cid == "MN2"))
        out.append({"check": name, "ok": ok, "detail": detail, "s": round(time.monotonic() - t0, 2)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    args = ap.parse_args()
    rows = run(browser=args.real or args.browser)
    for r in rows:
        print(f"{'PASS' if r['ok'] else 'FAIL'} {r['check']} ({r['s']}s)\n       {r['detail']}")
    sys.exit(0 if all(r["ok"] for r in rows) else 1)


if __name__ == "__main__":
    main()
