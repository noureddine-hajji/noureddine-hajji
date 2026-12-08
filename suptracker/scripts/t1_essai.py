"""Backtest T1-p: open the employment after 2015 and run the test once (pre-registration v5, sections 5 and 7.2).

    python scripts/t1_essai.py          # writes docs/robustesse/t1p-resultat.json

Refused while the minimum detectable effect is not published (`robustesse_t1.EMPREINTE_EDM` unset or not the digest of
docs/robustesse/edm-t1p.json) and once the result exists: it is published once, whatever it says (réussi, raté, non concluant).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse_t1 as T  # noqa: E402
from suptracker import robustesse_t1p as P  # noqa: E402

EDM = ROOT / "docs" / "robustesse" / "edm-t1p.json"
OUT = ROOT / "docs" / "robustesse" / "t1p-resultat.json"


def main() -> int:
    if T.EMPREINTE_EDM is None or not EDM.exists() or hashlib.sha256(EDM.read_bytes()).hexdigest() != T.EMPREINTE_EDM:
        print("The minimum detectable effect is not published with its digest: the outcome stays shut.")
        return 1
    if OUT.exists():
        print("The result of T1-p is already published: not recomputed.")
        return 1
    edm = json.loads(EDM.read_text(encoding="utf-8"))
    res = P.essai()
    res["verdict"] = P.verdict(res, edm)
    res["edm_empreinte"] = T.EMPREINTE_EDM
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    OUT.write_text(body)
    h4 = res["horizons"]["4"]
    print(json.dumps({"verdict": res["verdict"], "regle_h4": res["regle_h4"],
                      "gains": {k: (c["gain"], c["gain_p5"]) for k, c in h4["concurrents"].items()},
                      "couverture": (h4["couverture_50"]["part"], h4["couverture_80"]["part"])}, ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
