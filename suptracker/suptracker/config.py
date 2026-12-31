"""Dataset registry and build settings."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ODS_BASE = os.environ.get(
    "SIES_ODS_BASE", "https://data.enseignementsup-recherche.gouv.fr/api/explore/v2.1"
)
# Ministry of National Education open-data portal (lycées: IPS, IVAL)
EDU_ODS_BASE = os.environ.get("EDU_ODS_BASE", "https://data.education.gouv.fr/api/explore/v2.1")

YEARS: tuple[int, ...] = (2022, 2023, 2024, 2025)
# The campaign after YEARS: ingested when SIES publishes it (never under another year), but not built until the
# site is updated for it (labels, forecasts, hold-outs); ingest.py flags its arrival.
NEXT_YEAR = max(YEARS) + 1
LATEST_YEAR = max(YEARS)


def years_span(sep: str = "–") -> str:
    """« 2022–2025 »: the campaigns the site serves, read from YEARS (PR T3: never typed in a page or a method text)."""
    return f"{min(YEARS)}{sep}{max(YEARS)}"


def years_a() -> str:
    """« 2022 à 2025 »."""
    return f"{min(YEARS)} à {max(YEARS)}"


# Sprint A3 (owner, 2026-12-05): a published indicator whose CALCULATION changed. Each entry = the first campaign of a new
# calculation: values on either side are not comparable, so no trend, forecast error or stability measure may cross it
# (rupture.py measures the break on the public reports at build; the pages say it). 2025: the ministry's access rate is the
# figure of the formation's public report (frozen in July) on 99.9 % of formations; in 2022-2024 it stood above it.
# The published last-called ranks changed with it: in 2025 their sum over the confirmed candidates IS the access rate on every
# formation (about three in ten before), so the depth of call read from them changed too.
# Elite red team (2026-12-05): the three `part_terminale_*_en_position_admis_pp` shares are shares of the candidates « en
# position », the very population whose counting changed: per formation the bac général share moved by -3.6 points in 2025
# (+0.6 and -0.3 the two campaigns before), -5 points in BTS and BUT. Declared with the rate: neither forecast nor joined across.
PARTS_EN_POSITION = tuple(f"part_terminale_{v}_en_position_admis_pp" for v in ("generale", "techno", "pro"))
RUPTURES: dict[str, tuple[int, ...]] = {"taux_acces_ens": (2025,), "rang_dernier_appele": (2025,), **{c: (2025,) for c in PARTS_EN_POSITION}}


def meme_calcul(indicator: str, a: int, b: int) -> bool:
    """Are campaigns `a` and `b` of `indicator` published under the same calculation (no break between them)?"""
    lo, hi = min(a, b), max(a, b)
    return not any(lo < y <= hi for y in RUPTURES.get(indicator, ()))


def transitions(indicator: str, years: tuple[int, ...] | None = None) -> tuple[int, ...]:
    """The campaigns t of `years` whose move from t - 1 can be measured: both served, same calculation."""
    ys = YEARS if years is None else years
    return tuple(t for t in sorted(ys) if t - 1 in ys and meme_calcul(indicator, t - 1, t))


DATA_DIR = Path(os.environ.get("SUPTRACKER_DATA", Path(__file__).resolve().parents[1] / "data"))
RAW_DIR = DATA_DIR / "raw"
DB_PATH = DATA_DIR / "suptracker.duckdb"
# The small tables committed with the code and read when a page is served (data/metiers, data/apres, data/embauches): always the ones next to the
# package. SUPTRACKER_DATA may name another folder (Docker's /data volume), which holds the warehouse and none of them.
REPO_DATA = Path(__file__).resolve().parents[1] / "data"

LOW_N_THRESHOLD = 10          # acc_tot below this -> low-denominator warning
MIN_PEERS = 5                 # fewer peers than this -> peer quantiles flagged unstable
LINK_MIN_SCORE = 0.60         # label similarity floor for the secondary linker
LINK_MIN_MARGIN = 0.10        # best candidate must beat runner-up by this much


@dataclass(frozen=True)
class Dataset:
    key: str                  # local name (raw/<key>.parquet)
    ods_ids: tuple[str, ...]  # tried in order; SIES has re-published some datasets under new ids
    kind: str                 # "voeux" | "specialites" | "cartographie" | "reference" | "lycee"
    year: int | None = None
    base: str | None = None   # ODS portal; None = the SIES portal
    url: str | None = None    # a direct file (csv or zip of xml) instead of an ODS export
    optional: bool = False    # a failed download is reported, not fatal (an external host must not block the refresh)


DATASETS: tuple[Dataset, ...] = (
    # The rolling id "fr-esr-parcoursup" holds the LATEST campaign: when SIES publishes the next one, it moves to the new
    # campaign and the previous one gets a frozen "_<year>" id. Each file is kept only if its own session column is the
    # registry year (ingest.check_session), so a rollover never loads one campaign under another's year.
    Dataset("parcoursup_2026", ("fr-esr-parcoursup_2026", "fr-esr-parcoursup"), "voeux", 2026, optional=True),
    Dataset("parcoursup_2025", ("fr-esr-parcoursup_2025", "fr-esr-parcoursup"), "voeux", 2025),
    Dataset("parcoursup_2024", ("fr-esr-parcoursup_2024",), "voeux", 2024),
    Dataset("parcoursup_2023", ("fr-esr-parcoursup_2023",), "voeux", 2023),
    Dataset("parcoursup_2022", ("fr-esr-parcoursup_2022",), "voeux", 2022),
    # 2021–2024 specialty outcomes. The original id was superseded by "-2" on the SIES portal.
    Dataset(
        "specialites_2021_2024",
        (
            "fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-2",
            "fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux",
        ),
        "specialites",
    ),
    Dataset(
        "specialites_2025",
        ("fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-3",),
        "specialites",
    ),
    Dataset("cartographie", ("fr-esr-cartographie_formations_parcoursup",), "cartographie"),
    # MESR register of the main higher-education establishments (Paysage id, UAI, type, sector)
    Dataset("etablissements", ("fr-esr-principaux-etablissements-enseignement-superieur",), "reference"),
    # Sprint 4, lycée profile (Education ministry portal): social position index and value added
    Dataset("ips_lycees", ("fr-en-ips-lycees-ap2023",), "lycee", base=EDU_ODS_BASE),
    Dataset("ival_lycees_gt", ("fr-en-indicateurs-de-resultat-des-lycees-gt_v2",), "lycee", base=EDU_ODS_BASE),
    # Sprint 7, gateways: MonMaster applications and admissions per master programme (SIES portal)
    Dataset("monmaster_2024_2025", ("fr-esr-mon_master",), "master"),
    Dataset("monmaster_2023", ("fr-esr-mon_master_2023",), "master"),
    # Sprint 8, insertion: university graduates (SIES) and vocational diplomas, BTS included (DEPP)
    Dataset("insersup", ("fr-esr-insersup",), "insertion"),
    Dataset("inserjeunes_lycee", ("fr-en-inserjeunes-lycee_pro-formation-fine",), "insertion", base=EDU_ODS_BASE),
    Dataset("inserjeunes_cfa", ("fr-en-inserjeunes-cfa-formation_fine",), "insertion", base=EDU_ODS_BASE),
    # Sprint V1 « Étudier là-bas » (owner, 2026-11-15): the Crous residences and restaurants (SIES portal) and the rent
    # indicators of the "Carte des loyers" (Ministère de la Transition écologique, 1-2 room flats, per commune, 2025);
    # optional: a failed download leaves the cost card without its local lines, never the refresh blocked
    Dataset("crous_logement", ("fr_crous_logement_france_entiere",), "vie", optional=True),
    Dataset("crous_restauration", ("fr_crous_restauration_france_entiere",), "vie", optional=True),
    Dataset("loyers_app12_2025", (), "vie", optional=True,
            url="https://static.data.gouv.fr/resources/carte-des-loyers-indicateurs-de-loyers-dannonce-par-commune-en-2025/20251211-144934/pred-app12-mef-dhup.csv"),
    # sprint V2: every commune and its centre (API Géo, DINUM), for the distance from the student's town, computed in the browser
    Dataset("communes_geo", (), "vie", optional=True,
            url="https://geo.api.gouv.fr/communes?fields=nom,code,codeDepartement,centre&format=json&geometry=centre"),
)


def parquet_export_url(ods_id: str, base: str | None = None) -> str:
    # limit=-1 = every row. Without it the portal served the first 40,000 rows of the Parcoursup map as a complete answer
    # (30 December 2026: 2020 to 2022 only, so the site lost the 2027 map's new formations)
    return f"{base or ODS_BASE}/catalog/datasets/{ods_id}/exports/parquet?limit=-1"


def dataset_url(ods_id: str, base: str | None = None) -> str:
    return f"{base or ODS_BASE}/catalog/datasets/{ods_id}"


def records_url(ods_id: str) -> str:
    return f"{ODS_BASE}/catalog/datasets/{ods_id}/records"
