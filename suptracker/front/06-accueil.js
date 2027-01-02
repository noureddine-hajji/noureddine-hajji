// ---- views -----------------------------------------------------------------
const INTERP_LABEL = { option: "Option", lieu: "Lieu", sigle: "Mot compris", "corrigé": "Corrigé", "approché": "Mot approché", "ignoré": "Ignoré", uai: "Établissement (UAI)", ou: "Au choix" };
// ---- offer options (cartographie Parcoursup) and offer timing ---------------------------------
const OPT_LABEL = { internat: "Internat", apprentissage: "Apprentissage", distance: "À distance", sport: "Sportifs de haut niveau", art: "Artistes de haut niveau" };
// small drawn icons (trusted constants, never data): the design guidelines rule out emoji as markers
const ICO = (d) => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
const ICONS = {
  search: ICO('<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/>'),
  job: ICO('<rect x="3.5" y="7.5" width="17" height="12" rx="2"/><path d="M9 7.5V5.5h6v2"/>'),
  idea: ICO('<path d="M9 17.5h6M10 20.5h4"/><path d="M8.5 14.5a6 6 0 1 1 7 0c-.6.5-1 1.2-1 2H9.5c0-.8-.4-1.5-1-2z"/>'),
  compass: ICO('<circle cx="12" cy="12" r="8.5"/><path d="M15.5 8.5l-2 5-5 2 2-5z"/>'),
  check: ICO('<path d="M5 12.5l4.5 4.5L19 7.5"/>'),
  reorientation: ICO('<path d="M4 17h9a4 4 0 0 0 0-8H7"/><path d="M10 6L7 9l3 3"/>'),
  profile: ICO('<circle cx="12" cy="8" r="3.5"/><path d="M5 20c1-4 4-6 7-6s6 2 7 6"/>'),
  warn: ICO('<path d="M12 4l9 16H3z"/><path d="M12 10v4.5M12 17.5v.5"/>'),
  partager: ICO('<path d="M12 15V4M8 7.5L12 3.5l4 4M6 11H5v9h14v-9h-1"/>'),
  filter: ICO('<path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/>'),
  places: ICO('<rect x="4" y="9" width="16" height="8" rx="2"/><path d="M7 17v3M17 17v3M7 9V6.5A1.5 1.5 0 0 1 8.5 5h7A1.5 1.5 0 0 1 17 6.5V9"/>'),
  edit: ICO('<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>'),
  list: ICO('<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>'),
  map: ICO('<path d="M9 4.5l-5 2v13l5-2 6 2 5-2v-13l-5 2z"/><path d="M9 4.5v13M15 6.5v13"/>'),
  internat: ICO('<path d="M4 11l8-6 8 6"/><path d="M6 10v9h12v-9"/>'),
  calendar: ICO('<rect x="4" y="5.5" width="16" height="14.5" rx="2"/><path d="M4 10h16M8.5 3.5v4M15.5 3.5v4"/>'),
  apprentissage: ICO('<path d="M14.5 6.5a4 4 0 0 0 5 5l-8.5 8.5a2.1 2.1 0 0 1-3-3z"/>'),
  distance: ICO('<rect x="3.5" y="5" width="17" height="11" rx="1.5"/><path d="M8 20h8M12 16v4"/>'),
  sport: ICO('<circle cx="12" cy="14" r="5.5"/><path d="M8.5 3.5l3.5 5 3.5-5"/>'),
  art: ICO('<path d="M12 3.5a8.5 8.5 0 1 0 0 17c1.5 0 2-1 1.5-2.2-.6-1.4.4-2.8 1.9-2.8H18a3.5 3.5 0 0 0 3.5-3.5c0-4.9-4.3-8.5-9.5-8.5z"/><circle cx="8" cy="11" r="1"/><circle cx="12" cy="8" r="1"/><circle cx="16" cy="11" r="1"/>'),
};
const OPT_ICON = { internat: ICONS.internat, apprentissage: ICONS.apprentissage, distance: ICONS.distance, sport: ICONS.sport, art: ICONS.art };
const INTERNAT_LABEL = { mixte: "Internat filles et garçons", filles: "Internat filles", garcons: "Internat garçons", oui: "Internat" };
function offerList(r) {
  const out = [];
  if (INTERNAT_LABEL[r.internat]) out.push(["internat", INTERNAT_LABEL[r.internat]]);
  if (r.apprentissage === true) out.push(["apprentissage", "En apprentissage"]);
  if (r.distance === "partielle") out.push(["distance", "Enseignement partiellement à distance"]);
  if (r.distance === "totale") out.push(["distance", "Enseignement à distance"]);
  if (r.amenag_sport === true) out.push(["sport", "Aménagements pour sportifs de haut niveau"]);
  if (r.amenag_art === true) out.push(["art", "Aménagements pour artistes de haut niveau"]);
  return out;
}
// compact (search results): sport / art arrangements are declared by ~40 % of formations, so they
// would be noise in a result list; they stay on the fiche
const offerBadges = (r, compact = false) => offerList(r).filter(([k]) => !compact || !["sport", "art"].includes(k)).map(([k, t]) => `<span class="badge offer" title="${esc(t)}"><span aria-hidden="true">${OPT_ICON[k]}</span> ${esc(k === "distance" ? t.replace("Enseignement ", "") : OPT_LABEL[k])}</span>`).join("");


