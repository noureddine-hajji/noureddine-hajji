"""Red team: an estimate is never the large figure (audit 14, 28 December 2026).

A bac pro student read « 99,7 % » in large type on the search card (9 candidates) and « 18,2 % » on the formation page. The owner's rule
(18 and 24 December): one large figure, the newest all-candidates rate; the site's own estimate stays small and labelled.

  ES1 search card: with only an estimate, the large figure is the formation's rate (newest campaign, else the ministry's), the reason in sight
  ES2 Mes vœux, the comparator, the printed and shared lists: the estimate follows « pas de chiffre publié pour votre bac », labelled
  ES3 « zone lue sur une estimation » exactly when the zone read it: a rate zone, no published figure or all-candidates rate read instead
  ES4 the checklist names the net of a list without a solid sécurité (« filet_ouvert »), and never calls it a sécurité
  ES5 no text still says « moins de 10 admis »: the limit is SMALL_COHORT, for the three bacs
  ES6 (--real) the served rows: over real vœux of bac techno and pro, the cells print the estimate only behind its reason
  ES7 (--browser) phone: the search card and the formation page show the same large figure; no JS error, no horizontal scroll
  ES8 mutation test

Run: python scripts/redteam_estimation.py [--real] [--browser]
"""
from __future__ import annotations

import argparse
import json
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
from redteam_chiffres import top  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"
JS = ROOT / "suptracker" / "static" / "app.js"
SANS = "pas de chiffre publié pour votre bac"
NOMS = ("esc", "fmt", "pct", "isNum", "pct1", "ESTIM_DEF", "estimTag", "ESTIM_SANS", "zoneEstimee", "suivPeu", "nbspPct", "carteTous", "CARTE_AN",
        "carteQui", "carteSrcCourt", "carteFigures", "vxVoieFigure", "upFig", "verifSecurite", "estimLeadTile")
STUBS = r"""
const ZONE_RULES = { securite_access: 70 }, PR_SOURCE = { voie: () => "estimation" }, REO_VOIE_SCOLAIRE = "~", CARTE_NOT_CHANCE = "";
const zoneRatePick = () => null, carteZone = (f) => f.zone, cartePosLine = () => "", carteZvue = (h) => h, carteZaxis = () => "", zeroPublieTxt = () => "zero";
const carteProfil = (f) => f.P;
"""


def node(js: str, corps: str, data=None):
    prog = STUBS + "\n".join(top(js, n) for n in NOMS) + "\nconst D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\nprocess.stdout.write(JSON.stringify(" + corps + "));"
    r = nodefile.run(["node", "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def nu(h: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", h)).replace("\u00a0", " ").replace("\u202f", " ").strip()


def es1(js):
    est = {"kind": "estimation", "k": "Votre bac", "v": "99,7 %", "src": "x"}
    f = {"cod_aff_form": "1", "zone": "cible", "taux_acces_ens": 81, "P": est}
    pub = {"kind": "publie", "k": "Votre bac", "v": "42 %", "src": "publié · rapport public 2025"}
    a, b, c, d = node(js, "D.map((f) => carteFigures(f, { session: 2025, ok: true }))", [
        {**f, "taux_suivant": {"taux": 18.2, "session": 2026, "peu": 11}}, f, {**f, "zone": "autre"}, {**f, "P": pub}])
    big = lambda h: nu(re.search(r'class="cf-big">(.*?)</strong>', h).group(1))  # noqa: E731
    bad = [k for k, ok in (("2026 large", big(a).startswith("18,2") and "Taux d'accès 2026" in nu(a).replace("&#39;", "'")), ("few candidates said", "11 candidats seulement" in a),
                           ("the ministry's when no 2026", big(b).startswith("81") and "officiel 2025" in b), ("a published figure stays large", big(d).startswith("42") and SANS not in d)) if not ok]
    bad += [("the estimate in sight", i) for i, h in enumerate((a, b, c)) if "99,7" in h or not re.search("tous candidats[^<]* · (?:pas votre bac|zone estimée)", nu(h))]
    return bad


