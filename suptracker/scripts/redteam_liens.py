"""Red team of pre-registration v54's links between formations and jobs (`suptracker/robustesse_liens.py`).

LI1  rules 1, 2 and 5 on crafted rows: « Oui » keeps the proposed codes, « Non » of a correcting type takes the right codes,
     « Séparer », replis, « Vérifier le diplôme lu », « pas de consensus » and any other « Non » stay without a link.
LI2  the cells read: a ROME code at the start of each line, once; the target families before « ; écarter ».
LI3  rules 3 and 4 by hand: only the targets reached by the codes, equal weight per code then per kept FAP code, summed by family.
LI4  the frozen inputs: another table or another proposed-links file is refused; a missing sheet or column stops the reading.
LI5  section 4: the « Sans lien » rows read as « sans sortie » (preparatory year, établissement diploma, no source only).
LI6  --real: the owner's table and the frozen CSV carry their digests; rows and statuses as measured before the run.
LI7  v56 on a crafted reprises workbook: every code of a cell whatever the separator; « À reprendre » codes; a group's « Oui »,
     « Non » with codes, « Non » without; a formation's « Oui » takes its group, its own « Non » codes, « Non » without = sans
     sortie; duplicates, unknown answers, a missing group, sheet or column stop the reading; the digest is checked.
LI8  v56 level rule by hand: « Bac + N » before the type, the FAP level by its fourth character, the kept levels per diploma
     level, a code with none at that level keeps all (counted), no level read keeps all, equal weights, families outside the model.
LI9  --real: the reprises file by digest; 505 + 228 formations, 672 linked, 60 sans sortie, 76 fallbacks, 1 left without family.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse_liens as L0          # noqa: E402

CHECKS = []
SRC = Path(L0.__file__).read_text(encoding="utf-8")


def check(name):
    def deco(f):
        CHECKS.append((name, f))
        return f
    return deco


class Ctx:
    def __init__(self, real: bool, mod=L0):
        self.real = real
        self.L = mod


def row(ok, typ="", prop="", justes="", cibles=""):
    return {"Correct ?": ok, "Type de correction": typ, "Métiers (codes ROME)": prop, "Codes justes (ROME v3)": justes,
            "Familles FAP-2009 cibles (règle de niveau Dares)": cibles}


@check("LI1 rules 1, 2 and 5: « Oui » keeps, a correcting « Non » takes the right codes, the others stay without a link")
def li1(c):
    L = c.L
    bad = []
    d = L.decision(row("Oui", "", "H1206 Ingénieur\nM1805 Dev", "K1101 x", "H1Z, M1Z"))
    if d != {"statut": "oui", "codes": ["H1206", "M1805"], "cibles": ["H1Z", "M1Z"]}:
        bad.append(f"Oui {d}")
    for t in ("Codes ROME à corriger", "Code ROME invalide à corriger (A1234)", "Codes ROME à corriger ; filtrer les familles par niveau"):
        d = L.decision(row("Non", t, "H1206 x", "K1101 Juriste\nK1102 x", "J0Z"))
        if d != {"statut": "corrige", "codes": ["K1101", "K1102"], "cibles": ["J0Z"]}:
            bad.append(f"corrige {t}: {d}")
    for t in ("Séparer les formations ou niveaux", "Rattacher chaque formation à son titre exact", "Vérifier le diplôme lu",
              "Codes à préciser (pas de consensus entre relecteurs)", "Autre chose", ""):
        d = L.decision(row("Non", t, "H1206 x", "K1101 x", "J0Z"))
        if d["statut"] != "a_reprendre" or d["codes"]:
            bad.append(f"sans lien {t!r}: {d}")
    for t in ("Séparer les formations ou niveaux", "Rattacher chaque formation à son titre exact",
                                              "Vérifier le diplôme lu", "Codes à préciser (pas de consensus)"):
        d = L.decision(row("Non", t + " ; Codes ROME à corriger", "H1206 x", "K1101 x", "J0Z"))
        if d["statut"] != "a_reprendre":
            bad.append(f"rule 5 does not win over a correction: {t!r}")
    if L.decision(row("Peut-être", "", "H1206 x"))["statut"] != "a_reprendre":
        bad.append("an unknown answer linked")
    return not bad, f"{bad}" if bad else "Oui / corrections / five kinds of rework"


@check("LI2 the cells: a ROME code at the start of each line, once; target families before « ; écarter »")
def li2(c):
    L = c.L
    bad = []
    if L.codes_rome("F1101 Architecture (F1Z)\n  H1206 Ingénierie\nvoir aussi K2111\nF1101 encore") != ["F1101", "H1206"]:
        bad.append("codes")
    if L.codes_rome(None) != [] or L.codes_rome("—") != []:
        bad.append("empty cell")
    if L.familles_cibles("B7Z, F0Z, U0Z ; écarter J5Z, T2Z") != ["B7Z", "F0Z", "U0Z"]:
        bad.append("targets")
    return not bad, f"{bad}" if bad else "codes per line, targets before the « ; »"


@check("LI3 rules 3 and 4 by hand: reached targets only, equal weight per code then per kept FAP code, summed by family")
def li3(c):
    L = c.L
    faps = {"R1": {"A0Z40", "A1Z41", "B2Z40"}, "R2": {"A0Z41"}, "R3": {"C0Z40"}, "R4": set()}
    membres = {"A0Z": "A0Z", "A1Z": "A1Z", "B2Z": "B2Z", "C0Z": "C0Z"}
    pi, cpt = L.pi_lien(["R1", "R2", "R3", "R4"], ["A0Z", "A1Z", "D9Z"], faps, membres)
    exp = {"A0Z": 0.25 + 0.5, "A1Z": 0.25}       # R1 keeps A0Z40, A1Z41 (1/2 x 1/2 each); R2 keeps A0Z41 (1/2)
    bad = []
    if set(pi) != set(exp) or any(abs(pi[k] - v) > 1e-12 for k, v in exp.items()):
        bad.append(f"π {pi}")
    if abs(sum(pi.values()) - 1) > 1e-12:
        bad.append("π does not sum to 1")
    if cpt != {"codes_sans_famille": 2, "cibles_non_atteintes": ["D9Z"]}:
        bad.append(f"counts {cpt}")
    pi2, _ = L.pi_lien(["R1"], ["A0Z"], faps, {"A0Z": "GRP"})
    if pi2 != {"GRP": 1.0}:
        bad.append("family through the v39 membership")
    pi3, cpt3 = L.pi_lien(["R3"], ["A0Z"], faps, membres)
    if pi3 or cpt3["codes_sans_famille"] != 1:
        bad.append("a code reaching no target kept")
    return not bad, f"{bad}" if bad else "π by hand, counts of codes without family and unreached targets"


def _wb(path: Path, sheets: dict):
    import openpyxl
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(list(r))
    wb.save(path)


HEAD = ("Correct ?", "Type de correction", "Métiers (codes ROME)", "Codes justes (ROME v3)",
        "Familles FAP-2009 cibles (règle de niveau Dares)")


def crafted_table(tmp: Path, drop_col: str | None = None, drop_sheet: str | None = None) -> Path:
    sheets = {}
    for f, cles in L0.CLES.items():
        h = tuple(k for k in cles + HEAD if k != drop_col)
        sheets[f] = [h, tuple("Oui" if k == "Correct ?" else ("H1206 x" if k == HEAD[2] else f"{f}-{k}") for k in h)]
    sheets["Sans lien"] = [("Type", "Formation", "Pourquoi", "Statut de la proposition"),
                           ("autre_sans_duree", "PAREO", "aucune source", "Pas de lien direct (année préparatoire)"),
                           ("autre_sans_duree", "Diplôme d'Etablissement", "aucune source", "Hétérogène : à détailler"),
                           ("autre_sans_duree", "Diplôme d'Université", "fiche RNCP écartée", "Hétérogène : à détailler"),
                           ("Licence", "Cinéma", "aucune source", "Lien proposé"),
                           ("ecole", "Prépa intégrée", "aucune source", "Pas de lien direct (année préparatoire)")]
    for s in [drop_sheet] if drop_sheet else []:
        sheets.pop(s)
    p = tmp / f"t-{drop_col or ''}-{drop_sheet or ''}.xlsx"
    _wb(p, sheets)
    return p


@check("LI4 frozen inputs: another table or CSV refused; a missing sheet or column stops the reading")
def li4(c):
    L = c.L
    bad = []
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        p = crafted_table(tmp)
        t = L.table(p)
        if len(t) != len(L.CLES) or any(v["statut"] != "oui" for v in t.values()):
            bad.append(f"crafted table read {t}")
        for kw in ({"drop_col": "Correct ?"}, {"drop_col": "UAI"}, {"drop_sheet": "Masters"}):
            try:
                L.table(crafted_table(tmp, **kw))
                bad.append(f"{kw} accepted")
            except L.Refus:
                pass
        csvp = tmp / "p.csv"
        csvp.write_text("cle;feuille;cle_ligne_1;cle_ligne_2;romes_proposes\n7;Masters;Droit;;H1206\n8;Écoles;X;0123;\n",
                        encoding="utf-8")
        if L.proposes(csvp) != {"7": ("Masters", "Droit"), "8": ("Écoles", "X", "0123")}:
            bad.append("proposed links read")
        old = (L.TABLE, L.PROPOSES)
        try:
            L.TABLE, L.PROPOSES = p, csvp
            for f in (L.table, L.proposes, L.sans_sortie):
                try:
                    f()
                    bad.append(f"{f.__name__}: another file accepted")
                except L.Refus:
                    pass
        finally:
            L.TABLE, L.PROPOSES = old
        try:
            L.liens(None, [], tab={}, prop={"1": ("Masters", "Absent")})
            bad.append("a proposed row absent from the table accepted")
        except L.Refus:
            pass
        except Exception:      # noqa: BLE001 - liens reads the warehouse only after the rows are matched
            bad.append("liens read the warehouse before matching the rows")
    return not bad, f"{bad}" if bad else "digests, sheet and column names, unmatched rows"


@check("LI5 section 4: preparatory years and établissement diplomas with no source become « sans sortie »")
def li5(c):
    L = c.L
    with tempfile.TemporaryDirectory() as td:
        s = L.sans_sortie(crafted_table(Path(td)))
    exp = {("autre_sans_duree", "PAREO"), ("autre_sans_duree", "Diplôme d'Etablissement"), ("ecole", "Prépa intégrée")}
    return s == exp, f"{sorted(s)}" if s != exp else "three rows of five: a source or a proposed link keeps the exit"


@check("LI6 --real: the owner's table and the frozen CSV by digest; rows and statuses measured before the run")
def li6(c):
    L = c.L
    if not c.real:
        return True, "read with --real"
    bad = []
    if hashlib.sha256(L.TABLE.read_bytes()).hexdigest() != L.EMPREINTE_TABLE:
        bad.append("table digest")
    if hashlib.sha256(L.PROPOSES.read_bytes()).hexdigest() != L.EMPREINTE_PROPOSES:
        bad.append("CSV digest")
    t, p, s = L.table(), L.proposes(), L.sans_sortie()
    stat = {}
    for v in t.values():
        stat[v["statut"]] = stat.get(v["statut"], 0) + 1
    if len(p) != 5482 or len(s) != 21 or stat != {"oui": 305, "a_reprendre": 137, "corrige": 96}:
        bad.append(f"rows {len(p)} / sans sortie {len(s)} / statuses {stat}")
    if any(k[0] != "Sans lien" and k not in t for k in p.values()):
        bad.append("a proposed row absent from the table")
    return not bad, f"{bad}" if bad else f"{len(t)} rows {stat}, {len(p)} formations, {len(s)} « sans sortie » rows"


def reprises_wb(path: Path, mut=None):
    """A crafted reprises workbook with the frozen sheet and column names; `mut(sheets)` changes it before writing."""
    import openpyxl
    sh = {
        "À reprendre": [["Code formation", "Type", "Formation", "Codes ROME justes", "Commentaire"],
                        ["mm:1", "master", "MANAGEMENT", "M1302 M1205, K1101\nM1302", "[Confiance haute] ok"],
                        ["10", "Ecole de Commerce", "Formation des écoles de commerce Bac + 3", "D1401", "[Confiance moyenne] x"]],
        "Sans lien – propositions": [["Type", "Formation", "Correct ?", "Proposition (codes ROME v3)", "Codes ROME justes",
                                      "Commentaire"],
                                     ["Licence", "Arts", "Oui", "L1302 E1104", "", ""],
                                     ["BTS", "Hôtel", "Non", "G1601", "G1602", ""],
                                     ["autre_sans_duree", "Mise à niveau", "Non", "G1601", None, "[Confiance haute] pas de lien"]],
        "Sans lien – formations": [["Type", "Formation", "Code formation", "Correct ?", "Codes ROME justes", "Commentaire"],
                                   ["Licence", "Arts", "20", "Oui", None, ""],
                                   ["Licence", "Arts", "21", "Non", "K2111", ""],
                                   ["BTS", "Hôtel", "22", "Oui", None, ""],
                                   ["autre_sans_duree", "Mise à niveau", "23", "Oui", None, ""],
                                   ["Licence", "Arts", "24", "Non", None, ""]],
        "Méthode et sources": [["Lignes à vérifier", "lignes 24 et 25"]],
    }
    if mut:
        mut(sh)
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for nom, rows in sh.items():
        ws = wb.create_sheet(nom)
        for r in rows:
            ws.append(r)
    wb.save(path)
    return path


@check("LI7 v56 reading: codes whatever the separator, group and formation answers, sans sortie, every stop")
def li7(c):
    L = c.L
    bad = []
    if L.codes_tous("M1302 M1205, K1101\nM1302 x A12345 Z1234") != ["M1302", "M1205", "K1101"]:
        bad.append(f"codes_tous {L.codes_tous('M1302 M1205, K1101 M1302 x A12345 Z1234')}")
    with tempfile.TemporaryDirectory() as td:
        r = L.reprises(reprises_wb(Path(td) / "r.xlsx"))
        exp = {"mm:1": ("relie", ["M1302", "M1205", "K1101"], 5, "haute"),
               "10": ("relie", ["D1401"], 3, "moyenne"),
               "20": ("relie", ["L1302", "E1104"], 3, None), "21": ("relie", ["K2111"], 3, None),
               "22": ("relie", ["G1602"], 2, None), "23": ("sans_sortie", [], None, None),
               "24": ("sans_sortie", [], 3, None)}
        got = {k: (v["statut"], v["codes"], v["niveau"], v["confiance"]) for k, v in r.items()}
        if got != exp:
            bad.append(f"reprises {got}")
        if L.lignes_a_verifier(Path(td) / "r.xlsx") != "lignes 24 et 25":
            bad.append("lignes à vérifier not read")
        stops = {
            "duplicate key": lambda sh: sh["Sans lien – formations"].append(["BTS", "Hôtel", "10", "Oui", None, ""]),
            "unknown answer": lambda sh: sh["Sans lien – formations"].append(["BTS", "Hôtel", "30", "Peut-être", None, ""]),
            "unknown group answer": lambda sh: sh["Sans lien – propositions"].append(["BTS", "X", "?", "G1601", "", ""]),
            "group absent": lambda sh: sh["Sans lien – formations"].append(["BTS", "Inconnu", "31", "Oui", None, ""]),
            "duplicate group": lambda sh: sh["Sans lien – propositions"].append(["BTS", "Hôtel", "Oui", "G1601", "", ""]),
            "no code to rework": lambda sh: sh["À reprendre"].append(["40", "master", "X", "aucun", ""]),
            "missing column": lambda sh: sh["À reprendre"][0].__setitem__(3, "Codes"),
            "missing sheet": lambda sh: sh.pop("Sans lien – propositions"),
            "empty key": lambda sh: sh["À reprendre"].append([None, "master", "X", "M1302", ""]),
        }
        for nom, mut in stops.items():
            try:
                L.reprises(reprises_wb(Path(td) / f"{len(nom)}.xlsx", mut))
                bad.append(f"{nom} read")
            except L.Refus:
                pass
        try:
            L.reprises.__defaults__                      # the frozen file: another file at the default path is refused
            p0 = L.REPRISES
            L.REPRISES = reprises_wb(Path(td) / "autre.xlsx")
            try:
                L.reprises()
                bad.append("another reprises file read without its digest")
            except L.Refus:
                pass
            finally:
                L.REPRISES = p0
        except Exception as e:  # noqa: BLE001
            bad.append(f"digest check crashed {e}")
    return not bad, f"{bad}" if bad else "every rule of v56 sections 1, 2 and 4 on a crafted file; nine stops"


@check("LI8 v56 level rule by hand: Bac + N before the type, FAP level by its fourth character, fallback counted")
def li8(c):
    L = c.L
    bad = []
    for (t, f), n in {("master", "X"): 5, ("Licence", "X"): 3, ("BUT", "X"): 3, ("BTS", "X"): 2, ("autre", "X"): None,
                      ("Ecole de Commerce", "Formation Bac + 4"): 4, ("master", "Bac+3 x"): 3, ("BPJEPS_CS", "X"): None}.items():
        if L.niveau_diplome(t, f) != n:
            bad.append(f"niveau {t}/{f}: {L.niveau_diplome(t, f)}")
    for code, lv in {"M2Z90": "cadres", "M1Z80": "intermediaires", "J4Z70": "intermediaires", "M0Z60": "employes_ouvriers",
                     "A0Z40": "employes_ouvriers"}.items():
        if L.niveau_fap(code) != lv:
            bad.append(f"FAP level {code}")
    faps = {"M1805": {"M0Z60", "M1Z80", "M2Z90"}, "D1401": {"L0Z60", "L3Z80"}, "G1601": {"S1Z40", "S2Z60"},
            "B1302": {"K0Z20"}, "J1506": {"V0Z60", "V1Z80", "V2Z90"}}
    mem = {"M0Z": "M0Z", "M1Z": "M1Z", "M2Z": "M2Z", "L0Z": "L0Z", "L3Z": "L3Z", "S1Z": "S1Z", "S2Z": "S2Z",
           "V0Z": "V0Z", "V1Z": "V1Z", "V2Z": "V2Z", "K0Z": None}
    cas = [
        (["M1805", "D1401"], 5, {"M2Z": 0.5, "L0Z": 0.25, "L3Z": 0.25}, 1, 0),       # D1401 has no cadre: all kept
        (["M1805", "J1506"], 3, {"M1Z": 0.25, "M2Z": 0.25, "V1Z": 0.25, "V2Z": 0.25}, 0, 0),
        (["M1805"], 2, {"M1Z": 1.0}, 0, 0),
        (["G1601", "B1302"], 2, {"S1Z": 0.5, "S2Z": 0.5}, 1, 1),                    # B1302 outside the model
        (["M1805"], None, {"M0Z": 1 / 3, "M1Z": 1 / 3, "M2Z": 1 / 3}, 0, 0),
        (["B1302"], 5, {}, 0, 1),
    ]
    for codes, niv, pi_exp, replis, sans in cas:
        pi, cpt = L.pi_niveau(codes, niv, faps, mem)
        if set(pi) != set(pi_exp) or any(abs(pi[k] - v) > 1e-12 for k, v in pi_exp.items()):
            bad.append(f"π {codes} {niv}: {pi}")
        if (cpt["replis_niveau"], cpt["codes_sans_famille"], cpt["niveau_lu"]) != (replis, sans, niv in (2, 3, 4, 5)):
            bad.append(f"counts {codes} {niv}: {cpt}")
        if pi and abs(sum(pi.values()) - 1) > 1e-12:
            bad.append(f"π {codes} does not sum to 1")
    return not bad, f"{bad}" if bad else "levels read, kept per diploma level, fallbacks and out-of-model codes counted"


@check("LI9 --real: the reprises file by digest; formations, links and fallbacks as measured before the run")
def li9(c):
    if not c.real:
        return True, "skipped without --real"
    L = c.L
    import collections
    import duckdb
    from suptracker import config
    from suptracker import robustesse_demande_offre as D
    bad = []
    if hashlib.sha256(L.REPRISES.read_bytes()).hexdigest() != L.EMPREINTE_REPRISES:
        bad.append("reprises digest")
    r = L.reprises()
    cnt = collections.Counter((v["feuille"], v["statut"]) for v in r.values())
    if cnt != {("À reprendre", "relie"): 505, ("Sans lien – formations", "relie"): 168,
               ("Sans lien – formations", "sans_sortie"): 60}:
        bad.append(f"rows {dict(cnt)}")
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    li = L.liens_v56(con, D.familles(con), r)
    st = collections.Counter(v["statut"] for v in li.values())
    if st != {"relie": 672, "sans_sortie": 60, "aucune_famille": 1}:
        bad.append(f"statuses {dict(st)}")
    if sum(v["replis_niveau"] for v in li.values()) != 76 or sum(v["codes_sans_famille"] for v in li.values()) != 14:
        bad.append("fallbacks or out-of-model codes")
    if any(abs(sum(v["pi"].values()) - 1) > 1e-9 for v in li.values() if v["statut"] == "relie"):
        bad.append("a π does not sum to 1")
    if "446" not in (L.lignes_a_verifier() or ""):
        bad.append("lignes à vérifier")
    return not bad, f"{bad}" if bad else "505 + 228 formations: 672 linked, 60 sans sortie, 76 fallbacks, 1 without family"


MUTANTS = {
    "Oui takes the right codes": ('return {"statut": "oui", "codes": codes_rome(row.get(COL_PROPOSES))',
                                  'return {"statut": "oui", "codes": codes_rome(row.get(COL_JUSTES))'),
    "correction keeps the proposed codes": ('"statut": "corrige", "codes": codes_rome(row.get(COL_JUSTES))',
                                            '"statut": "corrige", "codes": codes_rome(row.get(COL_PROPOSES))'),
    "Séparer becomes a correction": ('"Séparer les formations ou niveaux", ', ""),
    "an unknown Non is linked": ('    return {"statut": "a_reprendre", "codes": [], "cibles": []}\n\n\ndef table',
                                 '    return {"statut": "corrige", "codes": codes_rome(row.get(COL_JUSTES)), "cibles": cibles}\n\n\ndef table'),
    "level rule ignored": ("if fp[:3] in cib and", "if True and"),
    "weight per FAP code not shared": ("1.0 / len(gard) / len(kept)", "1.0 / len(gard)"),
    "targets read after « ; »": ('txt = str(cell or "").split(";")[0]', 'txt = str(cell or "")'),
    "code anywhere in a line": (r'_ROME = re.compile(r"^\s*([A-N]\d{4})\b", re.M)', r'_ROME = re.compile(r"([A-N]\d{4})\b", re.M)'),
    "table digest not checked": ('if path is None and _sha(p) != EMPREINTE_TABLE:\n        raise Refus("la table validée n\'est pas celle du pré-enregistrement 54")\n    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)\n    out = {}',
                                 'if False:\n        pass\n    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)\n    out = {}'),
    "CSV digest not checked": ("if path is None and _sha(p) != EMPREINTE_PROPOSES:", "if False:"),
    "sans sortie with a source": ("!= AUCUNE_SOURCE:", "== 'jamais':"),
    "proposed-link row becomes sans sortie": ("== STATUT_PREPARATOIRE or", "!= 'x' or"),
    "unmatched rows not checked": ("    if absentes:  ", "    if False:  "),
    "v56: codes read at line starts only": (r'_ROME_TOUS = re.compile(r"\b([A-N]\d{4})\b")',
                                            r'_ROME_TOUS = re.compile(r"^([A-N]\d{4})\b", re.M)'),
    "v56: title level ignored": ("return int(m.group(1)) if m else NIVEAU_TYPE", "return None if m else NIVEAU_TYPE"),
    "v56: Bac + 5 keeps the intermediate level": ('NIVEAUX_FAP = {5: ("cadres",),', 'NIVEAUX_FAP = {5: ("intermediaires", "cadres"),'),
    "v56: 8 read as cadre": ('"cadres" if c == "9" else', '"cadres" if c in "89" else'),
    "v56: no fallback": ("            kept, replis = tous, replis + 1", "            continue"),
    "v56: fallback not counted": ("kept, replis = tous, replis + 1", "kept, replis = tous, replis"),
    "v56: group Oui takes the right codes": ("            codes = codes_tous(r[COL_PROPOSITION_V56])",
                                            "            codes = codes_tous(r[COL_JUSTES_V56])"),
    "v56: formation Oui reads its own cell": ("        if ok == \"Oui\":\n            codes = groupes[k]",
                                              "        if ok == \"Oui\":\n            codes = codes_tous(r[COL_JUSTES_V56])"),
    "v56: Non without codes stays linked": ('"statut": "relie" if codes else "sans_sortie"', '"statut": "relie"'),
    "v56: duplicates allowed": ('        if cle in out:\n            raise Refus', '        if False:\n            raise Refus'),
    "v56: missing group allowed": ("        if k not in groupes:\n            raise", "        if False:\n            raise"),
    "v56: unknown answer read as Non": ('            raise Refus(f"réponse inconnue : {F_FORMATIONS}', '            codes = []\n            pass  # Refus(f"réponse inconnue : {F_FORMATIONS}'),
    "v56: reprises digest not checked": ('if path is None and _sha(p) != EMPREINTE_REPRISES:\n        raise Refus("le fichier des reprises n\'est pas celui du pré-enregistrement 56")\n    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)\n    out: dict = {}',
                                         'if False:\n        pass\n    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)\n    out: dict = {}'),
    "v56: weight per FAP code not shared": ("out[membres[fp[:3]]] += 1.0 / len(gard) / len(kept)\n    return ({k",
                                            "out[membres[fp[:3]]] += 1.0 / len(gard)\n    return ({k"),
}


def mutant_module(old: str, new: str):
    assert SRC.count(old) >= 1, old
    mod = types.ModuleType("suptracker.robustesse_liens_mutant")
    mod.__package__ = "suptracker"
    mod.__file__ = L0.__file__
    exec(compile(SRC.replace(old, new, 1), L0.__file__, "exec"), mod.__dict__)     # noqa: S102 - a red team's own mutant
    return mod


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args(argv)
    fails = 0
    for name, f in CHECKS:
        ok, msg = f(Ctx(a.real))
        print(("PASS " if ok else "FAIL ") + name + "\n      " + msg)
        fails += not ok
    missed = []
    for name, (old, new) in MUTANTS.items():
        c = Ctx(False, mutant_module(old, new))
        try:
            ok = all(f(c)[0] for _n, f in CHECKS)
        except Exception:  # noqa: BLE001 - a crash is a catch
            ok = False
        if ok:
            missed.append(name)
    print(("PASS " if not missed else "FAIL ") + f"mutants: {len(MUTANTS) - len(missed)} of {len(MUTANTS)} caught; missed {missed}")
    fails += bool(missed)
    print(f"{len(CHECKS)} checks passed" if not fails else f"{fails} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
