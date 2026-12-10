"""Robustesse 2035, pre-registration v13 (owner, 2026-12-10: « oui, lance le pré-enregistrement 13 »), SHADOW ONLY: nothing a
student reads changes. A SECOND ladder beside version 12's (which stays computed and published as it is), chosen AFTER seeing
version 12's results, hence exploratory (`docs/robustesse/preenregistrement-v13.md`, SHA-256 on /robustesse). Only the method page
reads what this module stores (`r13_echelle`, `r13_detail` beside the warehouse).

What changes from version 12 (everything else is version 12's own code, imported):
  C  the test refuses a model too SURE only: coverage 80 % >= 0.72 and 50 % >= 0.42, no upper bound (v13 2);
     engineering and business schools are ONE family « ecoles » (discipline = the filière, establishment, region; v13 3).
  D  the Céreq figure minus δ = the median of the five Céreq - InserSup gaps; tested by leaving one pair out (r_k = gap_k - the
     median of the four others), 4 of 5 within 10 points, half-width = the largest |r_k| (at least 5 points; v13 4).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import robustesse_echelle as E12

VERSION = "rm13"
DOC = "docs/robustesse/preenregistrement-v13.md"
NIVEAUX = E12.NIVEAUX
CONFIANCE = E12.CONFIANCE

# v13 2
C_COUV80_MIN = 0.72
C_COUV50_MIN = 0.42
C_MIN_UNITES = E12.C_MIN_UNITES
# v13 3
C_FAMILLES = {"BTS": "bts", "BUT": "but", "Licence": "licence", "Licence_Las": "licence",
              "Ecole d'Ingénieur": "ecoles", "Ecole de Commerce": "ecoles"}
C_HORIZON_REF = {"bts": 12, "but": 18, "licence": 30, "ecoles": 30}
C_EFFETS = {"bts": ("discipline", "etab", "region"), "but": ("discipline", "etab", "region"),
            "licence": ("discipline", "etab", "region"), "ecoles": ("discipline", "etab", "region")}
FILI_ECOLES = ("Ecole d'Ingénieur", "Ecole de Commerce")
# v13 4 (version 12's thresholds, unchanged)
D_ECART_MAX = E12.D_ECART_MAX
D_PAIRES_OK = E12.D_PAIRES_OK
D_W_MIN = E12.D_W_MIN
CONFIRMATION = "en attente de Génération 2021 par diplôme"   # v13 4.4


# ------------------------------------------------------------------------------------------------------------ level C
def c_verdict(n: int, cov80: float | None, cov50: float | None, mae: float | None, mae_n: float | None) -> bool:
    """v13 2: >= 30 units, coverage 80 % >= 0.72, coverage 50 % >= 0.42 (no upper bound), no worse than the naive median."""
    if not n or None in (cov80, cov50, mae, mae_n):
        return False
    return bool(n >= C_MIN_UNITES and cov80 >= C_COUV80_MIN and cov50 >= C_COUV50_MIN and mae <= mae_n)


def c_test(units: list[dict], effets: tuple[str, ...]) -> dict:
    """Version 12's folds and measures (5.4), v13 2's verdict."""
    n = c80 = c50 = 0
    errs, naive = [], []
    for k in range(E12.C_PLIS):
        train = [u for u in units if E12.fold_of(u.get("etab")) != k]
        test = [u for u in units if E12.fold_of(u.get("etab")) == k]
        if not train or not test:
            continue
        m = E12.c_fit(train, effets)
        med = E12.median([u["e1"] for u in train])
        for u in test:
            p = E12.c_predict(m, u, u["h"])
            n += 1
            c80 += p["b80"][0] <= u["e1"] <= p["b80"][1]
            c50 += p["b50"][0] <= u["e1"] <= p["b50"][1]
            errs.append(abs(p["e1"] - u["e1"]))
            naive.append(abs(med - u["e1"]))
    cov80 = c80 / n if n else None
    cov50 = c50 / n if n else None
    mae = sum(errs) / n if n else None
    mae_n = sum(naive) / n if n else None
    r = (lambda x, d=4: None if x is None else round(x, d))  # noqa: E731
    return {"n": n, "couv80": r(cov80), "couv50": r(cov50), "eam": r(mae, 3), "eam_naive": r(mae_n, 3),
            "accepte": c_verdict(n, cov80, cov50, mae, mae_n)}


def ref_horizon(fam: str, units: list[dict]) -> int:
    hs = [u["h"] for u in units]
    if C_HORIZON_REF[fam] in hs:
        return C_HORIZON_REF[fam]
    return max(sorted(set(hs)), key=lambda x: (hs.count(x), -x))


def discipline(f: dict) -> str | None:
    """v13 3: a school's discipline is its filière; every other family keeps version 12's."""
    return f["fili"] if f["fili"] in FILI_ECOLES else f.get("discipline")


# ------------------------------------------------------------------------------------------------------------ level D
def d_test(ins: list[dict], cer: dict[int, float]) -> dict:
    """v13 4.2-4.3: version 12's five pairs; δ = their median gap; each pair left out against the median of the four others."""
    paires = E12.d_test(ins, cer)["paires"]
    gaps = [p["ecart"] for p in paires]
    if any(g is None for g in gaps) or len(gaps) != len(E12.D_PAIRES):
        return {"paires": paires, "delta": None, "dans_marge": 0, "accepte": False, "demi_largeur": None,
                "confirmation": CONFIRMATION}
    delta = E12.median(gaps)
    for i, p in enumerate(paires):
        others = gaps[:i] + gaps[i + 1:]
        p["delta_sans"] = round(E12.median(others), 3)
        p["residu"] = round(gaps[i] - p["delta_sans"], 3)
    res = [abs(p["residu"]) for p in paires]
    ok_n = sum(1 for r in res if r <= D_ECART_MAX)
    w = max(D_W_MIN, math.ceil(max(res)))
    return {"paires": paires, "delta": round(delta, 3), "dans_marge": ok_n, "accepte": ok_n >= D_PAIRES_OK, "demi_largeur": w,
            "confirmation": CONFIRMATION}


