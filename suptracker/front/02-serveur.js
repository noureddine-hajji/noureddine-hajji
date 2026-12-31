// A FastAPI validation error carries a LIST of objects: shown raw, the page read "[object Object]" (product audit, 2026-11-10)
// plan, step 5: our own French sentences only; the framework's and the host's English ones are replaced
const API_EN = /^(Internal Server Error|Bad Gateway|Service Unavailable|Gateway Time-?out|Not Found|Method Not Allowed|Bad Request|Unprocessable (Entity|Content)|Too Many Requests|Forbidden|Unauthorized|Payload Too Large|Content Too Large|Request Timeout)$/i;
function apiErrorText(detail, status) {
  if (typeof detail === "string" && detail && !API_EN.test(detail)) return detail;
  if (status >= 500 || status === 429) return API_DOWN_ERR;
  return "La page n'a pas pu être chargée (demande refusée par le serveur). Rechargez-la ou revenez à l'accueil.";
}
// Sprint 1, PR 1.2 (owner, 2026-11-29): a personal list (codes + profile) never travels in an address (the host's logs keep
// addresses beside the IP): these routes are asked with POST, the query string in the JSON body (api.PRIVE_ROUTES, same list).
const API_PRIVE = ["/api/voeux", "/api/voeux/completer", "/api/reorientation/voeux", "/api/apres-juin/voeux",
  "/api/apprentissage/voeux", "/api/liste/verifier", "/api/jpo/liste", "/api/jpo/liste.ics",
  "/api/compare", "/api/projet/liste",       // sprint A4: the comparator's basket and the projets' list too
  "/api/planb",                               // audit 8 fifth pass: Plan B's code travels in the body too
  "/api/carte/chiffres", "/api/search/codes"];     // audit 10: the cards' codes gave the student's town away; the typed words
