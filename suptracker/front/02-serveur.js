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
  "allPositions", "aireSolides"];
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
// everything is written first, the other side is emptied only then. A storage that filled up half way left the first keys on the computer's side alone, where
// `partagePurge` erased them (Codex, PR 445, 1 January 2027). It fails as a whole: what had been written is put back, and `partageRate` says it
let partageRate = false;
function partageMove(from, to, valeur = (k, v) => v) {
  const avant = SITE_KEYS.map((k) => [k, to.getItem(k)]);
  partageRate = false;
  try { SITE_KEYS.forEach((k) => { const v = from.getItem(k); if (v !== null) to.setItem(k, valeur(k, v)); }); } catch (e) {
    partageRate = true;
    const change = avant.filter(([k, v]) => to.getItem(k) !== v);      // all freed before any is put back: a longer value does not fit beside the new ones
    change.forEach(([k]) => to.removeItem(k)); change.forEach(([k, v]) => { if (v !== null) to.setItem(k, v); });
    throw e;
  }
  SITE_KEYS.forEach((k) => from.removeItem(k));
}
const partageRateHtml = () => { if (!partageRate) return ""; partageRate = false; return `<p class="info" id="pf-rate" role="status">Rien n'a changé : votre navigateur n'a plus de place pour enregistrer.${
  partageQuoi(() => sessionStorage) ? " Ce que vous avez saisi est toujours dans cet onglet. Transférez votre liste avant de le fermer." : ""}</p>`; };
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
    partageMove(sessionStorage, localStorage, (k, v) => { const la = localStorage.getItem(k); return plein(la) ? la : v; });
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
// sprint 13.4 (audit of 30 December 2026): the class link is written on the board, so pupils open it on their own phone too, where the
// mode loses their list. A phone is asked first (never a computer nor a tablet). « Mon téléphone »: the normal mode, and what this tab
// had taken meanwhile joins the phone's own data, which come first
const telephone = () => { try { return matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 600; } catch (_) { return false; } };
function partageJoindre(k, ici, la) {      // la: what the phone already kept; ici: what this tab holds
  if (la === null || !plein(la)) return ici;
  try {
    const a = JSON.parse(la), b = JSON.parse(ici);
    if (Array.isArray(a) && Array.isArray(b)) return JSON.stringify([...a, ...b.filter((x) => !a.includes(x))]);
    if (k === "projet" || k === "basketNoms") return JSON.stringify({ ...b, ...a });
  } catch (_) { /* a damaged value: the phone's own is kept */ }
  return la;
}
function partageTelephone() {
  if (!partageOn()) return;
  try {
    partageMove(sessionStorage, localStorage, (k, v) => partageJoindre(k, v, localStorage.getItem(k)));
    [AVANT_KEY, PARTAGE_KEY, SEANCE_KEY].forEach((k) => localStorage.removeItem(k)); [CLASSE_KEY, MOI_KEY, ONGLET_KEY].forEach((k) => sessionStorage.removeItem(k));
  } catch (_) { /* storage blocked */ }
}
// « Mon téléphone », over data already there: what they replace in what this tab holds, what joins them, and what a full list leaves out. Said before,
// never dropped without a word. PLACES: how many each list keeps
const PLACES = { voeux: [30, "vœu", "vœux"], voeuxApp: [10, "vœu en apprentissage", "vœux en apprentissage"], pistes: [10, "piste", "pistes"], basket: [6, "formation à comparer", "formations à comparer"] };
function partageSuite() {
  const pris = [], joint = [], trop = [];
  try {
    PARTAGE_NOMS.forEach(([k, nom]) => {
      const la = localStorage.getItem(k), ici = sessionStorage.getItem(k);
      if (!plein(ici) || ici === la) return;
      let a = null, b = null;
      try { a = JSON.parse(la); b = JSON.parse(ici); } catch (_) { /* a damaged value: the phone's own is kept */ }
      const listes = Array.isArray(a) && Array.isArray(b), memes = k === "projet" && a && b && !Object.keys(b).some((c) => c in a && JSON.stringify(a[c]) !== JSON.stringify(b[c]));
      const neufs = listes ? new Set(b.filter((x) => !a.includes(x))).size : 0, dehors = PLACES[k] ? Math.min(neufs, Math.max(0, a ? a.length + neufs - PLACES[k][0] : 0)) : 0;
      if (dehors) trop.push(`${dehors} ${PLACES[k][dehors > 1 ? 2 : 1]}`);
      if (plein(la) && !listes && !memes) pris.push(nom);
      else if (!listes || neufs > dehors) joint.push(nom);
    });
  } catch (_) { /* storage blocked */ }
  return [enMots(pris), enMots(joint), enMots(trop)];
}
const SEANCE_REFUS = "La séance ne s'est pas ouverte : votre navigateur empêche SupCompass d'enregistrer. Sortez de la navigation privée, ou essayez un autre navigateur.";
const stockageRefuse = () => { try { localStorage.setItem("essai", "1"); localStorage.removeItem("essai"); return false; } catch (_) { return true; } };
function partageEffacerAvant() {
  if (!partageAvant()) return;
  try { SITE_KEYS.forEach((k) => localStorage.removeItem(k)); localStorage.removeItem(AVANT_KEY); } catch (_) { /* storage blocked */ }
}
const SESSION_ONLY_KEYS = ["interetsSel", "metierQ", "metierInt", "metierNiv", "transfertLu"];      // transfertLu: a transfer read, not installed yet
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
// sprint 13.4: what goes is said by its kinds, never by its content (the bac, the formations), and never in one tap
let partageDemande = "", partageFini = false;      // the question on screen ("avant", "fin", "quitter"); « tout est effacé » is to be said
const PARTAGE_NOMS = [["profile", "un profil"], ["profilDraft", "un profil"], ["voeux", "une liste de vœux"], ["wishlist", "une liste de vœux"], ["voeuxApp", "des vœux en apprentissage"],
  ["pistes", "des pistes"], ["projet", "des projets motivés"], ["basket", "un comparateur"], ["villeDepart", "une ville"]];
