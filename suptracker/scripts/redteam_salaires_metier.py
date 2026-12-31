"""Red team of PR S2 (owner, 2026-12-01): « Combien on gagne » on a job page (Insee mean salaries per profession).

    python scripts/redteam_salaires_metier.py [--db data/suptracker.duckdb] [--real] [--documents FOLDER]

Always on CRAFTED files (a masked cell, an older and a newer year, a sector total, a split 2017 code, a hostile label); with
--real, also on the committed files and warehouse.

  SM1 reading: this red team's own parse of the Insee files: every core.salaire_pcs value is the file's TOTAL row (every other
      dimension at its total) of the NEWEST file, the under-30 value its Y_LT30 row; masked or empty cells are no figure
  SM2 link: its own parse of the Dares xls (FAP-2009 -> PCS 2003, family filled down) and its own join from a job's FAP-2009
      codes: the professions, their figures, the range (min-max, never an average), the order (headcount, never salary)
  SM3 page (Node): hostile labels escaped, « en moyenne » and « pas de médiane », the under-30 caveat, no promise, a public
      column only when a profession has one, the « moins sûr » sentence for name-linked codes, every cell labelled
  SM4 wiring: metiers.detail serves `salaires`, the job page has the « Combien on gagne » tab, both Insee sources registered,
      the data workflow's fingerprint and its workflow_run list name data/salaires, data/salaires is out of the Vercel bundle
  SM5 mutation test
  SM6 robustness: a build with no salary file (or an empty one) leaves the tables empty and the page silent, never stops the
      warehouse build (Codex, PR #148)
  SM8 no figure (PR S3): the salaried professions of the families with no Insee row are named (never another profession's
      figure), on the page too; a job with none says « ne publie pas de salaire » and lists them
  SM9 splits (PR S4): the owner's PCS 2003 -> PCS-ESE splits read against Insee's OWN lists (each split code absent from the
      PCS-ESE 2017 list and present in the PCS 2003 list, each target in the PCS-ESE 2017 list with the same first 3 digits), the
      warehouse table equal to them, every profession reached that way names its 2003 profession, no other code ever does
  SM7 own account (PR S3): the professions listed « à son compte » are exactly the family's PCS 2003 codes of the non-salaried
      groups, read from INSEE's own PCS 2003 files (level 4 -> 2 -> 1: groups 1 and 2 and the « Professions libérales »
      category), with the Dares label; a job whose professions are all of these groups and have no figure says so
  SM10 whose salary (sprint 12): the table of exceptions read by this red team's own parse (job and name of the catalogue, the
      professions re-derived from the xls, an official code Insee lists and the job does not reach, a reason, a source, a date);
      withheld = every profession reached is one of the line's, so a new profession gives the figures back; every other job keeps
      for_codes' figures; and no NEW job whose own word names a profession it does not reach goes by unread. The table itself is held: its
      jobs are the ones written here (a line taken out or added fails), no line on a profession that carries the job's own word, and every
      job Onisep gives to civil servants alone, whose professions have no public figure, is withheld (own reading of Onisep's file). Each job's
      own profession is written here as well, and a job entered below bac + 3 that keeps managers' salaries alone was read by hand
  SM11 whose salary, on the page and in the tile (Node): one sentence and no figure outside the folded list for another job, the
      profession named beside the figure, the job's own name alone unnamed, lowest and highest named, the professional players said,
      « à son compte » kept for the job's own profession only, « lien moins sûr » and « (Insee) » kept in the tile, the folds closed, both
      sectors in the first sentences of a page with one private figure, « selon la profession » only over several figures
  SM12 both sectors first: the jobs whose several professions share ONE private figure, found here from the tables, are exactly those of
      data/metiers/salaires_premieres.csv and those written here, each with the profession read as the closest; that profession's sector comes
      first with its own published mean, any other sector gives its lowest and its highest; a profession nobody has read is never called the closest.
      A published profession that the job does not reach and that carries its name, or one of Onisep's other names for it, is given by its code in
      the line's reason; no opening sentence is over 30 words, the official names counted in full
  SM14 who the private file leaves out (owner, 31 December 2026): read here from the file itself (no activity « Agriculture, sylviculture et
      pêche », and its activities add up to its total); the farm, forestry and fishing professions found by their names; the sentence once beside
      figures it is all true of, else in the row of each profession concerned; nowhere else; on the page and in the fold (Node)
  SM15 the 63 jobs linked by Insee's own titles (owner, 31 December 2026): the table line by line against this red team's own list, each title against the
      job's name or Onisep's sheet, who else is counted, the lowest and the highest named rightly; figures read again in Insee's files, never averaged, the
      lawyers' under-30 figure nowhere; no line kept half; without the table no salary at all; a single reader of these figures on the site (Node)
  SM16 the words of that table (Insee's title, the note, who works on their own account and in which profession, the source, the date) are the ones read
      against Insee's lists, line by line
  SM17 Onisep's sentence on a beginner's gross salary (owner, 31 December 2026): the jobs written here too, each sentence against Onisep's own file, each
      amount a gross amount per month; the Smic read again on Service Public's page; one amount under it and the sentence is not sent; every job
      without a figure whose sheet gives a monthly amount is in the table or left out here with a reason; the exact words of the block, its source, never a
      figure on the tile, « pas de salaire moyen » above it (Node)
  SM18 the military (owner, 31 December 2026): the jobs Onisep gives to the military alone are exactly those of the table, each with the category written
      here and Onisep's own words that prove it; the figures of the five categories written here too; one category, its own four figures and who is
      counted; two categories, two lines, never a range nor a mean; no rank named, no figure; the exact words, the tile, all escaped (Node)
  SM19 five legal professions on their own account (same day): the figures of the report written here too, in thousands of euros a year; the median and the
      quartiles said of the offices, never a salary, never divided by twelve; no mean for the administrateur judiciaire; the fragile ones said so (Node).
      With --documents FOLDER, SM18 and SM19 read every figure again in the ministries' two workbooks and in the report (never committed)
  SM20 the under-30s of the civil service (same day): Insee's own means, read again in its file, sector and year beside each, in the tab, the table and the
      tile; none for the three professions where people in training weigh on it (written here too, with Insee's title and the words printed), none at
      all without that table; on a page with several professions the under-30 mean of a single one is never the job's: the page names that profession;
      no range either for the nine jobs whose own profession has none at Insee (written here too, with Insee's title), in either sector, and the page says why; how many
      professions of its sector a range covers, in the tab and on the tile; the exact words, not a first salary, civil servants and contract staff counted, apprentices not (Node); with --real, every page of the
      catalogue; with --documents, Insee's titles read again (pcsese2017.json, its public list)
  SM13 the tables read when a page is served stand next to the package: found with SUPTRACKER_DATA elsewhere, none missing or empty, all in
      the Docker image
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import functools
import gzip
import hashlib
import html
import inspect
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from suptracker import aides as AIDES  # noqa: E402
from suptracker import salaires_metier as SM  # noqa: E402
from suptracker import sources as SRC  # noqa: E402
import nodefile  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
HOSTILE = "<img src=x onerror=alert(1)>"
CHECKS = []
ONGLET = '["salaires", "Combien on gagne", metierSalairesCard(d.salaires, d.salaire_debutant) + metierDebutantCard(d)]'
HEAD = ["ACTIVITY", "AGE", "DERA_MEASURE", "FREQ", "GEO", "GEO_OBJECT", "NUMBER_EMPL", "PCS_ESE", "QUANTILE", "SEX", "UNIT_MEASURE",
        "WKTIME", "TIME_PERIOD", "OBS_VALUE"]


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def _gz(path: Path, rows: list[list]) -> None:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL)
    w.writerows(rows)
    path.write_bytes(gzip.compress(buf.getvalue().encode("utf-8"), mtime=0))


def crafted_files(d: Path) -> None:
    """Private files of 2024 (older, must be ignored) and 2025; one public file. Profession 311C has a sector row (ignored), a
    masked under-30 cell; 541B is a 2017 split code; 999Z is not a PCS code."""
    def row(pcs, measure, value, year, age="_T", act="_T", sex="_T"):
        return [act, age, measure, "A", "F", "FRANCE", "_T", pcs, "_T", sex, "XDC", "_T", str(year), value]
    m, h = SM.MEASURE, SM.HEADCOUNT
    old = [HEAD, row("311C", m, "9999", 2024), row("311C", h, "10", 2024)]
    new = [HEAD, row("311C", m, "3500.5", 2025), row("311C", h, "1200", 2025), row("311C", m, "", 2025, age="Y_LT30"),
           row("311C", m, "4100", 2025, act="K"), row("311C", m, "3300", 2025, sex="F"),
           row("431A", m, "2800", 2025), row("431A", h, "50000", 2025), row("431A", m, "2500", 2025, age="Y_LT30"),
           row("541B", m, "2100", 2025), row("999Z", m, "1", 2025), row("3", m, "4000", 2025),
           row("342F", m, "3900", 2025), row("342F", h, "300", 2025)]
    _gz(d / "prive_DS_DERA_PRIVE_ANNUEL_2024_CSV_FR__DS_DERA_PRIVE_ANNUEL_2024_data.csv.gz", old)
    _gz(d / "prive_DS_DERA_PRIVE_ANNUEL_2025_CSV_FR__DS_DERA_PRIVE_ANNUEL_2025_data.csv.gz", new)
    _gz(d / "prive_DS_DERA_PRIVE_ANNUEL_2025_CSV_FR__DS_DERA_PRIVE_ANNUEL_2025_metadata.csv.gz",
        [["COD_VAR", "LIB_VAR", "COD_MOD", "LIB_MOD", "GEO_OBJECT"], ["PCS_ESE", "x", "311C", f"Dentistes {HOSTILE}", ""],
         ["PCS_ESE", "x", "431A", "Infirmiers", ""]])
    pub_head = ["AGE", "CIVILSERVANT_STATUS", "DERA_MEASURE", "FREQ", "GEO", "GEO_OBJECT", "PCS_ESE", "PUBLIC_LEGAL_FORM", "QUANTILE",
                "SEX", "UNIT_MEASURE", "WKTIME", "TIME_PERIOD", "OBS_VALUE"]
    _gz(d / "fonction_publique_DS_DERA_PUBLIC_ANNUEL_2024_CSV_FR__DS_DERA_PUBLIC_ANNUEL_2024_data.csv.gz",
        [pub_head, ["_T", "_T", m, "A", "F", "FRANCE", "431A", "_T", "_T", "_T", "XDC", "_T", "2024", "3100"],
         ["_T", "F_A", m, "A", "F", "FRANCE", "431A", "_T", "_T", "_T", "XDC", "_T", "2024", "3600"]])


# (FAP-2009, PCS 2003, label): 215A / 311A are non-salaried professions (one with a hostile label), S0Z20 has nothing else
CRAFTED_PAIRS = [("V0Z60", "431A", "Infirmiers"), ("V0Z60", "311C", "Dentistes"), ("T1Z60", "541B", "x"), ("T1Z60", "541A", "x"),
                 ("V0Z60", "215A", f"Artisans boulangers {HOSTILE}"), ("V0Z60", "311A", "Médecins libéraux spécialistes"),
                 ("S0Z20", "215A", f"Artisans boulangers {HOSTILE}"), ("V0Z60", "342E", f"Chercheurs {HOSTILE}"),
                 ("N0Z91", "342E", f"Chercheurs {HOSTILE}"), ("V0Z60", "352B", f"Auteurs {HOSTILE}")]


class Ctx:
    def __init__(self, db: Path | None, real: bool, js: str | None = None, documents: Path | None = None):
        self.real, self.documents = real, documents
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.tmp = Path(tempfile.mkdtemp(prefix="rt_salm_"))
        if real:
            self.dir = ROOT / "data" / "salaires"
            self.con = duckdb.connect(str(db), read_only=True)
        else:
            self.dir = self.tmp
            crafted_files(self.dir)
            self.con = duckdb.connect()
            self.con.execute("CREATE SCHEMA core")
            SM.build(self.con, d=self.dir)
            self.con.execute("DELETE FROM core.salaire_fap_pcs")
            self.con.executemany("INSERT INTO core.salaire_fap_pcs VALUES (?, ?, ?)", CRAFTED_PAIRS)


# ------------------------------------------------------------------------------------------- the red team's own readings
def own_sector(d: Path, prefix: str) -> dict:
    files = sorted(d.glob(f"*{prefix}_*_data.csv.gz"), key=lambda p: int(re.search(rf"{prefix}_(\d{{4}})_data", p.name).group(1)))
    if not files:
        return {}
    text = gzip.decompress(files[-1].read_bytes()).decode("utf-8-sig")
    out: dict = {}
    for r in csv.DictReader(io.StringIO(text), delimiter=";"):
        others = [k for k in r if k not in ("AGE", "DERA_MEASURE", "FREQ", "GEO", "GEO_OBJECT", "PCS_ESE", "UNIT_MEASURE", "TIME_PERIOD", "OBS_VALUE")]
        if any(r[k] != "_T" for k in others) or not re.fullmatch(r"\d{3}[A-Z]", r["PCS_ESE"]) or not r["OBS_VALUE"]:
            continue
        key = {("_T", SM.MEASURE): "tous", ("Y_LT30", SM.MEASURE): "moins_30", ("_T", SM.HEADCOUNT): "eqtp"}.get((r["AGE"], r["DERA_MEASURE"]))
        if key:
            out.setdefault(r["PCS_ESE"], {"annee": int(r["TIME_PERIOD"])})[key] = float(r["OBS_VALUE"])
    return {k: v for k, v in out.items() if "tous" in v}


def own_libelles(d: Path, prefix: str) -> dict:
    """{profession: its official name}, from the metadata of the same newest file."""
    f = max(d.glob(f"*{prefix}_*_metadata.csv.gz"), key=lambda p: int(re.search(rf"{prefix}_(\d{{4}})_metadata", p.name).group(1)))
    return {r["COD_MOD"]: r["LIB_MOD"] for r in csv.DictReader(io.StringIO(gzip.decompress(f.read_bytes()).decode("utf-8-sig")), delimiter=";") if r["COD_VAR"] == "PCS_ESE"}


def own_non_salaried() -> set:
    """PCS 2003 codes of the non-salaried groups, from Insee's files (never the module's digit rule): every level-4 code whose
    level-1 group is 1 or 2, or whose level-2 category is named « Professions libérales »."""
    import xlrd
    d = ROOT / "data" / "salaires"
    def sheet(name):
        return xlrd.open_workbook(file_contents=gzip.decompress((d / name).read_bytes())).sheet_by_index(0)
    n2 = sheet("insee_pcs_pcs2003_liste_n2.xls.gz")
    liberal = {int(float(n2.cell_value(i, 0))) for i in range(n2.nrows)
               if str(n2.cell_value(i, 1)).startswith("Professions libérales") and str(n2.cell_value(i, 0)).replace(".0", "").isdigit()}
    sh, out = sheet("insee_pcs_pcs2003_c_n4_n1.xls.gz"), set()
    for i in range(sh.nrows):
        r = sh.row_values(i)
        if re.fullmatch(r"\d{3}[a-z]", str(r[0])) and (int(r[3]) in (1, 2) or int(r[2]) in liberal):
            out.add(str(r[0]).upper())
    return out


def own_fap_pcs_labels() -> set:
    import xlrd
    sh = xlrd.open_workbook(str(ROOT / "data" / "sources" / SM.FAP2009_XLS)).sheet_by_name("Table")
    out, fap = set(), None
    for i in range(sh.nrows):
        cells = [str(x).strip() for x in sh.row_values(i)]
        if len(cells[0]) == 5 and cells[0][0].isalpha() and cells[0][1].isdigit():
            fap = cells[0]
        elif cells[0]:
            fap = None if len(cells[0]) in (1, 3) else fap
        if fap and len(cells[2]) == 4 and cells[2][:3].isdigit() and cells[2][3].islower():
            out.add((fap, cells[2].upper(), " ".join(cells[3].split())))
    return out


def own_fap_pcs() -> set:
    import xlrd
    sh = xlrd.open_workbook(str(ROOT / "data" / "sources" / SM.FAP2009_XLS)).sheet_by_name("Table")
    out, fap = set(), None
    for i in range(sh.nrows):
        cells = [str(x).strip() for x in sh.row_values(i)]
        if len(cells[0]) == 5 and cells[0][0].isalpha() and cells[0][1].isdigit():
            fap = cells[0]
        elif cells[0]:
            fap = None if len(cells[0]) in (1, 3) else fap
        if fap and len(cells[2]) == 4 and cells[2][:3].isdigit() and cells[2][3].islower():
            out.add((fap, cells[2].upper()))
    return out


@check("SM1 reading: core.salaire_pcs = the newest file's total rows (own parse), under-30 = Y_LT30, masked = no figure")
def sm1(c: Ctx):
    bad, n = [], 0
    for sect, prefix in SM.SECTEURS.items():
        want = own_sector(c.dir, prefix)
        got = {p: (a, m, m30, e) for p, a, m, m30, e in c.con.execute(
            "SELECT pcs, annee, moyenne, moyenne_moins_30, eqtp FROM core.salaire_pcs WHERE secteur = ?", [sect]).fetchall()}
        n += len(got)
        if set(got) != set(want):
            bad.append(f"{sect}: {sorted(set(got) ^ set(want))[:5]}")
        # the reader itself on the same files (the warehouse may predate a change to it)
        read = {k: (v["annee"], v["tous"], v.get("moins_30"), v.get("eqtp")) for k, v in SM.read_sector(c.dir, prefix)[0].items()}
        if read != {k: (w["annee"], w["tous"], w.get("moins_30"), w.get("eqtp")) for k, w in want.items()}:
            bad.append(f"{sect}: read_sector differs from this red team's parse")
        for p, w in want.items():
            g = got.get(p)
            if g and (g[0] != w["annee"] or g[1] != w["tous"] or g[2] != w.get("moins_30") or g[3] != w.get("eqtp")):
                bad.append(f"{sect} {p}: {g} vs {w}")
    if c.real:                  # the committed files hold one year: the reader also meets the crafted older/newer pair
        crafted_files(c.tmp)
        read = {k: (v["annee"], v["tous"]) for k, v in SM.read_sector(c.tmp, SM.SECTEURS["prive"])[0].items()}
        if read != {k: (w["annee"], w["tous"]) for k, w in own_sector(c.tmp, SM.SECTEURS["prive"]).items()}:
            bad.append("crafted files: read_sector differs from this red team's parse")
    if not c.real:
        r = c.con.execute("SELECT moyenne, moyenne_moins_30, annee, libelle FROM core.salaire_pcs WHERE pcs = '311C'").fetchone()
        if r != (3500.5, None, 2025, f"Dentistes {HOSTILE}"):
            bad.append(f"crafted 311C: {r}")
    return not bad and n > 0, f"{n} professions; {bad[:3]}"


@check("SM2 link: own xls parse and own join; professions, figures, range = min-max, order by headcount")
def sm2(c: Ctx):
    bad, jobs = [], 0
    pairs = own_fap_pcs() if c.real else {(f, p) for f, p, _l in CRAFTED_PAIRS}
    if c.real:
        stored = set(c.con.execute("SELECT fap2009, pcs FROM core.salaire_fap_pcs").fetchall())
        if stored != pairs:
            bad.append(f"FAP -> PCS table differs from the xls: {len(stored ^ pairs)} pairs")
    sal = {(s, p): (a, m, m30, e) for s, p, a, m, m30, e in c.con.execute(
        "SELECT secteur, pcs, annee, moyenne, moyenne_moins_30, eqtp FROM core.salaire_pcs").fetchall()}
    sal.update({k: (*sal[k][:2], None, sal[k][3]) for k in sal if k[0] == "public" and k[1] in JEUNES_RETIRES_LUS})          # SM20 holds these
    if c.real:
        from suptracker import metiers as MT
        ids = [m for (m,) in c.con.execute("SELECT met_id FROM core.onisep_metier ORDER BY met_id").fetchall()][::25]
        cases = [(mid, d["codes"]) for mid in ids if (d := MT.detail(c.con, mid))]
    else:
        cases = [("A", [{"rome": "J1506", "origine": "onisep", "fap2009": [{"code": "V0Z60"}]}]),
                 ("B", [{"rome": "X", "origine": "intitule_dares", "fap2009": [{"code": "T1Z60"}]}]),
                 ("C", [{"rome": "Y", "fap2009": []}])]
    for mid, codes in cases:
        jobs += 1
        b = SM.for_codes(c.con, codes) or {"status": "sans_famille", "professions": []}
        faps = {f["code"] for x in codes for f in (x.get("fap2009") or [])}
        # PR S4: a 2003 code the owner confirmed as split reaches its PCS-ESE codes only (never itself)
        pcs = {t for f, p in pairs if f in faps for t in (SM.PCS_ESE_SPLITS.get(p) or (p,))}
        want = {p for p in pcs if ("prive", p) in sal or ("public", p) in sal}
        got = {p["pcs"] for p in (b or {}).get("professions", [])}
        if got != want:
            bad.append(f"{mid}: {sorted(got)} vs {sorted(want)}")
            continue
        if not faps and b["status"] != "sans_famille":
            bad.append(f"{mid}: no family yet {b['status']}")
        for p in b.get("professions", []):
            for s in ("prive", "public"):
                w = sal.get((s, p["pcs"]))
                g = p.get(s)
                if (w is None) != (g is None) or (w and (g["moyenne"], g["moins_30"], g["eqtp"], g["annee"]) != (w[1], w[2], w[3], w[0])):
                    bad.append(f"{mid} {p['pcs']} {s}: {g} vs {w}")
        v = [sal[("prive", p)][1] for p in want if ("prive", p) in sal]
        if (b.get("fourchette") or {}).get("prive") != ([min(v), max(v)] if v else None):
            bad.append(f"{mid}: range {b['fourchette']} vs {v}")
        order = [-((p.get("prive") or {}).get("eqtp") or 0) for p in b.get("professions", [])]
        if order != sorted(order):
            bad.append(f"{mid}: not by headcount")
        if b.get("moins_sur") != any(x.get("origine") not in (None, "onisep") for x in codes) and faps:
            bad.append(f"{mid}: moins_sur {b.get('moins_sur')}")
    return not bad and jobs > 0, f"{jobs} jobs; {bad[:3]}"


NAMES = ("esc", "fmt", "salEur", "salCompteNote", "salSansChiffre", "salNom", "salNotes", "salDeQui", "salJeuneSeul", "salCouvre", "salDeux", "salCouvreDit", "salOuvert", "salOuverture", "salLien", "salSoldeCard", "salMille", "salDroitCard", "metierSalairesCard", "salTableau", "metierSalaireTile")


def defs(js: str, names) -> str:
    out = []
    for n in names:
        m = re.search(rf"^(?:async )?function {re.escape(n)}\(|^(?:const|let) {re.escape(n)}\b", js, re.M)
        if not m:
            raise RuntimeError(f"{n} not found in app.js")
        if js[m.start():].startswith(("const", "let")):
            end = m.start()
            while True:
                end = js.index("\n", end) + 1
                part = js[m.start():end]
                if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.rstrip().endswith(";"):
                    break
            out.append(part)
        else:
            out.append(js[m.start(): js.find("\n}", m.start()) + 2])
    return "\n".join(out)


def node(prog: str, data):
    n = shutil.which("node")
    if not n:
        return None
    r = nodefile.run([n, "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


def _block(public: bool, moins_sur: bool):
    p1 = {"pcs": "431A", "libelle": f"Infirmiers {HOSTILE}", "prive": {"annee": 2025, "moyenne": 2800, "moins_30": 2500, "eqtp": 50000}}
    if public:
        p1["public"] = {"annee": 2024, "moyenne": 3100, "moins_30": None, "eqtp": 9}
    p2 = {"pcs": "311C", "libelle": "Dentistes", "prive": {"annee": 2025, "moyenne": 3500, "moins_30": None, "eqtp": 1200},
          "via": [{"pcs": "342E", "libelle": f"Chercheurs {HOSTILE}"}] if public else []}
    compte = [{"pcs": "215A", "libelle": f"Artisans boulangers {HOSTILE}"}] if public else []
    return {"status": "ok", "moins_sur": moins_sur, "professions": [p1, p2], "a_son_compte": compte,
            "annees": {"prive": 2025, "public": 2024 if public else None},
            "fourchette": {"prive": [2800, 3500], "public": [3100, 3100] if public else None}, "fourchette_moins_30": [2500, 2500]}


@check("SM3 page (Node): escaped, « en moyenne » + no median, under-30 caveat, no promise, public column only when present, labels")
def sm3(c: Ctx):
    prog = defs(c.js, NAMES) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      const out = {};
      for (const k of Object.keys(D)) out[k] = metierSalairesCard(D[k]);
      process.stdout.write(JSON.stringify(out));"""
    pubonly = {"status": "ok", "moins_sur": False, "a_son_compte": [], "annees": {"prive": None, "public": 2024},
               "fourchette": {"prive": None, "public": [1847, 4317]}, "fourchette_moins_30": None,
               "professions": [{"pcs": "342G", "libelle": "Ingénieurs d'étude", "public": {"annee": 2024, "moyenne": 3262, "moins_30": None, "eqtp": 9}}]}
    out = node(prog, {"pub": _block(True, False), "nopub": _block(False, True), "none": {"status": "sans_famille", "professions": []},
                      "pubonly": pubonly,
                      "nosal": {"status": "sans_salaire", "professions": []},
                      "compte": {"status": "a_son_compte", "professions": [], "a_son_compte": [{"pcs": "311A", "libelle": f"Médecins {HOSTILE}"}]}})
    if out is None:
        return True, "node absent: not run"
    out = {k: v.replace(" ", " ") for k, v in out.items()}
    bad = []
    if "<img" in "".join(out.values()):
        bad.append("a hostile label printed raw")
    for v in ("2 800 €", "3 500 €", "2 500 €", "3 100 €"):
        if v not in out["pub"]:
            bad.append(f"{v!r} missing")
    if "Fonction publique" not in out["pub"] or "Fonction publique" in out["nopub"]:
        bad.append("public column shown wrongly")
    for k in ("pub", "nopub"):
        h = out[k]
        if "en moyenne" not in h or "pas de médiane" not in h or "pas un salaire de premier emploi" not in h or "pas ce que vous gagnerez" not in h:
            bad.append(f"{k}: a caveat missing")
        if re.search(r"vous gagnerez", h.replace("pas ce que vous gagnerez", "")):
            bad.append(f"{k}: a promise")
        if any("data-label" not in td for td in re.findall(r"<td[^>]*>", h)):
            bad.append(f"{k}: a cell without data-label")
    if "moins sûr" not in out["nopub"] or "moins sûr" in out["pub"]:
        bad.append("the « moins sûr » sentence")
    if "aucune famille" not in out["none"] or "ne publie pas de salaire" not in out["nosal"]:
        bad.append("an empty block not said")
    # PR S3: the professions exercised on one's own account are named (escaped), and said not to be salaries
    if "Artisans boulangers" not in out["pub"] or "leur compte" not in out["pub"] or "ne comptent que les salariés" not in out["pub"]:
        bad.append("the own-account note missing beside the figures")
    if "Privé" in out["pubonly"] or not re.search(r"3\D262\D€", out["pubonly"]) or "Privé, moins de 30 ans" not in out["pub"]:
        bad.append("private columns shown with no private figure (PR S4), or hidden with one")
    if "Ancienne profession : « Chercheurs" not in out["pub"] or "Ancienne profession" in out["nopub"]:
        bad.append("the split 2003 profession not named (PR S4), or named without one")
    if "leur compte" in out["nopub"] or "Professions exercées à son compte" in out["nopub"]:
        bad.append("an own-account note with no such profession")
    if "Médecins" not in out["compte"] or "s'exerce à son compte" not in out["compte"] or "€" in out["compte"] \
            or "ne publie pas de salaire pour les professions" in out["compte"]:
        bad.append("an own-account job not said, or a figure printed")
    return not bad, f"{bad[:4]}"


@check("SM4 wiring: detail key, tab, sources, data workflow fingerprint and trigger, Vercel bundle")
def sm4(c: Ctx):
    bad = []
    # sprint 12: the page serves for_metier (for_codes + whose salary it is), with the job's own names for `nom_propre`
    if '"salaires": (paie := SM.for_metier(con, mid, codes, (nom, *_genres(con, mid)' not in (ROOT / "suptracker" / "metiers.py").read_text():
        bad.append("metiers.detail does not serve salaires")
    if '"salaire_debutant": SM.debutant(con, mid, paie),' not in (ROOT / "suptracker" / "metiers.py").read_text():
        bad.append("metiers.detail does not serve Onisep's sentence")
    if ONGLET not in c.js:
        bad.append("no « Combien on gagne » tab")
    keys = {s["key"] for s in SRC.SOURCES}
    if not {"insee_salaires_prive_pcs", "insee_salaires_public_pcs"} <= keys:
        bad.append("Insee sources not registered")
    wf = (REPO / ".github" / "workflows" / "suptracker-data.yml").read_text()
    if "data/salaires/*.csv.gz" not in wf or "suptracker-salaires]" not in wf:
        bad.append("data workflow ignores data/salaires")
    if "**/data/salaires/" not in (ROOT / ".vercelignore").read_text():
        bad.append("data/salaires in the Vercel bundle")
    # sprint 12: the table of exceptions is read when the page is served, so it must be in the bundle, outside every ignored folder
    ign = [x.strip().removeprefix("**/").removeprefix("suptracker/").rstrip("/") for x in
           [*(ROOT / ".vercelignore").read_text().splitlines(), *((REPO / ".vercelignore").read_text().splitlines() if (REPO / ".vercelignore").exists() else [])]
           if x.strip() and not x.startswith("#")]
    for table in (SM.EXCEPTIONS, SM.PREMIERES, SM.LIENS, SM.DEBUTANT, SM.SOLDES, SM.SOLDES_CATEGORIES, SM.DROIT, SM.JEUNES_RETIRES):
        rel = table.relative_to(ROOT).as_posix()
        if any(fnmatch.fnmatch(rel, i) or rel.startswith(i + "/") for i in ign) or not table.exists():
            bad.append(f"{table.name} is not in the Vercel bundle")
    if "salaires_metier.build(con)" not in (ROOT / "suptracker" / "build.py").read_text():
        bad.append("not built")
    return not bad, f"{bad}"


