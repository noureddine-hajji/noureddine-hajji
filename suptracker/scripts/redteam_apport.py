"""Red team of the texts that say what SupCompass adds and which years it holds (audit 10, PR 10, 24 December 2026).

The home said « 2022-2025 » alone while the pages lead with the 2026 figures the fiches publish; the calendar page held no date; no page
said why another site beside Parcoursup; the step after the profile led to an alphabetical list.

  AP1 the years: the server's home and the page's say the fiches' newer campaign only when the warehouse holds one, never a typed year
  AP2 the calendar page: exactly the official dates the site verified, the source linked; no date and no year when none can be read
  AP3 the next step after « Profil enregistré »: « Où je me situe » in terminale, the reorientation page otherwise
  AP4 three sites, three uses: the official ones named and linked, said to parents, teachers and in the kit; what SupCompass adds, at home
  AP5 no stale text: « mi-juin », « existent toujours », sentences of 30 words at most
  AP6 mutation test: every seeded bug is caught

    python scripts/redteam_apport.py
"""
from __future__ import annotations

import argparse
import re
import sys
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import redteam_robustesse as RB  # noqa: E402
from suptracker import calendrier as CALR, config, kit as KIT, profil_officiel as POF, seo as SEO  # noqa: E402

CHECKS = []
OFFICIELS = ("https://app.avenirs.onisep.fr/", "https://www.parcoursup.gouv.fr/")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self):
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text()


