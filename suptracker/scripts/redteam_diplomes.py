"""Red team of the page per diploma (owner, 2026-12-05): « Licence Économie et gestion », every formation side by side.

    python scripts/redteam_diplomes.py [--db PATH] [--real] [--checks DP1,DP2] [--browser]

  DP1 coverage, re-derived: every formation of the latest SIES campaign that the search page's own answer
      (`carte.formations`, per type) lists with SIES figures is on EXACTLY the page(s) of its mention group(s): one, two for a
      double licence (groupe + groupe2); no apprenticeship-only offer, no older campaign; every page's counts re-derived
      (formations, académies, places summed over the published ones, selective and paid counts, median of the official rates);
      the index counts each formation once per type (a double licence is on two pages)
  DP2 figures as published: each row's official access rate, places and admits = core.formation_year of the latest campaign
      (a fresh SQL read), paid = the contracts of planb.PAID_CONTRACTS; the printed cells = an independent French formatter
  DP3 order and addresses: rows ordered by académie, town, establishment, code (an independent accent-free key), never by a
      figure; every slug matches [a-z0-9-], unique per type, round-trips to its page; two labels with one slug are told apart
      (« -2 »); hostile slugs (../, <a>, upper case, too long, empty) = no page; sitemap = /diplomes + every page of >= 2
      formations, a page of one formation is noindex
  DP4 the rendering: one h1 = the page's name, the caveat (« pas des chances d'admission »), « chance » only denied, no
      « doublette »; a stacked table (stack-head, EVERY row cell labelled), académie heads in order, each once, the access rate
      labelled « officiel », the median « calcul SupCompass »; « privé payant » badges = the paid count; same-words rows carry
      their n° Parcoursup; a crafted page with hostile labels is escaped everywhere (body, title, description, JSON-LD)
  DP5 served: /diplome/<type>/<group> GET 200 and HEAD 200 without a body, canonical, ItemList JSON-LD whose items are the rows,
      PAGE cache; an unknown page = 404 never cached; /diplomes lists every page; /api/diplome/… = the page's own article (one
      rendering); /api/formation carries the formation's page(s); the router (Node: pathRoute) opens /diplome/a/b and /diplomes
      and nothing else; « diplome » in analytics.ROUTES and TAB_OF
  DP6 « Voir sur la carte et filtrer »: the link is the search page's shared-search address with exactly this type and this
      mention group (decoded independently), a group the search page's mention filter offers (carte.facets)
  DP7 twins: ACAD_LABEL, PAID_TXT, PAID_HELP = app.js; acad_de = app.js acadDe (Node) on every académie; « Dans la même
      discipline » lists licence / L.AS / double licence pages of the same discipline only (DL_DISCIPLINE spelling), never itself
  DP8 mutation test: every seeded bug in DP1-DP7 is caught by the check it targets (a mutant whose case the warehouse lacks,
      e.g. double licences in the synthetic fixture, is said « n/a »)
  DP9 (--browser): light, dark and phone: one h1, no horizontal scroll, 0 JS errors; the formation page's « … partout en France »
      opens the page inside the app; « Voir sur la carte » opens the search page with the page's formations (paid ones shown
      with their badge since 2026-12-18), its count = the page's formations, and the search names the page in its line (« … côte à côte », link)
  DP10 the search page's line (owner, 2026-12-05, instead of a « Diplômes » tab): app.js diplomeOfRows / diplomeOfWords /
      diplomeHint run in Node against an independent Python oracle: rows = the intersection of the (type, group) keys of the
      formations with figures (offers never decide, a double licence carries two), exactly one or nothing; typed words = the page
      whose group's words were all typed and whose words cover every typed word, fewest untyped words, a tie = none; on real data
      every page's own rows and every type's rows, and a query built from every page; the line's sentences from the counts only
      (paid ones, criteria, other diplomas), escaped, no chance, no percent; /api/diplomes `pages` = the pages of >= 2
      formations, keyed by the layer's labels; the search page carries the box and the « Parcourir la liste des diplômes » link
  DP11 accents on capitals (display only): every page's printed name re-derived by an independent count of the campaign's words
      (a capital takes the accent its lowercase word carries more often than not); only accents change (folded names equal,
      lowercase letters untouched), the key, slug and map link keep the published label; h1, index and formation-page links
      print the accented name
  DP12 a formation's links stored at build = those of the catalogue, for every formation; read without building the map layer
      (~4 s on the first fiche of a server just started); nothing stored: built as before
"""
from __future__ import annotations

import argparse
import contextlib
import html as H
import json
import os
import re
import shutil
import socket
import statistics
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import parse_qsl, unquote

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402

import carte_ref as REF  # noqa: E402  (the newest Parcoursup map, plain SQL)
from suptracker import carte as CA  # noqa: E402
from suptracker import diplomes as DP  # noqa: E402
from suptracker import planb as PB  # noqa: E402

CHECKS = []
APP_JS = ROOT / "suptracker" / "static" / "app.js"
HOSTILE = '<script>alert("x")</script> & \'q\''


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False, browser: bool = False):
        self.db, self.real, self.browser = db, real, browser
        self.js = APP_JS.read_text()
        self.dp = DP
        self._con = None

    @property
    def con(self):
        if self._con is None:
            self._con = duckdb.connect(str(self.db), read_only=True)
        return self._con


def fold(s) -> str:
    """Independent accent-free key: NFD, combining marks off, case off, spaces collapsed."""
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    return " ".join(s.split())


def fr(x, pct=False):
    if x is None:
        return "—"
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    s = f"{x:,}".replace(",", "\u202f") if isinstance(x, int) else f"{x:.1f}".replace(".", ",")
    return f"{s} %" if pct else s


def pages(c: Ctx) -> list[dict]:
    cat = c.dp.catalogue(c.con)
    return [c.dp.page(c.con, *g["url"].split("/")[2:]) for t in cat["types"] for g in t["groupes"]]


