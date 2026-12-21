"""Sprint R6 (owner, 2026-11-12): the average stays in the browser; the page's twin = the server's reading, through its red team."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from synthetic import add_map_safeties, cached_build, make_raw  # noqa: E402

REAL_DB = ROOT / "data" / "suptracker.duckdb"


@pytest.fixture(scope="module")
def syn(tmp_path_factory):
    d = tmp_path_factory.mktemp("lecture")
    make_raw(d / "raw")
    path = cached_build(d / "raw", d / "w.duckdb", success_source=None, poursuite_sources=None, cereq_source=None)
    # Two active MPSI choices make truncating the pool to one observable in the browser twin.
    add_map_safeties(path, ("1120", "1134", "1123"))
    return path


def test_red_team_on_synthetic(syn):
    import redteam_lecture as R
    failed = [r for r in R.run(syn) if not r["ok"]]
    assert not failed, failed


@pytest.mark.skipif(not REAL_DB.exists(), reason="real warehouse not available")
def test_red_team_on_real_data():
    import redteam_lecture as R
    failed = [r for r in R.run(REAL_DB, real=True, checks={"LE1", "LE2", "LE3", "LE4", "LE5", "LE6", "LE7"}) if not r["ok"]]
    assert not failed, failed
