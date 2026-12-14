"""Each family's 2025 tension level (pre-registration v40): computed ONCE and written.

    python scripts/tension_niveau_calcul.py     # writes docs/robustesse/tension-niveau.json

Refused unless v40 is published with its digest, the API file is the frozen one and no level is published yet. The result
is published once, whatever it says; its SHA-256 then goes into `robustesse_demande_offre.EMPREINTE_NIVEAU` in its own
commit. The modules 3.3 and 3.4 run of v39 is not redone (v40 section 4).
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

V40 = "docs/robustesse/preenregistrement-v40.md"


def main() -> int:
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    if publies.get("40") != hashlib.sha256((ROOT / V40).read_bytes()).hexdigest():
        print("Pre-registration v40 is not published with its digest: nothing is computed.")
        return 1
    if hashlib.sha256(D.TENSION_API.read_bytes()).hexdigest() != D.EMPREINTE_TENSION_API:
        print("The France Travail file is not the one v40 froze: nothing is computed.")
        return 1
    if D.NIVEAU.exists():
        print("The tension levels are already published: not recomputed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    res = D.niveaux_tension(con, D.familles(con))
    res["preenregistrement"] = {"version": "40", "empreinte": publies["40"]}
    res["source"] = {"fichier": str(D.TENSION_API.relative_to(ROOT)), "empreinte": D.EMPREINTE_TENSION_API}
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    D.NIVEAU.write_text(body)
    d = res["droite"]
    print(json.dumps({"droite": {k: d[k] for k in ("alpha", "beta", "r2", "spearman", "n", "n_publies")}, "publie": res["publie"],
                      "familles": len(res["niveau"]), "sans_code": res["sans_code"], "codes_lus": res["codes_lus"]},
                     ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
