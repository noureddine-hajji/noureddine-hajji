"""PR S2 (owner, 2026-12-01): « Combien on gagne » on a job page.

What the official data publish (checked on the first files the `suptracker-salaires` workflow fetched, 2026-12-01):

* Insee, « Salaires dans le secteur privé par catégorie socioprofessionnelle détaillée » (Licence Ouverte): the MEAN net monthly
  salary converted to a full-time equivalent (`SALAIRE_NET_EQTP_MENSUEL_MOYENNE`), and the full-time-equivalent headcount, per
  PCS-ESE profession (370 codes), crossed with age band, sex, sector, firm size and working time. No median, no quartile (the
  QUANTILE dimension holds only the total). The latest file is read (TIME_PERIOD 2025 in the 2026-11 release).
* Insee, « Salaires dans la fonction publique par catégorie socioprofessionnelle détaillée »: the same mean for civil servants and
  public employees (72 PCS-ESE codes, TIME_PERIOD 2024 in the same release).
* The Dares « Portraits statistiques des métiers » page refused the robot (anti-bot page): no Dares figure is used.

A job reaches professions through official tables only: its ROME codes (Onisep, else the sprint-13 name links, flagged) ->
FAP-2009 families (Dares SAS program, sprint 13) -> PCS 2003 professions of each family (the Dares xls « Table de correspondance
PCS-2003, Rome-V3 vers Fap-2009 », the column the sprint-13 red team already reads), matched to the Insee PCS-ESE code of the SAME
code (case only). A PCS-ESE code the 2003 table does not carry (codes split in 2017, e.g. 541B/541C) gets no link: never a guess.

Rules: the published MEAN as published (« salaire moyen », never « médian »), with its year and headcount; per job the list of its
professions with their own figures and the RANGE (lowest - highest mean), never an average over professions; « moins de 30 ans »
is the mean of the under-30s of the same profession, said to be an age band, not a starting salary, published in both sectors
(52 of the 71 public professions have one); private and public apart;
professions sorted by headcount, never by salary; never « vous gagnerez ».
"""
from __future__ import annotations

import csv
import functools
import gzip
import io
import re
from pathlib import Path

import duckdb

from . import aides, config
from . import sources as SRC
from .nomenclatures import fold

MEASURE = "SALAIRE_NET_EQTP_MENSUEL_MOYENNE"
HEADCOUNT = "EFFECTIFS_EQTP"
FAP2009_XLS = "Table de correspondance PCS-2003, Rome-V3 vers Fap-2009.xls"
SECTEURS = {"prive": "DS_DERA_PRIVE_ANNUEL", "public": "DS_DERA_PUBLIC_ANNUEL"}
# the « everything » value of every other dimension (the total row of a profession)
TOTALS = {"ACTIVITY": "_T", "NUMBER_EMPL": "_T", "SEX": "_T", "WKTIME": "_T", "CIVILSERVANT_STATUS": "_T", "PUBLIC_LEGAL_FORM": "_T",
          "QUANTILE": "_T"}
AGES = {"_T": "tous", "Y_LT30": "moins_30"}
PCS = re.compile(r"^\d{3}[A-Z]$")
# PR S4 (owner, 2026-12-01): the household PCS 2003 codes the PCS-ESE splits, each to the PCS-ESE 2017 codes the owner CONFIRMED
# (Insee publishes no table between the two: never a guess beyond this list). Each key is absent from Insee's PCS-ESE 2017 list,
# each target is in it with the same first 3 digits (red team SM9). 352b « auteurs littéraires » is not split (the same code
# exists in the PCS-ESE): Insee simply publishes no salary for it, so it stays « sans salaire publié ».
PCS_ESE_SPLITS = {"342E": ("342F", "342G", "342H"), "342A": ("342B",), "561A": ("561B", "561C"), "461A": ("461B",),
                  "543D": ("543G", "543H"), "656A": ("656C",)}


def _read(path: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(gzip.decompress(path.read_bytes()).decode("utf-8-sig")), delimiter=";"))


def latest(d: Path, prefix: str, kind: str) -> Path | None:
    """The newest file of a dataset (`kind` = data or metadata), by the year in its name."""
    best = None
    for p in d.glob(f"*{prefix}_*_{kind}.csv.gz"):
        m = re.search(rf"{prefix}_(\d{{4}})_{kind}", p.name)
        if m and (best is None or int(m.group(1)) > best[0]):
            best = (int(m.group(1)), p)
    return best[1] if best else None


