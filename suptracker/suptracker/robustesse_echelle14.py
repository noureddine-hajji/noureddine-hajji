"""Robustesse 2035, pre-registration v14 (owner, 2026-12-10: « oui pour les prépas et le BPJEPS », « la prépa MP2I pourrait
utiliser les chiffres de la MPSI »), SHADOW ONLY: nothing a student reads changes. A THIRD ladder beside versions 12 and 13
(which stay computed and published as they are), chosen AFTER seeing their results, hence exploratory
(`docs/robustesse/preenregistrement-v14.md`, SHA-256 on /robustesse). Only the method page reads what this module stores
(`r14_echelle`, `r14_detail` beside the warehouse).

What it adds to version 13 (whose ladder it reads as stored, never recomputed):
  E  « chiffres publiés enchaînés », used BEFORE level D and never in place of A, B or C:
     - a CPGE track: where its students are four years later (the SIES notes 2025-10, 2025-11, 2025-14, cohort entered in 2019),
       each destination read at the national InserSup E1 of its diploma (latest class at 30 months); a destination without a
       figure (ENS, vet schools, IEP, art schools, other formations, leavers, blank cells) counts 0 for the low bound and 100 for
       the high one; kept only when the half-width is <= 12 points (version 13's level D half-width);
     - a BPJEPS: the INJEP IDJEPS 2025 survey of its specialty (employment rate of the leavers x the share of permanent or
       self-employed jobs; « autres » contracts widen the high bound only).
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from . import robustesse_echelle as E12

VERSION = "rm14"
DOC = "docs/robustesse/preenregistrement-v14.md"
NIVEAUX = ("A", "B", "C", "E", "D")          # v14 2: the order of use
CONFIANCE_E = "réduite"                       # v14 2
E_DEMI_MAX = 12.0                             # v14 3.4: version 13's level D half-width, measured on 10 December 2026
H_DEST = 30                                   # v14 3.3
DEST_TYPES = {"ingenieur": "Diplôme d'ingénieurs", "commerce": "Diplôme visé niveau bac + 5 grade master",
              "master": "Master LMD", "licence": "Licence générale"}

# v14 3.1: the three SIES workbooks, sheet « Graphique 1 », read by their exact labels (format only: accents, spaces, case)
NOTES = {
    "sci": {"fichier": "ni-sies-2025-11-tableaux-et-graphiques-38270.xlsx", "note": "2025-11",
            "colonnes": {"MPSI": "MPSI", "PCSI": "PCSI", "PTSI": "PTSI", "BCPST": "BCPST", "TSI1": "TSI", "TB1": "TB", "TPC1": "TPC"},
            "lignes": {"ens": "inconnu", "formation veterinaire": "inconnu",
                       "formation ingenieur dans l'une des 23 ecoles d'ingenieurs les plus selectives": "ingenieur",
                       "formation ingenieur dans une autre ecole": "ingenieur", "master": "master", "licence": "licence",
                       "autres formations": "inconnu", "sortants et assimiles": "inconnu"}},
    "eco": {"fichier": "ni-sies-2025-14-tableaux-et-graphiques--38792.xlsx", "note": "2025-14",
            "colonnes": {"ECE": "ECE", "ECS": "ECS", "ECT": "ECT", "D1": "D1", "D2": "D2"},
            "lignes": {"ecoles du top 12": "commerce", "autres ecoles de commerce": "commerce", "autres iep": "inconnu",
                       "autres ecoles d'ingenieurs": "ingenieur", "magistere": "master", "universite (master)": "master",
                       "universite (licence)": "licence", "autres formations": "inconnu", "sortants": "inconnu"}},
    "litt": {"fichier": "ni-sies-2025-10-tableaux-et-graphiques--38048.xlsx", "note": "2025-10",
             "colonnes": {"A/L": "A/L", "B/L": "B/L", "Chartes": "Chartes"},
             "lignes": {"universite": "universite", "iep": "inconnu", "ecole de commerce": "commerce", "ens et enc": "inconnu",
                        "ecole d'art et d'architecture": "inconnu", "ecole d'ingenieur": "ingenieur", "autres": "inconnu",
                        "sortants": "inconnu"}},
}
# v14 3.2: Parcoursup title (fil_lib_voe_acc, folded, first match) -> (track, rule); a proxy is said on the page
VOIES = (("mp2i", "MPSI", "proxy_mpsi"), ("mpsi", "MPSI", "voie"), ("pcsi", "PCSI", "voie"), ("ptsi", "PTSI", "voie"),
         ("bcpst", "BCPST", "voie"), ("tsi", "TSI", "voie"), ("tb", "TB", "voie"), ("tpc", "TPC", "voie"),
         ("ecg - mathematiques appliquees", "ECE", "proxy_ece"), ("ecg - mathematiques approfondies", "ECS", "proxy_ecs"),
         ("ect", "ECT", "voie"), ("ens rennes d1", "D1", "voie"), ("ens cachan d2", "D2", "voie"),
         ("lettres", "A/L", "voie"), ("b/l", "B/L", "voie"), ("ecole nationale des chartes", "Chartes", "voie"))
# v14 4: the INJEP workbook
INJEP = {"fichier": "Donnees-BPJEPS-2025.xlsx", "specialites": ("Animation", "Sport"),
         "stables": ("Indépendant", "CDI ou assimilés"), "autres": "Autres"}
BPJEPS = (("specialite educateur sportif", "Sport"), ("specialite animateur", "Animation"))
BPJEPS_TYPE = "formations aux metiers du sport"


def fold(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).replace("’", "'")
    return " ".join("".join(ch for ch in s if not unicodedata.combining(ch)).lower().split())


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


# ------------------------------------------------------------------------------------------------------------ sources
def read_note(path: Path, spec: dict) -> dict:
    """{track: {row label: share or None}} or {"erreur": why}. Every expected label once, nothing else in the block."""
    import openpyxl
    if not path.exists():
        return {"erreur": "fichier absent"}
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True)["Graphique 1"]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    cols = set(spec["colonnes"])
    head = next((i for i, r in enumerate(rows) if cols <= {str(v).strip() for v in r if v is not None}), None)
    if head is None:
        return {"erreur": "colonnes introuvables"}
    pos = {str(v).strip(): j for j, v in enumerate(rows[head]) if v is not None and str(v).strip() in cols}
    seen: dict = {}
    for r in rows[head + 1:]:
        if not any(v not in (None, "") for v in r):
            break
        lab = fold(r[0])
        if lab not in spec["lignes"] or lab in seen:
            return {"erreur": f"ligne inattendue : {r[0]!r}"}
        seen[lab] = r
    if set(seen) != set(spec["lignes"]):
        return {"erreur": f"lignes manquantes : {sorted(set(spec['lignes']) - set(seen))}"}
    out = {}
    for col, track in spec["colonnes"].items():
        out[track] = {lab: _num(seen[lab][pos[col]]) for lab in spec["lignes"]}
    return out


def read_injep(path: Path) -> dict:
    """{specialty: {emploi, stables, autres}} or {"erreur": why} (sheets I4_1 and I4_6, the « Ensemble » block)."""
    import openpyxl
    if not path.exists():
        return {"erreur": "fichier absent"}
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    r1 = [list(r) for r in wb["I4_1"].iter_rows(values_only=True)]
    h = next((i for i, r in enumerate(r1) if [str(v).strip() for v in r[:3] if v] == ["Animation", "Sport", "Animation et Sport"]),
             None)
    if h is None:
        return {"erreur": "I4_1 : en-tête introuvable"}
    emploi = {s: _num(r1[h + 1][j]) for j, s in enumerate(("Animation", "Sport"))}
    r6 = [list(r) for r in wb["I4_6"].iter_rows(values_only=True)]
    hh = next((i for i, r in enumerate(r6) if [str(v).strip() for v in r[3:6] if v] == ["Animation", "Sport", "Animation et Sport"]),
              None)
    start = next((i for i, r in enumerate(r6) if len(r) > 1 and str(r[1] or "").strip() == "Ensemble"), None)
    if hh is None or start is None:
        return {"erreur": "I4_6 : bloc « Ensemble » introuvable"}
    bloc = {}
    for r in r6[start:start + 6]:
        lab = str(r[2] or "").strip()
        bloc[lab] = {s: _num(r[3 + j]) for j, s in enumerate(("Animation", "Sport"))}
    need = set(INJEP["stables"]) | {INJEP["autres"], "Ensemble", "CDD, interim"}
    if not need <= set(bloc):
        return {"erreur": "I4_6 : lignes manquantes"}
    out = {}
    for s in INJEP["specialites"]:
        tot = bloc["Ensemble"][s]
        if emploi[s] is None or tot is None or abs(tot - 100) > 0.5:
            return {"erreur": f"I4_6 : {s} ne somme pas à 100"}
        out[s] = {"emploi": round(emploi[s], 3), "stables": round(sum(bloc[k][s] for k in INJEP["stables"]), 3),
                  "autres": round(bloc[INJEP["autres"]][s], 3)}
    return out


def read_sources(folder: Path) -> dict:
    notes = {k: read_note(folder / v["fichier"], v) for k, v in NOTES.items()}
    return {"notes": notes, "injep": read_injep(folder / INJEP["fichier"])}


# ------------------------------------------------------------------------------------------------------------ figures
def destinations(ins: list[dict]) -> dict:
    """v14 3.3: the national InserSup E1 of each destination diploma, the LATEST one-year class publishing it at 30 months."""
    from .robustesse_socle import e1_at, years
    out = {}
    for k, t in DEST_TYPES.items():
        nat = [r for r in ins if r.get("pid") == "all" and r.get("diplome") == "all" and r.get("type") == t
               and len(years(r.get("promo"))) == 1 and e1_at(r, H_DEST) is not None]
        nat.sort(key=lambda r: years(r["promo"])[0])
        out[k] = {"type": t, "promo": nat[-1]["promo"], "e1": round(e1_at(nat[-1], H_DEST), 4)} if nat else None
    return out


def track_interval(parts: dict, lignes: dict, dest: dict) -> dict | None:
    """v14 3.4: [low, high] of one track; None when a destination's national figure is missing."""
    printed = sum(v for v in parts.values() if v is not None)
    scale = 100.0 / printed if printed > 100 else 1.0
    lo = hi = known = 0.0
    for lab, cat in lignes.items():
        s = parts.get(lab)
        if s is None or cat == "inconnu":
            continue
        s *= scale
        if cat == "universite":
            if not dest.get("licence") or not dest.get("master"):
                return None
            a, b = dest["licence"]["e1"], dest["master"]["e1"]
            lo += s * min(a, b)
            hi += s * max(a, b)
        else:
            if not dest.get(cat):
                return None
            lo += s * dest[cat]["e1"]
            hi += s * dest[cat]["e1"]
        known += s
    inconnu = max(0.0, 100.0 - known)
    lo, hi = lo / 100, (hi + inconnu * 100) / 100
    return {"bas": round(lo, 2), "haut": round(hi, 2), "demi_largeur": round((hi - lo) / 2, 2), "inconnu": round(inconnu, 2),
            "accepte": (hi - lo) / 2 <= E_DEMI_MAX}


