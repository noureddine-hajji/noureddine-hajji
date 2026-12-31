"""Red team of the French spaces (sprint 10, 30 December 2026): on a phone no line begins with « : » or « % », ends with « « », or cuts a number
from what it counts.

Counted at 360 px on 20 pages before the change, folds open: 187 bad breaks (88 lines beginning with a sign, 44 ending with «, 47 numbers cut from
their noun). `front/` and the server's texts keep their ordinary spaces: one rule, applied when a text is drawn (`insecTxt` in the browser,
`seo.insec` for the pages read without JavaScript), makes them non-breaking.

  IN1 the rule: 44 cases written by hand, the same answer in the browser's code (Node) and in Python; twice = once; the quick refusal refuses nothing
      the rule would change (every line of front/ and of the server's texts)
  IN2 a server page: tags, attributes, head, JSON-LD, fields, code and screen-reader texts are the same bytes; the words are the same; no breakable
      space is left (read again by Python's own HTML parser, with patterns written here)
  IN3 browser, crafted page: what is drawn at once, later, or as a lone text; what must stay as it is; the links that open a new tab say it; the
      footer's links are 44 px on a phone, 24 px on a computer
  IN4 browser, the real site (--real) at 320 and 360 px, with and without JavaScript: no bad break, no horizontal scroll, 0 JS errors; the same
      measure with the rule switched off finds at least 100 (else it measures nothing)
  IN5 browser, the real site: a copy, a typed word, a draft, a downloaded file, a shared address and what is sent hold no such space; « Fichier prêt » is said once
  IN6 browser, the real site: under 50 ms of script per page on a processor slowed four times
  IN7 mutation test: every seeded bug is caught by the check meant for it
  IN8 docs

    python scripts/redteam_insecables.py [--browser] [--real] [--db data/suptracker.duckdb]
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
import types
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402  Node programs through a file

STATIC = ROOT / "suptracker" / "static"
NODE = shutil.which("node")
NB = "\u00a0"
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path | None = None, real: bool = False, browser: bool = False):
        self.js, self.css, self.html = ((STATIC / n).read_text() for n in ("app.js", "style.css", "index.html"))
        self.seo = (ROOT / "suptracker" / "seo.py").read_text()
        self.db, self.real, self.browser = db, real, browser


# ------------------------------------------------------------------ IN1 the rule. « ~ » is the non-breaking space
CAS = [
    ("Bac : 30 % ?", "Bac~: 30~%~?"), ("« oui »", "«~oui~»"), ("« oui » ; « non » !", "«~oui~»~; «~non~»~!"), ("Prix : 5 000 €", "Prix~: 5~000~€"),
    ("Fiche Parcoursup ↗", "Fiche Parcoursup~↗"), ("  : suite", "~: suite"), ("mot\n      : suite", "mot~: suite"), ("«\n  oui\n  »", "«~oui~»"),
    ("126 650 candidats", "126~650~candidats"), ("1 234 567 places", "1~234~567~places"), ("en 2026 128 lycéens", "en 2026 128~lycéens"),
    ("+33 800 400 070", "+33~800~400~070"), ("05 61 55 66 77", "05 61 55 66 77"), ("+33 6 12 34 56 78", "+33 6 12 34 56 78"),
    ("0,5 123 456", "0,5 123~456"), ("12.5 300", "12.5 300"), ("https://a.b/c?d=1", "https://a.b/c?d=1"), ("https://a.b/c?d=1:2;e!", "https://a.b/c?d=1:2;e!"),
    ("12 h 30", "12~h 30"), ("à 9 h", "à 9~h"), ("de 20 à 49 places", "de 20 à 49~places"), ("20 placement", "20 placement"), ("3 ansérine", "3 ansérine"),
    ("5 ans", "5~ans"), ("1 an", "1~an"), ("10 vœux et 1 vœu", "10~vœux et 1~vœu"), ("2 formations sur 3", "2~formations sur 3"), ("15 km", "15~km"),
    ("40 m² ou 45 min", "40~m² ou 45~min"), ("3 points", "3~points"), ("12 admis", "12~admis"), ("7 jours, 2 semaines", "7~jours, 2~semaines"),
    ("4 bacheliers", "4~bacheliers"), ("les places", "les places"), ("un candidat", "un candidat"), ("déjà~: là~%", "déjà~: là~%"), ("20\u202f000 €", "20\u202f000~€"),
    ("2 Terminale", "2 Terminale"), ("mot suivi d'un mot", "mot suivi d'un mot"), ("", ""), (" ", " "), ("a -> b", "a -> b"), ("L1 / L2", "L1 / L2"),
    ("BTS 2 ans : 30 %", "BTS 2~ans~: 30~%"),
]
RULE_JS = r"""
const [js, textes] = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
const f = new Function(js + '; return { insecTxt, NB_VITE };')();
process.stdout.write(JSON.stringify(textes.map((t) => { const s = f.insecTxt(t); return [s, f.insecTxt(s), f.NB_VITE.test(t)]; })));
"""


def regle(js: str) -> str:
    i = js.index("\nconst NB_SKIP = ")
    return js[i: js.index("\nfunction insecNode(", i)]


def node_json(prog: str, *data, timeout: int = 120):
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "in.json"
        f.write_text(json.dumps(data))
        r = nodefile.run([NODE, "-e", prog, str(f)], capture_output=True, text=True, timeout=timeout, cwd=str(ROOT))
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def seo_of(src: str):
    if src == (ROOT / "suptracker" / "seo.py").read_text():
        from suptracker import seo
        return seo
    m = types.ModuleType("suptracker.seo_mutant")
    m.__package__, m.__file__ = "suptracker", str(ROOT / "suptracker" / "seo.py")
    sys.modules[m.__name__] = m
    exec(compile(src, m.__file__, "exec"), m.__dict__)  # noqa: S102  our own source
    return m


def corpus() -> list:
    """Every line we write that a page may draw: long enough to hold the cases nobody thought of."""
    out = [x.strip("\n") for f in sorted((ROOT / "front").glob("*.js")) for x in f.read_text().split("\n")]
    for n in ("aide", "legal", "kit", "seo", "diplomes", "observatoire", "calendrier"):
        out += (ROOT / "suptracker" / f"{n}.py").read_text().split("\n")
    return sorted({x for x in out if x.strip()})


def regle_bad(js: str, seo_src: str, larges: list) -> list:
    seo, bad = seo_of(seo_src), []
    cas = [(a.replace("~", NB), b.replace("~", NB)) for a, b in CAS]
    textes = [a for a, _ in cas] + larges
    lus = node_json(RULE_JS, regle(js), textes)
    for (a, b), (s, _, _) in zip(cas, lus):
        if s != b:
            bad.append(f"browser: {a!r} -> {s!r}")
        if seo.insec(a) != b:
            bad.append(f"server: {a!r} -> {seo.insec(a)!r}")
    for t, (s, s2, vite) in zip(textes, lus):
        if s != s2 or seo.insec(s) != s:
            bad.append(f"twice is not once: {t[:80]!r}")
        if s != seo.insec(t):
            bad.append(f"browser and server differ: {t[:80]!r}")
        if s != t and not vite:
            bad.append(f"refused before being read: {t[:80]!r}")
        if " ".join(s.split()) != " ".join(t.split()):
            bad.append(f"other words: {t[:80]!r}")
    return bad


@check("IN1 the rule: the cases written by hand, the same in the browser and on the server, twice = once")
def in1(c: Ctx):
    if not NODE:
        return True, "skipped (node not installed)"
    large = corpus()
    bad = regle_bad(c.js, c.seo, large)
    return not bad, bad[:5] or f"{len(CAS)} cases, {len(large)} lines of the site"


# ------------------------------------------------------------------ IN2 a server page
MUETS = {"script", "style", "textarea", "select", "option", "svg", "code", "pre"}
VIDES = {"br", "img", "input", "hr", "meta", "link", "wbr", "source", "col"}
UNITES = "km m² min h kg pt pts point points an ans mois euro euros place places candidat candidats formation formations vœu vœux admis bachelier bacheliers " \
         "lycéen lycéens jour jours semaine semaines heure heures".split()
CASSABLE = re.compile(r"\s[:;?!»%€↗]|«\s|\d\s(?:" + "|".join(UNITES) + r")(?!\w)|(?<![\d.,])\d{1,3}\s\d{3}(?!\d)")


class Lu(HTMLParser):
    """The page as Python's own parser reads it: its tags word for word, the texts that must not move, the others."""

    def __init__(self, html: str):
        super().__init__(convert_charrefs=True)
        self.tags, self.fixes, self.textes, self.pile = [], [], [], []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, attrs))
        if tag not in VIDES:
            a = dict(attrs)
            self.pile.append((tag, tag in MUETS or "sr-only" in (a.get("class") or "").split() or "contenteditable" in a or "data-ct-non" in a))

    def handle_startendtag(self, tag, attrs):
        self.tags.append((tag, attrs))

    def handle_endtag(self, tag):
        self.tags.append("/" + tag)
        while self.pile and self.pile.pop()[0] != tag:
            pass

    def handle_comment(self, data):
        self.fixes.append(data)

    def handle_data(self, data):
        (self.fixes if any(m for _, m in self.pile) else self.textes).append(data)


