"""Red team of PR 5.1 (sprint 5, 28 December 2026): the keyboard, the fields and the map on a phone.

    python scripts/redteam_clavier_tel.py [--real] [--browser] [--db data/suptracker.duckdb]

KT1 the texts: every list the profile requires has its sentence, in French; the privacy page and the page say when the map's images are asked for
KT2 (--browser) at 320 and 390 px: no field of « Mon profil » hidden under the sticky bars when the keyboard reaches it; the five tabs on one
    line, and never over one another when the text is spaced out (WCAG 1.4.12); no field under 16 px (an iPhone zooms on it); an empty profile
    saved says each missing list under it, tied to its field, the first one focused, gone at the next choice; no request to OpenStreetMap
    while the map is off the screen, some once it is there; 0 JS error, no horizontal scroll
KT3 (--browser) every seeded bug is caught by KT2, in the browser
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
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
STATIC = ROOT / "suptracker" / "static"
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False, browser: bool = False):
        self.db, self.real, self.browser = db, real, browser
        self.js, self.css = (STATIC / "app.js").read_text(encoding="utf-8"), (STATIC / "style.css").read_text(encoding="utf-8")


@check("KT1 texts: a sentence for every list the profile requires; when the map's images are asked for")
def kt1(c: Ctx):
    js, bad = c.js, []
    vide = re.search(r"^const PF_VIDE = \{(.*)\};$", js, re.M)
    dits = dict(re.findall(r'(\w+): "([^"]+)"', vide.group(1))) if vide else {}
    form = js[js.index("const PF_SAVE = "):js.index('return `<form id="pf">${sit}${bac}')]
    voulus = set(re.findall(r'<select name="(\w+)"[^>]*? required', form)) | set(re.findall(r'<select name="(\w+)"\$\{[^}]*" required"', form))
    if not {"spe1", "spe2", "mention"} <= voulus or voulus - set(dits):
        bad.append(("lists without their sentence", sorted(voulus), sorted(dits)))
    if any(not t.endswith(".") or not re.search(r"\bchoisissez\b", t, re.I) for t in dits.values()):
        bad.append(dits)
    from suptracker import legal
    page = legal.confidentialite() if hasattr(legal, "confidentialite") else (ROOT / "suptracker" / "legal.py").read_text(encoding="utf-8")
    if "Quand la carte s'affiche à l'écran, votre navigateur télécharge le fond de carte" not in str(page) or "Quand vous ouvrez la carte" in str(page):
        bad.append("the privacy page says another moment")
    return not bad, str(bad)[:500]


BROWSER = r"""
const { chromium } = require('playwright'), fs = require('fs');
(async () => {
  const [base, js, css] = process.argv.slice(2);
  const browser = await chromium.launch(), out = [];
  for (const w of [320, 390]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: w === 320 ? 640 : 844 }, isMobile: true, hasTouch: true });
    const page = await ctx.newPage(), errs = [], r = { w };
    let osm = 0;
    page.on('pageerror', (e) => errs.push(String(e)));
    page.on('request', (q) => { if (q.url().includes('tile.openstreetmap')) osm++; });
    await page.route('**/tile.openstreetmap.org/**', (q) => q.abort());
    await page.route('**/static/app.js*', (q) => q.fulfill({ contentType: 'text/javascript', body: fs.readFileSync(js, 'utf8') }));
    await page.route('**/static/style.css*', (q) => q.fulfill({ contentType: 'text/css', body: fs.readFileSync(css, 'utf8') }));
    await page.goto(base + '/#/profil');
    await page.waitForSelector('#pf .pf-saved', { timeout: 60000 });
    // the machine's own font changed the verdict (GitHub, 28 December 2026): the tabs are measured in the font the site ships, as wide as a phone's
    await page.addStyleTag({ content: '.tabbar, .tabbar * { font-family: "Space Grotesk" !important; }' });
    r.police = await page.evaluate(async () => (await document.fonts.load('700 13px "Space Grotesk"')).length);
    await page.waitForTimeout(400);
    const barre = () => page.evaluate(() => { const q = [...document.querySelectorAll('.tabbar a, .tabbar button')];
      return { h: Math.round(q[0].closest('.tabbar').getBoundingClientRect().height), deborde: q.filter((e) => e.scrollWidth > e.clientWidth).length, etroit: q.filter((e) => e.getBoundingClientRect().width < 43.5).length,
        mots: q.map((e) => { const o = e.style.cssText; e.style.cssText = 'flex:none;width:max-content;min-width:0;white-space:nowrap'; const x = e.getBoundingClientRect().width; e.style.cssText = o; return Math.round(10 * x) / 10; }) }; });
    const petits = () => page.evaluate(() => [...document.querySelectorAll('input, select, textarea')].filter((e) => e.offsetParent && !['checkbox', 'radio', 'hidden', 'range', 'file'].includes(e.type)
      && parseFloat(getComputedStyle(e).fontSize) < 16).map((e) => e.id || e.name));
    r.barre = await barre();
    r.petits = await petits();
    // the keyboard goes twice round the form: down with the sticky bar over it, each stop seen
    r.caches = []; r.vus = 0;
    for (let i = 0; i < 60; i++) {
      await page.keyboard.press('Tab');
      const x = await page.evaluate(() => { const e = document.activeElement; if (!e || !e.closest('.pf-page') || e.closest('.pf-saved')) return null;
        const b = e.getBoundingClientRect(), sous = (y) => { const t = document.elementFromPoint(b.left + Math.min(b.width / 2, 150), y); return !!t && !!t.closest('.tabbar, .pf-saved'); };
        return [e.name || e.textContent.trim().slice(0, 30), sous((b.top + b.bottom) / 2) || sous(b.bottom - 3)]; });      // its foot too: half a field hidden is hidden
      if (x) { r.vus++; if (x[1]) r.caches.push(x[0]); }
    }
    // where a stop falls depends on the page's height: each field is also taken from the worst places, its foot under the bars
    // and in the least helpful browser: no scroll of its own when a corner shows, no scroll-padding added (GitHub's Chromium, 28 December 2026)
    r.caches.push(...await page.evaluate(async () => {
      document.documentElement.style.scrollPaddingBottom = '0px';
      const plis = [...document.querySelectorAll('.pf-page details:not([open])')];
      plis.forEach((d) => { d.open = true; });                              // a field in a closed fold is not on the page: opened, then closed again
      const out = [], q = [...document.querySelectorAll('.pf-page :is(a, button, input, select, textarea, summary)')].filter((e) => e.checkVisibility() && !e.closest('.pf-saved') && !e.disabled);
      for (const e of q) for (const bas of [6, 24, 60, 100, 140]) {
        document.activeElement.blur();
        const b0 = e.getBoundingClientRect();
        window.scrollBy({ top: b0.bottom - (innerHeight - bas), behavior: 'instant' });
        e.focus({ preventScroll: true });
        await new Promise((k) => requestAnimationFrame(() => requestAnimationFrame(k)));
        const b = e.getBoundingClientRect(), barre = [...document.querySelectorAll('.tabbar, .pf-saved')].filter((x) => ['fixed', 'sticky'].includes(getComputedStyle(x).position))
          .map((x) => x.getBoundingClientRect()).filter((x) => b.bottom > x.top + 2 && b.top < x.bottom);
        if (barre.length) out.push(`${e.name || e.textContent.trim().slice(0, 30)} from ${bas}: ${Math.round(b.bottom - Math.min(...barre.map((x) => x.top)))} px`);
      }
      plis.forEach((d) => { d.open = false; });
      document.documentElement.style.scrollPaddingBottom = '';
      return out;
    }));
    await page.click('#pf .pf-saved button');
    await page.waitForTimeout(300);
    r.dits = await page.evaluate(() => [...document.querySelectorAll('.pf-err')].map((e) => e.textContent));
    r.lies = await page.evaluate(() => [...document.querySelectorAll('#pf select[aria-invalid="true"]')].map((e) => { const d = document.getElementById(e.getAttribute('aria-describedby')); return [e.name, d ? d.textContent : null]; }));
    r.focus = await page.evaluate(() => document.activeElement.name);
    r.large = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    await page.selectOption('[name=spe1]', 'MATHS');
    await page.waitForTimeout(800);
    r.apres = await page.evaluate(() => document.querySelectorAll('.pf-err').length);
    await page.goto(base + '/#/carte');
    await page.waitForSelector('.carte-list .carte-rc', { timeout: 60000 });
    await page.waitForTimeout(1200);
    r.petits.push(...await petits());
    r.osmAvant = osm;
    await page.evaluate(() => document.getElementById('carte-osm').scrollIntoView());
    await page.waitForTimeout(1500);
    r.osmApres = osm;
    await page.addStyleTag({ content: '* { letter-spacing: .12em !important; word-spacing: .16em !important; line-height: 1.5 !important; }' });
    r.espace = await barre();
    r.errs = errs;
    out.push(r);
    await ctx.close();
  }
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def server(db: Path):
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                           cwd=str(ROOT), env={**os.environ, "SUPTRACKER_DB": str(db)})
    for _ in range(120):
        try:
            socket.create_connection(("127.0.0.1", port), 0.5).close()
            break
        except OSError:
            time.sleep(0.5)
    return srv, f"http://127.0.0.1:{port}"


