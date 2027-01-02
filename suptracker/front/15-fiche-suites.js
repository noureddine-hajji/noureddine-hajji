// ---- Plan B: same programme elsewhere, more accessible for the student's profile -------------
// Rendered in two places: the fiche (#planb card) and, inline, under an ambitious row of
// "Mon parcours" (opts.box, opts.profile, opts.inline, opts.onPin).
const WHY = { zone: "zone plus favorable", acces: "nettement plus accessible" };
let planbSeq = 0;
// audit 8, eighth pass (speed): the formation page asks Plan B BESIDE its fiche (`early`: the same address, computed by the same
// lines, the request only started); the card's own call then takes that answer (one slot, used once): the zone tile of
// L'essentiel no longer waits for the fiche, then Plan B (about 0.8 s on a phone). Nothing else changes: the card, its checks and
// its count are drawn as before, when the card is drawn
let planbEarly = null;
// audit 10, PR 8: a part of a page that could not be read: its sentence and a button that asks for that part again, not the page
const panneHtml = (txt) => `<div class="warn small" role="alert">${esc(txt)} <button type="button" data-panne>Réessayer</button></div>`;
function panneBind(box, again) { const b = box.querySelector("[data-panne]"); if (b) b.onclick = () => { b.disabled = true; again(); }; }
function planbAsk(path, early = false) {
  if (early) { const p = api(path); p.catch(() => null); planbEarly = { path, p }; return p; }
  if (planbEarly && planbEarly.path === path) { const { p } = planbEarly; planbEarly = null; return p; }
  return api(path);
}
async function loadPlanB(cod, opts = {}) {
  const box = opts.box || document.getElementById("planb");
  if (!box && !opts.early) return;
  const includePaid = !!opts.includePaid;
  const p = opts.profile || store.get("profile", null);
  if (isReo(p)) {                                                     // sprint 21: Plan B compares zones, none exists outside terminale
    if (opts.early) return;
    box.innerHTML = `${opts.inline ? "" : '<div class="card"><h2>Plan B</h2>'}<p class="muted small">${REO_NO_ZONE} Le plan B compare des zones : il n'est pas proposé. Comparez plutôt l'accès estimé hors terminale des formations dans « <a href="#/reorientation">Je me réoriente</a> ».</p>${opts.inline ? "" : "</div>"}`;
    return;
  }
  // audit of 2026-12-05 (sprint A1): with no profile the card read a DEFAULT profile (bac général Maths + SES, assez bien) and
  // still said « pour votre profil »: nothing is read for a student who gave no profile, the card says what a profile adds
  // (red team of A1) a stored profile that cannot be read (no series, no mention, a bac général without two distinct
  // specialties) is no profile either: never « Maths + SES, assez bien » in its place
  const pv = p && typeof p === "object" ? vxProfile(p) : null;
  const lisible = !!pv && (p.serie === undefined || p.serie === null || p.serie === pv.serie)   // (an older profile has no series: bac général)
    && (MENTION_CODES.includes(p.mention) || pv.moyenne !== null)
    && (pv.serie !== "bg" || (typeof p.spe1 === "string" && typeof p.spe2 === "string" && !!p.spe1 && !!p.spe2 && p.spe1 !== p.spe2));
  if (!lisible) {
    if (opts.early) return;
    box.innerHTML = opts.inline ? "" : `<div class="card" id="planb-sans-profil"><h2>Plan B : la même filière, plus accessible pour vous ${tip("planb")}</h2>
    <p class="small">Le plan B compare cette formation aux autres formations de la même filière pour <strong>votre</strong> bac et votre mention. Sans profil, il n'y a rien à comparer : aucun plan B n'est affiché.</p>
    <p class="toolbar"><a class="btnlink" href="#/profil">Créer mon profil</a></p></div>`;
    return;
  }
  const prof = p;
  const serie = pv.serie;
  const qs = mentionParams(new URLSearchParams({ serie }), pv);
  if (serie === "bg") { qs.set("spe1", prof.spe1); qs.set("spe2", prof.spe2); }
  else if (voieParam(prof)) qs.set("voie", vxProfile(prof).voie.slice(0, 120));   // audit 8 lot B: the same zones as Mes vœux
  if (prof.academie) qs.set("academie", prof.academie);
  if (includePaid) qs.set("include_paid", "true");
  const pbProf = pv, local = lectureOf(pbProf).g !== null;
  if (local) qs.set("pool", "true");                                  // R6: the candidates, read here with the average kept
  if (opts.early) { qs.set("cod", cod); planbAsk(`/api/planb?${qs}`, true); return; }
  // every request stamps its box: only the latest request made for a box still on the page may
  // fill it (a late answer for formation A, or for a superseded toggle, is dropped)
  const req = String(++planbSeq);
  box.dataset.req = req;
  if (opts.inline) box.innerHTML = `<p class="muted small">Recherche d'un plan B…</p>`;
  let d;
  qs.set("cod", cod);
  try { d = await planbAsk(`/api/planb?${qs}`); if (local) d = planBLocal(d, pbProf, prof.academie || null); } catch (e) {
    if (box.isConnected && box.dataset.req === req) {
      // audit 10, PR 8: a failure is said, with its button; the tiles say it too, never « non publié pour votre profil »
      box.innerHTML = opts.inline ? panneHtml("Plan B indisponible pour le moment.")
        : `<div class="card"><h2>Votre zone et votre plan B</h2>${panneHtml("Votre zone et votre plan B n'ont pas pu être lus.")}</div>`;
      panneBind(box, () => loadPlanB(cod, { ...opts, early: false }));
      if (!opts.inline && p) fillZoneTile(null, true);                 // no zone tile left on "…"
    }
    return;
  }
  if (!box.isConnected || box.dataset.req !== req) return;
  if (!opts.inline && p) fillZoneTile(d.target);
  const who = `${{ bg: "bac général", bt: "bac technologique", bp: "bac professionnel" }[serie]}${serie === "bg" ? ` ${esc(speName(prof.spe1))} + ${esc(speName(prof.spe2))}` : ""}, ${mentionWords(pv)}${prof.academie ? `, académie ${acadDe(prof.academie)}` : ""}`;
  const head = opts.inline
    ? `<h3 class="planb-title">Plan B : la même filière, plus accessible pour vous ${tip("planb")}</h3>`
    : `<h2>Plan B : la même filière, plus accessible pour vous ${tip("planb")}</h2>
    <p class="small muted">Pour votre profil (${who}). <a href="#/profil">Modifier dans « Mon profil »</a>.</p>`;
  const paidToggle = d.hidden_paid || d.include_paid ? `<label class="small"><input type="checkbox" data-pbpaid ${d.include_paid ? "checked" : ""}> Inclure le privé hors contrat / enseignement supérieur privé (frais de scolarité possibles)${d.hidden_paid ? ` · ${fmt(d.hidden_paid)} masqué(s)` : ""}</label>` : "";
  const W = opts.onPin ? voeux.get() : [];
  const paid = paidToggle ? `<div class="toolbar">${paidToggle}</div>` : "";
  let body;
  // « Pourquoi cette zone ? » (2026-12-04): a sécurité read on a small cohort is never « bonne nouvelle »; it is named like its badge,
  // « Vœu de sécurité » and its reliability (global audit 2026-12-20, V6-02: the retired « Sécurité incertaine » was still printed here)
  if (d.status === "deja_accessible" && d.target && d.target.zone === "ouvert") body = `<div class="info">Pour votre profil, l'accès à cette licence est déjà très ouvert : le plan B n'en cherche pas de plus accessible.${serie === "bg" ? planbHors(d.target) : ` Pour votre bac, cela ne suffit pas comme filet : gardez un vœu de sécurité solide dans <a href="#/voeux">Mes vœux</a>.`}</div>`;
  else if (d.status === "deja_accessible") body = d.target && d.target.small_cohort
    ? `<div class="info">Pour votre profil, cette formation est un « ${esc(ZONES.securite.label)} »${fiabiliteOf(d.target) ? `, fiabilité : ${esc(fiabiliteOf(d.target))}` : ""}, mais ${esc(SMALL_COHORT_TXT)}. Le plan B cherche des formations plus accessibles qu'un vœu cible ou ambitieux : il n'en propose pas ici.</div>`
    : `<div class="info">Bonne nouvelle : pour votre profil, cette formation est déjà un vœu de sécurité.</div>`;
  else if (d.status === "hors_carte") body = `<p class="small">Cette formation est absente de la carte Parcoursup ${esc(d.target.hors_carte)} : elle n'a ni zone ni plan B. <a href="#/carte">Chercher une autre formation sur la carte</a>.</p>`;
  else if (d.status === "non_disponible") body = `<p class="muted small">Plan B indisponible : ${esc(d.reason)}.</p>`;
  else if (!d.alternatives.length) body = `<p class="muted small">Aucune formation de la même filière n'est plus accessible pour votre profil d'après les données ${yearsSpan()}.</p>`;
  else {
    // audit 7 round 2 (Yanis): stacked on a phone, every figure named (the estimate said as such, never a bare « 97 % »)
    // audit 8 (Yanis, Inès): the rate printed is the one the zone was read on (tauxZone, its source under the badge), never the
    // older route estimate the row still carries in taux_acces_ens; the position is Mes vœux's and Compléter's (vxPos + cartePosFigure)
    const pbRateHead = "Taux retenu pour la zone";
    // lisible2 RL2: a bac techno / pro rate with no published source is the route's estimate: said on its row (estimTag)
    const pbEstim = (a) => (serie !== "bg" && !(a.taux_zone_source && zonePublie(a.taux_zone_source)) ? estimTag("", true, true) : "");
    const pbPosHead = local ? "Admis sous votre moyenne" : "Admis avec votre mention ou moins";
    const pbHead = `<tr class="stack-head"><th>Formation</th><th>Zone</th><th class="num">${pbRateHead}</th><th class="num">${pbPosHead}</th><th class="num">Distance de la formation visée</th>${opts.onPin ? '<th><span class="sr-only">Actions</span></th>' : ""}</tr>`;
    const pbRow = (a) => `<tr><td><a href="#/f/${esc(a.cod_aff_form)}">${esc(a.etablissement)}</a><div class="muted small">${esc(a.complement || a.filiere)} · ${esc(a.ville)}${a.academie ? ` (${esc(acadLabel(a.academie))})` : ""}</div>${paidBadge(a)}${offerBadges(a, true)}</td>
      <td data-label="Zone">${zoneBadgeOf(a)}${zoneAxisNote(a)}<div class="muted small">${WHY[a.why] || ""}</div></td>
      <td class="num" data-label="${pbRateHead}">${a.taux_zone_source && isNum(a.taux_zone_source.propositions) ? ficheTxt(a.taux_zone_source) : pct1(tauxZone(a))}${pbEstim(a)}</td>
      <td class="num" data-label="${pbPosHead}">${cartePosFigure(vxPos(a, local), false, serie)}</td>
      <td class="num" data-label="Distance de la formation visée">${a.km != null ? `${fmt(a.km)} km` : "—"}</td>${opts.onPin ? `<td><button type="button" class="small" data-pbpin="${esc(a.cod_aff_form)}">${W.includes(a.cod_aff_form) ? "dans mes vœux" : "ajouter à mes vœux"}</button></td>` : ""}</tr>`;
    // owner, 2026-12-04 (phone-light version), then sprint 9: on a phone the formation page folds the plans B under « Voir les N plans B »
    // (same order, same rows, never removed). An « ambitieux » or a « hors-profil » needs one most: its first plan B stays in view
    const n = d.alternatives.length, table = (l) => `<div class="scroll"><table class="stack">${pbHead}
    ${l.map(pbRow).join("")}</table></div>`;
    const visee = `<p class="small">Formation visée${d.target.complement ? ` (${esc(d.target.complement)})` : ""} : ${zoneBadgeOf(d.target)} · taux retenu pour la zone ${d.target.taux_zone_source ? ficheTxt(d.target.taux_zone_source) : pct1(tauxZone(d.target))}</p>${zoneAxisNote(d.target, null, false, true)}`;
    const reserve = '<p class="muted small">Parts d\'admis des campagnes passées, pas des chances d\'admission. Vérifiez chaque fiche Parcoursup.</p>';
    const vu = ["ambitieux", "hors_profil"].includes(d.target.zone) ? 1 : 0, plie = (titre, html) => `<details class="more-card pb-more"${opts.ouvert ? " open" : ""}><summary>Voir ${titre}</summary>${html}${paid}</details>`;
    body = !narrow() || opts.inline || (vu && n === 1) ? `${visee}${table(d.alternatives)}${reserve}`
      : vu ? `${table(d.alternatives.slice(0, 1))}${reserve}${plie(n > 2 ? `les ${fmt(n - 1)} autres plans B` : "l'autre plan B", visee + table(d.alternatives.slice(1)))}`
      : plie(n > 1 ? `les ${fmt(n)} plans B` : "le plan B", visee + table(d.alternatives) + reserve);
  }
  // owner, 2026-12-04: « Pourquoi cette zone ? » of the formation itself, under the card's heading (the zone tile opens it)
  const why = !opts.inline && p ? zoneWhyHtml(d.target, pbProf, "zone-why") : "";
  box.innerHTML = insec(`${opts.inline ? "" : '<div class="card">'}${head}${why}${body}${body.includes("pb-more") ? "" : paid}${opts.inline ? "" : "</div>"}`);
  const t = box.querySelector("[data-pbpaid]");
  if (t) t.onchange = () => gardeFocus(loadPlanB(cod, { ...opts, box, includePaid: t.checked, ouvert: true }), auClavier(() => box.querySelector("[data-pbpaid]"), () => box.querySelector("h2, h3, [data-panne]")));      // the answer failed, no box: the heading of the message, else its button
  if (opts.onPin) {
    box.querySelectorAll("[data-pbpin]").forEach((el) => {
      el.onclick = () => { const a = d.alternatives.find((x) => x.cod_aff_form === el.dataset.pbpin); if (a) opts.onPin(a); };
    });
  }
}

