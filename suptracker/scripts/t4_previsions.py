"""Test T4 of pre-registration v15, confirmatory: freeze the laws of the next promotion ONCE.

    python scripts/t4_previsions.py     # writes docs/robustesse/t4-previsions-2025.json and prints its SHA-256

The laws of InserSup promotion 2025 and of the InserJeunes cumul 2024-2025 come from every cell published today (v15 section 6).
The printed digest then goes into `robustesse_t4.EMPREINTE_PREVISIONS` (a separate commit); the file is never rewritten and is
judged with seed 2028 when both sources publish that promotion.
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
    out = ROOT / R.PREVISIONS_JSON
    if R.EMPREINTE_PREVISIONS is not None or out.exists():
        print("The confirmatory forecasts are already frozen: not recomputed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    cells = R.cells(con)
    if any(c["t"] >= R.CONF[c["source"]] for c in cells):
        print("The warehouse already holds a target promotion: the forecast would not be a forecast. Refused.")
        return 1
    res = R.previsions(cells)
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    out.write_text(body)
    print(len(res["cellules"]), "cells")
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
