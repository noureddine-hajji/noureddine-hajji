"""Red team of lot 1, PR 13 (owner, 2026-11-26): the search says what it understood, and « tous vos mots » before the distance.

    python scripts/redteam_compris.py [--db data/suptracker.duckdb] [--real] [--browser]

The 2026-11-25 audit (Léa): « licence économie gestion » with « Autour de ma ville » listed licences of any mention first,
sorted by distance, and the chip said « Mot compris : licence » (she read « only licence was understood »). The engine already
ranked « Économie et gestion » first; the page sorted by distance before relevance. Now:

  SC1 server, re-derived: /api/search/codes' `mots` = for each code (in its order), how many typed word groups
      (search.offer_terms: a word, or an acronym's own label phrases) its best result's names carry (filière, mention, labels,
      establishment; NEVER the broad domain « Droit-économie-gestion », never a place word), re-counted here with an own
      folding; aligned with the codes; a bare code gets zeros
  SC2 the sort (static): figures first, then with a keyword the words carried (more first), then distance, the engine's rank,
      the name; never a figure
  SC3 the chips (Node): the recognised words with their kind (« Mot compris », « Lieu »…), every other typed word under « Mots
      cherchés » as typed (accents kept), escaped; around a town, the order said in words; never an internal label
  SC4 browser (--browser, nightly): Léa's search around Lyon lists « Economie et gestion » first; the chips name both words;
      0 JS error
  SC5 mutation test: every seeded return of the audit defect is caught by SC1-SC3
  SC6 wiring and docs
  SC7 (audit 3) alternatives: recognised words no formation carries together (« BTS MCO NDRC » gave 0 results) are read as
      « au choix », every other word still required (`search._either` = an own reading on 405 crafted queries + 3 mutants);
      said by a chip; a dropped concept loses its « Mot compris » chip; on real data every result is MCO or NDRC
  SC8 (sprint 1, owner 2026-11-29) the regions before 2016 (« Limousin », « Picardie »): an own table of the law by département
      NAMES = the engine's codes (real warehouse) = the page's twin (app.js ANCIENNES_REGIONS); on real data « BTS
      electrotechnique apprentissage limousin » reads Limousin as a place, drops no word, and every result is in it; 3 mutants
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

import os as _os_nf, sys as _sys_nf  # noqa: E401,E402  lot 1, PR 9: Node programs through a file (nodefile.py)
_sys_nf.path.insert(0, _os_nf.path.dirname(_os_nf.path.abspath(__file__)))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
CHECKS = []

import redteam_chiffres as CH  # noqa: E402
import redteam_unchiffre as UC  # noqa: E402

top = CH.top
HOSTILE = '<img src=x onerror="alert(1)">'
QUERIES = ["licence economie gestion", "licence économie gestion lyon", "bts ndrc", "but informatique", "cpge mpsi", "licence psycho",
           "ecole de commerce", "droit sorbonne",
           # Codex (PR #123): a place of several words is split into words by offer_terms; none of them may count
           "licence aix en provence", "bts saint denis", "droit clermont-ferrand"]


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx(CH.Ctx):
    def __init__(self, db: Path, real: bool = False, browser: bool = False):
        super().__init__(db, real, browser)
        self.api_src = apitext.API.read_text()


def my_fold(s) -> str:
    """Own folding (not search.fold): accents and case off, every non letter-digit a space."""
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


# ------------------------------------------------------------------ SC1
@check("SC1 server, re-derived: each code's count of typed word groups its names carry (never the domain, never a place), aligned")
def sc1(c: Ctx):
    from suptracker import search as S
    bad, n = [], 0
    with CH.client(c.db) as (tc, api):
        for q in QUERIES + ["10005" if c.real else "1"]:
            r = tc.get("/api/search/codes", params={"q": q})
            if r.status_code != 200:
                continue
            d = r.json()
            if len(d.get("mots", [])) != len(d["codes"]):
                bad.append((q, "not aligned"))
                continue
            if q.isdigit():
                if any(d["mots"]):
                    bad.append((q, "a bare code carries words"))
                continue
            res = S.search(c.con.cursor(), q, offset=0, limit=10 ** 6)
            first = {}
            for x in res["results"]:
                first.setdefault(x["cod_aff_form"], x)
            places = {my_fold(i["value"]) for i in res.get("interpretation", []) if i.get("type") == "lieu"}
            place_words = {w for p in places for w in p.split()}
            groups = [g for g in S.offer_terms(q) if not any(my_fold(a) and set(my_fold(a).split()) <= place_words for a in g)]
            if any(set(my_fold(a).split()) <= place_words for g in api.word_groups(q, res.get("interpretation")) for a in g):
                bad.append((q, "a word of the place counted"))
            for cod, m in zip(d["codes"], d["mots"]):
                x = first[cod]
                text = " " + my_fold(" ".join(str(x.get(k) or "") for k in ("fili", "fil_lib_voe_acc", "lib_for_voe_ins", "lib_comp_voe_ins", "g_ea_lib_vx"))) + " "
                want = sum(any((" " + my_fold(a) + " ") in text if a.startswith(" ") else my_fold(a) in text for a in g) for g in groups)
                n += 1
                if want != m:
                    bad.append((q, cod, m, want))
                    break
            if places and any(m > len(groups) for m in d["mots"]):
                bad.append((q, "a place counted"))
        # crafted, whatever the data holds: a place of several words, typed with a hyphen or with spaces (Codex, PR #123)
        for q, place in (("licence aix en provence", "aix en provence"), ("droit clermont-ferrand", "clermont ferrand"),
                         ("bts saint denis", "saint denis")):
            got = {w for g in api.word_groups(q, [{"type": "lieu", "value": place}]) for a in g for w in my_fold(a).split()}
            if got & set(place.split()) or not got:
                bad.append((q, "a word of the place counted (crafted)", sorted(got)))
    if 'MOTS_FIELDS = ("fili", "fil_lib_voe_acc", "lib_for_voe_ins", "lib_comp_voe_ins", "g_ea_lib_vx")' not in c.api_src:
        bad.append("the counted fields changed (the domain must stay out)")
    return not bad and n > 50, f"{n} codes re-counted over {len(QUERIES)} queries; problems {bad[:4]}"


# ------------------------------------------------------------------ SC2
@check("SC2 the sort: figures first, then (keyword) words carried, then distance, rank, name; never a figure")
def sc2(c: Ctx):
    import redteam_recherche as RS
    ok, d = RS.order_ok(c.js)
    vc = c.js[c.js.index("async function viewCarte("):]
    if "mots: new Map(Array.isArray(d.mots) && d.mots.length === d.codes.length ? d.codes.map((c, i) => [c, d.mots[i]]) : [])," not in vc:
        return False, "the page does not read the server's counts (or trusts a misaligned answer)"
    return ok, d


# ------------------------------------------------------------------ SC3
@check("SC3 the chips: recognised words with their kind, the other typed words as typed, escaped; the order said around a town")
def sc3(c: Ctx):
    kws = [{"q": "licence économie gestion", "interp": [{"type": "sigle", "value": "licence"}], "terms": [[" licence "], ["economie"], ["gestion"]]},
           {"q": "licence psycho lyon", "interp": [{"type": "lieu", "value": "lyon"}, {"type": "sigle", "value": "licence"}, {"type": "approché", "value": "psycho"}],
            "terms": [[" licence "], ["psycho"], ["lyon"]]},
           {"q": "x" + HOSTILE, "interp": [{"type": "sigle", "value": HOSTILE}], "terms": [["ximg"]]}]
    o = UC.node(c.js, ("INTERP_LABEL", "foldText", "kwChips"), UC.READ_STDIN + """
