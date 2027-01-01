"""Red team of PR T9 (owner, 2026-12-03): the public pages before the 2027 map opens.

    python scripts/redteam_pages_publiques.py [--db PATH] [--real] [--checks PP1,PP2] [--browser]

  PP1 « Nos chiffres » names the next campaign's fiches: the map's opening date ONLY when the official calendar verifies it (« 1er »
      for the first day), else « à vérifier sur parcoursup.gouv.fr »; the « campagne précédente » paragraph only when the fiches' year
      is past the site's latest (config.YEARS, never a typed year: checked with config.YEARS patched); the « selon mon profil » block
      named as Parcoursup's tool, our zones as our own reading, « la fiche fait foi »; a failing calendar never breaks the page;
      sentences <= 30 words, no « doublette », « chance » only denied; the served page and /api/page carry it (real calendar)
  PP2 the kit has ONE source: kit.py's reading of KIT_INTRO / KIT_SESSIONS / KIT_ORDER = Node's evaluation of the same lines of
      app.js; the reader refuses anything outside its subset (identifier, number, single quote, template, operator); the server
      summary prints every session in order, every step, action and check line, escaped (hostile copy of app.js)
  PP3 /kit served: GET 200 and HEAD 200 without a body, one h1, indexable (no noindex), canonical on the production origin,
      LearningResource JSON-LD, the page cache policy, in the sitemap; the app maps /kit to its route (pathRoute, run by Node)
  PP4 richer formation pages: the jury report section = the formation's OWN cross-checked report of the PAGE's campaign (another
      session or an unchecked report = none), every row re-derived from core.rapport_doublette (label through the JS twin, rate =
      en_position / confirmes, counts), masked bacs said, a stacked table (stack-head, every figure cell labelled), the caveat and
      the source; « Qui sont les admis » = formation_year's published shares; names without double spaces; hostile labels escaped;
      `seo.rp_label` = app.js `rpLabel` (Node) on hand cases and every real label
  PP5 mutation test: every seeded bug in PP1-PP4 is caught by the check it targets
  PP6 (--browser): « Enregistrer mon profil » visible on the first phone screen, above the tab bar, and still visible after a scroll
      (Pixel 5, light and dark); /kit and a formation page read WITHOUT JavaScript show the kit's four sessions, its vigilance points and the report;
      0 JS errors, no horizontal scroll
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
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

from suptracker import calendrier as CALR  # noqa: E402
from suptracker import chiffres as CH  # noqa: E402
from suptracker import config  # noqa: E402
from suptracker import kit as KIT  # noqa: E402
from suptracker import seo as SEO  # noqa: E402

CHECKS = []
APP_JS = ROOT / "suptracker" / "static" / "app.js"
HOSTILE = '<script>alert("x")</script> & \'q\''
CHANCE = re.compile(r"(?i)\bchances?\b")
SAMPLE = 40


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


def node_json(prog: str, data=None):
    r = nodefile.run(["node", "-e", prog], input=json.dumps(data) if data is not None else None, capture_output=True, text=True,
                     timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def text_of(s: str) -> str:
    return H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s))).strip()


def sentences(t: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", t) if x.strip()]


@contextlib.contextmanager
def years(ys):
    saved = config.YEARS
    config.YEARS = list(ys)
    try:
        yield
    finally:
        config.YEARS = saved


# ------------------------------------------------------------------------------------------------------ PP1 Nos chiffres
def cal(camp, debut=None, verifie=True, key="carte"):
    ev = [{"key": key, "debut": debut, "verifie": verifie}] if debut else []
    return {"campagne": camp, "evenements": ev}


def _quand(iso: str, jour: str, camp) -> str:
    import datetime as _dt
    return (f"Depuis le {jour}, la carte des formations {camp} est ouverte sur Parcoursup." if iso <= _dt.date.today().isoformat()
            else f"Le {jour}, Parcoursup ouvre la carte des formations {camp}.")


@check("PP1 Nos chiffres: next campaign's fiches, date only when verified, years from config, the fiche prevails")
def pp1(c: Ctx):
    bad = []
    with years([2022, 2023, 2024, 2025]):
        a = CH.nouvelle_campagne(cal(2027, "2026-12-17"))
        if _quand("2026-12-17", "17 décembre 2026", 2027) not in a:
            bad.append("verified date not printed")
        # audit 8 tenth pass (prof m6): the tense follows today's date: a coming date « ouvre », a past one « est ouverte »
        fut, past = CH.nouvelle_campagne(cal(2027, "2099-12-17")), CH.nouvelle_campagne(cal(2027, "2000-12-17"))
        if "Le 17 décembre 2099, Parcoursup ouvre la carte des formations 2027." not in fut \
                or "Depuis le 17 décembre 2000, la carte des formations 2027 est ouverte sur Parcoursup." not in past:
            bad.append("the opening sentence's tense does not follow the date")
        t = text_of(a)
        for w in ("ceux de 2026", "s'arrêtent à 2025", "Nos zones lisent d'abord le taux d'accès de 2026", "Sinon, elles lisent celui de 2025", "« selon mon profil » est un outil de Parcoursup",
                  "lycéens de terminale seulement", "Chaque chiffre est affiché avec son année", "celui que ce bloc publie pour votre type de bac", "Si les deux ne disent pas la même chose, la fiche fait foi."):
            if w not in t:
                bad.append(f"missing « {w} »")
        if "Le 1er janvier 2099" not in CH.nouvelle_campagne(cal(2027, "2099-01-01")):      # a date to come for long: on 1 January 2027 the sentence said « Depuis le 1er »
            bad.append("first day not « 1er »")
        for name, cl in (("unverified", cal(2027, "2026-12-17", False)), ("no map event", cal(2027, "2026-12-17", key="voeux")),
                         ("no date", cal(2027))):
            o = CH.nouvelle_campagne(cl)
            if "est à vérifier sur parcoursup.gouv.fr" not in o or "17 décembre" in o:
                bad.append(f"{name}: date printed or not said à vérifier")
        if CH.nouvelle_campagne({}) or CH.nouvelle_campagne({"campagne": None}):
            bad.append("a section without a campaign")
    with years([2023, 2024, 2025, 2026]):
        o = CH.nouvelle_campagne(cal(2027, "2026-12-17"))
        if "campagne précédente" in o:
            bad.append("the fiches' year is published: no « précédente » paragraph expected")
    with years([2024, 2025, 2026, 2027]):
        o = text_of(CH.nouvelle_campagne(cal(2029, "2028-12-16")))
        if "s'arrêtent à 2027" not in o or "ceux de 2028" not in o:
            bad.append(f"years not read from config: {o[:160]}")
    saved = CALR.calendar
    try:
        def boom():
            raise OSError("no calendar")
        CALR.calendar = boom
        if CH.nouvelle_campagne() != "":
            bad.append("a failing calendar printed something")
        CH.page()
    except Exception as e:  # noqa: BLE001
        bad.append(f"a failing calendar broke the page: {e}")
    finally:
        CALR.calendar = saved
    page = CH.page()
    sec = page[page.index("<h2>Les fiches de la campagne"):] if "<h2>Les fiches de la campagne" in page else ""
    sec = sec[:sec.index("<p>En cas de doute")] if "<p>En cas de doute" in sec else sec
    if not sec:
        bad.append("section absent from the page")
    t = text_of(sec)
    long_ = [s for s in sentences(t) if len(s.split()) > 30]
    if long_:
        bad.append(f"sentences > 30 words {long_[:1]}")
    if re.search(r"(?i)doublette", text_of(page)):
        bad.append("« doublette » in the page")
    for s in sentences(text_of(page)):
        if CHANCE.search(s) and not re.search(r"(?i)\b(pas|jamais|ne|aucune?|sans)\b", s):
            bad.append(f"chance not denied: {s[:80]}")
    if "Le bloc « selon mon profil » de la fiche et nos repères ne sont pas calculés de la même façon." not in page:
        bad.append("the list does not name the block")
    # the real calendar: the date printed exactly when verified
    try:
        real = CALR.calendar()
    except Exception:  # noqa: BLE001
        real = {}
    ev = next((e for e in real.get("evenements") or [] if e.get("key") == "carte"), None)
    if real.get("campagne") and ev and ev.get("verifie") and ev.get("debut"):
        want = _quand(str(ev["debut"])[:10], CH.fr_day(ev["debut"]), real["campagne"])
        if want not in page:
            bad.append(f"real verified date missing: {want}")
    import redteam_seo as RS
    served = ""
    with RS.client(c.db) as (cl, _api):
        served = cl.get("/nos-chiffres").text + json.dumps(cl.get("/api/page/nos-chiffres").json(), ensure_ascii=False)
    if served.count("Les fiches de la campagne") < 2 and sec:
        bad.append("section not served at /nos-chiffres and /api/page/nos-chiffres")
    return not bad, f"verified / unverified / years patched / failing calendar; real map event {ev and ev.get('debut')}; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ PP2 kit, one source
NODE_KIT = r"""
const src = require('fs').readFileSync(process.argv[1] || 0, 'utf8');
const a = src.indexOf('\nconst KIT_INTRO = '), b = src.indexOf('\nconst KIT_ORDER = ');
const e = src.indexOf('\n', src.indexOf('];', b));
const f = new Function(src.slice(a, e) + '\nreturn {KIT_INTRO, KIT_SESSIONS, KIT_VIGILANCE, KIT_AVANT, KIT_LIRE, KIT_APRES, KIT_ETAB, KIT_SIMULATEUR, KIT_ORDER};');
process.stdout.write(JSON.stringify(f()));
"""


def node_kit(path: Path) -> dict:
    r = nodefile.run(["node", "-e", NODE_KIT, str(path)], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


FOREIGN = ['{a: foo}', '{a: 1}', "{a: 'x'}", '{a: `x`}', '["a" + "b"]', '[f()]', '{a: "x", ...b}', '{a: -"x"}']


@check("PP2 kit: kit.py reads the same literals as Node, refuses anything outside its subset, prints every session escaped")
def pp2(c: Ctx):
    bad = []
    k, n = KIT.kit(APP_JS), node_kit(APP_JS)
    if k != n:
        bad.append("kit.py reading differs from Node's evaluation")
    for lit in FOREIGN:
        try:
            KIT._to_json(lit)
            bad.append(f"accepted {lit}")
        except (ValueError, AttributeError):
            pass
    body = KIT.body(APP_JS)
    order = [body.find(f"<h2>{H.escape(n['KIT_SESSIONS'][s]['titre'])}</h2>") for s in n["KIT_ORDER"]]
    if len(n["KIT_ORDER"]) != 4 or -1 in order or order != sorted(order):
        bad.append(f"sessions missing or out of order {order}")
    for s in n["KIT_ORDER"]:
        x = n["KIT_SESSIONS"][s]
        lines = [f"{d} · {t}" for d, t, _ in x["steps"]] + [st for _, _, st in x["steps"]] + x["actions"] + x["check"] + [x["quand"]]
        miss = [ln for ln in lines if H.escape(ln) not in body]
        if miss:
            bad.append(f"{s}: lines missing {miss[:1]}")
        if len(x["actions"]) != 3:
            bad.append(f"{s}: {len(x['actions'])} actions")
    if H.escape(n["KIT_INTRO"]) not in body or body.count("<h1>") != 1:
        bad.append("intro or h1")
    t = text_of(body)
    if [s for s in sentences(t) if CHANCE.search(s) and " pas des chances" not in s and "jamais" not in s]:
        bad.append("chance not denied")
    if re.search(r"\b\d+(?:[,.]\d+)?\s?%", t):
        bad.append("a figure in the kit")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "app.js"
        src = c.js
        i = src.index("const KIT_INTRO = ")
        j = src.index('";\n', i)
        p.write_text(src[:i] + "const KIT_INTRO = " + json.dumps(HOSTILE) + src[j + 1:])
        hb = KIT.body(p)
        if "<script>alert" in hb or H.escape(HOSTILE) not in hb or KIT.kit(p)["KIT_INTRO"] != node_kit(p)["KIT_INTRO"]:
            bad.append("hostile intro not escaped or read otherwise")
    return not bad, f"{len(n['KIT_ORDER'])} sessions, {len(FOREIGN)} foreign literals refused; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ PP3 /kit served
NODE_ROUTE = r"""
const src = require('fs').readFileSync(process.argv[1], 'utf8');
const a = src.indexOf('function pathRoute('), b = src.indexOf('\n}\n', a) + 2;
const pathRoute = new Function(src.slice(a, b) + '\nreturn pathRoute;')();
process.stdout.write(JSON.stringify([["/kit", ""], ["/kit/", ""], ["/kits", ""], ["/kit", "#/voeux"]].map(([p, h]) => pathRoute(p, h))));
"""


@check("PP3 /kit served: GET/HEAD, one h1, indexable, canonical, JSON-LD, page cache, sitemap, the app's router")
def pp3(c: Ctx):
    import redteam_seo as RS
    from suptracker import cache as CACHE
    bad = []
    with RS.client(c.db) as (cl, _api):
        r = cl.get("/kit", headers={"host": "supcompass.test"})
        h = cl.head("/kit")
        sm = cl.get("/sitemap.xml").text
    t = r.text
    if r.status_code != 200 or h.status_code != 200 or h.content:
        bad.append(f"status {r.status_code} / HEAD {h.status_code} {len(h.content)} bytes")
    if 'data-seo="kit"' not in t or t.count("<h1") != 1:
        bad.append("server summary or h1")
    if "noindex" in t:
        bad.append("noindex")
    if '<link rel="canonical" href="https://supcompass.test/kit">' not in t:
        bad.append("canonical")
    if '"LearningResource"' not in t:
        bad.append("JSON-LD")
    pol = CACHE.policy("/kit")
    cc = r.headers.get("cache-control", "")
    if not pol or pol[0] != CACHE.PAGE or cc != CACHE.PAGE:
        bad.append(f"cache {cc} / policy {pol}")
    if "<loc>https://supcompass.test/kit</loc>" not in sm:
        bad.append("not in the sitemap")
    if shutil.which("node"):
        r2 = nodefile.run(["node", "-e", NODE_ROUTE, str(APP_JS)], capture_output=True, text=True, timeout=60)
        got = json.loads(r2.stdout) if not r2.returncode else r2.stderr[-200:]
        if got != ["/kit", "/kit", None, None]:
            bad.append(f"pathRoute {got}")
    if 'if (r === "kit")' not in c.js and "kit: viewKit" not in c.js and "viewKit(" not in c.js:
        bad.append("no kit view in the app")
    return not bad, f"cache-control {cc!r}; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ PP4 formation pages
ROW = re.compile(r'<tr><td>(.*?)</td><td class="num" data-label="Taux d’accès">(.*?)</td><td class="num" data-label="Candidats">'
                 r'(.*?) sur (.*?)</td></tr>')
BACS = {"bg": "Bac général", "bt": "Bac technologique", "bp": "Bac professionnel"}
LABELS = ["Autres doublettes", "autres doublettes", "Msgn/ RH & Mathématiques", "STMG Msgn/ Gestion et finance",
          "Msgn/ Mercatique · Droit", "L''Antiquité", "Mathématiques & SES", "Autres doublettes x", "", None, HOSTILE]


def fr(x, pct=False):
    """An independent French formatter: thousands with a narrow no-break space, one decimal with a comma."""
    if x is None:
        return "—"
    if float(x).is_integer():
        s = f"{int(x):,}".replace(",", "\u202f")              # the app's toLocaleString("fr-FR"): a narrow no-break space
    else:
        s = f"{x:.1f}".replace(".", ",")
    return s + (" %" if pct else "")


def section(page: str, head: str) -> str:
    i = page.find(head)
    return page[i:page.index("</section>", i)] if i >= 0 else ""


def rp_label_js(labels: list) -> list:
    src = APP_JS.read_text()
    line = next(ln for ln in src.splitlines() if ln.startswith("const rpLabel = "))
    return node_json(line + "\nconst xs = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                     "process.stdout.write(JSON.stringify(xs.map(rpLabel)));", labels)


def report_ok(con, cod: str, page: str) -> list[str]:
    """The report section re-derived from the warehouse's own tables (not through rapports.for_formation)."""
    bad = []
    s = con.execute("SELECT max(session) FROM core.formation_year WHERE cod_aff_form = ?", [cod]).fetchone()[0]
    rep = con.execute("SELECT confirmes, en_position, recoupe FROM core.rapport WHERE cod_aff_form = ? AND session = ?", [cod, s]).fetchone()
    sec = section(page, "<h2>Le rapport public du jury")
    if not rep or not rep[2]:
        return ["a report section without a checked report of the page's campaign"] if sec else []
    if not sec:
        return ["checked report of the page's campaign not shown"]
    if f"campagne {s}</h2>" not in sec or "pas des chances d'admission" not in sec or "voir le rapport" not in sec:
        bad.append("campaign, caveat or source")
    if rep[0] and f"{fr(rep[1])} candidats sur {fr(rep[0])} ayant confirmé" not in sec:
        bad.append("total")
    rows = con.execute("""SELECT bac, libelle, confirmes, en_position FROM core.rapport_doublette WHERE cod_aff_form = ? AND session = ?
                          ORDER BY bac, rang""", [cod, s]).fetchall()
    masked = {b for (b,) in con.execute("SELECT bac FROM core.rapport_masque WHERE cod_aff_form = ? AND session = ?", [cod, s]).fetchall()}
    got = ROW.findall(sec)
    labs = rp_label_js([r[1] for r in rows]) if rows else []
    want = [(H.escape(lab), fr(None if not cf or p is None else round(100 * p / cf, 1), True), fr(p), fr(cf))
            for (_, _, cf, p), lab in zip(rows, labs)]
    order = sorted(zip(rows, want), key=lambda z: ("bg", "bt", "bp").index(z[0][0]))
    if [g for g in got] != [w for _, w in order]:
        bad.append(f"rows differ: {got[:1]} vs {[w for _, w in order][:1]}")
    for b in masked - {r[0] for r in rows}:
        if f"{BACS[b]} : pas de ligne dans le rapport du jury" not in sec:
            bad.append(f"masked {b} not said")
    for tb in re.findall(r"<table[^>]*>.*?</table>", sec, flags=re.S):
        if 'class="stack"' not in tb or '<tr class="stack-head">' not in tb or "<caption" not in tb:
            bad.append("table not stacked")
        if re.search(r'<td class="num">', tb):
            bad.append("figure cell without data-label")
    return bad


