"""The zones and the student's list: « Où je me situe », the map and its cards, Plan B, « Mes vœux ». Nothing here records an event."""
from __future__ import annotations

import logging
from functools import lru_cache

import duckdb
from fastapi import Depends, HTTPException, Query, Request
from fastapi.responses import Response

from . import tables as TB
from . import admis as ADM
from . import avant as AV
from . import carte_suivie as CSV
from . import nouvelle as NV
from . import lps as LPSP
from . import config
from . import journey as J
from . import planb as PB
from . import voeux as VX
from . import voies as VO
from . import reorientation as RO
from . import precomp as PC
from . import garde as GD
from . import calibration as CAL
from . import vie as VIE
from . import apprentissage as APP
from . import jpo as JPO
from . import carte as CA
from . import jury as JU
from . import selectivite as SEL
from . import liste as LST
from . import apres_juin as AJ
from . import multiples as MU
from .api_socle import (
    app, _body, _con, _db_path, _direct, _dkey, _DUCK, DUCK_MEMORY, _journey_ready, _json_bytes, _mention, MENTION_PATTERN, MOYENNE,
    _occupe, rows, _voie_connue,
)


@app.get("/api/carte")
def carte_facets():
    """Sprint "Carte": every type of diploma and its mentions, with their counts (two-level filter)."""
    return CA.facets(_con().cursor())


@app.get("/api/carte/absentes")
def carte_absentes():
    """lot 1, PR 12: formations of the latest SIES campaign absent from the latest Parcoursup map (no parameter)."""
    return LST.absentes(_con().cursor())


@app.get("/api/carte/avant")
def carte_avant(cod: str):
    """Owner, 2026-12-22: « Ce qui existait avant » for a formation new on the newest Parcoursup map (no profile)."""
    cod = CSV.principal(_con().cursor(), cod)
    res = AV.lire(_con().cursor(), cod) if cod.isascii() and cod.isdigit() and len(cod) <= 9 else None
    return res or {"cod_aff_form": cod[:9], "genre": None, "formations": [], "autres": 0}     # nothing linked: an answer, not an error


@app.get("/api/frais")
def frais_signales():
    """Sprint A1: formations outside the paid contracts whose fiche prints a year's fee of at least `seuil` euros (no parameter)."""
    return VIE.signal(_con().cursor())


@app.get("/api/carte/formations")
def carte_formations(diplome: str, mention: str | None = None):
    """Sprint "Carte": the neutral layer of a type of diploma (and mention); no profile, no position."""
    res = CA.public(CA.formations(_con().cursor(), diplome, mention or None))
    if res is None:
        raise HTTPException(404, "type de diplôme inconnu")
    return {**res, "formations": ADM.mark(_con().cursor(), res["formations"], session=res["session"],
                                          only=lambda f: f.get("stats") is not False)}   # apprenticeship offers: no SIES figure


@app.get("/api/carte/couche")
def carte_couche(request: Request, partie: str = Query("base", pattern="^(base|details)$")):
    """Sprint Q3: the whole neutral layer of the map in one compact answer (carte.couche), built and compressed once per
    warehouse: "base" (the list, the map, the filters) then "details" (the cards); base + details = the same formations and
    values as /api/carte/formations for every type of diploma (red team VT1)."""
    con = _con().cursor()
    # audit 8, eighth pass (owner's decision 4): the answers this warehouse's build stored, when they are its own (same stamp)
    st = PC.stored(con, f"carte_couche_{partie}")
    return _body(request, con, st if st is not None else CA.couche(con, ADM.mark, partie))


