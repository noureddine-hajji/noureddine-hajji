// ---- student positioning journey -------------------------------------------
// audit 8 fourth pass: a stored profile the form could not have written (an older save, a hand edit: one specialty, two
// identical ones, an old series, a mention that does not exist) was read four ways by four pages (a figure with a zone that
// never came, « SES » made up, « Mathématiques + », an error page). ONE reading: such a profile is no profile, on every page.
const SPE_CODE = /^[A-Z0-9_-]{1,20}$/;
function profileOk(p) {
  if (!p || typeof p !== "object" || Array.isArray(p)) return false;
  if (p.statut === "reorientation") return true;
  if (!["bg", "bt", "bp"].includes(p.serie)) return false;
  if (!MENTION_CODES.includes(p.mention) && validMoyenne(p.moyenne) === null) return false;      // sprint 10: no mention at all was read « assez bien »
  if (p.serie !== "bg") return true;
  return typeof p.spe1 === "string" && typeof p.spe2 === "string" && SPE_CODE.test(p.spe1) && SPE_CODE.test(p.spe2) && p.spe1 !== p.spe2;
}
const store = {
  get(k, d) {
    try {
      const v = JSON.parse(lsStore().getItem(k)) ?? d;
      return k === "profile" && v !== d && !profileOk(v) ? d : v;
    } catch (_) { return d; }
  },
  set(k, v) { try { lsStore().setItem(k, JSON.stringify(v)); } catch (_) { if (PERSO_KEYS.includes(k)) stockageKo(); if (k === "profile") profileBar.render(); return false; } if (k === "profile") profileBar.render(); return true; },
};
const pc1 = (v) => (v === null || v === undefined) ? "—" : `${fmt(100 * v, 1)} %`;
// audit 7 round 3 (Yanis, Dubois): « Vœu de sécurité » and « incertain » in two badges read as « sécurité »; an uncertain zone is ONE
// badge whose name says it (`unc`: « Sécurité incertaine »), its shape and colour unchanged, its edge dashed
const ZONES = {
  securite: { label: "Vœu de sécurité", unc: "Sécurité incertaine", color: "var(--zone-securite)" },
  ouvert: { label: "Accès très ouvert", color: "var(--zone-ouvert)" },      // owner, 2026-12-26: read on the rate alone, no reliability
  cible: { label: "Vœu cible", unc: "Cible incertaine", color: "var(--zone-cible)" },
  ambitieux: { label: "Vœu ambitieux", unc: "Ambitieux incertain", color: "var(--zone-ambitieux)" },
  hors_profil: { label: "Hors-profil", unc: "Hors-profil incertain", color: "var(--zone-autre)" },   // audit 8 sixth pass (M2 Yanis/Inès)
  indetermine: { label: "Indéterminé", color: "var(--zone-autre)" },
  non_ouvert: { label: "Non ouvert à votre série", color: "var(--zone-autre)" },
};
// audit 7 round 6 (Dubois): the filières' candidate counts added up exceed the total with the pair: a candidate who asks several
// filières is counted in each (the published group counts), said under the table
const S1_PLUSIEURS = "Un même candidat demande souvent plusieurs filières : il est compté dans chacune. Additionnés, ces nombres de candidats dépassent donc le nombre de personnes.";
const GATES = {
  predilection: { label: "Filière de prédilection", color: "var(--c1)" },
  accessible: { label: "Filière accessible", color: "var(--c3)" },
  atypique: { label: "Peu courant avec vos spécialités", color: "var(--c5)" },
  insuffisant: { label: "Effectif insuffisant", color: "var(--line)" },
};
// Sprint 1 (owner, 2026-11-29): read on the bac route (bac techno / pro), « peu courant » is said of the BAC, never of specialties
// PR T4 (owner, 2026-12-02): on the route table, « accessible » only says that bacheliers of the route are among the admits (from 2 %
// of them, GATE_RULES.atypique_share): « On y trouve des bacs pros / technos », never « Filière accessible » for a bac techno or pro
const GATE_VOIE = { bt: "On y trouve des bacs technos", bp: "On y trouve des bacs pros" };
const gateLabel = (g, serie) => (serie && g === "atypique" ? "Peu courant avec votre bac"
  : g === "accessible" && GATE_VOIE[serie] ? GATE_VOIE[serie] : GATES[g].label);
let JV = null;