@check("SM5 mutation test: each seeded bug is caught")
def sm5(c: Ctx):
    missed = []
    crafted = Ctx(None, False, c.js) if c.real else c
    FABRIQUES = (sm10, sm12, sm14, sm15, sm17, sm18, sm19, sm20)                               # the checks whose crafted cases are the ones written for the mutants
    for chk in (sm10, sm12, sm13, sm14, sm15, sm16, sm17, sm18, sm19, sm20):                   # a check that already fails would « catch » every mutant
        if not chk(crafted)[0]:
            missed.append(f"{chk.__name__} fails before any mutant")
    if not hausse_du_smic(crafted):
        missed.append("SM17 fails on a day the Smic rises")
    py = [
        ("older file read", "latest", "if m and (best is None or int(m.group(1)) > best[0]):", "if m and (best is None or int(m.group(1)) < best[0]):", sm1),
        ("a sector row taken", "read_sector", "if any(r.get(k, v) != v for k, v in TOTALS.items())", "if False", sm1),
        ("an average over professions", "for_codes", 'return [min(v), max(v)] if v else None', 'return [sum(v) / len(v), max(v)] if v else None', sm2),
        ("sorted by salary", "for_codes", 'out = sorted(prof.values(), key=lambda p: (-((p.get("prive") or {}).get("eqtp") or 0),',
         'out = sorted(prof.values(), key=lambda p: (-((p.get("prive") or {}).get("moyenne") or 0),', sm2),
        ("empty sector inserted", "build", "        if rows:          # Codex", "        if True:          # Codex", sm6),
        ("the owner's splits ignored", "for_codes", 'eff, via = "coalesce(x.pcs, l.pcs)", "CASE WHEN x.pcs IS NULL THEN NULL ELSE l.pcs END"',
         'eff, via = "l.pcs", "NULL"', sm9),
        ("the split's 2003 profession not named", "for_codes", '            p["via"] = [{"pcs": v[0], "libelle": v[1]} for v in vias]', '            pass', sm9),
        ("the label column assumed", "for_codes", 'lab = "l.libelle" if "libelle" in cols else "NULL"', 'lab = "l.libelle"', sm6),
        ("a split code still said to lack a figure", "for_codes", 'and c not in prof and c not in reached)', 'and c not in prof)', sm8),
        ("a non-salaried profession said to lack a figure", "for_codes", 'if not non_salarie(c) and c not in prof and c not in reached)', 'if c not in prof and c not in reached)', sm8),
        ("the professions without a figure dropped", "for_codes", '"sans_chiffre": sans_chiffre,', '"sans_chiffre": [],', sm8),
        ("liberal professions counted as salaried", "non_salarie", 'return pcs[:1] in ("1", "2") or pcs[:2] == "31"', 'return pcs[:1] in ("1", "2")', sm7),
        ("an own-account job said to have no data", "for_codes", 'status = "ok" if out else "a_son_compte" if', 'status = "ok" if out else "sans_salaire" if', sm7),
        ("the exceptions ignored", "for_metier", "if lues and {p", "if False and {p", sm10),
        ("one common profession is enough to withhold", "for_metier", '{p["pcs"] for p in profs} <= lues', '{p["pcs"] for p in profs} & lues', sm10),
        ("the headline still sent", "for_metier", '"fourchette": {s: None for s in SECTEURS}', '"fourchette": x["fourchette"]', sm10),
        ("the under-30 headline still sent", "for_metier", '**_jeunes([]),', "", sm20),
        ("the professions of a withheld job dropped", "for_metier", '**x, "status": "autre_profession"', '**x, "professions": [], "status": "autre_profession"', sm10),
        ("every own-account profession of the family kept", "for_metier", 'if p["pcs"] == propre]', "]", sm10),
        ("the own-account sentence of a withheld job dropped", "for_metier", '[p for p in x["a_son_compte"] if p["pcs"] == propre]', "[]", sm10),
        ("424A keeps the file's short label", "for_metier", 'LIBELLES.get(p["pcs"], p["libelle"])', 'p["libelle"]', sm10),
        ("the players' note dropped", "for_metier", 'COMPTE_AUSSI.get(p["pcs"]) or note_moins_30(p)', 'note_moins_30(p)', sm10),
        ("why a mean is not shown lost on the official chain", "for_metier", 'COMPTE_AUSSI.get(p["pcs"]) or note_moins_30(p)', 'COMPTE_AUSSI.get(p["pcs"])', sm20),
        ("every single profession read as the job's own name", "for_metier", 'and _nom(profs[0]["libelle"]) in', 'or _nom(profs[0]["libelle"]) in', sm10),
        ("the words « salariés » and the plural not set aside", "_nom", '(?<=\\w\\w)[sx]$', '(?<=\\w\\w)[z]$', sm10),
        ("both sectors not sent", "for_metier", 'x["ouverture"] = ouverture(met_id, profs)', 'x["ouverture"] = None', sm12),
        ("another job's profession first", "ouverture", "rang = (bool(sienne),", "rang = (not sienne,", sm12),
        ("the closest profession ignored", "ouverture", 'if p["pcs"] == une]', "if False]", sm12),
        ("the lowest alone", "ouverture", 'dits[-1]["pcs"]', 'dits[0]["pcs"]', sm12),
        ("the sector with the fewest jobs first", "ouverture", 'sum(p[s].get("eqtp") or 0 for p in dits)', '-sum(p[s].get("eqtp") or 0 for p in dits)', sm12),
        ("the closest profession kept beside one nobody has read", "ouverture", 'if not {p["pcs"] for p in profs} <= lues:', "if False:", sm12),
        ("a page with several private figures opened the same way", "ouverture", 'if p.get("prive")) != 1', 'if p.get("prive")) < 1', sm12),
        ("a page without a public figure opened the same way", "ouverture", 'or not any(p.get("public") for p in profs)', "", sm12),
        ("who is left out never said", "for_metier", '"notes": [commun] if commun else []', '"notes": []', sm14),
        ("who is left out said of every profession", "hors_champ", "if len(qui) != 1 or None in qui:", "if not qui - {None}:", sm14),
        ("the row of a farm profession without its sentence", "for_metier", 'p["note"] = note', "pass", sm14),
        ("the sentence twice", "for_metier", "for p in prives if not commun else []:", "for p in prives:", sm14),
        ("« ces chiffres » over one figure", "hors_champ", "if len(pcs) == 1 else", "if len(pcs) == 0 else", sm14),
        ("said of a public figure", "for_metier", 'prives = [p for p in profs if p.get("prive")]', "prives = profs", sm14),
        ("the links ignored", "for_metier", "if ligne := liens().get(met_id):", "if ligne := None:", sm15),
        ("another job's salary back when the table is missing", "for_metier", "or not liens():", "or False:", sm15),
        ("the under-30 figure of the lawyers sent", "_relie", '"moins_30": moins_30(s, c, m30) if jeunes else None', '"moins_30": m30', sm15),
        ("the under-30 column kept over nothing", "_relie", '"sans_moins_30": not jeunes', '"sans_moins_30": False', sm15),
        ("the other sector read", "_relie", "WHERE secteur = ? AND", "WHERE secteur <> ? AND", sm15),
        ("a job shown on half of its professions", "_relie", "if {r[0] for r in rows} != set(pcs):", "if not rows:", sm15),
        ("linked professions sorted by salary", "_relie", "-(r[5] or 0)", "-(r[3] or 0)", sm15),
        ("the note of the line dropped", "_relie", '[ligne["note"], *', "[*", sm15),
        ("the link's origin not said", "_relie", '"lien": "insee"', '"lien": None', sm15),
        ("the own-account profession of a linked job dropped", "_relie", 'if compte and compte[0] else []', "if False else []", sm15),
        ("a linked profession named by its code", "_relie", '"libelle": LIBELLES.get(c, lib)', '"libelle": c', sm15),
        ("the farms not said of a linked job", "_relie", "*([champ] if champ else [])", "", sm15),
        ("an average over a linked job's professions", "_span", "[min(v), max(v)]", "[sum(v) / len(v)] * 2", sm15),
        ("who works on their own account not sent", "_relie", 'ligne["qui_a_son_compte"] or None', "None", sm15),
        ("the sentence under the Smic still sent", "debutant", "min(montants) < smic", "min(montants) < 0", sm17),
        ("the highest amount compared with the Smic", "debutant", "min(montants)", "max(montants)", sm17),
        ("the Smic of the day ignored", "debutant", "smic_brut(con) if ligne else None", "1897.35", sm17),
        ("a hidden sentence announced beside an Insee figure", "debutant", 'if (salaires or {}).get("status") in ("ok", "solde", "revenu") else', "if False else", sm17),
        ("a hidden sentence never announced", "debutant", 'return None if (salaires or {}).get("status")', 'return None if True or (salaires or {}).get("status")', sm17),
        ("a hidden sentence never announced on an own-account job", "debutant", 'in ("ok", "solde", "revenu") else {', 'in ("ok", "solde", "revenu", "a_son_compte") else {', sm17),
        ("one amount under the Smic said of both", "debutant", "any(n >= smic for n in montants)", "False", sm17),
        ("both amounts under the Smic said of one", "debutant", "any(n >= smic for n in montants)", "True", sm17),
        ("the file of a hidden sentence not sent", "debutant", '"smic_url": aides.PAGES["apprenti"], "fichier": ligne["fichier"]}', '"smic_url": aides.PAGES["apprenti"], "fichier": None}', sm17),
        ("the second line of a sentence dropped", "debutant", '(ligne["phrase_1"], ligne["phrase_2"])', '(ligne["phrase_1"],)', sm17),
        ("the precision on the bonuses dropped", "debutant", 'ligne["precision"] or None', "None", sm17),
        ("one of two Smic amounts taken", "smic_brut", "if len(lus) == 1 else None", "if lus else None", sm17),
        ("half of the Smic taken", "smic_brut", 'r"entre le Smic \\(([\\d\\s]+,\\d\\d) €\\)"', 'r"soit ([\\d\\s]+,\\d\\d) €$"', sm17),
        ("the military tables ignored", "for_metier", "if bloc := solde(met_id) or revenu_droit(met_id):", "if bloc := revenu_droit(met_id):", sm18),
        ("the legal table ignored", "for_metier", "if bloc := solde(met_id) or revenu_droit(met_id):", "if bloc := solde(met_id):", sm19),
        ("a mean of two categories", "solde", 'round(float(x[k]))', 'round(sum(float(y[k]) for y in r["lignes"]) / len(r["lignes"]))', sm18),
        ("the median sent as the mean", "solde", '("moyenne", "mediane", "d1", "d9")', '("moyenne", "mediane", "d1", "d9")} | {"moyenne": round(float(x["mediane"]))', sm18),
        ("the gendarmerie's cents cut, not rounded", "solde", "round(float(x[k]))", "int(float(x[k]))", sm18),
        ("the first category alone", "solde", 'enumerate(r["lignes"])', 'enumerate(r["lignes"][:1])', sm18),
        ("the gendarmes under the link of the armed forces", "solde", '"armees_soldes" if ens == "armees" else "gendarmerie_soldes"', '"armees_soldes"', sm18),
        ("a job without a rank given a silent page", "solde", 'return {"status": "sans_grade"}', "return None", sm18),
        ("where the category comes from not sent", "solde", 'r["origine"] or None', "None", sm18),
        ("the second precision dropped", "solde", '(r["precision_1"], r["precision_2"])', '(r["precision_1"],)', sm18),
        ("the two ways in not named", "solde", "voies[i] if voies else None", "None", sm18),
        ("a mean the quartiles contradict sent", "revenu_droit", 'if r["moyenne_affichee"] == "oui" else None', "", sm19),
        ("the income divided by twelve", "revenu_droit", 'int(r["mediane_k"])', 'round(int(r["mediane_k"]) / 12)', sm19),
        ("the mean sent as the median", "revenu_droit", '"mediane_k": int(r["mediane_k"])', '"mediane_k": int(r["moyenne_k"])', sm19),
        ("the loan said of every profession", "revenu_droit", 'r["emprunt"] == "oui"', "True", sm19),
        ("the offices that answered not sent", "revenu_droit", 'r["reponses"] or None', "None", sm19),
        ("a hidden sentence announced under a military pay", "debutant", '("ok", "solde", "revenu")', '("ok", "revenu")', sm17),
        ("a hidden sentence announced under a legal income", "debutant", '("ok", "solde", "revenu")', '("ok", "solde")', sm17),
        ("the under-30 mean of people in training sent", "moins_30", "return None if", "return valeur if", sm20),
        ("without its table, every public under-30 mean sent", "moins_30", '(sect == "public" and retires is None) or ', "", sm20),
        ("the private under-30 means lost with the table", "moins_30", '(sect == "public" and retires is None)', "retires is None", sm20),
        ("the three professions withheld in the private file too", "moins_30", "(sect, pcs) in (retires or {})", "pcs in {p for _s, p in (retires or {})}", sm20),
        ("the official chain sends it unread", "for_codes", '"moins_30": moins_30(sect, pcs, m30)', '"moins_30": m30', sm20),
        ("a linked job sends it unread", "_relie", "moins_30(s, c, m30) if jeunes", "m30 if jeunes", sm20),
        ("one profession's under-30 mean as the job's", "_jeunes", "len(tous) > 1 and", "False and", sm20),
        ("the under-30 mean of a single profession lost", "_jeunes", "len(tous) > 1 and", "", sm20),
        ("the under-30s of others given to an inspector", "_jeunes", "return None if s in sienne or", "return None if", sm20),
        ("why an inspector has none not sent", "_jeunes", '**({"moins_30_retire": sienne} if sienne else {})', "", sm20),
        ("the inspectors of a page without their profession", "_jeunes", 'any(p["pcs"] == r["pcs"] and p.get(r["secteur"]) for p in profs)', "True", sm20),
        ("the job not named to the under-30s", "for_metier", "x.update(_jeunes(profs, met_id))", "", sm20),
        ("the under-30s of others given to a conservateur", "_jeunes", 'p["pcs"] == propre and', 'False and', sm20),
        ("his private range kept", "_jeunes", '{"fourchette_moins_30": None, "fourchette_moins_30_public": None, "moins_30_absent"', '{"fourchette_moins_30": _span(profs, "prive", "moins_30"), "fourchette_moins_30_public": None, "moins_30_absent"', sm20),
        ("why a conservateur has none not sent", "_jeunes", ', "moins_30_absent": propre', "", sm20),
        ("the line still read the day Insee has a figure", "_jeunes", 'all((p.get(s) or {}).get("moins_30") is None for s in SECTEURS)', "True", sm20),
        ("two under-30 means out of three thrown away", "_jeunes", "for p in tous) == 1", "for p in tous) < len(tous)", sm20),
        ("the private under-30s under the civil service", "_jeunes", '"fourchette_moins_30_public": un("public")', '"fourchette_moins_30_public": un("prive")', sm20),
        ("the public under-30s not sent", "_jeunes", '"fourchette_moins_30_public": un("public")', '"fourchette_moins_30_public": None', sm20),
        ("why a mean is not shown never said", "note_moins_30", 'return next((r["note"]', 'return next((None', sm20),
        ("nor on a linked job", "_relie", 'COMPTE_AUSSI.get(p["pcs"]) or note_moins_30(p)', 'COMPTE_AUSSI.get(p["pcs"])', sm20),
        ("the police officers' note lost on a linked job", "_relie", 'COMPTE_AUSSI.get(p["pcs"]) or note_moins_30(p)', 'note_moins_30(p)', sm20),
        ("name links not flagged", "for_codes", 'moins_sur = any(c.get("origine") not in (None, "onisep") for c in codes)', "moins_sur = False", sm2),
    ]
    # a function put back unchanged must pass its checks: else the harness, not the mutant, is what a check catches (31 December 2026: it was the case of several)
    for fn, chk in sorted({(x[1], x[4]) for x in py}, key=lambda x: (x[0], x[1].__name__)):
        saved = getattr(SM, fn)
        try:
            exec(inspect.getsource(saved), vars(SM))  # noqa: S102 - the module's own source, unchanged
            if not chk(crafted if chk in FABRIQUES else c)[0]:
                missed.append(f"{fn} unchanged fails {chk.__name__}")
        except Exception as e:  # noqa: BLE001
            missed.append(f"{fn} unchanged crashes {chk.__name__}: {type(e).__name__}")
        finally:
            setattr(SM, fn, saved)
    for name, fn, old, new, chk in py:
        src = inspect.getsource(getattr(SM, fn))
        if old not in src:
            missed.append(name + " (mutant not applied)")
            continue
        saved = getattr(SM, fn)
        try:
            exec(src.replace(old, new, 1), vars(SM))  # noqa: S102 - the module's own source, one line changed, among the module's own names: it sees what a check puts there
            if chk is sm1 and not c.real:            # the reading mutants act at build: rebuild the crafted tables
                c.con.execute("DELETE FROM core.salaire_pcs")
                rows, labels = SM.read_sector(c.dir, SM.SECTEURS["prive"])
                c.con.executemany("INSERT INTO core.salaire_pcs VALUES ('prive', ?, ?, ?, ?, ?, ?, ?)",
                                  [(k, labels.get(k), v["annee"], v["tous"], v.get("moins_30"), v.get("eqtp"), v.get("eqtp_moins_30")) for k, v in rows.items()])
                rows, labels = SM.read_sector(c.dir, SM.SECTEURS["public"])
                c.con.executemany("INSERT INTO core.salaire_pcs VALUES ('public', ?, ?, ?, ?, ?, ?, ?)",
                                  [(k, labels.get(k), v["annee"], v["tous"], v.get("moins_30"), v.get("eqtp"), v.get("eqtp_moins_30")) for k, v in rows.items()])
            # SM10's crafted cases are the ones written for these mutants; the whole catalogue is read once, in SM10 itself
            caught = not chk(crafted if chk in FABRIQUES else c)[0]
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            setattr(SM, fn, saved)
            if chk is sm1 and not c.real:
                c.con.execute("DELETE FROM core.salaire_pcs")
                for sect, prefix in SM.SECTEURS.items():
                    rows, labels = SM.read_sector(c.dir, prefix)
                    c.con.executemany("INSERT INTO core.salaire_pcs VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                      [(sect, k, labels.get(k), v["annee"], v["tous"], v.get("moins_30"), v.get("eqtp"), v.get("eqtp_moins_30"))
                                       for k, v in rows.items()])
        if not caught:
            missed.append(name)
    js = [
        ("the link of Insee's titles said to be the official tables'", lambda s: s.replace('x.lien === "insee"', "false", 1)),
        ("Insee's titles said of every job", lambda s: s.replace('x.lien === "insee"', "true", 1)),
        ("the under-30 caveat over no column", lambda s: s.replace('${m30 || m30p ? " « Moins de 30 ans »', '${true ? " « Moins de 30 ans »', 1)),
        ("« une partie » said of the lawyers", lambda s: s.replace("x.qui_a_son_compte ? esc(x.qui_a_son_compte)", "false ? esc(x.qui_a_son_compte)", 1)),
        ("the own-account words unescaped", lambda s: s.replace("? esc(x.qui_a_son_compte)", "? x.qui_a_son_compte", 1)),
        ("a column of dashes for the under-30s withheld", lambda s: s.replace("m30 = priv && !x.sans_moins_30;", "m30 = priv;", 1)),
        ("the under-30s explained over public figures alone", lambda s: s.replace("m30 = priv && !x.sans_moins_30;", "m30 = !x.sans_moins_30;", 1)),
        ("who is left out not said beside the figure", lambda s: s.replace("${lead}${salNotes(x)}", "${lead}", 1)),
        ("who is left out not said in the fold", lambda s: s.replace("${salNotes(x)}${salTableau(x)}</details>", "${salTableau(x)}</details>", 1)),
        ("who is left out unescaped", lambda s: s.replace('x.notes.map(esc).join(" ")', 'x.notes.join(" ")', 1)),
        ("the beginner's sentence dropped from the page", lambda s: s.replace(" + metierDebutantCard(d)]", "]", 1)),
        ("the beginner's sentence before Insee's figures", lambda s: s.replace("metierSalairesCard(d.salaires, d.salaire_debutant) + metierDebutantCard(d)", "metierDebutantCard(d) + metierSalairesCard(d.salaires, d.salaire_debutant)", 1)),
        ("gross said to be net", lambda s: s.replace('"C\'est un salaire brut"', '"C\'est un salaire net"')),
        ("several gross amounts said to be net", lambda s: s.replace('"Ce sont des salaires bruts"', '"Ce sont des salaires nets"')),
        ("two amounts called one", lambda s: s.replace(".length > 1, primes =", ".length > 9, primes =", 1)),
        ("« sans les primes » not said beside Insee's figure", lambda s: s.replace('primes = s.status === "ok" && ', "primes = false && ", 1)),
        ("« il est inférieur au Smic » over an amount above it", lambda s: s.replace('x.partiel ? "au moins un des montants" : "il"', '"il"', 1)),
        ("a net salary worked out under the sentence", lambda s: s.replace("selon l'Onisep</h2>${corps}", "selon l'Onisep</h2>${corps}<div>Soit environ 1 790 € net par mois.</div>", 1)),
        ("a warning hidden", lambda s: s.replace('<p class="small">L\'Onisep ne dit pas de quelle année', '<p hidden class="small">L\'Onisep ne dit pas de quelle année', 1)),
        ("the warnings folded", lambda s: s.replace('<p class="small">${s.status === "solde" ? `', '<details><summary>Voir</summary></details><p class="small">${s.status === "solde" ? `', 1)),
        ("the file's month unescaped", lambda s: s.replace("fichier de ${esc(x.fichier)}", "fichier de ${x.fichier}", 1)),
        ("the beginner's links without noopener", lambda s: s.replace('const lien = (url, texte) => `<a href="${esc(url)}" target="_blank" rel="noopener">', 'const lien = (url, texte) => `<a href="${esc(url)}" target="_blank">', 1)),
        ("« ne le comparez pas » dropped", lambda s: s.replace('. Ne ${des ? "les" : "le"} comparez pas ${', ". Comparez avec ${", 1)),
        ("« ci-dessus » over no Insee figure", lambda s: s.replace('s.status !== "ok" ? "aux salaires nets de ce site"', 'false ? "aux salaires nets de ce site"', 1)),
        ("« au salaire net » over two of them", lambda s: s.replace('s.professions.length > 1 ? "aux salaires nets de l\'Insee', 's.professions.length > 9 ? "aux salaires nets de l\'Insee', 1)),
        ("no year not said", lambda s: re.sub(r'<p class="small">L.Onisep ne dit pas de quelle année .*?</p>', "", s, count=1)),
        ("the beginner's licence dropped", lambda s: s.replace("fichier de ${esc(x.fichier)} (licence ODbL)", "fichier de ${esc(x.fichier)}", 1)),
        ("the beginner's source without its link", lambda s: s.replace('${lien(d.url, "Onisep, Idéo-Fiches métiers")}', "Onisep, Idéo-Fiches métiers\u00a0↗", 1)),
        ("Onisep's words unescaped", lambda s: s.replace("«\\u00a0${esc(p)}\\u00a0»</p>", "«\\u00a0${p}\\u00a0»</p>", 1)),
        ("the precision unescaped", lambda s: s.replace("${esc(x.precision)}", "${x.precision}", 1)),
        ("the first line of two alone", lambda s: s.replace("${x.phrases.map((p) =>", "${x.phrases.slice(0, 1).map((p) =>", 1)),
        ("« pas de salaire affiché » over a sentence", lambda s: s.replace('debutant && debutant.status === "phrase" ? " moyen" : ""', "", 1).replace("Pas de salaire${} affiché", "Pas de salaire affiché", 1)),
        ("« moyen » over a hidden sentence", lambda s: s.replace('debutant && debutant.status === "phrase" ? " moyen"', 'debutant ? " moyen"', 1)),
        ("the sentence on the tile", lambda s: s.replace('if (x.status !== "ok") return tile("salaires", "Salaire", "—",', 'if (x.status !== "ok") return tile("salaires", "Salaire", d.salaire_debutant ? (d.salaire_debutant.phrases || [""])[0] : "—",', 1)),
        ("the first of two notes alone", lambda s: s.replace('x.notes.map(esc).join(" ")', "esc(x.notes[0])", 1)),
        ("« lue à la main » dropped from the source", lambda s: s.replace(", lue à la main par SupCompass pour ce métier", "", 1)),
        ("the own-account list hidden", lambda s: s.replace('<details class="small sal-compte-liste">', '<details hidden class="small sal-compte-liste">', 1)),
        ("the own-account list dropped", lambda s: s.replace('<p class="small sal-compte">${intro}</p><details', '<p class="small sal-compte">${intro}</p>`; return `<details', 1)),
        ("a named profession unescaped", lambda s: s.replace("`«\\u00a0${esc(p.libelle || p.pcs)}\\u00a0»`", "`«\\u00a0${p.libelle || p.pcs}\\u00a0»`", 1)),
        ("another job's figure as an ordinary block", lambda s: s.replace('if (x.status === "autre_profession") {', "if (false) {", 1)),
        ("another job's figures unfolded", lambda s: s.replace('<details class="small sal-autre-liste"><summary>', '<div class="small sal-autre-liste"><summary>', 1)),
        ("the tile says « pas de salaire publié » for another job's figure", lambda s: s.replace('x.status === "autre_profession" ? (', 'x.status === "jamais" ? (', 1)),
        ("lowest and highest swapped", lambda s: s.replace("Le chiffre le plus bas : ${salNom(bas)}. Le plus haut : ${salNom(haut)}.", "Le chiffre le plus bas : ${salNom(haut)}. Le plus haut : ${salNom(bas)}.", 1)),
        ("the profession not named in the tab", lambda s: s.replace('</p>` : "") + salDeQui(x) + (seul', '</p>` : "") + (seul', 1)),
        ("the profession not named in the tile", lambda s: s.replace("`moyenne de la profession ${salNom(l[0])}`", '"moyennes par profession"', 1)),
        ("« lien moins sûr » dropped from the tile", lambda s: s.replace('(Insee)${x.moins_sur ? ", lien moins sûr" : ""}', "(Insee)", 1)),
        ("the professions without a figure dropped from a withheld page", lambda s: s.replace("${salCompteNote(x)}${salSansChiffre(x)}\n    <details", "${salCompteNote(x)}\n    <details", 1)),
        ("the own-account sentence dropped from a withheld page", lambda s: s.replace("${salCompteNote(x)}${salSansChiffre(x)}\n    <details", "${salSansChiffre(x)}\n    <details", 1)),
        ("one or several swapped in the folded list's title", lambda s: s.replace('un ? "Voir le salaire de cette autre profession"', '!un ? "Voir le salaire de cette autre profession"', 1)),
        ("the job's own name named again", lambda s: s.replace('return x.nom_propre ? "" : ', "return ", 1)),
        ("the players' note unescaped", lambda s: s.replace("${ps[0].note ? ` ${esc(ps[0].note)}` : \"\"}", "${ps[0].note ? ` ${ps[0].note}` : \"\"}", 1)),
        ("the players' note dropped from the row", lambda s: s.replace("${p.note && x.professions.length > 1 ?", "${false ?", 1)),
        ("an own-account label unescaped", lambda s: s.replace("<li>${esc(p.libelle || p.pcs)}</li>", "<li>${p.libelle || p.pcs}</li>", 1)),
        ("a profession label unescaped", lambda s: s.replace('<td data-label="Profession">${esc(p.libelle || p.pcs)}', '<td data-label="Profession">${p.libelle || p.pcs}', 1)),
        ("« qui est un autre métier » dropped", lambda s: s.replace("${salNom(l[0])}, qui est un autre métier`", "${salNom(l[0])}`", 1)),
        ("the public figure under the private year", lambda s: s.replace("fonction publique en ${esc(an.public)}", "fonction publique en ${esc(an.prive)}", 1)),
        ("lowest and highest of two equal figures", lambda s: s.replace("l.length > 1 && v(bas) !== v(haut) ?", "l.length > 1 ?", 1)),
        ("the under-30 line dropped from the tile", lambda s: s.replace("+ jeunes(o.s, o.j)).join", ").join", 1)),
        ("the public line dropped from the tile", lambda s: s.replace(', { s: "public", j: x.fourchette_moins_30_public }]', "]", 1)),
        ("the private under-30s alone in the tile", lambda s: s.replace('{ s: "public", j: x.fourchette_moins_30_public }]', '{ s: "public" }]', 1)),
        ("the private under-30s under the civil service's name in the tile", lambda s: s.replace('{ s: "public", j: x.fourchette_moins_30_public }]', '{ s: "public", j: x.fourchette_moins_30 }]', 1)),
        ("the tile's under-30s without their sector", lambda s: s.replace("${nom(k)}, moins de 30 ans${an[k]", "Moins de 30 ans${an[k]", 1)),
        ("the tile's public under-30s under the private year", lambda s: s.replace("moins de 30 ans${an[k] ? ` ${esc(an[k])}`", "moins de 30 ans${an.prive ? ` ${esc(an.prive)}`", 1)),
        ("the public under-30s not said first", lambda s: s.replace("${moins(x.fourchette_moins_30_public)}", "", 1)),
        ("the private under-30s not said first", lambda s: s.replace("${moins(x.fourchette_moins_30)}", "", 1)),
        ("the only profession with an under-30 mean not named", lambda s: s.replace('const seul', 'const seul', 1).replace("+ (seul && `<p class=\"small sal-jeunes\">${seul}</p>`)", "", 1)),
        ("its name unescaped", lambda s: s.replace("moins de 30 ans de la profession ${salNom(y[0])}.", "moins de 30 ans de la profession « ${y[0].libelle} ».", 1)),
        ("its name dropped, the mean read as the job's", lambda s: s.replace("moins de 30 ans de la profession ${salNom(y[0])}. Ce chiffre", "moins de 30 ans. Ce chiffre", 1)),
        ("its year taken from the other sector", lambda s: s.replace("en ${esc((x.annees || {})[s])} ; il n'est", "en ${esc((x.annees || {})[s === \"prive\" ? \"public\" : \"prive\"])} ; il n'est", 1)),
        ("its sector's name exchanged", lambda s: s.replace('${s === "prive" ? "les salariés du privé" : "la fonction publique"} en', '${s !== "prive" ? "les salariés du privé" : "la fonction publique"} en', 1)),
        ("the other professions' silence not said", lambda s: s.replace(" ; il n'est pas donné pour les autres professions.", ".", 1)),
        ("the single mean dropped after a public range", lambda s: s.replace("seul = o.l.length > 1 ? salJeuneSeul(x, o.s) || ", 'seul = o.l.length > 1 ? ', 1)),
        ("every profession's under-30s given for the one quoted", lambda s: s.replace("j = l.length === 1 ? (m != null ? [m, m] : null) : s", "j = s", 1)),
        ("the under-30 column of the civil service dropped", lambda s: s.replace("const m30p = x.professions.some((p) => p.public && p.public.moins_30 != null)", "const m30p = false", 1)),
        ("a column of dashes for the public under-30s", lambda s: s.replace("const m30p = x.professions.some((p) => p.public && p.public.moins_30 != null)", "const m30p = pub", 1)),
        ("the public under-30 column without its year", lambda s: s.replace("moins de 30 ans (${esc(an.public)})</th>", "moins de 30 ans</th>", 1)),
        ("the public under-30 cell without its year on a phone", lambda s: s.replace("moins de 30 ans (${esc(an.public)})`)", "moins de 30 ans`)", 1)),
        ("the mean of all ages in the under-30 column", lambda s: s.replace("cell(p.public && p.public.moins_30,", "cell(p.public && p.public.moyenne,", 1)),
        ("« tous âges » not said beside the under-30s", lambda s: s.replace('m30p ? "Fonction publique, tous âges" : "Fonction publique"', '"Fonction publique"', 1)),
        ("« pas un salaire de premier emploi » not said of the civil service", lambda s: s.replace('${m30 || m30p ? " « Moins', '${m30 ? " « Moins', 1)),
        ("the contract staff and the apprentices not said", lambda s: s.replace('" Dans la fonction publique, les fonctionnaires et les contractuels sont comptés, pas les apprentis."', '""', 1)),
        ("the trainees of the private sector not said", lambda s: s.replace(" Dans le privé, les alternants et les stagiaires sont comptés.", "", 1)),
        ("the trainees said on a public page", lambda s: s.replace("m30 && x.professions.some((p) => p.prive && p.prive.moins_30 != null)", "true", 1)),
        ("the private under-30s without their year", lambda s: s.replace('Privé, moins de 30 ans${an.prive ? ` (${esc(an.prive)})` : ""}</th>', "Privé, moins de 30 ans</th>", 1)),
        ("how many professions the range covers not said", lambda s: s.replace(", salCouvreDit(x)].filter", "].filter", 1)),
        ("that said of a full range", lambda s: s.replace(" && n < l.length ? [{ s, n,", " ? [{ s, n,", 1)),
        ("all the page's professions counted, not the sector's", lambda s: s.replace("sur: l.length }", "sur: x.professions.length }", 1)),
        ("nor said after the first sentence of a sector", lambda s: s.replace("salJeuneSeul(x, o.s) || salCouvre(x, [o.s])", "salJeuneSeul(x, o.s) || []", 1)),
        ("the sector counted not said", lambda s: s.replace("${salDeux(x) ? `Dans", "${false ? `Dans", 1)),
        ("a sector named on a page that has one", lambda s: s.replace("${salDeux(x) ? `Dans", "${true ? `Dans", 1)),
        ("the public range counted for the private one", lambda s: s.replace('return (s === "prive" ? x.fourchette_moins_30 : x.fourchette_moins_30_public) && n', "return x.fourchette_moins_30 && n", 1)),
        ("the civil service's coverage left to the tile", lambda s: s.replace("return salCouvre(x).map((c, i)", 'return salCouvre(x, [(x.fourchette || {}).prive ? "prive" : "public"]).map((c, i)', 1)),
        ("the coverage dropped from the tile", lambda s: s.replace("${quoi}${jeune}`", "${quoi}`", 1)),
        ("the tile's coverage without its sector", lambda s: s.replace('${salDeux(x) ? ` (${c.s === "prive" ? "privé" : "public"})` : ""}', "", 1)),
        ("the tile's two sectors exchanged in it", lambda s: s.replace('(${c.s === "prive" ? "privé" : "public"})', '(${c.s !== "prive" ? "privé" : "public"})', 1)),
        ("the coverage of a range the tile does not show", lambda s: s.replace("ouv.length ? ouv.filter((o) => o.l.length > 1).map((o) => o.s) : undefined", "undefined", 1)),
        ("why a conservateur has no under-30s not said", lambda s: s.replace("  if (a) return `La profession", "  if (false) return `La profession", 1)),
        ("his profession unescaped", lambda s: s.replace("est ${salNom(a)}. L'Insee", "est « ${a.libelle} ». L'Insee", 1)),
        ("one other profession called several", lambda s: s.replace('n > 1 ? "autres professions"', 'n > 0 ? "autres professions"', 1)),
        ("the trainees of the private sector said beside a public column alone", lambda s: s.replace("${m30 && x.professions.some((p) => p.prive && p.prive.moins_30 != null)", "${pub && m30 && x.professions.some((p) => p.prive && p.prive.moins_30 != null)", 1)),
        ("why an inspector has no under-30s not said", lambda s: s.replace("  if (p) return `La profession", "  if (false) return `La profession", 1)),
        ("why, unescaped", lambda s: s.replace("est ${salNom(p)}. ${esc(p.note)}", "est « ${p.libelle} ». ${p.note}", 1)),
        ("why a withheld page has none dropped from its fold", lambda s: s.replace("${un && l[0].note ?", "${false ?", 1)),
        ("its fold's reason unescaped", lambda s: s.replace('un && l[0].note ? `<p class="small">${esc(l[0].note)}</p>`', 'un && l[0].note ? `<p class="small">${l[0].note}</p>`', 1)),
        ("the contract staff said of the private sector", lambda s: s.replace('${m30p ? " Dans la fonction publique, les', '${true ? " Dans la fonction publique, les', 1)),
        ("the own-account note dropped", lambda s: s.replace("${lead}${salNotes(x)}${salCompteNote(x)}", "${lead}${salNotes(x)}", 1)),
        ("the other professions' fold open by default", lambda s: s.replace('<details class="small sal-autre-liste">', '<details open class="small sal-autre-liste">', 1)),
        ("« (Insee) » dropped from the tile", lambda s: s.replace("temps plein, ${de} (Insee)$", "temps plein, ${de}$", 1)),
        ("« selon la profession » over one private figure", lambda s: s.replace("${qui(fr.prive)}", " selon la profession", 1)),
        ("« selon la profession » over one public figure", lambda s: s.replace("${qui(fr.public)}", " selon la profession", 1)),
        ("« selon la profession » never said", lambda s: s.replace('const qui = (r) => (r[0] === r[1] ? "" : " selon la profession")', 'const qui = (r) => ""', 1)),
        ("the first sentence back to the private figure alone", lambda s: s.replace("(x.ouverture || []).length ? salOuverture(x) : ", "", 1)),
        ("one sector said, not both", lambda s: s.replace("return ouv.map((o) => {", "return ouv.slice(0, 1).map((o) => {", 1)),
        ("the sectors swapped in the first sentence", lambda s: s.replace("return ouv.map((o) => {", "return [...ouv].reverse().map((o) => {", 1)),
        ("the profession not named in the first sentence", lambda s: s.replace("${fin}, pour la profession ${salNom(o.l[0])}", "${fin}", 1)),
        ("the public figure under the private year in the first sentence", lambda s: s.replace("an: (x.annees || {})[s]", "an: (x.annees || {}).prive", 1)),
        ("a sector called by the other's name", lambda s: s.replace('ou: s === "prive" ?', 'ou: s !== "prive" ?', 1)),
        ("the under-30 figures not said in the first sentences", lambda s: s.replace("pour la profession ${salNom(o.l[0])}.${jeunes}", "pour la profession ${salNom(o.l[0])}.", 1)),
        ("lowest and highest swapped in the first sentence", lambda s: s.replace("plus bas : ${salNom(o.l[0])}. Le plus haut : ${salNom(o.l[1])}", "plus bas : ${salNom(o.l[1])}. Le plus haut : ${salNom(o.l[0])}", 1)),
        ("the table's other professions not said", lambda s: s.replace("x.professions.some((p) => !dits.has(p)) ?", "false ?", 1)),
        ("the tile back to the private figure first", lambda s: s.replace("(ouv.length ? ouv : [", "(false ? ouv : [", 1)),
        ("the tile's professions not named", lambda s: s.replace('const quoi = memes ? "" :', 'const quoi = true ? "" :', 1)),
        ("the tile's two sectors under one name", lambda s: s.replace("ouv.every((o) => o.l.length === 1 && o.l[0] === ouv[0].l[0])", "ouv.every((o) => o.l.length === 1)", 1)),
        ("the split's 2003 profession dropped from the page", lambda s: s.replace("${esc(p.libelle || p.pcs)}${via(p)}", "${esc(p.libelle || p.pcs)}", 1)),
        ("the no-figure list unescaped", lambda s: s.replace("<ul>${l.map((p) => `<li>${esc(p.libelle || p.pcs)}</li>`).join(\"\")}</ul></details>`;\n}\n// sprint 12", "<ul>${l.map((p) => `<li>${p.libelle || p.pcs}</li>`).join(\"\")}</ul></details>`;\n}\n// sprint 12", 1)),
        ("the no-figure list dropped from a job with none", lambda s: s.replace("${x.status === \"sans_famille\" ? \"\" : salSansChiffre(x) + salCompteNote(x)}", "${x.status === \"sans_famille\" ? \"\" : salCompteNote(x)}", 1)),
        ("an own-account job read as no data", lambda s: s.replace('  if (x.status === "a_son_compte") return', '  if (false) return', 1)),
        ("the median caveat dropped", lambda s: s.replace(", et l'Insee ne publie pas de médiane par profession", "", 1)),
        ("the under-30 caveat dropped", lambda s: s.replace(" « Moins de 30 ans » est une tranche d'âge, pas un salaire de premier emploi.", "", 1)),
        ("private columns always", lambda s: s.replace("const priv = x.professions.some((p) => p.prive),", "const priv = true,", 1)),
        ("public column always", lambda s: s.replace("const pub = x.professions.some((p) => p.public);", "const pub = true;", 1)),
        ("moins sûr never said", lambda s: s.replace('${x.moins_sur ? " Le lien', '${false ? " Le lien', 1)),
        # 31 December 2026: the military and the legal professions
        ("a military page as an ordinary block", lambda s: s.replace('if (x.status === "solde" || x.status === "sans_grade") return salSoldeCard(x);', "", 1)),
        ("a legal page as an ordinary block", lambda s: s.replace('  if (x.status === "revenu") return salDroitCard(x);\n', "", 1)),
        ("no figure and no reason when no rank is named", lambda s: s.replace(" : nous n'affichons pas de chiffre.</p>", ".</p>", 1)),
        ("a range over two categories", lambda s: s.replace('l.map((c) => `<p class="mt-accroche">${esc(c.voie)} : <strong>${salEur(c.moyenne)}</strong>', '[l].map((c) => `<p class="mt-accroche"><strong>${salEur(c[0].moyenne)} à ${salEur(c[1].moyenne)}</strong>', 1)),
        ("the median of a category said to be its mean", lambda s: s.replace("<strong>${salEur(a.moyenne)}</strong> net", "<strong>${salEur(a.mediane)}</strong> net", 1)),
        ("the two deciles swapped", lambda s: s.replace("a moins de ${salEur(a.d1)}, un sur dix a plus de ${salEur(a.d9)}", "a moins de ${salEur(a.d9)}, un sur dix a plus de ${salEur(a.d1)}", 1)),
        ("a category's mean said to be the job's", lambda s: s.replace('!gend ? "C\'est la moyenne de toute la catégorie, pas celle de ce métier ni celle d\'un débutant."', '!gend ? "C\'est la moyenne de ce métier."', 1)),
        ("« primes comprises » dropped", lambda s: s.replace(", en ${an}, primes comprises.`", ", en ${an}.`", 1)),
        ("who is not counted dropped", lambda s: s.replace('<p class="muted small">${champ}</p>', "", 1)),
        ("the gendarmes' page asking what the soldiers earn", lambda s: s.replace('les ${gend ? "gendarmes" : "militaires"} ?</h2>', "les militaires ?</h2>")),
        ("the gendarmes said to be of the armed forces", lambda s: s.replace('${gend ? "de la gendarmerie" : "des armées"}, en', "des armées, en", 1)),
        ("the mean's scope said of the median too", lambda s: s.replace('(l.length > 1 ? "Sont comptés', '(l.length ? "Sont comptés', 1)),
        ("two means said to have two scopes", lambda s: s.replace('(l.length > 1 ? "Sont comptés', '(l.length > 9 ? "Sont comptés', 1)),
        ("the rounding not said", lambda s: s.replace(" Montants arrondis à l'euro.", "", 1)),
        ("the defence service not cited", lambda s: s.replace("ministère des Armées, Observatoire économique de la défense. ${source}", "ministère des Armées. ${source}", 1)),
        ("the ministry's source without its link", lambda s: s.replace('${salLien(x.url, "« La rémunération des personnels militaires des armées en 2023 »")}', "« La rémunération des personnels militaires des armées en 2023 »\u00a0↗", 1)),
        ("where the category comes from unescaped", lambda s: s.replace("ligne(esc(x.origine))", "ligne(x.origine)", 1)),
        ("the job's own sentence before « La moitié d'entre eux »", lambda s: s.replace(", primes comprises.`)}\n    ${ligne(`La moitié d'entre eux", ", primes comprises.`)}${prec}\n    ${ligne(`La moitié d'entre eux", 1)
         .replace("pas celle d'un débutant.\")}${prec}`;", "pas celle d'un débutant.\")}`;", 1)),
        ("the ways in on the tile, a pay the ministry does not publish", lambda s: s.replace("${esc(c.nom)} ${esc(x.annee)}</span>", "${esc(c.voie || c.nom)} ${esc(x.annee)}</span>", 1)),
        ("the beginner's profession unescaped", lambda s: s.replace('${esc(s.professionnels.replace(/s$/, ""))} salarié', '${s.professionnels.replace(/s$/, "")} salarié', 1)),
        ("a precision unescaped", lambda s: s.replace("ligne(esc(t))", "ligne(t)", 1)),
        ("a way in unescaped", lambda s: s.replace("${esc(c.voie)} : <strong>", "${c.voie} : <strong>", 1)),
        ("a military tile with the first category alone", lambda s: s.replace('${x.categories.map((c) => `<span class="sal-tl">', '${x.categories.slice(0, 1).map((c) => `<span class="sal-tl">', 1)),
        ("a military tile without « primes comprises »", lambda s: s.replace("`net par mois en moyenne, primes comprises, pour", "`net par mois en moyenne, pour", 1)),
        ("a legal income per month", lambda s: s.replace("</strong> par an : revenu médian", "</strong> par mois : revenu médian", 1)),
        ("a legal income called a salary", lambda s: s.replace("Ce n'est pas un salaire, ni le revenu d'un débutant. C'est", "C'est un salaire, pas le revenu d'un débutant. C'est", 1)),
        ("the median said of the professionals, not of the offices", lambda s: s.replace("Dans la moitié des ${lieu}s, ce revenu est plus bas.", "La moitié des professionnels ont un revenu plus bas.", 1)),
        ("the quartiles swapped", lambda s: s.replace("sous ${salMille(x.quartiles_k[0])}", "sous ${salMille(x.quartiles_k[1])}", 1)),
        ("« estimation » dropped", lambda s: s.replace("${ligne(hors) + ligne(estime)}", "${ligne(hors)}", 1).replace("ligne(hors) + ligne(estime)}", "ligne(hors)}", 1)),
        ("the loan line dropped", lambda s: s.replace('${x.emprunt ? ligne(', '${false ? ligne(', 1)),
        ("the mean unfolded", lambda s: s.replace('<details class="small sal-moyenne">', '<details open class="small sal-moyenne">', 1)),
        ("a mean of nothing printed", lambda s: s.replace("${x.moyenne_k != null ?", "${true ?", 1)),
        ("the compulsory words of the ministry of Justice dropped", lambda s: s.replace(" Ministère de la Justice : les droits de reproduction sont réservés et strictement limités (licence ouverte 2.0).", "", 1)),
        ("the offices that answered not said", lambda s: s.replace("${x.reponses ? ligne(esc(x.reponses)) : \"\"}", "", 1)),
        ("the offices that answered unescaped", lambda s: s.replace("ligne(esc(x.reponses))", "ligne(x.reponses)", 1)),
        ("the professionals unescaped", lambda s: s.replace("pro = esc(x.professionnels)", "pro = x.professionnels", 1)),
        ("the income not said to be no beginner's", lambda s: s.replace("Ce n'est pas un salaire, ni le revenu d'un débutant.", "Ce n'est pas un salaire.", 1)),
        ("what they pay themselves forgotten", lambda s: s.replace(" Ce qu'ils se versent n'est pas compté dans les dépenses.", "", 1)),
        ("every buyer still paying", lambda s: s.replace("doit souvent encore rembourser", "doit encore rembourser", 1)),
        ("a legal tile that does not say it is no salary", lambda s: s.replace("(${esc(x.annee)}). Ce n'est pas un salaire.$", "(${esc(x.annee)}).$", 1)),
        ("a fragile figure not said on the tile", lambda s: s.replace('? " Chiffre fragile." : ""', '? "" : ""', 1)),
        ("a net mean compared with a gross sentence", lambda s: s.replace('<p class="small">${s.status === "solde" ? `', '<p class="small">${false ? `', 1)),
        ("a yearly income compared with a monthly sentence", lambda s: s.replace(': droit ? "C\'est un salaire brut par mois', ': false ? "C\'est un salaire brut par mois', 1)),
        ("the notaire's sentence not said to be an employee's", lambda s: s.replace('<h2>${droit ? `', '<h2>${false ? `', 1)),
        ("the tab removed", lambda s: s.replace(f"      {ONGLET},\n", "", 1)),
    ]
    # the table of exceptions itself (sprint 12): a line out, a false line in, a false line in with this red team's own list changed too
    faux = "MET.871,psychologue,311D,,Une raison inventée de plus de six mots.,source,2026-12-31\n"
    seconde = [
        ("the CPE opens on another job's profession", lambda t: t.replace("422D 422E,422D,", "422D 422E,422E,")),
        ("the CPE's line taken out", lambda t: re.sub(r"(?m)^MET\.278,.*\n", "", t)),
        ("a line added", lambda t: t + "MET.871,psychologue,311D 311E,311D,Une raison inventée de plus de six mots.,source,2026-12-31\n"),
        ("the closest profession is one the job does not reach", lambda t: t.replace("422D 422E,422D,", "422D 422E,341A,")),
        ("the table empty", lambda t: t.split("\n", 1)[0] + "\n"),
        ("the table missing", lambda t: None)]
    tables = [
        ("the table empty", lambda t: t.split("\n", 1)[0] + "\n", set()),
        ("the table missing", lambda t: None, set()),
        ("the notaire's line taken out", lambda t: re.sub(r"(?m)^MET\.558,.*\n", "", t), set()),
        ("the facteur's line taken out", lambda t: re.sub(r"(?m)^MET\.763,.*\n", "", t), set()),
        ("the capitaine pénitentiaire's line taken out", lambda t: re.sub(r"(?m)^MET\.8191,.*\n", "", t), set()),
        ("the detector's line taken out", lambda t: re.sub(r"(?m)^MET\.8271,.*\n", "", t), set()),
        ("a linked job withheld again", lambda t: t + "MET.72,greffier/ère,312A,451E,Une raison inventée de plus de six mots.,source,2026-12-31\n", {"MET.72"}),
        ("the notaire's own profession changed", lambda t: t.replace("MET.558,notaire,312A,312B,", "MET.558,notaire,312A,312G,"), set()),
        ("the facteur's own profession taken out", lambda t: t.replace("MET.763,facteur/trice,643A 644A,521A,", "MET.763,facteur/trice,643A 644A,,"), set()),
        ("a psychologue withheld", lambda t: t + faux, set()),
        ("a psychologue withheld, the red team's list changed with it", lambda t: t + faux, {"MET.871"}),
    ]
    relies = [
        ("the greffier linked to the lawyers", lambda t: t.replace(",451E,public,Greffier,", ",312A,prive,Greffier,", 1)),
        ("the library director's line taken out", lambda t: re.sub(r"(?m)^MET\.136,.*\n", "", t)),
        ("the library director back to the assistants' profession", lambda t: re.sub(r"(?m)^(MET\.136,[^,]*),351A,", r"\1,425A,", t)),
        ("the greffier's line taken out", lambda t: re.sub(r"(?m)^MET\.72,.*\n", "", t)),
        ("a refused job linked", lambda t: t + "MET.779,artiste de cirque,354F,prive,Artiste de cirque,D'autres métiers y sont comptés.,,,oui,Insee,2026-12-31\n"),
        ("the lawyers' under-30 figure let through", lambda t: t.replace("des avocats,non,", "des avocats,oui,")),
        ("the lawyers' own account forgotten", lambda t: t.replace(",312A,La plupart des avocats,non,", ",,La plupart des avocats,non,")),
        ("a profession without its title", lambda t: t.replace("Démolisseur, ouvrier qualifié | Démolisseur, ouvrier non qualifié", "Démolisseur, ouvrier qualifié")),
        ("a title that names another job", lambda t: t.replace(",Lapidaire", ",Diamantaire").replace('"Lapidaire', '"Diamantaire')),
        ("the lowest and the highest exchanged", lambda t: t.replace("de catégorie C sont comptés dans le chiffre le plus bas, ceux des catégories A et B dans le plus haut.", "de catégorie C sont comptés dans le chiffre le plus haut.")),
        ("nobody else said to be counted", lambda t: t.replace("Les conducteurs de métro et de tramway y sont comptés aussi.", "Un métier du rail.")),
        ("the mean of 102,000 administrative jobs said to be the lieutenants'", lambda t: t.replace("Les lieutenants sont comptés dans le chiffre le plus bas, les capitaines et les grades au-dessus dans le plus haut.", "Le chiffre le plus bas est celui des lieutenants, le plus haut celui des capitaines.")),
        ("the forest engineer linked again", lambda t: t + "MET.156,ingénieur/e forestier/ère,381B 381C,prive,Ingénieur O.N.F. | Ingénieur O.N.F.,D'autres métiers y sont comptés.,,,oui,Insee,2026-12-31\n"),
        ("the lawyers said to be partly on their own account", lambda t: t.replace(",312A,La plupart des avocats,", ",312A,,")),
        ("the frame maker's own account said to be a furniture maker's", lambda t: re.sub(r"(?m)^(MET\.63,.*),214E,", r"\1,214A,", t)),
        ("the upholsterer's own account forgotten", lambda t: re.sub(r"(?m)^(MET\.177,.*),214A,", r"\1,,", t)),
        ("the cabinet maker's own account said to be a locksmith's", lambda t: re.sub(r"(?m)^(MET\.289,.*),214A,", r"\1,211G,", t)),
        ("a note over 30 words", lambda t: t.replace("D'autres ouvriers d'art y sont comptés.", "D'autres ouvriers d'art y sont comptés" + " avec eux" * 15 + ".")),
        ("the table empty", lambda t: t.split("\n", 1)[0] + "\n"),
        ("the table missing", lambda t: None)]
    mots = [
        ("the museum curators no longer said to be counted with the librarians", lambda t: t.replace(" Les archivistes, les conservateurs de musée et d'autres cadres du patrimoine y sont comptés aussi.", "")),
        ("the dancer's part of the year dropped", lambda t: t.replace(" Beaucoup ne travaillent qu'une partie de l'année : ils ne touchent pas cette somme chaque mois.", "")),
        ("firefighters said to be alone in the figure", lambda t: t.replace("Ces deux groupes comptent surtout des agents administratifs.", "Seuls les officiers de sapeurs-pompiers y sont comptés.")),
        ("the own-account gem cutters said to be counted", lambda t: t.replace("Les lapidaires à leur compte n'y sont pas comptés.", "Les lapidaires à leur compte y sont comptés.")),
        ("the military firefighters no longer said to be left out", lambda t: t.replace(" Les sapeurs-pompiers militaires n'y sont pas comptés : les militaires sont absents de ce fichier de l'Insee.", "")),
        ("the own-account profession changed alone", lambda t: re.sub(r"(?m)^(MET\.394,.*),214E,", r"\1,214A,", t)),
        ("a source changed alone", lambda t: re.sub(r'(?m)^(MET\.72,.*)"Insee, PCS-ESE 2017, titres de professions"', r'\1"Insee, enquête Emploi"', t)),
        ("a date changed alone", lambda t: re.sub(r"(?m)^(MET\.72,.*)2026-12-31$", r"\g<1>2025-12-31", t)),
        ("an invented title of Insee", lambda t: t.replace("Agent de constatation <douanes, impôts, droits indirects>", "Agent des douanes"))]
    debuts = [
        ("an amount changed", lambda t: t.replace("A partir de 2295 euros brut", "A partir de 2395 euros brut")),
        ("a gross amount turned into a net one", lambda t: t.replace("A partir de 2295 euros brut par mois", "A partir de 1790 euros net par mois")),
        ("Onisep's accent corrected", lambda t: re.sub(r"(?m)^(MET\.786,.*?)A partir", r"\1À partir", t)),
        ("the second line taken out", lambda t: t.replace('"A partir de 2462 euros brut par mois, dans la fonction publique"', "")),
        ("the bonuses' precision taken out", lambda t: t.replace("L'Onisep ne dit pas si les primes sont comptées.", "")),
        ("the precision on another job", lambda t: re.sub(r"(?m)^(MET\.786,.*par mois,),,", r"\1,L'Onisep ne dit pas si les primes sont comptées.,", t)),
        ("the dancer's sentence added", lambda t: t + 'MET.42,danseur/euse,"A partir de 2140 euros brut par mois, En création mensualisé.",,,septembre 2026,"Onisep, Idéo-Fiches métiers, x (licence ODbL)",2026-12-31\n'),
        ("the commissaire's line taken out", lambda t: re.sub(r"(?m)^MET\.786,.*\n", "", t)),
        ("a hidden line taken out", lambda t: re.sub(r"(?m)^MET\.763,.*\n", "", t)),
        ("another month for the file", lambda t: t.replace("septembre 2026", "décembre 2026", 1)),
        ("a line without Onisep's licence", lambda t: t.replace(" (licence ODbL)", "", 1)),
        ("another day of reading", lambda t: t.replace(",2026-12-31", ",2025-12-31", 1)),
        ("the table empty", lambda t: t.split("\n", 1)[0] + "\n"),
        ("the table missing", lambda t: None)]
    cats = [
        ("a mean changed", lambda t: t.replace(",2744,2637,", ",2774,2637,")),
        ("a decile changed", lambda t: t.replace(",1662,2810,", ",1626,2810,")),
        ("the officers and the non-commissioned officers exchanged", lambda t: t.replace("armees_officiers,", "x,").replace("armees_sous_officiers,", "armees_officiers,").replace("x,armees", "armees_sous_officiers,armees")),
        ("the gendarmes' year changed", lambda t: t.replace("Sous-officiers,2022,", "Sous-officiers,2023,")),
        ("who is not counted changed", lambda t: t.replace("hors élèves, volontaires et réservistes", "hors élèves")),
        ("a source changed", lambda t: t.replace("n° 239", "n° 266")),
        ("a category taken out", lambda t: re.sub(r"(?m)^armees_militaires_du_rang,.*\n", "", t)),
        ("the table empty", lambda t: t.split("\n", 1)[0] + "\n"),
        ("the table missing", lambda t: None)]
    grades = [
        ("an officer of the Navy made a non-commissioned one", lambda t: re.sub(r"(?m)^(MET\.565,[^,]*),armees_officiers,", r"\1,armees_sous_officiers,", t)),
        ("a gendarme under the armed forces' figure", lambda t: re.sub(r"(?m)^(MET\.313,[^,]*),gendarmerie_sous_officiers,", r"\1,armees_sous_officiers,", t)),
        ("a rank given to the commando", lambda t: re.sub(r"(?m)^(MET\.8274,[^,]*),,", r"\1,armees_militaires_du_rang,", t)),
        ("the marine's second way in taken out", lambda t: re.sub(r"(?m)^(MET\.8275,[^,]*),armees_militaires_du_rang armees_sous_officiers,", r"\1,armees_militaires_du_rang,", t)),
        ("the detector's line taken out", lambda t: re.sub(r"(?m)^MET\.8271,.*\n", "", t)),
        ("a civilian job added", lambda t: t + "MET.72,greffier/ère,armees_officiers,,,,,« greffier » (MET.72),Onisep,2026-12-31\n"),
        ("Onisep's words invented", lambda t: t.replace("« officier de gendarmerie » (MET.691)", "« commandant de gendarmerie » (MET.691)")),
        ("where the category comes from changed", lambda t: t.replace("L'Onisep range les pilotes de chasse", "Tout le monde range les pilotes de chasse")),
        ("the drone's second precision taken out", lambda t: t.replace("Pour la Marine, la fiche de l'Onisep ne donne pas le grade.", "")),
        ("the drone pilots of the Air Force left out", lambda t: t.replace("armees_sous_officiers armees_officiers,Armée de Terre (sous-officier) | Armée de l'Air (officier)", "armees_sous_officiers,")),
        ("the lookout's own sentence back under the figure", lambda t: re.sub(r'(?m)^(MET\.8294,[^,]*,[^,]*),,(L[^,]*),,', r"\1,,,\2,", t)),
        ("the table empty", lambda t: t.split("\n", 1)[0] + "\n"),
        ("the table missing", lambda t: None)]
    offices = [
        ("a median changed", lambda t: t.replace("2024,132,63,221,", "2024,123,63,221,")),
        ("a quartile changed", lambda t: t.replace("2024,88,34,172,", "2024,88,43,172,")),
        ("a mean changed", lambda t: t.replace("199,547,480,oui", "199,547,408,oui")),
        ("the administrateur judiciaire's mean shown", lambda t: t.replace(",493,non,non,", ",493,oui,non,")),
        ("a fragile figure no longer said to be", lambda t: t.replace("Chiffre fragile : 65 études", "Chiffre solide : 65 études")),
        ("the ministry's compulsory words taken out of the source", lambda t: t.replace(" ; droits de reproduction réservés et strictement limités", "")),
        ("the notaire's line taken out", lambda t: re.sub(r"(?m)^MET\.558,.*\n", "", t)),
        ("a lawyer added", lambda t: t + "MET.33,avocat/e,Avocats,office,2024,1,1,1,1,oui,oui,,x,2026-12-31\n"),
        ("the table empty", lambda t: t.split("\n", 1)[0] + "\n"),
        ("the table missing", lambda t: None)]
    retires = [
        ("the inspectors' jobs taken out of the line", lambda t: t.replace("MET.59 MET.7987", "")),
        ("one inspector left out", lambda t: t.replace("MET.59 MET.7987", "MET.59")),
        ("two doctoral students out of five", lambda t: t.replace("quatre sur cinq", "deux sur cinq")),
        ("another day of reading", lambda t: t.replace(",2026-12-31", ",2027-12-31", 1)),
        ("the pupil inspectors' line taken out", lambda t: re.sub(r"(?m)^333B,.*\n", "", t)),
        ("the doctoral students' line taken out", lambda t: re.sub(r"(?m)^342H,.*\n", "", t)),
        ("the sage-femmes' under-30s withheld", lambda t: t + "431E,public,Sages-femmes salariées,Sage-femme,Une note.,,Une raison inventée de plus de six mots.,Insee,2026-12-31\n"),
        ("a line on the private sector", lambda t: t.replace("343A,public,", "343A,prive,")),
        ("the reason printed changed", lambda t: t.replace("Les élèves inspecteurs y sont comptés", "Les élèves inspecteurs n'y sont pas comptés")),
        ("an invented title of Insee", lambda t: t.replace(",Doctorant,", ",Jeune chercheur,")),
        ("a headcount changed in the reason", lambda t: t.replace("762 emplois", "726 emplois")),
        ("the table empty", lambda t: t.split("\n", 1)[0] + "\n"),
        ("the table missing", lambda t: None)]
    absents = [
        ("the conservateur's line taken out", lambda t: re.sub(r"(?m)^MET\.692,.*\n", "", t)),
        ("a préfet added, whom no title names", lambda t: t + "MET.7928,préfet/ète,331A,Préfet,Une raison inventée de plus de six mots.,\"Insee, PCS-ESE 2017, titres de professions\",2026-12-31\n"),
        ("another profession given to the pompier", lambda t: t.replace("pompier/ère,533A,", "pompier/ère,531C,")),
        ("an invented title of Insee for the private investigator", lambda t: t.replace(",Enquêteur privé,", ",Détective,")),
        ("the reason of a line taken out", lambda t: t.replace("Le titre porte le nom du métier.,", ",")),
        ("a line without its date", lambda t: t.replace(",2026-12-31", ",", 1)),
        ("the table empty", lambda t: t.split("\n", 1)[0] + "\n"),
        ("the table missing", lambda t: None)]
    autre, gardes = crafted.tmp / "table.csv", set(RETIRES)
    lignes = [("EXCEPTIONS", SM.exceptions, sm10, *x) for x in tables] + [("PREMIERES", SM.premieres, sm12, *x, set()) for x in seconde] \
        + [("LIENS", SM.liens, sm15, *x, set()) for x in relies] + [("LIENS", SM.liens, sm16, *x, set()) for x in mots] \
        + [("DEBUTANT", SM.debutants, sm17, *x, set()) for x in debuts] + [("SOLDES_CATEGORIES", SM.soldes, sm18, *x, set()) for x in cats] \
        + [("SOLDES", SM.soldes, sm18, *x, set()) for x in grades] + [("DROIT", SM.droit, sm19, *x, set()) for x in offices] \
        + [("JEUNES_RETIRES", SM.jeunes_retires, sm20, *x, set()) for x in retires] \
        + [("JEUNES_ABSENTS", SM.jeunes_absents, sm20, *x, set()) for x in absents]
    for attr, lue, chk, name, mut, plus in lignes:
        vrai = getattr(SM, attr)
        t = vrai.read_text(encoding="utf-8")
        if mut(t) == t:
            missed.append(name + " (mutant not applied)")
            continue
        autre.unlink(missing_ok=True)
        if mut(t) is not None:
            autre.write_text(mut(t), encoding="utf-8")
        try:
            setattr(SM, attr, autre)
            lue.cache_clear()
            RETIRES.update(plus)
            caught = not chk(crafted)[0]
        except Exception:  # noqa: BLE001 - a missing or empty table: run() reports the crash as a failed check
            caught = True
        finally:
            setattr(SM, attr, vrai)
            lue.cache_clear()
            RETIRES.intersection_update(gardes)
        if not caught:
            missed.append(f"{attr}: {name}")
    docker, ign = (ROOT / "Dockerfile").read_text(encoding="utf-8"), (ROOT / ".dockerignore").read_text(encoding="utf-8")
    servies = [
        ("the tables read from SUPTRACKER_DATA again", lambda: tables_ailleurs("config.REPO_DATA = config.DATA_DIR")),
        ("data/metiers left out of the Docker image", lambda: docker_manque(docker.replace("COPY data/metiers ", "# "), ign)),
        ("data/ ignored again by Docker", lambda: docker_manque(docker, ign.replace("!data/", "# "))),
    ]
    missed += [name for name, lit in servies if not lit()]
    orig = c.js
    for name, mut in js:
        m = mut(orig)
        if m == orig:
            missed.append(name + " (mutant not applied)")
            continue
        c.js = crafted.js = m
        try:
            caught = not (sm3(c)[0] and sm20(crafted)[0] and sm18(crafted)[0] and sm19(crafted)[0] and sm17(crafted)[0] and sm11(c)[0] and sm4(c)[0] and sm14(crafted)[0] and sm15(crafted)[0] and sm8(c)[0])        # the cheapest first: SM8 reads the warehouse
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            c.js = crafted.js = orig
        if not caught:
            missed.append(name)
    if crafted is not c:
        crafted.con.close()
        shutil.rmtree(crafted.tmp, ignore_errors=True)
    n = len(py) + len(js) + len(lignes) + len(servies)
    return not missed, f"{n - len(missed)}/{n} mutants caught" + (f"; missed {missed}" if missed else "")


