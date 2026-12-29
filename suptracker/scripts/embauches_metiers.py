#!/usr/bin/env python3
"""The youth hiring figure of each job page: which Insee profession each Onisep job is, and how its CDI hires moved.

    python scripts/embauches_metiers.py             writes data/embauches/metiers.json
    python scripts/embauches_metiers.py --verifier  says whether the file on disk is what the sources give (exit 1 if not)

Two inputs: the LIFT pack (data/sources/ia-metiers.zip: monthly CDI hires per Insee profession, Dares, private sector) and the
REVIEWED table data/embauches/metier_profession.csv (one row per job). The table replaces the rule « the profession weighing the
most in the job's ROME sheet », which gave the gardeners' figure to the architects: 475 of the 832 job pages with a figure showed
another profession (owner, 2026-12-28). A job without a sure profession has no figure.

The change compares the mean of the last twelve months with 2019, and with November 2022. Against 2019 it is a RANGE: the series are
smoothed, and the Covid fall of 2020 leaks into the last months of 2019, so the first 6, 9 or 12 months of 2019 do not give the same change.
The range holds the three. The pack also gives raw counts, by fifth of exposure (never by profession). On its 120 comparable series (age, sex,
fifth), against the change measured on the raw calendar 2019: January-June understates it (2.6 points on average), January-September gives it
back (+0.4, 1.7 at worst), the whole year overstates it (+3.5, 5.2 at worst). January-March is 5.6 points too low, on every series: it is
left out of the range. It still tells whether 2019 is a base at all: when the changes counted from the first 3 to the whole 12 months spread over
more than 20 printed points, the smoothed year halves under the Covid fall (waiters, cooks, hotel staff) and there is no figure (« covid »). A job
whose professions do not all have a figure has none, and `sans` says why.

Who the figure leaves out is a Dares figure, quoted (portraits statistiques des métiers, 2023-2025): the share of the self-employed, and the share
of employees whose employer is public, in the Dares family of the job. data/embauches/famille_dares.csv is the reviewed link (a job, or else its
profession, to a family); it covers every profession whose first Dares family reaches 25 %, or says why no family is named. A job
mostly done on one's own account, whose Insee profession is mostly made of other jobs, has no figure (podiatrist, speech therapist, orthoptist:
« Autres spécialistes de la rééducation, salariés »). A job named by its profession keeps it, with the share (physiotherapist, hotel manager)."""
from __future__ import annotations

import csv
import io
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suptracker.embauches import LARGE, arrondi  # noqa: E402 - one definition of the printed figure
from suptracker.robustesse_emprunts import _xlsx_rows  # noqa: E402 - the Dares workbooks, which openpyxl refuses
PACK = ROOT / "data" / "sources" / "ia-metiers.zip"
TABLE = ROOT / "data" / "embauches" / "metier_profession.csv"
FAMILLES = ROOT / "data" / "embauches" / "famille_dares.csv"
STATUTS = ROOT / "data" / "sources" / "Qualité de l'emploi - évolution de la structure par statut et type de contrat.xlsx"
EMPLOYEURS = ROOT / "data" / "sources" / "Caractéristiques des employeurs - catégories employeurs.xlsx"
PERIODE = "2023-2025"
BAISSE = -0.125                        # printed as −15 % or more (rounded to 5 points)
PART = 0.25                  # from a quarter on, the page says who is left out
SORTIE = ROOT / "data" / "embauches" / "metiers.json"
AGES = {"21-29": "jeunes", "30-49": "age_30_49"}
BASE = "2019"
FENETRES = (6, 9, 12)         # the first months of 2019 that make the range
TEMOIN = 3                   # January to March: never printed, but it says whether 2019 holds still, see `instable`
CENTRE = 9                   # January to September: the closest to the raw counts, see above
REFERENCE = "2022-11"


def _csv(z: zipfile.ZipFile, name: str) -> list[dict]:
    n = next(x for x in z.namelist() if x.endswith("/lift/" + name))
    with z.open(n) as f:
        return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")))


