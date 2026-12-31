"""The youth hiring fact of a job page (owner, 2026-12-28): the CDI hires of 21-29 year olds in the job's own Insee profession.

Read from data/embauches/metiers.json, written by scripts/embauches_metiers.py from the LIFT pack (Dares, private sector) and the
reviewed job -> profession table. An ESTIMATE of SupCompass: twelve months against 2019, said in words, because the source publishes
smoothed trends and not counts by profession. It is a RANGE: the Covid fall leaks into the end of that smoothed 2019, so the change depends on
the months of 2019 that are counted (scripts/embauches_metiers.py). It never enters the Robustesse score, and never says anything of a person's chances."""
from __future__ import annotations

import json
from functools import lru_cache

from . import config

AUTANT, NET = 10, 30     # on the ROUNDED figure: « à peu près autant » up to 10 % either way, « nettement » from 30 % on
PETITE = 3_000           # fewer employees under 30: the figure is said to be fragile
LARGE = 20               # a printed range wider than 20 points says nothing: no figure
PALIERS = ("nettement_moins", "moins", "autant", "plus", "nettement_plus")      # the scale, from less to more
SOURCE_PARTS = "Dares, portraits statistiques des métiers (2023-2025) : part des indépendants et des employeurs publics, par famille de métiers (hors calcul)"
SANS = ("profession", "serie", "concours", "courts", "champ", "independants", "covid")      # why a job has no figure (closed list)


def arrondi(x: float) -> int:
    """The printed figure: rounded to 5 points, half away from zero (the page's Math.round reads the same)."""
    n = int(abs(x) * 20 + 0.5) * 5
    return n if x > 0 else -n


def palier(x: float) -> str:
    """The word of a change, five steps: the source publishes smoothed trends, a finer reading would claim a precision it lacks."""
    n = abs(arrondi(x))                    # one printed figure, one word
    if n <= AUTANT:
        return "autant"
    return ("nettement_" if n >= NET else "") + ("plus" if x > 0 else "moins")


def mot(bas: float, haut: float) -> str:
    """The word of a range: « nettement » and « à peu près autant » only when both ends say it; one end « autant », the other lower:
    « autant ou moins »."""
    a, b = PALIERS.index(palier(bas)), PALIERS.index(palier(haut))
    if a == b:
        return PALIERS[a]
    if b == 2:
        return "autant_moins"
    if a == 2:
        return "autant_plus"
    return "moins" if b < 2 else "plus" if a > 2 else "autant"


def commun(ecarts: list[list[float]]) -> str | None:
    """One word for the professions of a job: the same one, or the word of the joined range when the printed ranges overlap or follow one
    another (one printed step, 5 points) and stay within LARGE points; None when the figures differ."""
    mots = {mot(*e[:2]) for e in ecarts}
    if len(mots) == 1:
        return mots.pop()
    x = sorted((arrondi(e[0]), arrondi(e[1])) for e in ecarts)
    haut = x[0][1]
    for b, h in x[1:]:
        if b > haut + 5:
            return None
        haut = max(haut, h)
    return mot(min(e[0] for e in ecarts), max(e[1] for e in ecarts)) if haut - x[0][0] <= LARGE else None


def depuis(bas: float, centre: float, reference: float) -> str | None:
    """How hires moved after November 2022, when they stood above 2019 then (a tenth at least, and on the printed figures too); None when they did not."""
    if 1 + centre < 1.1 * (1 + reference):
        return None
    if arrondi(bas) <= arrondi(reference):
        return None
    n = arrondi(reference)
    return "baisse" if n < -AUTANT else "hausse" if n > AUTANT else "stable"


@lru_cache(maxsize=1)
def _lues() -> dict:
    return json.loads((config.REPO_DATA / "embauches" / "metiers.json").read_text(encoding="utf-8"))


def _donnees() -> dict:
    try:
        return _lues()
    except (OSError, ValueError):          # never kept: the next page tries again
        return {}


def dates() -> dict:
    """The base and the period of every figure ({} without the file)."""
    d = _donnees()
    return {k: d[k] for k in ("base", "reference", "debut", "mois", "livraison", "periode") if k in d}


def for_metier(met_id: str) -> dict | None:
    """The job's professions with their change and its word; {'professions': [], 'sans': why} for a job without a sure figure; None for
    a job the table does not know (or no file): the page then says nothing."""
    d = _donnees()
    if met_id not in d.get("metiers", {}):
        return None
    pros = []
    for p in d["metiers"][met_id]:
        x = d["professions"][p]
        bas, haut, centre, reference = x["jeunes"]
        pros.append({"pcs": p, "libelle": x["libelle"], "palier": mot(bas, haut), "jeunes": {"bas": bas, "haut": haut, "reference": reference},
                     "depuis": depuis(bas, centre, reference), "age_30_49": mot(*x["age_30_49"]) if "age_30_49" in x else None,
                     "petite": x["moins_30"] is not None and x["moins_30"] < PETITE, "chute": x["chute"]})
    hors = d["hors_champ"].get(met_id, {})
    return {"professions": pros, "sans": d["sans"].get(met_id), "palier": commun([d["professions"][p]["jeunes"] for p in d["metiers"][met_id]]) if pros else None,
            "compte": hors.get("compte"), "public": hors.get("public"), "generale": 2 * d["ensemble"]["baisses"] > d["ensemble"]["professions"],
            **dates()}
