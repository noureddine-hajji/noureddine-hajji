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
"""
from __future__ import annotations

import argparse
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


TWINS = ("PO_KM", "PO_LONG_DAYS", "poDays", "poGroups", "poWiden", "poNames", "jpoWhen", "poDayGroups", "PO_SRC_SHORT", "poSrc")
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
    src = twins(c, "const jpoSrc = (e) => 'phrase <b>longue</b> ' + e.source; const jpoUrl = (u) => (/^https:/.test(u || '') ? u : null);"
                " process.stdout.write(JSON.stringify(D.xs.map(poSrc)));",
                {"xs": [{"source": "onisep", "voir": "https://o.fr/x"}, {"source": "site", "site": "https://e.fr/p", "voir": "https://o.fr/y"},
                        {"source": "fiche_site"}, {"source": "onisep", "voir": "javascript:alert(1)"}]})
    want_src = ['<span title="Source : phrase longue onisep">Source : Onisep</span> · <a href="https://o.fr/x" target="_blank" rel="noopener">détails ↗<span class="sr-only"> (nouvel onglet)</span></a>',
                '<span title="Source : phrase longue site">Source : site de l\'établissement</span> · <a href="https://e.fr/p" target="_blank" rel="noopener">voir la page ↗<span class="sr-only"> (nouvel onglet)</span></a>',
                '<span title="Source : phrase longue fiche_site">Source : fiche Parcoursup et site de l\'établissement</span>',
                '<span title="Source : phrase longue onisep">Source : Onisep</span>']
    if src != want_src:
        bad.append(("poSrc", src))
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
    if '<a href="#/f/${esc(c)}" title="Fiche ${i + 1} sur ${cs.length} de cette formation">fiche ${i + 1}</a>' not in view or '<a href="#/f/${esc(cs[0])}">${esc(name)}</a>' not in view:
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
             [{"q": HOSTILE, "km": 50, "type": "tous", "periode": "saison"}, None]]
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
            [["q", "", "Effacer « &lt;img src=x onerror=alert(1)&gt; »"]]]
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
    if 'const kmTag = x.virtuel ? "" : km != null ? `<span class="po-km"><strong>${fmt(km)} km</strong> de chez vous</span>` : "";' not in v \
            or "const meta = `${kind}${kmTag}" not in v:
        bad.append("the distance (second sort key) beside the kind and hours")
    if '<summary>Filtrer <span class="po-fsum" id="po-fsum"></span></summary>${home ? poVille : ""}' not in v \
            or ".po-dates-h { position: absolute;" not in phone_css(css):
        bad.append("the phone's first screen: town line inside « Filtrer », « Les dates » for screen readers only")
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
    if not re.search(r"\.pf-opt:has\(input:checked\), \.po-day, \.po-noville \{\n  --ink: var\(--paper-ink\)", css):
        bad.append("the yellow tiles must read with the paper tokens (ink text in both themes)")
    if not re.search(r'\.po-pills button\[aria-pressed="true"\] \{ background: var\(--select\); color: var\(--select-ink\); border: 2px solid var\(--edge\); font-weight: 700;', css):
        bad.append("a chosen chip is the selected state: --select, an ink edge and bold")
    for sel in (".po-pills button", ".po-qf input", ".po-group > summary"):
        mm = re.search(re.escape(sel) + r" \{([^}]*)\}", css)
        if not mm or "min-height: 44px" not in mm.group(1):
            bad.append((sel, "under 44 px"))
    if ".po-fold > summary { cursor: pointer; min-height: 44px;" not in phone_css(css):
        bad.append("the phone's « Filtrer » under 44 px")
    texts = re.findall(r"`([^`]*)`|\"([^\"]*)\"|'([^']*)'", v)
    words = " ".join(a or b or d for a, b, d in texts)
    if PERSON.search(re.sub(r"<[^>]+>|\$\{[^}]*\}", " ", words)):
        bad.append(("tutoiement", PERSON.search(words).group(0)))
    return not bad, f"{len(bad)} problems {bad[:5]}"


# ------------------------------------------------------------------ PU5
BROWSER = r"""
const { chromium } = require('playwright');
(async () => {
  const base = process.argv[process.argv.length - 1];
  const b = await chromium.launch(); const errs = []; const out = {};
  const cases = [['wide', { width: 1280, height: 900 }, 'light'], ['dark', { width: 1280, height: 900 }, 'dark'],
                 ['phone', { width: 390, height: 844 }, 'light'], ['p320', { width: 320, height: 700 }, 'dark']];
  for (const [n, vp, scheme] of cases) {
    const ctx = await b.newContext({ viewport: vp, colorScheme: scheme }); const p = await ctx.newPage();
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
    o.scroll = await p.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    o.h1 = await p.evaluate(() => document.querySelectorAll('h1').length);
    o.leak = reqs.filter((u) => /Lyon|45\.76|4\.83/.test(u));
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
    ("js", "PU1", "the short source's link not said as a new tab", '"détails"} ↗<span class="sr-only"> (nouvel onglet)</span></a>', '"détails"} ↗</a>'),
    ("js", "PU1", "the short source without its whole sentence", '<span title="Source : ${esc(full)}">', '<span>'),
    ("js", "PU1", "the short source's link unchecked", "const url = x.source === \"site\" ? jpoUrl(x.site) : jpoUrl(x.voir);", "const url = x.source === \"site\" ? x.site : x.voir;"),
    ("js", "PU4", "a group open by default", '<details class="po-group" id="${id}"${open(id)}>', '<details class="po-group" id="${id}" open>'),
    ("js", "PU4", "the status redrawn in the list", '<p class="po-count" id="po-count" role="status" tabindex="-1"></p>', '<p class="po-count" id="po-count" tabindex="-1"></p>'),
    ("js", "PU4", "the chips' state not redrawn", 'else b.setAttribute("aria-pressed", String(String(poUI[b.dataset.poK]) === b.dataset.poV && !(kmOff && b.dataset.poK === "km")));', "else;"),
    ("js", "PU4", "a listener on #view", "if (filters) filters.onclick = (e) =>", "if (filters) $view.onclick = (e) =>"),
    ("js", "PU4", "the concours's sentence of one formation", 'today, "agenda")}<p class="small">', 'today)}<p class="small">'),
    ("js", "PU4", "40 dates on a phone", "const PO_PAGE_PHONE = 20;", "const PO_PAGE_PHONE = 40;"),
    ("js", "PU4", "a select back", '${pills("type", "Type", [["tous", "Tout"], ["place", "Sur place"], ["ligne", "En ligne"]])}',
     '<select id="po-type"><option value="tous">Tout</option></select>'),
    ("css", "PU4", "the yellow tiles without the paper tokens", ".pf-opt:has(input:checked), .po-day, .po-noville {", ".pf-opt:has(input:checked) {"),
    ("css", "PU4", "a chip under 44 px", ".po-pills button { min-height: 44px; }", ".po-pills button { min-height: 30px; }"),
]


@check("PU6 mutation test: every seeded bug is caught by PU1-PU4")
def pu6(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    base = [k for k in ("PU1", "PU2", "PU3", "PU4") if not by[k](c)[0]]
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
