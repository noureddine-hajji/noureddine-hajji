"""Red team of two technical fixes (audit 12, lot 3, 28 December 2026): the keyboard focus after a redraw, the long help texts on a phone.

    python scripts/redteam_focus_page.py [--browser]

FP1 wiring: each of the seventeen controls that redraw « Où je me situe », « Je me réoriente » or the shared-computer card says where the focus goes
FP2 the panel of a long help text: its rules in the script and the style sheet (threshold, text escaped, closed by a new page)
FP3 browser: with real key presses the focus is never on the page's body, on the element named here and on the screen; the longest text of
    a small phone starts in sight, scrolls under a finger and with the arrows to its last line, and « Fermer », a tap elsewhere, Escape, a new
    page and a turned phone close it. A key pressed twice never undoes, erases or opens anything (review of 28 December 2026)
FP4 mutants: the wiring in memory, the behaviour in the browser (--browser)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402

CHECKS: list = []
# the control, then the redraw that must follow it (written from the pages, not from a pattern)
REDRAWS = {
    "gate": 'gardeFocus(viewParcours(), [`[data-gate="${el.dataset.gate}"]`, "h1"])',
    "type": 'gardeFocus(null, ["#stage3 h2"], "", false)',
    "allf, allpos": 'gardeFocus(viewParcours(), [`${table} ${b.dataset.ligne}`, titre])',      # one line for the two lists since their three steps on a phone (29 December)
    "oh": 'gardeFocus(viewParcours(), ["#oh", "#stage3 h2"])',
    "racad": 'gardeFocus(draw("gardees"), ["#racad"])',
    "rhome": 'gardeFocus(draw(), ["#rhome", "#racad"])',
    "raut": 'gardeFocus(draw(), ["#raut"])',
    "rpaid": 'gardeFocus(draw(), [la, "#rliste"])',
    "rmore": 'gardeFocus(draw(), [`table.stack tr:nth-child(${n + 2})`, "#rliste"])',
    "reo-me": 'gardeFocus(draw(), ["#reo-etat", "h1"])',
    "reo-back": 'gardeFocus(viewParcours().catch((e) => { if ($view.dataset.rendered === "parcours:loading") showError(e, "parcours"); }), ["h1"])',
    "partage": 'gardeFocus(redraw(), [...sels, "#pf-partage-card h2"])',                                       # five controls of the card
    "partage-case": 'partageSet(el.checked, true); all("#pf-partage", "#pf-avant h2")',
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


@check("FP1 wiring: every control that redraws the page says where the focus goes")
def fp1(c):
    bad = [k for k, v in REDRAWS.items() if c.js.count(v) != 1]
    page = c.js[c.js.index("  $view.querySelectorAll(\"[data-gate]\")"):c.js.index("// Mes vœux outside terminale: the estimated access")]
    # « Ma ville », the profile's buttons and the national table are other pages, with their own steps
    bare = r"(?:data-gate|data-type|lierPas|\boh\b|racad|rhome|raut|rpaid|rmore|reo-me)[^\n]*=> \{[^\n]*[;{] (?:viewParcours|draw)\(\); \}"
    bad += [("a bare redraw", m.group(0)[:80]) for m in re.finditer(bare, page)]
    if 'id="rliste"' not in c.js:
        bad.append("the list's heading has no name to go to")
    carte = c.js[c.js.index("function bindPartage("):c.js.index("// ---- comparator basket")]
    if (carte.count("all();"), carte.count('all("h1");'), carte.count('all("#pf-fin-fait");')) != (0, 3, 1):      # reprendre, effacer, quitter; tout effacer
        bad.append("a button of the shared-computer card names another control")
    return not bad, bad or f"{len(REDRAWS)} redraws"


@check("FP2 the long help text: a phone only, from 600 characters, escaped, closed by a new page, scrolled inside")
def fp2(c):
    js = c.js[c.js.index("const TIP_LONG = 600;"):c.js.index("// a tooltip can be dismissed with Escape")]
    bad = [w for w in ("!narrow() ||", ".length <= TIP_LONG", "${esc(tip.dataset.tip)}", ">Fermer</button>", "el.firstChild.focus(",
                       '["pointerdown", "focusin"]') if js.count(w) != 1]
    if "async function route() {\n  tipPanneau(null);" not in c.js:                     # every way to a new page, « Retour » included
        bad.append("a new page leaves the panel")
    phone = c.css[c.css.index("on a phone a tooltip is a band above the tab bar"):][:2200]
    bad += [w for w in (".tip.tip-ouvert::after { display: none; }", ".tip-texte { overflow-y: auto;", "max-height: 65dvh;", "min-height: 44px;") if w not in phone]
    return not bad, bad


BROWSER = r"""
const { chromium } = require("playwright");
(async () => {
  // the seeded script is read from the disk: asked again through the server, a kept-alive connection closed at that moment stopped the check (CI, 28 and 29 December)
  const [B, a, z, APP] = [process.argv[1], process.argv[2], process.argv[3], process.argv[5]];
  const b = await chromium.launch(), out = {}, errs = [];
  // a page that reloads while the browser closes leaves a request without an answer: only then it is no failure (CI, 28 December: FP4 stopped on it)
  let fini = false; process.on("unhandledRejection", (e) => { if (fini) return; console.error(e); process.exit(1); });
  const open = async (opts, url, prof) => {
    const c = await b.newContext(opts), p = await c.newPage();
    p.on("pageerror", (e) => errs.push(String(e)));
    if (a) await p.route("**/app.js*", async (r) => { const s = require("fs").readFileSync(APP, "utf8"); if (!s.includes(a)) errs.push("anchor"); await r.fulfill({ contentType: "text/javascript", body: s.replace(a, () => z) }); });
    await c.addInitScript((x) => { if (x && !sessionStorage.vu) { sessionStorage.vu = "1"; localStorage.setItem("profile", JSON.stringify(x)); } }, prof);
    await p.goto(B + url, { waitUntil: "networkidle" });
    return [c, p];
  };
  const P = { serie: "bg", spe1: "MATHS", spe2: "PC", mention: "ab", academie: "Lyon", statut: "terminale" }, wide = { viewport: { width: 1280, height: 800 } };
  // saut: how far the page may move, less than a screen (null: it is meant to). A redraw that throws the student to the end of a longer list keeps the focus too
  const press = async (p, sel, k, wants, saut = 700, nom = sel) => {
    const n = 0;
    const l = p.locator(sel).nth(n);
    await l.waitFor({ timeout: 15000 });
    await l.focus(); await p.waitForTimeout(100);
    const y = await p.evaluate(() => { document.activeElement.avant = true; return scrollY; });
    if (k === "ArrowDown") await l.selectOption({ index: 5 }); else await p.keyboard.press(k);
    const ok = await p.waitForFunction((w) => { const x = document.activeElement, r = x.getBoundingClientRect(); return (!x.avant || x.id === "racad") && x !== document.body && x.matches(w) && r.bottom > 0 && r.top < innerHeight; }, wants, { timeout: 8000 }).then(() => true, () => false);
    await p.waitForTimeout(300);
    const y2 = await p.evaluate(() => scrollY), la = await p.evaluate((w) => document.activeElement.matches(w), wants);
    out[nom] = ok && la && (saut === null || Math.abs(y2 - y) <= saut);
    if (!out[nom]) errs.push([nom, ok, la, y, y2].join(" "));
  };
  const parcours = async () => {
    const [, p] = await open(wide, "/#/parcours", P);
    await press(p, "[data-gate]", "Space", "[data-gate]");
    await press(p, "#allf", "Enter", "#view table.stack tr:nth-child(17)");
    await press(p, "#allf", "Enter", "#view table.stack tr:nth-child(16)", null, "#allf reduit");
    await press(p, '[data-type="licence sciences juridiques"]', "Enter", "#stage3 h2", null);
    await press(p, "#allpos", "Enter", "#stage3 table.stack tr:nth-child(22)");
    await press(p, "#allpos", "Enter", "#stage3 table.stack tr:nth-child(21)", null, "#allpos reduit");
    await press(p, "#oh", "Space", "#oh");
  };
  const reo = async () => {
    const [, p] = await open(wide, "/#/reorientation", null);
    await press(p, "#rmore", "Enter", "table.stack tr");
    await press(p, "#rpaid", "Enter", "table.stack tr:not(.stack-head)");
    await press(p, "#racad", "ArrowDown", "#racad");
    await press(p, "#rhome", "Space", "#rhome");
    await press(p, "#raut", "Space", "#raut");
    await press(p, "#reo-me", "Enter", "#reo-etat");
    const d = async (sel, k, ok) => {                                     // a key pressed twice, as a hand that trembles does
      const [, q] = await open(wide, sel.startsWith("#pf") ? "/#/profil" : "/#/reorientation", sel.startsWith("#pf") ? P : null);
      if (sel === "#pf-partage-erase") { await q.locator("#pf-partage").check(); await q.locator("#pf-avant-mine").click(); await q.locator(sel).waitFor({ timeout: 5000 }); }
      await q.locator(sel).focus(); await q.keyboard.press(k); await q.waitForTimeout(150); await q.keyboard.press(k); await q.waitForTimeout(700);
      out["2x" + sel] = await q.evaluate(ok);
    };
    await d("#reo-me", "Enter", () => location.hash === "#/reorientation" && JSON.parse(localStorage.profile || "{}").statut === "reorientation");
    await d("#rmore", "Enter", () => location.hash === "#/reorientation");
    await d("#pf-partage-erase", "Space", () => document.getElementById("pf-partage").checked && localStorage.ordiPartage != null);
    for (const mot of ["Paris", "Versailles", "Toulouse"]) {                 // one word, one choice: never the académie of its last letter
      const [, q] = await open(wide, "/#/reorientation", P); await q.locator("#racad").focus();
      await q.$eval("#racad", (e) => { e.dataset.meme = "1"; });                 // the same list to the last letter, whatever the speed of the machine
      await q.keyboard.type(mot, { delay: 120 }); await q.waitForTimeout(300);
      out["mot " + mot] = await q.evaluate((m) => JSON.parse(localStorage.profile).academie === m && document.activeElement.dataset.meme === "1" && document.activeElement.value === m
        && !!document.getElementById("rhome") && document.querySelectorAll("#racad").length === 1 && document.querySelectorAll("#rliste").length === 1, mot);
    }
    // a phone: the paid schools shown, the row that stands where the button was (another one was more than a screen away)
    const [, t] = await open({ viewport: { width: 360, height: 640 } }, "/#/reorientation/Licence", { ...P, academie: "Lille" });
    await t.locator("#rmore").click(); await t.waitForTimeout(300); await press(t, "#rpaid", "Enter", "table.stack tr:not(.stack-head)", 200, "payantes au doigt");
    // the fold read, then the académie chosen, in a browser that does not hold the page by itself (Safari)
    await t.addStyleTag({ content: "*{overflow-anchor:none!important}" }); await t.locator(".reo-adultes summary").click();
    const [h0, h1] = [await t.$eval("#racad", (e) => { e.focus(); return e.getBoundingClientRect().top; }), await t.locator("#racad").selectOption("Paris").then(() => t.waitForTimeout(300)).then(() => t.$eval("#racad", (e) => e.getBoundingClientRect().top))];
    out.repli = Math.abs(h1 - h0) < 60 && await t.$eval(".reo-adultes", (e) => e.open);
    const [, r] = await open(wide, "/#/parcours", { statut: "reorientation" });
    await press(r, "#reo-back", "Enter", "h1");
  };
  const lent = async () => {                                              // a slow answer: the student scrolled meanwhile
    const [c, p] = await open({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }, "/#/parcours", P);
    await p.route("**/api/journey/**", async (r) => { await new Promise((f) => setTimeout(f, 1200)); await r.continue(); });
    const cdp = await c.newCDPSession(p); await cdp.send("Network.setCacheDisabled", { cacheDisabled: true });
    await p.locator("[data-gate]").first().tap();
    const t = (type, y) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x: 195, y }] });
    for (let k = 0; k < 3; k++) { await t("touchStart", 700); for (let i = 1; i <= 6; i++) await t("touchMove", 700 - 100 * i); await t("touchEnd"); }
    await p.waitForTimeout(500); const y = await p.evaluate(() => scrollY); await p.waitForTimeout(3500);
    out.lent = y > 800 && await p.evaluate(() => scrollY) > y - 200;       // rows added above move it down, never back up
    if (!out.lent) errs.push("lent " + y + " " + await p.evaluate(() => scrollY));
    const [d, q] = await open(wide, "/#/parcours", P);                    // the same with the keyboard
    // the answer leaves once the page has moved, not after a set time: a loaded machine may take more than 700 ms to scroll (CI, 28 December)
    let part; const bouge = new Promise((f) => { part = f; }); await q.route("**/api/journey/**", async (r) => { await bouge; await r.continue(); });
    await (await d.newCDPSession(q)).send("Network.setCacheDisabled", { cacheDisabled: true });
    await q.locator("[data-gate]").first().focus(); await q.keyboard.press("Space"); await q.keyboard.press("PageDown"); await q.keyboard.press("PageDown");
    await q.waitForFunction(() => scrollY > 500, null, { timeout: 10000 }).catch(() => 0); await q.waitForTimeout(700);
    const v = await q.evaluate(() => scrollY); part(); await q.waitForTimeout(3300);
    const fin = await q.evaluate(() => scrollY); out["lent clavier"] = v > 500 && fin > v - 200;
    if (!out["lent clavier"]) errs.push("lent clavier " + v + " " + fin);
    // « Je me réoriente »: the académie chosen while the discipline, then the type, is on its way: lists and results agree
    const [, s] = await open(wide, "/#/reorientation/Licence", P), dit = () => s.evaluate(() => [document.getElementById("rliste").textContent, document.getElementById("rdip").value, document.getElementById("rmen").value, document.getElementById("racad").value, JSON.parse(localStorage.profile).academie].join("|"));
    await s.route("**/api/reorientation*", async (r) => { await new Promise((f) => setTimeout(f, 1500)); await r.continue(); });
    for (const [nom, sel, v, aca] of [["lent discipline", "#rmen", "Droit", "Paris"], ["lent type", "#rdip", "BUT", "Lille"]]) {
      await s.locator(sel).selectOption(v); await s.waitForTimeout(300); await s.locator("#racad").selectOption(aca); await s.waitForTimeout(3200);
      const x = await dit(); out[nom] = x === (nom === "lent type" ? `Formations BUT|BUT||Lille|Lille` : `Formations Licence · Droit|Licence|Droit|Paris|Paris`);
      if (!out[nom]) errs.push(nom + " " + x);
    }
    // a vœu and a box during the wait: the button says what was done, the box is still ticked on the list that comes
    await s.locator("#rdip").selectOption("Licence"); await s.waitForTimeout(200); const w = s.locator("[data-voeu]").first();
    await w.click(); await s.waitForTimeout(150); const mots = await w.textContent(); await s.locator("#raut").check(); await s.waitForTimeout(3000);
    out["lent voeu"] = mots === "Retirer de mes vœux" && await s.evaluate(() => JSON.parse(localStorage.voeux || "[]").length === 1);
    out["lent case"] = await s.evaluate(() => document.getElementById("raut").checked && document.getElementById("rliste").textContent === "Formations Licence");
    // « Je suis en terminale » when the network fails: said, with « Réessayer », never a dead page; the académie waits for the next page
    const [, x] = await open(wide, "/#/parcours", { ...P, statut: "reorientation" }); await x.locator("#reo-back").waitFor();
    await x.route("**/api/journey/**", async (r) => { await new Promise((f) => setTimeout(f, 500)); await r.abort(); });
    await x.locator("#reo-back").click(); const ferme = await x.evaluate(() => document.getElementById("racad").disabled); await x.waitForTimeout(1500);
    out["panne"] = ferme && !!(await x.$("#err-retry")) && await x.evaluate(() => document.activeElement.tagName === "H1");
    await q.locator("[data-type]").first().click(); await q.mouse.move(600, 400); await q.mouse.wheel(0, -3000); await q.waitForTimeout(500);
    const h = await q.evaluate(() => scrollY); await q.waitForTimeout(3500); out["lent filiere"] = !!(await q.$("#stage3 h2")) && await q.evaluate(() => scrollY) === h;
  };
  const partage = async () => {
    const [, p] = await open(wide, "/#/profil", P);
    await press(p, "#pf-partage", "Space", "#pf-avant h2", null);
    await press(p, "#pf-avant-mine", "Enter", "h1");
    // a phone: « Tout est effacé » is read, not cut. The erased page is shorter: on the screen of height H below, its end leaves that line half out. H is
    // measured first (a figure written here went wrong with each browser and each change of the footer: 31 December 2026)
    const efface = async (height) => {
      const [, t] = await open({ viewport: { width: 390, height } }, "/#/profil", null);
      await t.locator("#pf-partage").check(); await t.evaluate(() => { sessionStorage.setItem("profile", JSON.stringify({ serie: "bg", spe1: "MATHS", spe2: "PC", mention: "ab" })); viewProfil(); });
      return t;
    };
    const m = await efface(844); await m.locator("#pf-partage-erase").focus(); await m.keyboard.press("Enter"); await m.locator("#pf-fin-fait").waitFor(); await m.waitForTimeout(700);
    const H = await m.evaluate(() => { const r = document.querySelector("#pf-fin-fait").getBoundingClientRect(); return Math.round(document.documentElement.scrollHeight - (r.top + scrollY) - r.height / 2); });
    if (!(H > 500 && H < 2000)) errs.push("no screen leaves the line half out: " + H);
    const t = await efface(Math.min(2000, Math.max(500, H)));
    await press(t, "#pf-partage-erase", "Enter", "#pf-fin-fait", null);       // « Tout est effacé » is what is read (sprint 13.4)
    out["titre lu"] = await t.evaluate(() => { const r = document.activeElement.getBoundingClientRect(); return document.activeElement.id === "pf-fin-fait" && r.top >= 0 && r.bottom <= innerHeight; });
  };
  // since 29 December the « i » of a method says 40 words (redteam_methode_courte): the longest text of the site is put in one, as a text without a method
  const longue = (pg, k = 0, n = 1e4) => pg.evaluate(([i, c]) => { const x = document.querySelectorAll(".tip")[i]; x.dataset.tip = META.methodology.journey_zones.slice(0, c); delete x.dataset.methode; }, [k, n]);
  const bulle = async () => {
    const [c, p] = await open({ viewport: { width: 360, height: 640 }, hasTouch: true, isMobile: true }, "/#/parcours", P);
    const cdp = await c.newCDPSession(p);
    const drag = async () => {
      const t = (type, y) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x: 150, y }] });
      await t("touchStart", 450); for (let i = 1; i <= 12; i++) { await t("touchMove", 450 - 20 * i); await p.waitForTimeout(16); } await t("touchEnd"); await p.waitForTimeout(250);
    };
    await p.locator("[data-type]").first().waitFor();
    if (!(await p.$('[data-type="licence sciences juridiques"]'))) await p.locator("#allf").click();      // a phone opens on five filières (29 December)
    await p.locator('[data-type="licence sciences juridiques"]').click();
    await p.waitForSelector('#stage3 .tip[data-methode="journey_zones"]', { timeout: 15000 });
    await p.waitForTimeout(800); await longue(p, await p.$$eval(".tip", (x) => x.findIndex((t) => t.dataset.methode === "journey_zones")));
    const i = await p.$$eval(".tip", (x) => x.map((t, k) => [t.dataset.tip.length, k]).sort((u, v) => v[0] - u[0])[0][1]), l = p.locator(".tip").nth(i);
    const st = () => p.evaluate(() => { const e = document.getElementById("tip-panneau"); if (!e) return null; const r = e.getBoundingClientRect(), x = e.firstChild;
      return { vue: r.top >= 0 && r.bottom <= innerHeight, reste: x.scrollHeight - x.clientHeight - x.scrollTop, texte: x.textContent.length, deborde: document.documentElement.scrollWidth - innerWidth }; });
    const ouvre = () => l.evaluate((e) => e.click());
    await l.scrollIntoViewIfNeeded(); await l.tap(); await p.waitForTimeout(200);
    const s0 = await st(), y = await p.evaluate(() => scrollY);
    for (let k = 0; k < 5; k++) await drag();
    const s1 = await st();
    out.bulle = !!s0 && s0.vue && s0.texte > 600 && s0.deborde <= 0 && !!s1 && s1.reste < 2 && await p.evaluate(() => scrollY) === y;
    if (!out.bulle) errs.push("bulle " + JSON.stringify([s0, s1, y, await p.evaluate(() => scrollY)]));
    if (!s0) return;
    await p.locator("#tip-panneau button").tap({ timeout: 5000 });
    out.fermer = !(await st()) && await p.evaluate(() => document.activeElement.classList.contains("tip"));
    await ouvre(); const re = await st(); 
    const vide = await p.evaluate(() => { const h = document.getElementById("tip-panneau").getBoundingClientRect().top;        // a spot of the page that does nothing
      for (let v = 5; v < h - 5; v += 5) { const e = document.elementFromPoint(180, v); if (e && !e.closest("a, button, input, select, label, summary, .tip")) return v; } return null; });
    await p.touchscreen.tap(180, vide); await p.waitForTimeout(400); out.ailleurs = !!re && !(await st());      // the tap's own mouse events come late
    const bulleVue = () => l.evaluate((e) => { const s = getComputedStyle(e, "::after"); return s.display !== "none" && s.content !== "none"; });
    await l.focus(); await ouvre(); await ouvre(); out.meme = !(await st()) && !(await bulleVue());                  // the same button again
    await p.evaluate(() => document.activeElement.blur()); await l.focus(); await ouvre();
    await p.evaluate(() => document.querySelector("h1").dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }))); out.glisse = !(await st()) && !(await bulleVue());   // a finger that starts to scroll the page
    await ouvre(); await p.keyboard.press("Escape"); out.echap = !(await st());
    await ouvre(); await p.evaluate(() => { location.hash = "#/voeux"; }); await p.waitForTimeout(400); out.page = !(await st());
    const [, z] = await open({ viewport: { width: 683, height: 330 } }, "/#/parcours", P);         // a laptop zoomed at 200 %, no mouse
    await z.waitForSelector(".tip[data-tip]"); await z.waitForTimeout(500); await longue(z);
    const j = await z.$$eval(".tip", (x) => x.findIndex((t) => t.dataset.tip.length > 600)), m = z.locator(".tip").nth(j);
    await m.focus(); await z.keyboard.press("Enter"); await z.keyboard.press("End"); await z.waitForTimeout(500);
    const bas = await z.evaluate(() => { const e = document.querySelector(".tip-texte"); return !!e && e.scrollTop > 0 && e.scrollHeight - e.clientHeight - e.scrollTop < 2; });
    await z.keyboard.press("Tab"); const f = await z.evaluate(() => document.activeElement.textContent === "Fermer");
    await z.keyboard.press("Escape"); out.clavier = bas && f && await m.evaluate((e) => document.activeElement === e && !document.getElementById("tip-panneau"));
    const ferme = () => z.evaluate(() => !document.getElementById("tip-panneau"));
    await z.keyboard.press("Enter"); await z.keyboard.press("Shift+Tab"); out.arriere = await m.evaluate((e) => document.activeElement === e) && await ferme();
    await z.keyboard.press("Tab"); await z.evaluate(() => { window.suivant = document.activeElement; }); await m.focus();
    await z.keyboard.press("Enter"); await z.keyboard.press("Tab"); await z.keyboard.press("Tab");
    out.avant = await z.evaluate(() => document.activeElement === window.suivant) && await ferme();
    await m.focus(); await z.keyboard.press("Enter"); await z.keyboard.press("Tab");
    await z.keyboard.down("Enter"); await z.keyboard.down("Enter"); await z.keyboard.down("Enter"); await z.keyboard.up("Enter"); out.tenu = await ferme();
    // closed, then the window left and found again (its « focusout »): the cut bubble stays closed
    await m.evaluate((e) => e.dispatchEvent(new FocusEvent("focusout", { bubbles: true }))); out.revenir = await m.evaluate((e) => document.activeElement === e && getComputedStyle(e, "::after").display === "none");
    await z.keyboard.press("Enter"); const ouv = !!(await z.$("#tip-panneau"));
    await z.setViewportSize({ width: 844, height: 390 }); await z.waitForTimeout(300);
    out.tourne = ouv && !(await z.$("#tip-panneau")) && !(await z.$(".tip-off"));
    await z.setViewportSize({ width: 683, height: 330 }); await m.focus(); await z.keyboard.press("Enter"); await z.keyboard.press("Escape");
    await z.setViewportSize({ width: 844, height: 390 }); await z.waitForTimeout(300); out["tourne ferme"] = !!(await z.$(".tip-off"));      // closed by the student: stays closed
    await z.setViewportSize({ width: 683, height: 330 }); await m.evaluate((e) => { e.blur(); e.focus(); }); await z.keyboard.press("Enter");
    await z.setViewportSize({ width: 844, height: 390 }); await z.waitForTimeout(200); await z.setViewportSize({ width: 683, height: 330 }); await z.waitForTimeout(300);
    out.retourne = !!(await z.$("#tip-panneau"));                              // turned back: the panel, not the cut bubble
    // the page drawn again under the open panel: the keyboard goes back to the same « i » of the new page
    await z.keyboard.press("Escape"); const q = z.locator(".tip[data-methode]").first(); await q.focus(); await z.keyboard.press("Enter");
    const dit = await q.evaluate((e) => e.dataset.tip); await z.evaluate(() => viewParcours()); await z.waitForTimeout(800); await z.keyboard.press("Escape");
    out.redessine = await z.evaluate((d) => document.activeElement.isConnected && document.activeElement.dataset.tip === d && !document.getElementById("tip-panneau"), dit);
    await z.setViewportSize({ width: 320, height: 256 }); await z.waitForTimeout(200);            // 400 %: a shorter text is cut too
    await longue(z, 0, 550);
    const s = await z.$$eval(".tip", (x) => x.findIndex((t) => t.dataset.tip.length > 450 && t.dataset.tip.length <= 600));
    await z.locator(".tip").nth(s).focus(); await z.keyboard.press("Enter"); out.court = s >= 0 && !!(await z.$("#tip-panneau"));
    const [, w] = await open(wide, "/#/parcours", P);
    await w.waitForSelector(".tip[data-tip]"); const g = w.locator(".tip").first(), dw = () => g.evaluate((e) => getComputedStyle(e, "::after").display !== "none" && getComputedStyle(e, "::after").content !== "none");
    await g.click(); await w.keyboard.press("Escape"); const cache = !(await dw()); await w.mouse.move(5, 5); await g.hover(); out.survol = cache && await dw();
    await w.waitForSelector(".tip[data-tip]"); await w.$$eval(".tip", (x) => x.forEach((t) => { delete t.dataset.methode; t.click(); })); out.ordinateur = !(await w.$("#tip-panneau"));
  };
  await Promise.all([parcours, reo, partage, lent, bulle].filter((f) => !process.argv[4] || f.name === process.argv[4]).map((f) => f().catch((e) => { out[f.name] = false; errs.push(f.name + " " + String(e).slice(0, 200)); })));
  console.log(JSON.stringify({ out, errs }));
  fini = true;
  await b.close();
})();
"""


class Serveur:
    """The application on a free port, for the browser checks."""

    def __enter__(self):
        import os
        import socket
        import subprocess
        import time
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        self.p = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                                  cwd=str(ROOT), env=dict(os.environ))
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        return f"http://127.0.0.1:{port}"

    def __exit__(self, *a):
        self.p.terminate()


def navigue(base: str, avant: str = "", apres: str = "", scene: str = "") -> dict:
    r = nodefile.run(["node", "-e", BROWSER, base, avant, apres, scene, str(ROOT / "suptracker/static/app.js")], capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


N_VUS = 53        # eighteen presses, a fold that stays open, three keys pressed twice, three words typed, a title read, eight slow or failed answers, the panel's nineteen


@check("FP3 browser: the focus stays on the page after each press; the longest help text of a small phone is read whole and closes")
def fp3(c):
    if not c.browser:
        return True, "skipped (run with --browser)"
    with Serveur() as base:
        d = navigue(base)
    bad = [k for k, v in d["out"].items() if not v]
    if len(d["out"]) != N_VUS:
        bad.append(f"{len(d['out'])} results of {N_VUS}")
    return not bad and not d["errs"], bad or d["errs"][:3] or f"{len(d['out'])} results"


MUTANTS = tuple((f"{k}: the focus is lost", v, re.sub(r"gardeFocus\(((?:viewParcours|draw|redraw)\([^)]*\)|null)(?:\.catch\(.*?\}\))?, .*$|all\(\S.*$", r"\1", v)) for k, v in REDRAWS.items()) + (
    ("the text of a panel raw", "${esc(tip.dataset.tip)}", "${tip.dataset.tip}"),
    ("the panel on a computer too", "!narrow() || ((tip.dataset.tip", "((tip.dataset.tip"),
    ("the panel stays on the next page", '  tipPanneau(null);      // a help panel left open belongs to the page before\n', ""),
)
# what only a browser sees: (name, anchor, replacement, results that must fail)
SCENES = {"[data-gate]": "parcours", "#allf": "parcours", "#allpos": "parcours", '[data-type="licence sciences juridiques"]': "parcours",
          "2x#rmore": "reo", "2x#reo-me": "reo", "2x#pf-partage-erase": "reo", "mot Paris": "reo", "payantes au doigt": "reo", "repli": "reo", "lent discipline": "lent", "lent voeu": "lent", "lent case": "lent", "panne": "lent", "#pf-partage": "partage", "#pf-avant-mine": "partage",
          "titre lu": "partage", "lent": "lent", "lent clavier": "lent", "lent filiere": "lent"}          # the others: "bulle"
VIVANTS = (
    ("the page is scrolled twice, the heading missed", '["#stage3 h2"], "", false)', '["#stage4 h2"], "", false)', '[data-type="licence sciences juridiques"]'),
    ("the wrong row after « Afficher de plus »", "tr:nth-child(${n + 2})`, \"#rliste\"", "tr:nth-child(${n + 2}) a`, \"#rliste\"", "2x#rmore"),
    ("the opposite button under the finger", '["#reo-etat", "h1"]', '["#reo-back", "h1"]', "2x#reo-me"),
    ("the box under the finger after an erase", '[...sels, "#pf-partage-card h2"]', '["#pf-partage", ...sels, "#pf-partage-card h2"]', "2x#pf-partage-erase"),
    ("a student who scrolled is pulled back", "bouge && geste === gardeFocus.geste", "bouge", "lent"),
    ("the student thrown to the end of the longer list", '`${table} ${b.dataset.ligne}`', '`#${id}`', "#allf"),
    ("the same, formations", '`${table} ${b.dataset.ligne}`', '`#${id}`', "#allpos"),
    ("the profile given back, out of sight", 'partageReprendre(); all("h1");', "partageReprendre(); all();", "#pf-avant-mine"),
    ("the gate redrawn without its place", 'gardeFocus(viewParcours(), [`[data-gate="${el.dataset.gate}"]`, "h1"])', "viewParcours()", "[data-gate]"),
    ("a new list at each letter", 'draw("gardees")', "draw()", "mot Paris"),
    ("the answer on its way thrown away", "if ($view.dataset.rendered !== marker) {\n      $view", "if (false) {\n      $view", "lent discipline"),
    ("the vœu button silent during the wait", 'el.outerHTML = voeuButton(el.dataset.voeu); });\n      return', "});\n      return", "lent voeu"),
    ("the box unticked by the answer", "viewReorientation.attente || {}", "{}", "lent case"),
    ("a failure that kills the page", 'showError(e, "parcours"); }), ["h1"])', '0; }), ["h1"])', "panne"),
    ("the fold closed under the student", 'if (pli) $view', "if (false) $view", "repli"),
    ("the paid schools throw the student further down", "gardeFocus(draw(), [la,", "gardeFocus(draw(), [`table.stack tr:nth-child(${Math.min(rows.length, shown) + 1})`,", "payantes au doigt"),
    ("a title half out of the screen", "r.top < 0 && r.height < window.innerHeight", "false", "titre lu"),
    ("the filière pulls back a student who scrolled", 'if (geste === gardeFocus.geste) document.getElementById("stage3")', 'document.getElementById("stage3")', "lent filiere"),
    ("the cut bubble on a phone turned back", 'if (narrow() && lu &&', "if (false && lu &&", "retourne"),
    ("the « i » of the page before", "old.tipDe.isConnected ? old.tipDe :", "true ? old.tipDe :", "redessine"),
    ("the bubble of a computer never comes back", 'document.addEventListener("mouseover"', 'document.addEventListener("jamais"', "survol"),
    ("only the finger scrolls", '"touchmove", "pointerdown", "keydown"', '"touchmove", "pointerdown"', "lent clavier"),
    ("Shift+Tab leaves for the footer", "if (e.shiftKey) e.preventDefault();", "", "arriere"),
    ("Tab leaves the page", "e.shiftKey ? x === el.firstChild : x === el.lastChild", "e.shiftKey && x === el.firstChild", "avant"),
    ("a held key opens the panel again", 'if (e.key === "Enter" && e.repeat', 'if (e.key === "Entree" && e.repeat', "tenu"),
    ("the cut bubble comes back with the window", ' && e.target !== document.activeElement) e.target', ") e.target", "revenir"),
    ("the panel opens without the keyboard", "el.firstChild.focus({ preventScroll: true });", "", "clavier"),
    ("a turned phone keeps the panel", 'addEventListener?.("change", () => {', 'addEventListener?.("jamais", () => {', "tourne"),
    ("a shorter text stays cut", "<= TIP_LONG && !coupee()", "<= TIP_LONG", "court"),
    ("the disabled box named alone", 'all("#pf-partage", "#pf-avant h2")', 'all("#pf-partage")', "#pf-partage"),
    ("a tap elsewhere leaves the panel", '["pointerdown", "focusin"]', "[]", "ailleurs"),
    ("the cut bubble comes back once closed", 'if (t.matches(":hover, :focus")) t.classList.add("tip-off");', "", "glisse"),
    ("the panel never opens", "if (t) tipPanneau(t); });", "});", "bulle"),
)


@check("FP4 mutants: every seeded bug is caught, in the browser for what only it sees")
def fp4(c):
    vrai, survivent = c.js, []
    for nom, a, z in MUTANTS:
        if vrai.count(a) != 1 or a == z:
            survivent.append(f"{nom} (anchor {vrai.count(a)})")
            continue
        c.js = vrai.replace(a, z)
        if fp1(c)[0] and fp2(c)[0]:
            survivent.append(nom)
    c.js = vrai
    n = len(MUTANTS)
    if c.browser:
        from concurrent.futures import ThreadPoolExecutor
        with Serveur() as base, ThreadPoolExecutor(2) as ex:
            for (nom, _a, _z, attendu), d in zip(VIVANTS, ex.map(lambda m: navigue(base, m[1], m[2], SCENES.get(m[3], "bulle")), VIVANTS)):
                if d["out"].get(attendu) is not False or "anchor" in d["errs"]:
                    survivent.append(f"{nom} ({attendu}: {d['out'].get(attendu, 'absent')} {d['errs'][:2]})")
        n += len(VIVANTS)
    return not survivent, f"{n - len(survivent)}/{n} caught; missed {survivent}{'' if c.browser else "; the browser's own skipped"}"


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
    res = run(ap.parse_args().browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
