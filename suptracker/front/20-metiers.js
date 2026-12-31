// ---- Sprint 12: "Du métier aux formations" (the jobs card read backwards; the catalogue is searched here) ----
// The search is a pure function (the red team runs it with Node on real queries): every word of the query must
// start a word of one of the job's labels (name, masculine / feminine forms, synonyms), accents and case aside.
const mfold = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
function metierMatch(q, nom, labels) {
  // every word found: 10 + bonuses; otherwise the number of words found (a close match, ranked below):
  // "développeur web" still shows "développeur informatique" when no job has both words
  const words = mfold(q).split(" ").filter((w) => w.length > 1);
  if (!words.length) return 0;
  let best = 0;
  [nom, ...(labels || [])].forEach((lab, i) => {
    const lw = mfold(lab).split(" ");
    const found = words.filter((w) => lw.some((x) => x.startsWith(w))).length;
    const first = lw.some((x) => x.startsWith(words[0])) ? 0.5 : 0;   // a close match keeping the first word typed comes first
    const score = found === words.length ? 10 + (i === 0 ? 2 : 0) + (lw[0].startsWith(words[0]) ? 1 : 0) : found + first;
    if (score > best) best = score;
  });
  return best;
}
let METIERS = null;
// PR M1 (owner, 2026-12-01): where the studies START, the same count on the list, in L'essentiel and in « Le chemin » (the
// union of the job's routes, parcours.start_counts); a job with no route says why, never « aucune formation » when one exists
function metierDepart(r) {
  const [statut, n, direct] = [r[7], r[8], r[4]];
  if (statut === "postbac" && n) return `${fmt(n)} formation${n > 1 ? "s" : ""} Parcoursup pour commencer`;
  if (statut === "sans_postbac") return "pas d'études nécessaires après le bac";
  if (statut === "hors_parcoursup") return "pas de voie Parcoursup trouvée (concours, école après un premier diplôme)";
  return direct ? `${fmt(direct)} formation${direct > 1 ? "s" : ""} Parcoursup` : r[3] ? "diplômes hors Parcoursup (écoles, ou après un premier diplôme)" : "aucun diplôme relié par l'Onisep";
}
const MT_ACCES = { direct: "accessible avec ce diplôme", poursuite: "après une poursuite d'études" };
// PR M2 (owner, 2026-12-01): the job search as cards. Without typing, Onisep's own « centres d'intérêt » (32, as published) open
// the catalogue; a band of the minimum level narrows it. Everything is read in the browser (the catalogue has no parameter):
// what the student types or picks is never sent. Results are ordered by the match, else by title: never by a figure.
const MT_NIVEAUX = [["sans", "Bac ou moins", (r) => r <= 0], ["b2", "Bac + 1 ou 2", (r) => r === 1 || r === 2],
  ["b3", "Bac + 3 ou 4", (r) => r === 3 || r === 4], ["b5", "Bac + 5 et plus", (r) => r >= 5]];
const MT_EXEMPLES = ["infirmière", "comptable", "développeur web", "kinésithérapeute", "professeur des écoles", "électricien"];
const MT_PAGE = 20, MT_INT_FIRST = 8;
const mtSession = (k, v) => { try { if (v === undefined) return sessionStorage.getItem(k) || ""; sessionStorage.setItem(k, v); } catch (_) { /* storage blocked */ } return ""; };
// the result list: [score, row] for a query (every word, else the closest, said), else every row of the picked interest and
// level by title; the interest and the level always narrow (an AND), never re-rank
function metierHits(rows, q, interet, niveau) {
  const band = MT_NIVEAUX.find((b) => b[0] === niveau);
  const keep = (r) => (interet === "" || (r[10] || []).includes(Number(interet))) && (!band || (r[11] !== null && r[11] !== undefined && band[2](r[11])));
  const byTitle = (a, b) => FR_COLL.compare(a[1][6] || a[1][1], b[1][6] || b[1][1]);
  if (!mfold(q)) return { hits: interet === "" && !band ? [] : rows.filter(keep).map((r) => [0, r]).sort(byTitle), close: false };
  const hits = rows.filter(keep).map((r) => [metierMatch(q, r[1], r[5]), r]).filter(([sc]) => sc > 0)
    .sort((a, b) => b[0] - a[0] || a[1][1].length - b[1][1].length || a[1][1].localeCompare(b[1][1], "fr"));
  const close = !!hits.length && hits[0][0] < 10;               // no job has every word: the closest ones, said so
  return { hits: close ? hits.slice(0, 10) : hits.filter(([sc]) => sc >= 10), close };
}
function metierCard(r) {
  const lvl = r[2] ? `<span class="badge mt-lvl">${esc(r[2])}</span>` : "";
  return `<li class="mt-card"><a class="mt-title" href="#/metiers/${esc(r[0])}">${esc(r[6] || r[1])}</a>
    ${r[9] ? `<p class="mt-acc small">${esc(r[9])}</p>` : ""}
    <p class="mt-meta small">${lvl}<span>${esc(metierDepart(r))}</span></p></li>`;
}
async function viewMetiers(id, from = "") {
  if (id) return viewMetier(id, /^\d{1,9}$/.test(from) ? from : "");
  if (!METIERS) {
    // first visit: the catalogue may arrive after the user went elsewhere (Codex): only this view may still be filled
    $view.dataset.rendered = "metiers:loading";
    const cat = await api("/api/metiers");
    METIERS = METIERS || cat;
    if ($view.dataset.rendered !== "metiers:loading") return;
  }
  const ints = Array.isArray(METIERS.interets) ? METIERS.interets : [];
  const st = { q: mtSession("metierQ"), interet: mtSession("metierInt"), niveau: mtSession("metierNiv"), n: MT_PAGE };
  if (!/^\d{1,2}$/.test(st.interet) || !ints[Number(st.interet)]) st.interet = "";   // a stored choice is never trusted
  if (!MT_NIVEAUX.some((b) => b[0] === st.niveau)) st.niveau = "";
  const byCount = ints.map((x, i) => [i, x]).sort((a, b) => b[1][2] - a[1][2] || FR_COLL.compare(a[1][1], b[1][1]));
  const pill = ([i, x]) => `<button type="button" data-mt-int="${i}" aria-pressed="${st.interet === String(i)}">${esc(x[1])} <span class="muted small">${fmt(x[2])}</span></button>`;
  $view.innerHTML = `${explorerViews("metiers")}<div class="card"><h1 data-title="Du métier aux formations">Du métier aux formations ${tip("metier_formations")}</h1>
    <p class="small">Cherchez un métier, ou partez de ce que vous aimez : la page d'un métier montre les études qui y mènent et les formations Parcoursup où elles commencent.</p>
    <p class="small liens-rang"><a href="#/interets">Vous ne savez pas quoi faire ? Partez de plusieurs centres d'intérêt à la fois</a>
      · <a href="#/metiers-apres">Vous avez déjà une idée d'études ? Voyez les métiers après chaque parcours</a></p>
    <input id="mq" class="wide" type="search" placeholder="Ex. infirmière, comptable, développeur web…" value="${esc(st.q)}" autocomplete="off" aria-label="Métier recherché">
    <fieldset class="mt-niv"><legend class="small">Niveau d'études minimum</legend><div class="obs-pills mt-pills">
      <button type="button" data-mt-niv="" aria-pressed="${st.niveau === ""}">Tous</button>
      ${MT_NIVEAUX.map(([k, lab]) => `<button type="button" data-mt-niv="${k}" aria-pressed="${st.niveau === k}">${esc(lab)}</button>`).join("")}</div></fieldset>
    ${ints.length ? `<div class="mt-ints" id="mints"><h2>Explorer par centre d'intérêt</h2>
      <div class="obs-pills mt-pills">${byCount.slice(0, MT_INT_FIRST).map(pill).join("")}</div>
      ${byCount.length > MT_INT_FIRST ? `<details class="mt-more"${st.interet !== "" && byCount.findIndex(([i]) => String(i) === st.interet) >= MT_INT_FIRST ? " open" : ""}><summary>Les ${fmt(byCount.length - MT_INT_FIRST)} autres centres d'intérêt</summary>
        <div class="obs-pills mt-pills">${byCount.slice(MT_INT_FIRST).map(pill).join("")}</div></details>` : ""}
      <p class="muted small">Les centres d'intérêt sont ceux de l'Onisep (licence ODbL) ; le nombre indique combien de métiers en relèvent.</p></div>` : ""}
    <p class="muted small">La recherche se fait dans votre navigateur : ce que vous tapez ou choisissez n'est pas envoyé au site. ${fmt(METIERS.rows.length)} métiers des fiches Onisep.</p>
    <div id="mres"></div></div>`;
  $view.dataset.rendered = "metiers";
  const box = document.getElementById("mres"), input = document.getElementById("mq"), mints = document.getElementById("mints");
  const run = () => {
    st.q = input.value;
    if (mints) mints.hidden = !!mfold(st.q);                       // typing: the results come right under the field
    mtSession("metierQ", st.q); mtSession("metierInt", st.interet); mtSession("metierNiv", st.niveau);
    const { hits, close } = metierHits(METIERS.rows, st.q, st.interet, st.niveau);
    const clear = st.interet !== "" || st.niveau ? `<button type="button" class="linkish" data-mt-clear>Effacer le centre d'intérêt et le niveau</button>` : "";
    const picked = [st.interet !== "" ? ints[Number(st.interet)][1] : "", st.niveau ? MT_NIVEAUX.find((b) => b[0] === st.niveau)[1] : ""].filter(Boolean);
    if (!mfold(st.q) && !picked.length) {
      box.innerHTML = `<p class="small">Exemples : ${MT_EXEMPLES.map((e) => `<button type="button" class="linkish" data-mt-ex="${esc(e)}">${esc(e)}</button>`).join(" · ")}</p>`;
    } else if (!hits.length) {
      box.innerHTML = `<p class="muted" role="status">Aucun métier trouvé${picked.length ? ` avec : ${esc(picked.join(", "))}` : ""}.</p>${clear}`;
    } else {
      const shown = hits.slice(0, st.n);
      box.innerHTML = `<p class="small mt-count" role="status"><strong>${fmt(hits.length)} métier${hits.length > 1 ? "s" : ""}</strong>${picked.length ? ` · ${esc(picked.join(" · "))}` : ""}</p>
        ${close ? `<p class="muted small">Aucun métier ne contient tous ces mots : voici les plus proches.</p>` : ""}
        ${clear}<ul class="mt-list">${shown.map(([, r]) => metierCard(r)).join("")}</ul>
        ${hits.length > shown.length ? `<button type="button" class="btn-sec" data-mt-more>Voir plus de métiers (${fmt(hits.length - shown.length)})</button>` : ""}`;
    }
  };
  input.oninput = () => { st.n = MT_PAGE; run(); };
  $view.querySelector(".card").addEventListener("click", (ev) => {
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.mtInt !== undefined) {
      st.interet = st.interet === b.dataset.mtInt ? "" : b.dataset.mtInt;
      $view.querySelectorAll("[data-mt-int]").forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.mtInt === st.interet)));
    } else if (b.dataset.mtNiv !== undefined) {
      st.niveau = b.dataset.mtNiv;
      $view.querySelectorAll("[data-mt-niv]").forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.mtNiv === st.niveau)));
    } else if (b.dataset.mtEx !== undefined) {
      input.value = b.dataset.mtEx;
    } else if (b.dataset.mtClear !== undefined) {
      st.interet = ""; st.niveau = "";
      $view.querySelectorAll("[data-mt-int]").forEach((x) => x.setAttribute("aria-pressed", "false"));
      $view.querySelectorAll("[data-mt-niv]").forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.mtNiv === "")));
    } else if (b.dataset.mtMore !== undefined) {
      st.n += MT_PAGE; run(); return;
    } else return;
    st.n = MT_PAGE; run();
  });
  run();
  if (matchMedia("(min-width: 721px)").matches) { input.dataset.pose = "1"; input.focus(); }   // never opens a phone's keyboard over the interests; `pose`: focused by the page, not by the student
}
// owner, 2026-11-14: the route from the bac to the job (parcours.py), inside the Sprint 12 block (red team M6 reads it whole).
// Entries are GROUPS of Parcoursup formations (a diploma, a programme), ranked by their places in the latest campaign; the first
// ones that gather 80 % of them are open, the others folded. Places are a proxy: no open data counts who reached a job by which
// route. A job that needs no higher studies says so and links the Onisep sheet of its diploma (outside Parcoursup).
const PA_HOW = { direct: "le diplôme se prépare directement sur Parcoursup", graphe: "chaîne des poursuites d'études de l'Onisep",
  regle: "voie d'accès officielle de ce type de diplôme", nom: "voie d'accès officielle, d'après le nom du métier", voisin: "voie d'un métier proche (Onisep)", acces: "licence citée par l'Onisep pour ce métier" };
