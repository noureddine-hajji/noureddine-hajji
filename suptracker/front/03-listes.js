// ---- comparator basket (per-viewer convenience only) -----------------------
// audit 10, PR 8: a browser that refuses to store (private window, locked school computer, full storage) made « Ajouter à mes vœux »
// do nothing and say nothing: one message, said at once, closed by the student
const STOCKAGE_KO = "Votre navigateur empêche SupCompass d'enregistrer : votre liste et votre profil ne seront pas gardés. Sortez de la navigation privée, ou essayez un autre navigateur.";
function stockageKo() {
  if (typeof document === "undefined" || document.getElementById("stock-ko")) return;
  const el = document.createElement("div");
  el.id = "stock-ko"; el.className = "warn stock-ko no-print"; el.setAttribute("role", "alert");
  el.innerHTML = `<span>${esc(STOCKAGE_KO)}</span> <button type="button">Fermer</button>`;
  el.querySelector("button").onclick = () => el.remove();
  document.body.appendChild(el);
}
function garder(k, v) { try { lsStore().setItem(k, JSON.stringify(v)); return true; } catch (_) { stockageKo(); return false; } }
// owner, 2026-12-25 (« je souhaite que les fiches fusionnent »): two numbers of one formation are one formation. Every number read from the
// browser's lists, a link or an address goes through `fusion` (META.fusions: {other number: the formation's}, carte_suivie.lieux)
const fusion = (c) => { const f = (META && META.fusions) || {}; return Object.prototype.hasOwnProperty.call(f, c) ? f[c] : c; };
const codesPropres = (v, max) => [...new Set((Array.isArray(v) ? v : []).filter((c) => typeof c === "string" && /^\d{1,9}$/.test(c)).map(fusion))].slice(0, max);
const basket = {
  // audit 10, PR 8: stored data is never trusted (one damaged value stopped every page)
  get() { try { return codesPropres(JSON.parse(lsStore().getItem("basket")), 6); } catch (_) { return []; } },
  set(v) { garder("basket", v); this.nomme({}); this.render(); },
  // owner, 2026-12-30: a formation no longer published is told by its title, which the site no longer has: kept beside the list, in this
  // browser, for the formations of the list only
  noms() { try { return Object.fromEntries(Object.entries(JSON.parse(lsStore().getItem("basketNoms"))).filter(([, n]) => typeof n === "string" && n)); } catch (_) { return {}; } },
  nomme(neufs) {
    const n = { ...this.noms(), ...neufs }, v = Object.fromEntries(this.get().filter((c) => n[c]).map((c) => [c, String(n[c]).slice(0, 300)]));
    try { Object.keys(v).length ? lsStore().setItem("basketNoms", JSON.stringify(v)) : lsStore().removeItem("basketNoms"); } catch (_) { /* its number is said instead */ }
  },
  toggle(cod) { const b = this.get(); const i = b.indexOf(cod); i >= 0 ? b.splice(i, 1) : b.length < 6 && b.push(cod); this.set(b); },
  render() { const n = this.get().length; document.querySelectorAll('[data-count="basket"]').forEach((el) => { el.textContent = n; el.hidden = n === 0 && !!el.closest(".tabbar"); }); },
};

