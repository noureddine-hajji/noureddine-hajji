// ---- Sprint "Doublettes": proposal rates by bac route (THIS formation) and by doublette (its group, national) ----
// A doublette exists for the bac général only; techno and pro are routes ("voies"), each with its own colour token,
// never a zone's or the accent, always shown with its name. Rates: candidates with at least one proposal / candidates.
// A doublette with fewer than DBL_SEUIL candidates in a group is replaced by that group's "Autres doublettes" bucket,
// flagged as an estimation (doublettes.pick has the same rule). The profile picks the row here: it is never sent.
const VOIES = { bg: { label: "Bac général", color: "var(--voie-bg)" }, bt: { label: "Bac techno", color: "var(--voie-bt)" },
  bp: { label: "Bac pro", color: "var(--voie-bp)" } };
const DBL_SEUIL = 20;
const GATE_MIN = 100;   // journey.GATE_RULES["min_candidates"] (red team D8 checks they agree)
const pct1 = (v) => (v === null || v === undefined ? "—" : `${fmt(v, 1)} %`);
const voiePill = (s) => `<span class="voie-pill" style="color:${VOIES[s].color}">${VOIES[s].label}</span>`;
const rateBar = (taux, color) => `<span class="dbl-bar" aria-hidden="true"><i style="width:${Math.max(0, Math.min(100, Number(taux) || 0))}%;background:${color}"></i></span>`;
function profileDkey(p) {
  if (!p || isReo(p) || (p.serie && p.serie !== "bg") || typeof p.spe1 !== "string" || typeof p.spe2 !== "string" || p.spe1 === p.spe2) return null;
  return [p.spe1.toUpperCase(), p.spe2.toUpperCase()].sort().join("+");
}
function pickDoublette(g, dkey) {
  if (!g || !dkey) return null;
  const mine = g.doublettes.find((d) => d.key === dkey);
  if (mine && !mine.rare) return { source: "doublette", key: dkey, label: mine.label, taux: mine.taux, candidats: mine.candidats, trend: mine.trend };
  if (!g.autres || !g.autres.candidats) return null;
  return { source: "autres", key: dkey, label: mine ? mine.label : dkey, taux: g.autres.taux, candidats: g.autres.candidats,
    n_doublettes: g.autres.n_doublettes, trend: g.autres.trend, estimation: true };
}
// owner, 2026-12-13: the per-formation estimate « bac général access x the pair's NATIONAL ratio » is gone. Measured on 2025's
// published pair lines it was no nearer than the bac général access alone (7 pairs of 8; rare pairs 9.7 points against 8.6)
// while moving the figure by up to 20 points: with no published figure and no similar formations, the page shows the bac
// général figure of the formation, named so. The group's national figures stay, as national figures.
// owner's request (2026-11-10): where this formation's own report has no bac général table, the ratio comes from the verified
// reports of its similar formations (same diploma, same mention), pooled over the reports that detail the doublette (twin of
// semblables.estimate): this formation's bac général rate x (doublette / all bac général of the same reports), capped at 100
function estimateSemblable(series, sem, dkey) {
  const x = sem && dkey ? (sem.doublettes || []).find((r) => r.key === dkey) : null, { bg } = series || {};
  if (!x || !bg || bg.acces === null || bg.acces === undefined || x.taux === null || x.taux === undefined || !x.tous_taux) return null;
  const r = x.taux / x.tous_taux;
  const cap = (v) => (v === null || v === undefined ? null : Math.round(Math.min(100, v * r) * 10) / 10);
  return { taux: cap(bg.acces), base: bg.acces, ratio: Math.round(r * 1000) / 1000, source: "semblables", label: x.label,
    n_rapports: x.n_rapports, mine: x.taux, tous: x.tous_taux, fragile: !!bg.fragile, estimation: true,
    trend: bg.trend.map((t) => ({ session: t.session, taux: cap(t.acces) })) };
}
// sprint A3: what the per-pair estimates start from, in a student's words (one wording for both calculation lines)
const BASE_ACCES_BG = "taux d'accès estimé des bacheliers généraux dans cette formation, c'est-à-dire le taux d'accès officiel ajusté à ce bac";
const ownHasBg = (rp) => { const { bg: rows = [] } = (rp && rp.doublettes) || {}; return !!rows.length; };
// PR 2 (owner, 2026-12-11): « le taux pour votre profil », nearest the official figures. ONE order on every page:
//   1. the student's OWN line of the formation's report (pair, series, specialty; its « Autres » line when it has none),
//      put forward from DBL_SEUIL confirmed candidates;
//   2. else the rate the formation's Parcoursup fiche PUBLISHES for the bac route (server: profil_officiel.route, usable rows);
//   3. else a report line under DBL_SEUIL candidates, then the report's total of the route;
//   4. last the site's estimates, labelled.
// ligneForte: a report line strong enough to be put forward; ficheWho / ficheSrc: who the fiche counts, in words.
const ligneForte = (x) => !!x && Number.isFinite(x.taux) && (x.confirmes || 0) >= DBL_SEUIL;
// audit 8 third pass (owner, 2026-12-14, D1): the profile's figure IS the rate its zone is read on, on every page. Twin of
// journey.stage2's chain (taux_zone): the student's own report line from DBL_SEUIL confirmed candidates in a cross-checked report
// (bac général: the pair's line or the « Autres paires » line, pick_pair; bac techno / pro: the own series / specialty row only,
// never « Autres », voie_rates), else the fiche's published rate of the route, else the route's total in the report from
// DBL_SEUIL confirmed, else the row's own rate (official for a bac général, the estimate for a bac techno / pro).
// A weaker line or the « Autres » line stays in the formation page's report detail, never as the profile's figure.
function zoneRatePick(serie, line, fiche, bac) {
  if (line && ligneForte(line) && line.recoupe !== false && (serie === "bg" || line.source === "voie")) return "ligne";
  if (fiche && Number.isFinite(fiche.taux)) return "fiche";
  if (bac && isNum(bac.taux) && (isNum(bac.n) ? bac.n : bac.confirmes || 0) >= DBL_SEUIL) return "rapport_bac";
  return "taux";
}
const FICHE_BAC = { bg: "du bac général", bt: "des bacs technologiques", bp: "des bacs professionnels" };
const ficheWho = (serie) => `tous les lycéens ${FICHE_BAC[serie] || "de votre bac"}`;
const ficheSrc = (fp, serie) => `publié · fiche Parcoursup ${esc(fp.annee)} · ${ficheWho(serie)}, phase principale (${fmt(fp.candidats)} candidats)`;
const semName = (sem) => `${esc(sem.fili === "Licence_Las" ? "L.AS" : sem.fili)} ${esc(sem.filiere)}`;
function semblablesDoublettes(sem, dkey, est) {
  if (!sem || !(sem.doublettes || []).length) return "";
  const mine = dkey ? sem.doublettes.find((x) => x.key === dkey) : null;
  const rows = [mine, ...sem.doublettes.filter((x) => x !== mine).slice(0, 6)].filter(Boolean);
  return `<h4>Dans les formations semblables (${semName(sem)}, rapports publics ${esc(sem.session)})</h4>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Spécialités</th><th class="num">Taux d'accès</th><th class="num">Candidats</th><th class="num">Rapports</th></tr>
    ${rows.map((x) => `<tr${x === mine ? ' class="dbl-mine"' : ""}><td>${x === mine ? "Vos spécialités : " : ""}${esc(x.label)}</td>
      <td class="num" data-label="Taux d'accès">${pct1(x.taux)}${rateBar(x.taux, "var(--voie-bg)")}</td>
      <td class="num" data-label="Candidats">${fmt(x.en_position)} sur ${fmt(x.confirmes)}</td>
      <td class="num" data-label="Rapports">${fmt(x.n_rapports)}</td></tr>`).join("")}</table></div>
    <p class="muted small">Pour chaque paire de spécialités, les rapports des formations semblables qui la détaillent (au moins ${fmt(sem.min_rapports)} rapports et ${fmt(sem.min_candidats)} candidats), additionnés : candidats classés assez haut pour recevoir une proposition en phase principale, sur les candidats ayant confirmé le vœu. Ce ne sont pas les chiffres de cette formation, et ce ne sont pas des chances d'admission.${dkey && !mine && est === null ? " Vos deux spécialités ne sont détaillées dans aucun ou dans trop peu de ces rapports." : ""}</p>`;
}
// Codex (PR #37): the pooled figures say which campaigns they cumulate; a group with a counting break (doublettes.BREAK_*)
// names the left-out campaigns and why, next to the figures
function dblCampagnes(g) {
  const kept = [...new Set((g.tous.trend || []).map((t) => t.session))].sort();
  const out = (g.campagnes_ecartees || []).slice().sort();
  const span = kept.length ? (out.length ? kept.join(", ") : `${kept[0]}–${kept[kept.length - 1]}`) : yearsSpan();
  return `campagnes ${span} cumulées${out.length ? ` · ${out.join(" et ")} ${out.length > 1 ? "écartées" : "écartée"} : rupture de comptage dans les données publiées (candidats multipliés par 2 ou 3 sans hausse des propositions), ces campagnes ne sont dans aucun chiffre de ce bloc ni dans l'estimation` : ""}`;
}
const DBL_CAVEAT = "Parmi les candidats ayant fait au moins un vœu dans ce groupe de formations (toute la France), part ayant reçu au moins une proposition. Chiffre national du groupe, pas propre à cet établissement. Ce sont des résultats passés, pas des chances d'admission.";
// lot 1, PR 11: the card opens on THE figure for the profile, the one L'essentiel shows (profileRate, same rules, same order);
// the other rates of the formation by bac route are folded under a summary saying what they are for (comparing), never removed
function profileLead(pr) {
  if (!pr || pr.taux === null || pr.taux === undefined || !PR_SOURCE[pr.source]) return "";
  // audit 8 twelfth pass (Inès, 2715: a bold « 0 % · estimation » under L'essentiel's « rare »): a zero is the published absence
  // of proposals to the route, said in words like L'essentiel, never a figure read as « fermé »
  if (isNum(pr.propositions)) return `<div class="pr-lead"><p class="small"><span class="sum-label">Pour votre profil</span> <strong class="pr-lead-v">${ficheTxt(pr)}</strong></p>
    <p class="muted small">${ficheSrc(pr, pr.serie)} : ${ZERO_RARE}, pas forcément fermé. Le même constat que dans « L'essentiel ».</p></div>`;
  if (pr.taux === 0) return `<div class="pr-lead"><p class="small"><span class="sum-label">${pr.source === "officiel" ? `Taux d'accès ${esc(pr.session)}` : "Pour votre profil"}</span> <strong class="pr-lead-v">aucune proposition</strong></p>
    <p class="muted small">${esc(pr.what)} · ${pr.source === "officiel" ? `${PR_SOURCE.officiel(pr)}, pas forcément fermé.` : `aucune proposition publiée à ce bac lors de la dernière campagne : ${ZERO_RARE}, pas forcément fermé.`} Le même constat que dans « L'essentiel ».</p></div>`;
  return `<div class="pr-lead"><p class="small"><span class="sum-label">${pr.source === "officiel" ? (pr.suiv ? `Taux d'accès ${esc(pr.session)}` : `Taux d'accès officiel${pr.session ? ` ${esc(pr.session)}` : ""}`) : `Pour votre profil${pr.base ? `, en ${esc(pr.base.session)}` : ""}`}</span> <strong class="pr-lead-v">${pr.taux === 0 ? "aucune proposition" : pct1(pr.taux)}</strong></p>
    <p class="muted small">${esc(pr.what)} · ${PR_SOURCE[pr.source](pr)}. Le même chiffre que dans « L'essentiel ». ${["voie", "rapport_bac", "fiche"].includes(pr.source) ? "Le tableau replié ci-dessous donne aussi les propositions reçues toutes phases confondues : une autre mesure, pour comparer." : "Les chiffres repliés ci-dessous comptent d'autres candidats (tout votre bac, toutes les phases) : ils servent à comparer."}</p></div>`;
}
// audit 8, eighth pass (Inès): the route table counts the WHOLE route (« Pour votre profil » may be her own specialty's line):
// its row is named for who it counts, never « votre bac » beside a figure of another population
const VOIE_TOUS = { bg: "tous les bacs généraux, dont le vôtre", bt: "tous les bacs technos, dont le vôtre", bp: "tous les bacs pros, dont le vôtre" };
function doubletteCard(d, rp, sem, pr) {
  if (!d) return "";
  const lead = profileLead(pr);
  const prof = bacProfile() || {};
  const own = rapportDoublettes(rp, prof);      // sprint "Rapports publics": this formation's OWN published figures
  const myVoie = ["bg", "bt", "bp"].includes(prof.serie) ? prof.serie : (prof.spe1 ? "bg" : null);
  const last = Object.values(d.series)[0].trend.slice(-1)[0];
  // PR 2 of the audit: on the latest campaign's page, the search card's « taux d'accès de ce bac » first, under the same name;
  // the ministry's proposal rate (every phase, every candidate of the route) second, named for what it is
  const acc = d.acces || null;
  const voies = ["bg", "bt", "bp"].map((s) => { const v = d.series[s];
    return `<tr${s === myVoie ? ' class="dbl-mine"' : ""}><td>${voiePill(s)}${s === myVoie ? ` <span class="estim">${VOIE_TOUS[s]}</span>` : ""}</td>
      ${acc ? `<td class="num" data-label="Taux d'accès de ce bac">${bacAccesHtml(acc[s])}${acc[s] && acc[s].session ? ` <span class="muted small">en ${esc(acc[s].session)}</span>` : ""}${acc[s] && isNum(acc[s].taux) && !acc[s].masque ? rateBar(acc[s].taux, VOIES[s].color) : ""}${acc[s] && isNum(acc[s].n) && acc[s].n > 0 && !acc[s].zero && !isNum(acc[s].propositions) ? ` <span class="muted small">${fmt(acc[s].n)} ${acc[s].n > 1 ? "lycéens" : "lycéen"} de terminale</span>` : ""}</td>` : ""}
      <td class="num" data-label="${acc ? "Propositions reçues, toutes phases" : "Taux de proposition"}">${pct1(v.taux)}${!acc && v.taux !== null && v.taux !== undefined ? rateBar(v.taux, VOIES[s].color) : ""}</td>
      <td class="num" data-label="${acc ? "Candidats, toutes phases" : "Candidats"}">${fmt(v.candidats)}${v.fragile && v.candidats ? ' <span class="badge warnb">peu de candidats</span>' : ""}</td></tr>`; }).join("");
  const dkey0 = profileDkey(prof);
  // PR 2 (owner, 2026-12-11): when the card opens on a PUBLISHED rate of the whole route (the fiche's, the report's total), the
  // site's estimate for the pair is folded under it, « pour comparer »: never beside the published figure
  const estFold = (html) => (html && pr && ["fiche", "rapport_bac"].includes(pr.source)
    ? `<details class="more-card est-fold"><summary>Une estimation pour vos deux spécialités, pour comparer</summary>${html}</details>` : html);
  // where this formation's own report has no bac général table: the similar formations' reports, then the national group
  // audit 7 round 8: never an estimate from fewer than DBL_SEUIL bac général candidates (L'essentiel's rule, profileRate)
  const fragileOff = (e) => (e && !e.fragile ? e : null);
  const semEst = own.hasBg ? null : fragileOff(estimateSemblable(d.series, sem, dkey0));
  const semBlock = own.hasBg ? "" : `${semEst ? `<div class="dbl-est"><p class="small"><strong>Vos deux spécialités dans cette formation : ${pct1(semEst.taux)}</strong> ${estimTag(`à partir de ${fmt(semEst.n_rapports)} rapports de formations semblables`)}${rateBar(semEst.taux, "var(--voie-bg)")}</p>
      <p class="muted small">Calcul : ${BASE_ACCES_BG} (${pct1(semEst.base)}${semEst.fragile ? ", peu de candidats" : ""}) × écart de vos deux spécialités dans ${fmt(semEst.n_rapports)} rapports publics ${esc(sem.session)} de formations semblables (${semName(sem)}) : ${pct1(semEst.mine)} contre ${pct1(semEst.tous)} pour tous les bacheliers généraux de ces mêmes rapports. ${rp ? "Le rapport de cette formation ne détaille pas les paires de spécialités" : "Cette formation n'a pas de rapport public vérifié pour cette session"} : ce chiffre suppose que l'écart mesuré dans les formations semblables vaut aussi ici.</p></div>` : ""}${semblablesDoublettes(sem, dkey0, semEst)}`;
  let dbl;
  if (d.status !== "ok") dbl = `<p class="muted small">Pas de donnée par paire de spécialités pour ce type de formation : le ministère ne la publie que pour les groupes de formations qu'il suit.</p>`;
  else {
    const g = d.groupe, dkey = profileDkey(prof), mine = pickDoublette(g, dkey);
    const row = (lab, x, color, extra = "", cls = "") => `<tr${cls}><td>${lab}${extra}</td><td class="num" data-label="Taux de proposition">${pct1(x.taux)}${rateBar(x.taux, color)}</td><td class="num" data-label="Candidats">${fmt(x.candidats)}</td></tr>`;
    const top = g.doublettes.filter((x) => !x.rare && x.key !== (mine && mine.source === "doublette" ? dkey : "")).slice(0, 5);
    dbl = `<h4>Détail national du groupe</h4><p class="small">Groupe de formations du ministère : « <strong>${esc(g.label)}</strong> » · ${dblCampagnes(g)}</p>
      <div class="scroll"><table class="stack"><tr class="stack-head"><th>Spécialités</th><th class="num">Taux de proposition</th><th class="num">Candidats</th></tr>
      ${mine ? row(`Vos spécialités : ${esc(mine.label)}`, mine, "var(--voie-bg)", mine.source === "autres" ? estimTag(`peu de candidats ont vos deux spécialités : chiffre des « Autres paires de spécialités » (${fmt(mine.n_doublettes)} paires de moins de ${DBL_SEUIL} candidats regroupées)`, true) : "", ' class="dbl-mine"') : ""}
      ${row("Tous les bacheliers généraux du groupe", g.tous, "var(--muted)")}
      ${top.map((x) => row(esc(x.label), x, "var(--voie-bg)")).join("")}
      ${g.autres.candidats ? row(`Autres paires de spécialités <span class="estim">(${fmt(g.autres.n_doublettes)} paires de moins de ${DBL_SEUIL} candidats)</span>`, g.autres, "var(--voie-bg)") : ""}
      </table></div>
      ${!dkey && !isReo(store.get("profile", null)) && !["bt", "bp"].includes((bacProfile() || {}).serie) ? `<p class="small"><a href="#/profil">Indiquez vos spécialités dans « Mon profil »</a> pour voir vos deux spécialités en premier.</p>` : ""}
      <p class="muted small">${DBL_CAVEAT}</p>`;
  }
  const voiesBlock = `<h3>Par voie de bac, pour cette formation${last ? ` (campagne ${esc(last.session)})` : ""}</h3>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Voie</th>${acc ? `<th class="num">Taux d'accès de ce bac</th><th class="num">Propositions reçues, toutes phases</th>` : '<th class="num">Taux de proposition</th>'}<th class="num">${acc ? "Candidats, toutes phases" : "Candidats"}</th></tr>${voies}</table></div>${last ? voiesTrop(d.series, [last.session]) : ""}
    ${acc ? `<p class="small acc-two">Les deux chiffres sont justes, mais ne comptent pas les mêmes candidats. Le premier compte les lycéens de terminale classés assez haut en phase principale, même ceux qui avaient déjà accepté une autre formation. Le second compte tous les candidats de ce bac qui ont vraiment reçu une proposition, toutes phases. C'est pourquoi les nombres de candidats diffèrent aussi.</p>` : ""}
    ${acc ? `<p class="muted small"><strong>Taux d'accès de ce bac</strong> : le chiffre de la liste « Taux d'accès par bac » de la carte de recherche, la part des candidats de ce bac classés assez haut pour recevoir une proposition en phase principale, telle que la fiche Parcoursup de la formation la publie (lycéens de terminale), sinon d'après le rapport du jury (candidats de terminale en France) ; * = ni l'un ni l'autre, estimation du site. <strong>Propositions reçues</strong> : la part de tous les candidats de ce bac ayant reçu une proposition, toutes phases (chiffre du ministère). Moins de ${DBL_SEUIL} candidats : chiffre fragile.</p>`
    : `<p class="muted small">Part des candidats de chaque voie ayant reçu une proposition de cette formation (toutes phases). Moins de ${DBL_SEUIL} candidats : chiffre fragile.</p>`}`;
  // audit 6 (Sarah): outside terminale the card is folded, its title kept (the terminale figures are for comparison only)
  const reoCard_ = isReo(store.get("profile", null));
  return `${reoCard_ ? '<details class="card more-card dbl-reo"><summary><h2>Selon le bac des candidats en terminale</h2> <span class="small muted">(pour comparer)</span></summary>' : '<div class="card"><h2>Selon votre bac</h2>'}
    ${lead}
    ${lead ? `<details class="more-card"><summary>Les chiffres de chaque voie de bac, pour comparer</summary>${voiesBlock}</details>` : voiesBlock}
    ${own.html}
    ${own.hasBg
    // the formation's own report already gives the student's figure: the national group detail is folded (2026-11-23, phone
    // page length, red team X7), never removed
    ? `<details class="more-card"><summary>Le même détail pour tout le groupe de formations, en France</summary>
    <h3>Par paire de spécialités (bac général) : le groupe de formations, toute la France</h3>${semEst ? estFold(semBlock) : semBlock}${dbl}</details>`
    : myVoie === "bt" || myVoie === "bp"
    // audit 7 round 5 (Yanis, STMG): the bac général pairs (« HGGSP + SES ») sat open on a bac techno student's page: folded, said
    ? `<details class="more-card dbl-bg-fold"><summary>Les paires de spécialités du bac général (autres candidats, pour comparer)</summary>
    <h3>Par paire de spécialités (bac général)</h3>${semEst ? estFold(semBlock) : semBlock}${dbl}</details>`
    : `<h3>Par paire de spécialités (bac général)</h3>${semEst ? estFold(semBlock) : semBlock}${dbl}`}${reoCard_ ? "</details>" : "</div>"}`;
}
// ---- Sprint "Rapports publics": the formation's own report (archived PDF, checked against SIES) ----
const RP_VOIE = { bg: "Bac général", bt: "Bac technologique", bp: "Bac professionnel" };
// the student's row in THIS formation's report: their doublette, else the formation's own "Autres doublettes"
// (twin of rapports.pick)
function pickRapport(rp, dkey) {
  if (!rp || !dkey) return null;
  const { bg: rows = [] } = rp.doublettes || {};      // destructured: redteam_scale S4 watches stage-2 field reads by name
  const mine = rows.find((x) => x.key === dkey);
  if (mine) return { ...mine, source: "doublette" };
  if (rows.some((x) => x.key == null && !x.autres)) return null;     // a pair label no rule knows may be the student's (arts)
  const other = rows.find((x) => x.autres);
  return other ? { ...other, source: "autres" } : null;
}
// sprint 20: the bac techno / pro student's own row (series and specialties, or bac pro specialty), else the formation's own
// bucket ("Autres doublettes" / "Autres spécialités"); twin of voies.pick_voie
function pickVoie(rp, bac, key) {
  if (!rp || !["bt", "bp"].includes(bac) || !key) return null;
  const rows = (rp.doublettes || {})[bac] || [];
  if (rows.some((x) => x.voie == null && !x.autres)) return null;          // a label no rule knows: never claim the bucket
  const mine = rows.find((x) => x.voie === key);
  if (mine) return { ...mine, source: "voie" };
  const known = (rp.voie_keys || {})[bac];
  if (key !== "autre" && Array.isArray(known) && !known.includes(key)) return null;   // not printed that session (renamed, older)
  const other = rows.find((x) => x.autres);
  return other ? { ...other, source: "autres" } : null;
}
const VOIE_WORD = { bt: "série", bp: "spécialité" };
const RP_CAVEAT = "Part des candidats ayant confirmé ce vœu qui ont été classés assez haut pour recevoir une proposition en phase principale : le taux d'accès de la formation, détaillé par paire de spécialités, calculé à partir des effectifs publiés dans son rapport. Seuls y figurent les candidats scolarisés en terminale en France depuis 2020-2021. Ce sont des résultats passés, pas des chances d'admission.";
// a report SIES has not published the figures of yet (owner's choice: shown, with this mark)
// Codex, PR 295: the next campaign's block (`a_venir`) is chosen like the ministry's own, but never SAID to match its figures
const rpNonRecoupe = (rp) => !!rp && (rp.recoupe === false || rp.a_venir === true);
const rpPending = (rp) => (rpNonRecoupe(rp) ? ` <span class="badge warnb">pas encore recoupé avec les chiffres de ${esc(rp.session)}</span>` : "");
function rapportSource(rp) {
  const d = String(rp.capture || "");
  const when = d.length >= 8 ? `${d.slice(6, 8)}/${d.slice(4, 6)}/${d.slice(0, 4)}` : "";
  const where = rp.source === "live" ? `lu le ${esc(when)} sur la fiche Parcoursup de la formation` : `copie archivée le ${esc(when)} par l'Internet Archive`;
  return `Source : rapport public Parcoursup de la session ${esc(rp.session)} (commission d'examen des vœux de la formation), ${where} : <a href="${esc(rp.archive)}" target="_blank" rel="noopener">voir le rapport ↗</a>. ${rpNonRecoupe(rp) ? `Pas encore recoupé avec les chiffres de ${esc(rp.session)} : le ministère ne les a pas encore publiés ; le rapport sera vérifié dès leur publication.` : "Ses candidats confirmés égalent ceux publiés par le ministère pour cette formation."}`;
}
// Campagne suivante (owner, 2026-12-19): the next campaign's report, read before the ministry publishes that campaign; its rates
// computed EXACTLY as the official ones (candidats classés assez haut ÷ candidats confirmés, phase principale), shown under the
// official card of the latest published campaign. Display only (no zone, prévision or check reads it), no arrow against the
// previous campaign. Red team scripts/redteam_campagne.py.
const CAMPAGNE_METHODE = "Ses taux sont calculés comme les chiffres officiels : candidats classés assez haut pour recevoir une proposition, divisés par les candidats ayant confirmé ce vœu, en phase principale.";
function campagneCard(c, r) {
  if (!c || !isNum(c.taux)) return "";
  const prof = store.get("profile", null), mine = prof && ["bg", "bt", "bp"].includes(prof.serie) ? prof.serie : null;
  const prev = c.precedent && isNum(c.precedent.taux) ? `<p class="small cs-prev">Pour comparer : ${pct(c.precedent.taux)} en ${esc(c.precedent.session)}, chiffre officiel du ministère.</p>` : "";
  const bac = (b) => {
    const x = c.bacs && c.bacs[b];
    if (!x) return "";
    const val = x.masque ? '<span class="muted small">chiffres non publiés par la formation (effectifs trop faibles)</span>'
      : `<strong>${pct(x.taux)}</strong> <span class="muted small">${fmt(x.en_position)} classé${Number(x.en_position) > 1 ? "s" : ""} assez haut sur ${fmt(x.confirmes)} confirmé${Number(x.confirmes) > 1 ? "s" : ""}${x.fragile ? " · peu de candidats : chiffre fragile" : ""}</span>`;
    return `<li class="${b === mine ? "cs-mine" : ""}">${voiePill(b)}${b === mine ? ` <span class="muted small">(${{ bg: "toutes spécialités confondues", bt: "toutes séries confondues", bp: "toutes spécialités confondues" }[b]})</span>` : ""} ${val}</li>`;
  };
  const rows = ["bg", "bt", "bp"].map(bac).join("");
  const method = `<p class="small">Le ministère n'a pas encore publié les chiffres ${esc(c.session)}. Le rapport du jury de cette formation donne déjà ses effectifs. ${esc(CAMPAGNE_METHODE)}</p>`;
  const main = `<div class="cs-main"><div class="muted small">Taux d'accès ${esc(c.session)} (phase principale)</div><div class="big">${pct(c.taux)}</div>
      <div class="muted small">${fmt(c.en_position)} candidat${Number(c.en_position) > 1 ? "s" : ""} classé${Number(c.en_position) > 1 ? "s" : ""} assez haut pour recevoir une proposition, sur ${fmt(c.confirmes)} confirmé${Number(c.confirmes) > 1 ? "s" : ""}${isNum(c.peu) ? " · moins de 20 candidats : chiffre fragile" : ""}</div></div>`;
  const hors = r.nouvelle ? r.session : c.absente;      // sprint 12.4: a formation back after a year the ministry did not publish has no zone either
  const zones = hors ? `Cette formation n'est pas dans les chiffres ${esc(hors)} du ministère : SupCompass ne lui donne pas de zone.` : `Les zones de SupCompass se lisent sur ces chiffres ${esc(c.session)} quand ils existent pour votre profil, sinon sur ceux de ${esc(r.session)}. Un ancien chiffre ne donne pas de vœu de sécurité si le taux de tous les candidats est passé sous ${fmt(ZONE_RULES.securite_access)} %.`;
  const caveat = `<p class="muted small">Résultats passés, pas des chances d'admission.${narrow() ? "" : ` ${zones}`}</p>`;   // AL8: folded on a phone
  const src = `<p class="muted small">${rapportSource(c)}</p>`;
  const perBac = (r, what) => r ? `<h3 class="small">Par bac</h3><ul class="cs-bacs">${r}</ul>${estimTag(`même calcul, pour les candidats ${what} scolarisés en terminale en France`, true)}` : "";
  const head = `<div class="card campagne"><h2>Campagne ${esc(c.session)} · rapport du jury${rpPending(c)}</h2>`;
  // owner, 2026-12-20 (audit AL8, mock-up seen): on a phone the card keeps the rate, its counts, the student's own bac and the caveat;
  // the method, the 2025 comparison, the other bacs and the source fold under one summary (wide screens unchanged)
  if (narrow()) {
    const own = mine ? bac(mine) : "", others = mine ? ["bg", "bt", "bp"].filter((b) => b !== mine).map(bac).join("") : rows;
    const ownHtml = own ? `<ul class="cs-bacs">${own}</ul>${estimTag("même calcul, pour les candidats de votre bac scolarisés en terminale en France", true)}` : "";
    return `${head}${main}${ownHtml}${caveat}<details class="more-card"><summary>${others ? "Les autres bacs, la méthode et la source" : "La méthode et la source"}</summary>${method}<p class="small">${zones}</p>${prev}${perBac(others, "de chaque bac")}${src}</details></div>`;
  }
  return `${head}
    ${method}
    ${main}${prev}
    ${perBac(rows, "de chaque bac")}
    ${caveat}
    ${src}</div>`;
}
// Rule 6 (owner, 2026-12-18): the next campaign's figures per bac as the formation's Parcoursup fiche prints them (bloc « selon
// mon profil », lycéens de terminale, phase principale), quoted with their year under the ministry's latest card. Nothing is
// recomputed; no zone, estimate or check reads them. Red team scripts/redteam_fiche_suivante.py.
const FS_SEUIL = 20;
function ficheSuivanteLine(x) {
  const n = Number(x.candidats), p = Number(x.propositions);
  const who = `${fmt(n)} candidat${n > 1 ? "s" : ""}`;
  const got = x.taux !== null && x.taux !== undefined
    ? `<strong>${esc(String(x.taux))} %</strong> <span class="muted small">${fmt(p)} sur ${who} ${p > 1 ? "ont" : "a"} pu recevoir une proposition</span>`
    : `<span class="small">${p === 1 ? "1 seul" : "Aucun"} candidat sur ${fmt(n)} ${p === 1 ? "a pu recevoir une proposition" : "n'a pu recevoir de proposition"}</span>`;
  return got + (n < FS_SEUIL ? ' <span class="muted small">· moins de 20 candidats : chiffre fragile</span>' : "");
}
function ficheSuivanteCard(f, r) {
  if (!f || !f.bacs || !Object.keys(f.bacs).length) return "";
  const prof = store.get("profile", null), mine = prof && ["bg", "bt", "bp"].includes(prof.serie) && f.bacs[prof.serie] ? prof.serie : null;
  const item = (b) => f.bacs[b] ? `<li class="${mine === b ? "cs-mine" : ""}">${voiePill(b)}${b === mine ? ` <span class="muted small">(${{ bg: "toutes spécialités confondues", bt: "toutes séries confondues", bp: "toutes spécialités confondues" }[b]})</span>` : ""} ${ficheSuivanteLine(f.bacs[b])}</li>` : "";
  const order = mine ? [mine, ...["bg", "bt", "bp"].filter((b) => b !== mine)] : ["bg", "bt", "bp"];
  const yr = esc(f.annee);
  const hors = r.nouvelle ? r.session : f.absente;
  const zones = hors ? `Le ministère n'a pas encore publié ses chiffres ${yr}. Cette formation n'est pas dans ceux de ${esc(hors)} : SupCompass ne lui donne pas de zone.` : `Le ministère n'a pas encore publié ses chiffres ${yr}. Les zones de SupCompass se lisent sur les chiffres ${yr} quand ils existent pour votre profil, sinon sur ceux de ${esc(r.session)}. Un ancien chiffre ne donne pas de vœu de sécurité si le taux de tous les candidats est passé sous ${fmt(ZONE_RULES.securite_access)} %.`;
  const intro = `<p class="small">La fiche Parcoursup de la formation publie déjà les chiffres ${yr} des lycéens de terminale, bac par bac. Ils sont repris tels quels.</p>`;
  const caveat = `<p class="muted small">Ce sont des résultats passés, pas des chances d'admission.${narrow() && mine ? "" : ` ${zones}`}</p>`;   // AL8: folded on a phone
  const link = /^https:\/\//.test(r.fiche_url || "") ? ` : <a href="${esc(r.fiche_url)}" data-cod="${esc(r.cod_aff_form)}" target="_blank" rel="noopener">voir la fiche ↗</a>` : "";
  const src = `<p class="muted small">Source : fiche Parcoursup de la formation, chiffres d'accès « selon mon profil » de ${yr} (lycéens de terminale, phase principale). La fiche fait foi${link}.</p>`;
  const head = `<div class="card campagne fiche-suivante"><h2>Campagne ${yr} · fiche Parcoursup</h2>`;
  if (narrow() && mine) {
    const others = order.slice(1).map(item).join("");
    return `${head}<ul class="cs-bacs">${item(mine)}</ul>${caveat}<details class="more-card"><summary>${others ? "Les autres bacs et la source" : "La source"}</summary>${intro}<p class="small">${zones}</p>${others ? `<ul class="cs-bacs">${others}</ul>` : ""}${src}</details></div>`;
  }
  return `${head}${intro}<ul class="cs-bacs">${order.map(item).join("")}</ul>${caveat}${src}</div>`;
}
function rapportDoublettes(rp, prof) {
  if (!rp || !rp.doublettes) return { html: "", hasBg: false };
  const dkey = profileDkey(prof), mine = pickRapport(rp, dkey);
  const myVoie = ["bg", "bt", "bp"].includes(prof.serie) ? prof.serie : (prof.spe1 ? "bg" : null);
  const vkey = myVoie === "bt" || myVoie === "bp" ? prof.voie || null : null, mineV = pickVoie(rp, myVoie, vkey);
  const blocks = ["bg", "bt", "bp"].map((v) => {
    const rows = rp.doublettes[v] || [];
    if (!rows.length) return (rp.masques || []).includes(v) && (v === "bg" || v !== myVoie) ? `<p class="small">${voiePill(v)} <span class="muted">chiffres non publiés par la formation (effectifs trop faibles)</span></p>` : "";
    return `<div class="scroll"><table class="stack"><tr class="stack-head"><th>${voiePill(v)} ${v === "bp" ? "Spécialité" : "Spécialités"}</th><th class="num">Taux d'accès</th><th class="num">Candidats</th></tr>
      ${rows.map((x) => { const me = v === "bg" && mine && (mine.source === "doublette" ? x.key === dkey : x.autres) && myVoie === "bg";
        const meV = v === myVoie && mineV && (mineV.source === "voie" ? x.voie === vkey : x.autres);
        const tag = me ? (mine.source === "autres" ? "vos deux spécialités en font partie" : "vos deux spécialités")
          : meV ? (mineV.source === "autres" ? `votre ${VOIE_WORD[v]} en fait partie` : "votre bac") : "";
        return `<tr${me || meV ? ' class="dbl-mine"' : ""}><td>${esc(rpRowLabel(x, v))}${tag ? ` <span class="estim">${tag}</span>` : ""}</td>
        <td class="num" data-label="Taux d'accès">${pct1(x.taux)}${x.taux !== null && x.taux !== undefined ? rateBar(x.taux, VOIES[v].color) : ""}</td>
        <td class="num" data-label="Candidats">${fmt(x.en_position)} sur ${fmt(x.confirmes)}</td></tr>`; }).join("")}</table></div>`;
  }).join("");
  if (!blocks) return { html: "", hasBg: false };
  const head = mine && myVoie === "bg" ? `<div class="dbl-est"><p class="small"><strong>${mine.source === "autres" ? "Paires peu fréquentes, dont la vôtre" : "Vos deux spécialités dans cette formation"} : ${pct1(mine.taux)}</strong> <span class="estim">rapport public ${esc(rp.session)}${mine.source === "autres" ? ", ligne « Autres paires de spécialités » de la formation" : ""}</span>${rateBar(mine.taux, "var(--voie-bg)")}</p>
    <p class="muted small">${fmt(mine.en_position)} candidat${Number(mine.en_position) > 1 ? "s" : ""} sur ${fmt(mine.confirmes)} ayant ${mine.source === "autres" ? "une paire de spécialités autre que celles détaillées" : "cette paire de spécialités"} ont été classés assez haut pour recevoir une proposition.${mine.source === "autres" ? " La formation ne détaille que ses paires de spécialités les plus fréquentes : la vôtre est comptée avec les autres." : ""}</p></div>` : "";
  const voieRows = vkey !== null || myVoie === "bt" || myVoie === "bp" ? (rp.doublettes[myVoie] || []) : [];
  const headV = !(myVoie === "bt" || myVoie === "bp") ? ""
    : mineV ? `<div class="dbl-est"><p class="small"><strong>Votre bac dans cette formation : ${pct1(mineV.taux)}</strong> <span class="estim">rapport public ${esc(rp.session)}, candidats « ${esc(rpRowLabel(mineV, myVoie))} »${mineV.source === "autres" ? " de la formation" : ""}</span>${rateBar(mineV.taux, VOIES[myVoie].color)}</p>
    <p class="muted small">${fmt(mineV.en_position)} candidat${Number(mineV.en_position) > 1 ? "s" : ""} sur ${fmt(mineV.confirmes)} ${mineV.source === "autres" ? `dont la ${VOIE_WORD[myVoie]} n'est pas détaillée` : `de votre ${VOIE_WORD[myVoie]}`} ont été classés assez haut pour recevoir une proposition.${mineV.source === "autres" ? ` La formation ne détaille que ses ${VOIE_WORD[myVoie]}s les plus fréquentes : la vôtre est comptée avec les autres.` : ""}</p></div>`
    : (rp.masques || []).includes(myVoie) ? `<p class="small">Pour le ${myVoie === "bt" ? "bac technologique" : "bac professionnel"}, la formation n'a pas publié son tableau (effectifs trop faibles) : pas de ligne pour vous dans ce rapport.</p>`
    : voieRows.length && !vkey ? `<p class="small"><a href="#/profil">Indiquez votre ${myVoie === "bt" ? "série et vos spécialités" : "spécialité de bac pro"}</a> pour voir le chiffre de votre bac.</p>`
    : voieRows.length ? `<p class="small">Votre ${VOIE_WORD[myVoie]} n'apparaît pas dans les rapports de la session ${esc(rp.session)} : pas de ligne comparable dans ce rapport.</p>` : "";
  const { bg: bgRows = [] } = rp.doublettes;
  // owner, 2026-12-04 (phone-light version): on a phone the report's tables fold under one summary; the student's own line
  // (head, headV) stays in sight
  const all = `${blocks}<p class="muted small">${RP_CAVEAT}</p><p class="muted small">${rapportSource(rp)}</p>`;
  return { hasBg: !!bgRows.length, html: `<h3>Dans cette formation, par paire de spécialités, série ou spécialité (rapport public ${esc(rp.session)})${rpPending(rp)}</h3>${head}${headV}${narrow() ? `<details class="more-card"><summary>Toutes les lignes du rapport de cette formation</summary>${all}</details>` : all}` };
}
// what the jury looks at: its criteria with the published importance, the specialties it takes into account, the options it
// names (quoted, never interpreted), eliminating criteria, method and advice; every text is the jury's own, escaped
// journey.SPECIALTIES, the labels the reports print in their list of specialties taken into account (red team checks equality)
// PR 3 of the audit (2026-11-23): what a student reads never shows a raw code or a report's internal label.
// The specialty codes by their short names (the vocabulary's `short`, red team LA9 checks the two agree); a report's printed
// bucket « Autres doublettes » reads « Autres paires de spécialités » (Q4: no « doublette »), and bac techno STMG's « Msgn/ X »
// (Management, sciences de gestion et numérique, enseignement X) reads « Management (X) ». Display only: every rule reads the keys.
const SPE_SHORT = {"MATHS": "Mathématiques", "PC": "Physique-Chimie", "SVT": "SVT", "SES": "SES", "HGGSP": "HGGSP", "LLCER": "LLCER", "HLP": "HLP", "NSI": "NSI", "SI": "Sciences de l'ingénieur", "LLCA": "LLCA", "EPPCS": "EPPCS", "ART": "Arts", "BIOECO": "Biologie-écologie"};
const speName = (c) => SPE_SHORT[c] || String(c ?? "");
// Audit 7 (Léa): a pair line « Mathématiques Spécialité & Sciences Economiques et Sociales Spécialité » is printed with the short names
// the profile uses (« Mathématiques + SES »): each side, accents, case, punctuation and the word « Spécialité » off, is looked up in
// the short names of the 12 specialties (journey.SPECIALTIES -> SPECIALTY_SHORT, red team RT4); any other side only loses its
// « Spécialité » word. Self-contained and on ONE line (red teams read it by its line); display only, rules read the keys. Twin: seo.rp_label.
// audit 8 (second pass): a bac techno / pro table's « Autres doublettes » line is the other series / specialties, never « paires »
const rpLabel = (x, serie) => { const s = String(x ?? "").replace(/''/g, "'").replace(/^Autres doublettes$/i, serie === "bt" ? "Autres séries" : serie === "bp" ? "Autres spécialités" : "Autres paires de spécialités").replace(/Msgn\/\s*([^&·]+?)(?=\s*(?:&|·|$))/g, "Management ($1)"); if (!s.includes("&")) return s; const SHORT = { "mathematiques": "Mathématiques", "physique chimie": "Physique-Chimie", "sciences de la vie et de la terre": "SVT", "sciences economiques et sociales": "SES", "histoire geographie geopolitique et sciences politiques": "HGGSP", "langues litteratures et cultures etrangeres et regionales": "LLCER", "humanites litterature et philosophie": "HLP", "numerique et sciences informatiques": "NSI", "sciences de l ingenieur et sciences physiques": "Sciences de l'ingénieur", "litterature et langues et cultures de l antiquite": "LLCA", "education physique pratiques et culture sportives": "EPPCS", "biologie ecologie": "Biologie-écologie" }; const key = (p) => p.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\bspecialite\b/g, "").replace(/[^a-z0-9]+/g, " ").trim(); return s.split("&").map((p) => { const t = p.trim(); return SHORT[key(t)] || t.replace(/\s+Spécialité$/, "").replace(/(\S)- /g, "$1-"); }).join(" + "); };
// audit 8 third pass (Yanis): a bac techno row is named by its series first (« STI2D, Ingénierie, innovation… », voies.choices),
// never by its two specialties alone, which read like a bac général pair
// audit 8 fourth pass: META carries no route list, so the series is read from the row's own route key (voies.voie_key:
// « sti2d », « stmg_merc »…), on every page and for every bac
const BT_SERIES = ["STI2D", "STMG", "ST2S", "STL", "STD2A", "STAV", "STHR", "S2TMD"];
const rpRowLabel = (x, serie) => { const k = x && typeof x.voie === "string" ? x.voie.split("_")[0].toUpperCase() : "", c = BT_SERIES.includes(k) ? { label: `${k}, ${rpLabel(x.libelle, "bt").replace(/^Management \((.*)\)$/, "$1")}` } : null; return c ? c.label : rpLabel(x && x.libelle, serie); };
const RP_SPE = {"MATHS": "Mathématiques Spécialité", "PC": "Physique-Chimie Spécialité", "SVT": "Sciences de la vie et de la Terre Spécialité", "SES": "Sciences Economiques et Sociales Spécialité", "HGGSP": "Histoire-Géographie, Géopolitique et Sciences politiques", "LLCER": "Langues, littératures et cultures étrangères et régionales", "HLP": "Humanités, Littérature et Philosophie", "NSI": "Numérique et Sciences Informatiques", "SI": "Sciences de l'ingénieur et sciences physiques", "LLCA": "Littérature et langues et cultures de l'Antiquité", "EPPCS": "Éducation physique, pratiques et culture sportives", "ART": "Art", "BIOECO": "Biologie/Ecologie"};
const RP_IMP = ["Essentiel", "Très important", "Important", "Complémentaire"];
const RP_OPTIONS = { maths_expertes: "Mathématiques expertes", maths_complementaires: "Mathématiques complémentaires", dgemc: "Droit et grands enjeux du monde contemporain",
  langues_anciennes: "Langues anciennes (latin, grec)", lv3: "Troisième langue vivante", option_arts: "Option arts", option_eps: "Option EPS",
  section_euro: "Section européenne ou internationale", certifications: "Certifications" };
