"""Red team: « Portes ouvertes et webinaires près de chez moi », the page redone (owner, 2026-12-18: « beaucoup plus ergonomique,
visuellement plus agréable et clairement compréhensible »; an independent red team scored the page before 53/100).

    python scripts/redteam_portes_ui.py [--db data/suptracker.duckdb] [--browser]

  PU1 the groups (Node twin poGroups): the coming dates first, a range of more than PO_LONG_DAYS (14) days still open apart, the
      passed dates apart; each group keeps the order it was given (date, then distance); 14 days stays a coming date, 15 does not
  PU2 the names (poNames): two formations of one name are ONE name with a link to each fiche (WCAG 2.4.4), in poOrdered's order;
      an apprenticeship offer never merges with a formation of the same name
  PU3 the empty result (poWiden): one button per thing to widen (typed words, the next distance, both kinds, the whole season),
      never a distance for online sessions only (no distance filters them), the typed words escaped
  PU4 the page: chips with aria-pressed under a legend (no <select>), ONE persistent status outside the redrawn list, the groups
      after the coming days, folded, the remark as « À savoir », the source in sight, the listeners on the page's own blocks, the
      concours's sentence for a page of many formations, 20 dates a page on a phone, the tiles read with the paper tokens,
      controls >= 44 px, vouvoiement
  PU5 browser: wide, phone, 320 px, light and dark: day headings, a chip changes the list and its aria-pressed, the phone's
      « Filtrer » says the active values, an empty result offers « Effacer » which brings the dates back, the groups folded
      after the coming days, every control >= 44 px on a phone, 0 JS error, no horizontal scroll, the town never sent
  PU6 mutation test
  PU7 wiring and docs
  PU8 the place chosen on the page (owner, 2026-12-18, « ajouter les deux »): a town (any commune) or a département, read
      here (poLieuParse: label, code, whole name, a name only one commune carries; homonyms ask), « de / d' / du »; a département
      keeps the dates of its places and every online session; the server's département of a place re-derived on real data
      from the establishment's UAI (>= 99 % agree), names as printed, never sent, never stored
  PU9 the agenda file (.ics) written in the browser: poIcs byte for byte = jpo.ics_agenda (oracle) on real and hostile dates,
      RFC 5545 lines (CRLF, <= 75 octets, escaped text, DTEND after DTSTART), never a passed date or a range of weeks, the
      whole list only up to PO_ICS_MAX, nothing sent
"""
from __future__ import annotations

import argparse
import csv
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

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402
import nodefile  # noqa: E402
import redteam_robustesse as RB  # noqa: E402

top = RB.top
CHECKS = []
HOSTILE = '<img src=x onerror=alert(1)>'


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, browser: bool):
        self.db, self.browser = Path(db), browser
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text()
        self.css = (ROOT / "suptracker" / "static" / "style.css").read_text()


TWINS = ("foldText", "PO_HEURE_RE", "PO_KM", "PO_LONG_DAYS", "poDays", "poGroups", "poWiden", "poNames", "jpoWhen", "poDayGroups", "PO_SRC_SHORT", "poSrc")
STUB = 'const fmt = (x) => String(x); const frDate = (d) => d;\n'


