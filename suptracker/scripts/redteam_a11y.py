"""Red team of sprint R8 (owner, 2026-11-12): accessibility, WCAG 2.1 AA.

    python scripts/redteam_a11y.py [--db data/suptracker.duckdb] [--real] [--browser]

  A1 the shell: French page, a skip link first, <main> focusable and never a live region (it would read whole pages aloud), one
     polite status line, a search landmark, every menu a named navigation landmark
  A2 the page code: the tooltip's text is its accessible name and Escape hides it; after a navigation the tab title names the page
     (its h1), the status line says it and the focus moves to the heading (never on the first load); every scrolling table is a
     focusable region with its own name; the lycée list is named; an unreadable average is marked invalid, then valid again;
     no empty table header
  A3 contrast (WCAG formulas, light and dark tokens): text >= 4.5:1 on the page and the cards, links (accent) >= 4.5:1, form
     fields' edges and the focus ring >= 3:1, zone marks >= 3:1 (1.4.3, 1.4.11)
  A4 browser (--browser / --real): every page on a phone and a wide screen, light and dark: axe-core (WCAG 2.2 A/AA + best
     practices, when axe-core is installed) finds nothing; one h1 per page; each title "<h1> — SupCompass" (a server page keeps the
     server's); no horizontal scroll at 320 px (1.4.10), nor with a reader's own spacing of the text (1.4.12); what has the keyboard
     focus on a phone is outlined and never wholly under a fixed bar (2.4.7, 2.4.11); the skip link is the first Tab stop and moves the focus to the page; a link click moves the focus to the new
     page's heading; the "Comprendre" menu opens with the keyboard and Escape closes it back on its button; Escape hides a tooltip
  A5 mutation test of A1-A3 (mutants built in memory)
  A7 browser: what axe is asked, on a crafted page: a 16 px button is found, the map's marks alone are left out, three seeded bugs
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
import os as _os_nf, sys as _sys_nf  # noqa: E401,E402  lot 1, PR 9: Node programs through a file (nodefile.py)
_sys_nf.path.insert(0, _os_nf.path.dirname(_os_nf.path.abspath(__file__)))
import nodefile  # noqa: E402
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "suptracker" / "static"
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False, browser: bool = False):
        self.db, self.real, self.browser = db, real, browser
        self.html = (STATIC / "index.html").read_text()
        self.js = (STATIC / "app.js").read_text()
        self.css = (STATIC / "style.css").read_text()
        self.readme = (ROOT / "README.md").read_text() if (ROOT / "README.md").exists() else ""
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""


def top(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(", js, re.M)
    if not m:
        raise KeyError(name)
    return js[m.start(): js.find("\n}", m.start()) + 2]


# ------------------------------------------------------------------ A1 the shell
def shell_ok(html: str) -> tuple[bool, str]:
    bad = []
    if '<html lang="fr">' not in html:
        bad.append("the page language")
    body = html[html.index("<body>"):]
    first = re.search(r"<(a|button|input|select|textarea)\b[^>]*>", body)
    if not first or 'class="skip"' not in first.group(0) or 'href="#view"' not in first.group(0):
        bad.append(("the skip link is not the first focusable element", first and first.group(0)[:60]))
    main = re.search(r"<main\b[^>]*>", html)
    if not main or 'id="view"' not in main.group(0) or 'tabindex="-1"' not in main.group(0) or "aria-live" in main.group(0):
        bad.append(("<main>: focusable, never a live region", main and main.group(0)))
    st = re.search(r'<div id="sr-status"[^>]*>', html)
    if not st or 'role="status"' not in st.group(0) or 'aria-live="polite"' not in st.group(0) or 'class="sr-only"' not in st.group(0):
        bad.append("the status line")
    # owner, 2026-11-15: no search bar in the shell; the search landmark is the search page's own form (A2)
    if re.search(r'<form\b[^>]*role="search"', html):
        bad.append("a search bar back in the shell")
    for nav in re.findall(r"<nav\b[^>]*>", html):
        if "aria-label=" not in nav:
            bad.append(("an unnamed navigation", nav))
    if not re.search(r'<nav id="more-menu"[^>]*aria-label="[^"]+"', html):
        bad.append("the 'Plus' menu is not a named navigation")
    if html.count('aria-live="polite"') != 1:
        bad.append(("live regions in the shell", html.count('aria-live="polite"')))
    return not bad, f"problems {bad[:4]}"


@check("A1 the shell: French, a skip link first, <main> focusable and no live region, a status line, search and menu landmarks")
def a1(c: Ctx):
    return shell_ok(c.html)


# ------------------------------------------------------------------ A2 the page code
FOCUS_JS = r"""
// what holds the focus once a11yAfterRoute has run: a field of the new page the student already opened keeps it (sprint 5, PR 5.2)
const el = (nom, tag, dans) => ({ nom, dans, dataset: {}, textContent: nom, hasAttribute: () => true, setAttribute() {}, focus() { document.activeElement = this; },
  matches: (s) => s.split(",").map((x) => x.trim()).includes(tag) });
