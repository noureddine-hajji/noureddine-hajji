"""Test C of pre-registration v10: freeze the laws at the origin 2024 once (module and competitors, h = 1..4, BMO 2024 and the
2025 / 2026 sensitivity).

    python scripts/t1r_previsions.py    # writes docs/robustesse/t1r-c-previsions-2024.json and prints its SHA-256

No year after 2024 is read. The printed digest then goes into `robustesse_t1r.EMPREINTE_PREVISIONS_C` (a separate commit). Never
re-run after that: the file is the forecast that the later years judge.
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
    if R.EMPREINTE_PREVISIONS_C is not None or R.PREVISIONS_C.exists():
        print("The forecasts of test C are already frozen: not recomputed.")
        return 1
    res = R.previsions_c()
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    R.PREVISIONS_C.write_text(body)
    g = res["jeux"][f"bmo{R.ORIGINE_C}"]["module"]
    print(json.dumps({"theta": g["theta"], "sigma": g["sigma"], "tau": g["tau"], "familles": len(res["familles"])}))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
