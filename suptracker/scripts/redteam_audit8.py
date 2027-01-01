"""Red team of the audit 8 fixes (2026-12-14, score 78.9 on the audit's own grid): what the five testers read wrong.

    python scripts/redteam_audit8.py [--checks AU1,AU2]

  AU1 Plan B prints the rate its zone was read on (tauxZone, with zoneAxisNote), never the older route estimate the row still
      carries (Yanis: « accès estimé 96 % » beside a zone read on 64 %); the zone's own badge (an uncertain sécurité named so:
      Inès); the admits' position of Mes vœux and Compléter (cartePosFigure over vxPos, the average's position kept by
      planBLocal: Léa read 76,1-78 % there and 76,6-77,4 % everywhere else)
  AU2 the search card names a formation's own reading (« Hors-profil », « Indéterminé »…) instead of « Autre ou non situé »
  AU3 the shared list (#/liste) and the one-page list share ONE zone summary (upZonesHtml: counts, « N solide(s), M incertaine(s) »
      named like the badges, the « aucune sécurité » alert); the shared list says what each zone was read on and prints the
      profile's figure (upFig)
  AU4 the kit, the parents' page and the next steps say « sécurité solide », the alert's own word, wherever they ask for a sécurité
  AU5 « sécurité solide » is defined on the rate the zone reads (« le taux retenu »); L'essentiel's zone tile prints that rate
  AU6 the profile's figure says its counts are CANDIDATES classed high enough (« 864 candidats sur 1 514 classés assez haut »),
      and the line under the card's two figures says « une part de candidats et une part d'admis »
  AU7 adults: the IFSI route outside Parcoursup is not narrowed to care workers; a student who changes course has an official
      entry (service-public F31063, read by the aides workflow); « Je me réoriente » hides paid formations by default and says
      how many; an apprenticeship search says the estimate is the school route's; « Mon profil » says what is sent outside
      terminale; the apprentice pay's summary quotes the 18-20 and the oldest age columns to an adult (lot B, AB5); Mes vœux links « Mon profil »
  AU8 routing and wording: an unknown info page and a later unknown job say « introuvable » in their own words; plurals on the
      job page; no file path in the glossary; the quality page calls the denominator checks' gaps expected; readable type names on
      the interests page; a no-JavaScript line; the formation tabs scroll on a very low screen (the search keeps its focus: lot 1, PR 11)
  AU9 the owner's decisions of 2026-12-14: the « aucune sécurité » alert explains why for a bac without a mention (from
      ZONE_RULES, never a figure of ours); « Compléter ma liste » reads « Economie » with « Economie et gestion » and a double
      licence under each of its disciplines (voeux.filiere_keys, run here; on the real warehouse a Lyon list gets Saint-Étienne)
  AU10 mutation test: every seeded bug is caught by the check it targets
  AU12 the average among the admits of the student's own bac (lire's position_serie) on every page, a fragile count said
  AU13 the shared list in the third person, whole-bac figures named so, the kit's shared computer, an adult's calendar lines
  AU14 focus ring, scroll padding under the fixed bars, no « n<10 », the money block links the adults' block
  AU11 money has a door (owner, 2026-12-14): « Financer ses études » first on the help page, naming the formation's cost tab as the
      page names it, then the official pages the aids workflow reads (aides.PAGES), each by the page's own stored title
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
DB = ROOT / "data" / "suptracker.duckdb"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, **over):
        self.js = over.get("js", (STATIC / "app.js").read_text())
        self.css = over.get("css", (STATIC / "style.css").read_text())
        self.html = over.get("html", (STATIC / "index.html").read_text())
        self.voeux = over.get("voeux", (PKG / "voeux.py").read_text())
        self.seo = over.get("seo", (PKG / "seo.py").read_text())
        self.aide = over.get("aide", (PKG / "aide.py").read_text())
        self.real = over.get("real", True)


def body(js: str, name: str) -> str:
    """The text of a top-level function or const, up to the next top-level declaration."""
    m = re.search(rf"^(?:async function|function|const|let) {re.escape(name)}\b", js, re.M)
    if not m:
        return ""
    nxt = re.search(r"^(?:async function|function|const|let|//) ", js[m.end():], re.M)
    return js[m.start(): m.end() + (nxt.start() if nxt else len(js))]


def fn_body(js: str, name: str) -> str:
    """A whole top-level function: from its line to the next top-level declaration or comment (column 0)."""
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(", js, re.M)
    if not m:
        return ""
    nxt = re.search(r"^(?:async function|function|const|let|class|//) ", js[m.end():], re.M)
    return js[m.start(): m.end() + (nxt.start() if nxt else len(js))]


@check("AU1 Plan B: the zone's rate, the zone's own badge, the position every other page prints")
def au1(c: Ctx):
    pb, loc = fn_body(c.js, "loadPlanB"), fn_body(c.js, "planBLocal")
    bad = []
    if ": pct1(tauxZone(a))}${pbEstim(a)}" not in pb or "fmt(a.taux_acces_ens)" in pb:
        bad.append("a row's rate is not the zone's")
    if "taux retenu pour la zone ${d.target.taux_zone_source ? ficheTxt(d.target.taux_zone_source) : pct1(tauxZone(d.target))}" not in pb or "fmt(d.target.taux_acces_ens)" in pb:
        bad.append("the target's rate is not the zone's")
    if "${zoneBadgeOf(a)}" not in pb or "zoneBadge(a.zone, false" in pb:
        bad.append("an uncertain reading drawn as a plain zone")
    if "${zoneAxisNote(a)}" not in pb or "${zoneAxisNote(d.target, null, false, true)}" not in pb:
        bad.append("the rate's source is not said")
    if "${cartePosFigure(vxPos(a, local), false, serie)}" not in pb or "a.bounds ?" in pb:
        bad.append("the position is not Mes vœux's")
    if 'const pbPosHead = local ? "Admis sous votre moyenne" : "Admis avec votre mention ou moins";' not in pb:
        bad.append("the position's head differs from Mes vœux's")
    if "position_moyenne: a._pm" not in loc:
        bad.append("planBLocal drops the average's position")
    return not bad, f"{len(bad)} problems {bad}"


@check("AU2 the search card names the formation's own reading")
def au2(c: Ctx):
    card, badge = fn_body(c.js, "carteCard"), body(c.js, "carteZoneBadge")
    bad = []
    if 'z === "autre" ? carteZoneBadge(f.zone, CARTE_OTHER.label' not in card:
        bad.append("the card's « autre » badge ignores the formation's zone")
    if "zone && ZONES[zone] ? zoneBadge(zone" not in badge:
        bad.append("carteZoneBadge no longer names a known zone")
    return not bad, f"{len(bad)} problems {bad}"


@check("AU3 one zone summary for the shared list and the one-page list, the zone's rate and the profile's figure")
def au3(c: Ctx):
    li, up, z = fn_body(c.js, "viewListe"), fn_body(c.js, "viewUnePage"), fn_body(c.js, "upZonesHtml")
    bad = []
    if "upZonesHtml(d.lecture, d.voeux, prof)" not in li:
        bad.append("the shared list has no zone summary")
    if "upZonesHtml(L, d.voeux, prof, seules)" not in up:
        bad.append("the one-page list draws its own summary")
    if "${zoneAxisNote(v)}" not in li:
        bad.append("the shared list does not say what a zone was read on")
    if "upFig(v, prof, false)" not in li:
        bad.append("the shared list has no profile figure")
    for w in ("solide", "(dont ${fmt(sure)} solide", "securite_sure", 'm.code === "aucune_securite"', "Aucun vœu de sécurité solide"):
        if w not in z:
            bad.append(("summary", w))
    return not bad, f"{len(bad)} problems {bad}"


KIT_FNS = ("KIT_SESSIONS", "viewAccompagner", "NEXT_STEPS", "viewKit")


@check("AU4 the kit, the parents' page and the next steps ask for a « sécurité solide »")
def au4(c: Ctx):
    bad = []
    for n in KIT_FNS:
        t = fn_body(c.js, n) or body(c.js, n)
        for m in re.finditer(r"vœux? de sécurité(?! solide)", t):
            ctx = t[max(0, m.start() - 40): m.end() + 20]
            if "cible" in ctx or "ambitieux" in ctx:      # a zone's name among the three (« vœu de sécurité, cible ou ambitieux »)
                continue
            bad.append((n, ctx))
    return not bad, f"{len(bad)} problems {bad[:4]}"


@check("AU5 « sécurité solide » defined on the rate retained; L'essentiel's zone tile prints that rate")
def au5(c: Ctx):
    d, t = fn_body(c.js, "solideDef"), fn_body(c.js, "fillZoneTile")
    bad = []
    if "le taux retenu pour votre profil atteignait au moins" not in d or "Le taux retenu est celui de vos deux spécialités" not in d:
        bad.append("the definition names the official rate")
    if t.count("${zoneTauxTxt(target)}") < 4:
        bad.append("the tile does not print the zone's rate")
    if "ficheTxt(t.taux_zone_source)" not in body(c.js, "zoneTauxTxt") or "pct1(x.taux)" not in body(c.js, "ficheTxt"):
        bad.append("zoneTauxTxt reads another rate")
    return not bad, f"{len(bad)} problems {bad}"


@check("AU6 the profile's counts are candidates classed high enough; the line under the card names both shares")
def au6(c: Ctx):
    bad = []
    if 'candidat${Number(v.rapport.en_position) > 1 ? "s" : ""} sur ${fmt(v.rapport.confirmes)} classés assez haut' not in fn_body(c.js, "dblParts"):
        bad.append("dblParts")
    if 'candidat${Number(r.en_position) > 1 ? "s" : ""} sur ${fmt(r.confirmes)} classés assez haut' not in fn_body(c.js, "voieFigure"):
        bad.append("voieFigure")
    if 'candidat${Number(pr.en_position) > 1 ? "s" : ""} sur ${fmt(pr.confirmes)} classés assez haut' not in body(c.js, "PR_SOURCE"):
        bad.append("PR_SOURCE")
    if "Une part de candidats et une part d'admis" not in body(c.js, "CARTE_NOT_CHANCE") or "chances" not in body(c.js, "CARTE_NOT_CHANCE"):
        bad.append("CARTE_NOT_CHANCE")
    return not bad, f"{len(bad)} problems {bad}"


@check("AU7 adults: IFSI route, student reorientation, paid hidden, school route said, profile text, apprentice pay, profile link")
def au7(c: Ctx):
    bad = []
    if "dans le soin" in fn_body(c.js, "ifsiFpcCard"):
        bad.append("IFSI: the route narrowed to care workers")
    ns = {}
    exec(compile(c.aide.split("\ndef esc(")[0].replace("from __future__ import annotations", ""), "aide", "exec"), ns)
    ent = next((s for s in ns["ADULTES"] if s["id"] == "etudiant"), None)
    if not ent or not any(x["url"].endswith("/F31063") for x in ent["liens"]) or not any(k.endswith("/F31063") for k in ns["ADULTES_TITRES"]):
        bad.append("no entry for a student who changes course")
    reo = fn_body(c.js, "viewReorientation")
    if "kept.filter((f) => withPaid || !isPaid(f))" not in reo or 'id="rpaid"' not in reo or "withPaid = true; gardeFocus(draw()," not in reo:
        bad.append("« Je me réoriente » shows paid formations by default")
    if ("${r.src}${REO_VOIE_SCOLAIRE}" not in fn_body(c.js, "carteProfil") or "voie scolaire" not in body(c.js, "REO_VOIE_SCOLAIRE")
            or 'typeof ctx.app === "function" ? ctx.app() : null' not in fn_body(c.js, "carteProfil")
            or 'app: () => (carteWantsApp() && typeof RECO !== "undefined" && RECO && RECO.app ? RECO.app : null)' not in c.js):
        bad.append("an apprenticeship search reads the school route's figure as its own")
    if "Hors terminale, pour lire votre liste, la page envoie seulement les codes des formations" not in fn_body(c.js, "viewProfil"):
        bad.append("« Mon profil » tells an adult the page sends a bac")
    ap = fn_body(c.js, "appOfficiel")
    passed = ('apprentiCard(d.apprenti, isReo(store.get("profile", null)))' in c.js
              and 'appVoeuxCard(d, cal, isReo(store.get("profile", null)))' in c.js and c.js.count("appOfficiel(") == c.js.count(", false, adulte)}") + 1)
    if "const parts = adulte ? [...new Set([i18, iLast])]" not in ap or not passed:
        bad.append("the pay summary quotes the 18-20 column to an adult")
    if '<a href="#/profil">Modifier dans « Mon profil »</a>' not in fn_body(c.js, "viewVoeuxReo"):
        bad.append("Mes vœux sends an adult to « Je me réoriente » to edit the situation")
    return not bad, f"{len(bad)} problems {bad}"


@check("AU8 routing and wording: not-found pages, plurals, glossary, quality, type names, no-JS line, low screen")
def au8(c: Ctx):
    bad = []
    if "return viewIntrouvable(NF_WHAT.info)" not in fn_body(c.js, "viewInfo") or 'slug = "a-propos"' in fn_body(c.js, "viewInfo"):
        bad.append("an unknown info page opens « À propos »")
    if "routedOnce ? null :" not in fn_body(c.js, "route"):
        bad.append("a later route keeps the previous 404 sentence")
    if re.search(r"formation\(s\)|voie\(s\)|diplôme\(s\)", c.seo):
        bad.append("« (s) » plurals on the job page")
    if any("s.role" in fn_body(c.js, f) for f in ("viewGlossaire", "sourceLi", "viewQualite")):
        bad.append("the glossary or the list of sources prints repository paths")
    if "écart attendu : ce contrôle compare à un autre total" not in fn_body(c.js, "verificationCard"):
        bad.append("the quality page calls an expected gap an inconsistency")
    if "esc(famNom(fam[2]))" not in fn_body(c.js, "interetsFamille") or '"BTS")' not in body(c.js, "famNom"):
        bad.append("raw type names on the interests page")
    if "<noscript>" not in c.html or "/nos-chiffres" not in c.html[c.html.find("<noscript>"):c.html.find("</noscript>")]:
        bad.append("no line without JavaScript")
    if not re.search(r"@media \(max-height: 450px\) \{\s*\.tabs \{ position: static; \}", c.css):
        bad.append("the tab bar stays sticky on a very low screen")
    return not bad, f"{len(bad)} problems {bad}"


def _filiere_ns(src: str) -> dict:
    a = src.index("FILIERE_ALIAS = ")
    b = src.index("\ndef related_filieres(")
    ns = {"re": re}
    exec(src[a:b], ns)
    return ns


@check("AU9 owner's decisions: the alert says why without a mention; Compléter reads related filières")
def au9(c: Ctx):
    bad = []
    n = fn_body(c.js, "vxSansMentionNote")
    if '["sansmention", "rattrapage"].includes(p.mention)' not in n or "ZONE_RULES.securite_cdf * 100" not in n or "!isReo(raw)" not in n:
        bad.append("the no-mention note")
    # sprint 13.1: under « Pourquoi ? », in the alert's own box
    if '[esc(ouvertPasFilet(L, vx)), placesPrioNote(vx), vxSansMentionNote(), vxVoieNote()]' not in fn_body(c.js, "vxPourquoi") or "${vxPourquoi(L, vx, true)}" not in fn_body(c.js, "vxAlerte") \
            or 'm.code === "aucune_securite" ? vxAlerte(L, vx, peu)' not in fn_body(c.js, "vxMessages"):
        bad.append("the note is not under the alert")
    ns = _filiere_ns(c.voeux)
    k = ns["filiere_keys"]
    singles = {"Economie", "Economie et gestion", "Droit", "Mathématiques"}
    if k("Economie", singles) != k("Economie et gestion", singles):
        bad.append("« Economie » apart from « Economie et gestion »")
    if k("Droit, Economie", singles) != {"Droit", "Economie et gestion"}:
        bad.append(("a double licence", k("Droit, Economie", singles)))
    if k("Préparation, Parcours Economie- Finance", singles) != {"Préparation, Parcours Economie- Finance"}:
        bad.append("a label with a comma that is not a double licence is split")
    if 'f["filiere"] not in rel' not in c.voeux or c.voeux.count('f["filiere"] != fil') != 0:
        bad.append("Compléter still compares one label")
    if c.real and DB.exists():
        import duckdb
        import importlib.util
        spec = importlib.util.spec_from_file_location("suptracker.voeux", PKG / "voeux.py")
        con = duckdb.connect(str(DB), read_only=True)
        try:
            if c.voeux == (PKG / "voeux.py").read_text():
                from suptracker import voeux as V
                d = V.completer(con, ["35453", "35342"], serie="bg", dkey=None, mention="ab", academie="Lyon")
                labs = {x.get("filiere") for fl in d["filieres"] for x in fl["formations"]}
                if d["needed"] and "Economie" not in labs:
                    bad.append(("real: no « Economie » suggestion for a Lyon « Economie et gestion » list", sorted(labs)))
        finally:
            con.close()
        del spec
    return not bad, f"{len(bad)} problems {bad}"


def _aide_ns(aide_src: str) -> dict:
    ns = {"__name__": "aide_rt"}
    exec(compile(aide_src.replace("from __future__ import annotations", "").replace("from .aides import PAGES", "from suptracker.aides import PAGES"),
                 "aide", "exec"), ns)
    return ns


@check("AU11 money has a door: « Financer ses études » first on the help page, the cost tab named as the page names it, official pages by their own titles")
def au11(c: Ctx):
    from suptracker import aides as AIDS
    bad = []
    ns = _aide_ns(c.aide)
    page = ns["page"]()
    i, j = page.find('id="aide-financer"'), page.find('class="aide-service"')
    if i < 0 or not (0 <= i < j) or "<h2>Financer ses études</h2>" not in page:
        bad.append("the block is missing or not before the services")
    tab = re.search(r'\["cout", "([^"]+)"', c.js)
    if not tab or f"« {tab.group(1)} »" not in ns["FINANCER_INTRO"]:
        bad.append(("the cost tab is not named as the formation page names it", tab and tab.group(1)))
    if len(ns["FINANCER"]) < 3:
        bad.append("fewer than three official pages")
    for x in ns["FINANCER"]:
        url = AIDS.PAGES.get(x["page"])
        if not url or not re.match(r"^https://(www\.service-public\.gouv\.fr|www\.etudiant\.gouv\.fr)/", url):
            bad.append(("not an official page the aids workflow reads", x))
            continue
        if f'href="{url}"' not in page:
            bad.append(("link not printed", url))
        f = ROOT / "data" / "aides" / AIDS._file(url)
        title = f.read_text().split(" | ", 1)[0].strip() if f.exists() else None
        if title != x["titre"]:
            bad.append(("the link's text is not the page's own title", x["titre"], title))
    return not bad, f"{len(bad)} problems {bad}"


@check("AU12 the average is placed among the admits of the student's OWN bac wherever the page has that reading (lire keeps "
       "position_serie, the search card, L'essentiel, Mes vœux, Plan B and the one-page list print it), a fragile count is said, "
       "and the tile's explanation names « Admis sous votre moyenne » when an average is given")
def au12(c: Ctx):
    js, bad = c.js, []
    lire = fn_body(js, "lire")
    if "position_serie: r.sp && su ?" not in lire:
        bad.append("lire drops the series position")
    if "p = x.position_serie || x.position" not in fn_body(js, "cartePosition"):
        bad.append("the search card reads every bac's position")
    if "_pm: r.position_serie ?" not in js:
        bad.append("Mes vœux reads every bac's position")
    if "serie: !!p.serie" not in fn_body(js, "vxPos"):
        bad.append("Mes vœux does not say whose admits")
    if "const POS_FRAGILE_N = 30;" not in js or "pos.n < POS_FRAGILE_N" not in js:
        bad.append("no fragile threshold")
    if "${posFragile(pos)}${estimTag" not in fn_body(js, "cartePosFigure"):
        bad.append("the figure hides a fragile count")
    if 'estimTag("", false, true)}${posFragile(pos)}' not in js:
        bad.append("L'essentiel hides a fragile count")
    if "const posTxt = duo && isNum(lectureOf(prof).g) ? POS_EXPLAIN_MOY : POS_EXPLAIN;" not in js:
        bad.append("the tile explains the mention when an average is given")
    return not bad, f"{len(bad)} problems {bad}"


@check("AU13 the shared list speaks of the student in the third person (LISTE_TIERS), names a whole-bac figure as such, "
       "the kit opens the class link first, an adult's calendar reads its own lines, the report's « Autres » row is named "
       "for the student's bac")
def au13(c: Ctx):
    js, bad = c.js, []
    if "const LISTE_TIERS" not in js or js.count("tiers(") < 2:
        bad.append("the shared list speaks to its reader as the student")
    up = fn_body(js, "upFig")
    if up.count("tout le bac · fiche Parcoursup") < 2 or "tout le bac · rapport public" not in up:
        bad.append("a whole-bac figure named as the student's own")
    if "il ouvre d'abord le lien de classe" not in js:
        bad.append("the kit forgets the shared computer")
    if "CAL_REO[e.key] ? CAL_REO[e.key]" not in js:
        bad.append("an adult reads the lycée calendar lines")
    if "Autres séries" not in js or "Autres spécialités" not in js:
        bad.append("« Autres paires » printed to a bac techno or pro")
    if "[...new Set((p.regles" not in js:
        bad.append("the route's rules repeated")
    return not bad, f"{len(bad)} problems {bad}"


@check("AU14 accessibility and wording of the second pass: a visible focus ring on the home doors and summary tiles, "
       "scroll padding under the fixed bars, no « n<10 » printed, the help page's money block links the adults' block")
def au14(c: Ctx):
    bad = []
    if not re.search(r"\.doors \.door:focus-visible[^{]*\{[^}]*outline: 3px", c.css):
        bad.append("no focus ring on the doors")
    if "scroll-padding-top: 72px" not in c.css or "scroll-padding-bottom: 96px" not in c.css:
        bad.append("anchors hide under the fixed bars")
    if "n&lt;${META.low_n_threshold}" in c.js or "const LOW_N_TXT" not in c.js:
        bad.append("a raw « n<10 » printed")
    if '<a href="#aide-adultes">' not in c.aide:
        bad.append("the money block does not lead an adult to their block")
    return not bad, f"{len(bad)} problems {bad}"


def _mut(s: str, a: str, b: str) -> str:
    if a not in s:
        raise ValueError(f"mutant anchor not found: {a[:60]}")
    return s.replace(a, b, 1)


def mutants(c: Ctx):
    js, voeux = c.js, c.voeux
    yield "AU1", "row rate back", dict(js=_mut(js, ": pct1(tauxZone(a))}${pbEstim(a)}", ": fmt(a.taux_acces_ens)}${pbEstim(a)}"))
    yield "AU1", "target rate back", dict(js=_mut(js, "taux retenu pour la zone ${d.target.taux_zone_source ? ficheTxt(d.target.taux_zone_source) : pct1(tauxZone(d.target))}", "accès estimé ${fmt(d.target.taux_acces_ens)}"))
    yield "AU1", "uncertainty dropped", dict(js=_mut(js, "${zoneBadgeOf(a)}${zoneAxisNote(a)}", "${zoneBadge(a.zone, false, a.large)}${zoneAxisNote(a)}"))
    yield "AU1", "own position", dict(js=_mut(js, "${cartePosFigure(vxPos(a, local), false, serie)}", "${a.bounds ? pc1(a.bounds[0]) : pc1(a.position)}"))
    yield "AU1", "average dropped", dict(js=_mut(js, "position_moyenne: a._pm", "position_moyenne: null"))
    yield "AU2", "autre again", dict(js=_mut(js, "carteZoneBadge(f.zone, CARTE_OTHER.label", "carteZoneBadge(null, CARTE_OTHER.label"))
    yield "AU3", "no summary", dict(js=_mut(js, "${zoned && d.lecture ? tiers(upZonesHtml(d.lecture, d.voeux, prof)) : \"\"}", ""))
    yield "AU3", "uncertain uncounted", dict(js=_mut(js, '(dont ${fmt(sure)} solide${sure > 1 ? "s" : ""})', "(dont ${fmt(sure)})"))
    yield "AU3", "no figure", dict(js=_mut(js, "${upFig(v, prof, false)}", "—"))
    yield "AU4", "kit plain", dict(js=_mut(js, "Ma liste contient au moins un vœu de sécurité solide", "Ma liste contient au moins un vœu de sécurité"))
    yield "AU4", "parents plain", dict(js=_mut(js, "un ou plusieurs vœux de sécurité solides ?", "un ou plusieurs vœux de sécurité ?"))
    yield "AU5", "official rate", dict(js=_mut(js, "le taux retenu pour votre profil atteignait", "le taux d'accès atteignait"))
    yield "AU5", "tile silent", dict(js=js.replace("lue sur ${zoneTauxTxt(target)} : ", "lue sur "))
    yield "AU6", "bare counts", dict(js=_mut(js, '${fmt(v.rapport.en_position)} candidat${Number(v.rapport.en_position) > 1 ? "s" : ""} sur ${fmt(v.rapport.confirmes)} classés assez haut', "${fmt(v.rapport.en_position)} sur ${fmt(v.rapport.confirmes)}"))
    yield "AU6", "admits only", dict(js=_mut(js, "Une part de candidats et une part d'admis, pas vos chances d'admission.", "Des parts d'admis, pas vos chances d'admission."))
    yield "AU7", "care only", dict(js=_mut(js, "<h2>Vous travaillez déjà ? Une voie d'entrée hors Parcoursup</h2>", "<h2>Vous travaillez déjà dans le soin ?</h2>"))
    yield "AU7", "paid shown", dict(js=_mut(js, "kept.filter((f) => withPaid || !isPaid(f))", "kept"))
    yield "AU7", "school route unsaid", dict(js=_mut(js, "src: app ? `${r.src}${REO_VOIE_SCOLAIRE}` : r.src", "src: r.src"))
    yield "AU7", "context never asks for apprenticeship", dict(js=_mut(js, 'app: () => (carteWantsApp() && typeof RECO !== "undefined" && RECO && RECO.app ? RECO.app : null)', "app: null"))
    yield "AU7", "apprenticeship codes frozen when the page opens", dict(js=_mut(js, 'app: () => (carteWantsApp() && typeof RECO !== "undefined" && RECO && RECO.app ? RECO.app : null)', 'app: ((x) => () => x)(carteWantsApp() && typeof RECO !== "undefined" && RECO && RECO.app ? RECO.app : null)'))
    yield "AU7", "18-20 to adults", dict(js=_mut(js, "const parts = adulte ? [...new Set([i18, iLast])]", "const parts = adulte ? [i18]"))
    yield "AU7", "adult not passed", dict(js=_mut(js, 'appVoeuxCard(d, cal, isReo(store.get("profile", null)))', "appVoeuxCard(d, cal)"))
    yield "AU7", "no student entry", dict(aide=_mut(c.aide, '{"id": "etudiant",', '{"id": "etudiant-x",'))
    yield "AU8", "à propos", dict(js=_mut(js, "return viewIntrouvable(NF_WHAT.info);", 'slug = "a-propos";'))
    yield "AU8", "stale 404", dict(js=_mut(js, "routedOnce ? null :", ""))
    yield "AU8", "(s) back", dict(seo=_mut(c.seo, "{_pl(n, 'formation', 'formations')} Parcoursup pour commencer", "formation(s) Parcoursup pour commencer"))
    yield "AU8", "no noscript", dict(html=c.html.replace("<noscript>", "<div>").replace("</noscript>", "</div>"))
    yield "AU8", "sticky", dict(css=_mut(c.css, ".tabs { position: static; }", ".tabs { position: sticky; }"))
    yield "AU8", "raw types", dict(js=_mut(js, "esc(famNom(fam[2]))", "esc(fam[2])"))
    yield "AU9", "note gone", dict(js=_mut(js, "placesPrioNote(vx), vxSansMentionNote(), vxVoieNote()]", "placesPrioNote(vx), vxVoieNote()]"))
    yield "AU9", "typed threshold", dict(js=_mut(js, "${Math.round(ZONE_RULES.securite_cdf * 100)} admis sur 100", "50 admis sur 100"))
    yield "AU9", "économie apart", dict(voeux=_mut(voeux, 'FILIERE_ALIAS = {"Economie": "Economie et gestion"}', "FILIERE_ALIAS = {}"))
    yield "AU9", "one discipline", dict(voeux=_mut(voeux, "if len(parts) > 1 and all(x in singles for x in parts):", "if False:"))
    yield "AU11", "block after the services", dict(aide=_mut(c.aide, "{financer_html()}\n{''.join(_service(s) for s in SERVICES)}", "{''.join(_service(s) for s in SERVICES)}\n{financer_html()}"))
    yield "AU11", "a title of ours", dict(aide=_mut(c.aide, '"titre": "Aides des régions et des Outre-mer"', '"titre": "Les aides de votre région"'))
    yield "AU11", "a page outside the register", dict(aide=_mut(c.aide, '{"page": "regions",', '{"page": "region",'))
    yield "AU11", "tab misnamed", dict(aide=_mut(c.aide, "l'onglet « Combien ça coûte »", "l'onglet « Coût »"))
    yield "AU11", "no block", dict(aide=_mut(c.aide, "{financer_html()}\n", ""))
    yield "AU12", "series dropped", dict(js=_mut(js, "position_serie: r.sp && su ?", "position_serie: false ?"))
    yield "AU12", "card reads all bacs", dict(js=_mut(js, "p = x.position_serie || x.position", "p = x.position"))
    yield "AU12", "vœux reads all bacs", dict(js=_mut(js, "_pm: r.position_serie ?", "_pm: false ?"))
    yield "AU12", "fragile hidden", dict(js=_mut(js, "${posFragile(pos)}${estimTag", "${estimTag"))
    yield "AU12", "mention text with an average", dict(js=_mut(js, "? POS_EXPLAIN_MOY : POS_EXPLAIN;", "? POS_EXPLAIN : POS_EXPLAIN;"))
    yield "AU13", "second person", dict(js=js.replace("tiers(", "(("))
    yield "AU13", "whole bac as own", dict(js=_mut(js, "? \"tout le bac · fiche Parcoursup\"", "? \"votre bac · fiche Parcoursup\""))
    yield "AU13", "lycée calendar to adults", dict(js=_mut(js, "CAL_REO[e.key] ? CAL_REO[e.key]", "false ? CAL_REO[e.key]"))
    yield "AU13", "autres paires everywhere", dict(js=js.replace("Autres séries", "Autres paires de spécialités"))
    yield "AU14", "no focus ring", dict(css=re.sub(r"(\.doors \.door:focus-visible[^{]*\{[^}]*)outline: 3px", r"\1outline: 0px", c.css, count=1))
    yield "AU14", "no scroll padding", dict(css=_mut(c.css, "scroll-padding-top: 72px", "scroll-padding-top: 0px"))
    yield "AU14", "no adults link", dict(aide=_mut(c.aide, '<a href="#aide-adultes">', "<a>"))
    yield "AU9", "any comma split", dict(voeux=_mut(voeux, "if len(parts) > 1 and all(x in singles for x in parts):", "if len(parts) > 1:"))


@check("AU10 mutation test: every seeded bug is caught by the check it targets")
def au10(c: Ctx):
    missed, n = [], 0
    for target, name, over in mutants(c):
        n += 1
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(Ctx(real=False, **over))
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(checks: set | None = None) -> list[dict]:
    c = Ctx()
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
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(set(filter(None, a.checks.split(","))) or None)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