const rpText = (t) => esc(t || "").replace(/\n/g, "<br>");
function juryParts(rp) {
  const t = rp.textes, prof = bacProfile() || {};
  const crit = (t.criteres || []).filter((c) => c.critere || c.elements);
  const champs = [...new Set(crit.map((c) => c.champ))];
  const impCls = (i) => { const k = RP_IMP.indexOf(i); return k < 0 ? "" : ` imp${k}`; };
  const critHtml = champs.length ? `<h3>Ses critères et leur importance</h3><div class="scroll"><table class="stack"><tr class="stack-head"><th>Critère</th><th>Ce qui est regardé</th><th>Importance</th></tr>
    ${champs.map((ch) => `<tr class="rp-champ"><td colspan="3"><strong>${esc(ch)}</strong></td></tr>${crit.filter((c) => c.champ === ch).map((c) => `<tr><td data-label="Critère">${esc(c.critere)}</td><td data-label="Ce qui est regardé">${esc(c.elements)}</td><td data-label="Importance">${c.importance ? `<span class="rp-imp${impCls(c.importance)}">${esc(c.importance)}</span>` : ""}</td></tr>`).join("")}`).join("")}
    </table></div>` : "";
  const eds = t.eds || {};
  const mySpe = [prof.spe1, prof.spe2].filter((x) => typeof x === "string" && RP_SPE[x]).map((x) => RP_SPE[x].toLowerCase());
  const edsList = Object.entries(eds.liste || {}).map(([serie, items]) => `<p class="small"><strong>${esc(serie)}</strong> : ${items.map((x) => {
    return mySpe.includes(String(x).toLowerCase()) ? `<mark>${esc(rpLabel(x))}</mark>` : esc(rpLabel(x)); }).join(" · ")}</p>`).join("");
  const edsHtml = eds.pris_en_compte ? `<h3>Les spécialités de terminale</h3>
    <p class="small">La commission dit ${/^oui/i.test(eds.pris_en_compte) ? "<strong>prendre en compte</strong>" : "<strong>ne pas prendre en compte</strong>"} les enseignements de spécialité.${eds.poids ? ` Le poids des résultats dans certaines spécialités, d'après la commission : « ${esc(eds.poids.replace(/\.$/, ""))} ».` : ""}</p>${edsList}` : "";
  const opts = t.options_citees || {};
  const me = prof.maths_expertes && (prof.spe1 === "MATHS" || prof.spe2 === "MATHS");
  const optHtml = Object.keys(opts).length || me ? `<h3>Options et parcours cités par le jury</h3>
    ${me ? `<p class="small">Vous suivez <strong>Mathématiques expertes</strong> : ${opts.maths_expertes ? "le rapport de cette formation la cite (voir ci-dessous)." : "le rapport de cette formation ne la cite pas. Cela ne veut pas dire qu'elle ne compte pas : regardez les attendus de la fiche Parcoursup."}</p>` : ""}
    ${Object.entries(opts).map(([k, quotes]) => `<p class="small"><strong>${esc(RP_OPTIONS[k] || k)}</strong></p>${quotes.map((q) => `<blockquote class="rp-quote">« ${esc(q)} »</blockquote>`).join("")}`).join("")}` : "";
  const fold = (title, txt) => (txt ? `<details class="dip"><summary>${title}</summary><p class="small">${rpText(txt)}</p></details>` : "");
  return { critHtml, edsHtml, optHtml, elim: fold("Critères éliminatoires", t.eliminatoires), modal: fold("Comment les dossiers ont été examinés", t.modalites),
    algo: fold("Traitement algorithmique", t.algorithme), conseils: fold("Les conseils du jury pour la prochaine session", t.conseils) };
}
function juryCard(rp) {
  if (!rp || !rp.textes) return "";
  const P = juryParts(rp);
  return `<div class="card"><h2>Ce que regarde le jury · rapport public ${esc(rp.session)}${rpPending(rp)}</h2>
    <p class="small">Ce que la commission d'examen des vœux de cette formation a écrit elle-même dans son rapport public, repris tel quel.${rp.concours ? " Ce rapport est commun à plusieurs formations d'un même concours." : ""}</p>
    ${P.critHtml}${P.edsHtml}${P.optHtml}
    ${P.elim}${P.modal}${P.algo}${P.conseils}
    <p class="muted small">Les critères et leur importance sont ceux que la formation a publiés ; ils peuvent changer d'une session à l'autre. Ils décrivent l'examen des dossiers, pas des chances d'admission.</p>
    <p class="muted small">${rapportSource(rp)}</p></div>`;
}
// owner's request (2026-11-13): the evaluation grid and the expected skills the LIVE Parcoursup fiche publishes for its own
// campaign (grilles.py): the weight of each field (global view), each criterion with what is read and its importance (detailed
// view), the national and the formation's own expectations, the advice. Published values, verbatim and escaped; never a score
// or a chance; the fiche fait foi.
const GR_IMP = { 4: "Essentiel", 3: "Très important", 2: "Important", 1: "Complémentaire" };
function ficheText(t) {
  const out = [];
  let list = [];
  const flush = () => { if (list.length) { out.push(`<ul class="small gr-list">${list.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`); list = []; } };
  for (const ln of String(t || "").split("\n")) {
    if (/^- /.test(ln)) { list.push(ln.slice(2)); continue; }
    flush();
    if (ln.trim()) out.push(`<p class="small">${esc(ln)}</p>`);
  }
  flush();
  return out.join("");
}
function grilleImp(n) {
  const lab = GR_IMP[n];
  if (!lab) return "";
  return `<span class="gr-imp"><span class="rp-imp imp${4 - n}">${esc(lab)}</span> <span class="gr-dots" aria-hidden="true">${[1, 2, 3, 4].map((i) => `<i class="${i <= n ? "on" : ""}"></i>`).join("")}</span></span>`;
}
const grilleHas = (g) => !!(g && (g.grille || g.nationaux || g.complementaires || g.info));
function grilleParts(g) {
  const lu = g.lu_le ? new Date(`${g.lu_le}T12:00:00Z`).toLocaleDateString("fr-FR") : null;
  const camp = g.session ? ` pour la campagne ${esc(g.session)}` : "";
  const champs = g.grille ? g.champs || [] : [];
  const global = champs.length ? `<h3>Vue d'ensemble : le poids de chaque partie du dossier</h3>
    <ul class="gr-global">${champs.map((c) => `<li><span class="gr-lab">${esc(c.champ)}</span>${rateBar(c.poids, "var(--ink)")}<strong class="num">${fmt(c.poids)} %</strong></li>`).join("")}</ul>
    <p class="muted small">Les parts additionnées font 100 %. C'est la formation qui les a fixées.</p>` : "";
  const detail = champs.length ? `<h3>Vue détaillée : les critères et leur importance</h3>
    ${champs.map((c) => `<details class="dip gr-champ"><summary><span><strong>${esc(c.champ)}</strong> · ${fmt(c.poids)} % · ${fmt(c.criteres.length)} critère${c.criteres.length > 1 ? "s" : ""}</span></summary>
      <div class="scroll"><table class="stack"><tr class="stack-head"><th>Critère</th><th>Ce qui est regardé</th><th>Importance</th></tr>
      ${c.criteres.map((k) => `<tr><td data-label="Critère">${esc(k.critere)}</td><td data-label="Ce qui est regardé">${esc(k.elements || "")}</td><td data-label="Importance">${grilleImp(k.importance)}</td></tr>`).join("")}
      </table></div></details>`).join("")}
    <p class="muted small">L'importance va de « Complémentaire » (1 sur 4) à « Essentiel » (4 sur 4), comme sur la fiche.</p>` : "";
  const fold = (title, t, open) => (t ? `<details class="dip gr-txt"${open ? " open" : ""}><summary>${title}</summary>${ficheText(t)}</details>` : "");
  return { camp, champs, info: g.info ? `<div class="gr-info">${ficheText(g.info)}</div>` : "", global, detail,
    attendus: `${fold("Les attendus nationaux", g.nationaux, !champs.length)}${fold("Les attendus de cette formation", g.complementaires, false)}`,
    conseils: fold("Les conseils de la formation", g.conseils, false),
    source: `Lu${lu ? ` le ${esc(lu)}` : ""} sur ${g.url ? `<a href="${esc(g.url)}" target="_blank" rel="noopener">la fiche Parcoursup ↗</a>` : "la fiche Parcoursup"}.` };
}
// lot N part 2 (owner 2026-12-18): after the map's switch, a grid read on the previous campaign's fiche is said, never shown as current
function grilleAncienne(g) {
  return Number.isInteger(g.session) && Number.isInteger(g.campagne_ouverte) && g.session < g.campagne_ouverte
    ? `<p class="warn small gr-ancienne">Cette grille vient de la fiche ${esc(g.session)}. La fiche ${esc(g.campagne_ouverte)} de la formation n'a pas encore été relue par SupCompass : la grille a pu changer. Vérifiez sur ${g.url ? `<a href="${esc(g.url)}" target="_blank" rel="noopener">la fiche Parcoursup ↗</a>` : "la fiche Parcoursup"}.</p>` : "";
}
function grilleCard(g) {
  if (!grilleHas(g)) return "";
  const P = grilleParts(g);
  return `<div class="card gr-card"><h2>Comment votre dossier sera examiné · fiche Parcoursup${g.session ? ` ${esc(g.session)}` : ""}</h2>
    <p class="small">Voici ce que la formation publie sur sa fiche Parcoursup${P.camp}, repris tel quel.${g.grille ? "" : " Elle ne publie pas de grille d'examen."}</p>
    ${grilleAncienne(g)}
    ${P.info}${P.global}${P.detail}
    ${P.attendus}${P.conseils}
    <p class="muted small">La grille peut changer d'une campagne à l'autre : la fiche Parcoursup fait foi. Elle décrit l'examen des dossiers, pas des chances d'admission.</p>
    <p class="muted small">${P.source}</p></div>`;
}
// owner, 2026-12-19 (« Affiche les critères de classement sur la fiche formation, dans l'onglet ce que le jury attend ») : what the
// commission of this formation published on how it RANKED the files of its last campaign (criteres.py), one description per bac;
// the student's bac first, the others in a list. Published values as printed: coefficients « X sur Y », never turned into a
// percentage, a score or a chance; a ranked file is not an admitted one. The fiche of the coming campaign prevails.
const CR_GROUPE_AIDE = { notes: "vos notes de bulletins et des épreuves du bac", qualitatif: "des notes données par les examinateurs de la commission en lisant votre dossier",
  fiche_avenir: "remplie par votre lycée : l'avis de vos professeurs et du chef d'établissement" };
