"""Red team of sprint 1, PR 1.2b (owner, 2026-11-29): a shared computer, the success indicator, a shorter contact retention.

    python scripts/redteam_partage.py [--db data/suptracker.duckdb] [--real] [--browser]

  PT1 one storage door: every read and write of the student's data goes through lsStore(); the only direct localStorage
      accesses are the mode's own helpers; every key the page stores (store.get / store.set / lsStore()) is in SITE_KEYS
  PT2 the mode in Node, the page's own helpers on fake storages: normal mode writes to localStorage; turning the mode on moves
      every key to sessionStorage and leaves only the flag; a write in the mode goes to sessionStorage; a NEW TAB (new
      sessionStorage, same localStorage) finds nothing of the student's; a stray key in localStorage is purged at load;
      turning it off moves the tab's data back and removes the flag
  PT3 browser (--browser): « Mon profil » on a phone: tick « ordinateur partagé », save a profile, add a vœu; the computer's
      localStorage then holds the flag only, a new tab shows no profile, 0 JS errors
  PT4 the success indicator: the beacon is { t: "liste", sure: <bool> } and nothing else (a code, a list, a string refused);
      one answer per visitor and day, the first wins; the dashboard shows nothing under K_ANON answers, else the share and its
      Wilson interval; the page sends it once, from Mes vœux in terminale, with the reading's own « aucune sécurité » test
  PT5 the words: the privacy page says the shared-computer box, the indicator (oui / non, never the list, k) and 6 months for a
      message (contact.retention_months() = 6 = 183 days); Mes vœux and the dashboard's method say the indicator
  PT6 wiring and docs: README section, CLAUDE.md rule, test file and its CI duration, PT3 in the nightly browser suite
  PT8 messages stored under the former 12-month TTL (Codex, PR #139): every read of the messages deletes the ones past their day
      + 183 days and caps the others' expiry (SQLite store, and an Upstash store through a fake endpoint)
  PT9 the class kit leads to the class link, never to the box, and names the button as « Mon profil » prints it
  PT10 (sprint 13.4) a phone is asked whose it is, a computer or a tablet never; « Mon téléphone » keeps everything, what the tab had taken
      included, and asks « Est-ce bien à vous ? » before it brings back what the mode had set aside; what is erased is named, never in one tap; the end of a session says it is done, with no word that contradicts it; the button that leaves the mode says « mon appareil » on a phone, « mon ordinateur » elsewhere; no sentence
      over 30 words with every kind of data; a browser that refuses to store (both storages throw) still draws every block
  PT11 (sprint 13.5) the header and the phone bar on every page, and the home page's line, say the same thing whatever the average and the mention are; « Ce n'est pas vous ? »
      erases after a question that says what goes, or opens a blank session without erasing; an earlier person's data come back only after a question;
      it is answered on the home page itself, on a phone too: « Mon profil » would show the earlier person's average to the one who says no
  PT7 mutation test of PT1-PT6, PT8 and PT9 (mutants built in memory)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
STATIC = ROOT / "suptracker" / "static"
CHECKS = []
NODE = shutil.which("node")

import nodefile  # noqa: E402

OWN_MONTHS, OWN_DAYS = 6, 183            # owner, 2026-11-29 (roadmap): a message is kept 6 months


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path | None, real: bool = False, browser: bool = False):
        self.db = db if db and Path(db).exists() else None
        self.real, self.browser = real and self.db is not None, browser
        self.js = (STATIC / "app.js").read_text()
        self.stats_js = (STATIC / "stats.js").read_text()
        self.css = (STATIC / "style.css").read_text()
        self.src = {k: (ROOT / "suptracker" / f"{k}.py").read_text() for k in ("analytics", "legal", "contact")}
        self.readme = (ROOT / "README.md").read_text()
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""
        self.nightly = (ROOT / "scripts" / "browser_nightly.py").read_text()


def block(js: str) -> str:
    """The mode's helpers, as the page has them."""
    i, j = js.find("const PARTAGE_KEY"), js.find("partagePurge();\n")
    return js[i: j + len("partagePurge();\n")] if i >= 0 and j > i else ""


def site_keys(js: str) -> list:
    m = re.search(r"const SITE_KEYS = \[(.*?)\];", js, re.S)
    return re.findall(r'"([^"]+)"', m.group(1)) if m else []


# ------------------------------------------------------------------ PT1
@check("PT1 one storage door: the student's data only through lsStore(); every stored key is in SITE_KEYS")
def pt1(c: Ctx):
    bad = []
    b = block(c.js)
    rest = c.js.replace(b, "") if b else c.js
    direct = [m.start() for m in re.finditer(r"\blocalStorage\.", rest)]
    if not b or direct:
        bad.append(("direct localStorage outside the helpers", [rest[max(0, i - 30): i + 40] for i in direct[:3]]))
    used = set(re.findall(r'store\.(?:get|set)\("([^"]+)"', c.js)) | set(re.findall(r'lsStore\(\)\.(?:get|set)Item\("([^"]+)"', c.js))
    dyn = re.findall(r'store\.(?:get|set)\((?!")', c.js)
    keys = set(site_keys(c.js))
    if used - keys or dyn:
        bad.append(("stored keys missing from SITE_KEYS", sorted(used - keys), len(dyn)))
    for name in ("store = {", "const voeux = {", "const voeuxApp = {", "const basket = {"):
        i = c.js.find(name)
        body = c.js[i: c.js.find("\n};", i)] if i >= 0 else ""
        if not body or "lsStore()" not in body:
            bad.append(("does not go through lsStore", name))
    return not bad, f"{len(used)} keys stored, {len(keys)} listed; problems {bad[:3]}"


# ------------------------------------------------------------------ PT2
NODE_PROG = r"""
function mk() { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)),
  removeItem: (k) => m.delete(k), clear: () => m.clear(), keys: () => [...m.keys()].sort(), get length() { return m.size; },
  key: (i) => [...m.keys()][i] }; }
let localStorage = mk(), sessionStorage = mk();
const profileBar = { render() {} };
__BLOCK__
const store = {
  get(k, d) { try { return JSON.parse(lsStore().getItem(k)) ?? d; } catch (_) { return d; } },
  set(k, v) { try { lsStore().setItem(k, JSON.stringify(v)); } catch (_) {} },
};
const out = {};
store.set("profile", { serie: "bg" }); store.set("voeux", ["1"]);
out.normal = { ls: localStorage.keys(), ss: sessionStorage.keys() };
partageSet(true);                                        // an earlier person's data: a blank session, nothing erased, nothing shown
out.blank = { ls: localStorage.keys(), ss: sessionStorage.keys(), profile: store.get("profile", null), avant: partageAvant() };
partagePurge(); partageSet(false);                       // neither a reload nor the box may erase or hand it over
out.wait = { ls: localStorage.keys(), flag: partageOn() };
partageReprendre();                                      // audit 10, PR 6: this tab did not tick the box over its own data: nothing
out.refus = { ss: sessionStorage.keys(), profile: store.get("profile", null), moi: partageMoi() };
localStorage.removeItem("ordiPartage"); localStorage.removeItem("ordiPartageAvant");
partageSet(true, true); out.moi = partageMoi();          // the box of « Mon profil », over the data on its screen
partageReprendre();
out.on = { ls: localStorage.keys(), ss: sessionStorage.keys(), profile: store.get("profile", null) };
store.set("villeDepart", { nom: "Lyon" });
out.write = { ls: localStorage.keys(), ss: sessionStorage.keys() };
sessionStorage = mk();                                   // a new tab: its own sessionStorage, the same localStorage
out.newTab = { profile: store.get("profile", null), flag: partageOn() };
localStorage.setItem("voeux", "[\"9\"]");                 // a stray write (an old page, another tool)
partagePurge();
out.purge = localStorage.keys();
store.set("profile", { serie: "bt" });
partageSet(false);
out.off = { ls: localStorage.keys(), ss: sessionStorage.keys(), profile: store.get("profile", null), flag: partageOn() };
localStorage = mk(); sessionStorage = mk();
store.set("voeux", ["7"]); partageSet(true); store.set("voeux", ["8"]); partageEffacerAvant();
out.erase = { ls: localStorage.keys(), voeux: store.get("voeux", null), avant: partageAvant() };
localStorage = mk(); sessionStorage = mk();
store.set("voeux", []); store.set("guideVu", 1); partageSet(true);
out.settings = { ls: localStorage.keys(), avant: partageAvant() };
localStorage = mk(); sessionStorage = mk();
store.set("voeux", ["7"]); partageSet(true, true); sessionStorage = mk(); partageReprendre();      // the next tab has no such right
out.autre = { moi: partageMoi(), voeux: store.get("voeux", null), html: partageAvantHtml() };
store.set("voeux", ["8"]); store.set("villeDepart", { nom: "Lyon" }); partageQuitter();      // one's own computer: the mode is left
out.quitte = { ls: localStorage.keys(), ss: sessionStorage.keys(), voeux: store.get("voeux", null), flag: partageOn(), avant: partageAvant() };
localStorage = mk(); sessionStorage = mk();
out.c1 = partageClasse();                                // #/classe, first opening: the mode on, nothing to erase
store.set("voeux", ["3"]); store.set("profile", { serie: "bp" }); sessionStorage.setItem("metierQ", "infirmier");
out.c2 = partageClasse();                                // the next student opens #/classe in the tab left open
out.classe = { ls: localStorage.keys(), ss: sessionStorage.keys(), voeux: store.get("voeux", null), dit: partageNeufHtml().includes("est effacé"), une: partageNeufHtml() };
out.c3 = partageClasse();
// owner, 2026-12-27: another tab says « C'est mon ordinateur : quitter ce mode » while the class tab is open
localStorage = mk(); sessionStorage = mk();
store.set("voeux", ["7"]); partageClasse(); store.set("voeux", ["3"]);
const eleve = sessionStorage; sessionStorage = mk(); partagePurge(); store.set("voeux", ["4"]);    // Ctrl + click: a second tab of the student
const deux = sessionStorage; sessionStorage = mk(); partagePurge(); partageQuitter();        // the other tab, opened in the mode too: it leaves
const autre = { flag: partageOn(), voeux: store.get("voeux", null), seance: localStorage.getItem("ordiPartageSeance") };
sessionStorage = deux; const second = { flag: partageOn(), voeux: store.get("voeux", null) }; store.set("voeux", ["4", "5"]); second.ls = localStorage.getItem("voeux");
sessionStorage = eleve;                                                                      // back in the class tab
const vu = { flag: partageOn(), voeux: store.get("voeux", null), avant: partageAvant(), carte: /id="pf-partage" checked disabled/.test(partageCard()) && partageCard().includes("il reste dans ce mode jusqu'à sa fermeture") };
sessionStorage.setItem("metierQ", "infirmier");
store.set("voeux", ["3", "4"]); partagePurge(); partageSet(false);
const ecrit = { ls: localStorage.getItem("voeux"), ss: sessionStorage.getItem("voeux") };
localStorage.setItem("ordiPartage", "1"); localStorage.setItem("ordiPartageAvant", "1"); eraseAllData(true);       // « de cet onglet » on screen, the box ticked again elsewhere
const course = { ls: localStorage.getItem("voeux"), avant: localStorage.getItem("ordiPartageAvant") };
localStorage.removeItem("ordiPartage"); localStorage.removeItem("ordiPartageAvant"); sessionStorage.setItem("metierQ", "infirmier"); store.set("voeux", ["3"]);
eraseAllData();
const fini = { mots: sessionStorage.getItem("metierQ"), ls: localStorage.getItem("voeux"), voeux: store.get("voeux", null), reste: hasSiteData() };
store.set("voeux", ["5"]);                                                                   // the next student reopens #/classe in this tab
const suivant = { neuf: partageClasse(), flag: localStorage.getItem("ordiPartage"), seance: localStorage.getItem("ordiPartageSeance") === new Date().toDateString(), avant: partageAvant(), voeux: store.get("voeux", null), ls: localStorage.getItem("voeux") };
out.seule = { autre, second, vu, ecrit, course, fini, suivant };
localStorage = mk(); sessionStorage = mk();
partageClasse(); store.set("voeux", ["3"]); partageSet(false);                               // the box unticked in the class tab itself: as before
out.decoche = { flag: partageOn(), ls: localStorage.keys(), ss: sessionStorage.keys() };
localStorage = mk(); sessionStorage = mk();
partageSet(true, true); const un = sessionStorage; sessionStorage = mk(); partagePurge();        // one's own computer: the box, then a second tab
const chez = { pendant: partageOn() }; const bis = sessionStorage; sessionStorage = un; partageSet(false);
sessionStorage = bis; partagePurge(); store.set("voeux", ["6"]);
out.chezsoi = { ...chez, flag: partageOn(), ls: localStorage.getItem("voeux"), ss: sessionStorage.keys() };
localStorage = mk(); sessionStorage = mk();
partageClasse(); localStorage.setItem("ordiPartageSeance", "Mon Jan 04 2021"); sessionStorage = mk(); partagePurge();      // #/classe opened another day
out.lendemain = { flag: partageOn(), ss: sessionStorage.keys() };
localStorage = mk(); sessionStorage = mk();
store.set("projet", { 1: "x" }); partageSet(true); eraseAllData();
out.all = { ls: localStorage.keys(), avant: partageAvant() };
process.stdout.write(JSON.stringify(out));
"""


def node_mode(js: str):
    if not NODE:
        return None
    b = block(js)
    if not b:
        return {"error": "no helpers"}
    b = b.replace("partagePurge();\n", "")            # the load-time purge runs explicitly below
    b += js[js.find("const partageNeufHtml"): js.find("function bindPartage(")]      # what the page then says
    r = nodefile.run([NODE, "-e", NODE_PROG.replace("__BLOCK__", b)], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout) if r.returncode == 0 else {"error": r.stderr[-300:]}


