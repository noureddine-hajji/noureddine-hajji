"""Red team of audit 11, PR 8 (owner, 2026-12-25): what a search engine reads.

    python scripts/redteam_google11.py [--db data/suptracker.duckdb] [--real] [--browser]

GO1 titles: the formation and its town first, no two formations of a town alike (whole towns re-read), the words are the ministry's, and
    the median beginning is short
GO2 the 2026 figures of the server page are the reports' and the fiches' own, re-read in plain SQL; the year in the title is the one shown;
    a fiche's 0 or 1 proposal is said in words
GO3 a formation off the newest map leaves the results, a new one enters them; previews stay out
GO4 /lps: every Licence Portail Santé of the map, once, with a link; Parcoursup's rules word for word, the same as the app's; no rate; the
    PASS and L.AS pages lead to it
GO5 hostile names are escaped on the pages this PR writes
GO6 the app keeps the title of the page a search engine opened, then names the next ones; it knows /lps
GO7 browser: the title after loading, the LPS page on a phone
GO8 mutants, in memory
GO9 the owner's proof for Google Search Console is served at the root exactly as Google gave it, and is not a page of the sitemap
GO10 (sprint 12.3) every page type of the sitemap: an access rate is never printed without the site's caveat, in the same card on a
    formation's page; a page type this check does not know fails it (--real: every new formation with a rate, and a sample of the others)
"""
from __future__ import annotations

import argparse
import html
import json
import os
import random
import re
import statistics
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

FILES = {"js": "static/app.js", "seo": "seo.py", "lps": "lps.py", "nouvelle": "nouvelle.py", "api": "api.py", "diplomes": "diplomes.py", "academies": "academies.py"}
OFFICIEL = ROOT / "data" / "sources" / "Comment accéder aux études de santé _ La Licence Portail Santé (LPS) _ Parcoursup.html"
HOSTILE = '"><img src=x onerror=alert(1)></script>'
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db, real, browser=False, **src):
        self.db, self.real, self.browser = db, real, browser
        self.src = {k: src.get(k) or apitext.chemin(ROOT / "suptracker" / p).read_text(encoding="utf-8") for k, p in FILES.items()}
        self.js, self.bref = self.src["js"], False                    # bref: a mutant's run reads fewer pages
        self.con = duckdb.connect(str(db), read_only=True) if real else None
        self._m = {}

    def mod(self, name):
        """The module as this context holds it; seo.py reads this context's lps.py and nouvelle.py, not the ones on disk."""
        if name not in self._m:
            m = types.ModuleType(f"suptracker.{name}")
            m.__package__, m.__file__ = "suptracker", str(ROOT / "suptracker" / f"{name}.py")
            exec(compile(self.src[name], m.__file__, "exec"), m.__dict__)  # noqa: S102 - the repository's own code
            self._m[name] = m
        return self._m[name]


def node(prog):
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def top(js, name):
    i = re.search(rf"^(?:async )?function {name}\(", js, re.M).start()
    return js[i:js.index("\n}", i) + 2]


def plat(h):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).split())


def fr(x):
    return f"{x:.1f}".replace(".", ",").removesuffix(",0") + " %"


