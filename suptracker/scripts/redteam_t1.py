"""Red team of the era sources of backtest T1-p and of the guard on its outcome (pre-registration v3, section 2).

    python scripts/redteam_t1.py [--real]

  TP1 guard: while the minimum detectable effect is unpublished, a year after 2015 asked of the portraits raises, and rows of
      later years are dropped while the file is streamed (a crafted workbook with 2014-2017; the real file: no year > 2015)
  TP2 one door: no other code of the package, the scripts or the tests names the portraits' employment file
  TP3 « Les métiers en 2022 », Tableau B: the module's parse of the kept table text = the CSV = an INDEPENDENT reading of the PDF
      by column position (pdfplumber words, right-aligned columns); the kept text = pdftotext's when poppler is installed
  TP4 Tableau B sums: the families of each domain add up to the domain row, the domains + « Autres » to « Ensemble » (within the
      published rounding); 20 domains, codes unique, every family in its letter's domain, employment 2012 positive
  TP5 Frey and Osborne: the CSV = the module's parse of the PDF text = an independent reading; ranks 1-702 in order,
      probabilities in [0, 1] and non-decreasing, SOC codes unique, the 70 hand labels
  TP6 BMO 2015: the CSV = the module's sum = an independent pandas sum of the workbook in the zip; 1,739,278 hiring plans in all
      (« 1,7 million » published); every BMO métier is a FAP-2009 code of the Dares matrix
  TP7 dates and freeze: every era source was published before the end of the origin year; the guard's digest is still unset
      (or names a published file whose SHA-256 it is)
  TP8 mutation test: every seeded bug is caught
  TP9 freeze of pre-registration v5: every file it lists with a SHA-256 is in the repository with that digest (an era source
      or a crosswalk changed after the freeze is another source, hence a new version)
  TP10 « Les métiers en 2020 » (origin 2012, v8 section 4): the module's parse of the kept text = the CSV = an INDEPENDENT reading
      of the PDF (pdfplumber text, a row's numbers on its line or the next one); the kept text = pdftotext's; posts = creations +
      departures on every row (1 thousand); families add up to their domain, domains + « Autres » to « Ensemble »; 83 families,
      20 domains; employment 2010 positive; published in March 2012, before the origin
  TP11 freeze of pre-registration v9: the PDF, the CSV and the table text have the digests the document froze
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import types
import zipfile
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SRC = {"t1": ROOT / "suptracker" / "robustesse_t1.py"}
SOURCES = ROOT / "data" / "sources"
CHECKS = []
M2022_PDF = "*Les m*tiers en 2022*.pdf"
FO_PDF = "Frey et Osborne 2013*.pdf"
BMO_TOTAL = 1_739_277               # sum of the 2015 workbook's « Projets de recrutement totaux » (published « 1,7 million »)


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(path: Path, name: str, src: str):
    m = types.ModuleType(name)
    m.__file__, m.__package__ = str(path), "suptracker"
    sys.modules[name] = m
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, real: bool = False, src: dict | None = None):
        self.real = real
        self.src = {k: p.read_text() for k, p in SRC.items()}
        self.src.update(src or {})
        self.T = load(SRC["t1"], "suptracker.robustesse_t1_rt", self.src["t1"])


def one(pattern: str) -> Path:
    hits = [p for p in SOURCES.iterdir() if fnmatch.fnmatch(p.name, pattern)]
    assert len(hits) == 1, (pattern, hits)
    return hits[0]


# ------------------------------------------------------------------------------------------------------------ own readers
def merged(words: list[dict]) -> list[dict]:
    """A thousands group printed after a thin space (« 2 014 ») is one number: digit words of a line less than 4 points apart."""
    out: list[dict] = []
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        p = out[-1] if out else None
        if (p and round(p["top"]) == round(w["top"]) and re.fullmatch(r"\d+", p["text"]) and re.fullmatch(r"\d{3}", w["text"])
                and w["x0"] - p["x1"] < 4):
            out[-1] = {**p, "text": p["text"] + w["text"], "x1": w["x1"]}
        else:
            out.append(dict(w))
    return out


@lru_cache(maxsize=1)
def own_m2022() -> dict:
    """Tableau B read from the PDF by geometry: numbers are right-aligned in 9 columns (their edges = the median right edge of
    each column over the lines printing 9 numbers); a lone « – » belongs to the column on its right; a row (family code,
    « Ensemble du domaine X », « Autres », « Ensemble ») takes the first full numeric line at or after its heading."""
    import pdfplumber
    num = re.compile(r"–?\d+")
    out: dict[str, list[int]] = {}
    with pdfplumber.open(one(M2022_PDF)) as pdf:
        start = next(i for i, pg in enumerate(pdf.pages) if "Tableau B – Évolution de l’emploi et des postes" in (pg.extract_text() or ""))
        i = start
        while True:
            pg = pdf.pages[i]
            lines: dict[int, list] = {}
            for w in merged(pg.extract_words()):
                if w["top"] < pg.height - 60:
                    lines.setdefault(round(w["top"]), []).append(w)
            full = [sorted(w["x1"] for w in ws if num.fullmatch(w["text"]))
                    for ws in lines.values() if sum(bool(num.fullmatch(w["text"])) for w in ws) == 9]
            assert full, i
            edges = [sorted(f[j] for f in full)[len(full) // 2] for j in range(9)]
            pending = None
            for top in sorted(lines):
                ws = sorted(lines[top], key=lambda w: w["x0"])
                first = ws[0]["text"]
                txt = " ".join(w["text"] for w in ws)
                head = None
                if re.fullmatch(r"[A-Z]\d[A-Z](?:-[A-Z]\d[A-Z])?", first) and ws[0]["x0"] < 100:
                    head = first
                elif txt.startswith("Ensemble du domaine "):
                    head = "domaine:" + txt.split()[3]
                elif first == "Autres" and ws[0]["x0"] < 100:
                    head = "AUTRES"
                elif first == "Ensemble" and len(ws) > 1 and ws[1]["text"] != "du":
                    head = "ENSEMBLE"
                if head:
                    pending = head
                cols: dict[int, int] = {}
                minus: set[int] = set()
                for w in ws:
                    if num.fullmatch(w["text"]):
                        k = min(range(9), key=lambda j: abs(edges[j] - w["x1"]))
                        if abs(edges[k] - w["x1"]) < 4 and k not in cols:
                            cols[k] = -int(w["text"][1:]) if w["text"].startswith("–") else int(w["text"])
                    elif w["text"] == "–":
                        right = [j for j in range(9) if edges[j] > w["x1"]]
                        if right:
                            minus.add(right[0])
                if pending and len(cols) == 9:
                    out[pending] = [-cols[j] if j in minus else cols[j] for j in range(9)]
                    pending = None
            text = pg.extract_text() or ""
            if "Source : Insee, enquêtes Emploi 1991 à 2012" in text and i > start or i > start + 6:
                break
            i += 1
    return out


@lru_cache(maxsize=1)
def own_m2020() -> dict:
    """The « Tableau de synthèse » read by pdfplumber's words (not pdftotext): digit words less than 4 points apart are one
    number (« 1 456 »), a line = words of the same top; a row = a code at the start of a line (family, « Ensemble du domaine X »,
    « Autres », « Ensemble »), its numbers = the trailing numeric words of its line, else of the next line carrying at least
    nine of them; « 2,3 » is a decimal."""
    import pdfplumber
    tok = re.compile(r"^[+-]?\d+(?:,\d+)?$")
    lines: list[list[str]] = []
    with pdfplumber.open(ROOT / "data" / "sources" / "epoque" / "2012-022-2.pdf") as pdf:
        for pg in pdf.pages:
            if "Tableau de synthèse" not in (pg.extract_text() or ""):
                continue
            words = merged(pg.extract_words())
            # the right margin prints « Source : Insee … projections » beside the rows: every word from its column on is out
            marge = min((w["x0"] for w in words if w["text"] == "Source" and w["x0"] > pg.width / 2), default=pg.width)
            groups: list[list] = []
            for w in sorted((w for w in words if w["x0"] < marge - 1), key=lambda w: w["top"]):
                if groups and w["top"] - groups[-1][-1]["top"] <= 2:      # same printed line (tops differ by a rounding)
                    groups[-1].append(w)
                else:
                    groups.append([w])
            lines += [[w["text"] for w in sorted(g, key=lambda w: w["x0"])] for g in groups]
    out: dict[str, list[float]] = {}
    pending = None
    for w in lines:
        code = re.match(r"([A-X]\d[A-Z]-[A-X]\d[A-Z])|([A-X]\d[A-Z])(?![A-Z0-9])", w[0])
        if code:                                    # « D0Z-D3ZONQ »: the code glued to the label's first word
            pending = code.group(1) or code.group(2)
        elif w[:3] == ["Ensemble", "du", "domaine"]:
            pending = "domaine:" + w[3]
        elif w[0] == "Autres":
            pending = "AUTRES"
        elif w[0].startswith("Ensemble") and (len(w) == 1 or w[1] != "du"):
            pending = "ENSEMBLE"
        if pending is None:
            continue
        nums: list[str] = []
        for t in reversed(w):
            if not tok.match(t):
                break
            nums.insert(0, t)
        if len(nums) >= 9:
            out[pending] = [float(x.replace(",", ".")) for x in nums]
            pending = None
    return out


@lru_cache(maxsize=1)
def fo_text() -> str:
    import pdfplumber
    with pdfplumber.open(one(FO_PDF)) as pdf:
        return "\n".join(pg.extract_text() or "" for pg in pdf.pages if "Rank" in (pg.extract_text() or ""))


def own_fo() -> list[tuple]:
    rows = []
    for line in fo_text().splitlines():
        t = line.split()
        if len(t) >= 4 and re.fullmatch(r"\d+\.", t[0]) and re.fullmatch(r"[01](\.\d+)?", t[1]):
            lab = t[2] if t[2] in ("0", "1") and re.fullmatch(r"\d\d-\d{4}", t[3]) else None
            soc = t[3] if lab is not None else t[2]
            if re.fullmatch(r"\d\d-\d{4}", soc):
                rows.append((int(t[0][:-1]), float(t[1]), None if lab is None else int(lab), soc))
    return rows


@lru_cache(maxsize=1)
def own_bmo() -> dict:
    import io

    import pandas as pd
    with zipfile.ZipFile(SOURCES / "bmo_donnees_consolidees_2015.zip") as z:
        name = [n for n in z.namelist() if n.lower().endswith(".xls")][0]
        df = pd.read_excel(io.BytesIO(z.read(name)), sheet_name=None, engine="xlrd", dtype={"Métier": str, "Code bassin 2015": str})
    df = next(v for k, v in df.items() if k.lower().startswith("resmet"))
    g = df.groupby("Métier").agg(p=("Projets de recrutement totaux", "sum"), d=("Projets de recrutement difficiles", "sum"),
                                 s=("Projets de recrutement saisonniers", "sum"), b=("Code bassin 2015", "nunique"))
    return {k: (r.p, r.d, r.s, int(r.b)) for k, r in g.iterrows()}


def crafted_portraits(path: Path) -> None:
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Année", "Code FAP", "Libellé", "Effectif"])
    for y in range(2013, 2018):
        ws.append([y, "A0X", "Agriculteurs", 1000 + y])
        ws.append([y, "B1X", "Ouvriers", 2000 + y])
    wb.save(path)


# ------------------------------------------------------------------------------------------------------------ checks
@check("TP1 guard: no year after 2015 is read before the minimum detectable effect is published")
def tp1(c: Ctx):
    T = c.T
    msgs, ok = [], True
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "p.xlsx"
        crafted_portraits(p)
        published = T.EMPREINTE_EDM
        T.EMPREINTE_EDM = None          # the guard itself, whatever the state of the repository
        try:
            try:
                T.portraits(2016, path=p)
                refused = False
            except T.PortraitsFermes:
                refused = True
            except Exception:  # noqa: BLE001
                refused = False
        finally:
            T.EMPREINTE_EDM = published
        rows = T.portraits(path=p)
        years = sorted({r[0] for r in rows})
        ok &= refused and years == [2013, 2014, 2015] and len(rows) == 6
        msgs.append(f"shut: 2016 refused {refused}; default years read {years}")
        if published is not None:      # opened: a later year is read only when asked for
            later = sorted({r[0] for r in T.portraits(2016, path=p)})
            ok &= later == [2013, 2014, 2015, 2016]
            msgs.append(f"opened: years read up to 2016 {later}")
    if c.real and (SOURCES / T.PORTRAITS).exists():
        rows = T.portraits()
        years = sorted({r[0] for r in rows})
        codes = {r[1] for r in rows if len(r[1]) == 3}
        ok &= bool(years) and years[0] == 2004 and years[-1] == 2015 and len(codes) >= 80
        msgs.append(f"real file: years {years[0] if years else None}-{years[-1] if years else None}, {len(codes)} FAP86 families")
    return ok, "; ".join(msgs)


@check("TP2 one door: only robustesse_t1 names the portraits' employment file")
def tp2(c: Ctx):
    allowed = {"robustesse_t1.py", "sources.py", "redteam_t1.py"}
    hits = []
    for folder in ("suptracker", "scripts", "tests"):
        for p in (ROOT / folder).rglob("*.py"):
            if p.name in allowed:
                continue
            s = p.read_text(encoding="utf-8", errors="ignore")
            if "Dynamique de l" in s or re.search(r"\bPORTRAITS\b", s) and "robustesse_t1" in s:
                hits.append(str(p.relative_to(ROOT)))
    return not hits, f"other readers {hits}"


@check("TP3 Métiers 2022, Tableau B: module parse = CSV = an independent reading of the PDF by column position")
def tp3(c: Ctx):
    T = c.T
    txt = T.M2022_TXT.read_text(encoding="utf-8")
    parsed = T.parse_metiers2022(txt)
    stored = T.metiers2022()
    same_csv = [{k: r[k] for k in T.M2022_FIELDS} for r in parsed] == [{k: r[k] for k in T.M2022_FIELDS} for r in stored]
    own = own_m2022()
    key = {"famille": lambda r: r["code"], "domaine": lambda r: "domaine:" + r["code"], "ensemble": lambda r: "ENSEMBLE"}
    diff = [key[r["niveau"]](r) for r in parsed if own.get(key[r["niveau"]](r)) != [r[k] for k in T.M2022_COLS]]
    extra = sorted(set(own) - {key[r["niveau"]](r) for r in parsed})
    fresh = "pdftotext absent"
    if shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", "-layout", str(one(M2022_PDF)), "-"], capture_output=True, text=True, check=True).stdout
        fresh = T.table_slice(out) == txt
    ok = same_csv and not diff and not extra and len(parsed) == len(own) and fresh is not False
    return ok, (f"{len(parsed)} rows parsed, {len(own)} read by position; parse = CSV {same_csv}; differ {diff[:5]}; "
                f"only in the PDF {extra[:5]}; kept text = pdftotext {fresh}")


@check("TP4 Tableau B sums: families add up to their domain, domains + Autres to Ensemble (published rounding)")
def tp4(c: Ctx):
    T = c.T
    rows = T.parse_metiers2022(T.M2022_TXT.read_text(encoding="utf-8"))
    fam = [r for r in rows if r["niveau"] == "famille"]
    dom = [r for r in rows if r["niveau"] == "domaine"]
    ens = [r for r in rows if r["niveau"] == "ensemble"]
    bad = []
    for d in dom:
        fs = [r for r in fam if r["domaine"] == d["code"]]
        tol = max(1, len(fs) / 2)
        for k in T.M2022_COLS:
            if not fs or abs(d[k] - sum(r[k] for r in fs)) > tol:
                bad.append((d["code"], k))
    parts = dom + [r for r in fam if r["code"] == "AUTRES"]
    if len(ens) != 1:
        bad.append(("ensemble", len(ens)))
    else:
        for k in T.M2022_COLS:
            if abs(ens[0][k] - sum(r[k] for r in parts)) > len(parts) / 2:
                bad.append(("ENSEMBLE", k))
    letter = [r["code"] for r in fam if r["code"] != "AUTRES" and r["code"][0] != r["domaine"]]
    codes = [r["code"] for r in fam]
    neg = [r["code"] for r in fam if r["emploi_2022"] - r["creations_central"] <= 0]
    ok = not bad and len(dom) == 20 and not letter and len(codes) == len(set(codes)) == 83 and not neg
    return ok, f"{len(dom)} domains, {len(fam)} families; sums off {bad[:6]}; wrong domain {letter}; employment 2012 not positive {neg}"


@check("TP5 Frey and Osborne: CSV = module parse of the PDF = an independent reading; 702 ranks, 70 hand labels")
def tp5(c: Ctx):
    T = c.T
    stored = T.frey_osborne()
    parsed = T.parse_frey_osborne(fo_text())
    num = lambda rs: [(r["rang"], r["probabilite"], r["etiquette"], r["soc"]) for r in rs]
    own = own_fo()
    ranks = [r["rang"] for r in stored] == list(range(1, 703))
    probs = [r["probabilite"] for r in stored]
    mono = all(0 <= a <= b <= 1 for a, b in zip(probs, probs[1:]))
    socs = len({r["soc"] for r in stored}) == 702
    labels = sum(r["etiquette"] is not None for r in stored)
    ok = num(stored) == num(parsed) == own and ranks and mono and socs and labels == 70
    return ok, (f"CSV = parse {num(stored) == num(parsed)}; = own reading {num(stored) == own}; ranks 1-702 {ranks}; "
                f"non-decreasing {mono}; unique SOC {socs}; hand labels {labels}")


@check("TP6 BMO 2015: CSV = module sum = an independent pandas sum; 1.74 million plans; codes of the Dares matrix")
def tp6(c: Ctx):
    T = c.T
    stored = {r["metier"]: r for r in T.bmo2015()}
    mod = {r["metier"]: r for r in T.parse_bmo2015()}
    own = own_bmo()
    close = lambda a, b: abs(a - b) <= 0.06
    diff = [k for k in own if k not in mod or not (close(mod[k]["projets"], own[k][0]) and close(mod[k]["difficiles"], own[k][1])
            and close(mod[k]["saisonniers"], own[k][2]) and mod[k]["bassins"] == own[k][3])]
    same = all(stored.get(k, {}).get(f) == mod[k][f] for k in mod for f in ("projets", "difficiles", "saisonniers", "bassins"))
    total = round(sum(v[0] for v in own.values()))
    codes = {r[0] for r in T.bascule()}
    unknown = sorted(set(own) - codes)
    ok = not diff and same and len(stored) == len(mod) == len(own) and total == BMO_TOTAL and not unknown
    return ok, f"{len(own)} métiers; differ {diff[:5]}; CSV = module {same}; total {total}; not in the Dares matrix {unknown}"


@check("TP7 dates and freeze: era sources published before the end of 2015; the outcome's digest unset or published")
def tp7(c: Ctx):
    T = c.T
    late = {k: v for k, v in T.DATES.items() if v[:4] > str(T.ANNEE_ORIGINE)}
    need = {"metiers2022", "frey_osborne", "bmo2015"} - set(T.DATES)
    digest_ok = T.EMPREINTE_EDM is None
    if T.EMPREINTE_EDM is not None:
        pub = [p for p in (ROOT / "docs" / "robustesse").glob("edm-t1p*")
               if hashlib.sha256(p.read_bytes()).hexdigest() == T.EMPREINTE_EDM]
        digest_ok = bool(pub)
    ok = not late and not need and digest_ok and T.ANNEE_ORIGINE == 2015
    return ok, f"published after the origin {late}; undated {need}; digest unset or published {digest_ok}"


@check("TP10 Métiers 2020: module parse = CSV = an independent pdfplumber reading; sums; published before the origin 2012")
def tp10(c: Ctx):
    T = c.T
    txt = T.M2020_TXT.read_text(encoding="utf-8")
    parsed = T.parse_metiers2020(txt)
    stored = T.metiers2020()
    norm = lambda rs: [{k: r[k] for k in T.M2020_FIELDS} for r in rs]
    same_csv = norm(parsed) == norm(stored)
    key = lambda r: {"famille": r["code"], "domaine": "domaine:" + r["code"], "ensemble": "ENSEMBLE"}[r["niveau"]]
    own = own_m2020()
    diff = []
    for r in parsed:
        o = own.get(key(r))
        mine = [r[k] for k in T.M2020_COLS if r[k] is not None]
        if o is None or [round(v, 1) for v in o] != [round(v, 1) for v in mine]:
            diff.append(key(r))
    extra = sorted(set(own) - {key(r) for r in parsed})
    fresh = "pdftotext absent"
    if shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", "-layout", str(T.M2020_PDF), "-"], capture_output=True, text=True, check=True).stdout
        fresh = T.table_slice_m2020(out) == txt
    # without pdftotext (the CI runners): the slice re-run on the kept text with a crafted right margin must give it back
    rows = txt.split("\n")[:-1]
    col = max(map(len, rows)) + 4
    margin = T.table_slice_m2020("\n".join([r.ljust(col) + "Source : Insee, essai" for r in rows] + [T._M20_END + " fin"])) == txt
    fam = [r for r in parsed if r["niveau"] == "famille"]
    dom = [r for r in parsed if r["niveau"] == "domaine"]
    ens = [r for r in parsed if r["niveau"] == "ensemble"]
    sums = [r["code"] for r in parsed
            if abs(r["creations_2010_2020"] + r["departs_2010_2020"] - r["postes_2010_2020"]) > 1]
    cols = ("emploi_2020", "creations_2010_2020", "departs_2010_2020", "postes_2010_2020")
    for d in dom:
        fs = [r for r in fam if r["domaine"] == d["code"]]
        for k in cols:
            if not fs or abs(d[k] - sum(r[k] for r in fs)) > max(1, len(fs) / 2):
                sums.append(f"domaine {d['code']} {k}")
    parts = dom + [r for r in fam if r["code"] == "AUTRES"]
    for k in cols:
        if len(ens) != 1 or abs(ens[0][k] - sum(r[k] for r in parts)) > max(1, len(parts) / 2):
            sums.append(f"ensemble {k}")
    codes = [r["code"] for r in fam]
    letter = [r["code"] for r in fam if r["code"] != "AUTRES" and r["code"][0] != r["domaine"]]
    neg = [r["code"] for r in fam if r["emploi_2020"] - r["creations_2010_2020"] <= 0]
    early = T.DATES.get("metiers2020", "9999")[:4] <= str(T.ORIGINE_2012) and set(T.DATES_2012) <= set(T.DATES)
    ok = (same_csv and not diff and not extra and fresh is not False and not sums and margin and len(dom) == 20
          and len(codes) == len(set(codes)) == 83 and not letter and not neg and early)
    return ok, (f"{len(parsed)} rows; parse = CSV {same_csv}; differ from pdfplumber {diff[:5]}; only in the PDF {extra[:5]}; "
                f"kept text = pdftotext {fresh}; margin cut {margin}; sums off {sums[:5]}; {len(dom)} domains, {len(codes)} rows (families + Autres); "
                f"wrong domain {letter}; employment 2010 not positive {neg}; published before the origin {early}")


V9 = ROOT / "docs" / "robustesse" / "preenregistrement-v9.md"


@check("TP11 freeze of pre-registration v9: the Métiers 2020 PDF, CSV and table text have the frozen digests")
def tp11(c: Ctx):
    if not V9.exists():
        return False, "pre-registration v9 missing"
    rows = frozen_files(V9.read_text())
    bad = [f for f, h in rows if not (ROOT / f).exists() or hashlib.sha256((ROOT / f).read_bytes()).hexdigest() != h]
    need = {c.T.M2020_PDF.name, c.T.M2020_CSV.name, c.T.M2020_TXT.name}
    named = {Path(f).name for f, _ in rows}
    return not bad and need <= named, f"{len(rows)} files frozen; changed or missing {bad}; unnamed {sorted(need - named)}"


MUTANTS = [
    ("t1", "guard off", "if annee_max > ANNEE_ORIGINE and EMPREINTE_EDM is None:", "if False:", {"TP1"}),
    ("t1", "later rows kept", "            if year > annee_max:\n                continue\n", "", {"TP1"}),
    ("t1", "minus sign lost", "return -v if neg else v", "return v", {"TP3"}),
    ("t1", "thousands split", r'_NUM = r"(?:–|-)?\s*\d{1,3}(?: \d{3})*"', r'_NUM = r"(?:–|-)?\s*\d{1,3}"', {"TP3"}),
    ("t1", "numbers on the next line ignored", '            if nums and not cur["nums"]:', '            if False:', {"TP3"}),
    ("t1", "columns swapped", '("emploi_2022", "creations_1992_2002", "creations_2002_2012",',
     '("emploi_2022", "creations_2002_2012", "creations_1992_2002",', {"TP3"}),
    ("t1", "Autres row dropped", 'elif line.strip().startswith("Autres"):', 'elif False:', {"TP3"}),
    ("t1", "hand label lost", '"etiquette": int(m.group(3)) if m.group(3) else None', '"etiquette": None', {"TP5"}),
    ("t1", "BMO difficult = total", 'a["difficiles"] += float(r[idf] or 0)', 'a["difficiles"] += float(r[it] or 0)', {"TP6"}),
    ("t1", "BMO first basin only", 'a["projets"] += float(r[it] or 0)', 'a["projets"] = float(r[it] or 0)', {"TP6"}),
    ("t1", "era date after the origin", '"metiers2022": "2015-04"', '"metiers2022": "2016-04"', {"TP7"}),
    ("t1", "origin moved", "ANNEE_ORIGINE = 2015 ", "ANNEE_ORIGINE = 2016 ", {"TP1", "TP7"}),
    ("t1", "M2020 decimal comma lost", 'vals = [float(t.replace(" ", "").replace(",", ".")) for t in nums]',
     'vals = [float(t.replace(" ", "").replace(",", "")) for t in nums]', {"TP10"}),
    ("t1", "M2020 Autres dropped", 'elif head == "Autres":\n            niveau, code, dom = "famille", "AUTRES", None',
     'elif head == "Autres":\n            continue', {"TP10"}),
    ("t1", "M2020 columns swapped", '"creations_2010_2020", "departs_2010_2020",\n              "postes_2010_2020"',
     '"departs_2010_2020", "creations_2010_2020",\n              "postes_2010_2020"', {"TP10"}),
    ("t1", "M2020 margin kept", 'return "\\n".join(l[:cut].rstrip() for l in body) + "\\n"',
     'return "\\n".join(l.rstrip() for l in body) + "\\n"', {"TP10"}),
    ("t1", "M2020 date after the origin", '"metiers2020": "2012-03"', '"metiers2020": "2013-03"', {"TP10"}),
    ("t1", "digest set without a file", "EMPREINTE_EDM: str | None = ", 'EMPREINTE_EDM: str | None = "0" * 64 or ', {"TP7"}),
]


V5 = ROOT / "docs" / "robustesse" / "preenregistrement-v5.md"


def frozen_files(text: str) -> list[tuple[str, str]]:
    """(file name or path, digest) of each table row of the pre-registration naming a file and a 64-hex digest."""
    out = []
    for line in text.splitlines():
        cells = re.findall(r"`([^`]+)`", line)
        digs = [x for x in cells if re.fullmatch(r"[0-9a-f]{64}", x)]
        files = [x for x in cells if re.search(r"\.(csv|xlsx?|pdf|zip|txt)$", x)]
        if len(digs) == 1 and len(files) == 1:
            out.append((files[0], digs[0]))
    return out


@check("TP9 freeze of pre-registration v5: every listed file has the digest the document froze")
def tp9(c: Ctx):
    if not V5.exists():
        return False, "pre-registration v5 missing"
    rows = frozen_files(V5.read_text())
    bad = []
    for f, h in rows:
        p = ROOT / f if "/" in f else SOURCES / f
        if not p.exists():
            bad.append(f"{f}: missing")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != h:
            bad.append(f"{f}: digest differs")
    need = {"metiers2022_tableau_b.csv", "frey_osborne_2013.csv", "bmo2015_metiers.csv", c.T.PORTRAITS, c.T.BASCULE}
    named = {Path(f).name for f, _ in rows}
    return not bad and need <= named, f"{len(rows)} files frozen; {bad[:3]}; unnamed {sorted(need - named)}"


def run(real: bool = False, src: dict | None = None, only: set | None = None) -> list[tuple[str, bool, str]]:
    c = Ctx(real, src)
    out = []
    for fn in CHECKS:
        tag = fn.check_name.split()[0]
        if only and tag not in only:
            continue
        try:
            ok, msg = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"crash: {type(e).__name__}: {e}"
        out.append((fn.check_name, ok, msg))
    return out


@check("TP8 mutation test: every seeded bug is caught")
def tp8(c: Ctx):
    missed = []
    for key, name, old, new, expect in MUTANTS:
        if c.src[key].count(old) != 1:
            missed.append(f"{name}: anchor found {c.src[key].count(old)} times")
            continue
        res = run(False, {**c.src, key: c.src[key].replace(old, new)}, only=expect)
        if all(ok for _, ok, _ in res):
            missed.append(name)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.real)
    for name, ok, msg in res:
        print(("PASS " if ok else "FAIL ") + name + "\n     " + msg)
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
