"""Red team of sprint Q3 (owner, 2026-11-13): speed of the map, without changing one figure.

    python scripts/redteam_vitesse.py [--db data/suptracker.duckdb] [--real] [--browser]

  VT1 the compact layer = the per-diploma answers: /api/carte/couche (base, then details) decoded by the server's decoder
      AND by the page's twin (coucheDec / coucheDecode / coucheDetails, run in Node) gives, for EVERY type of diploma, exactly
      the formations, keys and values /api/carte/formations serves (plus the diploma), in the same order; base and details
      split the keys as announced (the list, the map and the filters never need a detail key)
  VT2 the zones read in one query = the zones read type by type: for several profiles (bac général with and without an
      average, bac techno, bac pro), every diploma's zones and reading ingredients equal those of the former algorithm
      (stage 2 per own type, re-implemented here), and diplome=* equals the union of all diplomas
  VT3 serving: the layer is built once per warehouse (same bytes, gzip without a timestamp, one ETag per content), a
      matching If-None-Match is a 304, Vary: Accept-Encoding, the public cache policy (a 304 keeps it), a client without
      gzip gets the same JSON, and the bytes stay under the budget (base and details, compressed)
  VT4 the page: one layer request, one details request and (nothing ticked) ONE zones request for every diploma; a ticked
      selection asks its diplomas' zones; the page never asks /api/carte/formations; the cards say "chargement…" for the
      rates until the details come, and a failed details answer leaves the rates out (never "chargement…" forever)
  VT5 the memoised calling-group reading equals the unmemoised one for every published label x series x doublette, and the
      memoised fold equals the plain fold
  VT6 browser (--browser / --real), a mid-range phone (Pixel 5, CPU x4 slower, slow 4G): the map's list and its zones within
      the budget, at most 5 map requests (+ the absent-formations list once, lot 1 PR 12), no JS error; the home and a formation page show their heading within budget;
      « Où je me situe » shows its filières, the jobs search its results and a job page its diplomas within budget
  VT7 docs: README section and CLAUDE.md rule
  VT8 mutation test of VT1-VT5, VT7 and VT9-VT11 (mutants built in memory)
  Sprint "Vitesse sur téléphone" (owner, 2026-11-16): the one search page on a slow phone, without changing one figure
  VT9 the page (Node): an offer's keyword match kept per keyword and folded name = the plain reading (owner, 2026-12-18);
      every option's count from ONE pass (carteFacets) = carteFilter counted option by option (crafted and
      real rows: statut, académie, internat, zones, the R3 bands, keyword codes and words, place, radius); the list sorted by
      the per-layer name rank = sorted by the French collator (names the collator calls equal included); the folded-name cache
      follows a changed name; wiring: the panel counts with carteFacets, the zones are asked beside the layer, with a profile
      the cards' details wait for the zones, the badges no longer delay the heading, the map's bounds are read once per draw
  VT10 the server: the brotli bodies stored at build (precomp) decode to EXACTLY the JSON served (layer base and details,
      /api/reconnaissance); br only to a browser that accepts it (q=0 refused), with its own ETag; gzip and plain JSON
      otherwise; every ETag gives a 304 with Vary; /api/reconnaissance gives the same bytes in every process (sorted keys)
  VT11 Mes vœux and the guide read the profile bar's own request (never the same query twice); a failed one is asked again
  Owner, 2026-12-18 (« corrige la vitesse de la carte sur téléphone »): VT6's zones at 11.1-11.3 s of 11 on the CI's phone
  VT13 the zones of every diploma, faster and the same: read without the map's layer (_zone_types = the layer's SIES rows with
      their types; the layer stays unbuilt), stage 2 without the towns (villes=False: every other field equal), the bounds'
      sums written out (= the former generator sums, real and crafted margins), the answer equal to the layer's path for the
      profiles; the page asks the zones of every diploma before the types of diploma when nothing will be ticked
"""
from __future__ import annotations

import argparse
import contextlib
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
STATIC = ROOT / "suptracker" / "static"
CHECKS = []

import duckdb  # noqa: E402

from suptracker import admis as ADM  # noqa: E402
from suptracker import cache as CACHE  # noqa: E402
from suptracker import carte as CA  # noqa: E402
from suptracker import journey as J  # noqa: E402
import os as _os_nf, sys as _sys_nf  # noqa: E401,E402  lot 1, PR 9: Node programs through a file (nodefile.py)
_sys_nf.path.insert(0, _os_nf.path.dirname(_os_nf.path.abspath(__file__)))
import nodefile  # noqa: E402

DETAIL = ("bacs", "majo", "offres_app", "fiche", "reo", "precision", "taux_suivant")   # written here: the keys only the cards read (audit PR 6: + reo; audit 3: + precision; 2026: + taux_suivant)
# compressed bytes of the two layer answers (real warehouse); details 500 -> 530 (audit 3, Sarah: the cards print what tells two
# formations of one programme apart, `precision`, +11 KB measured; loaded after the list, VT6's phone budgets unchanged)
BUDGET_KB = {"base": 700, "details": 530}
PHONE_BUDGET_MS = {"list": 9000, "zones": 11000, "zones_moyenne": 11000, "liste_moyenne": 9000, "liste_moyenne_chaud": 9000, "home": 4000, "formation": 5000, "keyword": 2500, "filter": 1000,
                   # owner, 2026-11-16: « Où je me situe » and the jobs pages, measured at 2.7 s, 0.2 s and 2.2 s
                   "parcours": 5000, "metiers_results": 1000, "metier": 5000}
PROFILES = [("MATHS+SES", "ab", "bg", None), ("PC+SVT", "tb", "bg", 16.4), (None, "b", "bt", None), (None, "sansmention", "bp", None)]


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False, browser: bool = False):
        self.db, self.real, self.browser = db, real, browser
        self.reload()

    def reload(self):
        self.js = (STATIC / "app.js").read_text()
        self.readme = (ROOT / "README.md").read_text() if (ROOT / "README.md").exists() else ""
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""

    def con(self):
        return duckdb.connect(str(self.db), read_only=True)


@contextlib.contextmanager
def client(db: Path):
    from fastapi.testclient import TestClient
    old = os.environ.get("SUPTRACKER_DB")
    os.environ["SUPTRACKER_DB"] = str(db)
    from suptracker import api
    api._con.cache_clear()
    CA._COUCHE.clear()
    try:
        yield TestClient(api.app), api
    finally:
        api._con.cache_clear()
        CA._COUCHE.clear()
        if old is None:
            os.environ.pop("SUPTRACKER_DB", None)
        else:
            os.environ["SUPTRACKER_DB"] = old


