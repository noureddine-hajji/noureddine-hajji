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
    """Sprint 12: a collaborateur de commissaire de justice never reads the lawyers' mean as his own; a swimming teacher knows the professional players are in it. 31 December 2026:
    a greffier, a train driver, a dancer read their own profession, linked by Insee's titles; never the trainees' figure on a lawyer's page."""
    from suptracker import metiers as MT
    con = duckdb.connect(str(REAL_DB), read_only=True)
    try:
        greffier, sport, dentiste, etude, facteur, psychologue, voyages, mairie, avocat, lapidaire, refuse, forestier, pompier, encadreur, sculpteur = (
            MT.detail(con, m)["salaires"] for m in ("MET.72", "MET.569", "MET.870", "MET.102", "MET.763", "MET.871", "MET.811", "MET.523", "MET.33", "MET.1176", "MET.779", "MET.156", "MET.1266", "MET.63", "MET.394"))
    finally:
        con.close()
    assert etude["status"] == "autre_profession" and not any(etude["fourchette"].values()) and etude["fourchette_moins_30"] is None
    assert [p["pcs"] for p in etude["professions"]] == ["312A"]
    assert greffier["status"] == "ok" and [p["pcs"] for p in greffier["professions"]] == ["451E"] and greffier["fourchette"]["prive"] is None
    assert greffier["lien"] == "insee" and "y sont comptés" in greffier["notes"][0]
    assert [p["pcs"] for p in voyages["professions"]] == ["389A", "466A"] and voyages["fourchette"]["prive"][0] < voyages["fourchette"]["prive"][1]
    assert {p["pcs"] for p in mairie["professions"]} == {"523C", "451G"} and not any(p.get("prive") for p in mairie["professions"])
    assert avocat["fourchette_moins_30"] is None and avocat["professions"][0]["prive"]["moins_30"] is None and [p["pcs"] for p in avocat["a_son_compte"]] == ["312A"]
    assert lapidaire["status"] == "ok" and refuse["status"] == "autre_profession"
    assert forestier["status"] == "autre_profession" and not any(forestier["fourchette"].values())      # the ONF is outside the private file
    assert "Ces deux groupes comptent surtout des agents administratifs." in pompier["notes"][0] and avocat["qui_a_son_compte"] == "La plupart des avocats"
    assert "Les sapeurs-pompiers militaires n'y sont pas comptés" in pompier["notes"][0]
    assert all([(p["pcs"], p["libelle"]) for p in x["a_son_compte"]] == [("214E", "Artisans d'art")] for x in (encadreur, sculpteur))
    assert sport["status"] == "ok" and not sport["nom_propre"] and "sportifs professionnels" in sport["professions"][0]["note"]
    assert dentiste["nom_propre"] and "note" not in dentiste["professions"][0]
    assert facteur["status"] == "autre_profession" and psychologue["status"] == "ok"
    assert etude["a_son_compte"] == [] and greffier["a_son_compte"] == []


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
    # the « Bibliothécaires, conservateurs » (351A) are another profession than the « Sous-bibliothécaires » the official tables reach: linked by hand
    assert directeur["status"] == "ok" and [p["pcs"] for p in directeur["professions"]] == ["351A"] and directeur["fourchette"]["prive"] is None
    assert round(directeur["fourchette"]["public"][0]) == 3432 and directeur["annees"]["public"] == 2024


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


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the PR S2 tables (run the data workflow)")
def test_onisep_beginner_sentence_on_real_pages():
    """31 December 2026: Onisep's gross sentence word for word, never one under the Smic, never in the block of Insee's figures."""
    from suptracker import metiers as MT
    con = duckdb.connect(str(REAL_DB), read_only=True)
    try:
        commissaire, physicien, agent, facteur, chimie, danseur, gendarme, biblio, bois = (
            MT.detail(con, m) for m in ("MET.786", "MET.366", "MET.7986", "MET.763", "MET.628", "MET.42", "MET.313", "MET.136", "MET.8009"))
    finally:
        con.close()
    assert commissaire["salaire_debutant"] == {"status": "phrase", "phrases": ["A partir de 2295 euros brut par mois"], "precision": None, "fichier": "septembre 2026"}
    assert physicien["salaire_debutant"]["phrases"] == ["A partir de 4100 euros brut par mois, dans le privé", "A partir de 2462 euros brut par mois, dans la fonction publique"]
    assert agent["salaire_debutant"]["precision"] == "L'Onisep ne dit pas si les primes sont comptées."
    assert facteur["salaire_debutant"]["status"] == "sous_smic" and "1880" not in str(facteur["salaire_debutant"]) and facteur["salaire_debutant"]["partiel"] is False
    assert bois["salaire_debutant"]["partiel"] is True and "1890" not in str(bois["salaire_debutant"])        # a technician under the Smic, an engineer well above
    assert chimie["salaires"]["fourchette"]["prive"] and "3330" not in str(chimie["salaires"]) and chimie["salaire_debutant"]["phrases"] == ["A partir de 3330 euros brut par mois"]
    assert danseur["salaire_debutant"] is None and danseur["salaires"]["status"] == "ok"
    assert gendarme["salaire_debutant"] is None and biblio["salaire_debutant"] is None        # read, and left out


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the PR S2 tables (run the data workflow)")
def test_soldiers_and_legal_professions_on_real_pages():
    """31 December 2026: a soldier reads the mean of ONE category, two ways in are two lines, no rank is no figure; a notaire's income is a year's, not a salary."""
    from suptracker import metiers as MT
    con = duckdb.connect(str(REAL_DB), read_only=True)
    try:
        rang, marin, commando, gendarme, chasse, detecteur, notaire, admin, greffier, drone = (
            MT.detail(con, m)["salaires"] for m in ("MET.689", "MET.8275", "MET.8274", "MET.313", "MET.8282", "MET.8271", "MET.558", "MET.792", "MET.72", "MET.8283"))
    finally:
        con.close()
    assert [(c["nom"], c["moyenne"]) for c in rang["categories"]] == [("Militaires du rang", 2195)] and rang["annee"] == 2023
    assert [c["moyenne"] for c in marin["categories"]] == [2195, 2744] and "fourchette" not in marin
    assert [(c["voie"], c["moyenne"]) for c in drone["categories"]] == [("Armée de Terre (sous-officier)", 2744), ("Armée de l'Air (officier)", 4943)]
    assert commando == {"status": "sans_grade"}
    assert (gendarme["ensemble"], gendarme["annee"], gendarme["categories"][0]["moyenne"]) == ("gendarmerie", 2022, 2788)
    assert chasse["categories"][0]["nom"] == "Officiers" and detecteur["categories"][0]["nom"] == "Sous-officiers" and "professions" not in detecteur
    assert (notaire["status"], notaire["mediane_k"], notaire["quartiles_k"], notaire["moyenne_k"]) == ("revenu", 132, [63, 221], 190)
    assert admin["moyenne_k"] is None and admin["reponses"].startswith("Chiffre fragile") and greffier["status"] == "ok"


