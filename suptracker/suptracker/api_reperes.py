"""The answers without a profile that the pages load whole: metadata, sources, calendar, lycées, jobs, towns, national overviews."""
from __future__ import annotations

import json

import duckdb
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response

from . import carte_suivie as CSV
from . import config
from . import filtres as FI
from . import apres as APRES
from . import interets as IN
from . import precomp as PC
from . import metiers as MT
from . import glossary as G
from . import evidence as EV
from . import calibration as CAL
from . import rapports as RP
from . import rupture as RUPT
from . import calendrier as CALR
from . import transports as TR
from . import aide as AIDE
from . import aides as AID
from . import robustesse as ROB
from . import carte as CA
from . import jury as JU
from . import appel as AP
from . import observatoire as OBS
from . import sources as SRC
from . import apres_juin as AJ
from .crosswalk import continuity_report
from .indicators import PEER_METRICS
from .schema import VOEUX_FIELDS
from .api_socle import app, _base, _body, _bytes_body, _con, _db_path, rows
from .api_methode import METHODOLOGY
from .api_recherche import _warm_search_index

_JURY: dict = {}


def _jury_meta() -> dict:
    con = _con().cursor()
    return CA.once(_JURY, CA._fingerprint(con), lambda: JU.meta(con))


_SOURCES: dict = {}


@app.get("/api/sources")
def sources_register():
    """The online sources « Qualité des données » lists, with the day we read each (RM5, 2026-12-06): served apart, never in
    /api/meta, which every page loads (with it the phone's search list went past VT6's 9 s budget). No parameter, shared cache.
    Without a warehouse: the list, without its dates."""
    try:
        con = _con().cursor()
        return CA.once(_SOURCES, CA._fingerprint(con), lambda: SRC.registre(con, RP.textes_path(_db_path())))
    except duckdb.OutOfMemoryException:                   # never an answer without the dates, kept a day by the CDN
        raise
    except Exception:  # noqa: BLE001
        return SRC.registre()


_TENUE: dict = {}


def _tenue() -> dict | None:
    """tenue.mesure, once a warehouse; None when it cannot be read: the page then says nothing about it."""
    from . import tenue as TE
    try:
        con = _con().cursor()
        return CA.once(_TENUE, CA._fingerprint(con), lambda: TE.mesure(con))
    except duckdb.OutOfMemoryException:                   # never an answer without it, kept a day by the CDN
        raise
    except Exception:  # noqa: BLE001  one sentence beside a zone, never the page itself
        return None


def _recente(illisible=None) -> int | None:
    """The campaign the fiches publish before the ministry's files (profil_officiel.recente), None when they publish none newer;
    `illisible` when the warehouse cannot be read: the home opens without it."""
    from . import profil_officiel as POF
    try:
        return POF.recente(_con().cursor())
    except Exception:  # noqa: BLE001  one sentence of the home, never the home itself
        return illisible


@app.get("/api/meta")
def meta():
    _warm_search_index()
    b = {r["key"]: r["value"] for r in rows("SELECT * FROM meta.build")}
    audit = rows("""SELECT session, canonical, upstream, status FROM meta.schema_audit
                    WHERE status IN ('missing', 'missing_file', 'alias', 'keyword') ORDER BY 1, 2""")
    return {
        "years": json.loads(b.get("years", "[]")),
        "built_at": b.get("built_at"),
        "manifest": json.loads(b.get("manifest", "{}")),
        "methodology": METHODOLOGY,
        "bulles": G.BULLES,                 # owner, 29 December 2026: the short text of each « i »; the method above is read whole on the glossary page
        "glossary": G.as_list(),
        "fields": {f.name: {"label": f.label, "stage": f.stage} for f in VOEUX_FIELDS},
        "peer_metrics": {k: {"label": v[2], "needs_n": v[1], "higher_is_more_selective": v[3]}
                         for k, v in PEER_METRICS.items()},
        "schema_audit": audit,
        "low_n_threshold": config.LOW_N_THRESHOLD,
        "filtres": FI.vocab(),             # sprint R3: one definition of every band, for the search and the map
        # owner, 2026-11-27: « Ce que regarde le jury », the five fields' cut points measured on the fiches' grids (once a warehouse)
        "jury": _jury_meta(),
        # audit PR 6: the services that help an adult go back to studies (aide.ADULTES, the same list as the help page)
        "reprise": {"intro": AIDE.ADULTES_INTRO, "verifie": AIDE.ADULTES_CHECKED, "services": AIDE.ADULTES},
        # PR T4 (owner, 2026-12-02): how often a « sécurité solide » stayed a sécurité the next campaign, MEASURED at build
        "solide": CAL.solide(_con().cursor()),
        "tenue": _tenue(),        # owner, 27 December 2026: how often a solid sécurité's rate held, per bac, type of formation and level of the rate
        # sprint A3 (owner, 2026-12-05): the indicators whose calculation changed, with what was measured at build
        "ruptures": RUPT.served(_con().cursor()),
        "fusions": CSV.lieux(_con().cursor()),   # owner, 2026-12-25: {another Parcoursup number of a formation: the formation's}
        "recente": _recente(),      # audit 10, PR 10: the campaign the fiches publish before the ministry's files
    }


