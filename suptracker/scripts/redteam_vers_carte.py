"""Red team of the way to the map and back on a phone's search page (owner, 29 December 2026).

    python scripts/redteam_vers_carte.py [--checks VC1,VC2] [--real] [--browser] [--db data/suptracker.duckdb]

VC1 the texts and their place, read in the source: under the count and above the map, hidden until the list is drawn, never a switch « Liste | Carte »,
    the list before the map in the page (owner, 16 November 2026), the count's sentence and the one on OpenStreetMap as they were
VC2 (--browser) at 320, 360 and 390 px, light and dark, with and without a profile, answers 2.5 s late, with and without the browser's own scroll
    anchoring (an iPhone has none): one tap puts the whole map between the top of the screen and the tab bar, at once and still there once
    every late answer has drawn the cards again; the focus on the map, on the heading of the results after the way back; the list redrawn by
    the map keeps the map, the buttons and the focus in place; the map drawn at the size of its box; no request to OpenStreetMap before the tap.
    Never against the student: a late answer moves neither the first card being read, nor the page scrolled by a finger or by Space. The
    keyboard's ring whole on the map, read in its pixels; a marker tapped: « Voir la carte » whole above the pinned card. The link « Voir
    ces formations sur la carte » of « Où je me situe » ends on the map, never on a student who scrolled, a wider screen or without the library
VC3 (--browser) no button with 0 result, with no formation placed, without the map's library, on a wider screen or on paper; back when results are
VC4 (--browser) every seeded bug is caught by VC2 or VC3, in the browser
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from redteam_clavier_tel import m_, server  # noqa: E402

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
        self.js, self.css = (STATIC / "app.js").read_text(encoding="utf-8"), (STATIC / "style.css").read_text(encoding="utf-8")


def page_fautes(js: str) -> list:
    """The drawn page's own template, read in its order."""
    v = js[js.index("async function viewCarte("):]
    t = v[v.index('<section class="carte-results card"'):v.index('<section class="card cs-share-card"')]
    ordre = ['id="carte-h2"', 'id="carte-count"', 'id="carte-voir"', 'id="cs-tri"', 'id="carte-items"', 'class="carte-mapcol"', 'id="carte-liste"', 'id="carte-osm"',
             "Fond de carte OpenStreetMap : votre navigateur demande les images de la carte aux serveurs d'OpenStreetMap, qui voient votre adresse IP."]
    places, bad = [t.find(x) for x in ordre], []
    if -1 in places or places != sorted(places):
        bad.append(("order of the page", dict(zip(ordre, places))))
    boutons = re.findall(r'<button type="button" class="btn-sec carte-vers" id="(\S+)" hidden>([^<]+)</button>', t)
    if boutons != [("carte-voir", "Voir la carte"), ("carte-liste", "Revenir à la liste")]:
        bad.append(("the two buttons", boutons))
    if re.search(r'role="(tab|radio|switch)|aria-pressed', t):
        bad.append("a switch between the list and the map")
    if "correspondant à vos critères${nNoStat ?" not in v or "dans la partie visible de la carte${paid" not in v:
        bad.append("the count's sentence moved")
    return bad


@check("VC1 the two buttons, their words and their place; the list first; the count's sentence as it was")
def vc1(c: Ctx):
    bad = page_fautes(c.js)
    seeds = {
        "the way back under the map": m_(m_(c.js, '      <button type="button" class="btn-sec carte-vers" id="carte-liste" hidden>Revenir à la liste</button>\n', ""),
                                         "Votre profil et vos filtres ne leur sont pas envoyés.</p>\n    </div>\n  </div>", 'Votre profil et vos filtres ne leur sont pas envoyés.</p><button type="button" class="btn-sec carte-vers" id="carte-liste" hidden>Revenir à la liste</button>\n    </div>\n  </div>'),
        "shown before the list": m_(c.js, 'id="carte-voir" hidden>', 'id="carte-voir">'),
        "other words": m_(c.js, ">Voir la carte</button>", ">Carte</button>"),
        "the count's sentence": m_(c.js, "dans la partie visible de la carte${paid", "sur la carte${paid"),
    }
    rates = [k for k, js in seeds.items() if not page_fautes(js)]
    return not bad and not rates, f"{bad}; {len(seeds)} seeded, survivors {rates}"[:700]