# ------------------------------------------------------------------------------------------------------ DP1 coverage
@check("DP1 coverage: every latest-campaign SIES formation on exactly its group's page(s), counts re-derived")
def dp1(c: Ctx):
    con, bad = c.con, []
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    want: dict = {}
    new_want: dict = {}                      # PR 288: the newest map's new formations, counted on the page, never in its table
    year = REF.session(con) if REF._newest(con) else None
    for d in sorted(x["label"] for x in CA.facets(con)["diplomes"]):
        lay = CA.formations(con, d) or {"formations": []}
        for x in lay["formations"]:
            if x.get("nouvelle"):
                for g in {x["groupe"], x.get("groupe2")} - {None}:
                    new_want[(d, g)] = new_want.get((d, g), 0) + 1
            if x.get("stats") is not True:
                continue
            for g in {x["groupe"], x.get("groupe2")} - {None}:
                want.setdefault(x["cod_aff_form"], set()).add((d, g))
    sies = {c_ for (c_,) in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ?", [latest]).fetchall()}
    got: dict = {}
    ps = pages(c)
    for p in ps:
        if p is None:
            bad.append("a catalogue address opens no page")
            continue
        for r in p["formations"]:
            got.setdefault(r["cod"], []).append((p["diplome"], p["groupe"]))
        k, intro = new_want.get((p["diplome"], p["groupe"]), 0), text_of(c.dp.body(p)).split("L'essentiel")[0]
        said = f"{k} autre{'s' if k > 1 else ''} formation{'s' if k > 1 else ''} de la carte {year}"
        if len({x["cod"] for x in p["nouvelles_liste"]}) != k or {x["cod"] for x in p["nouvelles_liste"]} & {r["cod"] for r in p["formations"]} \
                or any(f'<a href="/formation/{x["cod"]}">' not in c.dp.body(p) for x in p["nouvelles_liste"][:3] + p["nouvelles_liste"][-3:]):
            bad.append((p["url"], "the new formations of the map, linked", len(p["nouvelles_liste"]), k))
        if (p["nouvelles"], p["carte_annee"]) != (k, year) or (said in intro.replace("\u202f", "").replace("\xa0", "")) != bool(year and k) \
                or ("Toutes les formations de ce diplôme" in intro) == bool(year) or bool(year) != (f"sur la carte Parcoursup {year}" in intro):
            bad.append((p["url"], "what the page lists", p["nouvelles"], k))
        rates = [r["taux"] for r in p["formations"] if r["taux"] is not None]
        places = [r["places"] for r in p["formations"] if r["places"] is not None]
        exp = {"n": len(p["formations"]), "academies": len({r["academie"] for r in p["formations"] if r["academie"]}),
               "places": sum(places) if places else None, "selectives": sum(1 for r in p["formations"] if r["selective"]),
               "payants": sum(1 for r in p["formations"] if r["payant"]),
               "taux_median": statistics.median(rates) if rates else None}
        diff = {k: (p[k], v) for k, v in exp.items() if p[k] != v}
        if diff:
            bad.append((p["url"], diff))
    for cod, ks in got.items():
        if len(ks) != len(set(ks)):
            bad.append((cod, "twice on one page"))
        if set(ks) != want.get(cod, set()):
            bad.append((cod, "pages", sorted(ks), sorted(want.get(cod, set()))))
    missing = set(want) - set(got)
    if missing:
        bad.append(("formations on no page", sorted(missing)[:5], len(missing)))
    if set(got) - sies:
        bad.append(("not of the latest campaign", sorted(set(got) - sies)[:5]))
    # owner, 2026-12-22: the formations off the newest Parcoursup map have left the lists (apprenticeship waits for its 90 %)
    sies_app = {c_ for (c_,) in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND apprentissage IS TRUE", [latest]).fetchall()}
    on, e = REF.codes(con), REF._newest(con)
    gone = {x for x in sies - on if e[2] or x not in sies_app} if e else set()
    if gone & set(got):
        bad.append(("off the newest map, still listed", sorted(gone & set(got))[:5]))
    if sies - gone - set(got):
        bad.append(("latest-campaign formations listed nowhere", sorted(sies - gone - set(got))[:5], len(sies - gone - set(got))))
    per_type: dict = {}
    for p in ps:
        if p:
            per_type.setdefault(p["diplome"], set()).update(r["cod"] for r in p["formations"])
    for t in c.dp.catalogue(con)["types"]:
        if t["n"] != len(per_type.get(t["diplome"], ())):
            bad.append(("index count", t["diplome"], t["n"], len(per_type.get(t["diplome"], ()))))
    two = sum(1 for ks in got.values() if len(ks) == 2)
    return not bad, f"{len(ps)} pages, {len(got)} formations ({two} on two pages); problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ DP2 figures
@check("DP2 figures as published: rate, places, admits = core.formation_year (latest), paid contracts, printed cells")
def dp2(c: Ctx):
    con, bad = c.con, []
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    pub = {r[0]: r[1:] for r in con.execute("""SELECT cod_aff_form, taux_acces_ens, capa_fin, acc_tot, contrat_etab, select_form
                                                FROM core.formation_year WHERE session = ?""", [latest]).fetchall()}
    n = 0
    for p in pages(c):
        body = c.dp.body(p)
        for r in p["formations"]:
            n += 1
            t, cap, acc, contrat, sel = pub[r["cod"]]
            if (r["taux"], r["places"], r["admis"]) != (t, cap, acc):
                bad.append((r["cod"], (r["taux"], r["places"], r["admis"]), (t, cap, acc)))
            if r["payant"] != (contrat in PB.PAID_CONTRACTS) and not (r["statut"] == "prive_app"):
                bad.append((r["cod"], "paid", r["payant"], contrat))
            if r["selective"] != (sel == "formation sélective"):
                bad.append((r["cod"], "selective"))
            m = re.search(rf'<a href="/formation/{r["cod"]}">.*?</tr>', body, re.S)
            row = m.group(0) if m else ""
            cells = re.findall(r'data-label="(Taux d&#x27;accès officiel|Places|Admis)">(.*?)</td>', row)
            exp = [fr(t, True) if t is not None else "non publié", fr(cap), fr(acc)]
            if [v for _, v in cells] != exp:
                bad.append((r["cod"], "cells", cells, exp))
    return not bad, f"{n} rows checked; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ DP3 order, slugs
BAD_SLUGS = [("..", "x"), ("licence", "<a>"), ("Licence", "droit"), ("licence", ""), ("", "droit"), ("licence", "a" * 121),
             ("licence", "droit/../x"), ("licence", "-droit"), ("licence", "droit-")]


@check("DP3 order by académie / town / establishment, slugs unique and round-tripping, hostile slugs refused, sitemap")
def dp3(c: Ctx):
    con, bad = c.con, []
    acad = lambda a: fold(DP.ACAD_LABEL.get(a, a) if a else "")  # noqa: E731
    for p in pages(c):
        keys = [(acad(r["academie"]), fold(r["ville"]), fold(r["etablissement"]), r["cod"]) for r in p["formations"]]
        if keys != sorted(keys):
            bad.append((p["url"], "order"))
        if not (re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", p["slug"][0]) and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", p["slug"][1])):
            bad.append((p["url"], "slug"))
        back = c.dp.page(con, *p["slug"])
        if not back or (back["diplome"], back["groupe"]) != (p["diplome"], p["groupe"]):
            bad.append((p["url"], "round trip"))
        if p["indexable"] != (p["n"] >= 2):
            bad.append((p["url"], "indexable", p["n"]))
    cat = c.dp.catalogue(con)
    urls = [g["url"] for t in cat["types"] for g in t["groupes"]]
    if len(urls) != len(set(urls)):
        bad.append("two pages, one address")
    for t, g in BAD_SLUGS:
        if c.dp.page(con, t, g) is not None:
            bad.append(("hostile slug opened a page", t, g))
    u = c.dp._unique(["Économie", "Economie", "Gestion"])
    if sorted(u.values()) != ["economie", "economie-2", "gestion"]:
        bad.append(("collision", u))
    if c.dp.slug("Économie et gestion") != "economie-et-gestion" or c.dp.slug("L'Été — <a>") != "l-ete-a":
        bad.append(("slug", c.dp.slug("Économie et gestion"), c.dp.slug("L'Été — <a>")))
    sm = c.dp.sitemap_paths(con)
    exp = ["/diplomes"] + sorted(g["url"] for t in cat["types"] for g in t["groupes"] if g["n"] >= 2)
    if sm != exp:
        bad.append(("sitemap", len(sm), len(exp)))
    return not bad, f"{len(urls)} addresses, sitemap {len(sm)}; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ DP4 rendering
def text_of(s: str) -> str:
    return H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)))