# ---- sprint A2 « Tenir le pic »: the zones of the map are the site's heaviest answer (about 2 s and 180 MB for each request
# the CDN does not hold, measured on 2026-12-05) and depend on a coarse profile only. Before: any unknown parameter, any
# spelling of a specialty, any made-up diploma made an address the CDN had never seen and a full computation, with no bound on
# how many ran at once. Now: unknown or repeated parameters and unknown specialties are refused before any work (422, never
# cached); a type or mention no formation carries gets the empty answer at once; each coarse profile is computed once per
# warehouse and kept as bytes (garde.Memo, 24 MB at most); two computations at a time, the others wait their turn at most
# ZONES_WAIT seconds and are then told to retry (503, Retry-After, never cached). An answer read for an AVERAGE is personal:
# bounded the same way, never kept.
ZONES_BYTES, ZONES_PARALLEL, ZONES_WAIT = 24_000_000, 2, 8.0
ZONES_QUEUE = 8                  # requests waiting at once; one more is refused at once (each holds a worker thread, 40 in all)
ZONES_MEMO = GD.Memo(ZONES_BYTES, ZONES_PARALLEL, ZONES_WAIT, ZONES_QUEUE)
# /api/carte/chiffres reads the same rows for 40 codes at most (1 to 2 s, any set of codes a new address): bounded apart, so
# the cards' figures never take the zones' turns (red team of A2: 40 such requests held every route 11 s). Asked with POST since
# audit 10, so no shared cache answers any more: each formation's figures are kept here instead (`_chiffres_body`), 18 MB.
CHIFFRES_PARALLEL, CHIFFRES_WAIT, CHIFFRES_QUEUE = 3, 4.0, 6
CHIFFRES_GARDE = GD.Memo(18_000_000, CHIFFRES_PARALLEL, CHIFFRES_WAIT, CHIFFRES_QUEUE)
# Audit 10, PR 13 (sécurité 6): « Compléter ma liste » (up to 3 s) and « Où je me situe » (6 MB) ran without a bound. Answers of one
# student's list or average: bounded, never kept. With the zones', the figures' and the comparator's queues, at most 26 of the
# server's 40 threads can wait.
# Two at once (review of PR 13, measured on one processor): « Compléter » costs 2 s of it alone, so six at once took 21 s each, after
# the page had given up (15 s, API_WAIT_MS), for the same number of answers a minute. Keep wait + at once x cost under those 15 s.
LISTE_PARALLEL, LISTE_WAIT, LISTE_QUEUE = 2, 8.0, 6
LISTE_GARDE = GD.Memo(1, LISTE_PARALLEL, LISTE_WAIT, LISTE_QUEUE)
# Audit 11: « Mes vœux » and « Plan B » (0.1 to 0.2 s each) had no bound: 30 at once on one processor went over DuckDB's memory (up to
# 15 in 30 answered 500). One bound for both, never kept; whoever is refused is served by the page's own second request. With the
# other queues, at most 31 of the server's 40 threads can wait.
VOEUX_PARALLEL, VOEUX_WAIT, VOEUX_QUEUE = 12, 8.0, 5
VOEUX_GARDE = GD.Memo(1, VOEUX_PARALLEL, VOEUX_WAIT, VOEUX_QUEUE)


