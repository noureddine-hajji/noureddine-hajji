from pathlib import Path

import duckdb
import pytest

from suptracker import bachelor, observee

DB = Path(__file__).resolve().parents[1] / "data" / "suptracker.duckdb"
FILI = "Ecole de Commerce"


@pytest.fixture
def con():
    with duckdb.connect() as db:
        db.execute("""CREATE SCHEMA core; CREATE SCHEMA ref;
            CREATE TABLE ref.formation_etablissement (cod_aff_form VARCHAR, id_resolu VARCHAR, session INTEGER);
            CREATE TABLE core.insersup (id_paysage VARCHAR, uo_lib VARCHAR, type_diplome VARCHAR, promo VARCHAR,
                last_year INTEGER, nb_sortants_30 INTEGER, tx_sortants_en_emploi_sal_fr_30 DOUBLE, diplome VARCHAR);
            INSERT INTO ref.formation_etablissement VALUES ('25368', 'fZmTP', 2025), ('4','second',2025)""")
        db.executemany("INSERT INTO core.insersup VALUES (?, ?, ?, ?, ?, ?, ?, ?)", [
            ("fZmTP", "BSB", bachelor.DIRECT_TYPES[3], "2023", 2023, 80, 31.52, "all"),
            ("fZmTP", "BSB", bachelor.DIRECT_TYPES[3], "2024", 2024, 8, None, "all"),
            ("fZmTP", "BSB", bachelor.BAC5_TYPES[FILI], "2023", 2023, 848, 66.98, "all"),
            ("fZmTP", "BSB", bachelor.BAC5_TYPES[FILI], "2025", 2025, 800, 99.0, "une-option"),
            ("second", "Seconde école", bachelor.DIRECT_TYPES[4], "2023", 2023, 60, 42, "all"),
            ("second", "Seconde école", bachelor.BAC5_TYPES[FILI], "2023", 2023, 60, 0, "all"),
            ("all", "France", bachelor.BAC5_TYPES[FILI], "2025", 2025, 800, 99.0, "all"),
        ])
        yield db


def test_identify_school_bachelors():
    assert bachelor.niveau(FILI, "Formation Bac + 3") == 3
    assert bachelor.niveau("Ecole d'Ingénieur", "Formation Bac+4") == 4
    assert bachelor.niveau(FILI, "Formation Bac + 5") is None
    assert bachelor.niveau("BUT", "Formation Bac + 3") is None
    assert bachelor.niveau(FILI, "Bachelor") is None


def test_separate_same_school_levels(con):
    result = bachelor.for_formation(con, "25368", FILI, 3, {"emploi": {"kind": "estime", "bas": 51, "haut": 75}})
    assert result["emploi_observe"] is None
    assert result["emploi_publie"]["taux"] == 31.52
    assert result["bac5"]["taux"] == 66.98
    assert result["bac5"]["sortants"] == 848
    assert result["poursuites"][0]["titre"] == "Programme Grande École de BSB"
    other = bachelor.for_formation(con, "4", FILI, 4, None)
    assert other["emploi_publie"]["taux"] == 42
    assert other["bac5"]["taux"] == 0
    assert other["poursuites"] == []


def test_ambiguous_identity_and_cohort_do_not_supply_a_rate(con):
    con.execute("INSERT INTO ref.formation_etablissement VALUES ('25368', 'second', 2025)")
    result = bachelor.for_formation(con, "25368", FILI, 3, None)
    assert result["bac5"] is result["emploi_publie"] is None
    con.execute("INSERT INTO core.insersup VALUES ('second','Seconde école',?, '2023', 2023, 80, NULL, 'all')",
                [bachelor.BAC5_TYPES[FILI]])
    result = bachelor.for_formation(con, "4", FILI, 4, None)
    assert result["bac5"] is None
    assert result["emploi_publie"]["taux"] == 42


def test_missing_table_keeps_a_published_observation(con):
    con.execute("DROP TABLE core.insersup")
    job = {"kind": "publie", "source": "insersup", "valeur": 48}
    result = bachelor.for_formation(con, "4", FILI, 4, {"emploi": job})
    assert result["emploi_observe"] == job
    assert result["bac5"] is None


@pytest.mark.skipif(not DB.exists(), reason="real warehouse not present")
def test_real_warehouse_preserves_eligible_published_figures():
    observee.reset()            # what it keeps may come from the synthetic warehouse of an earlier test of this worker
    with duckdb.connect(str(DB), read_only=True) as db:
        rows = db.execute("""
            SELECT cod_aff_form, fili, fil_lib_voe_acc, form_lib_voe_acc
            FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
            AND fili IN ('Ecole de Commerce', 'Ecole d''Ingénieur')
        """).fetchall()
        counts = {"checked": 0, "published_before": 0}
        for cod, fili, title, type_ in rows:
            n = bachelor.niveau(fili, title)
            if n is None:
                continue
            before = observee.for_formation(db, cod, fili, title, type_)
            result = bachelor.for_formation(db, cod, fili, n, before)
            counts["checked"] += 1
            if (job := (before or {}).get("emploi")) and job.get("kind") == "publie":
                counts["published_before"] += 1
                assert result["emploi_observe"] == job
            if result["emploi_observe"]:
                assert result["emploi_observe"]["kind"] == "publie"
        assert counts["checked"] > 200
        assert counts["published_before"] > 0
        bu = bachelor.for_formation(db, "25368", FILI, 3, None)
        assert bu["bac5"] and bu["poursuites"]


@pytest.mark.skipif(not DB.exists(), reason="real warehouse not present")
def test_red_team():
    import redteam_bachelors as R
    failed = [r for r in R.run(DB) if not r["ok"]]
    assert not failed, failed