def crafted() -> dict:
    row = lambda cod, acad, payant, taux: {"cod": cod, "etablissement": HOSTILE, "ville": HOSTILE, "academie": acad,  # noqa: E731
                                          "formation": HOSTILE, "statut": "prive" if payant else "public", "payant": payant,
                                          "selective": True, "taux": taux, "places": 1234, "admis": 7, "precision": HOSTILE}
    rows = [row("11", "Aix-Marseille", False, 12.5), row("12", "Aix-Marseille", True, None), row("13", HOSTILE, False, 100.0)]
    return {"diplome": HOSTILE, "groupe": HOSTILE, "slug": ["x", "y"], "url": "/diplome/x/y", "session": 2025, "formations": rows,
            "n": 3, "academies": 2, "places": 3702, "places_n": 3, "selectives": 3, "payants": 1, "taux_median": 56.25, "taux_n": 2,
            "indexable": True, "voisins": [{"diplome": "Licence", "groupe": HOSTILE, "url": "/diplome/licence/z", "n": 2}],
            "carte": "/#/recherche/x"}


def body_ok(c: Ctx, p: dict) -> list:
    bad = []
    b = c.dp.body(p)
    t = text_of(b)
    h1 = re.findall(r"<h1[^>]*>(.*?)</h1>", b, re.S)
    if len(h1) != 1 or text_of(h1[0]).strip() != c.dp.name(p):
        bad.append(("h1", h1[:2]))
    if "pas des chances d'admission" not in t:
        bad.append("caveat")
    for m in re.finditer(r"(?i)\bchances?\b", t):
        if not re.search(r"pas (des|votre) chances?|pas votre chance", t[max(0, m.start() - 20):m.end()]):
            bad.append(("chance", t[max(0, m.start() - 40):m.end() + 20]))
    if re.search(r"(?i)doublette", t):
        bad.append("doublette")
    if "table class=\"stack dp-table\"" not in b or 'class="stack-head"' not in b:
        bad.append("not a stacked table")
    for tr in re.findall(r"<tr>(.*?)</tr>", b, re.S):
        tds = re.findall(r"<td([^>]*)>", tr)
        if len(tds) != 6 or any("data-label=" not in a for a in tds):
            bad.append(("cell without label", tr[:80]))
    heads = [text_of(x) for x in re.findall(r'<tr class="dp-acad"><th[^>]*>(.*?)</th></tr>', b, re.S)]
    order = []
    for r in p["formations"]:
        if not order or order[-1] != r["academie"]:
            order.append(r["academie"])
    if len(heads) != len(order) or len(heads) != len(set(heads)):
        bad.append(("académie heads", heads[:3], len(order)))
    if "Taux d'accès officiel" not in t or "calcul SupCompass" not in t:
        bad.append("labels: officiel / calcul SupCompass")
    # the table's rows, then the map's newest formations listed under it (sprint 7): each paid one carries its badge
    badges = [part.count(f">{c.dp.PAID_TXT}</span>") for part in (b[:b.rfind("</table>")], b[b.rfind("</table>"):])]
    want = [p["payants"], sum(bool(x["payant"]) for x in p.get("nouvelles_liste") or []) if p.get("carte_annee") else 0]
    if badges != want:
        bad.append(("paid badges", badges, want))
    seen: dict = {}
    for r in p["formations"]:
        k = (r["etablissement"], r["ville"], r["formation"], r.get("precision"))
        seen[k] = seen.get(k, 0) + 1
    for r in p["formations"]:
        if seen[(r["etablissement"], r["ville"], r["formation"], r.get("precision"))] > 1 and f"n° Parcoursup {r['cod']}" not in t:
            bad.append((r["cod"], "same words, no code"))
    return bad


@check("DP4 rendering: one h1, caveat, stacked labelled table, académie heads, labels, paid badges, hostile labels escaped")
def dp4(c: Ctx):
    bad = []
    ps = pages(c)
    for p in ps:
        bad += [(p["url"], x) for x in body_ok(c, p)]
    k = crafted()
    if "<script>" in c.dp.body(k) or "&#x27;q&#x27;" not in c.dp.body(k):
        bad.append("hostile label not escaped")
    from suptracker import seo as SEO
    if "<script>alert" in SEO.json_ld(c.dp.ld(k, "https://x/y", "https://x")):
        bad.append("JSON-LD not escaped")
    bad += [("crafted", x) for x in body_ok(c, k) if x not in ("caveat",)]
    return not bad, f"{len(ps)} pages rendered; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ DP5 served
NODE_ROUTE = r"""
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const a = src.indexOf('function pathRoute('), b = src.indexOf('\n}\n', a) + 2;
const pathRoute = new Function(src.slice(a, b) + '\nreturn pathRoute;')();
const cases = [["/diplome/licence/economie-et-gestion", ""], ["/diplome/a/b/", ""], ["/diplomes", ""], ["/diplomes/", ""],
  ["/diplome/Licence/droit", ""], ["/diplome/licence", ""], ["/diplome/a/b/c", ""], ["/diplome/a/b", "#/voeux"], ["/diplome/a_b/c", ""]];
process.stdout.write(JSON.stringify(cases.map(([p, h]) => pathRoute(p, h))));
"""


