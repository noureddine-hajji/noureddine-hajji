"""Red team of the « sécurité solide » level (owner, 2026-12-24; method and figures: docs/methode-securite-solide.md).

A sécurité is solid from 80 %, ten points above the 70 % threshold. The zone never changes: under 80 % its reliability is « moyenne ».

  SO1 server rule: on real rows of a bac général, a techno and a pro student, the level re-derived from the served rate; the zone
      unchanged; under 80 % never « forte » nor « large »; no other zone touched
  SO2 page twin: with an average, the page reads the server's zone and level; « Pourquoi cette zone ? » gives the reason
  SO3 wording: the page's numbers come from the rules, short sentences, never a chance; server and page share the same level
  SO4 one answer: the map's lists, Mes vœux's counts, Plan B and the measured stability
  SO5 the evidence, re-measured on the warehouse with the document's own criterion: the level from which a published rate holds the
      threshold more often than not, learnt on half of the formations and tested on the other half
  SO6 the rejected rule stays rejected: at the same level, more candidates do not make a rate hold better
  SO7 mutation test: every seeded bug is caught
  SO8 audit 10, PR 5: a cohort is small under 5 admits of the bac (10 before); a bac général sécurité whose previous campaign's bac
      général rate is PUBLISHED under 70 % is not solid; no published figure is not a low one; « Pourquoi » says it
  SO9 the evidence of SO8, re-measured on the warehouse
  SO10 the two messages: one solid safety alone (aim for two); a techno / pro list our figures cannot confirm is not blamed

    python scripts/redteam_solide80.py [--checks SO1,SO2] [--tableau]
"""
from __future__ import annotations

import argparse
import random
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import redteam_fiabilite as FB  # noqa: E402  (its Ctx: a mutated module is loaded in memory)
from redteam_audit8g import con, node  # noqa: E402

CHECKS: list = []
REPERE, SOLIDE = 70.0, 80.0             # the owner's rule, typed here on purpose
PROFILS = (("bg", "MATHS+SES", None, "ab"), ("bg", "MATHS+PC", None, "b"), ("bt", None, "sti2d", "ab"),
           ("bp", None, "metiers du commerce et de la vente option a animation et gestion d espace commercial", "ab"))
WHY = FB.PAGE + ("lectureOf", "parseMoyenne", "validMoyenne", "routeSolide", "zoneWhyData")
DOC = ROOT / "docs" / "methode-securite-solide.md"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def sous_solide(f: dict) -> bool:
    """A sécurité read on a rate under the solid level."""
    return f["zone"] == "securite" and f["taux_zone"] < SOLIDE


def rows(J, k, profils=PROFILS, **kw) -> list:
    types = [r[0] for r in k.execute("SELECT DISTINCT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL ORDER BY 1").fetchall()]
    cods = [r[0] for r in k.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchall()]
    return [(p, f) for p in profils for f in J.stage2(k, p[1], p[3], types[0], serie=p[0], voie=p[2], only=cods, types=types,
                                                      limit=40000, villes=False, **kw)["formations"]]


def nette(f: dict) -> bool:
    """Nothing else than the level can make this sécurité less than solid."""
    return not f["hesite"] and not f["small_cohort"] and not f["lec"]["une"] and not f["lec"]["route"]