// sprint 20: the route choice is kept only while the bac stays the same (a new bac clears it)
function voieFromForm(fd, serie, label) {
  const keep = fd.get("serie") === serie && !!fd.get("voie");
  return { voie: keep ? fd.get("voie") : null, voie_label: keep ? label : null };
}
// R1 (owner, 2026-11-11): "Mon profil" is the one place the profile is edited. The situation comes first; every field says what
// it is used for, in the student's words (no column name). Only the fields of the chosen situation are drawn.
// audit 7 (Yanis): the sticky bar is the button alone (its hint wrapped to a second line and the bar hid the field being filled on a
// phone); the hint stays as a plain line just above it
const PF_VIDE = { spe1: "Spécialité 1 : choisissez dans la liste.", spe2: "Spécialité 2 : choisissez dans la liste.", mention: "Choisissez votre mention probable, ou écrivez votre moyenne." };
const PF_SAVE = `<p class="small muted pf-hint">Vérifiez chaque champ : rien n'est lu pour vous avant l'enregistrement.</p><div class="card pf-saved"><button class="primary">Enregistrer mon profil</button></div>`;
// owner, 2026-11-12: in terminale a student keeps two DIFFERENT specialties of the three of première, and only one can be
// artistic (the vocabulary has a single Arts code): the second list never offers the first choice. What the form shows is what is
// stored (Codex): a pair read from the form is made distinct BEFORE it is saved (`spe2Of`: picking the second specialty as the
// first swaps them), and a stored identical pair (an older profile) stays visibly invalid, "Choisissez", until the student picks.
function spe2Of(spe1, spe2, prev, fill = true) {
  if (spe2 && spe2 !== spe1) return spe2;
  if (prev && prev !== spe1) return prev;                              // the former first specialty takes the second place
  if (!fill) return "";                                                // a draft with no former first: the student picks it (Codex)
  const list = (typeof JV !== "undefined" && JV && JV.specialties) || [];
  return (list.find((x) => x.code !== spe1) || {}).code || spe2;
}
function profileForm(p, saved) {
  const opt = (list, val, lab = (x) => x.label, code = (x) => x.code) =>
    list.map((x) => `<option value="${esc(code(x))}" ${code(x) === val ? "selected" : ""}>${esc(lab(x))}</option>`).join("");
  const serie = ["bg", "bt", "bp"].includes(p.serie) ? p.serie : "bg";
  const reo = isReo(p);
  // sprint A4 (owner, 2026-12-06): each field says in ONE sentence what it changes (« Ce que ça change : … »); the longer
  // explanation is folded under « En savoir plus »; the optional fields are folded under one summary, opened when one is filled
  const field = (ctl, why) => `<div class="pf-field">${ctl}<div class="pf-why">${why}</div></div>`;   // a div: it holds a <details>
  const more = (txt) => ` <details class="pf-more"><summary>En savoir plus</summary>${txt}</details>`;
  const sit = `<section class="card"><h2>1 · Votre situation</h2>
    <div class="pf-sit" role="radiogroup" aria-label="Votre situation">
      <label class="pf-opt"><strong><input type="radio" name="statut" value="terminale" ${reo ? "" : "checked"}> En terminale</strong>
        <span>Vous passez le bac cette année : chaque formation se lit avec votre bac, vos spécialités et votre mention (vœu de sécurité, cible ou ambitieux).</span></label>
      <label class="pf-opt"><strong><input type="radio" name="statut" value="reorientation" ${reo ? "checked" : ""}> ${REO_LABEL}</strong>
        <span>Réorientation, reprise d'études : le ministère ne publie ni mention ni série pour vous. SupCompass affiche un accès estimé, sans zone.</span></label>
      <a class="pf-opt" href="#/premiere"><strong>En seconde ou en première</strong>
        <span>Pas encore de spécialités de terminale ni de mention : comparez les paires possibles de vos spécialités.</span></a>
    </div></section>`;
  const acad = field(`<label>Votre académie <select name="academie"><option value="">Pas indiquée</option>${opt(JV.academies.map((a) => ({ code: a, label: acadLabel(a) })), p.academie)}</select></label>`,
    `Ce que ça change : sans ville indiquée, la recherche part de votre académie à votre première visite, et ses formations viennent d'abord. Elle sert aussi au repère « Accès très ouvert » des licences.${more("Pour une licence très demandée, le recteur fixe une part maximale de candidats venant d'une autre académie : votre académie compte.")}`);
  if (reo) {
    return `<form id="pf">${sit}<section class="card"><h2>2 · Où vous êtes</h2>${acad}${villeField()}</section>${saved ? "" : PF_SAVE}</form>`;
  }
  const bac = `<section class="card"><h2>2 · Votre bac</h2>
    ${field(`<label>Votre bac <select name="serie">${opt(JV.series || [{ code: "bg", label: "bac général" }], serie)}</select></label>`,
      `Ce que ça change : chaque formation vous montre le chiffre de votre bac, publié ou estimé (c'est dit).${more("Chaque formation publie la part de ses admis venant du bac général, technologique ou professionnel.")}`)}
    ${serie !== "bg" && JV.voies && (JV.voies[serie] || []).length ? field(`<label>${serie === "bt" ? "Série et spécialités" : "Spécialité de bac pro"} <select name="voie"><option value="">Pas indiqué</option>${opt(JV.voies[serie], p.voie)}<option value="autre" ${p.voie === "autre" ? "selected" : ""}>${serie === "bt" ? "Autre série ou autres spécialités" : "Autre spécialité"}</option></select></label>`,
      `Ce que ça change : vous voyez le chiffre de votre ${serie === "bt" ? "série" : "spécialité"} dans le rapport du jury, quand il la publie.${more(`Les rapports des jurys publient une ligne par ${serie === "bt" ? "série technologique et ses spécialités" : "spécialité de bac pro"} : la fiche de chaque formation vous montre la vôtre quand elle existe.`)}`) : ""}
    ${serie === "bg" ? field(`<div class="pf-ctl"><span>Vos deux spécialités de terminale</span><div class="pf-pair"><select name="spe1" aria-label="Spécialité 1" required>${p.spe1 ? "" : '<option value="" selected disabled>Choisissez</option>'}${opt(JV.specialties, p.spe1, (x) => x.short)}</select>
      <select name="spe2" aria-label="Spécialité 2" required>${!p.spe2 || p.spe2 === p.spe1 ? '<option value="" selected disabled>Choisissez</option>' : ""}${opt(JV.specialties.filter((x) => x.code !== p.spe1), p.spe2, (x) => x.short)}</select></div></div>`,
      `${p.spe1 && p.spe2 === p.spe1 ? '<span class="warn">Votre profil a deux fois la même spécialité : choisissez la deuxième. Vos zones ne sont pas lues avant.</span> ' : ""}Ce que ça change : vous voyez le taux d'accès de votre paire de spécialités quand le jury le publie. <details class="pf-more"><summary>En savoir plus</summary>En terminale, vous gardez deux des trois spécialités de première, deux spécialités différentes : une seule peut être artistique. C'est votre paire de spécialités (on dit aussi « doublette »). Sans chiffre publié, la fiche donne une estimation dite comme telle.</details>`) : ""}
    ${serie === "bg" && (p.spe1 === "MATHS" || p.spe2 === "MATHS") ? field(`<label class="pf-check"><span><input type="checkbox" name="maths_expertes" ${p.maths_expertes ? "checked" : ""}> Mathématiques expertes</span></label>`,
      `Ce que ça change : aucun chiffre, elle est seulement notée pour vous.${more("Les données publiques ne détaillent pas les options de terminale. Regardez les attendus sur la fiche Parcoursup.")}`) : ""}
  </section>`;
  // R5: the band and, optionally, the average that places the student inside it (an average sets the band: the list follows it)
  const moy = validMoyenne(p.moyenne);
  const mlab = (m) => `${m.label}${m.min !== undefined && m.code !== "rattrapage" ? ` (${fmt(m.min)} à ${fmt(m.max)})` : ""}`;
  const mention = `<section class="card"><h2>3 · Votre niveau visé au bac</h2>
    ${field(`<label>Mention au bac <select name="mention"${moy !== null ? " disabled" : " required"}>${!p.mention && moy === null ? '<option value="" selected disabled>Choisissez votre mention probable</option>' : ""}${opt(JV.mentions, moy !== null ? bandOf(moy) : p.mention, mlab)}</select></label>`,
      "Ce que ça change : chaque formation devient pour vous un <strong>vœu de sécurité</strong>, <strong>cible</strong> ou <strong>ambitieux</strong>. <details class='pf-more'><summary>En savoir plus</summary>Choisissez la mention que vos moyennes actuelles laissent attendre, ni plus ni moins. Les admis de chaque formation sont publiés par mention. Le bac au rattrapage est publié avec « sans mention » : il se lit en bas de cette tranche.</details>")}
    <details class="pf-fold"${moy !== null ? " open" : ""}><summary>Préciser avec votre moyenne (facultatif)</summary>
    ${field(`<label>Votre moyenne visée (facultatif) <input type="text" inputmode="decimal" name="moyenne" autocomplete="off" placeholder="par exemple 13,4" value="${moy !== null ? esc(String(moy).replace(".", ",")) : ""}" aria-describedby="pf-moy-help"></label>`,
      `<span id="pf-moy-help">Ce que ça change : votre place est précisée <strong>dans</strong> votre mention (entre 8 et 20 ; une <strong>estimation</strong>, jamais une chance d'admission).${moy !== null ? ` Mention déduite&nbsp;: <strong>${esc((JV.mentions.find((m) => m.code === bandOf(moy)) || {}).label || "")}</strong>.` : ""} <details class="pf-more"><summary>En savoir plus</summary>12,1 et 13,9 sont deux « assez bien » très différents. Les notes des admis ne sont pas publiées, seulement leurs mentions. La position dans la mention est donc estimée de deux façons : une courbe centrée au milieu de la mention (13 pour « assez bien ») et une répartition égale. Elles donnent les deux bornes de la fourchette.</details></span>`)}</details>
  </section>`;
  const where = `<section class="card"><h2>4 · Où vous êtes</h2>
    ${acad}
    ${villeField()}
    <details class="pf-fold"${p.lycee || p.boursier ? " open" : ""}><summary>Votre lycée et la bourse (facultatif)</summary>
    ${field(`<div class="pf-ctl lyc-pick"><label for="lyc-q">Votre lycée (facultatif)</label>
      <div class="lyc-row"><input id="lyc-q" type="search" autocomplete="off" placeholder="Nom, ville ou code UAI du lycée" value="${p.lycee ? esc(p.lycee.nom) : ""}" aria-describedby="lyc-help">
      ${p.lycee ? '<button type="button" id="lyc-clear" class="small">Retirer</button>' : ""}</div>
      <div id="lyc-res" class="lyc-res" role="listbox" aria-label="Lycées trouvés"></div><div id="lyc-help" class="muted small"></div></div>`,
      `Ce que ça change : rien sur vos zones, c'est du contexte ; votre lycée n'est jamais envoyé.${more("Aucune donnée publique ne relie les admissions au lycée d'origine. La liste des lycées est cherchée dans ce navigateur.")}`)}
    ${field(`<label class="pf-check"><span><input type="checkbox" name="boursier" ${p.boursier ? "checked" : ""}> Je suis boursier ou boursière</span></label>`,
      `Ce que ça change : la part de boursiers parmi les admis s'affiche, pour information.${more("Le taux minimum de boursiers, quand la fiche Parcoursup en publie un, est sur la page de la formation, dans « Places réservées ».")}`)}</details>
  </section>`;
  return `<form id="pf">${sit}${bac}${mention}${where}${saved ? "" : PF_SAVE}</form>`;
}

// audit 10 (2026-12-24): typing in a list (« Paris ») is ONE choice. Redrawing the form at the first letter replaced the list, the
// browser started its search again and « Paris » became Reims, silently. The answer is kept at each letter; the page is redrawn once
// the student has stopped typing (PF_TYPING ms, longer than the browser's own pause between two letters) or has left the list.
const PF_TYPING = 1100;
const pfLetter = (e, typing) => !!e.target && e.target.tagName === "SELECT" && !e.ctrlKey && !e.metaKey && !e.altKey
  && typeof e.key === "string" && e.key.length === 1 && (e.key !== " " || typing);
// the control that has the focus, named by its field, so that the redrawn form gives it back (a list, but also its « En savoir plus »)
const PF_FOCUSABLE = "a[href],button,input,select,summary";
function pfHold(form, a) {
  if (!form || !a || a === form || !form.contains(a)) return null;
  if (a.name) return { name: a.name };
  const f = a.closest(".pf-field"), c = f && f.querySelector("[name]");
  return c ? { name: c.name, i: [...f.querySelectorAll(PF_FOCUSABLE)].indexOf(a) } : null;
}
function pfFind(form, h) {
  const c = form && h ? form.querySelector(`[name="${h.name}"]${h.name === "statut" ? ":checked" : ""}`) : null;
  return c && h.i >= 0 ? c.closest(".pf-field").querySelectorAll(PF_FOCUSABLE)[h.i] || c : c;
}

// ---- Sprint 4: the student's lycée, as context only ------------------------------------------
// The whole list is loaded once and searched here, so the chosen lycée never reaches the server.
let LYC = null;
async function loadLycees() {
  if (LYC) return LYC;
  const d = await api("/api/lycees");
  const byUai = {};
  for (const r of d.rows) {
    const o = Object.fromEntries(d.fields.map((f, i) => [f, r[i]]));
    o.ival = (d.ival[o.uai] || []).map((v) => Object.fromEntries(d.ival_fields.map((f, i) => [f, v[i]])));
    o.key = lycFold(`${o.nom} ${o.commune} ${o.uai}`);
    byUai[o.uai] = o;
  }
  LYC = { byUai, list: Object.values(byUai) };
  return LYC;
}
const lycFold = (x) => String(x || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
function lycSearch(q) {
  const words = lycFold(q).split(" ").filter(Boolean);
  if (!LYC || !words.length) return [];
  return LYC.list.filter((l) => words.every((w) => l.key.includes(w))).slice(0, 8);
}
const LYC_TYPE = { LEGT: "lycées généraux et technologiques", LPO: "lycées polyvalents", LP: "lycées professionnels" };
const GRADE_TEXT = { A: "au moins 100 élèves présents au bac, session récente", B: "moins de 100 élèves présents au bac, ou session ancienne", C: "moins de 30 élèves présents au bac" };
const sgn = (v) => (v == null ? "—" : `${v > 0 ? "+" : ""}${fmt(v)}`);
function lyceeCard(p) {
  if (!p.lycee) return "";
  const l = LYC && LYC.byUai[p.lycee.uai];
  const head = `<h2>Votre lycée, en contexte ${tip("lycee")}</h2>`;
  if (!l) return `<div class="card">${head}<p class="muted small">Ce lycée n'apparaît plus dans les données publiques les plus récentes.</p></div>`;
  const sect = l.secteur === "public" ? "publics" : "privés sous contrat";
  const ref = l.ips_etab != null ? `<p><strong>Indice de position sociale : ${fmt(l.ips_etab, 1)}</strong>
      <span class="muted small"> · moyenne des ${esc(LYC_TYPE[l.type] || "lycées")} ${sect} : ${l.ips_academique != null ? `académie ${fmt(l.ips_academique, 1)}` : ""}${l.ips_national != null ? `, France ${fmt(l.ips_national, 1)}` : ""} (rentrée ${esc(l.rentree)})</span></p>` : "";
  const iv = l.ival.length ? `<div class="scroll"><table><tr><th>Bac · fiabilité ${tip("fiabilite")}</th><th class="num">Réussite</th><th class="num">Mentions</th><th class="num">Accès 2nde → bac</th></tr>
      ${l.ival.map((v) => `<tr><td>${esc(v.session)}<div class="muted small">${fmt(v.presents_total)} présents</div><div class="fiab-row">${fiabBadge({ fiabilite: v.fiabilite, raisons: [GRADE_TEXT[v.fiabilite] || ""] })}</div></td>
        <td class="num">${pct(v.taux_reu_total)}<div class="muted small">valeur ajoutée ${sgn(v.va_reu_total)}</div></td>
        <td class="num">${pct(v.taux_men_total)}<div class="muted small">valeur ajoutée ${sgn(v.va_men_total)}</div></td>
        <td class="num">${pct(v.taux_acces_2nde)}<div class="muted small">valeur ajoutée ${sgn(v.va_acces_2nde)}</div></td></tr>`).join("")}</table></div>` : `<p class="muted small">Pas d'indicateurs de résultats publiés (lycée professionnel ou effectifs trop faibles).</p>`;
  return `<div class="card">${head}<p class="small"><strong>${esc(l.nom)}</strong> · ${esc(l.commune)}${l.academie ? ` · académie ${acadDe(l.academie)}` : ""}</p>
    ${ref}${iv}
    <p class="info small">Ce sont des indicateurs de votre lycée, pas les vôtres. Aucune donnée publique ne relie les admissions Parcoursup au lycée d'origine : votre lycée <strong>ne modifie pas</strong> votre positionnement. Seule exception publiée : pour une formation située dans votre lycée (BTS, CPGE), la part d'admis qui en venaient est signalée.</p></div>`;
}
// fiche: the formation is in the student's own lycée (the one lycée effect SIES publishes)
function lyceeHere(r) {
  const p = store.get("profile", null);
  if (!p || !p.lycee || p.lycee.uai !== r.cod_uai) return "";
  return `<div class="info">Cette formation est dans votre lycée${r.pct_etab_orig != null ? ` : ${fmt(r.pct_etab_orig)} % de ses admis en ${esc(r.session)} venaient de ce même lycée (indicateur officiel)` : ""}. ${tip("lycee")}</div>`;
}
// A search that names a lycée ("lycée valbonne") is often a student looking for THEIR lycée, not for
// the formations it hosts: offer to set it as the profile's lycée. Matching runs in the browser on
// the full list, so the lycée still never reaches the server.
async function suggestLycee(q, marker) {
  const words = lycFold(q).split(" ");
  if (!words.some((w) => w.startsWith("lyc"))) return;
  try { await loadLycees(); } catch (_) { return; }
  if ($view.dataset.rendered !== marker) return;                       // the user navigated meanwhile
  const rest = words.filter((w) => w && !w.startsWith("lyc")).join(" ");
  const hits = rest ? lycSearch(rest).slice(0, 3) : [];
  if (!hits.length) return;
  const box = document.createElement("div");
  box.className = "card lyc-suggest";
  box.innerHTML = `<h2>C'est votre lycée ?</h2><p class="small muted">Choisissez-le pour votre profil : il s'affichera en contexte dans « Mon profil » (il reste dans votre navigateur). Les formations post-bac de ce lycée sont listées plus bas.</p>
    <div class="lyc-res">${hits.map((l) => `<button type="button" data-suggest="${esc(l.uai)}"><strong>${esc(l.nom)}</strong><span class="muted small"> · ${esc(l.commune)}${l.academie ? ` (${esc(acadLabel(l.academie))})` : ""}</span> → Le choisir comme mon lycée</button>`).join("")}</div>`;
  $view.querySelectorAll(".lyc-suggest").forEach((x) => x.remove());   // the search page stays: one suggestion at a time
  $view.prepend(box);
  box.querySelectorAll("[data-suggest]").forEach((b) => {
    b.onclick = () => {
      const l = LYC.byUai[b.dataset.suggest];
      const raw = store.get("profile", null);
      const lyc = { uai: l.uai, nom: l.nom, commune: l.commune };
      // R1 review: with a profile, the lycée joins it; without one, it only pre-fills "Mon profil" (no bac field invented)
      if (raw && typeof raw === "object" && !Array.isArray(raw)) store.set("profile", { ...raw, lycee: lyc, ...(l.academie ? { academie: l.academie } : {}) });
      else store.set("profilDraft", { lycee: lyc, academie: l.academie || "" });
      location.hash = "#/profil";
    };
  });
}
// ---- Sprint 5: the next-campaign "repère" (calibrated ranges, back-tested, never a probability) ----
const pct0 = (v) => `${Math.round(v)} %`;
// SC-07: `mention` = the student's own, given only when the table shows the range of the share (bac général, no average): the coverage
// printed is the one measured for THAT mention, never the overall one (58 to 98 times in 100 from one mention to the other)
function repereNote(cal, mention) {
  if (!cal || cal.passee) return "";        // the campaign is over (prevision.passee, as the formation page)
  const c = cal.coverage || {};
  const cv = (m) => (c[m] ? `${Math.round(100 * c[m].coverage)} %` : "—");
  // PR T3 (Codex): the calibration campaigns come from the server (calibration.CALIBRATION_TARGETS), never typed
  const calYears = (Array.isArray(cal.calibration) ? cal.calibration : []).filter((y) => Number.isInteger(y));
  // sprint A3: the access rate changed calculation: its range is tested on its own campaign, inside one calculation
  // elite red team: said whenever its calibration OR its test campaign is not the others' (true again once a campaign is added)
  const txCal = cal.taux && Array.isArray(cal.taux.calibration) ? cal.taux.calibration.filter((y) => Number.isInteger(y)) : [];
  const txR = cal.taux && Array.isArray(cal.taux.ruptures) ? cal.taux.ruptures.filter((y) => Number.isInteger(y)) : [];
  const tx = cal.taux && Number.isInteger(cal.taux.holdout) && txR.length && txCal.length
    && (cal.taux.holdout !== cal.holdout || txCal.join() !== calYears.join()) ? cal.taux : null;
  const pm = mention && cal.cdf_by_mention && cal.cdf_by_mention[mention];
  const part = pm && Number.isFinite(pm.coverage) ? `${mention === "sansmention" ? "Sans mention" : `Avec la mention « ${esc(MENTION_SHORT[mention])} »`}, ${Math.round(100 * pm.coverage)} % des parts d'admis tombaient dans leur fourchette. ` : "";
  return `<p class="small muted">Repère ${esc(cal.target)} : fourchettes à ${Math.round(100 * cal.level)} %, ${calYears.length ? `réglées sur ${calYears.join("-")} et ` : ""}testées sur ${esc(cal.holdout)} sans l'avoir vu. ${part}${tx ? `Le taux d'accès a changé de calcul en ${esc(Math.max(...txR))} : sa fourchette part des seuls taux publiés depuis ${esc(Math.max(...txR))}. Sa largeur a été réglée sur ${esc(txCal.join("-"))}, puis testée sur ${esc(tx.holdout)} (${cv("taux")} dans la fourchette)${tx.holdout < Math.max(...txR) ? ", avant ce changement" : ""}.` : `${cv("taux")} des taux d'accès tombaient dans leur fourchette.`} Ce ne sont pas des chances d'admission. ${tip("repere")}</p>`;
}
function repereCell(f, serie, mention) {
  const r = f.repere;
  if (!r) return '<span class="muted">—</span>';
  const acc = r.taux_lo != null ? `accès <span class="nowrap">${pct0(r.taux_lo)}–${pct0(r.taux_hi)}</span>${serie !== "bg" ? " <span class=\"muted\">(tous candidats)</span>" : ""}` : "";
  const part = `part des admis ${mention === "sansmention" ? "sans mention" : "avec votre mention ou moins"} :`;
  // SC-07: the ends are rounded outwards, so a narrow range never prints one figure twice; a range over half the scale is not sent
  const pos = serie === "bg" && r.cdf_lo != null ? `<div>${part} <span class="nowrap">${pct0(Math.floor(100 * r.cdf_lo + 1e-3))}–${pct0(Math.ceil(100 * r.cdf_hi - 1e-3))}</span> <span class="muted">(tous bacs)${r.cdf_etat === "large" ? " ; fourchette large, car peu d'élèves ou peu d'années publiées" : ""}</span></div>`
    : serie === "bg" && r.cdf_etat === "trop_large" ? `<div class="muted">${part} trop peu d'élèves ou d'années publiées pour une fourchette utile</div>` : "";
  // the confirmation rate was measured with the bac-général reading of the zone (calibration.zone_of):
  // only comparable for bac général (bac techno and pro use an estimated series access)
  const conf = serie === "bg" && r.zone_confirmed != null ? `<div class="muted">zone confirmée l'année suivante dans ${pct0(100 * r.zone_confirmed)} des cas comparables</div>`
    : zonePublie(f.taux_zone_source) ? `<div class="muted">stabilité de la zone non mesurée (taux lu sur ${f.taux_zone_source.source === "fiche" ? "la fiche" : f.taux_zone_source.source === "tous" ? "tous les candidats" : "le rapport public"})</div>` : "";
  return `<div>${acc}</div>${pos}${conf}`;
}
function mathsExpertesNote(p, serie) {
  return serie === "bg" && p.maths_expertes && (p.spe1 === "MATHS" || p.spe2 === "MATHS")
    ? `<p class="small muted">Mathématiques expertes : option notée. Les données Parcoursup ne publient pas les options de Terminale, elle ne change donc pas le positionnement ; regardez les attendus de chaque formation sur sa fiche Parcoursup.</p>` : "";
}

// audit 8 tenth pass (mesures m4): the example profile (no profile stored) is never read in « vos » words
const exampleWords = (html, mine) => (mine ? html : html.replace(/vos deux spécialités/g, "ces deux spécialités"));
function stage1Matrix(s1, show, garde) {
  // sprint "Doublettes": when EVERY filière is "insuffisant" (< 100 candidates of the doublette, hidden by default), the view is
  // empty whatever the filters, so those filières are shown anyway; a filter that hides filières which exist stays honoured (Codex).
  // The note says which case it is from the rows' own `rare` flags (< 20 candidates), never from the gate.
  const fewOnly = s1.filieres.length > 0 && s1.filieres.every((f) => f.gate === "insuffisant") && !show.has("insuffisant");
  const allRare = fewOnly && s1.filieres.every((f) => f.rare);
  const kept = fewOnly ? s1.filieres.filter((f) => f.gate === "insuffisant").sort((a, b) => (b.candidates || 0) - (a.candidates || 0) || ((b.autres && b.autres.candidats) || 0) - ((a.autres && a.autres.candidats) || 0))
    : s1.filieres.filter((f) => show.has(f.gate));
  const pas = pasDeListe(kept.length, garde, 15), rows = kept.slice(0, pas.montre);
  const max = Math.max(0.01, ...rows.map((f) => f.destination_share || 0));
  // sprint "Doublettes": the proposal rate of the student's doublette comes first; a doublette with fewer than DBL_SEUIL
  // candidates in a filière shows that filière's "Autres doublettes" bucket, flagged as an estimation
  const rate = (f) => (f.rare && f.autres
    ? `${pct1(f.autres.taux)}${rateBar(f.autres.taux, "var(--voie-bg)")}${estimTag(`« Autres paires de spécialités » : ${fmt(f.autres.n_doublettes)} paires de moins de ${DBL_SEUIL} candidats`, true)}`
    : `<strong>${pc1(f.offer_rate)}</strong>${f.offer_rate !== null && f.offer_rate !== undefined ? rateBar(100 * f.offer_rate, "var(--voie-bg)") : ""}`);
  return `<div class="legend">${Object.entries(GATES).map(([k, g]) => `<label style="cursor:pointer"><input type="checkbox" data-gate="${k}" ${show.has(k) ? "checked" : ""}> <i style="background:${g.color}"></i>${g.label} (${s1.filieres.filter((f) => f.gate === k).length})</label>`).join("")}</div>
  ${allRare ? `<div class="info">Votre paire de spécialités est rare : moins de ${DBL_SEUIL} candidats dans chaque filière sur ${yearsSpan()}. Les taux affichés sont ceux des « Autres paires de spécialités » de chaque filière (paires rares regroupées) : une estimation.</div>`
    : fewOnly ? `<div class="info">Peu de candidats ont vos deux spécialités : moins de ${fmt(GATE_MIN)} dans chaque filière sur ${yearsSpan()}, les filières sont donc affichées quand même. Là où ils sont moins de ${DBL_SEUIL}, le taux affiché est celui des « Autres paires de spécialités » (estimation).</div>` : ""}
  ${(() => {   // audit 4 (Léa): one plain sentence before the table, from the table's own figures (shares of admits, never a chance)
    // the filières the table shows (a student's filter is honoured: Codex), never the hidden ones
    const top = kept.filter((f) => ["predilection", "accessible"].includes(f.gate) && isNum(f.destination_share))
      .sort((a, b) => b.destination_share - a.destination_share).slice(0, 3);
    const parts = top.map((f) => `<strong>${esc(typeName(f.label))}</strong> (${pc1(f.destination_share)})`);
    const list = parts.length > 1 ? `${parts.slice(0, -1).join(" ; ")} et ${parts[parts.length - 1]}` : parts[0];
    return top.length ? `<p class="s1-lead">En résumé : les admis qui avaient vos deux spécialités sont allés surtout en ${list}. Ce sont des parts d'admis, pas des chances.</p>` : "";
  })()}
  <div class="scroll"><table class="stack"><tr class="stack-head"><th>Filière</th><th class="num">Taux de proposition pour vos deux spécialités</th><th class="num">… tous les bacheliers généraux</th><th>Où vont les admis ayant vos spécialités</th><th class="num">Part des admis</th><th class="num">Par rapport à toutes les filières</th><th><span class="sr-only">Actions</span></th></tr>
  ${rows.map((f) => `<tr><td><span class="badge gbadge" style="--zc:${GATES[f.gate].color}">${GATES[f.gate].label}</span><br>${esc(typeName(f.label))}<div class="muted small">${fmt(f.candidates)} candidats avec ces deux spécialités · ${f.years} campagne${f.years > 1 ? "s" : ""}</div></td>
    <td class="num" data-label="Taux de proposition pour vos deux spécialités">${rate(f)}</td><td class="num muted" data-label="Tous les bacheliers généraux">${pc1(f.offer_rate_all)}</td>
    <td data-label="Où vont les admis ayant vos spécialités" style="min-width:130px"><svg viewBox="0 0 100 10" preserveAspectRatio="none" style="width:100%;height:10px;display:block"><rect width="${100 * (f.destination_share || 0) / max}" height="10" fill="${GATES[f.gate].color}"/></svg><span class="small">${pc1(f.destination_share)}</span></td>
    <td class="num" data-label="Part des admis">${pc1(f.share)}</td><td class="num" data-label="Par rapport à toutes les filières">${fmt(f.lift, 2)} fois leur part toutes filières confondues</td>
    <td class="acts">${f.gate === "atypique" || f.gate === "insuffisant" ? "" : (s1.lps || []).includes(f.type_key) ? `<span class="small">${lpsPhrase()}</span>` : f.n_formations ? `<button data-type="${esc(f.type_key)}" data-label="${esc(f.label)}">${fmt(f.n_formations)} établissements →</button>` : '<span class="muted small">pas de correspondance formation par formation</span>'}</td></tr>`).join("")}
  </table></div>
  <p class="muted small">${S1_PLUSIEURS}</p>
  <p class="muted small">Taux de proposition : parmi les candidats ayant vos deux spécialités et au moins un vœu dans cette filière (toute la France, ${yearsSpan()}), part ayant reçu au moins une proposition. Pas des chances d'admission.</p>
  ${pasCompte(pas, kept.length)}${pasBouton("allf", pas, "filières", `Afficher les ${kept.length} filières`, "Réduire")}`;
}

// owner, 2026-12-29: on a phone the two lists of « Où je me situe » open in three steps, five rows first; a computer keeps its two
// (`milieu` first, then all). A step never adds one lone row: 6 are shown at once, and 16 filières follow the first five in one go.
const PAS_GARDE = [false, "suite", true];                              // what the browser keeps; true and false are the values of before
function pasDeListe(n, garde, milieu, max = n) {
  const phone = narrow(), fin = Math.min(n, max);
  const paliers = [...(phone ? [5, milieu] : [milieu]).filter((x) => n > x + (phone ? 1 : 0)), fin];
  const i = Math.min(phone ? Math.max(0, PAS_GARDE.indexOf(garde)) : garde === true ? 1 : 0, paliers.length - 1);
  const montre = paliers[i], suite = paliers[i + 1] || 0;
  // `ligne`: where the keyboard goes, the first row added (the heads are row 1) or the last one kept, whatever the width by then
  return { montre, suite, un: phone && i === 0, garde: suite ? (phone ? PAS_GARDE[i + 1] : true) : false, ligne: suite ? `tr:nth-child(${montre + 2})` : "tr:last-child", bouton: paliers.length > 1 };
}
// on a phone the number of filières is said before the first press (the formations' own sentence says theirs)
const pasCompte = (pas, n) => (narrow() && pas.montre < n ? `<p class="muted small pas-compte">${fmt(pas.montre)} filières affichées sur ${fmt(n)}.</p>` : "");
const pasBouton = (id, pas, nom, tout, moins) => (pas.bouton ? `<button type="button" id="${id}" data-garde="${esc(JSON.stringify(pas.garde))}" data-ligne="${esc(pas.ligne)}">${pas.un ? `Afficher ${fmt(pas.suite - pas.montre)} ${nom} de plus` : pas.suite ? tout : moins}</button>` : "");

// A1 left open (2026-12-12): stacked on a phone, the header row (and its « i ») is hidden; the estimate's « i » then sits in
// each cell (`.tip-stack`, shown only where the table stacks)
// audit 14 (pedagogy 1): the CPGE of three years meant for bacs pros take nearly all the bacs pros admitted in prépa, and the type rows
// below (« CPGE S : peu courant avec votre bac ») mix them with every other: the one line that says they exist, with their list
const BP_PREPAS = '<p class="info small" id="bp-prepas">Des classes préparatoires en 3 ans sont destinées aux bacs professionnels. Dans le tableau, elles sont comptées avec toutes les prépas, sous « Peu courant avec votre bac ». <a href="#/s/pr%C3%A9pa%20bac%20pro">Voir ces prépas</a></p>';
function stage1SeriesMatrix(s1, show, garde) {
  const kept = s1.filieres.filter((f) => show.has(f.gate));
  const pas = pasDeListe(kept.length, garde, 15), rows = kept.slice(0, pas.montre);
  const max = Math.max(0.01, ...rows.map((f) => f.destination_share || 0));
  const sl = SERIE_SHORT[s1.serie];
  return `${s1.serie === "bp" ? BP_PREPAS : ""}<div class="legend">${Object.entries(GATES).map(([k, g]) => `<label style="cursor:pointer"><input type="checkbox" data-gate="${k}" ${show.has(k) ? "checked" : ""}> <i style="background:${g.color}"></i>${gateLabel(k, s1.serie)} (${s1.filieres.filter((f) => f.gate === k).length})</label>`).join("")}</div>
  <div class="scroll"><table class="stack"><tr class="stack-head"><th>Filière</th><th>Où vont les ${sl} admis</th><th class="num">Part des ${sl} parmi les admis</th><th class="num">Par rapport à toutes les filières</th><th class="num">Accès estimé ${sl} (médiane) ${tip("serie_offer")}</th><th><span class="sr-only">Actions</span></th></tr>
  ${rows.map((f) => `<tr><td><span class="badge gbadge" style="--zc:${GATES[f.gate].color}">${gateLabel(f.gate, s1.serie)}</span><br>${esc(typeName(f.label))}<div class="muted small">${fmt(f.accepted)} ${sl} admis · ${f.years} campagne${f.years > 1 ? "s" : ""}</div></td>
    <td data-label="Où vont les ${sl} admis" style="min-width:130px"><svg viewBox="0 0 100 10" preserveAspectRatio="none" style="width:100%;height:10px;display:block"><rect width="${100 * (f.destination_share || 0) / max}" height="10" fill="${GATES[f.gate].color}"/></svg><span class="small">${pc1(f.destination_share)}</span></td>
    <td class="num" data-label="Part des ${sl} parmi les admis">${pc1(f.share)}</td><td class="num" data-label="Par rapport à toutes les filières">${fmt(f.lift, 2)} fois leur part toutes filières confondues</td><td class="num" data-label="Accès estimé ${sl} (médiane)"><strong>${f.access_median != null ? `${fmt(f.access_median)} %` : "—"}</strong><span class="tip-stack"> ${tip("serie_offer")}</span></td>
    <td class="acts">${f.gate === "atypique" || f.gate === "insuffisant" ? "" : (s1.lps || []).includes(f.type_key) ? `<span class="small">${lpsPhrase()}</span>` : f.n_formations ? `<button data-type="${esc(f.type_key)}" data-label="${esc(f.label)}">${fmt(f.n_formations)} établissements →</button>` : ""}</td></tr>`).join("")}
  </table></div>
  ${pasCompte(pas, kept.length)}${pasBouton("allf", pas, "filières", `Afficher les ${kept.length} filières`, "Réduire")}`;
}

// A3 / B4: position among admits of the student's series when it can be bounded, else all nouveaux bacheliers
const SERIE_SHORT = { bg: "bacs généraux", bt: "bacs technos", bp: "bacs pros" };
const pos = (f) => (f.spos ? f.spos.cdf_used : f.cdf);
// rows of "Mon parcours" that get a "Voir un plan B" button: a plan B is only proposed when the
// target is not already a safe choice, and is most useful for the selective ones
const PLANB_ZONES = ["ambitieux", "hors_profil"];
// R5: twin of journey.within (normal curve centred on the band's middle, sigma 1, truncated; or uniform).
// R6: the zones are now read here, so erf must match Python's math.erf to ~1e-15 (it was Abramowitz-Stegun, 1.5e-7): the
// Maclaurin series up to |x| = 3 (the band needs |x| <= 2.2), the continued fraction of erfc beyond
function erf(x) {
  const ax = Math.abs(x);
  if (ax > 6) return x > 0 ? 1 : -1;
  if (ax <= 3) {
    let term = x, sum = x;
    for (let n = 1; n < 200; n++) {
      term *= -x * x / n;
      const add = term / (2 * n + 1);
      sum += add;
      if (Math.abs(add) < 1e-17 * Math.abs(sum)) break;
    }
    return 2 / Math.sqrt(Math.PI) * sum;
  }
  let f = 0;                                                            // erfc(x) = exp(-x²)/sqrt(pi) / (x + 1/2/(x + 1/(x + 3/2/(x + ...))))
  for (let k = 60; k >= 1; k--) f = (k / 2) / (ax + f);
  const erfc = Math.exp(-ax * ax) / Math.sqrt(Math.PI) / (ax + f);
  return x > 0 ? 1 - erfc : erfc - 1;
}
function withinBand(g, m, model) {
  const [lo, hi, mid] = BANDS[m], x = Math.min(Math.max(g, lo), hi);
  if (model === "uniforme") return (x - lo) / (hi - lo);
  const phi = (z) => 0.5 * (1 + erf(z / Math.SQRT2)), a = phi((lo - mid) / BAND_SIGMA), b = phi((hi - mid) / BAND_SIGMA);
  return (phi((x - mid) / BAND_SIGMA) - a) / (b - a);
}
const LADDER = ["sansmention", "ab", "b", "tb", "tbf"];
// the share of a formation's nouveau bachelier admits (known mention) below an average: the published share of the bands below,
// plus the band's own share times the within-band fraction; the hard bounds are the band's bottom and top (published)
function positionMoyenne(counts, g) {
  const n = LADDER.reduce((a, m) => a + (counts[m] || 0), 0);
  if (!n || g === null || g === undefined) return null;
  const band = g < 12 ? "sansmention" : bandOf(g);
  let below = 0;
  for (const m of LADDER) { if (m === band) break; below += counts[m] || 0; }
  const k = counts[band] || 0;
  return { n, band, normale: (below + withinBand(g, band) * k) / n, uniforme: (below + withinBand(g, band, "uniforme") * k) / n,
    bornes: [below / n, (below + k) / n] };
}
function moyenneChart(counts, g) {
  const n = LADDER.reduce((a, m) => a + (counts[m] || 0), 0);
  const W = 440, H = 210, L = 40, R = 12, T = 12, B = 34;
  const x = (v) => L + (W - L - R) * (v - 8) / 12, y = (v) => T + (H - T - B) * (1 - v);
  let gr = "";
  for (let k = 0; k <= 4; k++) gr += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(k / 4)}" y2="${y(k / 4)}"/><text x="${L - 4}" y="${y(k / 4) + 4}" text-anchor="end">${k * 25} %</text>`;
  [8, 10, 12, 14, 16, 18, 20].forEach((v) => { gr += `<text x="${x(v)}" y="${H - B + 14}" text-anchor="middle">${v}</text>`; });
  [["sans mention", 10], ["AB", 13], ["B", 15], ["TB", 17], ["TBF", 19]].forEach(([t, v]) => { gr += `<text x="${x(v)}" y="${H - 4}" text-anchor="middle">${t}</text>`; });
  [12, 14, 16, 18].forEach((v) => { gr += `<line class="grid" x1="${x(v)}" x2="${x(v)}" y1="${T}" y2="${H - B}"/>`; });
  const curve = (model) => {
    let d = "";
    for (let v = 8; v <= 20.0001; v += 0.1) { const pm = positionMoyenne(counts, Math.min(v, 20)); d += `${d ? "L" : "M"}${x(v).toFixed(1)},${y(pm.normale * (model === "normale") + pm.uniforme * (model === "uniforme")).toFixed(1)}`; }
    return d;
  };
  gr += `<path d="${curve("uniforme")}" fill="none" stroke="var(--c3)" stroke-width="2" stroke-dasharray="6 4"/>`;
  gr += `<path d="${curve("normale")}" fill="none" stroke="var(--c1)" stroke-width="2"/>`;
  let cum = 0;                                                         // the published points: the share below each band's top
  gr += `<circle cx="${x(8)}" cy="${y(0)}" r="3.5" fill="var(--ink)"/>`;
  LADDER.forEach((m) => { cum += counts[m] || 0; const v = BANDS[m][1]; gr += `<circle cx="${x(v)}" cy="${y(cum / n)}" r="3.5" fill="var(--ink)"><title>${fmt(100 * cum / n, 1)} % des admis avec « ${esc(MENTION_SHORT[m])} » ou moins (publié)</title></circle>`; });
  if (g !== null && g !== undefined) {
    const pm = positionMoyenne(counts, g), a = Math.min(pm.normale, pm.uniforme), b = Math.max(pm.normale, pm.uniforme);
    gr += `<line x1="${x(g)}" x2="${x(g)}" y1="${T}" y2="${H - B}" stroke="var(--ink)" stroke-width="1.5"/>`;
    gr += `<rect x="${x(g) - 5}" y="${y(b)}" width="10" height="${Math.max(2, y(a) - y(b))}" fill="var(--ink)" opacity=".35"/>`;
  }
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`Graphique : part des admis nouveaux bacheliers sous chaque note de 8 à 20, estimation dans chaque mention${g !== null && g !== undefined ? `, votre moyenne ${fmt(g, 1)}` : ""}`)}">${gr}</svg>`;
}
// Owner, 2026-12-12: the terminale general averages of the lycéens who JOINED the formation, per type of bac, exactly as its
// Parcoursup fiche prints them in tenths of pupils (`/api/formation` `fiche_moyennes`, profil_officiel.moyennes). Displayed
// only: no zone reads them. A stored average is placed among the bands in the browser (never sent); the profile's average is the
// one aimed at for the bac, the fiche counts the terminale average: said. Who joined, never a required level or a chance.
const FM_NOT_CHANCE = "Ces chiffres décrivent les lycéens qui sont entrés dans la formation. Ils ne disent pas vos chances d'admission.";
function fmNote(x) { return String(Math.round(x * 100) / 100).replace(".", ","); }
function fmBand(t) { return `entre ${fmNote(t[1])} et ${fmNote(t[2])}`; }
function fmPlace(tr, g) {                                               // where an average stands among the printed bands
  if (g < tr[0][1]) return { k: "sous" };
  if (g > tr[tr.length - 1][2]) return { k: "sur" };
  const hit = tr.map((t, i) => (g >= t[1] && g <= t[2] ? i : -1)).filter((i) => i >= 0);
  return hit.length > 1 ? { k: "limite", i: hit[0] } : hit.length ? { k: "dans", i: hit[0] } : { k: "entre" };
}
function fmPlaceTxt(tr, g) {
  const pl = fmPlace(tr, g), m = `Une moyenne générale de <strong>${moyenneText(g)}</strong>`;
  if (pl.k === "sous") return `${m} est en dessous de la tranche la plus basse publiée (${fmNote(tr[0][1])}).`;
  if (pl.k === "sur") return `${m} est au-dessus de la tranche la plus haute publiée (${fmNote(tr[tr.length - 1][2])}).`;
  if (pl.k === "limite") return `${m} est à la limite entre deux tranches publiées.`;
  if (pl.k === "dans") return `${m} se place dans la tranche « ${fmBand(tr[pl.i])} » : ${tr[pl.i][0]} élève${tr[pl.i][0] > 1 ? "s" : ""} sur 10.`;
  return "";
}
function fmBlock(b, serie, g) {
  const pl = g !== null ? fmPlace(b.tranches, g) : null, n = b.base_ans;
  return `<ul class="fm-list">${b.tranches.map((t, i) => `<li${pl && (pl.k === "dans" || pl.k === "limite") && pl.i === i ? ' class="fm-me"' : ""}><strong>${t[0]} élève${t[0] > 1 ? "s" : ""} sur 10</strong> ${t[0] > 1 ? "avaient" : "avait"} ${fmBand(t)} de moyenne générale</li>`).join("")}</ul>
    <p class="muted small">Lycéens du ${esc(SERIE_TXT[serie])} entrés dans la formation, ${n > 1 ? `sur les ${n} dernières années` : "sur la dernière année"}.</p>`;
}
function ficheMoyennesCard(fm, r) {
  if (!fm) return "";
  const p = bacProfile(), serie = p && SERIE_TXT[p.serie] ? p.serie : null, vp = serie ? vxProfile(p) : null;
  const g = vp && vp.moyenne !== null && vp.moyenne !== undefined ? vp.moyenne : null;
  const bacs = Object.keys(SERIE_TXT).filter((b) => fm.bacs && fm.bacs[b]);
  const link = `<a href="${esc(r.fiche_url)}" data-cod="${esc(r.cod_aff_form)}" target="_blank" rel="noopener">fiche Parcoursup ↗</a>`;
  const head = `<h2>Moyennes de terminale des élèves entrés dans la formation</h2>`;
  if (!bacs.length) return `<div class="card" id="fm-card">${head}<p class="small">${fm.lue ? "La fiche Parcoursup de cette formation ne publie pas ces moyennes, ou ses chiffres ne comptent pas les mêmes candidats que ceux du ministère." : "La fiche Parcoursup de cette formation n'affiche pas ces moyennes, ou nous n'avons pas pu les lire."} Vérifiez sur la ${link}.</p></div>`;
  const mine = serie && bacs.includes(serie) ? serie : null, others = bacs.filter((b) => b !== mine);
  const place = mine && g !== null ? fmPlaceTxt(fm.bacs[mine].tranches, g) : "";
  const body = serie
    ? (mine ? fmBlock(fm.bacs[mine], mine, g) : `<p class="small">La fiche ne publie pas ces moyennes pour le ${esc(SERIE_TXT[serie])}.</p>`)
      + (place ? `<p>${place}</p><p class="muted small">Votre moyenne dans « Mon profil » est celle que vous visez au bac. La fiche compte la moyenne générale de terminale : les deux peuvent différer.</p>`
        : mine ? `<p class="small"><a href="#/profil">Indiquez votre moyenne dans « Mon profil »</a> pour la situer parmi ces tranches. Elle reste dans votre navigateur.</p>` : "")
      + (others.length ? `<details class="fm-more"><summary>Les autres bacs <span class="muted small">(pour comparer)</span></summary>${others.map((b) => `<h3>${esc(SERIE_TXT[b][0].toUpperCase() + SERIE_TXT[b].slice(1))}</h3>${fmBlock(fm.bacs[b], b, null)}`).join("")}</details>` : "")
    : bacs.map((b) => `<h3>${esc(SERIE_TXT[b][0].toUpperCase() + SERIE_TXT[b].slice(1))}</h3>${fmBlock(fm.bacs[b], b, null)}`).join("");
  return `<div class="card" id="fm-card">${head}${body}
    <p class="small">${FM_NOT_CHANCE}</p>
    <p class="muted small">Source : ${link}, chiffres publiés pour la campagne ${esc(fm.annee)}. La fiche fait foi.</p></div>`;
}
function moyenneCard(r) {
  const counts = Object.fromEntries(LADDER.map((m) => [m, r[`acc_${m}`] || 0]));
  const n = LADDER.reduce((a, m) => a + counts[m], 0);
  if (!n) return "";
  const p = bacProfile(), vp = p ? vxProfile(p) : null, g = vp ? vp.moyenne : null;
  const pm = g !== null ? positionMoyenne(counts, g) : null;
  const a = pm && Math.min(pm.normale, pm.uniforme), b = pm && Math.max(pm.normale, pm.uniforme);
  const head = pm ? `<p>Avec <strong>${moyenneText(g)}</strong>, ${Math.abs(b - a) < 0.0005 ? `<strong>${pc1(a)}</strong>` : `entre <strong>${pc1(a)}</strong> et <strong>${pc1(b)}</strong>`} des ${fmt(n)} admis nouveaux bacheliers ${esc(r.session)} dont la mention est connue, tous bacs confondus, avaient, selon cette estimation, une note au bac en dessous de la vôtre.${n < 20 ? ` <span class="badge warnb">peu d'admis (${fmt(n)}) : repère fragile</span>` : ""}</p>
      <p class="small">Ce qui est publié : ${pc1(pm.bornes[0])} avaient une mention plus basse que « ${esc(MENTION_SHORT[pm.band])} », ${pc1(pm.bornes[1])} avaient « ${esc(MENTION_SHORT[pm.band])} » ou moins. Votre position dans la mention est estimée entre ces deux chiffres.${g < 10 ? " Le bac au rattrapage est compté avec « sans mention » : il se lit en bas de cette mention." : ""}</p>`
    : `<p class="small">${p ? `<a href="#/profil">Indiquez votre moyenne visée dans « Mon profil »</a>` : `<a href="#/profil">Créez votre profil et indiquez votre moyenne visée</a>`} pour vous placer sur cette courbe, à l'intérieur de votre mention.</p>`;
  return `<div class="card"><h2>Votre moyenne parmi tous les admis ${esc(r.session)} (tous bacs, pour comparer)</h2>${head}
    ${lineLegend([{ name: "estimation : courbe centrée au milieu de chaque mention", color: "var(--c1)", dash: "" }, { name: "estimation : répartition égale dans la mention", color: "var(--c3)", dash: "6 4" }])}
    ${moyenneChart(counts, g)}
    <p class="muted small">Les points sont publiés (part des admis avec chaque mention ou moins) ; entre deux points, les notes ne sont pas publiées et les deux courbes donnent la fourchette. Tous bacs confondus : les mentions ne sont pas publiées par série. Des repères, pas des chances d'admission.</p></div>`;
}
// R5: the range of the two within-band hypotheses (all bacs: mentions are not published by series), said as an estimation
// R5: the range of the two within-band hypotheses (all bacs: mentions are not published by series), said as an estimation.
// « Où je me situe » prints it under the bac général cell (PR 11 removed it with Mes vœux's column; red team OU7 since)
function moyRange(pos) {
  if (!pos) return "";
  const a = Math.min(pos.normale, pos.uniforme), b = Math.max(pos.normale, pos.uniforme);
  return estimTag(`avec votre moyenne : ${Math.abs(b - a) < 0.005 ? pc1(a) : `${pc1(a)} – ${pc1(b)}`} (tous bacs)`, true);
}
// with an average (f.position, set by relire) the bounds are read INSIDE the mention: an estimate, never « exact » nor « publié »
function bgCell(f) {
  if (!f.spos) {
    // audit 8 fourth pass (Yanis): no « [a ; b] · n=3 » for a 17-year-old; the margin stays in the title, the count is said in words
    return `${pc1(f.cdf)}<div class="muted small" title="Marge d'échantillonnage : ${pc1(f.cdf_ci[0])} – ${pc1(f.cdf_ci[1])}">tous bacs · ${f.n_known < 30 ? `seulement ${fmt(f.n_known)} admis : chiffre fragile` : `${fmt(f.n_known)} admis`}</div>`;
  }
  const b = f.spos, exact = b.width < 0.005;
  return `<strong>${exact ? pc1(b.bounds[0]) : `${pc1(b.bounds[0])} – ${pc1(b.bounds[1])}`}</strong>
    <div class="muted small" title="${f.position ? "Estimation : calculée pour votre moyenne à l'intérieur de votre mention" : exact ? "Valeur exacte" : "Encadrement exact : toute répartition compatible avec les chiffres publiés tombe dans cet intervalle"} ; marge d'échantillonnage ${pc1(b.ci[0])} – ${pc1(b.ci[1])}${Math.abs((f.cdf ?? 0) - b.cdf_used) >= 0.005 ? ` ; tous bacs confondus : ${pc1(f.cdf)}` : ""}">sur ${fmt(b.n)} admis ${{ bg: "du bac général", bt: "du bac techno", bp: "du bac pro" }[f.serie || "bg"]}${b.n < 30 ? " : chiffre fragile" : ""}</div>`;
}

