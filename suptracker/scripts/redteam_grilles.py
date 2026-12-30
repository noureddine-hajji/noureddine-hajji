"""Red team, Parcoursup fiches (owner, 2026-11-13): the evaluation grids (weight of each field, criteria and their importance)
and the expected skills read on the LIVE fiches (scripts/fiche_parse.py, scripts/fiches_grilles.py, suptracker/grilles.py,
the jury tab's grilleCard).

  GR1 independent reading: BeautifulSoup re-reads the saved live pages (data/rapports/live/fiches_live/, 9 kinds of fiche)
      with its own rules; fields, weights, criteria, elements, importance, the session and both expectations texts equal
      fiche_parse's.
  GR2 ground truth and invariants: the owner's example (CPGE ECG, Lycée Kléber, 31389) reads 50/30/10/5/5 with 8+2+2+1+1
      criteria; every saved fiche: weights add up to 100, each caption's weight equals its field's, every importance label
      matches its "n sur 4", 4 or 5 fields among the five the fiches name, national expectations present.
  GR3 privacy: the e-mail addresses and phone numbers a page prints in its free texts are masked in everything read
      (pages and synthetic texts) and in every page the repository keeps (design and diagnosis samples); the masking never
      touches a weight.
  GR4 hostile pages are rejected whole, with a reason: weights summing to 99, a total that is not 100, a caption weight that
      differs, an importance label against its score, a detailed table missing, a row without importance, several fields
      without "Au total"; a one-field grid without it is read (Geipi Polytech); an apprenticeship fiche is "pas de grille"
      with its notice ("n'examine pas les candidatures") and expectations read; an error page is "pas une fiche"; markup
      inside a criterion stays text (the page escapes it).
  GR5 harvest (fake Parcoursup): a closed site writes nothing; an open one writes every fiche; a second run reads nothing new;
      a reading older than REFRESH_DAYS is read again; a shared text is stored once; a missing fiche goes retry, then failed;
      a rejected fiche keeps its expectations and no grid.
  GR6 build round trip: harvest -> grilles.build -> grilles.for_formation gives back exactly what fiche_parse read; the build
      drops whole (never half) a formation whose stored weights do not add up, whose text id is missing, whose importance is
      out of 1-4 or whose criterion has no field. --real: every stored grid of data/fiches (and of the warehouse) adds up to 100.
  GR7 page (node): grilleCard escapes every stored string, shows each weight and each importance with its label and its dots
      (4 = Essentiel), says the campaign, "fait foi" and "pas des chances", no tutoiement, nothing without grid nor
      expectations; the jury tab puts it first and the summary link names it when there is no own report.
  GR8 plumbing: workflow modes "grilles" and "quotidien" (the schedule), data/fiches committed; the warehouse fingerprint
      takes the grids' content files and the (code, status) of etat.csv, never its reading dates: a status flip with unchanged
      content moves it, a date-only refresh does not (Codex, run on fake harvests with the workflow's own command);
      .vercelignore; sources.py; the formation API; README, CLAUDE.md, durations.
  GR9 mutation test: mutants of the reader, the harvest, the build and the page, each caught.
  GR11 (sprint 3, 2026-11-21) campaign switch: a fiche showing a newer campaign than the stored ones sends every fiche read for
       the older one to the front of the next run (not 20 days later), once a day; the campaign is read from the capacity line
       when the fiche prints no « analysent les candidatures » line.
  GR12 (rehearsal of the 2027 switch, 2026-12-13) circuit breaker: once BREAK_MIN fiches that had a grid or a State label were
       read again and more than BREAK_SHARE lost it, the run stops and writes nothing but its status (fraicheur alarms).
  GR10 (owner, 2026-11-18) one jury card: with both the fiche and the jury's own report, ONE card; the fiche's grid replaces the
       report's criteria (said), the fiche's advice the report's; the report adds only what the fiche does not publish, under its
       session; with no grid the report's criteria come back, said; both sources credited; every string escaped.
"""
from __future__ import annotations

import argparse
import copy
import csv
import gzip
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path
import os as _os_nf, sys as _sys_nf  # noqa: E401,E402  lot 1, PR 9: Node programs through a file (nodefile.py)
_sys_nf.path.insert(0, _os_nf.path.dirname(_os_nf.path.abspath(__file__)))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
PAGES = ROOT / "data" / "rapports" / "live" / "fiches_live"
FICHES = ROOT / "data" / "fiches"
FIELDS = ("Résultats scolaires", "Méthodes de travail", "Savoir-être", "Motivation", "Engagement et activités")
LABELS = {"Complémentaire": 1, "Important": 2, "Très important": 3, "Essentiel": 4}
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(path: Path, name: str, src: str | None = None, package: str | None = None):
    """A module from its (possibly mutated) source, never cached in sys.modules."""
    m = types.ModuleType(name)
    m.__file__ = str(path)
    if package:
        m.__package__ = package
    exec(compile(src if src is not None else path.read_text(), str(path), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, real: bool = False, db: Path | None = None):
        self.real, self.db = real, db
        self.src = {"fp": (ROOT / "scripts" / "fiche_parse.py").read_text(), "fg": (ROOT / "scripts" / "fiches_grilles.py").read_text(),
                    "gr": (ROOT / "suptracker" / "grilles.py").read_text(), "rl": (ROOT / "scripts" / "rapports_live.py").read_text()}
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text()
        self.pages = {p.stem: p.read_text(encoding="utf-8") for p in sorted(PAGES.glob("*.html"))}
        # edge cases met in the first harvest (2026-11-14), masked: a one-field grid without "Au total" (Geipi Polytech,
        # 292 fiches rejected by reader 1), an apprenticeship formation that examines no application, an error page
        self.cas = {p.stem: p.read_text(encoding="utf-8") for p in sorted((PAGES / "cas").glob("*.html"))}

    def mod(self, k: str):
        if k == "fp":
            return load(ROOT / "scripts" / "fiche_parse.py", "fiche_parse_rt", self.src["fp"])
        if k == "fg":
            m = load(ROOT / "scripts" / "fiches_grilles.py", "fiches_grilles_rt", self.src["fg"])
            m.parse = self.mod("fp").parse                          # the harvest reads with the (possibly mutated) reader
            return m
        if k == "rl":
            return load(ROOT / "scripts" / "rapports_live.py", "rapports_live_rt", self.src["rl"])
        return load(ROOT / "suptracker" / "grilles.py", "suptracker.grilles_rt", self.src["gr"], package="suptracker")


# ---------------------------------------------------------------- independent reading (BeautifulSoup)
def norm(s: str | None) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()


def bs_read(page: str) -> dict:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page, "html.parser")
    out = {"champs": [], "criteres": [], "nationaux": None, "complementaires": None, "session": None}
    m = re.search(r"analysent les candidatures en [^.]*?(20\d\d)", norm(soup.get_text(" ")))
    out["session"] = int(m.group(1)) if m else None
    for key, title in (("nationaux", "Les attendus nationaux"), ("complementaires", "Les attendus complémentaires")):
        h = next((x for x in soup.find_all(["h3", "h4"]) if norm(x.get_text()) == title), None)
        if h is None:
            continue
        for li in [li for sib in h.find_next_siblings() for li in (sib.find_all("li") if hasattr(sib, "find_all") else [])]:
            li.insert(0, "- ")                              # a list item reads "- item", as on the page's bullets
        parts = []
        for sib in h.next_siblings:
            if getattr(sib, "name", None) in ("h2", "h3", "h4", "button") or (getattr(sib, "name", None) == "div" and any(
                    c.startswith("fr-col") for c in (sib.get("class") or []))):
                break
            parts.append(sib.get_text(" ") if hasattr(sib, "get_text") else str(sib))
        out[key] = norm(" ".join(parts)) or None
    g = soup.find("table", id="table-analyse-cddt-onglet2")
    if g is None:
        return out
    for tr in g.find_all("tr"):
        th, td = tr.find("th"), tr.find("td")
        if th is None or td is None or norm(th.get_text()) == "Au total":
            continue
        out["champs"].append((norm(th.get_text()), int(re.sub(r"\D", "", td.get_text()))))
    for i, t in enumerate(soup.find_all("table", class_="table-forme-notation-cgev")):
        for tr in t.find("tbody").find_all("tr"):
            p = tr.find("p", class_="psup-rating-text")
            n = tr.find(attrs={"title": re.compile(r"^[1-4] sur 4$")})
            out["criteres"].append((i + 1, norm(tr.find("th").get_text()), norm(tr.find("td").get_text(" ")),
                                    norm(p.get_text()) if p else None, int(n["title"][0]) if n else None))
    return out


@check("GR1 independent reading: BeautifulSoup re-reads the saved fiches; fields, weights, criteria, importance, texts agree")
def gr1(c: Ctx):
    if len(c.pages) < 9:
        return False, f"{len(c.pages)} saved pages (9 expected in {PAGES.relative_to(ROOT)})"
    fp, bad = c.mod("fp"), []
    for cod, page in c.pages.items():
        a, b = fp.parse(page), bs_read(page)
        if [(x["champ"], x["poids"]) for x in a["champs"]] != b["champs"]:
            bad.append(f"{cod} fields {a['champs']} vs {b['champs']}")
        mine = [(k["champ_rang"], norm(k["critere"]), norm(k["elements"]), k["importance_label"], k["importance"]) for k in a["criteres"]]
        theirs = [(r, fp.mask(cr), fp.mask(el), lab, n) for r, cr, el, lab, n in b["criteres"]]
        theirs = [(r, norm(cr), norm(el), lab, n) for r, cr, el, lab, n in theirs]
        if mine != theirs:
            diff = next((x, y) for x, y in zip(mine + [None] * 99, theirs + [None] * 99) if x != y)
            bad.append(f"{cod} criteria differ: {diff}")
        for k in ("nationaux", "complementaires"):
            mine_t = norm((a[f"attendus_{k}"] or "").replace("\n", " ")) or None
            theirs_t = norm(fp.mask(b[k])) if b[k] else None
            if mine_t != theirs_t:
                bad.append(f"{cod} {k}: {str(mine_t)[:60]!r} vs {str(theirs_t)[:60]!r}")
        if a["session"] != b["session"]:
            bad.append(f"{cod} session {a['session']} vs {b['session']}")
    g = c.cas.get("geipi_un_champ", "")
    a, b = fp.parse(g), bs_read(g)
    mine = [(k["importance"], norm(k["critere"])) for k in a["criteres"]]
    theirs = [(n, norm(fp.mask(cr))) for _r, cr, _e, _l, n in b["criteres"]]
    if not a["ok"] or [(x["champ"], x["poids"]) for x in a["champs"]] != b["champs"] or b["champs"] != [("Résultats scolaires", 100)] \
            or mine != theirs or not mine:
        bad.append(f"one-field grid: {a['reason']} {a['champs']} vs {b['champs']}")
    n = sum(len(bs_read(p)["criteres"]) for p in c.pages.values())
    return not bad, f"{len(c.pages)} fiches + a one-field grid, {n} criteria read twice; {bad[:4]}"


