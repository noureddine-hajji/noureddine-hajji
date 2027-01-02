"""Red team of audit 14, keyboard and screen reader in the search (28 December 2026).

LE1 the two buttons of a card name their formation, escaped, for the ear only; a button drawn again keeps the name; « Retirer… » has no
    aria-pressed beside it; without a name the buttons are what they were
LE2 the opener's link is kept in this tab's history only, and the focus goes to it only when it is in sight
LE3 (--browser) the search on a computer and on a phone: one heading per card, no two cards with the same link or button name, the zone and
    its reliability explained in « Détail »; a formation opened from the list or from « Mes vœux », then « Retour »: the focus is on
    that formation's link, in sight, the page where it was; no horizontal scroll, no JS error
LE4 mutants: each seeded bug is caught (those only a browser sees with --browser)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from redteam_chiffres import top  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
CHECKS = []


def check(name):
    return lambda fn: CHECKS.append((name, fn)) or fn


class Ctx:
    def __init__(self, browser: bool = False):
        self.js, self.browser = APP.read_text(encoding="utf-8"), browser


def boutons(js: str) -> list:
    prog = """
    const voeuxApp = { MAX: 20, v: [], has(c) { return this.v.includes(c); }, get() { return this.v; } }, voeux = { MAX: 20, v: [], has(c) { return this.v.includes(c); }, get() { return this.v; } }, basket = { v: [], get() { return this.v; } };
    const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
    """ + "\n".join(top(js, n) for n in ("compareButton", "voeuButton", "appVoeuLabel", "appVoeuButton")) + """
    const N = 'BTS <b>"x"</b>, Lycée A', out = [];
    for (const v of [[], ["1"], Array.from({ length: 20 }, (_, i) => String(i + 10))]) { voeux.v = v; basket.v = v; voeuxApp.v = v; out.push([voeuButton("1", false, N), compareButton("1", N), appVoeuButton("1", N), voeuButton("1", true), compareButton("1"), appVoeuButton("1")]); }
    console.log(JSON.stringify(out));"""
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return [("does not run", r.stderr[-200:])]
    bad, nom = [], 'BTS &lt;b&gt;&quot;x&quot;&lt;/b&gt;, Lycée A'
    for k, (v, c, w, v0, c0, w0) in enumerate(json.loads(r.stdout)):
        for h in (v, c, w):
            if f'<span class="sr-only"> : {nom}</span></button>' not in h or f'data-nom="{nom}"' not in h:
                bad.append((k, "the name", h[:160]))
        for h in (v, c, w, v0, c0, w0):
            if "aria-pressed" in h or "<b>" in h:
                bad.append((k, "pressed or raw", h[:160]))
        if "sr-only" in v0 + c0 + w0 or "data-nom" in v0 + c0 + w0:
            bad.append((k, "a name nobody gave", v0[:120]))
    i = js.index("function autreOnglet(k, v) {")
    for bout in ("bouton(x.getAttribute(sel), x.dataset.nom)", "x.innerHTML = neuf.innerHTML", "voeuButton(c, false, n)"):
        if bout not in js[i:i + 1600]:
            bad.append(("the other tab's change drops the name", bout))
    return bad


@check("LE1 the buttons name their formation, escaped; kept when drawn again; no aria-pressed beside words that change")
def le1(c):
    bad = boutons(c.js)
    return not bad, bad[:3]


def retour(js: str) -> list:
    bad = [b for b in ("s.de = { href, y, n: ", "d.y === s.y ? d : null", "  if (!l && !s.de) return;\n  delete s.de;\n", "!(e.ctrlKey || e.metaKey || e.shiftKey || e.altKey)", "  routeDe = lienOuvert();\n", "  if (routeDe && (!champ || (act.dataset.pose && charge && charge.geste === (gardeFocus.geste || 0))) && retourSurLien(routeDe)) return;\n", "&& pliMot(x) === pli)",
                       "return document.activeElement === x;", "document.activeElement !== pose ||", '"keydown", "pointerdown", "wheel", "touchstart", "hashchange"',
                       "const fin = Date.now() + 5000") if js.count(b) != 1]
    i = js.index("const lienOuvert"); j = js.index("let scrollSave = 0", i)
    return bad + [w for w in ("localStorage", "sessionStorage", "store.", "fetch(", "api(", "track") if w in js[i:j]]


@check("LE2 the opened link: in this tab's history only, focused only in sight")
def le2(c):
    bad = retour(c.js)
    return not bad, bad


PROG = r"""
const { chromium } = require("playwright");
(async () => {
  const [B, a, z, seul, partie] = process.argv.slice(1), fait = (x) => !partie || partie === x, b = await chromium.launch(), out = {}, errs = [];
  let fini = false; process.on("unhandledRejection", (e) => { if (fini) return; console.error(e); process.exit(1); });
  const P = { serie: "bg", spe1: "MATHS", spe2: "PC", mention: "b", academie: "Lyon", statut: "terminale" };
  for (const [nom, vp] of [["ordinateur", { width: 1280, height: 800 }], ["telephone", { width: 390, height: 844 }]].filter((x) => !seul || x[0] === seul)) {
    const c = await b.newContext({ viewport: vp }), p = await c.newPage(); p.setDefaultTimeout(40000);
    p.on("pageerror", (e) => errs.push(nom + " " + String(e)));
    if (a) await p.route("**/app.js*", async (r) => { const s = await (await r.fetch()).text(); if (!s.includes(a)) errs.push("anchor"); await r.fulfill({ contentType: "text/javascript", body: s.replace(a, () => z) }); });
    await p.addInitScript((x) => { if (!localStorage.profile) { localStorage.setItem("profile", JSON.stringify(x)); localStorage.setItem("voeux", JSON.stringify(["7377", "6834", "4157", "11259"])); } }, P);
    const o = out[nom] = {};      // each part starts from an address of its own, so a seeded bug replays its part only
    await p.goto(B + "/#/s/licence%20droit"); await p.waitForSelector("#carte-items .carte-rc .zbadge"); await p.waitForTimeout(1500);
    if (fait("cartes")) {
    o.cartes = await p.$$eval("#carte-items .carte-rc", (x) => { const nu = (e) => e.textContent.replace(/\s+/g, " ").trim(), rc = x.map((e) => [e.querySelectorAll("h3 .rc-title").length, nu(e.querySelector(".rc-title")), e.dataset.pick, ...[...e.querySelectorAll("[data-voeu], [data-cmp]")].map(nu)]);
      return { n: x.length, titres: rc.every((r) => r[0] === 1), nommes: rc.every((r) => r.slice(3).every((t) => t.includes(" : "))), pressed: document.querySelectorAll("#carte-items [data-cmp][aria-pressed], #carte-items [data-voeu][aria-pressed]").length }; });
    o.sens = await p.$$eval("#carte-items .carte-rc", (x) => x.filter((e) => e.querySelector(".zbadge[title]") && e.querySelector(".cc-more")).map((e) => { const d = e.querySelector(".cc-more").textContent.replace(/\s+/g, " "), t = (q) => { const y = e.querySelector(q); return !y || d.includes(y.title.replace(/\s+/g, " ")); }; return t(".zbadge[title]") && t(".zfiab"); }));
    // pressed, drawn again: the same formation is still named
    const v = p.locator("#carte-items [data-voeu]").nth(2), cod = await v.getAttribute("data-voeu"), avant = await v.textContent(); await v.click(); await p.waitForTimeout(400);
    const apres = await p.locator(`#carte-items [data-voeu="${cod}"]`).textContent(); o.garde = avant.split(" : ").slice(1).join() === apres.split(" : ").slice(1).join() && avant !== apres;
    }
    const aller = async (sel, n, pli, recharge) => {
      const l = p.locator(sel).nth(n); if (pli) await l.evaluate((x) => { for (let d = x.closest("details"); d; d = d.parentElement.closest("details")) d.open = true; }); await l.scrollIntoViewIfNeeded(); await p.waitForTimeout(400);
      const h = await l.getAttribute("href"), y = await p.evaluate(() => scrollY); await l.focus(); await p.keyboard.press("Enter");
      await p.waitForFunction((x) => location.hash === x, h); const h1 = await p.waitForFunction(() => document.activeElement.tagName === "H1", null, { timeout: 15000 }).then(() => "H1", () => "");
      if (recharge) { await p.reload(); await p.waitForSelector(".sum-tile"); }      // nothing kept in memory: the page fills again, card after card
      await p.goBack(); await p.waitForFunction((x) => document.activeElement.getAttribute("href") === x, h, { timeout: 9000 }).catch(() => 0); await p.waitForTimeout(1200);      // then late answers have their say
      return await p.evaluate(([x, y0, dans]) => { const e = document.activeElement, r = e.getBoundingClientRect(); return [e.getAttribute("href") === x && (!dans || !!e.closest("details[open]")), r.top >= 0 && r.bottom <= innerHeight, dans || Math.abs(scrollY - y0) < 400]; }, [h, y, !!pli]).then((r) => [h1 === "H1", ...r]);
    };
    if (fait("liens")) {
    o.liste = await aller("#carte-items .rc-title", 8); o.pli = await aller('#carte-items .cc-more a[href^="#/f/"]', 5, true); o.plifrais = await aller('#carte-items .cc-more a[href^="#/f/"]', 4, true, true); await p.goto(B + "/#/voeux"); await p.waitForSelector('#view a[href="#/f/4157"]'); await p.waitForTimeout(1500);
    // left another way (an address), further down than the link opened before: the place read comes back, no older link takes it; a new tab keeps no link
    o.barre = [];
    await aller('#view a[href^="#/f/"]', 0); await p.evaluate(() => window.scrollTo(0, 3500)); await p.waitForTimeout(400);
    const lu = await p.evaluate(() => scrollY); await p.evaluate(() => { location.hash = "#/carte"; });
    await p.waitForFunction(() => location.hash === "#/carte"); await p.waitForTimeout(800); await p.goBack(); await p.waitForTimeout(2000);
    o.barre.push(lu > 2500, Math.abs(await p.evaluate(() => scrollY) - lu) < 60);
    await p.evaluate(() => document.querySelector('#view a[href^="#/f/"]').dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, ctrlKey: true }))); o.barre.push(await p.evaluate(() => !(history.state || {}).de));
    await p.evaluate(() => window.scrollTo(0, 0)); await p.waitForTimeout(300);
    o.voeux = await aller('#view a[href^="#/f/"]', 2); await p.waitForSelector('.vx-jpo a[href="#/f/7377"], #vx-jpo a[href="#/f/7377"]').catch(() => 0);
    const jpo = await p.evaluate(() => { const x = [...document.querySelectorAll('#view a[href="#/f/7377"]')].find((a) => !a.closest("details") && a.getBoundingClientRect().top + scrollY > 1500); if (x) x.id = "essai-jpo"; return !!x; });
    o.bas = jpo ? await aller("#essai-jpo", 0, false, true) : ["no link far down the page"].map(() => false);
    // none of the three texts kept for the place is in the fold (a long « Détail » read far down): the link alone opens it again
    await p.goto(B + "/#/s/licence%20droit"); await p.waitForSelector("#carte-items .carte-rc .zbadge"); await p.waitForTimeout(1200);
    await p.evaluate(() => { window.reperes = () => []; }); o.nu = await aller('#carte-items .cc-more a[href^="#/f/"]', 5, true); await p.reload();
    }
    if (fait("tard")) {
    // « Détail » opened with the keyboard while the badges are still on their way: they redraw the cards, the title of the fold keeps the focus
    // so does the link opened from « Détail », among the two links the card has to that formation
    for (const quoi of ["titre", "lien"]) {
    let lache; const attend = new Promise((r) => { lache = r; }); await p.unroute("**/api/reconnaissance*").catch(() => 0); await p.route("**/api/reconnaissance*", async (r) => { await attend; await r.continue(); });
    await p.goto(B + "/#/s/licence%20droit"); await p.reload(); await p.waitForSelector(quoi === "titre" ? "#carte-items .cc-more summary" : '#carte-items .cc-more a[href^="#/f/"]', { state: "attached" }); await p.waitForTimeout(3500);
    const pli = await p.evaluate((q) => { let s = document.querySelectorAll("#carte-items .cc-more > summary")[1], x = s; if (q === "lien") { x = document.querySelectorAll('#carte-items .cc-more a[href^="#/f/"]')[1]; x.closest(".cc-more").open = true; s = x; } x.focus(); x.dataset.essai = "1"; return s.closest("[data-pick]").dataset.pick; }, quoi);
    lache(); await p.waitForFunction(() => !document.querySelector("#carte-items [data-essai]"), null, { timeout: 15000 }).catch(() => 0);
    o[quoi] = await p.evaluate(([c, q]) => { const e = document.activeElement, k = e.closest("[data-pick]"); return [!e.dataset.essai, !!k && k.dataset.pick === c && (q === "titre" ? e.tagName === "SUMMARY" : !!e.closest(".cc-more[open]") && e.getAttribute("href") === "#/f/" + c)]; }, [pli, quoi]);
    }
    }
    if (fait("offres")) {
    // the apprenticeship buttons: no two offers under one name
    await p.goto(B + "/#/s/bts%20apprentissage%20paris"); await p.waitForSelector("#carte-items .cc-more [data-appvoeu]", { state: "attached" }); await p.waitForTimeout(800);
    o.offres = await p.$$eval("#carte-items [data-appvoeu]", (x) => { const m = new Map(); let nu = true; for (const b of x) { const t = b.textContent.replace(/\s+/g, " ").trim(); nu = nu && t.includes(" : "); (m.get(t) || m.set(t, new Set()).get(t)).add(b.dataset.appvoeu); } return [x.length > 3, nu, [...m.values()].every((s) => s.size === 1)]; });
    }
    if (fait("lent")) {
    // every answer late: no fold the student left closed is open after « Retour »; and « Retour » before the reloaded page is drawn says the page
    await p.evaluate(() => localStorage.setItem("voeux", '["11259"]')); await p.goto(B + "/#/voeux"); await p.reload(); await p.waitForSelector('#view details a[href="#/f/11259"]', { state: "attached" }); await p.waitForTimeout(1500);
    const plis = () => p.evaluate(() => [...document.querySelectorAll("#view details[open] > summary")].map((s) => s.textContent.trim().slice(0, 60)).sort().join("|"));
    const l = p.locator('#view details', { has: p.locator('summary', { hasText: 'Le poids publié par chaque formation' }) }).last().locator('a[href="#/f/11259"]').first(); await l.evaluate((x) => { for (let d = x.closest("details"); d; d = d.parentElement.closest("details")) d.open = true; }); await l.scrollIntoViewIfNeeded(); await p.waitForTimeout(400);
    const ouverts = await plis(); await l.focus(); await p.keyboard.press("Enter"); await p.waitForFunction(() => location.hash === "#/f/11259"); await p.waitForTimeout(600);
    let ms = 300; await p.route(/\/api\/(?!e$)/, (r) => setTimeout(() => r.continue().catch(() => 0), ms && /jpo\/liste/.test(r.request().url()) ? 2500 : ms));      // the open days, above the folds, last
    await p.reload(); await p.waitForSelector(".sum-tile"); await p.waitForTimeout(1500); await p.goBack(); await p.waitForTimeout(5500); o.ferme = [ouverts.length > 0, (await plis()).split("|").every((s) => ouverts.split("|").includes(s))];
    await p.goto(B + "/#/voeux"); await p.waitForSelector('#view a[href="#/f/11259"]'); await p.waitForTimeout(1500); await p.locator('#view a[href="#/f/11259"]').first().focus(); await p.keyboard.press("Enter"); await p.waitForFunction(() => location.hash === "#/f/11259"); await p.waitForTimeout(500);
    ms = 900; await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(300); await p.goBack(); await p.waitForTimeout(6000);
    o.tot = await p.evaluate(() => [document.activeElement !== document.body, !!document.getElementById("sr-status").textContent]);
    ms = 0; }
    if (fait("suite")) {
    // a card with an apprenticeship offer: its « Détail » gains words when the figures of the cards arrive, long after the page is back
    await p.goto(B + "/#/s/bts%20electrotechnique");
    await p.waitForFunction(() => /electrotechnique/.test(localStorage.getItem("carteFiltres2") || ""));      // reloaded before the page keeps the new search, the one before came back
    await p.reload(); await p.waitForSelector("#carte-items .cc-more [data-appvoeu]", { state: "attached" }); await p.waitForTimeout(1200);
    const h = await p.evaluate(() => { const d = document.querySelector("#carte-items .cc-more [data-appvoeu]").closest(".cc-more"), x = d.querySelector('a[href^="#/f/"]'); d.open = true; x.scrollIntoView({ block: "center" }); return x.getAttribute("href"); });
    await p.waitForTimeout(400); await p.locator(`#carte-items .cc-more a[href="${h}"]`).focus(); await p.keyboard.press("Enter"); await p.waitForFunction((x) => location.hash === x, h); await p.waitForTimeout(600);
    let tard = 7000; const couche = /\/api\/carte\/couche\?.*partie=details/, retient = (r) => setTimeout(() => r.continue().catch(() => 0), tard);
    await p.route(couche, retient); await p.reload(); await p.waitForSelector(".sum-tile"); await p.goBack();
    const surLien = () => p.evaluate((x) => { const e = document.activeElement; return e.getAttribute("href") === x && !!e.closest(".cc-more[open]"); }, h);
    await p.waitForTimeout(4000); o.appris = [await surLien()]; await p.unroute(couche, retient);
    // « Retour » to the search: a field reached before the end of the page (a screen reader's next field) keeps the student and their letters
    await p.goto(B + "/#/s/licence%20droit"); await p.reload(); await p.waitForSelector("#carte-items .rc-title"); await p.waitForTimeout(800); await p.locator("#carte-items .rc-title").first().focus(); await p.keyboard.press("Enter"); await p.waitForFunction(() => location.hash.startsWith("#/f/")); await p.waitForTimeout(800);
    await p.evaluate(() => { const v = new MutationObserver(() => { const q = document.getElementById("cs-q"); if (q) { v.disconnect(); q.focus({ preventScroll: true }); } }); v.observe(document.getElementById("view"), { childList: true, subtree: true }); });
    await p.goBack(); await p.waitForSelector("#carte-items .rc-title"); await p.waitForTimeout(1500); o.champ = [await p.evaluate(() => document.activeElement.id === "cs-q")];
    // the page being reloaded, drawn again because another tab changed the list: still the first page, nothing announced, the focus left alone
    await p.goto(B + "/#/voeux"); await p.waitForSelector('#view a[href^="#/f/"]'); await p.waitForTimeout(1200); await p.evaluate(() => window.scrollTo(0, 900)); await p.waitForTimeout(500);
    const lent = (r) => setTimeout(() => r.continue().catch(() => 0), 1200), api = /\/api\/(?!e$)/, q = await c.newPage(); await q.goto(B + "/#/aide"); await q.waitForTimeout(500);
    await p.route(api, lent); await p.reload({ waitUntil: "domcontentloaded" }); await p.waitForTimeout(1900); const attendue = await p.evaluate(() => a11yFirst && !!META);      // read, not drawn to the end
    await q.evaluate(() => localStorage.setItem("voeux", '["7377","6834"]')); await p.waitForFunction(() => !a11yFirst); await p.waitForTimeout(1500);
    o.onglet = [attendue, await p.evaluate(() => document.activeElement === document.body && !document.getElementById("sr-status").textContent)]; await p.unroute(api, lent); await q.close();
    }
    if (nom === "ordinateur" && fait("metiers")) { await p.goto(B + "/#/metiers"); await p.waitForSelector('#view a[href="#/metiers-apres"]'); await p.waitForTimeout(800); await p.focus('#view a[href="#/metiers-apres"]'); await p.keyboard.press("Enter"); await p.waitForFunction(() => location.hash === "#/metiers-apres"); await p.waitForTimeout(800); await p.goBack(); await p.waitForTimeout(1500);
      o.metiers = [await p.evaluate(() => document.activeElement.getAttribute("href") === "#/metiers-apres")]; }
    o.deborde = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    await c.close();
  }
  console.log(JSON.stringify({ out, errs })); fini = true; await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


