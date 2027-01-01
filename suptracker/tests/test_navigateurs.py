"""Nothing the browser receives is beyond an iPhone kept on iOS 15 (red team NA1-NA7)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def test_red_team():
    import redteam_navigateurs as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


def test_a_runner_without_node_is_red(monkeypatch):
    import pytest
    import redteam_navigateurs as R
    monkeypatch.setenv("CI", "true")
    monkeypatch.setattr(R.shutil, "which", lambda _: None)
    R.node.cache_clear()
    try:
        with pytest.raises(RuntimeError):
            R.node()
    finally:
        R.node.cache_clear()