@app.get("/api/carte/zones", dependencies=[Depends(_voie_connue)])
def carte_zones(diplome: str = Query(..., min_length=1, max_length=200),
                mention_bac: str = Query(..., alias="mention_bac", pattern="^(sm|rattrapage|sansmention|ab|b|tb|tbf)$"),
                mention: str | None = Query(None, max_length=300), spe1: str | None = Query(None, max_length=40),
                spe2: str | None = Query(None, max_length=40),
                serie: str = Query("bg", pattern="^(bg|bt|bp)$"), moyenne: float | None = MOYENNE,
                lecture: str | None = Query(None, pattern="^(true|false|colonnes|prete)$"), voie: str | None = Query(None, max_length=120)):
    """Sprint "Carte": the zones of "Mon parcours" for these formations (journey.stage2 on their own types).
    R6 `lecture`: each zone with its reading ingredients, so the page reads it with the average it keeps
    (`colonnes`: the compact form the page asks, CA.colonnes; `true`: the plain one, for scripts; `prete`: the compact form is built
    and kept, and nothing is sent: the page asks it while the list downloads)."""
    prete = lecture == "prete"
    lecture = None if lecture == "false" else "colonnes" if prete else lecture
    _journey_ready()
    dkey = None
    if serie == "bg":
        if not spe1 or not spe2 or spe1 == spe2:
            raise HTTPException(422, "deux spécialités différentes sont requises")
        dkey = _dkey(spe1, spe2)
    # R5: "sm" was the map's old code for "sans mention", never accepted by stage 2 (the map showed no zone for it)
    band, moy = _mention("sansmention" if mention_bac == "sm" else mention_bac, moyenne)
    con = _con()
    vk = VO.valid(con.cursor(), serie, voie)              # audit 8 lot B: bac techno / pro zones read the student's own row
    key = CA.zone_key(con.cursor(), diplome, mention or None)
    if key is None:                  # no formation of this type (and mention): the empty answer, nothing computed or kept
        return CA.colonnes(CA.zones_vide(True)) if lecture == "colonnes" else CA.zones_vide(bool(lecture))

    def build() -> bytes:
        d = CA.zones(con.cursor(), key[0], key[1], dkey, band, serie, moy, lecture=bool(lecture), voie=vk)
        return _json_bytes(CA.colonnes(d) if lecture == "colonnes" else d)

    try:
        if moy is None and serie == "bg" and lecture == "colonnes" and vk is None \
                and (pret := CA.zones_pretes(con.cursor(), key, dkey, band)) is not None:
            return Response(b"{}" if prete else pret, media_type="application/json")   # joined from the build's pieces: no turn taken
        if moy is not None:
            body = ZONES_MEMO.run(build)
        else:
            body = ZONES_MEMO.get((CA._fingerprint(con.cursor()), _DUCK["epoch"]), (*key, dkey, band, serie, lecture, vk), build)
    except GD.Occupe:                                     # no turn in time: ask again
        return _occupe()
    except duckdb.OutOfMemoryException:                   # DuckDB's own limit reached: ask again, and say it in the logs
        logging.getLogger("suptracker").error("zones: DuckDB memory limit %s reached", DUCK_MEMORY)
        return _occupe()
    return Response(b"{}" if prete else body, media_type="application/json")


def _chiffres_body(cods: list[str], serie: str, dkey: str | None, band: str | None) -> bytes:
    """Audit 10, PR 13 (ingénierie 4): the figures of 40 cards took 1.5 s, and each set of codes was a new answer. They are kept PER
    formation (figure, reading ingredients) for one coarse profile, as the comparator's columns: a request computes the missing ones only,
    in one turn, and takes none when all are known. A code of no formation is never kept: made-up codes would fill the memory."""
    con, stamp = _con(), (CA._fingerprint(_con().cursor()), _DUCK["epoch"])

    def lus() -> dict:
        return {c: CHIFFRES_GARDE.peek(stamp, (c, serie, dkey, band)) for c in cods}

    def calcule() -> dict:
        got = lus()                                   # another request may have read them while this one waited its turn
        if manque := [c for c in cods if got[c] is None]:
            d = CA.chiffres(con.cursor(), manque, serie, dkey, band)
            lec = d.get("lectures") or {}
            for c in manque:
                got[c] = b"\0".join(_json_bytes(x[c]) if c in x else b"" for x in (d["chiffres"], lec))
                if got[c] != b"\0":
                    CHIFFRES_GARDE.keep(stamp, (c, serie, dkey, band), got[c])
        return got

    got = lus()
    if any(v is None for v in got.values()):
        got = CHIFFRES_GARDE.run(calcule)

    def bloc(i: int) -> bytes:
        return b"{" + b",".join(b'"%s":%s' % (c.encode(), p) for c in cods if (p := got[c].split(b"\0")[i])) + b"}"
    tete = _json_bytes({"session": CSV._latest(con.cursor()), "serie": serie, "doublette": dkey})[:-1]
    return tete + b',"chiffres":' + bloc(0) + (b',"lectures":' + bloc(1) if band else b"") + b"}"