@check("GR2 ground truth (Kléber ECG 50/30/10/5/5, 8+2+2+1+1) and invariants on every saved fiche")
def gr2(c: Ctx):
    fp, bad = c.mod("fp"), []
    k = fp.parse(c.pages.get("31389", ""))
    if [(x["champ"], x["poids"]) for x in k["champs"]] != [("Résultats scolaires", 50), ("Méthodes de travail", 30),
                                                           ("Savoir-être", 10), ("Motivation", 5), ("Engagement et activités", 5)]:
        bad.append(f"Kléber ECG weights {k['champs']}")
    if [sum(1 for x in k["criteres"] if x["champ_rang"] == i) for i in range(1, 6)] != [8, 2, 2, 1, 1]:
        bad.append("Kléber ECG criteria per field")
    if not k["criteres"] or k["criteres"][0]["importance_label"] != "Essentiel" or "mathématiques" not in k["criteres"][0]["critere"].lower():
        bad.append(f"Kléber ECG first criterion {k['criteres'][:1]}")
    for cod, page in c.pages.items():
        p = fp.parse(page)
        if not p["ok"]:
            bad.append(f"{cod} rejected: {p['reason']}")
            continue
        if sum(x["poids"] for x in p["champs"]) != 100 or not 4 <= len(p["champs"]) <= 5 or any(x["champ"] not in FIELDS for x in p["champs"]):
            bad.append(f"{cod} fields {[(x['champ'], x['poids']) for x in p['champs']]}")
        for x in p["champs"]:
            w = re.search(r"compte(?:nt)? pour (\d+)", x.get("intitule") or "")
            if not w or int(w.group(1)) != x["poids"]:
                bad.append(f"{cod} caption {x.get('intitule')!r} vs {x['poids']}")
        if any(LABELS.get(y["importance_label"]) != y["importance"] for y in p["criteres"]):
            bad.append(f"{cod} label/score")
        if {y["champ_rang"] for y in p["criteres"]} != set(range(1, len(p["champs"]) + 1)):
            bad.append(f"{cod} a field without criteria")
        if not p["attendus_nationaux"] or p["session"] != 2026:
            bad.append(f"{cod} expectations {bool(p['attendus_nationaux'])} session {p['session']}")
    return not bad, f"{len(c.pages)} fiches checked; {bad[:4]}"


@check("GR3 contacts: kept as printed in every text read, a removed one masked with its own words; figures untouched")
def gr3(c: Ctx):
    """Owner 2026-12-18 (« Tous les contacts »): every text read keeps the addresses and numbers the fiche prints; only a contact
    in coordonnees.RETIRES (removed at its owner's request) is masked, with its own words; figures are never touched."""
    from suptracker import coordonnees as CO
    fp, bad = c.mod("fp"), []
    em = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
    ph = re.compile(r"(?<!\d)(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d)")
    cases = (("Contact : jean.dupont@lycee-kleber.fr ou 03 88 12 34 56", 2), ("Tél. +33 3 88 12 34 56 / 0388123456", 2),
             ("Écrire à a.b+c@ac-strasbourg.education.fr.", 1))
    for s, _ in cases:
        if fp.mask(s) != s:
            bad.append(f"a printed contact changed {s!r} -> {fp.mask(s)!r}")
    old = CO.RETIRES
    CO.RETIRES = frozenset({"jean.dupont@lycee-kleber.fr", "0388123456", "a.b+c@ac-strasbourg.education.fr"})
    try:
        for s, want in cases:
            m = fp.mask(s)
            if em.search(m) or ph.search(m) or m.count(CO.RETIRE_MASK) != want:
                bad.append(f"removal {s!r} -> {m!r}")
        if fp.mask("comptent pour 50 %, 2026, 14 critères, 1ère et Terminale") != "comptent pour 50 %, 2026, 14 critères, 1ère et Terminale":
            bad.append("masking touches figures")
    finally:
        CO.RETIRES = old
    kept = 0
    for cod, page in c.pages.items():
        p = fp.parse(page)
        texts = [p["attendus_nationaux"], p["attendus_complementaires"], p["conseils"]] + \
            [x.get("intitule") for x in p["champs"]] + [y[k] for y in p["criteres"] for k in ("critere", "elements")]
        for t in filter(None, texts):
            if CO.RETIRE_MASK in t:
                bad.append(f"{cod}: a contact masked though none is removed: {t[:60]!r}")
            kept += len(em.findall(t)) + len(ph.findall(t))
    return not bad, f"contacts kept as printed, removals masked with their own words; {kept} contacts in what is read; {bad[:3]}"


def _mutate_page(page: str, old: str, new: str, count: int = 1) -> str | None:
    return page.replace(old, new, count) if old in page else None


@check("GR4 hostile pages rejected whole with a reason; no grid = 'pas de grille'; markup in a criterion stays text")
def gr4(c: Ctx):
    fp, bad = c.mod("fp"), []
    page = c.pages.get("31389", "")
    g = re.search(r'<table id="table-analyse-cddt-onglet2".*?</table>', page, re.S)
    gtab = g.group(0) if g else ""
    cases = {
        "weights 99": page.replace(gtab, gtab.replace(">5 %<", ">4 %<", 1)) if ">5 %<" in gtab else None,
        "total 90": page.replace(gtab, re.sub(r"(Au total.*?<td[^>]*>[^<]*?)100", r"\g<1>90", gtab, count=1, flags=re.S)),
        "caption weight differs": _mutate_page(page, "comptent pour 50%", "comptent pour 40%"),
        "label against score": re.sub(r'(<table class="table-forme-notation-cgev.*?title=")([1-4])( sur 4")',
                                      lambda m: m.group(1) + str(5 - int(m.group(2))) + m.group(3), page, count=1, flags=re.S),
        "a detailed table missing": (lambda ts: page[:ts[-1].start()] + page[ts[-1].end():] if ts else None)(
            list(re.finditer(r'<table class="table-forme-notation-cgev[^"]*">.*?</table>', page, re.S))),   # the last: the others align
        "weights 99, caption agreeing": (lambda p: p.replace("pour 5%", "pour 4%", 1) if p and "pour 5%" in p else None)(
            page.replace(gtab, gtab.replace(">5 %<", ">4 %<", 1)) if ">5 %<" in gtab else None),
        "a row without importance": _mutate_page(page, '<p class="psup-rating-text">', '<p class="psup-x">'),
    }
    for name, mp in cases.items():
        if mp is None or mp == page:
            bad.append(f"{name}: page not mutated (anchor gone)")
            continue
        p = fp.parse(mp)
        if p["ok"] or not p["reason"]:
            bad.append(f"{name}: accepted")
    nog = fp.parse(page.replace(gtab, "")) if gtab else {"reason": "?"}
    if nog.get("reason") != "pas de grille" or not nog.get("attendus_nationaux") or nog.get("champs"):
        bad.append(f"no grid: {nog.get('reason')}")
    th = re.search(r'(<table class="table-forme-notation-cgev.*?<tbody>.*?<th scope="row"[^>]*>)(.*?)(</th>)', page, re.S)
    if th:
        hostile = page[:th.start(2)] + "&lt;img src=x onerror=alert(1)&gt; Notes" + page[th.end(2):]
        p = fp.parse(hostile)
        if not p["ok"] or p["criteres"][0]["critere"] != "<img src=x onerror=alert(1)> Notes":
            bad.append(f"markup criterion: {p['criteres'][:1]}")
    no_total = re.sub(r'<tr[^>]*>\s*<th scope="row"[^>]*>\s*Au total\s*</th>.*?</tr>', "", page, count=1, flags=re.S)
    if no_total == page or fp.parse(no_total)["ok"]:
        bad.append("several fields without 'Au total' accepted (or anchor gone)")
    one = fp.parse(c.cas.get("geipi_un_champ", ""))
    if not one["ok"] or len(one["champs"]) != 1 or one["champs"][0]["poids"] != 100:
        bad.append(f"one-field grid without 'Au total' refused: {one['reason']}")
    app = fp.parse(c.cas.get("apprentissage_sans_examen", ""))
    if app["ok"] or app["reason"] != "pas de grille" or not (app["info"] or "").startswith("Cette formation n'examine pas les candidatures") \
            or not app["attendus_nationaux"]:
        bad.append(f"apprenticeship notice: {app['reason']} {str(app['info'])[:40]!r}")
    err = fp.parse(c.cas.get("page_erreur", ""))
    if err["reason"] != "pas une fiche":
        bad.append(f"error page read as a fiche: {err['reason']}")
    for junk in ("", "<html></html>", "<table id=\"table-analyse-cddt-onglet2\"></table>"):
        if fp.parse(junk)["ok"]:
            bad.append(f"junk {junk!r} accepted")
    return not bad, f"{len(cases)} hostile pages, no grid, markup, junk; {bad[:4]}"


class _R:
    def __init__(self, code, text):
        self.status_code, self.text = code, text


def _fake_harvest(c: Ctx, out: Path, pages: dict, closed: bool = False, now_shift_days: int = 0, fg=None):
    fg = fg or c.mod("fg")
    fg.codes = lambda db: sorted(pages, key=lambda x: (len(x), x))
    reads = []

    def fetch(http, cod, pause):
        reads.append(cod)
        if closed or pages.get(cod) is None:
            return None, _R(404, "")
        return f"https://dossier.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod={cod}&typeBac=0&originePc=0", _R(200, pages[cod])
    fg.fetch_fiche = fetch
    if now_shift_days:
        real = fg.datetime

        class Shifted(real):
            @classmethod
            def now(cls, tz=None):
                return real.now(tz) + fg.timedelta(days=now_shift_days)
        fg.datetime = Shifted
    orig = getattr(fg, "_mf_orig", fg.masked_fiches)
    fg._mf_orig, n = orig, [0]

    def counted(*a):
        n[0] += 1
        return orig(*a)
    fg.masked_fiches = counted
    res = fg.harvest(None, "unused", out, 600, pause=0)
    fg.masked_fiches = orig
    if isinstance(res, dict):
        res["masked_calls"] = n[0]
    return res, reads


