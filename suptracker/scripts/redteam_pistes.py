"""Red team of sprint 6, PR 6.2 (28 December 2026): « Je ne sais pas quoi faire » keeps the diplomas a student wants to talk about.

PI1 the short code of a diploma: this script's own FNV-1a = the page's, for every served diploma, and no two diplomas share one
PI2 the store: hostile values cleaned, ten at most, added once, removed; a diploma that left the map is counted and said, never shown as another
PI3 what is written: names from the server's list only, escaped; the button says what it does; nothing about admission
PI4 moving to another device: the codes travel, are cleaned and capped, and are ADDED to those of the device, never erased by a link; no request
    carries them; « tout effacer » and the shared computer know the key
PI5 (--browser) phone: keep three, the opened lists stay open, the keyboard stays on the button, remove one, the page to print, the one-page list
PI6 mutants: each seeded bug is caught
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from redteam_transfert import top  # noqa: E402
from redteam_unepage import sample_ids  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
DB = ROOT / "data" / "suptracker.duckdb"
CHECKS = []
H = '<b onclick="x">&'
FAMS = [["BUT", "Informatique", "BUT · Informatique", "/diplome/but/informatique", "/#/recherche/m%3DBUT", 9, 3, False, 1],
        ["BTS - BTSA - BTSM", "Commerce", "BTS - BTSA - BTSM · Commerce", "", "/#/recherche/m%3DBTS", 1, 1, False, 1],
        [H, H, H, H, "/#/recherche/" + H, 1, 1, False, 1]]


def check(nom):
    def deco(f):
        CHECKS.append((nom, f))
        return f
    return deco


class Ctx:
    def __init__(self, db: Path = DB, real: bool = False, browser: bool = False):
        self.js = APP.read_text(encoding="utf-8")
        self.db, self.real, self.browser, self.node = db, real and db.exists(), browser and db.exists(), shutil.which("node")
        self.fams = FAMS
        if self.real:
            import duckdb
            from suptracker import interets as IN
            con = duckdb.connect(str(db), read_only=True)
            try:
                self.fams = IN.payload(con)["familles"]
            finally:
                con.close()


def cle(fam) -> str:
    """This script's own reading of the code: FNV-1a, 32 bits, over the code points of « type|name », in base 36."""
    h = 2166136261
    for ch in f"{fam[0]}|{fam[1] or ''}":
        h = ((h ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    out = ""
    while True:
        h, r = divmod(h, 36)
        out = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + out
        if not h:
            return out


NOMS = ("esc", "famNom", "pisteCle", "pistesPropres", "pistes", "pistesLues", "pisteBtn", "pistesParties", "pistesCarte")
TETE = """
const S = {}; const lsStore = () => ({ getItem: (k) => (k in S ? S[k] : null) });
const garder = (k, v) => { S[k] = JSON.stringify(v); return true; }; const fmt = (x) => String(x);
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
"""
CORPS = """
out.cles = D.fams.map(pisteCle);
const lire = (raw) => { S.pistes = raw; return pistes.get(); };
out.sales = D.sales.map(lire);
delete S.pistes; out.ajouts = Array.from({ length: 12 }, (_, i) => pistes.add('k' + i)); out.plein = pistes.get(); pistes.add('k3'); pistes.remove('k0'); out.apres = pistes.get();
out.boutonPlein = (() => { S.pistes = JSON.stringify(out.plein); return [pisteBtn('k3', 'X'), pisteBtn('zz', 'X')]; })();
const p = { familles: D.temoins }; S.pistes = JSON.stringify([...D.temoins.map(pisteCle), 'zzzz']);
out.carte = pistesCarte(p); out.lues = pistesLues(p).lues.map((x) => x[1][2]); out.parties = pistesLues(p).parties;
S.pistes = '[]'; out.vide = pistesCarte(p); out.garder = pisteBtn('a1', D.temoins[2][2]);
process.stdout.write(JSON.stringify(out));
"""
SALES = [None, "", "{", "{}", "3", '["<img src=x>", 4, null, "AB", "a b", "ok1", "ok1", "12345678"]', json.dumps([f"c{i}" for i in range(30)])]


def joue(js: str, node: str, fams) -> dict:
    parts = [top(js, n) for n in NOMS]
    if not all(parts):
        raise RuntimeError(f"missing: {[n for n, x in zip(NOMS, parts) if not x]}")
    r = nodefile.run([node, "-e", TETE + "\n".join(parts) + CORPS], input=json.dumps({"fams": fams, "sales": SALES, "temoins": FAMS}),
                     capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-300:])
    return json.loads(r.stdout)


def pi1(js, node, fams) -> list:
    o, mien = joue(js, node, fams), [cle(f) for f in fams]
    bad = [] if o["cles"] == mien else [("codes", [x for x in zip(o["cles"], mien) if x[0] != x[1]][:3])]
    if len(set(mien)) != len({(f[0], f[1]) for f in fams}) or len(set(mien)) != len(fams):
        bad.append("two diplomas share a code")
    if any(not re.fullmatch(r"[0-9a-z]{1,7}", k) for k in mien):
        bad.append("a code the store would refuse")
    return bad


def pi2(js, node, fams) -> list:
    o, bad = joue(js, node, FAMS), []
    want = [[], [], [], [], [], ["ok1"], [f"c{i}" for i in range(10)]]
    if o["sales"] != want:
        bad.append(("hostile store", o["sales"]))
    if o["ajouts"] != [True] * 10 + [False] * 2 or o["plein"] != [f"k{i}" for i in range(10)] or o["apres"] != [f"k{i}" for i in range(1, 10)]:
        bad.append(("ten at most, once, removed", o["ajouts"], o["apres"]))
    if o["lues"] != [f[2] for f in FAMS] or o["parties"] != ["zzzz"] or "Une piste gardée n'est plus sur la carte des formations." not in o["carte"] \
            or "Mes pistes à discuter (4)" not in o["carte"] or "data-pistes-parties" not in o["carte"]:
        bad.append(("a diploma that left the map", o["lues"], o["parties"]))
    if o["vide"] != "":
        bad.append("an empty card shown")
    return bad


def pi3(js, node, fams) -> list:
    o, bad = joue(js, node, FAMS), []
    for x in (o["carte"], o["garder"]):
        if re.search(r"<b(?!utton\b)", x) or 'onclick="' in x:
            bad.append(("escape", x[-300:]))
    if ("Garder cette piste" not in o["garder"] or 'data-garder="1" aria-label="Garder cette piste : ' not in o["garder"] or 'data-garder="0" aria-label="Retirer cette piste : ' not in o["boutonPlein"][0]
            or 'aria-label="Pistes : 10 au maximum. X" disabled' not in o["boutonPlein"][1] or "Retirer cette piste" not in o["boutonPlein"][0] \
            or "disabled" in o["boutonPlein"][0] or " disabled" not in o["boutonPlein"][1] or "Pistes : 10 au maximum" not in o["boutonPlein"][1]):
        bad.append(("buttons", o["garder"], o["boutonPlein"]))
    ecrit = " ".join(top(js, n) for n in ("pisteBtn", "pistesParties", "pistesCarte", "upPistes", "UP_PISTES", "UP_QUESTIONS_PISTES"))
    if re.search(r"chances?\b|probabilit|garanti|%|\btu\b|\bton\b", ecrit) or "ne sont jamais envoyées" not in ecrit or "pas encore des vœux" not in ecrit:
        bad.append("words")
    if "${f[2]}" in ecrit or ecrit.count("esc(famNom(f[2]))") != 2:
        bad.append("a name printed raw")
    return bad


def pi4(js, node, fams) -> list:
    bad = []
    keys = re.search(r"const SITE_KEYS = \[(.*?)\];", js, re.S).group(1), re.search(r"const PERSO_KEYS = \[(.*?)\];", js, re.S).group(1)
    if any('"pistes"' not in k for k in keys) or "centres d'intérêt, pistes) ?" not in js:
        bad.append("the shared computer or « tout effacer » forgets them")
    import redteam_transfert as TR
    c = TR.Ctx.__new__(TR.Ctx)
    c.js = js
    prog = """
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')); const out = [];
for (const [raw, mode, mine] of D) { localStorage.setItem('pistes', JSON.stringify(mine)); localStorage.setItem('profile', '{"serie":"bg"}'); voeux.set(['7', '8']); voeuxApp.set(['9']); const t = transferRead(raw);
  if (!t) { out.push(t); continue; } const r = transferApply(t, mode); out.push([t.pis, r.pistes, pistes.get(), r.refus, voeux.get(), voeuxApp.get(), store.get('profile', null).serie]); }
out.push(transferLink([], null, [], ['a1', 'b2'])); out.push(transferLink(['1'], null, [], []));
process.stdout.write(JSON.stringify(out));"""
    dix = [f"m{i}" for i in range(9)]
    cas = [["i=a1.b2", "replace", ["zz"]], ["i=a1.b2", "add", ["a1"]], ["l=5", "replace", ["zz"]], ["i=<img>.A.a1.a1", "replace", []], ["i=a1.b2.c3", "add", dix]]
    o = TR.harness(c, prog, cas, js)
    la = [["7", "8"], ["9"], "bg"]                                       # a link of pistes alone leaves this device's lists and profile
    want = [[["a1", "b2"], 2, ["zz", "a1", "b2"], 0, *la], [["a1", "b2"], 1, ["a1", "b2"], 0, *la], [[], 0, ["zz"], 0, ["5"], [], "bg"], [["a1"], 1, ["a1"], 0, *la],
            [["a1", "b2", "c3"], 1, dix + ["a1"], 2, *la]]
    if o[:5] != want or not o[5].endswith("#/transfert/i=a1.b2") or "i=" in o[6]:
        bad.append(("moving", o))
    if 'pistes: ["interets", "une-page"]' not in top(js, "AUTRE_ONGLET"):
        bad.append("another tab's change is not seen")
    if "transferRefresh();" not in top(js, "autreOnglet"):
        bad.append("another tab's change leaves the transfer link and its QR code as they were")
    if "pistes.get()" not in top(js, "transferRefresh") or "${esc(k)}" not in top(js, "pisteBtn"):
        bad.append("the link forgets them")
    if len(re.findall(r'api\("/api/interets"\)', top(js, "upPistes"))) != 1 or re.search(r"api\([^)]*pist", js):
        bad.append("a request carries a kept diploma")
    return bad


FONCTIONS = {"PI1": pi1, "PI2": pi2, "PI3": pi3, "PI4": pi4}


def lance(c: Ctx, nom: str):
    if not c.node:
        return True, "node absent: not run"
    bad = FONCTIONS[nom](c.js, c.node, c.fams)
    return not bad, str(bad[:3]) if bad else f"{len(c.fams)} diplomas"


@check("PI1 a diploma's short code: this script's own reading, no two diplomas alike")
def _1(c):
    return lance(c, "PI1")


@check("PI2 the store: hostile values cleaned, ten at most, a diploma that left the map said so")
def _2(c):
    return lance(c, "PI2")


@check("PI3 what is written: the server's names, escaped; no word on admission")
def _3(c):
    return lance(c, "PI3")


@check("PI4 another device adds them, a link never erases them, no request carries them, « tout effacer » knows them")
def _4(c):
    return lance(c, "PI4")


BROWSER = r"""
const { chromium, devices } = require('playwright'); const base = process.argv[1];
(async () => { const b = await chromium.launch(), out = { err: [], req: [] }, c = await b.newContext({ ...devices['Pixel 5'] }), p = await c.newPage();
  p.on('pageerror', (e) => out.err.push(e.message)); p.on('request', (r) => out.req.push(r.url()));
  await p.goto(base + '/#/interets'); await p.waitForSelector('#int-form [data-int]', { state: 'attached' });
  await p.evaluate(() => { document.querySelectorAll('.int-theme').forEach((d) => { d.open = true; }); });
  for (const l of ["J'ai le sens du contact", "J'aime organiser, gérer"]) await p.getByRole('button', { name: l, exact: true }).click();
  out.vus = await p.locator('#int-diplomes > .int-fams').first().locator('> li').count();
  await p.evaluate(() => { document.querySelector('#int-diplomes .int-more').open = true; });
  const g = p.locator('#int-diplomes [data-piste]'); await g.nth(0).click(); out.focus = await p.evaluate(() => document.activeElement.textContent); await g.nth(1).click(); await g.nth(7).click();
  out.ouvert = await p.evaluate(() => document.querySelector('#int-diplomes .int-more').open);
  out.boutons = await p.evaluate(() => [...document.querySelectorAll('[data-piste]')].filter((x) => x.offsetHeight && x.offsetHeight < 44).length);
  out.trois = await p.locator('#int-pistes [data-piste]').count(); await p.locator('#int-pistes [data-piste]').nth(1).click();
  out.focus2 = await p.evaluate(() => document.activeElement.textContent); out.deborde = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  out.noms = await p.evaluate(() => [...document.querySelectorAll('#int-pistes strong')].map((x) => x.textContent)); out.cles = JSON.parse(await p.evaluate(() => localStorage.getItem('pistes')));
  await p.click('#int-pistes a.btnlink'); const pret = () => /\(\d+\)/.test((document.querySelector('#up-pistes h2') || {}).textContent || '');
  await p.waitForFunction(pret); out.seule = await p.evaluate(() => [document.querySelector('h1').textContent, [...document.querySelectorAll('#up-pistes .up-app-list li')].map((x) => x.textContent)]);
  // a vœu and no profile, then a list the server refuses: « Imprimer mes pistes » still prints them
  const vue = () => p.evaluate(() => [document.querySelectorAll('#up-pistes .up-app-list li').length, !!document.getElementById('up-print')]);
  await p.evaluate(() => localStorage.setItem('voeux', JSON.stringify(['4825']))); await p.goto('about:blank'); await p.goto(base + '/#/une-page'); await p.waitForFunction(pret, null, { timeout: 8000 }).catch(() => 0); out.sansProfil = await vue();
  await p.evaluate(() => localStorage.setItem('profile', JSON.stringify({ serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'ab', statut: 'terminale' })));
  await p.route('**/api/voeux*', (r) => r.fulfill({ status: 500, body: '{}' })); await p.goto('about:blank'); await p.goto(base + '/#/une-page'); await p.waitForFunction(pret, null, { timeout: 15000 }).catch(() => 0); out.panne = await vue(); await p.unroute('**/api/voeux*');
  await p.evaluate(() => { localStorage.setItem('voeux', JSON.stringify(['4825'])); localStorage.setItem('profile', JSON.stringify({ serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'ab', statut: 'terminale' })); });
  await p.goto('about:blank'); await p.goto(base + '/#/une-page'); await p.waitForFunction(pret); out.avec = await p.evaluate(() => [document.querySelector('h1').textContent, document.querySelectorAll('#up-pistes .up-app-list li').length]);
  // a link of pistes alone on a device with a list: one button, « Ajouter », the list untouched; the limit said; the same link again
  const lire = () => p.evaluate(() => [localStorage.getItem('voeux'), JSON.parse(localStorage.getItem('pistes')).length, ((document.querySelector('[role=status].info') || {}).textContent || '').replace(/\u00a0/g, ' ')]);
  const lien = async (i) => { await p.goto('about:blank'); await p.goto(base + '/#/transfert/i=' + i); await p.waitForSelector('#tf-install'); const t = await p.locator('main .toolbar button').allTextContents(); await p.click('#tf-install'); return [t, ...await lire()]; };
  out.lien = await lien('a1.b2'); out.encore = await lien('a1.b2');
  await p.evaluate(() => localStorage.setItem('pistes', JSON.stringify(Array.from({ length: 9 }, (_, i) => 'm' + i)))); out.plein = await lien('a1.b2.c3');
  // two tabs: kept in one, the other tab's button is told, and a stale one never removes it
  await p.evaluate(() => localStorage.setItem('pistes', '[]')); await p.goto(base + '/#/interets'); await p.waitForSelector('[data-piste]', { state: 'attached' });
  const q = await c.newPage(); await q.goto(base + '/#/interets'); await q.waitForSelector('#int-form [data-int]', { state: 'attached' }); const k = await p.locator('#int-diplomes [data-piste]').first().getAttribute('data-piste');
  await q.evaluate((x) => localStorage.setItem('pistes', JSON.stringify([x])), k); await p.waitForFunction((x) => (document.querySelector(`#int-diplomes [data-piste="${x}"]`) || {}).textContent === 'Retirer cette piste', k, { timeout: 5000 }).then(() => { out.onglet = true; }, () => { out.onglet = false; });
  // a transfer QR code on screen follows what the other tab does (Codex, PR 403), on both pages that show it
  out.qr = []; for (const page of ['voeux', 'profil']) { await q.evaluate(() => localStorage.setItem('pistes', '["a1"]')); await p.goto('about:blank'); await p.goto(base + '/#/' + page);
    await p.waitForFunction(() => /i=a1(&|$)/.test((document.getElementById('tr-url') || {}).value || '')); await p.evaluate(() => { document.querySelectorAll('details').forEach((d) => { d.open = true; }); document.getElementById('tr-qr').click(); });
    await p.waitForFunction(() => document.getElementById('tr-qrbox').children.length); await q.evaluate(() => localStorage.setItem('pistes', '["a1","b2"]'));
    out.qr.push(await p.waitForFunction(() => /i=a1\.b2(&|$)/.test(document.getElementById('tr-url').value) && !document.getElementById('tr-qrbox').children.length, null, { timeout: 5000 }).then(() => true, () => false)); }
  await p.goto('about:blank'); await p.goto(base + '/#/interets');
  // the tenth, and a browser that refuses
  await p.evaluate(() => localStorage.setItem('pistes', JSON.stringify(Array.from({ length: 9 }, (_, i) => 'm' + i)))); await p.reload(); await p.waitForSelector('#int-diplomes [data-piste]', { state: 'attached' });
  await p.locator('#int-diplomes [data-piste]').first().click(); out.dixieme = await p.evaluate(() => document.getElementById('sr-status').textContent);
  await p.evaluate(() => localStorage.setItem('pistes', '[]')); await p.reload(); await p.waitForSelector('#int-diplomes [data-piste]', { state: 'attached' });
  await p.evaluate(() => { const s = Storage.prototype.setItem; Storage.prototype.setItem = function (a, v) { if (a === 'pistes') throw new Error('non'); return s.call(this, a, v); }; });
  await p.locator('#int-diplomes [data-piste]').first().click(); out.refuse = await p.evaluate(() => document.getElementById('sr-status').textContent);
  // ten vœux and the ten longest names: the list alone on its page, the pistes on the second
  await p.reload(); const dix = await p.evaluate(async (ids) => { const f = (await (await fetch('/api/interets')).json()).familles; const l = f.sort((x, y) => y[2].length - x[2].length).slice(0, 10).map(pisteCle);
    localStorage.setItem('pistes', JSON.stringify(l)); localStorage.setItem('voeux', JSON.stringify(ids)); localStorage.setItem('profile', JSON.stringify({ serie: 'bg', spe1: 'MATHS', spe2: 'PC', mention: 'b', academie: 'Lyon', statut: 'terminale' })); return l.length; }, DIX);
  const w = await c.newPage(); await w.setViewportSize({ width: 1100, height: 900 }); await w.goto(base + '/#/une-page'); await w.waitForFunction(pret); await w.waitForSelector('.up-table tbody tr'); await w.waitForTimeout(1500);
  const pdf = (await w.pdf({ format: 'A4' })).toString('latin1'); out.papier = [dix, await w.evaluate(() => document.querySelector('.up-page').lastElementChild.id), (pdf.match(/\/Type\s*\/Page[^s]/g) || []).length];
  await b.close(); process.stdout.write(JSON.stringify(out)); })().catch((e) => { console.error(e); process.exit(1); });
"""


@check("PI5 (--browser) phone: keep, remove, print; lists stay open, the keyboard stays put, nothing sent")
def _5(c):
    if not c.browser or not c.node:
        return True, "skipped (no --browser)"
    import os
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"], cwd=ROOT,
                           env={**os.environ, "SUPTRACKER_DB": str(c.db), "SUPTRACKER_ANALYTICS": "off"})
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run([c.node, "-e", BROWSER.replace("DIX)", json.dumps(sample_ids(c.db)) + ")"), f"http://127.0.0.1:{port}"], capture_output=True, text=True, timeout=200, cwd=ROOT)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    if r.returncode:
        return False, r.stderr[-400:]
    o, bad = json.loads(r.stdout), []
    if o["vus"] != 5 or o["trois"] != 3 or len(o["noms"]) != 2 or len(o["cles"]) != 2:
        bad.append(("five first, three kept, one removed", o["vus"], o["trois"], o["noms"]))
    if o["focus"] != "Retirer cette piste" or not o["focus2"].startswith("Mes pistes à discuter (2)") or not o["ouvert"]:
        bad.append(("keyboard or opened list", o["focus"], o["focus2"], o["ouvert"]))
    if o["boutons"] or o["deborde"] > 0 or o["err"]:
        bad.append(("layout or error", o["boutons"], o["deborde"], o["err"]))
    if o["seule"] != ["Mes pistes à discuter", o["noms"]] or o["avec"] != ["Ma liste de vœux en une page", 2]:
        bad.append(("printed pages", o["seule"], o["avec"]))
    if o["sansProfil"] != [2, True] or o["panne"] != [2, True]:
        bad.append(("the pistes lost with an unreadable list", o["sansProfil"], o["panne"]))
    if o["lien"] != [["Ajouter ces pistes"], '["4825"]', len(o["cles"]) + 2, "2 pistes sont maintenant sur cet appareil."] or o["encore"][1:] != ['["4825"]', len(o["cles"]) + 2, "Ces pistes étaient déjà sur cet appareil."] \
            or o["plein"][1:] != ['["4825"]', 10, "1 piste est maintenant sur cet appareil. 2 pistes n'ont pas été ajoutées : 10 au maximum. Retirez-en une pour en garder une autre."]:
        bad.append(("a link of pistes alone", o["lien"], o["encore"], o["plein"]))
    if not o["onglet"] or o["dixieme"] != "Piste gardée. Vous en avez 10, le maximum." or o["refuse"] != "Piste non gardée : ce navigateur refuse d'enregistrer.":
        bad.append(("another tab, the tenth, a refusal", o["onglet"], o["dixieme"], o["refuse"]))
    if o["qr"] != [True, True]:
        bad.append(("a stale transfer QR code (Mes vœux, Mon profil)", o["qr"]))
    if o["papier"] != [10, "up-pistes", 2]:
        bad.append(("ten vœux and ten pistes on paper", o["papier"]))
    if any(k in u for k in o["cles"] for u in o["req"]):
        bad.append("a kept diploma was sent")
    return not bad, str(bad or "kept, removed, printed")


