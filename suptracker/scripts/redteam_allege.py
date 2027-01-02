"""Red team of the phone-light version (owner, 2026-12-04): the header, the search card, the formation page, Mes vœux and the
open days read shorter on a phone; nothing is removed, wide screens are unchanged.

    python scripts/redteam_allege.py [--db PATH] [--real] [--checks AL1,AL2] [--browser]

  AL1 header: on a phone (and only there) the tagline under the name is not drawn; the link keeps the site's name
  AL2 search card (option B + the position): on a phone the card reads the official rate, « Vos deux spécialités » and « Admis avec
      votre mention ou moins / sous votre moyenne » as lines, BEFORE one fold « Voir le détail » that holds the rates per bac, the jury,
      the apprenticeship offers and the robustesse line (named in its summary); on a wide screen the card is drawn as before (fold
      above the figures, robustesse line under them); Node draws carteMore with and without the robustesse line
  AL3 formation page: on a phone the access tile's sentence folds under « Pas vos chances d’admission : que veulent dire ces deux chiffres ? », who the admits are
      folds under its heading which keeps the share of nouveaux bacheliers and the « majorité » label, the report's lines fold while
      the student's own line stays in sight, the call's campaigns fold while its lead stays, Plan B folds its plans under
      « Voir les N plans B » with the SAME rows (never inline Plan B); the six tabs sit in a 3-column grid with 44 px buttons
  AL4 Mes vœux: Node draws vxMessages: on a wide screen the messages as before; on a phone the alerts (« warn » and « aucune
      sécurité ») are never folded and come first, the position keeps its sentence (never the compact figure), two or more information lines fold under a counted summary, one stays open; every
      message is drawn exactly once; the zone tiles (« dont N solide » included) are never folded; the places join the name block on a
      phone only; the notes fold under a summary with the « pas des chances » line kept in sight
  AL5 open days: on a phone the filters fold under « Filtrer : … » with the online sentence inside; a day is a heading; each line
      keeps its source (« à vérifier » included) in sight, outside any fold; the first formation is named, the others folded counted
  AL6 every summary the phone version adds is >= 44 px tall (or has a 44 px tap zone) inside a phone media query; the new phone
      rules live only inside `@media (max-width: 720px)`
  AL7 mutation test: every seeded bug in AL1-AL6 is caught by the check it targets
  AL8 (--browser) Pixel 5, a bac général profile with an average and a list: header tagline hidden, a search card <= 0.95 screen
      with the three figures before its fold and the robustesse line inside it, formation page <= 9 screens with its tabs in two
      rows, Mes vœux <= 10.5 screens without its open days card (<= 3.5) with its tiles and any alert in sight, open days with sources in sight; wide screen (1500 px: from 721 to 1439 px the tagline was already hidden):
      none of the phone folds, the tagline drawn; 0 JS errors, no horizontal scroll; (option A, owner 2026-12-13) the card's two
      bubbles side by side with one small type for their notes, and L'essentiel's second bubble printing the SAME admits' share as
      the search card for the same formation and profile, beside the profile's bubble that carries the official rate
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
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402  (lot 1, PR 9: Node programs through a file)

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
PHONE_MQ = "@media (max-width: 720px)"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False, browser: bool = False, js: str | None = None, css: str | None = None,
                 html: str | None = None):
        self.db, self.real, self.browser = db, real, browser
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.css = css if css is not None else (STATIC / "style.css").read_text()
        self.html = html if html is not None else (STATIC / "index.html").read_text()


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def node(prog: str, data=None):
    r = nodefile.run(["node", "-e", "const IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog],
                     input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def helper_lines(js: str, starts) -> str:
    return "\n".join(ln for ln in js.splitlines() if ln.startswith(tuple(starts)))


def phone_blocks(css: str) -> list[str]:
    """The bodies of every `@media (max-width: 720px) { … }` block (braces counted)."""
    out, i = [], 0
    while True:
        i = css.find(PHONE_MQ, i)
        if i < 0:
            return out
        j = css.index("{", i) + 1
        depth, k = 1, j
        while depth:
            depth += {"{": 1, "}": -1}.get(css[k], 0)
            k += 1
        out.append(css[j:k - 1])
        i = k


def outside_phone(css: str) -> str:
    """The style sheet with every phone block taken out."""
    out, i = [], 0
    while True:
        k = css.find(PHONE_MQ, i)
        if k < 0:
            return "".join(out) + css[i:]
        out.append(css[i:k])
        j = css.index("{", k) + 1
        depth = 1
        while depth:
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        i = j


def missing(text: str, anchors) -> list[str]:
    return [a[:80] for a in anchors if a not in text]


# ------------------------------------------------------------------------------------------------------ AL1 header
@check("AL1 header: the tagline is hidden on a phone only; the link keeps the site's name")
def al1(c: Ctx):
    bad = []
    if not re.search(r'<a class="brand" href="/">SupCompass <span>', c.html):
        bad.append("the brand link lost its name or its tagline span")
    if not any(re.search(r"\.brand span\s*\{\s*display:\s*none", b) for b in phone_blocks(c.css)):
        bad.append("tagline still drawn on a phone")
    if re.search(r"(?m)^\.brand span\s*\{[^}]*display:\s*none", outside_phone(c.css)):
        bad.append("tagline hidden on a wide screen too")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------ AL2 search card
CARD_ANCHORS = (
    # owner, 2026-12-27 (cards seen whole on a phone): « Détail » opens from the button row, right after the figures; no robustesse (v62)
    '${carteFigures(f, ctx)}\n    ${carteAppTool(f)}`}',
    '${carteMore(f, ctx.reo, carteDetail(f, ctx) + carteSens(f, z, ctx))}',
    'reo: isReo(store.get("profile", null)), fold: narrow(),',
    # owner, 2026-12-13 (option A): the admits' position is the card's second bubble, beside the profile's figure (no longer folded)
    '"Admis sous votre moyenne" : "Admis avec votre mention ou moins"}${tous && pos.moyenne ? ", tous bacs" : ""}</span> <strong class="cpos-v">${nbspPct(v)}</strong>',
    'const pos = ctx.reo ? "" : cartePosLine(f, ctx);',
)
MORE_PROG = r"""
const appOffers = (x) => (x ? '<p>APP</p>' : ''), carteJury = (f) => (f.jury ? '<p>JURY</p>' : ''), carteBacs = () => '<p>BACS</p>',
  carteMajo = () => '<p>MAJO</p>', esc = (x) => String(x);