const fraisFill = () => {}, pathRoute = () => null, location = { pathname: "/", hash: "" }, HOME_TITLE = ""; let a11yFirst = false, routeBackTo = null, routeBackI = null, routeDe = null; const tipRetour = () => null;
const listeArrive = () => false, listePerdue = () => {};      // no list was changed at the keyboard (redteam_focus_listes.py plays those)
const titre = el("titre", "h1", true), arrivee = el("arrivee", "section", true); let vers = false;
const $view = { querySelector: (s) => s === "h1" ? titre : s === "[data-arrivee]" ? (vers ? arrivee : null) : null, contains: (x) => x.dans };
const document = { title: "", getElementById: () => null, activeElement: null };
AFTER
const out = [];
for (const [act, v] of [[el("champ", "input", true), false], [el("liste", "select", true), false], [el("texte", "textarea", true), false], [el("bouton", "button", true), false],
                        [el("ailleurs", "input", false), false], [null, false], [el("champ", "input", true), true]]) {
  document.activeElement = act; vers = v; a11yAfterRoute(); out.push(document.activeElement.nom);
}
console.log(JSON.stringify(out));
"""


def focus_ko(after: str) -> list:
    if not shutil.which("node"):
        return []
    r = nodefile.run(["node", "-e", FOCUS_JS.replace("AFTER", after)], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout) if not r.returncode else r.stderr[-300:]
    # a button is the link that led here, or nothing the student types in: the heading takes over; a named section always does
    return [] if got == ["champ", "liste", "texte", "titre", "titre", "titre", "arrivee"] else [got]


def code_ok(js: str) -> tuple[bool, str]:
    bad = []
    if not re.search(r'<form id="cs-form"[^>]*role="search" aria-label="[^"]+"', js):
        bad.append("the search page's form is not a named search landmark")
    tip = re.search(r"const tip = \(key\) => \{.*?\n\};", js, re.S)
    if not tip or 'aria-label="i : explication" aria-description="Méthodologie : ${esc(t)}"' not in tip.group(0):
        bad.append("the tooltip has no short name, or its text is not its description")
    if 'if (e.key === "Escape") document.querySelectorAll(".tip:hover, .tip:focus").forEach((t) => t.classList.add("tip-off"));' not in js:
        bad.append("Escape does not hide a tooltip")
    route = top(js, "route")
    # A4: the catch passes the route (« Page introuvable »); only the introuvable mark and the 404 sentence's reset sit between; the place on the screen is kept after
    if not re.search(r"try \{\n\s+await routeView\(a, b, c\);\n\s+\} catch \(e\) \{\n\s+if \(seq === routeSeq\) showError\(e, a\);\n\s+\}\n(?:\s+//[^\n]*\n)?\s+if \(seq === routeSeq && \$view\.dataset\.rendered === \"introuvable\"\) \{ setTrust\(\"\"\); markTab\(\"\"\); \}\n\s+nfServer = \"\";\n\s+if \(seq === routeSeq\) a11yAfterRoute\(\);\n\s+if \(seq === routeSeq\) \{ charge = null; placeSuit\(\); \}\n\}", route):
        bad.append("the page is not announced after every navigation (errors included), or a page left early still takes the focus")
    if "const seq = ++routeSeq," not in route or not re.search(r"(?m)^let routeSeq = 0;$", js):
        bad.append("a navigation gets no number of its own")
    # a page is never without its heading while its first answer loads (~3-4 s on a cold server): the search page and the
    # formation page write their h1 (and name the tab) BEFORE their first request; the server's summary is kept
    for name, first in (("viewCarte", 'await api("/api/carte")'), ("viewFormation", "await api(`/api/formation/")):
        body = top(js, name)
        head = body[: body.find(first)] if first in body else ""
        # the heading is WRITTEN (an unconditional statement, or the search page's own « not yet drawn » guard) before the request
        if not re.search(r'(?m)^\s*(?:if \(\$view\.dataset\.rendered !== "carte"\) )?\$view\.innerHTML = `[^`]*<h1>', head) \
                or "document.title = " not in head:
            bad.append((name, "no heading or tab title before the first request"))
    vf = top(js, "viewFormation")
    if 'if (!refresh && !listeVers.part && !$view.querySelector("[data-seo]"))' not in vf:
        bad.append("the formation page's loading heading would replace the server's summary or a fiche being refreshed")
    # Codex (PR #88): « Comparer » / « Ajouter à mes vœux » refresh the fiche IN PLACE: it stays on screen, a failure is said above it
    if "viewFormation(cod, session, true).catch(" not in vf or re.search(r"\bviewFormation\(cod, session\)", vf):
        bad.append("an in-place refresh blanks the fiche or loses its failure")
    after = top(js, "a11yAfterRoute")
    for need, why in (('$view.querySelector("h1")', "the heading"),
                      ("document.title = name ? `${name} — SupCompass`", "the tab title from the heading"),
                      ("if (a11yFirst) { a11yFirst = false; return; }", "no focus move on the first load"),
                      ('st.textContent = name ? `Page : ${name}`', "the status line"),
                      ("target.focus({ preventScroll: true });", "the focus to the heading")):
        if need not in after:
            bad.append(("a11yAfterRoute", why))
    if after.index("document.title") > after.index("if (a11yFirst)"):
        bad.append("the first page gets no title")
    bad += [("focus after a navigation", x) for x in focus_ko(after)]
    regions = top(js, "a11yScrollRegions")
    for need in ('el.setAttribute("tabindex", "0");', 'el.setAttribute("role", "region");', "while (root.querySelector(",
                 'el.setAttribute("aria-label", name);'):
        if need not in regions:
            bad.append(("scrolling tables", need[:40]))
    if "new MutationObserver(() => a11yScrollRegions($view)).observe($view, { childList: true, subtree: true });" not in js:
        bad.append("tables drawn later are not made reachable")
    if 'role="listbox" aria-label="Lycées trouvés"' not in js:
        bad.append("the lycée list has no name")
    if js.count('el.setAttribute("aria-invalid", "true");') < 2 or 'el.removeAttribute("aria-invalid")' not in js:
        bad.append("the average's error, or a list left empty (PR 5.1), is not tied to its field")
    if "<th></th>" in js:
        bad.append("an empty table header")
    if 'document.querySelector(".skip")?.addEventListener("click", (e) => { e.preventDefault(); $view.focus(); });' not in js:
        bad.append("the skip link would be read as a route")
    return not bad, f"problems {bad[:4]}"


@check("A2 the page code: tooltip text named and dismissible, title + status + focus after each navigation, reachable tables, named fields")
def a2(c: Ctx):
    return code_ok(c.js)


# ------------------------------------------------------------------ A3 contrast
def _lum(h: str) -> float:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(x * 2 for x in h)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda x: x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a: str, b: str) -> float:
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def tokens(css: str) -> list[dict]:
    """The light tokens (bare :root) and each dark block, every one completed by the light values it does not redefine."""
    blocks = []
    light = {}
    for m in re.finditer(r"(?m)^:root\s*\{(.*?)\n\}", css, re.S):      # every bare :root block (fonts, then colours)
        light.update(dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{3,6})\b", m.group(1))))
    blocks.append(("clair", light))
    for m in re.finditer(r"(?:prefers-color-scheme: dark\)\s*\{\s*:root[^{]*\{|:root\[data-theme=\"dark\"\]\s*\{)(.*?)\}", css, re.S):
        d = dict(light)
        d.update(dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{3,6})\b", m.group(1))))
        blocks.append(("sombre", d))
    return blocks


PAIRS = (("ink", ("surface", "bg"), 4.5, "text"), ("muted", ("surface", "bg"), 4.5, "secondary text"),
         ("accent", ("surface", "bg"), 4.5, "links and the focus ring"), ("line-input", ("surface", "bg"), 3.0, "form fields' edges"),
         ("zone-securite", ("surface",), 3.0, "zone mark"), ("zone-cible", ("surface",), 3.0, "zone mark"),
         ("zone-ambitieux", ("surface",), 3.0, "zone mark"), ("zone-ouvert", ("surface",), 3.0, "zone mark"))


# Faded rules that hold no text a student reads (a chart band, a bar, a disabled control: WCAG 1.4.3 exempts them).
OPACITY_NO_TEXT = (".evo-band", ".ci ", '[aria-disabled="true"]')


def _blend(fg: str, bg: str, a: float) -> str:
    f = [int(fg.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    g = [int(bg.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(a * x + (1 - a) * y):02x}" for x, y in zip(f, g))


def faded_ok(css: str, blocks: list) -> list:
    """Every `opacity:` rule over text keeps the grey text (--muted) >= 4.5:1 on --surface and --bg, light and dark
    (18 Dec 2026: past calendar steps at .7 put it at 4.03 once the map's date had passed)."""
    bad = []
    for sel, op in re.findall(r"(?m)^([^{}\n]+?)\s*\{[^}]*?(?<![-\w])opacity:\s*([0-9.]+)", css):
        if any(k in sel + " " for k in OPACITY_NO_TEXT):
            continue
        for name, t in blocks:
            for bg in ("surface", "bg"):
                if "muted" in t and bg in t:
                    r = ratio(_blend(_hex6(t["muted"]), _hex6(t[bg]), float(op)), _hex6(t[bg]))
                    if r < 4.5:
                        bad.append(("faded text", sel.strip(), op, name, bg, round(r, 2)))
    return bad


def _hex6(h: str) -> str:
    h = h.lstrip("#")
    return "#" + ("".join(c * 2 for c in h) if len(h) == 3 else h)


def contrast_ok(css: str) -> tuple[bool, str]:
    bad, n = [], 0
    blocks = tokens(css)
    bad += faded_ok(css, blocks)
    if len(blocks) < 3:
        bad.append(("the dark blocks", len(blocks)))
    for name, t in blocks:
        for fg, bgs, need, why in PAIRS:
            if fg not in t:
                bad.append((name, "missing token", fg))
                continue
            for bg in bgs:
                n += 1
                r = ratio(t[fg], t[bg])
                if r < need:
                    bad.append((name, why, fg, bg, round(r, 2), need))
    if not re.search(r"(?m)^:focus-visible\s*\{\s*outline:\s*3px solid var\(--accent\)", css):   # the global rule
        bad.append("no visible focus ring")
    if 'input:not([type="checkbox"]):not([type="radio"]):not([type="range"]), select, textarea { border-color: var(--line-input); }' not in css:
        bad.append("form fields do not use the stronger edge")
    if ".sr-only {" not in css or ".skip:focus {" not in css or ".tip.tip-off::after { display: none; }" not in css:
        bad.append("helper styles (sr-only, skip, tooltip off)")
    if "prefers-reduced-motion" not in css:
        bad.append("reduced motion")
    return not bad, f"{n} pairs over {len(blocks)} palettes; problems {bad[:4]}"


@check("A3 contrast: text and links >= 4.5:1, field edges, focus ring and zone marks >= 3:1, light and dark (WCAG formulas)")
def a3(c: Ctx):
    return contrast_ok(c.css)


# ------------------------------------------------------------------ A4 browser
def axe_path() -> str | None:
    cands = [os.environ.get("AXE_CORE_JS", "")]
    try:
        root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, timeout=30).stdout.strip()
        cands.append(os.path.join(root, "axe-core", "axe.min.js"))
    except Exception:  # noqa: BLE001
        pass
    cands.append(str(ROOT / "node_modules" / "axe-core" / "axe.min.js"))
    return next((p for p in cands if p and os.path.exists(p)), None)


