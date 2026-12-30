"""How often a solid sécurité's rate held, per bac and type of formation (owner, 27 December 2026), through its red team."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
REAL_DB = ROOT / "data" / "suptracker.duckdb"


@pytest.mark.parametrize("real", [False, pytest.param(True, marks=pytest.mark.skipif(not REAL_DB.is_file(), reason="real warehouse not present"))])
def test_red_team(real):
    import redteam_tenue as R
    failed = [r for r in R.run(REAL_DB, real) if not r["ok"]]
    assert not failed, failed


def test_no_measure_is_never_forte_under_90():
    """Owner, 30 December 2026: from 80 to 90 % a rate nobody measured does not get the best word; three types keep it."""
    from suptracker import tenue as T
    g = {"bg|ligne|licence": [[80, 85, 168, 222, 143], [85, 90, 148, 219, 164]]}
    assert T.muette(g, "bg", "Licence", "autres", 83.7)              # formation 8669, the audit's example
    assert T.muette(g, "bg", "PASS", "paire", 85) and T.muette(g, "bt", "Licence", "voie", 88) and T.muette({}, "bg", "BTS", None, 80)
    assert not T.muette(g, "bg", "Licence", "paire", 83.7)           # measured: `basse` answers
    assert not T.muette(g, "bg", "Licence", "autres", 90) and not T.muette(g, "bg", "Licence", "autres", 79.9)
    assert not any(T.muette({}, s, f, "autres", 85) for s in ("bg", "bt", "bp") for f in ("CPGE", "Ecole d'Ingénieur", "Ecole de Commerce"))