PIEGE = """<article data-seo="x" title="Bac : 30 %" aria-label="« oui »"><h1>Taux : 30 %</h1><p title='a : b'>« Droit » ; 126 650 candidats</p>
<p class="petit sr-only muted">Page : <span>a : b</span> 20 places</p><p class="pas-sr-only-ici">Fin : ici</p><span class="sr-only">a :<span>b :</span> c : d</span> après : là
<script type="application/ld+json">{"a : b": "20 % »"}</script><textarea>moi : 20 places</textarea><select><option>Bac : 1</option></select>
<svg viewBox="0 0 1 1"><text>x : y</text></svg><code>a : b</code><pre>a : b</pre><div data-ct-non>note : 20 %</div><div contenteditable="true">moi ? :</div>
<input class="sr-only" value="a : b"><br class="sr-only">Encore : 20 places<!-- note : 20 % --><p>« <strong>oui</strong> »</p><a href="/x?a=1 :2">Fiche ↗</a></article>"""


def pages_locales() -> dict:
    """The server's pages that need no warehouse."""
    from suptracker import legal as LG, kit as KIT, seo as SEO
    out = {"piege": PIEGE, "kit": KIT.body(), "accueil": SEO.home_body(2026), "404": SEO.not_found_body("Cette formation : absente ?")}
    out.update({s: LG.body(s) for s in LG.SLUGS})
    return out


