"""Red team, the zone read on the student's pair rate (owner, 2026-11-19). Bac général: when the formation's OWN cross-checked
report of the latest campaign publishes the student's pair of specialties (else its « Autres » line), for at least 20
candidates, the zone (and « sécurité large », and Plan B's +15 points) reads that rate; otherwise the official access rate,
which stays displayed as it is. Never the « Autres » line when the report's detail carries a pair label no rule knows.

    python scripts/redteam_zone_paire.py [--db data/suptracker.duckdb] [--real]

  ZP1 the rate: every stage-2 row's taux_zone and its source re-derived from an independent read of the reports (own rules,
      written apart); bac techno rows read the official rate; non-vacuous (pair lines, « Autres » lines, official fallbacks).
  ZP2 the zone: each row's zone = the REAL classify_zone on taux_zone (the official rate gives another zone on a counted share).
  ZP3 page twin (Node): relire / relireVue / carteZonesLocal read taux_zone: the page's zone for an average = the server's.
  ZP4 Plan B: why_better / whyBetter compare the zones' rate (a candidate better only on its official rate is not « acces »).
  ZP5 stability: pair-read zones measured with that method (calibration.pair_persistence), re-derived; served on such rows.
  ZP6 the guard: journey.pick_pair, rapports.pick and the page's pickRapport never claim « Autres » beside an unknown pair label
      (arts), never below 20 candidates, never an impossible line.
  ZP7 page and plumbing: the note says what the zone was read on (escaped, the served rate, the report's session), at every zone
      spot, in L'essentiel and the legend; the method text; views carry the rate; README, CLAUDE.md, tests.
  ZP8 real data (--real) and mutation test.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
import redteam_securite_large as SL  # noqa: E402  (the module loader, the node harness and the oracle's journey)
import os as _os_nf, sys as _sys_nf  # noqa: E401,E402  lot 1, PR 9: Node programs through a file (nodefile.py)
_sys_nf.path.insert(0, _os_nf.path.dirname(_os_nf.path.abspath(__file__)))
import nodefile  # noqa: E402

MODS = {**SL.MODS, "rapports": "rapports.py"}
SL.MODS.update(MODS)
JR = SL.JR
CHECKS = []
MIN_CONF = 20
DKEYS = ("MATHS+SES", "MATHS+PC", "HGGSP+SES", "ART+HLP")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx(SL.Ctx):
    def __init__(self, db: Path, real: bool = False):
        super().__init__(db, real)
        self.src["rapports"] = (ROOT / "suptracker" / "rapports.py").read_text()
        self.latest = self.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]


# ------------------------------------------------------------------------------------------------------------ oracle
def reports(c: Ctx) -> dict:
    """{cod: [(key, autres, confirmes, en_position)]} of the latest campaign's cross-checked reports, bac général tables."""
    def build():
        out = defaultdict(list)
        for cod, key, autres, conf, pos in c.con.execute("""SELECT d.cod_aff_form, d.doublette_key, d.autres, d.confirmes, d.en_position
                FROM core.rapport_doublette d, core.rapport r
                WHERE r.cod_aff_form = d.cod_aff_form AND r.session = d.session AND r.recoupe AND d.session = ? AND d.bac = 'bg'""",
                                                         [c.latest]).fetchall():
            out[cod].append((key, bool(autres), conf, pos))
        return dict(out)
    return c.memo("reports", build)


def oracle_rate(rows, dkey):
    """Written apart from journey.pick_pair: (rate, kind) or None."""
    if not rows or not dkey:
        return None
    own = [r for r in rows if r[0] == dkey and not r[1]]
    if own:
        line, kind = own[0], "paire"
    else:
        if any(r[0] is None and not r[1] for r in rows):
            return None
        bucket = [r for r in rows if r[1]]
        if not bucket:
            return None
        line, kind = bucket[0], "autres"
    conf, pos = line[2], line[3]
    if conf is None or conf < MIN_CONF or pos is None or pos > conf:
        return None
    return round(100.0 * pos / conf, 6), kind


def suivant(c: Ctx, serie: str, dkey: str | None) -> dict:
    """Owner, 2026-12-22: {cod: (rate, source)} of the campaign after the ministry's latest one, read before every other figure
    (redteam_taux_suivant.reference: plain SQL, never through journey); {} on a warehouse without those tables."""
    def build():
        import duckdb
        import redteam_taux_suivant as TS
        try:
            return TS.reference(c.con, serie, dkey, None, c.latest + 1)
        except duckdb.CatalogException:
            return {}
    return c.memo(f"suivant {serie} {dkey}", build)


