const SERIES = [{ key: "acc_bg", name: "Bac général", color: "var(--voie-bg)" }, { key: "acc_bt", name: "Bac techno", color: "var(--voie-bt)" },
  { key: "acc_bp", name: "Bac pro", color: "var(--voie-bp)" }];
// owner, 2026-11-22: the evolution charts are coloured (the grey ramp was unreadable): k1-k3 + the neutral reference k4, each line
// also with its own dash; mentions on a sequential ramp (m1 = TB félicitations, darkest) and the unknown ones in a neutral grey
const EVO = { k1: "var(--k1)", k2: "var(--k2)", k3: "var(--k3)", ref: "var(--k4)" };
const MENTIONS = [{ key: "acc_tbf", name: "TB félicitations", color: "var(--m1)" }, { key: "acc_tb", name: "Très bien", color: "var(--m2)" },
  { key: "acc_b", name: "Bien", color: "var(--m3)" }, { key: "acc_ab", name: "Assez bien", color: "var(--m4)" },
  { key: "acc_sansmention", name: "Sans mention", color: "var(--m5)" }, { key: "acc_mention_non_renseignee", name: "Non renseignée", color: "var(--c5)" }];
// owner, 2026-11-22: year by year, the share of the nouveau bachelier admits (mention known) whose mention is the student's or lower
// (published counts), the share strictly below, and with an average the estimate below it (positionMoyenne, R5: the curve centred
// in the band; the uniform spread gives the other end, in the tooltip). Shares of admits, never a chance: SIES publishes no marks
// and no candidates by mention. All bacs: mentions are not published by series. The average never leaves the browser (R6).
function mentionYears(rows, vp) {
  const band = vp.mention === "rattrapage" ? "sansmention" : vp.mention, g = vp.moyenne;
  return rows.map((r) => {
    const counts = r ? Object.fromEntries(LADDER.map((m) => [m, r[`acc_${m}`] || 0])) : null;
    const n = counts ? LADDER.reduce((a, m) => a + counts[m], 0) : 0;
    if (!n) return null;
    let below = 0;
    for (const m of LADDER) { if (m === band) break; below += counts[m]; }
    const pm = g !== null && g !== undefined ? positionMoyenne(counts, g) : null;
    return { n, below: 100 * below / n, upto: 100 * (below + counts[band]) / n,
      moy: pm ? 100 * pm.normale : null, moyRange: pm ? [100 * Math.min(pm.normale, pm.uniforme), 100 * Math.max(pm.normale, pm.uniforme)] : null };
  });
}
// owner, 2026-11-22 (« lance les 6 propositions »): the context of each campaign (/api/lineage `contexte`, evolution.py)
const bandKey = (txt) => `<p class="muted small mk-key"><svg viewBox="0 0 16 10" aria-hidden="true"><rect class="evo-band" x="0" y="1" width="16" height="8"/></svg> ${txt}</p>`;
const rangeKey = (txt) => `<p class="muted small mk-key"><svg viewBox="0 0 12 12" aria-hidden="true"><rect class="evo-range" x="2" y="1" width="8" height="10"/></svg> ${txt}</p>`;
// 1 + 6: the official access rate, the middle half of the same filière behind it, and the next campaign's range (prevision.py)
function accesEvolutionCard(years, rows, ctx, prev) {
  const col = (k) => rows.map((r) => (r ? r[k] : null));
  const pv = prev && prev.indicators && !prev.passee ? prev.indicators.find((i) => i.indicator === "taux_acces_ens") : null;   // D3
  const xs = pv && !years.includes(prev.target) ? [...years, prev.target] : years, pad = (a) => xs.map((_, i) => (i < a.length ? a[i] : null));
  const cut = ruptureCut(xs);
  const lines = [{ name: "Taux d'accès", color: EVO.k1, dash: "", cut: true, values: pad(col("taux_acces_ens")) },
    { name: "Part des bacs généraux parmi les appelés", color: EVO.k3, dash: "6 4", cut: true, values: pad(col("part_terminale_generale_en_position_admis_pp")) }];
  const byYear = (y) => (ctx || []).find((c) => c.session === y);
  const band = { name: "La moitié des formations de la même filière", values: xs.map((y) => { const f = (byYear(y) || {}).filiere; return f && f.p25 != null ? { lo: f.p25, hi: f.p75 } : null; }) };
  // the caption names the campaign the count comes from (Codex, PR #107): the latest one WITH a band, not always the last year
  const lastC = (ctx || []).filter((c) => c.filiere && c.filiere.p25 != null).pop(), lastF = lastC ? lastC.filiere : null;
  const ranges = pv && pv.lo != null && pv.hi != null ? [{ i: xs.indexOf(prev.target), lo: pv.lo, hi: pv.hi, name: `Fourchette ${prev.target} (prévision)` }] : [];
  return `<div class="card"><h2>Taux d'accès, et part des bacs généraux parmi les appelés ${tip("taux_acces_ens")}</h2>
    ${lineLegend(lines)}${lineChart(xs, lines, { band: band.values.some(Boolean) ? band : null, ranges, cut })}
    ${ruptureNote(xs, RUPT_TAUX, "les deux courbes ne sont pas reliées de part et d'autre du trait pointillé (la part des bacs généraux est comptée parmi les mêmes candidats), et la bande de la filière change de niveau pour la même raison")}
    ${band.values.some(Boolean) ? bandKey(`la moitié des formations «\u00a0${esc(lastF ? lastF.libelle : "")}\u00a0» ont un taux d'accès dans cette bande (${fmt(lastF ? lastF.n : 0)} formations en ${esc(lastC ? lastC.session : "")}).`) : ""}
    ${ranges.length ? rangeKey(`fourchette ${esc(prev.target)} du taux d'accès ${estimTag("prévision", false, true)} : ${fmt(pv.lo, 0)} à ${fmt(pv.hi, 0)} %. Testée sur ${esc(pv.holdout || prev.holdout)}, ${fmt(100 * pv.coverage, 0)} % des vraies valeurs tombaient dans leur fourchette${pv.fragile ? " : moins fiable" : ""}.${pv.rupture ? ` Elle part du seul taux ${esc(prev.last_session)}, calculé comme le sera celui de ${esc(prev.target)}.` : ""} Pas une chance.`) : ""}</div>`;
}
// 2: bac techno / pro, year by year: the line of the student's bac in the formation's own report of that campaign (pickVoie),
// else the formation's published proposal rate of the route; a report without the student's line = no point that year
function voieYears(rps, years, bac, key) {
  return years.map((y) => {
    const rp = (rps || []).find((x) => x.session === y), rows = rp ? ((rp.doublettes || {})[bac] || []) : [];
    if (!key || !rows.length) return null;
    const r = pickVoie(rp, bac, key);
    return r ? { ...r, session: y } : { absent: true, session: y };
  });
}
function voieEvolutionCard(d, years, rps) {
  const p = bacProfile(), vp = p ? vxProfile(p) : null;
  if (!vp || !["bt", "bp"].includes(p.serie) || !d || !d.series || !d.series[vp.serie]) return "";
  const trend = d.series[vp.serie].trend || [], route = years.map((y) => trend.find((t) => t.session === y) || null);
  const own = voieYears(rps, years, vp.serie, vp.voie);
  // sprint A3: one figure for a bac: the route's estimated access (the zone's figure), no longer its proposal rate
  const vals = own.map((o, i) => (o ? (o.absent ? null : o.taux) : route[i] && route[i].acces != null ? route[i].acces : null));
  if (!vals.some((v) => v != null)) return "";
  const lines = [{ name: `${VOIES[vp.serie].label} : votre bac dans cette formation`, color: EVO.k1, dash: "", mine: true, tag: "vous", values: vals,
    marks: own.map((o) => (o && !o.absent ? "pub" : null)),
    hollow: own.map((o, i) => (o && !o.absent ? (o.confirmes || 0) < DBL_SEUIL : !!route[i] && (route[i].candidats || 0) < DBL_SEUIL)),
    notes: own.map((o, i) => (o ? (o.absent ? "" : `rapport public : ${fmt(o.en_position)} classés assez haut sur ${fmt(o.confirmes)} confirmés${o.source === "autres" ? ", ligne « Autres » du rapport" : ""}`)
      : route[i] && route[i].acces != null ? `estimation : taux d'accès officiel ajusté à votre bac (${fmt(route[i].candidats)} candidats)` : "")) }];
  const trop = voiesTrop({ bg: {}, bt: {}, bp: {}, [vp.serie]: { trend: route.filter((t, i) => t && t.trop && !own[i]) } }, years);   // a year with a report has its own figure
  const pub = own.filter((o) => o && !o.absent).map((o) => o.session), absent = own.filter((o) => o && o.absent).map((o) => o.session);
  return `<div class="card"><h2>Votre bac, année par année</h2>
    <p class="small chart-cap">Part des candidats de votre voie classés assez haut pour recevoir une proposition ici. Des résultats passés, pas une chance.</p>
    ${lineLegend(lines)}${lineChart(years, lines.map((x) => ({ ...x, cut: own.some((o, i) => !o && i < ruptureCut(years)) })), { cut: own.some((o, i) => !o && vals[i] != null && i < ruptureCut(years)) ? ruptureCut(years) : -1 })}
    ${own.some((o, i) => !o && vals[i] != null && i < ruptureCut(years)) ? ruptureNote(years, RUPT_TAUX, "les estimations d'avant partent de l'ancien taux et ne se comparent pas aux chiffres suivants") : ""}
    ${pub.length ? `<p class="muted small mk-key"><svg viewBox="0 0 12 12" aria-hidden="true"><rect x="1.5" y="1.5" width="9" height="9" fill="${EVO.k1}" stroke="${EVO.k1}" stroke-width="2"/></svg> carré : chiffre de votre bac dans le rapport public de la formation · <svg viewBox="0 0 12 12" aria-hidden="true"><circle cx="6" cy="6" r="4" fill="${EVO.k1}" stroke="${EVO.k1}" stroke-width="2"/></svg> rond : ${estimTag("taux d'accès officiel de la formation, ajusté à votre bac", false, true)}</p>` : `<p class="muted small">${estimTag("taux d'accès officiel de la formation, ajusté à votre bac avec les effectifs publiés", false, true)}</p>`}
    ${pub.length ? `<p class="small">Le rapport ne compte que les élèves de terminale en France. L'estimation part de tous les candidats de votre voie. Les deux chiffres peuvent donc différer.</p>` : ""}
    ${trop}${absent.length ? `<p class="small">En ${absent.join(", ")}, le rapport de la formation ne donne pas de ligne pour votre bac : pas de point.</p>` : ""}
    ${!vp.voie ? `<p class="small"><a href="#/profil">Indiquez votre ${esc(VOIE_WORD[vp.serie])} dans «\u00a0Mon profil\u00a0»</a> pour lire le chiffre de votre bac dans les rapports publics.</p>` : ""}
    <p class="muted small">Points creux : moins de ${DBL_SEUIL} candidats. Une voie à peu de candidats est rare, pas fermée.</p></div>`;
}
// 3: vœux per place (tension.py's ratio), against the median and the « Forte demande » threshold of the same type
function demandeEvolutionCard(years, ctx, prudence) {
  const at = (f) => years.map((y) => { const c = (ctx || []).find((x) => x.session === y); return c ? f(c.demande) : null; });
  const vals = at((d) => d.par_place);
  if (!vals.some((v) => v != null)) return "";
  const lines = [{ name: "Cette formation", color: EVO.k1, dash: "", values: vals,
    notes: at((d) => (d.par_place != null ? `${fmt(d.voeux)} vœux pour ${fmt(d.places)} places${d.concours ? " (tout le concours)" : ""}` : "")) },
    { name: "Médiane des formations du même type", color: EVO.ref, dash: "4 3", values: at((d) => d.type_p50) }];
  const p90 = at((d) => d.type_p90), li = p90.reduce((k, v, i) => (v == null ? k : i), -1);
  const top = Math.max(1, ...lines.flatMap((l) => l.values.filter((v) => v != null)));
  const step = [1, 2, 3, 4, 5, 10, 15, 20, 25, 50, 100].find((st) => 4 * st >= top * 1.05) || Math.ceil(top / 4);   // round axis ticks
  return `<div class="card"><h2>Combien de vœux pour une place ?</h2>
    <p class="small chart-cap">Vœux reçus en phase principale, divisés par les places ${estimTag("vœux ÷ places, deux chiffres publiés", false, true)}.</p>
    ${lineLegend(lines)}${lineChart(years, lines, { yMax: 4 * step, unit: "" })}
    ${li >= 0 ? `<p class="small">«\u00a0Forte demande\u00a0» commence à ${fmt(p90[li], 1)} vœux par place en ${esc(years[li])} (les 10 % des formations du même type les plus demandées).</p>` : ""}
    <p class="muted small">${esc(prudence || "")}</p></div>`;
}
// 4: how far the list was called (appel.py's capped depth), campaign by campaign
function appelEvolutionCard(years, ctx) {
  const at = (f) => years.map((y) => { const c = (ctx || []).find((x) => x.session === y); return c ? f(c.appel) : null; });
  const vals = at((a) => a.profondeur);
  if (!vals.some((v) => v != null)) return "";
  const lines = [{ name: "Part de la liste des candidats classés qui a été appelée", color: EVO.k1, dash: "", cut: true, values: vals,
    notes: at((a) => (a.profondeur == null ? "" : a.toute_la_liste ? `toute la liste des ${fmt(a.classes)} classés` : `sur ${fmt(a.classes)} classés`)) }];
  const whole = years.filter((_, i) => { const c = (ctx || []).find((x) => x.session === years[i]); return c && c.appel.toute_la_liste; });
  return `<div class="card"><h2>Jusqu'où la liste a\u2011t\u2011elle été appelée ?</h2>
    <p class="small chart-cap">Part de la liste du jury qui a été appelée en phase principale. Un candidat parti avant son tour est compté, sans avoir reçu de proposition.</p>
    ${lineLegend(lines)}${lineChart(years, lines, { cut: ruptureCut(years, RUPT_RANGS) })}${ruptureNote(years, RUPT_RANGS)}
    ${whole.length ? `<p class="small">Toute la liste a été appelée en ${whole.join(", ")}.</p>` : ""}
    <p class="muted small">${APPEL_NOTE} Calcul : somme des rangs des derniers appelés, divisée par le nombre de classés.</p></div>`;
}
// 5: when the offers came: the three published cumulative shares of the admits (zero-admit campaigns left out)
function timingEvolutionCard(years, rows) {
  const ok = rows.map((r) => !!r && r.acc_tot > 0 && r.pct_acc_debutpp != null);
  if (!ok.some(Boolean)) return "";
  const lines = TIMING.map(([k, l], i) => ({ name: `Proposition reçue ${l}`, color: [EVO.k1, EVO.k3, EVO.ref][i], dash: ["", "6 4", "4 3"][i],
    values: rows.map((r, j) => (ok[j] ? r[k] : null)), hollow: rows.map((r, j) => ok[j] && !!r.low_n_flag) }));
  return `<div class="card"><h2>Quand arrivent les propositions ? ${tip("timing")}</h2>
    <p class="small chart-cap">Part des admis qui avaient déjà reçu leur proposition à chaque date.</p>
    ${lineLegend(lines)}${lineChart(years, lines)}
    <p class="muted small">Ne pas avoir de proposition le premier jour n'est pas un refus : des places se libèrent pendant toute la phase. Points creux : peu d'admis.</p></div>`;
}
function mentionEvolutionCard(years, rows) {
  const raw = store.get("profile", null);
  if (isReo(raw)) return "";
  const p = bacProfile(), known = !!p && (validMoyenne(p.moyenne) !== null || MENTION_CODES.includes(p.mention));   // never vxProfile's default band
  const vp = known ? vxProfile(p) : null;
  const head = `<h2>Vous parmi les admis : leur mention au bac, comparée à la vôtre</h2>`;
  if (!vp) return `<div class="card">${head}<p class="small"><a href="#/profil">${p ? "Indiquez votre mention visée dans « Mon profil »" : "Créez votre profil"}</a> pour voir, année par année, la part des admis dont la mention était la vôtre ou plus basse.</p></div>`;
  const band = vp.mention === "rattrapage" ? "sansmention" : vp.mention, M = MENTION_SHORT[band];
  const ys = mentionYears(rows, vp), small = ys.map((x) => !!x && x.n < 20);
  const withAvg = vp.moyenne !== null;
  const lines = [{ name: `Mention «\u00a0${M}\u00a0» ou moins`, color: withAvg ? EVO.k3 : EVO.k1, dash: withAvg ? "6 4" : "", mine: !withAvg, tag: withAvg ? "" : "vous", values: ys.map((x) => (x ? x.upto : null)), hollow: small }];
  if (band !== "sansmention") lines.push({ name: `Mention plus basse que «\u00a0${M}\u00a0»`, color: EVO.ref, dash: "4 3", values: ys.map((x) => (x ? x.below : null)), hollow: small });
  if (vp.moyenne !== null) {
    lines.unshift({ name: `Note en dessous de ${moyenneText(vp.moyenne)} (estimation)`, color: EVO.k1, dash: "", mine: true, tag: "vous", marks: ys.map(() => "est"), values: ys.map((x) => (x ? x.moy : null)), hollow: small,
      notes: ys.map((x) => (x ? `estimation : entre ${pc1(x.moyRange[0] / 100)} et ${pc1(x.moyRange[1] / 100)} selon la répartition des notes dans la mention` : "")) });
  }
  const li = ys.reduce((k, x, i) => (x ? i : k), -1), last = li >= 0 ? ys[li] : null;
  const sentence = last ? `<p>En ${esc(years[li])}, ${last.moy !== null ? `environ <strong>${fmt(last.moy, 0)} %</strong> des ${fmt(last.n)} admis nouveaux bacheliers dont la mention est connue avaient une note en dessous de ${moyenneText(vp.moyenne)} (estimation), et ${fmt(last.upto, 0)} %` : `<strong>${fmt(last.upto, 0)} %</strong> des ${fmt(last.n)} admis nouveaux bacheliers dont la mention est connue`} avaient « ${esc(M)} » ou moins${band === "sansmention" && vp.mention === "rattrapage" ? " (le bac au rattrapage est compté avec « sans mention »)" : ""}.${last.n < 20 ? ` <span class="badge warnb">peu d'admis (${fmt(last.n)}) : repère fragile</span>` : ""}</p>` : "";
  return `<div class="card">${head}${sentence}
    <p class="small chart-cap">Part des admis nouveaux bacheliers, mention connue. Des parts d'admis, pas une chance.</p>
    ${lineLegend(lines)}${lineChart(years, lines)}
    ${vp.moyenne !== null ? estimTag(`losanges : votre moyenne placée dans votre mention`, true) : ""}
    <details class="dip"><summary>Comment lire cette courbe</summary>
    <p class="small">Plus la part est haute, plus les admis de la formation avaient une mention comme la vôtre ou plus basse.</p>
    ${vp.moyenne !== null ? `<p class="small">La courbe en tirets place votre moyenne de ${moyenneText(vp.moyenne)} à l'intérieur de votre mention. Le ministère ne publie pas les notes : c'est une estimation.</p>` : ""}
    <p class="muted small">Calculé avec les nombres d'admis publiés par mention, tous bacs confondus : les mentions ne sont pas publiées par série. Points creux : moins de 20 admis dont la mention est connue. Des parts d'admis, pas des chances d'admission.</p></details></div>`;
}