# what is asked of axe-core, in A4 and in A7
AXE_REGLES = r"""const regles = async (hors) => (await axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"] },
  resultTypes: ["violations"] })).violations.map((x) => [x.id, x.nodes.filter((n) => x.id !== "target-size" || !document.querySelector(n.target[0]).matches(hors))])
  .filter(([, ns]) => ns.length).map(([id, ns]) => id + ":" + ns.length + " " + ns[0].target[0]);"""
# what has the focus, read after each Tab: null (nothing), "" (seen and outlined), else what is wrong. A shadow is not an outline: the site's buttons,
# tabs and cards always carry one
REGARD = r"""const regard = () => {
  const e = document.activeElement; if (!e || e === document.body || e.matches(".leaflet-container *")) return null;
  const c = e.getBoundingClientRect(), x0 = Math.max(0, c.left), x1 = Math.min(innerWidth, c.right), y0 = Math.max(0, c.top), y1 = Math.min(innerHeight, c.bottom);
  const vu = [[.5, .5], [.1, .2], [.9, .8], [.1, .8], [.9, .2]].some(([a, z]) => { const t = document.elementFromPoint(x0 + (x1 - x0) * a, y0 + (y1 - y0) * z);
    return t && (e.contains(t) || (t.contains(e) && !t.matches(".top, .tabbar")) || [...(e.labels || [])].some((l) => l.contains(t))); });
  const trait = [e, e.closest("label") || e.parentElement].some((n) => { const s = getComputedStyle(n); return s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0; });
  return vu && trait ? "" : `${e.tagName}.${e.className} « ${e.textContent.trim().slice(0, 30)} » ${vu ? "no outline" : "hidden, y " + Math.round(c.top)}`; };"""