// ---- B1: success in licence, per university x broad discipline (SIES, not per formation) -----
const SU_KINDS = [["passage", "Passage en L2 en un an", "entrés en L1 en"], ["reussite3", "Licence obtenue en 3 ans", "entrés en L1 en"],
  ["reussite34", "Licence obtenue en 3 ou 4 ans", "entrés en L1 en"]];
const SU_MASK = { ns: "petit effectif, non publié", nd: "non disponible", na: "—", vide: "—", texte: "—", type: "—" };
const SU_DEVENIR = [["taux", "passage en L2", "s-pass"], ["taux_redoublement", "redoublement", "s-red"],
  ["taux_reorientation", "réorientation", "s-reo"], ["taux_sortie", "sortie de l'enseignement supérieur", "s-out"]];
const pc1d = (v) => `${Number(v).toLocaleString("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}`;
const suVal = (row, key) => (row && row[key] != null ? `${pc1d(row[key])}\u00a0%` : row && row.masked && row.masked[key] ? `<span class="muted small">${SU_MASK[row.masked[key]] || "—"}</span>` : "—");
function suBar(row) {
  if (!row || SU_DEVENIR.some(([k]) => row[k] == null)) return "";
  return `<div class="sbar" role="img" aria-label="${SU_DEVENIR.map(([k, l]) => `${l} ${fmt(row[k], 1)} %`).join(", ")}">${SU_DEVENIR.map(([k, l, c]) => `<span class="${c}" style="width:${Math.max(0, Math.min(100, row[k]))}%" title="${l} : ${fmt(row[k], 1)} %"></span>`).join("")}</div>`;
}
// Reliability of one link of the evidence chain (graded server-side by fixed rules: evidence.py)
const FIAB_LABEL = { A: "solide", B: "à nuancer", C: "fragile" };
function fiabBadge(m) {
  if (!m || !m.fiabilite) return '<span class="muted small">—</span>';
  const g = ["A", "B", "C"].includes(m.fiabilite) ? m.fiabilite : "C";
  return `<span class="badge fiab fiab-${g}" title="${esc((m.raisons || []).join(" ; "))}">${g} · ${FIAB_LABEL[g]}</span>`;
}
function successCard(s) {
  if (!s) return "";
  const head = `<h2>Réussite en licence ${tip("success")}</h2>`;
  if (!s.kinds || !Object.keys(s.kinds).length) {
    return `<div class="card">${head}<p class="small muted">${s.etab_label ? `${esc(s.etab_label)} : ` : ""}${esc(s.reason || "non publié")}.</p></div>`;
  }
  const P = s.kinds.passage, N = s.national.passage;
  const small = Object.values(s.kinds).some((k) => k.small);
  const rows = SU_KINDS.map(([k, label, when]) => {
    const u = s.kinds[k], n = s.national[k];
    if (!u && !n) return "";
    const coh = (u || n).cohort;
    const exp = u && u.taux_simule != null && u.va != null
      ? `${pc1d(u.taux_simule)} %<div class="muted small">écart ${u.va > 0 ? "+" : ""}${pc1d(u.va)} pt</div>` : `<span class="muted small">—</span>`;
    return `<tr><td>${label}<div class="muted small">${when} ${esc(coh)}${u && u.inscrits != null ? ` · ${fmt(u.inscrits)} inscrits` : ""}</div><div class="fiab-row">${fiabBadge(u && u.maillon)}</div></td>
      <td class="num"><strong>${suVal(u, "taux")}</strong></td><td class="num">${exp}</td><td class="num">${suVal(n, "taux")}</td></tr>`;
  }).join("");
  const bars = P && suBar(P) ? `<div class="su-devenir"><div class="small">Un an après l'entrée en L1 (inscrits en ${esc(P.cohort)})</div>
      <div class="su-line"><span class="small muted">Université</span>${suBar(P)}</div>
      ${N && suBar(N) ? `<div class="su-line"><span class="small muted">France</span>${suBar(N)}</div>` : ""}
      <div class="legend"><span class="muted">Université :</span>${SU_DEVENIR.map(([k, l, c]) => `<span><i class="${c}"></i>${l} ${pc1d(P[k])} %</span>`).join("")}${N ? `<span class="muted">France : ${SU_DEVENIR.map(([k]) => `${pc1d(N[k])} %`).join(" · ")}</span>` : ""}</div></div>` : "";
  return `<div class="card">${head}
    <p class="small"><strong>${esc(s.etab_label)}</strong> · ${esc(s.discipline_label)}. Chiffres de <strong>tous les nouveaux bacheliers inscrits en L1</strong> de cette grande discipline dans l'université, pas seulement de cette licence.${small ? ' <span class="badge warnb">petit effectif</span>' : ""}</p>
    <div class="scroll"><table><tr><th>Indicateur · fiabilité ${tip("fiabilite")}</th><th class="num">Cette université</th><th class="num">Attendu vu le profil des inscrits ${tip("success")}</th><th class="num">France, même discipline</th></tr>${rows}</table></div>
    ${bars}
    <p class="muted small">Source : SIES (ministère de l'Enseignement supérieur), tableaux par établissement et discipline. Résultats de cohortes passées, pas des chances de réussite ; l'écart au taux attendu ne classe pas les universités.</p></div>`;
}

// ---- Sprint 6: success beyond licence (BUT per university; master per university x discipline) ----
// The student's profile stays in the browser: the page picks the national rows that match it.
const MENTION_ROW = { rattrapage: "passable2", sansmention: "passable1", ab: "ab", b: "b", tb: "tb", tbf: "tb" };   // R5: TBF is counted in "très bien" there
const MENTION_TXT = { passable1: "passable (1er groupe)", passable2: "passable (2nd groupe, rattrapage)", ab: "assez bien", b: "bien", tb: "très bien" };
const SERIE_TXT = { bg: "bac général", bt: "bac technologique", bp: "bac professionnel" };
function profileRows(rows, kind) {
  // kind "but": rows of BUT Tableau 1 (dim serie|mention); kind "chaine": the 2017 L1 cohort (dim bac|mention)
  const p = bacProfile() || {};
  const serie = ["bg", "bt", "bp"].includes(p.serie) ? p.serie : "bg";   // stored profile: never trusted
  const men = MENTION_ROW[vxProfile({ mention: "ab", ...p }).mention] || "ab";
  const sdim = kind === "but" ? "serie" : "bac";
  const pick = (dim, code) => (rows || []).find((r) => r.dim === dim && r.code === code);
  let s = pick(sdim, serie), sLabel = SERIE_TXT[serie], note = "";
  const code = (x) => typeof x === "string" && /^[A-Z]{2,7}$/.test(x);     // journey.SPECIALTIES codes
  if (kind === "but" && serie === "bg") {
    if (code(p.spe1) && code(p.spe2) && p.spe1 !== p.spe2) {
      const d = pick("serie", `bg:${[p.spe1, p.spe2].sort().join("+")}`);
      if (d) { s = d; sLabel = `bac général ${esc(speName(p.spe1))} + ${esc(speName(p.spe2))}`; }
      else note = "vos deux spécialités ne sont pas publiées à part (moins de 1 % des inscrits) : ligne de l'ensemble du bac général";
    }
  }
  return { serie: s, serieLabel: sLabel, mention: pick("mention", men), mentionLabel: `mention ${MENTION_TXT[men]}`,
    ensemble: pick("ensemble", "ensemble"), note };
}
const statusCard = (title, x, more, src) => `<div class="card"><h2>${title}</h2><p class="small muted">${x.etab_label ? `${esc(x.etab_label)} : ` : ""}${esc(x.reason || "non publié")}.</p>${more}
  <p class="muted small">Source : SIES (ministère de l'Enseignement supérieur), Note Flash ${src}. Résultats de cohortes passées, pas des chances de réussite.</p></div>`;