BROWSER = r"""
const { chromium } = require('playwright'), fs = require('fs');
const TUILE = { contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256"><path fill="#f2efe9" d="M0 0h256v256H0z"/></svg>' };
const doigt = async (page, y, d) => {      // a finger: down, moved by d px in twelve steps, up (synthesizeScrollGesture moves nothing here)
  const c = await page.context().newCDPSession(page), t = (type, Y) => c.send('Input.dispatchTouchEvent', { type, touchPoints: Y == null ? [] : [{ x: 160, y: Y }] });
  await t('touchStart', y);
  for (let i = 1; i <= 12; i++) { await t('touchMove', y + d * i / 12); await page.waitForTimeout(16); }
  await t('touchEnd');
};
// what the student sees is a painted screen: something may have grown just before the reading, and the page puts the map back in place
// before that change is painted. Read in between, the way back was at 50 or 71 px instead of 8 (PR 413, a slow machine). Waiting for a
// frame, then asking, still left a gap between the two: the fees that came in it gave 50 px (night of 1 January 2027, issue 453). So the
// reading is made inside the frame, by an observer created after the page's own: it is served after it, once the map is back in place
const auPeint = (page, lire) => page.evaluate(`new Promise((k) => requestAnimationFrame(() => requestAnimationFrame(() => {
  new ResizeObserver((_, o) => { o.disconnect(); k((${lire})()); }).observe(document.body); })))`);
const boite = (page) => auPeint(page, () => {
  const b = (q) => { const e = document.querySelector(q), x = e && e.getBoundingClientRect(); return x && x.height ? [x.top, x.bottom].map(Math.round) : null; }, a = document.activeElement;
  return { y: Math.round(scrollY), voir: b('#carte-voir'), liste: b('#carte-liste'), box: b('#carte-osm'), sel: b('#carte-sel .carte-rc'), carte1: b('#carte-items .carte-rc'), barre: b('.tabbar') ? b('.tabbar')[0] : innerHeight, foc: a.id || a.tagName };
});
// part 1: what the student does is never undone, and the link of « Où je me situe »; `m.tard` = the late answers that came
async function gestes(page, prof, m) {
  const g = {}, pousse = async (n) => { await page.addStyleTag({ content: `#carte-items { padding-top: ${n}px; }` }); await page.waitForTimeout(300); };
  // the first card is read while the answers are on their way
  await page.evaluate(() => { const c = document.querySelector('#carte-items .carte-rc'); window.scrollBy(0, c.getBoundingClientRect().top - 90); });
  await page.waitForTimeout(150);
  g.lit = [await boite(page)]; g.tardLit = m.tard;
  for (let i = 0; i < 40 && m.tard < (prof ? 3 : 2); i++) await page.waitForTimeout(250);
  await page.waitForTimeout(4000);                       // the figures of the new page of cards too, asked after the zones
  g.lit.push(await boite(page));
  // the finger, put down under the map (on it, it would move the map); then something grows
  await page.tap('#carte-voir'); await page.waitForTimeout(200);
  g.doigt = [await boite(page)];
  await doigt(page, g.doigt[0].barre - 20, -180); await page.waitForTimeout(600);
  g.doigt.push(await boite(page)); await pousse(63); g.doigt.push(await boite(page));
  // the keyboard: its ring, then Space, then something grows
  await page.focus('#carte-voir'); await page.keyboard.press('Enter'); await page.waitForTimeout(400);
  g.espace = [await boite(page)];
  const clip = await page.evaluate(() => { const b = document.querySelector('.carte-box').getBoundingClientRect(); return { x: b.left, y: b.top, width: b.width, height: b.height }; });
  const png = (await page.screenshot({ clip })).toString('base64');      // not the locator's own: it scrolls the page
  g.anneau = await page.evaluate(async (png) => {
    const i = new Image(); i.src = 'data:image/png;base64,' + png; await i.decode();
    const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const x = c.getContext('2d'); x.drawImage(i, 0, 0);
    const p = document.createElement('i'); p.style.color = 'var(--accent)'; document.body.append(p); const rgb = getComputedStyle(p).color.match(/\d+/g).slice(0, 3).map(Number); p.remove();
    const est = (X, Y) => { const d = x.getImageData(X, Y, 1, 1).data; return rgb.every((v, k) => Math.abs(v - d[k]) <= 8); }, W = i.width, H = i.height, n = [0, 0, 0, 0];
    for (let k = 0; k < 6; k++) [[k, H * 0.6], [W - 1 - k, H * 0.6], [W * 0.6, k], [W * 0.4, H - 1 - k]].forEach(([X, Y], j) => { n[j] += est(Math.floor(X), Math.floor(Y)); });
    return n;                                             // the pixels of the ring's colour on the left, the right, the top and the bottom
  }, png);
  await page.keyboard.press('Space'); await page.waitForTimeout(700);
  g.espace.push(await boite(page)); await pousse(93); g.espace.push(await boite(page));
  // a marker of the map
  await page.tap('#carte-voir').catch(() => {});
  await page.evaluate(async () => { const f = (await carteUI.cache.get('couche')).rows.find((x) => x.lat != null && /^Lyon/.test(x.ville)); carteUI.map.setView([f.lat, f.lon], 16, { animate: false }); });
  await page.waitForTimeout(400);
  const pt = await page.evaluate(() => { const b = document.getElementById('carte-osm').getBoundingClientRect(), r = [...document.querySelectorAll('.carte-pin')].map((e) => e.getBoundingClientRect()).find((r) => r.left > b.left + 50 && r.right < b.right && r.top > b.top && r.bottom < b.bottom); return r && [r.left + r.width / 2, r.top + r.height / 2]; });
  if (pt) await page.touchscreen.tap(...pt);
  await page.waitForTimeout(600);
  g.epingle = await boite(page);
  // the link of « Où je me situe »: alone (without a profile the list is drawn before the route ends, with one after it), with a finger on
  // the page before the list is there, on a wider screen
  g.lien = {};
  await page.route('**/api/carte/couche', async (q) => { await new Promise((k) => setTimeout(k, 1200)); await q.continue().catch(() => {}); });
  for (const cas of prof ? ['seul', 'doigt', 'large'] : ['seul']) {
    if (cas === 'large') await page.setViewportSize({ width: 1000, height: 800 });
    await lien(page, cas === 'doigt');
    await page.waitForTimeout(3500);
    g.lien[cas] = await boite(page);
  }
  if (prof) {                                            // another page chosen while the link waits for its answer: it is the one kept
    await page.setViewportSize({ width: 390, height: 844 });
    await page.route(/\/api\/carte$/, async (q) => { await new Promise((k) => setTimeout(k, 2500)); await q.continue().catch(() => {}); });
    await page.evaluate(() => { location.hash = '#/parcours'; }); await page.reload();
    await page.locator('a[href^="#/carte/t/"]').click({ timeout: 60000 }); await page.waitForTimeout(300);
    await page.evaluate(() => { location.hash = '#/voeux'; }); await page.waitForTimeout(4500);
    g.parti = await page.evaluate(() => location.hash);
  }
  return g;
}
async function lien(page, touche) {
  // a real reload: a goto that only changes the hash keeps the page and its map already read, so nothing is late any more and the map
  // takes the focus before the finger moves (PR 456)
  await page.evaluate(() => { localStorage.setItem('drill', JSON.stringify({ type: 'bts service', label: 'BTS services' })); location.hash = '#/parcours'; });
  await page.reload({ waitUntil: 'domcontentloaded' });
  try {
    await page.locator('a[href^="#/carte/t/"]').click({ timeout: 60000 });
  } catch (error) {
    const vue = await page.locator('main').innerText({ timeout: 2000 }).catch(() => '');
    throw new Error(`The link to the map was unavailable. Page: ${vue.replace(/\s+/g, ' ').slice(0, 180)}`, { cause: error });
  }
  if (touche) { await page.waitForTimeout(500); await doigt(page, 300, -60); }
  await page.waitForSelector('.carte-list .carte-rc', { timeout: 90000 });
}
(async () => {
  const [base, js, css, cas] = process.argv.slice(2);
  const browser = await chromium.launch(), out = [];
  for (const [w, h, prof, sombre, ancre, part] of JSON.parse(cas)) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, isMobile: true, hasTouch: true, colorScheme: sombre ? 'dark' : 'light' });
    if (prof) await ctx.addInitScript(() => localStorage.setItem('profile', JSON.stringify({ statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'b', moyenne: 14.6, academie: 'Lyon' })));
    const page = await ctx.newPage(), errs = [], r = { cas: `${w} px${prof ? ', profile' : ''}${ancre ? '' : ', no anchoring'}` };
    let osm = 0, tard = 0; const m = { get tard() { return tard; } };
    page.on('pageerror', (e) => errs.push(String(e)));
    await page.route('**/tile.openstreetmap.org/**', (q) => { osm++; return part ? q.fulfill(TUILE) : q.abort(); });
    await page.route('**/static/app.js*', (q) => q.fulfill({ contentType: 'text/javascript', body: fs.readFileSync(js, 'utf8') }));
    await page.route('**/static/style.css*', (q) => q.fulfill({ contentType: 'text/css', body: fs.readFileSync(css, 'utf8') + (ancre ? '' : '\n* { overflow-anchor: none !important; }') }));
    for (const u of ['**/api/carte/zones*', '**/api/carte/couche?partie=details*', '**/api/carte/chiffres*', '**/api/reconnaissance*'])
      await page.route(u, async (q) => { await new Promise((k) => setTimeout(k, 2500)); await q.continue().catch(() => {}); if (!q.request().url().includes('lecture=prete')) tard++; });
    // the fees too, two more lines in the cards above the map; not counted in `tard`, which waits for the answers of the zones
    await page.route('**/api/frais*', async (q) => { await new Promise((k) => setTimeout(k, 2500)); await q.continue().catch(() => {}); });
    await page.goto(base + '/#/carte');
    await page.waitForSelector('.carte-list .carte-rc', { timeout: 90000 });
    await page.evaluate(() => document.fonts.ready);
    if (part) { r.gestes = await gestes(page, prof, m); r.errs = errs; out.push(r); await ctx.close(); continue; }
    const lu = () => auPeint(page, () => {
      const b = (q) => { const e = document.querySelector(q), x = e && e.getBoundingClientRect(); return x && x.width ? [x.top, x.bottom, x.height].map(Math.round) : null; };
      const a = document.activeElement, s = carteUI.map ? carteUI.map.getSize() : { x: 0, y: 0 }, o = document.getElementById('carte-osm');
      return { voir: b('#carte-voir'), liste: b('#carte-liste'), box: b('#carte-osm'), h2: b('#carte-h2'), n: document.querySelectorAll('.carte-list .carte-rc').length, compte: document.getElementById('carte-count').textContent.replace(/\u00a0/g, ' '),
        barre: Math.round(document.querySelector('.tabbar').getBoundingClientRect().top), foc: a.id || a.tagName, y: Math.round(scrollY), rayon: [Math.abs(s.x - o.clientWidth), Math.abs(s.y - o.clientHeight)],
        large: document.documentElement.scrollWidth - innerWidth, liste0: b('.carte-results')[0] < b('.carte-mapcol')[0] }; });
    r.avant = await lu();
    r.osmAvant = osm; r.tardAvant = tard;
    if (!r.avant.voir || !r.avant.liste) { out.push(r); await ctx.close(); continue; }      // nothing to press: said by the measures
    // at once: read in the same breath as the tap, so an animation would still be on its way
    r.aussitot = await page.evaluate(() => { document.getElementById('carte-voir').click(); const x = document.getElementById('carte-osm').getBoundingClientRect(); return [Math.round(x.top), Math.round(x.bottom)]; });
    await page.waitForTimeout(200);
    r.arrivee = await lu();
    for (let i = 0; i < 40 && tard < (prof ? 3 : 2); i++) await page.waitForTimeout(250);
    await page.waitForTimeout(2500);
    await page.addStyleTag({ content: '#carte-items { padding-top: 63px; }' });      // the letters of the page that arrive late: 63 px more on a cold phone
    await page.waitForTimeout(300);
    r.fin = await lu(); r.osmApres = osm;
    // the map moved by hand to a place without a formation: ten cards become none, thousands of pixels above the map
    const [x, y] = await page.evaluate(() => { const b = document.getElementById('carte-osm').getBoundingClientRect(); return [b.left + b.width - 20, b.top + b.height / 3]; });
    await page.touchscreen.tap(x, y);
    await page.evaluate(() => { carteUI.map.setView([46.2, -9], 8, { animate: false }); });
    await page.waitForTimeout(500);
    r.bouge = await lu();
    await page.evaluate(() => { carteUI.map.fitBounds(CARTE_FRANCE, { animate: false }); });
    await page.waitForTimeout(3500);
    r.revenue = await lu();
    await page.tap('#carte-liste');
    await page.waitForTimeout(150);
    await page.addStyleTag({ content: '.carte-head { padding-bottom: 73px !important; }' });
    await page.waitForTimeout(250);
    r.retour = await lu();
    // by the keyboard, without a touch: there and back, then something grows
    await page.focus('#carte-voir'); await page.keyboard.press('Enter'); await page.waitForTimeout(150);
    r.clavier1 = (await lu()).foc;
    await page.keyboard.press('Shift+Tab');
    r.clavier2 = (await lu()).foc;
    if (r.clavier2 === 'carte-liste') await page.keyboard.press('Enter');
    await page.waitForTimeout(150);
    await page.addStyleTag({ content: '.carte-head { padding-bottom: 133px !important; } #carte-items { padding-top: 93px; }' });
    await page.waitForTimeout(300);
    r.clavier3 = await lu();
    // nothing found, then the words taken back
    const cherche = async (t) => {
      await page.fill('#cs-q', t);
      await page.press('#cs-q', 'Enter');
      await page.waitForFunction((vide) => {
        const compteur = document.getElementById('carte-count');
        return compteur && /^\s*\d/.test(compteur.textContent) && /^\s*0\s/.test(compteur.textContent) === vide;
      }, !!t, { timeout: 30000 });
    };
    await page.evaluate(() => { const L = document.getElementById('cs-lieu'); L.value = ''; });
    await cherche('zzqxwv');
    r.zero = await lu();
    await cherche('');
    r.remis = await lu();
    await page.emulateMedia({ media: 'print' });
    r.papier = await lu();
    await page.emulateMedia({ media: 'screen' });
    r.larges = [];
    for (const W of [721, 1000, 1366]) { await page.setViewportSize({ width: W, height: 800 }); await page.waitForTimeout(250); const z = await lu(); r.larges.push([W, z.voir, z.liste, z.large]); }
    await page.setViewportSize({ width: w, height: h });
    // formations found, none with a place on the map
    await page.evaluate(async () => { (await carteUI.cache.get('couche')).rows.forEach((f) => { f.lat = null; }); const t = document.getElementById('cs-tri'); t.value = 'nom'; t.dispatchEvent(new Event('change')); });
    await page.waitForTimeout(500);
    r.sansLieu = await lu();
    r.errs = errs;
    out.push(r);
    await ctx.close();
  }
  // the map's library does not come: the list stays, no way to a map that is not there
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }), page = await ctx.newPage(), errs = [];
  page.on('pageerror', (e) => errs.push(String(e)));
  await page.route('**/vendor/leaflet/**', (q) => q.abort());
  await page.route('**/static/app.js*', (q) => q.fulfill({ contentType: 'text/javascript', body: fs.readFileSync(js, 'utf8') }));
  await page.route('**/static/style.css*', (q) => q.fulfill({ contentType: 'text/css', body: fs.readFileSync(css, 'utf8') }));
  await page.goto(base + '/#/carte');
  await page.waitForSelector('.carte-list .carte-rc', { timeout: 90000 });
  const sans = { sansCarte: await page.evaluate(() => [...document.querySelectorAll('.carte-vers')].filter((e) => e.getBoundingClientRect().width).length), dit: await page.evaluate(() => document.getElementById('carte-osm').textContent), errs };
  await lien(page, false); await page.waitForTimeout(800);
  sans.lien = await boite(page); out.push(sans);
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""
# width, height, profile, dark, the browser's own scroll anchoring, part (0: there and back; 1: the student's gestures and the link)
CAS = [[320, 568, 1, 0, 0, 0], [360, 640, 0, 1, 0, 0], [390, 844, 1, 1, 1, 0], [320, 568, 1, 1, 0, 1], [360, 640, 0, 0, 0, 1], [390, 844, 1, 0, 1, 1]]


def lire(base: str, js: str, css: str, cas: list) -> list[dict] | str:
    with tempfile.TemporaryDirectory() as d:
        fs = [Path(d) / n for n in ("p.js", "app.js", "style.css")]
        for f, t in zip(fs, (BROWSER, js, css)):
            f.write_text(t, encoding="utf-8")
        try:
            r = subprocess.run([shutil.which("node"), *map(str, fs[:1]), base, *map(str, fs[1:]), json.dumps(cas)], capture_output=True, text=True, timeout=420, cwd=str(ROOT))
        except subprocess.TimeoutExpired:
            return "the page did not answer in 420 s"
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else r.stderr[-400:]


def fautes_gestes(g: dict, dire, en_place) -> None:
    a, b = g["lit"]
    if g["tardLit"] or abs(b["box"][0] - a["box"][0]) < 100:
        dire("VC2", "nothing came while the first card was read: nothing proved", g["tardLit"], a["box"], b["box"])
    if min(abs(b["y"] - a["y"]), abs(b["carte1"][0] - a["carte1"][0])) > 2:
        dire("VC2", "a late answer moves the card being read", a["y"], b["y"], a["carte1"], b["carte1"])
    for k, nom in (("doigt", "a finger's scroll"), ("espace", "Space")):
        x, y, z = g[k]
        if not en_place(x) or abs(y["y"] - x["y"]) < 60:
            dire("VC2", f"{nom} did not scroll from the map: nothing proved", x["y"], y["y"], x["liste"], x["box"])
        elif min(abs(z["y"] - y["y"]), abs(z["liste"][0] - y["liste"][0])) > 2:      # what grows above: followed by the browser's anchoring, or not
            dire("VC2", f"the page is pulled back after {nom}", x["y"], y["y"], z["y"])
    if min(g["anneau"]) < 3:
        dire("VC2", "the keyboard's ring is cut or hidden", g["anneau"])
    e = g["epingle"]
    if not e["sel"] or not e["voir"] or not 0 <= e["voir"][0] or e["voir"][1] > e["sel"][0] or not e["sel"][0] < e["barre"] / 2:
        dire("VC2", "« Voir la carte » above the pinned card", e["voir"], e["sel"], e["barre"])
    s = g["lien"]["seul"]
    if not en_place(s) or s["foc"] != "carte-osm":
        dire("VC2", "the link of « Où je me situe » not on the map", s["liste"], s["box"], s["foc"])
    if g.get("parti", "#/voeux") != "#/voeux":
        dire("VC2", "the link takes back a student who left for another page", g["parti"])
    if "large" in g["lien"]:
        d, w = g["lien"]["doigt"], g["lien"]["large"]
        if d["y"] > 300 or d["foc"] == "carte-osm":
            dire("VC2", "the link takes the page from a student who scrolled", d["y"], d["foc"])
        if w["y"] or w["foc"] != "H1":
            dire("VC2", "the link on a wider screen", w["y"], w["foc"])


def fautes(mesures) -> list:
    """What a student must find, from the measured boxes alone. The map is in place when its box is whole between the top of the screen and
    the tab bar, the way back above it seen too, at most 12 px under the top."""
    if isinstance(mesures, str):
        return [("VC2", mesures)]
    bad = []
    en_place = lambda s: bool(s["liste"] and 0 <= s["liste"][0] <= 12 and s["liste"][1] <= s["box"][0] and s["box"][1] <= s["barre"])  # noqa: E731
    for m in mesures:
        if "sansCarte" in m:
            if m["sansCarte"] or "n'a pas pu être chargée" not in m["dit"] or m["errs"] or m["lien"]["y"] or m["lien"]["foc"] != "H1":
                bad.append(("VC3", "without the library", m))
            continue
        w = m["cas"]
        dire = lambda k, quoi, *x: bad.append((k, w, quoi, *x))  # noqa: E731,B023
        if m.get("errs"):
            dire("VC2", "errors", m["errs"][:2])
        if "gestes" in m:
            fautes_gestes(m["gestes"], dire, en_place)
            continue
        a = m["avant"]
        if not a["voir"] or a["voir"][2] < 44 or not a["liste"] or a["liste"][2] < 44 or not a["liste0"]:
            dire("VC2", "the buttons, 44 px, the list first", a["voir"], a["liste"], a["liste0"])
        if "aussitot" not in m:
            continue
        if m["osmAvant"] or not m["osmApres"]:
            dire("VC2", "OpenStreetMap", m["osmAvant"], m["osmApres"])
        if m["tardAvant"]:
            dire("VC2", "the answers were not late: nothing proved", m["tardAvant"])
        if not 0 <= m["aussitot"][0] <= 80 or m["aussitot"][1] > m["arrivee"]["barre"]:
            dire("VC2", "not there at once", m["aussitot"])
        for k in ("arrivee", "fin", "bouge", "revenue"):
            if not en_place(m[k]):
                dire("VC2", f"the map not in place ({k})", m[k]["liste"], m[k]["box"], m[k]["barre"])
            if m[k]["foc"] != "carte-osm" or not m[k]["voir"]:
                dire("VC2", f"the focus or the button lost ({k})", m[k]["foc"], m[k]["voir"])
            if max(m[k]["rayon"]) > 1 or m[k]["large"] > 1:
                dire("VC2", f"the size of the map, or a sideways scroll ({k})", m[k]["rayon"], m[k]["large"])
        if not m["bouge"]["n"] < m["fin"]["n"] or m["fin"]["y"] - m["bouge"]["y"] < 1000 or m["fin"]["y"] <= m["arrivee"]["y"]:
            dire("VC2", "the list did not change: nothing proved", m["arrivee"]["y"], m["fin"]["y"], m["bouge"]["y"], m["fin"]["n"], m["bouge"]["n"])
        for k in ("retour", "clavier3"):
            r = m[k]
            if r["foc"] != "carte-h2" or not 0 <= r["h2"][0] <= 100 or not r["voir"] or r["voir"][1] > r["barre"]:
                dire("VC2", f"the way back ({k})", r["foc"], r["h2"], r["voir"], r["barre"])
        if [m["clavier1"], m["clavier2"]] != ["carte-osm", "carte-liste"]:
            dire("VC2", "the keyboard", m["clavier1"], m["clavier2"])
        if not m["zero"]["compte"].startswith("0 ") or m["zero"]["voir"] or m["zero"]["liste"]:
            dire("VC3", "0 result", m["zero"]["compte"][:60], m["zero"]["voir"], m["zero"]["liste"])
        if not m["remis"]["voir"] or not m["remis"]["liste"]:
            dire("VC3", "not back with the results", m["remis"]["voir"])
        if m["papier"]["voir"] or m["papier"]["liste"] or any(x[1] or x[2] for x in m["larges"]):
            dire("VC3", "on paper or a wider screen", m["papier"]["voir"], m["larges"])
        if m["sansLieu"]["compte"].startswith("0 ") or m["sansLieu"]["voir"] or m["sansLieu"]["liste"]:
            dire("VC3", "no formation placed", m["sansLieu"]["compte"][:60], m["sansLieu"]["voir"])
    return bad


_LU: dict = {}


def lu(c: Ctx):
    if "bad" not in _LU:
        srv, base = server(c.db)
        try:
            with ThreadPoolExecutor(2) as p:            # the two parts side by side
                _LU["bad"] = [b for m in p.map(lambda n: lire(base, c.js, c.css, [x for x in CAS if x[5] == n]), (0, 1)) for b in fautes(m)]
        finally:
            srv.terminate()
    return _LU["bad"]


@check("VC2 (--browser) the whole map on the screen in one tap, at once and after the late answers; the focus; the way back")
def vc2(c: Ctx):
    if not c.browser or not shutil.which("node"):
        return True, "skipped (no --browser)"
    bad = [b for b in lu(c) if b[0] == "VC2"]
    return not bad, str(bad)[:1200]


@check("VC3 (--browser) no button that leads nowhere: 0 result, nothing placed, no library, a wider screen, paper")
def vc3(c: Ctx):
    if not c.browser or not shutil.which("node"):
        return True, "skipped (no --browser)"
    bad = [b for b in lu(c) if b[0] == "VC3"]
    return not bad, str(bad)[:1200]


TEL, IPHONE, GESTES, LIEN = [[390, 844, 0, 0, 1, 0]], [[320, 568, 1, 0, 0, 0]], [[360, 640, 0, 0, 0, 1]], [[320, 568, 1, 1, 0, 1]]


def mutants(js, css):
    """name, what must be seen of it, screens, js, css: an iPhone (no scroll anchoring) where the place kept is what the bug breaks."""
    yield "the page glides", "not there at once", TEL, m_(js, 'el.closest(".carte-mapcol") : el).scrollIntoView({ block: "start" });', 'el.closest(".carte-mapcol") : el).scrollIntoView({ block: "start", behavior: "smooth" });'), css
    yield "the map in the middle of the screen", "the map not in place (arrivee)", TEL, m_(js, 'el.closest(".carte-mapcol") : el).scrollIntoView({ block: "start" });', 'el.closest(".carte-mapcol") : el).scrollIntoView({ block: "center" });'), css
    yield "80 px of the list left above", "the map not in place (arrivee)", TEL, js, m_(css, "scroll-margin-top: -64px; display: flex;", "display: flex;")
    yield "the legend back above the map", "the map not in place (fin)", IPHONE, js, m_(css, "  .carte-mapcol > .legend { order: 1; }", "  .carte-mapcol > .legend { order: 0; }")
    yield "the focus stays on the button", "the focus or the button lost (arrivee)", TEL, m_(js, "  focusLa(el);\n  place();", "  place();"), css
    yield "the letters that arrive move the map", "the map not in place (fin)", IPHONE, m_(js, "if (document.activeElement === el && geste === gardeFocus.geste) place(); else o.disconnect();", "o.disconnect();"), css
    yield "the map holds the page after the way back", "the way back (clavier3)", TEL, m_(js, "if (document.activeElement === el && geste === gardeFocus.geste) place();", "if (carte && geste === gardeFocus.geste) place();"), css
    yield "the list redrawn carries the map away", "the map not in place (bouge)", IPHONE, m_(js, "if (Math.abs(d) >= 1) window.scrollBy(0, d);", ""), css
    yield "a finger's scroll is undone", "pulled back after a finger's scroll", GESTES, m_(js, "if (document.activeElement === el && geste === gardeFocus.geste) place();", "if (document.activeElement === el) place();"), css
    yield "the card being read moves", "a late answer moves the card being read", GESTES, m_(js, "avant < window.innerHeight / 2", "avant < Infinity"), css
    yield "Space is not a gesture", "pulled back after Space", GESTES, m_(js, "if (e.key && !espace && !", "if (e.key && !"), css
    yield "the ring cut by its box", "the keyboard's ring", GESTES, js, m_(m_(css, ".carte-osm:focus-visible { outline-offset: -3px; }", ""), ".carte-osm:focus-visible::after { content: \"\"; ", ".carte-osm:focus-visible::after { ")
    yield "the ring under the images", "the keyboard's ring", GESTES, js, m_(css, "inset: 0; z-index: 1001; pointer-events: none; border: 3px", "inset: 0; z-index: 1; pointer-events: none; border: 3px")
    yield "the button cut above the pinned card", "above the pinned card", GESTES, js, m_(css, "#carte-sel { scroll-margin-top: 36px; }", "")
    yield "the end of a tall pinned card", "above the pinned card", LIEN, m_(js, 'scrollIntoView({ block: narrow() ? "start" : "nearest" });', 'scrollIntoView({ block: "nearest" });'), css
    lien = "if (vers && surCarte && narrow() && vers.geste === gardeFocus.geste) {"
    yield "the link lands at the top", "not on the map", LIEN, m_(js, lien, "if (false) {"), css
    yield "the link's focus on the heading", "not on the map", GESTES, m_(js, 'box.dataset.arrivee = "1"; carteVers(true);', "carteVers(true);"), css
    yield "the link against a student who scrolled", "from a student who scrolled", LIEN, m_(js, lien, "if (vers && surCarte && narrow()) {"), css
    yield "the link on a wider screen", "the link on a wider screen", LIEN, m_(js, lien, "if (vers && surCarte && vers.geste === gardeFocus.geste) {"), css
    yield "the link without the library", "without the library", TEL, m_(js, lien, "if (vers && narrow() && vers.geste === gardeFocus.geste) {"), css
    yield "the link against a student who left", "a student who left for another page", LIEN, m_(js, 'if (!location.hash.startsWith("#/carte/t/")) return; ', ""), css
    yield "a button with 0 result", "0 result", TEL, m_(js, "const surCarte = !!carteUI.map && kept.some((f) => f.lat != null);", "const surCarte = !!carteUI.map;"), css
    yield "a button when nothing is placed", "no formation placed", TEL, m_(js, "const surCarte = !!carteUI.map && kept.some((f) => f.lat != null);", "const surCarte = !!carteUI.map && kept.length > 0;"), css
    yield "a button without the library", "without the library", TEL, m_(js, "const surCarte = !!carteUI.map && kept.some(", "const surCarte = kept.some("), css
    yield "never a button", "the buttons, 44 px", TEL, m_(js, "document.getElementById(id).hidden = !surCarte;", "document.getElementById(id).hidden = true;"), css
    yield "on every screen", "on paper or a wider screen", TEL, js, m_(css, ".carte-vers { display: none; }", ".carte-vers { display: block; }")
    yield "the map's images at once", "OpenStreetMap", TEL, m_(js, "    if (!window.IntersectionObserver) poser();\n    else new", "    poser();\n    if (window.IntersectionObserver) new"), css
    yield "the way back past the heading", "the way back (retour)", TEL, m_(js, 'carte ? "carte-osm" : "carte-h2"', 'carte ? "carte-osm" : "carte-items"'), css


@check("VC4 (--browser) every seeded bug is caught in the browser")
def vc4(c: Ctx):
    tous = list(mutants(c.js, c.css))            # their anchors are read even without a browser
    if not c.browser or not shutil.which("node"):
        return True, f"skipped (no --browser), {len(tous)} anchors read"
    def juge(x):
        nom, quoi, cas, js, css = x
        lus = lire(base, js, css, cas)
        vus = [] if isinstance(lus, str) else fautes(lus)      # a page that does not open catches nothing
        return None if quoi in str(vus) else (nom, lus if isinstance(lus, str) else str(vus)[:300])
    srv, base = server(c.db)
    try:
        with ThreadPoolExecutor(3) as p:
            rates = [x for x in p.map(juge, tous) if x]
    finally:
        srv.terminate()
    return not rates, f"{len(tous)} mutants; survivors {rates}"[:900]


def run(db: Path | None = None, real: bool = False, checks: set | None = None, browser: bool = False) -> list[dict]:
    c, out = Ctx(db or ROOT / "data" / "suptracker.duckdb", real, browser), []
    _LU.clear()
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": str(detail), "s": round(time.time() - t, 1)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], f"({r['s']} s) |", r["detail"][:1200])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