def read_sector(d: Path, prefix: str) -> tuple[dict, dict]:
    """({pcs: {annee, tous, moins_30, eqtp, eqtp_moins_30}}, {pcs: label}) from the newest data and metadata files."""
    data, meta = latest(d, prefix, "data"), latest(d, prefix, "metadata")
    out: dict = {}
    if data is None:
        return out, {}
    for r in _read(data):
        if any(r.get(k, v) != v for k, v in TOTALS.items()) or r.get("AGE") not in AGES or not PCS.match(r.get("PCS_ESE") or ""):
            continue
        try:
            v = float(r["OBS_VALUE"])
        except (TypeError, ValueError):
            continue                                 # a masked or empty cell is no figure
        x = out.setdefault(r["PCS_ESE"], {"annee": int(r["TIME_PERIOD"])})
        age = AGES[r["AGE"]]
        if r["DERA_MEASURE"] == MEASURE:
            x[age] = v
        elif r["DERA_MEASURE"] == HEADCOUNT:
            x["eqtp" if age == "tous" else "eqtp_moins_30"] = v
    labels = {}
    if meta is not None:
        for r in _read(meta):
            if r.get("COD_VAR") == "PCS_ESE" and PCS.match(r.get("COD_MOD") or ""):
                labels[r["COD_MOD"]] = r["LIB_MOD"]
    return {k: v for k, v in out.items() if "tous" in v}, labels


def read_fap_pcs(path: Path) -> list[tuple[str, str, str]]:
    """(FAP-2009 family, PCS 2003 code upper-cased, its label) from the Dares xls (family column filled down, as sprint 13
    reads it)."""
    import xlrd
    sh = xlrd.open_workbook(str(path)).sheet_by_name("Table")
    out, fap = set(), None
    for i in range(sh.nrows):
        r = [str(x).strip() for x in sh.row_values(i)]
        if re.match(r"^[A-Z]\d[A-Z]\d{2}$", r[0]):
            fap = r[0]
        elif re.match(r"^[A-Z]\d[A-Z]$|^[A-Z]$", r[0]):
            fap = None
        if fap and re.match(r"^\d{3}[a-z]$", r[2]):
            out.add((fap, r[2].upper(), re.sub(r"\s+", " ", r[3])))
    return sorted(out)


def non_salarie(pcs: str) -> bool:
    """PR S3: a PCS 2003 profession of the self-employed groups (1 farmers, 2 craftsmen, shopkeepers and business owners,
    category 31 liberal professions). Many of them work on their own account, and an independent's income is not a salary:
    the Insee files count only the employees (a salaried dentist 311C, a company head paid as an employee 23x, «artisans
    salariés de leur entreprise» 210X have figures)."""
    return pcs[:1] in ("1", "2") or pcs[:2] == "31"


def build(con, d: Path | None = None, sources: Path | None = None) -> dict:
    """core.salaire_pcs (one row per sector x profession) and core.salaire_fap_pcs (FAP-2009 -> PCS)."""
    d = d or (Path(__file__).resolve().parents[1] / "data" / "salaires")
    src = (sources or Path(__file__).resolve().parents[1] / "data" / "sources") / FAP2009_XLS
    con.execute("""CREATE OR REPLACE TABLE core.salaire_pcs (secteur VARCHAR, pcs VARCHAR, libelle VARCHAR, annee INTEGER,
                   moyenne DOUBLE, moyenne_moins_30 DOUBLE, eqtp DOUBLE, eqtp_moins_30 DOUBLE)""")
    con.execute("CREATE OR REPLACE TABLE core.salaire_fap_pcs (fap2009 VARCHAR, pcs VARCHAR, libelle VARCHAR)")
    con.execute("CREATE OR REPLACE TABLE core.salaire_pcs_split (pcs2003 VARCHAR, pcs VARCHAR)")
    con.executemany("INSERT INTO core.salaire_pcs_split VALUES (?, ?)", [(k, t) for k, ts in sorted(PCS_ESE_SPLITS.items()) for t in ts])
    n = {}
    for sect, prefix in SECTEURS.items():
        rows, labels = read_sector(d, prefix)
        if rows:          # Codex, PR #148: a missing or empty file leaves the table empty, never stops the warehouse build
            con.executemany("INSERT INTO core.salaire_pcs VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            [(sect, k, labels.get(k), v["annee"], v["tous"], v.get("moins_30"), v.get("eqtp"), v.get("eqtp_moins_30"))
                             for k, v in sorted(rows.items())])
        n[sect] = len(rows)
    if src.exists():
        pairs = read_fap_pcs(src)
        if pairs:
            con.executemany("INSERT INTO core.salaire_fap_pcs VALUES (?, ?, ?)", pairs)
        n["fap_pcs"] = len(pairs)
    return n


