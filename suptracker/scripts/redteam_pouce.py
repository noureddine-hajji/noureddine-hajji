"""Red team of the 44 px targets on a phone (audit 12, lot 3 [f], 28 December 2026).

    python scripts/redteam_pouce.py [--real] [--browser] [--db data/suptracker.duckdb]

PO1 the rules live inside the phone query of a screen (never on paper), and none of them names the footer or the links inside a sentence
PO2 (--browser) at 320, 360 and 390 px, on twenty-six pages: a finger 21 px above or below the middle of each target, at its start and near its end, still
    opens THAT target (measured by what the browser answers at the point, never by the CSS), and its words are drawn (12 px or more); every
    other control still answers at its own middle and near its corners, so no invisible zone lies over a neighbour; the page is not longer by
    more than GAGNE px than without the rules; the zoom of the map is 44 px although leaflet.css is read after ours; 0 JS error, no horizontal scroll
PO3 (--browser) at 721 px, with and without the rules: every element of six pages keeps its box, and « Ma liste en une page » its button and its link on one line
PO4 (--browser) every seeded bug is caught by PO2 or PO3, in the browser
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import redteam_clavier_tel as K  # noqa: E402  (the server and the runner are shared)

CHECKS = []
MARK = "/* audit 12, lot 3 [f]"
# what must be 44 px, page by page: selector -> the fewest that must be seen (a page that loads nothing proves nothing)
GAGNE = 160        # px a page may win at most (six services of 21 px on « Se faire aider », the lines of links under the title of a fiche)
CIBLES = {"/#/f/10": {".brand": 1, ".fhead-links > a": 2, ".report-link > a": 1, "table.stack td > a:first-child:has(+ .muted.small)": 1},
          "/#/interets": {".liens-rang > a": 2},
          "/#/une-page": {".liens-rang > a": 1},
          "/#/diplome/but/carrieres-juridiques": {"a.lien-seul": 1, "table.stack td > a:only-child": 8},
          "/#/evolution/10": {"a.lien-seul": 1},
          "/#/metiers": {".liens-rang > a": 2},
          "/#/metiers-apres": {".ap-modes button": 2},
          "/#/metiers-apres/licence-droit": {".ap-modes button": 2, ".ap-t": 5},
          "/#/calendrier": {".liens-rang > a": 1, "a.lien-seul": 5},
          "/#/info/contact": {"input[type=email]": 1},
          "/#/reorientation": {".next-steps li > a": 2, ".liens-rang > a": 6, "table.stack td > a:first-child:has(+ .muted.small)": 5},
          "/#/selectivite": {"table.stack td > a:first-child:has(+ .muted.small)": 5},
          "/#/metiers/MET.902": {".pa-f-main > a:first-child": 3, ".pa-f-main .tip": 3, "a.lien-seul": 5},
          "/#/chiffres": {".chiffres-list li > a": 4},
          "/#/apres-juin": {".aj-voeux li > a": 2, ".liens-rang > a": 2},
          "/#/projet": {"a.lien-seul": 1},
          "/#/accompagner": {".liens-desc li > a": 4},
          "/#/adresse-inconnue": {".liens-rang > a": 2},
          "/#/carte": {"a.rc-title": 5, ".leaflet-control-zoom a": 2},
          "/#/voeux": {".liens-rang > a": 5, ".jury-detail td > a": 1, "table.stack td > a:first-child:has(+ .muted.small)": 2},
          "/#/profil": {"label.pf-check": 1},
          "/#/diplomes": {".dp-list li > a": 20},
          "/#/academie/lille": {".dp-list li > a": 30, "a.lien-seul": 1, ".liens-desc li > a": 1},
          "/#/info/aide": {".aide-adulte li > a": 3, ".aide-financer li > a": 2, "a.lien-seul": 6},
          "/#/": {".liens-rang > a": 3, "a.lien-seul": 1},
          "/#/parcours": {".brand": 1, "#view h2 .tip": 2}}


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


@check("PO1 the rules live in the phone query of a screen only and leave the footer and the sentences alone")
def po1(c: K.Ctx):
    bad = []
    bloc = c.css[c.css.index(MARK):]
    bloc = bloc[:bloc.index("\n}\n") + 3]
    corps = re.sub(r"/\*.*?\*/", "", bloc, flags=re.S).strip()
    if not corps.startswith("@media screen and (max-width: 720px) {") or corps.count("@media") != 1:
        bad.append("rules outside the phone query")
    for mot in ("footer", "legal-links", "#view a", "p a", "p > a"):
        if mot in corps:
            bad.append(("named", mot))
    if ".carte-osm.leaflet-container .leaflet-control-zoom a { width: 44px; height: 44px;" not in c.css:
        bad.append("the zoom rule is no stronger than leaflet.css, read after it")
    return not bad, str(bad)[:500]


BROWSER = r"""
const { chromium } = require('playwright'), fs = require('fs');
(async () => {
  const [base, css, cibles, larges] = process.argv.slice(2), C = JSON.parse(cibles), browser = await chromium.launch(), out = [];
  const todo = JSON.parse(larges).flatMap((w) => Object.keys(C).map((u) => [w, u]));
  const un = async () => { while (todo.length) {
    const [w, u] = todo.shift(), ctx = await browser.newContext({ viewport: { width: w, height: 844 }, isMobile: true, hasTouch: true });
    await ctx.addInitScript(() => { localStorage.setItem('voeux', '["10","11"]');
      localStorage.setItem('profile', JSON.stringify({ statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'b', moyenne: 14.6, academie: 'Lyon' })); });
    const page = await ctx.newPage(), errs = []; page.on('pageerror', (e) => errs.push(String(e)));
    await page.route('**/tile.openstreetmap.org/**', (q) => q.abort());
    await page.route('**/static/style.css*', (q) => q.fulfill({ contentType: 'text/css', body: fs.readFileSync(css, 'utf8') }));
    await page.goto(base + u);
    for (const [s, n] of Object.entries(C[u])) await page.waitForFunction(([s, n]) => document.querySelectorAll(s).length >= n, [s, n], { timeout: 60000 }).catch(() => {});
    if (u === '/#/carte') { await page.evaluate(() => document.getElementById('carte-osm').scrollIntoView()); await page.waitForSelector('.leaflet-control-zoom a', { timeout: 20000 }).catch(() => {}); }
    await page.waitForTimeout(700);
    const gagne = await page.evaluate(() => {      // the height with the rules, then without them (folds closed, as the student sees the page)
      const h = document.documentElement.scrollHeight, f = [...document.styleSheets].find((x) => (x.href || '').includes('/static/style.css'));
      const i = [...f.cssRules].findIndex((x) => x.media && x.cssText.includes('.lien-seul')); if (i < 0) return null;
      const t = f.cssRules[i].cssText; f.deleteRule(i); const h0 = document.documentElement.scrollHeight; f.insertRule(t, i); return h - h0; });
    const r = await page.evaluate((sels) => {
      const S = 'a[href], button, summary, input, select, label', q = (e) => (e.textContent || e.name || '').trim().slice(0, 34) + ' <' + (e.className || e.tagName) + '>';
      document.querySelectorAll('.tabbar, .pf-saved, .top').forEach((e) => { if (['fixed', 'sticky'].includes(getComputedStyle(e).position)) e.style.position = 'static'; });
      const vus = {}, courts = [], couverts = []; let points = 0, seuls = 0;
      const voir = (e) => { e.scrollIntoView({ block: 'center', behavior: 'instant' }); return e.getBoundingClientRect(); };
      const dessine = (e) => { const st = getComputedStyle(e), m = document.createRange(); m.selectNodeContents(e); const w = m.getBoundingClientRect(), b = e.getBoundingClientRect(); let n = e, fond = '';
        for (; n && n.nodeType === 1; n = n.parentElement) { const c = getComputedStyle(n); if (parseFloat(c.opacity) < .75) return false; if (!fond && !/^rgba\(.*, 0\)$|transparent/.test(c.backgroundColor)) fond = c.backgroundColor; }
        return parseFloat(st.fontSize) >= 11.5 && !/^rgba\(.*, 0\)$/.test(st.color) && st.color !== fond && !(st.overflow !== 'visible' && w.width > b.width + 1); };
      const a = (x, y) => { const t = document.elementFromPoint(x, y); return t && t.closest(S); };
      const a0 = [...document.querySelectorAll('#view details:not([open]) > summary')].filter((e) => e.checkVisibility()).slice(0, 40);      // a fold, before it opens
      for (const e of a0) { voir(e); const b = e.getBoundingClientRect(), x = b.left + Math.min(b.width / 2, 12); for (const d of [-21, 21]) { const k = a(x, (b.top + b.bottom) / 2 + d); if (k !== e) courts.push(q(e) + ' closed and short ' + d); } }
      document.querySelectorAll('#view details').forEach((d) => { d.open = true; });
      for (const s of Object.keys(sels)) {
        const es = [...document.querySelectorAll(s)].filter((e) => e.checkVisibility()); vus[s] = es.length;
        for (const e of es.slice(0, 40)) { voir(e); const l = [...e.getClientRects()], n = l.length - 1;
          if (e.textContent.trim() && !dessine(e)) courts.push(q(e) + ' words not drawn');
          if (!l.length) continue;
          if (e.matches('a.lien-seul, .dp-list a, .chiffres-list a, .liens-desc a, .aj-voeux a, .pa-f-main > a, table.stack a, .liens-rang > a, .fhead-links > a') && !e.matches('.leaflet-control-zoom a')) {      // by keyboard: a ring, around the words only, and nothing moves
            const h = document.documentElement.scrollHeight; e.focus({ focusVisible: true, preventScroll: true }); const f = getComputedStyle(e), haut = e.getClientRects()[0].height;
            if (!e.matches(':focus-visible') || f.outlineStyle === 'none' || parseFloat(f.outlineWidth) < 2) courts.push(q(e) + ' no ring');
            else if (f.display === 'inline' && haut > parseFloat(f.fontSize) * 1.7) courts.push(q(e) + ' a ring over the lines around');
            const o = parseFloat(f.outlineOffset), b = e.getBoundingClientRect(), z = document.createRange(); z.selectNodeContents(e); const t = z.getBoundingClientRect();
            if (t.left < b.left - o - 1 || t.right > b.right + o + 1 || t.top < b.top - o - 1 || t.bottom > b.bottom + o + 1) courts.push(q(e) + ' a ring through its words');
            if (document.documentElement.scrollHeight !== h) courts.push(q(e) + ' the page moves under the focus');
            e.blur(); }
          const bas = e.matches('.pa-f-main .tip') ? [-9, 33] : [-21, 21];      // the « i » of a badge answers lower: the name is just above
          // the start of the first line and the end of the last one, each over 44 px (a link on two lines is higher: its other half is itself)
          for (const [b, x] of [[l[0], l[0].left + Math.min(l[0].width / 2, 12)], [l[n], l[n].right - Math.min(l[n].width / 2, 12)]])
            for (const d of bas) { const k = a(x, (b.top + b.bottom) / 2 + d); if (k !== e && !(k && e.contains(k))) courts.push(q(e) + ' ' + d + ' -> ' + (k ? q(k) : 'nothing')); } } }
      for (const e of document.querySelectorAll('#view :is(' + S + ')')) {
        if (!e.checkVisibility({ visibilityProperty: true }) || e.closest('.leaflet-container, .sr-only') || e.matches('.sr-only')) continue;
        voir(e);
        for (const b of e.getClientRects()) { if (b.width < 3 || b.height < 3) continue;
          for (const [fx, fy] of [[.5, .5], [.15, .12], [.85, .88], [.12, .88], [.88, .12]]) { const x = b.left + b.width * fx, y = b.top + b.height * fy; if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) continue;
            points++; const k = a(x, y); if (k && k !== e && !e.contains(k) && !k.contains(e)) couverts.push(q(e) + ' under ' + q(k)); } } }
      // a link that is the whole of its cell, line or paragraph, or one of a line of links (« A · B »), whatever its name: never short, unless written here
      const SEULS = '.pin, .leaflet-container *, .po-pour *, .po-e *';
      for (const e of document.querySelectorAll('#view :is(td, li, p) > a[href]')) {
        if (!e.checkVisibility() || e.matches(SEULS) || e.closest('.sr-only') || [...e.parentElement.childNodes].some((n) => !(n.nodeType === 1 && n.matches('a[href], .sr-only')) && !/^[\s·]*$/.test(n.textContent))) continue;
        voir(e); const l = [...e.getClientRects()].filter((b) => b.width > 2); if (!l.length) continue; seuls++;
        for (const [b, d] of [[l[0], -21], [l[l.length - 1], 21]]) { const k = a(b.left + Math.min(b.width / 2, 12), (b.top + b.bottom) / 2 + d); if (k !== e && !(k && e.contains(k))) courts.push(q(e) + ' alone and short ' + d); } }
      for (const e of document.querySelectorAll('.liens-rang > *, .fhead-links > *')) if (e.checkVisibility() && e.textContent.trim() && !dessine(e)) courts.push(q(e) + ' words not drawn');      // « font-size: 0 » on the line: whoever stands in it must get its size back
      for (const e of document.querySelectorAll('#view .liens-rang > button')) { if (!e.checkVisibility()) continue;      // a border needs air under the control above
        const p = e.parentElement.previousElementSibling, haut = p && p.getBoundingClientRect(); if (haut && haut.height && e.getBoundingClientRect().top - haut.bottom < 8) courts.push(q(e) + ' touches what is above'); }
      return { vus, courts, seuls, couverts, points, large: document.documentElement.scrollWidth - document.documentElement.clientWidth };      // never innerWidth: on an emulated phone it grows with the page
    }, C[u]);
    out.push({ w, u, errs, gagne, ...r }); await ctx.close();
  } };
  await Promise.all([un(), un(), un()]);
  console.log(JSON.stringify(out)); await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def sortie(r) -> list:
    """What the browser measured. A browser that broke down measured nothing: it stops the check, it is never a bug caught."""
    if r.returncode:
        raise RuntimeError("the browser broke down: " + r.stderr[-400:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def lire(base: str, css: str, cibles: dict = CIBLES, larges=(320, 360, 390)) -> list[dict]:
    with tempfile.TemporaryDirectory() as d:
        js, f = Path(d) / "p.js", Path(d) / "style.css"
        js.write_text(BROWSER, encoding="utf-8")
        f.write_text(css, encoding="utf-8")
        r = subprocess.run([shutil.which("node"), str(js), base, str(f), json.dumps(cibles), json.dumps(larges)], capture_output=True, text=True, timeout=900, cwd=str(ROOT))
    return sortie(r)


LENT = "too few targets seen"            # a page still loading says it too: enough to refuse the site, not to count a seeded bug as caught


def fautes(mesures, cibles: dict = CIBLES) -> list:
    bad = []
    for m in mesures:
        ou = (m["w"], m["u"])
        peu = {s: m["vus"].get(s) for s, n in cibles[m["u"]].items() if (m["vus"].get(s) or 0) < n}
        if peu or not m["points"]:
            bad.append((ou, LENT, peu, m["points"]))
        if m["courts"]:
            bad.append((ou, "under 44 px", len(m["courts"]), m["courts"][:3]))
        if m["couverts"]:
            bad.append((ou, "a zone over a neighbour", len(m["couverts"]), sorted(set(m["couverts"]))[:3]))
        if m["gagne"] is None or m["gagne"] > GAGNE:
            bad.append((ou, "a longer page", m["gagne"]))
        if m["errs"] or m["large"] > 1:
            bad.append((ou, "errors or horizontal scroll", m["errs"][:2], m["large"]))
    return bad


@check("PO2 (--browser) at 320, 360 and 390 px, twenty-six pages: 44 px under the finger, no zone over a neighbour, no longer page")
def po2(c: K.Ctx):
    if not c.browser or not shutil.which("node"):
        return True, "skipped (no --browser)"
    srv, base = K.server(c.db)
    try:
        mes = lire(base, c.css)
    finally:
        srv.terminate()
    bad = fautes(mes)
    return not bad, str(bad)[:1500] if bad else f"{sum(m['points'] for m in mes)} points, {sum(sum(m['vus'].values()) for m in mes)} targets, longest gain {max(m['gagne'] for m in mes)} px"


BOITES = r"""
const { chromium } = require('playwright'), fs = require('fs');
(async () => {
  const [base, ...css] = process.argv.slice(2), browser = await chromium.launch(), out = [];
  const pages = ['/#/', '/#/f/10', '/#/diplomes', '/#/metiers/MET.902', '/#/reorientation', '/#/une-page'];
  await Promise.all(css.map(async (f, i) => { out[i] = {};
    const ctx = await browser.newContext({ viewport: { width: 721, height: 900 }, reducedMotion: 'reduce' });
    await ctx.addInitScript(() => { localStorage.setItem('voeux', '["10","11"]');
      localStorage.setItem('profile', JSON.stringify({ statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'b', moyenne: 14.6, academie: 'Lyon' })); });
    for (const u of pages) { const page = await ctx.newPage();
      await page.route('**/static/style.css*', (q) => q.fulfill({ contentType: 'text/css', body: fs.readFileSync(f, 'utf8') }));
      await page.goto(base + u); await page.waitForSelector(u === '/#/une-page' ? '#up-print' : '#view h1', { timeout: 60000 }); await page.waitForLoadState('networkidle'); await page.waitForTimeout(500);
      out[i][u] = await page.evaluate(() => [...document.querySelectorAll('.top *, #view *')].filter((e) => e.checkVisibility()).map((e) => { const b = e.getBoundingClientRect();
        return e.tagName + '.' + (e.getAttribute('class') || '') + ' ' + [b.left, b.top, b.width, b.height].map(Math.round).join(' '); }));
      if (u === '/#/une-page') out[i][u].push(await page.evaluate(() => { const y = (s) => { const b = document.querySelector(s).getBoundingClientRect(); return b.top + b.height / 2; }; return Math.abs(y('#up-print') - y('.up-head p.no-print a')) < 12 ? 'one line' : 'two lines'; }));
      await page.close(); } }));
  console.log(JSON.stringify(pages.map((u) => [u, out[0][u].length, out[0][u].filter((x, i) => x !== out[1][u][i]).slice(0, 3), out[1][u].length, out[0][u].includes('two lines')])));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def sans(css: str) -> str:
    """The stylesheet without the phone rules (whatever follows their mark, to the end of their block and of what was slipped after it)."""
    return css[:css.index(MARK)]


def bougent(base: str, css: str) -> list:
    """The pages of which an element moves at 721 px because of the rules."""
    with tempfile.TemporaryDirectory() as d:
        fs = [Path(d) / n for n in ("p.js", "avec.css", "sans.css")]
        for f, t in zip(fs, (BOITES, css, sans(css))):
            f.write_text(t, encoding="utf-8")
        r = subprocess.run([shutil.which("node"), str(fs[0]), base, str(fs[1]), str(fs[2])], capture_output=True, text=True, timeout=600, cwd=str(ROOT))
    return [x for x in sortie(r) if x[1] < 40 or x[2] or x[1] != x[3] or x[4]]


@check("PO3 (--browser) at 721 px every element keeps its box, the button and the link of a list in one page their line")
def po3(c: K.Ctx):
    if not c.browser or not shutil.which("node"):
        return True, "skipped (no --browser)"
    srv, base = K.server(c.db)
    try:
        bad = bougent(base, c.css)
    finally:
        srv.terminate()
    return not bad, str(bad)[:600]


ZONE = "top: min(0px, calc(50% - 22px)); bottom: min(0px, calc(50% - 22px)); }"


def mutants(css):
    """(page, or None for PO3; name; stylesheet)"""
    m, padding = K.m_, "position: relative; padding-block: 12.5px; }"
    yield "/#/carte", "the zoom of the map back to 30 px", m(css, ".carte-osm.leaflet-container .leaflet-control-zoom a {", ".carte-osm .leaflet-control-zoom a {")
    yield "/#/carte", "a card's title without its zone", m(css, "  .brand::after, a.rc-title::before {", "  .brand::after {")
    yield "/#/carte", "the zone of a title 24 px wide", m(css, 'position: absolute; left: 0; right: 0; ' + ZONE, 'position: absolute; left: 0; width: 24px; ' + ZONE)
    yield "/#/voeux", "a formation of the list without its padding", m(css, ":has(+ .muted.small) { " + padding, ":has(+ .muted.small) { position: relative; }")
    yield "/#/voeux", "a zone over the neighbours", m(css, ":has(+ .muted.small) { " + padding, ":has(+ .muted.small) { position: relative; padding-block: 60px; }")
    yield "/#/selectivite", "a boxed link that pushes the names under their label", m(css, ":has(+ .muted.small) { " + padding, ":has(+ .muted.small) { display: inline-flex; align-items: center; min-height: 44px; }")
    yield "/#/diplome/but/carrieres-juridiques", "the formations of a diploma at 22 px", m(css, "  table.stack td > a:only-child { " + padding + "\n", "")
    yield "/#/diplome/but/carrieres-juridiques", "the ring of a formation of a diploma over the lines around", m(css, " table.stack td > a:only-child:focus-visible,", "")
    yield "/#/f/10", "the logo at 36 px", m(css, "  .brand::after, a.rc-title::before", "  a.rc-title::before")
    yield "/#/f/10", "the links under the title at 21 px", m(css, "  .fhead-links > a, .report-link > a,", "  .report-link > a,")
    yield "/#/parcours", "an « i » whose zone lies over the next « i »", m(css, "  .tip + .tip { margin-left: 26px; }", "")
    yield "/#/diplomes", "the diplomas at 21 px", m(css, "  .dp-list li > a, ", "  ")
    yield "/#/metiers/MET.902", "the formations of a job at 21 px", m(css, ", .pa-f-main > a:first-child {", " {")
    yield "/#/chiffres", "the index of the figures at 21 px", m(css, ".chiffres-list li > a:first-child, ", "")
    yield "/#/projet", "a link alone on its line at 21 px", m(css, ".lien-seul { position: relative; padding-block: 14px; }", ".lien-seul { position: relative; }")
    yield "/#/profil", "the boxes of « Mon profil » at 32 px", m(css, "justify-content: center; min-height: 44px; }      /* a column", "justify-content: center; }      /* a column")
    yield "/#/info/aide", "the services at 21 px", m(css, ".aide-adulte, .aide-financer) li", ".aide-rien) li")
    yield "/#/", "the links of the home page at 39 px", m(css, ".report-link > a, .liens-rang > a, ", ".report-link > a, ")
    yield "/#/", "the links of the home page not drawn", m(css, ".liens-rang > a { font-size: var(--fs-sm);", ".liens-rang > a { min-width: 60px;")
    yield "/#/", "the links of the home page transparent", m(css, ".liens-rang > a { font-size: var(--fs-sm);", ".liens-rang > a { color: transparent; font-size: var(--fs-sm);")
    yield "/#/metiers/MET.902", "the « i » of a job page at 40 px", m(css, "  .pa-f-main .tip {", "  .pa-f-main .tip::before { inset: 0 -14px -20px !important; }\n  .pa-f-main .tip {")
    yield "/#/info/aide", "a service for students at 21 px", m(css, ".lien-seul { position: relative; padding-block: 14px; }", ".lien-seul { position: relative; }")
    rang = ".liens-rang > a { font-size: var(--fs-sm);"
    yield "/#/", "the links of the home page at no opacity", m(css, rang, ".liens-rang > a { opacity: 0; font-size: var(--fs-sm);")
    yield "/#/", "the links of the home page in the colour of the page", m(css, rang, ".liens-rang > a { color: var(--bg) !important; font-size: var(--fs-sm);")
    yield "/#/diplomes", "the names of the diplomas cut", css + "\n.dp-list li > a { display: inline-block; max-width: 60px; overflow: hidden; white-space: nowrap; }\n"
    yield "/#/voeux", "the links of the share card at 21 px", m(css, ".report-link > a, .liens-rang > a, ", ".report-link > a, ")
    yield "/#/diplomes", "no ring for the keyboard", css + "\n.dp-list a:focus-visible { outline: none !important; }\n"
    yield "/#/selectivite", "a ring over the lines around", m(css, ", table.stack td > a:first-child:has(+ .muted.small):focus-visible { padding-block: 0; }", " { padding-block: 0; }")
    yield "/#/", "a ring through the words", css + "\n.liens-rang > a:focus-visible { outline-offset: -8px; }\n"
    yield "/#/", "a line of links wider than the page", m(css, "flex-wrap: wrap; margin-right: -16px; }", "flex-wrap: wrap; margin-right: -20px; }")
    yield "/#/voeux", "a fold under the line below it", m(css, "  :is(.zwhy, .cc-more):not([open]) > summary { position: relative; z-index: 1; }", "")
    yield "/#/metiers-apres/licence-droit", "the name of a job under the line below it", m(css, "padding: 6px 0; position: relative; z-index: 1; }", "padding: 6px 0; }")
    yield "/#/carte", "« Détail » of a card under the « i » above it", m(css, "  :is(.zwhy, .cc-more):not([open]) > summary { position", "  .zwhy:not([open]) > summary { position")
    yield "/#/accompagner", "the useful pages at 22 px", m(css, ".liens-desc li > a:first-child, .aj-voeux li > a:first-child, .pa-f-main", ".aj-voeux li > a:first-child, .pa-f-main")
    yield "/#/f/10", "the word « Session » not drawn", m(css, ".fhead-links > * { font-size", ".fhead-links > a { font-size")
    yield "/#/une-page", "the words of a button not drawn", m(css, ".liens-rang > button { font-size: var(--fs-md);", ".liens-rang > button {")
    yield "/#/info/contact", "the address of the contact form at 42 px", m(css, ', input[type="email"] { min-height: 44px; }', " { min-height: 44px; }")
    yield "/#/apres-juin", "a line of two links at 22 px", m(css, ".report-link > a, .liens-rang > a, ", ".report-link > a, ")
    yield "/#/une-page", "the button against the box above it", m(css, "  .liens-rang:has(> button) { margin-top: 12px; }", "")
    yield "/#/evolution/10", "the way back to the formation at 22 px", m(css, ".lien-seul { position: relative; padding-block: 14px; }", ".lien-seul { position: relative; }")
    yield None, "the button and the link of a list in one page on two lines", css + "\n.up-head .no-print > a { display: block; }\n"
    yield None, "the links of the tables padded on a computer too", css + "\ntable.stack td > a:first-child { display: inline-block; padding: 9px 0; }\n"
    yield None, "a rule slipped out of the phone query", css + "\n.dp-list li { padding: 11px 0; }\n.home-more > a { display: inline-flex; min-height: 90px; }\n"


@check("PO4 (--browser) every seeded bug is caught in the browser")
def po4(c: K.Ctx):
    tous = list(mutants(c.css))
    if not c.browser or not shutil.which("node"):
        return True, f"skipped (no --browser), {len(tous)} anchors read"
    srv, base = K.server(c.db)
    try:
        rates = [nom for u, nom, css in tous if not ([x for x in fautes(lire(base, css, {u: CIBLES[u]}, (390,))) if x[1] != LENT] if u else bougent(base, css))]
    finally:
        srv.terminate()
    return not rates, f"{len(tous)} mutants; survivors {rates}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None, browser: bool = False) -> list[dict]:
    avant, K.CHECKS = K.CHECKS, CHECKS
    try:
        return K.run(db, real, checks, browser)
    finally:
        K.CHECKS = avant


def main() -> int:
    a = sys.argv[1:]
    voulus = {x for v in a if v.startswith("--checks=") for x in v[9:].split(",") if x}
    db = Path(a[a.index("--db") + 1]) if "--db" in a else None
    res = run(db, "--real" in a, voulus or None, "--browser" in a)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:1500], "|", r["s"], "s")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
