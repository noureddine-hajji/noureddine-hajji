"""« Portes ouvertes et webinaires » of the list and near me (owner, 2026-11-27, PR 16); through its red team."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from synthetic import cached_build, make_raw  # noqa: E402

REAL_DB = ROOT / "data" / "suptracker.duckdb"


@pytest.fixture(scope="module")
def syn(tmp_path_factory):
    d = tmp_path_factory.mktemp("portes")
    make_raw(d / "raw")
    return cached_build(d / "raw", d / "w.duckdb", success_source=None, poursuite_sources=None, cereq_source=None)


def test_red_team_on_synthetic(syn):
    import redteam_portes as R
    failed = [r for r in R.run(syn) if not r["ok"]]
    assert not failed, failed


@pytest.mark.skipif(not REAL_DB.exists(), reason="real warehouse not available")
def test_red_team_on_real_data():
    # --real also runs the browser check (skipped by the check itself without node or Playwright)
    import redteam_portes as R
    checks = {fn.check_name.split()[0] for fn in R.CHECKS} - {"PO7"}     # PO7 on real data: tests/test_portes_mutants_{1,2}.py
    failed = [r for r in R.run(REAL_DB, real=True, browser=True, checks=checks) if not r["ok"]]
    assert not failed, failed


def real_mutants(i: int):
    import redteam_portes as R
    failed = [r for r in R.run(REAL_DB, real=True, checks={"PO7"}, part=(i, 2)) if not r["ok"]]
    assert not failed, failed
