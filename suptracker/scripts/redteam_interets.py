"""Red team of « Je ne sais pas quoi faire », part 1 (owner, 2026-12-11): from Onisep's centres d'intérêt to the jobs, then
to the families of Parcoursup diplomas (suptracker/interets.py, GET /api/interets).

    python scripts/redteam_interets.py [--db data/suptracker.duckdb] [--real]

  IN1 the answer re-derived independently: each job's interests (own SQL, the catalogue's order), its families (own reading
      of an entry's key, the map layer's own type and mention group, the open routes of the job page only, a whole filière =
      its type, double licences and L.AS never a family), each family's count of jobs and of formations, the « general »
      flag from the served threshold
  IN2 the reading of a selection against this red team's own (exact fractions): every single interest, every pair, a
      seeded sample of triples, and crafted answers (ties, a small selection, a general family, « peu »)
  IN3 the owner's order: a job carrying all the ticked interests before one carrying two, then one; families of the best
      jobs first; a general family never among the named ones; counts add up
  IN4 hostile and privacy: an invalid selection reads None; the route takes no parameter, is shared-cached and carries no
      admission figure; every link opens a diploma page or the search with a type the map has
  IN5 the STAPS rule of the Onisep link: the one listed mention takes ALL its parcours sheets, licences only, no other
      licence gets a prefix match; on a rebuilt warehouse every STAPS licence is linked by it
  IN6 mutation test
  IN7 docs: README, CLAUDE.md, the test file and its CI duration
"""
from __future__ import annotations

import argparse
import itertools
import json
import random
import sys
import types
import unicodedata
from fractions import Fraction
from pathlib import Path
from urllib.parse import parse_qsl, unquote

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from suptracker import carte as CA  # noqa: E402
from suptracker import diplomes as D  # noqa: E402
from suptracker import interets as IN  # noqa: E402
from suptracker import onisep as ON  # noqa: E402

CHECKS = []
REF_VARIANTES = {"Double licence", "Licence Accès Santé (L.AS)"}       # this red team's own list
REF_STAPS = "Sciences et Techniques des Activités Physiques et Sportives"
FORBIDDEN_KEYS = ("taux", "acces", "zone", "chance", "proba", "rang", "mention_bac")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def rfold(s: str) -> str:
    t = unicodedata.normalize("NFD", (s or "").lower().replace("œ", "oe").replace("æ", "ae"))
    return "".join(ch if ch.isalnum() else " " for ch in t if unicodedata.category(ch) != "Mn")


class Ctx:
    def __init__(self, db: Path, real: bool):
        self.real = real
        self.con = duckdb.connect(str(db), read_only=True)
        self.p = IN.payload(self.con)

    def has(self) -> bool:
        return bool(self.p["metiers"])


# ------------------------------------------------------------------ IN1 independent derivation
def ref_codes(con, session: int, entree: str) -> list[str]:
    """This red team's own reading of an entry key (never parcours.entry_codes_sql)."""
    if entree.startswith("onisep:"):
        return [r[0] for r in con.execute("""SELECT DISTINCT l.cod_aff_form FROM core.onisep_link l WHERE l.session = ? AND l.for_id = ?
            AND l.cod_aff_form IN (SELECT cod_aff_form FROM core.formation_year WHERE session = ?)""",
                                          [session, entree[len("onisep:"):], session]).fetchall()]
    parts = entree.split(":")
    assert parts[0] == "ps"
    fili = parts[1]
    rows = con.execute("SELECT cod_aff_form, coalesce(fil_lib_voe_acc, ''), coalesce(form_lib_voe_acc, '') FROM core.formation_year "
                       "WHERE session = ? AND fili = ?", [session, fili]).fetchall()
    rest = entree[len("ps:" + fili):]
    out = []
    for cod, fil, form in rows:
        if rest == "" or rest == ":" + fil or rest == f":{fil}:{form}":
            out.append(cod)
    return out


REF_ECOLES = {"ingenieur": ("diplome d ingenieur", False, "diplôme d'ingénieur"),            # rule: (start of the folded
              "commerce": ("diplome", False, "diplôme d'école de commerce"),                  # step, generic name)
              "iep": ("diplome de l institut d etudes politiques", False, "diplôme d'institut d'études politiques (IEP)")}
