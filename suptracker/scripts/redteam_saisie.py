"""Red team of the answers typed in the lists of « Mon profil » (audit 10, 24 December 2026).

Typing « Paris » in the closed list of académies used to store Reims, silently: the page was redrawn at the first letter.

  SA1 a letter (Node): what counts as typing, a space only inside a word, never an arrow, a shortcut or another field
  SA2 the focus (Node, a fake page): the redrawn form gives it back to the same control, « En savoir plus » included, never to another
  SA3 wiring: the answer is kept before the delayed redraw, an average that is not one is never dropped, the wait outlasts the browser's
  SA4 browser: words typed in each list, before and after a profile exists, then Tab, « Enregistrer », an arrow, or another page
  SA5 mutation test: every seeded bug is caught (in the browser too when it is there)

    python scripts/redteam_saisie.py [--browser --real]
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
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402  Node programs through a file
import redteam_robustesse as RB  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
NODE = shutil.which("node")
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path | None = None, real: bool = False, browser: bool = False):
        self.js = APP.read_text()
        self.db, self.real, self.browser = db, real, browser


def node(src: str, inp) -> object:
    r = nodefile.run([NODE, "-e", src], input=json.dumps(inp), capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


def tops(js: str, *names) -> str:
    out = [RB.top(js, n) for n in names]
    if not all(out):
        raise RuntimeError(f"not found in the page: {[n for n, t in zip(names, out) if not t]}")
    return "\n".join(out)


@check("SA1 a letter: a printable key in a list; a space only inside a word; never an arrow, a shortcut, another field")
def sa1(c: Ctx):
    cases = [["SELECT", "p", {}, False, True], ["SELECT", "É", {}, False, True], ["SELECT", "1", {}, True, True], ["SELECT", " ", {}, False, False],
             ["SELECT", " ", {}, True, True], ["SELECT", "ArrowDown", {}, True, False], ["SELECT", "Tab", {}, True, False],
             ["SELECT", "Enter", {}, False, False], ["SELECT", "r", {"ctrlKey": True}, True, False], ["SELECT", "r", {"metaKey": True}, False, False],
             ["SELECT", "r", {"altKey": True}, False, False], ["INPUT", "p", {}, True, False], [None, "p", {}, False, False], ["SELECT", None, {}, False, False]]
    got = node(tops(c.js, "pfLetter") + """
