// ---- lot 1 UI: the current tab is marked (aria-current) in both menus; "Plus" opens the other pages ----
// R1 (owner, 2026-11-11): the tabs follow the student's journey. Explorer ("home") holds the list, the map, the jobs and every
// formation page; "Mon profil" holds the profile, "Où je me situe", "Je me réoriente" and the seconde/première page.
const TAB_OF = { info: "info", s: "home", recherche: "home", f: "home", evolution: "home", parcours: "profil", profil: "profil", classe: "profil", metiers: "home", voeux: "voeux",
  carte: "home", compare: "compare", specialites: "chiffres", qualite: "chiffres", glossaire: "glossaire", stats: "stats",
  comprendre: "chiffres", selectivite: "chiffres", observatoire: "chiffres", reorientation: "profil", chiffres: "chiffres",
  calendrier: "calendrier", accompagner: "accompagner", premiere: "profil", liste: "liste", guide: "voeux", projet: "voeux",
  "portes-ouvertes": "calendrier", transfert: "voeux", kit: "accompagner", "apres-juin": "calendrier", diplome: "home", lps: "home", diplomes: "home", academie: "home", academies: "home", "une-page": "voeux", "metiers-apres": "home", interets: "home" };
const COMP_TABS = ["compare", "chiffres", "glossaire"];   // "Comprendre" on a wide screen (PR T7: the five pages behind « chiffres »)
const MORE_TABS = [...COMP_TABS, "accompagner", "aide"];                                                   // "Plus" on a phone
function markTab(tab) {
  document.querySelectorAll("[data-tab]").forEach((el) => {
    if (el.dataset.tab === tab) el.setAttribute("aria-current", "page"); else el.removeAttribute("aria-current");
  });
  for (const [b, m, tabs] of [["more-btn", "more-menu", MORE_TABS], ["comp-btn", "comp-menu", COMP_TABS]]) {
    const btn = document.getElementById(b), menu = document.getElementById(m);
    if (btn) { btn.classList.toggle("current", tabs.includes(tab)); btn.setAttribute("aria-expanded", "false"); }
    if (menu) menu.hidden = true;
  }
}
// both menus open on a click, close on Escape (focus back on their button) and on a click elsewhere
for (const [b, m] of [["more-btn", "more-menu"], ["comp-btn", "comp-menu"]]) {
  const btn = document.getElementById(b), menu = document.getElementById(m);
  if (!btn || !menu) continue;
  btn.onclick = (e) => { e.stopPropagation(); menu.hidden = !menu.hidden; btn.setAttribute("aria-expanded", String(!menu.hidden)); };
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !menu.hidden) { menu.hidden = true; btn.setAttribute("aria-expanded", "false"); btn.focus(); } });
  document.addEventListener("click", (e) => { if (!menu.hidden && (!menu.contains(e.target) || e.target.closest("a"))) { menu.hidden = true; btn.setAttribute("aria-expanded", "false"); } });
}

// ---- router ----------------------------------------------------------------
const ROUTE_NAME = { lps: "diplome", academie: "diplome", academies: "diplome", info: "info", s: "search", recherche: "search", f: "fiche", evolution: "evolution", compare: "compare", specialites: "specialites",
  qualite: "qualite", parcours: "parcours", stats: "stats", glossaire: "glossaire", voeux: "voeux", metiers: "metiers", carte: "carte",
  comprendre: "comprendre", selectivite: "selectivite", observatoire: "observatoire", reorientation: "reorientation", chiffres: "chiffres",
  calendrier: "calendrier", accompagner: "accompagner", premiere: "premiere", liste: "liste", profil: "profil", guide: "guide", projet: "projet",
  "portes-ouvertes": "portesouvertes", transfert: "transfert", kit: "kit", "apres-juin": "apresjuin", diplome: "diplome", diplomes: "diplome", "une-page": "unepage", "metiers-apres": "metiersapres", interets: "interets" };
// Sprint 17: a formation or job opened at its indexable address (/formation/<code>, /metier/<id>) is the same view as its
// hash route; once the visitor navigates inside the app, the address goes back to "/#/…" so links stay the usual ones.
function pathRoute(pathname, hash) {
  if (hash && hash !== "#") return null;
  const f = /^\/formation\/(\d{1,9})\/?$/.exec(pathname);
  if (f) return `/f/${f[1]}`;
  const m = /^\/metier\/(MET\.\d{1,6})\/?$/.exec(pathname);
  if (m) return `/metiers/${m[1]}`;
  if (/^\/observatoire\/?$/.test(pathname)) return "/observatoire";                     // owner, 2026-11-20: indexable
  const dp = /^\/diplome\/([a-z0-9-]{1,120})\/([a-z0-9-]{1,120})\/?$/.exec(pathname);       // owner, 2026-12-05: one page per diploma
  if (dp) return `/diplome/${dp[1]}/${dp[2]}`;
  if (/^\/diplomes\/?$/.test(pathname)) return "/diplomes";
  if (/^\/lps\/?$/.test(pathname)) return "/lps";                                             // audit 11, PR 8: every LPS, by académie
  const ac = /^\/academie\/([a-z0-9-]{1,120})\/?$/.exec(pathname);                             // sprint 10: one page per académie
  if (ac) return `/academie/${ac[1]}`;
  if (/^\/academies\/?$/.test(pathname)) return "/academies";
  if (/^\/kit\/?$/.test(pathname)) return "/kit";                                       // PR T9 (owner, 2026-12-03): the public kit
  const sp = /^\/(calendrier|portes-ouvertes|accompagner|premiere|apres-juin)\/?$/.exec(pathname);   // P0-10: seasonal SSR guides
  if (sp) return `/${sp[1]}`;
  const i = /^\/(a-propos|contact|mentions-legales|confidentialite|accessibilite|aide|nos-chiffres|robustesse|robustesse-technique)\/?$/.exec(pathname);   // sprint Q1, Q4
  if (i) return `/info/${i[1]}`;
  return null;
}
// Sprint 17 (Codex): when the app cannot load its data (a crawler that may not fetch /api/, a network error), the
// server-rendered summary of an indexable page stays readable: the error is shown above it, never in its place.
// sprint A4 (owner, 2026-12-06): a page that does not exist says so in its heading and offers the search (the twin of
// seo.not_found_body, which the server answers with a 404 for an unknown address); never the home drawn in its place
function viewIntrouvable(what) {
  $view.innerHTML = `<div class="card nf-card" data-introuvable><h1>Page introuvable</h1>
    <p>${esc(what || "Cette adresse ne mène à aucune page de SupCompass.")}</p>
    <p>Le lien est peut-être incomplet, ou la page n’existe plus.</p>
    <form class="nf-search" role="search" aria-label="Rechercher une formation"><label for="nf-q">Chercher une formation</label>
      <div class="lyc-row"><input id="nf-q" type="search" autocomplete="off" placeholder="ex. BTS NDRC, licence de droit, kiné"><button type="submit">Rechercher</button></div></form>
    <p class="liens-rang"><a href="#/metiers">Chercher un métier</a> · <a href="#/">Retour à l’accueil</a></p></div>`;
  $view.dataset.rendered = "introuvable";
  const form = $view.querySelector(".nf-search");
  form.onsubmit = (ev) => { ev.preventDefault(); const q = form.querySelector("input").value.trim().slice(0, 200); location.hash = q ? `#/s/${encodeURIComponent(q)}` : "#/carte"; };
}
// elite red team of A4: only the object an address names (a formation, a job, a diploma, an information page) makes the whole
// page « introuvable »; a missing sub-request (a comparator code) never does. The server's own 404 sentence is kept (nfServer)
const NF_WHAT = { f: "Cette formation n'existe pas ou n'est plus publiée par le ministère.", evolution: "Cette formation n'existe pas ou n'est plus publiée par le ministère.",
  metier: "Ce métier n'est pas dans le catalogue de SupCompass.", metiers: "Ce métier n'est pas dans le catalogue de SupCompass.",
  diplome: "Ce diplôme n'a pas de page dans la dernière campagne publiée.", academie: "Cette académie n'a pas de page sur SupCompass.", info: "Cette page d'information n'existe pas." };