def _ready(con) -> bool:
    try:
        return con.execute("SELECT count(*) FROM core.salaire_pcs").fetchone()[0] > 0
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001 - warehouse built before PR S2
        return False


def for_codes(con, codes: list[dict]) -> dict | None:
    """The salary block of a job page from its sprint-13 codes: every profession of every FAP-2009 family of its ROME codes."""
    if not _ready(con) or not codes:
        return None
    faps = sorted({f["code"] for c in codes for f in (c.get("fap2009") or [])})
    moins_sur = any(c.get("origine") not in (None, "onisep") for c in codes)
    if not faps:
        return {"status": "sans_famille", "professions": []}
    q = ", ".join("?" * len(faps))
    # PR S4: a 2003 code the owner confirmed as split reaches its PCS-ESE codes (`via` names the 2003 profession); any other code
    # reaches the SAME code only
    try:
        con.execute("SELECT 1 FROM core.salaire_pcs_split LIMIT 1")
        split = "LEFT JOIN core.salaire_pcs_split x ON x.pcs2003 = l.pcs"
        eff, via = "coalesce(x.pcs, l.pcs)", "CASE WHEN x.pcs IS NULL THEN NULL ELSE l.pcs END"
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001 - warehouse built before PR S4
        split, eff, via = "", "l.pcs", "NULL"
    # Codex, PR #150: a warehouse built before PR S3 has no label column on the FAP -> PCS table
    cols = {r[0] for r in con.execute("""SELECT column_name FROM information_schema.columns
                                         WHERE table_schema = 'core' AND table_name = 'salaire_fap_pcs'""").fetchall()}
    lab = "l.libelle" if "libelle" in cols else "NULL"
    rows = con.execute(f"""
        WITH m AS (SELECT l.fap2009, {eff} AS pcs, {via} AS via, {lab} AS via_lib FROM core.salaire_fap_pcs l {split}
                   WHERE l.fap2009 IN ({q}))
        SELECT s.pcs, any_value(s.libelle), s.secteur, any_value(s.annee), any_value(s.moyenne), any_value(s.moyenne_moins_30),
               any_value(s.eqtp), list(DISTINCT m.fap2009 ORDER BY m.fap2009),
               list(DISTINCT [m.via, m.via_lib] ORDER BY [m.via, m.via_lib]) FILTER (WHERE m.via IS NOT NULL)
        FROM m JOIN core.salaire_pcs s USING (pcs) GROUP BY s.pcs, s.secteur""", faps).fetchall()
    prof: dict = {}
    for pcs, lib, sect, annee, moy, m30, eqtp, fams, vias in rows:
        p = prof.setdefault(pcs, {"pcs": pcs, "libelle": lib, "familles": fams})
        p[sect] = {"annee": annee, "moyenne": moy, "moins_30": moins_30(sect, pcs, m30), "eqtp": eqtp}
        p["libelle"] = p["libelle"] or lib
        if vias:
            p["via"] = [{"pcs": v[0], "libelle": v[1]} for v in vias]
    out = sorted(prof.values(), key=lambda p: (-((p.get("prive") or {}).get("eqtp") or 0), -((p.get("public") or {}).get("eqtp") or 0),
                                                p["libelle"] or "", p["pcs"]))
    # PR S3: the professions of the families mostly exercised on one's own account: the figures count only their employees
    try:
        compte = con.execute(f"""SELECT DISTINCT pcs, libelle FROM core.salaire_fap_pcs WHERE fap2009 IN ({q})""", faps).fetchall()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001 - warehouse built before PR S3 (no label column)
        compte = []
    a_son_compte = sorted(({"pcs": c, "libelle": lib} for c, lib in compte if non_salarie(c)), key=lambda x: (x["libelle"] or "", x["pcs"]))
    # PR S3: the salaried professions of the families the Insee files carry no figure for (a household PCS 2003 code the PCS-ESE
    # splits, e.g. 342e « chercheurs de la recherche publique », or a profession Insee does not publish): named, never guessed
    reached = {v["pcs"] for p in prof.values() for v in p.get("via", [])}
    sans_chiffre = sorted(({"pcs": c, "libelle": lib} for c, lib in compte if not non_salarie(c) and c not in prof and c not in reached),
                          key=lambda x: (x["libelle"] or "", x["pcs"]))
    def span(sect, key):
        v = [p[sect][key] for p in out if p.get(sect) and p[sect].get(key) is not None]
        return [min(v), max(v)] if v else None
    status = "ok" if out else "a_son_compte" if a_son_compte and all(non_salarie(c) for c, _ in compte) else "sans_salaire"
    return {"status": status, "familles": faps, "moins_sur": moins_sur, "professions": out, "a_son_compte": a_son_compte,
            "sans_chiffre": sans_chiffre,
            "fourchette": {s: span(s, "moyenne") for s in SECTEURS}, **_jeunes(out),
            "annees": {s: next((p[s]["annee"] for p in out if p.get(s)), None) for s in SECTEURS}}


