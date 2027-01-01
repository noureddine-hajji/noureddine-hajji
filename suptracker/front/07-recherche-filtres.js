// ---- R3 (owner, 2026-11-12): the advanced filters shared by the search and the map -----------------------------------------
// The bands come from /api/meta (filtres.vocab): the search is filtered on the server, the map in the browser, with the SAME limits.
// The zone filter sends the profile with the search (bac, specialties, mention), never stored, never in the audience figures. The
// complementary phase is a fact of a past campaign (admits), never places left this year. Nothing is ever sorted by these values.
const FI_TITLE = { zone: "Zone pour votre profil", statut: "Type d'établissement", capacite: "Capacité", complementaire: "Phase complémentaire", taux: "Taux d'accès officiel" };
const FI_HELP = {
  zone: "Lue pour votre profil (bac, spécialités, mention), comme dans « Mes vœux » : rien n'est enregistré. « Vœu de sécurité » ne garde que les sécurités solides ; les autres sont « à confirmer ». « Accès très ouvert » : une licence non sélective de votre secteur, quand votre académie est dans votre profil. « Hors-profil » : très peu d'admis avec votre mention ou moins. « Rare pour votre bac » : trop peu de candidats ou d'admis de votre bac pour donner une zone. Des repères, pas des chances.",
  complementaire: "Des admis en phase complémentaire lors de la campagne de la formation : pas une promesse de places cette année.",
  taux: "Le taux d'accès officiel de la formation, tous candidats confondus : un repère, pas vos chances.",
};
const fiOptions = (g) => ((typeof META !== "undefined" && META && META.filtres && META.filtres[g]) || []);
// the band of a value: lower limit included, upper limit excluded (twin of filtres.band)
function filtreBand(v, bands) {
  if (v === null || v === undefined) return null;
  const b = (bands || []).find((x) => (x.min === null || x.min === undefined || v >= x.min) && (x.max === null || x.max === undefined || v < x.max));
  return b ? b.key : null;
}
// R4: a zone is drawn with its colour token AND its shape, the map's (rond = sécurité, carré = cible, triangle = ambitieux, an empty
// ring for every other reading), and always beside its name: never the colour or the shape alone. One shape helper for the map
// markers, the "Où je me situe" chart, the pills, the badges and the result cards.
function zoneShape(z, cx, cy, r, attrs) {
  return z === "cible" ? `<rect x="${cx - r * 0.85}" y="${cy - r * 0.85}" width="${r * 1.7}" height="${r * 1.7}" ${attrs}/>`
    : z === "ambitieux" ? `<path d="M${cx},${cy - r * 1.05}L${cx + r * 1.05},${cy + r * 0.85}L${cx - r * 1.05},${cy + r * 0.85}Z" ${attrs}/>`
      : z === "ouvert" ? `<path d="M${cx},${cy - r * 1.15}L${cx + r * 1.15},${cy}L${cx},${cy + r * 1.15}L${cx - r * 1.15},${cy}Z" ${attrs}/>`
        : `<circle cx="${cx}" cy="${cy}" r="${r}" ${attrs}/>`;
}
const ZONE_FILLED = ["securite", "ouvert", "cible", "ambitieux"];
function zoneMark(z, large) {
  const filled = ZONE_FILLED.includes(z);
  // owner, 2026-11-19: a « sécurité large » is the sécurité circle inside a ring (shape + name, never the colour alone)
  if (large && z === "securite") return `<svg class="zmark" viewBox="0 0 14 14" aria-hidden="true"><circle cx="7" cy="7" r="3.6" fill="currentColor"/><circle cx="7" cy="7" r="6" fill="none" stroke="currentColor" stroke-width="1.4"/></svg>`;
  return `<svg class="zmark" viewBox="0 0 14 14" aria-hidden="true">${zoneShape(z, 7, 7, filled ? 5.5 : 4.3,
    filled ? 'fill="currentColor"' : 'fill="none" stroke="currentColor" stroke-width="2"')}</svg>`;
}
// the « sécurité large » nuance: only on a sure sécurité, never on an uncertain one
const isLargeShown = (z, uncertain, large) => !!large && z === "securite" && !uncertain;
// a zone pill: filled with the zone's token, its shape, its name
function zonePillHtml(z, uncertain, large, fiab) {
  const zz = ZONES[z];
  if (!zz) return "";
  const L = isLargeShown(z, uncertain, large), h = zoneHelp(L ? "securite_large" : z);
  // audit 8 eighth pass (mesures M1, m1; Yanis M5): with a reliability (L'essentiel's tile), the zone's full name as on the search
  // card and in Mes vœux (« Vœu de sécurité »), then « fiabilité : … », never « Sécurité incertaine »; legends keep the short name
  const name = fiab ? zz.label : (uncertain && zz.unc) || zz.label.replace(/^Vœu /, "");
  return `<span class="zone-pill${uncertain ? " z-unc" : ""}" style="background:${zz.color}"${h ? ` title="${esc(h)}"` : ""}>${zoneMark(z, L)}${esc(name)}${L ? " large" : ""}</span>${fiabChip(fiab)}`;
}
// PR T4 (owner, 2026-12-02): one zone, one answer. Every page that draws a formation's zone for the profile (search cards, « Où je
// me situe », Mes vœux, L'essentiel) draws it through zoneBadgeOf: a sécurité read on fewer than SMALL_COHORT admits of the
// student's bac (journey's small_cohort) is drawn like an uncertain one (never « solide », voeux.read_list) and carries this badge
// audit 7 round 4 (Yanis): « moins de 10 admis » still sat beside « 64 sur 93 classés assez haut »: the badge itself now says what
// an admit is (a candidate who ACCEPTED a place), so being ranked high and few admits no longer read as a contradiction
// audit 7 round 7 (Yanis, again): « ont accepté une place » beside « 64 sur 93 » still read as a contradiction: the badge says the
// students of the bac who finally ENTERED (the admits), the help keeps why being ranked high is not entering
const SMALL_COHORT_TXT = `moins de ${SMALL_COHORT} élèves de votre bac y sont finalement entrés`;
// audit 8 tenth pass (Inès M1): « moins de 10 » read « a few got in » where the ministry published NO proposal to the student's bac:
// the published zero and its campaigns are said instead (zero_publie: the latest campaign, campagnes / sans counted by journey)
const smallCohortTxt = (f) => (f && f.zero_publie && f.zero_publie.candidats > 0
  ? `aucune proposition à ${f.zero_publie.candidats > 1 ? `${fmt(f.zero_publie.candidats)} candidats` : "un candidat"} de votre bac en ${f.zero_publie.session}${zeroCampsTxt(f.zero_publie)}`
  : SMALL_COHORT_TXT);
