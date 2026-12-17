"""Red team of pre-registration v11 in shadow (`suptracker/robustesse_socle.py`): the socle and the coverage report.

  SK1 wiring: built after the v8 shadow block and before the staging tables leave the warehouse; read by the method page only.
  SK2 constants = the deposited text of pre-registration v11 (seed, pairs, thresholds, horizons, national check, schools' rule
      shared with version 4, the LIFT freshness) and its digest is published.
  SK3 E1 of a cell by an own oracle: t_sal x p / 100 + t_ns; the horizon first (30 even when only an older class has it), then
      the latest single class, a pooled class only without a single one; several rows of one class = none; « nd » = none; 6 never.
  SK4 licence: (s E1(L) + c mean E1(M)) / (s + c), the masters of the SAME university and discipline weighted by their leavers,
      « sans_master » and « sans_poursuivants » flags, the shortest horizon.
  SK5 BTS, BUT, schools: the lycée row first, several rows = none, 24 > 18 > 12; the BUT specialty only (the all-BUT row is a
      variant), « provisoire »; the school's type by the title's « Bac + N », two types = none.
  SK6 coverage re-derived: shares of the admits, CPGE out, the 60 % verdict both ways, horizons add up to the coverage, the
      linked-without-figure count, the all-BUT variant >= the coverage.
  SK7 national check re-derived: establishment rows only (never national or diploma rows), single class, 0.5 point both ways.
  SK8 crosswalks 2 and 3 by own loops: ROME shares normalised, professions weighted by salaried, π0 sums to 1, lost codes counted;
      every profession of the flows finds a family.
  SK9 schema, pairs, checks: one column more or less = no socle; the draw = an own numpy draw on the sorted codes; 190 passes, 189
      fails, a code outside the draw is refused, an incomplete file waits; own Wilson; the LIFT alert at nine months exactly.
  SK10 method page: sentences follow the stored figures (verdict, check, pairs), the gaps said, never a chance.
  SK11 real data: stored block of this version; coverage re-derived from the stored cells and the warehouse's admits; the national
      check re-derived from the raw rows by own SQL; π0 sums to 1; every frozen schema still read.
  SK12 mutation test: every seeded bug is caught.

Run: python scripts/redteam_socle.py [--real]
"""
from __future__ import annotations

import argparse
import hashlib
import html
import math
import re
import sys
import types
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

SRC = {"s": ROOT / "suptracker" / "robustesse_socle.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py"}
DOC = ROOT / "docs" / "robustesse" / "preenregistrement-v11.md"
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(path: Path, name: str, src: str):
    m = types.ModuleType(name)
    m.__file__, m.__package__ = str(path), "suptracker"
    sys.modules[name] = m
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, real: bool = False, src: dict | None = None):
        self.real = real
        self.src = {k: p.read_text() for k, p in SRC.items()}
        self.src.update(src or {})
        self.S = load(SRC["s"], "suptracker.robustesse_socle_rt", self.src["s"])
        self.MR = load(SRC["mr"], "suptracker.methode_robustesse_rt11", self.src["mr"])
        self.MR.R11 = self.S


