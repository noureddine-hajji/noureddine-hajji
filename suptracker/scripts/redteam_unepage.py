"""Red team of sprint A6 (owner, 2026-12-06): « Ce que regardent les jurys de ma liste » and « Ma liste de vœux en une page ».

    python scripts/redteam_unepage.py [--db PATH] [--real] [--checks UP1,UP2] [--browser]

  UP1 server: `jury.of_codes` = `jury.weights` restricted to the asked codes (a verified grid only, a field not listed = 0, an
      unknown or grid-less code absent), on 300 codes with a grid, 100 without and hostile ones; /api/voeux and
      /api/reorientation/voeux rows carry `jury` = those weights (None without a grid), nothing else changed
  UP2 the jury card (`juryListeCard`, Node) against a Python oracle: per field and level, the number of the list's formations whose
      published weight falls in the level (lower limit in, upper out, META.jury cut points); formations without a grid counted
      apart AND named; absent formations never counted; every stored string escaped; the per-formation weights as published; no
      average, no score, chance only denied; folded (`vx-fold`); nothing without META.jury or an empty list; both Mes vœux views
  UP3 the one-page sheet's figures: `upJuryTop` = the field(s) of highest published weight (ties: all, in the grid's order), « grille
      non publiée » without one; `upFig` = the figure Mes vœux prints for the same row (`dblFigure` / `vxVoieFigure`, the reo
      estimate), every computed one labelled « estimation », never a figure Mes vœux does not have
  UP4 the page: route `#/une-page` (TAB_OF « voeux », ROUTE_NAME, router, closed analytics route, trust block); linked from both
      Mes vœux heads and the share card; NO request without a stored profile (never a default profile); the average printed only
      when ticked; the QR code = `shareLink` with the profile only when ticked (never the average); outside terminale no zone; the
      « Avant de confirmer » card with this page's wording (no « Compléter ma liste » on this page); questions in vouvoiement,
      no figure, no chance; paper: A4, the five font tokens only, « Fait » / « À savoir » lines hidden on paper only
  UP5 mutation test: every seeded bug in UP1-UP4 is caught by the check it targets
  UP6 (--browser) ten vœux print on ONE A4 page (bac général, bac techno, outside terminale), 0 JS error, no horizontal scroll at
      393 px (light and dark), the jury card's counts add up per field to the formations with a grid
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
CHANCE = re.compile(r"(?i)\bchances?\b")
TU = re.compile(r"(?i)\b(?:tu|ton|ta|tes|toi)\b")
HOSTILE = '<img src=x onerror="alert(1)">&'


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False, browser: bool = False):
        self.db = db if db and Path(db).exists() else None
        self.real, self.browser = real, browser
        self.js = (STATIC / "app.js").read_text()
        self.css = (STATIC / "style.css").read_text()
        self.jury = (ROOT / "suptracker" / "jury.py").read_text()
        self.api = apitext.API.read_text()
        self.analytics = (ROOT / "suptracker" / "analytics.py").read_text()


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def defs(js: str, names) -> str:
    return "\n".join(top(js, n) for n in names)


def node(prog: str, data=None):
    r = nodefile.run(["node", "-e", prog], input=json.dumps(data) if data is not None else None,
                     capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


READ_STDIN = "const IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"


def text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


# ------------------------------------------------------------------------------------------------------ UP1 server
def module_from(src: str):
    """jury.py as written in `src` (a mutant), loaded apart."""
    import types
    m = types.ModuleType("jury_mut")
    exec(compile(src, "jury_mut", "exec"), m.__dict__)  # noqa: S102 - our own source, mutated in memory
    return m


@check("UP1 server: jury.of_codes = jury.weights restricted to the codes; the list routes carry it")
def up1(c: Ctx):
    J = module_from(c.jury)
    bad = []
    # the same join as `weights` (a verified grid only): on the real fiches no unverified grid has fields, so the source says it
    fn = re.search(r"def of_codes\(.*?\n(?=\S)", c.jury, re.S)
    wt = re.search(r"def weights\(.*?\n(?=\S)", c.jury, re.S)
    join = "JOIN core.fiche_grille g ON g.cod_aff_form = c.cod_aff_form AND g.grille"
    delegates = fn and re.search(r"return weights\(con, list\(codes\)\)", fn.group(0)) and wt and join in wt.group(0)
    if not fn or not (join in fn.group(0) or delegates):   # its own query, or `weights` restricted to the codes (one rule)
        bad.append("of_codes does not keep verified grids only")
    if c.db is None:
        return not bad, f"no warehouse: source only; {bad}"
    con = duckdb.connect(str(c.db), read_only=True)
    try:
        full = J.weights(con)
        latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        codes = [x for (x,) in con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = ? ORDER BY hash(cod_aff_form)",
                                           [latest]).fetchall()]
        avec = [x for x in codes if x in full][:300]
        sans = [x for x in codes if x not in full][:100]
        ask = avec + sans + ["0", "999999999", "1 OR 1=1", "'; DROP TABLE x; --"]
        got = J.of_codes(con, ask)
        if set(got) != set(avec):
            bad.append(f"codes {len(set(got) ^ set(avec))} differ")
        bad += [f"{k}: {got[k]} != {full[k]}" for k in avec if got.get(k) != full[k]][:3]
        if J.of_codes(con, []) != {}:
            bad.append("empty list not {}")
        # an independent reading of the grids: every listed field's weight, 0 for a field not listed
        names = [n for _, n, _ in J.CHAMPS]
        rows = con.execute(f"""SELECT c.cod_aff_form, c.champ, c.poids FROM core.fiche_champ c WHERE c.cod_aff_form IN ({",".join("?" * len(avec))})
            AND c.cod_aff_form IN (SELECT cod_aff_form FROM core.fiche_grille WHERE grille)""", avec).fetchall() if avec else []
        ora: dict = {}
        for cod, champ, poids in rows:
            if champ in names and poids is not None:
                ora.setdefault(cod, [0] * len(names))[names.index(champ)] = int(poids)
        if any(ora.get(k) != got.get(k) for k in avec):
            bad.append("independent reading differs")
        sample_ok, sample_no = avec[:6], sans[:3]
    finally:
        con.close()
    # the routes, in process
    from fastapi.testclient import TestClient

    from suptracker import api
    if c.api.count('"jury": jw.get(v["cod_aff_form"])') != 1 or "JU.of_codes(_con().cursor(), codes)" not in c.api:
        bad.append("api._with_groups does not add the jury weights")
    cl = TestClient(api.app)
    ids = ",".join(sample_ok + sample_no)
    for path, qs in (("/api/voeux", f"ids={ids}&serie=bg&spe1=MATHS&spe2=SES&mention=ab"), ("/api/reorientation/voeux", f"ids={ids}")):
        r = cl.post(path, json={"params": qs})
        if r.status_code != 200:
            bad.append(f"{path} {r.status_code}")
            continue
        for v in r.json()["voeux"]:
            # UP3's fixtures mirror where each route puts the official rate (Codex: outside terminale, only inside `reorientation`)
            if path.startswith("/api/reorientation") and v.get("status") == "ok" and ("taux_acces_ens" in v or "taux_acces_ens" not in (v.get("reorientation") or {})):
                bad.append(f"{path} {v['cod_aff_form']}: the official rate is not where UP3 reads it")
            if v.get("jury") != full.get(v["cod_aff_form"]):
                bad.append(f"{path} {v['cod_aff_form']}: {v.get('jury')} != {full.get(v['cod_aff_form'])}")
    return not bad, f"{len(avec)} codes with a grid, {len(sans)} without, routes read; {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ UP2 jury card
JMETA = {"session": 2026, "champs": [
    {"key": "res", "titre": "Résultats scolaires", "cuts": [25, 35, 45, 60], "labels": {"n1": "moins de 25 %", "n2": "de 25 à 34 %", "n3": "de 35 à 44 %", "n4": "de 45 à 59 %", "n5": "60 % ou plus"}},
    {"key": "eng", "titre": "Engagement et activités", "cuts": [1, 5, 10, 15], "labels": {"n1": "0 %", "n2": "de 1 à 4 %", "n3": "de 5 à 9 %", "n4": "de 10 à 14 %", "n5": "15 % ou plus"}},
    {"key": "mot", "titre": "Motivation", "cuts": [10, 20, 25, 30], "labels": {"n1": "moins de 10 %", "n2": "de 10 à 19 %", "n3": "de 20 à 24 %", "n4": "de 25 à 29 %", "n5": "30 % ou plus"}},
    {"key": "se", "titre": "Savoir-être", "cuts": [10, 15, 20, 25], "labels": {"n1": "moins de 10 %", "n2": "de 10 à 14 %", "n3": "de 15 à 19 %", "n4": "de 20 à 24 %", "n5": "25 % ou plus"}},
    {"key": "met", "titre": "Méthodes de travail", "cuts": [1, 15, 20, 25], "labels": {"n1": "0 %", "n2": "de 1 à 14 %", "n3": "de 15 à 19 %", "n4": "de 20 à 24 %", "n5": "25 % ou plus"}}]}
LEVELS = ["n1", "n2", "n3", "n4", "n5"]
WORDS = ["Très peu", "Peu", "Moyennement", "Beaucoup", "Énormément"]


def level(v, cuts):
    return LEVELS[sum(1 for x in cuts if v >= x)]


def rows_case():
    """A crafted list: limits exactly on the cut points, a formation without a grid, an absent one, a hostile name, two
    formations sharing an establishment."""
    W = [[25, 0, 30, 30, 15], [60, 15, 10, 10, 5], [24, 1, 29, 9, 36], [35, 4, 20, 25, 16], [100, 0, 0, 0, 0], [44, 10, 25, 20, 1]]
    rows = []
    for i, w in enumerate(W):
        rows.append({"cod_aff_form": str(100 + i), "status": "ok", "etablissement": "Lycée A" if i in (0, 1) else f"Établissement {i}",
                     "ville": f"Ville {i}", "complement": "", "filiere": "BTS X", "jury": w})
    rows[3]["etablissement"] = HOSTILE
    rows.append({"cod_aff_form": "200", "status": "ok", "etablissement": "Sans grille", "ville": "V", "filiere": "Licence", "jury": None})
    rows.append({"cod_aff_form": "201", "status": "absente", "etablissement": "Absente", "jury": [50, 50, 0, 0, 0]})
    return rows


CARD_PROG = r"""
const META = { jury: IN.meta };
process.stdout.write(JSON.stringify(IN.cases.map((r) => juryListeCard(r))));
"""


def card_html(c: Ctx, cases, meta=JMETA):
    prog = READ_STDIN + defs(c.js, ("esc", "fmt", "JURY_KEYS", "JURY_LEVELS", "juryMeta", "juryLevel", "vxNoms", "juryListeCard")) + CARD_PROG
    return node(prog, {"meta": meta, "cases": cases})


def card_problems(c: Ctx) -> list[str]:
    bad = []
    rows = rows_case()
    html, empty, none_grid = card_html(c, [rows, [], [r for r in rows if r["jury"] is None]])
    if empty != "":
        bad.append("an empty list draws a card")
    if card_html(c, [rows], meta={"session": None, "champs": []})[0] != "":
        bad.append("a card without META.jury")
    if 'class="card vx-fold"' not in html or 'id="vx-jury"' not in html or "<details" not in html[:40]:
        bad.append("not folded")
    avec = [r for r in rows if r["status"] != "absente" and r["jury"] is not None]
    table = re.search(r'<table class="stack jury-liste">(.*?)</table>', html, re.S)
    if not table:
        return bad + ["no count table"]
    trs = re.findall(r"<tr><th scope=\"row\"[^>]*>(.*?)</th>(.*?)</tr>", table.group(1), re.S)
    if [text(t) for t, _ in trs] != [ch["titre"] for ch in JMETA["champs"]]:
        bad.append(f"fields {[text(t) for t, _ in trs]}")
    for (_, cells), (i, ch) in zip(trs, enumerate(JMETA["champs"])):
        tds = re.findall(r'<td data-label="([^"]*)">(.*?)</td>', cells, re.S)
        if [lab for lab, _ in tds] != WORDS:
            bad.append(f"{ch['key']}: labels {[lab for lab, _ in tds]}")
        for (lab, cell), lv in zip(tds, LEVELS):
            n = sum(1 for r in avec if level(r["jury"][i], ch["cuts"]) == lv)
            want = "—" if n == 0 else f"{n} formation{'s' if n > 1 else ''}"
            got = text(re.sub(r'<div class="muted small">.*?</div>', "", cell))
            if got != want or ch["labels"][lv] not in cell:
                bad.append(f"{ch['key']} {lv}: {got!r} != {want!r}")
    if "1 formation de votre liste n'a pas de grille" not in text(html) or "Sans grille" not in html:
        bad.append("the formation without a grid is not counted apart and named")
    if "Absente" in html:
        bad.append("an absent formation is shown")
    if HOSTILE in html or "<img" in html:
        bad.append("a stored string is not escaped")
    if "Lycée A – " not in html:
        bad.append("two formations of one establishment not told apart (vxNoms)")
    detail = re.search(r'<details class="jury-detail">(.*?)</details>', html, re.S)
    if not detail or len(re.findall(r"<tr><td", detail.group(1))) != len(avec):
        bad.append("the per-formation detail does not list every formation with a grid")
    elif "100 %" not in detail.group(1) or "Énormément" not in detail.group(1):
        bad.append("the published weights are not printed")
    if re.findall(r"<td(?![^>]*data-label)", html):
        bad.append("a stacked cell without a label")
    t = text(html)
    if re.search(r"(?i)\bmoyenne\b|\bscore\b|\bnote\b", t.replace("ni une note", "")) or [m for m in CHANCE.finditer(t) if "ni vos chances" not in t[max(0, m.start() - 12): m.end()]]:
        bad.append("an average, a score, a note or a chance")
    if TU.search(t):
        bad.append("tutoiement")
    if "fait foi" not in t or "#/projet" not in html:
        bad.append("the fiche's primacy or the projects link is missing")
    if "pas de grille d'évaluation vérifiée" not in text(none_grid) or "jury-liste" in none_grid:
        bad.append("a list without any grid draws a count table")
    for where in ("${juryListeCard(d.voeux)}${robVoeuxCard(d.voeux, (v) =>", "${juryListeCard(d.voeux)}${robVoeuxCard(d.voeux)}"):
        if c.js.count(where) != 1:
            bad.append(f"not in both Mes vœux views: {where[:40]}")
    return bad


@check("UP2 jury card: counts per field and level = the oracle, no grid apart and named, escaped, folded, both views")
def up2(c: Ctx):
    if not shutil.which("node"):
        return False, "node missing"
    bad = card_problems(c)
    return not bad, f"{bad[:4]}"


# ------------------------------------------------------------------------------------------------------ UP3 figures
FIG_PROG = r"""
const META = { jury: IN.meta };
const out = IN.rows.map(([v, prof, reo]) => ({ top: upJuryTop(v), fig: upFig(v, prof, reo), off: upOfficiel(v, prof.serie, reo),
  mv: reo ? reoCell(v.reorientation) : v.status !== "ok" ? "—" : prof.serie === "bg" ? dblFigure(v) : vxVoieFigure(v, prof) }));