@check("GO1 titles: name and town first, unique, the ministry's words, short")
def go1(c: Ctx):
    S, bad = c.mod("seo"), []
    base = {"ville_etab": "Lyon 7e  Arrondissement", "g_ea_lib_vx": "Lycée X", "cod_aff_form": "12", "session": 2025}
    for lib, fili, want in (("BUT - Informatique", "BUT", "BUT Informatique à Lyon 7e"), ("BTS - Services - Tourisme", "BTS", "BTS Tourisme à Lyon 7e"),
                            ("BTS - Agricole - Gestion forestière", "BTS", "BTS Agricole - Gestion forestière à Lyon 7e"),
                            ("Licence - Gestion - Parcours Gestion et management", "Licence", "Licence Gestion et management à Lyon 7e"),
                            ("Licence - Droit - Parcours Droit-économie", "Licence", "Licence Droit-économie à Lyon 7e"),
                            ("Licence - Lettres - Parcours Lettresque", "Licence", "Licence Lettres - Parcours Lettresque à Lyon 7e"),
                            ("Licence - Parcours d'Accès Spécifique Santé (PASS)", "PASS", "PASS à Lyon 7e"),
                            ("Licence - Portail Droit", "Licence_Las", "L.AS Portail Droit à Lyon 7e"),
                            ("Formation d'ingénieur Bac + 5 - Bac général", "Ecole d'Ingénieur", "Lycée X - ingénieur Bac + 5 - Bac général à Lyon 7e")):
        got = S.titre_debut({**base, "lib_for_voe_ins": lib, "fili": fili}, 0)
        if got != want:
            bad.append((want, got))
    if c.real and not bad:
        last = S.latest_session(c.con)
        towns = [t for (t,) in c.con.execute("SELECT ville_etab FROM core.formation_year WHERE session = ? GROUP BY 1 HAVING count(*) > 25 ORDER BY count(*) DESC", [last]).fetchall()]
        pick = towns[:2] + random.Random(11).sample(towns[2:], 6)
        cur = c.con.execute("""SELECT cod_aff_form, session, g_ea_lib_vx, lib_for_voe_ins, fil_lib_voe_acc, detail_forma, fili, ville_etab, (SELECT arg_max(nom_long, carto_session)
            FROM core.cartographie k WHERE k.cod_aff_form = f.cod_aff_form) AS nom_long FROM core.formation_year f WHERE session = ? AND list_contains(?, ville_etab)""", [last, pick])
        cols, vus, n = [d[0] for d in cur.description], {}, []
        for row in cur.fetchall():
            r = dict(zip(cols, row))
            r["titre_niveau"] = S.titre_niveau(c.con, r)
            t = S.formation_title(r)
            if t.lower() in vus:
                bad.append(("two formations, one title", r["cod_aff_form"], vus[t.lower()], t))
            vus[t.lower()] = r["cod_aff_form"]
            n.append(t.index(" : taux d'accès"))
        if statistics.median(n) > 80:
            bad.append(("the rate starts too late", statistics.median(n)))
        N = c.mod("nouvelle")
        neuf = [S.nouvelle_title(N.vue(c.con, x), S.nouvelle_niveau(c.con, x)).lower() for x in N.par_code(c.con)]
        # how each came to the map, re-read in the export's own first sessions: a title never calls « nouveauté » a formation an
        # earlier map listed, nor one whose description says otherwise (Codex, PR 335: 823 titles did)
        une = dict(c.con.execute("SELECT cod_aff_form, premiere_session FROM core.carto_origine").fetchall())
        carte = max(une.values())
        dits = {"nouveauté": 0, "ouverte en": 0, "formation Parcoursup": 0}
        for x in N.par_code(c.con):
            v = N.vue(c.con, x)
            fin, texte = S.nouvelle_title(v).rsplit(" : ", 1)[1].split(" | ")[0], S.nouvelle_text(v)
            mot = next((k for k in dits if fin.startswith(k)), None)
            vrai = {"nouveauté": une[x] == carte and "formation nouvelle" in texte and fin == f"nouveauté {carte}",
                    "ouverte en": une[x] < carte and fin == f"ouverte en {une[x]}" and f"ouverte en {une[x]}" in texte,
                    "formation Parcoursup": fin == f"formation Parcoursup {carte}" and ("déjà sur Parcoursup" in texte or "nouveau code" in texte)}.get(mot)
            if not vrai:
                bad.append((x, fin, une[x], texte[-110:]))
            else:
                dits[mot] += 1
        if min(dits.values()) == 0:
            bad.append(("a kind never met", dits))
        if len(set(neuf)) != len(neuf):
            bad.append(("new formations alike", len(neuf) - len(set(neuf))))
        return not bad, f"{len(vus)} titles of {len(pick)} towns, {len(neuf)} new ones; {dits}; the rate starts at {statistics.median(n)}; {bad[:4]}"
    return not bad, str(bad[:4] or "names")