def admis_ok(con, cod: str, page: str) -> list[str]:
    s = con.execute("SELECT max(session) FROM core.formation_year WHERE cod_aff_form = ?", [cod]).fetchone()[0]
    a = con.execute("""SELECT acc_neobac, pct_bg, pct_bt, pct_bp, pct_sansmention, pct_ab, pct_b, pct_tb, pct_tbf FROM core.formation_year
                       WHERE cod_aff_form = ? AND session = ?""", [cod, s]).fetchone()
    sec = section(page, "<h2>Qui sont les admis")
    if not a or not a[0] or all(v is None for v in a[1:]):
        return ["admits section with no published share"] if sec else []
    if not sec or f"campagne {s}</h2>" not in sec or f"Parmi les {fr(a[0])} nouveaux bacheliers admis" not in sec:
        return ["admits section missing or headcount"]
    bad = []
    names = ["bac général", "bac technologique", "bac professionnel", "sans mention", "assez bien", "bien", "très bien",
             "très bien avec félicitations"]
    for n, v in zip(names, a[1:]):
        if v is not None and not re.search(rf"(?:^|[ :·>]){re.escape(n)} {re.escape(fr(v, True))}(?:<| ·)", sec):
            bad.append(f"{n} {v}")
    return bad


def crafted(cod="1", session=2025, rp=None):
    base = {"cod_aff_form": cod, "session": session, "g_ea_lib_vx": HOSTILE, "lib_for_voe_ins": HOSTILE, "fil_lib_voe_acc": "BTS",
            "lib_comp_voe_ins": "", "ville_etab": "Ville", "acad_mies": "Lyon", "contrat_etab": "Public", "select_form": "formation sélective", "taux_acces_ens": 50.0, "acc_tot": 10, "capa_fin": 20,
            "indexable": True, "metiers": [], "related": [], "admis": {"acc_neobac": 10, "pct_bg": 50.0, "pct_bt": 50.0, "pct_bp": 0.0,
            "pct_sansmention": None, "pct_ab": 20.0, "pct_b": 30.0, "pct_tb": 50.0, "pct_tbf": 0.0}, "rapport": rp}
    return base