def bpjeps_interval(row: dict) -> dict:
    """v14 4: low = employment x (permanent + self-employed); high adds « autres »."""
    lo = row["emploi"] * row["stables"] / 100
    hi = row["emploi"] * (row["stables"] + row["autres"]) / 100
    return {"bas": round(lo, 2), "haut": round(hi, 2), "demi_largeur": round((hi - lo) / 2, 2), "accepte": (hi - lo) / 2 <= E_DEMI_MAX}


def track_of(f: dict) -> tuple[str, str] | None:
    if f.get("fili") != "CPGE":
        return None
    t = fold(f.get("titre"))
    for pre, track, rule in VOIES:
        if t == pre or t.startswith(pre + " ") or t.startswith(pre + "-"):
            return track, rule
    return None


def bpjeps_of(f: dict) -> str | None:
    """v14 4.2: the map's type « Formations aux métiers du sport » and a BPJEPS specialty title (a DEJEPS is « Perfectionnement
    sportif »: never read)."""
    if fold(f.get("type")) != BPJEPS_TYPE:
        return None
    t = fold(f.get("titre"))
    for pre, spe in BPJEPS:
        if t.startswith(pre):
            return spe
    return None


# ------------------------------------------------------------------------------------------------------------ ladder
def compute(forms: dict, ins: list[dict], v13: dict, src: dict) -> tuple[dict, dict]:
    """forms: version 12's inputs; v13: version 13's stored detail (« formations »); src: read_sources()."""
    dest = destinations(ins)
    voies, erreurs = {}, {}
    for k, spec in NOTES.items():
        n = src["notes"].get(k) or {"erreur": "non lu"}
        if "erreur" in n:
            erreurs[spec["note"]] = n["erreur"]
            continue
        for track, parts in n.items():
            iv = track_interval(parts, spec["lignes"], dest)
            voies[track] = {"note": spec["note"], "parts": parts, **(iv or {"accepte": False, "raison": "destination_sans_chiffre"})}
    inj = src.get("injep") or {"erreur": "non lu"}
    bp = {}
    if "erreur" in inj:
        erreurs["IDJEPS 2025"] = inj["erreur"]
    else:
        bp = {s: {**r, **bpjeps_interval(r)} for s, r in inj.items()}
    base = (v13 or {}).get("formations") or {}
    out = {}
    for c in sorted(forms):
        f = forms[c]
        o = dict(base.get(c) or {"niveau": None, "raison": "v13_absente"})
        if o.get("niveau") in ("A", "B", "C"):
            out[c] = o
            continue
        tr, spe = track_of(f), bpjeps_of(f)
        if tr and tr[0] in voies:
            v = voies[tr[0]]
            if v.get("accepte"):
                out[c] = {"niveau": "E", "source": "cpge", "voie": tr[0], "regle": tr[1], "note": v["note"],
                          "e1": round((v["bas"] + v["haut"]) / 2, 2), "bas": v["bas"], "haut": v["haut"], "confiance": CONFIANCE_E}
                continue
            o["e_refuse"] = {"voie": tr[0], "regle": tr[1], "demi_largeur": v.get("demi_largeur")}
        elif spe and spe in bp:
            v = bp[spe]
            if v["accepte"]:
                out[c] = {"niveau": "E", "source": "bpjeps", "specialite": spe, "e1": round((v["bas"] + v["haut"]) / 2, 2),
                          "bas": v["bas"], "haut": v["haut"], "confiance": CONFIANCE_E}
                continue
        out[c] = o
    res = {"version": VERSION, "destinations": dest, "voies": voies, "bpjeps": bp, "erreurs": erreurs,
           "couverture": coverage(forms, out),
           "passages": {"cpge": sum(1 for o in out.values() if o.get("source") == "cpge"),
                        "bpjeps": sum(1 for o in out.values() if o.get("source") == "bpjeps"),
                        "admis": int(sum(forms[c].get("admis") or 0 for c, o in out.items() if o.get("niveau") == "E"))}}
    return res, {"formations": out}


