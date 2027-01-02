"""One formation: its page, its history, the comparator, the texts of its fiche, the figures of its filière."""
from __future__ import annotations

import duckdb
from fastapi import HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response

from . import tables as TB
from . import admis as ADM
from . import carte_suivie as CSV
from . import nouvelle as NV
from . import lps as LPSP
from . import config
from . import planb as PB
from . import voeux as VX
from . import reorientation as RO
from . import success as SU
from . import observee as OBSV
from . import poursuite as PO
from . import passerelles as PA
from . import licence_master as LM
from . import bachelor as BA
from . import insertion as INS
from . import salaires as SAL
from . import garde as GD
from . import cereq as CQ
from . import doublettes as DBL
from . import semblables as SB
from . import grilles as GR
from . import criteres as CRT
from . import reconnaissance as RC
from . import vie as VIE
from . import tension as TS
from . import taux_bas as TBAS
from . import apprentissage as APP
from . import aides as AID
from . import jpo as JPO
from . import robustesse_formation as ROBF
from . import rapports as RP
from . import evolution as EVO
from . import carte as CA
from . import appel as AP
from . import onisep as ON
from . import prevision as PV
from . import projet as PRJ
from . import liste as LST
from . import diplomes as DIP
from . import multiples as MU
from . import handicap as HA
from . import quotas as QU
from . import immersion as IMM
from .crosswalk import INFERRED
from .indicators import PEER_METRICS
from .schema import FIELD_BY_NAME, MENTION_FIELDS, SERIES_FIELDS
from .api_socle import app, Campagne, _con, _direct, _DUCK, _json_bytes, _occupe, rows


def _record(cod: str, session: int | None) -> dict:
    sql = """SELECT fy.*, l.lineage_id, l.lineage_confidence, l.lineage_years
             FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)
             WHERE fy.cod_aff_form = ?"""
    params: list = [cod]
    if session:
        sql += " AND fy.session = ?"
        params.append(session)
    r = rows(sql + " ORDER BY fy.session DESC LIMIT 1", params)
    if not r:
        raise HTTPException(404, f"formation {cod} introuvable" + (f" en {session}" if session else ""))
    return r[0]


def _warnings(rec: dict, peers: list[dict] | None = None) -> list[dict]:
    w = []
    if rec["low_n_flag"]:
        w.append({"code": "low_n", "text": f"Peu d'admis ({rec['acc_tot']}) : les parts d'admis par bac, par mention ou par "
                  "origine reposent sur trop peu d'élèves, et la formation n'entre pas dans les comparaisons avec sa filière."})
    if TBAS.avis(rec):          # owner, 2026-12-26: the ministry's rate stays as published, the page says that it reads too low
        w.append({"code": "taux_bas", "text": TBAS.avis(rec)})
    if rec["subwish_flag"]:
        w.append({"code": "subwish", "text": "Sous-vœu de vœu multiple / concours commun : les "
                  "effectifs de vœux sont partagés avec d'autres formations, et ne sont pas additionnables."})
    if rec.get("series_sum_mismatch") or rec.get("mention_sum_mismatch"):
        w.append({"code": "sies_identity", "text": "Incohérence dans l'export SIES : la décomposition par "
                  + ("série" if rec.get("series_sum_mismatch") else "mention")
                  + " ne s'additionne pas exactement aux admis nouveaux bacheliers. Données reprises telles quelles."})
    if rec["lineage_confidence"] == INFERRED:
        w.append({"code": "lineage", "text": "Historique reconstitué avec au moins un appariement inféré "
                  "(changement de code formation)."})
    if peers and any(p["unstable"] for p in peers if p["n_peers"]):
        w.append({"code": "peers", "text": f"Moins de {config.MIN_PEERS} formations comparables "
                  "pour certains indicateurs : percentiles instables."})
    return w


def _grouped(rec: dict) -> dict:
    stages: dict[str, dict] = {"candidates": {}, "ranked_offered": {}, "admitted": {}, "indicator": {}}
    for name, f in FIELD_BY_NAME.items():
        if f.stage:
            stages[f.stage][name] = rec.get(name)
    return stages


def formation(cod: str, session: int | None = None) -> dict:
    with TB.une_reponse():          # audit 12, lot 2: the blocks below ask the warehouse the same things many times over
        return _formation(cod, session)