// plan, step 5: every page that could not be read says so with « Réessayer » (one listener: the button reads the page again)
const errBox = (e) => `<div class="warn" role="alert">${esc(e.message)} <button type="button" data-err-retry>Réessayer</button></div>`;
document.addEventListener("click", (ev) => { const b = ev.target.closest && ev.target.closest("[data-err-retry]"); if (b) (META ? route() : boot()); });
let nfServer = "", routedOnce = false;
function showError(e, a) {
  if (e && (e.status === 404 || e.status === 422) && NF_WHAT[a]) return viewIntrouvable(nfServer || NF_WHAT[a]);
  const kept = $view.querySelector("[data-seo]");
  const warn = `<div class="warn">${esc(e.message)} <button type="button" id="err-retry">Réessayer</button></div>`;
  if (kept) { $view.querySelectorAll(":scope > .warn").forEach((w) => w.remove()); kept.insertAdjacentHTML("beforebegin", warn); }
  else $view.innerHTML = `<h1>Page indisponible</h1>${warn}`;          // R8: every page has one h1
  const btn = document.getElementById("err-retry");
  if (btn) btn.onclick = () => (META ? route() : boot());
}
// a link cut by a messenger ("%E0%A4%A") must not break the router: the segment is kept as it is (sprint 22 review)
function safeDecode(x) { try { return decodeURIComponent(x); } catch (_) { return x; } }
// ---- R8 (owner, 2026-11-12): accessibility of the single-page app (WCAG 2.1 AA) ----
// After each navigation: the tab title names the page (2.4.2), a polite status line says which page opened (4.1.3), and the
// keyboard focus moves to the page's heading (2.4.3), never on the first load. <main> itself is no live region (it would read
// whole pages aloud). Every horizontally scrolling table can be reached and scrolled with the keyboard (2.1.1).
let a11yFirst = true;
function a11yAfterRoute() {
  fraisFill();                                                       // sprint A1: the fee marks of the page just drawn; never awaited
  listePerdue();                                                     // a list changed at the keyboard whose page cannot be read: from its top
  const i = (routeBackTo !== null || routeBackI) && retour(routeBackTo, routeBackR, routeBackI, a11yFirst);   // back / forward: where the student was (U9), the same texts held there; the « i » left for its method, under the keyboard
  const h = $view.querySelector("h1");
  // audit 8 (second pass): a heading may name the page more fully for the tab (a formation page: the formation, then the lycée)
  const name = h ? (h.dataset.title || h.textContent).replace(/\s+/g, " ").trim() : "";
  // audit 11, PR 8: on the page a search engine opened, the server's title stays (the app's own dropped the town and the rate)
  if (!(a11yFirst && pathRoute(location.pathname, location.hash))) document.title = name ? `${name} — SupCompass` : HOME_TITLE;
  if (listeArrive()) return;                          // a list changed at the keyboard: the student stays on it
  if (a11yFirst) { a11yFirst = false; return; }
  const st = document.getElementById("sr-status");
  if (st) st.textContent = name ? `Page : ${name}` : "Page chargée";
  if (i) return;
  // sprint 5, PR 5.2: the page is drawn in several steps, so a tap may already have opened one of its fields: the student keeps it
  const act = document.activeElement;
  const champ = !$view.querySelector("[data-arrivee]") && act && act.matches && $view.contains(act) && act.matches("input, select, textarea");
  // a field the page itself focused (« Du métier aux formations » on a computer) does not keep the student from the link they opened
  if (routeDe && (!champ || (act.dataset.pose && charge && charge.geste === (gardeFocus.geste || 0))) && retourSurLien(routeDe)) return;
  if (champ) return;
  const target = $view.querySelector("[data-arrivee]") || h || $view;      // the section the link named, else the page's heading
  if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
  target.focus({ preventScroll: true });
  if (routeDe) retourAttendu(routeDe, target);
}
// sprint 10 (RGAA 5.4): what a table is called: the nearest heading (or fold's title) before it, never one of another fold, without
// the letter of its « i », cut between two words
function a11yNom(el) {
  for (let box = el.closest(".card, section, details"); box; box = box.parentElement && box.parentElement.closest(".card, section, details")) {
    const h = [...box.querySelectorAll("h1, h2, h3, h4, summary")].filter((x) => (el.compareDocumentPosition(x) & 2)
      && (!x.closest("details") || x.closest("details").contains(el))).pop();
    if (!h) continue;
    const c = h.cloneNode(true);
    c.querySelectorAll("button").forEach((x) => x.remove());
    const t = c.textContent.replace(/\s+/g, " ").trim();
    if (t) return t.length <= 80 ? t : `${t.slice(0, 80).replace(/[\s,;:·(]+\S*$/, "")}…`;
  }
  return "";
}
function a11yScrollRegions(root) {
  root.querySelectorAll(".scroll:not([tabindex])").forEach((el) => {
    const head = a11yNom(el);
    el.setAttribute("tabindex", "0");
    el.setAttribute("role", "region");
    let base = head ? `Tableau : ${head}` : "Tableau";
    const deja = root.querySelector(`.scroll[aria-label="${CSS.escape(base)}"]`), fold = deja && el.closest("details");
    const sujet = fold && !fold.contains(deja) ? a11yNom(fold) : "";      // « Voir les 2 autres », a second time on the page: of which diploma
    if (sujet) base += ` : ${sujet}`;
    let name = base, k = 1;                                              // every region of the page has its own name
    while (root.querySelector(`.scroll[aria-label="${CSS.escape(name)}"]`)) name = `${base} (${++k})`;
    el.setAttribute("aria-label", name);
  });
  a11yTables(root);
}
// sprint 10 (RGAA 5.4, 5.6, 5.7): one rule for every table, whatever page drew it: each header says whether it heads its column or its
// row, the first cell of a row heads it (a screen reader going down a column then says the formation), and the table has a name
function a11yTables(root) {
  root.querySelectorAll("th:not([scope])").forEach((th) => th.setAttribute("scope", th.parentElement.querySelector("td") ? "row" : "col"));
  root.querySelectorAll("tr > td:first-child:not([role]):not(:only-child)").forEach((td) => {
    if (td.colSpan === 1 && td.textContent.trim()) td.setAttribute("role", "rowheader");
  });
  root.querySelectorAll("table:not([aria-label]):not([aria-labelledby])").forEach((t) => {
    if (t.caption) return;
    const box = t.closest(".scroll[aria-label]"), name = box ? box.getAttribute("aria-label").replace(/^Tableau( : )?/, "") : a11yNom(t);
    if (name) t.setAttribute("aria-label", name);
  });
  // « ↗ » alone says nothing to a screen reader; an attribute changes no text, seen or copied
  root.querySelectorAll('a[target="_blank"]:not([aria-description])').forEach((a) => {
    if (!/nouvel onglet/i.test(`${a.textContent} ${a.title} ${a.getAttribute("aria-label")}`)) a.setAttribute("aria-description", "S'ouvre dans un nouvel onglet");
  });
}
if (typeof MutationObserver !== "undefined") new MutationObserver(() => a11yScrollRegions($view)).observe($view, { childList: true, subtree: true });
// the skip link focuses <main> (its "#view" target would otherwise be read as a route)
document.querySelector(".skip")?.addEventListener("click", (e) => { e.preventDefault(); $view.focus(); });
// a long explanation was cut on a small phone: the bubble is drawn by the style sheet, where a finger cannot scroll it. On a phone
// it opens as a real panel over the page: it scrolls, and « Fermer », a tap elsewhere, Escape or a new page closes it (iOS gives a tapped button no focus,
// so the tap itself is read)
// owner, 29 December 2026: the « i » of a method opens it everywhere, computer and keyboard too: a bubble cannot hold the link to the whole method
const TIP_LONG = 600;
const methodeLien = (k) => `<a href="#/glossaire/methode-${esc(k)}">Lire la méthode complète</a>`;
function tipPlace() {                                    // on a computer the panel takes the bubble's place, whole on the screen
  const el = document.getElementById("tip-panneau");
  if (!el || narrow()) return;
  const r = el.tipDe.getBoundingClientRect(), h = el.offsetHeight, bas = r.bottom + 5, haut = r.top - 5 - h;
  el.style.left = `${Math.max(12, Math.min(r.left + (r.width - el.offsetWidth) / 2, document.documentElement.clientWidth - el.offsetWidth - 12)) + window.scrollX}px`;
  el.style.top = `${(bas + h > window.innerHeight && haut > 0 ? haut : bas) + window.scrollY}px`;
}
window.addEventListener("resize", tipPlace);
function tipPanneau(tip) {
  const old = document.getElementById("tip-panneau"), meme = old && old.tipDe === tip;
  if (old) {
    const dedans = old.contains(document.activeElement);
    old.remove(); old.tipDe.classList.remove("tip-ouvert");
    // the page was drawn again under the panel (a slow answer): the same « i » of the new page
    const t = old.tipDe.isConnected ? old.tipDe : [...$view.querySelectorAll(".tip")].find((x) => x.dataset.tip === old.tipDe.dataset.tip) || old.tipDe;
    if (dedans && t.isConnected) t.focus({ preventScroll: true });
    else if (dedans) gardeFocus(null, ["h1"], "", false);
    if (t.matches(":hover, :focus")) t.classList.add("tip-off");        // closed: the cut bubble must not take the panel's place
  }
  if (!tip || meme) return;
  tip.classList.remove("tip-off");
  // shorter, but cut all the same: a very enlarged text, a very small window
  const coupee = () => parseFloat(getComputedStyle(tip, "::after").top) < 0;
  const cle = tip.dataset.methode;
  if (!cle && (!narrow() || ((tip.dataset.tip || "").length <= TIP_LONG && !coupee()))) return;
  const el = document.createElement("div");
  el.id = "tip-panneau"; el.className = "tip-panneau no-print"; el.setAttribute("role", "dialog"); el.setAttribute("aria-label", "Explication"); el.tipDe = tip;
  el.innerHTML = `<div class="tip-texte" tabindex="0">${esc(tip.dataset.tip)}</div>${cle ? methodeLien(cle) : ""}<button type="button">Fermer</button>`;
  el.querySelector("button").onclick = () => tipPanneau(null);
  if (cle) el.querySelector("a").addEventListener("click", () => tipGarde(tip));
  tip.classList.add("tip-ouvert");
  document.body.appendChild(el);
  tipPlace();
  el.firstChild.focus({ preventScroll: true });          // the arrows scroll the text, Tab goes to « Fermer »; closed, the button has the focus back
}
// the « i » left for its method, kept in this entry of the history: its key, its rank, its height on the screen
const dixieme = (x) => Math.round(x * 10) / 10;      // a height kept to the whole pixel slipped by one pixel at each « back »
const tipsDe = (k) => [...$view.querySelectorAll(".tip")].filter((t) => t.dataset.methode === k);
function tipGarde(tip) {
  const k = tip.dataset.methode, n = tipsDe(k).indexOf(tip);
  if (n >= 0) try { history.replaceState({ ...(history.state || {}), i: [k, n, dixieme(tip.getBoundingClientRect().top)] }, ""); } catch (e) { /* ignore */ }
}
// what the student has on the screen, kept in this entry of the history beside `y`: a height in pixels names another text once an answer
// (Plan B, a rate...) has lengthened the page above. Three texts from the top of the screen: their tag, length, number (never the words),
// rank among the same ones, height on the screen, and 1 inside a fold. A text the page holds once comes first; fewer on the screen: the
// nearest above. Then the folds left open on the screen (2). Never a text that does not follow the page: a bar that sticks, a box
// scrolled by itself, a menu, the map; nor a fold that asks the server when it opens
const REPERES = "h1,h2,h3,h4,p,li,tr,dt,dd,summary,label,a,button";
const nombre = (t) => { let h = 5381; for (let k = 0; k < t.length; k++) h = (h * 33 ^ t.charCodeAt(k)) >>> 0; return h; };
const memes = (q, l, h) => [...$view.getElementsByTagName(q)].filter((e) => e.textContent.length === l && nombre(e.textContent) === h);
const pliDe = (e) => { const s = e.closest("summary"); return (s ? s.parentElement.parentElement : e).closest("details"); };      // the fold that hides it when closed
const enVue = (e) => e.getClientRects().length > 0 && (!e.checkVisibility || e.checkVisibility());
function reperes() {
  const suit = (e) => {
    if (e.closest(".leaflet-container, .dd, [data-avant], #vx-completer-plus")) return false;
    for (let x = e; x && x !== $view; x = x.parentElement) { const s = getComputedStyle(x); if (x.scrollTop > 0 || s.position === "fixed" || (s.position === "sticky" && (s.top !== "auto" || s.bottom !== "auto"))) return false; }
    return enVue(e) && !!e.textContent.trim();
  };
  const tous = [...$view.querySelectorAll(REPERES)].map((e) => [e, e.getBoundingClientRect()]).filter(([, r]) => r.height > 0 && r.top < window.innerHeight);
  const ici = tous.filter(([, r]) => r.top >= 0).sort((x, y) => x[1].top - y[1].top), pris = [];
  const prend = (e, haut, pli) => { const t = e.textContent, h = nombre(t), l = memes(e.tagName, t.length, h); pris.push({ e, seul: l.length === 1, r: [e.tagName, t.length, h, l.indexOf(e), dixieme(haut), pli] }); };
  const audessus = tous.filter(([, r]) => r.top < 0).sort((x, y) => y[1].top - x[1].top);
  for (const [e, r] of [...ici, ...audessus]) {
    if (pris.length === 6 || (r.top < 0 && pris.length > 2)) break;
    if (!pris.some((p) => p.e.contains(e) || e.contains(p.e)) && suit(e)) prend(e, r.top, pliDe(e) ? 1 : 0);
  }
  pris.sort((x, y) => y.seul - x.seul).splice(3);
  for (const [e, r] of ici) if (e.tagName === "SUMMARY" && e.parentElement.open && pris.length < 9 && suit(e)) prend(e, r.top, 2);
  return pris.map((p) => p.r);
}
// back, forward: the « i » left for its method, else the first of these texts the page holds, is put again at the same height, and held
// there while late answers move the page; without any of them yet, the same `y`. Meanwhile the browser's own hold (`overflow-anchor`,
// which Safari lacks) is off, two would add up, and nothing is saved: the entry keeps what the student left, back after back. The first
// gesture of the student ends it and forgets the « i », and so does a scroll that is not ours (a screen reader, the top of an iPhone);
// Alt + arrow does not
let tenue = null;                                    // the place being held
function retour(y, textes, i, muet) {                // muet: the first page loaded, whose focus never moves. Returns whether the « i » has the focus
  const seq = routeSeq, debut = Date.now(), html = document.documentElement;
  let pose = 0, long = 0;
  const montre = (e, pli) => {
    if (!e) return false;
    if (pli) for (let d = pli === 2 ? e.closest("details") : pliDe(e); d; d = d.parentElement.closest("details")) d.open = true;
    return enVue(e);
  };
  const vise = () => {
    if (seq !== routeSeq) return false;
    const t = i && tipsDe(i[0])[i[1]], la = montre(t, 1);
    const vus = textes.map(([q, l, h, n, haut, pli]) => [memes(q, l, h)[n], haut, pli]).filter(([e, , pli]) => montre(e, pli));
    const [e, haut] = la ? [t, i[2]] : vus[0] || [];
    const ecart = e ? e.getBoundingClientRect().top - haut : y === null ? 0 : y - window.scrollY;
    if (Math.abs(ecart) >= 0.5) window.scrollBy(0, ecart);
    pose = window.scrollY; long = html.scrollHeight;
    if (la && !muet && document.activeElement !== t && Date.now() - debut < 4000) { t.classList.add("tip-off"); t.focus({ preventScroll: true }); }
    return la;
  };
  const vue = typeof ResizeObserver === "function" ? new ResizeObserver(vise) : null, gestes = ["wheel", "touchstart", "pointerdown", "click", "keydown"];
  const fini = () => { tenue = null; html.style.overflowAnchor = ""; if (vue) vue.disconnect(); for (const ev of gestes) window.removeEventListener(ev, geste); };
  const lache = () => { fini(); if (i) try { history.replaceState({ ...(history.state || {}), i: null }, ""); } catch (_) { /* ignore */ } };
  const geste = (e) => {
    if ((e.altKey || e.metaKey) && /^(Alt|Meta|ArrowLeft|ArrowRight|\[|\])$/.test(e.key)) return;   // back and forward by the keyboard, on a Mac too
    lache();
  };
  for (const ev of gestes) window.addEventListener(ev, geste, { passive: true });
  html.style.overflowAnchor = "none";
  // a scroll that comes with another length of the page is the browser's own (the phone turned): the text is put back just after
  tenue = { fini, defile: () => { if (html.scrollHeight === long && Math.abs(window.scrollY - pose) > 2) lache(); } };
  const la = vise();
  if (vue) { vue.observe($view); vue.observe(document.body); }      // the body too: the profile's bar, above the page, comes and goes
  return la;
}
// January 2027: « Mes vœux » drawn again by a gesture made on it (a vœu added, removed). For a moment the page is only « Lecture de votre liste… », then its
// cards come one by one, some above the student. The browser cuts `scrollY` to the short page, and only some put it back (Chromium 158 does, 141 does
// not): the student was left near the top, or at the very end of the page. The same `scrollY` here, whatever the order and the delay of the answers;
// once an element has the focus (`gardeFocus`, then Tab), that element at the same height. Until the student scrolls or presses another control
function tientPlace(y) {
  tenue?.fini();
  const seq = routeSeq, racine = document.documentElement, cause = window.event;      // cause: the press that draws the page again, still on its way to the window
  let sur = null, haut = 0, pose = y, long = 0, tab = false;
  const vise = () => {
    if (routeSeq !== seq) return;
    const ecart = sur && sur.isConnected && enVue(sur) ? sur.getBoundingClientRect().top - haut : y - window.scrollY;
    if (ecart > 0.4 || ecart < -0.4) window.scrollBy(0, ecart);
    pose = window.scrollY; long = racine.scrollHeight;
    if (sur) y = pose;
  };
  const suit = (e) => { sur = e; haut = e.getBoundingClientRect().top; y = pose = window.scrollY; long = racine.scrollHeight; };
  const vue = typeof ResizeObserver === "function" ? new ResizeObserver(vise) : null, appuis = ["wheel", "touchstart", "pointerdown", "click", "keydown"];
  const fini = () => { tenue = gardeFocus.place = null; racine.style.overflowAnchor = ""; if (vue) vue.disconnect(); for (const ev of appuis) window.removeEventListener(ev, appui); };
  const appui = (e) => {
    if (e === cause) return;
    if (e.key === "Tab") {                             // the next control takes the place of the one before, once the browser has shown it
      tab = true;
      return requestAnimationFrame(() => { tab = false; const x = document.activeElement; if (seq === routeSeq && x && $view.contains(x)) suit(x); });
    }
    // a second press on a button that is gone, a key that scrolls nothing: the place is kept
    const vide = e.type !== "wheel" && !(e.target.closest && e.target.closest("a,button,summary,label,input,select,textarea"));
    if (e.key ? /^(Enter|Shift|Control|Alt|Meta)$/.test(e.key) && vide : vide) return;
    fini();
  };
  for (const ev of appuis) window.addEventListener(ev, appui, { passive: true });
  racine.style.overflowAnchor = "none";
  tenue = gardeFocus.place = { fini, vise, suit, posee: () => Math.abs(window.scrollY - y) < 2, defile: () => { if (!tab && racine.scrollHeight === long && Math.abs(window.scrollY - pose) > 2) fini(); } };
  if (vue) for (const x of [$view, document.body]) vue.observe(x);
}
// the phone turned: its wide screen has the bubble again, and turned back, the panel
if (typeof matchMedia === "function") matchMedia("(max-width: 720px)").addEventListener?.("change", () => {
  const el = document.getElementById("tip-panneau"), t = el && el.tipDe;
  tipPanneau(null);
  if (t) t.classList.remove("tip-off");                  // only the text being read: one the student closed stays closed
  const lu = document.activeElement;
  if (narrow() && lu && lu.matches(".tip:not(.tip-off)")) tipPanneau(lu);
});
document.addEventListener("click", (e) => { const t = e.target.closest && e.target.closest(".tip"); if (t) tipPanneau(t); });
for (const ev of ["pointerdown", "focusin"]) document.addEventListener(ev, (e) => {
  const el = document.getElementById("tip-panneau");
  if (el && !el.contains(e.target) && !el.tipDe.contains(e.target)) tipPanneau(null);
});
// a tooltip can be dismissed with Escape (1.4.13), and comes back when the pointer or the focus leaves it
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") document.querySelectorAll(".tip:hover, .tip:focus").forEach((t) => t.classList.add("tip-off"));
  if (e.key === "Escape") tipPanneau(null);
  const el = document.getElementById("tip-panneau"), x = e.target;
  // a key held on « Fermer » opened the panel again
  if (e.key === "Enter" && e.repeat && x.closest && x.closest(".tip, #tip-panneau")) e.preventDefault();
  // the panel is at the end of the page: Tab leaves it from its button, as if the panel stood there; Shift+Tab goes back to the button
  if (e.key === "Tab" && el && x.parentNode === el && (e.shiftKey ? x === el.firstChild : x === el.lastChild)) {
    if (e.shiftKey) e.preventDefault();
    tipPanneau(null);
  }
});
// on a computer the pointer that comes back shows it again (on a phone the panel that goes away says « mouseover » too)
document.addEventListener("mouseover", (e) => {
  const t = !narrow() && e.target.closest && e.target.closest(".tip-off");
  if (t && !(e.relatedTarget && t.contains(e.relatedTarget))) t.classList.remove("tip-off");
});
// the window left and found again also says « focusout »: a text closed on a button that still has the focus stays closed
for (const ev of ["focusout", "mouseout"]) document.addEventListener(ev, (e) => {
  if (e.target.classList && e.target.classList.contains("tip") && e.target !== document.activeElement) e.target.classList.remove("tip-off");
});