@check("PP4 formation pages: own checked report of the page's campaign re-derived, admits as published, names tidied, escaped")
def pp4(c: Ctx):
    bad = []
    # rp_label twin, hand cases + every real label
    try:
        con = duckdb.connect(str(c.db), read_only=True)
    except Exception as e:  # noqa: BLE001
        return False, f"no warehouse: {e}"
    try:
        has_rp = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='core' AND table_name='rapport'").fetchone()[0]
        labels = LABELS + ([x for (x,) in con.execute("SELECT DISTINCT libelle FROM core.rapport_doublette ORDER BY 1").fetchall()]
                           if has_rp else [])
        if [SEO.rp_label(x) for x in labels] != rp_label_js(labels):
            bad.append("seo.rp_label differs from app.js rpLabel")
        # rapport_of: the page's campaign only, checked only (for_formation falls back to the latest report)
        from suptracker import rapports as RP
        saved = RP.for_formation
        try:
            for name, fake, want in (("other session", {"session": 2024, "recoupe": True}, None),
                                     ("unchecked", {"session": 2025, "recoupe": False}, None),
                                     ("own", {"session": 2025, "recoupe": True}, True)):
                RP.for_formation = lambda *a, f=fake, **k: dict(f)
                got = SEO.rapport_of(con, "1", 2025)
                if (got is None) != (want is None):
                    bad.append(f"rapport_of {name}: {got}")
        finally:
            RP.for_formation = saved
        # crafted: hostile labels escaped, masked bac said, concours sentence, stacked table
        rp = {"session": 2025, "recoupe": True, "confirmes": 100, "en_position": 40, "capture": "20250701120000", "source": "archive",
              "archive": "https://web.archive.org/web/x/y", "concours": True, "masques": ["bp"],
              "doublettes": {"bg": [{"libelle": HOSTILE, "confirmes": 80, "en_position": 30, "taux": 37.5}],
                             "bt": [{"libelle": "Msgn/ RH", "confirmes": 20, "en_position": 10, "taux": 50.0}]}}
        page = SEO.formation_body(crafted(rp=rp))
        if "<script>alert" in page or page.count(H.escape(HOSTILE)) < 2:
            bad.append("hostile strings raw")
        sec = section(page, "<h2>Le rapport public du jury")
        for w in ("Bac professionnel : pas de ligne dans le rapport du jury", "commun à plusieurs formations d'un même concours", "Management (RH)",
                  "37,5 %", "40 candidats sur 100", "01/07/2025", "pas des chances d'admission"):
            if w not in sec:
                bad.append(f"crafted: missing {w}")
        if SEO.formation_body(crafted(rp=None)).count("Le rapport public du jury"):
            bad.append("a report section without a report")
        noshare = crafted()
        noshare["admis"] = {"acc_neobac": 0}
        if "Qui sont les admis" in SEO.formation_body(noshare):
            bad.append("admits section with no new bacheliers")
        if not has_rp:
            return not bad, f"crafted only (no report table); problems {bad[:4]}"
        # real (or the given warehouse): a sample of checked reports, every masked case, names with double spaces
        s = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        codes = [x for (x,) in con.execute("""SELECT cod_aff_form FROM core.rapport WHERE session = ? AND recoupe
                 ORDER BY hash(cod_aff_form), cod_aff_form LIMIT ?""", [s, SAMPLE]).fetchall()]
        codes += [x for (x,) in con.execute("""SELECT DISTINCT m.cod_aff_form FROM core.rapport_masque m JOIN core.rapport r USING
                  (cod_aff_form, session) WHERE m.session = ? AND r.recoupe ORDER BY 1 LIMIT 5""", [s]).fetchall()]
        codes += [x for (x,) in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND cod_aff_form NOT IN
                  (SELECT cod_aff_form FROM core.rapport WHERE session = ? AND recoupe) ORDER BY hash(cod_aff_form) LIMIT 5""", [s, s]).fetchall()]
        old = con.execute("""SELECT r.cod_aff_form FROM core.rapport r WHERE r.recoupe AND r.session < ? AND r.cod_aff_form NOT IN
                  (SELECT cod_aff_form FROM core.rapport WHERE session = ?) AND r.cod_aff_form IN (SELECT cod_aff_form FROM
                  core.formation_year WHERE session = ?) LIMIT 3""", [s, s, s]).fetchall()
        codes += [x for (x,) in old]
        dbl = [x for (x,) in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND (g_ea_lib_vx LIKE '%  %'
               OR lib_for_voe_ins LIKE '%  %' OR fil_lib_voe_acc LIKE '%  %') ORDER BY 1 LIMIT 5""", [s]).fetchall()]
        n_rep = 0
        for cod in dict.fromkeys(codes + dbl):
            r = SEO.formation(con, cod)
            if r is None:
                continue
            body = SEO.formation_body(r)
            n_rep += "<h2>Le rapport public du jury" in body
            bad += [f"{cod}: {x}" for x in report_ok(con, cod, body) + admis_ok(con, cod, body)]
            raw = con.execute("""SELECT g_ea_lib_vx, lib_for_voe_ins, fil_lib_voe_acc FROM core.formation_year WHERE cod_aff_form = ?
                                     AND session = ?""", [cod, r["session"]]).fetchone()
            for x in raw or ():
                if isinstance(x, str) and "  " in x and (SEO.esc(x) in body or SEO.esc(" ".join(x.split())) not in body + SEO.esc(r["fil_lib_voe_acc"] or "")):
                    bad.append(f"{cod}: a name printed with its double spaces")
        if c.real and (not n_rep or not dbl):
            bad.append(f"real data: {n_rep} report sections, {len(dbl)} names with double spaces")
        if c.real and old and any("<h2>Le rapport public du jury" in SEO.formation_body(SEO.formation(con, x)) for (x,) in old):
            bad.append("an older campaign's report shown")
    finally:
        con.close()
    return not bad, f"{len(labels)} labels twin-checked; {n_rep} report sections re-derived; {len(dbl)} double-space names; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ PP5 mutation test
