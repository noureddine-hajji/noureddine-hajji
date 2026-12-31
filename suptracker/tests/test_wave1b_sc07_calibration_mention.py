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
    if C.HOLDOUT != 2025:
        return                       # dated figures, as redteam_calibration K11: true while 2025 is the hold-out (K1 keeps its floor of 70 % after)
    pooled_vals = [v[1] for v in pooled.values()]
    strat_vals = [v[1] for v in strat.values()]
    # 30 December 2026: what was served before, one width for every mention, re-derived in SQL outside this code
    assert {m: 100 * v for m, (_, v, _) in pooled.items()} == pytest.approx({"sansmention": 58.5, "ab": 62.8, "b": 86.0, "tb": 98.5}, abs=0.5)
    # Mention-stratified ranges must materially narrow the pooled 58.5%..98.5% spread
    assert (max(strat_vals) - min(strat_vals)) < (max(pooled_vals) - min(pooled_vals)) - 0.15
    assert min(strat_vals) > 0.70


def test_summary_exposes_cdf_by_mention_when_present():
    con = duckdb.connect(":memory:")
    con.execute("CREATE SCHEMA mart")
    con.execute("""CREATE TABLE mart.calibration_report (phase VARCHAR, metric VARCHAR, stratum VARCHAR,
        target INTEGER, n INTEGER, coverage DOUBLE, mae DOUBLE, q_lo DOUBLE, q_hi DOUBLE, predictor VARCHAR)""")
    con.execute("CREATE TABLE mart.forecast (target INTEGER, cdf_stratum VARCHAR)")
    con.execute("INSERT INTO mart.forecast VALUES (2026, 'moins de 30 admis:tb')")
    con.execute("""INSERT INTO mart.calibration_report VALUES
        ('holdout', 'taux', '*', 2024, 1000, 0.80, 5.0, -10.0, 10.0, 'derniere'),
        ('holdout', 'cdf', '*', 2025, 1000, 0.79, 0.05, -0.1, 0.1, 'derniere'),
        ('holdout', 'cdf_mention', 'sansmention', 2025, 250, 0.74, 0.06, NULL, NULL, 'derniere'),
        ('holdout', 'cdf_mention', 'tb', 2025, 250, 0.84, 0.02, NULL, NULL, 'derniere')""")
    s = C.summary(con)
    assert s is not None
    assert s["cdf_by_mention"]["sansmention"] == {"coverage": 0.74, "n": 250}
    assert s["cdf_by_mention"]["tb"] == {"coverage": 0.84, "n": 250}
    # a warehouse built before SC-07 serves one width for every mention: a coverage per mention is not its own
    con.execute("UPDATE mart.forecast SET cdf_stratum = 'moins de 30 admis'")
    assert "cdf_by_mention" not in C.summary(con)


def test_a_range_always_stands_for_one_admit_at_least():
    cases = [((1.0, 0.0, 0.0, 20), (0.95, 1.0)),                 # nobody above so far: still one admit
             ((0.5, 0.0, 0.0, 10), (0.45, 0.55)), ((0.0, -0.1, 0.0, 4), (0.0, 0.25)),
             ((0.4, -0.2, 0.3, 50), (0.2, 0.7)),                  # already wider: untouched
             ((0.9, 0.0, 0.0, 1), (0.0, 1.0))]
    for args, want in cases:
        assert C.cdf_range(*args) == pytest.approx(want, abs=1e-12), args
    assert C.cdf_etat(*C.cdf_range(0.9, 0.0, 0.0, 1)) == "trop_large"


def test_a_range_over_half_the_scale_is_withheld():
    assert [C.cdf_etat(0.2, x) for x in (0.4, 0.45, 0.46, 0.7, 0.71)] == ["ok", "ok", "large", "large", "trop_large"]
    assert C.cdf_etat(None, None) is None
    nan = float("nan")
    assert [C.cdf_etat(*x) for x in ((nan, 0.5), (0.5, nan), (nan, nan), (0.4, None), (None, 0.5), (0.4, float("inf")))] == [None] * 6