// each navigation gets its own number: a route that finishes after the student has left it (a slow
// answer) must not move the focus, announce a page or show an error over the current one (Codex)
let routeSeq = 0;
let routedF = null, pfOrigine = null;      // the formation on screen; the one « Mon profil » was opened from
// scroll (audit, 2026-11-23): the page is one document, so a new route kept the previous page's scroll position (Mes vœux
// opened 3,400 px down, « Je me réoriente » under its own title). Each history entry now remembers its own position in its
// state: a NEW entry (a link, a typed address) opens at the top; back / forward, or the same page drawn again, returns to
// where the student was. Red team U9.
if ("scrollRestoration" in history) history.scrollRestoration = "manual";
const savedY = () => (history.state && Number.isFinite(history.state.y) ? history.state.y : null);
// audit 14: the link that opened a page, kept beside the scroll position of the page it was on (this tab's history only, never sent): going
// back, the keyboard and the screen reader are on that link again, not on the title far above the restored place
// (review, 29 December) only the last thing done on that page counts: left by the menu, scrolled since, or opened in a new tab, no link is kept
const lienOuvert = () => { const s = history.state, d = s && s.de; return d && typeof d.href === "string" && d.y === s.y ? d : null; };
// the fold it is in, told by a number of its title (never the words): while the page fills, the same rank alone named a link of another fold, opened for nothing
// without its words for a screen reader: « Détail » of a card says there what it holds, and an answer that comes late adds to it
const pliMot = (x) => { const d = pliDe(x), s = d && d.querySelector("summary"); return s ? nombre([...s.childNodes].filter((n) => !(n.matches && n.matches(".sr-only"))).map((n) => n.textContent).join("")) : 0; };
const memesLiens = (href, pli) => [...$view.querySelectorAll("a[href]")].filter((x) => x.getAttribute("href") === href && pliMot(x) === pli);      // compared, never put in a selector
document.addEventListener("click", (e) => {
  const l = e.target && e.target.closest && !(e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) ? e.target.closest('#view a[href^="#/"]:not([target])') : null;
  const s = { ...(history.state || {}) }, href = l && l.getAttribute("href"), y = Math.round(window.scrollY);
  if (!l && !s.de) return;
  delete s.de;
  if (l) { s.y = y; const pli = pliMot(l); s.de = { href, y, n: memesLiens(href, pli).indexOf(l), pli }; }
  try { history.replaceState(s, ""); } catch (_) { /* old browser */ }
}, true);
// That very link (a page links a formation several times). The page is put back at its place by `retour`: nothing is scrolled here. The fold
// it was in is opened again first (its texts may come late, and `retour` is not called for a text inside a closed fold). False: not on the
// screen (yet), nothing moved.
function retourSurLien(de) {
  const x = memesLiens(de.href, de.pli)[de.n];
  if (!x) return false;
  for (let d = x.closest("details:not([open])"); d; d = d.parentElement.closest("details:not([open])")) d.open = true;
  const r = x.getBoundingClientRect();
  if (!r.height || r.bottom <= 0 || r.top >= window.innerHeight) return false;
  x.focus({ preventScroll: true });
  return document.activeElement === x;
}
// « Mes vœux » fills its cards after its heading: the link is waited for, five seconds at most, as long as the student does nothing
function retourAttendu(de, pose) {
  const fin = Date.now() + 5000, stop = () => { clearInterval(t); GESTES.forEach((k) => window.removeEventListener(k, stop, true)); }, GESTES = ["keydown", "pointerdown", "wheel", "touchstart", "hashchange"];
  const t = setInterval(() => { if (Date.now() > fin || document.activeElement !== pose || retourSurLien(de)) stop(); }, 200);
  GESTES.forEach((k) => window.addEventListener(k, stop, true));
}
let scrollSave = 0, routeBackTo = null, routeBackR = [], routeBackI = null, routeDe = null;   // the place, its texts (`reperes`), the « i » left for its method: restored by a11yAfterRoute, which only the route still current reaches
let premiereAdresse = location.href;                // the page this tab opened on, or was reloaded on
let charge = null;                                   // the page being loaded: the student's gestures so far, the page it replaces, and « lu » once the student scrolls in it
function placeGarde() {                              // never what the student did not choose: the page before, a place being put back, a page cut short (`posee`)
  clearTimeout(scrollSave);
  if (!tenue?.posee?.())
    if (tenue || (charge && !charge.lu)) return;
  if (!routedOnce && !window.scrollY) return;      // nothing drawn yet: the top of « Chargement… » is no place to come back to (a link to a section would stay there)
  try { history.replaceState({ ...(history.state || {}), y: Math.round(window.scrollY), r: reperes() }, ""); } catch (e) { /* ignore */ }
}
const placeSuit = () => { const ici = location.href; clearTimeout(scrollSave); scrollSave = setTimeout(() => { if (location.href === ici) placeGarde(); }, 100); };
window.addEventListener("scroll", () => {
  if (tenue) tenue.defile();
  // a student who already scrolls in the page still loading is not taken back to the old place (at an end of the page, it only got shorter)
  else if (charge && (gardeFocus.geste || 0) !== charge.geste && $view.firstElementChild !== charge.de && window.scrollY > 0
    && window.scrollY < document.documentElement.scrollHeight - window.innerHeight - 1) { charge.lu = true; routeBackTo = routeBackI = null; }
  placeSuit();
}, { passive: true });
window.addEventListener("click", (e) => { if (e.target.closest && e.target.closest("a[href]")) placeGarde(); }, true);      // before a link opens its page: what is on the screen at that moment
if (typeof ResizeObserver === "function") new ResizeObserver(placeSuit).observe($view);      // a late answer moves the texts without any scroll
// sprint A4 (owner, 2026-12-06): « D'où viennent ces chiffres ? » in the SAME place on every page that shows figures (the shell's
// #trust, between the page and the footer: a page that redraws itself never loses it): the source (the ministry), the campaigns
// (META.years), « la fiche Parcoursup fait foi », and the page that explains our figures. Our words, no figure of its own.
const TRUST_PAGES = new Set(["f", "carte", "s", "recherche", "voeux", "parcours", "compare", "evolution", "reorientation", "diplome",
  "diplomes", "selectivite", "comprendre", "observatoire", "specialites", "qualite", "liste", "premiere", "chiffres", "une-page"]);   // job pages and open days have other sources
