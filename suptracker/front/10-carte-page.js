// Leaflet (static/vendor/leaflet, BSD-2) is loaded by this page only, never by the page shell
// audit PR 4: loaded ONCE. Two openings of the page close together (leave and come back during a search) both saw no window.L and
// loaded Leaflet twice; the second copy did not recognise the first one's objects. A failed load may be tried again.
function carteLeaflet() {
  if (carteUI.leafletP) return carteUI.leafletP;      // first: the script can be there while the sheet is not (the map would be drawn unstyled)
  if (window.L) return Promise.resolve();
  const load = (tag, attrs) => new Promise((ok, ko) => { const el = document.createElement(tag); Object.assign(el, attrs); el.onload = ok; el.onerror = ko; document.head.appendChild(el); });
  carteUI.leafletP = carteUI.leafletP || Promise.all([load("link", { rel: "stylesheet", href: "/static/vendor/leaflet/leaflet.css" }),
    load("script", { src: "/static/vendor/leaflet/leaflet.js" })]).catch((e) => { carteUI.leafletP = null; throw e; });
  return carteUI.leafletP;
}
async function viewCarte(dArg, mArg) {
  // sprint Q3: the layer is asked at once, beside the types of diploma (it does not depend on them)
  carteUI.cache = carteUI.cache || new Map();
  const cached = (key, make) => {
    if (!carteUI.cache.has(key)) carteUI.cache.set(key, make().catch((e) => { carteUI.cache.delete(key); throw e; }));
    return carteUI.cache.get(key);
  };
  const loadCouche = () => cached("couche", () => api("/api/carte/couche").then(coucheDecode));
  loadCouche().catch(() => {});
  // 2026-12-27: the map library too. Asked after /api/carte, it waited for a server that had just started (2.4 s for that answer) and
  // the list, which needs it, came 0.6 s after the layer with the phone idle (VT6 over its budget twice in CI)
  carteLeaflet().catch(() => {});
  // R10: the page's heading and a loading line at once, BEFORE the first answer (a cold server takes ~3 s: the page must
  // never be without its heading meanwhile, WCAG 2.4.6; red team A4 on a fresh server)
  const fresh = $view.dataset.rendered !== "carte";                  // audit PR 4: entering the page (not a re-render of it)
  if ($view.dataset.rendered !== "carte") $view.innerHTML = `${explorerViews("carte")}<div class="card carte-head"><h1>Rechercher une formation</h1><p class="small muted" role="status">Chargement des formations…</p><p class="cs-wait">La liste rassemble toutes les formations de Parcoursup, avec la carte et les filtres. Sur un téléphone ou une connexion lente, il faut parfois quelques secondes.</p></div>`;
  document.title = "Rechercher une formation — SupCompass";       // the tab already names the page while it loads (R8 rule)
  // owner, 2026-12-29: « Voir ces formations sur la carte → » (« Où je me situe ») ends on the map on a phone, once the list is drawn
  // above it (`draw`), unless the student has touched the page since the tap
  let vers = dArg === "t" ? { geste: gardeFocus.geste } : carteUI.vers;
  carteUI.vers = null;
  const P = bacProfile();                                                // sprint 21: no zone outside terminale
  const serie = P && ["bg", "bt", "bp"].includes(P.serie) ? P.serie : "bg";
  // R5: the profile's own codes ("sm" was never a profile value: a sans-mention student got no zone on the map)
  const VP = P ? vxProfile(P) : null;
  const ok = P && (serie !== "bg" || (P.spe1 && P.spe2 && P.spe1 !== P.spe2)) && MENTION_CODES.includes(VP && VP.mention);
  const sq = !ok ? "" : serie === "bg" ? `spe1=${encodeURIComponent(P.spe1)}&spe2=${encodeURIComponent(P.spe2)}` : `serie=${encodeURIComponent(serie)}`;
  const vq = ok ? voieParam(P) : "";   // audit 8 lot B: the route key reads the zones only (the figures and their ingredients do not use it)
  const avg = ok && lectureOf(VP).g !== null;
  const loadZ = (d) => (ok ? cached(`z|${d}|${sq}${vq}|${bandParam(VP)}|${avg}`, () => api(`/api/carte/zones?diplome=${encodeURIComponent(d)}&${sq}${vq}&mention_bac=${encodeURIComponent(bandParam(VP))}${avg ? "&lecture=colonnes" : ""}`).then(lecturesDe)).catch(() => null) : Promise.resolve(null));
  // owner, 2026-12-18 (« corrige la vitesse de la carte sur téléphone »): the zones of every diploma do not depend on the types
  // of diploma: asked BEFORE them when nothing will be ticked (no diploma in the address, no shared search, none stored), so the
  // server's reading starts with the page instead of after /api/carte (0.8 s on slow 4G); the same cached request (loadZ's key)
  const stored0 = store.get("carteSel", null);
  const rienCoche = ok && !dArg && carteUI.pendingShare == null && !(stored0 && Array.isArray(stored0.d) && stored0.d.length);
  if (rienCoche && !avg) loadZ(CARTE_TOUS);
  // audit 10, PR 9: with an average, a server that has not read this profile yet takes ~4 s. An empty answer (`lecture=prete`) makes it
  // read now, while the layer downloads; the zones themselves still come after the layer. A failure changes nothing: never awaited,
  // and never asked twice (a plain fetch: a busy server is left alone, the zones' own request has the page's one retry)
  else if (rienCoche) fetch(`/api/carte/zones?diplome=${encodeURIComponent(CARTE_TOUS)}&${sq}${vq}&mention_bac=${encodeURIComponent(bandParam(VP))}&lecture=prete`).catch(() => null);
  const FAC = await api("/api/carte");
  // "#/carte/t/<type_key>" comes from Mon parcours: its most frequent type of diploma
  if (dArg === "t") { if (!location.hash.startsWith("#/carte/t/")) return; const d = FAC.types[mArg]; carteUI.vers = vers; location.replace(`#/carte/${encodeURIComponent(d || "")}`); return; }
  // a shared search (#/recherche/...): its types and mentions now, its words, place and groups once the layer is read
  const shareRaw = carteUI.pendingShare;
  carteUI.pendingShare = null;
  const sel = shareRaw != null ? carteShareRead(shareRaw, FAC).sel : carteSelection(FAC, dArg, mArg, store.get("carteSel", null));
  store.set("carteSel", sel);
  const { band, g } = ok ? lectureOf(P) : { band: null, g: null };
  const seq = (carteUI.seq = (carteUI.seq || 0) + 1);
  carteUI.chiffres = carteUI.sq === sq && carteUI.chiffres ? carteUI.chiffres : new Map();
  carteUI.sq = sq;
  // one answer per type of diploma (cacheable), the mention groups are kept in the browser; zones always with their reading
  // ingredients (`lec`): the page reads the zone with the average it keeps and the position among the admits
  // R10: the neutral layer first (list and map at once), the zones after: with every diploma the zones take the longest
  // sprint Q3: the whole layer in ONE compact answer (cached by the browser and the CDN), decoded once; the selected diplomas
  // are kept in the browser. Zones: one answer for every diploma when nothing is ticked, else one per ticked diploma
  // audit PR 8: decoded in slices between which the page answers (one 0.5 s task on a phone before), same result as
  // coucheDetails(C, coucheDecode(D)) (red team VT12)
  const loadDetails = (C) => cached("couche-details", () => api("/api/carte/couche?partie=details").then((D) => coucheDetailsParts(C, D)));
  // sprint FV (2026-11-30): the reading ingredients of EVERY formation (3.5 MB) only when the profile has an average (the zones
  // are read here with it); without one the served zones are the zones, and the cards' ingredients come page by page with
  // their figures (/api/carte/chiffres, `figures`): 454 KB less on a phone, the zones 2 s sooner on slow 4G
  // R10: no diploma ticked = every diploma
  const tous = !sel.d.length;
  const dips = tous ? FAC.diplomes.map((d) => d.label) : sel.d;
  const coucheP = loadCouche();
  // sprint Vitesse: the zones are asked at once, beside the layer: the server's reading (seconds for a new profile) runs while
  // the layer downloads; the cards' details wait for the zones instead (below)
  // audit 8 tenth pass (lot X): WITH an average the zones carry every formation's reading ingredients (~240 KB in columns): asked
  // beside the layer they share a phone's slow line with it and the list comes later; they are asked once the layer is in (the list
  // never reads them). Without an average the light zones are still asked at once.
  const askZ = () => Promise.all(tous ? [loadZ(CARTE_TOUS)] : dips.map(loadZ));
  const zonesP = avg ? coucheP.then(askZ, askZ) : askZ();
  let zonesEarly;                                 // audit PR 8: set as soon as the zones are here (read before the first draw if so)
  zonesP.then((zs) => { zonesEarly = zs; }, () => {});
  // 2026-12-08: the cards' badges (/api/reconnaissance, 131 KB) are no longer awaited with the layer: on a phone's slow line
  // they shared its bandwidth and the list went past 9 s (VT6); asked once the layer is in, the cards redrawn when they come
  const [C] = await Promise.all([coucheP, carteLeaflet().catch(() => null), absLoad()]);
  if (!C.nameRank) { await souffle(); carteNameRank(C); await souffle(); }      // sprint 5: the names ranked before the first draw, apart from it
  if (!/^#\/carte(\/|$)/.test(location.hash) || seq !== carteUI.seq) return;        // the visitor left while the map loaded
  // Codex (PR #140): the cards' reading ingredients are kept like the figures (per profile and mention band): leaving the search
  // page and coming back, or ticking a diploma, must not lose them (the light zones answer no longer carries them)
  const lecKey = `${sq}|${ok ? bandParam(VP) : ""}`;
  if (carteUI.lecKey !== lecKey || !carteUI.lec) { carteUI.lec = {}; carteUI.lecKey = lecKey; }
  const lec = carteUI.lec;
  let zonesReady = false, zonesKo = false;        // plan, step 5: zones that could not be read are said, never drawn « Autre ou non situé »
  // zones not read: a kept zone filter is suspended, for the list AND for every count beside it (it would leave nothing; Codex, PR #297)
  const Fz = () => (zonesKo ? { ...F, zones: [] } : F);
  const keep = new Set(dips);
  let rows = carteMerge(tous ? C.rows : C.rows.filter((f) => keep.has(f.diplome)), null, ok);
  let lastCards = null;                           // the list the cards were last drawn from (drawCards)
  // the zones, read with the average the page keeps, land on the same rows when they come (navigation race checked)
  const applyZones = (zs) => {
    if (ok && (!zs.length || zs.some((z) => !z))) { zonesKo = true; return false; }
    zonesKo = false;
    const zone = {}, larges = new Set(), incertaines = new Set(), petites = new Set(), hesitantes = new Set(), ouvertes = new Set(), proches = new Set(), sans = new Set(), tous = new Set(), zeros = {};
    zs.forEach((Zraw) => {
      if (!Zraw) return;
      const Z = carteZonesLocal(Zraw, VP);
      Object.assign(zone, Z.zones);
      (Z.larges || []).forEach((c) => larges.add(c));
      (Z.incertaines || []).forEach((c) => incertaines.add(c));
      (Z.petites || []).forEach((c) => petites.add(c));
      (Z.hesitantes || []).forEach((c) => hesitantes.add(c));
      (Z.ouvertes || []).forEach((c) => ouvertes.add(c));
      (Z.proches || []).forEach((c) => proches.add(c));
      Object.assign(zeros, Z.zeros || {});
      (Zraw.sans_chiffres || []).forEach((c) => sans.add(c));
      (Zraw.tous || []).forEach((c) => tous.add(c));
      Object.entries(Zraw.lectures || {}).forEach(([c, x]) => { lec[c] = x.lec; });
    });
    rows.forEach((f) => {
      f.zone = ok ? (zone[f.cod_aff_form] || null) : null; f.large = ok && f.zone === "securite" && larges.has(f.cod_aff_form);
      f.uncertain = ok && !!f.zone && incertaines.has(f.cod_aff_form); f.small_cohort = ok && !!f.zone && petites.has(f.cod_aff_form);
      f.hesite = ok && !!f.zone && hesitantes.has(f.cod_aff_form);
      f.pres_seuil = ok && proches.has(f.cod_aff_form);
      f.hors_secteur = ok && !!f.zone && !!f.plafond && ailleurs(f.academie, VP.academie);      // journey.stage2's rule: never a solid sécurité
      if (f.hors_secteur && f.zone === "securite") { f.uncertain = true; f.large = false; }
      // journey.stage2 (owner, 2026-12-26): « Accès très ouvert » in the student's own secteur, compared here: no académie is sent
      if (ok && ouvertes.has(f.cod_aff_form) && f.academie && VP.academie && !ailleurs(f.academie, VP.academie)) { f.zone = "ouvert"; f.uncertain = false; f.hesite = false; }
      f.fiabilite = ok ? fiabiliteOf(f) : null;
      f.sans_chiffres = sans.has(f.cod_aff_form); f.zone_tous = ok && ["cible", "ambitieux", "hors_profil"].includes(f.zone) && tous.has(f.cod_aff_form);   // « rare », « non ouvert »: no zone was read
      f.zero_publie = f.small_cohort ? zeros[f.cod_aff_form] || null : null;
    });
    zonesReady = true;
    return zs.some(Boolean);
  };
  const session = C.session, offre = C.offre_apprentissage;
  // audit 8 third pass (mesures M1): while the zones load, a card shows no zone badge, never « Autre ou non situé »
  const ctx = { ok, prof: P || {}, serie, chiffres: carteUI.chiffres, lec, band, g, session, ready: () => zonesReady, reo: isReo(store.get("profile", null)), fold: narrow(),
    app: () => (carteWantsApp() && typeof RECO !== "undefined" && RECO && RECO.app ? RECO.app : null) };
  CARTE_ACADS.splice(0, CARTE_ACADS.length, ...[...new Set(C.rows.map((f) => f.academie).filter(Boolean))].sort(FR_COLL.compare));
  const firstStore = store.get("carteFiltres2", null) !== null;      // sprint A4: a filter was stored before (not a first visit)
  const F = { ...CARTE_DEFAULT, ...(store.get("carteFiltres2", {}) || {}) };
  for (const [gr, , opts] of carteGroups()) F[gr] = Array.isArray(F[gr]) ? F[gr].filter((o) => opts.some(([k]) => k === o)) : [];
  // a filter stored with the former default (paid unticked, never chosen by the student) moves to the new one
  if (F.statut.length === CARTE_DEFAULT_OLD.length && CARTE_DEFAULT_OLD.every((o) => F.statut.includes(o)) && !F.statutChoisi) F.statut = [...CARTE_DEFAULT.statut];
  // a filter kept from the former single box « Autre ou non situé » ticks the four that replaced it
  F.zones = ok && Array.isArray(F.zones) ? CARTE_SORTES.map(([k]) => k).filter((k) => F.zones.includes(k) || (F.zones.includes("autre") && CARTE_SORTES_AUTRE.includes(k))) : [];
  if (F.academie && !F.lieu) { F.lieu = { t: "acad", v: String(F.academie) }; F.lieuTxt = acadLieu(String(F.academie)); }
  delete F.academie;
  delete F.robn;   // 27 December 2026: no robustesse filter in the search; one kept from a former visit is dropped (an old link: carteShareRead skips it)
  F.q = typeof F.q === "string" ? F.q.slice(0, 200) : "";
  // audit PR 4 (2026-11-24): filters kept from a previous visit are hidden in folded dropdowns (a zone filter kept gave 0 results):
  // on entering the page, the groups that differ from their default are named once, with a reset, until a filter is changed
  if (fresh) carteUI.restored = shareRaw != null ? [] : carteRestored(F);
  // audit 4 (Léa: « BUT GEA » gave 0 results, a « Licence » type kept and not named): the ticked types count too
  const typesTxt = () => (sel.d.length ? [`Type de formation (${sel.d.join(", ")})`] : []);
  if (fresh && shareRaw == null) carteUI.restored = [...typesTxt(), ...carteUI.restored];
  F.lieu = F.lieu && ["region", "anc", "dep", "acad"].includes(F.lieu.t) && typeof F.lieu.v === "string" ? { t: F.lieu.t, v: F.lieu.v } : null;
  F.autour = F.autour && Number.isFinite(F.autour.lat) && Number.isFinite(F.autour.lon) && Number.isFinite(F.autour.km) ? F.autour : null;
  F.lieuTxt = typeof F.lieuTxt === "string" ? F.lieuTxt.slice(0, 120) : (F.autour && F.autour.ville) || "";
  // an old "#/s/<words>" link: its words become the keyword, saved at once (a rebuild re-reads the stored filters: Codex)
  const fromOldLink = carteUI.pendingQ != null;
  // elite red team of A4: the place the page chose is said again after a reload, until the student changes it (stored with it)
  F.auto = ["academie", "ville"].includes(F.auto) && (F.lieu || F.autour) ? F.auto : "";
  if (fresh) carteUI.lieuAuto = F.auto;
  // CI of A4: the place is dropped, the automatic one too, and the map is fitted to the words (it stayed on the académie the
  // page had chosen: « 0 dans la partie visible de la carte »)
  if (carteUI.pendingQ != null) { F.q = carteUI.pendingQ.slice(0, 200); F.lieu = null; F.autour = null; F.lieuTxt = ""; F.auto = ""; carteUI.lieuAuto = ""; carteUI.fit = true; carteUI.pendingQ = null; store.set("carteFiltres2", F); }
  // audit 10, PR 11: « Voir les vœux de sécurité à moins de 50 km de ma ville » (Mes vœux): the filters start again from their
  // default, with the two sécurité boxes (solid ones only gave 0 to a bac techno: another dead end) and, for a bac général, « Accès très ouvert »
  // (sprint 13.1); the place is the first visit's own (below), or the one chosen in Mes vœux (procheOu: an académie, « france »)
  const proche = carteUI.pendingProche === true && shareRaw == null;
  const procheOu = proche ? carteUI.procheOu || null : null;
  carteUI.pendingProche = false; carteUI.procheOu = null;
  if (proche) {
    for (const [gr] of carteGroups()) F[gr] = [...(CARTE_DEFAULT[gr] || [])];
    Object.assign(F, { zones: procheZones(VP), q: "", lieu: null, autour: null, lieuTxt: "", auto: "", autoTown: "", autoQ: "", autoVide: "", autoAvant: null });
    // the card's own choice on the paid private schools goes with the button (Plan B's rule): left out unless its box is ticked, and the
    // list says how many, with the button that shows them
    if (!carteUI.prochePayant) F.statut = F.statut.filter((x) => x !== "prive");
    carteUI.lieuAuto = ""; carteUI.tri = "solides"; carteUI.page = 0;
    if (procheOu && procheOu.t === "acad") { F.lieu = { t: "acad", v: procheOu.v }; F.lieuTxt = acadLieu(procheOu.v); carteUI.fit = true; }
    if (procheOu && procheOu.solides) F.zones = ["securite"];      // « Voir les 3 vœux solides de mon académie »: these, and no other
    if (procheOu === "france") { carteUI.fit = false; carteUI.bounds = null; }
    store.set("carteFiltres2", F);
  }
  const share = shareRaw != null ? carteShareRead(shareRaw, FAC) : null;   // CARTE_ACADS is filled: the académies are checked too
  if (share) {
    for (const [gr] of carteGroups()) F[gr] = gr in share.F ? share.F[gr] : [...(CARTE_DEFAULT[gr] || [])];
    Object.assign(F, { zones: [], q: share.q, lieu: null, autour: null, lieuTxt: share.lieuTxt });
    F.auto = ""; carteUI.lieuAuto = "";            // the link's place is chosen, never the page's own one left by an earlier visit (Codex)
  }
  // the keyword's codes, in the engine's relevance order (one answer per keyword, kept for the visit; a failure keeps the list whole)
  // owner, 2026-11-16: the académie of the stored profile (one the layer knows) goes with the keyword: the engine puts its
  // formations first among EQUALLY relevant ones only. Never the place typed, a filter or « Je me réoriente »'s own académie.
  const near = carteNear(CARTE_ACADS);
  const kwQuery = (q) => { const qs = new URLSearchParams({ q }); if (near) qs.set("near", near); return qs; };
  const kwLoad = (q) => cached(`kw|${q}|${near}`, () => api(`/api/search/codes?${kwQuery(q)}`).then((d) => ({ q, codes: new Set(d.codes),
    rank: new Map(d.codes.map((c, i) => [c, i])), words: kwWords(q),
    // lot 1, PR 13: how many typed words each formation's names carry (api.words_matched); « tous vos mots » before the distance
    mots: new Map(Array.isArray(d.mots) && d.mots.length === d.codes.length ? d.codes.map((c, i) => [c, d.mots[i]]) : []),
    terms: Array.isArray(d.terms) ? d.terms : kwWords(q).map((w) => [w]), app: !!d.apprentissage, internat: !!d.internat, interp: d.interpretation || [], notes: d.notes || [], metiers: Array.isArray(d.metiers) ? d.metiers : [] })));
  carteUI.kw = F.q ? await kwLoad(F.q).catch(() => null) : null;
  // the pauses of this function are for entering the page only (`fresh`): on a re-render the old page is still there, or its panel is
  // empty for a moment, and a second tap would be lost
  if (fresh) await souffle();
  if (!/^#\/carte(\/|$)/.test(location.hash) || seq !== carteUI.seq) return;
  const reselect = () => { carteUI.dit = true; store.set("carteSel", sel); carteUI.sel = null; carteUI.page = 0; history.replaceState(null, "", carteHash(sel)); viewCarte("", ""); };
  const home = villeDepart(), lieux = carteLieux(C.rows, home);          // the place list: every formation, whatever the type ticked
  if (fresh) await souffle();
  if (!/^#\/carte(\/|$)/.test(location.hash) || seq !== carteUI.seq) return;
  const kwTown = (k) => (k && !F.autour ? k.interp.filter((i) => i.type === "lieu").map((i) => carteLieu(lieux, i.value)).find((L) => L && L.t === "ville") || null : null);
  // sprint A4 (owner, 2026-12-06): a first visit (no filter ever stored, no shared link, no old « #/s/ » link) starts from the
  // profile's town (CARTE_KM_DEFAULT around it), else from its académie: written in the place field and said with a one-click
  // « toute la France »; stored at once, so it never comes back once the student changes or clears it. Nothing is sent.
  // Audit 7 round 8 (Yanis, Roubaix: the académie put Valenciennes and Calais first, two BTS 1 km away came later): the town
  // first when « Mon profil » has one, the académie only without a town.
  if (!procheOu && (proche || (fresh && !share && !fromOldLink && !firstStore)) && !F.lieu && !F.autour) {
    const a = carteNear(CARTE_ACADS);
    if (home && Number.isFinite(home.lat) && Number.isFinite(home.lon)) {
      F.lieuTxt = `Ma ville : ${villeLabel(home)}`;
      F.autour = { lat: home.lat, lon: home.lon, km: CARTE_KM_DEFAULT, ville: carteLieuNom(lieux, lieux.get(F.lieuTxt)) || F.lieuTxt }; carteUI.lieuAuto = "ville";
    } else if (a && a !== "Etranger") { F.lieu = { t: "acad", v: a }; F.lieuTxt = acadLieu(a); carteUI.lieuAuto = "academie"; }
    if (carteUI.lieuAuto) { carteUI.fit = true; F.auto = carteUI.lieuAuto; store.set("carteFiltres2", F); }
  }
  if (share) {                                     // the shared place, read in this browser like a typed one; unknown = said
    const L = share.lieuTxt ? carteLieu(lieux, share.lieuTxt) : null;
    if (L && L.t === "ville") F.autour = { lat: L.lat, lon: L.lon, km: share.km, ville: share.lieuTxt };
    else if (L) F.lieu = { t: L.t, v: L.v };
    carteUI.lieuBad = share.lieuTxt && !L ? share.lieuTxt : "";
    if (!L) F.lieuTxt = "";
    carteUI.fit = true;
    store.set("carteFiltres2", F);
  }
  // audit 8 sixth pass (R1, « BTS Fort-de-France » then a reload: 90 formations, 0 on the map): a page opened afresh on a
  // stored place or stored words, with no view kept in memory, fits the map to the results instead of metropolitan France.
  if (fresh && !share && !Array.isArray(carteUI.bounds) && (F.autour || F.lieu || F.q)) carteUI.fit = true;
  $view.innerHTML = `${explorerViews("carte")}<div class="card carte-head"><h1>Rechercher une formation</h1>
    <form id="cs-form" class="cs-bar" role="search" aria-label="Rechercher une formation">
      <label class="cs-field cs-q"><span>Formation, établissement, mot-clé</span><input id="cs-q" type="search" autocomplete="off" value="${esc(F.q || "")}" placeholder="ex. BTS NDRC, IUT informatique, kiné"></label>
      <label class="cs-field cs-lieu"><span>Ville, département, région</span><input id="cs-lieu" type="text" list="cs-lieux" autocomplete="off" value="${esc(F.lieuTxt || "")}" placeholder="ex. Lyon, Nord (59), Bretagne"></label>
      <datalist id="cs-lieux"></datalist>
      <label class="cs-field cs-km"${F.autour ? "" : " hidden"}><span>Rayon</span><select id="cs-km">${[10, 25, 50, 100, 200].map((k) => `<option value="${k}" ${(F.autour ? F.autour.km : CARTE_KM_DEFAULT) === k ? "selected" : ""}>${k} km</option>`).join("")}</select></label>
      <button type="submit" class="cs-go">${ICONS.search}Rechercher</button>
    </form>
    <p class="small cs-help">${home ? `<button type="button" class="linkish" id="chome">Autour de ma ville : ${esc(villeLabel(home))}</button> · ` : '<a href="#/profil">Votre ville dans Mon profil</a> : chercher autour de chez vous. '}Le lieu reste dans votre navigateur.</p>
    <div id="cs-status" class="cs-status" role="status"></div>
    <details class="dd-fold" id="dd-fold"${!narrow() || carteUI.fold ? " open" : ""}><summary>${ICONS.filter}Filtrer <span id="dd-fold-n"></span></summary><div class="dd-bar" id="cfilters"></div></details>
    <p class="small">${!ok && isReo(store.get("profile", null)) ? `Les formations sont placées sans zone. ${REO_NO_ZONE} <a href="#/reorientation">Voir l'accès estimé hors terminale</a>.` : ok ? "Chaque formation est placée et colorée selon votre zone, calculée comme dans « Où je me situe » à partir des admis des campagnes passées : ce ne sont pas des chances d'admission." : `Les formations sont placées sans zone. <a href="#/profil">Indiquez votre bac, vos spécialités et votre mention</a> pour les colorer selon votre zone.`}</p></div>
  <div class="carte-layout carte-layout2">
    <section class="carte-results card" aria-labelledby="carte-h2"><h2 id="carte-h2">Formations trouvées</h2>
      <div id="carte-dip"></div>
      <p class="muted small" id="carte-count"></p>
      <button type="button" class="btn-sec carte-vers" id="carte-voir" hidden>Voir la carte</button>
      <label class="cs-tri small">Trier par <select id="cs-tri">${CARTE_TRIS.filter(([k]) => k !== "solides" || carteUI.tri === k).map(([k, l]) => `<option value="${k}"${carteUI.tri === k ? " selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
      <div id="carte-sel" aria-live="off"></div>
      <div id="carte-items"></div>
      <p class="muted small" id="cs-ordre">${carteOrdreTxt(carteUI.tri, F)}</p>
      <details class="cs-lire small muted"><summary>Comment lire ces chiffres</summary><p>${isReo(store.get("profile", null)) ? `Taux d'accès : officiel (Parcoursup). ${REO_METHOD} ` : `Taux d'accès : officiel (Parcoursup). Par bac : le taux publié sur la fiche Parcoursup de la formation (lycéens de terminale), sinon calculé à partir des effectifs publiés dans le rapport du jury (candidats de terminale en France) ; * = ni l'un ni l'autre, accès estimé par le site à partir des propositions publiées. Le plus représenté chez les admis : la ligne du rapport (paire de spécialités, série ou spécialité) qui compte le plus d'admis, pour le bac qui en compte le plus. Vos deux spécialités : la ligne du rapport public du jury de la formation, sinon le taux du bac général publié sur sa fiche Parcoursup, sinon une estimation. Votre moyenne parmi les admis : une fourchette estimée à partir des mentions publiées, pas une chance d'admission (aucun taux d'accès par moyenne n'est publié). `}Carte : ${CARTE_ATTRIB}. Données : ministère de l'Enseignement supérieur (SIES), session ${esc(session)}${offre ? ` ; apprentissage : cartographie Parcoursup ${esc(offre)}` : ""}.</p></details>
      <details class="cs-howto small muted"><summary>Comment chercher</summary><ul>
      <li>Un mot-clé : un sigle (BTS, BUT, CPGE, IFSI), un intitulé (droit, informatique) ou le nom d'un établissement.</li>
      <li>Un lieu : une ville, un département ou une région. Avec une ville, choisissez un rayon autour.</li>
      <li>« Filtrer » : le type de formation, le public ou le privé, l'internat, votre zone.</li>
      <li>« Trier par » : l'ordre de la liste. Le taux d'accès est le chiffre officiel de Parcoursup, pas vos chances.</li>
    </ul></details>
      <p class="small cs-diplomes"><a href="#/diplomes">Parcourir la liste des diplômes</a> : une page par diplôme, toutes ses formations en France côte à côte.</p>
    </section>
    <div class="carte-mapcol">
      <button type="button" class="btn-sec carte-vers" id="carte-liste" hidden>Revenir à la liste</button>
      <div class="legend" id="carte-legend"></div>
      <div class="carte-box"><div id="carte-osm" class="carte-osm"></div></div>
      <p class="muted small">Fond de carte OpenStreetMap : votre navigateur demande les images de la carte aux serveurs d'OpenStreetMap, qui voient votre adresse IP. Votre profil et vos filtres ne leur sont pas envoyés.</p>
    </div>
  </div>
  <section class="card cs-share-card" aria-labelledby="cs-share-h">
    <h2 id="cs-share-h">Partager cette recherche</h2>
    <p class="small muted">Un lien vers ces résultats, pour un parent, un professeur ou un ami : vos mots, le lieu tapé et vos filtres.</p>
    <button type="button" class="btn-sec" id="cs-share">Copier le lien de cette recherche</button>
    <div id="cs-share-out" class="cs-share" hidden></div>
  </section>`;
  $view.dataset.rendered = "carte";
  const box = document.getElementById("carte-osm");
  if (!window.L) { box.innerHTML = `<div class="warn">La carte n'a pas pu être chargée ; la liste reste disponible.</div>`; }
  else {
    if (carteUI.map) { carteUI.map.remove(); carteUI.map = null; }
    box.setAttribute("role", "region");
    box.setAttribute("aria-label", "Carte des formations trouvées ; la liste les présente aussi");
    carteUI.map = L.map(box, { zoomControl: false }).fitBounds(CARTE_FRANCE);
    L.control.zoom({ zoomInTitle: "Zoomer", zoomOutTitle: "Dézoomer" }).addTo(carteUI.map);
    // PR 5.1: the images are asked for when the map comes on the screen (on a phone it is below the list, thousands of pixels away):
    // a student who never scrolls to it sends nothing to OpenStreetMap
    const fond = L.tileLayer(CARTE_TILES, { maxZoom: 18, attribution: CARTE_ATTRIB }), porte = carteUI.map;
    const poser = () => { if (porte === carteUI.map) fond.addTo(porte); };
    if (!window.IntersectionObserver) poser();
    else new IntersectionObserver((es, o) => { if (es.some((x) => x.isIntersecting)) { o.disconnect(); poser(); } }).observe(box);
    carteUI.layer = L.layerGroup().addTo(carteUI.map);
    const type = JSON.stringify(sel);
    // audit PR 4: a map left during its animated zoom saved NaN bounds, and fitBounds threw « Bounds are not valid. » on the way
    // back: the whole page showed that error. Only valid bounds are kept and restored.
    // kept as plain numbers: a LatLngBounds made by an earlier copy of Leaflet is not one for the copy loaded now (instanceof fails,
    // it is rebuilt empty and fitBounds throws the same error)
    // CI of A4: never when a place or the words will fit the map (Leaflet ignores a fit asked during the zoom animation of this
    // restore: the map stayed on the académie the page had chosen), and without animation
    if (!carteUI.fit && carteUI.type === type && Array.isArray(carteUI.bounds) && carteUI.bounds.flat().every(Number.isFinite)) carteUI.map.fitBounds(carteUI.bounds, { animate: false });
    carteUI.type = type;
    const map = carteUI.map;
    map.on("moveend", () => {
      if (map !== carteUI.map || seq !== carteUI.seq || $view.dataset.rendered !== "carte") return;   // a map the page left
      const bb = map.getBounds();
      if (bb.isValid()) { const sw = bb.getSouthWest(), ne = bb.getNorthEast(); carteUI.bounds = [[sw.lat, sw.lng], [ne.lat, ne.lng]]; }
      carteUI.page = 0; draw();
    });
  }
  const shown = () => rows.filter((f) => carteKeep(f, sel));
  // the filter panel: Parcoursup's groups, each option with its count among the formations the OTHER filters keep
  // the filters, one dropdown per group (owner, 2026-11-15), each option with its count among the formations the OTHER filters
  // keep; one dropdown open at a time, kept open while its boxes are ticked
  // audit 8, eighth pass (speed): the counts of the filters are computed only for a panel the student sees: on a phone, while
  // « Filtrer » is folded, the panel is marked due (its active count still written on the fold) and drawn when it is opened
  // (0.6 s of the phone's first list); a filter changed meanwhile leaves it due, never stale
  const foldActive = () => {
    const menDips = sel.d.map((d) => FAC.diplomes.find((x) => x.label === d)).filter((D) => D && D.mentions.length > 1);
    const moved = (gr) => JSON.stringify(F[gr] || []) !== JSON.stringify(CARTE_DEFAULT[gr] || []);
    return [sel.d.length, menDips.length && sel.d.some((d) => (sel.m[d] || []).length), (F.zones || []).length,
      ...carteGroups().map(([gr]) => moved(gr))].filter(Boolean).length;
  };
  function panel() {
    if (seq !== carteUI.seq || $view.dataset.rendered !== "carte" || !document.getElementById("cfilters")) return;
    const ddFold = document.getElementById("dd-fold");
    if (narrow() && ddFold && !ddFold.open) {
      const n = foldActive();
      carteUI.panelDue = true;
      document.getElementById("dd-fold-n").textContent = n ? `(${n} actif${n > 1 ? "s" : ""})` : "";
      return;
    }
    carteUI.panelDue = false;
    const base = shown(), kw = carteUI.kw, bar = document.getElementById("cfilters");
    // the menu open on the screen stays open, even when its « toggle » event has not come yet (a slow phone)
    if (bar.querySelector("details.dd")) { const o = [...bar.querySelectorAll("details.dd[open]")].map((d) => d.dataset.dd); carteUI.open = o.find((k) => k !== carteUI.open) || o[0] || null; }
    const facetOpts = Object.fromEntries(carteGroups().map(([gr, , opts]) => [gr, opts.map(([o]) => o)]));
    if (ok) facetOpts.zones = CARTE_SORTES.map(([k]) => k);
    const facets = carteFacets(base, Fz(), kw, facetOpts);
    const box2 = (gr, o, label) => { const n = facets[gr].get(o);
      return `<label><input type="checkbox" data-g="${gr}" data-o="${o}" ${(F[gr] || []).includes(o) ? "checked" : ""}> <span>${label}</span> <span class="muted">${fmt(n)}</span></label>`; };
    const zoneLabel = (k) => { const z = k === "confirmer" ? "securite" : CARTE_ZONES.includes(k) ? k : "autre"; return `<i class="lg-${z}" style="background:${carteColor(z)}"></i>${esc(carteSorteLabel(k))}`; };
    const dd = (key, title, n, body, on = n > 0) => `<details class="dd${on ? " on" : ""}" data-dd="${key}"${carteUI.open === key ? " open" : ""}><summary>${esc(title)}${n ? ` <span class="dd-n">${fmt(n)}</span>` : ""}</summary><div class="dd-panel">${body}</div></details>`;
    const clear = (gr) => ((F[gr] || []).length ? `<button type="button" class="linkish" data-clear="${gr}">Tout décocher (tout afficher)</button>` : "");
    // types and mentions counted like the other groups: among every formation the keyword, the place and the other filters keep
    // (the zone filter aside: the zones are read for the ticked types only); with a keyword or a place, an empty type is not offered
    const pool = carteFilter(C.rows, F, "zones", kw), narrowed = !!(kw || F.lieu || F.autour);
    const nDip = new Map(), nMen = new Map();
    pool.forEach((f) => { nDip.set(f.diplome, (nDip.get(f.diplome) || 0) + 1); carteGroupes(f).forEach((g) => { const k = `${f.diplome}\u0000${g}`; nMen.set(k, (nMen.get(k) || 0) + 1); }); });
    const offered = (n, ticked) => !narrowed || n > 0 || ticked;
    const dips = dd("dips", "Type de formation", sel.d.length, `${sel.d.length ? '<button type="button" class="linkish" data-clear-dips>Tout décocher (tous les types)</button>' : '<p class="muted small">Aucun coché : tous les types.</p>'}
      ${FAC.diplomes.filter((d) => offered(nDip.get(d.label) || 0, sel.d.includes(d.label))).map((d) => `<label><input type="checkbox" data-dip="${esc(d.label)}" ${sel.d.includes(d.label) ? "checked" : ""}> <span>${esc(d.label)}</span> <span class="muted">${fmt(nDip.get(d.label) || 0)}</span></label>`).join("") || '<p class="muted small">Aucun type ne correspond à la recherche.</p>'}`);
    const menDips = sel.d.map((d) => FAC.diplomes.find((x) => x.label === d)).filter((D) => D && D.mentions.length > 1);
    const mens = menDips.length ? dd("mens", "Mention ou spécialité", sel.d.reduce((a, d) => a + (sel.m[d] || []).length, 0), menDips.map((D) => `<fieldset class="dd-group"><legend>${esc(D.label)}</legend>
      ${D.mentions.length > 12 ? `<input type="search" class="cmen-q" data-for="${esc(D.label)}" placeholder="Chercher une mention" aria-label="Chercher une mention de ${esc(D.label)}">` : ""}
      ${D.mentions.filter((m) => offered(nMen.get(`${D.label}\u0000${m.label}`) || 0, (sel.m[D.label] || []).includes(m.label))).map((m) => `<label data-men-label="${esc(foldText(m.label))}"><input type="checkbox" data-men="${esc(m.label)}" data-mdip="${esc(D.label)}" ${(sel.m[D.label] || []).includes(m.label) ? "checked" : ""}> <span>${esc(m.label)}</span> <span class="muted">${fmt(nMen.get(`${D.label}\u0000${m.label}`) || 0)}</span></label>`).join("")}</fieldset>`).join("")) : "";
    // a group is marked (and its ticked count shown) only when it differs from its default (statut: paid unticked)
    const moved = (gr) => JSON.stringify(F[gr] || []) !== JSON.stringify(CARTE_DEFAULT[gr] || []);
    const groups = carteGroups().filter(([gr]) => !gr.startsWith("jury_")).map(([gr, title, opts]) => dd(gr, title, moved(gr) ? (F[gr] || []).length : 0, `${clear(gr)}${opts.map(([o, label]) => box2(gr, o, esc(label))).join("")}
      ${gr === "statut" ? `<p class="muted small">Les établissements privés payants sont montrés avec leur badge « payant » : décochez leur case pour les masquer.</p>` : ""}${FI_HELP[gr] ? `<p class="muted small">${esc(FI_HELP[gr])}</p>` : ""}`, moved(gr)));
    // owner, 2026-11-27: « Ce que regarde le jury », the five fields in ONE dropdown, each level drawn as gradation bars (1 to 5 since 2026-11-28)
    const jg = juryGroups(), jn = jg.reduce((a, [gr]) => a + (moved(gr) ? (F[gr] || []).length : 0), 0), noGrid = carteNoGrid(base, Fz(), kw);
    const bars = (w) => `<span class="jbars" aria-hidden="true">${JURY_LEVELS.map(([, , i]) => `<i${i <= w ? ' class="on"' : ""}></i>`).join("")}</span>`;
    const jbox = (gr, o, label, w) => { const nn = facets[gr].get(o);
      return `<label class="jlev"><input type="checkbox" data-g="${gr}" data-o="${o}" ${(F[gr] || []).includes(o) ? "checked" : ""}> ${bars(w)}<span>${esc(label)}</span> <span class="muted">${fmt(nn)}</span></label>`; };
    const jury = jg.length ? dd("jury", "Ce que regarde le jury", jn, `${jn ? '<button type="button" class="linkish" data-clear-jury>Tout décocher (tout afficher)</button>' : ""}
      <p class="muted small">${esc(JURY_HELP)}</p>
      ${jg.map(([gr, title, opts]) => `<fieldset class="dd-group jury-row"><legend>${esc(title.replace(/^Jury : /, ""))}</legend>${opts.map(([o, label], i) => jbox(gr, o, label, JURY_LEVELS[i][2])).join("")}</fieldset>`).join("")}
      ${noGrid ? `<p class="muted small">${fmt(noGrid)} formation${noGrid > 1 ? "s" : ""} sans grille publiée sur leur fiche ${noGrid > 1 ? "ne sont" : "n'est"} pas retenue${noGrid > 1 ? "s" : ""}.</p>` : ""}`, jn > 0) : "";
    const zones = ok && !zonesKo ? dd("zones", "Votre zone", (F.zones || []).length, `${clear("zones")}${CARTE_SORTES.map(([k]) => box2("zones", k, zoneLabel(k))).join("")}<p class="muted small">${esc(FI_HELP.zone)}</p>`) : "";
    // the count of active groups, said on the "Filtrer" fold that hides the dropdowns on a phone
    const active = foldActive();
    // audit 10, PR 9: the zones that arrive a second later draw the panel again: the control that held the keyboard gets it back
    const on = bar.contains(document.activeElement) ? document.activeElement : null;
    if (on && !carteUI.focus) carteUI.focus = ["data-dip", "data-men", "data-g"].filter((k) => on.hasAttribute(k)).map((k) => [k, "data-mdip", "data-o"].filter((x) => on.hasAttribute(x))
      .map((x) => `[${x}="${CSS.escape(on.getAttribute(x))}"]`).join(""))[0] || (on.tagName === "SUMMARY" && on.closest("[data-dd]") ? `[data-dd="${on.closest("[data-dd]").dataset.dd}"] > summary` : null);
    const changed = active > 0;
    document.getElementById("dd-fold-n").textContent = active ? `(${active} actif${active > 1 ? "s" : ""})` : "";
    bar.innerHTML = `${dips}${mens}${groups[0]}${zones}${groups.slice(1).join("")}${jury}${changed ? '<button type="button" class="linkish dd-reset" id="dd-reset">Réinitialiser les filtres</button>' : ""}
      <p class="muted small dd-note">Les offres en apprentissage listées à part viennent de la cartographie Parcoursup ${esc(offre || "")}. Les statistiques officielles ne les couvrent plus depuis 2022 : elles n'ont ni zone, ni taux d'accès.</p>`;
    bar.querySelectorAll("details.dd").forEach((d) => d.addEventListener("toggle", () => {
      if (!d.isConnected) return;      // the event comes a little later: a menu already replaced never closes the one that replaced it
      if (d.open) { carteUI.open = d.dataset.dd; bar.querySelectorAll("details.dd[open]").forEach((o) => { if (o !== d) o.open = false; }); }
      // audit 8 eleventh pass (mesures A-M1): a right-hand filter's panel ran past the screen at 800-1280 px (sideways scroll):
      // it opens towards the left when its right edge would leave the window
      if (d.open) { const pn = d.querySelector(".dd-panel"); if (pn) { pn.classList.remove("dd-right"); if (pn.getBoundingClientRect().right > document.documentElement.clientWidth - 8) pn.classList.add("dd-right"); } }
      else if (carteUI.open === d.dataset.dd) carteUI.open = null;
    }));
    bar.querySelectorAll("[data-clear]").forEach((b) => { b.onclick = () => { F[b.dataset.clear] = []; save(); }; });
    bar.querySelectorAll("[data-clear-jury]").forEach((b) => { b.onclick = () => { juryGroups().forEach(([gr]) => { F[gr] = []; }); save(); }; });
    bar.querySelectorAll("[data-g]").forEach((el) => { el.onchange = () => {
      const gr = el.dataset.g; F[gr] = [...bar.querySelectorAll(`[data-g="${gr}"]:checked`)].map((x) => x.dataset.o);
      if (gr === "statut") F.statutChoisi = true;      // the student's own choice is never moved to a new default
      carteUI.focus = `[data-g="${gr}"][data-o="${el.dataset.o}"]`; save(); }; });
    bar.querySelectorAll("[data-clear-dips]").forEach((b) => { b.onclick = () => { sel.d = []; sel.m = {}; reselect(); }; });
    bar.querySelectorAll("[data-dip]").forEach((el) => { el.onchange = () => {
      const picked = [...bar.querySelectorAll("[data-dip]:checked")].map((x) => x.dataset.dip);
      sel.d = FAC.diplomes.map((d) => d.label).filter((d) => picked.includes(d));
      sel.m = Object.fromEntries(sel.d.map((d) => [d, sel.m[d] || []]));
      carteUI.focus = `[data-dip="${CSS.escape(el.dataset.dip)}"]`;        // audit 10, PR 9: the box just ticked keeps the keyboard
      reselect(); }; });
    bar.querySelectorAll("[data-men]").forEach((el) => { el.onchange = () => {
      const d = el.dataset.mdip;
      sel.m[d] = [...bar.querySelectorAll("[data-men]:checked")].filter((x) => x.dataset.mdip === d).map((x) => x.dataset.men);
      carteUI.focus = `[data-men="${CSS.escape(el.dataset.men)}"][data-mdip="${CSS.escape(d)}"]`; carteUI.dit = true; store.set("carteSel", sel); history.replaceState(null, "", carteHash(sel)); carteUI.page = 0; panel(); draw(); }; });
    bar.querySelectorAll(".cmen-q").forEach((el) => { el.oninput = () => {
      const q = foldText(el.value.trim());
      el.closest("fieldset").querySelectorAll("[data-men-label]").forEach((lab) => { lab.hidden = !!q && !lab.dataset.menLabel.includes(q); }); }; });
    const rs = document.getElementById("dd-reset");
    if (rs) rs.onclick = resetFilters;
    if (carteUI.focus) { const el = bar.querySelector(carteUI.focus); if (el) el.focus(); carteUI.focus = null; }
  }
  // the figures for the student's doublette or line: one request per page of the list, kept for the profile
  function figures(list) {
    if (!ok) return;
    // a figure not yet asked, or (no average) its reading ingredients missing (Codex, PR #140: a figure kept from another band)
    const want = list.filter((f) => f.stats !== false && (!ctx.chiffres.has(f.cod_aff_form) || (!avg && lec[f.cod_aff_form] === undefined && ctx.chiffres.get(f.cod_aff_form) !== null && ctx.chiffres.get(f.cod_aff_form) !== false)))
      .map((f) => f.cod_aff_form).slice(0, 40).sort((a, b) => a - b);      // by number: the order never says which one is nearest
    if (!want.length) return;
    want.forEach((c) => ctx.chiffres.set(c, null));
    const band = avg ? "" : `&mention_bac=${encodeURIComponent(bandParam(VP))}`;   // sprint FV: the cards' ingredients with them
    api(`/api/carte/chiffres?codes=${want.join(",")}&${sq}${band}`).then((r) => {
      Object.entries(r.chiffres || {}).forEach(([c, x]) => ctx.chiffres.set(c, x));
      Object.entries(r.lectures || {}).forEach(([c, x]) => { lec[c] = x.lec; });      // sprint FV: the cards' ingredients
      if (!avg) want.forEach((c) => { if (lec[c] === undefined) lec[c] = null; });     // asked, none published: never asked again
      if (seq === carteUI.seq && $view.dataset.rendered === "carte") drawCards();
    }).catch(() => {             // sprint A4 (elite red team): a failed load is said on the card, never « chargement… » forever
      want.forEach((c) => ctx.chiffres.set(c, false));
      if (seq === carteUI.seq && $view.dataset.rendered === "carte") drawCards();
    });
  }
  function draw(fetch = true) {
    // audit PR 4: the map's moveend (an animated zoom ending) or a late answer may land after the visitor left the page or
    // opened it again: never draw into elements that are gone (the testers' « Cannot set properties of null »)
    if (seq !== carteUI.seq || $view.dataset.rendered !== "carte" || !document.getElementById("cs-status")) return;
    const kw = carteUI.kw, kept = carteFilter(shown(), Fz(), undefined, kw);
    // a place to show first: the map moves and its moveend draws the list, so nothing is ranked or drawn twice (sprint A4: the
    // automatic place made the first draw rank the names, then return; red team CO6 counts full draws)
    if (carteUI.fit && carteUI.map) {
      carteUI.fit = false;
      const pts = kept.filter((f) => f.lat != null).flatMap((f) => carteVise(f, F.lieu));
      // sprint 5: no zoom animation while the page has no list yet: its end drew the list 0.25 s later, a second time when the zones came first
      const vif = lastCards ? {} : { animate: false };
      if (F.autour) { carteUI.map.fitBounds(carteCercle(F.autour), vif); return; }      // the whole circle, whatever the screen: the list is what the map shows
      if ((kw || F.lieu) && pts.length) { carteUI.map.fitBounds(pts, { maxZoom: 12, padding: [24, 24], ...vif }); return; }   // moveend draws again
    }
    const tient = carteTient();
    const vb = carteUI.map && carteUI.map.getBounds();
    const inView = (f) => !vb || !vb.isValid() || (f.lat != null && (vb.contains([f.lat, f.lon]) || autresLieux(f).some((p) => vb.contains([p[0], p[1]]))));
    const rank = carteNameRank(C), sortName = new Map(kept.map((f) => [f, carteSortName(f)]));
    const byName = (a, b) => { const x = rank.get(sortName.get(a)), y = rank.get(sortName.get(b));
      return x !== undefined && y !== undefined ? x - y : FR_COLL.compare(sortName.get(a), sortName.get(b)); };
    kept.forEach((f) => { f.dist = F.autour && f.lat != null ? Math.round(carteKm(F.autour, f)) : null;
      f.distDe = f.dist != null ? F.autour.ville || "" : ""; });
    // audit 7 round 5 (Dubois): « BUT informatique Nantes » read « Nantes » as a place (its académie), and IUT Laval came first: a
    // town the keyword names orders the list by distance to it, after the words (no radius, nothing filtered, the place field empty)
    const kt = kwTown(kw), kdist = (f) => (kt && f.lat != null ? carteKm(kt, f) : 1e9);
    const typed = new Set(dpWords(F.q || ""));
    if (kw) { const n = carteMotsTapes(kw); kept.forEach((f) => { if (f.nouvelle) kw.mots.set(f.cod_aff_form, n); }); }
    // audit 8 sixth pass (Sophie, « BUT carrières sociales », académie de Rennes: IUT de Rennes 15th, 1st for the engine): with no
    // place typed, the profile's académie comes before the share of the name's words typed
    const myAcad = kw && !F.autour && !F.lieu && !kt ? storedAcad() : null;
    const listed = kept.filter((f) => inView(f) || f.lat == null)
      // R10: formations with published figures first, then the apprenticeship offers; then distance (around a town), then the
      // name without its leading punctuation ("(CFA …)" sorted with C). Never by a figure.
      // lot 1, PR 13 (owner): with a keyword, the formations whose names carry more of the typed words come first, BEFORE the
      // distance; then the distance, the engine's relevance, the name
      // owner, 2026-12-18 (audit 8 eleventh pass): without a keyword, the formations absent from the latest Parcoursup map come last
      // (Explorer opened on a one-year FCIL with 1 admit that no longer recruits); a typed name keeps its own order
      .sort((a, b) => carteApres(a, kw) - carteApres(b, kw) || (kw ? 0 : absLast(a) - absLast(b)) || (F.q || F.autour ? 0 : (a.statut === "prive") - (b.statut === "prive"))
        || (kw ? (kw.mots.get(b.cod_aff_form) ?? 0) - (kw.mots.get(a.cod_aff_form) ?? 0) : 0)
        || (myAcad ? (b.academie === myAcad) - (a.academie === myAcad) : 0)
        || (kw ? kwFit(b, typed) - kwFit(a, typed) : 0)
        || (F.autour ? (a.dist ?? 1e9) - (b.dist ?? 1e9) : kt ? kdist(a) - kdist(b) : 0)
        || (kw ? (kw.rank.get(a.cod_aff_form) ?? 1e9) - (kw.rank.get(b.cod_aff_form) ?? 1e9) : 0)
        || byName(a, b));
    // lot N part 2: a chosen order comes right after « figures first »; the default keeps the order above. Distance needs a point
    // (the place typed, the town the keyword names, else the profile's town); without one the default order stays
    const ref = F.autour || kt || (home && isNum(home.lat) ? home : null);
    const kmOf = (f) => (ref && f.lat != null ? carteKm(ref, f) : 1e9);
    let tri = carteUI.tri === "distance" && !ref ? "pertinence" : carteUI.tri;
    let voisin = null, reliees = false;
    const rang = (f) => { const s = voisin(f); return s === 1 ? 2 : s > 0 ? 1 : 0; };
    if (tri === "voeux" || tri === "solides") {
      const mes = new Set(voeux.get()), cle = (f) => `${f.diplome}|${f.groupe ?? ""}`;
      const miennes = new Set(C.rows.filter((f) => mes.has(f.cod_aff_form)).flatMap((f) => [cle(f), ...(f.nouvelle && f.diplome === "Licence Portail Santé (LPS)" ? [`Licence|${f.groupe ?? ""}`] : [])]));
      if (!miennes.size) { if (tri === "voeux") tri = "pertinence"; else voisin = () => 0; }
      else if (INTERETS) { const M = filieresProches(INTERETS, miennes); reliees = M.reliees; voisin = (f) => { const s = M.get(cle(f)) || M.get(`${f.diplome}|`) || 0; return s >= PROCHE_MIN ? s : 0; }; }
      else { voisin = (f) => (miennes.has(cle(f)) ? 1 : 0); api("/api/interets").then((d) => { INTERETS = d; if (["voeux", "solides"].includes(carteUI.tri) && seq === carteUI.seq) draw(); }, () => {}); }
    }
    if (tri !== "pertinence") {
      const key = tri === "taux" ? (a, b) => (isNum(b.taux_acces_ens) ? b.taux_acces_ens : -1) - (isNum(a.taux_acces_ens) ? a.taux_acces_ens : -1)
        : tri === "distance" ? (a, b) => kmOf(a) - kmOf(b)
        // the list's own filières, then the ones that lead to the same jobs, then the others; in each, the solid sécurités first
        // « solides »: the order of Mes vœux's button, those of every filière before anything else
        : tri === "voeux" || tri === "solides" ? (a, b) => (tri === "solides" ? (carteSorte(b) === "securite") - (carteSorte(a) === "securite") : 0) || rang(b) - rang(a) || (carteSorte(b) === "securite") - (carteSorte(a) === "securite") || voisin(b) - voisin(a) || kmOf(a) - kmOf(b) : () => 0;
      const pos = new Map(listed.map((f, i) => [f, i]));
      listed.sort((a, b) => (a.stats === false) - (b.stats === false) || key(a, b) || (tri === "nom" ? byName(a, b) : pos.get(a) - pos.get(b)));
    }
    // audit PR 4 (owner, 2026-11-23): once the student unticks the paid private establishments (shown since 2026-12-18), the list SAYS how
    // many of them the other criteria would show, with a button that ticks their box
    const noGridN = carteNoGrid(shown(), Fz(), kw);   // owner, 2026-11-27: what the jury filter leaves out for want of a grid, said
    const paid = carteHiddenPaid(shown(), Fz(), kw), showPaid = () => { F.statut = [...new Set([...F.statut, "prive"])]; save(); };
    setHtml(document.getElementById("cs-status"), [
      kw ? kwChips(kw, F.autour || kt) : "",
      kw ? kw.notes.map((n) => `<div class="info">${lpsText(n)}</div>`).join("") + (kw.notes.some((n) => /Licence Portail Santé/.test(n)) ? lpsRegles(false) : "") : "",
      kw && ADULT_WORDS.test(F.q || "") ? `<div class="info">${ADULT_NOTE}</div>` : "",
      carteUI.kwErr ? `<p class="warn small">La recherche par mot-clé n'a pas abouti : ${esc(carteUI.kwErr)}. La liste montre toutes les formations.</p>` : "",
      carteUI.lieuBad ? `<p class="warn small">Lieu non reconnu : « ${esc(carteUI.lieuBad)} ». Choisissez une ville, un département, une académie ou une région dans la liste.</p>` : "",
      // January 2027, sprint 2 (audit 13): « dentiste », « avocat », « notaire » name a job, no formation: the way to its page and studies
      kw && (kw.metiers || []).length ? kw.metiers.map(([id, nom]) => `<p class="info small cs-metier">Vous cherchez le métier « ${esc(nom)} » ? <a class="btnlink" href="#/metiers/${encodeURIComponent(id)}">Voir le métier et les études qui y mènent</a></p>`).join("") : "",
      // audit 11, PR 4: a list ordered « close to my vœux » that has none of them says so, never languages above a management vœu unexplained
      voisin && listed.length && !listed.some((f) => rang(f) > 0) ? `<p class="info small cs-voisin">Aucune formation de cette liste n'est dans les filières de vos vœux${reliees ? ", ni dans une filière qui mène aux mêmes métiers" : ""}. Élargissez le rayon ou retirez le filtre par zone pour en voir.</p>` : "",
      noGridN ? `<p class="small muted cs-nogrid">${fmt(noGridN)} formation${noGridN > 1 ? "s" : ""} sans grille publiée sur leur fiche ${noGridN > 1 ? "ne sont" : "n'est"} pas retenue${noGridN > 1 ? "s" : ""} par le filtre « Ce que regarde le jury ».</p>` : "",
      // sprint A4 (owner, 2026-12-06): the place a first visit starts from is said, with « toute la France » in one click
      carteUI.lieuAuto && (F.lieu || F.autour) ? `<p class="small cs-auto">${carteUI.lieuAuto === "academie" ? "La recherche part de votre académie" : `La recherche part de votre ville, ${fmt(CARTE_KM_DEFAULT)} km autour`}, indiquée dans « Mon profil ». <button type="button" class="linkish" data-toute-france>Chercher dans toute la France</button></p>` : "",
      // sprint A4 (Léa: a zone filter kept from a visit hid most formations): an active zone filter is ALWAYS said, never only on entry
      zonesKo ? `<div class="warn cs-zones-ko" role="alert">Vos zones n'ont pas pu être chargées. La liste et les taux restent justes${(F.zones || []).length ? " ; votre filtre par zone est suspendu" : ""}. <button type="button" data-err-retry>Réessayer</button></div>` : "",
      !zonesKo && (F.zones || []).length ? `<p class="small cs-zones">Filtre « Votre zone » actif : seulement ${esc(F.zones.map(carteSorteLabel).join(", "))}${F.zones.includes("securite") && F.zones.includes("confirmer") ? "<span data-zones-n></span>" : ""}. <button type="button" class="linkish" data-clear-zones>Retirer ce filtre</button></p>` : "",
      (carteUI.restored || []).filter((x) => x !== "Votre zone").length ? `<p class="small cs-restored">Filtres gardés de votre dernière visite : ${esc(carteUI.restored.filter((x) => x !== "Votre zone").join(", "))}. <button type="button" class="linkish" data-reset-filters>Réinitialiser les filtres</button></p>` : "",
      // audit PR 8: nothing kept but paid formations hidden = say THAT, never « aucune formation ne correspond » beside them
      !kept.length && paid ? `<p class="info cs-paid-only">Les ${fmt(paid)} formation${paid > 1 ? "s" : ""} qui correspond${paid > 1 ? "ent" : ""} à votre recherche ${paid > 1 ? "sont" : "est"} dans des établissements privés payants, masqués par défaut. <button type="button" class="linkish" data-show-paid>Les afficher</button></p>`
      : !kept.length && (kw || F.lieu || F.autour || carteActive(F).length || sel.d.length) ? `<p class="muted">Aucune formation ne correspond.${carteActive(F).length || sel.d.length ? ` Filtres actifs : ${esc([...typesTxt(), ...carteActive(F)].join(", "))}. <button type="button" class="linkish" data-reset-filters>Réinitialiser les filtres</button>` : ""} Essayez un sigle (BTS, BUT, MPSI…), un intitulé (droit, psychologie…) ou un autre lieu.</p>${carteSuite(F, F.lieu || F.autour ? carteFilter(shown(), { ...Fz(), lieu: null, autour: null }, undefined, kw).length : 0)}` : "",
    ].join(""));
    const ordre = document.getElementById("cs-ordre"); if (ordre) ordre.textContent = carteOrdreTxt(tri, F);
    document.querySelectorAll("#cs-status [data-reset-filters]").forEach((b) => { b.onclick = resetFilters; });
    document.querySelectorAll("#cs-status [data-show-paid]").forEach((b) => { b.onclick = showPaid; });
    document.querySelectorAll("#cs-status [data-clear-zones]").forEach((b) => { b.onclick = () => { F.zones = []; save(); }; });
    document.querySelectorAll("#cs-status [data-toute-france]").forEach((b) => { b.onclick = () => {
      carteUI.lieuAuto = ""; F.auto = ""; F.lieu = null; F.autour = null; F.lieuTxt = ""; lieuEl.value = ""; kmBox.hidden = true;
      // Codex: the list keeps the formations inside the map's view, so the map goes back to the whole country itself (no place
      // or words are left for the fit block to move it, which kept it on the académie)
      carteUI.fit = false; if (carteUI.map) carteUI.map.fitBounds(CARTE_FRANCE, { animate: false }); save();
    }; });
    const counts = {}; kept.forEach((f) => { const k = carteSorte(f); counts[k] = (counts[k] || 0) + 1; if (k === "securite" && f.distance === "totale") counts.loin = (counts.loin || 0) + 1; });
    // sprint 13.1: « 1 solide, 22 à confirmer », as beside the button of Mes vœux
    const zc = document.querySelector("#cs-status [data-zones-n]");
    if (zc && zonesReady && kept.length) zc.textContent = ` : ${aireTxt({ securite: 0, confirmer: 0, ouvert: 0, ...counts }, (F.zones || []).includes("ouvert"))}`;
    // audit 8 ninth pass (Inès m1): « en montre 3 » above « 7 formations » counted the apprenticeship offers on one side only
    const nNoStat = kept.filter((f) => f.stats === false).length, nNew = kept.filter((f) => f.stats === false && f.nouvelle).length;
    // owner, 2026-12-22: the newest map's new formations are counted apart from the apprenticeship offers (neither has figures)
    const noStat = [nNoStat - nNew ? `${fmt(nNoStat - nNew)} en apprentissage sans chiffres` : "", nNew ? `${fmt(nNew)} sans chiffres du ministère` : ""].filter(Boolean).join(", ");
    setHtml(document.getElementById("carte-count"), `${fmt(kept.length)} formation${kept.length > 1 ? "s" : ""} correspondant à vos critères${nNoStat ? ` (${fmt(kept.length - nNoStat)} avec des chiffres d'admission, ${noStat})` : ""} · ${fmt(listed.length)} dans la partie visible de la carte${paid
      ? `<br><span class="cs-paid">${fmt(paid)} formation${paid > 1 ? "s" : ""} d'établissements privés payants ${paid > 1 ? "masquées" : "masquée"} — <button type="button" class="linkish" id="cs-paid" data-show-paid>les afficher</button></span>` : ""}`);
    document.querySelectorAll("[data-show-paid]").forEach((pb) => { pb.onclick = showPaid; });
    // owner, 2026-12-05: the diploma page, when the search's formations all belong to one (diplomeOfRows)
    // (diplomeOfRows), else the one the typed words name (diplomeOfWords) when the search keeps some of its formations
    const dk = diplomeOfRows(kept), words = kw ? kw.words : null, token = dk || (words && words.length ? `mots:${words.join(" ")}` : null);
    carteUI.dk = token;
    if (!token) setHtml(document.getElementById("carte-dip"), "");
    else {
      const has = (f, k) => f.stats !== false && carteGroupes(f).some((g) => `${f.diplome}\u0000${g}` === k);
      const shownN = kept.filter((f) => f.stats !== false).length;
      const paidIn = dk ? carteHiddenPaid(shown().filter((f) => has(f, dk)), Fz(), kw) : 0;
      diplomesCat().then((cat) => {
        const box = document.getElementById("carte-dip");
        if (!box || seq !== carteUI.seq || carteUI.dk !== token || $view.dataset.rendered !== "carte") return;
        let p = dk ? cat.get(dk) : null, mixed = false;
        if (!p && words) {
          p = diplomeOfWords(words, cat);
          if (p && !kept.some((f) => has(f, `${p.diplome}\u0000${p.groupe}`))) p = null;    // none of its formations in the list
          mixed = !!p;
        }
        const tient = carteTient();
        setHtml(box, diplomeHint(p, shownN, paidIn, mixed));
        tient();
      });
    }
    setHtml(document.getElementById("carte-legend"), ok && !zonesReady ? `<span class="muted">${zonesKo ? "Zones indisponibles pour le moment." : "Zones en cours de chargement…"}</span>` : ok ? carteLegende(counts) : `<span><i class="lg-autre" style="background:var(--muted)"></i>${isReo(store.get("profile", null)) ? "Formation (pas de zone hors terminale)" : "Formation (sans profil, pas de zone)"}</span>`);
    const lieuDit = (F.lieu || F.autour) && F.lieuTxt ? F.lieuTxt.replace(MA_VILLE, "") : "";
    lastCards = { listed, empty: !kept.length && paid
      ? `Aucune formation publique ou privée sous contrat ne correspond : ${paid > 1 ? `les ${fmt(paid)} trouvées sont` : "la seule trouvée est"} dans des établissements privés payants (voir ci-dessus).`
      : !kept.length && lieuDit ? `Aucune formation ne correspond à ces filtres autour de « ${lieuDit} ». ` : null };
    drawCards();
    // audit 10, PR 11 (produit M6): nothing found = the ways on only; no sort, legend or link to share for an empty list
    ["#cs-ordre", ".cs-tri", ".cs-lire", "#carte-legend", ".cs-share-card"].forEach((s) => { const e = $view.querySelector(s); if (e) e.hidden = !kept.length; });
    // the ways to the map and back, only when it could be loaded and one of the formations found has a place on it
    const surCarte = !!carteUI.map && kept.some((f) => f.lat != null);
    ["carte-voir", "carte-liste"].forEach((id) => { document.getElementById(id).hidden = !surCarte; });
    tient();
    // lot 1, PR 11: after « Rechercher » the page goes down to the results on a phone (the first one was about two screens
    // lower: Yanis), and the count is said in the status line and takes the focus (audit 10, PR 9)
    if (carteUI.jump) { carteUI.jump = false; carteJump(kept.length); }
    // data-arrivee: the route, which ends after this, leaves the focus on the map (`a11yAfterRoute`)
    if (vers && surCarte && narrow() && vers.geste === gardeFocus.geste) { box.dataset.arrivee = "1"; carteVers(true); }
    vers = null;
    if (fetch) figuresPage();
    points(kept);
    // audit 10, PR 9: a filter, an order or a type ticked says its new count (a blind student did not know the list was empty)
    if (carteUI.dit && !carteUI.jump) dire(resultatsTxt(kept.length));
    carteUI.dit = false;
  }
  // sprint 5: the map's points in a step of their own, after the cards (on a phone the map is thousands of pixels under them); a newer
  // draw or another page replaces a step that has not run yet
  async function points(kept) {
    const tour = (carteUI.tour = (carteUI.tour || 0) + 1);
    await souffle();
    if (tour !== carteUI.tour || seq !== carteUI.seq || !carteUI.map || $view.dataset.rendered !== "carte") return;
    // reached with Tab, a pin near the edge brings the map to itself, and the map that moves draws its pins again: the keyboard stays on that one
    const pins = () => carteUI.layer.getLayers(), la = gardeFocus.clavier && pins().find((m) => m.getElement() === document.activeElement);
    carteUI.layer.clearLayers();
    const map = carteUI.map, un = (gp) => { const vus = new Set(); return gp.filter((p) => !vus.has(p.f) && vus.add(p.f)); },      // one formation counted once in a circle
      pts = kept.filter((f) => f.lat != null).flatMap((f) => [[f.lat, f.lon], ...autresLieux(f)].map(([lat, lon]) => { const p = map.latLngToLayerPoint([lat, lon]); return { x: p.x, y: p.y, f, lat, lon }; }));
    // from zoom 16 every formation is drawn on its own (several in one building would never split otherwise)
    for (const gp of (map.getZoom() >= 16 ? pts.map((p) => [p]) : carteClusters(pts, map.getZoom() >= 13 ? 20 : 52).map(un))) {
      if (gp.length === 1) {
        const f = gp[0].f;
        L.marker([gp[0].lat, gp[0].lon], { icon: L.divIcon({ className: "carte-pin", html: carteMarker(f), iconSize: [18, 18] }), keyboard: true, formation: f.cod_aff_form, title: zonesKo ? f.etablissement : `${f.etablissement}${carteMotZone(f)}` })
          .on("click", () => { carteUI.sel = f.cod_aff_form; showSel(true); }).on("keydown", pinTouche).addTo(carteUI.layer);
      } else {
        const lat = gp.reduce((a, p) => a + p.lat, 0) / gp.length, lon = gp.reduce((a, p) => a + p.lon, 0) / gp.length, ring = carteRing(gp);
        L.marker([lat, lon], { icon: L.divIcon({ className: "carte-pin", html: ring.html, iconSize: [ring.size, ring.size] }), keyboard: true, title: `${gp.length} formations` })
          .on("click", () => map.setView([lat, lon], Math.min(map.getZoom() + 2, 18))).on("keydown", pinTouche).addTo(carteUI.layer);
      }
    }
    if (la) {
      const loin = (m) => m.getLatLng().distanceTo(la.getLatLng()), m = pins().filter((x) => x.options.formation === la.options.formation).sort((x, y) => loin(x) - loin(y))[0];
      const vu = m && L.bounds([0, 0], map.getSize()).contains(map.latLngToContainerPoint(m.getLatLng()));
      map.panInside = () => map;                                       // the map never moves again for it: moved, drawn, moved without an end
      (vu ? m.getElement() : map.getContainer()).focus({ preventScroll: true });
      delete map.panInside;
    }
  }
  function figuresPage() {
    const l = lastCards.listed;
    figures(l.slice(carteUI.page * cartePage(), (carteUI.page + 1) * cartePage()).concat(rows.filter((f) => f.cod_aff_form === carteUI.sel)));
  }
  // audit PR 8: the cards alone, drawn again from the last list (the cards' details or the profile figures arrived): no filter
  // count, sort or map marker is redone for an answer that changes none of them (each full draw blocked a phone ~0.3 s)
  function drawCards() {
    if (!lastCards || seq !== carteUI.seq || $view.dataset.rendered !== "carte" || !document.getElementById("carte-items")) return;
    const tient = carteTient();
    showSel();
    // step 10: a late answer (figures, zones) redraws the cards: the button or link that held the keyboard focus gets it back
    const items = document.getElementById("carte-items"), on = items.contains(document.activeElement) ? document.activeElement : null;
    const cle = on && ["data-voeu", "data-cmp", "data-appvoeu", "href"].find((k) => on.hasAttribute(k)), val = cle && on.getAttribute(cle);
    // its card and its rank there: a card links its formation twice (its title, « Voir la fiche complète » in « Détail »); or the title of a fold
    const carte = on && (cle || on.tagName === "SUMMARY") ? on.closest("[data-pick]") : null, pareils = (k) => [...k.querySelectorAll(cle ? `[${cle}]` : "summary")].filter((x) => !cle || x.getAttribute(cle) === val), rang = carte ? pareils(carte).indexOf(on) : -1;
    gardeOuverts(items, () => { items.innerHTML = carteList(lastCards.listed, ctx, lastCards.empty); });
    if (carte || cle) { const k = carte && [...items.querySelectorAll("[data-pick]")].find((x) => x.dataset.pick === carte.dataset.pick), b = k ? pareils(k)[rang] : cle && pareils(items)[0]; if (b) b.focus({ preventScroll: true }); }
    bindCarte();
    tient();
    document.querySelectorAll("[data-cpage]").forEach((b) => { b.onclick = () => { carteUI.page = Math.max(0, carteUI.page + Number(b.dataset.cpage)); drawCards(); figuresPage();
      const top = document.getElementById("carte-count"), un = cartePage(), de = carteUI.page * un + 1;
      dire(`Page ${fmt(carteUI.page + 1)} : formations ${fmt(de)} à ${fmt(Math.min(de + un - 1, lastCards.listed.length))} sur ${fmt(lastCards.listed.length)}`);
      if (top) { focusLa(top); top.scrollIntoView({ block: "start" }); } }; });   // audit 5 (Yanis): the new page from its top
    document.querySelectorAll("[data-pick]").forEach((el) => { el.onclick = (e) => { if (e.target.closest("a,button,details")) return; carteUI.sel = el.dataset.pick; showSel(false); }; });
  }
  // R10: a formation chosen on the MAP is pinned at the top of the list (its card, with a close button); one chosen in the
  // list is only marked there. Its figures are asked whatever chose it (Codex, R9).
  function showSel(fromMap) {
    const f = rows.find((x) => x.cod_aff_form === carteUI.sel);
    if (fromMap !== undefined) carteUI.pin = !!fromMap;
    // the figures of the card come after it: drawn again, the control that held the keyboard focus (« Fermer », a link, an « i ») gets it back
    const epingle = document.getElementById("carte-sel"), actif = document.activeElement, on = actif !== epingle && epingle.contains(actif) ? actif : null;
    const cle = on && cleDe(on), pareils = () => [...epingle.getElementsByTagName(on.tagName)].filter((x) => cleDe(x) === cle), rang = on && pareils().indexOf(on);
    const ferme = on && on.matches(".tip-off");      // an « i » closed with Escape stays closed (read before: the « i » taken away forgets it)
    gardeOuverts(epingle, () => { epingle.innerHTML = f && carteUI.pin ? carteCard(f, ctx, true) : ""; });
    const la = on && pareils()[rang];
    if (la && ferme) la.classList.add("tip-off");
    if (la) la.focus({ preventScroll: true });
    bindCarte();
    document.querySelectorAll(".carte-rc").forEach((el) => el.toggleAttribute("aria-current", el.dataset.pick === carteUI.sel));
    if (f) figures([f]);          // a marker's formation may be on no loaded page of the list (Codex): its figures too
    // on a phone from its top, « Voir la carte » whole above it: « nearest » showed the end of a card taller than the screen
    if (fromMap && f) document.getElementById("carte-sel").scrollIntoView({ block: narrow() ? "start" : "nearest" });
  }
  function bindCarte() {
    // audit 10, PR 9: a vœu or a comparator tap changes no filter, count, order or marker: the cards alone (0.57 s before, on a phone)
    bindVoeuButton(drawCards);
    $view.querySelectorAll("[data-cmp]").forEach((b) => { b.onclick = () => basketAction(b.dataset.cmp, drawCards, [`[data-cmp="${b.dataset.cmp}"]`, "#carte-count"], b.dataset.nom); });
    $view.querySelectorAll("[data-unpin]").forEach((b) => { b.onclick = () => { carteUI.sel = null; carteUI.pin = false; showSel(); gardeFocus(null, auClavier("#carte-osm")); }; });      // back to the map it was chosen on
  }
  carteUI.tient = false;                          // a drawing that failed on the page before never disables it here
  document.getElementById("carte-voir").onclick = () => carteVers(true);
  document.getElementById("carte-liste").onclick = () => carteVers(false);
  const triEl = document.getElementById("cs-tri");
  if (triEl) triEl.onchange = () => { carteUI.tri = CARTE_TRIS.some(([k]) => k === triEl.value) ? triEl.value : "pertinence"; carteUI.page = 0; carteUI.dit = true; draw(); };
  function save(repanel = true) { carteUI.dit = true; carteUI.restored = []; store.set("carteFiltres2", F); carteUI.page = 0; if (repanel) panel(); draw(); }
  const resetFilters = () => { for (const [gr] of carteGroups()) F[gr] = [...(CARTE_DEFAULT[gr] || [])]; F.zones = []; carteUI.open = null; carteUI.restored = [];
    store.set("carteFiltres2", F); sel.d = []; sel.m = {}; reselect(); };
  const form = document.getElementById("cs-form"), qEl = document.getElementById("cs-q"), lieuEl = document.getElementById("cs-lieu");
  document.getElementById("dd-fold").addEventListener("toggle", (e) => {
    if (narrow()) carteUI.fold = e.target.open;
    if (e.target.open && carteUI.panelDue) panel();
  });
  const kmEl = document.getElementById("cs-km"), kmBox = form.querySelector(".cs-km");
  async function doSearch() {
    const q = qEl.value.trim().slice(0, 200);
    // audit 8 twelfth pass (mesures M1): a town the page moved out of the words is dropped at the next search whose words changed
    if (neSaitPas(q)) { location.hash = "#/interets"; return; }
    if (autoTownStep(F, lieuEl.value.trim(), q)) {
      const V = lieuRendu(F, lieux);
      lieuEl.value = V ? V.txt : ""; kmBox.hidden = !(V && V.km);
      if (V) { F.lieuTxt = V.txt; carteUI.lieuAuto = F.auto = V.auto; if (V.km && [...kmEl.options].some((o) => Number(o.value) === V.km)) kmEl.value = String(V.km); }
    }
    const lt = lieuEl.value.trim(), L = carteLieu(lieux, lt);
    if (lt !== F.lieuTxt) { carteUI.lieuAuto = ""; F.auto = ""; }     // sprint A4: the place the page chose is said until the student changes it
    F.q = q;
    F.lieuTxt = L ? lt : "";
    F.lieu = L && L.t !== "ville" ? { t: L.t, v: L.v } : null;
    F.autour = L && L.t === "ville" ? { lat: L.lat, lon: L.lon, km: Number(kmEl.value) || CARTE_KM_DEFAULT, ville: carteLieuNom(lieux, L) || lt } : null;
    carteUI.lieuBad = lt && !L ? lt : "";
    // one token per submission: a slower answer to an earlier keyword never overwrites the latest one (Codex)
    const mine = carteUI.kwTok = (carteUI.kwTok || 0) + 1;
    let kw = null, err = "";
    try { kw = q ? await kwLoad(q) : null; } catch (e) { err = apiErrorText(e); }
    if (mine !== carteUI.kwTok || seq !== carteUI.seq || $view.dataset.rendered !== "carte") return;
    // audit 8 fifth pass (Léa « licence économie Grenoble » = 0, Inès « Marseille » = 3 of 7): a town the keyword names, while
    // the place field is empty, the student's own town or the place the page chose, BECOMES the place (its circle, the radius
    // kept) and leaves the words
    const ktKm = Number(kmEl.value) || CARTE_KM_DEFAULT;
    const kt = kw && (!lt || lt.startsWith(MA_VILLE) || carteUI.lieuAuto) ? kwTownMove(kw, q, lieux, C.rows, ktKm) : null;
    if (kt) {
      lieuAvant(F, lt, carteUI.lieuAuto, kmEl.value);
      F.q = kt.q; F.lieuTxt = kt.label; F.lieu = null; carteUI.lieuAuto = ""; F.auto = ""; F.autoTown = kt.label; F.autoQ = kt.q;
      F.autour = { lat: kt.L.lat, lon: kt.L.lon, km: Number(kmEl.value) || CARTE_KM_DEFAULT, ville: carteLieuNom(lieux, kt.L) || kt.label };
      qEl.value = kt.q; lieuEl.value = kt.label; kmBox.hidden = false;
      try { kw = kt.q ? await kwLoad(kt.q) : null; } catch (e) { err = apiErrorText(e); }
      if (mine !== carteUI.kwTok || seq !== carteUI.seq || $view.dataset.rendered !== "carte") return;
    } else if (carteUI.lieuAuto && kwNommeLieu(kw)) {
      // owner, 2026-12-24 (« infirmière Bordeaux » from Lille = 0): the words name a place the circle cannot take (« Toulouse »
      // alone, a région): the place the PAGE chose gives way; one the student typed never does
      lieuAvant(F, lt, carteUI.lieuAuto, kmEl.value); F.autoTown = ""; F.autoVide = q;
      carteUI.lieuAuto = ""; F.auto = ""; F.lieu = null; F.autour = null; F.lieuTxt = ""; lieuEl.value = ""; kmBox.hidden = true;
    }
    carteUI.kw = kw; carteUI.kwErr = err;
    carteUI.fit = true;
    save();
    if (q) suggestLycee(q, "carte");
  }
  form.onsubmit = (e) => { e.preventDefault(); carteUI.kwErr = ""; carteUI.jump = true; doSearch(); };
  // audit PR 8: the place suggestions (thousands of towns) are written when the field is first used, not with the page
  // (their HTML was parsed in the page's first long task on a phone); same list, same order (red team VT13)
  const fillLieux = () => { const dl = document.getElementById("cs-lieux"); if (dl && !dl.options.length) dl.innerHTML = [...lieux.keys()].map((l) => `<option value="${esc(l)}">`).join(""); };
  lieuEl.addEventListener("focus", fillLieux, { once: true });
  lieuEl.oninput = () => { fillLieux(); const L = carteLieu(lieux, lieuEl.value); kmBox.hidden = !(L && L.t === "ville"); };
  kmEl.onchange = () => { if (F.autour) { F.autour = { ...F.autour, km: Number(kmEl.value) || CARTE_KM_DEFAULT }; carteUI.fit = true; save(false); } };
  // the shared link: copied when the browser allows it, else shown selected (never sent anywhere by the site)
  document.getElementById("cs-share").onclick = async () => {
    const link = `${location.origin}/${carteShareLink(F, sel)}`, out = document.getElementById("cs-share-out");
    const said = `Le lien contient vos mots, le lieu tapé et vos filtres${(F.lieuTxt || "").startsWith(MA_VILLE) ? " (pas « Ma ville », qui reste dans votre profil)" : ""} : jamais votre profil ni vos zones. Il ouvre cette recherche sans rien envoyer au site.`;
    let copied = false;
    try { await navigator.clipboard.writeText(link); copied = true; } catch (_) { copied = false; }
    out.hidden = false;
    out.innerHTML = `<p class="small" role="status">${copied ? "Lien copié." : "Copiez ce lien :"} ${esc(said)}</p>
      <input type="text" readonly class="cs-share-link" aria-label="Lien de cette recherche" value="${esc(link)}">`;
    const inp = out.querySelector("input"); inp.focus(); inp.select();
  };
  const ch = document.getElementById("chome");
  if (ch) ch.onclick = () => { lieuEl.value = `Ma ville : ${villeLabel(home)}`; kmBox.hidden = false; doSearch(); };
  if (!carteUI.ddBound) {                         // one dropdown open at a time: a click elsewhere or Escape closes it
    carteUI.ddBound = true;
    document.addEventListener("click", (e) => {
      if (!e.target.isConnected) return;          // a ticked box re-drew its own dropdown: it stays open
      document.querySelectorAll("details.dd[open]").forEach((d) => { if (!d.contains(e.target)) d.open = false; });
    });
    document.addEventListener("keydown", (e) => {
      if (e.key !== "Escape") return;
      const d = document.querySelector("details.dd[open]");
      if (d) { d.open = false; d.querySelector("summary").focus(); }
    });
  }
  // audit PR 8: zones already here (a cached answer, a quick server) are read before the first draw: one full draw, not two
  const early = ok && zonesEarly !== undefined;
  if (early && applyZones(zonesEarly)) track("journey", { stage: "stage2" });
  if (fresh) {
    await souffle();
    if (seq !== carteUI.seq || $view.dataset.rendered !== "carte") return;
  }
  panel();
  draw();
  // sprint Q3: the cards' keys after the list (one cached answer); a failure leaves the rates out, never "chargement…" forever
  // sprint Vitesse: with a profile, after the zones (a slow phone line shares its bandwidth: the zones come first)
  if (!C.details) (ok ? zonesP.catch(() => null) : Promise.resolve()).then(() => loadDetails(C)).then(() => {
    if (seq !== carteUI.seq || $view.dataset.rendered !== "carte") return;
    // the drawn rows ARE the layer's rows (carteMerge writes on them): coucheDetails filled them, only the cards change
    drawCards();
  }, () => {
    // Codex (PR #116): the estimate outside terminale too: « indisponible », never « chargement… » forever
    rows.forEach((f) => { if (f.bacs === undefined) { f.bacs = null; f.bacsKo = true; } if (f.reo === undefined) f.reo = false; });
    drawCards();
  });
  if (ok && !early) zonesP.then(async (zs) => {
    if (seq !== carteUI.seq || $view.dataset.rendered !== "carte") return;
    if (applyZones(zs)) track("journey", { stage: "stage2" });
    await souffle();
    if (seq !== carteUI.seq || $view.dataset.rendered !== "carte") return;
    panel(); draw();          // a saved zone filter reveals its cards only now: fetch their figures (cached codes are skipped; Codex)
  });
  // the badges after the list (above), one breath later: the cards are redrawn when they come
  if (!RECO) recoLoad().then(async (R) => {
    await souffle();
    if (!R || seq !== carteUI.seq || $view.dataset.rendered !== "carte") return;
    drawCards();
  });
}
// lot N part 2: the sentence under the list says the order chosen (« Trier par »); the official rate is never the chances
// audit 10, PR 11 (produit M6): the ways on from a search without a result: the same words without the place (with their count,
// only when there are some), the jobs, the interests
const carteSuite = (F, partout) => `<ul class="cs-suite">${partout ? `<li><button type="button" class="linkish" data-toute-france>${F.q ? `Chercher « ${esc(F.q)} » dans toute la France` : "Chercher dans toute la France"} (${fmt(partout)})</button></li>` : ""}
      <li><a href="#/metiers">Partir d'un métier</a></li><li><a href="#/interets">Je ne sais pas quoi faire</a></li></ul>`;
function carteOrdreTxt(tri, F) {
  const first = "Liste : les formations avec des chiffres publiés d'abord";
  if (tri === "taux") return `${first}, puis par taux d'accès officiel, du plus élevé au plus bas. Ce taux n'est pas vos chances d'admission.`;
  if (tri === "distance") return `${first}, puis les plus proches d'abord.`;
  if (tri === "nom") return `${first}, puis par nom.`;
  if (tri === "solides") return "Liste : les sécurités solides d'abord, puis les filières de vos vœux et celles qui mènent aux mêmes métiers, puis les autres. Cet ordre n'est pas un classement par chances.";
  if (tri === "voeux") {
    const metiers = INTERETS ? "puis celles qui mènent aux mêmes métiers selon l'Onisep, " : "";      // said once the jobs are read
    return `${first}, puis les filières de vos vœux, ${metiers}puis les autres. Dans chaque groupe, les sécurités solides d'abord. Cet ordre n'est pas un classement par chances.`;
  }
  // audit 10, PR 11 (croissance 1): with no word and no town the name alone ordered the list, and nine of the ten first formations
  // were « privé payant » (« 3iL », « 3IS »): they come after the others there, and the sentence says so
  if (!(F && (F.q || F.autour))) return `${first}, puis par nom, les établissements privés payants après les autres, jamais par chances.`;
  return `${first}, puis${F && F.autour ? " par distance," : ""} par pertinence de votre recherche s'il y a un mot-clé, puis par nom, jamais par chances.`;
}
