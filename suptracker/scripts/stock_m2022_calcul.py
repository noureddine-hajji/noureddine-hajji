"""The stock criterion fed by « Les métiers en 2022 » (pre-registration v44): computed ONCE and written.

    python scripts/stock_m2022_calcul.py     # writes docs/robustesse/stock-m2022-v44.json

Refused unless v44 is published with its digest, the Tableau B file has its frozen digest and no reading is published yet. It
first redoes v39's reading and must find its published shares exactly, else it stops and writes nothing (v44 section 4). The
result is published once, whatever it says; its SHA-256 then goes into `robustesse_demande_offre.EMPREINTE_STOCK_M2022` in its
own commit.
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

V44 = "docs/robustesse/preenregistrement-v44.md"


def main() -> int:
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    if publies.get("44") != hashlib.sha256((ROOT / V44).read_bytes()).hexdigest():
        print("Pre-registration v44 is not published with its digest: nothing is computed.")
        return 1
    if hashlib.sha256(T.M2022_CSV.read_bytes()).hexdigest() != D.EMPREINTE_TABLEAU_B:
        print("Tableau B is not the frozen file: nothing is computed.")
        return 1
    if D.STOCK_M2022.exists():
        print("The reading is already published: not recomputed.")
        return 1
    v39 = (D.stored() or {}).get("criteres", {}).get("stock")
    v43 = D.stored_stock_lisse()
    if not v39 or not v43:
        print("v39's or v43's reading is not published: nothing is computed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    fams = D.familles(con)
    emp = D.emploi_familles(fams)
    brut = json.loads(json.dumps(D.reconstitue_stock(fams, emp)))
    if brut["parts"] != v39["parts"] or brut["reperes"] != v39["reperes"]:
        print("The v39 reading is not reproduced: nothing is written.")
        return 1
    res = D.stock_m2022(fams, emp, T.metiers2022())
    res["preenregistrement"] = {"version": "44", "empreinte": publies["44"]}
    res["precedentes"] = {"version_39": v39["parts"], "version_43": v43["parts"]}
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    D.STOCK_M2022.write_text(body)
    print(json.dumps({k: {"parts": v["parts"], "reussi": v["reussi"], "ecart_median_2024": v["ecart_median_2024"]}
                      for k, v in res["lectures"].items()}, ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
