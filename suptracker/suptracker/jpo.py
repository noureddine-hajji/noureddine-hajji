"""Journées portes ouvertes (owner, 2026-11-16): the open days of the establishment of each formation.

Sources, read by fixed rules only (never a date typed by hand, never a guess):
  - Onisep, Idéo-Structures d'enseignement supérieur and d'enseignement secondaire (the lycées that host BTS and CPGE), ODbL:
    the field « journées portes ouvertes » ("le 06/02/2027 de 09h00 à 16h00 (sur inscription) voir https://… | le …"),
    fetched by the `suptracker-jpo` workflow into data/jpo/onisep/ (every version whose content changed is kept, older
    versions come from the Internet Archive). The establishment is the Onisep UAI; a formation is linked by EXACT UAI only
    (its SIES UAI, then its cartographie UAI), never by name.
  - The establishment's own site (the Onisep « voir » link and the cartographie's site), read by the same workflow: only the
    lines around the words « portes ouvertes » / « JPO » are kept (data/jpo/sites/extraits.csv.gz, e-mails and phone numbers
    masked). A site date counts only with its year printed, or with its weekday printed and TRUE for the season's year.

Rules (owner's words):
  - the season of a date is [1 September Y-1, 1 May Y] (both included); a date outside every season (2 May - 31 August) is never
    shown. The season shown contains today, else it is the next one (2026-11-16: 1 September 2026 - 1 May 2027);
  - a future date of the season must be in the LATEST Onisep version (or on the site): a date Onisep removed is never announced;
    a past date of the season from an older version is shown as passed (Onisep drops passed open days);
  - no date this season: the dates of the previous seasons (at most 3) give a PERIOD by thirds of the month (1-9 « début »,
    10-20 « mi- », 21-31 « fin »): « aux alentours de mi-janvier », with the years read and « à confirmer ». Never a day;
  - a date read on Onisep AND on the site is « retrouvée sur le site de l'établissement »; a site-only date says where it was
    read and when, « à vérifier ». A site date must be on the keyword's own line (or under a short heading), never right after
    « publié le », never on a line naming a collège or a primary school; it only CONFIRMS Onisep's dates for an establishment
    Onisep dates this season, and is added (« à vérifier ») only where Onisep has none; a page printing more than AGENDA dates in
    a season is an agenda (several campuses or events): its dates only confirm and never feed the past-season period. The open days are the ESTABLISHMENT's, said with its name.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import re
import unicodedata
from datetime import date, datetime
from pathlib import Path

import duckdb

DIR = Path(__file__).resolve().parent.parent / "data" / "jpo"
MAX_PAST_SEASONS = 3
MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
          "décembre")
WEEKDAYS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_FOLD_MONTHS = {unicodedata.normalize("NFKD", m).encode("ascii", "ignore").decode(): i + 1 for i, m in enumerate(MONTHS)}
_FOLD_MONTHS["fevr"] = 2
_FOLD_MONTHS["janv"] = 1
_FOLD_MONTHS["sept"] = 9
_FOLD_MONTHS["oct"] = 10
_FOLD_MONTHS["nov"] = 11
_FOLD_MONTHS["dec"] = 12


# --------------------------------------------------------------------------------------------------------------------- seasons
def season_of(d: date) -> int | None:
    """The season (its May year) a date belongs to, or None (2 May - 31 August belongs to none)."""
    if d.month >= 9:
        return d.year + 1
    if d.month < 5 or (d.month == 5 and d.day == 1):
        return d.year
    return None


def window(season: int) -> tuple[date, date]:
    return date(season - 1, 9, 1), date(season, 5, 1)


def current_season(today: date) -> int:
    """The season containing today, else the next one (summer: the coming school year)."""
    s = season_of(today)
    return s if s is not None else today.year + 1


def third(day: int) -> str:
    return "début" if day <= 9 else "mi" if day <= 20 else "fin"


def period_label(month: int, t: str) -> str:
    m = MONTHS[month - 1]
    return f"mi-{m}" if t == "mi" else f"{t} {m}"


def _season_rank(month: int) -> int:
    """September first, May last."""
    return (month - 9) % 12


def approx(past: list[date]) -> dict | None:
    """The period of the previous seasons' dates: distinct (month, third) in season order; more than three periods = the
    span « entre <first> et <last> »."""
    if not past:
        return None
    periods = sorted({(d.month, third(d.day)) for d in past},
                     key=lambda p: (_season_rank(p[0]), ("début", "mi", "fin").index(p[1])))
    labels = [period_label(*p) for p in periods]
    if len(labels) > 3:
        text = f"entre {labels[0]} et {labels[-1]}"
    elif len(labels) == 1:
        text = labels[0]
    else:
        text = ", ".join(labels[:-1]) + " et " + labels[-1]
    seasons = sorted({season_of(d) for d in past})
    return {"texte": f"aux alentours de {text}", "periodes": labels,
            "annees": [f"{s - 1}-{s}" for s in seasons], "n_dates": len(set(past))}


# ------------------------------------------------------------------------------------------------------------- Onisep parsing
_ONISEP_PART = re.compile(
    r"^(?:le|du)\s+(\d{2})/(\d{2})/(\d{4})"
    r"(?:\s+au\s+(\d{2})/(\d{2})/(\d{4}))?"
    r"(?:\s+de\s+(\d{1,2})h(\d{2})\s+(?:à|a)\s+(\d{1,2})h(\d{2}))?"
    r"(,\s*en virtuel)?"
    r"\s*(?:\((.*?)\))?"
    r"\s*(?:voir\s+(\S+))?\s*$", re.I)


def _mkdate(d, m, y) -> date | None:
    try:
        return date(int(y), int(m), int(d))
    except ValueError:
        return None


def parse_onisep(field: str) -> tuple[list[dict], list[str]]:
    """The parts of an Onisep « journées portes ouvertes » field: [{debut, fin, heures, remarque, voir}], and the parts that
    match no rule (kept for the audit, never guessed)."""
    out, bad = [], []
    for part in (field or "").split("|"):
        part = " ".join(part.split())
        if not part:
            continue
        m = _ONISEP_PART.match(part)
        d1 = _mkdate(*m.group(1, 2, 3)) if m else None
        if not m or d1 is None:
            bad.append(part)
            continue
        d2 = _mkdate(*m.group(4, 5, 6)) if m.group(4) else None
        if m.group(4) and (d2 is None or d2 < d1):
            bad.append(part)
            continue
        heures = (f"{int(m.group(7))}h{m.group(8)} à {int(m.group(9))}h{m.group(10)}" if m.group(7) else None)
        voir = m.group(13)
        out.append({"debut": d1, "fin": d2, "heures": heures, "remarque": (m.group(12) or "").strip() or None,
                    "virtuel": bool(m.group(11)),
                    "voir": voir if voir and voir.startswith(("https://", "http://")) else None})
    return out, bad


# --------------------------------------------------------------------------------------------------------------- site parsing
KEYWORD = re.compile(r"portes?[\s-]+ouvertes?|\bjpo\b", re.I)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"(?:\+33\s?|\b0)[1-9](?:[\s.-]?\d{2}){4}\b")


def fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def mask(text: str) -> str:
    """The text as the site prints it (owner, 2026-12-18: contacts kept), but for the contacts removed at their owner's
    request (coordonnees.RETIRES). The open-day keywords are still looked for outside the addresses (`sans_contacts`)."""
    from . import coordonnees as CO
    return CO.garde(text)


def sans_contacts(text: str) -> str:
    """The text with its addresses and numbers blanked: only to look for keywords (an address like jpo@… is not one)."""
    return _PHONE.sub(" ", _EMAIL.sub(" ", text))


_MONTH_RE = "|".join(sorted(_FOLD_MONTHS, key=len, reverse=True))
_WD_RE = "|".join(fold(w) for w in WEEKDAYS)
_SITE_TEXTUAL = re.compile(
    rf"(?:\b({_WD_RE})\s+)?\b(1er|[0-3]?\d)\s+({_MONTH_RE})\.?(?:\s+(20\d\d))?\b")
_SITE_NUMERIC = re.compile(r"(?<![\d/])([0-3]?\d)[/.]([01]?\d)[/.](20\d\d|\d\d)(?![\d/])")


HEADING = 80
_OTHER_SCHOOL = re.compile(r"\bcolleges?\b|\becoles? (?:primaires?|maternelles?|elementaires?)\b")   # another school on the same site
AGENDA = 4          # a page printing more open days than this in one season is an agenda (several campuses or events)
_PUBLISHED = re.compile(r"(?:publie|mis a jour|mise a jour|modifie|actualise|poste|redige)e?s?\s*(?:le\s*|:\s*|en date du\s*)*$")


def _published(zone: str, start: int) -> bool:
    """A date right after « publié le », « mis à jour le »… is the page's own date."""
    return bool(_PUBLISHED.search(zone[max(0, start - 40):start]))