def es2(js):
    v = {"status": "ok", "taux_acces_ens": 99.7, "zone": "cible"}
    o = node(js, "D.map((v) => [vxVoieFigure(v, { serie: 'bp' }), upFig(v, { serie: 'bp' }, false)])", [v, {**v, "rate_fragile": True}, {**v, "taux_acces_ens": None}])
    papier = nu(node(js, "upFig(D, { serie: 'bp' }, false, true)", v))
    bad = [] if papier.startswith("non publié") and "estimation" in papier and "99,7" in papier and "zone" not in papier else [("the printed sheet's two words", papier[:90])]
    for i, cells in enumerate(o):
        for j, h in enumerate(cells):
            t = nu(h)
            if not t.startswith(SANS):
                bad.append((i, j, "the reason first", t[:80]))
            if i < 2 and not ("estim-tag" in h and "99,7" in t and t.index("estimation") < t.index("99,7")):
                bad.append((i, j, "labelled before its value", t[:80]))
            if i == 1 and "peu de candidats" not in t:
                bad.append((i, j, "few candidates", t[:80]))
            if i == 2 and "estim" in h:
                bad.append((i, j, "no estimate to show", t[:80]))
    return bad


def es3(js):
    cas = []
    for z in ("securite", "cible", "ambitieux", "hors_profil", "ouvert", "autre", "indetermine", None):
        for extra in ({}, {"taux_zone_source": {"source": "tous"}}, {"zone_tous": True}, {"hors_carte": 2027}):
            cas.append(({"zone": z, **extra}, z in ("securite", "cible", "ambitieux") and not extra))
    P = {"kind": "estimation", "k": "Votre bac", "v": "75 %", "src": "x"}
    o = node(js, """D.map((f) => [/· zone estimée</.test(carteFigures({ ...f, taux_acces_ens: 50, P: f.P }, { session: 2025, ok: true })),
      /votre zone est lue sur ce chiffre/.test(vxVoieFigure({ ...f, status: "ok", taux_acces_ens: 75 }, { serie: "bt" })),
      /zone lue sur ce chiffre/.test(upFig({ ...f, status: "ok", taux_acces_ens: 75 }, { serie: "bt" }, false))])""", [{**f, "P": P} for f, _ in cas])
    bad = [(f, w, r) for (f, w), r in zip(cas, o) if r != [w, w, w]]
    tuile = node(js, "estimLeadTile({ session: 2025, taux_acces_ens: 50 }, { source: 'voie', taux: 75, what: 'x' }, null)")
    if '<span id="est-zone" hidden>' not in tuile:
        bad.append("the formation page's sentence starts shown")
    if "if (lue) lue.hidden = !(target && zoneEstimee(target, target.zone));" not in top(js, "fillZoneTile"):
        bad.append("the formation page's sentence does not follow the zone")
    return bad


def es4(js):
    o = node(js, "D.map(verifSecurite)", [{"securite_sure": True, "messages": [{"code": "filet_ouvert"}]}, {"messages": [{"code": "filet_ouvert"}]}, {"messages": [{"code": "x"}]}, {}])
    bad = [] if o == ["ok", "filet", "aucune", "aucune"] else [o]
    m = re.search(r'opts\.securite === "filet"\) items\.push\(li\((\w+), "([^"]+)"', js)
    if not m or m.group(1) != "look" or "filet" not in m.group(2) or "pas la réussite" not in m.group(2) or not m.group(2).startswith("Aucune sécurité solide"):
        bad.append("the net's sentence")
    if js.count("verifSecurite(L)") != 2:
        bad.append("Mes vœux and the one-page list both ask it")
    return bad