REF_PART = 0.80


def ref_plat(s) -> str:
    t = unicodedata.normalize("NFKD", (s or "").replace("’", "'"))
    t = "".join(ch.lower() if ch.isascii() and ch.isalnum() else " " for ch in t if not unicodedata.combining(ch))
    return " ".join(t.split())


def ref_ouvertes(routes: list[dict], info: dict, codes) -> set[str]:
    """This red team's own reading of « the routes the job page shows open » (Codex, PR #202): steps named as the page names
    them, routes with the same formations and the same steps as ONE route (the first one's places), by places then label,
    open while the routes before gather less than REF_PART of the places. Never parcours.merge_routes."""
    groupes: dict = {}
    for r in routes:
        pas = [ref_plat(x["libelle"]) for x in r["etapes"]]
        ecole = REF_ECOLES.get(r.get("regle"))
        if ecole and pas and (pas[-1] == ecole[0] or pas[-1].startswith(ecole[0] + " ")):
            pas[-1] = ref_plat(ecole[2])
        groupes.setdefault((codes(r["entree"]), tuple(pas)), []).append(r["entree"])
    lignes = []
    for es in groupes.values():
        noms = sorted({info[e][0] if e in info else e for e in es}, key=ref_plat)
        nom = noms[0]
        if len(es) > 1:
            tetes = set()
            for x in noms:
                for mot in (" parcours ", " option "):
                    i = x.find(mot)
                    j = min([k for k in (x.find(" parcours "), x.find(" option ")) if k > 0], default=-1)
                    if i > 0 and i == j:
                        tetes.add(x[:i])
                        break
                else:
                    tetes.add(None)
            if len(tetes) == 1 and None not in tetes:
                nom = tetes.pop()
        lignes.append(((info[es[0]][1] or 0) if es[0] in info else 0, ref_plat(nom), es))
    lignes.sort(key=lambda x: (-x[0], x[1]))
    total, cumul, out = sum(x[0] for x in lignes), 0, set()
    for places, _nom, es in lignes:
        if total == 0 or cumul < REF_PART * total:
            out |= set(es)
        cumul += places
    return out


def ref_payload(con) -> dict:
    by_dip, session, _ = CA.once(CA._LAYER, CA._fingerprint(con), lambda: CA._layer(con))
    pages: dict = {}                  # code -> [(type, group)] in the layer's own words
    members: dict = {}
    type_codes: dict = {}
    for d, rows in by_dip.items():
        for x in rows:
            if not x.get("stats"):
                continue
            type_codes.setdefault(d, set()).add(x["cod_aff_form"])
            for g in [x["groupe"]] + ([x["groupe2"]] if x.get("groupe2") else []):
                pages.setdefault(x["cod_aff_form"], set()).add((d, g))
                members.setdefault((d, g), set()).add(x["cod_aff_form"])
    statut = dict(con.execute("SELECT met_id, statut FROM core.parcours_metier").fetchall())
    fam_of: dict = {}
    cache: dict = {}
    info = {e: (lab, places) for e, lab, places in con.execute("SELECT entree, libelle, places FROM core.parcours_entree").fetchall()}
    ecodes: dict = {}

    def codes_of(e):
        if e not in ecodes:
            ecodes[e] = frozenset(ref_codes(con, session, e))
        return ecodes[e]
    for mid, data in con.execute("SELECT met_id, data FROM core.parcours_metier").fetchall():
        fams = set()
        if statut[mid] == "postbac":
            for e in sorted(ref_ouvertes(json.loads(data)["routes"], info, codes_of)):
                if e not in cache:
                    cods = sorted(codes_of(e))
                    if e.startswith("ps:") and e.count(":") == 1:
                        ds = {d for c in cods for d, _g in pages.get(c, ())}
                        cache[e] = {(next(iter(ds)), None)} if len(ds) == 1 else set()
                    else:
                        cache[e] = {(d, g) for c in cods for d, g in pages.get(c, ()) if d not in REF_VARIANTES}
                fams |= cache[e]
        fam_of[mid] = fams
    labels: dict = {}
    for mid, _i, lab in con.execute("SELECT met_id, interet, libelle FROM core.onisep_metier_interet").fetchall():
        labels.setdefault(mid, set()).add(lab[:1].upper() + lab[1:])
    base: dict = {}
    for mid, fams in fam_of.items():
        for f in fams:
            base[f] = base.get(f, 0) + 1
    n = sum(1 for s in statut.values() if s == "postbac")
    return {"fam_of": fam_of, "labels": labels, "base": base, "n": n, "statut": statut,
            "n_formations": {**{k: len(v) for k, v in members.items()}, **{(d, None): len(v) for d, v in type_codes.items()}}}