// audit 8 fourth pass (Inès, bac pro): an open licence shows a high access; it says nothing of success after it
const LICENCE_REUSSITE = "Une licence accepte souvent presque tous les candidats : un accès élevé ne dit rien de la réussite. Sur la fiche, la carte « Réussite en licence » montre le passage en deuxième année dans cette université.";
const PC_MORE = ["Mention exacte", "Bac général", "Part de votre série", "Boursiers", "Groupe d'appel", "Repère", "Évolution"];
// 31 December 2026: which formation a row is, in the search card's own words (carte.nom_carte: title, mention the title does not say, parcours);
// four « Institut Catholique de Lille · Droit » were four degrees. When the source gives the same words to two offers of one school and
// town, each says its Parcoursup number. `memes` = the keys said more than once (situeMemes)
const situeMention = (f) => (carteMentionTail(f) ? ` · ${f.mention}` : "");
const situeTitre = (f) => `${titreCourt(f.formation)}${situeMention(f)}`;
// once per row: 3,000 of them, asked for the list, the chart and the buttons
const SITUE_MOTS = new WeakMap();
function situeMots(f) {
  if (!SITUE_MOTS.has(f)) SITUE_MOTS.set(f, [situeTitre(f), f.precision].filter(Boolean).join(" · "));
  return SITUE_MOTS.get(f);
}
const situeCle = (f) => [f.etablissement, f.ville, situeMots(f)].join("|").toLowerCase();
function situeMemes(F) {
  const vus = new Set(), memes = new Set();
  for (const f of F) { const k = situeCle(f); (vus.has(k) ? memes : vus).add(k); }
  return memes;
}
const situeNumero = (f, memes) => (memes && memes.has(situeCle(f)) ? `n° Parcoursup ${f.cod_aff_form}` : "");
// the card's words for a fee-charging private establishment (Plan B's rule, carte.statut_of), else the fee its fiche prints (fraisBadge)
const situePayant = (f) => (f.statut === "prive" ? STATUT_LABEL.prive : "");
const situeFrais = (f) => (situePayant(f) ? `<span class="badge warnb" title="${esc(PAID_HELP)}">${esc(situePayant(f))}</span>` : fraisBadge(f.cod_aff_form));
const situeNomHtml = (f, memes) => `<div class="small sit-nom">${titreHtml(f.formation)}${esc(situeMention(f))}</div>${f.precision || situeNumero(f, memes) ? `<div class="small sit-prec">${esc([f.precision, situeNumero(f, memes)].filter(Boolean).join(" · "))}</div>` : ""}`;
// a button's accessible name, its visible words first (an attribute: hidden words in a wide table make the whole page wider on a tablet)
const situeBouton = (f, memes, mots) => nomDe({ formation: [situeMots(f), situeNumero(f, memes)].filter(Boolean).join(", "), etablissement: f.etablissement }, mots);
function scatter(F, onPick, memes) {
  const avg = vxProfile(store.get("profile", {}) || {}).moyenne !== null;   // R5 (review): the student's own average, never the rattrapage's implicit 10
  const W = 640, H = 420, L = 46, R = 14, T = 14, B = 40, Z = JV.zone_rules;
  const x = (v) => L + (W - L - R) * v / 100, y = (v) => T + (H - T - B) * (1 - v);
  const rect = (x0, x1, y0, y1, c) => `<rect x="${x(x0)}" y="${y(y1)}" width="${x(x1) - x(x0)}" height="${y(y0) - y(y1)}" fill="${c}" opacity=".10"/>`;
  let g = rect(0, 100, 0, 1, ZONES.cible.color)
    + rect(0, Z.ambitieux_access, Z.hors_profil_cdf, 1, ZONES.ambitieux.color)
    + rect(0, 100, Z.hors_profil_cdf, Z.ambitieux_cdf, ZONES.ambitieux.color)
    + rect(Z.securite_access, 100, Z.securite_cdf, 1, ZONES.securite.color)
    + rect(0, 100, 0, Z.hors_profil_cdf, ZONES.hors_profil.color);
  for (let k = 0; k <= 4; k++) {
    g += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(k / 4)}" y2="${y(k / 4)}"/><text x="${L - 6}" y="${y(k / 4) + 4}" text-anchor="end">${k * 25} %</text>`;
    g += `<text x="${x(k * 25)}" y="${H - B + 16}" text-anchor="middle">${k * 25}</text>`;
  }
  const se = (F[0] && F[0].serie) || "bg";
  // owner, 2026-11-19 (Codex): the x axis is the rate the zone is read on, so a point always sits in the region of its own zone
  // (but « Accès très ouvert », read on the rate alone: the legend says it)
  g += `<text x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle">${se === "bg" ? (F.some((f) => f.taux_zone_source) ? "Taux d'accès de votre paire de spécialités, sinon du bac général, sinon officiel (%)" : "Taux d'accès officiel (phase principale, %)") : (F.some((f) => f.taux_zone_source) ? `Taux d'accès publié pour les ${SERIE_SHORT[se]}, sinon estimé (%)` : `Accès estimé pour les ${SERIE_SHORT[se]} (%)`)}</text>`;
  g += `<text transform="translate(12 ${(T + H - B) / 2}) rotate(-90)" text-anchor="middle">Part des ${SERIE_SHORT[se]} admis ${avg ? "sous votre moyenne (estim.)" : "avec votre mention ou moins"}</text>`;
  F.forEach((f, i) => {
    const tx = tauxZone(f);
    if (tx == null || pos(f) == null) return;
    // R4 (review): the three zones are filled shapes (paler when uncertain or under 10 admits), every other reading an empty ring
    const c = ZONES[f.zone].color, filled = ZONE_FILLED.includes(f.zone), weak = f.uncertain || f.small_cohort;
    if (f.spos && f.spos.width >= 0.01) g += `<line x1="${x(tx)}" x2="${x(tx)}" y1="${y(f.spos.bounds[0])}" y2="${y(f.spos.bounds[1])}" stroke="${c}" stroke-width="2" opacity=".55"/>`;
    g += zoneShape(f.zone, x(tx), y(pos(f)), f.home_academie ? 6 : 4.5, `data-i="${i}" fill="${filled ? c : "var(--surface)"}"${filled && weak ? ' fill-opacity=".35"' : ""} stroke="${c}" stroke-width="${filled ? (f.home_academie ? 3 : 1.5) : 2}" style="cursor:pointer"`).replace(/^<(\w+)([^]*)\/>$/, (_, tag, attrs) => `<${tag}${attrs}><title>${esc(f.etablissement)} — ${esc([situeMots(f), f.ville, situeNumero(f, memes), situePayant(f)].filter(Boolean).join(" · "))}\nTaux d'accès ${fmt(f.taux_acces_ens)} %${f.taux_zone_source ? ` · ${zonePublie(f.taux_zone_source) ? `taux lu en ${esc(f.taux_zone_source.session)}` : f.taux_zone_source.source === "autres" ? "ligne « autres paires »" : "votre paire"} ${ficheTxt(f.taux_zone_source)}` : ""} · ${f.position && avg ? "sous votre moyenne (estim.)" : "avec votre mention ou moins"} ${f.spos ? `${pc1(f.spos.bounds[0])}–${pc1(f.spos.bounds[1])} des ${SERIE_SHORT[f.serie || "bg"]}` : `${pc1(f.cdf)} (tous bacs)`}\n${ZONES[f.zone].label}${f.uncertain ? " (incertain)" : ""}${f.small_cohort ? ` · ${SMALL_COHORT_TXT}` : ""}</title></${tag}>`);
  });
  setTimeout(() => document.querySelectorAll("svg.positioning [data-i]").forEach((el) => { el.onclick = () => onPick(F[+el.dataset.i]); }));
  return `<svg class="chart positioning" viewBox="0 0 ${W} ${H}" style="max-width:760px" role="img" aria-label="Où je me situe : chaque formation selon son taux d'accès et la part des admis avec votre mention ou moins, sa forme et sa couleur donnent sa zone">${g}</svg>`;
}