def _texts(out: Path) -> list[dict]:
    p = out / "textes.csv.gz"
    if not p.exists():
        return []
    with gzip.open(p, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@check("GR5 harvest: closed site writes nothing; resumable; refresh after REFRESH_DAYS; texts once; retry then failed")
def gr5(c: Ctx):
    bad = []
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "fiches"
        res, _r = _fake_harvest(c, out, c.pages, closed=True)
        if res.get("status") != "closed" or (out.exists() and any(out.iterdir())):
            bad.append(f"closed site: {res} {list(out.iterdir()) if out.exists() else ''}")
        pages = dict(c.pages)
        pages["999999"] = None                                  # a formation whose fiche is gone
        g = re.search(r'<table id="table-analyse-cddt-onglet2".*?</table>', pages["31389"], re.S)
        pages["31390"] = pages["31389"].replace(">5 %<", ">4 %<", 1) if g else None     # a rejected fiche (sums to 99)
        res, reads = _fake_harvest(c, out, pages)
        etat = {r["cod_aff_form"]: r for r in csv.DictReader(open(out / "etat.csv", encoding="utf-8"))}
        if res.get("status") != "open" or {r["status"] for k, r in etat.items() if k in c.pages} != {"ok"}:
            bad.append(f"open site: {res}")
        if etat.get("999999", {}).get("status") != "retry" or etat.get("31390", {}).get("status") != "rejetee":
            bad.append(f"missing/rejected: {etat.get('999999')} {etat.get('31390')}")
        champs = list(csv.DictReader(open(out / "champs.csv", encoding="utf-8")))
        if any(r["cod_aff_form"] == "31390" for r in champs) or not any(r["cod_aff_form"] == "31389" for r in champs):
            bad.append("a rejected fiche has a grid, or a good one none")
        att = {r["cod_aff_form"]: r for r in csv.DictReader(open(out / "attendus.csv", encoding="utf-8"))}
        if not att.get("31390", {}).get("nationaux_id"):
            bad.append("a rejected fiche lost its expectations")
        tx = _texts(out)
        ids = [r["id"] for r in tx]
        if len(ids) != len(set(ids)) or att["31389"]["nationaux_id"] != att["31390"]["nationaux_id"]:
            bad.append(f"texts stored {len(ids)} times for {len(set(ids))} ids")
        res2, reads2 = _fake_harvest(c, out, pages)
        etat2 = {r["cod_aff_form"]: r for r in csv.DictReader(open(out / "etat.csv", encoding="utf-8"))}
        probe = [x for x in reads2 if x in c.pages]          # the open-site probe reads at most 3 known fiches
        if [x for x in reads2 if x not in c.pages] != ["999999"] or len(probe) > 3 or etat2["999999"]["status"] != "failed":
            bad.append(f"second run read {reads2[:5]} (the probe and the retry expected), retry -> {etat2['999999']['status']}")
        if len(_texts(out)) != len(tx):
            bad.append("second run stored texts again")
        if res2.get("masked_calls", 0) > 1:                 # Codex: once per run, never once per formation
            bad.append(f"the masked fiches computed {res2['masked_calls']} times in one run")
        res3, reads3 = _fake_harvest(c, out, dict(pages, **{"31389": pages["31390"]}), now_shift_days=25)
        etat3 = {r["cod_aff_form"]: r for r in csv.DictReader(open(out / "etat.csv", encoding="utf-8"))}
        if etat3["31389"]["status"] != "rejetee" or any(r["cod_aff_form"] == "31389" for r in csv.DictReader(open(out / "champs.csv", encoding="utf-8"))) \
                or any(r["cod_aff_form"] == "31389" for r in csv.DictReader(open(out / "criteres.csv", encoding="utf-8"))):
            bad.append("a fiche rejected on refresh keeps its old grid")
        if sorted(reads3) != sorted(set(pages)) and not set(c.pages) <= set(reads3):
            bad.append(f"refresh after 25 days read {len(reads3)} fiches")
        if not (set(c.pages) <= set(reads3)):
            bad.append("an old reading is not read again")
        # an error page on a later refresh: a failed read, the stored grid kept (never "sans grille")
        _fake_harvest(c, out, dict(pages, **{"4100": c.cas["page_erreur"]}), now_shift_days=75)
        etat4 = {r["cod_aff_form"]: r for r in csv.DictReader(open(out / "etat.csv", encoding="utf-8"))}
        kept = any(r["cod_aff_form"] == "4100" for r in csv.DictReader(open(out / "champs.csv", encoding="utf-8")))
        if etat4["4100"]["status"] != "failed" or not kept:
            bad.append(f"an error page on refresh: {etat4['4100']['status']}, grid kept {kept}")
        # a fiche the reader could not use, read by an older reader, is read again before any refresh is due
        rows = list(csv.DictReader(open(out / "etat.csv", encoding="utf-8")))
        for r in rows:
            if r["cod_aff_form"] == "31390":
                r["version"] = "1"
        with open(out / "etat.csv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        # the saved pages carry the old masks (« [adresse sur la fiche Parcoursup] »): those fiches are read again for their
        # contacts (owner 2026-12-18); the stored texts are unmasked here so that only the reader version calls 31390 again
        fp = c.mod("fp")
        with gzip.open(out / "textes.csv.gz", "rt", encoding="utf-8", newline="") as f:
            trows = list(csv.DictReader(f))
        for r in trows:
            r["texte"] = r["texte"].replace(fp.MASK_EMAIL, "contact@ecole.fr").replace(fp.MASK_PHONE, "01 23 45 67 89")
        with gzip.open(out / "textes.csv.gz", "wt", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(trows[0].keys()))
            w.writeheader()
            w.writerows(trows)
        _r5, reads5 = _fake_harvest(c, out, pages, now_shift_days=76)
        if "31390" not in reads5:
            bad.append(f"an older reader's rejected fiche is not read again: {reads5[:6]}")
        # a fiche that did not answer is asked again at the next run, not after REFRESH_DAYS (2,379 fiches, 2026-11-15)
        if "4100" not in reads5:
            bad.append("a failed fiche is not read again at the next run")
    # a real fiche printing "indisponible" (internat, places...) is a fiche; an error or maintenance page is not
    fg = c.mod("fg")
    page = next(iter(c.pages.values()))
    if not fg.is_fiche(_R(200, page.replace("</h1>", " Internat indisponible</h1>", 1))) or fg.is_fiche(_R(200, c.cas["page_erreur"])) \
            or fg.is_fiche(_R(200, "<html><title>Maintenance</title>Site indisponible</html>")) or fg.is_fiche(_R(404, page)) or fg.is_fiche(None):
        bad.append("is_fiche: a fiche printing 'indisponible' refused, or an error / maintenance page / 404 accepted")
    # a formation the current cartographie no longer offers, whose fiche is gone: "hors_campagne", never a failure
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "fiches"
        fg = c.mod("fg")
        pages = dict(c.pages, **{"888888": None, "777777": None})
        fg.carto_codes = lambda db: set(c.pages) | {"777777"}
        _fake_harvest(c, out, pages, fg=fg)
        _fake_harvest(c, out, pages, fg=fg)
        etat = {r["cod_aff_form"]: r for r in csv.DictReader(open(out / "etat.csv", encoding="utf-8"))}
        if etat["888888"]["status"] != "hors_campagne" or etat["777777"]["status"] != "failed":
            bad.append(f"no longer offered -> {etat['888888']['status']}, offered and gone -> {etat['777777']['status']}")
    bad += _held_map(c)
    return not bad, f"closed, open, rerun, refresh, error page, older reader, retry, hors campagne, held map; {bad[:4]}"


def _held_map(c: Ctx) -> list:
    """A 2027 map held back by the guard (2026-12-24): its new formations are asked for, and it says which ones are still offered.
    1 = SIES only, 2 = the served 2026 map only, 3 = both maps, 4 = new in 2027. Without the newest map's table: as before."""
    import duckdb
    bad, fg, rl = [], c.mod("fg"), c.mod("rl")
    fg.newest_map = rl.newest_map
    for nouvelle, codes, offered in (([(3, 2027), (4, 2027)], {"1", "2", "3", "4"}, {"3", "4"}), ([], {"1", "2", "3"}, {"2", "3"}),
                                     (None, {"1", "2", "3"}, {"2", "3"})):
        with tempfile.TemporaryDirectory() as d:
            db = str(Path(d) / "w.duckdb")
            con = duckdb.connect(db)
            con.execute("CREATE SCHEMA core")
            con.execute("CREATE TABLE core.formation_year AS SELECT * FROM (VALUES ('1', 2025), ('9', 2024)) t(cod_aff_form, session)")
            con.execute("CREATE TABLE core.cartographie AS SELECT * FROM (VALUES ('2', 2026), ('3', 2026)) t(cod_aff_form, carto_session)")
            if nouvelle is not None:
                con.execute("CREATE TABLE core.carto_nouvelle (cod_aff_form VARCHAR, carto_session INTEGER)")
                for k, y in nouvelle:
                    con.execute("INSERT INTO core.carto_nouvelle VALUES (?, ?)", [str(k), y])
            con.close()
            if set(rl.codes(db)) != codes or fg.carto_codes(db) != offered:
                bad.append(f"held map {nouvelle}: asked {sorted(rl.codes(db))}, offered {fg.carto_codes(db)}")
    return bad


def _built(c: Ctx, out: Path, gr=None):
    import duckdb
    gr = gr or c.mod("gr")
    con = duckdb.connect()
    res = gr.build(con, textes=None, src=out)
    return gr, con, res


@check("GR6 build round trip harvest -> build -> API equals the reading; inconsistent stored grids dropped whole")
def gr6(c: Ctx):
    bad = []
    fp = c.mod("fp")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "fiches"
        _fake_harvest(c, out, c.pages)
        gr, con, res = _built(c, out)
        for cod, page in c.pages.items():
            p, g = fp.parse(page), gr.for_formation(con, cod)
            if g is None:
                bad.append(f"{cod} not served")
                continue
            want = [(x["champ"], x["poids"], x["intitule"], [(y["critere"], y["elements"], y["importance"]) for y in p["criteres"] if y["champ_rang"] == x["rang"]])
                    for x in p["champs"]]
            got = [(x["champ"], x["poids"], x["intitule"], [(y["critere"], y["elements"], y["importance"]) for y in x["criteres"]]) for x in g["champs"]]
            if want != got or g["nationaux"] != p["attendus_nationaux"] or g["complementaires"] != p["attendus_complementaires"] \
                    or g["conseils"] != p["conseils"] or g["session"] != p["session"] or not g["grille"]:
                bad.append(f"{cod} differs after the round trip")
            if any(gr.IMPORTANCE[y["importance"]] != y["importance_label"] for x in g["champs"] for y in x["criteres"]):
                bad.append(f"{cod} label")
            if not (g["url"] or "").startswith("https://dossier.parcoursup.fr/") or not re.fullmatch(r"\d{4}-\d\d-\d\d", g["lu_le"] or ""):
                bad.append(f"{cod} url/date {g['url']} {g['lu_le']}")
        if gr.for_formation(con, "0") is not None:
            bad.append("an unknown code is served")
        con.close()
        out2 = Path(d) / "fiches2"
        _fake_harvest(c, out2, {"2029": c.cas["apprentissage_sans_examen"]})
        gra, con = _built(c, out2)[0:2]
        g = gra.for_formation(con, "2029")
        app = fp.parse(c.cas["apprentissage_sans_examen"])
        if not g or g["grille"] or g["info"] != app["info"] or g["nationaux"] != app["attendus_nationaux"] or g["champs"]:
            bad.append(f"apprenticeship notice after the round trip: {g and (g['grille'], str(g['info'])[:30])}")
        con.close()

        def tamper(fname, fn):
            for fname, fn in ([(fname, fn)] if isinstance(fname, str) else zip(fname, fn)):
                src = out / fname
                rows = list(csv.DictReader(open(src, encoding="utf-8")))
                cols = list(rows[0].keys())
                rows = fn(rows)
                with open(src, "w", encoding="utf-8", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=cols)
                    w.writeheader()
                    w.writerows(rows)
        keep = {f: (out / f).read_bytes() for f in ("champs.csv", "criteres.csv", "attendus.csv", "etat.csv")}
        t1 = lambda rows: [dict(r, poids="49") if r["cod_aff_form"] == "31389" and r["rang"] == "1" else r for r in rows]  # noqa: E731
        t2 = lambda rows: [dict(r, critere_id="ffffffffffffffff") if r["cod_aff_form"] == "31389" and r["rang"] == "1" else r for r in rows]  # noqa: E731
        t3 = lambda rows: [dict(r, importance="5") if r["cod_aff_form"] == "31389" and r["rang"] == "1" else r for r in rows]  # noqa: E731
        t4 = lambda rows: [dict(r, champ_rang="9") if r["cod_aff_form"] == "31389" and r["rang"] == "1" and r["champ_rang"] == "1" else r for r in rows]  # noqa: E731
        t5 = lambda rows: [dict(r, rang="7") if r["cod_aff_form"] == "31389" and r["rang"] == "5" else r for r in rows]  # noqa: E731
        t5c = lambda rows: [dict(r, champ_rang="7") if r["cod_aff_form"] == "31389" and r["champ_rang"] == "5" else r for r in rows]  # noqa: E731
        for name, fname, fn in (("weights 99", "champs.csv", t1), ("missing text id", "criteres.csv", t2), ("importance 5", "criteres.csv", t3),
                                ("criterion without field", "criteres.csv", t4), ("field ranks with a gap", ("champs.csv", "criteres.csv"), (t5, t5c))):
            for f, b in keep.items():
                (out / f).write_bytes(b)
            tamper(fname, fn)
            gr2, con2, _ = _built(c, out)
            g = gr2.for_formation(con2, "31389")
            if g is not None and g.get("grille"):
                bad.append(f"{name}: still served")
            if gr2.for_formation(con2, "4100") is None:
                bad.append(f"{name}: another formation lost")
            con2.close()
        # the full build: the grids' JSON and texts go to the file beside the warehouse (10 MB of JSON would push it over its
        # 95 MB budget); the warehouse keeps one small row per formation, and the API still reads the whole grid
        for f, b in keep.items():                    # the stores as harvested (the tampering above is undone)
            (out / f).write_bytes(b)
        import duckdb
        wh, side = Path(d) / "w.duckdb", Path(d) / "rapport_textes.duckdb"
        duckdb.connect(str(side)).close()
        cw = duckdb.connect(str(wh))
        c.mod("gr").build(cw, textes=side, src=out)
        held = [t for (t,) in cw.execute("SELECT table_name FROM information_schema.tables WHERE table_name LIKE 'grille_%'").fetchall()]
        cw.close()
        cw = duckdb.connect(str(wh), read_only=True)
        grw = c.mod("gr")
        g = grw.for_formation(cw, "31389")
        cw.close()
        if held or not g or [x["poids"] for x in g["champs"]] != [50, 30, 10, 5, 5]:
            bad.append(f"full build: warehouse holds {held}, served {bool(g)}")
    real = ""
    if c.real and (FICHES / "etat.csv").exists():
        gr = c.mod("gr")
        rows, _used, audit = gr.assemble(FICHES)
        off = [g["cod_aff_form"] for g in rows if g["grille"] and sum(x["poids"] for x in g["champs"]) != 100]
        bad += [f"real: {off[:5]}"] if off else []
        real = f"; real: {len(rows)} fiches, {sum(g['grille'] for g in rows)} grids, {sum(1 for a in audit if a[2].startswith('écartée'))} dropped"
        if c.db and Path(c.db).exists():
            import duckdb
            con = duckdb.connect(str(c.db), read_only=True)
            try:
                if gr.RP._has(con, "core", "fiche_champ"):
                    n = con.execute("""SELECT count(*) FROM (SELECT cod_aff_form FROM core.fiche_champ GROUP BY 1
                                       HAVING sum(poids) <> 100)""").fetchone()[0]
                    bad += [f"warehouse: {n} grids not adding up"] if n else []
            finally:
                con.close()
    return not bad, f"{len(c.pages)} round trips, 5 tampered stores{real}; {bad[:4]}"


def top(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(|^const {re.escape(name)} = ", js, re.M)
    if not m:
        return ""
    if js[m.start():].startswith("const "):
        end = js.index("\n", m.start())
        if js[m.start():end].rstrip().endswith("{"):
            end = js.index("\n};", m.start()) + 3
        return js[m.start(): end]
    return js[m.start(): js.find("\n}", m.start()) + 2]


def node(prog: str, data):
    n = shutil.which("node")
    if not n:
        return None
    r = nodefile.run([n, "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


HOSTILE = "<img src=x onerror=alert(1)>"


@check("GR7 page: grilleCard escapes, shows every weight and importance (label + dots), campaign, fait foi, no chance, vouvoiement")
def gr7(c: Ctx):
    defs = "\n".join(top(c.js, n) for n in ("esc", "ACAD_LABEL", "acadLabel", "acadDe", "fmt", "rateBar", "GR_IMP", "ficheText", "grilleImp", "grilleHas", "grilleParts", "grilleAncienne", "grilleCard"))
    g = {"session": 2026, "lu_le": "2026-11-13", "url": "https://dossier.parcoursup.fr/x?g_ta_cod=1", "grille": True,
         "nationaux": f"Savoir lire.\n- {HOSTILE}\n- Écrire", "complementaires": None, "conseils": HOSTILE,
         "champs": [{"rang": 1, "champ": "Résultats scolaires", "poids": 73, "intitule": "x", "criteres": [
             {"critere": HOSTILE, "elements": "Notes de " + HOSTILE, "importance": 4, "importance_label": "Essentiel"},
             {"critere": "Rang", "elements": None, "importance": 1, "importance_label": "Complémentaire"}]},
                    {"rang": 2, "champ": "Motivation", "poids": 27, "intitule": "y", "criteres": [
                        {"critere": "Projet", "elements": "Lettre", "importance": 3, "importance_label": "Très important"}]}]}
    empty = {"session": 2026, "grille": False, "nationaux": None, "complementaires": None, "champs": []}
    only = dict(empty, nationaux="Attendus " + HOSTILE)
    notice = dict(empty, info="Cette formation n'examine pas les candidatures " + HOSTILE)
    prog = defs + """
const data = JSON.parse(require("fs").readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(data.map((g) => grilleCard(g))));"""
    try:
        out = node(prog, [g, empty, only, None, notice])
    except RuntimeError as e:
        return False, f"node: {e}"
    if out is None:
        return True, "node not installed"
    h, e, o, n, nt = out
    bad = []
    if "<img" in h or "<img" in o or "&lt;img src=x onerror=alert(1)&gt;" not in h:
        bad.append("a stored string is not escaped")
    for w in ("73 %", "27 %", "Essentiel", "Complémentaire", "Très important", "campagne 2026", "fait foi", "pas des chances d'admission",
              "Les attendus nationaux", "13/11/2026", "https://dossier.parcoursup.fr/x?g_ta_cod=1"):
        if w not in h:
            bad.append(f"missing {w!r}")
    dots = re.findall(r'<span class="gr-dots" aria-hidden="true">(.*?)</span>', h)
    if [d.count('class="on"') for d in dots] != [4, 1, 3]:
        bad.append(f"dots {[d.count('class=\"on\"') for d in dots]}")
    if 'class="rp-imp imp0">Essentiel' not in h or 'class="rp-imp imp3">Complémentaire' not in h:
        bad.append("importance class")
    if "<li>" not in h:
        bad.append("expectations list not rendered as a list")
    if "examine pas les candidatures" not in nt or "<img" in nt or 'class="gr-info"' not in nt:
        bad.append("the notice alone is not shown, or not escaped")
    if e != "" or n != "" or "Les attendus nationaux" not in o or "Vue d'ensemble" in o:
        bad.append(f"empty/only-expectations: {e[:40]!r} {o[:40]!r}")
    txt = re.sub(r"<[^>]+>", " ", h)
    if re.search(r"\b(tu|ton|ta|tes|toi)\b", txt, re.I) or re.search(r"\bchances?\b", txt.replace("pas des chances", "")):
        bad.append("tutoiement or a chance")
    vf = top(c.js, "viewFormation")
    if "grilleCard(d.grille)" not in vf or 'const juryHtml = grHtml + crHtml + repHtml ? (isReo(store.get("profile", null)) ? JURY_REO : "") + grHtml + crHtml + repHtml : "";' not in vf or 'kind: "grille"' not in vf:
        bad.append("the jury tab does not put the grid first")
    if 'd.jury_tab.kind === "grille" ? `Comment votre dossier sera examiné' not in top(c.js, "summaryBand"):
        bad.append("the summary link does not name the grid")
    return not bad, f"3 cards rendered; {bad[:4]}"


@check("GR8 plumbing: workflow modes, fingerprint, vercelignore, sources, API, README, CLAUDE.md, durations")
def gr8(c: Ctx):
    bad = []
    wf = (REPO / ".github" / "workflows" / "suptracker-rapports.yml").read_text()
    wf += (REPO / ".github" / "workflows" / "suptracker-lecture.yml").read_text()        # audit 11, PR 9: the readings, called by the former
    for w in ("needs.demande.outputs.mode == 'grilles' || needs.demande.outputs.mode == 'quotidien'", "python scripts/fiches_grilles.py data/suptracker.duckdb data/fiches",
              "\"quotidien\" if os.environ.get(\"EVENT\") == \"schedule\"", "needs.demande.outputs.mode == 'live' || needs.demande.outputs.mode == 'quotidien'",
              "data/rapports/live data/fiches"):
        if w not in wf:
            bad.append(f"rapports workflow: {w[:50]}")
    # the build fingerprint (in the workflow) and the harvest fingerprint (scripts/harvest_fingerprint.sh, read by the workflow for its
    # check AND the value it writes) both take the grids' content files and only (code, status) of etat.csv
    wf_only = (REPO / ".github" / "workflows" / "suptracker-data.yml").read_text()
    dw = wf_only + (ROOT / "scripts" / "harvest_fingerprint.sh").read_text()
    content = "data/fiches/champs.csv data/fiches/criteres.csv data/fiches/attendus.csv data/fiches/identite.csv data/fiches/frais.csv data/fiches/contact.csv data/fiches/quotas.csv data/fiches/textes.csv.gz"
    proj = "cut -d, -f1,2 data/fiches/etat.csv 2>/dev/null || true"
    if (dw.count(content) != 2 or dw.count(proj) != 2 or dw.count("data/fiches/etat.csv") != 2 or re.search(r"data/fiches(?:/)?[ ;|]", dw)
            or wf_only.count("bash scripts/harvest_fingerprint.sh") != 4):
        bad.append("data workflow fingerprint")
    bad += fingerprint_follows_status(c, proj)
    if "**/data/fiches/" not in (ROOT / ".vercelignore").read_text().splitlines():
        bad.append(".vercelignore")
    from suptracker import sources
    s = next((x for x in sources.SOURCES if x["key"] == "fiches_parcoursup"), None)
    if not s or s["status"] != "en_ligne" or "grilles" not in s["feeds"]:
        bad.append("sources.py")
    api = apitext.API.read_text()
    if '"grille": GR.for_formation(_con().cursor(), rec["cod_aff_form"])' not in api:
        bad.append("api")
    if "grilles.build(con, textes=rapports.textes_path(db_path))" not in (ROOT / "suptracker" / "build.py").read_text():
        bad.append("build")
    readme = (ROOT / "README.md").read_text()
    if "redteam_grilles.py" not in readme or "## The evaluation grids of the Parcoursup fiches" not in readme:
        bad.append("README")
    if "redteam_grilles.py" not in memoire.texte():
        bad.append("CLAUDE.md")
    dur = json.loads((ROOT / "tests" / "durations.json").read_text())
    if "tests/test_grilles.py" not in dur and "test_grilles.py" not in dur:
        bad.append("durations")
    if "beautifulsoup4" not in (ROOT / "requirements-pipeline.txt").read_text():
        bad.append("requirements-pipeline (bs4)")
    return not bad, f"{bad}"


def fingerprint_follows_status(c: Ctx, proj: str) -> list:
    """Codex: the build keeps a fiche by its etat.csv STATUS, so a status flip with unchanged content files must change the
    fingerprint, and a reading-date-only refresh must not. Runs the workflow's own projection command on fake harvests."""
    bad = []
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "data" / "fiches"
        run_proj = lambda: subprocess.run(["bash", "-c", proj.rstrip(";")], cwd=d, capture_output=True, text=True).stdout  # noqa: E731
        content = lambda: [(out / f).read_bytes() for f in ("champs.csv", "criteres.csv", "attendus.csv", "textes.csv.gz")]  # noqa: E731
        _fake_harvest(c, out, c.pages)
        p1, c1, e1 = run_proj(), content(), (out / "etat.csv").read_bytes()
        _fake_harvest(c, out, c.pages, now_shift_days=25)              # every fiche read again, same content
        p2, c2, e2 = run_proj(), content(), (out / "etat.csv").read_bytes()
        if not p1 or p1 != p2 or c1 != c2 or e1 == e2:
            bad.append("a reading-date-only refresh moves the fingerprint (or the test did not refresh)")
        _fake_harvest(c, out, dict(c.pages, **{"31389": None}), now_shift_days=50)   # a fiche fails on refresh
        p3, c3 = run_proj(), content()
        if c3 != c2 or p3 == p2 or "31389,failed" not in p3:
            bad.append("a status flip with unchanged content leaves the fingerprint unchanged")
    return bad


# --------------------------------------------------------------------------------------------------------------------- GR10
JURY_NAMES = ("esc", "ACAD_LABEL", "acadLabel", "acadDe", "fmt", "rateBar", "GR_IMP", "ficheText", "grilleImp", "grilleHas", "grilleParts", "rpText", "rpLabel", "RP_SPE", "RP_IMP",
              "RP_OPTIONS", "rpNonRecoupe", "rpPending", "rapportSource", "juryParts", "grilleAncienne", "juryMerged")


def top_bal(js: str, name: str) -> str:
    """A top-level const read up to its balanced end (RP_OPTIONS spans several lines), else top()."""
    m = re.search(rf"^const {re.escape(name)} = ", js, re.M)
    if not m:
        return top(js, name)
    end = m.start()
    while True:
        end = js.index("\n", end) + 1
        part = js[m.start():end]
        if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.rstrip().endswith(";"):
            return part


@check("GR10 one jury card: fiche first and prevailing (grid, advice), report only for what the fiche lacks, both credited, escaped")
def gr10(c: Ctx):
    if not all(top_bal(c.js, n) for n in JURY_NAMES):
        return False, "a renderer is missing from app.js"
    prog = "const bacProfile = () => ({ spe1: 'MATHS', spe2: 'SES' });\n" + "\n".join(top_bal(c.js, n) for n in JURY_NAMES) + """
const D = JSON.parse(require("fs").readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify([juryMerged(D.g, D.rp), juryMerged(D.g2, D.rp2)]));"""
    g = {"session": 2026, "lu_le": "2026-11-13", "url": "https://dossier.parcoursup.fr/x", "grille": True, "nationaux": "Attendus " + HOSTILE,
         "complementaires": None, "conseils": "Conseil fiche " + HOSTILE,
         "champs": [{"rang": 1, "champ": "Résultats scolaires", "poids": 100, "intitule": "x",
                     "criteres": [{"critere": "Notes fiche", "elements": "Bulletins", "importance": 4, "importance_label": "Essentiel"}]}]}
    rp = {"session": 2025, "capture": "20250709", "source": "live", "archive": "https://dossierappel.parcoursup.fr/r.pdf", "recoupe": True,
          "textes": {"criteres": [{"champ": "Résultats", "critere": "Critère rapport " + HOSTILE, "elements": "x", "importance": "Important"}],
                     "eds": {"pris_en_compte": "Oui", "liste": {"Générale": ["Mathématiques Spécialité"]}},
                     "options_citees": {"maths_expertes": ["Option " + HOSTILE]},
                     "eliminatoires": "Élim " + HOSTILE, "modalites": "Modalités rapport", "algorithme": None, "conseils": "Conseil rapport"}}
    g2 = {"session": 2026, "grille": False, "nationaux": "Attendus nationaux", "complementaires": None, "conseils": None, "champs": []}
    rp2 = dict(rp, recoupe=False, session=2026)
    try:
        out = node(prog, {"g": g, "rp": rp, "g2": g2, "rp2": rp2})
    except RuntimeError as e:
        return False, f"node: {e}"
    if out is None:
        return True, "node not installed"
    a, b = out
    bad = []
    if "<img" in a + b:
        bad.append("a stored string is not escaped")
    if a.count("<h2>") != 1 or b.count("<h2>") != 1:
        bad.append("not ONE card")
    if "Notes fiche" not in a or "Critère rapport" in a or "les remplace" not in a:
        bad.append("with a grid: the report's criteria are shown beside it, or the replacement is not said")
    if "Conseil fiche" not in a or "Conseil rapport" in a:
        bad.append("the report's advice beside the fiche's")
    add = a[a.find("ajoute"):] if "ajoute" in a else ""
    if not add or not all(w in add for w in ("prendre en compte", "Option &lt;img", "Élim &lt;img", "Modalités rapport")):
        bad.append("what the report adds is missing or not under its session")
    if "Ce que le rapport du jury 2025 ajoute" not in a or "fiche Parcoursup 2026" not in a or "fait foi" not in a:
        bad.append("the two sources are not named with their sessions, the fiche prevailing")
    if "Lu le 13/11/2026" not in a and "13/11/2026" not in a or "rapport public Parcoursup de la session 2025" not in a:
        bad.append("both sources are not credited")
    if a.find("Notes fiche") > a.find("ajoute"):
        bad.append("the fiche does not come first")
    if "Critère rapport" not in b or "ne publie pas de grille" not in b or "Conseil rapport" not in b or "pas encore recoupé" not in b:
        bad.append("without a grid: the report's criteria, advice or its pending mark are lost")
    txt = re.sub(r"<[^>]+>", " ", a + b)
    if re.search(r"\b(tu|ton|ta|tes|toi)\b", txt, re.I) or re.search(r"\bchances?\b", txt.replace("pas des chances", "")):
        bad.append("tutoiement or a chance")
    vf = top(c.js, "viewFormation")
    if "const both = grilleHas(d.grille) && !!(d.rapport && d.rapport.textes);" not in vf \
            or "const grHtml = both ? juryMerged(d.grille, d.rapport) : grilleCard(d.grille);" not in vf \
            or 'const repHtml = both ? "" : juryCard(d.rapport)' not in vf or 'kind: "both"' not in vf:
        bad.append("the jury tab does not merge the two sources")
    if 'd.jury_tab.kind === "both"' not in top(c.js, "summaryBand"):
        bad.append("the summary link does not name both sources")
    return not bad, f"{bad[:4]}"


@check("GR11 campaign switch (sprint 3): fiches showing a newer campaign are read again at once; the campaign is read without the « analysent » line")
def gr11(c: Ctx):
    """Parcoursup opens the next campaign's fiches in December: every fiche still read for the older campaign is read again
    at the next run (not when its 20-day refresh comes round), once (a fiche read within 12 hours waits); a fiche that
    prints no « analysent les candidatures » line (7,735 apprenticeship offers on 2026-11-21) takes its campaign from its
    capacity line (« 359 places en 2026 »)."""
    bad = []
    nxt = {k: v.replace("avril-mai 2026", "avril-mai 2027").replace("places en 2026", "places en 2027") for k, v in c.pages.items()}
    if any(v == c.pages[k] for k, v in nxt.items()):
        return False, "a saved page prints no campaign to move to 2027"
    fp = c.mod("fp")
    for k, v in c.pages.items():
        bare = re.sub(r"Les formations analysent les candidatures en[^<]*", "", v)
        if fp.parse(bare)["session"] != 2026 or fp.parse(nxt[k])["session"] != 2027:
            bad.append(f"{k}: campaign without the « analysent » line {fp.parse(bare)['session']}, next {fp.parse(nxt[k])['session']}")
    if fp.parse(next(iter(c.pages.values())).replace("places en 2026", "places offertes").replace("avril-mai 2026", "avril-mai"))["session"] is not None:
        bad.append("a campaign invented when the fiche prints none")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "fiches"
        _fake_harvest(c, out, c.pages)
        if (out / "archive").exists():
            bad.append("a first reading archived")
        first26 = {n: sorted(tuple(sorted(r.items())) for r in csv.DictReader(open(out / n, encoding="utf-8")))
                   for n in ("champs.csv", "criteres.csv", "identite.csv", "attendus.csv")}
        _r, reads = _fake_harvest(c, out, nxt, now_shift_days=1)          # well within the 20-day refresh
        etat = {r["cod_aff_form"]: r for r in csv.DictReader(open(out / "etat.csv", encoding="utf-8"))}
        if not set(c.pages) <= set(reads) or {etat[k]["session"] for k in c.pages} != {"2027"}:
            bad.append(f"the switch to 2027 read {sorted(set(reads))[:5]} of {len(c.pages)}; sessions {sorted({etat[k]['session'] for k in c.pages})}")
        champs = {r["cod_aff_form"]: r["session"] for r in csv.DictReader(open(out / "champs.csv", encoding="utf-8"))}
        if set(champs.values()) != {"2027"}:
            bad.append(f"grids still stored for {sorted(set(champs.values()))}")
        # owner, 2026-12-18: what each fiche printed for 2026 is kept under archive/2026/, the same rows as before the switch
        arc = out / "archive"
        got = {n: sorted(tuple(sorted(r.items())) for r in csv.DictReader(open(arc / "2026" / n, encoding="utf-8")))
               for n in ("champs.csv", "criteres.csv", "identite.csv", "attendus.csv")} if (arc / "2026").exists() else {}
        if got != first26:
            bad.append(f"archive/2026 not the 2026 readings: {sorted(got)} vs {sorted(first26)}")
        _r2, reads2 = _fake_harvest(c, out, nxt, now_shift_days=1)
        if len(reads2) > 3:
            bad.append(f"fiches already read for 2027 read again: {len(reads2)} reads")
        if sorted(p.name for p in arc.iterdir()) != ["2026"]:
            bad.append(f"a re-reading of the same campaign archived: {sorted(p.name for p in arc.iterdir())}")
        # one fiche still printing 2026 after the switch is read again the next day, not at every run of the same day
        late = dict(nxt, **{"4100": c.pages["4100"]})
        out2 = Path(d) / "fiches2"
        _fake_harvest(c, out2, c.pages)
        _fake_harvest(c, out2, late, now_shift_days=1)
        _r3, reads3 = _fake_harvest(c, out2, late, now_shift_days=1)
        _r4, reads4 = _fake_harvest(c, out2, late, now_shift_days=2)
        if reads3.count("4100") > (1 if "4100" in reads3[:3] else 0) or "4100" not in reads4:
            bad.append(f"a fiche still on 2026: read again the same day {reads3.count('4100')}, next day {'4100' in reads4}")
        # a fiche read again for the SAME campaign is not archived (only a switch is)
        arch2 = out2 / "archive" / "2026" / "identite.csv"
        got2 = {r["cod_aff_form"] for r in csv.DictReader(open(arch2, encoding="utf-8"))} if arch2.exists() else set()
        if got2 != set(c.pages) - {"4100"}:
            bad.append(f"archive/2026 after a same-campaign re-reading: {sorted(got2)[:5]}")
    return not bad, f"{len(c.pages)} fiches switched to 2027 at the next run; campaign read from the capacity line; {bad[:3]}"


# --------------------------------------------------------------------------------------------------------------------- GR13
# owner, 2026-12-15 (PR 1.4, « prépare le lecteur des fiches 2027 »): the rates the fiche prints under « Action mise en œuvre
# pour favoriser l'égalité d'accès » (boursiers au minimum, non-résidents au maximum, bacheliers technologiques or
# professionnels), read by reader version 6 and stored in quotas.csv
ECHANTILLON = FICHES / "echantillon"


def bs_quotas(page: str) -> list[tuple]:
    """Independent reading: the callout found by its heading's text, its dialogs removed, each bold line's big number and the
    words after it."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page, "html.parser")
    for d in soup.find_all("dialog"):
        d.decompose()
    h = next((x for x in soup.find_all(["h3", "h4", "h5", "h6"])
              if norm(x.get_text()).startswith("Action mise en œuvre pour favoriser l") and "égalité d" in x.get_text()), None)
    if h is None:
        return []
    box = h.find_parent("div")
    out = []
    for p in box.find_all("p"):
        big = p.find("span", class_="fr-text--xl")
        if "fr-text--bold" not in (p.get("class") or []) or big is None:
            continue
        m = re.fullmatch(r"(\d{1,3}(?:[,.]\d{1,2})?)\s*%", norm(big.get_text()))
        if not m or float(m.group(1).replace(",", ".")) > 100:
            continue
        big.extract()
        # the 2027 fiches (17 Dec 2026) print the words first, then « : » and the rate: the colon is not part of the words
        out.append((float(m.group(1).replace(",", ".")), re.sub(r"\s*:$", "", norm(p.get_text(" ")))))
    return out


def _quota_pages(c: Ctx) -> dict:
    pages = {f"live/{k}": v for k, v in c.pages.items()}
    pages.update({f"cas/{k}": v for k, v in c.cas.items()})
    if ECHANTILLON.exists():
        pages.update({f"echantillon/{p.stem}": p.read_text(encoding="utf-8", errors="ignore") for p in sorted(ECHANTILLON.glob("*.html"))})
    return pages


def _rate_line(rate: str, words: str) -> str:
    return f'<li><p class="fr-text--bold fr-mb-0"><span class="fr-text--xl">{rate}</span> {words}</p></li>'


@check("GR13 printed rates (reader 6): BeautifulSoup agrees on every saved fiche; hostile lines; quotas.csv written and replaced")
def gr13(c: Ctx):
    fp, bad = c.mod("fp"), []
    if fp.VERSION < 6:
        bad.append(f"reader version {fp.VERSION}: version 6 reads the rates, an older stored fiche must be read again")
    pages, n_lines = _quota_pages(c), 0
    for k, page in pages.items():
        got = fp.quotas(page)
        theirs = bs_quotas(page)
        n_lines += len(theirs)
        if [(x["taux"], x["texte"]) for x in got] != theirs:
            bad.append(f"{k}: reader {[(x['taux'], x['texte']) for x in got]} vs BeautifulSoup {theirs}")
        for i, x in enumerate(got):
            t = re.fullmatch(r"(?:de |d['’])(.+?)(?: au (minimum|maximum))? en (20\d\d)", x["texte"])
            want = (t.group(1), t.group(2), int(t.group(3))) if t else (None, None, None)
            if x["texte"].startswith("Taux "):        # the 2027 wording, its own reading: direction first, then who
                u = re.fullmatch(r"Taux (minimum|maximum) (?:de |d['’])(.+?)(?: fixé)?(?: pour cette formation(?: de \S+)?| de la formation)? en (20\d\d)", x["texte"])
                want = (u.group(2), u.group(1), int(u.group(3))) if u else (None, None, None)
            if (x["qui"], x["sens"], x["annee"]) != want or x["rang"] != i + 1:
                bad.append(f"{k}: parts {x}")
    # ground truth read by eye on the saved fiches (2026-12-15)
    truth = {"live/28451": [(16.0, "boursiers", "minimum"), (3.0, "candidats non résidents dans l'académie", "maximum")],
             "live/2986": [(9.0, "boursiers", "minimum"), (30.0, "bacheliers professionnels", None)],
             "live/4100": [(17.0, "boursiers", "minimum"), (50.0, "bacheliers technologiques", None)],
             "live/20772": [],
             # the 2027 layout (read by eye on fiches saved on 17 Dec 2026): the words, a colon, then the rate
             "echantillon/code_13883": [(36.0, "lycéens boursiers", "minimum"),
                                        (3.0, "candidats ayant leur résidence hors du secteur géographique de référence", "maximum")],
             "echantillon/code_11355": [(20.0, "lycéens boursiers", "minimum"), (50.0, "bacheliers technologiques", "minimum")],
             "echantillon/code_6747": [(10.0, "lycéens boursiers", "minimum")]}
    for k, want in truth.items():
        got = [(x["taux"], x["qui"], x["sens"]) for x in fp.quotas(pages[k])] if k in pages else None
        if got != want:
            bad.append(f"{k}: {got} != {want}")
    # hostile lines, on a real fiche's callout
    base = pages["live/28451"]
    anchor = '<span class="fr-text--xl">16%</span> de boursiers au minimum  en 2026</p>'
    if anchor not in base:
        bad.append("the ground-truth fiche changed: hostile lines not tested")
    else:
        extra = (_rate_line("150%", "de boursiers au minimum en 2026") + _rate_line("12,5 %", "de places pour les sportifs en 2027")
                 + _rate_line("8%", "réservés aux sportifs de haut niveau") + _rate_line("douze", "de boursiers au minimum en 2026")
                 + '<dialog id="x"><h1>Titre</h1><p class="fr-text--bold"><span class="fr-text--xl">99%</span> de tout le monde en 2026</p></dialog>')
        host = base.replace(anchor, anchor + extra, 1)
        got = [(x["taux"], x["texte"], x["qui"], x["sens"], x["annee"]) for x in fp.quotas(host)]
        want = [(16.0, "de boursiers au minimum en 2026", "boursiers", "minimum", 2026),
                (12.5, "de places pour les sportifs en 2027", "places pour les sportifs", None, 2027),
                (8.0, "réservés aux sportifs de haut niveau", None, None, None),
                (3.0, "de candidats non résidents dans l'académie au maximum en 2026", "candidats non résidents dans l'académie", "maximum", 2026)]
        if got != want:
            bad.append(f"hostile callout: {got}")
        other = re.sub(r"pour favoriser l.égalité d.accès", "pour favoriser la réussite", base, count=1)
        if other == base or fp.quotas(other) or fp.quotas(base.replace("Action mise en œuvre pour favoriser", "Autre encadré pour favoriser", 1)):
            bad.append("rates read outside the « égalité d'accès » callout")
        if fp.parse(host).get("quotas") != fp.quotas(host):
            bad.append("parse() does not carry the rates")
    # the harvest: quotas.csv holds what the reader read, masked; a fiche read again without rates loses its rows
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "fiches"
        sub = {k: c.pages[k] for k in ("28451", "2986", "20772", "4100")}
        mail = re.sub(r"(de bacheliers professionnels\s+en 2026)", r"\1 contact@ecole.fr", sub["2986"], count=1)
        if mail == sub["2986"]:
            bad.append("the fiche 2986 no longer prints its bac pro rate: masking not tested")
        _fake_harvest(c, out, dict(sub, **{"2986": mail}))
        rows = list(csv.DictReader(open(out / "quotas.csv", encoding="utf-8"))) if (out / "quotas.csv").exists() else []
        got = [(r["cod_aff_form"], r["rang"], r["taux"], r["qui"], r["sens"], r["annee"]) for r in rows]
        want = [(k, str(x["rang"]), f"{x['taux']:g}", x["qui"] or "", x["sens"] or "", str(x["annee"] or ""))
                for k in sorted(sub, key=lambda x: (len(x), x)) for x in fp.quotas(dict(sub, **{"2986": mail})[k])]
        if got != want:
            bad.append(f"quotas.csv {got} != {want}")
        if not any("@" in r["texte"] for r in rows):          # owner 2026-12-18: contacts kept as printed
            bad.append("an e-mail address printed beside a rate is lost")
        if any(r["session"] != "2026" for r in rows):
            bad.append(f"sessions {sorted({r['session'] for r in rows})}")
        # read again 30 days later, the fiche 28451 now prints no rate: its rows go
        gone = dict(sub, **{"28451": sub["28451"].replace("Action mise en œuvre pour favoriser", "Autre encadré pour favoriser", 1)})
        _fake_harvest(c, out, gone, now_shift_days=30)
        rows2 = list(csv.DictReader(open(out / "quotas.csv", encoding="utf-8")))
        if any(r["cod_aff_form"] == "28451" for r in rows2) or not any(r["cod_aff_form"] == "4100" for r in rows2):
            bad.append(f"rows after a re-reading: {sorted({r['cod_aff_form'] for r in rows2})}")
    from suptracker import coordonnees as CO
    old = CO.RETIRES
    CO.RETIRES = frozenset({"contact@ecole.fr"})
    try:
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "fiches"
            _fake_harvest(c, out, {"2986": mail})
            rows = list(csv.DictReader(open(out / "quotas.csv", encoding="utf-8"))) if (out / "quotas.csv").exists() else []
            if any("contact@ecole.fr" in r["texte"] for r in rows) or not any(CO.RETIRE_MASK in r["texte"] for r in rows):
                bad.append("a removed address printed beside a rate is kept")
    finally:
        CO.RETIRES = old
    if c.real and (FICHES / "quotas.csv").exists():
        rows = list(csv.DictReader(open(FICHES / "quotas.csv", encoding="utf-8")))
        odd = [r for r in rows if not 0 <= float(r["taux"]) <= 100 or CO.garde(r["texte"]) != r["texte"]]
        if odd:
            bad.append(f"harvested rows out of range or carrying a removed contact: {odd[:3]}")
    return not bad, f"{len(pages)} saved fiches, {n_lines} printed rates, both readings agree; {bad[:3]}"


# --------------------------------------------------------------------------------------------------------------------- GR14
# the 2027 fiches (17 Dec 2026): the 5,139 fiches read again that morning lost 30 % of their State labels (the run stopped,
# GR12): the image now carries a content hash. 36 fiches that had a label were saved (« grilles_echantillon »)
@check("GR14 2027 fiches (reader 7): the State label through the hashed image name, the campaign from the report line")
def gr14(c: Ctx):
    fp, bad = c.mod("fp"), []
    if fp.VERSION < 7:
        bad.append(f"reader version {fp.VERSION}: version 7 reads the 2027 fiches, the fiches read by 6 must be read again")
    ident = {r["cod_aff_form"]: r for r in csv.DictReader(open(FICHES / "identite.csv", encoding="utf-8"))} if (FICHES / "identite.csv").exists() else {}
    from bs4 import BeautifulSoup
    n = n27 = 0
    for p in sorted(ECHANTILLON.glob("code_*.html")) if ECHANTILLON.exists() else []:
        page = p.read_text(encoding="utf-8", errors="ignore")
        code = p.stem.split("_", 1)[1]
        soup = BeautifulSoup(page, "html.parser")
        head = soup.find(id="header-ff-liste-badges")
        # the red team's own reading: each label image's file name up to its first dot
        theirs = [img.get("src", "").rsplit("/", 1)[-1].split(".")[0] for img in head.find_all("img", class_="img_labellisation")] if head else []
        got = [x["code"] for x in fp.badges(page)["labels"]]
        if got != theirs:
            bad.append(f"{p.stem}: labels {got} vs {theirs}")
        stored = (ident.get(code) or {}).get("labels_codes")
        if stored:
            n += 1
            if "|".join(got) != stored:
                bad.append(f"{p.stem}: stored label {stored}, read {got}")
        t = norm(soup.get_text(" "))
        a = re.search(r"analysent les candidatures en [^.]*?(20\d\d)", t) or re.search(r"\b\d[\d\s]*\s+places?\s+en\s+(20\d\d)\b", t)
        r = re.search(r"rapport public d.analyse des candidatures de la session (20\d\d)", t)
        want = int(a.group(1)) if a else (int(r.group(1)) + 1 if r else None)
        if fp.parse(page)["session"] != want:
            bad.append(f"{p.stem}: session {fp.parse(page)['session']} != {want}")
        n27 += want == 2027
    if c.real and n < 20:
        bad.append(f"only {n} saved fiches with a stored label")
    # hostile: a hash that is not hexadecimal is not a label image name; an old name still reads
    base = '<div id="header-ff-liste-badges"><div class="d-flex"><img class="img_labellisation" src="https://x/labellisation/{}" alt=""/></div><div><span class="fr-badge">Diplôme</span></div></div><h2>'
    for name, want in (("DL_01.svg", ["DL_01"]), ("DL_01.01bd7026564d7fe8.svg", ["DL_01"]), ("DL_01.zz.svg", [])):
        got = [x["code"] for x in fp.badges(base.format(name))["labels"]]
        if got != want:
            bad.append(f"{name}: {got} != {want}")
    return not bad, f"{n} saved fiches with a stored label read back the same, {n27} read as 2027; {bad[:3]}"


SOURCE_MUTANTS = [
    ("js", "report criteria beside the grid", "  const crit = grid ? `${G.global}${G.detail}${R.critHtml ? `",
     "  const crit = grid ? `${G.global}${G.detail}${R.critHtml}${R.critHtml ? `", "GR10"),
    ("js", "both advices shown", "    ${G.conseils || R.conseils}", "    ${G.conseils}${R.conseils}", "GR10"),
    ("js", "report criteria dropped without a grid", "    : R.critHtml ? `${R.critHtml}<p class", "    : R.critHtml ? `<p class", "GR10"),
    ("js", "report additions dropped", "${R.edsHtml}${R.optHtml}${R.elim}${R.modal}${R.algo}` : \"\"}", "` : \"\"}", "GR10"),
    ("js", "two cards again", "  const grHtml = both ? juryMerged(d.grille, d.rapport) : grilleCard(d.grille);",
     "  const grHtml = grilleCard(d.grille);", "GR10"),
    ("js", "report source dropped", '<p class="muted small">Fiche : ${G.source}</p><p class="muted small">${rapportSource(rp)}</p></div>`;',
     '<p class="muted small">Fiche : ${G.source}</p></div>`;', "GR10"),
    ("fp", "caption weight not checked", "if not w or int(w.group(1)) != out[\"champs\"][i][\"poids\"]:", "if not w:", "GR4"),
    ("fp", "sum not checked", 'if sum(x["poids"] for x in out["champs"]) != 100:', "if False:", "GR4"),
    ("fp", "total not checked", "or (total and pct(total[0][1]) != 100):", "or (total and pct(total[0][1]) is None):", "GR4"),
    ("fp", "label vs score not checked", "if IMPORTANCE.get(label) != int(sur.group(1)):", "if label not in IMPORTANCE:", "GR4"),
    ("fp", "table count not checked", "if len(tables) != len(champs):", "if not tables:", "GR4"),
    ("fp", "importance shifted", '"importance": int(sur.group(1)), "importance_label": label', '"importance": 5 - int(sur.group(1)), "importance_label": label', "GR1"),
    ("fp", "a removed contact kept", "    return CO.garde(s)", "    return s", "GR3"),
    ("fp", "every contact masked again", "    return CO.garde(s)", "    return PHONE.sub(MASK_PHONE, EMAIL.sub(MASK_EMAIL, s))", "GR3"),
    ("fp", "elements from the wrong cell", '"elements": mask(text(tds[0]))', '"elements": mask(text(tds[-1]))', "GR1"),
    ("fp", "complementary read as national", 'out["attendus_complementaires"] = mask(_section(page, "Les attendus complémentaires"))',
     'out["attendus_complementaires"] = mask(_section(page, "Les attendus nationaux"))', "GR1"),
    ("fp", "no session", "        out[\"session\"] = int(s.group(1))\n", "        out[\"session\"] = None\n", "GR2"),
    ("fp", "every grid needs 'Au total'", "if not champs or len(total) > 1 or (len(champs) > 1 and not total)", "if not champs or len(total) != 1", "GR4"),
    ("fp", "several fields without 'Au total' accepted", " or (len(champs) > 1 and not total)", "", "GR4"),
    ("fp", "error page read as a fiche", 'if not t or not text(t.group(1)).startswith("Fiche formation"):', "if False:", "GR4"),
    ("fp", "notice not read", 'out["info"] = (mask(text(n.group(1))) or None) if n else None', 'out["info"] = None', "GR4"),
    ("fg", "masked fiches computed once per formation (Codex)", "if c in masked\n",
     "if c in masked_fiches(hid, champs, crits, atts, fees, contacts, quots)\n", "GR5"),
    ("fg", "error page stored as no grid", 'if url is None or p["reason"] == "pas une fiche":', "if url is None:", "GR5"),
    ("fg", "failed fiches wait for the refresh", 'first += [etat[c] for c in order if etat[c]["status"] == "failed" and etat[c]["lu_le"] < yesterday]', "pass", "GR5"),
    ("fg", "a gone formation counted as failed", "if offered is not None and c not in offered:", "if False:", "GR5"),
    ("fg", "the served map says what is offered", "return newest_map(con)", "return {c for (c,) in con.execute('SELECT cod_aff_form FROM core.cartographie').fetchall()}", "GR5"),
    ("rl", "the new map's formations never asked", " | newest_map(con)\n", "\n", "GR5"),
    ("rl", "an empty new map empties the offer", ' and con.execute("SELECT count(*) FROM core.carto_nouvelle").fetchone()[0] else', " else", "GR5"),
    ("fg", "closed words refuse a real fiche", 'return resp is not None and resp.status_code == 200 and bool(', 'return resp is not None and resp.status_code == 200 and "indisponible" not in resp.text.lower() and bool(', "GR5"),
    ("fg", "older reader's fiches never read again", 'and etat[c].get("version") != str(VERSION)\n', "and False\n", "GR5"),
    ("gr", "grid JSON kept in the warehouse", '    if textes is None or not textes.exists():\n        write(con, "core.")', '    if True:\n        write(con, "core.")', "GR6"),
    ("gr", "notice dropped at build", '"info": tx(a.get("info_id")), "champs"', '"info": None, "champs"', "GR6"),
    ("js", "notice not shown", 'info: g.info ? `<div class="gr-info">${ficheText(g.info)}</div>` : ""', 'info: ""', "GR7"),
    ("fg", "closed site writes", "if probe and all(u is None for u, _r in probed):", "if False:", "GR5"),
    ("fg", "no campaign switch", "    first += sorted((etat[c] for c in order if older_campaign(etat[c], newest) and etat[c][\"lu_le\"] < yesterday),", "    first += sorted((etat[c] for c in order if False),", "GR11"),
    ("fg", "probe's campaign ignored", '[parse(r.text)["session"] for u, r in probed if u is not None]', "[]", "GR11"),
    ("fg", "switch read again all day", 'if older_campaign(etat[c], newest) and etat[c]["lu_le"] < yesterday),', "if older_campaign(etat[c], newest)),", "GR11"),
    ("fp", "no capacity-line campaign", " or SESSION_ALT.search(text(page))", "", "GR11"),
    ("fg", "texts stored again", "if i and i not in ids:", "if i:", "GR5"),
    ("fg", "no refresh", 'and etat[c]["lu_le"] < old and id(etat[c]) not in seen),', 'and False and id(etat[c]) not in seen),', "GR5"),
    ("fg", "a rejected fiche keeps an old grid", "        champs.pop(c, None)\n        crits.pop(c, None)\n", "", "GR5"),
    ("fg", "retry forever", 'r["status"] = "retry" if r["status"] == "todo" else "failed"', 'r["status"] = "retry"', "GR5"),
    ("gr", "weights not checked again", "sum(poids) != 100 or", "False or", "GR6"),
    ("gr", "importance not checked", "if not k or any(_int(x[\"importance\"]) not in IMPORTANCE for x in k):", "if not k:", "GR6"),
    ("gr", "orphan criteria ignored", 'if sum(len(x["criteres"]) for x in g["champs"]) != len(cr):', "if False:", "GR6"),
    ("gr", "half a grid served", "        return None                                   # a missing text: nothing rather than half a grid\n", "", "GR6"),
    ("gr", "rank gaps accepted", " or [_int(r[\"rang\"]) for r in ch] != list(range(1, len(ch) + 1))", "", "GR6"),
    ("js", "criterion not escaped", "<td data-label=\"Critère\">${esc(k.critere)}</td>", "<td data-label=\"Critère\">${k.critere}</td>", "GR7"),
    ("js", "expectations not escaped", "if (/^- /.test(ln)) { list.push(ln.slice(2)); continue; }", "if (/^- /.test(ln)) { out.push(`<li>${ln.slice(2)}</li>`); continue; }", "GR7"),
    ("js", "dots off by one", "`<i class=\"${i <= n ? \"on\" : \"\"}\"></i>`", "`<i class=\"${i < n ? \"on\" : \"\"}\"></i>`", "GR7"),
    ("js", "no fait foi", "La grille peut changer d'une campagne à l'autre : la fiche Parcoursup fait foi.", "La grille peut changer.", "GR7"),
    ("js", "grid not in the jury tab", 'const juryHtml = grHtml + crHtml + repHtml ? (isReo(store.get("profile", null)) ? JURY_REO : "") + grHtml + crHtml + repHtml : "";', 'const juryHtml = grHtml + crHtml + repHtml ? (isReo(store.get("profile", null)) ? JURY_REO : "") + crHtml + repHtml : "";', "GR7"),
    ("js", "empty card shown", "const grilleHas = (g) => !!(g && (g.grille || g.nationaux || g.complementaires || g.info));", "const grilleHas = (g) => !!g;", "GR7"),
]


@check("GR12 circuit breaker (rehearsal of the 2027 switch): fiches read again that lose their grid or label stop the run, nothing written")
def gr12(c: Ctx):
    """The 2027 fiches open on 17 December 2026. A layout the reader does not know gives a fiche it still recognises with a
    grid it refuses (or no State label): read again, each would erase its stored grid. Past BREAK_MIN fiches read again with
    more than BREAK_SHARE losing what they had, the run stops and writes nothing but its own status; under the share, the
    run goes on as before (a rejected fiche still loses its grid, GR5)."""
    bad = []
    fg0 = c.mod("fg")
    n = fg0.BREAK_MIN + 10
    good = next((v for v in c.pages.values() if ">5 %<" in v and "labellisation/" in v), None)
    if good is None:
        return False, "no saved page with a grid ending in 5 % and a State label"
    no_grid = good.replace(">5 %<", ">4 %<", 1)                              # weights summing to 99: the grid is refused
    no_label = re.sub(r'labellisation/[A-Za-z0-9_]+\.svg', "labellisation.svg", good)
    codes = [str(500000 + i) for i in range(n)]

    def files(out):
        return {f.name: f.read_bytes() for f in sorted(out.iterdir()) if f.name != "last_run.json"}

    for what, broken_page, key in (("grid", no_grid, "grille"), ("label", no_label, "labels")):
        for share, stops in ((1.0, True), (fg0.BREAK_SHARE + 0.1, True), (fg0.BREAK_SHARE - 0.1, False)):
            with tempfile.TemporaryDirectory() as d:
                out = Path(d) / "fiches"
                _fake_harvest(c, out, {k: good for k in codes})
                before = files(out)
                grids = {r["cod_aff_form"] for r in csv.DictReader(open(out / "champs.csv", encoding="utf-8"))}
                if grids != set(codes):
                    return False, f"the first harvest stored {len(grids)} grids of {n}"
                k = round(share * n)
                res, reads = _fake_harvest(c, out, {x: (broken_page if i < k else good) for i, x in enumerate(codes)}, now_shift_days=25)
                last = json.loads((out / "last_run.json").read_text(encoding="utf-8"))
                if stops:
                    if res.get("status") != "lecteur_a_revoir" or last.get("status") != "lecteur_a_revoir" or key not in res.get("raison", []):
                        bad.append(f"{what} lost on {share:.0%}: run not stopped ({res.get('status')}, {res.get('raison')})")
                    if files(out) != before:
                        bad.append(f"{what} lost on {share:.0%}: the stopped run wrote data files")
                    if len(reads) > n and share == 1.0:
                        bad.append(f"{what}: the stopped run read {len(reads)} fiches")
                    lost = (res.get("perdus") or {}).get(key) or {}
                    if not (lost.get("relues", 0) >= fg0.BREAK_MIN and lost.get("perdues", 0) > fg0.BREAK_SHARE * lost.get("relues", 0)):
                        bad.append(f"{what}: the stop gives no counts ({lost})")
                elif res.get("status") != "open" or last.get("status") != "open":
                    bad.append(f"{what} lost on {share:.0%} (under the share): run stopped ({res.get('status')})")
    # Codex: fiches whose last reading failed keep their stored grid (status « failed »): they count as having one
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "fiches"
        _fake_harvest(c, out, {k: good for k in codes})
        _fake_harvest(c, out, {k: c.cas["page_erreur"] for k in codes}, now_shift_days=25)      # every fiche -> failed, grids kept
        before = files(out)
        if {r["status"] for r in csv.DictReader(open(out / "etat.csv", encoding="utf-8"))} != {"failed"}:
            bad.append("the error pages did not leave every fiche « failed »")
        res, _r = _fake_harvest(c, out, {k: no_grid for k in codes}, now_shift_days=27)
        if res.get("status") != "lecteur_a_revoir" or files(out) != before:
            bad.append(f"failed fiches with a stored grid lose it without a stop ({res.get('status')})")
    # Codex: a stop after a 500-fiche checkpoint undoes the checkpoint too (new fiches first, then the stored grids lost)
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "fiches"
        _fake_harvest(c, out, {k: good for k in codes})
        before = files(out)
        fresh = [str(600000 + i) for i in range(480)]
        pages = {**{k: good for k in fresh}, **{k: no_grid for k in codes}}
        fg = c.mod("fg")
        fg.older_campaign = lambda r, newest: False
        res, reads = _fake_harvest(c, out, pages, now_shift_days=25, fg=fg)
        if res.get("status") != "lecteur_a_revoir" or len(reads) < 500:
            bad.append(f"checkpoint case: {res.get('status')} after {len(reads)} reads")
        elif files(out) != before:
            gone = len(codes) - len({r["cod_aff_form"] for r in csv.DictReader(open(out / "champs.csv", encoding="utf-8"))} & set(codes))
            bad.append(f"a stop after a checkpoint left its writes ({gone} stored grids erased)")
    # under BREAK_MIN fiches read again, never a stop, whatever the share (a handful of fiches proves nothing)
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "fiches"
        few = codes[:fg0.BREAK_MIN - 1]
        _fake_harvest(c, out, {k: good for k in few})
        res, _r = _fake_harvest(c, out, {k: no_grid for k in few}, now_shift_days=25)
        if res.get("status") != "open":
            bad.append(f"{len(few)} fiches read again stop the run ({res.get('status')})")
    # an error page is not a fiche: it never counts as a lost grid (the stored grid is kept anyway, GR5)
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "fiches"
        _fake_harvest(c, out, {k: good for k in codes})
        res, _r = _fake_harvest(c, out, {k: c.cas["page_erreur"] for k in codes}, now_shift_days=25)
        if res.get("status") == "lecteur_a_revoir":
            bad.append("error pages tripped the breaker")
    return not bad, f"{n} fiches read again, grid and label, over and under the share, few fiches, error pages; {bad[:4]}"


SOURCE_MUTANTS += [
    ("fg", "previous campaign not archived", "            archive_fiche(arch, c, tables)\n", "            pass\n", "GR11"),
    ("fg", "every re-reading archived", "        if was and p[\"session\"] and str(p[\"session\"]) != was:", "        if was:", "GR11"),
    ("fg", "archive never written", "quots)\n    save_archive(out, arch)\n", "quots)\n", "GR11"),
    ("fg", "archived after the rows are replaced", "        was = stored_session(c, tables)", "        champs.pop(c, None); crits.pop(c, None)\n        was = stored_session(c, tables)", "GR11"),
    ("fg", "breaker off", "            if broken:\n", "            if False:\n", "GR12"),
    ("fg", "breaker ignores labels", '("labels", had_labels, bool((p.get("badges") or {}).get("labels")))', '("labels", False, True)', "GR12"),
    ("fg", "breaker ignores grids", '("grille", had_grid, p["ok"])', '("grille", False, True)', "GR12"),
    ("fg", "breaker at any share", "gone > BREAK_SHARE * seen]", "gone > 0]", "GR12"),
    ("fg", "breaker from the first fiche", "if seen >= BREAK_MIN and", "if", "GR12"),
    ("fg", "stopped run saves", "                return res\n", "                _save(out, etat, champs, crits, atts, new_texts, idents, fees, contacts)\n                return res\n", "GR12"),
    ("fg", "breaker reads the status, not the stored grid", "had_grid, had_labels = bool(champs.get(c)),", 'had_grid, had_labels = r["status"] == "ok",', "GR12"),
    ("fg", "checkpoint not undone", "                    if (out / name).read_bytes() != body:\n                        (out / name).write_bytes(body)\n", "", "GR12"),
    ("fp", "rates: dialogs read", '    m = _EGALITE.search(re.sub(r"<dialog\\b.*?</dialog>", "", page, flags=re.S))', "    m = _EGALITE.search(page)", "GR13"),
    ("fp", "rates: no 0-100 bound", "    if not 0 <= taux <= 100:", "    if taux < 0:", "GR13"),
    ("fp", "rates: unknown wording dropped", "        t = _TAUX_TEXT.fullmatch(rest)\n", "        t = _TAUX_TEXT.fullmatch(rest)\n        if not t:\n            continue\n", "GR13"),
    ("fp", "rates: comma decimal misread", 'taux = float(r.group(1).replace(",", "."))', 'taux = float(r.group(1).split(",")[0])', "GR13"),
    ("fp", "rates: direction forced", "(?:\\s+au (minimum|maximum))?", "\\s+au (minimum|maximum)", "GR13"),
    ("fp", "rates: any callout", "pour favoriser l.égalité d.accès[^<]*</h[3-6]>", "pour favoriser[^<]*</h[3-6]>", "GR13"),
    ("fp", "rates not in parse", '    out["quotas"] = quotas(page)', '    out["quotas"] = []', "GR13"),
    ("fp", "reader version not bumped", "VERSION = 9 ", "VERSION = 6 ", "GR14"),
    ("fp", "2027: label hash not read", "(?:\\.[0-9a-f]{8,})?\\.svg", "\\.svg", "GR14"),
    ("fp", "2027: rate lines not read", "    if not lines:      # the 2027 layout", "    if False:      # the 2027 layout", "GR13"),
    ("fp", "2027: rate words read as the old wording", "            t = _TAUX_TEXT_2027.fullmatch(words)", "            t = _TAUX_TEXT.fullmatch(words)", "GR13"),
    ("fp", "2027: report session taken as the fiche's", "out[\"session\"] = int(s.group(1)) + 1 if s else None", "out[\"session\"] = int(s.group(1)) if s else None", "GR14"),
    ("fp", "2027: no report session", "        s = SESSION_RAPPORT.search(text(page))", "        s = None", "GR14"),
    ("fg", "rates not masked", '"texte": mask(x["texte"])', '"texte": x["texte"]', "GR13"),
    ("fg", "rates kept after a re-reading", "        quots[c] = [", "        quots[c] = quots.get(c) or [", "GR13"),
    ("fg", "rates not saved", "    if quots is not None and (quots or", "    if False and (quots or", "GR13"),
    ("fg", "stop not recorded", '                (out / "last_run.json").write_text(json.dumps(res, indent=1), encoding="utf-8")\n                return res', "                return res", "GR12"),
]


@check("GR9 mutation test: reader, harvest, build and page mutants each caught")
def gr9(c: Ctx):
    base_bad = [fn.check_name.split()[0] for fn in CHECKS[:7] if not fn(c)[0]]
    if base_bad:
        return False, f"the unmutated code fails {base_bad}: mutants not counted"
    caught, missed = 0, []
    for kind, name, old, new, target in SOURCE_MUTANTS:
        m = copy.copy(c)
        src = c.js if kind == "js" else c.src[kind]
        if old not in src:
            missed.append(f"{name} (anchor gone)")
            continue
        if kind == "js":
            m.js = src.replace(old, new, 1)
        else:
            m.src = dict(c.src, **{kind: src.replace(old, new, 1)})
        fn = next(f for f in CHECKS if f.check_name.startswith(target + " "))
        try:
            ok = fn(m)[0]
        except Exception:  # noqa: BLE001  a crash is a catch
            ok = False
        caught += not ok
        if ok:
            missed.append(name)
    return not missed, f"{caught}/{len(SOURCE_MUTANTS)} caught; missed {missed}"


def run(db: Path | None = None, real: bool = False) -> list[dict]:
    c = Ctx(real=real, db=db)
    out = []
    for fn in CHECKS:
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--real", action="store_true", help="also the harvested data/fiches and the committed warehouse")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = ap.parse_args(argv)
    res = run(db=a.db, real=a.real)
    for r in res:
        print(f"{'PASS' if r['ok'] else 'FAIL'} {r['check']} ({r['s']} s)\n     {r['detail']}")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
