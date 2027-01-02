"""PR 19.4: an old tab never writes back a profile or draft erased in another tab.

Checks (DO1-DO4):
  DO1  source invariants: storage listener passes e.newValue, null/"null"/key===null detection,
       AUTRE_ONGLET fallback for unrelated pages, exact user-facing message, sequence guards
       in viewProfil and viewProjet, existing AUTRE_ONGLET.pistes and transferRefresh() kept.
  DO2  Node execution of real `autreOnglet`: all erase/non-erase matrix cases (null, "null",
       key===null, single draft removed, profile erase while on projet, projet erase while on
       profil/voeux, non-erase profile edit).
  DO3  (--browser / --real) two REAL Node Playwright tabs sharing localStorage (matches CI
       `suptracker.yml` / `suptracker-browser.yml` Node Playwright installation):
         1) profile (moyenne 13.7 + lycée), « Tout effacer » in tab 2 -> tab 1 empties & warns;
            changing boursier in tab 1 leaves no moyenne/lycée in storage;
         2) same with « Effacer mon profil » in tab 2 (`newValue === "null"`);
         3) two drafts (23730 & 5674), delete only 23730 in tab 2 -> 5674 stays in tab 1 and
            typing in 5674 never restores 23730;
         4) two drafts, « Tout effacer » in tab 2 -> tab 1 empties & warns, nothing restored;
         5) vœu added in tab 2 while typing in tab 1's draft -> text & cursor intact.
  DO4  mutation test: 7 seeded bugs must each be caught by DO1/DO2.

Usage:
  python scripts/redteam_deux_onglets.py
  python scripts/redteam_deux_onglets.py --real
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402

MSG = "Vos données ont été effacées dans un autre onglet. Ce formulaire a donc été vidé."
APP_JS = ROOT / "suptracker" / "static" / "app.js"
CHECKS: list[str] = []


def check(name: str):
    def deco(fn):
        CHECKS.append(name)
        return fn
    return deco


def _top_block(js: str, name: str) -> str:
    idx = js.index(name)
    brace = js.index("{", idx)
    depth = 0
    for i in range(brace, len(js)):
        if js[i] == "{":
            depth += 1
        elif js[i] == "}":
            depth -= 1
            if depth == 0:
                return js[idx:i + 1]
    raise AssertionError(f"unclosed block for {name}")


def _extract_autre_onglet(js: str) -> str:
    start = js.index("const EFFACE_ONGLET_MSG =")
    end = js.index("function appVoeuButton(", start)
    return js[start:end]


def check_do1(js: str) -> dict:
    t0 = time.monotonic()
    errs = []
    if f'const EFFACE_ONGLET_MSG = "{MSG}";' not in js:
        errs.append("missing or changed EFFACE_ONGLET_MSG")
    if "autreOnglet(e.key, e.newValue)" not in js:
        errs.append("storage listener does not pass e.newValue")
    block = _top_block(js, "function autreOnglet")
    if 'v === "null"' not in block or "v === null" not in block:
        errs.append('autreOnglet does not check null and "null"')
    if "k === null" not in block:
        errs.append("autreOnglet does not treat key===null as erased")
    if 'pistes: ["interets", "une-page"]' not in _top_block(js, "const AUTRE_ONGLET"):
        errs.append("AUTRE_ONGLET.pistes altered")
    if "transferRefresh();" not in block:
        errs.append("transferRefresh() dropped from autreOnglet")
    if "AUTRE_ONGLET[k] || []" not in block:
        errs.append("missing empty-route fallback for AUTRE_ONGLET[k]")
    if js.count("if (monSeq !== profilSeq) return;") < 8:
        errs.append("viewProfil missing one or more monSeq !== profilSeq guards")
    if "if (monSeq !== projetSeq || $view.dataset.rendered !== mk) return;" not in js:
        errs.append("viewProjet missing monSeq !== projetSeq guard")
    if 'id="pf-efface-msg"' not in js or 'id="pj-efface-msg"' not in js:
        errs.append("missing status message element ids")
    return {"check": "DO1 source invariants", "ok": not errs, "detail": "; ".join(errs) or "ok", "s": round(time.monotonic() - t0, 2)}


def check_do2(js: str) -> dict:
    t0 = time.monotonic()
    snippet = _extract_autre_onglet(js)
    harness = f"""
