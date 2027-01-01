"""Red team of lot N part 2 (owner 2026-12-18). The fiche's « égalité d'accès » rates on the formation page: each line of the
callout (minimum share of boursiers, of bacheliers professionnels / technologiques, maximum share of non-residents) is QUOTED
from the live Parcoursup fiche, verbatim, in the fiche's own layout, with its rate as printed; never a rate typed by the site.

The search list's « Trier par » (Pertinence, Distance, Taux d'accès officiel, Nom) and its « Comment chercher » help.

    python scripts/redteam_lotn2.py [--checks Q1,Q2]

  Q1 the module on hand-made harvest files: only fiches still read, the fiche's order, the words verbatim, a rate outside
     0..100 or a line without words dropped, a duplicate rank once, the fiche link only on a parcoursup.fr https address
  Q2 independent re-derivation on the real harvest (data/fiches): every line of a read fiche is served, word for word, and
     nothing else is
  Q3 the card in Node: the 2026 layout (« 9 % de boursiers … ») and the 2027 one (« Taux minimum … : 15 % »), decimals as
     printed, escaping, the line of the student's own bac (pro / techno) marked and no other, no card without a line, the link
     only to a parcoursup.fr fiche, « La fiche fait foi »
  Q4 wiring: the build loads the table, the API serves `quotas`, the formation page prints the card before the generic sentence
     (which stays for a formation whose fiche prints no rate)
  Q6 the sort: four orders, the default unchanged and first; « figures first » the first key of every order; the rate order says
     the rate is official and not the chances; a distance without a point keeps the default; an unknown value is refused; the
     order kept for the visit only (never stored); the help folded under the search box
  Q7 a jury grid read on the previous campaign's fiche is said, with the fiche link, once the map's newer campaign is being read;
     never on a grid of the newest campaign, never on bad values
  Q8 the 2027 fiche's « À savoir » events (reader 9): hand-made accordions (one day, several days, online, hours, a bad date, a
     reversed range, a link that is not https or carries an address, no badge); BeautifulSoup re-reads every saved fiche and
     agrees; the open days take them with their hours, mode, link and type, only from a fiche still read
  Q5 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import tempfile
import time
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)

from redteam_audit8j import node  # noqa: E402

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
FICHES = ROOT / "data" / "fiches"
URL = "https://dossier.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod={}&typeBac=0&originePc=0"
COLS = ["cod_aff_form", "session", "rang", "taux", "texte", "qui", "sens", "annee"]


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, **over):
        self.js = over.get("js", (STATIC / "app.js").read_text())
        self.mod_src = over.get("mod", (PKG / "quotas.py").read_text())
        self.api = over.get("api", apitext.API.read_text())
        self.build = over.get("build", (PKG / "build.py").read_text())
        self.grilles = over.get("grilles", (PKG / "grilles.py").read_text())
        self.parse_src = over.get("parse", (ROOT / "scripts" / "fiche_parse.py").read_text())
        self.jpo = over.get("jpo", (PKG / "jpo.py").read_text())
        self.harvest_fp = over.get("harvest_fp", (ROOT / "scripts" / "harvest_fingerprint.sh").read_text())
        self.data_wf = over.get("data_wf", (ROOT.parent / ".github" / "workflows" / "suptracker-data.yml").read_text())

    def parser(self):
        m = types.ModuleType("fiche_parse_rt")
        m.__file__ = str(ROOT / "scripts" / "fiche_parse.py")
        sys.modules["fiche_parse_rt"] = m
        exec(compile(self.parse_src, m.__file__, "exec"), m.__dict__)  # noqa: S102
        return m

    def jpo_mod(self):
        m = types.ModuleType("suptracker.jpo_rt")
        m.__package__ = "suptracker"
        m.__file__ = str(PKG / "jpo.py")
        sys.modules["suptracker.jpo_rt"] = m
        exec(compile(self.jpo, m.__file__, "exec"), m.__dict__)  # noqa: S102
        return m

    def mod(self):
        m = types.ModuleType("suptracker.quotas_rt")
        m.__package__ = "suptracker"
        m.__file__ = str(PKG / "quotas.py")
        sys.modules["suptracker.quotas_rt"] = m
        exec(compile(self.mod_src, str(PKG / "quotas.py"), "exec"), m.__dict__)  # noqa: S102
        return m


def write(path: Path, cols, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)


def served(mod, src: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    mod.build(con, src)
    return con


@check("Q1 the module on hand-made files: read fiches only, the fiche's order, verbatim words, bad rates dropped, safe link")
def q1(c: Ctx):
    m, bad = c.mod(), []
    with tempfile.TemporaryDirectory() as d:
        src = Path(d)
        write(src / "etat.csv", ["cod_aff_form", "status", "lu_le", "url"], [
            ["1", "ok", "20261218", URL.format(1)], ["2", "sans_grille", "20261216", "http://evil.example/parcoursup.fr/x"],
            ["3", "absente", "20261218", URL.format(3)], ["4", "rejetee", "20261218", URL.format(4)]])
        write(src / "quotas.csv", COLS, [
            ["1", "2027", "2", "42", "Taux minimum de bacheliers professionnels pour cette formation de BTS en 2026",
             "bacheliers professionnels", "minimum", "2026"],
            ["1", "2027", "1", "15", "Taux minimum de lycéens boursiers fixé pour cette formation en 2026", "lycéens boursiers",
             "minimum", "2026"],
            ["1", "2027", "1", "99", "doublon du rang 1", "", "", ""],
            ["2", "2026", "1", "2.5", "de boursiers au minimum en 2026", "boursiers", "minimum", "2026"],
            ["2", "2026", "2", "140", "de quelque chose", "", "", ""],
            ["2", "2026", "3", "10", "   ", "", "", ""],
            ["3", "2027", "1", "20", "de boursiers au minimum en 2026", "boursiers", "minimum", "2026"],
            ["4", "2027", "1", "30", "Un texte neuf : <b>&</b>", "", "bizarre", ""]])
        con = served(m, src)
        a = m.for_formation(con, "1")
        if not a or [x["taux"] for x in a["lignes"]] != [15.0, 42.0]:
            bad.append(("order or duplicate", a and [x["taux"] for x in a["lignes"]]))
        elif a["lignes"][0]["texte"] != "Taux minimum de lycéens boursiers fixé pour cette formation en 2026":
            bad.append("words not verbatim")
        if not a or a["url"] != URL.format(1) or a["lu_le"] != "2026-12-18" or a["session"] != 2027:
            bad.append(("fiche fields", a and (a["url"], a["lu_le"], a["session"])))
        b = m.for_formation(con, "2")
        if not b or [x["taux"] for x in b["lignes"]] != [2.5] or b["url"] is not None:
            bad.append(("bad rates, empty words or an unsafe link kept", b))
        if m.for_formation(con, "3") is not None:
            bad.append("a fiche no longer read is served")
        e = m.for_formation(con, "4")
        if not e or e["lignes"][0]["texte"] != "Un texte neuf : <b>&</b>" or e["lignes"][0]["sens"] is not None:
            bad.append(("a new wording is not kept verbatim, or a strange direction kept", e))
        if m.for_formation(con, "9") is not None or m.for_formation(duckdb.connect(), "1") is not None:
            bad.append("a formation without lines, or a warehouse without the table, gives a card")
    return not bad, f"{len(bad)} problems {bad[:3]}"


@check("Q2 re-derivation on the real harvest: every line of a read fiche is served word for word, and nothing else")
def q2(c: Ctx):
    if not (FICHES / "quotas.csv").exists() or not (FICHES / "etat.csv").exists():
        return True, "no harvest here (skipped)"
    m = c.mod()
    read = {r["cod_aff_form"] for r in csv.DictReader((FICHES / "etat.csv").open(encoding="utf-8"))
            if r["status"] in ("ok", "sans_grille", "rejetee")}
    want = {}
    for r in csv.DictReader((FICHES / "quotas.csv").open(encoding="utf-8")):
        if r["cod_aff_form"] in read and r["texte"].strip() and 0 <= float(r["taux"]) <= 100:
            want.setdefault(r["cod_aff_form"], []).append((int(r["rang"]), float(r["taux"]), r["texte"].strip()))
    con = served(m, FICHES)
    got = {}
    for cod, rang, taux, texte in con.execute("SELECT cod_aff_form, rang, taux, texte FROM core.fiche_quota").fetchall():
        got.setdefault(cod, []).append((rang, taux, texte))
    bad = [k for k in set(want) | set(got) if sorted(want.get(k, [])) != sorted(got.get(k, []))]
    sample = sorted(want)[:: max(1, len(want) // 300)]
    for k in sample:
        f = m.for_formation(con, k)
        if not f or [(x["taux"], x["texte"]) for x in f["lignes"]] != [(t, x) for _, t, x in sorted(want[k])]:
            bad.append(("served", k))
    return not bad, f"{len(want)} formations, {sum(len(v) for v in want.values())} lines, {len(bad)} problems {bad[:3]}"


CARDS = {
    "y2026": {"session": 2026, "lu_le": "2026-12-16", "url": URL.format(2),
              "lignes": [{"taux": 9, "texte": "de boursiers au minimum en 2026", "qui": "boursiers", "sens": "minimum", "annee": 2026}]},
    "y2027": {"session": 2027, "lu_le": "2026-12-18", "url": URL.format(1), "lignes": [
        {"taux": 15, "texte": "Taux minimum de lycéens boursiers fixé pour cette formation en 2026", "qui": "lycéens boursiers"},
        {"taux": 42, "texte": "Taux minimum de bacheliers professionnels pour cette formation de BTS en 2026", "qui": "bacheliers professionnels"},
        {"taux": 20.5, "texte": "Taux minimum de bacheliers technologiques fixé pour cette formation en 2026", "qui": "bacheliers technologiques"}]},
    "hostile": {"session": 2027, "url": "https://evil.example/parcoursup.fr/x", "lignes": [
        {"taux": 30, "texte": "<img src=x onerror=alert(1)> de boursiers", "qui": None}]},
    "empty": {"session": 2027, "url": URL.format(5), "lignes": []},
    "outside": {"session": 2027, "url": URL.format(6), "lignes": [{"taux": 140, "texte": "de boursiers", "qui": "boursiers"}]},
    "none": None,
}


def cards(js: str, serie):
    pre = """const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const fmt = (v, d = 0) => new Intl.NumberFormat("fr-FR", { maximumFractionDigits: d }).format(Number(v));
