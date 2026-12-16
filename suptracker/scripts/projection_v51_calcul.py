"""Pre-registration v51: the 2035 projection, computed ONCE (owner 2026-12-16: « Fige le 51 et calcule »).

Checks first (v51 9): the warehouse pin, porte-v50.json's digest and open gate, demande-offre-resultat.json and pont-v47.json
digests, the prior checks with v39's values equal to the published ones, the same checks with the v47 values, the formations
summary. Then the projection, the sensitivities and the Sobol indices; writes `docs/robustesse/demande-offre-projection.json`
and `docs/robustesse/demande-offre-projection-formations.json`. Refuses when either file exists: never re-run. The digests are
set in `robustesse_projection` in their own commit.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb                                            # noqa: E402

from suptracker import config                            # noqa: E402
from suptracker import robustesse_projection as P        # noqa: E402


def main() -> int:
    for p in (P.PROJECTION, P.PROJECTION_FORMATIONS):
        if p.exists():
            print(f"refus : {p.name} existe déjà ; la version 51 ne refait pas la projection")
            return 2
    t0 = time.time()
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    try:
        fam, form = P.calcule(con, log=lambda m: print(f"[{time.time() - t0:7.0f} s] {m}", flush=True))
    except P.Refus as e:
        print(f"refus : {e}")
        return 3
    body = json.dumps(fam, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    P.PROJECTION.write_bytes(body + b"\n")
    if form:
        bf = json.dumps(form, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
        P.PROJECTION_FORMATIONS.write_bytes(bf + b"\n")
    for p in (P.PROJECTION, P.PROJECTION_FORMATIONS):
        if p.exists():
            print(p.name, hashlib.sha256(p.read_bytes()).hexdigest(), f"{p.stat().st_size / 1e6:.1f} Mo")
    print(f"fini en {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