def _dates_in(zone: str, s: int) -> set:
    """The dates of a folded zone of text: with their year printed, or with a weekday printed that is TRUE for season `s`."""
    out = set()
    for mt in _SITE_TEXTUAL.finditer(zone):
        if _published(zone, mt.start()):
            continue                                           # « Publié le 8 octobre 2025 »: the page's date, not an event
        wd, day, mon, year = mt.groups()
        mo = _FOLD_MONTHS[mon]
        dd = 1 if day == "1er" else int(day)
        if year:
            d = _mkdate(dd, mo, year)
        elif wd:
            d = _mkdate(dd, mo, s - 1 if mo >= 9 else s)
            if d is not None and fold(WEEKDAYS[d.weekday()]) != wd:
                d = None                                       # a weekday that is false that year: another year's page
        else:
            d = None
        if d is not None:
            out.add(d)
    for mt in _SITE_NUMERIC.finditer(zone):
        if _published(zone, mt.start()):
            continue
        dd, mo, yy = mt.groups()
        y = int(yy) + 2000 if len(yy) == 2 else int(yy)
        d = _mkdate(dd, mo, y)
        if d is not None:
            out.add(d)
    return out


def site_dates(text: str, fetched: date) -> list[date]:
    """The dates a site prints with « portes ouvertes » / « JPO »: on the keyword's own line, or on the next line when the
    keyword's line is a short heading (at most HEADING characters). A date counts with its year printed, or with a weekday
    printed that is TRUE for the season of the reading day (September-December = the reading season's first year,
    January-May its second); a date right after « publié le », « mis à jour le »… is the page's own date."""
    lines = [ln.strip() for ln in (text or "").splitlines()]
    s = current_season(fetched)
    found = set()

    def dates_in(zone: str) -> set:
        return _dates_in(zone, s)

    for i, ln in enumerate(lines):
        if not KEYWORD.search(ln) or _OTHER_SCHOOL.search(fold(ln)):
            continue
        own = dates_in(fold(ln))
        if own:
            found |= own                                           # the keyword's own line has its dates: the next line is other
        elif len(ln) <= HEADING and i + 1 < len(lines) and not _OTHER_SCHOOL.search(fold(lines[i + 1])):
            found |= dates_in(fold(ln + " " + lines[i + 1]))       # a short heading, its date on the next line (never a collège's: Codex)
    return sorted(d for d in found if season_of(d) is not None)


# ------------------------------------------------------------------------------------------------------------------ concours
# owner, 2026-11-18: a formation recruited through a concours (one exam for several schools) often has the CONCOURS's own
# information days and webinars. One row per concours: (key, name, the words of the formation's Parcoursup labels that name it,
# folded, and its official site). The site is read by the `suptracker-jpo` workflow (scripts/jpo_fetch.py, robots.txt honoured);
# it is shown only when a reading succeeded AND the page names the concours (`nomme`): a wrong or moved address shows nothing.
CONCOURS = (
    ("puissance_alpha", "Concours Puissance Alpha", r"\bconcours puissance alpha\b", "https://www.concourspuissancealpha.fr/", "puissance alpha"),
    ("avenir", "Concours Avenir", r"\bconcours avenir\b", "https://www.concours-avenir.fr/", "concours avenir"),
    ("geipi", "Concours Geipi Polytech", r"\bconcours geipi polytech\b", "https://www.geipi-polytech.org/", "geipi"),
    ("sesame", "Concours SESAME", r"\bconcours sesame\b", "https://www.concours-sesame.net/", "sesame"),
    ("advance", "Concours Advance", r"\bconcours advance\b", "https://www.concours-advance.fr/", "advance"),
    ("acces", "Concours ACCÈS", r"\bconcours acces\b", "https://www.concours-acces.com/", "acces"),
)
# an event line: a webinar or an online session, else an information day or open day; a line about registration, the exam
# or its results is never an event (the concours sites print those dates beside their sessions)
CONCOURS_EVENT = re.compile(r"webinaires?|webinars?|\bvisio|\blives?\b|portes?[\s-]+ouvertes?|\bjpo\b|"
                            r"(?:journees?|reunions?|sessions?|soirees?|matinees?) d.?information|\bsalons?\b")
CONCOURS_ONLINE = re.compile(r"webinaires?|webinars?|\bvisio|\blives?\b|\ben ligne\b|\ben distanciel\b|\bvirtuel")
CONCOURS_NOT = re.compile(r"\bepreuves?\b|\bresultats?\b|date limite|\bclotures?\b|\binscriptions? (?:sur|jusqu|du|avant)|"
                          r"\boraux?\b|\bentretiens?\b|\badmissibilit|\bconvocations?\b|\bpaiements?\b")
CONCOURS_AGENDA = 12      # more sessions than this in one season on one page: an agenda of every school, not the concours's own
# an event counts only when its own line (or heading + line) NAMES the concours: the concours agendas also list single schools'
# fairs and open days (SESAME: « LEM Strasbourg … salon Oriaction de Metz »), which are not the concours's (first real run)
CONCOURS_NAMES = {"puissance_alpha": r"\bpuissance alpha\b", "avenir": r"\bconcours avenir\b", "geipi": r"\bgeipi\b",
                  "sesame": r"\bsesame\b", "advance": r"\badvance\b", "acces": r"\bconcours acces\b"}
# a range of days « les 8-9 janvier 2027 », « du 19, 20 au 21 novembre » starts on its FIRST day (the date reader alone takes the last)
_DAY_RANGE = re.compile(r"\b(1er|\d{1,2})(?:\s*(?:-|–|,|et|au)\s*(?:1er|\d{1,2}))+\s+(" + "|".join(
    sorted(map(re.escape, _FOLD_MONTHS), key=len, reverse=True)) + r")\b")


def concours_of(labels: str) -> tuple | None:
    """The registry row of the concours a formation's Parcoursup labels name (folded words), or None."""
    t = fold(labels)
    return next((c for c in CONCOURS if re.search(c[2], t)), None)


def concours_events(text: str, fetched: date, concours: str | None = None) -> list[tuple[date, str]]:
    """(date, « en_ligne » | « information ») of the events a concours page prints: the event word and the date on the SAME
    line (or the next line under a short heading), the same date rules as the establishments' sites; never a line about
    registration, the exam or its results. With `concours`, only the events whose zone names it (CONCOURS_NAMES); a range of
    days counts from its first day."""
    lines = [_DAY_RANGE.sub(r"\1 \2", fold(ln.strip())) for ln in (text or "").splitlines()]
    named = re.compile(CONCOURS_NAMES[concours]) if concours else None
    s = current_season(fetched)
    out = {}
    for i, ln in enumerate(lines):
        if not CONCOURS_EVENT.search(ln) or CONCOURS_NOT.search(ln):
            continue
        zone = ln
        found = _dates_in(zone, s)
        if not found and len(ln) <= HEADING and i + 1 < len(lines) and not CONCOURS_NOT.search(lines[i + 1]):
            zone = ln + " " + lines[i + 1]
            found = _dates_in(zone, s)
        if named is not None and not named.search(zone):
            continue                                           # a school's own event listed on the concours's agenda
        kind = "en_ligne" if CONCOURS_ONLINE.search(zone) else "information"
        for d in found:
            if season_of(d) is not None and (d not in out or kind == "en_ligne"):
                out[d] = kind
    return sorted(out.items())