const API_TIMEOUT_ERR = "Le serveur met trop de temps à répondre. Vérifiez votre connexion puis réessayez.";
// plan, step 5 (failures): what the browser or the host says in English (« Failed to fetch », « Bad Gateway ») is never shown
const API_NET_ERR = "La connexion a échoué. Vérifiez votre connexion puis réessayez.";
const API_DOWN_ERR = "SupCompass est momentanément indisponible. Réessayez dans un instant.";
// 15 s for the server to START answering, then 60 s for the answer to arrive: one 15 s limit for both stopped the search under
// 300 kbit/s, on an answer that was still coming in
const API_WAIT_MS = 15000, API_BODY_MS = 60000;
// plan, step 7: at the peak the server refuses what it cannot compute now (503 with Retry-After, api.OCCUPE). The page waits that
// long, plus up to 2 s drawn at random so that a class does not come back in the same second, and asks ONCE more by itself
// (the only retry of the page: the zones and the cards' figures had their own on top of it, four requests; Codex, PR 300)
const API_RETRY_MAX_S = 10, API_RETRY_JITTER_MS = 2000;
const apiPause = (s) => new Promise((ok) => setTimeout(ok, s * 1000 + Math.random() * API_RETRY_JITTER_MS));
function apiAbortErr(e) {
  if (e && (e.name === "AbortError" || e.name === "TimeoutError")) return new Error(API_TIMEOUT_ERR);
  return e && e.name === "TypeError" ? new Error(API_NET_ERR) : e && e.name === "SyntaxError" ? new Error(API_DOWN_ERR) : e;
}
function apiFetch(path) {
  const i = path.indexOf("?"), route = i < 0 ? path : path.slice(0, i);
  const ctrl = typeof AbortController === "function" ? new AbortController() : null;
  let timer = ctrl ? setTimeout(() => ctrl.abort(), API_WAIT_MS) : null;
  const clear = () => { if (timer) clearTimeout(timer); timer = null; };
  const sig = ctrl ? { signal: ctrl.signal } : {};
  const go = () => {
    if (!API_PRIVE.includes(route)) return ctrl ? fetch(path, sig) : fetch(path);
    return fetch(route, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ params: i < 0 ? "" : path.slice(i + 1) }), ...sig });
  };
  const busy = (r) => { const s = r && r.status === 503 && r.headers && r.headers.get ? Number(r.headers.get("Retry-After")) : 0;
    return s > 0 && s <= API_RETRY_MAX_S ? s : 0; };
  return go().then((r) => {
    const s = busy(r);
    if (!s) return r;
    clear();
    return apiPause(s).then(() => { timer = ctrl ? setTimeout(() => ctrl.abort(), API_WAIT_MS) : null; return go(); });
  }).then((r) => {
    clear();
    if (!r) return r;
    if (ctrl) timer = setTimeout(() => ctrl.abort(), API_BODY_MS);
    const wrap = (fn) => (...args) => Promise.resolve(fn.apply(r, args)).catch((e) => { throw apiAbortErr(e); }).finally(clear);
    return new Proxy(r, {
      get(target, prop) {
        if (prop === "cancelTimeout") return clear;
        if (prop === "json" || prop === "text" || prop === "blob" || prop === "arrayBuffer") return wrap(target[prop]);
        const v = target[prop];
        return typeof v === "function" ? v.bind(target) : v;
      },
    });
  }, (e) => { clear(); throw apiAbortErr(e); });
}
// sprint A4: an error keeps its HTTP status, so a 404 (a formation, a job or a page that does not exist) draws the
// « Page introuvable » view (showError), never a bare line of text
function apiError(r, msg) { const e = new Error(apiErrorText(msg, r.status)); e.status = r.status; return e; }
async function api(path) {
  const r = await apiFetch(path);
  if (!r.ok) {
    let msg = "";
    try { msg = (await r.json()).detail || ""; } catch (_) { /* non-JSON error body */ }
    throw apiError(r, msg);
  }
  return r.json();
}
// audit 8, eighth pass (speed): Mes vœux's three slow answers (« Compléter ma liste », « Avant de confirmer », the list's open
// days) are kept in this tab's memory under their EXACT address (list + profile): a return to Mes vœux redraws at once. Never
// stored on disk or sent anywhere; a failed answer is forgotten (asked again next time); the 8 latest addresses are kept.
const API_KEPT = new Map();
function apiKept(path) {
  if (!API_KEPT.has(path)) {
    const p = api(path);
    API_KEPT.set(path, p);
    p.catch(() => { if (API_KEPT.get(path) === p) API_KEPT.delete(path); });
    while (API_KEPT.size > 8) API_KEPT.delete(API_KEPT.keys().next().value);
  }
  return API_KEPT.get(path);
}
// ---- « Ordinateur partagé » (sprint 1, PR 1.2b, owner 2026-11-29) ----------------------------------------------------
// On a CDI or library computer nothing of the student's may stay for the next one. The FLAG lives in localStorage (it says
// nothing about the student and keeps the mode for the next user); everything the student enters lives in sessionStorage
// then, and is gone when the tab closes. Every read and write of the student's data goes through lsStore(); SITE_KEYS lists
// them all (red team PT1: a key the page stores and the list misses fails).
const PARTAGE_KEY = "ordiPartage";
const SITE_KEYS = ["profile", "voeux", "voeuxApp", "wishlist", "basket", "basketNoms", "villeDepart", "projet", "profilDraft", "carteSel", "drill", "pistes",
  "carteFiltres2", "gates", "guideVu", "guidePartage", "metierHome", "onlyHome", "premiere", "premiereAll", "reoAcademie", "reoSel", "allFilieres",
  "allPositions"];