def lu_suivant(c: Ctx, f: dict, serie: str, dkey: str | None):
    """None when the formation has no figure of the next campaign; else True / False: the zone reads exactly it."""
    x, src = suivant(c, serie, dkey).get(f["cod_aff_form"]), f.get("taux_zone_source")
    if x is None:
        return None
    return bool(src) and src["session"] == c.latest + 1 and src["source"] == x[1] and abs(f["taux_zone"] - x[0]) < 1e-4


def tous_suivant(c: Ctx) -> dict:
    """{cod: rate}: the next campaign's all-candidates rate (redteam_taux_suivant.tous: plain SQL), {} without the reports."""
    def build():
        import duckdb
        import redteam_taux_suivant as TS
        try:
            return TS.tous(c.con, c.latest + 1)
        except duckdb.CatalogException:
            return {}
    return c.memo("tous suivant", build)


def faux_tous(c: Ctx, f: dict, avant: float) -> bool:
    """Audit 11, PR 1: True when the zone read on the new all-candidates rate should not be, or is another rate: it only ever
    replaces a rate of the older campaign (`avant`) that would give a sécurité."""
    t, src = tous_suivant(c).get(f["cod_aff_form"]), f["taux_zone_source"]
    return t is None or not avant >= 70 > t or abs(f["taux_zone"] - t) > 1e-4 or src["session"] != c.latest + 1


def rows_of(c: Ctx, J) -> list[tuple]:
    out = []
    cur = c.con.cursor()
    tks = SL.sample_types(c)[: 2 if c.quick else 4]
    for tk in tks:
        for dkey in (DKEYS[:2] if c.quick else DKEYS):
            for f in J.stage2(cur, dkey, "ab", tk, None, serie="bg")["formations"]:
                out.append((tk, dkey, "bg", f))
        for f in J.stage2(cur, None, "ab", tk, None, serie="bt")["formations"]:
            out.append((tk, None, "bt", f))
    return out


@check("ZP1 the rate: taux_zone and its source = an independent read of the formation's own report (pair, else « Autres », >= 20, guard)")
def zp1(c: Ctx):
    J = c.mod("journey")
    rep = reports(c)
    bad, kinds = [], Counter()
    for tk, dkey, serie, f in rows_of(c, J):
        nx = lu_suivant(c, f, serie, dkey)
        if nx is not None:                             # the next campaign's figure first: this very one, nothing else
            kinds[(serie, "campagne suivante")] += 1
            if not nx:
                bad.append((tk, dkey, serie, f["cod_aff_form"], f.get("taux_zone_source"), suivant(c, serie, dkey)[f["cod_aff_form"]]))
            continue
        want = oracle_rate(rep.get(f["cod_aff_form"]), dkey) if serie == "bg" else None
        src = f.get("taux_zone_source")
        if src and src["source"] == "tous":
            kinds[(serie, "tous les candidats")] += 1
            if faux_tous(c, f, want[0] if want else src["avant"]["taux"]):
                bad.append((tk, dkey, serie, f["cod_aff_form"], src, want))
            continue
        # step 3 (2026-12-12): without a pair line the zone may read the route's PUBLISHED rate (fiche, report total), which
        # redteam_zone_profil.py re-derives (ZF1); here: never in place of a pair line, and the pair line as before
        pub = src if src and src["source"] in ("fiche", "rapport_bac") else None
        got = (src["taux"], "paire" if src["source"] == "paire" else "autres") if src and not pub else None
        if got != want or f.get("taux_zone") != (want[0] if want else pub["taux"] if pub else f["taux_acces_ens"]):
            bad.append((tk, dkey, serie, f["cod_aff_form"], got, want, f.get("taux_zone"), f["taux_acces_ens"]))
        if src and (src.get("session") != c.latest or src.get("confirmes") is None and not pub):
            bad.append(("session or counts", f["cod_aff_form"], src))
        kinds[(serie, want[1] if want else "officiel")] += 1
        if serie == "bg" and want is None and rep.get(f["cod_aff_form"]):
            kinds["report but official (guard or < 20)"] += 1
    bad += hostile_reports(J)
    vacuous = c.real and not (kinds[("bg", "paire")] and kinds[("bg", "autres")] and kinds["report but official (guard or < 20)"])
    return not bad and not vacuous, f"readings {dict(kinds)}; problems {bad[:3]}"


