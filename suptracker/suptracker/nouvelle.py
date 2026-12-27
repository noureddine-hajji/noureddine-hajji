"""A formation new on the newest Parcoursup map (audit 10, PR 2): its own page, and a row of « Mes vœux ».

The newest map lists formations the ministry's latest campaign does not hold (1,760 for 2027: the « Licence Portail Santé »,
renamed diplomas, openings). They were listed by the search and « n'existe pas » everywhere else. Here they are read, never judged:

* NO zone, ever, and never counted as a safety: the share of admits by mention is published by nobody for them;
* a figure only when the formation's own report or fiche publishes one for the campaign after the ministry's (a formation that
  recruited for the first time in 2026): the very blocks of the other pages, quoted with their year;
* how it came to the map (`arrivee`, `depuis`; owner, 2026-12-25): « nouvelle » only when the newest map lists it first;
* what the fiche says (criteria, reserved places, open days), by the same readers, by code.

Names and places come from the map (carte.nouvelles), the source the search card already prints. Red team redteam_nouvelle.py."""
from __future__ import annotations

import re

from . import carte as CA
from . import carte_suivie as CS

_PAR: dict = {}
_LIEU = re.compile(r"(?:\s*\((?:(?:[^()]|\([^()]*\))*-\s*)?(?:\d{2,3}|2[AB])\s*\))+\s*$")     # « … (Lyon 7e  Arrondissement - 69) », « … (87) »: the town is printed apart


def nom(etab: str | None) -> str:
    return re.sub(r"\s+", " ", _LIEU.sub("", etab or "")).strip()


def par_code(con) -> dict:
    """{code: the map's record of a new formation} (carte.nouvelles), once per warehouse; {} while no newest map leads."""
    if not CS.etat(con)["actif"]:
        return {}
    return CA.once(_PAR, CA._fingerprint(con), lambda: {x["cod_aff_form"]: x for x in CA.nouvelles(con)})


_FIL: dict = {}
LPS = "Licence Portail Santé (LPS)"          # its mention is the one of the licence it is built on: that licence's filière is read


def _filieres(con) -> dict:
    """{(diploma, mention group): (SIES filière, type key)} of the latest published campaign, when more than half of the group's
    formations are filed under that one filière (audit 11, PR 4); and {(diploma, "=" + folded name): …}: the filière published under the
    very name, so an option of a BTS is never read on another option of its group (independent review)."""
    lab = {r[0]: (r[1], r[2]) for r in con.execute("""SELECT fy.cod_aff_form, fy.fil_lib_voe_acc, r.spe_type_key FROM core.formation_year fy
        LEFT JOIN core.taxonomy_link t USING (session, cod_aff_form) LEFT JOIN core.taxonomy_rule r USING (rule_id)
        WHERE fy.session = (SELECT max(session) FROM core.formation_year) AND fy.fil_lib_voe_acc IS NOT NULL""").fetchall()}
    groupes, noms = {}, {}
    for d, rows in CA.once(CA._LAYER, CA._fingerprint(con), lambda: CA._layer(con))[0].items():
        for x in rows:
            if x.get("stats") and x["cod_aff_form"] in lab:
                groupes.setdefault((d, x["groupe"]), []).append(lab[x["cod_aff_form"]])
                noms.setdefault((d, "=" + _mots(lab[x["cod_aff_form"]][0])), []).append(lab[x["cod_aff_form"]])
    out = {}
    for k, labs in groupes.items():
        best = max(sorted(set(labs), key=str), key=labs.count)
        if 2 * labs.count(best) > len(labs):
            out[k] = best
    out.update({k: max(sorted(set(labs), key=str), key=labs.count) for k, labs in noms.items()})
    return out


def _mots(t: str | None) -> str:
    """A name without case, accents nor punctuation: « Physique, chimie » = « Physique-Chimie »."""
    return " ".join(re.findall(r"[a-z0-9]+", CA.sort_key(t or "")))


def filiere(con, cod: str) -> tuple[str, str | None] | None:
    """(SIES filière, type key) whose published formations a new formation's name joins, None when no campaign published one."""
    x = par_code(con).get(cod)
    if not x:
        return None
    d = "Licence" if x["diplome"] == LPS else x["diplome"]
    F = CA.once(_FIL, CA._fingerprint(con), lambda: _filieres(con))
    return F.get((d, "=" + _mots(x["mention"]))) or F.get((d, CA.groupe_of(d, x["mention"])))


def vue(con, cod: str) -> dict | None:
    """The names and the place of one new formation, None for any other code."""
    x = par_code(con).get(cod)
    if not x:
        return None
    return {"arrivee": x.get("arrivee", "nouvelle"), "depuis": x.get("depuis"), "lieux": x.get("lieux"),
            "taux_suivant": x.get("taux_suivant"),
            "cod_aff_form": cod, "status": "nouvelle", "zone": None, "etablissement": nom(x["etablissement"]), "formation": x["formation"],
            "filiere": x["formation"], "complement": "", "ville": x["ville"], "academie": x["academie"], "lat": x["lat"], "lon": x["lon"],
            "statut": x["statut"], "paid": bool(x["payant"]), "capa_fin": None, "session_carte": x["session_offre"], "fiche_url": x["fiche"]}




VOISINES_MAX = 12


def voisines(con, cod: str) -> tuple[list[dict], bool]:
    """(the other new formations of the same diploma and mention in the académie, else of the same diploma; is it an LPS): server page links."""
    p = par_code(con)
    x = p.get(cod)
    if not x:
        return [], False
    meme = [y for c, y in p.items() if c != cod and y["diplome"] == x["diplome"] and y["academie"] == x["academie"]]
    proches = [y for y in meme if y["mention"] == x["mention"]] or meme
    proches.sort(key=lambda y: (CA.sort_key(y["ville"] or ""), CA.sort_key(y["etablissement"] or ""), y["cod_aff_form"]))
    return [vue(con, y["cod_aff_form"]) for y in proches[:VOISINES_MAX]], x["diplome"] == LPS


def page(con, cod: str) -> dict | None:
    """What the formation's page shows; every block is read by code by the function the other pages use. None = not a new formation."""
    n = vue(con, cod)
    if n is None:
        return None
    from . import avant as AV
    from . import criteres as CRT
    from . import grilles as GR
    from . import handicap as HA
    from . import immersion as IMM
    from . import jpo as JPO
    from . import multiples as MU
    from . import profil_officiel as PO
    from . import quotas as QU
    from . import rapports as RP
    from . import vie as VIE
    s = CS._latest(con)
    return {"nouvelle": {**n, "session": s}, "campagne_suivante": RP.campagne_suivante(con, cod, s), "fiche_suivante": PO.suivante(con, cod, s),
            "avant": AV.lire(con, cod), "jpo": JPO.for_formation(con, cod), "grille": GR.for_formation(con, cod),
            "criteres": CRT.for_formation(con, cod), "quotas": QU.for_formation(con, cod), "voeu_multiple": MU.for_formation(con, cod),
            "handicap": HA.for_formation(con, cod), "immersion": IMM.for_formation(con, cod), "vie": VIE.seuls(con, cod)}
