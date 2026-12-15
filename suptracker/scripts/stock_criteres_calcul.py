"""The stock judged against two simple methods and on its drift (pre-registration v45): computed ONCE and written.

    python scripts/stock_criteres_calcul.py                  # writes docs/robustesse/stock-criteres-v45.json (exploratory)
    python scripts/stock_criteres_calcul.py --confirmatoire  # writes the confirmatory judgement, once the Dares has a year after 2024

Refused unless v45 is published with its digest, the Tableau B file has its frozen digest and no reading is published yet. It
first redoes v39's reading and must find its published shares and both references exactly, else it stops and writes nothing (v45
section 6). The result is published once, whatever it says; its SHA-256 then goes into
`robustesse_demande_offre.EMPREINTE_STOCK_CRITERES` in its own commit. The confirmatory mode writes nothing while the Dares series
ends in 2024 (v45 section 5).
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
from suptracker import robustesse_t1 as T  # noqa: E402

V45 = "docs/robustesse/preenregistrement-v45.md"
ANNEE_LOIN = 2100        # the confirmatory reading takes every year the Dares file holds


def _publie() -> str | None:
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    if publies.get("45") != hashlib.sha256((ROOT / V45).read_bytes()).hexdigest():
        return None
    return publies["45"]


def main(argv: list[str]) -> int:
    empreinte = _publie()
    if not empreinte:
        print("Pre-registration v45 is not published with its digest: nothing is computed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    fams = D.familles(con)
    if "--confirmatoire" in argv:
        if D.STOCK_CONFIRMATOIRE.exists():
            print("The confirmatory judgement is already published: not recomputed.")
            return 1
        if not D.stored_stock_criteres():
            print("The exploratory reading is not published: nothing is computed.")
            return 1
        res = D.confirmatoire_v45(fams, D.emploi_familles(fams, annee_max=ANNEE_LOIN))
        if res is None:
            print("The Dares series still ends in 2024: nothing is written (v45 section 5).")
            return 1
        res["preenregistrement"] = {"version": "45", "empreinte": empreinte}
        body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
        D.STOCK_CONFIRMATOIRE.write_text(body)
        print(json.dumps({"annee": res["annee"], "regles": res["regles"], "reussi": res["reussi"]}, ensure_ascii=False))
        print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
        return 0
    if hashlib.sha256(T.M2022_CSV.read_bytes()).hexdigest() != D.EMPREINTE_TABLEAU_B:
        print("Tableau B is not the frozen file: nothing is computed.")
        return 1
    if D.STOCK_CRITERES.exists():
        print("The reading is already published: not recomputed.")
        return 1
    v39 = (D.stored() or {}).get("criteres", {}).get("stock")
    if not v39 or not D.stored_stock_lisse() or not D.stored_stock_m2022():
        print("v39's, v43's or v44's reading is not published: nothing is computed.")
        return 1
    emp = D.emploi_familles(fams)
    brut = json.loads(json.dumps(D.reconstitue_stock(fams, emp)))
    if brut["parts"] != v39["parts"] or brut["reperes"] != v39["reperes"]:
        print("The v39 reading is not reproduced: nothing is written.")
        return 1
    res = D.criteres_v45(fams, emp, T.metiers2022())
    pf = json.loads(json.dumps(res["module"]["parts_familles"]))
    if pf["module"] != v39["parts"] or pf["P"] != v39["reperes"]["emploi_initial"] or pf["T"] != v39["reperes"]["tendance_passee"]:
        print("v45's trajectories do not give v39's published shares: nothing is written.")
        return 1
    res["preenregistrement"] = {"version": "45", "empreinte": empreinte}
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    D.STOCK_CRITERES.write_text(body)
    m = res["module"]
    print(json.dumps({"regles": m["regles"], "R_P": m["R_P"], "R_T": m["R_T"], "m_fin": m["m_fin"], "pente": m["pente"],
                      "intervalles": m["intervalles"], "scores": m["scores"]}, ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