def hostile_reports(J) -> list:
    """pair_rates on a tiny warehouse: a report not cross-checked, another session, a line under 20, a bac techno table and an
    unknown label are never read (the real warehouse may hold none of them today)."""
    import duckdb
    m = duckdb.connect()
    m.execute("CREATE SCHEMA core")
    m.execute("CREATE TABLE core.rapport (cod_aff_form VARCHAR, session INTEGER, recoupe BOOLEAN)")
    m.execute("""CREATE TABLE core.rapport_doublette (cod_aff_form VARCHAR, session INTEGER, bac VARCHAR, doublette_key VARCHAR,
        autres BOOLEAN, confirmes INTEGER, en_position INTEGER)""")
    m.executemany("INSERT INTO core.rapport VALUES (?, ?, ?)", [("1", 2025, True), ("2", 2025, False), ("3", 2024, True), ("4", 2025, True),
                                                                ("5", 2025, True), ("6", 2025, True)])
    k = "MATHS+SES"
    m.executemany("INSERT INTO core.rapport_doublette VALUES (?, ?, ?, ?, ?, ?, ?)", [
        ("1", 2025, "bg", k, False, 40, 10), ("2", 2025, "bg", k, False, 40, 30), ("3", 2024, "bg", k, False, 40, 30),
        ("4", 2025, "bg", k, False, 19, 5), ("4", 2025, "bg", None, True, 60, 30), ("5", 2025, "bt", k, False, 40, 30),
        ("6", 2025, "bg", None, False, 40, 30), ("6", 2025, "bg", None, True, 60, 30)])
    got = {cod: (x["taux"], x["source"], x["session"]) for cod, x in J.pair_rates(m, list("123456"), 2025, k).items()}
    return [] if got == {"1": (25.0, "paire", 2025)} else [("hostile reports", got)]


def une_of(serie: str, f: dict) -> bool:
    """Audit 8 sixth pass (owner's decision 2), re-derived from the row's trend: a bac techno / pro sécurité needs the previous
    campaign's route access >= 70 too."""
    if serie == "bg":          # audit 10, PR 5: the bac général rate the fiche published before, under 70 (re-derived by redteam_lecture LE1)
        return bool(f["lec"]["une"])
    tr = [t for t in (f.get("trend") or []) if t]
    if serie == "bg" or not tr:
        return serie != "bg"
    # the campaign its rate is read on (owner, 2026-12-22: the next campaign first), else the latest of the ministry
    last = (f.get("taux_zone_source") or {}).get("session") or max(t["session"] for t in tr)
    return not any(t["session"] == last - 1 and t.get("taux_acces_ens") is not None and t["taux_acces_ens"] >= 70 for t in tr)


@check("ZP2 the zone: classify_zone on taux_zone (the official rate would give another zone on a counted share)")
def zp2(c: Ctx):
    J = c.mod("journey")
    bad, changed, n = [], 0, 0
    from redteam_tenue import bas_de, muet_de
    bas, muet = bas_de(c.con), muet_de(c.con)
    for tk, dkey, serie, f in rows_of(c, J):
        if f["zone"] in ("non_ouvert", "indetermine"):
            continue
        L = f["lec"]
        rd = JR.zone_reading(serie, "ab", L["kt"], L["n"], [], 1.0, L["s"])
        want = JR.classify_zone(f["taux_zone"], rd["cdf_zone"], *rd["ci_zone"])
        # audit 8 seventh pass: a bac techno / pro sécurité read off the student's own series row is « incertaine »
        # owner, 2026-12-26: unless the fiche publishes 90 % or more for that route at this campaign and at the one before
        z = f.get("taux_zone_source") or {}
        deux = z.get("source") == "fiche" and z["taux"] >= 90 and c.con.execute("""SELECT count(*) FROM core.fiche_profil WHERE cod_aff_form = ?
            AND annee = ? AND bac = ? AND taux >= 90 AND candidats >= 20 AND concorde""", [f["cod_aff_form"], z["session"] - 1, serie]).fetchone()[0] == 1
        route = serie != "bg" and z.get("source") != "voie" and not deux
        # owner, 2026-12-24: nor a sécurité read on a rate under the « solide » level (80 %, redteam_solide80)
        if want["zone"] == "securite" and (une_of(serie, f) or route or f["taux_zone"] < 80 or bas(f, serie) or muet(f, serie)):     # owner, 28 December: nor in a group where under 70 in 100 held; 30 December: nor where it was never measured (80 to 90 %)
            want = {**want, "uncertain": True}
        off = JR.classify_zone(f["taux_acces_ens"], rd["cdf_zone"], *rd["ci_zone"])
        n += 1
        changed += off["zone"] != want["zone"]
        if (f["zone"], f["uncertain"]) != (want["zone"], want["uncertain"]):
            bad.append((tk, dkey, f["cod_aff_form"], f["zone"], want["zone"]))
    vacuous = c.real and changed == 0
    return not bad and not vacuous, f"{n} zones read, {changed} differ from the official rate's reading ({100 * changed / max(1, n):.1f} %); problems {bad[:3]}"


