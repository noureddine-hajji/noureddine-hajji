"""Red team of audit 11, PR 5 (owner, 2026-12-25): the comparator on a phone, with the student's own zone and figure; the map's pins.

    python scripts/redteam_comparer_moi.py [--real] [--browser]

  CX1 wiring: the profile's two rows come first and are read by Mes vœux's own functions (never a second reading); no profile = one
      line, « Je ne suis plus en terminale » = no zone asked; a late answer writes nothing on another page; a failure is said
  CX2 the counts wait behind one button (never removed), the rates and the costs do not
  CX3 the cells (Node): a new formation has no zone, a formation off the map says so, a stored name is escaped
  CX4 browser: at 360 and 390 px two whole formations stand beside the labels, no page scroll; the two rows equal Mes vœux's zone and
      figure; the button opens the rest; Enter and Space open a pin and a group of pins; 0 JS error
  CX5 mutants, in memory (in the browser too when it is there)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
import redteam_carte_clavier as CK  # noqa: E402  (the browser harness)
from redteam_zone_unique import node, top  # noqa: E402

APP, CSS, NODE = CK.APP, ROOT / "suptracker" / "static" / "style.css", CK.NODE
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db=None, real=False, browser=False, js=None, css=None):
        self.js, self.css = js or APP.read_text(encoding="utf-8"), css or CSS.read_text(encoding="utf-8")
        self.db, self.real, self.browser = db, real, browser


@check("CX1 wiring: first rows, Mes vœux's reading, no invented profile, stale answers dropped, a failure said")
def cx1(c: Ctx):
    vc, mo, ce, bad = top(c.js, "viewCompare"), top(c.js, "cmpMoi"), top(c.js, "cmpMoiCells"), []
    if not 0 < vc.find('id="cmp-moi"') < vc.find("<tbody>${lignes(false)}</tbody>") < vc.find('id="cmp-plus"'):
        bad.append("the order of the rows")
    if "const p = bacProfile()" not in mo or "if (!p || !box) return;" not in mo or "const moi = bacProfile()" not in vc:
        bad.append("a profile outside terminale, or none, is read")
    if "voeuxLocal(await api(`/api/voeux?${vxQuery(ids, prof)}`), prof)" not in mo or "dblFigure(v) : vxVoieFigure(v, prof)" not in ce \
            or "zoneBadgeOf(v)" not in ce:
        bad.append("another reading than Mes vœux's")
    pre = """let boite; const rend = {}, tableau = (ids) => { const tds = [0, 1].map(() => ids.map(() => ({ innerHTML: "lecture" })));
        if (boite) boite.isConnected = false; return (boite = { isConnected: true, tds, querySelectorAll: () => tds.map((r) => ({ querySelectorAll: () => r })) }); };
      const document = { getElementById: () => boite }, bacProfile = () => ({}), vxProfile = () => ({}), vxQuery = (ids) => ids.join(), voeuxLocal = (d) => d;
      const cmpMoiCells = (v) => ["Z" + v.cod_aff_form, "T" + v.cod_aff_form], api = (u) => new Promise((ok) => { rend[u] = () => ok({ voeux: u.split("?")[1].split(",").map((c) => ({ cod_aff_form: c })) }); });\n"""
    prog = pre + top(c.js, "cmpMoi") + """\n(async () => { const ab = tableau(["A", "B"]), p1 = cmpMoi(["A", "B"], 0), b = tableau(["B"]), p2 = cmpMoi(["B"], 0);
      rend["/api/voeux?B"](); await p2; rend["/api/voeux?A,B"](); await p1; const seul = tableau(["C", "D"]), p3 = cmpMoi(["C", "D"], 0); rend["/api/voeux?C,D"](); await p3;
      process.stdout.write(JSON.stringify([b, seul].map((t) => t.tds.map((r) => r.map((x) => x.innerHTML))))); })();"""
    vu = json.loads(nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60).stdout or "null")
    if vu != [[["ZB"], ["TB"]], [["ZC", "ZD"], ["TC", "TD"]]]:
        bad.append(("a late answer fills another table (a formation removed while it loads)", vu))
    if "non chargé" not in mo:
        bad.append("a failure is silent")
    if 'href="#/profil">Indiquez votre profil</a>' not in vc or 'isReo(store.get("profile", null)) ? ""' not in vc:
        bad.append("no profile: not said, or said to an adult")
    return not bad, bad or "ok"


@check("CX2 the counts wait behind one button; the rates, the costs and the State's label stay in sight")
def cx2(c: Ctx):
    vc = top(c.js, "viewCompare")
    rx = re.compile(re.search(r"const CMP_PLUS = /(.*?)/;", c.js).group(1))
    labs = re.findall(r'^\s*(?:\.\.\.\(cmpSv \? \[)?\[["`]([^"`]+)', vc[vc.index("const rowsDef = ["):vc.index("// owner, 2026-12-13: the table may put")], re.M)
    labs += re.findall(r'\], \["([^"]+)"', vc)
    plus = {x for x in labs if rx.search(x)}
    vus = set(labs) - plus
    bad = [w for w in ("Taux d'accès officiel", "Frais de scolarité par an", "Reconnaissance par l'État", "Admis avec mention très bien") if not any(x.startswith(w) for x in vus)]
    bad += [w for w in ("Session", "Classés (phase principale)", "Campagnes suivies", "% femmes") if w not in plus]
    if 'filter(([l]) => (CMP_PLUS.test(l) && !(mixte && l === "Session")) === plus)' not in vc or 'aria-expanded="false" aria-controls="cmp-plus"' not in vc:
        bad.append("the button")
    return not bad and len(labs) >= 20, bad or f"{len(vus)} rows in sight, {len(plus)} behind the button"


@check("CX3 the cells: no zone for a new formation, an unknown one has none, a real one its badge and figure")
def cx3(c: Ctx):
    pre = """const vxConnue = (v) => !!v && (v.status === "ok" || v.status === "nouvelle"), zoneBadgeOf = (v) => `[Z ${v.zone}]`,
      zoneShareLine = () => "", zoneAxisNote = (v, r) => (v.src ? `[A ${v.src} ${r || ""}]` : ""), dblFigure = (v) => `[D ${v.t}]`, vxVoieFigure = (v) => `[V ${v.t}]`;\n"""
    o = node(c.js, ["esc", "ARRIVEE_BADGE", "arriveeBadge", "cmpMoiCells"], """[[{status: "ok", zone: "cible", t: 5}, {serie: "bg"}], [{status: "ok", zone: "cible", t: 5}, {serie: "bt"}],
      [{status: "nouvelle", zone: null, t: 7}, {serie: "bg"}], [{status: "absente"}, {serie: "bg"}], [undefined, {serie: "bg"}], [{status: "ok", zone: "cible", t: 5, src: "tous", rapport: "R"}, {serie: "bg"}], [{status: "ok", zone: "cible", t: 5, src: "tous", rapport: "R"}, {serie: "bt"}]].map(([v, p]) => cmpMoiCells(v, p))""", prelude=pre)
    bad = []
    if o[0] != ["[Z cible]", "[D 5]"] or o[1] != ["[Z cible]", "[V 5]"]:
        bad.append(("a published formation", o[:2]))
    if "[Z" in o[2][0] or "pas de zone" not in o[2][0] or o[2][1] != "[D 7]":
        bad.append(("a new formation", o[2]))
    if any("[Z" in x[0] or "pas de zone" not in x[0] or x[1] != "—" for x in o[3:5]):
        bad.append(("an unknown one", o[3:5]))
    if o[5][0] != "[Z cible][A tous R]" or o[6][0] != "[Z cible][A tous ]":      # independent review: a zone read on another figure than the one under it says so
        bad.append(("the figure the zone was read on", o[5:]))
    return not bad, bad or "7 cases"


BROWSER = r"""
const { chromium } = require('playwright'); const fs = require('fs');
(async () => {
  const base = process.argv[1], apps = JSON.parse(fs.readFileSync(process.argv[2])), b = await chromium.launch(), out = {};
  const one = async (v) => {
    const r = {}, errs = [];
    const page = async (w) => { const ctx = await b.newContext({ viewport: { width: w, height: 800 } }); await ctx.route(/openstreetmap/, (x) => x.abort());
      if (v && v.js) await ctx.route(/static\/app\.js/, (x) => x.fulfill({ contentType: 'text/javascript', body: v.js }));
      if (v && v.css) await ctx.route(/static\/style\.css/, (x) => x.fulfill({ contentType: 'text/css', body: v.css }));
      await ctx.addInitScript(() => { localStorage.setItem('profile', JSON.stringify({ serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'ab', statut: 'terminale', academie: 'Lyon' }));
        localStorage.setItem('basket', '["5375","8490","31899"]'); localStorage.setItem('voeux', '["5375","8490","31899"]'); });
      const p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message)); return p; };
    for (const w of [360, 390]) {
      const p = await page(w); await p.goto(base + '/#/compare'); await p.waitForFunction(() => { const t = document.querySelector('#cmp-moi'); return t && !/lecture…/.test(t.textContent); }, null, { timeout: 60000 }).catch(() => {});
      r['deux' + w] = await p.evaluate(() => { const box = document.querySelector('.scroll:has(> table.cmp)').getBoundingClientRect(), h = [...document.querySelectorAll('table.cmp tr:first-child th')].slice(0, 3).map((e) => e.getBoundingClientRect());
        return [h[2].right <= box.right + 3, h[1].width >= 95 && h[2].width >= 95, document.documentElement.scrollWidth <= innerWidth,
          [...document.querySelectorAll('table.cmp td .badge, table.cmp td .zone-pill, table.cmp td .zfiab')].filter((e) => e.offsetWidth).every((e) => e.getBoundingClientRect().right <= e.closest('td').getBoundingClientRect().right + 1)]; });
      if (w === 390) {
        const nu = (s) => s.replace(/\s+/g, ' ').trim();
        const moi = await p.evaluate(() => [...document.querySelectorAll('#cmp-moi tr')].map((t) => [...t.querySelectorAll('td')].map((e) => e.innerText)));
        const avant = await p.locator('#cmp-plus tr:visible').count(); await p.click('#cmp-tout'); r.bouton = [avant, await p.locator('#cmp-plus tr:visible').count() >= 10, await p.getAttribute('#cmp-tout', 'aria-expanded')];
        await p.goto(base + '/#/voeux'); await p.waitForSelector('[data-vxdel]', { timeout: 60000 }); await p.waitForTimeout(500);
        const vx = await p.evaluate(() => [...document.querySelectorAll('table.vx-table [data-vxdel]')].map((x) => { const tr = x.closest('tr'); return [x.dataset.vxdel, tr.querySelector('[data-label="Zone"] .zone-pill, [data-label="Zone"] .badge').innerText, tr.querySelector('[data-label="Pour votre profil"]').innerText]; }));
        const pct = (s) => (nu(s).match(/[\d,]+ %/) || [''])[0];
        r.pareil = vx.length === 3 && vx.every(([c, z, f]) => { const i = ['5375', '8490', '31899'].indexOf(c); return nu(moi[0][i]).startsWith(nu(z)) && pct(f) && pct(moi[1][i]) === pct(f); });
      }
      await p.context().close();
    }
    const p = await page(1280); await p.goto(base + '/#/carte'); await p.waitForSelector('.carte-pin', { timeout: 60000 }); await p.waitForTimeout(3000);
    r.pins = [];
    for (const k of ['Enter', 'Space']) { const n = await p.evaluate(() => carteUI.map.getZoom()); const g = p.locator('.carte-pin[title$=" formations"]').first(); await g.focus(); await p.keyboard.press(k); await p.waitForTimeout(1500); r.pins.push(await p.evaluate((n) => carteUI.map.getZoom() > n, n)); }
    await p.context().close(); r.errs = errs; return r;
  };
  for (const k of Object.keys(apps)) { try { out[k] = await one(apps[k]); } catch (e) { out[k] = { fail: e.message.slice(0, 300) }; } }
  process.stdout.write(JSON.stringify(out)); await b.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