@app.get("/api/verification")
def verification():
    """Latest ground-truth verification report written by scripts/verify_ground_truth.py."""
    path = _db_path().parent / "verification" / "verification.json"
    if not path.exists():
        raise HTTPException(404, "aucun rapport de vérification publié")
    rep = json.loads(path.read_text())
    return {k: rep.get(k) for k in ("generated_at", "overall", "n_failed_checks", "identities", "taux_raw",
                                    "taux_live", "structure")}


@app.get("/api/journey/persona")
def journey_persona():
    """Latest persona calibration report written by scripts/verify_persona.py."""
    path = _db_path().parent / "verification" / "persona.json"
    if not path.exists():
        raise HTTPException(404, "aucun rapport de calibration publié")
    return json.loads(path.read_text())


_RECO: dict = {}


def _reco_body(con) -> dict:
    """/api/reconnaissance as bytes, built and compressed once per warehouse (no parameter: the same for every visitor)."""
    import gzip
    import hashlib
    def build():
        raw = PC.json_bytes(PC.reconnaissance_payload(con), sort_keys=True)
        return {"json": raw, "gzip": gzip.compress(raw, 6, mtime=0), "etag": '"' + hashlib.sha256(raw).hexdigest()[:20] + '"'}
    return CA.once(_RECO, CA._fingerprint(con), build)        # one request builds it (sprint 3 load test)


@app.get("/api/comprendre")
def comprendre():
    """How far the lists were called and when the offers came, per type of diploma (latest campaign, published counts)."""
    return AP.by_type(_con().cursor())


@app.get("/api/observatoire")
def observatoire():
    """Observatoire (owner, 2026-11-19): trends per type of diploma, demand per académie, same-académie admits (no parameter)."""
    return OBS.build(_con().cursor())


LYCEE_FIELDS = ("uai", "nom", "commune", "academie", "academie_ips", "type", "secteur", "ips_etab", "ips_gt",
                "ips_national", "ips_academique", "rentree")
IVAL_FIELDS = ("session", "presents_total", "taux_reu_total", "va_reu_total", "taux_men_total", "va_men_total",
               "taux_acces_2nde", "va_acces_2nde")


@app.get("/api/lycees")
def lycees():
    """Sprint 4: every lycée with its context (IPS, IVAL), sent whole so the student's choice of
    lycée never reaches the server: the page searches and reads it locally. No parameter on purpose."""
    try:
        rows = _con().cursor().execute(f"SELECT {', '.join(LYCEE_FIELDS)} FROM ref.lycee ORDER BY uai").fetchall()
        ival = _con().cursor().execute(f"SELECT uai, {', '.join(IVAL_FIELDS)} FROM ref.lycee_ival ORDER BY uai, session DESC").fetchall()
    except duckdb.OutOfMemoryException:
        raise
    except duckdb.Error:   # warehouse built before sprint 4
        rows, ival = [], []
    by = {}
    for r in ival:
        v = dict(zip(IVAL_FIELDS, r[1:]))
        # same fixed rules as every other figure (evidence.grade): headcount, session age, official id (UAI)
        g, _ = EV.grade(v["taux_reu_total"], v["presents_total"], v["session"], "identifiant")
        by.setdefault(r[0], []).append([*r[1:], g])
    body = {"fields": LYCEE_FIELDS, "rows": [list(r) for r in rows], "ival_fields": (*IVAL_FIELDS, "fiabilite"), "ival": by}
    return JSONResponse(body, headers={"Cache-Control": "public, max-age=86400"})


@app.get("/api/calendrier")
def calendrier():
    """Sprint 22: the official Parcoursup calendar, read from the fetched PDFs (dates only where every version agrees)."""
    # audit 10, PR 11: the scholarship request's own window, as the cost card says it (aides.r_bourse, Service-public)
    b = (AID.national(_con().cursor()) or {}).get("bourse") or {}
    return {**CALR.calendar(), "bourse": {"annee": b["annee"], "demande": b["demande"], "source": b["source"], "dse": b["liens"]["dse"]}
            if b.get("demande") else None}


