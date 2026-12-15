"""The stock criterion read on the Dares employment smoothed over three years (pre-registration v43): computed ONCE and written.

    python scripts/stock_lisse_calcul.py     # writes docs/robustesse/stock-lisse-v43.json

Refused unless v43 is published with its digest and no smoothed reading is published yet. It first redoes v39's unsmoothed
reading and must find its published shares and references EXACTLY (same code, families and Dares series), else it stops and
writes nothing (v43 section 4). The result is published once, whatever it says; its SHA-256 then goes into
`robustesse_demande_offre.EMPREINTE_STOCK_LISSE` in its own commit.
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

V43 = "docs/robustesse/preenregistrement-v43.md"


def main() -> int:
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    if publies.get("43") != hashlib.sha256((ROOT / V43).read_bytes()).hexdigest():
        print("Pre-registration v43 is not published with its digest: nothing is computed.")
        return 1
    if D.STOCK_LISSE.exists():
        print("The smoothed reading is already published: not recomputed.")
        return 1
    v39 = (D.stored() or {}).get("criteres", {}).get("stock")
    if not v39:
        print("v39's stock criterion is not published: nothing is computed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    fams = D.familles(con)
    emp = D.emploi_familles(fams)
    brut = json.loads(json.dumps(D.reconstitue_stock(fams, emp)))
    if brut["parts"] != v39["parts"] or brut["reperes"] != v39["reperes"]:
        print("The unsmoothed reading does not reproduce v39's published one: nothing is written.")
        return 1
    res = D.stock_lisse(fams, emp)
    res["preenregistrement"] = {"version": "43", "empreinte": publies["43"]}
    res["version_39"] = {"parts": v39["parts"], "reproduite": True}
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    D.STOCK_LISSE.write_text(body)
    print(json.dumps({"parts": res["parts"], "reussi": res["reussi"], "reperes": res["reperes"],
                      "ecart_median_2024": res["ecart_median_2024"]}, ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
