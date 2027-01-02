// audit 10, PR 2: the page of a formation new on the newest Parcoursup map (nouvelle.py). Named, addable to Mes vœux, NO zone; the
// figures of its first campaign only as its report or fiche publishes them (the cards of the other pages), then what the fiche says
function viewNouvelle(d) {
  const n = d.nouvelle, r = { cod_aff_form: n.cod_aff_form, session: n.session, fiche_url: n.fiche_url || "", nouvelle: true };
  const url = carteFiche({ fiche: n.fiche_url }), c26 = campagneCard(d.campagne_suivante, r), f26 = ficheSuivanteCard(d.fiche_suivante, r);
  const chiffres = c26 + f26 + (c26 && f26 ? `<p class="small muted" id="deux-26">Le rapport du jury et la fiche Parcoursup ne comptent pas les mêmes candidats : leurs taux peuvent différer, et les deux sont justes.</p>` : "");
  const an = (d.campagne_suivante || {}).session || (d.fiche_suivante || {}).annee;
  $view.innerHTML = `<div class="card fhead">
    <h1 data-title="${esc(`${n.formation} · ${n.etablissement}`)}">${esc(n.etablissement)}</h1>
    <div class="fhead-lib">${titreHtml(n.formation)} ${arriveeBadge(n)}</div>
    <div class="muted small">${esc(n.ville)}${n.academie ? ` · académie ${acadDe(n.academie)}` : ""} · ${esc(STATUT_LABEL[n.statut] || "")}${paidBadge(n, " · ")}${lieuxTxt(n.lieux)} · ${numerosTxt(n.cod_aff_form, n.lieux)}</div>
    <div class="toolbar" style="margin-top:8px">${voeuButton(n.cod_aff_form, true)}<button type="button" data-partager="/formation/${esc(n.cod_aff_form)}">Partager</button><span class="small muted" data-partage-dit role="status"></span>${url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">Fiche Parcoursup ↗</a>` : ""}</div>${d.voeu_multiple ? vmNote(d.voeu_multiple) : ""}
  </div>
  <div class="card" id="nv-txt"><h2>Pas encore de zone</h2><p>${esc(arriveeTxt({ ...n, taux_suivant: n.taux_suivant || (chiffres ? {} : null) }, n.session))} ${chiffres && an ? `Elle publie déjà ses chiffres ${esc(an)} : les voici, juste en dessous.` : "Elle ne publie encore aucun chiffre d'admission lu par SupCompass."}</p>
    <p class="small">Vous pouvez l'ajouter à vos vœux. Elle n'y compte pas comme un vœu de sécurité : gardez aussi des vœux de sécurité dans votre liste.</p>
    ${d.avant ? `<details class="more-card"${narrow() ? "" : " open"}><summary><strong>Ce qui existait avant</strong></summary>${avantHtml(d.avant)}</details>` : ""}</div>
  ${/^Licence Portail Santé/.test(n.formation) ? `<div class="card" id="nv-lps">${lpsRegles(true)}</div>` : ""}${chiffres}${d.vie ? coutCard(d.vie, r) : ""}${quotasCard(d.quotas)}${grilleCard(d.grille)}${criteresCard(d.criteres, r.fiche_url)}${jpoCard(d.jpo)}${decouvrirCard(d.immersion, d.handicap)}${feedbackBox("fiche")}${reportLink(n.cod_aff_form)}`;
  bindCriteres(d.criteres);
  bindVoeuButton(() => { viewNouvelle(d); const el = $view.querySelector("[data-voeu]"); if (el) el.focus(); });
}

async function viewFormation(cod, session, refresh) {
  if (!/^\d{4}$/.test(session || "")) session = "";      // words after the number (a pasted link) are not a campaign
  // the page is never without its heading while the fiche loads (~4 s on a cold server, red team A4); the server's own summary
  // of an indexable page ([data-seo]) is kept as it is: showError relies on it (Codex). An in-place refresh (« Comparer »,
  // « Ajouter à mes vœux ») keeps the fiche on screen until the new one is ready (Codex, PR #88)
  if (!refresh && !listeVers.part && !$view.querySelector("[data-seo]")) {      // « Session » at the keyboard: the page stays until the other year is there
    $view.innerHTML = `<div class="card fhead"><h1>Fiche formation</h1><p class="small muted" role="status">Chargement de la fiche…</p></div>`;
    if (!pathRoute(location.pathname, location.hash)) document.title = "Fiche formation — SupCompass";               // the tab names the page while it loads (R8 rule)
  }
  const seq = routeSeq;                                               // audit 8 fourth pass: a tap on another page while the fiche
  // audit 8 tenth pass (mesures m2): no early Plan B for a code no formation can carry (a 404 sent for « 999999999 »)
  if (!refresh && /^\d{1,6}$/.test(String(cod))) loadPlanB(cod, { early: true });   // audit 8, eighth pass: Plan B beside the fiche (speed)
  let d, oldSession = null;
  try {
    d = await api(`/api/formation/${encodeURIComponent(cod)}${session ? `?session=${session}` : ""}`);
  } catch (e) {
    // audit 8 tenth pass (mesures m1): an old shared link names a campaign no longer published: the latest campaign, said
    if (!session || (e.status !== 404 && e.status !== 422)) throw e;
    d = await api(`/api/formation/${encodeURIComponent(cod)}`);
    oldSession = session;
  }
  if (d.nouvelle) return seq === routeSeq ? viewNouvelle(d) : undefined;   // audit 10, PR 2: new on the newest map, its own short page
  if (seq !== routeSeq) return;                                       // loads drew that page, then the fiche over it (5 times in 7)
  if (d.doublettes && d.bacs) d.doublettes = { ...d.doublettes, acces: bacsRecents(d) };   // « Selon votre bac » prints the card's figure (PR 2)
  store.set("guideVu", true);                                         // R7: step 2 of "Construire ma liste" (this browser only)
  const r = d.record, inBasket = basket.get().includes(r.cod_aff_form);
  const years = d.history.map((h) => h.session);
  // lot 1, PR 12: outside terminale the estimate that concerns the student comes first in « Y entrer », before « Selon votre bac »
  // (Sarah found it as the last block of the folded part); in terminale it stays folded, where it was
  const reoFirst = isReo(store.get("profile", null)) && !!d.reorientation;
  const geo = r.lat != null ? ` · <a href="https://www.openstreetmap.org/?mlat=${r.lat}&mlon=${r.lon}#map=15/${r.lat}/${r.lon}" target="_blank" rel="noopener">carte ↗</a>` : "";
  // sprint 19: the jury tab is rendered once; the summary links to it (own report first, else the similar formations' reports)
  // the fiche's grid first (the campaign it serves), then the jury's own report, else the similar formations' reports
  // owner, 2026-11-18: the fiche and the jury's own report in ONE card (juryMerged), the fiche first and prevailing
  const both = grilleHas(d.grille) && !!(d.rapport && d.rapport.textes);
  const grHtml = both ? juryMerged(d.grille, d.rapport) : grilleCard(d.grille);
  const repHtml = both ? "" : juryCard(d.rapport) || semblablesJuryCard(d.semblables, d.rapport);
  const crHtml = criteresCard(d.criteres, r.fiche_url);              // owner, 2026-12-19: how the files were ranked, after the fiche
  // audit 7 round 8: outside terminale a tab that has the jury's material opens on JURY_REO (the summary's link reads the same render)
  const juryHtml = grHtml + crHtml + repHtml ? (isReo(store.get("profile", null)) ? JURY_REO : "") + grHtml + crHtml + repHtml : "";
  d.jury_tab = !juryHtml ? null : both ? { kind: "both", session: d.grille.session, rapport: d.rapport.session }
    : juryCard(d.rapport) ? { kind: "own", session: d.rapport.session }
    : grHtml ? { kind: "grille", session: d.grille.session } : crHtml && !repHtml ? { kind: "criteres", session: d.criteres.session } : { kind: "semblables" };
  const ANS = ficheAnswers(r, d);                                      // sprint A4: each tab opens on its answer
  // January 2027, sprint 1 (audit 13, data M4): once « Pour votre profil » is answered above, the two 2026 publications of the whole bac
  // are for comparing: folded, and said to count other candidates (97 times out of 100 the report counts more than the fiche).
  // Only under a figure of that same new campaign (`suivant`): 6853 folded 65 % of 2026 under the 9 % of 2025
  const pr26 = isReo(store.get("profile", null)) ? null : profileRate(d, bacProfile()), { campagne_suivante: c26, fiche_suivante: f26 } = d, s26 = c26 && isNum(c26.taux);
  const deux26 = s26 && f26 ? "Le rapport du jury et la fiche Parcoursup ne comptent pas les mêmes candidats : leurs taux peuvent différer, et les deux sont justes." : "";
  const plie26 = (html) => (html && pr26 && pr26.kind === "publie" && pr26.suivant && pr26.source !== "officiel"
    ? `<details class="more-card" id="camp-26"><summary>Campagne ${esc(s26 ? c26.session : f26.annee)} : ${s26 && f26 ? "le rapport du jury et la fiche Parcoursup" : s26 ? "le rapport du jury" : "la fiche Parcoursup"}, pour comparer</summary>
    <p class="small">Le chiffre à lire pour vous est « Pour votre profil », dans « L'essentiel ».${deux26 ? ` ${deux26}` : ""}</p>${html}</details>` : html && deux26 ? `${html}<p class="small muted" id="deux-26">${deux26}</p>` : html);
  const places = `${quotasCard(d.quotas) || placesPrioFiche(r)}`, plPlie = !!d.quotas && !quotaMien(d.quotas) && !places.includes("places-prio");   // sprint 9: folded unless it names the student's bac
  // sprint 9: every rate in one fold, after Plan B; right under the first card without a profile, where Plan B is only an invitation
  const prof = store.get("profile", null), tauxTous = pli(`${profileLead(pr26) ? "" : `<p class="tab-answer">${ANS.admission}</p>`}
  ${doubletteCard(d.doublettes, (d.suivant && d.suivant.rapport) || d.rapport, d.semblables, profileRate(d, bacProfile()))}
  <div class="card"><h2>Chiffres officiels du ministère · ${r.session}</h2>
    <div class="grid3">
      <div><div class="muted small">Taux d'accès (phase principale) ${tip("taux_acces_ens")}</div><div class="big">${pct(r.taux_acces_ens)}</div>${pvLine(d.prevision, "taux_acces_ens")}</div>
      <div><div class="muted small">${partVoieLabel(bacProfile())}</div><div class="big">${pct(r[partVoie(bacProfile())[0]])}</div>${pvLine(d.prevision, partVoie(bacProfile())[0])}</div>
      <div><div class="muted small">Admis (toute la campagne)</div><div class="big">${fmt(r.acc_tot)}</div><div class="muted small">capacité ${fmt(r.capa_fin)}</div>${pvLine(d.prevision, "acc_tot")}</div>
    </div></div>
  ${plie26(`${campagneCard(d.campagne_suivante, r)}${ficheSuivanteCard(d.fiche_suivante, r)}`)}`, "Tous les taux d'accès", `${prof && !isReo(prof) ? "votre bac, vos spécialités" : "chaque bac"}, tous les candidats${c26 || f26 ? `, ${esc(r.session)} et ${esc((c26 || {}).session || f26.annee)}` : ""}`, "taux-tous", prof ? "" : tauxBacsLigne(d));
  $view.innerHTML = `
  <div class="card fhead">
    <h1 data-title="${esc(r.lib_for_voe_ins + " · " + r.g_ea_lib_vx)}">${esc(r.g_ea_lib_vx)}</h1>
    <div class="fhead-lib">${lasBadge(r.fili === "Licence_Las")}${r.fili === "Licence_Las" ? " " : ""}${esc(titreCourt(r.lib_for_voe_ins))}${d.complement ? `<span class="fhead-parcours"> · ${esc(d.complement)}</span>` : ""}${d.apprentissage && d.apprentissage.length ? ` ${voieBadges({ initiale: r.apprentissage !== true, apprentissage: true })}` : ""}</div>${titreCourt(r.lib_for_voe_ins) !== String(r.lib_for_voe_ins || "").replace(/\s+/g, " ").trim() ? `<details class="small fhead-off"><summary>Voir l'intitulé officiel</summary><span class="muted">Intitulé officiel : ${esc(r.lib_for_voe_ins)}</span></details>` : ""}
    ${oldSession ? `<p class="info small fhead-old">Ce lien visait la campagne ${esc(String(oldSession))}, qui n'est plus publiée : voici la dernière campagne de cette formation.</p>` : ""}
    ${d.reconnaissance ? `<div class="fhead-reco">${recoPill(d.reconnaissance.categorie, d.reconnaissance.libelle, d.reconnaissance.explication)}</div>` : ""}
    <div class="muted small">${d.ville_cours ? `Cours à ${esc(d.ville_cours)} d'après la carte Parcoursup (établissement : ${esc(r.ville_etab)})` : esc(r.ville_etab)}${lieuxTxt(d.lieux)} · académie ${acadDe(r.acad_mies)} · ${esc(r.contrat_etab)} · ${esc(r.select_form)} · ${numerosTxt(r.cod_aff_form, d.lieux)}</div>
    <div class="toolbar" style="margin-top:8px">
      ${d.carte && d.carte.retiree && !voeux.has(r.cod_aff_form) ? "" : `${voeuButton(r.cod_aff_form, true)}`}
      <button id="bask">${inBasket ? "Retirer du comparateur" : "Comparer"}</button>
    </div>${vmNote(d.voeu_multiple)}
  </div>
  ${d.warnings.filter((w) => w.code !== "low_n").map((w) => `<div class="warn">${ICONS.warn} ${esc(w.text)}</div>`).join("")}
  ${d.carte && d.carte.dans === false && d.carte.session ? `<div class="warn">${ICONS.warn} ${esc(d.carte.retiree ? (d.carte.lps ? PARTIE_TXT : RETIREE_TXT)(d.carte.session) : d.carte.pas_encore ? PAS_ENCORE_TXT(d.carte.session) : absenteText(d.carte.session))}${d.carte.lps ? ` ${lpsPhrase()} ${SANTE_SUITE}` : ""}${apresHtml(d.carte.apres)}</div>` : ""}
  ${summaryBand(r, d)}
  <p class="small fhead-links"><label>Session <select id="sess">${years.map((y) => `<option ${y === r.session ? "selected" : ""}>${y}</option>`).join("")}</select></label>
      <button type="button" class="btn-sec fh-partager" data-partager="/formation/${esc(r.cod_aff_form)}">${ICONS.partager}<span>Partager</span></button><span data-partage-dit role="status"></span>
      · <a href="#/evolution/${encodeURIComponent(r.cod_aff_form)}">Évolution 4 ans →</a>${diplomeLinks(d.diplomes)}
      · <a href="${esc(r.fiche_url)}" data-cod="${esc(r.cod_aff_form)}" target="_blank" rel="noopener">Fiche Parcoursup ↗</a>${geo}</p>
  ${tabbed("fiche", [
    ["admission", "Y entrer", `
  ${d.warnings.filter((w) => w.code === "low_n").map((w) => `<div class="warn">${ICONS.warn} ${esc(w.text)}</div>`).join("")}
  ${reoFirst ? "" : enBrefCard(r, d, ANS)}
  ${prof ? "" : tauxTous}
  ${ifsiTestCard(d.aides)}
  ${reoFirst ? reoCard(d.reorientation) + ifsiFpcCard(d.aides) + (ifsiFpcCard(d.aides) ? "" : reoVaeCard()) : (store.get("profile", null) ? "" : ifsiFpcCard(d.aides))}
  ${reoFirst ? enBrefCard(r, d, ANS) : ""}
  ${plPlie ? "" : places}
  <div id="planb"></div>
  ${prof ? tauxTous : ""}
  ${plPlie ? pli(places, "Places réservées", `les taux fixés pour l'égalité d'accès${quotaLimite(d.quotas)}`) : ""}
  ${pli(`${appelCard(d.appel)}`, "Jusqu'où la liste a été appelée", "le rang du dernier candidat appelé, campagne par campagne")}
  ${pli(`${jpoCard(d.jpo)}`, "Portes ouvertes et webinaires : le détail", "dates, horaires et sources")}
  ${pli(`${decouvrirCard(d.immersion, d.handicap)}`, "Immersions, mini-stages, étudiants à qui parler")}
  ${pli(`${offerCard(r, d.apprentissage)}`, "Bon à savoir", offerList(r).map(([, t]) => esc(t.toLowerCase())).join(", ") || (d.apprentissage && d.apprentissage.length ? "offres en apprentissage" : "ni internat ni apprentissage signalés"))}
  <details class="more-card"><summary><strong>Plus de chiffres sur l'admission</strong> <span class="muted small">candidats par place, ${isReo(store.get("profile", null)) ? "" : "votre moyenne parmi les admis, "}moyennes de terminale des élèves entrés, ${d.prevision && !d.prevision.passee ? "prévision, " : ""}calendrier des propositions, lycées d'origine, étapes de la sélection, comparaison avec la filière, candidats hors terminale</span></summary>
  ${tensionCard(d.tension, r.session)}
  ${isReo(store.get("profile", null)) ? "" : moyenneCard(r)}
  ${ficheMoyennesCard(d.fiche_moyennes, r)}
  ${previsionCard(d.prevision)}
  ${reoFirst ? "" : reoCard(d.reorientation) + (store.get("profile", null) ? ifsiFpcCard(d.aides) : "")}
  ${timingCard(r, d.history)}
  ${lyceeHere(r)}
  <div class="card"><h2>Entonnoir · trois étapes distinctes ${tip("funnel")}</h2>
  <div class="grid3">
    ${stageCard("1 · Candidatures (vœux)", ["voe_tot", "nb_voe_pp", "nb_voe_pc", "voe_tot_f"], r, r.subwish_flag ? "Sous-vœu : effectifs partagés, non additionnables. " + tip("subwish") : "Unité : vœux, pas candidats uniques.")}
    ${stageCard("2 · Classés & proposés", ["nb_cla_pp", "nb_cla_pc", "prop_tot", "ran_grp1"], r)}
    ${stageCard("3 · Admis", ["acc_tot", "acc_pp", "acc_pc", "acc_neobac", "acc_term", "acc_brs"], r)}
  </div>
  </div>
  <div class="card"><h2>Position dans la filière · ${esc(r.fil_lib_voe_acc)} ${tip("peers")}</h2>
    <div class="legend"><span><i style="background:var(--range)"></i>p10–p90</span><span><i style="background:var(--box)"></i>p25–p75</span><span>│ médiane</span><span><i style="background:var(--ink);border-radius:50%"></i>cette formation (creux = hors référence)</span></div>
    ${d.peers.map((p) => `<div class="bench"><div>${esc(META.peer_metrics[p.metric]?.label || p.metric)}<div class="muted small">${pct(p.value)}</div></div>
      <div>${benchBar(p)}</div>
      <div class="num">${p.peer_percentile != null ? `<strong>P${fmt(p.peer_percentile)}</strong>` : `<span class="muted small">${p.value == null ? "n.d." : "hors réf."}</span>`}
      <div class="muted small">n=${fmt(p.n_peers)}${p.unstable ? " instable" : ""}</div></div></div>`).join("")}
  </div>
  </details>
`],
    ["jury", "Ce que regarde le jury", juryHtml, ANS.jury],
    ["cout", "Combien ça coûte", coutCard(d.vie, r) + transportsCard(d.vie) + aidesCard(d.aides, d.vie) + apprentiCard(d.apprenti, isReo(store.get("profile", null))), ANS.cout],
    ["reussite", "Réussir et poursuivre", `
  ${recoCard(d.reconnaissance)}
  ${handicapCard(d.handicap)}
  ${successCard(d.success)}
  ${masterCard(d.master)}
  ${passerellesCard(d.passerelles)}
  ${licenceMasterCard(d.licence_master)}
  ${butCard(d.but)}`, ANS.reussite],
    // audit PR 5: the jobs first (Onisep), then the published insertion, then the robustesse model (its detail folded)
    ["emploi", "Emploi et métiers", `
  ${lmJobsHint(d.licence_master)}
  ${metiersCard(d.metiers)}
  ${apresCard(d.observee, d.robustesse)}
  ${insertionCard(d.insertion)}
  ${d.bachelor ? bachelorCard(d.bachelor) : ""}
  ${apprentiInsertionCard(d.apprenti)}
  ${salairesCard(d.salaires, d.cereq)}
  ${cereqCard(d.cereq, ownInsertion(d), d.observee && d.observee.emploi)}
  ${formationRobustesseCard(d.robustesse, robPub(d, r))}`, ANS.emploi],
    ["historique", "Historique", `
  <div class="card"><h2>Historique de la lignée ${tip("lineage")}</h2><p class="muted small">Code de l'établissement (UAI) : ${esc(r.cod_uai)}</p><div class="scroll"><table>
    <tr><th>Session</th><th>Code Parcoursup</th><th>Libellé</th><th>Lien vers la campagne suivante</th><th class="num">Admis</th><th class="num">Taux d'accès</th></tr>
    ${d.history.map((h) => `<tr><td><a href="#/f/${esc(h.cod_aff_form)}/${h.session}">${h.session}</a></td><td>${esc(h.cod_aff_form)}</td><td>${esc(h.lib_for_voe_ins)}</td>
      <td>${h.link_to_next ? lineageBadge(h.link_to_next) : `<span class="muted small">—</span>`}</td><td class="num">${fmt(h.acc_tot)}</td><td class="num">${pct(h.taux_acces_ens)}</td></tr>`).join("")}
  </table></div>${ruptureNote(d.history.map((h) => h.session))}</div>`, ANS.historique],
  ])}${nextSteps("formation", /^https:\/\//.test(r.fiche_url || "") ? [{ href: r.fiche_url, text: "Lire les attendus et les critères du jury sur la fiche Parcoursup : c'est elle qui fait foi" }] : [])}${feedbackBox("fiche")}${reportLink(r.cod_aff_form)}`;
  $view.querySelectorAll('.summary [data-goto="admission"]:not([data-goto-card])').forEach((b) => { b.dataset.gotoCard = "taux-tous"; });   // sprint 9: the tiles of the rate and of the admits open the fold that holds them
  bindTabs("fiche");
  bindCriteres(d.criteres);
  fillTransports(d.vie);
  document.getElementById("sess").onchange = (e) => listeVers(e.target, `#/f/${r.cod_aff_form}/${e.target.value}`);
  loadPlanB(r.cod_aff_form);
  // an in-place refresh: the fiche stays on screen; a failed reload says so above it, never a blank page (Codex, PR #88)
  const refreshFiche = () => viewFormation(cod, session, true).catch((e) => {
    $view.querySelectorAll(":scope > .warn").forEach((w) => w.remove());
    $view.insertAdjacentHTML("afterbegin", `<div class="warn">${esc(e.message)}</div>`);
  });
  // audit 8 sixth pass (A1): the in-place refresh redraws the page; the button that held the keyboard focus gets it back
  // January 2027: while another year chosen at the keyboard is being read, this one is not drawn again over it, under the other's address:
  // the two buttons alone say what was done, and the page that comes says it too
  const enRoute = () => {
    document.getElementById("bask").textContent = basket.get().includes(r.cod_aff_form) ? "Retirer du comparateur" : "Comparer";
    $view.querySelectorAll(".fhead [data-voeu]").forEach((el) => { el.outerHTML = voeuButton(el.dataset.voeu, true); });
    bindVoeuButton(refocus(`[data-voeu="${r.cod_aff_form}"]`));
    listeVers.part.suit();
    return Promise.resolve();
  };
  const refocus = (sel) => () => { const seq = routeSeq; return (listeVers.part ? enRoute() : refreshFiche()).then(() => { const el = seq === routeSeq && $view.querySelector(listeVers.quitte ? "#sess" : sel); if (el) el.focus(); }); };      // « Session » changed since: the student is there
  document.getElementById("bask").onclick = () => { basket.toggle(r.cod_aff_form); basket.nomme({ [r.cod_aff_form]: basketNom(r.lib_for_voe_ins, r.g_ea_lib_vx) }); refocus("#bask")(); };
  bindVoeuButton(refocus(`[data-voeu="${r.cod_aff_form}"]`));
}

