// ---- lot 2 (Claude design guidelines): the summary comes before the detail; details live in tabs ----
// summaryBand: four figures read at a glance (official access rate, the student's zone, admits, jobs); every tile opens its tab.
// The zone tile is filled by the Plan B answer (same profile, same zone as « Mon parcours »); without a stored profile it asks for one.
const fmt2 = ((nf) => (x) => nf.format(Number(x)))(new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
// who the admits are (owner, 2026-11-10): the PUBLISHED counts of nouveaux bacheliers and other admits (admis.py on the server);
// the bar is drawn only when they add up to the published total; the label in lists comes from the server's fixed rule
const AUTRES_LABEL = "Majorité d'admis hors nouveaux bacheliers";
const autresBadge = (x) => (x && x.autres_majoritaires ? ` <span class="badge autres" title="Plus d'admis déjà bacheliers ou venus d'un autre parcours (réorientation, reprise d'études…) que de nouveaux bacheliers, sur au moins 10 admis">${AUTRES_LABEL}</span>` : "");
function admisBar(a) {
  if (!a) return "";
  const head = `<strong>Qui sont les admis ${esc(a.session)} ?</strong>`;
  // sprint Q5: the definitions are folded (the summary stays short on a phone); the text is unchanged
  const note = `<details class="adm-more"><summary class="small">Nouveaux bacheliers, autres admis : que veulent dire ces mots ?</summary><p class="muted small">Nouveaux bacheliers : ils passaient le bac l'année de leur admission. Autres admis : ils avaient déjà le bac ou venaient d'un autre parcours (réorientation, reprise d'études…) ; le ministère ne les détaille pas. Les mentions et les séries de bac publiées ne concernent que les nouveaux bacheliers.</p></details>`;
  if (!a.coherent) return `<div class="adm"><p class="small">${head} ${fmt(a.admis_neobac)} nouveaux bacheliers et ${fmt(a.admis_autres)} autres admis publiés, pour ${fmt(a.admis)} admis : les deux effectifs ne font pas exactement le total publié, la répartition n'est pas dessinée.</p>${note}</div>`;
  const w = (n) => (100 * n / a.admis).toFixed(2);
  const bar = `<div class="adm-bar" role="img" aria-label="${fmt(a.admis_neobac)} nouveaux bacheliers et ${fmt(a.admis_autres)} autres admis sur ${fmt(a.admis)} admis"><span class="neo" style="width:${w(a.admis_neobac)}%"></span><span class="autres" style="width:${w(a.admis_autres)}%"></span></div>
    <p class="small"><span class="adm-key neo"></span>${fmt(a.admis_neobac)} nouveaux bacheliers${a.pct_neobac != null ? ` (${pct(a.pct_neobac)} des admis)` : ""} · <span class="adm-key autres"></span>${fmt(a.admis_autres)} autres admis</p>${note}`;
  // owner, 2026-12-04 (phone-light version): on a phone the bar and its legend fold under the heading, which keeps the share
  // of nouveaux bacheliers and the label in sight (the same bar, written once)
  if (narrow()) return `<details class="adm adm-fold"><summary class="small">${head}${a.pct_neobac != null ? ` ${pct(a.pct_neobac)} de nouveaux bacheliers` : ""}${autresBadge(a)}</summary>
    ${bar}</details>`;
  return `<div class="adm"><p class="small">${head}${autresBadge(a)}</p>
    ${bar}</div>`;
}
const admisCell = (a) => (!a ? "—" : `${fmt(a.admis_neobac)} / ${fmt(a.admis_autres)}${a.coherent ? "" : ` <span class="muted small">(total publié ${fmt(a.admis)})</span>`}${autresBadge(a)}`);
// R2 (owner, 2026-11-11): ONE sourced figure for the profile beside the official access rate (inside the lot 2 summary section).
// It is a figure the "Selon votre bac" card shows for the same profile, chosen by the same rules (a published figure replaces an
// estimate, never beside it), for the page's own campaign:
//   bac général: this formation's own report row (the doublette, else its "Autres doublettes" line) when the report has a bac
//     général table; else the similar formations' estimate; else the national group's estimate; else (no doublette figure)
//     the card's "votre bac" row, the formation's bac général proposal rate from published counts;
//   bac techno / pro: the student's line of the report (pickVoie); else the card's "votre bac" row (the proposal rate of the
//     student's route in this formation, "peu de candidats" below 20, as on the card) — review: never the latest campaign's
//     estimate on an older page, never a figure the card does not show;
//   outside terminale: the estimated access (sprint 21), in its own tile.
// Never a chance: a past rate of candidates like the student, with its source and, for a report row, its counts.
// owner, 2026-12-22: the newest published campaign first (served `suivant`: the same report lines, fiche and totals, read by the same
// chain), the ministry's latest campaign beside it as `avant`; where the newest one publishes nothing for the profile, the latter alone
// the rate of each bac route, the search card's (carte.suivants over carte.bac_lines): the next campaign's published one first, dated
function bacsRecents(d) {
  const n = d.suivant, out = { ...d.bacs };
  if (n) for (const b of ["bg", "bt", "bp"]) {
    const f = n.fiche && n.fiche[b], x = n.bacs && n.bacs[b];
    if (f && isNum(f.taux)) out[b] = { taux: f.taux, source: "fiche", n: f.candidats, session: n.session, ...(isNum(f.propositions) ? { propositions: f.propositions } : {}) };
    else if (x && isNum(x.taux) && x.n >= DBL_SEUIL) out[b] = { ...x, session: n.session };
  }
  return out;
}
// sprint 12.4: on the page of a formation back after a year (`absente`) the new campaign leads. What its fiche holds of the student's bac is
// said as it is (never « aucun chiffre publié » over a thin one the page prints below), and an estimate made on the older official rate
// carries its year and its calculation: 36155 read « 70,6 % » undated under 2026, where the 2026 fiche prints 36 % for 19 candidates
function bacRetour(d, prof, pr, sv) {
  const neuf = d.fiche_suivante, f = neuf && neuf.bacs && neuf.bacs[["bt", "bp"].includes(prof.serie) ? prof.serie : "bg"], R = ruptureOf(RUPT_TAUX);
  const peu = !!f && Number(f.candidats) > 0 && Number(f.candidats) < DBL_SEUIL;
  const dit = peu ? `moins de ${DBL_SEUIL} candidats de votre bac en ${neuf.annee}` : `aucun chiffre ${sv.session} publié pour votre bac`;
  return { bac_retour: dit, bac_peu: peu, ...(pr.kind === "aucun" ? { why: dit } : {}),
    ...(ESTIM_SOURCES.includes(pr.source) ? { base: { session: d.record.session, ancien: !!R && Number(d.record.session) < R.depuis } } : {}) };
}
function profileRate(d, prof) {
  const was0 = profileRateAn(d, prof), n = d && d.suivant;
  // sprint 1 of January 2027 (audit 13, speed M1; owner, 24 December 2026: « mets le taux 2026 en grand »): with no figure published
  // for the profile, the big figure is the all-candidates rate of the newest campaign, dated, the ministry's own beside it with
  // its year; 9641 read « 99 % » with no year for a bac général student while Mes vœux and the page without a profile read 51 %
  const sv = d && d.campagne_suivante && isNum(d.campagne_suivante.taux) ? d.campagne_suivante : null;
  // also when the ministry printed no 2025 rate (50172: the page said « — » where the card said 65,5 %); `haut`: the newer rate is above
  // the official one, which the zone still reads (journey.zone_rate: a newer all-candidates rate lowers a zone, never raises it)
  const seul = !!was0 && (was0.source === "officiel" || (was0.kind === "aucun" && !["bt", "bp"].includes(prof.serie))), off0 = seul && isNum(was0.taux);
  const was = !seul ? was0
    : sv ? { kind: "publie", what: "tous les candidats", source: "officiel", taux: sv.taux, session: sv.session, suiv: true, haut: off0 && sv.taux > was0.taux && !sv.absente,
      officiel: off0 ? { taux: was0.taux, session: d.record.session } : null, ...(sv.recoupe === false || sv.a_venir === true ? { attente: true } : {}), ...(isNum(sv.peu) ? { peu: sv.peu } : {}) }
      : !off0 ? was0 : { ...was0, session: d.record.session };   // its label (profileRateTile): the newest campaign by its year alone, the ministry's rate said official with its year
  if (was && was.kind !== "incomplet" && sv && sv.absente) Object.assign(was, bacRetour(d, prof, was, sv));
  if (!n || !was || was.kind === "incomplet") return was;
  const now = profileRateAn({ record: { session: n.session }, rapport: n.rapport, fiche_profil: n.fiche, bacs: n.bacs }, prof);
  if (!now || now.kind !== "publie" || !isNum(now.taux)) return was;
  return { ...now, suivant: true, avant: was.kind === "publie" && was.source !== "officiel" && isNum(was.taux) ? { taux: was.taux, session: d.record.session } : null };
}
function profileRateAn(d, prof) {
  if (!prof || isReo(prof)) return null;
  const serie = ["bg", "bt", "bp"].includes(prof.serie) ? prof.serie : "bg";
  const rp = d.rapport, dbl = d.doublettes;
  const series = dbl && dbl.series;
  // Codex (PR #54): the series and estimates carry every campaign of the lineage, their top-level figure is the LATEST one;
  // the tile reads the entry of the page's own campaign, beside the official rate of that campaign
  const session = d.record && d.record.session;
  const at = (trend) => (trend || []).find((t) => t.session === session) || null;
  // PR 2: the rate the fiche publishes for the route (served for the page's own campaign only, usable rows only)
  const fiche = () => {
    const fp = d.fiche_profil && d.fiche_profil[serie];
    return fp && Number.isFinite(fp.taux) ? { kind: "publie", taux: fp.taux, what: RP_VOIE[serie], source: "fiche", annee: fp.annee, candidats: fp.candidats, serie, ...(isNum(fp.propositions) ? { propositions: fp.propositions } : {}) } : null;
  };
  // sprint A3 (elite red team): where the formation's own report publishes the route's total (the search card's « taux
  // d'accès de ce bac », /api/formation `bacs`, latest campaign only), THAT figure: a published one replaces the estimate
  const routePub = () => {
    const b = d.bacs && d.bacs[serie];
    return b && b.source === "rapport" && !b.masque && Number.isFinite(b.taux)
      ? { kind: "publie", taux: b.taux, what: RP_VOIE[serie], source: "rapport_bac", session: rp && rp.session ? rp.session : session, recoupe,
        confirmes: b.n, fragile: (b.n || 0) < DBL_SEUIL } : null;
  };
  // audit 8 third pass (owner, 2026-12-14, D1): the figure the zone reads (zoneRatePick, journey.stage2's chain); a weaker line,
  // the « Autres » line of a bac techno / pro and the similar formations' estimate stay in « Y entrer », never here
  const bacPub = () => { const t = routePub(); return t && { taux: t.taux, n: t.confirmes }; };
  const estimate = () => {                                   // the route's estimated access (a bac techno / pro row's own rate)
    const v = series && series[serie] && at(series[serie].trend);
    return v && v.acces !== null && v.acces !== undefined
      ? { kind: "serie", taux: v.acces, what: RP_VOIE[serie], source: "voie", fragile: (v.candidats || 0) < DBL_SEUIL, candidats: v.candidats,
        zero: v.taux === 0 }
      : { kind: "aucun", what: RP_VOIE[serie], why: `pas de chiffre publié pour votre bac en ${session}` };
  };
  const recoupe = !rp || rp.recoupe !== false;
  if (serie === "bg") {
    const dkey = profileDkey(prof);
    if (!dkey) return { kind: "incomplet" };                   // review: no doublette without two distinct specialties
    const x = ownHasBg(rp) ? pickRapport(rp, dkey) : null;
    const pick = zoneRatePick("bg", x && { ...x, recoupe }, fiche(), bacPub());
    if (pick === "ligne") return { kind: "publie", taux: x.taux, what: x.source === "autres" ? "paires peu fréquentes, dont la vôtre" : rpLabel(x.libelle),
      source: "rapport", session: rp.session, recoupe, en_position: x.en_position, confirmes: x.confirmes };
    if (pick === "fiche") return fiche();
    if (pick === "rapport_bac") return routePub();
    const off = d.record && d.record.taux_acces_ens;
    return isNum(off) ? { kind: "publie", taux: off, what: "tous les candidats", source: "officiel" }
      : { kind: "aucun", what: "vos deux spécialités", why: `pas de chiffre publié en ${session}` };
  }
  const v = pickVoie(rp, serie, prof.voie || null);
  const pick = zoneRatePick(serie, v && { ...v, recoupe }, fiche(), bacPub());
  // lot 1, PR 10: the report's label as a student reads it (rpLabel: « Msgn/ X » is « Management (X) »; Yanis read it raw here)
  if (pick === "ligne") return { kind: "publie", taux: v.taux, what: `votre bac, candidats « ${rpRowLabel(v, serie)} »`,
    source: "rapport", session: rp.session, recoupe, en_position: v.en_position, confirmes: v.confirmes };
  if (pick === "fiche") return fiche();
  if (pick === "rapport_bac") return routePub();
  return estimate();
}
const PR_SOURCE = {
  rapport: (pr) => `publié · rapport du jury ${esc(pr.session)}${pr.recoupe ? "" : ", pas encore recoupé"} · ${fmt(pr.en_position)} candidat${Number(pr.en_position) > 1 ? "s" : ""} sur ${fmt(pr.confirmes)} classés assez haut pour recevoir une proposition`,
  semblables: (pr) => estimTag(`rapports de ${fmt(pr.n_rapports)} formations semblables`, false, true),
  voie: (pr) => `${pr.base ? estimTag(`taux d'accès officiel de cette formation en ${esc(pr.base.session)}${pr.base.ancien ? " (ancien calcul)" : ""}, ajusté à votre bac`, false, true) : `${estimTag("taux d'accès officiel de cette formation, ajusté à votre bac", false, true)}`}${pr.fragile ? ` · peu de candidats (${fmt(pr.candidats)})` : ""}`,
  rapport_bac: (pr) => `publié · rapport du jury ${esc(pr.session)}${pr.recoupe === false ? ", pas encore recoupé" : ""} · tous les candidats de votre bac${Number.isFinite(pr.confirmes) ? ` (${fmt(pr.confirmes)} confirmés${pr.fragile ? ", peu de candidats" : ""})` : ""}`,
  fiche: (pr) => ficheSrc(pr, pr.serie),
  officiel: (pr) => `${pr && pr.officiel ? `officiel ${esc(pr.officiel.session)} : ${fmt(pr.officiel.taux, 1)}\u00a0%${pr.haut ? ", lu par votre zone" : ""} · ` : pr && pr.suiv ? "" : "taux d'accès officiel, "}${pr && pr.attente ? `chiffre ${esc(pr.session)} pas encore recoupé · ` : ""}${pr && pr.bac_peu ? esc(pr.bac_retour) : "pas de chiffre publié pour vos deux spécialités ni pour le bac général"}${pr && Number.isFinite(pr.peu) ? ` · ${fmt(pr.peu)} candidat${pr.peu > 1 ? "s" : ""} seulement : chiffre fragile` : ""}`,
};
// sprint A3: every profile figure is on the access scale (classés assez haut pour recevoir une proposition, phase principale)
const PR_COUNTS = { rapport: "classés assez haut pour recevoir une proposition", semblables: "classés assez haut pour recevoir une proposition", voie: "classés assez haut pour recevoir une proposition",
  rapport_bac: "classés assez haut pour recevoir une proposition", fiche: "classés assez haut pour recevoir une proposition",
  officiel: "classés assez haut pour recevoir une proposition" };
// owner, 2026-11-18: the profile's figure is the second half of ONE access cell (accesTile), beside the official rate
function profileRateTile(pr, extra = "", short = false) {
  // audit 8 sixth pass (C1): the official rate, when it is the profile's figure, is named as on the search card and in Mes vœux
  const head = pr && pr.source === "officiel" ? (pr.suiv ? `Taux d'accès ${esc(pr.session)}` : `Taux d'accès officiel${pr.session ? ` ${esc(pr.session)}` : ""}`) : "Pour votre profil";
  const tile = (value, note) => `<button type="button" class="sum-part sum-profil" data-goto="admission">
      <span class="sum-label">${head}</span><span class="sum-value">${value}</span><span class="sum-note">${note}</span>${extra}</button>`;
  const link = (note) => `<a class="sum-part sum-profil" href="#/profil"><span class="sum-label">Pour votre profil</span><span class="sum-value">—</span><span class="sum-note">${note}</span></a>`;
  if (!pr) return link("créez votre profil dans « Mon profil » : votre zone et le chiffre de votre bac, ou, après la terminale, la part des candidats comme vous");
  if (pr.kind === "incomplet") return link("indiquez vos deux spécialités dans « Mon profil »");
  if (pr.kind === "aucun" || pr.taux === null || pr.taux === undefined) return tile("—", `${esc(pr.what)} · ${esc(pr.why || "pas de chiffre")}`);
  // PR T4: no proposal published to the route's candidates this campaign: the counts, « rare », never a « 0 % » read as closed
  if (pr.source === "voie" && (pr.taux === 0 || pr.zero) && Number.isFinite(pr.candidats) && pr.candidats > 0) return tile("aucune proposition", esc(zeroPublieTxt(pr.candidats, null)));
  if (isNum(pr.propositions)) return tile(ficheTxt(pr), `${ficheSrc(pr, pr.serie)} : ${ZERO_RARE}`);      // audit 11, PR 1: the fiche's counts
  if (pr.taux === 0) return tile("aucune proposition", pr.source === "officiel" ? `${esc(pr.what)} · ${PR_SOURCE.officiel(pr)}` : `${esc(pr.what)} · aucune proposition publiée à ce bac lors de la dernière campagne : ${ZERO_RARE}`);   // audit 8 twelfth pass
  // audit 4 (Dubois): the big figure says at once what it counts, never read as « my chance »; Codex (PR 22): a jury report's
  // rate is en position / confirmés (classés assez haut pour recevoir une proposition); sprint A3: so is every other source
  // owner, 2026-12-13 (option A): in the two-bubble cell the note is short (what and its source); what the figure counts is said in
  // the cell's explanation, right under the bubbles
  // audit 8 eighth pass (Yanis m2: « Votre bac 100 % » in large type from ONE candidate): a figure read on fewer than DBL_SEUIL
  // candidates keeps its value (the same on every page) but never the large type, and says so first
  const v = pr.fragile ? `<span class="sum-fragile">${pct1(pr.taux)}<span class="sum-fragile-w"> · peu de candidats</span></span>` : pct1(pr.taux);
  return tile(v, `${short ? "" : `${PR_COUNTS[pr.source] || PR_COUNTS.voie} : `}${esc(pr.what)} · ${PR_SOURCE[pr.source](pr)}`);
}
// owner, 2026-11-18: the official access rate and the profile's figure in ONE cell, with one short sentence saying what each is
// (outside terminale the second half is the estimated access of sprint 21); never a chance
const ACCES_EXPLAIN = "Taux d'accès : la part des candidats de la phase principale classés assez haut pour recevoir une proposition.";   // audit 5 (Sarah): never « who received one » (another figure)
// owner, 2026-12-13 (option A): with a terminale profile the cell holds two bubbles, the profile's figure (the official rate in small
// type under it, said official) and the admits at or below the student's level (the zone's reading, filled with the zone);
// without a profile, or outside terminale, the official rate keeps its own half as before
// audit 8 seventh pass (Yanis): « 87,5 % – 100 % » read as « I don't know »: the range is said where the figure is defined
const POS_EXPLAIN = "Admis avec votre mention ou moins : la part des admis des campagnes passées qui avaient votre mention ou une mention plus basse ; elle ne dit rien des candidats refusés. Une fourchette veut dire que les chiffres publiés ne permettent pas d'être plus précis.";
const POS_EXPLAIN_MOY = "Admis sous votre moyenne : une estimation de la part des admis des campagnes passées qui avaient une moyenne plus basse que la vôtre ; elle ne dit rien des candidats refusés.";
const accesDuo = (prof, pr) => !!prof && !isReo(prof) && !!pr && pr.kind !== "incomplet";
const POS_HALF = `<div class="sum-part sum-pos" id="sum-pos"><span class="sum-label">Admis avec votre mention ou moins</span><span class="sum-value"><span class="muted">…</span></span><span class="sum-note">selon votre profil, d'après les admis passés</span></div>`;
// audit 8 eighth pass, owner's decision (2026-12-16; Mme Martin: « 92 % » first in large type, « Cible incertaine » below the fold): on a
// phone the zone and its reliability are repeated inside the access tile, under the two figures; the zone tile keeps its place
const ZONE_MINI = '<div class="sum-zone-mini small" id="sum-zone-mini" hidden><span class="sr-only">Votre zone :</span><span class="szm-v"></span></div>';
// owner, 2026-12-18 (« Lancer le lot N ainsi que tes recommandations sauf le 9 », recommendation 1): ONE large figure, a published
// one; when the profile's figure is the site's estimate (semblables, voie), L'essentiel's large figure is the official rate and the
// estimate is folded under it (the zone still reads it, said in « Pourquoi cette zone ? »)
const ESTIM_SOURCES = ["semblables", "voie"];
const estimLead = (pr, duo) => duo && !!pr && ESTIM_SOURCES.includes(pr.source) && isNum(pr.taux) && pr.taux > 0;
// 29 December 2026 (owner): how wrong the estimate can be, said in its fold only (24 December: no margin beside a figure). One sentence by
// the number of candidates of the student's bac here, measured on estimates under 100 %, where the fiche publishes the rate of that bac
// (redteam_estimation ES10). At 100 % the gap is rarer than any of the three sentences: nothing is said. Bac techno and pro only
// (source « voie »); an unknown number says nothing
function estimEcart(pr) {
  const n = pr && pr.source === "voie" ? pr.candidats : null;
  if (!Number.isInteger(n) || n <= 0 || !isNum(pr.taux) || !(pr.taux < 100)) return "";
  if (pr.base) return "";                                  // sprint 12.4: measured within one campaign, nothing said across two
  const [qui, fois] = n < DBL_SEUIL ? [`moins de ${DBL_SEUIL} candidats de votre bac`, "trois"]
    : n < 50 ? [`${DBL_SEUIL} à 49 candidats de votre bac`, "quatre"] : ["50 candidats de votre bac ou plus", "dix"];
  return `Là où Parcoursup publie le chiffre, une estimation comme celle-ci (${qui}) s'en écarte de plus de 13 points environ une fois sur ${fois}.`;
}
function estimLeadTile(r, pr, sv) {
  const ecart = estimEcart(pr);
  return `<div class="sum-part sum-profil sum-estlead"><span class="sum-label">Taux d'accès ${sv ? esc(sv.session) : `officiel ${esc(r.session)}`}</span><span class="sum-value">${pct(sv ? sv.taux : r.taux_acces_ens)}</span><span class="sum-note">${sv ? `officiel ${esc(r.session)} : ${nbspPct(pct(r.taux_acces_ens))} · ` : ""}tous candidats, phase principale${pr.bac_retour ? ` · ${esc(pr.bac_retour)}` : ` : aucun chiffre publié pour ${esc(pr.what)}`}${suivAttente(sv)}${suivPeu(sv)}</span>
    <details class="sum-est small"><summary>Estimation pour votre profil${pr.base ? `, d'après ${esc(pr.base.session)}` : ""}</summary><p>${pct1(pr.taux)} · ${PR_SOURCE[pr.source](pr)}.${pr.base && pr.base.ancien && sv ? ` Cette estimation ne se compare pas au taux de ${esc(sv.session)}.` : ""}${sv && sv.taux < ZONE_RULES.securite_access && pr.taux >= ZONE_RULES.securite_access ? "" : '<span id="est-zone" hidden> Votre zone se lit sur ce chiffre.</span>'}</p>${ecart ? `<p class="est-ecart">${ecart}</p>` : ""}</details></div>`;
}
function accesTile(r, d, prof, pr) {
  const c26 = d.campagne_suivante, sv = c26 && isNum(c26.taux) ? c26 : null;
  const off = sv ? `<button type="button" class="sum-part" data-goto="admission"><span class="sum-label">Taux d'accès ${esc(sv.session)}</span><span class="sum-value">${pct(sv.taux)}</span><span class="sum-note">tous candidats · officiel ${esc(r.session)} : ${nbspPct(pct(r.taux_acces_ens))}${suivAttente(sv)}${suivPeu(sv)}</span></button>`
    : `<button type="button" class="sum-part" data-goto="admission"><span class="sum-label">Taux d'accès ${r.session}</span><span class="sum-value">${pct(r.taux_acces_ens)}</span><span class="sum-note">officiel, tous candidats, phase principale</span></button>`;
  const reo = isReo(prof), duo = accesDuo(prof, pr);
  const avant = pr && pr.avant ? `<span class="sum-note">${nbspPct(pct1(pr.avant.taux))} en ${esc(pr.avant.session)}</span>` : "";
  const offLine = `${avant}<span class="sum-note sum-off">${sv ? `${nbspPct(tauxTousLigne(r.taux_acces_ens, r.session, sv))}${suivAttente(sv)}` : `Taux d'accès officiel ${esc(r.session)} : ${nbspPct(pct(r.taux_acces_ens))}, tous candidats`}</span>`;
  const ferme = reo && d.reorientation && d.reorientation.ferme ? reoFermeHtml(d.reorientation, true) : "";      // PR 17.4: the rule, its link, no figure
  const second = ferme ? `<div class="sum-part"><span class="sum-label">Hors terminale</span>${ferme}</div>`
    : reo ? `<button type="button" class="sum-part" data-goto="admission" data-goto-card="reo-card"><span class="sum-label">Propositions reçues hors terminale</span><span class="sum-value">${reoShare(d.reorientation)}</span><span class="sum-note">${reoShare(d.reorientation) === "—" ? reoWhy(d.reorientation, "") : `publié, effectifs des deux phases${sv && sv.absente ? ` de ${esc(r.session)}` : ""}${d.reorientation.acces_estime != null && !reoFar(d.reorientation) ? ` · accès estimé ${nbspPct(pct1(d.reorientation.acces_estime))}${d.reorientation.plafonne ? ", plafonné à 100 %" : ""}` : ""}, pas une zone : son calcul dans l'onglet « Y entrer »`}</span></button>`
    : estimLead(pr, duo) ? estimLeadTile(r, pr, sv)
    : profileRateTile(pr, duo && !(pr && pr.source === "officiel") ? offLine : "", duo);
  const why = ferme ? "" : reo ? "Hors terminale : la part des candidats qui ne sont pas en terminale et qui ont reçu une proposition, puis une estimation."
    : "Pour votre profil : le même taux, pour les candidats qui ont votre bac ou vos deux spécialités. Ce n'est pas une chance d'admission.";
  // owner, 2026-12-04 (phone-light version): on a phone the sentence is folded under a question, never removed
  // audit 8 (second pass, Léa): with an average the tile is « Admis sous votre moyenne », and so is its explanation
  const posTxt = duo && isNum(lectureOf(prof).g) ? POS_EXPLAIN_MOY : POS_EXPLAIN;
  const explain = `<p class="sum-explain">${ACCES_EXPLAIN}${sv ? SUIV_EXPLAIN(sv.session) : ""} ${why}${duo ? ` ${posTxt}` : ""}</p>`;
  // a phone says « pas vos chances d'admission » once, in the folded block's title right under the two figures (red team MB5:
  // the fiche's tabs within 2.2 screens once the zone chip joined this tile); a wide screen keeps the sentence and the open text
  const tuile = `<div class="sum-tile sum-acces${duo ? " sum-duo" : ""}">${duo ? `${second}${POS_HALF}${narrow() ? ZONE_MINI : `<p class="sum-nc">${CARTE_NOT_CHANCE}</p>`}` : reo ? `${second}${off}` : `${off}${second}`}${narrow() ? `<details class="sum-why"><summary class="small">Pas vos chances d’admission : que veulent dire ces deux chiffres ?</summary>${explain}</details>` : explain}</div>`;   // « pas des chances » closes the summary (its own last line)
  return ferme ? tuile.replace("que veulent dire ces deux chiffres", "que veut dire ce chiffre") : tuile;      // one figure is left
}
// « version observée » (owner, 2026-12-15, pre-registration v48; observee.py): the employment of past leavers, PUBLISHED or ESTIMATED,
// never a class, a score or a chance. A published figure is shown alone only when its group passed v48's stability test (licence,
// masters, schools); a BTS (not stable from one cumul to the next) shows its two latest published cumuls; an estimate is a range.
const OBS_SRC = { C: "d'après des formations semblables qui publient leurs chiffres",
  // audit 8 seventh pass (Karim): the tile sat below the Céreq table of the same tab with no word on v48's downward correction
  D: "d'après les enquêtes nationales du Céreq sur ce niveau de diplôme, corrigées vers le bas : là où des formations publient leurs chiffres, elles sont en dessous de ces enquêtes" };
const obsSrc = (e) => (e.niveau === "E" ? (e.voie ? "d'après les écoles où vont ses élèves et leurs chiffres publiés"
  : "d'après l'enquête nationale de ce diplôme") : OBS_SRC[e.niveau] || "d'après des chiffres publiés");
const obsLabel = (e) => (e.stable ? "Emploi stable" : "En emploi");
const obsRange = (a, b) => nbspPct(`${fmt(a)} à ${fmt(b)} %`);
function obsValue(e) {
  if (e.kind === "estime") return obsRange(e.bas, e.haut);
  return e.plage ? obsRange(e.plage[0], e.plage[1]) : nbspPct(`${fmt(e.valeur)} %`);
}
// when the figure is read: the horizon published, else the source's own (Céreq: 3 years; a prépa: after the school that follows)
function obsWhen(e) {
  if (e.h) return `${fmt(e.h)} mois après la sortie`;
  if (e.niveau === "D") return "3 ans après la sortie";
  return e.voie ? "après l'école ou le diplôme qui suit" : "après la formation";
}
function obsOrigin(e) {
  const deux = (t) => `${String(t).replace("-", " et ")} réunies`;
  if (e.kind === "estime") return `estimé ${obsSrc(e)}, confiance ${e.confiance || "réduite"}`;
  const promo = e.cumul ? (e.plage ? `selon les années de sortie${e.cumul_avant ? ` (${deux(e.cumul_avant)}, ou ${deux(e.cumul)})` : ""}` : `sorties de ${deux(e.cumul)}`) : e.plage ? "selon la promotion (les deux dernières)" : e.promo ? `promotion ${e.promo}` : "dernière promotion publiée";
  // audit 10, PR 12 (données F6): InserSup prints the share in salaried work, the stable share AMONG them and the self-employed; the share
  // of all the leavers in a stable job is worked out from them: said as computed, never « publié »
  return `${e.stable ? "calculé par SupCompass à partir des taux publiés par InserSup" : "publié"}, ${promo}${e.une_seule ? (e.provisoire ? ", une seule promotion : chiffre provisoire" : ", une seule promotion publiée") : ""}`;
}
// whose figure a published one is (Codex, PR #236): InserSup gives a licence for the whole university, a school's level for all its programmes
// owner, 2026-12-27: a licence's or a BUT's figure counts only those who stop studying (about one graduate in six, one in three): said on
// the tile and the card
const obsApres = (e) => (e.sortants === "but" ? "le BUT" : e.sortants === "bts" ? "le BTS" : "la licence");
// audit 14 (données, 4): the ministry pools two years for a BTS (« cumul 2023-2024 »): never « une seule promotion » (obsOrigin)
const OBS_ARRET = "seulement ceux qui arrêtent leurs études après la licence";
const OBS_PORTEE = {universite: `${OBS_ARRET}, toute l'université`, ecole: "toute l'école à ce niveau",
  licence_master: "sortants de licence et diplômés de master mêlés"};
function obsNote(e) {
  const who = OBS_PORTEE[e.portee] ? `${OBS_PORTEE[e.portee]}, ` : e.sortants ? `${OBS_ARRET.replace("la licence", obsApres(e))}, ` : "";
  return e.kind === "estime" ? `${esc(who)}${esc(obsOrigin(e))} ${estimTag("", false, true)}` : `${esc(who)}${esc(obsWhen(e))}, ${esc(obsOrigin(e).replace(/^(publié|calculé[^,]*), /, ""))}${e.stable ? ` ${estimTag("calculé à partir des taux publiés par InserSup", false, true)}` : ""}`;   // the card says « Publié » or « Calculé » (the phone's budget)
}
const bachelorTaux = (v) => nbspPct(`${fmt(v.taux, 2)} %`);
function bachelorTile(b) {
  const d = b.emploi_publie, e = b.emploi_observe;
  if (!d && !e) return "";
  const label = d ? "Emploi salarié en France" : obsLabel(e);
  const value = d ? bachelorTaux(d) : obsValue(e);
  const note = d ? `Sortants à bac + ${fmt(b.niveau)} de l'école, 30 mois après le diplôme`
    : `Sortants de l'école · bac + 3 ou bac + 4 · ${obsWhen(e)}`;
  return `<button type="button" class="sum-tile sum-obs" data-goto="emploi" data-goto-card="apres"><span class="sum-label">${esc(label)}</span><span class="sum-value">${value}</span><span class="sum-note">${esc(note)}</span></button>`;
}

function observeeTile(o) {
  if (!o || !o.emploi) return "";
  const e = o.emploi, m = e.master;
  const extra = m ? ` · ${m.plage ? obsRange(m.plage[0], m.plage[1]) : nbspPct(`${fmt(m.valeur)} %`)} avec un master` : "";
  return `<button type="button" class="sum-tile sum-obs" data-goto="emploi" data-goto-card="apres"><span class="sum-label">${obsLabel(e)}</span><span class="sum-value">${obsValue(e)}</span><span class="sum-note">${obsNote(e)}${extra}</span></button>`;
}
// who works abroad (review of PR 322): InserSup counts them among the leavers without a job in France; the Céreq survey counts their job.
// Level E with a track is a prépa, computed from InserSup's rates of the schools it leads to; without one, a BPJEPS (INJEP)
const obsAbroad = (e) => (e.stable && (e.niveau === "A" || e.niveau === "C" || (e.niveau === "E" && e.voie)) ? "Ceux qui travaillent à l'étranger comptent comme sans emploi en France : le chiffre baisse quand ils sont nombreux. "
  : e.niveau === "D" ? "Les enquêtes du Céreq comptent aussi l'emploi à l'étranger. C'est une des raisons de notre correction vers le bas. " : "");
// the card « Après la formation »: three lines (go to the end, find a job, the jobs aimed at in 2035) + what the figures are not
// audit 12: no employment range where nothing allows checking it (observee.sans_estimation); the reason is said instead
const OBS_SANS = { etudes: "Après cette formation, on continue presque toujours ses études. Un taux d'emploi à la sortie serait trompeur : SupCompass n'en affiche pas.",
  sante_social: "SupCompass n'affiche pas d'estimation d'emploi stable ici : aucune formation de ce type ne publie de chiffre qui permette de la vérifier." };
function apresCard(o, rb) {
  if (!o || !(o.emploi || OBS_SANS[o.sans])) return "";
  const e = o.emploi || {}, b = o.bout, m = e.master;
  const qui = e.portee === "universite" ? "des sortants de licence de cette université, toutes disciplines confondues,"
    : e.portee === "ecole" ? "des diplômés de cette école à ce niveau, toutes ses formations confondues,"
    : e.portee === "licence_master" ? "des anciens étudiants, sortis après la licence ou après un master de l'université,"
    : e.sortants ? `des étudiants sortis des études après ${obsApres(e)}`
    : "des anciens élèves sortis des études";
  const who = e.stable ? `${qui} ont un emploi stable (CDI, fonctionnaire ou indépendant)`
    : `${qui} ont un emploi salarié (le ministère ne publie pas s'il est stable)`;
  // printed right under its own figure: lower, « ce chiffre » read as the master's (review of 27 December 2026)
  const scope = e.portee === "licence_master" ? "Cette estimation mêle les sortants de licence et ceux qui ont obtenu ensuite un master de l'université."
    : e.sortants ? `Ce chiffre ne compte que ceux qui arrêtent leurs études après ${obsApres(e)}. Ceux qui continuent, en ${e.sortants === "bts" ? "licence" : "master"} par exemple, n'y sont pas.`
    : e.portee ? `${e.portee === "universite" ? "Ce chiffre ne compte que ceux qui arrêtent leurs études après la licence. Ceux qui continuent, en master par exemple, n'y sont pas. " : ""}Le ministère ne publie pas ce chiffre pour cette formation seule : il vaut pour ${e.portee === "universite" ? "toute l'université" : "toute l'école"}.` : "";
  const bout = b ? `<p><strong>${nbspPct(`${fmt(b.taux)} %`)}</strong> ${esc(b.texte)}.${b.petit ? " Petite promotion : chiffre fragile." : ""}</p>${b.source ? `<p class="muted small">Source : <a href="${esc(b.source.url)}" target="_blank" rel="noopener">${esc(b.source.nom)} ↗</a>.</p>` : ""}`
    : `<p class="muted small">Aucun chiffre public ne dit quelle part des inscrits va au bout de cette formation.</p>`;
  const lic = m ? `<p class="small">Si vous obtenez ensuite un master de cette université : <strong>${m.plage ? obsRange(m.plage[0], m.plage[1]) : nbspPct(`${fmt(m.valeur)} %`)}</strong> en emploi stable${m.n_masters ? ` (moyenne de ses ${fmt(m.n_masters)} masters de la discipline)` : ""} ${estimTag("calculé à partir des taux publiés par InserSup", false, true)}.</p>` : "";
  const orig = o.emploi ? obsOrigin(e) : "";
  const job = !o.emploi ? `<p class="small">${OBS_SANS[o.sans]}</p>` : `<p><strong>${obsValue(e)}</strong> ${who}, ${esc(obsWhen(e))}.</p>${scope ? `<p class="small">${esc(scope)}</p>` : ""}<p class="small muted">${esc(orig.charAt(0).toUpperCase() + orig.slice(1))}.${e.kind === "estime" ? ` ${estimTag("", false, false)}` : ""}</p>${lic}`;
  const rob = rb && rb.score ? `<p class="small"><button type="button" class="linkish" data-goto="emploi" data-goto-card="robustesse">Voir le repère Robustesse 2035 sur ses métiers →</button></p>`
    : `<p class="small muted">Pas d'estimation de robustesse 2035 pour les métiers de cette formation.</p>`;
  return `<div class="card" id="apres"><h2>Après la formation</h2>
    <h3 class="small">Aller au bout</h3>${bout}
    <h3 class="small">Trouver un emploi</h3>${job}
    <h3 class="small">Les métiers visés d'ici 2035</h3>${rob}
    ${!o.emploi && !b ? "" : `<p class="muted small">Ces chiffres décrivent d'anciens élèves, pas ce que la formation vous apportera à vous. ${obsAbroad(e)} Ce sont des promotions passées, pas une promesse d'emploi.</p>`}
    <p class="muted small">${o.emploi ? "Sources : InserSup (ministère de l'Enseignement supérieur), Inserjeunes (ministère de l'Éducation nationale), Céreq ; la méthode" : "La méthode"} est sur la page <a href="/robustesse">Comment on calcule la robustesse 2035</a>.</p></div>`;
}
// sprint 12.4: the 2026 rate over an official one of before 2025: not calculated alike, so never compared (twin: seo.autre_calcul_html)
function deuxCalculs(r, d) {
  const sv = d.campagne_suivante;
  if (!sv || !isNum(sv.taux) || !isNum(r.taux_acces_ens)) return "";
  const ans = Array.from({ length: Math.max(0, sv.session - r.session + 1) }, (_, i) => r.session + i);
  return ruptureNote(ans, RUPT_TAUX, `ne comparez pas le taux de ${sv.session} à celui de ${r.session}`);
}
function summaryBand(r, d) {
  const prof = store.get("profile", null);
  const pr = profileRate(d, bacProfile());
  const jobs = d.metiers && d.metiers.status === "ok" ? d.metiers.metiers.length : null;
  const { absente } = d.campagne_suivante || {};      // sprint 12.4: no zone can come, said at once (fillZoneTile leaves it)
  const tile = (tab, label, value, note, extra = "") => `<button type="button" class="sum-tile" data-goto="${tab}"${extra}>
      <span class="sum-label">${label}</span><span class="sum-value">${value}</span><span class="sum-note">${note}</span></button>`;
  const admisT = tile("admission", `Admis ${r.session}`, fmt(r.acc_tot), r.capa_fin != null ? `pour ${fmt(r.capa_fin)} places${d.tension ? ` · ${fmt(d.tension.par_place)} ${Math.round(d.tension.par_place) > 1 ? "vœux" : "vœu"} par place${d.tension.concours ? " dans tout le concours" : ""}${d.tension.libelle ? ` <span class="badge tension">${esc(d.tension.libelle)}</span>` : ""}` : ""}` : "places non publiées");
  // « version observée » (owner 2026-12-15): « Emploi stable » takes the « Métiers visés » tile's place (the jobs stay first in
  // « Emploi et métiers » and in « Après la formation »); on a phone the zone sits beside the jobs and the places beside the
  // employment, so the tabs stay within 2.2 screens (MB5)
  const obsT = d.bachelor ? bachelorTile(d.bachelor) : observeeTile(d.observee);
  return `<section class="card summary" aria-label="L'essentiel en 30 secondes"><h2>L'essentiel</h2>
    <div class="sum-grid">
      ${accesTile(r, d, prof, pr)}
      ${!isReo(prof) && prof ? tile("admission", "Votre zone", absente ? "—" : '<span class="muted">…</span>', absente ? `pas de zone : formation absente des chiffres ${esc(absente)} du ministère` : "selon votre profil, d'après les admis passés", ` id="sum-zone" data-goto-card="zone-why"${ficheLic(d, prof)}` + (absente ? ' data-sans-zone="1"' : "")) : ""}
      ${obsT ? "" : admisT}
      ${""/* owner, 2026-12-18 (« Lancer le lot N ainsi que tes recommandations sauf le 9 »): Robustesse 2035 leaves L'essentiel; its card stays in « Emploi et métiers » */}
      ${obsT ? `${admisT}${obsT}` : tile("emploi", "Métiers visés", jobs != null ? fmt(jobs) : "—", jobs != null ? "d'après la fiche Onisep du diplôme" : "pas de fiche Onisep pour ce diplôme")}
    </div>${deuxCalculs(r, d)}
    ${prof && !isReo(prof) ? zoneLegend() : ""}
    ${admisBar(d.admis)}
    <p class="muted small">Des résultats des campagnes passées, pas des chances d'admission.</p></section>`;
}
// sprint V2: how many vœux the formation received for each place, placed among its type (tension.py): demand, never a chance
function tensionCard(t, session) {
  if (!t) return "";
  return `<div class="card"><h2>Combien de candidats pour une place ?</h2>
    <p><strong>${fmt(t.voeux)} vœux</strong> en phase principale ${esc(session)} pour <strong>${t.concours ? `les ${fmt(t.places)} places de tout le concours commun` : `${fmt(t.places)} places`}</strong>${t.concours ? ` (${fmt(t.concours)} formations)` : ""} : ${fmt(t.par_place)} ${Math.round(t.par_place) > 1 ? "vœux" : "vœu"} par place ${estimTag("vœux ÷ places, deux chiffres publiés")}${t.libelle ? ` <span class="badge tension">${esc(t.libelle)}</span>` : ""}</p>
    ${t.explication ? `<p class="small">${esc(t.explication)} Comparaison avec les ${fmt(t.n_type)} formations du même type de la campagne.</p>` : `<p class="small muted">Comparée aux ${fmt(t.n_type)} formations du même type de la campagne, la demande n'est pas parmi les plus fortes.</p>`}
    <p class="small muted">${esc(t.prudence)}</p></div>`;
}
// owner, 2026-12-13 (option A): L'essentiel's second bubble, the admits at or below the student's level, read from the SAME row as the
// zone (Plan B's target and its lec) with the search card's functions (cartePosition, mentionShareTxt): one figure on every page
const PANNE_TXT = "indisponible pour le moment";                          // the server did not answer: never told as « non publié »
function fillPosHalf(target, panne) {
  const el = document.getElementById("sum-pos");
  if (!el) return;
  const p = bacProfile(), v = p ? vxProfile(p) : null, { band, g } = p ? lectureOf(p) : { band: null, g: null };
  const pos = target && v ? cartePosition(target.lec, target.taux_acces_ens, band, g) : null;
  el.querySelector(".sum-label").textContent = g !== null && g !== undefined ? "Admis sous votre moyenne" : "Admis avec votre mention ou moins";
  el.querySelector(".sum-value").innerHTML = pos ? nbspPct(pos.moyenne ? posMainTxt(pos) : mentionShareTxt(pos.lo, pos.hi)) : "—";
  el.querySelector(".sum-note").innerHTML = panne ? PANNE_TXT : !pos ? "non publié pour votre profil"
    : `${pos.moyenne ? `${nbspPct(esc(posWhoTxt(pos, v.serie)))} ${estimTag("", false, true)}${posFragile(pos)}` : esc(mentionWho(pos.serie, v.serie))}${target.zone === "ambitieux" ? ` · ${POS_AMB}` : ""}`;
}
// audit 8 (Yanis, Inès): the tile names the RATE the zone was read on, which may differ from « Pour votre profil » beside it
const zoneTauxTxt = (t) => ficheTxt(t.taux_zone_source).replace(/<[^>]*>/g, "").replace(/\s/g, "\u00a0");
function ficheLic(d, prof) {
  const s = prof && prof.serie, r = ["bt", "bp"].includes(s) && ((d.master || {}).chaine || []).find((x) => x.dim === "bac" && x.code === s && isNum(x.licence34));
  return r ? ` data-lic="${esc(`${r.licence34}|${r.cohort}|${s}`)}"` : "";
}
function fillZoneTile(target, panne) {
  if (!document.getElementById("sum-zone")) fillPosHalf(target, panne);
  const el = document.getElementById("sum-zone");
  if (!el) return;
  if (el.dataset && el.dataset.sansZone) { fillPosHalf(target, false); return; }
  const z = target && ZONES[target.zone];
  // PR T4: the zone of zoneBadgeOf (a sécurité on fewer than 10 admits of the student's bac is never drawn « large »), its badge said
  const small = !!(z && target.small_cohort && READ_ZONES.includes(target.zone)), weak = !!(target && target.uncertain) || (small && target.zone === "securite");
  // audit 7 round 5 (Yanis): the tile drew an uncertain sécurité as a plain « de sécurité » while the search card and Mes vœux said
  // « Sécurité incertaine » (zoneBadgeOf): the pill now takes the same weak reading, one zone, one answer on every page
  const fiab = fiabiliteOf(target);
  el.querySelector(".sum-value").innerHTML = z ? zonePillHtml(target.zone, weak, target.large && !weak, fiab) : "—";
  const mini = document.getElementById("sum-zone-mini");
  if (mini && z) { mini.querySelector(".szm-v").innerHTML = zonePillHtml(target.zone, weak, target.large && !weak, fiab); mini.hidden = false; }
  fillPosHalf(target, panne);
  const lue = document.getElementById("est-zone");      // audit 14: no zone, or one read elsewhere: never « votre zone se lit sur ce chiffre »
  if (lue) lue.hidden = !(target && zoneEstimee(target, target.zone));
  if (panne) { el.querySelector(".sum-note").textContent = PANNE_TXT; return; }
  // the server is back (Codex, PR 318): the failure's sentence goes, even when the answer has no note of its own
  el.querySelector(".sum-note").textContent = "selon votre profil, d'après les admis passés";
  if (target && target.zone === "securite" && target.lec && target.lec.spe && !document.getElementById("sum-spe-ax")) {
    const p0 = bacProfile(), ax = speAxisTxt(target, target.zone, !!p0 && isNum(lectureOf(p0).g), true), axAt = mini && !mini.hidden ? mini : document.getElementById("sum-pos");
    if (ax && axAt) axAt.insertAdjacentHTML("afterend", `<p class="small zaxis zaxis-spe" id="sum-spe-ax">${esc(ax)}</p>`);
  }
  if (target && !document.getElementById("sum-tenue")) {
    const at = document.getElementById("sum-spe-ax") || (mini && !mini.hidden ? mini : document.getElementById("sum-pos"));
    if (at) at.insertAdjacentHTML("afterend", tenueHtml(target, "sum-tenue"));
  }
  // audit 11, PR 6: under a sécurité in licence, a bac techno or pro reads the ministry's national success, once
  if (target && target.zone === "ouvert" && !document.getElementById("sum-ouvert")) {      // owner, 2026-12-26: the success has its own line
    const at = mini && !mini.hidden ? mini : document.getElementById("sum-pos");
    if (at) at.insertAdjacentHTML("afterend", `<p class="small" id="sum-ouvert">${esc(OUVERT_REUSSITE)}</p>`);
  }
  if (ouvertSiSecteur(target) && !(store.get("profile", null) || {}).academie && !document.getElementById("sum-acad")) {
    const at = mini && !mini.hidden ? mini : document.getElementById("sum-pos");
    if (at) at.insertAdjacentHTML("afterend", '<p class="small" id="sum-acad">Pour cette licence, la zone dépend aussi de votre académie. <a href="#/profil">Indiquez-la dans « Mon profil »</a>.</p>');
  }
  if (target && (target.zone === "securite" || target.zone === "ouvert") && el.dataset.lic && !document.querySelector("#sum-lic")) {
    const [taux, cohorte, sr] = el.dataset.lic.split("|"), at = mini && !mini.hidden ? mini : document.getElementById("sum-pos");
    if (at) at.insertAdjacentHTML("afterend", `<p class="small" id="sum-lic">${licencePhrase({ taux: Number(taux), cohorte }, sr)}.</p>`);
  }
  if (target && target.hors_carte) { el.querySelector(".sum-note").textContent = `pas de zone : absente de la carte Parcoursup ${target.hors_carte}`; return; }
  if (small) el.querySelector(".sum-note").textContent = `${smallCohortTxt(target)} : lecture moins solide${target.uncertain ? ", incertaine" : ""}`;
    // audit 7 (Yanis): « moins de 10 admis » beside « N classés assez haut »: the tile's help says that classed is not admitted (a
    // title, not a line: the phone's tabs stay within 2.2 screens, MB5)
  if (small) el.title = SMALL_COHORT_HELP;
  else if (target && (target.uncertain || presSeuil(target) || sautDe(target)) && fiab) el.querySelector(".sum-note").textContent = `fiabilité ${fiab} : la raison est dans « Pourquoi cette zone ? »`;
  else if (target && target.uncertain) el.querySelector(".sum-note").textContent = "pas de zone lue : la raison est dans « Pourquoi cette zone ? »";
  else if (target && zonePublie(target.taux_zone_source)) el.querySelector(".sum-note").textContent = target.taux_zone_source.source === "fiche"
    ? `lue sur ${zoneTauxTxt(target)} : ${isNum(target.taux_zone_source.propositions) ? `${zonePublieTxt(target.taux_zone_source, target.serie)}` : "le taux de votre bac publié sur la fiche Parcoursup"}`
    : target.taux_zone_source.source === "tous" ? `lue sur ${zoneTauxTxt(target)} : ${zonePublieTxt(target.taux_zone_source, target.serie)}, pas sur le chiffre de ${target.taux_zone_source.avant.session} (${avantTxt(target.taux_zone_source)})`
    : target.taux_zone_source.source === "voie" ? `lue sur ${zoneTauxTxt(target)} : le chiffre de votre ${target.serie === "bp" ? "spécialité" : "série"} dans le rapport public`
    : `lue sur ${zoneTauxTxt(target)} : le total de votre bac dans le rapport public`;
  else if (target && target.taux_zone_source) el.querySelector(".sum-note").textContent = target.taux_zone_source.source === "autres"
    ? `lue sur ${zoneTauxTxt(target)} : la ligne « Autres paires de spécialités » du rapport` : `lue sur ${zoneTauxTxt(target)} : le taux de vos deux spécialités (rapport public)`;
  if (target && target.hors_secteur && target.plafond && z) { const n0 = el.querySelector(".sum-note"); n0.textContent = `${small ? `${n0.textContent} · ` : ""}${plafondTxt(target.plafond)} Votre académie n'est pas celle de la formation.`; }
}
// January 2027, sprint 9 (a shorter formation page): « Y entrer » opens on what decides (open days, cost, what is expected of the file),
// from what the page already holds; the four links L'essentiel carried stand here now, once. Every other card is folded, one tap away
function enBrefCard(r, d, ans) {
  const v = d.vie, fr = v && v.frais, j = d.jpo;
  const dates = !j ? "" : `${jpoLine(d.jpo)}` || `<p class="small sum-jpo"><button type="button" class="linkish" data-goto="admission" data-goto-card="jpo">Portes ouvertes : ${j.site_lu ? "aucune date n'est publiée pour l'instant" : "aucune date trouvée chez l'Onisep"} →</button></p>`;
  const frais = !fr ? (d.apprenti && d.apprenti.sies_apprentissage ? "" : "<p>Frais de la formation : non connus ici, à demander à l'établissement.</p>") : `<p>Frais de la formation : <strong>${fraisALire(fr) ? "à lire sur la fiche" : coutFraisValue(fr)}</strong> <span class="muted small">(${coutFraisNote(fr, true)})</span></p>`;
  const cout = !v ? "" : `${frais}<p>${ans.brefCout}</p>
    ${d.vie && d.vie.lat != null && villeDepart() ? `<p class="small sum-dist"><button type="button" class="linkish" data-goto="cout">À ${fmt(Math.round(haversineKm(villeDepart().lat, villeDepart().lon, d.vie.lat, d.vie.lon)))} km de ${esc(villeLabel(villeDepart()))} à vol d'oiseau : loyer et transports →</button></p>` : ""}
    <p class="small"><button type="button" class="linkish" data-goto="cout">Le détail du coût, du loyer et des aides →</button></p>`;
  const t = d.aides && d.aides.ifsi_test, test = ifsiRegles(t).length && /auto-positionnement/i.test(t.texte) && /obligatoire/i.test(t.texte);   // named only when the official sentence stands on the page
  const dossier = `${ans.brefDossier ? `<p>${ans.brefDossier}</p>` : ""}
    ${d.jury_tab ? `<p class="small sum-jury"><button type="button" class="linkish" data-goto="jury">${d.jury_tab.kind === "both" ? `Comment votre dossier est examiné : la fiche Parcoursup${d.jury_tab.session ? ` ${esc(d.jury_tab.session)}` : ""} et le rapport du jury ${esc(d.jury_tab.rapport)}` : d.jury_tab.kind === "own" ? `Ce que regarde le jury : son rapport public ${esc(d.jury_tab.session)}` : d.jury_tab.kind === "grille" ? `Comment votre dossier sera examiné : la grille de la fiche Parcoursup${d.jury_tab.session ? ` ${esc(d.jury_tab.session)}` : ""}` : d.jury_tab.kind === "criteres" ? `Comment les dossiers ont été classés en ${esc(d.jury_tab.session)} : les critères publiés par la formation` : "Ce que regardent les jurys de formations semblables (pas de rapport pour celle-ci)"} →</button></p>` : ""}
    ${test ? '<p class="small"><button type="button" class="linkish" data-goto="admission" data-goto-card="ifsi-test">Pour confirmer un vœu en IFSI, un test d\'auto-positionnement est obligatoire : la règle de Parcoursup →</button></p>' : ""}`;
  const bloc = (t, html) => `<div class="eb-bloc"><h3>${t}</h3>${html}</div>`;
  const blocs = [["Portes ouvertes", dates], ["Coût", `${cout}
    ${d.apprenti && d.apprenti.propose ? `<p class="small sum-app"><button type="button" class="linkish" data-goto="cout" data-goto-card="app-card">${d.apprenti.sies_apprentissage ? "Cette formation se fait en apprentissage" : "Cette formation se fait aussi en apprentissage"} : formation gratuite et salaire →</button></p>` : ""}`], ["Dossier", dossier]].filter(([, x]) => x.trim());
  // the title names the blocks the card holds, no other
  return blocs.length ? `<div class="card" id="en-bref"><h2>${blocs.map(([t], i) => (i ? t.toLowerCase() : t)).join(", ")}</h2>${insec(blocs.map(([t, x]) => bloc(t, x)).join("")).replace(/« /g, "«\u00a0").replace(/ (?=[»→])/g, "\u00a0")}</div>` : "";
}
// a card folded under its own question: what it holds is said in the summary, nothing is dropped; paper opens it (below)
const pli = (html, titre, note = "", id = "", ligne = "") => (html && html.trim() ? `<details class="more-card pli"${id ? ` id="${id}"` : ""}><summary><strong>${titre}</strong>${note ? ` <span class="muted small">${note}</span>` : ""}${ligne ? `<span class="pli-ligne">${ligne}</span>` : ""}</summary>${html}</details>` : "");
// without a profile the all-candidates rate of L'essentiel alone would mislead a bac techno or pro (9200: 10,6 %, but 1 % and 2 %): the rates
// published for each bac stand in the fold's title, by source and year, the figures of « Selon votre bac » (bacsRecents); an estimate is never one
function tauxBacsLigne(d) {
  const neuf = d.fiche_suivante;
  if (!d.bacs && !(neuf && neuf.absente)) return "";       // sprint 12.4: the page of a formation back after a year has its 2026 fiche only
  const acc = bacsRecents(d), par = new Map(), sans = [];
  for (const s of ["bg", "bt", "bp"]) {
    // the newest fiche quotes its three bacs whole, a thin one too (said): never « non publié » over a rate the page prints below
    const f = neuf && neuf.bacs && neuf.bacs[s], n0 = f && Number(f.candidats) > 0 && (isNum(f.taux) || isNum(f.propositions));
    const x = n0 ? { source: "fiche", session: neuf.annee, n: f.candidats, taux: f.taux, zero: f.propositions === 0, ...(f.propositions === 1 ? { propositions: 1 } : {}) } : acc[s] || {}, nom = VOIES[s].label.toLowerCase(), src = { fiche: "Fiche Parcoursup", rapport: "Rapport du jury", publie: "Chiffres du ministère" }[x.source];
    if (!src || x.masque || (!isNum(x.taux) && !x.zero && !isNum(x.propositions))) { sans.push(nom); continue; }
    const v = x.zero ? "aucune proposition" : ficheTxt(x), k = `${src} ${esc(x.session || d.record.session)}`;
    par.set(k, [...(par.get(k) || []), `${nom.replace(" ", "\u00a0")} <strong>${v}</strong>${x.fragile || (isNum(x.n) && x.n < DBL_SEUIL) ? " (peu de candidats)" : x.zero || x.taux === 0 ? " (rare)" : ""}`]);
  }
  return par.size ? insec(`${[...par].map(([k, l]) => `${k} : ${l.join(", ")}`).join(" ; ")}${sans.length ? ` ; ${sans.join(" et ")} : non publié` : ""}.`)
    : ["bg", "bt", "bp"].some((s) => acc[s] && acc[s].source === "estimation" && isNum(acc[s].taux)) ? "Par bac : pas de taux publié, nos estimations sont à l'intérieur." : "";
}
if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("beforeprint", () => document.querySelectorAll("details.pli:not([open]), details.pb-more:not([open]), details.vx-pourquoi:not([open])").forEach((x) => { x.dataset.papier = "1"; x.open = true; }));
  window.addEventListener("afterprint", () => document.querySelectorAll("details[data-papier]").forEach((x) => { delete x.dataset.papier; x.open = false; }));
}
// tabbed: one tab per non-empty group; the first is open; a tile with data-goto opens its tab
// sprint A4 (owner, 2026-12-06): a tab may carry its ANSWER (4th item): one short paragraph that answers the tab's question, written
// first in its panel, before the cards; a tab with no content of its own stays out (the answer alone never makes a tab)
function tabbed(id, groups) {
  const kept = groups.filter(([, , html]) => html.replace(/<div id="planb"><\/div>/, "x").trim());
  return `<div class="tabs" role="tablist" aria-label="Sections" data-tabs="${id}">${kept.map(([k, label], n) =>
      `<button type="button" role="tab" id="tab-${id}-${k}" aria-controls="panel-${id}-${k}" aria-selected="${n === 0}" tabindex="${n ? -1 : 0}" data-tab-key="${k}">${label}</button>`).join("")}</div>
    ${kept.map(([k, , html, answer], n) => `<div class="tabpanel" role="tabpanel" id="panel-${id}-${k}" aria-labelledby="tab-${id}-${k}"${n ? " hidden" : ""}>${answer ? `<p class="tab-answer">${answer}</p>` : ""}${html}</div>`).join("")}`;
}
// sprint A4: the answer of each tab of the formation page, from what the page already holds (never a new figure, never a chance)
// audit 8 eighth pass (mesures M3, M. Dubois, Léa): the short source of the profile's figure, named after where it really comes from
// (the fiche Parcoursup of its year, the jury's report of its campaign), never « rapport du jury » for a fiche's figure
function prSrcShort(pr) {
  if (pr.kind !== "publie") return estimTag("", false, true);
  if (pr.source === "fiche") return `publié, fiche Parcoursup${pr.annee ? ` ${esc(pr.annee)}` : ""}`;
  return `publié, rapport du jury${pr.session ? ` ${esc(pr.session)}` : ""}${pr.recoupe === false ? `, pas encore recoupé avec les chiffres de ${esc(pr.session)}` : ""}`;
}
function ficheAnswers(r, d) {
  const prof = store.get("profile", null), reo = isReo(prof), pr = reo ? null : profileRate(d, bacProfile());
  const off = `taux d'accès officiel ${esc(r.session)} : <strong>${pct(r.taux_acces_ens)}</strong> des candidats de la phase principale classés assez haut pour recevoir une proposition`;
  const places = isNum(r.acc_tot) ? ` ${fmt(r.acc_tot)} admis${isNum(r.capa_fin) ? ` pour ${fmt(r.capa_fin)} places` : ""}.` : "";
  const A = {};
  if (reo && d.reorientation && d.reorientation.ferme) {
    A.admission = `<strong>${esc(d.reorientation.ferme.regle)}</strong> Pour tous les candidats, ${off}.${places}`;
  } else if (reo && d.reorientation && reoShare(d.reorientation) !== "—") {
    // audit 8 fourth pass: the published share leads here too (D4), the estimate only when it is not far above it (reoFar)
    const b = d.reorientation;
    A.admission = `Hors terminale, propositions reçues : <strong>${reoShare(b)}</strong> des candidats (publié)${isNum(b.acces_estime) && !reoFar(b) ? ` ; accès estimé ${pct1(b.acces_estime)} ${estimTag("", false, true)}` : ""} ; ${off}.${places}`;
  } else if (reo && d.reorientation && isNum(d.reorientation.acces_estime)) {
    A.admission = `Hors terminale, accès estimé : <strong>${pct1(d.reorientation.acces_estime)}</strong> ${estimTag("", false, true)} ; ${off}.${places}`;
  } else if (pr && isNum(pr.taux) && !(pr.source === "voie" && pr.zero)) {
    // elite red team: the tile's caveats come with the figure (few candidates, a report not yet cross-checked)
    const src = `${prSrcShort(pr)}${pr.fragile ? ", peu de candidats" : ""}`;
    // audit 8 eighth pass (mesures M3): the official rate, when it is the profile's figure, is named as such, never « Pour votre profil »
    A.admission = pr.source === "officiel"
      ? pr.suiv ? `Pas de chiffre publié pour votre profil. Taux d'accès ${esc(pr.session)}, tous candidats : <strong>${pr.taux === 0 ? "aucune proposition" : pct1(pr.taux)}</strong>${isNum(pr.peu) ? ` (${fmt(pr.peu)} candidat${pr.peu > 1 ? "s" : ""} seulement : chiffre fragile)` : ""}${pr.officiel ? ` ; ${off}` : ""}.${pr.haut ? " Votre zone se lit sur le taux officiel, plus bas." : ""}${places}`
        : `Pas de chiffre publié pour votre profil : ${off}.${places}`
      : isNum(pr.propositions) ? `Pour votre profil (${esc(pr.what)}) : <strong>${ficheTxt(pr)}</strong> pour ${fmt(pr.candidats)} candidats, ${src}. Pour tous les candidats, ${off}.${places}`
      : pr.taux === 0 ? `Pour votre profil (${esc(pr.what)}) : <strong>aucune proposition</strong>, ${src}. Pour tous les candidats, ${off}.${places}`
      : `Pour votre profil (${esc(pr.what)}) : <strong>${pct1(pr.taux)}</strong> classés assez haut pour recevoir une proposition, ${src}. Pour tous les candidats, ${off}.${places}`;
  } else {
    A.admission = `${off.charAt(0).toUpperCase()}${off.slice(1)}.${places}`;
  }
  A.admission += " Des résultats passés, pas vos chances d'admission.";
  // audit 8 fourth pass (Karim): outside terminale, an IFSI page's route for working people is named in L'essentiel and leads
  // to its card (the official sentences, ifsiFpcCard); no condition of ours is written here
  // audit 8 eighth pass (Karim, no profile yet): an adult arriving from a search engine sees the route too, before any profile
  if ((reo || !store.get("profile", null)) && ifsiFpcCard(d.aides)) A.admission += ` <button type="button" class="linkish" data-goto="admission" data-goto-card="ifsi-fpc">Vous travaillez déjà ? Une voie d'entrée hors Parcoursup existe : voir la page officielle citée</button>`;
  // sprint 9: « Portes ouvertes, coût, dossier » says the same in its own short words: a sentence written for another tab points at
  // nothing there (« ci-dessous », « plus loin »). No fact to say = no sentence: the link under it names what the tab holds
  A.brefDossier = "";
  const champs = d.grille && d.grille.grille ? (d.grille.champs || []).filter((c) => isNum(c.poids)) : [];
  if (champs.length) {
    const top = Math.max(...champs.map((c) => c.poids)), first = champs.filter((c) => c.poids === top);
    A.jury = `Sur la fiche Parcoursup${d.grille.session ? ` ${esc(d.grille.session)}` : ""}, ce qui pèse le plus dans le dossier : ${first.map((c) => `« <strong>${esc(c.champ)}</strong> »`).map((x, i, l) => `${!i ? "" : i === l.length - 1 ? " et " : ", "}${x}`).join("")} (${fmt(top)} %${first.length > 1 ? " chacun" : ""}). La fiche fait foi.`;
    A.brefDossier = first.length < 4 ? A.jury
      : `Sur la fiche Parcoursup${d.grille.session ? ` ${esc(d.grille.session)}` : ""}, ${["quatre", "cinq", "six", "sept"][first.length - 4] || fmt(first.length)} critères ${first.length === d.grille.champs.length ? "comptent à parts égales" : "pèsent le plus"} (${fmt(top)} % chacun). La fiche fait foi.`;
  } else if (d.jury_tab && (d.jury_tab.kind === "own" || d.jury_tab.kind === "both")) {
    A.jury = `Le rapport du jury ${esc(d.jury_tab.rapport || d.jury_tab.session)} dit ce que la commission a regardé : ses critères et ses conseils sont ci-dessous.`;
  } else if (d.jury_tab && d.jury_tab.kind === "criteres") {
    A.jury = `La formation a publié comment sa commission a classé les dossiers en ${esc(d.jury_tab.session)} : les éléments regardés et leurs coefficients sont ci-dessous, pour votre bac.`;
  } else if (d.jury_tab && d.jury_tab.kind === "semblables") {
    A.jury = "Pas de rapport du jury vérifié et lisible pour cette formation : voici ce que regardent les jurys de formations semblables.";
  } else if (d.jury_tab) {
    A.jury = "La fiche Parcoursup de la formation dit comment les dossiers sont examinés : elle est reprise ci-dessous et fait foi.";
  }
  const v = d.vie, m = v && v.mensuel, an = v && v.annuel;
  A.cout = m ? `Sur place, comptez environ <strong>${eurosRange(m.min, m.max)}</strong> par mois ${estimTag("", false, true)}${an ? `, soit ${eurosRange(an.min, an.max)} sur ${esc(v.mois)} mois avec les frais${hasFc(v.frais) ? (reo ? FC_TOTAL_REO : FC_TOTAL) : ""}` : ""}. Seul le loyer est propre à la commune.`
    : "Pas de loyer publié pour cette commune : le détail ci-dessous dit ce qui est connu (frais, logement Crous, aides).";
  A.brefCout = `${m ? `Pour vivre sur place, comptez environ <strong>${eurosRange(m.min, m.max)}</strong> par mois ${estimTag("", false, true)}${an ? `, soit ${eurosRange(an.min, an.max)} sur ${esc(v.mois)} mois avec les frais${hasFc(v.frais) ? " de la formation initiale" : ""}` : ""}. Seul le loyer est propre à la commune.`
    : "Pas de loyer publié pour cette commune."}${reo && v && hasFc(v.frais) ? " Vous reprenez vos études : le tarif de formation continue peut être celui qui vous concerne. La formation vous dira lequel s'applique." : ""}`;
  const P = d.success && d.success.kinds && d.success.kinds.passage;
  A.reussite = P && isNum(P.taux) ? `${esc(d.success.etab_label)}, ${esc(d.success.discipline_label)} : <strong>${pc1d(P.taux)} %</strong> des nouveaux bacheliers entrés en L1 en ${esc(P.cohort)} sont passés en L2 en un an (toute la discipline de l'université, pas seulement cette licence).`
    : "Ce qui est publié sur la suite des études : reconnaissance du diplôme, accompagnement et poursuites, ci-dessous.";
  const jobs = d.metiers && d.metiers.status === "ok" ? d.metiers.metiers : null;
  A.emploi = jobs && jobs.length ? `<strong>${fmt(jobs.length)} métier${jobs.length > 1 ? "s" : ""}</strong> visé${jobs.length > 1 ? "s" : ""} d'après la fiche Onisep du diplôme, par exemple ${jobs.slice(0, 3).map((j) => esc(String(j.nom || "").trim())).join(", ")}. Une liste nationale, pas une promesse d'emploi.`
    : "Pas de liste de métiers de l'Onisep reliée à ce diplôme sur SupCompass : ci-dessous ce qui est publié sur l'emploi des diplômés.";
  const h = d.history || [];
  const ys = h.map((x) => x.session).filter(isNum).sort((a, b) => a - b);
  A.historique = ys.length ? `${fmt(ys.length)} campagne${ys.length > 1 ? "s" : ""} publiée${ys.length > 1 ? "s" : ""} pour cette formation (${esc(ys[0])}${ys.length > 1 ? `–${esc(ys[ys.length - 1])}` : ""}) : ${ys.length > 1 ? "le tableau donne pour chacune le taux d'accès et les admis" : "le tableau donne son taux d'accès et ses admis"}.` : "";
  return A;
}
function bindTabs(id) {
  const bar = document.querySelector(`[data-tabs="${id}"]`);
  if (!bar) return;
  // `rendu`: the tab this history entry had, opened again by back, forward or a page redrawn: no scroll (the router restores it), nothing counted
  const open = (k, rendu) => {
    let shown = null;
    bar.querySelectorAll("[role=tab]").forEach((b) => {
      const on = b.dataset.tabKey === k;
      b.setAttribute("aria-selected", String(on));
      b.tabIndex = on ? 0 : -1;                              // one Tab stop for the bar; the arrows, Home and End move inside it
      const panel = document.getElementById(b.getAttribute("aria-controls"));
      if (panel) panel.hidden = !on;
      if (panel && on) shown = panel;
    });
    if (rendu) return;
    // in the entry's state, never in the address: a link to the page still opens its first tab
    try { history.replaceState({ ...(history.state || {}), onglet: k }, ""); } catch (e) { /* ignore */ }
    // sprint Q5: the tab bar is sticky; a tab chosen down a long panel shows the new panel from its start, under the bar
    if (shown && bar.getBoundingClientRect().top <= 1) window.scrollBy(0, shown.getBoundingClientRect().top - bar.offsetHeight);
    if (id === "fiche") track("action", { a: "onglet", tab: k });   // sprint 18: which tab of a formation page, never which formation
  };
  bar.querySelectorAll("[role=tab]").forEach((b) => { b.onclick = () => open(b.dataset.tabKey); });
  bar.onkeydown = (e) => {
    if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(e.key)) return;
    e.preventDefault();
    const tabs = [...bar.querySelectorAll("[role=tab]")], i = tabs.findIndex((b) => b.getAttribute("aria-selected") === "true");
    const next = e.key === "Home" ? tabs[0] : e.key === "End" ? tabs[tabs.length - 1] : tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    open(next.dataset.tabKey); next.focus();
  };
  const garde = history.state && history.state.onglet;
  if ([...bar.querySelectorAll("[role=tab]")].some((b) => b.dataset.tabKey === garde)) open(garde, true);
  document.querySelectorAll("[data-goto]").forEach((t) => {
    t.onclick = () => {
      if (!bar.querySelector(`[data-tab-key="${t.dataset.goto}"]`)) return;
      open(t.dataset.goto);
      // audit PR 5: a link about one card lands ON that card (the apprenticeship card was 5.8 phone screens below its link),
      // under the sticky tab bar; else the tab's start
      const card = t.dataset.gotoCard && document.getElementById(t.dataset.gotoCard);
      for (let x = card && card.parentElement.closest("details"); x; x = x.parentElement.closest("details")) x.open = true;   // sprint 9: a card inside a fold
      if (card && card.tagName === "DETAILS") card.open = true;          // a folded explanation (« Pourquoi cette zone ? ») opens
      if (card && !card.closest("[hidden]")) window.scrollBy(0, card.getBoundingClientRect().top - bar.offsetHeight - 8);
      else bar.scrollIntoView({ block: "start" });
      // step 10 (audit 9, 3): the focus goes where the page went, else the next Tab scrolls back up to the tile
      const vise = (card && !card.closest("[hidden]") && (card.querySelector("summary, h2, h3") || card)) || bar.querySelector('[aria-selected="true"]');
      if (vise) { if (!/^(BUTTON|SUMMARY)$/.test(vise.tagName) && !vise.hasAttribute("tabindex")) vise.setAttribute("tabindex", "-1"); vise.focus({ preventScroll: true }); }
    };
  });
}