def es5(js):
    code = "\n".join(l for l in js.splitlines() if not l.lstrip().startswith("//"))  # noqa: E741
    return re.findall(r".{30}moins de 10 (?:admis|\$\{SERIE).{20}", code)


def es6():
    from fastapi.testclient import TestClient
    from suptracker.api import app
    import duckdb
    con = duckdb.connect(str(DB), read_only=True)
    codes = [r[0] for r in con.execute("select distinct cod_aff_form from core.formation_year where session = (select max(session) from core.formation_year) order by hash(cod_aff_form) limit 200").fetchall()]
    con.close()
    js, bad, n = JS.read_text(encoding="utf-8"), [], 0
    with TestClient(app) as cl:
        for serie in ("bt", "bp"):
            for i in range(0, len(codes), 10):
                r = cl.post("/api/voeux", json={"params": f"ids={','.join(codes[i:i + 10])}&serie={serie}&mention=ab"})
                if r.status_code != 200:
                    return [("api", r.status_code, r.text[:120])], ""
                # the rows with no published figure of the bac: the page's own order, by an oracle that reads the row alone
                rows = [v for v in r.json()["voeux"] if v.get("status") == "ok" and not v.get("rapport") and not v.get("fiche") and not v.get("rapport_bac") and not v.get("zero_publie") and v.get("taux_acces_ens") is not None]
                n += len(rows)
                for v, h in zip(rows, node(js, "D.map((v) => vxVoieFigure(v, { serie: '" + serie + "' }))", rows)):
                    if not nu(h).startswith(SANS) or "estim-tag" not in h:
                        bad.append((serie, v["cod_aff_form"], nu(h)[:80]))
    return bad if n > 20 else ["too few rows: " + str(n)], f"{n} rows without a published figure"


BROWSER = r"""
const { chromium } = require('playwright');
(async () => {
  const base = process.argv[1], b = await chromium.launch(), out = {}, errs = [];
  const c = await b.newContext({ viewport: { width: 393, height: 851 }, locale: 'fr-FR' });
  await c.route(/tile\.openstreetmap/, (r) => r.abort());
  await c.addInitScript(() => localStorage.setItem('profile', JSON.stringify({ serie: 'bp', voie: 'accompagnement soins et services a la personne', mention: 'b', statut: 'terminale', academie: 'Nancy-Metz' })));
  const p = await c.newPage(); p.on('pageerror', (e) => errs.push(String(e)));
  for (const cod of ['39932', '42989']) {
    await p.goto(base + '/#/s/' + cod);
    await p.waitForFunction((v) => { const k = document.querySelector('#carte-items [data-pick="' + v + '"] .cf-big'); return k && /\d/.test(k.textContent); }, cod, { timeout: 60000 });
    const carte = await p.evaluate((v) => document.querySelector('#carte-items [data-pick="' + v + '"] .cf-big').textContent, cod);
    const large = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    await p.goto(base + '/#/f/' + cod); await p.waitForSelector('.sum-estlead .sum-value', { timeout: 60000 });
    out[cod] = [carte, await p.evaluate(() => document.querySelector('.sum-estlead .sum-value').textContent), large];
  }
  await b.close(); process.stdout.write(JSON.stringify({ out, errs }));
})().catch((e) => { console.error(e); process.exit(1); });
"""


def es7():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"], cwd=ROOT)
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}"], capture_output=True, text=True, timeout=200, cwd=ROOT)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    if r.returncode:
        return [r.stderr[-500:]]
    o = json.loads(r.stdout)
    return ([("errors", o["errs"])] if o["errs"] else []) + [(k, v) for k, v in o["out"].items() if nu(v[0]) != nu(v[1]) or v[2]]


