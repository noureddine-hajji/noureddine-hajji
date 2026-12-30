"""Red team of "Plan B": the same programme elsewhere, more accessible for the student's profile.

    python scripts/redteam_planb.py --db data/suptracker.duckdb [--real]
"""
from __future__ import annotations

import argparse
import os
import random
import re
import statistics
import sys
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import journey as J  # noqa: E402
from suptracker import planb as PB  # noqa: E402

PROFILES = [dict(serie="bg", dkey="MATHS+SES", mention="ab"), dict(serie="bg", dkey="MATHS+PC", mention="tb", academie="Lyon"),
            dict(serie="bt", mention="b"), dict(serie="bp", mention="sansmention")]
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def sample_targets(con, n=None, seed=3):
    """Mostly selective formations (where a plan B matters), plus some accessible ones."""
    n = n or int(os.environ.get("REDTEAM_PLANB_N", 40))
    rows = con.execute("""SELECT fy.cod_aff_form FROM core.formation_year fy JOIN core.taxonomy_link t USING (session, cod_aff_form)
        WHERE fy.session = (SELECT max(session) FROM core.formation_year) AND fy.taux_acces_ens IS NOT NULL
        ORDER BY fy.taux_acces_ens, fy.cod_aff_form""").fetchall()
    cods = [r[0] for r in rows]
    rng = random.Random(seed)
    low = cods[: max(1, len(cods) // 4)]
    return rng.sample(low, min(n * 3 // 4, len(low))) + rng.sample(cods, min(n // 4, len(cods)))


_RUNS: dict = {}


def runs(con):
    """Every (target, profile) Plan B, computed once and shared by the checks."""
    key = id(con)
    if key not in _RUNS:
        out = []
        for cod in sample_targets(con):
            for prof in PROFILES:
                for paid in (False, True):
                    t0 = time.perf_counter()
                    r = PB.plan_b(con, cod, include_paid=paid, **prof)
                    out.append((cod, prof, paid, r, 1000 * (time.perf_counter() - t0)))
        _RUNS[key] = out
    return _RUNS[key]


def related(con, cod):
    """audit 8 fourth pass (owner, F1): the target's filière and its related ones (voeux.related_filieres), read independently"""
    from suptracker import voeux as VX
    latest, fil = con.execute("""SELECT session, fil_lib_voe_acc FROM core.formation_year WHERE cod_aff_form = ?
        AND session = (SELECT max(session) FROM core.formation_year)""", [cod]).fetchone()
    return VX.related_filieres(con, latest, fil)


def stage_view(con, cod, prof):
    t = con.execute("""SELECT r.spe_type_key FROM core.taxonomy_link l JOIN core.taxonomy_rule r USING (rule_id)
        WHERE l.cod_aff_form = ? AND l.session = (SELECT max(session) FROM core.formation_year)""", [cod]).fetchone()
    rel = related(con, cod)
    # an untyped target is read in the untyped pool of its own AND its related filières (Codex, PR 232)
    tk0 = t[0] if t and t[0] else J.SANS_TYPE
    only0 = J.untyped_codes(con, sorted(rel)) if tk0 == J.SANS_TYPE else None
    res = J.stage2(con, prof.get("dkey"), prof["mention"], tk0, prof.get("academie"), serie=prof["serie"], only=only0)
    out = {f["cod_aff_form"]: f for f in res["formations"]}
    # each related filière is read in its own type (as plan_b does): a suggestion keeps the zone of ITS type
    # a related filière without a SIES type is read in the untyped pool, restricted to the related filières' codes (as plan_b)
    for tk in sorted({x or J.SANS_TYPE for tks in rel.values() for x in tks} - {tk0}, key=str):
        only = J.untyped_codes(con, sorted(rel)) if tk == J.SANS_TYPE else None
        for f in J.stage2(con, prof.get("dkey"), prof["mention"], tk, prof.get("academie"), serie=prof["serie"], only=only)["formations"]:
            out.setdefault(f["cod_aff_form"], f)
    return out


@check("B1 every suggestion is more accessible for the profile, re-derived independently from 'Mon parcours'")
def b1(con, real):
    # The active map may remove every near-miss in a sample. Exercise the exact boundary
    # independently of the available schools, both normally and under B17's rule mutations.
    target = dict(zone="ambitieux", taux_acces_ens=20, cdf=0.3, uncertain=False)
    for gain, expected in ((14, None), (15, "acces")):
        candidate = dict(target, taux_acces_ens=20 + gain)
        if PB.why_better(target, candidate) != expected:
            return False, f"same-zone access gain of {gain} points should yield {expected!r}"
    uncertain = dict(target, zone="cible", uncertain=True)
    if PB.why_better(target, uncertain) is not None:
        return False, "an uncertain zone improvement alone is not enough"
    rank = {"hors_profil": 0, "ambitieux": 1, "cible": 2, "securite": 3}
    bad, n = [], 0
    for cod, prof, paid, r, _ in runs(con):
        if not r["alternatives"]:
            continue
        v = stage_view(con, cod, prof)
        t = v[cod]
        tp = t["spos"]["cdf_used"] if t.get("spos") else t["cdf"]
        for a in r["alternatives"]:
            n += 1
            c = v[a["cod_aff_form"]]
            cp = c["spos"]["cdf_used"] if c.get("spos") else c["cdf"]
            zone_up = rank[c["zone"]] > rank[t["zone"]] and not c["uncertain"]
            # the rate the zones are read on (owner, 2026-11-19): the pair line of the formation's own report, else the official rate
            def tz(x):
                return x["taux_zone_source"]["taux"] if x.get("taux_zone_source") else x["taux_acces_ens"]
            access_up = rank[c["zone"]] >= rank[t["zone"]] and tz(c) >= tz(t) + 15 and cp >= tp
            if not (zone_up or access_up):
                bad.append((cod, a["cod_aff_form"], t["zone"], c["zone"]))
    return not bad, f"{len(bad)} not more accessible {bad[:2]}" if bad else f"{n} suggestions verified"


@check("B2 same programme: every suggestion has the target's detailed programme or a related one (voeux.related_filieres)")
def b2(con, real):
    bad = n = 0
    for cod, prof, paid, r, _ in runs(con):
        rel = set(related(con, cod)) if r["alternatives"] else set()
        for a in r["alternatives"]:
            n += 1
            f = con.execute("""SELECT fil_lib_voe_acc FROM core.formation_year WHERE cod_aff_form = ?
                               AND session = (SELECT max(session) FROM core.formation_year)""", [a["cod_aff_form"]]).fetchone()[0]
            bad += f not in rel or r["filiere"] not in rel
    return bad == 0, f"{bad}/{n} from another programme"


@check("B3 never a fragile, closed, tiny, absent-from-map or unreadable formation")
def b3(con, real):
    from suptracker import liste as LI
    absent = set(LI.absentes(con)["codes"])
    bad = []
    for cod, prof, paid, r, _ in runs(con):
        if not r["alternatives"]:
            continue
        v = stage_view(con, cod, prof)
        for a in r["alternatives"]:
            c = v[a["cod_aff_form"]]
            if (c["zone"] in ("non_ouvert", "indetermine") or c.get("rate_fragile") or c.get("small_cohort")
                    or c["taux_acces_ens"] is None or a["cod_aff_form"] in absent):
                bad.append(a["cod_aff_form"])
    return not bad, f"{len(bad)} unusable suggestions"


@check("B4 no paid private institution unless asked; asking adds exactly what was hidden, flagged")
def b4(con, real):
    by = {}
    for cod, prof, paid, r, _ in runs(con):
        by.setdefault((cod, tuple(sorted(prof.items()))), {})[paid] = r
    bad = []
    for k, d in by.items():
        free, withp = d[False], d[True]
        if any(a["paid"] for a in free["alternatives"]):
            bad.append((k, "paid in default"))
        if free.get("n_candidates") is not None and withp.get("n_candidates") is not None \
                and withp["n_candidates"] != free["n_candidates"] + free["hidden_paid"]:
            bad.append((k, "hidden count inexact"))
        if any(a["paid"] != (a["contrat_etab"] in PB.PAID_CONTRACTS) for a in withp["alternatives"]):
            bad.append((k, "paid flag wrong"))
    return not bad, f"{bad[:2]}" if bad else f"{len(by)} target × profile pairs"


@check("B5 never the target, never its concours pool, at most 2 per establishment")
def b5(con, real):
    bad = []
    for cod, prof, paid, r, _ in runs(con):
        cods = [a["cod_aff_form"] for a in r["alternatives"]]
        if cod in cods or len(set(cods)) != len(cods):
            bad.append((cod, "self or duplicate"))
        if r["alternatives"]:
            info = {x[0]: x[1:] for x in con.execute(f"""SELECT cod_aff_form, subwish_flag, lib_comp_voe_ins
                FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
                AND cod_aff_form IN ({",".join("?" * (len(cods) + 1))})""", [cod, *cods]).fetchall()}
            t = info.get(cod)
            if t and t[0] and any(info[c][0] and info[c][1] == t[1] for c in cods):
                bad.append((cod, "same concours pool"))
        per = {}
        for a in r["alternatives"]:
            per[(a["etablissement"], a["ville"])] = per.get((a["etablissement"], a["ville"]), 0) + 1
        if per and max(per.values()) > PB.MAX_PER_ETABLISSEMENT:
            bad.append((cod, "too many per establishment"))
    return not bad, f"{bad[:3]}" if bad else "ok"


@check("B6 order: nearest first (owner, 2026-12-18); deterministic")
def b6(con, real):
    bad = []
    for cod, prof, paid, r, _ in runs(con):
        al = r["alternatives"]
        acad = prof.get("academie")
        keys = [a["km"] if a["km"] is not None else 10 ** 9 for a in al]     # owner, 2026-12-18: distance first (was académie first)
        if keys != sorted(keys):
            bad.append(cod)
    cod, prof, paid, r, _ = runs(con)[0]
    again = PB.plan_b(con, cod, include_paid=paid, **prof)
    same = [a["cod_aff_form"] for a in again["alternatives"]] == [a["cod_aff_form"] for a in r["alternatives"]]
    return not bad and same, f"{len(bad)} badly ordered; deterministic: {same}"


@check("B7 a target that is already a safe choice gets no plan B, and the reason says so")
def b7(con, real):
    bad = [cod for cod, prof, paid, r, _ in runs(con) if r["target"] and r["target"]["zone"] == "securite"
           and not r["target"]["uncertain"] and (r["status"] != "deja_accessible" or r["alternatives"])]
    return not bad, f"{len(bad)} safe targets given a plan B"


@check("B8 API: closed lists, 404 on an unknown formation, 422 on a malformed code or missing specialties")
def b8(con, real):
    from fastapi.testclient import TestClient

    from suptracker import api
    path = con.execute("SELECT path FROM duckdb_databases() WHERE database_name = current_database()").fetchone()[0]
    cod = runs(con)[0][0]
    old = os.environ.get("SUPTRACKER_DB")
    os.environ["SUPTRACKER_DB"], os.environ["SUPTRACKER_ANALYTICS"] = str(path), "off"
    api._con.cache_clear()
    try:
        c = TestClient(api.app)
        codes = (c.get(f"/api/planb/{cod}", params={"serie": "bt", "mention": "ab"}).status_code,
                 c.get(f"/api/planb/{cod}", params={"serie": "bg", "mention": "ab", "spe1": "MATHS", "spe2": "SES"}).status_code,
                 c.get(f"/api/planb/{cod}", params={"serie": "bg", "mention": "ab"}).status_code,
                 c.get(f"/api/planb/{cod}", params={"serie": "stmg"}).status_code,
                 c.get(f"/api/planb/{cod}", params={"mention": "excellent", "serie": "bt"}).status_code,
                 c.get("/api/planb/999999999", params={"serie": "bt"}).status_code,
                 c.get("/api/planb/1%20OR%201=1", params={"serie": "bt"}).status_code)
    finally:
        os.environ.pop("SUPTRACKER_ANALYTICS", None)
        if old is None:
            os.environ.pop("SUPTRACKER_DB", None)
        else:
            os.environ["SUPTRACKER_DB"] = old
        api._con.cache_clear()
    return codes == (200, 200, 422, 422, 422, 404, 422), f"{codes}"


@check("B9 the UI makes no promise and escapes what it prints")
def b9(con, real):
    from suptracker.api import METHODOLOGY
    js = (ROOT / "suptracker" / "static" / "app.js").read_text()
    i = js.index("async function loadPlanB")
    block = js[i: js.index("function offerCard", i)]
    promise = re.findall(r"garanti|vous serez admis|sûr d'être|certain d'être", block, re.I)
    raw = [m for m in re.findall(r"\$\{(?!esc\(|fmt\(|pc1\(|ZONES\[|WHY\[|offerBadges\()[^${}`]*\ba\.(?:etablissement|ville|complement|filiere|academie|contrat_etab)\b[^${}`]*\}", block)]
    ok = not promise and not raw and "pas des chances d'admission" in block and "pas des chances" in METHODOLOGY["planb"]
    return ok, f"promises {promise}; unescaped {raw[:2]}"


@check("B10 libellés: an establishment whose name contains ' - ' is stripped from the complement")
def b10(con, real):
    from suptracker.search import clean_complement
    got = clean_complement({"lib_comp_voe_ins": "Université Lumière - Lyon 2 - Licence - Droit - Parcours X",
                            "g_ea_lib_vx": "Université Lumière - Lyon 2", "fili": "Licence", "fil_lib_voe_acc": "Droit",
                            "form_lib_voe_acc": "Licence - Droit-économie-gestion"})
    return got == "Parcours X", repr(got)


@check("B11 latency: a plan B answers fast enough for a page (p95 on the sample, warm)")
def b11(con, real):
    lat = sorted(x[4] for x in runs(con)[4:])
    p95 = lat[int(0.95 * len(lat)) - 1] if lat else 0
    return p95 < 800, f"p50 {statistics.median(lat):.0f} ms, p95 {p95:.0f} ms over {len(lat)} calls"


@check("B12 usefulness: selective targets (ambitieux / hors profil) usually get a plan B (report)")
def b12(con, real):
    hard = [r for _, _, paid, r, _ in runs(con) if not paid and r["target"] and r["target"]["zone"] in ("ambitieux", "hors_profil")]
    got = sum(1 for r in hard if r["alternatives"])
    share = 100 * got / len(hard) if hard else 100
    return (share >= 50 if real else True), f"{got}/{len(hard)} selective targets get at least one suggestion ({share:.0f} %)"


@check("B13 concours commun: a school of the target's pool is never an alternative, and plan_b applies the rule")
def b13(con, real):
    import inspect
    t = {"subwish_flag": True, "complement": "Concours Puissance Alpha"}
    cases = [({"subwish_flag": True, "complement": "Concours Puissance Alpha"}, True),
             ({"subwish_flag": True, "complement": "Concours Avenir"}, False),
             ({"subwish_flag": False, "complement": "Concours Puissance Alpha"}, False),
             ({"subwish_flag": True, "complement": None}, False)]
    wrong = [c for c, want in cases if PB.same_pool(t, c) != want]
    wrong += [None] if PB.same_pool({"subwish_flag": True, "complement": None}, {"subwish_flag": True, "complement": None}) else []
    src = inspect.getsource(PB.plan_b)
    applied = re.search(r"if same_pool\(target, c\):\s*\n\s*continue", src) is not None
    return not wrong and applied, f"wrong verdicts {wrong}; rule applied in plan_b: {applied}"


APP_JS = ROOT / "suptracker" / "static" / "app.js"


def _planb_block(js: str) -> str:
    i = js.index("async function loadPlanB")
    return js[i: js.index("function offerCard", i)]


def _parcours_block(js: str) -> str:
    i = js.index("async function viewParcours")
    return js[i: js.index("// ---- audience measurement", i)]


def ui_race(js: str) -> tuple[bool, str]:
    """A late answer (other formation, superseded toggle, closed row) never fills or rebinds a box."""
    block = _planb_block(js)
    # audit 8 eighth pass: Plan B asks through planbAsk (the answer asked early, kept for the click), which calls api()
    parts = re.split(r"await (?:api|planbAsk)\(", block, maxsplit=1)
    if len(parts) != 2:
        return False, "no awaited request in the Plan B block"
    before, after = parts
    stamped = re.search(r"box\.dataset\.req = req", before) is not None and "++planbSeq" in before
    guard = re.search(r"if \(!box\.isConnected \|\| box\.dataset\.req !== req\) return;", after) is not None
    scoped = 'box.querySelector("[data-pbpaid]")' in after and "getElementById(\"pbpaid\")" not in block
    return stamped and guard and scoped, f"request stamped before the call: {stamped}; guard after it: {guard}; toggle looked up inside the box: {scoped}"


def ui_parcours(js: str) -> tuple[bool, str]:
    """'Voir un plan B' in Mon parcours: only on ambitious rows, the page's own profile, escaped, under its row."""
    blk = _parcours_block(js)
    m = re.search(r"const PLANB_ZONES = \[([^\]]*)\]", js)
    zones = sorted(re.findall(r'"(\w+)"', m.group(1))) if m else None
    gated = re.search(r'\$\{PLANB_ZONES\.includes\(f\.zone\) \? `<button type="button" data-planb="\$\{esc\(f\.cod_aff_form\)\}"', blk) is not None
    profile = "profile: { ...p, serie }" in blk and "inline: true" in blk
    toggle = 'classList.contains("planb-row")' in blk and "open.remove()" in blk and 'setAttribute("aria-expanded"' in blk
    pin_esc = 'data-pbpin="${esc(a.cod_aff_form)}"' in _planb_block(js)
    ok = zones == ["ambitieux", "hors_profil"] and gated and profile and toggle and pin_esc
    return ok, (f"zones {zones}; button gated and escaped: {gated}; page profile (validated series) passed: {profile}; "
                f"opens and closes under its row: {toggle}; pin code escaped: {pin_esc}")


@check("B14 a late answer never fills or rebinds another formation's card (navigation race)")
def b14(con, real):
    return ui_race(APP_JS.read_text())


@check("B15 'Mon parcours': the button is only on ambitious rows, uses the page's profile and opens under its row")
def b15(con, real):
    return ui_parcours(APP_JS.read_text())


@check("B16 'Mon parcours' and Plan B agree: an ambitious row is never 'déjà accessible' and keeps its zone")
def b16(con, real):
    """The button promises a plan B for the row's formation: the Plan B it opens must read that
    formation with the same zone as the row (same profile, same engine), and must not answer
    that it is already a safe choice."""
    types = {}
    for cod in sample_targets(con, n=12, seed=11):
        t = con.execute("""SELECT r.spe_type_key FROM core.taxonomy_link l JOIN core.taxonomy_rule r USING (rule_id)
            WHERE l.cod_aff_form = ? AND l.session = (SELECT max(session) FROM core.formation_year)""", [cod]).fetchone()
        if t and t[0]:
            types[t[0]] = 1
    from suptracker import liste as LI
    a = LI.absentes(con)
    partis = set(a["codes"]) if a.get("retirees") else set()
    bad, n = [], 0
    for prof in PROFILES:
        for tkey in list(types)[:6]:
            rows = J.stage2(con, prof.get("dkey"), prof["mention"], tkey, prof.get("academie"), serie=prof["serie"])["formations"]
            amb = [f for f in rows if f["zone"] in ("ambitieux", "hors_profil") and f["cod_aff_form"] not in partis][:3]      # audit 11, PR 1: off the map = no zone there
            for f in amb:
                n += 1
                r = PB.plan_b(con, f["cod_aff_form"], **prof)
                tz = r["target"]["zone"] if r.get("target") else None
                if r["status"] == "deja_accessible" or (r["status"] != "non_disponible" and tz != f["zone"]):
                    bad.append((f["cod_aff_form"], f["zone"], r["status"], tz))
    return not bad, f"{len(bad)}/{n} disagree {bad[:3]}" if bad else f"{n} ambitious rows: same zone, never 'déjà accessible'"


# Seeded bugs: each must be caught by the check named next to it.
def untyped_reads(con, mod, limit=12):
    """The untyped targets whose related filières hold untyped codes of their own: every code of the untyped pool of the target's
    filière and its related ones must be offered to the untyped read (`only`), spied on J.stage2. Returns the misses."""
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    rows = con.execute("""SELECT fy.cod_aff_form, fy.fil_lib_voe_acc FROM core.formation_year fy
        LEFT JOIN core.taxonomy_link l USING (session, cod_aff_form) LEFT JOIN core.taxonomy_rule r USING (rule_id)
        WHERE fy.session = ? AND r.spe_type_key IS NULL ORDER BY 1""", [latest]).fetchall()
    cases = []
    for cod, fil in rows:
        rel = related(con, cod)
        want = set(J.untyped_codes(con, sorted(rel)))
        if want - set(J.untyped_codes(con, [fil])):
            cases.append((cod, want))
        if len(cases) >= limit:
            break
    real_stage2, misses = J.stage2, []
    for cod, want in cases:
        seen = set()
        def spy(con_, dkey, mention, tk, acad, **kw):
            if J.SANS_TYPE in (kw.get("types") or [tk]) and kw.get("only") is not None:
                seen.update(kw["only"])
            return real_stage2(con_, dkey, mention, tk, acad, **kw)
        J.stage2 = spy
        try:
            mod.plan_b(con, cod, serie="bg", dkey="MATHS|SES", mention="ab")
        except LookupError:
            pass
        finally:
            J.stage2 = real_stage2
        if want - seen:
            misses.append(f"{cod}: {len(want - seen)} related untyped codes never read")
    return cases, misses


@check("B18 an untyped target reads the untyped formations of its related filières too (Codex, PR 232)")
def b18(con, real):
    cases, misses = untyped_reads(con, PB)
    return not misses, f"{len(cases)} untyped targets with related untyped filières" + (f"; {misses[:3]}" if misses else "")


def _module(mod, reps=()):
    """A copy of a site module with seeded bugs (memory only)."""
    import types
    src = Path(mod.__file__).read_text()
    for a, b in reps:
        if src.count(a) != 1:
            raise LookupError(f"pattern gone: {a[:60]}")
        src = src.replace(a, b)
    out = types.ModuleType(mod.__name__ + "_copie")
    out.__package__, out.__file__ = "suptracker", mod.__file__
    exec(compile(src, mod.__file__, "exec"), out.__dict__)
    return out


def zero_reader(po):
    """The fiche's zero read on crafted rows: newest campaign, the student's bac, a published count, one candidate at least."""
    m = duckdb.connect()
    m.execute("CREATE SCHEMA core")
    m.execute("CREATE TABLE core.fiche_profil(cod_aff_form VARCHAR, annee INTEGER, bac VARCHAR, candidats INTEGER, propositions INTEGER)")
    m.executemany("INSERT INTO core.fiche_profil VALUES (?,?,?,?,?)", [
        ("zero", 2026, "bt", 150, 0), ("zero", 2026, "bg", 900, 400), ("petit", 2026, "bt", 3, 0), ("un", 2026, "bt", 80, 1),
        ("vide", 2026, "bt", 0, 0), ("muet", 2026, "bt", 60, None), ("avant", 2025, "bt", 90, 0), ("avant", 2026, "bt", 90, 12),
        ("ancien", 2025, "bt", 90, 0), ("horsliste", 2026, "bt", 90, 0)])
    ask = ["zero", "petit", "un", "vide", "muet", "avant", "ancien"]
    bad = [] if po.sans_proposition(m, ask, "bt") == {"zero", "petit"} else [("bt", sorted(po.sans_proposition(m, ask, "bt")))]
    bad += [("bg", 1)] if po.sans_proposition(m, ask, "bg") else []
    bad += [("no code, unknown bac", 1)] if po.sans_proposition(m, [], "bt") or po.sans_proposition(m, ask, "x' OR 1=1") else []
    bad += [("a warehouse without the fiches", 1)] if po.sans_proposition(duckdb.connect(), ask, "bt") else []
    return bad


# (bac, series, mention, target, the formation without a proposal that was offered to it before the rule)
ZERO_CASES = [("bt", "sti2d", "ab", "21523", "2037"), ("bp", None, "ab", "47244", "10456")]


def zero_runs(con, pb):
    """Real targets: no zero of the newest fiches among the suggestions, nor among the candidates the page reads by itself."""
    bad, seen = [], 0
    for serie, voie, mention, target, z in ZERO_CASES:
        zeros = {r[0] for r in con.execute("""SELECT f.cod_aff_form FROM core.fiche_profil f WHERE f.bac = ? AND f.candidats >= 1
            AND f.propositions = 0 AND NOT EXISTS (SELECT 1 FROM core.fiche_profil g WHERE g.annee > f.annee)""", [serie]).fetchall()}
        if z not in zeros:                           # the data moved: the case says nothing any more
            continue
        r = pb.plan_b(con, target, serie=serie, voie=voie, mention=mention)
        q = pb.plan_b(con, target, serie=serie, voie=voie, mention=mention, pool=True)
        seen += len(r["alternatives"]) + len(q["candidates"])
        bad += [(target, "suggested", a["cod_aff_form"]) for a in r["alternatives"] if a["cod_aff_form"] in zeros]
        bad += [(target, "sent to the page", a["cod_aff_form"]) for a in q["candidates"] if a["cod_aff_form"] in zeros]
        if not r["alternatives"]:
            bad.append((target, "nothing left"))
    return bad, seen


@check("B19 never a formation whose newest fiche says no proposal to the student's bac (owner, 2026-12-27)")
def b19(con, real):
    from suptracker import profil_officiel as PO
    bad = zero_reader(PO)
    seen = 0
    if real:
        b, seen = zero_runs(con, PB)
        bad += b + ([] if seen else ["no real case left: choose others"])
    else:                                            # the page's own reading and the server's selection both leave them out
        import inspect
        bad += [] if inspect.getsource(PB.plan_b).count("in sans_prop") == 2 else ["wiring"]
    po_mut = [("another campaign", "WHERE annee = (SELECT max(annee) FROM core.fiche_profil) AND bac = ? AND propositions = 0", "WHERE bac = ? AND propositions = 0"),
              ("one proposal taken for none", "AND propositions = 0 AND candidats > 0", "AND propositions <= 1 AND candidats > 0"),
              ("no candidate taken for a refusal", "AND propositions = 0 AND candidats > 0", "AND propositions = 0"),
              ("only over 20 candidates", "AND propositions = 0 AND candidats > 0", "AND propositions = 0 AND candidats >= 20"),
              ("every bac", "AND bac = ? AND propositions = 0", "AND ? IS NOT NULL AND propositions = 0")]
    pb_mut = [("the suggestions", "        if c[\"cod_aff_form\"] in sans_prop:\n            continue\n", ""),
              ("the page's candidates", ' or c["cod_aff_form"] in sans_prop', ""),
              ("always the bac général", "for f in rows], serie)", 'for f in rows], "bg")')]
    alive = [n for n, a, b in po_mut if not zero_reader(_module(PO, [(a, b)]))]
    alive += [n for n, a, b in pb_mut if not zero_runs(con, _module(PB, [(a, b)]))[0]] if real else []
    return not bad and not alive, f"problems {bad[:4]}; {seen} formations read; mutants alive {alive}"


# ---- a target without a zone: a plain sentence, never the zone's internal name
MOTS_INTERNES = ("indetermine", "non_ouvert", "non ouvert", "hors_profil", "hors_carte", "non_situe", "rate_fragile", "small_cohort", "securite")
_L = {"ferme": False, "rare": False, "fragile": False}
# (what the target is, the reason a reader must get): the same order as « Pourquoi cette zone ? » (closed, rare, few, no rate, no mention)
SANS_ZONE_CAS = [
    ({"serie": "bt", "zone": "non_ouvert", "lec": {**_L, "ferme": True, "fragile": True}, "taux_zone": 40.0}, "ferme"),
    ({"serie": "bg", "zone": "non_ouvert", "lec": {**_L, "ferme": True}, "taux_zone": 40.0}, "ferme_bg"),
    ({"serie": "bg", "zone": "indetermine", "lec": {**_L, "rare": True, "fragile": True}, "taux_zone": 40.0}, "rare"),
    ({"serie": "bp", "zone": "indetermine", "lec": {**_L, "fragile": True}, "taux_zone": 100.0}, "fragile"),
    ({"serie": "bg", "zone": "indetermine", "lec": _L, "taux_zone": None, "taux_acces_ens": None}, "taux"),
    ({"serie": "bg", "zone": "indetermine", "lec": _L, "taux_zone": None, "taux_acces_ens": 0.0}, "mentions"),
    ({"serie": "bt", "zone": "indetermine", "lec": _L, "taux_zone": 0.0}, "mentions")]


def sans_zone_ok(con, pb, js, real) -> tuple[bool, str]:
    """Every reason in plain words (30 at most, no internal word), the same on the server and on the page, chosen by what is missing;
    no code of a zone is ever printed as text."""
    import json
    import redteam_lecture as RL
    bad = []
    for k, t in pb.SANS_ZONE.items():
        low = f"Plan B indisponible : {t}.".lower()
        if any(m in low for m in MOTS_INTERNES) or "_" in low or len(low.split()) > 30:
            bad.append(("wording", k))
    if sorted(pb.SANS_ZONE) != sorted({w for _, w in SANS_ZONE_CAS}):
        bad.append(("reasons not covered", sorted(pb.SANS_ZONE)))
    bad += [("server", w) for t, w in SANS_ZONE_CAS if pb.sans_zone(t) != pb.SANS_ZONE[w]]
    n = 0
    for tz in (None, 14.0):                       # without, then with an average: the page's twin answers for both
        prof = {"serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab", "moyenne": tz}
        cases = [{"fn": "planBLocal", "args": [{"status": "pool", "target": {"hors_secteur": False, **t, "lec": {"s": [], "n": 0, "kt": 0, "kb": 0, **t["lec"]}},
                                                "candidates": [], "limit": 6}, prof, None]} for t, _ in SANS_ZONE_CAS]
        out = RL.run_node(js, json.loads(json.dumps(cases)))
        for got, (_, w) in zip(out or [], SANS_ZONE_CAS):
            n += 1
            if got.get("status") != "non_disponible" or got.get("reason") != pb.SANS_ZONE[w]:
                bad.append(("page", w, got.get("reason") or got.get("__error__", "")[:200]))
    seen = 0
    for cod, prof, paid, r, _ in runs(con):       # the answers of the sample; a mutant answers again, for the first of them
        if r["status"] == "non_disponible" and r["target"]:
            r = r if pb is PB else pb.plan_b(con, cod, include_paid=paid, **prof)
            seen += 1
            if r["reason"] not in pb.SANS_ZONE.values():
                bad.append((cod, r["reason"]))
            if pb is not PB:
                break
    if not seen:
        bad.append("no answer without a zone in the sample")
    if real:                                      # the page the bug was read on (bac pro, fewer than 20 candidates)
        r = pb.plan_b(con, "36211", serie="bp", mention="ab")
        if r["target"] and r["target"]["zone"] == "indetermine" and r["reason"] != pb.SANS_ZONE["fragile"]:
            bad.append(("36211", r["reason"]))
    # no zone code reaches a text: a zone is printed through ZONES[...] (its label), never `${x.zone}` nor its code with spaces
    if re.search(r"\.zone\.replace\(|>\s*\$\{(?:esc\()?(?!FI_HELP)\w+(?:\.\w+)*\.zone\)?\}", js) or re.search(r"\[.zone.\]\.replace\(", Path(pb.__file__).read_text()):
        bad.append(("a zone code printed as text",))
    return not bad, f"{len(pb.SANS_ZONE)} reasons, {n} page answers, {seen} answers of the sample" + (f"; {bad[:4]}" if bad else "")


@check("B20 no zone, no Plan B: a plain sentence for the student, never the zone's internal name")
def b20(con, real):
    js = APP_JS.read_text()
    ok, detail = sans_zone_ok(con, PB, js, real)
    py = [("internal word back on the server", '"reason": sans_zone(target)}', '"reason": f"({target[\'zone\'].replace(\'_\', \' \')})"}'),
          ("few candidates said before « rare »", '"rare" if lec["rare"] else "fragile" if lec["fragile"]', '"fragile" if lec["fragile"] else "rare" if lec["rare"]'),
          ("a rate of 0 read as unpublished", '"taux" if _tz(t) is None', '"taux" if not _tz(t)'),
          ("an internal word in a sentence", '"le taux d\'accès de cette formation n\'est pas publié"', '"zone indetermine"')]
    pg = [("internal word back on the page", "reason: pbSansZone(t) };", 'reason: `la formation visée ne peut pas être située (${t.zone.replace(/_/g, " ")})` };'),
          ("the page says another reason", "const pbSansZone = (t) => PB_SANS_ZONE[t.lec.ferme ? ", "const pbSansZone = (t) => PB_SANS_ZONE[false ? "),
          ("a sentence changed on the page only", '  fragile: "moins de 20 candidats de votre bac, c\'est', '  fragile: "moins de 10 candidats de votre bac, c\'est')]
    alive = [n for n, a, b in py if sans_zone_ok(con, _module(PB, [(a, b)]), js, real)[0]]
    for n, a, b in pg:
        if js.count(a) != 1:
            alive.append(f"{n} (pattern gone)")
        elif sans_zone_ok(con, PB, js.replace(a, b), real)[0]:
            alive.append(n)
    return ok and not alive, f"{detail}; {len(py) + len(pg)} seeded bugs, alive {alive}"


UI_MUTANTS = [
    ("drop the late-answer guard", "if (!box.isConnected || box.dataset.req !== req) return;", "", ui_race),
    ("stamp the box after the request", "  box.dataset.req = req;\n", "", ui_race),
    ("toggle looked up on the whole page", 'box.querySelector("[data-pbpaid]")', 'document.getElementById("pbpaid")', ui_race),
    ("button on every row", "${PLANB_ZONES.includes(f.zone) ? `<button", "${true ? `<button", ui_parcours),
    ("button also on safe rows", 'const PLANB_ZONES = ["ambitieux", "hors_profil"];', 'const PLANB_ZONES = ["ambitieux", "hors_profil", "securite"];', ui_parcours),
    ("unescaped code in the button", 'data-planb="${esc(f.cod_aff_form)}"', 'data-planb="${f.cod_aff_form}"', ui_parcours),
    ("stored profile instead of the page's", "profile: { ...p, serie }", "profile: store.get(\"profile\")", ui_parcours),
    ("unescaped code in the pin button", 'data-pbpin="${esc(a.cod_aff_form)}"', 'data-pbpin="${a.cod_aff_form}"', ui_parcours),
]


@check("B17 mutation test: every seeded UI bug and every seeded rule bug is caught")
def b17(con, real):
    js = APP_JS.read_text()
    missed = []
    for name, old, new, fn in UI_MUTANTS:
        if old not in js:
            missed.append(f"{name} (pattern gone)")
            continue
        if fn(js.replace(old, new, 1))[0]:
            missed.append(name)
    # rule mutants, on a small sample: B1 re-derives the rule independently and must notice
    saved = (PB.SAME_ZONE_ACCESS_GAIN, PB.why_better, os.environ.get("REDTEAM_PLANB_N"))
    orig = PB.why_better
    rule_mutants = [
        ("+15 points threshold dropped", dict(gain=-100.0)),
        ("uncertain zone accepted", dict(fn=lambda t, c: "zone" if PB.ZONE_RANK[c["zone"]] > PB.ZONE_RANK.get(t["zone"], 9) else orig(t, c))),
    ]
    try:
        os.environ["REDTEAM_PLANB_N"] = "8"
        for name, m in rule_mutants:
            _RUNS.clear()
            PB.SAME_ZONE_ACCESS_GAIN = m.get("gain", saved[0])
            PB.why_better = m.get("fn", orig)
            if b1(con, real)[0] and b3(con, real)[0]:
                missed.append(name)
            PB.SAME_ZONE_ACCESS_GAIN, PB.why_better = saved[0], orig
    finally:
        PB.SAME_ZONE_ACCESS_GAIN, PB.why_better = saved[0], orig
        _RUNS.clear()
        if saved[2] is None:
            os.environ.pop("REDTEAM_PLANB_N", None)
        else:
            os.environ["REDTEAM_PLANB_N"] = saved[2]
    # the Codex bug of PR 232, seeded in a copy of planb.py: the untyped read restricted to the target's own filière
    src = Path(PB.__file__).read_text()
    old = "VX.lues(con, sorted(rel), types, [cod]"
    if old not in src:
        missed.append("untyped read of the own filière only (pattern gone)")
    else:
        import types
        mod = types.ModuleType("suptracker.planb_mutant")
        mod.__package__ = "suptracker"
        mod.__file__ = PB.__file__
        exec(compile(src.replace(old, "VX.lues(con, [filiere], types, [cod]", 1), PB.__file__, "exec"), mod.__dict__)
        cases, misses = untyped_reads(con, mod)
        if cases and not misses:
            missed.append("untyped read of the own filière only")
    rule_mutants = rule_mutants + [("untyped read of the own filière only", {})]
    n = len(UI_MUTANTS) + len(rule_mutants)
    return not missed, f"{n - len(missed)}/{n} mutants caught" + (f"; missed {missed}" if missed else "")


def run(db: Path, real: bool = False) -> list[dict]:
    con = duckdb.connect(str(db), read_only=True)
    out = []
    for fn in CHECKS:
        try:
            ok, detail = fn(con, real)
        except Exception as exc:  # noqa: BLE001 - a crash is a failed check
            ok, detail = False, f"crash: {type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    _RUNS.clear()
    con.close()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.db, a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + f"{r['check']}\n       {r['detail']}")
    bad = [r for r in res if not r["ok"]]
    print(f"\n{len(res) - len(bad)}/{len(res)} checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