// ---- sprint 11 "Mes vœux": the list stays in this browser (codes only) ------
// step 10 (audit 9, accessibility 1): a redraw removes the button just pressed; the keyboard focus goes back to the same button, else
// to a heading, and the change is said in the live region. `done`: what the redraw returns; `sels`: where the focus may go, in order.
function gardeFocus(done, sels, msg, bouge = true) {     // bouge = false: the caller scrolls the page itself
  const geste = gardeFocus.geste;
  return Promise.resolve(done).then(() => {
    const st = document.getElementById("sr-status"), on = document.activeElement;
    if (msg && st) st.textContent = msg;
    if (on && on !== document.body && on.isConnected) return;          // the student is already somewhere else: never moved
    const to = sels.map((q) => (typeof q === "function" ? q() : $view.querySelector(q))).find((x) => x && !x.disabled);
    if (!to) return;
    if (!/^(BUTTON|A|INPUT|SELECT|SUMMARY)$/.test(to.tagName) && !to.hasAttribute("tabindex")) to.setAttribute("tabindex", "-1");
    if (gardeFocus.place) gardeFocus.place.vise();                      // « Mes vœux » drawn again: the student back at their place first
    to.focus({ preventScroll: true });
    // audit 10, PR 9: after « Retirer » the focused heading was above the screen: brought back only when it is out of it
    const r = to.getBoundingClientRect();
    const hors = r.bottom < 0 || r.top > window.innerHeight, coupe = r.top < 0 && r.height < window.innerHeight;     // coupe: a title half out of the screen
    if (bouge && geste === gardeFocus.geste && (hors || coupe)) to.scrollIntoView({ block: !hors ? "nearest" : gardeFocus.clavier && r.height > window.innerHeight ? "start" : "center" });      // at the keyboard, taller than the screen (a vœu stacked on a phone): from its top
    if (gardeFocus.place) gardeFocus.place.suit(to);                    // then held there while its other cards come
  });
}
// a student who scrolled while a slow answer came keeps the place they scrolled to
for (const ev of ["wheel", "touchmove", "pointerdown", "keydown"]) window.addEventListener(ev, (e) => {
  // Space scrolls the page too, except where it presses a button, a link or writes in a field
  const espace = e.key === " " && !(e.target.closest && e.target.closest("a,button,summary,input,select,textarea,[role=button]"));
  if (e.key && !espace && !/^(Page(Up|Down)|Home|End|Arrow(Up|Down))$/.test(e.key)) return;
  gardeFocus.geste = (gardeFocus.geste || 0) + 1;
}, { passive: true });
// January 2027 (the audit replayed the site at the keyboard): was the last gesture a key? With a mouse or a finger, a gesture that did not move the
// focus still does not (`auClavier`): on a page that still fills, the browser holds the focused element in place, and the page jumped
for (const ev of ["keydown", "pointerdown"]) window.addEventListener(ev, (e) => {
  gardeFocus.clavier = e.type === "keydown";
  if (e.type === "keydown" && pfLetter(e, Date.now() - listeVers.lettre < PF_TYPING)) listeVers.lettre = Date.now();
}, { capture: true, passive: true });
const auClavier = (...sels) => (gardeFocus.clavier ? sels : []);      // the places given to gardeFocus: none, the change is only said
// A list that opens another page of the same kind (« Session », « Type de diplôme »...). With a mouse or a finger, a new page, as ever. At
// the keyboard each arrow is a choice: the student stays on the list, at the same height, the address replaces the one before, and the
// choice is said with the list's own words. An arrow waits a moment (a key held asked for every page on its way), a letter as long as on
// « Mon profil » (« Paris » is one choice); a newer choice always wins over an answer still on its way
const LISTE_PAUSE = 350;
function listeVers(sel, adresse) {
  if (!gardeFocus.clavier) { location.hash = adresse; return; }
  listeAttend(sel);
  if (listeVers.part) { routeSeq++; delete $view.dataset.rendered; }     // the page asked by the choice before is never drawn
  const ici = location.href, arme = (ms) => { clearTimeout(listeVers.attente); listeVers.attente = setTimeout(ouvre, ms); };
  const ouvre = () => {
    // a page drawn again meanwhile (« Comparer » answered) has the same list, without the choice
    const l = sel.isConnected ? sel : document.getElementById(sel.id);
    const reste = Date.now() - listeVers.presse < 2000 ? 50 : listeVers.lettre + PF_TYPING - Date.now();
    if (location.href === ici && l && reste > 0) return arme(reste);
    listeVers.quitte = null;
    if (location.href !== ici || !l) return;                             // the student left the page meanwhile
    if (l !== sel) l.value = sel.value;
    listeOuvre(l, adresse);
  };
  arme(LISTE_PAUSE);
  listeVers.quitte = (x) => { if (x === sel) { listeVers.lettre = 0; arme(0); } };
}
// 2024 on the list, the figures of 2025 under it: until the page comes the list says « Chargement… » (style.css), and what is around it, the
// other lists aside, is marked as out of date. The page drawn again takes both away
function listeAttend(sel) {
  const l = sel.closest("label");
  l.dataset.attend = "";
  for (let x = l; x !== $view; x = x.parentElement) for (const f of x.parentElement.children) if (f !== x && f.tagName !== "LABEL") f.setAttribute("aria-busy", "true");
}
listeVers.lettre = listeVers.presse = 0;
listeVers.part = null;                               // the choice whose page is being read
listeVers.quitte = null;                             // a choice still waiting: what to do when the student leaves its list
// the list left, its choice is made: opened at once, the focus moved and the press under way ended (its click must find its target)
document.addEventListener("focusout", (e) => { if (listeVers.quitte) listeVers.quitte(e.target); });
for (const ev of ["pointerdown", "pointerup", "pointercancel"]) window.addEventListener(ev, () => { listeVers.presse = ev === "pointerdown" ? Date.now() : 0; }, { capture: true, passive: true });
function listeOuvre(sel, adresse) {
  const l = sel.closest("label"), avant = listeVers.part ? listeVers.part.avant : [history.state, location.href];
  listeAttend(sel);                                  // a page drawn again since the choice
  // what `retour` holds in place while the page fills: the control the student has gone to (its fold open), else the label of the list. Then the folds
  // opened since the choice, only to be opened again (2)
  const plis = listeVers.part ? listeVers.part.plis : new Set();
  const repere = (x) => { const t = x.textContent, h = nombre(t); return [x.tagName, t.length, h, memes(x.tagName, t.length, h).indexOf(x), dixieme(x.getBoundingClientRect().top), pliDe(x) ? 1 : 0]; };
  const place = () => { const x = document.activeElement; return { y: Math.round(window.scrollY), r: [...[...(x !== sel && x !== $view && $view.contains(x) ? [x] : []), l].map(repere),
    ...[...plis].filter((d) => d.isConnected && d.open).map((d) => [...repere(d.querySelector("summary")).slice(0, 5), 2])] }; };
  const { i, de, ...etat } = history.state || {};                        // neither the link nor the « i » this entry had left
  history.replaceState({ ...etat, ...place() }, "", `/${adresse}`);
  const p = listeVers.part = { href: location.href, avant, id: sel.id, ou: marqueDe(document.activeElement), dit: `${l.firstChild.textContent.trim()} : ${sel.selectedOptions[0].textContent.trim()}`,
    // the student goes on in the page while the answer comes: the new page takes the place they are at, not the one they left
    plis, suit: () => { if (l.isConnected) ({ y: routeBackTo, r: routeBackR } = place()); } };
  setTimeout(() => { if (listeVers.part === p) dire("Chargement…"); }, 1000);      // a slow answer: the page still shows the choice before
  route();
}
// a control found again on the page that comes: its id, else what it carries or says (without the figures, which change with the year), and its rank
const marqueDe = (x) => { const c = cleDe(x); return [x.tagName, c, memesCles(x.tagName, c).indexOf(x)]; };
const cleDe = (x) => x.id || JSON.stringify([x.tagName, x.name, Object.keys(x.dataset).length ? { ...x.dataset } : (x.getAttribute("aria-label") || x.textContent).replace(/[\d\s,.]+/g, " ")]);
const memesCles = (q, c) => [...$view.getElementsByTagName(q)].filter((e) => cleDe(e) === c);
// Tab pressed before the answer: the page that comes gives the focus back to that control
document.addEventListener("focusin", (e) => { if (listeVers.part && $view.contains(e.target)) { listeVers.part.ou = marqueDe(e.target); listeVers.part.suit(); } });
document.addEventListener("toggle", (e) => { if (listeVers.part && $view.contains(e.target) && e.target.querySelector(":scope > summary")) { listeVers.part.plis.add(e.target); listeVers.part.suit(); } }, true);
document.addEventListener("scroll", () => { if (listeVers.part) listeVers.part.suit(); }, { passive: true });
// the page of the choice cannot be read, the list is gone: its message is read from the top, like any other page. « Retour » must then lead to
// the choice before it, not out of the page
function listePerdue() {
  const p = listeVers.part;
  if (!p || document.getElementById(p.id)) return;
  listeVers.part = routeBackTo = routeBackI = null;
  history.replaceState(p.avant[0], "", p.avant[1]);
  history.pushState(null, "", p.href);
  window.scrollTo(0, 0);
}
// the page has come: true when the student is on it where they were: on the list, or on the control they had gone to (`retour` has opened its fold again)
function listeArrive() {
  const p = listeVers.part;
  listeVers.part = null;
  if (!p) return false;
  const sel = document.getElementById(p.id), [tag, cle, rang] = p.ou, x = memesCles(tag, cle)[rang];
  const la = x && enVue(x) ? x : sel;
  gardeFocus(null, [() => la, () => sel], p.dit, cle !== sel.id && gardeFocus.clavier);      // gone from the list with Tab: whatever takes the focus is brought back on the screen
  return true;
}
// the button's own formation in its accessible name, the visible words first (WCAG 2.5.3): three « Retirer » are told apart
const nomDe = (v, mots) => `aria-label="${esc(`${mots} : ${[v.formation || v.filiere, v.complement, v.etablissement].filter(Boolean).join(", ") || `formation ${v.cod_aff_form}`}`)}"`;
// what a list gained or lost, in words; nothing when it did not change (full list, blocked storage)
function listeDit(avant, apres, n, ou) {
  return avant === apres ? "" : `Formation ${apres ? "ajoutée à" : "retirée de"} ${ou} : ${fmt(n)} formation${n > 1 ? "s" : ""}`;
}
// the short title said by the comparator: a long one is cut at a word, « … » says so, and the establishment is always whole
function basketNom(formation, etab) {
  const t = titreCourt(formation || "");
  return [t.length > 90 ? `${t.slice(0, 90).replace(/[\s,;:(/-]+\S*$/, "")}…` : t, etab].filter(Boolean).join(", ");
}
function basketAction(cod, redraw, sels, nom) {
  const avant = basket.get().includes(cod);
  basket.toggle(cod);
  if (nom) basket.nomme({ [cod]: nom });
  return gardeFocus(redraw(), sels, listeDit(avant, basket.get().includes(cod), basket.get().length, "votre comparateur"));
}
function voeuAction(cod, redraw, sels) {
  const avant = voeux.has(cod);
  avant ? voeux.remove(cod) : voeux.add(cod);
  return gardeFocus(redraw(), sels, listeDit(avant, voeux.has(cod), voeux.get().length, "votre liste de vœux"));
}
const VOEUX_PARCOURSUP_MAX = 10;
// owner, 2026-12-27, with Parcoursup's page « Formuler ses vœux » (data/regles/sous_voeux_2027.txt, multiples.py): the limited sub-wishes
const SOUS_VOEUX = { parVoeu: 10, total: 20, paramedical: 5, campagne: 2027, url: "https://www.parcoursup.gouv.fr/faq/thematiques/fonctionnement-de-parcoursup/formuler-ses-voeux",
  familles: "BTS, BUT, prépas, DCG, DN MADE, travail social ou DNA" };
