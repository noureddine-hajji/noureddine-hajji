"""Reading of a Parcoursup formation fiche (afficherFicheFormation): the jury's evaluation grid and the expectations.

Owner's request, 2026-11-13: the weight (%) of each field of the evaluation grid (global view), each criterion with the
elements evaluated and its importance (detailed view), the national expectations and the formation's complementary ones.

What the fiche prints (checked on 9 live fiches of every kind, data/rapports/live/fiches_live/, 2026-11-13):
  * global grid: `table#table-analyse-cddt-onglet2`, one row per field (`th` = field, `td` = "50 %") and a last row
    "Au total" = 100 %; 4 or 5 fields (a formation may leave one out); a one-field grid (Geipi Polytech: "Résultats
    scolaires 100 %") prints no "Au total" row;
  * a formation that examines no application (apprenticeship) prints a notice under "Candidater à la formation" instead
    of a grid: kept verbatim (`info`); an error page ("Oups...", "Mise à jour de données") is not a fiche;
  * detailed grid: one `table.table-forme-notation-cgev` per field, in the global grid's order, its caption naming the
    field and its weight ("Vos résultats scolaires ... comptent pour 50%"); each row: criterion (`th`), elements evaluated
    (`td`), importance (`p.psup-rating-text` = Complémentaire / Important / Très important / Essentiel and "n sur 4");
  * "Les attendus nationaux" (every fiche) and "Les attendus complémentaires" (some licences, PASS): headings followed by
    free text; "Conseils aux candidats": a callout;
  * the campaign the grid serves: "Les formations analysent les candidatures en avril-mai 2026".

Rules: the texts are kept VERBATIM (whitespace normalised), never summarised or rated; e-mail addresses and phone numbers
are masked (a fiche's free texts name people: the site stores none); a fiche whose global grid does not add up to 100, whose
detailed tables do not match the global fields and weights, or whose importance labels and "n sur 4" disagree is rejected
(`ok` false with the reason), never half read. Stdlib only (the harvest runs with few dependencies); red team
redteam_grilles.py re-reads the same pages with BeautifulSoup.
"""
from __future__ import annotations

import html
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from suptracker import coordonnees as CO  # noqa: E402

IMPORTANCE = {"Complémentaire": 1, "Important": 2, "Très important": 3, "Essentiel": 4}
EMAIL, PHONE = CO.EMAIL, CO.PHONE
MASK_EMAIL, MASK_PHONE = "[adresse sur la fiche Parcoursup]", "[numéro sur la fiche Parcoursup]"
SESSION = re.compile(r"analysent les candidatures en [^.]*?(20\d\d)")
# sprint 3 (2026-11-21): 7,735 fiches read « ok » (apprenticeship offers SIES does not publish) print no « analysent les
# candidatures » line: the campaign is then read on the capacity line the fiche prints for it (« 359 places en 2026 »)
SESSION_ALT = re.compile(r"\b\d[\d\s]*\s+places?\s+en\s+(20\d\d)\b")
# the 2027 fiches of some licences print neither (17 Dec 2026): the previous campaign's public report is linked, « le rapport
# public d'analyse des candidatures de la session 2026 »: the fiche is the NEXT campaign's (checked on 21 fiches printing both)
SESSION_RAPPORT = re.compile(r"rapport public d.analyse des candidatures de la session (20\d\d)")
VERSION = 9          # 2 (2026-11-14): one-field grids without "Au total", the "Candidater" notice, error pages are not fiches
#                      3 (2026-11-15): the identity badges (State label, establishment, grants) and the tuition fees
#                      4 (2026-11-21, sprints 3-4): the « Contacter » tab (disability support, student ambassador, the
#                        establishment's « Informations supplémentaires ») and the campaign read from the capacity line
#                      5 (2026-11-25, audit PR 7): the fiche's heading names its vœu multiple (« Regroupement IFSI Université de
#                        Lille », « Réseau ScPo – concours commun », « Concours Geipi Polytech ») in place of the establishment
#                      6 (2026-12-15, owner « prépare le lecteur des fiches 2027 »): the rates the fiche prints in its
#                        « égalité d'accès » callout (« 14% de boursiers au minimum en 2026 », « 50% de candidats non résidents
#                        dans l'académie au maximum en 2026 »), every line kept, an unknown wording verbatim
#                      7 (2026-12-17, the 2027 fiches): the State label's image carries a content hash (« DL_01.01bd70….svg »),
#                        the rates print the words first (« Taux minimum de lycéens boursiers fixé pour cette formation en
#                        2026 : 36% »), and some licences' campaign is read from the previous session's public report
#                      8 (2026-12-18, owner « Tous les contacts »): the disability referent's and the student ambassador's
#                        contacts as the fiche prints them (an address, a phone), shown clickable; only a contact in
#                        suptracker.coordonnees.RETIRES is masked
#                      9 (2026-12-19, lot N part 2): the 2027 fiche's « À savoir » block, one accordion per event (« Journée
#                        Portes Ouvertes », « Journée d'immersion », « Webinaire / Visio-conférence », « Salons ou Forum »…):
#                        its type, dates, hours, « En Présentiel » / « En Virtuel » and its « En savoir plus » link


