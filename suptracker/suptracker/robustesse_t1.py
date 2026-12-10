"""Robustesse 2035, backtest T1-p (pre-registration v3, section 2): the era sources, and the guard on the outcome.

T1-p replays the demand model as if it had been computed at the end of 2015, with the sources published before that date, and
compares it with the employment observed afterwards. This module is step 3a of v3 section 7 (« le dépôt des sources d'époque »):

- `metiers2022()`: « Les métiers en 2022 » (France Stratégie et Dares, avril 2015), annex Tableau B, per FAP-2009 family (87
  families, a few published merged: D0Z-D3Z, F0Z-F1Z, F2Z-F3Z): employment 2022, net creations 1992-2002 and 2002-2012, net
  creations and posts to fill 2012-2022 for the three scenarios (cible, central, crise). Read from the PDF by `parse_metiers2022`
  (fixed rules on the printed table), stored as `data/sources/epoque/metiers2022_tableau_b.csv`; the domain and national rows are
  kept for the sums.
- `frey_osborne()`: Frey and Osborne (2013), the appendix table: 702 US occupations (SOC 2010), probability of computerisation,
  rank, the 70 hand labels. Stored as `data/sources/epoque/frey_osborne_2013.csv`.
- `bascule()`: the Dares matrix FAP-2009 (225 posts) -> FAP-2021 86 posts, the probabilities as published.
- `portraits()`: the Dares employment per FAP-2021 family, retropolated 2004-2024. **Guard (v3 2):** no year after
  `ANNEE_ORIGINE` is ever read while `EMPREINTE_EDM` (the digest of the published minimum detectable effect) is None: a later
  year asked raises `PortraitsFermes`, and the rows of later years are dropped while the file is streamed, never kept.

Nothing a student reads uses this module. Red team `scripts/redteam_t1.py` (TP1-TP8).
"""
from __future__ import annotations

import csv
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

VERSION = "t1-0"
ANNEE_ORIGINE = 2015                     # v3 2 / v0 4: the origin; nothing observed after it before the MDE is published
EMPREINTE_EDM: str | None = "27a9acb6a180e5ac702af1f748a8c8da2f88011d61c6f7e986a59510f986881f"         # v3 2: SHA-256 of the published minimum detectable effect; None = the outcome stays shut
SEUIL_NON_CONCLUANT = 0.15                 # v3 / v5 6: a minimum detectable effect above this gain = « non concluant »

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "data" / "sources"
EPOQUE = SOURCES / "epoque"
M2022_CSV = EPOQUE / "metiers2022_tableau_b.csv"
M2022_TXT = EPOQUE / "metiers2022_tableau_b.txt"         # the table's pdftotext -layout text, kept so the parse is replayable
FO_CSV = EPOQUE / "frey_osborne_2013.csv"
BMO_CSV = EPOQUE / "bmo2015_metiers.csv"
M2020_PDF = EPOQUE / "2012-022-2.pdf"                    # Dares Analyses n° 022, mars 2012, « Les métiers en 2020 » (owner's deposit)
M2020_CSV = EPOQUE / "metiers2020_synthese.csv"
M2020_TXT = EPOQUE / "metiers2020_synthese.txt"          # the table's pdftotext -layout text, kept so the parse is replayable
BMO_ZIP = "bmo_donnees_consolidees_2015.zip"
PORTRAITS = "Dynamique de l'emploi - effectifs de 2004 à 2024.xlsx"
BASCULE = "Dares_Matrices_bascule_FAP2009_PCS2003_to_FAP2021.xlsx"

# Tableau B columns, in the printed order (thousands)
M2022_COLS = ("emploi_2022", "creations_1992_2002", "creations_2002_2012",
              "creations_cible", "creations_central", "creations_crise",
              "postes_cible", "postes_central", "postes_crise")