def fn_src(js: str, name: str) -> str:
    c = re.search(rf"^const {re.escape(name)} = .*$", js, re.M)
    if c:
        return c.group(0)
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(", js, re.M)
    return js[m.start(): js.find("\n}", m.start()) + 2] if m else ""


def expected(cl) -> list[dict]:
    """Every formation as /api/carte/formations serves it, diploma by diploma (in the map's order), with its diploma."""
    out = []
    for d in [x["label"] for x in cl.get("/api/carte").json()["diplomes"]]:
        r = cl.get("/api/carte/formations", params={"diplome": d})
        if r.status_code == 200:
            out += [{**f, "diplome": d} for f in r.json()["formations"]]
    return out


def node_decode(c: Ctx, base: dict, details: dict) -> list | None:
    """The page's twin, run in Node on the two answers: whole formations."""
    node = shutil.which("node")
    if not node:
        return None
    src = "\n".join(fn_src(c.js, n) for n in ("souffle", "coucheDec", "coucheDecode", "coucheDetails"))
    with tempfile.TemporaryDirectory() as d:
        Path(d, "b.json").write_text(json.dumps(base))
        Path(d, "d.json").write_text(json.dumps(details))
        Path(d, "t.js").write_text(src + """
const fs = require('fs');
const CARTE_SLICE = 1500;
(async () => {
  const C = await coucheDecode(JSON.parse(fs.readFileSync(process.argv[2])));
  coucheDetails(C, await coucheDecode(JSON.parse(fs.readFileSync(process.argv[3]))));
  fs.writeFileSync(process.argv[4], JSON.stringify(C.rows));
})().catch((e) => { console.error(e); process.exit(1); });""")
        r = subprocess.run([node, str(Path(d, "t.js")), str(Path(d, "b.json")), str(Path(d, "d.json")), str(Path(d, "o.json"))],
                           capture_output=True, text=True, timeout=300)
        if r.returncode:
            raise RuntimeError(r.stderr[-300:])
        return json.loads(Path(d, "o.json").read_text())


# ------------------------------------------------------------------ VT1
@check("VT1 the compact layer (base + details), decoded by the server and by the page's twin, = every per-diploma answer, in order")
def vt1(c: Ctx):
    bad = []
    with client(c.db) as (cl, api):
        want = expected(cl)
        base, det = cl.get("/api/carte/couche").json(), cl.get("/api/carte/couche?partie=details").json()
        # audit 8 eighth pass (owner's decision 4): the route serves the answer stored with the warehouse; the one built today
        # must be the same bytes (a stale store, or a defect in the builder, would otherwise hide behind the store)
        con = api._con().cursor()
        CA._COUCHE.clear()
        built = {p: CA.couche(con, api.ADM.mark, p) for p in ("base", "details")}
        served = {"base": base, "details": det}
        for p_, b_ in built.items():
            if json.loads(b_["json"]) != served[p_]:
                bad.append(("stored answer differs from the one built today", p_))
    py = [CA.dec(r, base["kinds"], base["strings"], top=True) for r in base["rows"]]
    pyd = {x["cod_aff_form"]: x for x in (CA.dec(r, det["kinds"], det["strings"], top=True) for r in det["rows"])}
    whole = []
    for f in py:
        if any(k in f for k in DETAIL):
            bad.append(("detail key in base", f.get("cod_aff_form")))
        x = pyd.get(f["cod_aff_form"], {})
        if set(x) - {"cod_aff_form", *DETAIL}:
            bad.append(("non-detail key in details", f.get("cod_aff_form")))
        whole.append({**f, **x})
    if len(whole) != len(want) or [f["cod_aff_form"] for f in whole] != [f["cod_aff_form"] for f in want]:
        bad.append(("order or count", len(whole), len(want)))
    diff = [w["cod_aff_form"] for w, g in zip(want, whole) if w != g]
    if diff:
        bad.append(("server decoder differs", diff[:3]))
    js = node_decode(c, base, det)
    if js is not None:
        jd = [w["cod_aff_form"] for w, g in zip(want, js) if w != g]
        if len(js) != len(want) or jd:
            bad.append(("page twin differs", len(js), jd[:3]))
    if base.get("session") is None or base.get("partie") != "base" or det.get("partie") != "details":
        bad.append("header fields")
    return not bad, f"{len(want)} formations; page twin {'run' if js is not None else 'skipped (no node)'}; problems {bad[:4]}"


# ------------------------------------------------------------------ VT2
def sauts_attendus(con, serie, vus={}) -> set:       # noqa: B006  one reading per warehouse and bac (vt2 asks for every diploma)
    """The formations whose bac's published rate changed band in one year, by redteam_saut's own derivation; none without the fiches."""
    k = (con.execute("PRAGMA database_list").fetchall()[0][2], serie)
    if k not in vus:
        from redteam_saut import attendu
        fiches = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = 'fiche_profil'").fetchone()[0]
        vus[k] = set(attendu(con, serie)) if fiches else set()
    return vus[k]


def zones_reference(con, diplome, dkey, mb, serie, moyenne):
    """The former algorithm: stage 2 on each formation's own type, one query per type."""
    sauts = sauts_attendus(con, serie)
    lay = CA.formations(con, diplome, None)
    by = {}
    for f in lay["formations"]:
        if f.get("stats", True) is not False:
            by.setdefault(f["type_key"] or J.SANS_TYPE, []).append(f["cod_aff_form"])
    out, lec, larges, incertaines, petites, hesitantes, sans, tous, ouvertes, proches, zeros = {}, {}, [], [], [], [], [], [], [], [], {}
    for tk, cods in by.items():
        for f in J.stage2(con, dkey, mb, tk, None, serie=serie, only=cods, moyenne=moyenne)["formations"]:
            out[f["cod_aff_form"]] = f["zone"]
            if f["large"]:                                   # owner, 2026-11-19: « sécurité large » and the zone's rate
                larges.append(f["cod_aff_form"])
            if f["uncertain"]:                               # PR T4: the uncertain readings and the small cohorts, as stage 2 says
                incertaines.append(f["cod_aff_form"])
            if f.get("small_cohort"):
                petites.append(f["cod_aff_form"])
                if f.get("zero_publie"):                     # audit 8 eleventh pass: the published zero of a small cohort
                    zeros[f["cod_aff_form"]] = f["zero_publie"]
            if f.get("hesite"):                              # owner, 2026-12-16: « fiabilité faible »
                hesitantes.append(f["cod_aff_form"])
            # owner, 2026-12-27: under 5 points from the threshold that holds the zone (its own numbers, not journey's)
            # 28 December: or a « cible » / « ambitieux » whose bac's published rate changed band in one year (redteam_saut's own derivation)
            # sprint 12: only where the rate decides: the share of admits, read again, must allow the zone on the other side of the limit
            t, part = f["taux_zone"], f["spos"]["cdf_used"] if f.get("spos") else f.get("cdf")
            haut = part is not None and (part >= 0.5 or f["lec"]["spe"])
            if (t is not None and part is not None
                    and ((f["zone"] == "ambitieux" and 25 < t < 30 and part >= 0.15) or (f["zone"] == "cible" and (30 <= t < 35 or (65 < t < 70 and haut))))) \
                    or (f["cod_aff_form"] in sauts and f["zone"] in ("cible", "ambitieux")):
                proches.append(f["cod_aff_form"])
            # owner, 2026-12-24: no zone although the bac had enough candidates and admits = a figure the ministry does not publish
            if f["zone"] == "indetermine" and not f["rate_fragile"] and not (serie == "bg" and f["rare_for_serie"]):
                sans.append(f["cod_aff_form"])
            if (f.get("taux_zone_source") or {}).get("source") == "tous":      # audit 11, PR 1: read on the 2026 rate of all candidates
                tous.append(f["cod_aff_form"])
            # owner, 2026-12-26: « Accès très ouvert » in the student's own secteur, where the zone says less than that
            if f["lec"]["ouv"] and f["zone"] in ("cible", "ambitieux", "hors_profil"):
                ouvertes.append(f["cod_aff_form"])
            lec[f["cod_aff_form"]] = {"zone": f["zone"], "uncertain": f["uncertain"], "large": f["large"], "hesite": f["hesite"],
                                      "taux_acces_ens": f["taux_acces_ens"], "taux_zone": f["taux_zone"], "lec": f["lec"]}
    return {"zones": out, "larges": sorted(larges), "incertaines": sorted(incertaines), "petites": sorted(petites), "hesitantes": sorted(hesitantes), "sans_chiffres": sorted(sans), "tous": sorted(tous), "ouvertes": sorted(ouvertes), "proches": sorted(proches), "zeros": zeros, "lectures": lec}


@check("VT2 the zones read in one query = the zones read type by type (4 profiles, every diploma), and diplome=* = their union")
def vt2(c: Ctx):
    bad, n = [], 0
    con = c.con()
    try:
        dips = [d["label"] for d in CA.facets(con)["diplomes"]]
        profiles = PROFILES if c.real else PROFILES
        for dkey, mb, serie, moy in profiles:
            union = {}
            for d in dips:
                got = CA.zones(con, d, None, dkey, mb, serie, moy, lecture=True)
                ref = zones_reference(con, d, dkey, mb, serie, moy)
                n += len(ref["zones"])
                if json.dumps(got, sort_keys=True) != json.dumps(ref, sort_keys=True):
                    bad.append((serie, mb, d))
                union.update(got["lectures"])
            alls = CA.zones(con, CA.TOUS, None, dkey, mb, serie, moy, lecture=True)
            if json.dumps(alls["lectures"], sort_keys=True) != json.dumps(union, sort_keys=True):
                bad.append((serie, mb, "*"))
    finally:
        con.close()
    return not bad, f"{n} zones compared; problems {bad[:4]}"


# ------------------------------------------------------------------ VT3
@check("VT3 serving: built once, gzip without timestamp, one ETag per content, 304, Vary, public cache, plain JSON too, under budget")
def vt3(c: Ctx):
    bad, sizes = [], {}
    with client(c.db) as (cl, api):
        for partie in ("base", "details"):
            url = "/api/carte/couche" + ("" if partie == "base" else "?partie=details")
            a = cl.get(url, headers={"accept-encoding": "gzip"})
            b = cl.get(url, headers={"accept-encoding": "gzip"})
            raw = cl.get(url, headers={"accept-encoding": "identity"})
            built = CA.couche(api._con().cursor(), ADM.mark, partie)
            sizes[partie] = len(built["gzip"]) // 1024
            if a.headers.get("etag") != b.headers.get("etag") or a.headers.get("etag") != built["etag"]:
                bad.append((partie, "etag"))
            if built["gzip"][4:8] != b"\x00\x00\x00\x00" or gzip.decompress(built["gzip"]) != built["json"]:
                bad.append((partie, "gzip timestamp or content"))
            if raw.headers.get("content-encoding") or json.loads(raw.content) != a.json():
                bad.append((partie, "plain JSON"))
            if "accept-encoding" not in (a.headers.get("vary") or "").lower():
                bad.append((partie, "vary"))
            if a.headers.get("cache-control") != CACHE.PUBLIC:
                bad.append((partie, "cache", a.headers.get("cache-control")))
            nm = cl.get(url, headers={"if-none-match": a.headers.get("etag")})
            if nm.status_code != 304 or nm.content or nm.headers.get("cache-control") != CACHE.PUBLIC:
                bad.append((partie, "304", nm.status_code, nm.headers.get("cache-control")))
            if c.real and sizes[partie] > BUDGET_KB[partie]:
                bad.append((partie, "over budget", sizes[partie]))
        if cl.get("/api/carte/couche?partie=autre").status_code != 422:
            bad.append("unknown part accepted")
        if CA.couche(api._con().cursor(), ADM.mark) is not CA.couche(api._con().cursor(), ADM.mark):
            bad.append("built again for the same warehouse")
        # audit 10, PR 9 (Codex): the empty early answer never outlives the zones it asks for, nor makes every visit a reading
        z = "/api/carte/zones?diplome=" + quote(CA.TOUS) + "&serie=bt&mention_bac=b&lecture="
        early, zones = cl.get(z + "prete"), cl.get(z + "colonnes")
        if (early.status_code, early.json(), early.headers.get("cache-control")) != (200, {}, "public, max-age=300, s-maxage=300"):
            bad.append(("the early answer", early.status_code, early.headers.get("cache-control")))
        if zones.status_code != 200 or not zones.json() or zones.headers.get("cache-control") != CACHE.PUBLIC:
            bad.append(("the zones beside it", zones.status_code, zones.headers.get("cache-control")))
        if cl.get(z + "prete&moyenne=14").headers.get("cache-control") != CACHE.NO_STORE:
            bad.append("an early answer with an average is kept")
    if CACHE.header("GET", "/api/carte/couche", None, 304, "v") != CACHE.PUBLIC:
        bad.append("a 304 loses the policy")
    return not bad, f"compressed KB {sizes}; problems {bad}"


# ------------------------------------------------------------------ VT4
@check("VT4 the page: one layer + one details request, ONE zones request when nothing is ticked, never /api/carte/formations; rates wait, never forever")
def vt4(c: Ctx):
    view = c.js[c.js.index("async function viewCarte("): c.js.index("\n// ---- lot 2 (Claude design guidelines)")]
    need = {
        "one layer answer": view.count('api("/api/carte/couche")') == 1 and 'cached("couche", ' in view,
        "asked before the types": view.index('loadCouche().catch(() => {});') < view.index('const FAC = await api("/api/carte");'),
        # 2026-12-27: asked after /api/carte, Leaflet waited for a cold server and the list with it
        "the map waits for the library's sheet too": "function carteLeaflet() {\n  if (carteUI.leafletP) return carteUI.leafletP;" in c.js,
        "the map library asked before the types": "\n  carteLeaflet().catch(() => {});\n" in view[:view.index('const FAC = await api("/api/carte");')],
        "one details answer": view.count('api("/api/carte/couche?partie=details")') == 1,
        "no per-diploma layer": not re.search(r"""api\(\s*[`'"]/api/carte/formations""", c.js),
        "zones: all at once when nothing is ticked": "Promise.all(tous ? [loadZ(CARTE_TOUS)] : dips.map(loadZ))" in view,
        "CARTE_TOUS = carte.TOUS": f'const CARTE_TOUS = "{CA.TOUS}";' in c.js,
        "detail keys = carte.DETAIL_KEYS": f'const CARTE_DETAIL_KEYS = {json.dumps(list(CA.DETAIL_KEYS))};'.replace('","', '", "') in c.js
                                           and tuple(CA.DETAIL_KEYS) == DETAIL,
        # audit PR 8: the drawn rows ARE the layer's rows (carteMerge writes on them), which coucheDetailsParts fills
        "details merged into the drawn rows": "neutral.forEach((f) => { f.zone = ok" in fn_src(c.js, "carteMerge") and "return neutral;" in fn_src(c.js, "carteMerge")
                                              and "if (f) Object.assign(f, x);" in fn_src(c.js, "coucheDetailsParts")
                                              and "let rows = carteMerge(tous ? C.rows : C.rows.filter((f) => keep.has(f.diplome)), null, ok);" in view,
        "a failed details answer clears the wait": 'rows.forEach((f) => { if (f.bacs === undefined) { f.bacs = null; f.bacsKo = true; } if (f.reo === undefined) f.reo = false; });' in view,
        "rates wait while details come": "if (f.bacs === undefined && f.stats !== false) return" in fn_src(c.js, "carteBacs")
                                         and "chargement…" in fn_src(c.js, "carteBacs"),
    }
    # the list, the map and the filters read no detail key (they are drawn before the details come)
    for fn in ("carteFilter", "JURY_KEYS", "JURY_LEVELS", "juryMeta", "juryLevel", "juryGroups", "juryCuts", "carteHas", "carteSortName", "carteMarker"):
        src = fn_src(c.js, fn)
        if any(re.search(rf"\.{k}\b", src) for k in DETAIL):
            need[f"{fn} reads a detail key"] = False
    bad = [k for k, v in need.items() if not v]
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ VT5
@check("VT5 the memoised calling-group reading = the plain one for every label x series x doublette; the memoised fold = the plain fold")
def vt5(c: Ctx):
    con = c.con()
    try:
        labels = [r[0] for r in con.execute("""SELECT DISTINCT x FROM (SELECT lib_grp1 x FROM core.formation_year UNION
            SELECT lib_grp2 FROM core.formation_year UNION SELECT lib_grp3 FROM core.formation_year) WHERE x IS NOT NULL""").fetchall()]
    finally:
        con.close()
    labels += ["Bacheliers généraux spécialité Maths + une spécialité non scientifique", "spécialité Maths ou NSI", "Toutes les filles"]
    plain = J._group_applies.__wrapped__
    spes = [None, ("MATHS", "SES"), ("PC", "SVT"), ("HLP", "SES"), ("MATHS", "NSI")]
    bad, n = [], 0
    for lab in labels:
        for serie in J.SERIES:
            for spe in spes:
                for sex in (None, "F"):
                    n += 1
                    if J.group_applies(lab, list(spe) if spe else None, sex, serie) != plain(lab, spe, sex, serie):
                        bad.append((lab[:40], serie, spe, sex))
    fold_bad = [lab for lab in labels if J._fold(lab) != J._fold.__wrapped__(lab)]
    return not bad and not fold_bad, f"{len(labels)} labels, {n} readings; differing {bad[:3]}; fold {fold_bad[:2]}"


# ------------------------------------------------------------------ VT6
@check("VT6 browser: a mid-range phone on slow 4G gets the map's list and zones within budget, few map requests, no JS error")
def vt6(c: Ctx):
    if not (c.browser or c.real):
        return True, "skipped (--browser)"
    import socket
    import time
    node = shutil.which("node")
    if not node:
        return True, "node not installed"
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    tmp = tempfile.mkdtemp()
    env = {**os.environ, "SUPTRACKER_DB": str(c.db), "SUPTRACKER_ANALYTICS_DIR": tmp}
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        import urllib.request
        for u in ("/api/carte/couche", "/api/carte/couche?partie=details"):      # the layer is built at the first request
            urllib.request.urlopen(f"http://127.0.0.1:{port}{u}", timeout=120).read()
        with duckdb.connect(str(c.db), read_only=True) as con:
            cod = con.execute("SELECT cod_aff_form FROM core.formation_year ORDER BY session DESC, cod_aff_form LIMIT 1").fetchone()[0]
        script = Path(tmp, "vt6.js")
        with duckdb.connect(str(c.db), read_only=True) as con:
            ids = [r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY cod_aff_form LIMIT 4").fetchall()]
        job = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/metiers", timeout=120).read())["rows"]
        job = next((r[0] for r in job if r[1].lower().startswith("infirmier")), job[0][0])        # a job with diplomas
        script.write_text(PHONE_JS.replace("__BASE__", f"http://127.0.0.1:{port}").replace("__COD__", str(cod)).replace("__IDS__", json.dumps(ids))
                          .replace("__JOB__", str(job)))
        r = subprocess.run([node, str(script)], capture_output=True, text=True, timeout=600)
        out = (r.stdout or "").strip().splitlines()
        res = json.loads(out[-1]) if out and out[-1].startswith("{") else {"errors": [r.stderr[-300:]]}
    finally:
        srv.terminate()
    over = [k for k, v in PHONE_BUDGET_MS.items() if res.get(k) is None or res[k] > v]
    ok = (not over and not res.get("errors") and res.get("map_requests", 99) <= 5 and res.get("absentes_requests", 99) <= 1
          and res.get("voeux_requests") == 1)
    return ok, (f"phone ms {({k: res.get(k) for k in PHONE_BUDGET_MS})} (budget {PHONE_BUDGET_MS}); map requests {res.get('map_requests')} "
                f"(+ absentes {res.get('absentes_requests')}); "
                f"Mes vœux requests {res.get('voeux_requests')}; errors {res.get('errors')}")


PHONE_JS = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const b = await chromium.launch(); const errors = []; const out = {};
  const page = async (profile) => {
    const ctx = await b.newContext({ ...devices['Pixel 5'] });
    if (profile) await ctx.addInitScript(() => localStorage.setItem("profile", JSON.stringify({ serie: "bg", spe1: "MATHS", spe2: "SES", mention: "ab", statut: "terminale" })));
    // audit 10, PR 9: a student who gave the average (every reading ingredient is sent), first to ask for this pair: missed the budget
    // in 3 runs of 3 while this test, without an average, stayed green
    if (profile === 'moyenne') await ctx.addInitScript(() => localStorage.setItem("profile", JSON.stringify({ serie: "bg", spe1: "SVT", spe2: "HGGSP", mention: "b", moyenne: 14.2, statut: "terminale" })));
    const p = await ctx.newPage(); const cdp = await ctx.newCDPSession(p);
    await cdp.send('Network.enable');
    await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 150, downloadThroughput: 1.6e6 / 8, uploadThroughput: 750e3 / 8 });
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
    p.on('pageerror', (e) => errors.push(e.message));
    return { ctx, p };
  };
  let { ctx, p } = await page(true);
  // the list of formations absent from the latest map (lot 1 PR 12, no parameter, public cache) is counted apart: once at most
  let mapReq = 0, absReq = 0; p.on('request', (r) => { if (/\/api\/carte\/absentes/.test(r.url())) absReq++; else if (/\/api\/carte/.test(r.url())) mapReq++; });
  let t0 = Date.now();
  await p.goto('__BASE__/#/carte');
  await p.waitForFunction(() => document.querySelector('#carte-items [data-pick]'), null, { timeout: 60000 }).catch(() => {});
  out.list = Date.now() - t0;
  await p.waitForFunction(() => { const l = document.getElementById('carte-legend'); return l && !/chargement/.test(l.textContent) && /\d/.test(l.textContent); }, null, { timeout: 60000 }).catch(() => {});
  out.zones = Date.now() - t0;
  await p.waitForTimeout(3000);
  out.map_requests = mapReq; out.absentes_requests = absReq;
  // sprint Vitesse: a keyword, then a ticked filter, each until the list has changed (the page must answer at once)
  const first = () => p.$eval('#carte-items [data-pick]', (e) => e.getAttribute('data-pick')).catch(() => null);
  let f0 = await first(); t0 = Date.now();
  await p.fill('#cs-q', 'droit'); await p.$eval('#cs-form', (f) => f.requestSubmit());
  await p.waitForFunction((f) => { const e = document.querySelector('#carte-items [data-pick]'); return e && e.getAttribute('data-pick') !== f; }, f0, { timeout: 60000 }).catch(() => {});
  out.keyword = Date.now() - t0;
  await p.waitForTimeout(1500);
  t0 = Date.now();
  // audit 8 eighth pass: on a phone the filter bar is drawn when « Filtrer » is opened; the opening counts in the filter's time
  await p.evaluate(() => { const f = document.getElementById('dd-fold'); if (f && !f.open) f.querySelector('summary').click(); });
  await p.waitForSelector('#cfilters details.dd input[data-g]', { state: 'attached', timeout: 10000 }).catch(() => {});
  await p.evaluate(() => { const b = document.querySelectorAll('#cfilters details.dd input[data-g]'); b[b.length - 1].click(); });
  await p.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
  out.filter = Date.now() - t0;
  await ctx.close();
  ({ ctx, p } = await page('moyenne'));
  t0 = Date.now();
  await p.goto('__BASE__/#/carte');
  await p.waitForFunction(() => document.querySelector('#carte-items [data-pick]'), null, { timeout: 60000 }).catch(() => {});
  out.liste_moyenne = Date.now() - t0;
  await p.waitForFunction(() => { const l = document.getElementById('carte-legend'); return l && !/chargement/.test(l.textContent) && /\d/.test(l.textContent); }, null, { timeout: 60000 }).catch(() => {});
  out.zones_moyenne = Date.now() - t0;
  await ctx.close();
  // the same student once the server knows the profile: the zones answer at once and share the line with the list
  ({ ctx, p } = await page('moyenne'));
  t0 = Date.now();
  await p.goto('__BASE__/#/carte');
  await p.waitForFunction(() => document.querySelector('#carte-items [data-pick]'), null, { timeout: 60000 }).catch(() => {});
  out.liste_moyenne_chaud = Date.now() - t0;
  await ctx.close();
  // Mes vœux reads the profile bar's own answer: one request for the list
  ({ ctx, p } = await page(true));
  await ctx.addInitScript((ids) => localStorage.setItem("voeux", JSON.stringify(ids)), __IDS__);
  // Mes vœux is a POST to the bare path since PR 1.2
  let vx = 0; p.on('request', (r) => { if (/\/api\/voeux(\?|$)/.test(r.url())) vx++; });
  await p.goto('__BASE__/#/voeux');
  await p.waitForSelector('#view h1', { timeout: 60000 }).catch(() => {});
  await p.waitForTimeout(4000);
  out.voeux_requests = vx;
  await ctx.close();
  // « Où je me situe » with a profile: the table of filières
  ({ ctx, p } = await page(true));
  t0 = Date.now();
  await p.goto('__BASE__/#/parcours');
  await p.waitForSelector('#view [data-type]', { timeout: 60000 }).catch(() => {});
  out.parcours = Date.now() - t0;
  await ctx.close();
  // the jobs: the catalogue searched in the browser, then a job page opened from a link
  ({ ctx, p } = await page(false));
  await p.goto('__BASE__/#/metiers');
  await p.waitForSelector('#mq', { timeout: 60000 }).catch(() => {});
  t0 = Date.now();
  await p.fill('#mq', 'infirm');
  await p.waitForFunction(() => document.querySelectorAll('#mres a').length > 0, null, { timeout: 60000 }).catch(() => {});
  out.metiers_results = Date.now() - t0;
  await ctx.close();
  ({ ctx, p } = await page(false));
  t0 = Date.now();
  await p.goto('__BASE__/metier/__JOB__');
  await p.waitForSelector('#view details.dip', { timeout: 60000 }).catch(() => {});
  out.metier = Date.now() - t0;
  await ctx.close();
  for (const [k, u] of [['home', '/'], ['formation', '/formation/__COD__']]) {
    ({ ctx, p } = await page(false));
    t0 = Date.now();
    await p.goto('__BASE__' + u);
    await p.waitForSelector('#view h1', { timeout: 60000 }).catch(() => {});
    out[k] = Date.now() - t0;
    await ctx.close();
  }
  out.errors = errors;
  console.log(JSON.stringify(out)); await b.close();
})();
"""


# ------------------------------------------------------------------ VT9
def js_top(js: str, name: str) -> str:
    from redteam_filtres import top
    return top(js, name)


FACET_PARTS = ("fiOptions", "filtreBand", "CARTE_R3", "JURY_KEYS", "JURY_LEVELS", "juryMeta", "juryLevel", "juryGroups", "juryCuts", "CARTE_FGROUPS", "carteFolded", "carteHas", "carteText", "carteOfferMatch", "carteCommon",
               "carteFilter", "carteFacets", "autresLieux", "lieuTient", "carteKm", "carteInLieu", "foldText", "haversineKm", "carteSorte", "carteSortName", "FR_COLL",
               "carteNameRank")
FACET_PROG = r"""
const CARTE_ZONES = ['securite', 'cible', 'ambitieux'];
const META = { filtres: JSON.parse(process.env.VOCAB) };
__PARTS__
const { rows, cases, names, kept } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = { facets: [], sorted: null, collator: null, text: null };
for (const [F, kw, opts] of cases) {
  const k = kw ? { codes: new Set(kw.codes), words: kw.words, terms: kw.words.map((w) => [w]), app: false } : null;
  const fac = carteFacets(rows, F, k, opts), one = {}, ref = {};
  for (const g in opts) for (const o of opts[g]) {
    one[g + ':' + o] = fac[g].get(o);
    ref[g + ':' + o] = carteFilter(rows, F, g, k).filter((f) => carteHas(f, g, o)).length;
  }
  out.facets.push([one, ref]);
}
// the name rank: C.rows in one order, the list in another (equal names keep the LIST's order, as the collator's sort does)
const C = { rows: names.map((n) => ({ etablissement: n })) }, rank = carteNameRank(C);
const list = kept.map((n, i) => ({ etablissement: n, i }));
out.sorted = list.slice().sort((a, b) => rank.get(carteSortName(a)) - rank.get(carteSortName(b))).map((x) => x.i);
out.collator = list.slice().sort((a, b) => carteSortName(a).localeCompare(carteSortName(b), "fr")).map((x) => x.i);
// the folded-name cache follows a changed name
const f = { cod_aff_form: "T1", etablissement: "Lycée Été", formation: "BTS", ville: "Évry" };
const t1 = carteText(f); f.ville = "Saint-Étienne"; const t2 = carteText(f);
// audit PR 4: punctuation folded as the engine does (« Saint-Étienne » -> « saint etienne »)
const fold2 = (x) => foldText(x).replace(/[^a-z0-9]+/g, " ");
out.text = [t1 === fold2("Lycée Été BTS Évry"), t2 === fold2("Lycée Été BTS Saint-Étienne")];
// owner, 2026-12-18: an offer's match is kept per keyword and per folded name: equal to the plain reading for two keywords that
// share names, the same name under two codes, and a name that changes between two counts
const plain = (g, kw) => kw.terms.every((alts) => alts.some((a) => ` ${fold2(`${g.etablissement} ${g.formation} ${g.ville}`)} `.includes(a)));
const offers = [{ cod_aff_form: "O1", etablissement: "CFA du Droit", formation: "BTS", ville: "Lyon" },
  { cod_aff_form: "O2", etablissement: "CFA du Droit", formation: "BTS", ville: "Lyon" },
  { cod_aff_form: "O3", etablissement: "CFA Santé", formation: "BTS SIO", ville: "Évry" }];
