"""Pre-registration v15 (owner, 11 December 2026): the short-term insertion model and test T4 (retrospective, exploratory;
the 2025 forecasts frozen), through its red team (crafted data; the published files reproduced when the warehouse is present)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_t4 as R
    real = (ROOT / "data" / "suptracker.duckdb").exists()
    failed = [(n, m) for n, ok, m in R.run(real) if not ok]
    assert not failed, failed