def text(fragment: str) -> str:
    """Visible text of an HTML fragment: line breaks kept for <br>, <p>, <li>; tags removed; whitespace normalised."""
    s = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    s = re.sub(r"<li[^>]*>", "\n- ", s)
    s = re.sub(r"</li>", "", s)                                   # the next <li> starts its own line
    s = re.sub(r"<(?:br|/p|/ul|/div|/h\d)[^>]*>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in s.split("\n")]
    out, blank = [], False
    for ln in lines:
        if ln:
            out.append(ln)
            blank = False
        elif out and not blank:
            out.append("")
            blank = True
    return "\n".join(out).strip()


def mask(s: str | None) -> str | None:
    """The text as printed: the contacts are kept (owner, 2026-12-18), but for those removed at their owner's request
    (`suptracker.coordonnees.RETIRES`)."""
    if s is None:
        return None
    return CO.garde(s)


def _section(page: str, heading: str) -> str | None:
    """The free text right after a heading (h3/h4) up to the end of its block (next button, heading or column)."""
    m = re.search(rf"<h[34][^>]*>\s*{re.escape(heading)}\s*</h[34]>(.*?)(?=<div class=\"fr-col|<h[2-4][\s>]|<button)", page, re.S)
    if not m:
        return None
    t = text(m.group(1))
    return t or None


# the establishment line of an ordinary fiche ends with its town and department, « (Pessac - 33) », « (37) », « (2A) »
# (a town may carry its own brackets: « (Château-Chinon (Ville) - 58) »; same rule as multiples.DEP_END)
_DEP_END = re.compile(r"(?:\(|-)\s*(?:\d{2,3}|2[AB])\s*\)\s*$")


def voeu_multiple(page: str) -> dict | None:
    """The fiche's heading (`h2#libelle-etab-ff`): « <establishment> (<town> - <dep>) » then the formation, on an ordinary fiche;
    the NAME OF ITS VŒU MULTIPLE then the formation when the formation is a sub-wish of a group Parcoursup fixes (IFSI
    regroupements, concours communs, multi-site schools). That name is kept verbatim with the formation line; a first line
    ending with a department is an establishment (None). Whether a name is shared by several formations is checked at build."""
    m = re.search(r'<h2 id="libelle-etab-ff"[^>]*>(.*?)</h2>', page, re.S)
    if not m:
        return None
    parts = [x for x in (text(p) for p in re.split(r"<br\s*/?>", m.group(1), maxsplit=1)) if x]
    if len(parts) != 2 or _DEP_END.search(parts[0]):
        return None
    return {"nom": mask(parts[0]), "formation": mask(parts[1])}


def badges(page: str) -> dict:
    """The fiche's identity card (`div#header-ff-liste-badges`, owner 2026-11-15): the establishment's status badge, whether the
    formation opens the right to grants, and the State label(s): Parcoursup's own image code (`labellisation/DL_xx.svg`)
    with the badge printed next to it ("Diplôme national de licence contrôlé par l'Etat"). A fiche with no label prints
    none (kept as an empty list, never guessed)."""
    out = {"etab_type": None, "bourses": None, "labels": []}
    m = re.search(r'<div id="header-ff-liste-badges">(.*?)(?=<div class="psup-rating|<div id="ff-|<h2|<h3)', page, re.S)
    if not m:
        return out
    b = m.group(1)
    e = re.search(r'<span id="badge-type-contrat"[^>]*>(.*?)</span>', b, re.S)
    out["etab_type"] = text(e.group(1)) or None if e else None
    spans = [text(x) for x in re.findall(r'<span[^>]*\bfr-badge\b[^>]*>(.*?)</span>', b, re.S)]
    for x in spans:
        if re.fullmatch(r"Formation ouvrant droit aux bourses", x):
            out["bourses"] = True
        elif re.fullmatch(r"Formation n.ouvrant pas droit aux bourses", x):
            out["bourses"] = False
    # the 2027 fiches (17 Dec 2026) name the image with a content hash: « labellisation/DL_01.01bd70….svg »
    for code, lab in re.findall(r'labellisation/([A-Za-z0-9_]+)(?:\.[0-9a-f]{8,})?\.svg".*?<span[^>]*\bfr-badge\b[^>]*>(.*?)</span>', b, re.S):
        out["labels"].append({"code": code, "texte": text(lab)})
    return out


# owner, 2026-12-15 (PR 1.4): the rates Parcoursup applies by law, printed under « Action mise en œuvre pour favoriser
# l'égalité d'accès dans l'enseignement supérieur » as a list of bold lines: « <span class="fr-text--xl">14%</span> de boursiers
# au minimum  en 2026 ». The callout ends at its list; its two « En savoir plus » dialogs hold the law's general wording, not
# a rate of this formation (they are skipped: only the list's bold lines count).
_EGALITE = re.compile(r"<h[3-6][^>]*>\s*Action mise en (?:œ|oe)uvre pour favoriser l.égalité d.accès[^<]*</h[3-6]>(.*?)(?=<h[1-4][\s>]|<section|$)", re.S)
_TAUX_LINE = re.compile(r'<p class="fr-text--bold[^"]*">\s*<span class="fr-text--xl">\s*([^<]*?)\s*</span>(.*?)</p>', re.S)
_TAUX = re.compile(r"(\d{1,3}(?:[,.]\d{1,2})?)\s*%")
# « 60% de bacheliers professionnels en 2026 » (a BTS fiche, 2026-12-15) names no direction: kept with `sens` None
_TAUX_TEXT = re.compile(r"(?:de |d['’])(.+?)(?:\s+au (minimum|maximum))?\s+en (20\d\d)")
# the 2027 fiches (17 Dec 2026) print the words FIRST and the rate after a colon: « Taux minimum de lycéens boursiers fixé pour
# cette formation en 2026 : <span class="fr-text--xl">36%</span> », « Taux minimum de bacheliers technologiques pour cette formation
# de BUT en 2026 », « Taux maximum de candidats ayant leur résidence hors du secteur géographique de référence de la formation en 2026 »
_TAUX_LINE_2027 = re.compile(r'<p class="fr-text--bold[^"]*">\s*([^<]*?)\s*:\s*<span class="fr-text--xl">\s*([^<]*?)\s*</span>\s*</p>', re.S)
_TAUX_TEXT_2027 = re.compile(r"Taux (minimum|maximum) (?:de |d['’])(.+?)(?: fixé)?(?: pour cette formation(?: de [^ ]+)?| de la formation)? en (20\d\d)")


def _rate(raw: str) -> float | None:
    """A printed rate: a percentage between 0 and 100 (« 12,5 % » reads 12.5), else not a rate."""
    r = _TAUX.fullmatch(text(raw))
    if not r:
        return None
    taux = float(r.group(1).replace(",", "."))
    if not 0 <= taux <= 100:
        return None
    return taux


def quotas(page: str) -> list[dict]:
    """The rates of the « égalité d'accès » callout, one per bold line, in the fiche's order: the rate (a number between 0 and
    100), the words after it VERBATIM (`texte`), and, when they read « de <who> [au minimum|maximum] en <year> », who, the
    direction (None when the line names none) and the campaign. A line worded otherwise is kept with `qui` None (a 2027 wording is seen, never dropped); a
    line whose rate is not a percentage between 0 and 100 is not a rate (skipped). A fiche with no callout prints none."""
    # the dialogs explaining the law sit inside the callout (their titles are headings): drop them before reading the list
    m = _EGALITE.search(re.sub(r"<dialog\b.*?</dialog>", "", page, flags=re.S))
    if not m:
        return []
    zone = m.group(1)
    out = []
    lines = _TAUX_LINE.findall(zone)
    if not lines:      # the 2027 layout: the words, a colon, then the rate
        for raw_words, raw_rate in _TAUX_LINE_2027.findall(zone):
            taux = _rate(raw_rate)
            if taux is None:
                continue
            words = text(raw_words)
            t = _TAUX_TEXT_2027.fullmatch(words)
            out.append({"rang": len(out) + 1, "taux": taux, "texte": words, "qui": t.group(2) if t else None,
                        "sens": t.group(1) if t else None, "annee": int(t.group(3)) if t else None})
        return out
    for raw_rate, raw_rest in lines:
        taux = _rate(raw_rate)
        if taux is None:
            continue
        rest = text(raw_rest)
        t = _TAUX_TEXT.fullmatch(rest)
        out.append({"rang": len(out) + 1, "taux": taux, "texte": rest, "qui": t.group(1) if t else None,
                    "sens": t.group(2) if t else None, "annee": int(t.group(3)) if t else None})
    return out


_EVT = re.compile(r'<section id="porte-ouverte-(\d+)" class="fr-accordion">(.*?)</section>', re.S)
_EVT_DAY = r"(?:[a-zéû]+\s+)?(\d{2})/(\d{2})/(\d{4})"
_EVT_DATES = re.compile(rf"(?:du\s+)?{_EVT_DAY}(?:\s+au\s+{_EVT_DAY})?", re.I)
_EVT_HOURS = re.compile(r"de (\d{2}):(\d{2}) à (\d{2}):(\d{2})")


def _evt_day(d: str, m: str, y: str) -> str | None:
    try:
        return date(int(y), int(m), int(d)).isoformat()
    except ValueError:
        return None


def evenements(page: str) -> list[dict]:
    """The events of the fiche's « À savoir » block (the 2027 layout), one per accordion, in the fiche's order: the type as
    printed (« Journée Portes Ouvertes », « Journée d'immersion »…), the first and last day (ISO; `fin` None for one day), the
    hours (« 9h00 à 16h00 », the open-days format), the mode (« presentiel », « virtuel », None) and the « En savoir plus »
    link (https only, never one carrying contact information). An accordion without a readable type or date is skipped."""
    out = []
    for _n, s in _EVT.findall(page):
        t = re.search(r'aria-controls="accordion-porte-ouverte-\d+">(.*?)<span', s, re.S)
        b = re.search(r'<span id="badge-porte-ouverte-\d+"[^>]*>(.*?)</span>', s, re.S)
        typ = text(t.group(1)) if t else ""
        d = _EVT_DATES.fullmatch(text(b.group(1))) if b else None
        if not typ or not d:
            continue
        debut = _evt_day(*d.group(1, 2, 3))
        fin = _evt_day(*d.group(4, 5, 6)) if d.group(4) else None
        if not debut or (d.group(4) and (not fin or fin < debut)):
            continue
        lis = [text(x) for x in re.findall(r'<li class="fr-mb-1w">(.*?)</li>', s, re.S)]
        h = next((_EVT_HOURS.fullmatch(x) for x in lis if _EVT_HOURS.fullmatch(x)), None)
        heures = f"{int(h.group(1))}h{h.group(2)} à {int(h.group(3))}h{h.group(4)}" if h else None
        low = {x.lower() for x in lis}
        mode = "virtuel" if "en virtuel" in low else "presentiel" if "en présentiel" in low else None
        lk = re.search(r'<a id="lien-site-porte-ouverte-\d+"[^>]*href="([^"]+)"', s)
        lien = html.unescape(lk.group(1)).strip() if lk else None
        if lien and (not lien.startswith("https://") or "@" in lien or "mailto:" in lien.lower() or re.search(r"\s", lien)):
            lien = None
        out.append({"type": typ[:80], "debut": debut, "fin": fin if fin != debut else None, "heures": heures, "mode": mode,
                    "lien": lien})
    return out


def frais(page: str) -> list[dict]:
    """The tuition-fee callout ("Frais de scolarité", sometimes "... au titre de la double inscription en Licence"): each
    printed line as (heading, text), VERBATIM (the amounts are free text: "178 euros + 800 euros de frais spécifiques",
    "Aucun frais - les frais sont à la charge de l'employeur"). The callout's own title is the first line's context."""
    # the callout's title is an h4 or an h5 and its lines h5 or h6, depending on the fiche's layout (both seen on live fiches)
    m = re.search(r'<h([45]) class="fr-callout__title">\s*(Frais de scolarit[^<]*?)\s*</h\1>(.*?)(?=<div class="fr-alert|<div class="fr-accordions|<h3[\s>]|<section)',
                  page, re.S)
    if not m:
        return []
    titre = text(m.group(2))
    rows = [{"titre": titre, "rubrique": text(a), "texte": mask(text(c))}
            for _h, a, c in re.findall(r"<h([56])[^>]*>(.*?)</h\1>\s*<p[^>]*>(.*?)</p>", m.group(3), re.S)]
    return [r for r in rows if r["rubrique"]]


def _fold(s: str) -> str:
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(ch))