# Sprint 12 (owner, 2026-12-30: « oui, lance le sprint 12 »): the headline figure of a job page is the figure of a PROFESSION, and that
# profession is not always the job (a « greffier » read the mean salary of the « Avocats »). for_metier says, on top of for_codes:
#   - `autre_profession`: every profession reached is another job (data/metiers/salaires_exceptions.csv, read by hand on 2026-12-31, one
#     reason and one source per line): no headline figure, one sentence instead;
#   - `notes`: the sentences that hold for every figure of the page (who Insee leaves out);
#   - `nom_propre`: the only profession reached carries the job's own name, so the figure needs no other label.
#   - `ouverture` (31 December 2026): on a page with several professions and ONE private figure, that figure stood alone in the first
#     sentence, and it was sometimes another job's (a « conseiller principal d'éducation » read the mean of the « Surveillants »). Both
#     sectors are sent, first the one of the profession closest to the job (data/metiers/salaires_premieres.csv, read by hand too).
#   - `lien` = "insee" (owner, 31 December 2026): for 63 jobs the official chain ends at another job, or at nothing, while Insee's own list of
#     the titles each profession contains names the job, a close title, another name Onisep gives it or the competition that leads to it. One line per job
#     in data/metiers/salaires_liens.csv: its professions, their sector, the title that proves each, the note the page prints.
# The two tables read above hold for the professions they were read with: a job that one day reaches a new one gets its figures back. They are read next to
# the package (config.REPO_DATA): with SUPTRACKER_DATA elsewhere they used to be missing without a word.
EXCEPTIONS = config.REPO_DATA / "metiers" / "salaires_exceptions.csv"
PREMIERES = config.REPO_DATA / "metiers" / "salaires_premieres.csv"
LIENS = config.REPO_DATA / "metiers" / "salaires_liens.csv"
# Owner, 31 December 2026 (« oui, affiche la phrase de l'Onisep avec l'avertissement »): Onisep's own sentence on a beginner's GROSS salary, quoted
# as printed, never converted, never mixed with Insee's NET means, in a block of its own. Read by hand, one job per line.
DEBUTANT = config.REPO_DATA / "metiers" / "salaires_debutant.csv"
# Owner, 31 December 2026 (« ok préviens-moi quand les fiches armées et droit sont en prod », on the documents he sent that day): Insee's files leave
# out the military and the own-account professions, two ministries publish their pay. Quoted, one category or one profession per line, never mixed:
#   - SOLDES: the 32 jobs Onisep gives to the military alone, each with its category (none when its sheet names no rank) and Onisep's words that
#     prove it; SOLDES_CATEGORIES: the mean, the median and the first and ninth deciles of the five categories (armed forces 2023, gendarmerie 2022);
#   - DROIT: five legal professions on their own account, the median and the quartiles of the OFFICES' result per professional, in thousands of euros.
SOLDES = config.REPO_DATA / "metiers" / "soldes_metiers.csv"
SOLDES_CATEGORIES = config.REPO_DATA / "metiers" / "soldes_categories.csv"
DROIT = config.REPO_DATA / "metiers" / "revenus_droit.csv"
# Owner, 31 December 2026 (« ok préviens-moi quand les salaires des moins de 30 ans sont prêts »): the under-30 means of the PUBLIC sector. Insee's own
# scope for DS_DERA_PUBLIC_ANNUEL: « France hors Mayotte, agents de la fonction publique, hors militaires, apprentis, contrats d'engagement du service
# public, internes et externes médicaux, assistants maternels et familiaux ; y compris contrats aidés ». Apprentices are out, but Insee's titles still
# put people in paid training in some professions. The three where they weigh on the under-30s are read by hand, one line each: that mean is never sent.
JEUNES_RETIRES = config.REPO_DATA / "metiers" / "salaires_moins_30_retires.csv"
# The jobs whose OWN profession has no under-30 mean at Insee, while other professions of the page do: no range for them either. A job is here only when
# one of Insee's titles carries its name (read by hand): a préfet or an ambassadeur, whom no title names, is not.
JEUNES_ABSENTS = config.REPO_DATA / "metiers" / "salaires_moins_30_absents.csv"