@check("SO1 server rule: the level on the served rate, the zone unchanged, nothing else touched")
def so1(c: FB.Ctx):
    import suptracker.journey as JR
    J, k, bad, seen = c.mod("journey"), con(), [], {}
    if J.ZONE_RULES.get("solide_access") != SOLIDE or J.ZONE_RULES["securite_access"] != REPERE:
        bad.append(("levels", J.ZONE_RULES))
    if k is None:
        return not bad, f"rule only; {bad}"
    try:
        for p, f in rows(J, k):
            L = f["lec"]
            if L["ferme"] or L["rare"] or L["fragile"]:
                continue
            rd = JR.zone_reading(p[0], p[3], L["kt"], L["n"], [], 1.0, L["s"])
            brut = JR.classify_zone(f["taux_zone"], rd["cdf_zone"], *rd["ci_zone"], L["spe"])
            if f["zone"] != brut["zone"]:
                bad.append(("zone moved", f["cod_aff_form"], f["zone"], brut["zone"]))
            if f["zone"] == "securite":
                want = brut["uncertain"] or bool(L["une"]) or bool(L["route"]) or bool(L["bas"]) or bool(L["muet"]) or f["taux_zone"] < SOLIDE      # lec.bas, lec.muet: re-derived in redteam_tenue TN8 and TN10
                if f["uncertain"] != want or f["hesite"] != brut["uncertain"] or (sous_solide(f) and f["large"]):
                    bad.append(("sécurité", f["cod_aff_form"], f["taux_zone"], f["uncertain"], want))
                if (f["fiabilite"] == "forte") != (not want and not f["small_cohort"]):
                    bad.append(("solid", f["cod_aff_form"], f["fiabilite"]))
                if nette(f):
                    s = seen.setdefault(p[0], [0, 0])
                    s[sous_solide(f) is False] += 1
            elif f["zone"] in FB.ZS and f["uncertain"] != brut["uncertain"]:
                bad.append(("another zone touched", f["cod_aff_form"]))
    finally:
        k.close()
    vide = any(0 in seen.get(s, [0, 0]) for s in ("bg", "bt", "bp"))
    return not bad and not vide, f"net sécurités under / from {SOLIDE:.0f} %: {seen}; problems {bad[:3]}"


@check("SO2 page twin: same zone and level with an average; « Pourquoi cette zone ? » gives the reason")
def so2(c: FB.Ctx):
    J, k = c.mod("journey"), con()
    if k is None:
        return True, "no warehouse"
    P, cases, want = PROFILS[:1] + PROFILS[2:3], [], []
    try:
        band = {(p, f["cod_aff_form"]): f for p, f in rows(J, k, P)}
        for p, f in rows(J, k, P, moyenne=13.2):
            b = band[(p, f["cod_aff_form"])]
            if b["zone"] in FB.ZS and b["taux_zone"] is not None and 60 <= b["taux_zone"] <= 90:
                cases.append({**{x: b[x] for x in ("zone", "uncertain", "large", "hesite", "small_cohort", "taux_zone", "taux_acces_ens", "taux_zone_source", "lec")}, "serie": p[0]})
                want.append([f["zone"], f["fiabilite"]])
    finally:
        k.close()
    out = node(c.js, WHY, "IN.map((b) => { const r = relire(b, 'ab', 13.2), w = zoneWhyData(b, null); return [r.zone, r.fiabilite, !!w, w && w.unc]; })", cases)
    bad = [(w, o) for w, o in zip(want, out) if o[:2] != w]
    bad += [("why", b["zone"], b["taux_zone"], o) for b, o in zip(cases, out)
            if not o[2] or (sous_solide(b) and nette({**b, "small_cohort": False})) != (o[3] == "proche")]
    n = sum(o[3] == "proche" for o in out)
    return not bad and n > 100, f"{len(cases)} rows between 60 and 90 %, {n} explained by the level; problems {bad[:3]}"