CH_MUT = [
    ("unverified date printed", 'if ev and ev.get("verifie") and ev.get("debut") else', 'if ev and ev.get("debut") else'),
    ("first day without « 1er »", "{'1er' if d.day == 1 else d.day}", "{d.day}"),
    ("site's year typed", "latest = config.YEARS[-1]", "latest = 2025"),
    ("the fiche no longer prevails", "Si les deux ne disent pas la même chose, la fiche fait foi.", ""),
    ("section left off the page", "{nouvelle_campagne()}\n", ""),
    ("previous-campaign paragraph always", 'if camp - 1 > latest else ""', 'if True else ""'),
]
KIT_MUT = [
    ("intro unescaped", "<p>{esc(k['KIT_INTRO'])}</p>", "<p>{k['KIT_INTRO']}</p>"),
    ("a session dropped", 'for key in k["KIT_ORDER"]:', 'for key in k["KIT_ORDER"][:-1]:'),
    ("foreign identifier accepted", 'if not re.match(r"\\s*:", lit[j + len(k):]):', "if False:"),
    ("check list dropped", '<h3>Avant de partir</h3><ul class="kit-check">{check}</ul>', ""),
]
SEO_MUT = [
    ("rate from another column", 'data-label="Taux d’accès">{esc(pct(x["taux"]))}', 'data-label="Taux d’accès">{esc(pct(x["en_position"]))}'),
    ("another session's report", 'rp["session"] == session and rp["recoupe"]', 'rp["recoupe"]'),
    ("unchecked report", 'rp["session"] == session and rp["recoupe"]', 'rp["session"] == session'),
    ("masked bacs silent", 'if b in (rp.get("masques") or []):', "if False:"),
    ("label unescaped", '{esc(rp_label(x["libelle"]))}', '{rp_label(x["libelle"])}'),
    ("figure cell unlabelled", '<td class="num" data-label="Candidats">', '<td class="num">'),
    ("admits shares swapped", '(("bg", "bac général"), ("bt", "bac technologique")', '(("bt", "bac général"), ("bg", "bac technologique")'),
    ("names not tidied", "rec[k] = tidy(rec[k])", "rec[k] = rec[k]"),
    ("related names not tidied", "dict(cod=c, etab=t(e), ville=t(v), label=t(lb))", "dict(cod=c, etab=e, ville=v, label=lb)"),
    ("rp_label twin broken", '"Autres paires de spécialités", s)', '"Autres doublettes", s)'),
    ("report caveat dropped", "f'<p class=\"muted small\">{RP_CAVEAT}</p>", "f'"),
    ("kit out of the sitemap", '["/observatoire", "/kit"]', '["/observatoire"]'),
]
API_MUT = [("kit noindex", "KIT.description(), url, True, KIT.ld(url))", "KIT.description(), url, False, KIT.ld(url))")]