// PR M3 (owner, 2026-12-01): ONE list of formations per route, the route drawn as steps. The rows are the entry's own
// formations (the group its count sums), each with its official access rate and places as published and the vœu button; the
// formation the student came from first, then the nearest to the town of « Mon profil » (computed here, the town never sent),
// else the profile's académie first; never an order by a figure. The first PA_FIRST rows show, the others on demand.
const PA_FIRST = 10;
function paOrder(rows, from) {
  const v = villeDepart(), prof = store.get("profile", {}) || {};
  const home = typeof prof.academie === "string" ? prof.academie : "";
  const km = (f) => (v && Number.isFinite(f[7]) && Number.isFinite(f[8]) ? haversineKm(v.lat, v.lon, f[7], f[8]) : null);
  const out = rows.map((f, i) => ({ f, i, km: km(f) }));
  out.sort((a, b) => (b.f[0] === from) - (a.f[0] === from)
    || (v ? (a.km ?? 1e9) - (b.km ?? 1e9) : (b.f[3] === home) - (a.f[3] === home)) || a.i - b.i);
  return { rows: out, how: v ? `les plus proches de ${villeLabel(v)} d'abord` : home ? "votre académie d'abord" : "par académie et par ville" };
}
function paFormRow({ f, km }, from, hide) {
  const [cod, etab, ville, acad, places, lib, taux, , , paid] = f;
  return `<li class="pa-f"${hide ? " hidden" : ""}><div class="pa-f-main"><a href="#/f/${esc(cod)}">${esc(etab)}</a>${cod === from ? ' <span class="badge exact">la formation que vous regardiez</span>' : ""}${paidBadge({ paid, cod_aff_form: cod }, " ")}
    <div class="muted small">${lib ? `${esc(lib)} · ` : ""}${esc(ville || "")}${acad ? ` (${esc(acadLabel(acad))})` : ""}${km != null ? ` · ${fmt(Math.round(km))} km` : ""}</div>
    <div class="small">Taux d'accès officiel ${taux != null ? `${fmt(taux)} %, tous candidats` : "non publié"}${places != null ? ` · ${fmt(places)} places` : ""}</div></div>${voeuButton(cod)}</li>`;
}
// PR T5 (owner, 2026-12-03): a route's formations in fee-charging private establishments are COUNTED (the routes keep their
// order by places); the count is over the route's own listed formations, the same rows the badges mark
function paPaidLine(forms) {
  const all = forms || [], n = all.filter((x) => x[9]).length;
  if (!n) return "";
  return `<div class="small pa-paid">${n === all.length ? (n > 1 ? `Les ${fmt(n)} formations sont` : "Cette formation est") : `${fmt(n)} formation${n > 1 ? "s" : ""} sur ${fmt(all.length)} ${n > 1 ? "sont" : "est"}`} dans des établissements privés payants.</div>`;
}
function paRoute(r, d, from = "") {
  const e = r.entree_info || {};
  // PR M1: a step reached through ONE school's diploma is named generically, the school « par exemple » (parcours.generic_step)
  const steps = (r.etapes || []).map((s) => `<li><span class="pa-k">Puis</span> <span class="pa-step">${esc(s.libelle)}${s.niveau ? ` <span class="muted">(${esc(s.niveau)})</span>` : ""}</span>${s.exemple ? `<div class="muted small">par exemple : ${esc(s.exemple)}</div>` : ""}</li>`);
  // PR M1: the parcours / options Onisep publishes apart but the same Parcoursup formations prepare: one route (merge_routes)
  const vars = Array.isArray(e.variantes) && e.variantes.length ? `<div class="small pa-var">${e.mot ? `${fmt(e.variantes.length)} ${e.mot === "option" && e.variantes.length > 1 ? "options" : e.mot === "option" ? "option" : "parcours"} : ` : "Aussi : "}${e.variantes.map(esc).join(" · ")}</div>` : "";
  // the entry's own formations, exactly the group its count and places count (Codex: a search on its label found only part)
  const { rows, how } = paOrder(r.formations || [], from);
  const mine = rows.some((x) => x.f[0] === from);
  const list = rows.length ? `<details class="dip pa-forms"${mine ? " open" : ""}><summary>Voir ${rows.length < e.n_formations ? `${fmt(rows.length)} des ${fmt(e.n_formations)}` : `les ${fmt(rows.length)}`} formation${rows.length > 1 ? "s" : ""} <span class="muted small">(${esc(how)})</span></summary>
    <ul class="pa-flist">${rows.map((x, k) => paFormRow(x, from, k >= PA_FIRST + (mine ? 1 : 0))).join("")}</ul>
    ${rows.length > PA_FIRST + (mine ? 1 : 0) ? `<button type="button" class="btn-sec" data-pa-more>Voir les ${fmt(rows.length - PA_FIRST - (mine ? 1 : 0))} autres formations</button>` : ""}</details>` : "";
  return `<li class="pa-route"><ol class="pa-steps"><li><span class="pa-k">Après le bac</span> <strong class="pa-entry">${esc(e.libelle || "")}</strong>${vars}
    <div class="muted small">${fmt(e.n_formations)} formation${e.n_formations > 1 ? "s" : ""} ${e.carte_session ? `sur la carte Parcoursup ${esc(e.carte_session)} · nouvelle voie, pas encore dans les chiffres du ministère` : `sur Parcoursup ${esc(d.session)}${e.places != null ? ` · ${fmt(e.places)} places` : ""}`} · ${esc(PA_HOW[r.comment] || "")}</div>${e.carte_session ? `<button type="button" class="btn-sec" data-pa-q="${esc(e.recherche || "")}">Voir ces licences dans la recherche</button>` : ""}${paPaidLine(r.formations)}</li>${steps.join("")}</ol>${list}</li>`;
}
function parcoursCard(p, d, from = "") {
  if (!p) return "";
  // audit 8 twelfth pass (Léa, « Contrôleur de gestion »: engineering schools and CPGE first): among the main routes, those Onisep
  // links to this job's diplomas come before the family rules (engineering, business, CPGE...), each group in the places' order
  const famille = (r) => (r.regle && !String(r.regle).startsWith("master") ? 1 : 0);
  const main = (p.routes || []).filter((r) => r.principale).map((r, i) => [r, i]).sort((a, b) => famille(a[0]) - famille(b[0]) || a[1] - b[1]).map((x) => x[0]),
    rest = (p.routes || []).filter((r) => !r.principale);
  const PA_CIBLES = 3;                                                 // the first diplomas, the others counted
  const allC = p.cibles || [];
  const cibles = allC.slice(0, PA_CIBLES).map((c) => `<a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.libelle)} ↗</a>${c.niveau ? ` <span class="muted">(${esc(c.niveau)})</span>` : ""}`).join(" · ")
    + (allC.length > PA_CIBLES ? ` et ${fmt(allC.length - PA_CIBLES)} autre${allC.length - PA_CIBLES > 1 ? "s" : ""} (liste plus bas)` : "");
  let head;
  if (p.statut === "sans_postbac") {
    head = `<div class="info"><p><strong>Ce métier ne demande pas d'études après le bac.</strong> Il s'apprend avec un diplôme comme : ${cibles || "voir la fiche Onisep du métier"}. ${(p.routes || []).some((r) => r.comment === "direct") ? "Parcoursup propose aussi des formations qui y préparent : voyez-les plus bas." : "Ces diplômes se préparent hors de Parcoursup (lycée professionnel, apprentissage, CFA)."}</p></div>`;
  } else if (p.statut === "hors_parcoursup") {
    head = `<div class="info"><p><strong>Pas de voie Parcoursup identifiée pour ce métier.</strong> On y accède le plus souvent par un concours, un doctorat ou une école recrutant après un premier diplôme.${cibles ? ` Diplômes cités par l'Onisep : ${cibles}.` : ""}</p></div>`;
  } else {
    head = `<p class="small">Les études commencent sur Parcoursup par une de ces voies, puis passent par les étapes indiquées.${cibles ? ` Diplôme visé : ${cibles}.` : ""} Le taux d'accès de chaque formation compte tous les candidats : le chiffre de votre bac et votre zone sont sur sa page. Ce sont des résultats passés, pas des pronostics.</p>`;
  }
  const voisins = (p.voisins || []).length ? `<p class="small muted">L'Onisep ne relie aucun diplôme à ce métier : ces voies sont celles de métiers proches (${p.voisins.map((v) => `<a href="#/metiers/${esc(v.id)}">${esc(v.nom || v.id)}</a>`).join(", ")}).</p>` : "";
  // a route holding the formation the student came from is never folded under « Autres voies »
  const has = (r) => !!from && (r.formations || []).some((f) => f[0] === from);
  const open = main.concat(rest.filter(has)), folded = rest.filter((r) => !has(r));
  const routes = open.length ? `${p.statut === "sans_postbac" ? `<h3>Pour aller plus loin après le bac</h3>` : `<h3>Les voies principales</h3>`}<ul class="pa-list">${open.map((r) => paRoute(r, d, from)).join("")}</ul>` : "";
  const more = folded.length ? `<details class="dip"><summary>Autres voies (${fmt(folded.length)})</summary><ul class="pa-list">${folded.map((r) => paRoute(r, d, from)).join("")}</ul></details>` : "";
  // audit 8 (second pass): two rules with the same sentence print it once
  const regles = [...new Set((p.regles || []).map((g) => g.texte))].map((t) => `<li>${lpsText(t)}</li>`).join("");
  const acces = p.acces ? `<details class="dip"><summary>Ce que dit l'Onisep sur l'accès au métier</summary>${p.acces.split("\n").map((x) => `<p class="small">${esc(x)}</p>`).join("")}<p class="muted small">Source : Onisep, Idéo (licence ODbL).</p></details>` : "";
  const m = p.mesure;
  return `<div class="card pa-card"><h2>Le chemin vers ce métier</h2>${head}${voisins}${routes}${more}
    ${regles ? `<ul class="small pa-rules">${regles}</ul>` : ""}${acces}
    ${(p.routes || []).length ? `<p class="muted small">Les voies sont rangées par nombre de places sur Parcoursup ${esc(d.session)} : les premières regroupent 80 % des places. Ce n'est pas le nombre de personnes qui exercent ce métier après chaque voie, que personne ne publie.${m && m.couverture != null ? ` Une voie Parcoursup est trouvée pour ${fmt(100 * m.couverture)} % des ${fmt(m.a_besoin)} métiers qui demandent des études supérieures.` : ""}</p>` : ""}</div>`;
}
// PR M3: the sheet's whole presentation and Onisep's interests open the first tab (only its first sentence sits under the title:
// L'essentiel stays on the first phone screen, red team X7)
function metierBref(d, ints) {
  const more = d.accroche && d.accroche !== d.accroche_courte;
  if (!more && !ints.length) return "";
  return `<div class="card mt-bref"><h2>Le métier</h2>${more ? d.accroche.split("\n").map((x) => `<p class="mt-accroche">${esc(x)}</p>`).join("") : ""}
    ${ints.length ? `<p class="small mt-tags"><span class="muted">Centres d'intérêt :</span> ${ints.map((x) => `<span class="badge">${esc(x)}</span>`).join(" ")}</p>` : ""}
    <p class="muted small">Source : Onisep, Idéo (licence ODbL).</p></div>`;
}
// PR R1 (owner, 2026-12-01): L'essentiel's AI tile in a few words (the regime the robustesse card says in full), else the OIT range
function metierIaTile(d, tile, iaSpan) {
  const reg = d.robustesse && d.robustesse.regime_ia;
  if (reg && ROB_REGIME_COURT[reg]) return tile("avenir", "IA générative", `<span class="text">${esc(ROB_REGIME_COURT[reg])}</span>`, "selon les tâches du métier ; pas un risque de perte d'emploi");
  return tile("avenir", "IA générative", iaSpan ? `<span class="text">${esc(iaSpan)}</span>` : "—", iaSpan ? "note de 0 à 1 des tâches (Organisation internationale du travail)" : "pas de mesure pour ce métier");
}
// PR R1: the job's demand to 2035 as positions to fill per 100 jobs (Cedefop, the figure of the robustesse card), else the 2030 reading
function metierEmploiTile(d, tile, r2030, n2030) {
  const c = (d.robustesse && d.robustesse.composantes) || {};
  if (c.cedefop_taux != null) return tile("avenir", "Emploi d'ici 2035", `${robNum(Math.max(0, c.cedefop_taux * 100))} pour 100`, "postes à pourvoir pour 100 emplois actuels, départs à la retraite compris (Cedefop)");
  return tile("avenir", "Emploi d'ici 2030", r2030 ? `<span class="text">${esc(r2030)}</span>` : "—", n2030);
}
// PR R1: the figures per source (Métiers 2030, BMO, OIT, the official codes), folded under the one robustesse card, never removed
// PR S2 (owner, 2026-12-01): « Combien on gagne » — the Insee MEAN net monthly salary (full-time equivalent) of each profession of
// the job's official families, private sector and civil service apart, with the under-30s of the same profession; the RANGE over
// professions, never an average; professions by headcount, never by salary; never « vous gagnerez »
// PR S3: the professions of the job's families often exercised on one's own account (farmers, craftsmen, shopkeepers, business
// owners, liberal professions): an independent's income is not a salary, the Insee figures count only employees; named, folded
function salCompteNote(x) {
  const l = x.a_son_compte || [];
  if (!l.length) return "";
  const qui = x.qui_a_son_compte ? esc(x.qui_a_son_compte) : "Une partie des personnes qui font ce métier";      // « La plupart des avocats »: Onisep's own words, job by job
  const intro = x.status === "a_son_compte"
    ? "Ce métier s'exerce à son compte : les revenus des indépendants ne sont pas des salaires, l'Insee n'en publie pas ici."
    : x.status === "ok" ? `${qui} travaillent à leur compte. Leurs revenus ne sont pas des salaires : ces chiffres ne comptent que les salariés.`
    : `${qui} travaillent à leur compte : leurs revenus ne sont pas des salaires.`;
  return `<p class="small sal-compte">${intro}</p><details class="small sal-compte-liste"><summary>Professions exercées à son compte (${fmt(l.length)})</summary><ul>${l.map((p) => `<li>${esc(p.libelle || p.pcs)}</li>`).join("")}</ul></details>`;
}
// PR S3: the salaried professions of the job's families with no Insee figure (a 2003 profession the salary nomenclature splits,
// or one Insee does not publish): named, folded, never given another profession's figure
function salSansChiffre(x) {
  const l = x.sans_chiffre || [];
  if (!l.length) return "";
  return `<details class="small sal-sans"><summary>Professions sans salaire publié par l'Insee (${fmt(l.length)})</summary><p>Leur code de 2003 a été découpé dans la nomenclature des salaires, ou l'Insee ne publie pas leur salaire : aucun chiffre n'est repris d'une autre profession.</p><ul>${l.map((p) => `<li>${esc(p.libelle || p.pcs)}</li>`).join("")}</ul></details>`;
}
// sprint 12 (owner, 2026-12-30): the figure is a PROFESSION's, and the page says whose. `autre_profession` (salaires_metier.for_metier):
// every profession the official tables reach is another job: no headline, one sentence, the figures folded under their own names
function salNom(p) { return `«\u00a0${esc(p.libelle || p.pcs)}\u00a0»`; }
// 31 December 2026 (owner): what holds for every figure of the page, said beside them (the employees of farms are not in the private file)
function salNotes(x) { return (x.notes || []).length ? `<p class="small sal-notes">${x.notes.map(esc).join(" ")}</p>` : ""; }
function salDeQui(x) {
  const ps = x.professions || [], s = (x.fourchette || {}).prive ? "prive" : "public", v = (p) => p[s] && p[s].moyenne;
  if (ps.length === 1) return x.nom_propre ? "" : `<p class="small sal-qui">C'est la moyenne de la profession ${salNom(ps[0])}.${ps[0].note ? ` ${esc(ps[0].note)}` : ""}</p>`;
  const l = ps.filter((p) => v(p) != null).sort((a, b) => v(a) - v(b)), bas = l[0], haut = l[l.length - 1];
  if (l.length === 1) return `<p class="small sal-qui">Ce chiffre est la moyenne de la profession ${salNom(bas)}.</p>`;
  return l.length > 1 && v(bas) !== v(haut) ? `<p class="small sal-qui">Le chiffre le plus bas : ${salNom(bas)}. Le plus haut : ${salNom(haut)}.</p>` : "";
}
// 31 December 2026 (owner's « plan complet » of 30 December 2026): several professions and ONE private figure (a « conseiller principal d'éducation »
// read the « Surveillants » alone): both sectors first, each with its profession and its year, the closest profession to the job in front
// (salaires_metier.ouverture, a table read by hand). One published mean each, or the lowest and the highest; nothing computed.
// 31 December 2026 (owner: « ok préviens-moi quand les salaires des moins de 30 ans sont prêts »): Insee publishes the mean of the under-30s in the
// civil service too. For the whole job, only what salaires_metier._jeunes sends; when ONE of its several professions has that mean, it is named
// (the job's own profession may be one Insee gives no such mean for: no other's instead, and the page says it)
function salJeuneSeul(x, s) {
  const tous = x.professions || [], l = tous.filter((p) => p[s]), y = l.filter((p) => p[s].moins_30 != null);
  const autres = (n) => (n ? ` Le tableau donne celui d'${n > 1 ? "autres professions" : "une autre profession"}.` : ""), a = tous.find((p) => p.pcs === x.moins_30_absent);
  if (a) return `La profession de ce métier est ${salNom(a)}. L'Insee ne publie pas de chiffre pour ses moins de 30 ans.${autres(tous.filter((p) => ["prive", "public"].some((k) => p[k] && p[k].moins_30 != null)).length)}`;
  const p = l.find((q) => q.pcs === (x.moins_30_retire || {})[s]);              // the job's OWN profession is the one not shown: nobody else's instead, and why
  if (p) return `La profession de ce métier est ${salNom(p)}. ${esc(p.note)}${autres(y.length)}`;
  return l.length > 1 && y.length === 1 ? `<strong>${salEur(y[0][s].moins_30)}</strong> net par mois en moyenne pour les moins de 30 ans de la profession ${salNom(y[0])}. Ce chiffre porte sur ${s === "prive" ? "les salariés du privé" : "la fonction publique"} en ${esc((x.annees || {})[s])} ; il n'est pas donné pour les autres professions.` : "";
}
// how many professions of each sector the under-30 range shown covers, when it leaves some out: said in the tab and on the tile
function salCouvre(x, secteurs = ["prive", "public"]) {
  return secteurs.flatMap((s) => {
    const l = (x.professions || []).filter((p) => p[s]), n = l.filter((p) => p[s].moins_30 != null).length;
    return (s === "prive" ? x.fourchette_moins_30 : x.fourchette_moins_30_public) && n < l.length ? [{ s, n, sur: l.length }] : [];
  });
}
function salDeux(x) { return ["prive", "public"].every((s) => (x.professions || []).some((p) => p[s])); }      // both sectors on the page: a sentence says which one it counts
function salCouvreDit(x) {
  return salCouvre(x).map((c, i) => `${salDeux(x) ? `Dans ${c.s === "prive" ? "le privé" : "la fonction publique"}, ${i ? "il" : "le chiffre des moins de 30 ans"}` : "Le chiffre des moins de 30 ans"} est donné pour ${fmt(c.n)} des ${fmt(c.sur)} professions.`).join(" ");
}
function salOuvert(x) {
  const de = new Map((x.professions || []).map((p) => [p.pcs, p]));
  return (x.ouverture || []).map(({ secteur: s, pcs }) => {
    const l = pcs.map((c) => de.get(c));
    const m = l[0][s].moins_30, j = l.length === 1 ? (m != null ? [m, m] : null) : s === "prive" ? x.fourchette_moins_30 : x.fourchette_moins_30_public;
    return { s, l, j, an: (x.annees || {})[s], r: [l[0][s].moyenne, l[l.length - 1][s].moyenne], ou: s === "prive" ? "dans le privé" : "dans la fonction publique" };
  });
}
function salOuverture(x) {
  const ouv = salOuvert(x), dits = new Set(ouv.flatMap((o) => o.l));
  return ouv.map((o) => {
    const fin = `net par mois en moyenne ${o.ou} en ${esc(o.an)}`, seul = o.l.length > 1 ? salJeuneSeul(x, o.s) || salCouvre(x, [o.s]).map((c) => `Le chiffre des moins de 30 ans est donné pour ${fmt(c.n)} des ${fmt(c.sur)} professions.`).join("") : "";
    const jeunes = (!o.j ? "" : o.j[0] === o.j[1] ? ` Pour les moins de 30 ans : <strong>${salEur(o.j[0])}</strong>.` : ` Pour les moins de 30 ans : de <strong>${salEur(o.j[0])} à ${salEur(o.j[1])}</strong>, selon la profession.`) + (seul && ` ${seul}`);
    return `<p class="mt-accroche sal-ouvre">${o.l.length === 1 ? `<strong>${salEur(o.r[0])}</strong> ${fin}, pour la profession ${salNom(o.l[0])}.${jeunes}`
      : o.r[0] === o.r[1] ? `<strong>${salEur(o.r[0])}</strong> ${fin}.${jeunes}`
      : `De <strong>${salEur(o.r[0])} à ${salEur(o.r[1])}</strong> ${fin}, selon la profession. Le chiffre le plus bas : ${salNom(o.l[0])}. Le plus haut : ${salNom(o.l[1])}.${jeunes}`}</p>`;
  }).join("") + (x.professions.some((p) => !dits.has(p)) ? `<p class="small sal-toutes">Le tableau donne toutes les professions reliées à ce métier.</p>` : "");
}
// 31 December 2026 (owner: « oui, affiche la phrase de l'Onisep avec l'avertissement »): Onisep's sentence on a beginner's GROSS salary, word for
// word, in a block of its own and never on the « Salaire » tile; an amount under today's Smic is out of date: the sentence is not shown
// (salaires_metier.debutant), and a page without any figure says why
function metierDebutantCard(d) {
  const x = d.salaire_debutant, s = d.salaires || {}, droit = s.status === "revenu";
  if (!x) return "";
  const lien = (url, texte) => `<a href="${esc(url)}" target="_blank" rel="noopener">${texte}\u00a0↗</a>`;
  const dit = (x.phrases || []).join(" "), des = (dit.match(/\d{3,}/g) || []).length > 1, primes = s.status === "ok" && /hors primes?\b/.test(dit);      // several amounts; bonuses left out
  const corps = x.status !== "phrase"
    ? `<p>L'Onisep donne un salaire de débutant, mais ${x.partiel ? "au moins un des montants" : "il"} est inférieur au ${lien(x.smic_url, "Smic actuel")}. Nous ne l'affichons pas.</p>`
    : `${x.phrases.map((p) => `<p class="mt-accroche">«\u00a0${esc(p)}\u00a0»</p>`).join("")}${x.precision ? `<p class="small">${esc(x.precision)}</p>` : ""}
    <p class="small">${s.status === "solde" ? `${des ? "Ce sont des salaires bruts" : "C'est un salaire brut"} et sans les primes. Ne ${des ? "les" : "le"} comparez pas à la moyenne ci-dessus, qui est nette et avec primes.`
      : droit ? "C'est un salaire brut par mois. Ne le comparez pas au revenu par an ci-dessus : ce n'est pas la même situation."
      : `${des ? "Ce sont des salaires bruts" : "C'est un salaire brut"}${primes ? " et sans les primes" : ", avant cotisations"}. Ne ${des ? "les" : "le"} comparez pas ${s.status !== "ok" ? "aux salaires nets de ce site" : s.professions.length > 1 ? "aux salaires nets de l'Insee ci-dessus" : "au salaire net de l'Insee ci-dessus"}.`}</p>
    <p class="small">L'Onisep ne dit pas de quelle année ${des ? "datent ces montants, ni comment ils sont calculés" : "date ce montant, ni comment il est calculé"}.</p>`;
  return `<div class="card" id="salaire-debutant"><h2>${droit ? `${esc(s.professionnels.replace(/s$/, ""))} salarié débutant` : "Salaire du débutant"}, selon l'Onisep</h2>${corps}
    <p class="muted small">Source : ${lien(d.url, "Onisep, Idéo-Fiches métiers")}, fichier de ${esc(x.fichier)} (licence ODbL).</p></div>`;
}
// 31 December 2026 (owner: « ok préviens-moi quand les fiches armées et droit sont en prod »): the pay of a military CATEGORY, as the ministry of
// the Armed Forces publishes it (salaires_metier.solde), with who is counted. Two categories: two lines, never a range nor a mean of both.
// The armed forces (2023) and the gendarmerie (2022) never share a page
function salLien(url, texte, titre) { return `<a href="${esc(url)}"${titre ? ` title="${esc(titre)}"` : ""} target="_blank" rel="noopener">${texte}\u00a0↗</a>`; }
// The ministry's note says « toute l'année » under the mean (figure 1), not under the median and the deciles (figure 3): two scopes, both said
function salSoldeCard(x) {
  const l = x.categories || [], a = l[0], gend = x.ensemble === "gendarmerie", an = esc(x.annee), ligne = (t) => `<p class="small">${t}</p>`;
  const head = `<h2>Combien gagnent les ${gend ? "gendarmes" : "militaires"} ?</h2>`;
  if (x.status === "sans_grade") return `<div class="card" id="salaires">${head}<p class="mt-accroche">La solde (le salaire d'un militaire) dépend du grade. La fiche de l'Onisep ne précise pas le grade de ce métier : nous n'affichons pas de chiffre.</p></div>`;
  const prec = (x.precisions || []).map((t) => ligne(esc(t))).join("");
  const lead = l.length > 1 ? `<p>La solde (le salaire d'un militaire) dépend du grade.</p>${l.map((c) => `<p class="mt-accroche">${esc(c.voie)} : <strong>${salEur(c.moyenne)}</strong> net par mois en moyenne.</p>`).join("")}
    ${ligne(`Moyennes de ${an}, primes comprises, pour toutes les armées, sans la gendarmerie.`)}${prec}${ligne("Chaque moyenne est celle de toute la catégorie, pas celle de ce métier ni celle d'un débutant.")}`
    : `${x.origine ? ligne(esc(x.origine)) : ""}<p class="mt-accroche"><strong>${salEur(a.moyenne)}</strong> net par mois en moyenne</p>
    ${ligne(`${esc(a.nom)} ${gend ? "de la gendarmerie" : "des armées"}, en ${an}, primes comprises.`)}
    ${ligne(`La moitié d'entre eux ont moins de ${salEur(a.mediane)} net par mois. Un sur dix a moins de ${salEur(a.d1)}, un sur dix a plus de ${salEur(a.d9)}.`)}
    ${ligne(!gend ? "C'est la moyenne de toute la catégorie, pas celle de ce métier ni celle d'un débutant." : a.nom === "Officiers" ? "C'est la moyenne de tous les officiers de la gendarmerie, pas celle d'un débutant." : "C'est la moyenne de toute la catégorie, pas celle d'un débutant.")}${prec}`;
  const champ = gend ? `Les élèves, les volontaires et les réservistes ne sont pas comptés.${a.nom === "Officiers" ? "" : " Un gendarme adjoint volontaire n'est donc pas compté."} Montants arrondis à l'euro.`
    : (l.length > 1 ? "Sont comptés les militaires affectés en France, outre-mer compris, toute l'année." : "Sont comptés les militaires affectés en France, outre-mer compris. Pour la moyenne, ce sont ceux qui y étaient affectés toute l'année.") + " Les gendarmes, les élèves et les volontaires ne sont pas comptés. La direction générale de l'armement (DGA) et le contrôle général des armées (CGA) non plus.";
  const source = gend ? `${salLien(x.url, "« La rémunération des personnels militaires de la Gendarmerie en 2022 »")}, Ecodef Statistiques n° 239, mars 2024, figures 3 et 6 (licence ouverte 2.0).`
    : `${salLien(x.url, "« La rémunération des personnels militaires des armées en 2023 »")}, Ecodef Statistiques n° 266, figures 1 à 3. Données mises en ligne en août 2025 (licence ouverte 2.0).`;
  return `<div class="card" id="salaires">${head}${lead}
    <p class="muted small">${champ}</p><p class="muted small">Source : ministère des Armées, Observatoire économique de la défense. ${source}</p></div>`;
}
// The income of a legal profession on its own account (salaires_metier.revenu_droit): an office's result per professional, a year, in thousands of
// euros. Never a salary, never divided by twelve; the median and the quartiles are the offices'; the mean folded, and none when it is not sent
const salMille = (k) => `${fmt(k)}\u00a0000\u00a0€`;
function salDroitCard(x) {
  const L = { office: ["un office", "de l'office", "d'un office", "un"], greffe: ["un greffe", "du greffe", "d'un greffe", "un"], étude: ["une étude", "de l'étude", "d'une étude", "une"] }[x.lieu];
  const lieu = esc(x.lieu), pro = esc(x.professionnels), pros = pro.toLowerCase(), notaire = pros === "notaires", ligne = (t) => `<p class="small">${t}</p>`;
  const estime = "C'est une estimation d'un rapport officiel, arrondie au millier d'euros.", hors = `Les ${pros} salariés ne sont pas comptés.`;
  return `<div class="card" id="salaires"><h2>Combien gagne-t-on à son compte dans ce métier ?</h2>
    <p class="mt-accroche">${notaire ? `À son compte : <strong>${salMille(x.mediane_k)}</strong> par an, revenu médian estimé` : `<strong>${salMille(x.mediane_k)}</strong> par an : revenu médian estimé, à son compte`}</p>
    ${ligne(`${pro} à leur compte, en ${esc(x.annee)}.`)}
    ${ligne(`${x.lieu === "greffe" ? "" : `${L[0][0].toUpperCase()}${L[0].slice(1)} est le cabinet où ils travaillent. `}Dans la moitié des ${lieu}s, ce revenu est plus bas. Dans ${L[0]} sur quatre, il est sous ${salMille(x.quartiles_k[0])}. Dans ${L[3]} sur quatre, il dépasse ${salMille(x.quartiles_k[1])}.`)}${x.reponses ? ligne(esc(x.reponses)) : ""}
    ${ligne(`Ce n'est pas un salaire, ni le revenu d'un débutant. C'est le résultat ${L[1]} (ses recettes moins ses dépenses), divisé par le nombre de ${notaire ? "notaires" : "professionnels"} à leur compte. Ce qu'ils se versent n'est pas compté dans les dépenses.`)}
    ${ligne(`Ce revenu est compté avant impôt. Selon le statut ${L[1]}, les cotisations sociales sont déjà retirées ou non.`)}
    ${x.emprunt ? ligne("Un professionnel qui a acheté son office doit souvent encore rembourser son emprunt sur ce revenu.") : ""}
    ${notaire ? ligne(`${estime} ${hors}`) : ligne(hors) + ligne(estime)}
    ${x.moyenne_k != null ? `<details class="small sal-moyenne"><summary>Voir aussi la moyenne</summary><p>La moyenne est de ${salMille(x.moyenne_k)} par an et par professionnel. Elle dépasse la médiane : les résultats sont très différents ${L[2]} à l'autre.</p></details>` : ""}
    <p class="muted small">Source : Inspection générale des finances et Inspection générale de la justice, février 2026. ${salLien(x.url, "« Bilan des mesures de la loi de 2015 […] relatives aux professions du droit »", "Bilan des mesures de la loi de 2015 pour la croissance, l'activité et l'égalité des chances économiques relatives aux professions du droit")}, tableaux 3 et 5. Ministère de la Justice : les droits de reproduction sont réservés et strictement limités (licence ouverte 2.0).</p></div>`;
}
function metierSalairesCard(x, debutant) {
  if (!x) return "";
  if (x.status === "solde" || x.status === "sans_grade") return salSoldeCard(x);
  if (x.status === "revenu") return salDroitCard(x);
  const head = `<h2>Combien gagnent les salariés de ce métier ?</h2>`;
  if (x.status === "autre_profession") {
    const l = x.professions || [], un = l.length === 1;
    return `<div class="card" id="salaires">${head}<p class="mt-accroche sal-autre">Pas de salaire${debutant && debutant.status === "phrase" ? " moyen" : ""} affiché : les tables officielles relient ce métier à ${un ? `la profession ${salNom(l[0])}, qui est un autre métier` : `${fmt(l.length)} professions, qui sont d'autres métiers`}.</p>${salCompteNote(x)}${salSansChiffre(x)}
    <details class="small sal-autre-liste"><summary>${un ? "Voir le salaire de cette autre profession" : "Voir les salaires de ces autres professions"}</summary>${un && l[0].note ? `<p class="small">${esc(l[0].note)}</p>` : ""}${salNotes(x)}${salTableau(x)}</details></div>`;
  }
  if (x.status === "a_son_compte") return `<div class="card" id="salaires">${head}${salCompteNote(x)}</div>`;
  if (x.status !== "ok") return `<div class="card" id="salaires">${head}<p class="small muted">${x.status === "sans_famille" ? "Ce métier n'est relié à aucune famille de métiers officielle : pas de salaire." : "L'Insee ne publie pas de salaire pour les professions de ce métier."}</p>${x.status === "sans_famille" ? "" : salSansChiffre(x) + salCompteNote(x)}</div>`;
  const an = x.annees || {}, fr = x.fourchette || {};
  const span = (r) => (r ? (r[0] === r[1] ? salEur(r[0]) : `${salEur(r[0])} à ${salEur(r[1])}`) : "");
  const de = (r) => (r[0] === r[1] ? "" : "De ");
  const qui = (r) => (r[0] === r[1] ? "" : " selon la profession");              // one figure depends on nothing
  const moins = (r) => (r ? ` ; <strong>${span(r)}</strong> pour les moins de 30 ans` : ""), seul = [salJeuneSeul(x, fr.prive ? "prive" : "public"), salCouvreDit(x)].filter(Boolean).join(" ");
  const lead = (x.ouverture || []).length ? salOuverture(x) : (fr.prive ? `<p class="mt-accroche">${de(fr.prive)}<strong>${span(fr.prive)}</strong> net par mois en moyenne${qui(fr.prive)}, salariés du privé en ${esc(an.prive)}${moins(x.fourchette_moins_30)}.</p>`
    : fr.public ? `<p class="mt-accroche">${de(fr.public)}<strong>${span(fr.public)}</strong> net par mois en moyenne${qui(fr.public)}, fonction publique en ${esc(an.public)}${moins(x.fourchette_moins_30_public)}.</p>` : "") + salDeQui(x) + (seul && `<p class="small sal-jeunes">${seul}</p>`);
  return `<div class="card" id="salaires">${head}${lead}${salNotes(x)}${salCompteNote(x)}${salSansChiffre(x)}
    ${salTableau(x)}</div>`;
}
function salTableau(x) {
  const an = x.annees || {};
  const cell = (v, l) => `<td class="num" data-label="${l}">${salEur(v)}</td>`;
  const pub = x.professions.some((p) => p.public);
  // PR S4: the private columns only when a profession has a private figure (researchers are public only: no column of dashes)
  const priv = x.professions.some((p) => p.prive), m30 = priv && !x.sans_moins_30;      // no such column when the figure is withheld (avocats) or every figure is public: not explained either
  // 31 December 2026: the under-30s of the civil service, a column of their own when a profession has one (Insee has none for 19 of its 71, three are not sent)
  const m30p = x.professions.some((p) => p.public && p.public.moins_30 != null), tous = m30p ? "Fonction publique, tous âges" : "Fonction publique";
  // PR S4: a profession reached through a 2003 code the Insee split (owner-confirmed) names that older profession
  const via = (p) => (p.via || []).length ? `<div class="muted small">Ancienne profession : ${p.via.map((v) => `« ${esc(v.libelle || v.pcs)} »`).join(", ")}, découpée par l'Insee.</div>` : "";
  const rows = x.professions.map((p) => `<tr><td data-label="Profession">${esc(p.libelle || p.pcs)}${via(p)}${p.note && x.professions.length > 1 ? `<div class="muted small">${esc(p.note)}</div>` : ""}${p.prive && p.prive.eqtp != null ? `<div class="muted small">${fmt(p.prive.eqtp)} emplois à temps plein dans le privé</div>` : ""}</td>
    ${priv ? cell(p.prive && p.prive.moyenne, `Privé, tous âges (${esc(an.prive)})`) + (m30 ? cell(p.prive && p.prive.moins_30, `Privé, moins de 30 ans (${esc(an.prive)})`) : "") : ""}${pub ? cell(p.public && p.public.moyenne, `${tous} (${esc(an.public)})`) : ""}${m30p ? cell(p.public && p.public.moins_30, `Fonction publique, moins de 30 ans (${esc(an.public)})`) : ""}</tr>`).join("");
  return `<div class="scroll"><table class="stack"><tr class="stack-head"><th>Profession</th>${priv ? `<th class="num">Privé, tous âges${an.prive ? ` (${esc(an.prive)})` : ""}</th>${m30 ? `<th class="num">Privé, moins de 30 ans${an.prive ? ` (${esc(an.prive)})` : ""}</th>` : ""}` : ""}${pub ? `<th class="num">${tous}${an.public ? ` (${esc(an.public)})` : ""}</th>` : ""}${m30p ? `<th class="num">Fonction publique, moins de 30 ans (${esc(an.public)})</th>` : ""}</tr>${rows}</table></div>
    <p class="muted small">Salaire net par mois, ramené à un temps plein, en moyenne : quelques très hauts salaires tirent la moyenne vers le haut, et l'Insee ne publie pas de médiane par profession.${m30 || m30p ? " « Moins de 30 ans » est une tranche d'âge, pas un salaire de premier emploi." : ""}${m30 && x.professions.some((p) => p.prive && p.prive.moins_30 != null) ? " Dans le privé, les alternants et les stagiaires sont comptés." : ""}${m30p ? " Dans la fonction publique, les fonctionnaires et les contractuels sont comptés, pas les apprentis." : ""} Les professions sont celles de la nomenclature officielle reliée à ce métier : elles regroupent parfois d'autres métiers proches. Ce sont des salaires passés, pas ce que vous gagnerez.${x.moins_sur ? " Le lien entre ce métier et ses codes officiels a été fait par son nom : il est moins sûr." : ""}</p>
    <p class="muted small">Source : Insee, salaires dans le secteur privé et dans la fonction publique par catégorie socioprofessionnelle détaillée (licence ouverte) ; lien métier-profession : ${x.lien === "insee" ? "liste des titres de métiers de l'Insee, lue à la main par SupCompass pour ce métier" : "tables officielles de France Travail et de la Dares"}.</p>`;
}
// PR T8 (owner, 2026-12-02 decision 5; 2026-12-03: « les deux », private AND public): L'essentiel's « Salaire » tile = the RANGE of the
// published Insee means of the job's professions (the « Combien on gagne » card's `fourchette`), each sector with its own year;
// never an average computed here, never « vous gagnerez »; no figure = said in words (à son compte / pas de salaire publié)
function metierSalaireTile(d, tile) {
  const x = d.salaires;
  if (!x) return "";
  if (x.status === "solde") return tile("salaires", "Salaire", `<span class="text">${x.categories.map((c) => `<span class="sal-tl"><span class="sal-tk">${esc(c.nom)} ${esc(x.annee)}</span>${salEur(c.moyenne)}</span>`).join("")}</span>`,
    `net par mois en moyenne, primes comprises, pour ${x.categories.length > 1 ? "chaque" : "toute la"} catégorie${x.ensemble === "gendarmerie" ? " de la gendarmerie" : ""} (ministère des Armées)`);
  if (x.status === "sans_grade") return tile("salaires", "Salaire", "—", "la solde dépend du grade, que la fiche de l'Onisep ne précise pas");
  if (x.status === "revenu") return tile("salaires", "Salaire", `<span class="text"><span class="sal-tl"><span class="sal-tk">À son compte</span>${salMille(x.mediane_k)} par an</span></span>`,
    `revenu médian estimé (${esc(x.annee)}). Ce n'est pas un salaire.${(x.reponses || "").startsWith("Chiffre fragile") ? " Chiffre fragile." : ""}`);
  if (x.status !== "ok") return tile("salaires", "Salaire", "—", x.status === "autre_profession" ? ((x.professions || []).length === 1 ? "le chiffre officiel relié est celui d'un autre métier" : "les chiffres officiels reliés sont ceux d'autres métiers") : x.status === "a_son_compte" ? "surtout exercé à son compte : pas de salaire publié" : "pas de salaire publié par l'Insee");
  const fr = x.fourchette || {}, an = x.annees || {}, l = x.professions || [];       // sprint 12: whose salary it is, under the figure
  const span = (r) => (r[0] === r[1] ? salEur(r[0]) : `${fmt(r[0])} à ${salEur(r[1])}`);
  const line = (k, label, r = fr[k]) => (r ? `<span class="sal-tl"><span class="sal-tk">${label}${an[k] ? ` ${esc(an[k])}` : ""}</span>${span(r)}</span>` : "");
  // audit 8 seventh pass (Léa; owner, 2026-12-16): a 17-year-old read the all-ages range as a first salary: the PUBLISHED
  // under-30 means of the same professions stand beside it, each sector's under its own (the civil service since 31 December 2026)
  const jeunes = (k, r) => (r ? `<span class="sal-tl"><span class="sal-tk">${nom(k)}, moins de 30 ans${an[k] ? ` ${esc(an[k])}` : ""}</span>${span(r)}</span>` : "");
  const ouv = salOuvert(x), memes = ouv.length > 1 && ouv.every((o) => o.l.length === 1 && o.l[0] === ouv[0].l[0]);      // the tab's two figures, in its order
  const nom = (k) => (k === "prive" ? "Privé" : "Fonction publique");
  const lignes = (ouv.length ? ouv : [{ s: "prive", j: x.fourchette_moins_30 }, { s: "public", j: x.fourchette_moins_30_public }]).map((o) => line(o.s, nom(o.s), o.r) + jeunes(o.s, o.j)).join("");
  const cv = salCouvre(x, ouv.length ? ouv.filter((o) => o.l.length > 1).map((o) => o.s) : undefined);      // only the ranges the tile shows; in few words: one more line on a phone
  const jeune = cv.length ? ` Moins de 30 ans\u00a0: ${cv.map((c, i) => `${fmt(c.n)}${i ? "" : " professions"} sur\u00a0${fmt(c.sur)}${salDeux(x) ? ` (${c.s === "prive" ? "privé" : "public"})` : ""}`).join(", ")}.` : "";
  const de = memes ? `moyennes de la profession ${salNom(ouv[0].l[0])}` : ouv.length ? "moyennes" : l.length !== 1 ? `moyennes de ${fmt(l.length)} professions${jeune ? "" : " reliées à ce métier"}`
    : x.nom_propre ? "moyennes par profession" : `moyenne de la profession ${salNom(l[0])}`;
  const quoi = memes ? "" : ouv.map((o) => ` ${nom(o.s)}\u00a0: ${o.l.length === 1 ? salNom(o.l[0]) : `${fmt(l.filter((p) => p[o.s]).length)} professions`}.`).join("");
  return tile("salaires", "Salaire", `<span class="text">${lignes}</span>`, `net par mois, temps plein, ${de} (Insee)${x.moins_sur ? ", lien moins sûr" : ""}${quoi + jeune && "."}${quoi}${jeune}`);
}
function metierSources(d) {
  const inner = `${emploi2030Card(d.emploi2030)}${bmoCard(d.bmo)}${iaCard(d.ia)}${codesCard(d.codes)}`;
  return inner.trim() ? `<details class="more-card src-cards"><summary>Les chiffres par source : emploi en 2030, recrutements, IA, codes officiels</summary>${inner}</details>` : "";
}
// PR M1: the « Pour commencer » tile counts what « Le chemin vers ce métier » lists (every route, a formation once); without
// routes (no parcours table) the diplomas tile as before
function metierDepartTile(d, tile, nForm) {
  const p = d.parcours;
  if (!p) return tile("formations", "Diplômes", fmt(d.diplomes.length), nForm ? `${fmt(nForm)} formation${nForm > 1 ? "s" : ""} Parcoursup` : "aucune formation Parcoursup");
  const n = p.n_depart || 0, k = (p.routes || []).length;
  // audit 8 ninth pass (Inès, m4): a count never stands alone; « 23 » says what it counts even when studies are optional
  const note = p.statut === "sans_postbac" ? (n ? `formation${n > 1 ? "s" : ""} Parcoursup possible${n > 1 ? "s" : ""}, mais pas d'études nécessaires après le bac` : "pas d'études nécessaires après le bac")
    : p.statut === "hors_parcoursup" || !n ? "pas de voie Parcoursup trouvée"
    : `formation${n > 1 ? "s" : ""} Parcoursup, ${fmt(k)} voie${k > 1 ? "s" : ""}`;
  return tile("formations", "Pour commencer", n ? fmt(n) : "—", note);
}
async function viewMetier(id, from = "") {
  const marker = `metier:${id}:${from}`;
  $view.dataset.rendered = marker;
  let d;
  try { d = await api(`/api/metier/${encodeURIComponent(id)}`); } catch (e) {
    if ($view.dataset.rendered === marker) { if (e.status === 404 || e.status === 422) viewIntrouvable(nfServer || NF_WHAT.metier); else $view.innerHTML = `<h1>Métier</h1>${errBox(e)}`; }
    return;
  }
  if ($view.dataset.rendered !== marker) return;                       // the user navigated meanwhile
  // PR M3: the diplomas Onisep ties to the job, folded under one heading: their formations are listed once, under the routes
  // (every one of them is in a route: measured on 2026-12-01, red team MQ3), so the page no longer lists them twice
  const dip = (x) => `<li><span class="dip-title">${esc(x.libelle)}</span> <span class="muted small">(${esc(x.niveau || "niveau non précisé")})${x.parcoursup ? ` · ${fmt(x.formations.length)} formation${x.formations.length > 1 ? "s" : ""} Parcoursup` : " · hors Parcoursup"}</span>
      · <a class="lien-seul" href="${esc(x.url)}" target="_blank" rel="noopener">Fiche diplôme Onisep ↗</a>${x.acces ? ` · <strong>${esc(MT_ACCES[x.acces])}</strong>` : ""}</li>`;
  const dips = d.diplomes.length ? `<details class="dip"><summary>Les diplômes cités par l'Onisep (${fmt(d.diplomes.length)})</summary><ul class="small mt-dips">${d.diplomes.map(dip).join("")}</ul></details>` : "";
  const ville = villeDepart();
  const status = d.status === "sans_diplome" ? `<div class="info">L'Onisep ne relie aucune fiche diplôme à ce métier.</div>`
    : d.status === "hors_parcoursup" ? `<div class="info">Les diplômes qui mènent à ce métier ne sont pas sur Parcoursup (ils se préparent après un premier diplôme, ou dans une école) : regardez leur fiche Onisep.</div>` : "";
  const nForm = d.n_formations;                                       // distinct formations (one may prepare several diplomas)
  const read = (d.emploi2030 || []).filter((f) => !f.absent && f.lecture).map((f) => f.lecture);
  const word = { debutants_insuffisants: "Recrute au-delà des débutants", debutants_nombreux: "Entrée plus disputée", incertain: "Prévisions divergentes" };   // lot 1, PR 10: « Pas de conclusion » read as nothing known (Sarah)
  // fixed rule (sprint 16): every family read agrees, else no conclusion
  const r2030 = !read.length ? null : read.every((x) => x === read[0]) ? word[read[0]] : word.incertain;
  const n2030 = !read.length ? "pas de projection pour ce métier" : read.every((x) => x === read[0]) ? "projection Dares, sous hypothèses"
    : "les projections pour ce métier ne s'accordent pas";
  const iaSpan = d.ia && d.ia.min != null ? (d.ia.min === d.ia.max ? fmt2(d.ia.min) : `${fmt2(d.ia.min)} à ${fmt2(d.ia.max)}`) : null;
  const tile = (tab, label, value, note) => `<button type="button" class="sum-tile" data-goto="${tab}"><span class="sum-label">${label}</span><span class="sum-value">${value}</span><span class="sum-note">${note}</span></button>`;
  const summary = `<section class="card summary" aria-label="L'essentiel en 30 secondes"><h2>L'essentiel</h2><div class="sum-grid">
      ${tile("formations", "Niveau minimum", d.niveau_acces_min ? esc(d.niveau_acces_min) : "—", "d'après l'Onisep")}
      ${metierDepartTile(d, tile, nForm)}
      ${metierSalaireTile(d, tile)}
      ${robustesseTile(d.robustesse)}
      ${metierIaTile(d, tile, iaSpan)}
      ${metierEmploiTile(d, tile, r2030, n2030)}
    </div></section>`;
  // PR M1: the sheet's masculine and feminine forms as the title (metiers.titre); the minimum level lives in L'essentiel only.
  // PR M3: the sheet's own presentation and Onisep's interests under it, as published (ODbL)
  const ints = Array.isArray(d.interets) ? d.interets : [];
  const assoc = Array.isArray(d.associes) ? d.associes : [];
  $view.innerHTML = `<div class="card"><p class="small"><a class="lien-seul" href="#/metiers">← Autres métiers</a></p>
    <h1>${esc(d.titre || d.nom)}</h1>
    ${d.accroche_courte ? `<p class="mt-accroche">${esc(d.accroche_courte)}</p>` : ""}
    <p class="small"><a class="lien-seul" href="${esc(d.url)}" target="_blank" rel="noopener">Fiche métier Onisep ↗</a>${d.accroche ? ` <span class="muted">· présentation : Onisep, Idéo (licence ODbL)</span>` : ""}</p>
    </div>
    ${summary}${tabbed("metier", [
      ["formations", "Comment y arriver", `${metierBref(d, ints)}${parcoursCard(d.parcours, d, from)}${status}
    ${ville ? "" : `<p class="small">Indiquez votre ville dans <a href="#/profil">Mon profil</a> : les formations les plus proches viendront en premier.</p>`}
    <p class="muted small">Liste nationale : un établissement figure parce qu'il prépare le diplôme, pas parce que ses étudiants exercent ce métier. Ce n'est pas une promesse d'emploi. Les formations sont rangées par distance de votre ville, ou par académie et par ville, pas par chances d'admission.</p>
    ${dips}
    <p class="muted small">Source : Onisep, Idéo (licence ODbL) ; formations Parcoursup ${d.session}.</p>`],
      ["salaires", "Combien on gagne", metierSalairesCard(d.salaires, d.salaire_debutant) + metierDebutantCard(d)],
      ["avenir", "Avenir du métier", `${robustesseCard(d.robustesse)}${metierSources(d)}`],
    ])}${assoc.length ? `<div class="card"><h2>Métiers proches</h2><ul class="mt-assoc">${assoc.map((j) => `<li><a href="#/metiers/${esc(j.id)}">${esc(j.titre)}</a></li>`).join("")}</ul>
      <p class="muted small">Les « métiers associés » de la fiche Onisep (licence ODbL).</p></div>` : ""}${nextSteps("metier", /^https:\/\//.test(d.url || "") ? [{ href: d.url, text: "Lire la fiche du métier sur le site de l'Onisep" }] : [])}`;
  bindTabs("metier");
  // PR M3: the rows beyond the first PA_FIRST of a route, on demand
  $view.querySelectorAll("[data-pa-q]").forEach((b) => { b.onclick = () => { carteUI.pendingQ = b.dataset.paQ; store.set("carteSel", { d: [], m: {} }); carteUI.sel = null; location.hash = "#/carte"; }; });
  $view.querySelectorAll("[data-pa-more]").forEach((b) => {
    b.onclick = () => { b.previousElementSibling.querySelectorAll("li[hidden]").forEach((li) => { li.hidden = false; }); b.remove(); };
  });
  bindVoeuButton(() => viewMetier(id, from));
}

