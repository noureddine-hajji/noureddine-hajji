"""Test B of pre-registration v10 (five rolling origins 2016-2020): run the exploratory test once and write it.

    python scripts/t1r_essai.py         # writes docs/robustesse/t1r-b-resultat.json

Refused while the minimum detectable effect is not published (`robustesse_t1r.EMPREINTE_EDM_B` unset or not the digest of
docs/robustesse/edm-t1r-b.json) and once the result exists: it is published once, whatever it says.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse_t1r as R  # noqa: E402


def main() -> int:
    if R.EMPREINTE_EDM_B is None or not R.EDM_B.exists() or hashlib.sha256(R.EDM_B.read_bytes()).hexdigest() != R.EMPREINTE_EDM_B:
        print("The minimum detectable effect of test B is not published with its digest: the test is not run.")
        return 1
    if R.RESULTAT_B.exists():
        print("The result of test B is already published: not recomputed.")
        return 1
    edm = json.loads(R.EDM_B.read_text(encoding="utf-8"))
    res = R.essai_b()
    res["verdict"] = R.verdict_b(res, edm)
    res["edm_empreinte"] = R.EMPREINTE_EDM_B
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    R.RESULTAT_B.write_text(body)
    r = res["reunies"]
    print(json.dumps({"verdict": res["verdict"], "regle": r["regle"],
                      "gains": {k: (c["gain"], c["gain_p5"]) for k, c in r["concurrents"].items()},
                      "couverture": (r["couverture_50"]["part"], r["couverture_80"]["part"]),
                      "sans_2020": {k: (c["gain"], c["gain_p5"]) for k, c in res["sans_2020"]["concurrents"].items()}},
                     ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
