// ---- sprint Q1 (owner, 2026-11-13): trust and compliance pages and the contact form ----
// The five pages (À propos, Contact, Mentions légales, Confidentialité, Accessibilité) come from legal.py, the same HTML as their
// server page (/a-propos…). The contact form sends only what it shows; a message that was not stored is said, never a fake success.
const INFO_SLUGS = ["a-propos", "contact", "mentions-legales", "confidentialite", "accessibilite", "aide", "nos-chiffres", "robustesse", "robustesse-technique"];   // "aide": sprint Q4; "nos-chiffres": owner, 2026-11-16; "robustesse": owner, 2026-11-17
const CONTACT_TYPES = [["erreur", "Une erreur dans un chiffre ou un texte"], ["question", "Une question sur le site"],
  ["suggestion", "Une suggestion"], ["autre", "Autre chose"]];
const CONTACT_MAX = 1000, CONTACT_MIN = 10;
const reportLink = (cod) => `<p class="report-link small"><a href="#/info/contact/${esc(cod)}">Signaler une erreur sur cette page</a></p>`;
async function viewInfo(slug, code) {
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  if (!INFO_SLUGS.includes(slug)) return viewIntrouvable(NF_WHAT.info);   // audit 8: never « À propos » in its place
  const kept = $view.querySelector(`[data-seo="${slug}"]`);
  if (!kept) {
    const p = await api(`/api/page/${slug}`);
    if (typeof routeSeq === "number" && seq !== routeSeq) return;
    $view.innerHTML = `<article class="card legal" data-seo="${esc(slug)}">${p.html}</article>`;
  }
  $view.dataset.rendered = "info";
  if (slug === "aide" && isReo(store.get("profile", null))) aideAdultesFirst();
  // an in-page link of a server page (« #aide-adultes ») scrolls to its block, never routes the hash-routed app elsewhere
  $view.querySelectorAll('article.legal a[href^="#aide-"]').forEach((a) => {
    a.onclick = (e) => { const t = document.getElementById(a.getAttribute("href").slice(1)); if (t) { e.preventDefault(); t.scrollIntoView(); } };
  });
  if (slug === "robustesse-technique" && code === "embauches") {   // a very long page: the reader and the screen reader land on the section
    const h = document.getElementById("embauches-jeunes");
    if (h) { h.dataset.arrivee = "1"; h.scrollIntoView(); }        // the focus follows, in a11yAfterRoute
  }
  if (slug === "contact") contactForm(/^\d{1,9}$/.test(code) ? code : "");
}
// lot 1, PR 12 (Sarah: « le ton est lycéen, l'aide commence par le professeur principal »): outside terminale the help page
// opens on the adults' services (same page, same text, only the order changes; the server page stays the same for everyone)
// owner, 2026-12-05: one page per diploma (diplomes.py). The page is rendered ONCE, by the server: opened at its indexable
// address the server's article stays; reached inside the app, the same html comes from /api/diplome/… (escaped there).
const DIPLOME_SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
// the formation page links its diploma page(s): one, two for a double licence (one per discipline), named by the group
const diplomeLinks = (ps) => (Array.isArray(ps) ? ps : []).filter((x) => x && /^\/diplome\/[a-z0-9-]+\/[a-z0-9-]+$/.test(x.url))
  .map((x) => ` · <a href="#${esc(x.url)}">${esc(x.nom || x.groupe)} partout en France →</a>`).join("");
// owner, 2026-12-05 (instead of a third « Diplômes » tab, which read like « Formations »): when every formation with published
// figures the search keeps belongs to ONE diploma page, the list names it and links it. The rule: the (type, group) keys each of
// them carries (a double licence carries two, carteGroupes), intersected; exactly one left, with a page of >= 2 formations
// (/api/diplomes `pages`). Apprenticeship offers alone never decide. Red team DP10 re-derives it.
function diplomeOfRows(rows) {
  let common = null;
  for (const f of rows) {
    if (f.stats === false) continue;
    const ks = carteGroupes(f).map((g) => `${f.diplome}\u0000${g}`);
    common = common === null ? new Set(ks) : new Set(ks.filter((k) => common.has(k)));
    if (!common.size) return null;
  }
  return common && common.size === 1 ? [...common][0] : null;
}
let diplomesP = null;
const diplomesCat = () => (diplomesP ||= api("/api/diplomes").then((r) => new Map((Array.isArray(r.pages) ? r.pages : [])
  .filter((p) => p && /^\/diplome\/[a-z0-9-]+\/[a-z0-9-]+$/.test(p.url) && p.n >= 2).map((p) => [`${p.diplome}\u0000${p.groupe}`, p])))
  .catch(() => { diplomesP = null; return new Map(); }));