# ------------------------------------------------------------------------------------------------------------ ladder
def compute(inp: dict) -> tuple[dict, dict]:
    """Same inputs as version 12 (`robustesse_echelle.inputs`)."""
    forms, cells = inp["forms"], inp["cells"]
    out: dict = {}
    a_codes = {c for c in forms if (cells.get(c) or {}).get("e1") is not None}
    # B: version 12, unchanged
    but_units = [(c, cells[c]["e1"], cells[c].get("variante_tous_but")) for c in sorted(a_codes) if forms[c]["fili"] == "BUT"]
    t_b1 = E12.b_test(but_units)
    bts_a = sorted(c for c in a_codes if forms[c]["fili"] == "BTS")
    peers_all = [(forms[c]["cle"], cells[c]["e1"], forms[c].get("academie"), forms[c].get("region"), c) for c in bts_a]
    b2_units = []
    for c in bts_a:
        peers = [(k, e, a, r) for (k, e, a, r, cc) in peers_all if cc != c]
        v = E12._peers_value(forms[c], peers)
        b2_units.append((c, cells[c]["e1"], None if v is None else v[0]))
    t_b2 = E12.b_test(b2_units)
    peers_b = [(k, e, a, r) for (k, e, a, r, _) in peers_all]
    # C: v13 2-3
    fam_units: dict = {}
    for c in sorted(a_codes):
        fam = C_FAMILLES.get(forms[c]["fili"])
        if not fam:
            continue
        f = forms[c]
        fam_units.setdefault(fam, []).append({"code": c, "e1": cells[c]["e1"], "y": E12.logit(cells[c]["e1"]), "h": cells[c]["h"],
                                              "discipline": discipline(f), "etab": f.get("etab_cle"), "region": f.get("region")})
    t_c, models, hrefs = {}, {}, {}
    for fam in sorted(set(C_FAMILLES.values())):
        us = fam_units.get(fam) or []
        if len(us) < 2:
            t_c[fam] = {"n": 0, "accepte": False}
            continue
        t_c[fam] = c_test(us, C_EFFETS[fam])
        models[fam] = E12.c_fit(us, C_EFFETS[fam])
        hrefs[fam] = ref_horizon(fam, us)
    # D: v13 4
    cer = E12.cereq_e1(inp.get("cereq") or [])
    t_d = d_test(inp["ins"], cer)
    w, delta = t_d["demi_largeur"], t_d["delta"]
    for c in sorted(forms):
        f = forms[c]
        cell = cells.get(c) or {}
        if c in a_codes:
            out[c] = {"niveau": "A", "e1": round(cell["e1"], 2), "h": cell.get("h"), "confiance": E12.conf_a(cell.get("h"))}
            continue
        if f["fili"] == "BUT" and t_b1["accepte"] and cell.get("variante_tous_but") is not None:
            e = cell["variante_tous_but"]
            out[c] = {"niveau": "B", "regle": "B1", "e1": round(e, 2), "bas": E12._clip(e - t_b1["demi_largeur"]),
                      "haut": E12._clip(e + t_b1["demi_largeur"]), "confiance": CONFIANCE["B"]}
            continue
        if f["fili"] == "BTS" and t_b2["accepte"]:
            v = E12._peers_value(f, peers_b)
            if v is not None:
                out[c] = {"niveau": "B", "regle": "B2", "portee": v[1], "e1": round(v[0], 2),
                          "bas": E12._clip(v[0] - t_b2["demi_largeur"]), "haut": E12._clip(v[0] + t_b2["demi_largeur"]),
                          "confiance": CONFIANCE["B"]}
                continue
        fam = C_FAMILLES.get(f["fili"])
        if fam and fam in models and t_c[fam]["accepte"]:
            p = E12.c_predict(models[fam], {"discipline": discipline(f), "etab": f.get("etab_cle"), "region": f.get("region")},
                              hrefs[fam])
            out[c] = {"niveau": "C", "famille": fam, "e1": round(p["e1"], 2), "bas": round(p["b80"][0], 2),
                      "haut": round(p["b80"][1], 2), "h": p["h"], "confiance": CONFIANCE["C"]}
            continue
        gs, rule = E12.d_groups(f)
        vals = [cer.get(g) for g in gs]
        if t_d["accepte"] and all(v is not None for v in vals):
            corr = [E12._clip(v - delta) for v in vals]
            out[c] = {"niveau": "D", "groupes": list(gs), "regle": rule, "e1": corr[0] if len(gs) == 1 else None,
                      "bas": E12._clip(min(corr) - w), "haut": E12._clip(max(corr) + w), "confiance": CONFIANCE["D"]}
            continue
        out[c] = {"niveau": None, "raison": "d_refuse" if not t_d["accepte"] else "groupe_sans_chiffre", "groupes": list(gs)}
    res = {"version": VERSION, "campagne": inp.get("campagne"),
           "tests": {"B1": t_b1, "B2": t_b2, "C": t_c, "D": t_d},
           "couverture": E12.coverage(forms, out)}
    return res, {"formations": out}