function trustHtml() {
  const y = metaYears(), last = y.length ? Math.max(...y) : null;
  return `<p><strong>D'où viennent ces chiffres ?</strong> Du ministère de l'Enseignement supérieur : les données publiques de Parcoursup${yearsSpan() ? `, campagnes ${esc(yearsSpan())}` : ""}${last ? ` (la dernière publiée : ${esc(last)})` : ""}.
    Les chiffres officiels sont repris tels quels ; ceux que SupCompass calcule sont marqués « estimation ». La fiche Parcoursup de chaque formation fait foi.
    <a href="#/info/nos-chiffres">Nos chiffres et ceux de Parcoursup</a></p>`;
}
function setTrust(a) {
  const el = document.getElementById("trust");
  if (!el) return;
  const on = TRUST_PAGES.has(a || "") && typeof META !== "undefined" && !!META;
  if (on && !el.innerHTML) el.innerHTML = trustHtml();
  el.hidden = !on;
}
async function route() {
  tipPanneau(null);      // a help panel left open belongs to the page before
  const seq = ++routeSeq, encore = location.href === premiereAdresse;
  if (listeVers.part && listeVers.part.href !== location.href) listeVers.part = null;      // a link or « Retour » while a choice was loading
  if (location.pathname !== "/" && location.hash && location.hash !== "#") history.replaceState(null, "", "/" + location.hash);
  // plan, step 5: « #/carte?q=droit » (typed or pasted) stayed on « Chargement… » for ever: the page's own guards read the bare
  // address. The words after « ?q= » become a search; anything else pasted after a page's address leaves it
  routedPath = location.pathname;
  const qi = location.hash.startsWith("#/") ? location.hash.indexOf("?") : -1;
  if (qi > 0) {
    const bare = location.hash.slice(0, qi), words = /^#\/carte\/?$/.test(bare) ? (new URLSearchParams(location.hash.slice(qi + 1)).get("q") || "").trim().slice(0, 200) : "";
    history.replaceState(history.state, "", words ? `#/s/${encodeURIComponent(words)}` : bare);
  }
  const backTo = savedY();
  // « back » before a reloaded page was drawn: this one is announced and has the focus, it is not the first page. The same page drawn again
  // (another tab changed the list) still is
  if (encore) premiereAdresse = location.href; else if (backTo !== null) a11yFirst = false;
  clearTimeout(scrollSave);
  if (tenue) tenue.fini();
  charge = { geste: gardeFocus.geste || 0, de: $view.firstElementChild };
  routeBackTo = backTo;
  routeDe = lienOuvert();
  routeBackR = history.state && Array.isArray(history.state.r) ? history.state.r : [];
  routeBackI = history.state && Array.isArray(history.state.i) ? history.state.i : null;
  if (backTo === null) window.scrollTo(0, 0);
  if (!pathRoute(location.pathname, location.hash)) document.title = HOME_TITLE;
  // Split before decoding: a pasted fiche URL is one %2F-encoded segment.
  // audit 8 fourth pass: text pasted after a page's address (« #/parcours?x=1 ») is not part of it; the app's own links encode « ? »
  const [, a, b, c] = (pathRoute(location.pathname, location.hash) || location.hash.slice(1).split("?")[0] || "/").split("/").map(safeDecode);
  if (a === "f" && fusion(b) !== b) return location.replace(`#/f/${fusion(b)}`);          // the other number of a formation opens it, counted once
  if (a !== "transfert") transfertGarde();      // the transfer page is left: its unread content leaves the tab's storage
  trackView(ROUTE_NAME[a] || "home", a === "f" ? b : null);
  // January 2027, sprint 2: « Mon profil » opened from a formation page offers the way back to it (this tab's memory only: never
  // stored, never sent, gone with a reload, so with the end of a shared session)
  pfOrigine = a === "profil" ? (/^\d{1,9}$/.test(routedF || "") && $view.dataset.rendered !== "introuvable" ? routedF : pfOrigine) : null;
  routedF = a === "f" ? b : null;
  // every navigation invalidates the render marker: only the view that sets it again may still be
  // filled by a late async answer (the lycée suggestion of a search, found in review)
  delete $view.dataset.rendered;
  markTab(a === "info" && b === "aide" ? "aide" : TAB_OF[a] || "home");                  // Q4: the help page has its own menu link
  profileBar.render(!a && !pathRoute(location.pathname, location.hash) ? "accueil" : TAB_OF[a] || "home");   // Q5: the home itself
  setTrust(a === "info" ? "" : a);
  // the server's 404 sentence, read on the FIRST route only (audit 8: a later route kept the previous page's sentence, and a job
  // that does not exist said « Cette formation n'existe pas »)
  { const nf = routedOnce ? null : $view.querySelector("[data-introuvable] p"); nfServer = nf ? nf.textContent.trim() : ""; routedOnce = true; }
  try {
    await routeView(a, b, c);
  } catch (e) {
    if (seq === routeSeq) showError(e, a);
  }
  // a page that does not exist shows no source block
  if (seq === routeSeq && $view.dataset.rendered === "introuvable") { setTrust(""); markTab(""); }
  nfServer = "";
  if (seq === routeSeq) a11yAfterRoute();
  if (seq === routeSeq) { charge = null; placeSuit(); }
}
// audit 8 eighth pass (speed): the owner's dashboard (stats.js) loads on #/stats only, never on a student's page; its address
// carries the same ?v= fingerprint as app.js (read from this script's own tag, set by the server's shell)
const APP_SRC = (document.currentScript && document.currentScript.src) || "";
let statsJsP = null;
function loadStatsJs() {
  if (typeof viewStats === "function") return Promise.resolve();
  if (!statsJsP) statsJsP = new Promise((ok, ko) => {
    const el = document.createElement("script");
    const v = (APP_SRC.match(/[?&]v=([0-9a-f]+)/) || [])[1];
    el.src = `/static/stats.js${v ? `?v=${v}` : ""}`;
    el.onload = () => ok();
    el.onerror = () => { statsJsP = null; ko(new Error("Le tableau de bord n'a pas pu se charger.")); };
    document.body.appendChild(el);
  });
  return statsJsP;
}
async function routeView(a, b, c) {
  {
    // Codex (PR 243): a tap elsewhere while stats.js downloads must not draw the dashboard (or its token form) over that page
    if (a === "stats") { const seq = routeSeq; await loadStatsJs(); if (seq !== routeSeq) return; return await viewStats(b); }
    if (a === "s") return await viewSearch(b || "", c || "");
    if (a === "recherche") return viewRecherche(b || "");
    // audit 8 eighth pass: a formation code is digits; anything else is « Page introuvable » at once, never an API call
    if (a === "f") return /^\d{1,9}$/.test(b || "") ? await viewFormation(b, c) : viewIntrouvable();
    if (a === "evolution") return await viewEvolution(b);
    if (a === "compare") return await viewCompare();
    if (a === "specialites") return await viewSpecialites(b, c);
    if (a === "qualite") return await viewQualite(b || "");
    if (a === "parcours") return await viewParcours();
    if (a === "profil") return await viewProfil(b);
    if (a === "classe") return telephone() ? viewClasse() : classeOuvre();
    if (a === "voeux") return await viewVoeux();
    if (a === "carte") return await viewCarte(b || "", c || "");
    if (a === "chiffres") return viewChiffres();
    if (a === "interets") return await viewInterets();
    if (a === "comprendre") return await viewComprendre();
    if (a === "selectivite") return await viewSelectivite(b || "", c || "");
    if (a === "observatoire") return await viewObservatoire();
    if (a === "reorientation") return await viewReorientation(b || "", c || "");
    if (a === "calendrier") return await viewCalendrier();
    if (a === "accompagner") return viewAccompagner();
    if (a === "premiere") return await viewPremiere();
    if (a === "liste") return await viewListe(b || "", c || "");
    if (a === "transfert") return await viewTransfert(b || "");
    if (a === "kit") return await viewKit();
    if (a === "diplome") return await viewDiplome(b || "", c || "");
    if (a === "diplomes") return await viewDiplomes();
    if (a === "lps") return await viewLps();
    if (a === "academie" || a === "academies") return await viewAcademie(a === "academie" ? b || "" : "");
    if (a === "guide") return await viewGuide();
    if (a === "projet") return await viewProjet(b || "");
    if (a === "une-page") return await viewUnePage();
    if (a === "portes-ouvertes") return await viewPortesOuvertes();
    if (a === "apres-juin") return await viewApresJuin();
    if (a === "metiers") return await viewMetiers(b || "", c || "");
    if (a === "metiers-apres") return await viewMetiersApres(b || "");
    if (a === "glossaire") return viewGlossaire(b || "");
    if (a === "info") return await viewInfo(b || "", c || "");
    // sprint A4: an address the app does not know (a cut link, an old page) says so; only the empty address is the home
    if (a) return viewIntrouvable();
    if (!location.hash && location.pathname !== "/" && location.pathname !== "/index.html") {
      const srv = $view.querySelector("[data-introuvable] p");                       // the server's own 404 sentence, kept
      return viewIntrouvable(srv ? srv.textContent : "");
    }
    return await viewSearch("");
  }
}

