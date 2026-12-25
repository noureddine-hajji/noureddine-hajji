"""A formation new on the newest Parcoursup map (audit 10, PR 2): its own page, and a row of « Mes vœux ».

The newest map lists formations the ministry's latest campaign does not hold (1,760 for 2027: the « Licence Portail Santé »,
renamed diplomas, openings). They were listed by the search and « n'existe pas » everywhere else. Here they are read, never judged:

* NO zone, ever, and never counted as a safety: the share of admits by mention is published by nobody for them;
* a figure only when the formation's own report or fiche publishes one for the campaign after the ministry's (a formation that
  recruited for the first time in 2026): the very blocks of the other pages, quoted with their year;
* how it came to the map (`arrivee`, `depuis`; owner, 2026-12-25): « nouvelle » only when the newest map lists it first;
* a second place of a formation (`carte_suivie.lieux`: a code with no page on Parcoursup) names its formation, nothing else;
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


def lieux(con) -> dict:
    """{second place: its map record}, never listed, still opened by a kept link."""
    if not CS.etat(con)["actif"]:
        return {}
    return CA.once(_LIEUX, CA._fingerprint(con), lambda: {x["cod_aff_form"]: x for x in CA.lieux(con)})


_LIEUX: dict = {}


def vue(con, cod: str) -> dict | None:
    """The names and the place of one new formation, None for any other code."""
    x = par_code(con).get(cod) or lieux(con).get(cod)
    if not x:
        return None
    main = CS.lieux(con).get(cod)
    return {"arrivee": "lieu" if main else x.get("arrivee", "nouvelle"), "depuis": x.get("depuis"), "principal": main, "lieux": x.get("lieux"),
            "taux_suivant": x.get("taux_suivant"),
            "cod_aff_form": cod, "status": "nouvelle", "zone": None, "etablissement": nom(x["etablissement"]), "formation": x["formation"],
            "filiere": x["formation"], "complement": "", "ville": x["ville"], "academie": x["academie"], "lat": x["lat"], "lon": x["lon"],
            "statut": x["statut"], "paid": bool(x["payant"]), "capa_fin": None, "session_carte": x["session_offre"], "fiche_url": x["fiche"]}


def page(con, cod: str) -> dict | None:
    """What the formation's page shows; every block is read by code by the function the other pages use. None = not a new formation."""
    n = vue(con, cod)
    if n is None:
        return None
    if n["principal"]:                     # Parcoursup has no page for this code: everything is on the formation's own
        return {"nouvelle": {**n, "session": CS._latest(con)}}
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
    s = CS._latest(con)
    return {"nouvelle": {**n, "session": s}, "campagne_suivante": RP.campagne_suivante(con, cod, s), "fiche_suivante": PO.suivante(con, cod, s),
            "avant": AV.lire(con, cod), "jpo": JPO.for_formation(con, cod), "grille": GR.for_formation(con, cod),
            "criteres": CRT.for_formation(con, cod), "quotas": QU.for_formation(con, cod), "voeu_multiple": MU.for_formation(con, cod),
            "handicap": HA.for_formation(con, cod), "immersion": IMM.for_formation(con, cod)}