@check("ZP3 page twin: the page reads the zone on taux_zone for an average = the server's reading (zone, incertain, large)")
def zp3(c: Ctx):
    J = c.mod("journey")
    cur = c.con.cursor()
    cases, want = [], []
    for tk in SL.sample_types(c)[:2]:
        band_rows = {f["cod_aff_form"]: f for f in J.stage2(cur, "MATHS+SES", "b", tk, None, serie="bg")["formations"]}
        for g in (14.3, 15.6):
            for f in JR.stage2(cur, "MATHS+SES", "b", tk, None, serie="bg", moyenne=g)["formations"]:
                b = band_rows.get(f["cod_aff_form"])
                if b is None or not b.get("taux_zone_source"):
                    continue
                cases.append({"fn": "relire", "args": [b, "b", g]})
                want.append((f["zone"], f["uncertain"], f["large"]))
                cases.append({"fn": "relireVue", "args": [b, "b", g]})
                want.append((f["zone"], f["uncertain"], f["large"]))
    out = SL.node(c.js, cases)
    if out is None:
        return True, "skipped (node not installed)"
    bad = [(w, (o.get("zone"), o.get("uncertain"), o.get("large"))) for o, w in zip(out, want)
           if isinstance(o, dict) and (o.get("zone"), o.get("uncertain"), o.get("large")) != w]
    errs = [o for o in out if isinstance(o, dict) and "__error__" in o]
    vacuous = c.real and not cases
    return not bad and not errs and not vacuous, f"{len(cases)} page readings of pair-read rows; problems {bad[:3]} {errs[:1]}"


def pb_cases():
    """(target, candidate, expected why): the official rate says « +15 », the zone's rate does not, and the reverse."""
    t = {"zone": "cible", "uncertain": False, "taux_acces_ens": 40.0, "taux_zone": 60.0, "position": 0.5}
    c1 = {"zone": "cible", "uncertain": False, "taux_acces_ens": 70.0, "taux_zone": 62.0, "position": 0.6}   # official +30, zone +2
    c2 = {"zone": "cible", "uncertain": False, "taux_acces_ens": 45.0, "taux_zone": 80.0, "position": 0.6}   # official +5, zone +20
    c3 = {"zone": "cible", "uncertain": False, "taux_acces_ens": 70.0, "taux_zone": None, "position": 0.6}    # no pair rate: official
    # a tie up to floating-point noise (1 ulp: Python and the page's libm round the same share differently) is a tie
    tt = {**t, "position": 0.062423143136910615}
    c4 = {**c2, "position": 0.06242314313691061}
    c5 = {**c2, "position": 0.0624}                                                                          # really lower
    return [(t, c1, None), (t, c2, "acces"), ({**t, "taux_zone": None}, c3, "acces"), (tt, c4, "acces"), (tt, c5, None)]


@check("ZP4 Plan B: why_better / whyBetter compare the rate the zones are read on; a float-noise tie is a tie")
def zp4(c: Ctx):
    PB = c.mod("planb")
    bad = []
    for t, cand, w in pb_cases():
        # the server reads the position from the row's series reading (spos) or its share (cdf); the page view carries it as such
        got = PB.why_better({**t, "bounds": None, "cdf": t.get("position")}, {**cand, "bounds": None, "cdf": cand.get("position")})
        if got != w:
            bad.append(("python", cand, got, w))
    prog_cases = [{"fn": "whyBetter", "args": [t, cand]} for t, cand, _ in pb_cases()]
    import shutil
    import subprocess
    if shutil.which("node"):
        names = ("ZONE_RANK", "SAME_ZONE_ACCESS_GAIN", "isNum", "tauxZone", "whyBetter")
        prog = "\n".join(SL.top(c.js, n) for n in names) + """
const cs = JSON.parse(require('fs').readFileSync(0, 'utf8')); process.stdout.write(JSON.stringify(cs.map((x) => whyBetter(...x.args))));"""
        r = nodefile.run(["node", "-e", prog], input=json.dumps(prog_cases), capture_output=True, text=True, timeout=60)
        if r.returncode:
            return False, r.stderr[-300:]
        for got, (t, cand, w) in zip(json.loads(r.stdout), pb_cases()):
            if got != w:
                bad.append(("page", cand, got, w))
    return not bad, f"problems {bad}"