""" + "%s" + r"""
process.stdout.write(JSON.stringify(IN.map(([f, reo]) => carteMore(f, reo))));
"""


@check("AL2 search card: on a phone the three figures come first, then ONE fold holding the per-bac rates, jury and offers, never the robustesse (v62)")
def al2(c: Ctx):
    bad = missing(c.js, CARD_ANCHORS)
    cases = [[{"jury": 1, "offres_app": [1]}, False], [{}, False], [{"jury": 1}, True], [{}, True]]
    got = node(MORE_PROG % top(c.js, "carteMore"), cases)
    a, b, r, e = got
    if not (a.startswith('<details class="cc-more"><summary class="small">Détail<span class="sr-only"> : ') and 'href="#/f/' in a
            and a.index("JURY") < a.index("APP") and "BACS" in a and "MAJO" in a and a.endswith("</details>")):
        bad.append(("phone fold", a[:200]))
    card = top(c.js, "carteCard")
    if not 0 <= card.find("${carteFigures(f, ctx)}") < card.find("${carteMore("):
        bad.append("the fold above the figures")
    if "robustesse" in (a + b + r + card).lower() or "BACS" not in b:
        bad.append(("robustesse on the card, or the rates per bac out of the fold", b[:200]))
    if "BACS" in r or " : ce que regarde le jury</span></summary>" not in r:
        bad.append(("reorientation fold", r[:200]))
    if e != "":
        bad.append(("empty fold drawn", e[:120]))
    css = "\n".join(phone_blocks(c.css))
    if not re.search(r"\.carte-rc \.cfigs\s*\{\s*grid-template-columns:\s*minmax\(0, 1fr\)", css) or \
            not re.search(r"\.carte-rc \.cf-v\s*\{\s*display:\s*inline;\s*white-space:\s*nowrap", css):
        bad.append("the figures are not lines on a phone")
    return not bad, f"{len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ AL3 formation page
PAGE_ANCHORS = (
    # the access tile: the sentence folded under a question on a phone, as before otherwise
    '${narrow() ? `<details class="sum-why"><summary class="small">Pas vos chances d’admission : que veulent dire ces deux chiffres ?</summary>${explain}</details>` : explain}</div>',
    'const explain = `<p class="sum-explain">${ACCES_EXPLAIN}${sv ? SUIV_EXPLAIN(sv.session) : ""} ${why}${duo ? ` ${posTxt}` : ""}</p>`;',
    # who the admits are: heading + share + label in the summary
    'if (narrow()) return `<details class="adm adm-fold"><summary class="small">${head}${a.pct_neobac != null ? ` ${pct(a.pct_neobac)} de nouveaux bacheliers` : ""}${autresBadge(a)}</summary>',
    # the report: the student's own line (head, headV) before the fold
    '</h3>${head}${headV}${narrow() ? `<details class="more-card"><summary>Toutes les lignes du rapport de cette formation</summary>${all}</details>` : all}',
    'const all = `${blocks}<p class="muted small">${RP_CAVEAT}</p><p class="muted small">${rapportSource(rp)}</p>`;',
    # the call: lead kept, table folded
    '${lead ? `<p class="info">${lead}${places}.</p>` : ""}\n    ${ruptureNote(ok.map((r) => r.session).sort(), RUPT_RANGS, "ne comparez pas les rangs et la part de la liste appelée de part et d\'autre")}\n    ${narrow() ? `<details class="more-card"><summary>Le détail ${ok.length > 1 ? `des ${fmt(ok.length)} campagnes` : "de la campagne"}</summary>` : ""}',
    # Plan B (January 2027, sprint 9): folded as one block on a phone, the same rows in the same order; a wide screen shows them
    # an « ambitieux » keeps its first plan B in view, the others follow in the fold
    '${l.map(pbRow).join("")}</table></div>`;',
    'body = !narrow() || opts.inline || (vu && n === 1) ? `${visee}${table(d.alternatives)}${reserve}`',
    ': vu ? `${table(d.alternatives.slice(0, 1))}${reserve}${plie(n > 2 ? `les ${fmt(n - 1)} autres plans B` : "l\'autre plan B", visee + table(d.alternatives.slice(1)))}`',
    ': plie(n > 1 ? `les ${fmt(n)} plans B` : "le plan B", visee + table(d.alternatives) + reserve);',
    '${body.includes("pb-more") ? "" : paid}', "includePaid: t.checked, ouvert: true }), auClavier(",
)


@check("AL3 formation page: the access sentence, the admits' bar, the report's lines, the call's campaigns and plans B 3+ fold on a phone")
def al3(c: Ctx):
    bad = missing(c.js, PAGE_ANCHORS)
    i = c.js.find("${narrow() ? `<details class=\"more-card\"><summary>Le détail")
    j = c.js.find("\n}\n", i)
    if i < 0 or 'Comprendre l\'appel →</a></p>${narrow() ? "</details>" : ""}</div>`;' not in c.js[i:j]:
        bad.append("the call's fold is never closed")
    css = "\n".join(phone_blocks(c.css))
    if not re.search(r"\.tabs\s*\{\s*display:\s*grid;\s*grid-template-columns:\s*repeat\(3, minmax\(0, 1fr\)\)", css):
        bad.append("the tabs are not a 3-column grid on a phone")
    if not re.search(r"\.tabs button\s*\{[^}]*white-space:\s*normal[^}]*min-height:\s*44px", css):
        bad.append("a tab button under 44 px or its name cut")
    return not bad, f"{len(bad)} problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ AL4 Mes vœux
VX_PROG = r"""
""" + "%s" + r"""
process.stdout.write(JSON.stringify(IN.map(([L, phone]) => vxMessages(L, phone))));
"""
VX_ANCHORS = (
    "${vxMessages(L, phone, (vxLastRows = d.voeux))}",
    "const phone = narrow();",
    # the position keeps its own sentence on a phone too (« … moyenne plus basse que la vôtre »): never the compact figure
    'cartePosFigure(vxPos(v, avg), false, serie)',
    '<td class="num vx-places" data-label="Places">',
    '<section class="card summary vx-read" aria-label="Lecture de votre liste">',
    '${phone ? \'<p class="muted small">Parts d\\\'admis des campagnes passées, pas des chances d\\\'admission. Vérifiez chaque fiche Parcoursup.</p><details class="vx-notes"><summary class="small">À savoir sur ces chiffres et sur votre liste</summary>\' : ""}',
)


def vx_cases(js: str):
    codes = re.findall(r"^  (\w+): ", top(js, "VX_MSG"), re.M)
    infos = [k for k in codes if k not in ("aucune_securite", "filet_ouvert")]
    warn, infos = infos[-1], infos[:3]            # any code may come as a « warn »: the rule reads the level, never the code
    M = lambda code, niv="info": {"code": code, "niveau": niv}  # noqa: E731
    lists = [
        {"zones": {"securite": 1}, "messages": [M(infos[0]), M("aucune_securite", "warn"), M(infos[1]), M(warn, "warn"), M(infos[2])]},
        {"zones": {"securite": 0}, "messages": [M(infos[0]), M(infos[1])]},
        {"zones": {}, "messages": [M(infos[0]), M("aucune_securite", "info")]},
        {"zones": {}, "filets": 1, "messages": [M(infos[0]), M("filet_ouvert")]},
        {"zones": {}, "messages": [M(infos[0])]},
        {"zones": {}, "messages": []},
    ]
    return lists


@check("AL4 Mes vœux: alerts never folded and first, 2+ remarks folded counted, each once; tiles open; places in the name block")
def al4(c: Ctx):
    bad = missing(c.js, VX_ANCHORS)
    pre = "const ZONE_RULES = new Proxy({}, { get: () => 10 });\n" + helper_lines(c.js, ("const esc = ", "const fmt = ", "const LPS_PHRASE = ", "const lpsPhrase = ", "const lpsListe = ")) + "\n" + top(c.js, "VX_MSG") + "\n" + top(c.js, "filetTxt") + "\n" + top(c.js, "ouvertPasFilet") + "\n" + "const vxSansMentionNote = () => '';  // audit 8: the no-mention note (redteam_audit8 AU9)\n" + "const vxVoieNote = () => '';  // audit 8 seventh pass: the series note (redteam_audit8g AG1)\n" + "const placesPrioNote = () => '';  // audit 8 sixth pass: reserved places (redteam_audit8f AF1)\n" + "const vxPeuPublie = () => 0;  // audit 10, PR 5: its own red team (redteam_solide80)\n" + "\n".join(top(c.js, n) for n in ("VX_VOIE_TXT", "vxPourquoi", "vxAgir", "vxAlerte", "vxFilet", "vxMessages")) + "\nconst store = { get: () => null }, vxProfile = () => null, vxRaisons = () => [];"
    # sprint 13.1: the alert's own « Pourquoi ? » is not a folded alert (redteam_alerte_voeux reads it): taken out, the alert must stand
    sans = lambda h: re.sub(r'<details class="vx-pourquoi"><summary>Pourquoi&nbsp;\?</summary>.*?</details>', "", h)
    lists = vx_cases(c.js)
    got = node(VX_PROG % pre, [[L, p] for L in lists for p in (False, True)])
    for n, L in enumerate(lists):
        wide, phone = sans(got[2 * n]), sans(got[2 * n + 1])
        divs = re.findall(r'<div class="(warn|info)[^"]*">', wide)
        if len(divs) != len(L["messages"]) or "<details" in wide:
            bad.append((n, "wide changed", wide[:160]))
        if len(re.findall(r'<div class="(?:warn|info)', phone)) != len(L["messages"]):
            bad.append((n, "a message lost or doubled on a phone"))
        alerts = [m for m in L["messages"] if m["niveau"] == "warn" or m["code"] in ("aucune_securite", "filet_ouvert")]
        infos = [m for m in L["messages"] if m not in alerts]
        fold = phone.find("<details")
        head = phone if fold < 0 else phone[:fold]
        tail = phone[phone.index("</details>") + 10:] if "</details>" in phone else ""
        if fold >= 0 and (len(re.findall(r'<div class="(?:warn|info)', head)) != len(alerts) or "<div" in tail):
            bad.append((n, "an alert folded or not first", phone[:200]))
        if any(m["code"] == "aucune_securite" for m in L["messages"]) and "vx-alert" not in head:
            bad.append((n, "« aucune sécurité » folded"))
        if len(infos) >= 2 and f'<details class="vx-infos"><summary class="small">{len(infos)} remarques sur votre liste</summary>' not in phone:
            bad.append((n, "remarks not folded or miscounted", phone[-200:]))
        if len(infos) < 2 and "<details" in phone:
            bad.append((n, "a lone remark folded"))
    # the zone tiles (« dont N solide ») are drawn before the remarks and never inside a fold
    v = top(c.js, "viewVoeux")
    t, m = v.find("zoneTiles("), v.find("${vxMessages(L, phone")
    if t < 0 or m < 0 or t > m or "<details" in v[max(0, t - 200):t]:
        bad.append("the zone tiles moved under a fold or after the remarks")
    if "${vxMessages(" not in v or 'vx-notes"><summary' not in v or '${phone ? "</details>" : ""}' not in v:
        bad.append("the notes' fold is not closed on a phone")
    css = "\n".join(phone_blocks(c.css))
    if not re.search(r"^\.vx-pl \{ display: none; \}", outside_phone(c.css), re.M) or ".vx-table .vx-pl { display: inline; }" not in css \
            or "table.stack.vx-table td.vx-places { display: none; }" not in css:
        bad.append("the places are not moved into the name block on a phone only")
    return not bad, f"{len(bad)} problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ AL5 open days
PO_ANCHORS = (
    # 2026-12-18 (the page redone, redteam_portes_ui.py): the day headings and the cards serve every screen; a phone still folds
    # the filters, names one formation per card and keeps the source in sight
    "const fs = poNames(poOrdered(x, A, poUI), A), cut = phone ? 1 : 2, shown = fs.slice(0, cut), rest = fs.slice(cut);",
    '<div class="small po-lieu">${lieu}<span class="muted po-src"> · ${src}</span></div>',
    "const src = poSrc(x);",
    '<details class="po-more"><summary class="small">et ${fmt(rest.length)} autre${rest.length > 1 ? "s" : ""} formation${rest.length > 1 ? "s" : ""}</summary><div>${rest.map(form).join(" ; ")}</div></details>',
    "const head = `<h3 class=\"po-day\">${esc(poCap(g.w))} <span class=\"po-dn\">· ${nDates(g.total)}",
    "${phone ? `<details class=\"po-fold no-print\"><summary>Filtrer <span class=\"po-fsum\" id=\"po-fsum\"></span></summary>` : \"\"}",
    # owner, 2026-12-18: the place box (town or département) is the first filter, inside « Filtrer » on a phone
    '<div class="po-filters no-print" id="po-filters">\n      ${poLieu}',
    'Les sessions en ligne sont montrées quel que soit le lieu.</p>',
)


@check("AL5 open days: filters folded on a phone, a day per heading, each line's source (« à vérifier ») in sight")
def al5(c: Ctx):
    bad = missing(c.js, PO_ANCHORS)
    v = top(c.js, "viewPortesOuvertes")
    if "« à vérifier »" not in top(c.js, "jpoSrc") and "à vérifier" not in top(c.js, "jpoSrc"):
        bad.append("jpoSrc no longer says « à vérifier »")
    k = v.find('<details class="po-fold')
    if k >= 0 and '${phone ? "</details>" : ""}' not in v[k:]:
        bad.append("the filters' fold is never closed")
    src_in_fold = re.search(r'<details class="po-more">[^`]*\$\{src\}', v)
    if src_in_fold:
        bad.append("the source sits inside a fold")
    return not bad, f"{len(bad)} problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ AL6 tap zones
SUMMARIES = (".sum-why > summary", ".adm-fold > summary", ".vx-infos > summary", ".vx-notes > summary", ".po-fold > summary")


@check("AL6 every summary the phone version adds is >= 44 px tall (po-more: a 44 px tap zone), inside the phone media query")
def al6(c: Ctx):
    bad = []
    css = "\n".join(phone_blocks(c.css))
    for s in SUMMARIES:
        m = re.search(re.escape(s) + r"[^{]*\{([^}]*)\}", css)
        if not m or "min-height: 44px" not in m.group(1):
            bad.append(s)
    # 2026-12-18: the summary itself is 44 px (a ::before tap zone overlapping the formation link above it made the link untouchable)
    if not re.search(r"#po-list \.po-more > summary \{[^}]*min-height: 44px", css) or "#po-list .po-more > summary::before" in css:
        bad.append("po-more tap zone")
    wide = outside_phone(c.css)
    for sel in (".sum-why", ".adm-fold", ".vx-infos", ".vx-notes", ".po-fold", ".pb-more", ".carte-rc .cf-v"):   # h3.po-day, .po-row: every screen since 2026-12-18
        if re.search(re.escape(sel) + r"\b[^{}]*\{", wide):
            bad.append(("a phone rule outside the phone block", sel))
    return not bad, f"{len(bad)} problems {bad[:5]}"


# ------------------------------------------------------------------------------------------------------ AL7 mutants
def _mut(text: str, old: str, new: str) -> str:
    assert text.count(old) >= 1, old[:80]
    return text.replace(old, new, 1)


def mutants(c: Ctx):
    js, css, html = c.js, c.css, c.html
    yield "AL1", "tagline hidden everywhere", dict(css=css + "\n.brand span { display: none; }\n")
    yield "AL1", "tagline kept on a phone", dict(css=_mut(css, "  .brand span { display: none; }\n  .top { padding-block: 8px; }", "  .brand span { display: inline; }\n  .top { padding-block: 8px; }"))
    yield "AL1", "brand name dropped", dict(html=_mut(html, '<a class="brand" href="/">SupCompass <span>', '<a class="brand" href="/"><span>'))
    yield "AL2", "robustesse back in the fold", dict(js=_mut(js, "${jury}${app}`;", "${jury}${app}<p>Robustesse 2035</p>`;"))
    yield "AL2", "fold above the figures on a phone", dict(js=_mut(_mut(js, '${carteMore(f, ctx.reo, carteDetail(f, ctx) + carteSens(f, z, ctx))}', ""), '${carteFigures(f, ctx)}', '${carteMore(f, ctx.reo, carteDetail(f, ctx) + carteSens(f, z, ctx))}${carteFigures(f, ctx)}'))
    yield "AL2", "position folded again", dict(js=_mut(js, 'const pos = ctx.reo ? "" : cartePosLine(f, ctx);', 'const pos = "";'))
    yield "AL2", "the offers dropped from the fold", dict(js=_mut(js, "${jury}${app}`;", "${jury}`;"))
    yield "AL2", "position figure gone", dict(js=_mut(js, '"Admis sous votre moyenne" : "Admis avec votre mention ou moins"}${tous && pos.moyenne ? ", tous bacs" : ""}</span>', '"" : ""}</span>'))
    yield "AL2", "figures side by side again", dict(css=_mut(css, ".carte-rc .cfigs { grid-template-columns: minmax(0, 1fr); gap: 4px; }", ".carte-rc .cfigs { gap: 4px; }"))
    yield "AL3", "access sentence removed on a phone", dict(js=_mut(js, "<summary class=\"small\">Pas vos chances d’admission : que veulent dire ces deux chiffres ?</summary>${explain}</details>` : explain}", "` : explain}"))
    yield "AL3", "admits' share out of the summary", dict(js=_mut(js, '${a.pct_neobac != null ? ` ${pct(a.pct_neobac)} de nouveaux bacheliers` : ""}${autresBadge(a)}</summary>', "</summary>"))
    yield "AL3", "student's line folded", dict(js=_mut(js, '</h3>${head}${headV}${narrow() ? `<details class="more-card"><summary>Toutes les lignes du rapport de cette formation</summary>${all}</details>` : all}',
                                                     '</h3>${narrow() ? `<details class="more-card"><summary>Toutes les lignes du rapport de cette formation</summary>${head}${headV}${all}</details>` : head + headV + all}'))
    yield "AL3", "plans B 3+ dropped", dict(js=_mut(js, 'visee + table(d.alternatives) + reserve)', 'visee + table(d.alternatives.slice(0, 2)) + reserve)'))
    yield "AL3", "inline Plan B cut", dict(js=_mut(js, "body = !narrow() || opts.inline || (vu", "body = !narrow() || (vu"))
    yield "AL3", "call's fold never closed", dict(js=_mut(js, 'Comprendre l\'appel →</a></p>${narrow() ? "</details>" : ""}</div>`;', "Comprendre l'appel →</a></p></div>`;"))
    yield "AL3", "tabs scroll sideways", dict(css=_mut(css, ".tabs { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr));", ".tabs { display: flex;"))
    yield "AL4", "aucune sécurité folded", dict(js=_mut(js, 'L.messages.filter((m) => m.niveau === "warn" || m.code === "aucune_securite" || m.code === "filet_ouvert")', 'L.messages.filter((m) => m.niveau === "warn" || m.code === "filet_ouvert")'))
    yield "AL4", "warnings folded", dict(js=_mut(js, 'L.messages.filter((m) => m.niveau === "warn" || m.code === "aucune_securite" || m.code === "filet_ouvert")', 'L.messages.filter((m) => m.code === "aucune_securite" || m.code === "filet_ouvert")'))
    yield "AL4", "the net folded", dict(js=_mut(js, 'L.messages.filter((m) => m.niveau === "warn" || m.code === "aucune_securite" || m.code === "filet_ouvert")', 'L.messages.filter((m) => m.niveau === "warn" || m.code === "aucune_securite")'))
    yield "AL4", "a lone remark folded", dict(js=_mut(js, "if (!phone || info.length < 2) return", "if (!phone || info.length < 1) return"))
    yield "AL4", "folds on a wide screen", dict(js=_mut(js, "if (!phone || info.length < 2) return", "if (info.length < 2) return"))
    yield "AL4", "remarks miscounted", dict(js=_mut(js, "${fmt(info.length)} remarques sur votre liste", "${fmt(L.messages.length)} remarques sur votre liste"))
    yield "AL4", "a remark drawn twice", dict(js=_mut(js, "${info.map(one).join(\"\")}</details>`;", "${L.messages.map(one).join(\"\")}</details>`;"))
    yield "AL4", "position's sentence dropped on a phone", dict(js=_mut(js, "cartePosFigure(vxPos(v, avg), false, serie)", "cartePosFigure(vxPos(v, avg), phone, serie)"))
    yield "AL4", "places cell kept on a phone", dict(css=_mut(css, "table.stack.vx-table td.vx-places { display: none; }", ""))
    yield "AL4", "places doubled on a wide screen", dict(css=_mut(css, "\n.vx-pl { display: none; }\n", "\n"))
    yield "AL4", "pas des chances folded", dict(js=_mut(js, "<p class=\"muted small\">Parts d\\'admis des campagnes passées, pas des chances d\\'admission. Vérifiez chaque fiche Parcoursup.</p><details class=\"vx-notes\">",
                                                      "<details class=\"vx-notes\"><p class=\"muted small\">Parts d\\'admis des campagnes passées, pas des chances d\\'admission. Vérifiez chaque fiche Parcoursup.</p>"))
    yield "AL5", "source folded", dict(js=_mut(js, '<div class="small po-lieu">${lieu}<span class="muted po-src"> · ${src}</span></div>', '<div class="small po-lieu">${lieu}<details class="po-more">${src}</details></div>'))
    yield "AL5", "every formation folded", dict(js=_mut(js, "poOrdered(x, A, poUI), A), cut = phone ? 1 : 2,", "poOrdered(x, A, poUI), A), cut = phone ? 0 : 2,"))
    yield "AL5", "online sentence lost", dict(js=_mut(js, "Les sessions en ligne sont montrées quel que soit le lieu.</p>", "</p>"))
    yield "AL5", "no day heading", dict(js=_mut(js, 'const head = `<h3 class="po-day">${esc(poCap(g.w))} <span class="po-dn">', 'const head = `<span class="po-dn">'))
    yield "AL6", "a summary under 44 px", dict(css=_mut(css, ".vx-infos > summary, .vx-notes > summary { cursor: pointer; min-height: 44px;", ".vx-infos > summary, .vx-notes > summary { cursor: pointer;"))
    yield "AL6", "po-more without a tap zone", dict(css=_mut(css, "#po-list .po-more > summary { display: flex; align-items: center; min-height: 44px;", "#po-list .po-more > summary { display: flex; align-items: center;"))
    yield "AL6", "phone rule leaks to wide", dict(css=css + "\n.po-fold > summary { font-weight: 700; }\n")


@check("AL7 mutation test: every seeded bug is caught by the check it targets")
def al7(c: Ctx):
    missed, n = [], 0
    for target, name, kw in mutants(c):
        n += 1
        m = Ctx(c.db, False, False, js=kw.get("js", c.js), css=kw.get("css", c.css), html=kw.get("html", c.html))
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(m)
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


# ------------------------------------------------------------------------------------------------------ AL8 browser
BUDGET = {"card": 0.95, "fiche": 8.5, "fiche_campagne": 2.3, "fiche_planb": 1.8, "voeux": 10.5, "voeux_jpo": 3.5, "voeux_aide": 4.9}   # measured 2026-12-04: cards 0.65-0.75, fiche 7.2, Mes vœux 10.9 (6 vœux)
# 2026-12-13 (option A, owner: the admits' position as a second bubble beside the profile's figure): cards 0.78-0.92 with an average
# (the fiche's source line and the « estimation » label); a card still fits one phone screen (lot 1, PR 11), hence 0.95
# 2026-12-06 (sprint A4): Mes vœux 11.45 = 11.19 + 0.26 for « D'où viennent ces chiffres ? » (#trust, owner); the open days card
# moves with the date (1.8 screens that day): 11.5 left no room, CI measured 11.52.
# 2026-12-08: the open days card is measured APART: it is five dates (PR 16 rule) with each establishment's own remark printed
# whole (Codex), so its height follows the day's data (1.8 screens on 12-04, 2.79 on 12-08, the page then 12.6). « voeux » is the
# page WITHOUT that card (9.8 that day), « voeux_jpo » the card alone: a fold lost elsewhere still fails, the data's length does not.
# 2026-12-20: the « Campagne suivante » card (owner, 2026-12-19: open, under the official card) appears when the day's live reports
# give the formation its next-campaign report (1.28 screens on the sampled fiche, the page 9.9): measured APART the same way,
# « fiche » = the page without it, « fiche_campagne » = the card alone.
# 2026-12-21 (rule 6): « Campagne 2026 · fiche Parcoursup » joins it (about 0.35 screen on a phone, folded): both next-campaign
# cards are measured together, budget 2.3.
# 2026-12-23: the plans B are measured APART too. On the 2026 rates the sample formation went from 80 % to 24.7 % for this profile: no
# longer a sécurité, it now unfolds two plans B (1.62 screen, was 0.4). The rest of the page measures 8.27: its budget goes down from 9 to 8.5.
# 2026-12-24: a solid sécurité starts at 80 % (owner): the sample list no longer holds one, so the page shows what it always showed to such
# a list, the alert (0.52) and « Compléter ma liste » (4.23 screens, four filières). Both are measured APART (« voeux_aide », 4.75), and the
# rest of the page keeps its budget of 10.5 (9.96 measured).
BROWSER = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const [base, ids, prof, fcode] = process.argv.slice(2);
  const browser = await chromium.launch(); const errs = []; const out = {};
  const ctx = await browser.newContext({ ...devices['Pixel 5'] });
  await ctx.route('**/tile.openstreetmap.org/**', (r) => r.abort());
  await ctx.addInitScript(([i, p]) => { localStorage.setItem('voeux', i); localStorage.setItem('profile', p); }, [ids, prof]);
  const page = await ctx.newPage(); page.on('pageerror', (e) => errs.push(String(e)));
  const H = () => page.evaluate(() => ({ s: document.documentElement.scrollHeight / innerHeight, h: document.documentElement.scrollWidth > document.documentElement.clientWidth }));
  // the header
  await page.goto(base + '/#/glossaire'); await page.waitForSelector('#view h1', { timeout: 60000 });
  out.tagline = await page.$eval('.brand span', (s) => getComputedStyle(s).display);
  // the search card
  await page.goto(base + '/#/s/BTS'); await page.waitForSelector('.carte-rc .cprofil', { timeout: 120000 });
  await page.waitForFunction(() => document.querySelector('.carte-rc .cc-more') || document.querySelectorAll('.carte-rc').length > 3, null, { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(4000);
  // owner, 2026-12-13 (option A): the profile's figure and the admits' position side by side (.cprofil), never in the fold (carteMore)
  out.cards = await page.$$eval('.carte-rc', (cs) => cs.filter((c) => c.querySelector('.cprofil')).slice(0, 5).map((c) => {
    const f = c.querySelector('.cprofil'), m = c.querySelector('.cc-more');
    return { h: +(c.getBoundingClientRect().height / innerHeight).toFixed(2), figsFirst: !m || !!(f.compareDocumentPosition(m) & Node.DOCUMENT_POSITION_FOLLOWING),
      noRob: !/robustesse/i.test(c.textContent), // shorter cards (owner, 2026-12-27): « Détail » says whose admits the figure counts; the figure itself stays outside the fold
      pos: /Admis (avec votre mention ou moins|sous votre moyenne)/.test(f.textContent) && !!f.querySelector('.cpos-v') && !(m && m.querySelector('.cpos-v')) }; }));
  out.search = await H();
  // owner, 2026-12-13 (option A): the card's two bubbles sit side by side, their notes in one small type; L'essentiel's second
  // bubble prints the SAME admits' share as the search card for the same formation and profile (one figure on every page)
  // the admits' share fills in after the zones and figures arrive (a cold CI server is slower than the fixed wait above)
  await page.waitForFunction(() => [...document.querySelectorAll('.carte-rc')].some((x) => x.querySelector('.cduo .cpos-v') && !/…/.test(x.textContent)), null, { timeout: 60000 }).catch(() => {});
  out.duo = await page.evaluate(() => { const c = [...document.querySelectorAll('.carte-rc')].find((x) => x.querySelector('.cduo .cpos-v') && !/…/.test(x.textContent));
    if (!c) return null; const [a, b] = c.querySelectorAll('.cduo > .cprof, .cduo > .cpos'); const fs = (e) => e ? getComputedStyle(e).fontSize : null;
    const v = c.querySelector('.cpos-v').cloneNode(true); v.querySelectorAll('.muted, .estim, .estim-tag, .sr-only').forEach((x) => x.remove());
    return { code: c.dataset.pick, row: Math.abs(a.getBoundingClientRect().top - b.getBoundingClientRect().top) < 3,
      notes: [fs(c.querySelector('.cprof-src')), fs(c.querySelector('.cof-petit')), fs(c.querySelector('.cpos-v .muted'))].filter(Boolean),
      big: fs(c.querySelector('.cf-big')), pos: v.textContent.replace(/\s+/g, ' ').trim() }; });
  if (out.duo && out.duo.code) {
    await page.goto(base + '/#/f/' + out.duo.code); await page.waitForSelector('.summary', { timeout: 90000 });
    await page.waitForFunction(() => { const e = document.querySelector('#sum-pos .sum-value'); return e && !/…/.test(e.textContent); }, null, { timeout: 90000 }).catch(() => {});
    out.duo.fiche = await page.evaluate(() => { const e = document.querySelector('#sum-pos .sum-value'), p = document.querySelector('.sum-duo .sum-profil');
      return { pos: e ? e.textContent.replace(/\s+/g, ' ').trim() : null, row: !!(e && p) && Math.abs(p.getBoundingClientRect().top - e.closest('.sum-part').getBoundingClientRect().top) < 3,
        off: !!(p && /Taux d'accès officiel/.test(p.textContent)) }; });
  }
  // the formation page
  await page.goto(base + '/#/f/' + fcode); await page.waitForSelector('.tabs', { timeout: 90000 }); await page.waitForTimeout(4000);
  await page.evaluate(() => window.scrollTo(0, 0));
  out.fiche = await H();
  out.fiche.campagne = await page.evaluate(() => [...document.querySelectorAll('.card.campagne')].reduce((t, c) => t + c.getBoundingClientRect().height / innerHeight, 0));
  out.fiche.planb = await page.evaluate(() => { const e = document.querySelector('#planb'); return e ? e.getBoundingClientRect().height / innerHeight : 0; });
  out.tabs = await page.$eval('.tabs', (t) => { const ys = new Set([...t.querySelectorAll('button')].map((b) => Math.round(b.getBoundingClientRect().top)));
    return { rows: ys.size, minH: Math.min(...[...t.querySelectorAll('button')].map((b) => b.getBoundingClientRect().height)), over: t.scrollWidth > t.clientWidth + 1 }; });
  out.sumWhy = await page.$$eval('details.sum-why', (d) => d.map((x) => x.open));
  // Mes vœux
  await page.goto(base + '/#/voeux'); await page.waitForSelector('.vx-read', { timeout: 120000 }); await page.waitForTimeout(5000);
  await page.evaluate(() => window.scrollTo(0, 0));
  out.voeux = await H();
  out.voeux.jpo = await page.evaluate(() => { const s = document.getElementById('vx-jpo'); return s ? s.getBoundingClientRect().height / innerHeight : 0; });
  out.voeux.aide = await page.evaluate(() => [...document.querySelectorAll('#vx-completer, .vx-alert')].reduce((n, e) => n + e.getBoundingClientRect().height / innerHeight, 0));
  out.vx = await page.evaluate(() => ({ alertFolded: [...document.querySelectorAll('.vx-alert, .vx-read .warn')].some((a) => a.closest('details:not([open])')),
    tiles: [...document.querySelectorAll('.vx-read .sum-tile')].filter((t) => !t.closest('details')).length,
    places: [...document.querySelectorAll('.vx-table td.vx-places')].every((t) => getComputedStyle(t).display === 'none'),
    pl: [...document.querySelectorAll('.vx-table .vx-pl')].some((t) => getComputedStyle(t).display !== 'none') }));
  // open days
  await page.goto(base + '/#/portes-ouvertes'); await page.waitForSelector('#po-list', { timeout: 90000 }); await page.waitForTimeout(4000);
  out.portes = await H();
  out.po = await page.evaluate(() => ({ fold: !!document.querySelector('details.po-fold:not([open])'), rows: document.querySelectorAll('#po-list .po-row').length,
    // the rows of a folded group (long ranges, passed dates: 2026-12-18) are hidden with their group, never their source alone
    srcHidden: [...document.querySelectorAll('#po-list .po-row .po-src')].filter((d) => !d.closest('details.po-group:not([open])'))
      .some((d) => d.closest('details.po-more') || d.getBoundingClientRect().height === 0) }));
  // a wide screen: none of the phone folds
  const wide = await browser.newContext({ viewport: { width: 1500, height: 900 } });
  await wide.route('**/tile.openstreetmap.org/**', (r) => r.abort());
  await wide.addInitScript(([i, p]) => { localStorage.setItem('voeux', i); localStorage.setItem('profile', p); }, [ids, prof]);
  const w = await wide.newPage(); w.on('pageerror', (e) => errs.push('wide ' + String(e)));
  out.wide = {};
  await w.goto(base + '/#/f/' + fcode); await w.waitForSelector('.tabs', { timeout: 90000 }); await w.waitForTimeout(3000);
  out.wide.fiche = await w.evaluate(() => document.querySelectorAll('details.sum-why, details.adm-fold').length);
  out.wide.tagline = await w.$eval('.brand span', (s) => getComputedStyle(s).display);
  await w.goto(base + '/#/voeux'); await w.waitForSelector('.vx-read', { timeout: 120000 }); await w.waitForTimeout(3000);
  out.wide.voeux = await w.evaluate(() => document.querySelectorAll('details.vx-notes, details.vx-infos').length + [...document.querySelectorAll('.vx-pl')].filter((t) => getComputedStyle(t).display !== 'none').length);
  await w.goto(base + '/#/portes-ouvertes'); await w.waitForSelector('#po-list', { timeout: 90000 }); await w.waitForTimeout(3000);
  out.wide.portes = await w.evaluate(() => document.querySelectorAll('details.po-fold').length);   // 2026-12-18: day headings and cards on every screen
  out.errs = errs; console.log(JSON.stringify(out)); await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def sample(db: Path) -> tuple[list[str], str]:
    con = duckdb.connect(str(db), read_only=True)
    try:
        latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        ids = [x for (x,) in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND taux_acces_ens IS NOT NULL
            AND acc_tot >= 20 ORDER BY hash(cod_aff_form), cod_aff_form LIMIT 6""", [latest]).fetchall()]
        return ids, ids[0]
    finally:
        con.close()