@check("DP5 served: GET/HEAD, canonical, ItemList, PAGE cache, 404, /diplomes, one rendering for the app, router, analytics")
def dp5(c: Ctx):
    import redteam_seo as RS
    from suptracker import analytics as A
    from suptracker import cache as CACHE
    bad = []
    p = max(pages(c), key=lambda x: (x["n"] >= 2, x["payants"] > 0, -abs(x["n"] - 50)))
    with RS.client(c.db) as (cl, _api):
        r = cl.get(p["url"], headers={"host": "supcompass.test"})
        hd = cl.head(p["url"])
        nf = cl.get("/diplome/licence/nexiste-pas")
        idx = cl.get("/diplomes")
        ap = cl.get(f"/api/diplome/{p['slug'][0]}/{p['slug'][1]}").json()
        ap404 = cl.get("/api/diplome/x/y").status_code
        cod = p["formations"][0]["cod"]
        fo = cl.get(f"/api/formation/{cod}").json()
    t = r.text
    if r.status_code != 200 or hd.status_code != 200 or hd.content:
        bad.append(("status", r.status_code, hd.status_code))
    if f'<link rel="canonical" href="https://supcompass.test{p["url"]}">' not in t:
        bad.append("canonical")
    if t.count("<h1") != 1 or "noindex" in t:
        bad.append("h1 / noindex")
    ld = [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S)]
    items = [x for x in ld if x.get("@type") == "ItemList"]
    # every formation the page links: the table's, then the map's newest ones listed under it (sprint 7)
    lies = [x["cod"] for x in p["formations"]] + [x["cod"] for x in (p.get("nouvelles_liste") or [] if p.get("carte_annee") else [])]
    if not items or [i["url"].rsplit("/", 1)[1] for i in items[0]["itemListElement"]] != lies or items[0]["numberOfItems"] != len(lies):
        bad.append("ItemList")
    pol = CACHE.policy(p["url"])
    if not pol or pol[0] != CACHE.PAGE or r.headers.get("cache-control") != CACHE.PAGE:
        bad.append(("cache", r.headers.get("cache-control")))
    if nf.status_code != 404 or "s-maxage" in (nf.headers.get("cache-control") or ""):
        bad.append(("unknown page", nf.status_code, nf.headers.get("cache-control")))
    if idx.status_code != 200 or idx.text.count("/diplome/") < len(c.dp.sitemap_paths(c.con)) - 1:
        bad.append("index lists every page")
    art = t[t.index('<article class="seo dp" data-seo="diplome"'):t.index("</article>") + len("</article>")]
    from suptracker.seo import insecables                        # the page glues its French spaces, the answer keeps ours
    if insecables(ap.get("html", "")).strip() != art.strip() or ap404 != 404:
        bad.append("the app's html is not the page's")
    if p["url"] not in [x["url"] for x in fo.get("diplomes", [])]:
        bad.append(("formation page link", cod, fo.get("diplomes")))
    if shutil.which("node"):
        r2 = nodefile.run(["node", "-e", NODE_ROUTE, str(APP_JS)], capture_output=True, text=True, timeout=60)
        got = json.loads(r2.stdout) if not r2.returncode else r2.stderr[-200:]
        if got != ["/diplome/licence/economie-et-gestion", "/diplome/a/b", "/diplomes", "/diplomes", None, None, None, None, None]:
            bad.append(("pathRoute", got))
    if "diplome" not in A.ROUTES or 'diplome: "home"' not in c.js or 'diplome: "diplome"' not in c.js:
        bad.append("analytics route / TAB_OF / ROUTE_NAME")
    if 'if (a === "diplome") return await viewDiplome(' not in c.js:
        bad.append("router")
    return not bad, f"{p['url']} ({p['n']} formations); problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ DP6 map link
@check("DP6 the map link selects exactly this type and this group, one the search page's mention filter offers")
def dp6(c: Ctx):
    bad = []
    fac = {d["label"]: {m["label"] for m in d["mentions"]} for d in CA.facets(c.con)["diplomes"]}
    for p in pages(c):
        link = p["carte"]
        if not link.startswith("/#/recherche/"):
            bad.append((p["url"], link))
            continue
        qs = parse_qsl(unquote(link[len("/#/recherche/"):]))
        if qs != [("d", p["diplome"]), ("m", f"{p['diplome']}::{p['groupe']}")]:
            bad.append((p["url"], qs))
        if p["groupe"] not in fac.get(p["diplome"], set()):
            bad.append((p["url"], "group not offered by the search page"))
        if f'href="{H.escape(link, quote=True)}"' not in c.dp.body(p):
            bad.append((p["url"], "link not printed"))
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ DP7 twins
NODE_ACAD = r"""
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const line = (n) => src.split('\n').find((l) => l.startsWith(n));
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const f = new Function('esc', [line('const ACAD_LABEL'), line('const acadLabel'), line('const acadDe'), line('const PAID_TXT'), line('const PAID_HELP'),
  'return { ACAD_LABEL, acadDe, PAID_TXT, PAID_HELP };'].join('\n'))(esc);
const acads = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify({ label: f.ACAD_LABEL, paid: [f.PAID_TXT, f.PAID_HELP], de: acads.map(f.acadDe) }));
"""


@check("DP7 twins: académie labels and « de / d' », paid badge = app.js; « Dans la même discipline » = same discipline only")
def dp7(c: Ctx):
    bad = []
    acads = sorted({r["academie"] for p in pages(c) for r in p["formations"] if r["academie"]}) + ["Besancon", "Etranger", "Orléans-Tours"]
    if shutil.which("node"):
        r = nodefile.run(["node", "-e", NODE_ACAD, str(APP_JS)], input=json.dumps(acads), capture_output=True, text=True, timeout=60)
        if r.returncode:
            return False, r.stderr[-300:]
        js = json.loads(r.stdout)
        if js["label"] != c.dp.ACAD_LABEL or js["paid"] != [c.dp.PAID_TXT, c.dp.PAID_HELP]:
            bad.append(("constants", js["label"], js["paid"][0]))
        py = [H.unescape(c.dp.acad_de(a)) for a in acads]
        jsd = [H.unescape(x) for x in js["de"]]
        if py != jsd:
            bad.append(("acadDe", [(a, b) for a, b in zip(py, jsd) if a != b][:3]))
    fam = ("Licence", "Licence Accès Santé (L.AS)", "Double licence")
    for p in pages(c):
        for v in p["voisins"]:
            if p["diplome"] not in fam or v["diplome"] not in fam or v["url"] == p["url"] \
                    or CA._dl_discipline(v["groupe"]) != CA._dl_discipline(p["groupe"]):
                bad.append((p["url"], "neighbour", v["url"]))
    return not bad, f"{len(acads)} académies; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ DP10 the search line
def js_block(src: str, name: str) -> str:
    """One app.js definition, as written: a one-line const, or a function up to its closing brace at the line start."""
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(.*?^}}\n", src, re.S | re.M)
    if m:
        return m.group(0)
    line = next((ln for ln in src.split("\n") if ln.startswith(f"const {name} ") or ln.startswith(f"let {name} ")), None)
    if line is None:
        raise KeyError(name)
    return line


