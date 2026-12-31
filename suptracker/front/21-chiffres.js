// ---- Comprendre l'appel and the selectivity matrix (owner's request, 2026-11-09) ----
// SupCompass prepares the choice of vœux: the student has no rank yet, and none is asked. Every figure is published (SIES)
// or computed from published counts and says so; never a chance of admission.
const APPEL_NOTE = "Des campagnes passées, pas des chances d'admission : vous n'avez pas encore de rang, ces chiffres montrent comment la liste a été appelée.";
// how far the list of one formation was called, campaign by campaign (the calling groups split the candidates: their
// last-called ranks add up to the candidates called)
function appelCard(rows) {
  const ok = (rows || []).filter((r) => r.groupes && r.groupes.length);
  if (!ok.length) return "";
  const last = ok[ok.length - 1], called = last.groupes.reduce((a, g) => a + g.rang, 0);
  const lead = last.toute_la_liste
    ? `En ${esc(last.session)}, la liste a été appelée <strong>jusqu'au dernier</strong> des ${fmt(last.classes)} candidats classés. Les candidats déjà partis avant leur tour ne reçoivent rien : ce n'est ni le nombre de propositions, ni le taux d'accès`
    : last.profondeur != null ? `En ${esc(last.session)}, la liste a été appelée jusqu'au rang <strong>${fmt(called)}</strong> sur ${fmt(last.classes)} candidats classés (${pct(last.profondeur)} de la liste). Les candidats déjà partis avant leur tour ne reçoivent rien : ce n'est ni le nombre de propositions, ni le taux d'accès` : "";
  const places = last.places && called > last.places ? `. Pour ${fmt(last.places)} places, la liste descend bien au-delà du nombre de places, car beaucoup de candidats choisissent une autre formation` : "";
  // audit 8 eleventh pass (M. Dubois m4): the places are their own sentence, never glued to « ni le taux d'accès »
  return `<div class="card"><h2>Jusqu'où la liste a-t-elle été appelée ?</h2>
    <p class="small">Le jury classe les candidats ; les propositions partent dans l'ordre du classement, au fil des places libérées. Le rang du dernier appelé de chaque groupe d'appel est publié.</p>
    ${lead ? `<p class="info">${lead}${places}.</p>` : ""}
    ${ruptureNote(ok.map((r) => r.session).sort(), RUPT_RANGS, "ne comparez pas les rangs et la part de la liste appelée de part et d'autre")}
    ${narrow() ? `<details class="more-card"><summary>Le détail ${ok.length > 1 ? `des ${fmt(ok.length)} campagnes` : "de la campagne"}</summary>` : ""}
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Session</th><th class="num">Candidats</th><th class="num">Classés</th><th>Rang du dernier appelé</th><th class="num">Jusqu'où la liste a été appelée</th><th class="num">Places</th></tr>
      ${ok.map((r) => `<tr><td data-label="Session">${esc(r.session)}</td><td class="num" data-label="Candidats">${fmt(r.candidats)}</td><td class="num" data-label="Classés">${fmt(r.classes)}</td>
        <td data-label="Rang du dernier appelé">${r.groupes.map((g) => `${esc(g.label || "Groupe")} : <span class="nowrap">rang ${fmt(g.rang)}</span>`).join("<br>")}</td>
        <td class="num" data-label="Jusqu'où la liste a été appelée">${r.toute_la_liste ? "toute la liste" : pct(r.profondeur)}</td><td class="num" data-label="Places">${fmt(r.places)}</td></tr>`).join("")}</table></div>
    <p class="muted small">${APPEL_NOTE} Jusqu'où la liste a été appelée : somme des rangs des derniers appelés de chaque groupe, divisée par le nombre de classés (calcul à partir des effectifs publiés). <a href="#/comprendre">Comprendre l'appel →</a></p>${narrow() ? "</details>" : ""}</div>`;
}
async function viewComprendre() {
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  const d = await api("/api/comprendre");
  if ((typeof routeSeq === "number" && seq !== routeSeq) || !/^#\/comprendre/.test(location.hash)) return;
  const ts = d.types.filter((t) => t.n >= 20);
  const bts = d.types.find((t) => t.diplome === "BTS - BTSA - BTSM");
  $view.innerHTML = `<div class="card"><h1>Comprendre l'appel</h1>
    <p>Avant de choisir vos vœux, trois chiffres à ne pas confondre :</p>
    <ul class="offer-list">
      <li><strong>Le taux d'accès</strong> : la part des candidats classés assez haut pour recevoir une proposition, en phase principale. Un taux bas peut venir du grand nombre de candidats pour les places, pas seulement du niveau demandé (voir la <a href="#/selectivite">vraie sélectivité</a>).</li>
      <li><strong>Le rang du dernier appelé</strong> : chaque formation classe ses candidats ; les propositions partent dans l'ordre du classement, au fil des places libérées. Le rang du dernier candidat appelé l'an passé est publié pour chaque groupe d'appel.</li>
      <li><strong>La position en liste d'attente</strong> : elle n'existera qu'après vos vœux, pendant la phase d'admission, et elle avance chaque jour au fil des désistements.</li>
    </ul>
    <p class="muted small">${APPEL_NOTE}</p></div>
  <div class="card"><h2>Jusqu'où les listes ont été appelées, par type de diplôme (${esc(d.session)})</h2>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Type de diplôme</th><th class="num">Formations</th><th class="num">Jusqu'où la liste a été appelée (médiane)</th><th class="num">Formations ayant appelé toute leur liste</th></tr>
      ${ts.map((t) => `<tr><td data-label="Type de diplôme">${esc(t.diplome)}</td><td class="num" data-label="Formations">${fmt(t.n)}</td>
        <td class="num" data-label="Jusqu'où la liste a été appelée (médiane)">${pct(t.profondeur_mediane)}</td><td class="num" data-label="Formations ayant appelé toute leur liste">${pct(t.part_toute_la_liste)}</td></tr>`).join("")}</table></div>
    <p class="muted small">Médiane sur les formations du type, calculée à partir des effectifs publiés (rangs des derniers appelés et candidats classés). Types d'au moins 20 formations.</p></div>
  <div class="card"><h2>Quand arrivent les propositions ?</h2>
    ${bts && bts.calendrier[0] != null ? `<p class="info">Une liste qui bouge lentement les premiers jours est normale : dans la moitié des BTS, ${pct(bts.calendrier[0])} au plus des futurs admis avaient leur proposition dès l'ouverture ; ${pct(bts.calendrier[1])} l'avaient avant les résultats du bac.</p>` : ""}
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Type de diplôme</th><th class="num">Dès l'ouverture</th><th class="num">Avant les résultats du bac</th><th class="num">Avant la fin de la phase principale</th></tr>
      ${ts.map((t) => `<tr><td data-label="Type de diplôme">${esc(t.diplome)}</td>${t.calendrier.map((v, i) => `<td class="num" data-label="${["Dès l'ouverture", "Avant les résultats du bac", "Avant la fin de la phase principale"][i]}">${pct(v)}</td>`).join("")}</tr>`).join("")}</table></div>
    <p class="muted small">Part des admis qui avaient déjà reçu leur proposition à chaque étape, publiée pour chaque formation ; médiane sur les formations du type qui ont des admis.</p></div>`;
  $view.dataset.rendered = "comprendre";
}
// ---- Observatoire (owner, 2026-11-19): three national overviews of the published figures, read for nobody ----
// Vœux par place = the vœux / the places SUMMED over a type (vœux, never people); the access rate is the MEDIAN of the
// official rates (never recomputed); the same-académie share counts nouveau bachelier admits (people) only. Never a chance: the
// académies and the types are ranked, never the formations. Île-de-France's three académies are ONE bubble on the map (their
// centres are a few km apart: `ile_de_france`, summed by the server), each keeps its row in the table.
const OBS_DEFAULT = ["BTS - BTSA - BTSM", "Licence", "BUT", "Écoles d'ingénieurs", "CPGE scientifique"];
const OBS_MAX = 5;
// five series at most, each with its own dash AND a shade of the ramp that keeps 3:1 on the card (--c5/--c6 are too light)
const OBS_SERIES = [["var(--c1)", ""], ["var(--c2)", "6 4"], ["var(--c3)", "2 3"], ["var(--c4)", "8 3 2 3"], ["var(--c2)", "12 3 2 3 2 3"]];   // reviewer: five distinct dashes (the fifth was dotted like the third)
const obsUI = { types: null, type: null };
const obsArrow = (a, b, f) => `${f(a)} → ${f(b)}`;
// four classes from the quartiles of the values shown (fixed rule): radius AND shade, never the shade alone
function obsClasses(values) {
  const v = values.filter((x) => x != null).sort((a, b) => a - b);
  if (!v.length) return { cuts: [], of: () => 0 };
  const q = (p) => v[Math.min(v.length - 1, Math.floor(p * v.length))];
  const cuts = [q(0.25), q(0.5), q(0.75)];
  return { cuts, of: (x) => cuts.filter((c) => x >= c).length };
}
const OBS_R = [6, 8, 10.5, 13], OBS_FILL = ["var(--c5)", "var(--c4)", "var(--c2)", "var(--c1)"];
// a light silhouette of metropolitan France and Corsica (coarse coastline and borders, [lat, lon]): a landmark only, never data
const OBS_FRANCE = [[[51.05, 2.37], [50.7, 3.2], [50.3, 4.1], [50.14, 4.83], [49.8, 4.9], [49.52, 5.8], [49.1, 6.7], [48.97, 8.23], [48.58, 7.8],
  [47.59, 7.59], [47.0, 6.9], [46.4, 6.1], [46.2, 6.1], [45.83, 6.86], [45.1, 7.0], [44.1, 7.7], [43.78, 7.5], [43.55, 7.0], [43.1, 5.9], [43.3, 5.37],
  [43.45, 4.6], [43.4, 3.7], [43.0, 3.05], [42.5, 3.13], [42.45, 2.4], [42.7, 1.8], [42.8, 0.6], [43.0, -0.8], [43.37, -1.78], [44.0, -1.4],
  [44.66, -1.25], [45.6, -1.2], [46.15, -1.15], [46.5, -1.8], [47.27, -2.2], [47.5, -3.1], [47.85, -4.3], [48.4, -4.79], [48.75, -3.5],
  [48.65, -2.0], [48.64, -1.5], [49.7, -1.9], [49.65, -1.3], [49.3, -0.3], [49.5, 0.1], [49.93, 1.08], [50.2, 1.6], [50.73, 1.6], [50.95, 1.85]],
  [[43.0, 9.4], [42.7, 9.45], [42.0, 9.55], [41.4, 9.2], [41.6, 8.8], [42.0, 8.6], [42.5, 8.65], [42.97, 9.35]]];
function obsMap(d, typ) {
  const dem = d.demande[typ] || {}, idf = d.ile_de_france, idfRow = idf.demande[typ];
  const pts = d.academies.filter((a) => a.metropole && !idf.academies.includes(a.cle) && dem[a.cle] && dem[a.cle].voeux_par_place != null)
    .map((a) => ({ name: a.academie, lat: a.lat, lon: a.lon, v: dem[a.cle].voeux_par_place }));
  if (idfRow && idfRow.voeux_par_place != null) {
    const ia = d.academies.filter((a) => idf.academies.includes(a.cle) && a.lat != null);
    if (ia.length) pts.push({ name: "Île-de-France (Paris, Créteil, Versailles)", lat: ia.reduce((s, a) => s + a.lat, 0) / ia.length,
      lon: ia.reduce((s, a) => s + a.lon, 0) / ia.length, v: idfRow.voeux_par_place });
  }
  const cls = obsClasses(pts.map((p) => p.v));
  const X = (lon) => 16 + (lon + 5.2) * 0.688 * 32, Y = (lat) => 16 + (51.3 - lat) * 32;
  const land = OBS_FRANCE.map((ring) => `<path class="obs-land" d="${ring.map(([la, lo], i) => `${i ? "L" : "M"}${X(lo).toFixed(1)},${Y(la).toFixed(1)}`).join("")}Z"/>`).join("");
  const named = new Set([...pts].sort((a, b) => b.v - a.v).filter((_, i, a) => i < 3 || i >= a.length - 3).map((p) => p.name));
  const dots = pts.sort((a, b) => a.v - b.v).map((p) => { const k = cls.of(p.v);
    return `<circle cx="${X(p.lon).toFixed(1)}" cy="${Y(p.lat).toFixed(1)}" r="${OBS_R[k]}" fill="${OBS_FILL[k]}" stroke="var(--surface)" stroke-width="1.5"><title>${esc(p.name)} : ${fmt(p.v, 1)} vœux par place</title></circle>`; }).join("")
    + pts.filter((p) => named.has(p.name)).map((p) => { const left = p.lon > 5.5;
      return `<text class="obs-name" x="${(X(p.lon) + (left ? -16 : 16)).toFixed(1)}" y="${(Y(p.lat) + 4).toFixed(1)}" text-anchor="${left ? "end" : "start"}">${esc(p.name.startsWith("Île-de-France") ? "Île-de-France" : p.name)} ${fmt(p.v, 1)}</text>`; }).join("");
  const bounds = cls.cuts.length ? [`moins de ${fmt(cls.cuts[0], 1)}`, `${fmt(cls.cuts[0], 1)} à ${fmt(cls.cuts[1], 1)}`, `${fmt(cls.cuts[1], 1)} à ${fmt(cls.cuts[2], 1)}`, `${fmt(cls.cuts[2], 1)} et plus`] : [];
  return `<svg class="obs-map" viewBox="0 0 360 340" role="img" aria-label="Carte des académies de métropole : vœux par place, ${esc(typ)}, campagne ${esc(d.session)}">${land}${dots}</svg>
    <div class="legend obs-legend">${bounds.map((b, k) => `<span><svg viewBox="0 0 28 28" aria-hidden="true"><circle cx="14" cy="14" r="${OBS_R[k]}" fill="${OBS_FILL[k]}"/></svg>${b}</span>`).join("")}<span class="muted">vœux par place</span></div>`;
}
function obsDemande(d) {
  const typ = obsUI.type, dem = d.demande[typ] || {};
  const rows = d.academies.map((a) => ({ a, x: dem[a.cle] })).filter((r) => r.x);
  const known = rows.filter((r) => r.x.voeux_par_place != null).sort((p, q) => q.x.voeux_par_place - p.x.voeux_par_place);
  const apart = d.academies.filter((a) => !a.metropole && dem[a.cle]);
  const hi = known[0], lo = known[known.length - 1];
  const line = (r) => `<tr><td data-label="Académie">${esc(acadLabel(r.a.academie))}</td><td class="num" data-label="Vœux par place">${r.x.voeux_par_place == null ? "trop peu de formations" : fmt(r.x.voeux_par_place, 1)}</td>
    <td class="num" data-label="Vœux">${fmt(r.x.voeux)}</td><td class="num" data-label="Places">${fmt(r.x.places)}</td><td class="num" data-label="Formations">${fmt(r.x.formations)}</td></tr>`;
  return `${hi && lo && hi !== lo ? `<p>De <strong>${fmt(lo.x.voeux_par_place, 1)}</strong> vœux par place (${esc(acadLabel(lo.a.academie))}) à <strong>${fmt(hi.x.voeux_par_place, 1)}</strong> (${esc(acadLabel(hi.a.academie))}).</p>` : ""}
    ${obsMap(d, typ)}
    ${apart.length ? `<p class="small">Pas sur la carte (outre-mer, étranger) : ${apart.map((a) => `${esc(acadLabel(a.academie))} ${dem[a.cle].voeux_par_place == null ? "(trop peu de formations)" : fmt(dem[a.cle].voeux_par_place, 1)}`).join(" · ")}.</p>` : ""}
    <details><summary>Toutes les académies (${fmt(rows.length)})</summary>
      <div class="scroll"><table class="stack"><tr class="stack-head"><th>Académie</th><th class="num">Vœux par place</th><th class="num">Vœux</th><th class="num">Places</th><th class="num">Formations</th></tr>
      ${[...known, ...rows.filter((r) => r.x.voeux_par_place == null)].map(line).join("")}</table></div></details>`;
}
function obsTrend(d) {
  const sel = d.tendances.filter((t) => obsUI.types.includes(t.diplome));
  const series = sel.map((t, i) => ({ name: t.diplome, color: OBS_SERIES[i][0], dash: OBS_SERIES[i][1], values: t.serie.map((x) => x.voeux_par_place) }));
  const max = Math.max(1, ...series.flatMap((x) => x.values.filter((v) => v != null)));
  return lineChart(d.sessions, series, { yMax: 4 * Math.ceil(max / 4), unit: "" }) + lineLegend(series);
}
// ---- Observatoire: who the admits are (owner, 2026-11-19). Published counts summed by the server over coherent rows; the
// rows of types under d.seuils.type formations are folded; the girls' share among the vœux sits beside the admits' (vœux, not
// people); bac routes keep their --voie-* token AND their name; mentions use the neutral ramp. Never a chance or a requirement.
// the OBS_SHOWN types with the most formations are shown (in the section's own order), the others folded: a fixed rule, never a figure
const OBS_SHOWN = 10;
function obsSplit(rows, d, line) {
  const top = new Set([...rows].sort((a, b) => b.formations - a.formations || a.diplome.localeCompare(b.diplome, "fr")).slice(0, OBS_SHOWN).map((r) => r.diplome));
  const big = rows.filter((r) => top.has(r.diplome)), small = rows.filter((r) => !top.has(r.diplome));
  return `<ul class="obs-bars">${big.map(line).join("")}</ul>`
    + (small.length ? `<details><summary>Les autres types de formation (${fmt(small.length)})</summary><ul class="obs-bars">${small.map(line).join("")}</ul></details>` : "");
}
const obsKnown = (rows, key) => rows.filter((r) => r.diplome !== OBS_TOUS && key(r) != null);
const OBS_TOUS = "Toutes les formations";
function obsFilles(d) {
  const rows = obsKnown(d.filles, (r) => r.part_admis), tous = d.filles.find((r) => r.diplome === d.tous);
  const big = rows.filter((r) => r.formations >= d.seuils.type);   // the gap is read on the types followed elsewhere on the page
  const gap = big.length ? Math.max(...big.map((r) => Math.abs(r.part_admis - r.part_voeux))) : null;
  const line = (r) => `<li><span class="obs-lab">${esc(r.diplome)}</span><span class="obs-dumb" aria-hidden="true"><i class="obs-mid"></i><i class="obs-v" style="left:${r.part_voeux}%"></i><i class="obs-a" style="left:${r.part_admis}%"></i></span><span class="obs-val"><strong>${pct(r.part_admis)}</strong><span class="small muted">vœux ${pct(r.part_voeux)}</span></span></li>`;
  return `<section class="card" aria-labelledby="obs-f"><h2 id="obs-f">Filles et garçons (${esc(d.session)})</h2>
    ${tous && tous.part_admis != null ? `<p>Les filles font <strong>${pct(tous.part_admis)}</strong> des admis (${fmt(tous.admises)} sur ${fmt(tous.admis)}).</p>` : ""}
    <div class="legend obs-key"><span><i class="obs-v-key"></i>parmi les vœux</span><span><i class="obs-a-key"></i>parmi les admis</span><span class="muted">trait : 50 %</span></div>
    ${obsSplit(rows, d, line)}
    ${gap != null ? `<p class="small">Dans les types d'au moins ${fmt(d.seuils.type)} formations, la part de filles parmi les admis est à ${fmt(gap, 1)} points au plus de leur part parmi les vœux.</p>` : ""}
    <p class="muted small">Filles parmi tous les admis, et vœux de filles parmi tous les vœux confirmés : des vœux, pas des personnes. Calcul sur les effectifs publiés, additionnés par type.</p></section>`;
}
function obsBacs(d) {
  const rows = obsKnown(d.bacs, (r) => r.part_general), tous = d.bacs.find((r) => r.diplome === d.tous);
  const seg = (r) => [["general", "bg"], ["techno", "bt"], ["pro", "bp"]].map(([k, v]) => `<i style="width:${r[`part_${k}`]}%;background:var(--voie-${v})"></i>`).join("");
  const line = (r) => `<li><span class="obs-lab">${esc(r.diplome)}</span><span class="obs-stack" aria-hidden="true">${seg(r)}</span><span class="obs-val"><strong>${pct(r.part_techno)} · ${pct(r.part_pro)}</strong><span class="sr-only">bac techno, bac pro ; bac général ${pct(r.part_general)}</span></span></li>`;
  return `<section class="card" aria-labelledby="obs-b"><h2 id="obs-b">Bac général, techno ou pro : le bac des admis (${esc(d.session)})</h2>
    ${tous && tous.part_techno != null ? `<p>Parmi les admis nouveaux bacheliers, <strong>${pct(tous.part_techno)}</strong> ont un bac techno et <strong>${pct(tous.part_pro)}</strong> un bac pro.</p>` : ""}
    <div class="legend obs-key"><span><i style="background:var(--voie-bg)"></i>bac général</span><span><i style="background:var(--voie-bt)"></i>bac techno</span><span><i style="background:var(--voie-bp)"></i>bac pro</span><span class="muted">à droite : techno · pro</span></div>
    ${obsSplit(rows, d, line)}
    <p class="small">Une part faible veut dire « rare », jamais « fermé ». Chaque fiche formation donne aussi le chiffre de votre bac, dans « Y entrer ».</p>
    <p class="muted small">Admis nouveaux bacheliers seulement (ceux qui viennent d'avoir leur bac), calcul sur les effectifs publiés, additionnés par type.</p></section>`;
}
const OBS_MENTIONS = [["sansmention", "sans mention", "var(--c6)"], ["ab", "assez bien", "var(--c5)"], ["b", "bien", "var(--c4)"], ["tb", "très bien", "var(--c2)"], ["tbf", "félicitations", "var(--c1)"]];
function obsMentions(d) {
  const rows = d.mentions.filter((r) => r.diplome !== d.tous && r.lecture), tous = d.mentions.find((r) => r.diplome === d.tous);
  const line = (r) => `<li><span class="obs-lab">${esc(r.diplome)}</span><span class="obs-stack" aria-hidden="true">${OBS_MENTIONS.map(([k, , c]) => `<i style="width:${r.lecture.parts[k]}%;background:${c}"></i>`).join("")}</span><span class="obs-val"><strong>${r.avant.tb_plus == null ? "" : `${pct(r.avant.tb_plus)} → `}${pct(r.lecture.tb_plus)}</strong><span class="sr-only">très bien ou plus${r.avant.tb_plus == null ? "" : `, ${esc(d.mentions_avant)} puis ${esc(d.session)}`} ; ${OBS_MENTIONS.map(([k, lab]) => `${lab} ${pct(r.lecture.parts[k])}`).join(", ")}</span></span></li>`;
  return `<section class="card" aria-labelledby="obs-m"><h2 id="obs-m">Les mentions au bac des admis (${esc(d.mentions_avant)} → ${esc(d.session)})</h2>
    ${tous && tous.lecture ? `<p><strong>${pct(tous.lecture.tb_plus)}</strong> des admis nouveaux bacheliers avaient « très bien » ou « très bien avec félicitations » en ${esc(d.session)}${tous.avant.tb_plus != null ? ` (${pct(tous.avant.tb_plus)} en ${esc(d.mentions_avant)})` : ""}.</p>` : ""}
    <div class="legend obs-key">${OBS_MENTIONS.map(([, lab, c]) => `<span><i style="background:${c}"></i>${lab}</span>`).join("")}<span class="muted">à droite : très bien ou plus, ${esc(d.mentions_avant)} → ${esc(d.session)}</span></div>
    ${obsSplit(rows, d, line)}
    <p class="small">Une mention fréquente chez les admis ne dit pas qu'elle est exigée : ce sont les admis passés, ni le niveau demandé ni vos chances.</p>
    <p class="muted small">Admis nouveaux bacheliers seulement. Les mentions ne sont pas publiées par série de bac. Calcul sur les effectifs publiés, additionnés par type ; le nombre de formations d'un type change d'une année à l'autre.</p></section>`;
}
async function viewObservatoire() {
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  // owner, 2026-11-20: opened at /observatoire, the server's summary ([data-seo]) stays until the page replaces it
  if (!$view.querySelector("[data-seo]")) $view.innerHTML = `<div class="card"><h1>Observatoire des formations</h1><p class="muted">Chargement des chiffres…</p></div>`;
  const d = await api("/api/observatoire");
  if (typeof routeSeq === "number" && seq !== routeSeq) return;
  // still on this page: the hash route, or the indexable address /observatoire (no hash yet)
  if (!/^#\/observatoire/.test(location.hash) && !(!location.hash.slice(1) && /^\/observatoire\/?$/.test(location.pathname))) return;
  const first = d.sessions[0], last = d.session, T = d.tendances;
  const obsCut = ruptureCut(d.sessions);                     // sprint A3: the median access rate is not followed across it
  if (!obsUI.types) obsUI.types = OBS_DEFAULT.filter((t) => T.some((x) => x.diplome === t));
  const types = [d.tous, ...T.map((t) => t.diplome), ...Object.keys(d.demande).filter((k) => k !== d.tous && !T.some((t) => t.diplome === k)).sort((a, b) => a.localeCompare(b, "fr"))]
    .filter((k) => d.demande[k] && Object.values(d.demande[k]).some((x) => x.voeux_par_place != null));
  if (!types.includes(obsUI.type)) obsUI.type = types.includes("BUT") ? "BUT" : types[0];
  const up = T.filter((t) => t.serie[t.serie.length - 1].voeux_par_place > t.serie[0].voeux_par_place).length;
  const tous = d.proximite.find((p) => p.diplome === d.tous);
  const prox = d.proximite.filter((p) => p.diplome !== d.tous && p.part_meme_academie != null);
  const bar = (p) => `<li><span class="obs-lab">${esc(p.diplome)}</span><span class="obs-bar" aria-hidden="true"><i style="width:${Math.max(0, Math.min(100, p.part_meme_academie))}%"></i></span><strong>${pct(p.part_meme_academie)}</strong></li>`;
  const big = prox.filter((p) => p.formations >= d.seuils.type), small = prox.filter((p) => p.formations < d.seuils.type);
  const noProx = d.proximite.filter((p) => p.part_meme_academie == null).length;
  $view.innerHTML = `<section class="hero obs-hero"><h1>Observatoire des formations</h1>
      <p>Six regards sur toutes les formations, à partir des chiffres publiés par le ministère (SIES) pour les campagnes ${esc(first)} à ${esc(last)}.</p>
      <p class="small">Ces chiffres décrivent les années passées pour l'ensemble des candidats. Ce ne sont pas vos chances.</p></section>
    <section class="card" aria-labelledby="obs-t"><h2 id="obs-t">Les vœux par place, de ${esc(first)} à ${esc(last)}</h2>
      <p>Les vœux par place ont augmenté dans <strong>${fmt(up)}</strong> types de formation sur ${fmt(T.length)}.</p>
      <div id="obs-trend">${obsTrend(d)}</div>
      <details class="obs-choose"><summary>Choisir les types du graphique (${OBS_MAX} au plus)</summary>
      <div class="obs-pills" role="group" aria-label="Types de formation sur le graphique (${OBS_MAX} au plus)">${T.map((t) =>
        `<button type="button" data-obs-type="${esc(t.diplome)}" aria-pressed="${obsUI.types.includes(t.diplome)}">${esc(t.diplome)}</button>`).join("")}</div>
      <p class="small muted" id="obs-max" hidden>${OBS_MAX} types au plus sur le graphique : retirez-en un d'abord.</p></details>
      <details><summary>Le tableau de tous les types (${fmt(T.length)})</summary>
      <div class="scroll"><table class="stack"><tr class="stack-head"><th>Type de formation</th><th class="num">Formations</th><th class="num">Vœux par place</th><th class="num">Taux d'accès médian</th></tr>
      ${T.map((t) => { const a = t.serie[0], b = t.serie[t.serie.length - 1];
        return `<tr><td data-label="Type de formation">${esc(t.diplome)}</td><td class="num" data-label="Formations">${obsArrow(a.formations, b.formations, fmt)}</td>
        <td class="num" data-label="Vœux par place">${obsArrow(a.voeux_par_place, b.voeux_par_place, (v) => fmt(v, 1))}</td><td class="num" data-label="Taux d'accès médian">${obsCut > 0 ? `${pct(b.taux_median)} <span class="muted small">en ${esc(b.session)}</span><div class="muted small">avant, autre calcul : ${obsArrow(a.taux_median, t.serie[obsCut - 1].taux_median, pct)}</div>` : obsArrow(a.taux_median, b.taux_median, pct)}</td></tr>`; }).join("")}</table></div>${ruptureNote(d.sessions)}</details>
      <p class="muted small">Vœux par place : les vœux de la phase principale divisés par les places, additionnés sur toutes les formations du type. Le concours commun à sept Sciences Po (huit sites), qui publie une seule liste de candidats, est compté une seule fois. Les autres concours communs (écoles d'ingénieurs, de commerce, vétérinaires) sont comptés dans chaque école. Ce sont des vœux, pas des personnes. ${esc(d.prudence)}</p>
      <p class="muted small">Taux d'accès médian : la moitié des formations du type ont un taux d'accès officiel plus haut, l'autre moitié plus bas. Le nombre de formations change d'une année à l'autre. Types d'au moins ${fmt(d.seuils.type)} formations chaque année.</p></section>
    <section class="card" aria-labelledby="obs-d"><h2 id="obs-d">Où la demande est la plus forte (${esc(last)})</h2>
      <label class="obs-select">Type de formation <select id="obs-type">${types.map((k) => `<option value="${esc(k)}"${k === obsUI.type ? " selected" : ""}>${esc(k)}</option>`).join("")}</select></label>
      <div id="obs-dem">${obsDemande(d)}</div>
      <p class="muted small">Vœux par place de chaque académie : vœux et places additionnés sur ses formations du type. Pas de chiffre sous ${fmt(d.seuils.academie_formations)} formations ou ${fmt(d.seuils.academie_places)} places. Une demande forte ne dit pas qu'une formation est difficile : regardez son taux d'accès.</p></section>
    <section class="card" aria-labelledby="obs-p"><h2 id="obs-p">Rester près de chez soi ou partir loin (${esc(last)})</h2>
      ${tous && tous.part_meme_academie != null ? `<p><strong>${pct(tous.part_meme_academie)}</strong> des admis nouveaux bacheliers venaient de l'académie de leur formation (${fmt(tous.meme_academie)} sur ${fmt(tous.admis_neobac)}).</p>` : ""}
      <ul class="obs-bars">${big.map(bar).join("")}</ul>
      ${small.length ? `<details><summary>Les types de moins de ${fmt(d.seuils.type)} formations (${fmt(small.length)})</summary><ul class="obs-bars">${small.map(bar).join("")}</ul></details>` : ""}
      <p class="muted small">Part des admis nouveaux bacheliers (ceux qui viennent d'avoir leur bac) qui venaient de la même académie que la formation, calculée sur les effectifs publiés. Elle n'est pas publiée pour les autres admis. ${noProx ? `${fmt(noProx)} type${noProx > 1 ? "s ont" : " a"} moins de ${fmt(d.seuils.min_neobac)} admis nouveaux bacheliers ou moins de ${fmt(d.seuils.proximite_formations)} formations : pas de chiffre.` : ""}</p></section>
    ${obsFilles(d)}
    ${obsBacs(d)}
    ${obsMentions(d)}
    ${nextSteps("observatoire")}`;
  $view.dataset.rendered = "observatoire";
  $view.querySelectorAll("[data-obs-type]").forEach((b) => { b.onclick = () => {
    const t = b.dataset.obsType, on = obsUI.types.includes(t);
    const note = document.getElementById("obs-max");
    if (!on && obsUI.types.length >= OBS_MAX) { if (note) note.hidden = false; return; }
    if (note) note.hidden = true;
    obsUI.types = on ? obsUI.types.filter((x) => x !== t) : [...obsUI.types, t];
    b.setAttribute("aria-pressed", String(!on));
    const box = document.getElementById("obs-trend");
    if (box) box.innerHTML = obsTrend(d);
  }; });
  const s = document.getElementById("obs-type");
  if (s) s.onchange = () => { obsUI.type = s.value; const box = document.getElementById("obs-dem"); if (box) box.innerHTML = obsDemande(d); };
}
// the selectivity matrix: official access rate x share of nouveau bachelier admits with "Bien" or better; the quadrant lines
// are the medians of the selection (fixed rule); names describe a position, never a cause or a chance
const SEL_Q = ["Plus accessible", "Très demandée", "Admis souvent mentionnés", "Très sélective"];
const SEL_Q_HELP = { "Plus accessible": "taux d'accès élevé, admis moins souvent mentionnés que la médiane", "Très demandée": "taux d'accès bas, admis moins souvent mentionnés : beaucoup de candidats pour les places",
  "Admis souvent mentionnés": "taux d'accès élevé, admis souvent mentionnés : peu de candidats, mais de bons dossiers", "Très sélective": "taux d'accès bas et admis souvent mentionnés" };
function selPlot(d, sel) {
  const W = 640, H = 420, L = 48, B = 40, T = 12, R = 28, x = (v) => L + (W - L - R) * v / 100, y = (v) => H - B - (H - B - T) * v / 100;
  const ticks = [0, 25, 50, 75, 100];
  const dots = d.formations.map((f) => `<circle class="sel-dot${f.cod_aff_form === sel ? " on" : ""}" data-pick="${esc(f.cod_aff_form)}" cx="${x(f.taux_acces_ens).toFixed(1)}" cy="${y(f.part_bien_plus).toFixed(1)}" r="${f.cod_aff_form === sel ? 6 : 3.5}"><title>${esc(f.etablissement)} — ${esc(titreCourt(f.formation))} : taux d'accès ${pct(f.taux_acces_ens)}, admis avec mention Bien ou mieux ${pct(f.part_bien_plus)}</title></circle>`).join("");
  const mx = x(d.mediane_taux), my = y(d.mediane_bien);
  return `<svg class="sel-plot" viewBox="0 0 ${W} ${H}" role="img" aria-label="Formations placées selon leur taux d'accès et la part de leurs admis avec mention Bien ou mieux">
    ${ticks.map((t) => `<line x1="${x(t)}" y1="${y(0)}" x2="${x(t)}" y2="${y(100)}" class="sel-grid"/><text x="${x(t)}" y="${H - B + 16}" text-anchor="middle" class="sel-tick">${t} %</text>
      <line x1="${x(0)}" y1="${y(t)}" x2="${x(100)}" y2="${y(t)}" class="sel-grid"/><text x="${L - 6}" y="${y(t) + 4}" text-anchor="end" class="sel-tick">${t} %</text>`).join("")}
    <line x1="${mx}" y1="${y(0)}" x2="${mx}" y2="${y(100)}" class="sel-med"/><line x1="${x(0)}" y1="${my}" x2="${x(100)}" y2="${my}" class="sel-med"/>
    <text x="${x(99)}" y="${y(3)}" text-anchor="end" class="sel-q">Plus accessible</text><text x="${x(1)}" y="${y(3)}" class="sel-q">Très demandée</text>
    <text x="${x(99)}" y="${y(96)}" text-anchor="end" class="sel-q">Admis souvent mentionnés</text><text x="${x(1)}" y="${y(96)}" class="sel-q">Très sélective</text>
    ${dots}
    <text x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle" class="sel-axis">Taux d'accès officiel</text>
    <text x="12" y="${(T + H - B) / 2}" text-anchor="middle" transform="rotate(-90 12 ${(T + H - B) / 2})" class="sel-axis">Admis avec mention Bien ou mieux</text></svg>`;
}
// the formations the matrix cannot place are NAMED with their reason and their published counts (a quarter of the
// formations of a campaign: nearly all have fewer than 10 nouveau bachelier admits, so one person would move the share a lot)
function selWhy(f, d) {
  if (f.raison === "aucun_admis") return `aucun admis en ${esc(d.session)}`;
  if (f.raison === "peu_neobac") return `${fmt(f.admis_neobac)} admis ${f.admis_neobac > 1 ? "nouveaux bacheliers" : "nouveau bachelier"} sur ${fmt(f.admis)} admis`;
  return f.raison === "sans_taux" ? "taux d'accès non publié" : "mentions des admis non publiées";
}
function selApart(d) {
  const n = d.non_placees.length;
  if (!n) return "";
  const parts = [["peu_neobac", `moins de ${fmt(d.min_admis)} admis nouveaux bacheliers`], ["aucun_admis", "aucun admis"], ["sans_taux", "taux d'accès non publié"], ["sans_mentions", "mentions non publiées"]]
    .filter(([k]) => d.raisons[k]).map(([k, t]) => `${fmt(d.raisons[k])} : ${t}`).join(" · ");
  const row = (f) => `<tr><td data-label="Formation"><a href="#/f/${esc(f.cod_aff_form)}">${esc(f.etablissement)}</a><div class="muted small">${titreHtml(f.formation)} · ${esc(f.ville)}</div><div class="small">Non placée : ${selWhy(f, d)}</div></td>
    <td class="num" data-label="Taux d'accès">${pct(f.taux_acces_ens)}</td><td class="num" data-label="Candidats par place">${fmt(f.candidats_par_place, 1)}${f.concours ? ' <span class="muted small">(tout le concours)</span>' : ""}</td></tr>`;
  return `<details class="card" id="sel-apart"><summary><strong>Non placées sur le graphique</strong> · ${fmt(n)} formation${n > 1 ? "s" : ""} <span class="muted small">(${parts})</span></summary>
    <p class="small">La part des mentions n'est publiée que pour les admis nouveaux bacheliers (les élèves qui viennent d'obtenir leur bac). Avec moins de ${fmt(d.min_admis)} nouveaux bacheliers admis, une seule personne déplace beaucoup ce chiffre : la formation n'est pas placée, mais son taux d'accès officiel reste indiqué ici. Les autres admis ne sont pas des nouveaux bacheliers (réorientation, reprise d'études…) ; leurs mentions ne sont pas publiées.</p>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Formation</th><th class="num">Taux d'accès</th><th class="num">Candidats par place</th></tr>${d.non_placees.slice(0, 40).map(row).join("")}</table></div>
    ${n > 40 ? `<p class="muted small">40 premières sur ${fmt(n)} (ordre alphabétique) ; choisissez une mention pour réduire la liste.</p>` : ""}</details>`;
}
async function viewSelectivite(dArg, mArg) {
  const seq = typeof routeSeq === "number" ? routeSeq : 0;
  const FAC = await api("/api/carte");
  if (typeof routeSeq === "number" && seq !== routeSeq) return;
  const known = (lab) => FAC.diplomes.find((x) => x.label === lab);
  const D = known(dArg) || known("BUT") || FAC.diplomes[0];
  const mention = D.mentions.some((m) => m.label === mArg) ? mArg : "";
  const d = await api(`/api/selectivite?diplome=${encodeURIComponent(D.label)}${mention ? `&mention=${encodeURIComponent(mention)}` : ""}`);
  if ((typeof routeSeq === "number" && seq !== routeSeq) || !/^#\/selectivite/.test(location.hash)) return;
  const by = Object.fromEntries(SEL_Q.map((q) => [q, d.formations.filter((f) => f.quadrant === q)]));
  const goTo = (sel, lab, m) => listeVers(sel, `#/selectivite/${encodeURIComponent(lab)}${m ? `/${encodeURIComponent(m)}` : ""}`);
  const row = (f) => `<tr><td data-label="Formation"><a href="#/f/${esc(f.cod_aff_form)}">${esc(f.etablissement)}</a><div class="muted small">${titreHtml(f.formation)} · ${esc(f.ville)}</div></td>
    <td class="num" data-label="Taux d'accès">${pct(f.taux_acces_ens)}</td><td class="num" data-label="Mention Bien ou mieux">${pct(f.part_bien_plus)}</td><td class="num" data-label="Candidats par place">${fmt(f.candidats_par_place, 1)}${f.concours ? ' <span class="muted small">(tout le concours)</span>' : ""}</td></tr>`;
  $view.innerHTML = `<div class="card"><h1>Vraie sélectivité</h1>
    <p class="small">Un taux d'accès bas peut venir de nombreux candidats pour les places, ou d'admissions très exigeantes. Chaque formation est placée selon son <strong>taux d'accès officiel</strong> et la <strong>part de ses admis nouveaux bacheliers avec une mention Bien ou mieux</strong>.</p>
    <div class="carte-pick"><label class="small">Type de diplôme <select id="sdip">${FAC.diplomes.map((x) => `<option value="${esc(x.label)}" ${x.label === D.label ? "selected" : ""}>${esc(x.label)}</option>`).join("")}</select></label>
    <label class="small">Mention <select id="smen"><option value="">Toutes les mentions</option>${D.mentions.map((m) => `<option value="${esc(m.label)}" ${m.label === mention ? "selected" : ""}>${esc(m.label)}</option>`).join("")}</select></label></div></div>
  <div class="card"><div class="scroll">${d.formations.length ? selPlot(d, null) : `<p class="muted">Aucune formation placée.</p>`}</div>
    <p class="muted small">Lignes pointillées : médianes de la sélection (taux d'accès ${pct(d.mediane_taux)}, mention Bien ou mieux ${pct(d.mediane_bien)}). Les quatre zones décrivent une position, pas une cause ni des chances d'admission. Données : ministère de l'Enseignement supérieur (SIES), session ${esc(d.session)}.</p></div>
  ${SEL_Q.map((q) => `<details class="card"${q === "Très demandée" ? " open" : ""}><summary><strong>${esc(q)}</strong> · ${fmt(by[q].length)} formation${by[q].length > 1 ? "s" : ""} <span class="muted small">(${esc(SEL_Q_HELP[q])})</span></summary>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Formation</th><th class="num">Taux d'accès</th><th class="num">Mention Bien ou mieux</th><th class="num">Candidats par place</th></tr>${by[q].slice(0, 40).map(row).join("")}</table></div>
    ${by[q].length > 40 ? `<p class="muted small">40 premières sur ${fmt(by[q].length)} (ordre alphabétique) ; choisissez une mention pour réduire la liste.</p>` : ""}</details>`).join("")}
  ${selApart(d)}
  <p class="muted small">Candidats par place : vœux confirmés divisés par les places, un ordre de grandeur (un même élève fait plusieurs vœux).</p>`;
  $view.dataset.rendered = "selectivite";
  document.getElementById("sdip").onchange = (e) => goTo(e.target, e.target.value, "");
  document.getElementById("smen").onchange = (e) => goTo(e.target, D.label, e.target.value);
  document.querySelectorAll(".sel-dot").forEach((c) => { c.onclick = () => { location.hash = `#/f/${encodeURIComponent(c.dataset.pick)}`; }; });
}