const expCell = (u) => (u && u.taux_simule != null && u.va != null
  ? `${pc1d(u.taux_simule)}\u00a0%<div class="muted small">écart ${u.va > 0 ? "+" : ""}${pc1d(u.va)}\u00a0pt</div>` : `<span class="muted small">—</span>`);
function butCard(b) {
  if (!b) return "";
  const head = `Réussite en BUT ${tip("but")}`;
  const R = b.kinds && b.kinds.reussite3, P = b.kinds && b.kinds.poursuite, NR = b.national.reussite3, NP = b.national.poursuite;
  const pr = profileRows(b.profil, "but");
  const prof = [[pr.serieLabel, pr.serie], [pr.mentionLabel, pr.mention]].filter(([, r]) => r)
    .map(([l, r]) => `<tr><td>${l}</td><td class="num">${suVal(r, "passage2")}</td><td class="num"><strong>${suVal(r, "taux")}</strong></td></tr>`).join("");
  const spe = b.specialite ? `<p class="small">En France, en <strong>${esc(b.specialite.label)}</strong> : <strong>${suVal(b.specialite, "taux")}</strong> des inscrits ont obtenu leur BUT en 3 ans (passage en 2e année : ${suVal(b.specialite, "passage2")} ; entrés en ${esc(b.specialite.cohort)}).</p>` : "";
  const profBox = prof ? `<h3 class="small">Selon le profil de bac, en France (toutes spécialités, entrés en ${esc((pr.serie || pr.mention).cohort)})</h3>
    <div class="scroll"><table><tr><th>Profil</th><th class="num">Passage en 2e année</th><th class="num">BUT en 3 ans</th></tr>${prof}</table></div>
    <p class="muted small">Deux lignes séparées : le ministère ne croise pas la série et la mention.${pr.note ? ` ${esc(pr.note)}.` : ""}</p>` : "";
  if (!R && !P) return statusCard(head, b, `${spe}${profBox}`, "2025-26");
  const rows = [];
  if (R) rows.push(`<tr><td>BUT obtenu en 3 ans<div class="muted small">entrés en ${esc(R.cohort)}${R.inscrits != null ? ` · ${fmt(R.inscrits)} inscrits` : ""}</div><div class="fiab-row">${fiabBadge(R.maillon)}</div></td>
      <td class="num"><strong>${suVal(R, "taux")}</strong></td><td class="num">${expCell(R)}</td><td class="num">${suVal(NR, "taux")}</td></tr>`);
  if (P) rows.push(`<tr><td>Poursuite d'études l'année suivante<div class="muted small">diplômés en 3 ans${P.n_diplomes != null ? ` · ${fmt(P.n_diplomes)} diplômés` : ""}</div><div class="fiab-row">${fiabBadge(P.maillon)}</div></td>
      <td class="num"><strong>${suVal(P, "taux_poursuite")}</strong></td><td class="num"><span class="muted small">—</span></td><td class="num">${suVal(NP, "taux_poursuite")}</td></tr>`);
  const MB = b.masters_but3, mbu = MB && MB.universite;
  const but3 = MB ? `<p class="small">Passerelle vers le master : en ${esc(MB.session)}, ${mbu ? `les masters de l'université ont admis <strong>${fmt(mbu.n_accept_but3)}</strong> titulaires d'un BUT (${pcs(mbu.part_but3)} de leurs admis) ; ` : ""}en France, ${pcs(MB.france.part_but3)} des admis en master venaient d'un BUT (MonMaster).</p>` : "";
  const after = P && P.taux_master != null ? `<p class="small">Après le BUT, parmi les diplômés de l'université : master ${suVal(P, "taux_master")}, école de commerce ${suVal(P, "taux_commerce")}, école d'ingénieurs ${suVal(P, "taux_ingenieur")}${NP ? ` <span class="muted">(France : ${suVal(NP, "taux_master")}, ${suVal(NP, "taux_commerce")}, ${suVal(NP, "taux_ingenieur")})</span>` : ""}.</p>` : "";
  return `<div class="card"><h2>${head}</h2>
    <p class="small"><strong>${esc(b.etab_label)}</strong> · toutes spécialités de BUT. Chiffres de <strong>tous les nouveaux bacheliers inscrits en 1re année de BUT</strong> dans l'université : le ministère ne les publie ni par IUT, ni par spécialité.${R && R.small ? ' <span class="badge warnb">petit effectif</span>' : ""}</p>
    <div class="scroll"><table><tr><th>Indicateur · fiabilité ${tip("fiabilite")}</th><th class="num">Cette université</th><th class="num">Attendu vu le profil des inscrits ${tip("but")}</th><th class="num">France</th></tr>${rows.join("")}</table></div>
    ${after}${but3}${butInsertion(b.insertion)}${spe}${profBox}
    <p class="muted small">Source : SIES (ministère de l'Enseignement supérieur), Note Flash 2025-26. Résultats de cohortes passées, pas des chances de réussite ; l'écart au taux attendu ne classe pas les universités.</p></div>`;
}
const M2_DEVENIR = [["taux", "passage en M2", "s-pass"], ["taux_redoublement", "redoublement en M1", "s-red"],
  ["reo", "réorientation", "s-reo"], ["taux_sortie", "sortie", "s-out"]];
function m2Parts(r) {
  // the four published reorientation shares are added up for the bar (the table keeps them apart)
  const reo = ["taux_reo_univ", "taux_reo_ingenieur", "taux_reo_management", "taux_reo_autres"];
  if (!r || reo.some((k) => r[k] == null) || r.taux == null || r.taux_redoublement == null || r.taux_sortie == null) return null;
  return { taux: r.taux, taux_redoublement: r.taux_redoublement, reo: reo.reduce((a, k) => a + r[k], 0), taux_sortie: r.taux_sortie };
}
function m2Bar(r) {
  const x = m2Parts(r);
  if (!x) return "";
  return `<div class="sbar" role="img" aria-label="${M2_DEVENIR.map(([k, l]) => `${l} ${fmt(x[k], 1)} %`).join(", ")}">${M2_DEVENIR.map(([k, l, c]) => `<span class="${c}" style="width:${Math.max(0, Math.min(100, x[k]))}%" title="${l} : ${fmt(x[k], 1)} %"></span>`).join("")}</div>`;
}
const M_KINDS = [["passage_m2", "Passage en M2 en un an", "entrés en M1 en"], ["reussite23", "Master obtenu en 2 ou 3 ans", "entrés en M1 en"]];
function masterCard(m) {
  if (!m) return "";
  const head = `Et après la licence : le master ${tip("master")}`;
  const pr = profileRows(m.chaine, "chaine");
  const chain = [[pr.serieLabel, pr.serie], [pr.mentionLabel, pr.mention], ["tous les bacheliers", pr.ensemble]].filter(([, r]) => r)
    .map(([l, r]) => `<tr><td>${l}</td><td class="num">${suVal(r, "licence34")}</td><td class="num">${suVal(r, "passage_master")}</td><td class="num"><strong>${suVal(r, "master567")}</strong></td></tr>`).join("");
  const chainBox = chain ? `<h3 class="small">Le parcours complet, en France : bacheliers ${esc((pr.ensemble || pr.serie).cohort)} entrés en L1 ${tip("master")}</h3>
    <div class="scroll"><table><tr><th>Profil</th><th class="num">Licence en 3 ou 4 ans</th><th class="num">Entrée en master</th><th class="num">Master en 5 à 7 ans</th></tr>${chain}</table></div>
    <p class="muted small">Une cohorte suivie de bout en bout (pas une multiplication de taux). Lignes séparées : le ministère ne croise pas le type de bac et la mention.</p>` : "";
  const pl = (m.poursuite_lg || []).filter((r) => r.code === (m.discipline || "toutes")).sort((a, b) => a.cohort - b.cohort);
  const plBox = pl.length ? `<p class="small">En France, ${m.discipline ? `en ${esc(m.discipline_label)}` : "toutes disciplines"}, part des diplômés de licence inscrits en master l'année suivante : ${pl.map((r) => `<span class="nowrap">${esc(r.cohort)} <strong>${suVal(r, "taux")}</strong></span>`).join(" · ")}.</p>` : "";
  if (!m.kinds || !Object.keys(m.kinds).length) return statusCard(head, m, `${plBox}${chainBox}`, "2025-30");
  const rows = M_KINDS.map(([k, label, when]) => {
    const u = m.kinds[k], n = m.national[k];
    if (!u && !n) return "";
    return `<tr><td>${label}<div class="muted small">${when} ${esc((u || n).cohort)}${u && u.inscrits != null ? ` · ${fmt(u.inscrits)} inscrits` : ""}</div><div class="fiab-row">${fiabBadge(u && u.maillon)}</div></td>
      <td class="num"><strong>${suVal(u, "taux")}</strong></td><td class="num">${expCell(u)}</td><td class="num">${suVal(n, "taux")}</td></tr>`;
  }).join("");
  const P = m.kinds.passage_m2, N = m.national.passage_m2, x = m2Parts(P), xn = m2Parts(N);
  const bars = x ? `<div class="su-devenir"><div class="small">Un an après l'entrée en M1 (inscrits en ${esc(P.cohort)})</div>
      <div class="su-line"><span class="small muted">Université</span>${m2Bar(P)}</div>
      ${xn ? `<div class="su-line"><span class="small muted">France</span>${m2Bar(N)}</div>` : ""}
      <div class="legend"><span class="muted">Université :</span>${M2_DEVENIR.map(([k, l, c]) => `<span><i class="${c}"></i>${l} ${pc1d(x[k])} %</span>`).join("")}${xn ? `<span class="muted">France : ${M2_DEVENIR.map(([k]) => `${pc1d(xn[k])} %`).join(" · ")}</span>` : ""}</div></div>` : "";
  return `<div class="card"><h2>${head}</h2>
    <p class="small"><strong>${esc(m.etab_label)}</strong> · ${esc(m.discipline_label)}. Chiffres de <strong>tous les étudiants entrés en M1</strong> de cette grande discipline dans l'université, d'où qu'ils viennent : ce ne sont pas les diplômés de cette licence.${Object.values(m.kinds).some((k) => k.small) ? ' <span class="badge warnb">petit effectif</span>' : ""}</p>
    <div class="scroll"><table><tr><th>Indicateur · fiabilité ${tip("fiabilite")}</th><th class="num">Cette université</th><th class="num">Attendu vu le profil des inscrits ${tip("master")}</th><th class="num">France, même discipline</th></tr>${rows}</table></div>
    ${bars}${plBox}${chainBox}
    <p class="muted small">Source : SIES (ministère de l'Enseignement supérieur), Note Flash 2025-30. Résultats de cohortes passées, pas des chances de réussite ; l'écart au taux attendu ne classe pas les universités.</p></div>`;
}

