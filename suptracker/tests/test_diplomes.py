"""One page per diploma (owner, 2026-12-05): every formation of a type + mention group, published figures side by side."""
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from suptracker import diplomes as DP  # noqa: E402
from synthetic import cached_build  # noqa: E402
from synthetic import make_raw  # noqa: E402

REAL_DB = ROOT / "data" / "suptracker.duckdb"
ALL = {"DP1", "DP2", "DP3", "DP4", "DP5", "DP6", "DP7", "DP8", "DP10", "DP11", "DP12"}


def test_slug_and_academie():
    assert DP.slug("Économie et gestion") == "economie-et-gestion"
    assert DP.slug("BTS - BTSA - BTSM") == "bts-btsa-btsm" and DP.slug("<>") == "sans-titre"
    assert DP._unique(["Economie", "Économie"]) == {"Economie": "economie", "Économie": "economie-2"}
    assert DP.acad_de("Aix-Marseille") == "d'Aix-Marseille" and DP.acad_de("Besancon") == "de Besançon"


@pytest.fixture(scope="module")
def syn(tmp_path_factory):
    d = tmp_path_factory.mktemp("diplomes")
    make_raw(d / "raw")
    return cached_build(d / "raw", d / "w.duckdb", success_source=None, poursuite_sources=None, cereq_source=None)


def test_red_team_on_synthetic(syn):
    import redteam_diplomes as R
    failed = [r for r in R.run(syn, checks=ALL) if not r["ok"]]
    assert not failed, failed


def _ok(path):
    try:
        con = duckdb.connect(str(path), read_only=True)
        con.execute("SELECT acc_tot, capa_fin, lat FROM core.formation_year LIMIT 1")
        con.close()
        return True
    except Exception:  # noqa: BLE001
        return False


@pytest.mark.skipif(not (REAL_DB.exists() and _ok(REAL_DB)), reason="real warehouse not available")
def test_red_team_on_real_data():
    import redteam_diplomes as R
    failed = [r for r in R.run(REAL_DB, real=True, checks=ALL) if not r["ok"]]
    assert not failed, failed
