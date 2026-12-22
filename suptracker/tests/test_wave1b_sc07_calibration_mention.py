"""Wave 1b PR 1 (SC-07): per-mention CDF stratification and coverage reporting in calibration.py."""
from pathlib import Path

import duckdb
import pytest

from suptracker import calibration as C

ROOT = Path(__file__).resolve().parents[1]
REAL_DB = ROOT / "data" / "suptracker.duckdb"


def test_cdf_stratum_combines_size_bucket_and_mention():
    assert C.cdf_stratum(10, "sansmention") == f"{C.size_bucket(10)}:sansmention"
    assert C.cdf_stratum(250, "tb") == f"{C.size_bucket(250)}:tb"


@pytest.mark.skipif(not REAL_DB.exists(), reason="real warehouse not available")
def test_backtest_mention_stratification_shrinks_coverage_spread():
    con = duckdb.connect(str(REAL_DB), read_only=True)
    try:
        data = C.load(con)
    finally:
        con.close()
    pred, _ = C.choose_predictor(data)
    bt = C.backtest(data, pred)
    pooled = bt["coverage_by_mention_pooled"]
    strat = bt["coverage_by_mention"]
    assert set(pooled) == set(C.MENTIONS)
    assert set(strat) == set(C.MENTIONS)
    pooled_vals = [v[1] for v in pooled.values()]
    strat_vals = [v[1] for v in strat.values()]
    # Mention-stratified ranges must materially narrow the pooled 58.5%..98.5% spread
    assert (max(strat_vals) - min(strat_vals)) < (max(pooled_vals) - min(pooled_vals)) - 0.15
    assert min(strat_vals) > 0.70


def test_summary_exposes_cdf_by_mention_when_present():
    con = duckdb.connect(":memory:")
    con.execute("CREATE SCHEMA mart")
    con.execute("""CREATE TABLE mart.calibration_report (phase VARCHAR, metric VARCHAR, stratum VARCHAR,
        target INTEGER, n INTEGER, coverage DOUBLE, mae DOUBLE, q_lo DOUBLE, q_hi DOUBLE, predictor VARCHAR)""")
    con.execute("CREATE TABLE mart.forecast (target INTEGER)")
    con.execute("INSERT INTO mart.forecast VALUES (2026)")
    con.execute("""INSERT INTO mart.calibration_report VALUES
        ('holdout', 'taux', '*', 2024, 1000, 0.80, 5.0, -10.0, 10.0, 'derniere'),
        ('holdout', 'cdf', '*', 2025, 1000, 0.79, 0.05, -0.1, 0.1, 'derniere'),
        ('holdout', 'cdf_mention', 'sansmention', 2025, 250, 0.74, 0.06, NULL, NULL, 'derniere'),
        ('holdout', 'cdf_mention', 'tb', 2025, 250, 0.84, 0.02, NULL, NULL, 'derniere')""")
    s = C.summary(con)
    assert s is not None
    assert s["cdf_by_mention"]["sansmention"] == {"coverage": 0.74, "n": 250}
    assert s["cdf_by_mention"]["tb"] == {"coverage": 0.84, "n": 250}
