#!/usr/bin/env python
"""Red team of the zone read on the profile's PUBLISHED rate (owner, 2026-12-12; step 3 of « le taux pour votre profil »).

Without a pair line of its own report, a formation's zone is read on the rate its Parcoursup fiche PUBLISHES for the student's
bac route (usable rows only), else on the route's total in its own cross-checked report (at least 20 confirmed candidates),
and only then on the official rate (bac général) or the estimated access of the route (bac techno / pro).

  ZF1 the rate: every stage-2 row's taux_zone and its source re-derived with this file's own SQL on the fiche rows, the
      reports and the ministry's counts (pair line first, fiche, report total, then the rate of before); unusable fiche rows
      (no rate, other candidates than the ministry's, fewer than 20, no proposal published) are never read.
  ZF2 the zone: each row's zone = the REAL classify_zone on that rate; fewer than 20 candidates of the route stay « indéterminé ».
  ZF3 page twin (Node): relire / relireVue read the same rate, so the page's zone for an average = the server's.
  ZF4 stability: a zone read on a published route rate has NO stability row (calibration.persistence_key), the served repère
      carries no confirmation rate, and the page says « non mesurée » instead.
  ZF5 one zone everywhere: the map's zones and Plan B's rate are the stage-2 rows'; views carry the source.
  ZF6 the page says what the zone was read on (escaped, the bac named, « stabilité non mesurée »), legend, « Pourquoi cette
      zone ? », L'essentiel; README, CLAUDE.md, test and durations.
  ZF7 mutation test.

    python scripts/redteam_zone_profil.py [--db data/suptracker.duckdb] [--real]
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
import nodefile  # noqa: E402
import redteam_securite_large as SL  # noqa: E402  (the module loader, the node harness and the oracle's journey)
import redteam_zone_paire as ZP  # noqa: E402  (the pair line's own oracle)

SL.MODS.update({"profil_officiel": "profil_officiel.py"})
JR = SL.JR
CHECKS = []
MIN = 20
CONCORDE = 0.05
BACS = ("bg", "bt", "bp")
DKEYS = ("MATHS+SES", "HGGSP+SES")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx(ZP.Ctx):
    def __init__(self, db: Path, real: bool = False):
        super().__init__(db, real)
        self.src["profil_officiel"] = (ROOT / "suptracker" / "profil_officiel.py").read_text()


def has(c: Ctx, table: str) -> bool:
    return bool(c.con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = ?",
                              [table]).fetchone()[0])


# ------------------------------------------------------------------------------------------------------------ oracle
def fiche_oracle(c: Ctx) -> tuple[dict, Counter]:
    """{(cod, bac): (rate, candidates)} of the fiche rows a zone may read, from the table and the ministry's counts, with this
    file's own rule; and the count of rows left out, by reason."""
    def build():
        out, left = {}, Counter()
        if not has(c, "fiche_profil"):
            return out, left
        for cod, bac, cand, taux, mini in c.con.execute("""SELECT cod_aff_form, bac, candidats, taux, ministere
                FROM core.fiche_profil WHERE annee = ?""", [c.latest]).fetchall():
            if taux is None:
                left["no rate printed"] += 1
            elif (cand or 0) < MIN:
                left["under 20 candidates"] += 1
            elif mini is None or abs(cand - mini) > CONCORDE * max(cand, mini):
                left["not the ministry's candidates"] += 1
            else:
                out[(cod, bac)] = (float(taux), cand)
        for bac in BACS:
            for (cod,) in c.con.execute(f"SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND prop_tot_{bac} = 0",
                                        [c.latest]).fetchall():
                if out.pop((cod, bac), None) is not None:
                    left["no proposal published"] += 1
        return out, left
    return c.memo("fiche_oracle", build)


