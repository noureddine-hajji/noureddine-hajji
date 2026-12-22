"""Wave 1b PR 2 (SC-12): prevent 1-visitor-x-3-days k-anonymity bypass and prune closed-day singletons."""
from datetime import date, timedelta

from suptracker import analytics as A


def _headers(ip="198.51.100.1", ua="Mozilla/5.0 Chrome/120.0"):
    return {"x-real-ip": ip, "user-agent": ua}


def test_one_visitor_across_three_days_cannot_pass_k_anonymity(tmp_path, monkeypatch):
    store = A.SqliteStore(tmp_path / "an.sqlite")
    old_store = A._STORE
    A.reset_store(store)
    try:
        d0 = date(2026, 12, 10)
        # 1 visitor repeating a personal/rare query across 3 separate days -> 3 visitor-days, peak 1/day
        for off in range(3):
            cur_d = d0 + timedelta(days=off)
            monkeypatch.setattr(A, "today", lambda d=cur_d: d)
            A.record("search", {"q": "jean dupont bts", "total": 0, "partial": False}, _headers("192.0.2.9"))
        # 3 distinct visitors on day 2 -> 3 visitor-days, peak 3/day
        d2 = d0 + timedelta(days=2)
        monkeypatch.setattr(A, "today", lambda: d2)
        for ip in ("192.0.2.1", "192.0.2.2", "192.0.2.3"):
            A.record("search", {"q": "licence droit", "total": 12, "partial": False}, _headers(ip))

        # Disable automatic purge during summarize to test top() k-anonymity gate independently
        monkeypatch.setattr(A, "_purge_queries_daily", lambda _s: None)
        dash = A.summarize(days=7, end=d2)
        shown_q = {r["key"] for r in dash["top_queries"]}
        shown_q0 = {r["key"] for r in dash["zero_queries"]}
        assert "licence droit" in shown_q
        assert "jean dupont bts" not in shown_q
        assert "jean dupont bts" not in shown_q0
        assert dash["quality"]["hidden_queries"] >= 1
        assert dash["quality"]["hidden_zero_queries"] >= 1
    finally:
        A.reset_store(old_store)


def test_purge_old_queries_prunes_closed_day_singletons_in_sqlite(tmp_path, monkeypatch):
    store = A.SqliteStore(tmp_path / "an.sqlite")
    old_store = A._STORE
    A.reset_store(store)
    try:
        yesterday = date(2026, 12, 14)
        today_d = date(2026, 12, 15)

        monkeypatch.setattr(A, "today", lambda: yesterday)
        A.record("search", {"q": "singleton hier", "total": 0, "partial": False}, _headers("192.0.2.1"))
        for ip in ("192.0.2.1", "192.0.2.2", "192.0.2.3"):
            A.record("search", {"q": "populaire hier", "total": 5, "partial": False}, _headers(ip))

        monkeypatch.setattr(A, "today", lambda: today_d)
        A.record("search", {"q": "singleton aujourdhui", "total": 0, "partial": False}, _headers("192.0.2.1"))

        store.purge_old_queries()

        ky = A._day_keys(yesterday)
        kt = A._day_keys(today_d)
        hy_q, hy_q0, ht_q = store.hgetall_many([ky["q"], ky["q0"], kt["q"]])
        assert "singleton hier" not in hy_q
        assert "singleton hier" not in hy_q0
        assert hy_q.get("populaire hier") == 3
        assert ht_q.get("singleton aujourdhui") == 1
    finally:
        A.reset_store(old_store)
