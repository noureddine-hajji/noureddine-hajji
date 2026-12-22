"""Wave 1b PR 4 (P1-SRE): ensure zero blocking Upstash/store calls on async event loop + HEAD-capable /readyz."""
import ast
from pathlib import Path

from fastapi.testclient import TestClient

from suptracker import analytics as A, api

ROOT = Path(__file__).resolve().parents[1]
API_PY = ROOT / "suptracker" / "api.py"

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


def test_upstash_store_default_timeout_is_bounded():
    st = A.UpstashStore("https://example.upstash.io", "tok")
    assert 0 < st.timeout <= 2.0
