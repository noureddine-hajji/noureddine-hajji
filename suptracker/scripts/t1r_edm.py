"""Test B of pre-registration v10 (five rolling origins 2016-2020): compute the minimum detectable effect once and write it.

    python scripts/t1r_edm.py           # writes docs/robustesse/edm-t1r-b.json and prints its SHA-256

The simulated trajectories start from the observed 2004 and their law is estimated on 2004-2015 only (v5 section 6). The printed
digest then goes into `robustesse_t1r.EMPREINTE_EDM_B` (a separate commit), which alone lets scripts/t1r_essai.py run test B.
Never re-run after that commit: the published file is the result.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from suptracker import robustesse_t1r as R  # noqa: E402


def main() -> int:
    if R.EMPREINTE_EDM_B is not None or R.EDM_B.exists():
        print("The minimum detectable effect of test B is already published: not recomputed.")
        return 1
    t0 = time.time()

    def progres(r):
        if (r + 1) % 25 == 0:
            print(f"{r + 1}/{R.N_REP} repetitions, {time.time() - t0:.0f} s", flush=True)
    etat = R.DOCS / ".edm-t1r-b-reprise.json"          # resume file: a restarted machine continues where it stopped
    res = R.edm_b(progres=progres, etat=etat)
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    R.EDM_B.write_text(body)
    etat.unlink(missing_ok=True)
    print(json.dumps({k: res[k] for k in ("edm", "non_concluant", "rho_domaine")}, ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
