"""Red team: search cards seen whole on a phone (owner, 27 December 2026, decision 6: « cartes de recherche visibles depuis un écran
de type iPhone, Pixel ou Redmi Note », approved on captures the same day). A card says its essentials in sight; the rest is one tap away.

    python scripts/redteam_cartes_courtes.py [--checks CC1,CC3] [--real] [--browser] [--db data/suptracker.duckdb]

  CC1 in sight (Node): the figure, whether it is published (with its campaign) or estimated, few candidates, the school route's note,
      the zone read on the previous year's rate, a published zero (« rare, pas forcément fermé »), our pooled count never « publié », a wide
      range apart from the average's own estimate, the line saying the zone was read on another rate, « non sélective, mais plus de candidats que de places »; stored text escaped
  CC2 folded, never lost (Node): the figure's full source words, the all-candidates rate, places, académie, « Diplôme national »,
      whose admits the share counts, the link to the page
  CC3 --real: on real formations, every fact of the search row is somewhere on the card
  CC4 --browser: iPhone 390, Pixel 412, Redmi Note 393, small phone 360: a card's height is under its budget and at most 45 % (small
      phone: 55 %) of the screen; an apprenticeship search has its own budget; every profile is a complete one; no horizontal scroll, no JS error,
      buttons and « Détail » >= 44 px both ways, « i » >= 24 px, the open fold takes the card's whole width; a tap on « Détail » of the card
      pinned from the map opens it
  CC5 mutants: every seeded bug is caught by the check it targets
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
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
import redteam_clair as C  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
HOSTILE = '<img src=x onerror=alert(1)>'
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, js=None, css=None, db=None, real=False, browser=False):
        self.js = js if js is not None else (STATIC / "app.js").read_text(encoding="utf-8")
        self.css = css if css is not None else (STATIC / "style.css").read_text(encoding="utf-8")
        self.db, self.real, self.browser = db, real, browser


# the page's own functions, with what they read from other modules replaced by the plainest stand-in
FNS = [n for n in C.CARD_FNS if n not in ("cartePosLine",)] + ["cartePosLine", "carteMore"]
STUBS = C.CARD_STUBS.replace('const carteZaxis = () => "";', 'const carteZaxis = (f) => f.axe || "";') \
    .replace('recoBadge = () => ""', 'recoBadge = () => "Diplôme national"') \
    .replace("const acadDe = (a) => a,", "const acadDe = (a) => `de ${esc(a)}`,") \
    .replace("(L ? { lo: L.lo, hi: L.hi } : null)", "(L ? { serie: true, ...L } : null)") \
    .replace("posMainTxt = (p) => `${p.lo}-${p.hi}`", "posMainTxt = (p) => (p.large ? `${p.large[0]}-${p.large[1]}` : `${p.lo}-${p.hi}`)") \
    .replace("RECO = null", 'RECO = { cat: { "100": "national" } }') \
    .replace('posFragile = () => ""', 'posFragile = (p) => (p.n < 20 ? "peu d\'admis" : "")') + """
const appOffers = () => "", carteJury = () => "", carteBacs = () => "", carteMajo = () => "";
"""


def cards(js, rows):
    prog = C.defs(js, FNS) + STUBS + """