@check("ZP5 stability: pair-read zones measured with their own method (re-derived), served on such rows, never typed")
def zp5(c: Ctx):
    C = c.mod("calibration")
    from suptracker import calibration as CR
    data = c.memo("cal", lambda: CR.load(c.con.cursor()))
    got = C.pair_persistence(c.con.cursor(), data)
    rep = defaultdict(list)
    for cod, s, key, autres, conf, pos in c.con.execute("""SELECT d.cod_aff_form, d.session, d.doublette_key, d.autres, d.confirmes,
            d.en_position FROM core.rapport_doublette d, core.rapport r WHERE r.cod_aff_form = d.cod_aff_form AND r.session = d.session
            AND r.recoupe AND d.bac = 'bg'""").fetchall():
        rep[(cod, s)].append((key, bool(autres), conf, pos))
    ref, hit = Counter(), Counter()
    for t in (2024, 2025):
        for years in data.values():
            if t not in years or t - 1 not in years:
                continue
            r0, r1 = rep.get((years[t - 1]["cod"], t - 1)), rep.get((years[t]["cod"], t))
            if not r0 or not r1:
                continue
            hist = [s for s in sorted(years) if s < t]
            for key in sorted({k for k, a, _, _ in r0 + r1 if k and not a} | {"no pair at all"}):
                a, b = oracle_rate(r0, key), oracle_rate(r1, key)
                if a is None or b is None or a[1] != b[1]:       # SC-08: the same kind of line in both campaigns
                    continue
                for m in CR.MENTIONS:
                    z = SL._zone(years, hist, m, a[0])
                    if z is None or z[0] not in ("securite", "cible", "ambitieux", "hors_profil"):
                        continue
                    o = SL._zone(years, [t], m, b[0])
                    if o is None:
                        continue
                    prefix = a[1] + ":"
                    k = (prefix + "securite_large", False) if z[2] else (prefix + z[0], z[1])
                    ref[k] += 1
                    hit[k] += o[0] == z[0]
    want = {k: (n, hit[k] / n) for k, n in ref.items()}
    diff = [k for k in set(want) | set(got) if k not in got or k not in want or got[k][0] != want[k][0] or abs(got[k][1] - want[k][1]) > 1e-12]
    # served: named pairs and the residual bucket each read their own rows
    cur = c.con.cursor()
    served_bad, n_served = [], 0
    from redteam_tenue import bas_de, muet_de
    bas, muet = bas_de(c.con), muet_de(c.con)
    try:
        zp = {(z, u): r for z, u, n, r in cur.execute("SELECT zone, uncertain, n, rate FROM mart.zone_persistence").fetchall()}
        for tk in SL.sample_types(c)[:2]:
            res = JR.stage2(cur, "MATHS+SES", "b", tk, None, serie="bg")
            C.attach(cur, res, "b")
            for f in res["formations"]:
                r = f.get("repere")
                if r and f.get("taux_zone_source") and f["taux_zone_source"]["source"] in ("paire", "autres"):
                    n_served += 1
                    prefix = f["taux_zone_source"]["source"] + ":"
                    key = (prefix + "securite_large", False) if f.get("large") else (prefix + f["zone"], bool(f["uncertain"]))
                    # owner, 2026-12-24: a net sécurité under the « solide » level has no measured stability of its own
                    # (28 December: nor in a group where fewer than 70 comparable rates in 100 held; 30 December: nor where they were not measured)
                    sous = f["zone"] == "securite" and (f["taux_zone"] < 80 or bas(f, "bg") or muet(f, "bg")) and not f["hesite"]
                    if r["zone_confirmed"] != (None if sous else zp.get(key)):
                        served_bad.append((f["cod_aff_form"], key, r["zone_confirmed"], zp.get(key)))
    except Exception as e:  # noqa: BLE001
        served_bad.append(str(e)[:80])
    rebuilt = any(k[0].startswith("paire:") for k in zp) if c.real else True
    ok = not diff and bool(got) and not served_bad and rebuilt
    return ok, (f"pair rows {dict((k, v[0]) for k, v in sorted(got.items()))}; differ {diff[:3]}; served {n_served} rows, problems "
                f"{served_bad[:2]}; warehouse carries them {rebuilt}")