@check("SM7 own account: the listed professions = the family's non-salaried PCS (Insee's own groups), labels, status")
def sm7(c: Ctx):
    bad, jobs = [], 0
    nonsal = own_non_salaried()
    if len(nonsal) < 50 or "311A" not in nonsal or "215A" not in nonsal or "431A" in nonsal:
        return False, f"Insee groups read wrong: {len(nonsal)} codes"
    labels = {(f, p): l for f, p, l in CRAFTED_PAIRS} if not c.real else {(f, p): l for f, p, l in own_fap_pcs_labels()}
    if c.real:
        stored = {(f, p): l for f, p, l in c.con.execute("SELECT fap2009, pcs, libelle FROM core.salaire_fap_pcs").fetchall()}
        if stored != labels:
            bad.append(f"stored labels differ from the xls: {len(set(stored.items()) ^ set(labels.items()))}")
        from suptracker import metiers as MT
        ids = [m for (m,) in c.con.execute("SELECT met_id FROM core.onisep_metier ORDER BY met_id").fetchall()][::20]
        cases = [(mid, d["codes"]) for mid in ids if (d := MT.detail(c.con, mid))]
    else:
        cases = [("A", [{"rome": "J1506", "origine": "onisep", "fap2009": [{"code": "V0Z60"}]}]),
                 ("B", [{"rome": "X", "origine": "onisep", "fap2009": [{"code": "S0Z20"}]}]),
                 ("C", [{"rome": "Y", "origine": "onisep", "fap2009": [{"code": "T1Z60"}]}])]
    for mid, codes in cases:
        b = SM.for_codes(c.con, codes)
        faps = {f["code"] for x in codes for f in (x.get("fap2009") or [])}
        if not b or not faps:
            continue
        jobs += 1
        fam = {p: l for (f, p), l in labels.items() if f in faps}
        want = sorted((l or "", p) for p, l in fam.items() if p in nonsal)
        got = [((x["libelle"] or ""), x["pcs"]) for x in b.get("a_son_compte", [])]
        if got != want:
            bad.append(f"{mid}: {got[:3]} vs {want[:3]}")
        all_own = bool(fam) and all(p in nonsal for p in fam)
        if (b["status"] == "a_son_compte") != (all_own and not b["professions"]):
            bad.append(f"{mid}: status {b['status']} (all own account: {all_own})")
    if not c.real and not any(m == "B" for m, _ in cases):
        bad.append("no own-account case")
    if c.real:                  # no real job is own-account only today: the crafted one is still read
        con = duckdb.connect()
        con.execute("CREATE SCHEMA core")
        crafted_files(c.tmp)
        SM.build(con, d=c.tmp, sources=c.tmp)
        con.executemany("INSERT INTO core.salaire_fap_pcs VALUES (?, ?, ?)", CRAFTED_PAIRS)
        b = SM.for_codes(con, [{"rome": "X", "origine": "onisep", "fap2009": [{"code": "S0Z20"}]}])
        con.close()
        if not b or b["status"] != "a_son_compte" or [x["pcs"] for x in b["a_son_compte"]] != ["215A"]:
            bad.append(f"crafted own-account job: {b and b['status']}")
    return not bad and jobs > 0, f"{jobs} jobs; {bad[:3]}"