@check("SO3 wording: numbers from the rules, short sentences, never a chance, one level in the server and the page")
def so3(c: FB.Ctx):
    bad = []
    rules = node(c.js, ("ZONE_RULES",), "ZONE_RULES")
    J = c.mod("journey")
    if rules != J.ZONE_RULES:
        bad.append(("server and page rules", {k for k in set(rules) | set(J.ZONE_RULES) if rules.get(k) != J.ZONE_RULES.get(k)}))
    defs = node(c.js, ("ZONE_RULES", "SMALL_COHORT", "solideDef"), "['bg','bt','bp'].map(solideDef)")
    if not all("au moins 80 %" in d for d in defs) or "au moins 70 % à la précédente" not in defs[1] or "au moins 70 % à la précédente" not in defs[2]:
        bad.append(("definition", defs))
    line = next((x for x in c.js.splitlines() if 'x.unc === "proche") more.push(' in x), "")
    m = re.search(r"more\.push\((`.*`)\)", line)
    if not m:
        bad.append("the panel does not print the reason")
    else:
        t = node(c.js, ("fmt", "ZONE_RULES"), f"((R) => {m.group(1)})(ZONE_RULES)")
        if not all(w in t for w in ("moins de 10 points", "repère de 70 %", "Entre 70 et 80 %", "une fois sur deux", "Sous 80 %", "jamais comptée solide")) or re.search(r"\b[78]0\b", m.group(1)):
            bad.append(("reason", t))
        if any(len(s.split()) > 30 for s in re.split(r"(?<=\.)\s", t)) or re.search(r"chances? d|probabilit|\btu\b", t):
            bad.append(("sentence", t))
    api = apitext.API.read_text(encoding="utf-8")
    if "Une sécurité est « solide » à partir de 80 %" not in api:
        bad.append("the method help does not give the level")
    return not bad, f"{defs[0][:150]}…; problems {bad[:3]}"


@check("SO4 one answer: the map, Mes vœux, Plan B, the measured stability")
def so4(c: FB.Ctx):
    from suptracker import voeux
    import suptracker.carte as CA
    CAL, k, bad = c.mod("calibration"), con(), []
    if k is None:
        return True, "no warehouse"
    try:
        rs = [f for _, f in rows(c.mod("journey"), k, PROFILS[:1]) if (sous_solide(f) and nette(f)) or (f["zone"] == "securite" and f["lec"]["une"] and not f["hesite"])]
        cods = [f["cod_aff_form"] for f in rs]
        pub = {(z, bool(u)) for z, u in k.execute("SELECT zone, uncertain FROM mart.zone_persistence").fetchall()}
        if any(CAL.persistence_key(f) in pub for f in rs):
            bad.append("a stability measured on other sécurités is given to it")
        z = CA.zones(k, CA.TOUS, None, "MATHS+SES", "ab", "bg")
        inc, lar = set(z["incertaines"]), set(z["larges"])
        lost = [x for x in cods if z["zones"].get(x) == "securite" and (x not in inc or x in lar)]
        if lost:
            bad.append(("map", lost[:3]))
        L = voeux.read_list(voeux.evaluate(k, cods[:8], serie="bg", dkey="MATHS+SES", mention="ab")["voeux"])
        if L["securite_sure"] or L["securite_large"] or not L["zones"]["securite"]:
            bad.append(("Mes vœux counts them solid", L["securite_sure"], L["zones"]))
        return not bad and len(cods) > 50, f"{len(cods)} net sécurités under {SOLIDE:.0f} %; problems {bad[:3]}"
    finally:
        k.close()


# ------------------------------------------------------------------ the evidence
def paires(k, source: str, bac: str) -> list[tuple]:
    """(formation, rate, next campaign's rate, candidates) of the same published line, at 70 % or more, 20 candidates in both.
    The LATEST transition only, for both sources: an older one never hides what the new campaign says (Codex, PR 310)."""
    if source == "fiche":
        q = k.execute("""SELECT a.cod_aff_form, a.taux, b.taux, a.candidats FROM core.fiche_profil a JOIN core.fiche_profil b
            ON a.cod_aff_form = b.cod_aff_form AND a.bac = b.bac AND b.annee = a.annee + 1
            WHERE a.bac = ? AND a.annee = (SELECT max(annee) - 1 FROM core.fiche_profil) AND a.candidats >= 20 AND b.candidats >= 20 AND a.taux IS NOT NULL AND b.taux IS NOT NULL""", [bac]).fetchall()
    else:
        q = k.execute("""SELECT a.cod_aff_form, 100.0 * a.en_position / a.confirmes, 100.0 * b.en_position / b.confirmes, a.confirmes
            FROM core.rapport_doublette a JOIN core.rapport_doublette b ON a.cod_aff_form = b.cod_aff_form AND b.session = a.session + 1
              AND a.bac = b.bac AND a.libelle = b.libelle
            WHERE a.bac = ? AND a.session = (SELECT max(session) - 1 FROM core.rapport_doublette) AND NOT a.autres AND NOT b.autres
              AND a.confirmes >= 20 AND b.confirmes >= 20 AND a.en_position <= a.confirmes AND b.en_position <= b.confirmes""", [bac]).fetchall()
    return sorted(r for r in q if r[1] >= REPERE)