NODE_LINE = r"""
const [prog, input] = [require('fs').readFileSync(process.argv[1], 'utf8'), JSON.parse(require('fs').readFileSync(0, 'utf8'))];
const f = new Function(prog + '\nreturn { diplomeOfRows, diplomeOfWords, diplomeHint };')();
const cat = new Map(input.cat.map((p) => [`${p.diplome}\u0000${p.groupe}`, p]));
const out = { rows: input.rows.map((rs) => f.diplomeOfRows(rs)), words: input.words.map((w) => { const p = f.diplomeOfWords(w, cat); return p ? p.url : null; }),
  hints: input.hints.map(([p, a, b, m]) => f.diplomeHint(p, a, b, m)) };
process.stdout.write(JSON.stringify(out));
"""
LINE_NAMES = ["esc", "fmt", "foldText", "kwWords", "carteGroupes", "diplomeOfRows", "DP_STOP", "dpWords", "diplomeOfWords", "diplomeHint"]
STOP = {"et", "de", "des", "du", "la", "le", "les", "en", "au", "aux", "pour", "sur", "avec", "un", "une"}     # the owner's list, typed here


def o_rows(rows: list[dict]):
    common = None
    for f in rows:
        if f.get("stats") is False:
            continue
        ks = {f"{f['diplome']}\u0000{g}" for g in [f["groupe"]] + ([f["groupe2"]] if f.get("groupe2") else [])}
        common = ks if common is None else common & ks
    return next(iter(common)) if common and len(common) == 1 else None


def o_words(s: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", fold(s)) if len(w) > 1]


def o_page_of(words: list[str], cat: list[dict]):
    typed = {w for w in words if w not in STOP}
    if not typed:
        return None
    scored = []
    for p in cat:
        g = {w for w in o_words(p["groupe"]) if w not in STOP}
        allw = g | {w for w in o_words(p["diplome"]) if w not in STOP}
        if g and g <= typed and typed <= allw:
            scored.append((len(allw - typed), p["url"]))
    if not scored:
        return None
    best = min(x for x, _ in scored)
    top = [u for x, u in scored if x == best]
    return top[0] if len(top) == 1 else None


def run_line(c: Ctx, rows, words, hints, cat):
    prog = "\n".join(js_block(c.js, n) for n in LINE_NAMES)
    tmp = Path(__file__).with_name(f".dp10_{os.getpid()}.js")
    tmp.write_text(prog)
    try:
        r = nodefile.run(["node", "-e", NODE_LINE, str(tmp)], input=json.dumps({"rows": rows, "words": words, "hints": hints, "cat": cat}),
                         capture_output=True, text=True, timeout=120)
    finally:
        tmp.unlink(missing_ok=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-300:])
    return json.loads(r.stdout)


def _row(d, g, g2=None, stats=True):
    return {"diplome": d, "groupe": g, "groupe2": g2, "stats": stats}


CRAFTED_ROWS = [
    ([_row("Licence", "Economie et gestion")] * 3, "Licence\u0000Economie et gestion"),
    ([_row("Licence", "Economie et gestion"), _row("Double licence", "Droit", "Economie et gestion")], None),       # two types
    ([_row("Double licence", "Droit", "Economie et gestion")] * 2, None),                                         # two keys left
    ([_row("Double licence", "Droit", "Histoire"), _row("Double licence", "Droit", "Economie et gestion")], "Double licence\u0000Droit"),
    ([_row("BTS", "Aéronautique"), _row("CAP", "Cuisine", stats=False)], "BTS\u0000Aéronautique"),               # an offer never decides
    ([_row("CAP", "Cuisine", stats=False)], None), ([], None),
    ([_row("Licence", "Droit"), _row("Licence", "Economie")], None),
]


# typed words against a crafted catalogue, whatever the data: a tie names none, a word outside the page names none
CRAFTED_CAT = [{"diplome": "Licence", "groupe": "Droit", "nom": "Licence · Droit", "url": "/diplome/licence/droit", "n": 9},
               {"diplome": "BUT", "groupe": "Droit", "nom": "BUT · Droit", "url": "/diplome/but/droit", "n": 4},
               {"diplome": "Licence", "groupe": "Economie et gestion", "nom": "Licence · Économie et gestion", "url": "/diplome/licence/eg", "n": 5}]
CRAFTED_WORDS = [(["droit"], None), (["licence", "droit"], "/diplome/licence/droit"), (["but", "droit"], "/diplome/but/droit"),
                 (["economie"], None), (["economie", "gestion"], "/diplome/licence/eg"), (["licence", "economie", "et", "gestion"], "/diplome/licence/eg"),
                 (["licence", "droit", "histoire"], None)]


@check("DP10 the search page names the one diploma page its results belong to: rule, typed words, sentences (Node vs oracle)")
def dp10(c: Ctx):
    if not shutil.which("node"):
        return True, "skipped (node not installed)"
    bad = []
    api_pages = c.dp.pages_api(c.con)
    want = [p for p in pages(c) if p["n"] >= c.dp.INDEX_MIN]
    if sorted(p["url"] for p in api_pages) != sorted(p["url"] for p in want):
        bad.append(("api pages", len(api_pages), len(want)))
    groups, _ = c.dp._rows(c.con)
    by_url = {q["url"]: q for q in want}
    for p in api_pages:
        if (p["diplome"], p["groupe"]) not in groups or p["url"] not in by_url or p["nom"] != c.dp.name(by_url[p["url"]]):
            bad.append(("api key/name", p["url"]))
    cat = [{k: p[k] for k in ("diplome", "groupe", "nom", "url", "n")} for p in api_pages]
    # rows: crafted + every page's own rows + every type's rows (the layer's own fields)
    lay = lambda xs: [{"diplome": d, "groupe": x["groupe"], "groupe2": x.get("groupe2"), "stats": x.get("stats")} for d, x in xs]  # noqa: E731
    seen, real_rows = set(), []
    for (d, g), xs in groups.items():
        real_rows.append(lay([(d, x) for x in xs]))
    by_type: dict = {}
    for (d, g), xs in groups.items():
        for x in xs:
            if x["cod_aff_form"] not in seen:
                seen.add(x["cod_aff_form"])
                by_type.setdefault(d, []).append((d, x))
    real_rows += [lay(v) for v in by_type.values()]
    rows = [r for r, _ in CRAFTED_ROWS] + real_rows
    # words: every page's own words (its type's first word + its group), small and hostile queries
    words = [o_words(f"{p['diplome'].split()[0]} {p['groupe']}") for p in cat]
    words += [[], ["et", "de"], ["licence"], o_words('<script>alert(1)</script>'), o_words("licence economie gestion"), o_words("bts aeronautique")]
    nom = HOSTILE
    page_ = {"nom": nom, "n": 93, "url": "/diplome/licence/economie-et-gestion"}
    hints = [[page_, 93, 0, False], [page_, 81, 12, False], [page_, 80, 12, False], [page_, 92, 1, False], [page_, 500, 0, True], [None, 1, 0, False]]
    try:
        js = run_line(c, rows, words, hints, cat)
    except Exception as e:  # noqa: BLE001
        return False, f"node: {e}"
    try:
        jc = run_line(c, [], [w for w, _ in CRAFTED_WORDS], [], CRAFTED_CAT)["words"]
    except Exception as e:  # noqa: BLE001
        return False, f"node: {e}"
    for (w, want_u), got in zip(CRAFTED_WORDS, jc):
        if got != want_u or o_page_of(w, CRAFTED_CAT) != want_u:
            bad.append(("crafted words", w, got))
    for i, (r, want_k) in enumerate(CRAFTED_ROWS):
        if js["rows"][i] != want_k:
            bad.append(("crafted rows", i, js["rows"][i]))
    for i, r in enumerate(rows):
        if js["rows"][i] != o_rows(r):
            bad.append(("rows vs oracle", i, js["rows"][i], o_rows(r)))
    for i, w in enumerate(words):
        if js["words"][i] != o_page_of(w, cat):
            bad.append(("words vs oracle", w, js["words"][i], o_page_of(w, cat)))
    named = sum(1 for i in range(len(cat)) if js["words"][i] == cat[i]["url"])
    if c.real:
        for q, url in (("licence economie gestion", "/diplome/licence/economie-et-gestion"), ("bts aeronautique", "/diplome/bts-btsa-btsm/aeronautique")):
            if js["words"][len(cat) + 4 + (q.startswith("bts"))] != url:
                bad.append(("named example", q))
    h = [text_of(x) for x in js["hints"]]
    if "<script>" in "".join(js["hints"]) or H.escape(HOSTILE, quote=False) not in H.unescape(js["hints"][0]).replace(HOSTILE, H.escape(HOSTILE, quote=False)):
        bad.append(("name not escaped",))
    if "Votre recherche" in h[0] or "12 autres sont dans des établissements privés payants" not in h[1] \
            or "vos critères écartent" not in h[2] or "l'autre est dans un établissement privé payant" not in h[3] \
            or "d'autres diplômes" not in h[4] or js["hints"][5] != "":
        bad.append(("sentences", h[:5]))
    if any(re.search(r"chance|%|probab", x, re.I) for x in h):
        bad.append(("chance or percent in the line",))
    if any(f'href="#{page_["url"]}"' not in x for x in js["hints"][:5]):
        bad.append(("link",))
    if '<div id="carte-dip"></div>' not in c.js or "diplomeOfRows(kept)" not in c.js or 'href="#/diplomes">Parcourir la liste des diplômes</a>' not in c.js:
        bad.append(("search page wiring",))
    return not bad, (f"{len(rows)} row sets, {len(words)} queries ({named}/{len(cat)} pages named by their own words); "
                     f"problems {bad[:3]}")


