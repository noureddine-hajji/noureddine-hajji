"""Libraries pinned (owner, 2026-12-04): requirements.txt and pyproject.toml pin every serving library exactly and the same, the set
is closed and installed, the weekly workflow tries the latest versions with scripts/versions.py --smoke, through its red team
(VS1-VS7) on the synthetic warehouse; the smoke (VS3) also on the real one."""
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
def db(tmp_path_factory):
    d = tmp_path_factory.mktemp("versions")
    make_raw(d / "raw")
    return cached_build(d / "raw", d / "w.duckdb", success_source=None, poursuite_sources=None, cereq_source=None,
                        onisep_sources={})


def test_red_team_on_synthetic(db):
    import redteam_versions as R
    failed = [r for r in R.run(str(db)) if not r["ok"]]
    assert not failed, failed


@pytest.mark.skipif(not REAL_DB.exists(), reason="real warehouse not present")
def test_red_team_on_real_data():
    import redteam_versions as R
    failed = [r for r in R.run(str(REAL_DB), checks={"VS3"}) if not r["ok"]]
    assert not failed, failed