M2022_FIELDS = ("niveau", "code", "domaine", "libelle") + M2022_COLS
# dates of publication checked on the documents (v0 4: only what was published before the end of the origin year)
DATES = {
    "metiers2022": "2015-04",            # France Stratégie et Dares, rapport « Les métiers en 2022 », avril 2015
    "frey_osborne": "2013-09-17",        # Oxford Martin School working paper
    "bmo2015": "2015-04",                # Pôle emploi, enquête BMO 2015 (résultats publiés au printemps 2015)
    "metiers2020": "2012-03",            # Dares Analyses n° 022, « Les métiers en 2020 », mars 2012 (origin 2012, v8 section 4)
}
ORIGINE_2012 = 2012                      # v8 section 4: the exploratory origin; its sources must be published by then
DATES_2012 = ("metiers2020",)


class PortraitsFermes(PermissionError):
    """A year after the origin was asked before the minimum detectable effect was published (v3 2)."""


# ---------------------------------------------------------------- « Les métiers en 2022 », Tableau B

_NUM = r"(?:–|-)?\s*\d{1,3}(?: \d{3})*"
_TAIL = re.compile(rf"((?:\s+{_NUM})+)\s*$")
_ONE = re.compile(_NUM)
_FAMILY = re.compile(r"^\s*([A-Z]\d[A-Z](?:-[A-Z]\d[A-Z])?)\s+(\S.*)$")
_DOMAIN = re.compile(r"^\s*Ensemble du domaine ([A-Z])\s*:\s*(.*)$")
_START = "Tableau B – Évolution de l’emploi et des postes à pourvoir par famille"
_HEADER = ("Créations nettes", "Emploi", "Famille professionnelle (FAP)", "(milliers)", "FRANCE STRATÉGIE",
           "www.strategie.gouv.fr", "Les métiers en 2022", "Chapitre 3", "Panorama de l’emploi", "professionnelle (FAP) sur la")


def _number(tok: str) -> int:
    neg = tok.strip().startswith(("–", "-"))
    v = int(re.sub(r"\D", "", tok))
    return -v if neg else v


def _split(line: str) -> tuple[str, list[int]]:
    """(text, numbers): the trailing numbers of a printed row (« – 365 » negative, « 2 014 » a thousand)."""
    m = _TAIL.search(line)
    if not m:
        return line.strip(), []
    return line[:m.start()].strip(), [_number(t) for t in _ONE.findall(m.group(1))]


def table_slice(text: str) -> str:
    """The pdftotext -layout text of Tableau B alone: from its title to its « Source : » line included."""
    start = text.index(_START)
    end = text.index("Source : Insee, enquêtes Emploi 1991 à 2012", start)
    return text[start:text.index("\n", end) + 1]


def parse_metiers2022(text: str) -> list[dict]:
    """Every row of Tableau B (pdftotext -layout text of the report): families, domains, « Autres » and « Ensemble »."""
    start = text.index(_START)
    lines = text[start:].splitlines()[1:]
    rows: list[dict] = []
    cur: dict | None = None
    domaine = None
    for line in lines:
        if not line.strip() or any(h in line for h in _HEADER):
            continue
        if line.strip().startswith(("ONQ : ouvriers", "Source :")):
            break
        md, mf = _DOMAIN.match(line), _FAMILY.match(line)
        if md:
            domaine = md.group(1)
            txt, nums = _split(" " + md.group(2))
            cur = {"niveau": "domaine", "code": domaine, "domaine": domaine, "libelle": txt, "nums": nums}
        elif mf:
            txt, nums = _split(mf.group(2))
            cur = {"niveau": "famille", "code": mf.group(1), "domaine": domaine, "libelle": txt, "nums": nums}
        elif line.strip().startswith("Autres"):
            txt, nums = _split(line.strip()[len("Autres"):])
            cur = {"niveau": "famille", "code": "AUTRES", "domaine": None, "libelle": ("Autres " + txt).strip(), "nums": nums}
        elif line.strip().startswith("Ensemble ") and "domaine" not in line:
            _, nums = _split(line)
            cur = {"niveau": "ensemble", "code": "ENSEMBLE", "domaine": None, "libelle": "Ensemble", "nums": nums}
        elif cur is not None:
            txt, nums = _split(line)
            if nums and not cur["nums"]:
                cur["nums"] = nums
            if txt:
                cur["libelle"] = (cur["libelle"] + " " + txt).strip()
            continue
        else:
            continue
        rows.append(cur)
    out = []
    for r in rows:
        nums = r.pop("nums")
        if len(nums) != len(M2022_COLS):
            raise ValueError(f"Tableau B, {r['code']}: {len(nums)} nombres au lieu de {len(M2022_COLS)}")
        # a word cut at the end of a printed line (« adminis- tratifs ») is joined; « technico- » keeps its hyphen
        r["libelle"] = re.sub(r"(\w)- (\w)", lambda m: m.group(0).replace(" ", "") if m.string[:m.start()].endswith("technic")
                              else m.group(1) + m.group(2), re.sub(r"\s+", " ", r["libelle"]))
        out.append({**r, **dict(zip(M2022_COLS, nums))})
    return out