function spark(trend, key, scale = 1, cutInd = null) {
  // One slot per campaign (2022-2025): missing campaigns and null values break the line,
  // never interpolated, consistent with the evolution charts.
  const years = META.years, by = Object.fromEntries(trend.map((t) => [t.session, t[key]]));
  const vals = years.map((y) => (by[y] === undefined ? null : by[y]));
  if (vals.filter((v) => v != null).length < 1) return "";
  const xs = (i) => 3 + i * 54 / Math.max(1, years.length - 1), ys = (v) => 16 - 14 * Math.min(1, v / scale);
  let d = "", pen = false, dots = "";
  const cut = cutInd ? ruptureCut(years, cutInd) : -1;      // sprint A3: no segment across a change of calculation
  vals.forEach((v, i) => {
    if (v == null) { pen = false; return; }
    if (i === cut) pen = false;
    d += `${pen ? "L" : "M"}${xs(i)},${ys(v)}`; pen = true;
    dots += `<circle cx="${xs(i)}" cy="${ys(v)}" r="1.6" fill="var(--ink)"/>`;
  });
  return `<svg viewBox="0 0 60 18" style="width:60px;height:18px"><path d="${d}" fill="none" stroke="var(--ink)" stroke-width="1.5"/>${dots}<title>${years.map((y, i) => `${y} : ${vals[i] == null ? "n.d." : (scale === 1 ? pc1(vals[i]) : fmt(vals[i]) + " %")}`).join("\n")}${cut > 0 ? `\nCalcul changé à partir de ${years[cut]} : pas comparable aux années d'avant` : ""}</title></svg>`;
}