def test_the_method_text_says_the_range_stands_for_one_admit_at_least():
    from suptracker.api import METHODOLOGY
    assert "La fourchette de la part d'admis représente toujours au moins un admis." in METHODOLOGY["repere"]
    assert "plus étroite qu'un admis" not in METHODOLOGY["repere"]


def _served(lo=0.4, hi=0.6, tlo=40.0, thi=60.0, cov=0.77, cov_all=0.79):
    """What attach sends for one formation, from a warehouse of one line."""
    con = duckdb.connect(":memory:")
    con.execute("CREATE SCHEMA mart")
    con.execute("""CREATE TABLE mart.calibration_report (phase VARCHAR, metric VARCHAR, stratum VARCHAR,
        target INTEGER, n INTEGER, coverage DOUBLE, mae DOUBLE, q_lo DOUBLE, q_hi DOUBLE, predictor VARCHAR)""")
    con.execute("""CREATE TABLE mart.forecast (target INTEGER, cod_aff_form VARCHAR, mention VARCHAR, taux_hat DOUBLE, taux_lo DOUBLE, taux_hi DOUBLE,
        cdf_hat DOUBLE, cdf_lo DOUBLE, cdf_hi DOUBLE, cdf_stratum VARCHAR, n_hist INTEGER)""")
    con.execute("CREATE TABLE mart.zone_persistence (zone VARCHAR, uncertain BOOLEAN, n INTEGER, rate DOUBLE)")
    con.execute("INSERT INTO mart.forecast VALUES (2026, '1', 'b', 50, ?, ?, 0.5, ?, ?, 'moins de 30 admis:b', 3)", [tlo, thi, lo, hi])
    con.execute("""INSERT INTO mart.calibration_report VALUES ('holdout', 'taux', '*', 2024, 1000, 0.81, 5.0, -10.0, 10.0, 'derniere'),
        ('holdout', 'cdf', '*', 2025, 1000, ?, 0.05, -0.1, 0.1, 'derniere'), ('holdout', 'cdf_mention', 'b', 2025, 250, ?, 0.06, NULL, NULL, 'derniere')""", [cov_all, cov])
    res = C.attach(con, {"formations": [{"cod_aff_form": "1", "zone": "cible", "uncertain": False}]}, "b")
    return res["calibration"], res["formations"][0]["repere"]


def test_attach_shows_a_whole_range_measured_for_the_mention():
    head, r = _served()
    assert head["cdf_by_mention"] == {"b": {"coverage": 0.77, "n": 250}}
    assert (r["cdf_lo"], r["cdf_hi"], r["cdf_etat"], r["taux_lo"], r["taux_hi"]) == (0.4, 0.6, "ok", 40.0, 60.0)


@pytest.mark.parametrize("bad", [{"lo": float("nan")}, {"hi": float("nan")}, {"lo": float("nan"), "hi": float("nan")}, {"lo": None}, {"hi": None},
                                 {"cov": None}, {"cov": float("nan")}])
def test_a_bound_or_a_coverage_that_is_not_a_number_gives_no_range(bad):
    head, r = _served(**bad)
    assert (r["cdf_lo"], r["cdf_hi"], r["cdf_etat"]) == (None, None, None)
    assert (r["taux_lo"], r["taux_hi"]) == (40.0, 60.0)                      # the access rate's own range is untouched
    if "cov" in bad:
        assert "cdf_by_mention" not in head


def test_the_other_figures_that_are_not_numbers_are_not_sent():
    assert _served(tlo=float("nan"))[1]["taux_hi"] is None                   # never half a range
    head, _ = _served(cov_all=None)
    assert "cdf" not in head["coverage"] and head["coverage"]["taux"]["coverage"] == 0.81


def test_few_errors_fall_back_to_the_same_mention():
    errs = [("moins de 30 admis:tb", "tb", 1.0, 10, 0.0)] * 5 + [("100 admis ou plus:tb", "tb", 1.0, 200, 0.01)] * 40 \
        + [("moins de 30 admis:ab", "ab", 0.5, 10, 0.3)] * 40
    r = C.cdf_ranges(errs)
    assert C.pick_cdf(r, "moins de 30 admis:tb", "tb")[3] == "*:tb"
    assert C.pick_cdf(r, "100 admis ou plus:tb", "tb")[3] == "100 admis ou plus:tb"