// ---- Robustesse 2035 (owner's PRD, 2026-11-16): an ESTIMATION OF THE MODEL per job (robustesse.py), never a forecast for a
// person, a promise or a chance. The median of three scenarios, the range under it, the components, the confidence and
// « D'où vient ce chiffre ? » (sources, dates, model version). Fixed wording only (no free text), no alarming word.
const ROB_REGIME = {
  peu_expose: "peu exposé à l'IA générative : peu de ses tâches pourraient être faites par l'IA",
  surtout_augmente: "exposé à l'IA générative, mais l'IA y sert surtout à aider le travail plutôt qu'à le faire à la place",
  surtout_substituable: "exposé à l'IA générative, et l'IA y fait souvent la tâche à la place : ses tâches vont évoluer",
  mixte: "exposé à l'IA générative, l'IA y aide le travail autant qu'elle fait des tâches à la place",
};
const ROB_SCEN = { S1: "IA accélérée", S2: "Central", S3: "Transition rapide (bas-carbone)" };
const ROB_CONF = { haute: "confiance haute", moyenne: "confiance moyenne", reduite: "confiance réduite", faible: "données insuffisantes" };
// owner, 2026-12-09: when the Cedefop and « Les métiers en 2030 » contradict each other, the employment the Dares observed keeps
// one of them (robustesse.arbitrages); the card SAYS it in sight, with the source kept, the observed change and its years
const ROB_ARB_SRC = { cedefop: "celle du Cedefop", m2030: "celle de « Les métiers en 2030 »" };
function robArbitrage(a) {
  if (!a || !Object.prototype.hasOwnProperty.call(ROB_ARB_SRC, a.source)) return "";
  const yr = (v) => (Array.isArray(v) ? v.map(Number).filter(Number.isInteger) : []);
  const d = yr(a.annees_debut), f = yr(a.annees_fin), g = Number(a.croissance_observee);
  const evol = Number.isFinite(g) ? ` : ${g >= 0 ? "+" : "−"}${Math.abs(g * 100).toLocaleString("fr-FR", { maximumFractionDigits: 0 })} % d'emploi${d.length && f.length ? ` entre ${d[0]}-${d[d.length - 1]} et ${f[0]}-${f[f.length - 1]}` : ""}` : "";
  return `<p class="small rob-arb"><strong>Confiance réduite.</strong> Pour ce métier, les deux sources sur l'emploi de demain se contredisent. Nous avons gardé ${ROB_ARB_SRC[a.source]}, qui va dans le sens de l'emploi observé par la Dares${evol}. L'autre source est écartée.</p>`;
}
// owner, 2026-11-29: why a job or a formation has no level, one fixed rule each (robustesse.MANQUE, robustesse_formation.MANQUE):
// a short line after « données insuffisantes » and a sentence on the card; never a figure, never a level borrowed
const ROB_MANQUE = {
  demande_desaccord: { court: "les deux sources sur l'emploi de demain se contredisent",
    corps: "les deux sources sur l'emploi de demain se contredisent. Ce sont le Cedefop, une agence européenne, et « Les métiers en 2030 », de France Stratégie et de la Dares." },
  ia_inconnue: { court: "pas de mesure publiée de l'exposition à l'IA",
    corps: "l'Organisation internationale du travail ne publie pas de mesure de l'exposition à l'IA." },
  demande_inconnue: { court: "pas de source publiée sur l'emploi de demain", corps: "aucune source ne publie de prévision d'emploi." },
  couverture: { court: "trop de données manquent", corps: "trop de données manquent pour une estimation fiable." },
  peu_estimes: { court: "trop peu de ses métiers ont une estimation", corps: "trop peu de ces métiers ont une estimation." },
  liens_indirects: { court: "le lien avec les métiers est trop indirect", corps: "le lien avec les métiers est trop indirect." },
  sources_anciennes: { court: "les sources sont trop anciennes", corps: "les sources sont trop anciennes." },
  rangs_desaccord: { court: "les mesures de l'exposition à l'IA se contredisent", corps: "les mesures de l'exposition à l'IA se contredisent." },
  plusieurs: { court: "ses métiers manquent de données, pour plusieurs raisons", corps: "les données manquent, pour plusieurs raisons." },
  non_lu: { court: "ses métiers ne sont pas encore estimés", corps: "les métiers ne sont pas encore estimés." },
  sans_metiers: { court: "aucun métier relié", corps: "aucun métier n'est relié." },
};
// m: a job's key, or a formation's { cle, metiers: { key: n } }; kind "metier" | "formation". Unknown key = nothing (the page
// keeps « données insuffisantes » alone)
function robManque(m, kind) {
  const cle = typeof m === "string" ? m : m && m.cle;
  const t = cle && Object.prototype.hasOwnProperty.call(ROB_MANQUE, cle) ? ROB_MANQUE[cle] : null;
  if (!t) return null;
  const subj = kind === "metier" ? "Pour ce métier, " : "Pour les métiers de cette formation, ";
  const n = (m && typeof m === "object" && m.metiers) || {};
  const detail = cle === "plusieurs" ? Object.entries(n).filter(([k]) => ROB_MANQUE[k] && k !== "plusieurs")
    .map(([k, v]) => `${Number(v) || 0} métier${Number(v) > 1 ? "s" : ""} : ${ROB_MANQUE[k].court}`) : [];
  return { court: t.court, long: `${subj}${t.corps} Nous préférons ne pas donner de ${kind === "metier" ? "niveau" : "message"}.`, detail };
}
const robManqueHtml = (x) => (x ? `<p class="small">${esc(x.long)}</p>${x.detail.length ? `<ul class="small">${x.detail.map((d) => `<li>${esc(d)}</li>`).join("")}</ul>` : ""}` : "");
const robNum = (x) => (x === null || x === undefined ? "—" : Number(x).toLocaleString("fr-FR", { maximumFractionDigits: 0 }).replace(/^-0$/, "0"));
// owner, 2026-11-17: the scores form a tight bell, so the page leads with a repère in three levels and three plain facts;
// the score, the scenarios and the components stay in « Détail du calcul ».
const ROB_REPERE = {
  haut: "Parmi les 20 % de métiers les plus robustes",
  moyen: "Dans la moyenne des métiers",
  bas: "Parmi les 20 % de métiers les moins robustes",
};
// owner, 2026-12-01 (PR R1, option B): a job is read like a formation, on the same five levels among the scored jobs, placed
// scenario by scenario (robustesse.echelles). The page leads with the CENTRAL scenario's level; each other scenario that gives
// another level is said in words (« plus exposé si l'IA s'accélère »), and the gauge marks every level the scenarios give.
const ECHELLE_M = {
  tres_robuste: ["Très robuste", "parmi les 10 % de métiers les plus robustes"],
  robuste: ["Robuste", "parmi les 20 % de métiers suivants"],
  moyenne: ["Dans la moyenne", "parmi les 40 % de métiers du milieu"],
  plus_exposee: ["Plus exposé", "parmi les 20 % de métiers plus exposés aux changements"],
  tres_exposee: ["Très exposé", "parmi les 10 % de métiers les plus exposés aux changements"],
};
const ROB_SI = { S1: "si l'IA s'accélère", S3: "si la transition écologique s'accélère" };
// {mot, note, autres: [« plus exposé si l'IA s'accélère »…], niv: every level the scenarios give (the gauge)} or null
function metierNiveau(e) {
  if (!e || !ECHELLE_M[e.central] || !e.scenarios) return null;
  // audit 7 round 8 (Sarah read « Très robuste · robuste si la transition écologique s'accélère » as a contradiction): a level
  // that moves the other way from what its word says is introduced by « seulement » (a lower robust word, a lower exposed one)
  const keys = Object.keys(ECHELLE_M), at = (x) => keys.indexOf(x);
  const autres = ["S1", "S3"].filter((k) => ECHELLE_M[e.scenarios[k]] && e.scenarios[k] !== e.central)
    .map((k) => { const o = e.scenarios[k], worse = at(o) > at(e.central);
      const odd = (worse && ["tres_robuste", "robuste"].includes(o)) || (!worse && ["tres_exposee", "plus_exposee"].includes(o));
      return `${odd ? "seulement " : ""}${ECHELLE_M[o][0].toLowerCase()} ${ROB_SI[k]}`; });
  const niv = [...new Set(["S1", "S2", "S3"].map((k) => e.scenarios[k]).filter((k) => ECHELLE_M[k]))];
  return { mot: ECHELLE_M[e.central][0], note: ECHELLE_M[e.central][1], autres, niv };
}
// the job's generative-AI reading in a few words (robustesse.regime_ia: the OIT exposure of its tasks and the observed share of uses
// where AI helps rather than does the task); the full sentence is ROB_REGIME
const ROB_REGIME_COURT = { peu_expose: "Peu exposé", surtout_augmente: "Surtout une aide", mixte: "Aide et remplace", surtout_substituable: "Fait souvent la tâche" };
// PR R1: three plain lines, ONE about AI (the regime sentence); the share of uses is in « Détail du calcul »
function robFaits(c, regime) {
  const out = [];
  if (regime && ROB_REGIME[regime]) out.push(`IA générative : ce métier est ${ROB_REGIME[regime]}.`);
  if (c.cedefop_taux != null) out.push(`D'ici 2035 : environ ${robNum(Math.max(0, c.cedefop_taux * 100))} postes à pourvoir pour 100 emplois actuels, départs à la retraite compris (Cedefop).`);
  if (c.tension != null) out.push(`En 2026 : ${robNum(c.tension / 10)} recrutements sur 10 sont jugés difficiles par les employeurs (France Travail, BMO).`
    .replace(/^En 2026 : (0|1|0,\d) recrutements sur 10 sont jugés/, "En 2026 : $1 recrutement sur 10 est jugé"));   // audit 8 ninth pass (Léa F8): agreement
  return out;
}
// owner, 2026-12-28: the CDI hires of 21-29 year olds in the job's OWN Insee profession (reviewed table, embauches.py), twelve
// months against 2019. Words first (the source publishes smoothed trends), the rounded figures in the detail. A plain fact beside
// the score, never in it, never read as an effect of AI; a job without a sure profession says so.
const ROB_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
const robMois = (m) => { const [y, k] = String(m || "").split("-"); const n = ROB_MOIS[Number(k) - 1]; return n && /^\d{4}$/.test(y) ? `${n} ${y}` : esc(m || ""); };
const EMB_MOTS = { nettement_moins: "nettement moins", moins: "moins", autant_moins: "à peu près autant, ou moins", autant: "à peu près autant", autant_plus: "à peu près autant, ou plus", plus: "plus", nettement_plus: "nettement plus" };
// rounded to 5 points: the source does not carry more. The word is chosen by the server on this same rounded figure
const embCinq = (x) => Math.round(Math.abs(x) * 20) * 5 * (x < 0 ? -1 : 1);
// « à peu près autant qu'en 2019, ou moins »
const embMot = (p, an) => (EMB_MOTS[p] || "").replace(/(,.*)?$/, (fin) => ` qu'en ${an}${fin}`);
const embSigne = (n) => n ? `${n > 0 ? "+" : "\u2212"}${Math.abs(n)}\u00a0%` : "0\u00a0%";
const embEcart = (x, date) => { const n = embCinq(x); return n ? `environ ${embSigne(n)} par rapport à ${date}` : `à peu près autant qu'en ${date}`; };
// against 2019, a range: the change depends on the months of 2019 that are counted (embauches.py); the end nearest to zero first
function embFourchette(j, an) {
  const b = embCinq(j.bas), h = embCinq(j.haut), l = h <= 0 ? [h, b] : [b, h];
  return b === h ? embEcart(j.bas, an) : `entre ${embSigne(l[0])} et ${embSigne(l[1])} par rapport à ${an}`;
}
// why a job has no figure: the closed list of embauches.py
const EMB_LUES = "Les données de la Dares que nous lisons ne comptent que";
const EMB_SANS = { profession: "nous n'avons pas de chiffre sûr pour ce métier", serie: "la source (données de la Dares) ne publie pas de chiffre propre à ce métier",
  concours: `ce métier recrute surtout par concours. ${EMB_LUES} les CDI du privé`, courts: `ce métier recrute surtout en contrats courts. ${EMB_LUES} des CDI`,
  champ: `les employeurs habituels de ce métier ne sont pas comptés. ${EMB_LUES} le secteur privé, hors agriculture et particuliers employeurs`,
  independants: `ce métier s'exerce surtout à son compte. ${EMB_LUES} des salariés`,
  covid: "la crise du Covid fausse la comparaison avec 2019 pour ce métier. Nous ne donnons donc pas de chiffre" };
