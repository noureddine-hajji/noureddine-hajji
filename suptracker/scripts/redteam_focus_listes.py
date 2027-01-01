"""Red team of the gestures that dropped the keyboard at the top of the page, and of the lists that open a page (January 2027).

    python scripts/redteam_focus_listes.py [--browser]

An independent audit replayed the site at the keyboard. After « ajouter à mes vœux », a lycée chosen, « Annuler » or Enter on the map, the
focus fell on the page's body: the next Tab started again at the top, and nothing was said. A list such as « Session » opened a new page at
the first arrow and sent the student to its title.

FL1 wiring: every list that opens a page goes through `listeVers`, every gesture named here says where the focus goes; no bare redraw is left
FL2 browser, gestures: real keys; the focus is on the element named here and on the screen, the next Tab goes on from there, the change is said
FL3 browser, lists: the same list, at the same height, one entry of the history, the choice said; a key held, a word typed, a choice made while
    the answer is on its way, Tab or a link meanwhile, a page that cannot be read, « Retour »
FL4 browser, mouse and finger: a list opens its page as before; after each gesture the focus has not moved, and scrollY, read before the gesture and
    again once the page has settled, is the same (a page still filling held the focused element in place, and jumped)
FL5 browser, a slow or a failed answer: « Chargement… » beside the list and the old figures marked as long as they stand under the new choice, the message
    on the screen, never the old year under the new address, no choice lost, the control the student went to meanwhile
    FL2, FL4, FL5, « Mes vœux » drawn again (a vœu added, removed): every answer it waits for is held and let go in three orders, the place read after each
FL6 mutants: the wiring in memory, the behaviour in the browser (--browser)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from redteam_focus_page import Serveur  # noqa: E402

CHECKS: list = []
# the control, then what must follow it (written from the pages, not from a pattern)
FILS = {
    "Session of a formation": '"sess").onchange = (e) => listeVers(e.target, `#/f/',
    "both lists of the specialties": 'for (const l of [ss, st]) l.onchange = () => listeVers(l, `#/specialites/${ss.value}/${encodeURIComponent(st.value)}`);',
    "« Mes vœux » drawn again, the place held": "  tientPlace(y);\n",
    "a vœu removed outside terminale": 'tientPlace(window.scrollY); voeuAction(el.dataset.vxdel, viewVoeux, ["#vx-h", "h1"]); }; });\n  bindShare(ids, store.get("profile", null) ? prof : null);             // sprint 22: never a default profile (review)\n  bindTransfer();                                                       // PR 17: the same person, on another device\n}',
    "a page that cannot be read": "\n  listePerdue();  ",
    "« Comparer » and « Ajouter » while a year is read": "return (listeVers.part ? enRoute() : refreshFiche()).then(",
    "lists of the selectivity page": "const goTo = (sel, lab, m) => listeVers(sel, `#/selectivite/",
    "Type, selectivity": '"sdip").onchange = (e) => goTo(e.target, e.target.value, "")',
    "Mention, selectivity": '"smen").onchange = (e) => goTo(e.target, D.label, e.target.value)',
    "lists of « Je me réoriente »": "const goTo = (sel, lab, m) => listeVers(sel, `#/reorientation/",
    "Type, réorientation": '"rdip").onchange = (e) => goTo(e.target, e.target.value, "")',
    "Discipline, réorientation": '"rmen").onchange = (e) => goTo(e.target, D.label, e.target.value)',
    "ajouter, Compléter ma liste": 'vxAjoute(el.dataset.vxadd, [el.closest("#vx-completer-plus") ? "#vx-completer-plus" : "section.card#vx-completer"])',
    "ajouter, plan B": "if (vxAjoute(a.cod_aff_form, [() => {",
    "redraw of Mes vœux": '|| new Promise(() => {})), auClavier(...sels, "#vx-h", "h1"), listeDit(avant, true, ',
    "privés payants, Compléter": 'gardeFocus(loadCompleter(qs, marker, rate, cb.checked, prof), auClavier("#vx-paid"))',
    "privé hors contrat, plan B": 'auClavier(() => box.querySelector("[data-pbpaid]"), () => box.querySelector("h2, h3, [data-panne]"))',
    "lycée chosen": 'retourA("#lyc-q");                                        // the field',
    "lycée removed": '      retourA("#lyc-q");\n    };',
    "ville removed": 'bindVille(() => { draw(); retourA("#pf-ville"); })',
    "profil effacé": 'store.set("villeDepart", null); draw(); retourA("h1"); }',
    "Annuler": 'confirmErase = false; draw(); retourA("#pf-erase"); }',
    "tout effacé": 'if (partageFini) gardeFocus(null, ["#pf-fin-fait", "h1"]); else retourA("h1"); }',
    "Annuler, tout effacer": 'confirmEraseAll = false; draw(); retourA("#pf-erase-all"); }',
    "a pin of the map": 'document.getElementById(formation ? "carte-sel" : "carte-osm");\n  if (la) focusLa(la);\n  dire(title);',
    "Fermer, formation of the map": 'gardeFocus(null, auClavier("#carte-osm"));',
}


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, browser=False):
        self.browser = browser
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text(encoding="utf-8")
        self.css = (ROOT / "suptracker" / "static" / "style.css").read_text(encoding="utf-8")


@check("FL1 wiring: every list that opens a page and every gesture of the audit says where the focus goes")
def fl1(c):
    bad = [k for k, v in FILS.items() if c.js.count(v) != 1]
    bad += [("a list opens a page by itself", m.group(0)[:90]) for m in re.finditer(r"\.onchange = [^\n]*location\.(?:hash|href) ?= ?[^\n]*", c.js)]
    bad += [("« Mes vœux » drawn again without its place", m.group(0)[:90]) for m in re.finditer(r"[^\n]*(?:voeux\.add\([^\n]*\)\)|=>) viewVoeux\(\)[^\n]*", c.js)]
    # the words of the wait: those the site shows already (the server's home while an address opens), in their colour
    deja, ici = (re.search(re.escape(q) + r'::(?:before|after) \{ content: ("[^"]*");[^}]*(color: var\([^)]*\))', c.css) for q in ("html.arrive #view", "label[data-attend]"))
    bad += [] if deja and ici and deja.groups() == ici.groups() else ["the words of the wait"]
    return not bad, bad or f"{len(FILS)} places"


BROWSER = r"""
const { chromium } = require("playwright");
(async () => {
  const [B, a, z, SCENE, APP, SEUL] = process.argv.slice(1), b = await chromium.launch(), out = {}, errs = [];
  let fini = false; process.on("unhandledRejection", (e) => { if (fini) return; console.error(e); process.exit(1); });
  const P = { serie: "bg", spe1: "MATHS", spe2: "SES", mention: "ab", academie: "Lyon", statut: "terminale" };
  const wide = { viewport: { width: 1280, height: 800 } }, etroit = { viewport: { width: 360, height: 740 } }, tel = { ...etroit, hasTouch: true, isMobile: true };
  const open = async (opts, url, prof, voeux, pret) => {
    const c = await b.newContext(opts), p = await c.newPage(); p.setDefaultTimeout(60000);
    p.on("pageerror", (e) => errs.push(String(e))); p.enCours = 0; p.on("request", () => { p.enCours++; }); for (const e of ["requestfinished", "requestfailed"]) p.on(e, () => { p.enCours--; });
    await p.route(/openstreetmap/, (r) => r.abort());
    if (a) await p.route("**/app.js*", async (r) => { const s = require("fs").readFileSync(APP, "utf8"); if (!s.includes(a)) errs.push("anchor"); await r.fulfill({ contentType: "text/javascript", body: s.replace(a, () => z) }); });
    await c.addInitScript(([x, v]) => { if (sessionStorage.vu) return; sessionStorage.vu = "1"; if (x) localStorage.setItem("profile", JSON.stringify(x)); if (v) localStorage.setItem("voeux", JSON.stringify(v)); }, [prof, voeux]);
    await p.goto(B + url); await p.locator(pret).first().waitFor({ state: "attached", timeout: 90000 }); await p.waitForTimeout(600);
    return p;
  };
  const ici = (p) => p.evaluate(() => { const x = document.activeElement, r = x.getBoundingClientRect(), v = document.getElementById("view");
    return { tag: x.tagName, id: x.id, top: r.top, vu: x !== document.body && r.bottom > 0 && r.top < innerHeight, dans: x !== v && v.contains(x), dit: document.getElementById("sr-status").textContent, h: location.hash, n: history.length, y: scrollY, fv: x !== document.body && x.matches(":focus-visible") }; });
  const est = (p, w, t = LONG) => p.waitForFunction((w) => { const x = document.activeElement; return x !== document.body && x.matches(w); }, w, { timeout: t }).then(() => true, () => false);
  const dit = (nom, ok, quoi) => { out[nom] = !!ok; if (!ok) errs.push(nom + " " + JSON.stringify(quoi)); if (SEUL === nom) { console.log(JSON.stringify({ out, errs })); process.exit(0); } };      // a seeded bug: only the result it must fail
  const LONG = SEUL ? 9000 : 30000;      // the longest wait for an event that comes, or never does: a seeded bug often has none to wait for
  const joue = (...noms) => !SEUL || noms.some((n) => SEUL.startsWith(n));      // and only the pages that lead to it
  // one gesture: the key, the element that must have the focus, on the screen, its first line too; what is said; the next Tab, not at the top
  const geste = async (nom, p, sel, k, veut, mots, apres = null, w = 1200) => {
    const l = typeof sel === "string" ? p.locator(sel).first() : sel;
    await p.keyboard.press("Shift"); await l.focus(); await p.waitForTimeout(100); await p.evaluate(() => { document.getElementById("sr-status").textContent = ""; });
    await p.keyboard.press(k); await p.waitForTimeout(300); const la = await est(p, veut); await p.waitForTimeout(w);
    const s = await ici(p), encore = await p.evaluate((w) => document.activeElement.matches(w), veut);
    await p.keyboard.press("Tab"); const t = await p.evaluate((w) => { const x = document.activeElement; return { dans: document.getElementById("view").contains(x), la: !w || !!x.closest(w), t: x.tagName + " " + (x.id || x.textContent.slice(0, 30)) }; }, apres);
    dit(nom, la && encore && s.vu && s.top > -30 && s.top < 640 && (mots === null || (mots === "" ? !s.dit : new RegExp(mots).test(s.dit))) && t.dans && t.la, { la, encore, s, t });
  };
  // no choice waiting, no page being read (never a fixed delay: the machine of the nightly job is slow)
  const pose = async (p, ms = 20000) => { await p.waitForTimeout(50); const ok = await p.waitForFunction(() => !listeVers.part && !listeVers.quitte && !charge, null, { timeout: ms }).then(() => true, () => false); await p.waitForTimeout(300); return ok; };
  // the page has settled: no request, the same length and the same place for a second
  const repos = async (p) => { let vu = "", n = 0; for (let k = 0; k < 200 && n < 7; k++) { const x = await p.evaluate(() => document.documentElement.scrollHeight + "|" + scrollY); n = x === vu && p.enCours <= 0 ? n + 1 : 0; vu = x; await p.waitForTimeout(150); } };
  const lente = (p, url, ms) => p.route(url, async (r) => { await new Promise((f) => setTimeout(f, ms)); await r.continue().catch(() => 0); });
  // keys pressed with no gap longer than `max`: a machine that stops for a while is not a student who does, the scene is played again
  const suite = async (faire, max) => { for (let k = 0; ; k++) { const p = await faire(); const trou = await p.evaluate(() => Math.max(0, ...window.touches.slice(1).map((t, i) => t - window.touches[i]))); if (trou < max || k === 5) return p; await p.context().close(); } };
  const compte = (p) => p.evaluate(() => { window.touches = []; window.addEventListener("keydown", () => { touches.push(performance.now()); window.adresse = location.hash; }, true); });
  const L3 = ["6269", "6270", "3204"], liste = (p) => p.evaluate(() => JSON.parse(localStorage.voeux || "[]").length);

  const voeux = async () => {
    let p;
    if (joue("(a)")) { p = await open(etroit, "/#/voeux", P, L3, "[data-vxadd]");
    await geste("(a) compléter", p, "[data-vxadd]", "Enter", "#vx-completer, #vx-h", "^Formation ajoutée à votre liste de vœux : 4 formations$", "#vx-completer, .card", 2500);
    dit("(a) un vœu", await liste(p) === 4, await liste(p)); }
    if (joue("2x")) { p = await open(wide, "/#/voeux", P, L3, "[data-vxadd]");                 // the key pressed twice: one vœu, nothing opened or taken back
    await p.locator("[data-vxadd]").first().focus(); await p.keyboard.press("Enter"); await p.waitForTimeout(120); await p.keyboard.press("Enter"); await p.waitForTimeout(2500); await p.keyboard.press("Enter"); await p.waitForTimeout(400);
    dit("2x compléter", await liste(p) === 4 && (await ici(p)).h === "#/voeux" && (await ici(p)).vu, await ici(p)); }
    for (const [n, o] of [["(b) plan B", etroit], ["(b) plan B, large", wide]]) {
      if (!joue("(b)")) break;
      p = await open(o, "/#/voeux", P, L3, "[data-vxplanb]"); await p.locator("[data-vxplanb]").first().focus(); await p.keyboard.press("Enter"); await p.locator("[data-pbpin]").first().waitFor();
      await geste(n, p, "[data-pbpin]", "Enter", ".vx-table tr:has([data-vxplanb])", "^Formation ajoutée à votre liste de vœux : 4 formations$", ".vx-table tr", 2500);
      await p.keyboard.press("Shift+Tab"); await p.keyboard.press("Enter"); await p.waitForTimeout(300);
      dit(n + ", Entrée encore", (await ici(p)).h === "#/voeux" && !(await p.$(".planb-row")) && await liste(p) === 4, await ici(p));
    }
    for (const [n, o] of [["privé, téléphone", etroit], ["privé, ordinateur", wide]]) {
      p = await open(o, "/#/f/5506", P, null, "[data-pbpaid]"); await p.evaluate(() => document.querySelectorAll("#planb details").forEach((d) => { d.open = true; }));
      const coche = p.locator("[data-pbpaid]").first();
      await geste(n, p, coche, "Space", "[data-pbpaid]", null); dit(n + ", cochée", await coche.isChecked(), 0);
    }
  };
  const profil = async () => {
    const deplie = async (p) => { await p.evaluate(() => { [...document.querySelectorAll("#pf .pf-fold")].pop().open = true; }); };
    const cherche = async (p) => { await deplie(p); await p.locator("#lyc-q").focus(); await p.waitForFunction(() => LYC); await p.keyboard.type("lycee ampere", { delay: 20 }); await p.locator("[data-lyc]").first().waitFor(); await p.waitForTimeout(300); };
    let p = await open(wide, "/#/profil", P, null, "#lyc-q"); await cherche(p);
    await geste("(c) lycée", p, "[data-lyc]", "Enter", "#lyc-q", null); dit("(c) son nom", /amp/i.test(await p.locator("#lyc-q").inputValue()), 0);
    await geste("lycée retiré", p, "#lyc-clear", "Enter", "#lyc-q", null);
    p = await open(wide, "/#/profil", null, null, "#lyc-q"); await cherche(p); await geste("(c) lycée, sans profil", p, "[data-lyc]", "Enter", "#lyc-q", null);
    p = await open(etroit, "/#/profil", { ...P, boursier: true }, null, "[name=boursier]");
    await geste("(d) boursier", p, "[name=boursier]", "Space", "[name=boursier]", null); dit("(d) décochée", !(await p.locator("[name=boursier]").isChecked()) && await p.evaluate(() => JSON.parse(localStorage.profile).boursier === false), 0);
    p = await open(wide, "/#/profil", { ...P, moyenne: 13 }, null, "[name=moyenne]");      // the average emptied, then Tab: its fold closed too
    await p.locator("[name=moyenne]").focus(); await p.keyboard.press("Control+A"); await p.keyboard.press("Delete"); await p.keyboard.press("Tab"); await p.waitForTimeout(500);
    dit("moyenne vidée", (await ici(p)).dans && await p.evaluate(() => !JSON.parse(localStorage.profile).moyenne), await ici(p));
    for (const [n, x] of [["(e) annuler", "#pf-erase"], ["annuler tout", "#pf-erase-all"]]) {
      await p.locator(x).focus(); await p.keyboard.press("Enter"); await p.waitForTimeout(150);
      await geste(n, p, x + "-no", "Enter", x, null);
    }
    await p.locator("#pf-erase").focus(); await p.keyboard.press("Enter"); await geste("effacer", p, "#pf-erase-yes", "Enter", "h1", null);
    p = await open(wide, "/#/profil", P, null, "#pf-erase-all"); await p.locator("#pf-erase-all").focus(); await p.keyboard.press("Enter"); await geste("tout effacer", p, "#pf-erase-all-yes", "Enter", "h1", null);
    p = await open(wide, "/#/profil", P, null, "#pf-ville"); await p.evaluate(() => { store.set("villeDepart", { nom: "Lyon", dep: "69", lat: 45.76, lon: 4.83 }); viewProfil(); }); await p.locator("#pf-ville-clear").waitFor();
    await geste("ville retirée", p, "#pf-ville-clear", "Enter", "#pf-ville", null);
  };
  const carte = async () => {
    for (const [n, o] of [["", wide], [", étroit", etroit]]) {
      const p = await open(o, "/#/carte", P, null, "#carte-items [data-pick]"); await p.locator("#carte-osm").scrollIntoViewIfNeeded(); await p.locator(".carte-pin").first().waitFor(); await p.waitForTimeout(1500);
      await geste("(f) groupe" + n, p, ".carte-pin[title$=' formations']", "Enter", "#carte-osm", "^[\\d\\s\u202f\u00a0]+ formations$", "#carte-osm");
      await p.waitForTimeout(500); const pin = p.locator(".carte-pin:not([title$=' formations'])").first(); if (!(await pin.count())) { dit("(f) formation" + n, false, "no pin"); continue; }
      const nom = await pin.getAttribute("title"); await geste("(f) formation" + n, p, pin, "Enter", "#carte-sel", null, "#carte-sel"); const x = await ici(p); dit("(f) dite" + n, x.dit === nom, [x.dit, nom]);
      await geste("fermer la formation" + n, p, "#carte-sel [data-unpin]", "Enter", "#carte-osm", null, "#carte-osm");
    }
  };
  // the figures of the card come late, or never: the card is drawn again under the keyboard, which stays on the same control, the page where it was (the
  // card grows by the lines of its figures)
  const chiffres = async () => {
    for (const [n, o, sel, rate] of [["fermer", wide, "[data-unpin]", 0], ["fermer, étroit, une panne", etroit, "[data-unpin]", 1], ["la fiche complète", wide, ".cc-more a[href^='#/f/']", 0], ["une bulle fermée", wide, ".tip", 0]]) {
      if (!joue("chiffres tardifs, " + n) && !(sel === ".tip" && joue("chiffres tardifs, la bulle"))) continue;
      const p = await open(o, "/#/carte", P, null, "#carte-items [data-pick]"); await p.locator("#carte-osm").scrollIntoViewIfNeeded(); await p.locator(".carte-pin").first().waitFor(); await p.waitForTimeout(1000);
      await p.evaluate(() => { const l = carteUI.layer.getLayers()[0]; carteUI.map.setView(l.getLatLng(), 16, { animate: false }); }); await p.waitForFunction(() => carteUI.layer.getLayers().some((x) => carteUI.chiffres.get(x.options.formation))); await repos(p);
      let lache, tenue = 0; const tient = new Promise((f) => { lache = f; });
      await p.route(/carte\/chiffres/, async (r) => { const rep = await r.fetch(); tenue++; await tient; await (rate ? r.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"panne"}' }) : r.fulfill({ response: rep })); });
      // a formation with figures, made one that is on no page of the list yet: they are asked when its card opens
      await p.keyboard.press("Shift"); await p.evaluate(() => { const m = carteUI.layer.getLayers().find((x) => carteUI.chiffres.get(x.options.formation)); carteUI.chiffres.delete(m.options.formation); m.getElement().focus(); }); await p.keyboard.press("Enter"); await est(p, "#carte-sel"); await p.waitForFunction(() => carteUI.chiffres.get(carteUI.sel) === null).catch(() => 0);
      await p.evaluate(() => { document.querySelector("#carte-sel .cc-more").open = true; }); const l = p.locator("#carte-sel " + sel).first(); await l.focus(); await p.waitForTimeout(300);
      const bulle = () => p.evaluate(() => getComputedStyle(document.activeElement, "::after").display !== "none"), ouverte = sel === ".tip" && await bulle(); if (ouverte) await p.keyboard.press("Escape");      // read, then closed: it stays closed
      const s0 = await ici(p), attend = await p.evaluate(() => { document.activeElement.vieux = true; return carteUI.chiffres.get(carteUI.sel) === null; }); lache(); await p.waitForFunction(() => carteUI.chiffres.get(carteUI.sel) !== null); await p.waitForTimeout(500);
      const s = await ici(p), la = await p.evaluate((q) => { const x = document.activeElement; return x.matches("#carte-sel " + q) && !x.vieux && !!document.querySelector("#carte-sel .cc-more").open; }, sel);
      dit("chiffres tardifs, " + n, tenue && attend && la && s.vu && Math.abs(s.top - s0.top) < 60, [tenue, attend, la, s0, s]);
      if (sel === ".tip") { const f = await bulle(); await p.keyboard.press("Tab"); await p.keyboard.press("Shift+Tab"); dit("chiffres tardifs, la bulle", ouverte && !f && await bulle(), [ouverte, f]); }      // gone back to, it opens again
      if (sel === "[data-unpin]") { await p.keyboard.press("Enter"); await p.waitForTimeout(500); const f = await ici(p); dit("chiffres tardifs, " + n + ", Entrée", f.id === "carte-osm" && f.vu && !(await p.$("#carte-sel .carte-rc")), f); }
    }
  };
  // Tab to a pin near the edge: the map comes to it, its pins are drawn again; the keyboard is still on that pin, and Enter opens its card
  const bord = async () => {
    const p = await open(wide, "/#/carte", null, null, "#carte-items [data-pick]"); await p.locator("#carte-osm").scrollIntoViewIfNeeded(); await p.locator(".carte-pin").first().waitFor(); await p.waitForTimeout(1500);
    const k = await p.evaluate(() => { const c = document.getElementById("carte-osm").getBoundingClientRect(); return [...document.querySelectorAll(".carte-pin")].findIndex((x) => { const r = x.getBoundingClientRect(); return !/ formations$/.test(x.title) && (r.left < c.left || r.right > c.right || r.top < c.top || r.bottom > c.bottom); }); });
    const pin = p.locator(".carte-pin").nth(k), nom = await pin.getAttribute("title"); await p.keyboard.press("Shift"); await pin.evaluate((e) => { e.vieux = true; e.focus(); }); await p.waitForTimeout(2500);
    const s = await p.evaluate(() => { const x = document.activeElement, c = document.getElementById("carte-osm").getBoundingClientRect(), r = x.getBoundingClientRect(); return [x.title, !x.vieux, r.left >= c.left && r.right <= c.right && r.top >= c.top && r.bottom <= c.bottom]; });
    dit("Tab jusqu'à un point du bord", k >= 0 && s[0] === nom && s[1] && s[2], [k, nom, s]);
    await p.keyboard.press("Enter"); await p.waitForTimeout(800); dit("puis Entrée", (await ici(p)).id === "carte-sel" && (await ici(p)).dit === nom, await ici(p));
    // the map two zooms closer under a group, then Tab from pin to pin: drawn again each time it moves, never without an end (a pin that calls the map, the
    // map that draws its pins again... the page stopped answering)
    const q = await open(wide, "/#/carte", P, null, "#carte-items [data-pick]"); await q.locator("#carte-osm").scrollIntoViewIfNeeded(); await q.locator(".carte-pin").first().waitFor(); await q.waitForTimeout(1500);
    const t0 = await q.evaluate(() => carteUI.tour); await q.keyboard.press("Shift"); await q.locator(".carte-pin[title$=' formations']").first().focus(); await q.waitForTimeout(500);
    // each Tab once the map stands still and its pins have been drawn again (pressed at fixed times, it came before them on a slow machine, and missed the bug): false, the page no longer answers
    const dodo = (t) => new Promise((f) => setTimeout(f, t)), calme = () => Promise.race([dodo(20000).then(() => false), q.evaluate(() => new Promise((f) => { const m = carteUI.map, debut = performance.now(); let t = carteUI.tour, n = debut;
      const vois = () => { const x = performance.now(); if (carteUI.tour !== t || m._animatingZoom || (m._panAnim && m._panAnim._inProgress)) { t = carteUI.tour; n = x; } if (x - n > 500 || x - debut > 15000) f(true); else setTimeout(vois, 50); }; vois(); }))]);
    q.evaluate(() => { const l = carteUI.layer.getLayers().find((m) => m.getElement() === document.activeElement); carteUI.map.setView(l.getLatLng(), carteUI.map.getZoom() + 2); }).catch(() => 0); await dodo(100);
    let vif = await calme(); for (let k = 0; k < 6 && vif; k++) { q.keyboard.press("Tab").catch(() => 0); await dodo(100); vif = await calme(); }
    const fin = vif ? await q.evaluate(() => [carteUI.tour, document.getElementById("carte-osm").contains(document.activeElement)]) : [1e6];
    dit("la carte et ses points", fin[0] - t0 < 13 && fin[1], [t0, fin]);
  };
  // a list: one arrow, the same list at the same height, still there when the late answers have come; the address changed, no entry added
  const change = async (nom, p, id, k, mots) => {
    const l = p.locator(id); await l.waitFor(); await l.focus(); await p.waitForTimeout(500);
    const s0 = await ici(p), v0 = await l.inputValue(); await p.evaluate((q) => { document.querySelector(q).vieux = true; }, id);
    await p.keyboard.press(k);
    const neuve = await p.waitForFunction((q) => { const x = document.querySelector(q); return x && !x.vieux && document.activeElement === x; }, id, { timeout: LONG }).then(() => true, () => false);
    const s1 = await ici(p); await p.waitForTimeout(1500); const s2 = await ici(p), v = neuve ? await l.inputValue() : "";
    const choix = neuve ? await l.evaluate((x) => x.selectedOptions[0].textContent) : "";
    dit(nom, neuve && v !== v0 && s1.h !== s0.h && s2.n === s0.n && "#" + s2.id === id && Math.abs(s1.top - s0.top) < 3 && Math.abs(s2.top - s0.top) < 3 && s2.dit === `${mots} : ${choix}`, { neuve, v0, v, s0, s1, s2 });
  };
  const listes = async () => {
    let p;
    if (joue("session d'une formation")) { p = await open(wide, "/#/f/6269", P, null, "#sess"); await change("session d'une formation", p, "#sess", "ArrowUp", "Session"); }
    if (joue("session, étroit")) { const p2 = await open(etroit, "/#/f/6269", P, null, "#sess"); await change("session, étroit", p2, "#sess", "ArrowUp", "Session"); }
    // the tab the student had opened, the arrows again, then « Retour » and « Suivant »
    if (joue("session, flèche", "l'onglet", "Retour", "Suivant")) { const q = await open(wide, "/#/voeux", P, L3, '#view a[href="#/f/6269"]'); await q.locator('#view a[href="#/f/6269"]').first().focus(); await q.keyboard.press("Enter"); await q.locator("#sess").waitFor(); await q.waitForTimeout(800);
    await q.locator('[role=tab]').nth(2).focus(); await q.keyboard.press("Enter"); const onglet = await q.locator('[role=tab][aria-selected=true]').textContent();
    for (let k = 0; k < 3; k++) await change("session, flèche " + (k + 1), q, "#sess", "ArrowUp", "Session");
    dit("l'onglet gardé", await q.locator('[role=tab][aria-selected=true]').textContent() === onglet, onglet);
    for (let k = 0; k < 4; k++) {      // the page looks for the link five seconds, no more: a machine that needs longer to draw the list goes back again
      const t0 = Date.now(); await q.goBack(); await q.locator("[data-vxdel]").first().waitFor(); if (Date.now() - t0 < 4000 || k === 3) break; await q.goForward(); await q.locator("#sess").waitFor(); await pose(q); }
    const lien = await est(q, 'a[href="#/f/6269"]'); dit("Retour", lien && (await ici(q)).h === "#/voeux" && (await ici(q)).vu, await ici(q));
    await q.goForward(); await q.locator("#sess").waitFor(); await q.waitForTimeout(500); dit("Suivant", (await ici(q)).h === "#/f/6269/2022" && await q.locator("#sess").inputValue() === "2022", await ici(q)); }
    if (joue("type, réorientation", "discipline", "la page est")) { p = await open(etroit, "/#/reorientation", null, null, "#rdip"); await change("type, réorientation", p, "#rdip", "ArrowDown", "Type de diplôme"); await change("discipline", p, "#rmen", "ArrowDown", "Discipline (mention du diplôme)");
    dit("la page est celle de la liste", await p.evaluate(() => document.getElementById("rliste").textContent.startsWith("Formations " + document.getElementById("rdip").value + " · " + document.getElementById("rmen").value)), 0); }
    if (joue("session des", "type des")) { p = await open(etroit, "/#/specialites", null, null, "#ss"); await change("session des spécialités", p, "#ss", "ArrowUp", "Session"); await change("type des spécialités", p, "#st", "ArrowDown", "Type de formation"); }
    if (joue("mention, sél", "type, sél")) { p = await open(etroit, "/#/selectivite/BUT", null, null, "#sdip"); await change("mention, sélectivité", p, "#smen", "ArrowDown", "Mention"); await change("type, sélectivité", p, "#sdip", "ArrowDown", "Type de diplôme"); }
    if (joue("session, page")) { p = await open(wide, "/formation/6269", null, null, "#sess"); await change("session, page au nom propre", p, "#sess", "ArrowUp", "Session"); }      // the address a search engine gives
  };
  const vite = async () => {
    const R = "/#/reorientation/BUT", api = "**/api/reorientation?*", titre = (p) => p.evaluate(() => [document.getElementById("rliste").textContent, document.getElementById("rdip").value, document.getElementById("rmen").value, location.hash].join("|"));
    let n = 0, v6 = "", lon = 0;
    let p = await suite(async () => {
      const p = await open(wide, R, null, null, "#rdip"); n = 0; p.on("request", (r) => { if (/api\/reorientation\?/.test(r.url())) n++; });
      v6 = await p.evaluate(() => { const s = document.getElementById("rdip"); return s.options[s.selectedIndex + 6].value; }); lon = await p.evaluate(() => history.length); await compte(p);
      // the draws are counted too: arrows 40 ms apart share the reading of the vocabulary, one request whatever the pause
      await p.evaluate(() => { window.traces = 0; const f = window.route; window.route = (...x) => { traces++; return f(...x); }; });
      await p.locator("#rdip").focus(); for (let k = 0; k < 6; k++) { await p.keyboard.press("ArrowDown"); await p.waitForTimeout(40); } await p.waitForTimeout(400); await pose(p); return p;
    }, 250);
    let s = await ici(p); const tr = await p.evaluate(() => traces); dit("touche tenue", n === 1 && tr === 1 && s.id === "rdip" && await p.locator("#rdip").inputValue() === v6 && await p.evaluate(() => history.length) === lon, { n, tr, s, v6 });
    // one word is one choice: the same list to its last letter, no other page asked before it (the address at the last key: a slow answer hid it). Typed with
    // its capital: Chromium 141, the runner's, chooses nothing for « licence », on a bare page too (measured), 158 does
    let meme = ""; p = await suite(async () => {
      const p = await open(wide, R, null, null, "#rdip"); await compte(p); await p.locator("#rdip").focus(); await p.$eval("#rdip", (e) => { e.vieux = true; }); const lu = await p.evaluate(() => location.hash); await p.keyboard.type("Licence", { delay: 250 });
      meme = await p.evaluate((h) => document.activeElement.vieux && window.adresse === h && document.activeElement.value, lu); await p.waitForTimeout(1200); await pose(p); return p;
    }, 800);
    dit("un mot", /^Licence/.test(meme || "") && await titre(p) === `Formations ${meme}|${meme}||#/reorientation/${encodeURIComponent(meme)}` && (await ici(p)).id === "rdip", [meme, await titre(p)]);
    // a newer choice while the answer is on its way: the answer held, the second arrow, the answer let go before that arrow's page is asked
    p = await open(wide, R, null, null, "#rdip"); let lache, vues = 0; const tient = new Promise((f) => { lache = f; }); await p.route(api, async (r) => { vues++; const rep = await r.fetch(); if (vues === 1) await tient; else await new Promise((f) => setTimeout(f, 1200)); await r.fulfill({ response: rep }); });
    const v2 = await p.evaluate(() => { const s = document.getElementById("rdip"); return s.options[s.selectedIndex + 2].value; });
    await p.evaluate(() => { window.pages = new Set(); new MutationObserver(() => pages.add((document.getElementById("rliste") || {}).textContent)).observe(document.getElementById("view"), { childList: true, subtree: true }); });
    await p.locator("#rdip").focus(); await p.keyboard.press("ArrowDown"); for (let k = 0; k < 200 && !vues; k++) await p.waitForTimeout(100); await p.waitForTimeout(600); await p.keyboard.press("ArrowDown"); lache(); await p.waitForTimeout(1800); await pose(p);
    s = await ici(p); dit("un autre choix pendant la lecture", (await titre(p)).startsWith(`Formations ${v2}|${v2}|`) && s.id === "rdip" && s.dit.endsWith(v2) && await p.evaluate(() => pages.size === 1), [await titre(p), s, await p.evaluate(() => [...pages])]);
    // Tab before the answer: the next field keeps the keyboard
    await p.locator("#rdip").focus(); await p.keyboard.press("ArrowUp"); await p.waitForTimeout(700); await p.keyboard.press("Tab"); await pose(p); s = await ici(p); dit("Tab pendant la lecture", s.id === "rmen" && s.vu, s);
    // a link opened before the answer: the page asked for, nothing else (its answer comes after the end of the wait: the old list is still there)
    await lente(p, "**/api/**", 900);
    await p.locator("#rdip").focus(); await p.keyboard.press("ArrowDown"); await p.waitForTimeout(100); await p.evaluate(() => { location.hash = "#/comprendre"; }); await p.waitForTimeout(1500); await pose(p); s = await ici(p); dit("une autre page pendant l'attente", s.h === "#/comprendre" && s.tag === "H1" && !(await p.$("#rdip")), s);
    p = await open(wide, "/#/f/6269", P, null, "#sess"); await p.route("**/api/formation/6269?*", async (r) => { await new Promise((f) => setTimeout(f, 1500)); await r.continue(); });
    await p.locator("#sess").focus(); await p.keyboard.press("ArrowUp"); await p.waitForTimeout(900); s = await ici(p); dit("la fiche reste pendant la lecture", s.id === "sess" && s.vu, s);
    // a choice whose page cannot be read: said, and « Retour » leads to the list, where it was
    p = await open(wide, "/#/selectivite/BUT", null, null, "#sdip"); await p.route("**/api/selectivite?*", (r) => (/mention=/.test(r.request().url()) ? r.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"panne"}' }) : r.continue()));
    await p.locator("#smen").focus(); await p.keyboard.press("ArrowDown"); await p.locator("#err-retry").waitFor(); await p.waitForTimeout(200); s = await ici(p); const panne = s.tag === "H1" && /^Page : /.test(s.dit); await p.goBack(); const la = await p.locator("#sdip").waitFor({ timeout: LONG }).then(() => true, () => false); await p.waitForTimeout(300);
    dit("une panne, puis Retour", panne && la && (await ici(p)).h === "#/selectivite/BUT" && await p.locator("#sdip").inputValue() === "BUT", [s, la, p.url()]);
  };
  const souris = async () => {
    // a list chosen with a mouse or a finger: a new entry, the page from its top, its title, as before
    let p = await open(wide, "/#/f/6269", P, null, "#sess"); const s0 = await ici(p); await p.keyboard.press("Tab");
    await p.$eval("#sess", (e) => { e.scrollIntoView(); e.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true })); }); await p.locator("#sess").selectOption("2024"); await est(p, "h1[data-title]"); await pose(p);
    let s = await ici(p); dit("liste à la souris", s.h === "#/f/6269/2024" && s.n === s0.n + 1 && s.tag === "H1" && s.y === 0 && /^Page : /.test(s.dit) && !(await p.$("[data-attend], [aria-busy]")), s); await p.goBack(); await p.waitForFunction(() => { const x = document.getElementById("sess"); return x && x.value !== "2024"; }).catch(() => 0); await pose(p); dit("liste à la souris, Retour", (await ici(p)).h === "#/f/6269" && await p.locator("#sess").inputValue() !== "2024", await ici(p));
    // a finger: the letters of the phone never open by themselves; the fold closes as it did
    p = await open(tel, "/#/profil", { ...P, boursier: true }, null, "#lyc-q"); await p.locator("[name=boursier]").tap(); await p.waitForTimeout(500);
    dit("boursier au doigt", !(await p.evaluate(() => [...document.querySelectorAll("#pf .pf-fold")].pop().open)), 0);
    await p.locator("#pf .pf-fold > summary").last().tap(); await p.locator("#lyc-q").tap(); await p.keyboard.type("lycee ampere", { delay: 20 }); await p.locator("[data-lyc]").first().waitFor(); const y = (await ici(p)).y; await p.locator("[data-lyc]").first().tap(); await p.waitForTimeout(500);
    s = await ici(p); dit("lycée au doigt", s.tag !== "INPUT" && !s.fv && await p.evaluate(() => !!JSON.parse(localStorage.profile).lycee), [y, s]);
    await p.locator("#lyc-clear").tap(); await p.waitForTimeout(400); dit("lycée retiré au doigt", (await ici(p)).tag !== "INPUT", await ici(p));
    p = await open(wide, "/#/carte", P, null, "#carte-items [data-pick]"); await p.locator(".carte-pin").first().waitFor(); await p.waitForTimeout(1500); await p.locator(".carte-pin[title$=' formations']").first().click({ force: true }); await p.waitForTimeout(900); s = await ici(p); dit("carte à la souris", !s.fv && s.dit !== null && !/^[\d\s]+ formations$/.test(s.dit), s);
  };
  // each gesture this change touches, with the mouse then a finger: where the page was before, where it is once it has settled (a shorter page: its end).
  // Nothing has the focus once the control pressed is gone, as before this change
  const place = async (o) => {
    const doigt = !!o.hasTouch, n = doigt ? " au doigt" : " à la souris", presse = (l) => (doigt ? l.tap() : l.click());
    const pointe = async (nom, p, sel, mots = "", vrai = () => true) => {
      const l = p.locator(sel).first(); await l.waitFor(); await l.scrollIntoViewIfNeeded(); await repos(p); await p.evaluate(() => { document.getElementById("sr-status").textContent = ""; });
      const y0 = await p.evaluate(() => scrollY); await presse(l); await p.waitForTimeout(400); await repos(p);
      const s = await ici(p), fin = await p.evaluate(() => document.documentElement.scrollHeight - innerHeight);
      dit(nom + n, Math.abs(s.y - Math.min(y0, fin)) < 2 && new RegExp(mots).test(s.dit) && await vrai(), [y0, fin, s]); dit(nom + n + ", sans focus", s.tag === "BODY", s);
    };
    const AJOUT = "^Formation ajoutée à votre liste de vœux : 4 formations$", payants = async (p) => p.route(/voeux\/completer$/, async (r) => { const rep = await r.fetch(); await r.fulfill({ response: rep, json: { ...(await rep.json()), hidden_paid: 1 } }); });
    let p;
    if (joue("compléter")) { p = await open(o, "/#/voeux", P, L3, "[data-vxadd]"); await pointe("compléter", p, "[data-vxadd]", AJOUT, async () => await liste(p) === 4); }
    if (joue("plan B")) { p = await open(o, "/#/voeux", P, L3, "[data-vxplanb]"); await repos(p); await presse(p.locator("[data-vxplanb]").first()); await pointe("plan B", p, "[data-pbpin]", AJOUT, async () => await liste(p) === 4); }
    if (joue("privé, plan B")) { p = await open(o, "/#/f/5506", P, null, "[data-pbpaid]"); await p.evaluate(() => document.querySelectorAll("#planb details").forEach((d) => { d.open = true; })); await pointe("privé, plan B", p, "[data-pbpaid]", "", () => p.locator("[data-pbpaid]").first().isChecked()); }
    if (joue("privé, Compléter")) { p = await open(o, "/#/profil", P, L3, "#pf"); await payants(p); await p.evaluate(() => { location.hash = "#/voeux"; }); await pointe("privé, Compléter", p, "#vx-paid"); }
    p = await open(o, "/#/profil", P, null, "#pf-ville"); await p.evaluate(() => { store.set("villeDepart", { nom: "Lyon", dep: "69", lat: 45.76, lon: 4.83 }); viewProfil(); }); await pointe("ville retirée", p, "#pf-ville-clear");
    for (const [nom, q, oui] of [["annuler", "#pf-erase", "-no"], ["annuler tout", "#pf-erase-all", "-no"], ["effacer", "#pf-erase", "-yes"], ["tout effacer", "#pf-erase-all", "-yes"]]) {
      if (nom === "tout effacer") p = await open(o, "/#/profil", P, null, "#pf-erase-all");
      await presse(p.locator(q)); await pointe(nom, p, q + oui);
    }
    p = await open(o, "/#/profil", P, null, "#lyc-q"); await p.locator("#pf .pf-fold > summary").last().click(); await presse(p.locator("#lyc-q")); await p.waitForFunction(() => LYC); await p.keyboard.type("lycee ampere", { delay: 20 });
    await p.locator("[data-lyc]").first().waitFor(); await pointe("lycée, la place", p, "[data-lyc]", "", () => p.evaluate(() => !!JSON.parse(localStorage.profile).lycee));
    if (!(await p.locator("#lyc-clear").isVisible())) await p.locator("#pf .pf-fold > summary").last().click(); await pointe("lycée retiré, la place", p, "#lyc-clear");
    p = await open(o, "/#/carte", P, null, "#carte-items [data-pick]"); await p.evaluate(() => { carteUI.map || document.getElementById("carte-voir").click(); }); await p.locator(".carte-pin").first().waitFor(); await p.waitForTimeout(1500);
    await p.evaluate(() => { const l = carteUI.layer.getLayers()[0]; carteUI.map.setView(l.getLatLng(), 16, { animate: false }); });
    await p.waitForFunction(() => carteUI.layer.getLayers().some((x) => !/ formations$/.test(x.options.title))); await p.evaluate(() => { carteUI.layer.getLayers().find((x) => !/ formations$/.test(x.options.title)).fire("click"); }); await pointe("fermer la formation", p, "#carte-sel [data-unpin]");
  };
  const places = () => place(wide), doigts = () => place(tel);
  // a slow answer, a failed one: what the student sees, and what they do meanwhile
  const F = "**/api/formation/6269?*", TOUT = /\/api\/formation\/6269(\?|$)/, etat = (p) => p.evaluate(() => [location.hash, document.getElementById("sess")?.value, document.getElementById("bask")?.textContent, !!document.querySelector(".fhead [data-voeu]") && voeux.has("6269")].join("|"));
  const jusqua = async (p, k, w, n = 14) => { for (let i = 0; i < n; i++) { await p.keyboard.press(k); if (await p.evaluate((w) => document.activeElement.matches(w), w)) return true; } return false; };
  const panne = async () => {
    for (const [n, o, url, id, api] of [["une fiche", wide, "/#/f/6269", "#sess", F], ["une fiche, étroit", etroit, "/#/f/6269", "#sess", F], ["réorientation, étroit", etroit, "/#/reorientation/BUT", "#rdip", "**/api/reorientation?*"]]) {
      const p = await open(o, url, P, null, id); await p.locator(id).focus(); await p.waitForTimeout(400); const s0 = await ici(p), v0 = await p.locator(id).inputValue();
      await p.route(api, (r) => r.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"panne"}' })); await p.keyboard.press("ArrowUp"); await p.locator("#err-retry").waitFor(); await p.waitForTimeout(700);
      const s = await ici(p), r = await p.evaluate(() => { const b = document.getElementById("err-retry").getBoundingClientRect(), h = document.querySelector("#view h1").getBoundingClientRect(); return h.top >= 0 && b.top > h.top && b.bottom <= innerHeight; });
      dit("panne à l'écran, " + n, r && s.y === 0 && s.tag === "H1" && s.vu && /^Page : /.test(s.dit), [r, s]);
      await p.unroute(api); await p.goBack(); await p.locator(id).waitFor(); await pose(p); const s2 = await ici(p), t = await p.locator(id).evaluate((x) => x.getBoundingClientRect().top);
      dit("puis Retour, " + n, await p.locator(id).inputValue() === v0 && s2.h === s0.h && Math.abs(t - s0.top) < 3, [s0, s2, t]);
    }
  };
  const boutons = async () => {
    // « Comparer », « Ajouter à mes vœux » while the other year is read: never the old year under the new address, and the button says what was done
    for (const [n, sel, souris, fin] of [["comparer", "#bask", false, "#/f/6269/2024|2024|Retirer du comparateur|false"], ["ajouter", ".fhead [data-voeu]", false, "#/f/6269/2024|2024|Comparer|true"], ["comparer à la souris", "#bask", true, "#/f/6269/2024|2024|Retirer du comparateur|false"]]) {
      if (!joue("pendant la lecture, " + n)) continue;
      const p = await open(wide, "/#/f/6269", P, null, "#sess"); await lente(p, TOUT, 3000); await p.locator("#sess").focus(); await p.keyboard.press("ArrowUp"); await p.waitForFunction(() => location.hash === "#/f/6269/2024");
      const la = souris || await jusqua(p, "Shift+Tab", sel); if (souris) await p.locator(sel).click(); else await p.keyboard.press("Enter"); await p.waitForTimeout(150); const { top } = await ici(p);
      const mots = await p.locator(sel).textContent(), encore = await p.evaluate((q) => document.activeElement.matches(q) && !!listeVers.part, sel);
      await pose(p); await p.waitForTimeout(3300); const s = await ici(p); dit("pendant la lecture, " + n, la && /^Retirer/.test(mots) && encore && await etat(p) === fin && await p.evaluate((q) => document.activeElement.matches(q), sel) && s.vu && Math.abs(s.top - top) < 5, [la, mots, encore, await etat(p), top, s]);
    }
    // a press that begins while the choice waits, on a server that answers at once (its answer read beforehand): the button is still there when it ends. The page's
    // clock stands still while the button is held (it lets a press last two seconds), and a press that began once the page had left is played again: the speed of the machine is not judged
    if (joue("un bouton tenu")) {
      const p = await suite(async () => {
        const p = await open(wide, "/#/f/6269", P, null, "#sess"), url = await p.evaluate(() => { const l = document.getElementById("sess"); return l.options[l.selectedIndex - 1].value; }), rep = await p.request.get(B + "/api/formation/6269?session=" + url), corps = await rep.body();
        await p.route(F, (r) => (new URL(r.request().url()).searchParams.get("session") === url ? r.fulfill({ contentType: "application/json", body: corps }) : r.continue()));
        await p.locator("#bask").scrollIntoViewIfNeeded(); const r = await p.locator("#bask").boundingBox(); await p.mouse.move(r.x + 9, r.y + 9);
        await p.evaluate(() => { window.touches = [0]; window.addEventListener("pointerdown", () => { const t = Date.now(); window.heure = Date.now; Date.now = () => t; touches.push(listeVers.quitte ? 0 : 1e6); }, { capture: true, once: true }); document.getElementById("sess").focus({ preventScroll: true }); });
        await Promise.all([p.keyboard.press("ArrowUp"), p.mouse.down()]); await p.waitForFunction(() => touches.length > 1); return p;
      }, 1000);
      await p.waitForTimeout(2500); await p.evaluate(() => { Date.now = heure; }); await p.mouse.up(); await p.waitForTimeout(300); await pose(p);
      dit("un bouton tenu", await etat(p) === "#/f/6269/2024|2024|Retirer du comparateur|false", await etat(p));
    }
    // the other way round: « Comparer » first, whose answer comes while the choice waits, or after it
    for (const [n, texte] of [["comparer d'abord", "2024"], ["comparer d'abord, réponse tardive", null]]) {
      if (SEUL && SEUL !== n) continue;
      const p = await open(wide, "/#/f/6269", P, null, "#sess"); let lache; const tient = new Promise((f) => { lache = f; }); let lue = false;
      await p.route("**/api/formation/6269", async (r) => { const rep = await r.fetch(); lue = true; await tient; await r.fulfill({ response: rep }).catch(() => 0); });
      await p.locator("#bask").focus(); await p.keyboard.press("Enter"); for (let k = 0; k < 100 && !lue; k++) await p.waitForTimeout(100); await p.locator("#sess").focus();
      if (texte) await p.keyboard.type(texte, { delay: 30 }); else { await p.keyboard.press("ArrowUp"); await p.waitForFunction(() => location.hash === "#/f/6269/2024"); await pose(p); }
      lache(); await p.waitForTimeout(1800); await pose(p);
      const s = await ici(p); dit(n, await etat(p) === "#/f/6269/2024|2024|Retirer du comparateur|false" && s.id === "sess" && s.dit === "Session : 2024", [await etat(p), s]);
    }
  };
  const deux = async () => {
    // a word typed, the list left, the next one changed before the page has come: both choices
    let p = await open(wide, "/#/specialites", null, null, "#ss"); const type = await p.evaluate(() => { const l = document.getElementById("st"); return l.options[l.selectedIndex + 1].value; }); await lente(p, "**/api/specialites?*", 1500);
    await p.locator("#ss").focus(); await p.keyboard.type("2023", { delay: 60 }); await p.keyboard.press("Tab"); await p.waitForTimeout(150); const vite = (await ici(p)).h.startsWith("#/specialites/2023/"); await p.waitForTimeout(450); await p.keyboard.press("ArrowDown"); await p.waitForTimeout(500); await pose(p);
    let s = await ici(p); dit("deux listes de suite", s.h === `#/specialites/2023/${encodeURIComponent(type)}` && await p.locator("#ss").inputValue() === "2023" && await p.locator("#st").inputValue() === type && s.id === "st", s); dit("la liste quittée ouvre sa page", vite, 0);
  };
  const ailleurs = async () => {
    let p, s;
    // Tab at once, to a control without an id; four Tabs, to a link; Tab to the header stays there; a control in a fold the student had opened
    const actif = (p) => p.evaluate(() => [document.activeElement.textContent.trim(), !!document.activeElement.closest(".fhead-links,.toolbar,header,nav,#entete")]);
    for (const [n, k, ms, mot] of [["Tab aussitôt", 1, 0, /^Partager$/], ["quatre Tab", 4, 1500, /./]]) {
      p = await open(etroit, "/#/f/6269", P, null, "#sess"); if (ms) await lente(p, F, ms); await p.locator("#sess").focus(); await p.keyboard.press("ArrowUp"); await p.waitForTimeout(100); for (let i = 0; i < k; i++) await p.keyboard.press("Tab");
      const [t0] = await actif(p); await p.evaluate(() => { document.activeElement.vieux = true; }); await p.waitForFunction(() => location.hash === "#/f/6269/2024"); await pose(p); const [t1] = await actif(p); s = await ici(p);
      dit(n, mot.test(t0) && t1 === t0 && !(await p.evaluate(() => document.activeElement.vieux)) && s.dans && s.vu && s.h === "#/f/6269/2024" && s.dit === "Session : 2024", [t0, t1, s]);
    }
    // (the last one comes with a late answer: not there yet when the page is drawn, the list takes the focus, on the screen)
    for (const [n, k] of [["dans un pli ouvert", 0], ["un bouton qui n'est plus là", -1]]) {      // its fold open before the choice: the page kept nothing else about it
      p = await open(etroit, "/#/f/6269", P, null, "#sess"); await repos(p); await lente(p, F, 2500);
      await p.evaluate((k) => { const x = [...document.querySelectorAll("#view details:not([open]) :is(button, a[href]):not([id])")].filter((x) => x.parentElement.closest("details").parentElement.checkVisibility() && x.textContent.trim().length > 8).at(k); x.parentElement.closest("details").open = true; x.cible = true; }, k);
      await p.waitForTimeout(300); await p.locator("#sess").focus(); await p.keyboard.press("ArrowUp"); await p.waitForFunction(() => listeVers.part); await p.waitForTimeout(100);
      const pli = await p.evaluate((k) => { const x = [...document.querySelectorAll("#view button, #view a")].find((e) => e.cible); if (k) x.textContent = "parti"; x.vieux = true; x.focus(); return listeVers.part && document.activeElement === x ? x.textContent.trim() : ""; }, k);
      await pose(p); s = await ici(p); dit(n, !!pli && s.vu && s.dit === "Session : 2024" && (k ? s.id === "sess" : await p.evaluate(() => !document.activeElement.vieux && document.activeElement.textContent.trim()) === pli), [pli, s]);
    }
  };
  // what a choice shows until its page is there: the words beside the list, which has not moved; every figure of the page marked as out of date, not the list
  const attente = async () => {
    const vu = (p, id) => p.evaluate((id) => { const x = document.querySelector(id), l = x.closest("label"), v = document.getElementById("view"), w = document.createTreeWalker(v, NodeFilter.SHOW_TEXT), nus = [], r = l.getBoundingClientRect();
      while (w.nextNode()) if (/\d/.test(w.currentNode.data) && !w.currentNode.parentElement.closest("[aria-busy=true], label")) nus.push(w.currentNode.data.trim().slice(0, 40));
      return { v: x.value, mots: /^"Chargement…"/.test(getComputedStyle(l, "::after").content), nus: nus.length, un: nus[0], libre: !x.closest("[aria-busy]"), reste: v.querySelectorAll("[aria-busy], [data-attend]").length, top: x.getBoundingClientRect().top, aire: r.width * r.height }; }, id);
    const bon = (a, b) => a.v !== b.v && !a.mots && !a.reste && b.mots && !b.nus && b.libre && b.reste > 0 && Math.abs(a.top - b.top) < 1;
    for (const [n, o, url, id, k, api] of [["une fiche", wide, "/#/f/6269", "#sess", "ArrowUp", F], ["une fiche, étroit", etroit, "/#/f/6269", "#sess", "ArrowUp", F], ["spécialités, étroit", etroit, "/#/specialites", "#ss", "ArrowUp", "**/api/specialites?*"],
      ["sélectivité", wide, "/#/selectivite/BUT", "#smen", "ArrowDown", "**/api/selectivite?*"], ["réorientation, étroit", etroit, "/#/reorientation/BUT", "#rdip", "ArrowDown", "**/api/reorientation?*"]]) {
      if (!joue("l'attente à l'écran, " + n, "puis plus rien, " + n)) continue;
      const p = await open(o, url, P, null, id); await repos(p); await lente(p, api, 2500); await p.locator(id).focus(); await p.waitForTimeout(200); const a = await vu(p, id); await p.keyboard.press(k); const b = await vu(p, id);
      await p.waitForFunction(() => listeVers.part); await p.waitForTimeout(500); const c = await vu(p, id), lu = await p.evaluate(() => !!listeVers.part); await pose(p); const d = await vu(p, id);
      dit("l'attente à l'écran, " + n, bon(a, b) && lu && bon(a, c) && c.aire > a.aire, [a, b, c]); dit("puis plus rien, " + n, d.v === b.v && !d.mots && !d.reste, d);
    }
    { // « Comparer » first: its answer draws the page again while the choice waits, then the year chosen is read, slowly
      const p = await open(wide, "/#/f/6269", P, null, "#sess"), a = await vu(p, "#sess"); let lache; const tient = new Promise((f) => { lache = f; }); await lente(p, F, 3000);
      await p.route("**/api/formation/6269", async (r) => { const rep = await r.fetch(); await tient; await r.fulfill({ response: rep }).catch(() => 0); });
      await p.locator("#bask").focus(); await p.keyboard.press("Enter"); await p.waitForTimeout(300); await p.locator("#sess").focus(); await p.$eval("#sess", (e) => { e.vieux = true; }); await p.keyboard.type("2024", { delay: 30 }); lache();
      await p.waitForFunction(() => listeVers.part); await p.waitForTimeout(100); const b = await vu(p, "#sess"), neuve = await p.evaluate(() => !document.getElementById("sess").vieux); dit("l'attente sur une page redessinée", neuve && b.mots && !b.nus && b.v === "2024" && a.v !== "2024", [neuve, b]); await pose(p);
    }
  };
  const molette = async () => {
    // the student scrolls while the year is read: the page that comes is where they are, not where the list was
    let p = await open(wide, "/#/f/6269", P, null, "#sess"); await repos(p); await lente(p, F, 2500); await p.locator("#sess").focus(); await p.keyboard.press("ArrowUp"); await p.waitForFunction(() => listeVers.part); await p.mouse.move(640, 400);
    let t0 = (await ici(p)).top; await p.mouse.wheel(0, 700); await p.waitForTimeout(700); let t1 = (await ici(p)).top, lu = await p.evaluate(() => !!listeVers.part); await pose(p); await repos(p); let s = await ici(p);
    dit("la molette pendant la lecture", lu && t0 - t1 > 500 && s.id === "sess" && Math.abs(s.top - t1) < 5 && await p.locator("#sess").inputValue() === "2024", [lu, t0, t1, s]);
    // a click on a button the next page does not hold: the focus goes back to the list, the page is not taken there
    p = await open(wide, "/#/f/6269", P, null, "#sess"); await repos(p); await lente(p, F, 2500); await p.locator("#sess").focus(); await p.keyboard.press("ArrowUp"); await p.waitForFunction(() => listeVers.part);
    await p.evaluate(() => { const b = document.createElement("button"); b.id = "parti"; b.textContent = "parti"; document.getElementById("view").append(b); b.scrollIntoView({ block: "center" }); }); await p.waitForTimeout(200); await p.locator("#parti").click(); await p.waitForTimeout(200);
    const y0 = await p.evaluate(() => scrollY), encore = await p.evaluate(() => !!listeVers.part); await pose(p); await repos(p); s = await ici(p); const fin = await p.evaluate(() => document.documentElement.scrollHeight - innerHeight);
    dit("un clic pendant la lecture", encore && y0 > 1200 && s.id === "sess" && s.y > Math.min(y0, fin) - 400, [encore, y0, fin, s]);
    // 2024 still being read, then 2023 whose page fails: « Retour » leads to 2025, the last year shown
    p = await open(wide, "/#/f/6269", P, null, "#sess"); const v0 = await p.locator("#sess").inputValue(); await p.route(F, async (r) => { if (/session=2023/.test(r.request().url())) return r.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"panne"}' }); await new Promise((f) => setTimeout(f, 4000)); await r.continue().catch(() => 0); });
    await p.locator("#sess").focus(); await p.keyboard.press("ArrowUp"); await p.waitForFunction(() => location.hash === "#/f/6269/2024"); await p.keyboard.press("ArrowUp"); await p.locator("#err-retry").waitFor(); await p.waitForTimeout(300); const h = (await ici(p)).h;
    await p.goBack(); const la = await p.locator("#sess").waitFor({ timeout: LONG }).then(() => true, () => false); await pose(p); s = await ici(p); dit("une lecture, puis une panne, puis Retour", h === "#/f/6269/2023" && la && s.h === "#/f/6269" && v0 !== "2024" && await p.locator("#sess").inputValue() === v0, [h, la, s]);
  };
  const pli = async () => {
    // a fold opened while the year is read, the focus on its own title, then on the page's next control: open on the page that comes
    for (const [n, tab] of [["un pli ouvert pendant la lecture", false], ["puis Tab", true]]) {
      const p = await open(etroit, "/#/f/6269", P, null, "#sess"); await repos(p); await lente(p, F, 3000); await p.locator("#sess").focus(); await p.keyboard.press("ArrowUp"); await p.waitForFunction(() => listeVers.part);
      const T = "Voir l'intitulé officiel", t = p.locator("#view summary", { hasText: T }).first(); await t.focus(); await p.keyboard.press("Enter"); await p.waitForTimeout(200); if (tab) await p.keyboard.press("Tab"); await p.waitForTimeout(200);
      const lu = await p.evaluate(() => !!listeVers.part), avant = await p.evaluate(() => { document.querySelector("#view").firstElementChild.vieux = true; return document.activeElement.tagName; }); await pose(p); const s = await ici(p);
      dit(n, lu && (tab || avant === "SUMMARY" && s.tag === "SUMMARY") && s.vu && await t.evaluate((x) => x.parentElement.open && !document.querySelector("#view").firstElementChild.vieux), [lu, avant, s]);
    }
  };
  // a fold opened while a first year is read, then a second year chosen before it comes: open on the page of the second
  const plis2 = async () => {
    const p = await open(etroit, "/#/f/6269", P, null, "#sess"); await repos(p); await lente(p, F, 4000); await p.locator("#sess").focus(); await p.keyboard.press("ArrowUp"); await p.waitForFunction(() => listeVers.part && location.hash === "#/f/6269/2024");
    const t = p.locator("#view summary", { hasText: "Voir l'intitulé officiel" }).first(); await t.focus(); await p.keyboard.press("Enter"); await p.waitForTimeout(200); const lu = await p.evaluate(() => listeVers.part.href.endsWith("2024"));
    await p.locator("#sess").focus(); await p.keyboard.press("ArrowUp"); await p.waitForFunction(() => listeVers.part && location.hash === "#/f/6269/2023"); await p.evaluate(() => { document.querySelector("#view").firstElementChild.vieux = true; }); await pose(p); const s = await ici(p);
    dit("un pli, puis un second choix", lu && s.id === "sess" && s.vu && await p.locator("#sess").inputValue() === "2023" && await t.evaluate((x) => x.parentElement.open && !document.querySelector("#view").firstElementChild.vieux), [lu, s]);
  };
  const quitte = async () => {
    let p, s;
    // a slow page is said; another page opened meanwhile is the only one, and « Retour » reads the year chosen
    p = await open(wide, "/#/f/6269", P, null, "#sess"); await lente(p, F, 3500); await p.locator("#sess").focus(); await p.keyboard.press("ArrowUp"); dit("l'attente est dite", await p.waitForFunction(() => listeVers.part && document.getElementById("sr-status").textContent === "Chargement…", null, { timeout: 4000 }).then(() => true, () => false), 0);
    await p.evaluate(() => { location.hash = "#/comprendre"; }); await p.waitForTimeout(4000); s = await ici(p); dit("une autre page pendant la lecture", s.h === "#/comprendre" && s.tag === "H1" && !(await p.$("#sess")) && /^Page : Comprendre/.test(s.dit) && s.y === 0, s);
    await p.goBack(); await p.locator("#sess").waitFor(); dit("puis Retour à l'année choisie", (await etat(p)).startsWith("#/f/6269/2024|2024|"), await etat(p));
    // a vœu added, the page left before it is drawn again: the title of the new page is the last thing said
    p = await open(wide, "/#/voeux", P, L3, "[data-vxadd]"); await lente(p, /\/api\/voeux$/, 1500); await p.locator("[data-vxadd]").first().focus(); await p.keyboard.press("Enter"); await p.waitForTimeout(200); await p.evaluate(() => { location.hash = "#/comprendre"; }); await p.waitForTimeout(3000);
    s = await ici(p); dit("un vœu, puis une autre page", await liste(p) === 4 && /^Page : Comprendre/.test(s.dit), s);
  };
  const vide = async () => {
    let p;
    // the box that has nothing left to suggest goes away with its focus
    p = await open(etroit, "/#/profil", P, L3, "#pf"); let rien = false;
    await p.route(/voeux\/completer$/, async (r) => { if (rien) return r.fulfill({ contentType: "application/json", body: '{"needed":false}' }); const rep = await r.fetch(); await r.fulfill({ response: rep, json: { ...(await rep.json()), hidden_paid: 1 } }); });
    await p.evaluate(() => { location.hash = "#/voeux"; }); await p.locator("#vx-paid").waitFor(); await p.waitForTimeout(500); rien = true;
    await geste("plus rien à compléter", p, "#vx-paid", "Space", "#vx-h", null);
  };
  // the box of the private schools ticked, its answer fails: the box is gone, the keyboard is on the heading, or on « Réessayer » where there is none
  const caisses = async () => {
    const casse = async (p, url) => { let rate = false; await p.route(url, async (r) => { if (rate) return r.fulfill({ status: 503, contentType: "application/json", body: '{"detail":"panne"}' }); const rep = await r.fetch(); await r.fulfill({ response: rep, json: { ...(await rep.json()), hidden_paid: 1 } }); }); return () => { rate = true; }; };
    let p = await open(etroit, "/#/profil", P, L3, "#pf"), casser = await casse(p, /voeux\/completer$/); await p.evaluate(() => { location.hash = "#/voeux"; }); await p.locator("#vx-paid").waitFor(); await p.waitForTimeout(500); casser();
    await geste("Compléter, une panne", p, "#vx-paid", "Space", "#vx-h", null); dit("Compléter, son message", /indisponibles/.test(await p.locator("#vx-completer").textContent()), 0);
    p = await open(etroit, "/#/f/5506", P, null, "[data-pbpaid]"); await p.evaluate(() => document.querySelectorAll("#planb details").forEach((d) => { d.open = true; })); casser = await casse(p, /api\/planb/); casser();
    await geste("plan B, une panne", p, "[data-pbpaid]", "Space", "#planb h2", null, "#planb");
    p = await open(wide, "/#/voeux", P, L3, "[data-vxplanb]"); casser = await casse(p, /api\/planb/); await p.locator("[data-vxplanb]").first().focus(); await p.keyboard.press("Enter"); await p.locator(".planb-row [data-pbpaid]").waitFor(); casser();
    await geste("plan B d'un vœu, une panne", p, ".planb-row [data-pbpaid]", "Space", ".planb-row [data-panne]", null);
  };
  // « Mes vœux » drawn again by a gesture: each answer is held, and let go in the order given once the page shows the one before: never the speed of the
  // machine. While the page is short it is moved by one pixel: Chromium 158 puts a shortened page back by itself, 141 (the runner's) does not; moved, both leave it
  // where it was cut. After each answer: scrollY as before the gesture (`veut` empty), or the element `veut` still has the focus, at the same height, on the screen
  const VUES = { voeux: ["#vx-h", "^$"], completer: ["#vx-completer", "^Recherche de"], verifier: ["#vx-verifier", "^Vérification de"], liste: ["#vx-jpo", "^Portes ouvertes de votre liste…"] };      // its card, the words it has before its answer
  const venue = (p, k) => p.waitForFunction(([q, avant]) => { const x = document.querySelector(q); return x ? !new RegExp(avant).test(x.textContent.trim()) : q !== "#vx-h"; }, VUES[k]);
  const image = (p, bouge = 0) => p.evaluate((b) => new Promise((f) => requestAnimationFrame(() => { if (b) window.scrollBy(0, b); requestAnimationFrame(() => requestAnimationFrame(f)); })), bouge);
  const tientLa = async (nom, p, presse, suite, veut = "", entre = null) => {
    const lache = {}, tient = {}, vus = []; for (const k of ["voeux", ...suite]) tient[k] = new Promise((f) => { lache[k] = f; });
    const url = /\/api\/(voeux|voeux\/completer|liste\/verifier|jpo\/liste)(\?|$)/, garde = async (r) => { await tient[r.request().url().match(/(\w+)(\?|$)/)[1]]; await r.continue().catch(() => 0); };
    await p.route(url, garde); const y0 = await p.evaluate(() => scrollY); await presse(); await p.waitForFunction(() => /Lecture de votre liste…/.test(document.getElementById("view").textContent)); await image(p, -1); const court = await p.evaluate(() => scrollY);
    let h = null, bon = true;
    for (const k of ["voeux", ...suite]) {
      lache[k](); await venue(p, k); if (veut && h === null) await est(p, veut); await image(p);
      const s = await ici(p), fin = await p.evaluate(() => document.documentElement.scrollHeight - innerHeight); if (h === null) h = s.top;
      if (entre && k !== "voeux") { const [t, on] = await p.evaluate(() => [marque.getBoundingClientRect().top, window.tab ? document.activeElement === marque : true]); vus.push([k, t, on]); bon = bon && on && Math.abs(t - h) < 2; continue; }
      const la = veut ? await p.evaluate((w) => document.activeElement.matches(w), veut) && s.top > -30 && s.top < 560 && Math.abs(s.top - h) < 2 : ["BODY", "MAIN"].includes(s.tag) && Math.abs(s.y - Math.min(y0, fin)) < 2;
      vus.push([k, Math.round(s.y), fin, s.tag, Math.round(s.top)]); bon = bon && la;
      if (entre && k === "voeux") { await entre(); await image(p); h = await p.evaluate(() => marque.getBoundingClientRect().top); bon = bon && h > 0 && h < 700; }
    }
    await p.unroute(url, garde); dit(nom, bon && (y0 < 600 || court < y0 - 100), [y0, court, vus]);
  };
  // the browser's own hold taken away: Safari has none, and Chromium's hid two faults of the page
  const sansAncre = (p) => p.evaluate(() => { const f = new CSSStyleSheet(); f.replaceSync("html { overflow-anchor: none !important }"); document.adoptedStyleSheets = [f]; });
  const ORDRES = [["completer", "verifier", "liste"], ["verifier", "liste", "completer"], ["liste", "completer", "verifier"]];
  const tenue3 = async (o, n, presse) => {
    const clavier = presse === null, appuie = async (p, l) => { if (clavier) { await p.keyboard.press("Shift"); await l.focus(); await p.waitForTimeout(50); await p.keyboard.press("Enter"); } else await presse(l); };
    let k = 0; const p = await open(o, "/#/voeux", P, L3, "[data-vxadd]"); await sansAncre(p);
    for (const [geste, sel, veut] of [["compléter", "[data-vxadd]", "#vx-completer"], ["plan B", "[data-pbpin]", ".vx-table tr"], ["retirer", ".vx-table tr:nth-child(5) [data-vxdel]", "#vx-h"]]) {
      if (sel === "[data-pbpin]") { await p.locator("[data-vxplanb]").first().waitFor(); await appuie(p, p.locator("[data-vxplanb]").first()); }
      const l = p.locator(sel).first(); await l.waitFor(); await l.scrollIntoViewIfNeeded(); await repos(p);
      await tientLa(`${geste}, réponses tenues${n}`, p, () => appuie(p, l), ORDRES[k++], clavier || geste === "retirer" ? veut : "");      // a vœu removed: the title of the list, mouse or keyboard, as before
      await repos(p);
    }
  };
  const tenueClavier = () => tenue3(wide, " au clavier", null), tenueEtroit = () => tenue3(etroit, " au clavier, étroit", null), tenueSouris = () => tenue3(wide, " à la souris", (l) => l.click()), tenueDoigt = () => tenue3(tel, " au doigt", (l) => l.tap());
  // meanwhile: a second press on the button that is gone (a double click, Enter twice); Tab to the next control, which is held in its turn; the wheel, which ends it all:
  // the line the student has gone to stays there
  const tenueGestes = async () => {
    const page = async (o, sel) => { const p = await open(o, "/#/voeux", P, L3, "[data-vxadd]"), l = p.locator(sel).first(); await l.scrollIntoViewIfNeeded(); await repos(p); return [p, l]; };
    let p, l;
    if (joue("un double clic")) { [p, l] = await page(wide, "[data-vxadd]"); await tientLa("un double clic", p, () => l.dblclick(), ORDRES[1]); dit("un double clic, un vœu", await liste(p) === 4, await liste(p)); }
    if (joue("deux fois du doigt")) { [p, l] = await page(tel, "[data-vxadd]"); const r = await l.boundingBox(); await tientLa("deux fois du doigt", p, async () => { await l.tap(); await p.touchscreen.tap(r.x + 20, r.y + 20); }, ORDRES[1]); }
    if (joue("Entrée deux fois")) { [p, l] = await page(wide, ".vx-table tr:nth-child(3) [data-vxdel]"); await tientLa("Entrée deux fois", p, async () => { await p.keyboard.press("Shift"); await l.focus(); await p.keyboard.press("Enter"); await p.keyboard.press("Enter"); }, ORDRES[1], "#vx-h"); dit("Entrée deux fois, un vœu", await liste(p) === 2, await liste(p)); }
    if (joue("Tab avant la fin")) { [p, l] = await page(etroit, ".vx-table tr:nth-child(3) [data-vxdel]"); await sansAncre(p); await tientLa("Tab avant la fin", p, async () => { await p.keyboard.press("Shift"); await l.focus(); await p.keyboard.press("Enter"); }, ORDRES[1], "#vx-h", async () => { for (let k = 0; k < 4; k++) await p.keyboard.press("Tab"); await p.evaluate(() => { window.tab = true; window.marque = document.activeElement; }); }); }
    if (joue("la molette avant la fin")) { [p, l] = await page(wide, ".vx-table tr:nth-child(3) [data-vxdel]"); await tientLa("la molette avant la fin", p, () => l.click(), ORDRES[1], "#vx-h", async () => { await p.mouse.move(640, 400); await p.mouse.wheel(0, 450); await p.waitForTimeout(500); await p.evaluate(() => { window.marque = [...document.querySelectorAll(".vx-table td a")].find((x) => x.getBoundingClientRect().top > 60); }); }); }
  };
  // four scenes at a time: twenty pages opened together waited for one another
  const jeu = [tenueGestes, tenueClavier, tenueEtroit, tenueSouris, tenueDoigt, voeux, profil, carte, chiffres, bord, listes, vite, panne, boutons, deux, ailleurs, attente, molette, pli, plis2, quitte, vide, caisses, souris, places, doigts].filter((f) => !SCENE || SCENE.split(" ").includes(f.name)), suivante = async () => { for (let f; (f = jeu.shift());) await f().catch((e) => { out[f.name] = false; errs.push(f.name + " " + String(e).slice(0, 300)); }); };
  await Promise.all([1, 2, 3, 4].map(suivante));
  console.log(JSON.stringify({ out, errs }));
  fini = true;
  await b.close();
})();
"""


def navigue(base: str, avant: str = "", apres: str = "", scene: str = "", seul: str = "", limite: int = 300) -> dict:
    r = nodefile.run(["node", "-e", BROWSER, base, avant, apres, scene, str(ROOT / "suptracker/static/app.js"), seul], capture_output=True, text=True, timeout=limite)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


def _scenes(c, scenes: str, n: int):
    with Serveur() as base:
        d = navigue(base, scene=scenes, limite=600)
    bad = [k for k, v in d["out"].items() if not v]
    if len(d["out"]) != n:
        bad.append(f"{len(d['out'])} results of {n}")
    return not bad and not d["errs"], (bad + d["errs"][:3]) or f"{n} results"


@check("FL2 browser, gestures: the focus stays where the student is, the next Tab goes on from there, the change is said")
def fl2(c):
    return _scenes(c, "voeux profil carte chiffres bord tenueClavier tenueEtroit", 47) if c.browser else (True, "skipped (run with --browser)")


@check("FL3 browser, lists: the same list at the same height, one entry of the history, the choice said; « Retour » still works")
def fl3(c):
    return _scenes(c, "listes vite", 23) if c.browser else (True, "skipped (run with --browser)")


@check("FL4 browser, mouse and finger: a list opens its page as before; the focus and scrollY are the same before a gesture and once the page has settled")
def fl4(c):
    return _scenes(c, "souris places doigts tenueSouris tenueDoigt", 60) if c.browser else (True, "skipped (run with --browser)")


# the fault of a first version, word for word: the focus given without a scroll (the page jumped once it had filled)
SAUT = ('auClavier(...sels, "#vx-h", "h1"), listeDit(avant, true, voeux.get().length, "votre liste de vœux"));',
        '[...sels, "#vx-h", "h1"], listeDit(avant, true, voeux.get().length, "votre liste de vœux"), !!gardeFocus.clavier);')
# the end of `tientPlace`: what lets go of the place, a press or a scroll of the student
TIENT = '''    fini();
  };
  for (const ev of appuis) window.addEventListener(ev, appui, { passive: true });
  racine.style.overflowAnchor = "none";
  tenue = gardeFocus.place = { fini, vise, suit, posee: () => Math.abs(window.scrollY - y) < 2, defile: () => { if (!tab && racine.scrollHeight === long && Math.abs(window.scrollY - pose) > 2) fini(); } };'''
# what only a browser sees: (name, anchor, replacement, scene, result that must fail)
VIVANTS = (
    ("a vœu added in silence", 'listeDit(avant, true, voeux.get().length, "votre liste de vœux"));\n  return true;', '"");\n  return true;', "voeux", "(a) compléter"),
    ("the student sent to the head of the page", 'auClavier(...sels, "#vx-h", "h1")', 'auClavier("h1")', "voeux", "(a) compléter"),
    ("the button of the plan B under a second Enter", 'return b && b.closest("tr"); }]', "return b; }]", "voeux", "(b) plan B"),
    ("a row cut by the top of the screen", 'r.height > window.innerHeight ? "start" : "center"', '"center"', "voeux", "(b) plan B"),
    ("the box of the private schools lost", '() => box.querySelector("[data-pbpaid]"), ', "", "voeux", "privé, téléphone"),
    ("the lycée's field forgotten", 'retourA("#lyc-q");                                        // the field', "// the field", "profil", "(c) lycée"),
    ("the fold closed on the box", "if (pli >= 0 && plis()[pli]) plis()[pli].open = true;", "", "profil", "(d) boursier"),
    ("« Annuler » leaves nobody", 'draw(); retourA("#pf-erase"); }', "draw(); }", "profil", "(e) annuler"),
    ("a pin pressed, no focus", "  if (la) focusLa(la);\n", "", "carte", "(f) formation"),
    ("a pin pressed in silence", "  dire(title);\n}", "}", "carte", "(f) dite"),
    ("the group's focus on an empty card", 'formation ? "carte-sel" : "carte-osm"', '"carte-sel"', "carte", "(f) groupe"),
    ("the card of the map drawn again under the keyboard", "    if (la) la.focus({ preventScroll: true });\n    bindCarte();", "    bindCarte();", "chiffres", "chiffres tardifs, fermer"),
    ("an « i » closed that opens again by itself", 'if (la && ferme) la.classList.add("tip-off");', "", "chiffres", "chiffres tardifs, la bulle"),
    ("only « Fermer » found again on the card", "const cle = on && cleDe(on), pareils", "const cle = on && on.matches('[data-unpin]') && cleDe(on), pareils", "chiffres", "chiffres tardifs, la fiche complète"),
    ("the pin lost when the map comes to it", "(vu ? m.getElement() : map.getContainer()).focus({ preventScroll: true });", "", "bord", "Tab jusqu'à un point du bord"),
    ("the map and its pins call each other without an end", "      map.panInside = () => map; ", "      ", "bord", "la carte et ses points"),
    ("one entry per arrow", 'history.replaceState({ ...etat, ...place() }', 'history.pushState({ ...etat, ...place() }', "listes", "session d'une formation"),
    ("the choice not said", "() => sel], p.dit, cle", '() => sel], "", cle', "listes", "type, réorientation"),
    ("the list not held in place", "dixieme(x.getBoundingClientRect().top), pliDe(x)", "0, pliDe(x)", "listes", "session, étroit"),
    ("the page thrown back to its top", "y: Math.round(window.scrollY), r: [...[...(x", "y: null, r: [...[...(x", "listes", "session, étroit"),
    ("the title takes the focus", "  if (listeArrive()) return;  ", "  listeArrive();  ", "listes", "type des spécialités"),
    ("the address of a page with its own name", '"", `/${adresse}`);', '"", adresse);', "listes", "session, page au nom propre"),
    ("the tab forgotten", "history.replaceState({ ...etat, ...place()", "history.replaceState({ ...place()", "listes", "l'onglet gardé"),
    ("a page per arrow of a key held", "arme(LISTE_PAUSE);", "arme(0);", "vite", "touche tenue"),
    ("a new list at each letter", "? 50 : listeVers.lettre + PF_TYPING - Date.now();", "? 50 : 0;", "vite", "un mot"),
    ("an older answer wins", "if (listeVers.part) { routeSeq++; delete $view.dataset.rendered; }", "", "vite", "un autre choix pendant la lecture"),
    ("Tab taken back", "listeVers.part.ou = marqueDe(e.target);", "", "vite", "Tab pendant la lecture"),
    ("a list that outlives its page", "if (location.href !== ici || !l) return;", "if (!l) return;", "vite", "une autre page pendant l'attente"),
    ("the page wiped while the year loads", "!refresh && !listeVers.part && !", "!refresh && !", "vite", "la fiche reste pendant la lecture"),
    ("« Retour » leaves the lists after a failure", '  history.replaceState(p.avant[0], "", p.avant[1]);\n  history.pushState(null, "", p.href);\n', "", "vite", "une panne, puis Retour"),
    ("the mouse treated as a keyboard", "if (!gardeFocus.clavier) { location.hash = adresse; return; }", "", "souris", "liste à la souris"),
    # the vœu that took the focus while the page was still filling: the page jumped; its place is held now, the focus still moves
    ("the focus moves under the mouse", *SAUT, "places", "compléter à la souris, sans focus"),
    ("the focus moves under the finger", *SAUT, "doigts", "compléter au doigt, sans focus"),
    # « Mes vœux » drawn again: the short page, then the cards one by one
    ("the student left where the short page cut them", "  tientPlace(y);\n", "", "tenueSouris", "compléter, réponses tenues à la souris"),
    ("the same under a finger", "  tientPlace(y);\n", "", "tenueDoigt", "compléter, réponses tenues au doigt"),
    ("a vœu removed, the title pushed off the screen by a late card", 'tientPlace(window.scrollY); voeuAction(el.dataset.vxdel, viewVoeux, ["#vx-h", "h1"]); }; });\n  bindShare(ids, store.get("profile", null) ? prof : null);             // sprint 22: never a default profile (review)\n  bindTransfer();                                                       // PR 17: the same person, on another device\n  $view.querySelectorAll("[data-vxplanb]")',
     'voeuAction(el.dataset.vxdel, viewVoeux, ["#vx-h", "h1"]); }; });\n  $view.querySelectorAll("[data-vxplanb]")', "tenueClavier", "retirer, réponses tenues au clavier"),
    ("the row of the plan B pushed off the screen by a late card", "    if (gardeFocus.place) gardeFocus.place.suit(to); ", "", "tenueClavier", "plan B, réponses tenues au clavier"),
    ("the row looked for before the student is back at their place", "    if (gardeFocus.place) gardeFocus.place.vise(); ", "", "tenueClavier tenueEtroit",
     "|".join(f"{g}, réponses tenues au clavier{l}" for g in ("compléter", "plan B") for l in ("", ", étroit"))),      # which gesture, and which width, shows it depends on the length of the page
    ("a double click that loses the place", "    if (e.key ? /^(Enter|Shift|Control|Alt|Meta)$/.test(e.key) && vide : vide) return;\n", "", "tenueGestes", "un double clic"),
    ("the control reached with Tab pushed off by a late card", '    if (e.key === "Tab") { ', "    if (0) { ", "tenueGestes", "Tab avant la fin"),
    ("a place held against the student who scrolls", TIENT, TIENT.replace("    fini();\n", "", 1).replace("fini(); } };", "0; } };"), "tenueGestes", "la molette avant la fin"),
    ("a plan B that takes the focus of the finger", "gardeFocus.clavier ? sels : []", "sels", "doigts", "plan B au doigt, sans focus"),
    ("a box that takes the focus of the mouse", 'auClavier(() => box.querySelector("[data-pbpaid]"), ', '((...x) => x)(() => box.querySelector("[data-pbpaid]"), ', "places", "privé, plan B à la souris, sans focus"),
    ("the box of « Compléter » that takes the focus of the finger", 'auClavier("#vx-paid")', '["#vx-paid"]', "doigts", "privé, Compléter au doigt, sans focus"),
    ("the letters of the phone open", "gardeFocus(null, auClavier(sel)); ", "gardeFocus(null, [sel]); ", "souris", "lycée au doigt"),
    ("the title that takes the focus of the finger that erases", "gardeFocus(null, auClavier(sel)); ", "gardeFocus(null, [sel]); ", "doigts", "effacer au doigt, sans focus"),
    # a slow or a failed answer
    ("the old figures under the new year, nothing said", "  listeAttend(sel);\n  if (listeVers.part)", "  if (listeVers.part)", "attente", "l'attente à l'écran, une fiche"),
    ("the old figures not marked", 'f.setAttribute("aria-busy", "true")', "0", "attente", "l'attente à l'écran, réorientation, étroit"),
    ("the list marked with them", "if (f !== x && f.tagName", "if (f.tagName", "attente", "l'attente à l'écran, spécialités, étroit"),
    ("the wait forgotten by a page drawn again", "  listeAttend(sel);                                  // a page", "  // a page", "attente", "l'attente sur une page redessinée"),
    ("the student who scrolls thrown back", 'document.addEventListener("scroll", () => { if (listeVers.part) listeVers.part.suit(); }, { passive: true });', "", "molette", "la molette pendant la lecture"),
    ("the page taken to the list under the mouse", "cle !== sel.id && gardeFocus.clavier", "cle !== sel.id", "molette", "un clic pendant la lecture"),
    ("« Retour » to a year never shown", "avant = listeVers.part ? listeVers.part.avant : [history.state, location.href]", "avant = [history.state, location.href]", "molette", "une lecture, puis une panne, puis Retour"),
    ("a fold opened meanwhile closed again", "listeVers.part.plis.add(e.target); ", "", "pli", "un pli ouvert pendant la lecture"),
    ("a fold forgotten by a second choice", "listeVers.part ? listeVers.part.plis : new Set()", "new Set()", "plis2", "un pli, puis un second choix"),
    ("the message of a failure above the screen", "listeVers.part = routeBackTo = routeBackI = null;", "listeVers.part = null;", "panne", "panne à l'écran, une fiche, étroit"),
    ("the old year drawn over the new one", "(listeVers.part ? enRoute() : refreshFiche())", "refreshFiche()", "boutons", "pendant la lecture, comparer"),
    ("a button that does not say what it did", '    document.getElementById("bask").textContent = basket', "    void basket", "boutons", "pendant la lecture, comparer"),
    ("the student sent back to where the list was", "[...(x !== sel && x !== $view && $view.contains(x) ? [x] : []), l]", "[l]", "boutons", "pendant la lecture, comparer"),
    ("the focus taken from the list by an older answer", "const el = seq === routeSeq && $view", "const el = $view", "boutons", "comparer d'abord, réponse tardive"),
    ("the focus taken from the list drawn again", 'listeVers.quitte ? "#sess" : sel', "sel", "boutons", "comparer d'abord"),
    ("a choice lost with the list drawn again", "sel.isConnected ? sel : document.getElementById(sel.id);\n    const reste", "sel.isConnected ? sel : null;\n    const reste", "boutons", "comparer d'abord"),
    ("the click that finds no button", "Date.now() - listeVers.presse < 2000 ? 50 : ", "", "boutons", "un bouton tenu"),
    ("the first of two choices lost", "listeVers(l, `#/specialites/${ss.value}/", "listeVers(l, `#/specialites/${l === ss ? ss.value : d.session}/", "deux", "deux listes de suite"),
    ("a list left that still waits", "if (listeVers.quitte) listeVers.quitte(e.target);", "", "deux", "la liste quittée ouvre sa page"),
    ("only what has an id is found again", "const cleDe = (x) => x.id || JSON", 'const cleDe = (x) => x.id || Math.random() + JSON', "ailleurs", "Tab aussitôt"),
    ("the fold closed on the control", "dixieme(x.getBoundingClientRect().top), pliDe(x) ? 1 : 0]", "dixieme(x.getBoundingClientRect().top), 0]", "ailleurs", "dans un pli ouvert"),
    ("the list takes the focus off the screen", "p.dit, cle !== sel.id && gardeFocus.clavier)", "p.dit, false)", "ailleurs", "un bouton qui n'est plus là"),
    ("a slow answer waited for in silence", 'dire("Chargement…"); }, 1000)', "0; }, 1000)", "quitte", "l'attente est dite"),
    ("a choice that outlives its page", "if (listeVers.part && listeVers.part.href !== location.href) listeVers.part = null;", "", "quitte", "une autre page pendant la lecture"),
    ("a vœu said over the title of another page", "viewVoeux().then(() => seq === routeSeq || new Promise(() => {}))", "viewVoeux()", "quitte", "un vœu, puis une autre page"),
    ("the focus gone with « Compléter ma liste »", 'if (la) gardeFocus(null, auClavier("#vx-h")); return; }', "return; }", "vide", "plus rien à compléter"),
    ("the focus gone with a « Compléter » that fails", 'if (la) gardeFocus(null, auClavier("#vx-h"));                       // the box', "// the box", "caisses", "Compléter, une panne"),
    ("the focus gone with a plan B that fails", ', () => box.querySelector("h2, h3, [data-panne]")', "", "caisses", "plan B, une panne"),
    ("the focus gone with the plan B of a vœu that fails", '"h2, h3, [data-panne]"', '"h2, h3"', "caisses", "plan B d'un vœu, une panne"),
    ("the fold stays open under a finger", "pli = gardeFocus.clavier ? plis()", "pli = true ? plis()", "souris", "boursier au doigt"),
)


@check("FL5 browser, a slow or a failed answer: the message on the screen, « Chargement… » beside the list, never the old year under the new address, no choice lost, the control the student went to")
def fl5(c):
    return _scenes(c, "panne boutons deux ailleurs attente molette pli plis2 quitte vide caisses tenueGestes", 51) if c.browser else (True, "skipped (run with --browser)")


@check("FL6 mutants: every seeded bug is caught, in the browser for what only it sees")
def fl6(c):
    vrai, survivent = c.js, []
    fils = [(k, v, v.replace("listeVers(e.target, ", "(location.hash = ").replace("listeVers(sel, ", "(location.hash = ").replace("goTo(e.target, ", "goTo(").replace("gardeFocus(", "(")
             .replace("listeVers(l, ", "(location.hash = ").replace("\n  listePerdue();  ", "\n").replace("(listeVers.part ? enRoute() : refreshFiche())", "refreshFiche()").replace("vxAjoute(", "voeux.add(").replace("retourA(", "void (").replace("focusLa(la)", "0").replace("tientPlace(", "void (")
             .replace('auClavier(() => box.querySelector("[data-pbpaid]"), () => box.querySelector("h2, h3, [data-panne]"))', "[]").replace('auClavier(...sels, "#vx-h", "h1")', "[]")) for k, v in FILS.items()]
    fils += [("a list that opens a page by itself", '"sess").onchange', '"autre").onchange = (e) => { location.hash = e.target.value; };\n  document.getElementById("sess").onchange'),
             ("a bare redraw of Mes vœux", "  ajouts(box());\n", "  ajouts(box());\n  box().onclick = () => viewVoeux();\n")]
    for nom, a, z in fils:
        if vrai.count(a) != 1 or a == z:
            survivent.append(f"{nom} (anchor {vrai.count(a)})")
            continue
        c.js = vrai.replace(a, z)
        if fl1(c)[0]:
            survivent.append(nom)
    c.js = vrai
    mots, c.css = c.css, c.css.replace('label[data-attend]::after { content: "Chargement…"', 'label[data-attend]::after { content: "Patientez…"')
    fils.append(("the words of the wait", mots, c.css))
    if c.css == mots or fl1(c)[0]:
        survivent.append("the words of the wait")
    c.css = mots
    survivent += [f"{v[0]} (anchor {vrai.count(v[1])})" for v in VIVANTS if vrai.count(v[1]) != 1]
    n = len(fils)
    if c.browser:
        with Serveur() as base, ThreadPoolExecutor(3) as ex:
            for (nom, _a, _z, _s, attendu), d in zip(VIVANTS, ex.map(lambda m: navigue(base, *m[1:]), VIVANTS)):
                if not any(d["out"].get(a) is False for a in attendu.split("|")) or "anchor" in d["errs"]:
                    survivent.append(f"{nom} ({attendu}: {[d['out'].get(a, 'absent') for a in attendu.split('|')]} {d['errs'][:2]})")
        n += len(VIVANTS)
    return not survivent, f"{n - len(survivent)}/{n} caught; missed {survivent}{'' if c.browser else '; the ' + str(len(VIVANTS)) + ' of the browser skipped: anchors only'}"


def run(browser: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(browser), []
    for name, fn in CHECKS:
        if checks and name.split()[0] not in checks:
            continue
        try:
            ok, info = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, info = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(info)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--only", default="", help="FL2,FL3...")
    a = ap.parse_args()
    res = run(a.browser, set(a.only.split(",")) if a.only else None)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"][:3000])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