// ---- Sprint 7: gateways (reorientation after L1, the university's masters on MonMaster) ----
const REO_LINES = [["taux_hors_univ", "hors de l'université", 0], ["taux_sts_app", "BTS en apprentissage", 1], ["taux_sts", "BTS hors apprentissage", 1],
  ["taux_cpge", "classe préparatoire (CPGE)", 1], ["taux_commerce", "école de commerce", 1], ["taux_ingenieur", "école d'ingénieurs", 1],
  ["taux_univ", "à l'université, hors licence", 0], ["taux_but", "BUT", 1], ["taux_infirmier", "diplôme d'État d'infirmier", 1]];
const ORIG_LABEL = { lg3: "L3 de licence générale", but3: "BUT (3e année)", lp3: "licence professionnelle", master: "déjà en master",
  autre: "autre formation", noninscri: "non inscrits l'année d'avant" };
const pcs = (v) => (v == null ? "—" : `${pc1d(v)}\u00a0%`);
function reoTable(r, n) {
  const rows = REO_LINES.map(([k, l, sub]) => `<tr><td${sub ? ' class="sub"' : ""}>${sub ? "dont " : ""}${l}</td><td class="num">${suVal(r, k)}</td><td class="num">${suVal(n, k)}</td></tr>`).join("");
  return `<div class="scroll"><table><tr><th>Sur 100 inscrits en L1 · fiabilité ${tip("fiabilite")}</th><th class="num">Cette université</th><th class="num">France, même discipline</th></tr>
    <tr><td><strong>Se réorientent l'année suivante</strong><div class="muted small">entrés en L1 en ${esc(r.cohort)}${r.inscrits != null ? ` · ${fmt(r.inscrits)} inscrits` : ""}</div><div class="fiab-row">${fiabBadge(r.maillon)}</div></td>
      <td class="num"><strong>${suVal(r, "taux_reorientation")}</strong></td><td class="num">${suVal(n, "taux_reorientation")}</td></tr>${rows}</table></div>
    <p class="muted small">Ce sont des parts des inscrits en L1, pas des réorientés. Le détail publié n'est pas complet : les autres réorientés suivent des formations que le ministère ne détaille pas.</p>`;
}
function mastersBox(p) {
  const m = p.masters, f = p.masters_france;
  if (!m) return `<p class="small muted">MonMaster ne recense pas de master de cette université dans cette grande discipline.</p>`;
  const orig = Object.keys(ORIG_LABEL).filter((o) => m.parts_origine[o] != null && m.origines[o] > 0)
    .map((o) => `<span class="nowrap">${ORIG_LABEL[o]} ${pcs(m.parts_origine[o])}</span>`).join(" · ");
  const ment = (m.mentions || []).map((x) => `<tr><td>${esc(x.mention)}</td><td class="num">${fmt(x.n_can)}</td><td class="num"><strong>${fmt(x.n_accept)}</strong></td><td class="num">${fmt(x.n_accept_etab)}</td></tr>`).join("");
  return `<p class="small">En ${esc(m.session)}, ${fmt(m.n_offres)} formations de master (${fmt(m.n_mentions)} mentions) : <strong>${fmt(m.n_accept)} admis</strong> pour ${fmt(m.n_can)} candidatures (des vœux : une même personne postule à plusieurs masters).</p>
    <p class="small"><strong>${pcs(m.part_etab)}</strong> des admis étaient déjà inscrits dans cette université${f ? ` <span class="muted">(France, même discipline : ${pcs(f.part_etab)})</span>` : ""}. ${fiabBadge(m.maillon)}</p>
    <p class="small">D'où venaient les admis : ${orig}.</p>
    ${ment ? `<div class="scroll"><table><tr><th>Mention (les plus grandes)</th><th class="num">Vœux</th><th class="num">Admis</th><th class="num">Déjà à l'univ.</th></tr>${ment}</table></div>` : ""}
    ${p.meef ? `<p class="small muted">Masters de l'enseignement (MEEF) de l'université, ouverts à toutes les licences : ${fmt(p.meef.n_accept)} admis en ${esc(p.meef.session)}.</p>` : ""}
    <p class="muted small">Parts calculées à partir des effectifs publiés par MonMaster. Ce sont des admis passés, pas des chances d'admission.</p>`;
}
function passerellesCard(p) {
  if (!p) return "";
  const head = `Passerelles : changer de voie, entrer en master ${tip("passerelles")}`;
  if (p.status !== "ok") return statusCard(head, p, "", "2025-29 et MonMaster");
  const r = p.reorientation, n = p.reorientation_france;
  return `<div class="card"><h2>${head}</h2>
    <p class="small"><strong>${esc(p.etab_label)}</strong> · ${esc(p.discipline_label)}. Chiffres de toute la grande discipline dans l'université, pas seulement de cette licence.</p>
    <h3 class="small">Après la L1 : ceux qui changent de voie</h3>
    ${r ? reoTable(r, n) : `<p class="small muted">Non publié pour cette université et cette discipline.</p>`}
    <h3 class="small">Après la licence : les masters de l'université dans cette discipline (MonMaster)</h3>
    ${mastersBox(p)}
    <p class="muted small">Sources : SIES (ministère de l'Enseignement supérieur), Note Flash 2025-29 (réorientations) et MonMaster (candidatures et admissions en master). Résultats passés, pas des chances de réussite ou d'admission.</p></div>`;
}

