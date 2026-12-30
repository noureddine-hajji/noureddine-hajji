// ---- sprint 22: accompaniment (owner's go, 2026-11-11): the official calendar, a page for the adults who help, an entry for
// seconde and première, and a list a student can share or print. Nothing is stored on the server: a shared list is a link that
// carries the formation codes (and, only if the student ticks the box, the profile) in the part of the address after "#",
// which the browser never sends to a server.
const pad2 = (n) => String(n).padStart(2, "0");
// Parcoursup's dates are Paris dates: a student in Nouméa or Papeete must not read a deadline as past while it is still open (review)
const localIso = (t = new Date()) => {
  try { return (localIso.f = localIso.f || new Intl.DateTimeFormat("fr-CA", { timeZone: "Europe/Paris", year: "numeric", month: "2-digit", day: "2-digit" })).format(t); }
  catch (_) { return `${t.getFullYear()}-${pad2(t.getMonth() + 1)}-${pad2(t.getDate())}`; }
};
// audit 5 (Dubois): « jeudi 1er avril », the French ordinal of the first of the month
const fr1er = (t) => String(t).replace(/(^|\s)1(?= [a-zéû]+)/, "$11er");
const frDate = (iso) => fr1er(new Date(`${iso}T12:00:00`).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" }));
const frJour = (iso) => frDate(iso).replace(/^\S+ /, "");      // the same day, without its weekday
const daysBetween = (a, b) => Math.round((new Date(`${b}T12:00:00`) - new Date(`${a}T12:00:00`)) / 86400000);
// audit 8 (second pass, Karim): outside terminale no zone is read: the calendar's two list notes speak to an adult
const CAL_REO = { voeux: "Construisez votre liste dans « Mes vœux » (10 vœux au plus sur Parcoursup, hors sous-vœux) et partagez-la avec la personne qui vous accompagne.",
  fin_voeux: "Après cette date, aucun nouveau vœu en phase principale (sauf en apprentissage) : relisez votre liste avant." };
const CAL_LINKS = { voeux: "#/voeux", fin_voeux: "#/voeux", admission: "#/comprendre", classement: "#/apres-juin", complementaire: "#/apres-juin", carte: "#/carte" };
function calState(e, today) {
  if (!e.verifie) return "inconnu";
  const end = e.fin || e.debut;
  if (end < today) return "passe";
  if (e.debut <= today) return "en_cours";
  return "a_venir";
}
// PR T8 (owner, 2026-12-03): the countdown to the next step of the OFFICIAL calendar, on the home, Mes vœux, the calendar and the
// kit. ONE reading (`calNext`): the steps come in the calendar's order; a step already started or passed sends every earlier one
// behind it (an unread date before it is past too); the first later step is the next. A next step whose date is not verified
// (`verifie` false: the versions disagree or its weekday is wrong) gets NO countdown, only « à vérifier sur parcoursup.gouv.fr ».
// Computed in the browser from /api/calendrier (no parameter, shared cache): nothing about the student is sent.
function calNext(d, today) {
  const ev = (d && d.evenements) || [];
  let last = -1, now = null;
  ev.forEach((e, i) => {
    const st = calState(e, today);
    if (st === "passe" || st === "en_cours") last = i;
    if (st === "en_cours") now = e;                                   // the latest started step is the most precise
  });
  const e = ev[last + 1] || null;
  if (!ev.some((x) => x.verifie)) return { status: "illisible", now: null, next: null };
  if (!e) return { status: last >= 0 && calState(ev[last], today) === "passe" ? "fini" : "en_cours", now, next: null };
  return { status: e.verifie ? "compte" : "a_verifier", now, next: e, jours: e.verifie ? daysBetween(today, e.debut) : null };
}
// audit 8 ninth pass (kit): a countdown is never PRINTED (a sheet kept a week says « dans 32 jours »); the date beside it is
const calJours = (n) => `<span class="rel-jour">${(n === 0 ? "aujourd'hui" : n === 1 ? "demain" : `dans ${fmt(n)} jours`)}</span>`;
// the countdown in words; `link` adds « Tout le calendrier » (not on the calendar page itself)
function calLine(d, today, link = true) {
  const c = calNext(d, today);
  const all = link ? ' <a href="#/calendrier">Tout le calendrier</a>' : "";
  if (c.status === "illisible") return link ? "" : "Les dates officielles n'ont pas pu être lues : vérifiez-les sur parcoursup.gouv.fr.";
  if (c.status === "fini") return `La campagne Parcoursup ${esc(d.campagne)} est terminée.${all}`;
  const now = c.now ? `En ce moment : <strong>${esc(c.now.libelle)}</strong>${c.now.fin ? `, jusqu'au ${esc(frDate(c.now.fin))}` : ""}. ` : "";
  if (!c.next) return `${now}${all}`.trim();
  if (c.status === "a_verifier") return `${now}Prochaine étape : <strong>${esc(c.next.libelle)}</strong>. Sa date est à vérifier sur parcoursup.gouv.fr.${all}`;
  return `${now}Prochaine étape ${calJours(c.jours)} : <strong>${esc(c.next.libelle)}</strong>, ${esc(frDate(c.next.debut))}.${all}`;
}
let calP = null;
const calLoad = () => (calP = calP || api("/api/calendrier").catch((e) => { calP = null; throw e; }));
// fills a `<p class="cal-next" data-cal-next>` slot once the calendar is read; a failed read leaves nothing (the page works without it)
// audit 8 twelfth pass (M. Dubois: the sheet kept a week had no deadline): the next three dated steps, printed with their dates
// (never a countdown), the official calendar's own labels
async function upDates(marker) {
  let d;
  try { d = await calLoad(); } catch (_) { return; }
  if ($view.dataset.rendered !== marker) return;
  const today = localIso(), ev = ((d && d.evenements) || []).filter((e) => e.verifie && e.debut && calState(e, today) !== "passe").slice(0, 3);
  const el = $view.querySelector("[data-up-dates]");
  if (!el || !ev.length) return;
  el.innerHTML = `<strong>Dates à retenir (calendrier officiel ${esc(d.campagne || "")}) :</strong> ${ev.map((e) => `${esc(e.libelle)}, ${esc(frDate(e.debut))}${e.fin && e.fin !== e.debut ? ` au ${esc(frDate(e.fin))}` : ""}`).join(" ; ")}.`;
  el.hidden = false;
}
async function calFill(marker) {
  let d;
  try { d = await calLoad(); } catch (_) { return; }
  if ($view.dataset.rendered !== marker) return;
  const line = calLine(d, localIso());
  $view.querySelectorAll("[data-cal-next]").forEach((el) => { el.innerHTML = line; el.hidden = !line; });
}
// audit 10, PR 11 (pédagogie m3): the scholarship request has its own window, printed by Service-public and said nowhere on the
// calendar: the cost card's sentence (dseDemande: past or present by its last date), its page and the official online file
function calBourse(b, today) {
  const l = (u, t) => (/^https:\/\/[a-z0-9.-]+\.gouv\.fr\//.test(u || "") ? `<a href="${esc(u)}" target="_blank" rel="noopener">${t} ↗</a>` : "");
  if (!b || typeof b.demande !== "string" || !b.demande) return "";
  return `<section class="card" id="cal-bourse"><h2>Demander une bourse</h2><p>La demande se fait à part, en ligne, dans le dossier social étudiant (DSE). ${esc(dseDemande(b.annee, b.demande, today))}</p>
    <p class="small liens-rang">${[l(b.dse, "Faire la demande"), l(b.source, "Service-public : la bourse sur critères sociaux")].filter(Boolean).join(" · ")}</p></section>`;
}
async function viewCalendrier() {
  const marker = "calendrier";
  $view.dataset.rendered = marker;
  const d = await api("/api/calendrier");
  if ($view.dataset.rendered !== marker) return;
  const today = localIso();
  const cn = calNext(d, today), next = cn.now || cn.next;          // the step in progress, else the next one
  const when = (e) => (!e.verifie ? `<span class="muted">date à vérifier sur parcoursup.gouv.fr</span>`
    : e.fin ? `du ${esc(frDate(e.debut))} au ${esc(frDate(e.fin))}` : esc(frDate(e.debut)));
  const STATE = { passe: "passé", en_cours: "en cours", a_venir: "à venir", inconnu: "date à vérifier" };
  const item = (e) => {
    const st = calState(e, today);
    return `<li class="cal-item cal-${st}"${next && e.key === next.key ? ' aria-current="step"' : ""}>
      <div class="cal-when"><strong>${when(e)}</strong> <span class="badge">${STATE[st]}</span></div>
      <div class="cal-what">${esc(e.libelle)}</div>
      <p class="small muted">Sur SupCompass : ${esc(isReo(store.get("profile", null)) && CAL_REO[e.key] ? CAL_REO[e.key] : e.sur_supcompass)}${CAL_LINKS[e.key] ? ` <a class="lien-seul" href="${CAL_LINKS[e.key]}">Y&nbsp;aller</a>` : ""}</p></li>`;
  };
  const steps = Object.keys(d.etapes).map(Number).sort((a, b) => a - b);
  const nOk = d.evenements.filter((e) => e.verifie).length;
  const head = calLine(d, today, false) + (nOk && nOk < d.evenements.length ? " Certaines dates n'ont pas pu être lues : vérifiez-les sur parcoursup.gouv.fr." : "");
  $view.innerHTML = `<div class="card"><h1>Calendrier Parcoursup ${esc(d.campagne)}</h1>
    <p>${head}</p>
    <div class="toolbar no-print">${nOk ? `<a class="btnlink" href="/api/calendrier.ics">Ajouter ces dates à mon agenda (.ics)</a>` : ""}<button type="button" id="cal-print">Imprimer</button><a href="#/portes-ouvertes">Portes ouvertes et webinaires près de chez moi</a><a href="#/apres-juin">Après le 1er juin : les réponses</a></div>
    <p class="muted small">Source : calendrier officiel Parcoursup ${esc(d.campagne - 1)}-${esc(d.campagne)} publié sur parcoursup.gouv.fr${d.lu_le ? `, lu le ${esc(frDate(d.lu_le))}` : ""}. Une date n'est affichée que si toutes les versions du document la donnent à l'identique. En cas de différence, le calendrier officiel fait foi.</p></div>
  ${steps.map((k) => `<section class="card"><h2>Étape ${k} · ${esc(d.etapes[k])}</h2><ol class="cal-list">${d.evenements.filter((e) => e.etape === k).map(item).join("")}</ol></section>`).join("")}${calBourse(d.bourse, new Date())}`;
  const pr = document.getElementById("cal-print");
  if (pr) pr.onclick = () => window.print();
}

// PR T7 (owner, 2026-12-02, decision 3): the five pages that read the national figures (appel, sélectivité, observatoire,
// spécialités, qualité) sit behind ONE entry of the menus; each keeps its address, its content and its indexable page.
// ---- « Je ne sais pas quoi faire » (owner, 2026-12-11): from Onisep's centres d'intérêt to the jobs, then to the diplomas ----
// One parameter-less answer (/api/interets); the ticks never leave the browser. interetsLire is the twin of interets.lire
// (the oracle): jobs carrying ALL the ticked interests first, then two, then one (owner), equal ones in the served order (title);
// families of the best jobs first, then the most specific (integers only), general routes apart. Counts of jobs, never an
// admission figure, a chance or advice. Red team redteam_interets.py (IN8-IN12).
const INT_MAX = 3, INT_JOBS = 8, INT_FAMS = 5, INT_PRECIS = 12;
let INTERETS = null;
function interetsChoix(p, raw) {
  const out = [];
  for (const x of Array.isArray(raw) ? raw : []) {
    if (Number.isInteger(x) && x >= 0 && x < p.interets.length && !out.includes(x) && out.length < INT_MAX) out.push(x);
  }
  return out;
}
function interetsLire(p, sel) {
  const R = p.regles, hits = [];
  p.metiers.forEach((m, i) => { const k = m[3].filter((x) => sel.includes(x)).length; if (k) hits.push([i, k]); });
  hits.sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  const avec = hits.filter(([i]) => p.metiers[i][2] === "postbac"), nSel = avec.length;
  const compte = (jobs, col) => {
    const cnt = new Map();
    for (const [i, k] of jobs) {
      for (const f of p.metiers[i][col]) {
        const c = cnt.get(f) || [0, 0, 0];
        c[0] += 1;
        if (k > c[1]) { c[1] = k; c[2] = 1; } else if (k === c[1]) c[2] += 1;
        cnt.set(f, c);
      }
    }
    return cnt;
  };
  const trie = (rows, col) => rows.sort((a, b) => b[1] - a[1] || b[2] * (p.familles[a[0]][col] + R.lissage) - a[2] * (p.familles[b[0]][col] + R.lissage) || a[0] - b[0]);
  const cnt = compte(avec, 4);
  const familles = [], generales = [];
  for (const [f, [n, tier, nTier]] of cnt) {
    const fam = p.familles[f];
    if (fam[7]) generales.push([f, n]);
    else if (nSel < R.petit || (n >= R.min_metiers && n * p.n_parcours > fam[6] * nSel)) familles.push([f, tier, nTier, n]);
  }
  trie(familles, 6);
  // audit 11, PR 3: a job none of whose diplomas is named keeps its own ones, after the others; a job without studies after the bac has routes to go further
  const nommees = new Set(familles.map((x) => x[0])), muets = new Set();
  for (const [i] of avec) if (!p.metiers[i][4].some((f) => nommees.has(f))) p.metiers[i][4].forEach((f) => { if (!p.familles[f][7]) muets.add(f); });
  const precis = trie([...muets].map((f) => { const c = cnt.get(f); return [f, c[1], c[2], c[0]]; }), 6);
  const suite = hits.filter(([i]) => (p.metiers[i][5] || []).length);
  const apres = trie([...compte(suite, 5)].map(([f, c]) => [f, c[1], c[2], c[0]]), 8);
  generales.sort((a, b) => a[0] - b[0]);
  const par = {};
  for (const [, k] of hits) par[k] = (par[k] || 0) + 1;
  return { metiers: hits, familles, generales, precis, apres, n_apres: suite.length, n_sans: hits.filter(([i]) => p.metiers[i][2] === "sans_postbac").length, n: hits.length, n_parcours: nSel, par_niveau: par, peu: hits.length > 0 && nSel < R.peu * hits.length };
}
const intPlural = (n, one, many) => `${fmt(n)} ${n > 1 ? many : one}`;
// a family's links: its formations in the search page (the shared-search address) and, when it has one, its diploma page
// audit 8 (Léa): the map's type words as a student reads them (display only; the keys and links keep the raw label)
const famNom = (t) => String(t || "").replace(/^BTS - BTSA - BTSM\b/, "BTS").replace(/\s+\/\s+/g, " ou ");
// sprint 6, PR 6.2: « Garder cette piste ». The browser keeps a short code of the diploma (its type and name, hashed), never its text:
// the names always come from the server's list, a diploma that left the map is said so. Printed on the one-page list; never sent
const pisteCle = (fam) => { let h = 2166136261; for (const c of `${fam[0]}|${fam[1] || ""}`) h = Math.imul(h ^ c.codePointAt(0), 16777619); return (h >>> 0).toString(36); };
const pistesPropres = (v, max) => [...new Set((Array.isArray(v) ? v : []).filter((c) => typeof c === "string" && /^[0-9a-z]{1,7}$/.test(c)))].slice(0, max);
const pistes = {
  MAX: 10,
  get() { try { return pistesPropres(JSON.parse(lsStore().getItem("pistes")), this.MAX); } catch (_) { return []; } },
  set(v) { garder("pistes", v); },
  has(k) { return this.get().includes(k); },
  add(k) { const v = this.get(); if (!v.includes(k) && v.length < this.MAX) { v.push(k); this.set(v); } return this.has(k); },
  remove(k) { this.set(this.get().filter((c) => c !== k)); },
};
function pistesLues(p) {                                                // the kept diplomas, in the order they were kept, and how many left the map
  const par = new Map(p.familles.map((f) => [pisteCle(f), f])), v = pistes.get();
  return { lues: v.filter((k) => par.has(k)).map((k) => [k, par.get(k)]), parties: v.filter((k) => !par.has(k)) };
}
function pisteBtn(k, nom) {
  // the button carries what it does (data-garder), read by the click: another tab may have changed the list since; its name starts with its text
  const on = pistes.has(k), full = !on && pistes.get().length >= pistes.MAX, dit = on ? "Retirer cette piste" : full ? `Pistes : ${pistes.MAX} au maximum` : "Garder cette piste";
  return `<button type="button" class="small" data-piste="${esc(k)}" data-garder="${on ? 0 : 1}" aria-label="${dit}${full ? "." : " :"} ${esc(nom)}"${full ? " disabled" : ""}>${dit}</button>`;
}
const pistesParties = (n) => (n ? `<p class="small muted">${n > 1 ? `${fmt(n)} pistes gardées ne sont plus` : "Une piste gardée n'est plus"} sur la carte des formations. Vérifiez sur Parcoursup.</p>` : "");
function pistesCarte(p) {
  const { lues, parties } = pistesLues(p), n = lues.length + parties.length;
  if (!n) return "";
  return `<h2 tabindex="-1">Mes pistes à discuter (${fmt(n)})</h2>
    <p class="small">Elles restent dans ce navigateur et ne sont jamais envoyées. Parlez-en avec un parent, un professeur ou un conseiller.</p>
    <ul class="int-fams">${lues.map(([k, f]) => `<li class="int-fam"><strong>${esc(famNom(f[2]))}</strong>
      <div class="small"><a href="${esc(f[4].replace(/^\//, ""))}">Voir ces formations</a></div><p class="toolbar">${pisteBtn(k, famNom(f[2]))}</p></li>`).join("")}</ul>
    ${pistesParties(parties.length)}${parties.length ? `<p class="toolbar"><button type="button" class="small" data-pistes-parties>Retirer de mes pistes ce qui n'est plus sur la carte</button></p>` : ""}
    <p><a class="btnlink" href="#/une-page">Imprimer mes pistes</a></p>`;
}
function interetsFamille(p, lec, f, n, tier, suite) {
  const fam = p.familles[f];
  const ex = lec.metiers.filter(([i]) => p.metiers[i][suite ? 5 : 4].includes(f)).slice(0, 3).map(([i]) => esc(p.metiers[i][1]));
  const page = /^\/diplome\//.test(fam[3]) ? ` · <a href="#${esc(fam[3])}">La page du diplôme</a>` : "";
  const best = tier !== null && lec.choix > 1 && tier === lec.choix ? ` · <span class="badge">vos ${lec.choix} choix sur ${lec.choix}</span>` : "";
  return `<li class="int-fam"><strong>${esc(famNom(fam[2]))}</strong>${best}
    <div class="small">${suite ? `Utile pour ${intPlural(n, "métier", "métiers")} de votre sélection` : `${intPlural(n, "métier de votre sélection commence", "métiers de votre sélection commencent")} par là`}${!suite && fam[6] > n ? `, sur les ${fmt(fam[6])} auxquels ce diplôme mène` : ""}${ex.length ? `, par exemple : ${ex.join(", ")}` : ""}.</div>
    <div class="small">${intPlural(fam[5], "formation", "formations")} sur Parcoursup · <a href="${esc(fam[4].replace(/^\//, ""))}">Voir ces formations</a>${page}</div>
    <p class="toolbar">${pisteBtn(pisteCle(fam), famNom(fam[2]))}</p></li>`;
}
function interetsResult(p, sel) {
  if (!sel.length) return `<div class="card"><p class="muted">Cochez un premier centre d'intérêt pour voir des métiers et des diplômes.</p></div>`;
  const lec = interetsLire(p, sel);
  lec.choix = sel.length;
  const job = ([i]) => { const m = p.metiers[i]; return `<li><a href="#/metiers/${encodeURIComponent(m[0])}">${esc(m[1])}</a></li>`; };
  const tierName = (k) => (sel.length === 1 ? "Les métiers qui portent ce centre d'intérêt" : k === sel.length ? `Les métiers qui portent vos ${k} centres d'intérêt` : `Les métiers qui en portent ${k} sur ${sel.length}`);
  const tiers = [];
  for (let k = sel.length; k >= 1; k -= 1) {
    const rows = lec.metiers.filter((x) => x[1] === k);
    if (!rows.length) { if (k === sel.length && sel.length > 1) tiers.push(`<p class="small muted">Aucun métier ne porte vos ${k} centres d'intérêt à la fois.</p>`); continue; }
    const rest = rows.slice(INT_JOBS);
    tiers.push(`<h3>${tierName(k)} <span class="muted small">${fmt(rows.length)}</span></h3><ul class="int-jobs">${rows.slice(0, INT_JOBS).map(job).join("")}</ul>
      ${rest.length ? `<details class="int-more"><summary>Voir les ${fmt(rest.length)} autres</summary><ul class="int-jobs">${rest.map(job).join("")}</ul></details>` : ""}`);
  }
  const fams = lec.familles.map(([f, tier, , n]) => interetsFamille(p, lec, f, n, tier));
  const gens = lec.generales.map(([f, n]) => interetsFamille(p, lec, f, n, null));
  const precis = lec.precis.map(([f, tier, , n]) => interetsFamille(p, lec, f, n, tier));
  const suite = lec.apres.map(([f, tier, , n]) => interetsFamille(p, lec, f, n, tier, true));
  const liste = (xs, n) => `<ul class="int-fams">${xs.slice(0, n).join("")}</ul>${xs.length > n ? `<details class="int-more"><summary>${xs.length - n > 1 ? `Voir les ${fmt(xs.length - n)} autres diplômes` : "Voir un autre diplôme"}</summary><ul class="int-fams">${xs.slice(n).join("")}</ul></details>` : ""}`;
  const peu = lec.peu ? `<p class="callout small">Sur les ${fmt(lec.n)} métiers de votre sélection, ${fmt(lec.n_parcours)} ${lec.n_parcours > 1 ? "commencent" : "commence"} par un diplôme de Parcoursup. Les autres s'apprennent par d'autres voies : lycée professionnel, apprentissage, école ou concours. Leurs pages disent lesquelles.</p>` : "";
  // hands-on jobs first when they are most of the selection, or for a bac pro: their diplomas are the ones the student came for
  const apres = suite.length ? `<section class="card" id="int-apres"><h2>Des métiers sans études obligatoires après le bac</h2>
      <p class="small">${intPlural(lec.n_sans, "métier de votre sélection peut", "métiers de votre sélection peuvent")} s'exercer sans études après le bac. ${lec.n_apres < lec.n_sans ? `Pour ${fmt(lec.n_apres)} d'entre eux, Parcoursup propose des diplômes pour aller plus loin.` : "Pour aller plus loin, Parcoursup propose ces diplômes."}</p>${liste(suite, INT_PRECIS)}</section>` : "";
  const avant = lec.peu || (store.get("profile", {}) || {}).serie === "bp";
  return `<section class="card" id="int-metiers"><h2>Les métiers les plus proches de vos choix</h2>
      <p class="small">${intPlural(lec.n, "métier porte", "métiers portent")} au moins un de vos choix. Ceux qui en portent le plus viennent d'abord, puis par ordre alphabétique.</p>
      ${tiers.join("")}</section>
    ${avant ? apres : ""}<section class="card" id="int-diplomes"><h2>Les diplômes par lesquels ces métiers commencent</h2>
      <p class="small">D'abord les diplômes des métiers les plus proches de vos choix. Ensuite, ceux dont une grande part des métiers vous correspond : un diplôme qui mène à peu de métiers ne passe pas devant pour un ou deux. Ce sont des pistes à explorer, pas des conseils ni des chances d'admission.</p>
      ${peu}${fams.length ? liste(fams, INT_FAMS) : `<p class="muted">Aucun diplôme de Parcoursup ne ressort pour ces choix.</p>`}
      ${precis.length ? `<h3>Les diplômes des autres métiers de votre sélection</h3><p class="small">Ce sont les diplômes des métiers qui n'ont aucune voie dans la liste au-dessus.</p>${liste(precis, INT_PRECIS)}` : ""}
      ${gens.length ? `<h3>Des voies qui mènent à beaucoup de métiers</h3><p class="small">Chacune mène à des métiers très variés : elle n'est pas propre à vos choix, mais elle peut vous convenir.</p><ul class="int-fams">${gens.join("")}</ul>` : ""}
      <p class="small muted">Source : Onisep, Idéo (licence ODbL). Listes nationales : un métier peut s'apprendre par d'autres voies.</p></section>${avant ? "" : apres}`;
}
// On a phone the 32 interests fold under themes (owner, 2026-12-11). The themes are SupCompass's own grouping, said on the page;
// each label is Onisep's, verbatim: a label no theme names goes under INT_AUTRES, never dropped.
const INT_THEMES = [
  ["Aider, soigner, accompagner", ["J'ai le sens du contact", "Je veux être utile aux autres", "Je veux m'occuper d'enfants", "Ma vocation est de soigner"]],
  ["Communiquer, les langues, l'étranger", ["Enquêter, analyser l'information, je veux en faire mon travail", "J'aime communiquer", "J'aime les langues", "Je rêve de travailler à l'étranger"]],
  ["Arts, spectacle, médias", ["J'ai un bon coup de crayon", "Je rêve d'un métier artistique", "Je veux travailler dans le spectacle", "La mode me fait rêver", "TV, ciné, radios : ces univers me fascinent"]],
  ["Sciences, chiffres, numérique", ["J'aime bien faire des expériences", "J'aime jongler avec les chiffres", "Je me passionne pour les nouvelles technologies", "Je suis accro au numérique"]],
  ["Fabriquer, réparer, construire", ["Je veux travailler dans le bâtiment", "Je veux travailler de mes mains", "Réparer, bricoler, j'adore ça"]],
  ["Nature, animaux, plein air", ["J'aime la nature", "J'aimerais travailler dehors", "Je veux m'occuper d'animaux", "Je veux protéger la planète"]],
  ["Bouger, sport, sensations", ["J'adore conduire", "J'aime bouger", "J'aime les sensations fortes", "Le sport est ma passion"]],
  ["Organiser, diriger, commerce, loi", ["J'aime être aux commandes", "J'aime organiser, gérer", "Je veux faire respecter la loi", "Je veux travailler dans le commerce"]],
];
const INT_AUTRES = "Autres centres d'intérêt";
function interetsThemes(p) {
  // [[theme, [interest index…]]…]: every served interest once (its first theme), the page's alphabetical order inside a theme
  const of = new Map();
  INT_THEMES.forEach(([, labs], t) => labs.forEach((lab) => { if (!of.has(lab)) of.set(lab, t); }));
  const out = INT_THEMES.map(([name]) => [name, []]).concat([[INT_AUTRES, []]]);
  p.interets.map((x, i) => [i, String(x[0])]).sort((a, b) => FR_COLL.compare(a[1], b[1]))
    .forEach(([i, lab]) => out[of.has(lab) ? of.get(lab) : INT_THEMES.length][1].push(i));
  return out.filter((t) => t[1].length);
}
async function viewInterets() {
  const el = $view;
  el.innerHTML = `<div class="card"><h1>Je ne sais pas quoi faire</h1><p class="muted">Chargement…</p></div>`;
  el.dataset.rendered = "interets";
  if (!INTERETS) INTERETS = await api("/api/interets");
  if ($view !== el || el.dataset.rendered !== "interets") return;
  const p = INTERETS;
  let stored = [];
  try { stored = JSON.parse(mtSession("interetsSel") || "[]"); } catch (_) { stored = []; }
  let sel = interetsChoix(p, stored);                                    // a stored choice is never trusted
  const order = p.interets.map((x, i) => [i, x[0]]).sort((a, b) => FR_COLL.compare(a[1], b[1]));
  const pill = (i) => `<button type="button" data-int="${i}" aria-pressed="false">${esc(p.interets[i][0])}</button>`;
  const phone = narrow();                                                // folded by themes on a phone only: a wide screen keeps the one list
  el.innerHTML = `<div class="card"><h1>Je ne sais pas quoi faire</h1>
      <p>Partez de ce que vous aimez. Cochez de 1 à ${INT_MAX} centres d'intérêt : SupCompass montre les métiers qui les portent, puis les diplômes de Parcoursup par lesquels ces métiers commencent.</p>
      <p class="small muted">Les centres d'intérêt sont ceux des fiches métiers de l'Onisep. Vos choix restent dans ce navigateur.</p>
      <p class="small">Pour chercher des idées autrement : <a href="https://app.avenirs.onisep.fr/" target="_blank" rel="noopener">MonProjetSup, le service public de l'Onisep ↗</a>.</p></div>
    <section class="card" id="int-form"><h2>Ce que vous aimez</h2>
      ${phone ? `<p class="small muted">Rangés par thèmes pour tenir sur un téléphone : les thèmes sont de SupCompass, les centres d'intérêt de l'Onisep.</p>
      <div class="int-themes" role="group" aria-label="Centres d'intérêt, par thèmes">${interetsThemes(p).map(([name, ids]) => `<details class="int-theme"${ids.some((i) => sel.includes(i)) ? " open" : ""}>
        <summary><span>${esc(name)}</span><span class="small muted" data-int-n></span></summary>
        <div class="obs-pills mt-pills int-pick" role="group" aria-label="${esc(name)}">${ids.map(pill).join("")}</div></details>`).join("")}</div>`
    : `<div class="obs-pills mt-pills int-pick" role="group" aria-label="Centres d'intérêt">${order.map(([i]) => pill(i)).join("")}</div>`}
      <p class="small" id="int-status" role="status" tabindex="-1"></p></section>
    <section class="card" id="int-pistes" hidden></section>
    <div id="int-out"></div>
    <p class="small liens-rang"><a href="#/metiers">Chercher un métier par son nom</a> · <a href="#/carte">Chercher une formation</a></p>`;
  const draw = () => {
    mtSession("interetsSel", JSON.stringify(sel));
    const full = sel.length >= INT_MAX;
    el.querySelectorAll("[data-int]").forEach((b) => {
      const on = sel.includes(Number(b.dataset.int));
      b.setAttribute("aria-pressed", String(on));
      if (!on && full) b.setAttribute("aria-disabled", "true"); else b.removeAttribute("aria-disabled");
    });
    el.querySelectorAll(".int-theme").forEach((d) => {                   // a theme says how many of its interests are ticked; it is never closed here
      const n = d.querySelectorAll('[data-int][aria-pressed="true"]').length;
      d.querySelector("[data-int-n]").textContent = n ? ` · ${intPlural(n, "coché", "cochés")}` : "";
    });
    el.querySelector("#int-status").innerHTML = sel.length
      ? `${intPlural(sel.length, "centre d'intérêt coché", "centres d'intérêt cochés")} sur ${INT_MAX} au maximum${full ? " : décochez-en un pour en choisir un autre" : ""}. <button type="button" class="linkish" data-int-go>Voir les métiers et les diplômes</button> · <button type="button" class="linkish" data-int-clear>Tout décocher</button>`
      : `Aucun centre d'intérêt coché (${INT_MAX} au maximum).`;
    el.querySelector("#int-out").innerHTML = interetsResult(p, sel);
  };
  // the listener lives on the page's own section, replaced with the page: never on #view, which outlives every visit (Codex)
  el.querySelector("#int-form").addEventListener("click", (e) => {
    if ($view !== el || el.dataset.rendered !== "interets") return;
    const b = e.target.closest("[data-int]");
    if (b) {
      const i = Number(b.dataset.int);
      if (sel.includes(i)) sel = sel.filter((x) => x !== i); else if (sel.length < INT_MAX) sel = [...sel, i]; else return;
      draw();
    } else if (e.target.closest("[data-int-clear]")) { sel = []; draw(); }
    else if (e.target.closest("[data-int-go]")) { const o = el.querySelector("#int-out"); if (o) o.scrollIntoView({ block: "start" }); }
  });
  const carte = el.querySelector("#int-pistes");
  const garde = () => { carte.innerHTML = pistesCarte(p); carte.hidden = !carte.innerHTML; };
  // a kept or removed diploma changes its own buttons only: the opened lists stay open, the keyboard stays where it is
  const clic = (e) => {
    if ($view !== el || el.dataset.rendered !== "interets") return;
    const b = e.target.closest("[data-piste]"), tri = e.target.closest("[data-pistes-parties]");
    if (!b && !tri) return;
    const dedans = carte.contains(e.target), k = b && b.dataset.piste, garder1 = !!b && b.dataset.garder === "1";
    let ok = true;
    if (tri) { const { lues } = pistesLues(p); pistes.set(lues.map((x) => x[0])); }
    else if (garder1) ok = pistes.add(k); else pistes.remove(k);
    garde();
    el.querySelectorAll("#int-out [data-piste]").forEach((x) => {
      const f = p.familles.find((y) => pisteCle(y) === x.dataset.piste), ici = x === b;
      x.insertAdjacentHTML("afterend", pisteBtn(x.dataset.piste, famNom(f[2])));
      const neuf = x.nextElementSibling;
      x.remove();
      if (ici) neuf.focus();
    });
    if (dedans) (carte.querySelector("h2") || el.querySelector("#int-status")).focus();
    const n = pistes.get().length;
    dire(tri ? "Pistes mises à jour." : !garder1 ? "Piste retirée." : !ok ? (n >= pistes.MAX ? `Piste non gardée : ${pistes.MAX} au maximum.` : "Piste non gardée : ce navigateur refuse d'enregistrer.")
      : n >= pistes.MAX ? `Piste gardée. Vous en avez ${pistes.MAX}, le maximum.` : "Piste gardée.");
  };
  carte.addEventListener("click", clic);
  el.querySelector("#int-out").addEventListener("click", clic);
  garde();
  draw();
}