const SOUS_VOEUX_LIEN = `<a href="${SOUS_VOEUX.url}" target="_blank" rel="noopener noreferrer">Règle officielle Parcoursup ${SOUS_VOEUX.campagne} ↗</a>`;
function announceLimit(msg, near) {
  const st = typeof document !== "undefined" ? document.getElementById("sr-status") : null;
  if (st) st.textContent = msg;
  if (near && typeof document !== "undefined") {
    let el = near.parentElement && near.parentElement.querySelector(".limit-warn");
    if (!el) {
      el = document.createElement("p");
      el.className = "warn small limit-warn";
      el.setAttribute("role", "status");
      near.after(el);
    }
    el.textContent = msg;
  }
}
const voeux = {
  MAX: 30,
  // stored data is never trusted: codes only, digits, deduplicated, at most 30 (10 vœux + up to 20 sous-vœux). The pre-sprint-11 list of
  // "Mon parcours" ("wishlist", with zones frozen at pinning time) is migrated once, codes only.
  get() {
    let v;
    try { v = JSON.parse(lsStore().getItem("voeux")); } catch (_) { v = null; }
    if (!Array.isArray(v)) {
      try { v = (JSON.parse(lsStore().getItem("wishlist")) || []).map((w) => w && w.cod_aff_form); } catch (_) { v = []; }
      if (!Array.isArray(v)) v = [];
    }
    return codesPropres(v, this.MAX);
  },
  set(v) { garder("voeux", v); this.render(); },
  has(cod) { return this.get().includes(cod); },
  add(cod) { const v = this.get(); if (!v.includes(cod) && v.length < this.MAX) { v.push(cod); this.set(v); if (this.has(cod)) track("action", { a: "voeu" }); } return this.has(cod); },   // sprint 18: counted, never which formation
  remove(cod) { this.set(this.get().filter((c) => c !== cod)); },
  render() { const n = this.get().length; document.querySelectorAll('[data-count="voeux"]').forEach((el) => { el.textContent = n; el.hidden = n === 0 && !!el.closest(".tabbar"); }); profileBar.render(); },
};