@check("IN1 the answer re-derived independently: interests, families, counts of jobs and formations, the general flag")
def in1(c: Ctx):
    if not c.has():
        return True, "no Onisep jobs in this warehouse (nothing to check)"
    p, ref = c.p, ref_payload(c.con)
    bad = []
    names = [x[0] for x in p["interets"]]
    if names != sorted(names, key=lambda s: rfold(s)) or len(set(names)) != len(names):
        bad.append("interests not in French order or repeated")
    counts = {}
    fkey = [(f[0], f[1]) for f in p["familles"]]
    if len(set(fkey)) != len(fkey):
        bad.append("a family served twice")
    seen = set()
    for m in p["metiers"]:
        mid = m[0]
        seen.add(mid)
        if {names[i] for i in m[3]} != ref["labels"].get(mid, set()):
            bad.append(f"{mid}: interests")
        if m[2] != ref["statut"].get(mid):
            bad.append(f"{mid}: status {m[2]}")
        if {fkey[i] for i in m[4]} != ref["fam_of"].get(mid, set()):
            bad.append(f"{mid}: families {sorted(str(fkey[i]) for i in m[4])[:3]} vs {sorted(map(str, ref['fam_of'].get(mid, set())))[:3]}")
        for i in m[3]:
            counts[i] = counts.get(i, 0) + 1
    if seen != set(ref["statut"]):
        bad.append("jobs missing or added")
    if [x[1] for x in p["interets"]] != [counts.get(i, 0) for i in range(len(names))]:
        bad.append("number of jobs per interest")
    if p["n_parcours"] != ref["n"]:
        bad.append(f"n_parcours {p['n_parcours']} vs {ref['n']}")
    gen = 0
    for i, f in enumerate(p["familles"]):
        k = fkey[i]
        if f[6] != ref["base"].get(k, 0) or f[6] == 0:
            bad.append(f"{k}: base {f[6]} vs {ref['base'].get(k, 0)}")
        if f[5] != ref["n_formations"].get(k):
            bad.append(f"{k}: formations {f[5]} vs {ref['n_formations'].get(k)}")
        want = Fraction(f[6], p["n_parcours"]) >= Fraction(str(p["regles"]["generale"]))
        if f[7] is not want:
            bad.append(f"{k}: general flag")
        gen += f[7]
        if f[0] in REF_VARIANTES and f[1] is not None:      # the whole L.AS filière (health studies) is a family, a L.AS mention never
            bad.append(f"{k}: a variant served as a family")
    if set(fkey) != set(ref["base"]):
        bad.append("families served differ from the ones the jobs reach")
    return not bad, f"{len(p['metiers'])} jobs, {len(names)} interests, {len(fkey)} families ({gen} general), {p['n_parcours']} jobs with a route; {bad[:5]}"


# ------------------------------------------------------------------ IN2 the reading
def ref_lire(p: dict, sel: list[int]) -> dict:
    r = p["regles"]
    want = set(sel)
    hits = []
    for i, m in enumerate(p["metiers"]):
        k = sum(1 for x in set(m[3]) if x in want)
        if k:
            hits.append((i, k))
    hits.sort(key=lambda x: (-x[1], ON.fold(p["metiers"][x[0]][1]), p["metiers"][x[0]][0]))
    avec = [(i, k) for i, k in hits if p["metiers"][i][2] == "postbac"]
    fams = {}
    for i, k in avec:
        for f in p["metiers"][i][4]:
            fams.setdefault(f, []).append(k)
    named, general = [], []
    for f, ks in fams.items():
        fam = p["familles"][f]
        n, tier = len(ks), max(ks)
        if fam[7]:
            general.append([f, n])
            continue
        share, average = Fraction(n, len(avec)), Fraction(fam[6], p["n_parcours"])
        if len(avec) < r["petit"] or (n >= r["min_metiers"] and share > average):
            named.append((-tier, -Fraction(ks.count(tier), fam[6]), f, [f, tier, ks.count(tier), n]))
    named.sort(key=lambda x: x[:3])
    par = {}
    for _i, k in hits:
        par[k] = par.get(k, 0) + 1
    return {"metiers": [[i, k] for i, k in hits], "familles": [x[3] for x in named], "generales": sorted(general),
            "n": len(hits), "n_parcours": len(avec), "par_niveau": par,
            "peu": bool(hits) and Fraction(len(avec), len(hits)) < Fraction(str(r["peu"]))}