// ---- Sprint R7 (owner, 2026-11-12): "Construire ma liste", the five steps of the site in one place ----
// Everything it reads stays in this browser: the profile, the list and two flags (a formation page opened, the list shared).
// The list is read with the profile bar's own query, with the average the browser keeps (R6). Counts and facts, never a chance;
// the progress is never sent (the page view is counted like any other page, nothing more).
const GUIDE_STEPS = [
  { key: "profil", titre: "Mon profil", href: "#/profil" },
  { key: "explorer", titre: "Explorer les formations", href: "#/carte" },
  { key: "voeux", titre: "Ajouter des vœux", href: "#/voeux" },
  { key: "securite", titre: "Garder au moins un vœu de sécurité solide", href: "#/voeux" },
  { key: "partager", titre: "Partager ma liste", href: "#/voeux" },
];
function guideCount(G) {
  const f = G.faites - (G.sans || 0);
  return `${fmt(f)} étape${f > 1 ? "s" : ""} faite${f > 1 ? "s" : ""}${G.sans ? `, ${fmt(G.sans)} sans objet` : ""}, sur 5.`;
}
const GUIDE_STATUT = { fait: "Fait", a_faire: "À faire", en_attente: "Plus tard", lecture: "Lecture…", indisponible: "Lecture impossible", sans_objet: "Sans objet", hors_site: "Hors du site" };
// a profile the site can read: a situation outside terminale, or a bac, a mention (or an average) and, for bac général, two
// different specialties (the same rules as "Mon profil")
function profileReady(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return false;
  if (isReo(raw)) return true;
  if (!["bg", "bt", "bp"].includes(raw.serie)) return false;
  if (!MENTION_CODES.includes(raw.mention) && validMoyenne(raw.moyenne) === null) return false;
  return raw.serie !== "bg" || (typeof raw.spe1 === "string" && typeof raw.spe2 === "string" && !!raw.spe1 && !!raw.spe2 && raw.spe1 !== raw.spe2);
}
// the state of each step. lecture: the list's reading (voeux.read_list), null while it is read, undefined when it could not be
// tache (sprint 13.1; owner, 1 January 2027): where the student's area holds almost no solid sécurité, the step is two to confirm (tacheAire)
function guideState(raw, ids, lecture, flags, tache) {
  const ready = profileReady(raw), reo = ready && isReo(raw), n = ids.length;
  const st = {
    profil: ready ? "fait" : "a_faire",
    explorer: flags.vu || n > 0 ? "fait" : "a_faire",
    voeux: n > 0 ? "fait" : "a_faire",
    securite: reo ? "sans_objet" : !ready || !n ? "en_attente" : lecture === null ? "lecture" : lecture === undefined ? "indisponible"
      : tache && tache.faite ? "fait" : tache && tacheAireHors(tache) ? "hors_site" : lecture.securite_sure > 0 ? "fait" : "a_faire",
    partager: !n ? "en_attente" : flags.partage ? "fait" : "a_faire",
  };
  const steps = GUIDE_STEPS.map((x) => ({ ...x, href: x.key === "securite" && reo ? "#/reorientation" : x.href, statut: st[x.key], ...(x.key === "securite" && tache && !reo && tacheAireTitre(tache) ? { titre: tacheAireTitre(tache), ...(tacheAireProfil(tache) ? { href: "#/profil" } : {}) } : {}) }));
  const next = steps.find((x) => x.statut === "a_faire") || null;
  return { steps, next: next ? next.key : null, faites: steps.filter((x) => x.statut === "fait" || x.statut === "sans_objet").length,
    sans: steps.filter((x) => x.statut === "sans_objet").length };   // audit 8 sixth pass: a « Sans objet » step is said apart, never « faite »
}
function guideFlags() { return { vu: store.get("guideVu", false) === true, partage: store.get("guidePartage", false) === true }; }
function guideHtml(G, c) {
  const st = Object.fromEntries(G.steps.map((x) => [x.key, x.statut]));
  const safety = c.tache ? esc(tacheAireTxt(c.tache)) : { fait: `${fmt(c.sure)} vœu${c.sure > 1 ? "x" : ""} de sécurité solide${c.sure > 1 ? "s" : ""} dans votre liste : un repère, pas une promesse.`,
    a_faire: "Aucun vœu de sécurité solide dans votre liste pour l'instant.", lecture: "Lecture de votre liste…",
    indisponible: "Votre liste n'a pas pu être lue pour le moment.", en_attente: "Après votre profil et vos premiers vœux." }[st.securite] || "";
  const body = {
    profil: `<p>Votre bac, vos spécialités et votre mention visée, ou votre situation si vous n'êtes plus en terminale. SupCompass lit ensuite chaque formation pour vous. Votre profil reste dans ce navigateur.</p>${c.profLine ? `<p class="small">Votre profil : <strong>${c.profLine}</strong></p>` : ""}
      <a class="btnlink" href="#/profil">${st.profil === "fait" ? "Modifier mon profil" : "Créer mon profil"}</a>`,
    explorer: `<p>Cherchez une formation par son nom, sa ville ou un métier, ou parcourez la carte. Ouvrez la page d'une formation pour voir ses chiffres officiels et ce que regarde le jury.</p>
      <div class="toolbar"><a class="btnlink" href="#/">Rechercher</a><a class="btnlink" href="#/carte">La carte</a><a class="btnlink" href="#/metiers">Par métier</a></div>`,
    voeux: `<p>Sur la page d'une formation, choisissez « Ajouter à mes vœux ». Parcoursup accepte jusqu'à ${VOEUX_PARCOURSUP_MAX} vœux (hors sous-vœux), et ils ne sont pas classés : l'ordre de votre liste ne compte pas.</p>
      <p class="small">${c.n ? `${fmt(c.n)} formation${c.n > 1 ? "s" : ""} dans votre liste (les sous-vœux d'un même vœu multiple comptent pour un seul vœu).` : "Votre liste est vide pour l'instant."}</p><a class="btnlink" href="#/voeux">Voir mes vœux</a>`,
    securite: c.reo
      ? `<p>Hors terminale, aucune zone n'est publiée : les chiffres officiels ne donnent ni mention ni série pour ces candidats. Comparez plutôt l'accès estimé hors terminale des formations.</p><a class="btnlink" href="#/reorientation">Je me réoriente</a>`
      : c.tache ? `<p>Une sécurité solide a une fiabilité forte. Une sécurité à confirmer a une fiabilité moyenne ou faible : elle est moins sûre.</p>
      <p class="small">${safety}</p><div class="toolbar">${c.tache.etat === "academie" || c.tache.etat === "lieu" ? CP_ACAD : tacheAireHors(c.tache) ? TACHE_AIDE : ""}<a class="btnlink" href="#/voeux">Lire ma liste</a></div>`
      : `<p>${esc(solideDef(c.serie))} Si votre liste n'en a pas, « Compléter ma liste » (dans Mes vœux) en propose dans les mêmes filières.</p>
      <p class="small">${safety}</p><a class="btnlink" href="#/voeux">Lire ma liste</a>`,
    partager: `<p>Envoyez le lien de votre liste ${c.reo ? "à un proche ou au conseiller qui vous accompagne" : "à un parent ou à votre professeur principal"}, ou imprimez-la. Le lien contient seulement les numéros des formations, votre profil si vous cochez la case, et votre moyenne si vous le choisissez aussi.</p><a class="btnlink" href="#/voeux">Partager depuis Mes vœux</a>`,
  };
  const next = G.steps.find((x) => x.key === G.next);
  return `<div class="card"><h1>Construire ma liste</h1>
    <p>Cinq étapes, dans l'ordre qui vous convient. Votre avancée reste dans ce navigateur : rien n'est envoyé pour la suivre.</p>
    <div class="guide-progress" role="progressbar" aria-label="Étapes faites" aria-valuemin="0" aria-valuemax="5" aria-valuenow="${G.faites}"><span style="width:${G.faites * 20}%"></span></div>
    <p class="small">${guideCount(G)}</p>
    ${next ? `<a class="btnlink primary" href="${esc(next.href)}">Continuer : ${esc(next.titre)}</a>`
      : G.faites === GUIDE_STEPS.length ? `<p class="small">Toutes les étapes sont faites. Relisez chaque fiche sur Parcoursup avant de formuler vos vœux.</p>`
      : st.securite === "hors_site" ? `<p class="small">Il vous reste à parler de votre liste à votre professeur principal ou à un CIO. Cette étape se fait hors du site.</p>`
      : `<p class="small">${st.securite === "indisponible" ? "Votre liste n'a pas pu être lue pour le moment : rouvrez cette page un peu plus tard." : "Lecture de votre liste…"}</p>`}</div>
  <ol class="guide">${G.steps.map((x, i) => `<li class="card guide-step${x.key === G.next ? " next" : ""}">
    <div class="guide-head"><span class="guide-num" aria-hidden="true">${x.statut === "fait" ? ICONS.check : i + 1}</span><h2>${esc(x.titre)}</h2><span class="badge">${GUIDE_STATUT[x.statut]}</span></div>
    ${body[x.key]}</li>`).join("")}</ol>
  <p class="muted small">Des repères tirés des admis des campagnes ${yearsSpan()}, pas des chances d'admission. La fiche Parcoursup de chaque formation fait foi. <a href="#/info/nos-chiffres">Nos chiffres et ceux de Parcoursup</a></p>`;
}
let guideSeq = 0;
async function viewGuide() {
  const raw = store.get("profile", null), ids = voeux.get(), flags = guideFlags();
  const ready = profileReady(raw), reo = ready && isReo(raw), prof = ready ? vxProfile(raw) : null;
  const gmk = `guide:${++guideSeq}`;                                   // Codex: one token per visit, never the list alone
  $view.dataset.rendered = gmk;                                      // before any await (navigation race)
  const draw = (lecture) => {
    const tache = lecture ? tacheAire(lecture, d.voeux, prof) : null;
    $view.innerHTML = guideHtml(guideState(raw, ids, lecture, flags, tache),
      { n: ids.length, reo, serie: prof ? prof.serie : null, profLine: prof ? profileLine(prof, prof.serie) : "", sure: lecture ? lecture.securite_sure : 0, tache });
  };
  draw(null);
  if (!ready || reo || !ids.length) return;                            // nothing to read: no request
  const k = vxQuery(ids, prof).toString();                               // the profile bar's own query
  // the bar's raw answer (same query), read here for this profile: never its reading of another average
  let d = profileBar.key === k && profileBar.data && profileBar.data.lecture ? voeuxLocal(profileBar.data, prof) : null;
  if (!d) { try { d = voeuxLocal(await (profileBar.key === k && profileBar.req ? profileBar.req : api(`/api/voeux?${k}`)), prof); } catch (_) { d = null; } }
  if ($view.dataset.rendered !== gmk) return;
  draw(d && d.lecture ? d.lecture : undefined);
  if (!d || !d.lecture || d.lecture.securite_sure) return;
  // sprint 13.1: how many solid ones there are around the student, counted once the page is there; the link they are on keeps the focus
  const avant = JSON.stringify(tacheAire(d.lecture, d.voeux, prof));
  try { await aireSolides(prof, d.voeux, k); } catch (_) { return; }
  if ($view.dataset.rendered !== gmk || JSON.stringify(tacheAire(d.lecture, d.voeux, prof)) === avant) return;
  const el = document.activeElement, la = el && $view.contains(el) && el.matches("a[href]") ? [el.getAttribute("href"), el.textContent] : null;
  draw(d.lecture);
  const liens = la ? [...$view.querySelectorAll("a[href]")].filter((x) => x.getAttribute("href") === la[0]) : [];      // a link may have come before it
  if (liens.length) (liens.find((x) => x.textContent === la[1]) || liens[0]).focus({ preventScroll: true });
  bandeauRelu();
}
// audit 7 round 7 (Léa): the home card said « À lire dans Mes vœux » for the sécurité step although the profile bar had just read the
// list (« 1 solide »): it now takes the bar's OWN answer when it is the same query (no request of its own, as before)
function guideBarLecture(raw, ids) {
  if (!profileReady(raw) || isReo(raw) || !ids.length) return null;
  const prof = vxProfile(raw);
  if (profileBar.key !== vxQuery(ids, prof).toString() || !profileBar.data || !profileBar.data.lecture) return null;
  const d = voeuxLocal(profileBar.data, prof);
  return d && d.lecture ? d.lecture : null;
}
// the task of the student's area, on the same answer (tacheAire: null when it is the usual one)
function guideBarTache(raw, ids) {
  const lu = guideBarLecture(raw, ids);
  return lu ? tacheAire(lu, voeuxLocal(profileBar.data, vxProfile(raw)).voeux, vxProfile(raw)) : null;
}
function guideCardRefresh() {
  const el = typeof document !== "undefined" && document.querySelector ? document.querySelector(".guide-card") : null;
  if (el) el.outerHTML = guideCard();
}
// the home card: where the student stands (no request: the list is read by the profile bar, whose answer it reuses)
function guideCard() {
  // style B (owner, 2026-11-19): the five steps as a line of stops, each with its status read in this browser only
  const raw = store.get("profile", null), ids = voeux.get();
  const G = guideState(raw, ids, guideBarLecture(raw, ids), guideFlags(), guideBarTache(raw, ids));
  const label = (x) => (x.statut === "lecture" ? "À lire dans Mes vœux" : GUIDE_STATUT[x.statut] || "");
  return `<section class="card guide-card" aria-labelledby="gc-h"><h2 id="gc-h">Construire ma liste en 5 étapes</h2>
    <ol class="trajet">${G.steps.map((x) => `<li class="tj-${x.statut}${x.key === G.next ? " tj-next" : ""}"><a href="${esc(x.href)}"${x.key === G.next ? ' aria-current="step"' : ""}><span class="tj-dot" aria-hidden="true"></span>
      <span><strong>${esc(x.titre)}</strong><br><span class="small">${esc(label(x))}</span></span></a></li>`).join("")}</ol>
    <p class="small">${G.faites ? guideCount(G) : "Aucune étape faite pour l'instant."} Le site pas à pas, à votre rythme.</p>
    <a class="btnlink" href="#/guide">${G.faites ? "Reprendre les étapes" : "Suivre les étapes"}</a></section>`;
}

// ---- Sprint 1 (owner, 2026-11-20): « Préparer mon projet de formation motivé » ----
// For each vœu of the list, what the formation publishes on its own Parcoursup fiche (/api/projet/<code>, projet.py):
// its expectations, what its jury examines from the most important to the least, its advice, verbatim and escaped.
// The site never writes the project: the student ticks the criteria the draft covers and writes the draft; both stay in this
// browser (store "projet", read back through projetLoad, never trusted) and are NEVER sent to the server.
async function copyLocalText(s) { return navigator.clipboard.writeText(s); }
const PROJET_MAX = 20000;                                  // a draft longer than this is cut before it is kept
const projetCount = (t) => [...String(t || "")].length;    // characters as a person counts them (an emoji is one)
function projetLoad() {
  const raw = store.get("projet", null), out = {}, lus = [];
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return out;
  for (const [k, v] of Object.entries(raw)) {
    if (!/^\d{1,9}$/.test(k) || !v || typeof v !== "object" || Array.isArray(v)) continue;
    const coches = Array.isArray(v.coches) ? [...new Set(v.coches.filter((i) => Number.isInteger(i) && i >= 0 && i < 200))].sort((a, b) => a - b) : [];
    const brouillon = typeof v.brouillon === "string" ? v.brouillon.slice(0, PROJET_MAX) : "";
    if (coches.length || brouillon) lus.push([k, { coches, brouillon }]);
  }
  // a draft written under the other number joins the formation's: a student's text is never dropped (independent review)
  for (const [k, v] of lus.sort(([a], [b]) => (a !== fusion(a)) - (b !== fusion(b)))) {
    const c = fusion(k), o = out[c];
    out[c] = !o ? v : { coches: [...new Set([...o.coches, ...v.coches])].sort((a, b) => a - b), brouillon: o.brouillon === v.brouillon ? o.brouillon : [o.brouillon, v.brouillon].filter(Boolean).join("\n\n") };
  }
  return out;
}
function projetSave(cod, entry) {
  const all = projetLoad();
  if (entry && (entry.coches.length || entry.brouillon)) all[cod] = entry; else delete all[cod];
  return store.set("projet", all) !== false;
}
function projetCounter(n, limite) {
  return `${fmt(n)} caractère${n > 1 ? "s" : ""} sur ${fmt(limite)}, espaces compris.`;
}
function projetOver(n, limite) {
  return n > limite ? `Votre brouillon dépasse ${fmt(limite)} caractères. Raccourcissez-le, ou vérifiez sur Parcoursup la limite de ce vœu.` : "";
}
function projetCard(d, saved, open) {
  const cod = String(d.cod), f = d.fiche, coches = new Set(saved.coches || []), brouillon = saved.brouillon || "";
  const list = (xs) => `<ul>${xs.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;
  const link = d.fiche_url ? ` <a href="${esc(d.fiche_url)}" target="_blank" rel="noopener">Voir la fiche sur Parcoursup ↗</a>` : "";
  const body = !f ? `<p class="muted">Nous n'avons pas pu lire la fiche Parcoursup de cette formation. Ses attentes et ses critères y sont publiés.${link}</p>`
    : `${f.attendus.length ? `<h3>Ce que la formation attend</h3>${list(f.attendus)}` : ""}
      ${f.complementaires.length ? `<h3>Ce qu'elle attend en plus</h3>${list(f.complementaires)}` : ""}
      ${f.criteres.length ? `<h3>Ce que son jury regarde, du plus important au moins important</h3>
        <p class="small">Cochez un point quand votre projet en parle. Vos coches restent dans ce navigateur.</p>
        <ul class="pj-crit">${f.criteres.map((k, i) => `<li><label><input type="checkbox" data-pj="${esc(cod)}" data-i="${i}"${coches.has(i) ? " checked" : ""}>
          <span><strong>${esc(k.importance_label)}</strong> · ${esc(k.champ)} (${fmt(k.poids)} % de l'examen) : ${esc(k.critere)}${k.elements ? `<br><span class="small">${esc(k.elements)}</span>` : ""}</span></label></li>`).join("")}</ul>`
        : `<p class="small">La fiche ne publie pas le détail des critères du jury.</p>`}
      ${f.conseils.length ? `<h3>Les conseils de la formation</h3>${f.conseils.map((x) => `<p>${esc(x)}</p>`).join("")}` : ""}
      ${f.info.length ? f.info.map((x) => `<p class="small">${esc(x)}</p>`).join("") : ""}
      <p class="muted small">D'après la fiche Parcoursup ${esc(f.session)}${f.lu_le ? `, lue le ${esc(frDate(f.lu_le))}` : ""}. La fiche fait foi.${link}</p>`;
  const n = projetCount(brouillon);
  return `<details class="card projet" id="pj-${esc(cod)}"${open ? " open" : ""}>
    <summary><h2>${esc(d.etablissement)}</h2><span class="small">${titreHtml(d.formation)}${d.ville ? ` · ${esc(d.ville)}` : ""}</span></summary>
    ${body}
    <h3>Mon brouillon</h3>
    <label for="pj-txt-${esc(cod)}" class="small">Écrivez ici votre projet pour cette formation. Il reste dans ce navigateur : il n'est jamais envoyé.</label>
    <textarea id="pj-txt-${esc(cod)}" data-pjt="${esc(cod)}" data-limite="${esc(d.limite)}" maxlength="${PROJET_MAX}" rows="8">${esc(brouillon)}</textarea>
    <p class="small" id="pj-n-${esc(cod)}">${projetCounter(n, d.limite)}</p>
    <p class="warn" id="pj-over-${esc(cod)}" role="status"${n > d.limite ? "" : " hidden"}>${esc(projetOver(n, d.limite))}</p>
    <p class="warn" id="pj-save-err-${esc(cod)}" role="alert" hidden></p>
    <p class="small">Parcoursup limite le plus souvent ce texte à ${fmt(d.limite)} caractères, espaces compris (ce brouillon local accepte jusqu'à ${fmt(PROJET_MAX)} caractères). La limite affichée pour chaque vœu sur Parcoursup fait foi.</p>
    <p class="toolbar">
      <button type="button" data-pjcopy="${esc(cod)}">Copier le brouillon</button>
      <button type="button" data-pjdl="${esc(cod)}">Télécharger (.txt)</button>
      <button type="button" data-pjdel="${esc(cod)}">Effacer ce brouillon et ces coches</button>
      <span class="small muted" id="pj-msg-${esc(cod)}" role="status" aria-live="polite"></span>
    </p></details>`;
}
let projetSeq = 0;
async function viewProjet(cod) {
  const ids = voeux.get(), monSeq = ++projetSeq, mk = `projet:${monSeq}`;
  const effaceInit = effaceOnglet === "projet";
  if (effaceInit) effaceOnglet = "";
  const effaceHtml = effaceInit ? `<p class="warn" role="status" id="pj-efface-msg">${esc(EFFACE_ONGLET_MSG)}</p>` : "";
  $view.dataset.rendered = mk;                                        // before any await (navigation race)
  const sharedNote = typeof partageOn === "function" && partageOn()
    ? `<p class="warn small">Mode ordinateur partagé actif : vos brouillons seront effacés à la fermeture de l'onglet. Copiez-les ou téléchargez-les avant de partir.</p>` : "";
  const head = `<h1>Préparer mes projets de formation motivés</h1>${effaceHtml}
    <p>Pour chaque vœu, voici ce que la formation dit attendre et ce que son jury regarde. Appuyez-vous dessus pour écrire votre projet avec vos propres mots.</p>
    <p class="small">Le site n'écrit pas votre projet à votre place. Ce que vous cochez et écrivez ici reste dans ce navigateur : rien n'est envoyé.</p>${sharedNote}`;
  if (!ids.length) {
    $view.innerHTML = `${head}<div class="card"><p>Votre liste de vœux est vide : ajoutez d'abord des formations.</p><a class="btnlink" href="#/carte">Chercher des formations</a></div>`;
    return;
  }
  $view.innerHTML = `${head}<p class="muted">Chargement des fiches…</p>`;
  // sprint A4: ONE private request for the whole list (POST, API_PRIVE), never an address per vœu
  const all = await api(`/api/projet/liste?ids=${ids.map(encodeURIComponent).join(",")}`).catch(() => null);
  const res = ids.map((_, i) => (all && Array.isArray(all.formations) ? all.formations[i] : null) || null);
  if ($view.dataset.rendered !== mk) return;
  const saved = projetLoad(), open = cod && ids.includes(fusion(cod)) ? fusion(cod) : ids[0];
  const dlAll = res.some(Boolean) ? `<p class="toolbar"><button type="button" id="pj-dl-all">Télécharger tous mes brouillons (.txt)</button></p>` : "";
  $view.innerHTML = `${head}${dlAll}${res.map((d, i) => d ? projetCard(d, saved[String(d.cod)] || {}, String(d.cod) === open)
    : `<div class="card"><p class="muted">Impossible de charger la fiche de la formation ${esc(ids[i])} pour l'instant.</p></div>`).join("")}
    <p><a class="lien-seul" href="#/voeux">Retour à mes vœux</a></p>`;
  // The form is authoritative even if the last storage write failed.
  const entry = (c) => {
    const card = document.getElementById(`pj-${c}`);
    const t = document.getElementById(`pj-txt-${c}`);
    if (!card || !t) return projetLoad()[c] || { coches: [], brouillon: "" };
    const coches = [...card.querySelectorAll("input[data-pj]:checked")].map((x) => Number(x.dataset.i));
    return { coches, brouillon: t.value.slice(0, PROJET_MAX) };
  };
  const setSaveErr = (c, ok) => {
    const el = document.getElementById(`pj-save-err-${c}`);
    if (!el) return;
    el.hidden = ok;
    el.textContent = ok ? "" : "Enregistrement impossible dans ce navigateur (stockage bloqué ou plein) : copiez ou téléchargez votre brouillon avant de fermer l'onglet.";
  };
  const dlTxt = (name, text) => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const edited = (c) => {
    if (monSeq !== projetSeq || $view.dataset.rendered !== mk) return;
    const msg = document.getElementById(`pj-msg-${c}`);
    if (msg) msg.textContent = "";
    setSaveErr(c, projetSave(c, entry(c)));
  };
  const byCode = Object.fromEntries(res.filter(Boolean).map((d) => [String(d.cod), d]));
  $view.querySelectorAll("textarea[data-pjt]").forEach((t) => {
    t.oninput = () => {
      if (monSeq !== projetSeq || $view.dataset.rendered !== mk) return;
      const c = t.dataset.pjt, lim = Number(t.dataset.limite);
      edited(c);
      const n = projetCount(t.value), over = document.getElementById(`pj-over-${c}`);
      document.getElementById(`pj-n-${c}`).textContent = projetCounter(n, lim);
      if (over) { const msg = projetOver(n, lim); over.hidden = !msg; if (over.textContent !== msg) over.textContent = msg; }
    };
  });
  $view.querySelectorAll("input[data-pj]").forEach((b) => {
    b.onchange = () => edited(b.dataset.pj);
  });
  $view.querySelectorAll("button[data-pjcopy]").forEach((b) => {
    b.onclick = async () => {
      const c = b.dataset.pjcopy, t = document.getElementById(`pj-txt-${c}`), msg = document.getElementById(`pj-msg-${c}`);
      if (!t || !msg) return;
      if (!t.value) { msg.textContent = "Rien à copier : le brouillon est vide."; return; }
      try {
        await copyLocalText(t.value);
        msg.textContent = "Brouillon copié.";
      } catch (_) {
        t.select();
        msg.textContent = "Sélectionné : utilisez Ctrl+C (ou Cmd+C) pour copier.";
      }
    };
  });
  $view.querySelectorAll("button[data-pjdl]").forEach((b) => {
    b.onclick = () => {
      const c = b.dataset.pjdl, t = document.getElementById(`pj-txt-${c}`), msg = document.getElementById(`pj-msg-${c}`);
      if (!t) return;
      if (!t.value) { if (msg) msg.textContent = "Rien à télécharger : le brouillon est vide."; return; }
      const d = byCode[c];
      const hdr = d ? `${d.etablissement} — ${d.formation}\n\n` : "";
      dlTxt(`projet-${c}.txt`, hdr + t.value);
      if (msg) msg.textContent = "Brouillon téléchargé.";
    };
  });
  $view.querySelectorAll("button[data-pjdel]").forEach((b) => {
    b.onclick = () => {
      if (monSeq !== projetSeq || $view.dataset.rendered !== mk) return;
      const c = b.dataset.pjdel, prev = entry(c);
      if (!prev.brouillon && !prev.coches.length) return;
      if (!projetSave(c, null)) {
        setSaveErr(c, false);
        return;
      }
      const card = document.getElementById(`pj-${c}`);
      card.querySelectorAll("input[data-pj]").forEach((x) => { x.checked = false; });
      const t = card.querySelector("textarea[data-pjt]");
      t.value = "";
      t.oninput();
      const msg = document.getElementById(`pj-msg-${c}`);
      if (msg && (prev.brouillon || prev.coches.length)) {
        msg.innerHTML = `Brouillon effacé. <button type="button" data-pjundo="${esc(c)}">Annuler</button>`;
        const u = msg.querySelector("[data-pjundo]");
        if (u) u.onclick = () => {
          if (monSeq !== projetSeq || $view.dataset.rendered !== mk) return;
          const old = prev;
          const set = new Set(old.coches);
          card.querySelectorAll("input[data-pj]").forEach((x) => { x.checked = set.has(Number(x.dataset.i)); });
          t.value = old.brouillon;
          t.oninput();
          msg.textContent = "Brouillon restauré.";
        };
      }
    };
  });
  const allBtn = typeof document !== "undefined" ? document.getElementById("pj-dl-all") : null;
  if (allBtn) allBtn.onclick = () => {
    const cur = projetLoad();
    for (const c of Object.keys(byCode)) cur[c] = entry(c);
    const parts = Object.entries(cur).map(([c, e]) => {
      const d = byCode[c];
      if (!e || !e.brouillon) return "";
      return `=== ${d ? d.etablissement + " — " + d.formation : "Formation"} (n° ${c}) ===\n\n${e.brouillon}`;
    }).filter(Boolean);
    if (!parts.length) return;
    dlTxt("projets-motives-supcompass.txt", parts.join("\n\n"));
  };
}
if (typeof window !== "undefined") {
  window.addEventListener("beforeunload", (e) => {
    if (document.querySelector('[id^="pj-save-err-"]:not([hidden])') || (typeof partageOn === "function" && partageOn() && Object.keys(projetLoad()).length)) {
      e.preventDefault();
      e.returnValue = "";
    }
  });
}

// ---- lot 1 UI: the home page opens on four doors (a formation, a job, where I stand, sprint 21: I am not in terminale) ----
const HOME_EXAMPLES = ["BTS NDRC", "prépa HEC Lyon", "IUT informatique Toulouse", "infirmière Bordeaux", "kiné"];
// R1 (owner, 2026-11-11): "Explorer" is one place with three views of the same offer: the list (search), the map, the jobs
// owner, 2026-11-15: the list and the map are one view ("Formations": search bar, list and map); jobs are the other view
const EXPLORER_VIEWS = [["carte", "Formations", "map"], ["metiers", "Métiers", "job"]];
function explorerViews(cur) {
  const href = { carte: "#/carte", metiers: "#/metiers" };
  return `<nav class="views" aria-label="Explorer : choisir la vue">${EXPLORER_VIEWS.map(([k, label, ico]) =>
    `<a href="${esc(href[k])}"${k === cur ? ' aria-current="true"' : ""}>${ICONS[ico]}${label}</a>`).join("")}</nav>`;
}
// sprint Q5 (owner, 2026-11-13): the home has ONE primary action, in the hero, right under the title: no profile -> create it;
// a profile -> where I stand. Every other call on the home is a secondary button or a link (red team redteam_mobile.py MB1).
const hasStoredProfile = (raw) => !!raw && typeof raw === "object" && !Array.isArray(raw);
function homeCta() {
  const has = hasStoredProfile(store.get("profile", null));
  const [href, label, note] = has ? ["#/parcours", "Voir où je me situe", "Les formations lues pour votre profil, d'après les admis des années passées."]
    : ["#/profil", "Créer mon profil", `1 minute : votre bac, vos spécialités et votre mention. ${partageOn() ? "Il s'efface quand vous fermez l'onglet." : "Il reste dans ce navigateur."}`];
  return `<div class="hero-cta"><a class="btnlink primary" href="${href}">${label}</a><p class="small">Gratuit, indépendant, sans compte.</p><p class="small">${note} <a href="#/carte">Ou cherchez directement une formation</a></p></div>`;
}
// audit PR 6 (2026-11-24): the « Je me réoriente » door was below the first screen (841 px on a 768 px laptop, two screens on a
// phone): the hero names it in one line, a LINK (the hero keeps ONE primary action); a student already outside terminale is
// sent there by « Voir où je me situe », so the line is not repeated for them
function homeReo() {
  if (isReo(store.get("profile", null))) return "";
  return `<p class="hero-reo small">Vous n'êtes plus en terminale ? <a href="#/reorientation">Je me réoriente ou je reprends mes études</a></p>`;
}
// the profile the results are read for, said on the Explorer home (escaped by profileLine); no profile: the hero carries the call
function homeProfile() {
  const raw = store.get("profile", null);
  if (!hasStoredProfile(raw)) return "";
  const p = sansNote(vxProfile(raw));
  return `<p class="home-profile small"><span>Les résultats sont lus pour : <strong>${profileLine(p, p.serie)}</strong> · <a href="#/profil">Modifier mon profil</a></span></p><div class="home-autre">${pasVousHtml("Un profil est déjà enregistré ici.")}</div>`;
}
function viewHome(garde) {      // garde: redrawn by « Ce n'est pas vous ? »
  if (garde !== true) autreEtape = "";
  const n = voeux.get().length;
  $view.innerHTML = `<section class="hero"><h1>Trouvez votre voie après le bac</h1>
    <p>Les chiffres officiels de Parcoursup ${yearsSpan()}${recentTxt()}. Des repères pour choisir, jamais des pronostics.</p>
    <p class="small hero-plus"><strong>En plus de Parcoursup :</strong> ${fmt(metaYears().length)} ans d'historique, votre liste entière lue pour votre profil, un plan B et ce que deviennent les diplômés.</p>
    ${homeCta()}${homeReo()}</section>
  ${avantLigne() ? `<div class="info small" id="home-avant">${avantLigne()}</div>` : ""}
  <p class="cal-next small home-cal" data-cal-next hidden></p>
  ${homeProfile()}
  ${autreEtape === "fini" ? pasVousHtml() : ""}
  ${guideCard()}
  <div class="doors">
    <a class="door" href="#/carte"><span class="door-ico" aria-hidden="true">${ICONS.search}</span><strong>Je cherche une formation</strong>
      <span>Un mot-clé, une ville, une région : la liste et la carte, avec des filtres.</span></a>
    <a class="door" href="#/metiers"><span class="door-ico" aria-hidden="true">${ICONS.job}</span><strong>Je pars d'un métier</strong>
      <span>Développeur, infirmière, juriste… voyez les formations qui y mènent.</span></a>
    <a class="door" href="#/parcours"><span class="door-ico" aria-hidden="true">${ICONS.compass}</span><strong>Je veux savoir où je me situe</strong>
      <span>${isReo(store.get("profile", null)) ? "Votre situation hors terminale : voyez la part des candidats comme vous qui ont reçu une proposition." : "Votre bac, vos spécialités, votre mention : voyez où se situaient les admis des années passées."}</span></a>
    <a class="door" href="#/reorientation"><span class="door-ico" aria-hidden="true">${ICONS.reorientation}</span><strong>Je me réoriente ou je reprends mes études</strong>
      <span>Vous n'êtes plus en terminale : voyez les formations qui accueillent des candidats comme vous.</span></a>
    <a class="door door-wide" href="#/interets"><span class="door-ico" aria-hidden="true">${ICONS.idea}</span><strong>Je ne sais pas quoi faire</strong>
      <span>Partez de ce que vous aimez : des métiers, puis les diplômes qui y mènent.</span></a>
  </div>
  <p class="home-more small liens-rang"><a href="#/premiere">En seconde ou en première ? Comparez les paires possibles de vos spécialités</a> · <a href="#/calendrier">Calendrier Parcoursup</a> · <a href="#/accompagner">Parents et professeurs</a></p>
  <div class="card"><h2>Idées de recherche</h2>
    <div class="toolbar">${HOME_EXAMPLES.map((e) => `<a class="badge" href="#/s/${encodeURIComponent(e)}">${esc(e)}</a>`).join("")}</div>
    ${n ? `<p><a class="lien-seul" href="#/voeux">Vous avez ${n} formation${n > 1 ? "s" : ""} dans votre liste →</a></p>${homeProfile() ? "" : `<div class="home-autre">${pasVousHtml()}</div>`}` : ""}</div>`;
  $view.dataset.rendered = "home";
  bindPasVous(() => viewHome(true), () => { location.hash = "#/profil"; });
  calFill("home");                                                      // PR T8: the next official step, under the hero
}


// ---- lot 3 (Claude design guidelines): the same summary-first, folded-detail format on the four working pages ----
const narrow = () => typeof matchMedia === "function" && matchMedia("(max-width: 720px)").matches;
const searchPage = () => (narrow() ? 20 : 40);
// owner, 2026-11-15: the search list's cards carry three figures, the bac lines and the actions: 10 per page on a phone
const cartePage = () => (narrow() ? 10 : 40);
// zoneTiles: the zone counts of a list read as a summary (one tile per zone, the zone's own colour, never a chance)
// audit PR 8: a list holding sub-wishes of one vœu multiple counts its tiles in formations (they are not that many vœux)
// audit 7 round 2 (Yanis): a list WITH a solid safety says so too (he added one and nothing told him); a count, never a chance
const solideCountTxt = (n) => `Votre liste compte ${fmt(n)} vœu${n > 1 ? "x" : ""} de sécurité solide${n > 1 ? "s" : ""} : un repère tiré des admis des campagnes passées, pas une garantie d'admission.`;
function zoneTiles(counts, other, large, unit = "vœu", sure = null) {
  const word = (n) => (unit === "formation" ? `formation${n > 1 ? "s" : ""}` : `vœu${n > 1 ? "x" : ""}`);
  const tile = (k, n, note) => `<div class="sum-tile">${zonePillHtml(k)}
      <span class="sum-value">${fmt(n)}</span><span class="sum-note">${word(n)}${note || ""}</span></div>`;
  // audit 7 round 2 (Yanis): the tile says how many are SOLID, so « 1 de sécurité » never sits silently above « aucune solide »
  // audit 7 round 9 (Yanis): « dont 0 solide » in small grey type under a green « 1 » read as a safety: it is written strong (short: PC7 budget)
  const so = typeof sure === "number" && counts.securite ? (sure === 0 ? `, <strong class="vx-nosolid">dont 0 solide</strong>` : `, dont ${fmt(sure)} solide${sure > 1 ? "s" : ""}`) : "";
  // audit 8 (second pass, Léa): « 1 vœu, dont 1 solide et 1 « sécurité large » » read as two vœux: the large ones are said AMONG the solid ones
  // audit 8 tenth pass (Léa m1): « dont 1 solide (en « sécurité large ») » read as a second, weaker category: large is said as
  // what it is, a sécurité with even more margin
  const lg = large > 0 && counts.securite ? (so ? ` (${large === sure ? (sure > 1 ? "toutes avec" : "avec") : `${fmt(large)} avec`} encore plus de marge : « sécurité large »)` : `, dont ${fmt(large)} « sécurité large »`) : "";   // none (or not read): the information says so
  return `<div class="sum-grid">${tile("securite", counts.securite || 0, so + lg)}${counts.ouvert ? tile("ouvert", counts.ouvert) : ""}${tile("cible", counts.cible || 0)}${tile("ambitieux", counts.ambitieux || 0)}
    <div class="sum-tile"><span class="sum-label">Autres</span><span class="sum-value">${fmt(other)}</span><span class="sum-note">profil rare parmi les admis, pas ouverte${counts.hors_carte ? ", absente de la carte" : ""}${counts.nouvelle ? ", sans chiffres" : ""} ou sans adresse</span></div></div>`;
}
// profileLine: the stored profile read back in one line (the form folds under it once a profile exists)
function profileLine(p, serie) {
  if (isReo(p)) return [REO_LABEL, p.academie ? `académie ${acadDe(p.academie)}` : ""].filter(Boolean).join(" · ");
  const ser = { bg: "bac général", bt: "bac technologique", bp: "bac professionnel" }[serie];
  const men = p.mention === "rattrapage" ? "bac au rattrapage" : p.mention === "sansmention" ? "sans mention" : MENTION_SHORT[p.mention] ? `mention ${MENTION_SHORT[p.mention]}` : "";   // audit 7
  const moy = validMoyenne(p.moyenne);
  return [ser, serie === "bg" ? `${esc(speName(p.spe1))} + ${esc(speName(p.spe2))}` : p.voie_label ? esc(p.voie_label) : "", men, moy !== null ? `moyenne ${moyenneText(moy)}` : "", p.academie ? `académie ${acadDe(p.academie)}` : ""]
    .filter(Boolean).join(" · ");
}