def twins(c: Ctx, prog: str, data):
    missing = [n for n in TWINS if not top(c.js, n)]
    if missing:
        raise AssertionError(f"missing {missing}")
    return RB.node(RB.STUB + STUB + "\n".join(top(c.js, n) for n in TWINS) + "\nconst D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog, data)


# ------------------------------------------------------------------ PU1
def own_groups(xs, today):
    from datetime import date
    nxt, longs, past = [], [], []
    for x in xs:
        end = x.get("fin") or x["date"]
        days = (date.fromisoformat(x["fin"]) - date.fromisoformat(x["date"])).days if x.get("fin") else 0
        (past if end < today else longs if days > 14 else nxt).append(x["id"])
    return {"next": nxt, "longs": longs, "past": past}


@check("PU1 the groups: coming dates first, ranges over two weeks apart, passed dates apart, each in the order given")
def pu1(c: Ctx):
    today = "2026-12-18"
    xs = [{"id": "a", "date": "2026-09-01", "fin": "2027-06-30"},          # all the year: a long range, still open
          {"id": "b", "date": "2026-11-02", "fin": None},                  # passed
          {"id": "c", "date": "2026-12-10", "fin": "2026-12-24"},          # 14 days, open: a coming date
          {"id": "d", "date": "2026-12-10", "fin": "2026-12-25"},          # 15 days: a long range
          {"id": "e", "date": "2026-12-01", "fin": "2026-12-17"},          # a range over yesterday: passed
          {"id": "f", "date": "2026-12-18", "fin": None},                  # today: coming
          {"id": "g", "date": "2027-01-09", "fin": None},
          {"id": "h", "date": "2027-03-01", "fin": "2027-03-31"}]          # a coming month: long
    try:
        o = twins(c, "const g = poGroups(D.xs, D.today); process.stdout.write(JSON.stringify({next: g.next.map((x) => x.id), longs: g.longs.map((x) => x.id), past: g.past.map((x) => x.id)}));",
                  {"xs": xs, "today": today})
    except AssertionError as e:
        return False, str(e)
    if o is None:
        return True, "node absent: not run"
    want = own_groups(xs, today)
    fixed = {"next": ["c", "f", "g"], "longs": ["a", "d", "h"], "past": ["b", "e"]}
    bad = [] if o == want == fixed else [("got", o, "oracle", want, "fixture", fixed)]
    # the days of a page (independent review 2026-12-18: « 26 dates » became « 31 dates » after « Voir les suivantes »): each day
    # counts its dates over the WHOLE group, and knows the index of its first date (the focus after « Voir les suivantes »)
    # review 4 (2026-12-18): a page shows WHOLE days, never a day cut between two pages
    days = [{"date": d, "fin": None} for d in ["2027-01-09"] * 3 + ["2027-01-16"] * 5 + ["2027-01-20"]]
    g = twins(c, "process.stdout.write(JSON.stringify([1, 3, 4, 9, 20].map((n) => poDayGroups(D.xs, n).map((g) => [g.w, g.xs.length, g.total, g.start]))));", {"xs": days})
    wantg = [[["2027-01-09", 3, 3, 0]],
             [["2027-01-09", 3, 3, 0]],
             [["2027-01-09", 3, 3, 0], ["2027-01-16", 5, 5, 3]],
             [["2027-01-09", 3, 3, 0], ["2027-01-16", 5, 5, 3], ["2027-01-20", 1, 1, 8]],
             [["2027-01-09", 3, 3, 0], ["2027-01-16", 5, 5, 3], ["2027-01-20", 1, 1, 8]]]
    if g != wantg:
        bad.append(("poDayGroups", g))
    # a phone (owner, 2026-12-18): 20 dates a page, a day may go on on the next page; its heading still counts the whole day
    gp = twins(c, "process.stdout.write(JSON.stringify([1, 4, 20].map((n) => poDayGroups(D.xs, n, false).map((g) => [g.w, g.xs.length, g.total, g.start]))));", {"xs": days})
    wantp = [[["2027-01-09", 1, 3, 0]],
             [["2027-01-09", 3, 3, 0], ["2027-01-16", 1, 5, 3]],
             [["2027-01-09", 3, 3, 0], ["2027-01-16", 5, 5, 3], ["2027-01-20", 1, 1, 8]]]
    if gp != wantp:
        bad.append(("poDayGroups phone", gp))
    # the short source: its few words, the whole jpoSrc sentence in the title, the page read or the details linked, a new tab said
    src = twins(c, "const jpoSrc = (e) => e.plain ? 'Onisep' : e.source === 'site' ? 'lue <b>ici</b> (<a href=\"https://e.fr/p\">voir la page ↗<span class=\"sr-only\"> (nouvel onglet)</span></a>)' : 'phrase <b>longue</b> ' + e.source; const jpoUrl = (u) => (/^https:/.test(u || '') ? u : null);"
                " process.stdout.write(JSON.stringify(D.xs.map(poSrc)));",
                {"xs": [{"source": "onisep", "voir": "https://o.fr/x"}, {"source": "site", "site": "https://e.fr/p", "voir": "https://o.fr/y"},
                        {"source": "fiche_site"}, {"source": "onisep", "voir": "javascript:alert(1)"}, {"source": "onisep", "plain": 1, "voir": "https://o.fr/z"}]})
    # 2026-12-19 (review 10): the whole sentence one tap away (a button, its text after it, hidden), never the link's words twice
    B = '<button type="button" class="linkish po-srcb" aria-expanded="false" title="Source : {f}">Source : {s}</button><span class="po-srcfull" hidden> ({f})</span>'
    want_src = [B.format(f="phrase longue onisep", s="Onisep") + ' · <a href="https://o.fr/x" target="_blank" rel="noopener">détails ↗<span class="sr-only"> (nouvel onglet)</span></a>',
                B.format(f="lue ici", s="site de l'établissement") + ' · <a href="https://e.fr/p" target="_blank" rel="noopener">voir la page ↗<span class="sr-only"> (nouvel onglet)</span></a>',
                B.format(f="phrase longue fiche_site", s="fiche Parcoursup et site de l'établissement"),
                B.format(f="phrase longue onisep", s="Onisep"),
                # review 12: « Onisep » says nothing more than « Onisep »: plain text, no button
                '<span>Source : Onisep</span> · <a href="https://o.fr/z" target="_blank" rel="noopener">détails ↗<span class="sr-only"> (nouvel onglet)</span></a>']
    if src != want_src:
        bad.append(("poSrc", src))
    # review 12: a remark that gives a time is never contradicted by « horaires non indiqués »
    hr = twins(c, "process.stdout.write(JSON.stringify(D.map((t) => PO_HEURE_RE.test(t))));",
               ["à partir de 17h30", "Accueil 9 h", "de 14 h 30 à 17 h", "Inscription obligatoire", "Bâtiment H", "2 heures de visite"])
    if hr != [True, True, True, False, False, False]:
        bad.append(("PO_HEURE_RE", hr))
    return not bad, f"{len(xs)} events; problems {bad}"


# ------------------------------------------------------------------ PU2
@check("PU2 the names: one name per formation name (a link to each fiche), the order kept, an offer never merged")
def pu2(c: Ctx):
    A = {"formations": {"1": ["Programme Grande Ecole", True], "2": ["BTS MCO", True], "3": ["Programme Grande Ecole", True],
                        "4": ["BTS MCO", False], "5": ["BTS MCO", False]}}
    try:
        o = twins(c, "process.stdout.write(JSON.stringify(poNames(D.codes, D.A)));", {"codes": ["2", "1", "4", "3", "5", "9"], "A": A})
    except AssertionError as e:
        return False, str(e)
    if o is None:
        return True, "node absent: not run"
    want = [["2"], ["1", "3"], ["4", "5"], ["9"]]
    bad = [] if o == want else [("poNames", o, want)]
    view = top(c.js, "viewPortesOuvertes")
    if "const fs = poNames(poOrdered(x, A, poUI), A), cut = phone ? 1 : 2, shown = fs.slice(0, cut), rest = fs.slice(cut);" not in view:
        bad.append("the line does not read poNames over poOrdered")
    if '<a href="#/f/${esc(c)}" title="Fiche ${i + 1} sur ${cs.length} de cette formation">fiche ${i + 1}</a>' not in view or '<a href="#/f/${esc(cs[0])}">${titreHtml(name)}</a>' not in view:
        bad.append("a shared name links each fiche, a single one its name")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ PU3
@check("PU3 the empty result: one button per thing to widen, no distance for online only, the words escaped")
def pu3(c: Ctx):
    home = {"lat": 45.0, "lon": 4.0}
    cases = [[{"q": " zzz ", "km": 50, "type": "tous", "periode": "avenir"}, home],
             [{"q": "", "km": 200, "type": "place", "periode": "saison"}, home],
             [{"q": "", "km": 0, "type": "tous", "periode": "saison"}, home],
             [{"q": "", "km": 20, "type": "ligne", "periode": "avenir"}, home],
             [{"q": HOSTILE, "km": 50, "type": "tous", "periode": "saison"}, None],
             [{"q": "", "km": 50, "type": "tous", "periode": "saison"}, {"t": "dep", "v": "69", "nom": "Rhône"}],
             [{"q": "", "km": 50, "type": "ligne", "periode": "saison"}, {"t": "dep", "v": "69", "nom": "Rhône"}]]
    try:
        o = twins(c, "process.stdout.write(JSON.stringify(D.cases.map(([F, h]) => poWiden(F, h))));", {"cases": cases})
    except AssertionError as e:
        return False, str(e)
    if o is None:
        return True, "node absent: not run"
    want = [[["q", "", "Effacer « zzz »"], ["km", "100", "Élargir à 100 km"], ["periode", "saison", "Voir aussi les dates passées"]],
            [["km", "0", "Chercher dans toute la France"], ["type", "tous", "Sur place et en ligne"]],
            [],
            [["type", "tous", "Sur place et en ligne"], ["periode", "saison", "Voir aussi les dates passées"]],
            [["q", "", "Effacer « &lt;img src=x onerror=alert(1)&gt; »"]],
            [["lieu", "", "Chercher dans toute la France"]],
            [["type", "tous", "Sur place et en ligne"]]]
    bad = [] if o == want else [("poWiden", o)]
    return not bad, f"{len(cases)} cases; problems {bad}"


# ------------------------------------------------------------------ PU4
PERSON = re.compile(r"(?<![\w'’-])(tu|ton|ta|tes|toi)(?![\w'’-])", re.I)


def phone_css(css: str) -> str:
    return "\n".join(m.group(1) for m in re.finditer(r"@media \(max-width: 720px\) \{(.*?)\n\}", css, re.S))


@check("PU4 the page: chips, one persistent status, folded groups after the coming days, remark, source, listeners, 44 px, vouvoiement")
def pu4(c: Ctx):
    v, css = top(c.js, "viewPortesOuvertes"), c.css
    bad = []
    if not v:
        return False, "no viewPortesOuvertes"
    if "<select" in v or "<legend>${label}</legend>" not in v or 'aria-pressed="${String(poUI[key]) === String(k)}"' not in v:
        bad.append("the filters are not chips with aria-pressed under a legend")
    shell = v.index('$view.innerHTML = `<div class="card po-top">') if '$view.innerHTML = `<div class="card po-top">' in v else -1
    if v.count('role="status"') != 1 or shell < 0 or v.index('role="status"') < shell or 'id="po-count"' not in v[shell:]:
        bad.append("ONE status, written with the page, outside the redrawn list")
    if 'b.setAttribute("aria-pressed", String(String(poUI[b.dataset.poK]) === b.dataset.poV &&' not in v or 'b.hidden = isDefault();' not in v:
        bad.append("the chips' state and the reset are not redrawn with the list")
    m = re.search(r"list\.innerHTML = empty \|\| `(.*?)`;\n", v, re.S)
    if not m:
        bad.append("the list's drawing")
    else:
        t = m.group(1)
        i, j, k = t.find('${next.length ? daysHtml("po-next", next, poUI.n)'), t.find('${group("po-long"'), t.find('${group("po-past"')
        if not (0 <= i < j < k):
            bad.append("the long ranges and the passed dates after the coming days")
    if '<details class="po-group" id="${id}"${open(id)}>' not in v:
        bad.append("a group is not folded (open only if the student opened it)")
    if '${x.remarque ? `<div class="small po-rem">À savoir : ${poRem(x.remarque)}</div>` : ""}' not in v:
        bad.append("the remark is not printed")
    if '<span class="muted po-src"> · ${src}</span></div>' not in v or re.search(r"<details[^`]*\$\{src\}", v):
        bad.append("the source is not in sight (on the place's line)")
    if "$view.onclick" in v or "$view.addEventListener" in v or "filters.onclick" not in v or "results.onclick" not in v:
        bad.append("the listeners belong on the page's own blocks, never on #view")
    if 'today, "agenda")' not in v or "organise ses propres webinaires" not in top(c.js, "jpoConcours"):
        bad.append("the concours's sentence for a page of many formations")
    if 'draw({ focus: `[data-po-i="${id}-${from}"]`, open: id, added: id, from })' not in v or 'set(s.dataset.poSet, s.dataset.poV, { focus: "#po-count" })' not in v \
            or 'data-po-i="${esc(key)}"' not in v or '<h4 class="po-nom" tabindex="-1"' not in v:
        bad.append("the focus after « Voir les suivantes » / an empty result's button (WCAG 2.4.3), the cards' headings")
    if '<span class="po-dn">· ${nDates(g.total)}</span></h3>' not in v or "poDayGroups(xs, n, !phone)" not in v or "moreBtn(id, shownN, xs.length, gs.length" not in v \
            or "const from = poShown[id] || poUI[k]; poUI[k] = from + step;" not in v:
        bad.append("whole days a page: a day heading counts its whole day, the next page starts after the days shown")
    if 'const kmTag = x.virtuel ? "" : km != null ? `<span class="po-km"><strong>${fmt(km)} km</strong> ${L.home ? "de chez vous" : esc(poDe(L.nom))}</span>` : "";' not in v \
            or "const meta = `${kind}${kmTag}" not in v:
        bad.append("the distance (second sort key) beside the kind and hours")
    if '<summary>Filtrer <span class="po-fsum" id="po-fsum"></span></summary>` : ""}\n    <div class="po-filters no-print" id="po-filters">\n      ${poLieu}' not in v \
            or ".po-dates-h { position: absolute;" not in phone_css(css):
        bad.append("the phone's first screen: the place box inside « Filtrer », « Les dates » for screen readers only")
    if '${x.source === "site" ? `<span class="badge po-verif" title="${PO_VERIF}">À vérifier<span class="sr-only"> : ${PO_VERIF}</span></span>` : ""}' not in v:
        bad.append("a date read on the establishment's site carries the « À vérifier » badge, explained (title + spoken)")
    # review 3: the list and the status are drawn together after the pause, never a status older than the list
    if "clearTimeout(dt); dt = setTimeout(() => draw(), PO_TYPE_MS);" not in v or "if (status) status.textContent = countTxt;" not in v \
            or re.search(r"setTimeout\(\(\) => \{ status", v):
        bad.append("the box's typing: list and status drawn together after a pause")
    # review 3: « En ligne » alone disables the distance and says why; one type = no « 0 … » half; the warning above the list
    if "kmFs.disabled = kmOff;" not in v or 'kmOff = poUI.type === "ligne"' not in v:
        bad.append("the distance stays active for online sessions only")
    if "La distance ne compte pas pour les sessions en ligne." not in v:
        bad.append("the disabled distance does not say why")
    if ': `${nDates(kept.length)} ${poUI.type === "ligne" ? "en ligne" : "sur place"}.`' not in v \
            or ': poUI.type === "tous" ? `${nDates(kept.length)} : ${fmt(kept.length - nLigne)} sur place,' not in v:
        bad.append("one type chosen: the count says « 0 » of the other")
    i, j = v.find('<p class="small po-avant">${phone ? "Vérifiez chaque date avant de vous déplacer, surtout « À vérifier »." : PO_AVANT}</p>'), v.find('<div id="po-list"></div>')
    if not (0 <= i < j):
        bad.append("« vérifiez avant de vous déplacer » above the list")
    # review 5: every new-tab link of the page says so; the distance's note before its chips; a day's fold names the day and
    # looks like a button (a sticky « Voir les dates » was tried and dropped: it covered the distance chips, review 6)
    nt = '<span class="sr-only"> (nouvel onglet)</span></a>'
    if nt not in top(c.js, "jpoSrc") or f"Site officiel du ${{esc(k.nom)}} ↗{nt}" not in top(c.js, "jpoConcours") or "const src = poSrc(x);" not in v:
        bad.append("a link opening a new tab does not say so to a screen reader")
    if '${first ? \' aria-describedby="po-kmoff"\' : ""}><legend>${label}</legend>${first ? note : ""}' not in v:
        bad.append("the distance's « ne compte pas » note comes after the chips or is not tied to them")
    if 'autres dates du ${esc(g.w)}</summary>' not in v or not re.search(r"\.po-dayrest > summary \{[^}]*border: 2px solid var\(--edge\)", css):
        bad.append("a day's fold: named after the day, drawn as a button")
    if '${phone ? `<details class="po-lirefold"><summary>Comment lire cette liste</summary><p class="small">${PO_LEAD}</p><p class="small">${PO_AVANT}</p>` : ""}' not in v \
            or '${phone ? "" : `<p class="po-lead">${PO_LEAD}</p>`}' not in v:
        bad.append("a phone folds the lead and the whole warning, never drops them")
    # review 7: a long remark shows its start, the whole text one tap away; an empty list has no warning above it and its
    # status says no « ci-dessous »; the concours with dates first; under « En ligne » no distance chip reads as chosen
    rem = top(c.js, "poRem")
    if "${poRem(x.remarque)}" not in v or "if (s.length <= PO_REM_MAX) return esc(s);" not in rem or "</summary>${esc(s)}</details>" not in rem:
        bad.append("a long remark: its start, then the whole text folded")
    if 'if (avant) avant.hidden = !kept.length;' not in v or '"Aucune date pour ces critères."' not in v:
        bad.append("the empty list: no warning above nothing, no « ci-dessous »")
    if ".sort((a, b) => (b.dates.length > 0) - (a.dates.length > 0));" not in v:
        bad.append("the concours with dates come first")
    if '&& !(kmOff && b.dataset.poK === "km")' not in v or not re.search(r"h3\.po-day \{ position: sticky; top: 0;", css):
        bad.append("the disabled distance reads as chosen, or the day leaves the screen while its dates scroll")
    if 'horaires non indiqués' not in v:
        bad.append("a date with no hours leaves an empty slot")
    if "step = phone ? PO_PAGE_PHONE : PO_PAGE" not in v or "const PO_PAGE_PHONE = 20;" not in c.js:
        bad.append("20 dates a page on a phone")
    if not re.search(r":is\(\.pf-opt:has\(input:checked\)\), \.po-day \{\n  --ink: var\(--paper-ink\)", css):
        bad.append("the yellow tiles must read with the paper tokens (ink text in both themes)")
    if not re.search(r'\.po-pills button\[aria-pressed="true"\] \{ background: var\(--select\); color: var\(--select-ink\); border: 2px solid var\(--edge\); font-weight: 700;', css):
        bad.append("a chosen chip is the selected state: --select, an ink edge and bold")
    for sel in (".po-pills button", ".po-qf input", ".po-group > summary"):
        mm = re.search(re.escape(sel) + r" \{([^}]*)\}", css)
        if not mm or "min-height: 44px" not in mm.group(1):
            bad.append((sel, "under 44 px"))
    # review 10 (PU5 tries them in a browser): the source's tap opens its sentence and says so; homonyms once; a 44 px source
    if 'sb.setAttribute("aria-expanded", String(o)); sb.nextElementSibling.hidden = !o;' not in v:
        bad.append("the source's button does not open its sentence (aria-expanded and the hidden text)")
    if 'x.remarque && (x.heures || PO_HEURE_RE.test(x.remarque)) ? "" :' not in v or "`«\\u00a0${poUI.q.trim()}\\u00a0»`" not in v:
        bad.append("« horaires non indiqués » beside a time in the remark, or the typed words' guillemets split")
    if "#po-list .po-row, #po-list [data-po-i], #po-list a, #po-list button { scroll-margin-top: 72px; }" not in css:
        bad.append("a card or a focused link may hide under the sticky day heading")
    if 'if (hs.length > 1 && llist) llist.innerHTML = "";' not in v:
        bad.append("homonyms shown again in the suggestions under the box")
    if ".po-src .po-srcb { min-height: 44px;" not in phone_css(css):
        bad.append("the source's button under 44 px on a phone")
    if ".po-fold > summary { cursor: pointer; min-height: 44px;" not in phone_css(css):
        bad.append("the phone's « Filtrer » under 44 px")
    texts = re.findall(r"`([^`]*)`|\"([^\"]*)\"|'([^']*)'", v)
    words = " ".join(a or b or d for a, b, d in texts)
    if PERSON.search(re.sub(r"<[^>]+>|\$\{[^}]*\}", " ", words)):
        bad.append(("tutoiement", PERSON.search(words).group(0)))
    return not bad, f"{len(bad)} problems {bad[:5]}"


# ------------------------------------------------------------------ PU8
PLACE_TWINS = ("PO_LONG_DAYS", "poDays", "poLieux", "PO_ARR", "poHomonymes", "poCentre", "poDe", "poDepLabel", "poLieuLabel", "poLieuParse", "poLieuOptions",
               "poKeep", "poHit", "poNearest", "foldTxt", "foldText", "villeLabel", "haversineKm")


def place_twins(c: Ctx, prog: str, data):
    missing = [n for n in PLACE_TWINS if not top(c.js, n)]
    if missing:
        raise AssertionError(f"missing {missing}")
    return RB.node(RB.STUB + STUB + "\n".join(top(c.js, n) for n in PLACE_TWINS) + "\nconst D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog, data)


def uai_dep(u: str | None) -> str | None:
    """The département an establishment's UAI is numbered in (its first three characters): an independent reading."""
    p = (u or "")[:3]
    if p == "620":
        return "2A"
    if p == "720":
        return "2B"
    if p.startswith("97"):
        return p
    return p[1:] if p.startswith("0") and p[1:].isdigit() else None


@check("PU8 the place on the page: a town or a département, read here, never sent or stored; the server's départements re-derived")
def pu8(c: Ctx):
    bad = []
    communes = [{"nom": "Lyon", "dep": "69", "lat": 45.76, "lon": 4.84, "cle": "lyon"},
                {"nom": "Saint-Denis", "dep": "93", "lat": 48.94, "lon": 2.36, "cle": "saint denis"},
                {"nom": "Saint-Denis", "dep": "974", "lat": -20.88, "lon": 55.45, "cle": "saint denis"},
                {"nom": "Arras", "dep": "62", "lat": 50.29, "lon": 2.78, "cle": "arras"},
                {"nom": "Le Havre", "dep": "76", "lat": 49.49, "lon": 0.11, "cle": "le havre"}]
    deps = {"69": "Rhône", "2A": "Corse-du-Sud", "62": "Pas-de-Calais", "974": "La Réunion"}
    typed = ["Rhône", "rhone", "69", "2a", "Rhône (département 69)", "Lyon (69)", "lyon", "Saint-Denis", "Saint-Denis (974)",
             "Arras", "zzz", "", "   ", HOSTILE, "Pas de Calais", "Lyon 7e", "lyon 1er arrondissement"]
    want = [{"t": "dep", "v": "69", "nom": "Rhône"}, {"t": "dep", "v": "69", "nom": "Rhône"}, {"t": "dep", "v": "69", "nom": "Rhône"},
            {"t": "dep", "v": "2A", "nom": "Corse-du-Sud"}, {"t": "dep", "v": "69", "nom": "Rhône"},
            {"t": "ville", "nom": "Lyon", "dep": "69", "lat": 45.76, "lon": 4.84}, {"t": "ville", "nom": "Lyon", "dep": "69", "lat": 45.76, "lon": 4.84},
            "undefined", {"t": "ville", "nom": "Saint-Denis", "dep": "974", "lat": -20.88, "lon": 55.45},
            {"t": "ville", "nom": "Arras", "dep": "62", "lat": 50.29, "lon": 2.78}, "undefined", None, None, "undefined",
            {"t": "dep", "v": "62", "nom": "Pas-de-Calais"},
            {"t": "ville", "nom": "Lyon", "dep": "69", "lat": 45.76, "lon": 4.84}, {"t": "ville", "nom": "Lyon", "dep": "69", "lat": 45.76, "lon": 4.84}]
    try:
        o = place_twins(c, """process.stdout.write(JSON.stringify({
  parse: D.typed.map((t) => { const r = poLieuParse(t, D.communes, D.deps); return r === undefined ? "undefined" : r; }),
  noList: [poLieuParse("Lyon", null, D.deps) === undefined, (poLieuParse("Rhône", null, D.deps) || {}).v],
  opts: [poLieuOptions("sa", D.communes, D.deps), poLieuOptions("6", D.communes, D.deps), poLieuOptions("rh", D.communes, D.deps)],
  de: ["Lyon", "Arras", "Le Havre", "Les Mureaux", "Hyères", "Évry"].map(poDe),
  centre: [poCentre({}, null), poCentre({}, D.home), poCentre({ lieu: null }, D.home), poCentre({ lieu: D.dep }, D.home)],
  label: [poLieuLabel(D.dep), poLieuLabel(D.town), poLieuLabel(null)],
  keep: D.evs.map((x) => [poKeep(x, D.A, D.dep, D.F, "2026-12-18"), poKeep(x, D.A, D.home, D.F, "2026-12-18"), poKeep(x, D.A, null, D.F, "2026-12-18")]),
}));""", {"typed": typed, "communes": communes, "deps": deps, "home": {"nom": "Lyon", "dep": "69", "lat": 45.76, "lon": 4.84},
          "dep": {"t": "dep", "v": "69", "nom": "Rhône"}, "town": {"t": "ville", "nom": "Arras", "dep": "62", "lat": 50.29, "lon": 2.78},
          "A": {"formations": {}}, "F": {"q": "", "km": 20, "type": "tous", "periode": "avenir"},
          "evs": [{"date": "2027-01-10", "virtuel": False, "formations": [], "lieux": [[45.76, 4.84, "Lyon", "69"]]},
                  {"date": "2027-01-10", "virtuel": False, "formations": [], "lieux": [[45.9, 4.7, "Villefranche", "01"], [45.77, 4.85, "Lyon", "69"]]},
                  {"date": "2027-01-10", "virtuel": False, "formations": [], "lieux": [[50.29, 2.78, "Arras", "62"]]},
                  {"date": "2027-01-10", "virtuel": True, "formations": [], "lieux": [[50.29, 2.78, "Arras", "62"]]},
                  {"date": "2027-01-10", "virtuel": False, "formations": [], "lieux": [[45.76, 4.84, "Lyon", None]]}]})
    except AssertionError as e:
        return False, str(e)
    if o is None:
        return True, "node absent: not run"
    if o["parse"] != want:
        bad.append(("poLieuParse", [(t, g, w) for t, g, w in zip(typed, o["parse"], want) if g != w]))
    if o["noList"] != [True, "69"]:
        bad.append(("without the commune list a département still works, a town waits", o["noList"]))
    if o["opts"] != [["Saint-Denis (93)", "Saint-Denis (974)"], [], ["Rhône (département 69)"]]:
        bad.append(("poLieuOptions", o["opts"]))
    if o["de"] != ["de Lyon", "d'Arras", "du Havre", "des Mureaux", "d'Hyères", "d'Évry"]:
        bad.append(("poDe", o["de"]))
    if o["centre"] != [None, {"t": "ville", "nom": "Lyon", "dep": "69", "lat": 45.76, "lon": 4.84, "home": True}, None, {"t": "dep", "v": "69", "nom": "Rhône"}]:
        bad.append(("poCentre", o["centre"]))
    if o["label"] != ["Rhône (département 69)", "Arras (62)", ""]:
        bad.append(("poLieuLabel", o["label"]))
    if o["keep"] != [[True, True, True], [True, True, True], [False, False, True], [True, True, True], [False, True, True]]:
        bad.append(("poKeep with a département / a town / France", o["keep"]))
    # the page: the place box first among the filters, never stored or sent, the profile's town unchanged
    v = top(c.js, "viewPortesOuvertes")
    if 'store.set("villeDepart"' in v or "localStorage" in v or "lsStore" in v:
        bad.append("the page stores the place")
    if re.search(r"api\([^)]*(lieu|lat|lon|ville|dep)", v):
        bad.append("a request carries the place")
    if '.map((o) => `<option value="${esc(o)}">`)' not in v:
        bad.append("the place suggestions unescaped")
    if 'id="po-lieu" list="po-lieux" aria-describedby="po-lieu-out" autocomplete="off"' not in v or "lieuMsg()" not in v or "Choisir un autre lieu ici ne la change pas." not in v:
        bad.append("the place box and what it says about « Mon profil »")
    # the server: each place's département = the commune of the same name nearest the point (<= DEP_KM), re-derived from the UAI
    from suptracker import jpo
    from suptracker import calendrier as CALX
    if jpo.dep_label("Val-d'oise") != "Val-d'Oise" or jpo.dep_label("Saône-et-loire") != "Saône-et-Loire" or jpo.dep_label("Puy-de-dôme") != "Puy-de-Dôme" \
            or jpo.dep_label("Territoire de Belfort") != "Territoire de Belfort" or jpo.dep_label("Côtes-d'Armor") != "Côtes-d'Armor":
        bad.append("dep_label")
    by = {}
    for cc in [["Lyon", "69", 45.76, 4.84], ["Saint-Denis", "93", 48.94, 2.36], ["Saint-Denis", "974", -20.88, 55.45], ["Marcq-en-Barœul", "59", 50.67, 3.09]]:
        by.setdefault(jpo._commune_key(cc[0]), []).append(cc)
    got = [jpo.departement_of(45.75, 4.83, "Lyon 7e  Arrondissement", by), jpo.departement_of(-20.9, 55.5, "Saint-Denis", by),
           jpo.departement_of(48.83, 2.28, "Lyon", by), jpo.departement_of(50.67, 3.09, "Marcq-en-Baroeul", by), jpo.departement_of(None, None, "Lyon", by)]
    if got != ["69", "974", None, "59", None]:
        bad.append(("departement_of", got))
    if c.db.exists():
        import duckdb
        from suptracker import vie
        con = duckdb.connect(str(c.db), read_only=True)
        try:
            P = jpo.agenda_payload(con)
            if P:
                A = jpo.with_departements(P, vie.communes(con), jpo.departements(con))
                n = agree = 0
                for x in A["evenements"]:
                    if x["virtuel"] or len(x["lieux"]) != 1 or x["lieux"][0][2] != x.get("ville"):
                        continue
                    d, u = x["lieux"][0][3], uai_dep(x.get("uai"))
                    if d and u:
                        n += 1
                        agree += d == u
                if not n or agree / n < 0.99:
                    bad.append(("server départements vs UAI", agree, n))
                if any(k not in {l[3] for x in A["evenements"] for l in x["lieux"]} for k in A["departements"]) or "99" in A["departements"]:
                    bad.append("a département listed with no place")
                if P is A or any(len(l) != 3 for x in (P["evenements"] or [])[:50] for l in x.get("lieux") or []):
                    bad.append("the stored agenda was modified in place")
                bad_names = [v for v in A["departements"].values() if jpo.dep_label(v) != v]
                if bad_names:
                    bad.append(("names not as printed", bad_names[:3]))
        finally:
            con.close()
    return not bad, f"{len(typed)} typed places; problems {bad[:4]}"


# ------------------------------------------------------------------ PU9
ORIGIN = "https://supcompass.example"
ICS_TWINS = ("poPage", "PO_LONG_DAYS", "poDays", "PO_SRC_WORDS", "PO_ICS_FORMS", "icsText", "icsFold", "poIcsHeures", "PO_TZ", "poUtc", "icsDay", "poIcs", "poIcsOk", "poTxt", "jpoUrl")


@check("PU9 the agenda file: written here, = jpo.ics_agenda byte for byte, RFC 5545 lines, never a passed date or weeks, capped")
def pu9(c: Ctx):
    from suptracker import jpo
    from suptracker import calendrier as CALX
    bad = []
    missing = [n for n in ICS_TWINS if not top(c.js, n)]
    if missing:
        return False, f"missing {missing}"
    hostile = [{"date": "2027-01-10", "fin": None, "virtuel": False, "uai": "0691234A", "nom": "Lycée « A, B ; C »\nnuit\\é",
                "ville": "Saint-Étienne  ", "heures": "9h00 à 12h00", "remarque": "Inscription : https://x.fr/a;b, merci",
                "source": "site", "site": "https://e.fr/jpo", "voir": "https://o.fr/x", "formations": ["1", "2", "1b"]},
               {"date": "2027-02-27", "fin": "2027-03-01", "virtuel": True, "uai": "<0>", "nom": "Université " + "très longue " * 12,
                "ville": "Lyon", "heures": None, "remarque": None, "source": "onisep", "voir": "javascript:alert(1)",
                "formations": [str(i) for i in range(14)]},
               {"date": "2027-01-09", "fin": None, "virtuel": False, "uai": "9741101D", "nom": "Lycée de La Réunion", "ville": "Saint-Denis",
                "heures": "14h00 à 16h30", "source": "onisep", "voir": "https://o.fr/r", "formations": ["3"]},
               # Codex, PR 251: a linkless date whose FIRST formation is an apprenticeship offer (the page is the next one's), and a
               # range of days with readable hours (never one timed day): both exercised without the warehouse
               {"date": "2027-01-20", "fin": None, "virtuel": False, "uai": "0590001A", "nom": "CFA du Nord", "ville": "Lille",
                "heures": None, "source": "onisep", "voir": None, "formations": ["2", "3"]},
               {"date": "2027-02-01", "fin": "2027-02-03", "virtuel": False, "uai": "0590002B", "nom": "Lycée des trois jours", "ville": "Douai",
                "heures": "9h00 à 12h00", "source": "onisep", "voir": "https://o.fr/t", "formations": ["4"]},
               {"date": "2027-03-05", "fin": None, "virtuel": False, "uai": None, "nom": "", "ville": None, "source": "fiche_site",
                "voir": "https://o.fr/a b", "formations": []}]
    forms = {"1": ["BTS « Ventes », option ; 2", True], "1b": ["BTS « Ventes », option ; 2", True], "2": [HOSTILE, False], **{str(i): [f"Licence {i} — 🎓", True] for i in range(3, 14)}}
    sets = [("hostile", hostile, forms, "2026-12-18")]
    if c.db.exists():
        import duckdb
        con = duckdb.connect(str(c.db), read_only=True)
        try:
            P = jpo.agenda_payload(con)
        finally:
            con.close()
        if P:
            xs = [x for x in P["evenements"] if (x.get("fin") or x["date"]) >= P["aujourdhui"]]
            sets.append(("real", xs[::max(1, len(xs) // 400)], P["formations"], P["aujourdhui"]))
    for name, xs, F, today in sets:
        o = RB.node(RB.STUB + STUB + "\n".join(top(c.js, n) for n in ICS_TWINS)
                    + "\nconst D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\nprocess.stdout.write(JSON.stringify([poIcs(D.xs, { formations: D.F }, D.today, 'https://supcompass.example'), D.xs.map((x) => poIcsOk(x, D.today))]));",
                    {"xs": xs, "F": F, "today": today})
        if o is None:
            return True, "node absent: not run"
        js, ok = o
        py = jpo.ics_agenda(xs, F, today, ORIGIN)
        if js != py:
            i = next((k for k, (a, b) in enumerate(zip(js, py)) if a != b), min(len(js), len(py)))
            bad.append((name, "poIcs differs from jpo.ics_agenda", js[max(0, i - 60):i + 40], py[max(0, i - 60):i + 40]))
        lines = js.split("\r\n")
        if lines[-1] != "" or any("\n" in l or "\r" in l for l in lines) or any(len(l.encode()) > 75 for l in lines):
            bad.append((name, "lines: CRLF, at most 75 octets"))
        if js.count("BEGIN:VEVENT") != len(xs) or not js.startswith("BEGIN:VCALENDAR\r\n") or not js.endswith("END:VCALENDAR\r\n"):
            bad.append((name, "one event per date, a calendar"))
        unfolded = js.replace("\r\n ", "")
        if name == "hostile" and unfolded.count("BTS « Ventes »") != 2:   # once in each of the two dates that name it
            bad.append((name, "a formation name twice"))
        for m in re.finditer(r"DTSTART;VALUE=DATE:(\d{8})\r\nDTEND;VALUE=DATE:(\d{8})", unfolded):
            if m.group(2) <= m.group(1):
                bad.append((name, "DTEND not after DTSTART", m.group(0)))
                break
        for l in unfolded.split("\r\n"):
            if l.startswith(("SUMMARY:", "DESCRIPTION:")) and re.search(r"(?<!\\)[,;]", l.split(":", 1)[1]):
                bad.append((name, "unescaped , or ;", l[:80]))
                break
        if unfolded.count(jpo.ICS_VERIF_PLACE) != sum(not x.get("virtuel") for x in xs) or unfolded.count(jpo.ICS_VERIF_LIGNE) != sum(bool(x.get("virtuel")) for x in xs) \
                or "javascript:" in js or "o.fr/a b" in js.split("fiche_site")[0].replace("\r\n ", ""):   # the hostile link only: real text says « ta blouse »
            bad.append((name, "every date says « à vérifier » (online: the hour and the link), never an unchecked link"))
        # review 9: a reminder the day before, the place (or « En ligne »), a timed event when ONE day prints its hours
        if unfolded.count("TRIGGER:-P1D") != len(xs) or unfolded.count("LOCATION:En ligne") != sum(bool(x.get("virtuel")) for x in xs):
            bad.append((name, "the reminder or the online place"))
        # review 10: an in-person date's place names the establishment and its town; the page the date was read on is a URL
        for x in xs:
            nom = re.sub(r"\s+", " ", str(x.get("nom") or "")).strip() or "l'établissement"
            ville = re.sub(r"\s+", " ", str(x.get("ville") or "")).strip()
            if not x.get("virtuel") and ville and "LOCATION:" + CALX._ics_text(f"{nom}, {ville}") not in unfolded:
                bad.append((name, "LOCATION without the establishment", nom, ville))
                break
        own = [jpo.https(x.get("site")) if x.get("source") == "site" else jpo.https(x.get("voir")) for x in xs]
        n_url = sum(bool(u or jpo.ics_page(x, F, ORIGIN)) for u, x in zip(own, xs))
        # review 13: a date with no page of its own links the page of its first formation that has one, never an offer's
        for u, x in zip(own, xs):
            want = next((f"{ORIGIN}/formation/{k}" for k in x.get("formations") or [] if re.fullmatch(r"\d+", str(k)) and (F.get(k) or [0, 0])[1] is not False), "")
            if not u and jpo.ics_page(x, F, ORIGIN) != want:
                bad.append((name, "ics_page", x.get("formations"), want))
                break
        if unfolded.count(", horaires non indiqués") < sum(not re.sub(r"\s+", "", str(x.get("heures") or "")) for x in xs):
            bad.append((name, "a date without hours says so"))
        if len(re.findall(r"\r\nURL:https://", unfolded)) != n_url:
            bad.append((name, "one URL per date with a page", n_url))
        own_timed = 0
        for x in xs:
            m = re.match(r"^(\d{1,2})h(\d{2}) à (\d{1,2})h(\d{2})$", re.sub(r"\s+", " ", str(x.get("heures") or "")).strip())
            if m and not x.get("fin") and int(m.group(1)) * 60 + int(m.group(2)) < int(m.group(3)) * 60 + int(m.group(4)) <= 23 * 60 + 59:
                own_timed += 1
        if len(re.findall(r"\r\nDTSTART:\d{8}T\d{6}Z\r\nDTEND:\d{8}T\d{6}Z\r\n", unfolded)) != own_timed:
            bad.append((name, "timed events: one per single day with readable hours", own_timed))
        from datetime import date
        want_ok = [(x.get("fin") or x["date"]) >= today and ((date.fromisoformat(x["fin"]) - date.fromisoformat(x["date"])).days if x.get("fin") else 0) <= 14 for x in xs]
        if ok != want_ok:
            bad.append((name, "poIcsOk", ok[:5], want_ok[:5]))
    if [jpo.ics_heures(x) for x in ({"heures": "9h00 à 12h30"}, {"heures": "17h00 à 9h00"}, {"heures": "9h00 à 12h00", "fin": "2027-01-02"},
                                    {"heures": "25h00 à 26h00"}, {"heures": "le matin"}, {"heures": None})] != [("090000", "123000"), None, None, None, None, None]:
        bad.append("jpo.ics_heures")
    extra = [{"date": "2026-12-17", "fin": None}, {"date": "2026-12-01", "fin": "2026-12-17"}, {"date": "2026-12-10", "fin": "2026-12-18"},
             {"date": "2026-12-18", "fin": "2027-01-01"}, {"date": "2026-12-18", "fin": "2027-01-02"}]
    eo = RB.node(RB.STUB + STUB + "\n".join(top(c.js, n) for n in ICS_TWINS)
                 + "\nconst D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\nprocess.stdout.write(JSON.stringify(D.xs.map((x) => poIcsOk(x, '2026-12-18'))));", {"xs": extra})
    if eo is not None and eo != [False, False, True, True, False]:
        bad.append(("poIcsOk: passed dates and ranges of weeks", eo))
    # review 11: the establishment's clock written in UTC (Paris winter + 1 h, summer + 2 h, Réunion + 4 h), twins equal
    utc = [("2026-12-19", "090000", "Europe/Paris", "20261219T080000Z"), ("2027-06-05", "090000", "Europe/Paris", "20270605T070000Z"),
           ("2027-01-09", "140000", "Indian/Reunion", "20270109T100000Z"), ("2027-01-09", "090000", "America/Martinique", "20270109T130000Z"),
           ("2027-03-28", "010000", "Europe/Paris", "20270328T000000Z"), ("2027-03-28", "040000", "Europe/Paris", "20270328T020000Z")]
    if [jpo.ics_utc(d, h, z) for d, h, z, _ in utc] != [w for *_, w in utc]:
        bad.append(("jpo.ics_utc", [jpo.ics_utc(d, h, z) for d, h, z, _ in utc]))
    ju = RB.node(RB.STUB + top(c.js, "poUtc") + "\nconst D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\nprocess.stdout.write(JSON.stringify(D.map((u) => poUtc(u[0], u[1], u[2]))));", utc)
    if ju is not None and ju != [w for *_, w in utc]:
        bad.append(("poUtc", ju))
    if jpo.ics_tz({"uai": "9741101D"}) != "Indian/Reunion" or jpo.ics_tz({"uai": "0751234X"}) != "Europe/Paris" or jpo.ics_tz({}) != "Europe/Paris":
        bad.append("jpo.ics_tz")
    # Codex (PR #251): the map is keyed by UAI prefixes, not département codes: New Caledonia's establishments are 983…, French
    # Polynesia's 984… (the Onisep file). Every overseas prefix of the open-days files has a zone, and the twins carry the same map.
    if jpo.ics_tz({"uai": "9830705Z"}) != "Pacific/Noumea" or jpo.ics_tz({"uai": "9840349G"}) != "Pacific/Tahiti":
        bad.append(("jpo.ics_tz: Pacific UAI prefixes", jpo.ics_tz({"uai": "9830705Z"}), jpo.ics_tz({"uai": "9840349G"})))
    pj = RB.node(RB.STUB + top(c.js, "PO_TZ") + "\nprocess.stdout.write(JSON.stringify(PO_TZ));", None)
    if pj is not None and pj != jpo.ICS_TZ:
        bad.append(("PO_TZ differs from jpo.ICS_TZ", pj))
    import gzip as _gz
    seen_pre = set()
    for f in sorted((ROOT / "data" / "jpo").rglob("*.csv.gz")):
        try:
            for row in csv.DictReader(_gz.open(f, "rt", encoding="utf-8")):
                u = (row.get("uai") or "")[:3]
                if len(u) == 3 and u[:2] in ("97", "98"):
                    seen_pre.add(u)
        except (OSError, csv.Error, UnicodeDecodeError):
            continue
    if seen_pre - set(jpo.ICS_TZ):
        bad.append(("overseas UAI prefixes without a zone", sorted(seen_pre - set(jpo.ICS_TZ))))
    if "et 4 autres" not in jpo.ics_agenda(hostile[1:2], forms, "2026-12-18").replace("\r\n ", ""):
        bad.append("the formations named are not capped (ICS_FORMS)")
    # the page: one button per coming date, the whole list only up to PO_ICS_MAX, the file written here (nothing sent)
    v = top(c.js, "viewPortesOuvertes")
    if "const ics = poIcsOk(x, today) ?" not in v or 'data-po-ics="${esc(key)}"' not in v or "<span class=\"sr-only\"> : ${esc(poTxt(x.nom || \"\"))}, ${esc(jpoWhen(x))}</span>" not in v:
        bad.append("a coming date's own button, named for a screen reader")
    if 'if (icsAll) icsAll.innerHTML = !icsN ? "" : icsN > PO_ICS_MAX ? `<span class="muted small">${ICONS.calendar}Tout ajouter' not in v or 'icsN > PO_ICS_MAX ? `Pour ajouter la liste' not in v \
            or v.find('id="po-list"') > v.find('id="po-ics-far"') or "const PO_ICS_FORMS = 10, PO_ICS_MAX = 200;" not in c.js:
        bad.append("the whole list in one file only up to PO_ICS_MAX")
    # review 11: the gap named by kind (passed, ranges), the place's message tied to its box
    if "gapPast ? `${fmt(gapPast)} déjà passée" not in v or "gapLong ? `${fmt(gapLong)} sur plus de deux semaines` " not in v \
            or 'aria-describedby="po-lieu-out"' not in v or "Sans la date passée" in v:
        bad.append("the agenda gap by kind, the place's message tied to its box")
    hs = v[v.find("if (results) results.onclick"):v.find("// the place box")]
    if "poSave(poIcs([poAvecVille(x, C())], A, today, location.origin)" not in hs or "poSave(poIcs(xs.map((x) => poAvecVille(x, C())), A, today, location.origin)" not in hs or re.search(r"\bapi(Fetch)?\(", hs):
        bad.append("the file is written in the browser, never asked to the server")
    # Codex, PR 251: the file writes the town the CARD shows (nearest campus, the département's campus), never the first one
    ev = {"virtuel": False, "ville": "Lille", "lieux": [[50.63, 3.06, "Lille", "59"], [50.95, 1.86, "Calais", "62"]]}
    cases = [[ev, {"t": "ville", "lat": 50.95, "lon": 1.85, "nom": "Calais"}], [ev, {"t": "dep", "v": "62", "nom": "Pas-de-Calais"}],
             [ev, {"t": "dep", "v": "59", "nom": "Nord"}], [ev, None], [{**ev, "virtuel": True}, {"t": "ville", "lat": 50.95, "lon": 1.85}]]
    vv = RB.node(RB.STUB + STUB + "\n".join(top(c.js, n) for n in ("haversineKm", "poLieux", "poNearest", "poVilleVue", "poAvecVille"))
                 + "\nconst D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\nprocess.stdout.write(JSON.stringify(D.map(([x, L]) => poAvecVille(x, L).ville)));", cases)
    if vv is not None and vv != ["Calais", "Calais", "Lille", "Lille", "Lille"]:
        bad.append(("poVilleVue: the card's town in the file", vv))
    if "const ville = poVilleVue(x, L);" not in v:
        bad.append("the card and the file read the town with ONE helper")
    if PO_SAVE_WANT not in top(c.js, "poSave"):
        bad.append("poSave: a text/calendar blob, its URL revoked")
    return not bad, f"{sum(len(x[1]) for x in sets)} dates; problems {bad[:3]}"


PO_SAVE_WANT = 'new Blob([text], { type: "text/calendar;charset=utf-8" })'


# ------------------------------------------------------------------ PU5
BROWSER = r"""
const { chromium } = require('playwright');
(async () => {
  const base = process.argv[process.argv.length - 1];
  const b = await chromium.launch(); const errs = []; const out = {};
  const cases = [['wide', { width: 1280, height: 900 }, 'light'], ['dark', { width: 1280, height: 900 }, 'dark'],
                 ['phone', { width: 390, height: 844 }, 'light'], ['p320', { width: 320, height: 700 }, 'dark']];
  for (const [n, vp, scheme] of cases) {
    const ctx = await b.newContext({ viewport: vp, colorScheme: scheme, acceptDownloads: true }); const p = await ctx.newPage();
    p.on('pageerror', (e) => errs.push(n + ': ' + e.message));
    const reqs = []; p.on('request', (r) => reqs.push(r.url()));
    await p.goto(base + '/');
    await p.evaluate(() => localStorage.setItem('villeDepart', JSON.stringify({ nom: 'Lyon', dep: '69', lat: 45.764, lon: 4.8357 })));
    await p.goto(base + '/#/portes-ouvertes');
    await p.waitForFunction(() => (document.getElementById('po-count') || {}).textContent, null, { timeout: 90000 });
    const count = () => p.evaluate(() => document.getElementById('po-count').textContent);
    const o = { before: await count(), days: await p.evaluate(() => document.querySelectorAll('#po-list h3.po-day').length) };
    o.firstDay = await p.evaluate(() => { const r = document.querySelector('#po-list .po-row'); return r ? Math.round(r.getBoundingClientRect().top + 40) : null; });
    o.vh = await p.evaluate(() => innerHeight);
    o.shown = await p.evaluate(() => document.querySelectorAll('#po-list [data-po-i^="po-next-"]').length);
    // review 10: the source's whole sentence opens with a tap (a title shows on hover only)
    o.src = await p.evaluate(() => { const b = document.querySelector('#po-list button.po-srcb'); if (!b) return null; b.click(); const f = b.nextElementSibling;
      return [b.getAttribute('aria-expanded'), !!f && !f.hidden && f.getClientRects().length > 0]; });
    const more = await p.$('#po-list button[data-po-more="po-next"]');
    if (more) { await more.click(); await p.waitForTimeout(300); }
    o.focus = await p.evaluate(() => (document.activeElement && document.activeElement.dataset.poI) || null);
    o.said = await count();
    o.dupDays = await p.evaluate(() => { const t = [...document.querySelectorAll('#po-next-x, #po-list > h3.po-day')].map((h) => h.firstChild.textContent.trim());
      return t.filter((x, i) => t.indexOf(x) !== i); });
    // every visible formation link can be touched: nothing (a fold's tap zone) lies over its centre
    o.covered = await p.evaluate(() => [...document.querySelectorAll('#po-list .po-pour a')].filter((a) => a.getClientRects().length && !a.closest('details:not([open])'))
      .slice(0, 60).filter((a) => { a.scrollIntoView({ block: 'center', behavior: 'instant' }); const r = a.getClientRects()[0]; const e = document.elementFromPoint(r.left + Math.min(8, r.width / 2), r.top + r.height / 2);
        return e && !(e === a || a.contains(e)); }).map((a) => a.textContent.slice(0, 30)));
    o.step = await p.evaluate(() => matchMedia('(max-width: 720px)').matches ? 20 : 40);
    const fold = await p.$('details.po-fold > summary');
    if (fold) await fold.click();
    o.small = await p.evaluate(() => [...document.querySelectorAll('#view button, #view summary, #view input, #view a.btnlink')]
      .filter((e) => e.getClientRects().length && !e.closest('details:not([open]) > :not(summary)'))
      .filter((e) => !e.matches('#po-list .po-more > summary, #po-list .po-remfold > summary') && e.getBoundingClientRect().height < 43.5)   // a remark's « lire la suite » is a word inside the text (WCAG 2.5.8's inline exception)
      .map((e) => (e.textContent || e.id).trim().slice(0, 30)));
    await p.click('[data-po-k="type"][data-po-v="ligne"]'); await p.waitForTimeout(300);
    o.after = await count();
    o.kmOff = await p.evaluate(() => { const f = document.querySelector('#po-filters .po-fs-km'); const n = f && f.querySelector('.po-kmoff');
      return f ? (f.disabled && n && !n.hidden && n.getClientRects().length > 0) : null; });
    o.pressed = await p.evaluate(() => [...document.querySelectorAll('[data-po-k="type"]')].map((x) => x.getAttribute('aria-pressed')).join(','));
    o.fsum = await p.evaluate(() => (document.getElementById('po-fsum') || {}).textContent || null);
    await p.click('[data-po-k="type"][data-po-v="tous"]');
    await p.click('[data-po-k="periode"][data-po-v="saison"]'); await p.waitForTimeout(300);
    o.groups = await p.evaluate(() => { const L = document.getElementById('po-list'); const g = [...L.querySelectorAll('details.po-group')];
      const firstDay = L.querySelector('h3.po-day');
      return { n: g.length, open: g.filter((d) => d.open).length,
               after: g.every((d) => !firstDay || (firstDay.compareDocumentPosition(d) & Node.DOCUMENT_POSITION_FOLLOWING)) }; });
    await p.fill('#po-q', 'zzzzqq'); await p.waitForTimeout(900);
    o.emptyCount = await count();
    o.empty = await p.evaluate(() => [...document.querySelectorAll('#po-list .po-empty button')].map((x) => x.textContent));
    const eff = await p.$('#po-list .po-empty button[data-po-set="q"]');
    if (eff) { await eff.click(); await p.waitForTimeout(300); }
    o.back = await count(); o.q = await p.evaluate(() => document.getElementById('po-q').value);
    // owner, 2026-12-18: the place on the page (a département, then another town), the agenda file of the list and of one date
    await p.fill('#po-lieu', 'Rhône'); await p.waitForTimeout(1200);
    o.dep = [await count(), await p.evaluate(() => document.getElementById('po-lieu-out').textContent), await p.evaluate(() => !!document.querySelector('#po-filters .po-fs-km[hidden]'))];
    // review 10: homonyms once, as buttons, never again in the suggestions under the box
    await p.fill('#po-lieu', 'Saint-Denis'); await p.waitForTimeout(1500);
    o.homs = await p.evaluate(() => [document.querySelectorAll('#po-lieu-out button[data-po-lieu]').length, document.querySelectorAll('#po-lieux option').length]);
    await p.fill('#po-lieu', 'Arras (62)'); await p.waitForTimeout(1500);
    await p.fill('#po-q', 'infirmier'); await p.waitForTimeout(1500);
    o.arras = [await count(), await p.evaluate(() => [...document.querySelectorAll('#po-list .po-km')].slice(0, 3).map((k) => k.textContent))];
    o.icsBtn = await p.evaluate(() => { const x = document.querySelector('button[data-po-icsall]'); return x ? x.textContent : null; });
    if (o.icsBtn) {
      const [d] = await Promise.all([p.waitForEvent('download'), p.click('button[data-po-icsall]')]);
      o.icsAll = require('fs').readFileSync(await d.path(), 'utf8');
      const [d1] = await Promise.all([p.waitForEvent('download'), p.locator('#po-list button[data-po-ics]').first().click()]);
      o.icsOne = require('fs').readFileSync(await d1.path(), 'utf8'); o.icsName = d1.suggestedFilename();
      o.icsSaid = await count();
    }
    o.scroll = await p.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    o.h1 = await p.evaluate(() => document.querySelectorAll('h1').length);
    o.leak = reqs.filter((u) => /Lyon|45\.76|4\.83|Arras|Rh%C3%B4ne|Rhône|infirmier.*(lat|lon)|\.ics/.test(u) && !/search\/codes\?q=infirmier$/.test(u));
    out[n] = o; await ctx.close();
  }
  process.stdout.write(JSON.stringify({ ...out, errs })); await b.close();
})();
"""


@check("PU5 browser: wide, phone, 320 px, dark: day headings, chips, the phone summary, empty result and its way back, folded groups, 44 px")
def pu5(c: Ctx):
    if not c.browser:
        return True, "skipped (run with --browser)"
    exe = shutil.which("node")
    if not exe or nodefile.run([exe, "-e", "require('playwright')"], capture_output=True, cwd=str(ROOT)).returncode:
        return True, "skipped (node or playwright not installed)"
    if not c.db.exists():
        return True, "skipped (no warehouse)"
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    env = {**os.environ, "SUPTRACKER_ANALYTICS_DIR": tempfile.mkdtemp(), "SUPTRACKER_DB": str(c.db)}
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run([exe, "-e", BROWSER, f"http://127.0.0.1:{port}"], capture_output=True, text=True, timeout=600, cwd=str(ROOT))
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-500:]
    o = json.loads(r.stdout)
    bad = []
    for n in ("wide", "dark", "phone", "p320"):
        x = o[n]
        if not x["days"] or " sur place, " not in x["before"] or x["before"] == x["after"]:
            bad.append((n, "day headings, or a chip that does not change the list", x["days"], x["before"], x["after"]))
        if x["src"] != ["true", True]:
            bad.append((n, "the source's whole sentence does not open with a tap", x["src"]))
        if x["homs"][0] < 2 or x["homs"][1]:
            bad.append((n, "homonyms: buttons, and not again in the suggestions", x["homs"]))
        if x["dupDays"]:
            bad.append((n, "a day cut between two pages (its heading twice)", x["dupDays"][:2]))
        if "de plus affichée" not in x["said"]:
            bad.append((n, "« Voir les jours suivants » is not said in the status", x["said"]))
        if n == "phone" and (x["firstDay"] is None or x["firstDay"] > x["vh"] - 80):
            bad.append((n, "no date within the first phone screen", x["firstDay"], x["vh"]))
        if x["focus"] != f"po-next-{x['shown']}":
            bad.append((n, "after « Voir les dates suivantes » the focus is not on the first new card", x["focus"]))
        if x["covered"]:
            bad.append((n, "a formation link lies under another element", x["covered"][:3]))
        if x["kmOff"] is not True or " sur place" in x["after"]:
            bad.append((n, "« En ligne » alone: distance disabled with its reason, no « sur place » count", x["kmOff"], x["after"]))
        if x["emptyCount"] != "Aucune date pour ces critères.":
            bad.append((n, "the status still counts what the list no longer shows", x["emptyCount"]))
        if x["pressed"] != "false,false,true":
            bad.append((n, "the chosen chip is not the pressed one", x["pressed"]))
        if n in ("phone", "p320") and (not x["fsum"] or "en ligne" not in x["fsum"]):
            bad.append((n, "the phone's « Filtrer » does not say the active values", x["fsum"]))
        if not x["groups"]["n"] or x["groups"]["open"] or not x["groups"]["after"]:
            bad.append((n, "the passed / long groups: present, folded, after the coming days", x["groups"]))
        if not any(t.startswith("Effacer") for t in x["empty"]) or x["back"].startswith("Aucune date") or x["q"]:
            bad.append((n, "an empty result has no way back", x["empty"], x["back"]))
        if n in ("phone", "p320") and x["small"]:
            bad.append((n, "controls under 44 px", x["small"][:4]))
        if not x["dep"][0] or "Rhône (69)" not in x["dep"][1] or not x["dep"][2]:
            bad.append((n, "a département typed: the list, what the box says, no distance chips", x["dep"]))
        if not x["arras"][1] or any("d'Arras" not in k for k in x["arras"][1]):
            bad.append((n, "another town typed: the distances from it, « d'Arras »", x["arras"]))
        nb = re.search(r"Ajouter ces (\d+) dates", x.get("icsBtn") or "")
        if not nb or (x.get("icsAll") or "").count("BEGIN:VEVENT") != int(nb.group(1)) or (x.get("icsOne") or "").count("BEGIN:VEVENT") != 1 \
                or not (x.get("icsName") or "").startswith("portes-ouvertes-") or "Fichier prêt" not in (x.get("icsSaid") or ""):
            bad.append((n, "the agenda files (the list's, one date's) and the status that says so", x.get("icsBtn"), x.get("icsName"), x.get("icsSaid")))
        if x["scroll"] or x["leak"] or x["h1"] != 1:
            bad.append((n, "horizontal scroll, the town sent, or not one h1", x["scroll"], x["leak"][:1], x["h1"]))
    if o["errs"]:
        bad.append(("JS errors", o["errs"][:2]))
    return not bad, f"wide {o['wide']['before']!r} -> {o['wide']['after']!r}; problems {bad[:4]}"


# ------------------------------------------------------------------ PU6
MUTANTS = [
    ("js", "PU1", "passed dates among the coming ones", "((x.fin || x.date) < today ? past :", "(false ? past :"),
    ("js", "PU1", "a month-long range at the top", "poDays(x) > PO_LONG_DAYS ? longs : next", "poDays(x) > 400 ? longs : next"),
    ("js", "PU1", "the range's end ignored", "const poDays = (x) => (x.fin ?", "const poDays = (x) => (false ?"),
    ("js", "PU2", "an offer merged with a formation", "const k = `${f[0] || c}|${f[1] === false}`;", "const k = `${f[0] || c}`;"),
    ("js", "PU2", "the duplicate names back", "const fs = poNames(poOrdered(x, A, poUI), A), cut", "const fs = poOrdered(x, A, poUI).map((c) => [c]), cut"),
    ("js", "PU2", "three formations per card on a wide screen", "cut = phone ? 1 : 2,", "cut = phone ? 1 : 3,"),
    ("js", "PU3", "a distance for online sessions", 'wider != null && F.type !== "ligne" ? ["km"', 'wider != null ? ["km"'),
    ("js", "PU3", "the typed words unescaped", "Effacer « ${esc(F.q.trim())} »", "Effacer « ${F.q.trim()} »"),
    ("js", "PU3", "no way to the whole season", 'F.periode === "avenir" ? ["periode", "saison", "Voir aussi les dates passées"] : null', "null"),
    ("js", "PU4", "the remark dropped", '${x.remarque ? `<div class="small po-rem">À savoir : ${poRem(x.remarque)}</div>` : ""}', ""),
    ("js", "PU4", "the source folded", '<span class="muted po-src"> · ${src}</span></div>', '<details class="small muted po-src"><summary>Source</summary>${src}</details></div>'),
    ("js", "PU4", "the groups first", '${next.length ? daysHtml("po-next", next, poUI.n)',
     '${group("po-past", "Déjà passées", "", past, poUI.np)}${next.length ? daysHtml("po-next", next, poUI.n)'),
    ("js", "PU1", "a day counted on the page only", "total: total.get(w), start: i", "total: 1, start: i"),
    ("js", "PU1", "a day cut between two pages", "if (g && g.w === w) g.xs.push(x);\n    else if (i < n)", "if (g && g.w === w && i < n) g.xs.push(x);\n    else if (i < n)"),
    ("js", "PU4", "the next page restarts inside a day", "const from = poShown[id] || poUI[k]; poUI[k] = from + step;", "const from = poUI[k]; poUI[k] = from + step;"),
    ("js", "PU4", "the distance back in the grey line", "const meta = `${kind}${kmTag}", "const meta = `${kind}"),
    ("js", "PU4", "a new tab unsaid", 'voir la page de l\'établissement ↗<span class="sr-only"> (nouvel onglet)</span></a>', "voir la page de l'établissement ↗</a>"),
    ("js", "PU4", "the distance note after its chips", '${first ? note : ""}<div class="obs-pills po-pills">', '<div class="obs-pills po-pills">'),
    ("js", "PU4", "the day's fold unnamed", 'autres dates du ${esc(g.w)}</summary>', 'autres dates de ce jour</summary>'),
    ("js", "PU4", "a long remark cut", "</summary>${esc(s)}</details>", "</summary></details>"),
    ("js", "PU4", "a remark escaped no more", "if (s.length <= PO_REM_MAX) return esc(s);", "if (s.length <= PO_REM_MAX) return s;"),
    ("js", "PU4", "the warning above an empty list", "if (avant) avant.hidden = !kept.length;", "if (avant) avant.hidden = false;"),
    ("js", "PU4", "concours without dates first", ".sort((a, b) => (b.dates.length > 0) - (a.dates.length > 0));", ";"),
    ("css", "PU4", "the day heading scrolls away", "h3.po-day { position: sticky; top: 0;", "h3.po-day { position: static; top: 0;"),
    ("css", "PU4", "« Les dates » shown on a phone", "  .po-dates-h { position: absolute;", "  .po-datesX { position: absolute;"),
    ("js", "PU1", "the first new date mis-indexed", "total: total.get(w), start: i", "total: total.get(w), start: 0"),
    ("js", "PU4", "the focus lost after « Voir les suivantes »", 'draw({ focus: `[data-po-i="${id}-${from}"]`, open: id, added: id, from })', "draw()"),
    ("js", "PU4", "the focus lost after an empty result's button", 'set(s.dataset.poSet, s.dataset.poV, { focus: "#po-count" })', "set(s.dataset.poSet, s.dataset.poV)"),
    ("js", "PU4", "no « À vérifier » badge", '${x.source === "site" ? `<span class="badge po-verif" title="${PO_VERIF}">À vérifier<span class="sr-only"> : ${PO_VERIF}</span></span>` : ""}', ""),
    ("js", "PU4", "the « À vérifier » badge unexplained", '<span class="badge po-verif" title="${PO_VERIF}">À vérifier<span class="sr-only"> : ${PO_VERIF}</span></span>', '<span class="badge po-verif">À vérifier</span>'),
    ("js", "PU4", "the list drawn at each key", "clearTimeout(dt); dt = setTimeout(() => draw(), PO_TYPE_MS);", "draw();"),
    ("js", "PU4", "the distance live for online only", "kmFs.disabled = kmOff;", "kmFs.disabled = false;"),
    ("js", "PU4", "« 0 en ligne » under one type", 'poUI.type === "tous" ? `${nDates(kept.length)} :', 'true ? `${nDates(kept.length)} :'),
    ("js", "PU4", "the warning back at the bottom", '<p class="small po-avant">${phone ?', '<p class="small po-avantX">${phone ?'),
    ("js", "PU4", "the phone drops the lead", '<p class="small">${PO_LEAD}</p><p class="small">${PO_AVANT}</p>', '<p class="small">${PO_AVANT}</p>'),
    ("js", "PU1", "a phone page cut at whole days", "if (!whole && i + 1 >= n) break;", "if (false) break;"),
    ("js", "PU1", "the short source's link not said as a new tab", '"détails"} ↗<span class="sr-only"> (nouvel onglet)</span></a>` : ""}`;\n}', '"détails"} ↗</a>` : ""}`;\n}'),
    ("js", "PU1", "the plain source's link not said as a new tab", '"détails"} ↗<span class="sr-only"> (nouvel onglet)</span></a>` : ""}`;\n  return `<button', '"détails"} ↗</a>` : ""}`;\n  return `<button'),
    ("js", "PU1", "the short source without its whole sentence on hover", 'aria-expanded="false" title="Source : ${esc(full)}">', 'aria-expanded="false">'),
    ("js", "PU1", "the short source's sentence not one tap away", '<span class="po-srcfull" hidden> (${esc(full)})</span>', ''),
    ("js", "PU1", "the link's words twice in the source's sentence", '.replace(/\\s*\\(<a [\\s\\S]*?<\\/a>\\)/g, "")', ''),
    ("js", "PU1", "a button that says nothing more", "if (foldText(full) === foldText(short)) return", "if (false) return"),
    ("js", "PU1", "a time in the remark missed", "const PO_HEURE_RE = /\\b\\d{1,2} ?h(?: ?\\d{2})?\\b/i;", "const PO_HEURE_RE = /\\b\\d{1,2}h\\d{2}\\b/i;"),
    ("js", "PU4", "« horaires non indiqués » beside a time", ': x.remarque && (x.heures || PO_HEURE_RE.test(x.remarque)) ? "" :', ': x.heures && x.remarque ? "" :'),
    ("js", "PU4", "a guillemet alone at a line's end", "`«\\u00a0${poUI.q.trim()}\\u00a0»`", "`« ${poUI.q.trim()} »`"),
    ("css", "PU4", "a card under the sticky day heading", "#po-list .po-row, #po-list [data-po-i], #po-list a, #po-list button { scroll-margin-top: 72px; }", ""),
    ("js", "PU4", "the source's tap does nothing", "sb.nextElementSibling.hidden = !o;", ""),
    ("js", "PU4", "homonyms again in the suggestions", 'if (hs.length > 1 && llist) llist.innerHTML = "";', ""),
    ("css", "PU4", "the source's button under 44 px", "  .po-src .po-srcb { min-height: 44px; padding: 0; }", ""),
    ("js", "PU1", "the short source's link unchecked", "const url = x.source === \"site\" ? jpoUrl(x.site) : jpoUrl(x.voir);\n  // 2026-12-19", "const url = x.source === \"site\" ? x.site : x.voir;\n  // 2026-12-19"),
    ("js", "PU4", "a group open by default", '<details class="po-group" id="${id}"${open(id)}>', '<details class="po-group" id="${id}" open>'),
    ("js", "PU4", "the status redrawn in the list", '<p class="po-count" id="po-count" role="status" tabindex="-1"></p>', '<p class="po-count" id="po-count" tabindex="-1"></p>'),
    ("js", "PU4", "the chips' state not redrawn", 'else b.setAttribute("aria-pressed", String(String(poUI[b.dataset.poK]) === b.dataset.poV && !(kmOff && b.dataset.poK === "km")));', "else;"),
    ("js", "PU4", "a listener on #view", "if (filters) filters.onclick = (e) =>", "if (filters) $view.onclick = (e) =>"),
    ("js", "PU4", "the concours's sentence of one formation", 'today, "agenda")}<p class="small">', 'today)}<p class="small">'),
    ("js", "PU4", "40 dates on a phone", "const PO_PAGE_PHONE = 20;", "const PO_PAGE_PHONE = 40;"),
    ("js", "PU4", "a select back", '${pills("type", "Type", [["tous", "Tout"], ["place", "Sur place"], ["ligne", "En ligne"]])}',
     '<select id="po-type"><option value="tous">Tout</option></select>'),
    ("css", "PU4", "the yellow tiles without the paper tokens", ":is(.pf-opt:has(input:checked)), .po-day {", ":is(.pf-opt:has(input:checked)) {"),
    # PU8 the place
    ("js", "PU8", "a département keeps every place", "return poLieux(x).some((l) => l[3] === home.v);", "return true;"),
    ("js", "PU8", "online sessions filtered by département", 'if (!x.virtuel && home && home.t === "dep") return', 'if (home && home.t === "dep") return'),
    ("js", "PU8", "a homonym taken at random", "if (same.length === 1) return", "if (same.length >= 1) return"),
    ("js", "PU8", "a département's code not read", "|| t.toUpperCase() === v ||", "||"),
    ("js", "PU8", "« de Arras »", "/^[AEIOUYHÀÂÉÈÊÎÔÛ]/i.test(t) ? `d'${t}` : `de ${t}`", "`de ${t}`"),
    ("js", "PU8", "the profile's town ignored", "if (F.lieu === undefined) return home ?", "if (F.lieu === undefined) return false ?"),
    ("js", "PU4", "« de chez vous » from any town", '${L.home ? "de chez vous" : esc(poDe(L.nom))}', '${"de chez vous"}'),
    ("js", "PU8", "a place stored", "poUI.lieu = L; poUI.n = step;", 'poUI.lieu = L; store.set("villeDepart", L); poUI.n = step;'),
    ("js", "PU8", "the suggestions unescaped", '.map((o) => `<option value="${esc(o)}">`)', '.map((o) => `<option value="${o}">`)'),
    ("js", "PU3", "no way back to the whole of France from a département", 'dep && F.type !== "ligne" ? ["lieu", "", "Chercher dans toute la France"] : null,', ""),
    # PU9 the agenda
    ("js", "PU9", "a comma unescaped", '.replace(/,/g, "\\\\,")', ""),
    ("js", "PU9", "a line too long", "if (len(cur + ch) > (out.length ? 74 : 75))", "if (len(cur + ch) > 200)"),
    ("js", "PU9", "the last day dropped", "`DTEND;VALUE=DATE:${icsDay(x.fin || x.date, 1)}`", "`DTEND;VALUE=DATE:${icsDay(x.fin || x.date)}`"),
    ("js", "PU9", "« à vérifier » dropped", ': "À vérifier sur le site de l\'établissement avant de vous déplacer."}${src', ': ""}${src'),
    ("js", "PU9", "the source dropped", " Source : ${PO_SRC_WORDS[x.source] || \"Onisep\"}.", ""),
    ("js", "PU9", "a link unchecked", 'const src = x.source === "site" ? jpoUrl(x.site) : jpoUrl(x.voir), page', 'const src = x.source === "site" ? x.site : x.voir, page'),
    ("js", "PU9", "a passed date to the agenda", "const poIcsOk = (x, today) => (x.fin || x.date) >= today &&", "const poIcsOk = (x, today) => true &&"),
    ("js", "PU9", "a range of months to the agenda", "&& poDays(x) <= PO_LONG_DAYS;", ";"),
    ("js", "PU9", "a whole region in one file", 'icsN > PO_ICS_MAX ? `<span class="muted small">${ICONS.calendar}Tout ajouter', 'false ? `<span class="muted small">${ICONS.calendar}Tout ajouter'),
    ("js", "PU9", "LOCATION is the town alone", 'lieu = x.virtuel ? "En ligne" : (ville ? `${nom}, ${ville}` : "")', 'lieu = x.virtuel ? "En ligne" : ville'),
    ("js", "PU9", "hours written in local time", 'return `${new Date(t).toISOString().replace(/[-:]/g, "").slice(0, 15)}Z`;', 'return `${iso.replace(/-/g, "")}T${hms}`;'),
    ("js", "PU9", "Pacific keyed by département code", '"983": "Pacific/Noumea", "984": "Pacific/Tahiti"', '"988": "Pacific/Noumea", "987": "Pacific/Tahiti"'),
    ("js", "PU9", "overseas read as Paris", 'const tz = (Object.values(PO_TZ).includes(x.tz) && x.tz) || PO_TZ[String(x.uai || "").slice(0, 3)] || "Europe/Paris";', 'const tz = "Europe/Paris";'),
    ("js", "PU8", "the place's message not tied to its box", 'aria-describedby="po-lieu-out"', ''),
    ("js", "PU9", "the gap said as one lump", 'gapPast ? `${fmt(gapPast)} déjà passée', 'false ? `${fmt(gapPast)} déjà passée'),
    ("js", "PU9", "the file drops the URL", '...(url ? [`URL:${url}`] : []),', ''),
    ("js", "PU9", "an offer linked as a page", '(A.formations[k] || [])[1] !== false', 'true'),
    ("js", "PU9", "no page when the date has no link", 'page = src ? "" : poPage(x, A, origin)', 'page = ""'),
    ("js", "PU9", "a date without hours silent", '", horaires non indiqués"}', '""}'),
    ("js", "PU9", "the file writes the first campus, not the card's", 'return near && near.ville ? near.ville : inDep && inDep[2] ? inDep[2] : x.ville', 'return x.ville'),
    ("js", "PU9", "the file asked to the server", 'poSave(poIcs([poAvecVille(x, C())], A, today, location.origin), `portes-ouvertes-${x.date}.ics`);', 'api(`/api/jpo/ics?d=${x.date}`);'),
    ("js", "PU9", "the formations unlimited", "names.slice(0, PO_ICS_FORMS).join", "names.join"),
    ("js", "PU9", "no reminder", '"TRIGGER:-P1D"', '"TRIGGER:PT0M"'),
    ("js", "PU9", "a range read as one timed day", "if (!m || x.fin) return null;", "if (!m) return null;"),
    ("js", "PU9", "an online date without « En ligne »", 'lieu = x.virtuel ? "En ligne" : (ville', 'lieu = x.virtuel ? "" : (ville'),
    ("js", "PU9", "names twice", "const names = [...new Set((x.formations || [])", "const names = [...new Array(...(x.formations || [])"),
    ("js", "PU8", "« Lyon 7e » not understood", "const PO_ARR = /", "const PO_ARR0 = /"),
    ("css", "PU4", "a chip under 44 px", ".po-pills button { min-height: 44px; }", ".po-pills button { min-height: 30px; }"),
]


@check("PU6 mutation test: every seeded bug is caught by PU1-PU4, PU8, PU9")
def pu6(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    base = [k for k in ("PU1", "PU2", "PU3", "PU4", "PU8", "PU9") if not by[k](c)[0]]
    if base:
        return False, f"the unmutated code fails {base}"
    if not shutil.which("node"):
        return True, "node absent: not run"
    missed = []
    for kind, target, name, old, new in MUTANTS:
        src = c.js if kind == "js" else c.css
        if src.count(old) != 1:
            missed.append(f"{name} (anchor {src.count(old)})")
            continue
        m = Ctx.__new__(Ctx)
        m.db, m.browser, m.js, m.css = c.db, False, c.js, c.css
        if kind == "js":
            m.js = c.js.replace(old, new, 1)
        else:
            m.css = c.css.replace(old, new, 1)
        try:
            ok = by[target](m)[0]
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(name)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


# ------------------------------------------------------------------ PU7
@check("PU7 wiring and docs: test file and CI duration, nightly suite, README section, project rule")
def pu7(c: Ctx):
    bad = []
    if not (ROOT / "tests" / "test_portes_ui.py").exists() or '"tests/test_portes_ui.py"' not in (ROOT / "tests" / "durations.json").read_text():
        bad.append("test file / CI duration")
    if '"portes_ui": ("PU5",)' not in (ROOT / "scripts" / "browser_nightly.py").read_text():
        bad.append("nightly suite")
    if "## Portes ouvertes et webinaires près de chez moi, la page refaite (owner, 2026-12-18)" not in (ROOT / "README.md").read_text():
        bad.append("README section")
    if "**Portes ouvertes près de chez moi, la page refaite (owner, 2026-12-18).**" not in memoire.texte():
        bad.append("project rule")
    return not bad, f"problems {bad}"


def run(db: Path = ROOT / "data" / "suptracker.duckdb", browser: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db, browser)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": f"{detail} ({time.time() - t0:.1f} s)"})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args(argv)
    res = run(Path(a.db), a.browser)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"])[:1500])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
