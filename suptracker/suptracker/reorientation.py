"""Sprint 21, "Je me réoriente ou je reprends mes études" (owner's choices, 2026-11-11).

SIES publishes no access rate, no mention and no series for the candidates who are not in terminale (reorientation, return to
studies, other routes: one group, "autres candidats"). It does publish, per formation and campaign, their candidates and the
proposals they received (`nb_voe_pp_at`, `nb_voe_pc_at`, `prop_tot_at`), next to the totals and each terminale series. These
PUBLISHED counts are used as they are (independent review: they were first rebuilt as total minus the three series; the red
team now measures how often that difference agrees with them).
In 2025: 22.8 % of these vœux got a proposal, against 33.7 % for the néo-bacheliers.

The "accès estimé hors terminale" is the series rule of "Mon parcours" applied to this group: the official taux d'accès scaled
by how the group's proposal rate compares with all candidates', capped at 100 (flagged). Always an ESTIMATION, shown with the
official rate and its counts; none below MIN_CANDIDATS candidates, when a count is not published or when the proposals exceed
the candidates. No zone (SIES publishes no mention or series for this group), no Plan B.
The share of admits who are not néo-bacheliers comes from sprint 18's published counts (admis.py).
"""
from __future__ import annotations

from . import admis as ADM
from . import carte as CA
from . import doublettes as DB

MIN_CANDIDATS = 20
# the block keys a list row carries (the formation page and Mes vœux get the whole block)
# audit 8 ninth pass (Karim, Sophie): the same share for ALL candidates (both phases) travels with the list row, so the card
# compares like with like (the official rate counts the main phase of every candidate: not the same denominator)
LIST_KEYS = ("candidats", "propositions", "acces_estime", "plafonne", "taux_acces_ens", "admis", "admis_autres",
             "part_admis_autres", "autres_majoritaires", "min_candidats", "taux_proposition_tous")
FIELDS = ("nb_voe_pp", "nb_voe_pc", "prop_tot", "taux_acces_ens", "acc_tot", "acc_neobac", "acc_at",
          "nb_voe_pp_at", "nb_voe_pc_at", "prop_tot_at", "form_lib_voe_acc", "contrat_etab")
# PR 17.4 (2 January 2027): the four écoles nationales vétérinaires. Parcoursup's FAQ: « L'accès via Parcoursup est refusé à tous les
# candidats ayant passé le baccalauréat antérieurement ». Known by two official SIES fields, never by a word of the name: the type
# of formation and the public status (UniLaSalle Rouen has the same type, is private, and is not in that competition)
VETO_TYPE, VETO_STATUT = "Formations des écoles vétérinaires", "Public"
VETO_FAQ = "https://www.parcoursup.gouv.fr/faq/thematiques/fonctionnement-de-parcoursup/formuler-ses-voeux"
# the owner's sentences; `ancre` = the words of the sentence that carry the link. The date is the fetch of data/aides (redteam_veto_reorientation)
VETO = {"regle": "Si vous avez déjà passé le bac, Parcoursup refuse une candidature dans cette école.",
        "autres": {"texte": "D'autres concours existent après des études supérieures : voir le site des concours agro-véto.",
                   "ancre": "le site des concours agro-véto.", "url": "https://www.concours-agro-veto.net"},
        "exception": {"texte": "Diplôme préparé à l'étranger, nationalité : lisez les conditions officielles.",
                      "ancre": "les conditions officielles.", "url": VETO_FAQ},
        "source": {"texte": "FAQ Parcoursup « Formuler ses vœux »", "url": VETO_FAQ, "lu_le": "29 décembre 2026"},
        "concours": {"texte": "concours-veto-postbac.fr", "url": "https://concours-veto-postbac.fr"}}


def est_veto(r: dict) -> bool:
    return r.get("form_lib_voe_acc") == VETO_TYPE and r.get("contrat_etab") == VETO_STATUT


def block(r: dict, session: int | None = None) -> dict:
    """The formation's figures for a candidate outside terminale. A school Parcoursup refuses to them carries the official rule
    (`ferme`) and no estimate; its published counts stay as they are (such candidates exist: never « nobody applies »)."""
    b = _calcul(r, session)
    return {**b, "acces_estime": None, "plafonne": False, "ferme": VETO} if est_veto(r) else b