@check("ZP6 the guard: no « Autres » beside an unknown label, no line under 20 candidates, no impossible line (server, report card, page)")
def zp6(c: Ctx):
    J, RPm = c.mod("journey"), c.mod("rapports")
    cases = [  # rows, dkey, expected (rate, kind) or None
        ([("MATHS+SES", False, 100, 60), (None, True, 50, 10)], "MATHS+SES", (60.0, "paire")),
        ([("MATHS+PC", False, 100, 60), (None, True, 50, 10)], "MATHS+SES", (20.0, "autres")),
        ([(None, False, 40, 30), (None, True, 50, 10)], "ART+HLP", None),                     # an unknown label (arts): never « Autres »
        ([(None, False, 40, 30), ("MATHS+SES", False, 80, 40), (None, True, 50, 10)], "MATHS+SES", (50.0, "paire")),
        ([("MATHS+SES", False, 19, 10), (None, True, 50, 10)], "MATHS+SES", None),             # < 20: official
        ([("MATHS+PC", False, 100, 60), (None, True, 19, 10)], "MATHS+SES", None),
        ([("MATHS+SES", False, 30, 31), (None, True, 50, 10)], "MATHS+SES", None),             # impossible line
        ([], "MATHS+SES", None), ([("MATHS+SES", False, 30, 15)], None, None),
    ]
    bad = []
    for rows, dkey, want in cases:
        got = J.pick_pair(rows, dkey)
        g = (got["taux"], got["source"]) if got else None
        if g != want:
            bad.append(("pick_pair", rows, dkey, g, want))
    # the report card's pick (rapports.pick) and the page's twin: the same guard on the bucket
    def block(rows):
        return {"doublettes": {"bg": [{"key": k, "autres": a, "confirmes": cf, "en_position": p, "taux": 100.0 * p / cf} for k, a, cf, p in rows]}}
    guard = [(rows, dkey) for rows, dkey, _ in cases[:4]]
    for rows, dkey in guard:
        r = RPm.pick(block(rows), dkey)
        want = None if (not any(k == dkey and not a for k, a, *_ in rows) and any(k is None and not a for k, a, *_ in rows)) else "x"
        if (r is None) != (want is None):
            bad.append(("rapports.pick", rows, dkey, r))
    import shutil
    import subprocess
    if shutil.which("node"):
        prog = SL.top(c.js, "pickRapport") + """
const cs = JSON.parse(require('fs').readFileSync(0, 'utf8')); process.stdout.write(JSON.stringify(cs.map(([b, k]) => { const x = pickRapport(b, k); return x ? x.source : null; })));"""
        r = nodefile.run(["node", "-e", prog], input=json.dumps([[block(rows), dkey] for rows, dkey in guard]), capture_output=True, text=True, timeout=60)
        if r.returncode:
            return False, r.stderr[-300:]
        for got, (rows, dkey) in zip(json.loads(r.stdout), guard):
            py = RPm.pick(block(rows), dkey)
            if got != (py["source"] if py else None):
                bad.append(("pickRapport", rows, dkey, got))
    return not bad, f"{len(cases)} cases; problems {bad[:3]}"


SPOTS = (r"zoneBadgeOf\(f\)\}\$\{zoneAxisNote\(f\)\}",            # PR T4: the zone (and its small-cohort badge) through zoneBadgeOf
         r"zoneBadgeOf\(v\) \+ filetTag\(v, L\) : zoneBadge\(v\.zone, v\.uncertain, v\.large\)\}(?:\$\{v\.status === \"ok\" \? zoneWhyHtml\(v, prof\) : \"\"\})?\$\{v\.status === \"ok\" \? zoneAxisNote\(v, serie === \"bg\" \? v\.rapport : null, false, true\) : \"\"\}",
         r"zoneBadgeOf\(a\)\}\$\{zoneAxisNote\(a\)\}",       # audit 8: Plan B through zoneBadgeOf
         r"else if \(target && target\.taux_zone_source\) el\.querySelector\(\"\.sum-note\"\)\.textContent",
         # audit 3: « Compléter ma liste » and the search card (its zones answer carries what each zone was read on)
         r"zoneBadge\(f\.zone \|\| \"securite\", !!f\.uncertain, f\.large(, null, fiabiliteOf\(\{ \.\.\.f, zone: f\.zone \|\| \"securite\" \}\))?\)\}\$\{f\.hors_secteur && f\.plafond \? secteurBadge\(f\.plafond\) : \"\"\}\$\{zoneAxisNote\(f, null, true\)\}",
         )