MUTANTS = [
    ("PI1", "a code from the name alone", '`${fam[0]}|${fam[1] || ""}`', "`${fam[1]}`"),
    ("PI1", "a signed code", "(h >>> 0).toString(36)", "h.toString(36)"),
    ("PI2", "the store trusted", "/^[0-9a-z]{1,7}$/.test(c)", "true"),
    ("PI2", "no limit", "  MAX: 10,\n  get() { try { return pistesPropres", "  MAX: 99,\n  get() { try { return pistesPropres"),
    ("PI2", "a diploma that left the map never said", "parties: v.filter((k) => !par.has(k))", "parties: []"),
    ("PI3", "a name printed raw on the card", "<strong>${esc(famNom(f[2]))}</strong>\n      <div", "<strong>${famNom(f[2])}</strong>\n      <div"),
    ("PI3", "a name printed raw on paper", "<li>${esc(famNom(f[2]))}</li>", "<li>${famNom(f[2])}</li>"),
    ("PI3", "a name raw in the button", '${full ? "." : " :"} ${esc(nom)}', '${full ? "." : " :"} ${nom}'),
    ("PI3", "the full list says nothing", '${full ? " disabled" : ""}>${dit}</button>', '>${dit}</button>'),
    ("PI4", "the shared computer forgets them", '"carteSel", "drill", "pistes",', '"carteSel", "drill",'),
    ("PI4", "a link of pistes erases the vœux", "  if (!t.ids.length && !app.length && !t.prof) return {", "  if (false) return {"),
    ("PI4", "pistes refused, never said", "pis.filter((k) => !pistes.has(k)).length;", "0;"),
    ("PI4", "another tab ignored", 'pistes: ["interets", "une-page"], ', ""),
    ("PI4", "a stale transfer QR code", "appVoeuBoutons(); transferRefresh();   // the transfer link", "appVoeuBoutons();   // the transfer link"),
    ("PI3", "the button does the opposite of its words", 'data-garder="${on ? 0 : 1}"', 'data-garder="${on ? 1 : 0}"'),
    ("PI4", "a link erases them", "if (!pistes.has(k) && pistes.add(k)) np++;", "{ pistes.set([]); if (pistes.add(k)) np++; }"),
    ("PI4", "a link's codes not cleaned", 'pis = pistesPropres((q.get("i") || "").split("."), pistes.MAX)', 'pis = (q.get("i") || "").split(".")'),
    ("PI4", "the transfer forgets them", "voeuxApp.get(), pistes.get());", "voeuxApp.get());"),
]