const kws = [{ terms: [[" sio "]], app: false }, { terms: [["droit"]], app: false }, { terms: [["sante", "droit"], ["bts"]], app: false }];
out.memo = [];
for (let r = 0; r < 2; r++) for (const kw of kws) for (const g of offers) out.memo.push(carteOfferMatch(g, kw) === plain(g, kw));
offers[0].ville = "Siouville"; offers[2].etablissement = "CFA Droit";
for (const kw of kws) for (const g of offers) out.memo.push(carteOfferMatch(g, kw) === plain(g, kw));
out.memo.push(carteOfferMatch(offers[0], { terms: [], app: true }) === true);
process.stdout.write(JSON.stringify(out));
"""


@check("VT9 the page: one-pass counts = per-option filtering, name rank = French collator, folded names follow changes, requests in parallel")
def vt9(c: Ctx):
    from suptracker import filtres as FI0
    bad = []
    view = c.js[c.js.index("async function viewCarte("): c.js.index("\n// ---- lot 2 (Claude design guidelines)")]
    panel = view[view.index("function panel() {"): view.index("function figures(list)")]
    wiring = {
        "the panel counts in one pass": "const facets = carteFacets(base, Fz(), kw, facetOpts);" in panel and "facets[gr].get(o)" in panel
                                        and "carteFilter(base, F, gr" not in panel,
        # audit 8 tenth pass: the light zones beside the layer; the heavy ones (an average: every formation's reading
        # ingredients) after it, never sharing the phone's line with it; audit 10, PR 9: the server is told to read them at once
        "the server reads an average's zones at once": "else if (rienCoche) fetch(`/api/carte/zones?" in view and "&lecture=prete`).catch(() => null);" in view,
        "zones beside the layer": "const zonesP = avg ? coucheP.then(askZ, askZ) : askZ();" in view
                                  and "coucheP.then(() => Promise.all(" not in view,
        "details after the zones with a profile": "(ok ? zonesP.catch(() => null) : Promise.resolve()).then(() => loadDetails(C))" in view,
        # 2026-12-08: the badges (131 KB) shared the phone's slow line with the layer and the list went past 9 s: asked after it,
        # never awaited before the first draw, the cards redrawn when they come and a kept robustesse filter applied again
        "badges after the list, never awaited": "recoP" not in view and "await recoLoad" not in view
                                                and "const [C] = await Promise.all([coucheP, carteLeaflet().catch(() => null), absLoad()]);" in view
                                                and "if (!RECO) recoLoad().then(async (R) => {" in view
                                                and view.index("if (!RECO) recoLoad().then(async (R) => {") > view.index("\n  panel();\n  draw();\n"),
        "the cards redrawn when the badges come": '!== "carte") return;\n    drawCards();\n  });' in view,      # v62: no robustesse filter to apply again
        "bounds read once per draw": "vb = carteUI.map && carteUI.map.getBounds();" in view and "getBounds().contains" not in view,
        "the sort by rank": "|| byName(a, b));" in view and "const rank = carteNameRank(C)" in view,
    }
    bad += [k for k, v in wiring.items() if not v]
    # rows: the real layer (base) with crafted zones, plus crafted rows every warehouse may lack
    with client(c.db) as (cl, _):
        base = cl.get("/api/carte/couche").json()
    rows = [CA.dec(r, base["kinds"], base["strings"], top=True) for r in base["rows"]]
    rows = rows[:4000] if not c.real else rows
    for i, f in enumerate(rows):
        f["zone"] = ["securite", "cible", "ambitieux", None, "hors_profil"][i % 5]
    rows += [{"cod_aff_form": f"X{i}", "etablissement": e, "formation": "BTS Bâtiment", "ville": "Évry", "stats": False, "apprentissage": True,
              "initiale": False, "statut": "prive_app", "academie": "Versailles", "lat": 48.63, "lon": 2.44, "capa_fin": None, "acc_pc": None,
              "taux_acces_ens": None} for i, e in enumerate(["CFA du Bâtiment", "Lycée Été"])]
    acad = next((f["academie"] for f in rows if f.get("academie")), "")
    region = next((f["region"] for f in rows if f.get("region")), "")
    town = next((f for f in rows if f.get("lat") is not None), None)
    vocab = FI0.vocab()
    opts = {"statut": ["public", "contrat", "prive_app", "prive"], "acad": sorted({f["academie"] for f in rows if f.get("academie")}),
            "app": ["non", "oui"], "internat": ["mixte", "filles", "garcons"], "amenag": ["presentiel", "partielle", "totale", "sport", "art"],
            "select": ["oui", "non"], "zones": ["securite", "confirmer", "cible", "ambitieux", "hors_profil", "rare", "apprentissage", "sans"],
            **{g: [o["key"] for o in vocab[g]] for g in ("capacite", "complementaire", "taux")}}
    cod = [f["cod_aff_form"] for f in rows[:300:7]]
    cases = [({"statut": ["public", "contrat", "prive_app"]}, None),
             ({"statut": ["public"], "internat": ["mixte"], "zones": ["securite", "cible"]}, None),
             ({"statut": ["public", "contrat"], "acad": [acad], "capacite": [vocab["capacite"][1]["key"]], "taux": [vocab["taux"][0]["key"]]}, None),
             ({"select": ["oui"], "complementaire": ["oui"], "app": ["non"], "lieu": {"t": "region", "v": region}}, None),
             ({"statut": ["public", "contrat", "prive_app", "prive"], "amenag": ["sport", "partielle"]}, {"codes": cod, "words": ["batiment"]}),
             ({"zones": ["ambitieux"], "autour": {"lat": town["lat"], "lon": town["lon"], "km": 60}} if town else {}, {"codes": cod, "words": []}),
             ({"statut": ["prive_app"]}, {"codes": [], "words": ["lycee", "ete"]})]
    cases = [[F, kw, opts] for F, kw in cases]
    names = ["Été", "Ete", "(CFA b)", "Alpha", "alpha", "éte", "éte", "« Zeta »", "Œuvre", "oeuvre", "Zeta"] \
        + sorted({str(f.get("etablissement") or "") for f in rows})[:3000]
    kept = list(reversed(names))                        # another order than the layer's: equal names keep the list's order
    exe = shutil.which("node")
    if not exe:
        return not bad, f"node not installed; wiring problems {bad}"
    prog = FACET_PROG.replace("__PARTS__", "\n".join(js_top(c.js, n) for n in FACET_PARTS))
    r = nodefile.run([exe, "-e", prog], input=json.dumps({"rows": rows, "cases": cases, "names": names, "kept": kept}, default=str),
                       capture_output=True, text=True, timeout=300, env={**os.environ, "VOCAB": json.dumps(vocab)})
    if r.returncode:
        return False, "node: " + r.stderr[-400:]
    out = json.loads(r.stdout)
    diff = [(i, [k for k in one if one[k] != ref[k]][:3]) for i, (one, ref) in enumerate(out["facets"]) if one != ref]
    if diff:
        bad.append(("counts differ", diff[:3]))
    if not any(any(v for v in one.values()) for one, _ in out["facets"]):
        bad.append("no count at all (vacuous)")
    if out["sorted"] != out["collator"]:
        bad.append("name rank order differs from the collator")
    if out["text"] != [True, True]:
        bad.append(("folded-name cache", out["text"]))
    if not out.get("memo") or not all(out["memo"]):
        bad.append(("offer match kept per keyword and name", out.get("memo")))
    n = sum(len(one) for one, _ in out["facets"])
    return not bad, f"{len(cases)} filter states x {len(opts)} groups ({n} counts) on {len(rows)} rows; {len(names)} names sorted; problems {bad[:4]}"


# ------------------------------------------------------------------ VT10
@check("VT10 server: brotli bodies stored at build = the JSON served; br only when accepted, own ETag, 304s; gzip and plain otherwise; reconnaissance deterministic")
def vt10(c: Ctx):
    from suptracker import precomp as PC
    bad, seen = [], {}
    try:
        import brotli
    except ImportError:
        brotli = None
    with client(c.db) as (cl, api):
        PC._LOOKUP.clear()
        api._RECO.clear()
        for u in ("/api/carte/couche", "/api/carte/couche?partie=details", "/api/reconnaissance"):
            plain = cl.get(u, headers={"Accept-Encoding": "identity"})
            g = cl.get(u, headers={"Accept-Encoding": "gzip"})
            b = cl.get(u, headers={"Accept-Encoding": "gzip, deflate, br"})
            nob = cl.get(u, headers={"Accept-Encoding": "gzip, br;q=0"})
            if plain.headers.get("content-encoding") or "accept-encoding" not in (plain.headers.get("vary") or "").lower():
                bad.append((u, "plain answer encoded or no Vary"))
            if g.headers.get("content-encoding") != "gzip" or g.content != plain.content:      # httpx gunzips
                bad.append((u, "gzip variant"))
            if nob.headers.get("content-encoding") == "br":
                bad.append((u, "br sent although refused (q=0)"))
            enc = b.headers.get("content-encoding")
            seen[u] = enc
            if enc == "br":
                if b.content != plain.content:               # httpx decodes br (brotli installed: it was, to build the body)
                    bad.append((u, "the br body is not the served JSON"))
                if not b.headers.get("etag", "").endswith('-br"') or b.headers.get("etag") == g.headers.get("etag"):
                    bad.append((u, "br shares the gzip ETag"))
            elif enc != "gzip":
                bad.append((u, f"br request answered with {enc}"))
            for r in (g, b):
                e = r.headers.get("etag")
                n = cl.get(u, headers={"Accept-Encoding": r.request.headers.get("accept-encoding", ""), "If-None-Match": e or "x"})
                if n.status_code != 304 or "accept-encoding" not in (n.headers.get("vary") or "").lower():
                    bad.append((u, "no 304 for its own ETag", e))
        # what the build stored: every body decodes to the JSON the server builds today
        con = c.con()
        try:
            stored = PC.bodies(con)
            found = {k: PC.lookup(con, v) for k, v in stored.items()}
        finally:
            con.close()
    if brotli is not None:
        for k, br in found.items():
            if br is not None and brotli.decompress(br) != stored[k]:
                bad.append((k, "stored body decodes to other bytes"))
        # sprint FV, PR A (2026-11-30): on the COMMITTED warehouse too. A code change that alters the layer's JSON after the last
        # data build leaves no stored body for it: the server falls back to gzip (705 instead of ~460 KiB for the base layer)
        # and the phone's list took 2.4 s more (VT6 8.2 -> 10.6 s, caught by the pull request's browser job). Run the data
        # workflow on the branch after any change to what the layer, its details or /api/reconnaissance print.
        if not all(v is not None for v in found.values()):
            bad.append(("no brotli body stored for today's JSON (run the data workflow on the branch)" if c.real
                        else "the synthetic build stored no brotli body", {k: v is not None for k, v in found.items()}))
        if not c.real and any(v != "br" for v in seen.values()):
            bad.append(("br not served on the synthetic warehouse", seen))
    # sorted keys: the same bytes whatever the order the SQL rows came in
    if PC.json_bytes({"b": {"y": 1, "x": 2}, "a": 0}, sort_keys=True) != b'{"a":0,"b":{"x":2,"y":1}}':
        bad.append("reconnaissance keys not sorted")
    # and in two processes with different hash seeds
    prog = ("import sys,duckdb,hashlib; sys.path.insert(0, %r); from suptracker import precomp as PC; "
            "con=duckdb.connect(%r, read_only=True); print(hashlib.sha256(PC.json_bytes(PC.reconnaissance_payload(con), sort_keys=True)).hexdigest())") % (str(ROOT), str(c.db))
    dig = {subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True, timeout=300,
                          env={**os.environ, "PYTHONHASHSEED": seed}).stdout.strip() for seed in ("1", "2")}
    if len(dig) != 1 or "" in dig:
        bad.append(("reconnaissance bytes differ between processes", len(dig)))
    stored_n = sum(v is not None for v in found.values())
    return not bad, f"encodings served to a br browser {seen}; stored bodies {stored_n}/3{'' if brotli else ' (brotli not installed)'}; problems {bad[:4]}"


# ------------------------------------------------------------------ VT11
@check("VT11 Mes vœux and the guide read the profile bar's request (one query, never twice); a failed one is asked again")
def vt11(c: Ctx):
    js = c.js
    need = {
        "the bar keeps its request": "(this.req = api(`/api/voeux?${k}`)).then(" in js,
        "a failure is asked again": ".catch(() => { if (this.key === k) { this.req = null; this.data = { error: true }; this.render(); } });" in js,
        "Mes vœux reads it": "const req = profileBar.key === qs.toString() && profileBar.req ? profileBar.req : api(`/api/voeux?${qs}`);" in js
                             and "try { d = voeuxLocal(await req, prof); }" in js,
        "the guide reads it": "await (profileBar.key === k && profileBar.req ? profileBar.req : api(`/api/voeux?${k}`))" in js,
        "the bar's query is Mes vœux's query": js.count("vxQuery(ids, prof)") >= 3,
    }
    bad = [k for k, v in need.items() if not v]
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ VT14 (audit 10, PR 9)
@check("VT14 the ingredients in columns: the page's decoder gives the plain answer back, value for value, in half the bytes at most")
def vt14(c: Ctx):
    import gzip
    bad, sizes = [], []
    con = c.con()
    try:
        cas = [CA.zones(con, CA.TOUS, None, dkey, mb, serie, None, lecture=True) for dkey, mb, serie, _m in PROFILES]
    finally:
        con.close()
    cas.append(CA.zones_vide(True))
    plats = [json.loads(json.dumps(d)) for d in cas]
    cols = [json.loads(json.dumps(CA.colonnes(d))) for d in cas]
    node = shutil.which("node")
    if node:
        src = c.js[c.js.index("function lecturesDe(z) {"): c.js.index("function carteZonesLocal(z, p) {")]
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "c.json"
            f.write_text(json.dumps(cols))
            r = nodefile.run([node, "-e", src + "\nprocess.stdout.write(JSON.stringify(JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8')).map(lecturesDe)));", str(f)],
                             capture_output=True, text=True, timeout=120)
        if r.returncode:
            return False, r.stderr[-400:]
        for d, lu in zip(plats, json.loads(r.stdout)):
            want = {k: {a: x[a] for a in ("taux_acces_ens", "taux_zone", "lec")} for k, x in d["lectures"].items()}
            if lu["lectures"] != want:
                k = next((k for k in want if lu["lectures"].get(k) != want[k]), "?")
                bad.append(("decoded", k, lu["lectures"].get(k), want.get(k)))
            if (lu["petites"], lu["sans_chiffres"], lu["zeros"]) != (d["petites"], d["sans_chiffres"], d.get("zeros") or {}):
                bad.append("the lists that do not depend on the average")
    for d, k in zip(plats[:-1], cols):
        a, b = (len(gzip.compress(json.dumps(x, separators=(",", ":")).encode(), 6)) for x in (d, k))
        sizes.append((a, b))
        if c.real and b > 0.62 * a:
            bad.append(("not lighter", a, b))
    return not bad, f"{len(cas)} answers, gzip before / after {sizes}; problems {bad[:3]}"


# ------------------------------------------------------------------ VT7
@check("VT12 lighter zones: every formation's reading ingredients only with an average; a page's cards get theirs with their figures, the same")
def vt12(c: Ctx):
    """Sprint FV (2026-11-30): /api/carte/zones?lecture=true carried 3.5 MB (454 KB gzip) for all 14,000 formations; on slow 4G the
    zones came 9.5-11.7 s after the page opened (VT6, budget 11 s). Without an average the served zones are the zones: the page
    asks `lecture` only with one, and the cards' ingredients come page by page with /api/carte/chiffres (`mention_bac`)."""
    import random
    bad = []
    con = c.con()
    try:
        cods_all = None
        for dkey, mb, serie, _moy in PROFILES:
            full = CA.zones(con, CA.TOUS, None, dkey, mb, serie, None, lecture=True)
            light = CA.zones(con, CA.TOUS, None, dkey, mb, serie, None)
            if "lectures" in light or light["zones"] != full["zones"] or light["larges"] != full["larges"]:
                bad.append((serie, mb, "the light answer differs or carries the ingredients"))
            cods_all = sorted(full["lectures"])
            pick = random.Random(f"{serie}{mb}").sample(cods_all, min(CA.CHIFFRES_MAX, len(cods_all)))
            ch = CA.chiffres(con, pick, serie, dkey, mb)
            got = ch.get("lectures") or {}
            for k in pick:
                ref = full["lectures"].get(k)
                x = got.get(k)
                if not x or x["lec"] != ref["lec"] or x["taux_zone"] != ref["taux_zone"] or x["taux_acces_ens"] != ref["taux_acces_ens"]:
                    bad.append((serie, mb, k, "card ingredients differ"))
                    break
            if "lectures" in CA.chiffres(con, pick[:3], serie, dkey):
                bad.append((serie, mb, "ingredients sent without the band"))
            sub = CA.zones(con, CA.TOUS, None, dkey, mb, serie, None, lecture=True, codes=pick[:5])
            if sub["zones"] != {k: full["zones"][k] for k in pick[:5] if k in full["zones"]}:
                bad.append((serie, mb, "codes: not the same rows"))
        if c.real:
            raw_full = len(json.dumps(CA.zones(con, CA.TOUS, None, "MATHS|SES", "ab", "bg", None, lecture=True)))
            raw_light = len(json.dumps(CA.zones(con, CA.TOUS, None, "MATHS|SES", "ab", "bg", None)))
            if raw_light * 5 > raw_full:
                bad.append(("not lighter", raw_light, raw_full))
    finally:
        con.close()
    js = c.js
    i = js.find("const loadZ = (d) =>")
    loadz = js[i: js.find("\n", i)]
    fig = js[js.find("  function figures(list) {"): js.find("\n  }\n", js.find("  function figures(list) {"))]
    page = {
        "average decides": "const avg = ok && lectureOf(VP).g !== null;" in js,
        "ingredients only with an average": '${avg ? "&lecture=colonnes" : ""}' in loadz and "&lecture=colonnes`" not in loadz,
        "the columns read back": ".then(lecturesDe)" in loadz,
        "the band with the figures without an average": 'const band = avg ? "" : `&mention_bac=${encodeURIComponent(bandParam(VP))}`;' in fig
                                                         and "&${sq}${band}`" in fig,
        "the cards' ingredients kept": "Object.entries(r.lectures || {}).forEach(([c, x]) => { lec[c] = x.lec; });" in fig,
        # Codex (PR #140): kept across visits per profile and band, and asked again when a kept figure lacks them
        "ingredients kept across visits": "const lec = carteUI.lec;" in js and "const lecKey = `${sq}|${ok ? bandParam(VP) : \"\"}`;" in js,
        "a kept figure without ingredients asked again": "(!avg && lec[f.cod_aff_form] === undefined && ctx.chiffres.get(f.cod_aff_form) !== null && ctx.chiffres.get(f.cod_aff_form) !== false)" in fig,
        "asked once": "if (!avg) want.forEach((c) => { if (lec[c] === undefined) lec[c] = null; });" in fig,
    }
    bad += [k for k, v in page.items() if not v]
    return not bad, f"{len(PROFILES)} profiles; problems {bad[:4]}"


