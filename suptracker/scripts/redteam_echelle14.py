"""Red team of pre-registration v14 in shadow (`suptracker/robustesse_echelle14.py`): prépas and BPJEPS through published
figures chained (level E), on top of version 13's stored ladder.

  EL1 wiring: built right after version 13's ladder; read by the method page only, printed after version 13's.
  EL2 constants = the deposited text of pre-registration v14, its digest published.
  EL3 readers: an own reading of the three SIES workbooks and of the INJEP workbook (cell scan, own label spellings) equals the
      module's; hostile copies (a row renamed, a row doubled, a row missing, a column missing, a total off 100, no file) are refused.
  EL4 intervals by an own oracle (shares x the destination's figure, unknown 0 / 100, université between licence and master,
      printed shares over 100 scaled back, a missing destination = no figure, half-width <= 12).
  EL5 titles: every rule of the text on a case table (MP2I -> MPSI proxy, ECG appliquées -> ECE, approfondies -> ECS, Saint-Cyr
      and arts et design none, BPJEPS by the map's type and its specialty, a DEJEPS never).
  EL6 the ladder by an own oracle: A, B and C never replaced; D (or none) -> E only from an accepted track; a refused track keeps
      version 13's level and says why; coverage shares add up.
  EL7 method page: sentences follow the stored figures, exploratory said, proxies named, limits said, escaped, <= 30 words.
  EL8 real data: stored block; every non-E formation = version 13's; every E re-derived from the own readers and an own SQL of the
      national InserSup rows; coverage re-derived from the warehouse's admits.
  EL9 mutation test: every seeded bug is caught.

Run: python scripts/redteam_echelle14.py [--real]
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
import tempfile
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_echelle as RT12  # noqa: E402  (module loader, text)

SRC = {"e": ROOT / "suptracker" / "robustesse_echelle14.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py"}
DOC = ROOT / "docs" / "robustesse" / "preenregistrement-v14.md"
EPOQUE = ROOT / "data" / "sources" / "epoque"
CHECKS = []
text = RT12.text


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, real: bool = False, src: dict | None = None):
        self.real = real
        self.src = {k: p.read_text() for k, p in SRC.items()}
        self.src.update(src or {})
        self.E = RT12.load(SRC["e"], "suptracker.robustesse_echelle14_rt", self.src["e"])
        self.MR = RT12.load(SRC["mr"], "suptracker.methode_robustesse_rt14", self.src["mr"])
        self.MR.R14 = self.E


# ----------------------------------------------------------------------------------------------------------- own oracles
def norm(s) -> str:
    s = str(s or "").replace("\xa0", " ").replace("’", "'")
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().lower()


# the text's own spellings (as printed in the workbooks) and categories
OWN_NOTES = {
    "2025-11": ("ni-sies-2025-11-tableaux-et-graphiques-38270.xlsx",
                {"MPSI": "MPSI", "PCSI": "PCSI", "PTSI": "PTSI", "BCPST": "BCPST", "TSI1": "TSI", "TB1": "TB", "TPC1": "TPC"},
                {"ENS": None, "Formation vétérinaire": None,
                 "Formation ingénieur dans l'une des 23 écoles d'ingénieurs les plus sélectives": "ing",
                 "formation ingénieur dans une autre école": "ing", "Master": "mas", "Licence": "lic",
                 "Autres formations": None, "Sortants et assimilés": None}),
    "2025-14": ("ni-sies-2025-14-tableaux-et-graphiques--38792.xlsx",
                {"ECE": "ECE", "ECS": "ECS", "ECT": "ECT", "D1": "D1", "D2": "D2"},
                {"Écoles du top 12": "com", "Autres écoles de Commerce": "com", "Autres IEP": None,
                 "Autres écoles d'Ingénieurs": "ing", "Magistère": "mas", "Université (Master)": "mas",
                 "Université (Licence)": "lic", "Autres formations": None, "Sortants": None}),
    "2025-10": ("ni-sies-2025-10-tableaux-et-graphiques--38048.xlsx",
                {"A/L": "A/L", "B/L": "B/L", "Chartes": "Chartes"},
                {"Université": "uni", "IEP": None, "Ecole de commerce": "com", "ENS et ENC": None,
                 "Ecole d'art et d'architecture": None, "Ecole d'ingénieur": "ing", "Autres": None, "Sortants": None}),
}


def own_read_note(path: Path, cols: dict, rows: dict) -> dict | None:
    """Cell scan: find each expected column label and each expected row label anywhere in « Graphique 1 »."""
    import openpyxl
    if not path.exists():
        return None
    grid = [list(r) for r in openpyxl.load_workbook(path, read_only=True, data_only=True)["Graphique 1"].iter_rows(values_only=True)]
    cpos = {}
    for i, r in enumerate(grid):
        for j, v in enumerate(r):
            if isinstance(v, str) and v.strip() in cols and cols[v.strip()] not in cpos:
                cpos[cols[v.strip()]] = j
    if len(cpos) != len(cols):
        return None
    want = {norm(k): k for k in rows}
    rpos = {}
    for i, r in enumerate(grid):
        k = norm(r[0])
        if k in want:
            if want[k] in rpos:
                return None
            rpos[want[k]] = i
    if len(rpos) != len(rows):
        return None
    return {t: {lab: (grid[rpos[lab]][j] if isinstance(grid[rpos[lab]][j], (int, float)) else None) for lab in rows}
            for t, j in cpos.items()}


def own_read_injep(path: Path) -> dict | None:
    import openpyxl
    if not path.exists():
        return None
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    g1 = [list(r) for r in wb["I4_1"].iter_rows(values_only=True)]
    emp = None
    for i, r in enumerate(g1):
        if r[:2] == ["Animation", "Sport"]:
            emp = {"Animation": g1[i + 1][0], "Sport": g1[i + 1][1]}
    g6 = [list(r) for r in wb["I4_6"].iter_rows(values_only=True)]
    blk, on = {}, False
    for r in g6:
        if len(r) > 1 and r[1] in ("Hommes", "Femmes", "Ensemble"):
            on = r[1] == "Ensemble"
        if on and len(r) > 4 and isinstance(r[2], str):
            blk[r[2]] = (r[3], r[4])
    if not emp or "Ensemble" not in blk:
        return None
    out = {}
    for j, s in enumerate(("Animation", "Sport")):
        if abs(blk["Ensemble"][j] - 100) > 0.5:
            return None
        out[s] = {"emploi": emp[s], "stables": blk["Indépendant"][j] + blk["CDI ou assimilés"][j], "autres": blk["Autres"][j]}
    return out


def own_interval(parts: dict, cats: dict, dest: dict) -> tuple | None:
    """(low, high) or None; dest = {"ing", "com", "mas", "lic"} -> E1."""
    tot = sum(v for v in parts.values() if v is not None)
    k = 100 / tot if tot > 100 else 1
    lo = hi = known = 0.0
    for lab, cat in cats.items():
        v = parts.get(lab)
        if v is None or cat is None:
            continue
        v *= k
        if cat == "uni":
            if dest.get("lic") is None or dest.get("mas") is None:
                return None
            lo += v * min(dest["lic"], dest["mas"])
            hi += v * max(dest["lic"], dest["mas"])
        else:
            if dest.get(cat) is None:
                return None
            lo += v * dest[cat]
            hi += v * dest[cat]
        known += v
    return lo / 100, (hi + max(0.0, 100 - known) * 100) / 100


def own_track(fili, title):
    if fili != "CPGE":
        return None
    t = norm(title)
    table = [("mp2i", "MPSI"), ("mpsi", "MPSI"), ("pcsi", "PCSI"), ("ptsi", "PTSI"), ("bcpst", "BCPST"), ("tsi", "TSI"),
             ("tb", "TB"), ("tpc", "TPC"), ("ecg - mathematiques appliquees", "ECE"), ("ecg - mathematiques approfondies", "ECS"),
             ("ect", "ECT"), ("ens rennes d1", "D1"), ("ens cachan d2", "D2"), ("lettres", "A/L"), ("b/l", "B/L"),
             ("ecole nationale des chartes", "Chartes")]
    for p, tr in table:
        if t == p or re.match(re.escape(p) + r"[ \-]", t):
            return tr
    return None


def own_spe(fili, typ, title):
    if norm(typ) != "formations aux metiers du sport":
        return None
    t = norm(title)
    return "Sport" if t.startswith("specialite educateur sportif") else "Animation" if t.startswith("specialite animateur") else None


DEST_KEY = {"ingenieur": "ing", "commerce": "com", "master": "mas", "licence": "lic"}


def ins_rows(e1s: dict) -> list[dict]:
    """National rows giving each destination its E1 at 30 months (t_sal = E1, stable 100, non-salaried 0), plus an older class."""
    out = []
    for k, t in {"ingenieur": "Diplôme d'ingénieurs", "commerce": "Diplôme visé niveau bac + 5 grade master",
                 "master": "Master LMD", "licence": "Licence générale"}.items():
        if e1s.get(k) is None:
            continue
        out.append({"pid": "all", "diplome": "all", "type": t, "promo": "2023", "tx_sal_30": e1s[k], "tx_stable_30": 100.0,
                    "tx_ns_30": 0.0})
        out.append({"pid": "all", "diplome": "all", "type": t, "promo": "2020", "tx_sal_30": 1.0, "tx_stable_30": 100.0,
                    "tx_ns_30": 0.0})
    return out


E1S = {"ingenieur": 71.444, "commerce": 53.5022, "master": 51.2305, "licence": 31.2573}


# -------------------------------------------------------------------------------------------------------------- checks
@check("EL1 wiring: built after version 13's ladder; read by the method page only, printed after version 13's")
def el1(c: Ctx):
    b = c.src["build"]
    i13 = b.find('robustesse_echelle13.build(con, rapports.textes_path(db_path), socle.get("inp"), socle.get("detail"))')
    i14 = b.find('robustesse_echelle14.build(con, rapports.textes_path(db_path), socle.get("inp"), socle.get("detail"))')
    ist = b.find("search.persist(con)")
    if min(i13, i14) < 0 or not i13 < i14 < ist:
        return False, f"build order: v13 {i13}, v14 {i14}"
    if "{echelle13_html()}\n{echelle14_html()}" not in c.src["mr"]:
        return False, "the method page does not print version 14 after version 13"
    bad = []
    for p in (ROOT / "suptracker").rglob("*.py"):
        # robustesse_v16.py (pre-registrations v16-v18) reads the ladder as its source 3: shadow too, method page only (VK1)
        # observee.py (pre-registration v48, owner 2026-12-15) serves the « version observée » on the formation page: the ONE student-facing reader
        if p.name in ("robustesse_echelle14.py", "methode_robustesse.py", "build.py", "robustesse_v16.py", "observee.py"):
            continue
        t = p.read_text()
        if "robustesse_echelle14" in t or "r14_echelle" in t or "r14_detail" in t:
            bad.append(p.name)
    for p in (ROOT / "suptracker" / "static").glob("*.js"):
        if re.search(r"robustesse_echelle14|r14_", p.read_text()):
            bad.append(p.name)
    return not bad, f"read outside the method page: {bad}" if bad else "after version 13; read only by the method page"


@check("EL2 constants = the deposited text of pre-registration v14; digest published")
def el2(c: Ctx):
    E = c.E
    from suptracker import methode_robustesse as M
    doc = DOC.read_text()
    got = hashlib.sha256(DOC.read_bytes()).hexdigest()
    pub = [v for v in M.PREENREGISTREMENT if v[0] == "14"]
    errs = []
    if not pub or pub[0][3] != got or pub[0][2] != "docs/robustesse/preenregistrement-v14.md":
        errs.append("digest not published")
    for txt in ("L'ordre d'usage est A, B, C, E, D", "**au plus 12 points**", "**Confiance :** « réduite »",
                "dans la **dernière**", "E1 à 30 mois", "comptées à 0", "comptées à 100",
                "ramenées à 100 en proportion", "| MP2I | MPSI | **proxy**", "| ECG - Mathématiques appliquées + … | ECE |",
                "| ECG - Mathématiques approfondies + … | ECS |", "Saint-Cyr, ENS Paris-Saclay arts et design",
                "« Formations aux métiers du sport »", "« Spécialité Educateur sportif » (Sport)",
                "« Spécialité Animateur » (Animation)", "Un DEJEPS (« Perfectionnement sportif ») n'est jamais lu",
                "taux d'emploi × (indépendant + CDI ou assimilés) / 100", "plus les contrats « autres »",
                "ensemble = 100 à 0,5 point près", "version `rm14`", "`r14_echelle`", "décembre 2027"):
        if txt not in doc:
            errs.append(f"text lacks {txt!r}")
    want = {"E_DEMI_MAX": 12.0, "H_DEST": 30, "VERSION": "rm14", "CONFIANCE_E": "réduite",
            "NIVEAUX": ("A", "B", "C", "E", "D"), "DOC": "docs/robustesse/preenregistrement-v14.md"}
    for k, v in want.items():
        if getattr(E, k) != v:
            errs.append(f"{k} = {getattr(E, k)!r}, the text says {v!r}")
    for k, (f, cols, rows) in OWN_NOTES.items():
        spec = next((s for s in E.NOTES.values() if s["note"] == k), None)
        if spec is None or spec["fichier"] != f or spec["colonnes"] != cols:
            errs.append(f"note {k}: file or columns")
            continue
        cat = {"ing": "ingenieur", "com": "commerce", "mas": "master", "lic": "licence", "uni": "universite", None: "inconnu"}
        if {norm(a): cat[b] for a, b in rows.items()} != spec["lignes"]:
            errs.append(f"note {k}: row categories")
    return not errs, "; ".join(errs[:6]) or "every frozen rule read from the text; digest published"


def _hostile(tmp: Path, name: str, edit) -> Path:
    import openpyxl
    src = EPOQUE / name
    dst = tmp / name
    wb = openpyxl.load_workbook(src)
    edit(wb)
    wb.save(dst)
    return dst


@check("EL3 readers = an own cell scan; hostile copies refused")
def el3(c: Ctx):
    E = c.E
    errs = []
    for k, (f, cols, rows) in OWN_NOTES.items():
        spec = next(s for s in E.NOTES.values() if s["note"] == k)
        got = E.read_note(EPOQUE / f, spec)
        own = own_read_note(EPOQUE / f, cols, rows)
        if own is None or "erreur" in got:
            errs.append(f"{k}: own {own is not None}, module {got.get('erreur')}")
            continue
        for t, parts in own.items():
            if {norm(a): v for a, v in parts.items()} != got.get(t):
                errs.append(f"{k} {t}: shares differ")
    inj, own = E.read_injep(EPOQUE / E.INJEP["fichier"]), own_read_injep(EPOQUE / E.INJEP["fichier"])
    if own is None or "erreur" in inj:
        errs.append("INJEP not read")
    else:
        for s in own:
            if any(abs(inj[s][x] - own[s][x]) > 1e-3 for x in ("emploi", "stables", "autres")):
                errs.append(f"INJEP {s}: {inj[s]} vs {own[s]}")
    spec = next(s for s in E.NOTES.values() if s["note"] == "2025-11")
    f11 = OWN_NOTES["2025-11"][0]
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        def rename(wb):
            ws = wb["Graphique 1"]
            for row in ws.iter_rows():
                if row[0].value == "Master":
                    row[0].value = "Masters"

        def double(wb):
            ws = wb["Graphique 1"]
            for row in ws.iter_rows():
                if row[0].value == "Licence":
                    row[0].value = "Master"

        def drop(wb):
            ws = wb["Graphique 1"]
            for row in ws.iter_rows():
                if row[0].value == "ENS":
                    for cell in row:
                        cell.value = None

        def nocol(wb):
            ws = wb["Graphique 1"]
            for row in ws.iter_rows():
                for cell in row:
                    if cell.value == "TPC1":
                        cell.value = "TPC"

        def extra(wb):
            ws = wb["Graphique 1"]
            for rng in list(ws.merged_cells.ranges):
                ws.unmerge_cells(str(rng))
            ws.cell(row=14, column=1).value = "Master"
            for j in range(2, 10):
                ws.cell(row=14, column=j).value = 1.0
            for j in range(1, 10):
                ws.cell(row=15, column=j).value = None

        for nm, ed in (("renamed", rename), ("doubled", double), ("missing", drop), ("column", nocol), ("repeated", extra)):
            p = _hostile(tmp, f11, ed)
            if "erreur" not in E.read_note(p, spec):
                errs.append(f"hostile {nm} accepted")
            p.unlink()

        def off(wb):
            ws = wb["I4_6"]
            for row in ws.iter_rows():
                if row[1].value == "Ensemble" or (row[2].value == "Ensemble" and row[1].value is None):
                    pass
            rows = list(ws.iter_rows())
            on = False
            for row in rows:
                if row[1].value in ("Hommes", "Femmes", "Ensemble"):
                    on = row[1].value == "Ensemble"
                if on and row[2].value == "Ensemble":
                    row[3].value = 97
        p = _hostile(tmp, E.INJEP["fichier"], off)
        if "erreur" not in E.read_injep(p):
            errs.append("INJEP total off 100 accepted")
        if "erreur" not in E.read_note(tmp / "absent.xlsx", spec) or "erreur" not in E.read_injep(tmp / "absent.xlsx"):
            errs.append("a missing file accepted")
    return not errs, "; ".join(errs[:6]) or "three notes and the INJEP workbook equal the own scan; 7 hostile copies refused"


@check("EL4 intervals = an own oracle on a case table")
def el4(c: Ctx):
    E = c.E
    dest = E.destinations(ins_rows(E1S))
    errs = []
    if {k: (v or {}).get("e1") for k, v in dest.items()} != {k: round(v, 4) for k, v in E1S.items()}:
        errs.append(f"destinations: not the latest class {dest}")
    od = {DEST_KEY[k]: v for k, v in E1S.items()}
    sci, eco, lit = (next(s for s in E.NOTES.values() if s["note"] == n) for n in ("2025-11", "2025-14", "2025-10"))
    own_cats = {n: {norm(a): b for a, b in OWN_NOTES[n][2].items()} for n in OWN_NOTES}
    cases = [("2025-11", sci, {"master": 50, "licence": 50}),
             ("2025-11", sci, {"formation ingenieur dans une autre ecole": 60, "sortants et assimiles": 40}),
             ("2025-11", sci, {"formation ingenieur dans une autre ecole": 80, "master": 30}),          # over 100
             ("2025-11", sci, {"master": 40, "ens": None, "licence": 10}),                              # blank cell
             ("2025-14", eco, {"ecoles du top 12": 20, "autres ecoles de commerce": 60, "universite (licence)": 10}),
             ("2025-10", lit, {"universite": 56, "ecole de commerce": 7, "sortants": 18, "autres": 5}),
             ("2025-10", lit, {"universite": 100}), ("2025-11", sci, {})]
    for n, spec, parts in cases:
        full = {lab: parts.get(lab) for lab in spec["lignes"]}
        got = E.track_interval(full, spec["lignes"], dest)
        o = own_interval(full, own_cats[n], od)
        if (got is None) != (o is None):
            errs.append(f"{parts}: none mismatch")
            continue
        if abs(got["bas"] - o[0]) > 0.011 or abs(got["haut"] - o[1]) > 0.011:
            errs.append(f"{parts}: {got['bas']},{got['haut']} vs {o[0]:.2f},{o[1]:.2f}")
        if got["accepte"] != ((o[1] - o[0]) / 2 <= 12):
            errs.append(f"{parts}: verdict")
    gone = dict(E1S)
    gone.pop("master")
    if E.track_interval({lab: (50 if lab == "master" else None) for lab in sci["lignes"]}, sci["lignes"],
                        E.destinations(ins_rows(gone))) is not None:
        errs.append("a missing destination still gives a figure")
    edge = {lab: None for lab in sci["lignes"]}
    edge["master"] = 76.0
    if not E.track_interval(edge, sci["lignes"], E.destinations(ins_rows({**E1S, "master": 50.0})))["accepte"]:
        errs.append("half-width exactly 12 refused")
    bp = E.bpjeps_interval({"emploi": 80.0, "stables": 60.0, "autres": 5.0})
    if (bp["bas"], bp["haut"]) != (48.0, 52.0):
        errs.append(f"BPJEPS interval {bp}")
    return not errs, "; ".join(errs[:6]) or f"{len(cases)} cases, missing destination, edge 12, BPJEPS"


@check("EL5 titles: tracks, proxies and BPJEPS by the text's rules")
def el5(c: Ctx):
    E = c.E
    cases = [("CPGE", None, "MP2I"), ("CPGE", None, "MPSI"), ("CPGE", None, "PCSI"), ("CPGE", None, "TSI"), ("CPGE", None, "TB"),
             ("CPGE", None, "TPC"), ("CPGE", None, "BCPST"), ("CPGE", None, "ECG - Mathématiques appliquées + ESH"),
             ("CPGE", None, "ECG - Mathématiques approfondies + HGG"), ("CPGE", None, "ECT - Option technologique"),
             ("CPGE", None, "ENS Rennes D1"), ("CPGE", None, "ENS Cachan D2"), ("CPGE", None, "Lettres"),
             ("CPGE", None, "B/L - Lettres et sciences sociales"), ("CPGE", None, "Ecole nationale des Chartes"),
             ("CPGE", None, "Option lettres et sciences humaines (St Cyr)"),
             ("CPGE", None, "Ecole normale supérieure Paris Saclay – arts et design"), ("CPGE", None, "TSIx"),
             ("BTS", None, "MPSI"), ("CPGE", None, "Lettres modernes")]
    errs = []
    for fili, _, t in cases:
        g = E.track_of({"fili": fili, "titre": t})
        if (g[0] if g else None) != own_track(fili, t):
            errs.append(f"{t}: {g} vs {own_track(fili, t)}")
    proxy = {"MP2I": "proxy_mpsi", "ECG - Mathématiques appliquées + ESH": "proxy_ece", "ECG - Mathématiques approfondies + HGG": "proxy_ecs",
             "MPSI": "voie"}
    for t, rule in proxy.items():
        if E.track_of({"fili": "CPGE", "titre": t})[1] != rule:
            errs.append(f"{t}: rule")
    bcases = [("Autre formation", "Formations aux métiers du sport", "Spécialité Educateur sportif - Mention Activités de la forme"),
              ("Autre formation", "Formations aux métiers du sport", "Spécialité Animateur - Mention Animation sociale"),
              ("Autre formation", "Formations aux métiers du sport", "Spécialité Perfectionnement sportif - Mention Tennis"),
              ("Autre formation", "DEUST", "Spécialité Educateur sportif - Mention Judo"),
              ("Autre formation", "Formations aux métiers du sport", "Animation-gestion de projets dans le secteur sportif")]
    for fili, typ, t in bcases:
        if E.bpjeps_of({"fili": fili, "type": typ, "titre": t}) != own_spe(fili, typ, t):
            errs.append(f"{t}: {E.bpjeps_of({'fili': fili, 'type': typ, 'titre': t})}")
    return not errs, "; ".join(errs[:6]) or f"{len(cases)} prépa titles, 4 rules, {len(bcases)} sport titles"


def world():
    forms = {"a": {"fili": "BTS", "titre": "x", "type": "BTS", "admis": 30}, "b": {"fili": "CPGE", "titre": "MPSI", "type": "CPGE", "admis": 40},
             "c": {"fili": "CPGE", "titre": "TB", "type": "CPGE", "admis": 10}, "d": {"fili": "CPGE", "titre": "MP2I", "type": "CPGE", "admis": 20},
             "e": {"fili": "Autre formation", "titre": "Spécialité Educateur sportif - Mention Tennis", "admis": 5,
                   "type": "Formations aux métiers du sport"},
             "f": {"fili": "CPGE", "titre": "Option lettres et sciences humaines (St Cyr)", "type": "CPGE", "admis": 3},
             "g": {"fili": "CPGE", "titre": "PCSI", "type": "CPGE", "admis": 7}, "h": {"fili": "Licence", "titre": "Droit", "type": "Licence", "admis": 50}}
    v13 = {"formations": {"a": {"niveau": "A", "e1": 50.0}, "b": {"niveau": "D", "bas": 1, "haut": 2},
                          "c": {"niveau": "D", "bas": 1, "haut": 2}, "d": {"niveau": None, "raison": "x"},
                          "e": {"niveau": "D", "bas": 1, "haut": 2}, "f": {"niveau": "D", "bas": 1, "haut": 2},
                          "g": {"niveau": "C", "e1": 60.0, "bas": 50, "haut": 70}, "h": {"niveau": "B", "e1": 40.0}}}
    return forms, v13


@check("EL6 the ladder by an own oracle: A, B, C kept; D -> E from an accepted track only; coverage adds up")
def el6(c: Ctx):
    from suptracker.robustesse_t1 import EPOQUE as EP
    E = c.E
    forms, v13 = world()
    src = E.read_sources(EP)
    res, det = E.compute(forms, ins_rows(E1S), v13, src)
    out = det["formations"]
    errs = []
    od = {DEST_KEY[k]: v for k, v in E1S.items()}
    own_notes = {n: own_read_note(EP / f, cols, rows) for n, (f, cols, rows) in OWN_NOTES.items()}
    own_tr = {}
    for n, tbl in own_notes.items():
        for t, parts in tbl.items():
            own_tr[t] = own_interval(parts, OWN_NOTES[n][2], od)
    inj = own_read_injep(EP / "Donnees-BPJEPS-2025.xlsx")
    for k, f in forms.items():
        o, base = out[k], v13["formations"][k]
        if base.get("niveau") in ("A", "B", "C"):
            if o != base:
                errs.append(f"{k}: level {base['niveau']} changed")
            continue
        tr, spe = own_track(f["fili"], f["titre"]), own_spe(f["fili"], f.get("type"), f["titre"])
        want = None
        if tr and own_tr.get(tr) and (own_tr[tr][1] - own_tr[tr][0]) / 2 <= 12:
            want = own_tr[tr]
        if spe and inj:
            r = inj[spe]
            want = (r["emploi"] * r["stables"] / 100, r["emploi"] * (r["stables"] + r["autres"]) / 100)
        if want:
            if o.get("niveau") != "E" or abs(o["bas"] - want[0]) > 0.011 or abs(o["haut"] - want[1]) > 0.011:
                errs.append(f"{k}: {o} vs E {want}")
            elif abs(o["e1"] - (o["bas"] + o["haut"]) / 2) > 0.011 or o.get("confiance") != "réduite":
                errs.append(f"{k}: point or confidence")
        else:
            if o.get("niveau") != base.get("niveau"):
                errs.append(f"{k}: {o.get('niveau')} instead of v13's {base.get('niveau')}")
            if tr and "e_refuse" not in o:
                errs.append(f"{k}: refused track not said")
    if out["d"].get("regle") != "proxy_mpsi":
        errs.append("MP2I proxy not recorded")
    cv = res["couverture"]["toutes"]
    tot = sum(f["admis"] for f in forms.values())
    for lv in ("A", "B", "C", "E", "D"):
        s = sum(forms[k]["admis"] for k, o in out.items() if o.get("niveau") == lv) / tot
        if abs(s - cv[lv]) > 1e-4:
            errs.append(f"coverage {lv}: {cv[lv]} vs {s:.4f}")
    if abs(sum(cv[x] for x in ("A", "B", "C", "E", "D", "sans")) - 1) > 2e-4:
        errs.append("shares do not add up")
    if res["passages"]["admis"] != sum(forms[k]["admis"] for k, o in out.items() if o.get("niveau") == "E"):
        errs.append("admits passed to E")
    src2 = {"notes": {**src["notes"], "sci": {"erreur": "x"}}, "injep": src["injep"]}
    res2, det2 = E.compute(forms, ins_rows(E1S), v13, src2)
    if det2["formations"]["b"].get("niveau") != "D" or "2025-11" not in res2["erreurs"]:
        errs.append("an unread note still gives figures")
    return not errs, "; ".join(errs[:6]) or f"{len(forms)} formations; A/B/C kept; E from accepted tracks; unread note said"


def stored_like(E):
    from suptracker.robustesse_t1 import EPOQUE as EP
    forms, v13 = world()
    res, _ = E.compute(forms, ins_rows(E1S), v13, E.read_sources(EP))
    return res


@check("EL7 method page: sentences follow the stored figures; exploratory, proxies, limits said; escaped; <= 30 words")
def el7(c: Ctx):
    E, MR = c.E, c.MR
    errs = []
    saved = E.stored
    try:
        r = stored_like(E)
        r["voies"]["<b>x</b>"] = {"note": "2025-11", "accepte": False, "bas": 1.0, "haut": 90.0, "demi_largeur": 44.5, "inconnu": 50.0}
        E.stored = lambda con=None, r=r: r
        h = MR.echelle14_html()
        t = text(h)
        if "exploratoire" not in t:
            errs.append("exploratory not said")
        if "<b>x</b>" in h:
            errs.append("not escaped")
        for v, d in r["voies"].items():
            if d.get("bas") is not None and f"{MR.fr(d['bas'], 1)} à {MR.fr(d['haut'], 1)} %" not in t:
                errs.append(f"track {v} interval not printed")
        ps = r["passages"]
        if f"{MR.nb(ps['cpge'])} prépas et {MR.nb(ps['bpjeps'])} BPJEPS" not in t or MR.nb(ps["admis"]) + " admis" not in t:
            errs.append("passages not printed")
        if f"{MR.fr(E.E_DEMI_MAX, 0)} points au plus" not in t:
            errs.append("threshold not printed")
        for k in ("MP2I", "ECE", "ECS", "chiffre national", "2019", "de 9 à 20 mois"):
            if k not in t:
                errs.append(f"{k} not said")
        for k, d in r["destinations"].items():
            if d and MR.fr(d["e1"], 1) + " %" not in t:
                errs.append(f"destination {k} not printed")
        if re.search(r"chances?|probabilit", t, re.I) or "vrais chiffres" in t:
            errs.append("a chance named")
        prose = re.sub(r"<[^>]+>", " ", re.sub(r"(?i)</(?:summary|h[1-6])>", " . ", re.sub(r"(?s)<table\b.*?</table>", " ", h)))
        long = [x for x in re.split(r"(?<=[.!?:])\s+", " ".join(prose.split())) if len(x.split()) > 30]
        if long:
            errs.append(f"sentence over 30 words: {long[0][:60]}")
        r2 = dict(r, erreurs={"2025-10": "<i>ligne</i>"})
        E.stored = lambda con=None, r=r2: r2
        h2 = MR.echelle14_html()
        if "<i>ligne</i>" in h2 or "Source 2025-10 non lue" not in text(h2):
            errs.append("unread source not said or not escaped")
        E.stored = lambda con=None: {"version": "rm14", "absent": True}
        if "n'est pas calculée" not in text(MR.echelle14_html()):
            errs.append("absent block")
    finally:
        E.stored = saved
    return not errs, "; ".join(errs[:6]) or "figures, threshold, proxies, limits, exploratory, escaping, sentence length"


def own_dest_sql():
    import duckdb
    from suptracker import config, staging
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    rel = staging.relation(con, "insersup")
    out = {}

    def num(x):
        try:
            return float(str(x).replace(",", "."))
        except (TypeError, ValueError):
            return None
    for k, t in {"ingenieur": "Diplôme d'ingénieurs", "commerce": "Diplôme visé niveau bac + 5 grade master",
                 "master": "Master LMD", "licence": "Licence générale"}.items():
        best = None
        for promo, a, b, n in con.execute(
                f"""SELECT promo, tx_sortants_en_emploi_sal_fr_30, tx_sortants_en_emploi_stable_30, tx_sortants_en_emploi_non_sal_30
                    FROM {rel} WHERE coalesce(id_paysage_actuel, id_paysage) = 'all' AND diplome = 'all'
                    AND type_diplome_long = ?""", [t]).fetchall():
            a, b, n = num(a), num(b), num(n)
            if not re.fullmatch(r"\d{4}", str(promo)) or None in (a, b, n):
                continue
            if best is None or int(promo) > best[0]:
                best = (int(promo), a * b / 100 + n)
        out[k] = best
    return out


@check("EL8 real data: stored block; non-E = version 13's; every E re-derived; coverage from the warehouse's admits")
def el8(c: Ctx):
    if not c.real:
        return True, "skipped (crafted mode)"
    import duckdb
    from suptracker import config, robustesse_echelle13 as E13
    E = c.E
    r, d, d13 = E.stored(), E.detail(), E13.detail()
    if not r or not d or not d13:
        return False, "no stored block (run the data workflow on the branch)"
    if r.get("version") != E.VERSION or r.get("absent"):
        return False, f"stored version {r.get('version')} absent {r.get('absent')}"
    errs = []
    if r.get("erreurs"):
        errs.append(f"sources not read: {r['erreurs']}")
    own = own_dest_sql()
    for k, v in own.items():
        s = r["destinations"].get(k)
        if v is None or not s or str(v[0]) != str(s["promo"]) or abs(v[1] - s["e1"]) > 1e-3:
            errs.append(f"destination {k}: {s} vs {v}")
    od = {DEST_KEY[k]: v[1] for k, v in own.items() if v}
    own_tr = {}
    for n, (f, cols, rows) in OWN_NOTES.items():
        for t, parts in (own_read_note(EPOQUE / f, cols, rows) or {}).items():
            own_tr[t] = own_interval(parts, rows, od)
    inj = own_read_injep(EPOQUE / "Donnees-BPJEPS-2025.xlsx")
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    s = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    meta = {k: (fi, t, a) for k, fi, t, a in con.execute(
        """SELECT cod_aff_form, any_value(fili), any_value(fil_lib_voe_acc), sum(acc_tot) FROM core.formation_year
           WHERE session = ? GROUP BY 1""", [s]).fetchall()}
    out, o13 = d["formations"], d13["formations"]
    if set(out) != set(o13):
        errs.append(f"{len(set(out) ^ set(o13))} formations differ from version 13")
    n_e = 0
    for k, o in out.items():
        b = o13.get(k) or {}
        if o.get("niveau") != "E":
            if {x: y for x, y in o.items() if x != "e_refuse"} != b:
                errs.append(f"{k}: differs from version 13")
            continue
        n_e += 1
        if b.get("niveau") in ("A", "B", "C"):
            errs.append(f"{k}: E over {b.get('niveau')}")
        fi, t, _ = meta.get(k, (None, None, 0))
        if o["source"] == "cpge":
            w = own_tr.get(own_track(fi, t))
        else:
            q = (inj or {}).get(o.get("specialite"))
            w = (q["emploi"] * q["stables"] / 100, q["emploi"] * (q["stables"] + q["autres"]) / 100) if q else None
            if not t or not norm(t).startswith("specialite "):
                errs.append(f"{k}: BPJEPS title {t!r}")
        if not w or abs(w[0] - o["bas"]) > 0.011 or abs(w[1] - o["haut"]) > 0.011 or (w[1] - w[0]) / 2 > 12:
            errs.append(f"{k}: {o.get('bas')},{o.get('haut')} vs {w}")
    tot = sum((a or 0) for _, _, a in meta.values())
    for lv in ("A", "B", "C", "E", "D"):
        share = sum((meta[k][2] or 0) for k, o in out.items() if o.get("niveau") == lv and k in meta) / tot
        if abs(share - (r["couverture"]["toutes"][lv] or 0)) > 1e-4:
            errs.append(f"coverage {lv}: {r['couverture']['toutes'][lv]} vs {share:.4f}")
    return not errs, "; ".join(errs[:6]) or (f"{n_e} formations at level E ({r['passages']['admis']} admits); "
                                             f"{r['couverture']['toutes']['total']} of the admits have a figure")


MUTANTS = [  # (file, name, old, new, checks expected to catch it)
    ("e", "threshold 15", "E_DEMI_MAX = 12.0", "E_DEMI_MAX = 15.0", {"EL2", "EL4", "EL6"}),
    ("e", "strict threshold", '"inconnu": round(inconnu, 2),\n            "accepte": (hi - lo) / 2 <= E_DEMI_MAX}',
     '"inconnu": round(inconnu, 2),\n            "accepte": (hi - lo) / 2 < E_DEMI_MAX}', {"EL4"}),
    ("e", "unknown at 50", "lo, hi = lo / 100, (hi + inconnu * 100) / 100", "lo, hi = (lo + inconnu * 50) / 100, (hi + inconnu * 50) / 100",
     {"EL4", "EL6"}),
    ("e", "université at master", "            lo += s * min(a, b)", "            lo += s * max(a, b)", {"EL4"}),
    ("e", "no scaling", "    scale = 100.0 / printed if printed > 100 else 1.0", "    scale = 1.0", {"EL4"}),
    ("e", "earliest class", "        nat.sort(key=lambda r: years(r[\"promo\"])[0])", "        nat.sort(key=lambda r: -years(r[\"promo\"])[0])",
     {"EL4"}),
    ("e", "vet school counted as engineer", '"formation veterinaire": "inconnu"', '"formation veterinaire": "ingenieur"', {"EL2", "EL6"}),
    ("e", "magistère unknown", '"magistere": "master"', '"magistere": "inconnu"', {"EL2"}),
    ("e", "MP2I dropped", '(("mp2i", "MPSI", "proxy_mpsi"), ', "(", {"EL5", "EL6"}),
    ("e", "ECG swapped", '("ecg - mathematiques appliquees", "ECE", "proxy_ece")', '("ecg - mathematiques appliquees", "ECS", "proxy_ece")',
     {"EL5"}),
    ("e", "prefix without a boundary", 'if t == pre or t.startswith(pre + " ") or t.startswith(pre + "-"):', "if t.startswith(pre):", {"EL5"}),
    ("e", "DEJEPS read", '("specialite animateur", "Animation"))', '("specialite animateur", "Animation"), ("specialite perfectionnement", "Sport"))',
     {"EL5"}),
    ("e", "BPJEPS any type", "    if fold(f.get(\"type\")) != BPJEPS_TYPE:\n        return None", "", {"EL5"}),
    ("e", "BPJEPS autres in the low bound", '    lo = row["emploi"] * row["stables"] / 100',
     '    lo = row["emploi"] * (row["stables"] + row["autres"]) / 100', {"EL4", "EL6"}),
    ("e", "INJEP total unchecked", "abs(tot - 100) > 0.5", "abs(tot - 100) > 50", {"EL3"}),
    ("e", "duplicate row allowed", "if lab not in spec[\"lignes\"] or lab in seen:", "if lab not in spec[\"lignes\"]:", {"EL3"}),
    ("e", "missing row allowed", "    if set(seen) != set(spec[\"lignes\"]):", "    if False:", {"EL3"}),
    ("e", "C replaced", '        if o.get("niveau") in ("A", "B", "C"):', '        if o.get("niveau") in ("A", "B"):', {"EL6"}),
    ("e", "refusal not said", '            o["e_refuse"] = {', '            _ = {', {"EL6"}),
    ("e", "confidence moyenne", 'CONFIANCE_E = "réduite"', 'CONFIANCE_E = "moyenne"', {"EL2", "EL6"}),
    ("mr", "exploratory not said", "Cette version est donc exploratoire.", "Cette version est donc confirmée.", {"EL7"}),
    ("mr", "track not escaped", 'vrows.append(f"<tr><td data-label=\\"Voie\\">{esc(v)}</td>"',
     'vrows.append(f"<tr><td data-label=\\"Voie\\">{v}</td>"', {"EL7"}),
    ("mr", "limit not said", "lue au chiffre national de son diplôme.", "lue au chiffre de son diplôme.", {"EL7"}),
    ("mr", "section not printed", "{echelle13_html()}\n{echelle14_html()}", "{echelle13_html()}", {"EL1"}),
    ("build", "not built", '        robustesse_echelle14.build(con,', '        (lambda *a: None)(con,', {"EL1"}),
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


@check("EL9 mutation test: every seeded bug is caught")
def el9(c: Ctx):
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
