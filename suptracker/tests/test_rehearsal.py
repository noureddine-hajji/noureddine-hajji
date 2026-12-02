"""PR T3: the 2026 rehearsal. A synthetic warehouse built with a 2026 campaign (config.YEARS patched in a fresh process, as the
owner's update after the freeze will do by hand) forecasts 2027 from 2026 everywhere (red team AN4)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def test_rehearsal_2026():
    import redteam_annees as R
    failed = [r for r in R.run(checks={"AN4"}, rehearsal=True) if not r["ok"]]
    assert not failed, failed