@check("GO2 the 2026 figures are the reports' and the fiches' own")
def go2(c: Ctx):
    S, bad = c.mod("seo"), []
    f = {"annee": 2026, "bacs": {"bg": {"candidats": 300, "classes": 90, "propositions": 90, "taux": 30.0}, "bt": {"candidats": 40, "classes": 0, "propositions": 0, "taux": 0.0},
                                 "bp": {"candidats": 12, "classes": 1, "propositions": 1, "taux": None}}}
    t = plat(S.fiche_suivante_html({"fiche_suivante": f}))
    if "Bac général : 30 % (300 candidats)" not in t or "Bac technologique : aucune proposition (40 candidats)" not in t \
            or "Bac professionnel : une seule proposition (12 candidats) · moins de 20 candidats : chiffre fragile" not in t or t.count("fragile") != 1 or " 0 %" in t or S.fiche_suivante_html({}) != "":
        bad.append(("the fiche's words", t[:200]))
    vus = 0
    if c.real:
        last = S.latest_session(c.con)
        rows = c.con.execute("""SELECT cod_aff_form, confirmes, en_position FROM core.rapport WHERE session = ? AND confirmes > 0 AND en_position <= confirmes
            AND cod_aff_form IN (SELECT cod_aff_form FROM core.formation_year WHERE session = ?) ORDER BY hash(cod_aff_form) LIMIT 40""", [last + 1, last]).fetchall()
        for cod, n, k in rows:
            r = S.formation(c.con, cod)
            corps, desc, titre = plat(S.formation_body(r)), S.formation_description(r), S.formation_title(r)
            taux = fr(round(100 * k / n, 1))
            if f"Taux d'accès {last + 1} {taux}" not in corps or f"taux d'accès {last + 1} : {taux}" not in desc:
                bad.append((cod, taux, desc[:160]))
            if not r["retiree"] and f"taux d'accès {last + 1}" not in titre:
                bad.append((cod, titre))
            if r["taux_acces_ens"] is not None and f"Taux d'accès {last} {fr(r['taux_acces_ens'])}" not in corps:
                bad.append((cod, "the ministry's own rate is gone"))
            for bac, cand, prop, tx in c.con.execute("SELECT bac, candidats, propositions, taux FROM core.fiche_profil WHERE cod_aff_form = ? AND annee = ? AND candidats > 0", [cod, last + 1]).fetchall():
                want = "aucune proposition" if prop == 0 else "une seule proposition" if prop == 1 else fr(tx) if tx is not None else "taux non publié"
                if f"{S.BAC_NAMES[bac]} : {want} (" not in corps:
                    bad.append((cod, bac, want))
            vus += 1
        # 27 December 2026: the first code alone left the map one day and the check said nothing any more: several, still on the map, with a rate
        sans = 0
        for (cod,) in c.con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND taux_acces_ens IS NOT NULL
                AND cod_aff_form NOT IN (SELECT cod_aff_form FROM core.rapport WHERE session = ?) ORDER BY hash(cod_aff_form) LIMIT 40""", [last, last + 1]).fetchall():
            r = S.formation(c.con, cod)
            if r["retiree"] or r.get("suivant"):
                continue
            sans += 1
            if f"accès {last + 1}" in S.formation_title(r):
                bad.append((cod, "a year without its figure"))
        if sans < 5:
            bad.append(("vacuous: formations without the next campaign's figure", sans))
    return not bad, f"{vus} pages; {bad[:4]}"


@check("GO3 withdrawn formations out of the results, new ones in")
def go3(c: Ctx):
    if not c.real:
        return True, "needs the warehouse"
    S, N, bad = c.mod("seo"), c.mod("nouvelle"), []
    from suptracker import carte_suivie as CS
    neuves, parties, plan = set(N.par_code(c.con)), set(CS.retirees(c.con)), S.sitemap_entries(c.con)
    codes = {p.removeprefix("/formation/") for p in plan if p.startswith("/formation/")}
    if neuves - codes or parties & codes or len(plan) != len(set(plan)) or "/" not in plan or "/lps" not in plan:
        bad.append(("sitemap", len(neuves - codes), len(parties & codes), len(plan) - len(set(plan))))
    for cod in sorted(parties)[:3]:
        r = S.formation(c.con, cod)
        if r and (r["indexable"] or (r["session"] == S.latest_session(c.con) and "absente de la carte" not in S.formation_title(r))):
            bad.append((cod, "withdrawn and still offered"))
    revues = [x for (x,) in c.con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year").fetchall() if x in neuves]
    for cod in revues:                                     # on the newest map again, without figures last year: listed AND indexed
        if not S.formation(c.con, cod)["indexable"]:
            bad.append((cod, "in the sitemap and noindex"))
    route = c.src["api"][c.src["api"].index("def formation_page("):]
    route = route[:route.index("\n\n\n")]
    if '/formation/{cod}", True, None)' not in route or 'r["indexable"], SEO.formation_ld' not in route:
        bad.append("the route's own flag")
    old = os.environ.get("VERCEL_ENV")
    try:
        os.environ["VERCEL_ENV"] = "preview"
        if "noindex" not in S.head_tags("t", "d", "https://x/", True, None):
            bad.append("a preview is indexed")
    finally:
        os.environ.pop("VERCEL_ENV") if old is None else os.environ.__setitem__("VERCEL_ENV", old)
    return not bad, f"{len(neuves)} new in, {len(parties)} out; {bad[:4]}"


@check("GO4 every Licence Portail Santé once, Parcoursup's rules word for word, no rate")
def go4(c: Ctx):
    L, S, bad = c.mod("lps"), c.mod("seo"), []
    app = re.findall(r'\["([^"]+)",\s*"([^"]+)"\]', c.js[c.js.index("const LPS_REGLES = "):c.js.index("const lpsRegles")])
    if [tuple(x) for x in app] != [tuple(x) for x in L.REGLES] or len(app) != 6:
        bad.append("the server's rules are not the app's")
    norm = lambda s: " ".join(html.unescape(s).replace("’", "'").replace("\u00a0", " ").split())  # noqa: E731
    page = norm(re.sub(r"<[^>]+>", "", OFFICIEL.read_text(encoding="utf-8", errors="ignore")))
    bad += [("not Parcoursup's words", b[:50]) for _, b in L.REGLES if norm(b) not in page]
    for f, lien in (("PASS", True), ("Licence_Las", True), ("Licence", False)):
        if ('href="/lps"' in S.lps_lien({"fili": f})) != lien:
            bad.append((f, "link to /lps"))
    if "{lps_lien(r)}" not in c.src["seo"]:
        bad.append("no page leads to /lps")
    n = 0
    if c.real:
        ls = L.lignes(c.con)
        want = {x for (x,) in c.con.execute("""SELECT cod_aff_form FROM core.carto_nouvelle WHERE nom_long ILIKE 'Licence Portail Santé%' AND carto_session = (SELECT max(carto_session) FROM core.carto_nouvelle)""").fetchall()}
        b, n = L.body(ls), len(ls)
        liens = re.findall(r'href="/formation/(\d+)"', b)
        if sorted(liens) != sorted(want) or f"Voici les {n} de la carte" not in plat(b):
            bad.append(("the list", len(liens), len(want)))
        heads = re.findall(r"<h2>Académie ([^<]+)</h2>", b)
        if len(heads) != len(set(heads)) or b.count("<ul") != b.count("</ul>") or b.count("<section") != b.count("</section>"):
            bad.append(("académies", len(heads), len(set(heads))))
        if re.search(r"\d\s?%", plat(b)) or re.search(r"(?i)\bchances\b", plat(b)):
            bad.append("a rate or a chance")
        if len(L.description(ls)) > 320 or not L.title(ls).endswith("| SupCompass"):
            bad.append("head")
    return not bad, f"{n} LPS; {bad[:4]}"


@check("GO5 hostile names are escaped")
def go5(c: Ctx):
    S, L, bad = c.mod("seo"), c.mod("lps"), []
    n = {"cod_aff_form": HOSTILE, "etablissement": HOSTILE, "formation": "Licence Portail Santé - " + HOSTILE, "ville": HOSTILE, "academie": HOSTILE, "session_carte": 2027,
         "fiche_url": "https://x/" + HOSTILE, "paid": True}
    pages = {"new": S.nouvelle_body(n, [n], False), "lps": L.body([n]), "links": S.diplome_liens({"diplomes": [{"url": HOSTILE, "nom": HOSTILE}]}),
             "head": S.head_tags(S.nouvelle_title(n), S.nouvelle_text(n), "https://x/", True, L.ld([n], "https://x/", "https://x"))}
    for k, h in pages.items():
        if "<img" in h or '"><' in h.replace('"></script>', "").replace('""><', "") and HOSTILE in h or h.count("</script>") > (1 if k == "head" else 0):
            bad.append(k)
    return not bad, str(bad or "escaped")


@check("GO6 the app keeps the opened page's title, then names the next")
def go6(c: Ctx):
    prog = r"""