@check("ZP7 page and plumbing: the note (escaped, served rate, session) at every zone spot, L'essentiel, legend, method, the chart on the zone's rate; views; docs; tests")
def zp7(c: Ctx):
    import shutil
    import subprocess
    bad = []
    if shutil.which("node"):
        names = ("esc", "fmt", "pct1", "isNum", "ZONE_RULES", "zonePublie", "ZONE_BAC_NOM", "zonePublieTxt", "ficheTxt", "avantTxt", "zoneOffNote", "zoneAxisNote", "ZONE_AXIS")
        prog = "\n".join(SL.top(c.js, n) for n in names) + """
process.stdout.write(JSON.stringify([zoneAxisNote({ taux_zone_source: { taux: 62.5, source: "paire", session: "<b>2025" } }),
  zoneAxisNote({ taux_zone_source: { taux: 40, source: "autres", session: 2025 } }), zoneAxisNote({}), zoneAxisNote(null), ZONE_AXIS,
  zoneAxisNote({ taux_zone_source: { taux: 68, source: "paire", session: "<b>2025", confirmes: 10, en_position: 7 } },
               { confirmes: 10, en_position: 7, session: "<b>2025" })]));"""
        r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
        if r.returncode:
            return False, r.stderr[-300:]
        pair, autres, none1, none2, axis, beside = json.loads(r.stdout)
        # audit 7 round 5: beside Mes vœux's « Vos deux spécialités » figure of the same report line, the note names it
        if "Vos deux spécialités" not in beside or "<b>" in beside or "&lt;b&gt;2025" not in beside:
            bad.append(f"note beside the pair figure {beside}")
        if "vos deux spécialités" not in pair or "62,5 %" not in pair or "<b>" in pair or "&lt;b&gt;2025" not in pair:
            bad.append(f"pair note {pair}")
        if "Autres paires de spécialités" not in autres or none1 or none2:
            bad.append("autres note, or a note without a source")
        if "20 candidats" not in axis or "taux d'accès officiel" not in axis:
            bad.append("legend sentence")
    missing = [p for p in SPOTS if not re.search(p, c.js)]
    if missing:
        bad.append(f"spots {missing}")
    # Codex (PR #87): the positioning chart places each point on the rate its zone is read on, else a point sits in the
    # shaded region of another zone; its axis says which rate it is
    sc = SL.top(c.js, "scatter")
    if ("const tx = tauxZone(f);" not in sc or "zoneShape(f.zone, x(tx)," not in sc or "x(f.taux_acces_ens)" in sc
            or "Taux d'accès de votre paire de spécialités, sinon du bac général, sinon officiel" not in sc):
        bad.append("the positioning chart does not place the points on the zone's rate")
    if "${esc(zoneAxis())}" not in SL.top(c.js, "zoneLegend"):
        bad.append("the legend does not say what the zone reads")
    api = apitext.API.read_text()
    if "Le taux lu est celui de vos deux spécialités" not in api:
        bad.append("method text")
    for mod, needle in (("planb", '"taux_zone", "taux_zone_source"'), ("voeux", '"taux_zone", "taux_zone_source"'), ("carte", '"taux_zone": f["taux_zone"]')):
        if needle not in c.src[mod]:
            bad.append(f"{mod} drops the rate")
    J = c.mod("journey")
    if "taux_zone" in J.STAGE2_DROPPED or "taux_zone_source" in J.STAGE2_DROPPED:
        bad.append("public_stage2 drops it")
    if "## The zone read on your pair of specialties" not in (ROOT / "README.md").read_text():
        bad.append("README")
    if "Zone read on the pair rate (owner, 2026-11-19)" not in memoire.texte():
        bad.append("CLAUDE.md")
    dur = json.loads((ROOT / "tests" / "durations.json").read_text())
    if "tests/test_zone_paire.py" not in dur or not (ROOT / "tests" / "test_zone_paire.py").exists():
        bad.append("tests")
    return not bad, f"problems {bad}"