# The official label of 424A counts two groups; the Insee salary file prints only « Sportifs professionnels » (a swimming
# teacher read 3,335 € before 30). The household nomenclature's own words, and who else is in the mean.
LIBELLES = {"424A": "Moniteurs et éducateurs sportifs, sportifs professionnels"}
COMPTE_AUSSI = {"424A": "Les sportifs professionnels y sont comptés avec les éducateurs sportifs.",
                "531A": "Les policiers adjoints y sont comptés aussi."}         # Insee's titles « Adjoint de sécurité », « Agent contractuel de la police nationale »

# Owner, 31 December 2026: who the private file leaves out. Insee's own scope for DS_DERA_PRIVE_ANNUEL: « France, salariés du privé [...] hors
# salariés de l'agriculture et des particuliers employeurs »; the file agrees (no activity « Agriculture, sylviculture et pêche », and the ones it
# has add up to its total). A berger read the mean of the few « Ouvriers de l'élevage » that no farm employs. The farm, forestry and fishing
# professions of the file, by their names; the public file has its own scope and gets no such sentence.
_TERRE = "Les salariés des exploitations agricoles et forestières"
HORS_CHAMP = {**dict.fromkeys(("381B", "381C", "471A", "471B", "480A", "533B", "691A", "691B", "691C", "691D", "691E", "691F"), _TERRE),
              "692A": "Les salariés des entreprises de pêche et d'aquaculture"}


def hors_champ(pcs: list[str]) -> str | None:
    """The sentence on who is left out of the private figures of these professions, when it is the same for all of them; else None."""
    qui = {HORS_CHAMP.get(p) for p in pcs}
    if len(qui) != 1 or None in qui:
        return None
    return f"{qui.pop()} ne sont pas comptés dans {'ce chiffre' if len(pcs) == 1 else 'ces chiffres'}."


def _table(path: Path, colonne: str) -> dict:
    """{job: (the professions its line was read with, its profession in `colonne` or "")}. A missing file never stops a page: the red team fails."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return {r["met_id"]: (frozenset((r["professions_reliees"] or "").split()), r[colonne] or "") for r in csv.DictReader(f)}
    except OSError:
        return {}


@functools.lru_cache(maxsize=1)
def exceptions() -> dict:
    """The jobs without a headline, each with its own profession when Insee has one."""
    return _table(EXCEPTIONS, "profession_officielle")


@functools.lru_cache(maxsize=1)
def premieres() -> dict:
    """The jobs read by hand for `ouverture`, each with the profession it reaches that is the job's own, or the closest ("": none more than another)."""
    return _table(PREMIERES, "profession_premiere")


@functools.lru_cache(maxsize=1)
def liens() -> dict:
    """{job: its line}, the jobs linked to their professions by Insee's own titles. Without the file no job shows a salary (for_metier)."""
    try:
        with open(LIENS, encoding="utf-8", newline="") as f:
            return {r["met_id"]: r for r in csv.DictReader(f)}
    except OSError:
        return {}


@functools.lru_cache(maxsize=1)
def debutants() -> dict:
    """{job: its line}, Onisep's sentences on a beginner's salary. A missing file shows none of them."""
    try:
        with open(DEBUTANT, encoding="utf-8", newline="") as f:
            return {r["met_id"]: r for r in csv.DictReader(f)}
    except OSError:
        return {}