let a11yFirst = true, routeBackTo = null, routeBackI = null, routeDe = null; const HOME_TITLE = "Accueil"; const fraisFill = () => {}; const listeArrive = () => false, listePerdue = () => {};
const h1 = { dataset: { title: "BUT · IUT" }, textContent: "IUT", hasAttribute: () => true, focus() {} };
const $view = { querySelector: () => h1 }; const document = { title: "", getElementById: () => null }; let location = {};
""" + top(c.js, "pathRoute") + "\n" + top(c.js, "a11yAfterRoute") + r"""
const out = [];
for (const [path, hash] of [["/formation/12", ""], ["/lps", ""], ["/", "#/f/12"]]) {
  a11yFirst = true; location = { pathname: path, hash }; document.title = "titre du serveur"; a11yAfterRoute(); out.push(document.title); a11yAfterRoute(); out.push(document.title);
}
process.stdout.write(JSON.stringify([out, pathRoute("/lps", ""), pathRoute("/lps/", ""), pathRoute("/lps/x", "")]));"""
    o = node(prog)
    s, a = "titre du serveur", "BUT · IUT — SupCompass"
    bad = [] if o == [[s, a, s, a, a, a], "/lps", "/lps", None] else [o]
    if 'if (a === "lps") return await viewLps();' not in c.js or 'if (!pathRoute(location.pathname, location.hash)) document.title = "Fiche formation' not in c.js:
        bad.append("the route, or the title while it loads")
    return not bad, str(bad or "kept on landing, named after")


BROWSER = r"""
const { chromium } = require('playwright');
(async () => {
  const base = process.argv[1], b = await chromium.launch(), out = { errs: [] };
  const p = await (await b.newContext({ viewport: { width: 390, height: 844 }, locale: 'fr-FR' })).newPage(); p.on('pageerror', (e) => out.errs.push(String(e)));
  const brut = async (u) => /<title>([^<]*)/.exec(await (await fetch(base + u)).text())[1].replace(/&#x27;/g, "'").replace(/&amp;/g, '&');
  out.want = await brut('/formation/8279'); await p.goto(base + '/formation/8279'); await p.waitForSelector('h1[data-title]'); await p.waitForTimeout(500); out.got = await p.title();
  await p.evaluate(() => { location.hash = '#/carte'; }); await p.waitForTimeout(1200); out.next = await p.title();
  out.lpsWant = await brut('/lps'); await p.goto(base + '/lps'); await p.waitForTimeout(1200); out.lps = await p.title();
  out.large = await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth); out.n = await p.locator('[data-seo="lps"] a[href^="/formation/"]').count();
  await p.screenshot({ path: process.argv[2] + '/lps.png' });
  await p.goto(base + '/#/lps'); await p.waitForSelector('[data-seo="lps"]'); out.app = await p.title();
  await b.close(); process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""


def servi(db):
    """The page on this warehouse, on a free port, without the audience store."""
    import socket
    import subprocess
    import tempfile
    import time
    import urllib.request
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT,
                           env={**os.environ, "SUPTRACKER_DB": str(db), "SUPTRACKER_ANALYTICS": "off"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=2)
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}", os.environ.get("GOOGLE_SHOTS") or tempfile.mkdtemp()],
                         capture_output=True, text=True, timeout=300, cwd=ROOT)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


