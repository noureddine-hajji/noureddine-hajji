"""Red team of sprint 2, PR 2.1 (owner, 2026-12-27): « Retour » shows the page of its address, and « Mon profil » leads back to the
formation the student was reading.

    python scripts/redteam_retour.py [--checks RB1,RB2,...]

  RB1 browser, real warehouse: from six pages with their own address (/formation/<code>, /metier/<id>, /kit, /observatoire, /diplomes,
      /calendrier), a link inside the app, then « Retour » shows the first page again, « Suivant » the second one; each step draws once
  RB2 browser: « Mon profil » opened from a formation offers the way back to THAT formation once the profile is saved; the page it
      opens reads the profile; opened from anywhere else, or after another page, nothing is offered; erasing the profile forgets it
  RB3 browser: nothing new is stored (local or session storage) and no request carries the formation left behind
  RB4 wiring: one popstate listener, no second drawing on hashchange, the code escaped, vouvoiement, README, test, journal
  RB6 the two events fired by one traversal draw once; a later tap to the same address still draws
  RB7 browser: back shows the same text at the same height, three times in a row, on eight pages of a 320 px phone, then forward too; as
      soon as the page is drawn and once every answer has come; the entry of the history, the focus and the address stay as they were
  RB8 browser: the same with a Plan B that comes 1.2 s late, with and without the browser's own hold of the scroll (Safari has none)
  RB9 browser: a gesture, or a scroll without any gesture (a screen reader), ends it, in a page still loading too; a fold left open is
      open again; nothing stored, sent or counted besides the page itself; a text that does not follow the page is never the mark. Without any
      gesture: a screen full of a Plan B still to come, the profile's bar that grows above, the phone turned, an address typed over the page
  RB5 mutation test: seeded bugs, served to the browser in memory, are each caught by the check they target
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
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import memoire  # noqa: E402
import nodefile  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
DB = ROOT / "data" / "suptracker.duckdb"
CHECKS = []

PROG = r"""
const { chromium } = require("playwright");
const IN = JSON.parse(require("fs").readFileSync(0, "utf8"));
(async () => {
  const b = await chromium.launch(), out = { retours: [], errors: [] };
  const page = async () => {
    const c = await b.newContext({ viewport: { width: 390, height: 844 }, serviceWorkers: "block" });
    const p = await c.newPage(); p.setDefaultTimeout(15000);
    p.on("pageerror", (e) => out.errors.push(String(e.message).slice(0, 160)));
    await p.route((u) => !u.href.startsWith(IN.base), (r) => r.abort());
    if (IN.js) await p.route(/\/static\/app\.js/, (r) => r.fulfill({ contentType: "text/javascript; charset=utf-8", body: IN.js }));
    return p;
  };
  const h1 = (p) => p.evaluate(() => (document.querySelector("#view h1") || {}).textContent || "");
  // a page shows a waiting title while it loads: the title is read once it has stopped changing (or is the one expected)
  const attend = async (p, avant, voulu) => { try { await p.waitForFunction(([x, y]) => { const h = document.querySelector("#view h1"), t = h ? h.textContent : ""; if (y !== null) return t === y; if (t !== window.__t) { window.__t = t; window.__d = Date.now(); } return t.trim() && t !== x && !/^(Fiche formation|Chargement)/.test(t) && Date.now() - window.__d > 400; }, [avant, voulu === undefined ? null : voulu], { timeout: IN.wait }); } catch (_) { /* told by the comparison */ } };
  const lien = (p, href) => p.evaluate((h) => { const a = document.createElement("a"); a.href = h; document.body.appendChild(a); a.click(); a.remove(); }, href);
  if (IN.quoi.includes("retours")) for (const [de, vers] of IN.trajets) {
    const p = await page(); let vues = 0;
    await p.goto(IN.base + de); await p.waitForFunction(() => typeof META !== "undefined" && META && document.querySelector("#view h1")); try { await p.waitForLoadState("networkidle", { timeout: 6000 }); } catch (_) { /* a slow page */ } await p.waitForTimeout(400);   // the server's title gives way to the page's own
    const un = await h1(p);
    await p.evaluate(() => { window.__n = 0; const r = window.trackView; window.trackView = (...a) => { window.__n++; return r(...a); }; });
    await lien(p, vers); await attend(p, un); const deux = await h1(p);
    await p.goBack(); await attend(p, deux, un); await p.waitForTimeout(150); const trois = await h1(p), adr = await p.evaluate(() => location.pathname + location.hash);
    await p.goForward(); await attend(p, trois, deux); await p.waitForTimeout(150); const quatre = await h1(p);
    out.retours.push({ de, un, deux, trois, quatre, adr, n: await p.evaluate(() => window.__n) });
    await p.context().close();
  }
  if (IN.quoi.includes("profil")) {
    const p = await page(), reqs = []; const f = IN.code;
    const bouton = () => p.evaluate(() => { const a = document.querySelector(".pf-retour"); return a ? [a.getAttribute("href"), a.textContent.trim(), Math.round(a.getBoundingClientRect().height)] : null; });
    const cles = () => p.evaluate(() => [Object.keys(localStorage), Object.keys(sessionStorage), JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage })]);
    const enregistrer = async () => { for (const [k, v] of [["spe1", "SVT"], ["spe2", "HGGSP"], ["mention", "b"]]) { await p.selectOption(`#pf [name="${k}"]`, v); await p.waitForTimeout(150); } await p.click(".pf-saved button.primary"); await p.waitForFunction(() => !!localStorage.getItem("profile")); await p.waitForTimeout(200); };
    await p.goto(IN.base + "/formation/" + f); await p.waitForSelector(".sum-profil");
    out.avant = await p.$eval(".sum-profil", (e) => e.textContent);
    p.on("request", (r) => reqs.push(r.url() + " " + (r.postData() || "")));
    await lien(p, "#/profil"); await p.waitForSelector("#pf"); out.sansProfil = await bouton();
    await enregistrer(); out.apres = await bouton(); out.cles = await cles(); out.reqs = reqs.filter((x) => x.includes(f));
    out.overflow = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    if (out.apres) { await p.click(".pf-retour"); try { await p.waitForSelector(".sum-profil"); await p.waitForTimeout(300); out.revenu = [await p.evaluate(() => location.hash), await p.$eval(".sum-profil", (e) => e.textContent)]; } catch (e) { out.revenu = null; } }
    await lien(p, "#/calendrier"); await p.waitForTimeout(400); await lien(p, "#/profil"); await p.waitForSelector("#pf"); out.ailleurs = await bouton();
    await lien(p, "#/f/" + f); await p.waitForSelector(".sum-profil"); await lien(p, "#/profil"); await p.waitForSelector("#pf-erase"); out.enPlace = await bouton();
    await p.click("#pf-erase"); await p.click("#pf-erase-yes"); await p.waitForTimeout(200); await enregistrer(); out.efface = await bouton();
    await p.evaluate(() => { location.hash = "#/f/999999999"; }); await p.waitForSelector("[data-introuvable]"); await lien(p, "#/profil"); await p.waitForSelector("#pf-erase"); out.absente = await bouton();
    await p.context().close();
  }
  await b.close(); process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""