def crafted() -> list[tuple[dict, list[list[int]]]]:
    """Small answers built by hand: ties on the specificity, a small selection, a general family, « peu »."""
    reg = IN.regles()
    fam = lambda nom, base, gen=False: ["T", nom, nom, "/diplome/t/" + nom, "/#/recherche/x", 5, base, gen]  # noqa: E731
    out = []
    # 40 jobs with a route: families A (base 4), B (base 8), C (base 2), G general (base 30)
    jobs = []
    for i in range(40):
        ints = [0] if i < 20 else [1] if i < 30 else [0, 1] if i < 36 else [0, 1, 2]
        fams = [3] if i % 4 else [3, 0]
        if i in (1, 2, 3, 21, 22, 23, 31, 37):
            fams = sorted(set(fams + [1]))
        if i in (30, 32, 36, 38, 39):
            fams = sorted(set(fams + [2]))
        if i in (31, 33, 34):              # D: only two-interest jobs, all of its jobs (the tier must come before the ratio)
            fams = sorted(set(fams + [4]))
        if i == 35:                        # E: one job only (never named in a selection of 12 jobs or more)
            fams = sorted(set(fams + [5]))
        jobs.append([f"MET.{i}", f"Métier {chr(65 + i % 26)}{i}", "postbac", ints, fams])
    jobs += [[f"MET.{100 + i}", f"Ébéniste {i}", "sans_postbac", [2], []] for i in range(30)]
    base = [sum(1 for m in jobs if f in m[4]) for f in range(6)]
    p = {"interets": [["A", 0], ["B", 0], ["C", 0], ["D", 0]], "regles": reg, "n_parcours": 40, "metiers": jobs,
         "familles": [fam("A", base[0]), fam("B", base[1]), fam("C", base[2]), fam("G", base[3], True), fam("D", base[4]),
                       fam("E", base[5])]}
    out.append((p, [[0], [1], [2], [3], [0, 1], [1, 0], [0, 2], [0, 1, 2], [2, 1, 0], [3, 2], [1, 2], [2, 1]]))
    # ties: two families with the same n_tier / base, in the served order
    jobs2 = [[f"MET.{i}", "Même titre", "postbac", [0], [0, 1] if i < 6 else [2]] for i in range(20)]
    p2 = {"interets": [["A", 0], ["B", 0]], "regles": reg, "n_parcours": 60, "metiers": jobs2,
          "familles": [fam("A", 12), fam("B", 12), fam("C", 30)]}
    out.append((p2, [[0], [1]]))
    return out


@check("IN2 the reading of a selection against this red team's own: singles, pairs, sampled triples, crafted answers")
def in2(c: Ctx):
    bad, n = [], 0
    cases = list(crafted())
    if c.has():
        k = len(c.p["interets"])
        rng = random.Random(2027)
        sels = [[i] for i in range(k)] + [list(x) for x in itertools.combinations(range(k), 2)]
        triples = [list(x) for x in itertools.combinations(range(k), 3)]
        sels += rng.sample(triples, min(400, len(triples)))
        sels += [list(reversed(s)) for s in rng.sample(sels, min(40, len(sels)))]
        cases.append((c.p, sels))
    for p, sels in cases:
        for sel in sels:
            n += 1
            got, want = IN.lire(p, sel), ref_lire(p, sel)
            if got != want:
                diff = [k for k in want if got is None or got.get(k) != want[k]]
                bad.append(f"{sel}: {diff}")
    return not bad, f"{n} selections read; {bad[:4]}"


