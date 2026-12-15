"""The public-service families' tension read in the DGAFP concours (pre-registration v42): computed ONCE and written.

    python scripts/tension_concours_calcul.py     # writes docs/robustesse/tension-concours.json

Refused unless v42 is published with its digest, the DGAFP zip and the corps table are the frozen ones, v40's levels are published
and no result exists yet. The result is published once, whatever it says; its SHA-256 then goes into
`robustesse_concours.EMPREINTE_RESULTAT` in its own commit.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import methode_robustesse as M  # noqa: E402
from suptracker import robustesse_concours as C  # noqa: E402
from suptracker import robustesse_demande_offre as D  # noqa: E402

V42 = "docs/robustesse/preenregistrement-v42.md"


def main() -> int:
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    if publies.get("42") != hashlib.sha256((ROOT / V42).read_bytes()).hexdigest():
        print("Pre-registration v42 is not published with its digest: nothing is computed.")
        return 1
    if C.RESULTAT.exists():
        print("The concours result is already published: not recomputed.")
        return 1
    t = D.stored_niveau()
    if not t or not t["publie"]:
        print("v40 published no level: nothing to calibrate on.")
        return 1
    src = C.lire_source(empreinte=C.EMPREINTE_SOURCE)
    res = C.calcule(C.table(), src, t["niveau"])
    res["preenregistrement"] = {"version": "42", "empreinte": publies["42"]}
    res["sources"] = {"rapport": {"fichier": str(C.SOURCE.relative_to(ROOT)), "empreinte": C.EMPREINTE_SOURCE},
                      "tableau": {"fichier": str(C.TABLE.relative_to(ROOT)), "empreinte": C.EMPREINTE_TABLE},
                      "niveaux_v40": {"fichier": str(D.NIVEAU.relative_to(ROOT)), "empreinte": D.EMPREINTE_NIVEAU}}
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    C.RESULTAT.write_text(body)
    cal = res["calage"]
    print(json.dumps({k: cal[k] for k in ("n", "spearman", "alpha", "beta", "r2", "ecart_type", "publie", "niveaux")},
                     ensure_ascii=False))
    print("retained", len(res["concours"]), "set aside", res["ecartes"])
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