MUTANTS = [
    ("ES1", "the estimate large again", 'P.kind === "estimation" ? carteTous(f, ctx, z) : P', "P"),
    ("ES1", "the 2025 rate before the 2026 one", "v: pct(sv ? sv.taux : f.taux_acces_ens), kind", "v: pct(f.taux_acces_ens), kind"),
    ("ES1", "few candidates unsaid", "tous candidats${suivPeu(sv)} ·", "tous candidats ·"),
    ("ES2", "the long reason on the printed sheet", 'papier ? "non publié" : ESTIM_SANS', "ESTIM_SANS"),
    ("ES3", "the shared list silent on the zone", ' ? " · zone lue sur ce chiffre" : ""', ' ? "" : ""'),
    ("ES2", "the value before its reason", 'return `<span class="muted small">${ESTIM_SANS}</span>${estimTag(`${pct1(v.taux_acces_ens)}${v.rate_fragile ? " · peu de candidats de', 'return `${pct1(v.taux_acces_ens)}${estimTag(`${pct1(v.taux_acces_ens)}${v.rate_fragile ? " · peu de candidats de'),
    ("ES3", "a zone read elsewhere still names the estimate", " && !f.zone_tous && !f.taux_zone_source", ""),
    ("ES3", "every zone reads the estimate", '["securite", "cible", "ambitieux"].includes(zone)', "!!zone"),
    ("ES3", "the page's sentence always shown", '<span id="est-zone" hidden>', '<span id="est-zone">'),
    ("ES4", "the net forgotten", '? "ok" : (L.messages || []).some((m) => m.code === "filet_ouvert")', '? "ok" : [].some(() => false)'),
    ("ES5", "ten again", "ou ont fait entrer moins de ${SMALL_COHORT} élèves de votre bac ;", "ou ont moins de 10 ${SERIE_SHORT[serie]} admis ;"),
]
PURS = {"ES1": es1, "ES2": es2, "ES3": es3, "ES4": es4, "ES5": es5}
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


@check("ES1 search card: the large figure is the formation's rate, the reason in sight, the estimate in « Détail »")
def c1(js, real, browser):
    return es1(js), ""


@check("ES2 Mes vœux, comparator, printed and shared lists: the reason first, the estimate small and labelled")
def c2(js, real, browser):
    return es2(js), ""


@check("ES3 « zone lue sur une estimation » exactly when the zone read it")
def c3(js, real, browser):
    return es3(js), "32 cases"


@check("ES4 the checklist names the net, never as a sécurité")
def c4(js, real, browser):
    return es4(js), ""


@check("ES5 no text says « moins de 10 admis »")
def c5(js, real, browser):
    return es5(js), ""


@check("ES6 (--real) real rows of bac techno and pro")
def c6(js, real, browser):
    return es6() if real else ([], "skipped: --real")


@check("ES7 (--browser) phone: the card and the formation page show the same large figure")
def c7(js, real, browser):
    if not browser:
        return [], "skipped: --browser"
    if not DB.is_file() or not shutil.which("node"):
        return ["Playwright, node or the warehouse is missing"], ""
    return es7(), "two formations"


@check("ES8 mutation test: every seeded bug is caught by the check it targets")
def c8(js, real, browser):
    manque = []
    for cible, nom, a, b in MUTANTS:
        if js.count(a) != 1:
            manque.append((nom, "anchor", js.count(a)))
        elif not PURS[cible](js.replace(a, b)):
            manque.append(nom)
    return manque, f"{len(MUTANTS) - len(manque)}/{len(MUTANTS)} caught"


def run(real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    js, out = JS.read_text(encoding="utf-8"), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            bad, dit = fn(js, real, browser)
        except Exception as e:                                   # noqa: BLE001  a crash is a failure, named
            bad, dit = [f"{type(e).__name__}: {str(e)[-400:]}"], ""
        out.append({"check": fn.check_name, "ok": not bad, "detail": str(bad)[:900] if bad else dit})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(a.real, a.browser)
    for x in res:
        print("PASS" if x["ok"] else "FAIL", x["check"], "·" if x["ok"] else "\n       ", x["detail"])
    sys.exit(0 if all(x["ok"] for x in res) else 1)