def total_oracle(c: Ctx) -> dict:
    """{(cod, bac): (rate, confirmed)}: the route's total in the formation's own cross-checked report of the latest campaign,
    never a masked table, at least 20 confirmed candidates."""
    def build():
        if not (has(c, "rapport") and has(c, "rapport_doublette")):
            return {}
        masked = set()
        if has(c, "rapport_masque"):
            masked = set(c.con.execute("""SELECT m.cod_aff_form, m.bac FROM core.rapport_masque m, core.rapport r
                WHERE r.cod_aff_form = m.cod_aff_form AND r.session = m.session AND r.recoupe AND m.session = ?""", [c.latest]).fetchall())
        out = {}
        for cod, bac, conf, pos in c.con.execute("""SELECT d.cod_aff_form, d.bac, sum(coalesce(d.confirmes, 0)), sum(coalesce(d.en_position, 0))
                FROM core.rapport_doublette d, core.rapport r
                WHERE r.cod_aff_form = d.cod_aff_form AND r.session = d.session AND r.recoupe AND d.session = ?
                GROUP BY 1, 2""", [c.latest]).fetchall():
            if (cod, bac) not in masked and conf and conf >= MIN:
                out[(cod, bac)] = (round(100 * pos / conf, 1), conf)
        return out
    return c.memo("total_oracle", build)


def want_of(c: Ctx, f: dict, serie: str, dkey: str | None):
    """(rate, kind) the zone must be read on, or None for the rate of before (official, or the route's estimate)."""
    if serie == "bg":
        p = ZP.oracle_rate(ZP.reports(c).get(f["cod_aff_form"]), dkey)
        if p:
            return p
    fi = fiche_oracle(c)[0].get((f["cod_aff_form"], serie))
    if fi:
        return fi[0], "fiche"
    t = total_oracle(c).get((f["cod_aff_form"], serie))
    if t:
        return t[0], "rapport_bac"
    return None


def rows_of(c: Ctx, J) -> list[tuple]:
    out = []
    cur = c.con.cursor()
    tks = SL.sample_types(c)[: 2 if c.quick else 5]
    for tk in tks:
        for dkey in (DKEYS[:1] if c.quick else DKEYS):
            out += [(tk, dkey, "bg", f) for f in J.stage2(cur, dkey, "ab", tk, None, serie="bg")["formations"]]
        for serie in ("bt", "bp"):
            out += [(tk, None, serie, f) for f in J.stage2(cur, None, "ab", tk, None, serie=serie)["formations"]]
    return out


def publie(f: dict) -> bool:
    return bool(f.get("taux_zone_source")) and f["taux_zone_source"].get("source") in ("fiche", "rapport_bac")