BROWSER = r"""
const { chromium } = require('playwright'); const fs = require('fs');
const base = process.argv[2], cod = process.argv[3], axePath = process.argv[4];
const AXE = axePath ? fs.readFileSync(axePath, 'utf8') : null;
const PAGES = ["#/", "#/s/bts%20informatique", "#/f/" + cod, "#/parcours", "#/profil", "#/voeux", "#/guide", "#/carte", "#/metiers",
  "#/compare", "#/chiffres", "#/comprendre", "#/selectivite", "#/observatoire", "#/specialites", "#/qualite", "#/glossaire", "#/calendrier", "#/accompagner",
  "#/premiere", "#/reorientation", "#/liste/" + cod, "#/evolution/" + cod, "#/metiers-apres", "#/metiers-apres/licence-droit",
  "#/interets", "#/portes-ouvertes", "#/une-page", "#/projet", "#/apres-juin", "#/transfert",
  "/formation/" + cod, "/metier/MET.561", "/diplomes", "/lps", "/kit", "/aide"];                          // sprint 10: the server's own pages, with their own title
const ici = (h) => base + (h.startsWith("/") ? h : "/" + h);
AXE_REGLES
REGARD
// target-size (WCAG 2.5.8, 24 px) leaves out the map's marks and nothing else: the place of a mark is its meaning, and the list beside the
// map opens the same formations (the two exceptions the rule itself gives). Spread apart, they would show a wrong place
const HORS_TAILLE = ".leaflet-marker-pane .carte-pin";
(async () => {
  const b = await chromium.launch(); const o = { axe: [], h1: [], title: [], reflow: [], errs: [], focus: [], tabs: {} };
  for (const [mode, vp, scheme] of [["phone-light", { width: 390, height: 844 }, "light"], ["wide-dark", { width: 1280, height: 900 }, "dark"]]) {
    // the site's CSP refuses inline scripts (sprint Q2): only this test browser lets axe-core in (bypassCSP), the site is unchanged
    const ctx = await b.newContext({ viewport: vp, colorScheme: scheme, bypassCSP: !!AXE });
    await ctx.addInitScript((c) => { localStorage.setItem("profile", JSON.stringify({ serie: "bg", spe1: "MATHS", spe2: "SES", mention: "ab", moyenne: 12.6, statut: "terminale", academie: "Paris" })); localStorage.setItem("voeux", JSON.stringify([c])); }, cod);
    const p = await ctx.newPage(); p.on("pageerror", (e) => o.errs.push(e.message));
    for (const h of PAGES) {
      await p.goto(ici(h)); await p.reload();
      // the page's own heading first (a slow CI runner can take more than the fixed pause to boot and route: PR 287/288's
      // phone-light #/f/ read 0 h1), then the same settle pause as before; a page that never writes its h1 still fails below
      await p.waitForSelector("#view h1", { timeout: 30000 }).catch(() => {});
      // the home's own heading can still be there while a slow page loads its data: wait for the tab's name, a page never named fails below
      if (/^#\/./.test(h)) await p.waitForFunction(() => { const x = document.querySelector("#view h1"); return x && document.title.startsWith((x.dataset.title || x.textContent).replace(/\s+/g, " ").trim()); }, null, { timeout: 20000 }).catch(() => {});
      await p.waitForTimeout(h.startsWith("#/carte") ? 4500 : 2500);
      await p.evaluate(() => document.querySelectorAll("details").forEach((d) => (d.open = true)));
      const r = await p.evaluate(() => ({ h1: [...document.querySelectorAll("#view h1")].map((x) => (x.dataset.title || x.textContent).replace(/\s+/g, " ").trim()), t: document.title }));
      if (r.h1.length !== 1) o.h1.push([mode, h, r.h1.length]);
      else if (h.startsWith("/") ? !/SupCompass/.test(r.t) : r.t !== r.h1[0] + " — SupCompass") o.title.push([mode, h, r.t]);
      if (AXE) {
        await p.addScriptTag({ content: AXE });
        const v = await p.evaluate(regles, HORS_TAILLE);
        if (v.length) o.axe.push([mode, h, v]);
      }
    }
    await ctx.close();
  }
  const ctx = await b.newContext({ viewport: { width: 320, height: 640 } });
  await ctx.addInitScript((c) => { localStorage.setItem("profile", JSON.stringify({ serie: "bg", spe1: "MATHS", spe2: "SES", mention: "ab", statut: "terminale" })); localStorage.setItem("voeux", JSON.stringify([c])); }, cod);
  const p = await ctx.newPage(); p.on("pageerror", (e) => o.errs.push(e.message));
  for (const h of PAGES) {
    await p.goto(ici(h)); await p.reload(); await p.waitForTimeout(h.startsWith("#/carte") ? 4500 : 2500);
    const w = await p.evaluate(() => document.documentElement.scrollWidth);
    if (w > 320) o.reflow.push([h, w]);
    // 1.4.12: a reader may set these spacings on any page
    const e = await p.evaluate(() => { const s = new CSSStyleSheet(); s.replaceSync("* { line-height: 1.5 !important; letter-spacing: .12em !important; word-spacing: .16em !important; } p { margin-bottom: 2em !important; }");
      document.adoptedStyleSheets = [s]; return document.documentElement.scrollWidth; });
    if (e > 320) o.reflow.push([h, "spaced text", e]);
  }
  // 2.4.7 and 2.4.11: under the keyboard on a phone (sticky header, bar at the bottom). The part on the screen: a table may be taller than it
  await p.setViewportSize({ width: 360, height: 640 });
  for (const h of ["#/s/droit", "#/f/" + cod, "#/voeux", "#/profil"]) {
    await p.goto(ici(h)); await p.reload(); await p.waitForSelector("#view h1", { timeout: 30000 }).catch(() => {}); await p.waitForTimeout(2500);
    for (let k = 0; k < 60; k++) {
      await p.keyboard.press("Tab");
      const f = await p.evaluate(regard);
      if (f) o.focus.push([h, f]); if (f !== null) o.tabs[h] = (o.tabs[h] || 0) + 1;
    }
  }
  // keyboard: the skip link first, then into the page
  await p.setViewportSize({ width: 1280, height: 900 });
  await p.goto(base + "/#/"); await p.reload(); await p.waitForTimeout(2000);
  await p.keyboard.press("Tab");
  o.firstTab = await p.evaluate(() => document.activeElement.className);
  await p.keyboard.press("Enter");
  o.afterSkip = await p.evaluate(() => document.activeElement.id);
  // a link click moves the focus to the new page's heading, and the status line names it
  await p.click('.topnav a[href="#/voeux"]'); await p.waitForTimeout(2500);
  o.afterNav = await p.evaluate(() => ({ tag: document.activeElement.tagName, text: document.activeElement.textContent.slice(0, 30), st: document.getElementById("sr-status").textContent }));
  // the "Comprendre" menu with the keyboard
  await p.focus("#comp-btn"); await p.keyboard.press("Enter"); await p.waitForTimeout(200);
  o.menuOpen = await p.evaluate(() => [document.getElementById("comp-btn").getAttribute("aria-expanded"), document.getElementById("comp-menu").hidden]);
  await p.keyboard.press("Escape"); await p.waitForTimeout(200);
  o.menuClosed = await p.evaluate(() => [document.getElementById("comp-btn").getAttribute("aria-expanded"), document.getElementById("comp-menu").hidden, document.activeElement.id]);
  // a tooltip: focused, then Escape
  await p.goto(base + "/#/f/" + cod); await p.waitForTimeout(3000);
  const tip = await p.$(".tip");
  if (tip) {
    await tip.focus();
    o.tipName = `${await tip.getAttribute("aria-label")} | ${await tip.getAttribute("aria-description")}`;
    o.tipShown = await p.evaluate(() => getComputedStyle(document.activeElement, "::after").display);
    await p.keyboard.press("Escape");
    o.tipHidden = await p.evaluate(() => getComputedStyle(document.activeElement, "::after").display);
  }
  // scrolling tables: focusable, each with its own name
  o.regions = await p.evaluate(() => { const r = [...document.querySelectorAll("#view .scroll")]; return { n: r.length, ok: r.every((e) => e.tabIndex === 0 && e.getAttribute("role") === "region" && e.getAttribute("aria-label")), unique: new Set(r.map((e) => e.getAttribute("aria-label"))).size === r.length }; });
  // a page left before its answer came (Codex): its late end must not take the focus or announce anything
  const q = await ctx.newPage(); p.on("pageerror", (e) => o.errs.push(e.message)); q.on("pageerror", (e) => o.errs.push(e.message));
  let release; const held = new Promise((r) => (release = r));
  await q.route("**/api/journey/vocab", async (rt) => { await held; await rt.continue(); });
  await q.goto(base + "/#/profil"); await q.waitForTimeout(1000);
  await q.evaluate(() => { location.hash = "#/metiers"; }); await q.waitForTimeout(2000);
  await q.focus("#mq"); await q.keyboard.type("inf");
  const st0 = await q.evaluate(() => document.getElementById("sr-status").textContent);
  release(); await q.waitForTimeout(2000);
  o.stale = await q.evaluate((s0) => ({ id: document.activeElement.id, same: document.getElementById("sr-status").textContent === s0, h1: document.querySelector("#view h1")?.textContent.slice(0, 20) }), st0);
  process.stdout.write(JSON.stringify(o)); await b.close();
})();
""".replace("AXE_REGLES", AXE_REGLES).replace("\nREGARD\n", "\n" + REGARD + "\n")


