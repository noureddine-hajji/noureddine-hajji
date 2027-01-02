"""PR 18.7: « Portes ouvertes » is in both menus (desktop Comprendre and phone Plus).

Checks (MN1-MN3):
  MN1  static invariants: exact same label & href in #comp-menu and #more-menu,
       TAB_OF["portes-ouvertes"] === "portes-ouvertes", included in COMP_TABS and MORE_TABS.
  MN2  (--browser / --real) Node Playwright (matches CI `suptracker.yml` / `suptracker-browser.yml`)
       at 320, 390, and 1280 px, light and dark: button visible, target >= 40 px tall, not clipped,
       single tab marked aria-current="page" on #/portes-ouvertes, keyboard Escape closes menu.
  MN3  mutation test: 4 seeded bugs must each be caught by MN1.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402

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
def mn1(html: str, js: str, browser: bool, db: Path | None = None) -> tuple[bool, str]:
    return _check_mn1(html, js)


BROWSER_MN2 = r"""
const { chromium } = require("playwright");
(async () => {
  const base = process.argv[1];
  const errs = [];
  const viewports = [
    [320, 640, "#more-btn", "#more-menu"],
    [390, 844, "#more-btn", "#more-menu"],
    [1280, 800, "#comp-btn", "#comp-menu"],
  ];
  const br = await chromium.launch();
  try {
    for (const [width, height, btnSel, menuSel] of viewports) {
      for (const scheme of ["light", "dark"]) {
        const ctx = await br.newContext({ viewport: { width, height }, colorScheme: scheme });
        const page = await ctx.newPage();
        const jsErrs = [];
        page.on("pageerror", (e) => jsErrs.push(String(e)));
        await page.goto(base + "/#/portes-ouvertes");
        await page.waitForSelector("h1", { timeout: 60000 });
        await page.click(btnSel);
        await page.waitForSelector(menuSel + ' a[href="#/portes-ouvertes"]', { state: "visible" });
        const info = await page.evaluate(([bSel, mSel]) => {
          const menu = document.querySelector(mSel);
          const a = menu.querySelector('a[href="#/portes-ouvertes"]');
          const r = a.getBoundingClientRect();
          const mr = menu.getBoundingClientRect();
          const btn = document.querySelector(bSel);
          const cur = [...document.querySelectorAll('[data-tab][aria-current="page"]')].map((e) => e.dataset.tab);
          const last = menu.lastElementChild.getBoundingClientRect();
          return {
            h: r.height,
            w: r.width,
            clippedX: document.documentElement.scrollWidth > window.innerWidth + 1,
            lastVisible: last.bottom <= mr.bottom + 2 || menu.scrollHeight > menu.clientHeight,
            btnCur: btn.classList.contains("current"),
            aCur: a.getAttribute("aria-current"),
            curSet: [...new Set(cur)],
          };
        }, [btnSel, menuSel]);
        if (info.h < 40) errs.push(width + "/" + scheme + " height too small: " + info.h);
        if (info.clippedX) errs.push(width + "/" + scheme + " horizontal overflow");
        if (!info.lastVisible) errs.push(width + "/" + scheme + " last menu item clipped");
        if (!info.btnCur || info.aCur !== "page" || JSON.stringify(info.curSet) !== JSON.stringify(["portes-ouvertes"])) {
          errs.push(width + "/" + scheme + " bad active state: " + JSON.stringify(info));
        }
        await page.keyboard.press("Escape");
        if (await page.isVisible(menuSel)) errs.push(width + "/" + scheme + " Escape did not close menu");
        if (jsErrs.length) errs.push(width + "/" + scheme + " js errors: " + jsErrs.join("; "));
        await ctx.close();
      }
    }
  } finally {
    await br.close();
  }
  console.log(JSON.stringify(errs));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@check("MN2 browser (320/390/1280, light/dark)")
def mn2(html: str, js: str, browser: bool, db: Path | None = None) -> tuple[bool, str]:
    node_ = shutil.which("node")
    db_path = Path(db) if db else (ROOT / "data" / "suptracker.duckdb")
    if not browser or not node_ or not db_path.is_file():
        return True, "skipped (no --browser, node or warehouse)"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT), env={**os.environ, "SUPTRACKER_DB": str(db_path)},
    )
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run([node_, "-e", BROWSER_MN2, f"http://127.0.0.1:{port}"], capture_output=True, text=True, timeout=180, cwd=str(ROOT))
    finally:
        srv.terminate()
        srv.wait()
    if r.returncode:
        return False, r.stderr.strip()[-400:]
    errs = json.loads(r.stdout.strip().splitlines()[-1])
    return not errs, "; ".join(errs) or "6/6 views ok"


@check("MN3 mutation test")
def mn3(html: str, js: str, browser: bool, db: Path | None = None) -> tuple[bool, str]:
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


def run(browser: bool = False, checks=None, db: Path | None = None) -> list[dict]:
    html = HTML_PATH.read_text(encoding="utf-8")
    js = APP_JS.read_text(encoding="utf-8")
    out = []
    for name, fn in CHECKS:
        cid = name.split()[0]
        if checks and cid not in checks:
            continue
        t0 = time.monotonic()
        ok, detail = fn(html, js, browser=browser or bool(checks and cid == "MN2"), db=db)
        out.append({"check": name, "ok": ok, "detail": detail, "s": round(time.monotonic() - t0, 2)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--db", type=Path, default=None)
    args = ap.parse_args()
    rows = run(browser=args.real or args.browser, db=args.db)
    for r in rows:
        print(f"{'PASS' if r['ok'] else 'FAIL'} {r['check']} ({r['s']}s)\n       {r['detail']}")
    sys.exit(0 if all(r["ok"] for r in rows) else 1)


if __name__ == "__main__":
    main()