// sprint V1 « Étudier là-bas » (owner, 2026-11-15): the State label the LIVE Parcoursup fiche prints, as ONE badge
// (reconnaissance.py: the label verbatim beside it, the fiche fait foi), and what a year there costs (vie.py): the local rent
// of a 20 m² studio (Carte des loyers 2025) and the Crous residences, the national items of the OVE survey (2023), the fiche's
// tuition fees verbatim. Ranges, each line with its source; always an estimation, never a promise or a family's budget.
// lot 1, PR 12: the latest campaign's formations absent from the latest Parcoursup map (liste.absentes, the rule of « Avant
// de confirmer »): the search card and the formation page say « vérifiez qu'elle existe toujours », never « fermée »
let ABS = null, ABS_P = null;
function absLoad() {
  if (!ABS_P) ABS_P = api("/api/carte/absentes").then((d) => { ABS = { session: d.carte_session, codes: new Set(d.codes || []), retirees: !!d.retirees, avant: new Set(d.avant || []) }; return ABS; })
    .catch(() => { ABS_P = null; return null; });
  return ABS_P;
}
function absLast(f) {
  return ABS && ABS.codes && f && ABS.codes.has(String(f.cod_aff_form)) ? 1 : 0;
}
// audit 7 round 4 (Sarah): « absente de la carte » worried without a reason: the sentence says what it may mean (never « fermée »)
const ABSENTE_POURQUOI = "elle a pu changer de nom ou de code, être regroupée avec une autre formation ou ne plus recruter";
const absenteText = (session) => `Absente de la carte des formations Parcoursup ${session} : ${ABSENTE_POURQUOI}. Vérifiez sur Parcoursup qu'elle existe toujours.`;
// owner, 2026-12-22 (carte_suivie): from the 2027 map on, an initial formation off the newest map leaves the lists; its page and a
// list that still holds it say so. 31 December 2026: « à vérifier », no longer « sans doute fermée ou renommée » (the owner found on a lycée's
// site two prépas the 2027 map had dropped). The same two sentences follow in horsCarteHtml, the comparator, Mes vœux and seo.retiree_html
// A PASS or an L.AS (owner, 2026-12-31): the reason is known, so the page does not send the student to ask whether it still exists
const PARTIE_TXT = (session) => `Absente de la carte des formations Parcoursup ${session}.`;
const SANTE_SUITE = "Demandez à votre université comment entrer dans ces études.";
const RETIREE_TXT = (session) => `Absente de la carte des formations Parcoursup ${session} : à vérifier. Elle a pu fermer, changer de nom ou être réorganisée. Demandez à l'établissement si elle est toujours proposée.`;
function listeAbsenceHtml(v) {
  if (!v.hors_carte) return "";
  const msg = (v.lps ? PARTIE_TXT : RETIREE_TXT)(v.hors_carte);
  return `<p class="small vx-hc">${esc(msg)}</p>`;
}
const PAS_ENCORE_TXT = (session) => `Pas encore sur la carte des formations Parcoursup ${session} : les CFA ajoutent leurs formations en apprentissage pendant la campagne. Vérifiez sur Parcoursup.`;
// audit 10, PR 2 (24 December 2026): 836 of the 1,760 were already on the 2026 map and 700 publish a 2026 figure on their fiche or in
// their report: the sentence says what is true of each of them (absent from the ministry's figures), never « aucun chiffre publié »
const NOUVELLE_TXT = (session) => `Formation nouvelle : elle n'est pas dans les chiffres ${session} du ministère. Elle n'a donc ni zone, ni taux d'accès officiel.`;
const lastYear = () => { const y = metaYears(); return y.length ? Math.max(...y) : ""; };
const vxConnue = (v) => !!v && (v.status === "ok" || v.status === "nouvelle");          // a row with a name and a page
// owner, 2026-12-25 (« je trouve bizarre le classement des formations »): « nouvelle » is said of a formation the newest map lists first,
// never of one that is only missing from the ministry's figures (a CPES on Parcoursup since 2022). `arrivee`, `depuis`: carte.nouvelles
const ARRIVEE_BADGE = { ouverte: (x) => `ouverte en ${x.depuis}`, deja: () => `sans chiffres ${lastYear()}`, code: () => "nouveau code" };
const arriveeBadge = (x) => `<span class="badge">${esc((ARRIVEE_BADGE[(x || {}).arrivee] || (() => "nouvelle"))(x))}</span>`;
const ARRIVEE_TXT = {
  ouverte: (x, session) => `Formation ouverte en ${x.depuis} sur Parcoursup : elle n'est pas dans les chiffres ${session} du ministère.`,
  deja: (x, session) => `Formation déjà sur Parcoursup, mais absente des chiffres ${session} du ministère.`,
  code: (x, session) => `Formation sous un nouveau code : elle n'est pas dans les chiffres ${session} du ministère.`,
};
const arriveeTxt = (x, session) => {
  const t = ARRIVEE_TXT[x.arrivee];
  return !t && !x.taux_suivant ? NOUVELLE_TXT(session) : `${t ? t(x, session) : NOUVELLE_TXT(session).split(". ")[0] + "."} ${x.taux_suivant ? "Elle n'a donc pas de zone." : "Elle n'a donc ni zone, ni taux d'accès officiel."}`;
};
// a formation taught in several places has one page on Parcoursup: the partner and the other towns are said on it
const lieuxTxt = (l) => (l && (l.avec || (l.villes || []).length) ? ` · ${esc([l.avec ? `avec ${l.avec}` : "", (l.villes || []).length ? `aussi à ${l.villes.join(" et ")}` : ""].filter(Boolean).join(", "))}` : "");
const numerosTxt = (cod, l) => `n° Parcoursup ${esc([cod, ...((l && l.codes) || [])].join(" et "))}`;
const nouvelleHtml = (v) => `${arriveeBadge(v)}<p class="small vx-hc">Pas de zone : elle n'est pas dans les derniers chiffres du ministère. Elle ne compte pas comme un vœu de sécurité.</p>`;
// owner, 2026-12-22 (step 4 of the plan): a formation new on the map unfolds the older one(s) it follows, with THEIR published rates,
// under their own name and year (avant.py); never a rate, a zone or a chance for the new one
const AVANT_TXT = {
  meme: "Une formation du même nom existait dans cet établissement, sous un autre code. C'est sans doute la même : vérifiez sur les deux fiches.",
  sante: `${LPS_PHRASE} Voici ceux de la même université.`,
  mention: "Cet établissement proposait des licences de la même mention, sous d'autres codes. Elles ne sont plus sur la carte Parcoursup.",
  mention1: "Cet établissement proposait une licence de la même mention, sous un autre code. Elle n'est plus sur la carte Parcoursup.",
};
const avantFold = (cod) => (ABS && ABS.avant && ABS.avant.has(String(cod)) ? `<details class="cc-more cc-avant" data-avant="${esc(cod)}"><summary class="small">Ce qui existait avant</summary><div class="small" aria-live="polite">Chargement…</div></details>` : "");
function avantHtml(d) {
  const fs = Array.isArray(d.formations) ? d.formations : [], years = [...new Set(fs.flatMap((f) => (f.annees || []).map((a) => a[0])))].sort((a, b) => a - b);
  const taux = (f, y) => { const a = (f.annees || []).find((x) => x[0] === y); return a && isNum(a[1]) ? pct0(a[1]) : "—"; };
  const cut = ruptureCut(years);
  const une = d.genre === "mention" && fs.length === 1 && !d.autres;
  return `<p>${lpsText(AVANT_TXT[une ? "mention1" : d.genre] || "")}</p><p><strong>Taux d'accès officiel, par campagne</strong></p>
    <ul class="av-list">${fs.map((f) => `<li>${f.sigle ? `<strong>${esc(f.sigle)}</strong> · ` : ""}<a href="#/f/${esc(f.cod_aff_form)}">${titreHtml(f.formation)}</a><div class="muted">${esc([f.precision, f.etablissement, f.ville].filter(Boolean).join(" · "))}</div>
      <div class="av-taux">${years.map((y, i) => `<span${i === cut ? ' class="av-cut"' : ""}><span class="muted">${esc(y)}</span> ${taux(f, y)}</span>`).join("")}</div></li>`).join("")}</ul>
    ${d.autres ? `<p class="muted">Et ${fmt(d.autres)} autre${d.autres > 1 ? "s" : ""} ${d.genre === "mention" ? "de la même mention" : "dans la même université"}.</p>` : ""}${ruptureNote(years, RUPT_TAUX)}
    <p class="muted">Ces chiffres décrivent les anciennes formations, pas la nouvelle : ses places et son public peuvent changer.</p>`;
}
// the old page names the new code, when one formation of the map carries the same name in the same establishment
const apresHtml = (a) => (a && carteFiche({ fiche: a.fiche_url }) ? `<p class="small">Sur la carte ${esc(a.session)}, une formation du même nom existe dans cet établissement : <a href="${esc(carteFiche({ fiche: a.fiche_url }))}" target="_blank" rel="noopener noreferrer">${titreHtml(a.formation)} ↗</a>. C'est sans doute la même.</p>` : "");
// owner, 2026-12-22: in the student's list such a formation has no zone (voeux.evaluate) and says why in the zone's own place
const horsCarteHtml = (v) => `<span class="badge warnb">absente de la carte ${esc(v.hors_carte)} : à vérifier</span><p class="small vx-hc">Pas de zone. Elle a pu fermer, changer de nom ou être réorganisée. Demandez à l'établissement si elle est toujours proposée.</p>`;
function absBadge(cod) {
  // audit 7 round 8 (Sarah): the reason is readable on a phone too (tipTxt, the « i » of the other badges)
  if (!(ABS && ABS.session && ABS.codes.has(String(cod)))) return "";
  return ABS.retirees ? `<span class="badge warnb" title="${esc(RETIREE_TXT(ABS.session))}">absente de la carte ${esc(ABS.session)} : à vérifier</span>${tipTxt(RETIREE_TXT(ABS.session))}`
    : `<span class="badge warnb" title="${esc(absenteText(ABS.session))}">absente de la carte ${esc(ABS.session)} : vérifiez qu'elle existe toujours</span>${tipTxt(absenteText(ABS.session))}`;
}
// sprint A1 (audit of 2026-12-05): a formation outside « privé payant » whose fiche prints a year's fee of at least FRAIS.seuil
// euros says so on the lists (/api/frais, no parameter): the amount when the fiche line is a plain sum, else « à lire sur la
// fiche » with no figure. A fact printed by the fiche: it never hides, orders or judges (the paid rule stays planb.paid).
// No page waits for it (red team of A1: a slow /api/frais delayed the search list by its own time): a row drawn before the
// answer carries an empty mark (`data-frais`) that fraisFill completes when the answer comes; the router asks on every page.
const FRAIS = { seuil: null, frais: {}, ne: new Set(), lu: false };
let FRAIS_P = null;
// memoised; never rejects (no badge when the answer does not come; asked again on the next page)
function fraisLoad() {
  if (!FRAIS_P) FRAIS_P = api("/api/frais").then((d) => {
    FRAIS.seuil = d.seuil; FRAIS.frais = d.frais && typeof d.frais === "object" ? d.frais : {};
    FRAIS.ne = new Set(Array.isArray(d.non_eligibles) ? d.non_eligibles.map(String) : []); FRAIS.lu = true;
    fraisFill();
  }).catch(() => { FRAIS_P = null; });
  return FRAIS_P;
}
// the marks left by rows drawn before the answer (or inserted after it: called again once each page is drawn)
function fraisFill() {
  if (!FRAIS.lu) return;
  for (const el of document.querySelectorAll("span[data-frais]")) el.outerHTML = insec(fraisBadge(el.dataset.frais, el.dataset.sep || ""));
}
const FRAIS_HELP = "Montant de la ligne « Par année » de la fiche Parcoursup de cette formation. Il peut être différent pour les boursiers. La fiche fait foi : lisez « Combien ça coûte » sur la page de la formation.";
const FRAIS_LIRE_HELP = "La fiche Parcoursup de cette formation cite des frais par année qui ne se résument pas à un seul montant. Lisez-les dans « Combien ça coûte » sur la page de la formation : la fiche fait foi.";
// owner, 2026-12-13: a training cost the fiche gives only for students the Region does not fund keeps the badge, saying whom it
// concerns and who may pay it instead (never an amount: the fiche prevails)
const FRAIS_NE_HELP = "La fiche Parcoursup cite un coût de formation de plus de 1 000 € par an pour les étudiants non éligibles au financement de la Région. C'est le cas par exemple de certaines personnes en reprise d'études. Un employeur ou un organisme de formation professionnelle peut alors le prendre en charge. Les étudiants éligibles à ce financement ne le paient pas. La fiche fait foi : lisez « Combien ça coûte » sur la page de la formation.";
function fraisBadge(cod, sep = "") {
  if (!FRAIS.lu) {                 // asked by the first row that needs it, never before a page's first screen (VT6: the phone's list)
    if (typeof fraisLoad === "function") fraisLoad();
    return `<span data-frais="${esc(cod)}" data-sep="${esc(sep)}" hidden></span>`;
  }
  const m = Object.prototype.hasOwnProperty.call(FRAIS.frais, cod) ? FRAIS.frais[cod] : null;
  if (m === null || !Number.isFinite(m) || m < 0) return "";
  if (m === 0 && FRAIS.ne && FRAIS.ne.has(String(cod))) return `${sep}<span class="badge warnb frais-b" title="${esc(FRAIS_NE_HELP)}">frais à lire : selon le financement</span>${tipTxt(FRAIS_NE_HELP)}`;
  return m > 0 ? `${sep}<span class="badge warnb frais-b" title="${esc(FRAIS_HELP)}">frais : ${fmt(m)} € par an</span>${tipTxt(FRAIS_HELP)}`
    : `${sep}<span class="badge warnb frais-b" title="${esc(FRAIS_LIRE_HELP)}">frais à lire sur la fiche</span>${tipTxt(FRAIS_LIRE_HELP)}`;
}
let RECO = null, RECO_P = null;
function recoLoad() {
  if (RECO) return Promise.resolve(RECO);
  if (!RECO_P) {
    RECO_P = api("/api/reconnaissance").then(async (d) => {
      const cat = {};
      for (const [k, v] of Object.entries(d.codes || {})) for (const c of String(v).split(",")) if (c) cat[c] = k;
      const ens = (x) => new Set(String(x || "").split(",").filter(Boolean));
      const t = d.tension || {};
      await souffle();
      RECO = { cat, sans: ens(d.sans_bourse), frais: d.frais || {}, lib: d.categories || {}, exp: d.explications || {},
        // sprint V2: the formations of strong demand (tension.py) and those that can be done as an apprentice (apprentissage.py)
        tres: ens(t.tres), tresLib: t.libelle || "Forte demande", tresExp: t.explication || "", app: ens(d.apprentissage),
        // the robustesse message of every formation (robustesse_formation.compact), for Mes vœux
        rob: robDecode(d.robustesse) };
      return RECO;
    }).catch(() => { RECO_P = null; return null; });
  }
  return RECO_P;
}
// {message: {code: key}, manque: {code: reason}, ok}: known messages only; usable only with at least one (Codex, PR #84: an empty payload)
function robDecode(r) {
  const out = { message: {}, manque: {} };
  for (const k of Object.keys(out)) for (const [v, codes] of Object.entries((r || {})[k] || {})) {
    if (k === "message" && !robMsg(v)) continue;
    for (const c of String(codes).split(",")) if (c) out[k][c] = v;
  }
  return out;
}
// Mes vœux (owner, 2026-11-17; words of v62): each vœu's zone for the profile and the message on its jobs SIDE BY SIDE, never merged into
// one mark: the zone speaks of admission, the message of the jobs after it. Muted text, no colour, no gauge; nothing is sorted by it.
let robAttente = null;                                                  // the card to draw when the badges' file comes (recoFill)
function robVoeuxCard(rows, zoneOf) {
  if (!RECO) { robAttente = () => robVoeuxCard(rows, zoneOf); return '<div data-rob-voeux hidden></div>'; }
  const R = RECO && RECO.rob;
  if (!R || !rows.length) return "";
  const manque = (cod) => robManque(R.manque[cod], "formation");              // owner, 2026-11-29: why there is none
  // Codex (PR #135): a list whose formations all lack a message still says why
  if (!rows.some((v) => R.message[v.cod_aff_form] || manque(v.cod_aff_form))) return "";
  const dit = (cod) => { const m = robMsg(R.message[cod]), x = !m && manque(cod); return m || (x ? `Données insuffisantes : ${x.court}` : "Pas d'estimation"); };
  const zcol = typeof zoneOf === "function";
  const body = rows.map((v) => `<tr><td data-label="Formation">${v.status === "absente" ? `<span class="muted">Formation ${esc(v.cod_aff_form)}</span>` : `<a href="#/f/${esc(v.cod_aff_form)}">${esc(v.etablissement || v.cod_aff_form)}</a><div class="muted small">${filiTxt(v)}${esc(v.filiere || v.formation || "")}${v.complement ? ` · ${esc(v.complement)}` : ""}</div>`}</td>
      ${zcol ? `<td data-label="Zone pour votre profil">${zoneOf(v)}</td>` : ""}
      <td data-label="Ses métiers d'ici 2035"><span class="muted small">${esc(dit(v.cod_aff_form))}</span></td></tr>`).join("");
  // PR T7 (owner, 2026-12-02, decision 4): folded (`vx-fold`, like the share and transfer cards); the list and its zones first, nothing removed
  return `<details class="card vx-fold" id="vx-robustesse"><summary><h2>Admission et avenir des métiers, côte à côte</h2></summary>
    <p class="small">${zcol ? "Pour chaque vœu, la zone dit où se situe votre profil parmi les admis. " : ""}Le repère Robustesse 2035 parle des métiers visés par la formation. ${zcol ? "Les deux ne sont jamais réunis en une seule note." : ""} ${estimTag("modèle de SupCompass")}</p>
    <ul class="small"><li>« Signaux plutôt favorables » : en moyenne, ses métiers sont moins exposés à l'IA générative que ceux de plus de la moitié des autres formations. Leurs besoins de recrutement sont plus forts.</li>
      <li>« À regarder de près » : c'est l'inverse. En moyenne, ses métiers sont plus exposés à l'IA générative et leurs besoins de recrutement sont plus faibles.</li></ul>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Formation</th>${zcol ? "<th>Zone pour votre profil</th>" : ""}<th>Ses métiers d'ici 2035</th></tr>${body}</table></div>
    <p class="muted small">« Pas de tendance » n'est ni un bon ni un mauvais signe : la page de la formation dit pourquoi. « À regarder de près » n'est pas une raison de retirer un vœu qui vous plaît. « Signaux plutôt favorables » n'est pas une raison suffisante d'en ajouter un : c'est le plus fragile de nos deux messages. Nous ne jugeons pas les licences, les prépas et les grandes écoles : cela ne veut pas dire que leurs métiers sont mieux placés.</p>
    <p class="muted small">Ce ne sont ni des chances d'admission, ni des promesses d'emploi. L'ordre de la liste ne dépend d'aucun de ces repères. <a href="#/info/robustesse">Comment on calcule la robustesse</a></p></details>`;
}
// sprint A6 (owner, 2026-12-06): « Ce que regardent les jurys de ma liste ». The weights each formation's jury gives to the five
// fields of its fiche's grid (`jury` on the list's rows: jury.of_codes, verified grids only), read ACROSS the list: per field, how
// many formations of the list are at each of the search filter's five levels (META.jury: measured cut points, the same words).
// Counts of formations, never an average, a score, a sort or a chance; a formation without a verified grid is counted apart and
// named; the per-formation weights as published, folded; the fiche prevails.
function juryListeCard(rows) {
  const champs = juryMeta().filter((c) => JURY_KEYS.includes(c.key));
  const vs = (rows || []).filter((v) => v.status !== "absente");
  if (!champs.length || !vs.length) return "";
  const avec = vs.filter((v) => Array.isArray(v.jury)), sans = vs.filter((v) => !Array.isArray(v.jury));
  const noms = vxNoms(vs), ses = META && META.jury && META.jury.session;
  const nf = (n) => `${fmt(n)} formation${n > 1 ? "s" : ""}`;
  const lv = (c, v) => juryLevel(v.jury[JURY_KEYS.indexOf(c.key)], c.cuts);
  const counts = avec.length ? `<div class="scroll"><table class="stack jury-liste"><tr class="stack-head"><th>Critère du jury</th>${JURY_LEVELS.map(([, w]) => `<th>${esc(w)}</th>`).join("")}</tr>
    ${champs.map((c) => `<tr><th scope="row" data-label="Critère du jury">${esc(c.titre)}</th>${JURY_LEVELS.map(([o, w]) => {
      const n = avec.filter((v) => lv(c, v) === o).length;
      return `<td data-label="${esc(w)}"><strong>${n ? esc(nf(n)) : "—"}</strong><div class="muted small">${esc(c.labels[o] || "")}</div></td>`;
    }).join("")}</tr>`).join("")}</table></div>` : "";
  const detail = avec.length ? `<details class="jury-detail"><summary class="small">Le poids publié par chaque formation</summary>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Formation</th>${champs.map((c) => `<th>${esc(c.titre)}</th>`).join("")}</tr>
    ${avec.map((v) => `<tr><td data-label="Formation"><a href="#/f/${esc(v.cod_aff_form)}">${esc(noms[v.cod_aff_form])}</a></td>${champs.map((c) => {
      const o = lv(c, v), w = (JURY_LEVELS.find((x) => x[0] === o) || [])[1];
      return `<td data-label="${esc(c.titre)}">${fmt(v.jury[JURY_KEYS.indexOf(c.key)])} %${w ? `<div class="muted small">${esc(w)}</div>` : ""}</td>`;
    }).join("")}</tr>`).join("")}</table></div></details>` : "";
  const manque = sans.length ? `<p class="small">${avec.length ? `Pas comptée${sans.length > 1 ? "s" : ""} : ` : ""}${esc(nf(sans.length))} de votre liste ${sans.length > 1 ? "n'ont" : "n'a"} pas de grille d'évaluation vérifiée sur ${sans.length > 1 ? "leur" : "sa"} fiche (${sans.map((v) => esc(noms[v.cod_aff_form])).join(", ")}) : lisez ${sans.length > 1 ? "leurs fiches" : "sa fiche"} sur Parcoursup.</p>` : "";
  return `<details class="card vx-fold" id="vx-jury"><summary><h2>Ce que regardent les jurys de ma liste</h2></summary>
    <p class="small">Sur sa fiche Parcoursup, le jury de chaque formation publie le poids qu'il donne à cinq critères. Pour chaque critère, voici combien de formations de votre liste lui donnent un poids très faible… ou énorme, comparé aux autres formations${ses ? ` (grilles lues sur les fiches de la campagne ${esc(ses)})` : ""}. Les mêmes niveaux que le filtre « Ce que regarde le jury » de la recherche.</p>
    ${counts}${manque}${detail}
    <p class="muted small">Ce sont des poids publiés, comptés : ni une note, ni vos chances d'admission. La fiche Parcoursup de chaque formation fait foi. <a href="#/projet">Préparer mes projets de formation motivés</a></p></details>`;
}
function recoPill(k, lib, exp) {
  if (!k || !lib) return "";
  const icon = k === "aucun" || k === "autre" ? "" : ICONS.check;
  return `<span class="badge reco reco-${esc(k)}" title="${esc(exp || "")}">${icon}${esc(lib)}</span>`;
}
function recoBadge(cod) {                                            // the lists: nothing when the fiche was not read yet
  const k = RECO && RECO.cat[cod];
  return k ? recoPill(k, RECO.lib[k], RECO.exp[k]) : "";
}
// sprint V2: the lists say when a formation receives many vœux for its places (a fact about demand, never a chance) and when
// it can also be done as an apprentice; both are lookups by code, every string escaped
function tensionBadge(cod) {
  return RECO && RECO.tres && RECO.tres.has(cod) ? `<span class="badge tension" title="${esc(RECO.tresExp)}">${esc(RECO.tresLib)}</span>` : "";
}
function appBadge(cod) {
  return RECO && RECO.app && RECO.app.has(cod) ? '<span class="badge app" title="Cette formation se fait aussi en apprentissage : formation gratuite et salaire.">aussi en apprentissage</span>' : "";
}
// audit 11, PR 10: the three badges of a vœu, or the empty mark recoFill completes when /api/reconnaissance has answered
function recoMarks(cod) {
  return RECO ? `${recoBadge(cod)}${tensionBadge(cod)}${appBadge(cod)}` : `<span data-reco="${esc(cod)}"></span>`;
}
function recoFill() {
  if (!RECO) return;
  for (const el of $view.querySelectorAll("span[data-reco]")) el.outerHTML = recoMarks(el.dataset.reco);
  const rob = $view.querySelector("[data-rob-voeux]");
  if (rob && robAttente) rob.outerHTML = robAttente();
}
function recoCard(rc) {
  if (!rc) return "";
  const lab = rc.labels.length
    ? `<p class="small">La fiche Parcoursup affiche : ${rc.labels.map((t) => `« ${esc(t)} »`).join(", ")}.</p>`
    : rc.source === "intitule" ? `<p class="small">La fiche n'affiche pas de label de l'État ; l'intitulé de la formation sur Parcoursup indique un titre professionnel.</p>` : "";
  const brs = rc.bourses === true ? "La formation ouvre droit aux bourses de l'enseignement supérieur."
    : rc.bourses === false ? "La fiche indique que la formation n'ouvre pas droit aux bourses." : "";
  return `<div class="card reco-card"><h2>Ce diplôme est-il reconnu par l'État ?</h2>
    <p>${recoPill(rc.categorie, rc.libelle, rc.explication)}</p>
    <p>${esc(rc.explication)}</p>${lab}${brs ? `<p class="small">${esc(brs)}</p>` : ""}
    <p class="muted small">Lu sur la fiche Parcoursup${rc.session ? ` de la campagne ${esc(rc.session)}` : ""}. La fiche fait foi.</p></div>`;
}
