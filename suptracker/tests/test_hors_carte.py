"""A vœu off the newest Parcoursup map has no zone (owner, 2026-12-22), through its red team."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "tests")]
from synthetic import cached_build, make_raw  # noqa: E402

REAL_DB = ROOT / "data" / "suptracker.duckdb"


def test_synthetic(tmp_path):
    import redteam_hors_carte as R
    make_raw(tmp_path / "raw")
    db = cached_build(tmp_path / "raw", tmp_path / "w.duckdb", success_source=None, poursuite_sources=None, cereq_source=None, onisep_sources={})
    failed = [r for r in R.run(db, False) if not r["ok"]]
    assert not failed, failed


@pytest.mark.skipif(not REAL_DB.is_file(), reason="real warehouse not present")
def test_real():
    import redteam_hors_carte as R
    failed = [r for r in R.run(REAL_DB, True) if not r["ok"]]
    assert not failed, failed