ATTENDUS = {"cartes", "sens", "garde", "liste", "pli", "plifrais", "nu", "barre", "voeux", "bas", "titre", "lien", "offres", "ferme", "tot", "appris", "champ", "onglet", "deborde"}


def navigateur(base: str, a: str = "", z: str = "", seul: str = "", partie: str = "") -> list:
    r = nodefile.run(["node", "-e", PROG, base, a, z, seul, partie], capture_output=True, text=True, timeout=280)
    if r.returncode:
        return [("crash", r.stderr[-300:])]
    d = json.loads(r.stdout)
    bad = [("JS", e) for e in d["errs"][:2]]
    for nom, o in d["out"].items():
        if "cartes" in o:
            k = o["cartes"]
            if k["n"] < 10 or not k["titres"] or not k["nommes"] or k["pressed"]:
                bad.append((nom, "cards", k))
            if len(o["sens"]) < 5 or not all(o["sens"]):
                bad.append((nom, "zone not explained", len(o["sens"]), sum(o["sens"])))
            if not o["garde"]:
                bad.append((nom, "name lost"))
        bad += [(nom, w, o[w]) for w in ("liste", "pli", "plifrais", "nu", "barre", "voeux", "bas", "titre", "lien", "offres", "ferme", "tot", "appris", "champ", "onglet", "metiers") if not all(o.get(w, [True]))]
        if o["deborde"] > 0:
            bad.append((nom, "scroll", o["deborde"]))
        if not partie and set(o) - {"metiers"} != ATTENDUS:
            bad.append((nom, "a part not read", sorted(ATTENDUS ^ set(o))))
    return bad


