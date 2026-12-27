"""Red team: search cards seen whole on a phone (owner, 27 December 2026, decision 6: « cartes de recherche visibles depuis un écran
de type iPhone, Pixel ou Redmi Note », approved on captures the same day). A card says its essentials in sight; the rest is one tap away.

    python scripts/redteam_cartes_courtes.py [--checks CC1,CC3] [--real] [--browser] [--db data/suptracker.duckdb]

  CC1 in sight (Node): the figure, whether it is published (with its campaign) or estimated, few candidates, the school route's note,
      the line saying the zone was read on another rate, « non sélective, mais plus de candidats que de places »; stored text escaped
  CC2 folded, never lost (Node): the figure's full source words, the all-candidates rate, places, académie, « Diplôme national »,
      whose admits the share counts, the link to the page
  CC3 --real: on real formations, every fact of the search row is somewhere on the card
  CC4 --browser: iPhone 390, Pixel 412, Redmi Note 393, small phone 360: a card's height is under its budget and at most 45 % (small
      phone: 55 %) of the screen; no horizontal scroll, no JS error, buttons and « Détail » >= 44 px, « i » >= 24 px, the open fold
      takes the card's whole width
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
            [{**BASE, "cod_aff_form": HOSTILE, "etablissement": HOSTILE, "academie": HOSTILE}, {"ch": {"rapport": {**RAP, "session": HOSTILE}}}]]     # 6
    try:
        r = cards(c.js, rows)
    except RuntimeError as e:
        return False, f"does not run: {str(e)[-300:]}"
    v = [x["vue"] for x in r]
    if "58,1" not in v[0] or "publié, 2025" not in v[0] or "estim-tag" in v[0].split("cpos")[0]:
        bad.append(("published figure and its campaign", v[0][:300]))
    if "23,5" not in v[1] or "estim-tag" not in v[1] or "peu de candidats" not in v[1]:
        bad.append(("estimate on 12 candidates", v[1][:400]))
    if "peu de candidats" in v[0]:
        bad.append("« peu de candidats » said for 43 candidates")
    if "AXE SPE" not in v[2] or "AXE SPE" in r[2]["pli"]:
        bad.append("the zone read on another rate must be in sight, once")
    if "AXE BANAL" in v[3] or "AXE BANAL" not in r[3]["pli"]:
        bad.append("a plain axis line belongs in the fold, once")
    if any("on sélective, mais plus de candidats que de places" not in v[k] for k in (4, 5)):
        bad.append("« non sélective, mais plus de candidats que de places » lost")
    if "<img" in v[6] + r[6]["pli"]:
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
            "bt": {"serie": "bt", "voie": "STMG", "mention": "ab", "statut": "terminale", "academie": "Lille"},
            "bp": {"serie": "bp", "mention": "sans", "statut": "terminale", "academie": "Lille"}, "non": None}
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
    await g.waitForFunction(() => ![...document.querySelectorAll('.carte-list .carte-rc')].slice(0, 10).some((e) => /chargement/.test(e.textContent)), null, { timeout: 30000 }).catch(() => {});
    await g.waitForTimeout(500);
    out.push({ pk, dev, w, h, q, err, ...(await g.evaluate(() => {
      const R = (e) => { const r = e.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; };
      const cs = [...document.querySelectorAll('.carte-list .carte-rc')].slice(0, 10), h = cs.map((e) => R(e)[1]);
      const by = (s) => cs.flatMap((e) => [...e.querySelectorAll(s)]).map((e) => R(e));
      const res = { h, over: document.documentElement.scrollWidth - innerWidth, btn: by('.ctools > button'), sum: by('.ctools summary'), tip: by('.cduo .tip') };
      const d = cs[0].querySelector('details.cc-more');
      if (d) { d.open = true; res.open = [R(d)[0], cs[0].clientWidth]; res.txt = d.textContent; }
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
           ("non", "petit", "licence staps")])]
    o = browse(c, OPEN, json.dumps(plan))
    if o is None:
        return True, "skipped (node or playwright not installed)"
    bad, top = [], {}
    for x in o:
        cap = PHONES[x["dev"]][2]
        top[x["dev"]] = max([top.get(x["dev"], 0), *x["h"]])
        where = (x["pk"], x["dev"], x["q"])
        if not x["h"]:
            bad.append((where, "no card"))
        if [k for k in x["h"] if k > cap]:
            bad.append((where, "too tall", x["h"], cap))
        if x["over"] > 0 or x["over2"] > 0 or x["err"]:
            bad.append((where, "horizontal scroll or JS error", x["over"], x["over2"], x["err"][:1]))
        if [k for k in x["btn"] + x["sum"] if k[1] < 44]:
            bad.append((where, "a control under 44 px", (x["btn"] + x["sum"])[:4]))
        if [k for k in x["tip"] if min(k) < 24]:
            bad.append((where, "« i » under 24 px", x["tip"][:2]))
        if x.get("open") and x["open"][0] < x["open"][1] - 40:
            bad.append((where, "the open fold is not the card's width", x["open"]))
    return not bad, f"{len(o)} screens; tallest {top}; problems {bad[:4]}"


def _mut(text, old, new):
    assert text.count(old) >= 1, old[:90]
    return text.replace(old, new, 1)


MUTANTS = [
    ("CC1", "few candidates folded", '? " · peu de candidats" : ""', '? "" : ""'),
    ("CC1", "an estimate shown as published", 'if (P.kind === "estimation") return estimTag', 'if (P.kind === "jamais") return estimTag'),
    ("CC1", "the campaign dropped", "`publié${an ? `, ${an[1]}` : \"\"}`", '"publié"'),
    ("CC1", "the note on the zone's rate folded", 'const carteZvue = (h) => (/zaxis-spe|Zone lue sur le taux/.test(h) ? h : "");', 'const carteZvue = () => "";'),
    ("CC1", "every axis line in sight", 'const carteZvue = (h) => (/zaxis-spe|Zone lue sur le taux/.test(h) ? h : "");', "const carteZvue = (h) => h;"),
    ("CC1", "« plus de candidats que de places » lost outside terminale", ': nonSel ? `<p class="small muted">', ': false ? `<p class="small muted">'),
    ("CC2", "the source's words dropped", '<div class="small">${P.src}</div>', ""),
    ("CC2", "the all-candidates rate dropped", '<div class="cof-petit small">${tauxTousLigne(f.taux_acces_ens, ctx.session, f.taux_suivant)}</div>', ""),
    ("CC2", "places dropped", 'f.capa_fin != null ? `${ICONS.places}${fmt(f.capa_fin)} places` : ""', '""'),
    ("CC2", "académie dropped", 'f.academie ? `académie ${acadDe(f.academie)}` : ""].filter', '""].filter'),
    ("CC2", "« Diplôme national » dropped", "` · ${recoBadge(f.cod_aff_form)}`", '""'),
    ("CC2", "the ambitious note dropped", "${posAmb(z)}", ""),
    ("CC2", "the page's link dropped from the fold", '<p class="small"><a href="#/f/${esc(f.cod_aff_form)}" aria-label="Fiche : ${esc(f.etablissement || "")}">Voir la fiche complète →</a></p></details>', "</details>"),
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
