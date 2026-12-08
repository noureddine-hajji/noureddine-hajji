"""Sprint A5.2 (owner, 2026-12-06): the databases as release assets fetched digest-checked, and the Vercel deploy from a
GitHub Action (scripts/entrepot.py, suptracker-deploiement.yml), through their red team; real mode reads the committed pointer."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_red_team():
    import redteam_entrepot as R
    failed = [r for r in R.run(real=(ROOT / "data" / "entrepot.json").exists()) if not r["ok"]]
    assert not failed, failed