const enMots = (noms) => [...new Set(noms)].join(", ").replace(/, ([^,]*)$/, " et $1");
// lieu: a FUNCTION that gives the storage. A browser that refuses to store throws as soon as it is named: read out of the try, « Mon profil » did not open
const partageQuoi = (lieu) => { try { const l = lieu(); return enMots(PARTAGE_NOMS.filter(([k]) => plein(l.getItem(k))).map(([, n]) => n)); } catch (_) { return ""; } };
const avantEffacer = (sec) => (partageDemande === "avant"
  ? `<p class="small">Voici ce qui sera effacé de cet appareil : ${partageQuoi(() => localStorage)}. C'est définitif.</p>
    <div class="toolbar"><button type="button" id="pf-avant-oui">Oui, effacer</button><button type="button" id="pf-avant-non">Annuler</button></div>`
  : `<div class="toolbar">${sec ? '<button type="button" id="pf-avant-mine">Reprendre mes données dans cet onglet</button>' : ""}<button type="button"${sec ? ' class="btn-sec"' : ""} id="pf-avant-del">Les effacer de cet appareil</button></div>`);
// sprint 13.5: on a school computer, leaving the mode put the previous student's profile, list and average on the screen in one click
const quitterDemande = () => `${retourDemande()}
    ${partageQuoi(() => sessionStorage) ? '<p class="small">Attention : un profil ou une liste déjà là remplace ce que vous avez saisi dans cet onglet.</p>' : ""}
    <div class="toolbar"><button type="button" id="pf-quitter-oui">Oui, c'est à moi</button><button type="button" id="pf-quitter-non">Annuler</button></div>`;
