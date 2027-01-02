const CHIFFRES_PAGES = [
  { href: "#/comprendre", title: "Comprendre l'appel", text: "Jusqu'où chaque liste a été appelée, et quand les propositions arrivent, par type de formation." },
  { href: "#/selectivite", title: "Vraie sélectivité", text: "Le taux d'accès officiel à côté des mentions des admis : deux façons de lire une même formation." },
  { href: "#/observatoire", title: "Observatoire", text: "Les vœux par place, les taux d'accès et le profil des admis, par type de formation et par académie." },
  { href: "#/specialites", title: "Spécialités", text: "Où vont les admis de chaque paire de spécialités, et quelles paires on trouve dans chaque filière." },
  { href: "#/qualite", title: "Qualité des données", text: "Les sources et leurs dates, ce qui manque dans les fichiers publics, et comment SupCompass les vérifie." },
];
function viewChiffres() {
  $view.innerHTML = `<div class="card"><h1>Comprendre les chiffres</h1>
    <p>Ces pages lisent les chiffres publics de Parcoursup pour toute la France, campagnes ${yearsSpan()}. Elles aident à comprendre comment marche l'admission. Aucune ne donne de chances d'admission.</p></div>
  <section class="card"><h2>Les pages</h2><ul class="chiffres-list">${CHIFFRES_PAGES.map((x) =>
    `<li><a href="${esc(x.href)}">${esc(x.title)}</a><div class="muted small">${esc(x.text)}</div></li>`).join("")}</ul>
    <p class="small">Pourquoi un chiffre de SupCompass peut différer de la fiche Parcoursup : <a href="#/info/nos-chiffres">Nos chiffres et ceux de Parcoursup</a>.</p></section>
  ${nextSteps("chiffres")}`;
  $view.dataset.rendered = "chiffres";
}
// the page for the adults who help a student (parents, professeur principal): what the figures mean and what they do not say
function viewAccompagner() {
  $view.innerHTML = `<div class="card"><h1>Accompagner un élève</h1>
    <p>Cette page s'adresse aux parents, aux professeurs principaux et à tout adulte qui aide un élève à préparer ses vœux Parcoursup. Elle explique ce que montre SupCompass, et surtout ce qu'il ne montre pas.</p>
    <div class="toolbar no-print"><button type="button" id="acc-print">Imprimer cette page</button></div></div>
  <section class="card"><h2>Quel site pour quoi faire ?</h2><ul>
    <li><strong>Trouver des idées :</strong> <a href="https://app.avenirs.onisep.fr/" target="_blank" rel="noopener">MonProjetSup, sur la plateforme publique Avenir(s) de l'Onisep ↗</a>. L'élève part de ses goûts et découvre des formations.</li>
    <li><strong>Partir d'un métier ou d'un diplôme :</strong> <a href="#/metiers-apres">Quels métiers après chaque parcours ?</a>, sur SupCompass. La page montre où mène chaque parcours et quels parcours mènent à un métier.</li>
    <li><strong>Relire sa liste :</strong> SupCompass. Il montre plusieurs années de chiffres, lit la liste entière pour le profil de l'élève et propose un plan B.</li>
    <li><strong>Candidater :</strong> <a href="https://www.parcoursup.gouv.fr/" target="_blank" rel="noopener">Parcoursup ↗</a>. Sa fiche fait foi, et tous les vœux se font là.</li></ul></section>
  <section class="card"><h2>Ce que montre SupCompass</h2><ul>
    <li>Les chiffres officiels des campagnes Parcoursup ${yearsA()}, publiés par le ministère (SIES), formation par formation : candidats, propositions, admis, taux d'accès${recentTxt()}.</li>
    <li>Pour un profil (bac, spécialités, mention), une <strong>zone</strong> : sécurité, cible ou ambitieux. Elle dit où se situaient les admis des années passées par rapport à ce profil. <strong>Ce n'est jamais une chance d'admission</strong> : le jury lit tout le dossier, et chaque année est différente.</li>
    <li>Quand il existe, le rapport public du jury de la formation : ce que les jurys ont regardé, et les résultats publiés par type de bac.</li>
    <li>Des repères après la formation (réussite, poursuite d'études, insertion, métiers), toujours avec leur source.</li></ul></section>
  <section class="card"><h2>Ce que SupCompass ne fait pas</h2><ul>
    <li>Il ne dit jamais si un élève sera admis, et ne classe pas les formations.</li>
    <li>Il ne connaît ni le dossier ni le rang de l'élève. Le profil demande le bac, la mention visée et, si l'élève le veut, la moyenne, l'académie, la ville et le lycée. La moyenne, la ville et le lycée restent dans le navigateur ; le bac, les spécialités (ou la série technologique, la spécialité de bac pro), la mention et l'académie sont envoyés sans identifiant pour lire les formations (<a href="#/info/confidentialite">confidentialité</a>).</li>
    <li>Il ne remplace ni le professeur principal, ni le psychologue de l'Éducation nationale, ni la fiche de la formation sur Parcoursup, qui fait foi.</li>
    <li>Il ne crée pas de compte : la liste de vœux reste dans le navigateur de l'élève.</li></ul></section>
  <section class="card"><h2>Avec une classe</h2>
    <p>Pour une séance de 45 minutes en salle informatique ou avec les téléphones des élèves, suivez le <a href="#/kit">kit pour une séance en classe</a> : le déroulé minute par minute et une fiche à imprimer pour les élèves.</p></section>
  <section class="card"><h2>Et le simulateur de Parcoursup ?</h2><p>${esc(KIT_SIMULATEUR)}</p></section>
  <section class="card"><h2>Regarder la liste de l'élève avec lui</h2>
    <ol><li>Dans « Mes vœux », l'élève touche « Copier le lien » et vous l'envoie. Le lien contient les numéros des formations ; son profil seulement s'il coche la case.</li>
    <li>En ouvrant le lien, vous voyez la même liste, lue pour son profil s'il l'a joint. Sa moyenne n'y est que s'il a coché la case « Joindre aussi ma moyenne » ; sans elle, les zones sont lues avec la mention seule et peuvent donc être plus favorables que celles qu'il voit. Vous pouvez aussi l'imprimer.</li>
    <li>Ensemble, regardez au moins ces points : la liste contient-elle un ou plusieurs vœux de sécurité solides ? Chaque formation a-t-elle été lue sur sa fiche Parcoursup (attendus, frais, lieu) ? Les dates du <a href="#/calendrier">calendrier</a> sont-elles notées ?</li></ol></section>
  <section class="card"><h2>Questions utiles pour la conversation</h2><ul>
    <li>Qu'est-ce qui attire l'élève dans cette formation : le contenu, le métier visé, la ville ?</li>
    <li>Que disent les attendus de la formation, sur sa fiche Parcoursup, et le rapport du jury quand il existe ?</li>
    <li>Si la réponse est « non » ou « en attente » partout, quelle formation de la liste reste un bon choix ?</li>
    <li>Le coût (logement, transport, frais d'un établissement privé) a-t-il été regardé ?</li></ul>
    <p class="small muted">Aucune de ces questions n'appelle une « bonne » réponse : elles servent à préparer les vœux, pas à les juger.</p></section>
  <section class="card"><h2>Pages utiles</h2><ul class="liens-desc">
    <li><a href="#/calendrier">Calendrier Parcoursup</a> : les dates officielles, à ajouter à un agenda.</li>
    <li><a href="#/metiers-apres">Quels métiers après chaque parcours ?</a> : les métiers où mène chaque diplôme, et les embauches de jeunes depuis 2019.</li>
    <li><a href="#/premiere">En seconde ou en première</a> : les filières où l'on trouve les paires de spécialités possibles.</li>
    <li><a href="#/reorientation">Je me réoriente ou je reprends mes études</a> : pour un élève qui n'est plus en terminale.</li>
    <li><a href="#/glossaire">Glossaire</a> : le sens de chaque mot et de chaque chiffre.</li></ul></section>`;
  $view.dataset.rendered = "accompagner";
  const pr = document.getElementById("acc-print");
  if (pr) pr.onclick = () => window.print();
}

// seconde and première: three specialties of première give three possible doublettes of terminale; for each, the filières where
// the bac général admits of 2022-2025 had it (the composition of the admits, never a piece of advice or a chance)
const PREM_ROWS = 12;
let premiereSeq = 0;
function premiereDoublettes(spes) {
  const s = [...new Set(spes.filter(Boolean))];
  if (s.length !== 3) return [];
  return [[s[0], s[1]], [s[0], s[2]], [s[1], s[2]]];
}
async function viewPremiere() {
  const first = `premiere-load:${++premiereSeq}`;
  $view.dataset.rendered = first;                                       // before any await (review: navigation race)
  JV = JV || await api("/api/journey/vocab");
  if ($view.dataset.rendered !== first) return;
  const codes = new Set(JV.specialties.map((x) => x.code));
  const stored = store.get("premiere", []);
  const spes = Array.isArray(stored) ? stored.filter((c) => typeof c === "string" && codes.has(c)).slice(0, 3) : [];
  const name = (c) => (JV.specialties.find((x) => x.code === c) || {}).short || c;
  const sel = (i) => `<label>Spécialité ${i + 1} <select name="p${i}"><option value="">—</option>${JV.specialties.map((x) => `<option value="${esc(x.code)}" ${spes[i] === x.code ? "selected" : ""}>${esc(x.short)}</option>`).join("")}</select></label>`;
  const pairs = premiereDoublettes(spes);
  const marker = `premiere:${pairs.map((p) => p.join("+")).join(",")}`;
  $view.dataset.rendered = marker;
  const intro = `<div class="card"><h1>En seconde ou en première</h1>
    <p>Choisissez trois spécialités de première. En terminale, vous en garderez deux : cela fait trois paires possibles. Pour chacune, voici les filières où l'on trouvait cette paire parmi les admis bacheliers généraux de ${yearsA()}.</p>
    <form id="prem" class="toolbar">${[0, 1, 2].map(sel).join("")}</form>
    <p class="small">Ce sont des parts d'admis des années passées, pas un conseil de spécialités ni une chance d'admission. Beaucoup de filières admettent des paires de spécialités très variées : les attendus de chaque formation, sur sa fiche Parcoursup, et l'avis de votre professeur principal comptent davantage.</p></div>`;
  const bindForm = () => {
    document.getElementById("prem").onchange = () => {
      const f = new FormData(document.getElementById("prem"));
      store.set("premiere", [0, 1, 2].map((i) => f.get(`p${i}`) || ""));
      viewPremiere();
    };
  };
  if (!pairs.length) {
    $view.innerHTML = `${intro}<div class="card"><p class="muted">Choisissez trois spécialités différentes.</p></div>`;
    bindForm();
  } else {
    $view.innerHTML = `${intro}<div class="card"><p class="muted small">Lecture des paires de spécialités…</p></div>`;
    bindForm();                                                          // a choice made while loading is never lost
    // 404 = the doublette is absent from the data; any other failure is said as such (review)
    const res = await Promise.all(pairs.map(([a, b]) => api(`/api/journey/stage1?spe1=${encodeURIComponent(a)}&spe2=${encodeURIComponent(b)}`)
      .catch((e) => ({ error: /absente/i.test(e.message) ? "absente" : "indisponible" }))));
    if ($view.dataset.rendered !== marker) return;
    const by = new Map();
    res.forEach((r, i) => (r && !r.error ? r.filieres : []).forEach((f) => {
      const row = by.get(f.type_key) || { label: f.label, cells: [null, null, null], dest: 0 };
      row.cells[i] = f;
      row.dest = Math.max(row.dest, f.destination_share || 0);
      by.set(f.type_key, row);
    }));
    const all = store.get("premiereAll", false);
    const rows = [...by.values()].sort((a, b) => b.dest - a.dest || a.label.localeCompare(b.label, "fr"));
    const cell = (f, i) => `<td class="num" data-label="${esc(pairs[i].map(name).join(" + "))}">${!f ? "—"
      : `${pc1(f.share)}<div class="estim">des admis bacheliers généraux${f.rare ? " · rare (moins de 20 candidats)" : ""}</div>`}</td>`;
    $view.innerHTML = `${intro}<div class="card"><h2>Trois paires possibles</h2>
      <ul class="small">${pairs.map((p, i) => `<li><strong>${esc(p.map(name).join(" + "))}</strong> : ${res[i] && !res[i].error ? `${fmt(res[i].national.accepted)} admis sur ${fmt(res[i].national.years)} campagnes, ${pc1(res[i].national.national_share)} de tous les admis bacheliers généraux` : res[i] && res[i].error === "indisponible" ? "lecture impossible pour le moment, réessayez" : `absente des données ${yearsSpan()}`}</li>`).join("")}</ul>
      <div class="scroll"><table class="stack"><tr class="stack-head"><th>Filière</th>${pairs.map((p) => `<th class="num">${esc(p.map(name).join(" + "))}</th>`).join("")}</tr>
      ${rows.slice(0, all ? rows.length : PREM_ROWS).map((r) => `<tr><td data-label="Filière">${esc(r.label)}</td>${r.cells.map(cell).join("")}</tr>`).join("")}</table></div>
      ${rows.length > PREM_ROWS ? `<p><button type="button" id="prem-all">${all ? `Afficher les ${PREM_ROWS} premières` : `Afficher les ${fmt(rows.length)} filières`}</button></p>` : ""}
      <p class="muted small">Ordre : les filières où vont le plus souvent les bacheliers ayant l'une de ces paires. Chaque case dit, parmi les admis bacheliers généraux de la filière, la part qui avait cette paire (${yearsSpan()}, campagnes au comptage rompu exclues).</p>
      <p class="small"><a href="#/specialites">Toutes les paires de spécialités par type de formation</a> · En terminale : <a href="#/profil">Mon profil</a></p></div>${nextSteps("premiere")}`;
    const b = document.getElementById("prem-all");
    if (b) b.onclick = () => { store.set("premiereAll", !all); viewPremiere(); };
    bindForm();
  }
}