@check("PI6 mutants: every seeded bug is caught by the check it targets")
def _6(c):
    if not c.node:
        return True, "node absent: not run"
    manque = []
    for cible, nom, a, b in MUTANTS:
        if c.js.count(a) != 1:
            manque.append(f"{nom} (anchor {c.js.count(a)})")
            continue
        try:
            bad = FONCTIONS[cible](c.js.replace(a, b), c.node, c.fams)
        except Exception as e:  # noqa: BLE001  a mutant that cannot run is caught
            bad = [repr(e)]
        if not bad:
            manque.append(nom)
    return not manque, f"{len(MUTANTS) - len(manque)}/{len(MUTANTS)} caught; missed {manque}"


def run(db: Path = DB, real: bool = False, browser: bool = False) -> list[dict]:
    c, out = Ctx(db, real, browser), []
    for nom, f in CHECKS:
        try:
            ok, d = f(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"crash {type(e).__name__}: {e}"
        out.append({"check": nom, "ok": bool(ok), "detail": d})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--db", type=Path, default=DB)
    a = ap.parse_args()
    res = run(a.db, a.real, a.browser)
    for x in res:
        print("PASS" if x["ok"] else "FAIL", x["check"], "\n      ", str(x["detail"])[:900])
    sys.exit(0 if all(x["ok"] for x in res) else 1)