PLACE = r"""
const { chromium } = require("playwright");
const IN = JSON.parse(require("fs").readFileSync(0, "utf8"));
(async () => {
  const b = await chromium.launch(), out = { trajets: [], errors: [], gestes: {}, env: {} };
  const page = async (o) => {
    const c = await b.newContext({ viewport: { width: 320, height: 640 }, hasTouch: true, isMobile: true, serviceWorkers: "block" });
    const p = await c.newPage(); p.setDefaultTimeout(20000); p.envois = [];
    p.on("pageerror", (e) => out.errors.push(String(e.message).slice(0, 160)));
    p.on("request", (r) => { if (r.url().includes("/api/")) p.envois.push([new URL(r.url()).pathname, r.postData() || ""]); });
    await p.route((u) => !u.href.startsWith(IN.base), (r) => r.abort());
    if (IN.js) await p.route(/\/static\/app\.js/, (r) => r.fulfill({ contentType: "text/javascript; charset=utf-8", body: IN.js }));
    await p.addInitScript(([l, sans]) => {
      if (location.protocol === "about:") return;
      localStorage.setItem("profile", JSON.stringify({ serie: "bg", spe1: "MATHS", spe2: "PC", mention: "ab", academie: "Lyon", statut: "terminale" }));
      localStorage.setItem("voeux", JSON.stringify(l)); localStorage.setItem("basket", JSON.stringify(l.slice(0, 4)));
      if (sans) document.addEventListener("DOMContentLoaded", () => { const s = document.createElement("style"); s.textContent = "* { overflow-anchor: none !important; }"; document.head.appendChild(s); });
    }, [IN.liste, !!o.sans]);
    p.tard = 0;
    await p.route(/\/api\/(?!e$)/, (r) => { const ms = !p.tard ? 0 : /\/api\/planb/.test(r.request().url()) ? p.tard : p.toutes || 0; setTimeout(() => r.continue().catch(() => 0), ms); });
    return p;
  };
  const ouvre = async (p, de, y) => { await p.goto(IN.base + "/" + de); await p.waitForSelector("#view h1"); try { await p.waitForLoadState("networkidle", { timeout: 6000 }); } catch (_) { /* a slow page */ }
    await p.waitForFunction((v) => { const l = document.documentElement.scrollHeight; if (l !== window.__l) { window.__l = l; window.__q = Date.now(); } return l > v + innerHeight && Date.now() - window.__q > 600; }, y).catch(() => 0);
    await p.evaluate((v) => window.scrollTo(0, v), y); await p.waitForTimeout(350); };
  // a text at a third of the screen, found again by its words: never by what the page keeps in its history
  const lire = (p) => p.evaluate(() => { for (let y = innerHeight * 0.3; y < innerHeight - 90; y += 6) for (const x of [0.25, 0.5, 0.75]) { const e = document.elementFromPoint(innerWidth * x, y), t = e ? e.textContent.trim() : "";
    if (e && e.closest("#view") && !e.closest("[data-tabs]") && !e.children.length && t.length > 2) return [e.tagName, t, [...document.querySelectorAll("#view " + e.tagName)].filter((z) => z.textContent.trim() === t).indexOf(e), Math.round(e.getBoundingClientRect().top)]; } return null; });
  const haut = (p, l) => p.evaluate(([q, t, n]) => { const e = [...document.querySelectorAll("#view " + q)].filter((z) => z.textContent.trim() === t)[n]; return e && e.getClientRects().length ? Math.round(e.getBoundingClientRect().top) : null; }, l);
  const etat = (p) => p.evaluate(() => JSON.stringify([location.href, history.state]));
  // the text is waited for at its height (once the screen has this width) or anywhere on the screen, then read two frames later: a seeded bug never brings it there
  const attendu = async (p, l, [bas, haute], large) => { await p.waitForFunction(([q, t, n, , a, b, w]) => { const e = [...document.querySelectorAll("#view " + q)].filter((z) => z.textContent.trim() === t)[n], h = e && e.getClientRects().length ? e.getBoundingClientRect().top : NaN; return (!w || innerWidth === w) && h >= a && h <= b; },
    [...l, bas, haute, large || 0], { timeout: IN.js ? 2500 : 12000 }).catch(() => 0); await p.evaluate(() => new Promise((ok) => requestAnimationFrame(() => requestAnimationFrame(ok)))); return haut(p, l); };
  const pose = (p, l, large) => attendu(p, l, [l[3] - 2, l[3] + 2], large), visible = (p, l) => attendu(p, l, [0, 300]);
  const auBout = async (p) => { const y = await p.evaluate(() => { window.scrollTo(0, scrollY + document.getElementById("view").getBoundingClientRect().bottom - innerHeight); return Math.round(scrollY); }); await p.waitForFunction((v) => history.state && history.state.y === v, y); };      // the end of the text, once kept
  // the answers of one address, kept back until they are let go (once one has been asked: a slow machine may ask late)
  const retient = async (p, quoi) => { const file = []; let libre = false; await p.route(quoi, (r) => { if (libre) r.continue(); else file.push(r); }); return async () => { for (let k = 0; k < 150 && !file.length; k++) await p.waitForTimeout(100); libre = true; for (const r of file) r.continue().catch(() => 0); return file.length; }; };
  // the student's finger on a link of the page
  const part = async (p, vers) => { await p.evaluate((h) => { const a = document.createElement("a"); a.id = "rt-lien"; a.href = h; a.textContent = "lien"; a.style.cssText = "position:fixed;left:0;top:0;width:60px;height:48px;z-index:9999;background:#fff"; document.body.appendChild(a); }, vers);
    await p.evaluate(() => { document.getElementById("sr-status").textContent = "?"; }); await p.touchscreen.tap(20, 20); await dessinee(p); await p.evaluate(() => document.getElementById("rt-lien").remove()); };
  const dessinee = (p) => p.waitForFunction(() => document.getElementById("sr-status").textContent !== "?");
  const va = async (p, sens) => { await p.evaluate(() => { document.getElementById("sr-status").textContent = "?"; }); await p[sens](); };
  if (IN.quoi === "trajets") for (const [de, vers, y, o, fois] of IN.trajets) {
    const p = await page(o), t = { de, y, o, voulu: fois, fois: [] }; await ouvre(p, de, y);
    const lu = await lire(p); t.lu = lu; if (lu) {
      for (let k = 0; k < fois; k++) {
        await part(p, vers); await p.waitForTimeout(250); p.tard = o.tard || 0; p.toutes = o.toutes || 0;
        await va(p, "goBack"); let avant = null; if (o.toutes) { await p.waitForTimeout(o.toutes * 0.7); avant = await etat(p); }
        await dessinee(p); const f = {}; f.etat0 = avant || await etat(p); f.vite = await haut(p, lu); await p.waitForTimeout(300); f.etat1 = await etat(p); await p.waitForTimeout(200 + (o.tard || 0)); f.enfin = await haut(p, lu); f.etat = await etat(p);
        f.focus = await p.evaluate(() => document.activeElement && document.activeElement.tagName); t.fois.push(f); p.tard = p.toutes = 0;
      }
      // forward: the second page where the student left it, then back once more
      await va(p, "goForward"); await dessinee(p); await p.waitForTimeout(700); await p.mouse.move(200, 400); await p.mouse.wheel(0, 700); await p.waitForTimeout(500); const la = await lire(p);
      await va(p, "goBack"); await dessinee(p); await p.waitForTimeout(700); t.retour = await haut(p, lu);
      await va(p, "goForward"); await dessinee(p); await p.waitForTimeout(700); t.suivant = la ? [la[3], await haut(p, la)] : null;
    }
    out.trajets.push(t); await p.context().close();
  }
  if (IN.quoi === "gestes") {
    const [f] = IN.liste;
    const fait = (x) => !IN.partie || IN.partie === x;
    for (const cas of ["molette", "sans geste"].filter(fait)) {                  // the answer is still to come when the student moves
      const p = await page({}); await ouvre(p, "#/f/" + f, 1800); const lu = await lire(p); await part(p, "#/evolution/" + f); p.tard = 1500;
      await va(p, "goBack"); await dessinee(p); await p.waitForTimeout(150);
      if (cas === "molette") { await p.mouse.move(200, 400); await p.mouse.wheel(0, 400); } else await p.evaluate(() => window.scrollBy(0, 400));
      await p.waitForTimeout(400); const juste = await haut(p, lu), y1 = await p.evaluate(() => scrollY); await p.waitForTimeout(1900);
      out.gestes[cas] = { attendu: lu[3] - 400, juste, enfin: await haut(p, lu), y1, hold: await p.evaluate(() => document.documentElement.style.overflowAnchor) }; await p.context().close();
    }
    if (fait("chargement")) { const p = await page({}); await ouvre(p, "#/carte", 2500); await part(p, "#/f/" + f); p.tard = p.toutes = 1500;          // « Rechercher » is drawn in part while its list loads
      await p.mouse.move(200, 400); await va(p, "goBack"); await p.waitForTimeout(700); await p.mouse.wheel(0, 300); await p.waitForTimeout(250); const y1 = await p.evaluate(() => scrollY); await dessinee(p); await p.waitForTimeout(700);
      out.gestes.chargement = { y1, enfin: await p.evaluate(() => scrollY) }; await p.context().close(); }
    if (fait("doigt")) { const p = await page({}); await ouvre(p, "#/f/" + f, 1800); await part(p, "#/evolution/" + f); await va(p, "goBack"); await dessinee(p); await p.waitForTimeout(500);
      const tenu = () => p.evaluate(() => document.documentElement.style.overflowAnchor), avant = await tenu(); await p.touchscreen.tap(3, 300); await p.waitForTimeout(100); out.gestes.doigt = [avant, await tenu()]; await p.context().close(); }
    if (fait("vite")) {                                             // a link tapped just after a scroll; then a text moved by a late answer, without any scroll
      const p = await page({ sans: true }), autre = "#/evolution/" + f, revient = async (v) => { await dessinee(p); await p.waitForTimeout(300); await va(p, "goBack"); await dessinee(p); await p.waitForTimeout(1000); return [v[3], await haut(p, v)]; };
      await ouvre(p, "#/f/" + f, 600); await p.evaluate(() => window.scrollTo(0, 1800)); const lu = await lire(p); await p.evaluate(() => window.scrollTo(0, 600)); await p.waitForTimeout(300);
      await p.evaluate((h) => { document.getElementById("sr-status").textContent = "?"; window.scrollTo(0, 1800); const a = document.createElement("a"); a.href = h; document.body.appendChild(a); a.click(); a.remove(); }, autre);
      out.vite = await revient(lu);
      await p.goto("about:blank"); p.tard = 2500; await p.goto(IN.base + "/#/f/" + f); await p.waitForSelector("[data-tabs]"); await p.waitForTimeout(400); await p.evaluate(() => window.scrollTo(0, 3400)); await p.waitForTimeout(300);   // below Plan B since sprint 9
      const tot = await lire(p); await p.waitForTimeout(2900); p.tard = 0; const la = await lire(p); out.bouge = [tot, la];
      await p.evaluate((h) => { document.getElementById("sr-status").textContent = "?"; location.hash = h; }, autre); out.tardif = await revient(la); await p.context().close(); }
    if (fait("plan B")) {                                           // the screen is full of Plan B, which is not there yet on the way back: its place at once, its text when it comes
      const p = await page({ sans: true }); await ouvre(p, "#/f/" + f, 0); await p.waitForFunction(() => { const e = document.getElementById("planb"), d = e && e.querySelector(".pb-more"); if (d) d.open = true; return e && e.getBoundingClientRect().height > 1000; });   // folded on a phone since sprint 9: the student opens it
      const y = await p.evaluate(() => { window.scrollTo(0, scrollY + document.getElementById("planb").getBoundingClientRect().top + 200); return Math.round(scrollY); }); await p.waitForFunction((v) => history.state && history.state.y === v, y);
      const lu = await lire(p); await part(p, "#/calendrier"); const lache = await retient(p, /\/api\/planb/);
      await va(p, "goBack"); await dessinee(p); const la = await p.evaluate((t) => document.getElementById("planb").textContent.includes(t), lu[1]), y1 = await p.evaluate(() => Math.round(scrollY)), n = await lache();
      out.planb = { y, y1, la, n, voulu: lu[3], enfin: await pose(p, lu) }; await p.context().close(); }
    if (fait("tourne")) {                                           // the phone turned before Plan B comes: another length, a scroll of the browser's own; then the answer, and the phone turned back
      const p = await page({ sans: true }); await ouvre(p, "#/f/" + f, 0); await p.waitForFunction(() => { const e = document.getElementById("planb"), d = e && e.querySelector(".pb-more"); if (d) d.open = true; return e && e.getBoundingClientRect().height > 1000; });   // folded on a phone since sprint 9: the student opens it
      await auBout(p); const lu = await lire(p); await part(p, "#/calendrier"); const lache = await retient(p, /\/api\/planb/); await va(p, "goBack"); await dessinee(p);
      const un = await pose(p, lu), long = () => p.evaluate(() => document.documentElement.scrollHeight), l0 = await long(); await p.setViewportSize({ width: 640, height: 320 }); await p.waitForFunction(() => innerWidth === 640); const deux = await visible(p, lu), l1 = await long(), n = await lache();
      await p.waitForFunction((l) => document.querySelector("#planb .pb-more") && document.documentElement.scrollHeight > l, l1);   // folded: it lengthens the page by less
      const trois = await visible(p, lu); await p.setViewportSize({ width: 320, height: 640 });
      out.tourne = { voulu: lu[3], n, l0, l1, un, deux, trois, enfin: await pose(p, lu, 320) }; await p.context().close(); }
    if (["barre", "adresse"].some(fait)) {                          // one page held, without any gesture of the student
      const p = await page({ sans: true }), haute = () => p.evaluate(() => Math.round(document.getElementById("profile-bar").getBoundingClientRect().height));
      await ouvre(p, "#/accompagner", 0); if (fait("barre")) await p.tap("#profile-bar .pb-toggle");
      await auBout(p); const lu = await lire(p);
      if (fait("barre")) {                                          // a wish removed from the second page: the profile's bar, above the page, is read again and grows once back
        await part(p, "#/f/" + f); await p.waitForSelector(`#view [data-voeu="${f}"]`); const lache = await retient(p, /\/api\/voeux/); await p.$eval(`#view [data-voeu="${f}"]`, (e) => e.click());
        await p.waitForFunction((x) => !JSON.parse(localStorage.getItem("voeux")).includes(x), f); await va(p, "goBack"); await dessinee(p); const avant = [await pose(p, lu), await haute()], n = await lache();
        await p.waitForFunction(() => !document.getElementById("profile-bar").textContent.includes("lecture…")); out.barre = { voulu: lu[3], n, avant, apres: [await pose(p, lu), await haute()] };
      } else { await part(p, "#/calendrier"); await va(p, "goBack"); await dessinee(p); await pose(p, lu); }
      if (fait("adresse")) {                                        // an address typed over it, then a scroll without a gesture: the new page keeps its own place
        const tenu = await p.evaluate(() => document.documentElement.style.overflowAnchor); await p.evaluate(() => { document.getElementById("sr-status").textContent = "?"; location.hash = "#/chiffres"; }); await dessinee(p);
        const reste = await p.evaluate(() => document.documentElement.style.overflowAnchor); await p.evaluate(() => window.scrollBy(0, 300));
        await p.waitForFunction(() => scrollY > 100 && history.state && history.state.y === Math.round(scrollY), null, { timeout: IN.js ? 2500 : 12000 }).catch(() => 0); out.adresse = [tenu, reste, ...await p.evaluate(() => [Math.round(scrollY), history.state && history.state.y])]; }
      await p.context().close(); }
    if (fait("pli")) { const p = await page({ sans: true }); await ouvre(p, "#/f/" + f, 0);
      const s = p.locator("#view details:not([data-avant]):not([open]):not(.dd) > summary").filter({ visible: true }).nth(1); await s.evaluate((e) => e.scrollIntoView({ block: "start" })); await s.click(); await p.evaluate(() => window.scrollBy(0, -60)); await p.waitForTimeout(400);
      const lu = await p.evaluate(() => { const d = [...document.querySelectorAll("#view details[open]")].map((x) => [x, x.querySelector("summary").getBoundingClientRect().top]).filter(([, t]) => t >= 0 && t < 300).pop()[0]; const e = [...d.querySelectorAll("*")].filter((x) => !x.closest("summary") && !x.children.length && x.textContent.trim().length > 2 && x.getClientRects().length)[0], t = e.textContent.trim();
        return [e.tagName, t, [...document.querySelectorAll("#view " + e.tagName)].filter((z) => z.textContent.trim() === t).indexOf(e), Math.round(e.getBoundingClientRect().top)]; });
      const env = () => p.evaluate(() => [Object.keys(localStorage).sort(), Object.keys(sessionStorage).sort()]);
      const cles = await env(), un = p.envois.map((x) => x[0]); await part(p, "#/evolution/" + f); p.envois.length = 0;
      await va(p, "goBack"); await dessinee(p); await p.waitForTimeout(1200);
      out.pli = [lu[3], await p.evaluate(([q, t, n]) => { const e = [...document.querySelectorAll("#view " + q)].filter((z) => z.textContent.trim() === t)[n]; return e && !e.closest("details:not([open])") ? Math.round(e.getBoundingClientRect().top) : null; }, lu)];
      out.env = { avant: cles, apres: await env(), neufs: p.envois.map((x) => x[0]).filter((x) => !un.includes(x)), mesures: p.envois.filter((x) => x[0] === "/api/e").map((x) => x[1]) };
      // what never follows the page, or would ask the server: none of it is the mark; and no word of the page in the history
      await p.waitForTimeout(200);
      out.marques = await p.evaluate(() => { const v = document.getElementById("view"), x = (t) => `<p style="margin:0;height:30px">${t}</p>`;
        v.innerHTML = `<div style="position:sticky;top:0">${x("colle")}</div><div class="dd">${x("menu")}</div><div class="leaflet-container">${x("carte")}</div><div id="rt-d" style="height:40px;overflow:auto">${x("boîte")}${x("boîte 2")}</div><details data-avant="1" open><summary>demande</summary>${x("demandé")}</details>${x("répété")}${x("répété")}${x("le seul mot")}`;
        document.getElementById("rt-d").scrollTop = 20; window.scrollTo(0, 0); return reperes().map(([q, l, h, n]) => memes(q, l, h)[n].textContent); });
      out.mots = await p.evaluate(() => { window.dispatchEvent(new WheelEvent("wheel")); history.replaceState(null, ""); placeGarde(); return JSON.stringify(history.state); });
      await p.context().close(); }
  }
  await b.close(); process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, browser: bool = True):
        self.js, self.base, self.srv, self.mutant, self.partie, self.browser = APP.read_text(encoding="utf-8"), None, None, False, None, browser

    def pret(self) -> bool:
        return self.browser and DB.exists() and bool(shutil.which("node")) and nodefile.run(["node", "-e", "require('playwright')"], capture_output=True).returncode == 0

    def serveur(self) -> str:
        if self.base:
            return self.base
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"], cwd=str(ROOT))
        self.base = f"http://127.0.0.1:{port}"
        for _ in range(90):
            try:
                urllib.request.urlopen(self.base + "/readyz", timeout=2)
                return self.base
            except OSError:
                time.sleep(0.5)
        raise RuntimeError("the server did not start")

    def codes(self):
        import duckdb
        con = duckdb.connect(str(DB), read_only=True)
        last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        f = [r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND taux_acces_ens > 0 AND voe_tot > 500 ORDER BY hash(cod_aff_form) LIMIT 2", [last]).fetchall()]
        con.close()
        return f

    def navigue(self, quoi: str) -> dict:
        f = self.codes()
        trajets = [[f"/formation/{f[0]}", "#/profil"], ["/metier/MET.1", "#/calendrier"], ["/kit", "#/voeux"], ["/observatoire", "#/profil"], ["/diplomes", f"#/f/{f[1]}"], ["/calendrier", "#/voeux"]]
        data = {"base": self.serveur(), "quoi": quoi, "trajets": trajets[:2] if self.mutant else trajets, "code": f[0], "wait": 2500 if self.mutant else 12000, "js": self.js if self.mutant else None}
        r = nodefile.run(["node", "-e", PROG], input=json.dumps(data), capture_output=True, text=True, timeout=240)
        if r.returncode:
            raise RuntimeError(r.stderr[-700:])
        return {**json.loads(r.stdout), "code": f[0]}

    def place(self, quoi: str, trajets=()) -> dict:
        import duckdb
        con = duckdb.connect(str(DB), read_only=True)
        la = {r[0] for r in con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchall()}
        con.close()
        liste = [x for x in ("9200", "7596", "27523", "3341") if x in la]
        data = {"base": self.serveur(), "quoi": quoi, "trajets": trajets, "liste": liste, "partie": self.partie, "js": self.js if self.mutant else None}
        r = nodefile.run(["node", "-e", PLACE], input=json.dumps(data), capture_output=True, text=True, timeout=400)
        if r.returncode:
            raise RuntimeError(r.stderr[-700:])
        return json.loads(r.stdout)

    def ferme(self):
        if self.srv:
            self.srv.terminate()
            self.srv.wait(10)


@check("RB1 browser: « Retour » and « Suivant » from six pages with their own address: the page of the address, drawn once")
def rb1(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    o, bad = c.navigue("retours"), []
    for r in o["retours"]:
        if not r["un"] or r["deux"] == r["un"]:
            bad.append(f"{r['de']}: the journey did not start ({r['un'][:40]!r} / {r['deux'][:40]!r})")
        if r["trois"] != r["un"] or r["adr"] != r["de"]:
            bad.append(f"{r['de']}: « Retour » shows {r['trois'][:40]!r} at {r['adr']}, not {r['un'][:40]!r}")
        if r["quatre"] != r["deux"]:
            bad.append(f"{r['de']}: « Suivant » shows {r['quatre'][:40]!r}")
        if r["n"] != 3:
            bad.append(f"{r['de']}: {r['n']} drawings for 3 steps")
    return not bad and not o["errors"], f"{len(o['retours'])} journeys; errors {o['errors'][:2]}; problems {bad[:3]}"


@check("RB2 browser: the profile opened from a formation leads back to it, read for the student; nothing offered from elsewhere or once erased")
def rb2(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    c.dernier = o = c.navigue("profil")
    bad, lien = [], f"#/f/{o['code']}"
    if o["sansProfil"]:
        bad.append("offered before the profile is saved")
    if not o["apres"] or o["apres"][0] != lien or "Revenir à la formation" not in o["apres"][1] or o["apres"][2] < 44:
        bad.append(f"after saving: {o['apres']}")
    if not o.get("revenu") or o["revenu"][0] != lien or o["revenu"][1] == o["avant"] or "créez votre profil" in o["revenu"][1]:
        bad.append(f"the formation is not read for the profile: {str(o.get('revenu'))[:160]}")
    if o["ailleurs"] or not o["enPlace"] or o["efface"]:
        bad.append(f"from elsewhere {o['ailleurs']}, with a profile {o['enPlace']}, after erasing {o['efface']}")
    if o["absente"]:
        bad.append(f"a formation that does not exist is offered: {o['absente']}")
    if o["overflow"] > 0 or o["errors"]:
        bad.append(f"overflow {o['overflow']}, errors {o['errors'][:2]}")
    return not bad, f"button {o['apres']}; problems {bad[:3]}"


@check("RB3 browser: the formation left behind is neither stored nor sent")
def rb3(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    o = getattr(c, "dernier", None) or c.navigue("profil")
    vus = [r for r in o["reqs"] if "/api/e" not in r]                      # the page view of the formation itself, sent as before
    bad = ([f"stored in {o['cles'][:2]}"] if o["code"] in o["cles"][2] else []) + ([f"sent: {vus[0][:120]}"] if vus else [])
    return not bad, f"{len(o['cles'][0])} local keys, {len(o['cles'][1])} session keys; problems {bad}"


def places(o) -> list[str]:
    """The journeys whose text is not where it was, whose entry of the history was written meanwhile, or whose focus is not the title."""
    bad = [f"errors {o['errors'][:2]}"] if o["errors"] else []
    for t in o["trajets"]:
        nom = f"{t['de']} at {t['y']} {t['o'] or ''}"
        if not t["lu"]:
            bad.append(f"{nom}: nothing to read")
            continue
        h, vus = t["lu"][3], [(f["vite"], f["enfin"]) for f in t["fois"]]
        if len(vus) != t["voulu"] or any(v is None or abs(v - h) > 2 for x in vus for v in x) or t["retour"] is None or abs(t["retour"] - h) > 2:
            bad.append(f"{nom}: « {t['lu'][1][:30]} » at {h}, then {vus}, {t['retour']}")
        if t["suivant"] and (t["suivant"][1] is None or abs(t["suivant"][1] - t["suivant"][0]) > 2):
            bad.append(f"{nom}: forward {t['suivant']}")
        if any(f["etat"] != f["etat0"] or f["etat1"] != f["etat0"] for f in t["fois"]) or any(f"#{t['de'][1:]}" not in f["etat"] for f in t["fois"]):
            bad.append(f"{nom}: the entry was written while the page was put back: {[(f['etat0'][-90:], f['etat1'][-90:], f['etat'][-90:]) for f in t['fois']][:1]}")
        if any(f["focus"] != "H1" for f in t["fois"]):
            bad.append(f"{nom}: the focus on {[f['focus'] for f in t['fois']]}")
    return bad


@check("RB7 browser: back shows the same text at the same height, back after back, then forward, on eight pages of a small phone")
def rb7(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    f = "#/f/9200"
    # « Mon profil » is longer on the way back (the button to the formation, above): the same height in pixels names another text there
    t = [["#/profil", f, 900, {}, 1], [f, "#/evolution/9200", 1800, {}, 3], ["#/compare", f, 800, {}, 3], ["#/metiers/MET.1", "#/calendrier", 1500, {}, 1], ["#/carte", f, 2500, {}, 1],
         ["#/voeux", f, 1500, {}, 1], ["#/parcours", f, 1200, {}, 1], ["#/evolution/9200", f, 3000, {}, 1]]
    o = c.place("trajets", t[:1] if c.mutant else t)
    bad = places(o)
    return not bad, f"{len(o['trajets'])} pages; problems {bad[:3]}"


@check("RB8 browser: the same with late answers, with and without the browser's own hold of the scroll")
def rb8(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    f, lent = "#/f/9200", {"tard": 1200, "toutes": 400}
    t = [[f, "#/evolution/9200", 1800, {**lent, "sans": True}, 2], [f, "#/evolution/9200", 1800, lent, 3], [f, "#/voeux", 3600, {**lent, "sans": True}, 1],     # below Plan B, which comes late and grows above (its own text: RB9 « planb »)
         ["#/compare", f, 800, {**lent, "sans": True}, 2], ["#/voeux", f, 4000, lent, 1]]
    o = c.place("trajets", t[:1] if c.mutant else t)
    bad = places(o)
    return not bad, f"{len(o['trajets'])} journeys; problems {bad[:3]}"


@check("RB9 browser: the student's first move ends it, a fold left open is open again, nothing stored or sent, no word kept")
def rb9(c: Ctx):
    if not c.pret():
        return True, "skipped: no warehouse or no browser"
    o, bad = c.place("gestes"), []
    for k in ("molette", "sans geste"):
        g = o["gestes"].get(k)
        if g and (any(g[x] is None or abs(g[x] - g["attendu"]) > 3 for x in ("juste", "enfin")) or g["hold"]):
            bad.append(f"{k}: {g}")
    g = o["gestes"].get("chargement")
    if g and (not 100 < g["y1"] < 700 or abs(g["enfin"] - g["y1"]) > 60):
        bad.append(f"a page still loading: {g}")
    if o["gestes"].get("doigt", ["none", ""]) != ["none", ""]:
        bad.append(f"a finger on the screen does not end it: {o['gestes']['doigt']}")
    if "vite" in o:
        if o["bouge"][0][1] == o["bouge"][1][1]:
            bad.append("the late answer moved nothing")
        for k in ("vite", "tardif"):
            if (o[k][1] is None or abs(o[k][0] - o[k][1]) > 2):
                bad.append(f"{k} {o[k]}")
    loin = lambda v, h: v is None or abs(v - h) > 2  # noqa: E731
    if "planb" in o:
        g = o["planb"]
        if g["la"] or not g["n"]:
            bad.append(f"Plan B was already there: {g}")
        if loin(g["y1"], g["y"]) or loin(g["enfin"], g["voulu"]):
            bad.append(f"the place before Plan B comes, then its text: {g}")
    if "barre" in o:
        g = o["barre"]
        if not g["n"] or g["apres"][1] - g["avant"][1] < 10:
            bad.append(f"the profile's bar did not grow: {g}")
        if loin(g["avant"][0], g["voulu"]) or loin(g["apres"][0], g["voulu"]):
            bad.append(f"moved by the profile's bar: {g}")
    if "tourne" in o:
        g = o["tourne"]
        if not g["n"] or g["l0"] - g["l1"] < 300:
            bad.append(f"the phone turned does not shorten the page: {g}")
        if loin(g["un"], g["voulu"]) or any(g[x] is None or not 0 <= g[x] < 320 for x in ("deux", "trois")) or loin(g["enfin"], g["voulu"]):      # turned, the lines are cut elsewhere: on the screen
            bad.append(f"the phone turned: {g}")
    if "adresse" in o:
        tenu, reste, y, garde = o["adresse"]
        if tenu != "none" or reste or y < 100 or garde != y:
            bad.append(f"the page opened over a held one: {o['adresse']}")
    if "pli" in o:
        e = o["env"]
        if o["pli"][1] is None or abs(o["pli"][0] - o["pli"][1]) > 2:
            bad.append(f"fold {o['pli']}")
        if e["avant"] != e["apres"] or e["neufs"] or any(json.loads(x or "{}").get("t") != "view" for x in e["mesures"]) or len(e["mesures"]) > 1:
            bad.append(f"stored, asked or counted: {e}")
        if o["marques"] != ["le seul mot", "répété", "répété"]:
            bad.append(f"marks {o['marques']}")
        if any(m in o["mots"] for m in ("mot", "répété")) or '"r":[["P"' not in o["mots"]:
            bad.append(f"kept in the history: {o['mots'][:120]}")
    return not bad and not o["errors"], f"errors {o['errors'][:2]}; problems {bad[:3]}"


PAIRE = r"""
const vm = require("vm"), src = JSON.parse(require("fs").readFileSync(0, "utf8")), H = {}, T = []; let n = 0;
const location = { pathname: "/formation/1", href: "/formation/1" };
const ctx = { location, META: {}, route: () => { n++; vm.runInContext("routedPath = location.pathname", ctx); }, setTimeout: (f, ms) => T.push([f, ms]), window: { addEventListener: (e, f) => { H[e] = f; } } };
vm.createContext(ctx); vm.runInContext(src, ctx);
const va = (path, href) => { location.pathname = path; location.href = href; }, vu = () => { const x = n; n = 0; return x; }, out = {};
va("/", "/#/profil"); H.hashchange(); out.clic = vu();                                                     // « /#/… » opened by a link of the page
va("/formation/1", "/formation/1"); H.popstate(); H.hashchange(); out.paire = vu();                        // a browser may fire both
va("/", "/#/carte"); H.popstate(); out.suivant = vu();                                                     // Chromium: popstate alone
out.delais = T.map((t) => t[1]); T.splice(0).forEach(([f]) => f());
va("/", "/#/carte"); H.hashchange(); out.plusTard = vu();                                                  // a later tap to the same address
va("/", "/#/carte"); H.popstate(); out.ancre = vu();                                                       // popstate without a change of path
process.stdout.write(JSON.stringify(out));
"""


@check("RB6 one drawing when the browser fires both events, and a later tap to the same address still draws")
def rb6(c: Ctx):
    i = c.js.index("let routedPath = location.pathname")
    r = nodefile.run(["node", "-e", PAIRE], input=json.dumps(c.js[i:c.js.index("\n// audit 11, PR 10: entree.js hid", i)].replace("let routedPath", "var routedPath", 1)),
                     capture_output=True, text=True, timeout=30)
    if r.returncode:
        return False, r.stderr[-300:]
    o = json.loads(r.stdout)
    want = {"clic": 1, "paire": 1, "suivant": 1, "plusTard": 1, "ancre": 0}
    bad = [f"{k}: {o[k]} drawings, not {v}" for k, v in want.items() if o[k] != v]
    if any(not 50 <= d <= 400 for d in o["delais"]):
        bad.append(f"the marker's life {o['delais']}")
    return not bad, f"problems {bad}"


@check("RB4 wiring, wording, README, test, journal")
def rb4(c: Ctx):
    js, bad = c.js, []
    if js.count('addEventListener("popstate"') != 1 or js.count('addEventListener("hashchange"') != 1:
        bad.append("listeners")
    if 'href="#/f/${esc(pfOrigine)}">Revenir à la formation que vous regardiez</a>' not in js or r'/^\d{1,9}$/.test(routedF || "")' not in js:
        bad.append("the code is not checked and escaped")
    if re.search(r"(?:store|sessionStorage|localStorage)\.set(?:Item)?\([^)]*pfOrigine", js):
        bad.append("the origin is stored")
    # PR 7.1: a formation page with heights in fractions of a pixel slipped by one pixel at each « back » (RB8 on GitHub's browser)
    if "l.indexOf(e), dixieme(haut), pli]" not in js or "i: [k, n, dixieme(tip.getBoundingClientRect().top)]" not in js or "const dixieme = (x) => Math.round(x * 10) / 10;" not in js or "if (Math.abs(ecart) >= 0.5) window.scrollBy(0, ecart);" not in js:
        bad.append("the height is kept to the whole pixel")
    if "redteam_retour.py" not in (ROOT / "README.md").read_text(encoding="utf-8") or not (ROOT / "tests" / "test_retour.py").exists() or "« Retour »" not in memoire.texte():
        bad.append("README, test or journal")
    return not bad, f"problems {bad}"


def mutants(js):
    def m(a, b):
        assert js.count(a) == 1, (a, js.count(a))
        return js.replace(a, b)
    yield "RB1", "no popstate", m('window.addEventListener("popstate"', 'window.addEventListener("popstate-off"')
    yield "RB1", "drawn at every popstate", m("if (location.pathname !== routedPath && META)", "if (META)")
    yield "RB2", "the origin never kept", m('(/^\\d{1,9}$/.test(routedF || "") && $view.dataset.rendered !== "introuvable" ? routedF : pfOrigine)', "null")
    yield "RB2", "offered from anywhere", m(": pfOrigine) : null;\n  routedF", ": pfOrigine) : pfOrigine;\n  routedF")
    yield "RB2", "kept once erased", m("justSaved = false; pfOrigine = null; store", "justSaved = false; store")
    yield "RB2", "a page that does not exist offered", m(' && $view.dataset.rendered !== "introuvable"', "")
    yield "RB6", "drawn twice", m("if (!seen) route();", "route();")
    yield "RB6", "a later tap swallowed", m("setTimeout(() => { if (popHref === h) popHref = null; }, 300); ", "")
    yield "RB3", "stored", m('  routedF = a === "f" ? b : null;\n', '  routedF = a === "f" ? b : null;\n  if (pfOrigine) sessionStorage.setItem("pfOrigine", pfOrigine);\n')
    yield "RB7", "the same pixels, another text", m("la ? [t, i[2]] : vus[0] || [];", "la ? [t, i[2]] : [];")
    yield "RB7", "the title loses the focus", m("the profile's bar, above the page, comes and goes\n  return la;", "\n  return true;")
    yield "RB8", "late answers not followed", m("  if (vue) { vue.observe($view); vue.observe(document.body); }", "")
    yield "RB8", "the entry written while the page is put back", m("if (tenue || (charge && !charge.lu)) return;", "if (charge && !charge.lu) return;")
    yield "RB8", "the page before written in the entry", m("if (tenue || (charge && !charge.lu)) return;", "if (tenue) return;")
    yield "RB9 doigt", "a gesture never ends it", m("  for (const ev of gestes) window.addEventListener(ev, geste, { passive: true });\n", "")
    yield "RB9 molette", "the browser's own hold never given back", m('html.style.overflowAnchor = ""; ', "")
    yield "RB9 sans geste", "a scroll without a gesture is fought", m("  if (tenue) tenue.defile();", "  if (tenue) ;")
    yield "RB9 chargement", "taken back from a page still loading", m("charge.lu = true; routeBackTo = routeBackI = null;", "charge.lu = true;")
    yield "RB9 vite", "a link tapped just after a scroll", m('if (e.target.closest && e.target.closest("a[href]")) placeGarde();', "")
    yield "RB9 vite", "a late answer not kept", m('if (typeof ResizeObserver === "function") new ResizeObserver(placeSuit).observe($view);', "")
    yield "RB9 plan B", "the top of the page until the text comes", m("y === null ? 0 : y - window.scrollY;", "0;")
    yield "RB9 barre", "the profile's bar moves the text", m(" vue.observe(document.body);", "")
    yield "RB9 tourne", "the phone turned ends it", m("html.scrollHeight === long && ", "")
    yield "RB9 adresse", "the hold of the page before kept", m("  if (tenue) tenue.fini();\n", "")
    yield "RB9 pli", "the fold stays closed", m("    if (pli) for (let d", "    if (pli && i) for (let d")
    yield "RB9 pli", "a box scrolled by itself", m("x.scrollTop > 0 || s.position", "s.position")
    yield "RB9 pli", "a bar that sticks", m('(s.position === "sticky" && (s.top !== "auto" || s.bottom !== "auto"))', "false")
    yield "RB9 pli", "a fold that asks the server", m('".leaflet-container, .dd, [data-avant], #vx-completer-plus"', '".leaflet-container, .dd"')
    yield "RB9 pli", "the map and the menus", m('".leaflet-container, .dd, [data-avant], #vx-completer-plus"', '"[data-avant], #vx-completer-plus"')
    yield "RB9 pli", "a text said twice first", m("pris.sort((x, y) => y.seul - x.seul).splice(3)", "pris.splice(3)")
    yield "RB9 pli", "the words kept", m("r: [e.tagName, t.length, h, l", "r: [e.tagName, t.length, t, l")
    yield "RB9 pli", "a measure sent", m("  const seq = routeSeq, debut = Date.now(),", '  track("action", { a: "retour" }); const seq = routeSeq, debut = Date.now(),')
    yield "RB4", "a height kept to the whole pixel", m("l.indexOf(e), dixieme(haut), pli]", "l.indexOf(e), Math.round(haut), pli]")
    yield "RB4", "a gap of a pixel left", m("if (Math.abs(ecart) >= 0.5)", "if (Math.abs(ecart) >= 1)")
    yield "RB4", "unescaped", m('href="#/f/${esc(pfOrigine)}"', 'href="#/f/${pfOrigine}"')


@check("RB5 mutation test, in the browser: every seeded bug is caught by the check it targets")
def rb5(c: Ctx):
    by, missed, n, propre = {f.__name__.upper(): f for f in CHECKS}, [], 0, c.js
    tous = list(mutants(propre))                                           # every anchor is read, with or without a browser
    if not c.pret():
        tous = [x for x in tous if x[0] in ("RB4", "RB6")]
    try:
        for cible, nom, js in tous:
            cible, _, c.partie = cible.partition(" ")
            n, c.js, c.mutant, c.dernier = n + 1, js, True, None
            try:
                ok = by[cible](c)[0]
            except Exception:  # noqa: BLE001
                ok = False
            if ok:
                missed.append(f"{cible} {c.partie} {nom}")
    finally:
        c.js, c.mutant, c.dernier, c.partie = propre, False, None, None
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}" + ("" if c.pret() else "; the others skipped: no warehouse or no browser")


def run(checks: set | None = None, browser: bool = True) -> list[dict]:
    c, out = Ctx(browser), []
    try:
        for fn in CHECKS:
            if checks and fn.__name__.upper() not in checks:
                continue
            t = time.time()
            try:
                ok, detail = fn(c)
            except Exception as e:  # noqa: BLE001
                ok, detail = False, f"error {type(e).__name__}: {str(e)[:500]}"
            out.append({"ok": bool(ok), "check": fn.check_name, "detail": f"{detail} ({time.time() - t:.1f} s)"})
    finally:
        c.ferme()
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run({x.strip().upper() for x in a.checks.split(",") if x.strip()})
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
