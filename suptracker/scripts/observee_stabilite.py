"""Pre-registration v48: test S1 on the real data, run ONCE into docs/robustesse/observee-stabilite.json (refused if it exists).

    python scripts/observee_stabilite.py
Then set `observee.EMPREINTE_RESULTAT` to the printed digest in its own commit.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    import duckdb
    from suptracker import config
    from suptracker import methode_robustesse as MR
    from suptracker import observee as O
    out = ROOT / O.RESULTAT
    if out.exists():
        raise SystemExit(f"{O.RESULTAT} exists: v48 is run once, never again")
    if not any(v == "48" for v, *_ in MR.PREENREGISTREMENT):
        raise SystemExit("pre-registration v48 is not registered")
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    res = O.run(con, ROOT / "data" / "sources")
    out.write_text(json.dumps(res, ensure_ascii=False, sort_keys=True, indent=0) + "\n")
    for g, v in res["groupes"].items():
        print(g, {k: v[k] for k in v if k != "non_testees"}, v["non_testees"])
    print("sha256", hashlib.sha256(out.read_bytes()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