@check("IN3 the owner's order: all the ticked interests first, then two, then one; families of the best jobs first; general apart")
def in3(c: Ctx):
    bad, n = [], 0
    cases = list(crafted()) + ([(c.p, [[i] for i in range(len(c.p["interets"]))] +
                                 [list(x) for x in itertools.islice(itertools.combinations(range(len(c.p["interets"])), 3), 0, None, 37)])]
                                if c.has() else [])
    for p, sels in cases:
        for sel in sels:
            n += 1
            r = IN.lire(p, sel)
            tiers = [k for _i, k in r["metiers"]]
            if tiers != sorted(tiers, reverse=True) or any(not 1 <= k <= len(sel) for k in tiers):
                bad.append(f"{sel}: jobs not by number of ticked interests")
            for i, k in r["metiers"]:
                if k != len(set(sel) & set(p["metiers"][i][3])):
                    bad.append(f"{sel}: tier of a job")
            if len({i for i, _k in r["metiers"]}) != len(r["metiers"]) or r["n"] != len(r["metiers"]) or sum(r["par_niveau"].values()) != r["n"]:
                bad.append(f"{sel}: counts")
            ft = [x[1] for x in r["familles"]]
            if ft != sorted(ft, reverse=True):
                bad.append(f"{sel}: families not by their best jobs first")
            for f, tier, n_tier, tot in r["familles"]:
                jobs = [k for i, k in r["metiers"] if p["metiers"][i][2] == "postbac" and f in p["metiers"][i][4]]
                if p["familles"][f][7] or not jobs or max(jobs) != tier or jobs.count(tier) != n_tier or len(jobs) != tot:
                    bad.append(f"{sel}: family {f}")
            if any(not p["familles"][f][7] for f, _n in r["generales"]):
                bad.append(f"{sel}: a named family listed as general")
            if r["n_parcours"] != sum(1 for i, _k in r["metiers"] if p["metiers"][i][2] == "postbac"):
                bad.append(f"{sel}: jobs with a route")
    return not bad, f"{n} selections; {bad[:4]}"


# ------------------------------------------------------------------ IN4 hostile, privacy, links
@check("IN4 hostile and privacy: invalid selections, a parameter-less shared-cached route, no admission figure, links that open")
def in4(c: Ctx):
    bad = []
    for p in ([c.p] if c.has() else []) + [crafted()[0][0]]:
        for sel in ([], None, "0", 0, [0, 0], [-1], [len(p["interets"])], [True], [0.0], ["0"], [0, 1, 2, 3], {0}, [[0]], [None]):
            try:
                if IN.lire(p, sel) is not None:
                    bad.append(f"selection {sel!r} read")
            except Exception as e:  # noqa: BLE001
                bad.append(f"selection {sel!r} crashed: {type(e).__name__}")
    from suptracker import api as API
    from suptracker import cache as CACHE
    route = next((r for r in API.app.routes if getattr(r, "path", "") == "/api/interets"), None)
    if route is None or route.dependant.query_params or route.dependant.path_params or route.dependant.body_params:
        bad.append("the route is missing or takes a parameter")
    src = (ROOT / "suptracker" / "cache.py").read_text(encoding="utf-8")
    if 'r"/api/interets", PUBLIC' not in src or not hasattr(CACHE, "PUBLIC"):
        bad.append("no shared-cache policy")
    text = json.dumps(c.p, ensure_ascii=False)
    keys = set(c.p) | set(c.p.get("champs", {}).get("familles", [])) | set(c.p.get("champs", {}).get("metiers", [])) | set(c.p["regles"])
    if any(w in k for k in keys for w in FORBIDDEN_KEYS):
        bad.append(f"an admission word among the keys {sorted(keys)}")
    if len(text.encode()) > 400_000:
        bad.append(f"answer of {len(text.encode()) // 1024} KB")
    if c.has():
        cat = D._cat(c.con)
        urls = {D.url(*k) for k in cat["pages"]}
        types_ = {d for d, _g in cat["groups"]}
        for f in c.p["familles"]:
            if not ((f[1] is None and f[3] == "/diplomes") or f[3] in urls):
                bad.append(f"{f[2]}: page {f[3]}")
            if not f[4].startswith("/#/recherche/"):
                bad.append(f"{f[2]}: search link")
                continue
            q = dict(parse_qsl(unquote(f[4][len("/#/recherche/"):])))
            if q.get("d") != f[0] or f[0] not in types_ or (f[1] is None) != ("m" not in q) or (f[1] is not None and q["m"] != f"{f[0]}::{f[1]}"):
                bad.append(f"{f[2]}: search parameters {q}")
            if not f[2] or f[5] <= 0:
                bad.append(f"{f[2]}: name or count")
    return not bad, f"{bad[:5]}"


