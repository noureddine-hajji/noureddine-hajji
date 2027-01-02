#!/usr/bin/env python3
"""Red team: a formation absent from the newest Parcoursup map says so on every shared or reorientation list (PR 17.7, owner 1 January 2027).

    python scripts/redteam_liste_carte2027.py [--browser] [--shots folder] [--db data/suptracker.duckdb]

LL1 server: the route without a profile marks exactly the codes the map file does not hold (read by `carte_ref`, never by the site's code)
LL2 (--browser) a shared list without a profile, with one, in reorientation, « Mes vœux » and « Ma liste en une page » in reorientation (on
    paper too), at 320 and 390 px, light and dark: one sentence per absent formation, under its name, the PASS and L.AS their own, none for a
    formation of the map, no zone beside an absent one, no script error, no horizontal scroll
LL3 (--browser) every seeded bug is caught by LL2
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import duckdb  # noqa: E402

import carte_ref as REF  # noqa: E402
import nodefile  # noqa: E402,F401
from redteam_clavier_tel import m_, server  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"
APP = ROOT / "suptracker" / "static" / "app.js"
CODES = ["24013", "23034", "9320", "26631", "26660", "8318"]      # three gone, a PASS, a L.AS, one on the map
SANTE = {"26631", "26660"}
LONGUE, COURTE = "à vérifier. Elle a pu fermer, changer de nom ou être réorganisée.", "Absente de la carte des formations Parcoursup 2027."
REO = {"statut": "reorientation", "serie": "bg"}
COLONNES = {"Zone pour ce profil": "zone", "Propositions reçues hors terminale": "reo"}      # shown if and only if the case has the profile
CAS = [dict(nom="shared, no profile", hash="#/liste/" + ",".join(CODES), w=390, sombre=False),
       dict(nom="shared, a profile", hash="#/liste/" + ",".join(CODES) + "/s=bg&m=ab&a=MATHS&b=SES", w=320, sombre=True, zone=True),
       dict(nom="shared, reorientation", hash="#/liste/" + ",".join(CODES) + "/t=r", w=390, sombre=True, reo=True),
       dict(nom="Mes vœux, reorientation", hash="#/voeux", profil=REO, reo=True, w=320, sombre=False),
       dict(nom="one page, reorientation, on paper", hash="#/une-page", profil=REO, reo=True, w=390, sombre=False, papier=True)]
BROWSER = r"""
const { chromium } = require('playwright'), fs = require('fs');
(async () => {
  const [base, js, cas, codes, shots] = process.argv.slice(2), b = await chromium.launch(), out = [];
  await Promise.all(JSON.parse(cas).map(async (m, i) => {
    const ctx = await b.newContext({ viewport: { width: m.w, height: 800 }, colorScheme: m.sombre ? 'dark' : 'light', isMobile: true, hasTouch: true });
    await ctx.addInitScript(([c, p]) => { localStorage.setItem('voeux', c); if (p) localStorage.setItem('profile', JSON.stringify(p)); }, [JSON.stringify(JSON.parse(codes)), m.profil || null]);
    const page = await ctx.newPage(), errs = [];
    page.on('pageerror', (e) => errs.push(String(e)));
    await page.route('**/static/app.js*', (q) => q.fulfill({ contentType: 'text/javascript', body: fs.readFileSync(js, 'utf8') }));
    await page.goto(base + '/' + m.hash);
    await page.waitForSelector('main td a[href^="#/f/"]', { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(800);
    if (m.papier) await page.emulateMedia({ media: 'print' });
    const r = await page.evaluate(() => {
      const t = (e) => e.innerText.replace(/[\u00a0\u202f]/g, ' ');
      return { hash: location.hash, large: document.documentElement.scrollWidth - innerWidth,
        rows: [...document.querySelectorAll('main tr')].filter((x) => x.querySelector('td a[href^="#/f/"]') && x.querySelector('td[data-label^="Taux d"]')).map((x) => {
          const a = x.querySelector('td a[href^="#/f/"]'), z = x.querySelector('td[data-label^="Zone"]');
          return { code: a.getAttribute('href').split('/')[2], nom: t(a.closest('td')), ligne: t(x), zone: z && t(z), cols: [...x.querySelectorAll('td')].map((e) => e.dataset.label || ''), vu: [...x.querySelectorAll('.vx-hc')].every((e) => e.getClientRects().length) }; }) };
    });
    if (shots) await page.screenshot({ path: shots + '/' + i + '.png', fullPage: true });
    out[i] = { ...r, errs }; await ctx.close();
  }));
  console.log(JSON.stringify(out)); await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def lire(base: str, js: str, cas: list, shots: str = "") -> list[dict]:
    with tempfile.TemporaryDirectory() as d:
        p, a = Path(d) / "p.js", Path(d) / "app.js"
        p.write_text(BROWSER, encoding="utf-8")
        a.write_text(js, encoding="utf-8")
        r = subprocess.run([shutil.which("node"), str(p), base, str(a), json.dumps(cas), json.dumps(CODES), shots], capture_output=True, text=True,
                           timeout=240, cwd=str(ROOT))
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def fautes(cas: list, pages: list, absents: set) -> list:
    bad = []
    for m, r in zip(cas, pages):
        vus = [x["code"] for x in r["rows"]]
        if sorted(vus) != sorted(CODES):
            bad.append((m["nom"], "rows", vus))
        if r["errs"] or (r["large"] > 0 and not m.get("papier")):
            bad.append((m["nom"], "script error or horizontal scroll", r["errs"], r["large"]))
        for x in r["rows"]:
            for col, cle in COLONNES.items():                  # the profile of the case was read, else the page is another one (Codex, PR #458)
                if (col in x["cols"]) != bool(m.get(cle)):
                    bad.append((m["nom"], x["code"], "column", col, x["cols"]))
            n, attendu = x["ligne"].count("bsente de la carte"), int(x["code"] in absents)
            if x["nom"].count("bsente de la carte") != attendu or n != attendu or not x["vu"]:
                bad.append((m["nom"], x["code"], "sentences", n, "expected", attendu))
            elif attendu and ((COURTE in x["nom"]) != (x["code"] in SANTE) or (LONGUE in x["nom"]) == (x["code"] in SANTE)):
                bad.append((m["nom"], x["code"], "not its sentence", x["nom"][-200:]))
            if m.get("zone") and ((x["zone"] or "").strip() == "—") != bool(attendu):
                bad.append((m["nom"], x["code"], "zone", x["zone"]))
    return bad


def mutants(js: str):
    ligne = "${name}${listeAbsenceHtml(v)}</td>${third}"
    yield "only with a profile", m_(js, ligne, '${name}${zoned ? listeAbsenceHtml(v) : ""}</td>${third}')
    yield "the reorientation profile of a link unread", m_(js, 'if (p.statut === "r") return', 'if (p.statut === "reorientation") return')
    yield "twice", m_(js, ligne, "${name}${listeAbsenceHtml(v)}${listeAbsenceHtml(v)}</td>${third}")
    yield "the wrong sentence for a PASS", m_(js, "(v.lps ? PARTIE_TXT : RETIREE_TXT)(v.hors_carte)", "RETIREE_TXT(v.hors_carte)")
    yield "on every formation", m_(js, '  if (!v.hors_carte) return "";\n  const msg', "  const msg")
    yield "a zone beside it", m_(js, 'v.status === "ok" && !v.hors_carte && v.zone && ZONES[v.zone] ?', 'v.status === "ok" ?')
    yield "forgotten on paper", m_(js, '${name}${reo ? listeAbsenceHtml(v) : ""}</td>', "${name}</td>")
    yield "forgotten in Mes vœux, reorientation", m_(js, '</div>` : ""}${listeAbsenceHtml(v)}`;', '</div>` : ""}`;')


CHECKS = []


def check(name: str):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, browser: bool, shots: str):
        self.db, self.browser, self.shots = db, browser, shots
        self.js = APP.read_text(encoding="utf-8")
        with duckdb.connect(str(db), read_only=True) as con:
            self.absents = set(CODES) - set(REF.codes(con))
        self.base = ""


@check("LL1 the route without a profile marks exactly the formations absent from the map")
def ll1(c: Ctx):
    os.environ["SUPTRACKER_DB"] = str(c.db)
    from suptracker import api  # noqa: F401 - first: the routes are declared in the order of its parts
    from suptracker import api_zones
    from suptracker.api_socle import _con
    _con.cache_clear()
    try:
        servis = {v["cod_aff_form"] for v in api_zones.reorientation_voeux(",".join(CODES))["voeux"] if v.get("hors_carte")}
    finally:
        _con.cache_clear()
    return servis == c.absents and len(c.absents) == 5, [sorted(servis), sorted(c.absents)]


@check("LL2 browser: one right sentence under the name of each absent formation, on the five lists")
def ll2(c: Ctx):
    if not c.browser:
        return True, "skipped (run with --browser)"
    bad = fautes(CAS, lire(c.base, c.js, CAS, c.shots), c.absents)
    return not bad, bad[:8]


@check("LL3 browser: every seeded bug is caught by LL2")
def ll3(c: Ctx):
    if not c.browser:
        return True, "skipped (run with --browser)"
    rates, n = [], 0
    for nom, mj in mutants(c.js):
        n += 1
        if not fautes(CAS, lire(c.base, mj, CAS), c.absents):
            rates.append(nom)
    return n > 0 and not rates, f"{n} mutants; survivors {rates}"


def run(db: Path = DB, browser: bool = False, shots: str = "") -> list[dict]:
    c, out, srv = Ctx(db, browser, shots), [], None
    if browser:
        srv, c.base = server(db)
    try:
        for nom, fn in CHECKS:
            ok, detail = fn(c)
            out.append({"check": nom, "ok": bool(ok), "detail": detail})
    finally:
        if srv is not None:
            getattr(srv, "terminate", getattr(srv, "shutdown", lambda: None))()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--shots", default="")
    ap.add_argument("--db", default=str(DB))
    ap.add_argument("--real", action="store_true", help="the real warehouse is always the one read")
    a = ap.parse_args()
    res = run(Path(a.db), a.browser, a.shots)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", str(r["detail"])[:1500])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
