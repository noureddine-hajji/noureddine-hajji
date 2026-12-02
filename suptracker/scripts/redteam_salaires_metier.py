"""Red team of PR S2 (owner, 2026-12-01): « Combien on gagne » on a job page (Insee mean salaries per profession).

    python scripts/redteam_salaires_metier.py [--db data/suptracker.duckdb] [--real]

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
"""
from __future__ import annotations

import argparse
import csv
import gzip
import inspect
import io
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from suptracker import salaires_metier as SM  # noqa: E402
from suptracker import sources as SRC  # noqa: E402
import nodefile  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
HOSTILE = "<img src=x onerror=alert(1)>"
CHECKS = []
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
    def __init__(self, db: Path | None, real: bool, js: str | None = None):
        self.real = real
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


NAMES = ("esc", "fmt", "salEur", "salCompteNote", "salSansChiffre", "metierSalairesCard")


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
    if '"salaires": SM.for_codes(con, codes)' not in (ROOT / "suptracker" / "metiers.py").read_text():
        bad.append("metiers.detail does not serve salaires")
    if '["salaires", "Combien on gagne", metierSalairesCard(d.salaires)]' not in c.js:
        bad.append("no « Combien on gagne » tab")
    keys = {s["key"] for s in SRC.SOURCES}
    if not {"insee_salaires_prive_pcs", "insee_salaires_public_pcs"} <= keys:
        bad.append("Insee sources not registered")
    wf = (REPO / ".github" / "workflows" / "suptracker-data.yml").read_text()
    if "data/salaires/*.csv.gz" not in wf or "suptracker-salaires]" not in wf:
        bad.append("data workflow ignores data/salaires")
    if "**/data/salaires/" not in (ROOT / ".vercelignore").read_text():
        bad.append("data/salaires in the Vercel bundle")
    if "salaires_metier.build(con)" not in (ROOT / "suptracker" / "build.py").read_text():
        bad.append("not built")
    return not bad, f"{bad}"


@check("SM5 mutation test: each seeded bug is caught")
def sm5(c: Ctx):
    missed = []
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
        ("name links not flagged", "for_codes", 'moins_sur = any(c.get("origine") not in (None, "onisep") for c in codes)', "moins_sur = False", sm2),
    ]
    for name, fn, old, new, chk in py:
        src = inspect.getsource(getattr(SM, fn))
        if old not in src:
            missed.append(name + " (mutant not applied)")
            continue
        ns = dict(vars(SM))
        exec(src.replace(old, new, 1), ns)  # noqa: S102 - the module's own source, one line changed
        saved = getattr(SM, fn)
        setattr(SM, fn, ns[fn])
        try:
            if chk is sm1 and not c.real:            # the reading mutants act at build: rebuild the crafted tables
                c.con.execute("DELETE FROM core.salaire_pcs")
                rows, labels = SM.read_sector(c.dir, SM.SECTEURS["prive"])
                c.con.executemany("INSERT INTO core.salaire_pcs VALUES ('prive', ?, ?, ?, ?, ?, ?, ?)",
                                  [(k, labels.get(k), v["annee"], v["tous"], v.get("moins_30"), v.get("eqtp"), v.get("eqtp_moins_30")) for k, v in rows.items()])
                rows, labels = SM.read_sector(c.dir, SM.SECTEURS["public"])
                c.con.executemany("INSERT INTO core.salaire_pcs VALUES ('public', ?, ?, ?, ?, ?, ?, ?)",
                                  [(k, labels.get(k), v["annee"], v["tous"], v.get("moins_30"), v.get("eqtp"), v.get("eqtp_moins_30")) for k, v in rows.items()])
            caught = not chk(c)[0]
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
        ("an own-account label unescaped", lambda s: s.replace("<li>${esc(p.libelle || p.pcs)}</li>", "<li>${p.libelle || p.pcs}</li>", 1)),
        ("a profession label unescaped", lambda s: s.replace('<td data-label="Profession">${esc(p.libelle || p.pcs)}', '<td data-label="Profession">${p.libelle || p.pcs}', 1)),
        ("the own-account note dropped", lambda s: s.replace("${head}${lead}${salCompteNote(x)}", "${head}${lead}", 1)),
        ("the split's 2003 profession dropped from the page", lambda s: s.replace("${esc(p.libelle || p.pcs)}${via(p)}", "${esc(p.libelle || p.pcs)}", 1)),
        ("the no-figure list unescaped", lambda s: s.replace("<ul>${l.map((p) => `<li>${esc(p.libelle || p.pcs)}</li>`).join(\"\")}</ul></details>`;\n}\nfunction metierSalairesCard", "<ul>${l.map((p) => `<li>${p.libelle || p.pcs}</li>`).join(\"\")}</ul></details>`;\n}\nfunction metierSalairesCard", 1)),
        ("the no-figure list dropped from a job with none", lambda s: s.replace("${x.status === \"sans_famille\" ? \"\" : salSansChiffre(x) + salCompteNote(x)}", "${x.status === \"sans_famille\" ? \"\" : salCompteNote(x)}", 1)),
        ("an own-account job read as no data", lambda s: s.replace('  if (x.status === "a_son_compte") return', '  if (false) return', 1)),
        ("the median caveat dropped", lambda s: s.replace(", et l'Insee ne publie pas de médiane par profession", "", 1)),
        ("the under-30 caveat dropped", lambda s: s.replace(" « Moins de 30 ans » est une tranche d'âge, pas un salaire de premier emploi.", "", 1)),
        ("private columns always", lambda s: s.replace("const priv = x.professions.some((p) => p.prive);", "const priv = true;", 1)),
        ("public column always", lambda s: s.replace("const pub = x.professions.some((p) => p.public);", "const pub = true;", 1)),
        ("moins sûr never said", lambda s: s.replace('${x.moins_sur ? " Le lien', '${false ? " Le lien', 1)),
        ("the tab removed", lambda s: s.replace('      ["salaires", "Combien on gagne", metierSalairesCard(d.salaires)],\n', "", 1)),
    ]
    orig = c.js
    for name, mut in js:
        m = mut(orig)
        if m == orig:
            missed.append(name + " (mutant not applied)")
            continue
        c.js = m
        try:
            caught = not (sm3(c)[0] and sm4(c)[0] and sm8(c)[0])
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            c.js = orig
        if not caught:
            missed.append(name)
    n = len(py) + len(js)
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


def run(db: Path | None = None, real: bool = False) -> list[dict]:
    c = Ctx(db, real)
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
    a = ap.parse_args(argv)
    res = run(a.db, a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"])
        print("       " + r["detail"])
    n = sum(r["ok"] for r in res)
    print(f"\n{n}/{len(res)} checks passed")
    return 0 if n == len(res) else 1


if __name__ == "__main__":
    sys.exit(main())