# ------------------------------------------------------------------------------------------------------ DP11 accents
def o_accents(label: str, counts) -> str:
    def one(m):
        w = m.group(0)
        if not w[0].isupper() or fold(w[0]) != w[0].lower():
            return w
        bare = counts.get(w.lower(), 0)
        cands = [(counts.get(a.lower() + w[1:].lower(), 0), a) for a in "ÉÈÊËÀÂÎÏÔÛÙÇ" if fold(a) == w[0].lower()]
        cands = [x for x in cands if x[0] > bare]
        return max(cands)[1] + w[1:] if cands else w
    return re.sub(r"[^\W\d_]+", one, label)


@check("DP11 accents on capitals: names re-derived from the campaign's own words, only accents change, keys and links unchanged")
def dp11(c: Ctx):
    bad = []
    groups, _ = c.dp._rows(c.con)
    counts: dict = {}
    seen = set()
    for (d, g), xs in groups.items():
        for x in xs:
            if x["cod_aff_form"] in seen:
                continue
            seen.add(x["cod_aff_form"])
            for t in (x.get("formation"), x.get("mention"), x.get("groupe"), x.get("groupe2"), d):
                for w in re.findall(r"[^\W\d_]+", t or ""):
                    counts[w] = counts.get(w, 0) + 1
    changed = 0
    for p in pages(c):
        want_g, want_d = o_accents(p["groupe"], counts), o_accents(p["diplome"], counts)
        if p["nom"] != want_g or p["dnom"] != want_d:
            bad.append((p["url"], p["nom"], want_g))
        changed += p["nom"] != p["groupe"]
        if fold(p["nom"]) != fold(p["groupe"]) or [ch for ch in p["nom"] if ch.islower()] != [ch for ch in p["groupe"] if ch.islower()]:
            bad.append((p["url"], "more than accents", p["nom"]))
        if not p["slug"][1].startswith(c.dp.slug(p["groupe"])):
            bad.append((p["url"], "slug"))
        if dict(parse_qsl(unquote(p["carte"].split("/#/recherche/", 1)[1]))).get("m") != f"{p['diplome']}::{p['groupe']}":
            bad.append((p["url"], "map link label"))
        body = c.dp.body(p)
        if f"<h1>{H.escape(c.dp.name(p), quote=True)}</h1>" not in body or (p["nom"] != p["groupe"] and p["nom"] not in c.dp.name(p)):
            bad.append((p["url"], "h1 name"))
        for x in c.dp.for_formation(c.con, p["formations"][0]["cod"]):
            if x["groupe"] == p["groupe"] and x["diplome"] == p["diplome"] and x.get("nom") != p["nom"]:
                bad.append((p["url"], "formation link name"))
    idx = c.dp.index_body(c.dp.catalogue(c.con))
    for p in pages(c):
        if p["nom"] != p["groupe"] and f'>{H.escape(p["nom"], quote=True)}</a>' not in idx:
            bad.append((p["url"], "index name"))
    crafted = c.dp.accents("Economie Etudes Ecole eTudes", __import__("collections").Counter({"économie": 3, "economie": 1, "études": 1, "etudes": 1}))
    if crafted != "Économie Etudes Ecole eTudes":
        bad.append(("crafted", crafted))
    if c.real and changed < 10:
        bad.append(("too few names changed on real data", changed))
    return not bad, f"{changed} names with an accent put back; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ DP8 mutation test
@check("DP12 a formation's links: stored at build, equal to the catalogue's, read without the map layer; else built")
def dp12(c: Ctx):
    import gzip
    from suptracker import precomp as PC
    bad = []
    want = c.dp._cat(c.con)["by_cod"]
    real, layer = PC.stored, CA._layer
    here = real(c.con, "diplomes_fiche")
    if here is not None and json.loads(gzip.decompress(here["gzip"])) != want:
        bad.append("the warehouse's stored links are not the catalogue's")
    if "diplomes_fiche" not in PC.CORPS_NAMES or "corps[diplomes_liens.FICHE] = diplomes_liens.fiche_json(con)" not in (ROOT / "suptracker" / "build.py").read_text():
        bad.append("not stored by the build")
    body = {"gzip": gzip.compress(c.dp.fiche_json(c.con)), "etag": '"dp12"', "json": None, "br": None}
    cat, lay = dict(c.dp._CAT), dict(CA._LAYER)

    def refuse(con):
        raise AssertionError("the map layer was built for a fiche's links")
    try:
        c.dp._CAT.clear(), CA._LAYER.clear(), c.dp._FICHE.clear()
        CA._layer, PC.stored = refuse, (lambda con, name: body if name == "diplomes_fiche" else None)
        n = sum(c.dp.for_formation(c.con, k) != v for k, v in want.items())
        if n or c.dp.for_formation(c.con, "0") != []:
            bad.append(f"{n} formation(s) with other links")
    except AssertionError as e:
        bad.append(str(e))
    finally:
        CA._layer, PC.stored = layer, real
        c.dp._CAT.update(cat), CA._LAYER.update(lay), c.dp._FICHE.clear()
    try:
        PC.stored = lambda con, name: None
        if any(c.dp.for_formation(c.con, k) != v for k, v in want.items()):
            bad.append("nothing stored: not built as before")
    finally:
        PC.stored = real
        c.dp._FICHE.clear()
    return not bad and bool(want), f"{len(want)} formations, stored here: {here is not None}; problems {bad}"


