"""Pre-registration v50: the gate judged on the public data available today, kept open, with a confidence index.

    python scripts/porte_v50_calcul.py      # writes docs/robustesse/porte-v50.json ONCE

Refused unless v50 is published with its digest and no v50 result exists yet. It first (v50 section 6):
  1. recomputes the profiles with v16's windows and must find the PUBLISHED profiles exactly, else it stops and writes nothing;
  2. checks that the warehouse is the one the published v26 classes were built on (same input digest), else it stops.
Then it builds the v50 profiles (every promotion published from 2019, the salary threshold unchanged), the classes A and B
(2,000 draws, v16), the T3 of the day (v46's reading, 5,000 perturbations, seed 2028) with each formation's stability, the gate
(coverage and T4 as v16, never closed by T3; A if A passes v46's rule, else B) and the confidence indices (v50 4.2, 4.3).
The result is written once, whatever it says; its SHA-256 then goes into `robustesse_v16.EMPREINTE_PORTE_V50` in its own commit.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402

from suptracker import config  # noqa: E402
from suptracker import methode_robustesse as M  # noqa: E402
from suptracker import robustesse_v16 as V  # noqa: E402

SRC = config.DATA_DIR / "sources"


def _publie() -> str | None:
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    if publies.get("50") != hashlib.sha256((ROOT / V.DOC50).read_bytes()).hexdigest():
        return None
    return publies["50"]


def resume(rows_: dict, t3: dict, porte: dict) -> dict:
    """Per formation, compact (the file ships in the Vercel function, TP7): the class read under A and B, then its stability and
    two-apart share under the classement kept, and its confidence index (v50 4.3)."""
    k = porte["classement"]
    pf = t3["par_formation"][k]
    out = {}
    for cod, x in sorted(rows_.items()):
        if not x.get("classe"):
            continue
        st, dx = pf.get(cod, (None, None))
        conf = V.confiance_formation_v50(st, dx, porte["confiance"]) if st is not None else None
        out[cod] = ["".join(map(str, x["classe"])), "".join(map(str, x["classeB"])), st, dx, conf]
    return out


def main() -> int:
    t0 = time.time()
    empreinte = _publie()
    if not empreinte:
        print("Pre-registration v50 is not published with its digest: nothing is computed.")
        return 1
    out_path = ROOT / V.PORTE_V50_JSON
    if out_path.exists():
        print("The v50 result is already published: never recomputed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    publie = json.loads((ROOT / V.CLASSES_JSON).read_text())
    if V.inputs_digest(con, SRC) != publie.get("entrees"):
        print("The published classes were not built on the current inputs: nothing is computed (v50 6.2).")
        return 1
    r = V.rows(con)
    ann = V.ipc(SRC)["annuel"]
    inp = V.socle_inputs(con, SRC)
    mw = V.master_weights(con)
    prof16 = json.loads((ROOT / V.PROFILS_JSON).read_text())
    # v50 6.1: the published profiles were written on 11 December 2026 with the MonMaster session then latest (2025); the code
    # must find them exactly with that session's weights. The v50 profiles and the laws read today's latest session.
    again = V.profils(r, inp, ann, V.master_weights(con, V.SESSION_PROFILS_V19))
    if again["profils"] != prof16["profils"] or again["bts"] != prof16["bts"]:
        print("The published profiles are not reproduced: nothing is written (v50 6.1).")
        return 1
    fen = V.fenetres_v50(r)
    prof = V.profils(r, inp, ann, mw, fenetres=fen)
    print("profiles v50", json.dumps({h: p["e1"] for h, p in prof["profils"].items()}), prof["bts"]["e1"], flush=True)
    seuils = {(k.split("|")[0], int(k.split("|")[1])): v for k, v in prof16["seuils_salaire"].items()}
    if prof["seuils_salaire"] != prof16["seuils_salaire"]:
        print("The salary threshold moved: stopped (v50 2 keeps it).")
        return 1
    models = V.build_models(con, SRC)
    from suptracker import robustesse_echelle14 as E14
    from suptracker import robustesse_socle as S
    adoption = V.adoption_salaire(models["cells_sal"], models["salaire"]["lam"])
    laws = V.formation_laws(models["inp"], r, models, seuils, ann, mw, (E14.detail(con) or {}).get("formations", {}),
                            loi_salaire=adoption["loi"])
    sd = V.fill_salaries(laws)
    rows_ = V.summarise(laws, prof, sd)
    print("classes", json.dumps(V.counts(rows_)), json.dumps(V.counts(rows_, cle="classeB")), round(time.time() - t0), flush=True)
    t3 = V.t3(laws, prof, sd, V.reference_change(), graine=V.GRAINE_V50,
              statut="du jour, sur des données déjà vues", par_formation=True)
    res_t4 = json.loads((ROOT / V.RESULTAT_JSON).read_text()) if (ROOT / V.RESULTAT_JSON).exists() else None
    cov = ((S.stored(con) or {}).get("couverture") or {}).get("couverture")
    porte = V.porte_v50(cov, res_t4, t3)
    par = resume(rows_, t3, porte)
    repartition = {n: sum(1 for v in par.values() if v[4] == n) for n in V.NIVEAUX_CONF_V50}
    from suptracker import passerelles as PA
    res = {"preenregistrement": {"version": "50", "empreinte": empreinte}, "entrees": publie["entrees"],
           "session_monmaster": {"profils_publies": V.SESSION_PROFILS_V19, "calcul": PA.latest_session(con)},
           "fenetres": {"e1": {str(h): list(v) for h, v in fen["e1"].items()}, "bts": list(fen["bts"])},
           "profils": prof["profils"], "bts": prof["bts"], "seuils_salaire": prof["seuils_salaire"],
           "comptes": V.counts(rows_), "comptes_B": V.counts(rows_, cle="classeB"),
           "t3": {k: v for k, v in t3.items() if k != "par_formation"}, "porte": porte,
           "confiance_formations": repartition, "formations": par,
           "colonnes": ["classe A", "classe B", "stabilité (classement retenu)", "deux classes d'écart", "confiance"]}
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=float) + "\n"
    out_path.write_text(body)
    print(json.dumps({"lecture": t3["lecture"], "B": t3["B"]["lecture"], "porte": porte, "confiance": repartition},
                     ensure_ascii=False, default=float))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest(), "bytes", len(body), "seconds", round(time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
