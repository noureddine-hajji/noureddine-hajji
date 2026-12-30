#!/usr/bin/env python
"""Red team of the terminale averages of those who joined a formation (owner, 2026-12-12: « commence par l'affichage des
moyennes des admis », step 1: DISPLAY only).

Each Parcoursup fiche prints, per type of bac, the general averages of the lycéens who JOINED the formation, in tenths of
pupils. `profil_officiel.build` keeps them in `core.fiche_moyennes`, `profil_officiel.moyennes` serves them with the
formation page, `ficheMoyennesCard` prints them. No zone reads them.

  MA1 the table: every band re-read from the harvest with this file's own reader (its own closed shapes), on the formations
      the warehouse keeps; nothing more, nothing less, nothing rounded.
  MA2 hostile cells: every malformed cell raises; ONE bad cell drops all the bands of its formation and nothing else.
  MA3 serving: only a bac whose candidates are the ministry's, only the page's own campaign, an unread formation said so,
      re-derived with this file's own SQL; the route is wired as written.
  MA4 the page (Node): where an average stands among the bands = this file's oracle for every tenth from 8 to 20; the card
      prints the bands as published, says who is counted, « pas vos chances », the source, escapes what it is given, and
      prints no percentage.
  MA5 display only: no zone, list or search module reads the bands; the card sits in the folded admission figures.
  MA6 docs: README, CLAUDE.md, test file, CI duration.
  MA7 mutation test.

    python scripts/redteam_moyennes_admis.py [--real]
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
import nodefile  # noqa: E402
import redteam_profil_officiel as FO  # noqa: E402  (the crafted world and the in-memory module loader)

WAREHOUSE = ROOT / "data" / "suptracker.duckdb"
STORE = ROOT / "data" / "fiches" / "profil"
APP = ROOT / "suptracker" / "static" / "app.js"
BACS = ("bg", "bt", "bp")
SHAPES = {"1-8-1", "1-9", "9-1", "10"}
CHECKS = []

B181 = "[[1, 14.0, 15.0], [8, 15.0, 17.99], [1, 18.0, 19.0]]"
B19 = "[[1, 9.0, 11.0], [9, 11.0, 16.5]]"
B91 = "[[9, 10.0, 13.99], [1, 14.0, 17.0]]"
B10 = "[[10, 12.0, 18.99]]"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def crafted() -> list[dict]:
    """The crafted fiche rows of the rate's red team, with bands: 101 three shapes; 102 a band beside a bac without
    candidates; 103 bands on a bac the ministry counts otherwise (bp) and on one it counts alike (bg); 104 bands on a bac
    outside 5 % (bg, never served) and inside (bt); 106 a year the ministry has not published; 101 in 2024."""
    rows = [dict(r) for r in FO.GOOD]
    put = {("101", "2025", "bg"): (B181, "3"), ("101", "2025", "bt"): (B19, "2"), ("101", "2025", "bp"): (B10, "1"),
           ("102", "2025", "bg"): (B91, "3"), ("103", "2025", "bg"): (B181, "3"), ("103", "2025", "bp"): (B19, "3"),
           ("104", "2025", "bg"): (B181, "3"), ("104", "2025", "bt"): (B91, "3"), ("106", "2026", "bg"): (B10, "3"),
           ("101", "2024", "bg"): (B19, "3")}
    for r in rows:
        r["moyennes"], r["base_ans"] = put.get((r["cod_aff_form"], r["annee"], r["bac"]), ("", ""))
    return rows


class Ctx:
    def __init__(self, real: bool = False, mod=None, rows: list[dict] | None = None):
        import duckdb

        self.real = bool(real and WAREHOUSE.exists() and (STORE / "profil.csv").exists())
        self.mod = mod or FO.module()
        self.tmp = Path(tempfile.mkdtemp(prefix="rt_moy_"))
        self.con = duckdb.connect(":memory:")
        if self.real and rows is None:
            self.store = STORE
            self.con.execute(f"ATTACH '{WAREHOUSE}' AS w (READ_ONLY)")
            self.con.execute("CREATE SCHEMA core")
            self.con.execute("""CREATE TABLE core.formation_year AS SELECT cod_aff_form, session, nb_voe_pp_bg, nb_voe_pp_bt,
                nb_voe_pp_bp FROM w.core.formation_year""")
            self.con.execute("DETACH w")
        else:
            self.real = False
            FO.world(self.con)
            self.store = FO.write(self.tmp / "profil", crafted() if rows is None else rows)
        self.info = self.mod.build(self.con, self.store)

    def close(self):
        self.con.close()
        shutil.rmtree(self.tmp, ignore_errors=True)


# ------------------------------------------------------------------------------------------------------ own reader
NUM = r"(\d{1,2}(?:\.\d{1,2})?)"
ITEM = re.compile(rf"\[(\d{{1,2}}), {NUM}, {NUM}\]")


def own_bands(cell: str, base: str):
    """This file's reading of one harvested cell: (years, [(pupils, low, high), …]), None for an empty cell, the string "bad"
    for anything but the fiche's closed shapes. Written apart from the module: a pattern on the text, not a JSON walk."""
    cell, base = cell.strip(), base.strip()
    if not cell:
        return None if not base else "bad"
    if base not in ("1", "2", "3") or not cell.startswith("[[") or not cell.endswith("]]"):
        return "bad"
    items = ITEM.findall(cell)
    if "[" + ", ".join(f"[{n}, {a}, {b}]" for n, a, b in items) + "]" != cell:
        return "bad"
    got = [(int(n), float(a), float(b)) for n, a, b in items]
    if "-".join(str(n) for n, _, _ in got) not in SHAPES:
        return "bad"
    prev = None
    for _, a, b in got:
        if not (0 <= a <= b <= 20) or (prev is not None and not (prev <= a <= prev + 0.0101)):
            return "bad"
        prev = b
    return int(base), got


