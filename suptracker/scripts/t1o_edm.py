"""Backtest T1-p at the origin 2012 (pre-registration v8 section 4, v9): compute the minimum detectable effect once and write it.

    python scripts/t1o_edm.py           # writes docs/robustesse/edm-t1o-2012.json and prints its SHA-256

Only years 2004-2012 are read. The printed digest then goes into `robustesse_t1o.EMPREINTE_EDM` (a separate commit), which alone
lets scripts/t1o_essai.py run the test. Never re-run after that commit: the published file is the result.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse_t1o as O  # noqa: E402

OUT = ROOT / "docs" / "robustesse" / "edm-t1o-2012.json"


def main() -> int:
    if O.EMPREINTE_EDM is not None or OUT.exists():
        print("The minimum detectable effect of the origin 2012 is already published: not recomputed.")
        return 1
    t0 = time.time()

    def progres(r):
        if (r + 1) % 50 == 0:
            print(f"{r + 1}/{O.N_REP} repetitions, {time.time() - t0:.0f} s", flush=True)
    res = O.edm(progres=progres)
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    OUT.write_text(body)
    print(json.dumps({k: res[k] for k in ("edm", "non_concluant", "rho_domaine")}, ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