@check("PP5 mutation test: every seeded bug in PP1-PP4 is caught by the check it targets")
def pp5(c: Ctx):
    global CH, KIT, SEO
    import redteam_seo as RS
    from suptracker import api
    missed = []
    pkg = ROOT / "suptracker"

    def trial(name, modname, path, old, new, put, fns):
        m = RS.mutated(f"suptracker._mutpp_{modname}", path, old, new)
        if m is None:
            missed.append(f"{name} (anchor gone)")
            return
        undo = put(m)
        try:
            if all(_ok(fn, c) for fn in fns):
                missed.append(name)
        finally:
            undo()
            sys.modules.pop(f"suptracker._mutpp_{modname}", None)

    def put_ch(m):
        global CH
        o, CH = CH, m
        from suptracker import legal
        lo = getattr(legal, "CH", None)
        if lo is not None:
            legal.CH = m

        def undo():
            global CH
            CH = o
            if lo is not None:
                legal.CH = lo
        return undo

    def put_kit(m):
        global KIT
        o, oa, KIT = KIT, api.KIT, m
        api.KIT = m

        def undo():
            global KIT
            KIT = o
            api.KIT = oa
        return undo

    def put_seo(m):
        global SEO
        o, oa, SEO = SEO, api.SEO, m
        api.SEO = m

        def undo():
            global SEO
            SEO = o
            api.SEO = oa
        return undo

    def put_api(m):
        o = sys.modules["suptracker.api"]
        sys.modules["suptracker.api"] = m
        RS.API = m

        def undo():
            sys.modules["suptracker.api"] = o
            RS.API = None
        return undo

    for name, old, new in CH_MUT:
        trial(name, "chiffres", pkg / "chiffres.py", old, new, put_ch, [pp1])
    for name, old, new in KIT_MUT:
        trial(name, "kit", pkg / "kit.py", old, new, put_kit, [pp2, pp3])
    for name, old, new in SEO_MUT:
        trial(name, "seo", pkg / "seo.py", old, new, put_seo, [pp3, pp4])
    for name, old, new in API_MUT:
        trial(name, "api", apitext.API, old, new, put_api, [pp3])
    n = len(CH_MUT) + len(KIT_MUT) + len(SEO_MUT) + len(API_MUT)
    return not missed, f"{n - len(missed)}/{n} mutants caught" + (f"; missed {missed}" if missed else "")