# ------------------------------------------------------------------ IN5 STAPS
@check("IN5 the STAPS rule: the listed mention takes all its parcours sheets, licences only, no other licence a prefix match")
def in5(c: Ctx):
    bad = []
    forms = [("F1", "licence mention sciences et techniques des activités physiques et sportives management du sport", "licence", None, None),
             ("F2", "licence mention sciences et techniques des activités physiques et sportives entrainement sportif", "licence", None, None),
             ("F3", "licence pro mention sciences et techniques des activités physiques et sportives animation", "licence pro", None, None),
             ("F4", "licence mention droit", "licence", None, None), ("F5", "licence mention droit français droit allemand", "licence", None, None),
             ("F6", "licence mention sciences pour la santé biologie", "licence", None, None)]
    idx = ON.index(forms)
    for fili in ("Licence", "Licence_Las"):
        if ON.match(idx, fili, REF_STAPS) != (["F1", "F2"], "licence_parcours"):
            bad.append(f"{fili}: {ON.match(idx, fili, REF_STAPS)}")
    if ON.match(idx, "Licence", "Droit") != (["F4"], "licence_mention"):
        bad.append("a licence with its own sheet")
    for other in ("Sciences pour la santé", "Droit français", "Sciences et Techniques"):
        if ON.match(idx, "Licence", other) != ([], "licence_sans_fiche"):
            bad.append(f"« {other} » took a prefix match")
    if ON.match(ON.index(forms[2:]), "Licence", REF_STAPS) != ([], "licence_sans_fiche"):
        bad.append("no parcours sheet: must stay without a sheet")
    if tuple(ON.LICENCE_PARCOURS) != (REF_STAPS,):
        bad.append(f"the list changed: {ON.LICENCE_PARCOURS} (a new mention needs the owner)")
    detail = ""
    if c.real:
        rows = c.con.execute("""SELECT regle, count(DISTINCT cod_aff_form) FROM core.onisep_link WHERE session = (SELECT max(session)
            FROM core.formation_year) AND programme = ? GROUP BY 1""", [REF_STAPS]).fetchall()
        got = dict(rows)
        if "licence_parcours" in got:
            if {k for k in got if k.startswith("licence")} != {"licence_parcours"}:   # another filière carrying the label keeps its own rule
                bad.append(f"STAPS licences linked otherwise: {got}")
            detail = f"real: {got['licence_parcours']} STAPS licences linked by the rule"
        else:
            detail = f"real: this warehouse was built before the rule ({got}): run the data workflow"
    return not bad, f"{bad[:4]} {detail}"


