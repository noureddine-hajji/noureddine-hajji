"""Failures (plan of 2026-12-22, step 5): French sentences, « Réessayer », zones that could not be read."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import redteam_pannes as R  # noqa: E402


def test_red_team():
    res = R.run()
    assert not [r for r in res if not r["ok"]], res


def test_the_real_limits_are_the_page_s():
    assert "API_WAIT_MS = 15000, API_BODY_MS = 60000" in R.JS