// Contacts (owner, 2026-12-18): every e-mail address and phone number a page prints (fiches, jury reports, ranking criteria,
// open days, help page) is a link: a phone calls (tel:, international form), an address opens the mail app with a subject and a
// text already written, naming the page's formation. Inside a link, a button, a field or the student's own text: left as is.
const CT_RE = /([\p{L}\p{N}_.+-]+@[\p{L}\p{N}_-]+(?:\.[\p{L}\p{N}_-]+)+)|((?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d))/gu;
// A phone number never starts right after a digit. Said here, not by a lookbehind in the pattern: an iPhone before iOS 16.4 cannot read one, and
// refuses the whole script with it (red team redteam_navigateurs.py). The search starts again one character further, as the pattern would
function ctTrouve(v) {
  const out = [];
  for (let m = CT_RE.exec(v); m; m = CT_RE.exec(v)) {
    if (m[2] && /\d/.test(v.charAt(m.index - 1))) CT_RE.lastIndex = m.index + 1;
    else out.push(m);
  }
  return out;
}
const CT_SKIP = "a,button,input,textarea,select,option,script,style,svg,code,pre,[contenteditable],[data-ct-non]";
function ctTitre() {
  const h = document.querySelector("#view h1, main h1, h1");
  return h ? (h.dataset.title || h.textContent).replace(/\s+/g, " ").trim().slice(0, 140) : "";   // the formation page: « formation · établissement »
}
function ctMailto(addr) {
  const t = ctTitre();
  const subject = t ? `Question sur « ${t} »` : "Question sur votre formation";
  const body = `Bonjour,\n\nJe m'intéresse ${t ? `à « ${t} »` : "à votre formation"} et j'ai une question :\n\n\n\nMerci d'avance pour votre réponse.\nCordialement,\n`;
  return `mailto:${addr}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}
function ctTel(n) {
  const d = n.replace(/\D/g, "");
  return `tel:+33${d.startsWith("33") ? d.slice(2) : d.slice(1)}`;
}
// sprint 10 (30 December 2026): on a phone a line began with « : » or « % », ended with « « », or cut « 20 » from « places ». The space there
// becomes non-breaking in the texts the page draws, before the screen shows them: `front/` keeps its ordinary spaces. Never an attribute, a field,
// a drawing, nor what only a screen reader reads. The server's pages follow the same rule (`seo.insec`). « en 2026 128 lycéens » is two numbers
const NB_SKIP = ".sr-only,script,style,textarea,select,option,svg,code,pre,[contenteditable],[data-ct-non]";
const NB_VITE = /[ \n\t][:;?!»%€↗]|«[ \n\t]|\d[ \n\t]+[\dkmhapevcfbljs]/;      // most texts are refused here
const insecTxt = (s) => s.replace(/[ \n\t]+(?=[:;?!»%€↗])/g, "\u00a0").replace(/«[ \n\t]+/g, "«\u00a0")
  .replace(/(^|[^\d.,])(\d{1,3}(?: \d{3})+)(?!\d)/g, (m, a, n) => a + n.replace(/ /g, "\u00a0"))
  .replace(/(\d)[ \n\t]+(?=(?:km|m²|min|h|kg|pts?|points?|ans?|mois|euros?|places?|candidats?|formations?|vœux?|admis|bacheliers?|lycéens?|jours?|semaines?|heures?)(?![\p{L}\d]))/gu, "$1\u00a0");
function insecNode(n) {
  const v = n.nodeValue;
  if (!NB_VITE.test(v) || !n.parentElement || n.parentElement.closest(NB_SKIP)) return;
  const s = insecTxt(v);
  if (s !== v) n.nodeValue = s;      // the observer reads what is added, never a text that changes: no loop
}
function contactLinks(root) {
  if (!root) return;
  if (root.nodeType === 3) { insecNode(root); ctNode(root); return; }
  if (root.nodeType !== 1 || root.closest(NB_SKIP)) return;
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const todo = [];
  for (let n = w.nextNode(); n; n = w.nextNode()) { insecNode(n); if (/@|\d\d/.test(n.nodeValue)) todo.push(n); }
  todo.forEach(ctNode);
}
function ctNode(n) {
  const v = n.nodeValue, p = n.parentElement;
  if (!p || p.closest(CT_SKIP)) return;
  const trouves = ctTrouve(v);
  if (!trouves.length) return;
  const frag = document.createDocumentFragment();
  let last = 0;
  for (const m of trouves) {
    if (m.index > last) frag.appendChild(document.createTextNode(v.slice(last, m.index)));
    const a = document.createElement("a");
    a.className = "ct-link";
    a.textContent = m[0];
    if (m[1]) { a.href = ctMailto(m[1]); a.setAttribute("aria-label", `Écrire à ${m[1]}`); }
    else { a.href = ctTel(m[2]); a.setAttribute("aria-label", `Appeler le ${m[2]}`); }
    frag.appendChild(a);
    last = m.index + m[0].length;
  }
  if (last < v.length) frag.appendChild(document.createTextNode(v.slice(last)));
  n.replaceWith(frag);
}
new MutationObserver((ms) => { for (const m of ms) m.addedNodes.forEach(contactLinks); })
  .observe(document.body, { childList: true, subtree: true });
contactLinks(document.body);

// January 2027, sprint 2 (audit 13: « Retour » changed the address, not the page): from a page with its own address (/formation/<code>,
// /metier/<id>, /kit) a click opens « /#/… » in the same document; going back changes the path, which fires popstate only
let routedPath = location.pathname, popHref = null;                  // the path last drawn; the address popstate has just drawn
window.addEventListener("hashchange", () => { const seen = popHref === location.href; popHref = null; if (!seen) route(); });
window.addEventListener("popstate", () => { if (location.pathname !== routedPath && META) { const h = popHref = location.href; setTimeout(() => { if (popHref === h) popHref = null; }, 300); route(); } });   // hashchange, when the browser fires it too, follows at once: a later tap to the same address must draw
// audit 11, PR 10: entree.js hid the server's home behind « Chargement… » for an address « #/… »; from here the app speaks
function arrivee() {
  if (!document.documentElement.classList.contains("arrive")) return;
  $view.innerHTML = '<p class="muted small">Chargement…</p>';
  document.documentElement.classList.remove("arrive");
}
async function boot() {
  try { META = await api("/api/meta"); } catch (e) { arrivee(); showError(e); return; }
  arrivee();
  basket.render(); voeux.render(); route();
}
// sprint 4: the last line that runs says so to entree.js, which then never speaks on a page the server wrote; a late start clears it
document.documentElement.dataset.app = "1";
if (document.getElementById("entree-dit")) document.getElementById("entree-dit").remove();
boot();