def metiers2022(path: Path | None = None) -> list[dict]:
    """The stored Tableau B rows (numbers as int)."""
    with open(path or M2022_CSV, encoding="utf-8", newline="") as fh:
        return [{k: (int(v) if k in M2022_COLS else (v or None)) for k, v in r.items()} for r in csv.DictReader(fh)]


# ---------------------------------------------------------------- « Les métiers en 2020 », tableau de synthèse

# Columns of the « Tableau de synthèse » (Dares Analyses n° 022, mars 2012), in the printed order: employment 2020, net creations
# 1990-2000, 2000-2010, 2010-2020 (1), end-of-career departures 2010-2020 (2), posts to fill 2010-2020 (1)+(2) in thousands and
# per year in % of employment, women's share 2008-2010 and 2020, median age 2008-2010 (not printed on domain and « Autres » rows).
M2020_COLS = ("emploi_2020", "creations_1990_2000", "creations_2000_2010", "creations_2010_2020", "departs_2010_2020",
              "postes_2010_2020", "postes_taux_annuel", "femmes_2008_2010", "femmes_2020", "age_median")
M2020_FIELDS = ("niveau", "code", "domaine", "libelle", "qualification") + M2020_COLS
_M20_START = "Tableau de synthèse •"
_M20_END = "ONQ : ouvriers"
_M20_NUM = re.compile(r"[+\-]?\d{1,3}(?: \d{3})*(?:,\d+)?")
_M20_QUAL = ("Indép.", "ONQ", "OQ", "AM", "ENQ", "EQ", "PI", "Cadre")
_M20_HEAD = re.compile(r"^([A-X]\d[A-Z](?:-[A-X]\d[A-Z])?)\s+(.*)$|^(Ensemble du domaine [A-Z])\b(.*)$|^(Ensemble|Autres)\b(.*)$")


def table_slice_m2020(text: str) -> str:
    """The table alone: from its first title line to the line before its « ONQ : ouvriers » note, the right margin's
    « Source : Insee » column cut off (it is printed beside the rows)."""
    lines = text.split("\n")
    i0 = next(i for i, l in enumerate(lines) if _M20_START in l)
    i1 = next(i for i in range(i0, len(lines)) if lines[i].startswith(_M20_END))
    body = lines[i0:i1]
    cut = min(l.index("Source : Insee") for l in body if "Source : Insee" in l)
    return "\n".join(l[:cut].rstrip() for l in body) + "\n"


def parse_metiers2020(text: str) -> list[dict]:
    """Every row of the table (families, the 20 domain rows, « Autres », « Ensemble »): a row starts at its code and ends
    at the first line carrying at least nine numbers; a label printed on two lines is joined."""
    out, pend = [], None
    for line in text.split("\n"):
        m = _M20_HEAD.match(line)
        if m:
            head = m.group(1) or m.group(3) or m.group(5)
            pend = [head, (m.group(2) if m.group(1) else m.group(4) if m.group(3) else m.group(6)) or ""]
        elif pend is not None and line.strip():
            pend[1] += "   " + line.strip()
        else:
            continue
        toks = [t for t in re.split(r"\s{2,}", pend[1].strip()) if t]
        nums = [t for t in toks if _M20_NUM.fullmatch(t)]
        if len(nums) < 9:
            continue
        head = pend[0]
        label = re.sub(r"\s*\.{2,}\s*", " ", " ".join(t for t in toks if not _M20_NUM.fullmatch(t) and t not in _M20_QUAL))
        vals = [float(t.replace(" ", "").replace(",", ".")) for t in nums]
        if head.startswith("Ensemble du domaine"):
            niveau, code, dom = "domaine", head[-1], head[-1]
            label = label.strip(" :")
        elif head == "Ensemble":
            niveau, code, dom = "ensemble", "ENSEMBLE", None
            label = "Ensemble"
        elif head == "Autres":
            niveau, code, dom = "famille", "AUTRES", None
            label = ("Autres " + label).strip()
        else:
            niveau, code, dom = "famille", head, head[0]
        out.append({"niveau": niveau, "code": code, "domaine": dom, "libelle": label.strip(" :"),
                    "qualification": next((t for t in toks if t in _M20_QUAL), "") or None,
                    **dict(zip(M2020_COLS, vals)), **({} if len(vals) == len(M2020_COLS) else {"age_median": None})})
        pend = None
    return out