// audit 7 (Yanis): « moins de 10 admis » sat beside « 41 sur 184 classés assez haut »: being ranked high enough for an offer is not
// being admitted (many take another offer), said in the help and in L'essentiel's note
const SMALL_COHORT_HELP = `Lecture moins solide : moins de ${SMALL_COHORT} élèves de votre bac y sont finalement entrés (les admis, qui ont accepté une place) lors de la dernière campagne. Être classé assez haut pour recevoir une proposition ne veut pas dire être admis : beaucoup de candidats choisissent une autre formation. Ce vœu ne compte pas comme une sécurité solide.`;
// a search card (short: it must fit one phone screen, UC8) says it in fewer words; the title keeps the whole sentence
// audit 8 pass 8: the short form says who is counted (every series of the bac)
const SMALL_COHORT_COURT = `moins de ${SMALL_COHORT} de votre bac (toutes séries) y sont entrés`;
// audit 8 eleventh pass (Inès M2): « toutes séries » is bac techno vocabulary; a bac pro reads « toutes spécialités »; a route the
// ministry published NO proposal to on every campaign reads that zero (« 0 sur 4 campagnes »), never « moins de 10 »
function smallCohortCourt(f, serie) {
  const z = f && f.zero_publie;
  if (z && z.candidats > 0) return isNum(z.campagnes) && z.campagnes >= 2 && z.sans >= z.campagnes
    ? `aucune proposition à votre bac (0 sur ${z.campagnes} campagnes) : rare` : `aucune proposition à votre bac en ${z.session} : rare`;
  return serie === "bp" ? SMALL_COHORT_COURT.replace("toutes séries", "toutes spécialités") : SMALL_COHORT_COURT;
}
function smallCohortBadge(court, f, serie) {
  let s = serie;
  if (!s && court && typeof store !== "undefined") { const p = store.get("profile", null); s = p && typeof p === "object" ? p.serie : null; }
  return ` <span class="badge warnb" title="${esc(SMALL_COHORT_HELP)}">${esc(court ? smallCohortCourt(f, s) : f && f.zero_publie ? smallCohortTxt(f) : SMALL_COHORT_TXT)}</span>`;
}
const READ_ZONES = ["securite", "ouvert", "cible", "ambitieux"];
// PR T5 (owner, 2026-12-03): ONE badge for a fee-charging private establishment (planb.paid: « Privé enseignement supérieur » or
// « Privé hors contrat »), the same words on the search filter's side, Plan B, « Compléter », Mes vœux, the shared list, the
// reorientation list and the job page; `payant` is the map layer's name of the same rule (carte.statut_of)
const PAID_TXT = "privé payant";
const PAID_HELP = "Établissement privé hors contrat ou d'enseignement supérieur privé : des frais de scolarité sont demandés. Vérifiez-les sur la fiche Parcoursup.";
// sprint A1: a row that is not « privé payant » says the year's fee its fiche prints when it is large (fraisBadge, once /api/frais is read)
const paidBadge = (x, sep = "") => (x && (x.paid === true || x.payant === true) ? `${sep}<span class="badge warnb" title="${esc(PAID_HELP)}">${PAID_TXT}</span>${tipTxt(PAID_HELP)}`
  : x && x.cod_aff_form != null ? fraisBadge(String(x.cod_aff_form), sep) : "");
