const euros = (x) => `${fmt(x)} €`;
const eurosRange = (a, b) => (a === b ? euros(a) : `${fmt(a)} à ${fmt(b)} €`);
// audit PR 7: a fiche that writes its fees in words (no plain sum) is never a dash: the tile says where to read them
const fraisALire = (fr) => !!(fr && (fr.montant === null || fr.montant === undefined) && (fr.lignes || []).length);
// a bare number ("9000") is in euros: the fiche says « sauf indication contraire les sommes indiquées sont en euros »
const fraisTexte = (t) => (/^\s*\d{1,3}(?:[\s\u00a0\u202f.]\d{3})*\s*$|^\s*\d+\s*$/.test(t || "") ? `${fmt(Number(String(t).replace(/\D/g, "")))} €` : t || "");
function coutFraisValue(fr) {
  if (fr && fr.montant !== null && fr.montant !== undefined) return `${euros(fr.montant)} par an`;
  return fraisALire(fr) ? "À lire ci-dessous" : "—";
}
function coutFraisNote(fr, bref) {
  if (!fr) return "fiche pas encore lue";
  if (fraisALire(fr)) return "la fiche les écrit en toutes lettres";
  if (fr.montant === null || fr.montant === undefined) return "aucun montant sur la fiche";
  // audit 7 round 5 (Sarah): the tile printed 175 € while the fiche's 9 000 € formation continue fee sat far below: the tile says
  // which tariff it shows and that another one exists (no amount added, the fee is quoted lower)
  return hasFc(fr) ? (bref ? "selon la fiche Parcoursup, tarif de la formation initiale ; la fiche donne aussi un tarif de formation continue, souvent plus élevé" : "selon la fiche Parcoursup, tarif de la formation initiale ; la fiche donne aussi un tarif de formation continue, souvent plus élevé, indiqué plus loin") : "selon la fiche Parcoursup";
}
// audit 7 round 5 (Sarah): the fiche's own line said « 103 € (CVEC) » and the total counted 105 €: when a fee line prints a CVEC
// amount other than the official one of the year, the page says which one the total counts (the fiche's line stays verbatim)
// « CVEC : 91 € » (the word, then its amount) is read first: « 178€ CVEC 105€ » is a label-value list whose 178 € is the fee; an
// amount outside 50-200 € next to the word is another fee, never read as the CVEC (measured on the fiches: 700 lines name it)
const CVEC_AMT_RE = [/(?:CVEC|contribution (?:de )?vie[^:€\d]*)\)?\s*[-:]?\s*(\d{2,3})(?:[,.]\d{1,2})?\s*€/i, /(\d{2,3})(?:[,.]\d{1,2})?\s*€\s*(?:\(\s*)?(?:de\s+)?(?:CVEC|contribution (?:de )?vie)/i];
function cvecFicheNote(fr, cvec, an) {
  if (!fr || !cvec || !isNum(cvec.montant)) return "";
  for (const l of fr.lignes || []) {
    for (const re of CVEC_AMT_RE) {
      const m = re.exec(String(l.texte || ""));
      if (!m) continue;
      const n = Number(m[1]);
      if (n >= 50 && n <= 200 && n !== cvec.montant)
        return `<p class="small cvec-note">La fiche écrit ${esc(m[1])} € pour la CVEC ; le montant officiel de ${esc(cvec.annee)} est de ${euros(cvec.montant)}${an && an.cvec ? ", celui que compte le total" : ""}.</p>`;
      break;
    }
  }
  return "";
}
// lot 1, PR 12: a fee « pour la formation continue » says whom it concerns (Sarah read « 9 000 € » as hers); our own words,
// never an amount, an age or a condition (the audit PR 6 rule for adults): the formation says which tariff applies
const FC_RE = /formation continue/i;
const FC_NOTE = "Formation continue : ces frais concernent les personnes inscrites au titre de la formation professionnelle, pas les élèves de terminale. Si vous reprenez vos études, demandez à la formation lequel de ses tarifs s'applique à vous. Un conseiller en évolution professionnelle peut vous aider à chercher un financement.";
const hasFc = (fr) => !!(fr && (fr.lignes || []).some((l) => FC_RE.test(`${l.rubrique} ${l.texte}`)));
const fcNote = (fr) => (hasFc(fr) ? `<p class="small fc-note">${FC_NOTE} <a href="#/info/aide">Se faire aider</a></p>` : "");
// audit 7 round 2 (Sarah): the year's total uses the fee of the formation initiale; a fiche that also prints a formation continue
// fee says which one the total counts, beside the total itself (never a second total: no amount is computed for an adult)
const FC_TOTAL = " · avec le tarif de la formation initiale (le tarif de formation continue, souvent plus élevé, est indiqué plus loin)";
// audit 7 round 3 (Sarah, 24, back to studies): outside terminale the total says the formation continue fee may be hers (no amount,
// no condition: only the formation knows which of its fees applies)
const FC_TOTAL_REO = " · avec le tarif de la formation initiale. Vous reprenez vos études : le tarif de formation continue (indiqué plus loin, souvent plus élevé) peut être celui qui vous concerne, la formation vous dira lequel s'applique";
// audit 7 round 4 (Sarah): she could not see, beside the total, what the formation continue fee is: the fiche's own line is QUOTED
// there (verbatim, cut over 140 characters), never added into a second total (no amount is computed for an adult)
function fcQuote(fr) {
  const l = fr && (fr.lignes || []).find((x) => FC_RE.test(`${x.rubrique} ${x.texte}`));
  if (!l) return "";
  const t = String(fraisTexte(l.texte) || "");
  return ` La fiche indique pour la formation continue : « ${esc(t.length > 140 ? `${t.slice(0, 139)}…` : t)} ».`;
}
function coutCard(v, r) {
  if (!v) return `<div class="card"><h2>Combien coûte une année ici ?</h2><p class="muted small">Pas encore de données sur le coût de la vie pour cette formation.</p></div>`;
  const fr = v.frais, m = v.mensuel, an = v.annuel, lo = v.loyer;
  const tiles = `<div class="sum-grid cout-tiles">
    <div class="sum-tile"><span class="sum-label">Par mois sur place</span><span class="sum-value">${m ? eurosRange(m.min, m.max) : "—"}</span><span class="sum-note">${m ? `logement, courses, transports… ${estimTag("loyer local + moyennes nationales")}` : "loyer de la commune non publié"}</span></div>
    <div class="sum-tile"><span class="sum-label">Frais de la formation</span><span class="sum-value">${coutFraisValue(fr)}</span><span class="sum-note">${coutFraisNote(fr)}</span></div>
    <div class="sum-tile"><span class="sum-label">Sur une année (${esc(v.mois)} mois)</span><span class="sum-value">${an ? eurosRange(an.min, an.max) : "—"}</span><span class="sum-note">${an ? `vie sur place, frais${an.cvec ? " et CVEC" : ""} ${estimTag("somme des lignes ci-dessous")}${hasFc(fr) ? (isReo(store.get("profile", null)) ? `${FC_TOTAL_REO}.${fcQuote(fr)}` : FC_TOTAL) : ""}` : m && fraisALire(fr) ? "les frais sont à lire sur la fiche : pas de total" : "il manque une partie du calcul"}</span></div>
  </div>`;
  const fraisHtml = fr ? `<h3>${esc(fr.titre || "Frais de scolarité")}</h3>
    <ul class="small cout-frais">${fr.lignes.map((l) => `<li><strong>${esc(l.rubrique)}</strong> : ${esc(fraisTexte(l.texte))}</li>`).join("")}${fr.cvec ? `<li>${esc(v.cvec.texte)} <a href="${esc(v.cvec.url)}" target="_blank" rel="noopener">En savoir plus ↗</a></li>` : ""}</ul>${cvecFicheNote(fr, v.cvec, an)}
    ${fcNote(fr)}
    <p class="muted small">Recopié de la fiche Parcoursup, qui fait foi.</p>` : "";
  // January 2027, sprint 1 (audit 13, pedagogy B1): a formation new on the map has no place in the ministry's file: its fees alone
  if (v.seuls) return fr ? `<div class="card" id="nv-cout"><h2>Combien ça coûte</h2>${fraisHtml}<p class="small"><a href="#/info/aide">Bourses et aides : « Financer ses études »</a></p></div>` : "";
  const loyerRow = lo ? `<tr><td>Loyer d'un studio de ${esc(v.studio_m2)} m² ${lo.maille ? '<span class="badge warnb" title="Peu d\'annonces dans cette commune : le loyer est estimé à partir des communes voisines.">peu d\'annonces</span>' : ""}</td>
      <td class="num" data-label="Par mois">${eurosRange(lo.min, lo.max)}</td>
      <td data-label="D'où vient ce chiffre" class="small">Loyer des annonces à ${esc(lo.commune)} : ${fmt(lo.bas_m2)} à ${fmt(lo.haut_m2)} € le m² charges comprises (${fmt(lo.m2)} € en moyenne), carte des loyers 2025 ${estimTag("× " + v.studio_m2 + " m²")}</td></tr>`
    : `<tr><td>Loyer</td><td class="num" data-label="Par mois">—</td><td data-label="D'où vient ce chiffre" class="small">Pas de loyer publié pour cette commune.</td></tr>`;
  const posteRow = (p) => `<tr><td>${esc(p.poste)}${p.inclus === "selon" ? ' <span class="badge">selon votre situation</span>' : ""}</td>
      <td class="num" data-label="Par mois">${euros(p.montant)}</td>
      <td data-label="D'où vient ce chiffre" class="small">Moyenne nationale de l'enquête 2023 chez les ${fmt(p.part)} % d'étudiants qui ont cette dépense${p.inclus === "selon" ? " ; comptée seulement dans le haut de la fourchette" : ""}</td></tr>`;
  const table = `<h3>Vivre à ${esc(v.commune || "")}, chaque mois</h3>
    <div class="scroll"><table class="stack cout-table"><tr class="stack-head"><th>Poste</th><th class="num">Par mois</th><th>D'où vient ce chiffre</th></tr>
    ${loyerRow}${v.postes.map(posteRow).join("")}
    ${m ? `<tr class="cout-total"><td><strong>Total</strong></td><td class="num" data-label="Par mois"><strong>${eurosRange(m.min, m.max)}</strong></td><td data-label="D'où vient ce chiffre" class="small">Bas : loyer bas + les ${fmt(m.courants)} € de dépenses courantes. Haut : loyer haut + toutes les lignes ${estimTag("total")}</td></tr>` : ""}
    </table></div>
    <p class="muted small">Seul le loyer est propre à la commune. Les autres lignes sont des moyennes nationales (${esc(v.sources.ove.titre)}), pas les prix de cette ville.</p>`;
  const crous = v.crous.length ? `<h3>Se loger au Crous</h3>
    <p class="small">${fmt(v.crous_n)} résidence${v.crous_n > 1 ? "s" : ""} Crous à moins de 10 km. Les places sont attribuées sur dossier social étudiant.${v.crous_loyers ? ` Loyers écrits par le Crous dans ce rayon : ${eurosRange(Math.round(v.crous_loyers.min), Math.round(v.crous_loyers.max))} par mois (${fmt(v.crous_loyers.n)} résidence${v.crous_loyers.n > 1 ? "s" : ""} les indiquent).` : ""}</p>
    <ul class="small">${v.crous.map((c) => `<li><strong>${esc(c.nom)}</strong> · ${esc(Number(c.km).toLocaleString("fr-FR", { maximumFractionDigits: 1 }))} km${c.loyer_min ? ` · ${eurosRange(c.loyer_min, c.loyer_max)} par mois${c.loyer_date ? ` (prix écrits par le Crous au ${esc(c.loyer_date)})` : " (prix écrits par le Crous)"}` : " · loyer non indiqué"}${c.url ? ` · <a href="${esc(c.url)}" target="_blank" rel="noopener">Demander un logement ↗</a>` : ""}</li>`).join("")}</ul>`
    : `<h3>Se loger au Crous</h3><p class="small muted">Aucune résidence Crous recensée à moins de 10 km.</p>`;
  const repas = `<p class="small">${esc(v.repas_ru.texte)}${v.resto_n ? ` ${fmt(v.resto_n)} lieu${v.resto_n > 1 ? "x" : ""} de restauration du Crous à moins de 2 km.` : ""}</p>`;
  const aides = `<p class="small">Bourse, aides, exonérations : voir « Financer vos études » ci-dessous.</p>`;   // sprint F
  return `<div class="card cout-card"><h2>Combien coûte une année ici ?</h2>
    <p class="muted small">Des ordres de grandeur pour préparer votre budget, pas un devis. Chaque ligne dit d'où vient son chiffre.</p>
    ${tiles}${distanceBlock(v)}${fraisHtml}${table}${crous}${repas}${aides}
    <p class="muted small">Sources : <a href="${esc(v.sources.loyers.url)}" target="_blank" rel="noopener">${esc(v.sources.loyers.titre)} ↗</a> ; <a href="${esc(v.sources.ove.url)}" target="_blank" rel="noopener">${esc(v.sources.ove.titre)} ↗</a> ; Crous (résidences et restaurants) ; fiche Parcoursup.</p></div>`;
}