const CLASSE_KEY = "ordiPartageClasse";      // audit 11, PR 7: a tab opened by #/classe never offers the earlier person's data
const enClasse = () => { try { return sessionStorage.getItem(CLASSE_KEY) === "1"; } catch (_) { return false; } };
const partageFlag = () => { try { return localStorage.getItem(PARTAGE_KEY) === "1"; } catch (_) { return false; } };      // the computer's
// owner, 2026-12-27: « C'est mon ordinateur : quitter ce mode », clicked in another tab, made the class tab leave the mode without a
// word: it showed the earlier person's list, and the student's next vœu was kept on the computer, mixed with it. So did a second tab
// they had opened (Ctrl + click). The class tab, and every tab opened the day of the class session (SEANCE_KEY: its date), now
// stays in the mode until it is closed or leaves it itself (ONGLET_KEY). The box ticked on one's own computer marks no tab: they
// all come back with the computer. Once the computer has left it (`ongletSeul`), that tab neither reads, writes nor erases what the computer keeps
const ONGLET_KEY = "ordiPartageOnglet", SEANCE_KEY = "ordiPartageSeance";
const seanceDuJour = () => localStorage.getItem(SEANCE_KEY) === new Date().toDateString();      // over the next day: the flag is then only the box's
const ongletPartage = () => { try { return sessionStorage.getItem(ONGLET_KEY) === "1"; } catch (_) { return false; } };
const ongletSeul = () => ongletPartage() && !partageFlag();
function partageOn() { return partageFlag() || ongletPartage(); }
function lsStore() { return partageOn() ? sessionStorage : localStorage; }
// SC-11 (owner, 2026-12-22, step 6 of the plan): the mode opens on a BLANK session. What an earlier person left in localStorage is
// neither shown nor erased without a word: AVANT_KEY marks it, and the page asks (take it back in this tab, or erase it).
// Audit 10, PR 6 (owner, 2026-12-24): « Ce sont les miennes » gave the next student of the computer the previous one's list in one
// click. MOI_KEY (this tab only) marks the tab where the box was ticked over data already on its screen: only that tab may take
// them back. Elsewhere (#/classe, a new tab) the way to them is to say the computer is one's own, which leaves the mode
// PERSO_KEYS = what is worth asking for; the other keys are display settings
const AVANT_KEY = "ordiPartageAvant", MOI_KEY = "ordiPartageMoi", NEUF_KEY = "ordiPartageNeuf";
const PERSO_KEYS = ["profile", "voeux", "voeuxApp", "wishlist", "basket", "villeDepart", "projet", "profilDraft", "pistes"];
const plein = (v) => v !== null && !["", "null", "[]", "{}", '""'].includes(v);
function partageAvant() { try { return partageOn() && localStorage.getItem(AVANT_KEY) === "1"; } catch (_) { return false; } }
function partageMove(from, to) { SITE_KEYS.forEach((k) => { const v = from.getItem(k); if (v !== null) to.setItem(k, v); from.removeItem(k); }); }
const partageMoi = () => { try { return partageAvant() && sessionStorage.getItem(MOI_KEY) === "1"; } catch (_) { return false; } };
function partageSet(on, moi) {      // moi: the box of « Mon profil », ticked by the person whose data the tab shows
  if (on === partageFlag() || (!on && partageAvant())) return;      // already so, or the earlier data's fate comes first
  try {
    if (on) {
      if (PERSO_KEYS.some((k) => plein(localStorage.getItem(k)))) localStorage.setItem(AVANT_KEY, "1");
      localStorage.setItem(PARTAGE_KEY, "1");
      [...SITE_KEYS, ...SESSION_ONLY_KEYS].forEach((k) => sessionStorage.removeItem(k));
      if (!partageAvant()) SITE_KEYS.forEach((k) => localStorage.removeItem(k));
      if (moi && partageAvant()) sessionStorage.setItem(MOI_KEY, "1"); else sessionStorage.removeItem(MOI_KEY);
    } else { partageMove(sessionStorage, localStorage); [PARTAGE_KEY, SEANCE_KEY].forEach((k) => localStorage.removeItem(k)); [CLASSE_KEY, ONGLET_KEY].forEach((k) => sessionStorage.removeItem(k)); }
  } catch (_) { /* storage blocked: nothing is kept anyway */ }
}
function partageReprendre() {      // « ce sont les miennes »: they move to this tab, nothing stays for the next person
  if (!partageMoi()) return;
  try { partageMove(localStorage, sessionStorage); localStorage.removeItem(AVANT_KEY); sessionStorage.removeItem(MOI_KEY); } catch (_) { /* storage blocked */ }
}
// « C'est mon ordinateur personnel »: the mode is left, the computer's own data are back; what this tab added only fills the blanks
function partageQuitter() {
  if (!partageAvant()) return;
  try {
    SITE_KEYS.forEach((k) => { const v = sessionStorage.getItem(k); if (v !== null && !plein(localStorage.getItem(k))) localStorage.setItem(k, v); sessionStorage.removeItem(k); });
    [AVANT_KEY, PARTAGE_KEY, SEANCE_KEY].forEach((k) => localStorage.removeItem(k)); [MOI_KEY, ONGLET_KEY].forEach((k) => sessionStorage.removeItem(k));
  } catch (_) { /* storage blocked */ }
}
// #/classe starts a session: in a tab left open, the previous student's session is erased (true when there was one). The page is then
// loaded again: its memory (answers, filters, drafts) goes with it
function partageSeance() { try { localStorage.setItem(SEANCE_KEY, new Date().toDateString()); } catch (_) { /* storage blocked */ } }
function partageClasse() {
  const lue = typeof viewListe === "function" && listesLues.size > 0;   // the shared lists the previous student read are in memory only
  if (lue) listesLues.clear();
  const deja = partageOn();
  try { [CLASSE_KEY, ONGLET_KEY].forEach((k) => sessionStorage.setItem(k, "1")); } catch (_) { /* storage blocked */ }
  if (!deja) { partageSet(true); partageSeance(); return false; }
  try {
    const avant = [...SITE_KEYS, ...SESSION_ONLY_KEYS].filter((k) => sessionStorage.getItem(k) !== null);
    partageSet(true);                                  // the computer left the mode since: it enters it again
    partageSeance();
    [...avant, MOI_KEY].forEach((k) => sessionStorage.removeItem(k));
    if (!avant.length && !lue) return false;
    sessionStorage.setItem(NEUF_KEY, "1");
    return true;
  } catch (_) { return false; }
}
function partageEffacerAvant() {
  if (!partageAvant()) return;
  try { SITE_KEYS.forEach((k) => localStorage.removeItem(k)); localStorage.removeItem(AVANT_KEY); } catch (_) { /* storage blocked */ }
}
const SESSION_ONLY_KEYS = ["interetsSel", "metierQ", "metierInt", "metierNiv"];
function hasSiteData() {
  try {
    return SITE_KEYS.some((k) => (!ongletSeul() && localStorage.getItem(k) !== null) || sessionStorage.getItem(k) !== null)
      || SESSION_ONLY_KEYS.some((k) => sessionStorage.getItem(k) !== null) || (typeof viewListe === "function" && listesLues.size > 0);
  } catch (_) { return false; }
}
function eraseAllData(seul = ongletSeul()) {      // seul: what the question on screen said, « de cet onglet »
  try {
    const lieux = seul || ongletSeul() ? [sessionStorage] : [localStorage, sessionStorage];
    [...SITE_KEYS, ...SESSION_ONLY_KEYS].forEach((k) => lieux.forEach((s) => s.removeItem(k)));
    if (lieux.length > 1) localStorage.removeItem(AVANT_KEY);
    sessionStorage.removeItem(MOI_KEY);
  } catch (_) { /* storage blocked */ }
  if (typeof viewListe === "function") listesLues.clear();      // the shared lists read on this computer go too
}
function partagePurge() {      // in the mode, the shared computer's own storage never holds the student's data, whatever wrote it
  if (!partageFlag()) return;
  try { if (seanceDuJour()) sessionStorage.setItem(ONGLET_KEY, "1"); } catch (_) { /* storage blocked */ }
  if (partageAvant()) return;      // an earlier person's data waits for an answer, never erased without a word
  try { SITE_KEYS.forEach((k) => localStorage.removeItem(k)); } catch (_) { /* storage blocked */ }
}
partagePurge();
// said first on « Mon profil » (the mode's entry): never what the earlier data say, only that they exist
const partageNeufHtml = () => { try { if (sessionStorage.getItem(NEUF_KEY) !== "1") return ""; sessionStorage.removeItem(NEUF_KEY); } catch (_) { return ""; }
  return '<div class="info" id="pf-neuf" role="status">Nouvelle séance : ce que la personne précédente avait saisi dans cet onglet est effacé.</div>'; };