// a subject is the student's specialty only by its full name: « Mathématiques » (every pupil's) is not « Mathématiques Spécialité »
const crNorm = (t) => String(t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z]+/g, " ").trim();
function crPick(classes, prof) {
  const has = (c) => classes.findIndex((x) => x.classe === c);
  if (prof && prof.serie === "bg" && has("Generale") >= 0) return has("Generale");
  if (prof && prof.serie === "bt") {
    const k = typeof prof.voie === "string" ? prof.voie.split("_")[0].toUpperCase() : "";
    if (has(k) >= 0) return has(k);
    const any = classes.findIndex((x) => BT_SERIES.includes(x.classe));
    if (any >= 0) return any;
  }
  if (prof && prof.serie === "bp" && has("P") >= 0) return has("P");
  const all = has("");
  return all >= 0 ? all : Math.max(0, has("Generale"));
}
function crMySpe(m) {
  const prof = bacProfile() || {};
  if (prof.serie !== "bg") return false;
  const n = crNorm(m.matiere);
  return [prof.spe1, prof.spe2].some((k) => typeof k === "string" && RP_SPE[k] && n && n === crNorm(RP_SPE[k]));
}
const CR_SRC = { "Bulletins de première": "Première", "Bulletins de terminale": "Terminale", "Épreuves du bac": "Bac" };
function crSubjects(e) {
  const ms = e.matieres || [];
  if (!ms.length) return "";
  // one line per subject (its sources side by side), the heaviest first, ties in the printed order
  const by = new Map();
  ms.forEach((m, k) => { const x = by.get(m.matiere) || { matiere: m.matiere, k, max: 0, src: [] }; x.src.push(m); x.max = Math.max(x.max, m.coef || 0); by.set(m.matiere, x); });
  const rows = [...by.values()].sort((a, b) => b.max - a.max || a.k - b.k);
  const coefs = [...new Set(ms.map((m) => m.coef))], more = Math.max(...coefs);
  const top = coefs.length > 1 ? rows.filter((x) => x.max === more).map((x) => x.matiere) : [];
  const mine = rows.filter(crMySpe);
  return `<details class="dip cr-mat"><summary>Les matières de « ${esc(e.nom)} » (${fmt(rows.length)})${top.length ? ` · comptent le plus : ${top.slice(0, 3).map(esc).join(", ")}${top.length > 3 ? "…" : ""}` : coefs.length === 1 ? " · toutes au même coefficient" : ""}</summary>
    ${mine.length ? `<p class="small"><mark>Vos spécialités</mark> sont dans la liste : ${mine.map((x) => esc(x.matiere)).join(", ")}.</p>` : ""}
    <ul class="cr-mat-list">${rows.map((x) => `<li${crMySpe(x) ? ' class="cr-mine"' : ""}><span class="cr-mat-nom">${crMySpe(x) ? `<mark>${esc(x.matiere)}</mark>` : esc(x.matiere)}</span><span class="cr-mat-src">${x.src.map((m) => `${esc(CR_SRC[m.source] || m.source)} : <strong>${fmt(m.coef, 2)}</strong>`).join(" · ")}</span></li>`).join("")}</ul>
    <p class="muted small">Première et Terminale : les notes des bulletins ; Bac : les épreuves du bac. Le chiffre est le coefficient de la matière, qui compte à l'intérieur de « ${esc(e.nom)} » seulement.</p></details>`;
}
function crFicheAvenir(fa) {
  if (fa === null || fa === undefined) return "";
  if (!fa.length) return `<p class="small">La Fiche Avenir n'a pas été prise en compte pour ce bac.</p>`;
  return `<details class="dip"><summary>Ce qui compte dans la Fiche Avenir</summary><div class="scroll"><table class="stack"><tr class="stack-head"><th>Élément</th><th class="num">Coefficient</th><th>Points selon l'appréciation</th></tr>
    ${fa.map((x) => `<tr><td data-label="Élément">${esc(x.label)}</td><td class="num" data-label="Coefficient">${x.pris ? fmt(x.coef, 2) : "non pris en compte"}</td><td data-label="Points selon l'appréciation">${x.pris && x.valeurs && x.valeurs.length ? x.valeurs.map((v) => fmt(v, 2)).join(" · ") : "—"}</td></tr>`).join("")}
    </table></div><p class="muted small">Les points vont de la meilleure appréciation de votre lycée à la moins bonne, comme le document les donne.</p></details>`;
}
function crBilan(b, session) {
  if (!b || !isNum(b.traites)) return "";
  const seuil = isNum(b.seuil) && b.seuil > 0 ? ` La commission a classé les dossiers dont la note globale dépassait ${fmt(b.seuil, 3)}.` : "";
  return `<h3>Le bilan ${esc(session)} pour ce bac</h3><p class="small">${fmt(b.traites)} dossier${b.traites > 1 ? "s" : ""} examiné${b.traites > 1 ? "s" : ""}${isNum(b.classes) ? `, ${fmt(b.classes)} classé${b.classes > 1 ? "s" : ""}` : ""}${isNum(b.refuses) ? `, ${fmt(b.refuses)} refusé${b.refuses > 1 ? "s" : ""}` : ""}.${seuil}</p>
    <p class="muted small">Être classé ne veut pas dire recevoir une proposition : cela dépend du rang du dossier et du nombre de places.</p>`;
}
function crClassHtml(x) {
  if (!x) return "";
  if (x.format === "libre") {
    return `<p class="small">Pour ce bac, la formation a décrit ses critères dans un texte : en voici les parties sur ce qui est regardé.</p>
      ${(x.textes || []).map((t) => `<details class="dip gr-txt"${t.section === "02" ? " open" : ""}><summary>${esc(t.titre)}</summary><p class="small">${esc(t.texte)}${t.coupe ? " […] La suite est sur la fiche Parcoursup." : ""}</p></details>`).join("")}`;
  }
  if (x.format !== "oad") return `<p class="small">Le document publié pour ce bac n'a pas pu être lu ici : il est sur la fiche Parcoursup.</p>`;
  const ev = x.evaluations || [];
  if (!ev.length) return `<p class="small">Pour ce bac, la commission n'a pas calculé de note : elle a examiné chaque dossier elle-même.</p>${crBilan(x.bilan, x.session)}`;
  const tot = isNum(x.total) && x.total > 0 ? x.total : ev.reduce((a, e) => a + (e.coef || 0), 0);
  const groups = Object.keys(CR_GROUPE_AIDE).filter((g) => ev.some((e) => e.groupe === g));
  return `<h3>La note globale de chaque dossier</h3>
    <p class="small">La commission a calculé une note globale pour chaque dossier, puis a relu les dossiers pour établir son classement. Plus le coefficient d'un élément est grand, plus il compte.</p>
    ${groups.map((g) => { const es = ev.filter((e) => e.groupe === g), sum = es.reduce((a, e) => a + (e.coef || 0), 0);
      return `<div class="cr-groupe"><p class="small"><strong>${esc(es[0].groupe_label)}</strong> · coefficients ${fmt(sum, 2)} sur ${fmt(tot, 2)} <span class="muted">(${CR_GROUPE_AIDE[g]})</span></p>
      <ul class="gr-global">${es.map((e) => `<li><span class="gr-lab">${esc(e.nom)}</span>${rateBar(100 * (e.coef || 0) / tot, "var(--ink)")}<strong class="num">${fmt(e.coef, 2)}</strong></li>`).join("")}</ul>
      ${es.map((e) => crSubjects(e) + (e.points && e.points.length ? `<details class="dip"><summary>Points ajoutés à « ${esc(e.nom)} »</summary><ul class="small gr-list">${e.points.map((pt) => `<li>${esc(pt)}</li>`).join("")}</ul></details>` : "")).join("")}
      ${g === "fiche_avenir" ? crFicheAvenir(x.fiche_avenir) : ""}</div>`; }).join("")}
    <p class="muted small">Le chiffre à droite est le coefficient de chaque élément, sur un total de ${fmt(tot, 2)}.</p>
    ${crBilan(x.bilan, x.session)}`;
}
function criteresCard(cr, ficheUrl) {
  if (!cr || !Array.isArray(cr.classes) || !cr.classes.length) return "";
  const i = crPick(cr.classes, bacProfile()), x = cr.classes[i];
  const sel = cr.classes.length > 1 ? `<p class="cr-sel"><label>Voir les critères pour : <select data-cr-classe>${cr.classes.map((c, k) => `<option value="${k}"${k === i ? " selected" : ""}>${esc(c.label)}</option>`).join("")}</select></label></p>`
    : `<p class="small">Pour : <strong>${esc(x.label)}</strong>.</p>`;
  const url = /^https:\/\//.test(ficheUrl || "") ? ficheUrl : "";
  return `<div class="card cr-card" id="cr-card"><h2>Comment les dossiers ont été classés en ${esc(cr.session)}</h2>
    <p class="small">La formation a publié comment sa commission a classé les dossiers de la campagne ${esc(cr.session)}, bac par bac : c'est repris ci-dessous tel quel. Les critères peuvent changer pour la campagne suivante : la fiche Parcoursup fait foi.</p>
    ${sel}<div data-cr-body>${crClassHtml(x)}</div>
    <p class="muted small">Ces critères décrivent l'examen des dossiers, pas des chances d'admission.</p>
    <p class="muted small">Source : le descriptif des critères de classement ${esc(cr.session)}, lié à ${url ? `<a href="${esc(url)}" target="_blank" rel="noopener">la fiche Parcoursup ↗<span class="sr-only"> (nouvel onglet)</span></a>` : "la fiche Parcoursup"}.</p></div>`;
}
function bindCriteres(cr) {
  const s = $view.querySelector("[data-cr-classe]");
  if (!s || !cr) return;
  s.onchange = () => { const body = $view.querySelector("[data-cr-body]"); if (body) body.innerHTML = crClassHtml(cr.classes[Number(s.value)]); };
}
// owner, 2026-11-18: ONE card when the formation has both its fiche (the coming campaign) and its jury's report (the past
// session): each subject said once. The fiche comes first and prevails: its grid replaces the report's criteria, its advice the
// report's; the report adds only what the fiche does not publish (specialties taken into account, options cited, eliminating
// criteria, how the files were examined, the algorithm), each part labelled with its session. Texts verbatim and escaped.
// audit 7 round 8 (Sarah, 24, a L2 and a job: « tout est écrit pour un élève de terminale »): outside terminale the jury tab opens on
// what Parcoursup's own file holds for an adult's path, in our words, without a rule of the formation's (the fiche prevails)
const JURY_REO = `<div class="card"><h2>Vous ne sortez pas de terminale</h2><p class="small">Votre dossier Parcoursup comprend aussi votre projet de formation motivé et la rubrique « Activités et centres d'intérêt » : vous pouvez y décrire vos études et vos expériences depuis le bac. Ce que la formation attend est écrit sur sa fiche, qui fait foi. Pour savoir comment elle lit le dossier d'un adulte, contactez-la directement.</p></div>`;
function juryMerged(g, rp) {
  const G = grilleParts(g), R = juryParts(rp), grid = G.champs.length > 0;
  const fiche = `fiche Parcoursup${g.session ? ` ${esc(g.session)}` : ""}`, rapport = `rapport du jury ${esc(rp.session)}`;
  const crit = grid ? `${G.global}${G.detail}${R.critHtml ? `<p class="muted small">Le ${rapport} décrivait aussi ses critères : la grille de la ${fiche}, plus récente, les remplace.</p>` : ""}`
    : R.critHtml ? `${R.critHtml}<p class="muted small">Critères du ${rapport} : la ${fiche} ne publie pas de grille d'examen.</p>` : "";
  const fromReport = R.edsHtml || R.optHtml || R.elim || R.modal || R.algo;
  return `<div class="card gr-card jury-merged"><h2>Comment votre dossier est examiné</h2>
    <p class="small">Deux sources, reprises telles quelles : la <strong>${fiche}</strong>${G.camp}, la plus récente, qui fait foi, et le <strong>${rapport}</strong> de la session passée${rpPending(rp)}. Chaque sujet n'est montré qu'une fois ; quand les deux en parlent, c'est la fiche qui est retenue.${rp.concours ? " Ce rapport est commun à plusieurs formations d'un même concours." : ""}</p>
    ${grilleAncienne(g)}
    ${G.info}${crit}
    ${G.attendus}
    ${fromReport ? `<h3>Ce que le ${rapport} ajoute</h3>${R.edsHtml}${R.optHtml}${R.elim}${R.modal}${R.algo}` : ""}
    ${G.conseils || R.conseils}
    <p class="muted small">Les critères peuvent changer d'une campagne à l'autre : la fiche Parcoursup fait foi. Ils décrivent l'examen des dossiers, pas des chances d'admission.</p>
    <p class="muted small">Fiche : ${G.source}</p><p class="muted small">${rapportSource(rp)}</p></div>`;
}
// owner's request (2026-11-10): no readable jury texts in this formation's own report, so the counts of what the commissions of
// its similar formations published (same diploma, same mention), never their average, never this formation's own criteria
const SEM_CRIT_N = 8;
function semblablesJuryCard(sem, rp) {
  if (!sem || !sem.jury) return "";
  const J = sem.jury, n = J.n, prof = bacProfile() || {};
  const champs = Object.keys(sem.champs || {});
  const cell = (k, i) => `<td class="num" data-label="${esc(i)}">${fmt(J.champs[k][i] || 0)}</td>`;
  const critHtml = `<h3>L'importance donnée à chaque critère</h3><div class="scroll"><table class="stack"><tr class="stack-head"><th>Critère</th>${RP_IMP.map((i) => `<th class="num">${esc(i)}</th>`).join("")}<th class="num">Non noté</th></tr>
    ${champs.map((k) => { const noted = RP_IMP.reduce((a, i) => a + (J.champs[k][i] || 0), 0);
      return `<tr><td>${esc(sem.champs[k])}</td>${RP_IMP.map((i) => cell(k, i)).join("")}<td class="num" data-label="Non noté">${fmt(n - noted)}</td></tr>`; }).join("")}
    </table></div><p class="muted small">Nombre de rapports, sur ${fmt(n)}, qui donnent à ce critère cette importance (la plus haute, quand un rapport en note plusieurs lignes). « Non noté » : le rapport ne note pas ce critère.</p>`;
  const mySpe = [prof.spe1, prof.spe2].filter((x) => typeof x === "string" && RP_SPE[x]).map((x) => RP_SPE[x].toLowerCase());
  const spe = Object.entries(J.eds.generale || {}).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const speLine = ([lab, c]) => `<li>${mySpe.includes(lab.toLowerCase()) ? `<mark>${esc(lab)}</mark>` : esc(lab)} : ${fmt(c)} rapport${c > 1 ? "s" : ""} sur ${fmt(n)}</li>`;
  const others = Object.entries(J.eds.autres || {}).sort((a, b) => a[0].localeCompare(b[0]));
  const edsHtml = `<h3>Les spécialités de terminale</h3>
    <p class="small">${fmt(J.eds.oui)} rapport${J.eds.oui > 1 ? "s" : ""} sur ${fmt(n)} disent prendre en compte les enseignements de spécialité, ${fmt(J.eds.non)} disent ne pas les prendre en compte${J.eds.non_dit ? `, ${fmt(J.eds.non_dit)} ne le disent pas` : ""}.</p>
    ${spe.length ? `<p class="small">Spécialités de la série générale citées :</p><ul class="small sem-list">${spe.slice(0, SEM_CRIT_N).map(speLine).join("")}</ul>
      ${spe.length > SEM_CRIT_N ? `<details class="dip"><summary>Les ${fmt(spe.length - SEM_CRIT_N)} autres spécialités citées</summary><ul class="small sem-list">${spe.slice(SEM_CRIT_N).map(speLine).join("")}</ul></details>` : ""}` : ""}
    ${others.length ? `<details class="dip"><summary>Séries technologiques</summary>${others.map(([serie, items]) => `<p class="small"><strong>${esc(serie)}</strong> : ${Object.entries(items).sort((a, b) => b[1] - a[1]).map(([lab, c]) => `${esc(rpLabel(lab))} (${fmt(c)})`).join(" · ")}</p>`).join("")}</details>` : ""}`;
  const opts = Object.entries(J.options || {}).sort((a, b) => b[1] - a[1]);
  const optHtml = opts.length ? `<h3>Options et parcours cités</h3><ul class="small sem-list">${opts.map(([k, c]) => `<li>${esc(RP_OPTIONS[k] || k)} : citée dans ${fmt(c)} rapport${c > 1 ? "s" : ""} sur ${fmt(n)}</li>`).join("")}</ul>
    <p class="muted small">Une option qu'un rapport ne cite pas peut compter quand même : regardez les attendus de la fiche Parcoursup.</p>` : "";
  const list = sem.formations || [];
  const links = list.length ? `<details class="dip"><summary>Lire les rapports de ces formations (${fmt(list.length)})</summary><ul class="small sem-list">${list.map((f) => `<li><a href="#/f/${esc(f.cod_aff_form)}">${esc(f.etablissement)}</a> · ${esc(f.ville)}${f.academie ? ` (${esc(acadLabel(f.academie))})` : ""}</li>`).join("")}</ul></details>` : "";
  return `<div class="card"><h2>Ce que regardent les jurys de formations semblables <span class="estim">pas le rapport de cette formation</span></h2>
    <p class="small">${rp ? `Le rapport public ${esc(rp.session)} de cette formation ne donne pas de critères lisibles.` : `Cette formation n'a pas de rapport public vérifié pour la session ${esc(sem.session)}.`} Voici ce que disent ${fmt(n)} rapports publics ${esc(sem.session)} de formations du même diplôme et de la même mention (${semName(sem)}), vérifiés avec les chiffres du ministère. Le jury de cette formation peut avoir d'autres attentes : sa fiche Parcoursup fait foi.</p>
    ${critHtml}${edsHtml}${optHtml}${links}
    <p class="muted small">Des comptes de rapports, jamais une moyenne ni une note : ils décrivent l'examen des dossiers dans des formations semblables, pas des chances d'admission.</p></div>`;
}
// the 4-year curves of the evolution page: each route for this formation, the student's doublette in the group
// owner, 2026-11-22: the student's pair, year by year: the formation's OWN report of that campaign (its bac général table: the pair's
// line, else its « Autres » line; a table without either = no point, never an estimate), else the formation page's estimate
// (similar formations first, then the national group). A published figure replaces the estimate THAT year, never beside it.
function pairByYear(rps, years, dk) {
  return years.map((y) => {
    const rp = (rps || []).find((x) => x.session === y);
    if (!dk || !rp || !ownHasBg(rp)) return null;
    const r = pickRapport(rp, dk);
    return r ? { ...r, session: y } : { absent: true, session: y };
  });
}
// owner, 2026-12-27: « Bac techno 2024 : 350 % ». In 2023 and 2024 the ministry publishes, for some formations, more proposals than
// candidates: close to 100 %, the point is drawn at 100 % (doublettes._voies, `cale`); beyond a tenth, no point (`trop`). The sentences
// name the bac and the years
function voiesTrop(series, years) {
  const et = (a) => (a.length > 1 ? `${a.slice(0, -1).join(", ")} et ${a[a.length - 1]}` : `${a[0]}`);
  const dit = (k, suite) => {
    const v = ["bg", "bt", "bp"].map((s) => [s, years.filter((y) => (series[s].trend || []).some((t) => t[k] && t.session === y))]).filter(([, a]) => a.length);
    return v.length ? `<p class="small">${esc(v.map(([s, a]) => `${VOIES[s].label}, ${et(a)}`).join(" ; "))} : ${suite(v.length === 1 && v[0][1].length === 1)}</p>` : "";
  };
  return dit("cale", () => "le ministère publie un peu plus de propositions que de candidats. Nous affichons donc 100 %.")
    + dit("trop", (un) => `le ministère publie plus de propositions que de candidats. Ces chiffres se contredisent : nous n'affichons donc pas ${un ? "ce taux" : "ces taux"}.`);
}
function doubletteCharts(d, years, sem, rps, part) {
  if (!d) return "";
  const at = (trend, k) => years.map((y) => { const r = trend.find((x) => x.session === y); return r ? r[k] : null; });
  const bp0 = bacProfile(), myRoute = bp0 && bp0.serie;
  const series = ["bg", "bt", "bp"].map((s, i) => ({ name: `${VOIES[s].label}${myRoute === s ? " (votre bac)" : ""}`, color: VOIES[s].color, dash: ["", "6 4", "2 3"][i],
    mine: myRoute === s, tag: myRoute === s ? "votre bac" : "", values: at(d.series[s].trend, "taux"), hollow: at(d.series[s].trend, "candidats").map((c) => (c || 0) < DBL_SEUIL) }));
  let second = "";
  const dk = profileDkey(bp0), g = d.status === "ok" ? d.groupe : null, own = pairByYear(rps, years, dk);
  if (!dk && !(myRoute && myRoute !== "bg") && g) {                 // no pair yet: a short prompt, not a chart of the group alone
    second = `<div class="card"><h2>Vos deux spécialités, année par année</h2><p class="small"><a href="#/profil">Indiquez vos deux spécialités dans «\u00a0Mon profil\u00a0»</a> pour voir, année par année, la part des candidats qui les avaient et ont reçu une proposition ici.</p></div>`;
  } else if ((g || own.some(Boolean)) && !(myRoute && myRoute !== "bg")) {   // pairs of specialties exist for the bac général only
    const lines = g ? [{ name: "Tous les bacheliers généraux du groupe", color: EVO.ref, dash: "4 3", values: at(g.tous.trend, "taux") }] : [];
    const mine = g ? pickDoublette(g, dk) : null;
    // the formation page's estimate, for the years the formation's own report does not cover
    const sEst = estimateSemblable(d.series, sem, dk);
    const est = sEst;                                            // owner, 2026-12-13: no national-ratio estimate (no point those years)
    if (mine) lines.unshift({ name: mine.source === "autres" ? "Autres paires de spécialités, groupe national (estimation)" : `Vos spécialités : ${mine.label}, groupe national`, color: EVO.k2, dash: "6 4", values: at(mine.trend, "taux") });
    const estAt = est ? at(est.trend, "taux") : years.map(() => null);
    const vals = own.map((o, i) => (o ? (o.absent ? null : o.taux) : estAt[i]));
    const marks = own.map((o) => (o && !o.absent ? "pub" : "est"));
    const notes = own.map((o, i) => (o ? (o.absent ? "" : `publié : ${fmt(o.en_position)} classés assez haut pour recevoir une proposition sur ${fmt(o.confirmes)} confirmés${o.source === "autres" ? ", ligne « Autres paires de spécialités » du rapport" : ""}`)
      : estAt[i] != null ? "estimation" : ""));
    const pubYears = own.filter((o) => o && !o.absent).map((o) => o.session), absentYears = own.filter((o) => o && o.absent).map((o) => o.session);
    const yl = (a) => (a.length > 1 ? `${a.slice(0, -1).join(", ")} et ${a[a.length - 1]}` : `${a[0]}`);   // « 2024 et 2025 »
    // sprint A3 (elite red team): an estimate of before the change of calculation starts from the old rate: the student's
    // curve is not joined across it, and the note sits beside the chart, not in the fold
    const cutD = vals.some((v, i) => v != null && marks[i] === "est" && i < ruptureCut(years)) ? ruptureCut(years) : -1;
    if (vals.some((v) => v != null)) {
      lines.unshift({ name: "Vos deux spécialités dans cette formation", color: EVO.k1, dash: "", mine: true, tag: "vous", values: vals, marks, cut: cutD > 0,
        hollow: own.map((o) => !!o && !o.absent && (o.confirmes || 0) < DBL_SEUIL), notes });
    }
    const said = [
      pubYears.length ? `En ${yl(pubYears)} : chiffre du rapport public de la formation. C'est la part de ses candidats confirmés avec vos deux spécialités classés assez haut pour recevoir une proposition. Le rapport ne compte que les élèves de terminale en France.` : "",
      absentYears.length ? `En ${yl(absentYears)}, le rapport de la formation ne détaille pas votre paire ni ses « Autres paires » : pas de point cette année-là.` : "",
      est && vals.some((v, i) => v != null && marks[i] === "est") ? `Les autres années : ${estimTag(`taux d'accès estimé des bacheliers généraux de la formation × ce que donnent vos spécialités dans ${fmt(sEst.n_rapports)} rapports de formations semblables`)}.` : "",
    ].filter(Boolean).map((t) => `<p class="small">${t}</p>`).join("");
    second = `<div class="card"><h2>Vos deux spécialités, année par année</h2><p class="small chart-cap">${!vals.some((v) => v != null) && g ? `Pas de chiffre de cette formation pour vos deux spécialités. Les courbes sont celles du groupe «\u00a0${esc(g.label)}\u00a0», toute la France : part de ceux qui ont reçu une proposition.` : `Cette formation : part des candidats avec vos deux spécialités classés assez haut pour recevoir une proposition.${g ? ` Le groupe «\u00a0${esc(g.label)}\u00a0» (national) : part de ceux qui ont reçu une proposition, une autre mesure.` : ""}`} Des résultats passés, pas une chance.</p>${lineLegend(lines)}${lineChart(years, lines, { cut: cutD })}
      ${cutD > 0 ? ruptureNote(years, RUPT_TAUX, "les estimations d'avant partent de l'ancien taux et ne se comparent pas aux chiffres suivants") : ""}${vals.some((v) => v != null) ? markKey(EVO.k1) : ""}${said ? `<details class="dip"><summary>Comment lire cette courbe</summary>${said}<p class="muted small">${DBL_CAVEAT}</p></details>` : `<p class="muted small">${DBL_CAVEAT}</p>`}</div>`;
  }
  const voies = `<div class="card"><h2>Taux de proposition par voie de bac (cette formation)</h2>${lineLegend(series)}${lineChart(years, series)}${voiesTrop(d.series, years)}
    <p class="muted small">Points creux : moins de ${DBL_SEUIL} candidats de la voie cette année-là. Une voie à peu de candidats est rare, pas fermée. Des taux passés, pas une chance.</p></div>`;
  return part === "paire" ? second : part === "voies" ? voies : voies + second;
}