// ---- PR 18 (owner, 2026-11-28): « Mes vœux en apprentissage », a SEPARATE list in this browser (codes only) ----
// The apprenticeship offers of the latest map publish no admission statistics: no zone, no rate, never counted among the main
// list's zones, never a safety. Same cleaning as the main list; its own cap (Parcoursup: « 10 vœux supplémentaires pour des
// formations en apprentissage », the official calendar's sentence, printed by the page). Not counted by the audience measure.
const voeuxApp = {
  MAX: 10,
  get() {
    let v;
    try { v = JSON.parse(lsStore().getItem("voeuxApp")); } catch (_) { v = null; }
    if (!Array.isArray(v)) v = [];
    return [...new Set(v.filter((c) => typeof c === "string" && /^\d{1,9}$/.test(c)))].slice(0, this.MAX);
  },
  set(v) { garder("voeuxApp", v); },
  has(cod) { return this.get().includes(cod); },
  add(cod) { const v = this.get(); if (!v.includes(cod) && v.length < this.MAX) { v.push(cod); this.set(v); } return this.has(cod); },
  remove(cod) { this.set(this.get().filter((c) => c !== cod)); },
};
function appVoeuLabel(cod) {
  const inV = voeuxApp.has(cod), full = !inV && voeuxApp.get().length >= voeuxApp.MAX;
  return { inV, full, text: inV ? "Retirer de mes vœux en apprentissage" : full ? "Vœux en apprentissage : liste pleine" : "Ajouter à mes vœux en apprentissage" };
}
function appVoeuBoutons() {
  document.querySelectorAll("[data-appvoeu]").forEach((x) => {
    const l = appVoeuLabel(x.dataset.appvoeu);
    x.innerHTML = `${l.text}${x.dataset.nom ? `<span class="sr-only"> : ${esc(x.dataset.nom)}</span>` : ""}`; x.disabled = l.full;
    if (l.full) x.title = `${voeuxApp.MAX} vœux en apprentissage au maximum dans cette liste`; else x.removeAttribute("title");
  });
}
// audit 10, PR 8: two tabs, one list. A change made in another tab was not seen here: the button said « Retirer » for a formation
// already removed there, and the click put it back. The other tab's change is read at once: counters, buttons, and the pages that
// draw the list or read the profile are drawn again. A page being typed in (profil, projet) is never drawn again.
const EFFACE_ONGLET_MSG = "Vos données ont été effacées dans un autre onglet. Ce formulaire a donc été vidé.";
const AUTRE_ONGLET = { pistes: ["interets", "une-page"], voeux: ["voeux", "une-page"], voeuxApp: ["voeux", "une-page"], basket: ["compare"], profile: ["voeux", "une-page", "f", "carte", "parcours", "compare"] };
let effaceOnglet = "", profilSeq = 0;
function autreOnglet(k, v) {
  const vide = k === null || ((k === "profile" || k === "projet") && (v === null || v === "null"));
  if (k !== null && !(k in AUTRE_ONGLET) && !(k === "projet" && vide)) return;   // null: everything was erased there
  voeux.render(); basket.render(); appVoeuBoutons(); transferRefresh();   // the transfer link and its QR code carry the lists as they are now (Codex, PR 403)
  // the page's own buttons say it: the same words and the same limit, the click already bound is kept
  for (const [sel, bouton] of [["data-voeu", (c, n) => voeuButton(c, false, n)], ["data-cmp", compareButton]]) document.querySelectorAll(`[${sel}]`).forEach((x) => {
    const t = document.createElement("template"); t.innerHTML = bouton(x.getAttribute(sel), x.dataset.nom); const neuf = t.content.firstElementChild;
    x.innerHTML = neuf.innerHTML; x.disabled = neuf.disabled;
  });
  // the page as route() reads it: « /formation/123 » opened from a search engine has no hash (Codex, PR 318)
  const page = (pathRoute(location.pathname, location.hash) || location.hash.slice(1)).split(/[/?]/)[1] || "";
  const eraseProfil = vide && (k === null || k === "profile") && page === "profil";
  const eraseProjet = vide && (k === null || k === "projet") && page === "projet";
  if (eraseProfil || eraseProjet) {
    if (eraseProfil) { profilSeq++; pfOrigine = null; }
    else projetSeq++;
    effaceOnglet = page;
    if (META) route();
    return;
  }
  const pages = k === null ? AUTRE_ONGLET.profile : (AUTRE_ONGLET[k] || []);
  if (META && pages.includes(page)) route();
}
if (typeof window !== "undefined") window.addEventListener("storage", (e) => { if (e.storageArea === localStorage && !partageOn()) autreOnglet(e.key, e.newValue); });
function appVoeuButton(cod, nom) {
  const l = appVoeuLabel(cod);
  return `<button type="button" class="small" data-appvoeu="${esc(cod)}"${nom ? ` data-nom="${esc(nom)}"` : ""}${l.full ? ` disabled title="${voeuxApp.MAX} vœux en apprentissage au maximum dans cette liste"` : ""}>${l.text}${nom ? `<span class="sr-only"> : ${esc(nom)}</span>` : ""}</button>`;
}
// one delegated handler: the button lives in cards drawn by several pages (search, map, formation page)
// The .ics of the list is asked like the list (POST, codes in the body: never in an address), then saved from a blob.
document.addEventListener("click", async (e) => {
  const b = e.target && e.target.closest ? e.target.closest("[data-jpoics]") : null;
  if (!b || b.disabled) return;
  b.disabled = true;
  try {
    const r = await apiFetch(`/api/jpo/liste.ics?${b.dataset.jpoics}`);
    if (!r.ok) throw new Error(String(r.status));
    const url = URL.createObjectURL(await r.blob()), a = document.createElement("a");
    a.href = url; a.download = "portes-ouvertes-ma-liste.ics"; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  } catch (_) {
    b.insertAdjacentHTML("afterend", `<span class="small" role="status"> Le fichier n'a pas pu être préparé. Réessayez.</span>`);
  } finally { b.disabled = false; }
});
document.addEventListener("click", (e) => {
  const b = e.target && e.target.closest ? e.target.closest("[data-appvoeu]") : null;
  if (!b || b.disabled) return;
  const cod = b.dataset.appvoeu;
  if (!/^\d{1,9}$/.test(cod || "")) return;
  const avant = voeuxApp.has(cod);
  avant ? voeuxApp.remove(cod) : voeuxApp.add(cod);
  gardeFocus(null, [], listeDit(avant, voeuxApp.has(cod), voeuxApp.get().length, "vos vœux en apprentissage"));
  appVoeuBoutons();
});

