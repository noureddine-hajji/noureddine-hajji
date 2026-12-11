"""Test T4 of pre-registration v15: compute the minimum detectable effect once and write it.

    python scripts/t4_edm.py            # writes docs/robustesse/edm-t4.json and prints its SHA-256

The MDE is measured on the transition BEFORE the first retrospective year (InserSup promotion 2022 and the InserJeunes
cumul 2021-2022), with every cell published before it (v15 section 5). The printed digest then goes into
`robustesse_t4.EMPREINTE_EDM` (a separate commit), which alone lets scripts/t4_essai.py run the test. Never re-run after
that commit: the published file is the result.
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
from suptracker import robustesse_t4 as R  # noqa: E402


def main() -> int:
    out = ROOT / R.EDM_JSON
    if R.EMPREINTE_EDM is not None or out.exists():
        print("The minimum detectable effect of T4 is already published: not recomputed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    cells = [c for c in R.cells(con) if c["t"] < min(y[s] for y in R.RETRO for s in R.HORIZONS)]
    res = R.edm(cells)
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    out.write_text(body)
    print(json.dumps(res, ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
