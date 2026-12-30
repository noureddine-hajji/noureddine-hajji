// ---- audience measurement (no cookie, no identifier: see /#/stats → Méthode) ---------
const PRIVACY_OFF = navigator.doNotTrack === "1" || window.doNotTrack === "1" || navigator.globalPrivacyControl === true;
function track(t, props = {}) {
  if (PRIVACY_OFF) return;
  try {
    const body = JSON.stringify({ t, ...props });
    if (!(navigator.sendBeacon && navigator.sendBeacon("/api/e", new Blob([body], { type: "application/json" })))) {
      fetch("/api/e", { method: "POST", body, keepalive: true, headers: { "Content-Type": "application/json" } }).catch(() => {});
    }
  } catch (_) { /* measurement is best effort */ }
}
let firstView = true;
// ---- the speed visitors live (sprint « fiabilité et vitesse », PR B): the browser's own measures of THIS page load, cut into
// bands at fixed limits (VITALS = analytics.VITALS), sent ONCE when the page is hidden, with the landing route and the device
// class; never a time, a formation, the network or anything typed. DNT / GPC: nothing is measured.
const VITALS = { lcp: [1000, 2500, 4000, 8000], inp: [100, 200, 500], cls: [0.05, 0.1, 0.25], ttfb: [200, 800, 1800, 4000] };
function vitalBand(m, v) {
  if (typeof v !== "number" || !isFinite(v) || v < 0) return null;
  const cuts = VITALS[m]; let i = 0;
  while (i < cuts.length && v > cuts[i]) i++;
  return i + 1;
}
const vitals = { lcp: null, inp: null, cls: null, page: null, device: null, sent: false };
function vitalsObserve() {
  if (PRIVACY_OFF || typeof PerformanceObserver !== "function") return;
  // observe() silently ignores a type the browser does not measure (Safari: no layout-shift): ask the list first (Codex)
  const known = Array.isArray(PerformanceObserver.supportedEntryTypes) ? PerformanceObserver.supportedEntryTypes : [];
  const obs = (type, fn, opts = {}) => {
    if (!known.includes(type)) return false;                    // not measured by this browser: the metric stays empty
    try { new PerformanceObserver((l) => l.getEntries().forEach(fn)).observe({ type, buffered: true, ...opts }); return true; } catch (_) { return false; }
  };
  obs("largest-contentful-paint", (e) => { vitals.lcp = e.renderTime || e.startTime; });
  // layout shifts: the largest session window (shifts less than 1 s apart, 5 s at most), input-driven shifts left out
  let win = 0, first = 0, last = -Infinity;
  const shifts = obs("layout-shift", (e) => {
    if (e.hadRecentInput) return;
    if (e.startTime - last > 1000 || e.startTime - first > 5000) { win = 0; first = e.startTime; }
    win += e.value; last = e.startTime; vitals.cls = Math.max(vitals.cls || 0, win);
  });
  if (shifts && vitals.cls === null) vitals.cls = 0;          // measured, and nothing moved
  // the slowest answer to a tap or a key of the visit (interactions only; the first one is always reported, even when quick)
  const inp = (e) => { if (e.interactionId || e.entryType === "first-input") vitals.inp = Math.max(vitals.inp || 0, e.duration); };
  obs("event", inp, { durationThreshold: 40 });
  obs("first-input", inp);
}
function vitalsSend() {
  if (vitals.sent || PRIVACY_OFF || !vitals.page) return;
  vitals.sent = true;
  let ttfb = null;
  try { const n = performance.getEntriesByType("navigation")[0]; if (n) ttfb = Math.max(0, n.responseStart - (n.activationStart || 0)); } catch (_) { /* no timing */ }
  const p = { page: vitals.page, device: vitals.device, lcp: vitalBand("lcp", vitals.lcp), inp: vitalBand("inp", vitals.inp),
    cls: vitalBand("cls", vitals.cls), ttfb: vitalBand("ttfb", ttfb) };
  if (p.lcp == null && p.inp == null && p.cls == null && p.ttfb == null) return;
  track("vitesse", p);
}
vitalsObserve();
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") vitalsSend(); });
window.addEventListener("pagehide", vitalsSend);
function trackView(routeName, cod) {
  const w = window.innerWidth || 1024;
  const p = { route: routeName, device: w < 768 ? "mobile" : w < 1100 ? "tablet" : "desktop" };
  if (!vitals.page) { vitals.page = routeName; vitals.device = p.device; }
  if (routeName === "fiche") { if (!/^\d{1,9}$/.test(cod || "")) return; p.cod = cod; }
  if (firstView) {
    p.first = true;
    try { const h = document.referrer ? new URL(document.referrer).hostname : ""; if (h && h !== location.hostname) p.ref = h; } catch (_) { /* bad referrer */ }
    firstView = false;
  }
  track("view", p);
}
let jsErrors = 0;
const onJsError = () => { if (jsErrors++ < 3) track("jserr", { route: ROUTE_NAME[(location.hash.split("/")[1] || "")] || "home" }); };
// « Ce qui existait avant »: the older formations are asked for when the fold opens (avantHtml)
document.addEventListener("toggle", (e) => {          // « toggle » does not bubble: one capturing listener for every card
  const el = e.target;
  if (!el || !el.matches || !el.matches("details[data-avant]") || !el.open || el.dataset.lu) return;
  el.dataset.lu = "1";
  const box = el.querySelector("div");
  api(`/api/carte/avant?cod=${encodeURIComponent(el.dataset.avant)}`).then((d) => { box.innerHTML = avantHtml(d); })
    .catch(() => { delete el.dataset.lu; box.textContent = "Ces chiffres n'ont pas pu être chargés. Refermez puis rouvrez pour réessayer."; });
}, true);
window.addEventListener("error", onJsError);
window.addEventListener("unhandledrejection", onJsError);
document.addEventListener("click", (e) => {
  const a = e.target.closest?.('a[href*="parcoursup.fr"], a[href*="parcoursup.gouv.fr"]');
  if (!a) return;
  try {
    const h = new URL(a.href).hostname.toLowerCase();
    if (h === "parcoursup.fr" || h.endsWith(".parcoursup.fr") || h === "parcoursup.gouv.fr" || h.endsWith(".parcoursup.gouv.fr")) {
      track("out", {});                 // audit 8 sixth pass: the click to Parcoursup names no formation (privacy page)
    }
  } catch (_) { /* invalid href */ }
});

