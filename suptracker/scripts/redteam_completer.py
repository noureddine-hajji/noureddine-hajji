"""Red team of audit 11, PR 4 (owner, 2026-12-25): « Compléter ma liste » with the new formations, the search around the town by closeness
to the list, the pooled pairs line under its own title, the positioning list's stated order.

    python scripts/redteam_completer.py [--db data/suptracker.duckdb] [--real]

CM1 a new formation reads the published filière its name joins, held by more than half of that group; a LPS reads the licence it is
    built on; without one it is named in `sans_filiere`, never dropped without a word; no zone and no figure is given to it
CM2 what is suggested stays a solid sécurité, never the vœu itself, never an unknown code
CM3 closeness (Node): a filière of the list is 1, no shared job is 0, a job many filières lead to counts less, symmetric in the two
    filières; hostile names do not break it
CM4 the search's order: the list's filières, then the close ones, then the others; solid first in each; the sentence says it, no chance;
    the paid private schools follow the card's own box; a list with nothing close says so
CM5 the pooled line is titled « Paires peu fréquentes, dont la vôtre » wherever it was « Vos deux spécialités », a pair's own line never
CM6 the positioning list: own académie, then distance or name, the order written, never the position among the admits
CM7 mutants, in memory
CM8 owner, 27 December 2026: where a filière has no solid sécurité near the student, the most reachable formations near them: re-derived
    here, never named a sécurité solide, never far, never paid unasked, never a formation of the list, the withdrawn or the unreadable;
    one whose out-of-sector cap applies to the student comes after all the others (the cap re-derived), and the page reads the same list
CM9 the page: they carry their own zone and reliability, the sentence says they are no solid sécurité, no chance, no formation twice; the
    « autre secteur » badge on a row whose cap applies, on no other; the capped ones last; the written rule names every step of the order
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
import sys
import types
from collections import Counter, defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import redteam_lecture as LE  # noqa: E402  (the page's own reading, run with Node)
import redteam_taux_suivant as TS  # noqa: E402  (the node harness)

FILES = {k: ROOT / "suptracker" / f"{k}.py" for k in ("nouvelle", "voeux")}
TITRE = "Paires peu fréquentes, dont la vôtre"
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db, real, js=None, **src):
        self.db, self.real, self.js = db, real, js or (ROOT / "suptracker/static/app.js").read_text(encoding="utf-8")
        self.src = {k: src.get(k) or p.read_text(encoding="utf-8") for k, p in FILES.items()}
        self.con = duckdb.connect(str(db), read_only=True) if real else None

    def mod(self, name):
        m = types.ModuleType(f"suptracker.{name}")
        m.__package__, m.__file__ = "suptracker", str(FILES[name])
        exec(compile(self.src[name], str(FILES[name]), "exec"), m.__dict__)  # noqa: S102  (our own source, mutated in memory)
        return m


def top(js, name):
    i = re.search(rf"^(?:async )?function {name}\(", js, re.M).start()
    return js[i:js.index("\n}", i) + 2]


@check("CM1 a new formation reads the published filière its name joins, or is said to have none")
def cm1(c: Ctx):
    src = c.src["voeux"]
    bad = [] if 'base.setdefault("sans_filiere", [])' in src and 'v["status"] != "nouvelle"' in src else ["voeux.completer skips them"]
    js = top(c.js, "loadCompleter")
    if 'id="cp-neuves"' not in js or "${neuves}${ailleurs}" not in js or "« ${esc(sansFil[0].formation)} »" not in js:
        bad.append("the page does not say it, or prints the name raw")
    if not c.real:
        return not bad, f"text only; {bad}"
    from suptracker import carte as CA
    NV = c.mod("nouvelle")
    lab = dict(c.con.execute("SELECT cod_aff_form, fil_lib_voe_acc FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchall())
    groupes = defaultdict(Counter)
    for d, rows in CA.once(CA._LAYER, CA._fingerprint(c.con), lambda: CA._layer(c.con))[0].items():
        for x in rows:
            if x.get("stats") and lab.get(x["cod_aff_form"]):
                groupes[(d, x["groupe"])][lab[x["cod_aff_form"]]] += 1
    # independent review: the filière published under the very name comes before the group's (a BTS option, « Physique-Chimie »)
    plat = lambda t: re.findall(r"[a-z0-9]+", "".join(x for x in unicodedata.normalize("NFD", (t or "").replace("œ", "oe").lower()) if not unicodedata.combining(x)))  # noqa: E731
    exacts = defaultdict(Counter)
    for (d, _g), k in groupes.items():
        for l_, q in k.items():
            exacts[(d, *plat(l_))][l_] += q
    neuves, n, lps = NV.par_code(c.con), 0, 0
    for cod, x in neuves.items():
        got = NV.filiere(c.con, cod)
        est_lps = x["diplome"].startswith("Licence Portail Santé")
        k = groupes.get(("Licence" if est_lps else x["diplome"], CA.groupe_of("Licence" if est_lps else x["diplome"], x["mention"])))
        want = k.most_common(1)[0] if k else None
        want = want[0] if want and 2 * want[1] > sum(k.values()) else None
        meme = exacts.get(("Licence" if est_lps else x["diplome"], *plat(x["mention"])))
        want = max(sorted(meme), key=meme.get) if meme else want
        if (got and got[0]) != want:
            bad.append((cod, got, want))
        n, lps = n + bool(got), lps + bool(got and est_lps)
    if NV.filiere(c.con, "999999999") is not None or NV.filiere(c.con, "'; DROP") is not None:
        bad.append("an unknown code reads a filière")
    if n < 1000 or lps < 200:
        bad.append(("few", n, lps))
    return not bad, f"{n} of {len(neuves)} read a filière ({lps} LPS); {bad[:3]}"


@check("CM2 a suggestion stays a solid sécurité, never a vœu of the list; a new formation gets no zone")
def cm2(c: Ctx):
    if not c.real:
        return True, "needs --real"
    from suptracker import journey as J
    VX, NV, bad, n = c.mod("voeux"), c.mod("nouvelle"), [], 0
    neuves = NV.par_code(c.con)
    avec = [k for k in sorted(neuves) if NV.filiere(c.con, k)]
    sans = [k for k in sorted(neuves) if not NV.filiere(c.con, k)]
    lps = [k for k in avec if neuves[k]["diplome"].startswith("Licence Portail")]
    for ids in ([avec[0]], [lps[0]], [sans[0]], ["54040", sans[1]], ["54040", "5375"], ["99999999", sans[2]]):
        d = VX.completer(c.con, ids, serie="bg", dkey=J.doublette_key("MATHS", "SES"), mention="ab", academie="Lyon")
        if not d["needed"]:
            bad.append((ids, "not needed"))
        if sorted(x["cod_aff_form"] for x in d.get("sans_filiere", [])) != sorted(set(ids) & set(sans)):
            bad.append((ids, "sans_filiere", d.get("sans_filiere")))
        if not {i for i in ids if i in avec} <= {p for g in d["filieres"] for p in g["pour"]}:
            bad.append((ids, "a new formation is dropped"))
        for g in d["filieres"]:
            for f in g["formations"]:
                n += 1
                if f["cod_aff_form"] in ids or f.get("zone", "securite") != "securite" or f.get("uncertain") or f["cod_aff_form"] in neuves:
                    bad.append((ids, f["cod_aff_form"]))
    ev = VX.evaluate(c.con, ["54040"], serie="bg", dkey=J.doublette_key("MATHS", "SES"), mention="ab", academie="Lyon")["voeux"][0]
    if ev["zone"] is not None or ev["status"] != "nouvelle":
        bad.append("a zone on a new formation")
    return not bad and n >= 6, f"{n} suggestions; {bad[:3]}"


# GEA leads to jobs 1 (rare: GEA and DCG) and 2 (common to four); DCG shares only the rare one, Droit only the common one
FAM = {"metiers": [[1, "a", "", [], [0], [1]], [2, "b", "", [], [0, 2, 3, 4], []], [3, "c", "", [], [1], []], [4, "d", "", [], [3], []]],
       "familles": [["BUT", "GEA"], ["DCG", None], ["BUT", "<img src=x onerror=1>"], ["Licence", "Droit"], ["CPGE", "X"]]}


@check("CM3 closeness: 1 for the list's own, 0 without a shared job, shared rare jobs count more, hostile names are only keys")
def cm3(c: Ctx):
    M = TS.node(c.js, ["filieresProches"], f"[...filieresProches({json.dumps(FAM)}, new Set(['BUT|GEA', 'zz|absent']))]")
    m, bad = dict(M), []
    r = dict(TS.node(c.js, ["filieresProches"], f"[...filieresProches({json.dumps(FAM)}, new Set(['DCG|']))]"))
    if m.get("BUT|GEA") != 1 or m.get("zz|absent") != 1:
        bad.append("own filière")
    if not m.get("DCG|", 0) > m.get("Licence|Droit", 0) > 0 or abs(m["DCG|"] - r.get("BUT|GEA", 0)) > 1e-9:
        bad.append(("weights or symmetry", m, r))
    # Onisep names some diplomas without a group: the student's vœu there reads that family; a list it links to no job is known as such
    e = TS.node(c.js, ["filieresProches"], f"['DCG|Bac + 3', 'zz|absent'].map((k) => {{ const g = filieresProches({json.dumps(FAM)}, new Set([k])); return [g.get('BUT|GEA') || 0, g.reliees]; }})")
    if abs(e[0][0] - r.get("BUT|GEA", 0)) > 1e-9 or e[0][1] is not True or e[1] != [0, False]:
        bad.append(("a diploma without a group, or no job known", e))
    if any(not 0 < v <= 1 for v in m.values()):
        bad.append("out of 0-1")
    if "Licence|Rien" in m:
        bad.append("invented")
    if c.real:
        from suptracker import interets as I
        fam = I.payload(c.con) if hasattr(I, "payload") else None
        if fam:
            g = dict(TS.node(c.js, ["filieresProches"], f"[...filieresProches({json.dumps({k: fam[k] for k in ('metiers', 'familles')})}, "
                             "new Set(['BUT|Gestion des entreprises et des administrations']))]"))
            proches = {k for k, v in g.items() if v >= float(re.search(r"const PROCHE_MIN = ([\d.]+);", c.js).group(1))}
            if not {"Licence|Economie et gestion", "Licence|Gestion", "BTS - BTSA - BTSM|Comptabilité et gestion"} <= proches \
                    or any(re.search("3D|Droit|Langues|Arts", k) for k in proches) or len(proches) > 20:
                bad.append(("BUT GEA", sorted(proches)))
    return not bad, f"{bad[:2]}"


@check("CM4 the search opened from the card: list's filières, close ones, others; solid first; the order said; paid schools as on the card")
def cm4(c: Ctx):
    js, bad = c.js, []
    debut = '        : tri === "voeux" || tri === "solides" ? '
    i = js.index(debut + "(a, b) =>")
    cmp_ = js[i + len(debut):js.index(" : () => 0;", i)]
    r = re.search(r"const rang = \(f\) => \{.*?\};", js).group(0)
    rows = [dict(id="autre", s=0, z="securite", k=1), dict(id="proche_loin", s=.3, z="securite", k=40), dict(id="proche_conf", s=.9, z="confirmer", k=2),
            dict(id="mien_conf", s=1, z="confirmer", k=30), dict(id="mien", s=1, z="securite", k=35), dict(id="proche_pres", s=.3, z="securite", k=3)]
    ordre = lambda tri: TS.node("", [], f"""(() => {{ const tri = {json.dumps(tri)}, voisin = (f) => f.s, carteSorte = (f) => f.z, kmOf = (f) => f.k; {r}
      return {json.dumps(rows)}.sort({cmp_}).map((f) => f.id); }})()""")
    o, s = ordre("voeux"), ordre("solides")
    if o != ["mien", "mien_conf", "proche_pres", "proche_loin", "proche_conf", "autre"]:
        bad.append(("order", o))
    # sprint 13.1: the button's own order, every solid one before the first to confirm
    if s != ["mien", "proche_pres", "proche_loin", "autre", "mien_conf", "proche_conf"]:
        bad.append(("solid first", s))
    t, seul = (TS.node(js, ["carteOrdreTxt"], 'carteOrdreTxt("voeux", {})', prelude=f"const INTERETS = {x};\n") for x in ("{}", "null"))
    if "mêmes métiers" in seul or "filières de vos vœux, puis les autres" not in seul or 'vœux${reliees ? ", ni dans une filière qui mène aux mêmes métiers" : ""}' not in js:
        bad.append(("the jobs said before they are read", seul))
    if "filières de vos vœux" not in t or "mêmes métiers selon l'Onisep" not in t or "pas un classement par chances" not in t:
        bad.append(("sentence", t))
    if any(len(x.split()) > 30 for x in re.split(r"(?<=[.!?])\s+", t)):
        bad.append("a sentence over 30 words")
    if 'if (!carteUI.prochePayant) F.statut = F.statut.filter((x) => x !== "prive");' not in js or "carteUI.prochePayant = !!payant;" not in js or "bindAutour(box(), vxProfile(prof), !!paid, current);" not in js:
        bad.append("the paid private schools come back")
    if "voisin && listed.length && !listed.some((f) => rang(f) > 0) ?" not in js:
        bad.append("nothing close is not said")
    if '["voeux", "Proche de vos vœux"]' not in js or 'if (!miennes.size) { if (tri === "voeux") tri = "pertinence"; else voisin = () => 0; }' not in js:
        bad.append("the order is not offered, or stays with an empty list")
    if 'api("/api/interets").then((d) => { INTERETS = d;' not in js:
        bad.append("the list's codes must never go to the server for this order")
    return not bad, f"{bad[:3]}"


@check("CM5 the pooled pairs line has its own title everywhere, the pair's own line keeps « Vos deux spécialités »")
def cm5(c: Ctx):
    js, bad = c.js, []
    lig = lambda src: {"rapport": {"taux": 27.1, "en_position": 148, "confirmes": 547, "session": 2026, "source": src}}      # noqa: E731
    noms = ["esc", "fmt", "pct", "pct1", "nbspPct", "zoneRatePick", "dblParts", "dblFigure"]
    pre = 'const DBL_SEUIL = 20, isNum = (x) => typeof x === "number" && Number.isFinite(x), estimTag = (t) => t, ligneForte = () => true;' 
    o = TS.node(js, noms, f"[{json.dumps(lig('autres'))}, {json.dumps(lig('paire'))}].map((v) => [dblParts(v).titre || null, dblFigure(v)])", prelude=pre)
    if o[0][0] != TITRE or TITRE not in o[0][1] or o[1][0] is not None or TITRE in o[1][1]:
        bad.append(("dblParts", [x[0] for x in o]))
    if ': d.titre || k' not in top(js, "carteProfil"):
        bad.append("the search card")
    if f'« ${{s.source === "autres" ? "{TITRE}" : "Vos deux spécialités"}} » de ce vœu' not in js:
        bad.append("the zone's note")
    if f'mine.source === "autres" ? "{TITRE}" : "Vos deux spécialités dans cette formation"' not in js:
        bad.append("the formation page")
    tiers = json.loads(re.search(r"const LISTE_TIERS = (\[.*?\]\]);", js, re.S).group(1))
    if dict(tiers).get("dont la vôtre") != "dont la sienne":
        bad.append("a shared list speaks to the wrong person")
    return not bad, f"{bad}"


@check("CM6 the positioning list: own académie, then distance or name, written on the page, never by position")
def cm6(c: Ctx):
    vp, bad = top(c.js, "viewParcours"), []
    m = re.search(r"F\.slice\(\)\.sort\((.*?)\)\.slice\(0, pas\.montre\)", vp, re.S)
    if not m or "pos(" in m.group(1) or not re.search(r"home_academie.*kmPos\(a\) - kmPos\(b\).*FR_COLL", m.group(1), re.S):
        bad.append("the order")
    if 'id="pc-ordre"' not in vp or "jamais par chances" not in vp or "de la plus proche à la plus éloignée de ${esc(chez.nom)}" not in vp:
        bad.append("the order is not said, or the town is raw")
    if "toutes figurent sur la matrice" in vp:
        bad.append("« matrice »")
    return not bad, f"{bad}"


@check("CM8 no solid sécurité nearby: the most reachable formations near the student, re-derived, never told as solid")
def cm8(c: Ctx):
    if not c.real:
        return True, "needs --real"
    from suptracker import liste as LI, planb as PB, journey as J
    VX, bad, n, vides, zones = c.mod("voeux"), [], 0, 0, Counter()
    last = c.con.execute("select max(session) from core.formation_year").fetchone()[0]
    ab, rang = set(LI.absentes(c.con)["codes"]), {"securite": 0, "ouvert": 1, "cible": 2}
    idf, capes, apres, pages, vus_p = {"Paris", "Créteil", "Versailles"}, 0, 0, [], 0
    ailleurs = lambda f, ac: bool(f.get("plafond")) and f["academie"] != ac and not {f["academie"], ac} <= idf      # noqa: E731
    # 9378, 8180: a fee-charging school is one of the most reachable there (BTS NDRC in Paris, BTS professions immobilières in Lyon);
    # 11072, 31007: licences whose highest rates are those of universities that cap the candidates of another sector
    for fili, ac, cod in (("BTS", "Lyon", None), ("BUT", "Lyon", None), ("Licence", "La Réunion", None), ("BTS", "Paris", "9378"), ("BTS", "Lyon", "8180"),
                          ("Licence", "Versailles", "11072"), ("Licence", "Grenoble", "31007")):
        cod = cod or c.con.execute("select cod_aff_form from core.formation_year where session=? and fili=? and acad_mies=? order by voe_tot desc nulls last limit 1",
                            [last, fili, ac]).fetchone()[0]
        for serie, mention, dkey in (("bp", "ab", None), ("bt", "sansmention", None), ("bg", "sansmention", J.doublette_key("SES", "HGGSP"))):
            for paid in (False,) if cod in ("11072", "31007") else (False, True):
                d = VX.completer(c.con, [cod], serie=serie, dkey=dkey, mention=mention, academie=ac, include_paid=paid, plus=True)
                v = VX.evaluate(c.con, [cod], serie=serie, dkey=dkey, mention=mention, academie=ac)["voeux"][0]
                acces_p = 0
                for g in d["filieres"]:
                    got, pres = g.get("atteignables") or [], [f for f in g["formations"] if not f["loin"]]
                    if pres:
                        if got:
                            bad.append((cod, serie, "offered beside a solid sécurité nearby"))
                        continue
                    rel = VX.related_filieres(c.con, last, g["filiere"])
                    types_ = {t or J.SANS_TYPE for ts in rel.values() for t in ts} | {g["type_key"]}
                    rows = {f["cod_aff_form"]: f for r in VX._lues(c.con, [(g["type_key"], g["filiere"], [cod], rel, types_)], {cod}, dkey, mention, ac, serie=serie).values()
                            for f in r}
                    want, payants = [], 0
                    for k, f in rows.items():
                        km = PB.haversine_km((v.get("lat"), v.get("lon")), (f.get("lat"), f.get("lon")))
                        proche = f.get("academie") == ac or km is None or km <= 150
                        if (f["filiere"] in rel and k not in ab and k != cod and f["zone"] in rang and not (f["zone"] == "securite" and not f["uncertain"])
                                and PB.usable(f) and proche and not (cod in rows and PB.same_pool(rows[cod], f))):
                            if PB.paid(f) and not paid:
                                payants += 1
                                continue
                            want.append((ailleurs(f, ac), f.get("distance") == "totale", rang[f["zone"]],
                                         -(f["taux_zone"] if f.get("taux_zone") is not None else f["taux_acces_ens"]), k))
                    acces_p, vus_p = acces_p + payants, vus_p + (payants > 0 and not d["hidden_paid"])
                    best = sorted(want)[:1]
                    vides += not want
                    if bool(got) != bool(want) or got and [(ailleurs(f, ac), f["distance"] == "totale", rang.get(f["zone"]), -(f["taux_zone"] if f.get("taux_zone") is not None else f["taux_acces_ens"])) for f in got[:1]] != [x[:4] for x in best]:
                        bad.append((cod, serie, mention, "not the most reachable", [f["cod_aff_form"] for f in got], best))
                    # the cap: never one before a formation without it, never one shown while an uncapped one is left out (2 per establishment apart)
                    ordre, pris = [ailleurs(f, ac) for f in got], Counter((f["etablissement"], f["ville"]) for f in got)
                    libres = [x[4] for x in want if not x[0] and x[4] not in {f["cod_aff_form"] for f in got}
                              and pris[(rows[x[4]]["etablissement"], rows[x[4]]["ville"])] < PB.MAX_PER_ETABLISSEMENT]
                    if ordre != sorted(ordre) or any(ordre) and libres or [bool(f["hors_secteur"] and f["plafond"]) for f in got] != ordre:
                        bad.append((cod, serie, mention, "a capped one before an uncapped one, or its cap not served", [f["cod_aff_form"] for f in got], libres[:3]))
                    capes, apres = capes + sum(ordre), apres + (bool(got) and not ordre[0] and any(x[0] and x[2:4] < best[0][2:4] for x in want))
                    if len(got) > 3 or max(Counter((f["etablissement"], f["ville"]) for f in got).values(), default=0) > PB.MAX_PER_ETABLISSEMENT:
                        bad.append((cod, serie, "too many"))
                    for f in got:
                        n += 1
                        zones[f["zone"]] += 1
                        if f["cod_aff_form"] not in {x[4] for x in want} or f["loin"] or f.get("why") or (f["zone"] == "securite" and not f["uncertain"]):
                            bad.append((cod, serie, mention, f["cod_aff_form"], "should not be there"))
                if d["hidden_paid_acces"] != acces_p:
                    bad.append((cod, serie, mention, "paid schools set aside, not told", d["hidden_paid_acces"], acces_p))
                if serie == "bg" and not paid and cod in ("11072", "31007"):       # with an average the page reads the list itself: the same one
                    args = dict(dkey=dkey, mention=J.band_of(11.0), academie=ac)
                    pages.append((cod, VX.completer(c.con, [cod], moyenne=11.0, **args),
                                  [LE.jsonable(VX.completer(c.con, [cod], pool=True, **args)), {"serie": "bg", "spe1": "SES", "spe2": "HGGSP", "academie": ac,
                                                                                              "mention": "ab", "moyenne": 11.0}, ac]))
    codes = lambda d: [[f["cod_aff_form"] for f in g.get("atteignables") or []] for g in d["filieres"]]      # noqa: E731
    lus = LE.run_node(c.js, [{"fn": "completerLocal", "args": a} for _, _, a in pages]) or []
    for (cod, serveur, _), page in zip(pages, lus):
        if "__error__" in page or codes(page) != codes(serveur) or not any(codes(serveur)) or page["hidden_paid_acces"] != serveur["hidden_paid_acces"]:
            bad.append((cod, "the page reads another list", page.get("__error__") or codes(page), codes(serveur)))
    if n < 15 or zones["cible"] < 5 or not capes or not apres or not vus_p:
        bad.append(("vacuous", n, dict(zones), capes, apres, vus_p))
    return not bad, (f"{n} formations offered {dict(zones)}, {capes} capped for the student, {apres} lists where a capped one had the higher rate, "
                     f"{len(lus)} read by the page; {vides} filières with nothing near; {bad[:3]}")


@check("CM9 the page says what they are: own zone and reliability, no solid sécurité, no chance; nothing twice")
def cm9(c: Ctx):
    js, bad = c.js, []
    i = js.index("  const groupe = (g) => {")
    g = js[i:js.index("  const groups = fsCp.map(groupe)", i)]
    if 'zoneBadge(f.zone || "securite", !!f.uncertain, f.large, null, fiabiliteOf({ ...f, zone: f.zone || "securite" }))' not in g:
        bad.append("a row does not carry its own zone")
    phrase = "Ce ne sont pas des sécurités solides : gardez aussi un vœu plus sûr dans une autre filière."
    if "Ce ne sont pas des sécurités solides" not in g or 'const solides = fsCp.some((g) => cpSplit(g.formations).proches.length);' not in js or "Les plus accessibles pour votre profil" not in g or g.count("${acces}") != 4:   # with a suggestion, without, after the solid ones shown higher, and after the sentence of a retired PASS or L.AS
        bad.append("the sentence or its place")
    regle = next((p for p in re.findall(r"<p[^>]*>([^<]*)</p>", js) if p.startswith("Quand une filière n'a aucune sécurité solide près de vous")), "")
    if ("les formations les plus accessibles près de vous. D'abord les sécurités dont la lecture est moins sûre, puis les accès très ouverts, puis les vœux "
            "cibles ; dans chaque groupe, du taux le plus élevé au plus bas.") not in regle:
        bad.append("the rule is not written in « Comment ces suggestions sont choisies »")
    if ("Une formation dont la fiche Parcoursup limite les candidats d'un autre secteur ou d'une autre académie vient après toutes les autres, si cette limite "
            "peut vous concerner.") not in regle or any(len(re.findall(r"[\w'’]+", x)) > 30 for x in re.split(r"(?<=[.!?])\s+", regle)):
        bad.append("the cap is not in the written rule, or a sentence is over 30 words")
    # the block drawn: open when no filière of the card has a solid sécurité near, folded (every formation inside) when another has one
    j = g.index("    const sous = g.atteignables || []")
    bloc = g[j:g.index("\n", g.index("    if (!g.formations.length) return `<h3>", j))]
    dessins = TS.node(js, ["fmt"], f"""[[true, 0, 3], [false, 0, 3], [true, 0, 1], [true, 2, 2], [false, 0, 0], [true, 0, 0], [true, 0, 2, 1], [false, 0, 0, 1]].map(([solides, nf, na, deja]) => {{
        const g = {{ deja, formations: Array(nf).fill({{}}), atteignables: Array.from({{ length: na }}, (_, i) => `F${{i}}`) }}, title = "T", table = (x) => `[${{x.join(",")}}]`;
        const dessine = () => {{ {bloc} return acces; }}; return dessine(); }})""")
    if dessins is not None:
        aucune = "Aucune formation de cette filière n'est une sécurité solide pour votre profil"
        plie, ouvert, un, loin_, rien, rien2, dit, dit0 = dessins
        # the solid ones are shown higher in the card (another filière's): said so, and this filière's own reachable ones still offered
        ailleurs_ = "Les sécurités de cette filière sont déjà proposées plus haut."
        if ailleurs_ not in dit or "[F0,F1]" not in dit or "<summary>Voir les 2 formations" not in dit or aucune in dit or ailleurs_ not in dit0 or "cp-acces" in dit0:
            bad.append(("solid ones shown higher", dit, dit0))
        if not ('<details class="cp-acces"><summary>Aucune sécurité solide ici : voir les 3 formations les plus accessibles</summary>' in plie and phrase in plie and "[F0,F1,F2]" in plie and aucune not in plie):
            bad.append(("folded", plie))
        if not ('<div class="cp-acces">' in ouvert and aucune in ouvert and phrase in ouvert and "[F0]" in ouvert and "[F1,F2]" in ouvert):
            bad.append(("open", ouvert))
        if "voir la formation la plus accessible</summary>" not in un or "<summary>Voir les 2 formations les plus accessibles</summary>" not in loin_ or aucune not in rien or aucune not in rien2 or "cp-acces" in rien + rien2:
            bad.append(("one, far ones, none", un, loin_, rien, rien2))
    # the zone cell itself, drawn: the badge of the cap where it applies to the student, nothing for a cap that does not
    cell = re.search(r'<td data-label="Zone">.*?</td>', g)
    cap = {"taux": 5, "annee": '"><img src=x>', "qui": "secteur"}
    vus = TS.node(js, ["esc", "fmt", "plafondTxt", "secteurBadge"], f"""{json.dumps([{"zone": "cible", "hors_secteur": True, "plafond": cap},
        {"zone": "cible", "hors_secteur": False, "plafond": cap}, {"zone": "cible", "hors_secteur": True, "plafond": None}])}.map((f) => `{cell.group(0)}`)""",
                  prelude='const isNum = (x) => typeof x === "number", fiabiliteOf = () => "", zoneBadge = (z) => `[${z}]`, zoneAxisNote = () => "";\n') if cell else None
    if not cell or vus is not None and (not re.search(r"^<td data-label=\"Zone\">\[cible\] <span[^>]*>autre secteur : 5&nbsp;% au plus</span></td>$", vus[0]) or "<img" in vus[0]
                                        or any("autre secteur" in x for x in vus[1:])):
        bad.append(("the badge of the cap", vus))
    # the page's own order, crafted: the capped ones last, whatever their zone and rate; then remote, zone, rate
    f0 = {"academie": "Lyon", "dist": 1, "ville": "v", "position": .5, "taux_acces_ens": 50, "zone": "cible", "uncertain": False}
    cands = [{**f0, "cod_aff_form": k, "tb": k, "etablissement": k, **x} for k, x in (
        ("cape_sec", {"zone": "securite", "uncertain": True, "taux_acces_ens": 99, "hors_secteur": True}), ("cape_cible", {"taux_acces_ens": 98, "hors_secteur": True}),
        ("loin_ecran", {"taux_acces_ens": 97, "distance": "totale"}), ("cible", {"taux_acces_ens": 40}), ("ouvert", {"zone": "ouvert"}), ("cible_haut", {"taux_acces_ens": 60}))]
    d = LE.run_node(js, [{"fn": "completerLocal", "args": [{"pool": True, "per_filiere": 9, "filieres": [{"candidates": cands}]}, {"serie": "bt", "mention": "ab"}, "Lyon"]}])
    ordre = d and (d[0].get("__error__") or [f["cod_aff_form"] for f in d[0]["filieres"][0].get("atteignables", [])])
    if d is not None and ordre != ["ouvert", "cible_haut", "cible", "loin_ecran", "cape_sec", "cape_cible"]:
        bad.append(("the page's order", ordre))
    if re.search(r"chances? d'être|probabilit|garanti", unicodedata.normalize("NFC", g)):
        bad.append("a chance")
    pay = {**f0, "etablissement": "p", "tb": 1, "paid": True}
    d = LE.run_node(js, [{"fn": "completerLocal", "args": [{"pool": True, "per_filiere": 3, "filieres": [{"candidates": [{**pay, "cod_aff_form": "p1"},
        {**pay, "cod_aff_form": "p2", "dist": 900, "academie": "Lille"}]}, {"candidates": [{**pay, "cod_aff_form": "p3"}, {**f0, "tb": 2, "etablissement": "s", "cod_aff_form": "s", "zone": "securite"}]}]},
        {"serie": "bt", "mention": "ab"}, "Lyon"]}])
    if d is not None and (d[0].get("hidden_paid"), d[0].get("hidden_paid_acces")) != (0, 1):
        bad.append(("paid reachable ones set aside", d[0].get("__error__") or (d[0].get("hidden_paid"), d[0].get("hidden_paid_acces"))))
    if "const paidBox = d.include_paid || ecartes ?" not in js or "const ecartes = (d.hidden_paid || 0) + (d.hidden_paid_acces || 0);" not in js:
        bad.append("the box of the paid schools does not open on them")
    rows = [{"filiere": "A", "formations": [{"cod_aff_form": "1", "km": 3, "loin": False}], "atteignables": []},
            {"filiere": "B", "formations": [], "atteignables": [{"cod_aff_form": "1"}, {"cod_aff_form": "2"}]},
            {"filiere": "C", "formations": [{"cod_aff_form": "4", "km": 300, "loin": True}], "atteignables": [{"cod_aff_form": "2"}, {"cod_aff_form": "3"}]},
            {"filiere": "D", "formations": []}]
    out = TS.node(js, ["cpDedup"], f"cpDedup({json.dumps(rows)}).map((g) => [g.formations.length, (g.atteignables || []).map((f) => f.cod_aff_form)])")
    if out is not None and out != [[1, []], [0, ["2"]], [1, ["3"]], [0, []]]:
        bad.append(("a formation twice", out))
    return not bad, f"{bad[:3]}"


def m_(src, a, b):
    assert src.count(a) >= 1, a
    return src.replace(a, b, 1)


def mutants(c: Ctx):
    js, nv, vx = c.js, c.src["nouvelle"], c.src["voeux"]
    yield "CM1", "LPS left alone", {"nouvelle": m_(nv, 'd = "Licence" if x["diplome"] == LPS else x["diplome"]', 'd = x["diplome"]')}
    yield "CM1", "a minority label", {"nouvelle": m_(nv, "if 2 * labs.count(best) > len(labs):", "if True:")}
    yield "CM1", "an option read on another one", {"nouvelle": m_(nv, 'F.get((d, "=" + _mots(x["mention"]))) or ', "")}
    yield "CM3", "a business school linked to nothing", {"js": m_(js, 'de.get(k) || de.get(`${k.split("|")[0]}|`) || new Set()', "de.get(k) || new Set()")}
    yield "CM4", "jobs said while they load", {"js": m_(js, "const metiers = INTERETS ?", "const metiers = true ?")}
    yield "CM1", "name raw", {"js": m_(js, "« ${esc(sansFil[0].formation)} »", "« ${sansFil[0].formation} »")}
    yield "CM2", "new formations skipped", {"voeux": m_(vx, 'if v["status"] != "nouvelle":', "if True:")}
    yield "CM2", "no word without a filière", {"voeux": m_(vx, 'base.setdefault("sans_filiere", []).append(', "[].append(")}
    yield "CM3", "every job counts the same", {"js": m_(js, "1 / Math.log2(1 + nb.get(i))", "1")}
    yield "CM3", "own filière not first", {"js": m_(js, "miennes.forEach((k) => out.set(k, 1));", "")}
    yield "CM4", "solid not first", {"js": m_(js, '(carteSorte(b) === "securite") - (carteSorte(a) === "securite") || voisin', "voisin")}
    yield "CM4", "close and other mixed", {"js": m_(js, "s === 1 ? 2 : s > 0 ? 1 : 0", "s === 1 ? 2 : 0")}
    yield "CM4", "paid schools back", {"js": m_(js, 'if (!carteUI.prochePayant) F.statut', 'if (false) F.statut')}
    yield "CM4", "silent when nothing is close", {"js": m_(js, "voisin && listed.length && !listed.some((f) => rang(f) > 0) ?", "false ?")}
    yield "CM8", "a far one", {"voeux": m_(vx, 'if not loin(x[1], x[0].get("academie"), academie)]', "]")}
    yield "CM8", "the nearest first, not the most reachable", {"voeux": m_(vx, 'ATTEINDRE.index(x[0]["zone"]), -(PB._tz(x[0]) or 0),', "")}
    yield "CM8", "the cap forgotten in the order", {"voeux": m_(vx, '1 if x[0].get("hors_secteur") else 0, ', "")}
    yield "CM9", "the cap forgotten in the page's order", {"js": m_(js, "[c.hors_secteur ? 1 : 0, c.distance", "[c.distance")}
    yield "CM9", "the badge of the cap gone", {"js": m_(js, '${f.hors_secteur && f.plafond ? secteurBadge(f.plafond) : ""}${zoneAxisNote(f, null, true)}', "${zoneAxisNote(f, null, true)}")}
    yield "CM9", "the badge for every student", {"js": m_(js, '${f.hors_secteur && f.plafond ? secteurBadge(f.plafond) : ""}${zoneAxisNote(f, null, true)}',
                                                         '${f.plafond ? secteurBadge(f.plafond) : ""}${zoneAxisNote(f, null, true)}')}
    yield "CM9", "« Accès très ouvert » out of the written rule", {"js": m_(js, "puis les accès très ouverts, puis les vœux cibles", "puis les vœux cibles")}
    yield "CM9", "the cap out of the written rule", {"js": m_(js, " vient après toutes les autres, si cette limite peut vous concerner.", ".")}
    yield "CM8", "an ambitieux offered", {"voeux": m_(vx, 'ATTEINDRE = ("securite", "ouvert", "cible")', 'ATTEINDRE = ("ambitieux", "securite", "ouvert", "cible")')}
    yield "CM8", "never offered", {"voeux": m_(vx, "            if pres:\n", "            if False:\n")}
    yield "CM8", "a private school unasked", {"voeux": m_(vx, "f.get(\"academie\"), academie)\n                continue\n", "f.get(\"academie\"), academie)\n")}
    yield "CM8", "paid reachable ones set aside in silence", {"voeux": m_(vx, "hidden_acces += payants", "hidden_acces += 0")}
    yield "CM9", "the same, on the page", {"js": m_(js, "if (sansSolide) hiddenAcces += payants;", "")}
    yield "CM9", "the box still closed", {"js": m_(js, "d.include_paid || ecartes ?", "d.include_paid || d.hidden_paid ?")}
    yield "CM9", "reachable ones lost when the solid ones are shown higher", {"js": m_(js, "sont déjà proposées plus haut.</p>${acces}`", "sont déjà proposées plus haut.</p>`")}
    yield "CM8", "a withdrawn one", {"voeux": m_(vx, 'or f["cod_aff_form"] in listed or f["cod_aff_form"] in absent or not PB.usable(f)', 'or f["cod_aff_form"] in absent')}
    yield "CM9", "told as a sécurité", {"js": m_(js, 'zoneBadge(f.zone || "securite", !!f.uncertain,', 'zoneBadge("securite", false,')}
    yield "CM9", "always open", {"js": m_(js, 'const acces = !sous.length ? "" : solides', 'const acces = !sous.length ? "" : false')}
    yield "CM9", "folded with nothing solid anywhere", {"js": m_(js, 'const acces = !sous.length ? "" : solides', 'const acces = !sous.length ? "" : true')}
    yield "CM9", "one only in the fold", {"js": m_(js, "${table(sous)}</details>`", "${table([sous[0]])}</details>`")}
    yield "CM9", "the warning gone", {"js": m_(js, " Ce ne sont pas des sécurités solides :", "")}
    yield "CM9", "twice", {"js": m_(js, "!best.has(f.cod_aff_form) && !seen.has(f.cod_aff_form) && seen.add(f.cod_aff_form));", "true);")}
    yield "CM5", "title gone", {"js": m_(js, f'{{ titre: "{TITRE}" }}', "{}")}
    yield "CM5", "title on the pair's own line", {"js": m_(js, 'v.rapport.source === "autres" ? { titre', 'true ? { titre')}
    yield "CM6", "by position again", {"js": m_(js, "kmPos(a) - kmPos(b)", "(pos(b) ?? -1) - (pos(a) ?? -1)")}
    yield "CM6", "order unsaid", {"js": m_(js, "jamais par chances.</p>\n", "</p>\n") if "jamais par chances.</p>\n" in js else js.replace('id="pc-ordre"', 'id="x"')}


@check("CM7 every mutant is caught by the check it targets")
def cm7(c: Ctx):
    fns, vus, rates = {n.split()[0]: f for n, f in CHECKS}, 0, []
    for cible, nom, over in mutants(c):
        if cible in ("CM1", "CM2", "CM8") and "js" not in over and not c.real:
            continue
        try:
            ok = fns[cible](Ctx(c.db, c.real, **{"js": c.js, **c.src, **over}))[0]
        except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught)
            ok = False
        vus += 1
        if ok:
            rates.append((cible, nom))
    return not rates, f"{vus} mutants; survivors {rates}"


def run(db, real=False):
    c, out = Ctx(db, real), []
    for name, fn in CHECKS:
        try:
            ok, d = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
