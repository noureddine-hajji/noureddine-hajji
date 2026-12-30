"""Wave 1b PR 4 (P1-SRE): ensure zero blocking Upstash/store calls on async event loop + HEAD-capable /readyz."""
import ast
from pathlib import Path

from fastapi.testclient import TestClient

from suptracker import analytics as A, api
from scripts import apitext  # noqa: E402  (sprint 8.3: the server, whole)

ROOT = Path(__file__).resolve().parents[1]
API_PY = apitext.API

# Pure, non-I/O helpers on analytics/contact modules that are safe on the event loop
PURE_HELPERS = {"clean_query", "validate_client_event"}


def test_no_blocking_analytics_or_contact_calls_in_async_functions():
    tree = ast.parse(API_PY.read_text(encoding="utf-8"))
    offenders = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.AsyncFunctionDef):
            continue
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
                if isinstance(sub.func.value, ast.Name) and sub.func.value.id in ("A", "CT"):
                    if sub.func.attr not in PURE_HELPERS:
                        offenders.append((node.name, f"{sub.func.value.id}.{sub.func.attr}", sub.lineno))
    assert not offenders, f"Blocking store calls inside async def: {offenders}"


def test_healthz_and_readyz_support_get_and_head(monkeypatch):
    cl = TestClient(api.app)
    for path in ("/healthz", "/readyz"):
        assert cl.get(path).status_code == 200
        assert cl.head(path).status_code == 200
    assert cl.get("/readyz").json() == {"status": "ready"}

    def _missing():
        raise api.WarehouseMissing("missing")

    monkeypatch.setattr(api, "_con", _missing)
    assert cl.get("/readyz").status_code == 503
    assert cl.head("/readyz").status_code == 503


def test_readyz_reads_a_real_formation(monkeypatch):
    """Audit 12, lot 2: the outside probe turns red when the data no longer read, without a word of what failed."""
    cl = TestClient(api.app)
    vraie, corps, lus = api.SEO.formation, api.SEO.formation_body, []
    monkeypatch.setattr(api.SEO, "formation", lambda con, cod: lus.append(cod) or vraie(con, cod))
    assert cl.get("/readyz").status_code == 200 and len(lus) == 1 and lus[0]

    def casse(*_a):
        raise RuntimeError("block checksum mismatch in /var/task/data")

    for nom, faux in (("formation", lambda con, cod: None), ("formation", lambda con, cod: {**vraie(con, cod), "g_ea_lib_vx": ""}),
                      ("formation", casse), ("formation_body", lambda r: ""), ("formation_body", casse)):
        with monkeypatch.context() as m:
            m.setattr(api.SEO, "formation", vraie)
            m.setattr(api.SEO, "formation_body", corps)
            m.setattr(api.SEO, nom, faux)
            r = cl.get("/readyz")
            assert r.status_code == 503 and r.json() == {"status": "unreadable"} and r.headers["cache-control"] == "no-store"

    with monkeypatch.context() as m:                # the public page reads, the site's own record does not
        m.setattr(api, "_record", casse)
        assert cl.get("/readyz").status_code == 503
    with monkeypatch.context() as m:
        m.setattr(api, "_record", lambda cod, _s: {"session": 1999})     # no rank among its peers
        assert cl.get("/readyz").json() == {"status": "unreadable"}
    with monkeypatch.context() as m:                # the warehouse file itself cannot be opened
        m.setattr(api, "_con", casse)
        for r in (cl.get("/readyz"), cl.head("/readyz")):
            assert r.status_code == 503 and "retry-after" not in r.headers

    def pleine(*_a):
        raise api.duckdb.OutOfMemoryException("488.1 MiB/488.2 MiB used")
    with monkeypatch.context() as m:
        m.setattr(api.SEO, "formation", pleine)
        r = cl.get("/readyz")
        assert r.status_code == 503 and "retry-after" in r.headers

    class Vide:                                     # the latest campaign holds no formation
        def cursor(self): return self
        def execute(self, *_a): return self
        def fetchone(self): return (None,)
    monkeypatch.setattr(api, "_con", Vide)
    assert cl.get("/readyz").status_code == 503


def test_upstash_store_default_timeout_is_bounded():
    st = A.UpstashStore("https://example.upstash.io", "tok")
    assert 0 < st.timeout <= 2.0