// a shared list: "#/liste/<codes>[/<profile>]"; codes validated like the stored list; the profile only if the student joined it
// lot 1, PR 11: v = the bac techno / pro route (validated by vxProfile against the vocabulary), so the reader sees the same bac
// rule 5 (owner, 2026-12-19): y = the average, ONLY when the student ticks « Joindre aussi ma moyenne » (read by validMoyenne;
// an unreadable one is dropped and said, the zones then read the mention alone). Never the académie, the town or the lycée.
const SHARE_KEYS = { s: "serie", a: "spe1", b: "spe2", m: "mention", t: "statut", v: "voie", y: "moyenne" };
// audit 8 fourth pass: a bac pro specialty code runs up to 98 characters (14 of 62 beyond 60, 58 % of bac pro candidates);
// the 60 cap dropped it and the reader saw the whole bac's rates. Every value a link carries is checked against a vocabulary.
const SHARE_VAL_MAX = 120;
function shareCodes(raw, max = voeux.MAX) {
  const out = [];
  for (const c0 of String(raw || "").split(",")) { const c = fusion(c0.trim()); if (/^\d{1,9}$/.test(c) && !out.includes(c) && out.length < max) out.push(c); }
  return out;
}
function shareProfile(raw) {
  if (!raw) return null;
  const q = new URLSearchParams(raw), p = {};
  for (const [k, f] of Object.entries(SHARE_KEYS)) { const v = q.get(k); if (v && v.length <= SHARE_VAL_MAX) p[f] = v; }
  if (p.statut === "r") return vxProfile({ statut: "reorientation" });   // outside terminale: no bac is read (sprint 21)
  if (!["bg", "bt", "bp"].includes(p.serie) || !MENTION_CODES.includes(p.mention)) return null;   // never a default profile
  // rule 5: the average (y) is read by vxProfile through validMoyenne: an unreadable one becomes null, the mention stays
  const codes = JV && JV.specialties ? new Set(JV.specialties.map((x) => x.code)) : null;
  if (p.serie === "bg" && (!codes || !codes.has(p.spe1) || !codes.has(p.spe2) || p.spe1 === p.spe2)) return null;
  if (p.serie === "bg") delete p.voie;
  const route = p.voie && JV && JV.voies && (JV.voies[p.serie] || []).find((x) => x.code === p.voie);
  if (p.voie && !route) delete p.voie;                                  // an unknown route is dropped, never guessed
  if (route) p.voie_label = route.label;
  return vxProfile(p);
}
// sprint A6 (owner, 2026-12-06): « Ma liste de vœux en une page », to print or show to the professeur principal. Built from the
// SAME reading as Mes vœux (/api/voeux through `vxQuery` + `voeuxLocal`, the profile bar's answer reused; outside terminale
// /api/reorientation/voeux): the zone counts, each vœu with its zone (`zoneBadgeOf`), its official rate, the profile's figure
// (`dblFigure` / `vxVoieFigure`, outside terminale `reoCell`) and the field(s) its jury weighs most (published weights), the
// « Avant de confirmer » card, the next official step, questions in our words and a notes box on paper, a QR code of the shared
// list (the profile only if ticked, never the average). No stored profile = no reading (never a default profile). The average
// is printed only if the student ticks it. Never a chance, never a score; the fiche prevails. Red team redteam_unepage.py.
const UP_QUESTIONS = [
  "Ma liste compte-t-elle au moins un vœu de sécurité solide, et dans quelles filières ?",
  "Pour chaque vœu, ai-je lu la fiche Parcoursup : attendus, critères du jury, lieu des cours, frais ?",
  "Mes projets de formation motivés répondent-ils à ce que regarde chaque jury ?",
  "Si je n'ai pas de proposition, que ferai-je (phase complémentaire, autre projet) ?"];
const UP_QUESTIONS_REO = [
  "Ces formations acceptent-elles les candidats qui ne sont plus en terminale, et à quelles conditions ?",
  "Pour chaque vœu, ai-je lu la fiche Parcoursup : attendus, critères du jury, lieu des cours, frais ?",
  "Mes projets de formation motivés disent-ils ce que mon parcours apporte ?",
  "Comment financer cette reprise d'études ?"];
// the field(s) a jury weighs most, as published (ties: every one of them); no verified grid = said, never guessed
function upJuryTop(v) {
  if (!Array.isArray(v.jury)) return `<span class="muted small">${v.status === "nouvelle" ? "à lire sur sa fiche" : "grille non publiée"}</span>`;
  const champs = juryMeta().filter((c) => JURY_KEYS.includes(c.key));
  const w = champs.map((c) => [c.titre, v.jury[JURY_KEYS.indexOf(c.key)]]).filter(([, x]) => isNum(x));
  if (!w.length) return '<span class="muted small">grille non publiée</span>';
  const m = Math.max(...w.map(([, x]) => x));
  return w.filter(([, x]) => x === m).map(([t]) => esc(t)).join(", ") + ` <span class="muted small">(${nbspPct(`${fmt(m)} %`)})</span>`;   // audit 8 sixth pass (W1)
}
// the profile's figure, short: the SAME figure as Mes vœux (dblParts / the report line / the zone's estimate, reoParts outside
// terminale), its source in two words; every computed one keeps its estimTag
// A6 (Codex): the official access rate of a row, where each list route puts it: outside terminale inside the row's
// `reorientation` block (/api/reorientation/voeux), else the bac général rate or the all-bacs rate, as Mes vœux prints it
function upOfficiel(v, serie, reo) {
  if (reo) return v.reorientation ? v.reorientation.taux_acces_ens : null;
  return serie === "bg" ? v.taux_acces_ens : v.taux_acces_all;
}

function upFig(v, prof, reo, papier) {
  const tag = (kind, txt) => (kind === "estimation" ? estimTag("", true, true) : `<div class="muted small">${esc(txt)}</div>`);
  if (reo) {
    const b = v.reorientation;
    // audit 8 third pass (owner, D4): the published share of proposals first, the estimate under it, labelled
    // short on paper (UP6: ten rows on ONE A4 page): the column names the published share; the estimate in one labelled line
    if (b && b.ferme) return reoFermeHtml(b, true);                     // PR 17.4: the official rule, no figure
    if (reoShare(b) === "—") return `—<div class="muted small">${b && b.candidats != null && b.candidats < (b.min_candidats || 20) ? "peu de candidats : pas d'estimation" : "pas d'estimation"}</div>`;
    return `${reoShare(b)}${b.acces_estime != null && !reoFar(b) ? estimTag(`accès ${pct1(b.acces_estime)}`, true, true) : ""}`;
  }
  if (v.status !== "ok" && v.status !== "nouvelle") return "—";
  if (prof.serie === "bg") {
    const p = dblParts(v);
    return !p ? "—" : p.v === "—" ? `—<div class="muted small">pas de ligne dans le rapport</div>` : p.source === "officiel" ? `${p.v}<div class="muted small">${p.suiv ? `tous candidats, ${esc(p.session)}` : "taux d'accès officiel"}</div>`   // Codex, PR #220: the whole bac's figure is named, estimate or not
      // audit 8 (second pass, M. Dubois): a figure of the whole bac général under « Vos deux spécialités » is named so on paper
      : `${p.v}${tag(p.kind, p.source === "fiche" ? "tout le bac · fiche Parcoursup" : p.source === "rapport_bac" ? "tout le bac · rapport public" : v.rapport && v.rapport.source === "autres" ? "autres paires · rapport public" : "rapport public")}`;
  }
  const pick = zoneRatePick(prof.serie, v.rapport, v.fiche, v.rapport_bac);      // audit 8 third pass (D1): the zone's rate
  if (pick === "ligne") return `${pct1(v.rapport.taux)}${tag("publie", "rapport public")}`;
  if (pick === "fiche") return `${ficheTxt(v.fiche)}${tag("publie", "tout le bac · fiche Parcoursup")}`;
  if (pick === "rapport_bac") return `${v.rapport_bac.taux === 0 ? "aucune proposition" : pct1(v.rapport_bac.taux)}${tag("publie", "tout le bac · rapport public")}`;
  if (!isNum(v.taux_acces_ens)) return `<span class="muted small">${ESTIM_SANS}</span>`;
  // audit 8 tenth pass (M. Dubois m2): the zero is the ministry's count (the report may mask the row): never « rapport public »
  if (v.zero_publie) return 'aucune proposition<div class="muted small">chiffres du ministère</div>';
  // on the one-page sheet ten such rows must stay on ONE A4 page (UP6): two words; the shared list has room for the reason and the zone
  return `<span class="muted small">${papier ? "non publié" : ESTIM_SANS}</span>${estimTag(`${pct1(v.taux_acces_ens)}${v.rate_fragile ? " · peu de candidats" : ""}${!papier && zoneEstimee(v, v.zone) ? " · zone lue sur ce chiffre" : ""}`, true, true)}`;
}
// audit 8 (M. Dubois): ONE zone summary for the one-page list and the shared list: counts, « N solide(s), M incertaine(s) » named
// like the badges below it (a sécurité drawn « Sécurité incertaine »: uncertain or a small cohort), the « aucune sécurité » alert
// `note` (the one-page list only): what goes right after the count of the solid ones
function upZonesHtml(L, vx, prof, note = "") {
  const z = L.zones, other = z.hors_profil + z.non_ouvert + z.indetermine + z.non_situe + (z.hors_carte || 0) + (z.nouvelle || 0), sure = L.securite_sure;
  // owner, 2026-12-16: the sécurités of « fiabilité forte » (the server's sure count, securite_sure: the alert's rule); each row
  // prints its own level, so the line stays one line on paper
  // audit 8 ninth pass (Léa F5): one name for the count on every page: « solide », as Mes vœux's strip and the alert say it
  const so = z.securite && typeof sure === "number" ? ` (dont ${fmt(sure)} solide${sure > 1 ? "s" : ""})` : "";
  const alert = L.messages.some((m) => m.code === "aucune_securite")
    // audit 8 sixth pass (M1, the printout and the shared list): the same « why » as Mes vœux for a bac without a mention, and the
    // reserved places of the fiches for a bac pro / techno list holding BTS / BUT
    // 2026-12-19 (class test): ONE text block beside the « ! » (the alert is a flex row: bare text and the quote became two columns)
    ? `<div class="warn vx-alert"><span>${vxPeuPublie(vx, prof || null) ? "Vœu de sécurité à confirmer : trop peu de chiffres sont publiés pour ce bac. À en parler en premier." : "Aucun vœu de sécurité solide dans cette liste : à en parler en premier."}${esc(ouvertPasFilet(L, vx, true))}${esc(vxSansMentionNote(prof || null))}${placesPrioNote(vx, prof, true)}</span></div>`
    : L.messages.some((m) => m.code === "filet_ouvert") ? `<p class="small">${esc(filetTxt(L, vx))}</p>` : "";
  const si = prof && !prof.academie ? vx.filter((v) => ouvertSiSecteur(v) || filetSiSecteur(v)).length : 0;      // « Accès très ouvert » cannot be read without the académie
  const zu = (k) => `<span class="nowrap">${zoneBadge(k)} ${fmt(z[k] || 0)}</span>`;      // a count never leaves its badge at the end of a line
  return `<section class="card up-zones" aria-label="Zones de la liste"><p class="up-zline"><strong>Zones pour ce profil :</strong> ${zu("securite")}${so}${z.ouvert ? ` · ${zu("ouvert")}` : ""} · ${zu("cible")} · ${zu("ambitieux")} · autres ${fmt(other)}</p>${note ? `<p class="small lic-note">${note}</p>` : ""}${alert}${si ? `<p class="small">Pour ${si > 1 ? `${fmt(si)} licences` : "une licence"} de cette liste, la lecture dépend aussi de l'académie, qui n'est pas indiquée ici. C'est écrit à côté de ${si > 1 ? "leur" : "sa"} zone.</p>` : ""}
      <p class="muted small">Une zone dit où se situe ce profil parmi les admis des campagnes ${yearsSpan()}, pas une chance d'admission.</p></section>`;
}
// audit 8 third pass (Karim): the one-page list keeps the apprenticeship vœux (voeuxApp), names only: no zone, no rate (none is
// published), the same reading as Mes vœux's card (/api/apprentissage/voeux, codes only)
async function upApp(marker) {
  const box = () => document.getElementById("up-app"), ids = voeuxApp.get();
  if (!box() || !ids.length) return;
  let d;
  try { d = await api(`/api/apprentissage/voeux?${new URLSearchParams({ ids: ids.join(",") })}`); } catch (_) { if (box()) box().remove(); return; }
  if ($view.dataset.rendered !== marker || !box()) return;
  const li = d.voeux.map((v) => (v.status !== "ok" ? `<li class="muted">Formation ${esc(v.cod_aff_form)} absente de la carte des formations : à vérifier sur Parcoursup</li>`
    : `<li><strong>${esc(v.etablissement)}</strong> · ${titreHtml(v.formation)} · ${esc(v.ville)}</li>`)).join("");
  box().innerHTML = `<h2>Mes vœux en apprentissage (${fmt(d.voeux.length)})</h2><ul class="small up-app-list">${li}</ul>
    <p class="muted small">Pas de zone ni de taux : ces offres ne publient aucune statistique d'admission. Il faut aussi signer un contrat avec un employeur.</p>`;
}
const UP_PISTES = '<section class="card up-app" id="up-pistes"><h2>Mes pistes à discuter</h2><p class="muted small">Lecture…</p></section>';
const UP_QUESTIONS_PISTES = ["Quelles matières ou quelles activités de ces diplômes me plaisent ?", "Quels métiers viennent après, et par quelles autres voies ?",
  "Où aller voir : portes ouvertes, salon, journée d'immersion ?"];
