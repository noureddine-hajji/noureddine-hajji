"""Red team of the solid sécurité of a bac techno / pro read on the route's published rate (owner, 2026-12-26).

    python scripts/redteam_solide_voies.py [--db data/suptracker.duckdb] [--real] [--tableau]

SV1 the rule, case by case: the fiche's rate, 90 % at two campaigns running, nothing else
SV2 real: the formations freed from « read on the whole route » are exactly those a plain SQL query finds; the student's own row still comes first
SV3 real: why 90 and not 80, measured on the 2026 lines of the students who had no line of their own in 2025
SV4 real: what the students get: a bac techno and a bac pro without a series have solid sécurités again, each one at 90 % or more
SV5 the page: the same thresholds, the reading of an average, « Pourquoi cette zone ? », the definition, in plain sentences
SV6 mutants, in memory
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402

SRC = ROOT / "suptracker"
CHECKS: list = []
NIVEAU = 90.0                    # frozen here: the rule the owner was shown


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db, real, journey=None, js=None, tableau=False):
        self.real, self.tableau = real, tableau
        self.journey = journey or (SRC / "journey.py").read_text(encoding="utf-8")
        self.js = js or (SRC / "static" / "app.js").read_text(encoding="utf-8")
        self.con = duckdb.connect(str(db), read_only=True) if real else None
        self.J = types.ModuleType("suptracker.journey_lu")
        self.J.__package__ = "suptracker"
        sys.modules[self.J.__name__] = self.J            # dataclasses look their module up
        exec(compile(self.journey, "journey.py", "exec"), self.J.__dict__)
        self._rows: dict = {}

    def rows(self, serie, mention, voie=None):
        """Every formation of the map read for a profile, by the module under test."""
        k = (serie, mention, voie)
        if k not in self._rows:
            from suptracker import carte as CA
            items = CA._zone_types(self.con)
            types_ = sorted({f["type_key"] or self.J.SANS_TYPE for f in items})
            self._rows[k] = self.J.stage2(self.con, None, mention, types_[0], None, serie=serie, only=[f["cod_aff_form"] for f in items], types=types_,
                                          limit=len(items) + 1, villes=False, voie=voie)["formations"]
        return self._rows[k]


@check("SV1 the rule, case by case")
def sv1(c):
    f, bad = c.J.route_solide, []
    lu = lambda t, s="fiche": {"taux": t, "source": s}                                       # noqa: E731
    oui = [(lu(90.0), 90.0), (lu(100.0), 91.0)]
    non = [(lu(89.0), 95.0), (lu(95.0), 89.0), (lu(95.0), None), (None, 95.0), (lu(95.0, "rapport_bac"), 95.0), (lu(95.0, "tous"), 95.0), (lu(95.0, "voie"), 95.0)]
    bad += [("refused", x) for x in oui if not f(*x)] + [("accepted", x) for x in non if f(*x)]
    if c.J.ZONE_RULES["solide_route"] != NIVEAU:
        bad.append("level")
    if '"route": serie != "bg" and not own_line and not route_solide(lu, avant.get(x["cod_aff_form"])),' not in c.journey:
        bad.append("lec.route does not read the rule")
    if "avant = prev_route(con, pub, [r[0] for r in rows], latest, serie)" not in c.journey or "PO.route(con, cs, serie, y)" not in c.journey:
        bad.append("the campaign before is not the student's route")
    return not bad, bad


def deux_ans(con, bac, niveau, a=2025, b=2026) -> set:
    """The rule's formations by a plain query: the fiche's own counts (as the ministry's when it published them), no proposal = no rate."""
    return {r[0] for r in con.execute("""SELECT x.cod_aff_form FROM core.fiche_profil x JOIN core.fiche_profil y USING (cod_aff_form, bac)
        WHERE x.annee = ? AND y.annee = ? AND bac = ? AND x.taux >= ? AND y.taux >= ? AND x.candidats >= 20 AND y.candidats >= 20""", [a, b, bac, niveau, niveau]).fetchall()}


@check("SV2 real: exactly the formations of a plain query; the student's own row first")
def sv2(c):
    if not c.real:
        return True, "skipped: no real warehouse"
    bad, n = [], {}
    for bac, mention, voie in (("bt", "ab", None), ("bp", "b", None), ("bt", "ab", "sti2d")):
        rows, sql = c.rows(bac, mention, voie), deux_ans(c.con, bac, NIVEAU)
        lues = {f["cod_aff_form"] for f in rows if (f["taux_zone_source"] or {}).get("source") == "voie"}
        libres = {f["cod_aff_form"] for f in rows if f["lec"]["route"] is False} - lues
        # the usable() filter of the fiche's rows may refuse a few that the plain query keeps, never the reverse
        if libres - sql:
            bad.append((bac, voie, "freed without the two rates", sorted(libres - sql)[:4]))
        manque = {f["cod_aff_form"] for f in rows} & sql - libres - lues
        if len(manque) > 0.03 * len(sql):
            bad.append((bac, voie, "forgotten", len(manque), sorted(manque)[:4]))
        for f in rows:                              # the student's own row decides when it is published, whatever the route's rate
            if f["cod_aff_form"] in lues and f["zone"] == "securite" and f["taux_zone"] < 80 and not f["uncertain"]:
                bad.append((bac, "own row under 80 called solid", f["cod_aff_form"]))
        n[f"{bac} {voie or ''}".strip()] = len(libres)
    return not bad and min(n.values()) > 100, {"freed": n, "bad": bad[:4]}


def tenue(c, bac, niveau):
    """(lines, still 70 % or more, under 50 %) at the 2026 campaign, for the students with no line of their own in 2025, in the formations
    whose route reached `niveau` in 2025 (the fiche) and in 2024 (our estimate: the fiches of 2024 do not exist)."""
    e, n = c.J.series_access_sql(bac, "x"), c.J.series_candidates_sql(bac, "x")
    return c.con.execute(f"""WITH avant AS (SELECT x.cod_aff_form AS cod, {e} AS t, {n} AS n FROM core.formation_year x WHERE x.session = 2024),
        ligne AS (SELECT cod_aff_form AS cod, session, autres, libelle, 100.0 * en_position / confirmes AS t FROM core.rapport_doublette
                  WHERE bac = '{bac}' AND confirmes >= 20 AND en_position <= confirmes),
        f AS (SELECT p.cod_aff_form AS cod FROM core.fiche_profil p JOIN avant a ON a.cod = p.cod_aff_form
              WHERE p.annee = 2025 AND p.bac = '{bac}' AND p.candidats >= 20 AND p.taux >= {niveau} AND a.t >= {niveau} AND a.n >= 20)
        SELECT count(*), 100.0 * avg((l.t >= 70)::INT), 100.0 * avg((l.t < 50)::INT) FROM f JOIN ligne l ON l.cod = f.cod AND l.session = 2026
        WHERE l.autres OR NOT EXISTS (SELECT 1 FROM ligne o WHERE o.cod = l.cod AND o.session = 2025 AND NOT o.autres AND o.libelle = l.libelle)""").fetchone()


@check("SV3 real: at 90 % the students without a line of their own are protected, at 80 % they are not")
def sv3(c):
    if not c.real:
        return True, "skipped: no real warehouse"
    t = {(b, k): tenue(c, b, k) for b in ("bt", "bp") for k in (80, 90, 95)}
    if c.tableau:
        for (b, k), (n, h, s) in t.items():
            print(f"  {b} {k} % two campaigns: {n} lines, {h:.1f} % still at 70 % or more, {s:.1f} % under 50 %")
    bad = [(b, "holds less than two times in three", t[b, 90]) for b in ("bt", "bp") if t[b, 90][0] < 200 or t[b, 90][1] < 200 / 3]
    bad += [(b, "80 % would do as well", t[b, 80], t[b, 90]) for b in ("bt", "bp") if t[b, 90][1] - t[b, 80][1] < 5]
    return not bad, bad or {f"{b} {k}": tuple(round(x, 1) for x in v) for (b, k), v in t.items()}


@check("SV4 real: a bac techno and a bac pro without a series have solid sécurités, each at 90 % or more")
def sv4(c):
    if not c.real:
        return True, "skipped: no real warehouse"
    bad, n = [], {}
    for bac, mention in (("bt", "sansmention"), ("bt", "ab"), ("bp", "b")):
        sol = [f for f in c.rows(bac, mention) if f["zone"] == "securite" and f["fiabilite"] == "forte"]
        n[f"{bac} {mention}"] = len(sol)
        bad += [(f["cod_aff_form"], f["taux_zone"]) for f in sol if f["taux_zone"] < NIVEAU or f["uncertain"] or f["small_cohort"]]
    return not bad and min(n.values()) >= 100, {"solid": n, "bad": bad[:4]}


def top(js, name):
    i = js.index(f"function {name}(")
    return js[i:js.index("\n}\n", i) + 3]


def ligne(js, debut):
    i = js.index(debut)
    return js[i:js.index("\n", i) + 1]


def phrases(js):
    """The sentences a student reads, made by the page's own functions."""
    prog = "\n".join([ligne(js, "const ZONE_RULES = "), "const fmt = (v) => String(v), SMALL_COHORT = 5, store = {get: () => null}, isReo = () => false, isNum = Number.isFinite;",
                      ligne(js, "const routeSolide = "), ligne(js, "const ROUTE_SINON = "), top(js, "solideDef"), "const tenueOf = () => null;", top(js, "zoneStabTxt"), top(js, "vxVoieNote")])
    prog += """
const f = (serie, route, source, une = false) => ({serie, zone: "securite", lec: {route, une}, uncertain: false, small_cohort: false, taux_zone_source: {source}});
console.log(JSON.stringify({bt: solideDef("bt"), bp: solideDef("bp"), bg: solideDef("bg"), sinon: ROUTE_SINON(), regle: ZONE_RULES.solide_route,
  note: [vxVoieNote({serie: "bt"}), vxVoieNote({serie: "bp"}), vxVoieNote({serie: "bt", voie: "sti2d"})],
  stab: [zoneStabTxt(f("bt", false, "fiche")), zoneStabTxt(f("bp", false, "voie")), zoneStabTxt(f("bg", false, "fiche"))],
  route: [routeSolide(f("bt", false, "fiche")), routeSolide(f("bt", true, "fiche")), routeSolide(f("bg", false, "fiche")), routeSolide(f("bp", false, "voie"))]}));"""
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


@check("SV5 the page: same level, the average, « Pourquoi », the definition in plain sentences")
def sv5(c):
    p, bad = phrases(c.js), []
    if p["regle"] != c.J.ZONE_RULES["solide_route"]:
        bad.append("the page's level differs")
    for k, nom in (("bt", "technologiques"), ("bp", "professionnels")):
        if "90 % deux campagnes de suite" not in p[k] or f"tous les bacs {nom} sur la fiche Parcoursup" not in p[k]:
            bad.append(f"the definition of {k}")
    if "deux campagnes de suite" in p["bg"] or p["route"] != [True, False, False, False]:
        bad.append(("who it applies to", p["route"]))
    if "90 %" not in p["stab"][0] or "70 %" not in p["stab"][1] or p["stab"][2] != "stabilité non mesurée":
        bad.append(p["stab"])
    if "votre série dans" not in p["note"][0] or "votre spécialité de bac pro dans" not in p["note"][1] or p["note"][2]:
        bad.append(p["note"])
    why, data = top(c.js, "zoneWhyHtml"), top(c.js, "zoneWhyData")
    if why.count("${ROUTE_SINON()}") != 2 or "x.prevRoute ?" not in why or "prevRoute: routeSolide(f)" not in data or "seulement si elle est lue" in why:
        bad.append("« Pourquoi cette zone ? »")
    if "${ROUTE_SINON()}" not in top(c.js, "vxSansMentionNote"):
        bad.append("the bac pro without a mention")
    for t in (p["bt"], p["bp"], p["sinon"], *p["note"][:2]):
        for ph in re.split(r"(?<=[.!?])\s+", t.strip()):
            if len(ph.split()) > 60 or re.search(r"chance|probabilit|garanti|\broute\b", ph, re.I):
                bad.append(ph)
    if any(len(ph.split()) > 30 for t in (p["sinon"], *p["note"][:2], *[x.split("Si le rapport ne publie pas")[1] for x in (p["bt"], p["bp"])]) for ph in re.split(r"(?<=[.!?])\s+", t.strip())):
        bad.append("a new sentence over 30 words")
    return not bad, bad


MUTANTS = [
    ("journey", '"solide_route": 90.0', '"solide_route": 80.0'), ("journey", 'lu["taux"] >= z and', "True and"), ("journey", "avant is not None and avant >= z", "True"),
    ("journey", "avant is not None and avant >= z", "(avant is None or avant >= z)"), ("journey", 'lu["source"] == "fiche" and lu["taux"]', 'lu["taux"]'),
    ("journey", "and not route_solide(lu,", "and not route_solide(pr,"), ("journey", "PO.route(con, cs, serie, y)", 'PO.route(con, cs, "bg", y)'),
    ("journey", "latest, serie)\n    confirme", "latest)\n    confirme"),
    ("js", "solide_route: 90.0", "solide_route: 80.0"), ("js", "&& f.lec.route === false &&", "&&"), ("js", '!!f.taux_zone_source && f.taux_zone_source.source === "fiche"', "true"),
    ("js", "prevRoute: routeSolide(f)", "prevRoute: false"), ("js", " % deux campagnes de suite${serie", " %${serie"), ("js", "${routeSolide(f) ?", "${false ?"),
]


@check("SV6 mutants")
def sv6(c):
    rate = []
    for i, (ou, a, b) in enumerate(MUTANTS):
        src = getattr(c, ou)
        a2 = a if src.count(a) == 1 else a.replace("${routeSolide(f) ?", "(routeSolide(f) ?")
        if src.count(a2) != 1:
            rate.append((i, "anchor", src.count(a2)))
            continue
        vu = False
        try:
            m = Ctx(None, False, **{ou: src.replace(a2, b.replace("${false", "(false"))})
            for _, fn in (x for x in CHECKS if x[0][:3] in ("SV1", "SV5")):
                vu = vu or not fn(m)[0]
        except Exception:
            vu = True
        if not vu:
            rate.append((i, a))
    return not rate, {"mutants": len(MUTANTS), "survive": rate}


def run(db, real=False, tableau=False):
    c, out = Ctx(db, real, tableau=tableau), []
    for name, fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": name, "ok": bool(ok), "detail": detail})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--tableau", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real, a.tableau)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "" if r["detail"] in ([], "") else r["detail"])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