# ------------------------------------------------------------------------------------------------------------ checks
@check("ZF1 the rate: taux_zone and its source = this file's own read (pair line, fiche, report total, then the rate of before)")
def zf1(c: Ctx):
    J = c.mod("journey")
    bad, kinds = [], Counter()
    for tk, dkey, serie, f in rows_of(c, J):
        nx = ZP.lu_suivant(c, f, serie, dkey)
        if nx is not None:                             # owner, 2026-12-22: the next campaign's figure first: this very one
            kinds[(serie, "campagne suivante")] += 1
            if not nx:
                bad.append((tk, dkey, serie, f["cod_aff_form"], f.get("taux_zone_source")))
            continue
        want = want_of(c, f, serie, dkey)
        src = f.get("taux_zone_source")
        if src and src["source"] == "tous":            # audit 11, PR 1: a sécurité of the older rate against the new all-candidates one
            kinds[(serie, "tous les candidats")] += 1
            if ZP.faux_tous(c, f, want[0] if want else f["taux_acces_ens"]):
                bad.append((tk, dkey, serie, f["cod_aff_form"], src, want))
            continue
        got = (src["taux"], src["source"]) if src else None
        if got != want or f.get("taux_zone") != (want[0] if want else f["taux_acces_ens"]):
            bad.append((tk, dkey, serie, f["cod_aff_form"], got, want, f.get("taux_zone"), f["taux_acces_ens"]))
        if src and src.get("session") != c.latest:
            bad.append(("session", f["cod_aff_form"], src))
        if src and src["source"] == "fiche" and src.get("candidats") != fiche_oracle(c)[0][(f["cod_aff_form"], serie)][1]:
            bad.append(("fiche candidates", f["cod_aff_form"], src))
        kinds[(serie, want[1] if want else "avant")] += 1
    # every formation of the campaign, straight from journey.profil_rates (the sample above may hold no report total under 20
    # candidates, no fiche with other candidates than the ministry's): the code under test reads the fiche module under test
    import suptracker
    real_po, pkg_po = sys.modules.get("suptracker.profil_officiel"), getattr(suptracker, "profil_officiel", None)
    po = c.mod("profil_officiel")
    sys.modules["suptracker.profil_officiel"], suptracker.profil_officiel = po, po
    try:
        cods = [x for (x,) in c.con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ?", [c.latest]).fetchall()]
        fo, to = fiche_oracle(c)[0], total_oracle(c)
        for bac in BACS:
            got_all = {k: (v["taux"], v["source"]) for k, v in J.profil_rates(c.con.cursor(), cods, c.latest, bac).items()}
            want_all = {}
            for cod in cods:
                if (cod, bac) in fo:
                    want_all[cod] = (fo[(cod, bac)][0], "fiche")
                elif (cod, bac) in to:
                    want_all[cod] = (to[(cod, bac)][0], "rapport_bac")
            if got_all != want_all:
                diff = [(k, got_all.get(k), want_all.get(k)) for k in sorted(set(got_all) | set(want_all)) if got_all.get(k) != want_all.get(k)]
                bad.append((f"whole campaign {bac}", len(diff), diff[:3]))
            kinds[("campaign", bac)] = len(got_all)
        # hostile report totals (the real reports mask every table under 20 candidates today): under 20, masked, an estimate
        import types as _t
        import duckdb
        from suptracker import config
        real_ca, pkg_ca = sys.modules.get("suptracker.carte"), getattr(suptracker, "carte", None)
        fake = _t.ModuleType("suptracker.carte")
        fake.bac_lines = lambda con: {
            "1": {"bacs": {"bt": {"taux": 50.0, "source": "rapport", "n": 19}}},
            "2": {"bacs": {"bt": {"taux": 40.0, "source": "rapport", "n": 20}}},
            "3": {"bacs": {"bt": {"taux": None, "source": "rapport", "masque": True}}},
            "4": {"bacs": {"bt": {"taux": 60.0, "source": "estimation", "n": 300}}},
            "5": {"bacs": {"bp": {"taux": 60.0, "source": "rapport", "n": 300}}}}
        sys.modules["suptracker.carte"], suptracker.carte = fake, fake
        try:
            m = duckdb.connect()
            m.execute("CREATE SCHEMA core")
            m.execute("CREATE TABLE core.formation_year (cod_aff_form VARCHAR, session INTEGER, prop_tot_bg INTEGER, prop_tot_bt INTEGER, prop_tot_bp INTEGER)")
            hostile = J.profil_rates(m, list("12345"), config.YEARS[-1], "bt")
            if {k: (v["taux"], v["source"], v.get("confirmes")) for k, v in hostile.items()} != {"2": (40.0, "rapport_bac", 20)}:
                bad.append(("hostile report totals", hostile))
            if J.profil_rates(m, list("12345"), config.YEARS[-1] - 1, "bt"):
                bad.append("a report total read for another campaign")
        finally:
            if real_ca is not None:
                sys.modules["suptracker.carte"] = real_ca
            else:
                sys.modules.pop("suptracker.carte", None)
            if pkg_ca is not None:
                suptracker.carte = pkg_ca
    finally:
        if real_po is not None:
            sys.modules["suptracker.profil_officiel"] = real_po
        else:
            sys.modules.pop("suptracker.profil_officiel", None)
        if pkg_po is not None:
            suptracker.profil_officiel = pkg_po
    left = fiche_oracle(c)[1]
    need = [("bg", "paire"), ("bg", "fiche"), ("bt", "fiche"), ("bp", "fiche"), ("bg", "avant"), ("bt", "avant")]
    # a quick sample (the mutants') may hold no formation left on the ministry's campaign for each source
    vacuous = c.real and not c.quick and (not all(kinds[k] for k in need) or not (kinds[("bt", "rapport_bac")] + kinds[("bp", "rapport_bac")])
                          or not all(left[k] for k in ("no rate printed", "under 20 candidates", "not the ministry's candidates")))
    return not bad and not vacuous, f"readings {dict(kinds)}; fiche rows never read {dict(left)}; problems {bad[:3]}"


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


@check("ZF2 the zone: classify_zone on that rate; fewer than 20 candidates of the route stay « indéterminé »")
def zf2(c: Ctx):
    J = c.mod("journey")
    bad, changed, n, fragile = [], Counter(), 0, 0
    for tk, dkey, serie, f in rows_of(c, J):
        if f["zone"] == "non_ouvert":
            continue
        if f.get("rate_fragile"):
            fragile += publie(f)
            if f["zone"] != "indetermine":
                bad.append(("fragile with a zone", f["cod_aff_form"], f["zone"]))
            continue
        if f["zone"] == "indetermine":
            continue
        L = f["lec"]
        rd = JR.zone_reading(serie, "ab", L["kt"], L["n"], [], 1.0, L["s"])
        want = JR.classify_zone(f["taux_zone"], rd["cdf_zone"], *rd["ci_zone"])
        # audit 8 seventh pass (owner, 2026-12-16): a bac techno / pro sécurité read on the whole route's rate, not the student's own
        # series / specialty row, is « incertaine » too
        # owner, 2026-12-26: unless the fiche publishes 90 % or more for that route at this campaign and at the one before
        z = f.get("taux_zone_source") or {}
        deux = z.get("source") == "fiche" and z["taux"] >= 90 and c.con.execute("""SELECT count(*) FROM core.fiche_profil WHERE cod_aff_form = ?
            AND annee = ? AND bac = ? AND taux >= 90 AND candidats >= 20 AND concorde""", [f["cod_aff_form"], z["session"] - 1, serie]).fetchone()[0] == 1
        route = serie != "bg" and z.get("source") != "voie" and not deux
        # owner, 2026-12-24: so is any sécurité read on a rate under the « solide » level (80 %, redteam_solide80)
        # owner, 2026-12-28: and one whose comparable rates held under 70 times in 100 (lec.bas, re-derived in redteam_tenue TN8)
        # owner, 2026-12-30: and one from 80 to 90 % whose comparable rates were never measured (lec.muet, TN10)
        if want["zone"] == "securite" and (une_of(serie, f) or route or f["lec"]["bas"] or f["lec"]["muet"] or f["taux_zone"] < 80):
            want = {**want, "uncertain": True}
        if (f["zone"], f["uncertain"]) != (want["zone"], want["uncertain"]):
            bad.append((tk, dkey, serie, f["cod_aff_form"], f["zone"], want["zone"]))
        if publie(f):
            n += 1
            changed[serie] += JR.classify_zone(f["taux_acces_ens"], rd["cdf_zone"], *rd["ci_zone"])["zone"] != want["zone"]
    vacuous = c.real and not all(changed[b] for b in BACS)
    return not bad and not vacuous, (f"{n} zones read on a published route rate, {dict(changed)} differ from the reading of before; "
                                     f"{fragile} fragile rows kept « indéterminé »; problems {bad[:3]}")


@check("ZF3 page twin: the page reads the zone on the same rate for an average = the server's reading (zone, incertain, large)")
def zf3(c: Ctx):
    J = c.mod("journey")
    cur = c.con.cursor()
    cases, want = [], []
    for tk in SL.sample_types(c)[:2]:
        for serie, dkey in (("bg", "MATHS+SES"), ("bt", None)):
            band_rows = {f["cod_aff_form"]: f for f in J.stage2(cur, dkey, "b", tk, None, serie=serie)["formations"]}
            for g in (14.3, 15.6):
                for f in JR.stage2(cur, dkey, "b", tk, None, serie=serie, moyenne=g)["formations"]:
                    b = band_rows.get(f["cod_aff_form"])
                    if b is None or not publie(b):
                        continue
                    for fn in ("relire", "relireVue"):
                        cases.append({"fn": fn, "args": [b, "b", g]})
                        want.append((f["zone"], f["uncertain"], f["large"]))
    out = SL.node(c.js, cases)
    if out is None:
        return True, "skipped (node not installed)"
    bad = [(w, (o.get("zone"), o.get("uncertain"), o.get("large"))) for o, w in zip(out, want)
           if isinstance(o, dict) and (o.get("zone"), o.get("uncertain"), o.get("large")) != w]
    errs = [o for o in out if isinstance(o, dict) and "__error__" in o]
    vacuous = c.real and not cases
    return not bad and not errs and not vacuous, f"{len(cases)} page readings of rows read on a published route rate; problems {bad[:3]} {errs[:1]}"


@check("ZF4 stability: no stability row for a zone read on a published route rate; the page says « non mesurée »")
def zf4(c: Ctx):
    J, K = c.mod("journey"), c.mod("calibration")
    bad = []
    for src in ("fiche", "rapport_bac"):
        k = K.persistence_key({"zone": "securite", "uncertain": False, "taux_zone_source": {"source": src}})
        kl = K.persistence_key({"zone": "securite", "uncertain": False, "large": True, "taux_zone_source": {"source": src}})
        if k != ("publie:securite", False) or kl != ("publie:securite_large", False):
            bad.append(("key", src, k, kl))
    if K.persistence_key({"zone": "cible", "uncertain": True, "taux_zone_source": {"source": "autres"}}) != ("autres:cible", True) \
            or K.persistence_key({"zone": "cible", "uncertain": False}) != ("cible", False):
        bad.append("the pair and official keys moved")
    stored = {z for (z,) in c.con.execute("SELECT DISTINCT zone FROM mart.zone_persistence").fetchall()}
    if any(z.startswith("publie:") for z in stored):
        bad.append("a stability row measured for a published route rate")
    seen = 0
    cur = c.con.cursor()
    for tk in SL.sample_types(c)[:2]:
        res = K.attach(cur, J.stage2(cur, "MATHS+SES", "ab", tk, None, serie="bg"), "ab")
        for f in res["formations"]:
            if publie(f) and f.get("repere"):
                seen += 1
                if f["repere"].get("zone_confirmed") is not None or f["repere"].get("zone_n") is not None:
                    bad.append(("a confirmation rate served", f["cod_aff_form"], f["repere"]))
    if shutil.which("node"):
        names = ("esc", "fmt", "isNum", "pct0", "zonePublie", "repereCell")
        rep = {"taux_lo": 40, "taux_hi": 60, "cdf_lo": 0.3, "cdf_hi": 0.5}
        prog = "\n".join(SL.top(c.js, n) for n in names) + f"""
process.stdout.write(JSON.stringify([
  repereCell({{ repere: {json.dumps({**rep, "zone_confirmed": None})}, taux_zone_source: {{ source: "fiche" }} }}, "bg"),
  repereCell({{ repere: {json.dumps({**rep, "zone_confirmed": None})}, taux_zone_source: {{ source: "rapport_bac" }} }}, "bt"),
  repereCell({{ repere: {json.dumps({**rep, "zone_confirmed": 0.8})}, taux_zone_source: {{ source: "paire" }} }}, "bg"),
  repereCell({{ repere: {json.dumps({**rep, "zone_confirmed": None})} }}, "bg")]));"""
        r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
        if r.returncode:
            return False, r.stderr[-300:]
        fiche, total, pair, none = json.loads(r.stdout)
        if "non mesurée" not in fiche or "non mesurée" not in total or "confirmée" in fiche + total:
            bad.append(f"page cell {fiche} | {total}")
        if "confirmée" not in pair or "non mesurée" in pair + none:
            bad.append("the pair or official cell says « non mesurée »")
    vacuous = c.real and not seen
    return not bad and not vacuous, f"{seen} served repères of zones read on a published route rate, none with a confirmation rate; problems {bad[:3]}"


@check("ZF5 one zone everywhere: the map's zones and lectures, Plan B's rate and the views read the stage-2 rows' rate")
def zf5(c: Ctx):
    J, CA, PB = c.mod("journey"), c.mod("carte"), c.mod("planb")
    bad, n = [], 0
    cur = c.con.cursor()
    import carte_ref
    partis = carte_ref.partis(cur)                         # owner, 2026-12-22: off the 2027 map, no zone in the lists
    for tk in SL.sample_types(c)[:2]:
        for serie, dkey in (("bg", "MATHS+SES"), ("bt", None)):
            rows = [f for f in J.stage2(cur, dkey, "ab", tk, None, serie=serie)["formations"] if publie(f)
                    and f["cod_aff_form"] not in partis][:40]
            if not rows:
                continue
            cods = [f["cod_aff_form"] for f in rows]
            z = CA.zones(cur, CA.TOUS, None, dkey, "ab", serie, None, lecture=True, codes=cods)
            for f in rows:
                n += 1
                lz = z["lectures"].get(f["cod_aff_form"])
                if z["zones"].get(f["cod_aff_form"]) != f["zone"] or not lz or lz["taux_zone"] != f["taux_zone"]:
                    bad.append(("map", serie, f["cod_aff_form"], z["zones"].get(f["cod_aff_form"]), f["zone"]))
                if PB._tz(f) != f["taux_zone"]:
                    bad.append(("plan b rate", f["cod_aff_form"]))
    for mod, needle in (("planb", '"taux_zone", "taux_zone_source"'), ("voeux", '"taux_zone", "taux_zone_source"'),
                        ("carte", '"taux_zone": f["taux_zone"]')):
        if needle not in c.src[mod]:
            bad.append(f"{mod} drops the rate or its source")
    vacuous = c.real and not n
    return not bad and not vacuous, f"{n} rows compared with the map and Plan B; problems {bad[:3]}"


def _sentences(t: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", t) if s.strip()]


@check("ZF6 the page says what the zone was read on (escaped, bac named, stability not measured); legend; docs; tests")
def zf6(c: Ctx):
    bad = []
    if shutil.which("node"):
        names = ("esc", "fmt", "pct1", "isNum", "ZONE_RULES", "zonePublie", "ZONE_BAC_NOM", "zonePublieTxt", "ficheTxt", "avantTxt", "zoneOffNote", "FIAB_ZONES", "presSeuil", "sautDe", "fiabiliteOf", "TENUE_FAM", "TENUE_TAUX", "tenueOf", "zoneStabTxt", "zoneAxisNote",
                 "ZONE_AXIS", "ZONE_AXIS_VOIE", "ZONE_TAUX")
        prog = "\n".join(SL.top(c.js, n) for n in names) + """
process.stdout.write(JSON.stringify([
  zoneAxisNote({ serie: "bg", zone: "securite", taux_acces_ens: 34, taux_zone_source: { taux: 72, source: "fiche", session: "<b>2025", candidats: 140 } }),
  zoneAxisNote({ serie: "bt", zone: "securite", taux_acces_ens: 34, taux_zone_source: { taux: 71, source: "fiche", session: 2025 } }),
  zoneAxisNote({ serie: "bp", zone: "cible", taux_zone_source: { taux: 41.7, source: "rapport_bac", session: 2025 } }),
  zoneAxisNote({ serie: "bg", taux_zone_source: { taux: 62.5, source: "paire", session: 2025 } }),
  zoneAxisNote({ serie: "bg", taux_zone_source: { taux: 72, source: "fiche", session: 2025 } }, null, true),
  ZONE_AXIS, ZONE_AXIS_VOIE, ZONE_TAUX.general, ZONE_TAUX.voie]));"""
        r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
        if r.returncode:
            return False, r.stderr[-300:]
        bg, bt, bp, pair, court, axis, axis_v, tx, tx_v = json.loads(r.stdout)
        if not ("fiche Parcoursup" in bg and "bac général" in bg and "72 %" in bg and "&lt;b&gt;2025" in bg and "<b>" not in bg
                and "stabilité non mesurée" in bg and "pas sur le taux d'accès officiel (34 %)" in bg):
            bad.append(f"bac général note {bg}")
        if not ("bacs technologiques" in bt and "71 %" in bt and "stabilité non mesurée" in bt) or "officiel" in bt:
            bad.append(f"bac techno note (its row carries the estimate, never named « officiel ») {bt}")
        if not ("bacs professionnels" in bp and "rapport public 2025" in bp and "41,7 %" in bp):
            bad.append(f"report total note {bp}")
        # « Compléter ma liste »: one short line (PC7's phone budget), the stability said in the card's folded rules
        if "fiche Parcoursup" not in court or "72 %" not in court or len(re.sub(r"<[^>]+>", "", court)) > 40:
            bad.append(f"short note {court}")
        if "Sa stabilité d'une année sur l'autre n'est mesurée que pour une sécurité solide, quand au moins 50 formations comparables le permettent." not in c.js[c.js.index('<details class="cp-regles">'):][:1700] \
                or "zoneAxisNote(f, null, true)" not in c.js:
            bad.append("« Compléter ma liste » does not say the stability is not measured")
        if "stabilité non mesurée" in pair or "fiche" in pair:
            bad.append("the pair note changed")
        for name, t, words in (("legend", axis, ("vos deux spécialités", "fiche Parcoursup", "taux d'accès officiel", "mesurée que pour une sécurité solide")),
                               ("legend techno / pro", axis_v, ("fiche Parcoursup", "rapport public", "estimation", "mesurée que pour une sécurité solide")),
                               ("zone help", tx, ("fiche Parcoursup",)), ("zone help techno / pro", tx_v, ("fiche Parcoursup", "estimation"))):
            if not all(w in t for w in words):
                bad.append(f"{name}: {t}")
            if any(len(s.split()) > 30 for s in _sentences(t)) or re.search(r"\b(tu|ton|ta|tes|toi)\b", t) or "doublette" in t:
                bad.append(f"{name}: a sentence over 30 words, a « tu » or « doublette »")
    spots = (r"zonePublie\(x\.src\) \? zonePublieTxt\(x\.src, x\.serie\)",
             r"zonePublie\(target\.taux_zone_source\)\) el\.querySelector\(\"\.sum-note\"\)\.textContent",
             r"Taux d'accès publié pour les \$\{SERIE_SHORT\[se\]\}, sinon estimé")
    missing = [p for p in spots if not re.search(p, c.js)]
    if missing:
        bad.append(f"spots {missing}")
    if "Les zones lues sur le taux pour votre profil" not in (ROOT / "README.md").read_text():
        bad.append("README")
    if "PR 3 (done, owner validated" not in memoire.texte():
        bad.append("CLAUDE.md")
    dur = json.loads((ROOT / "tests" / "durations.json").read_text())
    if "tests/test_zone_profil.py" not in dur or not (ROOT / "tests" / "test_zone_profil.py").exists():
        bad.append("tests")
    return not bad, f"problems {bad}"


MUTANTS = [
    ("journey", "published route rate never read", "pub = {**orates, **prates,",
     "pub = {**prates,", "ZF1"),
    ("journey", "published route rate before the pair line", "pub = {**orates, **prates,",
     "pub = {**prates, **orates,", "ZF1"),
    ("journey", "report total under 20 candidates", "                    and (b.get(\"n\") or 0) >= PAIR_MIN_CONFIRMED):", "                    ):", "ZF1"),
    ("journey", "masked report table read", 'if (b and b.get("source") == "rapport" and not b.get("masque") and b.get("taux") is not None',
     'if (b and b.get("source") in ("rapport", "estimation") and b.get("taux") is not None', "ZF1"),
    ("journey", "no report total", '            if (b and b.get("source") == "rapport"', '            if (False and b.get("source") == "rapport"', "ZF1"),
    ("journey", "fiche candidates dropped", '"candidats": f["candidats"], "session": session}', '"candidats": None, "session": session}', "ZF1"),
    ("journey", "another session's label", '"taux": float(f["taux"]), "candidats": f["candidats"], "session": session}',
     '"taux": float(f["taux"]), "candidats": f["candidats"], "session": session - 1}', "ZF1"),
    ("profil_officiel", "a fiche under 20 candidates read", "and (row.get(\"candidats\") or 0) >= MIN_CANDIDATS)", ")", "ZF1"),
    ("profil_officiel", "a fiche with other candidates read", 'row.get("taux") is not None and row.get("concorde") is True',
     'row.get("taux") is not None', "ZF1"),
    ("profil_officiel", "no proposal published, rate read", "for c, r in rows.items() if c not in zero}", "for c, r in rows.items()}", "ZF1"),
    ("journey", "zone on the rate of before", '               else classify_zone(x["taux_zone"], cdf_zone, lo_zone, hi_zone, own_spe)),',
     '               else classify_zone(x["taux_acces_ens"], cdf_zone, lo_zone, hi_zone, own_spe)),', "ZF2"),
    ("js", "page twin on the rate of before", "const tauxZone = (f) => (isNum(f.taux_zone) ? f.taux_zone : f.taux_acces_ens);",
     "const tauxZone = (f) => f.taux_acces_ens;", "ZF3"),
    ("calibration", "published route rate reads the pair's stability", 'p = "publie:" if src_kind in J.OFFICIEL_SOURCES else "autres:" if src_kind == "autres" else "paire:" if src else ""',
     'p = "paire:" if src else ""', "ZF4"),
    ("calibration", "published route rate reads the official stability", 'p = "publie:" if src_kind in J.OFFICIEL_SOURCES else "autres:" if src_kind == "autres" else "paire:" if src else ""',
     'p = "" if src_kind in J.OFFICIEL_SOURCES else "autres:" if src_kind == "autres" else "paire:" if src else ""', "ZF4"),
    ("js", "page silent on the stability", "`<div class=\"muted\">stabilité de la zone non mesurée (taux lu sur ${f.taux_zone_source.source === \"fiche\" ? \"la fiche\" : f.taux_zone_source.source === \"tous\" ? \"tous les candidats\" : \"le rapport public\"})</div>`", "''", "ZF4"),
    ("planb", "Plan B on the rate of before", '    v = f.get("taux_zone")\n    return v if v is not None else f.get("taux_acces_ens")',
     '    return f.get("taux_acces_ens")', "ZF5"),
    ("carte", "map lectures on the rate of before", '"taux_zone": f["taux_zone"], "lec": f["lec"]}', '"taux_zone": f["taux_acces_ens"], "lec": f["lec"]}', "ZF5"),
    ("js", "note not escaped", "publié sur la fiche Parcoursup ${esc(s.session)}`", "publié sur la fiche Parcoursup ${s.session}`", "ZF6"),
    ("js", "note silent on the stability", "${zoneOffNote(f)}${stab && ` · ${stab}`}</div>`", "${zoneOffNote(f)}</div>`", "ZF6"),
    ("js", "estimate named « officiel » for a bac techno", 'return f.serie !== "bt" && f.serie !== "bp" && f.zone === "securite"', 'return f.zone === "securite"', "ZF6"),
    ("js", "legend silent on the fiche", "Sinon, c'est le taux du bac général publié sur la fiche Parcoursup, puis le taux d'accès officiel. ",
     "Sinon, c'est le taux d'accès officiel. ", "ZF6"),
    ("js", "legend silent on the stability", "puis le taux d'accès officiel. Les chiffres les plus récents sont lus d'abord ; l'année est toujours écrite. Un ancien chiffre ne donne pas de vœu de sécurité quand le taux de tous les candidats est ensuite passé sous 70 %. La stabilité d'une zone lue sur la fiche n'est mesurée que pour une sécurité solide, quand au moins 50 formations comparables le permettent.",
     "puis le taux d'accès officiel.", "ZF6"),
    ("js", "Compléter silent on the stability", ". Sa stabilité d'une année sur l'autre n'est mesurée que pour une sécurité solide, quand au moins 50 formations comparables le permettent.</p></details>", ".</p></details>", "ZF6"),
    ("js", "Compléter's note over two phone lines", "if (zonePublie(s) && court) return", "if (false && court) return", "ZF6"),
]


@check("ZF7 mutation test: every seeded bug is caught")
def zf7(c: Ctx):
    targets = {m[4] for m in MUTANTS}
    q = copy.copy(c)
    q.quick = True
    q._memo = {k: v for k, v in c._memo.items() if k in ("types", "cal", "reports", "fiche_oracle", "total_oracle")}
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