// ---- Sprint 16: de la licence au master, chaque master côte à côte (MonMaster, InserSup, Onisep, sprints 13-15) ----
// Per master mention of the university in this discipline: admits (people) and vœux, insertion at 18 months among the
// LEAVERS, the jobs of its national Onisep sheet with the RANGES of their ILO score and θ and COUNTS per 2030 reading;
// landmarks only when two ranges are disjoint; never an average, never a single score, never a chance.
const LM_REPERE = {
  ia_plus_bas: "Les métiers visés par ce master sont tous moins exposés à l'IA générative (OIT) que les débouchés directs de la licence.",
  ia_plus_haut: "Les métiers visés par ce master sont tous plus exposés à l'IA générative (OIT) que les débouchés directs de la licence.",
  complementarite_plus_haute: "Les métiers visés par ce master ont tous une complémentarité humaine plus haute que les débouchés directs de la licence.",
  complementarite_plus_basse: "Les métiers visés par ce master ont tous une complémentarité humaine plus basse que les débouchés directs de la licence.",
};
const LM_FIRST = 5;                          // PR T9: masters shown before « Voir les N autres masters »
// audit 7 (Léa): a licence's jobs card lists the licence's OWN Onisep jobs (often a few); the jobs its university's masters lead to
// live in « Réussir et poursuivre ». One line under the jobs and insertion cards counts them (distinct jobs the masters' sheets list) and opens that card.
function lmJobsHint(x) {
  if (!x || x.status !== "ok" || !Array.isArray(x.mentions)) return "";
  const seen = new Map();   // the masters' order (the server's: most admits first), each job once at its first master
  x.mentions.forEach((m) => (m.metiers && Array.isArray(m.metiers.metiers) ? m.metiers.metiers : []).forEach((e) => { if (e && e.id && !seen.has(e.id)) seen.set(e.id, e); }));
  if (!seen.size) return "";
  // audit 7 round 2 (Léa): above the jobs card, so « 3 métiers » with the licence alone is never read as all it leads to;
  // round 3 (Léa): a few of those jobs are NAMED, so the count is not a bare number (examples, never a ranking)
  const ex = [...seen.values()].slice(0, 6).map((e) => `<a href="#/metiers/${esc(e.id)}">${esc(e.nom)}</a>`).join(", ");
  const n = seen.size, nm = x.mentions.length;
  return `<div class="card lm-hint"><p class="small">Les métiers ci-dessous sont ceux de la licence seule. Avec un master de cette université dans la même discipline : <button type="button" class="linkish" data-goto="reussite" data-goto-card="lm-card">${fmt(n)} métier${n > 1 ? "s" : ""} visé${n > 1 ? "s" : ""} par ses ${fmt(nm)} master${nm > 1 ? "s" : ""}</button> (onglet « Réussir et poursuivre »)${n > 1 ? `, par exemple : ${ex}${n > 6 ? "…" : ""}` : `: ${ex}`}.</p></div>`;
}
function licenceMasterCard(x) {
  if (!x) return "";
  const head = `De la licence au master : chaque master côte à côte ${tip("licence_master")}`;
  if (x.status !== "ok") return `<div class="card"><h2>${head}</h2><p class="small muted">${esc(x.reason || "")}</p></div>`;
  const two = (v) => (v === null || v === undefined ? "—" : Number(v).toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
  const span = (lo, hi) => (lo === null || lo === undefined ? "—" : two(lo) === two(hi) ? two(lo) : `${two(lo)} à ${two(hi)}`);
  const c2030 = (c) => {
    if (!c) return "—";
    const parts = [[c.insuffisants, "où les jeunes diplômés ne suffiraient pas à pourvoir les postes"], [c.nombreux, "où les jeunes diplômés seraient nombreux pour les postes"], [c.incertain, "incertains"], [c.non_lu, "sans projection"]]
      .filter(([n]) => n > 0).map(([n, l]) => `${fmt(n)} ${l}`);
    return parts.join(" · ") || "—";
  };
  // PR T9 (owner, 2026-12-03): the 5 masters with the most admits first (the server's order), the others under « Voir les N autres
  // masters »; the AI exposure and human complementarity columns, their landmarks and the licence's own line are folded in « Détail
  // du calcul » (every master, nothing removed), as on the job pages. The 2030 counts stay in the table.
  const row = (m) => {
    const j = m.metiers, ins = m.insertion;
    const jobs = j ? `<details><summary>${fmt(j.n_metiers)} métier${j.n_metiers > 1 ? "s" : ""}</summary><div class="small">${j.metiers.map((e) => `<a href="#/metiers/${esc(e.id)}">${esc(e.nom)}</a>`).join(" · ")}</div></details>${m.onisep && m.onisep.regle === "orthographe" ? '<div class="muted small">fiche Onisep reliée malgré une orthographe différente</div>' : ""}`
      : '<span class="muted">métiers non documentés</span>';
    const emploi = ins ? `${ins.taux_emploi === null || ins.taux_emploi === undefined ? '<span class="muted">taux non publié</span>' : pct(ins.taux_emploi)}<div class="muted small">${fmt(ins.sortants)} sortants${ins.regroupe ? ", promotions regroupées" : ""}</div>` : '<span class="muted">non publié</span>';
    return `<tr><td><strong>${esc(m.mention)}</strong></td><td class="num" data-label="Admis">${fmt(m.n_accept)}<div class="muted small">${fmt(m.n_can)} vœux</div></td>
      <td class="num" data-label="Emploi salarié à 18 mois">${emploi}</td><td data-label="Métiers visés">${jobs}</td>
      <td class="small" data-label="Emploi d'ici 2030">${j ? c2030(j.classes_2030) : "—"}</td></tr>`;
  };
  const iaRow = (m) => {
    const j = m.metiers;
    const rep = (m.reperes || []).map((r) => `<div class="small">${esc(LM_REPERE[r] || "")}</div>`).join("");
    return `<tr><td><strong>${esc(m.mention)}</strong>${rep}</td>
      <td class="num" data-label="IA générative (OIT)">${j ? span(j.ilo_min, j.ilo_max) : "—"}</td>
      <td class="num" data-label="Complémentarité humaine">${j ? span(j.theta_min, j.theta_max) : "—"}</td></tr>`;
  };
  const head5 = `<tr class="lm-head"><th>Master (mention)</th><th class="num">Admis</th><th class="num">Emploi salarié à 18 mois</th><th>Métiers visés</th><th>Emploi d'ici 2030 (nombre de métiers)</th></tr>`;
  const first = x.mentions.slice(0, LM_FIRST), rest = x.mentions.slice(LM_FIRST);
  const lic = x.licence;
  const licLine = lic ? `<p class="small">Débouchés directs de cette licence (fiche Onisep) : ${fmt(lic.n_metiers)} métier${lic.n_metiers > 1 ? "s" : ""}, exposition des tâches à l'IA générative de ${span(lic.ilo_min, lic.ilo_max)}, complémentarité humaine de ${span(lic.theta_min, lic.theta_max)}.</p>` : "";
  return `<div class="card" id="lm-card"><h2>${head}</h2>
    <p class="small"><strong>${esc(x.etab_label)}</strong> · ${esc(x.discipline_label)} · masters de l'université dans cette discipline (MonMaster ${esc(x.session)}).${rest.length ? ` Les ${fmt(LM_FIRST)} masters qui ont le plus d'admis d'abord.` : ""}</p>
    <div class="scroll"><table class="lm">${head5}${first.map(row).join("")}</table></div>
    ${rest.length ? `<details class="lm-more"><summary>${rest.length > 1 ? `Voir les ${fmt(rest.length)} autres masters` : "Voir l'autre master"}</summary><div class="scroll"><table class="lm">${head5}${rest.map(row).join("")}</table></div></details>` : ""}
    <p class="muted small">Admis : des personnes ; vœux : des candidatures additionnées sur les parcours, pas des personnes. Emploi salarié à 18 mois : parmi les diplômés qui ont quitté les études (InserSup, promotion ${esc(x.annee_insertion)}). Les métiers visés sont ceux de la fiche nationale Onisep du master, pas de cette université. Ce sont des résultats passés et des projections, pas des chances d'admission ou d'emploi.</p>
    <details class="more-card"><summary>Détail du calcul : IA générative et complémentarité humaine</summary>
    ${licLine}
    <div class="scroll"><table class="lm"><tr class="lm-head"><th>Master (mention)</th><th class="num">IA générative (OIT)</th><th class="num">Complémentarité humaine</th></tr>${x.mentions.map(iaRow).join("")}</table></div>
    <p class="muted small">Pour les métiers visés, on donne l'écart entre la note la plus basse et la plus haute, jamais une moyenne, et le nombre de métiers selon la projection 2030 ; un métier exposé à l'IA est plus souvent transformé que remplacé, et la complémentarité humaine est une estimation adaptée. Un repère n'apparaît que si les deux écarts ne se chevauchent pas.</p></details>
    <p class="muted small">Sources : ministère de l'Enseignement supérieur (MonMaster, InserSup), Onisep (Idéo, licence ODbL), OIT 2025, O*NET (ministère du Travail des États-Unis), Dares / France Stratégie.</p></div>`;
}

// ---- Prévision n+1: calibrated ranges of every published indicator with a history (never a probability) ----
const PV_GROUPS = [["acces", "Accès et candidats appelés"], ["volumes", "Volumes : vœux, classés, admis"], ["admis", "Profil des admis"]];
const pvVal = (i, v) => (v == null ? "—" : i.kind === "taux" ? `${fmt(v, 1)}\u00a0%` : fmt(v));
const pvRange = (i) => `${pvVal(i, i.lo)} à ${pvVal(i, i.hi)}`;
const pvCov = (i) => (i.coverage == null ? "non testée" : `${fmt(100 * i.coverage, 0)}\u00a0% dans la fourchette en ${i.holdout_year}`);
// audit 8 third pass (owner, 2026-12-14, D3): a forecast of a campaign already over is not shown (prevision.passee)
const PV_PASSEE = (p) => `La campagne ${esc(p.target)} est terminée : sa prévision n'est plus affichée. Ses chiffres officiels sont attendus au printemps ${esc(Number(p.target) + 1)} ; la prévision passera alors à la campagne ${esc(Number(p.target) + 1)}.`;
function pvLine(p, key) {
  if (p && p.passee) return "";
  const i = p && p.indicators.find((x) => x.indicator === key);
  if (!i) return "";
  // lot 1, PR 11: folded under the published figure (testers read « 8 – 39,5 % » beside it as a competing figure); never removed
  return `<details class="pv-fold small"><summary>Prévision ${esc(p.target)}</summary><strong class="nowrap">${pvRange(i)}</strong> ${tip("prevision")}${i.fragile ? ' <span class="muted">(fourchette moins fiable)</span>' : ""}</details>`;
}
function previsionCard(p) {
  if (!p || !p.indicators.length) return "";
  if (p.passee) return `<div class="card"><h2>Prévision ${esc(p.target)}</h2><p class="small">${PV_PASSEE(p)}</p></div>`;
  p.indicators.forEach((i) => { i.holdout_year = i.holdout || p.holdout; });   // sprint A3: the access rate has its own test campaign
  const rupt = p.indicators.find((i) => i.rupture);
  const block = ([g, title], open) => {
    const its = p.indicators.filter((i) => i.group === g);
    if (!its.length) return "";
    const rows = its.map((i) => `<tr><td>${esc(label(i.indicator))}</td><td class="num">${pvVal(i, i.last)}</td>
      <td class="num"><strong class="nowrap">${pvRange(i)}</strong></td>
      <td class="small">${pvCov(i)}${i.fragile ? " · <strong>moins fiable</strong>" : ""}</td></tr>`).join("");
    return `<details ${open ? "open" : ""}><summary><strong>${esc(title)}</strong> (${its.length})</summary><div class="scroll"><table>
      <tr><th>Indicateur</th><th class="num">${esc(p.last_session)} publié</th><th class="num">${esc(p.target)} estimé (fourchette à ${fmt(100 * p.level, 0)}\u00a0%)</th><th>Test sur une campagne non vue</th></tr>${rows}</table></div></details>`;
  };
  return `<div class="card"><h2>Prévision ${esc(p.target)} ${tip("prevision")}</h2><p class="small muted">Ces fourchettes ne remplacent aucun chiffre officiel : quand la fiche Parcoursup ou le ministère publient un chiffre de ${esc(p.target)}, c'est lui qui fait foi.</p>
    <p class="small">Fourchettes estimées pour la campagne ${esc(p.target)} à partir des campagnes passées de cette formation. La méthode a été réglée sur ${esc(p.calibration)} puis testée sur ${esc(p.holdout)} sans l'avoir vue : la dernière colonne dit combien de vraies valeurs ${esc(p.holdout)} sont tombées dans leur fourchette (objectif ${fmt(100 * p.level, 0)}\u00a0%).</p>
    ${PV_GROUPS.map((g) => block(g, false)).join("")}
    ${rupt ? `<p class="small rupt-note"><span class="rupt-mark" aria-hidden="true"></span> Taux d'accès : son calcul a changé en ${esc(rupt.rupture)}. Sa fourchette part du seul taux ${esc(p.last_session)} ; sa largeur a été réglée et testée (sur ${esc(rupt.holdout)}) avant ce changement.${ruptureOf(PART_EN_POSITION) && !p.indicators.some((i) => i.indicator === PART_EN_POSITION) ? " Les parts des bacs parmi les candidats appelés ont changé de calcul en même temps : pas de fourchette pour elles cette année." : ""}</p>` : ""}
    <p class="muted small">Ce sont des estimations, pas des chiffres officiels, et jamais des chances d'admission. Chaque fourchette est calculée séparément. Les petites formations ont des fourchettes plus larges.</p></div>`;
}

// ---- Sprint 8 follow-up: the jobs a diploma leads to (Onisep Idéo, national, by diploma) ----
const ON_ACCES = { direct: "accessible avec ce diplôme", poursuite: "après une poursuite d'études" };
function metiersCard(m) {
  if (!m) return "";
  const head = `Les métiers visés ${tip("metiers")}`;
  if (m.status !== "ok") return `<div class="card"><h2>${head}</h2><p class="small muted">L'Onisep ne publie pas de fiche pour ce diplôme : pas de liste de métiers.</p>${m.cod ? `<p class="small"><a href="#/metiers-apres/${esc(m.cod)}">Chercher des métiers après ce parcours</a></p>` : ""}</div>`;
  const dips = m.diplomes.map((d) => `<a href="${esc(d.url)}" target="_blank" rel="noopener">${esc(d.libelle)}</a>`).join(", ");
  // audit 7 round 3 (Yanis): 26 jobs pushed the insertion figures screens down; past 10, the first 8 stay and the others are
  // folded under a counted summary (never removed)
  const li = m.metiers.map((j) => `<li><a href="${esc(j.url)}" target="_blank" rel="noopener">${esc(j.nom)}</a> <a class="small" href="#/metiers/${esc(j.id)}/${esc(m.cod || "")}" title="Les formations qui préparent à ce métier">formations</a>${j.acces ? ` <span class="muted small">· ${esc(ON_ACCES[j.acces])}${j.acces === "poursuite" && j.niveau_acces_min ? ` (${esc(j.niveau_acces_min)})` : ""}</span>` : ""}</li>`);
  return `<div class="card"><h2>${head}</h2>
    <p class="small">D'après la fiche Onisep du diplôme : ${dips}.${m.diplomes.length > 1 ? " Ce diplôme a plusieurs options ou parcours : métiers de toutes ses fiches." : ""}</p>
    ${li.length <= 10 ? `<ul class="small">${li.join("")}</ul>` : `<ul class="small">${li.slice(0, 8).join("")}</ul><details class="jobs-more"><summary class="small">Voir les ${fmt(li.length - 8)} autres métiers</summary><ul class="small">${li.slice(8).join("")}</ul></details>`}
    <p class="muted small">Liste nationale du diplôme, pas propre à cet établissement. Le niveau d'accès vient de la fiche métier de l'Onisep. Ce n'est pas une promesse d'emploi.</p>
    ${m.cod ? `<p class="small"><a href="#/metiers-apres/${esc(m.cod)}">Voir les embauches de jeunes dans les métiers après ce parcours</a></p>` : ""}
    <p class="muted small">Source : Onisep, Idéo (licence ODbL).</p></div>`;
}

// ---- Sprint 8 follow-up: does the job match the training? (Céreq Génération 2017, national, by highest diploma) ----
const CQ_ROWS = [   // [horizon, indicator, label, denominator]
  ["a6ans", "correspondance_ok", "Emploi en lien avec la formation, 6 ans après", "parmi ceux en emploi, déclaré par eux"],
  ["a3ans", "correspondance_ok", "Emploi en lien avec la formation, 3 ans après", "parmi ceux en emploi, déclaré par eux"],
  ["a3ans", "competence_ok", "Employés à leur niveau de compétence, 3 ans après", "parmi ceux en emploi, déclaré par eux"],
  ["a6ans", "taux_emploi", "En emploi, 6 ans après", "parmi tous les sortants"],
  ["a6ans", "taux_edi", "Emploi à durée indéterminée (CDI, fonctionnaire, à son compte)", "parmi ceux en emploi, 6 ans après"],
  ["a6ans", "pos_cadres", "Cadres", "parmi ceux en emploi, 6 ans après"],
  ["a6ans", "pos_prof_int", "Professions intermédiaires", "parmi ceux en emploi, 6 ans après"],
];
const cqVal = (g, h, k) => {
  const v = g && g.valeurs && g.valeurs[h] ? g.valeurs[h][k] : null;
  return v == null ? '<span class="muted small">—</span>' : k === "revenu_travail" ? `${fmt(v)}\u00a0€` : `${fmt(v)}\u00a0%`;
};
const CQ_RULE = {
  bts_inconnu: "La spécialité de ce BTS (industrielle ou tertiaire) n'est pas connue : chiffres de l'ensemble des bac+2.",
  licence_sans_discipline: "La discipline de cette licence n'est pas connue : chiffres de toutes les licences.",
  cpge_scientifique: "Chiffres des diplômés d'écoles d'ingénieurs, où entrent la plupart des élèves de cette classe.",
  cpge_economique: "Chiffres des diplômés d'écoles de commerce, où entrent la plupart des élèves de cette classe.",
};
// owner, 2026-12-15: the Céreq figures are national, by highest diploma, not this formation's. When the formation publishes its
// OWN insertion figures (Inserjeunes for this BTS here, InserSup for its university's masters or its BUT), the Céreq card is
// FOLDED under its title (one tap opens it, nothing removed); otherwise it stays open, being then the only figure.
function bachelorCard(b) {
  const figure = (d, n) => `<p><strong>${bachelorTaux(d)}</strong> des diplômés à bac + ${fmt(n)} de l'école qui ont arrêté leurs études occupaient un emploi salarié en France 30 mois après leur diplôme.</p>
    <p class="small muted">${esc(d.ecole)}, promotion ${esc(d.promotion)} · ${fmt(d.sortants)} sortants. Tous les diplômes de ce niveau dans l'école. <a href="${esc(d.source)}">Source InserSup</a>.</p>`;
  const d = b.emploi_publie, e = b.emploi_observe;
  const direct = d ? figure(d, b.niveau) : e ? `<p><strong>${obsValue(e)}</strong> en emploi stable ${esc(obsWhen(e))}, pour les sortants de l'école des catégories bac + 3 ou bac + 4 publiées par InserSup (${esc(obsOrigin(e))}).</p>`
    : '<p>Nous n’affichons pas d’estimation d’emploi pour ce bachelor : les enquêtes disponibles décrivent surtout des diplômés à bac + 5.</p><p>Demandez à l’école combien de ses diplômés travaillent, et combien continuent leurs études.</p>';
  const suites = b.poursuites.length ? `<ul>${b.poursuites.map((s) => `<li><a href="${esc(s.url)}">${esc(s.titre)}</a>. ${esc(s.condition)}</li>`).join("")}</ul>` : "";
  const long = b.bac5 ? `${figure(b.bac5, 5)}<p class="small">Ce chiffre porte sur les titulaires d'un diplôme à bac + 5, quelle que soit leur formation d'origine. Il ne mesure pas l'emploi des anciens élèves de ce bachelor.</p>` : "";
  return `<div class="card" id="apres"><h2>Après le bachelor</h2><h3 class="small">Emploi après ce niveau de diplôme</h3>${direct}
    ${long || suites ? `<h3 class="small">Si vous poursuivez vos études et obtenez un diplôme à bac + 5</h3>${long}${suites}` : ""}</div>`;
}

function ownInsertion(d) {
  const x = d && d.insertion, but = d && d.but && d.but.insertion;
  const rateKeys = ["taux_emploi_6", "taux_emploi_12", "taux_emploi_24"];
  const bts = !!(x && Array.isArray(x.rows) && x.rows.some((r) => rateKeys.some((k) => r[k] != null)));
  const masters = !!(x && !x.rows && x.status === "ok" && ((x.masters || []).length || x.total));
  const butOwn = !!(but && (but.specialite || but.total));
  return bts || masters || butOwn;
}
// audit 8 lot L (owner, 2026-12-18, IFSI): « Emploi stable 44 à 68 % » of L'essentiel beside « En emploi 92 % » here read as a
// contradiction: the card says what each counts (who, which jobs, when), never a figure of its own
// whose figure « Emploi stable » is (Codex, PR #250): a licence's or a school's figure covers the whole university or school
const CQ_VS_WHO = {universite: "les sortants de licence de toute l'université", ecole: "les diplômés de toute l'école à ce niveau",
  licence_master: "les sortants de licence et les diplômés de master de l'université"};
function cqVsObs(e) {
  if (!e || !e.stable) return "";
  return `<p class="small cq-vs">Ce tableau ne se compare pas à « Emploi stable » de L'essentiel : ici, tous les emplois des jeunes dont c'est le plus haut diplôme, France entière, 6 ans après ; là, seulement les CDI, fonctionnaires et indépendants, parmi ${CQ_VS_WHO[e.portee] || (e.sortants ? `des étudiants qui ont arrêté leurs études après ${obsApres(e)}` : "d'anciens élèves de cette formation")}, ${esc(obsWhen(e))}.</p>`;
}
function cereqCard(c, folded, obs) {
  if (!c) return "";
  if (folded) {
    const body = cereqCard(c, false, obs);
    return body ? body.replace(/^<div class="card"><h2>([\s\S]*?)<\/h2>/, '<details class="card vx-fold cq-fold"><summary><h2>$1</h2> <span class="small muted">(chiffres nationaux, pour comparer)</span></summary>')
      .replace(/<\/div>$/, "</details>") : "";
  }
  const head = `Le métier correspond-il à la formation ? ${tip("cereq")}`;
  if (c.status !== "ok") {
    return c.regle === "but_absent_de_la_generation_2017" ? `<div class="card"><h2>${head}</h2><p class="small muted">Pas de chiffre : le BUT a été créé en 2021, il n'existait pas pour les jeunes sortis d'études en 2017 qu'interroge le Céreq.</p></div>` : "";
  }
  const cols = [c.groupe, c.suite, c.ensemble].filter(Boolean);
  const note = CQ_RULE[c.regle] ? " " + esc(CQ_RULE[c.regle]) : "";
  const th = cols.map((g, i) => `<th class="num">${i === 0 ? "Ce diplôme" : g === c.suite ? "Si vous poursuivez" : "Tous les sortants"}<div class="muted small">${esc(g.label)}</div></th>`).join("");
  const rows = CQ_ROWS.map(([h, k, l, den]) => `<tr><td>${esc(l)}<div class="muted small">${esc(den)}</div></td>${cols.map((g) => `<td class="num">${cqVal(g, h, k)}</td>`).join("")}</tr>`).join("");
  return `<div class="card"><h2>${head}</h2>
    <p class="small">Jeunes sortis d'études en ${esc(c.generation)} <strong>dont c'est le plus haut diplôme</strong>, France entière, interrogés en ${esc(c.enquetes[3])} et ${esc(c.enquetes[6])} (enquête Génération du Céreq).${note}</p>
    <div class="scroll"><table><tr><th><span class="sr-only">Indicateur</span></th>${th}</tr>${rows}</table></div>
    ${cqVsObs(obs)}
    <p class="muted small">Ce ne sont pas les élèves de cette formation : quelqu'un qui poursuit ses études rejoint un autre groupe. Le lien entre la formation et l'emploi est déclaré par les jeunes en emploi. Ce sont des résultats passés, pas des chances d'emploi. Le revenu est dans la carte « Combien gagnent les diplômés ? ».</p>
    <p class="muted small">Source : Céreq, enquête Génération 2017, chiffres clés par diplôme.</p></div>`;
}

// ---- Sprint 8: insertion (BTS: Inserjeunes, this establishment; licence: InserSup, the university's masters) ----
const H = 18;   // the horizon served: the latest one published for every recent class
const isv = (r, k) => (r && r[k] != null ? `${pc1d(r[k])}\u00a0%` : r && r.masked && r.masked[k] === "nd" ? '<span class="muted small">masqué</span>' : '<span class="muted small">—</span>');
const promoTxt = (r) => (r ? `diplômés ${esc(String(r.promo || "").replace(",", " et "))}${r.pooled ? " (deux promotions réunies : moins de 20 sortants)" : ""}` : "");
function insRow(label, r) {
  if (!r) return "";
  return `<tr><td data-label="Diplômés">${label}<div class="muted small">${promoTxt(r)}${r[`nb_sortants_${H}`] != null ? ` · ${fmt(r[`nb_sortants_${H}`])} sortis des études` : ""}</div>${r.maillon ? `<div class="fiab-row">${fiabBadge(r.maillon)}</div>` : ""}</td>
    <td class="num" data-label="En emploi salarié en France, ${H} mois après"><strong>${isv(r, `tx_sortants_en_emploi_sal_fr_${H}`)}</strong></td><td class="num" data-label="Emploi stable, parmi ceux en emploi salarié">${isv(r, `tx_sortants_en_emploi_stable_${H}`)}</td></tr>`;
}
// audit 7 round 4 (Léa): on a phone the masters' table lost its heads once scrolled (two bare percentages): it is stacked
// (table.stack, every figure cell labelled) and the reliability letters are read in words under it (INS_FIAB)
const INS_HEAD = `<tr class="stack-head"><th>Diplômés · fiabilité ${tip("fiabilite")}</th><th class="num">En emploi salarié en France, ${H} mois après</th><th class="num">Emploi stable, parmi ceux en emploi salarié</th></tr>`;
const INS_FIAB = `<p class="muted small">Fiabilité de chaque ligne : <strong>A · solide</strong> (assez de diplômés, promotion récente), <strong>B · à nuancer</strong> (moins de diplômés, promotion plus ancienne ou établissement relié par son nom), <strong>C · fragile</strong> (très peu de diplômés). Le détail s'affiche en survolant ou en touchant la lettre.</p>`;
const INS_NOTE = `Taux parmi les diplômés qui ont quitté les études (ceux qui continuent ne sont pas comptés). L'emploi stable est une part de ceux qui ont un emploi salarié, pas de tous les diplômés sortis. Emploi salarié en France seulement. Ce sont des résultats de promotions passées, pas des chances d'emploi.`;
// Audit 7 (Yanis): Inserjeunes publishes its labels in lower case without accents (« management commercial operationnel »): the row
// that IS this formation's title (same words once accents, case and punctuation are off; `titre` = the route's fil_lib_voe_acc)
// is printed with the page's own title,
// another one (an option) with a capital; the figures are untouched
const ijKey = (x) => foldText(x).replace(/[^a-z0-9]+/g, " ").trim();
const ijLabel = (lib, titre) => (titre && ijKey(titre) === ijKey(lib) ? String(titre)
  : String(lib || "").charAt(0).toUpperCase() + String(lib || "").slice(1));
function insertionCard(x) {
  if (!x) return "";
  const head = `Insertion professionnelle ${tip("insertion")}`;
  if (x.rows) {                     // BTS (Inserjeunes)
    if (!x.rows.length) return `<div class="card"><h2>${head}</h2><p class="small muted">${esc(x.reason || "non publié")}.</p>
      <p class="muted small">Source : Inserjeunes (ministère de l'Éducation nationale, DEPP).</p></div>`;
    const dupB = {}; x.rows.forEach((r) => { dupB[r.libelle_formation] = (dupB[r.libelle_formation] || 0) + 1; });
    const rows = x.rows.map((r) => `<tr><td>${esc(ijLabel(r.libelle_formation, x.titre))}<div class="muted small">${esc(r.voie)}${dupB[r.libelle_formation] > 1 ? ` · code de formation ${esc(r.code)}` : ""}</div></td>
      <td class="num" data-label="Poursuivent leurs études">${isv(r, "taux_poursuite")}</td><td class="num" data-label="En emploi 6 mois après"><strong>${isv(r, "taux_emploi_6")}</strong></td><td class="num" data-label="En emploi 12 mois après">${isv(r, "taux_emploi_12")}</td><td class="num" data-label="En emploi 24 mois après">${isv(r, "taux_emploi_24")}</td></tr>`).join("");
    return `<div class="card"><h2>${head}</h2>
      <p class="small">Dans <strong>cet établissement</strong>, élèves de dernière année de ce BTS (${esc(String(x.annee || "").replace("cumul", "sortis en"))}).${x.status === "options" ? " Le BTS a plusieurs options, publiées séparément : chacune garde ses propres chiffres." : ""}</p>
      <div class="scroll"><table class="stack"><tr class="stack-head"><th>Formation</th><th class="num">Poursuivent leurs études</th><th class="num">En emploi 6 mois après</th><th class="num">12 mois</th><th class="num">24 mois</th></tr>${rows}</table></div>
      <p class="muted small">Les taux d'emploi portent sur ceux qui ont quitté les études ; la poursuite d'études, sur tous les élèves de dernière année. Emploi salarié en France. Les petits effectifs sont masqués par le ministère, qui ne publie pas les effectifs. Ce sont des résultats passés, pas des chances d'emploi.</p>
      <p class="muted small">Source : Inserjeunes (ministère de l'Éducation nationale, DEPP).</p></div>`;
  }
  if (x.status !== "ok") return `<div class="card"><h2>${head}</h2><p class="small muted">${x.etab_label ? `${esc(x.etab_label)} : ` : ""}${esc(x.reason || "non publié")}.</p></div>`;
  // a diploma published in several parts (sectors, sites) keeps each part, named by its sector
  const twice = (arr, k) => { const c = {}; arr.forEach((r) => { c[r[k]] = (c[r[k]] || 0) + 1; }); return (r) => c[r[k]] > 1; };
  const dupM = twice(x.masters, "libelle");
  const ms = x.masters.slice(0, 10).map((m) => insRow(`Master ${esc(m.libelle)}${dupM(m) ? ` <span class="muted small">(${esc(m.sectdis_lib)})</span>` : ""}`, m)).join("");
  const more = x.masters.length > 10 ? `<p class="muted small">… et ${fmt(x.masters.length - 10)} autres masters de cette discipline.</p>` : "";
  const old = x.anciens ? `<p class="muted small">${fmt(x.anciens)} ancien${x.anciens > 1 ? "s" : ""} diplôme${x.anciens > 1 ? "s" : ""} sans promotion ${esc(x.annee)} (fermé${x.anciens > 1 ? "s" : ""} ou renommé${x.anciens > 1 ? "s" : ""}, par exemple avant une fusion d'universités) non affiché${x.anciens > 1 ? "s" : ""}.</p>` : "";
  const parts = (x.en_parties || []).length ? `<p class="muted small">Publiés en plusieurs parties pour la dernière promotion, donc sans chiffre unique : ${x.en_parties.map((l) => `master ${esc(l)}`).join(", ")}.</p>` : "";
  return `<div class="card"><h2>${head}</h2>
    <p class="small">Après un master de <strong>${esc(x.etab_label)}</strong> en ${esc(x.discipline_label)} : chaque master avec ses propres chiffres (le ministère ne publie pas de taux par discipline).</p>
    <div class="scroll"><table class="stack">${INS_HEAD}${ms}
      ${insRow("<strong>Tous les masters de l'université</strong>", x.total)}${insRow("<strong>Tous les masters, France</strong>", x.france)}</table></div>${INS_FIAB}${more}${parts}${old}
    <p class="muted small">${INS_NOTE}</p>
    <p class="muted small">Source : InserSup (ministère de l'Enseignement supérieur, SIES).</p></div>`;
}
function butInsertion(i) {
  if (!i || !(i.specialite || i.total || i.france)) return "";
  return `<h3 class="small">Insertion après le BUT ${tip("insertion")}</h3><div class="scroll"><table class="stack">${INS_HEAD}
    ${insRow("Cette spécialité dans l'université", i.specialite)}${insRow("Tous les BUT de l'université", i.total)}
    ${insRow("Cette spécialité, France", i.france_specialite)}${insRow("Tous les BUT, France", i.france)}</table></div>${INS_FIAB}
    <p class="muted small">${INS_NOTE} Après un BUT, la plupart des diplômés poursuivent leurs études : ces taux portent sur ceux qui sont partis travailler. Source : InserSup (ministère de l'Enseignement supérieur).</p>`;
}

// ---- PR S1 (owner, 2026-12-01): « Combien gagnent les diplômés ? » — InserSup's three published values (net monthly, full-time
// equivalent, salaried employment in France, 18 months), then the Céreq national median by highest diploma (3 and 6 years, not
// converted to a full time). Values as published, never recomputed; rows never sorted by a salary; never « vous gagnerez ».
const SAL_H = 18;
const salEur = (v) => (v == null ? '<span class="muted small">—</span>' : `${fmt(v)} €`);
function salRow(label, x) {
  if (!x) return "";
  const who = `${x.pooled ? `diplômés ${esc(String(x.promo || "").replace("&", " et "))} (deux promotions réunies)` : `diplômés ${esc(x.annee)}`}${x.en_emploi != null ? ` · ${fmt(x.en_emploi)} en emploi salarié` : ""}`;
  if (x.mediane == null) return `<tr><td data-label="Diplôme">${label}<div class="muted small">${who}</div></td><td colspan="3" data-label="Salaire" class="muted small">${x.masque ? "masqué par le ministère (trop peu de diplômés)" : "non publié"}</td></tr>`;
  return `<tr><td data-label="Diplôme">${label}<div class="muted small">${who}</div></td>
    <td class="num" data-label="Un quart gagnait moins de">${salEur(x.q1)}</td><td class="num" data-label="La moitié gagnait moins de"><strong>${salEur(x.mediane)}</strong></td>
    <td class="num" data-label="Un quart gagnait plus de">${salEur(x.q3)}</td></tr>`;
}
const SAL_HEAD = `<tr class="stack-head"><th>Diplôme</th><th class="num">Un quart gagnait moins de</th><th class="num">La moitié gagnait moins de</th><th class="num">Un quart gagnait plus de</th></tr>`;
const SAL_NOTE = `Salaire net par mois, ramené à un temps plein, des diplômés en emploi salarié en France ${SAL_H} mois après leur diplôme (ceux qui continuent leurs études ne sont pas comptés). Le ministère publie le salaire de promotions plus anciennes que les taux d'emploi. Ce sont des salaires passés, pas ce que vous gagnerez.`;
const SAL_SRC = `<p class="muted small">Source : InserSup (ministère de l'Enseignement supérieur, SIES).</p>`;
function salCereq(c) {
  if (!c || c.status !== "ok") return "";
  const v = (g, h) => (g && g.valeurs && g.valeurs[h] ? g.valeurs[h].revenu_travail : null);
  const cols = [c.groupe, c.suite, c.ensemble].filter(Boolean);
  if (!cols.some((g) => v(g, "a3ans") != null || v(g, "a6ans") != null)) return "";
  const th = cols.map((g) => `<th class="num">${g === c.groupe ? "Ce diplôme" : g === c.suite ? "Si vous poursuivez" : "Tous les sortants"}<div class="muted small">${esc(g.label)}</div></th>`).join("");
  const row = (h, l) => `<tr><td data-label="Quand">${l}</td>${cols.map((g) => `<td class="num" data-label="${g === c.groupe ? "Ce diplôme" : g === c.suite ? "Si vous poursuivez" : "Tous les sortants"}">${salEur(v(g, h))}</td>`).join("")}</tr>`;
  return `<h3 class="small">France entière, selon le plus haut diplôme (Céreq)</h3>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Revenu mensuel médian</th>${th}</tr>${row("a3ans", `3 ans après (${esc(c.enquetes[3])})`)}${row("a6ans", `6 ans après (${esc(c.enquetes[6])})`)}</table></div>
    <p class="muted small">Revenu net par mois, primes incluses, des jeunes sortis d'études en ${esc(c.generation)} et en emploi (temps partiel compris : il n'est pas ramené à un temps plein). Ce ne sont pas les élèves de cette formation : ce sont tous ceux dont c'est le plus haut diplôme. Source : Céreq, enquête Génération 2017.</p>`;
}
function salairesCard(x, c) {
  const cq = salCereq(c);
  if (!x && !cq) return "";
  const head = `<h2>Combien gagnent les diplômés ? ${tip("salaires")}</h2>`;
  let own = "";
  if (x && x.kind === "but") {
    own = `<p class="small muted">Le ministère ne publie pas de salaire pour le BUT.</p>`;
  } else if (x && x.kind === "ecole") {
    own = x.lignes.length ? `<p class="small">Diplômés de <strong>cette école</strong>, toutes voies d'entrée confondues (pas seulement ceux entrés après le bac), à côté de la France entière.</p>
      <div class="scroll"><table class="stack">${SAL_HEAD}${x.lignes.map((l) => `${salRow(`${esc(l.ecole.libelle)}, cette école`, l.ecole)}${salRow(`${esc(l.france && l.france.libelle)}, France`, l.france)}`).join("")}</table></div>
      <p class="muted small">${SAL_NOTE}</p>${SAL_SRC}`
      : `<p class="small muted">${x.status === "non_rattachee" ? "L'école n'est pas identifiée dans les données du ministère" : "Le ministère ne publie pas de salaire pour les diplômés de cette école"} : pas de chiffre propre à l'école.</p>`;
  } else if (x && x.kind === "licence") {
    const ms = x.masters.slice(0, 10).map((m) => salRow(`Master ${esc(m.libelle)}`, m)).join("");
    const more = x.masters.length > 10 ? `<p class="muted small">… et ${fmt(x.masters.length - 10)} autres masters de cette discipline.</p>` : "";
    const none = x.sans_salaire ? `<p class="muted small">${fmt(x.sans_salaire)} autre${x.sans_salaire > 1 ? "s" : ""} master${x.sans_salaire > 1 ? "s" : ""} sans salaire publié (trop peu de diplômés en emploi).</p>` : "";
    const parts = (x.en_parties || []).length ? `<p class="muted small">Publiés en plusieurs parties, donc sans chiffre unique : ${x.en_parties.map((l) => `master ${esc(l)}`).join(", ")}.</p>` : "";
    const after = `${salRow(`<strong>Toutes les licences générales${x.licence ? " de l'université" : ""}</strong>`, x.licence)}${salRow("<strong>Toutes les licences générales, France</strong>", x.licence_france)}`;
    own = `${x.status === "non_rattachee" ? `<p class="small muted">Cette licence n'est pas rattachée avec certitude à une université et une discipline : chiffres de la France entière.</p>`
      : x.discipline_label ? `<p class="small">Après un master de <strong>${esc(x.etab_label)}</strong> en ${esc(x.discipline_label)} : chaque master avec ses propres chiffres.</p>`
      : `<p class="small">Après un master de <strong>${esc(x.etab_label)}</strong> : la discipline de cette licence n'est pas connue, donc pas de liste de masters.</p>`}
      <div class="scroll"><table class="stack">${SAL_HEAD}${ms}${salRow("<strong>Tous les masters de l'université</strong>", x.total)}${salRow("<strong>Tous les masters, France</strong>", x.france)}</table></div>${more}${none}${parts}
      ${after ? `<h3 class="small">Si vous vous arrêtez après la licence</h3><div class="scroll"><table class="stack">${SAL_HEAD}${after}</table></div>` : ""}
      <p class="muted small">${SAL_NOTE}</p>${SAL_SRC}`;
  }
  return `<div class="card" id="salaires">${head}${own}${cq}</div>`;
}

function offerCard(r, app) {
  const list = offerList(r);
  if (!r.carto_session && !list.length && !(app && app.length)) return "";
  const src = r.carto_session ? `cartographie Parcoursup ${r.carto_session}` : "libellé du ministère";
  return `<div class="card"><h2>Bon à savoir ${tip("offer")}</h2>
    ${list.length ? `<ul class="offer-list">${list.map(([k, t]) => `<li><span aria-hidden="true">${OPT_ICON[k]}</span> ${esc(t)}</li>`).join("")}</ul>`
      : app && app.length ? "" : `<p class="muted small">Ni internat, ni apprentissage, ni enseignement à distance, ni aménagement pour sportifs ou artistes de haut niveau ne sont signalés.</p>`}
    ${appOffers(app)}
    ${INTERNAT_LABEL[r.internat] ? `<p class="small muted">${r.acc_internat != null ? `${fmt(r.acc_internat)} admis logés à l'internat en ${r.session}${r.nb_voe_pp_internat ? ` (${fmt(r.nb_voe_pp_internat)} candidatures avec demande d'internat)` : ""}. ` : ""}L'internat de l'établissement ne garantit pas une place : elle se demande avec le vœu.</p>` : ""}
    <p class="small muted">Source : ${esc(src)}. L'offre peut avoir changé depuis : vérifiez-la sur la fiche Parcoursup.</p></div>`;
}