@check("GO7 browser: the title after loading, the LPS page on a phone")
def go7(c: Ctx):
    if not (c.browser and c.real):
        return True, "skipped: needs --browser and --real"
    o = servi(c.db)
    ok = o["got"] == o["want"] and o["next"] != o["want"] and o["lps"] == o["lpsWant"] and "Licence Portail" in o["app"] and o["large"] and o["n"] > 100 and not o["errs"]
    return ok, str(o)[:600]


@check("GO9 the proof for Google Search Console, exactly as Google gave it")
def go9(c: Ctx):
    # the owner's file of 26 December 2026, 53 bytes, no line end: Google refuses the declaration when one character differs
    nom, texte = "google5a62cea0cce6a333.html", b"google-site-verification: google5a62cea0cce6a333.html"
    api, routes = c.src["api"], {}
    i = api.index("GOOGLE_PREUVE = ")
    bout = api[i:api.index("\n\n\n", api.index("def google_preuve", i))] if "\n\n\n" in api[api.index("def google_preuve", i):] else api[i:]
    app = types.SimpleNamespace(api_route=lambda chemin, methods, **_: lambda f: routes.setdefault(chemin, (methods, f)) and f)
    from starlette.responses import Response
    exec(bout, {"app": app, "Response": Response})  # noqa: S102  (this repository's own source, cut out)
    methods, f = routes.get("/" + nom, ([], None))
    r = f() if f else None
    bad = []
    if r is None or r.body != texte or r.status_code != 200 or not r.media_type.startswith("text/html") or not {"GET", "HEAD"} <= set(methods):
        bad.append(("the file", r and r.body, methods))
    from suptracker import cache as CACHE
    if (CACHE.policy("/" + nom) or ("",))[0] != CACHE.PAGE:
        bad.append("no cache policy")
    if c.real and any("google" in x for x in c.mod("seo").sitemap_entries(c.con)):
        bad.append("in the sitemap")
    return not bad, str(bad or "53 bytes, at the root")