# ------------------------------------------------------------------ IN6 mutants
MUTANTS = [
    ("jobs by title only", "hits.sort(key=lambda x: (-x[1], ", "hits.sort(key=lambda x: (0, "),
    ("fewest ticked interests first", "hits.sort(key=lambda x: (-x[1], ", "hits.sort(key=lambda x: (x[1], "),
    ("a general family named", "        if fam[7]:\n            generales.append([f, n])\n        elif ", "        if "),
    ("families by raw count", "x, y = a[2] * p[\"familles\"][b[0]][6], b[2] * p[\"familles\"][a[0]][6]", "x, y = a[2], b[2]"),
    ("families: tier ignored", "        if a[1] != b[1]:\n            return b[1] - a[1]\n", ""),
    ("below-average family named", "n * p[\"n_parcours\"] > fam[6] * n_sel", "True"),
    ("a family of one job named", "(n >= MIN_METIERS and ", "(n >= 1 and "),
    ("small selection hides everything", "n_sel < PETIT or ", ""),
    ("jobs without a route counted in families", "if p[\"metiers\"][i][2] == \"postbac\"]\n    n_sel", "]\n    n_sel"),
    ("peu never said", "n_sel < PEU * len(hits)", "False"),
    ("four interests accepted", "1 <= len(choix) <= CHOIX_MAX", "1 <= len(choix) <= CHOIX_MAX + 1"),
    ("a repeated interest accepted", " or len(set(choix)) != len(choix)", ""),
    ("a boolean accepted", "type(i) is not int", "not isinstance(i, int)"),
    ("best tier is the last job's", "            if k > c[1]:\n                c[1], c[2] = k, 1\n            elif k == c[1]:\n                c[2] += 1\n",
     "            c[1], c[2] = k, c[2] + 1\n"),
    ("variants served as families", "if d not in VARIANTES]", "]", "real"),
    ("closed routes read too", "PA.open_entries(json.loads(data)[\"routes\"], info, codes)", "[r[\"entree\"] for r in json.loads(data)[\"routes\"]]", "real"),
    ("the flags stored before the merge read", "PA.open_entries(json.loads(data)[\"routes\"], info, codes)",
     "[r[\"entree\"] for r in json.loads(data)[\"routes\"] if r.get(\"principale\")]", "real"),
    ("routes ranked without being merged", "PA.open_entries(json.loads(data)[\"routes\"], info, codes)",
     "PA.open_entries(json.loads(data)[\"routes\"], info, {})", "real"),
    ("general threshold halved", "base[i] >= GENERALE * n", "base[i] >= GENERALE * n * 4", "real"),
    ("families no job starts from served", "if statut.get(mid) == \"postbac\" for k in keys}", "for k in keys}", "real"),
]


def load_mutant(src: str):
    m = types.ModuleType("suptracker.interets_mutant")
    m.__package__ = "suptracker"
    m.__file__ = str(ROOT / "suptracker" / "interets.py")
    sys.modules[m.__name__] = m
    try:
        exec(compile(src, m.__file__, "exec"), m.__dict__)
    finally:
        sys.modules.pop(m.__name__, None)
    return m


@check("IN6 mutation test: every seeded bug of the reading and of the answer is caught")
def in6(c: Ctx):
    global IN
    src = (ROOT / "suptracker" / "interets.py").read_text(encoding="utf-8")
    missed, real_in = [], IN
    skipped = 0
    for name, a, b, *need in MUTANTS:
        if need and not c.real:            # a bug of the answer's build shows only on a warehouse with variants and closed routes
            skipped += 1
            if a not in src:
                missed.append(f"{name} (text gone)")
            continue
        if a not in src:
            missed.append(f"{name} (text gone)")
            continue
        try:
            IN = load_mutant(src.replace(a, b, 1))
            saved = c.p
            if c.has():
                c.p = IN._build(c.con)
            caught = not (in1(c)[0] and in2(c)[0] and in3(c)[0] and in4(c)[0])
            c.p = saved
            if not caught:
                missed.append(name)
        except Exception as e:  # noqa: BLE001  (a crash is not a finding)
            missed.append(f"{name} (crashed: {type(e).__name__}: {e})")
        finally:
            IN = real_in
    return not missed, f"mutants caught {len(MUTANTS) - skipped - len(missed)}/{len(MUTANTS) - skipped} ({skipped} need the real warehouse); missed {missed}"


@check("IN7 docs: README, CLAUDE.md, the test file and its CI duration")
def in7(c: Ctx):
    bad = []
    if "redteam_interets" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append("README")
    if "redteam_interets" not in (ROOT.parent / "CLAUDE.md").read_text(encoding="utf-8"):
        bad.append("CLAUDE.md")
    if not (ROOT / "tests" / "test_interets.py").exists():
        bad.append("tests/test_interets.py")
    if "tests/test_interets.py" not in json.loads((ROOT / "tests" / "durations.json").read_text(encoding="utf-8")):
        bad.append("durations.json")
    return not bad, f"missing {bad}"


def run(db: Path, real: bool = False) -> list[dict]:
    c = Ctx(db, real)
    out = []
    for fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    c.con.close()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.db, a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"])
        print("       " + r["detail"])
    n = sum(r["ok"] for r in res)
    print(f"\n{n}/{len(res)} checks passed")
    return 0 if n == len(res) else 1


if __name__ == "__main__":
    sys.exit(main())