MUTANTS = [
    ("journey", "the bucket beside an unknown label", "    elif any(not r[1] and r[0] is None for r in rows):\n        return None", "    elif False:\n        return None", "ZP1"),
    ("journey", "no minimum of candidates", "    if not conf or conf < PAIR_MIN_CONFIRMED or pos is None or pos > conf:", "    if not conf or pos is None or pos > conf:", "ZP1"),
    ("journey", "no « Autres » line", '        chosen = next((r for r in rows if r[1]), None)', '        chosen = None', "ZP1"),
    ("journey", "zone on the official rate", '               else classify_zone(x["taux_zone"], cdf_zone, lo_zone, hi_zone, own_spe)),',
     '               else classify_zone(x["taux_acces_ens"], cdf_zone, lo_zone, hi_zone, own_spe)),', "ZP2"),
    ("journey", "uncross-checked reports read", "d.bac = 'bg' {'AND r.recoupe' if recoupe else ''} AND", "d.bac = 'bg' AND", "ZP1"),
    ("journey", "rate not rounded at the source", '    return {"taux": round(100.0 * pos / conf, 6), "source": source,', '    return {"taux": 100.0 * pos / conf, "source": source,', "ZP1"),
    ("planb", "Plan B on the official rate", '    v = f.get("taux_zone")\n    return v if v is not None else f.get("taux_acces_ens")', '    return f.get("taux_acces_ens")', "ZP4"),
    ("calibration", "a pair named one year, in « Autres » the other", ' or p0["source"] != p1["source"]:', ":", "ZP5"),
    ("calibration", "« Autres » both years never measured", "if k and not a}), HORS_LISTE]:", "if k and not a})]:", "ZP5"),
    ("calibration", "pair stability on the official prefix", 'else "paire:" if src else ""', 'else ""', "ZP5"),
    ("calibration", "pair stability read on the official rate", '                    z = zone_of(years, hist, m, p0["taux"])', '                    z = zone_of(years, hist, m, years[t - 1]["taux"])', "ZP5"),
    ("rapports", "report card claims the bucket", '    if any(x["key"] is None and not x["autres"] for x in rows):\n        return None', '    if False:\n        return None', "ZP6"),
    ("js", "page twin on the official rate", "const tauxZone = (f) => (isNum(f.taux_zone) ? f.taux_zone : f.taux_acces_ens);", "const tauxZone = (f) => f.taux_acces_ens;", "ZP3"),
    ("js", "page Plan B on the official rate", "if (zc >= zt && tauxZone(c) >= (tauxZone(t) || 0) + SAME_ZONE_ACCESS_GAIN", "if (zc >= zt && c.taux_acces_ens >= (t.taux_acces_ens || 0) + SAME_ZONE_ACCESS_GAIN", "ZP4"),
    ("planb", "Plan B decided by float noise", "(_pos(c) or 0) >= (_pos(target) or 0) - POS_EPS:", "(_pos(c) or 0) >= (_pos(target) or 0):", "ZP4"),
    ("js", "page Plan B decided by float noise", "(c.position || 0) >= (t.position || 0) - POS_EPS) return", "(c.position || 0) >= (t.position || 0)) return", "ZP4"),
    ("js", "page claims the bucket", "  if (rows.some((x) => x.key == null && !x.autres)) return null;", "", "ZP6"),
    ("js", "note unescaped", "(rapport public ${esc(s.session)})", "(rapport public ${s.session})", "ZP7"),
    ("js", "note on a spot missing", "${zoneBadgeOf(f)}${zoneAxisNote(f)}", "${zoneBadgeOf(f)}", "ZP7"),
    ("js", "Compléter's note missing", 'secteurBadge(f.plafond) : ""}${zoneAxisNote(f, null, true)}', 'secteurBadge(f.plafond) : ""}', "ZP7"),
    ("js", "chart on the official rate", "const tx = tauxZone(f);", "const tx = f.taux_acces_ens;", "ZP7"),
    ("js", "legend silent", "<p class=\"small muted\">${esc(zoneAxis())}</p>", "", "ZP7"),
]


@check("ZP8 mutation test: every seeded bug is caught")
def zp8(c: Ctx):
    targets = {m[4] for m in MUTANTS}
    q = copy.copy(c)
    q.quick = True
    q._memo = {k: v for k, v in c._memo.items() if k in ("types", "cal", "reports")}
    base = [fn.check_name.split()[0] for fn in CHECKS if fn.check_name.split()[0] in targets and not fn(q)[0]]
    if base:
        return False, f"the unmutated code fails {base}: mutants not counted"
    caught, missed = 0, []
    for kind, name, old, new, target in MUTANTS:
        m = copy.copy(q)
        m._memo = dict(q._memo)
        src = c.js if kind == "js" else c.src[kind]
        if old not in src:
            missed.append(f"{name} (anchor gone)")
            continue
        if kind == "js":
            m.js = src.replace(old, new, 1)
        else:
            m.src = dict(c.src, **{kind: src.replace(old, new, 1)})
        fn = next(f for f in CHECKS if f.check_name.startswith(target + " "))
        try:
            ok = fn(m)[0]
        except Exception:  # noqa: BLE001  a crash is a catch
            ok = False
        caught += not ok
        if ok:
            missed.append(name)
    return not missed, f"{caught}/{len(MUTANTS)} caught; missed {missed}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(a.checks.split(",")) if a.checks else None)
    for r in res:
        print(f"{'PASS' if r['ok'] else 'FAIL'} {r['check']} ({r['s']} s)\n     {r['detail']}")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