process.stdout.write(JSON.stringify(D.map((k) => [kwChips(k, null), kwChips(k, { km: 25 })])));""", kws)
    if o is None:
        return True, "skipped (node not installed)"
    bad = []
    a, aa = o[0]
    if "Mot compris : licence" not in a or "Mots cherchés : économie, gestion" not in a:
        bad.append(("licence économie gestion", re.sub(r"<[^>]+>", " ", a)))
    if "puis les plus proches" in a or "puis les plus proches" not in aa:
        bad.append("the order sentence")
    b = o[1][0]
    if "Lieu : lyon" not in b or "Mots cherchés" in b:
        bad.append(("a recognised word repeated as searched", re.sub(r"<[^>]+>", " ", b)))
    if "<img" in "".join(o[2]):
        bad.append("unescaped")
    if "Reconnu" in a + b:
        bad.append("an internal label (« Reconnu », banned by red team LA9)")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ SC4 (browser)
BROWSER = r"""
const { chromium } = require('playwright');
const base = process.argv[1];                                    // run through nodefile: node -e's argv
(async () => {
  const b = await chromium.launch(); const errs = [];
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } });
  const p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(base + '/#/carte'); await p.waitForSelector('#cs-q', { timeout: 60000 }); await p.waitForTimeout(3000);
  await p.fill('#cs-q', 'licence économie gestion'); await p.fill('#cs-lieu', 'Lyon'); await p.press('#cs-q', 'Enter');
  await p.waitForFunction(() => /Résultats/.test((document.getElementById('sr-status') || {}).textContent || ''), null, { timeout: 60000 }).catch(() => {});
  await p.waitForTimeout(2500);
  const r = await p.evaluate(() => ({ chips: (document.getElementById('cs-status') || {}).innerText,
    first: [...document.querySelectorAll('#view .result')].slice(0, 5).map((c) => c.querySelector('.rc-sub').textContent.trim()) }));
  process.stdout.write(JSON.stringify({ ...r, errs })); await b.close();
})();
"""


@check("SC4 browser: Léa's search around Lyon lists « Economie et gestion » first, the chips name her words; 0 JS error")
def sc4(c: Ctx):
    if not c.browser:
        return True, "skipped (run with --browser or --real)"
    exe = shutil.which("node")
    if not exe or nodefile.run([exe, "-e", "require('playwright')"], capture_output=True).returncode:
        return True, "skipped (node or playwright not installed)"
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    tmp = tempfile.mkdtemp()
    env = {**os.environ, "SUPTRACKER_ANALYTICS_DIR": tmp, "SUPTRACKER_DB": str(c.db)}
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(8)
        # Codex (PR #121): through nodefile, from the repository (require('playwright') from a local node_modules too)
        r = nodefile.run([exe, "-e", BROWSER, f"http://127.0.0.1:{port}"], capture_output=True, text=True, timeout=600, cwd=str(ROOT))
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-500:]
    o = json.loads(r.stdout)
    bad = []
    if not o["first"] or not all("Economie et gestion" in x for x in o["first"]):
        bad.append(("first results", o["first"]))
    if "économie" not in o["chips"] or "gestion" not in o["chips"]:
        bad.append(("chips", o["chips"]))
    if o["errs"]:
        bad.append(("JS errors", o["errs"][:2]))
    return not bad, f"{o['first'][:3]}; problems {bad}"


# ------------------------------------------------------------------ SC5
MUTANTS = [
    ("api", "SC1", "the domain counted", 'MOTS_FIELDS = ("fili", "fil_lib_voe_acc",', 'MOTS_FIELDS = ("fili", "form_lib_voe_acc", "fil_lib_voe_acc",'),
    ("api", "SC1", "a place counted", "    return [g for g in either_groups(S.offer_terms(q), interp) if not any(set(a.split()) <= place_words for a in g)]", "    return either_groups(S.offer_terms(q), interp)"),
    ("api", "SC1", "a multiword place's words counted (Codex, PR #123)",
     "    return [g for g in either_groups(S.offer_terms(q), interp) if not any(set(a.split()) <= place_words for a in g)]",
     "    return [g for g in either_groups(S.offer_terms(q), interp) if not any(a.strip() in {' '.join(sorted(place_words))} for a in g)]"),
    ("api", "SC1", "counts misaligned", "    for c in codes:\n        r = first[c]", "    for c in reversed(codes):\n        r = first[c]"),
    ("js", "SC2", "distance before the words", "(kw ? (kw.mots.get(b.cod_aff_form) ?? 0) - (kw.mots.get(a.cod_aff_form) ?? 0) : 0)\n        || (myAcad ? (b.academie === myAcad) - (a.academie === myAcad) : 0)\n        || (kw ? kwFit(b, typed) - kwFit(a, typed) : 0)\n        || (F.autour ? (a.dist ?? 1e9) - (b.dist ?? 1e9) : kt ? kdist(a) - kdist(b) : 0)",
     "(F.autour ? (a.dist ?? 1e9) - (b.dist ?? 1e9) : kt ? kdist(a) - kdist(b) : 0)\n        || (kw ? (kw.mots.get(b.cod_aff_form) ?? 0) - (kw.mots.get(a.cod_aff_form) ?? 0) : 0)"),
    ("js", "SC2", "fewer words first", "(kw ? (kw.mots.get(b.cod_aff_form) ?? 0) - (kw.mots.get(a.cod_aff_form) ?? 0) : 0)",
     "(kw ? (kw.mots.get(a.cod_aff_form) ?? 0) - (kw.mots.get(b.cod_aff_form) ?? 0) : 0)"),
    ("js", "SC3", "an internal label", 'sigle: "Mot compris"', 'sigle: "Reconnu"'),
    ("js", "SC3", "the plain words dropped", '    plain.length ? `<span class="badge">Mots cherchés : ', '    false ? `<span class="badge">Mots cherchés : '),
    ("js", "SC3", "the chip unescaped", 'const chips = [...kw.interp.map((i) => `<span class="badge">${esc(INTERP_LABEL[i.type] || i.type)} : ${esc(i.value)}</span>`)',
     'const chips = [...kw.interp.map((i) => `<span class="badge">${INTERP_LABEL[i.type] || i.type} : ${i.value}</span>`)'),
]


@check("SC5 mutation test: every seeded return of the audit defect is caught by SC1-SC3")
def sc5(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    base = [k for k in ("SC1", "SC2", "SC3") if not by[k](c)[0]]
    if base:
        return False, f"the unmutated code fails {base}"
    caught, missed = 0, []
    import importlib
    for kind, target, name, old, new in MUTANTS:
        if kind == "js":
            if c.js.count(old) != 1:
                missed.append(f"{name} (anchor {c.js.count(old)})")
                continue
            m = copy.copy(c)
            m.js = c.js.replace(old, new, 1)
            try:
                ok = by[target](m)[0]
            except Exception:  # noqa: BLE001
                ok = False
        else:
            p = apitext.API
            src = p.read_text()
            if src.count(old) != 1:
                missed.append(f"{name} (anchor {src.count(old)})")
                continue
            mod = importlib.import_module("suptracker.api")
            saved = {k: getattr(mod, k) for k in ("MOTS_FIELDS", "word_groups", "words_matched", "keyword_codes")}
            try:
                ns = dict(mod.__dict__)
                exec(compile(src.replace(old, new, 1), str(p), "exec"), ns)
                for k in saved:
                    setattr(mod, k, ns[k])
                m = copy.copy(c)
                m.api_src = src.replace(old, new, 1)
                ok = by[target](m)[0]
            except Exception:  # noqa: BLE001
                ok = False
            finally:
                for k, v in saved.items():
                    setattr(mod, k, v)
        caught += not ok
        if ok:
            missed.append(name)
    return not missed, f"{caught}/{len(MUTANTS)} caught; missed {missed}"


# ------------------------------------------------------------------ SC7 (audit 3)
def own_either(terms):
    """Own reading of « alternatives »: the tags each disjoint from at least one other tag; kept only when they are all pairwise
    disjoint, at least two, and something matches one of them AND every other term."""
    sets = [(t, set(h)) for t, h in terms]
    tags = [(t, h) for t, h in sets if t.startswith("t_")]
    grp = [(t, h) for t, h in tags if any(u != t and not (h & k) for u, k in tags)]
    if len(grp) < 2:
        return None
    for i in range(len(grp)):
        for j in range(i + 1, len(grp)):
            if grp[i][1] & grp[j][1]:
                return None
    docs = set()
    for _, h in grp:
        docs |= h
    names = {t for t, _ in grp}
    for t, h in sets:
        if t not in names:
            docs &= h
    return (sorted(names), docs) if docs else None


def either_cases():
    import random
    rnd = random.Random(7)
    cases = [[("t_bts", {1: 1.0, 2: 1.0, 3: 1.0}), ("t_mco", {1: 1.0}), ("t_ndrc", {2: 1.0})],
             [("t_a", {1: 1.0}), ("t_b", {1: 1.0, 2: 1.0})], [("t_a", {1: 1.0}), ("t_b", {2: 1.0}), ("t_c", {2: 1.0})],
             [("t_a", {1: 1.0}), ("t_b", {2: 1.0}), ("droit", {3: 1.0})], [("t_a", {1: 1.0}), ("t_b", {2: 1.0}), ("droit", {2: 1.0})]]
    for _ in range(400):
        cases.append([((f"t_{k}" if rnd.random() < .7 else f"w{k}"), {d: 1.0 for d in rnd.sample(range(12), rnd.randint(1, 5))})
                      for k in range(rnd.randint(2, 4))])
    return cases


def either_bad(fn) -> list:
    bad = []
    for terms in either_cases():
        per = [(t, h, "exact", 1.0) for t, h in terms]
        got = fn(per)
        got = None if got is None else (sorted(p[0] for p in got[0]), set(got[1]))
        if got != own_either(terms):
            bad.append((terms, got, own_either(terms)))
    return bad


@check("SC7 alternatives: two recognised words no formation carries together are « au choix » (never a dropped word); said")
def sc7(c: Ctx):
    from suptracker import search as S
    bad = [("_either", b) for b in either_bad(S._either)[:2]]
    src = (ROOT / "suptracker" / "search.py").read_text()
    if 'interp.append({"type": "ou", "value": " ou ".join((said.get(p[0]) or [p[0][2:]])[0] for p in group)})' not in src:
        bad.append("the alternatives are not said")
    if 'interp[:] = [x for x in interp if not (x["type"] == "sigle" and x["value"] in gone)]' not in src:
        bad.append("a dropped concept keeps its « Mot compris » chip")
    if 'ou: "Au choix"' not in c.js:
        bad.append("the page has no words for the alternatives")
    # audit 5 (Yanis): the alternatives make ONE word group for the apprenticeship offers' names (an offer names one of them)
    import importlib
    API = importlib.import_module("suptracker.api")
    g = API.either_groups([[" bts "], [" mco ", " management commercial operationnel "], [" ndrc ", " negociation et digitalisation "]],
                          [{"type": "ou", "value": "mco ou ndrc"}])
    if g != [[" bts "], [" mco ", " management commercial operationnel ", " ndrc ", " negociation et digitalisation "]]:
        bad.append(("either_groups", g))
    if API.either_groups([[" bts "], [" mco "]], [{"type": "sigle", "value": "mco"}]) != [[" bts "], [" mco "]]:
        bad.append("either_groups merges without alternatives")
    if '"terms": either_groups(S.offer_terms(q), res.get("interpretation"))' not in c.api_src:
        bad.append("the search codes answer does not send the merged groups")
    real = None
    if c.real:
        res = S.search(c.con.cursor(), "BTS MCO NDRC", offset=0, limit=10 ** 6)
        kinds = [i["type"] for i in res.get("interpretation", [])]
        labs = {my_fold(x.get("fil_lib_voe_acc")) for x in res["results"]}
        real = (res["total"], sorted(labs)[:3])
        if not res["total"] or res["partial"] or "ou" not in kinds or "ignoré" in kinds \
                or not all(("management commercial operationnel" in l) or ("negociation" in l) for l in labs) or len(labs) < 2:
            bad.append(("BTS MCO NDRC", res["total"], res["partial"], kinds, sorted(labs)[:4]))
    # mutants of the rule, each caught by the property test
    muts = [("overlapping tags kept", "    if len(group) < 2 or any(sets[a[0]] & sets[b[0]] for i, a in enumerate(group) for b in group[i + 1:]):",
             "    if len(group) < 2:"),
            ("other terms dropped", "        if p not in group:\n            docs &= sets[p[0]]", "        if False:\n            docs &= sets[p[0]]"),
            ("free words as alternatives", '    tags = [p for p in per_term if p[0].startswith("t_")]', "    tags = list(per_term)")]
    missed = []
    for name, old, new in muts:
        if src.count(old) != 1:
            missed.append(f"{name} (anchor {src.count(old)})")
            continue
        ns: dict = {}
        body = src[src.index("def _either("):src.index("\ndef search(")]
        try:
            exec(compile("from __future__ import annotations\n" + body.replace(old, new, 1), "search_mut", "exec"), ns)
            if not either_bad(ns["_either"]):
                missed.append(name)
        except Exception:  # noqa: BLE001  a crash is a catch
            pass
    if missed:
        bad.append(("mutants missed", missed))
    return not bad, f"{len(either_cases())} crafted queries, {len(muts)} mutants; real {real}; problems {bad[:3]}"


# ------------------------------------------------------------------ SC8
# Sprint 1 (owner, 2026-11-29): the regions before 2016 (loi n° 2015-29), written here from the law by DÉPARTEMENT NAMES (own
# table; the module keeps codes): « BTS électrotechnique apprentissage limousin » read « limousin » as a word, the relaxing rule
# dropped « electrotechnique » and the search found nothing.
OWN_OLD_REGIONS = {
    "Alsace": ("Bas-Rhin", "Haut-Rhin"),
    "Aquitaine": ("Dordogne", "Gironde", "Landes", "Lot-et-Garonne", "Pyrénées-Atlantiques"),
    "Auvergne": ("Allier", "Cantal", "Haute-Loire", "Puy-de-Dôme"),
    "Basse-Normandie": ("Calvados", "Manche", "Orne"),
    "Bourgogne": ("Côte-d'Or", "Nièvre", "Saône-et-Loire", "Yonne"),
    "Champagne-Ardenne": ("Ardennes", "Aube", "Marne", "Haute-Marne"),
    "Franche-Comté": ("Doubs", "Jura", "Haute-Saône", "Territoire de Belfort"),
    "Haute-Normandie": ("Eure", "Seine-Maritime"),
    "Languedoc-Roussillon": ("Aude", "Gard", "Hérault", "Lozère", "Pyrénées-Orientales"),
    "Limousin": ("Corrèze", "Creuse", "Haute-Vienne"),
    "Lorraine": ("Meurthe-et-Moselle", "Meuse", "Moselle", "Vosges"),
    "Midi-Pyrénées": ("Ariège", "Aveyron", "Haute-Garonne", "Gers", "Lot", "Hautes-Pyrénées", "Tarn", "Tarn-et-Garonne"),
    "Nord-Pas-de-Calais": ("Nord", "Pas-de-Calais"),
    "Picardie": ("Aisne", "Oise", "Somme"),
    "Poitou-Charentes": ("Charente", "Charente-Maritime", "Deux-Sèvres", "Vienne"),
    "Rhône-Alpes": ("Ain", "Ardèche", "Drôme", "Isère", "Loire", "Rhône", "Savoie", "Haute-Savoie"),
}
OLD_QUERIES = (("BTS electrotechnique apprentissage limousin", "Limousin"), ("BTS electrotechnique limousin", "Limousin"),
               ("licence droit picardie", "Picardie"), ("bts tourisme rhone alpes", "Rhône-Alpes"))


def table_of(src: str, start: str, opener: str, closer: str) -> dict:
    """A table read from the SOURCE text (so that a seeded bug in the source is what is checked)."""
    i = src.index(start)
    body = src[src.index(opener, i): src.index(closer, i) + 1]
    pairs = re.findall(r'"([^"]+)":\s*[\(\[]([^\)\]]*)[\)\]]', body)
    return {k: tuple(sorted(re.findall(r'"([0-9AB]+)"', v))) for k, v in pairs}


def old_regions_bad(search_src: str, js: str, dep_names: dict | None) -> list:
    bad = []
    py = table_of(search_src, "ANCIENNES_REGIONS = {", "{", "\n}")
    pj = table_of(js, "const ANCIENNES_REGIONS = {", "{", "\n};")
    if py != pj:
        bad.append(("page table differs from the engine's", sorted(set(py.items()) ^ set(pj.items()))[:3]))
    if set(py) != set(OWN_OLD_REGIONS):
        bad.append(("regions", sorted(set(py) ^ set(OWN_OLD_REGIONS))))
    codes = [c for v in py.values() for c in v]
    if len(codes) != len(set(codes)):
        bad.append("a département in two regions")
    if dep_names:                                    # own names -> the warehouse's codes
        for n, names in OWN_OLD_REGIONS.items():
            want = tuple(sorted(dep_names.get(my_fold(x), "?") for x in names))
            if py.get(n) != want:
                bad.append((n, py.get(n), want))
    return bad


@check("SC8 regions before 2016 (sprint 1): one law table (own, by names) = the engine's = the page's; the formation's word is kept")
def sc8(c: Ctx):
    from suptracker import search as S
    src = (ROOT / "suptracker" / "search.py").read_text()
    names = None
    con = getattr(c, "con", None)
    if c.real and con is not None:
        names = {}
        for code, lib in con.execute("SELECT DISTINCT dep, dep_lib FROM core.formation_year WHERE dep IS NOT NULL").fetchall():
            names.setdefault(my_fold(lib), code)
    bad = old_regions_bad(src, c.js, names)
    real = None
    if c.real and con is not None:
        real = []
        dep_of = dict(con.execute("SELECT cod_aff_form, any_value(dep) FROM core.formation_year GROUP BY 1").fetchall())
        for q, region in OLD_QUERIES:
            res = S.search(con.cursor(), q, offset=0, limit=10 ** 6)
            kinds = {i["type"]: i["value"] for i in res.get("interpretation", [])}
            deps = {dep_of.get(x["cod_aff_form"]) for x in res["results"]}
            real.append((q, res["total"]))
            if kinds.get("lieu") != my_fold(region) or "ignoré" in kinds or not res["total"] \
                    or not deps <= set(S.ANCIENNES_REGIONS[region]):
                bad.append((q, res["total"], kinds, sorted(d for d in deps if d)[:5]))
    # seeded bugs: each one must be caught by the table checks
    muts = [("search.py", "a region forgotten", '    "Limousin": ("19", "23", "87"),\n', ""),
            ("search.py", "a département moved", '"Picardie": ("02", "60", "80")', '"Picardie": ("02", "60", "62")'),
            ("app.js", "the page's table out of step", '"Limousin": ["19", "23", "87"]', '"Limousin": ["19", "23"]')]
    missed = []
    for where, name, old, new in muts:
        s, j = (src.replace(old, new, 1), c.js) if where == "search.py" else (src, c.js.replace(old, new, 1))
        if (s, j) == (src, c.js):
            missed.append(f"{name} (anchor gone)")
        elif not old_regions_bad(s, j, names):
            missed.append(name)
    if missed:
        bad.append(("mutants missed", missed))
    return not bad, f"{len(muts)} mutants; real {real}; problems {bad[:3]}"


# ------------------------------------------------------------------ SC6
@check("SC6 wiring and docs: test file and CI duration, README section, CLAUDE.md rule, nightly browser suite")
def sc6(c: Ctx):
    bad = []
    t = ROOT / "tests" / "test_compris.py"
    if not t.exists() or "redteam_compris" not in t.read_text():
        bad.append("tests/test_compris.py")
    if '"tests/test_compris.py"' not in (ROOT / "tests" / "durations.json").read_text():
        bad.append("CI duration")
    if "## The search says what it understood (lot 1, PR 13" not in (ROOT / "README.md").read_text():
        bad.append("README section")
    if "**The search says what it understood (lot 1, PR 13" not in memoire.texte():
        bad.append("CLAUDE.md rule")
    if '"compris": ("SC4",)' not in (ROOT / "scripts" / "browser_nightly.py").read_text():
        bad.append("nightly suite")
    if 'nodefile.run([exe, "-e", BROWSER, f"http://127.0.0.1:{port}"]' not in Path(__file__).read_text():
        bad.append("the browser program is not run through nodefile from the repository (Codex, PR #121)")
    return not bad, f"problems {bad}"


def run(db: Path, real: bool = False, browser: bool = False) -> list[dict]:
    c = Ctx(db, real, browser)
    out = []
    for fn in CHECKS:
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": f"{detail} ({time.time() - t0:.1f} s)"})
    c.con.close()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args(argv)
    res = run(Path(a.db), a.real, a.browser or a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"])[:1500])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