process.stdout.write(JSON.stringify(out));
"""
FIG_NAMES = ("esc", "fmt", "isNum", "pct1", "ZERO_RARE", "ESTIM_DEF", "estimTag", "JURY_KEYS", "JURY_LEVELS", "juryMeta", "rpLabel", "dblParts", "dblFigure",
             "DBL_SEUIL", "nbspPct", "ligneForte", "FICHE_BAC", "ficheWho", "ficheSrc", "zeroCampsTxt", "zeroPublieTxt", "voieFigure", "zoneRatePick", "ESTIM_SANS", "zoneEstimee", "vxVoieFigure", "reoWhy", "reoShare", "reoParts", "REO_FAR", "reoFar", "REO_FAR_TXT", "reoCell", "upJuryTop", "upFig", "upOfficiel")


def lead(html: str) -> str:
    """The figure a cell leads with: its first number with « % », « — » or « aucune proposition »."""
    t = text(html)
    m = re.match(r"(aucune proposition|—|[\d  ]+(?:,\d)? %)", t)
    return m.group(1) if m else t[:30]


def fig_cases():
    bg = {"serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab"}
    bt = {"serie": "bt", "voie": "stmg_merc", "mention": "ab"}
    base = {"status": "ok", "cod_aff_form": "1", "taux_acces_ens": 62.0, "taux_acces_all": 58.0}
    # outside terminale, rows as /api/reorientation/voeux serves them: the official rate only inside `reorientation` (Codex)
    reo_base = {"status": "ok", "cod_aff_form": "1"}
    rap = {"taux": 41.7, "en_position": 20, "confirmes": 48, "session": 2025, "source": "doublette", "libelle": "Mathématiques/SES"}
    return [
        [{**base, "jury": [30, 0, 30, 30, 10]}, bg, False],                                       # tie: three fields
        [{**base, "jury": None, "rapport": rap}, bg, False],                                       # published
        [{**base, "jury": [100, 0, 0, 0, 0], "semblable": {"taux": 55.5, "n_rapports": 4}}, bg, False],
        [{**base, "jury": [20, 20, 20, 20, 20], "doublette": {"taux": 49.0, "source": "doublette"}, "route": {"acces": 75.4, "candidats": 80, "taux": 70.0}}, bg, False],   # no pair figure: the bac général route
        [{**base, "jury": [50, 0, 50, 0, 0], "bg_table": 2025}, bg, False],                        # a table without the pair
        [{**base, "jury": None}, bg, False],                                                        # nothing
        [{**base, "jury": None, "rapport": rap}, bt, False],
        [{**base, "jury": None, "zero_publie": {"candidats": 12, "session": 2025}}, bt, False],
        [{**base, "jury": None}, bt, False],                                                        # the zone's estimate
        [{**base, "jury": None, "taux_acces_ens": None}, bt, False],
        [{**reo_base, "jury": None, "reorientation": {"acces_estime": 33.3, "propositions": 10, "candidats": 40, "taux_acces_ens": 47.0}}, {"statut": "reorientation"}, True],
        [{**reo_base, "jury": None, "reorientation": {"acces_estime": None, "candidats": 5, "taux_acces_ens": 81.5}}, {"statut": "reorientation"}, True],
        [{**base, "status": "non_situe", "jury": None}, bg, False],
    ]


def fig_problems(c: Ctx) -> list[str]:
    out = node(READ_STDIN + defs(c.js, FIG_NAMES) + FIG_PROG, {"meta": JMETA, "rows": fig_cases()})
    bad = []
    tops = [text(o["top"]) for o in out]
    if tops[0] != "Résultats scolaires, Motivation, Savoir-être (30 %)":
        bad.append(f"tie: {tops[0]!r}")
    if tops[2] != "Résultats scolaires (100 %)" or tops[3] != "Résultats scolaires, Engagement et activités, Motivation, Savoir-être, Méthodes de travail (20 %)":
        bad.append(f"top: {tops[2]!r} / {tops[3]!r}")
    if tops[1] != "grille non publiée":
        bad.append(f"no grid: {tops[1]!r}")
    for i, (o, (v, prof, reo)) in enumerate(zip(out, fig_cases())):
        want = (v.get("reorientation") or {}).get("taux_acces_ens") if reo else v.get("taux_acces_ens") if prof.get("serie") == "bg" else v.get("taux_acces_all")
        if o["off"] != want:
            bad.append(f"case {i}: official rate {o['off']!r} != {want!r} (where the route puts it)")
        if lead(o["fig"]) != lead(o["mv"]):
            bad.append(f"case {i}: {lead(o['fig'])!r} != Mes vœux {lead(o['mv'])!r}")
        # audit 8 third pass (owner, D1): with no published figure for the pair or the bac, the official rate, NAMED official
        if prof.get("serie") == "bg" and not reo and v.get("status") == "ok" and not any(v.get(k) for k in ("rapport", "fiche", "rapport_bac")) \
                and "accès officiel" not in text(o["fig"]):
            bad.append(f"case {i}: the official rate is not named official: {text(o['fig'])!r}")
        est_mv, est_up = "estimation" in text(o["mv"]), "estimation" in text(o["fig"])
        if est_mv != est_up:
            bad.append(f"case {i}: estimation label {est_up} != Mes vœux {est_mv}")
    return bad


@check("UP3 one-page figures: the jury's main field(s) as published, the profile's figure = Mes vœux's, estimations labelled")
def up3(c: Ctx):
    if not shutil.which("node"):
        return False, "node missing"
    bad = fig_problems(c)
    return not bad, f"{len(fig_cases())} rows; {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ UP4 page
def page_problems(c: Ctx) -> list[str]:
    js, bad = c.js, []
    # class test 2026-12-19: the « ! » alert is a flex row; bare text beside a quote became two columns of 1-3 words on a phone
    raw = [m.start() for m in re.finditer(r'class="warn vx-alert">(?!<span>|<div class="vx-al">)', js)]
    if raw:
        bad.append(f"a vx-alert whose text is not ONE block (<span>) beside its « ! »: {len(raw)}")
    need = ['"une-page": "voeux"', '"une-page": "unepage"', 'if (a === "une-page") return await viewUnePage();']
    bad += [f"missing {n}" for n in need if js.count(n) != 1]
    if '"unepage"' not in c.analytics:
        bad.append("not a closed analytics route")
    trust = re.search(r"const TRUST_PAGES = new Set\(\[(.*?)\]\)", js, re.S)
    if not trust or '"une-page"' not in trust.group(1):
        bad.append("no trust block")
    if js.count('href="#/une-page"') < 3:
        bad.append("not linked from both Mes vœux heads and the share card")
    v = top(js, "viewUnePage")
    i_raw, i_api = v.find("if (!raw"), v.find("api(")
    if i_raw < 0 or i_api < 0 or i_raw > i_api or "store.get(\"profile\", null)" not in v or "MATHS" in v:
        bad.append("a request (or a default profile) without a stored profile")
    if "who(false)" not in v or "mb.checked" not in v or 'id="up-moy"' not in v or "...(withMoy ? prof : discret(prof)), academie: null" not in v:
        bad.append("the average is not hidden until ticked")
    if shutil.which("node"):      # sprint 13.5: « bac au rattrapage » goes under the same box; the sheet then says « sans mention », never a silence that tells it
        prog = "\n".join(top(js, n) for n in ("discret", "aCocher", "luAvec")) + """