MUTANTS = [
    ("stored links ignored", "    if st is None:\n        return _cat", "    if True:\n        return _cat", ["DP12"], None),
    ("one stored link per formation", 'PC.json_bytes(_cat(con)["by_cod"], sort_keys', 'PC.json_bytes({k: v[:1] for k, v in _cat(con)["by_cod"].items()}, sort_keys', ["DP12"], "groupe2"),
    ("no link when nothing is stored", 'return _cat(con)["by_cod"]\n    return CA', 'return {}\n    return CA', ["DP12"], None),
    ("double licence: second discipline dropped", '[x["groupe"]] + ([x["groupe2"]] if x.get("groupe2") else [])', '[x["groupe"]]', ["DP1"], "groupe2"),
    ("apprenticeship-only offers listed", 'if not x.get("stats"):\n                continue', 'if False:\n                continue', ["DP1"], "offer"),
    ("the new formations not counted", 'if x.get("nouvelle"):', 'if False:', ["DP1"], "new2027"),
    ("« toutes » said of the pages after the 2027 rule", "    if not y:\n", "    if True:\n", ["DP1"], "new2027"),
    ("sorted by a figure", "key=_row_key)", 'key=lambda x: (-(x.get("taux_acces_ens") or 0), x["cod_aff_form"]))', ["DP3"], None),
    ("admits of the wrong column", "SELECT cod_aff_form, acc_tot, nb_voe_pp", "SELECT cod_aff_form, acc_neobac, nb_voe_pp", ["DP2"], None),
    ("index counts a double licence twice", '"n": len(cods[d]),', '"n": sum(x["n"] for x in gs),', ["DP1"], "groupe2"),
    ("mean in place of the median", "statistics.median(rates)", "statistics.mean(rates)", ["DP1"], None),
    ("establishment not escaped", '>{e(r["etablissement"])}</a>{prec}', '>{r["etablissement"]}</a>{prec}', ["DP4"], None),
    ("figure cells without a label", ' data-label="{e(heads[i])}"', "", ["DP4"], None),
    ("caveat dropped", "<strong>{e(SEO.CAVEAT)}</strong>", "", ["DP4"], None),
    ("slug collision kept", 'out[lab] = s if n == 1 else f"{s}-{n}"[:SLUG_MAX]', "out[lab] = s", ["DP3"], None),
    ("a one-formation page indexed", "INDEX_MIN = 2 ", "INDEX_MIN = 1 ", ["DP3"], "single"),
    ("paid badge dropped", """return f'<span class="badge warnb" title="{SEO.esc(PAID_HELP)}">{PAID_TXT}</span>'""", "return PAID_TXT", ["DP4"], "paid"),
    ("a new formation's paid badge dropped", 'if r.get("payant") else ""', 'if False else ""', ["DP4"], "paid"),
    ("map link without the group", '("m", f"{d}::{g}")', '("m", g)', ["DP6"], None),
    ("neighbours of any discipline", "CA._dl_discipline(h) == k]", "True]", ["DP7"], "licence"),
    ("académie always « de »", 'return f"d\'{SEO.esc(lab)}" if', 'return f"de {SEO.esc(lab)}" if False and', ["DP7"], None),
    ("same words without the code", '        if seen[(r["etablissement"], r["ville"], r["formation"], r.get("precision"))] > 1:', "        if False:", ["DP4"], "twins"),
    ("an accent on a word written without it", "words[c.lower() + w[1:].lower()] > max(bare,", "words[c.lower() + w[1:].lower()] >= max(bare,", ["DP11"], None),
    ("printed name without the accents", 't, g = d.get("dnom", d["diplome"]), d.get("nom", d["groupe"])', 't, g = d["diplome"], d["groupe"]', ["DP11"], "accent"),
    ("one-formation pages offered to the search", '            if p["n"] >= INDEX_MIN]', "            ]", ["DP10"], "single"),
]
# the search page's line (app.js), each seeded bug run against DP10 with the page code swapped
JS_MUTANTS = [
    ("an offer decides", "    if (f.stats === false) continue;\n    const ks = carteGroupes(f)", "    const ks = carteGroupes(f)"),
    ("union instead of intersection", "new Set(ks.filter((k) => common.has(k)))", "new Set([...common, ...ks])"),
    ("typed words not all covered", " || ![...typed].every((w) => all.has(w))) continue;", ") continue;"),
    ("a tie picks one", "return tie ? null : best;", "return best;"),
    ("any gap blamed on paid ones", ": shown + paidIn === p.n", ": true"),
    ("other diplomas not said", "const more = mixed ?", "const more = false ?"),
    ("name not escaped", "<strong>${esc(p.nom)} : toutes", "<strong>${p.nom} : toutes"),
]


def _present(c: Ctx, need: str | None) -> bool:
    if need is None:
        return True
    ps = pages(c)
    if need == "groupe2":
        return any(p["diplome"] == "Double licence" for p in ps)
    if need == "offer":
        return any(any(x.get("stats") is not True for x in (CA.formations(c.con, d["label"]) or {"formations": []})["formations"])
                   for d in CA.facets(c.con)["diplomes"])
    if need == "single":
        return any(p["n"] == 1 for p in ps)
    if need == "paid":
        return any(p["payants"] for p in ps)
    if need == "licence":
        return sum(1 for p in ps if p["diplome"] in ("Licence", "Licence Accès Santé (L.AS)", "Double licence")) >= 2
    if need == "new2027":
        return any(p["nouvelles"] for p in ps)
    if need == "accent":
        return any(p["nom"] != p["groupe"] for p in ps)
    if need == "twins":
        return any(len({(r["etablissement"], r["ville"], r["formation"], r.get("precision")) for r in p["formations"]}) < p["n"] for p in ps)
    return True


def _ok(fn, c) -> bool:
    try:
        return bool(fn(c)[0])
    except Exception:  # noqa: BLE001  a crash is not a catch
        return True