def personal_link(u: str) -> bool:
    """A link that carries contact information (an e-mail address, a phone number, even percent-encoded, or a mailto:):
    never kept (Codex, PR #98). The link is dropped whole, never masked into a broken address."""
    from urllib.parse import unquote
    s = u
    for _ in range(3):
        s = unquote(s)
    return bool("@" in s or re.search(r"(?i)mailto:", s) or EMAIL.search(s) or PHONE.search(s)
                or PHONE.search(re.sub(r"[\s.+_-]", "", s)))


NEANT = re.compile(r"(?:néant|neant|aucun|aucune|non renseigné|non communiqué|-)\.?", re.I)


def contact(page: str) -> dict:
    """The « Contacter et échanger avec l'établissement » tab (version 4, sprint 4, owner 2026-11-21), what it prints for a
    candidate in a situation of disability and to meet a student. Read on the 9 saved live fiches:
      * the callout « Sur l'accompagnement pour les situations de handicap » (h4 or h5): its sentences verbatim, and whether a
        « Référent handicap : » line gives a contact: printed (True, the contact kept as printed in « referent_contact »,
        version 8, owner 2026-12-18), « néant » (False), or no such line (None);
      * « Informations supplémentaires » (the establishment's free text, h4 or h5), masked: kept whole (the immersion days
        are read from it), and each of its paragraphs whose text or links speak of disability, with its http(s) links;
      * « Echanger avec un étudiant ambassadeur de la formation »: whether a contact is given (« Contact : néant » = False),
        and the contact as printed (« ambassadeur_contact »).
    Contacts are kept as printed (owner 2026-12-18); only a contact in coordonnees.RETIRES is masked, like everything read."""
    out = {"handicap": None, "referent": None, "infos": None, "handicap_infos": [], "ambassadeur": None,
           "referent_contact": None, "ambassadeur_contact": None}
    m = re.search(r'<h([456]) class="fr-callout__title">\s*Sur l.accompagnement pour les situations de handicap\s*</h\1>(.*?)</div>',
                  page, re.S)
    if m:
        lines = [text(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", m.group(2), re.S)]
        ref = [x for x in lines if re.match(r"Référent handicap\s*:", x)]
        out["handicap"] = mask("\n".join(x for x in lines if x and x not in ref)) or None
        if ref:
            rest = re.sub(r"^Référent handicap\s*:\s*", "", ref[0]).strip()
            out["referent"] = bool(rest) and not NEANT.fullmatch(rest)
            out["referent_contact"] = mask(rest) if out["referent"] else None
    i = re.search(r"<h[45][^>]*>\s*Informations supplémentaires\s*</h[45]>(.*?)(?=</div>)", page, re.S)
    if i:
        out["infos"] = mask(text(i.group(1))) or None
        for p in re.findall(r"<p[^>]*>(.*?)</p>", i.group(1), re.S):
            links = [u for u in re.findall(r"""href=["'](https?://[^"'\s<>]+)["']""", p) if not personal_link(html.unescape(u))]
            t = mask(text(p))
            if "handicap" in _fold(f"{t} {' '.join(links)}"):
                out["handicap_infos"].append({"texte": t, "liens": list(dict.fromkeys(links))})
    a = re.search(r"Echanger avec un étudiant ambassadeur de la formation.{0,1500}?<p>\s*Contact\s*:\s*(.*?)</p>", page, re.S)
    if a:
        v = text(a.group(1)).strip()
        out["ambassadeur"] = bool(v) and not NEANT.fullmatch(v)
        out["ambassadeur_contact"] = mask(v) if out["ambassadeur"] else None
    return out


def parse(page: str) -> dict:
    out = {"ok": False, "reason": "", "session": None, "champs": [], "criteres": [], "attendus_nationaux": None,
           "attendus_complementaires": None, "conseils": None, "info": None, "badges": None, "frais": [], "contact": None,
           "voeu_multiple": None, "quotas": [], "evenements": []}
    t = re.search(r"<title>(.*?)</title>", page, re.S)
    if not t or not text(t.group(1)).startswith("Fiche formation"):
        out["reason"] = "pas une fiche"          # "Oups..." or "Mise à jour de données": an error page, read again later
        return out
    s = SESSION.search(text(page)) or SESSION_ALT.search(text(page))
    if s:
        out["session"] = int(s.group(1))
    else:
        s = SESSION_RAPPORT.search(text(page))
        out["session"] = int(s.group(1)) + 1 if s else None
    out["badges"] = badges(page)          # read on every fiche, grid or not (version 3)
    out["frais"] = frais(page)
    out["contact"] = contact(page)        # version 4: read on every fiche, grid or not
    out["voeu_multiple"] = voeu_multiple(page)   # version 5: read on every fiche, grid or not
    out["quotas"] = quotas(page)                 # version 6: read on every fiche, grid or not
    out["evenements"] = evenements(page)         # version 9: the « À savoir » events, grid or not
    out["attendus_nationaux"] = mask(_section(page, "Les attendus nationaux"))
    out["attendus_complementaires"] = mask(_section(page, "Les attendus complémentaires"))
    # the notice under "Candidater à la formation" (e.g. an apprenticeship formation that examines no application)
    n = re.search(r"<h3[^>]*>\s*Candidater à la formation\s*</h3>\s*<div class=\"fr-alert[^\"]*\">(.*?)</div>", page, re.S)
    out["info"] = (mask(text(n.group(1))) or None) if n else None
    c = re.search(r"<h[45] class=\"fr-callout__title\">\s*Conseils aux candidats\s*</h[45]>\s*(.*?)</div>\s*</div>", page, re.S)
    out["conseils"] = mask(text(c.group(1))) if c else None
    g = re.search(r'<table id="table-analyse-cddt-onglet2".*?</table>', page, re.S)
    if not g:
        out["reason"] = "pas de grille"
        return out
    rows = [(text(a), text(b)) for a, b in re.findall(r"<th scope=\"row\"[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>", g.group(0), re.S)]
    total = [r for r in rows if r[0] == "Au total"]
    champs = [r for r in rows if r[0] != "Au total"]
    pct = lambda v: int(m.group(1)) if (m := re.fullmatch(r"(\d{1,3})\s*%", v)) else None  # noqa: E731
    # "Au total" is printed when the grid has several fields: when present it must say 100 (a one-field grid has none)
    if not champs or len(total) > 1 or (len(champs) > 1 and not total) or any(pct(v) is None for _c, v in champs) \
            or (total and pct(total[0][1]) != 100):
        out["reason"] = "grille illisible"
        return out
    out["champs"] = [{"rang": i + 1, "champ": c, "poids": pct(v)} for i, (c, v) in enumerate(champs)]
    if sum(x["poids"] for x in out["champs"]) != 100:
        out["reason"] = f"poids additionnés {sum(x['poids'] for x in out['champs'])} %, pas 100 %"
        return out
    tables = re.findall(r'<table class="table-forme-notation-cgev[^"]*">\s*<caption[^>]*>(.*?)</caption>(.*?)</table>', page, re.S)
    if len(tables) != len(champs):
        out["reason"] = f"{len(tables)} tableaux détaillés pour {len(champs)} champs"
        return out
    for i, (cap, body) in enumerate(tables):
        cap_t = text(cap)
        w = re.search(r"compte(?:nt)? pour (\d{1,3})\s*%", cap_t)
        if not w or int(w.group(1)) != out["champs"][i]["poids"]:
            out["reason"] = f"tableau {i + 1} : poids « {cap_t} » ≠ {out['champs'][i]['poids']} %"
            return out
        out["champs"][i]["intitule"] = cap_t
        tb = re.search(r"<tbody>(.*?)</tbody>", body, re.S)
        for j, tr in enumerate(re.findall(r"<tr>(.*?)</tr>", tb.group(1) if tb else "", re.S)):
            th = re.search(r"<th scope=\"row\"[^>]*>(.*?)</th>", tr, re.S)
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            lab = re.search(r'<p class="psup-rating-text">(.*?)</p>', tr, re.S)
            sur = re.search(r'title="([1-4]) sur 4"', tr)
            if not th or not tds or not lab or not sur:
                out["reason"] = f"tableau {i + 1}, ligne {j + 1} illisible"
                return out
            label = text(lab.group(1))
            if IMPORTANCE.get(label) != int(sur.group(1)):
                out["reason"] = f"importance « {label} » ≠ {sur.group(1)} sur 4"
                return out
            out["criteres"].append({"champ_rang": i + 1, "rang": j + 1, "critere": mask(text(th.group(1))),
                                    "elements": mask(text(tds[0])), "importance": int(sur.group(1)), "importance_label": label})
    out["ok"] = True
    return out
