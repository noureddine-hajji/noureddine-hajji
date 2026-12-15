"""The combined stock of pre-registration v46 (section 2): computed ONCE and written.

    python scripts/stock_v46_calcul.py                  # writes docs/robustesse/stock-v46.json (exploratory)
    python scripts/stock_v46_calcul.py --confirmatoire  # writes the confirmatory judgement, once the Dares has a year after 2024

Refused unless v46 is published with its digest, v45's reading is published and no v46 reading exists yet. It first redoes v45's
reading of v39's reconstitution on the same draws and must find it exactly (scores, ratios, medians, slope, intervals, rules),
else it stops and writes nothing (v46 section 2.7). The result is published once, whatever it says; its SHA-256 then goes into
`robustesse_demande_offre.EMPREINTE_STOCK_V46` in its own commit.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402

from suptracker import config  # noqa: E402
from suptracker import methode_robustesse as M  # noqa: E402
from suptracker import robustesse_demande_offre as D  # noqa: E402

V46 = "docs/robustesse/preenregistrement-v46.md"
ANNEE_LOIN = 2100        # the confirmatory reading takes every year the Dares file holds
CLES = ("scores", "R_P", "R_T", "medianes", "m_fin", "pente", "intervalles", "regles", "reussi")


def _publie() -> str | None:
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    if publies.get("46") != hashlib.sha256((ROOT / V46).read_bytes()).hexdigest():
        return None
    return publies["46"]


def _ecrire(path: Path, res: dict) -> str:
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    path.write_text(body)
    return hashlib.sha256(body.encode()).hexdigest()


def main(argv: list[str]) -> int:
    empreinte = _publie()
    if not empreinte:
        print("Pre-registration v46 is not published with its digest: nothing is computed.")
        return 1
    v45 = D.stored_stock_criteres()
    if not v45:
        print("v45's reading is not published: nothing is computed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    fams = D.familles(con)
    if "--confirmatoire" in argv:
        if D.STOCK_V46_CONF.exists():
            print("The confirmatory judgement is already published: not recomputed.")
            return 1
        if not D.stored_stock_v46():
            print("The exploratory reading is not published: nothing is computed.")
            return 1
        res = D.confirmatoire_v46(fams, D.emploi_familles(fams, annee_max=ANNEE_LOIN))
        if res is None:
            print("The Dares series still ends in 2024: nothing is written (v46 section 2.5).")
            return 1
        res["preenregistrement"] = {"version": "46", "empreinte": empreinte}
        sha = _ecrire(D.STOCK_V46_CONF, res)
        print(json.dumps({"annee": res["annee"], "regles": res["regles"], "reussi": res["reussi"]}, ensure_ascii=False))
        print("SHA-256", sha)
        return 0
    if D.STOCK_V46.exists():
        print("The reading is already published: not recomputed.")
        return 1
    res = D.stock_v46(fams, D.emploi_familles(fams))
    redo = json.loads(json.dumps({k: res["version_39"][k] for k in CLES}))
    if redo != {k: v45["module"][k] for k in CLES}:
        print("v45's reading of v39 is not reproduced on the same draws: nothing is written.")
        return 1
    res["preenregistrement"] = {"version": "46", "empreinte": empreinte}
    sha = _ecrire(D.STOCK_V46, res)
    m = res["module"]
    print(json.dumps({"regles": m["regles"], "R_P": m["R_P"], "R_T": m["R_T"], "m_fin": m["m_fin"], "pente": m["pente"],
                      "intervalles": m["intervalles"], "scores": m["scores"],
                      "borne_A2_construction": res["borne_A2_construction"]}, ensure_ascii=False))
    print("SHA-256", sha)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