const partageAvantHtml = () => (partageAvant() ? `<div class="card warn" id="pf-avant" role="status"><h2>Des données étaient déjà sur cet ordinateur</h2>
    ${partageMoi() ? `<p class="small">Votre séance commence vide. Que faire de ce que vous aviez déjà enregistré ici ?</p>
    <div class="toolbar"><button type="button" id="pf-avant-mine">Reprendre mes données dans cet onglet</button><button type="button" class="btn-sec" id="pf-avant-del">Les effacer de cet ordinateur</button></div>`
    : `<p class="small">Quelqu'un a déjà utilisé SupCompass ici. Ces données ne s'affichent pas, et votre séance commence vide.</p>
    <div class="toolbar"><button type="button" id="pf-avant-del">Les effacer de cet ordinateur</button></div>
    ${enClasse() ? '<p class="small muted">Sur votre propre ordinateur, ouvrez plutôt SupCompass dans un nouvel onglet : vous pourrez y quitter ce mode sans rien perdre.</p>' : `<details class="dip"><summary class="small">Vous êtes sur votre propre ordinateur ?</summary><p class="small">Ces données sont alors les vôtres : quittez le mode « ordinateur partagé » pour les retrouver. Dans un lycée, un CDI ou une bibliothèque, effacez-les plutôt.</p>
    <p><button type="button" class="btn-sec" id="pf-avant-quitter">C'est mon ordinateur : quitter ce mode</button></p></details>`}`}</div>` : "");