@app.get("/api/carte/chiffres")
def carte_chiffres(codes: str = Query(..., max_length=600), serie: str = Query("bg", pattern="^(bg|bt|bp)$"),
                   spe1: str | None = None, spe2: str | None = None,
                   mention_bac: str | None = Query(None, pattern="^(sansmention|ab|b|tb|tbf)$")):
    """R9: for one page of the map's list (at most 40 codes), the figure for the student's doublette or line, exactly as
    Mes vœux shows it; bac techno / pro: the report's lines, the page picks its own. A coarse profile only (no average, no
    académie, no route key: the cards read only `lec` from the ingredients, which the route key does not change), like
    /api/carte/zones."""
    _journey_ready()
    dkey = None
    if serie == "bg":
        if not spe1 or not spe2 or spe1 == spe2:
            raise HTTPException(422, "deux spécialités différentes sont requises")
        dkey = _dkey(spe1, spe2)
    try:
        # sprint FV: with the mention band, also the cards' reading ingredients for these codes (no average: a coarse profile)
        cods = CA.chiffres_codes(codes.split(","))        # refused before any turn is taken
        return Response(_chiffres_body(cods, serie, dkey, mention_bac), media_type="application/json")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except GD.Occupe:
        return _occupe()
    except duckdb.OutOfMemoryException:
        logging.getLogger("suptracker").error("chiffres: DuckDB memory limit %s reached", DUCK_MEMORY)
        return _occupe()


@app.get("/api/selectivite")
def selectivite(diplome: str, mention: str | None = None):
    """The "vraie sélectivité" matrix of a type of diploma (and mention): access rate x share of admits with "Bien" or better."""
    res = SEL.points(_con().cursor(), diplome, mention or None)
    if res is None:
        raise HTTPException(404, "type de diplôme inconnu")
    return res


@app.get("/api/journey/vocab")
def journey_vocab():
    _journey_ready()
    nat = rows("""SELECT doublette_key, sum(candidats) AS candidates, sum(acceptations) AS accepted
                  FROM mart.spe_filiere WHERE type_key = ? GROUP BY 1 ORDER BY 3 DESC""", [J.NATIONAL_TYPE])
    acads = [r["acad_mies"] for r in rows("""SELECT DISTINCT acad_mies FROM core.formation_year
               WHERE session = (SELECT max(session) FROM core.formation_year) AND acad_mies IS NOT NULL ORDER BY 1""")]
    return {"specialties": [{"code": k, "label": v, "short": J.SPECIALTY_SHORT[k]} for k, v in J.SPECIALTIES.items()],
            # R5: the six bands the student picks (rattrapage = the bottom of "sans mention"), with their marks
            "mentions": [{"code": "rattrapage", "label": "Bac au rattrapage (8 à 10)", "min": 8, "max": 10}]
                        + [{"code": m, "label": J.MENTION_LABEL[m], "min": J.BANDS[m][0] if m != "sansmention" else 10,
                            "max": J.BANDS[m][1]} for m in J.MENTIONS],
            "bandes": {m: {"min": lo, "max": hi, "centre": mid} for m, (lo, hi, mid) in J.BANDS.items()},
            "sigma": J.BAND_SIGMA,
            "series": [{"code": k, "label": v} for k, v in J.SERIES_LABEL.items()],
            "academies": acads, "doublettes": nat, "zone_rules": J.ZONE_RULES, "gate_rules": J.GATE_RULES,
            "voies": VO.choices(_con().cursor())}      # sprint 20: techno series + specialties, bac pro specialties the reports detail


@app.get("/api/journey/stage1", dependencies=[Depends(_voie_connue)])
def journey_stage1(spe1: str | None = None, spe2: str | None = None,
                   serie: str = Query("bg", pattern="^(bg|bt|bp)$")):
    _journey_ready()
    if serie != "bg":                    # B4: no specialties for bac technologique / professionnel
        return _sante(J.stage1_series(_con().cursor(), serie))
    if not spe1 or not spe2:
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    res = J.stage1(_con().cursor(), _dkey(spe1, spe2))
    if not res["national"] or not res["national"]["candidates"]:
        raise HTTPException(404, f"Paire de spécialités absente des données SIES {config.years_span()}")
    return _sante(res)


def _sante_completer(res: dict) -> dict:
    """« Compléter ma liste »: a PASS or L.AS group finds nothing because it left the map, not because it was too selective."""
    if any(g.get("fili") in LPSP.SANTE_FILI for g in res["filieres"]) and LPSP.sante_remplacee(_con().cursor()):
        res["filieres"] = [{**g, "lps": True} if g.get("fili") in LPSP.SANTE_FILI else g for g in res["filieres"]]
    return res