# ------------------------------------------------------------------------------------------------------------ storage
KEY = f"v13_{VERSION}"


def build(con, textes: Path | None, socle_inp: dict | None, socle_detail: dict | None) -> dict:
    """r13_echelle (page figures) and r13_detail (zlib JSON) beside the warehouse, from version 12's own inputs."""
    import zlib
    inp = E12.inputs(con, socle_inp or {}, socle_detail or {})
    if inp is None:
        res, det = {"version": VERSION, "absent": True}, {}
    else:
        res, det = compute(inp)
    blob = json.dumps(res, ensure_ascii=False, sort_keys=True)
    packed = zlib.compress(json.dumps(det, ensure_ascii=False, sort_keys=True).encode(), 9)

    def write(c, pfx):
        c.execute(f"CREATE OR REPLACE TABLE {pfx}r13_echelle (cle VARCHAR, data VARCHAR)")
        c.execute(f"INSERT INTO {pfx}r13_echelle VALUES (?, ?)", [KEY, blob])
        c.execute(f"CREATE OR REPLACE TABLE {pfx}r13_detail (cle VARCHAR, data BLOB)")
        c.execute(f"INSERT INTO {pfx}r13_detail VALUES (?, ?)", [KEY, packed])

    if textes is not None and Path(textes).exists():
        import duckdb
        from . import rapports as RP
        for t in ("r13_echelle", "r13_detail"):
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
    return {"v13": not res.get("absent")}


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
    d = _read("r13_echelle", con)
    return json.loads(d) if d else None


def detail(con=None) -> dict | None:
    import zlib
    d = _read("r13_detail", con)
    return json.loads(zlib.decompress(d)) if d else None