def _lignes(path: Path, cle: str = "met_id") -> dict:
    """{key: its line}. A missing file: no figure from it, and the job falls back on what the tables of Insee say of it."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return {r[cle]: r for r in csv.DictReader(f)}
    except OSError:
        return {}


@functools.lru_cache(maxsize=1)
def soldes() -> dict:
    """The military jobs, each with the lines of its categories (0, 1 or 2 of them). A job whose category has no line is left out."""
    cats = _lignes(SOLDES_CATEGORIES, "cle")
    return {m: {**r, "lignes": [cats[c] for c in r["categories"].split()]} for m, r in _lignes(SOLDES).items() if set(r["categories"].split()) <= set(cats)}


@functools.lru_cache(maxsize=1)
def droit() -> dict:
    return _lignes(DROIT)


@functools.lru_cache(maxsize=1)
def jeunes_retires() -> dict | None:
    """{(sector, profession): its line}, the under-30 means that are not sent. None when the file is missing: then no public one is (moins_30)."""
    lignes = _lignes(JEUNES_RETIRES, "pcs")
    return {(r["secteur"], p): r for p, r in lignes.items()} or None


@functools.lru_cache(maxsize=1)
def jeunes_absents() -> dict:
    """{job: its line}, the jobs whose own profession has no under-30 mean at Insee."""
    return _lignes(JEUNES_ABSENTS)


def moins_30(sect: str, pcs: str, valeur: float | None) -> float | None:
    """The published mean of the under-30s of ONE profession, or None when people in training weigh on it."""
    retires = jeunes_retires()
    return None if (sect == "public" and retires is None) or (sect, pcs) in (retires or {}) else valeur


def note_moins_30(p: dict) -> str | None:
    """Why ONE profession of a page has no under-30 figure, when it is our choice and not Insee's."""
    return next((r["note"] for s in SECTEURS if p.get(s) and (r := (jeunes_retires() or {}).get((s, p["pcs"])))), None)


def solde(met_id: str) -> dict | None:
    """What the ministry of the Armed Forces publishes for the category of ONE military job: its own figures, to the euro (the gendarmerie prints
    cents). Two categories stand side by side, never a range nor a mean of both; none when Onisep's sheet names no rank."""
    r = soldes().get(met_id)
    if not r:
        return None
    if not r["lignes"]:
        return {"status": "sans_grade"}
    ens, voies = r["lignes"][0]["ensemble"], [v for v in r["voies"].split(" | ") if v]
    return {"status": "solde", "ensemble": ens, "annee": int(r["lignes"][0]["annee"]), "url": SRC.adresse("armees_soldes" if ens == "armees" else "gendarmerie_soldes"),
            "origine": r["origine"] or None, "precisions": [p for p in (r["precision_1"], r["precision_2"]) if p],
            "categories": [{"nom": x["categorie"], "voie": voies[i] if voies else None, **{k: round(float(x[k])) for k in ("moyenne", "mediane", "d1", "d9")}}
                           for i, x in enumerate(r["lignes"])]}


def revenu_droit(met_id: str) -> dict | None:
    """The income of ONE legal profession on its own account, in thousands of euros per year as the report prints it. The median and the quartiles are
    the offices', the mean the professionals'; a mean the report's own quartiles contradict (administrateur judiciaire) is not sent."""
    r = droit().get(met_id)
    if not r:
        return None
    return {"status": "revenu", "professionnels": r["professionnels"], "lieu": r["lieu"], "annee": int(r["annee"]), "url": SRC.adresse("igf_igj_droit"),
            "mediane_k": int(r["mediane_k"]), "quartiles_k": [int(r["premier_quartile_k"]), int(r["troisieme_quartile_k"])],
            "moyenne_k": int(r["moyenne_k"]) if r["moyenne_affichee"] == "oui" else None, "emprunt": r["emprunt"] == "oui", "reponses": r["reponses"] or None}


def smic_brut(con) -> float | None:
    """The gross monthly Smic, as Service Public prints it on its page on the apprentice's pay (F2918, read into core.aides): « entre le Smic
    (1 897,35 €) et ». One amount only, else None."""
    page = (aides.national(con) or {}).get("apprenti") or {}
    lignes = [x for a in page.get("annees", []) for cellule in a["cellules"] for x in cellule]
    lus = {m.group(1) for x in lignes for m in [re.search(r"entre le Smic \(([\d\s]+,\d\d) €\)", x)] if m}
    return float(re.sub(r"\s", "", lus.pop()).replace(",", ".")) if len(lus) == 1 else None