const FB_REASONS = [["introuvable", "Je ne trouve pas ce que je cherche"], ["incomprehensible", "Les chiffres sont difficiles à comprendre"],
  ["manque_info", "Il manque une information"], ["erreur_donnees", "Une donnée me semble fausse"], ["lent", "C'est lent"]];
const fbDone = (page) => { try { return sessionStorage.getItem(`fb:${page}`); } catch (_) { return null; } };
function feedbackBox(page) {
  if (PRIVACY_OFF) return "";
  if (fbDone(page)) return `<div class="card feedback small muted">Merci pour votre avis !</div>`;
  return `<div class="card feedback" data-fbpage="${page}"><span>Cette page vous a aidé ?</span>
    <button type="button" data-fb="up" aria-label="Oui, cette page m'a aidé">Oui</button>
    <button type="button" data-fb="down" aria-label="Non, cette page ne m'a pas aidé">Non</button>
    <span class="muted small">Anonyme : aucun texte libre, aucun identifiant.</span></div>`;
}
document.addEventListener("click", (e) => {
  const b = e.target.closest?.("[data-fb], [data-fbr]");
  const box = b?.closest("[data-fbpage]");
  if (!box) return;
  const page = box.dataset.fbpage;
  try { sessionStorage.setItem(`fb:${page}`, "1"); } catch (_) { /* storage blocked */ }
  if (b.dataset.fb === "up") { track("feedback", { page, vote: "up", reason: "utile" }); box.innerHTML = `<span class="muted small">Merci pour votre avis !</span>`; return; }
  if (b.dataset.fb === "down") {
    track("feedback", { page, vote: "down" });
    box.innerHTML = `<span>Merci. Qu'est-ce qui n'allait pas ?</span> ${FB_REASONS.map(([k, l]) => `<button type="button" class="small" data-fbr="${k}">${esc(l)}</button>`).join(" ")}`;
    return;
  }
  track("feedback", { page, vote: "down", reason: b.dataset.fbr });
  box.innerHTML = `<span class="muted small">Merci, c'est noté : ça nous aide à corriger.</span>`;
});