def tient(rs) -> float:
    return 100 * sum(r[2] >= REPERE for r in rs) / len(rs) if rs else float("nan")


def bascule(rs) -> float | None:
    """The smallest level from which a rate holds more often than not: 2-point steps, made monotone (pool adjacent violators)."""
    pas = defaultdict(lambda: [0, 0])
    for _, p, q, _n in rs:
        if p < 100:
            pas[p // 2 * 2][0] += q >= REPERE
            pas[p // 2 * 2][1] += 1
    o: list = []
    for lvl in sorted(pas):
        o.append([lvl, *pas[lvl]])
        while len(o) > 1 and o[-2][1] * o[-1][2] > o[-1][1] * o[-2][2]:
            x = o.pop()
            o[-1][1] += x[1]
            o[-1][2] += x[2]
    return next((lvl for lvl, s, n in o if 2 * s >= n), None)


def derniere_transition() -> list:
    """Three campaigns by hand (85, 85, then 40 %): each source must give the last transition alone."""
    import duckdb
    k, bad = duckdb.connect(), []
    k.execute("CREATE SCHEMA core")
    k.execute("CREATE TABLE core.fiche_profil AS SELECT 'F' cod_aff_form, 'bg' bac, a annee, 100 candidats, t taux FROM (VALUES (2025, 85.0), (2026, 85.0), (2027, 40.0)) v(a, t)")
    k.execute("""CREATE TABLE core.rapport_doublette AS SELECT 'F' cod_aff_form, 'bg' bac, 'L' libelle, false autres, a session, 100 confirmes, t en_position
        FROM (VALUES (2025, 85), (2026, 85), (2027, 40)) v(a, t)""")
    for src in ("ligne", "fiche"):
        got = [tuple(float(x) for x in r[1:3]) for r in paires(k, src, "bg")]
        if got != [(85.0, 40.0)]:
            bad.append((src, got))
    k.close()
    return bad


@check("SO5 the evidence: the level learnt on half of the formations, tested on the other half")
def so5(c: FB.Ctx):
    melange = derniere_transition()
    if melange:
        return False, f"an older transition is mixed with the last one: {melange}"
    k = con()
    if k is None:
        return True, "no warehouse"
    out, bad, rng = {}, [], random.Random(7)
    try:
        for src in ("ligne", "fiche"):
            for bac in ("bg", "bt", "bp"):
                rs, seuils, haut, bas = paires(k, src, bac), [], [], []
                cods = sorted({r[0] for r in rs})
                for _ in range(20):
                    a = set(rng.sample(cods, len(cods) // 2))
                    seuils.append(bascule([r for r in rs if r[0] in a]) or 100.0)
                    test = [r for r in rs if r[0] not in a]
                    haut.append(tient([r for r in test if r[1] >= SOLIDE]))
                    bas.append(tient([r for r in test if r[1] < SOLIDE]))
                med, h, b = sorted(seuils)[10], sum(haut) / 20, sum(bas) / 20
                out[f"{src} {bac}"] = (len(rs), med, round(h), round(b))
                # the document's criterion for keeping 80 %: learnt level between 72 and 84; above it, two rates in three hold
                if len(rs) >= 300 and (not 72 <= med <= 84 or h < 66 or h - b < 20 or not 25 <= b <= 60):
                    bad.append(f"{src} {bac}")
        return not bad, f"(lines, level learnt, % holding from 80, % holding under 80) {out}; to revise {bad}"
    finally:
        k.close()


@check("SO6 the rejected rule: at the same level, more candidates do not make a rate hold better")
def so6(c: FB.Ctx):
    k = con()
    if k is None:
        return True, "no warehouse"
    try:
        rs = [r for r in paires(k, "ligne", "bg") if r[1] < SOLIDE]
        peu, bcp = [r for r in rs if r[3] < 100], [r for r in rs if r[3] >= 250]
        a, b = tient(peu), tient(bcp)
        return len(bcp) > 100 and b - a < 10, f"70-80 %, bac général: {a:.0f} % hold with 20-99 candidates ({len(peu)}), {b:.0f} % with 250 or more ({len(bcp)})"
    finally:
        k.close()


J_, A_ = "journey", "js"
MUTANTS = [
    ("the level forgotten", J_, 'x["taux_zone"] < ZONE_RULES["solide_access"]:', 'x["taux_zone"] < 0:', "SO1"),
    ("the level at the threshold", J_, '"solide_access": 80.0', '"solide_access": 70.0', "SO1"),
    ("80 % itself refused", J_, 'x["taux_zone"] < ZONE_RULES["solide_access"]:', 'x["taux_zone"] <= ZONE_RULES["solide_access"]:', "SO1"),
    ("the official rate read instead of the zone's", J_, 'x["taux_zone"] < ZONE_RULES["solide_access"]:', '(x["taux_acces_ens"] or 0) < ZONE_RULES["solide_access"]:', "SO1"),
    ("every zone made uncertain", J_, 'if x["zone"] == "securite" and x["taux_zone"] < ZONE_RULES["solide_access"]:', 'if x["zone"] in ("securite", "cible") and x["taux_zone"] < ZONE_RULES["solide_access"]:', "SO1"),
    ("the page forgets the level with an average", A_, 'if (zone === "securite" && taux < ZONE_RULES.solide_access) uncertain = true;', "", "SO2"),
    ("« Pourquoi » forgets it", A_, 'if (!unc && c.zone === "securite" && taux < ZONE_RULES.solide_access) unc = "proche";', "", "SO2"),
    ("the page's level differs", A_, "solide_access: 80.0", "solide_access: 75.0", "SO3"),
    ("the panel does not print the reason", A_, 'if (x.unc === "proche") more.push(', 'if (x.unc === "proche") void (', "SO3"),
    ("the definition keeps 70 %", A_, "le taux retenu pour votre profil atteignait au moins ${R.solide_access} %", "le taux retenu pour votre profil atteignait au moins ${R.securite_access} %", "SO3"),
    ("a stability given to a sécurité its previous campaign holds back", "calibration", ' or (z.get("lec") or {}).get("une")', "", "SO4"),
    ("ten admits again in the server", J_, "SMALL_COHORT = 5", "SMALL_COHORT = 10", "SO8"),
    ("ten admits again in the page", A_, "const SMALL_COHORT = 5;", "const SMALL_COHORT = 10;", "SO8"),
    ("the bac général's campaign before forgotten", J_, 'avant.get(x["cod_aff_form"], 100.0) < ZONE_RULES["securite_access"]', "False", "SO8"),
    ("no published figure read as a low one", J_, 'avant.get(x["cod_aff_form"], 100.0)', 'avant.get(x["cod_aff_form"], 0.0)', "SO8"),
    ("the same campaign read twice", J_, '.get("session") or latest) - 1, []).append(c)', '.get("session") or latest), []).append(c)', "SO8"),
    ("a bac général reads the techno reason", A_, 'if (x.unc === "une" && x.serie === "bg") more.push(', 'if (x.unc === "une" && x.serie === "zz") void (', "SO8"),
    ("one solid safety is enough (server)", "voeux", "if sure == 1:", "if False:", "SO10"),
    ("one solid safety is enough (page)", A_, 'if (sure === 1) msgs.push', 'if (sure === -1) msgs.push', "SO10"),
    ("a list without its series is said unconfirmed", A_, '!["bt", "bp"].includes(p.serie) || !p.voie) return 0;', '!["bt", "bp"].includes(p.serie)) return 0;', "SO10"),
    ("a previous campaign known to be low is called a missing figure", A_, "&& !v.lec.une && !v.lec.bas && (v.lec.route", "&& !v.lec.bas && (v.lec.route", "SO10"),
    ("a low rate said high", A_, "&& tauxZone(v) >= ZONE_RULES.solide_access && !v.lec.une", "&& !v.lec.une", "SO10"),
    ("the bac techno definition forgets the campaign before", A_, ", et au moins ${R.securite_access} % à la précédente", "", "SO3"),
]


@check("SO8 five admits, and the bac général's previous campaign: re-derived, and said")
def so8(c: FB.Ctx):
    J, k, bad = c.mod("journey"), con(), []
    if J.SMALL_COHORT != 5 or node(c.js, ("SMALL_COHORT",), "SMALL_COHORT") != 5:
        bad.append(("small cohort", J.SMALL_COHORT))
    if k is None:
        return not bad, f"rule only; {bad}"
    try:
        y = k.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        # its own reading: the fiche's row as printed, agreeing with the ministry's candidates, 20 of them, a proposal at least
        avant = {(a + 1, cod): t for a, cod, t in k.execute("""SELECT f.annee, f.cod_aff_form, f.taux FROM core.fiche_profil f JOIN core.formation_year m
            ON m.cod_aff_form = f.cod_aff_form AND m.session = f.annee WHERE f.bac = 'bg' AND f.taux IS NOT NULL AND f.concorde
              AND f.candidats >= 20 AND m.prop_tot_bg IS DISTINCT FROM 0""").fetchall()}
        adm = {b: dict(k.execute(f"SELECT cod_aff_form, acc_{b} FROM core.formation_year WHERE session = ?", [y]).fetchall()) for b in ("bg", "bt", "bp")}
        cases, n = [], {"held back": 0, "no figure": 0, "5 to 9": 0}
        for p, f in rows(J, k):
            cod, a = f["cod_aff_form"], adm[p[0]].get(f["cod_aff_form"]) or 0
            if f["small_cohort"] != (a < 5):
                bad.append(("small", cod, a, f["small_cohort"]))
            n["5 to 9"] += 5 <= a < 10 and f["fiabilite"] == "forte" and f["zone"] == "securite"
            if p[0] != "bg":
                continue
            t = avant.get(((f["taux_zone_source"] or {}).get("session") or y, cod))
            if bool(f["lec"]["une"]) != (t is not None and t < REPERE):
                bad.append(("previous campaign", cod, t, f["lec"]["une"]))
            if f["zone"] == "securite" and f["taux_zone"] >= SOLIDE and not f["hesite"]:
                n["no figure"] += t is None and f["fiabilite"] == "forte"
                if t is not None and t < REPERE:
                    n["held back"] += 1
                    if f["fiabilite"] != "moyenne" or f["large"]:
                        bad.append(("still solid", cod, t, f["fiabilite"]))
                    cases.append({**{x: f[x] for x in ("zone", "uncertain", "large", "hesite", "small_cohort", "taux_zone", "taux_acces_ens", "taux_zone_source", "lec")}, "serie": "bg"})
    finally:
        k.close()
    why = node(c.js, WHY, "IN.map((b) => (zoneWhyData(b, null) || {}).unc)", cases)
    if set(why) != {"une"}:
        bad.append(("why", set(why)))
    line = next((x for x in c.js.splitlines() if 'x.unc === "une" && x.serie === "bg") more.push(' in x), "")
    m = re.search(r"more\.push\((`.*`)\)", line)
    t = node(c.js, ("fmt", "ZONE_RULES"), f"((R) => {m.group(1)})(ZONE_RULES)") if m else ""
    d = node(c.js, ("ZONE_RULES", "SMALL_COHORT", "solideDef"), "solideDef('bg')")
    if "était sous 70 %" not in t or "au moins 5 admis de votre bac" not in d or "campagne précédente, il doit atteindre au moins 70 %" not in d:
        bad.append(("words", t, d))
    if any(len(s.split()) > 30 for s in re.split(r"(?<=\.)\s", t)) or re.search(r"chances? d|probabilit|\btu\b", t):
        bad.append(("sentence", t))
    return not bad and all(n.values()), f"sécurités {n}; problems {bad[:3]}"


@check("SO9 the evidence of five admits and of the campaign before, re-measured")
def so9(c: FB.Ctx):
    k = con()
    if k is None:
        return True, "no warehouse"
    try:
        out, bad = {}, []
        # the ministry's rates, three campaigns in a row: 80 % or more at t, still 70 % or more at t + 1, by the rate at t - 1
        for t in (r[0] for r in k.execute("SELECT DISTINCT session FROM core.formation_year ORDER BY 1").fetchall()[1:-1]):
            q = k.execute("""SELECT a.taux_acces_ens < 70, avg((n.taux_acces_ens >= 70)::INT) * 100, count(*) FROM core.formation_year a
                JOIN core.formation_year b ON a.cod_aff_form = b.cod_aff_form AND b.session = a.session + 1
                JOIN core.formation_year n ON a.cod_aff_form = n.cod_aff_form AND n.session = a.session + 2
                WHERE a.session = ? AND b.taux_acces_ens >= 80 AND a.taux_acces_ens IS NOT NULL AND n.taux_acces_ens IS NOT NULL GROUP BY 1""", [t - 1]).fetchall()
            r = {bool(x): (round(h), m) for x, h, m in q}
            out[t] = {"under 70 before": r[True], "70 or more": r[False]}
            if r[True][0] > r[False][0] - 10 or r[True][1] < 100:
                bad.append(("the campaign before", t, r))
        # the student's own bac, 80 % or more on the fiche: 5 to 9 admits hold like 10 to 19 (never 10 points worse)
        for bac in ("bg", "bt", "bp"):
            adm = dict(k.execute(f"SELECT cod_aff_form, acc_{bac} FROM core.formation_year WHERE session = (SELECT max(annee) - 1 FROM core.fiche_profil)").fetchall())
            rs = [r for r in paires(k, "fiche", bac) if r[1] >= SOLIDE]
            peu, plus = [r for r in rs if 5 <= (adm.get(r[0]) or 0) < 10], [r for r in rs if 10 <= (adm.get(r[0]) or 0) < 20]
            out[bac] = {"5-9": (round(tient(peu)), len(peu)), "10-19": (round(tient(plus)), len(plus))}
            if len(peu) < 100 or tient(peu) < tient(plus) - 10:
                bad.append((bac, out[bac]))
        return not bad, f"{out}; to revise {bad}"
    finally:
        k.close()


def _v(**kw) -> dict:
    return {"status": "ok", "serie": "bt", "zone": "securite", "uncertain": False, "small_cohort": False, "large": False, "hesite": False,
            "taux_zone": 88.0, "taux_acces_ens": 88.0, "taux_zone_source": None, "lec": {"route": False, "une": False}, **kw}


@check("SO10 the messages: two solid safeties, and a list our figures cannot confirm is not blamed")
def so10(c: FB.Ctx):
    V, bad = c.mod("voeux"), []
    lists = {"one": [_v()], "two": [_v(), _v()], "none": [_v(uncertain=True)], "one of two": [_v(), _v(small_cohort=True)], "cible": [_v(zone="cible")], "empty": []}
    py = {n: [(m["niveau"], m["code"]) for m in V.read_list(x)["messages"]] for n, x in lists.items()}
    js = node(c.js, ("VX_SITUATED", "readList"), "Object.fromEntries(Object.entries(IN).map(([n, x]) => [n, readList(x).messages.map((m) => [m.niveau, m.code])]))", lists)
    for n, got in py.items():
        if [list(x) for x in got] != js[n] or (("info", "une_seule_securite") in got) != n.startswith("one"):
            bad.append((n, got, js[n]))
        if ("info", "equilibree") in got and n.startswith("one"):
            bad.append((n, "said balanced with one solid safety"))
    prof = {"serie": "bt", "voie": "sti2d"}
    R = {"route": True, "une": False}
    cas = [([_v(uncertain=True, lec=R)], prof, 1), ([_v(small_cohort=True), _v(uncertain=True, lec=R)], prof, 2), ([_v(uncertain=True, lec=R)], {"serie": "bt"}, 0),
           ([_v(uncertain=True, lec=R, taux_zone=75.0)], prof, 0), ([_v(uncertain=True, lec=R, hesite=True)], prof, 0), ([_v(small_cohort=True, absente_carte=True)], prof, 0),
           ([_v(small_cohort=True, zone="cible")], prof, 0), ([_v(uncertain=True, lec={"route": False, "une": True})], prof, 0),
           ([_v(small_cohort=True, uncertain=True, lec={"route": False, "une": True})], prof, 0), ([_v(uncertain=True, lec={"route": True, "une": True})], prof, 0),
           ([_v(small_cohort=True, serie="bg")], {"serie": "bg", "spe1": "MATHS", "spe2": "SES"}, 0), ([_v(small_cohort=True)], None, 0)]
    got = node(c.js, ("isNum", "isReo", "tauxZone", "ZONE_RULES", "vxPeuPublie"), "IN.map(([v, p]) => vxPeuPublie(v, p))", [x[:2] for x in cas])
    bad += [("not enough published", i, g, w[2]) for i, (g, w) in enumerate(zip(got, cas)) if g != w[2]]
    txt = [*node(c.js, ("fmt", "vxPeuTxt"), "[1, 2].map(vxPeuTxt)"), re.search(r'une_seule_securite: "([^"]+)"', c.js).group(1)]
    if any(len(s.split()) > 30 for t in txt for s in re.split(r"(?<=[.:])\s", t)) or any(re.search(r"chances? d|probabilit|\btu\b|garanti", t) for t in txt):
        bad.append(("sentence", txt))
    if not all("nous n'avons pas assez de chiffres publiés" in t and "Votre liste n'est pas en cause" in t for t in txt[:2]) or "au moins deux" not in txt[2]:
        bad.append(("words", txt))
    if 'm.code === "aucune_securite" ? vxAlerte(L, vx, peu)' not in c.js or ": peu ? vxPeuTxt(peu) : VX_MSG.aucune_securite;" not in c.js or "vxPeuPublie(vx, prof || null) ?" not in c.js:
        bad.append("a page does not say it")
    return not bad, f"{len(lists)} lists, {len(cas)} cases; problems {bad[:3]}"


@check("SO7 mutation test: every seeded bug is caught")
def so7(c: FB.Ctx):
    by, missed = {f.check_name.split()[0]: f for f in CHECKS}, []
    for name, where, a, b, target in MUTANTS:
        src = getattr(c, where)
        if src.count(a) != 1:
            missed.append(f"{name}: anchor found {src.count(a)} times")
            continue
        try:
            ok = by[target](FB.Ctx(**{where: src.replace(a, b)}))[0]
        except Exception as e:  # noqa: BLE001 - a crash proves nothing
            ok = f"crash {type(e).__name__}: {str(e)[:80]}"
        if ok is not False:
            missed.append(f"{name} ({ok})")
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


def tableau() -> None:
    """The document's table, printed from the warehouse."""
    k = con()
    for src in ("ligne", "fiche"):
        for bac in ("bg", "bt", "bp"):
            rs = paires(k, src, bac)
            cells = [f"{tient([r for r in rs if a <= r[1] < b]):.0f} %" for a, b in ((70, 75), (75, 80), (80, 85), (85, 90), (90, 101))]
            print(f"| {src} | {bac} | {len(rs)} | " + " | ".join(cells) + f" | {bascule(rs):.0f} % |")


def run(checks=None) -> list[dict]:
    c, out = FB.Ctx(), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
        print("PASS" if ok else "FAIL", fn.check_name, "—", detail, f"({out[-1]['s']} s)", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    ap.add_argument("--tableau", action="store_true")
    a = ap.parse_args()
    if a.tableau:
        tableau()
        sys.exit(0)
    sys.exit(0 if all(r["ok"] for r in run({x for x in a.checks.split(",") if x} or None)) else 1)