def debutant(con, met_id: str, salaires: dict | None) -> dict | None:
    """Onisep's sentence for ONE job: `phrase` as printed; `sous_smic` when an amount is below today's Smic, so out of date: it is not sent, and
    the page says so only when it has no other figure (`partiel`: an amount reaches the Smic, so « il est inférieur au Smic » would be false).
    Without the Smic nothing is said."""
    ligne = debutants().get(met_id)
    smic = smic_brut(con) if ligne else None
    if not smic:
        return None
    phrases = [p for p in (ligne["phrase_1"], ligne["phrase_2"]) if p]
    montants = [int(n) for p in phrases for n in re.findall(r"\d{3,}", p)]           # every number of three digits or more is euros per month (red team SM17)
    if not montants or min(montants) < smic:
        return None if (salaires or {}).get("status") in ("ok", "solde", "revenu") else {
            "status": "sous_smic", "partiel": any(n >= smic for n in montants), "smic_url": aides.PAGES["apprenti"], "fichier": ligne["fichier"]}
    return {"status": "phrase", "phrases": phrases, "precision": ligne["precision"] or None, "fichier": ligne["fichier"]}


def _span(profs: list[dict], s: str, cle: str = "moyenne") -> list | None:
    v = [p[s][cle] for p in profs if p.get(s) and p[s].get(cle) is not None]
    return [min(v), max(v)] if v else None


def _jeunes(profs: list[dict], met_id: str = "") -> dict:
    """The under-30 means a page may give for the whole job, one sector each: none when a single one of its several professions has that figure (a
    mouleur read the under-30s of the machine moulders as his own): the page then names that profession. None either when the job's OWN profession is
    the one whose mean is not sent (`metiers` of its line): an inspecteur des douanes read the contrôleurs' under-30s; the page says why. Nor, in any
    sector, when Insee publishes none for that own profession (JEUNES_ABSENTS): a conservateur du patrimoine read the attachés'. The day Insee has one,
    the line does nothing."""
    propre = (jeunes_absents().get(met_id) or {}).get("pcs")
    if any(p["pcs"] == propre and all((p.get(s) or {}).get("moins_30") is None for s in SECTEURS) for p in profs):
        return {"fourchette_moins_30": None, "fourchette_moins_30_public": None, "moins_30_absent": propre}
    sienne = {r["secteur"]: r["pcs"] for r in (jeunes_retires() or {}).values() if met_id in r["metiers"].split() and any(p["pcs"] == r["pcs"] and p.get(r["secteur"]) for p in profs)}

    def un(s):
        tous = [p for p in profs if p.get(s)]
        return None if s in sienne or len(tous) > 1 and sum(p[s].get("moins_30") is not None for p in tous) == 1 else _span(profs, s, "moins_30")
    return {"fourchette_moins_30": un("prive"), "fourchette_moins_30_public": un("public"), **({"moins_30_retire": sienne} if sienne else {})}


def _relie(con, ligne: dict) -> dict:
    """The block of a job linked by Insee's titles: the published figures of its own professions, side by side, in the one sector of its line."""
    pcs, s = ligne["professions"].split(), ligne["secteur"]
    jeunes = ligne["moins_30"] != "non"          # the trainees of the bar are in the under-30 figure of the « Avocats »: never sent
    rows = con.execute(f"""SELECT pcs, any_value(libelle), any_value(annee), any_value(moyenne), any_value(moyenne_moins_30), any_value(eqtp)
                           FROM core.salaire_pcs WHERE secteur = ? AND moyenne IS NOT NULL AND pcs IN ({", ".join("?" * len(pcs))}) GROUP BY pcs""", [s, *pcs]).fetchall()
    base = {"familles": [], "moins_sur": False, "lien": "insee", "a_son_compte": [], "sans_chiffre": [], "notes": [], "ouverture": None, "nom_propre": False,
            "sans_moins_30": not jeunes, "qui_a_son_compte": ligne["qui_a_son_compte"] or None}
    if {r[0] for r in rows} != set(pcs):         # one of its professions has no figure any more: a figure that says half of the job is not shown
        return {**base, "status": "sans_salaire", "professions": [], "fourchette": {x: None for x in SECTEURS}, **_jeunes([]),
                "annees": {x: None for x in SECTEURS}}
    profs = [{"pcs": c, "libelle": LIBELLES.get(c, lib), "familles": [], s: {"annee": an, "moyenne": moy, "moins_30": moins_30(s, c, m30) if jeunes else None, "eqtp": n}}
             for c, lib, an, moy, m30, n in sorted(rows, key=lambda r: (-(r[5] or 0), r[0]))]
    profs = [{**p, **({"note": note} if (note := COMPTE_AUSSI.get(p["pcs"]) or note_moins_30(p)) else {})} for p in profs]
    if ligne["a_son_compte"]:
        compte = con.execute("SELECT any_value(libelle) FROM core.salaire_fap_pcs WHERE pcs = ?", [ligne["a_son_compte"]]).fetchone()
        base["a_son_compte"] = [{"pcs": ligne["a_son_compte"], "libelle": compte[0]}] if compte and compte[0] else []
    champ = hors_champ(pcs) if s == "prive" else None
    return {**base, "status": "ok", "professions": profs, "notes": [ligne["note"], *([champ] if champ else [])],
            "fourchette": {x: _span(profs, x) for x in SECTEURS}, **_jeunes(profs, ligne["met_id"]),
            "annees": {x: profs[0][x]["annee"] if x == s else None for x in SECTEURS}}