// one plain sentence under the title: the official access rate of the first and the latest campaign with one (published figures)
function evoTakeaway(years, rates) {
  const idx = rates.map((v, i) => (v == null ? -1 : i)).filter((i) => i >= 0);
  if (idx.length < 2) return "";
  const a = idx[0], b = idx[idx.length - 1];
  // sprint A3: two rates on either side of a change of calculation are never set side by side as a trend
  const cut = ruptureCut(years);
  if (cut > 0 && a < cut && b >= cut) {
    const before = idx.filter((i) => i < cut), a2 = before[before.length - 1];
    return `<p>Taux d'accès officiel : <strong>${fmt(rates[b], 0)} %</strong> en ${esc(years[b])}. Avant ${esc(years[cut])}, il était calculé autrement (${fmt(rates[a2], 0)} % en ${esc(years[a2])}) : les deux chiffres ne se comparent pas.</p>`;
  }
  return `<p>Taux d'accès officiel : <strong>${fmt(rates[a], 0)} %</strong> en ${esc(years[a])}, <strong>${fmt(rates[b], 0)} %</strong> en ${esc(years[b])}.</p>`;
}
// the latest campaign's split by bac route, in words (the thin slices of the bars are read here, not by their colour)
function seriesWords(years, rows) {
  const i = rows.reduce((k, r, j) => (r && SERIES.reduce((a, s) => a + (r[s.key] || 0), 0) ? j : k), -1);
  if (i < 0) return "";
  const r = rows[i], n = SERIES.reduce((a, s) => a + (r[s.key] || 0), 0);
  return `<p class="small">En ${esc(years[i])} : ${SERIES.map((s) => `${esc(s.name.toLowerCase())} ${fmt(100 * (r[s.key] || 0) / n, 0)} %`).join(", ")}.</p>`;
}
async function viewEvolution(cod) {
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  const f = await api(`/api/formation/${encodeURIComponent(cod)}`);
  if (typeof routeSeq === "number" && seq !== routeSeq) return;
  const lin = await api(`/api/lineage/${encodeURIComponent(f.record.lineage_id)}`);
  if (typeof routeSeq === "number" && seq !== routeSeq) return;
  const years = META.years, by = Object.fromEntries(lin.years.map((r) => [r.session, r]));
  const rows = years.map((y) => by[y] || null), col = (k) => rows.map((r) => r ? r[k] : null);
  const hollow = rows.map((r) => r ? r.low_n_flag : false);
  const socialLines = [["pct_bours", EVO.k1, ""], ["pct_f", EVO.k2, "6 4"], ["pct_aca_orig", EVO.k3, "2 3"], ["pct_etab_orig", EVO.ref, "8 3 2 3"]]
    .map(([k, color, dash]) => ({ name: label(k), color, dash, values: col(k), hollow }));
  $view.innerHTML = `
  <div class="card"><h1>Évolution de la cohorte ${yearsSpan()}</h1>
    <div><a class="lien-seul" href="#/f/${esc(f.record.cod_aff_form)}">${esc(f.record.g_ea_lib_vx)}</a> · ${titreHtml(f.record.lib_for_voe_ins)}</div>
    ${evoTakeaway(years, col("taux_acces_ens"))}
    <div class="muted small">${f.record.lineage_confidence === "inferred_uai_track_match" ? "La même formation suivie d'une année à l'autre : son code a changé, le lien est déduit" : "La même formation, avec le même code, chaque année"}
    ${lin.missing_years.length ? ` · absente en ${lin.missing_years.join(", ")} (aucune interpolation)` : ""}</div></div>
  ${f.warnings.map((w) => `<div class="warn">${ICONS.warn} ${esc(w.text)}</div>`).join("")}
  <div class="charts">
    ${doubletteCharts(f.doublettes, years, f.semblables, lin.rapports, "paire")}
    ${voieEvolutionCard(f.doublettes, years, lin.rapports)}
    ${mentionEvolutionCard(years, rows)}
    ${accesEvolutionCard(years, rows, lin.contexte, f.prevision)}
    ${doubletteCharts(f.doublettes, years, f.semblables, lin.rapports, "voies")}
    ${demandeEvolutionCard(years, lin.contexte, lin.prudence)}
    ${appelEvolutionCard(years, lin.contexte)}
    ${timingEvolutionCard(years, rows)}
    <div class="card"><h2>Admis par mention au bac ${tip("mentions")}</h2>${legend(MENTIONS)}${stackedBars(years, MENTIONS, rows)}</div>
    <div class="card"><h2>Admis nouveaux bacheliers par série de bac ${tip("mentions")}</h2>${legend(SERIES)}${stackedBars(years, SERIES, rows)}${seriesWords(years, rows)}</div>
    <div class="card"><h2>Boursiers, femmes, origine</h2>
      ${lineLegend(socialLines)}${lineChart(years, socialLines)}
      <p class="muted small">Points creux : moins de ${META.low_n_threshold} admis. ${tip("low_n")}</p></div>
    <div class="card evo-wide"><h2>Combien de candidats à chaque étape ${tip("funnel")}</h2><div class="scroll"><table>
      <tr><th><span class="sr-only">Effectif</span></th>${years.map((y) => `<th class="num">${y}</th>`).join("")}</tr>
      ${["voe_tot", "nb_voe_pp", "nb_cla_pp", "prop_tot", "acc_tot", "acc_neobac", "acc_term", "acc_brs", "capa_fin"].filter((k) => col(k).some((v) => v != null) && !(k === "voe_tot" && col(k).every((v, i) => v === col("nb_voe_pp")[i]))).map((k) => `<tr><td>${esc(label(k).replace(" (PP)", " (phase principale)"))}</td>${col(k).map((v) => `<td class="num">${fmt(v)}</td>`).join("")}</tr>`).join("")}
    </table></div></div>
  </div>`;
}