def page_bad(seo_src: str, shell: str, corps: dict) -> list:
    seo, bad = seo_of(seo_src), []
    head = '<title>Droit : 20 % « ici »</title>\n<meta name="description" content="Taux : 30 % ?"><script type="application/ld+json">{"name": "a : b « c »"}</script>'
    for nom, body in corps.items():
        out = seo.page(shell, head, body)
        voulu = re.sub(r"<title>.*?</title>", lambda _: head, shell, count=1, flags=re.S)
        i, j = voulu.index("</main>"), out.index('<main id="view"')
        j = out.index(">", j) + 1
        if out[:j] != voulu[:i] or not out.endswith(voulu[i:]):
            bad.append(f"{nom}: something outside the page's own content changed")
        dedans = out[j: len(out) - len(voulu[i:])]
        a, b = Lu(body), Lu(dedans)
        if a.tags != b.tags or re.findall(r"<[^>]*>", body) != re.findall(r"<[^>]*>", dedans):
            bad.append(f"{nom}: a tag or an attribute changed")
        if a.fixes != b.fixes:
            bad.append(f"{nom}: a field, a script, a code or a screen-reader text changed: {[y for x, y in zip(a.fixes, b.fixes) if x != y][:1]}")
        if [" ".join(x.split()) for x in a.textes] != [" ".join(x.split()) for x in b.textes]:
            bad.append(f"{nom}: other words")
        reste = [m.group(0) for x in b.textes for m in CASSABLE.finditer(x.replace(NB, "_").replace("\u202f", "_"))]
        if reste:
            bad.append(f"{nom}: {len(reste)} spaces still open a line: {reste[:3]}")
    return bad


@check("IN2 a server page: only the spaces between its words change; head, attributes, fields and JSON-LD are the same bytes")
def in2(c: Ctx):
    corps = pages_locales()
    bad = page_bad(c.seo, c.html, corps)
    parts = (ROOT / "suptracker" / "api_pages.py").read_text()
    if "insecables(" in parts or c.seo.count("insecables(") != 2:
        bad.append("the rule is called elsewhere than in page()")
    return not bad, bad[:5] or f"{len(corps)} pages"


# ------------------------------------------------------------------ IN3 a crafted page in Chromium, no server
def entre(js: str, a: str, b: str) -> str:
    i = js.index(a)
    return js[i: js.index(b, i) + len(b)]


def script_page(js: str) -> str:
    noms = "\n".join(entre(js, f"\nfunction {n}(", "\n}\n") for n in ("a11yNom", "a11yScrollRegions", "a11yTables"))
    return noms + entre(js, "const CT_RE", "\ncontactLinks(document.body);")


FIXTURE = """<main id="view"><h1 data-title="Licence : Droit">Licence : Droit</h1>
<p id="p1">Bac : 30 % ? « oui » et 126 650 candidats, en 2026 128 lycéens</p><a id="a1" href="#x" title="a : b" aria-label="Voir : Droit ?">Voir : Droit ?</a>
<button id="b1">Choisir : 20 places</button><p id="tel">Tél. : 05 61 55 66 77 ou a@b.fr : merci</p><p id="tard">Dates</p><p id="etat">x</p><p id="nu">rien ici</p>
<span id="sr" class="sr-only">Page : Droit</span><div id="sr2" class="sr-only"></div><textarea id="ta">moi : 20 places</textarea><input id="in" value="moi : 20 %">
<select id="se"><option>Bac : 1</option></select><code id="co">a : b</code><pre id="pr">a : b</pre><div id="no" data-ct-non>note : 20 %</div>
<div id="ed" contenteditable="true">moi : 20 %</div><svg id="sv" width="9" height="9"><text>x : y</text></svg>
<a id="n1" target="_blank" href="https://x.fr">Fiche ↗</a><a id="n2" target="_blank" href="https://x.fr">Fiche<span class="sr-only"> (nouvel onglet)</span></a>
<a id="n3" target="_blank" href="https://x.fr" aria-label="Fiche, nouvel onglet">Fiche</a><a id="n4" href="#/voeux">Mes vœux</a>
<a id="n5" target="_blank" href="https://x.fr" aria-description="Déjà dit">Fiche</a></main><footer>Site <nav class="legal-links"><a href="/a">Aide</a><a href="/b">Se faire aider</a>
<a href="/c">Méthode de la robustesse 2035</a></nav></footer>"""
CRAFTED = r"""
const { chromium } = require('playwright'); const fs = require('fs');
(async () => {
  const [cas, html] = JSON.parse(fs.readFileSync(process.argv[1], 'utf8')); const b = await chromium.launch(); const out = {};
  for (const [nom, [js, css]] of Object.entries(cas)) {
    const p = await b.newPage({ viewport: { width: 360, height: 800 } });
    try {
      await p.setContent('<!doctype html><html lang="fr"><head><style>' + css + '</style></head><body>' + html + '</body></html>');
      await p.evaluate(() => { window.ecrits = 0; new MutationObserver((ms) => { window.ecrits += ms.length; }).observe(document.body, { characterData: true, subtree: true }); });
      await p.addScriptTag({ content: js + '\na11yScrollRegions(document.getElementById("view"));' });
      const r = await p.evaluate(async () => {
        const e = (id) => document.getElementById(id), tour = () => new Promise((ok) => setTimeout(ok, 40)), o = {};
        await tour(); o.ecrits = window.ecrits;
        e('tard').append(' : le 5 mars'); e('etat').textContent = 'Fichier prêt : ouvrez-le'; e('sr2').textContent = 'Page : Droit';
        e('view').insertAdjacentHTML('beforeend', '<div id="neuf"><p>Total : <b>12</b> %</p><span class="sr-only">a : b</span></div>');
        await tour();
        for (const id of ['p1', 'a1', 'b1', 'tel', 'tard', 'etat', 'nu', 'sr', 'sr2', 'co', 'pr', 'no', 'ed', 'sv', 'neuf']) o[id] = e(id).textContent;
        o.titre = e('a1').title + '|' + e('a1').getAttribute('aria-label') + '|' + document.querySelector('h1').dataset.title;
        o.ta = e('ta').value; o.in = e('in').value; o.se = e('se').textContent; o.liens = [...document.querySelectorAll('a.ct-link')].map((x) => x.getAttribute('href').slice(0, 16));
        o.onglet = ['n1', 'n2', 'n3', 'n4', 'n5'].map((id) => e(id).getAttribute('aria-description'));
        return o;
      });
      const pied = () => p.evaluate(() => [...document.querySelectorAll('footer a')].map((x) => { const c = x.getBoundingClientRect(); return [Math.round(c.width), Math.round(c.height)]; }));
      r.pied = await pied(); r.large = await p.evaluate(() => document.documentElement.scrollWidth);
      await p.setViewportSize({ width: 1200, height: 800 }); r.piedLarge = await pied(); out[nom] = r;
    } catch (x) { out[nom] = { fail: String(x).slice(0, 300) }; }
    await p.close();
  }
  process.stdout.write(JSON.stringify(out)); await b.close();
})();
"""
OUVRE = "S'ouvre dans un nouvel onglet"
WANT = {"ecrits": 6, "p1": "Bac~: 30~%~? «~oui~» et 126~650~candidats, en 2026 128~lycéens", "a1": "Voir~: Droit~?", "b1": "Choisir~: 20~places",
        "tel": "Tél.~: 05 61 55 66 77 ou a@b.fr~: merci", "tard": "Dates~: le 5 mars", "etat": "Fichier prêt~: ouvrez-le", "nu": "rien ici", "sr": "Page : Droit",
        "sr2": "Page : Droit", "co": "a : b", "pr": "a : b", "no": "note : 20 %", "ed": "moi : 20 %", "sv": "x : y", "neuf": "Total~: 12~%a : b",
        "titre": "a : b|Voir : Droit ?|Licence : Droit", "ta": "moi : 20 places", "in": "moi : 20 %", "se": "Bac : 1", "liens": ["tel:+33561556677", "mailto:a@b.fr?su"],
        "onglet": [OUVRE, None, None, None, "Déjà dit"], "large": 360}