@check("SM8 no figure: the family's salaried professions without an Insee row are named, never given a figure")
def sm8(c: Ctx):
    bad, jobs, named = [], 0, 0
    nonsal = own_non_salaried()
    labels = {(f, p): l for f, p, l in CRAFTED_PAIRS} if not c.real else {(f, p): l for f, p, l in own_fap_pcs_labels()}
    paid = {p for (p,) in c.con.execute("SELECT DISTINCT pcs FROM core.salaire_pcs").fetchall()}
    if c.real:
        from suptracker import metiers as MT
        ids = [m for (m,) in c.con.execute("SELECT met_id FROM core.onisep_metier ORDER BY met_id").fetchall()][::20]
        cases = [(mid, d["codes"]) for mid in ids if (d := MT.detail(c.con, mid))]
        cases += [(mid, d["codes"]) for (mid,) in c.con.execute(
            "SELECT met_id FROM core.onisep_metier WHERE nom LIKE 'chercheur%' OR nom LIKE 'serveur%' ORDER BY met_id LIMIT 4").fetchall()
                  if (d := MT.detail(c.con, mid))]
    else:
        cases = [("A", [{"rome": "J1506", "origine": "onisep", "fap2009": [{"code": "V0Z60"}]}]),
                 ("D", [{"rome": "Z", "origine": "onisep", "fap2009": [{"code": "N0Z91"}]}])]
    for mid, codes in cases:
        b = SM.for_codes(c.con, codes)
        faps = {f["code"] for x in codes for f in (x.get("fap2009") or [])}
        if not b or not faps:
            continue
        jobs += 1
        reached = {p for p in SM.PCS_ESE_SPLITS if any(t in paid for t in SM.PCS_ESE_SPLITS[p])}
        want = sorted((l or "", p) for (f, p), l in labels.items() if f in faps and p not in nonsal and p not in paid and p not in reached)
        got = [(x["libelle"] or "", x["pcs"]) for x in b.get("sans_chiffre", [])]
        named += bool(got)
        if sorted(set(want)) != got:
            bad.append(f"{mid}: {got[:3]} vs {sorted(set(want))[:3]}")
        if {x["pcs"] for x in b.get("sans_chiffre", [])} & {x["pcs"] for x in b.get("professions", [])}:
            bad.append(f"{mid}: a profession both with and without a figure")
    prog = defs(c.js, NAMES) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify({ok: metierSalairesCard(D.ok), nosal: metierSalairesCard(D.nosal)}));"""
    blk = _block(False, False)
    blk["sans_chiffre"] = [{"pcs": "342E", "libelle": f"Chercheurs {HOSTILE}"}]
    out = node(prog, {"ok": blk, "nosal": {"status": "sans_salaire", "professions": [], "a_son_compte": [],
                                           "sans_chiffre": [{"pcs": "342E", "libelle": f"Chercheurs {HOSTILE}"}]}})
    if out is not None:
        for k, h in out.items():
            if "<img" in h or "Chercheurs" not in h or "sans salaire publié" not in h or "aucun chiffre n'est repris" not in h:
                bad.append(f"page {k}: the professions without a figure not named safely")
    if not c.real and not named:
        bad.append("no crafted case named")
    return not bad and jobs > 0, f"{jobs} jobs, {named} with professions named; {bad[:3]}"


def own_list(name: str) -> dict:
    import xlrd
    sh = xlrd.open_workbook(file_contents=gzip.decompress((ROOT / "data" / "salaires" / name).read_bytes())).sheet_by_index(0)
    return {str(sh.cell_value(i, 0)).strip().upper(): str(sh.cell_value(i, 1)).strip() for i in range(sh.nrows)
            if re.fullmatch(r"\d{3}[a-zA-Z]", str(sh.cell_value(i, 0)).strip())}


@check("SM9 splits: the owner's PCS 2003 -> PCS-ESE splits against Insee's own lists; table; `via` named, never elsewhere")
def sm9(c: Ctx):
    bad = []
    ese, p03 = own_list("insee_pcs_PCS-ESE_2017_Liste.xls.gz"), own_list("insee_pcs_pcs2003_liste_n4.xls.gz")
    if len(ese) < 400 or len(p03) < 400:
        return False, f"Insee lists read wrong: {len(ese)} PCS-ESE, {len(p03)} PCS 2003"
    for k, ts in SM.PCS_ESE_SPLITS.items():
        if k in ese or k not in p03:
            bad.append(f"{k}: not a household 2003 code the PCS-ESE lacks")
        for t in ts:
            if t not in ese or t[:3] != k[:3]:
                bad.append(f"{k} -> {t}: not a PCS-ESE 2017 code of the same group")
        if not ts:
            bad.append(f"{k}: a split with no target")
    try:
        table = {(a, b) for a, b in c.con.execute("SELECT pcs2003, pcs FROM core.salaire_pcs_split").fetchall()}
    except Exception as e:  # noqa: BLE001
        return False, f"no split table: {e}"
    if table != {(k, t) for k, ts in SM.PCS_ESE_SPLITS.items() for t in ts}:
        bad.append("core.salaire_pcs_split differs from the owner's list")
    labels = {(f, p): l for f, p, l in CRAFTED_PAIRS} if not c.real else {(f, p): l for f, p, l in own_fap_pcs_labels()}
    paid = {p for (p,) in c.con.execute("SELECT DISTINCT pcs FROM core.salaire_pcs").fetchall()}
    if c.real:
        from suptracker import metiers as MT
        mids = [m for (m,) in c.con.execute("""SELECT met_id FROM core.onisep_metier WHERE nom LIKE 'chercheur%' OR nom LIKE 'serveur%'
                   OR nom LIKE 'assistant/e de direction%' OR nom LIKE 'batelier%' OR nom LIKE 'adjoint/e administratif%' ORDER BY met_id""").fetchall()]
        mids += [m for (m,) in c.con.execute("SELECT met_id FROM core.onisep_metier ORDER BY met_id").fetchall()][::40]
        cases = [(mid, d["codes"]) for mid in mids if (d := MT.detail(c.con, mid))]
    else:
        cases = [("A", [{"rome": "J1506", "origine": "onisep", "fap2009": [{"code": "V0Z60"}]}]),
                 ("D", [{"rome": "Z", "origine": "onisep", "fap2009": [{"code": "N0Z91"}]}])]
    via_seen = 0
    for mid, codes in cases:
        b = SM.for_codes(c.con, codes)
        faps = {f["code"] for x in codes for f in (x.get("fap2009") or [])}
        if not b or not faps:
            continue
        fam = {p for (f, p) in labels if f in faps}
        want = {}
        for k in fam & set(SM.PCS_ESE_SPLITS):
            for t in SM.PCS_ESE_SPLITS[k]:
                if t in paid:
                    want.setdefault(t, set()).add(k)
        for p in b.get("professions", []):
            got = {v["pcs"] for v in p.get("via", [])}
            if got != want.get(p["pcs"], set()) and not (p["pcs"] in fam and not got and p["pcs"] not in want):
                bad.append(f"{mid} {p['pcs']}: via {sorted(got)} vs {sorted(want.get(p['pcs'], set()))}")
            if got - set(SM.PCS_ESE_SPLITS):
                bad.append(f"{mid} {p['pcs']}: a `via` outside the owner's list")
            for v in p.get("via", []):
                via_seen += 1
                if v["libelle"] not in {labels[(f, v["pcs"])] for f in faps if (f, v["pcs"]) in labels}:
                    bad.append(f"{mid} {p['pcs']}: via label {v['libelle']!r}")
        missing = set(want) - {p["pcs"] for p in b.get("professions", [])}
        if missing:
            bad.append(f"{mid}: split targets not reached {sorted(missing)}")
    if not via_seen:
        bad.append("no profession reached through a split")
    return not bad, f"{len(cases)} jobs, {via_seen} split links; {bad[:3]}"


# Jobs whose own word (« horticulteur ») is in the label of an Insee profession they do not reach, read one by one on 2026-12-31 and kept
# with their figures: the salaried side of an own-account trade, a homonym (« architecte réseaux », « guide »), a sub-group of what is
# reached. A job that joins this list later (new data) fails the check until somebody has read it.
LUS = set("""MET.157 MET.16 MET.174 MET.18 MET.187 MET.200 MET.210 MET.283 MET.295 MET.296 MET.332 MET.357 MET.412 MET.432 MET.436 MET.478
      MET.513 MET.531 MET.547 MET.551 MET.552 MET.563 MET.584 MET.590 MET.605 MET.611 MET.641 MET.660 MET.662 MET.684 MET.693 MET.694
      MET.699 MET.718 MET.719 MET.743 MET.7766 MET.7768 MET.7776 MET.7777 MET.7858 MET.7929 MET.7944 MET.7965 MET.7993 MET.800 MET.8003
      MET.8073 MET.8190 MET.820 MET.8263 MET.848 MET.86 MET.864 MET.897 MET.90 MET.918 MET.925 MET.941 MET.952""".split())
# The jobs withheld, one by one: the table cannot lose a line (a greffier reading the lawyers' mean again) nor gain one without this list.
RETIRES = set("""MET.1 MET.100 MET.102 MET.137 MET.155 MET.156 MET.158 MET.159 MET.219 MET.272 MET.313 MET.341 MET.342 MET.349 MET.352 MET.366 MET.386 MET.427
      MET.437 MET.445 MET.465 MET.543 MET.558 MET.565 MET.567 MET.587 MET.620 MET.673 MET.674 MET.683 MET.689 MET.690 MET.691 MET.695 MET.702
      MET.703 MET.742 MET.750 MET.763 MET.779 MET.786 MET.791 MET.792 MET.801 MET.818 MET.828 MET.829 MET.832 MET.872 MET.889 MET.892 MET.893
      MET.905 MET.7772 MET.7925 MET.7948 MET.7969 MET.7986 MET.7995 MET.7996 MET.8117 MET.8183 MET.8187 MET.8191 MET.8197 MET.8217 MET.8228
      MET.8230 MET.8257 MET.8271 MET.8274 MET.8283 MET.8285 MET.8294 MET.8310""".split())
# The job's own profession, written here too (« profession_officielle »): it decides which own-account profession a withheld page names.
PROPRES = {"122C": "MET.801", "312B": "MET.558", "312G": "MET.673 MET.750 MET.792 MET.818 MET.872",
           "334A": "MET.565 MET.567 MET.683 MET.691 MET.8257", "342E": "MET.703 MET.829", "354D": "MET.779", "375B": "MET.8230",
           "381A": "MET.156 MET.349 MET.620", "451D": "MET.1", "461D": "MET.7772", "521A": "MET.763", "524A": "MET.7986", "532A": "MET.313",
           "532B": "MET.427 MET.587 MET.695", "532C": "MET.689 MET.690 MET.889", "621D": "MET.7969", "637A": "MET.7925", "691B": "MET.155",
           "692A": "MET.674"}
# Withheld although a label carries the job's first word: the word names another trade there (« matelots timoniers de la navigation
# fluviale », « pompiers militaires », « artistes dramatiques »). Read on 2026-12-31.
MOT_LU = {"MET.674", "MET.689", "MET.690", "MET.779", "MET.889"}
# Civil servants alone for Onisep, no public figure, and kept: their profession is the right one (gardes des espaces naturels 533B, officiers
# de la marine marchande 389C) or Insee has no other for them (professeur de sport, 424A). Read on 2026-12-31.
AGENTS_LUS = {"MET.71", "MET.522", "MET.8107"}
# Entered below bac + 3 for Onisep, under managers' or company heads' salaries alone, and kept: the job itself is a manager's (head of sales, of a
# store), or the profession is the job's whatever the level (helicopter pilot, press photographer, estate agent employed by an agency). Read on
# 2026-12-31. This guard also points at the three jobs the second review added (secrétaire de mairie, agences de voyages, développement rural).
NIVEAU_LUS = set("""MET.113 MET.192 MET.270 MET.358 MET.382 MET.396 MET.541 MET.542 MET.586 MET.659 MET.764 MET.849 MET.8111""".split())
# The jobs linked by Insee's own titles (owner, 31 December 2026), one by one: the sector and the professions read, written here too.
LIENS_LUS = {m: (secteur, codes) for (secteur, codes), ids in {
    ("prive", "312A"): "MET.33 MET.1264", ("prive", "354E"): "MET.42 MET.608", ("prive", "372C"): "MET.898", ("prive", "372E"): "MET.8103",
    ("prive", "374A"): "MET.953", ("prive", "381B 381C"): "MET.428", ("prive", "385A"): "MET.882", ("prive", "385B"): "MET.628",
    ("prive", "386C"): "MET.638", ("prive", "387F"): "MET.944", ("prive", "389A"): "MET.8236", ("prive", "434A"): "MET.8079",
    ("prive", "461E 372E"): "MET.168", ("prive", "465A"): "MET.778", ("prive", "466A 389A"): "MET.811", ("prive", "466C 389A"): "MET.934",
    ("prive", "474B"): "MET.886", ("prive", "474B 474C"): "MET.528", ("prive", "475A 475B"): "MET.722", ("prive", "476B 475A"): "MET.7985",
    ("prive", "478D 478B"): "MET.470", ("prive", "485A"): "MET.8120", ("prive", "487A 389A"): "MET.8110", ("prive", "526B"): "MET.323",
    ("prive", "541B 541C"): "MET.285", ("prive", "622C 622D 622E"): "MET.183", ("prive", "622F"): "MET.7816", ("prive", "623E 623D"): "MET.899",
    ("prive", "625A"): "MET.549", ("prive", "625C"): "MET.7923", ("prive", "627D 637B"): "MET.289", ("prive", "632A 681A"): "MET.7951",
    ("prive", "634B"): "MET.527", ("prive", "635A"): "MET.177", ("prive", "637A 674D"): "MET.34", ("prive", "637B"): "MET.63 MET.394 MET.1176",
    ("prive", "654B"): "MET.154 MET.444", ("prive", "656B"): "MET.54", ("public", "332A"): "MET.164 MET.474", ("public", "333B"): "MET.8305 MET.8308",
    ("public", "333E"): "MET.687 MET.8099", ("public", "333F"): "MET.8085", ("public", "451C 333B"): "MET.8306 MET.8307",
    ("public", "351A"): "MET.136", ("public", "451E"): "MET.72 MET.891 MET.8201", ("public", "451G"): "MET.776", ("public", "451G 333F"): "MET.1266",
    ("public", "522A 451C 333B"): "MET.8303", ("public", "523B 523C 523D"): "MET.578", ("public", "523C 451G"): "MET.523",
    ("public", "525A"): "MET.8312", ("public", "531A 452A"): "MET.8302",
}.items() for m in ids.split()}
# Links refused by the owner's plan or by the review, with the profession each was refused with: never linked by a later hand without a new reading.
# The forest engineer: Insee's title is the right one (« Ingénieur O.N.F. »), but the ONF is itself a forestry employer (NAF 02.40Z), outside the private file.
LIENS_REFUSES = {"MET.445": "382A 332B", "MET.779": "354F", "MET.8183": "451H", "MET.8230": "464A 375B", "MET.786": "351A", "MET.8217": "333E", "MET.8075": "452A",
                 "MET.156": "381B 381C", "MET.349": "387F", "MET.905": "691B", "MET.778": "353C"}
# The title that proves the link is not the job's name: Onisep's own sheet must hold these words (another name of the job, or its competition).
LIEN_AUTREMENT = {"MET.136": ["bibliothécaire", "conservateur"], "MET.944": ["ingénieur écologue"], "MET.8308": ["concours externe d'inspecteur des douanes"], "MET.8305": ["concours externe d'inspecteur des douanes"],
                  "MET.8306": ["concours de contrôleur", "concours d'inspecteur"], "MET.8307": ["concours contrôleur des douanes", "concours inspecteur des douanes"],
                  "MET.8303": ["concours d'agent de constatation des douanes", "concours de contrôleur des douanes", "concours d'inspecteur des douanes"],
                  "MET.8302": ["Officier de Police"],
                  "MET.164": ["ingénieurs de la météorologie"], "MET.7816": ["bobinier électromécanique"], "MET.882": ["ingénieur/e R&D en agroalimentaire"]}
# The page says in which figure the job is counted: the profession that must stay the lowest, and the one that must stay the highest. « Compté dans »,
# never « le chiffre des lieutenants »: the mean is that of the whole profession, 102,000 administrative jobs.
LIENS_BAS_HAUT = {"MET.34": "674D 637A", "MET.168": "461E 372E", "MET.289": "627D 637B", "MET.428": "381B 381C", "MET.523": "523C 451G", "MET.528": "474B 474C",
                  "MET.811": "466A 389A", "MET.934": "466C 389A", "MET.1266": "451G 333F", "MET.7985": "476B 475A", "MET.8110": "487A 389A", "MET.8302": "531A 452A"}
# Their profession holds the job alone, or Insee's label says who else is in it: every other note says who else is counted.
LIENS_SEULS = {"MET.899", "MET.7816"}
# The own-account profession the page names, line by line: the one whose Insee list (PCS 2003) holds the job's title. « Encadreur <sauf commerce> » and
# « Sculpteur sur bois, cuir, ivoire, pierre <sauf artiste> » are « Artisans d'art » (214E), not « Artisans de l'ameublement » (214A: « Ebéniste »,
# « Tapissier en siège »); « Serrurier » is 211G. Every other line names none.
LIENS_INDEPENDANTS = {m: p for p, ids in {"211G": "MET.527", "214A": "MET.177 MET.289", "214E": "MET.63 MET.394", "312A": "MET.33 MET.1264"}.items() for m in ids.split()}
# « La plupart des avocats travaillent à leur compte »: Onisep's sheet must say it (a lawyer's own sheet, for the business lawyer too).
LIENS_COMPTE = {"MET.33": ("La plupart des avocats", "MET.33", "La plupart des avocats exercent à titre libéral"),
                "MET.1264": ("La plupart des avocats", "MET.33", "La plupart des avocats exercent à titre libéral"),
                "MET.527": ("La plupart des serruriers dépanneurs", "MET.527", "La plupart du temps il est installé à son compte"),
                "MET.394": ("Beaucoup de sculpteurs sur bois", "MET.394", "travaille souvent comme artisan ou artisane à son compte")}
# The words of each line as they were read against Insee's lists on 31 December 2026 (sha256 of title, note, own-account words and profession, source and date,
# 8 characters):
# a changed word needs a new reading, then a new fingerprint (SM16 prints it).
LIENS_TEXTES = dict(x.split(":") for x in """MET.33:f442e83d MET.34:3a39bd02 MET.42:f3aa7cac MET.54:9690e8e9 MET.63:baa71e65 MET.72:10b0f702 MET.136:81a5b4d7
      MET.154:8f69e14f MET.164:cfc2c555 MET.168:f68b509e MET.177:4fbe72ec MET.183:fc8a59b2 MET.285:ab7eb7f2 MET.289:5f08dbd0 MET.323:b2d1250a
      MET.394:c4b08f83 MET.428:fddae734 MET.444:87358345 MET.470:3253b8b0 MET.474:a86cccb3 MET.523:00d268bd MET.527:ede54b05 MET.528:f12252b5
      MET.549:b50226a1 MET.578:bbbb7c77 MET.608:122b67ba MET.628:112e521b MET.638:208d04ac MET.687:48bbe865 MET.722:eed3f48d MET.776:d971b56f
      MET.778:5386ffad MET.811:1e283abc MET.882:ccfacb00 MET.886:41317b2e MET.891:408056d4 MET.898:7496537a MET.899:836fb542 MET.934:6f7f0c59
      MET.944:801270ef MET.953:7cca5c85 MET.1176:6f78cb46 MET.1264:9d789d34 MET.1266:f92262b4 MET.7816:abf4e993 MET.7923:65119baa MET.7951:d556899a
      MET.7985:425e3550 MET.8079:bfcc0f77 MET.8085:5f3d07b9 MET.8099:ab9a75d1 MET.8103:50877c7c MET.8110:ae9796ce MET.8120:5cf99ec5 MET.8201:10b0f702
      MET.8236:9ef6995a MET.8302:e7a314c5 MET.8303:88074e90 MET.8305:ec002f52 MET.8306:d2250c36 MET.8307:d2250c36 MET.8308:ec002f52 MET.8312:95c79429""".split())
GENERIQUES = set("""agent technicien chef responsable ingenieur cadre employe ouvrier directeur charge assistant conseiller operateur officier inspecteur
professeur enseignant maitre expert gestionnaire animateur administrateur controleur conducteur commercial vendeur professionnel adjoint auxiliaire gardien
moniteur specialiste accompagnateur accompagnant concepteur patron pilote educateur redacteur monteur secretaire createur attache consultant""".split())


def _racine(w: str) -> str:
    return re.sub(r"(rices?|euses?|eurs?|ieres?|iers?|iennes?|iens?|istes?|es?|s|x)$", "", w)


def _racines(x: str) -> list[str]:
    import unicodedata
    t = unicodedata.normalize("NFKD", (x or "").replace("œ", "oe")).encode("ascii", "ignore").decode().lower()
    return [_racine(w) for w in re.split(r"[^a-z]+", t) if len(w) >= 4]


def own_exceptions() -> list[list[str]]:
    rows = list(csv.reader(io.StringIO(SM.EXCEPTIONS.read_text(encoding="utf-8"))))
    if rows[0] != ["met_id", "nom", "professions_reliees", "profession_officielle", "raison", "source", "date"]:
        raise RuntimeError(f"columns {rows[0]}")
    return rows[1:]


def fonctionnaires_seuls() -> set[str]:
    """The jobs Onisep's own file gives the status « fonctionnaire » (T-ITM.1) and no other."""
    p = ROOT / "data" / "sources" / "ONISEP-Fiches_Metiers.zip"
    if not p.exists():
        return set()
    with zipfile.ZipFile(p) as z:
        x = z.read(z.namelist()[0]).decode("utf-8")
    out = set()
    for bloc in re.split(r"(?=<identifiant>MET\.)", x)[1:]:
        st = re.search(r"<statuts>(.*?)</statuts>", bloc, re.S)
        if st and set(re.findall(r"T-ITM\.\d+", st.group(1))) == {"T-ITM.1"}:
            out.add(re.match(r"<identifiant>(MET\.\d+)", bloc).group(1))
    return out


def acces_courts() -> set[str]:
    """The jobs whose entry level in Onisep's own file is below bac + 3 (sans diplôme, CAP, bac, bac + 1, bac + 2)."""
    p = ROOT / "data" / "sources" / "ONISEP-Fiches_Metiers.zip"
    if not p.exists():
        return set()
    with zipfile.ZipFile(p) as z:
        x = z.read(z.namelist()[0]).decode("utf-8")
    out = set()
    for bloc in re.split(r"(?=<identifiant>MET\.)", x)[1:]:
        niv = re.search(r"<niveau_acces_min>.*?<libelle>(.*?)</libelle>", bloc, re.S)
        if niv and not re.search(r"bac \+ [3-9]", niv.group(1)):
            out.add(re.match(r"<identifiant>(MET\.\d+)", bloc).group(1))
    return out


def _codes_v(*faps):
    return [{"rome": "X", "origine": "onisep", "fap2009": [{"code": f} for f in faps]}]


@check("SM10 whose salary: the table of exceptions re-derived, withheld only on the professions it was read with, every other figure untouched")
def sm10(c: Ctx):
    bad, n = [], 0
    rows = own_exceptions()
    ese = {**own_list("insee_pcs_pcs2003_liste_n4.xls.gz"), **own_list("insee_pcs_PCS-ESE_2017_Liste.xls.gz")}
    if len({r[0] for r in rows}) != len(rows) or len(rows) < 50:
        bad.append(f"{len(rows)} lines, a job twice or a short table")
    for mid, nom, lues, off, raison, source, date in rows:
        if not re.fullmatch(r"MET\.\d+", mid) or not nom or not source or not re.fullmatch(r"20\d\d-\d\d-\d\d", date) or len(raison.split()) < 6:
            bad.append(f"{mid}: a line without its name, reason, source or date")
        if not lues or any(p not in ese for p in lues.split()) or (off and (off not in ese or off in lues.split())):
            bad.append(f"{mid}: codes {lues!r} / {off!r} not Insee's, or the job's own profession is one it reaches")
        w = _racines(nom)[:1]
        if w and w[0] not in {_racine(g) for g in GENERIQUES} and mid not in MOT_LU and any(w[0] in _racines(ese.get(p)) for p in lues.split()):
            bad.append(f"{mid} {nom}: withheld although a profession reached carries its own name")
    table = {r[0]: set(r[2].split()) for r in rows}
    if set(table) != RETIRES:
        bad.append(f"the jobs withheld are not the ones read: missing {sorted(RETIRES - set(table))[:4]}, in excess {sorted(set(table) - RETIRES)[:4]}")
    if {r[0]: r[3] for r in rows if r[3]} != {m: p for p, ids in PROPRES.items() for m in ids.split()}:
        bad.append("a job's own profession is not the one read")
    if SM.exceptions() != {r[0]: (frozenset(r[2].split()), r[3]) for r in rows}:
        bad.append("exceptions() is not the file")
    if not c.real:                                     # V0Z60 reaches 431A, 311C and (split 342E) 342F
        saved = SM.exceptions
        try:
            for lues, want in ((frozenset({"431A", "311C", "342F"}), "autre_profession"), (frozenset({"431A", "311C", "342F", "999Z"}), "autre_profession"),
                               (frozenset({"431A"}), "ok"), (frozenset({"999Z"}), "ok"), (frozenset(), "ok")):
                SM.exceptions = lambda lues=lues: {"MET.1": (lues, "311C")}
                n += 1
                ref, b = SM.for_codes(c.con, _codes_v("V0Z60")), SM.for_metier(c.con, "MET.1", _codes_v("V0Z60"), ("infirmier",))
                if b["status"] != want:
                    bad.append(f"read with {sorted(lues)}: {b['status']}, not {want}")
                figures = (b["fourchette"]["prive"], b["fourchette"]["public"], b["fourchette_moins_30"], b["fourchette_moins_30_public"])
                if want == "ok" and figures != (ref["fourchette"]["prive"], ref["fourchette"]["public"], ref["fourchette_moins_30"], ref["fourchette_moins_30_public"]):
                    bad.append("an exception that does not hold changed a figure")
                if want != "ok" and any(figures):
                    bad.append("a headline sent for another job's profession")
                if [p["pcs"] for p in b["professions"]] != [p["pcs"] for p in ref["professions"]]:
                    bad.append("the professions reached are not all sent")
                if [p["pcs"] for p in b["a_son_compte"]] != (["311C"] if want != "ok" else [p["pcs"] for p in ref["a_son_compte"]]) or len(ref["a_son_compte"]) < 2:
                    bad.append("own account: not the job's own profession alone")
                if SM.for_metier(c.con, "MET.2", _codes_v("V0Z60"), ())["status"] != "ok":
                    bad.append("another job withheld")
            SM.exceptions = lambda: {"MET.1": (frozenset({"431A", "311C", "342F"}), "")}
            if SM.for_metier(c.con, "MET.1", _codes_v("V0Z60"), ())["a_son_compte"]:
                bad.append("own account said of a job without a profession of its own")
            SM.exceptions = lambda: {}
            c.con.execute("INSERT INTO core.salaire_fap_pcs VALUES ('U1Z80', '424A', 'x'), ('U1Z81', '431A', 'x')")
            c.con.execute("INSERT INTO core.salaire_pcs VALUES ('prive', '424A', 'Sportifs professionnels', 2025, 3000, 3100, 5, 2)")
            b = SM.for_metier(c.con, "MET.3", _codes_v("U1Z80"), ("footballeur",))
            if b["professions"][0]["libelle"] != "Moniteurs et éducateurs sportifs, sportifs professionnels" or "sportifs professionnels" not in b["professions"][0].get("note", ""):
                bad.append("424A: the professional players not said")
            for noms, want in ((("infirmier/ère", "infirmier", "infirmière"), True), (("Infirmiers (salariés)",), True), (("infirmier de bloc",), False),
                               (("",), False), ((None,), False), (("",), False)):
                b = SM.for_metier(c.con, "MET.3", _codes_v("U1Z81"), noms)
                if b["nom_propre"] is not want:
                    bad.append(f"nom_propre of {noms}: {b['nom_propre']}")
            if SM.for_metier(c.con, "MET.3", _codes_v("V0Z60"), ("infirmier",))["nom_propre"]:
                bad.append("several professions read as the job's own name")
        finally:
            SM.exceptions = saved
            c.con.execute("DELETE FROM core.salaire_fap_pcs WHERE fap2009 IN ('U1Z80', 'U1Z81')")
            c.con.execute("DELETE FROM core.salaire_pcs WHERE pcs = '424A'")
        chemin, f = SM.EXCEPTIONS, SM.exceptions.__wrapped__
        try:
            SM.EXCEPTIONS = c.tmp / "absent.csv"
            if f() != {}:
                bad.append("a missing table withholds something")
        finally:
            SM.EXCEPTIONS = chemin
        return not bad, f"{len(rows)} lines, {n} crafted cases; {bad[:3]}"
    from suptracker import metiers as MT
    pairs, paid = own_fap_pcs(), {p for (p,) in c.con.execute("SELECT DISTINCT pcs FROM core.salaire_pcs").fetchall()}
    # the job's codes, joined here: Onisep's ROME codes, else the ones found from its name (nomenclatures.for_metier's rule)
    romes, titres, fap = {}, {}, {}
    for d, q in ((romes, "SELECT met_id, rome FROM core.onisep_metier_rome"), (titres, "SELECT met_id, rome FROM core.nomen_metier_rome_titre"),
                 (fap, "SELECT DISTINCT rome, fap2009 FROM core.nomen_rome_fap2009")):
        for k, v in c.con.execute(q).fetchall():
            d.setdefault(k, set()).add(v)
    agents, publics = fonctionnaires_seuls(), {p for (p,) in c.con.execute("SELECT DISTINCT pcs FROM core.salaire_pcs WHERE secteur = 'public'").fetchall()}
    if len(agents) < 50 or not AGENTS_LUS <= agents:
        bad.append(f"Onisep's civil servants not read: {len(agents)}")
    courts = acces_courts()
    if len(courts) < 300:
        bad.append(f"Onisep's entry levels not read: {len(courts)}")
    propre = {r[0]: r[3] for r in rows}
    genres, vus, new, c.servis, c.lies, c.blocs = MT._genres(c.con), set(), [], [], [], {}
    for mid, nom in c.con.execute("SELECT met_id, nom FROM core.onisep_metier ORDER BY met_id").fetchall():
        siens, orig = romes.get(mid, set()), "onisep"
        if not any(r in fap for r in siens):
            siens, orig = titres.get(mid, set()), "titre"
        faps = {f for r in siens for f in fap.get(r, ())}
        codes = [{"rome": r, "origine": orig, "fap2009": [{"code": f} for f in sorted(fap.get(r, ()))]} for r in sorted(siens)]
        reached = {t for f, p in pairs if f in faps for t in (SM.PCS_ESE_SPLITS.get(p) or (p,)) if t in paid}
        ref = SM.for_codes(c.con, codes)
        lire, SM.for_codes = SM.for_codes, lambda _con, _codes, ref=ref: ref          # read once per job
        try:
            b = c.blocs[mid] = SM.for_metier(c.con, mid, codes, (nom, *genres.get(mid, (None, None))))
            if mid in SOLDES_LUS or mid in DROIT_LUS:   # SM18 and SM19 read their own block; here, what the page falls back on without their tables
                siennes, SM.soldes, SM.droit = (SM.soldes, SM.droit), dict, dict
                try:
                    b = SM.for_metier(c.con, mid, codes, (nom, *genres.get(mid, (None, None))))
                finally:
                    SM.soldes, SM.droit = siennes
                if b and b["status"] != "autre_profession":
                    bad.append(f"{mid} {nom}: without its own table, {b['status']}")
        finally:
            SM.for_codes = lire
        if mid in LIENS_LUS:                           # linked by Insee's titles: SM15 reads their figures again
            c.lies.append((mid, nom, reached, b))
            if mid in table:
                bad.append(f"{mid} {nom}: linked and withheld")
            continue
        if not reached:
            if mid in table or (b and b["status"] == "autre_profession"):
                bad.append(f"{mid}: withheld with no profession")
            continue
        n += 1
        c.servis.append((mid, nom, reached, b))
        hors = mid in table and reached <= table[mid]
        if (b["status"] == "autre_profession") != hors:
            bad.append(f"{mid} {nom}: {b['status']}, professions {sorted(reached)}")
        if mid in agents and not reached & publics and mid not in AGENTS_LUS and b["status"] == "ok":
            bad.append(f"{mid} {nom}: a civil servant under the salary of private employees")
        if mid in table:
            vus.add(mid)
            if [p["pcs"] for p in b["a_son_compte"]] != [p["pcs"] for p in ref["a_son_compte"] if p["pcs"] == propre[mid]]:
                bad.append(f"{mid} {nom}: own account, not the job's own profession")
            if re.sub(r"\W", "", next(r[1] for r in rows if r[0] == mid)) != re.sub(r"\W", "", nom) or reached != table[mid]:
                bad.append(f"{mid} {nom}: not the job or not the professions of its line")
            continue
        if mid in courts and mid not in NIVEAU_LUS and all(p[0] in "23" and p[:3] != "354" for p in reached):
            bad.append(f"{mid} {nom}: entered below bac + 3, under the salary of managers alone, never read")
        sans = "fourchette_moins_30_public" if any(mid in ids for ids in JEUNES_SIENS.values()) else None      # its own profession's is not shown: none of the others' (SM20)
        if any(b[k] != (None if k == sans or mid in JEUNES_ABSENTS_LUS and k != "fourchette" else ref[k]) for k in ("fourchette", "fourchette_moins_30", "fourchette_moins_30_public")):
            bad.append(f"{mid} {nom}: a figure changed")
        if [p["libelle"] for p in b["professions"] if p["pcs"] != "424A"] != [p["libelle"] for p in ref["professions"] if p["pcs"] != "424A"]:
            bad.append(f"{mid} {nom}: a label changed")
        w = _racines((genres.get(mid) or (nom,))[0] or nom)[:1]
        atteints = {x for p in b["professions"] for x in _racines(p["libelle"]) + _racines(ese.get(p["pcs"], ""))}
        if w and w[0] not in {_racine(g) for g in GENERIQUES} and w[0] not in atteints \
                and any(w[0] in _racines(lab) for p, lab in ese.items() if p not in reached) and mid not in LUS:
            new.append(f"{mid} {nom}")
    if vus != set(table):
        bad.append(f"lines for no job of the catalogue: {sorted(set(table) - vus)[:4]}")
    if new:
        bad.append(f"{len(new)} jobs named by a profession they do not reach, never read: {new}")
    return not bad and n > 900, f"{n} jobs, {len(vus)} withheld; {bad[:3]}"


def _prof(pcs, lib, moy, m30=None, public=None, note=None, public30=None):
    p = {"pcs": pcs, "libelle": lib}
    if moy is not None:
        p["prive"] = {"annee": 2025, "moyenne": moy, "moins_30": m30, "eqtp": 10}
    if public is not None:
        p["public"] = {"annee": 2024, "moyenne": public, "moins_30": public30, "eqtp": 10}
    return {**p, **({"note": note} if note else {})}


def jeunes_du_metier(profs: list, s: str) -> list | None:
    """This red team's own rule: the lowest and the highest under-30 mean of the sector; none when several professions share a single one."""
    des = [p[s].get("moins_30") for p in profs if p.get(s)]
    lus = sorted(x for x in des if x is not None)
    return [lus[0], lus[-1]] if lus and (len(lus) > 1 or len(des) == 1) else None


def _bloc(profs, status="ok", **kw):
    def span(s, k="moyenne"):
        v = [p[s][k] for p in profs if p.get(s) and p[s].get(k) is not None]
        return [min(v), max(v)] if v and status == "ok" else None
    return {"status": status, "moins_sur": False, "professions": profs, "sans_chiffre": [],
            "a_son_compte": [{"pcs": "312A", "libelle": "Avocats libéraux"}] if status == "ok" else [],
            "annees": {"prive": 2025, "public": 2024}, "fourchette": {"prive": span("prive"), "public": span("public")},
            "fourchette_moins_30": status == "ok" and jeunes_du_metier(profs, "prive") or None, "fourchette_moins_30_public": status == "ok" and jeunes_du_metier(profs, "public") or None, **kw}