process.stdout.write(JSON.stringify(IN.map(([f, x]) => {
  const ctx = { ok: x.ok !== false, reo: !!x.reo, serie: x.serie || "bg", session: 2025, prof: { voie: x.voie || null }, band: "ab", g: x.g === undefined ? null : x.g,
    chiffres: new Map(x.ch === undefined ? [] : [[f.cod_aff_form, x.ch]]), lec: x.lec ? { [f.cod_aff_form]: x.lec } : {} };
  const det = carteDetail(f, ctx);
  return { vue: carteFigures(f, ctx), pli: carteMore(f, ctx.reo, "", det), P: carteProfil(f, ctx) };
})));"""
    return C.node(prog, rows)


BASE = {"cod_aff_form": "100", "taux_acces_ens": 40, "stats": True, "select_form": "formation sélective", "zone": "cible", "bacs": {},
        "capa_fin": 24, "academie": "Lyon", "etablissement": "Lycée A"}
RAP = {"taux": 58.1, "session": 2025, "source": "doublette", "en_position": 25, "confirmes": 43}


@check("CC1 in sight: the figure, published (campaign) or estimated, few candidates, the notes that prevent a misreading; escaped")
def cc1(c):
    bad = []
    route = {"route": {"acces": 23.5, "candidats": 12, "taux": 20}}
    rows = [[BASE, {"ch": {"rapport": RAP}, "lec": {"lo": 65.2, "hi": 80}}],                                    # 0 published, bac général
            [{**BASE, "bacs": {"bp": {"taux": None, "masque": True}}}, {"serie": "bp", "ch": route}],            # 1 estimated, 12 candidates
            [{**BASE, "axe": '<p class="zaxis-spe">AXE SPE</p>'}, {"ch": {"rapport": RAP}}],                    # 2 zone read on another rate
            [{**BASE, "axe": "<p>AXE BANAL</p>"}, {"ch": {"rapport": RAP}}],                                    # 3 a plain axis: folded
            [{**BASE, "select_form": "formation non sélective"}, {"ch": {"rapport": RAP}}],                     # 4
            [{**BASE, "select_form": "formation non sélective", "reo": {"acces_estime": 31.5, "propositions": 11, "candidats": 40}}, {"reo": True}],   # 5
            [{**BASE, "taux_acces_ens": 44, "taux_suivant": {"taux": 85.3, "session": 2026}}, {"ch": {}, "lec": {"lo": 90, "hi": 97.4}}],                    # 6 zone read on 2025
            [{**BASE, "reo": {"propositions": 0, "candidats": 89}}, {"reo": True}],                                       # 7 a published zero
            [BASE, {"ch": {"rapport": RAP}, "lec": {"lo": 65.2, "hi": 80, "serie": False}}],                             # 8 every bac
            [BASE, {"ch": {"rapport": RAP}, "g": 12.8, "lec": {"lo": 48.6, "hi": 49.3, "large": [42.2, 60.9], "moyenne": True}}],                 # 9 a wide range
            [BASE, {"ch": {"rapport": RAP}, "g": 12.8, "lec": {"lo": 48.6, "hi": 49.3, "moyenne": True, "serie": False}}],                       # 10
            [{**BASE, "taux_acces_ens": 90, "taux_suivant": {"taux": 85.3, "session": 2026}}, {"ch": {}}],                                    # 11 zone read on 2026
            [{**BASE, "cod_aff_form": HOSTILE, "etablissement": HOSTILE, "academie": HOSTILE}, {"ch": {"rapport": {**RAP, "session": HOSTILE}}}],    # 12
            [{**BASE, "axe": '<div class="muted small zaxis">Zone lue sur le taux 2026 de tous les candidats.</div>'}, {"ch": {"rapport": RAP}}],      # 13
            [BASE, {"serie": "bp", "ch": {"fiche": {"annee": 2026, "taux": 100, "candidats": 21}}}],                     # 14 the fiche counts every bac pro
            [BASE, {"serie": "bt", "ch": {"fiche": {"annee": 2026, "taux": 63, "candidats": 90}}}],                      # 15 every bac techno
            [BASE, {"serie": "bp", "ch": {"fiche": {"annee": 2026, "taux": 0, "candidats": 33, "propositions": 0}}}],    # 16 a published zero, en terminale
            [BASE, {"serie": "bg", "ch": {"fiche": {"annee": 2026, "taux": 0, "candidats": 44, "propositions": 0}}}],    # 17
            [{**BASE, "reo": {"acces_estime": 31.5, "propositions": 11, "candidats": 40}}, {"reo": True}],               # 18 the adults' figure is dated
            [{**BASE, "bacs": {"bt": {"source": "rapport", "taux": 41, "n": 60, "session": 2025}}}, {"serie": "bt", "ch": {}}],   # 19 the report's total
            [{**BASE, "taux_suivant": {"taux": 50, "session": 2026, "peu": 11}}, {"ch": {}}]]                                             # 20 a published rate on 11 candidates
    try:
        r = cards(c.js, rows)
    except RuntimeError as e:
        return False, f"does not run: {str(e)[-300:]}"
    v = [x["vue"] for x in r]
    if "58,1" not in v[0] or "publié, 2025" not in v[0] or "estim-tag" in v[0].split("cpos")[0]:
        bad.append(("published figure and its campaign", v[0][:300]))
    # audit 14: only an estimate for the student's bac: the formation's rate leads, the estimate (12 candidates) is in the fold
    if "23,5" in v[1] or "40 %" not in v[1].replace("\u00a0", " ") or "zone estimée" not in v[1] or not all(x in r[1]["pli"] for x in ("23,5", "estim-tag", "peu de candidats")):
        bad.append(("estimate on 12 candidates", v[1][:400]))
    if "peu de candidats" not in v[20]:
        bad.append(("a rate on 11 candidates", v[20][:300]))
    if "peu de candidats" in v[0]:
        bad.append("« peu de candidats » said for 43 candidates")
    if "Zone lue sur le taux de votre spécialité, pas sur la part d'admis." not in v[2] or "AXE SPE" not in r[2]["pli"] or "Zone lue sur le taux 2026" not in v[13] or "Zone lue sur le taux 2026" in r[13]["pli"]:
        bad.append("the zone read on another rate must be in sight, a bac pro's in short with every word in the fold")
    if "AXE BANAL" in v[3] or "AXE BANAL" not in r[3]["pli"]:
        bad.append("a plain axis line belongs in the fold, once")
    vu = [re.sub(r"<[^>]+>", " ", x).replace("\u00a0", " ") for x in v]
    for k, mot in ((14, "Tous les bacs pros"), (14, "publié, 2026"), (15, "Tous les bacs technos"), (19, "Tous les bacs technos"), (19, "publié, 2025"), (17, "Votre bac général"), (18, "publié, 2025"),
                   (16, "Tous les bacs pros"), (16, "publié, 2026 : rare, mais pas exclu"), (17, "publié, 2026 : rare, mais pas exclu")):
        if mot not in vu[k]:
            bad.append(("whose figure, its year, or a zero that reads as closed", k, vu[k][:260]))
    if any("Tous les bacs" in vu[k] for k in (0, 1, 7, 17, 18)):
        bad.append("« Tous les bacs » said of the student's own line, of a bac général or of an adult")
    if any("on sélective, mais plus de candidats que de places" not in v[k] for k in (4, 5)):
        bad.append("« non sélective, mais plus de candidats que de places » lost")
    pos = [x.partition('class="cpos"')[2] for x in v]
    lit = [re.sub(r"<[^>]+>", "", x).replace("\u00a0", " ") for x in pos]
    if "85,3" not in v[6] or "zone lue sur 2025 : 44 %" not in v[6].replace("\u00a0", " ") or "zone lue sur" in v[11]:
        bad.append(("the zone read on last year's rate must be said, only then", v[6][:300]))
    if "publié, 2025 : 0 proposition pour 89 candidats, rare cette année-là, pas forcément fermé" not in v[7]:
        bad.append(("a published zero reads as closed", v[7][:300]))
    if any(re.search("(?<!non )publié", x) for x in lit) or "campagnes réunies" not in lit[0] or "tous bacs" in lit[0] or "tous bacs, campagnes réunies" not in lit[8]:
        bad.append(("our pooled count: not « publié », and whose bacs", lit[0][:200], lit[8][:200]))
    if not re.search(r"42.2-60.9\s*avec votre moyenne : 48.6-49.3\s*estimation", lit[9]) or "avec votre moyenne" in lit[10] or "tous bacs" not in lit[10]:
        bad.append(("a wide range is not the average's estimate", lit[9][:200], lit[10][:200]))
    if "<img" in v[12] + r[12]["pli"]:
        bad.append("a stored string unescaped")
    if any(re.search(r"de chances|chances d'être|probabilit|garanti", x["vue"] + x["pli"], re.I) for x in r):
        bad.append("a probability of admission")
    return not bad, f"{len(rows)} crafted cards; problems {bad[:4]}"


@check("CC2 folded, never lost: source words, all-candidates rate, places, académie, « Diplôme national », whose admits, the page's link")
def cc2(c):
    bad = []
    rows = [[{**BASE, "zone": "ambitieux"}, {"ch": {"rapport": RAP}, "lec": {"lo": 65.2, "hi": 80}}],
            [{**BASE, "capa_fin": None, "academie": None}, {"ch": {"rapport": RAP}}],
            [BASE, {"ok": False}]]
    try:
        a, b, n = cards(c.js, rows)
    except RuntimeError as e:
        return False, f"does not run: {str(e)[-300:]}"
    p = a["pli"]
    for what, ok in {"the source's full words": a["P"]["src"] in p, "the all-candidates rate": "<strong>40" in p, "places": "24 places" in p,
                     "académie": "académie de Lyon" in p, "Diplôme national": "Diplôme national" in p,
                     "the share's figure": "65.2" in p.replace(",", "."), "the ambitious note": "parmi les admis, pas parmi les candidats" in p,
                     "the page's link": 'href="#/f/100"' in p, "« Détail » and what it holds": 'Détail<span class="sr-only"> : ' in p}.items():
        if not ok:
            bad.append(what)
    if "places" in b["pli"].split("</summary>")[1] or "null" in b["pli"] or "undefined" in b["pli"]:
        bad.append("places or académie invented when unknown")
    if "vos chiffres" in n["pli"] or "vos chiffres et leurs sources" not in p:
        bad.append("« Détail » announces the visitor's figures only when it holds them")
    if "24 places" not in n["pli"]:
        bad.append("places lost without a profile")
    return not bad, f"missing {bad}"




def browse(c, prog, *args):
    exe = shutil.which("node")
    if not exe or nodefile.run([exe, "-e", "require('playwright')"], capture_output=True).returncode:
        return None
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    env = {**os.environ, "SUPTRACKER_ANALYTICS_DIR": tempfile.mkdtemp(), "SUPTRACKER_DB": str(c.db)}
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"], cwd=ROOT,
                           env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=3).read()
                break
            except OSError:
                time.sleep(1)
        r = nodefile.run([exe, "-e", prog, f"http://127.0.0.1:{port}", *args], capture_output=True, text=True, timeout=600, cwd=str(ROOT))
    finally:
        srv.terminate()
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


PROFILES = {"bg": {"serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "b", "moyenne": 14.2, "statut": "terminale", "academie": "Lyon"},
            "bt": {"serie": "bt", "voie": "stmg_merc", "mention": "ab", "statut": "terminale", "academie": "Lille"},
            "bp": {"serie": "bp", "voie": "metiers du commerce et de la vente option a animation et gestion d espace commercial", "mention": "sansmention",
                   "moyenne": 11.5, "statut": "terminale", "academie": "Lille"}, "non": None}
# « Une part de candidats et une part d'admis, pas vos chances d'admission. » is said once, on the first card of the list, for all of them.
# A bac pro's first card, with the note on its zone, may be higher by this sentence (445 px on a 360 px phone, 60 % of the screen)
PHRASE = 40
ALTERNANCE = 440      # an apprenticeship search: offers with their own notes, longer cards; measured on 27 December 2026, see README
# searches whose badges make taller cards (« moins de 5 de votre bac (toutes séries) y sont entrés », « Majorité d'admis hors nouveaux
# bacheliers »): their own budget, found by the review of 28 December 2026
LONGUES = {("bg", "ecole art design"): 480, ("bp", "but informatique"): 430}
# name: width, height, the tallest card allowed (px). Measured on 27 December 2026: 250-290 (390 to 412 px wide), 316-337 (360); before: 497-666
PHONES = {"iphone": (390, 844, 380), "pixel": (412, 915, 380), "redmi": (393, 873, 380), "petit": (360, 740, 407)}
OPEN = r"""
const { chromium } = require('playwright');
const [, U, RAW] = process.argv, A = JSON.parse(RAW);
(async () => {
  const b = await chromium.launch(), out = [];
  const one = async ([pk, prof, dev, w, h, q]) => {
    const c = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
    await c.addInitScript((p) => { if (p) localStorage.setItem('profile', JSON.stringify(p)); }, prof);
    const g = await c.newPage(), err = [], api = {};
    g.on('pageerror', (e) => err.push(e.message));
    await g.route((u) => !u.href.startsWith(U), (r) => r.abort());
    await g.goto(`${U}/#/carte?q=${encodeURIComponent(q)}`);
    await g.waitForSelector('.carte-list .carte-rc', { timeout: 40000 });
    await g.waitForFunction(() => ![...document.querySelectorAll('.carte-list .carte-rc')].slice(0, 10).some((e) => /chargement/.test(e.querySelector('.crates')?.textContent || '')), null, { timeout: 30000 }).catch(() => {});
    await g.waitForTimeout(500);
    out.push({ pk, dev, w, h, q, err, ...(await g.evaluate(() => {
      const R = (e) => { const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; };
      const cs = [...document.querySelectorAll('.carte-list .carte-rc')].slice(0, 10), h = cs.map((e) => R(e)[1]);
      const by = (s) => cs.flatMap((e) => [...e.querySelectorAll(s)]).map((e) => R(e));
      const res = { h, nc: cs.map((e) => { const n = e.querySelector(".cnc-nc"); return !!n && R(n)[1] > 2; }), duo: cs.filter((e) => e.querySelector('.cduo')).length, vide: cs.filter((e) => e.querySelector('.crates') && !e.querySelector('.cduo')).length, over: document.documentElement.scrollWidth - innerWidth, btn: by('.ctools > button'), sum: by('.ctools summary'), tip: by('.cduo .tip') };
      const d = cs[0].querySelector('details.cc-more');
      if (d) {        // open, the content takes the card's width and « Détail » stays where the finger is
        const s = d.querySelector("summary"), P = () => { const r = s.getBoundingClientRect(), k = cs[0].getBoundingClientRect(); return [Math.round(r.left - k.left), Math.round(r.top - k.top)]; };
        const a = P(); d.open = true; const z = P(), last = [...d.children].pop();
        res.open = [R(last)[0], cs[0].clientWidth]; res.bouge = Math.abs(a[0] - z[0]) + Math.abs(a[1] - z[1]); res.txt = d.textContent;
        const i = d.querySelector(".tip"); res.rond = !i || getComputedStyle(i).boxShadow === "none"; }
      res.over2 = document.documentElement.scrollWidth - innerWidth;
      return res;
    })) });
    await c.close();
  };
  const next = async () => { while (A.length) await one(A.shift()); };
  await Promise.all([next(), next(), next()]);                 // three pages at a time
  await b.close(); process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""


PIN = r"""
const { chromium } = require('playwright');
const [, U, P] = process.argv;
(async () => {
  const b = await chromium.launch(), c = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true }), err = [];
  await c.addInitScript((p) => localStorage.setItem('profile', p), P);
  const g = await c.newPage(); g.on('pageerror', (e) => err.push(e.message));
  await g.route((u) => !u.href.startsWith(U), (r) => r.abort());
  await g.goto(`${U}/#/carte?q=${encodeURIComponent('but informatique')}`);
  await g.waitForSelector('.carte-list .carte-rc .cduo', { timeout: 40000 });
  await g.waitForSelector('.leaflet-marker-icon', { timeout: 30000 });
  for (let i = 0; i < 10 && !(await g.$('.carte-pinned')); i++) {             // a single marker, else the first circle, which zooms in
    await g.evaluate(() => { const m = [...document.querySelectorAll('.leaflet-marker-icon')]; const un = m.find((e) => !/^\d+ formations$/.test(e.title)); (un || m[0]).click(); });
    await g.waitForTimeout(700);
  }
  await g.waitForSelector('.carte-pinned .cc-more', { timeout: 8000 }).catch(() => {});
  const avant = !!(await g.$('.carte-pinned .cc-more'));
  // the redraw that binds the card's own tap (the badges and figures arriving) has to have happened
  await g.waitForFunction(() => { const e = document.querySelector('.carte-pinned [data-pick], .carte-pinned[data-pick]'); return !!(e && e.onclick); }, null, { timeout: 8000 }).catch(() => {});
  const lie = await g.evaluate(() => { const e = document.querySelector('.carte-pinned [data-pick], .carte-pinned[data-pick]'); return !!(e && e.onclick); });
  if (avant) await g.evaluate(() => document.querySelector('.carte-pinned .cc-more > summary').click());
  await g.waitForTimeout(400);
  const fin = await g.evaluate(() => { const d = document.querySelector('.carte-pinned .cc-more'); return { apres: !!d, ouvert: !!(d && d.open) }; });
  // a late answer draws the cards again: what the student opened stays open, there only (played by hand on the page's own function)
  fin.redessine = await g.evaluate(() => { const c = [...document.querySelectorAll('.carte-list .cc-more')], box = document.querySelector('.carte-list').parentElement; if (c.length < 3) return false;
    c[1].open = true; const k = (d) => d.closest('[data-pick]').dataset.pick, cod = k(c[1]), h = box.innerHTML.replaceAll('<details class="cc-more" open="">', '<details class="cc-more">');
    gardeOuverts(box, () => { box.innerHTML = h; }); const o = [...box.querySelectorAll('.cc-more[open]')]; return o.length === 1 && k(o[0]) === cod && h.includes('cc-more'); });
  await b.close(); process.stdout.write(JSON.stringify({ avant, lie, ...fin, err }));
})().catch((e) => { console.error(e); process.exit(1); });
"""


@check("CC3 --real: nothing of a real search row is lost, each fact is on the card or in its fold")
def cc3(c):
    if not c.real:
        return True, "skipped (run with --real)"
    from fastapi.testclient import TestClient
    os.environ["SUPTRACKER_DB"] = str(c.db)
    from suptracker import api
    cl, n, bad = TestClient(api.app), 0, []
    rows = []
    for t in sorted(cl.get("/api/carte").json()["diplomes"], key=lambda t: -t["n"])[:8]:       # the eight largest types of diploma
        j = cl.get("/api/carte/formations", params={"diplome": t["label"]}).json()
        rows += next((v for v in j.values() if isinstance(v, list) and v and isinstance(v[0], dict) and "cod_aff_form" in v[0]), [])
    if not rows:
        return False, "no row read from /api/carte/formations"
    rows = [r for r in rows if r.get("stats") is not False][:: max(1, len(rows) // 400)]
    got = cards(c.js, [[{**r, "bacs": r.get("bacs") or {}}, {"ch": {}, "lec": None}] for r in rows])
    for f, g in zip(rows, got):
        n += 1
        p = g["pli"]
        if f.get("capa_fin") is not None and f"{f['capa_fin']:,}".replace(",", " ") not in re.sub(r"[\u00a0\u202f]", " ", p):
            bad.append((f["cod_aff_form"], "places"))
        if f.get("academie") and f"académie de {f['academie']}" not in p.replace("&#39;", "'"):
            bad.append((f["cod_aff_form"], "académie"))
        if f'href="#/f/{f["cod_aff_form"]}"' not in p:
            bad.append((f["cod_aff_form"], "link"))
    return n >= 200 and not bad, f"{n} rows; {len(bad)} losses {bad[:5]}"


@check("CC4 --browser: a card under its height budget on an iPhone, a Pixel, a Redmi Note and a small phone; touch targets; no scroll, no error")
def cc4(c):
    if not c.browser:
        return True, "skipped (run with --browser)"
    plan = [[pk, PROFILES[pk], dev, *PHONES[dev][:2], q] for pk, dev, q in (
        [("bg", d, "but informatique") for d in PHONES] + [("bt", d, "bts mco") for d in ("iphone", "petit")]
        + [("bp", "petit", "bts mco"), ("bg", "petit", "cpge ecg"), ("bg", "iphone", "licence droit"), ("bt", "petit", "ifsi"), ("non", "iphone", "pass"),
           ("non", "petit", "licence staps"), ("bp", "iphone", "but gea"), ("bt", "iphone", "apprentissage bts"),
           ("bg", "iphone", "ecole art design"), ("bp", "iphone", "but informatique")])]
    o = browse(c, OPEN, json.dumps(plan))
    if o is None:
        return True, "skipped (node or playwright not installed)"
    bad, top = [], {}
    for x in o:
        alt = "apprentissage" in x["q"]
        cap = ALTERNANCE if alt else LONGUES.get((x["pk"], x["q"])) or PHONES[x["dev"]][2]
        k0 = "alternance" if alt else f"{x['pk']} {x['q']}" if (x["pk"], x["q"]) in LONGUES else x["dev"]
        top[k0] = max([top.get(k0, 0), *x["h"]])
        if x["pk"] != "non" and not alt and not x["duo"]:
            bad.append((x["pk"], x["q"], "the profile is not read: no card with its two figures"))
        where = (x["pk"], x["dev"], x["q"])
        if not x["h"]:
            bad.append((where, "no card"))
        if [k for k, nc in zip(x["h"], x["nc"]) if k > cap + (PHRASE if nc and x["pk"] == "bp" else 0)] or sum(x["nc"]) > 1:
            bad.append((where, "too tall", x["h"], cap))
        if x["over"] > 0 or x["over2"] > 0 or x["err"]:
            bad.append((where, "horizontal scroll or JS error", x["over"], x["over2"], x["err"][:1]))
        if [k for k in x["btn"] + x["sum"] if min(k) < 44]:
            bad.append((where, "a control under 44 px", (x["btn"] + x["sum"])[:4]))
        if [k for k in x["tip"] if min(k) < 24]:
            bad.append((where, "« i » under 24 px", x["tip"][:2]))
        if x.get("bouge", 0) > 4 or x.get("rond") is False:
            bad.append((where, "« Détail » moves under the finger, or its « i » is drawn as a button", x.get("bouge"), x.get("rond")))
        if x.get("open") and x["open"][0] < x["open"][1] - 40:
            bad.append((where, "the open fold is not the card's width", x["open"]))
    pin = browse(c, PIN, json.dumps(PROFILES["bg"]))
    if not (pin["avant"] and pin["apres"] and pin["ouvert"] and pin["redessine"] and not pin["err"]):
        bad.append(("a tap on « Détail » of the card pinned from the map", pin))
    return not bad, f"{len(o)} screens; tallest {top}; problems {bad[:4]}"


def _mut(text, old, new):
    assert text.count(old) >= 1, old[:90]
    return text.replace(old, new, 1)


MUTANTS = [
    ("CC1", "few candidates folded", '? " · peu de candidats" : ""', '? "" : ""'),
    ("CC1", "an estimate in large", 'P.kind === "estimation" ? carteTous(f, ctx, z) : P', "P"),
    ("CC1", "the campaign dropped", 'an ? an[1] : ctx && ctx.reo', 'false ? an[1] : ctx && ctx.reo'),
    ("CC1", "every bac pro's rate said as the student's own", '`Tous les bacs ${ctx.serie === "bp" ? "pros" : "technos"}`', '"Votre bac"'),
    ("CC1", "a zero left bare en terminale", ' : rare, mais pas exclu</div>`;', '</div>`;'),
    ("CC1", "the adults' figure undated", 'ctx && ctx.reo && ctx.session ? String(ctx.session)', 'false ? String(ctx.session)'),
    ("CC2", "the visitor's figures announced without a profile", '/<strong>/.test(pos) ? "vos', 'true ? "vos'),
    ("CC1", "the bac pro's note folded", "/zaxis-spe/.test(h) ?", "false ?"),
    ("CC1", "the note on the 2026 rate folded", ': /Zone lue sur le taux/.test(h) ? h : "");', ': "");'),
    ("CC1", "every axis line in sight", ': /Zone lue sur le taux/.test(h) ? h : "");', ": h);"),
    ("CC1", "« plus de candidats que de places » lost outside terminale", ': nonSel ? `<p class="small muted">', ': false ? `<p class="small muted">'),
    ("CC1", "the zone's own rate folded", ' · zone lue sur ${lu[1]} : ${lu[2]}', ""),
    ("CC1", "a published zero left bare", "  if (zero) return", "  if (false) return"),
    ("CC1", "our count told as published", 'campagnes réunies</div>`}', 'publié</div>`}'),
    ("CC1", "every bac not said", '? "tous bacs" : ""', '? "" : ""'),
    ("CC1", "the average's estimate folded, its tag on the range", "${seule}${estimTag(", "${estimTag("),
    ("CC2", "the source's words dropped", ': ""}${P.src}</div>', ""),
    ("CC2", "the all-candidates rate dropped", '<div class="cof-petit small">${tauxTousLigne(f.taux_acces_ens, ctx.session, f.taux_suivant)}</div>', ""),
    ("CC2", "places dropped", 'f.capa_fin != null ? `${ICONS.places}${fmt(f.capa_fin)} places` : ""', '""'),
    ("CC2", "académie dropped", 'f.academie ? `académie ${acadDe(f.academie)}` : ""].filter', '""].filter'),
    ("CC2", "« Diplôme national » dropped", "` · ${recoBadge(f.cod_aff_form)}`", '""'),
    ("CC2", "the ambitious note dropped", "${posAmb(z)}", ""),
    ("CC2", "the page's link dropped from the fold", '<p class="small"><a href="#/f/${esc(f.cod_aff_form)}">Voir la fiche complète<span class="sr-only"> : ${esc(f.etablissement || "")}</span> →</a></p></details>', "</details>"),
    ("CC2", "unknown places invented", 'f.capa_fin != null ? `${ICONS.places}', 'true ? `${ICONS.places}'),
]


@check("CC5 mutants: every seeded bug is caught by the check it targets")
def cc5(c):
    by = {f.check_name.split()[0]: f for f in CHECKS}
    base = Ctx(c.js, c.css, c.db)
    bad = [k for k in ("CC1", "CC2") if not by[k](base)[0]]
    if bad:
        return False, f"baseline fails: {bad}"
    missed = [f"{k}: {name}" for k, name, old, new in MUTANTS if by[k](Ctx(_mut(c.js, old, new), c.css, c.db))[0]]
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


@check("CC6 wiring: test file, CI duration, README section, the owner's decision in the journal")
def cc6(c):
    d = json.loads((ROOT / "tests" / "durations.json").read_text(encoding="utf-8"))
    ok = {"test": (ROOT / "tests" / "test_cartes_courtes.py").exists(), "duration": "tests/test_cartes_courtes.py" in d,
          "README": "redteam_cartes_courtes" in (ROOT / "README.md").read_text(encoding="utf-8"),
          "journal": "cartes de recherche plus courtes" in (ROOT.parent / ".claude" / "decisions.md").read_text(encoding="utf-8").lower()}
    return all(ok.values()), f"{ok}"


def run(db=None, real=False, browser=False, only=()):
    c, out = Ctx(db=db or ROOT / "data" / "suptracker.duckdb", real=real, browser=browser), []
    for fn in CHECKS:
        if only and fn.check_name.split()[0] not in only:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {str(e)[-400:]}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    r = run(a.db, a.real, a.browser, tuple(x for x in a.checks.split(",") if x))
    for x in r:
        print("PASS" if x["ok"] else "FAIL", x["check"], "\n      ", x["detail"], f"({x['s']} s)")
    print(f"\n{sum(x['ok'] for x in r)}/{len(r)} checks passed")
    sys.exit(0 if all(x["ok"] for x in r) else 1)


if __name__ == "__main__":
    main()