# --------------------------------------------------------------------------------------------------------------------- reading
def _read_csv_gz(p: Path) -> list[dict]:
    with gzip.open(p, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def read(d: Path = DIR) -> dict:
    """Every parsed date with its provenance, the establishments of the latest Onisep versions, the sites checked."""
    audit, dates, etabs, sites = [], [], {}, {}
    versions = []
    vf = d / "onisep" / "versions.csv"
    if vf.exists():
        with open(vf, encoding="utf-8", newline="") as f:
            versions = [r for r in csv.DictReader(f) if (d / "onisep" / r["file"]).exists()]
    else:
        audit.append("data/jpo/onisep/versions.csv missing")
    latest = {}
    for v in versions:
        if v["kind"] not in latest or v["as_of"] > latest[v["kind"]]["as_of"]:
            latest[v["kind"]] = v
    bad_parts = 0
    for v in versions:
        is_latest = latest[v["kind"]] is v
        for r in _read_csv_gz(d / "onisep" / v["file"]):
            uai = (r.get("uai") or "").strip().upper()
            if not re.fullmatch(r"\d{7}[A-Z]", uai):
                continue
            if is_latest:
                un, uu = univ_of(r.get("univ") or "")
                etabs[uai] = {"nom": r.get("nom") or None, "onisep_url": r.get("onisep_url") or None,
                              "modif": r.get("modif") or None, "kind": v["kind"], "univ_uai": uu, "univ_nom": un}
            parts, bad = parse_onisep(r.get("jpo") or "")
            bad_parts += len(bad)
            for p in parts:
                dates.append({"uai": uai, "debut": p["debut"], "fin": p["fin"], "heures": p["heures"],
                              "remarque": p["remarque"], "virtuel": p["virtuel"], "ref_url": p["voir"], "source": "onisep",
                              "as_of": v["as_of"], "latest": is_latest})
    if bad_parts:
        audit.append(f"{bad_parts} Onisep parts match no rule (not shown)")
    ef = d / "sites" / "etat.csv"
    if ef.exists():
        with open(ef, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                sites.setdefault(r["uai"], []).append({"url": r["url"], "status": r["status"], "checked": r["checked"]})
    xf = d / "sites" / "extraits.csv.gz"
    if xf.exists():
        rows = _read_csv_gz(xf)
        newest = {}
        for r in rows:
            k = (r["uai"], r["url"])
            if k not in newest or r["fetched"] > newest[k]:
                newest[k] = r["fetched"]
        for r in rows:
            try:
                fetched = date.fromisoformat(r["fetched"][:10])
            except ValueError:
                continue
            found = site_dates(r["text"], fetched)
            per_season = {}
            for dd in found:
                per_season[season_of(dd)] = per_season.get(season_of(dd), 0) + 1
            agenda = any(n > AGENDA for n in per_season.values())     # its dates only confirm Onisep's, never add one
            for dd in found:
                dates.append({"uai": r["uai"], "debut": dd, "fin": None, "heures": None, "remarque": None, "virtuel": False,
                              "ref_url": r["url"], "source": "site_agenda" if agenda else "site", "as_of": r["fetched"][:10],
                              "latest": r["fetched"] == newest[(r["uai"], r["url"])]})
    dates += fiche_dates(d.parent / "fiches", audit)
    conc, conc_sites = read_concours(d)
    return {"dates": dates, "etabs": etabs, "sites": sites, "audit": audit, "concours": conc, "concours_sites": conc_sites,
            "versions": [{k: v[k] for k in ("file", "kind", "as_of", "source")} for v in versions]}


def read_concours(d: Path = DIR) -> tuple[list[dict], list[dict]]:
    """The events read on the concours' official sites (data/jpo/concours, latest reading of each page flagged) and each
    site's reading status (`nomme`: the page names the concours)."""
    known = {c[0] for c in CONCOURS}
    events, sites = [], []
    ef = d / "concours" / "etat.csv"
    if ef.exists():
        with open(ef, encoding="utf-8", newline="") as f:
            sites = [r for r in csv.DictReader(f) if r.get("concours") in known]
    xf = d / "concours" / "extraits.csv.gz"
    if xf.exists():
        rows = [r for r in _read_csv_gz(xf) if r.get("concours") in known]
        newest = {}
        for r in rows:
            k = (r["concours"], r["url"])
            if k not in newest or r["fetched"] > newest[k]:
                newest[k] = r["fetched"]
        for r in rows:
            try:
                fetched = date.fromisoformat(r["fetched"][:10])
            except ValueError:
                continue
            ev = concours_events(r["text"], fetched, r["concours"])
            per_season = {}
            for dd, _ in ev:
                per_season[season_of(dd)] = per_season.get(season_of(dd), 0) + 1
            if any(n > CONCOURS_AGENDA for n in per_season.values()):
                continue
            for dd, kind in ev:
                events.append({"concours": r["concours"], "debut": dd, "kind": kind, "ref_url": r["url"], "as_of": r["fetched"][:10],
                               "latest": r["fetched"] == newest[(r["concours"], r["url"])]})
    return events, sites


def fiche_key(cod) -> str:
    return f"formation:{cod}"


FICHE_TEXT_COLS = ("complementaires_id", "conseils_id", "info_id")


def fiche_dates(fd: Path, audit: list) -> list[dict]:
    """The open days a formation's OWN Parcoursup fiche prints in its free texts (attendus complémentaires, conseils,
    informations), read by the site rules sentence by sentence (year printed or a weekday true for the fiche's campaign; no
    « publié le »; no collège line); a text printing more than AGENDA dates in a season is an agenda (salons, several
    campuses): never used. Keyed by formation (fiche_key), the reading day = the fiche's campaign (its January)."""
    af, tf = fd / "attendus.csv", fd / "textes.csv.gz"
    if not af.exists() or not tf.exists():
        audit.append("data/fiches: no attendus or texts (fiche open days not read)")
        return []
    with open(af, encoding="utf-8", newline="") as f:
        refs = [r for r in csv.DictReader(f)]
    need = {r[c] for r in refs for c in FICHE_TEXT_COLS if r.get(c)}
    texts = {}
    csv.field_size_limit(1 << 30)
    with gzip.open(tf, "rt", encoding="utf-8", newline="") as f:
        for row in csv.reader(f):
            if len(row) == 2 and row[0] in need:
                texts[row[0]] = row[1]
    lus = {}
    ef = fd / "etat.csv"
    if ef.exists():
        with open(ef, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r.get("status") == "ok" and r.get("lu_le"):
                    lus[(r["cod_aff_form"], r.get("session"))] = f"{r['lu_le'][:4]}-{r['lu_le'][4:6]}-{r['lu_le'][6:8]}"
    newest = {}
    for r in refs:
        newest[r["cod_aff_form"]] = max(newest.get(r["cod_aff_form"], ""), r["session"])
    cache, out = {}, []
    for r in refs:
        try:
            ses = int(r["session"])
        except ValueError:
            continue
        found = set()
        for c in FICHE_TEXT_COLS:
            tid = r.get(c)
            if not tid or tid not in texts:
                continue
            if (tid, ses) not in cache:
                t = texts[tid].replace(". ", ".\n").replace("; ", ";\n")
                ds = site_dates(t, date(ses, 1, 15))
                per = {}
                for dd in ds:
                    per[season_of(dd)] = per.get(season_of(dd), 0) + 1
                cache[(tid, ses)] = [] if any(n > AGENDA for n in per.values()) else ds
            found.update(cache[(tid, ses)])
        for dd in sorted(found):
            out.append({"uai": fiche_key(r["cod_aff_form"]), "debut": dd, "fin": None, "heures": None, "remarque": None,
                        "virtuel": False, "ref_url": None, "source": "fiche",
                        "as_of": lus.get((r["cod_aff_form"], r["session"]), f"{ses}-01-15"),
                        "latest": r["session"] == newest[r["cod_aff_form"]]})
    out += fiche_events(fd, audit)
    return out


EVT_JPO = re.compile(r"^journ[ée]es? portes? ouvertes?$", re.I)


def fiche_events(fd: Path, audit: list) -> list[dict]:
    """Lot N part 2 (owner 2026-12-18): the events of the fiche's « À savoir » block (reader 9, identite.csv `evenements`):
    type, days, hours, mode and link AS PRINTED. Only a fiche still read (etat ok) at its session, and only its OPEN DAYS: a
    webinar, an immersion or a fair can be off site (« Salons ou Forum » at a fair hall) and is another event than the open day
    this block lists, so it is left out (Codex, PR 261)."""
    idf, ef = fd / "identite.csv", fd / "etat.csv"
    if not idf.exists() or not ef.exists():
        return []
    lus = {}
    with open(ef, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("status") in ("ok", "sans_grille", "rejetee") and len(r.get("lu_le") or "") >= 8:
                lus[(r["cod_aff_form"], r.get("session") or "")] = f"{r['lu_le'][:4]}-{r['lu_le'][4:6]}-{r['lu_le'][6:8]}"
    out = []
    with open(idf, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            raw, c, ses = r.get("evenements") or "", r.get("cod_aff_form") or "", r.get("session") or ""
            if not raw or (c, ses) not in lus:
                continue
            try:
                evs = json.loads(raw)
            except ValueError:
                audit.append(f"data/fiches/identite.csv: unreadable events for {c}")
                continue
            for e in evs if isinstance(evs, list) else []:
                try:
                    d0 = date.fromisoformat(e["debut"])
                    d1 = date.fromisoformat(e["fin"]) if e.get("fin") else None
                except (KeyError, TypeError, ValueError):
                    continue
                if d1 is not None and d1 < d0:
                    continue
                typ = str(e.get("type") or "").strip()[:80]
                if not EVT_JPO.match(typ):
                    continue
                lien = e.get("lien") if isinstance(e.get("lien"), str) and e["lien"].startswith("https://") else None
                h = e.get("heures") if isinstance(e.get("heures"), str) and re.fullmatch(r"\d{1,2}h\d{2} à \d{1,2}h\d{2}", e["heures"]) else None
                out.append({"uai": fiche_key(c), "debut": d0, "fin": d1, "heures": h,
                            "remarque": None, "virtuel": e.get("mode") == "virtuel",
                            "ref_url": lien, "source": "fiche", "as_of": lus[(c, ses)], "latest": True})
    return out


_UNIV = re.compile(r"^(.*\S)\s*\((\d{7}[A-Z])\)\s*$")


def univ_of(label: str) -> tuple[str | None, str | None]:
    """« Université du Littoral Côte d'Opale (0595964M) » -> (name, UAI), only for a UNIVERSITY (the word in its name):
    another attachment (an institute, a group) is not a university."""
    m = _UNIV.match((label or "").strip())
    if not m or "universit" not in fold(m.group(1)):
        return None, None
    return m.group(1), m.group(2)


TABLES = ("jpo_date", "jpo_etab", "jpo_site", "jpo_meta", "jpo_concours", "jpo_concours_site")


def build(con, d: Path = DIR, textes: Path | None = None) -> dict:
    """jpo_date (every date read, with provenance), jpo_etab (latest Onisep establishments and their university), jpo_site
    (sites checked), jpo_meta (versions and audit). Written in the file BESIDE the warehouse (rapport_textes.duckdb, like the
    communes): in the warehouse they pushed it over its 95 MB budget (2026-11-16). Tests without that file keep them in core."""
    from . import rapports as RP
    data = read(d) if d.exists() else {"dates": [], "etabs": {}, "sites": {}, "audit": ["data/jpo missing"], "versions": []}
    rows = sorted({(r["uai"], r["debut"], r["fin"], r["heures"], r["remarque"], r["virtuel"], r["ref_url"], r["source"], r["as_of"],
                    r["latest"]) for r in data["dates"]}, key=lambda t: tuple("" if x is None else str(x) for x in t))
    erows = [[u, e["nom"], e["onisep_url"], e["modif"], e["kind"], e.get("univ_uai"), e.get("univ_nom")]
             for u, e in sorted(data["etabs"].items())]
    srows = [[u, s["url"], s["status"], s["checked"]] for u, ss in sorted(data["sites"].items()) for s in ss]
    crows = sorted({(e["concours"], e["debut"], e["kind"], e["ref_url"], e["as_of"], e["latest"]) for e in data.get("concours", [])},
                   key=lambda t: tuple(str(x) for x in t))
    csrows = sorted({(r["concours"], r["url"], r["status"], r["checked"], r.get("nomme") == "1") for r in data.get("concours_sites", [])},
                    key=lambda t: tuple(str(x) for x in t))

    def write(c, p):
        c.execute(f"""CREATE OR REPLACE TABLE {p}jpo_date (uai VARCHAR, debut DATE, fin DATE, heures VARCHAR, remarque VARCHAR,
                      virtuel BOOLEAN, ref_url VARCHAR, source VARCHAR, as_of VARCHAR, latest BOOLEAN)""")
        if rows:
            RP._insert(c, f"INSERT INTO {p}jpo_date VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [list(r) for r in rows])
        c.execute(f"""CREATE OR REPLACE TABLE {p}jpo_etab (uai VARCHAR, nom VARCHAR, onisep_url VARCHAR, modif VARCHAR, kind VARCHAR,
                      univ_uai VARCHAR, univ_nom VARCHAR)""")
        if erows:
            RP._insert(c, f"INSERT INTO {p}jpo_etab VALUES (?, ?, ?, ?, ?, ?, ?)", erows)
        c.execute(f"CREATE OR REPLACE TABLE {p}jpo_site (uai VARCHAR, url VARCHAR, status VARCHAR, checked VARCHAR)")
        if srows:
            RP._insert(c, f"INSERT INTO {p}jpo_site VALUES (?, ?, ?, ?)", srows)
        c.execute(f"""CREATE OR REPLACE TABLE {p}jpo_concours (concours VARCHAR, debut DATE, kind VARCHAR, ref_url VARCHAR,
                      as_of VARCHAR, latest BOOLEAN)""")
        if crows:
            RP._insert(c, f"INSERT INTO {p}jpo_concours VALUES (?, ?, ?, ?, ?, ?)", [list(r) for r in crows])
        c.execute(f"""CREATE OR REPLACE TABLE {p}jpo_concours_site (concours VARCHAR, url VARCHAR, status VARCHAR, checked VARCHAR,
                      nomme BOOLEAN)""")
        if csrows:
            RP._insert(c, f"INSERT INTO {p}jpo_concours_site VALUES (?, ?, ?, ?, ?)", [list(r) for r in csrows])
        c.execute(f"CREATE OR REPLACE TABLE {p}jpo_meta (data VARCHAR)")
        c.execute(f"INSERT INTO {p}jpo_meta VALUES (?)",
                  [json.dumps({"versions": data["versions"], "audit": data["audit"]}, ensure_ascii=False)])

    if textes is None or not Path(textes).exists():
        write(con, "core.")
    else:
        import duckdb
        for t in TABLES:
            con.execute(f"DROP TABLE IF EXISTS core.{t}")         # never a stale copy in the warehouse beside the file's
        RP._texts_con.cache_clear()                                # no read-only handle on the file while it is written
        tc = duckdb.connect(str(textes))
        try:
            write(tc, "")
            tc.execute("CHECKPOINT")
        finally:
            tc.close()
    return {"dates": len(rows), "etablissements": len(erows), "concours": len(crows), "audit": data["audit"]}


def _src(con):
    """(cursor, table prefix) where the open days live: the warehouse (tests) or the file beside it; (None, None) before."""
    try:
        con.execute("SELECT 1 FROM core.jpo_date LIMIT 0")
        return con, "core."
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import rapports as RP
        db = con.execute("SELECT path FROM duckdb_databases() WHERE database_name = current_database()").fetchone()
        f = RP.textes_path(Path(db[0])) if db and db[0] else None
        if f is None or not f.exists():
            return None, None
        c = RP._texts_con(str(f), f.stat().st_mtime_ns).cursor()
        c.execute("SELECT 1 FROM jpo_date LIMIT 0")
        return c, ""
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001  (a file built before the open days)
        return None, None


# ------------------------------------------------------------------------------------------------------------------- serving
def https(url: str | None) -> str | None:
    return url if url and url.startswith("https://") and not re.search(r"[\s\"'<>]", url) else None


def _uais(con, cod: str) -> list[str]:
    """The formation's SIES UAI (latest campaign), then its cartographie UAI: exact codes only."""
    out = []
    r = con.execute("SELECT cod_uai FROM core.formation_year WHERE cod_aff_form = ? ORDER BY session DESC LIMIT 1",
                    [cod]).fetchone()
    if r and r[0]:
        out.append(str(r[0]).strip().upper())
    try:
        c = con.execute("SELECT etab_uai FROM core.cartographie WHERE cod_aff_form = ?", [cod]).fetchone()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001  (a warehouse without the cartographie table)
        c = None
    if c and c[0] and str(c[0]).strip().upper() not in out:
        out.append(str(c[0]).strip().upper())
    if not out and (u := _carte_neuve(con, cod, "etab_uai")) and u[0]:        # audit 10, PR 2: a formation new on the newest map
        out.append(str(u[0]).strip().upper())
    return out


def _carte_neuve(con, cod: str, cols: str) -> tuple | None:
    """`cols` of the newest map's row of a code (core.carto_nouvelle), None without that table (an older warehouse)."""
    try:
        return con.execute(f"SELECT {cols} FROM core.carto_nouvelle WHERE cod_aff_form = ?", [cod]).fetchone()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        return None


def _has(con) -> bool:
    return _src(con)[0] is not None


# audit 7 round 2 (M. Dubois): an IUT's site has one page per BUT specialty (« portes-ouvertes-2027-b-u-t-gaco »); a date read on
# the page of ANOTHER specialty is not this formation's open day. A page counts as a specialty's when its address carries the BUT
# marker (« but » or « b-u-t ») and one of these exact address words; the formation keeps it only when its own title carries the
# specialty's name (folded). Fixed list, exact words, never fuzzy.
BUT_PAGE = {
    "gaco": "gestion administrative et commerciale des organisations", "gea": "gestion des entreprises et des administrations",
    "tc": "techniques de commercialisation", "mmi": "metiers du multimedia et de l internet", "info": "informatique",
    "informatique": "informatique", "rt": "reseaux et telecommunications", "geii": "genie electrique et informatique industrielle",
    "gmp": "genie mecanique et productique", "gb": "genie biologique", "gccd": "genie civil", "gcgp": "genie chimique",
    "qlio": "qualite logistique industrielle et organisation", "mlt": "management de la logistique et des transports",
    "cj": "carrieres juridiques", "csd": "carrieres sociales", "infocom": "information communication", "sd": "science des donnees",
    "stid": "science des donnees", "hse": "hygiene securite environnement", "mp": "mesures physiques", "chimie": "chimie",
    "pec": "packaging emballage et conditionnement", "gim": "genie industriel et maintenance",
    "mt2e": "metiers de la transition et de l efficacite energetiques",   # the published label is plural (Codex)
}


def other_specialty_page(url: str | None, label: str | None) -> bool:
    """True when `url` is the page of a BUT specialty that `label` (the formation's title) does not carry."""
    if not url or not label:
        return False
    path = re.sub(r"^[a-z]+://[^/]+", "", str(url).lower())
    toks = [t for t in re.split(r"[^a-z0-9]+", path) if t]
    joined = "-".join(toks)
    if "but" not in toks and "b-u-t" not in joined:
        return False
    names = {BUT_PAGE[t] for t in toks if t in BUT_PAGE}
    own = " " + re.sub(r"[^a-z0-9]+", " ", fold(label)) + " "
    return bool(names) and not any(f" {n} " in own for n in names)


def for_uais(con, uais: list[str], today: date, label: str | None = None) -> dict | None:
    """The block of a list of establishments for the season of `today` (see the module's rules). With the formation's `label`,
    a site date read on another BUT specialty's page is left out (other_specialty_page)."""
    c, p = _src(con)
    if not uais or c is None:
        return None
    s = current_season(today)
    w0, w1 = window(s)
    ph = ", ".join("?" * len(uais))
    rows = c.execute(f"""SELECT uai, debut, fin, heures, remarque, virtuel, ref_url, source, as_of, latest FROM {p}jpo_date
                         WHERE uai IN ({ph})""", uais).fetchall()
    etabs = {r[0]: {"nom": r[1], "onisep_url": https(r[2]), "modif": r[3]}
             for r in c.execute(f"SELECT uai, nom, onisep_url, modif FROM {p}jpo_etab WHERE uai IN ({ph})", uais).fetchall()}
    checked = {}
    for u, url, status, when in c.execute(f"SELECT uai, url, status, checked FROM {p}jpo_site WHERE uai IN ({ph})",
                                          uais).fetchall():
        if status == "ok" and (u not in checked or when > checked[u]["checked"]):
            checked[u] = {"url": https(url), "checked": when}
    cur, past = {}, []
    for uai, debut, fin, heures, remarque, virtuel, ref_url, source, as_of, latest in rows:
        ses = season_of(debut)
        if ses is None:
            continue
        if source in ("site", "site_agenda") and other_specialty_page(ref_url, label):
            continue
        if ses == s and w0 <= debut <= w1:
            if not latest and debut >= today:
                continue                              # a future date the newest version no longer lists: never announced
            k = (uai, debut)
            e = cur.setdefault(k, {"uai": uai, "date": debut.isoformat(), "fin": None, "heures": None, "remarque": None,
                                   "virtuel": False, "onisep": False, "fiche": None, "site": None, "lu_le": None, "_own": False})
            if source == "fiche":
                e["fiche"] = as_of
                # lot N part 2: the « À savoir » block prints hours, mode, link and type (the free texts give none of them)
                e["fin"] = e["fin"] or (fin.isoformat() if fin else None)
                e["heures"] = e["heures"] or heures
                e["remarque"] = e["remarque"] or remarque
                e["virtuel"] = e["virtuel"] or bool(virtuel)
                e["voir"] = e.get("voir") or https(ref_url)
            elif source == "onisep":
                e["onisep"] = True
                e["fin"] = e["fin"] or (fin.isoformat() if fin else None)
                e["heures"] = e["heures"] or heures
                e["remarque"] = e["remarque"] or remarque
                e["virtuel"] = e["virtuel"] or bool(virtuel)
                e["voir"] = e.get("voir") or https(ref_url)
            else:
                e["_own"] = e["_own"] or source == "site"
                if e["site"] is None or as_of > (e["lu_le"] or ""):
                    e["site"], e["lu_le"] = https(ref_url), as_of
        elif ses < s and ses >= s - MAX_PAST_SEASONS and source != "site_agenda":
            past.append(debut)
    # a site date only CONFIRMS a date Onisep lists for an establishment that has Onisep dates this season (a site often
    # shows another campus or component); it is added only where Onisep has none, and never from an agenda page
    # (the formation's own fiche counts like Onisep: a formation whose fiche gives a date takes no site-only date)
    with_onisep = {e["uai"] for e in cur.values() if e["onisep"]}
    own_fiche = any(e["fiche"] for e in cur.values())
    dates = [e for e in cur.values()
             if e["onisep"] or e["fiche"] or (e.pop("_own") and e["uai"] not in with_onisep and not own_fiche)]
    # the fiche's date and the establishment's same date are one open day; the fiche's details (« À savoir »: hours, last
    # day, mode, link, type) fill what the establishment's entry lacks before the duplicate goes (Codex, PR 261)
    fiche_days = {e["date"]: e for e in dates if e["fiche"] and e["uai"].startswith("formation:")}
    dates = [e for e in dates if not (e["uai"].startswith("formation:") and any(
        x["date"] == e["date"] and not x["uai"].startswith("formation:") for x in dates))]
    for e in dates:
        e.pop("_own", None)
        f = fiche_days.get(e["date"])
        if f is not None and f is not e:
            e["fiche"] = e["fiche"] or f["fiche"]
            fill_details(e, f)
            e["virtuel"] = e["virtuel"] or f["virtuel"]
    dates.sort(key=lambda e: (e["date"], e["uai"]))
    # a fiche-only day has no real UAI: its time zone is the establishment's, from the formation's first real UAI (an open day
    # at 9:00 in La Réunion is 5:00Z, not 8:00Z; Codex, PR 261)
    real = next((u for u in uais if u and not str(u).startswith("formation:")), None)
    for e in dates:
        tz = ICS_TZ.get(str(real if e["uai"].startswith("formation:") else e["uai"])[:3])
        if tz:
            e["tz"] = tz
        e["source"] = ("onisep_site" if e["onisep"] and e["site"] else "onisep" if e["onisep"]
                       else "fiche" if e["fiche"] and not e["site"] else "fiche_site" if e["fiche"] else "site")
        e["nom"] = (etabs.get(e["uai"]) or {}).get("nom")
    out = {"saison": {"debut": w0.isoformat(), "fin": w1.isoformat(), "annees": f"{s - 1}-{s}"},
           "dates": dates, "etablissements": [{"uai": u, **etabs[u]} for u in uais if u in etabs],
           "sites_verifies": [{"uai": u, **checked[u]} for u in uais if u in checked],
           "environ": None if dates else approx(past)}
    # a site read without a date is an answer too, even of an establishment Onisep does not list (Codex, PR 303)
    if not dates and not out["environ"] and not out["etablissements"] and not out["sites_verifies"]:
        return None
    return out


def university(con, uais: list[str]) -> tuple[str, str] | None:
    """The university the formation's establishment belongs to, as Onisep links it (« université de rattachement »), or the
    establishment itself when Onisep names a university attachment for it; None otherwise."""
    if not uais:
        return None
    c, p = _src(con)
    if c is None:
        return None
    try:
        ph = ", ".join("?" * len(uais))
        rows = c.execute(f"SELECT uai, univ_uai, univ_nom FROM {p}jpo_etab WHERE uai IN ({ph})", uais).fetchall()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001  (a file before the university link)
        return None
    by = {u: (uu, un) for u, uu, un in rows}
    for u in uais:
        uu, un = by.get(u, (None, None))
        if uu and un and uu not in uais:
            return uu, un
    return None


def for_concours(con, cod: str, today: date) -> dict | None:
    """The concours block of a formation recruited through a concours of the registry: its name, its official site (only when
    a reading succeeded and named the concours), the events of the season read on that site (latest readings; a passed one
    flagged), each with the page read and the day it was read. None for a formation of no concours of the registry."""
    try:
        r = con.execute("""SELECT lib_for_voe_ins, lib_comp_voe_ins FROM core.formation_year WHERE cod_aff_form = ?
                           ORDER BY session DESC LIMIT 1""", [cod]).fetchone()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001  (a warehouse without the labels)
        return None
    k = concours_of(" ".join(x or "" for x in r)) if r else None
    if k is None:
        return None
    out = {"cle": k[0], "nom": k[1], "site": None, "lu_le": None, "dates": []}
    c, p = _src(con)
    if c is None:
        return out
    try:
        sites = c.execute(f"SELECT url, status, checked, nomme FROM {p}jpo_concours_site WHERE concours = ?", [k[0]]).fetchall()
        rows = c.execute(f"SELECT debut, kind, ref_url, as_of FROM {p}jpo_concours WHERE concours = ? AND latest", [k[0]]).fetchall()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001  (a file built before the concours)
        return out
    ok = sorted((s for s in sites if s[1] == "ok" and s[3]), key=lambda s: s[2], reverse=True)
    if ok:
        out["site"], out["lu_le"] = https(ok[0][0]) or https(k[3]), ok[0][2]
    s = current_season(today)
    w0, w1 = window(s)
    best = {}
    for debut, kind, url, as_of in rows:
        if season_of(debut) == s and w0 <= debut <= w1 and (debut not in best or kind == "en_ligne"):
            best[debut] = {"date": debut.isoformat(), "kind": kind, "url": https(url), "lu_le": as_of, "passee": debut < today}
    out["dates"] = [best[d] for d in sorted(best)] if out["site"] else []
    return out


def for_formation(con, cod: str, today: date | None = None) -> dict | None:
    """The formation's block: its establishment(s) and its own fiche. No date this season: the open days of the UNIVERSITY it
    belongs to (owner, 2026-11-16), named; then the period of past seasons (own first, else the university's). A formation
    recruited through a concours of the registry also carries the concours's own sessions (`concours`, owner 2026-11-18)."""
    today = today or datetime.now().date()
    res = _for_formation(con, cod, today)
    conc = for_concours(con, cod, today)
    if conc is None:
        return res
    if res is None:
        s = current_season(today)
        w0, w1 = window(s)
        res = {"saison": {"debut": w0.isoformat(), "fin": w1.isoformat(), "annees": f"{s - 1}-{s}"}, "dates": [],
               "etablissements": [], "sites_verifies": [], "environ": None}
    res["concours"] = conc
    return res


def _for_formation(con, cod: str, today: date) -> dict | None:
    uais = _uais(con, cod)
    try:   # a warehouse without the published label (crafted tests) reads no label: nothing is dropped then
        r = con.execute("SELECT fil_lib_voe_acc FROM core.formation_year WHERE cod_aff_form = ? ORDER BY session DESC LIMIT 1",
                        [cod]).fetchone()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        r = None
    label = r[0] if r else None
    if label is None:
        try:
            r = con.execute("SELECT * FROM core.cartographie WHERE cod_aff_form = ? LIMIT 1", [cod]).fetchdf()
            label = " ".join(str(v) for v in r.iloc[0].tolist()) if len(r) else None
        except duckdb.OutOfMemoryException:
            raise
        except Exception:  # noqa: BLE001
            label = None
    if label is None and (n := _carte_neuve(con, cod, "nom_long, mention_lib")):
        label = " ".join(str(v) for v in n if v) or None
    own = for_uais(con, uais + [fiche_key(cod)], today, label)
    # SC-18: « no date » is said of a site that was READ, never of one SupCompass could not open (the formation's own, not its university's)
    lu = bool(own and own["sites_verifies"])
    if own:
        own["site_lu"] = lu
    if own and own["dates"]:
        return own
    u = university(con, uais)
    ub = for_uais(con, [u[0]], today) if u else None
    if ub and (ub["dates"] or (ub["environ"] and not (own and own["environ"]))):
        ub["universite"], ub["site_lu"] = {"uai": u[0], "nom": u[1]}, lu
        if not ub["dates"] and own and own["environ"]:
            ub["environ"] = own["environ"]
        return ub
    return own


def meta(con) -> dict:
    c, p = _src(con)
    try:
        r = c.execute(f"SELECT data FROM {p}jpo_meta").fetchone() if c is not None else None
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        return {}
    return json.loads(r[0]) if r else {}


def csv_text(rows: list[dict], cols: list[str]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({c: r.get(c, "") for c in cols})
    return buf.getvalue()


# ---------------------------------------------------------------------------------------------- PR 16 (owner, 2026-11-27)
# « Portes ouvertes et webinaires » of the student's list (Mes vœux, an .ics file) and « près de chez moi » (every open day of
# the season, the distance computed in the browser). The SAME rules as the formation page: every line comes from
# for_formation / for_concours (red team PO1 compares them), nothing typed, the source of each line said, « à vérifier ».
LISTE_MAX = 10


def _names(con, codes: list[str]) -> dict:
    """{code: (establishment, formation)} from the latest campaign of each code, else the cartographie (an offer)."""
    out = {}
    if not codes:
        return out
    ph = ", ".join("?" * len(codes))
    for c, e, f in con.execute(f"""SELECT cod_aff_form, any_value(g_ea_lib_vx ORDER BY session DESC),
                                         any_value(lib_for_voe_ins ORDER BY session DESC)
                                  FROM core.formation_year WHERE cod_aff_form IN ({ph}) GROUP BY 1""", codes).fetchall():
        out[c] = (e, f)
    missing = [c for c in codes if c not in out]
    if missing:
        try:
            ph = ", ".join("?" * len(missing))
            for c, e, f in con.execute(f"""SELECT cod_aff_form, etab_nom, nom_long FROM core.cartographie
                                          WHERE cod_aff_form IN ({ph})""", missing).fetchall():
                out[c] = (e, f)
        except duckdb.OutOfMemoryException:
            raise
        except Exception:  # noqa: BLE001  (a cartographie without those columns: the page has the names)
            pass
    for c in (c for c in codes if c not in out):
        if n := _carte_neuve(con, c, "etab_nom, nom_long"):
            from .nouvelle import nom
            out[c] = (nom(n[0]), n[1])
    return out


def for_list(con, codes: list[str], today: date | None = None) -> dict:
    """The student's list (codes only): each formation's block (for_formation, the concours apart and counted once)."""
    today = today or datetime.now().date()
    s = current_season(today)
    w0, w1 = window(s)
    names = _names(con, codes)
    out = {"saison": {"debut": w0.isoformat(), "fin": w1.isoformat(), "annees": f"{s - 1}-{s}"}, "aujourdhui": today.isoformat(),
           "formations": [], "concours": {}}
    for c in codes:
        b = for_formation(con, c, today)
        conc = b.pop("concours", None) if b else None
        if conc:
            out["concours"].setdefault(conc["cle"], {**conc, "formations": []})["formations"].append(c)
        e, f = names.get(c, (None, None))
        out["formations"].append({"cod_aff_form": c, "etablissement": e, "formation": f, "jpo": b,
                                  "concours": conc["cle"] if conc else None})
    return out


SRC_WORDS = {"onisep": "Onisep", "onisep_site": "Onisep, date retrouvée sur le site de l'établissement",
             "fiche": "fiche Parcoursup de la formation", "fiche_site": "fiche Parcoursup de la formation et site de l'établissement",
             "site": "site de l'établissement"}


DETAIL_KEYS = ("fin", "heures", "remarque", "voir")


def fill_details(dst: dict, src: dict) -> dict:
    """The details (last day, hours, remark, link) a same-day event lacks, taken from another formation's copy of it: two
    formations of one establishment may carry one open day, the fiche's « À savoir » details on one of them only (Codex,
    PR 261). The agenda, the list's calendar and the page's list (`jpoFill`) all merge this way, whatever the order."""
    for k in DETAIL_KEYS:
        if not dst.get(k) and src.get(k):
            dst[k] = https(src[k]) if k == "voir" else src[k]
    return dst


def ics_list(lst: dict) -> str:
    """The list's coming dates (today included) as all-day events: one event per establishment, day and kind (on site / online),
    the formations of the list it concerns named; the concours's sessions once. Every event says its source and « à vérifier »."""
    from . import calendrier as CAL
    today = lst["aujourdhui"]
    stamp = today.replace("-", "") + "T000000Z"
    ev: dict = {}
    for f in lst["formations"]:
        b = f["jpo"] or {}
        who = (b.get("universite") or {}).get("nom")
        for e in b.get("dates") or []:
            if (e.get("fin") or e["date"]) < today:
                continue
            k = (e["uai"], e["date"], bool(e["virtuel"]))
            x = ev.setdefault(k, {"e": dict(e), "nom": who or e.get("nom") or f["etablissement"] or "l'établissement", "forms": []})
            fill_details(x["e"], e)
            x["forms"].append(f["formation"] or f["cod_aff_form"])
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SupCompass//Portes ouvertes de ma liste//FR", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:Portes ouvertes de ma liste"]

    def add(uid, d1, d2, summary, desc):
        end = date.fromordinal(date.fromisoformat(d2 or d1).toordinal() + 1)
        for ln in ("BEGIN:VEVENT", f"UID:{uid}@supcompass", f"DTSTAMP:{stamp}", f"DTSTART;VALUE=DATE:{date.fromisoformat(d1):%Y%m%d}",
                   f"DTEND;VALUE=DATE:{end:%Y%m%d}", f"SUMMARY:{CAL._ics_text(summary)}", f"DESCRIPTION:{CAL._ics_text(desc)}", "END:VEVENT"):
            lines.extend(CAL._fold_line(ln))

    for (uai, d, virt), x in sorted(ev.items(), key=lambda kv: (kv[0][1], kv[0][0], kv[0][2])):
        e = x["e"]
        kind = "Portes ouvertes en ligne" if virt else "Portes ouvertes"
        desc = (f"{kind} : {x['nom']}{', ' + e['heures'] if e.get('heures') else ''}{' (' + e['remarque'] + ')' if e.get('remarque') else ''}. Pour : {' ; '.join(sorted(set(x['forms'])))}. "
                f"Source : {SRC_WORDS.get(e.get('source'), 'Onisep')}. À vérifier sur le site de l'établissement avant de vous déplacer."
                + (f" {https(e.get('voir'))}" if https(e.get("voir")) else ""))
        add(f"jpo-{re.sub(r'[^A-Za-z0-9]', '', uai)}-{d}-{'l' if virt else 'p'}", d, e.get("fin"), f"{kind} : {x['nom']}", desc)
    for k, c in sorted(lst["concours"].items()):
        for e in c.get("dates") or []:
            if e["date"] < today:
                continue
            what = "webinaire" if e["kind"] == "en_ligne" else "journée ou réunion d'information"
            desc = (f"{c['nom']} : {what}, lu sur le site du concours le {e['lu_le']}. À vérifier."
                    + (f" {https(e.get('url'))}" if https(e.get("url")) else ""))
            add(f"concours-{k}-{e['date']}-{e['kind']}", e["date"], None, f"{c['nom']} : {what}", desc)
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# owner, 2026-12-18 (« ajouter les deux »): the open-days page saves ONE date or the dates it lists to the student's agenda. The
# file is written IN THE BROWSER (app.js `poIcs`, nothing is sent: the list depends on the place chosen); this is its oracle.
# One all-day event per date as the page shows it, its source and « à vérifier », the formations named (ICS_FORMS at most).
ICS_FORMS = 10
# independent review 9: the hours the page prints (« 9h00 à 12h00 », every one of the season's) make a timed event on a single
# day, in the place's own local time (floating time: Réunion's 9h00 stays 9h00); a reminder the day before; the place
ICS_HEURES = re.compile(r"^(\d{1,2})h(\d{2}) à (\d{1,2})h(\d{2})$")
ICS_VERIF_PLACE = "À vérifier sur le site de l'établissement avant de vous déplacer."
ICS_VERIF_LIGNE = "Vérifiez l'horaire et le lien de connexion sur le site de l'établissement."


def ics_heures(x: dict) -> tuple[str, str] | None:
    """(start, end) as HHMM00 when the date is ONE day and its hours read « HhMM à HhMM » with start < end, else None."""
    m = ICS_HEURES.match(_one_line(x.get("heures")))
    if not m or x.get("fin"):
        return None
    h1, m1, h2, m2 = (int(g) for g in m.groups())
    if h1 > 23 or h2 > 23 or m1 > 59 or m2 > 59 or (h1, m1) >= (h2, m2):
        return None
    return f"{h1:02d}{m1:02d}00", f"{h2:02d}{m2:02d}00"


def _one_line(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


# independent review 11: hours are the establishment's own clock; written in UTC so a calendar elsewhere shows them right.
# The zone comes from the UAI's département (overseas), else metropolitan France.
ICS_TZ = {"971": "America/Guadeloupe", "972": "America/Martinique", "973": "America/Cayenne", "974": "Indian/Reunion",
          "975": "America/Miquelon", "976": "Indian/Mayotte", "983": "Pacific/Noumea", "984": "Pacific/Tahiti", "986": "Pacific/Wallis"}


def ics_tz(x: dict) -> str:
    return x["tz"] if x.get("tz") in ICS_TZ.values() else ICS_TZ.get(str(x.get("uai") or "")[:3], "Europe/Paris")


def ics_utc(day: str, hhmmss: str, tz: str) -> str:
    from datetime import timezone
    from zoneinfo import ZoneInfo
    d = date.fromisoformat(day)
    t = datetime(d.year, d.month, d.day, int(hhmmss[:2]), int(hhmmss[2:4]), tzinfo=ZoneInfo(tz)).astimezone(timezone.utc)
    return f"{t:%Y%m%dT%H%M%S}Z"


def ics_page(x: dict, formations: dict, origin: str) -> str:
    """The SupCompass page of the event's first formation that has one (an apprenticeship offer has none), for a date with
    no page of its own (independent review 13)."""
    for c in x.get("formations") or []:
        if re.fullmatch(r"\d+", str(c)) and (formations.get(c) or [None, None])[1] is not False:
            return f"{origin}/formation/{c}" if origin else ""
    return ""


def ics_agenda(events: list, formations: dict, today: str, origin: str = "") -> str:
    from . import calendrier as CAL
    stamp = today.replace("-", "") + "T000000Z"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SupCompass//Portes ouvertes et webinaires//FR", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:Portes ouvertes et webinaires"]
    for x in events:
        kind = "Portes ouvertes en ligne" if x.get("virtuel") else "Portes ouvertes"
        nom = _one_line(x.get("nom")) or "l'établissement"
        names = list(dict.fromkeys(_one_line((formations.get(c) or [c])[0]) for c in x.get("formations") or []))
        pour = " ; ".join(names[:ICS_FORMS]) + (f" et {len(names) - ICS_FORMS} autres" if len(names) > ICS_FORMS else "")
        ville = "" if x.get("virtuel") else _one_line(x.get("ville"))
        src = https(x.get("site")) if x.get("source") == "site" else https(x.get("voir"))
        page = "" if src else ics_page(x, formations, origin)
        url = src or page
        heures = _one_line(x.get("heures"))
        rem = _one_line(x.get("remarque"))
        desc = (f"{kind} : {nom}{', ' + ville if ville else ''}{', de ' + heures if heures else ', horaires non indiqués'}{' (' + rem + ')' if rem else ''}."
                f"{' Pour : ' + pour + '.' if pour else ''} Source : {SRC_WORDS.get(x.get('source'), 'Onisep')}."
                f" {ICS_VERIF_LIGNE if x.get('virtuel') else ICS_VERIF_PLACE}{' ' + src if src else ' Page de la formation : ' + page if page else ''}")
        d1 = date.fromisoformat(x["date"])
        end = date.fromordinal(date.fromisoformat(x.get("fin") or x["date"]).toordinal() + 1)
        hh = ics_heures(x)
        when = ([f"DTSTART:{ics_utc(x['date'], hh[0], ics_tz(x))}", f"DTEND:{ics_utc(x['date'], hh[1], ics_tz(x))}"] if hh
                else [f"DTSTART;VALUE=DATE:{d1:%Y%m%d}", f"DTEND;VALUE=DATE:{end:%Y%m%d}"])
        lieu = "En ligne" if x.get("virtuel") else (f"{nom}, {ville}" if ville else "")
        uid = f"jpo-{re.sub(r'[^A-Za-z0-9]', '', str(x.get('uai') or ''))}-{x['date']}-{'l' if x.get('virtuel') else 'p'}"
        summary = CAL._ics_text(kind + " : " + nom)
        for ln in ("BEGIN:VEVENT", f"UID:{uid}@supcompass", f"DTSTAMP:{stamp}", *when, f"SUMMARY:{summary}",
                   *([f"LOCATION:{CAL._ics_text(lieu)}"] if lieu else []), f"DESCRIPTION:{CAL._ics_text(desc)}",
                   *([f"URL:{url}"] if url else []), "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:Demain : {summary}", "TRIGGER:-P1D", "END:VALARM", "END:VEVENT"):
            lines.extend(CAL._fold_line(ln))
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def agenda(con, today: date | None = None) -> dict:
    """Every open day of the season of `today` for the formations the search page lists (carte layer: latest SIES campaign and
    the apprenticeship offers listed apart), ONE event per establishment, day and kind, with the formations it concerns; a
    university's open days stand for its formations without a date of their own (named « Université X »); the concours's
    sessions apart. Built at build time (`today` = that day): the page flags a passed date itself. Coverage measured, printed."""
    from . import carte as CA
    today = today or datetime.now().date()
    s = current_season(today)
    w0, w1 = window(s)
    by_dip, _, _ = CA._layer(con)
    rows = [f for fs in by_dip.values() for f in fs]
    c, p = _src(con)
    # the establishments with a date of this season (own, fiche or university), to call the formation's own rules only there
    live = set()
    if c is not None:
        live = {r[0] for r in c.execute(f"SELECT DISTINCT uai FROM {p}jpo_date WHERE debut BETWEEN ? AND ?", [w0, w1]).fetchall()}
        univ = dict(c.execute(f"SELECT uai, univ_uai FROM {p}jpo_etab WHERE univ_uai IS NOT NULL").fetchall())
        try:
            read_ok = {r[0] for r in c.execute(f"SELECT DISTINCT uai FROM {p}jpo_site WHERE status = 'ok'").fetchall()}
        except duckdb.OutOfMemoryException:
            raise
        except Exception:  # noqa: BLE001  (no site table: no site is said read)
            read_ok = set()
    else:
        univ, read_ok = {}, set()
    sies = dict(con.execute("""SELECT cod_aff_form, any_value(cod_uai ORDER BY session DESC) FROM core.formation_year
                               GROUP BY 1""").fetchall())
    try:
        carto = dict(con.execute("SELECT cod_aff_form, etab_uai FROM core.cartographie").fetchall())
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        carto = {}
    try:                       # audit 10, PR 2: the formations new on the newest map, read as `_uais` reads them (their page has the dates)
        for cod, u in con.execute("SELECT cod_aff_form, etab_uai FROM core.carto_nouvelle").fetchall():
            if not sies.get(cod) and not carto.get(cod):
                carto[cod] = u
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001  (an older warehouse)
        pass
    # the concours of a formation: the SAME labels as for_concours (its latest campaign's lib_for_voe_ins + lib_comp_voe_ins)
    labels = {cod: " ".join(x or "" for x in (a, b)) for cod, a, b in con.execute(
        """SELECT cod_aff_form, any_value(lib_for_voe_ins ORDER BY session DESC), any_value(lib_comp_voe_ins ORDER BY session DESC)
           FROM core.formation_year GROUP BY 1""").fetchall()}
    events: dict = {}
    forms: dict = {}
    concours: dict = {}
    n_date = n_lu = 0
    for f in rows:
        cod = f["cod_aff_form"]
        uais = [str(u).strip().upper() for u in (sies.get(cod), carto.get(cod)) if u]
        keys = set(uais) | {fiche_key(cod)} | {univ[u] for u in uais if u in univ}
        b = _for_formation(con, cod, today) if keys & live else None
        k = concours_of(labels[cod]) if cod in labels else None
        if k is not None:
            if k[0] not in concours:
                cb = None
                try:
                    cb = for_concours(con, cod, today)
                except duckdb.OutOfMemoryException:
                    raise
                except Exception:  # noqa: BLE001
                    cb = None
                concours[k[0]] = {**(cb or {"cle": k[0], "nom": k[1], "site": None, "lu_le": None, "dates": []}), "formations": []}
            concours[k[0]]["formations"].append(cod)
            if f.get("formation") and f["formation"] not in concours[k[0]].setdefault("libelles", []):
                concours[k[0]]["libelles"].append(f["formation"])     # the page's « Formation » filter reads them
        dates = (b or {}).get("dates") or []
        if not dates:
            n_lu += any(u in read_ok for u in uais)
            continue
        n_date += 1
        who = (b.get("universite") or {}).get("nom")
        forms[cod] = [f.get("formation"), f.get("stats") is not False]      # the event carries the establishment, town and position
        for e in dates:
            key = (e["uai"], e["date"], bool(e["virtuel"]))
            x = events.setdefault(key, {"uai": e["uai"], "date": e["date"], "fin": e.get("fin"), "virtuel": bool(e["virtuel"]),
                                        "heures": e.get("heures"), "remarque": e.get("remarque"), "source": e.get("source"),
                                        "voir": https(e.get("voir")), "site": https(e.get("site")), "lu_le": e.get("lu_le"),
                                        "tz": e.get("tz"),
                                        "nom": who or e.get("nom") or f.get("etablissement"), "universite": bool(who),
                                        "lat": None, "lon": None, "ville": None, "lieux": [], "formations": []})
            fill_details(x, e)
            x["formations"].append(cod)
            if f.get("lat") is not None:
                if x["lat"] is None:
                    x["lat"], x["lon"], x["ville"] = f["lat"], f["lon"], f.get("ville")
                # every place of the formations it concerns (Codex, PR 16): a university's day concerns campuses in other towns,
                # and the page's distance filter takes the NEAREST of them
                lieu = [round(f["lat"], 2), round(f["lon"], 2), f.get("ville")]   # about a kilometre: enough for a distance
                if lieu not in x["lieux"]:
                    x["lieux"].append(lieu)
    evs = sorted(events.values(), key=lambda x: (x["date"], x["uai"], x["virtuel"]))
    for x in evs:
        x["formations"] = sorted(set(x["formations"]))
        x["lieux"].sort(key=lambda v: (v[0], v[1]))
    for v in concours.values():
        v["libelles"] = sorted(v.get("libelles", []))
    return {"aujourdhui": today.isoformat(), "saison": {"debut": w0.isoformat(), "fin": w1.isoformat(), "annees": f"{s - 1}-{s}"},
            "n_formations": len(rows), "n_avec_date": n_date, "n_lu_sans_date": n_lu, "evenements": evs,
            "formations": {k: v for k, v in sorted(forms.items())},
            "concours": {k: v for k, v in sorted(concours.items())}}


def build_agenda(con, textes: Path | None = None, today: date | None = None) -> dict:
    """The agenda as ONE compressed JSON value (`jpo_agenda`) in the file beside the warehouse (the jpo tables live there), else in
    the warehouse (tests)."""
    import zlib
    data = agenda(con, today)
    blob = zlib.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"), 9)

    def write(c, p):
        c.execute(f"CREATE OR REPLACE TABLE {p}jpo_agenda (data BLOB)")
        c.execute(f"INSERT INTO {p}jpo_agenda VALUES (?)", [blob])

    if textes is None or not Path(textes).exists():
        write(con, "core.")
    else:
        import duckdb
        from . import rapports as RP
        con.execute("DROP TABLE IF EXISTS core.jpo_agenda")
        RP._texts_con.cache_clear()
        tc = duckdb.connect(str(textes))
        try:
            write(tc, "")
            tc.execute("CHECKPOINT")
        finally:
            tc.close()
    return {"evenements": len(data["evenements"]), "formations": data["n_avec_date"], "sur": data["n_formations"]}


# owner, 2026-12-18 (« ajouter les deux »): the open-days page chooses a town OR a département on the page itself. A place's
# département is read at SERVE time from the official commune list (API Géo, `vie.communes`): the commune of the SAME name nearest
# the place's point, within DEP_KM; « Paris 6e Arrondissement » is the commune « Paris ». No match (abroad, an unknown name) = no
# département, never a guess by the nearest centre. The student's place never leaves the browser: the answer has no parameter.
DEP_KM = 20.0
_ARRONDISSEMENT = re.compile(r"\s+\d+\s*(?:er|e|eme|ème)\s+arrondissement$", re.I)
_DEP_LOW = {"et", "de", "du", "des", "d", "sur", "la", "le", "les"}


def _commune_key(name: str | None) -> str:
    s = re.sub(r"\s+", " ", str(name or "")).strip().replace("œ", "oe").replace("Œ", "Oe").replace("æ", "ae")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = _ARRONDISSEMENT.sub("", s)
    return re.sub(r"\s+", " ", re.sub(r"[’'`-]", " ", s)).strip()


def dep_label(lib: str | None) -> str | None:
    """A département's label as printed (« Puy-de-dôme » -> « Puy-de-Dôme », « Val-d'oise » -> « Val-d'Oise »): format only, the
    same letters; « et », « de »… stay small inside a name."""
    if not lib:
        return None
    parts = re.split(r"([- ']|’)", str(lib).strip())
    out = []
    for i, w in enumerate(parts):
        if i and w and w not in "- '’" and (w.lower() not in _DEP_LOW or i == len(parts) - 1):
            w = w[0].upper() + w[1:]
        out.append(w)
    return "".join(out)


def departement_of(lat, lon, ville, by_name: dict) -> str | None:
    """The département of a place: the commune of the same name nearest its point, within DEP_KM, else None."""
    from .planb import haversine_km
    if lat is None or lon is None:
        return None
    best = None
    for c in by_name.get(_commune_key(ville), ()):
        km = haversine_km((lat, lon), (c[2], c[3]))
        if km is not None and km <= DEP_KM and (best is None or km < best[0]):
            best = (km, c[1])
    return best[1] if best else None


def with_departements(payload: dict, communes: list, deps: dict) -> dict:
    """A copy of the agenda where every event's places carry their département (4th value, or None) and `departements` names
    the départements that hold at least one place ({code: label}, labels of the ministry's latest campaign, `dep_label`)."""
    by_name: dict = {}
    for c in communes:
        by_name.setdefault(_commune_key(c[0]), []).append(c)
    evs, seen = [], set()
    for x in payload.get("evenements") or []:
        lieux = x.get("lieux") or ([[x.get("lat"), x.get("lon"), x.get("ville")]] if x.get("lat") is not None else [])
        new = []
        for l in lieux:
            d = departement_of(l[0], l[1], l[2], by_name)
            if d:
                seen.add(d)
            new.append([l[0], l[1], l[2], d])
        evs.append({**x, "lieux": new})
    names = {k: dep_label(v) for k, v in deps.items() if k in seen and v}
    return {**payload, "evenements": evs, "departements": dict(sorted(names.items()))}


def departements(con) -> dict:
    """{code: label} of the ministry's latest campaign (core.formation_year), « Etranger » and an unnamed code left out."""
    try:
        rows = con.execute("""SELECT dep, any_value(dep_lib) FROM core.formation_year
                              WHERE session = (SELECT max(session) FROM core.formation_year) AND dep IS NOT NULL
                              AND dep_lib IS NOT NULL AND dep <> '99' GROUP BY dep""").fetchall()
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001
        return {}
    return {str(d): lib for d, lib in rows}


def agenda_payload(con) -> dict | None:
    """The stored agenda (no parameter), or None before the first build."""
    import zlib
    c, p = _src(con)
    r = None
    for cur, pre in ((con, "core."), (c, p)):
        if cur is None:
            continue
        try:
            r = cur.execute(f"SELECT data FROM {pre}jpo_agenda LIMIT 1").fetchone()
        except duckdb.OutOfMemoryException:
            raise
        except Exception:  # noqa: BLE001
            r = None
        if r:
            break
    return json.loads(zlib.decompress(bytes(r[0])).decode("utf-8")) if r and r[0] is not None else None