def metiers2020(path: Path | None = None) -> list[dict]:
    """The stored rows (numbers as float, a median age not printed = None)."""
    with open(path or M2020_CSV, encoding="utf-8", newline="") as fh:
        return [{k: (float(v) if k in M2020_COLS and v != "" else None if k in M2020_COLS else (v or None)) for k, v in r.items()}
                for r in csv.DictReader(fh)]


# ---------------------------------------------------------------- Frey and Osborne (2013), appendix

_FO = re.compile(r"^\s*(\d{1,3})\.\s+([01](?:\.\d+)?)\s+(?:([01])\s+)?(\d{2}-\d{4})\s+(\S.*?)\s*$")
FO_FIELDS = ("rang", "probabilite", "etiquette", "soc", "profession")


def parse_frey_osborne(text: str) -> list[dict]:
    """The appendix table: rank, probability, hand label (0 / 1 / none), SOC 2010 code, occupation (first printed line)."""
    out = []
    for line in text.splitlines():
        m = _FO.match(line)
        if m:
            out.append({"rang": int(m.group(1)), "probabilite": float(m.group(2)),
                        "etiquette": int(m.group(3)) if m.group(3) else None, "soc": m.group(4), "profession": m.group(5)})
    return out


def frey_osborne(path: Path | None = None) -> list[dict]:
    with open(path or FO_CSV, encoding="utf-8", newline="") as fh:
        return [{"rang": int(r["rang"]), "probabilite": float(r["probabilite"]),
                 "etiquette": int(r["etiquette"]) if r["etiquette"] != "" else None, "soc": r["soc"],
                 "profession": r["profession"]} for r in csv.DictReader(fh)]


# ---------------------------------------------------------------- BMO 2015 (Pôle emploi), national per métier

BMO_FIELDS = ("metier", "libelle", "projets", "difficiles", "saisonniers", "bassins")
_BMO_COLS = ("Métier", "Libellé du métier", "Projets de recrutement totaux", "Projets de recrutement difficiles",
             "Projets de recrutement saisonniers", "Code bassin 2015")


def parse_bmo2015(path: Path | None = None) -> list[dict]:
    """The 2015 survey summed over every employment basin (France entière, overseas included), per BMO métier (a FAP-2009
    225-post code). The published values are reweighted, not rounded: kept to 0.1 hiring plan."""
    import xlrd  # requirements-pipeline only
    with zipfile.ZipFile(path or SOURCES / BMO_ZIP) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".xls"))
        wb = xlrd.open_workbook(file_contents=z.read(name))
    sh = wb.sheet_by_name(next(n for n in wb.sheet_names() if n.lower().startswith("resmet")))
    head = sh.row_values(0)
    im, il, it, idf, isa, ib = (head.index(k) for k in _BMO_COLS)
    acc: dict[str, dict] = {}
    for i in range(1, sh.nrows):
        r = sh.row_values(i)
        if not r[im]:
            continue
        a = acc.setdefault(r[im], {"metier": r[im], "libelle": r[il], "projets": 0.0, "difficiles": 0.0, "saisonniers": 0.0,
                                   "bassins": set()})
        a["projets"] += float(r[it] or 0)
        a["difficiles"] += float(r[idf] or 0)
        a["saisonniers"] += float(r[isa] or 0)
        a["bassins"].add(r[ib])
    return [{**a, **{k: round(a[k], 1) for k in ("projets", "difficiles", "saisonniers")}, "bassins": len(a["bassins"])}
            for _, a in sorted(acc.items())]


