"""PR T9 (owner, 2026-12-03): « Nos chiffres » and the 2027 fiches, the public /kit, richer indexable formation pages; red team."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from suptracker import kit as KIT  # noqa: E402
from suptracker import seo as SEO  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"


def test_kit_reader_refuses_foreign_tokens():
    import pytest
    assert KIT._to_json('{a: "x", b: ["y",],}') == '{"a": "x", "b": ["y"]}'
    for lit in ('{a: foo}', "{a: 'x'}", '["a" + "b"]'):
        with pytest.raises(ValueError):
            KIT._to_json(lit)


def test_tidy_and_rp_label():
    assert SEO.tidy("Licence -  Droit  ") == "Licence - Droit"
    assert SEO.rp_label("Autres doublettes") == "Autres paires de spécialités"
    assert SEO.rp_label("Msgn/ RH & Maths") == "Management (RH) + Maths"          # audit 7: pair sides joined by « + »


def test_red_team():
    import redteam_pages_publiques as R
    failed = [r for r in R.run(DB, real=DB.exists(), checks={"PP1", "PP2", "PP3", "PP4", "PP5"}) if not r["ok"]]
    assert not failed, failed