def _bounds_margins_ref(serie: str, c: dict):
    """The former _bounds_margins (generator sums), the reference VT13 compares the written-out one with."""
    if any(c.get(k) is None for k in J.BG_KEYS):
        return None
    others = [x for x in J.SERIES if x != serie]
    g, gm = c[f"acc_{serie}"], c[f"acc_{serie}_mention"]
    if not g or gm > g:
        return None
    p, om, u = g - gm, sum(c[f"acc_{x}_mention"] for x in others), c["acc_mention_non_renseignee"]
    ladder = J.MENTIONS[1:]
    no_mention_other = sum(c[f"acc_{x}"] for x in others) - om
    if (gm + om != sum(c[f"acc_{m}"] for m in ladder) or no_mention_other < 0
            or p + no_mention_other != c["acc_sansmention"] + u):
        return None
    return p, om, u, gm


def _bounds_upto_ref(m: tuple, mention: str, c: dict):
    p, om, u, gm = m
    ladder = J.MENTIONS[1:]
    upto = ladder[: ladder.index(mention) + 1] if mention != "sansmention" else ()
    a = sum(c[f"acc_{x}"] for x in upto)
    x_lo, x_hi = max(0, a - om), min(a, gm)
    if x_lo > x_hi:
        return None
    return max(0, p - u) + x_lo, p + x_hi