# 30 December 2026: the page of a formation (0.3 s, 130 KB) had no bound of its own. With many pages opened at once, some
# were refused, others came after the page had given up, and the rest of the site waited. Three at a time now (two: slower; four: no
# faster, and « Mes vœux » slower beside them); two students opening the same formation share one reading. The others wait in threads of
# their own (garde.Fils), not in the 40 the rest of the site answers with, and at most FORMATION_WAIT seconds: with the reading itself,
# under the 15 s the page waits (API_WAIT_MS); whoever is refused is asked again by the page. Nothing is kept: the CDN already keeps
# each answer a day (cache.PUBLIC), and 8 MB would hold 60 formations of 14,000.
FORMATION_PARALLEL, FORMATION_WAIT, FORMATION_QUEUE = 3, 10.0, 40
FORMATION_GARDE = GD.Memo(1, FORMATION_PARALLEL, FORMATION_WAIT, FORMATION_QUEUE)
FORMATION_FILS = GD.Fils("fiche", FORMATION_PARALLEL + FORMATION_QUEUE)


@app.get("/api/formation/{cod}")
async def formation_route(cod: str, session: Campagne = None):
    def lire() -> bytes:
        return FORMATION_GARDE.get(_DUCK["epoch"], (cod, session), lambda: _direct(formation(cod, session)).body)

    try:
        return Response(await FORMATION_FILS.appeler(lire), media_type="application/json")
    except GD.Occupe:                                     # no turn in time: ask again (DuckDB's own limit: api_serveur, the same answer)
        return _occupe()


