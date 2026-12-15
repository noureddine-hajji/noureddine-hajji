"""Pre-registration v49: a licence's estimate on its leavers alone, run ONCE into docs/robustesse/licence-sortants-v49.json
(refused if it exists).

    python scripts/licence_sortants_calcul.py
Then set `observee.EMPREINTE_LICENCE` to the printed digest in its own commit.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    import duckdb
    from suptracker import config
    from suptracker import methode_robustesse as MR
    from suptracker import observee as O
    out = ROOT / O.LICENCE
    if out.exists():
        raise SystemExit(f"{O.LICENCE} exists: v49 is run once, never again")
    if not any(v == "49" for v, *_ in MR.PREENREGISTREMENT):
        raise SystemExit("pre-registration v49 is not registered")
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    res = O.run_licence(con, ROOT / "data" / "sources")
    out.write_text(json.dumps(res, ensure_ascii=False, sort_keys=True, indent=0) + "\n")
    print("unites", res["unites"], "test", res["test"], "regle", res["regle"], "cibles", res["cibles"])
    print("niveaux", Counter(str(v.get("niveau")) for v in res["formations"].values()))
    print("sha256", hashlib.sha256(out.read_bytes()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
