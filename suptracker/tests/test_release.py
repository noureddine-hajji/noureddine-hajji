"""Release guards: what is deployed is what was built, and no feature silently disappears."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

STATIC = ROOT / "suptracker" / "static"

# every shipped feature and the front-end entry point that renders it: removing one fails CI
FEATURE_ENTRY_POINTS = {
    "search": ("app.js", "function viewSearch"),
    "analytics": ("stats.js", "async function viewStats"),
    "feedback": ("app.js", "function feedbackBox"),
    "offer_timing": ("app.js", "function timingCard"),
    "offer_options": ("app.js", "function offerCard"),
    "bg_mention_bounds": ("app.js", "function bgCell"),
    "series_journey": ("app.js", "function stage1SeriesMatrix"),
    "plan_b": ("app.js", "async function loadPlanB"),
    "plan_b_parcours": ("app.js", "data-planb="),
    "licence_success": ("app.js", "function successCard"),
    "glossary": ("app.js", "function viewGlossaire"),
    "reliability": ("app.js", "function fiabBadge"),
    "lycee_profile": ("app.js", "function lyceeCard"),
    "repere": ("app.js", "function repereCell"),
    "but_success": ("app.js", "function butCard"),
    "master_success": ("app.js", "function masterCard"),
    "passerelles": ("app.js", "function passerellesCard"),
    "insertion": ("app.js", "function insertionCard"),
    "prevision": ("app.js", "function previsionCard"),
    "cereq": ("app.js", "function cereqCard"),
    "metiers": ("app.js", "function metiersCard"),
    "voeux": ("app.js", "async function viewVoeux"),
    "metier_formations": ("app.js", "async function viewMetier("),
    "referentiel_metiers": ("app.js", "function codesCard("),
    "emploi_2030": ("app.js", "function emploi2030Card("),
    "bmo_2026": ("app.js", "function bmoCard("),
    "ia_exposition": ("app.js", "function iaCard("),
    "licence_master": ("app.js", "function licenceMasterCard("),
    "seo_pages": ("app.js", "function pathRoute("),
    "doublettes": ("app.js", "function doubletteCard("),
    "rapports_publics": ("app.js", "function juryCard("),
    "carte": ("app.js", "function viewCarte("),
    "comprendre_appel": ("app.js", "async function viewComprendre("),
    "selectivite": ("app.js", "async function viewSelectivite("),
    "profil_visible": ("app.js", "const profileBar = {"),
    "formations_semblables": ("app.js", "function semblablesJuryCard("),
    "admis_neobac": ("app.js", "function admisBar("),
    "voie_rapport": ("app.js", "function pickVoie("),
    "reorientation": ("app.js", "async function viewReorientation("),
    "calendrier": ("app.js", "async function viewCalendrier("),
    "accompagner": ("app.js", "function viewAccompagner("),
    "premiere": ("app.js", "async function viewPremiere("),
    "liste_partagee": ("app.js", "async function viewListe("),
    "mon_profil": ("app.js", "async function viewProfil("),
    "navigation_parcours": ("app.js", "function explorerViews("),
    "taux_profil": ("app.js", "function profileRate("),
    "filtres_avances": ("app.js", 'const CARTE_R3 = ["capacite", "complementaire", "taux"];'),     # sprint H: the search page's dropdowns
    "cartes_resultats": ("app.js", "function carteCard("),
    "moyenne_continue": ("app.js", "function moyenneCard("),
    "moyenne_locale": ("app.js", "function relire("),
    "construire_ma_liste": ("app.js", "async function viewGuide("),
    "accessibilite": ("app.js", "function a11yAfterRoute("),
    "carte_recherche": ("app.js", "function carteSelection("),
    "parcours_metier": ("app.js", "function parcoursCard("),
    "reconnaissance_vie": ("app.js", "function coutCard("),
    "voie_pro_apprentissage": ("app.js", "function apprentiCard("),
    "financer_etudes": ("app.js", "function aidesCard("),
    "recherche_unique": ("app.js", "async function doSearch("),
    "observatoire": ("app.js", "async function viewObservatoire("),
    "comprendre_chiffres": ("app.js", "function viewChiffres("),
    "salaire_metier_tuile": ("app.js", "function metierSalaireTile("),
    "compte_a_rebours": ("app.js", "function calNext("),
    "kit_par_periode": ("app.js", "function kitPhase("),
    "page_diplome": ("app.js", "async function viewDiplome("),
}


def test_every_feature_is_still_shipped():
    missing = [f for f, (file, needle) in FEATURE_ENTRY_POINTS.items() if needle not in (STATIC / file).read_text()]
    assert not missing, missing


def test_every_feature_is_wired():
    js = (STATIC / "app.js").read_text()
    assert "${butCard(d.but)}" in js and "${masterCard(d.master)}" in js and "${passerellesCard(d.passerelles)}" in js and "${insertionCard(d.insertion)}" in js and "${previsionCard(d.prevision)}" in js and "${cereqCard(d.cereq, ownInsertion(d), d.observee && d.observee.emploi)}" in js and "${metiersCard(d.metiers)}" in js
    assert "loadPlanB(r.cod_aff_form)" in js and "${timingCard(r, d.history)}" in js and "${offerCard(r, d.apprentissage)}" in js and "${appelCard(d.appel)}" in js
    assert 'if (a === "stats") { const seq = routeSeq; await loadStatsJs(); if (seq !== routeSeq) return; return await viewStats(b); }' in js
    assert 'if (a === "voeux") return await viewVoeux()' in js and "${voeuButton(r.cod_aff_form, true)}" in js
    # R1: the jobs are one of the Explorer views (list, map, jobs), no longer a menu entry of their own
    assert 'href="#/voeux"' in (STATIC / "index.html").read_text() and 'carte: "#/carte", metiers: "#/metiers"' in js
    assert 'if (a === "metiers") return await viewMetiers(' in js
    assert "${decouvrirCard(d.immersion, d.handicap)}" in js and "${handicapCard(d.handicap)}" in js   # sprint 4
    assert js.count("  loadVerifier(ids, marker, {") == 3                                                # sprint 5, both Mes vœux views + A6's one-page sheet
    assert 'if (a === "une-page") return await viewUnePage();' in js and js.count("${juryListeCard(") == 2   # sprint A6
    assert 'if (a === "interets") return await viewInterets();' in js and '<a class="door door-wide" href="#/interets">' in js   # « Je ne sais pas quoi faire »
    assert 'if (a === "projet") return await viewProjet(b || "")' in js and '<a href="#/projet">Préparer mes projets de formation motivés</a>' in js
    assert "${codesCard(d.codes)}" in js and "${emploi2030Card(d.emploi2030)}" in js and "${bmoCard(d.bmo)}" in js and "${iaCard(d.ia)}" in js and "${licenceMasterCard(d.licence_master)}" in js
    # audit 8 pass 8 (speed): stats.js is loaded by the dashboard route only, never by the page shell
    assert "/static/stats.js" not in (STATIC / "index.html").read_text()
    assert "/static/stats.js${v ? `?v=${v}` : \"\"}" in js


def test_page_versions_its_assets_and_is_not_cached(monkeypatch):
    monkeypatch.setenv("SUPTRACKER_ANALYTICS", "off")
    from fastapi.testclient import TestClient

    from suptracker import api
    c = TestClient(api.app)
    r = c.get("/")
    refs = re.findall(r'(?:src|href)="(/static/[^"]+)"', r.text)
    assert refs and all("?v=" in u for u in refs), refs
    assert r.headers["cache-control"] in ("public, max-age=0, must-revalidate, s-maxage=86400", "no-cache")   # sprint 4: as every page the server writes; browsers revalidate
    v = c.get("/api/version")
    assert v.headers["cache-control"] == "no-store"
    body = v.json()
    assert set(body["features"]) >= {"plan_b", "series_journey", "offer_timing", "analytics"}
    assert all(f"?v={body['assets']}" in u for u in refs)


def test_commit_comes_from_the_platform(monkeypatch):
    from suptracker import api
    monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "abcdef1234567")
    assert api._commit() == "abcdef1"