const D = JSON.parse(require("fs").readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(D.map(([t, key, m, on]) => !!pfLetter({ target: t && { tagName: t }, key, ...m }, on))));""", [x[:4] for x in cases])
    bad = [(x, g) for x, g in zip(cases, got) if g != x[4]]
    return not bad, bad or f"{len(cases)} keys"


FAKE = """
const mk = (tag, name, field) => ({ tag, name, field, closest() { return this.field || null; } });
const fieldOf = (...ctl) => { const f = { ctl, querySelector: () => ctl.find((x) => x.name) || null, querySelectorAll: () => ctl }; ctl.forEach((x) => { x.field = f; }); return f; };
const page = (withVoie) => {
  const acad = mk("SELECT", "academie"), help = mk("SUMMARY"), serie = mk("SELECT", "serie"), h2 = mk("SUMMARY"), stat = mk("INPUT", "statut"), voie = mk("SELECT", "voie"), lone = mk("SUMMARY");
  fieldOf(acad, help); fieldOf(serie, h2); fieldOf(voie);
  const all = [acad, help, serie, h2, stat, lone, ...(withVoie ? [voie] : [])];
  return { acad, help, serie, h2, stat, lone, voie, form: { contains: (x) => all.includes(x),
    querySelector: (q) => { const m = /name="([^"]+)"/.exec(q); if (q.includes("statut") && !q.includes(":checked")) return null; return all.find((x) => x.name === m[1]) || null; } } };
};
"""


@check("SA2 the focus comes back to the same control of the redrawn form, « En savoir plus » included; never to another one")
def sa2(c: Ctx):
    got = node(FAKE + tops(c.js, "PF_FOCUSABLE", "pfHold", "pfFind") + """
const a = page(true), b = page(false), who = (x) => Object.keys(b).find((k) => b[k] === x) || null, go = (x) => who(pfFind(b.form, pfHold(a.form, x)));
process.stdout.write(JSON.stringify([go(a.acad), go(a.help), go(a.serie), go(a.h2), go(a.stat), go(a.lone), go(a.voie), go(mk("BODY")), go(null), go(a.form),
  who(pfFind(b.form, { name: "academie" })), who(pfFind(null, { name: "academie" })), pfHold(null, a.acad)]));""", None)
    want = ["acad", "help", "serie", "h2", "stat", None, None, None, None, None, "acad", None, None]
    return got == want, {"got": got, "want": want} if got != want else f"{len(want)} positions"


@check("SA3 wiring: kept before the delayed redraw, a wrong average never dropped, the wait outlasts the browser's second")
def sa3(c: Ctx):
    m = re.search(r"^const PF_TYPING = (\d+);", c.js, re.M)
    i = c.js.find('if (e.target.tagName === "SELECT" && Date.now() - typedAt < PF_TYPING) {')
    bloc = c.js[i:c.js.find("} else if (document.activeElement === e.target) act();", i)] if i > 0 else ""
    bad = []
    if not m or not 1000 <= int(m.group(1)) <= 1500:
        bad.append("the wait must outlast the browser's one second, and stay short")
    keep, wait = bloc.find('store.set("profile", np)'), bloc.find("later = act; arm();")
    if not 0 < keep < wait:
        bad.append("the answer is not kept before the wait")
    if "validMoyenne(m.value) !== null) store.set" not in bloc:
        bad.append("an average that is not one is dropped while a list is typed in")
    if "if (f && form.isConnected) f();" not in c.js:
        bad.append("a form that left the page can be redrawn over the next one")
    return not bad, bad or f"wait {m.group(1)} ms"


BROWSER = r"""
const { chromium } = require('playwright'); const fs = require('fs');
(async () => {
  const [base, list] = process.argv.slice(-2), apps = JSON.parse(fs.readFileSync(list, 'utf8'));
  const b = await chromium.launch(), out = {};
  const one = async (js) => {
    const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } }), errs = [];
    if (js) await ctx.route('**/static/app.js*', (r) => r.fulfill({ contentType: 'text/javascript', body: js }));
    const open = async () => { const p = await ctx.newPage(); p.setDefaultTimeout(30000); p.on('pageerror', (e) => errs.push(e.message)); await p.goto(base + '/#/profil'); await p.waitForSelector('#pf'); return p; };
    const S = (n) => `#pf [name=${n}]`, txt = (p, n) => p.evaluate((q) => document.querySelector(q).selectedOptions[0].textContent.trim(), S(n));
    const type = async (p, n, w) => { await p.focus(S(n)); await p.keyboard.type(w, { delay: 60 }); };
    const prof = (p) => p.evaluate(() => store.get('profile', null)), at = (p) => p.evaluate(() => document.activeElement.name || document.activeElement.tagName);
    const r = {}; let p = await open();
    await type(p, 'spe1', 'Phys'); await p.waitForTimeout(1350); r.spe1 = await txt(p, 'spe1'); r.focus = await at(p);
    await type(p, 'spe2', 'Math'); await p.keyboard.press('Tab'); await p.waitForTimeout(250); r.spe2 = await txt(p, 'spe2'); r.stay = await at(p); r.none = await prof(p);
    await type(p, 'mention', 'Bien'); await type(p, 'academie', 'Lyon'); await p.click('#pf .pf-saved button'); await p.waitForTimeout(400);
    const a = await prof(p); r.saved = a && [a.spe1, a.spe2, a.mention, a.academie];
    await type(p, 'academie', 'Paris'); r.now = (await prof(p)).academie; await p.keyboard.press('Tab'); await p.waitForTimeout(250); r.tab = [(await prof(p)).academie, await at(p), await p.evaluate(() => document.querySelector('.pf-page .info').innerText.includes('Paris'))];
    await type(p, 'academie', 'La R'); await p.waitForTimeout(1350); r.space = (await prof(p)).academie;
    await p.focus(S('academie')); await p.keyboard.press('ArrowUp'); await p.waitForTimeout(60); r.arrow = await p.evaluate(() => store.get('profile').academie !== 'La Réunion' && document.querySelector('.pf-page .info').innerText.includes(acadLabel(store.get('profile').academie)));
    // two lists in the same instant (no timing of the machine): the word begun in the second one is not cut by the first one's redraw
    r.next = await p.evaluate(async () => {
      const go = (n, k, v) => { const e = document.querySelector(`#pf [name=${n}]`); e.focus(); e.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true })); e.value = v; e.dispatchEvent(new Event('change', { bubbles: true })); return e; };
      go('mention', 'T', 'tb'); const e = go('academie', 'N', 'Nantes'), wait = (ms) => new Promise((f) => setTimeout(f, ms));
      await wait(120); const held = e.isConnected; await wait(1300);
      return [held, e.isConnected, store.get('profile').mention, store.get('profile').academie];
    });
    // a press on a button outside the form, held longer than the wait: its click arrives (Codex, PR 311)
    await p.evaluate(() => { window.__clic = 0; const e = document.getElementById('pf-erase'); e.scrollIntoView({ block: 'center' }); e.addEventListener('click', (ev) => { window.__clic++; ev.stopImmediatePropagation(); }, true); });
    await p.waitForTimeout(150); await p.focus(S('academie')); await p.evaluate(() => document.getElementById('pf-erase').scrollIntoView({ block: 'center' }));
    const bx = await p.locator('#pf-erase').boundingBox(); await p.keyboard.type('Nice', { delay: 60 }); await p.mouse.move(bx.x + bx.width / 2, bx.y + bx.height / 2); await p.mouse.down(); await p.waitForTimeout(1350);
    await p.mouse.up(); await p.waitForTimeout(250); r.press = [await p.evaluate(() => window.__clic), (await prof(p)).academie];
    // the situation changed in the instant that follows a typed word: the word stays (Codex, PR 311)
    r.situation = await p.evaluate(() => {
      const e = document.querySelector('#pf [name=academie]'); e.focus(); e.dispatchEvent(new KeyboardEvent('keydown', { key: 'P', bubbles: true })); e.value = 'Paris'; e.dispatchEvent(new Event('change', { bubbles: true }));
      const go = (v) => { const x = document.querySelector(`#pf [name=statut][value=${v}]`); x.focus(); x.checked = true; x.dispatchEvent(new Event('change', { bubbles: true })); const q = store.get('profile'); return [q.academie, q.statut, q.spe1]; };
      return go('reorientation');
    });
    await p.waitForTimeout(120); r.retour = await p.evaluate(() => { const x = document.querySelector('#pf [name=statut][value=terminale]'); x.checked = true; x.dispatchEvent(new Event('change', { bubbles: true })); return new Promise((f) => setTimeout(() => f([store.get('profile').academie, store.get('profile').spe1]), 80)); });
    await type(p, 'academie', 'Lille'); await p.evaluate(() => { location.hash = '#/aide'; }); await p.waitForTimeout(1500); r.left = [(await prof(p)).academie, await p.evaluate(() => !!document.querySelector('#pf'))];
    r.errs = errs; await ctx.close(); return r;
  };
  const names = Object.keys(apps);
  for (let i = 0; i < names.length; i += 3) await Promise.all(names.slice(i, i + 3).map(async (k) => { try { out[k] = await one(apps[k]); } catch (e) { out[k] = { fail: e.message.slice(0, 160) }; } }));
  process.stdout.write(JSON.stringify(out)); await b.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