def txt(h: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", h))).strip()


class Con:
    """A warehouse whose latest ministry campaign is `latest` and whose fiches go up to `fiche`."""
    def __init__(self, latest, fiches):
        import duckdb
        self.c = duckdb.connect()
        self.c.execute("CREATE SCHEMA core; CREATE TABLE core.formation_year(session INT); CREATE TABLE core.fiche_profil(cod_aff_form TEXT, annee INT)")
        self.c.execute("INSERT INTO core.formation_year VALUES (?)", [latest])
        for a in fiches:
            self.c.execute("INSERT INTO core.fiche_profil VALUES ('1', ?)", [a])


@check("AP1 the years: the fiches' newer campaign said only when the warehouse holds one, on the server and in the page")
def ap1(c: Ctx):
    bad, last = [], max(config.YEARS)
    for fiches, want in (([last, last + 1], last + 1), ([last], None), ([], None), ([last - 1], None)):
        got = POF.recente(Con(last, fiches).c)
        if got != want:
            bad.append((fiches, got))
    for y in (None, last + 1):
        for h in (SEO.home_head("https://x.example/", y), SEO.home_body(y)):
            if (f"et ceux de {last + 1} quand les fiches les publient" in unescape(h)) != bool(y) or config.years_span() not in h:
                bad.append(("server", y))
    o = RB.node(RB.STUB + "\nlet META = null;\n" + "\n".join(RB.top(c.js, n) for n in ("recentTxt",)) + """
const out = []; for (const m of [null, {}, { recente: null }, { recente: 2041 }, { recente: "<img>" }]) { META = m; out.push(recentTxt()); }
process.stdout.write(JSON.stringify(out));""", {})
    if o is not None and (o[:3] != ["", "", ""] or o[3] != ", et ceux de 2041 quand les fiches les publient" or "<img" in o[4]):
        bad.append(("page", o))
    home = RB.top(c.js, "viewHome")
    if "${yearsSpan()}${recentTxt()}." not in home or re.search(r"\b20[2-9]\d\b", home):
        bad.append("the home types a year or forgets the newer campaign")
    return not bad, bad or "4 warehouses, server and page"


@check("AP2 the calendar page: exactly the verified official dates, the source linked; nothing when none can be read")
def ap2(c: Ctx):
    bad = []
    evs = [e for e in CALR.calendar()["evenements"] if e["verifie"]]
    head, body = SEO.seasonal_page("calendrier", "https://x.example/calendrier")
    mois = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
    lus = []
    for li in re.findall(r"<li><strong>([^<]+)</strong> : ([^<]+)</li>", body):
        ds = [f"{a}-{mois.index(m) + 1:02d}-{int(j.replace('er', '')):02d}" for j, m, a in re.findall(r"(\d+(?:er)?) (\S+) (\d{4})", unescape(li[0]))]
        lus.append((ds[0], ds[1] if len(ds) > 1 else None, unescape(li[1])))
    if lus != [(e["debut"], e["fin"], e["libelle"]) for e in evs]:
        bad.append(("dates", lus[:2]))
    if evs and (f"Calendrier Parcoursup {CALR.CAMPAGNE} :" not in head or 'href="https://www.parcoursup.gouv.fr/' not in body):
        bad.append("the campaign in the title, or the source")
    for slug in SEO.SEASONAL_PAGES:
        if slug != "calendrier" and "Les dates officielles" in SEO.seasonal_page(slug, "https://x/")[1]:
            bad.append((slug, "dates on another page"))
    vrai = CALR.calendar
    try:
        CALR.calendar = lambda *a: {**vrai(), "evenements": [{**e, "verifie": False, "debut": None, "fin": None} for e in vrai()["evenements"]]}
        head, body = SEO.seasonal_page("calendrier", "https://x.example/calendrier")
        if "Les dates officielles" in body or str(CALR.CAMPAGNE) in head:
            bad.append("dates said though none was read")
    finally:
        CALR.calendar = vrai
    return not bad, bad or f"{len(evs)} dates"


@check("AP3 the next step after the profile answers: « Où je me situe », or the reorientation page")
def ap3(c: Ctx):
    vp, s = RB.top(c.js, "viewProfil"), RB.top(c.js, "pfSuite")      # owner, 2026-12-30: buttons; the words and the drawing in tour6 SX1
    ok = ('const pas = isReo(p) ? [["#/reorientation", "Voir les formations"],' in s and ': [["#/parcours", "Voir où je me situe",' in s
          and 'href="${href}"' in s and "pfSuite(p, retour)" in vp)
    return ok, "wired" if ok else "the step leads elsewhere, or its words name another page"


@check("AP4 three sites, three uses: the official ones linked, for parents, teachers and the class; what SupCompass adds, at home")
def ap4(c: Ctx):
    bad, acc, home = [], RB.top(c.js, "viewAccompagner"), RB.top(c.js, "viewHome")
    i = acc.find("Quel site pour quoi faire ?")
    card = acc[i: acc.find("</section>", i)] if i > 0 else ""
    if [card.find(x) >= 0 for x in OFFICIELS] != [True, True] or not 0 < card.find("MonProjetSup") < card.find("SupCompass") < card.find("Candidater"):
        bad.append("the three sites")
    if "Sa fiche fait foi" not in card or card.count('rel="noopener"') != 2:
        bad.append("the fiche's authority, or an unsafe link")
    if "MonProjetSup" not in KIT.body() or "Parcoursup sert à candidater" not in KIT.body():
        bad.append("the kit")
    for where, h in (("page", home), ("server", SEO.home_body())):
        t = h[h.find("En plus de Parcoursup"):][:260]
        if not all(x in t for x in ("ans d'historique", "votre liste entière", "un plan B", "ce que deviennent les diplômés")):
            bad.append((where, "what SupCompass adds"))
    if "${fmt(metaYears().length)} ans d'historique" not in home or f"{len(config.YEARS)} ans d'historique" not in SEO.home_body():
        bad.append("the number of years is typed")
    return not bad, bad or "home, accompagner, kit"


@check("AP5 no stale text; sentences of 30 words at most")
def ap5(c: Ctx):
    bad = []
    pages = {s: SEO.seasonal_page(s, "https://x/")[1] for s in SEO.SEASONAL_PAGES}
    pages |= {"home": SEO.home_body(max(config.YEARS) + 1), "kit": KIT.body(), "cal": " ".join(CALR.SUR_SUPCOMPASS.values())}
    for k, h in pages.items():
        for x in ("mi-juin", "existent toujours"):
            if x in h:
                bad.append((k, x))
    i = c.js.find("Quel site pour quoi faire ?")
    said = [txt(pages["cal"]), txt(SEO.home_body(2041).split("</p>")[1]), txt(c.js[i: c.js.find("</section>", i)].replace("</li>", ". ")), txt(KIT.kit()["KIT_INTRO"])]
    for t in said:
        for s in re.split(r"(?<=[.!?])\s+", t):
            if len([w for w in s.split() if re.search(r"\w", w)]) > 30:
                bad.append(("long", s[:80]))
    return not bad, bad or f"{len(pages)} pages"


MUTANTS = [
    ("the newer campaign forgotten at home", "js", "${yearsSpan()}${recentTxt()}.", "${yearsSpan()}.", ap1),
    ("the newer campaign said without data", "js", "META && META.recente ?", "META ?", ap1),
    ("the campaign unescaped", "js", "et ceux de ${esc(META.recente)}", "et ceux de ${META.recente}", ap1),
    ("the step leads to the bare list", "js", ': [["#/parcours", "Voir où je me situe"', ': [["#/carte", "Voir où je me situe"', ap3),
    ("the adult sent to the bac's page", "js", '[["#/reorientation", "Voir les formations"]', '[["#/parcours", "Voir les formations"]', ap3),
    ("the number of years typed", "js", "${fmt(metaYears().length)} ans", "4 ans", ap4),
    ("the official site unlinked", "js", '<strong>Trouver des idées :</strong> <a href="https://app.avenirs.onisep.fr/"', '<strong>Trouver des idées :</strong> <a href="#"', ap4),
    ("the server says it always", SEO, "annees_txt", lambda r=None: f"{config.years_span()}, et ceux de {max(config.YEARS) + 1} quand les fiches les publient", ap1),
    ("the end of a period lost", SEO, "_jour", lambda iso: "1 janvier 2027", ap2),
    ("an unread date served", SEO, "calendrier_dates", lambda: "<h2>Les dates officielles</h2>", ap2),
    ("the ministry's own campaign read as newer", POF, "recente", lambda con: max(config.YEARS), ap1),
]


@check("AP6 mutation test: every seeded bug is caught")
def ap6(c: Ctx):
    missed = []
    for lab, where, a, b, target in MUTANTS:
        src = c.js
        if where == "js":
            if src.count(a) != 1:
                missed.append(f"{lab}: anchor found {src.count(a)} times")
                continue
            c.js = src.replace(a, b)
        else:
            kept = getattr(where, a)
            setattr(where, a, b)
        try:
            if target(c)[0]:
                missed.append(lab)
        finally:
            c.js = src
            if where != "js":
                setattr(where, a, kept)
    return not missed, missed or f"{len(MUTANTS)} seeded bugs caught"


def run(checks: set | None = None) -> list[dict]:
    c, out = Ctx(), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main() -> None:
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    res = run()
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"]))
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