@check("LE3 (--browser): headings, names, the zone explained in « Détail »; « Retour » gives the focus back to the formation opened")
def le3(c):
    if not c.browser:
        return True, "skipped: --browser"
    from redteam_focus_page import Serveur
    with Serveur() as base:
        bad = navigateur(base)
    return not bad, bad[:4]


MUTANTS = [
    (boutons, "the name raw", '"Comparer"}${nom ? `<span class="sr-only"> : ${esc(nom)}</span>`', '"Comparer"}${nom ? `<span class="sr-only"> : ${nom}</span>`'),
    (boutons, "the name lost when drawn again", "bouton(x.getAttribute(sel), x.dataset.nom)", "bouton(x.getAttribute(sel))"),
    (boutons, "pressed again", '<button type="button" class="btn-sec" data-cmp="${esc(cod)}" ', '<button type="button" class="btn-sec" aria-pressed="${inB}" data-cmp="${esc(cod)}" '),
    (retour, "a link that takes no focus taken for a success", "return document.activeElement === x;", "return true;"),
    (retour, "the focus taken from a student who moves", "document.activeElement !== pose ||", ""),
    (retour, "the opened link written in the browser's storage", "const lienOuvert = () =>", 'const lienOuvert = () => localStorage.setItem("de", "") ||'),
    (retour, "an older link takes the place read since", "d.y === s.y ? d : null", "d.y !== undefined ? d : null"),
    (retour, "a link opened in a new tab kept", "!(e.ctrlKey || e.metaKey || e.shiftKey || e.altKey)", "true"),
]
VIVANTS = [
    ("the title takes the focus back", "  if (routeDe && (!champ || (act.dataset.pose && charge && charge.geste === (gardeFocus.geste || 0))) && retourSurLien(routeDe)) return;\n", "  routeDe = null;\n", "liens"),
    ("the first link to the formation, not the one opened", "const x = memesLiens(de.href, de.pli)[de.n];", "const x = memesLiens(de.href, de.pli)[0];", "liens"),
    ("the cards still loading not waited for", "  if (routeDe) retourAttendu(routeDe, target);\n", "", "liens"),
    ("the fold left closed", '  for (let d = x.closest("details:not([open])"); d; d = d.parentElement.closest("details:not([open])")) d.open = true;\n', "", "liens"),
    ("the fold's title lost when the cards are drawn again", 'const carte = on && (cle || on.tagName === "SUMMARY") ?', "const carte = on && cle ?", "tard"),
    ("the card's title for the link in « Détail » when the cards are drawn again", "b = k ? pareils(k)[rang] :", "b = k ? pareils(k)[0] :", "tard"),
    ("a fold opened for a link of another one", "&& pliMot(x) === pli)", ")", "lent"),
    ("« Retour » before the page is drawn: nothing said, no focus", "  if (encore) premiereAdresse = location.href; else if (backTo !== null) a11yFirst = false;\n", "", "lent"),
    ("the same page drawn again taken for another one", "if (encore) premiereAdresse = location.href; else if (backTo !== null)", "if (backTo !== null)", "suite"),
    ("a fold told by words that come late", '[...s.childNodes].filter((n) => !(n.matches && n.matches(".sr-only")))', "[...s.childNodes]", "suite"),
    ("a field the student reached taken for one the page focused", "(act.dataset.pose && charge && ", "(charge && ", "suite"),
    ("two offers of a CFA with one name", "return [titreCourt(o.formation || \"\"), o.etablissement, ...(k.length > 2 ? [`${k.length} parcours`] : k)]", "return [o.etablissement]", "offres"),
    ("the meaning left in the hover title", "carteDetail(f, ctx) + carteSens(f, z, ctx)", "carteDetail(f, ctx)", "cartes"),
    ("the cards' buttons without a name", "`${voeuButton(f.cod_aff_form, false, nom)}${compareButton(f.cod_aff_form, nom)}", "`${voeuButton(f.cod_aff_form)}${compareButton(f.cod_aff_form)}", "cartes"),
    ("no heading", '<h3 class="rc-h">', '<div class="rc-h">', "cartes"),
    ("a field the page itself focused keeps the student from the link", "(!champ || (act.dataset.pose && charge && charge.geste === (gardeFocus.geste || 0)))", "!champ", "metiers"),
]


@check("LE4 mutants: each seeded bug is caught (--browser for what only it sees)")
def le4(c):
    manque = []
    for f, nom, a, z in MUTANTS:
        if c.js.count(a) != 1 or not f(c.js.replace(a, z)):
            manque.append(f"{nom} ({c.js.count(a)})")
    n = len(MUTANTS)
    if c.browser:
        from redteam_focus_page import Serveur
        n += len(VIVANTS)
        with Serveur() as base:
            for nom, a, z, partie in VIVANTS:
                bad = navigateur(base, a, z, "ordinateur" if partie == "metiers" else "telephone", partie)
                if c.js.count(a) != 1 or not bad or any(x[0] in ("crash", "JS") for x in bad):
                    manque.append(f"{nom} ({c.js.count(a)}) {bad[:1]}")
    vus = "" if c.browser else f"; {len(VIVANTS)} more skipped: --browser"
    return not manque, f"{n - len(manque)}/{n} caught{vus}; missed {manque}"


def run(real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(browser), []
    for name, fn in CHECKS:
        if checks and name.split()[0] not in checks:
            continue
        try:
            ok, d = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run(browser=a.browser, checks=set(filter(None, a.checks.split(","))) or None)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "\n      ", r["detail"][:900])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