const cases = [];
function runCase(name, page, k, v) {{
  let routes = 0, pfOrig = "12345";
  let location = {{ pathname: "/", hash: "#/" + page }};
  const META = {{ ok: true }};
  const voeux = {{ render() {{}} }};
  const basket = {{ render() {{}} }};
  const appVoeuBoutons = () => {{}};
  const transferRefresh = () => {{}};
  const voeuButton = () => "";
  const compareButton = () => "";
  const document = {{ querySelectorAll: () => [] }};
  const pathRoute = () => "";
  const route = () => {{ routes++; }};
  const partageOn = () => false;
  const window = undefined;
  let projetSeq = 1;
  let pfOrigine = pfOrig;
  {snippet}
  const pf0 = profilSeq, pj0 = projetSeq;
  autreOnglet(k, v);
  cases.push({{ name, routes, pfDelta: profilSeq - pf0, pjDelta: projetSeq - pj0, efface: effaceOnglet, pfOrigine }});
}}
runCase("profile_null_on_profil", "profil", "profile", null);
runCase("profile_strnull_on_profil", "profil", "profile", "null");
runCase("clear_on_profil", "profil", null, null);
runCase("clear_on_projet", "projet", null, null);
runCase("projet_null_on_projet", "projet", "projet", null);
runCase("projet_strnull_on_projet", "projet", "projet", "null");
runCase("projet_null_on_profil", "profil", "projet", null);
runCase("projet_null_on_voeux", "voeux", "projet", null);
runCase("profile_null_on_projet", "projet", "profile", null);
runCase("projet_one_left_on_projet", "projet", "projet", JSON.stringify({{ "5674": {{ coches: [], brouillon: "ok" }} }}));
runCase("profile_edit_on_profil", "profil", "profile", JSON.stringify({{ serie: "bg" }}));
runCase("voeux_null_on_profil", "profil", "voeux", null);
runCase("voeux_null_on_voeux", "voeux", "voeux", null);
console.log(JSON.stringify(cases));
"""
    proc = nodefile.run(["node", "-e", harness], capture_output=True, text=True, timeout=15)
    if proc.returncode != 0:
        return {"check": "DO2 autreOnglet matrix (Node)", "ok": False, "detail": proc.stderr.strip()[:300], "s": round(time.monotonic() - t0, 2)}
    rows = {r["name"]: r for r in json.loads(proc.stdout)}
    expect = {
        "profile_null_on_profil": (1, 1, 0, "profil", None),
        "profile_strnull_on_profil": (1, 1, 0, "profil", None),
        "clear_on_profil": (1, 1, 0, "profil", None),
        "clear_on_projet": (1, 0, 1, "projet", "12345"),
        "projet_null_on_projet": (1, 0, 1, "projet", "12345"),
        "projet_strnull_on_projet": (1, 0, 1, "projet", "12345"),
        "projet_null_on_profil": (0, 0, 0, "", "12345"),
        "projet_null_on_voeux": (0, 0, 0, "", "12345"),
        "profile_null_on_projet": (0, 0, 0, "", "12345"),
        "projet_one_left_on_projet": (0, 0, 0, "", "12345"),
        "profile_edit_on_profil": (0, 0, 0, "", "12345"),
        "voeux_null_on_profil": (0, 0, 0, "", "12345"),
        "voeux_null_on_voeux": (1, 0, 0, "", "12345"),
    }
    errs = []
    for name, want in expect.items():
        r = rows[name]
        got = (r["routes"], r["pfDelta"], r["pjDelta"], r["efface"], r["pfOrigine"])
        if got != want:
            errs.append(f"{name}: got {got}, want {want}")
    return {"check": "DO2 autreOnglet matrix (Node)", "ok": not errs, "detail": "; ".join(errs) or f"{len(expect)}/13 cases ok", "s": round(time.monotonic() - t0, 2)}


BROWSER_DO3 = r"""
const { chromium } = require("playwright");
(async () => {
  const base = process.argv[1];
  const MSG = process.argv[2];
  const errs = [];
  const prof = {
    statut: "terminale", serie: "bg", spe1: "MATHS", spe2: "SES",
    mention: "ab", moyenne: 13.7, boursier: false, academie: "Lyon",
    lycee: { uai: "0690026D", nom: "Lycée du Parc", commune: "Lyon" },
  };
  const toggleBoursier = async (page) => {
    await page.evaluate(() => {
      const cb = document.querySelector('input[name="boursier"]');
      const det = cb && cb.closest("details");
      if (det && !det.open) det.open = true;
    });
    await page.click('input[name="boursier"]');
  };
  const openDraft = async (page, cod) => {
    await page.evaluate((c) => {
      const d = document.getElementById("pj-" + c);
      if (d && !d.open) d.open = true;
    }, cod);
  };
  const br = await chromium.launch();
  try {
    // Case 1: Tout effacer in tab 2 while tab 1 is on #/profil
    let ctx = await br.newContext();
    let p1 = await ctx.newPage(), p2 = await ctx.newPage();
    p1.on("pageerror", (e) => errs.push("case1 pageerror: " + e));
    await p1.goto(base + "/#/profil");
    await p1.waitForSelector("#pf");
    await p1.evaluate((p) => {
      localStorage.setItem("profile", JSON.stringify(p));
      localStorage.setItem("voeux", JSON.stringify(["23730", "5674"]));
      localStorage.setItem("projet", JSON.stringify({ "23730": { coches: [], brouillon: "Brouillon" } }));
    }, prof);
    await p1.reload();
    await p1.waitForSelector("#pf-erase");
    await p2.goto(base + "/#/profil");
    await p2.waitForSelector("#pf-erase-all");
    await p2.click("#pf-erase-all");
    await p2.click("#pf-erase-all-yes");
    await p1.waitForSelector("#pf-efface-msg", { timeout: 5000 });
    const msg1 = (await p1.textContent("#pf-efface-msg")) || "";
    if (!msg1.includes(MSG)) errs.push("case1 msg: " + msg1);
    await toggleBoursier(p1);
    await p1.waitForTimeout(300);
    const st1 = await p1.evaluate(() => localStorage.getItem("profile"));
    if (st1 !== null && (st1.includes("13.7") || st1.includes("0690026D"))) errs.push("case1 restored profile: " + st1);
    await ctx.close();

    // Case 2: Effacer mon profil in tab 2 (writes "null") while tab 1 is on #/profil
    ctx = await br.newContext();
    p1 = await ctx.newPage(); p2 = await ctx.newPage();
    p1.on("pageerror", (e) => errs.push("case2 pageerror: " + e));
    await p1.goto(base + "/#/profil");
    await p1.waitForSelector("#pf");
    await p1.evaluate((p) => localStorage.setItem("profile", JSON.stringify(p)), prof);
    await p1.reload();
    await p1.waitForSelector("#pf-erase");
    await p2.goto(base + "/#/profil");
    await p2.waitForSelector("#pf-erase");
    await p2.click("#pf-erase");
    await p2.click("#pf-erase-yes");
    await p1.waitForSelector("#pf-efface-msg", { timeout: 5000 });
    await toggleBoursier(p1);
    await p1.waitForTimeout(300);
    const st2 = await p1.evaluate(() => localStorage.getItem("profile"));
    if (st2 !== null && st2 !== "null" && (st2.includes("13.7") || st2.includes("0690026D"))) errs.push("case2 restored profile: " + st2);
    await ctx.close();

    // Case 3: single draft deleted in tab 2 -> other draft stays & deleted never returns
    ctx = await br.newContext();
    p1 = await ctx.newPage(); p2 = await ctx.newPage();
    p1.on("pageerror", (e) => errs.push("case3 pageerror: " + e));
    await p1.goto(base + "/#/projet");
    await p1.evaluate(() => {
      localStorage.setItem("voeux", JSON.stringify(["23730", "5674"]));
      localStorage.setItem("projet", JSON.stringify({
        "23730": { coches: [], brouillon: "Premier brouillon" },
        "5674": { coches: [], brouillon: "Second brouillon" },
      }));
    });
    await p1.reload();
    await p1.waitForSelector("#pj-5674");
    await openDraft(p1, "5674");
    await p2.goto(base + "/#/projet");
    await p2.waitForSelector("#pj-23730");
    await openDraft(p2, "23730");
    await p2.click("button[data-pjdel='23730']");
    await p1.waitForTimeout(300);
    if ((await p1.locator("#pj-efface-msg").count()) !== 0) errs.push("case3 wrongly showed erase banner");
    const v5674 = await p1.inputValue("#pj-txt-5674");
    if (v5674 !== "Second brouillon") errs.push("case3 lost 5674 draft: " + v5674);
    await p1.fill("#pj-txt-5674", "Second brouillon modifié");
    const st3 = await p1.evaluate(() => JSON.parse(localStorage.getItem("projet") || "{}"));
    if ("23730" in st3 || !st3["5674"] || st3["5674"].brouillon !== "Second brouillon modifié") errs.push("case3 bad storage: " + JSON.stringify(st3));

    // Case 4: Tout effacer in tab 2 while tab 1 is on #/projet
    await p2.goto(base + "/#/profil");
    await p2.waitForSelector("#pf-erase-all");
    await p2.click("#pf-erase-all");
    await p2.click("#pf-erase-all-yes");
    await p1.waitForSelector("#pj-efface-msg", { timeout: 5000 });
    const msg4 = (await p1.textContent("#pj-efface-msg")) || "";
    if (!msg4.includes(MSG)) errs.push("case4 msg: " + msg4);
    const st4 = await p1.evaluate(() => localStorage.getItem("projet"));
    if (st4 !== null) errs.push("case4 projet still stored: " + st4);
    await ctx.close();

    // Case 5: voeu added in tab 2 while typing in tab 1's draft -> text & cursor intact
    ctx = await br.newContext();
    p1 = await ctx.newPage(); p2 = await ctx.newPage();
    p1.on("pageerror", (e) => errs.push("case5 pageerror: " + e));
    await p1.goto(base + "/#/projet");
    await p1.evaluate(() => {
      localStorage.setItem("voeux", JSON.stringify(["23730"]));
      localStorage.setItem("projet", JSON.stringify({ "23730": { coches: [], brouillon: "Mon texte" } }));
    });
    await p1.reload();
    await p1.waitForSelector("#pj-txt-23730");
    await p1.click("#pj-txt-23730");
    await p1.evaluate(() => { document.getElementById("pj-txt-23730").setSelectionRange(3, 3); });
    await p2.goto(base + "/#/voeux");
    await p2.evaluate(() => localStorage.setItem("voeux", JSON.stringify(["23730", "5674"])));
    await p1.waitForTimeout(300);
    const after = await p1.evaluate(() => { const t = document.getElementById("pj-txt-23730"); return { val: t.value, pos: t.selectionStart }; });
    if (after.val !== "Mon texte" || after.pos !== 3) errs.push("case5 cursor/text lost: " + JSON.stringify(after));
    await ctx.close();
  } finally {
    await br.close();
  }
  console.log(JSON.stringify(errs));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@check("DO3 two real browser tabs (Playwright)")
def check_do3_browser(browser: bool = True, db: Path | None = None) -> dict:
    node_ = shutil.which("node")
    db_path = Path(db) if db else (ROOT / "data" / "suptracker.duckdb")
    if not browser or not node_ or not db_path.is_file():
        return {"check": "DO3 two real browser tabs (Playwright)", "ok": True, "detail": "skipped (no --browser, node or warehouse)", "s": 0.0}
    t0 = time.monotonic()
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
        r = nodefile.run([node_, "-e", BROWSER_DO3, f"http://127.0.0.1:{port}", MSG], capture_output=True, text=True, timeout=180, cwd=str(ROOT))
    finally:
        srv.terminate()
        srv.wait()
    if r.returncode:
        return {"check": "DO3 two real browser tabs (Playwright)", "ok": False, "detail": r.stderr.strip()[-400:], "s": round(time.monotonic() - t0, 2)}
    errs = json.loads(r.stdout.strip().splitlines()[-1])
    return {"check": "DO3 two real browser tabs (Playwright)", "ok": not errs, "detail": "; ".join(errs) or "5/5 cases ok", "s": round(time.monotonic() - t0, 2)}


def check_do4_mutants(js: str) -> dict:
    t0 = time.monotonic()
    mutants = [
        ("omit e.newValue", "autreOnglet(e.key, e.newValue)", "autreOnglet(e.key)"),
        ('ignore "null" string', 'v === null || v === "null"', "v === null"),
        ("ignore key===null", "k === null || ((k ===", "false || ((k ==="),
        ("drop projet erase redraw", 'const eraseProjet = vide && (k === null || k === "projet") && page === "projet";', "const eraseProjet = false;"),
        ("redraw on non-erase projet", '&& !(k === "projet" && vide)', '&& !(k === "projet" && false)'),
        ("drop AUTRE_ONGLET fallback", "AUTRE_ONGLET[k] || []", "AUTRE_ONGLET[k]"),
        ("drop viewProfil monSeq guard", "if (monSeq !== profilSeq) return;", "if (false) return;"),
    ]
    missed = []
    for label, old, new in mutants:
        assert js.count(old) >= 1, f"mutant anchor missing: {label}"
        mut = js.replace(old, new, 1)
        ok = check_do1(mut)["ok"] and check_do2(mut)["ok"]
        if ok:
            missed.append(label)
    return {"check": "DO4 mutation test", "ok": not missed, "detail": f"{len(mutants)-len(missed)}/{len(mutants)} caught; missed {missed}", "s": round(time.monotonic() - t0, 2)}


def run(browser: bool = False, checks=None, db: Path | None = None) -> list[dict]:
    js = APP_JS.read_text(encoding="utf-8")
    out = []
    if not checks or "DO1" in checks:
        out.append(check_do1(js))
    if not checks or "DO2" in checks:
        out.append(check_do2(js))
    if not checks or "DO3" in checks:
        out.append(check_do3_browser(browser=browser or bool(checks and "DO3" in checks), db=db))
    if not checks or "DO4" in checks:
        out.append(check_do4_mutants(js))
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
