"""Pre-registration v54 (owner 2026-12-16): the owner's validated links between formations and jobs; red team on crafted
tables, then on the owner's table and the frozen CSV."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _run(*args):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "redteam_liens.py"), *args], capture_output=True, text=True,
                       cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT)}, timeout=900)
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-2000:]


def test_crafted_and_real():
    _run("--real")