// `serie`: the bac the zone was read for when it is not the stored profile's (a shared list read for its joined profile: Codex)
function zoneBadgeOf(f, court, serie) {
  if (f && f.status === "nouvelle") return nouvelleHtml(f);
  if (f && f.hors_carte) return horsCarteHtml(f);       // owner, 2026-12-22: off the newest map = no zone, on every page of the list
  const small = !!(f && f.small_cohort && READ_ZONES.includes(f.zone));    // a reading zone only, never « indéterminé »
  // owner, 2026-12-16: the category, then its reliability (forte / moyenne / faible) beside it, never « incertaine » in the name
  return `${zoneBadge(f && f.zone, !!(f && f.uncertain) || (small && f.zone === "securite"), f && f.large, serie, fiabiliteOf(f))}${small ? smallCohortBadge(court, f, serie) : ""}${f && f.hors_secteur && f.plafond && READ_ZONES.includes(f.zone) ? secteurBadge(f.plafond) : ""}`;
}
// owner, 2026-12-16: the zone's reliability, apart from its category (journey.fiabilite): « forte » = the reading is sure and the
// cohort not small (for a sécurité exactly « sécurité solide »), « faible » = the reading hesitates between two zones, « moyenne »
// = every other uncertain or small-cohort zone, or a rate near the zone's threshold (presSeuil)
const FIAB_ZONES = ["securite", "cible", "ambitieux", "hors_profil"];
// owner, 2026-12-27 (journey.pres_seuil): the rate is under 5 points from the threshold that holds this « cible » or « ambitieux »: on the
// side where the rate decides only (sprint 12: never where crossing it would leave the zone as it is, the share of admits holding it).
// Read with the share (`lire`, stage 2); every page's row carries the answer (`pres_seuil`)
function presSeuilDe(zone, t, part, spe) {
  const { ambitieux_access: bas, securite_access: haut, pres_seuil: d } = ZONE_RULES;
  if (!isNum(t) || !isNum(part)) return false;
  if (zone === "ambitieux") return bas - d < t && t < bas && zoneOf(bas, part, spe) !== zone;
  return zone === "cible" && ((bas <= t && t < bas + d) || (haut - d < t && t < haut && zoneOf(haut, part, spe) !== zone));
}
const presSeuil = (f) => !!f && (f.zone === "cible" || f.zone === "ambitieux") && !!f.pres_seuil;
// owner, 28 December 2026 (journey.saut): the rate the fiche publishes for the student's bac was in another band (under 30 %, 30 to 70 %, from
// 70 %) the campaign before: a « cible » or an « ambitieux » is then never « fiabilité forte »
// Plan B and « Compléter ma liste » send the two rates (`saut`), without `lec`
const sautDe = (f) => !!(f && (f.saut || (f.lec && f.lec.saut))) && (f.zone === "cible" || f.zone === "ambitieux");
function fiabiliteOf(f) {
  if (!f || !FIAB_ZONES.includes(f.zone)) return null;
  if (f.hesite) return "faible";
  return f.uncertain || f.small_cohort || f.hors_secteur || presSeuil(f) || sautDe(f) ? "moyenne" : "forte";
}
// audit 11, PR 2 (quotas.py): the cap the fiche prints on the candidates of another sector (or académie). `plafond` is served for
// everyone; whether the student lives elsewhere is read in the page where the zones are asked without the académie (the map)
const plafondTxt = (c) => `La fiche Parcoursup limite à ${fmt(c.taux, 1)} % ${c.annee ? `en ${c.annee} ` : ""}la part des candidats venant d'${c.qui === "academie" ? "une autre académie" : "un autre secteur"}.`;
const IDF_ACADS = ["Paris", "Créteil", "Versailles"];
const ailleurs = (a, moi) => !!a && !!moi && moi !== "Etranger" && a !== moi && !(IDF_ACADS.includes(a) && IDF_ACADS.includes(moi));
const secteurBadge = (c) => ` <span class="badge warnb" title="${esc(`${plafondTxt(c)} Votre académie n'est pas celle de la formation.`)}">${c.qui === "academie" ? "autre académie" : "autre secteur"} : ${fmt(c.taux, 1)}&nbsp;% au plus</span>`;
const FIAB_HELP = {
  forte: "Fiabilité forte : la lecture est nette et assez d'admis de votre bac la soutiennent. Pour un vœu de sécurité, c'est une « sécurité solide ».",
  moyenne: "Fiabilité moyenne : la zone repose sur peu d'admis de votre bac, sur une seule campagne ou sur un chiffre qui n'est pas celui de votre propre série. Ou bien, pour un vœu de sécurité, le taux est trop près du repère : il est sous 80 %, ou moins de 70 taux comparables sur 100 ont tenu l'année suivante. Entre 80 et 90 %, ce peut être aussi que nous n'avons pas la preuve que des taux comparables tiennent. Pour un vœu cible ou ambitieux, le taux est à moins de 5 points d'une limite de zone, ou il était de l'autre côté l'année d'avant. Ou encore, la fiche limite les candidats d'un autre secteur et votre académie n'est pas celle de la formation.",
  faible: "Fiabilité faible : les chiffres hésitent entre deux zones.",
};
function fiabChip(lvl) {
  return lvl ? ` <span class="zfiab zfiab-${lvl}" title="${esc(FIAB_HELP[lvl])}">fiabilité&nbsp;: ${lvl}</span>` : "";
}
// a zone badge (tables): outlined in the zone's token, its shape, its full name
function zoneBadge(z, uncertain, large, serie, fiab) {
  const zz = ZONES[z];
  if (!zz) return '<span class="badge">non situé</span>';
  const L = isLargeShown(z, uncertain, large), h = zoneHelp(L ? "securite_large" : z, serie || zoneSerie());
  const name = fiab ? zz.label : (uncertain && zz.unc) || zz.label;
  // owner, 2026-12-18 (audit 8 eleventh pass, Yanis): a sécurité of « moyenne » or « faible » reliability is drawn lighter (dashed
  // outline), so a student skimming the colours never counts it as solid; the words stay the same
  return `<span class="badge zbadge${uncertain || (fiab && fiab !== "forte") ? " z-unc" : ""}${fiab ? ` z-fiab-${fiab}` : ""}" style="--zc:${zz.color}"${h ? ` title="${esc(h)}"` : ""}>${zoneMark(z, L)}${esc(name)}${L ? " large" : ""}</span>${fiabChip(fiab)}`;
}


// owner, 2026-11-16: a shared search opens the search page with its parameters (checked there)
function viewRecherche(raw) {
  carteUI.pendingShare = raw || "";
  location.replace("#/carte");
}
// owner, 2026-11-15: the list search and the map are ONE page ("Rechercher une formation"); an old "#/s/<mots>" link (search ideas,
// a shared link) opens it with its keyword
async function viewSearch(q) {
  if (!q) return viewHome();
  if (neSaitPas(q)) { location.replace("#/interets"); return; }
  carteUI.pendingQ = q;
  location.replace("#/carte");
}

function stageCard(title, keys, rec, note) {
  return `<div class="card stage"><h3>${title}</h3>${keys.map((k) => `<div class="kv"><span>${esc(label(k))}</span><strong>${fmt(rec[k])}</strong></div>`).join("")}
    ${note ? `<p class="muted small">${note}</p>` : ""}</div>`;
}