def ouverture(met_id: str, profs: list[dict]) -> list[dict] | None:
    """What the page says first when several professions share ONE private figure: [{secteur, pcs}], both sectors, `pcs` naming the profession
    whose published mean is quoted (the closest to the job), else the lowest and the highest of the sector. The sector of the closest profession
    comes first; between two sectors alike, the one with the most jobs."""
    if len(profs) < 2 or sum(1 for p in profs if p.get("prive")) != 1 or not any(p.get("public") for p in profs):
        return None
    lues, une = premieres().get(met_id, (frozenset(), ""))
    if not {p["pcs"] for p in profs} <= lues:
        une = ""                                      # a profession nobody has read: no profession is called the closest
    out = []
    for s in SECTEURS:
        tous = [p for p in profs if p.get(s)]
        sienne = [p for p in tous if p["pcs"] == une]
        dits = sorted(sienne or tous, key=lambda p, s=s: p[s]["moyenne"])
        rang = (bool(sienne), sum(p[s].get("eqtp") or 0 for p in dits))
        out.append((rang, {"secteur": s, "pcs": list(dict.fromkeys((dits[0]["pcs"], dits[-1]["pcs"])))}))
    return [x for _r, x in sorted(out, key=lambda x: x[0], reverse=True)]


def _nom(x: str | None) -> str:
    """A name without its brackets, its plurals and the word « salarié »: « Chirurgiens dentistes » is « chirurgien-dentiste »."""
    mots = re.findall(r"[a-z0-9]+", fold(re.sub(r"\(.*?\)", " ", x or "")).replace("œ", "oe"))
    return " ".join(re.sub(r"(?<=\w\w)[sx]$", "", m) for m in mots if not m.startswith("salarie"))


def for_metier(con, met_id: str, codes: list[dict], noms: tuple = ()) -> dict | None:
    """The salary block of ONE job: a military category's or a legal profession's own figure, else for_codes, minus the headline of a profession
    that is another job, plus what must be named."""
    if bloc := solde(met_id) or revenu_droit(met_id):
        return bloc
    if not _ready(con) or not liens():           # without its table, 42 jobs would read another job's salary again: no figure rather than that
        return None
    if ligne := liens().get(met_id):
        return _relie(con, ligne)
    x = for_codes(con, codes)
    if not x or x["status"] != "ok":
        return x
    profs = [{**p, "libelle": LIBELLES.get(p["pcs"], p["libelle"]), **({"note": note} if (note := COMPTE_AUSSI.get(p["pcs"]) or note_moins_30(p)) else {})}
             for p in x["professions"]]
    # who is left out: once for the page when it is true of every private figure, else beside each profession concerned
    prives = [p for p in profs if p.get("prive")]
    commun = hors_champ([p["pcs"] for p in prives])
    for p in prives if not commun else []:
        if note := hors_champ([p["pcs"]]):
            p["note"] = note
    x = {**x, "professions": profs, "notes": [commun] if commun else []}
    lues, propre = exceptions().get(met_id, (None, ""))
    if lues and {p["pcs"] for p in profs} <= lues:
        # « à son compte » stays true for a notaire (312B) or an ébéniste (214A): only the job's OWN profession, never its family's others
        return {**x, "status": "autre_profession", "fourchette": {s: None for s in SECTEURS}, **_jeunes([]),
                "a_son_compte": [p for p in x["a_son_compte"] if p["pcs"] == propre]}
    x.update(_jeunes(profs, met_id))
    x["ouverture"] = ouverture(met_id, profs)
    x["nom_propre"] = len(profs) == 1 and _nom(profs[0]["libelle"]) in {_nom(n) for n in noms if n}
    return x