def lire(base: str, js: str, css: str) -> list[dict] | str:
    with tempfile.TemporaryDirectory() as d:
        fs = [Path(d) / n for n in ("p.js", "app.js", "style.css")]
        for f, t in zip(fs, (BROWSER, js, css)):
            f.write_text(t, encoding="utf-8")
        r = subprocess.run([shutil.which("node"), str(fs[0]), base, str(fs[1]), str(fs[2])], capture_output=True, text=True, timeout=240, cwd=str(ROOT))
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else r.stderr[-400:]


def fautes(mesures) -> list:
    if isinstance(mesures, str):
        return [mesures]
    bad = []
    for m in mesures:
        w = m["w"]
        if m["caches"] or m["vus"] < 15:
            bad.append((w, "a field under a bar", m["caches"][:6], len(m["caches"]), m["vus"]))
        if not m["police"]:
            bad.append((w, "the site's own font not loaded: the tabs were measured in another one"))
        if m["barre"]["deborde"] or m["barre"]["h"] > 75 or m["barre"]["etroit"] or m["espace"]["deborde"]:
            bad.append((w, "the tab bar", m["barre"], m["espace"]))
        if m["petits"]:
            bad.append((w, "under 16 px", m["petits"]))
        if len(m["dits"]) != 3 or [x[1] for x in m["lies"]] != m["dits"] or m["focus"] != "spe1" or m["apres"]:
            bad.append((w, "the missing lists", m["dits"], m["lies"], m["focus"], m["apres"]))
        if m["osmAvant"] or not m["osmApres"]:
            bad.append((w, "OpenStreetMap", m["osmAvant"], m["osmApres"]))
        if m["errs"] or m["large"] > 1:
            bad.append((w, "errors or horizontal scroll", m["errs"][:2], m["large"]))
    return bad