def _calcul(r: dict, session: int | None = None) -> dict:
    """The figures from the published counts."""
    z = lambda k: r.get(k) or 0  # noqa: E731
    cand_all = z("nb_voe_pp") + z("nb_voe_pc")
    cand = z("nb_voe_pp_at") + z("nb_voe_pc_at")                       # published: the other candidates, both phases
    prop = z("prop_tot_at")
    holds = (r.get("nb_voe_pp_at") is not None and r.get("prop_tot_at") is not None and r.get("prop_tot") is not None
             and 0 <= prop <= cand <= cand_all and prop <= z("prop_tot"))
    rate = round(100 * prop / cand, 1) if holds and cand else None
    # owner, 2026-12-27: no rate above 100 % (three formations that ended in 2023: « 366,7 % pour l'ensemble des candidats »)
    trop = DB.depasse(z("prop_tot"), cand_all)
    rate_all = {"cale": 100.0, "trop": None}[trop] if trop else round(100 * z("prop_tot") / cand_all, 1) if cand_all else None
    est, capped = None, False
    taux = r.get("taux_acces_ens")
    if holds and cand >= MIN_CANDIDATS and taux is not None and cand_all and z("prop_tot"):
        raw = taux * (prop / cand) / (z("prop_tot") / cand_all)
        est, capped = round(min(100.0, raw), 1), raw > 100
    tot, neo, at = r.get("acc_tot"), r.get("acc_neobac"), r.get("acc_at")
    part = round(100 * at / tot, 1) if tot and ADM.coherent(tot, neo, at) else None
    return {"session": session if session is not None else r.get("session"), "candidats": cand if holds else None,
            "propositions": prop if holds else None, "taux_proposition": rate, "taux_proposition_tous": rate_all,
            "acces_estime": est, "plafonne": capped, "taux_acces_ens": taux, "admis": tot, "admis_autres": at if part is not None else None,
            "part_admis_autres": part, "autres_majoritaires": ADM.autres_majoritaires(tot, neo, at), "min_candidats": MIN_CANDIDATS}


def _rows(con, where: str, params: list, lire=block) -> dict:
    cols = ", ".join(FIELDS)
    out = {}
    for row in con.execute(f"SELECT cod_aff_form, session, {cols} FROM core.formation_year WHERE {where}", params).fetchall():
        out[row[0]] = lire(dict(zip(FIELDS, row[2:])), row[1])
    return out


def for_formation(con, cod: str, session: int) -> dict | None:
    """The page is the same answer for everybody (the situation never reaches the server): beside the rule, `en_terminale` keeps the
    estimate the folded card shows to a student in terminale, for whom nothing changes."""
    where = ("cod_aff_form = ? AND session = ?", [cod, session])
    b = _rows(con, *where).get(cod)
    if b and b.get("ferme"):
        c = _rows(con, *where, lire=_calcul)[cod]
        b["en_terminale"] = {k: c[k] for k in ("acces_estime", "plafonne")}
    return b


def for_codes(con, cods: list[str]) -> dict:
    """Latest campaign, the given formations (Mes vœux)."""
    if not cods:
        return {}
    return _rows(con, "session = (SELECT max(session) FROM core.formation_year) AND list_contains(?, cod_aff_form)", [list(cods)])


# audit PR 6 (2026-11-24): what a search card reads for a candidate outside terminale, the same figure as this page and Mes vœux
CARD_KEYS = ("candidats", "propositions", "acces_estime", "plafonne", "min_candidats")


def latest(con) -> dict:
    """{code: the card's block} for every formation of the latest campaign (the map layer's `reo` detail: no profile needed,
    the figure is the same for every candidate outside terminale)."""
    blocks = _rows(con, "session IN (SELECT max(session) FROM core.formation_year)", [])
    return {c: _reduit(b, CARD_KEYS) for c, b in blocks.items()}


def _reduit(b: dict, keys: tuple) -> dict:
    return {**{k: b[k] for k in keys}, **({"ferme": b["ferme"]} if b.get("ferme") else {})}


def listing(con, diplome: str, mention: str | None = None) -> dict | None:
    """Every formation of a type of diploma (and mention) of the latest campaign, with its figures. The page sorts it by the
    student's académie, then by name (never by figures); the académie never reaches the server."""
    lay = CA.formations(con, diplome, mention)
    if lay is None:
        return None
    forms = [f for f in lay["formations"] if f.get("stats") is not False]
    blocks = for_codes(con, [f["cod_aff_form"] for f in forms])
    keep = ("cod_aff_form", "etablissement", "formation", "ville", "academie", "payant")
    slim = lambda b: b and _reduit(b, LIST_KEYS)  # noqa: E731 - only what the page reads (5 000 BTS rows)
    # audit 8 lot B (owner, 2026-12-14: Karim looked for apprenticeship here): the apprenticeship offers the cartographie attaches
    # to the formation (carte.offres_par_formation), code and establishment only, as the search card offers them
    app = lambda f: [{"cod_aff_form": o["cod_aff_form"], "etablissement": o["etablissement"]}  # noqa: E731
                     for o in (f.get("offres_app") or []) if str(o.get("cod_aff_form") or "").isdigit()]
    rows = [{**{k: f.get(k) for k in keep}, "reorientation": slim(blocks.get(f["cod_aff_form"])), **({"app": a} if (a := app(f)) else {}),
             **({"taux_suivant": f["taux_suivant"]} if f.get("taux_suivant") else {})}      # audit 10, PR 4: the card's 2026 rate
            for f in forms]
    # audit 8 tenth pass (Karim M2): the cartographie's apprenticeship offers attached to no formation (CFA, schools) have no
    # figure and no row here; the page says how many there are per académie and links to the search (counts only, never a row)
    seules: dict = {}
    for f in lay["formations"]:
        if f.get("stats") is False and f.get("apprentissage") and f.get("academie"):
            seules[f["academie"]] = seules.get(f["academie"], 0) + 1
    return {"diplome": diplome, "mention": mention, "session": lay["session"], "min_candidats": MIN_CANDIDATS, "formations": rows,
            "app_seules": seules}