def _zones_via_layer(con, dkey, mb, serie, moy, lecture):
    """zones(TOUS) as it was read before 2026-12-18: the layer's own rows (stats ones), grouped by type."""
    by_dip = CA.once(CA._LAYER, CA._fingerprint(con), lambda: CA._layer(con))[0]
    items = [f for fs in by_dip.values() for f in fs]
    saved = CA._zone_types
    try:
        CA._zone_types = lambda _con: items
        CA._ZONE_TYPES.clear()
        return CA.zones(con, CA.TOUS, None, dkey, mb, serie, moy, lecture=lecture)
    finally:
        CA._zone_types = saved
        CA._ZONE_TYPES.clear()


@check("VT13 the zones of every diploma without the layer, without the towns, bounds written out: the same answer; asked early")
def vt13(c: Ctx):
    import random
    bad = []
    con = c.con()
    try:
        # the layer's SIES rows and their types, read without the layer
        by_dip = CA._layer(con)[0]
        lay = {(f["cod_aff_form"], f["type_key"]) for fs in by_dip.values() for f in fs if f.get("stats", True) is not False}
        fast = CA._zone_types(con)
        if {(f["cod_aff_form"], f["type_key"]) for f in fast} != lay or any(f.get("stats") is not True for f in fast):
            bad.append(("_zone_types differs from the layer's stats rows", len(fast), len(lay)))
        # a crafted warehouse: an untyped formation stays (type None), a formation of two types gives two rows, an older
        # campaign is not read (the synthetic fixture types every formation: the untyped case is written here)
        mem = duckdb.connect()
        mem.execute("CREATE SCHEMA core")
        mem.execute("CREATE TABLE core.formation_year (cod_aff_form VARCHAR, session INTEGER)")
        mem.execute("INSERT INTO core.formation_year VALUES ('A', 2025), ('B', 2025), ('C', 2025), ('D', 2024)")
        mem.execute("CREATE TABLE core.taxonomy_link (cod_aff_form VARCHAR, session INTEGER, rule_id INTEGER)")
        mem.execute("INSERT INTO core.taxonomy_link VALUES ('A', 2025, 1), ('C', 2025, 1), ('C', 2025, 2), ('D', 2024, 1)")
        mem.execute("CREATE TABLE core.taxonomy_rule (rule_id INTEGER, spe_type_key VARCHAR)")
        mem.execute("INSERT INTO core.taxonomy_rule VALUES (1, 'bts'), (2, 'but')")
        want = [("A", "bts"), ("B", None), ("C", "bts"), ("C", "but")]
        got_c = [(x["cod_aff_form"], x["type_key"]) for x in CA._zone_types(mem)]
        if got_c != want:
            bad.append(("_zone_types on a crafted warehouse", got_c))
        mem.close()
        # zone_key of every diploma and the zones of every diploma never build the layer
        CA._LAYER.clear()
        CA._ZONE_TYPES.clear()
        if CA.zone_key(con, CA.TOUS, None) != (CA.TOUS, None):
            bad.append("zone_key(TOUS)")
        CA.zones(con, CA.TOUS, None, "MATHS+SES", "ab", "bg", None)
        if CA._LAYER:
            bad.append("the layer built for the zones of every diploma")
        # the answer: equal to the layer's path, every profile, with and without the ingredients
        for dkey, mb, serie, moy in PROFILES:
            for lec in (False, True):
                got = CA.zones(con, CA.TOUS, None, dkey, mb, serie, moy, lecture=lec)
                ref = _zones_via_layer(con, dkey, mb, serie, moy, lec)
                if json.dumps(got, sort_keys=True, default=str) != json.dumps(ref, sort_keys=True, default=str):
                    bad.append(("zones(TOUS) differ from the layer's path", serie, mb, moy, lec))
        # stage 2 without the towns: every other field equal
        types = sorted({f["type_key"] for f in fast if f["type_key"]})[:6]
        cods = [f["cod_aff_form"] for f in fast if f["type_key"] in types][:400]
        if cods:
            a = J.stage2(con, "MATHS+SES", "b", types[0], None, only=cods, types=types, limit=len(cods) + 1)
            b = J.stage2(con, "MATHS+SES", "b", types[0], None, only=cods, types=types, limit=len(cods) + 1, villes=False)
            strip = lambda r: [{k: v for k, v in x.items() if k != "ville"} for x in r["formations"]]   # noqa: E731
            if strip(a) != strip(b) or len(a["formations"]) != len(b["formations"]):
                bad.append("villes=False changed another field")
            vc = CA.ville_cours(con)
            if any(x["ville"] != vc.get(x["cod_aff_form"], x["ville"]) for x in a["formations"]):
                bad.append("villes=True no longer reads the towns")
        # the bounds: written-out sums = the generator sums, on every real campaign margin and crafted ones
        margins = [m for (ms,) in con.execute("""SELECT list({""" + ", ".join(f"'{k}': {k}" for k in J.BG_KEYS) + """})
            FROM core.formation_year GROUP BY cod_aff_form LIMIT 3000""").fetchall() for m in ms]
    finally:
        con.close()
    rnd = random.Random(1218)
    for _ in range(3000):
        m = {k: rnd.choice([0, 1, 2, 3, 5, 8, 13, 40]) for k in J.BG_KEYS}
        if rnd.random() < 0.1:
            m[rnd.choice(J.BG_KEYS)] = None
        margins.append(m)
    n = 0
    for mg in margins:
        for serie in J.SERIES:
            r0, r1 = _bounds_margins_ref(serie, mg), J._bounds_margins(serie, mg)
            n += 1
            if r0 != r1:
                bad.append(("_bounds_margins", serie, mg))
                break
            if r0 is None:
                continue
            for mention in J.MENTIONS:
                if _bounds_upto_ref(r0, mention, mg) != J._bounds_upto(r1, mention, mg):
                    bad.append(("_bounds_upto", serie, mention, mg))
                    break
        if len(bad) > 3:
            break
    # the page: the zones of every diploma asked before the types of diploma when nothing will be ticked, the same request
    v = c.js[c.js.find("async function viewCarte("):]
    pre = ("const rienCoche = ok && !dArg && carteUI.pendingShare == null && !(stored0 && Array.isArray(stored0.d) && stored0.d.length);\n"
           "  if (rienCoche && !avg) loadZ(CARTE_TOUS);")
    i_pre, i_fac = v.find(pre), v.find('const FAC = await api("/api/carte");')
    if i_pre < 0 or i_fac < 0 or i_pre > i_fac or v.find("const loadZ = (d) =>") > i_pre:
        bad.append("the zones of every diploma not asked before /api/carte")
    return not bad, f"{n} margins compared; {len(PROFILES)} profiles x 2; problems {bad[:4]}"