def _sante(res: dict) -> dict:
    """Owner, 2026-12-27: « Où je me situe » sent students to 287 PASS and 513 L.AS that Parcoursup no longer lists: the rows the
    Licence Portail Santé replaces are named, and the page prints the owner's sentence in place of their button."""
    return {**res, "lps": list(LPSP.SANTE_TYPES) if LPSP.sante_remplacee(_con().cursor()) else []}


@app.get("/api/journey/stage2", dependencies=[Depends(_voie_connue)])
def journey_stage2(type: str, mention: str | None = Query(None, pattern=MENTION_PATTERN),
                   spe1: str | None = None, spe2: str | None = None,
                   serie: str = Query("bg", pattern="^(bg|bt|bp)$"),
                   academie: str | None = None, sex: str | None = Query(None, pattern="^[FM]$"),
                   moyenne: float | None = MOYENNE, voie: str | None = Query(None, max_length=120)):
    _journey_ready()
    if serie == "bg" and (not spe1 or not spe2):
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    dkey = _dkey(spe1, spe2) if serie == "bg" else None
    given, acad = moyenne, _academie(academie)
    mention, moyenne = _mention(mention, moyenne, default=None)
    try:
        return LISTE_GARDE.run(lambda: _stage2(dkey, mention, type, acad, sex, serie, moyenne, voie, given))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except GD.Occupe:
        return _occupe()


@lru_cache(maxsize=1)
def _academies(db: str) -> frozenset:
    return frozenset(r["acad_mies"] for r in rows("SELECT DISTINCT acad_mies FROM core.formation_year WHERE acad_mies IS NOT NULL"))


def _academie(nom: str | None) -> str | None:
    """Audit 14: an académie the ministry's files never named is refused (422). Each invented value was a new answer to compute, kept apart by
    the edge cache; the names of all campaigns count (« Besançon » and « Besancon »), and none is « no académie »."""
    if not nom:
        return None
    if nom not in _academies(str(_db_path())):
        raise HTTPException(422, "académie inconnue")
    return nom


def _stage2(dkey, mention, type, academie, sex, serie, moyenne, voie, given) -> Response:
    res = J.stage2(_con().cursor(), dkey, mention, type, academie, sex, serie=serie, moyenne=moyenne,
                   voie=VO.valid(_con().cursor(), serie, voie))        # audit 8 lot B: the zone reads the student's own row
    # owner, 2026-12-22 (carte_suivie): the formations off the newest Parcoursup map leave the list (their page stays reachable)
    gone = set(CSV.retirees(_con().cursor()))
    if gone and isinstance(res.get("formations"), list):
        res["formations"] = [f for f in res["formations"] if f.get("cod_aff_form") not in gone]
    for f in res["formations"]:                 # 31 December 2026: each row named, and marked when it charges fees, as its search card
        f.update(CA.nom_carte(f))
    res["calibration"] = CAL.summary(_con().cursor())
    if not (res["calibration"] or {}).get("passee"):       # ranges for a campaign already over are neither read nor sent (J.public_stage2)
        CAL.attach(_con().cursor(), res, mention, continuous=moyenne is not None)
    res["moyenne"] = given                       # R5 (review): the student's own average, never the rattrapage's implicit 10
    return _direct(J.public_stage2(res))


@app.get("/api/planb")
def planb_prive(cod: str = Query(..., max_length=9), mention: str | None = Query(None, pattern=MENTION_PATTERN),
                serie: str = Query("bg", pattern="^(bg|bt|bp)$"), spe1: str | None = None, spe2: str | None = None,
                academie: str | None = Query(None, max_length=80), include_paid: bool = False, moyenne: float | None = MOYENNE,
                pool: bool = False, voie: str | None = Query(None, max_length=120)):
    """Audit 8 fifth pass (owner, lot G; privacy page: « jamais une formation de votre liste dans une adresse »): the page asks
    Plan B with POST (PRIVE_ROUTES), the code in the body beside the profile. Same answer as /api/planb/<code>."""
    return planb(cod, mention=mention, serie=serie, spe1=spe1, spe2=spe2, academie=academie, include_paid=include_paid,
                 moyenne=moyenne, pool=pool, voie=voie)


