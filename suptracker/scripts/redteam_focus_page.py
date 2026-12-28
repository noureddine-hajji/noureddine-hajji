"""Red team of two technical fixes (audit 12, lot 3, 28 December 2026): the keyboard focus after a redraw, the long help texts on a phone.

    python scripts/redteam_focus_page.py [--browser]

FP1 wiring: each of the thirteen controls that redraw « Où je me situe », « Je me réoriente » or the shared-computer card says where the focus goes
FP2 the panel of a long help text: its rules in the script and the style sheet (threshold, text escaped, closed by a new page)
FP3 browser: with real key presses the focus is never on the page's body, on the element named here and on the screen; the longest text of
    a small phone starts in sight, scrolls under a finger to its last line, and « Fermer », a tap elsewhere, Escape and a new page close it
FP4 mutants: the wiring in memory, the behaviour in the browser (--browser)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402

CHECKS: list = []
# the control, then the redraw that must follow it (written from the pages, not from a pattern)
REDRAWS = {
    "gate": 'gardeFocus(viewParcours(), [`[data-gate="${el.dataset.gate}"]`, "h1"])',
    "type": 'gardeFocus(null, ["#stage3 h2"], "", false)',
    "allf": 'gardeFocus(viewParcours(), ["#allf", "h1"])',
    "allpos": 'gardeFocus(viewParcours(), ["#allpos", "#stage3 h2"])',
    "oh": 'gardeFocus(viewParcours(), ["#oh", "#stage3 h2"])',
    "racad": 'gardeFocus(draw(), ["#racad"])',
    "rhome": 'gardeFocus(draw(), ["#rhome", "#racad"])',
    "raut": 'gardeFocus(draw(), ["#raut"])',
    "rpaid": 'gardeFocus(draw(), ["#rliste"])',
    "rmore": 'gardeFocus(draw(), [`table.stack tr:nth-child(${n + 2}) a`, "#rliste"])',
    "reo-me": 'gardeFocus(draw(), ["#reo-back", "h1"])',
    "partage": 'gardeFocus(redraw(), ["#pf-partage", "#pf-avant button", "#pf-partage-card h2"])',
}


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, browser=False):
        self.browser = browser
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text(encoding="utf-8")
        self.css = (ROOT / "suptracker" / "static" / "style.css").read_text(encoding="utf-8")


@check("FP1 wiring: every control that redraws the page says where the focus goes")
def fp1(c):
    bad = [k for k, v in REDRAWS.items() if c.js.count(v) != 1]
    page = c.js[c.js.index("  $view.querySelectorAll(\"[data-gate]\")"):c.js.index("// Mes vœux outside terminale: the estimated access")]
    # « Ma ville », the profile's buttons and the national table are other pages, with their own steps
    bare = r"(?:data-gate|data-type|allf|allpos|\boh\b|racad|rhome|raut|rpaid|rmore|reo-me)[^\n]*=> \{[^\n]*[;{] (?:viewParcours|draw)\(\); \}"
    bad += [("a bare redraw", m.group(0)[:80]) for m in re.finditer(bare, page)]
    if 'id="rliste"' not in c.js:
        bad.append("the list's heading has no name to go to")
    return not bad, bad or f"{len(REDRAWS)} controls"


@check("FP2 the long help text: a phone only, from 600 characters, escaped, closed by a new page, scrolled inside")
def fp2(c):
    js = c.js[c.js.index("const TIP_LONG = 600;"):c.js.index("// a tooltip can be dismissed with Escape")]
    bad = [w for w in ("!narrow() ||", ".length <= TIP_LONG", "${esc(tip.dataset.tip)}", '"hashchange", () => tipPanneau(null)', ">Fermer</button>",
                       '["pointerdown", "focusin"]') if js.count(w) != 1]
    phone = c.css[c.css.index("on a phone a tooltip is a band above the tab bar"):][:2200]
    bad += [w for w in (".tip.tip-ouvert::after { display: none; }", ".tip-texte { overflow-y: auto;", "max-height: 65dvh;", "min-height: 44px;") if w not in phone]
    return not bad, bad


BROWSER = r"""
const { chromium } = require("playwright");
(async () => {
  const [B, a, z] = [process.argv[1], process.argv[2], process.argv[3]];
  const b = await chromium.launch(), out = {}, errs = [];
  const open = async (opts, url, prof) => {
    const c = await b.newContext(opts), p = await c.newPage();
    p.on("pageerror", (e) => errs.push(String(e)));
    if (a) await p.route("**/app.js*", async (r) => { const s = await (await r.fetch()).text(); if (!s.includes(a)) errs.push("anchor"); await r.fulfill({ contentType: "text/javascript", body: s.replace(a, () => z) }); });
    await c.addInitScript((x) => { if (x && !sessionStorage.vu) { sessionStorage.vu = "1"; localStorage.setItem("profile", JSON.stringify(x)); } }, prof);
    await p.goto(B + url, { waitUntil: "networkidle" });
    return [c, p];
  };
  const P = { serie: "bg", spe1: "MATHS", spe2: "PC", mention: "ab", academie: "Lyon", statut: "terminale" }, wide = { viewport: { width: 1280, height: 800 } };
  const press = async (p, sel, k, wants, n = 0) => {
    const l = p.locator(sel).nth(n);
    await l.waitFor({ timeout: 15000 });
    await l.focus();
    if (k === "ArrowDown") await l.selectOption({ index: 5 }); else await p.keyboard.press(k);
    const ok = await p.waitForFunction((w) => { const x = document.activeElement, r = x.getBoundingClientRect(); return x !== document.body && x.matches(w) && r.bottom > 0 && r.top < innerHeight; }, wants, { timeout: 8000 }).then(() => true, () => false);
    await p.waitForTimeout(300);
    out[sel] = ok && await p.evaluate((w) => document.activeElement.matches(w), wants);
  };
  const parcours = async () => {
    const [, p] = await open(wide, "/#/parcours", P);
    await press(p, "[data-gate]", "Space", "[data-gate]");
    await press(p, "#allf", "Enter", "#allf");
    await press(p, '[data-type="licence sciences juridiques"]', "Enter", "#stage3 h2");
    await press(p, "#allpos", "Enter", "#allpos");
    await press(p, "#oh", "Space", "#oh");
  };
  const reo = async () => {
    const [, p] = await open(wide, "/#/reorientation", null);
    await press(p, "#rmore", "Enter", "table.stack a");
    await press(p, "#rpaid", "Enter", "#rliste");
    await press(p, "#racad", "ArrowDown", "#racad");
    await press(p, "#rhome", "Space", "#rhome");
    await press(p, "#raut", "Space", "#raut");
    await press(p, "#reo-me", "Enter", "#reo-back");
  };
  const partage = async () => {
    const [, p] = await open(wide, "/#/profil", P);
    await press(p, "#pf-partage", "Space", "#pf-avant button");
    await press(p, "#pf-avant-mine", "Enter", "#pf-partage");
  };
  const bulle = async () => {
    const [c, p] = await open({ viewport: { width: 360, height: 640 }, hasTouch: true, isMobile: true }, "/#/parcours", P);
    const cdp = await c.newCDPSession(p);
    const drag = async () => {
      const t = (type, y) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x: 150, y }] });
      await t("touchStart", 450); for (let i = 1; i <= 12; i++) { await t("touchMove", 450 - 20 * i); await p.waitForTimeout(16); } await t("touchEnd"); await p.waitForTimeout(250);
    };
    await p.locator('[data-type="licence sciences juridiques"]').click();             // its table carries the longest text of the site
    await p.waitForFunction(() => [...document.querySelectorAll(".tip")].some((t) => t.dataset.tip.length > 1500), null, { timeout: 15000 });
    await p.waitForTimeout(800);
    const i = await p.$$eval(".tip", (x) => x.map((t, k) => [t.dataset.tip.length, k]).sort((u, v) => v[0] - u[0])[0][1]), l = p.locator(".tip").nth(i);
    const st = () => p.evaluate(() => { const e = document.getElementById("tip-panneau"); if (!e) return null; const r = e.getBoundingClientRect(), x = e.firstChild;
      return { vue: r.top >= 0 && r.bottom <= innerHeight, reste: x.scrollHeight - x.clientHeight - x.scrollTop, texte: x.textContent.length, deborde: document.documentElement.scrollWidth - innerWidth }; });
    const ouvre = () => l.evaluate((e) => e.click());
    await l.scrollIntoViewIfNeeded(); await l.tap(); await p.waitForTimeout(200);
    const s0 = await st(), y = await p.evaluate(() => scrollY);
    for (let k = 0; k < 5; k++) await drag();
    const s1 = await st();
    out.bulle = !!s0 && s0.vue && s0.texte > 600 && s0.deborde <= 0 && !!s1 && s1.reste < 2 && await p.evaluate(() => scrollY) === y;
    if (!out.bulle) errs.push("bulle " + JSON.stringify([s0, s1, y, await p.evaluate(() => scrollY)]));
    if (!s0) return;
    await p.locator("#tip-panneau button").tap({ timeout: 5000 });
    out.fermer = !(await st()) && await p.evaluate(() => document.activeElement.classList.contains("tip"));
    await ouvre(); const re = await st(); 
    const vide = await p.evaluate(() => { const h = document.getElementById("tip-panneau").getBoundingClientRect().top;        // a spot of the page that does nothing
      for (let v = 5; v < h - 5; v += 5) { const e = document.elementFromPoint(180, v); if (e && !e.closest("a, button, input, select, label, summary, .tip")) return v; } return null; });
    await p.touchscreen.tap(180, vide); await p.waitForTimeout(400); out.ailleurs = !!re && !(await st());      // the tap's own mouse events come late
    const bulleVue = () => l.evaluate((e) => { const s = getComputedStyle(e, "::after"); return s.display !== "none" && s.content !== "none"; });
    await l.focus(); await ouvre(); await ouvre(); out.meme = !(await st()) && !(await bulleVue());                  // the same button again
    await p.evaluate(() => document.activeElement.blur()); await l.focus(); await ouvre();
    await p.evaluate(() => document.querySelector("h1").dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }))); out.glisse = !(await st()) && !(await bulleVue());   // a finger that starts to scroll the page
    await ouvre(); await p.keyboard.press("Escape"); out.echap = !(await st());
    await ouvre(); await p.evaluate(() => { location.hash = "#/voeux"; }); await p.waitForTimeout(400); out.page = !(await st());
    const [, w] = await open(wide, "/#/parcours", P);
    await w.waitForSelector(".tip[data-tip]"); await w.$$eval(".tip", (x) => x.forEach((t) => t.click())); out.ordinateur = !(await w.$("#tip-panneau"));
  };
  await Promise.all([parcours, reo, partage, bulle].map((f) => f().catch((e) => { out[f.name] = false; errs.push(f.name + " " + String(e).slice(0, 200)); })));
  console.log(JSON.stringify({ out, errs }));
  await b.close();
})();
"""


class Serveur:
    """The application on a free port, for the browser checks."""

    def __enter__(self):
        import os
        import socket
        import subprocess
        import time
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        self.p = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                                  cwd=str(ROOT), env=dict(os.environ))
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        return f"http://127.0.0.1:{port}"

    def __exit__(self, *a):
        self.p.terminate()


def navigue(base: str, avant: str = "", apres: str = "") -> dict:
    r = nodefile.run(["node", "-e", BROWSER, base, avant, apres], capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


N_VUS = 21        # thirteen presses, then the panel's eight


@check("FP3 browser: the focus stays on the page after each press; the longest help text of a small phone is read whole and closes")
def fp3(c):
    if not c.browser:
        return True, "skipped (run with --browser)"
    with Serveur() as base:
        d = navigue(base)
    bad = [k for k, v in d["out"].items() if not v]
    if len(d["out"]) != N_VUS:
        bad.append(f"{len(d['out'])} results of {N_VUS}")
    return not bad and not d["errs"], bad or d["errs"][:3] or f"{len(d['out'])} results"


MUTANTS = tuple((f"{k}: the focus is lost", v, re.sub(r"^gardeFocus\((.*?\)|null), .*$", r"(\1)", v)) for k, v in REDRAWS.items()) + (
    ("the text of a panel raw", "${esc(tip.dataset.tip)}", "${tip.dataset.tip}"),
    ("the panel on a computer too", "!narrow() || (tip.dataset.tip", "(tip.dataset.tip"),
    ("the panel stays on the next page", 'window.addEventListener("hashchange", () => tipPanneau(null));', ""),
)
# what only a browser sees: (name, anchor, replacement, results that must fail)
VIVANTS = (
    ("the page is scrolled twice, the heading missed", '["#stage3 h2"], "", false)', '["#stage4 h2"], "", false)', '[data-type="licence sciences juridiques"]'),
    ("the wrong row after « Afficher de plus »", "tr:nth-child(${n + 2}) a`, \"#rliste\"", "tr:nth-child(${n + 9999}) a`, \"#rliste\"", "#rmore"),
    ("the disabled box named alone", '["#pf-partage", "#pf-avant button", "#pf-partage-card h2"]', '["#pf-partage"]', "#pf-partage"),
    ("a tap elsewhere leaves the panel", '["pointerdown", "focusin"]', "[]", "ailleurs"),
    ("the cut bubble comes back once closed", 'if (t.matches(":hover, :focus")) t.classList.add("tip-off");', "", "glisse"),
    ("the panel never opens", "if (t) tipPanneau(t); });", "});", "bulle"),
)


@check("FP4 mutants")
def fp4(c):
    vrai, survivent = c.js, []
    for nom, a, z in MUTANTS:
        if vrai.count(a) != 1 or a == z:
            survivent.append(f"{nom} (anchor {vrai.count(a)})")
            continue
        c.js = vrai.replace(a, z)
        if fp1(c)[0] and fp2(c)[0]:
            survivent.append(nom)
    c.js = vrai
    n = len(MUTANTS)
    if c.browser:
        from concurrent.futures import ThreadPoolExecutor
        with Serveur() as base, ThreadPoolExecutor(2) as ex:
            for (nom, _a, _z, attendu), d in zip(VIVANTS, ex.map(lambda m: navigue(base, m[1], m[2]), VIVANTS)):
                if d["out"].get(attendu) is not False or "anchor" in d["errs"]:
                    survivent.append(nom)
        n += len(VIVANTS)
    return not survivent, f"{n - len(survivent)}/{n} caught; missed {survivent}"


def run(browser: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(browser), []
    for name, fn in CHECKS:
        if checks and name.split()[0] not in checks:
            continue
        try:
            ok, info = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, info = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(info)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true")
    res = run(ap.parse_args().browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
