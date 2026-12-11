"""Test T4 of pre-registration v15, retrospective (EXPLORATORY): run it ONCE and write the result.

    python scripts/t4_essai.py          # writes docs/robustesse/t4-resultat.json

Refused until the minimum detectable effect is published (`robustesse_t4.EMPREINTE_EDM` = the digest of edm-t4.json) and
when the result already exists: the published file is the result, never recomputed (v15 section 5).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402

from suptracker import config  # noqa: E402
from suptracker import robustesse_t4 as R  # noqa: E402


def main() -> int:
    out = ROOT / R.RESULTAT_JSON
    edm_file = ROOT / R.EDM_JSON
    if R.EMPREINTE_EDM is None or not edm_file.exists() or R.digest(edm_file) != R.EMPREINTE_EDM:
        print("The minimum detectable effect is not published with its digest: test refused.")
        return 1
    if out.exists():
        print("The retrospective T4 has already run: not recomputed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    cells = R.cells(con)
    res = R.essai(cells, json.loads(edm_file.read_text()), R.reference_links(con))
    out.write_text(json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1, default=float) + "\n")
    print(json.dumps({"verdict": res["verdict"], "annees": [{k: a[k] for k in ("annee", "C1", "C2", "in50", "in80", "reussie", "rangs")}
                                                            for a in res["annees"]]}, ensure_ascii=False, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