def playwright() -> bool:
    return bool(NODE) and nodefile.run([NODE, "-e", "require('playwright')"], capture_output=True, text=True).returncode == 0


def ecarts(r: dict) -> dict:
    if "fail" in r:
        return {"fail": r["fail"]}
    bad = {k: r[k] for k, v in WANT.items() if r[k] != (v.replace("~", NB) if isinstance(v, str) else v)}
    if any(w < 44 or h < 44 for w, h in r["pied"]):
        bad["pied"] = r["pied"]
    if any(h != 24 for _, h in r["piedLarge"]):
        bad["piedLarge"] = r["piedLarge"]
    return bad


@check("IN3 browser, crafted page: drawn at once or later, what must stay as it is, links that open a new tab, the footer's 44 px")
def in3(c: Ctx):
    if not (c.browser and playwright()):
        return True, "browser check skipped (--browser)"
    bad = ecarts(node_json(CRAFTED, {"page": [script_page(c.js), c.css]}, FIXTURE)["page"])
    return not bad, bad or f"{len(WANT) + 2} readings"


# ------------------------------------------------------------------ IN4 to IN6 the real site
PROFIL = {"serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab", "moyenne": 12.6, "statut": "terminale", "academie": "Paris"}
MESURE = r"""
// a bad break: the character before the space and the one after it are on two lines. Read on the letters' own boxes, across the bold and the links of a sentence
function mesure() {
  const vus = [], cache = new Map(), vis = (e) => { if (!cache.has(e)) cache.set(e, e.checkVisibility({ visibilityProperty: true }) && !e.closest('.sr-only, script, style, noscript, textarea, select, svg, .leaflet-container')); return cache.get(e); };
  const bloc = (n) => { let e = n.parentElement; while (e !== document.body && /^(inline|contents)$/.test(getComputedStyle(e).display)) e = e.parentElement; return e; };
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let f = null;
  for (let n = w.nextNode(); n; n = w.nextNode()) {
    if (!n.nodeValue.trim() && !f) continue;
    if (!vis(n.parentElement)) continue;
    const b = bloc(n); if (!f || f.b !== b) vus.push(f = { b, t: '', m: [] });
    for (let i = 0; i < n.nodeValue.length; i++) { f.t += n.nodeValue[i]; f.m.push([n, i]); }
  }
  const boite = ([n, i]) => { const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + 1); const c = r.getClientRects(); return c[c.length - 1]; };
  const TYPES = { signe: /\S\s+[:;?!»%€↗]/g, ouvrant: /«\s+\S/g, compte: new RegExp('\\d\\s+(?:' + UNITES.join('|') + ')(?![\\p{L}\\d])', 'gu'), millier: /(?<![\d.,])\d{1,3}\s\d{3}(?!\d)/g };
  const o = { n: 0, bad: [], debut: [] };
  for (const { b, t, m } of vus) {
    if (/^[ \n\t]*\u00a0/.test(t)) o.debut.push(t.trim().slice(0, 40));
    for (const [type, re] of Object.entries(TYPES)) for (const x of t.matchAll(re)) {
      const s = /\s+/.exec(x[0]), a = m[x.index + s.index - 1], z = m[x.index + s.index + s[0].length];
      if (/compte|millier/.test(type) && a[0] !== z[0]) continue;      // « <b>20</b> places »: two elements, out of the rule
      const p = boite(a), q = boite(z); if (!p || !q || !p.width) continue; o.n++;
      if (q.top > p.top + p.height * .6 && q.left < p.left) o.bad.push(type + ': ' + t.slice(Math.max(0, x.index - 30), x.index + 20).replace(/\s+/g, ' '));
    }
  }
  return o;
}
"""
VISITE = r"""
const { chromium } = require('playwright'); const fs = require('fs');
const [base, codes, profil, UNITES, PAGES, SANS, eteint] = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
""" + MESURE + r"""
(async () => {
  const b = await chromium.launch(), o = { bad: [], sans: 0, errs: [], n: 0, lus: 0, sansJs: 0, onglets: 0 };
  const todo = [...[320, 360].flatMap((w) => PAGES.map((u) => [w, u, true])), ...PAGES.map((u) => [360, u, 'eteint']), ...[320, 360].flatMap((w) => SANS.map((u) => [w, u, false]))];
  const un = async () => { while (todo.length) {
    const [w, u, mode] = todo.shift(), ou = [w, u, mode === true ? '' : mode ? 'rule off' : 'no JavaScript'].join(' ').trim();
    const ctx = await b.newContext({ viewport: { width: w, height: 800 }, isMobile: true, hasTouch: true, locale: 'fr-FR', javaScriptEnabled: mode !== false });
    if (mode) await ctx.addInitScript(([c, p]) => { localStorage.setItem('profile', JSON.stringify(p)); localStorage.setItem('voeux', JSON.stringify(c)); localStorage.setItem('basket', JSON.stringify(c.slice(0, 3))); }, [codes, profil]);
    const p = await ctx.newPage(); p.on('pageerror', (e) => o.errs.push(ou + ' ' + e.message));
    await p.route('**/tile.openstreetmap.org/**', (q) => q.abort());
    if (mode === 'eteint') await p.route('**/static/app.js*', (q) => q.fulfill({ contentType: 'text/javascript', body: eteint }));
    await p.goto(base + u); await p.waitForSelector('#view :is(h1, [aria-level="1"])', { timeout: 30000 }).catch(() => o.bad.push(ou + ': no heading'));
    if (mode) { await p.waitForLoadState('networkidle').catch(() => {}); await p.waitForTimeout(/voeux|parcours|\/f\/|carte|\/s\//.test(u) ? 1500 : 500); }
    if (mode) await p.evaluate(() => document.querySelectorAll('details').forEach((d) => { d.open = true; }));
    await p.waitForTimeout(300);
    const r = await p.evaluate(`(() => { const UNITES = ${JSON.stringify(UNITES)}; ${mesure.toString()}; const r = mesure(); r.large = document.documentElement.scrollWidth;
      r.pied = [...document.querySelectorAll('footer a')].filter((x) => x.getBoundingClientRect().height < 43.5).length;
      r.muets = [...document.querySelectorAll('#view a[target="_blank"]')].filter((a) => !/nouvel onglet/i.test(a.textContent + a.getAttribute('aria-label') + a.getAttribute('aria-description'))).length;
      r.onglets = document.querySelectorAll('#view a[target="_blank"]').length; return r; })()`);
    if (mode === 'eteint') { o.sans += r.bad.length; await ctx.close(); continue; }
    o.lus++; o.n += r.n; if (!mode) o.sansJs++; else { o.onglets += r.onglets; if (r.muets) o.bad.push(ou + ': ' + r.muets + ' links open a new tab and do not say it'); }
    r.bad.forEach((x) => o.bad.push(ou + ': ' + x)); r.debut.forEach((x) => o.bad.push(ou + ': a block begins with the new space: ' + x));
    if (r.large > w) o.bad.push(ou + ': horizontal scroll ' + r.large); if (r.pied) o.bad.push(ou + ': ' + r.pied + ' footer links under 44 px');
    await ctx.close();
  } };
  await Promise.all([un(), un(), un()]);
  process.stdout.write(JSON.stringify(o)); await b.close();
})();
"""
GESTES = r"""
const { chromium } = require('playwright'); const fs = require('fs');
const [base, codes, profil] = JSON.parse(fs.readFileSync(process.argv[1], 'utf8')), NB = '\u00a0';
(async () => {
  const b = await chromium.launch(), o = { envois: [] };
  const ctx = await b.newContext({ viewport: { width: 1000, height: 800 }, permissions: ['clipboard-read', 'clipboard-write'], acceptDownloads: true });
  await ctx.addInitScript(([c, p]) => { if (!localStorage.getItem('profile')) { localStorage.setItem('profile', JSON.stringify(p)); localStorage.setItem('voeux', JSON.stringify(c)); } }, [codes, profil]);
  await ctx.route('**/tile.openstreetmap.org/**', (q) => q.abort());
  const p = await ctx.newPage(); o.errs = []; p.on('pageerror', (e) => o.errs.push(e.message)); p.on('request', (r) => o.envois.push(decodeURIComponent(r.url()) + (r.postData() || '')));
  const colle = () => p.evaluate(() => navigator.clipboard.readText());
  await p.goto(base + '/#/info/confidentialite'); await p.waitForFunction(() => /\u00a0:/.test(document.getElementById('view').textContent));
  const mot = await p.evaluate(() => { const e = [...document.querySelectorAll('#view p')].find((x) => /\u00a0:/.test(x.textContent)); getSelection().selectAllChildren(e); return e.textContent.match(/\S+\u00a0:/)[0]; });
  await p.keyboard.press('Control+C'); o.copie = await colle(); o.trouve = await p.evaluate((q) => { getSelection().removeAllRanges(); return window.find(q); }, mot.replace(NB, ' '));
  // Chromium 141 without a window finds nothing at all, not even a word on a bare page: there, « not found » says nothing of the site
  o.sait = await p.evaluate(() => { getSelection().removeAllRanges(); return window.find('Contact') || window.find('Parcoursup'); });
  const tape = 'moi : 20 places « ici » ?';
  await p.goto(base + '/#/projet'); const t = p.locator('textarea[data-pjt]').first(); await t.waitFor({ timeout: 30000 }); await t.fill(tape); await p.waitForTimeout(800);
  o.champ = await t.inputValue(); o.garde = await p.evaluate(() => localStorage.getItem('projet'));
  const fichier = async (d) => fs.readFileSync(await (await d).path(), 'utf8');
  const tl = p.locator('button', { hasText: /T.l.charger/ }).first(); if (await tl.count()) { const d = p.waitForEvent('download'); await tl.click(); o.brouillon = await fichier(d); }
  await p.reload(); await t.waitFor({ timeout: 30000 }); o.rouvert = await t.inputValue();
  await p.goto(base + '/#/portes-ouvertes'); const ics = p.locator('button[data-po-ics]'); await ics.first().waitFor({ state: 'attached', timeout: 30000 });
  await p.evaluate(() => document.querySelectorAll('#view details').forEach((d) => { d.open = true; }));
  for (let k = 0; k < 2; k++) { const d = p.waitForEvent('download'); await ics.nth(k).click(); o.ics = await fichier(d); await p.waitForTimeout(100); }
  o.pret = await p.evaluate(() => document.getElementById('po-count').textContent);
  await p.goto(base + '/#/s/' + encodeURIComponent('droit : 20 places ?')); await p.waitForSelector('#view h1'); await p.waitForTimeout(1500);
  o.adresse = decodeURIComponent(await p.evaluate(() => location.hash)); o.mots = await p.evaluate(() => [...document.querySelectorAll('#view input')].map((x) => x.value).join('|'));
  await p.goto(base + '/#/f/' + codes[0]); await p.waitForSelector('.fh-partager'); await p.waitForTimeout(1000); await p.click('.fh-partager'); await p.waitForTimeout(400); o.lien = await colle(); await p.waitForSelector('#view a.ct-link', { state: 'attached', timeout: 30000 });
 o.contacts = await p.evaluate(() => [...document.querySelectorAll('#view a.ct-link')].filter((a) => /^(tel:\+33\d{9}|mailto:[^?]+@[^?]+\?subject=)/.test(a.getAttribute('href'))).length);
  process.stdout.write(JSON.stringify(o)); await b.close();
})();
"""
VITESSE = r"""
const { chromium } = require('playwright'); const fs = require('fs');
const [base, codes, profil, js] = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
(async () => {
  const b = await chromium.launch(), o = {};
  for (const u of ['/#/voeux', '/formation/' + codes[0], '/#/glossaire', '/#/s/droit']) { const t = [];
    for (let k = 0; k < 3; k++) {
      const ctx = await b.newContext({ viewport: { width: 360, height: 800 }, isMobile: true });
      await ctx.addInitScript(([c, p]) => { window.passe = 0; window.lus = 0; localStorage.setItem('profile', JSON.stringify(p)); localStorage.setItem('voeux', JSON.stringify(c)); }, [codes, profil]);
      await ctx.route('**/tile.openstreetmap.org/**', (q) => q.abort());
      const p = await ctx.newPage(); await p.route('**/static/app.js*', (q) => q.fulfill({ contentType: 'text/javascript', body: js }));
      await (await ctx.newCDPSession(p)).send('Emulation.setCPUThrottlingRate', { rate: 4 });
      await p.goto(base + u); await p.waitForLoadState('networkidle').catch(() => {}); await p.waitForTimeout(1500);
      t.push(await p.evaluate(() => [window.passe, window.lus])); await ctx.close();
    }
    t.sort((x, y) => x[0] - y[0]); o[u] = [Math.round(t[0][0] * 10) / 10, t[0][1]];
  }
  process.stdout.write(JSON.stringify(o)); await b.close();
})();
"""
OBSERVE = "new MutationObserver((ms) => { for (const m of ms) m.addedNodes.forEach(contactLinks); })"