// owner, 2026-12-31: on a phone only, these two lines say « appareil »; a computer (and a tablet, never taken for a phone) keeps « ordinateur »
const partageAvantHtml = () => partageRateHtml() + (partageAvant() ? `<div class="card warn" id="pf-avant" role="status"><h2>Des données étaient déjà sur cet appareil</h2>
    ${partageMoi() ? `<p class="small">Votre séance commence vide. Que faire de ce que vous aviez déjà enregistré ici ?</p>
    ${avantEffacer(true)}`
    : `<p class="small">Quelqu'un a déjà utilisé SupCompass ici. Ces données ne s'affichent pas, et votre séance commence vide.</p>
    ${avantEffacer(false)}
    ${enClasse() ? '<p class="small muted">Si c\'est votre propre appareil, ne les effacez pas : elles y restent. Une fois cet onglet fermé, « Mon profil » vous proposera de les retrouver.</p>' : `<details class="dip"${partageDemande === "quitter" ? " open" : ""}><summary class="small">${telephone() ? "Vous êtes sur votre propre appareil\u00a0?" : "Vous êtes sur votre propre ordinateur ?"}</summary>${partageDemande === "quitter" ? quitterDemande() : `<p class="small">Ces données sont alors les vôtres : quittez le mode « ordinateur partagé » pour les retrouver. Dans un lycée, un CDI ou une bibliothèque, effacez-les plutôt.</p>
    <p><button type="button" class="btn-sec" id="pf-avant-quitter">${telephone() ? "C'est mon appareil : quitter ce mode" : "C'est mon ordinateur : quitter ce mode"}</button></p>`}</details>`}`}</div>` : "");
function partageCard() {
  const on = partageOn();
  return `<div class="card" id="pf-partage-card"><h2>Ordinateur partagé</h2>
    <p class="small">Au CDI, en salle informatique ou à la bibliothèque, cochez cette case : votre profil et votre liste ne sont gardés que dans cet onglet, et s'effacent quand vous le fermez.</p>
    <p class="small">L'historique du navigateur garde pourtant les pages ouvertes. Pour ne rien laisser, ouvrez SupCompass dans une fenêtre de navigation privée.</p>
    <p><label><input type="checkbox" id="pf-partage"${on ? " checked" : ""}${partageAvant() || ongletSeul() ? " disabled" : ""}> Je suis sur un ordinateur partagé</label></p>
    ${ongletSeul() ? '<p class="small">Cet onglet a été ouvert pour une séance en classe : il reste dans ce mode jusqu\'à sa fermeture.</p>' : ""}</div>`;
}
// sprint 13.4: ONE block for the end of a session, in the kit's order: carry the list away, then erase. A list is never erased in one
// tap, and once done the page says so: the former message still asked to transfer a list already gone
const finListe = () => voeux.get().length + voeuxApp.get().length;
function finDemande() {
  const n = finListe(), avant = partageAvant() ? partageQuoi(() => localStorage) : "", seul = !partageQuoi(() => sessionStorage);      // seul: nothing typed in this tab yet
  const quoi = [n ? `Votre liste compte ${fmt(n)} formation${n > 1 ? "s" : ""}. Elle va disparaître de cet appareil.` : "", store.get("projet", null) && Object.keys(store.get("projet", null)).length ? "Vos brouillons de projets motivés aussi : le transfert ne les contient pas." : "",
    avant ? `Ce ${partageMoi() ? "que vous aviez enregistré ici" : "qui était là avant vous"} sera effacé${seul ? "" : " aussi"} : ${avant}.` : ""].filter(Boolean).join(" ");
  return `<p class="small">${quoi || "Tout effacer maintenant ?"}</p><p class="toolbar"><button type="button" id="pf-fin-oui">Oui, tout effacer</button><button type="button" id="pf-fin-non">Annuler</button></p>`;
}
function finSeanceCard() {
  if (!partageOn()) { partageFini = false; return ""; }      // « Tout effacer de ce navigateur » in the normal mode, then the box ticked: a session starts, it is not over
  const reste = hasSiteData(), tr = transferCard();
  if (!reste) return `<section class="card fin-seance" id="pf-fin"><h2>Fin de séance</h2>${partageFini
    ? '<p class="info" id="pf-fin-fait" role="status"><strong>Tout est effacé.</strong> Fermez maintenant cet onglet.</p>'
    : '<p class="small">Rien n\'est enregistré pour l\'instant. Avant de partir, revenez ici : vous pourrez emporter votre liste, puis tout effacer.</p>'}</section>`;
  const efface = partageDemande === "fin" ? finDemande() : '<p class="toolbar"><button type="button" id="pf-partage-erase">Fin de séance : tout effacer maintenant</button></p>';
  return `<section class="card fin-seance" id="pf-fin"><h2>Fin de séance</h2>
    ${tr ? `<p class="fin-pas">1. Emportez ${finListe() ? 'votre liste</p><p class="small">Au choix : la transférer sur votre téléphone, ou l\'imprimer.' : 'vos réponses</p><p class="small">Transférez-les sur votre téléphone.'}</p>${tr}${finListe() ? '<p class="small liens-rang"><a href="#/une-page">Imprimer ma liste</a></p>' : ""}
    <p class="fin-pas">2. Effacez tout</p>` : ""}${efface}</section>`;
}
// review of 31 December 2026: only « Mon profil » said that data were already there; whoever came back to an empty list believed theirs lost.
// The home page says it too: « Ouvrir une séance vide » is one tap away there, and the mode outlives the tab. Said by its existence alone, as `partageAvantHtml` does: neither its content nor its kinds
const avantLigne = () => (partageAvant() ? '<p>Des données, comme un profil ou une liste, étaient déjà sur cet appareil avant cette séance. Elles y sont toujours, mais ne s\'affichent pas ici.</p><p><a class="lien-seul" href="#/profil">Que faire de ces données ?</a></p>' : "");
// « Mes vœux » never said the mode: the list was found gone at home
const voeuxPartage = () => (!partageOn() ? "" : `<div class="info small no-print" id="vx-partage"><p>Mode « ordinateur partagé » : cette liste s'efface quand vous fermez l'onglet.</p>${avantLigne()}
    <p class="small liens-rang">${transferCard() ? '<a href="#/voeux" data-vx-transfert>Transférer ma liste</a> · ' : ""}<a href="#/profil/fin">Fin de séance</a></p></div>`);
