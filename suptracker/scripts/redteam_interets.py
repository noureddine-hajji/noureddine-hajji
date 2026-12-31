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
  Part 2, the page (`#/interets`):
  IN8 the page's reading (interetsLire, interetsChoix, run in Node) equals the oracle on crafted answers, every single
      interest, a third of the pairs, 150 seeded triples; hostile stored choices cleaned as this red team's own rule
  IN9 wiring and wording: route, Explorer tab, closed analytics route, the home's fifth door (a link: the hero keeps the one
      primary action), the jobs page's link, ONE parameter-less request, no event, nothing stored outside the session,
      escaping, the ODbL credit, « pas des conseils ni des chances d'admission », vouvoiement
  IN10 mutation test of the twin (16 seeded bugs, built in memory)
  IN12 the phone's themes (interetsThemes, run in Node): every served interest in exactly one theme, in the page's order,
      a label no theme names under « Autres », never dropped; on real data none under « Autres » and every themed
      label served; 6 seeded bugs caught (built in memory)
  IN11 (--browser) light, dark and phone: the door opens the page, three ticks kept and a fourth refused, the jobs and the
      diplomas are the oracle's in its order, no percentage, controls >= 44 px, no horizontal scroll, 0 JS errors, no
      request carries a ticked interest, a diploma opens the search and « back » finds the ticks again