CAVEAT = "Des résultats des campagnes passées, pas des chances d'admission."          # written here: the words the owner approved
RAPPORT = "Ce sont des résultats passés, pas des chances d'admission."                 # the jury report's own paragraph ends with it


LANGUE = re.compile(r"(?i)\b100\s?% (?:english|en anglais|anglais)\b")      # Parcoursup's own names: « Global Business Track (100% English) » is no rate


def sans_reserve(corps, par_carte):
    """The cards (or the whole page) that print an access rate and not the caveat."""
    blocs = re.split(r'(?=<section\b|<div class="card)', corps) if par_carte else [corps]
    textes = [LANGUE.sub(" ", plat(b).replace("’", "'")) for b in blocs]
    return [t[:120] for t in textes if re.search(r"(?i)taux d'accès", t) and re.search(r"\d\s?%", t) and CAVEAT not in t and not (par_carte and RAPPORT in t)]


def rendus(c):
    """(address, its body, card by card) of the pages of the sitemap, by the functions the routes call; an unknown address raises."""
    from suptracker import aide  # noqa: F401  (legal reads it)
    from suptracker import kit, legal, metiers, observatoire, rapports, vie
    S, N, L, D, A = c.mod("seo"), c.mod("nouvelle"), c.mod("lps"), c.mod("diplomes"), c.mod("academies")
    neuves, par, combien = N.par_code(c.con), {}, 5 if c.bref else 40
    seuls = {"/": lambda: S.home_body(2026), "/lps": lambda: L.body(L.lignes(c.con)), "/kit": kit.body,
             "/observatoire": lambda: S.observatoire_body(observatoire.build(c.con)), "/diplomes": lambda: D.index_body(D.catalogue(c.con)),
             "/academies": lambda: A.index_body(A.catalogue(c.con)),
             **{f"/{x}": (lambda x=x: legal.body(x)) for x in legal.SLUGS}, **{f"/{x}": (lambda x=x: S.seasonal_page(x, "https://x/")[1]) for x in S.SEASONAL_PAGES}}
    for p in S.sitemap_entries(c.con):
        t = p.split("/")[1] if p.count("/") > 1 else ""
        par.setdefault("nouvelle" if t == "formation" and p.split("/")[2] in neuves else t, []).append(p)
    taux = rapports.taux_suivants(c.con, sorted(neuves))
    for t, ps in par.items():
        if t == "nouvelle":                                       # all those with a rate, and a few without
            ps = [p for p in ps if p.split("/")[2] in taux][:combien if c.bref else None] + [p for p in ps if p.split("/")[2] not in taux][:combien]
        elif t:
            ps = sorted(ps, key=lambda p: hash_de(p))[:combien]
        for p in ps:
            x = p.split("/")[2:]
            if t == "nouvelle":
                r = S.formation(c.con, x[0])                      # the route's own choice: one the ministry published before keeps its formation page
                yield p, S.formation_body(r) if r else S.nouvelle_body({**N.vue(c.con, x[0]), "taux_suivant": taux.get(x[0])}, *N.voisines(c.con, x[0]), vie.frais_de(c.con, x[0])), True
            elif t == "formation":
                yield p, S.formation_body(S.formation(c.con, x[0])), True
            elif t == "metier":
                yield p, S.metier_body(metiers.detail(c.con, x[0])), False
            elif t == "diplome":
                yield p, D.body(D.page(c.con, *x)), False
            elif t == "academie":
                yield p, A.body(A.page(c.con, x[0])), False
            else:
                yield p, seuls[p](), False                        # KeyError: a page type nobody checked