if (typeof document !== "undefined" && document.addEventListener) document.addEventListener("click", (e) => {
  const a = e.target && e.target.closest ? e.target.closest("[data-vx-transfert]") : null, d = a && document.getElementById("vx-transfer");
  if (!a) return;
  e.preventDefault();
  if (!d) { location.hash = "#/profil/fin"; return; }      // the list is still being read: « Fin de séance » holds the same card
  d.open = true; d.scrollIntoView({ block: "start" }); d.querySelector("summary").focus({ preventScroll: true });
});
// what was on the device comes back only after this question, whatever the way there (review of 31 December 2026)
const retourDemande = () => `<p class="small">Voici ce qui va revenir à l'écran : ${partageQuoi(() => localStorage)}. Est-ce bien à vous ?</p>`;
// the class link opened on a phone: whose phone is it? Nothing is started, read nor erased before the answer. Over data the mode had set
// aside, « Mon téléphone » asks first: a phone may be lent, or used by someone else before
function viewClasse(demande) {
  const ici = partageOn() && partageQuoi(() => sessionStorage), la = partageOn() && partageQuoi(() => localStorage);
  const tel = () => { partageTelephone(); if (partageRate) return gardeFocus(viewClasse(), ["#pf-rate"]); basket.render(); voeux.render(); location.replace("#/profil"); };
  $view.dataset.rendered = "classe";
  if (demande === true && la) {
    const [pris, joint, trop] = partageSuite();
    $view.innerHTML = `<div class="card"><h1>Séance en classe</h1>${retourDemande()}
    ${pris ? `<p class="small">Attention : ce qui était déjà là remplacera ce que vous venez de saisir : ${pris}.</p>` : ""}
    ${joint ? `<p class="small">Cet onglet y ajoutera : ${joint}.</p>` : ""}
    ${trop ? `<p class="small">Attention : faute de place, une partie de cet onglet ne sera pas gardée : ${trop}.</p>` : ""}
    <div class="toolbar"><button type="button" id="cl-oui">Oui, c'est à moi</button><button type="button" id="cl-non">Annuler</button></div></div>`;
    document.getElementById("cl-oui").onclick = tel;
    document.getElementById("cl-non").onclick = () => gardeFocus(viewClasse(), ["#cl-tel"]);
    return;
  }
  // « Un appareil du lycée », or the class link on a computer, and the browser no longer writes: « Mon profil » would show the earlier person's data
  const refus = demande === "refus" ? `<p class="info" id="cl-refus" role="status">${SEANCE_REFUS}</p>` : "";
  if (refus && !telephone()) { $view.innerHTML = `<div class="card"><h1>Séance en classe</h1>${refus}</div>`; return; }
  $view.innerHTML = `<div class="card"><h1>Séance en classe</h1>${refus}${partageRateHtml()}
    <p><strong>Est-ce votre téléphone, ou un appareil du lycée ?</strong></p>
    <p class="toolbar"><button type="button" class="btnlink primary" id="cl-tel">Mon téléphone</button><button type="button" id="cl-lycee">Un appareil du lycée</button></p>
    <ul class="small"><li><strong>Mon téléphone :</strong> ${stockageRefuse() ? "votre navigateur empêche SupCompass d'enregistrer. Votre profil et votre liste ne seront pas gardés : sortez de la navigation privée, ou essayez un autre navigateur." : "votre profil et votre liste restent dans ce navigateur. Vous les retrouverez chez vous."}</li>
    <li><strong>Un appareil du lycée :</strong> tout s'efface quand vous fermez l'onglet.${ici ? ` Cet onglet contient déjà ${ici}. Il sera vidé si vous choisissez cette réponse.` : ""}</li></ul></div>`;
  document.getElementById("cl-tel").onclick = () => (la ? gardeFocus(viewClasse(true), ["#cl-non"]) : tel());
  document.getElementById("cl-lycee").onclick = classeOuvre;
}
function classeOuvre() {
  // never an entry of the history: « Back » from « Mon profil » must not start another session and erase this one
  if (partageClasse()) { history.replaceState(null, "", "#/profil"); location.reload(); return; }
  if (!partageOn()) return gardeFocus(viewClasse("refus"), ["#cl-refus"]);
  basket.render(); voeux.render(); profileBar.render(); location.replace("#/profil");
}
function bindPartage(redraw, onErase) {
  const el = document.getElementById("pf-partage");
  // the focus goes to a heading, never to another control: a key pressed twice unticked the box after an erase (review of 28 December 2026)
  const all = (...sels) => { if (partageRate) sels.unshift("#pf-rate"); if (onErase) onErase(); basket.render(); voeux.render(); profileBar.render();
    gardeFocus(redraw(), [...sels, "#pf-partage-card h2"]); };
  // the card of the data found on the computer is the first of the page: its buttons go to the title, « tout effacer » to its own card.
  // the box itself keeps it; it may come back disabled, over the data found on the computer: then their own card
  if (el) el.onchange = () => { partageSet(el.checked, true); all("#pf-partage", "#pf-avant h2"); };
  const mine = document.getElementById("pf-avant-mine"), del = document.getElementById("pf-avant-del");
  if (mine) mine.onclick = () => { partageReprendre(); all("h1"); };
  // a question opens on « Annuler », like the others of this page
  const demande = (q, ...sels) => { partageDemande = q; gardeFocus(redraw(), sels); };
  if (del) del.onclick = () => demande("avant", "#pf-avant-non");
  const oui = document.getElementById("pf-avant-oui"), non = document.getElementById("pf-avant-non");
  if (oui) oui.onclick = () => { partageDemande = ""; partageEffacerAvant(); all("h1"); };
  if (non) non.onclick = () => demande("", "#pf-avant-del");
  const quit = document.getElementById("pf-avant-quitter");
  if (quit) quit.onclick = () => demande("quitter", "#pf-quitter-non");
  const qoui = document.getElementById("pf-quitter-oui"), qnon = document.getElementById("pf-quitter-non");
  if (qoui) qoui.onclick = () => { partageDemande = ""; partageQuitter(); all("h1"); };
  if (qnon) qnon.onclick = () => demande("", "#pf-avant details summary");
  const clr = document.getElementById("pf-partage-erase");
  const seul = ongletSeul();                         // what the page says when it is drawn
  const finir = () => { partageDemande = ""; partageFini = true; eraseAllData(seul); all("#pf-fin-fait"); };
  const foui = document.getElementById("pf-fin-oui"), fnon = document.getElementById("pf-fin-non");
  // a profile alone goes in one tap: nothing the student built is lost
  if (clr) clr.onclick = () => (finListe() || partageAvant() || store.get("pistes", []).length || Object.keys(store.get("projet", null) || {}).length ? demande("fin", "#pf-fin-non") : finir());
  if (foui) foui.onclick = finir;
  if (fnon) fnon.onclick = () => demande("", "#pf-partage-erase");
}
// sprint 13.5: « Ce n'est pas vous ? », beside the profile of the home page and at the top of « Mon profil ». Whoever opens the site after
// someone else erases what is there (after a question that says what goes), or starts a blank shared session without erasing it
let autreEtape = "";      // "": folded; "ouvert"; "efface": the question; "refus": the browser opens no session; "fini": said once
function pasVousHtml(tel = "") {      // tel: said before it on a phone, whose home page has no profile line
  if (autreEtape === "fini") return '<p class="info" id="pv-fait" role="status"><strong>C\'est effacé.</strong> Vous pouvez commencer.' + (partageOn() ? "" : " Sur un ordinateur du lycée ou du CDI, cochez d'abord « Je suis sur un ordinateur partagé » dans « Mon profil » : ce que vous saisirez s'effacera avec l'onglet.") + "</p>";
  const la = partageQuoi(lsStore), ici = partageOn();
  if (!la) return "";
  return `<details class="pas-vous small" id="pas-vous"${autreEtape ? " open" : ""}><summary>${tel ? `<span><span class="pv-tel">${tel} </span>Ce n'est pas vous ?</span>` : "Ce n'est pas vous ?"}</summary>${autreEtape === "efface"
    ? `<p>Voici ce qui sera effacé de cet ${ici ? "onglet" : "appareil"} : ${la}. C'est définitif.</p>
    <div class="toolbar"><button type="button" id="pv-oui">Oui, effacer</button><button type="button" id="pv-non">Annuler</button></div>`
    : `<p>Cet ${ici ? "onglet contient" : "appareil garde"} ${la}.${ici ? "" : " Une séance vide n'efface rien. Ce que vous y saisirez s'effacera avec l'onglet. Le site reste ensuite en mode « ordinateur partagé ». Pour en sortir, ouvrez « Mon profil »."}</p>${autreEtape === "refus" ? `
    <p class="info" id="pv-refus" role="status">${SEANCE_REFUS}</p>` : ""}
    <div class="toolbar"><button type="button" id="pv-efface">Effacer</button>${ici ? "" : '<button type="button" id="pv-partage">Ouvrir une séance vide</button>'}</div>`}</details>`;
}
function bindPasVous(redraw, partage) {      // partage: what follows « Ouvrir une séance vide »
  const seul = partageOn();                          // what the question on screen says, « de cet onglet » or « de cet appareil »: another tab may turn the mode on meanwhile
  const sur = (id, f) => { const el = document.getElementById(id); if (el) el.onclick = f; };
  const etape = (e, ...sels) => { autreEtape = e; gardeFocus(redraw(), sels); };
  sur("pv-efface", () => etape("efface", "#pv-non"));
  sur("pv-non", () => etape("ouvert", "#pv-efface"));
  sur("pv-oui", () => { eraseAllData(seul); basket.render(); voeux.render(); profileBar.render(); etape("fini", "#pv-fait"); });
  // the lists and the transfer read by the person before are in the page's memory: « Précédent » would show them
  sur("pv-partage", () => { autreEtape = ""; partageSet(true);
    if (!partageOn()) { etape("refus", "#pv-refus"); return; }      // the browser no longer writes: the page after this one would show the earlier person's data
    if (typeof viewListe === "function") listesLues.clear(); basket.render(); voeux.render(); profileBar.render(); partage(); });
}