def coverage(forms: dict, out: dict) -> dict:
    """Version 12's report (section 7) with the level E."""
    def share(keep):
        tot = 0.0
        lv = {k: 0.0 for k in (*NIVEAUX, "sans")}
        for c, f in forms.items():
            if not keep(f):
                continue
            a = f.get("admis") or 0
            tot += a
            lv[out[c].get("niveau") or "sans"] += a
        return {"admis": int(tot), **{k: (round(v / tot, 4) if tot else None) for k, v in lv.items()},
                "total": round(sum(v for k, v in lv.items() if k != "sans") / tot, 4) if tot else None}
    fil: dict = {}
    for c, f in forms.items():
        g = fil.setdefault(f["fili"], {"formations": 0, **{k: 0 for k in (*NIVEAUX, "sans")}})
        g["formations"] += 1
        g[out[c].get("niveau") or "sans"] += 1
    return {"toutes": share(lambda f: True), "hors_cpge": share(lambda f: f["fili"] != "CPGE"),
            "par_filiere": dict(sorted(fil.items()))}


# ------------------------------------------------------------------------------------------------------------ storage
KEY = f"v14_{VERSION}"


def build(con, textes: Path | None, socle_inp: dict | None, socle_detail: dict | None) -> dict:
    """r14_echelle (page figures) and r14_detail (zlib JSON) beside the warehouse; version 13's ladder read as stored."""
    import zlib
    from . import robustesse_echelle13 as E13
    from .robustesse_t1 import EPOQUE
    inp = E12.inputs(con, socle_inp or {}, socle_detail or {})
    v13 = E13.detail(con)
    if inp is None or not v13:
        res, det = {"version": VERSION, "absent": True}, {}
    else:
        res, det = compute(inp["forms"], inp["ins"], v13, read_sources(EPOQUE))
        res["campagne"] = inp.get("campagne")
    blob = json.dumps(res, ensure_ascii=False, sort_keys=True)
    packed = zlib.compress(json.dumps(det, ensure_ascii=False, sort_keys=True).encode(), 9)

    def write(c, pfx):
        c.execute(f"CREATE OR REPLACE TABLE {pfx}r14_echelle (cle VARCHAR, data VARCHAR)")
        c.execute(f"INSERT INTO {pfx}r14_echelle VALUES (?, ?)", [KEY, blob])
        c.execute(f"CREATE OR REPLACE TABLE {pfx}r14_detail (cle VARCHAR, data BLOB)")
        c.execute(f"INSERT INTO {pfx}r14_detail VALUES (?, ?)", [KEY, packed])

    if textes is not None and Path(textes).exists():
        import duckdb
        from . import rapports as RP
        for t in ("r14_echelle", "r14_detail"):
            con.execute(f"DROP TABLE IF EXISTS core.{t}")
        RP._texts_con.cache_clear()
        tc = duckdb.connect(str(textes))
        try:
            write(tc, "")
            tc.execute("CHECKPOINT")
        finally:
            tc.close()
    else:
        write(con, "core.")
    return {"v14": not res.get("absent")}


def _read(table: str, con=None):
    import os
    try:
        if con is None:
            from . import config
            from . import rapports as RP
            f = RP.textes_path(Path(os.environ.get("SUPTRACKER_DB", config.DB_PATH)))
            if not f.exists():
                return None
            c, p = RP._texts_con(str(f), f.stat().st_mtime_ns).cursor(), ""
        else:
            from . import robustesse as RJ
            c, p = RJ._src(con)
            if c is None:
                return None
        row = c.execute(f"SELECT data FROM {p}{table} WHERE cle = ?", [KEY]).fetchone()
    except Exception:  # noqa: BLE001
        return None
    return row[0] if row else None


def stored(con=None) -> dict | None:
    d = _read("r14_echelle", con)
    return json.loads(d) if d else None


def detail(con=None) -> dict | None:
    import zlib
    d = _read("r14_detail", con)
    return json.loads(zlib.decompress(d)) if d else None