def _formation(cod: str, session: int | None):
    cod = CSV.principal(_con().cursor(), cod)
    try:
        rec = _record(cod, session)
    except HTTPException:
        n = NV.page(_con().cursor(), cod)          # audit 10, PR 2: new on the newest map, no ministry record yet: its own short page
        if n is None:
            raise
        return n
    vie = VIE.for_formation(_con().cursor(), rec["cod_aff_form"])
    peers = rows("""SELECT r.metric, r.value, r.in_reference, r.peer_percentile, d.n_peers, d.p10, d.p25, d.p50, d.p75, d.p90,
                           d.unstable FROM mart.peer_rank r LEFT JOIN mart.peer_distribution d
                             ON d.session = r.session AND d.metric = r.metric AND d.fil_lib_voe_acc IS NOT DISTINCT FROM r.fil_lib_voe_acc
                           WHERE r.session = ? AND r.cod_aff_form = ?""",
                 [rec["session"], rec["cod_aff_form"]])
    order = list(PEER_METRICS)
    peers.sort(key=lambda p: order.index(p["metric"]))
    school_level = BA.niveau(rec.get("fili"), rec.get("fil_lib_voe_acc"))
    observed = OBSV.for_formation(_con().cursor(), str(rec["cod_aff_form"]), rec.get("fili"),
                                  rec.get("fil_lib_voe_acc"), rec.get("form_lib_voe_acc"))
    bachelor = BA.for_formation(_con().cursor(), str(rec["cod_aff_form"]), rec.get("fili"), school_level,
                                observed) if school_level else None
    return {"record": rec, "stages": _grouped(rec), "peers": peers, "admis": ADM.repartition(rec),
            "reorientation": RO.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            "history": _annees(rec["lineage_id"]), "warnings": _warnings(rec, peers),
            "success": SU.for_formation(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab")),
            "but": _but_block(rec),
            "master": PO.master_for_formation(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab")),
            "passerelles": PA.for_licence(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab")),
            "licence_master": LM.for_licence(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab")),
            "insertion": _insertion_block(rec),
            # PR S1 (owner, 2026-12-01): what the graduates earned (InserSup, as published); the Céreq figure stays in "cereq"
            "salaires": SAL.for_formation(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab")),
            "prevision": PV.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            "cereq": None if bachelor else CQ.for_formation(_con().cursor(), rec["cod_aff_form"]),
            "metiers": ON.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # sprint "Doublettes": per route for this formation, per doublette for its group (national); the profile
            # picks the student's row in the browser, it is never sent
            "doublettes": DBL.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            # sprint "Rapports publics": this formation's own report (doublettes as published, the jury's criteria and texts)
            "rapport": RP.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            # owner, 2026-12-19: the next campaign's report (SIES not published yet), its rates computed as the official ones
            "suivant": RP.profil_suivant(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            "campagne_suivante": RP.campagne_suivante(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            "fiche_suivante": _fiche_suivante_block(rec),
            # owner, 2026-12-05: the diploma page(s) listing this formation (latest campaign only; two for a double licence)
            "diplomes": DIP.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # the verified reports of similar formations (same diploma and mention), read where the own report lacks a part
            "semblables": SB.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            # the evaluation grid (field weights, criteria and their importance) and the expected skills, as the LIVE
            # Parcoursup fiche publishes them for its own campaign (grilles.py); verbatim, never a chance
            "grille": GR.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # owner, 2026-12-19: how the commission ranked the files of its last campaign (criteres.py), one description per bac
            "criteres": CRT.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # sprint V1: the State label the fiche prints (one badge, the label verbatim) and the cost of studying there
            # (local rent and Crous, national items of the OVE survey, the fiche's tuition fees verbatim): ranges, sources
            "reconnaissance": RC.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # audit PR 7: the vœu multiple the fiche names, when other formations share it (one vœu on Parcoursup)
            "voeu_multiple": MU.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # audit PR 8: what tells this formation apart (its parcours), by THE rule Plan B and Mes vœux show it with
            "complement": PB.complement_fiche(rec),
            "lieux": CA.lieu_dit(CSV.autres_lieux(_con().cursor()).get(rec["cod_aff_form"]), rec["g_ea_lib_vx"], rec["ville_etab"],
                                 CA.ville_cours(_con().cursor()).get(rec["cod_aff_form"])),   # owner, 2026-12-25: taught elsewhere too
            # sprint 1: the cartographie's commune when the formation is taught far from the ministry's town (carte.ville_cours)
            "ville_cours": CA.ville_cours(_con().cursor()).get(rec["cod_aff_form"]),
            # lot 1, PR 12: in the latest Parcoursup map or not (liste.presence: the rule « Avant de confirmer » uses)
            "carte": {**(ici := LST.presence(_con().cursor(), rec["cod_aff_form"])),
                      "lps": ici["retiree"] and rec.get("fili") in LPSP.SANTE_FILI and LPSP.sante_remplacee(_con().cursor())},
            "vie": vie,
            # sprint F: the student aids as the official pages state them, adapted to this place and these fees
            "aides": AID.for_formation(_con().cursor(), rec["cod_aff_form"], vie),
            "tension": TS.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            # robustesse 2035 per formation (owner, 2026-11-17): outlets, skills, insertion, an estimation of the model
            "robustesse": ROBF.for_formation(_con().cursor(), rec["cod_aff_form"]) or ROBF.absent(rec),
            # « version observée » (owner 2026-12-15, pre-registration v48): employment figure + share going to the end
            "observee": None if bachelor else observed,
            **({"bachelor": bachelor} if bachelor else {}),
            "apprenti": APP.for_formation(_con().cursor(), rec["cod_aff_form"], rec["session"]),
            # the apprenticeship offers of the same establishment for the same diploma (cartographie, no statistics)
            "apprentissage": CA.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # how far the list was called, every campaign (published ranks; a share only with one calling group)
            "appel": AP.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # the establishment's open days of the season (Onisep, checked on its own site), else a period from past seasons
            "jpo": JPO.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # sprint 4: what the fiche says of disability support and a student ambassador (never the contact itself), and
            # the sentences of its own texts about immersions and mini-stages, verbatim
            "handicap": HA.for_formation(_con().cursor(), rec["cod_aff_form"]),
            "immersion": IMM.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # lot N part 2: the rates of the fiche's « égalité d'accès » callout (boursiers, bac pro / techno, non-residents)
            "quotas": QU.for_formation(_con().cursor(), rec["cod_aff_form"]),
            # PR 2 of the audit (2026-11-23): the access rate of each bac route exactly as the search card shows it
            "bacs": _bacs_block(rec),
            "fiche_profil": _fiche_profil_block(rec), "fiche_moyennes": _fiche_moyennes_block(rec)}


def _bacs_block(rec: dict) -> dict | None:
    """The access rate of each bac route the search card prints (carte.bac_lines: the formation's own cross-checked report of
    the latest campaign, else the site's estimation, a masked table = none), so that the formation page prints the SAME figure
    under the same name. Only on the latest campaign's page (the search lists that campaign); None elsewhere."""
    con = _con().cursor()
    if rec["session"] != con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]:
        return None
    e = CA.bac_lines(con).get(rec["cod_aff_form"])
    return e["bacs"] if e else None


def _fiche_profil_block(rec: dict) -> dict | None:
    """PR 2 (owner, 2026-12-11): per bac route, the rate the formation's Parcoursup fiche PUBLISHES for the lycéens of the
    campaign (profil_officiel.route: only a usable row), on the page of THAT campaign only; None elsewhere."""
    from . import profil_officiel as PO
    con = _con().cursor()
    out = {b: PO.route(con, [rec["cod_aff_form"]], b, rec["session"]).get(rec["cod_aff_form"]) for b in PO.BACS}
    return out if any(out.values()) else None


def _fiche_suivante_block(rec: dict) -> dict | None:
    """Rule 6 (owner, 2026-12-18): the next campaign's figures per bac as the fiche prints them (profil_officiel.suivante)."""
    from . import profil_officiel as PO
    return PO.suivante(_con().cursor(), rec["cod_aff_form"], rec["session"])


def _fiche_moyennes_block(rec: dict) -> dict | None:
    """Owner, 2026-12-12: the terminale averages of the lycéens who JOINED the formation, per bac, as its Parcoursup fiche
    prints them (profil_officiel.moyennes), on the page of THAT campaign only. Displayed; no zone reads them."""
    from . import profil_officiel as PO
    return PO.moyennes(_con().cursor(), rec["cod_aff_form"], rec["session"])


def _insertion_block(rec: dict) -> dict | None:
    """Sprint 8: BTS (Inserjeunes, this establishment) or licence (InserSup, the university's masters)."""
    con = _con().cursor()
    b = INS.for_bts(con, rec["cod_aff_form"], rec.get("fili"))
    if b is not None and "rows" in b:
        b["titre"] = rec.get("fil_lib_voe_acc")    # audit 7: Inserjeunes' lower-case label printed as the page's title when it IS it
    return b or INS.for_licence(con, rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab"))


def _but_block(rec: dict) -> dict | None:
    """Sprint 6 BUT card, plus (sprint 7) the BUT 3 graduates admitted in the university's masters."""
    b = PO.but_for_formation(_con().cursor(), rec["cod_aff_form"], rec.get("fili"), rec.get("contrat_etab"))
    if b is not None:
        b["masters_but3"] = PA.for_but(_con().cursor(), b.get("etab"))
        b["insertion"] = INS.for_but(_con().cursor(), b.get("etab"), (b.get("specialite") or {}).get("code"), b.get("lien"))
    return b


OFFER = ("carto_session", "apprentissage", "internat", "distance", "amenag_sport", "amenag_art")
DECOMP = ("series_sum_mismatch", "mention_sum_mismatch", "acc_tot", "acc_term", "acc_neobac", "acc_at", *SERIES_FIELDS, *MENTION_FIELDS, "acc_brs",
          "acc_tot_f", "pct_f", "pct_bours", "pct_aca_orig", "pct_etab_orig", "pct_bg", "pct_bt", "pct_bp",
          "pct_tb", "pct_tbf", "taux_acces_ens", "part_terminale_generale_en_position_admis_pp",
          "part_terminale_techno_en_position_admis_pp", "part_terminale_pro_en_position_admis_pp",
          "voe_tot", "nb_voe_pp", "nb_cla_pp", "prop_tot", "capa_fin", "low_n_flag", "subwish_flag",
          "acc_pp", "acc_pc", "pct_acc_debutpp", "pct_acc_datebac", "pct_acc_finpp", "acc_internat")


def _annees(lineage_id: str) -> list[dict]:
    """The campaigns of a lineage: all that the formation page shows of it (audit 12, lot 2: it also computed the evolution page's
    links, reports and quartiles, then dropped them)."""
    cols = ", ".join(f"fy.{c}" for c in DECOMP)
    res = rows(f"""SELECT fy.session, fy.cod_aff_form, fy.cod_uai, fy.lib_for_voe_ins, l.link_to_next,
                          l.lineage_confidence, {cols}
                   FROM core.lineage l JOIN core.formation_year fy USING (session, cod_aff_form)
                   WHERE l.lineage_id = ? ORDER BY fy.session""", [lineage_id])
    if not res:
        raise HTTPException(404, "lignée inconnue")
    return res


@app.get("/api/lineage/{lineage_id}")
def lineage(lineage_id: str):
    res = _annees(lineage_id)
    # Links joining consecutive campaigns of this lineage, with match type and score.
    links = rows("""SELECT k.session_from, k.cod_aff_form_from, k.session_to, k.cod_aff_form_to,
                           k.link_type, k.score
                    FROM core.crosswalk_link k JOIN core.lineage l
                      ON l.session = k.session_from AND l.cod_aff_form = k.cod_aff_form_from
                    WHERE l.lineage_id = ? ORDER BY k.session_from""", [lineage_id])
    present = {r["session"] for r in res}
    return {"lineage_id": lineage_id, "years": res, "links": links,
            "missing_years": [y for y in config.YEARS if y not in present],
            "rapports": RP.lineage_pairs(_con().cursor(), res), "contexte": EVO.contexte(_con().cursor(), res), "prudence": EVO.PRUDENCE}


def _carto_nom(cod: str) -> str | None:
    try:
        r = _con().cursor().execute(
            "SELECT nom_long FROM core.cartographie WHERE cod_aff_form = ? ORDER BY carto_session DESC LIMIT 1",
            [cod],
        ).fetchone()
        return " ".join(r[0].split()) if r and isinstance(r[0], str) else None
    except duckdb.OutOfMemoryException:
        raise
    except Exception:
        return None


# owner, 2026-12-23 « allège aussi le comparateur avant le gel »: one column of the comparator depends on the formation and its
# campaign only (nothing of the student, no date), so it is kept, serialised, until the warehouse changes. A comparison takes
# ONE turn for the columns not known yet, and none when all are.
COMPARE_BYTES = 8_000_000
COMPARE_MAX = 6          # the comparator's basket: six formations at most (the front-end's own limit)
COMPARE_KEYS = ("record", "complement", "carto_nom", "admis", "peers", "history", "warnings", "reconnaissance", "vie", "tension",
                "apprenti", "taux_suivant", "hors_carte")
# eight turns (three refused one comparison in four at 50 visitors, for a work of 0.1 s, less than the unbounded routes beside
# it); with the zones' and the figures' queues, at most 20 of the server's 40 threads can wait doing nothing
COMPARE_PARALLEL, COMPARE_WAIT, COMPARE_QUEUE = 8, 8.0, 6
COMPARE_GARDE = GD.Memo(COMPARE_BYTES, COMPARE_PARALLEL, COMPARE_WAIT, COMPARE_QUEUE)


def _hors_carte(con, cod: str, retour: bool = False) -> int | None:
    """The newest map's session when it leads the lists and the formation is not on it (liste.absentes, Mes vœux's rule)."""
    a = LST.absentes(con)
    # sprint 12.4: `retour`, a formation of no latest campaign whose newer rate is shown: its page's own rule (liste.presence)
    return a["carte_session"] if a.get("retirees") and (cod in a["codes"] or (retour and LST.presence(con, cod)["retiree"])) else None


def _compare_item(cod: str, session: int | None = None) -> dict:
    """Only the fields /api/compare returns (avoids ~25 discarded DuckDB queries per formation)."""
    rec = _record(cod, session)
    con = _con().cursor()
    vie = VIE.for_formation(con, rec["cod_aff_form"])
    peers = rows("""SELECT r.metric, r.value, r.in_reference, r.peer_percentile, d.n_peers, d.p10, d.p25, d.p50, d.p75, d.p90,
                           d.unstable FROM mart.peer_rank r LEFT JOIN mart.peer_distribution d
                             ON d.session = r.session AND d.metric = r.metric AND d.fil_lib_voe_acc IS NOT DISTINCT FROM r.fil_lib_voe_acc
                           WHERE r.session = ? AND r.cod_aff_form = ?""",
                 [rec["session"], rec["cod_aff_form"]])
    order = list(PEER_METRICS)
    peers.sort(key=lambda p: order.index(p["metric"]))
    cols = ", ".join(f"fy.{c}" for c in DECOMP)
    hist = rows(f"""SELECT fy.session, fy.cod_aff_form, fy.cod_uai, fy.lib_for_voe_ins, l.link_to_next,
                           l.lineage_confidence, {cols}
                    FROM core.lineage l JOIN core.formation_year fy USING (session, cod_aff_form)
                    WHERE l.lineage_id = ? ORDER BY fy.session""", [rec["lineage_id"]])
    if not hist:
        raise HTTPException(404, "lignée inconnue")
    comp = PB.complement_fiche(rec)
    suivant = RP.taux_suivants(con, [rec["cod_aff_form"]]).get(rec["cod_aff_form"]) if RP.page_courante(con, rec["cod_aff_form"], rec["session"]) else None
    return {"record": {k: rec.get(k) for k in
                       ("session", "cod_aff_form", "g_ea_lib_vx", "ville_etab", "fil_lib_voe_acc",
                        "lib_for_voe_ins", "lib_comp_voe_ins", "detail_forma", "lineage_id", "lineage_confidence", "fiche_url",
                        *DECOMP, *OFFER)},
            "complement": comp, "carto_nom": _carto_nom(rec["cod_aff_form"]),
            "admis": ADM.repartition(rec), "peers": peers, "history": hist, "warnings": _warnings(rec, peers),
            # audit 10, PR 4: the 2026 rate of the page and of the card, and the map's session when the formation is off it
            "taux_suivant": suivant,
            "hors_carte": _hors_carte(con, rec["cod_aff_form"], bool(suivant) and rec["session"] < config.LATEST_YEAR),
            # sprint V1: the State label and the cost lines the formation page shows (same answers)
            "reconnaissance": RC.for_formation(con, rec["cod_aff_form"]), "vie": vie,
            # sprint V2: the demand per place and the apprenticeship block (same answers as the formation page)
            "tension": TS.for_formation(con, rec["cod_aff_form"], rec["session"]),
            "apprenti": APP.for_formation(con, rec["cod_aff_form"], rec["session"])}


def _compare_answer(ids: str, session: int | None = None):
    # audit 12 (2026-12-26): six codes are kept BEFORE they are resolved. Every code of the address was resolved first
    # (about 10 ms each): 12,000 unknown codes in one address held a worker for more than two minutes.
    cur = _con().cursor()
    cods = [CSV.principal(cur, c) for c in [c.strip() for c in ids.split(",") if c.strip()][:COMPARE_MAX]]
    stamp = (TB.stamp(_con().cursor()), _DUCK["epoch"])
    known = {c: COMPARE_GARDE.peek(stamp, (c, session)) for c in cods} if stamp[0] else {}

    def _run():
        out, absents = [], []
        for c in cods:
            if known.get(c) is None:
                # sprint 10: one code the ministry no longer publishes hid the five others; it is named, and the others are answered
                try:
                    f = _compare_item(c, session)
                except HTTPException as e:
                    if e.status_code != 404:
                        raise
                    absents.append(c)
                    continue
                known[c] = _json_bytes(jsonable_encoder({k: f.get(k) for k in COMPARE_KEYS}))
                if stamp[0]:
                    COMPARE_GARDE.keep(stamp, (c, session), known[c])
            out.append(known[c])
        if absents and not out:
            raise HTTPException(404, f"formation {absents[0]} introuvable")
        dits = b',"absents":' + _json_bytes(absents) if absents else b""      # nothing more when every code is known
        return b'{"formations":[' + b",".join(out) + b"]" + dits + b"}"

    try:
        body = _run() if all(known.get(c) for c in cods) else COMPARE_GARDE.run(_run)
        return Response(body, media_type="application/json")
    except (GD.Occupe, duckdb.OutOfMemoryException):
        return _occupe()


@app.get("/api/compare")
def compare(ids: str = Query(..., max_length=299), session: Campagne = None):   # the bound of every list route
    return _compare_answer(ids, session)


@app.get("/api/specialites")
def specialites(session: Campagne = None, formation_type: str | None = None):
    """Admission profile by Terminale specialty doublette, for one type of formation.

    The SIES specialty exports publish, per (type of formation, doublette), the candidates
    (people with at least one vœu in the group; the SIES column is named "voeux"), those
    with at least one proposal, and those who accepted. The matrix shows each doublette's
    share of the type's accepted students: a composition of one stage.

    The 2025 export stacks three aggregation levels (0 = all bacheliers, 1 = a group of
    formations, 2 = its detailed formations, which repeat the level-1 totals). Only
    levels 0-1 are read, so no acceptance is counted twice. 2021-2024 have one level.
    """
    level = "coalesce(aggregation_level, '1') IN ('0', '1')"
    session = session or config.LATEST_YEAR
    types = [r["formation_type"] for r in rows(
        f"""SELECT formation_type FROM core.specialites WHERE session = ? AND formation_type IS NOT NULL
           AND {level} GROUP BY 1 ORDER BY sum(n_accepte) DESC NULLS LAST, 1""", [session])]
    ftype = formation_type if formation_type in types else (types[0] if types else None)
    res = rows(f"""
      SELECT session, formation_type, doublette, n_candidats, n_proposition, n_accepte,
        round(100.0 * n_accepte / nullif(sum(n_accepte) OVER (), 0), 1) AS pct_acceptations,
        round(100.0 * n_proposition / nullif(sum(n_proposition) OVER (), 0), 1) AS pct_propositions
      FROM core.specialites WHERE session = ? AND formation_type = ? AND {level}
      ORDER BY n_accepte DESC NULLS LAST, doublette""", [session, ftype])
    return {"session": session, "formation_type": ftype, "formation_types": types, "rows": res,
            "totals": {"n_accepte": sum(r["n_accepte"] or 0 for r in res),
                       "n_proposition": sum(r["n_proposition"] or 0 for r in res)}}


@app.get("/api/filiere")
def filiere(fil: str, session: Campagne = None):
    """National track totals. Sub-wishes of one concours commun are counted once."""
    session = session or config.LATEST_YEAR
    r = rows("""
      WITH dedup AS (
        SELECT coalesce(subwish_group_id, cod_aff_form) AS unit, max(voe_tot) AS voe_tot,
               max(nb_voe_pp) AS nb_voe_pp, sum(acc_tot) AS acc_tot, sum(capa_fin) AS capa_fin,
               count(*) AS n_formations, bool_or(subwish_flag) AS has_subwish
        FROM core.formation_year WHERE session = ? AND fil_lib_voe_acc = ? GROUP BY 1)
      SELECT count(*) AS n_units, sum(n_formations) AS n_formations,
             sum(voe_tot) AS voe_tot_dedup_subwish, sum(nb_voe_pp) AS nb_voe_pp_dedup_subwish,
             sum(acc_tot) AS acc_tot, sum(capa_fin) AS capa_fin, sum(has_subwish::INT) AS n_subwish_groups
      FROM dedup""", [session, fil])[0]
    r["note"] = ("Totaux de vœux : chaque groupe de sous-vœux n'est compté qu'une fois. Les vœux ne "
                 "sont pas des candidats uniques : un même candidat apparaît dans plusieurs formations.")
    r["distribution"] = rows("SELECT * FROM mart.peer_distribution WHERE session = ? AND fil_lib_voe_acc = ?",
                             [session, fil])
    return r


@app.get("/api/projet/liste")
def projet_liste(ids: str = Query("", max_length=299)):
    """Sprint A4 (owner, 2026-12-05): the « projets de formation motivés » page asks its whole list at once, with POST (the
    codes in the body, PRIVE_ROUTES), never one public address per vœu. Same answers as /api/projet/<code>; an unknown or
    invalid code = null at its place (the page says « fiche indisponible »)."""
    cods = [c.strip() for c in ids.split(",") if c.strip()][:VX.MAX_VOEUX]  # in the page's order (one answer per code)
    out = []
    for c in cods:
        ok = c.isascii() and c.isdigit() and len(c) <= 9
        out.append(PRJ.for_formation(_con().cursor(), CSV.principal(_con().cursor(), c)) if ok else None)
    return {"formations": out}


@app.get("/api/projet/{cod}")
def projet(cod: str):
    """Sprint 1 (owner, 2026-11-20): what one vœu's fiche publishes for the « projet de formation motivé » (projet.py).
    The same answer for everyone (one code, no profile, no audience event): the draft never leaves the browser."""
    if not (cod.isascii() and cod.isdigit() and len(cod) <= 9):
        raise HTTPException(422, "code de formation invalide")
    cod = CSV.principal(_con().cursor(), cod)
    d = PRJ.for_formation(_con().cursor(), cod)
    if d is None:
        raise HTTPException(404, f"formation {cod} introuvable")
    return d