@check("VT7 docs: README section and CLAUDE.md rule")
def vt7(c: Ctx):
    ok = "## Sprint Q3" in c.readme and "/api/carte/couche" in c.readme and "Speed (sprint Q3" in c.claude
    ok2 = "## Sprint Vitesse sur téléphone" in c.readme and "precomp" in c.readme and "Speed on a phone (sprint Vitesse" in c.claude
    return ok and ok2, (f"README {'## Sprint Q3' in c.readme}/{'## Sprint Vitesse sur téléphone' in c.readme}, "
                        f"CLAUDE.md {'Speed (sprint Q3' in c.claude}/{'Speed on a phone (sprint Vitesse' in c.claude}")


# ------------------------------------------------------------------ VT8 mutation test
def mutants():
    out = []

    def py(name, target, attr, value, checks):
        state = {}

        def apply(_c):
            state["v"] = getattr(target, attr)
            setattr(target, attr, value(state["v"]) if callable(value) and not isinstance(value, (str, tuple, dict)) else value)
            CA._COUCHE.clear()

        def restore(_c):
            setattr(target, attr, state["v"])
            CA._COUCHE.clear()
        out.append((name, apply, restore, checks))

    # owner, 2026-12-18 (VT13): the faster zones of every diploma
    py("zone types: untyped formations dropped", CA, "_zone_types",
       lambda f: (lambda con: [x for x in f(con) if x["type_key"]]), {"VT13"})
    py("zone types: one type per formation only", CA, "_zone_types",
       lambda f: (lambda con: list({x["cod_aff_form"]: x for x in f(con)}.values())[:-50]), {"VT13"})
    py("bounds: the other series' mentions left out", J, "_bounds_margins",
       lambda f: (lambda serie, c: (lambda r: None if r is None else (r[0], 0, r[2], r[3]))(f(serie, c))), {"VT13"})
    py("bounds: the band's own admits left out", J, "_bounds_upto",
       lambda f: (lambda m, mention, c: f(m, J.MENTIONS[max(0, J.MENTIONS.index(mention) - 1)], c)), {"VT13"})
    py("a card key sent in the base answer", CA, "DETAIL_KEYS", ("bacs", "majo", "offres_app"), {"VT1", "VT4"})
    py("a detail key dropped", CA, "_couche_build",
       lambda f: (lambda con, mark: (lambda r: (r["details"].update(_drop_majo(r["details"])), r)[1])(f(con, mark))), {"VT1"})
    py("strings shifted by one in the decoder", CA, "dec",
       lambda f: (lambda v, kinds, strings, top=False: f(v, kinds, strings[1:] + strings[:1], top)), {"VT1"})
    # only a defect where formations without a type exist (the real warehouse has them; a fixture may not)
    py("zones: the untyped formations forgotten", CA, "zones",
       lambda f: (lambda con, d, m, dk, mb, se, mo=None, lecture=False: _without_untyped(f(con, d, m, dk, mb, se, mo, lecture), con, d)), {"VT2"})
    py("an ETag per request", CA, "couche",
       lambda f: (lambda con, mark=None, partie="base": {**f(con, mark, partie), "etag": f'"{os.urandom(4).hex()}"'}), {"VT3"})
    py("a 304 loses the cache policy", CACHE, "header",
       lambda f: (lambda m, p, v, st, cur, fine=False, amorce=False: CACHE.NO_STORE if st == 304 else f(m, p, v, st, cur, fine, amorce)), {"VT3"})
    py("the early answer kept a day like the zones", CACHE, "header",
       lambda f: (lambda m, p, v, st, cur, fine=False, amorce=False: f(m, p, v, st, cur, fine)), {"VT3"})
    py("the zones kept five minutes like the early answer", CACHE, "header",
       lambda f: (lambda m, p, v, st, cur, fine=False, amorce=False: f(m, p, v, st, cur, fine, p == "/api/carte/zones")), {"VT3"})
    py("the memo ignores the series", J, "group_applies",
       lambda f: (lambda label, spe, sex=None, serie="bg": J._group_applies(label, tuple(spe) if spe else None, sex, "bg")), {"VT5"})

    def page_mut(name, old, new, checks):
        def apply(c):
            if old not in c.js:
                raise AssertionError(f"anchor not found: {old[:50]}")
            c.js = c.js.replace(old, new, 1)
        out.append((name, apply, lambda c: c.reload(), checks))

    page_mut("the zones of every diploma asked after the types of diploma",
             "  if (rienCoche && !avg) loadZ(CARTE_TOUS);\n", "  setTimeout(() => { if (rienCoche && !avg) loadZ(CARTE_TOUS); }, 3000);\n", {"VT13"})
    page_mut("an offer's match kept for every keyword", "m = kw.om || (kw.om = new Map())", "m = carteFolded", {"VT9"})
    page_mut("an offer's match kept per formation, not per name", "x = m.get(n); if (x !== undefined) return x; const t = ` ${n} `, r = kw.terms.every((alts) => alts.some((a) => t.includes(a))); m.set(n, r);",
             "x = m.get(f.cod_aff_form); if (x !== undefined) return x; const t = ` ${n} `, r = kw.terms.every((alts) => alts.some((a) => t.includes(a))); m.set(f.cod_aff_form, r);", {"VT9"})
    page_mut("the zones of every diploma not asked early", "if (rienCoche && !avg) loadZ(CARTE_TOUS);", "if (rienCoche && !avg) void 0;", {"VT13"})
    page_mut("every formation's ingredients asked again without an average", '${avg ? "&lecture=colonnes" : ""}`', '&lecture=colonnes`', {"VT12"})
    page_mut("a flag read on the wrong bit", "une: !!(f & 4)", "une: !!(f & 2)", {"VT14"})
    page_mut("the codes read without the one before", "    cod += c[i];", "    cod = c[i];", {"VT14"})
    page_mut("the zone's own rate lost", "taux_zone: tz[i]", "taux_zone: acces[i]", {"VT14"})
    page_mut("the cards' ingredients lost on every visit (Codex)", "  const lec = carteUI.lec;\n", "  const lec = {};\n", {"VT12"})
    page_mut("a kept figure never asks its ingredients (Codex)", " || (!avg && lec[f.cod_aff_form] === undefined && ctx.chiffres.get(f.cod_aff_form) !== null && ctx.chiffres.get(f.cod_aff_form) !== false)", "", {"VT12"})
    page_mut("the cards' ingredients dropped", "      Object.entries(r.lectures || {}).forEach(([c, x]) => { lec[c] = x.lec; });      // sprint FV: the cards' ingredients\n", "", {"VT12"})
    py("chiffres: the cards' ingredients of other formations", CA, "zones",
       lambda f: (lambda con, d, m, dk, mb, se, mo=None, lecture=False, codes=None: f(con, d, m, dk, mb, se, mo, lecture, None)), {"VT12"})
    page_mut("one zones request per diploma when nothing is ticked", "Promise.all(tous ? [loadZ(CARTE_TOUS)] : dips.map(loadZ))",
             "Promise.all(dips.map(loadZ))", {"VT4"})
    page_mut("details never merged into the drawn rows", "      if (f) Object.assign(f, x);\n    }\n  }\n  C.details = true;", "    }\n  }\n  C.details = true;", {"VT4"})
    page_mut("rates wait forever after a failure", "rows.forEach((f) => { if (f.bacs === undefined) { f.bacs = null; f.bacsKo = true; } if (f.reo === undefined) f.reo = false; });", "", {"VT4"})
    # (decoding the dictionary inside nested objects too is an equivalent mutant on this layer: no nested key of
    # DICT_KEYS ever holds an integer; the build's round-trip check guards that case)
    page_mut("the page twin forgets the strings table", "o[cols[i]] = top && K.dict.has(cols[i]) && Number.isInteger(x) ? S[x]",
             "o[cols[i]] = top && K.dict.has(cols[i]) && Number.isInteger(x) ? x", {"VT1"})
    page_mut("the page twin drops a null value", "return v;\n}\n// sprint 5 (PR 5.2", "return v ?? undefined;\n}\n// sprint 5 (PR 5.2", {"VT1"})
    page_mut("the page twin forgets the details", "D.rows.forEach((x) => { const f = by.get(x.cod_aff_form); if (f) Object.assign(f, x); });",
             "", {"VT1"})
    page_mut("the map drawn before its sheet", "  if (carteUI.leafletP) return carteUI.leafletP;", "", {"VT4"})
    page_mut("the map library waits for the types", "  carteLeaflet().catch(() => {});\n", "\n", {"VT4"})
    page_mut("the layer waits for the types", "  loadCouche().catch(() => {});\n", "\n", {"VT4"})

    # sprint Vitesse
    page_mut("a formation left out by one group counted in every group", "      if (k === 1 && g !== miss) continue;\n", "", {"VT9"})
    page_mut("the counts ignore the place and the keyword", "if (k > 1 || !carteCommon(f, F, kw)) continue;", "if (k > 1) continue;", {"VT9"})
    page_mut("the name rank splits names the collator calls equal", "if (i === 0 || FR_COLL.compare(names[i - 1], n) !== 0) k++;", "k++;", {"VT9"})
    page_mut("the folded-name cache never refreshed", "if (x && x[0] === f.etablissement && x[1] === f.formation && x[2] === f.ville) return x[3];",
             "if (x) return x[3];", {"VT9"})
    page_mut("the light zones wait for the layer again", "const zonesP = avg ? coucheP.then(askZ, askZ) : askZ();",
             "const zonesP = coucheP.then(askZ, askZ);", {"VT9"})
    page_mut("the heavy zones share the layer's line again", "const zonesP = avg ? coucheP.then(askZ, askZ) : askZ();",
             "const zonesP = askZ();", {"VT9"})
    page_mut("the server not told to read an average's zones", "else if (rienCoche) fetch(", "else if (false) fetch(", {"VT9"})
    page_mut("the details race the zones", "(ok ? zonesP.catch(() => null) : Promise.resolve()).then(() => loadDetails(C))", "loadDetails(C)", {"VT9"})
    page_mut("the badges delay the heading again", '  const FAC = await api("/api/carte");\n', '  const FAC = await api("/api/carte");\n  await recoLoad();\n', {"VT9"})
    page_mut("the badges awaited with the layer again", "const [C] = await Promise.all([coucheP, carteLeaflet().catch(() => null), absLoad()]);",
             "const [C] = await Promise.all([coucheP, carteLeaflet().catch(() => null), recoLoad().catch(() => null), absLoad()]);", {"VT9"})
    page_mut("the badges never drawn on the cards", '!== "carte") return;\n    drawCards();\n  });', '!== "carte") return;\n    void 0;\n  });', {"VT9"})
    page_mut("the panel filters once per option again", "const n = facets[gr].get(o);",
             "const n = carteFilter(base, F, gr, kw).filter((f) => carteHas(f, gr, o)).length;", {"VT9"})
    page_mut("Mes vœux asks the same query again", "const req = profileBar.key === qs.toString() && profileBar.req ? profileBar.req : api(`/api/voeux?${qs}`);",
             "const req = api(`/api/voeux?${qs}`);", {"VT11"})
    page_mut("a failed bar request reused forever", "if (this.key === k) { this.req = null; this.data = { error: true };",
             "if (this.key === k) { this.data = { error: true };", {"VT11"})
    from suptracker import precomp as PC

    def srv(name, attr, value):
        state = {}

        def apply(_c):
            from suptracker import api as API
            state["v"] = getattr(PC, attr)
            setattr(PC, attr, value(state["v"]))
            PC._LOOKUP.clear()
            API._RECO.clear()

        def restore(_c):
            from suptracker import api as API
            setattr(PC, attr, state["v"])
            PC._LOOKUP.clear()
            API._RECO.clear()
        out.append((name, apply, restore, {"VT10"}))
    srv("br sent to a browser that refuses it", "accepts_br", lambda f: (lambda request: True))
    srv("a stored body served for other bytes", "lookup", lambda f: (lambda con, raw: _any_body(con, f)))
    srv("reconnaissance keys left in SQL order", "json_bytes", lambda f: (lambda payload, sort_keys=False: f(payload, False)))

    def docs(c):
        c.claude = c.claude.replace("Speed (sprint Q3", "Speed (sprint")
    out.append(("rule dropped from CLAUDE.md", docs, lambda c: c.reload(), {"VT7"}))
    return out