def test_the_tables_of_a_page_are_not_in_the_data_folder():
    import redteam_salaires_metier as R
    assert not R.tables_ailleurs()


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the PR S2 tables (run the data workflow)")
def test_under_30s_of_the_civil_service_on_real_pages():
    """31 December 2026: Insee's under-30 means of the public sector, none where people in training weigh, one profession's never the whole job's."""
    from suptracker import metiers as MT
    con = duckdb.connect(str(REAL_DB), read_only=True)
    try:
        ecole, paix, sociologue, orientation, mouleur, agronome, avocat, auditeur, urbaniste, douanes, impots = (
            MT.detail(con, m)["salaires"] for m in ("MET.557", "MET.336", "MET.180", "MET.634", "MET.34", "MET.428", "MET.33", "MET.8305", "MET.407", "MET.59", "MET.7987"))
    finally:
        con.close()
    def public(x, pcs):
        return next(p for p in x["professions"] if p["pcs"] == pcs)["public"]["moins_30"]
    assert [round(v) for v in ecole["fourchette_moins_30_public"]] == [2343, 2343] and ecole["annees"]["public"] == 2024 and ecole["fourchette_moins_30"] is None
    assert round(public(paix, "531A")) == 2343 and public(paix, "533A") is None and paix["fourchette_moins_30_public"] is None       # one profession of three
    assert public(sociologue, "342H") is None and round(public(sociologue, "342G")) == 2086 and sociologue["fourchette_moins_30_public"] is None
    assert "doctorants" in next(p for p in sociologue["professions"] if p["pcs"] == "342H")["note"]
    assert public(orientation, "343A") is None and "en formation" in orientation["professions"][0]["note"]
    assert auditeur["lien"] == "insee" and public(auditeur, "333B") is None and "élèves inspecteurs" in auditeur["professions"][0]["note"]
    assert public(urbaniste, "333B") is None and [round(v) for v in urbaniste["fourchette_moins_30_public"]] == [2354, 2556]
    assert all(x["fourchette_moins_30_public"] is None and x["moins_30_retire"] == {"public": "333B"} and round(public(x, "451C")) == 2198 for x in (douanes, impots))   # the others' stay in the table
    assert "policiers adjoints" in paix["professions"][0]["note"] and "moins_30_retire" not in urbaniste
    assert mouleur["fourchette_moins_30"] is None and agronome["fourchette_moins_30"] is None                                     # the figure stays in the table
    assert [p["prive"]["moins_30"] is None for p in mouleur["professions"]] == [False, True]
    assert avocat["fourchette_moins_30"] is None and avocat["fourchette_moins_30_public"] is None


@pytest.mark.skipif(not (REAL_DB.exists() and _has(REAL_DB)), reason="real warehouse without the PR S2 tables (run the data workflow)")
def test_no_under_30_range_when_insee_has_none_for_the_jobs_own_profession():
    """31 December 2026: a conservateur du patrimoine never reads the attachés' under-30s; a préfet, whom no title of Insee names, is not guessed."""
    from suptracker import metiers as MT
    con = duckdb.connect(str(REAL_DB), read_only=True)
    try:
        conservateur, puer, pompier, prefet = (MT.detail(con, m)["salaires"] for m in ("MET.692", "MET.163", "MET.572", "MET.7928"))
    finally:
        con.close()
    assert [x["moins_30_absent"] for x in (conservateur, puer, pompier)] == ["351A", "431C", "533A"]
    assert all(x["fourchette_moins_30"] is None and x["fourchette_moins_30_public"] is None for x in (conservateur, puer, pompier))
    assert sum(p["public"]["moins_30"] is not None for p in conservateur["professions"]) == 4                                   # the others' stay in the table
    assert "moins_30_absent" not in prefet and [round(v) for v in prefet["fourchette_moins_30_public"]] == [2354, 2556]