@check("SM11 whose salary, on the page and in the tile: another job's figure folded, the profession named, the players said, all escaped")
def sm11(c: Ctx):
    note = "Les sportifs professionnels y sont comptés avec les éducateurs sportifs."
    cas = {"autre1": _bloc([_prof("312A", f"Avocats {HOSTILE}", 5165, 1642)], "autre_profession"),
           "autre3": _bloc([_prof("531A", f"Policiers {HOSTILE}", 2600), _prof("533A", "Pompiers", 2700), _prof("531C", "Surveillants", 2800)], "autre_profession",
                           sans_chiffre=[{"pcs": "532A", "libelle": f"Gendarmes {HOSTILE}"}]),
           "compte": _bloc([_prof("312A", "Avocats", 5165, 1642)], "autre_profession", a_son_compte=[{"pcs": "312B", "libelle": f"Notaires {HOSTILE}"}]),
           "moins_sur": _bloc([_prof("372E", "Juristes", 4327, 2711)], nom_propre=False, moins_sur=True),
           "nommee": _bloc([_prof("372E", f"Juristes {HOSTILE}", 4327, 2711)], nom_propre=False),
           "ancien": _bloc([_prof("372E", "Juristes", 4327, 2711)]),
           "propre": _bloc([_prof("465C", "Photographes", 2100, 1700)], nom_propre=True),
           "propre_public": _bloc([_prof("422D", "Conseillers", None, public=3146)], nom_propre=True),
           "sport": _bloc([_prof("424A", "Moniteurs et éducateurs sportifs, sportifs professionnels", 3294, 3335, note=note + HOSTILE)], nom_propre=False),
           "plusieurs": _bloc([_prof("A", f"Milieu {HOSTILE}", 3000), _prof("B", f"Haut {HOSTILE}", 4000, note=note), _prof("C", f"Bas {HOSTILE}", 2000), _prof("D", "Public", None, public=9000)], nom_propre=False),
           "public": _bloc([_prof("A", "Haut", None, public=3000), _prof("B", "Bas", None, public=2000)], nom_propre=False),
           "un_prive": _bloc([_prof("A", "Seul", 3000), _prof("B", "Public", None, public=2000)], nom_propre=False),
           "egales": _bloc([_prof("A", "Une", 3000), _prof("B", "Deux", 3000)], nom_propre=False),
           "deux": _bloc([_prof("422E", f"Surveillants {HOSTILE}", 1845, 1676, public=1565), _prof("422D", f"Conseillers {HOSTILE}", None, public=3146)], nom_propre=False,
                         ouverture=[{"secteur": "public", "pcs": ["422D"]}, {"secteur": "prive", "pcs": ["422E"]}]),
           "etendue": _bloc([_prof("A", "Contractuels", 2504, 2022, public=2558), _prof("B", "Bas", None, public=2392), _prof("C", "Milieu", None, public=3314), _prof("D", "Haut", None, public=3437)],
                            nom_propre=False, moins_sur=True, ouverture=[{"secteur": "public", "pcs": ["B", "D"]}, {"secteur": "prive", "pcs": ["A"]}]),
           "meme": _bloc([_prof("422E", "Surveillants", 1845, 1676, public=1565), _prof("422D", "Conseillers", None, public=3146)], nom_propre=False,
                         ouverture=[{"secteur": "public", "pcs": ["422E"]}, {"secteur": "prive", "pcs": ["422E"]}]),
           "memes_publics": _bloc([_prof("A", "Seul", 3000), _prof("B", "Une", None, public=2000), _prof("C", "Autre", None, public=2000)], nom_propre=False,
                                  ouverture=[{"secteur": "prive", "pcs": ["A"]}, {"secteur": "public", "pcs": ["B", "C"]}])}
    prog = defs(c.js, NAMES) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
      const tile = (tab, label, value, note) => `${value}|${note}`;
      for (const k of Object.keys(D)) out[k] = [metierSalairesCard(D[k]), metierSalaireTile({ salaires: D[k] }, tile)];
      process.stdout.write(JSON.stringify(out));"""
    out = node(prog, cas)
    if out is None:
        return True, "node absent: not run"
    bad = []
    def clair(h):
        return " ".join(re.sub(r"<[^>]+>", " ", h).replace("\u00a0", " ").replace("\u202f", " ").split())
    if "<img" in json.dumps(out):
        bad.append("a hostile label printed raw")
    for k, lead, tuile in (("autre1", "», qui est un autre métier.", "est celui d'un autre métier"),
                           ("autre3", "relient ce métier à 3 professions, qui sont d'autres métiers", "sont ceux d'autres métiers")):
        page, t = out[k]
        vu, plie = page.split("<details", 1)
        if re.search(r"<details[^>]*\sopen\b", page):
            bad.append(f"{k}: a fold open by default")
        nb = len(cas[k]["professions"])
        if ("Voir le salaire de cette autre profession" in page) != (nb == 1) or ("Voir les salaires de ces autres professions" in page) != (nb > 1):
            bad.append(f"{k}: the folded list's title does not say one or several")
        if "Pas de salaire affiché : les tables officielles relient ce métier à" not in clair(vu) or lead not in clair(vu) or "€" in vu:
            bad.append(f"{k}: the sentence missing, or a figure before the fold: {clair(vu)[:160]}")
        if "€" in t or not t.startswith("—|") or tuile not in t:
            bad.append(f"{k}: the tile {t[:120]}")
        if plie.count("<details") != len(cas[k]["sans_chiffre"]) or ("Gendarmes" in plie) != bool(cas[k]["sans_chiffre"]) or "€" not in plie or "pas ce que vous gagnerez" not in clair(plie) or "Source : Insee" not in plie:
            bad.append(f"{k}: the folded figures without their caveats or their source")
        if "travaillent à leur compte" in clair(page):
            bad.append(f"{k}: an own-account sentence about another job's family")
    page = out["compte"][0]
    if "travaillent à leur compte" not in clair(page) or "« Avocats »" not in clair(page) or "Notaires" not in clair(page) or "ces chiffres ne comptent" in page:
        bad.append("compte: the job's own profession « à son compte » not said")
    if "lien moins sûr" not in out["moins_sur"][1] or "lien moins sûr" in out["nommee"][1]:
        bad.append("the tile does not say that the link is less sure")
    for k in ("nommee", "ancien"):
        page, t = out[k]
        if "C'est la moyenne de la profession « Juristes" not in clair(page) or "moyenne de la profession « Juristes" not in clair(t) or "selon la profession" in page:
            bad.append(f"{k}: the profession not named beside the figure")
    page, t = out["propre"]
    if "sal-qui" in page or "« Photographes" in clair(page) or "Photographes" in t or not re.search(r"2\D100\D€", t):
        bad.append("the job's own name named again, or its figure lost")
    page, t = out["sport"]
    if clair(page).count(note) != 1 or "sportifs professionnels" not in t or clair(page).index(note) > clair(page).index("emplois à temps plein"):
        bad.append("the professional players not said beside the figure")
    page, t = out["plusieurs"]
    m = re.search(r"Le chiffre le plus bas : « (\w+).*?Le plus haut : « (\w+)", clair(page))
    if not m or m.groups() != ("Bas", "Haut") or "moyennes de 4 professions reliées à ce métier" not in clair(t) or note not in clair(page):
        bad.append(f"several professions: lowest and highest {m and m.groups()}")
    m = re.search(r"Le chiffre le plus bas : « (\w+).*?Le plus haut : « (\w+)", clair(out["public"][0]))
    if not m or m.groups() != ("Bas", "Haut"):
        bad.append("public only: lowest and highest")
    if "Ce chiffre est la moyenne de la profession « Seul »" not in clair(out["un_prive"][0]):
        bad.append("one private figure among several professions not named")
    if "sal-qui" in out["egales"][0]:
        bad.append("« le plus bas » and « le plus haut » of two equal figures")
    # 31 December 2026: both sectors first, each with its profession and its year, in the order received; one figure depends on nothing
    toutes = "Le tableau donne toutes les professions reliées à ce métier."
    for k, dit, tuile in (
            ("deux", ["3 146 € net par mois en moyenne dans la fonction publique en 2024, pour la profession « Conseillers X ».",
                      "1 845 € net par mois en moyenne dans le privé en 2025, pour la profession « Surveillants X ». Pour les moins de 30 ans : 1 676 €."],
             "Fonction publique 2024 3 146 € Privé 2025 1 845 € Privé, moins de 30 ans 2025 1 676 € | net par mois, temps plein, moyennes (Insee). "
             "Fonction publique : « Conseillers X ». Privé : « Surveillants X »."),
            ("etendue", ["De 2 392 € à 3 437 € net par mois en moyenne dans la fonction publique en 2024, selon la profession. Le chiffre le plus bas : « Bas ». Le plus haut : « Haut ».",
                         "2 504 € net par mois en moyenne dans le privé en 2025, pour la profession « Contractuels ». Pour les moins de 30 ans : 2 022 €.", toutes],
             "Fonction publique 2024 2 392 à 3 437 € Privé 2025 2 504 € Privé, moins de 30 ans 2025 2 022 € | net par mois, temps plein, moyennes (Insee), lien moins sûr. "
             "Fonction publique : 4 professions. Privé : « Contractuels »."),
            ("meme", ["1 565 € net par mois en moyenne dans la fonction publique en 2024, pour la profession « Surveillants ».",
                      "1 845 € net par mois en moyenne dans le privé en 2025, pour la profession « Surveillants ». Pour les moins de 30 ans : 1 676 €.", toutes],
             "Fonction publique 2024 1 565 € Privé 2025 1 845 € Privé, moins de 30 ans 2025 1 676 € | net par mois, temps plein, moyennes de la profession « Surveillants » (Insee)"),
            ("memes_publics", ["3 000 € net par mois en moyenne dans le privé en 2025, pour la profession « Seul ».", "2 000 € net par mois en moyenne dans la fonction publique en 2024."],
             "Privé 2025 3 000 € Fonction publique 2024 2 000 € | net par mois, temps plein, moyennes (Insee). Privé : « Seul ». Fonction publique : 2 professions.")):
        def lu(h):
            return re.sub(r" ([.,])", r"\1", clair(h.replace("&lt;img src=x onerror=alert(1)&gt;", "X"))).replace("|", " | ").replace("  ", " ")
        page, t = out[k]
        avant = [lu(x) for x in re.findall(r"<p[^>]*>.*?</p>", page.split("<h2>", 1)[1].split('<p class="small sal-compte">')[0], re.S)]
        if avant != dit:
            bad.append(f"{k}: the page opens on {avant}")
        if lu(t) != tuile:
            bad.append(f"{k}: the tile {lu(t)}")
    for k in ("propre", "propre_public", "egales", "un_prive", "nommee"):
        if "selon la profession" in out[k][0]:
            bad.append(f"{k}: « selon la profession » beside a single figure")
    if any("selon la profession" not in out[k][0] for k in ("plusieurs", "public")):
        bad.append("« selon la profession » missing over several figures")
    if (sans := [k for k, x in cas.items() if x["status"] == "ok" and "(Insee)" not in out[k][1]]):
        bad.append(f"the source left out of the tile: {sans}")
    # each figure under its own sector's year, in the tab and in the tile; the tile keeps the under-30 and the public lines
    for x, phrase in ((out["public"][0], "fonction publique en 2024."), (out["plusieurs"][0], "salariés du privé en 2025."), (out["plusieurs"][1], "Privé 2025 2 000 à 4 000 €"),
                      (out["plusieurs"][1], "Fonction publique 2024 9 000 €"), (out["nommee"][1], "Privé, moins de 30 ans 2025 2 711 €")):
        if phrase not in clair(x):
            bad.append(f"not said: {phrase} in {clair(x)[:160]}")
    for k, (page, _t) in out.items():                                    # 30 words a sentence, the quoted official labels aside
        for x in re.findall(r'<p class="[^"]*sal-(?:qui|autre|ouvre|toutes)[^"]*">(.*?)</p>', page, re.S):
            for ph in re.split(r"(?<=[.!?;])\s", re.sub(r"« [^»]* »", "X", clair(x))):
                if len(ph.split()) > 30:
                    bad.append(f"{k}: a long sentence: {ph[:80]}")
    return not bad, f"{bad[:4]}"


# The jobs whose several professions share one private figure, read one by one on 2026-12-31 (Onisep's sheet beside Insee's names): the profession
# their page opens on. "": two professions or more, none closer than another.
PREMIERES_LUES = {"": "MET.423 MET.766", "341A": "MET.43 MET.51 MET.85 MET.890", "372F": "MET.172 MET.340 MET.583 MET.788", "422B": "MET.431", "422D": "MET.278",
                  "422E": "MET.7829 MET.7831", "425A": "MET.44 MET.108 MET.563 MET.639 MET.8176", "625B": "MET.507 MET.8082"}
# Onisep's other names of these jobs that are a word of ANOTHER trade in an Insee label: a school's « surveillant » is no prison officer, a library's
# « magasinier » no storekeeper.
HOMONYMES = {"MET.7831": "surveillant", "MET.8176": "magasinier"}


def noms_ailleurs(noms: dict, rows: list, ese: dict, paid: set) -> list:
    """A line whose job, or one of Onisep's other names for it, is named by a PUBLISHED profession the job does not reach, when its reason does not
    give that profession's code (a library director opened on the « Sous-bibliothécaires » although 351A counts the « Bibliothécaires »)."""
    out, vagues = [], {_racine(g) for g in GENERIQUES}
    for mid, nom, lues, _une, raison, *_ in rows:
        mots = {w[0] for n in (nom, *noms.get(mid, ())) if (w := _racines(n)) and w[0] not in vagues} - {_racine(HOMONYMES.get(mid, ""))}
        out += [f"{mid} {nom}: {p} carries its name, and the reason does not say so" for p in sorted(paid - set(lues.split()))
                if mots & set(_racines(ese.get(p))) and p not in raison]
    return out


def autres_noms() -> dict:
    """{job: Onisep's other names for it}, from its own file."""
    p = ROOT / "data" / "sources" / "ONISEP-Fiches_Metiers.zip"
    if not p.exists():
        return {}
    with zipfile.ZipFile(p) as z:
        x = z.read(z.namelist()[0]).decode("utf-8")
    out = {}
    for bloc in re.split(r"(?=<identifiant>MET\.)", x)[1:]:
        s = re.search(r"<synonymes>(.*?)</synonymes>", bloc, re.S)
        out[re.match(r"<identifiant>(MET\.\d+)", bloc).group(1)] = re.findall(r"<nom_metier>(.*?)</nom_metier>", s.group(1)) if s else []
    return out


def mots(phrase: str) -> int:
    """The words of a sentence as read: a figure (« 2 342 € ») is one, a sign none, the profession's official name counted in full."""
    return len(re.findall(r"\w[\w'’.-]*", re.sub(r"(?<=\d)\s+(?=\d{3}\b)", "", re.sub(r"(?<=\d)[\u00a0\u202f](?=\d)", "", phrase))))


@check("SM12 both sectors first: one private figure among several professions never stands alone, the closest profession's sector in front")
def sm12(c: Ctx):
    bad = []
    rows = list(csv.reader(io.StringIO(SM.PREMIERES.read_text(encoding="utf-8"))))
    if rows[0] != ["met_id", "nom", "professions_reliees", "profession_premiere", "raison", "source", "date"]:
        return False, f"columns {rows[0]}"
    rows, attendu = rows[1:], {m: p for p, ids in PREMIERES_LUES.items() for m in ids.split()}
    if {r[0]: r[3] for r in rows} != attendu or len(rows) != len(attendu):
        bad.append("the table is not what was read")
    for mid, nom, lues, une, raison, source, date in rows:
        if not nom or not source or not re.fullmatch(r"20\d\d-\d\d-\d\d", date) or len(raison.split()) < 6 or len(lues.split()) < 2 or (une and une not in lues.split()):
            bad.append(f"{mid}: a line without its name, reason, source or date, or a profession the job does not reach")
    if SM.premieres() != {r[0]: (frozenset(r[2].split()), r[3]) for r in rows}:
        bad.append("premieres() is not the file")
    # the fault of the first version, always read again: MET.136 on this table, with a reason that does not name 351A
    faute = [["MET.136", "directeur/trice de bibliothèque-médiathèque", "372F 425A", "425A", "La seule profession reliée qui nomme les bibliothèques.", "", ""]]
    label = {"351A": "Bibliothécaires, archivistes, conservateurs et autres cadres du patrimoine", "372F": "Cadres de la documentation"}
    if not noms_ailleurs({"MET.136": ["bibliothécaire"]}, faute, label, set(label)) or noms_ailleurs({}, faute, label, set(label)):
        bad.append("a published profession that carries a job's other name goes by unread")
    if not c.real:
        def p(pcs, prive=None, public=None):
            return {"pcs": pcs, "libelle": pcs, **({"prive": {"annee": 2025, "moyenne": prive[0], "eqtp": prive[1]}} if prive else {}),
                    **({"public": {"annee": 2024, "moyenne": public[0], "eqtp": public[1]}} if public else {})}
        surv, cpe, tiers = p("S", (1845, 20), (1565, 50)), p("C", None, (3146, 12)), p("T", None, (900, 1))
        saved = SM.premieres
        try:
            for lues, une, profs, want in (
                    ("S C", "C", [surv, cpe], [("public", ["C"]), ("prive", ["S"])]), ("S C", "S", [surv, cpe], [("public", ["S"]), ("prive", ["S"])]),
                    ("S C", "", [surv, cpe], [("public", ["S", "C"]), ("prive", ["S"])]), ("S C", "C", [surv, cpe, tiers], [("public", ["T", "C"]), ("prive", ["S"])]),
                    ("S C T", "C", [surv, cpe, tiers], [("public", ["C"]), ("prive", ["S"])]), ("D B", "D", [p("D", (3700, 4)), p("B", None, (2299, 13))], [("prive", ["D"]), ("public", ["B"])]),
                    ("D B", "", [p("D", (3700, 40)), p("B", None, (2299, 13))], [("prive", ["D"]), ("public", ["B"])]),
                    ("S C", "C", [surv, p("C", (3000, 1), (3146, 12))], None), ("S", "S", [surv], None), ("C T", "C", [cpe, tiers], None), ("D C", "D", [p("D", (3700, 4)), p("C")], None)):
                SM.premieres = lambda lues=lues, une=une: {"MET.1": (frozenset(lues.split()), une)}
                got = SM.ouverture("MET.1", profs)
                if (got and [(x["secteur"], x["pcs"]) for x in got]) != want:
                    bad.append(f"{[q['pcs'] for q in profs]} read with {lues!r}, closest {une!r}: {got}")
            # through for_metier, on the crafted warehouse: two professions of one family, one private figure
            SM.premieres = lambda: {"MET.4": (frozenset({"901A", "902A"}), "902A")}
            c.con.execute("INSERT INTO core.salaire_fap_pcs VALUES ('U1Z82', '901A', 'x'), ('U1Z82', '902A', 'x')")
            c.con.execute("INSERT INTO core.salaire_pcs VALUES ('prive', '901A', 'Une', 2025, 1800, 1700, 5, 2), ('public', '902A', 'Deux', 2024, 3100, NULL, 5, NULL)")
            b = SM.for_metier(c.con, "MET.4", _codes_v("U1Z82"), ("deux",))
            if b.get("ouverture") != [{"secteur": "public", "pcs": ["902A"]}, {"secteur": "prive", "pcs": ["901A"]}]:
                bad.append(f"for_metier: {b.get('ouverture')}")
        finally:
            SM.premieres = saved
            c.con.execute("DELETE FROM core.salaire_fap_pcs WHERE fap2009 = 'U1Z82'")
            c.con.execute("DELETE FROM core.salaire_pcs WHERE pcs IN ('901A', '902A')")
        return not bad, f"{len(rows)} lines, 12 crafted cases; {bad[:3]}"
    if len(getattr(c, "servis", [])) < 900:
        return False, "the catalogue was not read by SM10"
    paie: dict = {"prive": {}, "public": {}}
    for s, pcs, m, e in c.con.execute("SELECT secteur, pcs, moyenne, eqtp FROM core.salaire_pcs").fetchall():
        paie[s][pcs] = (m, e or 0)
    lignes, vus, ouverts = {r[0]: r for r in rows}, set(), {}
    noms = autres_noms()
    if len(noms) < 900 or "bibliothécaire" not in noms.get("MET.136", ()):
        bad.append(f"Onisep's other names not read: {len(noms)}")
    ese = {**own_list("insee_pcs_pcs2003_liste_n4.xls.gz"), **own_list("insee_pcs_PCS-ESE_2017_Liste.xls.gz")}
    bad += noms_ailleurs(noms, rows, ese, set(paie["prive"]) | set(paie["public"]))
    def debuts(x):
        return {w[:6] for w in re.findall(r"[a-z]{4,}", " ".join(_brut(x)))}
    for mid, nom, reached, b in c.servis:
        seul = b["status"] == "ok" and len(reached) > 1 and len(reached & set(paie["prive"])) == 1 and bool(reached & set(paie["public"]))
        if bool(b.get("ouverture")) != seul:
            bad.append(f"{mid} {nom}: opened on both sectors: {bool(b.get('ouverture'))}, expected {seul}")
        if not seul:
            continue
        vus.add(mid)
        if mid not in lignes or set(lignes[mid][2].split()) != reached or lignes[mid][1] != nom:
            bad.append(f"{mid} {nom}: never read, or read with other professions than {sorted(reached)}")
            continue
        ouverts[mid] = b
        une = attendu.get(mid, "")
        # a job of two words or more whose words are all in the name of ONE profession it reaches: that profession, and no other
        siens = [q for q in reached if len(debuts(nom)) > 1 and debuts(nom) <= debuts(next(x["libelle"] for x in b["professions"] if x["pcs"] == q))]
        if len(siens) == 1 and une != siens[0]:
            bad.append(f"{mid} {nom}: carries the name of {siens[0]}, opened on {une!r}")
        got = [(x["secteur"], x["pcs"]) for x in b["ouverture"]]
        if sorted(s for s, _p in got) != ["prive", "public"] or (une and une not in got[0][1]):
            bad.append(f"{mid} {nom}: opens on {got}, not on {une}")
        for s, pcs in got:
            ici = sorted((paie[s][q][0], q) for q in reached if q in paie[s])
            if pcs != ([une] if une in {q for _m, q in ici} else [ici[0][1]] if len(ici) == 1 else [ici[0][1], ici[-1][1]]):
                bad.append(f"{mid} {nom}: {s} quotes {pcs}")
        poids = [sum(paie[s][q][1] for q in ([une] if une in paie[s] else reached) if q in paie[s]) for s, _p in got]
        if (not une or all(une in paie[s] for s in paie)) and poids[0] < poids[1]:
            bad.append(f"{mid} {nom}: the sector with the fewest jobs first")
    if vus != set(lignes):
        bad.append(f"lines for no such job: {sorted(set(lignes) - vus)[:4]}")
    # the sentences as a student reads them, the official names counted in full: 30 words at most
    pages = node(defs(c.js, NAMES) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify(Object.fromEntries(Object.entries(D).map(([k, x]) => [k, salOuverture(x)]))));""", ouverts) or {}
    for mid, h in pages.items():
        for p in re.findall(r"<p[^>]*>(.*?)</p>", h, re.S):
            for ph in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", re.sub(r"<[^>]+>", "", p)):
                if mots(ph) > 30:
                    bad.append(f"{mid}: {mots(ph)} words: {ph}")
    return not bad, f"{len(vus)} jobs with one private figure among several professions; {bad[:3]}"


def _brut(x: str) -> list[str]:
    import unicodedata
    return re.findall(r"[a-z]+", unicodedata.normalize("NFKD", (x or "").replace("œ", "oe")).encode("ascii", "ignore").decode().lower())


SERVIES = ("data/metiers/salaires_moins_30_absents.csv", "data/metiers/salaires_moins_30_retires.csv", "data/metiers/soldes_metiers.csv", "data/metiers/soldes_categories.csv", "data/metiers/revenus_droit.csv", "data/metiers/salaires_exceptions.csv", "data/metiers/salaires_premieres.csv", "data/metiers/salaires_liens.csv", "data/metiers/salaires_debutant.csv", "data/apres/paires.csv", "data/apres/acces.csv", "data/embauches/metiers.json")


def tables_ailleurs(avant: str = "") -> list:
    """The tables a page reads, asked by a new process whose SUPTRACKER_DATA is an empty folder: [] when all answer."""
    prog = f"""
from suptracker import config
{avant}
from suptracker import apres, embauches, salaires_metier as SM
import json
n = {{}}
for k, f in (("exceptions", SM.exceptions), ("premieres", SM.premieres), ("liens", SM.liens), ("debutants", SM.debutants), ("soldes", lambda: [m for m, r in SM.soldes().items() if r["lignes"]]), ("droit", SM.droit), ("jeunes_retires", lambda: SM.jeunes_retires() or {{}}), ("jeunes_absents", SM.jeunes_absents), ("paires", apres.paires), ("acces", apres.acces), ("embauches", embauches._donnees)):
    try:
        n[k] = len(f())
    except OSError:
        n[k] = 0
print(json.dumps(n))"""
    with tempfile.TemporaryDirectory(prefix="rt_salm_ailleurs_") as vide:
        r = subprocess.run([sys.executable, "-c", prog], cwd=str(ROOT), env={**os.environ, "SUPTRACKER_DATA": vide}, capture_output=True, text=True, timeout=100)
    if r.returncode:
        return [r.stderr[-200:]]
    n = json.loads(r.stdout)
    return [k for k in ("exceptions", "premieres", "liens", "debutants", "soldes", "droit", "jeunes_retires", "jeunes_absents", "paires", "acces", "embauches") if not n.get(k)]


def docker_manque(docker: str, ignore: str) -> list:
    """The served tables the image leaves out: no COPY of the file or its folder to the same place, or a last matching .dockerignore line that drops it."""
    copies = dict(m.groups() for m in re.finditer(r"(?m)^COPY (data/\S+) \./(data/\S*)$", docker))
    out = []
    for f in SERVIES:
        copie = any((f == a and b in (f, f.rsplit("/", 1)[0] + "/")) or (f.startswith(a + "/") and b == a) for a, b in copies.items())
        dehors = False
        for ligne in (x.strip() for x in ignore.splitlines()):
            motif = ligne.lstrip("!").rstrip("/")
            if motif and not ligne.startswith("#") and (f == motif or f.startswith(motif + "/")):
                dehors = not ligne.startswith("!")
        if not copie or dehors:
            out.append(f)
    return out


@check("SM13 the tables a page reads stand next to the package: found with SUPTRACKER_DATA elsewhere, none missing or empty, all in the Docker image")
def sm13(c: Ctx):
    bad = [f"missing or empty: {f}" for f in SERVIES if not (ROOT / f).exists() or len((ROOT / f).read_text(encoding="utf-8").splitlines()) < 2 and not f.endswith(".json")]
    bad += [f"not read with SUPTRACKER_DATA elsewhere: {x}" for x in tables_ailleurs()]
    bad += [f"not in the Docker image: {x}" for x in docker_manque((ROOT / "Dockerfile").read_text(encoding="utf-8"), (ROOT / ".dockerignore").read_text(encoding="utf-8"))]
    return not bad, f"{len(SERVIES)} tables; {bad[:3]}"


TERRE, MER = "Les salariés des exploitations agricoles et forestières", "Les salariés des entreprises de pêche et d'aquaculture"


def reste(qui: str, n: int) -> str:
    return qui + " ne sont pas comptés dans " + ("ces chiffres." if n > 1 else "ce chiffre.")


@check("SM14 who the private file leaves out: no farm, forest or fishing activity in it, said beside their professions and nowhere else")
def sm14(c: Ctx):
    bad = []
    noms = r"agric|sylvic|forest|l'élevage|maraîch|viticult|pêch|aquacult"
    if c.real:
        data = sorted(c.dir.glob("prive_*_data.csv.gz"))[-1]
        meta = {(r["COD_VAR"], r["COD_MOD"]): r["LIB_MOD"] for r in csv.DictReader(io.StringIO(gzip.decompress(
            data.with_name(data.name.replace("_data.", "_metadata.")).read_bytes()).decode("utf-8-sig")), delimiter=";")}
        activites = {k: v for (var, k), v in meta.items() if var == "ACTIVITY"}
        par = {r["ACTIVITY"]: float(r["OBS_VALUE"]) for r in csv.DictReader(io.StringIO(gzip.decompress(data.read_bytes()).decode("utf-8-sig")), delimiter=";")
               if r["PCS_ESE"] == "_T" and r["DERA_MEASURE"] == SM.HEADCOUNT and all(r[k] == "_T" for k in ("AGE", "SEX", "NUMBER_EMPL", "WKTIME", "QUANTILE"))}
        total = par.pop("_T")
        if set(par) != set(activites) - {"_T"} or abs(sum(par.values()) - total) > 1 or any(re.search(r"agriculture|sylvi|pêche|ménages", v, re.I) for v in activites.values()):
            bad.append("the file counts the farms, or its activities do not add up to its total: the sentence would be false")
        payes = {p for (p,) in c.con.execute("SELECT pcs FROM core.salaire_pcs WHERE secteur = 'prive'").fetchall()}
        siennes = {p for p in payes if re.search(noms, meta.get(("PCS_ESE", p), ""), re.I)}
        if siennes != set(SM.HORS_CHAMP):
            bad.append(f"the farm, forest and fishing professions: {sorted(siennes ^ set(SM.HORS_CHAMP))}")
        if len(getattr(c, "servis", [])) < 900:
            return False, "the catalogue was not read by SM10"
        une = lignes = 0
        for mid, nom, _reached, b in c.servis + c.lies:
            prives = [p["pcs"] for p in b["professions"] if p.get("prive")]
            qui = [MER if p == "692A" else TERRE if p in siennes else None for p in prives]
            tous = len(set(qui)) == 1 and qui[0] is not None
            if [n for n in b.get("notes", []) if "ne sont pas comptés" in n] != ([reste(qui[0], len(prives))] if tous else []):
                bad.append(f"{mid} {nom}: {b.get('notes')}")
            rang = {p["pcs"]: p["note"] for p in b["professions"] if "ne sont pas comptés" in p.get("note", "")}
            if rang != ({} if tous else {p: reste(q, 1) for p, q in zip(prives, qui) if q}):
                bad.append(f"{mid} {nom}: rows {rang}")
            une, lignes = une + (b["status"] == "ok" and tous), lignes + (b["status"] == "ok" and bool(rang))
        return not bad and une > 20, f"{une} pages with the sentence beside their figures, {lignes} with it in a row; {bad[:3]}"
    c.con.execute("INSERT INTO core.salaire_fap_pcs VALUES ('A0Z01', '691B', 'x'), ('A0Z02', '691B', 'x'), ('A0Z02', '480A', 'x'), ('A0Z03', '692A', 'x'), "
                  "('A0Z04', '691B', 'x'), ('A0Z04', '431A', 'x'), ('A0Z05', '471A', 'x')")
    c.con.execute("INSERT INTO core.salaire_pcs VALUES ('prive', '691B', 'Ouvriers', 2025, 1789, 1569, 5, 2), ('prive', '480A', 'Contremaîtres', 2025, 2780, NULL, 5, 2), "
                  "('prive', '692A', 'Marins', 2025, 2146, NULL, 5, 2), ('public', '471A', 'Techniciens', 2024, 2805, NULL, 5, NULL)")
    try:
        for fap, notes, rangs in (("A0Z01", [reste(TERRE, 1)], {}), ("A0Z02", [reste(TERRE, 2)], {}), ("A0Z03", [reste(MER, 1)], {}), ("A0Z04", [], {"691B": reste(TERRE, 1)}),
                                  ("A0Z05", [], {}), ("V0Z60", [], {})):
            b = SM.for_metier(c.con, "MET.9", _codes_v(fap), ("x",))
            if b.get("notes") != notes or {p["pcs"]: p["note"] for p in b["professions"] if p.get("note")} != rangs:
                bad.append(f"{fap}: {b.get('notes')}, rows {[p.get('note') for p in b['professions']]}")
    finally:
        c.con.execute("DELETE FROM core.salaire_fap_pcs WHERE fap2009 LIKE 'A0Z0%'")
        c.con.execute("DELETE FROM core.salaire_pcs WHERE pcs IN ('691B', '480A', '692A', '471A')")
    berger = _bloc([_prof("691B", "Ouvriers", 1789)], nom_propre=False, notes=["Une phrase.", HOSTILE])
    out = node(defs(c.js, NAMES) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify(D.map(metierSalairesCard)));""", [berger, {**berger, "status": "autre_profession"}, {**berger, "notes": []}])
    if out is not None:
        if any("<img" in h for h in out) or any(h.count("Une phrase. &lt;img src=x onerror=alert(1)&gt;</p>") != 1 for h in out[:2]) or "sal-notes" in out[2]:
            bad.append("the sentence missing, twice, unescaped, or an empty line")
        elif out[0].index("Une phrase.") > out[0].index("<table") or not out[1].index("<details") < out[1].index("Une phrase.") < out[1].index("<table"):
            bad.append("the sentence is not beside the figures")
    return not bad, f"6 crafted jobs; {bad[:3]}"


@functools.lru_cache(maxsize=1)
def fiches_onisep() -> dict[str, str]:
    """{job: the words of its sheet}, from Onisep's own file."""
    p = ROOT / "data" / "sources" / "ONISEP-Fiches_Metiers.zip"
    if not p.exists():
        return {}
    with zipfile.ZipFile(p) as z:
        x = z.read(z.namelist()[0]).decode("utf-8")
    return {re.match(r"<identifiant>(MET\.\d+)", b).group(1): re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(b)).replace("’", "'"))
            for b in re.split(r"(?=<identifiant>MET\.)", x)[1:]}


def _phrases(x: str) -> list[str]:
    return [p for p in re.split(r"(?<=[.!?])\s+", x.strip()) if p]


