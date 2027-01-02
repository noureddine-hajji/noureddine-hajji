"""PR 19.4: an old tab never writes back a profile or draft erased in another tab.

Checks (DO1-DO4):
  DO1  source invariants: storage listener passes e.newValue, null/"null"/key===null detection,
       exact user-facing message, sequence guards in viewProfil and viewProjet, existing
       AUTRE_ONGLET.pistes and transferRefresh() kept.
  DO2  Node execution of real `autreOnglet`: all erase/non-erase matrix cases (null, "null",
       key===null, single draft removed, profile erase while on projet, non-erase profile edit).
  DO3  (--browser / --real) two REAL Playwright tabs sharing localStorage:
         1) profile (moyenne 13.7 + lycée), « Tout effacer » in tab 2 -> tab 1 empties & warns;
            changing boursier in tab 1 leaves no moyenne/lycée in storage;
         2) same with « Effacer mon profil » in tab 2 (`newValue === "null"`);
         3) two drafts (23730 & 5674), delete only 23730 in tab 2 -> 5674 stays in tab 1 and
            typing in 5674 never restores 23730;
         4) two drafts, « Tout effacer » in tab 2 -> tab 1 empties & warns, nothing restored;
         5) vœu added in tab 2 while typing in tab 1's draft -> text & cursor intact.
  DO4  mutation test: 6 seeded bugs must each be caught by DO1/DO2.

Usage:
  python scripts/redteam_deux_onglets.py
  python scripts/redteam_deux_onglets.py --real
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]

MSG = "Vos données ont été effacées dans un autre onglet. Ce formulaire a donc été vidé."
APP_JS = ROOT / "suptracker" / "static" / "app.js"
F03 = ROOT / "front" / "03-listes.js"
F06 = ROOT / "front" / "06-accueil.js"
F17 = ROOT / "front" / "17-profil-parcours.js"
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
    if js.count("if (monSeq !== profilSeq) return;") < 8:
        errs.append("viewProfil missing one or more monSeq !== profilSeq guards")
    if "if (monSeq !== projetSeq || $view.dataset.rendered !== mk) return;" not in js:
        errs.append("viewProjet missing monSeq !== projetSeq guard")
    if "id=\"pf-efface-msg\"" not in js or "id=\"pj-efface-msg\"" not in js:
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
runCase("profile_null_on_projet", "projet", "profile", null);
runCase("projet_one_left_on_projet", "projet", "projet", JSON.stringify({{ "5674": {{ coches: [], brouillon: "ok" }} }}));
runCase("profile_edit_on_profil", "profil", "profile", JSON.stringify({{ serie: "bg" }}));
runCase("voeux_null_on_profil", "profil", "voeux", null);
runCase("voeux_null_on_voeux", "voeux", "voeux", null);
console.log(JSON.stringify(cases));
"""
    proc = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=15)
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
    return {"check": "DO2 autreOnglet matrix (Node)", "ok": not errs, "detail": "; ".join(errs) or f"{len(expect)}/11 cases ok", "s": round(time.monotonic() - t0, 2)}