def text(h: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


# ------------------------------------------------------------------------------------------------------------ crafted data
def row(pid="U1", t="Master LMD", dip="M1", promo="2021", disc="droit", uai="0750001A", lib="DROIT PRIVE", **h):
    """An InserSup row; h: {30: (t_sal, p, t_ns, n, c, nb_sal)} (None = « nd »)."""
    r = {"pid": pid, "uo_lib": f"Université {pid}", "type": t, "diplome": dip, "libelle": lib, "uai": uai, "discipline": disc,
         "promo": promo}
    for hh in (12, 18, 24, 30):
        v = h.get(f"h{hh}")
        ts, p, ns, n, c, ns_ = (v if v else (None,) * 6)
        r.update({f"tx_sal_{hh}": ts, f"tx_stable_{hh}": p, f"tx_ns_{hh}": ns, f"nb_sortants_{hh}": n,
                  f"nb_poursuivants_{hh}": c, f"nb_sal_{hh}": ns_})
    return r


def own_e1(r, h):
    v = [r.get(f"tx_sal_{h}"), r.get(f"tx_stable_{h}"), r.get(f"tx_ns_{h}")]
    return None if None in v else v[0] * v[1] / 100 + v[2]


def own_years(p):
    return [int(x) for x in re.findall(r"\d{4}", p)]


def own_cell(rows, hs=(30, 24, 18, 12)):
    for h in hs:
        ok = [r for r in rows if own_e1(r, h) is not None]
        if not ok:
            continue
        single = [r for r in ok if len(own_years(r["promo"])) == 1]
        cand = single if single else ok
        top = max(max(own_years(r["promo"])) for r in cand)
        last = [r for r in cand if max(own_years(r["promo"])) == top]
        if len(last) != 1 or len([r for r in rows if r["promo"] == last[0]["promo"]]) != 1:
            return "plusieurs"
        return (round(own_e1(last[0], h), 4), h, last[0]["promo"])
    return None


def lift_crafted():
    return {"rome_professions.csv": [{"rome": "A1", "pcs03": "111A", "part_salaries": "0.6"},
                                     {"rome": "A1", "pcs03": "222B", "part_salaries": "0.2"},
                                     {"rome": "B2", "pcs03": "222B", "part_salaries": "1"},
                                     {"rome": "C3", "pcs03": "333C", "part_salaries": "0"}],
            "professions.csv": [{"pcs": "111A", "pcs03": "111A", "fap": "A0Z40", "salaries": "100"},
                                {"pcs": "222B", "pcs03": "222B", "fap": "B1Z40", "salaries": "300"},
                                {"pcs": "222C", "pcs03": "222B", "fap": "C2Z10", "salaries": "100"},
                                {"pcs": "333C", "pcs03": "333C", "fap": "D3Z20", "salaries": "50"}],
            "fap.csv": [],
            "embauches_professions.csv": [{"pcs": "ensemble"}, {"pcs": "111A"}, {"pcs": "222C"}, {"pcs": "999Z"}]}


def schemas(S):
    return {"insersup": S.SCHEMA_INSERSUP, **S.SCHEMA_IJ, "lift": dict(S.SCHEMA_LIFT)}


def world(S):
    """A small coherent world: one licence, one BTS, one BUT, one school, one CPGE, one IFSI."""
    ins = [
        row("U1", "Licence générale", "all", "2021", None, lib="Toute licence générale", h30=(60, 80, 5, 100, 50, 60)),
        row("U1", "Master LMD", "M1", "2021", "droit", h30=(80, 90, 4, 40, 0, 32)),
        row("U1", "Master LMD", "M2", "2021", "droit", h18=(70, 60, 2, 10, 0, 7)),
        row("U1", "Master LMD", "M3", "2021", "sciences", h30=(10, 10, 0, 999, 0, 99)),
        row("U1", "Bachelor universitaire de technologie", "B1", "2024", "x", lib="GEA", h18=(50, 50, 0, 30, 0, 15)),
        row("U1", "Bachelor universitaire de technologie", "all", "2024", None, lib="Tout BUT", h18=(60, 50, 0, 300, 0, 180)),
        row("E1", "Diplôme d'ingénieurs", "all", "2022", None, lib="Tout diplôme d'ingénieur", h30=(90, 95, 1, 200, 10, 180)),
    ]
    forms = {"L1": {"fili": "Licence", "admis": 100, "titre": "Licence - Droit"},
             "T1": {"fili": "BTS", "admis": 30, "titre": "BTS - X"},
             "B1": {"fili": "BUT", "admis": 50, "titre": "BUT - GEA"},
             "B2": {"fili": "BUT", "admis": 20, "titre": "BUT - Autre"},
             "I1": {"fili": "Ecole d'Ingénieur", "admis": 40, "titre": "Formation d'ingénieur Bac + 5"},
             "P1": {"fili": "CPGE", "admis": 500, "titre": "CPGE MPSI"},
             "N1": {"fili": "IFSI", "admis": 60, "titre": "IFSI"}}
    return {"schemas": schemas(S), "ins": ins, "forms": forms, "campagne": 2025,
            "ij": {("lycee", "0330001A", "x"): [{"etab": "Lycée X", "taux_emploi_12": 70.0, "taux_emploi_18": None,
                                                 "taux_emploi_24": None}]},
            "links": {"bts": {"T1": [("lycee", "0330001A", "x"), ("apprentissage", "0330001A", "x")]},
                      "lic": {"L1": ("ETAB", "droit", "U1")}, "but": {"B1": ("ETAB", "gea", "U1"), "B2": ("ETAB", "autre", "U1")},
                      "ecole": {"I1": "E1"}},
            "spe": lambda s: (s or "").strip().lower(), "omega": {"L1": {"m1": 1.0, "m2": 3.0}, "T1": {"m3": 1.0}},
            "job_romes": {"m1": {"A1"}, "m2": {"A1", "B2"}, "m3": {"Z9"}}, "lift": lift_crafted(),
            "dates": {"insersup": "2026_S1", "inserjeunes": "cumul 2023-2024", "lift": "2026-11-24"}}


# -------------------------------------------------------------------------------------------------------------- checks
@check("SK1 wiring: built after the v8 shadow block, before the staging leaves; read by the method page only")
def sk1(c: Ctx):
    bad = []
    b = c.src["build"]
    i, j, k = b.find("robustesse_v8.build(con"), b.find("robustesse_socle.build(con"), b.find("staging.move(con")
    if min(i, j, k) < 0 or not i < j < k:
        bad.append("robustesse_socle.build is not between robustesse_v8.build and staging.move")
    if "{socle_html()}" not in c.src["mr"]:
        bad.append("the method page does not print the socle")
    for p in sorted((ROOT / "suptracker").rglob("*.py")):
        # robustesse_echelle.py (pre-registration v12) is the shadow ladder built on the socle's cells: shadow too, method page only
        # robustesse_v16.py (pre-registrations v16-v18) reads the socle's links in shadow too, method page only (redteam_v16 VK1)
        # robustesse_demande_offre.py (pre-registrations v28-v30) reads the socle's cells for the continuation share (v29 section 3),
        # in shadow too: a frozen file the method page prints, no route, no student page (redteam_demande_offre DO9)
        # observee.py (pre-registration v48, owner 2026-12-15) serves the « version observée » on the formation page: the ONE student-facing reader
        if p.name in ("robustesse_socle.py", "methode_robustesse.py", "build.py", "robustesse_echelle.py", "robustesse_echelle14.py",
                      "robustesse_t4.py", "robustesse_v16.py", "robustesse_demande_offre.py", "observee.py",
                      "robustesse_projection.py"):     # v51/v52: run by its own script, the build never imports it
            continue
        t = p.read_text()
        if "robustesse_socle" in t or "r11_socle" in t or "r11_detail" in t:
            bad.append(f"{p.name} reads the shadow block")
    for p in (ROOT / "suptracker" / "static").glob("*.js"):
        if re.search(r"r11_|robustesse_socle", p.read_text()):
            bad.append(f"{p.name} reads the shadow block")
    return not bad, "; ".join(bad) or "build -> method page only"


@check("SK2 constants = the deposited text of pre-registration v11; its digest is published")
def sk2(c: Ctx):
    S, doc = c.S, DOC.read_text()
    from suptracker import robustesse_emprunts as R4
    bad = []
    need = {
        "SEED": (S.SEED == 2027, "graine 2027"),
        "N_PAIRES": (S.N_PAIRES == 200, "200 formations couvertes"),
        "PAIRES_OK": (S.PAIRES_OK == 190, "au moins 190 « Oui » sur 200 (95 %)"),
        "SEUIL": (S.SEUIL_COUVERTURE == 0.60, "60 % des admis hors CPGE"),
        "NAT_TOL": (S.NAT_TOL == 0.5, "au plus 0,5 point"),
        "NAT": ((S.NAT_TYPE, S.NAT_PROMO, S.NAT_H) == ("Master LMD", "2021", 30),
                "taux d'emploi salarié en France à 30 mois du « Master LMD », promotion 2021"),
        "NAT_PROMOS": (S.NAT_PROMOS == ("2019", "2020", "2021", "2022", "2023"), "promotion simple de 2019 à 2023"),
        "H": (S.H_INSERSUP == (30, 24, 18, 12), "sinon le plus long de 24, 18 et 12 mois. Jamais 6 mois"),
        "H_BUT": (S.H_BUT == (18, 12), "à 18 mois sinon 12"),
        "H_IJ": (S.H_IJ == (24, 18, 12), "`taux_emploi_24_mois` s'il est publié, sinon 18 mois, sinon 12 mois"),
        "LIFT": (S.LIFT_FRAIS_MOIS == 9, "plus de neuf mois"),
        "CPGE": (S.HORS_PERIMETRE == ("CPGE",), "sauf les CPGE"),
    }
    for k, (ok, phrase) in need.items():
        if not ok:
            bad.append(f"{k} differs from v11")
        if phrase not in doc:
            bad.append(f"v11 does not say « {phrase} »")
    if S.ECOLE_TYPES != R4.ECOLE_TYPES:
        bad.append("the schools' rule differs from version 4's")
    if len(S.SCHEMA_INSERSUP_V11) != 101 or "les 101 colonnes" not in doc:
        bad.append(f"v11's InserSup schema has {len(S.SCHEMA_INSERSUP_V11)} columns")
    # v57 (owner, 2026-12-17): the republished file's 139 columns, frozen by the digest the version prints
    v57 = (ROOT / "docs" / "robustesse" / "preenregistrement-v57.md").read_text(encoding="utf-8")
    dig = hashlib.sha256("\n".join(S.SCHEMA_INSERSUP).encode()).hexdigest()
    if len(S.SCHEMA_INSERSUP) != 139 or "139 colonnes" not in v57 or dig not in v57:
        bad.append(f"v57's InserSup schema: {len(S.SCHEMA_INSERSUP)} columns, digest {dig[:12]} not the version's")
    if set(S.SCHEMA_INSERSUP_V11) - set(S.SCHEMA_INSERSUP) != {"id"}:
        bad.append("v57 drops a column other than id")
    if [len(S.SCHEMA_IJ[k]) for k in ("inserjeunes_lycee", "inserjeunes_cfa")] != [17, 18]:
        bad.append("InserJeunes schemas")
    row_ = [r for r in c.MR.PREENREGISTREMENT if r[2].endswith("preenregistrement-v11.md")]
    if not row_ or row_[0][3] != hashlib.sha256(DOC.read_bytes()).hexdigest():
        bad.append("v11's digest is not the published one")
    return not bad, "; ".join(bad[:4]) or "every constant as frozen"


@check("SK3 E1 of a cell: formula, horizon first, single class first, several rows none, « nd » none, 6 never")
def sk3(c: Ctx):
    S = c.S
    bad = []
    cases = {
        "formula": [row(h30=(80, 50, 3, 100, 0, 80))],
        "30 from an older class": [row(promo="2020", h30=(70, 60, 1, 50, 0, 35)), row(promo="2023", h18=(90, 90, 0, 50, 0, 45))],
        "latest single": [row(promo="2020", h30=(70, 60, 1, 50, 0, 35)), row(promo="2022", h30=(75, 60, 2, 50, 0, 37))],
        "single before pooled": [row(promo="2022&2023", h30=(10, 10, 0, 30, 0, 3)), row(promo="2021", h30=(70, 60, 1, 50, 0, 35))],
        "pooled alone": [row(promo="2022&2023", h30=(55, 40, 0, 30, 0, 16))],
        "several rows": [row(promo="2022", uai="A", h30=(70, 60, 1, 50, 0, 35)), row(promo="2022", uai="B", h30=(75, 60, 2, 50, 0, 37))],
        "several rows, one masked": [row(promo="2022", uai="A", h30=(70, 60, 1, 50, 0, 35)),
                                     row(promo="2022", uai="B", h30=(75, None, 2, 50, 0, 37))],
        "nd": [row(h30=(80, None, 3, 100, 0, 80))],
        "12 only": [row(h12=(40, 30, 1, 20, 0, 8))],
        "6 never": [row()],
    }
    for name, rows in cases.items():
        got = S.cell_e1(rows)
        want = own_cell(rows)
        if want == "plusieurs":
            if not got or got.get("raison") != "plusieurs_lignes":
                bad.append(f"{name}: {got}")
        elif want is None:
            if got is not None:
                bad.append(f"{name}: {got}")
        elif not got or "raison" in got or (got["e1"], got["h"], got["promo"]) != want:
            bad.append(f"{name}: {got} vs {want}")
    g = S.cell_e1(cases["pooled alone"])
    if not g or not g.get("cumul"):
        bad.append("a pooled class is not flagged")
    g = S.cell_e1(cases["12 only"])
    if not g or not g.get("court"):
        bad.append("a short horizon is not flagged")
    if abs((S.cell_e1(cases["formula"]) or {}).get("e1", 0) - (80 * 50 / 100 + 3)) > 1e-9:
        bad.append("formula")
    return not bad, "; ".join(bad[:4]) or f"{len(cases)} cases as the oracle"


@check("SK4 licence: leavers + continuers mix, same university and discipline, masters by leavers, flags")
def sk4(c: Ctx):
    S = c.S
    bad = []
    w = world(S)
    res, det = S.compute(w, date(2026, 12, 10))
    L = det["cellules"]["L1"]
    eL = 60 * 80 / 100 + 5
    em = ((80 * 90 / 100 + 4) * 40 + (70 * 60 / 100 + 2) * 10) / 50          # M1 and M2 (droit), never M3 (sciences)
    want = round((100 * eL + 50 * em) / 150, 4)
    if L.get("e1") != want:
        bad.append(f"licence E1 {L.get('e1')} vs {want}")
    if L.get("h") != 18 or not L.get("horizons_meles") or L.get("n_masters") != 2 or L.get("h_masters") != 18 or L.get("h_licence") != 30:
        bad.append(f"horizon / masters: {L.get('h')} {L.get('horizons_meles')} {L.get('n_masters')}")
    w2 = world(S)
    w2["ins"] = [r for r in w2["ins"] if r["type"] != "Master LMD"]
    L2 = S.compute(w2, date(2026, 12, 10))[1]["cellules"]["L1"]
    if L2.get("e1") != round(eL, 4) or L2.get("drapeau") != "sans_master":
        bad.append(f"sans_master: {L2}")
    w3 = world(S)
    w3["ins"][0]["nb_poursuivants_30"] = None
    L3 = S.compute(w3, date(2026, 12, 10))[1]["cellules"]["L1"]
    if L3.get("e1") != round(eL, 4) or L3.get("drapeau") != "sans_poursuivants":
        bad.append(f"sans_poursuivants: {L3}")
    w4 = world(S)
    w4["links"]["lic"]["L1"] = ("ETAB", "droit", "U9")
    if S.compute(w4, date(2026, 12, 10))[1]["cellules"]["L1"].get("e1") is not None:
        bad.append("another university's licence row read")
    return not bad, "; ".join(bad[:4]) or "licence mix as the oracle"


@check("SK5 BTS, BUT, schools: lycée first, several rows none, 24 > 18 > 12; BUT specialty only; school type by « Bac + N »")
def sk5(c: Ctx):
    S = c.S
    bad = []
    d = S.compute(world(S), date(2026, 12, 10))[1]["cellules"]
    t = d["T1"]
    if t.get("e1") != 70.0 or t.get("h") != 12 or (t.get("ligne") or {}).get("source") != "lycee":
        bad.append(f"BTS {t}")
    w = world(S)
    w["ij"][("lycee", "0330001A", "x")][0]["taux_emploi_18"] = 72.0
    if S.compute(w, date(2026, 12, 10))[1]["cellules"]["T1"].get("e1") != 72.0:
        bad.append("18 months not before 12")
    w["ij"][("lycee", "0330001A", "x")].append({"etab": "bis", "taux_emploi_12": 60.0, "taux_emploi_18": None, "taux_emploi_24": None})
    if S.compute(w, date(2026, 12, 10))[1]["cellules"]["T1"].get("e1") is not None:
        bad.append("one of several InserJeunes rows read")
    w = world(S)
    w["links"]["bts"]["T1"] = [("apprentissage", "0330001A", "x")]
    w["ij"][("apprentissage", "0330001A", "x")] = [{"etab": "CFA", "taux_emploi_12": 55.0, "taux_emploi_18": None, "taux_emploi_24": None}]
    if S.compute(w, date(2026, 12, 10))[1]["cellules"]["T1"].get("e1") != 55.0:
        bad.append("apprenticeship row not read when no lycée row")
    b1, b2 = d["B1"], d["B2"]
    if b1.get("e1") != round(50 * 50 / 100, 4) or not b1.get("provisoire") or b1.get("h") != 18:
        bad.append(f"BUT specialty {b1}")
    if b2.get("e1") is not None or b2.get("variante_tous_but") != round(60 * 50 / 100, 4):
        bad.append(f"BUT without its specialty: {b2}")
    i1 = d["I1"]
    if i1.get("e1") != round(90 * 95 / 100 + 1, 4):
        bad.append(f"school {i1}")
    w = world(S)
    w["forms"]["I1"]["titre"] = "Formation d'ingénieur Bac + 3"
    w["ins"].append(row("E1", "Diplôme visé niveau bac + 3", "all", "2022", None, h30=(50, 50, 0, 20, 0, 10)))
    w["ins"].append(row("E1", "Diplôme visé niveau bac + 3 ou bac + 4 grade licence", "all", "2022", None, h30=(50, 50, 0, 20, 0, 10)))
    x = S.compute(w, date(2026, 12, 10))[1]["cellules"]["I1"]
    if x.get("e1") is not None or x.get("raison") != "plusieurs_types":
        bad.append(f"two school types: {x}")
    if d["N1"].get("lien") or d["N1"].get("e1") is not None:
        bad.append("an IFSI got a cell")
    return not bad, "; ".join(bad[:4]) or "BTS, BUT, schools as frozen"


@check("SK6 coverage: shares of admits, CPGE out, the 60 % verdict both ways, horizons add up, variant")
def sk6(c: Ctx):
    S = c.S
    bad = []
    res, det = S.compute(world(S), date(2026, 12, 10))
    cv = res["couverture"]
    forms = world(S)["forms"]
    tot = sum(f["admis"] for f in forms.values() if f["fili"] != "CPGE")
    cov = sum(forms[k]["admis"] for k, v in det["cellules"].items() if v.get("e1") is not None and forms[k]["fili"] != "CPGE")
    if cv["admis"] != tot or cv["admis_couverts"] != cov or cv["couverture"] != round(cov / tot, 4):
        bad.append(f"coverage {cv['couverture']} vs {cov}/{tot}")
    if cv["edition_possible"] != (cov / tot >= 0.60):
        bad.append("verdict")
    if abs(sum(cv["par_horizon"].values()) - cv["couverture"]) > 2e-4:
        bad.append("horizons do not add up")
    if cv["variante_tous_but"] < cv["couverture"] or cv["variante_tous_but"] != round((cov + 20) / tot, 4):
        bad.append(f"variant {cv['variante_tous_but']}")
    f2 = {"A": {"fili": "BTS", "admis": 60}, "B": {"fili": "BTS", "admis": 40}}
    for cells, want in (({"A": {"e1": 1, "h": 12, "lien": True}}, True), ({"B": {"e1": 1, "h": 12, "lien": True}}, False)):
        if S.coverage(f2, cells)["edition_possible"] is not want:
            bad.append(f"60 % verdict wrong for {list(cells)}")
    lw = S.coverage(f2, {"A": {"lien": True, "raison": "masque"}})["lies_sans_chiffre"]
    if lw != {"formations": 1, "admis": 60}:
        bad.append(f"linked without figure {lw}")
    return not bad, "; ".join(bad[:4]) or f"coverage {cv['couverture']}"


@check("SK7 national check: establishment rows only, single class, 0.5 point both ways")
def sk7(c: Ctx):
    S = c.S
    bad = []
    ins = [row("all", "Master LMD", "all", "2021", None, h30=(70.0, 1, 0, 1000, 0, 700)),
           row("U1", "Master LMD", "all", "2021", None, h30=(1, 1, 0, 100, 0, 72)),
           row("U2", "Master LMD", "all", "2021", None, h30=(1, 1, 0, 100, 0, 68)),
           row("U3", "Master LMD", "all", "2021", None, h30=(1, 1, 0, None, 0, 50)),            # count masked: out
           row("U4", "Master LMD", "M7", "2021", "x", h30=(1, 1, 0, 100, 0, 1)),                 # a diploma row: out
           row("U5", "Master LMD", "all", "2020&2021", None, h30=(1, 1, 0, 100, 0, 1)),         # pooled: out
           row("all", "Master LMD", "M7", "2021", "x", h30=(1, 1, 0, 9000, 0, 1))]              # a national diploma row: out
    n = S.national_check(ins)
    if not n or n["recalcule"] != 70.0 or n["lignes"] != 2 or not n["ok"]:
        bad.append(f"recompute {n}")
    ins[0]["tx_sal_30"] = 70.6
    if S.national_check(ins)["ok"]:
        bad.append("0.6 point accepted")
    ins[0]["tx_sal_30"] = 70.5
    if not S.national_check(ins)["ok"]:
        bad.append("0.5 point refused")
    return not bad, "; ".join(bad) or "own recomputation"


@check("SK8 crosswalks 2 and 3: own loops, shares normalised, π0 sums to 1, lost codes counted, professions found")
def sk8(c: Ctx):
    S = c.S
    bad = []
    lift = lift_crafted()
    tabs = S.lift_tables(lift)
    # own: m1 (1/4): A1 -> 111A .75 -> A0Z ; 222B .25 -> B1Z .75 / C2Z .25. m2 (3/4): A1 and B2 halves; B2 -> 222B 1
    a1 = {"A0Z": 0.75, "B1Z": 0.25 * 0.75, "C2Z": 0.25 * 0.25}
    b2 = {"B1Z": 0.75, "C2Z": 0.25}
    own = {}
    for k, v in a1.items():
        own[k] = own.get(k, 0) + 0.25 * v + 0.75 * 0.5 * v
    for k, v in b2.items():
        own[k] = own.get(k, 0) + 0.75 * 0.5 * v
    p, lost = S.pi0({"m1": 1.0, "m2": 3.0}, {"m1": {"A1"}, "m2": {"A1", "B2"}}, tabs)
    if not p or any(abs(p.get(k, 0) - v) > 1e-6 for k, v in own.items()) or abs(sum(p.values()) - 1) > 1e-6:
        bad.append(f"π0 {p} vs {own}")
    p2, l2 = S.pi0({"m3": 1.0, "m1": 1.0}, {"m3": {"Z9", "C3"}, "m1": {"A1"}}, tabs)
    if l2["rome_absents"] != 2 or l2["romes"] != 3:
        bad.append(f"lost codes {l2}")
    if S.pi0({"m3": 1.0}, {"m3": {"Z9"}}, tabs)[0] is not None:
        bad.append("a formation with nothing found got a π0")
    pf = S.profession_families(lift, tabs)
    if pf["n"] != 3 or pf["sans_famille"] != ["999Z"] or pf["table"] != {"111A": "A0Z", "222C": "C2Z"}:
        bad.append(f"professions {pf}")
    return not bad, "; ".join(bad[:3]) or "crosswalks as the own loops"


@check("SK9 schema, pairs, checks: schema change = no socle; own draw; 190 / 189; refused; waiting; Wilson; nine months")
def sk9(c: Ctx):
    import numpy as np
    S = c.S
    bad = []
    w = world(S)
    w["schemas"] = dict(w["schemas"], insersup=S.SCHEMA_INSERSUP[:-1])
    res, det = S.compute(w, date(2026, 12, 10))
    if res.get("schema") != ["insersup"] or det:
        bad.append("a missing column does not stop the socle")
    w["schemas"] = dict(schemas(S), lift={**S.SCHEMA_LIFT, "fap.csv": S.SCHEMA_LIFT["fap.csv"] + ("x",)})
    if S.compute(w, date(2026, 12, 10))[0].get("schema") != ["lift:fap.csv"]:
        bad.append("an extra LIFT column does not stop the socle")
    codes = [f"C{i:04d}" for i in range(997, 0, -3)]
    srt = sorted(codes)
    want = [srt[int(i)] for i in np.random.default_rng(2027).choice(len(srt), size=200, replace=False)]
    if S.tirage(codes) != want or len(set(want)) != 200:
        bad.append("the draw differs from an own numpy draw")
    pairs = [{"cod": x} for x in want]
    yes = {x: "oui" for x in want}
    v = S.verdict_paires(pairs, {**yes, **{x: "non" for x in want[:10]}})
    if v["etat"] != "reussi" or v["oui"] != 190:
        bad.append(f"190 « Oui » {v}")
    if S.verdict_paires(pairs, {**yes, **{x: "non" for x in want[:11]}})["etat"] != "echoue":
        bad.append("189 « Oui » passed")
    if S.verdict_paires(pairs, {**yes, "HORS": "oui"})["etat"] != "refuse":
        bad.append("a code outside the draw accepted")
    if S.verdict_paires(pairs, dict(list(yes.items())[:150]))["etat"] != "incomplet":
        bad.append("an incomplete file judged")
    if S.verdict_paires(pairs, None)["etat"] != "en_attente":
        bad.append("no file is not « en attente »")
    k, n, z = 190, 200, 1.959963984540054
    p = k / n
    lo = (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)
    if abs(S.wilson(190, 200)[0] - lo) > 1e-12:
        bad.append("Wilson")
    for today, want_ in ((date(2027, 8, 23), False), (date(2027, 8, 24), False), (date(2027, 8, 25), True), (date(2027, 1, 1), False)):
        if S.lift_alert("2026-11-24", today) is not want_:
            bad.append(f"LIFT alert at {today}")
    return not bad, "; ".join(bad[:4]) or "schema, draw, verdicts, alert"


def stored_block(S, cov=0.6015, ok=True, etat="en_attente"):
    return {"version": S.VERSION, "campagne": 2025, "dates": {"insersup": "2026_S1", "inserjeunes": "cumul 2023-2024",
                                                               "lift": "2026-11-24"},
            "couverture": {"admis": 618666, "admis_couverts": round(cov * 618666), "couverture": cov, "appariement": 0.7164,
                           "seuil": 0.6, "edition_possible": cov >= 0.6,
                           "par_filiere": {"Licence": {"formations": 3052, "admis": 282143, "admis_lies": 1, "admis_couverts": 1,
                                                       "couvertes": 2777, "part": 0.9503}},
                           "par_horizon": {"30": 0.3042, "18_24": 0.2348, "12": 0.0625},
                           "lies_sans_chiffre": {"formations": 2726, "admis": 71078}, "variante_tous_but": 0.6405},
            "national": {"type": "Master LMD", "promo": "2021", "h": 30, "publie": 69.47, "recalcule": 69.63, "ecart": 0.16,
                         "lignes": 120, "ok": ok},
            "passage2": {"formations": 10, "part_admis": 0.9, "rome_absents": 3, "romes": 100, "metiers_sans_rome": 0, "familles": 80},
            "passage3": {"n": 362, "trouvees": 362, "sans_famille": [], "familles": 82},
            "paires": ({"etat": etat, "n": 200} if etat == "en_attente" else
                       {"etat": etat, "oui": 194 if etat == "reussi" else 180, "n": 200, "ic": [0.93, 0.99]}),
            "sept": {"etats": {k: "faite" for k in S.SEPT}, "lift_unite": "ecart_relatif"}, "ecarts": [k for k, _ in S.ECARTS]}


@check("SK10 method page: sentences follow the stored figures; the gaps said; never a chance")
def sk10(c: Ctx):
    S = c.S
    bad = []

    def page(b):
        S.stored = lambda con=None: b
        return text(c.MR.socle_html())
    t = page(stored_block(S))
    for want in ("60 % des 618 666 admis de la campagne 2025", "Le seuil fixé à l'avance est de 60 %", "Ce seuil est atteint",
                 "72 % des admis", "2 726 formations reliées", "à 30 mois pour 30 %", "à 12 mois pour 6 %",
                 "la couverture serait de 64 %", "vaut 69,63 %", "publie 69,47 %", "0,5 point", "Le contrôle est réussi",
                 "200 paires", "attendent leur vérification", "190 exactes", "InserJeunes ne publie le taux",
                 "InserSup 2026_S1", "362 professions sur 362", "3 codes métier sur 100"):
        if want not in t:
            bad.append(f"missing « {want} »")
    if "Ce seuil n'est pas atteint" not in page(stored_block(S, cov=0.5994)):
        bad.append("the verdict does not follow the coverage")
    if "Le contrôle échoue" not in page(stored_block(S, ok=False)):
        bad.append("a failed national check is not said")
    if "Le rattachement est accepté" not in page(stored_block(S, etat="reussi")):
        bad.append("passed pairs not said")
    if "Le rattachement est refusé" not in page(stored_block(S, etat="echoue")):
        bad.append("failed pairs not said")
    if "le socle n'est donc pas calculé, comme prévu" not in page({"version": S.VERSION, "schema": ["insersup"]}).lower():
        bad.append("a schema failure not said")
    for banned in ("chance", "probabilité d'admission", "vous gagnerez"):
        if banned in t.lower():
            bad.append(f"« {banned} »")
    return not bad, "; ".join(bad[:5]) or "page follows the figures"


@check("SK11 real data: stored block; coverage and national check re-derived; π0 sums to 1; schemas still read")
def sk11(c: Ctx):
    if not c.real:
        return True, "skipped (no --real)"
    import duckdb
    from suptracker import config, staging
    db = Path(config.DB_PATH)
    if not db.exists():
        return True, "skipped (no warehouse)"
    from suptracker import robustesse_socle as S_real
    r, det = S_real.stored(), S_real.detail()
    if not r:
        return False, "no stored block"
    if r.get("version") != c.S.VERSION:
        return False, f"stored version {r.get('version')}"
    if r.get("schema") or r.get("absent"):
        return False, f"socle not computed: {r.get('schema') or 'absent'}"
    bad = []
    con = duckdb.connect(str(db), read_only=True)
    session = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    adm = dict(con.execute("""SELECT cod_aff_form, sum(acc_tot) FROM core.formation_year WHERE session = ? AND fili <> 'CPGE'
                              GROUP BY 1""", [session]).fetchall())
    tot = sum(v or 0 for v in adm.values())
    cov = sum(adm[k] or 0 for k, v in det["cellules"].items() if k in adm and v.get("e1") is not None)
    if r["couverture"]["admis"] != tot or abs(r["couverture"]["couverture"] - round(cov / tot, 4)) > 1e-9:
        bad.append(f"coverage {r['couverture']['couverture']} vs {cov}/{tot}")
    rel = staging.relation(con, "insersup")
    num_, den, k = con.execute(f"""SELECT sum(TRY_CAST(nb_sortants_en_emploi_sal_fr_30 AS DOUBLE)), sum(TRY_CAST(nb_sortants_30 AS DOUBLE)),
            count(*) FROM {rel} WHERE type_diplome_long = 'Master LMD' AND promo = '2021' AND diplome = 'all'
            AND coalesce(id_paysage_actuel, id_paysage) <> 'all' AND TRY_CAST(nb_sortants_en_emploi_sal_fr_30 AS DOUBLE) IS NOT NULL
            AND TRY_CAST(nb_sortants_30 AS DOUBLE) > 0""").fetchone()
    pub = con.execute(f"""SELECT TRY_CAST(tx_sortants_en_emploi_sal_fr_30 AS DOUBLE) FROM {rel} WHERE type_diplome_long = 'Master LMD'
            AND promo = '2021' AND diplome = 'all' AND coalesce(id_paysage_actuel, id_paysage) = 'all'""").fetchone()[0]
    n = r["national"]
    if not n or abs(n["recalcule"] - round(100 * num_ / den, 2)) > 1e-9 or n["lignes"] != k or abs(n["publie"] - pub) > 1e-9:
        bad.append(f"national {n} vs {100 * num_ / den:.2f} on {k} rows, published {pub}")
    cols = tuple(x[0] for x in con.execute(f"DESCRIBE SELECT * FROM {rel}").fetchall())
    if cols != c.S.SCHEMA_INSERSUP:
        bad.append("the frozen InserSup schema is no longer the file's")
    worst = max((abs(sum(p.values()) - 1) for p in det["pi0"].values()), default=0)
    if worst > 1e-4:
        bad.append(f"π0 sums off by {worst}")
    return not bad, "; ".join(bad[:3]) or f"coverage {r['couverture']['couverture']}, national {n['ecart']}"


@check("SK13 frozen draw: its SHA-256 is the code's, 200 distinct codes, seed 2027; on real data every code covered")
def sk13(c: Ctx):
    import json
    S = c.S
    p = ROOT / S.PAIRES_JSON
    if not p.exists():
        return False, "no frozen draw"
    t = p.read_text()
    bad = []
    if hashlib.sha256(t.encode()).hexdigest() != S.PAIRES_EMPREINTE:
        bad.append("the draw's digest is not the code's")
    d = json.loads(t)
    codes = [x["cod"] for x in d["paires"]]
    if len(codes) != S.N_PAIRES or len(set(codes)) != S.N_PAIRES or d.get("graine") != S.SEED:
        bad.append(f"{len(set(codes))} distinct codes, seed {d.get('graine')}")
    if c.real:
        from suptracker import config
        from suptracker import robustesse_socle as S_real
        if Path(config.DB_PATH).exists():
            det = S_real.detail() or {}
            cells = det.get("cellules") or {}
            gone = [x for x in codes if (cells.get(x) or {}).get("e1") is None]
            r = S_real.stored() or {}
            if gone and (r.get("paires") or {}).get("etat") not in ("en_attente", "reussi", "echoue", "incomplet", "refuse"):
                bad.append("the stored verdict ignores the draw")
            if (r.get("paires") or {}).get("etat") == "pas_de_tirage":
                bad.append("the build did not read the frozen draw")
    return not bad, "; ".join(bad) or f"{len(codes)} pairs frozen"


MUTANTS = [  # (file, name, old, new, checks expected to catch it)
    ("s", "seed", "SEED = 2027", "SEED = 2028", {"SK2"}),
    ("s", "threshold 55 %", "SEUIL_COUVERTURE = 0.60", "SEUIL_COUVERTURE = 0.55", {"SK2"}),
    ("s", "pairs 180", "PAIRES_OK = 190", "PAIRES_OK = 180", {"SK2", "SK9"}),
    ("s", "tolerance 1 point", "NAT_TOL = 0.5", "NAT_TOL = 1.0", {"SK2", "SK7"}),
    ("s", "stable share ignored", "return t * p / 100 + ns", "return t + ns", {"SK3"}),
    ("s", "non-salaried ignored", "return t * p / 100 + ns", "return t * p / 100", {"SK3"}),
    ("s", "class before horizon", "    for h in horizons:\n        ok = [r for r in rows if e1_at(r, h) is not None]",
     "    for h in sorted(horizons):\n        ok = [r for r in rows if e1_at(r, h) is not None]", {"SK3"}),
    ("s", "pooled first", "        pool = single or ok", "        pool = ok", {"SK3"}),
    ("s", "one of several rows", "        if len(same) > 1 or sum(", "        if False and sum(", {"SK3"}),
    ("s", "masked part ignored", 'sum(1 for x in rows if x["promo"] == same[0]["promo"]) > 1', 'sum(1 for x in same) > 1', {"SK3"}),
    ("s", "masters unweighted", "em = sum(p[\"e1\"] * p[\"n\"] for p in parts) / nm", "em = sum(p[\"e1\"] for p in parts) / len(parts)", {"SK4"}),
    ("s", "masters any discipline", "            if r.get(\"discipline\") == disc:", "            if True:", {"SK4"}),
    ("s", "continuers ignored", "out.update(e1=round((s * cl[\"e1\"] + c * em) / (s + c), 4)", "out.update(e1=round(em, 4)", {"SK4"}),
    ("s", "apprenticeship first", "src = [x for x in links if x[0] == \"lycee\"] or [x for x in links if x[0] == \"apprentissage\"]",
     "src = [x for x in links if x[0] == \"apprentissage\"] or [x for x in links if x[0] == \"lycee\"]", {"SK5"}),
    ("s", "BUT falls back to all", "    if not rows:\n        return {\"lien\": False, \"raison\": \"insersup_absent\", \"variante_tous_but\": variante}",
     "    if not rows:\n        rows = _ins(inp, pid, T_BUT, True)", {"SK5"}),
    ("s", "two school types read", "    if len(present) > 1:\n        return {\"lien\": True, \"raison\": \"plusieurs_types\"}", "", {"SK5"}),
    ("s", "CPGE counted", "HORS_PERIMETRE = (\"CPGE\",)", "HORS_PERIMETRE = ()", {"SK2", "SK6"}),
    ("s", "verdict strict", "c >= SEUIL_COUVERTURE", "c > SEUIL_COUVERTURE", {"SK6"}),
    ("s", "national reads diploma rows", "r[\"pid\"] == \"all\" or r[\"diplome\"] != \"all\"", "r[\"pid\"] == \"all\"", {"SK7"}),
    ("s", "ROME shares unnormalised", "rp = {k: [(p, w / sum(x for _, x in v)) for p, w in v] for k, v in rp.items()}", "", {"SK8"}),
    ("s", "professions unweighted", "pf.setdefault(r[\"pcs03\"], []).append((r[\"fap\"], w))", "pf.setdefault(r[\"pcs03\"], []).append((r[\"fap\"], 1.0))", {"SK8"}),
    ("s", "schema not checked", "    if bad:\n        return {\"version\": VERSION, \"schema\": bad}, {}", "", {"SK9"}),
    ("s", "digest typed wrong", "PAIRES_EMPREINTE = \"1c15bcb1", "PAIRES_EMPREINTE = \"1c15bcb2", {"SK13"}),
    ("s", "draw unsorted", "    codes = sorted(covered)", "    codes = list(covered)", {"SK9"}),
    ("s", "outside codes accepted", "    if hors:\n        return {\"etat\": \"refuse\"", "    if False:\n        return {\"etat\": \"refuse\"", {"SK9"}),
    ("mr", "verdict inverted", "if cv[\"edition_possible\"]\n", "if not cv[\"edition_possible\"]\n", {"SK10"}),
    ("mr", "check verdict fixed", "ok = \"Le contrôle est réussi.\" if na[\"ok\"]", "ok = \"Le contrôle est réussi.\" if True", {"SK10"}),
    ("mr", "section not printed", "{v8_html()}\n{socle_html()}", "{v8_html()}", {"SK1"}),
    ("build", "not built", "        robustesse_socle.build(con,", "        (lambda *a: None)(con,", {"SK1"}),
]


def run(real: bool = False, src: dict | None = None, only: set | None = None) -> list[tuple[str, bool, str]]:
    c = Ctx(real, src)
    out = []
    for fn in CHECKS:
        tag = fn.check_name.split()[0]
        if only and tag not in only:
            continue
        try:
            ok, msg = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"crash: {type(e).__name__}: {e}"
        out.append((fn.check_name, ok, msg))
    return out


@check("SK12 mutation test: every seeded bug is caught")
def sk12(c: Ctx):
    missed = []
    for key, name, old, new, expect in MUTANTS:
        if c.src[key].count(old) != 1:
            missed.append(f"{name}: anchor found {c.src[key].count(old)} times")
            continue
        res = run(False, {**c.src, key: c.src[key].replace(old, new)}, only=expect)
        if all(ok for _, ok, _ in res):
            missed.append(name)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.real)
    for name, ok, msg in res:
        print(("PASS " if ok else "FAIL ") + name + "\n     " + msg)
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