@app.get("/api/planb/{cod}", dependencies=[Depends(_voie_connue)])
def planb(cod: str, mention: str | None = Query(None, pattern=MENTION_PATTERN),
          serie: str = Query("bg", pattern="^(bg|bt|bp)$"), spe1: str | None = None, spe2: str | None = None,
          academie: str | None = Query(None, max_length=80), include_paid: bool = False, moyenne: float | None = MOYENNE,
          pool: bool = False, voie: str | None = Query(None, max_length=120)):
    """Plan B: the same programme elsewhere, more accessible for the student's profile.
    R6 `pool`: the candidates with their reading ingredients, for the page that keeps the average (planb.plan_b)."""
    _journey_ready()
    if not cod.isdigit() or len(cod) > 9:
        raise HTTPException(422, "code formation invalide")
    academie = _academie(academie)
    cod = CSV.principal(_con().cursor(), cod)
    if serie == "bg" and (not spe1 or not spe2):
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    dkey = _dkey(spe1, spe2) if serie == "bg" else None
    try:
        band, moy = _mention(mention, moyenne)
        return {**VOEUX_GARDE.run(TB.reponse_unique(lambda: PB.plan_b(_con().cursor(), cod, serie=serie, dkey=dkey, mention=band, academie=academie,
                                                    include_paid=include_paid, moyenne=moy, pool=pool,
                                                    voie=VO.valid(_con().cursor(), serie, voie)))),
                "moyenne": moyenne}   # R5 (review): the average given
    except GD.Occupe:
        return _occupe()
    except LookupError as exc:
        if NV.vue(_con().cursor(), cod):           # audit 10, PR 2: nothing to compare yet: an answer, never an error
            return {"status": "non_disponible", "reason": "cette formation n'a pas de chiffres du ministère, sans zone à comparer", "target": None, "moyenne": moyenne}
        raise HTTPException(404, str(exc)) from None


@app.get("/api/voeux")
def voeux(ids: str = Query("", max_length=299), mention: str | None = Query(None, pattern=MENTION_PATTERN),
          serie: str = Query("bg", pattern="^(bg|bt|bp)$"), spe1: str | None = None, spe2: str | None = None,
          academie: str | None = Query(None, max_length=80), voie: str | None = Query(None, max_length=120),
          moyenne: float | None = MOYENNE):
    """Sprint 11, "Mes vœux": the student's list read for the current profile. No analytics event: the list
    of formations a student considers is never counted or stored here."""
    _journey_ready()
    if serie == "bg" and (not spe1 or not spe2):
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    dkey = _dkey(spe1, spe2) if serie == "bg" else None
    try:
        band, moy = _mention(mention, moyenne)
        res = VOEUX_GARDE.run(TB.reponse_unique(lambda: VX.evaluate(_con().cursor(), ids.split(","), serie=serie, dkey=dkey, mention=band,
                                                  academie=academie or None, voie=VO.valid(_con().cursor(), serie, voie), moyenne=moy)))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except GD.Occupe:
        return _occupe()
    marked = _with_groups(ADM.mark(_con().cursor(), res["voeux"], session=res["session"], only=lambda v: v["status"] == "ok"))
    return {**res, "moyenne": moyenne,                  # R5 (review): the average given, never the rattrapage's implicit 10
            "voeux": marked, "n_voeux": MU.compte(marked)}


def _with_groups(voeux: list[dict]) -> list[dict]:
    """Audit PR 8: each row carries the vœu multiple its fiche names (multiples.py), in NEW dicts, so the page counts the list
    in Parcoursup vœux (`vxCompte`) in its headings, like the « Avant de confirmer » card."""
    codes = [v["cod_aff_form"] for v in voeux]
    groups, para = MU.of_codes(_con().cursor(), codes), MU.paramedical(_con().cursor(), codes)
    # sprint A6 (owner, 2026-12-06): the weights the fiche's jury gives to its five fields, as published (jury.CHAMPS order;
    # None = no verified grid), read across the list by « Ce que regardent les jurys de ma liste » and the one-page list
    jw = JU.of_codes(_con().cursor(), codes)
    sante = LPSP.sante_remplacee(_con().cursor())       # owner, 2026-12-27: a list that holds a PASS or an L.AS names the LPS, once
    return [{**v, **({"lps": True} if sante and v.get("fili") in LPSP.SANTE_FILI else {}), "voeu_multiple": groups.get(v["cod_aff_form"]), "paramedical": para.get(v["cod_aff_form"]), "jury": jw.get(v["cod_aff_form"])} for v in voeux]