@check("A4 browser: axe finds nothing on every page (phone light, wide dark), one h1 and its title, 320 px reflow, keyboard paths")
def a4(c: Ctx):
    if not c.browser:
        return True, "skipped (run with --browser or --real)"
    exe = shutil.which("node")
    probe = nodefile.run([exe, "-e", "require('playwright')"], capture_output=True, text=True) if exe else None
    if not exe or probe.returncode:
        return True, "skipped (node or playwright not installed)"
    import duckdb
    con = duckdb.connect(str(c.db), read_only=True)
    cod = con.execute("""SELECT fy.cod_aff_form FROM core.formation_year fy JOIN core.taxonomy_link t USING (session, cod_aff_form)
        JOIN core.taxonomy_rule r USING (rule_id) WHERE fy.session = (SELECT max(session) FROM core.formation_year)
        AND r.spe_type_key IS NOT NULL AND fy.acc_neobac >= 20 ORDER BY hash(fy.cod_aff_form) LIMIT 1""").fetchone()[0]
    con.close()
    axe = axe_path()
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=str(ROOT),
                           env={**os.environ, "SUPTRACKER_DB": str(c.db)}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(8)
        tmp = ROOT / ".a11y_probe.js"
        tmp.write_text(BROWSER)
        try:
            r = subprocess.run([exe, str(tmp), f"http://127.0.0.1:{port}", cod, axe or ""], capture_output=True, text=True, timeout=1500,
                               cwd=str(ROOT))
        finally:
            tmp.unlink(missing_ok=True)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-500:]
    o = json.loads(r.stdout)
    bad = []
    for k in ("axe", "h1", "title", "reflow", "errs", "focus"):
        if o[k]:
            bad.append((k, o[k][:3]))
    if len(o["tabs"]) != 4 or min(o["tabs"].values()) < 30:              # 60 presses a page: too few read would prove nothing
        bad.append(("too few places reached by the keyboard", o["tabs"]))
    if o.get("firstTab") != "skip" or o.get("afterSkip") != "view":
        bad.append(("skip link", o.get("firstTab"), o.get("afterSkip")))
    nav = o.get("afterNav") or {}
    if nav.get("tag") != "H1" or not nav.get("st", "").startswith("Page : "):
        bad.append(("focus after a navigation", nav))
    if o.get("menuOpen") != ["true", False] or o.get("menuClosed") != ["false", True, "comp-btn"]:
        bad.append(("menu with the keyboard", o.get("menuOpen"), o.get("menuClosed")))
    if "tipName" in o and (not o["tipName"].startswith("i : explication | Méthodologie : ") or len(o["tipName"]) < 40 or o["tipShown"] == "none" or o["tipHidden"] != "none"):
        bad.append(("tooltip", o.get("tipName", "")[:40], o.get("tipShown"), o.get("tipHidden")))
    stale = o.get("stale") or {}
    if stale.get("id") != "mq" or not stale.get("same"):
        bad.append(("a page left before its answer took the focus back", stale))
    reg = o.get("regions") or {}
    if not reg.get("n") or not reg.get("ok") or not reg.get("unique"):
        bad.append(("scrolling tables", reg))
    return not bad, f"axe {'on' if axe else 'not installed (skipped)'}; {json.dumps({k: o.get(k) for k in ('tabs', 'firstTab', 'afterSkip', 'afterNav', 'regions')})}; problems {bad[:4]}"