@check("AL8 phone (--browser): tagline hidden, card <= 0.95 screen with its figures first, fiche <= 8.5 screens + its next-campaign cards <= 2.3 + its plans B <= 1.8, Mes vœux <= 10.5 + its open days card <= 3.5 + its alert and « Compléter » <= 4.9; wide unchanged")
def al8(c: Ctx):
    node_ = shutil.which("node")
    if not c.browser or not node_:
        return True, "skipped (no --browser)"
    ids, fcode = sample(c.db)
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    env = {**os.environ, "SUPTRACKER_DB": str(c.db)}
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                           cwd=str(ROOT), env=env)
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        prof = {"statut": "terminale", "serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab", "moyenne": 13.8, "academie": "Lyon"}
        tmp = Path(__file__).with_name(f".al8_{port}.js")
        tmp.write_text(BROWSER)
        try:
            r = subprocess.run([node_, str(tmp), f"http://127.0.0.1:{port}", json.dumps(ids), json.dumps(prof), fcode],
                               capture_output=True, text=True, timeout=600, cwd=str(ROOT))
        finally:
            tmp.unlink(missing_ok=True)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-400:]
    m = json.loads(r.stdout.strip().splitlines()[-1])
    bad = []
    if m["tagline"] != "none" or m["wide"]["tagline"] == "none":
        bad.append(("tagline", m["tagline"], m["wide"]["tagline"]))
    if not m["cards"] or any(not (k["figsFirst"] and k["noRob"] and k["pos"]) for k in m["cards"]) \
            or max(k["h"] for k in m["cards"]) > BUDGET["card"]:
        bad.append(("cards", m["cards"]))
    d = m.get("duo")
    if not d or not d["row"] or len(set(d["notes"])) != 1 or not d["fiche"] or not d["fiche"]["row"] or not d["fiche"]["off"] \
            or (d["fiche"]["pos"] or "").replace("\xa0", " ") != d["pos"].replace("\xa0", " "):
        bad.append(("two bubbles: side by side, one small type, the same admits' share on the card and in L'essentiel", d))
    if m["fiche"]["s"] - m["fiche"]["campagne"] - m["fiche"]["planb"] > BUDGET["fiche"] or m["fiche"]["planb"] > BUDGET["fiche_planb"] or m["fiche"]["campagne"] > BUDGET["fiche_campagne"] or m["tabs"]["rows"] > 2 or m["tabs"]["minH"] < 44 or m["tabs"]["over"] or any(m["sumWhy"]):
        bad.append(("fiche", m["fiche"], m["tabs"], m["sumWhy"]))
    vx = m["vx"]
    if m["voeux"]["s"] - m["voeux"]["jpo"] - m["voeux"]["aide"] > BUDGET["voeux"] or m["voeux"]["aide"] > BUDGET["voeux_aide"] or m["voeux"]["jpo"] > BUDGET["voeux_jpo"] or vx["alertFolded"] or vx["tiles"] < 3 or not vx["places"] or not vx["pl"]:
        bad.append(("voeux", m["voeux"], vx))
    if not m["po"]["fold"] or m["po"]["srcHidden"]:
        bad.append(("portes", m["po"]))
    if m["wide"]["fiche"] or m["wide"]["voeux"] or m["wide"]["portes"]:
        bad.append(("wide", m["wide"]))
    if m["errs"] or any(m[k]["h"] for k in ("search", "fiche", "voeux", "portes")):
        bad.append(("errors / sideways scroll", m["errs"][:2]))
    return not bad, (f"{len(bad)} problems {bad[:3]}; card max {max((k['h'] for k in m['cards']), default=None)} screen, fiche "
                     f"{m['fiche']['s']:.1f} (next campaign card {m['fiche']['campagne']:.1f}, plans B {m['fiche']['planb']:.2f}), Mes vœux {m['voeux']['s']:.1f} (open days card {m['voeux']['jpo']:.1f}, alert and « Compléter » {m['voeux']['aide']:.2f}), portes {m['portes']['s']:.1f} screens ({m['po']['rows']} lines)")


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