const EMB_METHODE = (t) => `<a href="#/info/robustesse-technique/embauches">${t}</a>`;
// what followed the end of 2022, when hires stood above 2019 then; the figure is said once, here, for a job with one profession
function embDepuis(e, pros, an) {
  const d = pros[0].depuis, avant = `Fin 2022, ces embauches étaient plus hautes qu'en ${an}. Depuis, elles`;
  if (!d || pros.some((p) => p.depuis !== d)) return "";      // several professions that moved apart: the list gives each figure
  if (d === "stable" && /^autant/.test(e.palier || "")) return "";
  const n = pros.length > 1 ? "" : ` d'environ ${Math.abs(embCinq(pros[0].jeunes.reference))}\u00a0%`;
  return `${avant} ${{ baisse: `ont baissé${n}`, hausse: `ont encore monté${n}`, stable: "sont restées à peu près au même niveau" }[d]}.`;
}
// who the figure leaves out: two shares the Dares publishes, for the family of the job
function embHors(e, pros) {
  const part = (x) => `${robNum(x.part * 100)}\u00a0%`, fam = (x) => `«\u00a0${esc(x.famille)}\u00a0»`, dates = `(Dares, ${esc(e.periode)})`, out = [];
  // the share is said of the family, never of the job: a family may hold shop owners beside salespeople
  if (e.compte && e.public && e.compte.famille === e.public.famille) return `Dans la famille de métiers ${fam(e.compte)}, environ ${part(e.compte)} travaillent à leur compte. Parmi les salariés, environ ${part(e.public)} travaillent pour l'État, une collectivité ou un hôpital public ${dates}. Ni les uns ni les autres ne sont comptés ici.`;
  if (e.compte) out.push(`Ici, les indépendants ne sont pas comptés. Dans la famille de métiers ${fam(e.compte)}, environ ${part(e.compte)} travaillent à leur compte ${dates}.`);
  else if (pros.some((p) => /ind[ée]pendant|lib[ée]ra/i.test(p.libelle))) out.push("Ici, les indépendants ne sont pas comptés.");
  if (e.public) out.push(`Les embauches de l'État, des collectivités (mairies, départements, régions) et des hôpitaux publics ne sont pas comptées. Ces employeurs publics ont environ ${part(e.public)} des salariés de la famille de métiers ${fam(e.public)} ${dates}.`);
  return out.join(" ");
}
function robEmbauches(e) {
  if (!e) return "";
  const pros = e.professions || [], an = esc(e.base), n = pros.length;
  if (!n) return `<p class="small">Embauches de jeunes\u00a0: ${EMB_SANS[e.sans] || EMB_SANS.profession}. ${EMB_METHODE("Notre méthode")}</p>`;
  const maj = (t) => t.charAt(0).toUpperCase() + t.slice(1), mot = (p) => embMot(p, an);
  // owner, 2026-12-28: beside a fall since the end of 2022, that most professions fell too (counted by the script, never written by hand)
  const partout = e.generale && pros.some((p) => embCinq(p.jeunes.reference) <= -15) ? "Ces embauches ont baissé dans la plupart des professions depuis fin 2022." : "";
  const dep = embDepuis(e, pros, an), hors = embHors(e, pros), large = pros.filter((p) => embCinq(p.jeunes.bas) !== embCinq(p.jeunes.haut));
  const seuls = e.compte && e.public ? ", salariés du privé seulement" : e.compte ? ", salariés seulement" : e.public ? ", dans le privé seulement" : "";
  const ligne = (p) => `${n > 1 ? "" : "Profession la plus proche dans la liste de l'Insee\u00a0: "}«\u00a0${esc(p.libelle)}\u00a0»${e.palier ? "" : `\u00a0: <strong>${mot(p.palier)}</strong>`}. ${
    maj([embFourchette(p.jeunes, an), n === 1 && dep ? "" : embEcart(p.jeunes.reference, robMois(e.reference))].filter(Boolean).join(", "))}.${
    p.age_30_49 ? ` Chez les 30-49 ans\u00a0: ${mot(p.age_30_49)}.` : ""}${
    p.petite ? " Cette profession compte peu de jeunes salariés\u00a0: le chiffre est fragile." : ""}`;
  return `<h3>Les embauches de jeunes</h3>
    <p class="small">Embauches de jeunes en CDI (21-29 ans)${seuls}\u00a0: ${e.palier ? `<strong>${mot(e.palier)}</strong>` : `ce métier correspond à ${n === 2 ? "deux" : "plusieurs"} professions de l'Insee, dont les chiffres diffèrent`}. ${estimTag("", false, true)}</p>
    ${n > 1 && e.palier ? `<p class="small">Professions les plus proches dans la liste de l'Insee\u00a0:</p>` : ""}${n > 1 ? `<ul class="small">${pros.map((p) => `<li>${ligne(p)}</li>`).join("")}</ul>` : `<p class="small">${ligne(pros[0])}</p>`}
    ${dep || partout || hors ? `<p class="small">${[dep, partout, hors].filter(Boolean).join(" ")}</p>` : ""}
    <p class="small">Nous comparons les douze mois jusqu'à ${robMois(e.mois)} à l'année ${an}.${large.length ? ` Nous donnons deux chiffres, «\u00a0entre… et…\u00a0», car ${large.every((p) => p.chute) ? `ces données sont lissées\u00a0: la chute de 2020, due au Covid, y déborde sur la fin de ${an}` : `le résultat change selon les mois de ${an} que l'on compte`}.` : ""} Une profession de l'Insee peut regrouper plusieurs métiers.${
      pros.some((p) => /moins/.test(p.palier) || p.depuis === "baisse" || embCinq(p.jeunes.reference) <= -15 || /moins/.test(p.age_30_49 || "")) ? " Moins d'embauches ne veut pas dire moins d'emplois." : ""}</p>
    <p class="small">Seul le secteur privé est compté, hors agriculture, intérim et particuliers employeurs.</p>
    <p class="small">Source\u00a0: données de la Dares, tendances calculées par le LIFT (HEC Paris). Ce chiffre n'entre pas dans le score. Ce n'est ni une prévision, ni un effet prouvé de l'IA. ${EMB_METHODE("Comment ce chiffre est calculé")}</p>`;
}
// audit 8 fourth pass (owner, F4: Robustesse stays in L'essentiel, five levels): under its tile, the words the AI tile already
// says, so a 17-year-old does not read a level as a job loss
const ROB_PAS_RISQUE = "un repère sur l'emploi, pas un risque de perdre son emploi";
function robustesseTile(r) {
  if (!r) return "";
  const n = r.score ? metierNiveau(r.echelle) : null;
  const note = n ? `${echelleJauge(n.niv)}<span class="sr-only">Sur une échelle de cinq niveaux, de très exposé à très robuste. </span>${esc(n.autres.length ? n.autres.join(" ; ") : n.note)} ${estimTag("", false, true)}`
    : esc(robManque(r.manque, "metier") ? `données insuffisantes : ${robManque(r.manque, "metier").court}` : "données insuffisantes");
  const reduite = n && r.arbitrage ? `<span class="sum-note">confiance réduite</span>` : "";
  return `<button type="button" class="sum-tile sum-rob" data-goto="avenir"><span class="sum-label">Robustesse 2035</span>
    <span class="sum-value sum-words">${n ? esc(n.mot) : "—"}</span><span class="sum-note">${note}</span>${reduite}${n ? `<span class="sum-note">${ROB_PAS_RISQUE}</span>` : ""}</button>`;
}
function robustesseCard(r) {
  if (!r) return "";
  const s = r.score, c = r.composantes || {}, k = r.confiance || {};
  const q = r.repere, faits = robFaits(c, r.regime_ia), embP = robEmbauches(r.embauches), n = s ? metierNiveau(r.echelle) : null;
  // PR R1: the level of the central scenario first, the scenarios that differ in words, the gauge; then three plain lines
  const head = (n ? `<h3>Sa place parmi les métiers</h3><p class="rob-lvl"><strong>${esc(n.mot)}</strong>${n.autres.length ? ` · ${esc(n.autres.join(" ; "))}` : ""} ${estimTag(`place du métier parmi ${robNum(r.echelle.n_metiers)} métiers que le modèle peut estimer`)}</p>
      <p class="small">${echelleJauge(n.niv)} ${esc(n.note)}${n.autres.length ? " dans le scénario central" : ""}.</p>`
    : s ? `<p class="muted">Pas de niveau pour ce métier.</p>`
    : `<p class="muted">Données insuffisantes pour une estimation fiable : nous préférons ne pas situer ce métier.</p>${robManqueHtml(robManque(r.manque, "metier"))}`)
    + (n ? robArbitrage(r.arbitrage) : "")
    + (faits.length ? `<ul class="rob-faits">${faits.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "");
  const score = s ? `<p>Score : <strong>${robNum(s.median)}</strong> sur 100, médiane des trois scénarios. Selon le scénario, de <strong>${robNum(s.min)}</strong> (le moins favorable) à <strong>${robNum(s.max)}</strong> (le plus favorable)${s.dependance_scenario ? ' · <span class="badge">dépend du scénario</span>' : ""}.</p>
      ${q ? `<p class="small">Repère : les 20 % de métiers aux scores les plus hauts (${robNum(q.seuil_haut)} ou plus) et les 20 % aux scores les plus bas (${robNum(q.seuil_bas)} ou moins), parmi ${robNum(q.n_metiers)} métiers estimés. Les scores sont proches les uns des autres : un ou deux points d'écart ne veulent rien dire.</p>` : ""}` : "";
  // PR R1: the 20 % repère, the share of uses where AI helps and the hiring trend move into « Détail du calcul »
  const repere = s && q ? `<p class="small">Repère précédent : ${esc((ROB_REPERE[q.niveau] || "").toLowerCase())}.</p>` : "";
  const ecart = (src) => (r.arbitrage && r.arbitrage.source !== src ? " (écartée : contredite par l'emploi observé)" : "");
  const aide = c.augmentation != null ? `<p class="small">IA générative : dans ${robNum(c.augmentation * 10)} usages sur 10, elle aide le travail plutôt qu'elle ne le fait à la place (Anthropic Economic Index).</p>` : "";
  const scen = s && r.scenarios ? `<div class="scroll"><table><tr><th>Scénario</th><th class="num">Score</th></tr>
      ${["S1", "S2", "S3"].map((x) => `<tr><td>${esc(ROB_SCEN[x])}</td><td class="num" data-label="Score">${robNum(r.scenarios[x])}</td></tr>`).join("")}</table></div>` : "";
  const comp = `<div class="scroll"><table><tr><th>Ce qui compte</th><th class="num">Sur 100</th></tr>
      <tr><td>Résistance à l'IA (35 %) : exposition des tâches ${c.exposition != null ? fmt2(c.exposition) : "—"} sur 1, part d'usage où l'IA aide plutôt qu'elle ne remplace ${c.augmentation != null ? `${robNum(c.augmentation * 100)} %` : "—"}</td><td class="num" data-label="Sur 100">${robNum(c.ia)}</td></tr>
      <tr><td>Demande d'ici 2035 (25 %)</td><td class="num" data-label="Sur 100">${robNum(c.demande)}</td></tr>
      <tr><td class="small">· Postes à pourvoir 2024-2035, Cedefop (50 %)${c.cedefop_taux != null ? ` : ${robNum(c.cedefop_taux * 100)} % de l'emploi actuel` : ""}${ecart("cedefop")}</td><td class="num" data-label="Sur 100">${robNum(c.cedefop)}</td></tr>
      <tr><td class="small">· Postes à pourvoir 2019-2030, Métiers 2030 (30 %)${c.m2030_taux != null ? ` : ${robNum(c.m2030_taux * 100)} % de l'emploi de 2019` : ""}${ecart("m2030")}</td><td class="num" data-label="Sur 100">${robNum(c.m2030)}</td></tr>
      <tr><td class="small">· Recrutements jugés difficiles en 2026, BMO (20 %)</td><td class="num" data-label="Sur 100">${robNum(c.tension)}</td></tr></table></div>`;
  const conf = `<p class="small"><strong>${esc(ROB_CONF[k.niveau] || "")}</strong>${k.valeur != null ? ` (${fmt2(k.valeur)} sur 1, la plus faible de quatre mesures : fraîcheur des sources ${fmt2(k.fraicheur)}, liens observés ${fmt2(k.donnees_observees)}, accord des sources ${fmt2(k.accord_sources)}, couverture ${fmt2(k.couverture)})` : ""}.</p>`;
  const o = r.ocde || {};
  const ocde = o.rang_oit != null && o.rang_ocde != null ? `<p class="small">Contrôle avec une autre mesure, celle de l'OCDE (2026). Selon l'OIT, ce métier est plus exposé à l'IA que ${robNum(o.rang_oit * 100)} % des métiers mesurés. Selon l'OCDE, plus exposé que ${robNum(o.rang_ocde * 100)} %. Les deux mesures ne comptent pas la même chose : seul l'écart entre ces deux places est lu. Au-delà de 15 points, la confiance baisse.</p>` : "";
  // owner, 2026-11-17: the observed use of AI (Anthropic Economic Index, share of the conversations) is a second cross-check of
  // the OIT exposure, by rank only; it never enters the score
  const u = r.usage || {};
  const usage = u.rang_oit != null && u.rang_usage != null ? `<p class="small">Contrôle avec l'usage réel de l'IA (Anthropic Economic Index, mai 2026). Selon l'OIT, ce métier est plus exposé que ${robNum(u.rang_oit * 100)} % des métiers mesurés. Ses tâches reviennent dans plus de conversations avec l'IA que celles de ${robNum(u.rang_usage * 100)} % des métiers. Seul l'écart entre ces deux places est lu : au-delà de 15 points, la confiance baisse. Ce chiffre n'entre pas dans le score.</p>` : "";
  // owner, 2026-11-28: the LIFT index (HEC Paris, per ROME sheet) is a third cross-check of the OIT exposure, by rank among the
  // jobs; it never enters the score. Its limits are said where it is read.
  const l = r.lift || {};
  const lift = l.rang_oit != null && l.rang_lift != null ? `<p class="small">Contrôle avec l'indice du LIFT (HEC Paris, ${robMois(l.livraison ? l.livraison.slice(0, 7) : l.mois)}), calculé fiche métier par fiche métier. Selon l'OIT, ce métier est plus exposé que ${robNum(l.rang_oit * 100)} % des métiers mesurés. Selon le LIFT, plus exposé que ${robNum(l.rang_lift * 100)} %. Seul l'écart entre ces deux places est lu : au-delà de 15 points, la confiance baisse. Ce chiffre n'entre pas dans le score.</p>
      <p class="small">Limites de cet indice : les notes ont été données par un modèle d'IA, pas par des experts des métiers. Elles décrivent ce que l'IA savait faire en avril 2026. Seuls les salariés sont comptés.</p>` : "";
  const v = r.esco || {}, pc = (x) => (x * 100).toLocaleString("fr-FR", { maximumFractionDigits: 1 });
  const esco = v.part_verte != null ? `<p class="small">Contrôle « transition écologique » : selon ESCO (Commission européenne), ${pc(v.part_verte)} % des compétences de ce métier sont « vertes »${v.mediane != null ? ` (médiane de tous les métiers : ${pc(v.mediane)} %)` : ""}. Ce chiffre n'entre pas dans le score. Le scénario bas-carbone vient de « Les métiers en 2030 ».</p>` : "";
  const eu = (r.isco || []).some((i) => i.cedefop_croissance_source === "UE27");
  const src = `<details class="more-card"><summary>D'où vient ce chiffre ?</summary>
      <ul class="small">${(r.sources_detail || []).map((x) => `<li>${esc(x.libelle)}</li>`).join("")}</ul>
      ${eu ? `<p class="small">Pour un ou plusieurs groupes de ce métier, la croissance est la moyenne européenne : les chiffres français du Cedefop sont faussés par un changement de méthode de l'enquête Emploi en 2021.</p>` : ""}
      <p class="small">Calcul : par métier, la résistance à l'IA (exposition × part où l'IA remplace) et la demande (Cedefop, Métiers 2030, BMO), ramenées sur 100 avec des bornes fixes, pondérées 35 et 25. Trois scénarios : IA accélérée (exposition augmentée comme dans le scénario « +1 niveau cognitif » de l'OCDE, sinon × 1,25 ; aide × 0,8), central, transition rapide (variante bas-carbone de Métiers 2030). Version du modèle ${esc(r.model_version)}. <a href="#/info/robustesse">Comment on calcule la robustesse</a></p></details>`;
  return `<div class="card" id="robustesse"><h2>Robustesse 2035</h2>
    <p class="muted small">Une estimation du modèle de SupCompass : ce métier gardera-t-il de la valeur sur le marché du travail entre 2030 et 2035 ? Ce n'est ni une prévision pour une personne, ni une promesse.</p>
    ${head}<details class="more-card"><summary>Détail du calcul</summary>${score}${repere}${scen}${comp}${aide}${conf}${ocde}${usage}${lift}${esco}${embP}</details>${src}</div>`;
}

// ---- Robustesse 2035 of a FORMATION (pre-registration v62, 27 December 2026; the per-job model: robustesse_formation.py): one message on
// its jobs or a silence explained, each with its reason in one sentence, then what it is not. An ESTIMATION, never a chance of a job, a
// promise or a view on the school. The message and its reason first, the caveats after, every detail folded. No colour, no warning icon
const ROB_POURQUOI = {
  favorable: "En moyenne, ses métiers sont moins exposés à l'IA générative que ceux de plus de la moitié des autres formations, et leurs besoins de recrutement sont plus forts.",
  regarder: "En moyenne, ses métiers sont plus exposés à l'IA générative que ceux de plus de la moitié des autres formations, et leurs besoins de recrutement sont plus faibles.",
  milieu: "Ses métiers se situent au milieu, quels que soient nos réglages.",
  partage: "Nos mesures ne vont pas toutes dans le même sens : nous préférons ne pas trancher.",
  masters: "Les métiers d'une licence dépendent beaucoup du master choisi ensuite : nous ne donnons pas de tendance d'ensemble.",
  apres_etudes: "Cette formation mène à des métiers trop divers, ou choisis après d'autres études, pour donner une tendance d'ensemble.",
  peu_de_metiers: "Trop peu de métiers différents sont reliés à cette formation pour donner une tendance.",
  hors_comparaison: "Nous lisons ses métiers dans la fiche d'un diplôme du même nom ou d'une formation voisine : ce lien est trop indirect pour donner une tendance.",
  // a diploma that leads to ONE job: the reasons above speak of several
  favorable_un: "Ce métier est moins exposé à l'IA générative que ceux de la plupart des autres formations, et ses besoins de recrutement sont un peu plus forts. Nos sources le mesurent avec des métiers voisins.",
  milieu_un: "Ce métier se situe au milieu, quels que soient nos réglages.",
  partage_un: "Pour ce métier, nos mesures ne vont pas toutes dans le même sens. Lisez ses deux réponses ci-dessous.",
  apres_etudes_un: "Notre source relie ce métier à un type de formation, pas à ce diplôme précis : nous ne donnons pas de tendance. Lisez ses deux réponses ci-dessous.",
  // jobs in number, but that our sources do not tell apart, or do not measure
  mesures_communes: "Nos sources donnent les mêmes mesures à plusieurs de ses métiers, ou aucune mesure : c'est trop peu pour donner une tendance.",
  pppe: "Cette licence prépare à un seul métier, après un master et un concours : nous ne donnons pas de tendance d'ensemble.",
};
// the reason's key: the stored cause, said for what the card shows below it (one job, or jobs that share their measures)
function robPourquoi(r) {
  const n = (r.metiers || {}).n, k = r.cause;
  if (r.message === "favorable" || r.message === "regarder") return n === 1 && r.message === "favorable" ? "favorable_un" : r.message;
  if (k === "masters" && (r.voisine || {}).regle === "pppe_professeur_ecoles") return "pppe";
  if (n === 1 && (k === "milieu" || k === "partage" || k === "apres_etudes")) return `${k}_un`;
  return k === "peu_de_metiers" && n >= 3 ? "mesures_communes" : k;
}
const ROB_AJOUT = {
  favorable: "Ce n'est ni une promesse d'emploi, ni une raison suffisante de choisir cette formation. De nos deux messages, c'est le plus fragile. Les robots et les machines ne sont pas comptés.",
  regarder: "Si la formation vous plaît, gardez-la : demandez-vous surtout lequel de ces métiers vous visez. Exposé veut dire que l'IA peut faire ou aider une partie des tâches, pas que le métier va disparaître. Nous ne jugeons pas les licences, les prépas et les grandes écoles : cela ne veut pas dire que leurs métiers sont mieux placés.",
  pas_net: "Ce n'est ni un bon ni un mauvais signe.",
  non_calcule: "Ce n'est ni un bon ni un mauvais signe.",
  // too few jobs: each one's answers below may all point the same way, so the silence is said to be the rule's, never « ni bon ni mauvais »
  peu_de_metiers: "Ce silence vient de notre règle, pas des résultats de ces métiers : lisez les deux réponses de chacun ci-dessous.",
  peu_de_metiers_un: "Ce silence vient de notre règle, pas des résultats de ce métier : lisez ses deux réponses ci-dessous.",
};
const robAjout = (r) => (r.message === "non_calcule" && r.cause === "peu_de_metiers" ? `peu_de_metiers${(r.metiers || {}).n === 1 ? "_un" : ""}` : r.message);
const robDit = (t, k) => (k && Object.prototype.hasOwnProperty.call(t, k) ? t[k] : "");
// the change of method is said for one season, and only then (January to August 2027)
const ROB_SAISON = ["2027-01-01", "2027-09-01"];
const robSaison = (jour) => jour >= ROB_SAISON[0] && jour < ROB_SAISON[1];
// the published share who go on studying after a BTS (Inserjeunes, this establishment) or a BUT (SIES, its university, else France): the
// clear messages speak of the diploma alone. null: another diploma; "": nothing published
function robSuite(d, fili) {
  if (fili === "BTS") {
    const x = d.insertion || {}, t = (x.rows || []).map((l) => l.taux_poursuite).filter((v) => v != null);
    if (!t.length) return "";
    const a = Math.min(...t), b = Math.max(...t);
    return `Dans cet établissement, ${a === b ? "" : `entre ${fmt(a, 1)} et `}${fmt(b, 1)}\u00a0% des élèves de dernière année ont continué leurs études${a === b ? "" : ", selon l'option ou la voie"} (sortis en ${String(x.annee || "").replace("cumul ", "")}, Inserjeunes).`;
  }
  if (fili !== "BUT") return null;
  const k = (d.but && d.but.kinds) || {}, own = k.poursuite && k.poursuite.taux_poursuite != null, p = own ? k.poursuite : ((d.but && d.but.national) || {}).poursuite;
  return p && p.taux_poursuite != null ? `${own ? "Dans cette université" : "En France"}, ${fmt(p.taux_poursuite, 1)}\u00a0% des diplômés de BUT ont continué leurs études l'année suivante (toutes spécialités, entrés en ${p.cohort}, ministère de l'Enseignement supérieur).` : "";
}
// a BUT row whose two employment rates are masked publishes no figure
const robButChiffre = (x) => !!x && [`tx_sortants_en_emploi_sal_fr_${H}`, `tx_sortants_en_emploi_stable_${H}`].some((k) => x[k] != null);
// what the card needs from the rest of the page: the published insertion shown beside, the share above, whether an employment figure exists
function robPub(d, r) {
  const e = d.observee && d.observee.emploi, but = d.but && d.but.insertion;
  const own = but ? robButChiffre(but.specialite) || robButChiffre(but.total) : ownInsertion(d);
  return { ins: d.insertion, but, suite: robSuite(d, r.fili), emploi: own || !!(e && e.kind === "publie") };
}
// each job's two answers, on fixed cuts (robustesse_formation.reponses), against the jobs, never against the formations
const ROB_EXPO = { plus_faible: "plus faible", proche: "proche", plus_forte: "plus forte" };
const ROB_RECRUT = { plus_faibles: "plus faibles", proches: "proches", plus_forts: "plus forts" };
function robDeux(j) {
  const e = robDit(ROB_EXPO, j.exposition_ia), b = robDit(ROB_RECRUT, j.recrutement);
  return e && b ? `Exposition à l'IA générative : ${e}. Besoins de recrutement : ${b}${j.confiance_reduite ? " (confiance réduite)" : ""}.` : "Données insuffisantes.";
}
function robMetiers(m, seul) {
  const l = (m.principaux || []).length ? m.principaux : m.liste || [], n = l.length;
  if (!n) return "";
  const ul = `<p class="small">Ici, chaque métier est comparé à la plupart des métiers. Le message, lui, compare des formations\u00a0: les deux peuvent différer.</p>
      <ul class="small rob-jobs">${l.map((j) => `<li><a href="#/metiers/${esc(j.id)}">${esc(j.nom || j.id)}</a><br>${robDeux(j)}</li>`).join("")}</ul>
      <p class="muted small">Sources des besoins de recrutement : postes à pourvoir prévus par rapport au nombre d'emplois du métier (Cedefop 2035, Métiers 2030) et part des recrutements jugés difficiles (enquête BMO 2026). Un recrutement difficile peut aussi venir du salaire ou des conditions de travail.</p>`,
    // always in sight, the list folded or not: what the second answer measures, and what it does not
    note = '<p class="muted small">Les besoins de recrutement sont un taux, pas un nombre de postes. Un grand métier peut avoir un taux faible et offrir beaucoup de postes. La plupart des postes remplacent des départs.</p>';
  // one or two jobs linked to a diploma that is not made for one profession: our sources' list, never « its » job(s)
  const autres = n < 3 && n === m.n && !seul ? '<p class="small">Ce diplôme peut mener à d\'autres métiers.</p>' : "";
  if (n <= 3) return `<h3>${seul ? "Un seul métier visé" : n < m.n ? "Ses principaux métiers" : n > 2 ? "Ses métiers, un par un" : n > 1 ? "Les deux métiers reliés à ce diplôme dans nos sources" : "Le seul métier relié à ce diplôme dans nos sources"}</h3>${autres}${ul}${note}`;
  return `<details class="more-card"><summary>Voir ses ${fmt(n)} ${n < m.n ? "principaux métiers" : "métiers"}, un par un</summary>${ul}</details>${note}`;
}
const ROBF_METHODE = {
  direct: "les métiers de la fiche Onisep du diplôme",
  poursuite: "les métiers des masters de la même université et de la même discipline, pesés par leurs admis (MonMaster)",
  famille: "les métiers auxquels cette formation mène, souvent après d'autres études (lien moins direct)",
  famille_un: "le métier que l'Onisep relie à ce type de formation (lien moins direct)",
  certification: "les métiers des codes de la certification RNCP du même intitulé (France Compétences ; lien moins direct)",
};
const ROBF_VOISINE = {
  cmi_licence: "le Cursus Master en Ingénierie s'appuie sur la licence de même mention du même établissement",
  mise_a_niveau_bts_mhr: "cette année de mise à niveau prépare l'entrée en BTS Management en hôtellerie-restauration",
  bachelor_cycle_ingenieur: "le bachelor peut mener au cycle ingénieur de la même école, si vous y poursuivez",
  cupge_cpge: "ce cycle préparatoire de l'université prépare aux mêmes écoles que la classe préparatoire de sa discipline",
  pppe_professeur_ecoles: "cette préparation au professorat mène au métier de professeur des écoles, après un master et un concours",
};
// whose jobs a borrowed block reads, said before the jobs (owner, 2026-11-20 and 2026-12-09; pre-registration 59)
function robVoisine(v) {
  if (!v) return "";
  const fiche = v.code ? ` (<a href="#/f/${esc(v.code)}">voir sa fiche</a>)` : "", pourquoi = robDit(ROBF_VOISINE, v.regle);
  if (v.regle === "bachelor_cycle_ingenieur") return `<p class="small">Les métiers lus ici sont ceux du cycle ingénieur de la même école${fiche}, si vous y poursuivez : le passage n'est pas automatique. Ce ne sont pas ceux de la spécialité du bachelor. Confiance réduite.</p>`;
  const un = v.regle === "pppe_professeur_ecoles";
  const qui = un ? "celui de professeur des écoles"
    : v.regle === "cupge_cpge" ? `ceux de la ${esc(String(v.libelle || "classe préparatoire").replace(/^Classe/, "classe"))}`
    : `ceux de la formation voisine${v.libelle ? ` « ${esc(v.libelle)} »` : ""}${fiche}`;
  return `<p class="small">${un ? "Le métier lu ici est" : "Les métiers lus ici sont"} ${qui}. ${pourquoi ? `Pourquoi : ${esc(pourquoi)}. ` : ""}Les sources ne donnent pas de métiers propres à cette formation. Confiance réduite.</p>`;
}
const ROBF_LIEN = { onisep: "lien donné par la fiche Onisep du diplôme", titre: "fiche du titre national du diplôme", certification: "fiche RNCP du même intitulé" };
const robJobs = (j) => `${robNum(j.n)} métier${j.n > 1 ? "s" : ""}${j.n_notes < j.n ? ` (${robNum(j.n_notes)} estimé${j.n_notes > 1 ? "s" : ""})` : ""} : ${robNum(j.n_haut)} parmi les 20 % de métiers les plus robustes, ${robNum(j.n_bas)} parmi les 20 % les moins robustes`;
const robN = (n) => `${robNum(n)} métier${n > 1 ? "s" : ""}`;
function robfFaits(r) {
  const out = [], m = r.metiers || {}, c = r.competences, k = r.rncp || {};
  // no trend given: the number of jobs alone, never the shares that would give one
  if (m.n) out.push(`Débouchés : ${r.message === "non_calcule" ? robN(m.n) : robJobs(m)}. On regarde ${ROBF_METHODE[r.methode === "famille" && m.n === 1 ? "famille_un" : r.methode] || ""}.`);
  if (c && c.n) out.push(`Compétences : ${robNum(c.part_portable * 100)} sur 100 sont transférables d'un métier à l'autre (France Travail). ${robNum(c.numeriques)} touchent au numérique, ${robNum(c.ecologiques)} à la transition écologique.`);
  if (r.master && r.master.n_admis) out.push(`Après la licence : ${robNum(r.master.n_masters)} master${r.master.n_masters > 1 ? "s" : ""} de cette université dans la même discipline, ${robNum(r.master.n_admis)} admis la dernière session.`);
  // owner, 2026-11-18: too few documented masters to read the licence through them: said, the licence read on its own jobs
  if (r.master && r.master.insuffisant) out.push(`Les masters de cette université décrits par l'Onisep ne mènent qu'à ${robNum((r.master.apres_master || {}).n)} métier${(r.master.apres_master || {}).n > 1 ? "s" : ""} : c'est trop peu pour juger la licence par ses masters. Nous lisons donc les métiers de la licence seule.`);
  if (k.fiche) out.push(k.apprentissage ? "Pratique : le diplôme peut se préparer en apprentissage (expérience en entreprise), selon sa fiche RNCP." : "Pratique : la fiche RNCP du diplôme ne cite pas l'apprentissage parmi ses voies d'accès.");
  return out;
}
// owner, 2026-11-18: the PUBLISHED insertion of a BTS (Inserjeunes, this establishment) or a BUT (InserSup) shown BESIDE the
// robustesse, in its own block, never in the score (the BTS is measured at 6 months, the BUT among the few who leave): each value
// as published with its denominator, a masked one said, the options of a BTS each on its own line (never averaged)
const robPc = (v) => (v == null ? '<span class="muted">non publié</span>' : `<strong>${pc1d(v)}\u00a0%</strong>`);
function robInsPublie(ins, but) {
  let body = "";
  if (ins && ins.rows && ins.rows.length) {
    const many = ins.rows.length > 1;
    body = `<p class="small">Ce BTS dans cet établissement (Inserjeunes, ${esc(String(ins.annee || "").replace("cumul", "sortis en"))})${many ? ", chaque option à part" : ""} :</p>
      <ul class="small">${ins.rows.map((r) => `<li>${many ? `${esc(r.libelle_formation)} : ` : ""}en emploi 6 mois après, ${robPc(r.taux_emploi_6)} des élèves qui ont quitté les études ; poursuivent leurs études, ${robPc(r.taux_poursuite)} des élèves de dernière année.</li>`).join("")}</ul>`;
  } else if (but && (but.specialite || but.total || but.france_specialite)) {
    const [lab, x] = but.specialite ? ["Cette spécialité dans l'université", but.specialite] : but.total ? ["Tous les BUT de l'université", but.total] : ["Cette spécialité, en France", but.france_specialite];
    body = `<p class="small">${esc(lab)} (InserSup, ${promoTxt(x)}) : en emploi salarié en France ${H} mois après, ${robPc(x[`tx_sortants_en_emploi_sal_fr_${H}`])} des diplômés qui ont quitté les études ; en emploi stable, ${robPc(x[`tx_sortants_en_emploi_stable_${H}`])} de ceux en emploi salarié. La plupart des diplômés de BUT poursuivent leurs études : ils ne sont pas comptés.</p>`;
  }
  if (!body) return "";
  return `<div class="rob-pub"><h3>À côté : l'insertion publiée</h3>${body}
    <p class="muted small">Ces chiffres publiés restent à côté du repère, jamais dedans. Ils décrivent des promotions passées, quelques mois après le diplôme. Le repère porte sur les métiers d'ici 2035. Ce ne sont pas des chances d'emploi. Le détail est dans la carte « Insertion professionnelle »${ins && ins.rows && ins.rows.length ? " plus bas" : ", onglet « Réussir et poursuivre »"}.</p></div>`;
}
// owner, 2026-11-20: a formation left without a block on purpose says why (robustesse_formation.ABSENT_RULES), never a figure
const ROBF_ABSENT = {
  bachelor_ecole_ingenieur: {
    long: "Pas d'estimation pour ce bachelor. Onisep ne publie pas les métiers auxquels il mène. Nous lisons d'habitude le cycle ingénieur de la même école, si vous y poursuivez, mais Parcoursup n'en liste aucun à cette adresse.",
  },
};
const ROBF_TITRE = "Les métiers visés d'ici 2035";
function formationRobustesseCard(r, pub, jour = localIso()) {
  if (!r) return "";
  const sous = `<p class="muted small">Repère Robustesse 2035, estimation de SupCompass.</p>`, comment = `<p class="small"><a href="#/info/robustesse">Comment on calcule la robustesse</a></p>`;
  if (r.absent) {
    const a = ROBF_ABSENT[r.absent];
    return a ? `<div class="card" id="robustesse"><h2>${ROBF_TITRE}</h2>${sous}<p class="muted">${esc(a.long)}</p>${comment}</div>` : "";
  }
  const p = pub || {}, s = r.score, cp = r.composantes || {}, k = r.confiance || {}, faits = robfFaits(r), m = r.message;
  const net = m === "favorable" || m === "regarder", unJob = (r.metiers || {}).n === 1, titre = s ? robMsg(unJob && (m === "pas_net" || m === "favorable") ? `${m}_un` : m) : "";
  const tete = !s ? `<p class="muted">Données insuffisantes pour une estimation fiable : nous préférons ne pas situer cette formation.</p>${robManqueHtml(robManque(r.manque, "formation"))}`
    : !titre ? `<p class="muted">Ce repère n'est pas encore calculé pour cette formation.</p>`
    : `<p class="rob-lvl"><strong>${esc(titre)}</strong></p>
    <p>${esc(robDit(ROB_POURQUOI, robPourquoi(r)))}</p>
    <p class="small">${esc(robDit(ROB_AJOUT, robAjout(r)))}</p>`;
  // on a BTS or a BUT: the message reads the jobs open with the diploma alone, many go on studying (the published share)
  const suite = net && p.suite != null ? `<p class="small">Ce message parle ${unJob ? "du métier accessible" : "des métiers accessibles"} avec ce diplôme seul.${p.suite ? ` ${esc(p.suite)}` : ""} Avec un diplôme de plus, d'autres métiers s'ouvrent.</p>` : "";
  const ocde = net && r.ocde_confirme === false ? `<p class="small">Une autre mesure de l'IA, celle de l'OCDE, ne confirme pas ce message : prenez-le avec plus de prudence.</p>` : "";
  const reserves = titre ? `<p class="muted small">${["C'est une estimation sur des métiers, pas un avis sur vous, sur la formation ou sur l'établissement.",
    net ? "Nous n'avons pas encore pu vérifier ce message sur l'emploi des diplômés." : "",
    p.emploi === false ? "Aucun taux d'emploi publié pour cette formation." : "",
    robSaison(jour) ? "Notre méthode a changé pendant l'hiver 2026-2027. Ce n'est pas une nouvelle sur ces métiers." : ""].filter(Boolean).join(" ")}</p>` : "";
  // owner, 2026-12-09: a fiche no longer active is read through the one France Compétences names as replacing it, said
  const ce = r.certification;
  const succ = ce && ce.via === "succession" ? `<p class="small">La fiche RNCP de cet intitulé n'est plus active. Nous lisons celle que France Compétences désigne pour la remplacer${ce.intitule ? ` : « ${esc(ce.intitule)} »` : ""}. Lien moins direct.</p>` : "";
  const list = (faits.length ? `<ul class="rob-faits">${faits.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "");
  const seul = r.diplome_seul && r.diplome_seul.n ? `<h3>Avec ce diplôme seul</h3><p class="small">${m === "non_calcule" ? robN(r.diplome_seul.n) : esc(robJobs(r.diplome_seul))}${m !== "non_calcule" && r.diplome_seul.mediane != null ? `. Score médian de ces métiers : ${robNum(r.diplome_seul.mediane)} sur 100` : ""}. Ce sont les métiers de la fiche Onisep du diplôme, sans études de plus.</p>` : "";
  const am = r.master && r.master.apres_master;
  const gain = am && am.n ? `<h3>Après un master de l'université</h3><p class="small">${esc(robJobs(am))}${am.mediane != null ? `. Score médian : ${robNum(am.mediane)} sur 100${r.diplome_seul && r.diplome_seul.mediane != null ? `, contre ${robNum(r.diplome_seul.mediane)} avec la licence seule` : ""}` : ""}.${cp.insertion != null ? ` Emploi stable 18 mois après ces masters : ${robNum(cp.insertion)} % des diplômés salariés, ${r.master.insertion_masters > 1 ? `moyenne des ${robNum(r.master.insertion_masters)} masters publiés pesés par leurs admis` : "chiffre du seul master publié"} (InserSup ; ${estimTag("", false, true)}).` : ""}</p>` : "";
  const bts = p.ins && (p.ins.rows || []).length ? p.ins.rows : null;      // the fold names what is published in it: a rate of jobs, or only of further study
  const publie = robInsPublie(p.ins, p.but), plus = `${list}${publie}${seul}${gain}`;
  const plusHtml = plus ? `<details class="more-card"><summary>Débouchés et compétences${!publie.includes("<strong>") ? "" : bts && !bts.some((x) => x.taux_emploi_6 != null) ? ", poursuite d'études publiée" : ", insertion publiée"}</summary>${plus}</details>` : "";
  const rn = r.rncp || {};
  const num = /^RNCP\d+$/.test(rn.fiche || "") ? rn.fiche.slice(4) : null;
  const blocs = (rn.blocs || []).length ? `<details class="more-card"><summary>Les blocs de compétences du diplôme (RNCP)</summary><ul class="small">${rn.blocs.map((b) => `<li>${esc(b)}</li>`).join("")}</ul>
      <p class="muted small">Tels que les publie France Compétences${rn.intitule ? ` pour « ${esc(rn.intitule)} »` : ""} (${esc(ROBF_LIEN[rn.lien] || "")})${num ? ` · <a href="https://www.francecompetences.fr/recherche/rncp/${num}/" target="_blank" rel="noopener">fiche RNCP ${esc(num)} ↗</a>` : ""}.</p></details>` : "";
  const score = s ? `${m === "non_calcule" ? '<p class="small">Nous ne donnons pas de tendance pour cette formation : ce score ne la remplace pas.</p>' : ""}<p class="small">Ce score ne donne pas le message, et ne sert pas à comparer deux formations : il ajoute aux métiers les autres lignes ci-dessous.${unJob ? " Un diplôme relié à un seul métier y perd les points de la diversité, sans que ce soit un défaut." : ""}</p>
      <p>Score : <strong>${robNum(s.median)}</strong> sur 100, médiane des trois scénarios. Selon le scénario, de <strong>${robNum(s.min)}</strong> à <strong>${robNum(s.max)}</strong>${s.dependance_scenario ? ' · <span class="badge">dépend du scénario</span>' : ""}. ${estimTag("")}</p>` : "";
  const scen = s && r.scenarios ? `<div class="scroll"><table><tr><th>Scénario</th><th class="num">Score</th></tr>
      ${["S1", "S2", "S3"].map((x) => `<tr><td>${esc(ROB_SCEN[x])}</td><td class="num" data-label="Score">${robNum(r.scenarios[x])}</td></tr>`).join("")}</table></div>` : "";
  const row = (lab, v) => `<tr><td>${lab}</td><td class="num" data-label="Sur 100">${v == null ? "—" : robNum(v)}</td></tr>`;
  const comp = `<div class="scroll"><table><tr><th>Ce qui compte</th><th class="num">Sur 100</th></tr>
      ${row("Robustesse des métiers visés (60 %)", cp.metiers)}${row("Insertion après le diplôme de sortie (10 %)", cp.insertion)}
      ${row("Diversité des débouchés (15 %)", cp.diversite)}${row("Compétences transférables (15 %)", cp.competences)}</table></div>
      <p class="small">Une ligne « — » n'est pas publiée pour cette formation : le score se calcule sur les autres lignes, et la couverture baisse.</p>`;
  const conf = `<p class="small"><strong>${esc(ROB_CONF[k.niveau] || "")}</strong>${k.valeur != null ? ` (${fmt2(k.valeur)} sur 1, la plus faible de quatre mesures : fraîcheur des sources ${fmt2(k.fraicheur)}, liens observés ${fmt2(k.donnees_observees)}, accord des sources ${fmt2(k.accord_sources)}, couverture ${fmt2(k.couverture)})` : ""}.</p>`;
  const src = `<details class="more-card"><summary>D'où vient ce repère ?</summary>
      <p class="small">Chaque métier visé a son propre calcul (voir sa page) : son exposition à l'IA générative et ses besoins de recrutement d'ici 2035. Le message fait la moyenne des métiers de la formation et la compare à celle des autres formations. La comparaison porte sur toutes les formations, y compris les licences et les prépas, pas seulement sur les BTS et les BUT.</p>
      <p class="small">La formation doit rester parmi les 30 % les mieux ou les moins bien placées dans au moins 8 tirages de poids sur 10. Elle doit y rester aussi dans six autres calculs, où une source est retirée ou remplacée. La mesure de l'OCDE n'en fait pas partie : si la formation y perd sa place, nous le disons.</p>
      <p class="small">Ces essais portent sur la place de la formation, pas sur chacune des deux raisons, dont l'écart peut être petit.${net && !unJob ? " Chaque métier mesuré compte autant, même s'il embauche peu de diplômés. Un métier aux données insuffisantes ne compte pas." : ""} Version du modèle ${esc(r.model_version)}.</p>
      <p class="small">Le score du « Détail du calcul » pèse les métiers visés (60 %) et l'insertion publiée après le diplôme de sortie (10 %). Il ajoute la diversité des débouchés (15 %) et les compétences transférables (15 %). Le BTS, mesuré à 6 mois, reste à part. Les compétences viennent de la fiche RNCP du diplôme et du ROME 4.0 de France Travail. Une compétence est transférable quand France Travail la classe « transverse », ou quand au moins 20 fiches métiers la partagent.</p>
      <p class="muted small">Sources sur la formation : Onisep, Idéo (licence ODbL). France Compétences, RNCP, et France Travail, ROME 4.0 (Licence Ouverte). MonMaster et InserSup (MESR). Sources sur les métiers : OIT, Anthropic Economic Index, Cedefop, Dares, France Travail.</p></details>`;
  return `<div class="card" id="robustesse"><h2>${ROBF_TITRE}</h2>${sous}
    ${tete}${suite}${ocde}${reserves}${robVoisine(r.voisine)}${succ}${robMetiers(r.metiers || {}, r.metier_seul || (r.voisine || {}).regle === "pppe_professeur_ecoles")}
    ${plusHtml}${blocs}<details class="more-card"><summary>Détail du calcul</summary>${score}${scen}${comp}${conf}</details>${src}${comment}</div>`;
}

// ---- Sprint 15: l'IA générative et les tâches du métier (OIT 2025, France Travail) -----
// Published ILO exposure per ISCO code (gradient and mean task score), every code of the job shown with its title count;
// the RANGE of the means, never an average, never combined with the 2030 figures; a potential of tasks, not job losses.
const IA_GRADIENT = {
  "Not Exposed": "non exposé", "Minimal Exposure": "exposition minimale",
  "Exposed: Gradient 1": "exposé, gradient 1 sur 4", "Exposed: Gradient 2": "exposé, gradient 2 sur 4",
  "Exposed: Gradient 3": "exposé, gradient 3 sur 4", "Exposed: Gradient 4": "exposé, gradient 4 sur 4",
};
function iaCard(ia) {
  if (!ia || ((!ia.isco || !ia.isco.length) && (!ia.tags || !ia.tags.length))) return "";
  const score = (x) => (x === null || x === undefined ? "—" : Number(x).toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
  // θ: the range over the code's US occupations (O*NET), never an average; a code without one says so
  const span = (lo, hi) => (score(lo) === score(hi) ? score(lo) : `${score(lo)} à ${score(hi)}`);
  const theta = (i) => (i.theta_min === null || i.theta_min === undefined ? '<span class="muted">non calculée</span>'
    : `${span(i.theta_min, i.theta_max)}<div class="muted small">${fmt(i.n_onet)} profession${i.n_onet > 1 ? "s" : ""} US</div>`);
  const rows = (ia.isco || []).map((i) => `<tr><td>${esc(i.code)}</td><td>${esc(i.libelle || "")}<div class="muted small">${fmt(i.n_intitules)} intitulé${i.n_intitules > 1 ? "s" : ""} de profession</div></td>
      <td>${i.gradient ? esc(IA_GRADIENT[i.gradient] || i.gradient) : '<span class="muted">pas de note pour ce code</span>'}</td><td class="num">${score(i.score)}</td>
      <td class="num">${theta(i)}</td></tr>`).join("");
  const range = ia.min === null || ia.min === undefined ? ""
    : ia.min === ia.max ? `<p class="small">Note moyenne des tâches : ${score(ia.min)} sur 1.</p>`
    : `<p class="small">Selon les intitulés de ce métier, la note moyenne des tâches va de ${score(ia.min)} à ${score(ia.max)} sur 1.</p>`;
  const tagText = { Oui: "liée à la transition numérique", Non: "non liée à la transition numérique" };
  const tags = (ia.tags || []).length ? `<p class="small">France Travail : ${ia.tags.map((t) => `fiche ROME ${esc(t.rome)} ${t.transition_numerique ? esc(tagText[t.transition_numerique] || "") : "non renseignée pour la transition numérique"}`).join(" ; ")}.</p>` : "";
  // lot 1, PR 10: the codes (ISCO-08, O*NET) and the method are folded under « Détail du calcul et sources », never removed
  return `<div class="card"><h2>L'IA générative et les tâches de ce métier</h2>
    <p class="muted small">L'Organisation internationale du travail (OIT) a noté chaque tâche de chaque métier selon la part que l'IA générative pourrait en faire. C'est un potentiel technique des tâches, pas une prévision de pertes d'emplois ni un risque pour vous : un métier exposé est plus souvent transformé que remplacé.</p>
    ${range}
    ${ia.theta_min === null || ia.theta_min === undefined ? "" : `<p class="small">Complémentarité humaine (méthode du FMI, estimation adaptée) : de ${score(ia.theta_min)} à ${score(ia.theta_max)} sur 1 selon le code et la profession américaine. Plus elle est haute, plus le métier a des traits qui font de l'IA un outil d'appui plutôt qu'un remplaçant (contact humain, responsabilité, conditions physiques, décisions lourdes, travail peu routinier, longue formation).</p>`}
    ${tags}
    <details class="more-card"><summary>Détail du calcul et sources</summary>
    ${rows ? `<div class="scroll"><table><tr><th>ISCO-08</th><th>Groupe de base</th><th>Classement OIT</th><th class="num">Note moyenne des tâches</th><th class="num">Complémentarité humaine</th></tr>${rows}</table></div>` : ""}
    <p class="muted small">Le classement de l'OIT tient compte de la note moyenne et de l'écart entre les tâches : deux notes proches peuvent avoir deux classements différents. Les codes ISCO viennent des intitulés de profession (voir les codes officiels plus bas) ; on ne fait pas la moyenne entre eux. La complémentarité humaine reprend la méthode du FMI (Pizzinelli et al., 2023) sur les données américaines O*NET 31.0 : c'est une estimation adaptée (fiabilité C), pas le score publié par le FMI ; elle passe par les tables officielles O*NET et BLS (O*NET-SOC 2019, SOC 2018, SOC 2010, ISCO-08). Elle n'est jamais combinée avec la note de l'OIT. Sources : OIT, Gmyrek, Berg et al. (2025), « Generative AI and Jobs: A Refined Global Index of Occupational Exposure », CC BY 4.0 ; France Travail, étiquettes des fiches ROME (octobre 2026) ; O*NET 31.0 (U.S. Department of Labor, CC BY 4.0) ; BLS, tables de passage SOC et ISCO-08.</p></details></div>`;
}

// ---- Sprint 14 follow-up: les recrutements prévus en 2026 (enquête BMO de France Travail) -----
// Employers' hiring INTENTIONS for one year: published cells summed (masked values below 5 count as 0, so totals are
// floors: "au moins"); a share is flagged fragile when masked cells could move it by more than 5 points.
function bmoCard(b) {
  if (!b || !Array.isArray(b.familles) || !b.familles.length) return "";
  const n = b.national || {};
  const pct = (x) => (x === null || x === undefined ? "—" : `${fmt(x * 100)} %`);
  const one = (f) => {
    // audit 3 (Sarah): a family is named in words; its code stays in « Détail du calcul » (lot 1, PR 10)
    if (f.absent) return `<h3>${esc(f.libelle || "Une autre famille de métiers")}</h3><p class="small muted">Pas de chiffre BMO pour cette famille.</p>`;
    // no 2025 comparison: in 2026 France Travail splits areas into local committees, so more cells are masked and
    // the 2026 floors are lower for that reason alone (a drop would be partly an artefact)
    return `<h3>${esc(f.libelle || "Famille de métiers")}</h3>
      ${f.toutes_qualifications ? "" : `<p class="small muted">Une des familles possibles selon la qualification du poste.</p>`}
      <div class="scroll"><table>
        <tr><td>Recrutements envisagés en 2026, en France</td><td class="num">au moins ${fmt(f.projets)}</td></tr>
        <tr><td>dont jugés difficiles par les employeurs</td><td class="num">${pct(f.part_difficile)}${f.fragile ? ' <span class="badge">fragile</span>' : ""} <span class="muted small">(tous métiers : ${pct(n.part_difficile)})</span></td></tr>
        <tr><td>dont saisonniers</td><td class="num">${pct(f.part_saisonniere)} <span class="muted small">(tous métiers : ${pct(n.part_saisonniere)})</span></td></tr>
      </table></div>`;
  };
  return `<div class="card"><h2>Les recrutements prévus en 2026</h2>
    <p class="muted small">Intentions d'embauche déclarées par les employeurs pour cette année (enquête BMO) : ce ne sont ni des offres d'emploi ni des embauches, et cela ne dit rien de l'emploi en 2030. Les chiffres sont ceux de toute la famille de métiers.</p>
    ${b.familles.map(one).join("")}
    <p class="muted small">France Travail masque les valeurs inférieures à 5 : elles comptent pour 0, d'où « au moins ». Une part est « fragile » quand ces valeurs masquées pourraient la déplacer de plus de 5 points. Source : France Travail, enquête Besoins en main-d'œuvre 2026 et 2025, sommes des bassins d'emploi publiés. Licence Ouverte.</p></div>`;
}

// ---- Sprint 14: l'emploi du métier d'ici 2030 (Dares / France Stratégie) -----------
// Published figures per job family (thousands), never a chance or a promise; the imbalance is shown as the range of
// the 5 published scenarios and read with a fixed rule on its sign; no figure beyond 2030 (none is published).
const M2030_LECTURE = {
  debutants_insuffisants: "Dans les 5 scénarios, les jeunes débutants ne suffiraient pas à pourvoir les postes : le métier devrait aussi recruter d'autres profils (reconversions, mobilités).",
  debutants_nombreux: "Dans les 5 scénarios, il y aurait plus de jeunes débutants que de postes à pourvoir : l'entrée dans le métier pourrait être plus disputée.",
  incertain: "Selon les scénarios, l'écart change de sens : on ne peut pas conclure.",
};
function kPeople(k, signed = false) {
  if (k === null || k === undefined) return "—";
  if (Math.abs(k) < 0.5) return "moins de 500";
  const v = fmt(Math.round(Math.abs(k)) * 1000);
  return signed ? `${k < 0 ? "−" : "+"}${v}` : `${k < 0 ? "−" : ""}${v}`;
}
function emploi2030Card(fams) {
  if (!Array.isArray(fams) || !fams.length) return "";
  const one = (f) => {
    const head = `<h3>${esc(f.libelle || "Famille de métiers")}</h3>`;   // audit 3: the code stays in « Détail du calcul »
    if (f.absent) return `${head}<p class="small muted">Pas de chiffre : ${esc(f.raison || "")}.</p>`;
    const m = f.milliers || {}, p = f.parts || {}, d = f.desequilibre || {};
    const pct = (x) => (x === null || x === undefined ? "" : ` (${fmt(x * 100)} % des emplois de 2019)`);
    return `${head}
      ${f.calcule ? `<p class="small warn">Le classeur ne publie ces familles qu'ensemble, au sein de leur domaine : chiffres calculés (domaine moins les familles publiées).</p>` : ""}
      ${f.origine && f.origine.some((o) => o !== "onisep") ? `<p class="small muted">Famille trouvée à partir d'un code ROME retrouvé par le nom du métier (moins sûr, voir les codes officiels plus bas).</p>` : ""}
      <p class="small">${kPeople(m.emploi_2019)} emplois en 2019${f.toutes_qualifications ? "" : " · une des familles possibles selon la qualification du poste"}.</p>
      <div class="scroll"><table>
        <tr><td>Postes à pourvoir entre 2019 et 2030</td><td class="num">${kPeople(m.postes)}${pct(p.postes)}</td></tr>
        <tr><td class="muted small">dont départs en fin de carrière</td><td class="num small">${kPeople(m.departs)}</td></tr>
        <tr><td class="muted small">dont créations nettes d'emploi</td><td class="num small">${kPeople(m.creations, true)}</td></tr>
        <tr><td>Jeunes débutants attendus</td><td class="num">${kPeople(m.debutants)}</td></tr>
        <tr><td>Écart postes − débutants, selon les 5 scénarios</td><td class="num">de ${kPeople(d.min, true)} à ${kPeople(d.max, true)} <span class="muted small">(référence ${kPeople(d.reference, true)})</span></td></tr>
      </table></div>
      ${f.lecture ? `<p class="small">${M2030_LECTURE[f.lecture]}</p>` : ""}`;
  };
  return `<div class="card"><h2>L'emploi dans ce métier d'ici 2030</h2>
    <p class="muted small">Projection de la Dares et de France Stratégie par famille de métiers, sous hypothèses : ce n'est ni une prévision ni une promesse. Les chiffres sont ceux de toute la famille, pas seulement de ce métier.${fams.length > 1 ? " Ce métier relève de plusieurs familles selon la qualification du poste : chacune a ses chiffres." : ""}</p>
    ${fams.map(one).join("")}
    <p class="muted small">Aucune projection officielle par métier n'existe au-delà de 2030 : pas de chiffre pour 2035. Source : Dares et France Stratégie, « Les métiers en 2030 » (2022), projections 2019-2030, scénario de référence et 4 variantes. Licence Ouverte.</p></div>`;
}

// ---- Sprint 13: les codes officiels du métier (ROME -> FAP -> ISCO-08) --------
// Codes, not figures: every family a ROME code can lead to is listed with the qualification it applies to,
// none is picked for the student; ISCO codes come with the number of job titles behind them, never a share.
function qualifText(q) {
  if (!q || q.toutes) return "toutes qualifications";
  if (!q.libelles) return "selon la qualification du poste";
  return `pour : ${q.libelles.map(esc).join(", ")}`;
}
function codesCard(codes) {
  if (!Array.isArray(codes)) return "";
  const head = `<h2>Les codes officiels de ce métier</h2>
    <p class="muted small">Ils relient ce métier aux statistiques de l'emploi (projections à 2030, exposition à l'IA : prochaines étapes). Ce sont des codes, pas des chiffres sur l'emploi.</p>`;
  if (!codes.length) return `<div class="card">${head}<p class="small">L'Onisep ne donne pas de code ROME pour ce métier : il n'est pas encore relié aux statistiques de l'emploi.</p></div>`;
  const one = (c) => {
    if (!c.connu) return `<h3>Code ROME ${esc(c.rome)}</h3><p class="small">Ce code n'est pas dans les tables de passage de la Dares.</p>`;
    const fam = (xs, sub) => xs.length ? `<ul class="small">${xs.map((f) => `<li><strong>${esc(f.code)}</strong> ${esc(f.libelle || "")}${sub(f)} · <span class="muted">${qualifText(f.qualifications)}</span></li>`).join("")}</ul>`
      : `<p class="small muted">Aucune famille dans la table de la Dares.</p>`;
    const full = c.isco.filter((i) => i.precision === 4), part = c.isco.filter((i) => i.precision < 4);
    const isco = !c.isco.length ? `<p class="small muted">Aucun code ISCO-08 trouvé par les intitulés de profession.</p>`
      : `${full.length ? `<div class="scroll"><table><tr><th>ISCO-08</th><th>Groupe de base</th><th class="num">Intitulés de profession</th></tr>
        ${full.map((i) => `<tr><td>${esc(i.code)}</td><td>${esc(i.libelle || "")}<div class="muted small">${qualifText(i.qualifications)}</div></td><td class="num">${fmt(i.n_intitules)}</td></tr>`).join("")}</table></div>` : ""}
        ${part.length ? `<p class="small muted">Codes partiels (l'intitulé ne permet pas d'aller jusqu'au groupe de base) : ${part.map((i) => `${esc(i.code.slice(0, i.precision))}${"x".repeat(4 - i.precision)} (${fmt(i.n_intitules)} intitulé${i.n_intitules > 1 ? "s" : ""})`).join(", ")}.</p>` : ""}`;
    // a code found from the job's name (the Onisep sheet gives none): said so, with the method's check in counts
    const how = { intitule_dares: "un intitulé de profession de la Dares", appellation_rome: "une appellation du ROME (France Travail)" };
    const k = c.controle || {};
    const found = c.origine === "analogie" ? `<p class="small warn">Code choisi par analogie avec un métier voisin, la fiche Onisep ne donnant pas de code ROME : ${esc(c.motif || "")}.</p>`
      : c.origine === "nom_verifie" ? `<p class="small warn">Code retrouvé par le nom du métier dans le répertoire de France Travail, puis vérifié à la main : la fiche Onisep ne donne pas de code ROME. C'est moins sûr qu'un code donné par l'Onisep.${c.motif ? ` Ici, ${esc(c.motif)}.` : ""}</p>`
      : c.origine && c.origine !== "onisep" ? `<p class="small warn">Code retrouvé par le nom du métier, identique à ${how[c.origine] || "un intitulé"} : la fiche Onisep ne donne pas de code ROME. C'est moins sûr qu'un code donné par l'Onisep${k.n_metiers ? ` : sur ${fmt(k.n_metiers)} métiers dont l'Onisep donne le code, cette méthode retrouve un bon code pour ${fmt(k.n_ok)}` : ""}.</p>` : "";
    return `<h3>Fiche ROME ${esc(c.rome)} · ${esc(c.intitule || "")}</h3>${found}
      <p class="small"><strong>Famille professionnelle FAP-2021</strong> (Dares, table officielle code à code)</p>
      ${fam(c.fap2021, (f) => f.fap86 ? ` <span class="muted">(${esc(f.fap86)} ${esc(f.libelle86 || "")})</span>` : "")}
      <p class="small"><strong>Famille FAP-2009</strong>, celle des projections « Les métiers en 2030 » (Dares, table officielle code à code)</p>
      ${fam(c.fap2009, (f) => f.libelle87 ? ` <span class="muted">(${esc(f.fap87)} ${esc(f.libelle87)})</span>` : "")}
      <p class="small"><strong>Codes ISCO-08 possibles</strong> (classification internationale du BIT), retrouvés par les intitulés de profession : la Dares relie l'intitulé au code ROME, l'Insee le code en ISCO. Le nombre d'intitulés n'est pas une part des emplois.</p>
      ${isco}`;
  };
  // lot 1, PR 10: the families and codes (FAP, ISCO-08) are folded, never removed: the testers read them as jargon
  return `<div class="card">${head}<details class="more-card"><summary>Voir les familles et les codes officiels</summary>${codes.map(one).join("")}
    <p class="muted small">Sources : Onisep (codes ROME de la fiche métier) ; Dares (passages ROME → FAP-2021 et FAP-2009, intitulés de profession) ; Insee (codification ISCO-08 des intitulés) ; France Travail (appellations du ROME, pour les métiers sans code Onisep). Licence Ouverte.</p></details></div>`;
}