# ------------------------------------------------------------------ A7 what axe is asked, on a crafted page
PETITS = r"""
const { chromium } = require('playwright'); const fs = require('fs');
const [axe, cas] = JSON.parse(fs.readFileSync(0, 'utf8'));
(async () => { const b = await chromium.launch(), out = [];
  for (const [regles, hors] of cas) { const p = await b.newPage();
    await p.setContent(`<!doctype html><html lang="fr"><head><title>x</title><style>button, .carte-pin { position: absolute; width: 16px; height: 16px; padding: 0; border: 0; top: 60px } .carte-pin { top: 120px }</style></head><body><main><h1>x</h1>
      <button style="left:0" aria-label="un"></button><button style="left:16px" aria-label="deux"></button><div class="leaflet-container"><div class="leaflet-marker-pane">
      <div class="carte-pin" role="button" tabindex="0" style="left:0" aria-label="A"></div><div class="carte-pin" role="button" tabindex="0" style="left:9px" aria-label="B"></div></div></div></main></body></html>`);
    await p.addScriptTag({ content: fs.readFileSync(axe, 'utf8') }); await p.addScriptTag({ content: regles.replace('const regles =', 'window.regles =') });
    out.push(await p.evaluate((h) => window.regles(h), hors)); await p.close(); }
  // the keyboard's eye, on a page with a bar at the bottom whose buttons carry a shadow at all times: sound, then each fault alone
  eval(REGARD_ICI.replace("const regard =", "globalThis.regard ="));
  for (const faute of ["", "html { scroll-padding: 0 !important }", ".btn-sec:focus-visible { outline: none !important }"]) { const p = await b.newPage({ viewport: { width: 360, height: 640 } });
    await p.setContent(`<!doctype html><html lang="fr"><head><title>x</title><style>html { scroll-padding: 80px 0 } body { padding-bottom: 80px } .tabbar { position: fixed; bottom: 0; left: 0; right: 0; height: 70px; background: #fff }
      button { display: block; height: 40px; margin: 10px; box-shadow: 4px 4px 0 0 #000 } :focus-visible { outline: 3px solid #00f } ${faute}</style></head><body>${"<button>a</button><button class='btn-sec'>b</button>".repeat(20)}<div class="tabbar"></div></body></html>`);
    const vus = []; for (let k = 0; k < 40; k++) { await p.keyboard.press("Tab"); vus.push(await p.evaluate(globalThis.regard)); }
    out.push([vus.filter((x) => x !== null).length, vus.filter((x) => /no outline/.test(x)).length, vus.filter((x) => /hidden/.test(x)).length]); await p.close(); }
  process.stdout.write(JSON.stringify(out)); await b.close(); })();
""".replace("REGARD_ICI", json.dumps(REGARD))