"""
WANT = {"deux360": [True] * 4, "deux390": [True] * 4, "bouton": [0, True, "true"], "pareil": True, "pins": [True, True], "errs": []}


def browse(c: Ctx, apps: dict) -> dict:
    garde, CK.BROWSER = CK.BROWSER, BROWSER
    try:
        return CK.browse(c, apps)
    finally:
        CK.BROWSER = garde


def ecarts(r: dict) -> dict:
    return r if "fail" in r else {k: r.get(k, "absent") for k, v in WANT.items() if r.get(k, "absent") != v}


@check("CX4 browser: two formations side by side at 360 and 390 px, the zone and figure of Mes vœux, the button, the pins by keyboard, 0 JS error")
def cx4(c: Ctx):
    if not (c.browser and c.real and NODE):
        return True, "browser check skipped (--browser with the real warehouse)"
    bad = ecarts(browse(c, {"page": None})["page"])
    return not bad, bad or "2 phones, Mes vœux, the map"


MUTANTS = [
    ("CX1", "an adult gets a zone", "js", "const p = bacProfile(), box", 'const p = store.get("profile", null), box'),
    ("CX1", "a late answer fills the table drawn since", "js", "  if (!box.isConnected) return;\n  box.query", "  document.getElementById(\"cmp-moi\").query"),
    ("CX1", "a failure silent", "js", '<span class="small">non chargé, rechargez la page</span>', ""),
    ("CX2", "the official rate folded", "js", "const CMP_PLUS = /^(Session", "const CMP_PLUS = /^(Taux|Session"),
    ("CX2", "two campaigns, the year folded", "js", ' && !(mixte && l === "Session")', ""),
    ("CX3", "the zone's own figure unsaid", "js", '${zoneAxisNote(v, prof.serie === "bg" ? v.rapport : null)}`,\n    prof.serie', "`,\n    prof.serie"),
    ("CX2", "the counts back", "js", "|Classés|", "|"),
    ("CX3", "a zone on a new formation", "js", """v.status === "nouvelle" ? `${arriveeBadge(v)}<div class="small muted">pas de zone</div>` : `${zoneBadgeOf(v)}""", "false ? '' : `${zoneBadgeOf(v)}"),
]
WEB = [
    ("the badges hold one line again", "css", "table.cmp .badge, table.cmp .zone-pill, table.cmp .zfiab, table.cmp .estim { white-space: normal; }", ""),
    ("wide columns again", "css", "min-width: max(104px, calc((100vw - 160px) / 2)); max-width: max(104px, calc((100vw - 160px) / 2));", ""),
    ("a pin deaf to the keyboard", "js", '  if (k !== "Enter" && k !== " ") return;', "  return;"),
    ("columns swapped", "js", "cells[i][r]", "cells[cells.length - 1 - i][r]"),
]


@check("CX5 mutants: every seeded bug is caught by the check it targets")
def cx5(c: Ctx):
    missed, n, src = [], len(MUTANTS), {"js": c.js, "css": c.css}
    for cible, lab, k, a, b in MUTANTS:
        if src[k].count(a) != 1:
            missed.append(f"{lab}: anchor found {src[k].count(a)} times")
            continue
        fn = next(f for f in CHECKS if f.check_name.startswith(cible))
        try:
            if fn(Ctx(**{**src, k: src[k].replace(a, b)}))[0]:
                missed.append(lab)
        except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught)
            pass
    if c.browser and c.real and NODE:
        n += len(WEB)
        missed += [f"{lab}: anchor found {src[k].count(a)} times" for lab, k, a, _ in WEB if src[k].count(a) != 1]
        res = browse(c, {lab: {k: src[k].replace(a, b)} for lab, k, a, b in WEB})
        missed += [f"{lab} {r.get('fail', '')}" for lab, r in res.items() if "fail" in r or not ecarts(r)]
    return not missed, missed or f"{n} seeded bugs caught"


def run(db=None, real=False, browser=False, checks=None) -> list[dict]:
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
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"])[:1200])
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
