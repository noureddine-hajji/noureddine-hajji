// ---- sprint 21: "Je me réoriente ou je reprends mes études" (owner's choices, 2026-11-11) ----
// The group outside terminale (reorientation, return to studies, other routes) has no published access rate: the server derives
// its candidates and proposals from the published counts and scales the official rate (reorientation.py). Always an estimation,
// never a zone, never a Plan B; the list is sorted by the student's académie, then by name, never by figures.
const REO_NO_ZONE = "Pour ces candidats, le ministère ne publie ni la mention ni la série du bac : aucune zone (sécurité, cible, ambitieux) ne peut donc être lue.";
function reoWhy(b, ok) {
  if (!b) return "pas de chiffres pour cette formation";
  if (b.acces_estime != null) return b.plafonne ? `${ok} (plafonnée à 100 %)` : ok;
  if (b.candidats == null) return "effectifs publiés incohérents : pas d'estimation";
  if (b.candidats < b.min_candidats) return `moins de ${b.min_candidats} candidats hors terminale (${b.candidats}) : pas d'estimation`;
  if (b.taux_acces_ens == null) return "taux d'accès non publié : pas d'estimation";
  return "aucune proposition publiée : pas d'estimation";
}
// audit 7 (Sarah): the estimate is the official access rate ADJUSTED by this group's share of proposals, not propositions / candidats:
// said in front of the counts, so that 22 % beside « 783 pour 4 836 » (16 %) is not read as a mistake
// sprint A4: the figure and its source apart (the search card prints the figure big, its source under it); ONE wording
// audit 8 third pass (owner, D4): the published share of proposals outside terminale (published counts, both phases),
// '—' under min_candidats or with incoherent counts; the tile and reoParts read this one helper
// audit 8 sixth pass (Karim, Sophie: « Lecture de votre liste » gave no reading): ONE factual line from the PUBLISHED shares only (no
// zone, no « sécurité », no estimate): how many vœux gave a proposal to fewer than 1 candidate in 10 outside terminale
// audit 8 sixth pass (Sophie): the académie of the stored profile, whatever the situation (the search's order reads it)
function storedAcad() {
  const p = store.get("profile", null);
  return p && typeof p === "object" && !Array.isArray(p) && typeof p.academie === "string" ? p.academie || null : null;
}
// audit 8 sixth pass (Karim: « VAE », « reconversion » found nothing useful): a closed list of adult words points to the help page's
// adult block; nothing is filtered, the search runs as typed
const ADULT_WORDS = /(^|[^\p{L}])(vae|reconversion|cpf|formation continue|transitions? pro)([^\p{L}]|$)/iu;
const ADULT_NOTE = 'Pour la VAE, le compte personnel de formation ou une reconversion : les services publics qui accompagnent les adultes sont sur la page <a href="#/info/aide">Se faire aider</a>.';
function reoListLine(ok, session) {
  const pub = ok.filter((v) => reoShare(v.reorientation) !== "—");
  if (!pub.length) return "";
  const low = pub.filter((v) => v.reorientation.propositions * 10 < v.reorientation.candidats).length;
  // audit 8 ninth pass (Karim m1): « 3 formations, soit 2 vœux » then « 2 de vos vœux sur 3 »: these are FORMATIONS (a vœu multiple
  // counts several), so the sentence counts formations, as the list's own count does
  const fo = (n) => `formation${n > 1 ? "s" : ""}`;
  return `<p>${low ? `Pour ${fmt(low)} de vos ${fmt(pub.length)} ${fo(pub.length)} dont la part est publiée, moins d'un candidat hors terminale sur 10 a reçu une proposition en ${esc(session)}.`
    : `Pour ${pub.length > 1 ? `vos ${fmt(pub.length)} formations` : "votre formation"} dont la part est publiée, au moins un candidat hors terminale sur 10 a reçu une proposition en ${esc(session)}.`} Parcoursup accepte ${fmt(VOEUX_PARCOURSUP_MAX)} vœux : <a href="#/reorientation">« Je me réoriente »</a> en propose d'autres dans votre académie.</p>`;
}
// PR 17.4: a school Parcoursup refuses to whoever already has the bac (the server's `ferme`: the four écoles nationales vétérinaires):
// the official rule in place of every figure, its exception always with it. `court`: the search card, L'essentiel and the one-page list
function reoFermeHtml(b, court) {
  const f = b.ferme, ok = (x) => x && /^https:\/\//.test(String(x.url || ""));
  const a = (x, t) => `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(t)} ↗</a>`;
  const phrase = (x) => {
    if (!x || !x.texte) return "";
    const t = String(x.texte), i = x.ancre ? t.indexOf(x.ancre) : -1;
    return `<div>${ok(x) && i >= 0 ? `${esc(t.slice(0, i))}${a(x, x.ancre)}${esc(t.slice(i + x.ancre.length))}` : esc(t)}</div>`;
  };
  const s = f.source, src = [ok(s) ? `Source : ${a(s, s.texte)}, page lue le ${esc(s.lu_le)}` : "", ok(f.concours) ? a(f.concours, f.concours.texte) : ""].filter(Boolean).join(" · ");
  return `<div class="reo-ferme small"><strong>${esc(f.regle)}</strong>${court ? "" : phrase(f.autres)}${phrase(f.exception)}${court || !src ? "" : `<div class="muted">${src}</div>`}</div>`;
}
// in terminale nothing changes: the folded card keeps its published counts and its estimate
const reoTerminale = (b) => (b && b.ferme ? { ...b, ...b.en_terminale, ferme: null } : b);
function reoShare(b) {
  if (b && b.ferme) return "—";                                        // no share, no « 1 candidat sur 10 » for a school that refuses them
  const ok = b && Number.isFinite(b.candidats) && Number.isFinite(b.propositions) && b.candidats >= (b.min_candidats || 20) && b.propositions <= b.candidats;
  return ok ? pct1(Math.round(1000 * b.propositions / b.candidats) / 10) : "—";
}
// audit 8 fourth pass (owner, F: « je suis tes recommandations »): an estimate more than 1.5 times the published share (BUT CS
// Périgueux: 29,6 % published, 64,5 % estimated; 229 formations) is folded behind a question, never shown at the same size
const REO_FAR = 1.5;
function reoFar(b) {
  if (reoShare(b) === "—" || !b || !Number.isFinite(b.acces_estime)) return false;
  // audit 8 fifth pass (lot G): an estimate capped at 100 % is folded too, never shown beside a lower published share
  return b.acces_estime >= 100 || b.acces_estime > REO_FAR * (100 * b.propositions / b.candidats);
}
const REO_FAR_TXT = "Lisez d'abord le chiffre publié. Cette estimation part du taux d'accès officiel de la formation. Elle dépasse ici de beaucoup la part publiée : elle est donc peu sûre.";
function reoParts(b) {
  // audit 8, third pass (owner, 2026-12-14, D4): the published share first (proposals / candidates outside terminale, both
  // phases, counts as published), the estimate second, labelled; under min_candidats the share is not shown (too few people)
  if (b && b.ferme) return { v: "", src: reoFermeHtml(b), ferme: true };
  if (reoShare(b) === "—") return { v: "—", src: `<div class="estim">${esc(reoWhy(b, ""))}</div>` };
  const est = b.acces_estime == null ? "" : reoFar(b)
    ? `<details class="reo-far small"><summary>Une estimation bien plus haute : laquelle lire ?</summary><p>${esc(REO_FAR_TXT)} Accès estimé : ${pct1(b.acces_estime)}${b.plafonne ? " (plafonné à 100 %)" : ""}.</p></details>`
    : estimTag(`accès estimé : ${pct1(b.acces_estime)}, le taux d'accès officiel de la formation ajusté à cette part`, true);   // a capped one is folded (reoFar)
  // audit 8 ninth pass (Karim, Sophie): the like-for-like share of ALL candidates (both phases, same published counts) beside it:
  // the official rate (main phase) measures something else and made the gap for adults look larger than it is
  const tous = b.taux_proposition_tous != null ? `<div class="small reo-tous">à comparer : ${pct1(b.taux_proposition_tous)} de l'ensemble des candidats ont reçu une proposition (deux phases, publié)</div>` : "";
  // audit 8 tenth pass (Sophie M1): five percentages per row; the published share stays open, the like-for-like share of all
  // candidates and the estimate go under ONE fold on every row, whatever the gap (a far estimate keeps its own question inside)
  const cmp = tous || est ? `<details class="reo-cmp small"><summary>Pour comparer avec tous les candidats</summary>${tous}${est}</details>` : "";
  return { v: reoShare(b), src: `<div class="small reo-pub">publié : ${fmt(b.propositions)} proposition${b.propositions > 1 ? "s" : ""} pour ${fmt(b.candidats)} candidat${b.candidats > 1 ? "s" : ""} hors terminale, deux phases${b.propositions === 0 ? " : rare cette année-là, pas forcément fermé" : ""}</div>${cmp}`, publie: true };
}
function reoCell(b) { const p = reoParts(b); return `${p.v}${p.src}`; }
// audit PR 6 (2026-11-24): an adult who goes back to studies: the public services that help (aide.ADULTES through META.reprise,
// the same list as the help page), folded so the list of formations stays near the top; official links only, every string escaped
function reoAdultesCard() {
  const R = typeof META !== "undefined" && META && META.reprise;
  if (!R || !Array.isArray(R.services) || !R.services.length) return "";
  const svc = (s) => `<li class="reo-svc"><strong>${esc(s.titre)}</strong><div class="small">${esc(s.pour)} ${esc(s.comment)}</div>
    <div class="small liens-rang">${(s.liens || []).filter((x) => /^https:\/\//.test(String(x.url || ""))).map((x) => `<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.texte)} ↗</a>`).join(" · ")}</div></li>`;
  return `<details class="card reo-adultes"><summary><h2>Se faire accompagner pour reprendre des études</h2></summary>
    <p class="small">${esc(R.intro)}</p><ul class="reo-svcs">${R.services.map(svc).join("")}</ul>
    <p class="muted small">Pages officielles lues le ${esc(R.verifie)}. <a href="#/info/aide">Tous les services qui aident à choisir</a></p></details>`;
}
// the formation page's folded card: the published counts, the estimate and its method (review: never a figure without them)
// lot 1, PR 12: an IFSI page tells a working professional the official route (formation professionnelle continue, outside
// Parcoursup): the official page's own sentence, quoted (aides.r_ifsi_fpc), its link (.gouv.fr only); never a condition of ours
// audit 8 eighth pass (Karim): staying paid during the course is the working adult's question; the help page's PTP block answers
// it in its own words (aide.py ADULTES « ptp »: salaried, conditions on the official site): one line leads there
const IFSI_PTP = "Salarié : le projet de transition professionnelle permet de suivre une formation certifiante en restant rémunéré, sous conditions. Il est présenté dans";
// rule 8 (owner, 2026-12-19): the three years of contributions, quoted from Parcoursup's FAQ (no IFSI fiche writes them), with
// its link; the site never writes the condition in its own words, and shows nothing until the FAQ's sentence is read
function ifsi3ansQuote(a) {
  const y = a && a.ifsi_3ans;
  if (!y || typeof y.texte !== "string" || !y.texte || !/^https:\/\/www\.parcoursup\.gouv\.fr\/faq\//.test(y.source || "")) return "";
  return `<blockquote class="small ifsi-3ans">« ${esc(y.texte)} »</blockquote>
    <p class="small"><a href="${esc(y.source)}" target="_blank" rel="noopener">Lire la question dans la FAQ officielle de Parcoursup ↗</a></p>`;
}
// audit 10, PR 11 (pédagogie M3): the self-positioning test is COMPULSORY to confirm an IFSI vœu, and the vœux are limited by type:
// two official sentences, quoted with their pages; nothing while they are not read
const pcsLien = (u) => /^https:\/\/www\.parcoursup\.gouv\.fr\//.test(u || "");
function ifsiRegles(t, m) {
  const q = (x) => `« ${esc(x.texte)} » <a href="${esc(x.source)}" target="_blank" rel="noopener">Page officielle ↗</a>`;
  return [t, m].filter((x) => x && typeof x.texte === "string" && x.texte && pcsLien(x.source)).map(q);
}
function ifsiTestCard(a) {
  const L = ifsiRegles(a && a.ifsi_test, a && a.ifsi_max);
  return L.length ? `<div class="card" id="ifsi-test"><h2>Un vœu en IFSI : ce que Parcoursup demande</h2>${L.map((x) => `<p class="small">${x}</p>`).join("")}</div>` : "";
}
function ifsiFpcCard(a) {
  const x = a && a.ifsi_fpc;
  if (!x || !/^https:\/\/www\.parcoursup\.gouv\.fr\//.test(x.source || "")) return "";
  const trois = ifsi3ansQuote(a);
  // audit 8 (Karim, 8 years in retail): the official sentence names professionals in general: the heading never narrows it to care
  return `<div class="card" id="ifsi-fpc"><h2>Vous travaillez déjà ? Une voie d'entrée hors Parcoursup</h2>
    ${typeof x.reprise === "string" && x.reprise ? `<blockquote class="small ifsi-reprise">« ${esc(x.reprise)} »</blockquote>` : ""}
    <blockquote class="small">« ${esc(x.texte)} »</blockquote>
    <p class="small liens-rang"><a href="${esc(x.source)}" target="_blank" rel="noopener">Lire la page officielle de Parcoursup ↗</a> · <a href="#/info/aide">Se faire aider</a></p>
    ${trois}
    <p class="small">${esc(IFSI_PTP)} <a href="#/info/aide">« Se faire aider »</a>.</p>
    <p class="muted small">${typeof x.reprise === "string" && x.reprise || trois ? "Phrases recopiées" : "Phrase recopiée"} ${trois ? "des pages officielles, qui font foi" : "de la page officielle, qui fait foi"}. Les dates et les épreuves sont données par chaque institut.</p></div>`;
}
// audit 8 lot B (owner, 2026-12-14: Karim and Sophie): outside terminale, the formation page says that experience and continuing
// education are other routes, in the help page's own words (aide.py ADULTES « vae » and « cpf », red team AB4), and leads to its
// adults' block; never a claim that THIS diploma is open to VAE (the official page says which certifications are)
const REO_VAE = "Votre expérience peut être reconnue par un diplôme ou par un titre professionnel.";
const REO_CPF = "Il sert à suivre une formation tout au long de la vie active, y compris en période de chômage.";
function reoVaeCard() {
  return `<div class="card" id="reo-vae"><h2>Vous avez déjà une expérience ? D'autres voies que Parcoursup</h2>
    <p class="small"><strong>La validation des acquis de l'expérience (VAE)</strong> : « ${esc(REO_VAE)} »</p>
    <p class="small"><strong>Le compte personnel de formation (CPF)</strong> : « ${esc(REO_CPF)} »</p>
    <p class="small"><a href="#/info/aide">Se faire aider : le bloc pour les adultes</a>, avec les pages officielles de Service Public.</p></div>`;
}
function reoCard(b) {
  if (!b) return "";
  if (b.ferme && !isReo(store.get("profile", null))) b = reoTerminale(b);
  if (b.ferme) return `<div class="card" id="reo-card"><h2>Candidats qui ne sont plus en terminale</h2>${reoFermeHtml(b)}</div>`;
  // audit 7 round 6 (Sarah): L'essentiel's tile opens THIS card (data-goto-card), the open days' cards come first in the tab
  return `<div class="card" id="reo-card"><h2>Candidats qui ne sont plus en terminale · ${esc(b.session)}</h2>
    <p class="small">Réorientation, reprise d'études ou autre parcours : le ministère les compte ensemble, comme « autres candidats ».</p>
    <div class="pr-lead"><span class="sum-label">Propositions reçues hors terminale</span><div class="pr-lead-v">${reoCell(b)}</div></div>
    <p class="muted small">${b.candidats != null ? `Calculé à partir des effectifs publiés : ${fmt(b.propositions)} propositions pour ${fmt(b.candidats)} candidats hors terminale (${pct1(b.taux_proposition)} d'entre eux ont reçu une proposition)${b.taux_proposition_tous != null ? `, contre ${pct1(b.taux_proposition_tous)} pour l'ensemble des candidats` : ""}.` : "Effectifs publiés incohérents : pas de lecture pour cette campagne."}</p>
    <p class="muted small">${REO_METHOD} ${REO_NO_ZONE}</p></div>`;
}
const reoAutres = (b) => (b && b.part_admis_autres != null ? `${pct1(b.part_admis_autres)}<div class="estim">${fmt(b.admis_autres)} sur ${fmt(b.admis)} admis</div>` : "—");
// audit PR 6 (2026-11-24): short sentences (<= 30 words; the formula was one 32-word sentence)
// audit 8 seventh pass (Karim): which of the three figures to read first is said first; « deux phases » is glossed once
const REO_METHOD = "Hors terminale, lisez d'abord la part publiée : « Propositions reçues hors terminale ». L'estimation et le taux d'accès officiel servent seulement à comparer. Propositions reçues hors terminale : la part des candidats hors terminale qui ont reçu une proposition, comptée sur les effectifs publiés des deux phases (la phase principale et la phase complémentaire). En dessous, l'accès estimé : le taux d'accès officiel, ajusté par ces propositions. On le multiplie par la part des candidats hors terminale qui ont reçu une proposition, puis on le divise par la même part pour tous les candidats. Le résultat est plafonné à 100 %. C'est une estimation faite avec les chiffres publiés des deux phases : pas un taux officiel ni une chance d'admission.";
function reoSort(rows, home) {
  const by = (x) => `${x.etablissement || ""} ${x.formation || ""}`;
  return rows.slice().sort((a, b) => (home ? (b.academie === home) - (a.academie === home) : 0)
    || by(a).localeCompare(by(b), "fr", { sensitivity: "base" }) || String(a.cod_aff_form).localeCompare(String(b.cod_aff_form)));
}
// audit 8 lot B (owner, 2026-12-14: Karim looked for apprenticeship on « Je me réoriente »): the formation's apprenticeship offer and
// its own button (the search card's carteAppTool), always shown here: an adult reading this page is the one who asked
// audit 8 tenth pass (Karim M2): the apprenticeship offers attached to no formation (CFA, schools: no figure, so no row here) are
// counted per académie by the server (app_seules); one line says how many and links to the search with the type, the mention,
// apprenticeship and the académie ticked (a shared-search address: nothing sent to a server)
function reoAppSeules(d, D, mention, home) {
  const by = d && d.app_seules && typeof d.app_seules === "object" ? d.app_seules : {};
  const n = home ? by[home] || 0 : Object.values(by).reduce((a, x) => a + (Number.isFinite(x) ? x : 0), 0);
  if (!n) return "";
  const qs = new URLSearchParams();
  qs.append("d", D.label);
  if (mention) qs.append("m", `${D.label}::${mention}`);
  qs.set("f_app", "oui");
  if (home) qs.set("f_acad", home);
  return `<p class="small reo-app-seules">${fmt(n)} autre${n > 1 ? "s" : ""} offre${n > 1 ? "s" : ""} en apprentissage de ce diplôme ${home ? `dans l'académie ${acadDe(home)}` : "en France"}, sans chiffres d'admission, ne ${n > 1 ? "sont" : "est"} pas dans cette liste : <a href="#/recherche/${encodeURIComponent(qs.toString())}">les voir dans la recherche</a>.</p>`;
}
function reoAppTool(f) {
  const o = (Array.isArray(f.app) ? f.app : []).filter((x) => /^\d{1,9}$/.test(x.cod_aff_form || ""));
  if (!o.length) return "";
  return `<div class="capp-tool small"><span class="muted">Aussi en apprentissage${o.length > 1 ? ` (${fmt(o.length)} offres, voir la fiche)` : ` : ${esc(o[0].etablissement || "")}`}</span> ${appVoeuButton(o[0].cod_aff_form, appNom({ ...o[0], formation: f.formation }))}</div>`;
}
async function viewReorientation(dArg, mArg) {
  viewReorientation.attente = null;                                      // the two boxes ticked while the next list is on its way
  const first = `reorientation-load:${location.hash}`;                 // set before any await (review: a late answer for a
  $view.dataset.rendered = first;                                        // page left meanwhile must never draw)
  const [FAC, V] = await Promise.all([api("/api/carte"), JV ? Promise.resolve(JV) : api("/api/journey/vocab")]);
  if ($view.dataset.rendered !== first) return;
  JV = V;
  const known = (lab) => FAC.diplomes.find((x) => x.label === lab);
  // audit 4 (Sarah): the type and mention chosen last time come back on the plain page (this browser only, checked again)
  const saved = dArg ? null : store.get("reoSel", null);
  const dWant = dArg || (saved && typeof saved.d === "string" ? saved.d : undefined);
  const mWant = dArg ? mArg : (saved && typeof saved.m === "string" ? saved.m : undefined);
  const D = known(dWant) || known("Licence") || FAC.diplomes[0];
  const mention = D.mentions.some((m) => m.label === mWant) ? mWant : "";
  store.set("reoSel", { d: D.label, m: mention });
  const qs = new URLSearchParams({ diplome: D.label });
  if (mention) qs.set("mention", mention);
  const marker = `reorientation:${qs}`;
  $view.dataset.rendered = marker;
  const d = await api(`/api/reorientation?${qs}`);
  if ($view.dataset.rendered !== marker) return;                       // the user navigated meanwhile
  const goTo = (sel, lab, m) => listeVers(sel, `#/reorientation/${encodeURIComponent(lab)}${m ? `/${encodeURIComponent(m)}` : ""}`);
  const acads = [...new Set(d.formations.map((f) => f.academie).filter(Boolean))].sort((a, b) => a.localeCompare(b, "fr"));
  // audit 8 (Sophie): paid private formations are hidden by default, as on the search page, and said with a button to show them
  const { ici = false, autres = false } = viewReorientation.attente || {};
  let shown = searchPage(), onlyHome = ici, onlyAutres = autres, withPaid = false;
  const isPaid = (f) => f.paid === true || f.payant === true;
  // audit 12: a word typed in « Votre académie » is ONE choice (« Paris » became Reims, saved: a new list at each letter started the search again).
  // The three lists stay as they are, everything around them is drawn again.
  const autour = (html) => {
    const neuf = document.createElement("div");
    neuf.innerHTML = html;
    const change = (de, vers) => {
      const garde = de.querySelector(":scope > .carte-pick"), avec = vers.querySelector(":scope > .carte-pick");
      if (!garde || !avec) return de.replaceWith(vers);
      [...de.children].forEach((x) => { if (x !== garde) x.remove(); });
      let avant = true;
      [...vers.children].forEach((x) => { if (x === avec) avant = false; else if (avant) garde.before(x); else de.append(x); });
    };
    const vieux = [...$view.children], suite = [...neuf.children];
    if (vieux.length !== suite.length) { $view.innerHTML = html; return; }
    vieux.forEach((x, k) => change(x, suite[k]));
  };
  const draw = (listes) => {
    // another type or discipline is on its way: a redraw here threw its answer away, the lists saying one thing and the results another
    // (a box ticked meanwhile goes with the student to the list that comes; the vœu buttons say what was done)
    if ($view.dataset.rendered !== marker) {
      $view.querySelectorAll("[data-voeu]").forEach((el) => { el.outerHTML = voeuButton(el.dataset.voeu); });
      return bindVoeuButton(draw);
    }
    const raw = store.get("profile", null);
    const prof = raw && typeof raw === "object" && !Array.isArray(raw) ? vxProfile(raw) : null;
    const mine = isReo(prof);
    const acad = prof && prof.academie ? prof.academie : store.get("reoAcademie", "");   // no profile: kept apart (review)
    const home = typeof acad === "string" && JV.academies.includes(acad) ? acad : "";
    const kept = d.formations.filter((f) => (!onlyHome || !home || f.academie === home) && (!onlyAutres || (f.reorientation && f.reorientation.autres_majoritaires)));
    const nPaid = withPaid ? 0 : kept.filter(isPaid).length;
    const rows = reoSort(kept.filter((f) => withPaid || !isPaid(f)), home);
    const nEst = d.formations.filter((f) => f.reorientation && f.reorientation.acces_estime != null).length;
    const nAut = d.formations.filter((f) => f.reorientation && f.reorientation.autres_majoritaires).length;
    const row = (f) => { const b = f.reorientation; return `<tr><td data-label="Formation"><a href="#/f/${esc(f.cod_aff_form)}">${esc(f.etablissement)}</a><div class="muted small">${titreHtml(f.formation)} · ${esc(f.ville)}${f.academie ? ` (${esc(acadLabel(f.academie))})` : ""}${paidBadge(f, " · ")}</div>${reoAppTool(f)}${b ? autresBadge(b) : ""}</td>
      <td class="num" data-label="Propositions reçues hors terminale">${reoCell(b)}</td>
      <td class="num" data-label="${TOUS_HEAD}">${tauxTousCell(b && b.taux_acces_ens, d.session, f.taux_suivant)}</td>
      <td class="num" data-label="Admis hors nouveaux bacheliers">${reoAutres(b)}</td>
      <td class="acts" data-label="Mes vœux">${voeuButton(f.cod_aff_form)}</td></tr>`; };
    const page = `<div class="card"><h1>Je me réoriente ou je reprends mes études</h1>
      <p>Vous n'êtes plus en terminale : réorientation, reprise d'études, ou un autre parcours. Le ministère compte ces candidats ensemble et ne publie pas de taux d'accès pour eux. Cette page calcule une estimation pour chaque formation, avec les chiffres publiés.</p>
      <p class="small">${REO_NO_ZONE} Les chiffres ci-dessous sont des parts de candidats des campagnes passées, pas des chances d'admission.</p>
      <div class="toolbar">${mine ? `<span class="badge exact" id="reo-etat">Votre situation : ${REO_LABEL}</span><button type="button" id="reo-back" class="small">Je suis en terminale</button>`
        : `<button type="button" id="reo-me">C'est ma situation</button><span class="muted small">« Où je me situe », la fiche des formations et « Mes vœux » afficheront alors l'accès estimé hors terminale, sans zone.</span>`}</div></div>
    ${reoAdultesCard()}
    <div class="card"><div class="carte-pick"><label class="small">Type de diplôme <select id="rdip">${FAC.diplomes.map((x) => `<option value="${esc(x.label)}" ${x.label === D.label ? "selected" : ""}>${esc(x.label)}</option>`).join("")}</select></label>
      <label class="small">Discipline (mention du diplôme) <select id="rmen"><option value="">Toutes les disciplines</option>${D.mentions.map((m) => `<option value="${esc(m.label)}" ${m.label === mention ? "selected" : ""}>${esc(m.label)}</option>`).join("")}</select></label>
      <label class="small">Votre académie <select id="racad"><option value="">—</option>${JV.academies.map((a) => `<option value="${esc(a)}" ${a === home ? "selected" : ""}>${esc(acadLabel(a))}</option>`).join("")}</select></label></div>
      <div class="toolbar">${home ? `<label class="small"><input type="checkbox" id="rhome" ${onlyHome ? "checked" : ""}> Seulement l'académie ${acadDe(home)}</label>` : ""}
        <label class="small"><input type="checkbox" id="raut" ${onlyAutres ? "checked" : ""}> Seulement les formations où les admis hors nouveaux bacheliers sont majoritaires</label></div>
      <p class="small">${fmt(d.formations.length)} formation${d.formations.length > 1 ? "s" : ""} en ${esc(d.session)}${rows.length !== d.formations.length ? ` (${fmt(rows.length)} avec vos filtres)` : ""} · ${fmt(nEst)} avec un accès estimé hors terminale · ${fmt(nAut)} où les admis hors nouveaux bacheliers sont majoritaires. Ordre : ${home ? `l'académie ${acadDe(home)} d'abord, puis ` : ""}le nom de l'établissement, jamais les chiffres.</p></div>
    <div class="card"><h2 id="rliste">Formations ${esc(D.label)}${mention ? ` · ${esc(mention)}` : ""}</h2>
      ${rows.length ? `<div class="scroll"><table class="stack"><tr class="stack-head"><th>Formation</th><th class="num">Propositions reçues hors terminale ${d.session}</th><th class="num">${TOUS_HEAD}</th><th class="num">Admis hors nouveaux bacheliers</th><th><span class="sr-only">Actions</span></th></tr>
      ${rows.slice(0, shown).map(row).join("")}</table></div>` : `<p class="muted">Aucune formation pour ces filtres.</p>`}
      ${nPaid ? `<p class="small">${fmt(nPaid)} formation${nPaid > 1 ? "s" : ""} d'établissements privés payants masquée${nPaid > 1 ? "s" : ""} — <button type="button" class="linkish" id="rpaid">les afficher</button></p>` : ""}
      ${rows.length > shown ? `<p><button type="button" id="rmore">Afficher ${fmt(Math.min(searchPage(), rows.length - shown))} de plus (${fmt(shown)} sur ${fmt(rows.length)})</button></p>` : ""}
      ${reoAppSeules(d, D, mention, home)}
      ${tousNote(rows)}<p class="muted small">${REO_METHOD} Pas d'estimation sous ${d.min_candidats} candidats hors terminale.</p>
      <p class="muted small">Admis hors nouveaux bacheliers : les admis qui n'ont pas passé le bac l'année de leur admission. Le ministère publie leur nombre, sans détail.</p></div>
    ${nextSteps("reorientation")}${feedbackBox("reorientation")}`;
    const pli = $view.querySelector(".reo-adultes[open]");              // the fold the student opened stays open: closed, it pulled the page up
    if (listes === "gardees" && $view.querySelector(".carte-pick")) autour(page); else $view.innerHTML = page;
    if (pli) $view.querySelector(".reo-adultes")?.setAttribute("open", "");
    $view.dataset.rendered = marker;
    document.getElementById("rdip").onchange = (e) => goTo(e.target, e.target.value, "");
    document.getElementById("rmen").onchange = (e) => goTo(e.target, D.label, e.target.value);
    document.getElementById("racad").onchange = (e) => {
      const p0 = store.get("profile", null);
      if (p0 && typeof p0 === "object" && !Array.isArray(p0)) store.set("profile", { ...p0, academie: e.target.value });
      else store.set("reoAcademie", e.target.value);                 // never a profile without a bac or a status
      gardeFocus(draw("gardees"), ["#racad"]);
    };
    const attend = () => { viewReorientation.attente = $view.dataset.rendered === marker ? null : { ici: onlyHome, autres: onlyAutres }; };
    const h = document.getElementById("rhome");
    if (h) h.onchange = () => { onlyHome = h.checked; shown = searchPage(); attend(); gardeFocus(draw(), ["#rhome", "#racad"]); };
    document.getElementById("raut").onchange = (e) => { onlyAutres = e.target.checked; shown = searchPage(); attend(); gardeFocus(draw(), ["#raut"]); };
    const showPaid = document.getElementById("rpaid");
    if (showPaid) showPaid.onclick = () => {                                 // the rows are mixed in: the one that stands where the button was
      const y = showPaid.getBoundingClientRect().top, la = () => { const l = [...$view.querySelectorAll("table.stack tr")]; return l.find((x) => x.getBoundingClientRect().bottom > y) || l.pop(); };
      withPaid = true; gardeFocus(draw(), [la, "#rliste"]);
    };
    const more = document.getElementById("rmore");
    if (more) more.onclick = () => { const n = shown; shown += searchPage(); gardeFocus(draw(), [`table.stack tr:nth-child(${n + 2})`, "#rliste"]); };   // the first row added (the heads are row 1), not its link: a second Enter opened it
    const setStatut = (st) => {
      const raw0 = store.get("profile", null);
      const p0 = raw0 && typeof raw0 === "object" && !Array.isArray(raw0) ? raw0 : null;
      const a0 = store.get("reoAcademie", "");
      if (st === "reorientation") store.set("profile", { ...(p0 || (typeof a0 === "string" && a0 ? { academie: a0 } : {})), statut: st });
      else if (p0 && p0.serie) store.set("profile", { ...p0, statut: st });   // the bac fields the student had entered
      else store.set("profile", null);                                  // none: "Mon parcours" asks for them, never invents them
    };
    const me = document.getElementById("reo-me");
    if (me) me.onclick = () => { setStatut("reorientation"); gardeFocus(draw(), ["#reo-etat", "h1"]); };
    const back = document.getElementById("reo-back");
    if (back) back.onclick = () => {
      setStatut("terminale");
      const liste = document.getElementById("racad");
      if (liste) liste.disabled = true;                                 // the next page is read with the académie of this moment
      // opened from "Mon parcours" the address is already #/parcours: no hashchange, so draw it here (Codex, PR #51)
      if (location.hash === "#/parcours") gardeFocus(viewParcours().catch((e) => { if ($view.dataset.rendered === "parcours:loading") showError(e, "parcours"); }), ["h1"]); else location.hash = "#/parcours";
    };
    bindVoeuButton(draw);
  };
  draw();
}
// Mes vœux outside terminale: the estimated access of each vœu, no zone tiles, no alert, no Plan B, no "Compléter ma liste"
async function viewVoeuxReo(ids, prof, overTen = "") {
  const head = `<div class="card"><h1>Mes vœux</h1>${overTen}
    <p class="small no-print">Lue pour votre situation : ${REO_LABEL}${prof.academie ? `, académie ${acadDe(prof.academie)}` : ""}. <a href="#/profil">Modifier dans « Mon profil »</a></p><p class="small no-print"><a class="lien-seul" href="#/une-page">Ma liste en une page, à montrer à la personne qui vous accompagne</a></p><p class="print-only small">Liste lue sur SupCompass le ${esc(frDate(localIso()))}. Chiffres officiels Parcoursup ${yearsSpan()} : des parts d'admis, pas des chances d'admission.</p>${voeuxPartage()}</div>`;
  const howto = `<p class="muted small">Ajoutez des formations depuis leur fiche ou depuis « Je me réoriente » (${VOEUX_PARCOURSUP_MAX} vœux au maximum sur Parcoursup, hors sous-vœux ; jusqu'à ${voeux.MAX} formations suivies ici).</p>`;
  if (!ids.length) {
    $view.innerHTML = `${head}<div class="card"><p class="muted">Votre liste est vide.</p>${howto}<p class="cal-next small no-print" data-cal-next hidden></p></div>${APP_SECTION}${transferCard()}`;
    $view.dataset.rendered = "voeux:0";
    loadAppVoeux("voeux:0");
    calFill("voeux:0");                                                 // PR T8: the next official step
    bindTransfer();                                                     // Codex (PR 18): an apprenticeship-only list travels too
    return;
  }
  const qs = new URLSearchParams({ ids: ids.join(",") });
  const marker = `voeux:reo:${qs}`;
  $view.dataset.rendered = marker;
  $view.innerHTML = `${head}<div class="card"><p class="muted small">Lecture de votre liste…</p></div>`;
  recoLoad().then(recoFill);                                         // the robustesse card, never awaited (audit 11, PR 10)
  let d;
  try { d = await api(`/api/reorientation/voeux?${qs}`); } catch (e) {
    if ($view.dataset.rendered === marker) $view.innerHTML = `${head}${errBox(e)}`;
    return;
  }
  if ($view.dataset.rendered !== marker) return;
  const ok = d.voeux.filter((v) => v.status === "ok"), nEst = ok.filter((v) => v.reorientation && v.reorientation.acces_estime != null).length, noms = vxNoms(d.voeux.filter(vxConnue));
  const rows = d.voeux.map((v) => {
    const name = !vxConnue(v) ? `<span class="muted">Formation ${esc(v.cod_aff_form)} absente de la campagne ${esc(d.session)}</span>`
      : `<a href="#/f/${esc(v.cod_aff_form)}">${esc(noms[v.cod_aff_form] || v.etablissement)}</a><div class="muted small">${filiTxt(v)}${titreHtml(v.formation)} · ${esc(v.ville)}${v.academie ? ` (${esc(acadLabel(v.academie))})` : ""}${paidBadge(v, " · ")}</div>${v.reorientation ? autresBadge(v.reorientation) : ""}${v.status === "nouvelle" ? `<div class="small muted">${esc(arriveeTxt(v, lastYear()))}</div>` : ""}${listeAbsenceHtml(v)}`;
    const b = v.status === "ok" ? v.reorientation : null;
    return `<tr><td data-label="Formation">${name}${vmRowTag(v, d.voeux)}</td>
      <td class="num" data-label="Propositions reçues hors terminale">${v.status === "ok" ? reoCell(b) : "—"}</td>
      <td class="num" data-label="${TOUS_HEAD}">${tauxTousCell(b && b.taux_acces_ens, d.session, v.taux_suivant)}</td>
      <td class="num" data-label="Admis hors nouveaux bacheliers">${reoAutres(b)}</td>
      <td class="acts" data-label="Mes vœux"><button type="button" class="small" data-vxdel="${esc(v.cod_aff_form)}" ${nomDe(v, "Retirer")}>Retirer</button></td></tr>`;
  }).join("");
  $view.innerHTML = `${head}
  <section class="card summary" aria-label="Lecture de votre liste"><h2>Lecture de votre liste</h2>
    <p>${vxCompteTxt(d.voeux.length, vxCompte(d.voeux))} · ${fmt(nEst)} formation${nEst > 1 ? "s" : ""} avec un accès estimé hors terminale.</p>
    ${reoListLine(ok, d.session)}${lpsListe(d.voeux) ? `<p class="small">${lpsListe(d.voeux)}</p>` : ""}
    <p class="small">${REO_NO_ZONE} Les repères de zones, le plan B et « Compléter ma liste » reposent sur ces zones : ils ne sont pas proposés. Vos vœux ne se combinent pas en une chance d'admission.</p></section>
  <div class="card"><h2 id="vx-h">${vxTitre(d.voeux)}</h2>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Formation</th><th class="num">Propositions reçues hors terminale ${esc(d.session)}</th><th class="num">${TOUS_HEAD}</th><th class="num">Admis hors nouveaux bacheliers</th><th><span class="sr-only">Actions</span></th></tr>
    ${rows}</table></div>
    ${tousNote(d.voeux)}<p class="muted small">${REO_METHOD} Pas d'estimation sous ${d.min_candidats} candidats hors terminale.</p>
    <p class="muted small">Votre liste reste dans ce navigateur. Pour la lire, la page envoie seulement les codes des formations ; rien n'en est enregistré sur le serveur.</p>${howto}</div>${APP_SECTION}<section class="card" id="vx-verifier"><p class="muted small">Vérification de votre liste…</p></section><section class="card" id="vx-jpo"><p class="muted small">Portes ouvertes de votre liste…</p></section>${juryListeCard(d.voeux)}${robVoeuxCard(d.voeux)}${shareCard(ids, !!store.get("profile", null))}${transferCard()}${nextSteps("voeux")}${feedbackBox("voeux")}`;
  vxLimitesFill(d.voeux);
  loadVerifier(ids, marker, { noms, securite: null });
  loadJpoListe(ids, marker);
  loadAppVoeux(marker);                                                 // PR 18: the separate apprenticeship list
  $view.querySelectorAll("[data-vxdel]").forEach((el) => { el.onclick = () => { tientPlace(window.scrollY); voeuAction(el.dataset.vxdel, viewVoeux, ["#vx-h", "h1"]); }; });
  bindShare(ids, store.get("profile", null) ? prof : null);             // sprint 22: never a default profile (review)
  bindTransfer();                                                       // PR 17: the same person, on another device
}