// a typed search (« licence economie gestion ») mixes diplomas: the page whose group's words were ALL typed and whose words
// (type + group) cover EVERY typed word, the one with the fewest words not typed; a tie names none. Folded words (kwWords), a
// closed list of small words left out; never a near word.
const DP_STOP = new Set(["et", "de", "des", "du", "la", "le", "les", "en", "au", "aux", "pour", "sur", "avec", "un", "une"]);
const dpWords = (x) => kwWords(x).filter((w) => !DP_STOP.has(w));
// audit 7 round 6 (Dubois): « licence informatique » + Nantes put the Licence MIASHS (« Mathématiques et informatique appliquées
// aux sciences humaines et sociales ») first: both carry the two typed words, MIASHS is nearer. Among formations carrying as many
// typed words, the one whose title is MOSTLY typed words comes first (share of its title's words typed), before the distance;
// words only, never a figure, never a filter.
function kwFit(f, typed) {
  const ws = [...new Set(dpWords(f.formation || ""))];
  return ws.length && typed.size ? ws.filter((w) => typed.has(w)).length / ws.length : 0;
}
function diplomeOfWords(words, cat) {
  const typed = new Set((words || []).filter((w) => !DP_STOP.has(w)));
  if (!typed.size) return null;
  let best = null, bestN = Infinity, tie = false;
  for (const p of cat.values()) {
    const g = dpWords(p.groupe), all = new Set([...dpWords(p.diplome), ...g]);
    if (!g.length || !g.every((w) => typed.has(w)) || ![...typed].every((w) => all.has(w))) continue;
    const extra = [...all].filter((w) => !typed.has(w)).length;
    if (extra < bestN) { best = p; bestN = extra; tie = false; } else if (extra === bestN) tie = true;
  }
  return tie ? null : best;
}
// the line: the page's name and count; when the search shows fewer, why, from the counts only (paid ones hidden, else the
// criteria); found from typed words among other diplomas: said
function diplomeHint(p, shown, paidIn, mixed) {
  if (!p) return "";
  const more = mixed ? " Votre recherche montre aussi d'autres diplômes : cette page ne garde que celui-ci."
    : shown >= p.n ? "" : shown + paidIn === p.n
    ? ` Votre recherche en montre ${fmt(shown)} avec des chiffres d'admission : ${p.n - shown > 1 ? `les ${fmt(p.n - shown)} autres sont dans des établissements privés payants, masqués ici` : "l'autre est dans un établissement privé payant, masqué ici"}.`
    : ` Votre recherche en montre ${fmt(shown)} avec des chiffres d'admission : vos critères écartent les autres.`;
  return `<div class="dp-hint"><p><strong>${esc(p.nom)} : toutes les formations de France, côte à côte</strong></p>
    <p>${fmt(p.n)} formations, leur taux d'accès officiel, leurs places et leurs admis, rangés par académie.${more}
    <a href="#${esc(p.url)}">Voir la page du diplôme →</a></p></div>`;
}
async function viewDiplome(t, g) {
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  const key = `${t}/${g}`;
  const kept = $view.querySelector('[data-seo="diplome"]');
  if (!kept || kept.dataset.key !== key) {
    if (!DIPLOME_SLUG.test(t) || !DIPLOME_SLUG.test(g)) throw Object.assign(new Error("Ce diplôme n'existe pas dans la dernière campagne Parcoursup publiée."), { status: 404 });
    $view.innerHTML = `<h1>Diplôme</h1><p class="muted">chargement…</p>`;
    const p = await api(`/api/diplome/${t}/${g}`);
    if ((typeof routeSeq === "number" && seq !== routeSeq) || (!`${location.hash.slice(1)}/`.startsWith(`/diplome/${key}/`) && pathRoute(location.pathname, location.hash) !== `/diplome/${key}`)) return;
    $view.innerHTML = p.html;
  }
  $view.dataset.rendered = "diplome";
}
async function viewLps() {                        // one html, the server's (lps.py), as for the diploma pages
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  if (!$view.querySelector('[data-seo="lps"]')) {
    $view.innerHTML = `<h1>Licence Portail Santé (LPS)</h1><p class="muted">chargement…</p>`;
    const p = await api("/api/lps");
    if (typeof routeSeq === "number" && seq !== routeSeq) return;
    $view.innerHTML = p.html;
  }
  $view.dataset.rendered = "lps";
}
async function viewAcademie(s) {                   // sprint 10: one html, the server's (academies.py); "" = the list of the académies
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  const kept = $view.querySelector(`[data-seo="academie${s ? "" : "s"}"]`);
  if (!kept || (kept.dataset.key || "") !== s) {
    if (s && !DIPLOME_SLUG.test(s)) throw Object.assign(new Error(NF_WHAT.academie), { status: 404 });
    $view.innerHTML = `<h1>Les formations par académie</h1><p class="muted">chargement…</p>`;
    const p = await api(s ? `/api/academie/${s}` : "/api/academies");
    if (typeof routeSeq === "number" && seq !== routeSeq) return;
    $view.innerHTML = p.html;
  }
  $view.dataset.rendered = "academie";
}
async function viewDiplomes() {
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  if (!$view.querySelector('[data-seo="diplomes"]')) {
    $view.innerHTML = `<h1>Tous les diplômes</h1><p class="muted">chargement…</p>`;
    const p = await api("/api/diplomes");
    if ((typeof routeSeq === "number" && seq !== routeSeq) || (!/^#\/diplomes(\/|$)/.test(location.hash) && pathRoute(location.pathname, location.hash) !== "/diplomes")) return;
    $view.innerHTML = p.html;
  }
  $view.dataset.rendered = "diplomes";
}
function aideAdultesFirst() {
  const art = $view.querySelector("article.legal"), h = art && art.querySelector("#aide-adultes"), first = art && art.querySelector("section.aide-service");
  if (!h || !first || h.dataset.moved) return;
  const parts = [h];
  for (let n = h.nextElementSibling; n && !n.matches("p.muted.small:last-child"); n = n.nextElementSibling) {
    if (n.matches("p.muted.small") && /Pages officielles lues/.test(n.textContent)) { parts.push(n); break; }
    parts.push(n);
  }
  // the adults' block goes before « Financer ses études » too: an adult reads their own block first (AD7)
  const top = art.querySelector("#aide-financer") || first;
  for (const n of parts) top.before(n);
  h.dataset.moved = "1";
  first.insertAdjacentHTML("beforebegin", '<h2 id="aide-lycee">Les services pour les lycéens et leurs familles</h2>');
}
function contactForm(code) {
  const box = document.getElementById("contact-form");
  if (!box) return;
  const page = code ? `/formation/${code}` : "";
  box.innerHTML = `<form id="cform" class="cform" novalidate>
    ${code ? `<p class="small">Formation concernée : <a href="#/f/${esc(code)}">n° ${esc(code)}</a></p>` : ""}
    <fieldset><legend>Sujet de votre message</legend>
      ${CONTACT_TYPES.map(([k, l], i) => `<label class="radio"><input type="radio" name="type" value="${k}"${(code ? k === "erreur" : i === 0) ? " checked" : ""}> ${esc(l)}</label>`).join("")}
    </fieldset>
    <label for="cmsg">Votre message <span class="muted small">(${CONTACT_MIN} à ${CONTACT_MAX} caractères)</span></label>
    <textarea id="cmsg" name="message" rows="6" maxlength="${CONTACT_MAX}" required aria-describedby="cmsg-n cmsg-help"></textarea>
    <p id="cmsg-help" class="muted small">Pour une erreur, dites quel chiffre ou quel texte, et ce que vous attendiez. N'écrivez pas d'information personnelle (nom, numéro de dossier).</p>
    <p id="cmsg-n" class="muted small" aria-live="polite">0 / ${CONTACT_MAX}</p>
    <label for="cmail">Votre adresse e-mail, si vous souhaitez une réponse <span class="muted small">(facultatif)</span></label>
    <input id="cmail" name="email" type="email" maxlength="120" autocomplete="email" aria-describedby="cmail-help">
    <p id="cmail-help" class="muted small">Elle sert seulement à vous répondre et elle est supprimée avec le message (durée de conservation indiquée sur cette page). Moins de 15 ans : demandez l'accord d'un parent.</p>
    <div class="hp" aria-hidden="true"><label for="csite">Ne pas remplir</label><input id="csite" name="site" type="text" tabindex="-1" autocomplete="off"></div>
    <button type="submit" class="primary">Envoyer</button>
    <p id="cform-msg" role="status" class="small"></p>
  </form>`;
  const f = document.getElementById("cform"), msg = document.getElementById("cmsg"), n = document.getElementById("cmsg-n"), out = document.getElementById("cform-msg");
  msg.oninput = () => { n.textContent = `${msg.value.length} / ${CONTACT_MAX}`; };
  const mark = (field) => {
    f.querySelectorAll("[aria-invalid]").forEach((el) => el.removeAttribute("aria-invalid"));
    const target = field === "message" ? msg : field === "email" ? document.getElementById("cmail") : null;
    if (target) { target.setAttribute("aria-invalid", "true"); target.focus(); }
  };
  f.onsubmit = async (e) => {
    e.preventDefault();
    const body = { type: (f.querySelector("[name=type]:checked") || {}).value || "", message: msg.value,
      email: document.getElementById("cmail").value.trim(), site: document.getElementById("csite").value };
    if (page) { body.page = page; body.code = code; }
    if (msg.value.trim().length < CONTACT_MIN) { mark("message"); out.className = "small warn"; out.textContent = `Votre message est trop court (au moins ${CONTACT_MIN} caractères).`; return; }
    const btn = f.querySelector("button[type=submit]");
    btn.disabled = true; out.className = "small muted"; out.textContent = "Envoi en cours…";
    let r = null, d = {};
    try { r = await fetch("/api/contact", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); d = await r.json().catch(() => ({})); }
    catch (_) { r = null; }
    btn.disabled = false;
    if (r && r.status === 201 && d.ok) {
      f.reset(); n.textContent = `0 / ${CONTACT_MAX}`; mark(null);
      out.className = "small ok"; out.textContent = "Message envoyé. Merci : il sera lu et, si vous avez laissé une adresse, vous recevrez une réponse.";
      return;
    }
    mark(r && r.status === 422 ? d.field : null);
    out.className = "small warn";
    out.textContent = r ? `Message non envoyé. ${apiErrorText(d.detail)}` : "Message non envoyé : pas de connexion. Vérifiez votre réseau et réessayez.";
  };
}

