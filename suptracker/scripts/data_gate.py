"""PR T2 (owner's answers to the red team of 2 Dec 2026): the gate of the daily data build. Before a new warehouse is committed
(.github/workflows/suptracker-data.yml), the red teams of what the daily harvests feed run on it in their real-data mode: the
jury reports (rapports), the fiches' grids (grilles) and the open days (jpo). Until now only the SIES identities and the persona
were checked there, the full suite running on Sundays and on pull requests only.

    python scripts/data_gate.py [--db data/suptracker.duckdb]

Exit 1 when one check fails: the job stops before its commit step, the site keeps the previous warehouse.
"""
from __future__ import annotations

import argparse
import importlib
import inspect
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

# (red team module, why it gates the daily build); each runs its whole real-data mode on the new warehouse
GATE = (
    ("redteam_rapports", "the jury reports harvested every day: identity, counts, verification against SIES"),
    ("redteam_grilles", "the fiches' evaluation grids read every day: weights, importances, whole-fiche rejection"),
    ("redteam_jpo", "the open days fetched every day: season, dates, sources"),
    ("redteam_carte_entiere", "the Parcoursup map: its newest session, whole (30 December 2026: 40,000 rows served out of 178,556)"),
)


def run_one(name: str, db: Path) -> list[dict]:
    mod = importlib.import_module(name)
    params = inspect.signature(mod.run).parameters
    kw = {"real": True}
    if "db" in params:
        kw["db"] = db
        return mod.run(**kw)
    return mod.run(db, **kw)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = ap.parse_args(argv)
    failed = []
    for name, why in GATE:
        t = time.perf_counter()
        try:
            res = run_one(name, a.db)
        except Exception as e:  # noqa: BLE001 - a red team that cannot run is a closed gate
            res = [{"check": f"{name} could not run", "ok": False, "detail": f"{type(e).__name__}: {e}"}]
        bad = [r for r in res if not r["ok"]]
        print(f"{name}: {len(res) - len(bad)}/{len(res)} checks passed in {time.perf_counter() - t:.0f} s ({why})")
        for r in bad:
            print(f"  FAIL {r['check']}\n       {str(r['detail'])[:600]}")
        failed += [(name, r["check"]) for r in bad]
    if failed:
        print(f"::error::data gate closed: {len(failed)} failed check(s); the warehouse is not published")
        return 1
    print("data gate open: every check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