@check("DO3 two real browser tabs (Playwright)")
def check_do3_browser(browser: bool = True) -> dict:
    if not browser:
        return {"check": "DO3 two real browser tabs (Playwright)", "ok": True, "detail": "skipped (no --browser)", "s": 0.0}
    t0 = time.monotonic()
    import socket
    import uvicorn
    from playwright.sync_api import sync_playwright
    from suptracker import api as API

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    cfg = uvicorn.Config(API.app, host="127.0.0.1", port=port, log_level="error")
    srv = uvicorn.Server(cfg)
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    base = f"http://127.0.0.1:{port}"
    errs = []
    prof = {
        "statut": "terminale", "serie": "bg", "spe1": "MATHS", "spe2": "SES",
        "mention": "ab", "moyenne": 13.7, "boursier": False, "academie": "Lyon",
        "lycee": {"uai": "0690026D", "nom": "Lycée du Parc", "commune": "Lyon"},
    }
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            def toggle_boursier(page):
                page.evaluate("""() => {
                    const cb = document.querySelector('input[name="boursier"]');
                    const det = cb && cb.closest('details');
                    if (det && !det.open) det.open = true;
                }""")
                page.click('input[name="boursier"]')

            # Case 1: Tout effacer in tab 2 while tab 1 is on #/profil
            ctx = br.new_context()
            p1 = ctx.new_page()
            p2 = ctx.new_page()
            p1.goto(f"{base}/#/profil")
            p1.wait_for_selector("#pf")
            p1.evaluate("(prof) => { localStorage.setItem('profile', JSON.stringify(prof)); localStorage.setItem('voeux', JSON.stringify(['23730','5674'])); }", prof)
            p1.reload()
            p1.wait_for_selector("#pf-erase")
            p2.goto(f"{base}/#/profil")
            p2.wait_for_selector("#pf-erase-all")
            p2.click("#pf-erase-all")
            p2.click("#pf-erase-all-yes")
            p1.wait_for_selector("#pf-efface-msg", timeout=5000)
            msg1 = p1.text_content("#pf-efface-msg") or ""
            if MSG not in msg1:
                errs.append(f"case1 msg: {msg1}")
            toggle_boursier(p1)
            p1.wait_for_timeout(300)
            st1 = p1.evaluate("() => localStorage.getItem('profile')")
            if st1 is not None and ("13.7" in st1 or "0690026D" in st1):
                errs.append(f"case1 restored profile: {st1}")
            ctx.close()

            # Case 2: Effacer mon profil in tab 2 (writes "null") while tab 1 is on #/profil
            ctx = br.new_context()
            p1 = ctx.new_page()
            p2 = ctx.new_page()
            p1.goto(f"{base}/#/profil")
            p1.wait_for_selector("#pf")
            p1.evaluate("(prof) => { localStorage.setItem('profile', JSON.stringify(prof)); }", prof)
            p1.reload()
            p1.wait_for_selector("#pf-erase")
            p2.goto(f"{base}/#/profil")
            p2.wait_for_selector("#pf-erase")
            p2.click("#pf-erase")
            p2.click("#pf-erase-yes")
            p1.wait_for_selector("#pf-efface-msg", timeout=5000)
            toggle_boursier(p1)
            p1.wait_for_timeout(300)
            st2 = p1.evaluate("() => localStorage.getItem('profile')")
            if st2 is not None and st2 != "null" and ("13.7" in st2 or "0690026D" in st2):
                errs.append(f"case2 restored profile: {st2}")
            ctx.close()

            # Case 3: single draft deleted in tab 2 -> other draft stays & deleted never returns
            def open_draft(page, cod):
                page.evaluate("(c) => { const d = document.getElementById('pj-' + c); if (d && !d.open) d.open = true; }", cod)

            ctx = br.new_context()
            p1 = ctx.new_page()
            p2 = ctx.new_page()
            p1.goto(f"{base}/#/projet")
            p1.evaluate("""() => {
                localStorage.setItem('voeux', JSON.stringify(['23730','5674']));
                localStorage.setItem('projet', JSON.stringify({
                    '23730': { coches: [], brouillon: 'Premier brouillon' },
                    '5674': { coches: [], brouillon: 'Second brouillon' },
                }));
            }""")
            p1.reload()
            p1.wait_for_selector("#pj-5674")
            open_draft(p1, "5674")
            p2.goto(f"{base}/#/projet")
            p2.wait_for_selector("#pj-23730")
            open_draft(p2, "23730")
            p2.click("button[data-pjdel='23730']")
            p1.wait_for_timeout(300)
            if p1.locator("#pj-efface-msg").count() != 0:
                errs.append("case3 wrongly showed erase banner on single draft delete")
            v5674 = p1.input_value("#pj-txt-5674")
            if v5674 != "Second brouillon":
                errs.append(f"case3 lost 5674 draft: {v5674!r}")
            p1.fill("#pj-txt-5674", "Second brouillon modifié")
            st3 = p1.evaluate("() => JSON.parse(localStorage.getItem('projet') || '{}')")
            if "23730" in st3 or st3.get("5674", {}).get("brouillon") != "Second brouillon modifié":
                errs.append(f"case3 bad storage after edit: {st3}")

            # Case 4: Tout effacer in tab 2 while tab 1 is on #/projet
            p2.goto(f"{base}/#/profil")
            p2.wait_for_selector("#pf-erase-all")
            p2.click("#pf-erase-all")
            p2.click("#pf-erase-all-yes")
            p1.wait_for_selector("#pj-efface-msg", timeout=5000)
            msg4 = p1.text_content("#pj-efface-msg") or ""
            if MSG not in msg4:
                errs.append(f"case4 msg: {msg4}")
            st4 = p1.evaluate("() => localStorage.getItem('projet')")
            if st4 is not None:
                errs.append(f"case4 projet still stored: {st4}")
            ctx.close()

            # Case 5: voeu added in tab 2 while typing in tab 1's draft -> text & cursor intact
            ctx = br.new_context()
            p1 = ctx.new_page()
            p2 = ctx.new_page()
            p1.goto(f"{base}/#/projet")
            p1.evaluate("""() => {
                localStorage.setItem('voeux', JSON.stringify(['23730']));
                localStorage.setItem('projet', JSON.stringify({
                    '23730': { coches: [], brouillon: 'Mon texte' },
                }));
            }""")
            p1.reload()
            p1.wait_for_selector("#pj-txt-23730")
            p1.click("#pj-txt-23730")
            p1.evaluate("() => { const t = document.getElementById('pj-txt-23730'); t.setSelectionRange(3, 3); }")
            p2.goto(f"{base}/#/voeux")
            p2.evaluate("() => localStorage.setItem('voeux', JSON.stringify(['23730','5674']))")
            p1.wait_for_timeout(300)
            after = p1.evaluate("() => { const t = document.getElementById('pj-txt-23730'); return { val: t.value, pos: t.selectionStart }; }")
            if after["val"] != "Mon texte" or after["pos"] != 3:
                errs.append(f"case5 cursor/text lost: {after}")
            ctx.close()
            br.close()
    finally:
        srv.should_exit = True
        th.join(timeout=5)
    return {"check": "DO3 two real browser tabs (Playwright)", "ok": not errs, "detail": "; ".join(errs) or "5/5 cases ok", "s": round(time.monotonic() - t0, 2)}


def check_do4_mutants(js: str) -> dict:
    t0 = time.monotonic()
    mutants = [
        ("omit e.newValue", "autreOnglet(e.key, e.newValue)", "autreOnglet(e.key)"),
        ('ignore "null" string', 'v === null || v === "null"', "v === null"),
        ("ignore key===null", "k === null || ((k ===", "false || ((k ==="),
        ("drop projet erase redraw", "const eraseProjet = vide && (k === null || k === \"projet\") && page === \"projet\";", "const eraseProjet = false;"),
        ("redraw on non-erase projet", '&& !(k === "projet" && vide)', '&& !(k === "projet" && false)'),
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


def run(browser: bool = False, checks=None) -> list[dict]:
    js = APP_JS.read_text(encoding="utf-8")
    out = []
    if not checks or "DO1" in checks:
        out.append(check_do1(js))
    if not checks or "DO2" in checks:
        out.append(check_do2(js))
    if not checks or "DO3" in checks:
        out.append(check_do3_browser(browser=browser or bool(checks and "DO3" in checks)))
    if not checks or "DO4" in checks:
        out.append(check_do4_mutants(js))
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