@check("PT2 the mode on fake storages: a blank session, the earlier data asked about, then only the flag left in localStorage; a new tab finds nothing; purge; off = back")
def pt2(c: Ctx):
    o = node_mode(c.js)
    if o is None:
        return True, "node absent: not run"
    if "error" in o:
        return False, o["error"]
    want = {
        "normal": {"ls": ["profile", "voeux"], "ss": []},
        "blank": {"ls": ["ordiPartage", "ordiPartageAvant", "profile", "voeux"], "ss": [], "profile": None, "avant": True},
        "wait": {"ls": ["ordiPartage", "ordiPartageAvant", "profile", "voeux"], "flag": True},
        "erase": {"ls": ["ordiPartage"], "voeux": ["8"], "avant": False},
        "settings": {"ls": ["ordiPartage"], "avant": False},
        "all": {"ls": ["ordiPartage"], "avant": False},
        "refus": {"ss": [], "profile": None, "moi": False}, "moi": True,
        "quitte": {"ls": ["villeDepart", "voeux"], "ss": [], "voeux": ["7"], "flag": False, "avant": False},
        "c1": False, "c2": True, "c3": False,
        "classe": {"ls": ["ordiPartage", "ordiPartageSeance"], "ss": ["ordiPartageClasse", "ordiPartageNeuf", "ordiPartageOnglet"], "voeux": None, "dit": True, "une": ""},
        "on": {"ls": ["ordiPartage"], "ss": ["profile", "voeux"], "profile": {"serie": "bg"}},
        "write": {"ls": ["ordiPartage"], "ss": ["profile", "villeDepart", "voeux"]},
        "newTab": {"profile": None, "flag": True},
        "purge": ["ordiPartage"],
        "seule": {"autre": {"flag": False, "voeux": ["7"], "seance": None},                                          # the owner of the computer: back home
                  "second": {"flag": True, "voeux": ["4"], "ls": '["7"]'}, "course": {"ls": '["7"]', "avant": "1"},      # their second tab; the race
                  "vu": {"flag": True, "voeux": ["3"], "avant": False, "carte": True},                 # the student: nothing has changed
                  "ecrit": {"ls": '["7"]', "ss": '["3","4"]'}, "fini": {"mots": None, "ls": '["7"]', "voeux": None, "reste": False},
                  "suivant": {"neuf": True, "flag": "1", "seance": True, "avant": True, "voeux": None, "ls": '["7"]'}},
        "chezsoi": {"pendant": True, "flag": False, "ls": '["6"]', "ss": []},      # the box ticked at home: no tab is left behind
        "lendemain": {"flag": True, "ss": []},
        "decoche": {"flag": False, "ls": ["voeux"], "ss": []},
        "off": {"ls": ["profile"], "ss": [], "profile": {"serie": "bt"}, "flag": False},
    }
    bad = [(k, o.get(k), v) for k, v in want.items() if o.get(k) != v]
    a = o["autre"]
    if a["moi"] or a["voeux"] is not None or "pf-avant-mine" in a["html"] or "pf-avant-del" not in a["html"] or a["html"].index("pf-avant-quitter") < a["html"].index("<details"):
        bad.append(("another tab is offered the earlier data", a))
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ PT3
BROWSER = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const base = process.argv[process.argv.length - 2], code = process.argv[process.argv.length - 1];
  const b = await chromium.launch(); const errs = [];
  const ctx = await b.newContext({ ...devices['Pixel 5'] }); let p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(base + '/#/profil'); await p.waitForSelector('#pf-partage', { timeout: 60000 });
  await p.evaluate((c) => { store.set('profile', { statut: 'terminale', serie: 'bt', mention: 'tb' }); voeux.add(c); }, code);   // student A, normal mode
  await p.close(); p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message));                                    // A leaves; B opens the class entry
  await p.goto(base + '/#/classe'); await p.waitForSelector('#cl-tel', { timeout: 60000 });                                      // a phone: asked first, nothing started
  const question = await p.evaluate(() => ({ on: partageOn(), voeux: voeux.get().length, petits: [...document.querySelectorAll('#view button')].filter((x) => x.getBoundingClientRect().height < 44).length }));
  await p.click('#cl-tel'); await p.waitForSelector('#pf'); const tel = await p.evaluate(() => ({ on: partageOn(), voeux: voeux.get().length, fin: !!document.querySelector('#pf-fin'), cles: Object.keys(localStorage).sort().join() }));
  await p.goto(base + '/#/classe'); await p.click('#cl-lycee'); await p.waitForSelector('#pf-avant', { timeout: 60000 });
  // the class link again, over A's data: « Mon téléphone » asks first, and « Annuler » leaves everything as it was
  await p.goto(base + '/#/classe'); await p.waitForSelector('#cl-tel'); await p.click('#cl-tel'); await p.waitForSelector('#cl-oui');
  const encore = await p.evaluate(() => [document.activeElement.id, /Voici ce qui va revenir à l'écran\s: un profil et une liste de vœux\. Est-ce bien à vous\s\?/.test(document.querySelector('#view').innerText), partageOn(), voeux.get().length, Math.min(...[...document.querySelectorAll('#view button')].map((x) => x.getBoundingClientRect().height)) >= 44]);
  await p.click('#cl-non'); encore.push(await p.evaluate(() => document.activeElement.id + partageAvant())); await p.goto(base + '/#/profil'); await p.waitForSelector('#pf-avant');
  const blank = await p.evaluate(() => ({ profile: store.get('profile', null), voeux: voeux.get().length, tab: document.querySelector('#view').innerText.includes('technologique') && !!store.get('profile', null), offered: !!document.querySelector('#pf-avant-mine') }));
  await p.goto(base + '/#/voeux'); await p.waitForSelector('#vx-partage'); const dejaLa = await p.evaluate(() => /Des données, comme un profil ou une liste, étaient déjà/.test(document.querySelector('#vx-partage').innerText)); await p.click('#vx-partage a.lien-seul'); await p.waitForSelector('#pf-avant');
  // a question left open does not wait for the next visit
  await p.click('#pf-avant-del'); await p.goto(base + '/#/voeux'); await p.waitForSelector('#vx-partage'); await p.goto(base + '/#/profil'); await p.waitForSelector('#pf-avant'); const ferme = await p.locator('#pf-avant-oui').count() === 0;
  await p.click('#pf-avant-del'); await p.waitForSelector('#pf-avant-non');
  const demande = await p.evaluate(() => ({ focus: document.activeElement.id, dit: document.querySelector('#pf-avant').innerText.includes('un profil et une liste de vœux'), la: localStorage.getItem('voeux') !== null }));
  await p.click('#pf-avant-non'); const annule = await p.evaluate(() => localStorage.getItem('voeux') !== null && document.activeElement.id === 'pf-avant-del');
  await p.click('#pf-avant-del'); await p.click('#pf-avant-oui'); await p.waitForTimeout(300);
  const gone = await p.evaluate(() => !document.querySelector('#pf-avant') && Object.keys(localStorage).sort().join() === 'ordiPartage,ordiPartageSeance');
  await p.evaluate((c) => { store.set('profile', { statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'b' }); voeux.add(c); }, code);
  const ls = await p.evaluate(() => Object.keys(localStorage).sort());
  const ss = await p.evaluate(() => Object.keys(sessionStorage).filter((k) => !k.startsWith('fb:')).sort());
  const info = await p.evaluate(() => !!document.querySelector('#pf-fin'));
  const p2 = await ctx.newPage(); p2.on('pageerror', (e) => errs.push(e.message));
  await p2.goto(base + '/#/voeux'); await p2.waitForSelector('#view h1', { timeout: 60000 });
  const tab2 = await p2.evaluate(() => ({ profile: store.get('profile', null), voeux: voeux.get().length }));
  // audit 10, PR 6: the box ticked over one's own data gives them back; the tab left open and reopened on #/classe does not
  await p.goto(base + '/#/voeux'); await p.waitForSelector('#view h1', { timeout: 60000 });
  const ligne = await p.evaluate(() => document.querySelector('#vx-partage').innerText);
  await p.waitForSelector('#vx-transfer', { timeout: 60000 }); await p.click('[data-vx-transfert]'); const ouvert = await p.evaluate(() => document.querySelector('#vx-transfer').open && location.hash === '#/voeux');
  await p.evaluate(() => { location.hash = '#/classe'; }); await p.click('#cl-lycee');
  await p.waitForSelector('#pf-neuf', { timeout: 60000 });
  const next = await p.evaluate(() => ({ profile: store.get('profile', null), voeux: voeux.get().length, hash: location.hash }));
  await p.evaluate((c) => { store.set('profile', { statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'b' }); voeux.add(c); }, code);
  await p.goBack(); await p.waitForTimeout(1500);
  const back = await p.evaluate(() => ({ voeux: voeux.get().length, neuf: !!document.querySelector('#pf-neuf') }));
  // sprint 13.4: a school computer is never asked; the end of the session, from « Mes vœux »
  const pc = await b.newContext({ viewport: { width: 1366, height: 768 } }); const e = await pc.newPage(); e.on('pageerror', (x) => errs.push(x.message));
  await e.goto(base + '/#/classe'); await e.waitForSelector('#pf-fin', { timeout: 60000 }); const pcq = await e.locator('#cl-tel').count();
  await e.evaluate((c) => { store.set('profile', { statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'b' }); voeux.add(c); }, code);
  await e.goto(base + '/#/voeux'); await e.waitForSelector('#vx-partage'); await e.click('#vx-partage a[href="#/profil/fin"]'); await e.waitForSelector('#pf-partage-erase'); await e.waitForTimeout(400);
  const fin = await e.evaluate(() => { const r = document.querySelector('#pf-fin').getBoundingClientRect(), t = document.querySelector('#vx-transfer').getBoundingClientRect().top; return { vu: r.top >= -2 && r.top < innerHeight, focus: document.activeElement.textContent, avant: t < document.querySelector('#pf-partage-erase').getBoundingClientRect().top, un: document.querySelectorAll('#vx-transfer').length }; });
  await e.click('#pf-partage-erase'); const reste = await e.evaluate(() => [voeux.get().length, document.activeElement.id]);
  await e.click('#pf-fin-oui'); await e.waitForTimeout(300);
  const fait = await e.evaluate(() => ({ voeux: voeux.get().length, profile: store.get('profile', null), focus: document.activeElement.id, role: document.activeElement.getAttribute('role'), dit: document.activeElement.innerText, contredit: /avant de le fermer|Emportez/.test(document.querySelector('#view').innerText) }));
  // the normal mode: everything erased, then the box ticked at once: the session starts, it is not said to be over
  const nm = await (await b.newContext({ viewport: { width: 1366, height: 768 } })).newPage(); nm.on('pageerror', (x) => errs.push(x.message));
  await nm.goto(base + '/#/profil'); await nm.waitForSelector('#pf-partage', { timeout: 60000 }); await nm.evaluate((c) => { store.set('profile', { statut: 'terminale', serie: 'bt', mention: 'tb' }); voeux.add(c); return viewProfil(); }, code);
  await nm.click('#pf-erase-all'); await nm.click('#pf-erase-all-yes'); const vide = await nm.evaluate(() => [localStorage.getItem('voeux'), !!document.querySelector('#pf-fin')]); await nm.click('#pf-partage'); await nm.waitForSelector('#pf-fin');
  const commence = await nm.evaluate(() => [partageOn(), document.querySelector('#pf-fin').innerText.includes('Tout est effacé'), document.querySelector('#pf-fin').innerText.includes("Rien n'est enregistré pour l'instant.")]);
  // a browser that reads but no longer writes, over someone's profile and list: it is said, on a phone and on a computer, and « Mon profil » stays shut
  const muet = [];
  for (const o of [{ ...devices['Pixel 5'] }, { viewport: { width: 1366, height: 768 } }]) {
    const mx = await b.newContext(o), q = await mx.newPage(); q.on('pageerror', (x) => errs.push('mute: ' + x.message));
    await q.goto(base + '/#/aide'); await q.waitForSelector('#view h1', { timeout: 60000 }); await q.evaluate((c) => { store.set('profile', { statut: 'terminale', serie: 'bt', mention: 'tb' }); voeux.add(c); }, code);
    await q.evaluate(() => { Storage.prototype.setItem = () => { throw new DOMException('full', 'QuotaExceededError'); }; location.hash = '#/classe'; });
    if (o.hasTouch) await q.click('#cl-lycee');
    await q.waitForSelector('#cl-refus', { timeout: 10000 }).catch(() => {}); await q.waitForTimeout(300);
    const dit = (id) => q.evaluate((i) => [location.hash, document.getElementById(i)?.innerText || '', !!document.querySelector('#pf'), localStorage.getItem('voeux') !== null, document.documentElement.scrollWidth <= innerWidth], id); muet.push(await dit('cl-refus'));
    await q.evaluate(() => { location.hash = '#/'; }); await q.waitForSelector('#pas-vous'); await q.click('#pas-vous summary'); await q.click('#pv-partage'); await q.waitForSelector('#pv-refus', { timeout: 10000 }).catch(() => {}); await q.waitForTimeout(300); muet.push(await dit('pv-refus'));
  }
  // a browser that refuses all site data: naming either storage throws. Every page of this subject is still drawn
  const no = await b.newContext({ ...devices['Pixel 5'] }); await no.addInitScript(() => { for (const k of ['localStorage', 'sessionStorage']) Object.defineProperty(window, k, { configurable: true, get() { throw new DOMException('no', 'SecurityError'); } }); });
  const r = await no.newPage(); r.on('pageerror', (x) => errs.push('refused: ' + x.message)); const refuse = [];
  for (const [h, sel] of [['#/profil', '#pf'], ['#/profil/fin', '#pf'], ['#/voeux', '#view h1'], ['#/', '#view h1'], ['#/classe', '#cl-tel']]) {
    await r.goto('about:blank'); await r.goto(base + '/' + h); await r.waitForSelector(sel, { timeout: 15000 }).catch(() => {});
    refuse.push(await r.evaluate((s) => !!document.querySelector(s) && !/indisponible/i.test(document.querySelector('#view').innerText), sel)); }
  // sprint 13.5: someone else's phone. The question is answered on the home page: their average is never on the screen
  const au = await b.newContext({ ...devices['Pixel 5'] }); const h = await au.newPage(); h.on('pageerror', (x) => errs.push('home: ' + x.message)); await h.goto(base + '/');
  const note = (m = '9[.,]2|rattrapage') => h.evaluate((x) => new RegExp(x).test(document.body.innerText), m), pose = (p) => h.evaluate(([c, x]) => { localStorage.clear(); sessionStorage.clear(); localStorage.setItem('voeux', JSON.stringify([c])); if (x) localStorage.setItem('profile', JSON.stringify({ statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'rattrapage', moyenne: 9.2 })); }, [code, p]);
  const autre = []; await pose(true); await h.reload(); await h.waitForSelector('#pas-vous');
  autre.push(await note(), await h.evaluate(() => { const r = document.querySelector('#pas-vous summary').getBoundingClientRect(); return r.height >= 44 && document.documentElement.scrollWidth <= innerWidth; }));
  await h.click('#pas-vous summary'); autre.push(await note()); const colle = [], coller = async (pg, sel) => colle.push(await pg.evaluate((q) => { const t = document.querySelector(q)?.innerText || ''; return t.includes('«\u00a0Mon profil\u00a0»') && !/«[ \n]|[ \n]»/.test(t); }, sel));      // « is never left alone at the end of a line
  await coller(h, '#pas-vous'); await h.click('#pv-partage'); await h.waitForSelector('#pf-avant'); autre.push(await note('9[.,]2'), await h.evaluate(() => partageOn() && localStorage.getItem('voeux') !== null));
  // review of 31 December 2026: a transfer read by the person before, then « Ouvrir une séance vide »: « Précédent » does not show it
  await h.goto('about:blank'); await h.goto(base + '/'); await pose(true); await h.reload(); await h.waitForSelector('#pas-vous'); await h.evaluate((c) => { location.hash = `#/transfert/l=${c}&s=bg&a=MATHS&b=SES&m=rattrapage&n=9.2`; }, code); await h.waitForSelector('#tf-install');
  const lu = await note('9[.,]2'); await h.evaluate(() => { location.hash = '#/'; }); await h.waitForSelector('#pas-vous summary'); await h.click('#pas-vous summary'); await h.click('#pv-partage'); await h.waitForSelector('#pf-avant');
  const retours = [lu]; for (let i = 0; i < 3; i++) { await h.goBack().catch(() => {}); await h.waitForTimeout(500); retours.push(await note('9[.,]2')); }
  // the header (a computer) and the bar (a phone), on every page: the profile without its average nor its mention; « Mon profil » still says them
  const tete = []; await pose(true); const large = await b.newContext({ viewport: { width: 1366, height: 768 } }), w = await large.newPage(); w.on('pageerror', (x) => errs.push('header: ' + x.message)); await w.goto(base + '/'); await w.evaluate(([c, x]) => { localStorage.setItem('voeux', JSON.stringify([c])); localStorage.setItem('profile', JSON.stringify(x)); }, [code, { statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'rattrapage', moyenne: 9.2 }]);
  for (const q of [w, h]) for (const a of ['#/', '#/voeux', '#/f/' + code, '#/carte', '#/parcours', '#/calendrier', '#/profil', '#/classe']) { if (q === w && a === '#/classe') continue; await q.goto('about:blank'); await q.goto(base + '/' + a); await q.waitForSelector('#view h1'); await q.waitForTimeout(500);
    const t = await q.evaluate(() => ['profile-chip', 'profile-bar'].map((i) => document.getElementById(i).textContent).join(' | ')); if (/\/20|rattrapage|mention/.test(t) || !/Mathématiques|Maths/.test(t) || !/SES/.test(t)) tete.push([a, t.slice(0, 200)]); if (a === '#/profil') tete.push(await q.evaluate(() => /bac au rattrapage/.test(document.querySelector('#view').innerText) && /9,2\/20/.test(document.querySelector('#view').innerText))); }
  await large.close(); await pose(true); await h.goto('about:blank'); await h.goto(base + '/'); await h.click('#pas-vous summary'); await h.click('#pv-partage'); await h.waitForSelector('#pf-avant');
  // the tab is closed and the site opened again: the list left aside is not a list lost
  const g = await au.newPage(); g.on('pageerror', (x) => errs.push('again: ' + x.message)); await h.goto('about:blank');
  const texte = (sel) => g.evaluate((s) => { const t = document.querySelector(s); return !!t && /étaient déjà sur cet appareil/.test(t.innerText) && document.documentElement.scrollWidth <= innerWidth; }, sel);
  await g.goto(base + '/'); await g.waitForSelector('#view h1'); const rouvert = [await texte('#home-avant'), await g.evaluate(() => /reste dans ce navigateur/.test(document.body.innerText))];
  await g.goto(base + '/#/voeux'); await g.waitForSelector('#vx-partage'); rouvert.push(await texte('#vx-partage')); await g.click('#vx-partage a.lien-seul'); await g.waitForSelector('#pf-avant');
  await g.click('#pf-avant summary'); rouvert.push((await g.innerText('#pf-avant-quitter')).replace(/\u00a0/g, ' ')); await g.click('#pf-avant-quitter'); await g.click('#pf-quitter-oui'); rouvert.push(await g.evaluate(() => !partageOn() && voeux.get().length === 1)); await g.close();
  // an erase question left open on the home page is folded at the next visit
  await h.goto(base + '/'); await pose(true); await h.goto('about:blank'); await h.goto(base + '/'); await h.click('#pas-vous summary'); await h.click('#pv-efface'); await h.goto(base + '/#/calendrier'); await h.waitForTimeout(400); await h.goto(base + '/#/'); await h.waitForSelector('#pas-vous'); rouvert.push(await h.locator('#pv-oui').count());
  await pose(true); await h.goto('about:blank'); await h.goto(base + '/'); await h.click('#pas-vous summary'); await h.click('#pv-efface'); await h.click('#pv-oui'); await h.waitForSelector('#pv-fait'); await coller(h, '#pv-fait'); autre.push(await h.evaluate(() => localStorage.getItem('voeux') === null && localStorage.getItem('profile') === null));
  await pose(false); await h.goto('about:blank'); await h.goto(base + '/'); await h.waitForSelector('#view h1'); autre.push(await h.evaluate(() => document.querySelectorAll('#pas-vous').length));
  // answers typed and not saved: they do not outlive « Effacer »
  await h.goto(base + '/#/profil'); await h.waitForSelector('#pf'); await h.evaluate(() => { const m = document.querySelector('#pf [name=moyenne]'); m.closest('details').open = true; }); await h.fill('#pf [name=moyenne]', '9,2'); await h.press('#pf [name=moyenne]', 'Tab');
  await h.waitForTimeout(300); const saisi = await h.inputValue('#pf [name=moyenne]');
  await h.click('#pas-vous summary'); await h.click('#pv-efface'); await h.click('#pv-oui'); await h.waitForSelector('#pv-fait'); autre.push(saisi !== '' && (await h.inputValue('#pf [name=moyenne]')) === '');
  process.stdout.write(JSON.stringify({ retours, tete, colle, encore, vide, commence, muet, rouvert, autre, refuse, blank, gone, ls, ss, info, tab2, next, back, errs, question, tel, demande, annule, ligne, ouvert, pcq, fin, reste, fait, dejaLa, ferme }));
  await b.close();
})();
"""


@check("PT3 browser: shared computer ticked on a phone: localStorage keeps the flag only, a new tab is empty, 0 JS errors")
def pt3(c: Ctx):
    if not (c.browser and c.real and NODE):
        return True, "browser check skipped (--browser with the real warehouse)"
    import socket
    import subprocess
    import time
    import urllib.request
    import duckdb
    con = duckdb.connect(str(c.db), read_only=True)
    code = con.execute("SELECT max(cod_aff_form) FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchone()[0]
    con.close()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT,
                           env={**os.environ, "SUPTRACKER_DB": str(c.db), "SUPTRACKER_ANALYTICS": "off"},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=2)
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        r = nodefile.run([NODE, "-e", BROWSER, f"http://127.0.0.1:{port}", str(code)], capture_output=True, text=True,
                         timeout=300, cwd=ROOT)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    if r.returncode:
        return False, r.stderr[-300:]
    o = json.loads(r.stdout)
    bad = []
    if o["blank"] != {"profile": None, "voeux": 0, "tab": False, "offered": False} or not o["gone"]:
        bad.append(("student B meets student A's data", o["blank"], o["gone"]))
    if o["ls"] != ["ordiPartage", "ordiPartageSeance"]:        # the flag and the date of the class session
        bad.append(("localStorage", o["ls"]))
    if "profile" not in o["ss"] or "voeux" not in o["ss"]:
        bad.append(("sessionStorage", o["ss"]))
    if not o["info"]:
        bad.append("the mode is not said on the page")
    if o["tab2"] != {"profile": None, "voeux": 0}:
        bad.append(("a new tab sees the data", o["tab2"]))
    if o["next"] != {"profile": None, "voeux": 0, "hash": "#/profil"}:
        bad.append(("#/classe in the tab left open", o["next"]))
    if o["back"] != {"voeux": 1, "neuf": False}:
        bad.append(("« Back » starts another session", o["back"]))
    if o["question"] != {"on": False, "voeux": 1, "petits": 0} or o["tel"] != {"on": False, "voeux": 1, "fin": False, "cles": "profile,voeux"}:
        bad.append(("the phone", o["question"], o["tel"]))
    if o["encore"] != ["cl-non", True, True, 0, True, "cl-teltrue"]:
        bad.append(("« Mon téléphone » over someone else's data", o["encore"]))
    if o["demande"] != {"focus": "pf-avant-non", "dit": True, "la": True} or not o["annule"]:
        bad.append(("the earlier list erased without its question", o["demande"], o["annule"]))
    if "s'efface quand vous fermez l'onglet" not in o["ligne"].replace("’", "'") or not o["ouvert"] or o["pcq"]:
        bad.append(("the line of « Mes vœux », or a computer asked", o["ligne"], o["ouvert"], o["pcq"]))
    if not o["dejaLa"] or not o["ferme"]:
        bad.append(("« Mes vœux » silent on the data already there, or a question still open at the next visit", o["dejaLa"], o["ferme"]))
    if o["fin"] != {"vu": True, "focus": "Fin de séance", "avant": True, "un": 1} or o["reste"] != [1, "pf-fin-non"]:
        bad.append(("the end of the session", o["fin"], o["reste"]))
    if o["fait"] != {"voeux": 0, "profile": None, "focus": "pf-fin-fait", "role": "status", "dit": "Tout est effacé. Fermez maintenant cet onglet.", "contredit": False}:
        bad.append(("once erased", o["fait"]))
    if o["vide"] != [None, False] or o["commence"] != [True, False, True]:
        bad.append(("a session that starts, after an erase in the normal mode", o["vide"], o["commence"]))
    refus = "La séance ne s'est pas ouverte : votre navigateur empêche SupCompass d'enregistrer. Sortez de la navigation privée, ou essayez un autre navigateur."
    if [[h, " ".join(t.split()), *x] for h, t, *x in o["muet"]] != [["#/classe", refus, False, True, True], ["#/", refus, False, True, True]] * 2:
        bad.append(("a browser that no longer writes", o["muet"]))
    if o["autre"] != [False, True, False, False, True, True, 1, True]:
        bad.append(("« Ce n'est pas vous ? » on a phone's home page", o["autre"]))
    if o["rouvert"] != [True, False, True, "C'est mon appareil : quitter ce mode", True, 0]:
        bad.append(("the site opened again after « Ouvrir une séance vide »", o["rouvert"]))
    if o["retours"] != [True, False, False, False]:
        bad.append(("« Précédent » after « Ouvrir une séance vide » shows the transfer of the person before", o["retours"]))
    if o["colle"] != [True, True]:
        bad.append(("a guillemet of « Mon profil » can stand alone at the end of a line", o["colle"]))
    if o["tete"] != [True, True]:
        bad.append(("the average or the mention in the header or the phone bar, or missing from « Mon profil »", o["tete"][:3]))
    if o["refuse"] != [True] * 5:
        bad.append(("a page not drawn when the browser refuses to store", o["refuse"]))
    if o["errs"]:
        bad.append(("JS errors", o["errs"][:2]))
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ PT4
def indicator_problems(analytics_src: str, js: str, db: Path | None) -> list:
    import types
    bad = []
    A = types.ModuleType("suptracker._pt_analytics")
    A.__package__, A.__file__ = "suptracker", str(ROOT / "suptracker" / "analytics.py")
    sys.modules[A.__name__] = A
    try:
        exec(compile(analytics_src, A.__file__, "exec"), A.__dict__)
        good = [{"t": "liste", "sure": True}, {"t": "liste", "sure": False}]
        refused = [{"t": "liste"}, {"t": "liste", "sure": "oui"}, {"t": "liste", "sure": 1}, {"t": "liste", "sure": True, "cod": "12"},
                   {"t": "liste", "sure": True, "ids": ["1", "2"]}, {"t": "liste", "sure": None}]
        for e in good:
            try:
                if A.validate_client_event(e) != ("liste", {"sure": e["sure"]}):
                    bad.append(("validated as", e))
            except A.Rejected:
                bad.append(("refused", e))
        for e in refused:
            try:
                A.validate_client_event(e)
                bad.append(("accepted", e))
            except A.Rejected:
                pass
        from datetime import date
        day = date(2027, 2, 1)
        k = A._day_keys(day)
        o1 = A.ops_for("liste", {"sure": True}, "v1", day)
        o2 = A.ops_for("liste", {"sure": False}, "v1", day)
        tok = [x for x in o1 + o2 if x[0] == "o"]
        if len(tok) != 2 or tok[0][4] != tok[1][4] or tok[0][2] != "liste:oui" or tok[1][2] != "liste:non" or tok[0][1] != k["d"]:
            bad.append(("one answer per visitor-day, first wins", tok))
        if any("cod" in repr(x) or "voeu" in repr(x).lower() for x in o1):
            bad.append("the list leaks into the counters")
        # the dashboard figure through the real store, under and over K_ANON
        tmp = tempfile.mkdtemp(prefix="pt-an-")
        A.reset_store(A.SqliteStore(Path(tmp) / "c.sqlite"))
        os.environ.pop("UPSTASH_REDIS_REST_URL", None)
        os.environ.pop("KV_REST_API_URL", None)

        def run_day(sures):
            A.reset_store(A.SqliteStore(Path(tempfile.mkdtemp(prefix="pt-an-")) / "c.sqlite"))
            for i, s in enumerate(sures):
                A.record("liste", {"sure": s}, {"x-real-ip": f"10.9.0.{i + 1}", "user-agent": "Mozilla/5.0 PT"})
                A.record("liste", {"sure": not s}, {"x-real-ip": f"10.9.0.{i + 1}", "user-agent": "Mozilla/5.0 PT"})   # same visitor: ignored
            return A.summarize(7).get("liste")
        low = run_day([True, False])
        high = run_day([True, True, True, False])
        if not low or low.get("share") is not None or low.get("oui") is not None or not low.get("hidden"):
            bad.append(("under K_ANON something shown", low))
        if not high or high.get("oui") != 3 or high.get("non") != 1 or abs((high.get("share") or 0) - 0.75) > 1e-9 \
                or not (high.get("ci") and 0 <= high["ci"][0] <= 0.75 <= high["ci"][1] <= 1):
            bad.append(("dashboard figure", high))
    except Exception as e:  # noqa: BLE001
        bad.append(("crash", f"{type(e).__name__}: {e}"))
    finally:
        sys.modules.pop(A.__name__, None)
    calls = re.findall(r'track\("liste",[^\n]*', js)
    i = js.find("async function viewVoeux(")
    vv = js[i: js.find("\n}\n", i)] if i >= 0 else ""
    if len(calls) != 1 or 'track("liste", { sure: L.securite_sure > 0 });' not in vv:
        bad.append(("the page's beacon", calls))
    j = js.find("async function viewVoeuxReo(")
    if j >= 0 and 'track("liste"' in js[j: js.find("\n}\n", j)]:
        bad.append("sent outside terminale (no zone there)")
    return bad


@check("PT4 indicator: { t: liste, sure: bool } only; one answer per visitor-day; nothing shown under K_ANON; sent once from Mes vœux")
def pt4(c: Ctx):
    import os as _os
    saved = _os.environ.get("SUPTRACKER_ANALYTICS")
    _os.environ["SUPTRACKER_ANALYTICS"] = "on"
    try:
        bad = indicator_problems(c.src["analytics"], c.js, c.db)
    finally:
        if saved is None:
            _os.environ.pop("SUPTRACKER_ANALYTICS", None)
        else:
            _os.environ["SUPTRACKER_ANALYTICS"] = saved
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ PT5
def text_of(fragment: str) -> str:
    import html
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


@check("PT5 words: the privacy page says the box, the indicator and 6 months; Mes vœux and the dashboard say the indicator")
def pt5(c: Ctx):
    import importlib
    CT = importlib.import_module("suptracker.contact")
    LG = importlib.import_module("suptracker.legal")
    try:
        t = text_of(c.page if hasattr(c, "page") else LG.confidentialite())
        tc = text_of(LG.contact()) if hasattr(LG, "contact") else ""
    except Exception as e:  # noqa: BLE001
        return False, f"page: {e}"
    need = {
        "the box": "cochez dans « Mon profil » la case « Ordinateur partagé »" in t and "s'effacent quand vous le fermez" in t,
        "the indicator": "il compte une seule réponse, oui ou non" in t and "Ni la liste ni ses formations ne sont envoyées" in t
        and "au moins 3 réponses" in t,
        "6 months (page)": f"{OWN_MONTHS} mois" in t and "12 mois" not in t,
        "6 months (code)": getattr(CT, "RETENTION_DAYS", None) == OWN_DAYS and CT.retention_months() == OWN_MONTHS,
        "6 months (contact page)": not tc or (f"{OWN_MONTHS} mois" in tc and "12 mois" not in tc),
        "Mes vœux": "si votre liste compte au moins un vœu de sécurité solide (oui ou non)" in c.js,
        "the class tab erases itself only": all(c.js.count('Tout effacer de ${' + x + ' ? "cet onglet" : "ce navigateur"}') == 1 for x in ("ongletSeul()", "eraseSeul"))
            and "eraseSeul = ongletSeul();" in c.js and "eraseAllData(eraseSeul);" in c.js and 'eraseAllData(seul); all("#pf-fin-fait");' in c.js,
        "dashboard": "L'indicateur de réussite compte, une fois par visiteur et par jour" in c.stats_js
        and "${listeIndic(d.liste)}" in c.stats_js,
    }
    bad = [k for k, v in need.items() if not v]
    return not bad, f"missing {bad}"


# ------------------------------------------------------------------ PT6
@check("PT6 wiring and docs: README, CLAUDE.md, test file and its CI duration, PT3 in the nightly browser suite")
def pt6(c: Ctx):
    durations = (ROOT / "tests" / "durations.json").read_text()
    need = {"README": "## Ordinateur partagé, indicateur de réussite (sprint 1, PR 1.2b" in c.readme,
            "CLAUDE.md": "**Shared computer and success indicator (sprint 1, PR 1.2b" in c.claude,
            "test file": (ROOT / "tests" / "test_partage.py").exists() and '"tests/test_partage.py"' in durations,
            "nightly": '"partage": ("PT3",)' in c.nightly}
    bad = [k for k, v in need.items() if not v]
    return not bad, f"missing {bad}"


# ------------------------------------------------------------------ PT8
def retention_problems(CT) -> list:
    """Messages stored under the former 12-month TTL (Codex, PR #139): every read caps them at their day + 183 days."""
    import time
    from datetime import date, timedelta
    bad = []
    now, today = time.time(), date.today()

    def rec(days_ago, n):
        d = today - timedelta(days=days_ago)
        mid = f"{d:%Y%m%d}-{n:012x}"
        return mid, json.dumps({"id": mid, "jour": d.isoformat(), "type": "autre", "message": "x" * 12, "page": None, "code": None,
                                "email": None})
    old, recent, fresh = rec(OWN_DAYS + 17, 1), rec(100, 2), rec(1, 3)
    st = CT.SqliteStore(Path(tempfile.mkdtemp(prefix="pt-ct-")) / "c.sqlite")
    saved = CT._STORE
    CT.reset_store(st)
    try:
        for mid, v in (old, recent, fresh):
            st.put(f"{CT.PREFIX}:msg:{mid}", v, 365 * 86400)             # stored before PR 1.2b: a 12-month TTL
        got = [m["id"] for m in CT.messages()]
        if old[0] in got or recent[0] not in got or fresh[0] not in got:
            bad.append(("messages read", got))
        with st._db() as c:
            exp = {k.rsplit(":", 1)[1]: e for k, _, e in c.execute("SELECT * FROM msg")}
        if old[0] in exp:
            bad.append("an expired message is still stored")
        for mid, days_ago in ((recent[0], 100), (fresh[0], 1)):
            left = (exp.get(mid, 0) - now) / 86400
            if not (OWN_DAYS - days_ago - 1 <= left <= OWN_DAYS - days_ago + 1.01):
                bad.append(("expiry not capped at the day + 183", mid, round(left, 1)))
    finally:
        CT.reset_store(saved)
    # Upstash: the same rule through its commands (a fake REST endpoint)
    calls = []
    up = CT.UpstashStore("https://example.invalid", "t")
    values = {f"{CT.PREFIX}:msg:{m}": v for m, v in (old, recent)}

    def fake(path, body):
        calls.append(body[0] if isinstance(body[0], str) else body[0][0])
        if body[0] == "SCAN":
            return {"result": ["0", list(values)]}
        if body[0] == "MGET":
            return {"result": [values[k] for k in body[1:]]}
        if body[0] == "DEL":
            values.pop(body[1], None)
            return {"result": 1}
        return {"result": 1}
    up._call = fake
    CT.reset_store(up)
    try:
        CT.enforce_retention(now)
    finally:
        CT.reset_store(saved)
    if calls.count("DEL") != 1 or calls.count("EXPIREAT") != 1:
        bad.append(("upstash commands", calls))
    return bad


@check("PT8 messages stored under the 12-month TTL: every read deletes the ones past 183 days and caps the others (SQLite, Upstash)")
def pt8(c: Ctx):
    import types
    CT = types.ModuleType("suptracker._pt_contact")
    CT.__package__, CT.__file__ = "suptracker", str(ROOT / "suptracker" / "contact.py")
    sys.modules[CT.__name__] = CT
    try:
        exec(compile(c.src["contact"], CT.__file__, "exec"), CT.__dict__)
        bad = retention_problems(CT)
    except Exception as e:  # noqa: BLE001
        bad = [("crash", f"{type(e).__name__}: {e}")]
    finally:
        sys.modules.pop(CT.__name__, None)
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ PT7
@check("PT9 the class kit leads to the class link, never to the box, and names the button that a class tab shows")
def pt9(c: Ctx):
    i, j = c.js.index("const KIT_INTRO"), c.js.index("async function viewKit")
    kit, sheet = c.js[i:j], c.js[j:c.js.index("\n}\n", j)]
    fin, bad = "« Fin de séance : tout effacer maintenant »", []
    for old in ("Tout effacer de ce navigateur", "Je suis sur un ordinateur partagé", "« Ordinateur partagé »"):
        if old in kit or old in sheet:
            bad.append(("the kit still says", old))
    got = (kit.count("lien de classe"), kit.count(fin), sheet.count(fin), kit.count("l'adresse du site suivie de « #/classe »"))
    if got != (10, 4, 1, 1) or "<strong>Sur un ordinateur de la salle :</strong> <span>${esc(site)}#/classe</span>" not in kit or sheet.count("${kitAdresses(site") != 2:
        bad.append(("class link, button in the kit, on the sheet, address told", got))
    if 'id="pf-partage-erase">' + fin.strip("« »") + "</button>" not in c.js:
        bad.append("the button named by the kit is not on « Mon profil »")
    return not bad, f"{bad}" if bad else f"{got[0]} mentions of the class link, the button named {got[1] + got[2]} times as « Mon profil » prints it"


FIN_PROG = r"""
function mk() { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)),
  removeItem: (k) => m.delete(k), keys: () => [...m.keys()].sort() }; }
let localStorage = mk(), sessionStorage = mk(), souris = false, screen = { width: 390, height: 844 };
const matchMedia = (q) => ({ matches: q === "(pointer: coarse)" && !souris }), esc = String, fmt = String;
const elems = {}; let html = ""; const $view = { dataset: {}, set innerHTML(v) { html = v; } };
const document = { getElementById: (id) => (html.includes(`id="${id}"`) ? (elems[id] = elems[id] || {}) : null) };
const location = { replace: (h) => { out.va = h; }, reload: () => { out.recharge = true; } }, history = { replaceState() {} };
const suivi = []; const gardeFocus = (d, sels) => { suivi.push(sels.find((q) => q === "h1" || document.getElementById(q.split(" ")[0].slice(1)))); };
const lire = (k) => { try { return JSON.parse(lsStore().getItem(k)) || []; } catch (_) { return []; } };
const voeux = { get: () => lire("voeux"), render() {} }, voeuxApp = { get: () => lire("voeuxApp") }, basket = { render() {} }, profileBar = { render() {} };
const store = { get(k, d) { try { return JSON.parse(lsStore().getItem(k)) ?? d; } catch (_) { return d; } } };
const transferCard = () => (voeux.get().length || lsStore().getItem("profile") ? "[TRANSFERT]" : "");
__BLOCK__
const out = {};
const page = () => { for (const k in elems) delete elems[k]; html = partageAvantHtml() + finSeanceCard() + partageCard(); bindPartage(page, () => {}); return html; };
const clic = (id) => { if (!html.includes(`id="${id}"`)) throw new Error("no " + id); elems[id].onclick(); };
out.tel = [telephone()]; screen = { width: 844, height: 390 }; out.tel.push(telephone());
screen = { width: 810, height: 1080 }; out.tel.push(telephone()); screen = { width: 390, height: 844 }; souris = true; out.tel.push(telephone()); souris = false;
// the phone holds a list; the class link was opened there before, and another list begun in the tab
localStorage.setItem("voeux", '["1","2"]'); localStorage.setItem("profile", '{"serie":"bg"}');
viewClasse(); out.vide = [partageOn(), html.includes("contient déjà")];
partageClasse(); sessionStorage.setItem("voeux", '["2","3"]'); sessionStorage.setItem("projet", '{"3":"x"}'); sessionStorage.setItem("profile", '{"serie":"bp"}');
viewClasse(); out.dit = [html.includes("contient déjà un profil, une liste de vœux et des projets motivés. Il sera vidé si vous choisissez cette réponse."), html.includes("tout s'efface quand vous fermez l'onglet."), html.includes("Vous les retrouverez chez vous.")];
// review of 31 December 2026: what the mode had set aside may be someone else's. Asked first; what it replaces, and what joins it, is said
const etat = () => JSON.stringify([localStorage, sessionStorage].map((x) => x.keys().map((k) => [k, x.getItem(k)]))); let avantQ = etat(); clic("cl-tel");
out.revient = [suivi.at(-1), html.includes("Voici ce qui va revenir à l'écran : un profil et une liste de vœux. Est-ce bien à vous ?"), html.includes("Attention : ce qui était déjà là remplacera ce que vous venez de saisir : un profil.</p>"),
  html.includes("Cet onglet y ajoutera : une liste de vœux et des projets motivés.</p>"), etat() === avantQ, out.va === undefined];
clic("cl-non"); out.non = [suivi.at(-1), html.includes('id="cl-lycee"'), etat() === avantQ, partageOn()]; clic("cl-tel"); clic("cl-oui");
out.garde = { va: out.va, on: partageOn(), voeux: lire("voeux"), profile: store.get("profile"), projet: store.get("projet"), ls: localStorage.keys(), ss: sessionStorage.keys() };
// a school computer: an earlier list, then the pupil's own
viewClasse(); clic("cl-lycee"); page(); const mots = ["un profil", "une liste de vœux"];
// nothing typed yet: only the earlier data go, so no « aussi »; « Mes vœux » says they are there, never what they hold
clic("pf-partage-erase"); out.seulAvant = html.includes("Ce qui était là avant vous sera effacé : un profil, une liste de vœux et des projets motivés."); clic("pf-fin-non"); out.la = voeuxPartage();
clic("pf-avant-del"); out.demande = [suivi.at(-1), mots.every((m) => html.includes(m)), localStorage.getItem("voeux") !== null];
clic("pf-avant-non"); out.annule = [suivi.at(-1), localStorage.getItem("voeux") !== null];
sessionStorage.setItem("voeux", '["7"]'); page(); clic("pf-partage-erase");
out.avant = [suivi.at(-1), html.includes("Ce qui était là avant vous sera effacé aussi : un profil"), html.includes("Votre liste compte 1 formation."), lire("voeux").length];
clic("pf-fin-non"); clic("pf-avant-del"); clic("pf-avant-oui"); out.parti = [localStorage.getItem("voeux"), html.includes("pf-avant"), voeuxPartage().includes("Des données")];
out.ordre = [html.indexOf("[TRANSFERT]") > 0 && html.indexOf("[TRANSFERT]") < html.indexOf("pf-partage-erase"), html.includes('href="#/une-page"'), html.split("Fin de séance</h2>").length, html.includes("rouillons")];
clic("pf-partage-erase"); clic("pf-fin-oui");
out.fini = { focus: suivi.at(-1), dit: html.includes('role="status"><strong>Tout est effacé.</strong> Fermez maintenant cet onglet.'), reste: hasSiteData(), contredit: /avant de (le|fermer)|Emportez|TRANSFERT/i.test(html) };
sessionStorage.setItem("profile", '{"serie":"bg"}'); page(); out.reprend = [html.includes("Tout est effacé"), html.includes("1. Emportez vos réponses")];
clic("pf-partage-erase"); out.profilSeul = [hasSiteData(), html.includes("Tout est effacé")];
// an apprenticeship list, a draft or a lead alone is asked about too, and the drafts the transfer leaves behind are said
const seule = (k, v) => { sessionStorage.removeItem("profile"); sessionStorage.setItem(k, v); page(); clic("pf-partage-erase"); const o = [suivi.at(-1), sessionStorage.getItem(k) !== null, html.includes("Vos brouillons de projets motivés aussi : le transfert ne les contient pas."), html.includes("Votre liste compte 1 formation.")]; clic("pf-fin-oui"); return o; };
out.seules = [seule("voeuxApp", '["5"]'), seule("pistes", '["x"]'), seule("projet", '{"3":"x"}')];
// the class link in a tab that holds a session: the page is loaded again, its memory goes too
sessionStorage.setItem("voeux", '["7"]'); out.recharge = false; viewClasse(); clic("cl-lycee"); out.rechargee = [out.recharge, sessionStorage.getItem("voeux")]; delete out.recharge;
// nothing set aside: « Mon téléphone » asks nothing more. Then what is replaced and what is joined, kind by kind
{ const [l, s] = [localStorage, sessionStorage]; localStorage = mk(); sessionStorage = mk(); partageClasse(); sessionStorage.setItem("voeux", '["7"]'); out.va = ""; viewClasse(); clic("cl-tel"); out.direct = [out.va, lire("voeux"), partageOn()];
  out.suite = [['["1","2"]', '["1"]', "voeux"], ['["1"]', '["2"]', "voeux"], [null, '{"a":1}', "profile"], ['{"a":1}', '{"a":1}', "profile"], ['{"a":1}', '{"a":2}', "profile"], ['{"n":"X"}', '{"n":"Y"}', "villeDepart"], ['{"3":"x"}', '{"4":"y"}', "projet"], ['{"3":"x"}', '{"3":"y"}', "projet"], ['{', '["2"]', "voeux"]]
    .map(([la, ici, k]) => { localStorage = mk(); sessionStorage = mk(); if (la) localStorage.setItem(k, la); sessionStorage.setItem(k, ici); return partageSuite().slice(0, 2).map((x) => (x ? 1 : 0)).join(""); });
  // review of 31 December 2026: 28 and 9 on the phone, 6 and 6 in the tab: the lists keep 30 and 10, so 4 and 5 are left out, and it is said
  const n = (d, k) => JSON.stringify(Array.from({ length: k }, (_, i) => String(d + i))), cas = (...l) => { localStorage = mk(); sessionStorage = mk(); partageClasse(); localStorage.setItem(AVANT_KEY, "1"); l.forEach(([k, la, ici]) => { localStorage.setItem(k, la); sessionStorage.setItem(k, ici); }); viewClasse(true); return (html.match(/faute de place, une partie de cet onglet ne sera pas gardée : ([^<]*)\.<\/p>/) || [])[1] || ""; };
  out.trop = [cas(["voeux", n(1, 28), n(27, 8)], ["voeuxApp", n(1, 9), n(50, 6)]), html.includes("y ajoutera : une liste de vœux et des vœux en apprentissage."), cas(["voeux", n(1, 30), n(31, 1)]), html.includes("y ajoutera"), cas(["voeux", n(1, 28), n(27, 4)]), cas(["voeux", n(1, 30), n(1, 30)]), cas(["pistes", n(1, 10), n(1, 11)], ["basket", n(1, 6), n(5, 4)])];
  [localStorage, sessionStorage] = [l, s]; }
// every kind of data at once: no sentence over 30 words, and « ce que vous aviez » for the person whose data they are
const tout = (s) => PARTAGE_NOMS.forEach(([k]) => s.setItem(k, k === "projet" || k === "profile" ? '{"3":"x"}' : '["1"]'));
sessionStorage = mk(); tout(localStorage); localStorage.setItem(AVANT_KEY, "1"); tout(sessionStorage); viewClasse(); out.pages = [html]; viewClasse(true); out.pages.push(html); for (const k in PLACES) { localStorage.setItem(k, JSON.stringify(Array(30).fill("a"))); sessionStorage.setItem(k, '["b","c"]'); } viewClasse(true); out.pages.push(html); tout(localStorage); tout(sessionStorage); sessionStorage.setItem("profile", "{}1"); sessionStorage.setItem("projet", '{"3":"y"}'); sessionStorage.setItem("villeDepart", '"L"'); viewClasse(true); out.pages.push(html);
for (const moi of ["0", "1"]) { sessionStorage.setItem(MOI_KEY, moi); for (const q of ["", "avant", "fin", "quitter"]) { partageDemande = q; out.pages.push(page()); } }
// owner, 2026-12-31: « appareil » on a phone, upright or turned; « ordinateur » on a tablet and on a computer
sessionStorage.setItem(MOI_KEY, "0"); partageDemande = ""; out.nom = [[390, 844, false], [844, 390, false], [810, 1080, false], [390, 844, true]].map(([width, height, s]) => { screen = { width, height }; souris = s; const h = page();
  return ["appareil", "ordinateur"].filter((m) => h.replace(/\u00a0/g, " ").includes(`>Vous êtes sur votre propre ${m} ?</summary>`) && h.includes(`id="pf-avant-quitter">C'est mon ${m} : quitter ce mode</button>`)).join(); }); screen = { width: 390, height: 844 }; souris = false;
partageDemande = "fin"; sessionStorage.setItem(MOI_KEY, "1"); page(); out.moi = [html.includes("Ce que vous aviez enregistré ici sera effacé aussi : un profil"), html.includes("avant vous")]; partageDemande = "";
sessionStorage = mk(); localStorage = mk(); partageSet(true);
out.ligne = voeuxPartage(); localStorage = mk(); sessionStorage = mk(); out.normal = [voeuxPartage(), finSeanceCard()];
// « Tout effacer de ce navigateur » in the normal mode, then the box: the session starts, the block does not say that it is over
partageFini = true; page(); const boite = document.getElementById("pf-partage"); boite.checked = true; boite.onchange(); out.commence = [partageOn(), html.includes("Tout est effacé"), html.includes("Rien n'est enregistré pour l'instant.")];
// a browser that reads but no longer writes, over someone's list: neither the class link nor « Un appareil du lycée » opens « Mon profil »
{ const plein2 = () => { const m = mk(); m.setItem("profile", '{"serie":"bg"}'); m.setItem("voeux", '["1"]'); m.setItem = () => { throw new Error("QuotaExceededError"); }; return m; }, dit = () => html.includes(`id="cl-refus" role="status">La séance ne s'est pas ouverte : votre navigateur empêche SupCompass d'enregistrer. Sortez de la navigation privée, ou essayez un autre navigateur.</p>`);
  localStorage = plein2(); sessionStorage = plein2(); sessionStorage.removeItem("profile"); sessionStorage.removeItem("voeux"); out.va = ""; viewClasse(); const avant2 = dit(); clic("cl-lycee"); out.muet = [avant2, dit(), html.includes('id="cl-tel"'), suivi.at(-1), out.va, partageOn(), localStorage.getItem("voeux")]; out.pages2 = html;
  souris = true; html = ""; classeOuvre(); out.muetPc = [dit(), html.includes('id="cl-tel"'), suivi.at(-1), out.va]; souris = false; }
// Codex, PR 445: a browser whose room runs out in the middle of the move. The profile fitted, the list did not: nothing may be lost, neither then nor at the
// next load, by any of the ways out of the mode; what was already on the phone is as it was; and it is said, with the focus on the sentence
{ const serre = (m, max) => { const set = m.setItem; m.setItem = (k, v) => { if (m.keys().reduce((n, x) => n + (x === k ? 0 : m.getItem(x).length), String(v).length) > max) throw new Error("QuotaExceededError"); set.call(m, k, v); }; return m; };
  const P = '{"serie":"bp"}', L = JSON.stringify(Array.from({ length: 12 }, (_, i) => String(9000 + i))), dit = (x) => html.includes(`id="pf-rate" role="status">Rien n'a changé : votre navigateur n'a plus de place pour enregistrer.${x}</p>`), T = " Ce que vous avez saisi est toujours dans cet onglet. Transférez votre liste avant de le fermer.";
  const fin = (va) => { const la = [localStorage.getItem("profile"), localStorage.getItem("voeux")]; partagePurge(); return [dit(T), suivi.at(-1), out.va === va, partageOn(), sessionStorage.getItem("profile") === P, sessionStorage.getItem("voeux") === L, la, (html.match(/pf-rate/g) || []).length]; };
  const neuf = (la) => { localStorage = serre(mk(), 60); sessionStorage = mk(); if (la) { localStorage.setItem("voeux", '["1"]'); localStorage.setItem("profile", "{}"); } out.va = "ici"; };
  neuf(); partageClasse(); sessionStorage.setItem("profile", P); sessionStorage.setItem("voeux", L); viewClasse(); clic("cl-tel"); out.pleinTel = fin("ici"); viewClasse(); out.pleinTel.push(html.includes("pf-rate"));
  neuf(true); partageClasse(); sessionStorage.setItem("profile", P); sessionStorage.setItem("voeux", L); viewClasse(); clic("cl-tel"); clic("cl-oui"); out.pleinTel2 = fin("ici");
  neuf(); partageSet(true); sessionStorage.setItem("profile", P); sessionStorage.setItem("voeux", L); page(); const b = document.getElementById("pf-partage"); b.checked = false; b.onchange(); out.pleinBoite = [...fin("ici"), html.includes('id="pf-partage" checked')];
  neuf(true); localStorage.removeItem("voeux"); localStorage.setItem("villeDepart", '{"nom":"Lyon"}'); partageSet(true); sessionStorage.setItem("profile", P); sessionStorage.setItem("voeux", L); page(); clic("pf-avant-quitter"); clic("pf-quitter-oui"); out.pleinQuitte = [...fin("ici"), localStorage.getItem("villeDepart")];
  // the other way round, and a tab that holds nothing: the earlier data stay where they were, and no list is said to be in the tab
  neuf(true); localStorage.setItem("profile", P); partageSet(true, true); sessionStorage = Object.assign(serre(sessionStorage, 15)); page(); clic("pf-avant-mine"); out.pleinMine = [dit(""), suivi.at(-1), partageMoi(), localStorage.getItem("voeux"), localStorage.getItem("profile") === P, sessionStorage.getItem("profile"), sessionStorage.getItem("voeux")];
  // what is put back is longer than what had replaced it, and another value had grown meanwhile: both are freed first (Codex, second round)
  neuf(); localStorage = mk(); localStorage.setItem("profile", "{}"); localStorage.setItem("voeux", L); localStorage.setItem("villeDepart", '{"nom":"Lyon"}'); partageSet(true, true); sessionStorage.setItem("profile", P); sessionStorage.setItem("voeux", '["1"]'); serre(sessionStorage, L.length + 10);
  sessionStorage.setItem("drill", "1"); page(); clic("pf-avant-mine"); out.pleinRendu = [html.includes("pf-rate"), sessionStorage.getItem("profile") === P, sessionStorage.getItem("voeux"), sessionStorage.getItem("drill"), localStorage.getItem("voeux") === L]; }
process.stdout.write(JSON.stringify(out));
"""


def phrases(page: str) -> list:
    """The sentences a block says: a paragraph, a button, a title or a line of a list ends one."""
    t = re.sub(r"</?(?:p|div|li|ul|h\d|button|summary|details|section|label)\b[^>]*>", "\n", page)
    return [" ".join(s.split()) for s in re.split(r"(?<=[.!?])\s+|\n", re.sub(r"<[^>]+>", "", t)) if s.strip()]


# « site data refused »: the browser throws as soon as localStorage or sessionStorage is NAMED, before any getItem
BLOQUE_PROG = FIN_PROG[:FIN_PROG.index("const out = {};")].replace("let localStorage = mk(), sessionStorage = mk(), souris", "let souris") + r"""
for (const k of ["localStorage", "sessionStorage"]) Object.defineProperty(globalThis, k, { configurable: true, get() { throw new Error("SecurityError"); } });
const out = [], essai = (nom, f) => { try { const v = f(); if (v) out.push([nom, String(v).slice(0, 80)]); } catch (e) { out.push([nom, e.message]); } };
essai("what goes", () => partageQuoi(() => localStorage) + partageQuoi(() => sessionStorage));
essai("the earlier data", partageAvantHtml); essai("the end of a session", finSeanceCard); essai("the line of « Mes vœux »", voeuxPartage);
essai("« Ce n'est pas vous ? »", pasVousHtml); essai("the box", () => { html = partageCard(); bindPartage(() => {}, () => {}); return html.includes('id="pf-partage"') ? "" : "no box"; });
essai("the class link on a phone", () => { viewClasse(); return html.includes('id="cl-tel"') && html.includes("votre navigateur empêche SupCompass d'enregistrer. Votre profil et votre liste ne seront pas gardés") && !html.includes("retrouverez") ? "" : "no question, or a promise that nothing keeps"; });
process.stdout.write(JSON.stringify(out));
"""


def bloque(js: str) -> list:
    i, j = js.index("const partageNeufHtml"), js.index("\n}\n", js.index("function bindPasVous(")) + 3
    r = nodefile.run([NODE, "-e", BLOQUE_PROG.replace("__BLOCK__", block(js).replace("partagePurge();\n", "") + js[i:j])], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout) if r.returncode == 0 else [r.stderr[-300:]]


@check("PT10 a phone is asked whose it is and keeps everything; nothing goes in one tap; the end of a session says it is done")
def pt10(c: Ctx):
    if not NODE:
        return True, "node absent: not run"
    import redteam_lecture as RL
    b = block(c.js).replace("partagePurge();\n", "")
    i = c.js.index("const partageNeufHtml")
    j = c.js.index("\n}", c.js.index("function bindPartage(")) + 3
    r = nodefile.run([NODE, "-e", FIN_PROG.replace("__BLOCK__", b + c.js[i:j])], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return False, r.stderr[-400:]
    o = json.loads(r.stdout)
    want = {"tel": [True, True, False, False], "vide": [False, False], "dit": [True, True, True],
            "nom": ["appareil", "appareil", "ordinateur", "ordinateur"],
            "revient": ["#cl-non", True, True, True, True, True], "non": ["#cl-tel", True, True, True], "direct": ["#/profil", ["7"], False],
            "trop": ["4 vœux et 5 vœux en apprentissage", True, "1 vœu", False, "", "", "1 piste et 2 formations à comparer"],
            "suite": ["00", "01", "01", "00", "10", "10", "01", "10", "10"],
            "garde": {"va": "#/profil", "on": False, "voeux": ["1", "2", "3"], "profile": {"serie": "bg"}, "projet": {"3": "x"}, "ls": ["profile", "projet", "voeux"], "ss": []},
            "demande": ["#pf-avant-non", True, True], "annule": ["#pf-avant-del", True], "avant": ["#pf-fin-non", True, True, 1], "parti": [None, False, False], "seulAvant": True,
            "ordre": [True, True, 2, False], "fini": {"focus": "#pf-fin-fait", "dit": True, "reste": False, "contredit": False},
            "reprend": [False, True], "profilSeul": [False, True], "normal": ["", ""], "commence": [True, False, True],
            "muet": [False, True, True, "#cl-refus", "", False, '["1"]'], "muetPc": [True, False, "#cl-refus", ""], "rechargee": [True, None], "moi": [True, False],
            "pleinTel": [True, "#pf-rate", True, True, True, True, [None, None], 1, False], "pleinTel2": [True, "#pf-rate", True, True, True, True, ["{}", '["1"]'], 1],
            "pleinBoite": [True, "#pf-rate", True, True, True, True, [None, None], 1, True], "pleinQuitte": [True, "#pf-rate", True, True, True, True, ["{}", None], 1, '{"nom":"Lyon"}'],
            "pleinRendu": [True, True, '["1"]', "1", True], "pleinMine": [True, "#pf-rate", True, '["1"]', True, None, None],
            "seules": [["#pf-fin-non", True, False, True], ["#pf-fin-non", True, False, False], ["#pf-fin-non", True, True, False]]}
    bad = [(k, o.get(k), v) for k, v in want.items() if o.get(k) != v]
    bad += [("a sentence over 30 words", s) for s in {s for page in [*o["pages"], o["pages2"]] for s in phrases(page) if len(re.findall(r"\w[^\s]*", s)) > 30}]
    bad += [("the refused storage", x) for x in bloque(c.js)]
    # what each list keeps, in the sentence and in the list itself
    places = re.findall(r"(\w+): \[(\d+), ", re.search(r"const PLACES = \{(.*?)\};", c.js).group(1))
    vrai = [(k, (re.search(rf"const {k} = \{{\n  MAX: (\d+),", c.js) or re.search(r'getItem\("basket"\)\), (\d+)\)', c.js)).group(1)) for k in ("voeux", "voeuxApp", "pistes", "basket")]
    if places != vrai:
        bad.append(("the sentence on a full list counts other limits than the lists", places, vrai))
    if "Mode « ordinateur partagé » : cette liste s'efface quand vous fermez l'onglet." not in o["ligne"] or 'href="#/profil/fin"' not in o["ligne"]:
        bad.append("the line of « Mes vœux »")
    # review of 31 December 2026: a list left aside by the mode, and an empty « Mes vœux » that says nothing of it, reads as a list lost
    if "Des données, comme un profil ou une liste, étaient déjà sur cet appareil avant cette séance. Elles y sont toujours, mais ne s'affichent pas ici." not in o["la"] \
            or 'href="#/profil">Que faire de ces données ?</a>' not in o["la"] or "bg" in o["la"]:
        bad.append(("« Mes vœux » does not say that data are already there", o["la"]))
    if 'partageDemande = ""; partageFini = false;' not in RL.top(c.js, "viewProfil").split("await ", 1)[0]:
        bad.append("a question left open on « Mon profil » is still open at the next visit")
    if c.js.count("${voeuxPartage()}") != 3:                  # without a profile, in terminale, outside terminale
        bad.append("a view of « Mes vœux » without the line")
    if 'if (a === "classe") return telephone() ? viewClasse() : classeOuvre();' not in c.js:
        bad.append("the class link asks nobody, or everybody")
    return not bad, f"problems {bad[:3]}"


ACCUEIL_PROG = r"""
const ICONS = { edit: "", profile: "" }, JV = null; let raw = null, chip = { innerHTML: "", classList: { toggle() {} }, setAttribute() {}, removeAttribute() {} }, barre = {};
const store = { get: (k, d) => (k === "profile" ? raw : d) }, voeux = { get: () => [] }, pasVousHtml = (tel) => `[PV ${tel}]`;
const document = { getElementById: (id) => (id === "profile-chip" ? chip : id === "profile-bar" ? barre : null) };
__DEFS__
const out = [];
for (const base of JSON.parse(require("fs").readFileSync(0, "utf8"))) for (const tab of ["accueil", "voeux", "home", "profil"]) {
  const vus = new Set();
  for (const mention of ["rattrapage", "sansmention", "ab", "b", "tb", "tbf"]) for (const moyenne of [null, 9.2, 14.6]) {
    raw = { ...base, mention, moyenne }; profileBar.tab = tab; profileBar.render();
    vus.add([tab === "accueil" ? homeProfile() : "", chip.innerHTML, barre.innerHTML].join("|"));
  }
  out.push([tab, vus.size, [...vus][0]]);
}
process.stdout.write(JSON.stringify(out));
"""
ACCUEIL_DEFS = ("esc", "fmt", "ACAD_LABEL", "acadLabel", "acadDe", "REO_LABEL", "isReo", "SPE_SHORT", "speName", "MENTION_CODES", "BANDS", "validMoyenne", "bandOf", "moyenneText",
                "vxProfile", "hasStoredProfile", "MENTION_SHORT", "sansNote", "chipLine", "profileChip", "profileBar", "profileLine", "homeProfile")
AUTRE_PROG = FIN_PROG[:FIN_PROG.index("const out = {};")] + r"""
const out = {}; let ou = "accueil", apres = 0; const listesLues = new Map(); function viewListe() {}
const page = () => { for (const k in elems) delete elems[k]; html = partageAvantHtml() + pasVousHtml(); bindPartage(page, () => {}); bindPasVous(page, () => { apres++; page(); }); return html; };
const clic = (id) => { if (!html.includes(`id="${id}"`)) throw new Error("no " + id); elems[id].onclick(); };
page(); out.vide = html;
localStorage.setItem("profile", '{"serie":"bg","moyenne":9.2}'); localStorage.setItem("voeux", '["1","2"]'); localStorage.setItem("drill", "1"); page();
out.plie = [html.includes('id="pas-vous"><summary>Ce n\'est pas vous ?') && html.includes("Une séance vide n'efface rien. Ce que vous y saisirez s'effacera avec l'onglet. Le site reste ensuite en mode « ordinateur partagé ». Pour en sortir, ouvrez « Mon profil ».") && html.includes(">Ouvrir une séance vide<"), html.includes("un profil et une liste de vœux"), /9[.,]2/.test(html)];
clic("pv-efface"); out.demande = [suivi.at(-1), html.includes("sera effacé de cet appareil : un profil et une liste de vœux"), localStorage.keys()];
clic("pv-non"); out.annule = [suivi.at(-1), html.includes('id="pas-vous" open'), localStorage.getItem("voeux")];
// a blank session over them, then the way back: asked first, and nothing of the earlier person's content is shown
listesLues.set("lue", "l=8279&n=9.2"); clic("pv-partage"); out.memoire = listesLues.size; out.seance = [partageOn(), partageMoi(), localStorage.getItem("voeux"), sessionStorage.keys(), apres, html.includes("pas-vous")];
// review of 31 December 2026: the tab closed, the site opened again the next day. The mode is still on: every page that looks empty says that data are there
sessionStorage = mk(); partagePurge(); const la = "étaient déjà sur cet appareil avant cette séance. Elles y sont toujours, mais ne s'affichent pas ici.";
out.rouvert = [partageOn(), avantLigne().includes(la) && avantLigne().includes('href="#/profil"'), voeuxPartage().includes(la), homeCta().includes("Il s'efface quand vous fermez l'onglet."), /reste dans ce navigateur/.test(homeCta()), /9[.,]2/.test(avantLigne())];
sessionStorage.setItem("voeux", '["9"]'); page(); clic("pf-avant-quitter");
out.retour = [suivi.at(-1), partageOn(), html.includes("Voici ce qui va revenir à l'écran : un profil et une liste de vœux. Est-ce bien à vous ?"), html.includes("remplace ce que vous avez saisi"), /9[.,]2/.test(html)];
clic("pf-quitter-non"); out.reste = [partageOn(), localStorage.getItem("voeux"), sessionStorage.getItem("voeux")];
// in the mode, « Effacer » is for the tab: the earlier person's data keep their own question
clic("pv-efface"); const dit = html.includes("sera effacé de cet onglet : une liste de vœux."); clic("pv-oui");
out.onglet = [dit, sessionStorage.getItem("voeux"), localStorage.getItem("voeux"), html.includes("pf-avant-del"), html.includes('id="pv-partage"')];
clic("pf-avant-quitter"); clic("pf-quitter-oui"); out.quitte = [partageOn(), localStorage.getItem("voeux")];
const plein30 = [mk(), mk()]; { const [a, b] = [localStorage, sessionStorage]; [localStorage, sessionStorage] = plein30; PARTAGE_NOMS.forEach(([k]) => [localStorage, sessionStorage].forEach((s) => s.setItem(k, '["1"]')));
  out.pages = []; for (const on of [0, 1]) { if (on) { localStorage.setItem(PARTAGE_KEY, "1"); localStorage.setItem(AVANT_KEY, "1"); } for (const e of ["", "ouvert", "efface"]) { autreEtape = e; partageDemande = on ? "quitter" : ""; out.pages.push(page() + pasVousHtml("Un profil est déjà enregistré ici.")); } }
  autreEtape = partageDemande = ""; [localStorage, sessionStorage] = [a, b]; }
// the question says « de cet appareil »; another tab turns the mode on before the answer: what was said is what is erased
{ const [l, s] = [localStorage, sessionStorage]; localStorage = mk(); sessionStorage = mk(); localStorage.setItem("voeux", '["1"]'); autreEtape = ""; page(); clic("pv-efface"); const dit2 = html.includes("sera effacé de cet appareil : une liste de vœux.");
  localStorage.setItem(PARTAGE_KEY, "1"); localStorage.setItem(AVANT_KEY, "1"); clic("pv-oui"); out.portee = [dit2, localStorage.getItem("voeux"), partageAvant(), html.includes("C'est effacé.")]; [localStorage, sessionStorage] = [l, s]; }
// a browser that reads but no longer writes: the blank session does not open, and it is said; « Mon profil » and the other person's data stay shut
{ const [l, s, n] = [localStorage, sessionStorage, apres]; localStorage = mk(); sessionStorage = mk(); localStorage.setItem("voeux", '["1"]'); for (const x of [localStorage, sessionStorage]) x.setItem = () => { throw new Error("QuotaExceededError"); }; autreEtape = ""; page(); const a = html.includes("pv-refus");
  listesLues.set("lue", "1"); clic("pv-partage"); out.muet = [a, html.includes(`id="pv-refus" role="status">La séance ne s'est pas ouverte : votre navigateur empêche SupCompass d'enregistrer. Sortez de la navigation privée, ou essayez un autre navigateur.</p>`), suivi.at(-1), apres - n, partageOn(), localStorage.getItem("voeux"), html.includes('id="pas-vous" open'), html.includes('id="pv-efface"')]; listesLues.clear(); [localStorage, sessionStorage] = [l, s]; }
autreEtape = ""; page(); clic("pv-efface"); clic("pv-oui"); out.fini = [suivi.at(-1), html, localStorage.keys()];
out.maison = [avantLigne(), homeCta().includes("Il reste dans ce navigateur.")]; localStorage.setItem(PARTAGE_KEY, "1"); out.finiMode = pasVousHtml();
process.stdout.write(JSON.stringify(out));
"""


@check("PT11 the header, the phone bar and the home page never tell the average nor the mention; « Ce n'est pas vous ? »; an earlier person's data come back after a question only")
def pt11(c: Ctx):
    if not NODE:
        return True, "node absent: not run"
    import redteam_lecture as RL
    bad = []
    bases = [{"serie": "bg", "spe1": "MATHS", "spe2": "SES", "academie": "Lyon"}, {"serie": "bt", "voie": "autre", "voie_label": "STMG"}, {"serie": "bp"}]
    r = nodefile.run([NODE, "-e", ACCUEIL_PROG.replace("__DEFS__", "\n".join(RL.top(c.js, n) for n in ACCUEIL_DEFS))], input=json.dumps(bases), capture_output=True, text=True, timeout=60)
    if r.returncode:
        return False, r.stderr[-500:]
    o = json.loads(r.stdout)
    for (tab, n, html), base in zip(o, [b for b in bases for _ in range(4)]):
        accueil = tab == "accueil"      # the header and the phone bar on every page; the home page's own line too
        if n != 1 or re.search(r"/20|rattrapage|mention|moyenne", html) or {"bg": "SES", "bt": "STMG", "bp": "bac pro"}[base["serie"]] not in html \
                or html.count("bac ") < (4 if accueil else 3) or ("[PV Un profil est déjà enregistré ici.]" in html) != accueil or "profil/autre" in html:
            bad.append((tab, base["serie"], n, html[:200]))
    i = c.js.index("const partageNeufHtml")
    j = c.js.index("\n}\n", c.js.index("function bindPasVous(")) + 3
    r = nodefile.run([NODE, "-e", AUTRE_PROG.replace("__BLOCK__", block(c.js).replace("partagePurge();\n", "") + c.js[i:j] + RL.top(c.js, "hasStoredProfile") + "\n" + RL.top(c.js, "homeCta"))], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return False, r.stderr[-400:]
    o = json.loads(r.stdout)
    fait = '<p class="info" id="pv-fait" role="status"><strong>C\'est effacé.</strong> Vous pouvez commencer.%s</p>'
    poste = " Sur un ordinateur du lycée ou du CDI, cochez d'abord « Je suis sur un ordinateur partagé » dans « Mon profil » : ce que vous saisirez s'effacera avec l'onglet."
    want = {"vide": "", "plie": [True, True, False], "demande": ["#pv-non", True, ["drill", "profile", "voeux"]], "annule": ["#pv-efface", True, '["1","2"]'],
            "seance": [True, False, '["1","2"]', [], 1, False], "retour": ["#pf-quitter-non", True, True, True, False], "reste": [True, '["1","2"]', '["9"]'],
            "onglet": [True, None, '["1","2"]', True, False], "quitte": [False, '["1","2"]'], "fini": ["#pv-fait", fait % poste, []], "finiMode": fait % "", "memoire": 0, "portee": [True, None, False, True],
            "rouvert": [True, True, True, True, False, False], "maison": ["", True],
            "muet": [False, True, "#pv-refus", 0, False, '["1"]', True, True]}
    bad += [(k, o.get(k), v) for k, v in want.items() if o.get(k) != v]
    bad += [("a sentence over 30 words", s) for s in {s for page in o["pages"] for s in phrases(page) if len(re.findall(r"\w[^\s]*", s)) > 30}]
    bad += [("the refused storage", x) for x in bloque(c.js)]
    classe = c.js[i: c.js.index("function partageCard()", i)]
    if "nouvel onglet" in classe or "Si c\\'est votre propre appareil, ne les effacez pas : elles y restent." not in classe:
        bad.append("the class tab sends to a new tab (SC-11)")
    vues = (RL.top(c.js, "viewHome"), RL.top(c.js, "viewProfil"))
    if '${avantLigne() ? `<div class="info small" id="home-avant">${avantLigne()}</div>` : ""}' not in vues[0] or "il ${partageOn() ? \"s'efface avec l'onglet\" : \"reste dans ce navigateur\"}" not in RL.top(c.js, "profileBar"):
        bad.append("the home page or the profile bar silent on the mode: the owner of the list believes it lost")
    if 'if (garde !== true) autreEtape = "";' not in vues[0] or 'autreEtape = "";' not in vues[1].split("await ", 1)[0]:
        bad.append("an erase question left open is still open at the next visit")
    if 'bindPasVous(() => viewHome(true), () => { location.hash = "#/profil"; });' not in vues[0] or "${pasVousHtml()}</div>" not in vues[1] or "bindPasVous(() => {" not in vues[1]:
        bad.append("one of the two pages without the question")
    if '${autreEtape === "fini" ? pasVousHtml() : ""}' not in vues[0] or '${homeProfile() ? "" : `<div class="home-autre">${pasVousHtml()}</div>`}' not in vues[0]:
        bad.append("the home page: « C'est effacé » unsaid, or a list without a profile and no question")
    # the unsaved answers of the pupil before live in the page's memory: they go with « Effacer » and with « Ouvrir une séance vide »
    if 'bindPasVous(() => { if (autreEtape === "fini") oubli(); draw(); }, () => { oubli(); gardeFocus(' not in vues[1]:
        bad.append("the draft of the pupil before is still in the form")
    if re.search(r"\.home-autre \{[^}]*display: none", c.css) or "@media (min-width: 721px) { .pv-tel { display: none; } }" not in c.css or c.js.count("profil/autre"):
        bad.append("a phone must open « Mon profil », average shown, to say « this is not me »")
    return not bad, f"problems {bad[:3]}"


MUTANTS = [
    ("the home page silent on the data already there", "js", '${avantLigne() ? `<div class="info small" id="home-avant">${avantLigne()}</div>` : ""}', "", {"PT11"}),
    ("the home page promises that the profile stays, in the mode", "js", '${partageOn() ? "Il s\'efface quand vous fermez l\'onglet." : "Il reste dans ce navigateur."}', "Il reste dans ce navigateur.", {"PT11"}),
    ("the profile bar promises that the profile stays, in the mode", "js", 'il ${partageOn() ? "s\'efface avec l\'onglet" : "reste dans ce navigateur"}', "il reste dans ce navigateur", {"PT11"}),
    ("« Ouvrir une séance vide »: not said that the mode stays", "js", " Le site reste ensuite en mode « ordinateur partagé ». Pour en sortir, ouvrez « Mon profil ».", "", {"PT11"}),
    ("the erase question of the home page still open at the next visit", "js", '  if (garde !== true) autreEtape = "";\n', "", {"PT11"}),
    ("the erase question of « Mon profil » still open at the next visit", "js", 'partageFini = false; autreEtape = "";', "partageFini = false;", {"PT11"}),
    ("« C'est effacé » silent on a shared computer", "js", '(partageOn() ? "" : " Sur un ordinateur du lycée', '(true ? "" : " Sur un ordinateur du lycée', {"PT11"}),
    ("a blank session the browser refuses opens « Mon profil » without a word", "js", 'if (!partageOn()) { etape("refus", "#pv-refus"); return; }', "", {"PT11"}),
    ("the refusal of a blank session unsaid", "js", '<p class="info" id="pv-refus" role="status">${SEANCE_REFUS}</p>', "", {"PT11"}),
    ("the average on the home line", "js", "const p = sansNote(vxProfile(raw));", "const p = vxProfile(raw);", {"PT11"}),
    ("the average in the header", "js", "chipLine(sansNote(vxProfile(raw)))", "profileLine(vxProfile(raw), raw.serie)", {"PT11"}),
    ("the average in the phone bar", "js", "ici = sansNote(prof);", "ici = prof;", {"PT11"}),
    ("the average in the phone bar of the other pages only", "js", "ici = sansNote(prof);", 'ici = this.tab === "accueil" ? sansNote(prof) : prof;', {"PT11"}),
    ("a blank session keeps the transfer the person before read", "js", 'if (typeof viewListe === "function") listesLues.clear(); basket', "basket", {"PT11"}),
    ("« de cet appareil » asked, the tab alone erased", "js", "eraseAllData(seul); basket", "eraseAllData(partageOn()); basket", {"PT11"}),
    ("the mention kept: « bac au rattrapage »", "js", 'moyenne: null, mention: "" });', "moyenne: null });", {"PT11"}),
    ("only « bac au rattrapage » hidden: its absence tells it", "js", 'moyenne: null, mention: "" });', 'moyenne: null, mention: p.mention === "rattrapage" ? "" : p.mention });', {"PT11"}),
    ("« Mon profil » does not open when the browser refuses to store", "js", "const la = partageQuoi(lsStore), ici", "const s = lsStore(), la = partageQuoi(() => s), ici", {"PT11"}),
    ("a phone sent to « Mon profil », the average beside the question", "js", 'le modifier dans Mon profil)</span></a><span', 'le modifier dans Mon profil)</span></a><a href="#/profil/autre">Ce n\'est pas vous ?</a><span', {"PT11"}),
    ("the question hidden on a phone", "css", ".home-autre { margin-bottom: 12px; }", ".home-autre { display: none; }", {"PT11"}),
    ("a list without a profile: no question", "js", '${homeProfile() ? "" : `<div class="home-autre">${pasVousHtml()}</div>`}', "", {"PT11"}),
    ("the class tab sends to a new tab (SC-11)", "js", "ne les effacez pas : elles y restent. Une fois cet onglet fermé, « Mon profil » vous proposera de les retrouver.", "ouvrez plutôt SupCompass dans un nouvel onglet : vous pourrez y quitter ce mode sans rien perdre.", {"PT11"}),
    ("« Effacer » leaves the unsaved answers in the form", "js", '{ if (autreEtape === "fini") oubli(); draw(); }', "{ draw(); }", {"PT11"}),
    ("a blank session keeps the unsaved answers in the form", "js", "() => { oubli(); gardeFocus(draw(),", "() => { gardeFocus(draw(),", {"PT11"}),
    ("« C'est effacé » unsaid on the home page", "js", '${autreEtape === "fini" ? pasVousHtml() : ""}', "", {"PT11"}),
    ("a blank session: not said that it erases nothing", "js", " Une séance vide n'efface rien. Ce que vous y saisirez s'effacera avec l'onglet.", "", {"PT11"}),
    ("a question of more than 30 words", "js", "Voici ce qui va revenir à l'écran :", "Ce qui était déjà enregistré sur cet appareil par une autre personne va revenir à l'écran :", {"PT11"}),
    ("« Effacer » in one tap", "js", 'sur("pv-efface", () => etape("efface", "#pv-non"));', 'sur("pv-efface", () => { eraseAllData(partageOn()); etape("fini", "#pv-fait"); });', {"PT11"}),
    ("« Effacer » in a class tab erases the computer's too", "js", "eraseAllData(seul); basket", "eraseAllData(false); basket", {"PT11"}),
    ("« Ordinateur partagé » erases what was there", "js", 'autreEtape = ""; partageSet(true);', 'autreEtape = ""; eraseAllData(); partageSet(true);', {"PT11"}),
    ("« Ordinateur partagé » offers the earlier list to someone else", "js", 'autreEtape = ""; partageSet(true);', 'autreEtape = ""; partageSet(true, true);', {"PT11"}),
    ("the earlier person's list back in one click", "js", 'if (quit) quit.onclick = () => demande("quitter", "#pf-quitter-non");', 'if (quit) quit.onclick = () => { partageQuitter(); all("h1"); };', {"PT11"}),
    ("what comes back is not said", "js", "Voici ce qui va revenir à l'écran : ${partageQuoi(() => localStorage)}. Est-ce bien à vous ?", "Vos données vont revenir à l'écran.", {"PT11"}),
    ("the kit sends back to the box", "js", "il ouvre d'abord le lien de classe.", "il coche d'abord « Ordinateur partagé ».", {"PT9"}),
    ("the kit names a button a class tab does not show", "js", "il clique enfin sur « Fin de séance : tout effacer maintenant »", "il clique enfin sur « Tout effacer de ce navigateur »", {"PT9"}),
    ("the sheet does not give the class address", "js", "<span>${esc(site)}#/classe</span>", "<span>${esc(site)}</span>", {"PT9"}),
    ("a computer is asked too", "js", 'matchMedia("(pointer: coarse)").matches && ', "", {"PT10"}),
    ("« mon ordinateur » on a phone", "js", '${telephone() ? "C\'est mon appareil : quitter ce mode" : "C\'est mon ordinateur : quitter ce mode"}', "C'est mon ordinateur : quitter ce mode", {"PT10"}),
    ("« votre propre appareil » on a computer", "js", '${telephone() ? "Vous êtes sur votre propre appareil\\u00a0?" : "Vous êtes sur votre propre ordinateur ?"}', "Vous êtes sur votre propre appareil ?", {"PT10"}),
    ("a tablet is asked too", "js", "Math.min(screen.width, screen.height) < 600", "true", {"PT10"}),
    ("a phone held flat is taken for a computer", "js", "Math.min(screen.width, screen.height) < 600", "screen.width < 600", {"PT10"}),
    ("the phone never asked", "js", "return telephone() ? viewClasse() : classeOuvre();", "return classeOuvre();", {"PT10"}),
    ("« Mon téléphone » brings the earlier data back unasked", "js", '(la ? gardeFocus(viewClasse(true), ["#cl-non"]) : tel())', "tel()", {"PT10"}),
    ("« Mon téléphone » asks even with nothing set aside", "js", "la = partageOn() && partageQuoi(() => localStorage);\n", 'la = "un profil";\n', {"PT10"}),
    ("the profile just typed dropped without a word", "js", '${pris ? `<p class="small">Attention : ce qui était déjà là remplacera ce que vous venez de saisir : ${pris}.</p>` : ""}', "", {"PT10"}),
    ("the lists joined without a word", "js", '${joint ? `<p class="small">Cet onglet y ajoutera : ${joint}.</p>` : ""}', "", {"PT10"}),
    ("a list too long cut without a word", "js", '${trop ? `<p class="small">Attention : faute de place, une partie de cet onglet ne sera pas gardée : ${trop}.</p>` : ""}', "", {"PT10"}),
    ("the formations already on the phone counted twice", "js", "a.length + neufs - PLACES[k][0]", "a.length + b.length - PLACES[k][0]", {"PT10"}),
    ("the limit said is not the list's", "js", "voeuxApp: [10, ", "voeuxApp: [20, ", {"PT10"}),
    ("a draft replaced, said to be added", "js", "JSON.stringify(a[c]) !== JSON.stringify(b[c])", "false", {"PT10"}),
    ("« Annuler » brings the earlier data back", "js", 'document.getElementById("cl-non").onclick = () => gardeFocus(viewClasse(), ["#cl-tel"]);', 'document.getElementById("cl-non").onclick = tel;', {"PT10"}),
    ("a phone that refuses to store is promised its list at home", "js", '${stockageRefuse() ? ', "${false ? ", {"PT10"}),
    ("« Mon téléphone » loses this tab's list", "js", "partageMove(sessionStorage, localStorage, (k, v) => partageJoindre(k, v, localStorage.getItem(k)));", "SITE_KEYS.forEach((k) => sessionStorage.removeItem(k));", {"PT10"}),
    ("each key leaves the tab before the next one is written (Codex, PR 445)", "js", "if (v !== null) to.setItem(k, valeur(k, v)); }); }", "if (v !== null) to.setItem(k, valeur(k, v)); from.removeItem(k); }); }", {"PT10"}),
    ("half a move is left on the phone", "js", "change.forEach(([k]) => to.removeItem(k)); ", "", {"PT10"}),
    ("the phone's own data not put back after half a move", "js", "change.forEach(([k, v]) => { if (v !== null) to.setItem(k, v); });", "", {"PT10"}),
    ("put back one by one, with no room for the longer ones (Codex, second round)", "js", "change.forEach(([k]) => to.removeItem(k)); change.forEach(([k, v]) => { if (v !== null) to.setItem(k, v); });", "change.forEach(([k, v]) => { if (v === null) to.removeItem(k); }); change.forEach(([k, v]) => { if (v !== null) to.setItem(k, v); });", {"PT10"}),
    ("a move that failed is not said", "js", "    partageRate = true;\n", "", {"PT10"}),
    ("a move that failed opens « Mon profil »", "js", 'if (partageRate) return gardeFocus(viewClasse(), ["#pf-rate"]); ', "", {"PT10"}),
    ("the focus is not on the failure", "js", 'if (partageRate) sels.unshift("#pf-rate"); ', "", {"PT10"}),
    ("an empty tab is told to transfer its list", "js", "${\n  partageQuoi(() => sessionStorage) ? ", "${\n  true ? ", {"PT10"}),
    ("« Mon téléphone » replaces the phone's own list", "js", "  if (la === null || !plein(la)) return ici;\n", "  return ici;\n", {"PT10"}),
    ("« Mon téléphone » leaves the tab in the mode", "js", "[CLASSE_KEY, MOI_KEY, ONGLET_KEY].forEach", "[MOI_KEY].forEach", {"PT10"}),
    ("the earlier list erased in one tap", "js", 'if (del) del.onclick = () => demande("avant", "#pf-avant-non");', 'if (del) del.onclick = () => { partageEffacerAvant(); all("h1"); };', {"PT10"}),
    ("what goes is not said", "js", "Voici ce qui sera effacé de cet appareil : ${partageQuoi(() => localStorage)}.", "Tout sera effacé.", {"PT10"}),
    ("the list erased in one tap", "js", "(finListe() || partageAvant() || ", "(false && ", {"PT10"}),
    ("the earlier data erased with the session, unsaid", "js", " : ${avant}.` : \"\"].filter", '.` : ""].filter', {"PT10"}),
    ("one's own earlier data said to be someone else's", "js", '${partageMoi() ? "que vous aviez enregistré ici" : "qui était là avant vous"}', "qui était là avant vous", {"PT10"}),
    ("the drafts the transfer leaves behind are not said", "js", '"Vos brouillons de projets motivés aussi : le transfert ne les contient pas."', '""', {"PT10"}),
    ("an apprenticeship list erased in one tap, uncounted", "js", "voeux.get().length + voeuxApp.get().length;", "voeux.get().length;", {"PT10"}),
    ("the leads erased in one tap", "js", 'store.get("pistes", []).length || ', "", {"PT10"}),
    ("the drafts erased in one tap", "js", ' || Object.keys(store.get("projet", null) || {}).length', "", {"PT10"}),
    ("the class link keeps the page's memory of the pupil before", "js", 'history.replaceState(null, "", "#/profil"); location.reload(); return;', 'history.replaceState(null, "", "#/profil"); return;', {"PT10"}),
    ("a phone of the school is told nothing goes", "js", "tout s'efface quand vous fermez l'onglet.${ici", "rien ne s'efface.${ici", {"PT10"}),
    ("a list of kinds too long to read", "js", '"des projets motivés"', '"des brouillons de projets de formation motivés"', {"PT10"}),
    ("a browser that refuses to store stops the page", "js", "try { const l = lieu(); return enMots(PARTAGE_NOMS", "const l = lieu(); try { return enMots(PARTAGE_NOMS", {"PT10"}),
    ("« Mes vœux » silent on the data already there", "js", "</p>${avantLigne()}\n", "</p>\n", {"PT10"}),
    ("the data already there said once erased", "js", "const avantLigne = () => (partageAvant() ? ", "const avantLigne = () => (partageOn() ? ", {"PT10"}),
    ("a question of « Mon profil » still open at the next visit", "js", 'partageDemande = ""; partageFini = false;', "partageFini = false;", {"PT10"}),
    ("« aussi » when nothing else is erased", "js", 'sera effacé${seul ? "" : " aussi"} : ', "sera effacé aussi : ", {"PT10"}),
    ("the class question says the tab is already emptied", "js", "Il sera vidé si vous choisissez cette réponse.", "Il est vidé tout de suite.", {"PT10"}),
    ("nothing says it is done", "js", "partageDemande = \"\"; partageFini = true; eraseAllData(seul);", "partageDemande = \"\"; eraseAllData(seul);", {"PT10"}),
    ("a session that starts reads as over, after an erase in the normal mode", "js", 'if (!partageOn()) { partageFini = false; return ""; }', 'if (!partageOn()) return "";', {"PT10"}),
    ("a session the browser refuses opens « Mon profil » without a word", "js", '  if (!partageOn()) return gardeFocus(viewClasse("refus"), ["#cl-refus"]);\n', "", {"PT10"}),
    ("a computer whose browser refuses is asked if it is a phone", "js", "if (refus && !telephone()) {", "if (false) {", {"PT10"}),
    ("the message still asks to transfer", "js", "Fermez maintenant cet onglet.</p>", "Transférez votre liste avant de le fermer.</p>", {"PT10"}),
    ("erase stands before the transfer", "js", "</p>${tr}${finListe()", "</p>${finListe()", {"PT10"}),
    ("« Mes vœux » silent on the mode", "js", "Mode « ordinateur partagé » : cette liste s'efface quand vous fermez l'onglet.", "", {"PT10"}),
    ("« Mes vœux » silent when the list is empty of profile", "js", '<p><a href="#/profil">Indiquer mon profil</a></p>${voeuxPartage()}', '<p><a href="#/profil">Indiquer mon profil</a></p>', {"PT10"}),
    ("the button renamed without the kit", "js", 'id="pf-partage-erase">Fin de séance : tout effacer maintenant', 'id="pf-partage-erase">Tout effacer', {"PT9"}),
    ("any tab may take the earlier data (audit 10)", "js", "  if (!partageMoi()) return;\n", "  if (!partageAvant()) return;\n", {"PT2"}),
    ("every tab is said to be theirs", "js", 'if (moi && partageAvant()) sessionStorage.setItem(MOI_KEY, "1"); else', 'if (partageAvant()) sessionStorage.setItem(MOI_KEY, "1"); else', {"PT2"}),
    ("#/classe keeps the session of the tab left open", "js", "    [...avant, MOI_KEY].forEach((k) => sessionStorage.removeItem(k));\n", "", {"PT2"}),
    ("#/classe forgets the job page's words", "js", "const avant = [...SITE_KEYS, ...SESSION_ONLY_KEYS].filter", "const avant = [...SITE_KEYS].filter", {"PT2"}),
    ("leaving the mode replaces the earlier list", "js", "return plein(la) ? la : v; });", "return v; });", {"PT2"}),
    ("the earlier data imported (SC-11)", "js", "      if (!partageAvant()) SITE_KEYS.forEach((k) => localStorage.removeItem(k));\n      if (moi", "      partageMove(localStorage, sessionStorage);\n      if (moi", {"PT2"}),
    ("the earlier data erased without a word", "js", "  if (partageAvant()) return;      // an earlier", "  // an earlier", {"PT2"}),
    ("the box hands the earlier data over", "js", "if (on === partageFlag() || (!on && partageAvant())) return;", "if (on === partageFlag()) return;", {"PT2"}),
    ("a direct localStorage write left", "js", 'set(k, v) { try { lsStore().setItem(k, JSON.stringify(v)); }', 'set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); }', {"PT1"}),
    ("a key missing from SITE_KEYS", "js", '"villeDepart", "projet",', '"projet",', {"PT1", "PT2"}),
    ("the flag kept in sessionStorage", "js", 'const partageFlag = () => { try { return localStorage.getItem(PARTAGE_KEY) === "1"; }',
     'const partageFlag = () => { try { return sessionStorage.getItem(PARTAGE_KEY) === "1"; }', {"PT1", "PT2"}),
    ("the class tab leaves the mode with the computer (27 December)", "js", "return partageFlag() || ongletPartage(); }", "return partageFlag(); }", {"PT2"}),
    ("the class tab erases the computer's own list", "js", "seul || ongletSeul() ? [sessionStorage] : [localStorage, sessionStorage]", "[localStorage, sessionStorage]", {"PT2"}),
    ("« tout effacer » forgets the job page's words", "js", "[...SITE_KEYS, ...SESSION_ONLY_KEYS].forEach((k) => lieux", "SITE_KEYS.forEach((k) => lieux", {"PT2"}),
    ("the locked box gives no reason", "js", '${ongletSeul() ? \'<p class="small">Cet onglet', '${false ? \'<p class="small">Cet onglet', {"PT2"}),
    ("the class tab claims to erase the whole browser", "js", 'id="pf-erase-all">Tout effacer de ${ongletSeul() ? "cet onglet" : "ce navigateur"}<', 'id="pf-erase-all">Tout effacer de ce navigateur<', {"PT5"}),
    ("the class tab purges the computer's own list", "js", "  if (!partageFlag()) return;\n", "  if (!partageOn()) return;\n", {"PT2"}),
    ("the class tab says the computer's own data are its own", "js", "(!ongletSeul() && localStorage.getItem(k) !== null)", "(localStorage.getItem(k) !== null)", {"PT2"}),
    ("#/classe reopened does not put the computer back in the mode", "js", "    partageSet(true);                                  // the computer", "    // the computer", {"PT2"}),
    ("unticking the box leaves the class tab stuck in the mode", "js", "(k) => localStorage.removeItem(k)); [CLASSE_KEY, ONGLET_KEY].forEach((k) => sessionStorage.removeItem(k)); }", "(k) => localStorage.removeItem(k)); }", {"PT2"}),
    ("a second tab of the student leaves with the computer", "js", 'if (seanceDuJour()) sessionStorage.setItem(ONGLET_KEY, "1");', "", {"PT2"}),
    ("the box ticked at home leaves its other tabs stuck in the mode", "js", 'if (seanceDuJour()) sessionStorage', "sessionStorage", {"PT2"}),
    ("the class session not told from the box", "js", 'localStorage.setItem(SEANCE_KEY, new Date().toDateString());', "", {"PT2"}),
    ("the class session never ends", "js", "localStorage.getItem(SEANCE_KEY) === new Date().toDateString();", "localStorage.getItem(SEANCE_KEY) !== null;", {"PT2"}),
    ("the session outlives the mode (left)", "js", "[AVANT_KEY, PARTAGE_KEY, SEANCE_KEY]", "[AVANT_KEY, PARTAGE_KEY]", {"PT2"}),
    ("the session outlives the mode (box unticked)", "js", "[PARTAGE_KEY, SEANCE_KEY].forEach", "[PARTAGE_KEY].forEach", {"PT2"}),
    ("« Fin de séance » erases the computer's list when the box is ticked again meanwhile", "js", "eraseAllData(seul); all(", "eraseAllData(); all(", {"PT5"}),
    ("one's own computer: the tab that leaves stays in the mode", "js", "[MOI_KEY, ONGLET_KEY].forEach", "[MOI_KEY].forEach", {"PT2"}),
    ("« de cet onglet » erases the computer's list when the box is ticked again meanwhile", "js", "seul || ongletSeul() ? [sessionStorage]", "ongletSeul() ? [sessionStorage]", {"PT2"}),
    ("a box that does nothing left clickable", "js", '${partageAvant() || ongletSeul() ? " disabled" : ""}', '${partageAvant() ? " disabled" : ""}', {"PT2"}),
    ("turning on copies instead of moving", "js", "  SITE_KEYS.forEach((k) => from.removeItem(k));\n}", "}", {"PT2"}),
    ("no purge at load", "js", "  try { SITE_KEYS.forEach((k) => localStorage.removeItem(k)); } catch (_) { /* storage blocked */ }", "  return;", {"PT2"}),
    ("the indicator carries a code", "analytics", 'if not isinstance(sure, bool) or set(e) - {"t", "sure"}:', "if not isinstance(sure, bool):", {"PT4"}),
    ("every reading counted", "analytics", 'f"liste|{vid}"))', 'f"liste|{vid}|{p[\'sure\']}"))', {"PT4"}),
    ("shown under k", "analytics", "if oui + non >= K_ANON else", "if oui + non >= 1 else", {"PT4"}),
    ("the beacon sends the list", "js", 'track("liste", { sure: L.securite_sure > 0 });',
     'track("liste", { sure: L.securite_sure > 0, ids });', {"PT4"}),
    ("the indicator not said in Mes vœux", "js", "si votre liste compte au moins un vœu de sécurité solide (oui ou non)", "", {"PT5"}),
    ("the dashboard drops the figure", "stats_js", "${listeIndic(d.liste)}", "", {"PT5"}),
    ("old messages kept (no enforcement on read)", "contact", "def messages(now: float | None = None) -> list[dict]:\n    enforce_retention(now)\n",
     "def messages(now: float | None = None) -> list[dict]:\n", {"PT8"}),
    ("expired messages kept, only capped", "contact", "        if lim <= now:\n            gone += bool(s.delete(key))\n        else:", "        if False:\n            pass\n        else:", {"PT8"}),
    ("the cap never applied", "contact", "            c.execute(\"UPDATE msg SET exp = min(exp, ?) WHERE k = ?\", [ts, key])", "            pass", {"PT8"}),
    ("upstash never capped", "contact", '        self._call("", ["EXPIREAT", key, str(int(ts))])', "        pass", {"PT8"}),
]


@check("PT7 mutation test: each seeded defect is caught by its check")
def pt7(c: Ctx):
    import types
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    base = [k for k in ("PT1", "PT2", "PT4", "PT5", "PT8", "PT9", "PT10", "PT11") if not by[k](c)[0]]
    if base:                                                      # a check that already fails would « catch » every mutant
        return False, f"the unmutated code fails {base}"
    missed, n = [], 0
    for name, where, old, new, expect in MUTANTS:
        n += 1
        if where == "js":
            text = c.js
        elif where in ("stats_js", "css"):
            text = getattr(c, where)
        else:
            text = c.src[where]
        if old not in text:
            missed.append(f"{name} (anchor gone)")
            continue
        saved = (c.js, c.stats_js, dict(c.src), c.css)
        if where == "js":
            c.js = text.replace(old, new, 1)
        elif where in ("stats_js", "css"):
            setattr(c, where, text.replace(old, new, 1))
        else:
            c.src = dict(c.src, **{where: text.replace(old, new, 1)})
        try:
            caught = False
            for k in expect:
                try:
                    ok, _ = by[k](c)
                except Exception:  # noqa: BLE001
                    ok = False
                caught |= not ok
            if not caught:
                missed.append(name)
        finally:
            c.js, c.stats_js, c.src, c.css = saved
    # the retention, through the module (PT5)
    import importlib
    CT = importlib.import_module("suptracker.contact")
    n += 1
    keep = CT.RETENTION_DAYS
    CT.RETENTION_DAYS = 365
    try:
        if pt5(c)[0]:
            missed.append("a 12-month retention")
    finally:
        CT.RETENTION_DAYS = keep
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(db: Path | None = None, real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db, real, browser)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(Path(a.db), a.real, a.browser)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"]))
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