async function viewParcours() {
  if (isReo(store.get("profile", null))) return viewReorientation("", "");   // sprint 21: no positioning by bac outside terminale
  const mk = "parcours:loading";                                     // R1 review: a late answer never draws over another page
  $view.dataset.rendered = mk;
  // audit 8 tenth pass (lot X): vocab, stage 1, stage 2 and the lycées are asked AT ONCE (one after the other: 6.2 s on a phone,
  // budget 5 s); none of the requests reads another's answer
  const jvP = JV ? Promise.resolve(JV) : api("/api/journey/vocab");
  const hasProfile = !!store.get("profile", null);                   // lot 3: a stored profile folds the form under one line
  const p = store.get("profile", { spe1: "MATHS", spe2: "SES", mention: "ab", academie: "", boursier: false });
  const show = new Set(store.get("gates", ["predilection", "accessible"]));
  const allF = store.get("allFilieres", false);
  const serie = ["bg", "bt", "bp"].includes(p.serie) ? p.serie : "bg";   // stored profile: never trusted
  const sq = serie === "bg" ? `spe1=${encodeURIComponent(p.spe1)}&spe2=${encodeURIComponent(p.spe2)}` : `serie=${encodeURIComponent(serie)}`;
  const pairOk = serie !== "bg" || p.spe1 !== p.spe2;
  const drill = store.get("drill", null);
  const s1P = pairOk ? api(`/api/journey/stage1?${sq}`) : Promise.resolve(null);
  const s2P = pairOk && drill ? api(`/api/journey/stage2?${sq}${voieParam(p)}&${mentionParams(new URLSearchParams(), vxProfile(p))}&type=${encodeURIComponent(drill.type)}&academie=${encodeURIComponent(p.academie || "")}`) : Promise.resolve(null);
  const lyP = p.lycee ? loadLycees().catch(() => null) : Promise.resolve(null);   // the card says the lycée is unavailable
  const [jv, s1, s2raw] = await Promise.all([jvP, s1P, s2P]);
  JV = JV || jv;
  if ($view.dataset.rendered !== mk) return;
  // owner, 2026-12-27: a filière the LPS replaces, chosen on an earlier visit, opened « 0 formations » and an empty table
  const lps = !!(s1 && drill && (s1.lps || []).includes(drill.type));
  const s2 = s1 && s2raw && !lps ? stage2Local(s2raw, p) : null;
  // sprint 10: the positioning answers are served by the CDN, so the page sends the audience count itself
  if (s1) track("journey", { stage: "stage1" });
  if (s2) track("journey", { stage: "stage2" });
  const W = voeux.get();
  const onlyHome = !!p.academie && store.get("onlyHome", false);   // never filter without an académie
  const F = s2 ? s2.formations.filter((f) => f.zone !== "non_ouvert" && (!onlyHome || f.home_academie)) : [];
  const memes = situeMemes(F);
  const closed = s2 ? s2.formations.filter((f) => f.zone === "non_ouvert").length : 0;
  const pas = pasDeListe(F.length, store.get("allPositions", false), 20, 80);   // lot 3: 20 rows first (5 on a phone), the rest on request
  const vp = vxProfile(p);                                           // R5: the band set by the average, when there is one
  const mLabel = `${JV.mentions.find((m) => m.code === vp.mention)?.label || ""}${vp.moyenne !== null ? `, moyenne visée ${moyenneText(vp.moyenne)}` : ""}`;
  // audit 11, PR 4: the list went from the easiest to the hardest without saying it; the search never ranks by chances, this page no more
  const chez = villeDepart();
  const kmPos = (f) => (chez && f.lat != null && f.lon != null ? haversineKm(chez.lat, chez.lon, f.lat, f.lon) : 1e9);
  await lyP;
  if ($view.dataset.rendered !== mk) return;
  $view.dataset.rendered = "parcours";
  const nuage = s2 ? scatter(F, (f) => pin(f), memes) : "", points = nuage.split(' data-i="').length - 1;      // a formation without a figure has no point; drawn after the last wait, its clicks are bound right after
  $view.innerHTML = `<div class="card"><h1>Où je me situe</h1><p class="small">Les filières qui recrutent votre profil, puis chaque formation située parmi ses admis des années passées. Des repères, pas des chances d'admission.</p></div>
  <div class="card"><h2>1 · Mon profil</h2>${hasProfile ? `<p class="home-profile"><span>Lu pour : <strong>${profileLine(vp, serie)}</strong></span><a class="btnlink" href="#/profil">Modifier mon profil</a></p>`
      : `<p class="home-profile"><span>Exemple avec un bac général Mathématiques + SES, mention assez bien : <strong>créez votre profil</strong> pour lire ces chiffres pour vous.</span><a class="btnlink" href="#/profil">Créer mon profil</a></p>`}${mathsExpertesNote(p, serie)}
    ${!s1 ? `<div class="warn">Vos deux spécialités sont identiques : <a href="#/profil">choisissez deux spécialités distinctes dans « Mon profil »</a>.</div>` : serie === "bg"
      ? `<p class="small muted">Spécialités ${esc(s1.doublette.split("+").map(speName).join(" + "))} : ${fmt(s1.national.candidates)} candidats bacheliers généraux sur ${s1.national.years} campagnes, ${pc1(s1.national.national_share)} des admis, taux de proposition toutes filières confondues ${pc1(s1.national.offer_rate)}.</p>`
      : `<p class="small muted">${fmt(s1.national.accepted)} ${SERIE_SHORT[serie]} admis sur ${s1.national.years} campagnes, ${pc1(s1.national.national_share)} des nouveaux bacheliers admis. Le ministère regroupe toutes les séries ${serie === "bt" ? "technologiques (STMG, STI2D, ST2S…)" : "et spécialités du bac professionnel"} : ces chiffres nationaux ne peuvent pas les distinguer. ${tip("serie_offer")}</p>
        <p class="small">Une part faible veut dire « rare », pas « fermé ». ${LICENCE_REUSSITE} Le chiffre de votre bac publié dans le rapport du jury de chaque formation s'affiche sur sa fiche et dans « Mes vœux »${p.voie ? "" : ` : indiquez votre ${serie === "bt" ? "série et vos spécialités" : "spécialité de bac pro"} dans <a href="#/profil">« Mon profil »</a>`}.${serie === "bp" ? ` Beaucoup de BTS se préparent aussi en apprentissage : <a href="#/carte/${encodeURIComponent("BTS - BTSA - BTSM")}">voir les offres sur la carte</a> (filtre « Apprentissage »).` : ""}</p>`}</div>
  ${lyceeCard(p)}
  ${s1 ? `<div class="card"><h2>2 · Filières qui recrutent ${serie === "bg" ? (hasProfile ? "vos deux spécialités" : "ces deux spécialités") : `les ${SERIE_SHORT[serie]}`} ${tip(serie === "bg" ? "journey_stage1" : "serie_offer")} ${tip("journey_gate")}</h2>${serie === "bg" ? exampleWords(stage1Matrix(s1, show, allF), hasProfile) : stage1SeriesMatrix(s1, show, allF)}</div>` : ""}
  ${s2 ? `<div class="card" id="stage3"><h2>3 · Positionnement : ${esc(typeName(drill.label))} ${tip("journey_cdf")} ${tip(serie === "bp" ? "journey_zones:bp" : "journey_zones")}</h2>
    <p class="small muted">Mention visée : ${esc(mLabel)}. ${fmt(F.length)} formations en ${s2.session}, profils cumulés sur ${yearsSpan()}. Chaque point est placé parmi les ${SERIE_SHORT[serie]} admis ; le trait vertical montre l'encadrement exact quand les données ne permettent pas d'être plus précis. Les formes pâles sont incertaines (avec une autre lecture des chiffres, la zone pourrait changer) ou ont fait entrer moins de ${SMALL_COHORT} élèves de votre bac ; un anneau vide est hors de ces repères${serie !== "bg" ? " ; l'axe horizontal est l'accès estimé pour votre série, pas le taux d'accès officiel" : ""}${p.academie ? " ; les cercles épais sont dans votre académie" : ""}. Cliquez sur un point pour l'ajouter à « Mes vœux ».${closed ? ` ${closed} formation(s) fermées à votre série par leurs groupes d'appel${serie === "bg" ? ` ou parce que les bacheliers généraux y représentent moins de 5 % des admis ${yearsSpan()} (ex. CPGE ECT)` : ""} sont exclues.` : ""}</p>
    <div class="toolbar">${p.academie ? `<label><input type="checkbox" id="oh" ${onlyHome ? "checked" : ""}> Seulement l'académie ${acadDe(p.academie)}</label>` : ""}<a href="#/carte/t/${encodeURIComponent(drill.type)}">Voir ces formations sur la carte →</a></div>
    <div class="legend">${Object.entries(ZONES).map(([k, z]) => `<span style="color:${z.color}">${zoneMark(k)}<span class="lg-text">${z.label} (${F.filter((f) => f.zone === k).length})</span></span>`).join("")}</div>
    ${F.some((f) => f.zone === "ouvert") ? '<p class="small muted">Le losange « Accès très ouvert » se lit sur le taux seul : il peut se trouver dans l\'aire d\'une autre zone.</p>' : ""}
    ${zoneLegend()}
    ${repereNote(s2.calibration) ? `<details class="more-card"><summary class="small">Comment les fourchettes « Repère » ont été testées</summary>${repereNote(s2.calibration, serie === "bg" && localAverage(vp) === null ? vp.mention : null)}</details>` : ""}
    ${narrow() ? `<details class="pc-plot"><summary>Voir le nuage de points</summary>${nuage}</details>` : nuage}
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Formation</th><th>Zone</th><th class="num">Taux lu pour votre bac ${tip("serie_offer")}</th><th class="num">${serie === "bg" ? "Bacs généraux" : serie === "bt" ? "Bacs technos" : "Bacs pros"} admis ${vp.moyenne !== null ? "sous votre moyenne (estimation)" : "avec votre mention ou moins"} ${tip("journey_bg")}</th><th class="num">Mention exacte</th><th class="num">${serie === "bg" ? "Bac général" : `Part ${SERIE_SHORT[serie]}`}</th><th class="num">${p.boursier ? "<strong>Boursiers</strong>" : "Boursiers"}</th><th>Votre groupe d'appel ${tip("journey_groups")}</th>${s2.calibration && !s2.calibration.passee ? `<th>Repère ${esc(s2.calibration.target)} ${tip("repere")}</th>` : ""}<th>Évolution</th><th><span class="sr-only">Actions</span></th></tr>
    ${F.slice().sort((a, b) => (b.home_academie ? 1 : 0) - (a.home_academie ? 1 : 0) || kmPos(a) - kmPos(b) || FR_COLL.compare(carteSortName(a), carteSortName(b))).slice(0, pas.montre).map((f) => `<tr><td><a href="#/f/${esc(f.cod_aff_form)}">${esc(f.etablissement)}<span class="sr-only">, ${esc(situeMots(f))}</span></a>${situeNomHtml(f, memes)}<div class="muted small">${esc(f.ville)}${f.home_academie ? ' · <span class="badge exact">votre académie</span>' : ""}${p.lycee && f.cod_uai === p.lycee.uai ? ` · <span class="badge exact">dans votre lycée${f.pct_etab_orig != null ? ` · ${fmt(f.pct_etab_orig)} % des admis en venaient` : ""}</span>` : ""}${f.non_selective && f.home_academie ? ` · ${fmt(f.pct_aca_orig)} % d'admis de l'académie` : ""}</div>${situeFrais(f)}${offerBadges(f, true)}</td>
      <td data-label="Zone">${zoneBadgeOf(f)}${zoneAxisNote(f)}${f.rate_fragile ? ' <span class="badge warnb" title="Moins de 20 candidats de votre série : taux fragile">peu de candidats</span>' : ""}${f.rare_for_serie ? ` <span class="badge warnb" title="Moins de 5 % des admis ${yearsSpan()} viennent de votre série">rare pour les ${SERIE_SHORT[serie]}</span>` : ""}${serie === "bg" && f.limited_comparability && !f.spos ? ' <span class="badge warnb" title="Moins de 50 % de bacheliers généraux parmi les admis : la distribution des mentions mêle surtout d\'autres séries">peu de bacheliers généraux parmi les admis</span>' : ""}</td>
      <td class="num" data-label="Taux lu pour votre bac">${situeTaux(f, serie)}</td><td class="num" data-label="${vp.moyenne !== null ? "Admis sous votre moyenne (estimation)" : "Admis avec votre mention ou moins"}">${bgCell(f)}${moyRange(f.position)}</td>
      <td class="num" data-label="Mention exacte">${pc1(f.exact_share)}</td><td class="num" data-label="${serie === "bg" ? "Bac général" : "Part de votre série"}">${pc1(serie === "bg" ? f.pct_bg : f.pct_serie)}</td><td class="num" data-label="Boursiers">${pc1(f.pct_boursiers)}</td>
      <td class="small" data-label="Groupe d'appel">${f.group && !f.group.ambiguous ? `${esc(String(f.group.label).replace(/\bseries\b/g, "séries"))}<div class="muted">dernier appelé : rang ${fmt(f.group.last_called_rank)}</div>` : '<span class="muted">non déterminé</span>'}</td>
      ${s2.calibration && !s2.calibration.passee ? `<td class="small" data-label="Repère">${repereCell(f, serie, vp.mention)}</td>` : ""}
      <td data-label="Évolution">${spark(f.trend, "cdf")}${spark(f.trend, "taux_acces_ens", 100, RUPT_TAUX)}</td>
      <td class="acts"><button data-pin="${esc(f.cod_aff_form)}" class="small" ${situeBouton(f, memes, W.includes(f.cod_aff_form) ? "dans mes vœux" : "ajouter à mes vœux")}>${W.includes(f.cod_aff_form) ? "dans mes vœux" : "ajouter à mes vœux"}</button>${PLANB_ZONES.includes(f.zone) ? `<button type="button" data-planb="${esc(f.cod_aff_form)}" class="small planb-btn" aria-expanded="false" ${situeBouton(f, memes, "Voir un plan B")}>Voir un plan B</button>` : ""}</td></tr>`).join("")}
    </table></div>${pas.bouton ? `<p>${pasBouton("allpos", pas, "formations", `Afficher ${F.length > 80 ? "les 80 premières" : `les ${fmt(F.length)}`} formations`, narrow() ? "Réduire" : "Afficher les 20 premières formations")}</p>` : ""}
    ${F.length > pas.montre ? `<p class="muted small">${narrow() ? `${pas.montre} formations affichées sur ${fmt(F.length)}. Le nuage de points, à ouvrir plus haut, ${points === F.length ? "les montre toutes" : `montre toutes celles dont nous avons les chiffres (${fmt(points)})`}.`
      : `${pas.montre} premières formations affichées ; le nuage de points les montre toutes.`}</p>` : ""}
    <p class="muted small" id="pc-ordre">Ordre de la liste : ${p.academie ? "votre académie d'abord, puis " : ""}${chez ? `de la plus proche à la plus éloignée de ${esc(chez.nom)}` : "par nom"}, jamais par chances.</p>
    ${p.boursier ? `<p class="small muted">Boursier : la part de boursiers parmi les admis est affichée à titre d'information ; aucun ajustement n'est appliqué. Le taux minimum de boursiers, quand la fiche Parcoursup en publie un, est sur la page de la formation, dans « Places réservées ».</p>` : ""}</div>` : lps ? `<div class="card" id="stage3"><h2>3 · Positionnement : ${esc(typeName(drill.label))}</h2><p>${lpsPhrase()}</p></div>` : s1 ? `<div class="card" id="stage3-vide"><h2>3 · Positionnement</h2><p class="muted">Choisissez une filière ci-dessus pour voir où vous vous situez dans chacune de ses formations.</p></div>` : ""}
  <div class="card"><h2>4 · Mes vœux</h2><p id="wishlist">${W.length ? `${fmt(W.length)} formation${W.length > 1 ? "s" : ""} dans votre liste.` : "Votre liste est vide : ajoutez des formations depuis le tableau ou un plan B."} <a href="#/voeux">Voir la lecture de ma liste pour ce profil →</a></p>
    <p class="muted small">La liste est relue pour votre profil actuel à chaque visite (${VOEUX_PARCOURSUP_MAX} vœux au maximum sur Parcoursup, hors sous-vœux ; jusqu'à ${voeux.MAX} formations suivies ici).</p></div>${nextSteps("parcours")}${feedbackBox("parcours")}`;

  function pin(f, rerender = true) {
    if (!voeux.add(f.cod_aff_form)) { if (voeux.get().length >= voeux.MAX) announceLimit(`${voeux.MAX} formations au maximum : retirez-en une dans « Mes vœux » d'abord.`, document.getElementById("wishlist")); return; }
    if (rerender) gardeFocus(viewParcours(), [`[data-pin="${f.cod_aff_form}"]`, "h1"], listeDit(false, true, voeux.get().length, "votre liste de vœux"));
  }

  $view.querySelectorAll("[data-gate]").forEach((el) => { el.onchange = () => { el.checked ? show.add(el.dataset.gate) : show.delete(el.dataset.gate); store.set("gates", [...show]); gardeFocus(viewParcours(), [`[data-gate="${el.dataset.gate}"]`, "h1"]); }; });
  $view.querySelectorAll("[data-type]").forEach((el) => { el.onclick = async () => { if (narrow() && !(drill && drill.type === el.dataset.type)) store.set("allPositions", false); store.set("drill", { type: el.dataset.type, label: el.dataset.label }); const geste = gardeFocus.geste; await viewParcours(); if (geste === gardeFocus.geste) document.getElementById("stage3")?.scrollIntoView({ behavior: "smooth" }); gardeFocus(null, ["#stage3 h2"], "", false); }; });
  // a type of diploma ticked earlier (« BTS ») would leave this list empty: cleared, as the job pages' button does
  const bpp = $view.querySelector("#bp-prepas a"); if (bpp) bpp.onclick = () => { store.set("carteSel", { d: [], m: {} }); carteUI.sel = null; };
  // the first row added, or the last one kept: never the button, now far below
  const lierPas = (id, garde, table, titre) => { const b = document.getElementById(id); if (b) b.onclick = () => { garde(JSON.parse(b.dataset.garde)); gardeFocus(viewParcours(), [`${table} ${b.dataset.ligne}`, titre]); }; };
  lierPas("allf", (v) => store.set("allFilieres", v), "table.stack", "h1");
  lierPas("allpos", (v) => store.set("allPositions", v), "#stage3 table.stack", "#stage3 h2");
  // audit 8 seventh pass (Yanis, Inès): on a phone each row stacked nine figures; the zone, the rate read for the bac and the
  // admits at the mention stay, the others fold under « Plus de chiffres » (the same cells, moved; nothing recomputed)
  if (narrow()) $view.querySelectorAll("#stage3 table.stack tr").forEach((tr) => {
    const cells = [...tr.children].filter((td) => PC_MORE.includes(td.dataset.label));
    if (!cells.length) return;
    const td = document.createElement("td");
    td.className = "pc-more-td";
    td.innerHTML = '<details class="pc-more"><summary class="small">Plus de chiffres</summary></details>';
    const box = td.firstChild;
    for (const c of cells) {
      const div = document.createElement("div");
      div.className = "small";
      div.innerHTML = `<span class="muted">${esc(c.dataset.label)} : </span>${c.innerHTML}`;
      box.appendChild(div);
      c.remove();
    }
    tr.insertBefore(td, tr.querySelector("td.acts"));
  });
  // "Voir un plan B": the same programme elsewhere, more accessible, opened under the row
  $view.querySelectorAll("[data-planb]").forEach((el) => {
    const nom = (el.getAttribute("aria-label") || "").replace(/^Voir un plan B/, "");
    const dit = (mots) => { el.textContent = mots; el.setAttribute("aria-label", mots + nom); };      // the accessible name follows the words
    el.onclick = () => {
      const tr = el.closest("tr");
      const open = tr.nextElementSibling?.classList.contains("planb-row") ? tr.nextElementSibling : null;
      if (open) { open.remove(); dit("Voir un plan B"); el.setAttribute("aria-expanded", "false"); return; }
      const row = document.createElement("tr");
      row.className = "planb-row";
      row.innerHTML = `<td colspan="${tr.children.length}"><div class="planb-inline" aria-live="polite"></div></td>`;
      tr.after(row);
      dit("Masquer le plan B");
      el.setAttribute("aria-expanded", "true");
      track("action", { a: "planb" });
      const box = row.querySelector(".planb-inline");
      loadPlanB(el.dataset.planb, { box, profile: { ...p, serie }, inline: true, onPin: (a) => {
        pin({ cod_aff_form: a.cod_aff_form }, false);
        const b = box.querySelector(`[data-pbpin="${CSS.escape(a.cod_aff_form)}"]`);
        if (b && voeux.has(a.cod_aff_form)) b.textContent = "dans mes vœux";
        const list = document.getElementById("wishlist");
        if (list) list.innerHTML = `${fmt(voeux.get().length)} formation${voeux.get().length > 1 ? "s" : ""} dans votre liste. <a href="#/voeux">Voir la lecture de ma liste pour ce profil →</a>`;
      } });
    };
  });
  $view.querySelectorAll("[data-pin]").forEach((el) => { el.onclick = () => pin(F.find((f) => f.cod_aff_form === el.dataset.pin)); });
  const oh = document.getElementById("oh"); if (oh) oh.onchange = () => { store.set("onlyHome", oh.checked); gardeFocus(viewParcours(), ["#oh", "#stage3 h2"]); };
}

// ---- R1 (owner, 2026-11-11): "Mon profil", the one place the profile is edited, every field explained -------------------
// The first save is explicit (nothing is read for the student before it); once a profile exists, each change is saved at once.
// The profile stays in this browser: zones are read by sending the bac, specialties, mention and académie (no-store answers, no
// audience figure carries them); the lycée is searched here and never sent. Same validation as everywhere (vxProfile).
// audit 7 round 4 (Léa): a new profile has NO specialty nor mention chosen for the student (a hurried student saved Maths + SES,
// « assez bien » without choosing): the lists open on « Choisissez » and the form cannot be saved until they are picked
const PF_DEFAULT = { serie: "bg", spe1: "", spe2: "", mention: "", academie: "", boursier: false, statut: "terminale" };
// owner, 2026-12-30: what to do once the profile is saved: real buttons (the former step was an 18 px link in the text). One yellow button a page:
// the way back to the formation the student came from, else the first step
function pfSuite(p, retour) {
  const pas = isReo(p) ? [["#/reorientation", "Voir les formations"], ["#/interets", "Je ne sais pas quoi faire"]]
    : [["#/parcours", "Voir où je me situe", "Les filières qui recrutent votre profil, puis leurs formations avec votre zone."],
      ["#/carte", "Chercher une formation", "Vous avez déjà une idée : un diplôme, une ville, une école."],
      ["#/interets", "Je ne sais pas quoi faire", "Partez de ce que vous aimez."]];
  return `<div class="pf-suite"><h2>Et maintenant ?</h2>${retour}${pas.map(([href, mots, aide], i) => `<div><a class="btnlink${i || retour ? "" : " primary"}" href="${href}"${aide ? ` aria-describedby="pf-pas-${i}"` : ""}>${mots}</a>${aide ? `<p class="small" id="pf-pas-${i}">${aide}</p>` : ""}</div>`).join("")}</div>`;
}
// a stored profile refused only for its missing mention: the form keeps the rest, nothing is saved before « Enregistrer »
function profilSansMention() {
  let p = null;
  try { p = JSON.parse(lsStore().getItem("profile")); } catch (_) { return null; }
  return !profileOk(p) && p && typeof p === "object" && profileOk({ ...p, mention: "ab" }) ? { ...p, mention: "", moyenne: null } : null;
}
async function viewProfil(vers) {      // vers: « fin », the end of a shared session (« Mes vœux » leads to it)
  const monSeq = ++profilSeq, effaceInit = effaceOnglet === "profil";
  if (effaceInit) effaceOnglet = "";
  let effaceMsg = effaceInit ? EFFACE_ONGLET_MSG : "";
  partageDemande = ""; partageFini = false; autreEtape = "";
  $view.dataset.rendered = "profil:loading";                           // marker before the first await (navigation races)
  JV = JV || await api("/api/journey/vocab");
  if ($view.dataset.rendered !== "profil:loading") return;
  if (monSeq !== profilSeq) return;
  let draft = profilSansMention(), justSaved = false, confirmErase = false, confirmEraseAll = false, eraseSeul = false;
  const sugg = store.get("profilDraft", null);                        // the lycée picked from a search, before any profile (review)
  if (sugg) {
    store.set("profilDraft", null);
    const l = sugg.lycee;
    if (l && typeof l === "object" && ["uai", "nom", "commune"].every((k) => typeof l[k] === "string"))
      draft = { lycee: { uai: l.uai, nom: l.nom, commune: l.commune }, academie: JV.academies.includes(sugg.academie) ? sugg.academie : "" };
  }
  const draw = (focusName) => {
    const held = focusName ? pfHold(document.getElementById("pf"), document.activeElement) || { name: focusName } : null;
    // at the keyboard, the fold that holds the focus stays open: emptied (« boursier » unticked), it closed on the box just pressed
    const plis = () => [...$view.querySelectorAll("#pf .pf-fold")], pli = gardeFocus.clavier ? plis().findIndex((x) => x.contains(document.activeElement)) : -1;
    const raw = store.get("profile", null);
    const has = !!raw && typeof raw === "object" && !Array.isArray(raw);
    const p = has ? vxProfile(raw) : { ...PF_DEFAULT, ...(draft || {}) };
    const serie = ["bg", "bt", "bp"].includes(p.serie) ? p.serie : "bg";
    const uses = isReo(p) ? `<li><strong>Je me réoriente</strong>l'accès estimé hors terminale de chaque formation, sans zone</li>
        <li><strong>Fiche d'une formation</strong>l'accès estimé pour les candidats qui ne sont pas en terminale</li>
        <li><strong>Mes vœux</strong>votre liste relue avec cet accès estimé</li>
        <li><strong>Explorer</strong>les formations de votre académie d'abord</li>`
      : `<li><strong>Fiche d'une formation</strong>votre zone et le chiffre de ${serie === "bg" ? "votre paire de spécialités" : "votre bac"} dans le rapport du jury, à côté du taux officiel</li>
        <li><strong>Carte des formations</strong>chaque formation colorée selon votre zone</li>
        <li><strong>Mes vœux</strong>votre liste comptée en vœux de sécurité, cibles et ambitieux</li>
        <li><strong>Où je me situe</strong>les filières qui recrutent votre profil, formation par formation</li>`;
    const retour = pfOrigine ? `<a class="btnlink primary pf-retour" href="#/f/${esc(pfOrigine)}">Revenir à la formation que vous regardiez</a>` : "";
    $view.innerHTML = `<div class="pf-page">${partageNeufHtml()}${partageAvantHtml()}
    <div class="card"><h1>Mon profil</h1>
      ${effaceMsg ? `<p class="warn" role="status" id="pf-efface-msg">${esc(effaceMsg)}</p>` : ""}
      <p>SupCompass lit les chiffres officiels de Parcoursup pour vous : vos réponses servent à placer chaque formation par rapport aux admis des années passées. Ce sont des repères, jamais des chances d'admission.</p>
      ${has ? `<p class="info">Profil ${justSaved ? "enregistré" : "en place"} : <strong>${profileLine(p, serie)}</strong>. Chaque modification est enregistrée aussitôt.${retour && !justSaved ? ` ${retour}` : ""}</p>${justSaved ? pfSuite(p, retour) : ""}`
        : `<p class="info">Pas encore de profil : les pages affichent des chiffres généraux. Remplissez les champs ci-dessous puis enregistrez.</p>`}${pasVousHtml()}</div>
    ${profileForm(p, has)}
    ${has ? `<div class="card"><h2>Ce que votre profil change</h2><ul class="pf-uses">${uses}</ul>
      <p class="toolbar">${justSaved ? "" : isReo(p) ? '<a class="btnlink" href="#/reorientation">Voir les formations</a>' : '<a class="btnlink" href="#/parcours">Où je me situe</a><a class="btnlink" href="#/carte">Explorer les formations</a>'}<a class="btnlink" href="#/voeux">Mes vœux</a></p></div>` : ""}
    <div class="card"><h2>Ce que devient votre profil</h2>
      <ul class="small">
        <li>Il reste dans ce navigateur : pas de compte, pas d'adresse e-mail.</li>
        <li>${isReo(p) ? "Hors terminale, pour lire votre liste, la page envoie seulement les codes des formations. Le serveur ne les enregistre pas et aucune mesure d'audience ne les contient." : "Pour lire vos zones, la page envoie votre bac, vos spécialités, votre mention et votre académie. Le serveur ne les enregistre pas et aucune mesure d'audience ne les contient."}</li>
        <li>Votre lycée n'est jamais envoyé : la liste des lycées est cherchée dans ce navigateur.</li>
        <li>Votre ville n'est jamais envoyée : les distances sont calculées dans ce navigateur.</li>
        <li>Une liste partagée avec un adulte n'inclut votre profil que si vous cochez la case prévue (jamais votre académie ni votre lycée).</li>
        <li>Le lien « Transférer sur mon autre appareil » contient votre profil, moyenne comprise : il est pour vous seul.</li>
      </ul>
      ${has ? (confirmErase ? `<p class="toolbar"><span class="small">Effacer votre profil de ce navigateur ? Votre liste de vœux est gardée.</span><button type="button" id="pf-erase-yes">Oui, effacer</button><button type="button" id="pf-erase-no">Annuler</button></p>`
        : `<p><button type="button" id="pf-erase">Effacer mon profil</button></p>`) : ""}
      ${has || hasSiteData() ? (confirmEraseAll ? `<p class="toolbar"><span class="small">Tout effacer de ${eraseSeul ? "cet onglet" : "ce navigateur"} (profil, vœux, brouillons, comparateur, ville, centres d'intérêt, pistes) ?</span><button type="button" id="pf-erase-all-yes">Oui, tout effacer</button><button type="button" id="pf-erase-all-no">Annuler</button></p>`
        : `<p><button type="button" id="pf-erase-all">Tout effacer de ${ongletSeul() ? "cet onglet" : "ce navigateur"}</button></p>`) : ""}</div>
    ${finSeanceCard()}${partageCard()}
    ${has && !partageOn() ? transferCard() : ""}
    </div>`;
    if (pli >= 0 && plis()[pli]) plis()[pli].open = true;
    $view.dataset.rendered = "profil";
    bind(p, serie, has, raw);
    bindTransfer();
    bindVille(() => { draw(); retourA("#pf-ville"); });
    const oubli = () => { draft = null; justSaved = false; confirmErase = false; confirmEraseAll = false; pfOrigine = null; };
    bindPartage(() => draw(), oubli);
    bindPasVous(() => { if (autreEtape === "fini") oubli(); draw(); }, () => { oubli(); gardeFocus(draw(), ["#pf-avant h2", "h1"]); });
    const back = pfFind(document.getElementById("pf"), held);
    if (back) back.focus();
  };
  const retourA = (sel) => gardeFocus(null, auClavier(sel));              // where the focus goes once the control pressed is gone
  const bind = (p, serie, has, raw) => {
    const form = document.getElementById("pf");
    // the lycée picked or removed goes through the same submit: edits made in the form before picking it are kept
    let lyc = p.lycee || null;
    // R5: an average outside 8-20 (or not a number) is said, never saved nor silently dropped
    const badMoyenne = () => {
      const el = form.querySelector('[name="moyenne"]');
      if (!el || !el.value.trim() || validMoyenne(el.value) !== null) { if (el) el.removeAttribute("aria-invalid"); return false; }
      const help = document.getElementById("pf-moy-help");
      if (help) help.innerHTML = '<span class="warn">Moyenne non reconnue : indiquez un nombre entre 8 et 20 (par exemple 13,4), ou laissez vide.</span>';
      el.setAttribute("aria-invalid", "true");                         // R8: the error is tied to its field
      el.focus();
      return true;
    };
    // PR 5.1: a list left empty is said under itself, in French, and stays said: the browser's own bubble speaks the browser's language
    // and leaves after a few seconds. The next choice redraws the form, without it
    let premier = true;
    form.querySelectorAll("[required]").forEach((el) => el.addEventListener("invalid", (e) => {
      e.preventDefault();
      const id = `pf-err-${el.name}`;
      let ici = el.closest(".pf-pair, label") || el;
      while (ici.nextElementSibling && ici.nextElementSibling.classList.contains("pf-err")) ici = ici.nextElementSibling;      // in the order of the lists
      if (!document.getElementById(id)) ici.insertAdjacentHTML("afterend", `<span class="warn pf-err" id="${id}">${PF_VIDE[el.name] || "Choisissez dans la liste."}</span>`);
      el.setAttribute("aria-invalid", "true");
      el.setAttribute("aria-describedby", id);
      if (premier) { premier = false; setTimeout(() => { premier = true; }, 0); el.focus(); }
    }));
    let typedAt = 0, later = null, timer = 0, pointer = false;
    const flush = () => { clearTimeout(timer); if (pointer) return; const f = later; later = null; if (f && form.isConnected) f(); };
    const arm = () => { clearTimeout(timer); timer = setTimeout(flush, PF_TYPING); };
    form.onkeydown = (e) => {
      typedAt = pfLetter(e, Date.now() - typedAt < PF_TYPING) ? Date.now() : 0;
      if (later) arm();
    };
    // leaving the list redraws once the focus has moved; under a finger or a mouse, once its click is done (its target must survive)
    // a word already begun in the next list is never cut: its own wait redraws both
    form.addEventListener("focusout", () => {
      typedAt = 0;
      if (later && !pointer) setTimeout(() => { if (!typedAt) flush(); }, 0);
    });
    // Codex (PR 311): a press ANYWHERE on the page (« Effacer mon profil » is outside the form), held as long as the student wants
    const press = (e) => {
      if (!form.isConnected) return ["pointerdown", "pointerup", "pointercancel"].forEach((t) => document.removeEventListener(t, press, true));
      pointer = e.type === "pointerdown";
      if (!pointer && later) setTimeout(flush, 0);
    };
    ["pointerdown", "pointerup", "pointercancel"].forEach((t) => document.addEventListener(t, press, true));
    form.onchange = (e) => {
      if (monSeq !== profilSeq) return;
      const name = e.target.name || "";
      if (!name || name === "lyc-q") return;
      const act = () => {
        if (monSeq !== profilSeq) return;
        if (name === "moyenne" && badMoyenne()) return;
        // Codex (PR 311): the STORED profile, never the copy of the last redraw: a word typed just before is already in it
        if (name === "statut") return setSituation(e.target.value, has, has ? store.get("profile", raw) : raw, new FormData(form), p, serie, lyc, form);
        if (has) { form.requestSubmit(); return; }
        effaceMsg = "";
        draft = { ...(draft || {}), ...readForm(new FormData(form), p, serie, lyc, form, null) }; draw(name);   // no profile yet: nothing stored before "Enregistrer"
      };
      // audit PR 8: a change fired by the field LOSING focus (typed, then a tap elsewhere) is dispatched inside the browser's blur:
      // redrawing the page there threw « Failed to set the 'innerHTML' property … moved in a 'blur' event handler » (testers, twice).
      // Redraw once the blur is over, and only if the form is still the page's (a tap on « Enregistrer » has drawn it already).
      if (e.target.tagName === "SELECT" && Date.now() - typedAt < PF_TYPING) {
        const np = readForm(new FormData(form), p, serie, lyc, form, has ? raw : null), m = form.querySelector('[name="moyenne"]');
        // kept at once, drawn when the word is over; an average that is not one is said by the redraw (badMoyenne), never dropped here
        if (!has) draft = { ...(draft || {}), ...np };
        else if (!m || !m.value.trim() || validMoyenne(m.value) !== null) store.set("profile", np);
        later = act; arm();
      } else if (document.activeElement === e.target) act();
      else setTimeout(() => { if (form.isConnected) act(); }, 0);
    };
    form.onsubmit = (e) => {
      e.preventDefault();
      if (monSeq !== profilSeq) return;
      if (badMoyenne()) return;
      const np = readForm(new FormData(e.target), p, serie, lyc, e.target, has ? raw : null);
      if (np.serie !== serie || np.spe1 !== p.spe1 || np.spe2 !== p.spe2) {
        store.set("drill", null);
        if (narrow()) { store.set("allFilieres", false); store.set("allPositions", false); }   // other lists: a phone opens them on five rows again
      }
      if (!np.academie) store.set("onlyHome", false);
      justSaved = !has; draft = null; effaceMsg = "";
      const at = !e.submitter && pfHold(form, document.activeElement);
      if (!store.set("profile", np)) { justSaved = false; draft = np; }  // audit 10, PR 8: the browser refused: never « enregistré », what was typed stays
      draw(at ? at.name : null);
      // audit 4 (Yanis): the first save is confirmed where the student is looking, not at the top of a long page
      const ok = justSaved && $view.querySelector(".pf-page .info");
      if (ok) { ok.setAttribute("tabindex", "-1"); ok.scrollIntoView({ block: "center" }); ok.focus({ preventScroll: true }); }
    };
    const lq = document.getElementById("lyc-q"), lres = document.getElementById("lyc-res"), lhelp = document.getElementById("lyc-help");
    if (lq) {
      lq.onfocus = () => { loadLycees().catch(() => { lhelp.textContent = "Liste des lycées indisponible pour le moment."; }); };
      lq.oninput = async () => {
        try { await loadLycees(); } catch (_) { return; }
        if (lq !== document.getElementById("lyc-q")) return;      // the page was redrawn meanwhile
        const hits = lycSearch(lq.value);
        lres.innerHTML = hits.map((l) => `<button type="button" role="option" data-lyc="${esc(l.uai)}">${esc(l.nom)}<span class="muted small"> · ${esc(l.commune)}</span></button>`).join("");
        lres.querySelectorAll("[data-lyc]").forEach((b) => {
          b.onclick = () => {
            if (monSeq !== profilSeq) return;
            const l = LYC.byUai[b.dataset.lyc];
            lyc = { uai: l.uai, nom: l.nom, commune: l.commune };
            const sel = document.querySelector('#pf [name="academie"]');
            if (sel && l.academie && JV.academies.includes(l.academie)) sel.value = l.academie;   // académie follows the lycée
            if (has) document.getElementById("pf").requestSubmit();
            else { draft = { ...(draft || {}), ...readForm(new FormData(form), p, serie, lyc, form, null) }; draw(); }
            retourA("#lyc-q");                                        // the field, which now says the lycée chosen
          };
        });
      };
    }
    if (lq) lq.onkeydown = (e) => { if (e.key === "Enter") e.preventDefault(); };   // Enter picks nothing and saves nothing (review)
    const lc = document.getElementById("lyc-clear");
    if (lc) lc.onclick = () => {
      if (monSeq !== profilSeq) return;
      lyc = null;
      if (has) document.getElementById("pf").requestSubmit();
      else { draft = { ...(draft || {}), ...readForm(new FormData(form), p, serie, null, form, null), lycee: null }; draw(); }   // no profile yet: still a draft (review)
      retourA("#lyc-q");
    };
    const er = document.getElementById("pf-erase");
    if (er) er.onclick = () => { confirmErase = true; confirmEraseAll = false; draw(); document.getElementById("pf-erase-no")?.focus(); };
    const ey = document.getElementById("pf-erase-yes");
    if (ey) ey.onclick = () => { if (monSeq !== profilSeq) return; confirmErase = false; justSaved = false; pfOrigine = null; store.set("profile", null); store.set("drill", null); store.set("villeDepart", null); draw(); retourA("h1"); };
    const en = document.getElementById("pf-erase-no");
    if (en) en.onclick = () => { confirmErase = false; draw(); retourA("#pf-erase"); };
    const ea = document.getElementById("pf-erase-all");
    if (ea) ea.onclick = () => { confirmEraseAll = true; eraseSeul = ongletSeul(); confirmErase = false; draw(); document.getElementById("pf-erase-all-no")?.focus(); };
    const eay = document.getElementById("pf-erase-all-yes");
    if (eay) eay.onclick = () => { if (monSeq !== profilSeq) return; confirmEraseAll = false; confirmErase = false; justSaved = false; draft = null; pfOrigine = null; eraseAllData(eraseSeul); partageDemande = ""; partageFini = true; basket.render(); voeux.render(); profileBar.render(); draw();
      if (partageFini) gardeFocus(null, ["#pf-fin-fait", "h1"]); else retourA("h1"); };      // `finSeanceCard`, just drawn, keeps it true in the shared mode only
    const ean = document.getElementById("pf-erase-all-no");
    if (ean) ean.onclick = () => { confirmEraseAll = false; draw(); retourA("#pf-erase-all"); };
  };
  // terminale <-> not in terminale: the bac fields the student entered are kept; going back to terminale with none asks for them
  // (the defaults are shown, never stored before "Enregistrer"): the same rule as "Je me réoriente" (sprint 21)
  const setSituation = (st, has, raw, fd, p, serie, lyc, form) => {
    if (monSeq !== profilSeq) return;
    if (!has) {                                                       // no profile yet: the switch is part of the draft (review)
      const asTerminale = { get: (k) => (k === "statut" ? "terminale" : fd.get(k)) };
      draft = st === "reorientation" ? { ...readForm(asTerminale, p, serie, lyc, form, null), statut: "reorientation" }
        : { ...(draft || {}), academie: fd.get("academie") || "", statut: "terminale" };
    } else if (st === "reorientation") store.set("profile", { ...raw, statut: "reorientation" });
    else if (raw.serie || raw.spe1 || raw.voie) { store.set("profile", { ...raw, statut: "terminale" }); draft = profilSansMention(); }
    else {                                                            // no bac field was ever entered: ask for them, keep the rest
      const keep = Object.fromEntries(["academie", "lycee", "boursier"].filter((k) => raw[k] != null).map((k) => [k, raw[k]]));
      store.set("profile", null); draft = { ...keep, statut: "terminale" };
    }
    justSaved = false; draw("statut");
  };
  draw();
  const fin = vers === "fin" && document.getElementById("pf-fin");
  if (fin) { const h = fin.querySelector("h2"); h.dataset.arrivee = "1"; h.scrollIntoView(); }      // the focus follows, in a11yAfterRoute
}
// one reading of the form for both the first save and later changes; a field the situation does not draw keeps its stored value.
// Outside terminale only the académie is read and the STORED fields are kept as they are (raw): no bac field is ever invented.
function readForm(fd, p, serie, lyc, form, raw) {
  const vsel = form.querySelector('[name="voie"]');
  const reo = fd.get("statut") === "reorientation";
  if (reo) return { ...(raw || {}), academie: fd.get("academie") || "", statut: "reorientation" };
  return { ...voieFromForm(fd, serie, vsel ? vsel.selectedOptions[0].textContent : null),
    // R5: an average sets the band (the list is disabled then); a blank or invalid average is dropped, never invented
    ...((m) => (m !== null ? { moyenne: m, mention: bandOf(m) } : { moyenne: null, mention: fd.get("mention") || p.mention }))(validMoyenne(fd.get("moyenne"))),
    // audit 7 round 4: a specialty the student has not picked yet stays empty in a draft (never Maths + SES invented); a stored
    // profile keeps its former fallback
    serie: fd.get("serie") || "bg", spe1: fd.get("spe1") || p.spe1 || (raw ? "MATHS" : ""),
    spe2: fd.get("spe2") ? spe2Of(fd.get("spe1") || p.spe1 || (raw ? "MATHS" : ""), fd.get("spe2"), p.spe1, !!raw) : (p.spe2 || (raw ? "SES" : "")),   // distinct before it is saved
    academie: fd.get("academie") || "", boursier: !!fd.get("boursier"),
    maths_expertes: form.querySelector('[name="maths_expertes"]') ? !!fd.get("maths_expertes") : !!(raw ? raw.maths_expertes : p.maths_expertes), lycee: lyc, statut: fd.get("statut") === "reorientation" ? "reorientation" : "terminale" };
}

// ---- A5 glossary (V1) ---------------------------------------------
// « methode-<key> » in the address (the link of an « i »): the page opens on that word, its method unfolded
function viewGlossaire(q) {
  const but = /^methode-[a-z0-9_]+$/.test(q) ? q : "";
  if (but) q = "";
  const G = (META && META.glossary) || [];
  // « oui si » and « oui-si » find « oui, si »; g.cherche: a former name, searched and never displayed (glossary.SYNONYMES)
  const norm = (x) => String(x || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[\s,«»-]+/g, " ");
  const draw = (term) => {
    const t = norm(term);
    const hits = G.filter((g) => !t || norm(g.terme).includes(t) || norm(g.definition).includes(t) || norm(g.cherche).includes(t));
    document.getElementById("gl-list").innerHTML = hits.length ? hits.map((g) => `<div class="gl-item" id="g-${esc(g.key)}"><h2>${esc(g.terme)}</h2><p>${esc(g.definition)}</p>${g.methode && META.methodology[g.methode] ? `<details${g.ancre ? ` id="methode-${esc(g.methode)}"` : ""}><summary class="small">Méthode détaillée</summary><p class="small muted">${esc(META.methodology[g.methode])}</p>${g.ancre && g.methode === RUPT_TAUX && ruptureTxt() ? `<p class="small muted"><strong>Ce changement, mesuré :</strong> ${esc(ruptureTxt())}</p>` : ""}</details>` : ""}</div>`).join("")
      : `<p class="muted">Aucun terme ne correspond.</p>`;
  };
  $view.innerHTML = `<div class="card"><h1>Glossaire</h1>
    <p class="small muted">Les mots de Parcoursup et des statistiques du site, expliqués simplement.</p>
    <input id="gl-q" type="search" placeholder="Chercher un mot (vœu, mention, taux d'accès…)" aria-label="Chercher dans le glossaire" value="${esc(q)}" class="gl-q">
    <p class="small">D'où viennent les chiffres : <a class="lien-seul" href="#/qualite/sources">les sources et leurs dates</a>.</p>
    <div id="gl-list"></div></div>`;
  const inp = document.getElementById("gl-q");
  inp.oninput = () => draw(inp.value);
  draw(q);
  const d = but && document.getElementById(but), mot = d && d.closest(".gl-item");
  if (!mot) return;
  d.open = true;
  // the word, or its method when a long definition would leave it at the bottom of a small screen; the focus follows, in a11yAfterRoute
  const la = d.offsetTop - mot.offsetTop > window.innerHeight / 2 ? d.querySelector("summary") : mot.querySelector("h2");
  if (la.tagName === "SUMMARY") la.tabIndex = 0;
  la.dataset.arrivee = "1";
  la.scrollIntoView();
}