@check("DP8 mutation test: every seeded bug is caught by the check it targets")
def dp8(c: Ctx):
    import redteam_seo as RS
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, na = [], []
    path, liens = ROOT / "suptracker" / "diplomes.py", ROOT / "suptracker" / "diplomes_liens.py"
    for name, old, new, targets, need in MUTANTS:
        if not _present(c, need):
            na.append(name)
            continue
        if RS.mutated("suptracker._mutdl", liens, old, new) is not None:      # the page module reading the mutated groups
            m = RS.mutated("suptracker._mutdp", path, "from .diplomes_liens import", "from ._mutdl import")
        else:
            m = RS.mutated("suptracker._mutdp", path, old, new)
        if m is None:
            missed.append(f"{name} (anchor gone)")
            continue
        saved = c.dp
        c.dp = m
        try:
            if all(_ok(by[t], c) for t in targets):
                missed.append(name)
        finally:
            c.dp = saved
            sys.modules.pop("suptracker._mutdp", None), sys.modules.pop("suptracker._mutdl", None)
    if shutil.which("node"):
        saved_js = c.js
        for name, old, new in JS_MUTANTS:
            if saved_js.count(old) != 1:
                missed.append(f"{name} (js anchor gone)")
                continue
            c.js = saved_js.replace(old, new)
            try:
                if _ok(by["DP10"], c):
                    missed.append(name)
            finally:
                c.js = saved_js
    else:
        na += [n for n, _, _ in JS_MUTANTS]
    n = len(MUTANTS) + len(JS_MUTANTS) - len(na)
    return not missed, f"{n - len(missed)}/{n} mutants caught" + (f"; n/a {na}" if na else "") + (f"; missed {missed}" if missed else "")


# ------------------------------------------------------------------------------------------------------ DP9 browser
BROWSER = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const [base, url, cod] = process.argv.slice(2);
  const b = await chromium.launch(); const errs = []; const out = {};
  for (const [name, opts] of [['light', { viewport: { width: 1280, height: 900 } }], ['dark', { viewport: { width: 1280, height: 900 }, colorScheme: 'dark' }],
                              ['phone', { ...devices['Pixel 5'] }]]) {
    const ctx = await b.newContext(opts); const p = await ctx.newPage();
    p.on('pageerror', (e) => errs.push(name + ' ' + e.message)); p.on('console', (m) => { if (m.type() === 'error') errs.push(name + ' ' + m.text()); });
    await p.goto(base + url); await p.waitForSelector('[data-seo="diplome"] h1'); await p.waitForTimeout(800);
    out[name] = await p.evaluate(() => ({ h1: document.querySelectorAll('h1').length, hs: document.documentElement.scrollWidth > document.documentElement.clientWidth,
      title: document.title }));
    await ctx.close();
  }
  const ctx = await b.newContext({ viewport: { width: 1280, height: 900 } }); const p = await ctx.newPage();
  p.on('pageerror', (e) => errs.push('nav ' + e.message));
  await p.goto(base + '/#/f/' + cod); await p.waitForSelector('.fhead-links a[href^="#/diplome/"]', { timeout: 60000 });
  await p.click(`.fhead-links a[href="#${url}"]`); await p.waitForSelector('[data-seo="diplome"] h1', { timeout: 60000 });
  out.nav = await p.evaluate(() => [location.hash, document.querySelector('h1').textContent]);
  await p.click('[data-seo="diplome"] a.btnlink.primary');
  await p.waitForFunction(() => /\d+\sformations? correspondant/.test(document.body.innerText) || /Aucune formation/.test(document.body.innerText), null, { timeout: 90000 });
  out.carte = await p.evaluate(() => [(document.body.innerText.match(/(\d+)\sformations? correspondant/) || [])[1],
    (document.body.innerText.match(/(\d+)\sformations? d.établissements privés payants masquées/) || [])[1]]);
  await p.waitForSelector('#carte-dip .dp-hint a', { timeout: 60000 });
  out.dip = await p.evaluate(() => { const d = document.querySelector('#carte-dip .dp-hint');
    return [d.querySelector('a').getAttribute('href'), d.querySelector('strong').textContent, d.innerText,
            !!document.querySelector('a[href="#/diplomes"]'), d.getBoundingClientRect().width <= document.documentElement.clientWidth]; });
  out.errs = errs; console.log(JSON.stringify(out)); await b.close();
})();
"""


@contextlib.contextmanager
def server(db: Path):
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                           cwd=str(ROOT), env={**os.environ, "SUPTRACKER_DB": str(db)})
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        yield f"http://127.0.0.1:{port}"
    finally:
        srv.terminate()


@check("DP9 browser (--browser): light, dark, phone; the formation page's link and the map link inside the app")
def dp9(c: Ctx):
    node_ = shutil.which("node")
    if not c.browser or not node_:
        return True, "skipped (no --browser)"
    ps = [p for p in pages(c) if p["n"] >= 2]
    p = max(ps, key=lambda x: (x["payants"] > 0 and x["n"] - x["payants"] > 0, x["diplome"] == "Licence", -abs(x["n"] - 60)))
    cod = p["formations"][0]["cod"]
    with server(c.db) as base:
        tmp = Path(__file__).with_name(f".dp9_{os.getpid()}.js")
        tmp.write_text(BROWSER)
        try:
            r = subprocess.run([node_, str(tmp), base, p["url"], cod], capture_output=True, text=True, timeout=400, cwd=str(ROOT))
        finally:
            tmp.unlink(missing_ok=True)
    if r.returncode:
        return False, r.stderr[-400:]
    m = json.loads(r.stdout.strip().splitlines()[-1])
    bad = []
    for k in ("light", "dark", "phone"):
        if m[k]["h1"] != 1 or m[k]["hs"]:
            bad.append((k, m[k]))
    if m["nav"] != [f"#{p['url']}", DP.name(p)]:
        bad.append(("formation page link", m["nav"]))
    # owner, 2026-12-18 (« Lancer le lot N ainsi que tes recommandations sauf le 9 »): the search shows paid schools by default:
    # the map link lists the page's n formations and the new ones it counts (PR 288), none said « masquées »
    paid = p["payants"]
    if m["carte"][0] != str(p["n"] + p["nouvelles"]) or m["carte"][1] is not None:
        bad.append(("map", m["carte"], p["n"], paid))
    href, strong, text, foot, fits = m["dip"]
    if href != f"#{p['url']}" or not strong.startswith(DP.name(p)) or not foot or not fits:
        bad.append(("search line", m["dip"]))
    if "en montre" in text:                  # every formation of the page is shown: nothing to explain
        bad.append(("search line count", text))
    if m["errs"]:
        bad.append(("errors", m["errs"][:2]))
    return not bad, f"{p['url']}: map {m['carte']}; line {strong!r}; problems {bad[:3]}"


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
    if c._con is not None:
        c._con.close()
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
