"""Backtest T1-p at the origin 2012 (pre-registration v8 section 4, v9): run the exploratory test once and write it.

    python scripts/t1o_essai.py         # writes docs/robustesse/t1o-2012-resultat.json

Refused while the minimum detectable effect is not published (`robustesse_t1o.EMPREINTE_EDM` unset or not the digest of
docs/robustesse/edm-t1o-2012.json) and once the result exists: it is published once, whatever it says.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse_t1o as O  # noqa: E402

EDM = ROOT / "docs" / "robustesse" / "edm-t1o-2012.json"
OUT = ROOT / "docs" / "robustesse" / "t1o-2012-resultat.json"


def main() -> int:
    if O.EMPREINTE_EDM is None or not EDM.exists() or hashlib.sha256(EDM.read_bytes()).hexdigest() != O.EMPREINTE_EDM:
        print("The minimum detectable effect of the origin 2012 is not published with its digest: the test is not run.")
        return 1
    if OUT.exists():
        print("The result of the origin 2012 is already published: not recomputed.")
        return 1
    edm = json.loads(EDM.read_text(encoding="utf-8"))
    res = O.essai()
    res["verdict"] = O.verdict(res, edm)
    res["edm_empreinte"] = O.EMPREINTE_EDM
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    OUT.write_text(body)
    h4 = res["h4"]
    print(json.dumps({"verdict": res["verdict"], "regle": h4["regle"],
                      "gains": {k: (c["gain"], c["gain_p5"]) for k, c in h4["concurrents"].items()},
                      "couverture": (h4["couverture_50"]["part"], h4["couverture_80"]["part"]),
                      "reunion": res.get("reunion_2012_2015")}, ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