process.stdout.write(JSON.stringify([...["rattrapage", "sansmention", "ab"].map((mention) => discret({ mention, moyenne: 9.2 })), aCocher(true, false, "ma"), aCocher(true, true, "ma"), aCocher(false, true, "ma"),
  // review of 31 December 2026: the zones are read with the hidden result, and the sheet says so; ONE sentence for every « sans mention » sheet
  ...[["rattrapage", null], ["rattrapage", 9.2], ["sansmention", 11], ["ab", 12.5]].map(([mention, moyenne]) => luAvec({ mention, moyenne }))]));"""
        r = nodefile.run([shutil.which("node"), "-e", prog], capture_output=True, text=True, timeout=60)
        want = [{"mention": "sansmention", "moyenne": None}, {"mention": "sansmention", "moyenne": None}, {"mention": "ab", "moyenne": None}, "ma moyenne", "ma moyenne et « bac au rattrapage »", "« bac au rattrapage »",
                *["zones lues avec un résultat plus précis (non affiché)"] * 3, "zones lues avec la moyenne (non affichée)"]
        if r.returncode or json.loads(r.stdout) != want or "${moy || rat ? `<label" not in v or '> Montrer ${aCocher(moy, rat, "ma")} sur cette page</label>' not in v or "${rat ? RATTRAPAGE_NOTE" not in v \
                or "(!withMoy && (moy || rat) ? ` · ${luAvec(prof)}` : \"\")" not in v or "sont lues avec un résultat plus précis, sans dire lequel" not in js \
                or 'Joindre mon profil au QR code${rat ? ", avec « bac au rattrapage »" : ""}</label>' not in v:
            bad.append(("« bac au rattrapage » on the sheet without the box", (r.stdout or r.stderr)[-200:]))
    if not re.search(r"shareLink\(ids, pb && pb\.checked \? prof : reo \? prof : null, withAvg\)", v):
        bad.append("the QR code carries the profile without the box")
    if "reo ? \"\" : `<td data-label=\"Zone\">" not in v.replace("\n", "") and 'reo ? "" : `<td data-label="Zone">' not in v:
        bad.append("a zone outside terminale")
    if "unePage: true" not in v or "opts.unePage" not in top(js, "verifierCard"):
        bad.append("the check card points to « Compléter » on a page that has none")
    for name in ("UP_QUESTIONS", "UP_QUESTIONS_REO"):
        qs = re.findall(r'"([^"]+)"', top(js, name))
        if len(qs) != 4 or any(TU.search(q) or CHANCE.search(q) or re.search(r"\d", q) or len(q.split()) > 30 for q in qs):
            bad.append(f"{name}: questions {qs}")
    if "pas des chances d'admission" not in v or "fait foi" not in v:
        bad.append("the « pas des chances » line or the fiche's primacy is missing")
    blocks = [b for b in re.findall(r"@media print \{\n(.*?)\n\}", c.css, re.S) if ".up-" in b]
    if not any(re.search(r"@page \{ size: A4;", b) for b in blocks):
        bad.append("no A4 print block")
    else:
        b = "\n".join(blocks)
        if not re.search(r"\.up-page \.vf-list li:has\(\.vf-ok\), \.up-page \.vf-list li:has\(\.vf-info\) \{ display: none; \}", b):
            bad.append("paper: the done / to-know lines are not hidden on this page only")
        if re.search(r"font-size:(?!\s*var\(--fs-)[^;]+;", b) or not re.search(r"\.up-page \{ --fs-xs: \d+px; --fs-sm: \d+px; --fs-md: \d+px; --fs-lg: \d+px;", b):
            bad.append("paper: a raw font size, or the tokens are not the ones scaled")
    if "@media screen { .up-qr label { display: block; } }" not in c.css:
        bad.append("the boxes beside the QR code share a line")
    if re.search(r"(?m)^\s*\.vf-list li:has\(\.vf-(ok|info)\)", c.css):
        bad.append("the check lines are hidden outside the one-page sheet")
    return bad


@check("UP4 page: route, links, no default profile, average and QR profile only when ticked, own words, A4 paper rules")
def up4(c: Ctx):
    bad = page_problems(c)
    return not bad, f"{bad[:4]}"


# ------------------------------------------------------------------------------------------------------ UP5 mutants
def mutants():
    return [
        ("of_codes reads grid-less codes", "jury", 'JOIN core.fiche_grille g ON g.cod_aff_form = c.cod_aff_form AND g.grille""" + where',
         'JOIN core.fiche_grille g ON g.cod_aff_form = c.cod_aff_form""" + where', "UP1"),
        ("of_codes reads every code", "jury", "    return weights(con, list(codes))", "    return weights(con)", "UP1"),
        ("api drops the weights", "api", '"jury": jw.get(v["cod_aff_form"])', '"jury": None', "UP1"),
        ("upper limit included", "js", "const juryLevel = (v, c) => (v === null || v === undefined || !Array.isArray(c) || c.length !== JURY_LEVELS.length - 1 ? null\n  : JURY_LEVELS[c.filter((x) => v >= x).length][0]);",
         "const juryLevel = (v, c) => (v === null || v === undefined || !Array.isArray(c) || c.length !== JURY_LEVELS.length - 1 ? null\n  : JURY_LEVELS[c.filter((x) => v > x).length][0]);", "UP2"),
        ("absent formations counted", "js", 'const vs = (rows || []).filter((v) => v.status !== "absente");\n  if (!champs.length || !vs.length) return "";\n  const avec',
         'const vs = (rows || []);\n  if (!champs.length || !vs.length) return "";\n  const avec', "UP2"),
        ("grid-less not named", "js", " (${sans.map((v) => esc(noms[v.cod_aff_form])).join(\", \")})", "", "UP2"),
        ("name not escaped", "js", '<a href="#/f/${esc(v.cod_aff_form)}">${esc(noms[v.cod_aff_form])}</a></td>${champs.map',
         '<a href="#/f/${esc(v.cod_aff_form)}">${noms[v.cod_aff_form]}</a></td>${champs.map', "UP2"),
        ("card unfolded", "js", '<details class="card vx-fold" id="vx-jury">', '<section class="card" id="vx-jury">', "UP2"),
        ("card gone from the reo view", "js", "${juryListeCard(d.voeux)}${robVoeuxCard(d.voeux)}", "${robVoeuxCard(d.voeux)}", "UP2"),
        ("top field = first, not ties", "js", "return w.filter(([, x]) => x === m).map(([t]) => esc(t)).join(\", \")",
         "return w.filter(([, x]) => x === m).slice(0, 1).map(([t]) => esc(t)).join(\", \")", "UP3"),
        ("reo official rate read at the top level", "js", "  if (reo) return v.reorientation ? v.reorientation.taux_acces_ens : null;", "  if (reo) return v.taux_acces_ens;", "UP3"),
        ("estimate unlabelled", "js", '  return `<span class="muted small">${papier ? "non publié" : ESTIM_SANS}</span>${estimTag(`${pct1(v.taux_acces_ens)}${v.rate_fragile ? " · peu de candidats" : ""}${!papier && zoneEstimee(v, v.zone) ? " · zone lue sur ce chiffre" : ""}`, true, true)}`;\n}', "  return `${pct1(v.taux_acces_ens)}`;\n}", "UP3"),
        ("the official rate not named", "js", '<div class="muted small">${p.suiv ? `tous candidats, ${esc(p.session)}` : "taux d\'accès officiel"}</div>`   // Codex', '`   // Codex', "UP3"),
        ("the route's estimate read as published (bac techno)", "js", 'return `<span class="muted small">${papier ? "non publié" : ESTIM_SANS}</span>${estimTag(`${pct1(v.taux_acces_ens)}${v.rate_fragile ? " · peu de candidats" : ""}${!papier && zoneEstimee(v, v.zone) ? " · zone lue sur ce chiffre" : ""}`, true, true)}`;',
         "return `${pct1(v.taux_acces_ens)}${tag(\"publie\", \"rapport public\")}`;", "UP3"),
        ("default profile", "js", 'const ids = voeux.get(), raw = store.get("profile", null);', 'const ids = voeux.get(), raw = store.get("profile", { serie: "bg", spe1: "MATHS", spe2: "SES", mention: "ab" });', "UP4"),
        ("average printed at once", "js", "pour : <span id=\"up-who\">${who(false)}</span>", "pour : <span id=\"up-who\">${who(true)}</span>", "UP4"),
        ("« bac au rattrapage » printed at once", "js", 'mention: p.mention === "rattrapage" ? "sansmention" : p.mention });', "mention: p.mention });", "UP4"),
        ("the zones read with a result the sheet does not say", "js", "(!withMoy && (moy || rat) ?", "(!withMoy && moy ?", "UP4"),
        ("a sentence that tells the rattrapage", "js", 'discret(p).mention === "sansmention" ? "zones lues', 'p.mention === "rattrapage" ? "zones lues', "UP4"),
        ("the QR box silent on the rattrapage", "js", 'QR code${rat ? ", avec « bac au rattrapage »" : ""}', "QR code", "UP4"),
        ("no box for the rattrapage alone", "js", "${moy || rat ? `<label", "${moy ? `<label", "UP4"),
        ("QR carries the profile", "js", "shareLink(ids, pb && pb.checked ? prof : reo ? prof : null, withAvg)", "shareLink(ids, prof, withAvg)", "UP4"),
        ("no analytics route", "analytics", ', "unepage"', "", "UP4"),
        ("check lines hidden everywhere", "css", "  .up-page .vf-list li:has(.vf-ok), .up-page .vf-list li:has(.vf-info) { display: none; }",
         "  .vf-list li:has(.vf-ok), .vf-list li:has(.vf-info) { display: none; }", "UP4"),
        ("the boxes beside the QR code on one line", "css", ".up-qr label { display: block; }", ".up-qr label { }", "UP4"),
        ("the alert's text in two columns", "js", '<div class="warn vx-alert"><span>${vxPeuPublie(vx, prof || null) ?', '<div class="warn vx-alert">${vxPeuPublie(vx, prof || null) ?', "UP4"),
        ("« Compléter » on this page", "js", "loadVerifier(ids, marker, { noms, unePage: true,", "loadVerifier(ids, marker, { noms,", "UP4"),
    ]


