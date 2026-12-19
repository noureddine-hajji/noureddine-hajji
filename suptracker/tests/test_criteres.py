"""The reader of the 2026 ranking-criteria descriptions the live Parcoursup fiches link (owner, 2026-12-18), through its red team
(the 24 probed documents, a fake site for the harvest, masking, mutants)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_criteres as R
    assert R.main([]) == 0   # Codex, PR 258: never pytest's own arguments