// Owner's list of 2026-12-13 (audit of 2026-12-05): a formation the latest campaign no longer publishes is compared on its own
// latest campaign, so the table could put the official access rate of two calculations side by side unsaid (sprint A3: nothing
// crosses a break). The row carries the pages' name; a rate of the former calculation beside one of the new is marked (the
// note under the table is PR #218's cmpNote).
// audit 11 (accessibility M3): a pin is announced as a button: Enter and Space do what a tap does
function pinTouche(e) {
  const k = e.originalEvent && e.originalEvent.key;
  if (k !== "Enter" && k !== " ") return;
  e.originalEvent.preventDefault();
  e.target.fire("click");
  // the pins are drawn again and the one pressed is gone: the keyboard goes to the formation's card, or stays on the map that opens a group
  const { formation, title } = e.target.options, la = document.getElementById(formation ? "carte-sel" : "carte-osm");
  if (la) focusLa(la);
  dire(title);
}
// sprint 12.4: the 2026 rate of a formation back after a year is of the new calculation too, over its own official one of before
function cmpTauxMixte(F) {
  const r = ruptureOf(RUPT_TAUX), ss = F.flatMap((f) => [f.record, f.taux_suivant].filter(Boolean).map((x) => Number(x.session)));
  return !!r && ss.some((s) => s >= r.depuis) && ss.some((s) => s < r.depuis);
}
function cmpTauxCell(f, F) {
  const r = ruptureOf(RUPT_TAUX), s = Number(f.record.session);
  return `${pct(f.record.taux_acces_ens)}${cmpTauxMixte(F) && s < r.depuis ? ` <span class="muted small">(ancien calcul, ${esc(String(s))})</span>` : ""}`;
}
// audit 11, PR 5 (accessibility M1-M2, product M6): the student's own zone and own figure come first, by the reading Mes vœux uses
// (/api/voeux, read here with the average); the counts wait behind one button. No profile = one line, never an invented one
const CMP_PLUS = /^(Session|Filière|… place|Vœux \(toutes|Classés|Proposés|Nouveaux bacheliers|% boursiers|% femmes|% bac général|Vœux par place|Options|Campagnes)/;
function cmpMoiCells(v, prof) {
  if (!v || !vxConnue(v)) return ['<span class="muted small">pas de zone pour cette formation</span>', "—"];
  return [v.status === "nouvelle" ? `${arriveeBadge(v)}<div class="small muted">pas de zone</div>` : `${zoneBadgeOf(v)}${zoneShareLine(v, prof)}${zoneAxisNote(v, prof.serie === "bg" ? v.rapport : null)}`,
    prof.serie === "bg" ? dblFigure(v) : vxVoieFigure(v, prof)];
}
// the answer belongs to the table that asked for it: a formation removed meanwhile redraws another table, in another order (Codex, PR 332)
async function cmpMoi(ids) {
  const p = bacProfile(), box = document.getElementById("cmp-moi");
  if (!p || !box) return;
  const prof = vxProfile(p);
  let cells = null;
  try {
    const d = voeuxLocal(await api(`/api/voeux?${vxQuery(ids, prof)}`), prof), by = new Map(d.voeux.map((v) => [v.cod_aff_form, { ...v, an: d.session }]));   // its year: an official rate is never undated
    cells = ids.map((c) => cmpMoiCells(by.get(c), prof));
  } catch (_) { /* said in the row */ }
  if (!box.isConnected) return;
  box.querySelectorAll("tr").forEach((tr, r) => tr.querySelectorAll("td").forEach((td, i) => {
    td.innerHTML = cells ? cells[i][r] : '<span class="small">non chargé, rechargez la page</span>'; }));
}
async function viewCompare() {
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  const ids = basket.get();
  if (!ids.length) { $view.innerHTML = `<div class="card"><h1>Comparateur</h1><p class="muted">Ajoutez des formations depuis leur fiche (jusqu'à 6).</p></div>`; return; }
  let d;
  try { d = await api(`/api/compare?ids=${ids.map(encodeURIComponent).join(",")}`); } catch (e) {
    if (typeof routeSeq === "number" && seq !== routeSeq) return;
    if (e.status !== 404 && e.status !== 422) throw e;
    // elite red team of A4: a code the ministry no longer publishes never makes the comparator « introuvable »: said, and emptied
    $view.innerHTML = `<div class="card"><h1>Comparateur</h1><div class="warn">${ids.length === 1 ? "La formation de votre comparateur n'est plus publiée" : "Les formations de votre comparateur ne sont plus publiées"} : il n'y a rien à afficher.</div>
      <p><button type="button" id="cmp-vider">Vider le comparateur</button></p></div>`;
    $view.querySelector("#cmp-vider").onclick = () => { basket.set([]); route(); };
    return;
  }
  if (typeof routeSeq === "number" && seq !== routeSeq) return;
  // sprint 10: one code of six that is no longer published is named, the others stay; it leaves the list only when the student asks
  const partis = ids.filter((c) => (d.absents || []).includes(c)), un = partis.length === 1;
  const F = d.formations, noms = basket.noms(), years = META.years, cmpSv = (F.find((f) => f.taux_suivant) || {}).taux_suivant;
  const metric = (f, m) => f.peers.find((p) => p.metric === m) || {};
  const rowsDef = [
    ["Session", (f) => f.record.session], ["Filière", (f) => esc(f.record.fil_lib_voe_acc)],
    // audit 10, PR 4 (31899: 26,7 % in 2026 on its card, 67 % here): the newest campaign's rate first, tagged, as on the card
    ...(cmpSv ? [[`Taux d'accès ${esc(cmpSv.session)}, tous candidats`, (f) => (f.taux_suivant ? `${pct(f.taux_suivant.taux)}${suivPeu(f.taux_suivant) ? `<div class="muted small">${suivPeu(f.taux_suivant).slice(3)}</div>` : ""}` : "—")]] : []),
    ["Taux d'accès officiel " + tip("taux_acces_ens"), (f) => cmpTauxCell(f, F)],
    // audit 8 fifth pass (measures m10, adults: « percentile filière P82 » read as a code): the same rank in words
    ["… place parmi les formations de la même filière", (f) => metric(f, "taux_acces_ens").peer_percentile != null ? `plus accessible que ${fmt(metric(f, "taux_acces_ens").peer_percentile)} % d'entre elles` : "—"],
    [partVoieLabel(bacProfile()), (f) => pct(f.record[partVoie(bacProfile())[0]])],
    ["Vœux (toutes phases)", (f) => fmt(f.record.voe_tot) + (f.record.subwish_flag ? ' <span class="badge warnb">sous-vœu</span>' : "")],
    ["Classés (phase principale)", (f) => fmt(f.record.nb_cla_pp)], ["Proposés", (f) => fmt(f.record.prop_tot)],
    ["Admis", (f) => fmt(f.record.acc_tot) + (f.record.low_n_flag ? ` <span class="badge warnb">${LOW_N_TXT()}</span>` : "")],
    ["Nouveaux bacheliers / autres admis", (f) => admisCell(f.admis)],
    ["Admis avec mention très bien", (f) => pct(metric(f, "pct_tb_tbf").value)], ["% boursiers", (f) => pct(f.record.pct_bours)],
    ["% femmes", (f) => pct(f.record.pct_f)], ["% bac général", (f) => pct(f.record.pct_bg)],
    ["% même académie", (f) => pct(f.record.pct_aca_orig)],
    ["Proposition dès l'ouverture " + tip("timing"), (f) => (f.record.acc_tot > 0 ? pct(f.record.pct_acc_debutpp) : "—")],
    ["Reconnaissance par l'État", (f) => (f.reconnaissance ? recoPill(f.reconnaissance.categorie, f.reconnaissance.libelle, f.reconnaissance.explication) : '<span class="muted small">fiche pas encore lue</span>')],
    ["Frais de scolarité par an", (f) => (f.vie && f.vie.frais ? (f.vie.frais.montant !== null && f.vie.frais.montant !== undefined ? euros(f.vie.frais.montant) : '<span class="muted small">voir la fiche</span>') : "—")],
    ["Vœux par place " + estimTag("vœux ÷ places"), (f) => (f.tension ? `${fmt(f.tension.par_place)}${f.tension.concours ? " (tout le concours)" : ""}${f.tension.libelle ? ` <span class="badge tension">${esc(f.tension.libelle)}</span>` : ""}` : "—")],
    ["Aussi en apprentissage", (f) => (f.apprenti && f.apprenti.propose ? "oui" : "non")],
    ["Vivre sur place, par mois " + estimTag("loyer local + moyennes nationales"), (f) => (f.vie && f.vie.mensuel ? eurosRange(f.vie.mensuel.min, f.vie.mensuel.max) : "—")],
    ["Options", (f) => offerBadges(f.record) || '<span class="muted small">—</span>'], ["Campagnes suivies", (f) => `${fmt(f.history.length)} campagne${Number(f.history.length) > 1 ? "s" : ""}${f.record.lineage_confidence === "inferred_uai_track_match" ? ' <span class="muted small">(code changé, lien déduit)</span>' : ""}`],
  ];
  // owner, 2026-12-13: the table may put a formation of the new calculation beside one of before: said under it, like the chart
  const cmpSessions = [...new Set(F.map((f) => Number(f.record.session)))].sort((x, y) => x - y);
  const cmpR = ruptureOf(RUPT_TAUX);
  // sprint 12.4: a formation back after a year has its 2026 rate over an official one of the old calculation: the two are on both sides too
  const cmpApres = !!cmpR && F.some((f) => f.taux_suivant && Number(f.record.session) < cmpR.depuis);
  if (cmpApres && !cmpSessions.includes(cmpR.depuis)) cmpSessions.push(cmpR.depuis);
  const cmpNote = ruptureNote(cmpSessions, RUPT_TAUX, cmpR ? `dans ce tableau, un taux de ${cmpR.depuis}${cmpApres ? " ou plus récent" : ""} ne se compare pas à celui d'une session d'avant` : "");
  const cmpDetail = (f) => {
    const r = f.record, base = String(r.lib_for_voe_ins || r.fil_lib_voe_acc || "").trim();
    const nom = String(f.carto_nom || "").trim();
    if (nom && base && nom.toLowerCase().startsWith(base.toLowerCase())) {
      const suf = nom.slice(base.length).replace(/^[\s\-–—·/:]+/, "").trim();
      if (suf) return suf;
    }
    if (f.complement) return f.complement;
    return "";
  };
  const cmpSuffix = (f) => cmpDetail(f) || f.record.lib_comp_voe_ins || "";
  const cmpKey = (f) => [f.record.g_ea_lib_vx, f.record.fil_lib_voe_acc, cmpSuffix(f)].join("|");
  const cmpTag = (f) => {
    const d = cmpSuffix(f);
    if (F.some((other) => other !== f && cmpKey(other) === cmpKey(f)))
      return (d ? d + " · " : "") + "n° " + f.record.cod_aff_form;
    return d;
  };
  const cmpBtnLabel = (f) => {
    const r = f.record, t = cmpTag(f);
    return r.g_ea_lib_vx + " — " + r.fil_lib_voe_acc + (t ? " (" + t + ")" : "");
  };
  const series = F.map((f) => {
    const r = f.record, by = Object.fromEntries(f.history.map((h) => [h.session, h.taux_acces_ens]));
    const t = cmpTag(f);
    return { name: r.g_ea_lib_vx + " · " + r.fil_lib_voe_acc + (t ? " · " + t : ""), values: years.map((y) => by[y] ?? null) };
  });
  const moi = bacProfile(), codes = F.map((f) => String(f.record.cod_aff_form));
  const avis = !partis.length ? "" : `<div class="warn" id="cmp-partis"><p>${un ? "Une formation" : `${partis.length} formations`} de votre comparateur (${partis.map((c) => esc(noms[c] || `n°\u00a0${c}`)).join("\u00a0; ")}) ${un ? "n'est plus publiée : elle n'est pas" : "ne sont plus publiées : elles ne sont pas"} dans ce tableau.</p>
    <button type="button" id="cmp-retirer">${un ? "La" : "Les"} retirer du comparateur</button></div>`;
  const mixte = new Set(F.map((f) => f.record.session)).size > 1;                  // two campaigns side by side: the year stays in sight
  const lignes = (plus) => rowsDef.filter(([l]) => (CMP_PLUS.test(l) && !(mixte && l === "Session")) === plus).map(([l, fn]) => `<tr><th scope="row">${l}</th>${F.map((f) => `<td>${fn(f)}</td>`).join("")}</tr>`).join("");
  $view.innerHTML = `<div class="card"><h1>Comparateur</h1>${avis}${moi || isReo(store.get("profile", null)) ? "" : '<p class="small"><a href="#/profil">Indiquez votre profil</a> pour voir ici votre zone et le taux de votre bac.</p>'}<p class="muted small">${narrow() && F.length > 2 ? "Faites glisser le tableau pour voir les autres formations ; la première colonne reste en place." : ""}</p><div class="scroll"><table class="cmp">
    <tr><th><span class="sr-only">Indicateur</span></th>${F.map((f) => { const tag = cmpTag(f); return `<th><a href="#/f/${esc(f.record.cod_aff_form)}">${esc(f.record.g_ea_lib_vx)}</a><div class="small">${esc(f.record.fil_lib_voe_acc)}</div><div class="muted small">${esc(f.record.ville_etab)}${tag ? " · " + esc(tag) : ""}</div>${f.hors_carte ? `<div class="small cmp-hc"><span class="badge warnb">à vérifier</span> Absente de la carte Parcoursup ${esc(f.hors_carte)}. Elle a pu fermer, changer de nom ou être réorganisée. Demandez à l'établissement si elle est toujours proposée.</div>` : ""}
      <button data-rm="${esc(f.record.cod_aff_form)}" class="small" aria-label="Retirer ${esc(cmpBtnLabel(f))} du comparateur">Retirer</button></th>`; }).join("")}</tr>
    ${moi ? `<tbody id="cmp-moi">${["Votre zone", "Pour votre profil"].map((l) => `<tr><th scope="row">${l}</th>${F.map(() => '<td><span class="muted small">lecture…</span></td>').join("")}</tr>`).join("")}</tbody>` : ""}
    <tbody>${lignes(false)}</tbody><tbody id="cmp-plus" hidden>${lignes(true)}</tbody>
  </table></div><p class="no-print"><button type="button" id="cmp-tout" aria-expanded="false" aria-controls="cmp-plus">Voir les autres chiffres</button></p>${cmpNote}${tousNote(F)}</div>
  ${F.flatMap((f) => f.warnings.map((w) => `<div class="warn">${ICONS.warn} ${esc(f.record.g_ea_lib_vx)} : ${esc(w.text)}</div>`)).join("")}
  <div class="card"><h2>Taux d'accès ${yearsSpan()}</h2>${lineLegend(series)}${lineChart(years, series.map((x) => ({ ...x, cut: true })), { cut: ruptureCut(years) })}${ruptureNote(years)}</div>`;
  $view.querySelectorAll("[data-rm]").forEach((b) => { b.onclick = () => basketAction(b.dataset.rm, viewCompare, ["h1"]); });
  basket.nomme(Object.fromEntries(F.map((f) => [f.record.cod_aff_form, basketNom(f.record.lib_for_voe_ins, f.record.g_ea_lib_vx)])));
  const ret = document.getElementById("cmp-retirer");
  if (ret) ret.onclick = () => {
    basket.set(basket.get().filter((c) => !partis.includes(c)));
    gardeFocus(viewCompare(), ["h1"], un ? "Formation retirée de votre comparateur" : "Formations retirées de votre comparateur");
  };
  const tout = document.getElementById("cmp-tout"), plus = document.getElementById("cmp-plus");
  tout.onclick = () => { plus.hidden = !plus.hidden; tout.setAttribute("aria-expanded", String(!plus.hidden)); tout.textContent = plus.hidden ? "Voir les autres chiffres" : "Masquer les autres chiffres"; };
  cmpMoi(codes);
}

async function viewSpecialites(session, ftype) {
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  // product audit (2026-11-10): an empty "session=" is a 422 for the API, and the page showed "[object Object]"
  const sq = new URLSearchParams();
  if (META.years.some((y) => String(y) === String(session))) sq.set("session", session);      // another year: the latest campaign, never a refusal
  if (ftype) sq.set("formation_type", ftype);
  const d = await api(`/api/specialites${sq.toString() ? `?${sq}` : ""}`);
  if (typeof routeSeq === "number" && seq !== routeSeq) return;
  const max = Math.max(1, ...d.rows.map((r) => r.pct_acceptations || 0));
  $view.innerHTML = `<div class="card"><h1>Spécialités des admis, par paire</h1>
    <p class="muted small">Source : ministère de l'Enseignement supérieur (SIES), propositions d'admission des terminales générales selon leurs enseignements de spécialité, agrégées au niveau national par type de formation (pas par formation). Le ministère publie les propositions et les acceptations, sans nombre de candidats. Le tableau montre donc la composition des admis (acceptations) par paire de spécialités : c'est une répartition, pas un taux d'accès.</p>
    <div class="toolbar"><label>Session <select id="ss">${META.years.map((y) => `<option ${y === d.session ? "selected" : ""}>${y}</option>`).join("")}</select></label>
      <label>Type de formation <select id="st" style="max-width:100%">${d.formation_types.map((t) => `<option value="${esc(t)}" ${t === d.formation_type ? "selected" : ""}>${esc(typeName(t))}</option>`).join("")}</select></label></div>
    <p class="small">${fmt(d.totals.n_accepte)} acceptation${Number(d.totals.n_accepte) > 1 ? "s" : ""} · ${fmt(d.totals.n_proposition)} proposition${Number(d.totals.n_proposition) > 1 ? "s" : ""}</p>
    <div class="scroll"><table><tr><th>Spécialités</th><th>Part des admis</th><th class="num">Acceptations</th><th class="num">Propositions</th></tr>
    ${d.rows.map((r) => `<tr><td>${esc(r.doublette)}</td>
      <td style="min-width:140px"><svg viewBox="0 0 100 10" preserveAspectRatio="none" style="width:100%;height:10px;display:block"><rect width="${100 * (r.pct_acceptations || 0) / max}" height="10" fill="var(--c1)"/></svg><span class="small">${pct(r.pct_acceptations)}</span></td>
      <td class="num">${fmt(r.n_accepte)}</td><td class="num">${fmt(r.n_proposition)}</td></tr>`).join("") || `<tr><td class="muted">Pas de données pour cette session.</td></tr>`}
    </table></div></div>`;
  const ss = document.getElementById("ss"), st = document.getElementById("st");      // both as they are: the page of the first choice may still be on its way
  for (const l of [ss, st]) l.onchange = () => listeVers(l, `#/specialites/${ss.value}/${encodeURIComponent(st.value)}`);
}

// lot 1, PR 10: the quality page in French (a teacher read English check codes there); the raw names stay in a folded list
const QUAL_CHECK = {
  series_eq_acc_neobac: "Bacs général + techno + pro = admis nouveaux bacheliers",
  mentions_eq_acc_neobac: "Mentions = admis nouveaux bacheliers",
  series_plus_at_eq_acc_tot: "Bacs + autres admis = tous les admis",
  mention_by_series_eq_acc_neobac: "Mentions par bac = admis nouveaux bacheliers",
  series_eq_acc_term: "Bacs = admis venant du même établissement (contrôle du dénominateur)",
  mentions_eq_acc_term: "Mentions = admis venant du même établissement (contrôle du dénominateur)",
};
const QUAL_STATUS = { PASS: "réussie", FAIL: "en échec" };
function qualCol(k) {
  if (k === "fili") return "Filière";
  let m = /^n_(\d{4})$/.exec(k); if (m) return `Formations ${m[1]}`;
  m = /^pct_linked_(\d{4})$/.exec(k); if (m) return `% reliées à ${m[1]}`;
  return { pct_full_span: "% suivies sur toutes les campagnes", pct_full_span_exact: "% suivies, lien exact", pct_with_inferred_link: "% avec un lien déduit" }[k] || k;
}
// audit 3 (Dubois): a build or report time in French words, never the raw ISO stamp
const frStamp = (s) => { const d = new Date(s); return s && !Number.isNaN(d.getTime()) ? d.toLocaleString("fr-FR", { dateStyle: "long", timeStyle: "short" }) : String(s ?? ""); };
function verificationCard(v) {
  if (!v) return `<div class="card"><h2>Vérification des chiffres officiels</h2><p class="muted">Aucun rapport publié pour ce build.</p></div>`;
  const st = (x) => ({ pass: "✓", fail: "✗", upstream_inconsistency: "incohérence du fichier officiel (reproduite à l'identique)" }[x] || "–");
  return `<div class="card"><h2>Vérification des chiffres officiels : ${esc(QUAL_STATUS[v.overall] || v.overall)}</h2>
    <p class="muted small">Rapport du ${esc(frStamp(v.generated_at))}. Les totaux publiés doivent se recouper, campagne par campagne (« contrôle » = un recoupement qui vérifie seulement le dénominateur).</p>
    <div class="scroll"><table><tr><th>Contrôle</th><th>Session</th><th class="num">Évaluables</th><th class="num">Écarts</th><th class="num">% ok</th><th>Statut</th></tr>
    ${v.identities.map((r) => `<tr><td>${esc(QUAL_CHECK[r.check] || r.check)}</td><td>${r.session}</td><td class="num">${fmt(r.n_evaluable)}</td><td class="num">${fmt(r.n_violations)}</td><td class="num">${r.pct_ok == null ? "—" : fmt(r.pct_ok, 2)}</td><td>${!r.primary && r.status === "upstream_inconsistency" ? "écart attendu : ce contrôle compare à un autre total" : st(r.status)}</td></tr>`).join("")}
    ${(v.taux_raw || []).map((r) => `<tr><td>Taux d'accès = fichier officiel brut</td><td>${r.session}</td><td class="num">${fmt(r.n_upstream)}</td><td class="num">${fmt(r.n_mismatch)}</td><td></td><td>${st(r.status)}</td></tr>`).join("")}
    ${(v.taux_live || []).map((r) => `<tr><td>Taux d'accès = site officiel en direct (échantillon)</td><td>${r.session}</td><td class="num">${fmt(r.n_sampled - (r.n_errors || 0))}</td><td class="num">${fmt(r.n_mismatch)}</td><td></td><td>${st(r.status)}</td></tr>`).join("")}
    </table></div></div>`;
}

// the online sources and the day each was read (/api/sources, in the page's order): groups folded, no table; the server's words, ours around them
function srcLu(s) {
  const l = s.lu;
  if (!l) return s.depose_le ? `Fichier ajouté au site le ${frJour(s.depose_le)}.` : "Date de lecture non connue.";
  if (!l.du) return `Derniers rapports lus le ${frJour(l.au)}.`;
  if (l.du === l.au) return `Lu le ${frJour(l.au)}.`;
  const memes = [4, 7].filter((n) => l.du.slice(0, n) === l.au.slice(0, n)).length;      // the year, then the month, said once
  return `Lu entre le ${frJour(l.du).split(" ").slice(0, 3 - memes).join(" ")} et le ${frJour(l.au)}.`;
}
function sourceLi(s) {
  const lien = (u, txt, nom) => `<a href="${esc(u)}" target="_blank" rel="noopener">${txt} ↗<span class="sr-only"> ${nom}(nouvel onglet)</span></a>`;
  const liens = jpoUrl(s.url) ? lien(s.url, "Voir la source", `${esc(s.nom)} `) : (s.liens || []).filter((x) => jpoUrl(x.url)).map((x) => lien(x.url, esc(x.nom), "")).join("");
  return `<li><strong>${esc(s.nom)}</strong>${[`Publié par ${s.publie}.`, `Utilisé pour : ${s.sert}.`, s.periode ? `Période : ${s.periode}.` : "", srcLu(s), s.lu && (s.lu.non_lus || []).length ? `Site non lu à cette date : ${s.lu.non_lus.join(", ")}.` : "",
    `${/^licence/i.test(s.licence_courte) ? "" : "Licence : "}${s.licence_courte}.`].filter(Boolean).map((t) => `<div class="small">${esc(t)}</div>`).join("")}
    ${liens ? `<div class="small src-liens">${liens}</div>` : `<div class="small muted">Pas de lien unique : le lien est donné sur chaque page.</div>`}</li>`;
}
const sourcesHtml = (S) => [...new Set(S.map((s) => s.groupe))].map((g) => {
  const L = S.filter((s) => s.groupe === g);
  return `<details class="vx-fold src-g"><summary><h3>${esc(g)} <span class="muted">(${L.length}&nbsp;source${L.length > 1 ? "s" : ""})</span></h3></summary><ul>${L.map(sourceLi).join("")}</ul></details>`;
}).join("");
const SOURCES_CARD = `<div class="card"><h2 id="ql-sources">Sources des données</h2>
    <p>Voici les sources publiques que SupCompass utilise, et la date à laquelle nous avons lu chacune.</p>
    <p class="small muted">« Lu le » donne le jour où nous avons lu la version affichée. Ce n'est pas sa date de publication. Quand la date n'est pas disponible ici, nous l'écrivons.</p>
    <div id="ql-src"><p class="muted small">Chargement de la liste des sources…</p></div>
    <p class="small">D'autres documents ont servi à préparer ou à vérifier la méthode de la Robustesse 2035. <a href="#/info/robustesse-technique">Lire la méthode détaillée</a>.</p></div>`;
// `ou`: « sources » in the address (#/qualite/sources) opens the page on that card
async function viewQualite(ou) {
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  const c = await api("/api/continuity");
  if (typeof routeSeq === "number" && seq !== routeSeq) return;
  let v = null, pr = null;
  try { v = await api("/api/verification"); } catch (_) { /* no report published */ }
  if (typeof routeSeq === "number" && seq !== routeSeq) return;
  try { pr = await api("/api/journey/persona"); } catch (_) { /* no persona report */ }
  if (typeof routeSeq === "number" && seq !== routeSeq) return;
  const cols = c.rows.length ? Object.keys(c.rows[0]) : [];
  const audit = META.schema_audit.filter((a) => a.status !== "keyword");
  const personaCard = pr ? `<div class="card"><h2>Calibration de « Où je me situe » : ${esc(QUAL_STATUS[pr.overall] || pr.overall)}</h2>
    <p class="muted small">Un profil type (Mathématiques + SES, mention assez bien) relu à chaque mise à jour : ${fmt(pr.checks.filter((c) => c.ok).length)} contrôles réussis sur ${fmt(pr.checks.length)}. Rapport du ${esc(frStamp(pr.generated_at))}.</p>
    <details class="more-card"><summary>Voir la liste des contrôles (noms techniques, en anglais)</summary><table>${pr.checks.map((c) => `<tr><td>${esc(c.check)}</td><td>${c.ok ? "✓" : "✗"}</td></tr>`).join("")}</table></details></div>` : "";
  $view.innerHTML = `<div class="card"><h1>Qualité des données</h1><p class="muted small">Les contrôles faits à chaque mise à jour des chiffres officiels.</p><p class="small">En bref : les totaux publiés par le ministère se recoupent. Un écart attendu n'est pas une erreur de SupCompass : il vient du fichier officiel, repris tel quel.</p></div>` + verificationCard(v) + personaCard + `<div class="card"><h2>Formations suivies d'une année à l'autre (référence ${c.anchor}) ${tip("lineage")}</h2><div class="scroll"><table>
    <tr>${cols.map((k) => `<th class="${k === "fili" ? "" : "num"}">${esc(qualCol(k))}</th>`).join("")}</tr>
    ${c.rows.map((r) => `<tr>${cols.map((k) => `<td class="${k === "fili" ? "" : "num"}">${typeof r[k] === "number" ? fmt(r[k], 2) : esc(k === "fili" ? FILI_TXT[r[k]] || r[k] : r[k])}</td>`).join("")}</tr>`).join("")}</table></div></div>
  <div class="card"><h2>Harmonisation des fichiers</h2><p class="muted small">D'une année à l'autre, le ministère renomme parfois une colonne ou n'en publie pas : la colonne est alors reliée à son nouveau nom, ou laissée vide (jamais devinée).</p>
    <details class="more-card"><summary>Voir les colonnes concernées (noms techniques)</summary><div class="scroll"><table><tr><th>Session</th><th>Champ canonique</th><th>Colonne amont</th><th>Statut</th></tr>
    ${audit.map((a) => `<tr><td>${a.session ?? ""}</td><td>${esc(a.canonical)}</td><td>${esc(a.upstream ?? "—")}</td><td>${esc(a.status)}</td></tr>`).join("")}</table></div></details>
    <p class="muted small">Construit le ${esc(frStamp(META.built_at))}.</p></div>` + SOURCES_CARD;
  // RM5 (2026-12-06): the register is served apart (/api/sources), never in META: every page loads META, only this one lists it
  const src = document.getElementById("ql-src"), vise = ou === "sources" ? document.getElementById("ql-sources") : null;
  const geste = gardeFocus.geste, revient = routeBackTo !== null;
  api("/api/sources").then((S) => {
    if (document.getElementById("ql-src") !== src) return;   // the student left the page
    src.innerHTML = sourcesHtml(S);
    if (vise && !revient && geste === gardeFocus.geste) vise.scrollIntoView();      // the page was too short to bring the card to the top
  }).catch(() => {
    if (document.getElementById("ql-src") === src) src.innerHTML = `<p class="small">La liste des sources n'a pas pu être chargée. Elle figure aussi, sans les dates, dans les <a href="#/info/mentions-legales">mentions légales</a>.</p>`;
  });
  if (vise) { vise.dataset.arrivee = "1"; vise.scrollIntoView(); }      // the focus follows, in a11yAfterRoute
}