@check("KT2 (--browser) at 320 and 390 px: focus seen, tabs on one line, 16 px, missing lists said, no map request before the map is seen")
def kt2(c: Ctx):
    if not c.browser or not shutil.which("node"):
        return True, "skipped (no --browser)"
    srv, base = server(c.db)
    try:
        bad = fautes(lire(base, c.js, c.css))
    finally:
        srv.terminate()
    return not bad, str(bad)[:900]


def m_(src, a, b):
    assert src.count(a) == 1, (a, src.count(a))
    return src.replace(a, b)


def mutants(js, css):
    yield "a field under the save bar", js, m_(css, ":not(.pf-saved *) { scroll-margin-bottom: calc(168px + env(safe-area-inset-bottom)); }", ":not(.pf-saved *) { scroll-margin-bottom: 0; }")
    yield "a field half under the save bar", js, m_(css, "scroll-margin-bottom: calc(168px + env(safe-area-inset-bottom));", "scroll-margin-bottom: 120px;")
    yield "the page leaves the scroll to the browser", m_(js, 'el.matches(":focus-visible")) el.scrollIntoView(', 'el.matches(":focus-visible")) false && el.scrollIntoView('), css
    yield "words over the next tab", js, m_(css, "white-space: normal; line-height: 1.15; text-align: center; overflow-wrap: anywhere;", "white-space: nowrap; line-height: 1.15; text-align: center;")
    yield "14 px fields", js, m_(css, "select, textarea, .cs-field input, .cs-field select { font-size: var(--fs-md); }", "textarea { font-size: var(--fs-md); }")
    yield "the browser's own bubble", m_(js, "      e.preventDefault();\n      const id = `pf-err-${el.name}`;", "      return;\n      const id = `pf-err-${el.name}`;"), css
    yield "a message tied to nothing", m_(js, '      el.setAttribute("aria-describedby", id);\n', ""), css
    yield "the map's images at once", m_(js, "    if (!window.IntersectionObserver) poser();\n    else new", "    poser();\n    if (window.IntersectionObserver) new"), css
    yield "never the map's images", m_(js, "if (es.some((x) => x.isIntersecting)) { o.disconnect(); poser(); }", "if (es.some((x) => x.isIntersecting)) { o.disconnect(); }"), css


@check("KT3 (--browser) every seeded bug is caught in the browser")
def kt3(c: Ctx):
    tous = list(mutants(c.js, c.css))            # their anchors are read even without a browser
    if not c.browser or not shutil.which("node"):
        return True, f"skipped (no --browser), {len(tous)} anchors read"
    srv, base = server(c.db)
    try:
        rates = [nom for nom, js, css in tous if not fautes(lire(base, js, css))]
    finally:
        srv.terminate()
    return not rates, f"{len(tous)} mutants; survivors {rates}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None, browser: bool = False) -> list[dict]:
    c, out = Ctx(db or ROOT / "data" / "suptracker.duckdb", real, browser), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": str(detail), "s": round(time.time() - t, 1)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