@app.get("/api/calendrier.ics")
def calendrier_ics(request: Request):
    """Sprint 22: the verified dates as all-day events, to add to a phone's calendar (none verified = 404: an empty
    VCALENDAR is not a valid file, review)."""
    cal = CALR.calendar()
    if not any(e["verifie"] for e in cal["evenements"]):
        raise HTTPException(404, "Les dates officielles n'ont pas pu être lues : vérifiez-les sur parcoursup.gouv.fr")
    return Response(CALR.ics(cal, _base(request)), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="parcoursup-{CALR.CAMPAGNE}.ics"'})


@app.get("/api/apres-juin")
def apres_juin():
    """PR 19 (owner, 2026-11-28): « Après le 1er juin »: the official calendar's admission dates and sentences, the official
    meaning of the answers (service-public, read by a fixed rule) and the measured repeat of complementary-phase admits.
    No parameter: shared cache."""
    return AJ.page(_con().cursor())


_JPO_AGENDA: dict = {}
JPO_EMPTY = {"aujourdhui": None, "saison": None, "n_formations": 0, "n_avec_date": 0, "evenements": [], "formations": {}, "concours": {}}


@app.get("/api/jpo/agenda")
def jpo_agenda(request: Request):
    """Every open day of the season (built at build, jpo.agenda), read once per warehouse; empty before the first build."""
    con = _con().cursor()
    return _body(request, con, _bytes_body(_JPO_AGENDA, con, lambda: PC.jpo_agenda_payload(con) or JPO_EMPTY))


_COMMUNES: dict = {}


@app.get("/api/communes")
def communes_liste(request: Request):
    """Sprint V2: every commune and its centre, for the distance from the student's town (computed in the browser, the
    town is never sent). No parameter, shared-cached."""
    con = _con().cursor()
    return _body(request, con, _bytes_body(_COMMUNES, con, lambda: PC.communes_payload(con)))


@app.get("/api/transports")
def transports_data():
    """Owner, 2026-11-18: the official TGV fares and station positions, the median fuel prices and the fixed hypotheses of the
    car estimate. No parameter (shared-cached): the page computes the trip from the student's town, which is never sent."""
    return TR.payload(_con().cursor())


@app.get("/api/reconnaissance")
def reconnaissance_liste(request: Request):
    """Sprint V1: the State-label badge and the tuition read on the fiche, for every formation whose fiche was read, sent
    whole so the lists (search, map, Mes vœux, comparator) show them without one request per formation. No parameter.
    Sprint V2: the same answer carries the formations of strong demand (tension.compact), one request for the lists.
    Sprint Vitesse: built once per warehouse, brotli when stored at build (precomp), else gzip."""
    con = _con().cursor()
    return _body(request, con, _reco_body(con))


@app.get("/api/metiers")
def metiers():
    """Sprint 12: every Onisep job with its search labels, sent whole so the page searches it locally: what a student
    looks for never reaches the server. No parameter on purpose."""
    return MT.catalogue(_con().cursor())


@app.get("/api/interets")
def interets():
    """« Je ne sais pas quoi faire » (owner, 2026-12-11): Onisep's centres d'intérêt, the jobs carrying them and the families
    of Parcoursup diplomas those jobs' studies start from. No parameter on purpose: what a student ticks stays in the browser."""
    return IN.payload(_con().cursor())


@app.get("/api/metiers-apres")
def metiers_apres():
    """« Quels métiers après chaque parcours ? » (owner, 2026-12-28): the diplomas of Parcoursup, the jobs they lead to and the hiring
    of young people since 2019. No parameter on purpose: what a student searches stays in the browser."""
    return APRES.payload(_con().cursor())


@app.get("/api/metiers-apres/codes")
def metiers_apres_codes():
    """Which of these diplomas each formation is, sent whole: the page places the student's own vœux first without sending them."""
    return APRES.codes(_con().cursor())


@app.get("/api/metier/{met_id}")
def metier(met_id: str):
    """Sprint 12: one job, its diplomas and the Parcoursup formations preparing them (the formation card read backwards)."""
    if not MT.MET_ID.match(met_id):
        raise HTTPException(422, "identifiant de métier invalide")
    d = MT.detail(_con().cursor(), met_id)
    if d is None:
        raise HTTPException(404, "métier inconnu")
    # robustesse 2035 (owner's PRD, 2026-11-16): an estimation of the model, precomputed at build, with its sources
    d["robustesse"] = ROB.for_metier(_con().cursor(), met_id)
    return d


@app.get("/api/continuity")
def continuity():
    return {"anchor": config.LATEST_YEAR, "rows": continuity_report(_con().cursor())}