def raison(motif: str) -> str:
    """The closed code of a motive of the table: what the page says when it has no figure."""
    return next((c for debut, c in (("profession sans série", "serie"), ("recrutement par concours", "concours"), ("recrutement surtout en contrats courts", "courts"),
                                    ("employeurs habituels hors", "champ"), ("exercice surtout à son compte", "independants")) if motif.startswith(debut)), "profession")


def lire_table(path: Path = TABLE) -> dict[str, tuple[list[str], str]]:
    """{job: ([professions], why it has none)} of the reviewed table."""
    out: dict[str, tuple[list[str], str]] = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["met_id"] in out:
                raise ValueError(f"{r['met_id']} : deux lignes")
            out[r["met_id"]] = (r["pcs"].split(), "") if r["decision"] == "retenu" else ([], raison(r["motif"]))
    return out


def parts(path: Path, colonne: str) -> dict[str, tuple[str, float]]:
    """{Dares family: (its name, the share of `colonne`)} for the last period of a Dares workbook."""
    return {str(r[0]): (str(r[1]).strip(), float(r[4])) for r in _xlsx_rows(path)[1:] if len(r) > 4 and r[2] == colonne and r[3] == PERIODE and r[4] is not None}


def lire_familles(path: Path = FAMILLES) -> dict[str, tuple[str, str]]:
    """{job or profession: (Dares family, the name the page prints)}, two '' when none is sure."""
    with open(path, encoding="utf-8", newline="") as f:
        return {r["cle"]: (r["fap"], r["famille"]) for r in csv.DictReader(f)}


def hors_champ(metiers: dict[str, list[str]]) -> dict[str, dict]:
    """{job: who its figure leaves out}: the self-employed and the public employers' staff, from a quarter of the Dares family on."""
    liens = lire_familles()
    lus = {"compte": parts(STATUTS, "Non-salariés, chefs d'entreprise"), "public": parts(EMPLOYEURS, "Etat, collectivités, hôpitaux publics")}
    out: dict[str, dict] = {}
    for m, pros in metiers.items():
        cles = [m] if m in liens else [p for p in pros if p in liens]
        faps = [liens[c] for c in cles if liens[c][0]]
        if len(faps) > 1:
            raise ValueError(f"{m} : plusieurs familles, une ligne pour ce métier est nécessaire")
        if not faps or not pros:
            continue
        fap, famille = faps[0]
        for nom, d in lus.items():
            # a detailed family the Dares gives no share for is not a low share: the family above it, by its own name
            famille_lue, part = (famille, d[fap][1]) if fap in d else d.get(fap[:5], ("", 0)) if len(fap) > 5 else ("", 0)
            if part >= PART:
                out.setdefault(m, {})[nom] = {"famille": famille_lue, "part": round(part, 3)}
    return out


def douze_mois(mois: list[str]) -> list[str]:
    return sorted(mois)[-12:]


def instable(s: dict[str, float], recent: float) -> bool:
    """The smoothed 2019 falls too much to be a base: the change depends on the months counted by more than LARGE printed points."""
    an = [1 + s[f"{BASE}-{m:02d}"] for m in range(1, 13)]
    v = [recent / (sum(an[:n]) / n) - 1 for n in (TEMOIN, *FENETRES)]
    return arrondi(max(v)) - arrondi(min(v)) > LARGE


def fourchette(s: dict[str, float], recent: float) -> tuple[float, float, float]:
    """(lowest, highest, central) change against 2019, over the three ways of counting 2019."""
    an = [1 + s[f"{BASE}-{m:02d}"] for m in range(1, 13)]
    v = {n: recent / (sum(an[:n]) / n) - 1 for n in FENETRES}
    return min(v.values()), max(v.values()), v[CENTRE]