const frDate = (s) => s.split("-").reverse().join("/");
const isReo = (p) => !!(p && p.reo);
const PROFILE = """ + (f'{{"serie": "{serie}", "mention": "ab"}}' if serie else "null") + """;
const store = { get: (k, d) => (k === "profile" ? PROFILE : d) };
const C = """ + __import__("json").dumps(CARDS) + ";"
    return node(js, ["QUOTA_BAC", "quotaLine", "quotasCard"],
                "Object.fromEntries(Object.entries(C).map(([k, q]) => [k, quotasCard(q)]))", pre)


@check("Q3 the card in Node: both layouts, decimals, escaping, the student's own bac marked, safe link, nothing without a line")
def q3(c: Ctx):
    bad = []
    g = cards(c.js, "bg")
    if "<strong>9 %</strong> de boursiers au minimum en 2026" not in g["y2026"]:
        bad.append("the 2026 layout (the rate before the words)")
    if "Taux minimum de lycéens boursiers fixé pour cette formation en 2026 : <strong>15 %</strong>" not in g["y2027"]:
        bad.append("the 2027 layout (the words, a colon, the rate)")
    if "<strong>20,5 %</strong>" not in g["y2027"]:
        bad.append("a decimal rate is not printed as published")
    for k in ("y2026", "y2027"):
        if "La fiche fait foi" not in g[k] or "Places réservées" not in g[k] or 'href="' + URL.format(1 if k == "y2027" else 2).replace("&", "&amp;") + '"' not in g[k]:
            bad.append(("title, link or « fait foi »", k))
    if "qt-mine" in g["y2027"] or "votre bac" in g["y2027"]:
        bad.append("a bac général marks a line")
    if "<img" in g["hostile"] or "&lt;img" not in g["hostile"] or "evil.example" in g["hostile"]:
        bad.append("not escaped, or an outside link")
    for k in ("empty", "outside", "none"):
        if g[k]:
            bad.append(("a card without a valid line", k))
    for serie, word in (("bp", "professionnels"), ("bt", "technologiques")):
        h = cards(c.js, serie)["y2027"]
        mine = re.findall(r'<li class="qt-mine">(.*?)</li>', h)
        if len(mine) != 1 or word not in mine[0] or "votre bac" not in mine[0]:
            bad.append(("the student's own line", serie, len(mine)))
    if cards(c.js, None)["y2027"].count("qt-mine"):
        bad.append("a line is marked without a profile")
    return not bad, f"{len(CARDS)} cards, {len(bad)} problems {bad[:3]}"


@check("Q4 wiring: build, API, and the formation page prints the card before the generic sentence")
def q4(c: Ctx):
    bad = []
    if not re.search(r"^\s+quotas\.build\(con\)", c.build, re.M):
        bad.append("the build does not load the table")
    if '"quotas": QU.for_formation(' not in c.api:
        bad.append("the API does not serve the lines")
    if "${quotasCard(d.quotas) || placesPrioFiche(r)}" not in c.js:
        bad.append("the formation page does not print the card (or loses the generic sentence)")
    # a fiche refresh that changes only the rates must rebuild AND publish the warehouse (Codex, PR 261)
    if "data/fiches/quotas.csv" not in c.harvest_fp:
        bad.append("the harvest fingerprint ignores the quotas: no rebuild when only the rates change")
    m = re.search(r"fp=\$\( \{(.*?)\} \| sha256sum", c.data_wf, re.S)
    fp = m.group(1) if m else ""
    if "data/fiches/quotas.csv" not in fp:
        bad.append("the publication fingerprint ignores the quotas: a rebuild may not be published")
    return not bad, f"{len(bad)} problems {bad}"


@check("Q6 the sort: four orders, default first and unchanged, figures first always, the rate is official not the chances")
def q6(c: Ctx):
    bad, js = [], c.js
    m = re.search(r"const CARTE_TRIS = (\[.*?\]);", js)
    if not m or [k for k, _ in __import__("json").loads(m.group(1))] != ["pertinence", "distance", "taux", "nom", "voeux", "solides"] \
            or 'CARTE_TRIS.filter(([k]) => k !== "solides" || carteUI.tri === k).map(' not in js:      # sprint 13.1: the sixth is the button's of Mes vœux, never offered cold
        bad.append("the five orders, and the one Mes vœux sets")
    if 'tri: "pertinence" }' not in js:
        bad.append("the default is not « Pertinence »")
    o = node(js, ["carteOrdreTxt"], '{t: carteOrdreTxt("taux", {}), d: carteOrdreTxt("distance", {}), n: carteOrdreTxt("nom", {}), p: carteOrdreTxt("pertinence", {})}')
    if "officiel" not in o["t"] or "pas vos chances" not in o["t"]:
        bad.append("the rate order does not say official, not the chances")
    if "jamais par chances" not in o["p"] or not all(x.startswith("Liste : les formations avec des chiffres publiés d'abord") for x in o.values()):
        bad.append("figures first not said, or the default sentence changed")
    blk = js[js.find('if (tri !== "pertinence") {'): js.find("    const ordre = document.getElementById(\"cs-ordre\")")]
    if "listed.sort((a, b) => (a.stats === false) - (b.stats === false) || key(a, b)" not in blk:
        bad.append("figures first is not the first key of a chosen order")
    if 'let tri = carteUI.tri === "distance" && !ref ? "pertinence" : carteUI.tri;' not in js:
        bad.append("a distance without a point")
    if "carteUI.page = 0; carteUI.dit = true; draw(); };" not in js:      # a fetching redraw: the new first page's profile figures are requested (Codex)
        bad.append("a sort change does not fetch the figures of the newly shown cards")
    if 'carteUI.tri = CARTE_TRIS.some(([k]) => k === triEl.value) ? triEl.value : "pertinence";' not in js:
        bad.append("an unknown value is not refused")
    if re.search(r"store\.set\([^)]*carteUI\.tri|store\.set\(\"carteTri", js) or "carteFiltres2\", { ...F, tri" in js:
        bad.append("the order is stored")
    if '<details class="cs-howto small muted"><summary>Comment chercher</summary>' not in js:
        bad.append("the help")
    if 'ordre.textContent = carteOrdreTxt(tri, F);' not in js:
        bad.append("the sentence does not follow the order chosen")
    return not bad, f"{len(bad)} problems {bad}"


@check("Q7 an old grid is said: the fiche of an older campaign than the newest read, with its link; nothing otherwise")
def q7(c: Ctx):
    bad = []
    if 'ouverte = con.execute("SELECT max(session) FROM core.fiche_grille").fetchone()[0]' not in c.grilles \
            or '"campagne_ouverte": ouverte' not in c.grilles:
        bad.append("the server does not serve the newest campaign read")
    cases = {"old": {"session": 2026, "campagne_ouverte": 2027, "url": URL.format(1)}, "new": {"session": 2027, "campagne_ouverte": 2027},
             "none": {"session": 2026, "campagne_ouverte": None}, "bad": {"session": "2026", "campagne_ouverte": 2027},
             "hostile": {"session": 2026, "campagne_ouverte": 2027, "url": '"><img src=x>'}}
    pre = 'const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");\nconst C = ' + __import__("json").dumps(cases) + ";"
    o = node(c.js, ["grilleAncienne"], "Object.fromEntries(Object.entries(C).map(([k, g]) => [k, grilleAncienne(g)]))", pre)
    if "fiche 2026" not in o["old"] or "fiche 2027" not in o["old"] or "pas encore été relue" not in o["old"] or 'href="' + URL.format(1).replace("&", "&amp;") + '"' not in o["old"]:
        bad.append(("the old grid's sentence", o["old"][:120]))
    if o["new"] or o["none"] or o["bad"]:
        bad.append("said on a current grid or bad values")
    if "<img" in o["hostile"]:
        bad.append("not escaped")
    for card in ("grilleCard", "juryMerged"):   # the merged jury card shows the grid too (Codex, PR 261)
        if "    ${grilleAncienne(g)}" not in top_of(c.js, card):
            bad.append((card, "does not say it"))
    return not bad, f"{len(bad)} problems {bad}"


def acc(n, typ, badge, lis=(), lien=None):
    li = "".join(f'<li class="fr-mb-1w"> <span class="fr-icon" aria-hidden="true"> </span> {x} </li>' for x in lis)
    a = f'<div class="fr-mb-1w"> <a id="lien-site-porte-ouverte-{n}" class="fr-link" href="{lien}" target="_blank">En savoir plus</a> </div>' if lien else ""
    b = f'<span id="badge-porte-ouverte-{n}" class="fr-badge fr-badge--sm">{badge}</span>' if badge else ""
    return (f'<section id="porte-ouverte-{n}" class="fr-accordion"><h4 class="fr-accordion__title"><button type="button" '
            f'class="fr-accordion__btn" aria-controls="accordion-porte-ouverte-{n}">{typ}{b}</button></h4>'
            f'<div class="fr-collapse" id="accordion-porte-ouverte-{n}"><ul class="list-unstyled">{li}</ul>{a}</div></section>')


def bs_events(page: str) -> list[dict]:
    """An independent reading of the « À savoir » accordions with BeautifulSoup."""
    from bs4 import BeautifulSoup
    from datetime import date as D
    out = []
    for sec in BeautifulSoup(page, "html.parser").select("section.fr-accordion"):
        if not re.fullmatch(r"porte-ouverte-\d+", sec.get("id") or ""):
            continue
        btn, badge = sec.find("button"), sec.select_one('span[id^="badge-porte-ouverte-"]')
        if not btn or not badge:
            continue
        typ = " ".join("".join(x for x in btn.find_all(string=True, recursive=False)).split())
        days = re.findall(r"(\d{2})/(\d{2})/(\d{4})", badge.get_text())
        try:
            ds = [D(int(y), int(m), int(d)).isoformat() for d, m, y in days]
        except ValueError:
            continue
        if not typ or not ds or len(ds) > 2 or (len(ds) == 2 and ds[1] < ds[0]):
            continue
        lis = [" ".join(li.get_text().split()) for li in sec.select("li.fr-mb-1w")]
        h = next((re.fullmatch(r"de (\d{2}):(\d{2}) à (\d{2}):(\d{2})", x) for x in lis if re.fullmatch(r"de \d{2}:\d{2} à \d{2}:\d{2}", x)), None)
        a = sec.select_one('a[id^="lien-site-porte-ouverte-"]')
        href = (a.get("href") or "").strip() if a else ""
        out.append({"type": typ, "debut": ds[0], "fin": ds[1] if len(ds) == 2 and ds[1] != ds[0] else None,
                    "heures": f"{int(h[1])}h{h[2]} à {int(h[3])}h{h[4]}" if h else None,
                    "mode": "virtuel" if "En Virtuel" in lis else "presentiel" if "En Présentiel" in lis else None,
                    "lien": href if href.startswith("https://") and "@" not in href and "mailto:" not in href.lower() and not re.search(r"\s", href) else None})
    return out


@check("Q8 the « À savoir » events: hand-made accordions, BeautifulSoup agrees on every saved fiche, open days take them whole")
def q8(c: Ctx):
    F, J, bad = c.parser(), c.jpo_mod(), []
    page = "<html>" + "".join([
        acc(1, "Journée Portes Ouvertes", "samedi 27/02/2027", ["<span>de 10:00 à 17:00</span>", "En Présentiel"], "https://www.univ.fr/jpo"),
        acc(2, "Salons ou Forum", "du vendredi 22/01/2027 au dimanche 24/01/2027", ["de 09:30 à 18:00", "En Présentiel"]),
        acc(3, "Webinaire / Visio-conférence", "mercredi 13/01/2027", ["de 18:00 à 19:00", "En Virtuel"], "javascript:alert(1)"),
        acc(4, "Journée d'immersion", "jeudi 31/02/2027", ["de 08:00 à 12:00"]),
        acc(5, "Journée Portes Ouvertes", "du samedi 06/02/2027 au vendredi 05/02/2027", []),
        acc(6, "Journée Portes Ouvertes", None, []),
        acc(7, "Journée d'immersion", "lundi 01/02/2027", ["En Présentiel"], "https://x.fr/?c=jean@x.fr"),
    ]) + "</html>"
    got = F.evenements(page)
    want = [{"type": "Journée Portes Ouvertes", "debut": "2027-02-27", "fin": None, "heures": "10h00 à 17h00", "mode": "presentiel", "lien": "https://www.univ.fr/jpo"},
            {"type": "Salons ou Forum", "debut": "2027-01-22", "fin": "2027-01-24", "heures": "9h30 à 18h00", "mode": "presentiel", "lien": None},
            {"type": "Webinaire / Visio-conférence", "debut": "2027-01-13", "fin": None, "heures": "18h00 à 19h00", "mode": "virtuel", "lien": None},
            {"type": "Journée d'immersion", "debut": "2027-02-01", "fin": None, "heures": None, "mode": "presentiel", "lien": None}]
    if got != want:
        bad.append(("hand-made", [g for g in got if g not in want][:2], [w for w in want if w not in got][:2]))
    if bs_events(page) != want:
        bad.append("the independent reader disagrees with the hand-made truth")
    n = 0
    for p in sorted((FICHES / "echantillon").glob("*.html")):
        pg = p.read_text(encoding="utf-8")
        a, b = F.evenements(pg), bs_events(pg)
        n += len(a)
        if a != b:
            bad.append(("saved fiche", p.name))
    if "evenements(page)" not in c.parse_src or not re.search(r"^VERSION = (\d+)", c.parse_src, re.M) or int(re.search(r"^VERSION = (\d+)", c.parse_src, re.M).group(1)) < 9:
        bad.append("the reader is not wired, or its version did not move")
    with tempfile.TemporaryDirectory() as d:
        src = Path(d)
        import json as _j
        write(src / "etat.csv", ["cod_aff_form", "status", "lu_le", "session"], [["1", "sans_grille", "20261219101010", "2027"], ["2", "absente", "20261219101010", "2027"], ["3", "ok", "20261219101010", "2027"]])
        write(src / "identite.csv", ["cod_aff_form", "session", "evenements"], [["1", "2027", _j.dumps(want)], ["2", "2027", _j.dumps(want)], ["3", "2026", _j.dumps(want)]])
        aud: list = []
        ev = J.fiche_events(src, aud)
        keys = sorted((e["uai"], e["debut"].isoformat()) for e in ev)
        if keys != [("formation:1", "2027-02-27")]:
            bad.append(("only the open days of fiches still read at their session (no webinar, immersion or off-site fair: Codex)", keys))
        x = ev[0] if len(ev) == 1 else None
        if not x or x["remarque"] is not None or x["heures"] != "10h00 à 17h00" or x["ref_url"] != "https://www.univ.fr/jpo" or x["virtuel"]:
            bad.append(("an open day", x))
        on = [dict(want[0], mode="virtuel", debut="2027-03-06", fin="2027-03-07")]
        write(src / "identite.csv", ["cod_aff_form", "session", "evenements"], [["1", "2027", _j.dumps(on)]])
        z = J.fiche_events(src, [])
        if len(z) != 1 or not z[0]["virtuel"] or str(z[0]["fin"]) != "2027-03-07":
            bad.append(("an online open day keeps its mode and last day", z))
    blk = c.jpo[c.jpo.index('            if source == "fiche":'): c.jpo.index('            elif source == "onisep":')]
    if not all(k in blk for k in ('e["heures"] = e["heures"] or heures', 'e["virtuel"] = e["virtuel"] or bool(virtuel)', 'e["voir"] = e.get("voir") or https(ref_url)', 'e["remarque"] = e["remarque"] or remarque')):
        bad.append("the served open day drops the fiche's hours, mode, link or type")
    return not bad, f"{n} events on the saved fiches, {len(bad)} problems {bad[:3]}"


@check("Q9 the served open days: a fiche's details survive the same-day merge; the fiche gives its open days only, never a webinar, immersion or fair (Codex)")
def q9(c: Ctx):
    import duckdb
    from datetime import date as _d
    J, bad = c.jpo_mod(), []
    today = _d(2026, 12, 19)

    def served(rows, uais=("U1", "formation:9")):
        con = duckdb.connect()
        con.execute("CREATE SCHEMA core")
        con.execute("""CREATE TABLE core.jpo_date (uai VARCHAR, debut DATE, fin DATE, heures VARCHAR, remarque VARCHAR,
                       virtuel BOOLEAN, ref_url VARCHAR, source VARCHAR, as_of VARCHAR, latest BOOLEAN)""")
        con.executemany("INSERT INTO core.jpo_date VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
        con.execute("CREATE TABLE core.jpo_etab (uai VARCHAR, nom VARCHAR, onisep_url VARCHAR, modif VARCHAR, kind VARCHAR, univ_uai VARCHAR, univ_nom VARCHAR)")
        con.execute("CREATE TABLE core.jpo_site (uai VARCHAR, url VARCHAR, status VARCHAR, checked VARCHAR)")
        out = J.for_uais(con, list(uais), today) or {"dates": []}
        return out["dates"]

    def one(L, u, d):
        m = [x for x in L if x["uai"] == u and x["date"] == d]
        return m[0] if m else None

    jan = _d(2027, 1, 30)
    # 1. Onisep lists the establishment's day; the fiche gives the same day with hours, a link and a last day
    got = served([["U1", jan, None, None, None, False, None, "onisep", "20261201", True],
                  ["formation:9", jan, _d(2027, 1, 31), "9h00 à 16h00", None, True, "https://www.univ.fr/jpo", "fiche", "20261219", True]])
    e = one(got, "U1", "2027-01-30")
    if one(got, "formation:9", "2027-01-30"):
        bad.append("the same day is listed twice")
    if not e or e["heures"] != "9h00 à 16h00" or e["fin"] != "2027-01-31" or e.get("voir") != "https://www.univ.fr/jpo" or not e["fiche"] or not e["virtuel"]:
        bad.append(("the fiche's hours, last day, link or mode are lost on the merged day", e))
    # 2. a fiche open day keeps the establishment's site-only dates out
    feb = _d(2027, 2, 6)
    site = ["U1", feb, None, None, None, False, "https://www.univ.fr/jpo", "site", "20261201", True]
    got = served([site, ["formation:9", jan, None, None, None, False, None, "fiche", "20261219", True]])
    if one(got, "U1", "2027-02-06"):
        bad.append("a fiche open day no longer keeps a site-only date out")
    # 3. the saved fiche code_8988 (a morning webinar and an afternoon open day on 30 January): the open day alone, its hours
    F = c.parser()
    evs = F.evenements((FICHES / "echantillon" / "code_8988.html").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as d:
        import json as _j
        write(Path(d) / "etat.csv", ["cod_aff_form", "status", "lu_le", "session"], [["9", "ok", "20261219101010", "2027"]])
        write(Path(d) / "identite.csv", ["cod_aff_form", "session", "evenements"], [["9", "2027", _j.dumps(evs)]])
        fe = J.fiche_events(Path(d), [])
    if [(str(x["debut"]), x["heures"]) for x in fe] != [("2027-01-30", "13h30 à 17h30")]:
        bad.append(("code_8988: the open day alone, with its own hours", [(str(x["debut"]), x["heures"]) for x in fe]))
    # 4. a fiche-only day of an overseas formation keeps the establishment's time zone (9:00 in La Réunion is 5:00Z; Codex)
    got = served([["formation:9", jan, None, "9h00 à 12h00", None, False, None, "fiche", "20261219", True]], ("9740001A", "formation:9"))
    e = one(got, "formation:9", "2027-01-30")
    if not e or e.get("tz") != "Indian/Reunion" or J.ics_tz(e) != "Indian/Reunion" or J.ics_utc("2027-01-30", "090000", J.ics_tz(e)) != "20270130T050000Z":
        bad.append(("an overseas fiche-only day is put in Paris time", e and e.get("tz")))
    if J.ics_tz({"uai": "9740001A", "tz": "Mars/Olympus"}) != "Indian/Reunion":
        bad.append("a time zone outside the closed list is trusted")
    if '"tz": e.get("tz"),' not in c.jpo or "(Object.values(PO_TZ).includes(x.tz) && x.tz) || PO_TZ[" not in c.js:
        bad.append("the agenda or the page's calendar export drops the time zone")
    if any(k.startswith("_") for e in got for k in e):
        bad.append("an internal flag is served")
    return not bad, f"{len(bad)} problems {bad[:3]}"


def top_of(js, name):
    i = js.index(f"function {name}(")
    return js[i: js.index("\n}\n", i)]


def mutants(c: Ctx):
    js, mo = c.js, c.mod_src

    def m(text, a, b):
        assert text.count(a) == 1, (a[:70], text.count(a))
        return text.replace(a, b)
    yield "Q1", "any fiche", {"mod": m(mo, 'if not c or e.get("status") not in ("ok", "sans_grille", "rejetee"):', "if not c:")}
    yield "Q1", "any rate", {"mod": m(mo, "if not texte or not (0 <= taux <= 100):", "if not texte:")}
    yield "Q1", "no order", {"mod": m(mo, "WHERE cod_aff_form = ? ORDER BY rang", "WHERE cod_aff_form = ? ORDER BY taux DESC")}
    yield "Q1", "duplicates", {"mod": m(mo, "        if (c, rang) in seen:\n            continue\n", "")}
    yield "Q1", "any link", {"mod": m(mo, '"url": url if url.startswith("https://") and "parcoursup.fr/" in url.split("?")[0] else None,', '"url": url,')}
    yield "Q1", "words trimmed", {"mod": m(mo, 'texte = (r.get("texte") or "").strip()', 'texte = (r.get("texte") or "").strip()[:40]')}
    yield "Q2", "first line only", {"mod": m(mo, 'for _, _, _, t, x, q, se, a in rs]}', 'for _, _, _, t, x, q, se, a in rs[:1]]}')}
    yield "Q3", "one layout", {"js": m(js, 'const body = /^de\\s/i.test(l.texte || "") ? `${t} ${words}` : `${words} : ${t}`;', "const body = `${t} ${words}`;")}
    yield "Q3", "rounded", {"js": m(js, "const t = `<strong>${esc(fmt(l.taux, 1))} %</strong>`", "const t = `<strong>${esc(fmt(l.taux, 0))} %</strong>`")}
    yield "Q3", "not escaped", {"js": m(js, "words = esc(l.texte || \"\");", "words = l.texte || \"\";")}
    yield "Q3", "every line mine", {"js": m(js, "quotaLine(l, !!(re && re.test(l.qui || l.texte)))", "quotaLine(l, !!re)")}
    yield "Q3", "any link", {"js": m(js, "const url = q.url && /^https:\\/\\/[a-z.]*parcoursup\\.fr\\//.test(q.url) ? q.url : null;", "const url = q.url;")}
    yield "Q3", "out of range", {"js": m(js, 'l.taux >= 0 && l.taux <= 100 && l.texte);', 'l.texte);')}
    yield "Q3", "no source", {"js": m(js, "La fiche fait foi.${url ?", "${url ?")}
    yield "Q4", "card dropped", {"js": m(js, "${quotasCard(d.quotas) || placesPrioFiche(r)}", "${placesPrioFiche(r)}")}
    yield "Q6", "no disclaimer", {"js": m(js, " Ce taux n'est pas vos chances d'admission.`;", "`;")}
    yield "Q6", "default by rate", {"js": m(js, 'tri: "pertinence" }', 'tri: "taux" }')}
    yield "Q6", "figures not first", {"js": m(js, "listed.sort((a, b) => (a.stats === false) - (b.stats === false) || key(a, b)", "listed.sort((a, b) => key(a, b)")}
    yield "Q6", "any value", {"js": m(js, 'carteUI.tri = CARTE_TRIS.some(([k]) => k === triEl.value) ? triEl.value : "pertinence";', "carteUI.tri = triEl.value;")}
    yield "Q6", "distance from nowhere", {"js": m(js, 'let tri = carteUI.tri === "distance" && !ref ? "pertinence" : carteUI.tri;', "const tri = carteUI.tri;")}
    yield "Q6", "stored", {"js": m(js, 'triEl.value : "pertinence"; carteUI.page = 0;', 'triEl.value : "pertinence"; store.set("carteTri", carteUI.tri); carteUI.page = 0;')}
    yield "Q6", "help dropped", {"js": m(js, '<details class="cs-howto small muted"><summary>Comment chercher</summary>', '<details class="cs-x small"><summary>Aide</summary>')}
    yield "Q7", "always", {"js": m(js, "g.session < g.campagne_ouverte", "g.session <= g.campagne_ouverte")}
    yield "Q7", "not said", {"js": m(js, "    ${grilleAncienne(g)}\n    ${P.info}", "    ${P.info}")}
    yield "Q7", "not served", {"grilles": c.grilles.replace('"campagne_ouverte": ouverte', '"campagne_ouverte": None')}
    yield "Q7", "unescaped", {"js": m(js, '<a href="${esc(g.url)}" target="_blank" rel="noopener">la fiche Parcoursup ↗</a>` : "la fiche Parcoursup"}.</p>` : "";', '<a href="${g.url}" target="_blank" rel="noopener">la fiche Parcoursup ↗</a>` : "la fiche Parcoursup"}.</p>` : "";')}
    ps, jp = c.parse_src, c.jpo
    yield "Q8", "no range", {"parse": m(ps, "fin = _evt_day(*d.group(4, 5, 6)) if d.group(4) else None", "fin = None")}
    yield "Q8", "any link", {"parse": m(ps, 'if lien and (not lien.startswith("https://") or', 'if lien and (False or')}
    yield "Q8", "address link", {"parse": m(ps, ' or "@" in lien or "mailto:" in lien.lower()', "")}
    yield "Q8", "bad date kept", {"parse": m(ps, "        return date(int(y), int(m), int(d)).isoformat()\n    except ValueError:\n        return None", "        return f\"{y}-{m}-{d}\"\n    except ValueError:\n        return None")}
    yield "Q8", "reversed range", {"parse": m(ps, " or (d.group(4) and (not fin or fin < debut))", "")}
    yield "Q8", "no mode", {"parse": m(ps, 'mode = "virtuel" if "en virtuel" in low else', 'mode = None if "en virtuel" in low else')}
    yield "Q8", "raw hours", {"parse": m(ps, 'heures = f"{int(h.group(1))}h{h.group(2)} à {int(h.group(3))}h{h.group(4)}" if h else None', "heures = h.group(0) if h else None")}
    yield "Q8", "not wired", {"parse": m(ps, '    out["evenements"] = evenements(page)         # version 9: the « À savoir » events, grid or not\n', "")}
    yield "Q8", "any fiche", {"jpo": m(jp, 'if r.get("status") in ("ok", "sans_grille", "rejetee") and len(r.get("lu_le") or "") >= 8:', 'if len(r.get("lu_le") or "") >= 8:')}
    yield "Q8", "any event", {"jpo": m(jp, "                if not EVT_JPO.match(typ):\n                    continue\n", "")}
    yield "Q9", "site dates kept", {"jpo": m(jp, 'own_fiche = any(e["fiche"] for e in cur.values())', "own_fiche = False")}
    yield "Q8", "hours dropped", {"jpo": m(jp, '                e["heures"] = e["heures"] or heures\n                e["remarque"] = e["remarque"] or remarque\n                e["virtuel"] = e["virtuel"] or bool(virtuel)\n                e["voir"] = e.get("voir") or https(ref_url)\n            elif', "            elif")}
    yield "Q9", "fiche day in Paris time", {"jpo": m(jp, '        if tz:\n            e["tz"] = tz', '        if tz and not e["uai"].startswith("formation:"):\n            e["tz"] = tz')}
    yield "Q9", "any zone trusted", {"jpo": m(jp, 'return x["tz"] if x.get("tz") in ICS_TZ.values() else', 'return x["tz"] if x.get("tz") else')}
    yield "Q9", "agenda drops the zone", {"jpo": m(jp, '\n                                        "tz": e.get("tz"),', "")}
    yield "Q9", "page drops the zone", {"js": m(js, "(Object.values(PO_TZ).includes(x.tz) && x.tz) || PO_TZ[", "PO_TZ[")}
    yield "Q6", "no figures after a sort", {"js": m(js, 'carteUI.page = 0; carteUI.dit = true; draw(); };', 'carteUI.page = 0; carteUI.dit = true; draw(false); };')}
    yield "Q9", "details lost", {"jpo": m(jp, '            fill_details(e, f)\n', "")}
    yield "Q10", "calendar keeps the first copy", {"jpo": m(jp, '            fill_details(x["e"], e)\n', "")}
    yield "Q10", "calendar edits the list", {"jpo": m(jp, '{"e": dict(e), "nom"', '{"e": e, "nom"')}
    yield "Q10", "agenda keeps the first copy", {"jpo": m(jp, '            fill_details(x, e)\n            x["formations"]', '            x["formations"]')}
    yield "Q10", "page keeps the first copy", {"js": m(js, "      jpoFill(ev.get(k).e, e);\n", "")}
    yield "Q10", "insecure link filled", {"jpo": m(jp, 'dst[k] = https(src[k]) if k == "voir" else src[k]', "dst[k] = src[k]")}
    yield "Q9", "mode lost", {"jpo": m(jp, '            e["virtuel"] = e["virtuel"] or f["virtuel"]\n', "")}
    yield "Q7", "merged card silent", {"js": m(js, "    ${grilleAncienne(g)}\n    ${G.info}${crit}", "    ${G.info}${crit}")}
    yield "Q4", "harvest fingerprint", {"harvest_fp": c.harvest_fp.replace(" data/fiches/quotas.csv", "")}
    yield "Q4", "publication fingerprint", {"data_wf": c.data_wf.replace(" data/fiches/quotas.csv", "")}
    yield "Q4", "not served", {"api": c.api.replace('"quotas": QU.for_formation(', '"quotas_x": QU.for_formation(')}


@check("Q10 one open day for two formations keeps the details either formation carries, whatever their order: list calendar, page list, agenda (Codex)")
def q10(c: Ctx):
    import copy
    J, bad = c.jpo_mod(), []
    bare = {"uai": "U1", "date": "2027-01-23", "fin": None, "heures": None, "remarque": None, "voir": None, "virtuel": False,
            "source": "onisep", "nom": "IUT Exemple"}
    rich = {**bare, "heures": "9h00 à 17h00", "voir": "https://www.example.fr/jpo", "remarque": "inscription conseillée"}
    f1 = {"cod_aff_form": "1", "formation": "BUT A", "etablissement": "IUT Exemple", "jpo": {"dates": [bare]}}
    f2 = {"cod_aff_form": "2", "formation": "BUT B", "etablissement": "IUT Exemple", "jpo": {"dates": [rich]}}
    for order in ((f1, f2), (f2, f1)):
        lst = {"aujourdhui": "2026-12-20", "formations": copy.deepcopy(list(order)), "concours": {}}
        before = copy.deepcopy(lst)
        txt = J.ics_list(lst).replace("\r\n ", "")
        for want in ("9h00", "example.fr/jpo", "inscription"):
            if want not in txt:
                bad.append(("calendar loses", want, [f["cod_aff_form"] for f in order]))
        if lst != before:
            bad.append(("calendar edits the list it reads", [f["cod_aff_form"] for f in order]))
        evs = node(c.js, ["jpoFill", "jpoListeEvents"], "jpoListeEvents(L, '2026-12-20')", pre=f"const L = {{formations: {json.dumps(list(order))}}};")
        if len(evs) != 1 or evs[0]["e"].get("heures") != "9h00 à 17h00" or evs[0]["e"].get("voir") != rich["voir"]:
            bad.append(("page list loses", [f["cod_aff_form"] for f in order], evs[:1]))
    # the agenda groups the same way: the grouped event takes the details the first formation lacked
    body = c.jpo.split("def agenda(", 1)[1].split("\ndef ", 1)[0]
    if not re.search(r"x = events\.setdefault\(key, \{.*?\}\)\n\s+fill_details\(x, e\)", body, re.S):
        bad.append(("agenda keeps the first formation's copy only",))
    got = J.fill_details({"heures": None, "voir": None}, {"heures": "10h", "voir": "http://insecure.example/"})
    if got != {"heures": "10h", "voir": None}:
        bad.append(("fill_details", got))
    return not bad, f"problems {bad[:3]}"


@check("Q5 mutation test: every seeded bug is caught by the check it targets")
def q5(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, n = [], 0
    for chk, label, over in mutants(c):
        n += 1
        mc = Ctx(js=over.get("js", c.js), mod=over.get("mod", c.mod_src), api=over.get("api", c.api), build=over.get("build", c.build),
                 grilles=over.get("grilles", c.grilles), parse=over.get("parse", c.parse_src), jpo=over.get("jpo", c.jpo),
                 harvest_fp=over.get("harvest_fp", c.harvest_fp), data_wf=over.get("data_wf", c.data_wf))
        try:
            ok, _ = by[chk](mc)
        except Exception:  # noqa: BLE001  (a crash is a catch)
            ok = False
        if ok:
            missed.append((chk, label))
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(checks: set | None = None) -> list[dict]:
    c = Ctx()
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"error {type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t0, 1)})
        print(f"{'PASS' if ok else 'FAIL'} {fn.check_name} — {detail} ({out[-1]['s']} s)", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks")
    ap.add_argument("--real", action="store_true", help="the real harvest is read by Q2 whenever it is present")
    a = ap.parse_args()
    res = run(set(a.checks.split(",")) if a.checks else None)
    sys.exit(0 if all(r["ok"] for r in res) else 1)
