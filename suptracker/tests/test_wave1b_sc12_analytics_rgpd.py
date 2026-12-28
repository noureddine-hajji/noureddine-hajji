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


class _Upstash(A.UpstashStore):
    """The Upstash store on a dictionary: only what the purge asks."""

    def __init__(self, base, coupe=None):
        super().__init__("https://x.test", "t")
        self.base, self.asked, self.coupe = base, [], coupe

    def _call(self, path, body):
        out = []
        for c in (body if path == "/pipeline" else [body]):
            self.asked.append(c[0])
            if c[0] == self.coupe:
                raise RuntimeError("cut")
            if c[0] == "SCAN":
                kind = c[3].split(":")[1]
                out.append({"result": ["0", [k for k in self.base if k.startswith(f"st:{kind}:")]]})
            elif c[0] == "GET":
                out.append({"result": self.base.get(c[1])})
            elif c[0] == "SET":
                assert c[3:] == ["EX", str(A.SEEN_TTL)]          # the mark goes by itself
                self.base[c[1]] = c[2]
            elif c[0] == "HGETALL":
                out.append({"result": [x for kv in self.base[c[1]].items() for x in kv]})
            elif c[0] == "HDEL":
                [self.base[c[1]].pop(f) for f in c[2:]]
            elif c[0] == "DEL":
                self.base.pop(c[1])
        return out if path == "/pipeline" else (out or [{}])[0]


def test_the_purge_runs_once_a_day_for_all_the_instances(monkeypatch):
    jour = [date(2026, 12, 28)]
    monkeypatch.setattr(A, "today", lambda: jour[0])
    base = {"st:q:2026-12-27": {"rare": "1", "commun": "3"}, "st:q0:2026-10-01": {"vieux": "5"}}
    un = _Upstash(base, coupe="HDEL")
    try:
        un.purge_old_queries()
    except RuntimeError:
        pass
    assert "st:purge:2026-12-28" not in base                     # cut before its end: the next instance does it again
    deux, trois = _Upstash(base), _Upstash(base)
    deux.purge_old_queries()
    assert base["st:q:2026-12-27"] == {"commun": "3"} and "st:q0:2026-10-01" not in base
    trois.purge_old_queries()
    assert trois.asked == ["GET"]                                # one command, not every closed day read again
    jour[0] += timedelta(days=1)
    quatre = _Upstash(base)
    quatre.purge_old_queries()
    assert "SCAN" in quatre.asked


def test_a_vercel_preview_counts_nothing(tmp_path, monkeypatch):
    """A preview holds the live site's store: its checks are never visitors."""
    monkeypatch.delenv("SUPTRACKER_ANALYTICS", raising=False)
    vue = ("view", {"route": "home", "device": "mobile", "source": None}, _headers())
    old_store = A._STORE
    A.reset_store(A.SqliteStore(tmp_path / "an.sqlite"))
    try:
        monkeypatch.setenv("VERCEL_ENV", "preview")
        assert A.record(*vue) == "off" and A.vitals_health() == {"mesure": False}
        A.record_server_error()
        A.record_invalid(_headers())
        assert A._STORE.hgetall_many([A._day_keys(A.today())["d"]]) == [{}]
        monkeypatch.setenv("VERCEL_ENV", "production")
        assert A.record(*vue) == "ok"
    finally:
        A.reset_store(old_store)