def _ok(fn, c) -> bool:
    try:
        return bool(fn(c)[0])
    except Exception:  # noqa: BLE001  a crash is not a catch
        return True


# ------------------------------------------------------------------------------------------------------ PP6 browser
BROWSER = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const [base, cod] = process.argv.slice(2);
  const b = await chromium.launch(); const errs = []; const out = {};
  for (const cs of ['light', 'dark']) {
    const ctx = await b.newContext({ ...devices['Pixel 5'], colorScheme: cs });
    const p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(cs + ' ' + e.message));
    await p.goto(base + '/#/profil'); await p.waitForSelector('#pf .pf-saved button', { timeout: 60000 }); await p.waitForTimeout(800);
    const m = () => p.evaluate(() => { const r = document.querySelector('#pf .pf-saved button').getBoundingClientRect();
      const t = document.querySelector('.tabbar'); const tb = t && getComputedStyle(t).display !== 'none' ? t.getBoundingClientRect().top : innerHeight;
      return { top: r.top, bottom: r.bottom, tab: tb, hs: document.documentElement.scrollWidth > document.documentElement.clientWidth }; });
    const a = await m(); await p.evaluate(() => scrollBy(0, 900)); await p.waitForTimeout(300); const z = await m();
    out[cs] = { a, z }; await ctx.close();
  }
  const nojs = await b.newContext({ javaScriptEnabled: false, viewport: { width: 390, height: 800 } });
  const q = await nojs.newPage();
  await q.goto(base + '/kit'); out.kit = await q.evaluate(() => [document.querySelectorAll('[data-seo="kit"] h2').length,
    (document.querySelector('h1') || {}).textContent, document.documentElement.scrollWidth > document.documentElement.clientWidth]);
  if (cod) { await q.goto(base + '/formation/' + cod); out.f = await q.evaluate(() => [!!Array.from(document.querySelectorAll('h2')).find((h) => /rapport public du jury/.test(h.textContent)),
    document.querySelectorAll('table.stack tr.stack-head').length, document.documentElement.scrollWidth > document.documentElement.clientWidth]); }
  out.errs = errs; console.log(JSON.stringify(out)); await b.close();
})();
"""


@check("PP6 browser (--browser): save button on the first phone screen and while scrolling; /kit and a formation page without JS")
def pp6(c: Ctx):
    node_ = shutil.which("node")
    if not c.browser or not node_:
        return True, "skipped (no --browser)"
    con = duckdb.connect(str(c.db), read_only=True)
    try:
        cod = con.execute("""SELECT r.cod_aff_form FROM core.rapport r JOIN core.formation_year f USING (cod_aff_form, session)
            WHERE r.recoupe AND r.session = (SELECT max(session) FROM core.formation_year) ORDER BY hash(r.cod_aff_form) LIMIT 1""").fetchone()
        cod = cod[0] if cod else ""
    except Exception:  # noqa: BLE001
        cod = ""
    finally:
        con.close()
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
        tmp = Path(__file__).with_name(f".pp6_{port}.js")
        tmp.write_text(BROWSER)
        try:
            r = subprocess.run([node_, str(tmp), f"http://127.0.0.1:{port}", cod], capture_output=True, text=True, timeout=300, cwd=str(ROOT))
        finally:
            tmp.unlink(missing_ok=True)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-300:]
    m = json.loads(r.stdout.strip().splitlines()[-1])
    bad = []
    for cs in ("light", "dark"):
        for when in ("a", "z"):
            o = m[cs][when]
            if o["top"] < 0 or o["bottom"] > o["tab"] or o["hs"]:
                bad.append((cs, when, o))
    if m["kit"][0] != 9 or m["kit"][2]:                   # before, four sessions, a line read in three sentences, vigilance, after, the school (sprint 6)
        bad.append(("kit without JS", m["kit"]))
    if cod and (not m["f"][0] or not m["f"][1] or m["f"][2]):
        bad.append(("formation without JS", cod, m["f"]))
    if m["errs"]:
        bad.append(("errors", m["errs"][:2]))
    return not bad, f"light {m['light']['a']}; kit {m['kit']}; formation {cod} {m.get('f')}; problems {bad[:3]}"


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