@app.get("/api/reorientation")
def reorientation(diplome: str, mention: str | None = None):
    """Sprint 21: every formation of a type of diploma (and mention), latest campaign, with the figures of a candidate who is
    not in terminale (estimated access, published share of other admits). No profile, no position: the page sorts by académie."""
    res = RO.listing(_con().cursor(), diplome, mention or None)
    if res is None:
        raise HTTPException(404, "type de diplôme ou mention inconnus")
    return res


@app.get("/api/apres-juin/voeux")
def apres_juin_voeux(ids: str = Query("", max_length=299)):
    """PR 19: the names of the list's vœux and whether their own page shows how far their list was called. The list's codes
    only: never shared-cached, no analytics event (like /api/voeux)."""
    try:
        cods = [] if not ids else VX.clean_ids(ids.split(","))
    except ValueError as exc:                     # an invalid or oversized list: a 422, never a 500
        raise HTTPException(422, str(exc)) from exc
    return AJ.voeux(_con().cursor(), CSV.principaux(_con().cursor(), cods))


@app.get("/api/liste/verifier")
def liste_verifier(ids: str = Query("", max_length=299)):
    """Sprint 5 (owner, 2026-11-21): what SupCompass can check on the list before the Parcoursup deadlines (liste.py): is each
    vœu in the latest map of formations, does its label name a common entrance exam, is it an apprenticeship formation. The
    list's codes only: never shared-cached, no analytics event (like /api/voeux)."""
    try:
        cods = VX.clean_ids(ids.split(","))
    except ValueError as exc:                     # an invalid or oversized list: a 422, never a 500
        raise HTTPException(422, str(exc)) from exc
    return LST.verifier(_con().cursor(), CSV.principaux(_con().cursor(), cods))


@app.get("/api/apprentissage/voeux")
def apprentissage_voeux(ids: str = Query("", max_length=200)):
    """PR 18 (owner, 2026-11-28): « Mes vœux en apprentissage », the student's SEPARATE list of apprenticeship offers of the
    latest map (apprentissage.voeux): no zone, no rate, the offer's Parcoursup page, the official contract sentences and
    minimum-pay table. The list's codes only: never shared-cached, no analytics event (like /api/voeux)."""
    try:
        cods = VX.clean_ids(ids.split(",")) if ids else []
        if len(cods) > APP.MAX_IDS:
            raise ValueError(f"{APP.MAX_IDS} vœux en apprentissage au maximum")
    except ValueError as exc:                     # an invalid or oversized list: a 422, never a 500
        raise HTTPException(422, str(exc)) from exc
    return APP.voeux(_con().cursor(), cods)


# PR 16 (owner, 2026-11-27): « Portes ouvertes et webinaires » of the student's list (codes only, no-store, no event) and of
# the whole season (« près de chez moi »: no parameter, shared-cached; the town and the distance stay in the browser)
def _jpo_codes(ids: str) -> list[str]:
    try:
        return CSV.principaux(_con().cursor(), VX.clean_ids(ids.split(",")))
    except ValueError as exc:                     # an invalid or oversized list: a 422, never a 500
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/jpo/liste")
def jpo_liste(ids: str = Query("", max_length=299)):
    """The open days and webinars of the list's formations and of their concours (jpo.for_list: the formation page's rules)."""
    return JPO.for_list(_con().cursor(), _jpo_codes(ids))