// sprint F: financing one's studies (aides.py): every amount, condition and link read from the official pages (service-public,
// etudiant.gouv.fr, CVEC), with their "vérifié le" date; the student's mention and académie are compared HERE, never sent; never
// the student's échelon (the official simulator needs the family's income), never a promise
const euroMois = (x) => `${Number(x).toLocaleString("fr-FR", { maximumFractionDigits: 0 })} €`;
function aidesHint(a) {
  const p = bacProfile(), hints = [];
  if (p && (p.mention === "tb" || p.mention === "tbf") && a.merite) hints.push(`Votre profil indique une mention très bien : c'est l'une des conditions de l'aide au mérite.`);
  if (p && p.academie && a.academie && a.mobilite) {
    hints.push(p.academie === a.academie ? `Cette formation est dans votre académie (${esc(acadLabel(a.academie))}) : l'aide à la mobilité Parcoursup ne s'applique pas à ce vœu.`
      : `Cette formation est dans l'académie ${acadDe(a.academie)}, pas la vôtre (${esc(acadLabel(p.academie))}) : si vous avez une bourse de lycée, l'aide à la mobilité Parcoursup peut vous concerner.`);
  }
  const m = a.mobilite, idf = (m && m.academies_idf) || [];
  if (p && m && m.complement_bp_idf && p.serie === "bp" && idf.includes(p.academie) && a.academie && !idf.includes(a.academie))
    hints.push(`Bac pro, académie d'Île-de-France, formation hors d'Île-de-France : avec une bourse de lycée, un complément de ${euros(m.complement_bp_idf)} peut s'ajouter à l'aide à la mobilité.`);
  return hints.length ? `<ul class="small aides-hints">${hints.map((h) => `<li>${h}</li>`).join("")}</ul><p class="muted small">Comparé dans ce navigateur avec votre profil : rien n'est envoyé au site.</p>` : "";
}
// Sprint 1 (owner, 2026-11-29): the official page prints the request window of ITS year; past it, the sentence says so and that the
// next dates are not published yet (never a date guessed), before it « se fait » (the last date printed is read, never typed)
const FR_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
function frDerniereDate(txt) {
  const all = [...String(txt || "").matchAll(/(\d{1,2})(?:er)? (janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre) (\d{4})/g)];
  const m = all[all.length - 1];
  return m ? new Date(Number(m[3]), FR_MOIS.indexOf(m[2]), Number(m[1]), 23, 59, 59) : null;
}
function dseDemande(annee, demande, today) {
  const fin = frDerniereDate(demande);
  return fin && fin < today
    ? `Pour l'année ${annee}, la demande se faisait entre ${demande}. Les dates de l'année suivante ne sont pas encore publiées sur la page officielle.`
    : `Pour l'année ${annee}, la demande se fait entre ${demande}.`;
}
function aidesCard(a, v) {
  if (!a) return "";
  const b = a.bourse, ab = a.annuel_boursier, fr = v && v.frais, src = [];
  const verif = (x) => x && x.verifie ? ` (vérifié le ${esc(x.verifie)})` : "";
  const lien = (url, texte) => /^https:\/\/[a-z0-9.-]+\.gouv\.fr\//.test(url || "") ? `<a href="${esc(url)}" target="_blank" rel="noopener">${texte} ↗</a>` : "";   // official hosts only
  // lot 1, PR 12 (Sarah): outside terminale the two aids tied to the lycée and the year's bac are folded, never removed
  const reo = isReo(store.get("profile", null));
  const lyc = `${a.merite ? `<div class="sum-tile"><span class="sum-label">Aide au mérite</span><span class="sum-value">+ ${euros(a.merite.par_mois)} par mois</span><span class="sum-note">boursiers avec la mention très bien</span></div>` : ""}${a.mobilite ? `<div class="sum-tile"><span class="sum-label">Aide à la mobilité Parcoursup</span><span class="sum-value">${euros(a.mobilite.montant)}</span><span class="sum-note">une fois, pour une formation hors de votre académie</span></div>` : ""}`;
  const tiles = `<div class="sum-grid cout-tiles">
    <div class="sum-tile"><span class="sum-label">Une année ici avec une bourse</span><span class="sum-value">${ab ? eurosRange(ab.min, ab.max) : "—"}</span><span class="sum-note">${ab ? `sans la CVEC${ab.frais_gardes ? "" : " ni les frais d'inscription"} ${estimTag("même calcul que ci-dessus, sans ce dont les boursiers sont exonérés ; la bourse n'est pas déduite")}` : "il manque une partie du calcul"}</span></div>
    <div class="sum-tile"><span class="sum-label">Bourse sur critères sociaux</span><span class="sum-value">${b ? `${euroMois(b.echelons[0].mensuel)} à ${euroMois(b.echelons[b.echelons.length - 1].mensuel)}` : "—"}</span><span class="sum-note">${b ? `par mois sur ${esc(b.mensualites)} mois, selon l'échelon${reo && !a.sanitaire_social && b.age && b.age.max ? `, moins de ${esc(b.age.max)} ans à la 1re demande` : ""}` : a.sanitaire_social ? "gérée par la Région pour cette formation" : "non lue"}</span></div>
    ${reo ? "" : lyc}
  </div>${reo && lyc ? `<details class="more-card"><summary>Aides liées au lycée et au bac de l'année (aide au mérite, aide à la mobilité Parcoursup)</summary><div class="sum-grid cout-tiles">${lyc}</div></details>` : ""}`;
  let bourse = "";
  if (a.sanitaire_social) {
    bourse = `<h3>La bourse pour cette formation</h3><p class="small">${esc(a.sanitaire_social.texte)} ${lien(a.sanitaire_social.source, "Trouver l'aide de votre Région")}</p>`;
    src.push(lien(a.sanitaire_social.source, "Étudiant.gouv : aides des régions"));
  } else if (b) {
    bourse = `<h3>La bourse sur critères sociaux</h3>
      <p class="small">Elle compte ${esc(b.echelons.length)} échelons. Votre échelon dépend des revenus de votre famille : le simulateur officiel le calcule, pas ce site.${b.majoree ? ` Cette formation est en outre-mer : chaque montant compte les ${euros(b.majoree)} de plus par an prévus pour l'outre-mer.` : ""}</p>
      <details class="dip"><summary>Voir les montants des ${esc(b.echelons.length)} échelons</summary>
      <div class="scroll"><table class="stack aides-table"><tr class="stack-head"><th>Échelon</th><th class="num">Par an</th><th class="num">Par mois</th></tr>
      ${b.echelons.map((e) => `<tr><td>Échelon ${esc(e.echelon)}</td><td class="num" data-label="Par an">${euros(e.annuel)}</td><td class="num" data-label="Par mois">${euroMois(e.mensuel)}</td></tr>`).join("")}</table></div></details>
      ${a.statut !== "public" && b.condition_etab ? `<p class="small">Établissement privé : la bourse est versée seulement si l'établissement est habilité à recevoir des boursiers. Demandez-le-lui.</p>` : ""}
      ${b.age && b.age.texte ? `<p class="small${reo ? "" : " muted"}">Condition d'âge, d'après Service-public : « ${esc(b.age.texte)} »</p>` : ""}
      <p class="small">${lien(b.liens.simulateur, "Calculer votre droit à la bourse")} · ${lien(b.liens.dse, "Faire la demande (dossier social étudiant)")}</p>
      ${b.demande ? `<p class="muted small">${esc(dseDemande(b.annee, b.demande, new Date()))}</p>` : ""}`;
    src.push(lien(b.source, "Service-public : bourse sur critères sociaux") + verif(b));
  }
  let frais = "";
  if (a.droits || a.cvec) {
    const items = [];
    if (fr && fr.montant !== null && fr.montant !== undefined) {
      if (a.droits_exoneres) items.push(fr.montant ? `Les frais d'inscription de la fiche (${euros(fr.montant)}) sont un tarif national ${esc(a.droits.annee)} d'un établissement public : les boursiers ne les paient pas.` : "Cette formation ne demande pas de frais d'inscription.");
      else if (a.statut === "public") items.push(`Les frais de la fiche (${euros(fr.montant)}) ne sont pas un tarif national ${a.droits ? esc(a.droits.annee) : ""} : demandez à l'établissement s'ils sont supprimés pour les boursiers.`);
      else items.push(`Les frais de cet établissement privé (${euros(fr.montant)} par an) sont les siens : demandez-lui s'il les réduit pour les boursiers.`);
    }
    if (a.droits) items.push(`${esc(a.droits.exoneration)}`);
    if (a.cvec) items.push(`La CVEC (${euros(a.cvec.montant)} en ${esc(a.cvec.annee)}) : les boursiers ne la paient pas, mais doivent demander leur attestation. ${lien(a.cvec.lien, "Demander l'exonération")}`);
    frais = `<h3>Les frais quand on est boursier</h3><ul class="small">${items.map((x) => `<li>${x}</li>`).join("")}</ul>`;
    if (a.droits) src.push(lien(a.droits.source, "Service-public : frais d'inscription") + verif(a.droits));
    if (a.cvec) src.push(lien(a.cvec.source, "CVEC"));
  }
  const merite = a.merite ? `<h3>L'aide au mérite : ${euros(a.merite.montant)} par an</h3>
    <p class="small">Versée en ${esc(a.merite.mensualites)} fois ${euros(a.merite.par_mois)}, en plus de la bourse. Les conditions officielles :</p>
    <ul class="small">${a.merite.conditions.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>` : "";
  if (a.merite) src.push(lien(a.merite.source, "Service-public : aide au mérite") + verif(a.merite));
  const mobilite = a.mobilite ? `<h3>L'aide à la mobilité Parcoursup : ${euros(a.mobilite.montant)}</h3>
    <p class="small">Versée une fois. Les conditions officielles :</p>
    <ul class="small">${a.mobilite.conditions.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>
    ${a.mobilite.complement_texte ? `<p class="small">${esc(a.mobilite.complement_texte)}</p>` : ""}
    <p class="small">${lien(a.mobilite.lien, "Faire la demande")}${a.mobilite.periode ? ` <span class="muted">(pour la rentrée 2026 : ${esc(a.mobilite.periode)})</span>` : ""}</p>` : "";
  if (a.mobilite) src.push(lien(a.mobilite.source, "Service-public : aide à la mobilité Parcoursup") + verif(a.mobilite));
  if (a.mobilite && a.mobilite.complement_source) src.push(lien(a.mobilite.complement_source, "Étudiant.gouv : aide à la mobilité Parcoursup"));
  const logement = a.logement ? `<h3>Se loger</h3><p class="small">L'aide au logement de la CAF (APL) dépend de votre loyer et de vos ressources : ${lien(a.logement.simulateur, "calculer votre droit")}.</p>` : "";
  if (a.logement) src.push(lien(a.logement.source, "Service-public : aide au logement étudiant") + verif(a.logement));
  const annee = (b && b.annee) || (a.cvec && a.cvec.annee) || "";
  return `<div class="card aides-card"><h2>Financer vos études</h2>
    <p class="muted small">Montants et conditions de l'année ${esc(annee)}, les derniers fixés par l'État. Ceux de votre rentrée seront publiés au printemps. Rien n'est garanti : chaque aide se demande.</p>
    ${tiles}${aidesHint(a)}${bourse}${frais}${reo && (merite || mobilite) ? `<details class="more-card"><summary>Aides réservées aux lycéens et aux nouveaux bacheliers (aide au mérite, aide à la mobilité Parcoursup)</summary>${merite}${mobilite}</details>` : `${merite}${mobilite}`}${logement}
    ${reo ? `<p class="small">Vous reprenez vos études ou changez de voie : d'autres aides peuvent exister pour vous. <a href="#/info/aide">Voir les services qui accompagnent les adultes</a>.</p>` : ""}
    <p class="muted small">Sources officielles${a.lu_le ? `, lues le ${esc(new Date(`${a.lu_le}T12:00:00Z`).toLocaleDateString("fr-FR"))}` : ""} : ${src.filter(Boolean).join(" ; ")}. Les textes officiels font foi.</p></div>`;
}

// sprint V2: the distance from the student's town, computed HERE (the town is never sent): the commune list (API Géo) is
// loaded once, searched in the browser, and the chosen town is kept in this browser only (store "villeDepart")
let COMMUNES = null, COMMUNES_P = null;
function communesLoad() {
  if (COMMUNES) return Promise.resolve(COMMUNES);
  if (!COMMUNES_P) COMMUNES_P = api("/api/communes").then((d) => { COMMUNES = (d.communes || []).map((c) => ({ nom: c[0], dep: c[1], lat: c[2], lon: c[3], cle: foldTxt(c[0]) })); return COMMUNES; })
    .catch(() => { COMMUNES_P = null; return null; });
  return COMMUNES_P;
}
const foldTxt = (x) => String(x || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/œ/g, "oe").replace(/æ/g, "ae").toLowerCase().replace(/[’'`-]/g, " ").replace(/\s+/g, " ").trim();
const villeLabel = (c) => `${c.nom} (${c.dep})`;
function villeDepart() {
  const v = store.get("villeDepart", null);           // never trusted: a name, a department and two finite coordinates
  return v && typeof v.nom === "string" && typeof v.dep === "string" && Number.isFinite(v.lat) && Number.isFinite(v.lon)
    && Math.abs(v.lat) <= 90 && Math.abs(v.lon) <= 180 ? { nom: v.nom.slice(0, 80), dep: v.dep.slice(0, 3), lat: v.lat, lon: v.lon } : null;
}
function distanceText(from, lat, lon) {
  const km = haversineKm(from.lat, from.lon, lat, lon);
  if (km < 1) return `Vous êtes dans la même commune ou presque (moins de 1 km à vol d'oiseau depuis le centre de ${esc(villeLabel(from))}).`;
  return `<strong>${fmt(Math.round(km))} km</strong> à vol d'oiseau depuis le centre de ${esc(villeLabel(from))} ${estimTag("distance en ligne droite entre les centres des communes ; la route est plus longue")}.${km > 50 ? " À cette distance, la plupart des étudiants se logent sur place : le loyer ci-dessous compte." : " À cette distance, des allers-retours sont souvent possibles : regardez les transports."}`;
}
// owner, 2026-11-18: a round trip between the student's town and the formation, « à titre d'information ». The town never leaves
// the browser: /api/transports has no parameter (official TGV fares and stations, median fuel prices, the fixed hypotheses of the
// car estimate, transports.py) and everything is computed here. Ranges only; no figure where no price is public.
let TRANSPORTS_P = null;
const trLoad = () => (TRANSPORTS_P = TRANSPORTS_P || api("/api/transports").catch(() => { TRANSPORTS_P = null; return null; }));
// owner, 2026-11-18 (« au plus proche »): each fuel's median in the student's DEPARTMENT when published (enough stations,
// transports.MIN_STATIONS_DEP), else its national median; `dep` lists the fuels read in the department
const TR_FUEL_NAMES = { gazole: "gazole", e10: "SP95-E10", sp95: "SP95" };
function trFuel(T, dep) {
  const D = (T.carburant_dep || {})[String(dep || "").toUpperCase()] || {}, fuel = {}, local = [];
  for (const [k, x] of Object.entries(T.carburant || {})) {
    const d = D[k] && Number.isFinite(D[k].prix) ? D[k] : null;
    fuel[k] = d || x;
    if (d) local.push(k);
  }
  return { fuel, local, all: Object.keys(fuel) };
}
// the sea or a border between two points (Codex, PR #86: two islands less than 100 km apart are still two islands): each land
// with roads is named by its coordinates (the continent, whose box also takes the nearest foreign towns; Corsica; French Guiana;
// New Caledonia's main island, a band along its axis; Réunion; Martinique; Guadeloupe's Basse-Terre and Grande-Terre, joined by
// bridges; Mayotte's Grande-Terre; Tahiti); every other place (Marie-Galante, Les Saintes, Petite-Terre, Moorea, the other islands,
// formations abroad) is "autre" and gets NO car estimate, even next door: a road between them is never assumed
function trLand(lat, lon) {
  if (lat >= 41.3 && lat <= 43.1 && lon >= 8.45 && lon <= 9.65) return "corse";
  if (lat >= 42.3 && lat <= 51.2 && lon >= -5.3 && lon <= 8.35) return "continent";
  if (lat >= 2 && lat <= 6 && lon >= -55 && lon <= -51) return "guyane";
  const ax = 163.95 - 166.95, ay = -20.05 + 22.45, px = lon - 166.95, py = lat + 22.45, t = (px * ax + py * ay) / (ax * ax + ay * ay);
  if (t >= -0.05 && t <= 1.05 && Math.hypot(px - t * ax, py - t * ay) <= 0.42) return "grande-terre";
  if (lat >= -21.4 && lat <= -20.85 && lon >= 55.2 && lon <= 55.85) return "reunion";
  if (lat >= 14.38 && lat <= 14.9 && lon >= -61.25 && lon <= -60.8) return "martinique";
  if ((lat >= 15.94 && lat <= 16.52 && lon >= -61.82 && lon <= -61.55) || (lat >= 16.18 && lat <= 16.52 && lon > -61.55 && lon <= -61.17)) return "guadeloupe";
  if (lat >= -13.02 && lat <= -12.62 && lon >= 44.98 && lon <= 45.25) return "mayotte";
  if (lat >= -17.9 && lat <= -17.48 && lon >= -149.65 && lon <= -149.1) return "tahiti";
  return "autre";
}
const trSea = (home, lat, lon) => { const a = trLand(home.lat, home.lon); return a !== trLand(lat, lon) || a === "autre"; };
const TR_VILLE_KM = 20;
// the car: road = crow-fly x detour range, fuel = the lowest and highest median of the fuels read, round trip; time one way
function trCar(km, H, fuel) {
  const prices = Object.values(fuel || {}).map((x) => x.prix).filter((x) => Number.isFinite(x));
  if (!prices.length || !(km > 0)) return null;
  const road = [km * H.detour[0], km * H.detour[1]];
  const cost = [2 * road[0] * H.conso_l_100km[0] / 100 * Math.min(...prices), 2 * road[1] * H.conso_l_100km[1] / 100 * Math.max(...prices)];
  const minutes = [road[0] / H.vitesse_kmh[1] * 60, road[1] / H.vitesse_kmh[0] * 60];
  return { road, cost, minutes, pmin: Math.min(...prices), pmax: Math.max(...prices) };
}
// the fare stations within `maxKm` of a point, nearest first
function trNear(stations, lat, lon, maxKm) {
  return (stations || []).map(([uic, nom, la, lo]) => ({ uic, nom, km: haversineKm(lat, lon, la, lo) })).filter((x) => x.km <= maxKm)
    .sort((x, y) => x.km - y.km);
}
// the TGV: every fare station within H.gare_km of the town and of the formation (a city has several), the pair with the lowest
// published normal fare; the published range x 2 (round trip), and the pupil-student-apprentice range where the SNCF publishes it
function trTrain(T, home, lat, lon) {
  const H = T.hypotheses, A = trNear(T.stations, home.lat, home.lon, H.gare_km), B = trNear(T.stations, lat, lon, H.gare_km);
  if (!A.length || !B.length) return { none: `pas de gare TGV à moins de ${H.gare_km} km ${!A.length ? "de votre ville" : "de la formation"}` };
  if (A.some((x) => B.some((y) => y.uic === x.uic))) return { none: "la même gare TGV dessert votre ville et la formation" };
  let best = null;
  for (const a of A) for (const b of B) {
    const od = T.od[[a.uic, b.uic].sort().join("-")];
    if (od && (!best || od[0] < best.od[0] || (od[0] === best.od[0] && a.km + b.km < best.a.km + best.b.km))) best = { a, b, od };
  }
  if (!best) return { none: `pas de prix TGV publié entre les gares proches (${A[0].nom}, ${B[0].nom})` };
  const { a, b, od } = best;
  return { a, b, price: [2 * od[0], 2 * od[1]], carriers: od[2], etudiant: od.length > 4 ? [2 * od[3], 2 * od[4]] : null };
}
const trEuros = (x) => `${fmt(x[0] === x[1] ? Math.round(x[0]) : Math.floor(x[0]))}${x[0] === x[1] ? "" : ` à ${fmt(Math.ceil(x[1]))}`} €`;
const trHours = (m) => { const h = Math.floor(m / 60), mn = Math.round(m % 60); return mn === 60 ? `${h + 1} h` : h ? `${h} h${mn ? ` ${String(mn).padStart(2, "0")}` : ""}` : `${mn} min`; };
// audit PR 7: two ends that print the same ("6 à 6 km") are one value
const trRange = (a, b, unit = "") => (a === b ? `${a}${unit}` : `${a} à ${b}${unit}`);
const trFr = (x, d = 2) => Number(x).toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
const TR_LINKS = { sncf: "https://www.sncf-connect.com/" };
function transportsHtml(T, home, lat, lon) {
  const H = T.hypotheses, km = haversineKm(home.lat, home.lon, lat, lon);
  if (km < 1) return `<p class="small">Vous êtes dans la même commune, ou presque : pas de trajet longue distance à estimer.</p>`;
  const sea = trSea(home, lat, lon), F = trFuel(T, home.dep);
  const car = sea ? null : trCar(km, H, F.fuel), tr = trTrain(T, home, lat, lon);
  const fuelDate = Object.values(T.carburant || {}).map((x) => x.date).sort().pop();
  const names = (ks) => ks.map((k) => TR_FUEL_NAMES[k] || k).join(", ");
  const fuelWhere = !F.local.length ? "prix médians en France"
    : F.local.length === F.all.length ? `prix médians des stations de votre département (${esc(home.dep)})`
    : `prix médians des stations de votre département (${esc(home.dep)}) ; en France pour le ${esc(names(F.all.filter((k) => !F.local.includes(k))))}, trop peu de stations le vendent près de chez vous`;
  const link = (k, txt) => `<a href="${esc(TR_LINKS[k])}" target="_blank" rel="noopener">${esc(txt)} ↗</a>`;
  const row = (mode, prix, duree, comment) => `<tr><td>${mode}</td><td class="num" data-label="Aller-retour">${prix}</td><td data-label="Durée (aller)">${duree}</td><td data-label="D'où vient le chiffre" class="small">${comment}</td></tr>`;
  const rows = [
    // audit 7 round 5 (Léa): « 2 à 3 min » for 4 km in Lyon came from the 90-110 km/h hypothesis, which does not hold in town:
    // under TR_VILLE_KM of road no time is printed (never another speed invented)
    car ? row("Voiture", trEuros(car.cost), car.road[1] < TR_VILLE_KM ? "selon la circulation (trajet court, pas de durée estimée)" : trRange(trHours(car.minutes[0]), trHours(car.minutes[1])),
      `${estimTag("", false, true)} carburant seul : ${trRange(fmt(Math.round(car.road[0])), fmt(Math.round(car.road[1])), " km")} de route (${trFr(H.detour[0], 1)} à ${trFr(H.detour[1], 1)} fois la distance à vol d'oiseau), ${fmt(H.conso_l_100km[0])} à ${fmt(H.conso_l_100km[1])} litres aux 100 km, ${trRange(trFr(car.pmin, 2), trFr(car.pmax, 2), " €")} le litre (${esc(names(F.all))} : ${fuelWhere}, sur les 30 jours avant le ${esc(frDate(fuelDate || ""))}). Péages et parking non compris.`)
      : row("Voiture", "—", "—", sea ? "la mer ou une frontière sépare votre ville et la formation : pas d'estimation en voiture." : "prix des carburants pas encore lus"),
    tr.price ? row(`Train (${tr.carriers.map(esc).join(", ")})`, trEuros(tr.price), `voir ${link("sncf", "SNCF Connect")}`,
      `fourchette plein tarif, 2de classe, publiée par la SNCF entre les gares de ${esc(tr.a.nom)} et ${esc(tr.b.nom)}.${tr.etudiant ? ` Au « Tarif Élève - Étudiant - Apprenti » publié par la SNCF : <strong>${trEuros(tr.etudiant)}</strong> l'aller-retour.` : ""} Avec une carte Avantage, c'est souvent moins cher.`)
      : row("Train", "—", `voir ${link("sncf", "SNCF Connect")}`, `${esc(tr.none)}${sea ? "." : " : un TER ou un trajet avec changement reste possible."}`),
  ];
  // owner, 2026-11-18: no carpooling or bus line (no public price, nothing to say); a ferry only where Corsica or two islands are concerned
  const la = trLand(home.lat, home.lon), lb = trLand(lat, lon);
  if (sea && (la === "corse" || lb === "corse" || (la !== "continent" && lb !== "continent")))
    rows.push(row("Bateau", "pas de prix public", "—", "comparez sur les sites des compagnies maritimes, au départ des ports les plus proches."));
  if (km >= H.avion_km || sea) rows.push(row("Avion", "pas de prix public", "—", `${sea && km < H.avion_km ? "pour traverser la mer" : "au-delà de 500 km"}, comparez aussi sur les sites des compagnies aériennes, sans oublier le trajet jusqu'aux aéroports.`));
  return `<p class="small">De ${esc(villeLabel(home))} à la formation : <strong>${fmt(Math.round(km))} km</strong> à vol d'oiseau. Des fourchettes à titre d'information, pas des prix garantis.</p>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Mode</th><th class="num">Aller-retour</th><th>Durée (aller)</th><th>D'où vient le chiffre</th></tr>${rows.join("")}</table></div>
    <p class="muted small">Sources : SNCF, « Tarifs TGV INOUI et OUIGO » et « Gares de voyageurs » (licence ODbL) ; ministère de l'Économie, « Prix des carburants » (Licence Ouverte)${T.lu_le && T.lu_le.tarifs_tgv ? `, lus le ${esc(frDate(T.lu_le.tarifs_tgv))}` : ""}. Votre ville reste dans ce navigateur : elle n'est jamais envoyée.</p>`;
}
function transportsCard(v) {
  if (!v || v.lat == null || v.lon == null) return "";
  return `<div class="card" id="transports"><h2>Venir depuis chez vous : le trajet</h2>
    <div id="transports-body">${villeDepart() ? '<p class="muted small">Chargement des tarifs…</p>' : 'Indiquez votre ville dans <a href="#/profil">Mon profil</a> : le coût et la durée d\'un aller-retour jusqu\'ici s\'afficheront ici.'}</div></div>`;
}
async function fillTransports(v) {
  const home = villeDepart();
  if (!home || !v || v.lat == null) return;
  const el = document.getElementById("transports-body");
  const T = await trLoad();
  if (!el || el !== document.getElementById("transports-body")) return;          // the student left the page
  const ready = T && T.hypotheses && ((T.stations || []).length || Object.keys(T.carburant || {}).length);
  el.innerHTML = ready ? transportsHtml(T, home, v.lat, v.lon) : '<p class="muted small">Les tarifs ne sont pas encore disponibles.</p>';
}
function distanceBlock(v) {
  // owner, 2026-11-15: the town is entered ONCE, in "Mon profil"; here it is only read (no input on the formation page)
  if (!v || v.lat == null || v.lon == null) return "";
  const from = villeDepart();
  // audit 4 (Yanis, 1 km from home): the rent below is a studio's; near home, say it may not be his
  const near = from && haversineKm(from.lat, from.lon, Number(v.lat), Number(v.lon)) <= 30
    ? " Si vous restez vivre chez vous, le loyer du studio ci-dessous n'est pas à compter." : "";
  return `<p class="small dist-line">${from ? distanceText(from, v.lat, v.lon) + near : 'Indiquez votre ville dans <a href="#/profil">Mon profil</a> : la distance jusqu\'ici s\'affichera sur chaque fiche, sur la carte et dans Mes vœux.'}</p>`;
}
// the town field of "Mon profil": the communes (API Géo) are searched HERE; the town is kept in this browser only, never sent
function villeField() {
  const from = villeDepart();
  return `<div class="pf-field"><div class="pf-ctl"><label for="pf-ville">Votre ville (facultatif)</label>
    <div class="dist-row"><input id="pf-ville" list="pf-communes" autocomplete="off" placeholder="ex. Arras (62)" value="${from ? esc(villeLabel(from)) : ""}">${from ? '<button type="button" id="pf-ville-clear" class="small">Retirer</button>' : ""}</div><datalist id="pf-communes"></datalist>
    <p class="small" id="pf-ville-out" aria-live="polite">${from ? `Ville enregistrée : ${esc(villeLabel(from))}.` : ""}</p></div>
    <div class="pf-why">Ce que ça change : la distance jusqu'à chaque formation s'affiche ; à votre première visite, la recherche part de votre ville. Votre ville n'est jamais envoyée au site. <details class="pf-more"><summary>En savoir plus</summary>La distance s'affiche sur la fiche, dans la recherche et dans Mes vœux. Les communes sont cherchées dans ce navigateur.</details></div></div>`;
}
function bindVille(redraw) {
  const input = document.getElementById("pf-ville");
  if (!input) return;
  const out = document.getElementById("pf-ville-out"), list = document.getElementById("pf-communes");
  const clear = document.getElementById("pf-ville-clear");
  if (clear) clear.onclick = () => { store.set("villeDepart", null); redraw(); };
  input.addEventListener("focus", () => { communesLoad(); }, { once: true });
  input.addEventListener("keydown", (e) => { if (e.key === "Enter") e.preventDefault(); });   // never submits the profile form
  input.addEventListener("input", async () => {
    const C = await communesLoad();
    if (!C || !input.isConnected) return;
    const q = foldTxt(input.value.replace(/\s*\(\w{1,3}\)\s*$/, ""));
    const exact = C.find((c) => villeLabel(c) === input.value.trim());
    if (exact) {
      store.set("villeDepart", { nom: exact.nom, dep: exact.dep, lat: exact.lat, lon: exact.lon });
      out.textContent = `Ville enregistrée : ${villeLabel(exact)}.`;
      return;
    }
    if (q.length < 2) { list.innerHTML = ""; return; }
    const hits = C.filter((c) => c.cle.startsWith(q)).slice(0, 30);
    list.innerHTML = hits.map((c) => `<option value="${esc(villeLabel(c))}">`).join("");
    // audit 3 (Yanis): a name typed in full that only ONE commune carries is that commune (homonyms still ask to choose)
    const same = C.filter((c) => c.cle === q);
    if (same.length === 1) {
      const c = same[0];
      store.set("villeDepart", { nom: c.nom, dep: c.dep, lat: c.lat, lon: c.lon });
      out.textContent = `Ville enregistrée : ${villeLabel(c)}.`;
      return;
    }
    out.textContent = hits.length ? "Choisissez votre commune dans la liste." : "Aucune commune de ce nom.";
  });
}
// the distance from the student's town to a formation, for a list row (Mes vœux): "" without a town or coordinates
function kmFromHome(lat, lon) {
  const from = villeDepart();
  if (!from || lat == null || lon == null || !Number.isFinite(Number(lat)) || !Number.isFinite(Number(lon))) return "";
  return `${fmt(Math.round(haversineKm(from.lat, from.lon, Number(lat), Number(lon))))} km de chez vous`;
}
// sprint V2: doing the formation as an apprentice (apprentissage.py): free tuition and a salary, the CFA that teach it here,
// where to find a company; official links only, never a computed salary
function apprentiCard(a, adulte) {
  if (!a || !a.propose) return "";
  const offres = (a.offres || []).length ? `<p class="small">${a.offres.length > 1 ? "Ces établissements la proposent" : "Cet établissement la propose"} en apprentissage (pas de statistiques d'admission publiées pour cette voie) :</p>
    <ul class="small">${a.offres.map((o) => { const url = carteFiche(o);
      return `<li>${esc(o.etablissement)}${o.ville ? ` · ${esc(o.ville)}` : ""}${appParcours(o) ? ` · ${appParcours(o)}` : ""}${url ? ` · <a href="${esc(url)}" target="_blank" rel="noopener noreferrer">sa fiche Parcoursup ↗</a>` : ""}${/^\d{1,9}$/.test(o.cod_aff_form || "") ? ` ${appVoeuButton(o.cod_aff_form, appNom(o))}` : ""}</li>`; }).join("")}</ul>` : "";
  return `<div class="card app-card" id="app-card"><h2>Et en apprentissage ?</h2>
    <ul class="small">
      <li><strong>Pas de frais de formation</strong> : la formation d'un apprenti est gratuite pour lui (Code du travail, article L6211-1).</li>
      <li><strong>Un salaire</strong> : un pourcentage du Smic qui dépend de votre âge et de l'année de formation. <a href="${esc(a.liens.salaire)}" target="_blank" rel="noopener">Calculer votre salaire d'apprenti ↗</a></li>
      <li><strong>Il faut un employeur</strong> : on signe un contrat d'apprentissage avec une entreprise, puis on alterne cours et travail. <a href="${esc(a.liens.entreprises)}" target="_blank" rel="noopener">Trouver une entreprise qui recrute des apprentis (La bonne alternance) ↗</a></li>
    </ul>${appOfficiel(a.officiel, false, adulte)}
    ${a.sies_apprentissage ? '<p class="small">Cette formation est elle-même proposée en apprentissage.</p>' : ""}${offres}
    <p class="muted small">Pour en savoir plus sur le salaire et les droits de l'apprenti : <a href="${esc(a.liens.guide)}" target="_blank" rel="noopener">guide officiel de La bonne alternance ↗</a>. Une formation en apprentissage a sa propre fiche Parcoursup : vérifiez-la.</p></div>`;
}
// PR 18 (owner, 2026-11-28): the contract and the minimum pay AS service-public.gouv.fr PRINTS THEM (aides.r_apprenti): the
// page's own sentences and table cells, its « Vérifié le » date and links. A quote, never a salary computed for the student.
const SP_HOST = /^https:\/\/www\.service-public\.gouv\.fr\//;
function appOfficiel(o, open, adulte) {
  if (!o || !Array.isArray(o.ages) || !Array.isArray(o.annees) || !SP_HOST.test(o.source || "")) return "";
  const link = (u, t) => (SP_HOST.test(u || "") ? ` <a href="${esc(u)}" target="_blank" rel="noopener">${esc(t)} ↗</a>` : "");
  const years = o.annees.map((r) => `<div class="app-annee"><p class="small"><strong>${esc(r.annee)}</strong></p><ul class="small">${r.cellules.map((c, j) => `<li><strong>${esc(o.ages[j] || "")}</strong> : ${c.map((x) => esc(x)).join("<br>")}</li>`).join("")}</ul></div>`).join("");
  // audit 7 (Yanis): the pay table first (the testers stopped at the two contract sentences that opened the fold), its name in the summary
  // audit 7 round 4 (Yanis): the summary names an amount, so a student who never opens the fold still reads one: the official
  // cell of the 18-20 column, first year, QUOTED as printed (« 43 % du Smic, soit 815,86 € »), only when it is one line naming
  // euros; never a salary computed for the student
  // audit 8 (owner, 2026-12-14: Karim, 27, read the 18-20 cell; second pass: Sophie, 20, then read the 26+ cell): outside
  // terminale the summary quotes BOTH the 18-20 column and the table's LAST one (« 26 ans et plus »), each with its age; the
  // whole table stays in the fold
  const cellOf = (i) => (i >= 0 && o.annees[0] && Array.isArray(o.annees[0].cellules) ? o.annees[0].cellules[i] : null);
  // a cell is quoted when it is one line naming euros, or (its first line) a short « … du Smic » line: verbatim, never computed
  const quote = (i) => {
    const c = cellOf(i);
    if (!Array.isArray(c) || !c.length) return "";
    if (c.length === 1 && /€/.test(c[0])) return `à ${esc(o.ages[i])}, « ${esc(c[0])} »`;
    return /\bSmic\b/.test(c[0]) && c[0].length <= 60 ? `à ${esc(o.ages[i])}, « ${esc(c[0])} »` : "";
  };
  const i18 = o.ages.findIndex((x) => /^18\b/.test(String(x || ""))), iLast = o.ages.length - 1;
  const parts = adulte ? [...new Set([i18, iLast])].map(quote).filter(Boolean) : [cellOf(i18)].filter((c) => Array.isArray(c) && c.length === 1 && /€/.test(c[0])).map(() => quote(i18));
  const ex = parts.length && o.annees[0] ? ` : en ${esc(o.annees[0].annee)}, ${parts.join(" ; ")} brut par mois` : "";
  // audit 8 fourth pass (Karim): the page's own « Âge maximum » sentence, quoted (aides.r_apprenti `age`); outside terminale in
  // the summary itself, beside the « 26 ans et plus » cell it bounds; the « pas d'âge maximum » cases in the fold
  const ag = o.age && typeof o.age.maximum === "string" ? o.age : null;
  const agSum = adulte && ag ? `. Âge : « ${esc(ag.maximum)} »` : "";
  const agFold = ag ? `<p class="small">« ${esc(ag.maximum)} »${ag.sans_maximum && Array.isArray(ag.sans_maximum.cas) ? ` « ${esc(ag.sans_maximum.phrase)} »</p><ul class="small">${ag.sans_maximum.cas.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "</p>"}` : "";
  return `<details class="app-officiel"${open ? " open" : ""}><summary>Salaire minimum de l'apprenti (tableau officiel)${ex}${agSum}${ex ? ". Tout le tableau et le contrat" : " et contrat"}, d'après service-public.gouv.fr</summary>
    <div class="grille-officielle">
    <p class="small"><strong>${esc(o.titre)}</strong>, selon l'âge de l'apprenti et l'année du contrat :</p>
    <div class="app-grille">${years}</div>
    ${(o.notes || []).map((x) => `<p class="small">« ${esc(x)} »</p>`).join("")}
    ${(o.contrat || []).map((x) => `<p class="small">« ${esc(x)} »</p>`).join("")}
    ${agFold}
    <p class="muted small">Citation de la page officielle${o.verifie ? `, vérifiée le ${esc(o.verifie)} par service-public.gouv.fr` : ""} :${link(o.source, "Contrat d'apprentissage")}. Ce sont des minimums bruts publiés : SupCompass ne calcule pas votre salaire.${link(o.simulateur, "Estimer le salaire d'un apprenti")}${link(o.entreprises, "Trouver une entreprise qui recrute en alternance")}</p></div></details>`;
}
function apprentiInsertionCard(a) {
  const n = a && a.national;
  if (!n || !n.voies.length) return "";
  return `<div class="card"><h2>Après ce BTS : en apprentissage ou en lycée ?</h2>
    <p class="small">Dans toute la France, pour ce BTS (${esc(n.voies[0].annee)}). Chaque établissement publie ses propres taux ; on montre le taux du milieu des établissements qui le publient ${estimTag("médiane des établissements, pas un taux national")}.</p>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Voie</th><th class="num">En emploi 6 mois après la sortie</th><th class="num">Poursuivent leurs études</th><th class="num">Établissements qui publient ce taux</th></tr>
    ${n.voies.map((v) => `<tr><td>${esc(v.libelle)}</td>
      <td class="num" data-label="En emploi 6 mois après la sortie">${fmt(v.emploi_med)} % <span class="muted small">(la moitié des établissements entre ${fmt(v.emploi_q1)} et ${fmt(v.emploi_q3)} %)</span></td>
      <td class="num" data-label="Poursuivent leurs études">${v.poursuite_med !== null && v.poursuite_med !== undefined ? `${fmt(v.poursuite_med)} %` : "—"}</td>
      <td class="num" data-label="Établissements qui publient ce taux">${fmt(v.n_emploi)} sur ${fmt(v.n_etab)}</td></tr>`).join("")}</table></div>
    <p class="muted small">Le taux d'emploi compte les jeunes qui ont quitté les études ; les petits effectifs ne sont pas publiés. Source : Inserjeunes (ministère de l'Éducation nationale), sortants de dernière année. Ce sont des résultats passés, pas une promesse d'emploi.</p></div>`;
}