def calcule(pack: Path = PACK, table: Path = TABLE) -> dict:
    with zipfile.ZipFile(pack) as z:
        emb, pros = _csv(z, "embauches_professions.csv"), _csv(z, "professions.csv")
        meta = json.loads(z.read(next(x for x in z.namelist() if x.endswith("/lift/tracker.json"))))
    metiers = lire_table(table)
    voulus = {p for v, _w in metiers.values() for p in v}
    serie: dict = {}
    toutes: dict = {}                       # the young of every profession of the source, whether a job of the site reads it or not
    for r in emb:
        if AGES.get(r["age"]) == "jeunes" and r["embauches_cdi"].strip():
            toutes.setdefault(r["pcs"], {})[r["mois"]] = float(r["embauches_cdi"])
        if r["pcs"] in voulus and r["age"] in AGES and r["embauches_cdi"].strip():
            serie.setdefault((r["pcs"], AGES[r["age"]]), {})[r["mois"]] = float(r["embauches_cdi"])
    derniers = douze_mois(list({r["mois"] for r in emb}))
    annee = [f"{BASE}-{m:02d}" for m in range(1, 13)]
    info = {r["pcs"]: r for r in pros}
    professions, manque = {}, {}
    for p in sorted(voulus):
        ligne: dict = {}
        for a in AGES.values():
            s = serie.get((p, a), {})
            # the source publishes the gap to November 2022; a missing month: no figure, never a shorter mean
            if any(m not in s for m in derniers + annee):
                continue
            recent = sum(1 + s[m] for m in derniers) / 12
            if any(1 + s[m] <= 0 for m in annee):
                continue
            bas, haut, centre = fourchette(s, recent)
            if instable(s, recent):
                if a == "jeunes":
                    manque[p] = "covid"
                continue
            if a == "jeunes":        # did the end of the smoothed 2019 already fall? only then is the Covid what widens the range
                ligne["chute"] = s[f"{BASE}-12"] < s[f"{BASE}-06"]
            ligne[a] = [round(bas, 6), round(haut, 6)] + ([round(centre, 6), round(recent - 1, 6)] if a == "jeunes" else [])
        if "jeunes" not in ligne:
            manque.setdefault(p, "serie")
            continue
        i = info[p]
        professions[p] = {"libelle": i["libelle"].strip(), "moins_30": int(float(i["salaries"]) * float(i["part_moins_30"])) if i["salaries"] and i["part_moins_30"] else None,
                          **ligne}
    servis = {m: v if v and all(p in professions for p in v) else [] for m, (v, _w) in sorted(metiers.items())}
    sans = {m: w or next(manque[p] for p in v if p in manque) for m, (v, w) in sorted(metiers.items()) if not servis[m]}
    utiles = {p for v in servis.values() for p in v}
    recents = [sum(s[m] for m in derniers) / 12 for s in toutes.values() if all(m in s for m in derniers)]
    ensemble = {"professions": len(recents), "baisses": sum(x <= BAISSE for x in recents)}       # since November 2022, the source's own reference
    return {"base": BASE, "ensemble": ensemble, "hors_champ": hors_champ(servis), "periode": PERIODE, "reference": REFERENCE, "debut": derniers[0], "mois": derniers[-1], "livraison": meta["livraison"],
            "professions": {p: x for p, x in professions.items() if p in utiles}, "metiers": servis, "sans": sans}


def texte(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"


def main(argv: list[str]) -> int:
    t = texte(calcule())
    if "--verifier" in argv:
        pareil = SORTIE.exists() and SORTIE.read_text(encoding="utf-8") == t
        print("à jour" if pareil else "data/embauches/metiers.json n'est pas ce que donnent les sources : relancez le script")
        return 0 if pareil else 1
    SORTIE.write_text(t, encoding="utf-8")
    d = json.loads(t)
    print(f"{len(d['metiers'])} métiers, {sum(bool(v) for v in d['metiers'].values())} avec un chiffre, "
          f"{len(d['professions'])} professions")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