def _any_body(con, lookup):
    """A wrong lookup: the first stored body, whatever bytes were asked."""
    from suptracker import precomp as PC
    for raw in PC.bodies(con).values():
        b = lookup(con, raw)
        if b is not None:
            return b
    return None


def _drop_majo(details: dict) -> dict:
    import json as _j
    P = _j.loads(details["json"])
    P["kinds"] = [[k for k in kind if k != "majo"] for kind in P["kinds"]]
    raw = _j.dumps(P).encode()
    return {"json": raw, "gzip": gzip.compress(raw, 6, mtime=0), "etag": '"x"'}


def _without_untyped(res: dict, con, d):
    lay = CA.formations(con, d, None) if d != CA.TOUS else None
    untyped = {f["cod_aff_form"] for f in (lay or {"formations": []})["formations"] if not f.get("type_key")}
    if d == CA.TOUS:
        untyped = {f["cod_aff_form"] for x in CA.facets(con)["diplomes"] for f in (CA.formations(con, x["label"]) or {"formations": []})["formations"]
                   if not f.get("type_key")}
    return {k: {c: v for c, v in res[k].items() if c not in untyped} for k in res}


@check("VT8 mutation test: each seeded defect is caught by its check")
def vt8(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, n = [], 0
    con = c.con()
    try:
        untyped = bool(J.untyped_codes(con))
        from suptracker import precomp as PC
        stored = sum(PC.lookup(con, v) is not None for v in PC.bodies(con).values()) >= 2
    finally:
        con.close()
    for name, apply, restore, expect in mutants():
        if name.startswith("zones: the untyped") and not untyped:
            continue                                     # equivalent here: nothing untyped to forget
        if name in ("a stored body served for other bytes", "br sent to a browser that refuses it") and not stored:
            continue                                     # equivalent until the build stored bodies (the data workflow)
        n += 1
        try:
            apply(c)
            caught = set()
            for k in expect:
                try:
                    ok, _ = by[k](c)
                except Exception:  # noqa: BLE001 - a crash is a catch
                    ok = False
                if not ok:
                    caught.add(k)
        finally:
            restore(c)
        if not caught:
            missed.append(name)
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(db: Path, real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db, real, browser)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main():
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