"""
from __future__ import annotations

import argparse
import itertools
import json
import random
import re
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
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
import nodefile  # noqa: E402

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
        self.real, self.db, self.browser = real, db, False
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


def ref_neuves(con) -> dict:
    """Audit 10, PR 3: the two new licences of the newest map, from its names alone (never parcours.carte_codes): {key: (type, group, codes)}."""
    import carte_ref
    if not carte_ref._newest(con):
        return {}
    out = {"LPS": ("Licence Portail Santé (LPS)", None, set()), "LPE": ("Licence", "Professorat des Ecoles", set())}
    autres = carte_ref.seconds(con)                # owner, 2026-12-25: another number of a formation is not one more formation
    for cod, nom in con.execute("SELECT cod_aff_form, nom_long FROM core.carto_nouvelle WHERE apprentissage IS NOT TRUE").fetchall():
        if cod in autres:
            continue
        t = ref_plat(nom)
        if "licence portail sante" in t:
            out["LPS"][2].add(cod)
        elif "licence professorat des ecoles" in t and t.startswith("licence "):
            out["LPE"][2].add(cod)
    return {k: v for k, v in out.items() if v[2]}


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
    neuves = ref_neuves(con)
    for mid, data in con.execute("SELECT met_id, data FROM core.parcours_metier").fetchall():
        fams, d_ = set(), json.loads(data)
        rs = d_["routes"]
        if "LPE" in neuves and "licence professorat des ecoles" in ref_plat(d_.get("acces")):
            statut[mid] = "postbac"
            fams.add(neuves["LPE"][:2])
        if "LPS" in neuves and any(r["entree"] in ("ps:PASS", "ps:Licence_Las") for r in rs):
            fams.add(neuves["LPS"][:2])                       # always open on the job page; the 80 % rule reads the counted routes
            rs = [r for r in rs if r["entree"] not in ("ps:PASS", "ps:Licence_Las")]
        if statut[mid] in ("postbac", "sans_postbac"):
            for e in sorted(ref_ouvertes(rs, info, codes_of)):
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
    # audit 11, PR 3: the routes of a job without studies after the bac are kept apart from the ones a job starts by
    suite_of = {mid: (fams if statut[mid] == "sans_postbac" else set()) for mid, fams in fam_of.items()}
    fam_of = {mid: (fams if statut[mid] == "postbac" else set()) for mid, fams in fam_of.items()}
    base: dict = {}
    base2: dict = {}
    for of, b in ((fam_of, base), (suite_of, base2)):
        for fams in of.values():
            for f in fams:
                b[f] = b.get(f, 0) + 1
    n = sum(1 for s in statut.values() if s == "postbac")
    return {"fam_of": fam_of, "suite_of": suite_of, "base2": base2, "labels": labels, "base": base, "n": n, "statut": statut,
            "n_formations": {**{k: len(v) for k, v in members.items()}, **{(d, None): len(v) for d, v in type_codes.items()},
                             **{v[:2]: len(v[2]) for v in neuves.values()}}}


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
        if {fkey[i] for i in m[5]} != ref["suite_of"].get(mid, set()):
            bad.append(f"{mid}: routes to go further")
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
        if f[8] != ref["base2"].get(k, 0):
            bad.append(f"{k}: jobs to go further {f[8]} vs {ref['base2'].get(k, 0)}")
        if f[6] != ref["base"].get(k, 0) or f[6] + f[8] == 0:
            bad.append(f"{k}: base {f[6]} vs {ref['base'].get(k, 0)}")
        if f[5] != ref["n_formations"].get(k):
            bad.append(f"{k}: formations {f[5]} vs {ref['n_formations'].get(k)}")
        want = Fraction(f[6], p["n_parcours"]) >= Fraction(str(p["regles"]["generale"]))
        if f[7] is not want:
            bad.append(f"{k}: general flag")
        gen += f[7]
        if f[0] in REF_VARIANTES and f[1] is not None:      # the whole L.AS filière (health studies) is a family, a L.AS mention never
            bad.append(f"{k}: a variant served as a family")
    if set(fkey) != set(ref["base"]) | set(ref["base2"]):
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
            named.append((-tier, -Fraction(ks.count(tier), fam[6] + r["lissage"]), f, [f, tier, ks.count(tier), n]))   # audit 8 (4th pass): smoothed
    named.sort(key=lambda x: x[:3])
    # audit 11, PR 3: the own diplomas of the jobs left without a named one; then the routes of the jobs without studies after the bac
    dits = {x[2] for x in named}
    seuls = {f for i, _k in avec if not any(g in dits for g in p["metiers"][i][4]) for f in p["metiers"][i][4] if not p["familles"][f][7]}
    suite: dict = {}
    for i, k in hits:
        for f in p["metiers"][i][5]:
            suite.setdefault(f, []).append(k)
    rang = lambda of, keep, col: [[f, max(ks), ks.count(max(ks)), len(ks)] for f, ks in sorted(((f, ks) for f, ks in of.items() if f in keep), key=lambda x: (  # noqa: E731
        -max(x[1]), -Fraction(x[1].count(max(x[1])), p["familles"][x[0]][col] + r["lissage"]), x[0]))]
    par = {}
    for _i, k in hits:
        par[k] = par.get(k, 0) + 1
    return {"metiers": [[i, k] for i, k in hits], "familles": [x[3] for x in named], "generales": sorted(general),
            "precis": rang(fams, seuls, 6), "apres": rang(suite, set(suite), 8), "n_apres": sum(1 for i, _k in hits if p["metiers"][i][5]),
            "n_sans": len([i for i, _k in hits if p["metiers"][i][2] == "sans_postbac"]),
            "n": len(hits), "n_parcours": len(avec), "par_niveau": par,
            "peu": bool(hits) and Fraction(len(avec), len(hits)) < Fraction(str(r["peu"]))}


def crafted() -> list[tuple[dict, list[list[int]]]]:
    """Small answers built by hand: ties on the specificity, a small selection, a general family, « peu »."""
    reg = IN.regles()
    fam = lambda nom, base, gen=False, suite=0: ["T", nom, nom, "/diplome/t/" + nom, "/#/recherche/x", 5, base, gen, suite]  # noqa: E731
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
        jobs.append([f"MET.{i}", f"Métier {chr(65 + i % 26)}{i}", "postbac", ints, fams, []])
    # hands-on jobs with routes to go further: A (served by the jobs with a route too), E and F (by these jobs only)
    jobs += [[f"MET.{100 + i}", f"Ébéniste {i}", "sans_postbac", [2] if i % 5 else [1, 2], [], [[], [0], [0, 6], [5], [6], []][i % 6]] for i in range(30)]
    suite = [sum(1 for m in jobs if f in m[5]) for f in range(7)]
    base = [sum(1 for m in jobs if f in m[4]) for f in range(6)]
    p = {"interets": [["A", 0], ["B", 0], ["C", 0], ["D", 0]], "regles": reg, "n_parcours": 40, "metiers": jobs,
         "familles": [fam("A", base[0], suite=suite[0]), fam("B", base[1]), fam("C", base[2]), fam("G", base[3], True), fam("D", base[4]),
                       fam("E", base[5], suite=suite[5]), fam("F", 0, suite=suite[6])]}
    out.append((p, [[0], [1], [2], [3], [0, 1], [1, 0], [0, 2], [0, 1, 2], [2, 1, 0], [3, 2], [1, 2], [2, 1]]))
    # ties: two families with the same n_tier / base, in the served order
    jobs2 = [[f"MET.{i}", "Même titre", "postbac", [0], [0, 1] if i < 6 else [2], []] for i in range(20)]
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
    # audit 8, fourth pass: the smoothing the owner left to SupCompass (« je te laisse évaluer le meilleur ordre »), measured
    if IN.regles().get("lissage") != 10:
        bad.append(("smoothing", IN.regles().get("lissage")))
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
        neufs = {v[:2] for v in ref_neuves(c.con).values()}                       # no diploma page yet (audit 10, PR 3): their search only
        types_ = {d for d, _g in cat["groups"]} | {d for d, _g in neufs}
        for f in c.p["familles"]:
            if not ((f[1] is None and f[3] == "/diplomes") or f[3] in urls or ((f[0], f[1]) in neufs and f[3] == "/diplomes")):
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
    ("families by raw count", "x, y = a[2] * (p[\"familles\"][b[0]][col] + LISSAGE), b[2] * (p[\"familles\"][a[0]][col] + LISSAGE)", "x, y = a[2], b[2]"),
    ("families not smoothed", "x, y = a[2] * (p[\"familles\"][b[0]][col] + LISSAGE), b[2] * (p[\"familles\"][a[0]][col] + LISSAGE)",
     "x, y = a[2] * p[\"familles\"][b[0]][col], b[2] * p[\"familles\"][a[0]][col]"),
    ("smoothing changed", "LISSAGE = 10 ", "LISSAGE = 0 "),
    ("families: tier ignored", "            if a[1] != b[1]:\n                return b[1] - a[1]\n", ""),
    ("below-average family named", "n * p[\"n_parcours\"] > fam[6] * n_sel", "True"),
    ("a family of one job named", "(n >= MIN_METIERS and ", "(n >= 1 and "),
    ("small selection hides everything", "n_sel < PETIT or ", ""),
    ("jobs without a route counted in families", "if p[\"metiers\"][i][2] == \"postbac\"]\n    n_sel", "]\n    n_sel"),
    ("peu never said", "n_sel < PEU * len(hits)", "False"),
    ("four interests accepted", "1 <= len(choix) <= CHOIX_MAX", "1 <= len(choix) <= CHOIX_MAX + 1"),
    ("a repeated interest accepted", " or len(set(choix)) != len(choix)", ""),
    ("a boolean accepted", "type(i) is not int", "not isinstance(i, int)"),
    ("best tier is the last job's", "                if k > c[1]:\n                    c[1], c[2] = k, 1\n                elif k == c[1]:\n                    c[2] += 1\n",
     "                c[1], c[2] = k, c[2] + 1\n"),
    ("variants served as families", "if d not in VARIANTES]", "]", "real"),
    ("closed routes read too", "PA.open_entries(rs, info, codes)", "[r[\"entree\"] for r in rs]", "real"),
    ("the flags stored before the merge read", "PA.open_entries(rs, info, codes)",
     "[r[\"entree\"] for r in rs if r.get(\"principale\")]", "real"),
    ("routes ranked without being merged", "PA.open_entries(rs, info, codes)",
     "PA.open_entries(rs, info, {})", "real"),
    ("the new licences no family", "for entree, cods in PA.carte_codes(con)[0].items():", "for entree, cods in ():", "real"),
    ("only the jobs with a route counted as without studies", 'sum(1 for i, _k in hits if p["metiers"][i][2] == "sans_postbac")', "len(suite)"),
    ("a job left without its diploma", "precis = trie([[f, cnt[f][1], cnt[f][2], cnt[f][0]] for f in muets], 6)", "precis = []"),
    ("every other diploma listed again", "if not nommees & set(p[\"metiers\"][i][4]) for f", "for f"),
    ("a general family among the precise ones", " for f in p[\"metiers\"][i][4] if not p[\"familles\"][f][7]}", " for f in p[\"metiers\"][i][4]}"),
    ("hands-on routes dropped", "compte(suite, 5)", "compte([], 5)"), ("hands-on routes ranked on the other count", ".items()], 8)", ".items()], 6)"),
    ("hands-on jobs mixed with the others", 'if statut == "postbac" else []\n        apres', 'if statut != "x" else []\n        apres', "real"),
    ("general threshold halved", "base[i] >= GENERALE * n", "base[i] >= GENERALE * n * 4", "real"),
    ("hands-on jobs counted as the others", "GENERALE * n, base_apres[i]]", "GENERALE * n, base[i]]", "real"),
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
    if "redteam_interets" not in memoire.texte():
        bad.append("CLAUDE.md")
    if not (ROOT / "tests" / "test_interets.py").exists():
        bad.append("tests/test_interets.py")
    if "tests/test_interets.py" not in json.loads((ROOT / "tests" / "durations.json").read_text(encoding="utf-8")):
        bad.append("durations.json")
    return not bad, f"missing {bad}"


# ------------------------------------------------------------------------------------------------ part 2: the page (IN8-IN12)
JS = ROOT / "suptracker" / "static" / "app.js"
TWIN = r"""
const fs = require('fs');
const fmt = (n) => String(n), esc = (s) => String(s);
__SRC__
const jobs = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
const out = jobs.map(([p, sels]) => sels.map((s) => { const c = interetsChoix(p, s); return [c, c.length ? interetsLire(p, c) : null]; }));
console.log(JSON.stringify(out));
"""


def js_fn(js: str, name: str) -> str:
    """A top-level function of the page, up to its closing brace at column 0."""
    i = js.index(f"\nfunction {name}(")
    return js[i: js.index("\n}\n", i) + 3]


def twin_src(js: str) -> str:
    i = js.index("const INT_MAX = ")
    return js[i: js.index("\n", i) + 1] + js_fn(js, "interetsChoix") + js_fn(js, "interetsLire")


def twin_run(src: str, jobs: list) -> list | None:
    """[[cleaned selection, reading or None]] per (payload, selections), by the page's own functions in Node."""
    import os
    import shutil
    import tempfile
    node = shutil.which("node")
    if not node:
        return None
    fd, path = tempfile.mkstemp(suffix=".json", prefix="rt_int_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(jobs, fh)
        r = nodefile.run([node, "-e", TWIN.replace("__SRC__", src), path], capture_output=True, text=True, timeout=300)
    finally:
        os.unlink(path)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


def twin_jobs(c: Ctx) -> list:
    jobs = []
    for p, sels in crafted():                 # the answer serves its jobs by (title, id): the page's order of equal jobs
        jobs.append([{**p, "metiers": sorted(p["metiers"], key=lambda m: (rfold_key(m[1]), m[0]))}, sels])
    if c.has():
        n = len(c.p["interets"])
        rnd = random.Random(2027)
        sels = [[i] for i in range(n)] + [list(x) for x in itertools.combinations(range(n), 2)][::3]
        sels += [rnd.sample(range(n), 3) for _ in range(150)] if n >= 3 else []
        jobs.append([c.p, sels])
    return jobs


def twin_diff(c: Ctx, src: str) -> list | None:
    jobs = twin_jobs(c)
    got = twin_run(src, jobs)
    if got is None:
        return None
    bad = []
    for (p, sels), rows in zip(jobs, got):
        for s, (clean, lec) in zip(sels, rows):
            want = IN.lire(p, s)
            if clean != s or want is None or lec is None:
                bad.append(("selection", s, clean))
                continue
            lec["par_niveau"] = {int(k): v for k, v in lec["par_niveau"].items()}
            if lec != want:
                bad.append((s, [k for k in want if lec.get(k) != want[k]]))
    # stored selections are never trusted: the page's cleaner against hostile values
    p = jobs[0][0]
    hostile = [["0"], [0, 0, 1], [-1, 0], [99, 1], [0.5], [True], None, "012", {"0": 1}, [0, 1, 2, 3][: len(p["interets"]) + 1]]
    got = twin_run(src, [[p, hostile]])
    n = len(p["interets"])
    for h, (clean, _lec) in zip(hostile, got[0]):
        ref = []
        for x in h if isinstance(h, list) else []:
            if type(x) is int and 0 <= x < n and x not in ref and len(ref) < IN.CHOIX_MAX:
                ref.append(x)
        if clean != ref:
            bad.append(("hostile", h, clean, ref))
    return bad


@check("IN8 the page's reading (interetsLire, interetsChoix) equals the oracle: crafted answers, singles, pairs, sampled triples, hostile stored choices")
def in8(c: Ctx):
    js = JS.read_text(encoding="utf-8")
    if c.has():
        key = [(rfold_key(m[1]), m[0]) for m in c.p["metiers"]]
        if key != sorted(key):
            return False, "the served jobs are not in the reading's order of equal jobs (title, id): the page sorts by index"
    bad = twin_diff(c, twin_src(js))
    if bad is None:
        return True, "skipped (no node)"
    return not bad, f"{sum(len(s) for _p, s in twin_jobs(c))} selections; {bad[:3]}"


def rfold_key(s: str) -> str:
    from suptracker.onisep import fold
    return fold(s)


WIRING = [
    ("the route", 'if (a === "interets") return await viewInterets();'),
    ("the tab (Explorer)", 'interets: "home" }'),
    ("the closed analytics route name", 'interets: "interets" }'),
    ("the home door", '<a class="door door-wide" href="#/interets">'),
    ("the jobs page's link", '<p class="small liens-rang"><a href="#/interets">Vous ne savez pas quoi faire ?'),
    ("the one request, without a parameter", 'INTERETS = await api("/api/interets");'),
    ("a stored choice never trusted", 'let sel = interetsChoix(p, stored);'),
    ("the click handler on the page's own section (Codex)", 'el.querySelector("#int-form").addEventListener("click", (e) => {'),
    ("the themes are ours, the labels Onisep's, said", "les thèmes sont de SupCompass, les centres d'intérêt de l'Onisep."),
    ("the phone's folded themes", '${phone ? `<p class="small muted">Rangés par thèmes'),
    ("the wide screen's one list", ': `<div class="obs-pills mt-pills int-pick" role="group" aria-label="Centres d\'intérêt">${order.map(([i]) => pill(i)).join("")}</div>`}'),
    ("the ODbL credit", "Source : Onisep, Idéo (licence ODbL)"),
    ("not advice, not chances", "pas des conseils ni des chances d'admission"),
    ("the choices stay in the browser, said", "Vos choix restent dans ce navigateur."),
    ("general routes apart", "<h3>Des voies qui mènent à beaucoup de métiers</h3>"),
    ("few routes said", "Les autres s'apprennent par d'autres voies : lycée professionnel, apprentissage, école ou concours."),
    ("MonProjetSup named", '<a href="https://app.avenirs.onisep.fr/" target="_blank" rel="noopener">MonProjetSup, le service public de l\'Onisep ↗</a>'),
    ("hands-on jobs first for a bac pro", 'const avant = lec.peu || (store.get("profile", {}) || {}).serie === "bp";'),
]


@check("IN9 wiring and wording: route, tab, closed analytics route, home door (a link, one primary action kept), credit, no figure of admission, escaping")
def in9(c: Ctx):
    js = JS.read_text(encoding="utf-8")
    bad = [name for name, text in WIRING if text not in js]
    from suptracker import analytics as AN
    if "interets" not in AN.ROUTES:
        bad.append("analytics.ROUTES")
    i = js.index("\nfunction viewHome(")
    home = js[i: js.index("\n}\n", i)]
    if home.count('<a class="door') != 5 or home.count("primary") != 0 or "homeCta()" not in home:
        bad.append("the home: five doors, the hero's one primary action")
    i = js.index("// ---- « Je ne sais pas quoi faire »")
    block = js[i: js.index("\n// ---- ", i)]            # up to the next page's own section
    if block.count("api(") != 1 or "fetch(" in block or "track(" in block or "localStorage" in block or block.count("lsStore()") != 1 \
            or 'JSON.parse(lsStore().getItem("pistes"))' not in block:            # PR 6.2: the kept diplomas, and nothing else
        bad.append("the page: one parameter-less request, no event, no stored key outside the session")
    if "el.addEventListener(" in block or "$view.addEventListener(" in block or "document.addEventListener(" in block:
        bad.append("a listener on an element that outlives the page: one more per visit (Codex)")
    for raw in ("${fam[2]}", "${m[1]}", "${lab}", "${fam[3]}", "${fam[4]"):
        if raw in block:
            bad.append(f"unescaped {raw}")
    low = block.lower()
    for word in ("taux d'accès", "probabilit", "vous serez", "nous vous conseillons", "fait pour vous", " tu ", " ton ", " tes "):
        if word in low:
            bad.append(f"wording: {word!r}")
    css = (ROOT / "suptracker" / "static" / "style.css").read_text(encoding="utf-8")
    if ".int-more > summary { min-height: 44px;" not in css or ".door-wide { grid-column: 1 / -1;" not in css:
        bad.append("style: folded lists' 44 px summary, the wide door")
    if ".int-theme > summary { min-height: 44px;" not in css:
        bad.append("style: a theme's 44 px summary")
    if "const phone = narrow();" not in block:
        bad.append("themes on a phone only (narrow())")
    if "${esc(name)}" not in block or "${name}" in block:
        bad.append("a theme's name written without esc()")
    return not bad, f"missing {bad}"


JS_MUTANTS = [
    ("jobs in the served order only", "hits.sort((a, b) => b[1] - a[1] || a[0] - b[0]);", "hits.sort((a, b) => a[0] - b[0]);"),
    ("fewest ticked interests first", "hits.sort((a, b) => b[1] - a[1] || a[0] - b[0]);", "hits.sort((a, b) => a[1] - b[1] || a[0] - b[0]);"),
    ("jobs without a route counted", 'hits.filter(([i]) => p.metiers[i][2] === "postbac")', "hits.slice()"),
    ("a general family named", "if (fam[7]) generales.push([f, n]);\n    else if", "if"),
    ("below-average family named", "n * p.n_parcours > fam[6] * nSel", "true"),
    ("a family of one job named", "n >= R.min_metiers", "n >= 1"),
    ("small selection hides families", "nSel < R.petit || ", ""),
    ("families: tier ignored", "rows.sort((a, b) => b[1] - a[1] || ", "rows.sort((a, b) => "),
    ("families not smoothed (page)", "(p.familles[a[0]][col] + R.lissage) - a[2] * (p.familles[b[0]][col] + R.lissage)", "p.familles[a[0]][col] - a[2] * p.familles[b[0]][col]"),
    ("families by raw count", "b[2] * (p.familles[a[0]][col] + R.lissage) - a[2] * (p.familles[b[0]][col] + R.lissage)", "b[2] - a[2]"),
    ("families: least specific first", "b[2] * (p.familles[a[0]][col] + R.lissage) - a[2] * (p.familles[b[0]][col] + R.lissage)", "a[2] * (p.familles[b[0]][col] + R.lissage) - b[2] * (p.familles[a[0]][col] + R.lissage)"),
    ("best tier is the last job's", "if (k > c[1]) { c[1] = k; c[2] = 1; } else if (k === c[1]) c[2] += 1;", "c[1] = k; c[2] = 1;"),
    ("a job left without its diploma (page)", "if (!p.familles[f][7]) muets.add(f);", ""), ("every other diploma listed again (page)", "if (!p.metiers[i][4].some((f) => nommees.has(f))) ", ""),
    ("hands-on routes dropped (page)", "compte(suite, 5)", "compte([], 5)"), ("hands-on routes on the other count (page)", "[f, c[1], c[2], c[0]]), 8);", "[f, c[1], c[2], c[0]]), 6);"),
    ("peu never said", "hits.length > 0 && nSel < R.peu * hits.length", "false"),
    ("four interests kept", "out.length < INT_MAX", "out.length < INT_MAX + 1"),
    ("a repeated interest kept", " && !out.includes(x)", ""),
    ("an unknown interest kept", " && x < p.interets.length", ""),
    ("a non-integer kept", "Number.isInteger(x) && ", "typeof x === 'number' && "),
]


@check("IN10 mutation test of the page's reading: every seeded bug of the twin is caught (built in memory)")
def in10(c: Ctx):
    src = twin_src(JS.read_text(encoding="utf-8"))
    if twin_run("function interetsChoix() { return []; } function interetsLire() { return null; }", []) is None:
        return True, "skipped (no node)"
    missed = []
    for name, a, b in JS_MUTANTS:
        if a not in src:
            missed.append(f"{name} (text gone)")
            continue
        try:
            if not twin_diff(c, src.replace(a, b, 1)):
                missed.append(name)
        except RuntimeError:
            pass                                   # a mutant that does not run is caught
    return not missed, f"mutants caught {len(JS_MUTANTS) - len(missed)}/{len(JS_MUTANTS)}; missed {missed}"


THEMES = r"""
const fs = require('fs');
const FR_COLL = new Intl.Collator("fr");
__SRC__
const ps = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
console.log(JSON.stringify({ table: INT_THEMES, autres: INT_AUTRES, out: ps.map((p) => interetsThemes(p)) }));
"""


def themes_src(js: str) -> str:
    i = js.index("const INT_THEMES = [")
    return js[i: js.index("\nfunction interetsThemes(", i)] + js_fn(js, "interetsThemes")


def themes_run(src: str, payloads: list) -> dict | None:
    import os
    import shutil
    import tempfile
    node = shutil.which("node")
    if not node:
        return None
    fd, path = tempfile.mkstemp(suffix=".json", prefix="rt_int_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payloads, fh)
        r = nodefile.run([node, "-e", THEMES.replace("__SRC__", src), path], capture_output=True, text=True, timeout=120)
    finally:
        os.unlink(path)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


def themes_bad(c: Ctx, src: str) -> list | None:
    """What is wrong with the phone's themes: this red team's own reading of the page's table, label by label."""
    got = themes_run(src, [{"interets": []}])
    if got is None:
        return None
    table, autres = got["table"], got["autres"]
    labs = [lab for _n, ls in table for lab in ls]
    bad = []
    if len(set(labs)) != len(labs) or len({n for n, _l in table} | {autres}) != len(table) + 1 or any(not ls for _n, ls in table):
        bad.append("the table: a label in two themes, a theme named twice or an empty theme")
    crafted_ = [{"interets": [[lab, 1] for lab in reversed(labs)] + [["Zèbre <b>inconnu</b>", 1], ["À part", 1]]},
                {"interets": [[labs[-1], 1], ["Seul", 1], [labs[0], 1]]},
                {"interets": [["Un", 1]]}]
    ps = crafted_ + ([c.p] if c.p["interets"] else [])
    outs = themes_run(src, ps)["out"]
    theme_of = {lab: n for n, ls in table for lab in ls}
    names = [n for n, _l in table] + [autres]
    key = lambda s: (rfold_key(s), s)  # noqa: E731
    for k, (p, out) in enumerate(zip(ps, outs)):
        want: dict[str, list[int]] = {}
        for i, x in enumerate(p["interets"]):
            want.setdefault(theme_of.get(x[0], autres), []).append(i)
        ref = [[n, sorted(want[n], key=lambda i: key(p["interets"][i][0]))] for n in names if n in want]
        if [[n, sorted(ids)] for n, ids in out] != [[n, sorted(ids)] for n, ids in ref]:
            bad.append((k, "an interest dropped, repeated or under another theme"))
        elif out != ref and any([rfold_key(p["interets"][i][0]) for i in a[1]] != [rfold_key(p["interets"][i][0]) for i in b[1]] for a, b in zip(out, ref)):
            bad.append((k, "order inside a theme"))
    if c.real and c.p["interets"]:
        served = {x[0] for x in c.p["interets"]}
        out = outs[-1]
        if any(n == autres for n, _ids in out):
            bad.append(("real", "a served interest no theme names", sorted(served - set(labs))[:3]))
        if set(labs) - served:
            bad.append(("real", "a themed label Onisep does not publish", sorted(set(labs) - served)[:3]))
        if max(len(ids) for _n, ids in out) > 6 or len(out) > 10:
            bad.append(("real", "a theme as long as the list, or as many themes as a screen"))
    return bad


THEME_MUTANTS = [
    ("an unknown label dropped", "of.has(lab) ? of.get(lab) : INT_THEMES.length", "of.has(lab) ? of.get(lab) : 0, of.has(lab) ? of.get(lab) : INT_THEMES.length + 1"),
    ("an unknown label under the first theme", ": INT_THEMES.length][1].push(i)", ": 0][1].push(i)"),
    ("empty themes kept", "return out.filter((t) => t[1].length);", "return out;"),
    ("served order instead of the page's", ".sort((a, b) => FR_COLL.compare(a[1], b[1]))\n", "\n"),
    ("a label written otherwise", '"J\'aime la nature"', '"J\'aime la Nature"'),
    ("a label in two themes", '["Bouger, sport, sensations", ["J\'adore conduire", ', '["Bouger, sport, sensations", ["J\'aime la nature", "J\'adore conduire", '),
]


@check("IN12 the phone's themes: every served interest in exactly one theme and in the page's order, an unknown label under « Autres », real labels all themed; seeded bugs caught")
def in12(c: Ctx):
    src = themes_src(JS.read_text(encoding="utf-8"))
    bad = themes_bad(c, src)
    if bad is None:
        return True, "skipped (no node)"
    if bad:
        return False, f"problems {bad[:3]}"
    missed = []
    for name, a, b in THEME_MUTANTS:
        if a not in src:
            missed.append(f"{name} (text gone)")
            continue
        try:
            if not themes_bad(c, src.replace(a, b, 1)):
                missed.append(name)
        except (RuntimeError, IndexError, KeyError, TypeError):
            pass                                   # a mutant that does not run is caught
    # two of them are visible on real labels only (the table still partitions crafted ones)
    real_only = {"a label written otherwise"}
    missed = [m for m in missed if c.real or m not in real_only]
    return not missed, f"{len(c.p['interets'])} interests; mutants caught {len(THEME_MUTANTS) - len(missed)}/{len(THEME_MUTANTS)}; missed {missed}"


BROWSER = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const [base, picks] = [process.argv[2], JSON.parse(process.argv[3])];
  const b = await chromium.launch(); const errs = []; const out = {};
  for (const [name, opts] of [['light', { viewport: { width: 1280, height: 900 } }], ['dark', { viewport: { width: 1280, height: 900 }, colorScheme: 'dark' }],
                              ['phone', { ...devices['Pixel 5'] }]]) {
    const ctx = await b.newContext(opts); const p = await ctx.newPage(); const asked = [];
    await ctx.route(/tile\.openstreetmap\.org/, (r) => r.fulfill({ status: 204, body: '' }));   // the map's tiles: another host, never asked from a test
    p.on('pageerror', (e) => errs.push(name + ' ' + e.message)); p.on('console', (m) => { if (m.type() === 'error') errs.push(name + ' ' + m.text()); });
    p.on('request', (r) => { const u = new URL(r.url()); if (u.pathname.startsWith('/api/')) asked.push([r.method(), u.pathname + u.search, r.postData() || '']); });
    await p.goto(base + '/#/'); await p.waitForSelector('a.door[href="#/interets"]');
    await p.click('a.door[href="#/interets"]'); await p.waitForSelector('[data-int]', { state: 'attached', timeout: 60000 });
    out[name + '0'] = await p.evaluate(() => ({ themes: [...document.querySelectorAll('.int-theme')].map((d) => d.open), form: document.querySelector('#int-form').getBoundingClientRect().height, vh: innerHeight,
      shown: [...document.querySelectorAll('[data-int]')].filter((e) => e.checkVisibility()).length, all: document.querySelectorAll('[data-int]').length }));
    for (const i of picks) {                                 // on a phone the interest sits in a folded theme: the student opens it first
      const closed = await p.evaluate((i) => { const d = document.querySelector(`[data-int="${i}"]`).closest('details'); return !!d && !d.open; }, i);
      if (closed) await p.click(`details.int-theme:has([data-int="${i}"]) > summary`);
      await p.click(`[data-int="${i}"]`);
    }
    const extra = await p.evaluate((picks) => { const x = [...document.querySelectorAll('[data-int]')].find((e) => !picks.includes(Number(e.dataset.int))); x.click(); return x.getAttribute('aria-pressed'); }, picks);
    await p.waitForTimeout(300);
    out[name] = await p.evaluate(() => ({
      h1: [...document.querySelectorAll('h1')].map((e) => e.textContent), title: document.title,
      hs: document.documentElement.scrollWidth > document.documentElement.clientWidth,
      tab: [...document.querySelectorAll('[data-tab][aria-current]')].map((e) => e.dataset.tab),
      pressed: [...document.querySelectorAll('[data-int][aria-pressed="true"]')].map((e) => Number(e.dataset.int)),
      jobs: [...document.querySelectorAll('#int-metiers .int-jobs a')].map((e) => e.getAttribute('href')),
      heads: [...document.querySelectorAll('#int-metiers h3')].map((e) => e.textContent),
      fams: [...document.querySelectorAll('#int-out .int-fam strong')].map((e) => e.textContent),
      links: [...document.querySelectorAll('#int-out .int-fam a')].map((e) => e.getAttribute('href')),
      small: [...document.querySelectorAll('.int-pick button, .int-more > summary, .int-theme > summary')].filter((e) => { const h = e.getBoundingClientRect().height; return h > 0 && h < 43.5; }).length,
      counts: [...document.querySelectorAll('.int-theme')].map((d) => [d.querySelectorAll('[data-int][aria-pressed="true"]').length, d.querySelector('[data-int-n]').textContent, d.open]),
      text: document.querySelector('#view').innerText }));
    out[name].extra = extra; out[name].asked = asked.slice();
    if (name === 'phone') {                                  // coming back to the page: the themes holding a tick are open, the others folded
      await p.reload(); await p.waitForSelector('[data-int][aria-pressed="true"]', { state: 'attached', timeout: 60000 });
      out.reopened = await p.evaluate(() => [...document.querySelectorAll('.int-theme')].map((d) => [d.querySelectorAll('[data-int][aria-pressed="true"]').length, d.open]));
    }
    if (name === 'light') {
      await p.click('#int-out .int-fam a'); await p.waitForFunction(() => /formations? correspondant|Aucune formation/.test(document.body.innerText), null, { timeout: 90000 });
      out.search = await p.evaluate(() => [location.hash, document.querySelector('h1').textContent]);
      await p.goBack(); await p.waitForSelector('[data-int][aria-pressed="true"]', { timeout: 60000 });
      out.back = await p.evaluate(() => [...document.querySelectorAll('[data-int][aria-pressed="true"]')].map((e) => Number(e.dataset.int)));
      // back on the page after another one: ONE redraw per click (a listener left on #view would add one per visit, Codex)
      out.redraws = await p.evaluate(async () => {
        let n = 0; const o = new MutationObserver((rs) => { n += rs.filter((r) => r.target.id === 'int-out' && r.addedNodes.length).length; });
        o.observe(document.querySelector('#int-out'), { childList: true });
        document.querySelector('[data-int][aria-pressed="true"]').click();
        await new Promise((r) => setTimeout(r, 200)); o.disconnect(); return n; });
    }
    await ctx.close();
  }
  out.errs = errs; console.log(JSON.stringify(out)); await b.close();
})();
"""


@check("IN11 browser (--browser): light, dark, phone: the door, three ticks and a refused fourth, the oracle's jobs and diplomas in its order, nothing sent, a diploma opens the search")
def in11(c: Ctx):
    import os
    import shutil
    import redteam_diplomes as RD
    node_ = shutil.which("node")
    if not c.browser or not node_:
        return True, "skipped (no --browser)"
    p = c.p
    best = None                                             # a selection with three tiers of jobs and a general family
    for sel in itertools.combinations(range(len(p["interets"])), 3):
        r = IN.lire(p, list(sel))
        if len(r["par_niveau"]) == 3 and r["familles"] and r["generales"]:
            best = (list(sel), r)
            break
    if best is None:
        return False, "no selection with three tiers"
    sel, r = best
    with RD.server(c.db) as base:
        tmp = Path(__file__).with_name(f".in11_{os.getpid()}.js")
        tmp.write_text(BROWSER)
        try:
            run_ = __import__("subprocess").run([node_, str(tmp), base, json.dumps(sel)], capture_output=True, text=True, timeout=400, cwd=str(ROOT))
        finally:
            tmp.unlink(missing_ok=True)
    if run_.returncode:
        return False, run_.stderr[-400:]
    m = json.loads(run_.stdout.strip().splitlines()[-1])
    bad = []
    from urllib.parse import quote
    want_jobs = [f"#/metiers/{quote(p['metiers'][i][0], safe='')}" for i, _k in r["metiers"]]
    # audit 8: the page prints a family's name in plain words (« BTS - BTSA - BTSM » -> « BTS (dont agricoles et maritimes) »,
    # « HGG / ESH » -> « HGG ou ESH »): the red team's own rule, display only
    shown = lambda t: re.sub(r"\s+/\s+", " ou ", re.sub(r"^BTS - BTSA - BTSM\b", "BTS", t))  # noqa: E731
    noms = lambda k: [shown(p["familles"][x[0]][2]) for x in r[k]]  # noqa: E731
    want_fams = (noms("apres") if r["peu"] else []) + noms("familles") + noms("precis") + noms("generales") + ([] if r["peu"] else noms("apres"))
    for k in ("light", "dark", "phone"):
        v = m[k]
        if v["h1"] != ["Je ne sais pas quoi faire"] or v["hs"] or v["tab"] != ["home"] * len(v["tab"]) or not v["tab"]:
            bad.append((k, "page", v["h1"], v["hs"], v["tab"]))
        if sorted(v["pressed"]) != sorted(sel) or v["extra"] != "false":
            bad.append((k, "ticks", v["pressed"], v["extra"]))
        v["fams"] = [x.replace("\u00a0", " ") for x in v["fams"]]             # the page glues its French spaces (redteam_insecables)
        if v["jobs"] != want_jobs or v["fams"] != want_fams:
            bad.append((k, "order", v["jobs"][:3], want_jobs[:3], v["fams"][:3], want_fams[:3]))
        if any(not (h.startswith("#/recherche/") or h.startswith("#/diplome/")) for h in v["links"]):
            bad.append((k, "links", [h for h in v["links"] if not h.startswith(("#/recherche/", "#/diplome/"))][:2]))
        if v["small"]:
            bad.append((k, "controls under 44 px", v["small"]))
        if "%" in v["text"] or "chances" not in v["text"]:
            bad.append((k, "a percentage on the page, or the caveat missing"))
        mine = [a for a in v["asked"] if "interets" in a[1]]
        if mine != [["GET", "/api/interets", ""]]:
            bad.append((k, "requests", mine))
        for meth, url, body in v["asked"]:
            if any(lab in url or lab in body for lab in (p["interets"][i][0] for i in sel)):
                bad.append((k, "a ticked interest sent", url))
    for k in ("light", "dark"):                             # a wide screen keeps the one list
        if m[k + "0"]["themes"] or m[k + "0"]["shown"] != len(p["interets"]) or m[k]["counts"]:
            bad.append((k, "themes on a wide screen", m[k + "0"]))
    ph = m["phone0"]
    if len(ph["themes"]) < 2 or any(ph["themes"]) or ph["shown"] or ph["all"] != len(p["interets"]) or ph["form"] > ph["vh"]:
        bad.append(("phone", "themes folded at first, every interest inside, the choice within one screen", ph))
    if any((n > 0) != bool(txt.strip()) or (n and str(n) not in txt) or (n and not op) for n, txt, op in m["phone"]["counts"]) \
            or sum(n for n, _t, _o in m["phone"]["counts"]) != len(sel):
        bad.append(("phone", "a theme's ticked count", m["phone"]["counts"]))
    if any((n > 0) != op for n, op in m.get("reopened") or [[1, False]]):
        bad.append(("phone", "on return, exactly the themes holding a tick are open", m.get("reopened")))
    if m.get("back") is None or sorted(m["back"]) != sorted(sel) or not m["search"][0].startswith("#/carte"):
        bad.append(("search and back", m.get("search"), m.get("back")))
    if m.get("redraws") != 1:
        bad.append(("one redraw per click after coming back", m.get("redraws")))
    if m["errs"]:
        bad.append(("errors", m["errs"][:2]))
    return not bad, f"selection {sel}: {len(want_jobs)} jobs, {len(want_fams)} diplomas; problems {bad[:3]}"


def run(db: Path, real: bool = False, checks: set | None = None, browser: bool = False) -> list[dict]:
    c = Ctx(db, real)
    c.browser = browser
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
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
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None, a.browser)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"])
        print("       " + r["detail"])
    n = sum(r["ok"] for r in res)
    print(f"\n{n}/{len(res)} checks passed")
    return 0 if n == len(res) else 1


if __name__ == "__main__":
    sys.exit(main())