@app.get("/api/jpo/liste.ics")
def jpo_liste_ics(ids: str = Query("", max_length=299)):
    """The same coming dates as an .ics file (all-day events, each with its source and « à vérifier »)."""
    lst = JPO.for_list(_con().cursor(), _jpo_codes(ids))
    return Response(JPO.ics_list(lst), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="portes-ouvertes-ma-liste.ics"'})


@app.get("/api/reorientation/voeux")
def reorientation_voeux(ids: str = Query("", max_length=299)):
    """Sprint 21: the student's list read for a candidate outside terminale (no zone, no Plan B). No analytics event."""
    try:
        cods = VX.clean_ids(ids.split(","))
    except ValueError as exc:                     # an invalid or oversized list: a 422, never a 500 (red team E3)
        raise HTTPException(422, str(exc)) from exc
    cods = CSV.principaux(_con().cursor(), cods)
    blocks = RO.for_codes(_con().cursor(), cods)
    # audit 8 seventh pass (Léa): a shared list without a profile showed two Lyon 2 licences under one name: the parcours too
    meta = {r["cod_aff_form"]: r for r in rows("""SELECT cod_aff_form, g_ea_lib_vx AS etablissement, lib_for_voe_ins AS formation,
        fil_lib_voe_acc AS filiere, lib_comp_voe_ins AS complement, ville_etab AS ville, acad_mies AS academie, contrat_etab, fili,
        form_lib_voe_acc, detail_forma FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
        AND list_contains(?, cod_aff_form)""", [cods])} if cods else {}
    for r in meta.values():                       # PR T5: Plan B's paid rule, the one badge of every list
        r["paid"] = PB.paid({"contrat_etab": r.pop("contrat_etab")})
        # audit 8 eighth pass (Léa): the full SIES label printed « Université … – Université … - Licence - … (code …) » and two Lyon 2
        # licences read alike: the complement cleaned by Plan B's one rule (complement_of), as /api/voeux serves it
        r["complement"] = PB.complement_of({"lib_comp_voe_ins": r.get("complement"), "g_ea_lib_vx": r.get("etablissement"),
                                            "fili": r.get("fili"), "fil_lib_voe_acc": r.get("filiere"),
                                            "form_lib_voe_acc": r.pop("form_lib_voe_acc"), "detail_forma": r.pop("detail_forma")})
    session = rows("SELECT max(session) AS s FROM core.formation_year")[0]["s"]
    voeux = _with_groups([{"cod_aff_form": c, "status": "ok", **meta[c], "reorientation": blocks.get(c)} if c in meta
                          else NV.vue(_con().cursor(), c) or {"cod_aff_form": c, "status": "absente"} for c in cods])
    carte = LST.absentes(_con().cursor())
    if carte.get("retirees"):
        absents = set(carte["codes"])
        for v in voeux:
            if v["status"] == "ok" and v["cod_aff_form"] in absents:
                v["hors_carte"] = carte["carte_session"]
    VX.dater(_con().cursor(), voeux)                # audit 10, PR 4: the 2026 rate beside the official one, as on the search card
    return {"session": session, "min_candidats": RO.MIN_CANDIDATS, "voeux": voeux, "n_voeux": MU.compte(voeux)}


@app.get("/api/voeux/completer")
def voeux_completer(ids: str = Query("", max_length=299), mention: str | None = Query(None, pattern=MENTION_PATTERN),
                    serie: str = Query("bg", pattern="^(bg|bt|bp)$"), spe1: str | None = None, spe2: str | None = None,
                    academie: str | None = Query(None, max_length=80), paid: int = Query(0, ge=0, le=1),
                    voie: str | None = Query(None, max_length=120),   # audit 8 lot B: the zones read the student's own row
                    moyenne: float | None = MOYENNE, pool: bool = False, plus: bool = False):
    """"Compléter ma liste": when the list has no sure safety, safety vœux of the same filières (Plan B's rules). Same
    inputs as /api/voeux, no analytics event, never shared-cached. `plus` (audit 8 third pass): the student opened the folded
    card of a list that already has a sure safety: the suggestions are read all the same."""
    _journey_ready()
    if serie == "bg" and (not spe1 or not spe2):
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    dkey = _dkey(spe1, spe2) if serie == "bg" else None
    try:
        band, moy = _mention(mention, moyenne)
        return _sante_completer(LISTE_GARDE.run(TB.reponse_unique(lambda: VX.completer(_con().cursor(), ids.split(","), serie=serie, dkey=dkey, mention=band,
                                                    academie=academie or None, include_paid=bool(paid), moyenne=moy, pool=pool,
                                                    voie=VO.valid(_con().cursor(), serie, voie), plus=plus))))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    except GD.Occupe:
        return _occupe()