def hash_de(p):
    import hashlib
    return hashlib.sha256(p.encode()).hexdigest()


@check("GO10 every page type: no access rate without the site's caveat beside it")
def go10(c: Ctx):
    S, bad = c.mod("seo"), []
    n = {"cod_aff_form": "1", "etablissement": "É", "formation": "BTS", "ville": "X", "academie": "Lyon", "session_carte": 2027, "arrivee": "nouvelle"}
    avec, sans = S.nouvelle_body({**n, "taux_suivant": {"taux": 41.5, "session": 2026}}), S.nouvelle_body(n)
    if S.CAVEAT != CAVEAT or f'<p class="muted small">{CAVEAT}</p>' not in avec or sans_reserve(avec, True) or CAVEAT in sans:
        bad.append(("a new formation", plat(avec)[-160:]))
    if len(sans_reserve(f'<section>Taux d’accès 2026 : 41 %</section><section>{CAVEAT}</section>', True)) != 1 or sans_reserve(f"<p>Taux d'accès 4 %</p>{CAVEAT}", False) \
            or sans_reserve("<p>Aucun taux d'accès. BBA (100% English)</p>", False) or not sans_reserve("<p>Taux d'accès 100 %. BBA (100% English)</p>", False):
        bad.append("the check itself is blind")
    vus = {}
    if c.real:
        for p, corps, cartes in rendus(c):
            k = p.split("/")[1] or "/"
            vus.setdefault(k, [0, 0])[0] += 1
            vus[k][1] += bool(re.search(r"(?i)taux d.accès[^%]*\d\s?%", plat(corps)))
            bad += [(p, x) for x in sans_reserve(corps, cartes)]
        if not c.bref and (vus["formation"][1] < 700 or vus["diplome"][1] < 30):
            bad.append(("vacuous", vus))
    return not bad, f"{sum(v[0] for v in vus.values())} pages of {len(vus)} types, {sum(v[1] for v in vus.values())} with a rate; {len(bad)} bad {bad[:3]}"