def bmo2015(path: Path | None = None) -> list[dict]:
    with open(path or BMO_CSV, encoding="utf-8", newline="") as fh:
        return [{**r, **{k: float(r[k]) for k in ("projets", "difficiles", "saisonniers")}, "bassins": int(r["bassins"])}
                for r in csv.DictReader(fh)]


def write_csv(rows: list[dict], fields: tuple, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r[k]) for k in fields})


# ---------------------------------------------------------------- xlsx streaming (no openpyxl: the portraits file has a broken drawing part)

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _shared(z: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    out = []
    for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(f"{_NS}si"):
        out.append("".join(t.text or "" for t in si.iter(f"{_NS}t")))
    return out


def _col(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _rows(z: zipfile.ZipFile, sheet: str, strings: list[str]):
    with z.open(sheet) as fh:
        for _, el in ET.iterparse(fh):
            if el.tag != f"{_NS}row":
                continue
            vals: dict[int, object] = {}
            for c in el.iter(f"{_NS}c"):
                if c.get("t") == "inlineStr":
                    vals[_col(c.get("r"))] = "".join(t.text or "" for t in c.iter(f"{_NS}t"))
                    continue
                v = c.find(f"{_NS}v")
                if v is None or v.text is None:
                    continue
                vals[_col(c.get("r"))] = strings[int(v.text)] if c.get("t") == "s" else float(v.text)
            el.clear()
            yield [vals.get(i) for i in range(max(vals) + 1)] if vals else []


def _sheet_path(z: zipfile.ZipFile, name: str | None) -> str:
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rid = {r.get("Id"): r.get("Target") for r in rels}
    for s in wb.iter(f"{_NS}sheet"):
        if name is None or s.get("name") == name:
            t = rid[s.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")]
            return t.lstrip("/") if t.startswith("/") else "xl/" + t
    raise KeyError(name)


def bascule(path: Path | None = None, sheet: str = "FAP2009_FAP86") -> list[tuple[str, str, float]]:
    """(FAP-2009 225-post code, FAP-2021 code, probability) as published by the Dares."""
    with zipfile.ZipFile(path or SOURCES / BASCULE) as z:
        it = _rows(z, _sheet_path(z, sheet), _shared(z))
        head = next(it)
        i, j, p = head.index("FAP2009"), head.index(sheet.split("_")[1]), head.index("proba")
        return [(r[i], r[j], float(r[p])) for r in it if r and r[i]]


# ---------------------------------------------------------------- the outcome, behind the guard

def portraits_path(d: Path | None = None) -> Path:
    """The employment series' file in `d` (default data/sources): robustesse.py's arbitration reads it through portraits()."""
    return (d or SOURCES) / PORTRAITS


def portraits(annee_max: int = ANNEE_ORIGINE, path: Path | None = None) -> list[tuple[int, str, str, float]]:
    """(year, FAP-2021 code, label, employment) for the years <= `annee_max`. While the minimum detectable effect is not
    published (`EMPREINTE_EDM` is None), a year after the origin is refused (v3 2) and later rows are never kept."""
    if annee_max > ANNEE_ORIGINE and EMPREINTE_EDM is None:
        raise PortraitsFermes(f"T1-p : l'emploi après {ANNEE_ORIGINE} reste fermé tant que l'effet minimal détectable "
                              "n'est pas publié avec son empreinte (pré-enregistrement v3, section 2)")
    out = []
    with zipfile.ZipFile(path or SOURCES / PORTRAITS) as z:
        it = _rows(z, _sheet_path(z, None), _shared(z))
        head = next(it)
        ia, ic, il, ie = (head.index(k) for k in ("Année", "Code FAP", "Libellé", "Effectif"))
        for r in it:
            if not r or r[ia] is None:
                continue
            year = int(r[ia])
            if year > annee_max:
                continue
            out.append((year, str(r[ic]), str(r[il]), float(r[ie])))
    return out