@check("UP5 mutation test: every seeded bug in UP1-UP4 is caught by the check it targets")
def up5(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, unused, skipped = [], [], []
    for name, where, old, new, target in mutants():
        if target == "UP1" and c.db is None and where != "jury":
            skipped.append(name)
            continue
        src = getattr(c, where)
        if src.count(old) != 1:
            unused.append(name)
            continue
        setattr(c, where, src.replace(old, new, 1))
        try:
            ok, _ = by[target](c)
        except Exception:  # noqa: BLE001 - a crash is a catch
            ok = False
        finally:
            setattr(c, where, src)
        if ok:
            missed.append(name)
    n = len(mutants()) - len(skipped)
    return not missed and not unused, f"{n - len(missed) - len(unused)}/{n} caught; missed {missed}; not applied {unused}; skipped {skipped}"


# ------------------------------------------------------------------------------------------------------ UP6 browser
FILL_MAX = 0.95   # the printed content leaves at least 5 % of the A4 page free

BROWSER = r"""
const { chromium } = require('playwright');
(async () => {
  const [base, ids, cases] = [process.argv[2], JSON.parse(process.argv[3]), JSON.parse(process.argv[4])];
  const browser = await chromium.launch(); const errs = []; const out = {};
  for (const [name, prof, own] of cases) {
    for (const [cs, vp] of [['light', { width: 1280, height: 900 }], ['dark', { width: 393, height: 851 }]]) {
      const ctx = await browser.newContext({ viewport: vp, colorScheme: cs });
      await ctx.addInitScript(([i, p]) => { localStorage.setItem('voeux', JSON.stringify(i)); localStorage.setItem('profile', JSON.stringify(p)); }, [own || ids, prof]);
      const page = await ctx.newPage(); page.on('pageerror', (e) => errs.push(name + ' ' + String(e)));
      await page.goto(base + '/#/une-page'); await page.waitForSelector('.up-table', { timeout: 90000 });
      await page.waitForFunction(() => { const v = document.querySelector('#vx-verifier'); return v && v.querySelector('li') && !/Chargement/i.test(v.textContent); }, null, { timeout: 60000 }).catch(() => {});
      await page.waitForFunction(() => document.querySelector('#up-qrbox svg'), null, { timeout: 20000 }).catch(() => {});
      const o = out[name + ':' + cs] = {};
      o.hs = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
      o.qr = await page.evaluate(() => !!document.querySelector('#up-qrbox svg'));
      const qui = () => page.evaluate(() => document.querySelector('#up-who').innerText);
      // the boxes beside the QR code: one a line, on a phone and on a computer, none squeezed by a long label
      o.lignes = []; for (const width of [390, 1366]) { await page.setViewportSize({ width, height: 900 });
        o.lignes.push(await page.evaluate(() => { const l = [...document.querySelectorAll('.up-qr label')].map((x) => x.getBoundingClientRect()); const c = [...document.querySelectorAll('.up-qr label > input')].map((x) => x.getBoundingClientRect().width);
          return l.every((r, i) => !i || (r.top >= l[i - 1].bottom && Math.abs(r.left - l[0].left) < 1)) && c.every((w) => w === c[0]) ? l.length : -1; })); }
      await page.setViewportSize(vp);
      if (prof.mention === 'sansmention') o.note = await qui();
      if (prof.mention === 'rattrapage') {      // what paper says, then with the box ticked
        o.qui = await qui(); o.qr2 = await page.evaluate(() => document.querySelector('#up-prof').closest('label').innerText.replace(/\u00a0/g, ' '));
        const papier = async () => { await page.emulateMedia({ media: 'print' }); const [t, w] = await page.evaluate(() => ['.up-page', '#up-who'].map((q) => document.querySelector(q).innerText.replace(/\u00a0/g, ' '))); await page.emulateMedia({ media: 'screen' });
          return [t.includes('rattrapage'), t.includes('9,2/20'), w.includes('sans mention'), w.includes('zones lues avec un résultat plus précis (non affiché)')]; };      // the « sécurité » warning says « Avec un bac sans mention » in every case
        o.note = [await papier()]; await page.check('#up-moy'); o.note.push(await papier()); await page.uncheck('#up-moy'); o.note.push(await papier());
      }
      if (cs === 'light') {
        await page.emulateMedia({ media: 'print' });
        const pdf = await page.pdf({ format: 'A4' });
        o.pages = (pdf.toString('latin1').match(/\/Type\s*\/Page[^s]/g) || []).length;
        // the printed content's height on the A4 width (194 mm x 283 mm at 96 dpi): another Chromium lays it out a few % longer
        await page.setViewportSize({ width: 733, height: 400 });
        o.fill = await page.evaluate(() => { const els = [...document.querySelectorAll('.up-page > *')].filter((e) => e.offsetParent);
          return els.length ? Math.round(Math.max(...els.map((e) => e.getBoundingClientRect().bottom + scrollY)) - Math.min(...els.map((e) => e.getBoundingClientRect().top + scrollY))) / 1069 : null; });
        await page.setViewportSize(vp);
        await page.emulateMedia({ media: 'screen' });
        if (own) { await ctx.close(); continue; }          // the page's length only: these lists have no published grid to compare
        await page.goto(base + '/#/voeux'); await page.waitForSelector('#vx-jury', { timeout: 90000 }).catch(() => {});
        o.jury = await page.evaluate(() => { const t = document.querySelector('#vx-jury table.jury-liste'); if (!t) return null;
          return [...t.querySelectorAll('tr')].slice(1).map((r) => [...r.querySelectorAll('td strong')].reduce((s, x) => s + (parseInt(x.textContent, 10) || 0), 0)); });
        o.grids = await page.evaluate(() => document.querySelectorAll('#vx-jury .jury-detail tr td:first-child').length);
      }
      await ctx.close();
    }
  }
  out.errs = errs; console.log(JSON.stringify(out)); await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def sample_ids(db: Path) -> list[str]:
    con = duckdb.connect(str(db), read_only=True)
    try:
        latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        ids = [x for (x,) in con.execute("""SELECT f.cod_aff_form FROM core.formation_year f
            JOIN core.fiche_grille g ON g.cod_aff_form = f.cod_aff_form AND g.grille
            WHERE f.session = ? AND f.taux_acces_ens BETWEEN 20 AND 95 AND f.fili IN ('BTS', 'Licence', 'BUT')
            ORDER BY hash(f.cod_aff_form), f.cod_aff_form LIMIT 9""", [latest]).fetchall()]
        ids += [x for (x,) in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND cod_aff_form NOT IN
            (SELECT cod_aff_form FROM core.fiche_grille WHERE grille) ORDER BY hash(cod_aff_form), cod_aff_form LIMIT 1""", [latest]).fetchall()]
    finally:
        con.close()
    return ids


