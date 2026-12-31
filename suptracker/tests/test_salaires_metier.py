"""PR S2 (owner, 2026-12-01): « Combien on gagne » on a job page (Insee mean salaries per profession)."""
import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

REAL_DB = ROOT / "data" / "suptracker.duckdb"


def test_red_team_on_crafted_files():
    import redteam_salaires_metier as R
    failed = [r for r in R.run() if not r["ok"]]
    assert not failed, failed


def _has(path):
    try:
        con = duckdb.connect(str(path), read_only=True)
        n = con.execute("SELECT count(*) FROM core.salaire_pcs").fetchone()[0]
        con.close()
        return n > 0
    except Exception:  # noqa: BLE001
        return False


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the PR S2 tables (run the data workflow)")
def test_red_team_on_real_data():
    import redteam_salaires_metier as R
    failed = [r for r in R.run(REAL_DB, real=True) if not r["ok"]]
    assert not failed, failed


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the PR S2 tables (run the data workflow)")
def test_whose_salary_on_real_pages():
    """Sprint 12: a greffier never reads the lawyers' mean as his own; a swimming teacher knows the professional players are in it."""
    from suptracker import metiers as MT
    con = duckdb.connect(str(REAL_DB), read_only=True)
    try:
        greffier, sport, dentiste, notaire, facteur, psychologue, voyages, mairie = (
            MT.detail(con, m)["salaires"] for m in ("MET.72", "MET.569", "MET.870", "MET.558", "MET.763", "MET.871", "MET.811", "MET.523"))
    finally:
        con.close()
    assert greffier["status"] == "autre_profession" and not any(greffier["fourchette"].values()) and greffier["fourchette_moins_30"] is None
    assert [p["pcs"] for p in greffier["professions"]] == ["312A"]
    assert sport["status"] == "ok" and not sport["nom_propre"] and "sportifs professionnels" in sport["professions"][0]["note"]
    assert dentiste["nom_propre"] and "note" not in dentiste["professions"][0]
    assert voyages["status"] == mairie["status"] == "autre_profession" and voyages["a_son_compte"] == []
    assert facteur["status"] == "autre_profession" and psychologue["status"] == "ok"
    assert [p["pcs"] for p in notaire["a_son_compte"]] == ["312B"] and greffier["a_son_compte"] == []


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the PR S2 tables (run the data workflow)")
def test_both_sectors_first_on_real_pages():
    """31 December 2026: a CPE never opens on the mean of the « Surveillants » alone, nor a teacher on the « Maîtres auxiliaires »."""
    from suptracker import metiers as MT
    con = duckdb.connect(str(REAL_DB), read_only=True)
    try:
        cpe, prof, biblio, doc, psychologue, directeur = (MT.detail(con, m)["salaires"] for m in ("MET.278", "MET.51", "MET.8176", "MET.172", "MET.871", "MET.136"))
    finally:
        con.close()
    def dits(x):
        return [(o["secteur"], o["pcs"]) for o in x["ouverture"]]
    assert dits(cpe) == [("public", ["422D"]), ("prive", ["422E"])]
    assert next(p for p in cpe["professions"] if p["pcs"] == "422D")["public"]["annee"] == 2024
    assert dits(prof) == [("public", ["341A"]), ("prive", ["422C"])]
    assert dits(biblio) == [("public", ["425A"]), ("prive", ["372F"])] and dits(doc) == [("prive", ["372F"]), ("public", ["425A"])]
    assert psychologue["ouverture"] is None
    # the « Bibliothécaires, conservateurs » (351A) are another profession than the « Sous-bibliothécaires » this job reaches: no headline
    assert directeur["status"] == "autre_profession" and not any(directeur["fourchette"].values())


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the PR S2 tables (run the data workflow)")
def test_who_the_private_file_leaves_out():
    """31 December 2026: Insee's private file has no farm employer; a berger's page says so, a dentist's or a ship's officer's does not."""
    from suptracker import metiers as MT
    con = duckdb.connect(str(REAL_DB), read_only=True)
    try:
        berger, ouvrier, garde, aquaculteur, dentiste = (MT.detail(con, m)["salaires"] for m in ("MET.7915", "MET.903", "MET.71", "MET.90", "MET.870"))
    finally:
        con.close()
    assert berger["notes"] == ["Les salariés des exploitations agricoles et forestières ne sont pas comptés dans ce chiffre."]
    assert ouvrier["notes"] == ["Les salariés des exploitations agricoles et forestières ne sont pas comptés dans ces chiffres."]
    assert aquaculteur["notes"] == ["Les salariés des entreprises de pêche et d'aquaculture ne sont pas comptés dans ce chiffre."]
    assert garde["notes"] == [] and {p["pcs"] for p in garde["professions"] if "ne sont pas comptés" in p.get("note", "")} == {"691F", "533B"}
    assert dentiste["notes"] == [] and not any("ne sont pas comptés" in p.get("note", "") for p in dentiste["professions"])


def test_the_tables_of_a_page_are_not_in_the_data_folder():
    import redteam_salaires_metier as R
    assert not R.tables_ailleurs()