def mutants(c):
    def m_(s, a, b):
        assert s.count(a) >= 1, a
        return s.replace(a, b, 1)
    seo, js, lps = c.src["seo"], c.js, c.src["lps"]
    yield "GO1", "any repeated beginning", {"seo": m_(seo, "- [Pp]arcours \\1(?!\\w)", "- [Pp]arcours \\1")}
    yield "GO1", "PASS written in full", {"seo": m_(seo, 'if r.get("fili") == "PASS" and', "if False and")}
    yield "GO2", "0 % printed", {"seo": m_(seo, '"aucune proposition" if x["propositions"] == 0 else ', "")}
    yield "GO4", "a rule reworded", {"lps": m_(lps, "sans compensation possible.", "sans compensation.")}
    yield "GO4", "every licence linked", {"seo": m_(seo, 'if r.get("fili") in ("PASS", "Licence_Las") else ""\n\n\ndef diplome_liens', 'if r.get("fili") else ""\n\n\ndef diplome_liens')}
    yield "GO5", "a name unescaped", {"lps": m_(lps, '{e(discipline(n))}</a>', "{discipline(n)}</a>")}
    yield "GO5", "a neighbour unescaped", {"seo": m_(seo, '{esc(x["etablissement"])} · {esc(x["formation"])}</a>', '{x["etablissement"]}</a>')}
    yield "GO6", "the title replaced on landing", {"js": m_(js, "if (!(a11yFirst && pathRoute(location.pathname, location.hash))) document.title", "document.title")}
    yield "GO6", "/lps unknown", {"js": m_(js, 'if (/^\\/lps\\/?$/.test(pathname)) return "/lps";', "")}
    api = c.src["api"]
    yield "GO9", "a line end added", {"api": m_(api, '"google-site-verification: " + GOOGLE_PREUVE', '"google-site-verification: " + GOOGLE_PREUVE + "\\n"')}
    yield "GO9", "another address", {"api": m_(api, '"/" + GOOGLE_PREUVE', '"/verif/" + GOOGLE_PREUVE')}
    reserve = '<p class="muted small">{CAVEAT}</p>'
    yield "GO10", "a new formation's rate alone", {"seo": m_(seo, f"f'{reserve}' if sv else", "'' if sv else")}
    if not c.real:
        return
    yield "GO10", "L'essentiel without its caveat", {"seo": m_(seo, f"{{autre_calcul_html(r)}}{reserve}", "{autre_calcul_html(r)}")}
    yield "GO10", "the 2026 fiche without its caveat", {"seo": m_(seo, f"{{li}}</ul>{reserve}</section>') if li", "{li}</ul></section>') if li")}
    yield "GO10", "a diploma's page without its caveat", {"diplomes": m_(c.src["diplomes"], "<strong>{e(SEO.CAVEAT)}</strong> Taux", "Taux")}
    yield "GO10", "an access rate on an académie's page", {"academies": m_(c.src["academies"], "Cette page ne donne aucun taux d'accès.", "Taux d’accès moyen : 41 %.")}
    yield "GO10", "a page type nobody checks", {"seo": m_(seo, '+ ["/observatoire", "/kit"]', '+ ["/observatoire", "/kit", "/palmares"]')}
    yield "GO1", "the town's twins ignored", {"seo": m_(seo, "    if not autres:\n        return 0", "    return 0")}
    yield "GO1", "every new page called a novelty", {"seo": m_(seo, '"ouverte": f"ouverte en {n.get(\'depuis\')}", ', "")}
    yield "GO1", "a former one called a novelty", {"seo": m_(seo, '"deja": f"formation Parcoursup {n[\'session_carte\']}"', '"deja": f"nouveauté {n[\'session_carte\']}"')}
    yield "GO1", "new twins ignored", {"seo": m_(seo, "lambda: _niveaux(con)).get(cod, 2)", "lambda: _niveaux(con)).get(cod, 2) * 0")}
    yield "GO2", "the year without the figure", {"seo": m_(seo, 'return r["suivant"]["session"] if r.get("suivant") else r["session"]', 'return r["session"] + 1')}
    yield "GO2", "the ministry's rate replaced", {"seo": m_(seo, '{tile(f"Taux d\'accès {esc(r[\'session\'])}"', '{"" and tile(f"Taux d\'accès {esc(r[\'session\'])}"')}
    yield "GO3", "a withdrawn one indexed", {"seo": m_(seo, 'or cod in NV.par_code(con)) and not rec["retiree"]', "or cod in NV.par_code(con))")}
    yield "GO3", "back on the map, kept out of the results", {"seo": m_(seo, "(rec[\"session\"] == last or cod in NV.par_code(con))", "(rec[\"session\"] == last)")}
    yield "GO2", "a small count without its warning", {"seo": m_(seo, ' if x["candidats"] < 20 else ""', ' if False else ""')}
    yield "GO3", "the new ones left out", {"seo": m_(seo, '[f"/formation/{c}" for c in neuves]', "[]")}
    yield "GO3", "the route says noindex", {"api": m_(c.src["api"], '/formation/{cod}", True, None)', '/formation/{cod}", False, None)')}
    yield "GO4", "one LPS missing", {"lps": m_(lps, "    k = CA.sort_key\n", "    k = CA.sort_key\n    rows = rows[1:]\n")}


@check("GO8 every mutant is caught by the check it targets")
def go8(c: Ctx):
    fns, vus, rates = {n.split()[0]: f for n, f in CHECKS}, 0, []
    for cible, nom, over in mutants(c):
        try:
            x = Ctx(c.db, c.real, **{**c.src, **over})
            x.bref = True
            ok = fns[cible](x)[0]
        except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught)
            ok = False
        vus += 1
        if ok:
            rates.append((cible, nom))
    return not rates, f"{vus} mutants; survivors {rates}"


def run(db, real=False, browser=False):
    c, out = Ctx(db, real, browser), []
    for name, fn in CHECKS:
        try:
            ok, d = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