@check("UP6 browser (--browser): ten vœux on ONE A4 page (bac général, techno, outside terminale), 0 JS error, no horizontal scroll")
def up6(c: Ctx):
    node_ = shutil.which("node")
    if not c.browser or not node_ or c.db is None:
        return True, "skipped (no --browser)"
    ids = sample_ids(c.db)
    cases = [["bg", {"serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "b", "academie": "Lyon", "statut": "terminale"}],
             ["bt", {"serie": "bt", "voie": "stmg_merc", "mention": "ab", "statut": "terminale"}],
             ["reo", {"statut": "reorientation", "academie": "Lille"}],
             ["bg rattrapage", {"serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "rattrapage", "moyenne": 9.2, "academie": "Lyon", "statut": "terminale"}, ids[:3]],      # its words only: ten vœux read
             # the same without an average, then two « sans mention » profiles: the first header is that of a hidden average, never one of its own
             ["bg rattrapage seul", {"serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "rattrapage", "statut": "terminale"}, ids[:3]],
             ["bg sans mention, 11", {"serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "sansmention", "moyenne": 11, "statut": "terminale"}, ids[:3]],
             ["bg sans mention", {"serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "sansmention", "statut": "terminale"}, ids[:3]],
             # with an average may take two pages, with or without this change (measured on b0468966): a subject of its own
             # audit 14 review: ten vœux with only an estimate took two pages (one more line each)
             ["bp estimés", {"serie": "bp", "voie": "metiers du commerce et de la vente option a animation et gestion d espace commercial", "mention": "ab", "academie": "Lyon", "statut": "terminale"},
              ["33449", "3835", "28422", "32134", "7084", "3888", "9919", "28214", "5916", "2474"]],
             ["bt estimés", {"serie": "bt", "voie": "stmg_merc", "mention": "ab", "statut": "terminale"}, ["47628", "3888", "49582", "24740", "13714", "3538", "39221", "6278", "10304", "39375"]]]
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                           cwd=str(ROOT), env={**os.environ, "SUPTRACKER_DB": str(c.db)})
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        tmp = Path(__file__).with_name(f".up6_{port}.js")
        tmp.write_text(BROWSER)
        try:
            r = subprocess.run([node_, str(tmp), f"http://127.0.0.1:{port}", json.dumps(ids), json.dumps(cases)],
                               capture_output=True, text=True, timeout=600, cwd=str(ROOT))
        finally:
            tmp.unlink(missing_ok=True)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-300:]
    m = json.loads(r.stdout.strip().splitlines()[-1])
    bad = []
    for name, *_ in cases:
        o = m[f"{name}:light"]
        if o.get("pages") != 1:
            bad.append((name, "pages", o.get("pages")))
        if not isinstance(o.get("fill"), (int, float)) or o["fill"] > FILL_MAX:
            bad.append((name, "fill", o.get("fill")))   # CI's Chromium printed the bac techno list on 2 pages at 0.97 here
        if o.get("jury") is not None and (len(set(o["jury"])) != 1 or o["jury"][0] != o.get("grids")):
            bad.append((name, "jury counts", o["jury"], o.get("grids")))
        for cs in ("light", "dark"):
            avec = name == "bg rattrapage"
            if name.startswith("bg rattrapage") and m[f"{name}:{cs}"].get("note") != [[False, False, True, True], [True, avec, False, False], [False, False, True, True]]:
                bad.append((name, cs, "« bac au rattrapage » or the average on paper without the box", m[f"{name}:{cs}"].get("note")))
            if name.startswith("bg rattrapage") and (m[f"{name}:{cs}"].get("qui") != m[f"bg sans mention, 11:{cs}"].get("note") or "avec « bac au rattrapage »" not in m[f"{name}:{cs}"].get("qr2", "")):
                bad.append((name, cs, "the header tells the rattrapage, or the QR box does not say that the link carries it", m[f"{name}:{cs}"].get("qui")))
            if name == "bg sans mention" and "non affich" in (m[f"{name}:{cs}"].get("note") or "non affich"):
                bad.append((name, cs, "a hidden result said when nothing is hidden"))
            n = 0 if name == "reo" else 2 if name in ("bg rattrapage", "bg sans mention, 11") else 1
            if m[f"{name}:{cs}"].get("lignes") != [n, n]:
                bad.append((name, cs, "the boxes beside the QR code share a line", m[f"{name}:{cs}"].get("lignes")))
            if m[f"{name}:{cs}"]["hs"] or not m[f"{name}:{cs}"]["qr"]:
                bad.append((name, cs, "scroll or no QR"))
    if m["errs"]:
        bad.append(("errors", m["errs"][:2]))
    return not bad, f"{len(ids)} vœux; pages {[m[f'{n}:light'].get('pages') for n, *_ in cases]}; fill {[m[f'{n}:light'].get('fill') for n, *_ in cases]}; problems {bad[:3]}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None, browser: bool = False) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real, browser)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None, a.browser)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