async function upPistes(marker) {
  const box = () => document.getElementById("up-pistes");
  if (!box()) return;
  try { if (!INTERETS) INTERETS = await api("/api/interets"); } catch (e) { if ($view.dataset.rendered === marker && box()) box().innerHTML = `<h2>Mes pistes à discuter</h2>${errBox(e)}`; return; }
  if ($view.dataset.rendered !== marker || !box()) return;
  const { lues, parties } = pistesLues(INTERETS);
  box().innerHTML = `<h2>Mes pistes à discuter (${fmt(lues.length + parties.length)})</h2>
    <ul class="small up-app-list">${lues.map(([, f]) => `<li>${esc(famNom(f[2]))}</li>`).join("")}</ul>${pistesParties(parties.length)}
    <p class="muted small">Des diplômes gardés depuis « Je ne sais pas quoi faire », pas encore des vœux.</p>${document.querySelector(".up-table") ? `<div class="print-only"><ul class="up-q">${UP_QUESTIONS_PISTES.map((q) => `<li>${esc(q)}</li>`).join("")}</ul><div class="up-notes" aria-hidden="true">Notes :</div></div>` : ""}`;
}
// sprint 13.5: what a printed page says unasked. « Bac au rattrapage » is told like the average, once its box is ticked; else « sans mention », which is true
// (a bac obtained at the rattrapage carries none) and does not point to these students by a silence
const discret = (p) => ({ ...p, moyenne: null, mention: p.mention === "rattrapage" ? "sansmention" : p.mention });
const aCocher = (moy, rat, la) => [moy ? `${la} moyenne` : "", rat ? "« bac au rattrapage »" : ""].filter(Boolean).join(" et ");
const RATTRAPAGE_NOTE = '<p class="muted small no-print">Sans cette case, la page imprimée dit « sans mention » : un bac obtenu au rattrapage n\'a pas de mention. Elle ajoute que les zones sont lues avec un résultat plus précis, sans dire lequel.</p>';
// the zones are read with what the paper does not say: it says so, or whoever helps the student judges the list on a profile it was not read for. ONE sentence
// for every « sans mention » sheet, an average between 10 and 12 or the rattrapage: naming the average for the first alone would tell the second
const luAvec = (p) => (discret(p).mention === "sansmention" ? "zones lues avec un résultat plus précis (non affiché)" : "zones lues avec la moyenne (non affichée)");
async function viewUnePage() {
  const ids = voeux.get(), raw = store.get("profile", null);
  const marker = `une-page:${ids.join(",")}`;
  $view.dataset.rendered = marker;
  const intro = `<p class="small no-print">Une page à imprimer, ou à montrer sur cet écran, pour parler de votre liste avec ${isReo(raw) ? "la personne qui vous accompagne, un proche ou un conseiller" : "votre professeur principal, un parent ou un conseiller"}.</p>`;
  const h1 = '<h1>Ma liste de vœux en une page</h1>';
  if (!ids.length && pistes.get().length) {                             // no vœu yet: the kept diplomas alone are worth a page to talk about
    $view.innerHTML = `<div class="up-page"><div class="card up-head"><h1>Mes pistes à discuter</h1>
      <p class="small no-print">Une page à imprimer, ou à montrer sur cet écran, pour en parler avec un parent, un professeur ou un conseiller.</p>
      <p class="small">Pistes gardées sur SupCompass, page imprimée le ${esc(frDate(localIso()))}.<span class="print-only up-nom"> Nom : ____________________ Classe : ________</span></p>
      <p class="no-print"><button type="button" id="up-print">Imprimer cette page</button> <a class="small" href="#/interets">Retour à mes pistes</a></p></div>
      ${UP_PISTES}
      <section class="card up-talk"><h2>À en parler</h2><ul class="up-q">${UP_QUESTIONS_PISTES.map((q) => `<li>${esc(q)}</li>`).join("")}</ul>
        <div class="print-only up-notes" aria-hidden="true">Notes :</div></section></div>`;
    document.getElementById("up-print").onclick = () => window.print();
    upPistes(marker);
    return;
  }
  if (!ids.length) {
    $view.innerHTML = `<div class="card">${h1}${intro}<p class="muted">Votre liste est vide : ajoutez des formations depuis leur fiche, puis revenez ici.</p><p><a href="#/voeux">Mes vœux</a></p></div>`;
    return;
  }
  // the list cannot be read (no profile, no network): the kept pistes, asked for by « Imprimer mes pistes », are still there
  const sansListe = (dit) => {
    const gardees = pistes.get().length;
    $view.innerHTML = `<div class="up-page"><div class="card">${h1}${dit}${gardees ? '<p class="no-print"><button type="button" id="up-print">Imprimer mes pistes</button></p>' : ""}</div>${gardees ? UP_PISTES : ""}</div>`;
    if (!gardees) return;
    document.getElementById("up-print").onclick = () => window.print();
    upPistes(marker);
  };
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    sansListe(`${intro}<p>Pour lire votre liste, SupCompass a besoin de votre profil (bac, spécialités ou voie, mention), ou de savoir que vous n'êtes plus en terminale.</p><p class="no-print"><a href="#/profil">Indiquer mon profil</a></p>`);
    return;
  }
  const prof = vxProfile(raw), reo = isReo(prof);
  $view.innerHTML = `<div class="card">${h1}<p class="muted small">Lecture de votre liste…</p></div>`;
  const qs = reo ? new URLSearchParams({ ids: ids.join(",") }) : vxQuery(ids, prof);
  const req = !reo && profileBar.key === qs.toString() && profileBar.req ? profileBar.req
    : reo ? api(`/api/reorientation/voeux?${qs}`) : api(`/api/voeux?${qs}`);
  let d;
  try { d = reo ? await req : voeuxLocal(await req, prof); } catch (e) {
    if ($view.dataset.rendered === marker) sansListe(errBox(e));
    return;
  }
  if ($view.dataset.rendered !== marker) return;
  const serie = prof.serie, moy = !reo && validMoyenne(prof.moyenne) !== null, rat = !reo && prof.mention === "rattrapage";
  // audit 8 ninth pass (M. Dubois m5): with the average hidden, the sheet still says the zones were read with it
  const who = (withMoy) => profileLine({ ...(withMoy ? prof : discret(prof)), academie: null }, serie)
    + (!withMoy && (moy || rat) ? ` · ${luAvec(prof)}` : "");
  const okRows = d.voeux.filter((v) => v.status !== "absente"), noms = vxNoms(okRows);
  const L = reo ? null : d.lecture;
  const seules = reo ? "" : licenceSeuleTxt(L, d.voeux, d.reussite_licence, serie);      // the footer's sentence is inside it
  const zones = reo ? "" : upZonesHtml(L, d.voeux, prof, seules);
  const figHead = reo ? "Propositions reçues hors terminale" : serie === "bg" ? "Pour votre profil" : "Pour votre bac";   // audit 8 twelfth pass (m1)
  const rows = d.voeux.map((v) => {
    if (v.status === "absente" || (reo && !vxConnue(v))) return `<tr><td data-label="Formation" colspan="${reo ? 4 : 5}"><span class="muted">Formation ${esc(v.cod_aff_form)} absente de la campagne ${esc(d.session)}</span></td></tr>`;
    const name = `<a href="#/f/${esc(v.cod_aff_form)}">${esc(noms[v.cod_aff_form] || v.etablissement)}</a><div class="muted small up-what">${filiTxt(v)}${titreHtml(v.filiere || v.formation || "")}${v.complement ? ` · ${esc(v.complement)}` : ""}${v.ville ? ` · ${esc(v.ville)}` : ""}</div>${paidBadge(v)}`;
    const off = upOfficiel(v, serie, reo);
    const fig = upFig(v, prof, reo, true);
    const offTd = `<td class="num" data-label="${TOUS_HEAD}">${tauxTousCell(v.status === "ok" ? off : null, d.session, v.taux_suivant)}</td>`;
    const figTd = `<td class="num" data-label="${esc(figHead)}">${fig}</td>`;
    // audit 8 fifth pass (lot G, D4 on paper too): outside terminale the published share comes first, the official rate second
    return `<tr><td data-label="Formation">${name}${reo ? listeAbsenceHtml(v) : ""}</td>${reo ? "" : `<td data-label="Zone">${v.status === "nouvelle" ? `${arriveeBadge(v)}<div class="small muted">pas de zone</div>` : v.status === "ok" ? zoneBadgeOf(v, true) + filetTag(v, L, !prof.academie) + zoneShareLine(v, prof) : zoneBadge(v.zone, v.uncertain, v.large)}</td>`}
      ${reo ? figTd + offTd : offTd + figTd}
      <td data-label="Le jury regarde surtout">${upJuryTop(v)}</td></tr>`;
  }).join("");
  const qsList = reo ? UP_QUESTIONS_REO : UP_QUESTIONS;
  $view.innerHTML = `<div class="up-page">
  <div class="card up-head">${h1}${intro}
    <p class="small">Liste lue sur SupCompass le ${esc(frDate(localIso()))}, pour : <span id="up-who">${who(false)}</span>.<span class="print-only up-nom"> Nom : ____________________ Classe : ________</span></p>
    ${moy || rat ? `<label class="small no-print"><input type="checkbox" id="up-moy"> Montrer ${aCocher(moy, rat, "ma")} sur cette page</label>${rat ? RATTRAPAGE_NOTE : ""}` : ""}
    <p class="no-print liens-rang"><button type="button" id="up-print">Imprimer cette page</button> <a class="small" href="#/voeux">Retour à Mes vœux</a></p></div>
  ${zones}
  <section class="card"><h2>${vxTitre(d.voeux)}</h2>
    <div class="scroll"><table class="stack up-table"><tr class="stack-head"><th>Formation</th>${reo ? "" : "<th>Zone</th>"}${reo ? `<th class="num">${esc(figHead)}</th><th class="num">${TOUS_HEAD}</th>` : `<th class="num">${TOUS_HEAD}</th><th class="num">${esc(figHead)}</th>`}<th>Le jury regarde surtout</th></tr>${rows}</table></div>
    <p class="small up-foot">${lpsListe(d.voeux) ? `${lpsListe(d.voeux, false)} ` : ""}${!reo && !seules && licenceDe(d.voeux) && d.reussite_licence ? `${licencePhrase(d.reussite_licence, prof.serie)}. ` : ""}${reo ? "Des parts de candidats des campagnes passées" : "Des parts d'admis des campagnes passées"}, pas des chances d'admission.${reo ? "" : "<span class=\"print-only\"> Les parts d'admis sous une moyenne ou une mention sont des estimations du site.</span>"}${reo ? "" : " La zone croise deux chiffres : le taux d'accès lu pour ce bac et la part des admis à cette mention ou moins."}${tousNote(d.voeux, "span")} « Le jury regarde surtout » : le critère auquel la fiche Parcoursup donne le plus de poids${META && META.jury && META.jury.session ? ` (fiches de la campagne ${esc(META.jury.session)})` : ""}. La fiche Parcoursup de chaque formation fait foi.</p></section>
  ${voeuxApp.get().length ? `<section class="card up-app" id="up-app"><h2>Mes vœux en apprentissage (${fmt(voeuxApp.get().length)})</h2><p class="muted small">Lecture…</p></section>` : ""}
  <section class="card" id="vx-verifier"><p class="muted small">Vérification de votre liste…</p></section>
  <section class="card up-talk"><h2>À en parler</h2><div class="up-grid"><div class="up-left">
    <ul class="up-q">${qsList.map((q) => `<li>${esc(q)}</li>`).join("")}</ul>
    <p class="small up-dates" data-up-dates hidden></p>
    <div class="print-only up-notes" aria-hidden="true">Notes :</div></div>
  <div class="up-qr"><div class="qr-box" id="up-qrbox"></div><p class="small no-print">Pour ouvrir cette liste sur SupCompass, scannez le QR code ou ouvrez le lien de partage (il contient les numéros des formations${reo ? "" : ", votre profil si vous cochez la case, et votre moyenne seulement si vous cochez aussi la seconde"}).</p><p class="small print-only" id="up-qr-cap">${reo ? "Scannez : la liste, sans votre moyenne." : "Scannez : la liste, sans votre profil."}</p>
    <p class="no-print"><button type="button" id="up-copy">Copier le lien</button> <span class="small muted" id="up-copy-msg" aria-live="polite"></span></p>
    ${reo ? "" : `<label class="small no-print"><input type="checkbox" id="up-prof"> Joindre mon profil au QR code${rat ? ", avec « bac au rattrapage »" : ""}</label>`}
    ${moy ? '<label class="small no-print"><input type="checkbox" id="up-pmoy" disabled> Joindre aussi ma moyenne au QR code</label>' : ""}</div></div></section>
  ${pistes.get().length ? UP_PISTES : ""}
</div>`;
  const prt = document.getElementById("up-print");
  if (prt) prt.onclick = () => window.print();
  const mb = document.getElementById("up-moy");
  if (mb) mb.onchange = () => { document.getElementById("up-who").innerHTML = who(mb.checked); };
  const drawQr = async () => {
    const box = document.getElementById("up-qrbox"), pb = document.getElementById("up-prof"), pm = document.getElementById("up-pmoy");
    if (pm) { pm.disabled = !(pb && pb.checked); if (pm.disabled) pm.checked = false; }   // rule 5: the average needs the profile
    const withAvg = !!(pm && pm.checked);
    try { await loadQr(); } catch (_) { if (box && box.isConnected) box.hidden = true; return; }
    if ($view.dataset.rendered !== marker || !box || !box.isConnected) return;
    box.innerHTML = qrSvg(shareLink(ids, pb && pb.checked ? prof : reo ? prof : null, withAvg), "QR code de la liste partagée");
    // audit 8 twelfth pass (M. Dubois): the printed caption says what the code carries, the box ticked or not
    const cap = document.getElementById("up-qr-cap");
    if (cap && !reo) cap.textContent = withAvg ? "Scannez : la liste, votre profil et votre moyenne." : pb && pb.checked ? "Scannez : la liste et votre profil, sans votre moyenne." : "Scannez : la liste, sans votre profil.";   // short: the QR column is 26 mm wide on paper (UP6)
  };
  const pb = document.getElementById("up-prof");
  if (pb) pb.onchange = drawQr;
  const pmb = document.getElementById("up-pmoy");
  if (pmb) pmb.onchange = drawQr;
  // audit 8 eleventh pass (Léa m2): the link beside the QR code, for a student sending it from the phone
  const cp = document.getElementById("up-copy");
  if (cp) cp.onclick = () => {
    const pm = document.getElementById("up-pmoy");
    const link = shareLink(ids, reo || (pb && pb.checked) ? prof : null, !!(pm && pm.checked && pb && pb.checked)), m = document.getElementById("up-copy-msg");
    const done = () => { if (m) m.textContent = "Lien copié."; }, manual = () => { if (m) m.textContent = link; };
    try { navigator.clipboard.writeText(link).then(done, manual); } catch (_) { manual(); }
  };
  drawQr();
  calFill(marker);
  upDates(marker);
  upApp(marker);
  upPistes(marker);
  loadVerifier(ids, marker, { noms, unePage: true, securite: !L ? null : verifSecurite(L) });
}
function shareLink(ids, prof, withAvg) {
  const base = `${location.origin}${location.pathname === "/" ? "/" : location.pathname}#/liste/${ids.join(",")}`;
  if (!prof) return base;
  const q = new URLSearchParams();
  if (isReo(prof)) q.set("t", "r");
  else {
    q.set("s", prof.serie); q.set("m", prof.mention);
    if (prof.serie === "bg") { if (prof.spe1) q.set("a", prof.spe1); if (prof.spe2) q.set("b", prof.spe2); }   // never a made-up pair
    else if (prof.voie && prof.voie !== "autre") q.set("v", prof.voie);      // « autre » (not in the list) never travels
    const avg = withAvg ? validMoyenne(prof.moyenne) : null;               // rule 5: the average only when ticked
    if (avg !== null) q.set("y", String(avg));
  }
  return `${base}/${q.toString()}`;
}
// audit 10, PR 7: the link carries the main list only; whoever receives it must not think the apprenticeship vœux do not exist
const partageAppHtml = (n) => n ? `<p class="small">${n > 1 ? `Vos ${fmt(n)} vœux en apprentissage ne sont pas dans ce lien. Ils figurent` : "Votre vœu en apprentissage n'est pas dans ce lien. Il figure"} sur la page à imprimer.</p>` : "";
function shareCard(ids, withProfile) {
  const sp = store.get("profile", null), avg = withProfile && !isReo(sp) && validMoyenne(sp && sp.moyenne) !== null;
  return `<details class="card no-print vx-fold" id="vx-share"><summary><h2>Partager ou imprimer ma liste</h2></summary>
    <p class="small">Envoyez ce lien ${isReo(store.get("profile", null)) ? "à un proche ou au conseiller qui vous accompagne" : "à un parent ou à votre professeur principal"} : il verra la même liste. Le lien contient seulement les numéros des formations, votre profil si vous cochez la case, et votre moyenne si vous cochez aussi la seconde. Le lien lui-même n'est jamais envoyé au serveur, et rien n'est enregistré.</p>
    ${withProfile ? `<label class="small"><input type="checkbox" id="share-prof"> Joindre mon profil (bac, spécialités ou voie, mention ; jamais l'académie ni le lycée)</label>` : ""}
    ${withProfile && (vxLastRows || []).some((v) => v.zone === "ouvert" || (v.lec && v.lec.chez && filetSiSecteur({ ...v, lec: { ...v.lec, chez: false } }))) ? `<p class="small muted">Le lien n'indique pas votre académie. La personne ne lira donc pas vos licences à l'accès très ouvert comme vous : un mot, à côté de chacune, le lui dira.</p>` : ""}
    ${avg ? `<label class="small"><input type="checkbox" id="share-moy" disabled> Joindre aussi ma moyenne : la personne lira les zones avec elle. Sans elle, les zones sont lues avec la mention seule.</label>` : ""}
    <div class="share-row"><input id="share-url" type="text" readonly aria-label="Lien de ma liste" value="${esc(shareLink(ids, null))}">
      ${typeof navigator !== "undefined" && typeof navigator.share === "function" ? `<button type="button" id="share-tel">Partager</button>` : ""}<button type="button" id="share-copy">Copier le lien</button><button type="button" id="share-print">Imprimer sur une page</button></div>
    ${partageAppHtml(voeuxApp.get().length)}
    <p class="small muted" id="share-msg" aria-live="polite"></p>
    <p class="small liens-rang"><a href="#/une-page">Ma liste en une page, à imprimer</a> · <a href="#/accompagner">Ce que l'adulte qui vous accompagne trouvera sur SupCompass</a></p></details>`;
}
function bindShare(ids, prof) {
  const box = document.getElementById("share-prof"), url = document.getElementById("share-url"), msg = document.getElementById("share-msg");
  const mbox = document.getElementById("share-moy");                    // rule 5: the average needs the profile ticked too
  if (!url) return;
  const refresh = () => {
    if (mbox) { mbox.disabled = !(box && box.checked); if (mbox.disabled) mbox.checked = false; }
    url.value = shareLink(ids, box && box.checked ? prof : null, !!(mbox && mbox.checked));
  };
  refresh();
  if (box) box.onchange = refresh;
  if (mbox) mbox.onchange = refresh;
  document.getElementById("share-copy").onclick = () => {
    refresh();
    store.set("guidePartage", true);                                  // R7: step 5 of "Construire ma liste" (this browser only)
    const done = () => { msg.textContent = "Lien copié."; };
    const manual = () => { url.focus(); url.select(); msg.textContent = "Copiez le lien sélectionné."; };
    try { navigator.clipboard.writeText(url.value).then(done, manual); } catch (_) { manual(); }
  };
  const tel = document.getElementById("share-tel");                    // the phone's own list; what the link holds is still what the boxes say
  if (tel) tel.onclick = async () => { refresh(); if (await partager(url.value, "Ma liste de vœux sur SupCompass", (t) => { msg.textContent = t; })) store.set("guidePartage", true); };
  // audit 8 seventh pass (M. Dubois): printing Mes vœux gave 6 A4 pages for 4 vœux, folded blocks printed as dead controls:
  // « Imprimer » opens the one-page sheet made for paper (its own « Imprimer cette page » button)
  document.getElementById("share-print").onclick = () => { store.set("guidePartage", true); location.hash = "#/une-page"; };
}
// audit 11, PR 7: on a shared computer « Précédent » opened the list again, with the bac and sometimes the average. The address is
// shortened once read; the list stays in the page's memory, for the student who comes back from a formation. One list per history
// entry (a number drawn at random, kept in its state): two lists opened in the same tab are never taken for one another
const listesLues = new Map();
async function viewListe(rawCodes, rawProfile) {
  if (partageOn()) {
    if (rawCodes) {
      const n = Math.random().toString(36).slice(2);
      listesLues.set(n, [rawCodes, rawProfile]);
      try { history.replaceState({ ...(history.state || {}), liste: n }, "", "#/liste"); } catch (_) { /* old browser */ }
    } else [rawCodes, rawProfile] = listesLues.get(history.state && history.state.liste) || [rawCodes, rawProfile];
  }
  const ids = shareCodes(rawCodes);
  const marker = `liste:${ids.join(",")}:${rawProfile || ""}`;
  $view.dataset.rendered = marker;                                      // before any await (review: navigation race)
  JV = JV || await api("/api/journey/vocab").catch(() => null);
  if ($view.dataset.rendered !== marker) return;
  const prof = shareProfile(rawProfile);
  const acad = " Son académie n'est pas dans le lien : une licence « Accès très ouvert » dans sa liste peut se lire autrement ici.";
  const suite = !prof ? "" : `${isReo(prof) ? "" : prof.moyenne !== null ? " L'élève a joint sa moyenne : les zones sont lues avec elle."
      : new URLSearchParams(rawProfile).get("y") ? " La moyenne du lien n'a pas pu être lue : les zones sont lues avec la mention seule et peuvent différer de celles de l'élève."
      : " L'élève n'a pas joint sa moyenne : les zones sont lues avec la mention seule et peuvent donc différer de celles de sa liste."}${isReo(prof) ? "" : acad}`;
  const who = !prof && rawProfile ? "Le profil joint n'a pas pu être lu : les zones ne sont pas lues, seuls les chiffres officiels s'affichent."
    : !prof ? "Aucun profil n'a été joint : les zones ne sont pas lues, seuls les chiffres officiels s'affichent."
    : `Lue pour le profil joint : ${profileLine(prof, prof.serie)}.${suite}`;
  // sprint 13.5: the average the student put in the link is read on the screen, « bac au rattrapage » too; on paper they are printed only if the
  // box is ticked, as on the one-page list
  const moy = !!prof && !isReo(prof) && prof.moyenne !== null, rat = !!prof && !isReo(prof) && prof.mention === "rattrapage", cache = moy || rat;
  const papier = cache ? `Lue pour le profil joint : ${profileLine(discret(prof), prof.serie)} · ${luAvec(prof)}.${discret(prof).mention === "sansmention" ? " Les zones peuvent différer de celles de sa liste." : ""}${acad}` : "";
  const head = `<div class="card"><h1>Liste partagée</h1><p class="small${cache ? " no-print" : ""}" id="liste-who">${who}</p>${cache ? `<p class="small print-only" id="liste-papier">${papier}</p>` : ""}
    <p class="print-only small">Liste lue sur SupCompass le ${esc(frDate(localIso()))}. Chiffres officiels Parcoursup ${yearsSpan()} : des parts d'admis, pas des chances d'admission.</p>
    <p class="print-only small up-nom">Nom : ______________________ &nbsp; Classe : __________</p></div>`;
  if (!ids.length) { $view.innerHTML = `${head}<div class="card"><p class="muted">${partageOn() && !rawCodes ? "Sur un ordinateur partagé, la liste n'est pas gardée : ouvrez de nouveau le lien reçu." : "Ce lien ne contient aucune formation valide."}</p></div>`; return; }
  $view.innerHTML = `${head}<div class="card"><p class="muted small">Lecture de la liste…</p></div>`;
  const zoned = prof && !isReo(prof);
  let d;
  try { d = zoned ? voeuxLocal(await api(`/api/voeux?${vxQuery(ids, prof)}`), prof) : await api(`/api/reorientation/voeux?${new URLSearchParams({ ids: ids.join(",") })}`); } catch (e) {
    if ($view.dataset.rendered === marker) $view.innerHTML = `${head}${errBox(e)}`;
    return;
  }
  if ($view.dataset.rendered !== marker) return;
  const noms = vxNoms(d.voeux.filter(vxConnue));   // audit 7 round 4: one name per formation, as in Mes vœux
  const listeFigHead = zoned && prof.serie === "bg" ? "Ses deux spécialités" : "Pour ce bac";
  // audit 8 (second pass): an adult reads a shared list: its notes speak of the student in the third person
  const tiers = (h) => LISTE_TIERS.reduce((x, [a, b]) => x.split(a).join(b), h);
  const rows = d.voeux.map((v) => {
    const name = !vxConnue(v) ? `<span class="muted">Formation ${esc(v.cod_aff_form)} absente de la campagne ${esc(d.session)}</span>`
      : `<a href="#/f/${esc(v.cod_aff_form)}">${esc(noms[v.cod_aff_form] || v.etablissement)}</a><div class="muted small">${filiTxt(v)}${titreHtml(v.filiere || v.formation || "")}${v.complement ? ` · ${esc(v.complement)}` : ""} · ${esc(v.ville)}${v.academie ? ` (${esc(acadLabel(v.academie))})` : ""}${paidBadge(v, " · ")}</div>`;
    const b = v.reorientation;
    // audit 8 (M. Dubois): the zone says what it was read on, and the profile's figure stands beside it (the one-page list's upFig)
    const third = zoned ? `<td data-label="Zone pour ce profil">${v.status === "nouvelle" ? nouvelleHtml(v) : v.status === "ok" && !v.hors_carte && v.zone && ZONES[v.zone] ? `${zoneBadgeOf(v, false, prof.serie)}${filetTag(v, d.lecture, true)}${zoneShareLine(v, prof)}${zoneAxisNote(v)}` : "—"}</td>`
      : isReo(prof) ? `<td class="num" data-label="Propositions reçues hors terminale">${v.status === "ok" ? reoCell(b) : "—"}</td>` : "";
    const rate = v.status !== "ok" ? null : zoned ? (prof.serie === "bg" ? v.taux_acces_ens : v.taux_acces_all) : b && b.taux_acces_ens;
    const fig = zoned ? `<td class="num" data-label="${esc(listeFigHead)}">${upFig(v, prof, false)}</td>` : "";
    return tiers(`<tr><td data-label="Formation">${name}${listeAbsenceHtml(v)}</td>${third}<td class="num" data-label="${TOUS_HEAD}">${tauxTousCell(rate, d.session, v.taux_suivant)}</td>${fig}</tr>`);
  }).join("");
  const mine = voeux.get(), fresh = ids.filter((c) => !mine.includes(c)), room = voeux.MAX - mine.length;
  $view.innerHTML = `${head}${zoned && d.lecture ? tiers(upZonesHtml(d.lecture, d.voeux, prof)) : ""}<div class="card print-flow"><h2>${fmt(d.voeux.length)} formation${d.voeux.length > 1 ? "s" : ""}</h2>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Formation</th>${zoned ? "<th>Zone pour ce profil</th>" : isReo(prof) ? `<th class="num">Propositions reçues hors terminale</th>` : ""}<th class="num">${TOUS_HEAD}</th>${zoned ? `<th class="num">${esc(listeFigHead)}</th>` : ""}</tr>${rows}</table></div>
    ${lpsListe(d.voeux) ? `<p class="small">${lpsListe(d.voeux)}</p>` : ""}${tousNote(d.voeux)}<p class="muted small">Des parts d'admis des campagnes passées, pas des chances d'admission. Les vœux Parcoursup ne sont pas classés : l'ordre de la liste ne veut rien dire.</p>
    ${zoned ? tiers(zoneLegend()) : ""}
    <div class="toolbar no-print">${fresh.length && room <= 0 ? `<span class="small muted">Votre liste contient déjà ${voeux.MAX} formations : retirez-en une pour en ajouter.</span>` : fresh.length ? `<button type="button" id="liste-add">Ajouter ${fmt(Math.min(fresh.length, Math.max(room, 0)))} formation${Math.min(fresh.length, Math.max(room, 0)) > 1 ? "s" : ""} à ma liste</button>` : `<span class="small muted">Toutes ces formations sont déjà dans votre liste.</span>`}
      <button type="button" id="liste-print">Imprimer</button></div>
    ${cache ? `<p class="no-print"><label class="small"><input type="checkbox" id="liste-moy"> Imprimer aussi ${aCocher(moy, rat, "la")}</label></p>${rat ? RATTRAPAGE_NOTE : ""}` : ""}
    ${fresh.length && room < fresh.length ? `<p class="small muted no-print">Votre liste en contient déjà ${fmt(mine.length)} : ${voeux.MAX} formations au maximum, ${fmt(fresh.length - Math.max(room, 0))} formation${fresh.length - Math.max(room, 0) > 1 ? "s ne seront pas ajoutées" : " ne sera pas ajoutée"}.</p>` : ""}
    <p class="small muted no-print" id="liste-msg" aria-live="polite"></p></div>`;
  const add = document.getElementById("liste-add");
  if (add) add.onclick = () => {                    // adds the missing codes, never replaces the student's own list or profile
    let n = 0;
    for (const c of fresh) if (voeux.add(c)) n++;
    voeux.render();
    add.disabled = true;
    document.getElementById("liste-msg").innerHTML = `${fmt(n)} formation${n > 1 ? "s" : ""} ajoutée${n > 1 ? "s" : ""}. <a href="#/voeux">Voir ma liste</a>`;
  };
  // audit 8 seventh pass (M. Dubois): the folded legend printed alone on a second page: it is opened for the print
  const tic = document.getElementById("liste-moy");
  if (tic) tic.onchange = () => { document.getElementById("liste-papier").innerHTML = tic.checked ? who : papier; };
  document.getElementById("liste-print").onclick = () => { document.querySelectorAll("#view .zone-legend").forEach((x) => { x.open = true; }); window.print(); };
}

const LISTE_TIERS = [["vos deux spécialités", "ses deux spécialités"], ["Vos deux spécialités", "Ses deux spécialités"], ["de votre bac", "de son bac"],
  ["votre bac", "son bac"], ["Votre bac", "Son bac"], ["votre série", "sa série"], ["votre spécialité", "sa spécialité"], ["Votre spécialité", "Sa spécialité"],
  ["votre professeur principal", "son professeur principal"], ["votre mention", "sa mention"], ["votre profil", "son profil"], ["votre moyenne", "sa moyenne"], ["dont la vôtre", "dont la sienne"]];
// ---- PR 17 (owner, 2026-11-27): « Transférer sur mon autre appareil ». The SAME person moves her list and her profile: the link
// carries the list's codes and the profile, the average INCLUDED (the owner's exception to « a shared list never carries the
// average »), never the académie, the lycée, the town, the « boursier » box or the drafts. Everything after "#": never sent to a
// server, nothing stored. The other device replaces its list and profile only after a second click; its académie, lycée and town stay.
const TRANSFER_KEYS = { s: "serie", a: "spe1", b: "spe2", m: "mention", n: "moyenne", t: "statut", v: "voie", x: "maths_expertes" };
const TRANSFER_MAX = 2048;                                               // a longer link is not read
function transferLink(ids, prof, app, pis) {
  const q = new URLSearchParams();
  if (ids.length) q.set("l", ids.join(","));
  if (app && app.length) q.set("p", app.join(","));                    // PR 18: the separate apprenticeship list
  if (pis && pis.length) q.set("i", pis.join("."));                    // PR 6.2: the kept diplomas, as their short codes
  if (prof) {
    if (isReo(prof)) q.set("t", "r");
    else {
      const p = vxProfile(prof);
      q.set("s", p.serie); q.set("m", p.mention);
      if (p.moyenne !== null) q.set("n", String(p.moyenne));
      if (p.serie === "bg") {
        if (p.spe1 && p.spe2) { q.set("a", p.spe1); q.set("b", p.spe2); }   // never a default pair (R2)
        if (p.maths_expertes) q.set("x", "1");
      } else if (p.voie && p.voie !== "autre") q.set("v", p.voie);         // « autre » (not in the list) never travels
    }
  }
  return `${location.origin}${location.pathname === "/" ? "/" : location.pathname}#/transfert/${q.toString()}`;
}
function transferRead(raw) {
  const s = String(raw || "");
  if (!s || s.length > TRANSFER_MAX) return null;
  const q = new URLSearchParams(s), p = {}, notes = [];
  for (const [k, f] of Object.entries(TRANSFER_KEYS)) { const v = q.get(k); if (v && v.length <= SHARE_VAL_MAX) p[f] = v; }
  const ids = shareCodes(q.get("l") || ""), app = shareCodes(q.get("p") || "", voeuxApp.MAX), pis = pistesPropres((q.get("i") || "").split("."), pistes.MAX);
  let prof = null;
  if (p.statut === "r") prof = vxProfile({ statut: "reorientation" });
  else if (["bg", "bt", "bp"].includes(p.serie) && (MENTION_CODES.includes(p.mention) || validMoyenne(p.moyenne) !== null)) {
    const out = { serie: p.serie, statut: "terminale" };
    if (MENTION_CODES.includes(p.mention)) out.mention = p.mention;
    if (p.moyenne !== undefined) {
      const m = validMoyenne(p.moyenne);
      if (m !== null) out.moyenne = m; else notes.push("La moyenne du lien n'a pas pu être lue : elle n'est pas reprise.");
    }
    if (p.serie === "bg") {
      const codes = JV && JV.specialties ? new Set(JV.specialties.map((x) => x.code)) : null;
      if (!(codes && codes.has(p.spe1) && codes.has(p.spe2) && p.spe1 !== p.spe2)) {
        // no pair, no bac général profile (Codex): the pages would read it with a default pair the student never chose
        notes.push("Les spécialités du lien n'ont pas pu être vérifiées : le profil n'est pas repris. Indiquez-le dans « Mon profil ».");
        return ids.length || app.length || pis.length ? { ids, app, pis, prof: null, notes } : null;
      }
      out.spe1 = p.spe1; out.spe2 = p.spe2;
      out.maths_expertes = p.maths_expertes === "1";
    } else if (p.voie) {
      const route = JV && JV.voies && (JV.voies[p.serie] || []).find((x) => x.code === p.voie);
      if (route) { out.voie = route.code; out.voie_label = route.label; }
      else notes.push("La voie du bac du lien n'a pas pu être lue : choisissez-la dans « Mon profil ».");
    }
    prof = vxProfile(out);                                              // an average always sets its band (R5)
  } else if (Object.keys(p).length) notes.push("Le profil du lien n'a pas pu être lu : il n'est pas repris.");
  return ids.length || app.length || pis.length || prof ? { ids, app, pis, prof, notes } : null;
}
// what the other device keeps of its own profile: the académie, the lycée, the « boursier » box (never in the link)
function transferProfile(prof, local) {
  const l = local && typeof local === "object" && !Array.isArray(local) ? local : {};
  const keep = {};
  for (const k of ["academie", "lycee", "boursier"]) if (l[k] !== undefined && l[k] !== null && l[k] !== "") keep[k] = l[k];
  return { ...prof, ...keep };
}
function transferApply(t, mode) {
  const app = t.app || [], pis = t.pis || [];
  let np = 0;
  for (const k of pis) if (!pistes.has(k) && pistes.add(k)) np++;      // always added to this device's own, never erased by a link
  const refus = pis.filter((k) => !pistes.has(k)).length;               // past the limit (or a browser that refuses): said on the page
  if (mode === "add") {
    let n = 0;
    for (const c of t.ids) if (voeux.add(c)) n++;
    for (const c of app) if (voeuxApp.add(c)) n++;
    return { list: n, profile: false, pistes: np, refus };
  }
  if (!t.ids.length && !app.length && !t.prof) return { list: 0, profile: false, pistes: np, refus };      // pistes alone: this device's list and profile stay
  voeux.set(t.ids.slice(0, voeux.MAX));
  voeuxApp.set(app.slice(0, voeuxApp.MAX));
  if (t.prof) store.set("profile", transferProfile(t.prof, store.get("profile", null)));
  voeux.render();
  return { list: t.ids.length + app.length, profile: !!t.prof, pistes: np, refus };
}
let qrLoad = null;
function loadQr() {                                                     // static/vendor/qrcode (MIT), loaded on demand only
  qrLoad = qrLoad || new Promise((ok, ko) => {
    if (typeof qrcode === "function") { ok(); return; }
    const el = document.createElement("script");
    el.src = "/static/vendor/qrcode/qrcode.js"; el.onload = () => ok(); el.onerror = () => { qrLoad = null; ko(new Error("QR code indisponible")); };
    document.head.appendChild(el);
  });
  return qrLoad;
}
function qrMatrix(text) {                                               // rows of 0/1, error correction M (red team TF3 re-encodes it)
  const qr = qrcode(0, "M");
  qr.addData(text, "Byte");
  qr.make();
  const n = qr.getModuleCount(), rows = [];
  for (let r = 0; r < n; r++) { const row = []; for (let c = 0; c < n; c++) row.push(qr.isDark(r, c) ? 1 : 0); rows.push(row); }
  return rows;
}
function qrSvg(text, label) {                                           // black on white whatever the theme: a phone must read it
  const m = qrMatrix(text), n = m.length, q = 4;
  let d = "";
  m.forEach((row, r) => row.forEach((v, c) => { if (v) d += `M${c + q} ${r + q}h1v1h-1z`; }));
  return `<svg class="qr" viewBox="0 0 ${n + 2 * q} ${n + 2 * q}" role="img" aria-label="${esc(label)}" shape-rendering="crispEdges"><rect class="qr-bg" width="100%" height="100%"/><path class="qr-ink" d="${d}"/></svg>`;
}
function transferCard() {
  const ids = voeux.get(), app = voeuxApp.get(), prof = store.get("profile", null), pis = pistes.get();
  if (!ids.length && !app.length && !prof && !pis.length) return "";
  const hasProf = !!prof && typeof prof === "object" && !Array.isArray(prof);
  const what = [ids.length ? `vos ${fmt(ids.length)} formation${ids.length > 1 ? "s" : ""}` : "", app.length ? `vos ${fmt(app.length)} vœu${app.length > 1 ? "x" : ""} en apprentissage` : "", pis.length ? `vos ${fmt(pis.length)} piste${pis.length > 1 ? "s" : ""} à discuter` : "", hasProf ? (isReo(prof) ? "votre situation" : "votre profil, moyenne comprise") : ""].filter(Boolean).join(" et ");
  return `<details class="card no-print vx-fold" id="vx-transfer"><summary><h2>Transférer sur mon autre appareil</h2></summary>
    <p class="small">Pour retrouver votre liste et votre profil sur votre téléphone ou sur un autre ordinateur, ouvrez ce lien sur l'autre appareil, ou scannez le QR code avec lui. Le lien contient ${what}. Il ne contient ni votre académie, ni votre lycée, ni votre ville : indiquez-les à nouveau dans « Mon profil ».</p>
    <p class="small"><strong>Ce lien est pour vous seul</strong>${hasProf && !isReo(prof) ? " : il contient votre moyenne" : ""}. Pour montrer votre liste à un proche, utilisez plutôt « Partager ou imprimer ma liste ».</p>
    <div class="share-row"><input id="tr-url" type="text" readonly aria-label="Lien de transfert vers mon autre appareil" value="">
      <button type="button" id="tr-copy">Copier le lien de transfert</button><button type="button" id="tr-qr">Afficher le QR code</button></div>
    <div id="tr-qrbox" class="qr-box"></div>
    <p class="small muted" id="tr-msg" aria-live="polite"></p>
    <p class="small muted">Le lien n'est jamais envoyé au serveur : tout se passe après le « # », dans vos navigateurs, et rien n'est enregistré. Vos brouillons de projets motivés restent sur cet appareil.</p></details>`;
}
// the transfer link of the lists and profile as they are NOW (Codex, PR 18: a removal on the page must not travel back); a QR code
// drawn for an older link is removed and can be drawn again
function transferRefresh() {
  const url = document.getElementById("tr-url");
  if (!url) return;
  const prof = store.get("profile", null);
  const link = transferLink(voeux.get(), prof && typeof prof === "object" && !Array.isArray(prof) ? prof : null, voeuxApp.get(), pistes.get());
  if (url.value === link) return;
  url.value = link;
  const box = document.getElementById("tr-qrbox"), btn = document.getElementById("tr-qr");
  if (box) box.innerHTML = "";
  if (btn) btn.disabled = false;
}
function bindTransfer() {
  const url = document.getElementById("tr-url"), msg = document.getElementById("tr-msg");
  if (!url) return;
  transferRefresh();
  document.getElementById("tr-copy").onclick = () => {
    transferRefresh();                                                  // Codex (PR 18): the lists as they are now
    const done = () => { msg.textContent = "Lien copié : ouvrez-le sur votre autre appareil."; };
    const manual = () => { url.focus(); url.select(); msg.textContent = "Copiez le lien sélectionné."; };
    try { navigator.clipboard.writeText(url.value).then(done, manual); } catch (_) { manual(); }
  };
  const btn = document.getElementById("tr-qr"), box = document.getElementById("tr-qrbox");
  btn.onclick = async () => {
    transferRefresh();
    btn.disabled = true;
    try {
      await loadQr();
      if (!box.isConnected) return;                                     // the student left the page meanwhile
      box.innerHTML = `${qrSvg(url.value, "QR code du lien de transfert")}<p class="small muted">Scannez-le avec l'appareil photo de votre téléphone.</p>`;
    } catch (e) { if (box.isConnected) msg.textContent = "Le QR code n'a pas pu s'afficher : copiez le lien."; btn.disabled = false; }
  };
}
// sprint 13.5: what a transfer link says, kept in this tab from its reading to its installation: a phone may load the tab again on its own
// (memory short, back from another app) when the school computer, and its QR code, are already erased. Gone from the tab's storage once installed or left (`route`)
const transfertGarde = (cle, raw) => { try { if (raw) sessionStorage.setItem("transfertLu", JSON.stringify([cle, raw])); else sessionStorage.removeItem("transfertLu"); } catch (_) { /* storage blocked */ } };
const transfertRelu = (cle) => { try { const [k, raw] = JSON.parse(sessionStorage.getItem("transfertLu")); return cle && k === cle ? String(raw) : ""; } catch (_) { return ""; } };
async function viewTransfert(raw) {
  // sprint 13.5: the link holds the average. It leaves the address as soon as it is read, installed or not: « Annuler », « Précédent » and the
  // history of this tab no longer show it. What it says stays in this tab's storage (`transfertGarde`) and in the
  // memory of the page (`listesLues`): once left uninstalled, « Précédent » reads it again until the tab is closed, loaded again or erased
  const cle = raw ? Math.random().toString(36).slice(2) : history.state && history.state.transfert;
  if (raw) { try { history.replaceState({ ...(history.state || {}), transfert: cle }, "", "#/transfert"); } catch (_) { /* old browser */ } }
  else raw = listesLues.get(cle) || transfertRelu(cle);
  if (raw) { listesLues.set(cle, raw); transfertGarde(cle, raw); }
  const marker = `transfert:${raw}`;
  $view.dataset.rendered = marker;                                      // before any await (navigation races)
  $view.innerHTML = `<div class="card"><h1>Transfert depuis un autre appareil</h1><p class="muted small">Lecture du lien…</p></div>`;
  if (!JV) JV = await api("/api/journey/vocab").catch(() => null);      // the vocabulary validates the link's pair and route
  if ($view.dataset.rendered !== marker) return;                        // the student left meanwhile
  const t = transferRead(raw);
  const head = `<div class="card"><h1>Transfert depuis un autre appareil</h1>`;
  if (!raw) { $view.innerHTML = `${head}<p>Le contenu du lien n'est plus dans cette page. S'il n'est pas encore sur cet appareil, ouvrez de nouveau le lien, ou scannez de nouveau le QR code de votre autre appareil.</p>${voeux.get().length || voeuxApp.get().length ? '<p><a class="btnlink" href="#/voeux">Voir ma liste</a></p>' : ""}</div>`; return; }
  if (!t) { listesLues.delete(cle); transfertGarde(); $view.innerHTML = `${head}<p class="warn">Ce lien ne contient ni formation ni profil lisible. Copiez-le à nouveau depuis « Mes vœux » sur votre autre appareil.</p></div>`; return; }
  const mine = voeux.get(), mineApp = voeuxApp.get(), local = store.get("profile", null), hasLocal = !!local && typeof local === "object" && !Array.isArray(local);
  const nApp = (x) => (x.length ? ` et ${fmt(x.length)} vœu${x.length > 1 ? "x" : ""} en apprentissage` : "");
  const line = (p) => (p ? profileLine(p, p.serie) : "aucun profil");
  const notes = t.notes.map((n) => `<p class="warn small">${esc(n)}</p>`).join("");
  const seules = !t.ids.length && !t.app.length && !t.prof;             // a link of pistes only: added, nothing to replace
  const replaces = !seules && (mine.length || mineApp.length || hasLocal);
  const draw = (step, done) => {
    if ($view.dataset.rendered !== marker) return;
    $view.innerHTML = `${head}
      <p>Ce lien vient de votre autre appareil. Il contient ${t.ids.length ? `<strong>${fmt(t.ids.length)} formation${t.ids.length > 1 ? "s" : ""}</strong>` : "aucune formation"}${nApp(t.app)}${t.pis.length ? `, ${fmt(t.pis.length)} piste${t.pis.length > 1 ? "s" : ""} à discuter (ajoutée${t.pis.length > 1 ? "s" : ""} à celles de cet appareil)` : ""}, et ${t.prof ? `ce profil : <strong>${line(t.prof)}</strong>` : "aucun profil"}.</p>
      ${notes}
      <p class="small">Sur cet appareil : ${fmt(mine.length)} formation${mine.length > 1 ? "s" : ""}${nApp(mineApp)}, et ${hasLocal ? `ce profil : ${line(vxProfile(local))}` : "aucun profil"}.${hasLocal && local.academie ? " Votre académie, votre lycée et votre ville restent ceux de cet appareil." : ""}</p>
      ${done ? `<p class="info" id="tf-fait" role="status" tabindex="-1">${done}</p><p class="toolbar">${seules ? '<a class="btnlink" href="#/interets">Voir mes pistes</a>' : '<a class="btnlink" href="#/voeux">Voir ma liste</a><a href="#/profil">Vérifier mon profil</a>'}</p>`
        : `<p class="small"><strong>Le contenu du lien n'est pas encore enregistré sur cet appareil.</strong> Choisissez ci-dessous avant de quitter cette page ou d'effacer l'autre appareil.</p>` + (step === "confirm" ? `<p class="toolbar"><span class="small">Remplacer la liste${t.prof ? " et le profil" : ""} de cet appareil par ceux du lien ?</span><button type="button" id="tf-yes">Oui, remplacer</button><button type="button" id="tf-no">Annuler</button></p>`
        : `<p class="toolbar"><button type="button" id="tf-install">${seules ? `Ajouter ${t.pis.length > 1 ? "ces pistes" : "cette piste"}` : replaces ? "Remplacer par le contenu du lien" : "Installer sur cet appareil"}</button>${(t.ids.length || t.app.length) && (mine.length || mineApp.length || hasLocal) ? '<button type="button" id="tf-add">Ajouter seulement les formations à ma liste</button>' : ""}</p>`)}
      <p class="small muted">Rien n'a été envoyé au serveur : le contenu du lien est lu dans ce navigateur. Il est déjà retiré de la barre d'adresse. Les brouillons de projets de formation motivés ne voyagent pas dans ce lien : pensez à les copier ou les télécharger depuis <a href="#/projet">« Projets motivés »</a>.</p></div>`;
    const finish = (r) => {
      listesLues.delete(cle); transfertGarde();
      const dits = [r.list || !r.pistes ? `${fmt(r.list)} formation${r.list > 1 ? "s" : ""}` : "", r.pistes ? `${fmt(r.pistes)} piste${r.pistes > 1 ? "s" : ""}` : "", r.profile ? "votre profil" : ""].filter(Boolean);
      const plein = !r.refus ? "" : ` ${fmt(r.refus)} piste${r.refus > 1 ? "s n'ont" : " n'a"} pas été ajoutée${r.refus > 1 ? "s" : ""}${pistes.get().length >= pistes.MAX ? ` : ${pistes.MAX} au maximum. Retirez-en une pour en garder une autre` : ""}.`;
      draw(null, (seules && !r.pistes ? (r.refus ? "" : "Ces pistes étaient déjà sur cet appareil.")
        : `${dits.join(", ").replace(/, ([^,]*)$/, " et $1")} ${dits.length > 1 || r.list > 1 || r.pistes > 1 ? "sont" : "est"} maintenant sur cet appareil.`) + (seules && !r.pistes ? plein.trim() : plein));
      document.getElementById("tf-fait")?.focus();      // the button pressed is gone: the keyboard goes on from the answer
    };
    const inst = document.getElementById("tf-install");
    if (inst) inst.onclick = () => { if (replaces) { draw("confirm"); document.getElementById("tf-no")?.focus(); } else finish(transferApply(t, "replace")); };
    const yes = document.getElementById("tf-yes");
    if (yes) yes.onclick = () => finish(transferApply(t, "replace"));
    const no = document.getElementById("tf-no");
    if (no) no.onclick = () => { draw(); document.getElementById("tf-install")?.focus(); };
    const add = document.getElementById("tf-add");
    if (add) add.onclick = () => finish(transferApply(t, "add"));
  };
  draw();
}

// ---- PR 17 (owner, 2026-11-27): the teacher's kit for a one-hour class session. Our own words, no figure; the site's address as a
// QR code (drawn in the browser); the students' sheet prints on its own page. Nothing is asked about a student.
// PR T8 (owner, 2026-12-03): one session per period of the official calendar, chosen by `kitPhase` (the verified dates only; an
// unread date = the first session, said) and changeable by the teacher. Each session: one hour, our own words, no figure; the
// students' sheet = the site's address as a QR code, the session's THREE actions and a short check list, on one printed page.
// PR T9: the public /kit page (kit.py) reads KIT_INTRO, KIT_SESSIONS and KIT_ORDER from THIS file: keep them plain literals
// (objects, arrays, double-quoted strings, bare keys), the one source of the app's kit and of the server page
const KIT_INTRO = "Ce kit propose une séance de 45 minutes, plus 5 en option, pour aider une classe à préparer ses vœux Parcoursup avec SupCompass. Il suffit d'une salle informatique ou des téléphones des élèves, et d'un vidéoprojecteur pour vous. MonProjetSup aide à trouver des idées, SupCompass à relire sa liste, et Parcoursup sert à candidater.";
const KIT_SESSIONS = {
  decouvrir: {
    titre: "Avant l'ouverture des vœux", quand: "de l'ouverture de la carte des formations à l'inscription sur Parcoursup",
    steps: [
      ["5 min", "Présenter le site", "SupCompass lit les chiffres officiels de Parcoursup. Il montre où se situaient les admis des années passées : des repères, jamais des chances d'admission. Il ne crée pas de compte."],
      ["5 min", "Créer son profil", "Chaque élève ouvre « Mon profil » et indique son bac, ses deux spécialités ou sa voie, et sa mention visée (ou « Je me réoriente » hors terminale). La moyenne est facultative et reste dans son navigateur. Sur un ordinateur de la salle, il ouvre d'abord le lien de classe."],
      ["15 min", "Explorer et choisir", "Les élèves cherchent des formations par mot, par ville ou sur la carte. Pas d'idée ? La page « Je ne sais pas quoi faire » part des centres d'intérêt : l'élève garde trois diplômes avec « Garder cette piste ». MonProjetSup en propose d'autres. Chacun en ajoute trois à cinq à « Mes vœux » et ouvre la fiche de chacune."],
      ["10 min", "Lire sa liste", "Dans « Mes vœux », chacun regarde ses zones. La liste contient-elle au moins un vœu de sécurité solide ? Hors terminale, le site n'affiche pas de zone : expliquez ce que mesure un taux d'accès. L'élève vérifie une piste réalisable et les frais. La carte « Avant de confirmer » rappelle les dates à ne pas manquer."],
      ["5 min", "Préparer la suite", "Chacun note les portes ouvertes de sa liste et les ajoute à son agenda. Il repère les attendus de chaque formation pour son projet motivé."],
      ["5 min en option", "Répondre aux questions", "S'il reste du temps : projetez la liste d'un élève inventé (lien en haut du kit en ligne) et faites expliquer une zone par la classe."],
      ["5 min", "Emporter sa liste et effacer le poste", "Le profil et la liste de l'élève ne sont enregistrés sur aucun serveur. Pour retrouver sa liste chez soi, l'élève utilise « Transférer sur mon autre appareil ». Pour la montrer à sa famille ou à son professeur principal, « Partager ou imprimer ma liste ». Sur un ordinateur partagé, il clique enfin sur « Fin de séance : tout effacer maintenant » dans « Mon profil » et ferme l'onglet."],
    ],
    actions: ["Remplir « Mon profil » (sur un ordinateur de la salle, ouvrir d'abord le lien de classe)", "Mettre quelques formations dans « Mes vœux », dont au moins un vœu de sécurité solide, ou en parler avec mon professeur principal", "Noter les portes ouvertes de ma liste"],
    check: ["Mon profil est rempli", "Ma liste contient au moins un vœu de sécurité solide, ou j'en ai parlé avec mon professeur principal",
      "Pas encore de formation : j'ai gardé trois pistes et je les ai imprimées", "J'ai ouvert la fiche Parcoursup de chaque formation",
      "J'ai noté les portes ouvertes de ma liste", "J'ai transféré ou partagé ma liste. Sur un ordinateur partagé, j'ai tout effacé puis fermé l'onglet."],
    lignes: ["La formation que je veux le plus :", "Mon vœu de sécurité solide, ou « à trouver » :", "Ma question pour mon professeur principal :"],
  },
  voeux: {
    titre: "Pendant la saisie des vœux", quand: "de l'ouverture des inscriptions au dernier jour pour formuler ses vœux",
    steps: [
      ["5 min", "Rappeler le cadre", "Les vœux se formulent sur Parcoursup, pas sur SupCompass. Le site aide à relire sa liste : des repères, jamais des chances d'admission. Sur un ordinateur de la salle, chaque élève ouvre d'abord le lien de classe."],
      ["5 min", "Vérifier son profil", "Chaque élève relit « Mon profil » : son bac, ses spécialités ou sa voie, sa mention visée (ou « Je me réoriente » hors terminale). Une erreur change la lecture de toute sa liste."],
      ["15 min", "Relire sa liste", "Dans « Mes vœux », chacun regarde ses zones. Sans vœu de sécurité solide, « Compléter ma liste » propose des formations de la même filière. Hors terminale, expliquez ce que mesure un taux d'accès. L'élève compare les attendus et les frais."],
      ["10 min", "Lire les fiches", "Pour chaque vœu, l'élève ouvre la fiche Parcoursup : attendus, frais, lieu, critères du jury. La fiche fait foi."],
      ["5 min", "Commencer ses projets motivés", "La page « Préparer mes projets de formation motivés » rassemble les attendus et les critères de chaque vœu. L'élève écrit lui-même son texte."],
      ["5 min en option", "Répondre aux questions", "S'il reste du temps : projetez la liste d'un élève inventé (lien en haut du kit en ligne) et faites expliquer une zone par la classe."],
      ["5 min", "Emporter sa liste et effacer le poste", "Le profil et la liste de l'élève ne sont enregistrés sur aucun serveur. Pour retrouver sa liste chez soi, l'élève utilise « Transférer sur mon autre appareil ». Pour la montrer à sa famille ou à son professeur principal, « Partager ou imprimer ma liste ». Sur un ordinateur partagé, il clique sur « Fin de séance : tout effacer maintenant » dans « Mon profil » et ferme l'onglet."],
    ],
    actions: [
      "Sur un ordinateur de la salle, ouvrir le lien de classe. Puis relire « Mon profil ».",
      "Garder un vœu de sécurité solide dans « Mes vœux » (ou en parler au professeur principal). Hors terminale, vérifier une piste réalisable.",
      "Formuler mes vœux sur Parcoursup avant le dernier jour. Tout effacer en partant d'un poste partagé.",
    ],
    check: [
      "Mon profil est juste. En salle informatique, j'ai ouvert le lien de classe.",
      "En terminale, j'ai un vœu de sécurité solide (ou j'en ai parlé au professeur principal). Hors terminale, j'ai vérifié une piste réalisable.",
      "J'ai lu la fiche Parcoursup de chaque vœu",
      "J'ai commencé mes projets motivés",
      "J'ai transféré ou partagé ma liste. Sur un ordinateur partagé, j'ai tout effacé puis fermé l'onglet.",
    ],
    lignes: ["La formation que je veux le plus :", "Mon vœu de sécurité solide, ou « à trouver » :", "Ma question pour mon professeur principal :"],
  },
  confirmer: {
    titre: "Avant la confirmation des vœux", quand: "du dernier jour pour formuler ses vœux au dernier jour pour les confirmer",
    steps: [
      ["5 min", "Rappeler la date", "Chaque vœu se confirme sur Parcoursup, avant la date du calendrier officiel. La carte « Avant de confirmer » de « Mes vœux » la rappelle. Sur un ordinateur de la salle, chacun ouvre d'abord le lien de classe."],
      ["10 min", "Relire sa liste", "Dans « Mes vœux », chacun relit ses zones et les règles de la liste. Il vérifie qu'il garde au moins un vœu de sécurité solide (ou une piste réalisable vérifiée hors terminale). Hors terminale, expliquez ce que mesure un taux d'accès."],
      ["10 min", "Relire ses projets motivés", "La page « Préparer mes projets de formation motivés » rappelle les attendus de chaque vœu. L'élève relit son texte, qu'il a écrit lui-même, et note ce qu'il finira chez lui."],
      ["10 min", "Vérifier son dossier", "Sur Parcoursup, l'élève vérifie les pièces demandées par chaque formation. La fiche de la formation fait foi."],
      ["5 min", "Noter la suite", "L'élève ajoute les dates du calendrier à son agenda. Il lit la page « Après le 1er juin » : elle explique les réponses."],
      ["5 min en option", "Répondre aux questions", "S'il reste du temps : projetez la liste d'un élève inventé (lien en haut du kit en ligne) et faites expliquer une zone par la classe."],
      ["5 min", "Emporter sa liste et effacer le poste", "Le profil et la liste de l'élève ne sont enregistrés sur aucun serveur. Pour retrouver sa liste chez soi, l'élève utilise « Transférer sur mon autre appareil ». Pour la montrer à sa famille ou à son professeur principal, « Partager ou imprimer ma liste ». Sur un ordinateur partagé, il clique sur « Fin de séance : tout effacer maintenant » dans « Mon profil » et ferme l'onglet."],
    ],
    actions: [
      "En salle informatique, ouvrir le lien de classe. Puis relire « Mes vœux » et la carte « Avant de confirmer ».",
      "Finir mes projets motivés",
      "Confirmer chaque vœu sur Parcoursup avant le dernier jour. Tout effacer sur un ordinateur partagé.",
    ],
    check: [
      "En terminale, j'ai un vœu de sécurité solide (ou j'en ai parlé au professeur principal). Hors terminale, j'ai vérifié une piste réalisable.",
      "Mes projets motivés sont relus",
      "Mon dossier Parcoursup est complet",
      "Chaque vœu est confirmé sur Parcoursup",
      "J'ai noté les dates des réponses dans mon agenda. Sur un ordinateur partagé, j'ai tout effacé.",
    ],
    lignes: ["Les vœux que je confirme :", "Ce qu'il me reste à finir (projet motivé, pièces du dossier) :", "Ma question pour mon professeur principal :"],
  },
  reponses: {
    titre: "Pendant les réponses", quand: "après la confirmation des vœux, jusqu'à la fin de la phase complémentaire",
    steps: [
      ["5 min", "Rappeler le cadre", "Les réponses arrivent sur Parcoursup, au fur et à mesure. SupCompass ne connaît pas le dossier de l'élève et ne demande jamais son rang."],
      ["10 min", "Comprendre les réponses", "La page « Après le 1er juin » cite les textes officiels : ce que veut dire chaque réponse, et les délais pour répondre."],
      ["10 min", "Lire une liste d'attente", "« Comprendre l'appel » montre jusqu'où les listes ont été appelées les années passées. C'est le passé, jamais une chance pour cette année."],
      ["10 min", "Connaître la phase complémentaire", "Sans proposition, un élève peut formuler de nouveaux vœux dans des formations qui ont encore des places. La liste officielle est sur Parcoursup."],
      ["5 min", "Savoir à qui parler", "La page « Se faire aider » donne les services officiels à contacter."],
      ["5 min", "Noter les délais", "Chacun ajoute les dates du calendrier à son agenda. Les délais pour répondre sont affichés sur Parcoursup : il les note aussi."],
      ["5 min en option", "Répondre aux questions", "S'il reste du temps : projetez la liste d'un élève inventé (lien en haut du kit en ligne) et faites expliquer une zone par la classe."],
    ],
    actions: ["Répondre à chaque proposition dans les délais affichés sur Parcoursup", "Lire la page « Après le 1er juin »", "Sans proposition, regarder la phase complémentaire"],
    check: ["Je sais où lire mes réponses", "Je connais mes délais pour répondre", "Je sais ce qu'est la phase complémentaire",
      "Je sais à qui demander de l'aide", "Les dates sont dans mon agenda"],
    lignes: ["Ma proposition, ou « en attente » :", "Mon dernier jour pour répondre :", "Ma question pour mon professeur principal :"],
  },
};
// audit 8 fifth pass (teacher m1: the public /kit left them out): ONE list for the app's kit and kit.py's /kit page
const KIT_VIGILANCE = [
  "Une zone n'est jamais une chance d'admission : le jury lit tout le dossier, et chaque année est différente.",
  "La fiche de la formation sur Parcoursup fait foi, comme le calendrier officiel.",
  "Un élève qui n'est plus en terminale passe par « Je me réoriente » : le site ne lui montre pas de zone.",
  "Pour un bac professionnel sans mention, une sécurité solide est rare dans la plupart des filières : l'alerte « aucune sécurité » peut rester affichée. C'est un sujet à reprendre avec l'élève, pas une erreur de sa liste.",
  "Le lien de classe est pour les ordinateurs de la salle, pas pour les téléphones : la liste s'efface quand l'onglet se ferme. En fin de séance, chaque élève transfère sa liste, clique sur « Fin de séance : tout effacer maintenant » dans « Mon profil », puis ferme l'onglet.",
  "Aucune page ne demande de nom ou de rang. La moyenne visée est facultative dans « Mon profil » et n'est jamais envoyée au site. Deux liens peuvent la contenir : « Transférer sur mon autre appareil », pour l'élève seul, et le lien de partage de la liste, seulement si l'élève coche « Joindre aussi ma moyenne ». Un lien ne passe pas par le serveur.",
];
// sprint 6 (PR 6.1, audit 13: « the kit has never met a class »): before, how to read one line aloud, after, and five lines for the school
const KIT_AVANT = [
  "Faites la séance une fois vous-même, avec le profil d'un élève inventé.",
  "Ouvrez le site sur un poste de la salle : le réseau de l'établissement peut bloquer certaines adresses.",
  "Préparez deux adresses à projeter ou à écrire au tableau. Pour les téléphones : l'adresse du site. Pour les ordinateurs de la salle : le lien de classe (l'adresse du site suivie de « #/classe »).",
  "Imprimez une fiche élève par personne.",
  "Jusqu'à la confirmation des vœux, demandez aux élèves de venir avec leur mention visée et deux ou trois idées, même vagues.",
];
const KIT_LIRE = [
  ["La zone", "Vœu de sécurité, cible ou ambitieux : elle résume les résultats passés des candidats au même profil. C'est elle qu'on lit en premier."],
  ["La fiabilité", "Forte, moyenne ou faible : elle baisse quand peu d'élèves de ce bac y sont entrés, quand le taux est trop près d'une limite, ou quand les chiffres récents hésitent. Une sécurité n'est solide qu'avec une fiabilité forte."],
  ["Le chiffre du profil", "C'est la part des candidats du même bac, ou de la même spécialité, qui pouvaient recevoir une proposition. Sa source est écrite à côté. Le taux « tous candidats » mélange tous les bacs. Il ne sert à la zone que si aucun chiffre récent n'existe pour ce bac, ou s'il montre que l'accès a baissé depuis."],
];
const KIT_APRES = [
  "Relevez les trois lignes écrites au bas des fiches élève : elles disent où chacun en est. Le nom s'écrit sur le papier, jamais sur le site.",
  "Revoyez d'abord les élèves sans vœu de sécurité solide et ceux qui n'ont aucune idée. Pendant les réponses, commencez par ceux qui n'ont pas de proposition.",
  "Vérifiez les postes de la salle : plus aucune liste ne doit s'ouvrir dans « Mes vœux ».",
  "Une phrase ou une page a gêné la classe ? Dites-le avec le formulaire de contact du site.",
];
const KIT_ETAB = [
  "Le site est gratuit, sans compte et sans publicité.",
  "Le profil et la liste de l'élève restent dans son navigateur. Avec le lien de classe, ils s'effacent quand l'onglet se ferme.",
  "Pour calculer les zones, le site reçoit le bac, les spécialités, la mention, l'académie et les numéros des formations, sans nom ni identifiant. Il ne les conserve pas.",
  "L'hébergeur, lui, peut garder brièvement l'adresse IP et l'adresse demandée. Celle-ci peut contenir le bac, les spécialités, la mention et l'académie, jamais la liste.",
  "Les visites sont comptées sans cookie et sans enregistrer d'adresse IP. Les recherches tapées sont comptées aussi.",
  "Le détail est dans la page « Confidentialité », l'éditeur et l'hébergeur dans les « Mentions légales ».",
];
// the official calendar 2027: « Pour réfléchir à vos vœux et estimer vos possibilités d'admission, consultez le “simulateur” des admissions sur la fiche formation »
const KIT_SIMULATEUR = "Parcoursup propose un « simulateur » des admissions sur la fiche de beaucoup de formations, mais pas pour tous les bacs. Il répond pour une formation ; SupCompass relit la liste entière. En cas d'écart, la fiche Parcoursup fait foi.";
const KIT_LISTES = [
  ["bac général, mathématiques et SES, mention assez bien", "#/liste/8279,39677,5310,35609/s=bg&m=ab&a=MATHS&b=SES"],
  ["bac professionnel, métiers de l'électricité, mention assez bien", "#/liste/7377,6794,6812,6956/s=bp&m=ab&v=metiers+de+l+electricite+et+de+ses+environnements+connectes"],
];
// sprint 13.4: the answer, in the teacher's part only (never on the pupil's sheet nor in the lists). The red team reads it again on the data (KC2)
const KIT_REPONSE = "dans la liste du bac professionnel, le BTS Électrotechnique du lycée Auguste Béhal, à Lens. Sa fiabilité est forte. Dans l'autre liste, la licence Économie de Saint-Étienne est un vœu de sécurité, mais son taux est trop près de la limite. Sa fiabilité est moyenne : elle n'est pas solide.";
const KIT_ORDER = ["decouvrir", "voeux", "confirmer", "reponses"];
// the session for today from the VERIFIED dates of the calendar: before the vœux open, until the last day to formulate them, until the
// last day to confirm them, then the answers; an unread date = null (the first session is shown and the page says so)
function kitPhase(d, today) {
  const get = (k) => ((d && d.evenements) || []).find((e) => e.key === k && e.verifie);
  const v = get("voeux"), f = get("fin_voeux"), c = get("confirmation");
  if (!v) return null;
  if (today < v.debut) return "decouvrir";
  const fin = f ? f.debut : v.fin;
  if (!fin) return null;
  if (today <= fin) return "voeux";
  if (!c) return null;
  return today <= c.debut ? "confirmer" : "reponses";
}
// PR 17's session and its students' check list
const KIT_STEPS = KIT_SESSIONS.decouvrir.steps;
const KIT_CHECK = KIT_SESSIONS.decouvrir.check;
// sprint 13.4: two addresses, each with its use: a pupil who opened the class link on a phone lost the list
const kitAdresses = (site, qr = "") => `<ul class="kit-adresses"><li><strong>Sur un téléphone :</strong> <span>${esc(site)}</span>${qr}</li><li><strong>Sur un ordinateur de la salle :</strong> <span>${esc(site)}#/classe</span></li></ul>`;
// audit 11, PR 6: a list to project, of an invented student (bac général, maths and SES, mention assez bien): public formations of the
// académie de Lyon still on the map (red team TX4), no real student
async function viewKit(choix) {
  const marker = "kit";
  $view.dataset.rendered = marker;
  const site = `${location.origin}/`;
  let cal = null;
  try { cal = await calLoad(); } catch (_) { /* the kit works without the calendar: the first session, said */ }
  if ($view.dataset.rendered !== marker) return;
  const today = localIso(), auto = kitPhase(cal, today), key = KIT_SESSIONS[choix] ? choix : auto || "decouvrir", S = KIT_SESSIONS[key];
  const when = auto ? `D'après le calendrier officiel, la période actuelle est : <strong>${esc(KIT_SESSIONS[auto].titre.toLowerCase())}</strong>.`
    : "Les dates du calendrier officiel n'ont pas pu être lues : choisissez la séance qui correspond à la période.";
  const countdown = cal ? calLine(cal, today) : "";
  $view.innerHTML = `<div class="card print-flow"><h1>Kit pour une séance en classe</h1>
    <p>${esc(KIT_INTRO)}</p>
    <p>${when}</p>${countdown ? `<p class="small cal-next">${countdown}</p>` : ""}
    <div class="obs-pills kit-choix no-print" role="group" aria-label="Choisir la séance">${KIT_ORDER.map((k) => `<button type="button" data-kit="${k}" aria-pressed="${k === key}">${esc(KIT_SESSIONS[k].titre)}</button>`).join("")}</div>
    <div class="toolbar no-print"><a class="btnlink" href="#/classe">Démarrer sur ordinateur partagé</a><button type="button" id="kit-print">Imprimer le déroulé et la fiche élève</button><button type="button" id="kit-print-sheet">Imprimer la fiche élève seule</button><a href="#/accompagner">Accompagner un élève</a><a href="#/info/aide">Se faire aider</a></div>
    <p class="small no-print">À projeter pour expliquer les zones, deux listes d'élèves inventés : ${KIT_LISTES.map(([t, h]) => `<a href="${esc(h)}">${esc(t)}</a>`).join(" ; ")}. Pour un élève sans idée : <a href="#/interets">Je ne sais pas quoi faire</a>.</p>
    <div class="print-only kit-adresse"><div id="kit-qr-kit" class="qr-box"></div><p>Ce kit en ligne, avec les deux listes à projeter : <strong>${esc(site)}kit</strong></p></div></div>
  <section class="card print-flow"><h2>Avant la séance</h2><ul>${KIT_AVANT.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>${kitAdresses(site)}</section>
  <section class="card print-flow"><h2>${esc(S.titre)} : le déroulé, minute par minute</h2><p class="small muted">Pour la période ${esc(S.quand)}.</p><ol class="kit-steps">${S.steps.map(([d, t, x]) => `<li><strong>${esc(d)} · ${esc(t)}</strong><br>${esc(x)}</li>`).join("")}</ol></section>
  <section class="card print-flow"><h2>Lire une ligne de la liste en trois phrases</h2><p class="small">Projetez une des deux listes et prenez la première ligne. Puis demandez à la classe : une seule des deux listes a une sécurité solide. Laquelle, et pourquoi ?</p>
    <ol class="kit-lire">${KIT_LIRE.map(([t, x]) => `<li><strong>${esc(t)}.</strong> ${esc(x)}</li>`).join("")}</ol><p class="small"><strong>La réponse, pour vous :</strong> ${esc(KIT_REPONSE)}</p><p class="small">${esc(KIT_SIMULATEUR)}</p></section>
  <section class="card print-flow"><h2>Points de vigilance</h2><ul>${KIT_VIGILANCE.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></section>
  <section class="card print-flow"><h2>Après la séance</h2><ul>${KIT_APRES.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></section>
  <section class="card print-flow"><h2>Pour votre établissement</h2><ul>${KIT_ETAB.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
    <p class="small no-print"><a href="#/info/confidentialite">Confidentialité</a> · <a href="#/info/mentions-legales">Mentions légales</a> · <a href="#/info/contact">Contact</a></p></section>
  <section class="card kit-sheet"><h2>Fiche élève</h2>
    <p class="print-only kit-nom">Nom et classe :</p>
    ${kitAdresses(site, " ou ce QR code")}
    <div id="kit-qr" class="qr-box" aria-live="polite"></div>
    <h3>Trois choses à faire</h3>
    <ol class="kit-actions">${S.actions.map((x) => `<li>${esc(x)}</li>`).join("")}</ol>
    <h3>Avant de partir</h3><ul class="kit-check">${S.check.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
    <ul class="kit-lignes">${S.lignes.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
    <p class="small"><strong>En réorientation ou reprise d'études (hors terminale) :</strong> le site n'affiche pas de zone. Vérifiez une piste réalisable (attendus et frais) sur Parcoursup. Notez qui contacter sur <a href="#/info/aide">Se faire aider</a>.</p>
    <p class="small"><strong>Sur un ordinateur partagé :</strong> transférez votre liste sur votre téléphone. Cliquez ensuite sur « Fin de séance : tout effacer maintenant » dans « Mon profil », puis fermez l'onglet.</p>
    ${cal ? `<p class="small">${calLine(cal, today, false)}</p>` : ""}
    <p class="small">Des parts d'admis des campagnes passées, pas des chances d'admission. La fiche de chaque formation sur Parcoursup fait foi.</p></section>`;
  document.getElementById("kit-print").onclick = () => window.print();
  // audit 8 fourth pass (M. Dubois): 30 copies of the student sheet without the teacher's pages
  document.getElementById("kit-print-sheet").onclick = () => {
    document.body.classList.add("print-sheet-only");
    window.addEventListener("afterprint", () => document.body.classList.remove("print-sheet-only"), { once: true });
    window.print();
  };
  $view.querySelectorAll("[data-kit]").forEach((b) => { b.onclick = () => viewKit(b.dataset.kit); });
  if (choix) $view.querySelector(`[data-kit="${key}"]`)?.focus();     // a session chosen by hand keeps the focus on its button
  try {
    await loadQr();
    const box = document.getElementById("kit-qr");
    if ($view.dataset.rendered === marker && box) box.innerHTML = qrSvg(site, "QR code de l'adresse de SupCompass");
    const kb = document.getElementById("kit-qr-kit");
    if ($view.dataset.rendered === marker && kb) kb.innerHTML = qrSvg(`${site}kit`, "QR code de l'adresse de ce kit");
  } catch (_) { /* the address is printed in words anyway */ }
}