@check("A7 browser: axe is asked the 24 px of WCAG 2.2 (a 16 px button is found), only the map's marks are left out; a lost or hidden focus is seen")
def a7(c: Ctx):
    exe, axe = shutil.which("node"), axe_path()
    if not c.browser or not exe or not axe or nodefile.run([exe, "-e", "require('playwright')"], capture_output=True, text=True).returncode:
        return True, "skipped (run with --browser, playwright and axe-core)"
    hors = re.search(r'const HORS_TAILLE = "([^"]+)";', BROWSER).group(1)
    r = nodefile.run([exe, "-e", PETITS], capture_output=True, text=True, timeout=120, cwd=str(ROOT), input=json.dumps([axe, [
        [AXE_REGLES, hors], [AXE_REGLES.replace('"wcag22aa", ', ""), hors], [AXE_REGLES, "button, " + hors], [AXE_REGLES, ".rien"]]]))
    if r.returncode:
        return False, r.stderr[-500:]
    res = json.loads(r.stdout)
    lu, sans_22, trop_large, rien_hors = ([x.split(" ")[0] for x in v] for v in res[:4])
    sain, cache, sans_trait = res[4:]
    ok = lu == ["target-size:2"] and sans_22 == [] and trop_large == [] and rien_hors == ["target-size:4"]
    ok = ok and sain == [40, 0, 0] and cache[2] > 0 and sans_trait == [40, 20, 0] and BROWSER.count("evaluate(regard)") == 1
    return ok and BROWSER.count("evaluate(regles, HORS_TAILLE)") == 1, f"found {lu}; seeded: without the 2.2 rules {sans_22}, buttons left out {trop_large}, nothing left out {rien_hors}; focus read / not outlined / hidden: sound {sain}, no scroll-padding {cache}, no outline on a button {sans_trait}"