@check("SM15 the jobs linked by Insee's titles: every line read again, its figures from Insee's files side by side, no salary at all without the table")
def sm15(c: Ctx):
    bad = []
    rows = list(csv.reader(io.StringIO(SM.LIENS.read_text(encoding="utf-8"))))
    if rows[0] != ["met_id", "nom", "professions", "secteur", "titres_insee", "note", "a_son_compte", "qui_a_son_compte", "moins_30", "source", "date"]:
        return False, f"columns {rows[0]}"
    rows, ese = rows[1:], own_list("insee_pcs_PCS-ESE_2017_Liste.xls.gz")
    menages = own_list("insee_pcs_pcs2003_liste_n4.xls.gz")
    if {r[0]: (r[3], r[2]) for r in rows} != LIENS_LUS or len(rows) != len(LIENS_LUS):
        bad.append("the lines are not the ones read")
    if {r[0] for r in rows} & (set(SM.exceptions()) | set(SM.premieres())):
        bad.append("a linked job is still in another table")
    fiches = fiches_onisep()
    for mid, nom, codes, _s, titres, note, compte, qui, m30, source, date in rows:
        codes, titres = codes.split(), titres.split(" | ")
        if set(codes) & set(LIENS_REFUSES.get(mid, "").split()) or any(p not in ese for p in codes) or len(set(codes)) != len(codes):
            bad.append(f"{mid} {nom}: a refused or unknown profession, {codes}")
        if len(titres) != len(codes) or not source.startswith("Insee") or not re.fullmatch(r"20\d\d-\d\d-\d\d", date):
            bad.append(f"{mid} {nom}: a profession without its title, or a line without its source or date")
        if mid in LIEN_AUTREMENT:
            if any(w.lower() not in fiches.get(mid, "").lower() for w in LIEN_AUTREMENT[mid]):
                bad.append(f"{mid} {nom}: Onisep's sheet does not say {LIEN_AUTREMENT[mid]}")
        elif any(not set(_racines(nom)) & set(_racines(x)) for x in titres):
            bad.append(f"{mid} {nom}: a title that does not name it, {titres}")
        if compte != LIENS_INDEPENDANTS.get(mid, ""):
            bad.append(f"{mid} {nom}: own account in {compte!r}, read in {LIENS_INDEPENDANTS.get(mid)!r}")
        if m30 != ("non" if "312A" in codes else "oui") or (compte and (compte not in menages or not SM.non_salarie(compte))) or ("312A" in codes and compte != "312A"):
            bad.append(f"{mid} {nom}: under-30s {m30!r}, own account {compte!r}")
        if any(len(p.split()) > 30 for p in _phrases(note)) or not note.endswith(".") or re.search(r"probabilit|chances|vous gagn|PCS|\bcode", note):
            bad.append(f"{mid} {nom}: note {note!r}")
        if qui != LIENS_COMPTE.get(mid, ("",))[0] or (qui and (not compte or LIENS_COMPTE[mid][2] not in fiches.get(LIENS_COMPTE[mid][1], ""))):
            bad.append(f"{mid} {nom}: who works on their own account, {qui!r}")
        if mid not in LIENS_SEULS and not re.search(r"\by sont comptée?s|deux groupes comptent (aussi|surtout) d", note):
            bad.append(f"{mid} {nom}: nobody else said to be counted")
        if mid in LIENS_BAS_HAUT and not re.search(r"^[^.]* comptée?s? dans le chiffre le plus bas, [^.]* dans le plus haut\.", note) \
                or mid not in LIENS_BAS_HAUT and "le plus bas" in note or "est celui" in note:
            bad.append(f"{mid} {nom}: which figure is whose")
    if set(LIENS_BAS_HAUT) - set(LIENS_LUS):
        bad.append("LIENS_BAS_HAUT")
    # one reader of the figures: what the page, its tile and any later list show can only be the block of for_metier (the Robustesse 2035 rule, frozen, reads its own)
    lecteurs = sorted(p.name for p in (ROOT / "suptracker").glob("*.py") if p.name != "salaires_metier.py" and not p.name.startswith("robustesse") and re.search(r"salaire_pcs|import salaires_metier|salaires_metier as", p.read_text(encoding="utf-8")))
    # sources.py reads the YEARS of the two files, for « Qualité des données »: never a figure
    annees = re.findall(r'"([^"]*salaire_pcs[^"]*)"', (ROOT / "suptracker" / "sources.py").read_text(encoding="utf-8"))
    if lecteurs != ["metiers.py", "sources.py"] or any(not re.fullmatch(r"SELECT DISTINCT annee FROM core\.salaire_pcs WHERE secteur = '\w+'", q) for q in annees):
        bad.append(f"the Insee salaries are read by {lecteurs}")

    def lu(mid, b, fichier, compte, officiels):                         # compte, officiels: {profession: its official name}, own account and salaried
        s, codes = LIENS_LUS[mid]
        want = {p: fichier[p] for p in codes.split()}
        jeunes = lambda p: None if p == "312A" or (s == "public" and p in JEUNES_RETIRES_LUS) else want[p].get("moins_30")  # noqa: E731
        got = {p["pcs"]: (p.get(s) or {}) for p in b["professions"]}
        autre = "public" if s == "prive" else "prive"
        if b["status"] != "ok" or set(got) != set(want) or any(p.get(autre) for p in b["professions"]) or b["fourchette"][autre] or b.get("ouverture"):
            return f"{mid}: {b['status']}, {sorted(got)}"
        if any((v["moyenne"], v["moins_30"], v["annee"]) != (want[p]["tous"], jeunes(p), want[p]["annee"]) for p, v in got.items()):
            return f"{mid}: a figure is not Insee's"
        if {p["pcs"]: p["libelle"] for p in b["professions"]} != {p: officiels.get(p) for p in want}:
            return f"{mid}: not the official name, {[p['libelle'] for p in b['professions']]}"
        tous, js = sorted(v["tous"] for v in want.values()), jeunes_du_metier([{s: {"moins_30": jeunes(p)}} for p in want], s)
        if b["fourchette"][s] != [tous[0], tous[-1]] or (b["fourchette_moins_30"], b["fourchette_moins_30_public"]) != ((js, None) if s == "prive" else (None, js)) or b["annees"][s] != next(iter(want.values()))["annee"]:
            return f"{mid}: the range"
        if [p["pcs"] for p in b["professions"]] != sorted(want, key=lambda p: (-(want[p].get("eqtp") or 0), p)):
            return f"{mid}: the order"
        if b.get("lien") != "insee" or b["nom_propre"] or b["moins_sur"] or b["sans_chiffre"] or b["sans_moins_30"] != ("312A" in want) or b["qui_a_son_compte"] != LIENS_COMPTE.get(mid, (None,))[0]:
            return f"{mid}: the flags"
        ligne = next(r for r in rows if r[0] == mid)
        champ = {MER if p == "692A" else TERRE if p in SM.HORS_CHAMP else None for p in want} if s == "prive" else {None}
        if b["notes"] != [ligne[5]] + ([reste(next(iter(champ)), len(want))] if len(champ) == 1 and None not in champ else []):
            return f"{mid}: notes {b['notes']}"
        sien = LIENS_INDEPENDANTS.get(mid)
        if [(p["pcs"], p["libelle"]) for p in b["a_son_compte"]] != ([(sien, compte[sien])] if sien in compte else []):
            return f"{mid}: own account {b['a_son_compte']}"
        return None

    if c.real:
        fichiers = {"prive": own_sector(c.dir, "DS_DERA_PRIVE_ANNUEL"), "public": own_sector(c.dir, "DS_DERA_PUBLIC_ANNUEL")}
        officiels = {"prive": own_libelles(c.dir, "DS_DERA_PRIVE_ANNUEL"), "public": own_libelles(c.dir, "DS_DERA_PUBLIC_ANNUEL")}
        compte = {p: menages[p] for (p,) in c.con.execute("SELECT DISTINCT pcs FROM core.salaire_fap_pcs").fetchall() if p in menages}
        if not set(LIENS_INDEPENDANTS.values()) <= set(compte):
            bad.append("an own-account profession is not in the warehouse: its page would say nothing")
        if {x[0] for x in getattr(c, "lies", [])} != set(LIENS_LUS):
            return False, "a linked job is not a job of the catalogue, or SM10 did not read them"
        noms = {r[0]: r[1] for r in rows}
        for mid, nom, _reached, b in c.lies:
            if err := lu(mid, b, fichiers[LIENS_LUS[mid][0]], compte, officiels[LIENS_LUS[mid][0]]):
                bad.append(f"{nom}, {err}")
            if noms[mid] != nom.strip():
                bad.append(f"{mid}: {noms[mid]!r} is not {nom!r}")
        for mid, bh in LIENS_BAS_HAUT.items():
            s, codes = LIENS_LUS[mid]
            f = fichiers[s]
            if bh.split() != [q(codes.split(), key=lambda p: f[p]["tous"]) for q in (min, max)]:
                bad.append(f"{mid}: the note names the wrong lowest or highest")
        return not bad, f"{len(rows)} jobs, {sum(len(r[2].split()) for r in rows)} links; {bad[:3]}"
    # crafted: two professions in the two sectors, one without an under-30 figure, the lawyers, a farm engineer; then a figure gone, then no table
    data = {"prive": {"312A": (5000.5, 1600.0, 4), "632A": (2115.0, 1875.0, 13), "681A": (1714.0, 1530.0, 12), "381B": (3387.0, 2288.0, 10), "381C": (3846.0, None, 4)},
            "public": {"451E": (2565.0, 2011.0, 130), "681A": (1.0, 1.0, 1)}}
    for s, d in data.items():
        for p, (m, j, n) in d.items():
            c.con.execute("INSERT INTO core.salaire_pcs VALUES (?, ?, ?, ?, ?, ?, ?, 1)", [s, p, f"Profession {p}", 2025 if s == "prive" else 2024, m, j, n])
    c.con.execute("INSERT INTO core.salaire_fap_pcs VALUES ('Z9Z99', '312A', 'Avocats')")
    lire, SM.liens = SM.liens, SM.liens.__wrapped__                     # the file as it is now (a mutant's table)
    try:
        for mid in ("MET.72", "MET.33", "MET.7951", "MET.428"):
            f = {p: {"tous": m, "moins_30": j, "eqtp": n, "annee": 2025 if LIENS_LUS[mid][0] == "prive" else 2024} for p, (m, j, n) in data[LIENS_LUS[mid][0]].items()}
            for codes in (_codes_v("V0Z60"), []):                       # reached by the official tables or by nothing: the same block
                b = SM.for_metier(c.con, mid, codes, ("avocat",))
                if err := lu(mid, b, f, {"312A": "Avocats"}, {p: f"Profession {p}" for p in f}) if b else f"{mid}: no block":
                    bad.append(err)
                if b and "1600" in json.dumps(b):
                    bad.append("the lawyers' under-30 figure is sent")
        c.con.execute("DELETE FROM core.salaire_pcs WHERE pcs = '381C'")
        b = SM.for_metier(c.con, "MET.428", _codes_v("V0Z60"), ())
        if b["status"] != "sans_salaire" or b["professions"] or any(b["fourchette"].values()):
            bad.append("a job shown on half of its professions")
        vrai, SM.LIENS = SM.LIENS, c.tmp / "absent.csv"
        try:
            if any(SM.for_metier(c.con, m, _codes_v("V0Z60"), ()) is not None for m in ("MET.72", "MET.9")):
                bad.append("without the table, another job's salary is back")
        finally:
            SM.LIENS = vrai
    finally:
        SM.liens = lire
        c.con.execute("DELETE FROM core.salaire_pcs WHERE pcs IN ('312A', '632A', '681A', '381B', '381C', '451E')")
        c.con.execute("DELETE FROM core.salaire_fap_pcs WHERE fap2009 = 'Z9Z99'")
    relie = _bloc([_prof("312A", "Avocats", 5165)], nom_propre=False, notes=["Une note."], lien="insee", sans_moins_30=True, qui_a_son_compte="La plupart des <b>avocats</b>",
                  a_son_compte=[{"pcs": "312A", "libelle": "Avocats à leur compte"}])
    out = node(defs(c.js, NAMES) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify(D.map(metierSalairesCard)));""", [relie, _bloc([_prof("431A", "Infirmiers", 2800, 2500)], nom_propre=False), _bloc([_prof("451E", "Greffiers", None, public=2565)], nom_propre=False)])
    if out is not None:
        if "lien métier-profession : liste des titres de métiers de l'Insee, lue à la main par SupCompass pour ce métier.</p>" not in out[0] or "Dares" in out[0] or "titres de métiers" in out[1] or "Dares" not in out[1]:
            bad.append("where the link comes from")
        if "moins de 30 ans" in out[0] or ">Privé, moins de 30 ans (2025)</th>" not in out[1] or 'data-label="Privé, moins de 30 ans (2025)"' not in out[1]:
            bad.append("the under-30 column")
        if "oins de 30 ans" in out[0] + out[2] or "« Moins de 30 ans » est une tranche d'âge" not in out[1]:
            bad.append("the under-30 caveat")
        if "La plupart des &lt;b&gt;avocats&lt;/b&gt; travaillent à leur compte" not in out[0] or "Une partie des personnes qui font ce métier travaillent à leur compte" not in out[1] \
                or '<details class="small sal-compte-liste"><summary>Professions exercées à son compte (1)</summary><ul><li>Avocats à leur compte</li></ul></details>' not in out[0]:
            bad.append("who works on their own account")
        if "« Avocats »".replace(" ", "\u00a0") not in out[0].replace("&nbsp;", "\u00a0") or out[0].count("Une note.") != 1:
            bad.append("the profession or the note not said")
    return not bad, f"{len(rows)} lines, 4 crafted jobs; {bad[:3]}"


@check("SM16 the words of the links table: Insee's title, the note, the own-account words and profession, the source and the date of every line are the ones read")
def sm16(c: Ctx):
    with open(SM.LIENS, encoding="utf-8", newline="") as f:
        lus = {r["met_id"]: hashlib.sha256(" / ".join(r[k] for k in ("titres_insee", "note", "qui_a_son_compte", "a_son_compte", "source", "date")).encode()).hexdigest()[:8] for r in csv.DictReader(f)}
    bad = [f"{m}:{lus.get(m)}" for m in sorted(set(lus) | set(LIENS_TEXTES)) if lus.get(m) != LIENS_TEXTES.get(m)]
    return not bad, f"{len(lus)} lines; read again, then: {bad[:3]}" if bad else f"{len(lus)} lines"


# Onisep's sentence on a beginner's gross salary (owner, 31 December 2026: « oui, affiche la phrase de l'Onisep avec l'avertissement »): the 58 jobs whose
# sentence was read and accepted, the 21 without any figure whose sentence is under the Smic (the page says so, never the amount), and every other job without a
# figure whose sheet gives an amount per month, left out with its reason.
DEBUTANT_LUS = {"MET." + n for n in """1 102 156 158 159 168 323 342 349 352 366 428 437 465 474 543 558 567 620 628 632 638 687 691 702 703 720 786 791 809 828 829 830 882 886 898
      908 921 930 944 7772 7904 7905 7907 7908 7967 7986 7995 7996 8074 8086 8193 8194 8211 8212 8232 8261 8264""".split()}
DEBUTANT_SOUS_SMIC = {"MET." + n for n in "96 155 219 272 341 445 674 763 779 801 816 832 892 893 905 7817 7969 8009 8184 8217 8221".split()}
DEBUTANT_LAISSES = {**dict.fromkeys(("MET." + n for n in "313 427 565 587 683 689 690 695 889".split()), "the military, under the Smic: their category's mean pay stands on the page"),
                    "MET.612": "« Entre 3333 et 2830 »: the bounds are the wrong way round"}
# With one of Insee's figures too, the sentence is only added to the linked jobs read for it; danseur/euse is not one (fees per day in its sentence).
DEBUTANT_AVEC_INSEE = {"MET." + n for n in "168 323 428 474 628 638 687 882 886 898 944".split()}
DEBUTANT_PRECISION = {"MET.7986": "L'Onisep ne dit pas si les primes sont comptées."}
MOIS_FR = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


@functools.lru_cache(maxsize=1)
def phrases_onisep() -> tuple[dict, str]:
    """({job: (its name, the lines under « Salaire du débutant »)}, the file's name), from Onisep's own file."""
    with zipfile.ZipFile(ROOT / "data" / "sources" / "ONISEP-Fiches_Metiers.zip") as z:
        nom = z.namelist()[0]
        x = z.read(nom).decode("utf-8")
    out = {}
    for b in re.split(r"(?=<identifiant>MET\.)", x)[1:]:
        p = re.search(r"Salaire du débutant</h5>\s*<p>(.*?)</p>", b, re.S)
        out[re.match(r"<identifiant>(MET\.\d+)", b).group(1)] = (html.unescape(re.search(r"<nom_metier>(.*?)</nom_metier>", b, re.S).group(1)).strip(),
                                                                [html.unescape(x).strip() for x in re.split(r"<br\s*/>", p.group(1))] if p else [])
    return out, nom


def par_mois(phrases: list[str]) -> list[int]:
    """The amounts a sentence gives per month, gross: « A partir de 2295 euros brut par mois », « Entre 2500 et 3000 euros brut par mois »."""
    return [int(n) for p in phrases for m in re.finditer(r"(?:(\d{3,}) (?:et|à) )?(\d{3,}) euros brut par mois", p) for n in m.groups() if n]


AIDES_DIR = ROOT / "data" / "aides"
F2918 = "www.service-public.gouv.fr_particuliers_vosdroits_F2918.txt"
DEBUTANT_SMIC = 1897.35                                                 # the Smic of the day the 79 sentences were read: the two lists above hold for it


def smic_lu() -> float:
    """The gross monthly Smic on Service Public's page, checked with the half of it that the page prints as well."""
    t = (AIDES_DIR / F2918).read_text(encoding="utf-8")
    nombre = lambda x: float(re.sub(r"\s", "", x).replace(",", "."))  # noqa: E731
    plein = {nombre(x) for x in re.findall(r"^Salaire le \+ élevé entre le Smic : titleContent \( ([\d\s]+,\d\d) € \)", t, re.M)}
    demi = {nombre(x) for x in re.findall(r"50 % du Smic : titleContent soit \( ([\d\s]+,\d\d) € \)", t)}
    if len(plein) != 1 or len(demi) != 1 or abs(min(plein) / 2 - min(demi)) > 0.006:
        raise RuntimeError(f"the Smic of the page: {plein}, {demi}")
    return plein.pop()


def lisible(h: str) -> list[str]:
    """The lines a reader sees: one per heading or paragraph."""
    return [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", x))).strip() for x in re.findall(r"<(?:h2|p)\b[^>]*>(.*?)</(?:h2|p)>", h, re.S)]


def tout_le_texte(h: str) -> str:
    """Every word a reader finds in a card, folded or not."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).replace(" ,", ",").replace(" .", ".").strip()


def tout_se_voit(h: str) -> bool:
    """Nothing folded, hidden or styled away: a card made of these tags and these attributes alone."""
    return all(m.group(1) in ("div", "h2", "p", "a") and not re.sub(r' (?:class="(?:card|mt-accroche|small|muted small)"|id="[\w-]+"|href="[^"]*"|title="[^"]*"|target="_blank"|rel="noopener")', "", m.group(2))
               for m in re.finditer(r"<(\w+)([^>]*)>", h))


SOURCE_DEBUTANT = "Source : Onisep, Idéo-Fiches métiers ↗, fichier de {} (licence ODbL)."


def mots_debutant(phrases: list[str], precision: str | None, n_insee: int, statut: str | None = None, fichier: str = "septembre 2026") -> list[str]:
    des = sum(len(re.findall(r"\d{3,}", p)) for p in phrases) > 1
    fin = [f"L'Onisep ne dit pas de quelle année {'datent ces montants, ni comment ils sont calculés' if des else 'date ce montant, ni comment il est calculé'}.", SOURCE_DEBUTANT.format(fichier)]
    if statut in ("solde", "revenu"):                                    # the officers and the notaire: never compared with the block above
        return ["Salaire du débutant, selon l'Onisep" if statut == "solde" else "Notaire salarié débutant, selon l'Onisep", *[f"« {p} »" for p in phrases], *([precision] if precision else []),
                f"{'Ce sont des salaires bruts' if des else 'C’est un salaire brut'} et sans les primes. Ne {'les' if des else 'le'} comparez pas à la moyenne ci-dessus, qui est nette et avec primes.".replace("’", "'") if statut == "solde"
                else "C'est un salaire brut par mois. Ne le comparez pas au revenu par an ci-dessus : ce n'est pas la même situation.", *fin]
    quoi = "aux salaires nets de ce site" if not n_insee else "au salaire net de l'Insee ci-dessus" if n_insee == 1 else "aux salaires nets de l'Insee ci-dessus"
    primes = " et sans les primes" if n_insee and any("hors prime" in p for p in phrases) else ", avant cotisations"
    return ["Salaire du débutant, selon l'Onisep", *[f"« {p} »" for p in phrases], *([precision] if precision else []),
            f"Ce sont des salaires bruts{primes}. Ne les comparez pas {quoi}." if des else f"C'est un salaire brut{primes}. Ne le comparez pas {quoi}.", *fin]


def mots_sous_smic(phrases: list[str], smic: float) -> list[str]:
    """« il est inférieur » is true when every amount is under the Smic alone: MET.8009 gives 1890 euros to a technician and 2500 to an engineer."""
    quoi = "au moins un des montants" if max(par_mois(phrases)) >= smic else "il"
    return ["Salaire du débutant, selon l'Onisep", f"L'Onisep donne un salaire de débutant, mais {quoi} est inférieur au Smic actuel ↗. Nous ne l'affichons pas.", SOURCE_DEBUTANT.format("septembre 2026")]


def hausse_du_smic(crafted) -> bool:
    """The weekly job commits a new F2918 by itself: with a higher Smic the same check must still pass, the sentences leaving the page by themselves."""
    global AIDES_DIR
    vrai, autre = AIDES_DIR, crafted.tmp / "aides"
    shutil.copytree(vrai, autre)
    try:
        for plein, demi in (("1 927,70", "963,85"), ("2 000,00", "1 000,00")):
            (autre / F2918).write_text((vrai / F2918).read_text(encoding="utf-8").replace("1 897,35", plein).replace("948,68", demi), encoding="utf-8")
            AIDES_DIR = autre
            if smic_lu() <= DEBUTANT_SMIC or not sm17(crafted)[0]:
                return False
        return True
    finally:
        AIDES_DIR = vrai
        shutil.rmtree(autre)


@check("SM17 Onisep's sentence on a beginner's gross salary: word for word, never under the Smic, in its own block, never on the tile")
def sm17(c: Ctx):
    bad = []
    with open(SM.DEBUTANT, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    fiches, fichier = phrases_onisep()
    jour = re.search(r"_\d\d(\d\d)(\d{4})\.xml$", fichier)
    lignes = {r["met_id"]: r for r in rows}
    if set(lignes) != DEBUTANT_LUS | DEBUTANT_SOUS_SMIC or len(rows) != len(lignes):
        bad.append(f"the jobs are not the ones read: {sorted(set(lignes) ^ (DEBUTANT_LUS | DEBUTANT_SOUS_SMIC))[:4]}")
    smic = smic_lu()
    if smic < DEBUTANT_SMIC:
        bad.append(f"the Smic of the page went down: {smic}")

    def sous(mid):
        return min(par_mois(fiches[mid][1])) < smic

    for mid, r in lignes.items():
        nom, phrases = fiches.get(mid, ("", []))
        if r["nom"] != nom or [p for p in (r["phrase_1"], r["phrase_2"]) if p] != phrases:
            bad.append(f"{mid} {nom}: not Onisep's words")
        nombres = [int(x) for p in phrases for x in re.findall(r"\d{3,}", p)]
        if not nombres or sorted(nombres) != sorted(par_mois(phrases)) or any(p.count("euros") != 1 for p in phrases):
            bad.append(f"{mid} {nom}: an amount that is not gross and per month")
        elif (min(nombres) < DEBUTANT_SMIC) != (mid in DEBUTANT_SOUS_SMIC):
            bad.append(f"{mid} {nom}: on the wrong side of the Smic, {min(nombres)}")
        if r["precision"] != DEBUTANT_PRECISION.get(mid, "") or r["fichier"] != f"{MOIS_FR[int(jour.group(1)) - 1]} {jour.group(2)}" \
                or r["source"] != f"Onisep, Idéo-Fiches métiers, {fichier} (licence ODbL)" or r["date"] != "2026-12-31":
            bad.append(f"{mid} {nom}: its precision, its file, its source or its date")

    def attendu(mid, statut):
        if mid not in DEBUTANT_LUS | DEBUTANT_SOUS_SMIC:
            return None
        if not sous(mid):
            return {"status": "phrase", "phrases": fiches[mid][1], "precision": DEBUTANT_PRECISION.get(mid), "fichier": "septembre 2026"}
        return None if statut in ("ok", "solde", "revenu") else {"status": "sous_smic", "partiel": max(par_mois(fiches[mid][1])) >= smic,
                                            "smic_url": "https://www.service-public.gouv.fr/particuliers/vosdroits/F2918", "fichier": "septembre 2026"}

    cas = []                                                            # (the detail the page receives, the lines expected)
    adresse = "https://www.onisep.fr/http/redirection/metier/slug/"
    if c.real:
        if SM.smic_brut(c.con) != smic:
            bad.append(f"the Smic: {SM.smic_brut(c.con)}, the page prints {smic}")
        if len(getattr(c, "servis", [])) < 900:
            return False, "the catalogue was not read by SM10"
        blocs = c.blocs
        for mid, (nom, phrases) in fiches.items():
            b = blocs.get(mid)
            statut, x = (b or {}).get("status"), SM.debutant(c.con, mid, b)
            if x != attendu(mid, statut):
                bad.append(f"{mid} {nom}: {x}")
            if statut == "ok" and mid in lignes and mid not in DEBUTANT_AVEC_INSEE:
                bad.append(f"{mid} {nom}: a sentence beside an Insee figure, never read")
            if statut != "ok" and par_mois(phrases) and mid not in lignes and mid not in DEBUTANT_LAISSES:
                bad.append(f"{mid} {nom}: a sentence nobody has read, {phrases}")
            if x:
                cas.append(({"url": adresse + mid, "salaires": b, "salaire_debutant": x},
                            mots_debutant(phrases, DEBUTANT_PRECISION.get(mid), len(b["professions"]) if statut == "ok" else 0, statut) if x["status"] == "phrase" else mots_sous_smic(phrases, smic)))
        if len(cas) != len([m for m in lignes if attendu(m, (blocs.get(m) or {}).get("status"))]) or (smic == DEBUTANT_SMIC and len(cas) != 79):
            bad.append(f"{len(cas)} blocks")
    else:
        page, dit = AIDES.read(AIDES_DIR), f"{smic:,.2f}".replace(",", " ").replace(".", ",")       # « 1 897,35 »
        texte = json.dumps(page["apprenti"], ensure_ascii=False)

        def avec(t):
            c.con.execute("CREATE OR REPLACE TABLE core.aides (data VARCHAR)")
            c.con.execute("INSERT INTO core.aides VALUES (?)", [json.dumps({"apprenti": t and json.loads(t)}, ensure_ascii=False)])
            return {m: SM.debutant(c.con, m, s) for m, s in (("MET.786", {"status": "autre_profession"}), ("MET.366", None), ("MET.763", {"status": "autre_profession"}), ("MET.7986", None),
                                                             ("MET.8009", None), ("MET.628", {"status": "ok"}), ("MET.72", {"status": "ok"}), ("MET.42", {"status": "ok"}),
                                                             ("MET.816", {"status": "a_son_compte"}), ("MET.219", {"status": "solde"}), ("MET.155", {"status": "revenu"}))}
        try:
            lu = avec(texte)
            if SM.smic_brut(c.con) != smic or lu != {m: attendu(m, "ok" if m in ("MET.628", "MET.219", "MET.155") else None) for m in lu}:
                bad.append(f"crafted: {SM.smic_brut(c.con)}, {[m for m in lu if lu[m] != attendu(m, None)]}")
            haut = avec(texte.replace(dit, "2 462,01"))                  # a higher Smic: two sentences leave by themselves, one line of two is enough
            cache = {"status": "sous_smic", "partiel": False, "smic_url": "https://www.service-public.gouv.fr/particuliers/vosdroits/F2918", "fichier": "septembre 2026"}
            if haut["MET.786"] != cache or haut["MET.366"] != {**cache, "partiel": True} or haut["MET.816"] != cache or not haut["MET.628"]:
                bad.append("an amount under a new Smic still shown")
            if avec(texte.replace(dit, "9 000,00"))["MET.628"] is not None:
                bad.append("a hidden sentence announced beside an Insee figure")
            if any(avec(texte.replace(dit, "1 900,00", 1)).values()) or any(avec(None).values()):
                bad.append("a sentence shown without the Smic of the day")
        finally:
            c.con.execute("DROP TABLE core.aides")
        if any(SM.debutant(c.con, m, None) for m in ("MET.786", "MET.763")):
            bad.append("a sentence shown on a warehouse without the Smic")
        rien = {"status": "a_son_compte", "professions": [], "a_son_compte": [], "sans_chiffre": []}
        un, deux, autre = _bloc([_prof("385B", "Cadres", 4959)]), _bloc([_prof("381B", "A", 3387), _prof("381C", "B", 3846)]), _bloc([_prof("312A", "Avocats", 5165)], "autre_profession")
        pire = {"status": "phrase", "phrases": [f"Un {HOSTILE}"], "precision": HOSTILE, "fichier": HOSTILE}
        cas = [({"url": adresse + m, "salaires": s, "salaire_debutant": attendu(m, None)}, mots_debutant(fiches[m][1], DEBUTANT_PRECISION.get(m), n))
               for m, s, n in (("MET.786", autre, 0), ("MET.366", None, 0), ("MET.7986", autre, 0), ("MET.628", un, 1), ("MET.428", deux, 2), ("MET.687", un, 1), ("MET.474", deux, 2), ("MET.7995", None, 0))
               if not sous(m)]
        cas += [({"url": adresse + m, "salaires": s, "salaire_debutant": attendu(m, None)}, mots_sous_smic(fiches[m][1], smic)) for m, s in (("MET.763", autre), ("MET.8009", None), ("MET.779", autre), ("MET.816", rien))]
        cas += [
                ({"url": 'https://x.fr/"><img src=x>', "salaires": None, "salaire_debutant": pire}, mots_debutant(pire["phrases"], HOSTILE, 0, fichier=HOSTILE)),
                ({"url": adresse + "MET.9", "salaires": un, "salaire_debutant": None}, [])]
        cas += [({"url": adresse + m, "salaires": f(m), "salaire_debutant": attendu(m, None)}, mots_debutant(fiches[m][1], None, 0, f(m)["status"]))
                for m, f in (("MET.567", SM.solde), ("MET.691", SM.solde), ("MET.558", SM.revenu_droit)) if not sous(m)]
        cas += [({"url": adresse + "MET.558", "salaires": {**SM.revenu_droit("MET.558"), "professionnels": HOSTILE}, "salaire_debutant": {**pire, "fichier": "septembre 2026"}},
                 [f"{HOSTILE} salarié débutant, selon l'Onisep", *mots_debutant(pire["phrases"], HOSTILE, 0, "revenu")[1:]])]
    out = node(defs(c.js, (*NAMES, "metierDebutantCard")) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), tile = (...a) => a.join(' | ');
      process.stdout.write(JSON.stringify(D.map((d) => [metierDebutantCard(d), metierSalairesCard(d.salaires, d.salaire_debutant), metierSalairesCard(d.salaires),
        metierSalaireTile(d, tile), metierSalaireTile({ ...d, salaire_debutant: null }, tile)])));""", [d for d, _w in cas])
    for (d, mots), (carte, bloc, sans, tuile, tuile_sans) in zip(cas, out or []):
        x, qui = d["salaire_debutant"] or {}, d["url"].rsplit("/", 1)[1]
        if lisible(carte) != mots or tout_le_texte(carte) != " ".join(mots) or not tout_se_voit(carte) or "<img" in carte or (carte and not carte.startswith('<div class="card" id="salaire-debutant"><h2>')):
            bad.append(f"{qui}: {lisible(carte)}")
        liens = [*([x["smic_url"]] if x.get("smic_url") else []), html.escape(d["url"]).replace("&#x27;", "&#39;")]
        if x and re.findall(r'<a href="([^"]*)" target="_blank" rel="noopener">', carte) != liens:
            bad.append(f"{qui}: the link of the source")
        if x.get("status") != "phrase" and re.search(r"\d{3}|euros", tout_le_texte(carte).replace("septembre 2026", "")):
            bad.append(f"{qui}: an amount under the Smic printed")
        if tuile != tuile_sans or "euros" in tuile or "Onisep" in tuile or "Onisep" in bloc:
            bad.append(f"{qui}: on the tile, or in Insee's block")
        if bloc != (sans.replace("Pas de salaire affiché", "Pas de salaire moyen affiché") if x.get("status") == "phrase" else sans):
            bad.append(f"{qui}: « pas de salaire affiché » over a salary, or another word changed")
    return not bad, f"{len(rows)} lines, {len(cas)} blocks, Smic {smic}; {bad[:3]}"


# The military (owner, 31 December 2026, on the ministry's two workbooks): the mean, the median, the first and ninth deciles of each category, written here too.
CATEGORIES_LUES = {  # key: (whose, the category, the year, mean, median, first decile, ninth decile)
    "armees_officiers": ("armees", "Officiers", 2023, 4943, 4720, 3130, 7064), "armees_sous_officiers": ("armees", "Sous-officiers", 2023, 2744, 2637, 1844, 3728),
    "armees_militaires_du_rang": ("armees", "Militaires du rang", 2023, 2195, 2134, 1662, 2810),
    "gendarmerie_officiers": ("gendarmerie", "Officiers", 2022, 4722, 4335, 3413, 6704), "gendarmerie_sous_officiers": ("gendarmerie", "Sous-officiers", 2022, 2788, 2676, 2116, 3521)}
_RANG, _OFF, _SOUS = "armees_militaires_du_rang", "armees_officiers", "armees_sous_officiers"
# the 32 jobs, each with the category read in Onisep's sheet: one, two (the sailor's way in, then the non-commissioned officer's; the drone pilots of two armed forces), or none (no rank named)
SOLDES_LUS = {"MET." + n: cats for cats, ids in {
    (_OFF,): "565 567 683 8257 8281 8282 8284 8301", (_SOUS,): "427 587 695 8266 8267 8271 8296 8300", (_RANG,): "689 690 889 8268 8269 8270 8294",
    (_RANG, _SOUS): "8275 8285 8295", (_SOUS, _OFF): "8283", ("gendarmerie_sous_officiers",): "313", ("gendarmerie_officiers",): "691", (): "8259 8274 8298"}.items() for n in ids.split()}
SOLDES_ORIGINE = {"MET." + n: mot for mot, ids in {
    "Selon l'Onisep, on est militaire du rang dans ce métier.": "8269", "Selon l'Onisep, on est officier ou officière dans ce métier.": "8257 8281 8284 8301",
    "Selon l'Onisep, la formation se fait dans un centre de formation des militaires du rang.": "8268 8270",
    "Selon l'Onisep, la formation se fait dans une école de sous-officiers.": "8266 8267 8271 8296 8300",
    "L'Onisep range les pilotes de chasse parmi les officiers de l'armée de l'Air.": "8282",
    "Un officier marinier est un sous-officier de la Marine nationale.": "427", "Selon l'Onisep, le matelot est l'équivalent du militaire du rang de l'armée de terre.": "889",
    "L'Onisep décrit une entrée comme matelot (militaire du rang). D'autres guetteurs sont officiers mariniers (sous-officiers).": "8294"}.items() for n in ids.split()}
_DEUX = ["L'Onisep cite ces deux voies : après la 3e comme matelot, après le bac comme officier marinier."]
SOLDES_PRECISIONS = {"MET.8283": ["Dans l'armée de Terre, la formation se fait dans une école de sous-officiers. Dans l'armée de l'Air, l'Onisep range les pilotes de drone parmi les officiers.",
                                  "Pour la Marine, la fiche de l'Onisep ne donne pas le grade."],
                     "MET.8275": _DEUX, "MET.8285": _DEUX, "MET.8295": _DEUX}
SOLDES_VOIES = {**dict.fromkeys(("MET.8275", "MET.8285", "MET.8295"), ["Matelot (militaire du rang)", "Officier marinier (sous-officier)"]),
                "MET.8283": ["Armée de Terre (sous-officier)", "Armée de l'Air (officier)"]}
SOLDES_URL = {"armees": "https://www.data.gouv.fr/datasets/ecodef-ndeg-266-la-remuneration-des-personnels-militaires-des-armees-en-2023/",
              "gendarmerie": "https://www.data.gouv.fr/datasets/ecodef-statistiques-ndeg239-la-remuneration-des-personnels-militaires-de-la-gendarmerie-en-2022-mars-2024/"}
SOLDES_SOURCE = {"armees": ("Personnels militaires affectés en France (y compris Outre-mer) toute l'année hors CGA, DGA, gendarmerie, élèves et volontaires.",
                            "Personnels militaires affectés en France (y compris Outre-mer) hors CGA, DGA, gendarmerie, élèves et volontaires.",
                            "Ministère des Armées, Observatoire économique de la défense, Ecodef Statistiques n° 266, « La rémunération des personnels militaires des armées en 2023 », données mises en ligne le 28 août 2025 (Licence Ouverte 2.0)"),
                 "gendarmerie": ("Militaires de la gendarmerie hors élèves, volontaires et réservistes",) * 2 +
                                ("Ministère des Armées, Observatoire économique de la défense, Ecodef Statistiques n° 239, « La rémunération des personnels militaires de la Gendarmerie en 2022 », mars 2024 (Licence Ouverte 2.0)",)}
# Onisep's words that give the rank: each quoted extract must hold one of these, so that a table line cannot prove a rank with an empty phrase
SOLDES_GRADE = {_OFF: r"(?<!sous-)officier|[EÉ]cole de l'air", _SOUS: r"sous-officier|Ensoa|ENSOA|maistrance|marinier", _RANG: r"militaires? du rang|matelot", "gendarmerie_sous_officiers": "sous-officier", "gendarmerie_officiers": "officier"}


def euros(n: int) -> str:
    return f"{n:,}".replace(",", " ") + " €"


def mots_solde(cats: tuple, origine: str | None, precisions: list[str], voies: list[str]) -> list[str]:
    titre = f"Combien gagnent les {'gendarmes' if cats and cats[0].startswith('gend') else 'militaires'} ?"
    if not cats:
        return [titre, "La solde (le salaire d'un militaire) dépend du grade. La fiche de l'Onisep ne précise pas le grade de ce métier : nous n'affichons pas de chiffre."]
    ens, nom, an, moy, med, d1, d9 = CATEGORIES_LUES[cats[0]]
    # « toute l'année » is the scope of the mean alone (SOLDES_SOURCE): beside a median and deciles, the page says it of the mean only
    portee = ("Sont comptés les militaires affectés en France, outre-mer compris, toute l'année." if len(cats) == 2 else
              "Sont comptés les militaires affectés en France, outre-mer compris. Pour la moyenne, ce sont ceux qui y étaient affectés toute l'année.")
    armees = [f"{portee} Les gendarmes, les élèves et les volontaires ne sont pas comptés. "
              "La direction générale de l'armement (DGA) et le contrôle général des armées (CGA) non plus.",
              "Source : ministère des Armées, Observatoire économique de la défense. « La rémunération des personnels militaires des armées en 2023 » ↗, Ecodef Statistiques n° 266, "
              "figures 1 à 3. Données mises en ligne en août 2025 (licence ouverte 2.0)."]
    if len(cats) == 2:
        return [titre, "La solde (le salaire d'un militaire) dépend du grade.", *[f"{v} : {euros(CATEGORIES_LUES[k][3])} net par mois en moyenne." for v, k in zip(voies, cats)],
                f"Moyennes de {an}, primes comprises, pour toutes les armées, sans la gendarmerie.", *precisions,
                "Chaque moyenne est celle de toute la catégorie, pas celle de ce métier ni celle d'un débutant.", *armees]
    gend, off = ens == "gendarmerie", nom == "Officiers"
    fin = ["C'est la moyenne de toute la catégorie, pas celle de ce métier ni celle d'un débutant.", *armees] if not gend else [
        "C'est la moyenne de tous les officiers de la gendarmerie, pas celle d'un débutant." if off else "C'est la moyenne de toute la catégorie, pas celle d'un débutant.",
        "Les élèves, les volontaires et les réservistes ne sont pas comptés. " + ("" if off else "Un gendarme adjoint volontaire n'est donc pas compté. ") + "Montants arrondis à l'euro.",
        "Source : ministère des Armées, Observatoire économique de la défense. « La rémunération des personnels militaires de la Gendarmerie en 2022 » ↗, Ecodef Statistiques n° 239, "
        "mars 2024, figures 3 et 6 (licence ouverte 2.0)."]
    return [titre, *([origine] if origine else []), f"{euros(moy)} net par mois en moyenne", f"{nom} {'de la gendarmerie' if gend else 'des armées'}, en {an}, primes comprises.",
            f"La moitié d'entre eux ont moins de {euros(med)} net par mois. Un sur dix a moins de {euros(d1)}, un sur dix a plus de {euros(d9)}.", fin[0], *precisions, *fin[1:]]


def tuile_solde(cats: tuple) -> str:
    if not cats:
        return "salaires | Salaire | — | la solde dépend du grade, que la fiche de l'Onisep ne précise pas"
    lignes = " ".join(f"{CATEGORIES_LUES[k][1]} {CATEGORIES_LUES[k][2]} {euros(CATEGORIES_LUES[k][3])}" for k in cats)      # the ministry's own words: it publishes nothing on the sailors
    return (f"salaires | Salaire | {lignes} | net par mois en moyenne, primes comprises, pour {'chaque' if len(cats) == 2 else 'toute la'} catégorie"
            f"{' de la gendarmerie' if cats[0].startswith('gend') else ''} (ministère des Armées)")


def cartes(js: str, blocs: list) -> list:
    """[(the card, the tile)] of each block, as the page draws them."""
    return node(defs(js, NAMES) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), tile = (...a) => a.join(' | ');
      process.stdout.write(JSON.stringify(D.map((x) => [metierSalairesCard(x, null), metierSalaireTile({ salaires: x }, tile)])));""", blocs) or []


def phrases_longues(lignes: list[str]) -> list[str]:
    return [p for x in lignes for p in _phrases(re.sub(r"« La rémunération[^»]*»|« Bilan[^»]*»", "« titre »", x)) if len([w for w in p.split() if re.search(r"\w", w)]) > 30]


@functools.lru_cache(maxsize=1)
def militaires_seuls() -> frozenset:
    """The jobs whose only status in Onisep's file is « militaire » (T-ITM.3)."""
    with zipfile.ZipFile(ROOT / "data" / "sources" / "ONISEP-Fiches_Metiers.zip") as z:
        brut = z.read(z.namelist()[0]).decode("utf-8")
    return frozenset(re.match(r"<identifiant>(MET\.\d+)", b).group(1) for b in re.split(r"(?=<identifiant>MET\.)", brut)[1:]
                     if (st := re.search(r"<statuts>(.*?)</statuts>", b, re.S)) and set(re.findall(r"T-ITM\.\d+", st.group(1))) == {"T-ITM.3"})


def classeurs(dossier: Path) -> list:
    import openpyxl
    return [openpyxl.load_workbook(f, data_only=True) for f in sorted(dossier.glob("*.xlsx"))]


@check("SM18 the military: each job's category read in Onisep's sheet, the ministry's figures for that category alone, two categories never mixed, no rank no figure")
def sm18(c: Ctx):
    bad = []
    with open(SM.SOLDES_CATEGORIES, encoding="utf-8", newline="") as f:
        cats = {r["cle"]: r for r in csv.DictReader(f)}
    with open(SM.SOLDES, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    lus = {k: (r["ensemble"], r["categorie"], int(r["annee"]), *(round(float(r[x])) for x in ("moyenne", "mediane", "d1", "d9"))) for k, r in cats.items()}
    if lus != CATEGORIES_LUES:
        bad.append(f"the categories are not the ones read: {[k for k in {*lus, *CATEGORIES_LUES} if lus.get(k) != CATEGORIES_LUES.get(k)]}")
    for k, r in cats.items():
        if (r["champ_moyenne"], r["champ_distribution"], r["source"]) != SOLDES_SOURCE[r["ensemble"]] or not r["cellules"] or r["date"] != "2026-12-31":
            bad.append(f"{k}: who is counted, the source or the date")
        if not float(r["d1"]) < float(r["mediane"]) < float(r["moyenne"]) < float(r["d9"]):
            bad.append(f"{k}: the order of its figures")
    if {r["met_id"]: tuple(r["categories"].split()) for r in rows} != SOLDES_LUS or len(rows) != len(SOLDES_LUS):
        bad.append("the jobs or their categories are not the ones read")
    fiches, (noms, fichier) = fiches_onisep(), phrases_onisep()
    if militaires_seuls() != set(SOLDES_LUS):
        bad.append(f"the jobs Onisep gives to the military alone: {sorted(militaires_seuls() ^ set(SOLDES_LUS))}")
    for r in rows:
        mid, ks = r["met_id"], tuple(r["categories"].split())
        if r["nom"] != noms.get(mid, ("",))[0].strip() or fichier not in r["source"] or r["date"] != "2026-12-31":
            bad.append(f"{mid}: its name, its source or its date")
        preuves = re.findall(r"« (.*?) » \((MET\.\d+)\)", r["preuve"])
        if not preuves or not any(m == mid for _t, m in preuves) or any(t.replace("’", "'") not in fiches.get(m, "") for t, m in preuves):
            bad.append(f"{mid}: Onisep does not write {preuves}")
        elif any(not re.search(SOLDES_GRADE[k], r["preuve"].replace("’", "'"), re.I) for k in ks) or (not ks and re.search("officier|matelot|du rang", r["preuve"])):
            bad.append(f"{mid}: words that do not give the rank")
        if r["origine"] != SOLDES_ORIGINE.get(mid, "") or [p for p in (r["precision_1"], r["precision_2"]) if p] != SOLDES_PRECISIONS.get(mid, []) \
                or r["voies"] != " | ".join(SOLDES_VOIES.get(mid, [])):
            bad.append(f"{mid}: its sentences")
    if len({CATEGORIES_LUES[k][0] for ks in SOLDES_LUS.values() if len(ks) > 1 for k in ks}) > 1:
        bad.append("the armed forces and the gendarmerie on one page")
    if c.documents:                                                      # the ministry's own workbooks, outside the repository
        wbs = classeurs(c.documents)
        for k, r in cats.items():
            feuille, lu = None, []
            for x in re.findall(r"(?:([^;!]+)!)?([A-Z]\d+)", r["cellules"]):
                feuille = x[0].strip() or feuille
                lu.append([ws[x[1]].value for wb in wbs for ws in wb if ws.title.strip() == feuille])
            if [round(v[0], 2) if len(v) == 1 and isinstance(v[0], (int, float)) else None for v in lu] != [float(r[x]) for x in ("moyenne", "mediane", "d1", "d9")]:
                bad.append(f"{k}: the workbook says {lu}")
    ids = sorted(SOLDES_LUS)
    lire, SM.soldes = SM.soldes, SM.soldes.__wrapped__                   # the files as they are now (a mutant's table)
    try:
        # a page receives this block, whatever the official tables reach
        blocs = [c.blocs[m] if c.real else SM.for_metier(c.con, m, _codes_v("V0Z60"), ()) for m in ids]
        if any(SM.for_metier(c.con, m, [], ()) != b for m, b in zip(ids, blocs)):
            bad.append("the block depends on the official tables")
        if SM.solde("MET.72") or (not c.real and SM.for_metier(c.con, "MET.9", _codes_v("V0Z60"), ())["status"] != "ok"):
            bad.append("a civilian job under a military pay")
    finally:
        SM.soldes = lire
    for m, b in zip(ids, blocs):
        ks = SOLDES_LUS[m]
        want = {"status": "sans_grade"} if not ks else {
            "status": "solde", "ensemble": CATEGORIES_LUES[ks[0]][0], "annee": CATEGORIES_LUES[ks[0]][2], "url": SOLDES_URL[CATEGORIES_LUES[ks[0]][0]],
            "origine": SOLDES_ORIGINE.get(m), "precisions": SOLDES_PRECISIONS.get(m, []),
            "categories": [{"nom": CATEGORIES_LUES[k][1], "voie": SOLDES_VOIES[m][i] if len(ks) == 2 else None,
                            **dict(zip(("moyenne", "mediane", "d1", "d9"), CATEGORIES_LUES[k][3:]))} for i, k in enumerate(ks)]}
        if b != want:
            bad.append(f"{m}: {b}")
    if any(b and b["status"] in ("solde", "sans_grade") for m, b in getattr(c, "blocs", {}).items() if m not in SOLDES_LUS):
        bad.append("another job under a military pay")
    pire = {"status": "solde", "ensemble": "armees", "annee": HOSTILE, "url": 'https://x.fr/"><img src=x>', "origine": HOSTILE, "precisions": [HOSTILE],
            "categories": [{"nom": HOSTILE, "voie": None, "moyenne": 1, "mediane": 1, "d1": 1, "d9": 1}]}
    pire2 = {**pire, "categories": [{**pire["categories"][0], "voie": HOSTILE}] * 2}
    guet = {**blocs[ids.index("MET.8294")], "precisions": ["Une phrase sur le métier."]}    # « La moitié d'entre eux » follows the category, never the job's own sentence
    if [lisible(x) for x, _t in cartes(c.js, [guet])] != [mots_solde(SOLDES_LUS["MET.8294"], SOLDES_ORIGINE["MET.8294"], ["Une phrase sur le métier."], [])]:
        bad.append("the job's own sentence stands between the category and its median")
    for m, (carte, tuile) in zip([*ids, "hostile", "hostile"], cartes(c.js, [*blocs, pire, pire2])):
        if m == "hostile":
            if "<img" in carte + tuile or HOSTILE.replace("<", "&lt;").replace(">", "&gt;") not in carte:
                bad.append("a stored word not escaped")
            continue
        ks, mots = SOLDES_LUS[m], mots_solde(SOLDES_LUS[m], SOLDES_ORIGINE.get(m), SOLDES_PRECISIONS.get(m, []), SOLDES_VOIES.get(m, []))
        if lisible(carte) != mots or tout_le_texte(carte) != " ".join(mots) or not carte.startswith('<div class="card" id="salaires"><h2>') or "<details" in carte:
            bad.append(f"{m}: {[x for x in lisible(carte) if x not in mots][:2] or 'a line is missing or misplaced'}")
        if tout_le_texte(tuile) != tuile_solde(ks):
            bad.append(f"{m}: tile {tout_le_texte(tuile)}")
        if re.findall(r'<a href="([^"]*)"', carte) != ([SOLDES_URL[CATEGORIES_LUES[ks[0]][0]]] if ks else []) or carte.count('target="_blank" rel="noopener"') != bool(ks):
            bad.append(f"{m}: the link of the source")
        if long := phrases_longues(mots):
            bad.append(f"{m}: over 30 words, {long[:1]}")
    return not bad, f"{len(rows)} jobs, {len(cats)} categories{', read again in the workbooks' if c.documents else ''}; {bad[:3]}"


# Five legal professions on their own account (owner, 31 December 2026, on the report of February 2026 of the two inspections), in thousands of euros a year:
# who, their office, the median and the two quartiles of the offices (tables 3 and 5), the mean of the professionals, whether the page gives it, whether they buy
# their office, and what is said of the answers.
DROIT_LUS = {
    "MET.558": ("Notaires", "office", 132, 63, 221, 190, True, True, None),
    "MET.872": ("Commissaires de justice", "office", 88, 34, 172, 145, True, True, None),
    "MET.750": ("Greffiers des tribunaux de commerce", "greffe", 327, 199, 547, 480, True, True,
                "La profession est très petite : 218 greffiers à leur compte, dans les 139 greffes qui ont répondu (sur 141)."),
    "MET.792": ("Administrateurs judiciaires", "étude", 294, 64, 479, 493, False, False,
                "Chiffre fragile : 65 études ont répondu, sur 76 recensées. Le rapport juge ce taux de réponse « non satisfaisant »."),
    "MET.818": ("Mandataires judiciaires", "étude", 222, 110, 347, 291, True, False,
                "Chiffre fragile : 166 études ont répondu, sur 188 recensées. Le rapport juge ce taux de réponse « non satisfaisant ».")}
DROIT_COLONNES = {"MET.558": 0, "MET.872": 1, "MET.750": 2, "MET.792": 3, "MET.818": 4}      # Notaire, CJ, GTC, AJ, MJ
DROIT_URL = "https://www.justice.gouv.fr/documentation/ressources/bilan-mesures-loi-relative-aux-professions-du-droit"
DROIT_TITRE = "Bilan des mesures de la loi de 2015 pour la croissance, l'activité et l'égalité des chances économiques relatives aux professions du droit"


def mots_droit(mid: str) -> tuple[list[str], str]:
    """(the lines of the card, the folded mean)."""
    pro, lieu, med, q1, q3, moy, montree, emprunt, reponses = DROIT_LUS[mid]
    un, du, dun, autre = {"office": ("un office", "de l'office", "d'un office", "un"), "greffe": ("un greffe", "du greffe", "d'un greffe", "un"),
                          "étude": ("une étude", "de l'étude", "d'une étude", "une")}[lieu]
    mille = lambda k: f"{k} 000 €"  # noqa: E731
    notaire, hors = mid == "MET.558", f"Les {pro.lower()} salariés ne sont pas comptés."
    estime = "C'est une estimation d'un rapport officiel, arrondie au millier d'euros."
    pli = f"La moyenne est de {mille(moy)} par an et par professionnel. Elle dépasse la médiane : les résultats sont très différents {dun} à l'autre." if montree else ""
    return ["Combien gagne-t-on à son compte dans ce métier ?",
            f"À son compte : {mille(med)} par an, revenu médian estimé" if notaire else f"{mille(med)} par an : revenu médian estimé, à son compte",
            f"{pro} à leur compte, en 2024.",
            ("" if lieu == "greffe" else f"{un[0].upper()}{un[1:]} est le cabinet où ils travaillent. ") + f"Dans la moitié des {lieu}s, ce revenu est plus bas. "
            f"Dans {un} sur quatre, il est sous {mille(q1)}. Dans {autre} sur quatre, il dépasse {mille(q3)}.", *([reponses] if reponses else []),
            f"Ce n'est pas un salaire, ni le revenu d'un débutant. C'est le résultat {du} (ses recettes moins ses dépenses), divisé par le nombre de {'notaires' if notaire else 'professionnels'} à leur compte. "
            "Ce qu'ils se versent n'est pas compté dans les dépenses.",
            f"Ce revenu est compté avant impôt. Selon le statut {du}, les cotisations sociales sont déjà retirées ou non.",
            *(["Un professionnel qui a acheté son office doit souvent encore rembourser son emprunt sur ce revenu."] if emprunt else []),
            *([f"{estime} {hors}"] if notaire else [hors, estime]), *([pli] if pli else []),
            "Source : Inspection générale des finances et Inspection générale de la justice, février 2026. « Bilan des mesures de la loi de 2015 […] relatives aux professions du droit » ↗, "
            "tableaux 3 et 5. Ministère de la Justice : les droits de reproduction sont réservés et strictement limités (licence ouverte 2.0)."], pli


def rapport(dossier: Path) -> str:
    pdf = next(iter(sorted(dossier.glob("*.pdf"))))
    return subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, timeout=300, check=True).stdout


@check("SM19 five legal professions on their own account: the report's figures, the offices' median and quartiles, a year, never a salary, the fragile ones said so")
def sm19(c: Ctx):
    bad = []
    with open(SM.DROIT, encoding="utf-8", newline="") as f:
        rows = {r["met_id"]: r for r in csv.DictReader(f)}
    noms = phrases_onisep()[0]
    if {m: (r["professionnels"], r["lieu"], *(int(r[k]) for k in ("mediane_k", "premier_quartile_k", "troisieme_quartile_k", "moyenne_k")), r["moyenne_affichee"] == "oui",
            r["emprunt"] == "oui", r["reponses"] or None) for m, r in rows.items()} != DROIT_LUS:
        bad.append("the lines are not the ones read")
    for m, r in rows.items():
        if r["nom"] != noms.get(m, ("",))[0] or r["annee"] != "2024" or r["date"] != "2026-12-31" or DROIT_TITRE not in r["source"] \
                or not all(x in r["source"] for x in ("tableaux 3 et 5", "février 2026", "ministère de la Justice", "droits de reproduction réservés et strictement limités")):
            bad.append(f"{m}: its name, its year, its source or its date")
        q1, med, q3, moy = (int(r[k]) for k in ("premier_quartile_k", "mediane_k", "troisieme_quartile_k", "moyenne_k"))
        if not q1 < med < q3 or not med < moy or (moy > q3) == (r["moyenne_affichee"] == "oui"):       # a mean above the third quartile is not shown
            bad.append(f"{m}: the order of its figures")
    if c.documents:
        t = rapport(c.documents)
        nb = lambda motif: [int(x) for x in re.search(motif + r"\s+2024((?:\s+\d+){5})", t).group(1).split()]  # noqa: E731
        lu = {"mediane_k": nb(r"2016(?:\s+\d+){5}\s+médian"), "moyenne_k": nb(r"2016(?:\s+\d+){5}\s+moyen"),
              "premier_quartile_k": nb("1er quartile de résultat individuel"), "troisieme_quartile_k": nb("3ème quartile de résultat individuel")}
        for m, r in rows.items():
            if any(int(r[k]) != v[DROIT_COLONNES[m]] for k, v in lu.items()):
                bad.append(f"{m}: the report says {[v[DROIT_COLONNES[m]] for v in lu.values()]}")
        for n in ("139", "218", "65", "166"):
            if not re.search(rf"\b{n}\b", t):
                bad.append(f"{n} answers not in the report")
    ids = sorted(DROIT_LUS)
    lire, SM.droit = SM.droit, SM.droit.__wrapped__
    try:
        blocs = [c.blocs[m] if c.real else SM.for_metier(c.con, m, _codes_v("V0Z60"), ()) for m in ids]
        if SM.revenu_droit("MET.33"):
            bad.append("a lawyer under another profession's income")
    finally:
        SM.droit = lire
    for m, b in zip(ids, blocs):
        pro, lieu, med, q1, q3, moy, montree, emprunt, reponses = DROIT_LUS[m]
        if b != {"status": "revenu", "professionnels": pro, "lieu": lieu, "annee": 2024, "url": DROIT_URL, "mediane_k": med, "quartiles_k": [q1, q3],
                 "moyenne_k": moy if montree else None, "emprunt": emprunt, "reponses": reponses}:
            bad.append(f"{m}: {b}")
    if any(b and b["status"] == "revenu" for m, b in getattr(c, "blocs", {}).items() if m not in DROIT_LUS):
        bad.append("another job under a legal income")
    pire = {"status": "revenu", "professionnels": HOSTILE, "lieu": "office", "annee": HOSTILE, "url": 'https://x.fr/"><img src=x>', "mediane_k": 1, "quartiles_k": [1, 1], "moyenne_k": 1,
            "emprunt": True, "reponses": HOSTILE}
    for m, (carte, tuile) in zip([*ids, "hostile"], cartes(c.js, [*blocs, pire])):
        if m == "hostile":
            if "<img" in carte + tuile or carte.count("&lt;img") < 4:
                bad.append("a stored word not escaped")
            continue
        (mots, pli), fragile = mots_droit(m), " Chiffre fragile." if "fragile" in (DROIT_LUS[m][8] or "") else ""
        if lisible(carte) != mots or tout_le_texte(carte) != " ".join(x if x != pli else "Voir aussi la moyenne " + x for x in mots):
            bad.append(f"{m}: {[x for x in lisible(carte) if x not in mots][:2] or 'a line is missing or misplaced'}")
        if ('<details class="small sal-moyenne"><summary>Voir aussi la moyenne</summary><p>La moyenne est de' in carte) != bool(pli) or carte.count("<details") != bool(pli):
            bad.append(f"{m}: the folded mean")
        if tout_le_texte(tuile) != f"salaires | Salaire | À son compte {DROIT_LUS[m][2]} 000 € par an | revenu médian estimé (2024). Ce n'est pas un salaire.{fragile}":
            bad.append(f"{m}: tile {tout_le_texte(tuile)}")
        if re.findall(r'<a href="([^"]*)" title="([^"]*)" target="_blank" rel="noopener">', html.unescape(carte)) != [(DROIT_URL, DROIT_TITRE)] or carte.count("<a ") != 1:
            bad.append(f"{m}: the link of the source")
        if re.search(r"par mois|/ ?12|vous gagn", carte + tuile) or phrases_longues(mots):
            bad.append(f"{m}: a month, a promise, or over 30 words {phrases_longues(mots)[:1]}")
    return not bad, f"{len(rows)} professions{', read again in the report' if c.documents else ''}; {bad[:3]}"


# The under-30 means of the civil service that are not shown, read on 31 December 2026 against Insee's titles: {profession: (Insee's title for the people in
# training, the words printed)}. The scope of the file leaves the apprentices and the hospital interns out; these are paid as agents.
JEUNES_RETIRES_LUS = {
    "333B": ("Inspecteur (élève / divisionnaire / principal) des douanes, des impôts, du Trésor", "Les élèves inspecteurs y sont comptés : le chiffre des moins de 30 ans n'est donc pas montré."),
    "342H": ("Doctorant", "Ce sont des doctorants : ils préparent leur thèse. Le chiffre des moins de 30 ans n'est donc pas montré."),
    "343A": ("Elève conseiller d'orientation", "Des personnes encore en formation à cette profession y sont comptées : le chiffre des moins de 30 ans n'est donc pas montré.")}
# Read too, and kept: Insee's title for a student or a trainee, and why the under-30 mean stays that of people at work.
JEUNES_GARDES = {
    "344A": ("Médecin interne (des hôpitaux) si salarié", "Insee's scope for this file leaves the interns out"),
    "421B": ("Elève maître", "a trainee teacher takes classes, on the teachers' pay scale; 34,012 full-time jobs under 30"),
    "422C": ("Etudiant (ENNA : Ecole Normale Nationale d'Apprentissage)", "these schools closed long ago"),
    "422E": ("Etudiant maître d'internat (surveillant)", "a student who does the very job"),
    "431F": ("Elève infirmier (hors bloc opératoire et anesthésie)", "a student nurse is not paid as an agent; 53,123 full-time jobs under 30"),
    "434B": ("Elève assistant (e) social (e)", "a student is not paid as an agent, an apprentice is out of the scope"),
    "434D": ("Elève éducateur", "a student is not paid as an agent, an apprentice is out of the scope"),
    "526A": ("Elève aide soignant", "a student is not paid as an agent; 31,297 full-time jobs under 30")}
# The jobs whose OWN profession is withheld while others of the page have a figure (31 December 2026): no range at all, and why.
POLICIERS = "Les policiers adjoints y sont comptés aussi."                 # 531A
JEUNES_SIENS = {"333B": ["MET.59", "MET.7987"]}
# The jobs whose OWN profession has no under-30 mean at Insee, in either sector: no range of the others' (same day). Read by hand: one of Insee's titles of
# that profession carries the job's name, and none of a profession of the page that has such a mean does.
JEUNES_ABSENTS_LUS = {
    "MET.71": ("533B", "Garde chasse | Garde pêche | Garde du littoral | Garde rivière"), "MET.163": ("431C", "Puéricultrice (sauf auxiliaire)"),
    "MET.484": ("534B", "Convoyeur de fonds"), "MET.544": ("376D", "Directeur d'agence (banque)"), "MET.572": ("533A", "Sapeur-pompier (collectivités locales)"),
    "MET.692": ("351A", "Conservateur du patrimoine (archives, bibliothèques, musées, Etat, coll. loc.)."), "MET.715": ("342F", "Chargé de recherche (recherche publique)"),
    "MET.817": ("534B", "Enquêteur privé"), "MET.926": ("531C", "Surveillant <administration pénitentiaire>")}
# Named by such a title too, and left as they are, with the reason.
JEUNES_ABSENTS_LAISSES = {
    "MET.874": "« Souffleur de verre au chalumeau » is another technique than the blowpipe, and 637B, which the page does not reach, names both",
    "MET.560": "two professions name the blowtorch, 637A and 637B, and the page reaches only the first",
    "MET.183": "both of its professions are its own (linked by hand), and one has a mean", "MET.34": "the same", "MET.428": "the same"}
EN_FORMATION = re.compile(r"stagiaire|\b[ée]l[èe]ves?\b|[ée]tudiant|doctorant|th[ée]sard|apprenti\b|\binterne\b", re.I)


def own_jeunes(d: Path) -> dict:
    """{profession: (the mean of its under-30s, their full-time jobs)} of the civil service, this red team's own parse of Insee's newest file."""
    f = max(d.glob("*DS_DERA_PUBLIC_ANNUEL_*_data.csv.gz"), key=lambda p: int(re.search(r"ANNUEL_(\d{4})_data", p.name).group(1)))
    lus: dict = {}
    for r in csv.DictReader(io.StringIO(gzip.decompress(f.read_bytes()).decode("utf-8-sig")), delimiter=";"):
        if r["AGE"] == "Y_LT30" and r["OBS_VALUE"] and re.fullmatch(r"\d{3}[A-Z]", r["PCS_ESE"]) and {r[k] for k in ("CIVILSERVANT_STATUS", "PUBLIC_LEGAL_FORM", "QUANTILE", "SEX", "WKTIME")} == {"_T"}:
            lus.setdefault(r["PCS_ESE"], {})[r["DERA_MEASURE"]] = float(r["OBS_VALUE"])
    return {p: (v[SM.MEASURE], v.get(SM.HEADCOUNT)) for p, v in lus.items() if SM.MEASURE in v}


def titres_insee(dossier: Path) -> dict:
    """{profession: its titles}, from Insee's public list (api.insee.fr, metadonnees/nomenclature/pcsese2017/postes), never committed."""
    f = dossier / "pcsese2017.json"
    if not f.exists():
        return {}
    return {x["code"].upper(): [html.unescape(re.sub(r"<[^>]+>", "", t)).strip() for k in ("contenuCentral", "contenuLimite") for t in re.split(r"</p>|</li>", x.get(k) or "") if re.sub(r"<[^>]+>", "", t).strip()]
            for x in json.loads(f.read_text(encoding="utf-8")) if len(x["code"]) == 4}


def argent(x: float) -> str:
    return f"{int(x + 0.5):,} €".replace(",", " ")


def nomme(x: str) -> str:
    """The page's text as read, its no-break spaces made plain."""
    return tout_le_texte(x.replace("&lt;img src=x onerror=alert(1)&gt;", "X"))


PREMIER_EMPLOI = "« Moins de 30 ans » est une tranche d'âge, pas un salaire de premier emploi."
QUI_PRIVE = "Dans le privé, les alternants et les stagiaires sont comptés."
QUI_PUBLIC = "Dans la fonction publique, les fonctionnaires et les contractuels sont comptés, pas les apprentis."


def page_jeunes(b: dict, carte: str, tuile: str) -> list[str]:
    """What is wrong with the under-30 figures of ONE page, against its own professions."""
    bad, txt, t, parts, couverts = [], nomme(carte), nomme(tuile), [], []
    siens, absent, ouverts = b.get("moins_30_retire") or {}, b.get("moins_30_absent"), [o["secteur"] for o in b.get("ouverture") or []]
    deux, ou = all(any(p.get(s) for p in b["professions"]) for s in ("prive", "public")), {"prive": "dans le privé", "public": "dans la fonction publique"}
    autres = {n: f" Le tableau donne celui d'{'autres professions' if n > 1 else 'une autre profession'}." if n else "" for n in range(len(b["professions"]) + 1)}
    avant = txt.split("Profession Privé")[0].split("Profession Fonction")[0]
    if absent:                                                             # Insee has no such mean for its own profession: named, before the table
        p = next(p for p in b["professions"] if p["pcs"] == absent)
        n = sum(any(q.get(s) and q[s].get("moins_30") is not None for s in ou) for q in b["professions"])
        dit = f"La profession de ce métier est « {nomme(html.escape(p['libelle'], quote=False))} ». L'Insee ne publie pas de chiffre pour ses moins de 30 ans.{autres[n]}"
        if dit not in avant or any(p.get(s) and p[s].get("moins_30") is not None for s in ou):
            bad.append(f"Insee has nothing for the job's own profession, and the page does not say it: {dit[:60]}")
    elif "L'Insee ne publie pas de chiffre pour ses moins de 30 ans" in txt:
        bad.append("Insee said to have no figure")
    for s, nom in sorted((("prive", "Privé"), ("public", "Fonction publique")), key=lambda x: ouverts.index(x[0]) if x[0] in ouverts else 0):
        ont = [p for p in b["professions"] if p.get(s) and p[s].get("moins_30") is not None]
        col, an = f"{nom}, moins de 30 ans ({b['annees'][s]})", b["annees"][s]
        cellules = [nomme(x) for x in re.findall(r'data-label="' + re.escape(col) + r'">(.*?)</td>', carte)]
        voulu = [argent(p[s]["moins_30"]) if p.get(s) and p[s].get("moins_30") is not None else "—" for p in b["professions"]]
        if s == "public" and (cellules != (voulu if ont else []) or (f"<th class=\"num\">{col}</th>" in carte) != bool(ont) or (f"Fonction publique, tous âges ({an})</th>" in carte) != bool(ont)):
            bad.append(f"the {s} column: {cellules}, not {voulu if ont else 'none'}")
        if s == "prive" and ont and (cellules != voulu or f'<th class="num">{col}</th>' not in carte):
            bad.append(f"the {s} column: {cellules}, not {voulu}")
        dits = {o["secteur"]: o["pcs"] for o in b.get("ouverture") or []}.get(s)
        une = next(p for p in b["professions"] if p["pcs"] == dits[0]) if dits and len(dits) == 1 else None
        m = jeunes_du_metier([une] if une else b["professions"], s) if b["status"] == "ok" and s not in siens and not absent else None
        tous, devant = [p for p in b["professions"] if p.get(s)], s in ouverts if ouverts else s == ("prive" if (b["fourchette"] or {}).get("prive") else "public")
        if m and une is None and len(ont) < len(tous):                     # a range that leaves professions out: how many of THIS sector's it covers
            parts.append(f"{'Dans' + ou[s][4:] + ', ' + ('il' if parts else 'le chiffre des moins de 30 ans') if deux and not ouverts else 'Le chiffre des moins de 30 ans'} est donné pour {len(ont)} des {len(tous)} professions.")
            couverts.append(f"{len(ont)}{'' if couverts else ' professions'} sur {len(tous)}{(' (privé)' if s == 'prive' else ' (public)') if deux else ''}")
        if s in siens:                                                     # its own profession is the one not shown: named, with the reason, before the table
            p = next(p for p in b["professions"] if p["pcs"] == siens[s])
            dit = f"La profession de ce métier est « {nomme(html.escape(p['libelle'], quote=False))} ». {p['note']}{autres[len(ont)]}"
            if dit not in avant or p[s].get("moins_30") is not None:
                bad.append(f"the job's own profession is not shown, and the page does not say it: {dit[:60]}")
        ligne = re.findall(rf"{nom}, moins de 30 ans {an} ((?:\d[\d ]*(?: à )?)+€)", t)
        if ligne != ([argent(m[0]) if argent(m[0]) == argent(m[1]) else f"{argent(m[0])[:-2]} à {argent(m[1])}"] if m else []) or (f"{nom}, moins" in t) != bool(m):
            bad.append(f"the tile's {s} line: {ligne}, for {m}")
        if m is None and len(ont) == 1 and b["status"] == "ok" and s not in siens:        # never the job's: named, or in the table alone
            seule = f"{argent(ont[0][s]['moins_30'])} net par mois en moyenne pour les moins de 30 ans de la profession « {nomme(html.escape(ont[0]['libelle'], quote=False))} ». " \
                    f"Ce chiffre porte sur {'les salariés du privé' if s == 'prive' else 'la fonction publique'} en {an} ; il n'est pas donné pour les autres professions."
            if (seule in txt) != (devant and une is None and not absent):
                bad.append(f"one profession's {s} under-30s: {seule[:70]}")
    dites = re.findall(r"(?:Dans (?:le privé|la fonction publique), (?:le chiffre des moins de 30 ans|il)|Le chiffre des moins de 30 ans) est donné pour \d+ des \d+ professions\.", txt)
    if dites != parts or len(re.findall(r"donné pour \d+ des", txt)) != len(parts):
        bad.append(f"how many professions the range covers: {dites}, not {parts}")
    if re.findall(r"Moins de 30 ans : ([^.]*)\.", t) != ([", ".join(couverts)] if couverts else []):
        bad.append(f"how many the tile's range covers: not {couverts}")
    if couverts and not ouverts and f"moyennes de {len(b['professions'])} professions (Insee)" not in t:       # short, and the count of the whole page kept
        bad.append("the tile's professions not counted")
    if (QUI_PRIVE in txt) != any(p.get("prive") and p["prive"].get("moins_30") is not None for p in b["professions"]):
        bad.append("who the private under-30s are")
    j = any(p.get("public") and p["public"].get("moins_30") is not None for p in b["professions"])
    if (QUI_PUBLIC in txt) != j or j and PREMIER_EMPLOI not in txt:
        bad.append("what the under-30 figure is")
    return bad


@functools.lru_cache(maxsize=1)
def insee_et_onisep() -> tuple[frozenset, dict]:
    """(the professions with an under-30 mean in one of Insee's two files, {job: its name in Onisep's file})."""
    d = ROOT / "data" / "salaires"
    return frozenset(p for pre in SM.SECTEURS.values() for p, v in own_sector(d, pre).items() if v.get("moins_30") is not None), {m: x[0] for m, x in phrases_onisep()[0].items()}


def table_absents(c: Ctx) -> list[str]:
    """The jobs whose own profession has no under-30 mean at Insee: the lines read, and Insee's silence read again in both files."""
    with open(SM.JEUNES_ABSENTS, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    bad = [] if {r["met_id"]: (r["pcs"], r["titre_insee"]) for r in rows} == JEUNES_ABSENTS_LUS and len(rows) == len(JEUNES_ABSENTS_LUS) else ["the jobs whose own profession has no under-30 mean, or their titles, are not the ones read"]
    ont, noms = insee_et_onisep()
    titres = titres_insee(c.documents) if c.documents else {}
    for r in rows:
        if r["nom"].strip() != noms[r["met_id"]] or r["pcs"] in ont or len(r["raison"].split()) < 6 or r["source"] != "Insee, PCS-ESE 2017, titres de professions" or r["date"] != "2026-12-31":
            bad.append(f"{r['met_id']}: its name, its reason, its source, or a figure at Insee after all")
        if titres and not set(r["titre_insee"].split(" | ")) <= set(titres[r["pcs"]]):
            bad.append(f"{r['met_id']}: not a title of {r['pcs']}")
    return bad


def absents_oublies(c: Ctx, pages: dict, noms: dict) -> list[str]:
    """Insee's titles against the jobs' own names: a page that shows the under-30s of others while the title that carries its job's whole name is of a
    profession without any, and which neither list has."""
    titres, out = titres_insee(c.documents) if c.documents else {}, []
    nu = lambda x: set(_racines(re.sub(r"\(.*?\)|<.*?>|,.*", " ", x)))       # noqa: E731 - a title's own words, without its brackets
    for m, b in pages.items():
        muettes = [p for p in b["professions"] if not any((p.get(s) or {}).get("moins_30") is not None for s in SM.SECTEURS)]
        nom = nu(re.sub(r"/\w+", "", noms.get(m, "")))
        if not titres or b["status"] != "ok" or not nom or len(muettes) == len(b["professions"]) or b.get("moins_30_retire") or m in JEUNES_ABSENTS_LUS or m in JEUNES_ABSENTS_LAISSES:
            continue
        porte = lambda ps: any(nom <= nu(t) for p in ps for t in titres.get(p["pcs"], []))      # noqa: E731
        if porte(muettes) and not porte([p for p in b["professions"] if p not in muettes]):
            out.append(f"{m} {noms[m]}: its own profession has no under-30 mean, and the page gives others'")
    return out


@check("SM20 the under-30s of the civil service: Insee's means, sector and year said, none where people in training weigh, one profession's never the job's")
def sm20(c: Ctx):
    bad = []
    rows = list(csv.reader(io.StringIO(SM.JEUNES_RETIRES.read_text(encoding="utf-8"))))
    if rows[0] != ["pcs", "secteur", "profession", "titre_insee", "note", "metiers", "raison", "source", "date"]:
        return False, f"columns {rows[0]}"
    rows, d = rows[1:], ROOT / "data" / "salaires"
    if [(r[0], r[1], r[3], r[4]) for r in rows] != [(p, "public", *x) for p, x in JEUNES_RETIRES_LUS.items()]:
        bad.append("the professions withheld, their titles or the words printed are not the ones read")
    if {r[0]: r[5].split() for r in rows if r[5]} != JEUNES_SIENS:
        bad.append("the jobs whose own profession is withheld")
    jeunes, noms = own_jeunes(d), own_libelles(d, "DS_DERA_PUBLIC_ANNUEL")
    if len(jeunes) != 52 or len(own_sector(d, "DS_DERA_PUBLIC_ANNUEL")) != 71 or min(n for _m, n in jeunes.values()) < 700:
        bad.append(f"Insee's file: {len(jeunes)} professions with an under-30 mean")
    for p, _s, nom, _t, note, _m, raison, source, date in rows:
        if nom != noms.get(p) or p not in jeunes or len(raison.split()) < 6 or source != "Insee, PCS-ESE 2017, titres de professions" or date != "2026-12-31" or phrases_longues([note, raison]):
            bad.append(f"{p}: a line without its name, reason, source or date")
        if (dit := re.search(r": ([\d ]+) emplois à temps plein en 2024", raison)) and int(dit.group(1).replace(" ", "")) != round(jeunes[p][1]):
            bad.append(f"{p}: {dit.group(1)} jobs, not {jeunes[p][1]}")
        if (dit := re.search(r"(\w+) sur cinq ont moins de 30 ans", raison)) and dit.group(1) != ["zéro", "un", "deux", "trois", "quatre", "cinq"][round(5 * jeunes[p][1] / own_sector(d, "DS_DERA_PUBLIC_ANNUEL")[p]["eqtp"])]:
            bad.append(f"{p}: {dit.group(0)}")
    if (set(JEUNES_RETIRES_LUS) | set(JEUNES_GARDES)) - set(jeunes) or set(JEUNES_RETIRES_LUS) & set(JEUNES_GARDES):
        bad.append("a profession read here has no under-30 mean, or stands on both lists")
    if c.documents and (titres := titres_insee(c.documents)):              # Insee's own words, for every profession with a public under-30 mean
        lues = {**JEUNES_RETIRES_LUS, **JEUNES_GARDES}
        if {p for p in jeunes if any(EN_FORMATION.search(t) for t in titres[p])} != set(lues) or any(lues[p][0] not in titres[p] for p in lues):
            bad.append("Insee's titles name people in training in another profession")
        if not {"Adjoint de sécurité", "Agent contractuel de la police nationale"} <= set(titres["531A"]):
            bad.append("Insee's titles do not put the « policiers adjoints » among the police officers")
    elif c.documents:
        bad.append("pcsese2017.json is not in the folder")

    bad += table_absents(c)
    if not c.real:
        fam = [("U3Z06", "431F"), ("U3Z06", "431C"), ("U3Z06", "526A"), ("U3Z06", "333B"), ("U3Z01", "431F"), ("U3Z02", "333B"), ("U3Z03", "431F"), ("U3Z03", "431C"), ("U3Z03", "333B"), ("U3Z04", "431F"), ("U3Z04", "431C"), ("U3Z04", "526A"), ("U3Z05", "431F"), ("U3Z05", "333B"), ("U3Z05", "526A")]
        faux = [("public", "431F", 2894.852, 2504.825), ("public", "333B", 3918.171, 2561.908), ("public", "431C", 3199.631, None), ("public", "526A", 2427.404, 2203.295),
                ("prive", "333B", 3000.0, 2222.0), ("public", "451C", 2714.273, 2198.236), ("public", "522A", 2718.307, None), ("public", "531A", 3008.156, 2343.178), ("public", "452A", 2900.0, None)]
        lire, ecarts = (SM.liens, SM.jeunes_retires, SM.JEUNES_RETIRES), SM.exceptions
        c.con.executemany("INSERT INTO core.salaire_fap_pcs VALUES (?, ?, 'x')", fam)
        c.con.executemany("INSERT INTO core.salaire_pcs VALUES (?, ?, 'Une', ?, ?, ?, 5, 2)", [(s, p, 2025 if s == "prive" else 2024, m, j) for s, p, m, j in faux])
        SM.jeunes_retires = SM.jeunes_retires.__wrapped__                   # the file as it is now (a mutant's table)
        try:
            def lu(faps, mid="MET.4"):
                b = SM.for_metier(c.con, mid, _codes_v(*faps), ())
                return b, {(s, p["pcs"]): p[s]["moins_30"] for p in b["professions"] for s in ("prive", "public") if p.get(s)}, {p["pcs"]: p.get("note") for p in b["professions"]}
            for faps, prive, public in ((["U3Z01"], None, [2504.825, 2504.825]), (["U3Z02"], [2222.0, 2222.0], None), (["U3Z03"], [2222.0, 2222.0], None), (["U3Z04"], None, [2203.295, 2504.825])):
                b, vus, notes = lu(faps)
                if (b["fourchette_moins_30"], b["fourchette_moins_30_public"]) != (prive, public):
                    bad.append(f"{faps}: under 30 {b['fourchette_moins_30']}, {b['fourchette_moins_30_public']}")
                if any(v != next(x[3] for x in faux if x[:2] == k) and k != ("public", "333B") or k == ("public", "333B") and v is not None for k, v in vus.items()):
                    bad.append(f"{faps}: {vus}")
                if notes.get("333B", JEUNES_RETIRES_LUS["333B"][1]) != JEUNES_RETIRES_LUS["333B"][1] or any(n for p, n in notes.items() if p != "333B"):
                    bad.append(f"{faps}: why it is not shown, {notes}")
            for mid in ("MET.4", *JEUNES_SIENS["333B"]):                                # an inspector's own profession is the one withheld: no other's range for him
                b, vus, notes = lu(["U3Z05"], mid)
                if (b["fourchette_moins_30_public"], b.get("moins_30_retire")) != (([2203.295, 2504.825], None) if mid == "MET.4" else (None, {"public": "333B"})) \
                        or b["fourchette_moins_30"] != [2222.0, 2222.0] or vus[("public", "431F")] != 2504.825:
                    bad.append(f"{mid}: under 30 {b['fourchette_moins_30_public']}, {b.get('moins_30_retire')}")
            for mid in ("MET.4", "MET.163"):                                             # a puéricultrice's own profession has none at Insee: no other's, in either sector
                b, vus, notes = lu(["U3Z06"], mid)
                if (b["fourchette_moins_30"], b["fourchette_moins_30_public"], b.get("moins_30_absent")) != (([2222.0, 2222.0], [2203.295, 2504.825], None) if mid == "MET.4" else (None, None, "431C")) \
                        or vus[("public", "431F")] != 2504.825:
                    bad.append(f"{mid}: under 30 {b['fourchette_moins_30']}, {b['fourchette_moins_30_public']}, {b.get('moins_30_absent')}")
            if "moins_30_absent" in lu(["U3Z01"], "MET.163")[0]:
                bad.append("a profession without a figure that the page does not reach")
            absents, SM.jeunes_absents = SM.jeunes_absents, lambda: {"MET.4": {"pcs": "431F"}}      # the day Insee has a figure, the line does nothing
            try:
                if lu(["U3Z04"])[0].get("fourchette_moins_30_public") != [2203.295, 2504.825]:
                    bad.append("a line that outlives Insee's silence")
            finally:
                SM.jeunes_absents = absents
            if "moins_30_retire" in lu(["U3Z04"], "MET.59")[0]:
                bad.append("a withheld profession the page does not reach")
            SM.exceptions = lambda: {"MET.4": (frozenset({"431F", "431C", "526A"}), "")}   # another job's figures: no under-30 range either
            b = lu(["U3Z04"])[0]
            if (b["status"], b.get("fourchette_moins_30"), b.get("fourchette_moins_30_public")) != ("autre_profession", None, None):
                bad.append(f"a withheld job: {b['status']}, {b.get('fourchette_moins_30_public')}")
            SM.exceptions = ecarts
            for mid, prof, public in (("MET.8305", ["333B"], None), ("MET.8306", ["333B", "451C"], None)):       # linked by Insee's titles
                b, vus, notes = lu([], mid)
                if sorted(p for _s, p in vus) != prof or vus[("public", "333B")] is not None or b["fourchette_moins_30_public"] != public or vus.get(("public", "451C"), 2198.236) != 2198.236 \
                        or notes["333B"] != JEUNES_RETIRES_LUS["333B"][1]:
                    bad.append(f"{mid}: {vus}, {notes}")
            if lu([], "MET.8302")[2] != {"531A": POLICIERS, "452A": None}:
                bad.append("the « policiers adjoints » not said on a linked job")
            SM.JEUNES_RETIRES = c.tmp / "absent.csv"
            if lu(["U3Z04"])[0]["fourchette_moins_30_public"] is not None or lu(["U3Z02"])[0]["fourchette_moins_30"] != [2222.0, 2222.0]:
                bad.append("without its table: a public under-30 mean sent, or a private one lost")
        finally:
            (SM.liens, SM.jeunes_retires, SM.JEUNES_RETIRES), SM.exceptions = lire, ecarts
            c.con.execute("DELETE FROM core.salaire_fap_pcs WHERE fap2009 LIKE 'U3Z0%'")
            c.con.execute("DELETE FROM core.salaire_pcs WHERE libelle = 'Une'")
    note = JEUNES_RETIRES_LUS["333B"][1]
    cas = {"une": _bloc([_prof("A", "Sages-femmes", None, public=3672.2, public30=3027.9)], nom_propre=True),
           "deux_secteurs": _bloc([_prof("A", "Psychologues", 3010, 2470.6, public=2655.4, public30=1988.2)], nom_propre=True),
           "plusieurs": _bloc([_prof("A", "Une", None, public=2894.9, public30=2504.8), _prof("B", "Deux", None, public=3199.6), _prof("C", "Trois", None, public=2427.4, public30=2203.3)], nom_propre=False),
           "seule": _bloc([_prof("A", f"Policiers {HOSTILE}", None, public=3008.2, public30=2343.2), _prof("B", "Pompiers", None, public=2997)], nom_propre=False),
           "seule_prive": _bloc([_prof("A", f"Machine {HOSTILE}", 2042.1, 1819.3), _prof("B", "Main", 2254.4), _prof("C", "Agents", None, public=2000, public30=1900)], nom_propre=False),
           "proche": _bloc([_prof("A", "Surveillants", 1845, 1676.1, public=1565.4, public30=1551.1), _prof("B", "Conseillers", None, public=3146, public30=2508.4)], nom_propre=False,
                           ouverture=[{"secteur": "public", "pcs": ["B"]}, {"secteur": "prive", "pcs": ["A"]}]),
           "etendue": _bloc([_prof("A", "Contractuels", 2504, 2022.3, public=2558, public30=2365.9), _prof("B", "Bas", None, public=2392, public30=2169), _prof("C", "Haut", None, public=3437, public30=2666.3)], nom_propre=False,
                            ouverture=[{"secteur": "public", "pcs": ["B", "C"]}, {"secteur": "prive", "pcs": ["A"]}]),
           "etendue_seule": _bloc([_prof("A", "Contractuels", 2504, 2022.3), _prof("B", "Bas", None, public=2392, public30=2169), _prof("C", "Haut", None, public=3437)], nom_propre=False,
                                  ouverture=[{"secteur": "public", "pcs": ["B", "C"]}, {"secteur": "prive", "pcs": ["A"]}]),
           "retiree": _bloc([_prof("333B", "Inspecteurs", None, public=3918.2, note=note + HOSTILE), _prof("B", "Une", None, public=4000, public30=2500), _prof("C", "Deux", None, public=4100, public30=2600)], nom_propre=False),
           "sienne": _bloc([_prof("333B", f"Inspecteurs {HOSTILE}", None, public=3918.2, note=note), _prof("B", "Une", None, public=4000, public30=2500), _prof("C", "Deux", None, public=4100, public30=2600)],
                           nom_propre=False, moins_30_retire={"public": "333B"}, fourchette_moins_30_public=None),
           "deux_partiels": _bloc([_prof("A", "Infirmiers", 2747, 2545, public=2895, public30=2505), _prof("B", "Cadres", 3340, 2604), _prof("C", "Bloc", 3230, public=3949),
                                   _prof("D", "Aides", None, public=2427, public30=2203), _prof("E", "Autres", None, public=3200)], nom_propre=False),
           "public_partiel": _bloc([_prof("A", "Une", 7216, 4748), _prof("B", "Deux", 1665, 1254), _prof("C", "Trois", None, public=6870, public30=4324), _prof("D", "Quatre", None, public=3262, public30=2086),
                                    _prof("E", "Cinq", None, public=1847)], nom_propre=False),
           "prive_entier": _bloc([_prof("A", "Une", 2747, 2545), _prof("B", "Deux", 3340, 2604)], nom_propre=False),
           "etendue_partielle": _bloc([_prof("A", "Contractuels", 2504, 2022.3), _prof("B", "Bas", None, public=2392, public30=2169), _prof("C", "Haut", None, public=3437, public30=2666.3), _prof("D", "Rien", None, public=3000)],
                                      nom_propre=False, ouverture=[{"secteur": "public", "pcs": ["B", "C"]}, {"secteur": "prive", "pcs": ["A"]}]),
           "proche_partielle": _bloc([_prof("A", "Contractuels", 2504, 2022.3), _prof("B", "Bas", None, public=2392, public30=2169), _prof("C", "Haut", None, public=3437, public30=2666.3), _prof("D", "Rien", None, public=3000)],
                                     nom_propre=False, ouverture=[{"secteur": "public", "pcs": ["B"]}, {"secteur": "prive", "pcs": ["A"]}]),
           "absente": _bloc([_prof("431C", f"Puéricultrices {HOSTILE}", None, public=3200), _prof("B", "Une", 2747, 2545, public=2895, public30=2505), _prof("C", "Deux", 3340, 2604)],
                            nom_propre=False, moins_30_absent="431C", fourchette_moins_30=None, fourchette_moins_30_public=None),
           "absente_seule": _bloc([_prof("533A", "Pompiers", None, public=2997), _prof("B", "Policiers", None, public=3008, public30=2343)], nom_propre=False, moins_30_absent="533A"),
           "retiree_autre": _bloc([_prof("343A", "Psychologues", None, public=2655, note=note + HOSTILE)], "autre_profession"),
           "retiree_seule": _bloc([_prof("333B", "Inspecteurs", None, public=3918.2, note=note)], nom_propre=False),
           "aucune": _bloc([_prof("A", "Magistrats", None, public=5967.3)], nom_propre=True),
           "autre": _bloc([_prof("A", "Policiers", None, public=3008.2, public30=2343.2)], "autre_profession")}
    dits = {"une": ["3 672 € net par mois en moyenne, fonction publique en 2024 ; 3 028 € pour les moins de 30 ans."],
            "deux_secteurs": ["3 010 € net par mois en moyenne, salariés du privé en 2025 ; 2 471 € pour les moins de 30 ans."],
            "plusieurs": ["De 2 427 € à 3 200 € net par mois en moyenne selon la profession, fonction publique en 2024 ; 2 203 € à 2 505 € pour les moins de 30 ans.",
                           "Le chiffre des moins de 30 ans est donné pour 2 des 3 professions."],
            "sienne": ["De 3 918 € à 4 100 € net par mois en moyenne selon la profession, fonction publique en 2024.",
                       f"La profession de ce métier est « Inspecteurs X ». {note} Le tableau donne celui d'autres professions."],
            "seule": ["De 2 997 € à 3 008 € net par mois en moyenne selon la profession, fonction publique en 2024.",
                      "2 343 € net par mois en moyenne pour les moins de 30 ans de la profession « Policiers X ». Ce chiffre porte sur la fonction publique en 2024 ; il n'est pas donné pour les autres professions."],
            "seule_prive": ["De 2 042 € à 2 254 € net par mois en moyenne selon la profession, salariés du privé en 2025.",
                            "1 819 € net par mois en moyenne pour les moins de 30 ans de la profession « Machine X ». Ce chiffre porte sur les salariés du privé en 2025 ; il n'est pas donné pour les autres professions."],
            "proche": ["3 146 € net par mois en moyenne dans la fonction publique en 2024, pour la profession « Conseillers ». Pour les moins de 30 ans : 2 508 €.",
                       "1 845 € net par mois en moyenne dans le privé en 2025, pour la profession « Surveillants ». Pour les moins de 30 ans : 1 676 €."],
            "etendue": ["De 2 392 € à 3 437 € net par mois en moyenne dans la fonction publique en 2024, selon la profession. Le chiffre le plus bas : « Bas ». Le plus haut : « Haut ». "
                        "Pour les moins de 30 ans : de 2 169 € à 2 666 €, selon la profession.",
                        "2 504 € net par mois en moyenne dans le privé en 2025, pour la profession « Contractuels ». Pour les moins de 30 ans : 2 022 €."],
            "etendue_seule": ["De 2 392 € à 3 437 € net par mois en moyenne dans la fonction publique en 2024, selon la profession. Le chiffre le plus bas : « Bas ». Le plus haut : « Haut ». "
                              "2 169 € net par mois en moyenne pour les moins de 30 ans de la profession « Bas ». Ce chiffre porte sur la fonction publique en 2024 ; il n'est pas donné pour les autres professions.",
                              "2 504 € net par mois en moyenne dans le privé en 2025, pour la profession « Contractuels ». Pour les moins de 30 ans : 2 022 €."],
            "retiree": ["De 3 918 € à 4 100 € net par mois en moyenne selon la profession, fonction publique en 2024 ; 2 500 € à 2 600 € pour les moins de 30 ans.",
                        "Le chiffre des moins de 30 ans est donné pour 2 des 3 professions."],
            "deux_partiels": ["De 2 747 € à 3 340 € net par mois en moyenne selon la profession, salariés du privé en 2025 ; 2 545 € à 2 604 € pour les moins de 30 ans.",
                              "Dans le privé, le chiffre des moins de 30 ans est donné pour 2 des 3 professions. Dans la fonction publique, il est donné pour 2 des 4 professions."],
            "public_partiel": ["De 1 665 € à 7 216 € net par mois en moyenne selon la profession, salariés du privé en 2025 ; 1 254 € à 4 748 € pour les moins de 30 ans.",
                               "Dans la fonction publique, le chiffre des moins de 30 ans est donné pour 2 des 3 professions."],
            "prive_entier": ["De 2 747 € à 3 340 € net par mois en moyenne selon la profession, salariés du privé en 2025 ; 2 545 € à 2 604 € pour les moins de 30 ans."],
            "absente": ["De 2 747 € à 3 340 € net par mois en moyenne selon la profession, salariés du privé en 2025.",
                        "La profession de ce métier est « Puéricultrices X ». L'Insee ne publie pas de chiffre pour ses moins de 30 ans. Le tableau donne celui d'autres professions."],
            "absente_seule": ["De 2 997 € à 3 008 € net par mois en moyenne selon la profession, fonction publique en 2024.",
                              "La profession de ce métier est « Pompiers ». L'Insee ne publie pas de chiffre pour ses moins de 30 ans. Le tableau donne celui d'une autre profession."],
            "retiree_seule": ["3 918 € net par mois en moyenne, fonction publique en 2024."], "aucune": ["5 967 € net par mois en moyenne, fonction publique en 2024."]}
    out = cartes(c.js, list(cas.values()))
    for (k, b), (carte, tuile) in zip(cas.items(), out):
        bad += [f"{k}: {x}" for x in page_jeunes(b, carte, tuile)]
        lus = [re.sub(r" ([.,])", r"\1", nomme(x)) for x in re.findall(r'<p class="(?:mt-accroche(?: sal-ouvre)?|small sal-jeunes)">.*?</p>', carte, re.S)]
        if k in dits and lus != dits[k]:
            bad.append(f"{k}: the page says {lus}")
        if "<img" in carte + tuile or phrases_longues([x for x in lus if "« " not in x]):
            bad.append(f"{k}: a stored word not escaped, or over 30 words")
        if (note in nomme(carte)) != (k.startswith("retiree") or k == "sienne"):
            bad.append(f"{k}: why the under-30 mean is not shown")
    if not c.real or not out:
        return not bad, f"{len(jeunes)} professions, {len(rows)} withheld; {bad[:3]}"
    pages = {m: b for m, b in getattr(c, "blocs", {}).items() if b and b.get("professions") and b["status"] in ("ok", "autre_profession")}
    for m, b in pages.items():
        for p in b["professions"]:
            if p.get("public") and p["public"]["moins_30"] != (None if p["pcs"] in JEUNES_RETIRES_LUS else jeunes.get(p["pcs"], (None,))[0]):
                bad.append(f"{m} {p['pcs']}: {p['public']['moins_30']} is not Insee's")
            if p["pcs"] == "531A" and p.get("note") != POLICIERS:
                bad.append(f"{m}: the « policiers adjoints » not said")
            if p["pcs"] in JEUNES_RETIRES_LUS and p.get("note") != JEUNES_RETIRES_LUS[p["pcs"]][1]:
                bad.append(f"{m} {p['pcs']}: not said why")
        for s, cle in (("prive", "fourchette_moins_30"), ("public", "fourchette_moins_30_public")):
            retire = next((p for p, ids in JEUNES_SIENS.items() if m in ids), None) if s == "public" else None
            absent = m in JEUNES_ABSENTS_LUS
            if b[cle] != (jeunes_du_metier(b["professions"], s) if b["status"] == "ok" and not retire and not absent else None) or b.get("moins_30_absent") != (JEUNES_ABSENTS_LUS[m][0] if absent else None) or (s == "public" and (b.get("moins_30_retire") or {}) != ({s: retire} if retire else {})):
                bad.append(f"{m}: {cle} {b[cle]}")
    # by the jobs' own names, not by the table: an inspector of the taxes or the customs is a « Inspecteurs [...] des Impôts, du Trésor et des Douanes »
    noms_reels = {m: nom for m, (nom, _t) in phrases_onisep()[0].items()}
    if {m for m, b in pages.items() if b["status"] == "ok" and len(b["professions"]) > 1 and any(p["pcs"] == "333B" for p in b["professions"])
            and re.search(r"(?i)inspect.*(douane|finances publiques|imp[ôo]t|tr[ée]sor)", noms_reels.get(m, ""))} != set(JEUNES_SIENS["333B"]):
        bad.append("an inspector whose own profession is withheld reads the under-30s of others")
    bad += absents_oublies(c, pages, noms_reels)
    n = 0
    for (m, b), (carte, tuile) in zip(pages.items(), cartes(c.js, list(pages.values()))):
        n += "Fonction publique, moins de 30 ans" in carte
        bad += [f"{m}: {x}" for x in page_jeunes(b, carte, tuile)]
    if len(pages) < 900 or n < 150 or any(pages[m]["fourchette_moins_30"] for m in ("MET.34", "MET.428")):
        bad.append(f"{len(pages)} pages read, {n} with the under-30s of the civil service")
    return not bad, f"{len(jeunes)} professions, {len(rows)} withheld; {n} pages of {len(pages)} show them; {bad[:3]}"


@check("SM6 robustness: no salary file -> empty tables and no block, the build goes on (Codex, PR #148); an older warehouse still serves (#150)")
def sm6(c: Ctx):
    bad = []
    empty = Path(tempfile.mkdtemp(prefix="rt_salm_vide_"))
    try:
        con = duckdb.connect()
        con.execute("CREATE SCHEMA core")
        try:
            n = SM.build(con, d=empty, sources=empty)
        except Exception as e:  # noqa: BLE001
            return False, f"the build stops: {type(e).__name__}: {e}"
        if n.get("prive") or n.get("public") or con.execute("SELECT count(*) FROM core.salaire_pcs").fetchone()[0]:
            bad.append("rows from nowhere")
        if SM.for_codes(con, [{"rome": "X", "fap2009": [{"code": "V0Z60"}]}]) is not None:
            bad.append("a block served with no table rows")
        con.close()
        # Codex, PR #150: a warehouse built before PR S3 (FAP -> PCS table without labels) and PR S4 (no split table)
        old = duckdb.connect()
        old.execute("CREATE SCHEMA core")
        crafted_files(empty)
        SM.build(old, d=empty, sources=empty)
        old.execute("DROP TABLE core.salaire_pcs_split")
        old.execute("CREATE OR REPLACE TABLE core.salaire_fap_pcs (fap2009 VARCHAR, pcs VARCHAR)")
        old.execute("INSERT INTO core.salaire_fap_pcs VALUES ('V0Z60', '431A')")
        try:
            b = SM.for_codes(old, [{"rome": "X", "origine": "onisep", "fap2009": [{"code": "V0Z60"}]}])
            if not b or b["status"] != "ok" or [p["pcs"] for p in b["professions"]] != ["431A"]:
                bad.append(f"older warehouse: {b and b['status']}")
        except Exception as e:  # noqa: BLE001
            bad.append(f"older warehouse breaks the job page: {type(e).__name__}")
        old.close()
    finally:
        shutil.rmtree(empty, ignore_errors=True)
    return not bad, f"{bad}"


def run(db: Path | None = None, real: bool = False, documents: Path | None = None) -> list[dict]:
    c = Ctx(db, real, documents=documents)
    out = []
    try:
        for fn in CHECKS:
            try:
                ok, detail = fn(c)
            except Exception as e:  # noqa: BLE001
                ok, detail = False, f"crashed: {type(e).__name__}: {e}"
            out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    finally:
        c.con.close()
        shutil.rmtree(c.tmp, ignore_errors=True)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--documents", type=Path, help="the folder of the two workbooks and of the report, read again; nothing of it is ever committed")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, a.documents)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"])
        print("       " + r["detail"])
    n = sum(r["ok"] for r in res)
    print(f"\n{n}/{len(res)} checks passed")
    return 0 if n == len(res) else 1


if __name__ == "__main__":
    sys.exit(main())