function partageCard() {
  const on = partageOn();
  return `<div class="card" id="pf-partage-card"><h2>Ordinateur partagé</h2>
    <p class="small">Au CDI, en salle informatique ou à la bibliothèque, cochez cette case : votre profil et votre liste ne sont gardés que dans cet onglet, et s'effacent quand vous le fermez.</p>
    <p class="small">L'historique du navigateur garde pourtant les pages ouvertes. Pour ne rien laisser, ouvrez SupCompass dans une fenêtre de navigation privée.</p>
    <p><label><input type="checkbox" id="pf-partage"${on ? " checked" : ""}${partageAvant() || ongletSeul() ? " disabled" : ""}> Je suis sur un ordinateur partagé</label></p>
    ${ongletSeul() ? '<p class="small">Cet onglet a été ouvert pour une séance en classe : il reste dans ce mode jusqu\'à sa fermeture.</p>' : ""}
    ${on ? `<p class="info small" role="status">Mode « ordinateur partagé » : fermez cet onglet en partant. Pour garder votre liste, utilisez « Transférer sur mon autre appareil » avant de le fermer.</p>${hasSiteData() ? `<p><button type="button" id="pf-partage-erase">Fin de séance : tout effacer maintenant</button></p>` : ""}` : ""}</div>`;
}
function bindPartage(redraw, onErase) {
  const el = document.getElementById("pf-partage");
  // the focus goes to a heading, never to another control: a key pressed twice unticked the box after an erase (review of 28 December 2026)
  const all = (...sels) => { if (onErase) onErase(); basket.render(); voeux.render(); profileBar.render();
    gardeFocus(redraw(), [...sels, "#pf-partage-card h2"]); };
  // the card of the data found on the computer is the first of the page: its buttons go to the title, « tout effacer » to its own card.
  // the box itself keeps it; it may come back disabled, over the data found on the computer: then their own card
  if (el) el.onchange = () => { partageSet(el.checked, true); all("#pf-partage", "#pf-avant h2"); };
  const mine = document.getElementById("pf-avant-mine"), del = document.getElementById("pf-avant-del");
  if (mine) mine.onclick = () => { partageReprendre(); all("h1"); };
  if (del) del.onclick = () => { partageEffacerAvant(); all("h1"); };
  const quit = document.getElementById("pf-avant-quitter");
  if (quit) quit.onclick = () => { partageQuitter(); all("h1"); };
  const clr = document.getElementById("pf-partage-erase");
  const seul = ongletSeul();                         // what the page says when it is drawn
  if (clr) clr.onclick = () => { eraseAllData(seul); all(); };
}