// Offer timing: the three published shares are cumulative milestones of the main phase.
const TIMING = [["pct_acc_debutpp", "à l'ouverture de la phase principale"], ["pct_acc_datebac", "avant les résultats du bac"], ["pct_acc_finpp", "avant la fin de la phase principale"]];
function timingBar(r) {
  const v = TIMING.map(([k]) => r[k]);
  if (v.some((x) => x == null)) return "";
  const cuts = [0, ...v.map((x) => Math.max(0, Math.min(100, x))), 100];
  const cls = ["t1", "t2", "t3", "t4"];
  const lab = ["dès l'ouverture", "entre l'ouverture et le bac", "après le bac, avant la fin de la phase principale", "après la fin de la phase principale (phase complémentaire, désistements tardifs)"];
  let segs = "";
  for (let i = 0; i < 4; i++) {
    const w = Math.max(0, cuts[i + 1] - cuts[i]);
    if (w > 0) segs += `<span class="tseg ${cls[i]}" style="width:${w}%" title="${fmt(w)} % des admis : proposition ${lab[i]}"></span>`;
  }
  return `<div class="tbar" role="img" aria-label="${TIMING.map(([k, l]) => `${fmt(r[k])} % ${l}`).join(", ")}">${segs}</div>
    <div class="legend"><span><i class="tseg t1"></i>dès l'ouverture</span><span><i class="tseg t2"></i>avant le bac</span><span><i class="tseg t3"></i>avant la fin de la phase principale</span><span><i class="tseg t4"></i>après la phase principale</span></div>`;
}
function timingCard(r, history) {
  // SIES publishes 0 % shares for cohorts with no admits: nothing can be said about their timing
  if (r.pct_acc_debutpp == null || !(r.acc_tot > 0)) return "";
  const later = 100 - r.pct_acc_debutpp;
  const yrs = history.filter((h) => h.pct_acc_debutpp != null && h.acc_tot > 0);
  return `<div class="card"><h2>Quand arrivent les propositions ? ${tip("timing")}</h2>
    ${r.low_n_flag ? `<div class="warn">${ICONS.warn} Seulement ${fmt(r.acc_tot)} admis : ces parts reposent sur très peu d'élèves.</div>` : ""}
    <div class="grid3">${TIMING.map(([k, l]) => `<div><div class="big">${pct(r[k])}</div><div class="muted small">des admis ${r.session} avaient reçu leur proposition ${l}</div></div>`).join("")}</div>
    ${timingBar(r)}
    ${later >= 10 ? `<p class="info">Ne pas avoir de proposition le premier jour n'est pas un refus : en ${r.session}, <strong>${fmt(later)} %</strong> des admis de cette formation ont reçu la leur plus tard, au fil des places libérées.</p>` : `<p class="info">Ici, presque tous les admis (${pct(r.pct_acc_debutpp)}) avaient reçu leur proposition dès l'ouverture : peu d'admis sont venus de la suite de la phase principale.</p>`}
    ${yrs.length > 1 ? `<div class="scroll"><table><tr><th>Session</th>${TIMING.map(([, l]) => `<th class="num">${esc(l)}</th>`).join("")}<th class="num">Admis</th></tr>
      ${yrs.map((h) => `<tr><td>${h.session}</td>${TIMING.map(([k]) => `<td class="num">${pct(h[k])}</td>`).join("")}<td class="num">${fmt(h.acc_tot)}${h.low_n_flag ? ` <span class="badge warnb">${LOW_N_TXT()}</span>` : ""}</td></tr>`).join("")}</table></div>` : ""}
  </div>`;
}