"""
WANT = {"spe1": "Physique-Chimie", "focus": "spe1", "spe2": "Mathématiques", "stay": "SUMMARY", "none": None, "saved": ["PC", "MATHS", "b", "Lyon"],
        "now": "Paris", "tab": ["Paris", "SUMMARY", True], "space": "La Réunion", "arrow": True, "next": [True, False, "tb", "Nantes"], "press": [1, "Nice"], "situation": ["Paris", "reorientation", "PC"], "retour": ["Paris", "PC"], "left": ["Lille", False], "errs": []}


def browse(c: Ctx, apps: dict) -> dict:
    """{name: what the page did} for each version of app.js (None = the served one), on one local server."""
    import tempfile
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT,
                           env={**os.environ, "SUPTRACKER_DB": str(c.db), "SUPTRACKER_ANALYTICS": "off"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(240):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=2)
                break
            except OSError:
                time.sleep(0.5)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "apps.json"
            f.write_text(json.dumps(apps))
            r = nodefile.run([NODE, "-e", BROWSER, f"http://127.0.0.1:{port}", str(f)], capture_output=True, text=True, timeout=400)
        if r.returncode:
            raise RuntimeError(r.stderr[-400:])
        return json.loads(r.stdout)
    finally:
        srv.terminate()
        srv.wait(timeout=20)


def ecarts(r: dict) -> dict:
    return {k: r.get(k, "absent") for k, v in WANT.items() if r.get(k, "absent") != v} if "fail" not in r else r


@check("SA4 browser: a typed word is the answer kept, in every list, two lists at once, then Tab, « Enregistrer », an arrow or another page; 0 JS errors")
def sa4(c: Ctx):
    if not (c.browser and c.real and NODE):
        return True, "browser check skipped (--browser with the real warehouse)"
    bad = ecarts(browse(c, {"page": None})["page"])
    return not bad, bad or "Phys, Math, Bien, Lyon, Paris, La R, Lille"


MUTANTS = [
    ("an arrow counts as typing", "&& typeof e.key === \"string\" && e.key.length === 1", "&& typeof e.key === \"string\"", "SA1"),
    ("a space opens a word", "(e.key !== \" \" || typing)", "true", "SA1"),
    ("a shortcut counts as typing", "!e.ctrlKey && !e.metaKey && !e.altKey", "true", "SA1"),
    ("the help's focus goes to the list", "c.closest(\".pf-field\").querySelectorAll(PF_FOCUSABLE)[h.i] || c", "c", "SA2"),
    ("a control outside a field takes the first one", "  return c ? { name: c.name, i:", "  return !c ? { name: \"academie\" } : c ? { name: c.name, i:", "SA2"),
    ("the wait is shorter than the browser's", "const PF_TYPING = 1100;", "const PF_TYPING = 300;", "SA3"),
    ("an invalid average is dropped", "else if (!m || !m.value.trim() || validMoyenne(m.value) !== null) store.set", "else store.set", "SA3"),
    ("a form that left the page is drawn", "if (f && form.isConnected) f();", "if (f) f();", "SA3"),
]
WEB = [
    ("redrawn at each letter (the defect)", 'if (e.target.tagName === "SELECT" && Date.now() - typedAt < PF_TYPING) {', "if (false) {"),
    ("Tab gives the focus back to the list", "const held = focusName ? pfHold(document.getElementById(\"pf\"), document.activeElement) || { name: focusName } : null;", "const held = focusName ? { name: focusName } : null;"),
    ("the answer waits for the redraw", "validMoyenne(m.value) !== null) store.set(\"profile\", np);", "validMoyenne(m.value) !== null) void np;"),
    ("leaving the list does not redraw", 'if (later && !pointer) setTimeout(() => { if (!typedAt) flush(); }, 0);', ''),
    ("the situation takes the old profile back", 'has ? store.get("profile", raw) : raw, new FormData', "raw, new FormData"),
    ("a press outside the form loses its click", 'forEach((t) => document.addEventListener(t, press, true));', 'forEach((t) => form.addEventListener(t, press, true));'),
    ("a long press loses its click", "if (pointer) return; const f = later;", "const f = later;"),
    ("the word begun in the next list is cut", 'setTimeout(() => { if (!typedAt) flush(); }, 0);', 'setTimeout(flush, 0);'),
]


@check("SA5 mutation test: every seeded bug is caught")
def sa5(c: Ctx):
    src, missed = c.js, []
    for lab, a, b, target in MUTANTS:
        if src.count(a) != 1:
            missed.append(f"{lab}: anchor found {src.count(a)} times")
            continue
        c.js = src.replace(a, b)
        try:
            if next(f for f in CHECKS if f.check_name.startswith(target))(c)[0]:
                missed.append(lab)
        except Exception:  # noqa: BLE001  a crash is a catch
            pass
        finally:
            c.js = src
    n = len(MUTANTS)
    missed += [f"{lab}: anchor found {src.count(a)} times" for lab, a, _ in WEB if src.count(a) != 1]
    if c.browser and c.real and NODE:
        n += len(WEB)
        got = browse(c, {lab: src.replace(a, b) for lab, a, b in WEB})
        missed += [lab for lab, _, _ in WEB if "fail" not in got[lab] and not ecarts(got[lab])]
    return not missed, f"{n - len(missed)}/{n} caught; missed {missed}"


def run(db: Path | None = None, real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(db, real, browser), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(Path(a.db), a.real, a.browser)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"]))
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