class Site:
    """One server for the three real checks."""

    def __init__(self, db: Path):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.base, self.db = f"http://127.0.0.1:{port}", db
        self.srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "error"], cwd=str(ROOT),
                                    env={**os.environ, "SUPTRACKER_DB": str(db)}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def __enter__(self):
        for _ in range(180):
            try:
                urllib.request.urlopen(self.base + "/api/meta", timeout=5).read()
                break
            except OSError:
                time.sleep(0.5)
        import duckdb
        con = duckdb.connect(str(self.db), read_only=True)
        try:
            self.codes = [con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
                AND fili = ? ORDER BY acc_tot DESC, cod_aff_form LIMIT 1""", [f]).fetchone()[0] for f in ("Licence", "BTS", "BUT", "CPGE", "PASS")]
        finally:
            con.close()
        return self

    def __exit__(self, *_):
        self.srv.terminate()
        self.srv.wait(timeout=20)


def reel(c: Ctx) -> bool:
    return bool(c.browser and c.real and c.db and playwright())


@check("IN4 browser, the real site at 320 and 360 px, with and without JavaScript: no bad break, no horizontal scroll, 0 JS errors")
def in4(c: Ctx):
    if not reel(c):
        return True, "browser check skipped (--browser with the real warehouse)"
    with Site(c.db) as s:
        pages = ["/", "/#/recherche", "/#/s/droit", f"/#/f/{s.codes[0]}", "/#/profil", "/#/voeux", "/#/compare", "/#/parcours", "/#/metiers/MET.561", "/#/info/aide",
                 "/#/info/confidentialite", "/#/calendrier", "/#/chiffres", "/#/glossaire", "/#/premiere", "/#/reorientation", f"/formation/{s.codes[1]}", "/diplomes", "/lps", "/mentions-legales"]
        sans = ["/", f"/formation/{s.codes[0]}", "/diplomes", "/lps", "/observatoire", "/robustesse", "/aide", "/confidentialite", "/kit", "/metier/MET.561"]
        eteint = c.js.replace("function insecNode(n) {", "function insecNode(n) { return;", 1)
        o = node_json(VISITE, s.base, s.codes, PROFIL, UNITES, pages, sans, eteint, timeout=900)
    bad = o["bad"] + [f"JS error: {e}" for e in o["errs"]]
    if o["lus"] != 2 * (len(pages) + len(sans)) or o["n"] < 3000 or o["sans"] < 100 or o["onglets"] < 60:
        bad.append(f"the measure proves nothing: {o['lus']} pages, {o['n']} places, {o['sans']} bad breaks with the rule off, {o['onglets']} links to a new tab")
    return not bad, [len(bad), *bad[:6]] if bad else f"{o['lus']} pages read, {o['n']} places, 0 bad break ({o['sans']} with the rule off, at 360 px)"


@check("IN5 browser, the real site: copy, search in the page, typed words, files, addresses and what is sent keep ordinary spaces")
def in5(c: Ctx):
    if not reel(c):
        return True, "browser check skipped (--browser with the real warehouse)"
    with Site(c.db) as s:
        o = node_json(GESTES, s.base, s.codes, PROFIL, timeout=300)
    tape, bad = "moi : 20 places « ici » ?", [f"JS error: {e}" for e in o["errs"]]
    for k in ("copie", "champ", "garde", "brouillon", "rouvert", "ics", "adresse", "mots", "lien"):
        if NB in (o.get(k) or ""):
            bad.append(f"{k}: a non-breaking space got out")
    if any(NB in x for x in o["envois"]):
        bad.append(f"sent to the server: {[x for x in o['envois'] if NB in x][:1]}")
    if " :" not in o["copie"] or o["sait"] and not o["trouve"]:
        bad.append(f"copied {o['copie'][:60]!r}, found {o['trouve']}")
    if o["champ"] != tape or o["rouvert"] != tape or tape not in (o["garde"] or "") or tape not in (o.get("brouillon") or ""):
        bad.append("the student's draft changed")
    if o["pret"].count("Fichier prêt") != 1 or "BEGIN:VEVENT" not in o["ics"]:
        bad.append(f"« Fichier prêt »: {o['pret'][:200]}")
    if o["adresse"] != "#/s/droit : 20 places ?" and "droit" not in o["adresse"] + o["mots"]:
        bad.append(f"the search: {o['adresse']} {o['mots']}")
    if not o["lien"].startswith("http") or not o["contacts"]:
        bad.append(f"the shared link {o['lien'][:60]!r}, {o['contacts']} contact links")
    return not bad, bad[:5] or f"{len(o['envois'])} requests, {o['contacts']} contact links{'' if o['sait'] else '; this browser cannot search in a page: not read'}"


@check("IN6 browser, the real site: under 50 ms of script per page on a processor slowed four times")
def in6(c: Ctx):
    if not reel(c):
        return True, "browser check skipped (--browser with the real warehouse)"
    if c.js.count(OBSERVE) != 1 or c.js.count("\nfunction insecNode(n) {\n") != 1:
        return False, "the observer is not where this check times it"
    js = c.js.replace(OBSERVE, OBSERVE.replace("for (const m of ms) m.addedNodes.forEach(contactLinks);",
                                               "const d = performance.now(); for (const m of ms) m.addedNodes.forEach(contactLinks); window.passe += performance.now() - d;"))
    js = js.replace("\nfunction insecNode(n) {\n", "\nfunction insecNode(n) { window.lus++;\n")
    with Site(c.db) as s:
        o = node_json(VITESSE, s.base, s.codes, PROFIL, js, timeout=300)
    bad = [f"{u}: {ms} ms" for u, (ms, n) in o.items() if ms > 50] + [f"{u}: only {n} texts" for u, (ms, n) in o.items() if n < 100]
    return not bad, bad or "; ".join(f"{u} {ms} ms for {n} texts" for u, (ms, n) in o.items())


# ------------------------------------------------------------------ IN7 seeded bugs: (kind, what, old, new, the reading that must see it)
MUTANTS = [
    ("rule", "« ; » forgotten in the browser", "(?=[:;?!»%€↗])/g", "(?=[:?!»%€↗])/g", "browser: '« oui » ; « non » !'"),
    ("rule", "thousands without their left guard glue « 2026 128 »", r"/(^|[^\d.,])(\d{1,3}(?: \d{3})+)(?!\d)/g", r"/(^|)(\d{1,3}(?: \d{3})+)(?!\d)/g", "'en 2026 128 lycéens'"),
    ("rule", "a sign without a space before it is treated (an address)", r"s.replace(/[ \n\t]+(?=[:;?!»%€↗])/g", r"s.replace(/[ \n\t]*(?=[:;?!»%€↗])/g", "'https://a.b/c?d=1'"),
    ("rule", "« 20 placement » read as places", r"(?![\p{L}\d]))/gu", ")/gu", "'20 placement'"),
    ("rule", "the quick refusal forgets the counted nouns", r"|\d[ \n\t]+[\dkmhapevcfbljs]/;", "/;", "refused before being read"),
    ("rule", "« the space after « » forgotten", r'.replace(/«[ \n\t]+/g, "«\u00a0")', "", "browser: '« oui »'"),
    ("seo_rule", "the server forgets « ↗ »", "(?=[:;?!»%€↗])", "(?=[:;?!»%€])", "server: 'Fiche Parcoursup ↗'"),
    ("seo_rule", "the server counts no vœux", "|vœux?|admis|", "|admis|", "server: '10 vœux et 1 vœu'"),
    ("page", "the body is no longer treated", "m.group(1) + insecables(body) + m.group(2)", "m.group(1) + body + m.group(2)", "piege: 13 spaces still open a line"),
    ("page", "the head is treated too", "lambda _m: head, shell", "lambda _m: insecables(head), shell", "outside the page's own content"),
    ("page", "the whole page is treated", "    return out\n\n\ndef annees_txt", "    return insecables(out)\n\n\ndef annees_txt", "outside the page's own content"),
    ("page", "the tags are treated", "    for i, x in enumerate(re.split(r\"(<[^>]*>)\", body)):\n        if i % 2:", "    for i, x in enumerate(re.split(r\"(<[^>]*>)\", body)):\n        x = insec(x)\n        if i % 2:", "piege: a tag or an attribute changed"),
    ("page", "fields and code are treated", '_NB_MUET = {"script", "style", "textarea", "select", "option", "svg", "code", "pre"}', "_NB_MUET = set()", "piege: a field, a script"),
    ("page", "the screen reader's texts are treated", r'''\sclass=(["'])(?:[^"']*\s)?sr-only[\s"']|''', "", "piege: a field, a script"),
    ("page", "a class that only looks like sr-only", r'''(?:[^"']*\s)?sr-only[\s"']''', r'''[^"']*sr-only''', "piege: 1 spaces still open a line"),
    ("page", "the first closing tag of the same name reopens the rule", "n += -1 if m[1] else 1", "n = 0 if m[1] else 1", "piege: a field, a script"),
    ("page", "a field that never closes silences the rest", "and m[2].lower() not in _NB_VIDE", "", "spaces still open a line"),
    ("web", "the skip list emptied", 'const NB_SKIP = ".sr-only,script,style,textarea,select,option,svg,code,pre,[contenteditable],[data-ct-non]";', 'const NB_SKIP = "x-rien";', "co"),
    ("web", "the screen reader's texts are treated", 'const NB_SKIP = ".sr-only,', 'const NB_SKIP = "', "sr"),
    ("web", "a text added alone is not read", "if (root.nodeType === 3) { insecNode(root); ctNode(root); return; }", "if (root.nodeType === 3) { ctNode(root); return; }", "tard"),
    ("web", "links and buttons are left out", "n.parentElement.closest(NB_SKIP)", "n.parentElement.closest(`${NB_SKIP},a,button`)", "a1"),
    ("web", "what is drawn later is not read", "for (const m of ms) m.addedNodes.forEach(contactLinks);", "", "neuf"),
    ("web", "a text is written again when nothing changed", "if (s !== v) n.nodeValue = s;", "n.nodeValue = s;", "ecrits"),
    ("web", "a phone number is no longer a link", "{ insecNode(n); if (/@|\\d\\d/.test(n.nodeValue)) todo.push(n); }", "insecNode(n);", "liens"),
    ("web", "« nouvel onglet » is not said", '''a.setAttribute("aria-description", "S'ouvre dans un nouvel onglet");''', "void 0;", "onglet"),
    ("web", "a link of the site says it too", """'a[target="_blank"]:not([aria-description])'""", "'a:not([aria-description])'", "onglet"),
    ("web", "said twice", "if (!/nouvel onglet/i.test(", "if (true || !/nouvel onglet/i.test(", "onglet"),
    ("web", "a description written by hand is lost", ":not([aria-description])').forEach", "').forEach", "onglet"),
    ("css", "the footer's links 24 px high on a phone", "footer .legal-links a { min-height: 44px; min-width: 44px; }", "", "pied"),
    ("css", "the footer grows on a computer too", "@media screen and (max-width: 720px) { footer { margin-top: 12px;", "@media screen { footer { margin-top: 12px;", "piedLarge"),
]


@check("IN7 mutation test: every seeded bug is caught by the reading meant for it (--browser for what only it sees)")
def in7(c: Ctx):
    if not NODE:
        return True, "skipped (node not installed)"
    missed, corps, web = [], pages_locales(), {}
    for kind, nom, a, b, vu in MUTANTS:
        src = {"rule": c.js, "web": c.js, "css": c.css, "seo_rule": c.seo, "page": c.seo}[kind]
        i = src.index("def insecables(") if kind == "page" and "_NB_MUET =" not in a else src.index("const NB_SKIP") if kind == "rule" else 0
        if src[i:].count(a) < 1:
            missed.append(f"{nom}: anchor gone")
            continue
        m = src[:i] + src[i:].replace(a, b, 1)
        if kind in ("web", "css"):
            web[nom] = ([script_page(m), c.css] if kind == "web" else [script_page(c.js), m], vu)
            continue
        bad = regle_bad(m, c.seo, corpus() if "refused" in vu else []) if kind == "rule" else regle_bad(c.js, m, []) if kind == "seo_rule" else page_bad(m, c.html, corps)
        if not any(vu in x for x in bad):
            missed.append(f"{nom}: {bad[:3]}")
    n, reste = len(MUTANTS) - len(web), f"; {len(web)} more skipped (--browser)"
    if c.browser and playwright():
        n, reste = len(MUTANTS), ""
        res = node_json(CRAFTED, {k: v[0] for k, v in web.items()}, FIXTURE, timeout=300)
        missed += [f"{k}: {ecarts(res[k])}" for k, (_, vu) in web.items() if vu not in ecarts(res[k])]
    # the two lines that take the old message away read the space the page now holds
    avant = "12 dates à venir." + NB + "Fichier prêt" + NB + ": ouvrez-le."
    motifs = re.findall(r'textContent\.replace\((/[^/]*Fichier prêt[^/]*/), ""\)', c.js)
    if len(motifs) != 2 or any(re.sub(x.strip("/"), "", avant) != "12 dates à venir." for x in motifs) or re.sub(r" Fichier prêt : .*$", "", avant) != avant:
        missed.append(f"« Fichier prêt » piles up: {motifs}")
    return not missed, missed[:6] or f"{n} seeded bugs caught{reste}"


@check("IN8 docs: README section")
def in8(c: Ctx):
    return "redteam_insecables.py" in (ROOT / "README.md").read_text(), "README"


def run(db: Path | None = None, real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(db, real, browser), []
    for f in CHECKS:
        if checks and f.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = f(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": f.check_name, "ok": bool(ok), "detail": detail})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run(Path(a.db), a.real, a.browser or a.real, set(a.checks.split(",")) - {""} or None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n     " + str(r["detail"])[:3000])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
