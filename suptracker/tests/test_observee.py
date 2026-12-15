"""« Version observée » (owner 2026-12-15, pre-registration v48): red team on crafted data, then on the real warehouse."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "suptracker.duckdb"


def _run(*args):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "redteam_observee.py"), *args], capture_output=True, text=True,
                       cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT)}, timeout=1500)
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]


def test_crafted():
    _run()


@pytest.mark.skipif(not DB.exists(), reason="no warehouse")
def test_real():
    _run("--real", "--no-mutants")