def expected(store: Path, kept: set) -> dict:
    by: dict = {}
    with open(Path(store) / "profil.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            by.setdefault((r["cod_aff_form"].strip(), r["annee"].strip()), []).append(r)
    out = {}
    for (cod, annee), rows in by.items():
        if not annee.isdigit() or (cod, int(annee)) not in kept:
            continue
        read = {r["bac"].strip(): own_bands(r.get("moyennes") or "", r.get("base_ans") or "") for r in rows}
        if "bad" in read.values():
            continue
        out.update({(cod, int(annee), bac): v for bac, v in read.items() if v})
    return out


def ma1(c: Ctx) -> list[str]:
    kept = {(a, b) for a, b in c.con.execute("SELECT DISTINCT cod_aff_form, annee FROM core.fiche_profil").fetchall()}
    want = expected(c.store, kept)
    got = {(cod, an, bac): (base, [tuple(t) for t in json.loads(tr)])
           for cod, an, bac, base, tr in c.con.execute("SELECT * FROM core.fiche_moyennes").fetchall()}
    bad = []
    if set(got) != set(want):
        bad.append(f"{len(set(want) - set(got))} bands missing, {len(set(got) - set(want))} in excess: "
                   f"{sorted(set(want) ^ set(got))[:3]}")
    diff = [k for k in set(got) & set(want) if got[k] != want[k]]
    if diff:
        bad.append(f"{len(diff)} bands differ from the harvest: {diff[0]} {got[diff[0]]} for {want[diff[0]]}")
    if not want:
        bad.append("no band to compare")
    if c.info.get("moyennes") != len(got):
        bad.append("the build's own count is not the table's")
    return bad


@check("MA1 the table holds every harvested band of the formations kept, re-read by an independent reader")
def t1(c):
    bad = ma1(c)
    n = c.con.execute("SELECT count(*), count(DISTINCT cod_aff_form) FROM core.fiche_moyennes").fetchone()
    return not bad, f"{n[0]} bands of {n[1]} formations ({'real' if c.real else 'crafted'}), unreadable formations {c.info.get('moyennes_illisibles')}; {bad[:2]}"


# ------------------------------------------------------------------------------------------------------ MA2 hostile
HOSTILE = [  # (cell, years)
    ("[[1, 14.0, 15.0], [8, 15.0, 17.99], [1, 18.0, 19.0]]", ""), (B181, "0"), (B181, "4"), (B181, "trois"), ("", "3"),
    ("[[2, 14.0, 15.0], [7, 15.0, 17.99], [1, 18.0, 19.0]]", "3"), ("[[5, 10.0, 12.0], [5, 12.0, 14.0]]", "3"),
    ("[[1, 14.0, 15.0], [8, 15.0, 17.99]]", "3"), ("[[1, 14.0, 15.0], [8, 13.0, 17.99], [1, 18.0, 19.0]]", "3"),
    ("[[1, 14.0, 15.0], [8, 15.0, 17.99], [1, 19.0, 19.5]]", "3"), ("[[1, 15.0, 14.0], [9, 15.0, 17.0]]", "3"),
    ("[[10, 12.0, 20.5]]", "3"), ("[[10, -1.0, 12.0]]", "3"), ("[[10, 12.0]]", "3"), ("[10, 12.0, 14.0]", "3"),
    ('[["10", 12.0, 14.0]]', "3"), ("[[10.0, 12.0, 14.0]]", "3"), ("[[true, 12.0, 14.0]]", "3"), ("[[10, NaN, 14.0]]", "3"),
    ("[[10, 12.0, 14.0]", "3"), ("{}", "3"), ("null", "3"), ("<script>", "3"), ("[[10, 12.0, 14.0], []]", "3"),
    ("[[1, 14.0, 15.0], [8, 15.0, 17.99], [1, 18.0, 19.0], [0, 19.0, 20.0]]", "3"),
]


def ma2(mod) -> list[str]:
    bad = []
    for cell, base in HOSTILE:
        try:
            got = mod.tranches(cell, base)
        except ValueError:
            continue
        except Exception as e:  # noqa: BLE001
            bad.append(f"{cell[:30]!r}: {type(e).__name__} instead of a refusal")
            continue
        bad.append(f"accepted {cell[:40]!r} with years {base!r}: {got}")
    for cell, base, n in ((B181, "3", 3), (B19, "1", 2), (B91, "2", 2), (B10, "3", 1)):
        try:
            got = mod.tranches(cell, base)
        except ValueError as e:
            bad.append(f"refused a printed shape {cell}: {e}")
            continue
        if not got or got[0] != int(base) or len(got[1]) != n or got[1] != json.loads(cell):
            bad.append(f"a printed shape is not kept as printed: {got}")
    if mod.tranches("", "") is not None or mod.tranches(None, None) is not None:
        bad.append("an empty cell is not « no band »")
    # one bad cell: its formation loses every band, keeps its rates; the others keep theirs
    rows = crafted()
    for r in rows:
        if (r["cod_aff_form"], r["annee"], r["bac"]) == ("101", "2025", "bt"):
            r["moyennes"] = "[[1, 9.0, 11.0], [9, 10.0, 16.5]]"
    c = Ctx(False, mod, rows)
    try:
        left = {(a, b) for a, b in c.con.execute("SELECT DISTINCT cod_aff_form, annee FROM core.fiche_moyennes").fetchall()}
        if ("101", 2025) in left:
            bad.append("a formation with one unreadable cell keeps some of its bands")
        if not {("102", 2025), ("103", 2025), ("101", 2024)} <= left:
            bad.append(f"one unreadable cell removed other formations' bands: {sorted(left)}")
        if c.con.execute("SELECT count(*) FROM core.fiche_profil WHERE cod_aff_form = '101' AND annee = 2025").fetchone()[0] != 3:
            bad.append("an unreadable band removed the formation's rates")
        if c.info.get("moyennes_illisibles") != 1:
            bad.append(f"the unreadable formation is not counted: {c.info.get('moyennes_illisibles')}")
    finally:
        c.close()
    return bad


@check("MA2 hostile cells: every malformed cell refused; one bad cell drops its formation's bands whole, nothing else")
def t2(c):
    bad = ma2(c.mod)
    return not bad, f"{len(HOSTILE)} hostile cells; {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ MA3 serving
def own_served(con, cod: str, annee: int):
    if not con.execute("SELECT count(*) FROM core.fiche_profil WHERE annee = ?", [annee]).fetchone()[0]:
        return None
    ok = {b: g for b, g in con.execute("""SELECT bac, integres FROM core.fiche_profil
        WHERE cod_aff_form = ? AND annee = ? AND concorde""", [cod, annee]).fetchall()}
    lue = con.execute("SELECT count(*) FROM core.fiche_profil WHERE cod_aff_form = ? AND annee = ?", [cod, annee]).fetchone()[0] > 0
    bacs = {b: {"tranches": json.loads(tr), "base_ans": base, "integres": ok[b]}
            for b, base, tr in con.execute("""SELECT bac, base_ans, tranches FROM core.fiche_moyennes
                WHERE cod_aff_form = ? AND annee = ?""", [cod, annee]).fetchall() if b in ok}
    return {"annee": annee, "lue": lue, "bacs": bacs}


def ma3(c: Ctx) -> list[str]:
    bad = []
    if c.real:
        years = [y for (y,) in c.con.execute("SELECT DISTINCT annee FROM core.fiche_profil").fetchall()]
        cods = [x for (x,) in c.con.execute("""SELECT DISTINCT cod_aff_form FROM core.fiche_profil
            ORDER BY hash(cod_aff_form) LIMIT 400""").fetchall()] + ["999999999"]
        cases = [(x, y) for x in cods for y in years + [min(years) - 1]]
    else:
        cases = [(str(x), y) for x in (101, 102, 103, 104, 105, 106, 107, 110, 999) for y in (2023, 2024, 2025, 2026)]
    served = 0
    for cod, annee in cases:
        got, want = c.mod.moyennes(c.con, cod, annee), own_served(c.con, cod, annee)
        served += bool(got and got["bacs"])
        if got != want:
            bad.append(f"{cod} {annee}: {got} for {want}")
    if not served:
        bad.append("no served band among the cases")
    if not c.real:
        g = c.mod.moyennes(c.con, "104", 2025)
        if "bg" in g["bacs"] or "bt" not in g["bacs"]:
            bad.append("a bac whose candidates are not the ministry's is served (or the concordant one is not)")
        if c.mod.moyennes(c.con, "999", 2025) != {"annee": 2025, "lue": False, "bacs": {}}:
            bad.append("an unread formation is not said unread")
        if c.mod.moyennes(c.con, "101", 2023) is not None:
            bad.append("a campaign without fiche figures is not None")
        if (c.mod.moyennes(c.con, "101", 2024) or {}).get("bacs", {}).get("bg", {}).get("tranches") != json.loads(B19):
            bad.append("an older campaign's page does not read its own year")
    api = apitext.API.read_text(encoding="utf-8")
    for anchor in ('"fiche_moyennes": _fiche_moyennes_block(rec)', 'return PO.moyennes(_con().cursor(), rec["cod_aff_form"], rec["session"])'):
        if api.count(anchor) != 1:
            bad.append(f"api wiring: {anchor[:40]!r} found {api.count(anchor)} times")
    return bad


@check("MA3 serving: a concordant bac only, the page's own campaign, an unread formation said; wired in /api/formation")
def t3(c):
    bad = ma3(c)
    return not bad, f"{'real sample' if c.real else 'crafted cases'}; {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ MA4 page
PAGE_PROG = r"""
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
const fmt = (x, d) => Number(x).toLocaleString("fr-FR", { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 });
const moyenneText = (m) => `${fmt(m, 1)}/20`;
const SERIE_TXT = { bg: "bac général", bt: "bac technologique", bp: "bac professionnel" };
let PROFILE = null;
const bacProfile = () => PROFILE;
const vxProfile = (p) => ({ ...p, moyenne: p.moyenne === undefined ? null : p.moyenne });
__SRC__
const inp = JSON.parse(require("fs").readFileSync(0, "utf8"));
const places = inp.places.map(([tr, g]) => fmPlace(tr, g));
const cards = inp.cards.map(([fm, r, prof]) => { PROFILE = prof; return ficheMoyennesCard(fm, r); });
process.stdout.write(JSON.stringify({ places, cards, notes: inp.notes.map(fmNote) }));
"""
PAGE_FUNCS = ("fmNote", "fmBand", "fmPlace", "fmPlaceTxt", "fmBlock", "ficheMoyennesCard")
BANDS = [json.loads(x) for x in (B181, B19, B91, B10)]
HOSTILE_URL = '"><img src=x onerror=alert(1)>'


def place_oracle(tr, g):
    if g < tr[0][1]:
        return {"k": "sous"}
    if g > tr[-1][2]:
        return {"k": "sur"}
    hit = [i for i, (_, a, b) in enumerate(tr) if a <= g <= b]
    if len(hit) == 2:
        return {"k": "limite", "i": hit[0]}
    return {"k": "dans", "i": hit[0]} if hit else {"k": "entre"}


def fr(x: float) -> str:
    return (f"{x:.2f}".rstrip("0").rstrip(".")).replace(".", ",")


def page_cases():
    places = [[tr, round(8 + k / 10, 1)] for tr in BANDS for k in range(121)]
    block = lambda cell, n: {"tranches": json.loads(cell), "base_ans": n, "integres": 30}  # noqa: E731
    full = {"annee": 2025, "lue": True, "bacs": {"bg": block(B181, 3), "bt": block(B19, 1), "bp": block(B10, 2)}}
    r = {"fiche_url": "https://dossierappel.parcoursup.fr/x?a=1&b=2", "cod_aff_form": "101"}
    cards = [
        [full, r, {"serie": "bg", "moyenne": 16.2}],                   # 0 placed inside the middle band
        [full, r, {"serie": "bg"}],                                     # 1 no average: prompt, no placement
        [full, r, {"serie": "bt", "moyenne": 11.0}],                    # 2 on the shared bound
        [full, r, None],                                                # 3 no profile: the three bacs
        [{"annee": 2025, "lue": True, "bacs": {"bg": block(B181, 3)}}, r, {"serie": "bp", "moyenne": 12}],   # 4 own bac absent
        [{"annee": 2025, "lue": True, "bacs": {}}, r, {"serie": "bg", "moyenne": 12}],                       # 5 nothing published
        [{"annee": 2025, "lue": False, "bacs": {}}, r, None],           # 6 not read
        [None, r, {"serie": "bg"}],                                     # 7 no block: no card
        [full, {"fiche_url": HOSTILE_URL, "cod_aff_form": HOSTILE_URL}, {"serie": "bg", "moyenne": 19.5}],   # 8 hostile, above
        [full, r, {"serie": "bg", "moyenne": 9.0}],                     # 9 below
        [full, r, {"statut": "reorientation"}],                         # 10 a profile without a bac route
    ]
    return {"places": places, "cards": cards, "notes": [14.0, 17.99, 9.5, 20, 0]}


def js_page(js: str):
    exe = shutil.which("node")
    if not exe:
        return None
    try:
        src = "\n".join([re.search(r"^const FM_NOT_CHANCE = .*?$", js, re.M).group(0)]
                        + [re.search(rf"^function {f}\(.*?^\}}", js, re.M | re.S).group(0) for f in PAGE_FUNCS])
    except AttributeError:
        return "a page function of the card is missing"
    cases = page_cases()
    r = nodefile.run([exe, "-e", PAGE_PROG.replace("__SRC__", src)], input=json.dumps(cases), capture_output=True, text=True,
                     timeout=60)
    if r.returncode:
        return r.stderr[-400:]
    return cases, json.loads(r.stdout)


def text_of(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def ma4(js: str) -> list[str]:
    got = js_page(js)
    if got is None:
        return []
    if isinstance(got, str):
        return [got]
    cases, res = got
    bad = []
    wrong = [(tr, g, p) for (tr, g), p in zip(cases["places"], res["places"]) if p != place_oracle(tr, g)]
    if wrong:
        bad.append(f"{len(wrong)} averages misplaced, e.g. {wrong[0][1]} among {wrong[0][0]}: {wrong[0][2]}")
    if res["notes"] != ["14", "17,99", "9,5", "20", "0"]:
        bad.append(f"averages not printed as the fiche prints them: {res['notes']}")
    cards = res["cards"]
    texts = [text_of(h) for h in cards]
    for i in (0, 1, 2, 3, 4, 8, 9, 10):
        t = texts[i]
        if "Ils ne disent pas vos chances d'admission." not in t or "lycéens qui sont entrés dans la formation" not in t:
            bad.append(f"card {i}: who is counted / « pas vos chances » missing")
        if "La fiche fait foi." not in t or "campagne 2025" not in t or "fiche Parcoursup" not in t:
            bad.append(f"card {i}: source, campaign or « la fiche fait foi » missing")
    for i, t in enumerate(texts):
        if "%" in t:
            bad.append(f"card {i} prints a percentage: the fiche prints pupils out of ten")
        if re.search(r"chance", t.replace("Ils ne disent pas vos chances d'admission.", "")):
            bad.append(f"card {i} speaks of chances")
        if re.search(r"\b(tu|ton|ta|tes|toi)\b", t, re.I) or re.search(r"niveau (requis|exigé|minimum)|il faut|vous devez", t, re.I):
            bad.append(f"card {i}: tutoiement or a required level")
    for cell in (B181,):
        for n, a, b in json.loads(cell):
            want = f"{n} élève{'s' if n > 1 else ''} sur 10 {'avaient' if n > 1 else 'avait'} entre {fr(a)} et {fr(b)} de moyenne générale"
            if want not in texts[0]:
                bad.append(f"a band is not printed as published: {want!r}")
    if "sur les 3 dernières années" not in texts[0] or "Lycéens du bac général" not in texts[0]:
        bad.append("card 0: the years covered or the bac are not said")
    if "sur la dernière année" not in texts[2]:
        bad.append("card 2: one year of data is not said")
    if "16,2/20" not in texts[0] or "se place dans la tranche « entre 15 et 17,99 » : 8 élèves sur 10." not in texts[0] \
            or cards[0].count('class="fm-me"') != 1:
        bad.append("card 0: the student's average is not placed in its band")
    if "celle que vous visez au bac" not in texts[0] or "moyenne générale de terminale" not in texts[0]:
        bad.append("card 0: the bac average / terminale average difference is not said")
    if "fm-me" in cards[1] or "se place" in texts[1] or "#/profil" not in cards[1] or "reste dans votre navigateur" not in texts[1]:
        bad.append("card 1: without an average, a placement or no prompt")
    if "à la limite entre deux tranches" not in texts[2]:
        bad.append("card 2: an average on a shared bound is not said on the limit")
    if not all(x in texts[3] for x in ("Bac général", "Bac technologique", "Bac professionnel")) or "fm-me" in cards[3] or "Mon profil" in texts[3]:
        bad.append("card 3: without a profile the three bacs are not listed plainly")
    if "ne publie pas ces moyennes pour le bac professionnel" not in texts[4] or "fm-me" in cards[4] or "se place" in texts[4]:
        bad.append("card 4: a bac without bands is not said, or the student is placed among another bac's pupils")
    if "ne publie pas ces moyennes" not in texts[5] or "élèves sur 10" in texts[5]:
        bad.append("card 5: nothing published is not said")
    if "n'affiche pas ces moyennes, ou nous n'avons pas pu les lire" not in texts[6]:
        bad.append("card 6: an unread fiche is not said")
    if cards[7] != "":
        bad.append("card 7: a card without any fiche figure of the campaign")
    if "<img" in cards[8] or 'onerror=alert(1)>"' in cards[8] or "&quot;&gt;&lt;img" not in cards[8]:
        bad.append("card 8: the fiche address is not escaped")
    if "au-dessus de la tranche la plus haute publiée (19)" not in texts[8] or "fm-me" in cards[8]:
        bad.append("card 8: an average above every band")
    if "en dessous de la tranche la plus basse publiée (14)" not in texts[9] or "fm-me" in cards[9]:
        bad.append("card 9: an average below every band")
    if "Bac général" not in texts[10] or "fm-me" in cards[10]:
        bad.append("card 10: outside terminale the bacs are listed, nobody is placed")
    for i in (0, 1, 2, 3, 4, 8, 9, 10):
        if cards[i].count('target="_blank" rel="noopener"') != 1 or 'id="fm-card"' not in cards[i]:
            bad.append(f"card {i}: the fiche link or the card id")
    return bad


@check("MA4 the page: averages placed as the oracle says for every tenth; bands as published, who is counted, no chance, escaped")
def t4(c):
    js = APP.read_text(encoding="utf-8")
    if not shutil.which("node"):
        return True, "node not installed"
    bad = ma4(js)
    return not bad, f"{len(page_cases()['places'])} placements, {len(page_cases()['cards'])} cards; {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ MA5 display only
READERS_OK = {"profil_officiel.py", "api.py", "build.py"}


def ma5(js: str) -> list[str]:
    bad = []
    for p in apitext.fichiers():
        t = p.read_text(encoding="utf-8")
        if p.name not in READERS_OK and re.search(r"fiche_moyennes|\.moyennes\(|\btranches\(", t):
            bad.append(f"{p.name} reads the fiche's averages: display only")
    if js.count("fiche_moyennes") != 2 or js.count("ficheMoyennesCard(") != 2 or "  ${ficheMoyennesCard(d.fiche_moyennes, r)}\n" not in js:
        bad.append("the page reads the averages elsewhere than in the formation page's card")
    for fn in ("fmPlace(", "fmPlaceTxt(", "fmBlock("):
        body = js[js.index("// Owner, 2026-12-12: the terminale general averages"):js.index("function moyenneCard(r) {")]
        if js.count(fn) != body.count(fn):
            bad.append(f"{fn} is used outside the card")
    i, j = js.index("<strong>Plus de chiffres sur l'admission</strong>"), js.index("${ficheMoyennesCard(d.fiche_moyennes, r)}")
    k = js.index("</details>", i)
    if not (i < j < k) or "moyennes de terminale des élèves entrés" not in js[i:js.index("</summary>", i)]:
        bad.append("the card is not in the folded admission figures, or the fold does not name it")
    body = js[js.index("function ficheMoyennesCard(fm, r) {"):js.index("function moyenneCard(r) {")]
    if re.search(r"\bapi\(|fetch\(|store\.set|zone", body, re.I):
        bad.append("the card asks, stores or reads a zone")
    return bad


@check("MA5 display only: no zone, list or search module reads the bands; the card sits in the folded admission figures")
def t5(c):
    bad = ma5(APP.read_text(encoding="utf-8"))
    return not bad, "; ".join(bad) or "only profil_officiel, api and the formation page's card"


@check("MA6 docs: README, CLAUDE.md, test file, CI duration")
def t6(c):
    bad = []
    if "redteam_moyennes_admis.py" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append("README")
    if "redteam_moyennes_admis.py" not in memoire.texte():
        bad.append("CLAUDE.md")
    if not (ROOT / "tests" / "test_moyennes_admis.py").exists():
        bad.append("test file")
    if "tests/test_moyennes_admis.py" not in json.loads((ROOT / "tests" / "durations.json").read_text(encoding="utf-8")):
        bad.append("durations.json")
    return not bad, "; ".join(bad) or "README, CLAUDE.md, test, duration"


# ------------------------------------------------------------------------------------------------------ MA7 mutants
PY_MUTANTS = [
    ("a fourth shape accepted", "FORMES = ((1, 8, 1), (1, 9), (9, 1), (10,))", "FORMES = ((1, 8, 1), (1, 9), (9, 1), (10,), (5, 5), (2, 7, 1))"),
    ("years unchecked", "if not base.isdigit() or int(base) not in BASES:", "if not base.isdigit():"),
    ("years without bands accepted", '        if base != "":\n            raise ValueError("years without bands")\n', ""),
    ("bounds unchecked", "if not (a == a and b == b and 0 <= a <= b <= 20):", "if not (a == a and b == b):"),
    ("order unchecked", "        if not (hi <= lo <= hi + JOINT):", "        if False:"),
    ("bands apart accepted", "        if not (hi <= lo <= hi + JOINT):", "        if not (hi <= lo):"),
    ("a string for a count", "if type(n) is not int or any(", "if any("),
    ("half a formation kept", "            illisibles += 1                       # one unreadable cell: no band of this formation is kept\n            continue",
     "            illisibles += 1\n            read = [(r[\"bac\"], None) for r in rs]\n            for r in rs:\n                try:\n                    read.append((r[\"bac\"], tranches(r.get(\"moyennes\"), r.get(\"base_ans\"))))\n                except ValueError:\n                    pass"),
    ("bands rounded", "json.dumps(t[1])) for bac, t in sorted(read) if t]", "json.dumps([[n, round(a), round(b)] for n, a, b in t[1]])) for bac, t in sorted(read) if t]"),
    ("years dropped", "bands += [(cod, annee, bac, t[0], json.dumps(t[1]))", "bands += [(cod, annee, bac, 3, json.dumps(t[1]))"),
    ("another population served", "WHERE p.cod_aff_form = ? AND p.annee = ? AND p.concorde IS TRUE ORDER BY p.bac", "WHERE p.cod_aff_form = ? AND p.annee = ? ORDER BY p.bac"),
    ("any campaign's bands", "LEFT JOIN core.fiche_moyennes m USING (cod_aff_form, annee, bac)", "LEFT JOIN core.fiche_moyennes m USING (cod_aff_form, bac)"),
    ("unread said read", '    return {"annee": annee, "lue": lue,', '    return {"annee": annee, "lue": True,'),
    ("a campaign without figures answered", '    if not con.execute("SELECT 1 FROM core.fiche_profil WHERE annee = ? LIMIT 1", [annee]).fetchone():\n        return None\n', ""),
]
JS_MUTANTS = [
    ("shared bound read as inside", 'return hit.length > 1 ? { k: "limite", i: hit[0] } : hit.length', 'return hit.length'),
    ("upper bound excluded", "(g >= t[1] && g <= t[2] ? i : -1)", "(g >= t[1] && g < t[2] ? i : -1)"),
    ("below read as inside", '  if (g < tr[0][1]) return { k: "sous" };\n', ""),
    ("above read as inside", '  if (g > tr[tr.length - 1][2]) return { k: "sur" };\n', ""),
    ("averages rounded", "function fmNote(x) { return String(Math.round(x * 100) / 100)", "function fmNote(x) { return String(Math.round(x))"),
    ("a share in percent", "<strong>${t[0]} élève${t[0] > 1 ? \"s\" : \"\"} sur 10</strong>", "<strong>${t[0] * 10} %</strong>"),
    ("« pas vos chances » dropped", '    <p class="small">${FM_NOT_CHANCE}</p>\n', ""),
    ("placed among another bac's pupils", "const mine = serie && bacs.includes(serie) ? serie : null,", "const mine = serie ? bacs[0] : null,"),
    ("fiche address unescaped", '<a href="${esc(r.fiche_url)}" data-cod="${esc(r.cod_aff_form)}" target="_blank" rel="noopener">fiche Parcoursup ↗</a>`;',
     '<a href="${r.fiche_url}" data-cod="${r.cod_aff_form}" target="_blank" rel="noopener">fiche Parcoursup ↗</a>`;'),
    ("years covered not said", '${n > 1 ? `sur les ${n} dernières années` : "sur la dernière année"}', '"ces dernières années"'),
    ("bac / terminale difference dropped", "La fiche compte la moyenne générale de terminale : les deux peuvent différer.", ""),
    ("a card without any figure of the campaign", "  if (!fm) return \"\";\n  const p = bacProfile(), serie = p && SERIE_TXT[p.serie]", "  if (!fm) fm = { bacs: {} };\n  const p = bacProfile(), serie = p && SERIE_TXT[p.serie]"),
    ("the card read outside the fold", "  ${ficheMoyennesCard(d.fiche_moyennes, r)}\n", "  ${ficheMoyennesCard(d.fiche_moyennes, r)}${ficheMoyennesCard(d.fiche_moyennes, r)}\n"),
]


def py_caught(src: str) -> bool:
    try:
        mod = FO.module(src)
        if ma2(mod):
            return True
        c = Ctx(False, mod)
        try:
            return bool(ma1(c) or ma3(c))
        finally:
            c.close()
    except Exception:  # noqa: BLE001
        return True


@check("MA7 mutation test: seeded bugs in the build, the serving and the card are all caught")
def t7(c):
    src = (ROOT / "suptracker" / "profil_officiel.py").read_text(encoding="utf-8")
    js = APP.read_text(encoding="utf-8")
    missed = []
    for name, old, new in PY_MUTANTS:
        if src.count(old) != 1:
            missed.append(f"{name}: anchor found {src.count(old)} times")
        elif not py_caught(src.replace(old, new)):
            missed.append(name)
    node = bool(shutil.which("node"))
    for name, old, new in JS_MUTANTS:
        if js.count(old) != 1:
            missed.append(f"{name}: anchor found {js.count(old)} times")
        elif node and not (ma4(js.replace(old, new)) or ma5(js.replace(old, new))):
            missed.append(name)
    n = len(PY_MUTANTS) + (len(JS_MUTANTS) if node else 0)
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(real)
    out = []
    try:
        for fn in CHECKS:
            if checks and fn.check_name.split()[0] not in checks:
                continue
            t0 = time.time()
            try:
                ok, detail = fn(c)
            except Exception as e:  # noqa: BLE001
                ok, detail = False, f"crashed: {type(e).__name__}: {e}"
            out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail, "s": round(time.time() - t0, 1)})
    finally:
        c.close()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.real, set(a.checks.split(",")) - {""} or None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + f" ({r['s']} s)\n       " + str(r["detail"])[:1500])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