# ------------------------------------------------------------------ A5 mutation test
MUTANTS = [
    ("html", "no skip link", '<a class="skip" href="#view">Aller au contenu</a>\n', ""),
    ("html", "<main> a live region again", '<main id="view" tabindex="-1"></main>', '<main id="view" tabindex="-1" aria-live="polite"></main>'),
    ("html", "no status line", '<div id="sr-status" class="sr-only" role="status" aria-live="polite"></div>', ""),
    ("html", "a search bar back in the shell", '<a class="skip" href="#view">Aller au contenu</a>\n', '<a class="skip" href="#view">Aller au contenu</a>\n<form id="search" role="search"></form>\n'),
    ("js", "the fiche has no heading while it loads", "    $view.innerHTML = `<div class=\"card fhead\"><h1>Fiche formation</h1>", "    $view.innerHTML = `<div class=\"card fhead\"><p>Fiche formation</p>"),
    ("js", "the search heading after the first answer", "  if ($view.dataset.rendered !== \"carte\") $view.innerHTML = `${explorerViews(\"carte\")}<div class=\"card carte-head\"><h1>Rechercher une formation</h1>", "  if (false) $view.innerHTML = `${explorerViews(\"carte\")}<div class=\"card carte-head\"><h1>Rechercher une formation</h1>"),
    ("js", "the loading heading over the server's summary", 'if (!refresh && !listeVers.part && !$view.querySelector("[data-seo]")) {', "if (!refresh && !listeVers.part) {"),
    ("js", "an in-place refresh blanks the fiche", "const refreshFiche = () => viewFormation(cod, session, true).catch(", "const refreshFiche = () => viewFormation(cod, session).catch("),
    ("js", "the loading heading on an in-place refresh", 'if (!refresh && !listeVers.part && !$view.querySelector("[data-seo]")) {', 'if (!listeVers.part && !$view.querySelector("[data-seo]")) {'),
    ("js", "no search landmark", ' role="search" aria-label="Rechercher une formation"', ' aria-label="Rechercher une formation"'),
    ("html", "the 'Plus' menu not a landmark", '<nav id="more-menu" class="more-menu" aria-label="Plus de pages" hidden>', '<div id="more-menu" class="more-menu" hidden>'),
    ("html", "no page language", '<html lang="fr">', "<html>"),
    ("js", "the tooltip's text hidden from screen readers", 'aria-label="i : explication" aria-description="Méthodologie : ${esc(t)}"', 'aria-label="i : explication"'),
    ("js", "Escape keeps the tooltip", 'forEach((t) => t.classList.add("tip-off"));', "forEach((t) => t);"),
    ("js", "no announcement after a failed page", "  } catch (e) {\n    if (seq === routeSeq) showError(e, a);\n  }\n  // a page that does not exist shows no source block\n  if (seq === routeSeq && $view.dataset.rendered === \"introuvable\") { setTrust(\"\"); markTab(\"\"); }\n  nfServer = \"\";\n  if (seq === routeSeq) a11yAfterRoute();", "    if (seq === routeSeq) a11yAfterRoute();\n  } catch (e) {\n    if (seq === routeSeq) showError(e, a);\n  }\n  nfServer = \"\";"),
    ("js", "the heading takes the focus from the field just opened", "  if (champ) return;\n", ""),
    ("js", "a named section no longer reached", "const champ = !$view.querySelector(\"[data-arrivee]\") && act && act.matches", "const champ = act && act.matches"),
    ("js", "a field of the page left keeps the focus", " && $view.contains(act) &&", " &&"),
    ("js", "a page left early takes the focus (Codex)", "  if (seq === routeSeq) a11yAfterRoute();", "  a11yAfterRoute();"),
    ("js", "a page left early shows its error (Codex)", "    if (seq === routeSeq) showError(e, a);", "    showError(e, a);"),
    ("js", "every navigation shares one number", "  const seq = ++routeSeq, encore", "  const seq = routeSeq, encore"),
    ("js", "the same title on every page", "document.title = name ? `${name} — SupCompass` : ", "document.title = "),
    ("js", "the focus moved on the first load", "if (a11yFirst) { a11yFirst = false; return; }", "a11yFirst = false;"),
    ("js", "the focus left where it was", "  target.focus({ preventScroll: true });\n", ""),
    ("js", "scrolling tables not focusable", 'el.setAttribute("tabindex", "0");', ""),
    ("js", "two regions with one name", "while (root.querySelector(", "while (false && root.querySelector("),
    ("js", "the lycée list unnamed", 'role="listbox" aria-label="Lycées trouvés"', 'role="listbox"'),
    ("js", "the average's error not on its field", '      el.setAttribute("aria-invalid", "true");', ""),
    ("js", "an empty header back", '<th><span class="sr-only">Effectif</span></th>', "<th></th>"),
    ("js", "the skip link read as a route", "{ e.preventDefault(); $view.focus(); }", "{ $view.focus(); }"),
    ("css", "pale field edges", "--line-input: #000000;", "--line-input: #c9c4cf;"),
    ("css", "pale field edges in the dark", "--line-input: #fffdf5;", "--line-input: #4a4550;"),
    ("css", "a pale secondary text", "--muted: #47464f;", "--muted: #9a95a0;"),
    ("css", "past calendar steps faded below 4.5:1 (18 Dec 2026)", ".cal-item.cal-passe { opacity: .8; }", ".cal-item.cal-passe { opacity: .7; }"),
    ("css", "a new faded block of text", ".cal-item.cal-passe { opacity: .8; }", ".cal-item.cal-passe { opacity: .8; }\n.card.passee { opacity: .6; }"),
    ("css", "no focus ring", ":focus-visible { outline: 3px solid var(--accent);", ":focus-visible { outline: 0 solid var(--accent);"),
    ("css", "fields keep the pale edge", 'input:not([type="checkbox"]):not([type="radio"]):not([type="range"]), select, textarea { border-color: var(--line-input); }', ""),
    ("css", "the skip link never shows", ".skip:focus { top: 8px; }", ""),
]


@check("A5 mutation test: shell, page code and contrast bugs are each caught")
def a5(c: Ctx):
    runs = {"html": lambda s: shell_ok(s)[0], "js": lambda s: code_ok(s)[0], "css": lambda s: contrast_ok(s)[0]}
    src = {"html": c.html, "js": c.js, "css": c.css}
    missed = []
    for kind, name, old, new in MUTANTS:
        if src[kind].count(old) < 1:
            missed.append(f"{name} (anchor missing)")
            continue
        try:
            caught = not runs[kind](src[kind].replace(old, new, 1))
        except Exception:  # noqa: BLE001
            caught = True
        if not caught:
            missed.append(name)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} mutants caught; missed {missed}"


@check("A6 docs: README section and CLAUDE.md rule")
def a6(c: Ctx):
    ok = "Sprint R8" in c.readme and "redteam_a11y" in c.claude
    return ok, f"README {('Sprint R8' in c.readme)}, CLAUDE.md {('redteam_a11y' in c.claude)}"


def run(db: Path, real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db, real, browser)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(Path(a.db), a.real, a.browser or a.real, set(a.checks.split(",")) - {""} or None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"])[:1500])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
