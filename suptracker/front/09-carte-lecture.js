// ---- Sprint "Carte": the formations of one filière on an OpenStreetMap map, coloured by the student's zone ----
// The zones are those of "Mon parcours" (the same /api/journey/stage2 rows), never recomputed here; without a profile the
// points are neutral. The map is OpenStreetMap (owner's choice, 2026-11-08) drawn by Leaflet, self-hosted and loaded by this
// page only. The "around a town" filter runs here: no position is ever sent to the site.
const CARTE_ZONES = ["securite", "ouvert", "cible", "ambitieux"];
const CARTE_SHAPE = { securite: "rond", ouvert: "losange", cible: "carré", ambitieux: "triangle" };   // the shape doubles the colour
const CARTE_OTHER = { label: "Autre ou non situé", color: "var(--zone-autre)" };
const CARTE_FRANCE = [[41.3, -5.2], [51.1, 9.6]];                                // metropolitan France on any screen
const CARTE_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";             // one place to change the tile provider
const CARTE_ATTRIB = "© les contributeurs d'OpenStreetMap";
const carteUI = { sel: null, page: 0, map: null, layer: null, type: null, tri: "pertinence" };
// lot N part 2 (owner 2026-12-18, Parcoursup audit): the list's order is the student's choice. « Taux d'accès » is the OFFICIAL
// rate, said so, never the chances; formations without figures (apprenticeship offers) stay last whatever the order
const CARTE_TRIS = [["pertinence", "Pertinence"], ["distance", "Distance"], ["taux", "Taux d'accès officiel"], ["nom", "Nom"], ["voeux", "Proche de vos vœux"], ["solides", "Sécurités solides d'abord"]];
// audit 11, PR 4 (Léa: a BUT GEA in her list, the search around her town opened on a 3D art school): how close a filière is to the ones of
// the list = the jobs both lead to, on Onisep's sheets (the answer of « Je ne sais pas quoi faire », no parameter: the list stays here), a
// job many filières lead to counting less. 1 = a filière of the list, 0 = no job in common
function filieresProches(p, miennes) {
  const de = new Map(), nb = new Map(), cle = (f) => `${p.familles[f][0]}|${p.familles[f][1] ?? ""}`;
  p.metiers.forEach((m, i) => { const fs = [...m[4], ...m[5]]; nb.set(i, fs.length); fs.forEach((f) => { const k = cle(f); if (!de.has(k)) de.set(k, new Set()); de.get(k).add(i); }); });
  const poids = (i) => 1 / Math.log2(1 + nb.get(i)), somme = (xs) => xs.reduce((t, i) => t + poids(i), 0), out = new Map();
  for (const k of miennes) {
    const a = de.get(k) || de.get(`${k.split("|")[0]}|`) || new Set();      // Onisep names some diplomas without a group (business schools)
    for (const [q, b] of de) {
      const deux = [...a].filter((i) => b.has(i)), s = deux.length ? somme(deux) / (somme([...a]) + somme([...b]) - somme(deux)) : 0;
      if (s > (out.get(q) || 0)) out.set(q, s);
    }
  }
  miennes.forEach((k) => out.set(k, 1));
  out.reliees = [...miennes].some((k) => de.has(k) || de.has(`${k.split("|")[0]}|`));      // false: Onisep links none of them to a job
  return out;
}
const PROCHE_MIN = 0.07;                                                  // under it, two filières share a job or two among many: « the others »
function haversineKm(a, b, c, d) {
  const r = Math.PI / 180, x = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2;
  return 12742 * Math.asin(Math.sqrt(x));
}
const carteZone = (f) => (CARTE_ZONES.includes(f.zone) ? f.zone : "autre");
const carteLabel = (z) => (z === "autre" ? CARTE_OTHER.label : ZONES[z].label);
// R4: a map formation outside the three zones: its own reading when it has one (hors-profil...), else the "autre" badge (a ring)
// audit 8 seventh pass: an uncertain hors-profil is named « Hors-profil incertain » on the card too, as on every other page
const carteZoneBadge = (zone, fallback, uncertain, fiab) => (zone && ZONES[zone] ? zoneBadge(zone, !!uncertain, false, undefined, fiab)
  : `<span class="badge zbadge" style="--zc:var(--zone-autre)">${zoneMark("autre")}${esc(fallback)}</span>`);
const carteColor = (z) => (z === "autre" ? CARTE_OTHER.color : ZONES[z].color);
// owner, 2026-12-24: « Autre ou non situé » mixed apprenticeship offers, new formations, rare ones and hors-profil (a real reading).
// The zone filter and the legend name each; every formation is in exactly ONE box. The map keeps one ring for the last four
const CARTE_SORTES = [["securite", "Vœu de sécurité"], ["confirmer", "Sécurité à confirmer"], ["ouvert", "Accès très ouvert"], ["cible", "Vœu cible"], ["ambitieux", "Vœu ambitieux"],
  ["hors_profil", "Hors-profil"], ["rare", "Rare pour votre bac"], ["apprentissage", "En apprentissage"], ["sans", "Nouvelle ou sans chiffres publiés"]];
const CARTE_SORTES_AUTRE = ["hors_profil", "rare", "apprentissage", "sans"];
function carteSorte(f) {
  if (f.stats === false) return f.nouvelle ? "sans" : "apprentissage";
  // « Vœu de sécurité » keeps the SOLID sécurités only, the rule of voeux.read_list; the others have their own box
  if (f.zone === "securite") return f.uncertain || f.small_cohort ? "confirmer" : "securite";
  if (["ouvert", "cible", "ambitieux", "hors_profil"].includes(f.zone)) return f.zone;
  return f.zone && !f.sans_chiffres ? "rare" : "sans";
}
const carteSorteLabel = (k) => CARTE_SORTES.find(([x]) => x === k)[1];
// a mark's words: nothing while its zone is not read (or without a profile), never a guess
const carteMotZone = (f) => (f.stats !== false && !f.zone ? "" : `, ${carteSorteLabel(carteSorte(f)).toLowerCase()}`);
// the zone of each formation is the one of "Mon parcours" (stage 2 rows), as is; none without a profile (red team C1)
// sprint Q3: the map layer arrives as rows of values under key templates (carte.couche); this twin of carte.dec rebuilds
// exactly the objects /api/carte/formations served (red team VT1 compares them). An object = [-(1 + template), values...]
const CARTE_TOUS = "*";
const CARTE_DETAIL_KEYS = ["bacs", "majo", "offres_app", "fiche", "reo", "precision", "taux_suivant"];      // carte.DETAIL_KEYS
function coucheDec(v, K, S, top) {
  if (Array.isArray(v)) {
    if (v.length && Number.isInteger(v[0]) && v[0] < 0) {
      const cols = K.kinds[-1 - v[0]], o = {};
      for (let i = 0; i < cols.length; i++) {
        const x = v[i + 1];
        o[cols[i]] = top && K.dict.has(cols[i]) && Number.isInteger(x) ? S[x] : coucheDec(x, K, S, false);
      }
      return o;
    }
    return v.map((x) => coucheDec(x, K, S, false));
  }
  return v;
}
// sprint 5 (PR 5.2, audit 13: the search page froze a phone 0.3 s several times while it loaded): a pause in which the page answers a
// touch, between two steps of a long computation. `scheduler.yield` puts the rest right after it; elsewhere a timer does
const souffle = () => (typeof scheduler !== "undefined" && scheduler.yield ? scheduler.yield() : new Promise((r) => setTimeout(r, 0)));
const CARTE_SLICE = 1500;
async function coucheDecode(P) {
  const K = { kinds: P.kinds, dict: new Set(P.dict_keys) }, rows = [];
  for (let i = 0; i < P.rows.length; i += CARTE_SLICE) {
    if (i) await souffle();
    for (const r of P.rows.slice(i, i + CARTE_SLICE)) rows.push(coucheDec(r, K, P.strings, true));
  }
  return { session: P.session, offre_apprentissage: P.offre_apprentissage, rows };
}
// the cards' keys (rates per bac, most represented line, apprenticeship offers, Parcoursup page) come in a second answer: they
// are added to the SAME row objects (the cached layer then holds whole formations, as /api/carte/formations served them)
function coucheDetails(C, D) {
  const by = new Map(C.rows.map((f) => [f.cod_aff_form, f]));
  D.rows.forEach((x) => { const f = by.get(x.cod_aff_form); if (f) Object.assign(f, x); });
  C.details = true;
  return C;
}
// audit PR 8: the same as coucheDetails(C, await coucheDecode(P)), in slices of CARTE_SLICE rows with a pause between them (the
// page stays responsive while 21,000 cards' details are decoded on a phone)
async function coucheDetailsParts(C, P) {
  const K = { kinds: P.kinds, dict: new Set(P.dict_keys) };
  const by = new Map(C.rows.map((f) => [f.cod_aff_form, f]));
  for (let i = 0; i < P.rows.length; i += CARTE_SLICE) {
    if (i) await souffle();
    for (const r of P.rows.slice(i, i + CARTE_SLICE)) {
      const x = coucheDec(r, K, P.strings, true), f = by.get(x.cod_aff_form);
      if (f) Object.assign(f, x);
    }
  }
  C.details = true;
  return C;
}
// audit PR 8: the zones are written ON the layer's own rows (copying its 21,000 formations blocked a phone ~0.25 s at every
// visit); each visit writes zone and large again for every row, so nothing read for an earlier profile stays
function carteMerge(neutral, stage2, ok) {
  const zones = new Map(((stage2 && stage2.formations) || []).map((f) => [f.cod_aff_form, f.zone]));
  neutral.forEach((f) => { f.zone = ok ? (zones.get(f.cod_aff_form) || null) : null; f.large = false; f.uncertain = false; f.small_cohort = false; });
  return neutral;
}
// the filter groups, inspired by the Parcoursup map: each group is a list of ticked options; an empty group keeps all.
// "prive" (fee-charging private institutions) is never ticked by default (Plan B's rule); "prive_app" is a private establishment
// outside State contract offering APPRENTICESHIP, free for the apprentice (Code du travail, art. L6211-1): ticked by default
const CARTE_GROUPS = [
  ["statut", "Types d'établissement", [["public", "Publics"], ["contrat", "Privés sous contrat avec l'État / EESC"], ["prive_app", "Privés hors contrat, en apprentissage (gratuit pour l'apprenti)"], ["prive", "Privés (payants)"]]],
  ["app", "Apprentissage", [["non", "Formations hors apprentissage"], ["oui", "Formations en apprentissage"]]],
  ["internat", "Internat", [["mixte", "Internat filles et garçons"], ["filles", "Internat pour filles"], ["garcons", "Internat pour garçons"]]],
  ["amenag", "Aménagements", [["presentiel", "Enseignement en présentiel"], ["partielle", "Enseignement partiellement à distance"], ["totale", "Enseignement entièrement à distance"],
    ["sport", "Aménagements pour sportifs de haut niveau"], ["art", "Aménagements pour artistes confirmés"]]],
  ["select", "Sélectivité", [["oui", "Formations sélectives"], ["non", "Formations non sélectives"]]],
];
// owner, 2026-12-18 (« Lancer le lot N ainsi que tes recommandations sauf le 9 »): the paid private establishments are shown by
// default with their badge (reverses « only on request » for the search page; Plan B and « Compléter » keep it on request)
const CARTE_DEFAULT = { statut: ["public", "contrat", "prive_app", "prive"] };
const CARTE_DEFAULT_OLD = ["public", "contrat", "prive_app"];
// sprint A4 (owner, 2026-12-06): the radius around a town starts at 50 km (25 km left out the next town's campus for most students)
const CARTE_KM_DEFAULT = 50;
// owner, 2026-11-15: ONE search page (list + map), the Parcoursup way. The keyword goes to the search engine (/api/search/codes:
// acronyms, places, typos, in its relevance order); the place (région, département, académie, a town and a radius) and every
// filter are matched HERE, in the browser: the place is never sent.
const REGION_NOM = { "Ile-de-France": "Île-de-France", "Centre": "Centre-Val de Loire", "Grand-Est": "Grand Est", "Nouvelle Aquitaine": "Nouvelle-Aquitaine",
  "Pays-de-la-Loire": "Pays de la Loire", "Réunion": "La Réunion" };
const regionNom = (r) => REGION_NOM[r] || r;
// the places the bar offers, one label each: the profile's town first, then regions, départements, académies, the formations' towns
// Sprint 1 (owner, 2026-11-29): the regions before 2016 (loi n° 2015-29), named by students (« Limousin »): each = its
// départements by code. The SAME table as search.ANCIENNES_REGIONS (red team SC8); offered only when one of its départements has
// a formation in the layer.
const ANCIENNES_REGIONS = {
  "Alsace": ["67", "68"],
  "Aquitaine": ["24", "33", "40", "47", "64"],
  "Auvergne": ["03", "15", "43", "63"],
  "Basse-Normandie": ["14", "50", "61"],
  "Bourgogne": ["21", "58", "71", "89"],
  "Champagne-Ardenne": ["08", "10", "51", "52"],
  "Franche-Comté": ["25", "39", "70", "90"],
  "Haute-Normandie": ["27", "76"],
  "Languedoc-Roussillon": ["11", "30", "34", "48", "66"],
  "Limousin": ["19", "23", "87"],
  "Lorraine": ["54", "55", "57", "88"],
  "Midi-Pyrénées": ["09", "12", "31", "32", "46", "65", "81", "82"],
  "Nord-Pas-de-Calais": ["59", "62"],
  "Picardie": ["02", "60", "80"],
  "Poitou-Charentes": ["16", "17", "79", "86"],
  "Rhône-Alpes": ["01", "07", "26", "38", "42", "69", "73", "74"],
};
function carteLieux(rows, home) {
  const out = new Map(), regions = new Set(), deps = new Map(), acads = new Set(), towns = new Map(), cites = new Map();
  if (home) out.set(`Ma ville : ${villeLabel(home)}`, { t: "ville", v: villeLabel(home), lat: home.lat, lon: home.lon });
  rows.forEach((f) => {
    if (f.region) regions.add(f.region);
    if (f.dep && f.dep_lib) deps.set(f.dep, f.dep_lib);
    if (f.academie) acads.add(f.academie);
    if (f.ville && f.lat != null && !towns.has(f.ville)) towns.set(f.ville, { lat: f.lat, lon: f.lon });
    // January 2027, sprint 2 (audit 13): the ministry files Marseille by arrondissement only: « Marseille » named no place and the whole
    // country was searched. The city is the middle of its formations; Lyon has its own name in the data, Paris its département
    const arr = f.ville && f.lat != null && /^(.+?)\s+\d{1,2}\s*(?:er|e)\s+arrondissement$/i.exec(f.ville);
    if (arr) { const c = cites.get(arr[1]) || { lat: 0, lon: 0, n: 0 }; cites.set(arr[1], { lat: c.lat + f.lat, lon: c.lon + f.lon, n: c.n + 1 }); }
  });
  const nomsDep = new Set([...deps.values()].map(lieuKey));
  cites.forEach((c, v) => { if (!towns.has(v) && !nomsDep.has(lieuKey(v))) towns.set(v, { lat: c.lat / c.n, lon: c.lon / c.n }); });
  [...regions].sort((a, b) => FR_COLL.compare(regionNom(a), regionNom(b))).forEach((r) => out.set(`${regionNom(r)} (région)`, { t: "region", v: r }));
  Object.entries(ANCIENNES_REGIONS).filter(([, codes]) => codes.some((c) => deps.has(c)))
    .sort((a, b) => FR_COLL.compare(a[0], b[0])).forEach(([n]) => out.set(`${n} (ancienne région)`, { t: "anc", v: n }));
  [...deps].sort((a, b) => a[0].localeCompare(b[0], "fr", { numeric: true })).forEach(([c, n]) => out.set(`${n} (${c})`, { t: "dep", v: c }));
  [...acads].sort(FR_COLL.compare).forEach((a) => out.set(acadLieu(a), { t: "acad", v: a }));
  [...towns].sort((a, b) => FR_COLL.compare(a[0], b[0])).forEach(([t, x]) => { if (!out.has(t)) out.set(t, { t: "ville", v: t, lat: x.lat, lon: x.lon }); });
  return out;
}
// a typed place: its exact label, else the same words without accents or case, with or without "(région)" / the code; a code alone.
// Audit 7 (Léa): a phone types « saint etienne », « St Etienne », « l isle d abeau »: hyphens and apostrophes are spaces and « st »
// / « ste » are « saint » / « sainte » (lieuKey, format only: the same letters, never a near name)
const lieuKey = (x) => foldText(x).replace(/[-'’]/g, " ").replace(/\bste\b/g, "sainte").replace(/\bst\b/g, "saint").replace(/\bd (?=[aeiouyh])/g, "de ").replace(/\s+/g, " ").trim();
// audit 7 round 6 (Léa): a search card's distance names the place it is measured from (« 1 km de Lyon »: the formation page and
// Mes vœux measure from the town of « Mon profil », « de chez vous »); the place's own name, its département number dropped
function carteLieuNom(lieux, L) {
  for (const [label, x] of lieux) if (x === L) return label.replace(/ \([0-9][0-9AB]?[0-9]?\)$/, "");
  return "";
}
// audit 8 fifth pass: the town the engine read in the keyword (its interpretation « lieu »), found among the page's towns, and the
// keyword without that town's words; null when the keyword names no town or nothing would be left to search
// audit 8 twelfth pass (mesures M1: « I.U.T de Dijon - Antenne de Nevers » = 0): the town moves only when the engine's best match
// for the whole words lies inside its circle (a town in an establishment's name stays a word)
// audit 8 twelfth pass (M1, Codex): the town the page moved from the words into the place field is remembered while the field still
// holds it and the words are the same (a search sent again keeps it); new words drop it (true: empty the field); a place the student
// typed ends the memory without touching the field
// audit 10, PR 11 (pédagogie m6): « je ne sais pas quoi faire » typed in the search was read as words (0 result, or one certificate
// in pipework): the whole phrase, and nothing else, opens « Je ne sais pas quoi faire »
const neSaitPas = (q) => /^(?:(?:je |j )?(?:ne |n )?sais (?:vraiment |toujours |plus )?pas(?: encore| trop| du tout)?(?: (?:quoi|que) (?:faire|choisir)(?: (?:plus tard|apres le bac|comme etudes))?)?|jsp|(?:je n ai )?aucune idee)$/.test(mfold(q));
// audit 10, PR 11 (produit M5): the place the page gave way with (the student's town, the académie) is kept beside the town moved
// out of the words, and comes back with the next words: « gea lyon » then « bts comptabilité » searched the whole country. Only
// what stood in the field comes back: a field the student had emptied stays empty
const lieuAvant = (F, place, auto, km) => { F.autoAvant = place ? { txt: String(place).slice(0, 120), auto: auto || "", km: Number(km) || CARTE_KM_DEFAULT } : null; };
function lieuRendu(F, lieux) {
  const x = F.autoAvant, L = x && typeof x === "object" && typeof x.txt === "string" ? carteLieu(lieux, x.txt) : null;
  F.autoAvant = null;
  return L ? { txt: x.txt, auto: ["ville", "academie"].includes(x.auto) ? x.auto : "", km: L.t === "ville" ? x.km : 0 } : null;
}
function autoTownStep(F, place, q) {
  // the words named a place the field cannot hold (« infirmière Toulouse »): the field was emptied, other words give it back
  if (F.autoVide) { const back = !place && q !== F.autoVide; if (place || back) F.autoVide = ""; if (back) return true; }
  if (!F.autoTown) return false;
  if (place !== F.autoTown) { F.autoTown = ""; F.autoQ = ""; return false; }
  if (q === F.autoQ) return false;
  F.autoTown = ""; F.autoQ = "";
  return true;
}
// the search engine read a place in the words (a town, a département, a région, an académie)
const kwNommeLieu = (kw) => !!kw && (kw.interp || []).some((i) => i.type === "lieu");
function kwTownMove(kw, q, lieux, rows, km) {
  const it = (kw.interp || []).find((i) => i.type === "lieu" && carteLieu(lieux, i.value) && carteLieu(lieux, i.value).t === "ville");
  if (!it) return null;
  // Codex (PR 237): the place matcher's own reading (lieuKey: « St » = « saint »), so « BTS St Étienne » leaves « BTS »
  const L = carteLieu(lieux, it.value), gone = new Set(lieuKey(it.value).split(" "));
  const rest = String(q).split(/\s+/).filter((w) => w && !lieuKey(w).split(" ").every((x) => gone.has(x))).join(" ").trim();
  if (!rest) return null;
  const label = [...lieux.keys()].find((k) => lieux.get(k) === L) || it.value;
  if (rows && kw.rank) {
    let best = null, br = Infinity;
    for (const f of rows) { const r = kw.rank.get(f.cod_aff_form); if (r !== undefined && r < br) { br = r; best = f; } }
    if (best && (best.lat == null || carteKm(L, best) > (km || CARTE_KM_DEFAULT))) return null;
  }
  return { q: rest, L, label };
}
function carteLieu(lieux, txt) {
  const s = String(txt || "").trim();
  if (!s) return null;
  if (lieux.has(s)) return lieux.get(s);
  const k = lieuKey(s);
  for (const [label, x] of lieux) {
    if (lieuKey(label) === k || lieuKey(label.replace(/ \((?:région|ancienne région|[0-9][0-9AB]?[0-9]?)\)$/, "")) === k || (x.t === "dep" && x.v === s.toUpperCase())) return x;
  }
  // « Paris 5e » is also a town's own name in the map's layer: the arrondissement is read only when no name is exactly the typed one
  for (const [label, x] of lieux) if (x.t === "ville" && lieuKey(label).replace(/ arrondissement$/, "") === k) return x;
  return null;
}
// owner, 2026-11-16: a search shared as a link (#/recherche/<parameters>). Everything travels after "#" (never sent to a server,
// nothing stored by the site): the words, the place TYPED (never the profile's town), the radius, the types, the mentions and the
// filter groups that differ from their default (never the zones: they belong to the reader's own profile). Every value is checked
// when the link is opened (unknown or malformed = dropped, never a default invented).
const CARTE_KMS = [10, 25, 50, 100, 200];
const MA_VILLE = "Ma ville : ";
function carteShareLink(F, sel) {
  const qs = new URLSearchParams();
  if (F.q) qs.set("q", F.q);
  const lt = F.lieuTxt || "";
  if ((F.lieu || F.autour) && lt && !lt.startsWith(MA_VILLE)) { qs.set("lieu", lt); if (F.autour) qs.set("km", String(F.autour.km)); }
  sel.d.forEach((d) => { qs.append("d", d); (sel.m[d] || []).forEach((m) => qs.append("m", `${d}::${m}`)); });
  for (const [gr] of carteGroups()) {
    if (JSON.stringify(F[gr] || []) !== JSON.stringify(CARTE_DEFAULT[gr] || [])) qs.set(`f_${gr}`, (F[gr] || []).join(","));
  }
  return `#/recherche/${encodeURIComponent(qs.toString())}`;
}
// the shared parameters, checked: words and place cut to their fields' sizes, the radius one of the offered values, types and
// mentions through carteSelection (published labels only), each group's options among its own keys
function carteShareRead(raw, FAC) {
  let qs;
  try { qs = new URLSearchParams(String(raw || "")); } catch (_) { return null; }
  const lieuTxt = (qs.get("lieu") || "").slice(0, 120);
  // no prototype: a type named "__proto__", "constructor" or "toString" is an ordinary unknown key, dropped by carteSelection (Codex)
  const m = Object.create(null);
  qs.getAll("m").forEach((x) => { const i = x.indexOf("::"); if (i > 0) { const d = x.slice(0, i); (m[d] = Array.isArray(m[d]) ? m[d] : []).push(x.slice(i + 2)); } });
  const F = {};
  for (const [gr, , opts] of carteGroups()) {
    if (!qs.has(`f_${gr}`)) continue;
    const keys = opts.map(([k]) => k);
    F[gr] = [...new Set(qs.get(`f_${gr}`).split(",").filter((k) => keys.includes(k)))];
  }
  return { q: (qs.get("q") || "").trim().slice(0, 200), lieuTxt: lieuTxt.startsWith(MA_VILLE) ? "" : lieuTxt,
    km: CARTE_KMS.includes(Number(qs.get("km"))) ? Number(qs.get("km")) : CARTE_KM_DEFAULT, sel: carteSelection(FAC, "", "", { d: qs.getAll("d"), m }), F };
}
const lieuTient = (f, L) => (L.t === "region" ? f.region === L.v : L.t === "anc" ? (Object.prototype.hasOwnProperty.call(ANCIENNES_REGIONS, L.v) ? ANCIENNES_REGIONS[L.v] : []).includes(f.dep) : L.t === "dep" ? f.dep === L.v : L.t === "acad" ? f.academie === L.v : true);
// owner, 2026-12-25 (two numbers, one formation): its other campuses, [lat, lon, département, région, académie], count for the place and the
// distance as its own (Sciences Po Paris / Reims is found from Reims)
const autresLieux = (f) => (f.lieux && f.lieux.points) || [];
const carteInLieu = (f, L) => !L || lieuTient(f, L) || autresLieux(f).some((p) => lieuTient({ dep: p[2], region: p[3], academie: p[4] }, L));
// the points a place moves the map to: with a place, only the campuses that are in it (Codex, PR 327: « Marne » centred on Paris); without, every campus in France
const carteVise = (f, L) => [...(!L || lieuTient(f, L) ? [[f.lat, f.lon]] : []), ...autresLieux(f).filter((p) => (L ? lieuTient({ dep: p[2], region: p[3], academie: p[4] }, L) : p[2] && p[2] !== "99")).map((p) => [p[0], p[1]])];
// audit 14 (Rennes, 50 km, « infirmier » on a phone: 3 of the 5 listed): the square around the radius, so that every formation kept by the
// place filter is on the map's first view. 2 % wider: a formation on the edge is never lost to a rounding
function carteCercle(a) {
  const dLat = a.km * 1.02 / 111.2, dLon = dLat / Math.max(0.05, Math.cos(a.lat * Math.PI / 180));
  return [[a.lat - dLat, a.lon - dLon], [a.lat + dLat, a.lon + dLon]];
}
const carteKm = (o, f) => autresLieux(f).reduce((k, p) => Math.min(k, haversineKm(o.lat, o.lon, p[0], p[1])), haversineKm(o.lat, o.lon, f.lat, f.lon));
// an apprenticeship offer is not in the search engine's index (no SIES statistics): it is kept when its own name has every word
const kwWords = (q) => foldText(q).split(/[^a-z0-9]+/).filter((w) => w.length > 1);
// R3 (owner, 2026-11-12): the search's capacity, complementary phase and official-rate bands, the same limits (META.filtres)
const CARTE_R3 = ["capacite", "complementaire", "taux"];
// owner, 2026-11-16: the académie list of the two earlier search pages stays a filter of its own (the place field reads it too)
const CARTE_ACADS = [];                    // filled from the layer by the search page
// pre-registration v62 (27 December 2026): what a FORMATION's robustesse 2035 says, one of two clear messages or a silence explained
// (robustesse_message.py: `message`, `cause`). The five levels stay on the job pages only. Fixed words, never a colour nor a gauge
const ROB_MSG = {
  favorable: "Signaux plutôt favorables pour ses métiers",
  favorable_un: "Signaux plutôt favorables pour ce métier",         // a diploma made for one profession
  regarder: "Métiers à regarder de près",
  pas_net: "Pas de tendance nette : regardez métier par métier",
  pas_net_un: "Pas de tendance nette pour ce métier",            // the same answer for a diploma that leads to one job (robustesse_formation.compact)
  non_calcule: "Pas de tendance calculée pour cette formation",
};
const robMsg = (k) => (Object.prototype.hasOwnProperty.call(ROB_MSG, k) ? ROB_MSG[k] : "");
// the five levels of a JOB among the jobs, best first (robustesse.echelles), drawn as five cells from « exposé » (left) to « robuste »
// (right); the level's name is ALWAYS written beside it (the gauge alone never carries the meaning)
const ECH_KEYS = ["tres_robuste", "robuste", "moyenne", "plus_exposee", "tres_exposee"];
function echelleJauge(niv) {
  const ix = (Array.isArray(niv) ? niv : []).map((k) => ECH_KEYS.indexOf(k));
  if (!ix.length || ix.some((i) => i < 0)) return "";
  const a = Math.min(...ix), b = Math.max(...ix);
  const cells = [4, 3, 2, 1, 0].map((i) => `<i class="ech-c${i >= a && i <= b ? " on" : ""}"></i>`).join("");
  // the five cells never split across lines (a narrow tile wraps the two words around them, never the gauge: 2026-11-23)
  return `<span class="ech" aria-hidden="true"><span class="ech-end">exposé</span><span class="ech-cells">${cells}</span><span class="ech-end">robuste</span></span>`;
}
// owner, 2026-11-27: « Ce que regarde le jury ». The five fields of the fiche's evaluation grid (jury.CHAMPS, same order as the
// layer's `jury` weights), each with FIVE levels (owner, 2026-11-28; three before) whose cut points are MEASURED on the fiches' grids
// (META.jury, jury.cuts: never typed here). Published weights only: a filter, never a sort, a score or a chance
const JURY_KEYS = ["res", "eng", "mot", "se", "met"];
const JURY_LEVELS = [["n1", "Très peu", 1], ["n2", "Peu", 2], ["n3", "Moyennement", 3], ["n4", "Beaucoup", 4], ["n5", "Énormément", 5]];
const JURY_HELP = "Le poids que le jury de la formation donne à chaque critère, publié sur sa fiche Parcoursup (la fiche fait foi). Les niveaux comparent ce poids à celui des autres formations : ni une note, ni une chance.";
const juryMeta = () => ((typeof META !== "undefined" && META && META.jury && META.jury.champs) || []);
// the level of a published weight: lower limit included, upper limit excluded (twin of jury.level)
const juryLevel = (v, c) => (v === null || v === undefined || !Array.isArray(c) || c.length !== JURY_LEVELS.length - 1 ? null
  : JURY_LEVELS[c.filter((x) => v >= x).length][0]);
const juryGroups = () => juryMeta().filter((c) => JURY_KEYS.includes(c.key))
  .map((c) => [`jury_${c.key}`, `Jury : ${c.titre}`, JURY_LEVELS.map(([o, w]) => [o, `${w} : ${c.labels[o]}`])]);
const juryCuts = (g) => { const c = juryMeta().find((x) => `jury_${x.key}` === g); return c ? c.cuts : null; };
const carteGroups = () => [CARTE_GROUPS[0], ["acad", "Académie", CARTE_ACADS.map((a) => [a, acadLabel(a)])], ...CARTE_GROUPS.slice(1),
  ...CARTE_R3.map((g) => [g, FI_TITLE[g], fiOptions(g).map((o) => [o.key, o.label])]), ...juryGroups()];
// does a formation carry an option of a group (one pure function, re-derived by red team C3)
function carteHas(f, g, o) {
  if (g === "statut") return f.statut === o;
  if (g === "acad") return f.academie === o || autresLieux(f).some((p) => p[4] === o);
  if (g === "app") return o === "oui" ? !!f.apprentissage : !!f.initiale;   // a formation offering both has both labels
  if (g === "internat") return f.internat === o;
  if (g === "amenag") return o === "presentiel" ? (!f.distance || f.distance === "aucune") : o === "sport" ? !!f.amenag_sport : o === "art" ? !!f.amenag_art : f.distance === o;
  if (g === "select") return f.select_form === (o === "oui" ? "formation sélective" : "formation non sélective");   // unknown: neither
  if (g === "zones") return carteSorte(f) === o;
  if (g === "capacite") return filtreBand(f.capa_fin, fiOptions("capacite")) === o;
  if (g === "taux") return filtreBand(f.taux_acces_ens, fiOptions("taux")) === o;
  if (g.startsWith("jury_")) return Array.isArray(f.jury) && juryLevel(f.jury[JURY_KEYS.indexOf(g.slice(5))], juryCuts(g)) === o;   // no grid: no level
  if (g === "complementaire") return f.acc_pc !== null && f.acc_pc !== undefined && (o === "oui" ? f.acc_pc > 0 : f.acc_pc === 0);   // unknown: neither
  return false;
}
// every filter in one pure function; `skip` leaves one group out (the counts shown next to its options)
const CARTE_FGROUPS = ["statut", "acad", "app", "internat", "amenag", "select", "zones", ...CARTE_R3, ...JURY_KEYS.map((k) => `jury_${k}`)];
// owner, 2026-11-27: the formations a ticked jury level leaves out only because their fiche publishes no verified grid (said)
function carteNoGrid(rows, F, kw) {
  const jg = JURY_KEYS.map((k) => `jury_${k}`).filter((g) => (F[g] || []).length);
  if (!jg.length) return 0;
  const G = { ...F };
  jg.forEach((g) => { G[g] = []; });
  return carteFilter(rows, G, undefined, kw).filter((f) => !Array.isArray(f.jury)).length;
}
// sprint Vitesse (owner, 2026-11-16): an apprenticeship offer's folded name is computed once per name, not at every count
const carteFolded = new Map();
// owner, 2026-12-18 (VT6's filter on a phone): the three fields are compared one by one, never joined again at every count
function carteText(f) {
  const x = carteFolded.get(f.cod_aff_form);
  if (x && x[0] === f.etablissement && x[1] === f.formation && x[2] === f.ville) return x[3];
  const t = foldText(`${f.etablissement} ${f.formation} ${f.ville}${f.lieux ? ` ${f.lieux.avec || ""} ${f.lieux.villes.join(" ")}` : ""}`).replace(/[^a-z0-9]+/g, " ");   // punctuation as the engine folds it (« l'internet » -> « l internet »)
  carteFolded.set(f.cod_aff_form, [f.etablissement, f.formation, f.ville, t]);
  return t;
}
// audit PR 4 (2026-11-24): an apprenticeship offer listed apart is matched on its name: every word of the keyword (kw.terms, from
// the engine: the typed word, or for an acronym « MCO » its label « management commercial operationnel ») must be in it; a keyword
// that only named apprenticeship keeps every offer. An acronym's alternatives come padded (« sio » is a whole word, never inside
// « profession »); a free word matches anywhere, as before
const carteOfferMatch = (f, kw) => { if (!kw.terms.length) return kw.app; const n = carteText(f), m = kw.om || (kw.om = new Map()), x = m.get(n); if (x !== undefined) return x; const t = ` ${n} `, r = kw.terms.every((alts) => alts.some((a) => t.includes(a))); m.set(n, r); return r; };
// Codex (PR #111): the internat values the engine's « internat » option keeps (search.OPTIONS), applied by the page to every row
const KW_INTERNAT = ["mixte", "filles", "garcons", "oui"];
// what every group shares: the place, the keyword and the radius
const carteCommon = (f, F, kw) => carteInLieu(f, F.lieu)
  && (!kw || kw.codes.has(f.cod_aff_form) || (f.stats === false && carteOfferMatch(f, kw)))
  && (!kw || !kw.app || !!f.apprentissage)
  && (!kw || !kw.internat || KW_INTERNAT.includes(f.internat))
  && (!F.autour || (f.lat != null && carteKm(F.autour, f) <= F.autour.km));
// audit PR 4: the paid private formations the other criteria keep, hidden only because their box is unticked (none when the
// statut group is empty, which shows everything, or already has the box)
function carteHiddenPaid(rows, F, kw) {
  if (!(F.statut || []).length || F.statut.includes("prive")) return 0;
  return carteFilter(rows.filter((f) => f.statut === "prive"), { ...F, statut: [] }, undefined, kw).length;
}
// the filter groups (and the zone filter) that differ from their default, by their titles
function carteActive(F) {
  const out = carteGroups().filter(([gr]) => JSON.stringify(F[gr] || []) !== JSON.stringify(CARTE_DEFAULT[gr] || [])).map(([, title]) => title);
  return (F.zones || []).length ? ["Votre zone", ...out] : out;
}
const carteRestored = (F) => carteActive(F);
// PR 288: a new formation of the newest map is no search result of the server's (no SIES row), and is kept only when its name carries
// EVERY typed word (carteOfferMatch): it ranks as such, a place left out as the server leaves it out (api.word_groups). With a
// keyword it stands among the formations with figures (five « Economie et gestion » of Lyon 2 changed codes and came after
// « Droit »); without one, and for an apprenticeship offer, the formations with figures stay first.
function carteMotsTapes(kw) {
  const place = new Set((kw.interp || []).filter((i) => i.type === "lieu").flatMap((i) => foldText(i.value).split(/[^a-z0-9]+/)).filter(Boolean));
  return kw.terms.filter((alts) => !alts.some((a) => a.trim().split(" ").every((w) => place.has(w)))).length;
}
const carteApres = (f, kw) => f.stats === false && !(kw && f.nouvelle);
// 2026-12-23 (VT6's filter): with a keyword, a row with figures the engine did not answer goes before any group is read (same result, less work)
function carteFilter(rows, F, skip, kw) {
  const groups = CARTE_FGROUPS.filter((g) => g !== skip && (F[g] || []).length);
  return rows.filter((f) => (!kw || f.stats === false || kw.codes.has(f.cod_aff_form)) && groups.every((g) => F[g].some((o) => carteHas(f, g, o))) && carteCommon(f, F, kw));
}
// sprint Vitesse: every option's count in ONE pass, equal to carteFilter(rows, F, g, kw) counted option by option (red team VT9):
// a formation every ticked group keeps counts in every group; one that a single group leaves out counts in that group only
function carteFacets(rows, F, kw, opts) {
  const n = {}, active = CARTE_FGROUPS.filter((g) => (F[g] || []).length);
  Object.keys(opts).forEach((g) => { n[g] = new Map(opts[g].map((o) => [o, 0])); });
  for (const f of rows) {
    if (kw && f.stats !== false && !kw.codes.has(f.cod_aff_form)) continue;
    let miss = null, k = 0;
    for (const g of active) if (!F[g].some((o) => carteHas(f, g, o))) { miss = g; if (++k > 1) break; }
    if (k > 1 || !carteCommon(f, F, kw)) continue;
    for (const g in opts) {
      if (k === 1 && g !== miss) continue;
      const m = n[g];
      for (const o of opts[g]) if (carteHas(f, g, o)) m.set(o, m.get(o) + 1);
    }
  }
  return n;
}
// one formation: its zone's colour AND shape, its name and zone in the label (an SVG icon, so it scales with the page)
function carteMarker(f) {
  const z = carteZone(f), col = carteColor(z);
  const shape = z === "autre" ? zoneShape(z, 9, 9, 5.8, `fill="var(--surface)" stroke="${col}" stroke-width="2.5"`)     // a ring, never a disc (review)
    : zoneShape(z, 9, 9, z === "ambitieux" ? 7.2 : 6.8, `fill="${col}" stroke="var(--surface)" stroke-width="1.5"`);
  return `<svg viewBox="0 0 18 18" width="18" height="18" role="img" aria-label="${esc(f.etablissement)}${esc(carteMotZone(f))}${f.apprentissage && carteSorte(f) !== "apprentissage" ? ", aussi en apprentissage" : ""}">${shape}</svg>`;
}
// points closer than a cell on screen are drawn as one group: a ring split by zone, with its count
function carteClusters(pts, cell) {
  const grid = new Map();
  for (const p of pts) {
    const k = `${Math.floor(p.x / cell)}:${Math.floor(p.y / cell)}`;
    if (!grid.has(k)) grid.set(k, []);
    grid.get(k).push(p);
  }
  return [...grid.values()];
}
// the legend: the three zones by their shape (sécurités to confirm said beside them), then one ring for the four kinds without a zone
function carteLegende(counts) {
  const n = (k) => counts[k] || 0, item = (z, txt) => `<span><i class="lg-${z}" style="background:${carteColor(z)}"></i>${txt}</span>`;
  const c = n("confirmer");
  return CARTE_ZONES.filter((z) => z !== "ouvert" || n(z)).map((z) => item(z, `${esc(carteLabel(z))} (${CARTE_SHAPE[z]}) : ${fmt(n(z) + (z === "securite" ? c : 0))}${z === "securite" && c ? `, dont ${fmt(c)} à confirmer` : ""}`)).join("")
    + CARTE_SORTES_AUTRE.filter(n).map((k) => item("autre", `${esc(carteSorteLabel(k))} : ${fmt(n(k))}`)).join("");
}
function carteRing(group) {
  const n = group.length, r = 13 + Math.min(9, 3 * Math.log10(n)), size = 2 * r + 8, c = 2 * Math.PI * r, o = size / 2;
  const counts = {}; group.forEach((p) => { const z = carteZone(p.f); counts[z] = (counts[z] || 0) + 1; });
  let off = 0;
  const arcs = [...CARTE_ZONES, "autre"].filter((z) => counts[z]).map((z) => {
    const len = c * counts[z] / n;
    const a = `<circle cx="${o}" cy="${o}" r="${r}" fill="none" stroke="${carteColor(z)}" stroke-width="6" stroke-dasharray="${len} ${c - len}" stroke-dashoffset="${-off}" transform="rotate(-90 ${o} ${o})"/>`;
    off += len; return a;
  }).join("");
  const label = Object.entries(counts).map(([z, k]) => `${k} ${z === "autre" ? "autres" : ZONES[z].label.replace(/^Vœu /, "")}`).join(", ");
  return { size, html: `<svg viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" role="img" aria-label="${n} formations : ${esc(label)}. Zoomer"><circle cx="${o}" cy="${o}" r="${r}" fill="var(--surface)"/>${arcs}
    <text x="${o}" y="${o}" text-anchor="middle" dominant-baseline="central" font-size="12" font-weight="700" fill="var(--ink)">${n}</text></svg>` };
}
// the mention when the formation's own label does not already say it (CPGE "ECG", BTS options...)
const carteMentionTail = (f) => (f.mention && !String(f.formation || "").toLowerCase().includes(String(f.mention).toLowerCase()) ? ` · ${esc(f.mention)}` : "");
// an apprenticeship offer listed by the Parcoursup cartographie: no statistics are published, so no zone, no rate, no vœu here
const CARTE_APP_NOTE = "Aucune statistique d'admission n'est publiée pour les formations en apprentissage : ni zone, ni taux d'accès. Il faut aussi trouver un employeur ; la formation est gratuite pour l'apprenti.";
// the two routes a formation offers (owner, 2026-11-09): both labels when initial training and apprenticeship coexist
const voieBadges = (f) => (f.initiale && f.apprentissage ? '<span class="badge">formation initiale</span> <span class="badge">apprentissage</span>' : f.apprentissage ? '<span class="badge">en apprentissage</span>' : "");
const carteFiche = (f) => (f.fiche && /^https:\/\/dossierappel\.parcoursup\.fr\//.test(f.fiche) ? f.fiche : null);
// owner, 2026-11-21: the parcours a BUT apprenticeship offer opens, as the cartographie lists them (often only some of the
// IUT's parcours); each name quoted, since a parcours name may hold a comma
const appParcours = (o) => (o && Array.isArray(o.parcours) && o.parcours.length
  ? `parcours ${o.parcours.map((x) => `« ${esc(x)} »`).join(", ")}` : "");
// the apprenticeship offers attached to an initial formation (same establishment, same diploma): the CFA and its page
// the name on an offer's button: the diploma, the CFA, its parcours (one CFA has several offers, read one after the other by a screen reader);
// beyond two parcours, their number: the line just before the button names them all
const appNom = (o) => { const k = o.parcours || []; return [titreCourt(o.formation || ""), o.etablissement, ...(k.length > 2 ? [`${k.length} parcours`] : k)].filter(Boolean).join(", "); };
function appOffers(list) {
  if (!list || !list.length) return "";
  return `<div class="small"><strong>Aussi en apprentissage</strong> <span class="muted">(pas de statistiques d'admission publiées pour cette voie)</span><ul class="offer-list">${list.map((o) => { const url = carteFiche(o);
    return `<li>${esc(o.etablissement)}${o.ville ? ` · ${esc(o.ville)}` : ""}${appParcours(o) ? ` · ${appParcours(o)}` : ""}${url ? ` · <a href="${esc(url)}" target="_blank" rel="noopener noreferrer">fiche Parcoursup ↗</a>` : ""}${/^\d{1,9}$/.test(o.cod_aff_form || "") ? ` ${appVoeuButton(o.cod_aff_form, appNom(o))}` : ""}</li>`; }).join("")}</ul></div>`;
}
// R9 (owner, 2026-11-12): three figures per formation, always in the same place: the OFFICIAL access rate; the figure for the
// student's doublette (or bac techno / pro line), the one Mes vœux and the formation page show (voeux.figures, read per page of
// the list); where the student's average or mention stands among the formation's nouveau bachelier admits, a RANGE read here from
// the published counts (journey.stage2's `lec`), never an access rate or a chance: SIES publishes no access rate by mention.
// PR 2 of the audit (2026-11-23): « admis avec votre mention ou moins » has ONE meaning on every page (search card, Mes vœux,
// Où je me situe): the reading the zone uses with no average (the band's top, w = 1): the series' exact bounds when the formation
// publishes enough for them (journey.series_cdf_bounds), else the all-bacs share. Twin of the server's planb._view.
function mentionShareOf(L) {
  if (!L || !L.n) return null;
  const cdf = L.kt / L.n, sp = seriesPos(L.s, 1, cdf);
  return sp ? { lo: sp.bounds[0], hi: sp.bounds[1], serie: true } : { lo: cdf, hi: cdf, serie: false };
}
const mentionShareTxt = (lo, hi) => (hi - lo < 0.005 ? pc1(lo) : `${pc1(lo)} – ${pc1(hi)}`);
// who the share counts: the student's own bac when the bounds are read, else every bac
// audit 8 fifth pass (Inès: « 11,7 % » pooled 2022-2025 beside « Admis 2025 », none sans mention in 2024-2025): the share pools the
// formation's published campaigns (journey.stage2's hist: every campaign of its lineage, summed; the series bounds per campaign,
// then summed): said beside whose admits it counts, never read as the latest campaign alone
// audit 8 tenth pass (Yanis/Inès M2): « tous bacs » alone read as a silent switch: it says why (no figure for the student's bac alone)
const mentionWho = (serieRead, serie) => `${serieRead ? `${{ bg: "bacs généraux", bt: "bacs technos", bp: "bacs pros" }[serie || "bg"]} admis` : "tous bacs, pas de chiffre pour votre bac seul"}, campagnes réunies`;
function cartePosition(L, taux, band, g) {
  if (!L || !L.n) return null;
  if (g !== null && g !== undefined) {
    const x = lire(L, taux, band, g), p = x.position_serie || x.position;
    return p ? { lo: Math.min(p.normale, p.uniforme), hi: Math.max(p.normale, p.uniforme), moyenne: true, serie: !!x.position_serie, n: x.position_serie ? x.position_serie.n : L.n, bornes: x.position_serie ? x.position_serie.bornes || null : null } : null;
  }
  const m = mentionShareOf(L);
  return m && { ...m, moyenne: false };
}
const POS_FRAGILE_N = 30;
// audit 8 ninth pass (Léa F1): with an average, the value placed inside the bac's own published interval follows ALL the admits
// (journey.series_position: the all-bacs share, clamped into the interval). When that interval is wide (POS_WIDE or more), the
// narrow value is said to come from all the admits, and the bac's own interval is printed beside it: the shared list (read with
// the mention only) prints that very interval, so both views agree
const POS_WIDE = 0.15;
const posWide = (pos) => !!(pos && pos.moyenne && pos.serie && Array.isArray(pos.bornes) && pos.bornes.length === 2
  && pos.bornes.every(isNum) && pos.bornes[1] - pos.bornes[0] >= POS_WIDE);
// owner, 2026-12-18 (audit 8 eleventh pass, Léa M1): « 40 % – 41,1 % » read as a measurement inside a published 12,5-73 % bracket:
// when the bac's published bracket is wide, THAT bracket is the figure (« entre 12,5 % et 73 % »), the narrow estimate is said
// second; the shared list (mention only) prints the same published bracket, so both views agree
function posMainTxt(pos) {
  return posWide(pos) ? `entre ${pc1(pos.bornes[0])} et ${pc1(pos.bornes[1])}` : mentionShareTxt(pos.lo, pos.hi);
}
// owner, 2026-12-30: « calculé », never « publié »: with an average these bounds are read INSIDE the mention, over several campaigns
function posWhoTxt(pos, serie, compact) {
  if (!posWide(pos)) return mentionWho(pos.serie, serie);
  // a search card fits one phone screen (red team UC8): the short form
  if (compact) return `calculé ; avec votre moyenne : ${mentionShareTxt(pos.lo, pos.hi)}`;
  const nom = { bg: "bacs généraux", bt: "bacs technos", bp: "bacs pros" }[serie || "bg"];
  // Codex (PR 246): the figure is the all-bacs share CLAMPED into the bac's bounds, an estimate for the student's bac: never
  // labelled « tous bacs »; the wide published range for that bac is given beside it
  // audit 8 tenth pass (Léa M1): the published range beside it read as a second figure (« 40 % – 41,1 % … publié 12,5 % – 73 % »):
  // ONE figure here, the range itself in « Pourquoi cette zone ? » (zoneWhyHtml)
  return `${nom}, campagnes réunies, chiffres calculés ; avec votre moyenne, estimation ${mentionShareTxt(pos.lo, pos.hi)}`;
}
const posFragile = (pos) => (pos && isNum(pos.n) && pos.n < POS_FRAGILE_N ? ` <span class="muted small pos-fragile">· peu d'admis (${fmt(pos.n)}) : chiffre fragile</span>` : "");
function cartePosFigure(pos, compact, serie) {
  if (!pos) return '<span class="muted small">non publié</span>';
  // audit 4 (Léa, Dubois): « des admis » beside the share, on the card too: a share of the admits
  // audit 8 (second pass): the share names whose admits it counts, as without an average; a share read on fewer than
  // POS_FRAGILE_N admits is said fragile (owner, 2026-12-14), never hidden
  if (pos.moyenne) return `${posMainTxt(pos)} <span class="muted small">(${posWhoTxt(pos, serie, compact)})</span>${posFragile(pos)}${estimTag(compact ? "" : `${pos.serie ? `des ${mentionWho(true, serie)}` : "des admis nouveaux bacheliers, tous bacs,"} avaient une moyenne plus basse que la vôtre`, true)}`;
  return `${mentionShareTxt(pos.lo, pos.hi)} <span class="muted small">(${mentionWho(pos.serie, serie)})</span>`;
}
// ctx: { ok, prof, serie, chiffres: Map(code -> voeux.figures answer, or null while it loads), lec: {code: lec}, band, g, session }
// R10 (owner, 2026-11-13): the card reads like Parcoursup's, compact: statut, selectivity and zone first; the access rate of
// each bac route (the formation's report, else the site's estimation, said); the most represented line among the admits;
// the two figures for the profile; then the actions (vœu, comparateur, fiche).
const STATUT_LABEL = { public: "Public", contrat: "Privé sous contrat", prive: "Privé hors contrat (payant)", prive_app: "Privé, en apprentissage" };
// PR 2 of the audit (2026-11-23): ONE rendering of « taux d'accès de ce bac » (carte.bac_lines: the formation's own report, else
// the site's estimation starred, a masked table « non publié »), shared by the search card and the formation page
// PR T4 (owner, 2026-12-02): the ministry published no proposal to a route's candidates: its published counts and « rare », never an
// estimated « 0 % » (read as « fermée »: never said). One wording for the search card, « Selon votre bac », Mes vœux and « Où je me situe »
const ZERO_RARE = "rare pour ce bac";
// audit 8 lot L (owner, 2026-12-18): the published campaigns are counted beside « rare » (z = {campagnes, sans})
function zeroCampsTxt(z) {
  return !z || !isNum(z.campagnes) || z.campagnes < 2 ? ""
    : z.sans >= z.campagnes ? `, aucune non plus sur ${z.campagnes} campagnes publiées (0 sur ${z.campagnes})`
    : `, au moins une proposition lors de ${z.campagnes - z.sans} des ${z.campagnes} campagnes publiées`;
}
const zeroPublieTxt = (n, session, z) => `aucune proposition à ${n > 1 ? `ses ${fmt(n)} candidats` : "son candidat"} de ce bac${session ? ` en ${session}` : ""} (chiffres publiés)${zeroCampsTxt(z)} : ${ZERO_RARE}`;
function bacAccesHtml(x) {
  x = x || {};
  if (x.zero && isNum(x.n) && x.n > 0) return `<strong>aucune proposition</strong> <span class="muted small">(${fmt(x.n)} candidat${x.n > 1 ? "s" : ""}, chiffres publiés : rare)</span>`;
  if (isNum(x.propositions)) return `<strong>${ficheTxt(x)}</strong> <span class="muted small">(${fmt(x.n)} candidats, chiffres publiés : rare)</span>`;
  const v = x.masque ? '<span class="muted">non publié</span>' : x.taux === null || x.taux === undefined ? '<span class="muted">—</span>'
    : `${pct1(x.taux)}${x.source === "estimation" ? '<sup class="est" aria-hidden="true">*</sup>' : ""}${x.fragile ? ' <span class="muted small">(peu de candidats)</span>' : ""}`;
  const sr = x.source === "estimation" && !x.masque && x.taux !== null && x.taux !== undefined ? '<span class="sr-only"> (estimation)</span>' : "";
  return `<strong>${v}</strong>${sr}`;
}
function carteBacs(f) {
  // sprint Q3: a formation's rates per bac arrive with the cards' answer, just after the list (never shown as missing)
  if (f.bacs === undefined && f.stats !== false) return '<p class="cbacs-wait small muted">Taux d\'accès par bac : chargement…</p>';
  if (!f.bacs) return "";
  const cell = (b) => `<li class="cb cb-${b}"><span class="cb-k">${{ bg: "Bac général", bt: "Bac techno", bp: "Bac pro" }[b]}${(f.bacs[b] || {}).session ? ` ${esc(f.bacs[b].session)}` : ""}</span> ${bacAccesHtml(f.bacs[b])}</li>`;
  return `<ul class="cbacs" aria-label="Taux d'accès par bac">${["bg", "bt", "bp"].map(cell).join("")}</ul>`;
}
// lot 1, PR 11: a result card fits one phone screen: the rates per bac route and the most represented line among the admits
// are folded under one summary (the profile's own figures and the official rate stay in sight), never removed
const dire = (txt) => { const st = document.getElementById("sr-status"); if (st) st.textContent = txt; };
const resultatsTxt = (n) => `Résultats : ${fmt(n)} formation${n > 1 ? "s" : ""} correspondant à vos critères`;
// the keyboard goes where the page goes, without moving it a second time
function focusLa(el) { if (!el.hasAttribute("tabindex")) el.setAttribute("tabindex", "-1"); el.focus({ preventScroll: true }); }
function carteJump(n) {
  dire(resultatsTxt(n));
  const el = document.getElementById("carte-count");
  // audit 10, PR 9: after « Rechercher » the focus stayed in the field, half a screen above the results it had just scrolled to
  if (el) focusLa(el);
  // audit 7 round 6 (Sarah, 1366x768): on a laptop the twelve filters filled the first screen and no result showed: the page also
  // scrolls there when the count is below the screen's lower half (a wide screen that already shows it does not move)
  if (el && (narrow() || el.getBoundingClientRect().top > window.innerHeight * 0.5)) el.scrollIntoView({ block: "start" });
}
// owner, 2026-12-29: on a phone the map is under the list, 5 to 11 screens down: « Voir la carte » (under the count) brings it to the
// top of the screen, « Revenir à la liste » (above it) goes back to the results' heading; the focus follows, without any animation
function carteVers(carte) {
  const el = document.getElementById(carte ? "carte-osm" : "carte-h2");
  if (!el) return;
  const geste = gardeFocus.geste, place = () => (carte ? el.closest(".carte-mapcol") : el).scrollIntoView({ block: "start" });
  focusLa(el);
  place();
  // what is above still grows (the letters of the page, cards that arrive): placed again, until the student touches the page or leaves it
  if (!window.ResizeObserver) return;
  new ResizeObserver((_, o) => { if (document.activeElement === el && geste === gardeFocus.geste) place(); else o.disconnect(); }).observe($view);
}
// the list drawn again above the map (an answer that comes late, the map moved: ten cards become two) never carries away the map
// the student looks at: not every phone keeps it in place by itself. Read before the drawing; what it returns is called after it.
// Once for a drawing inside another one (the cards inside the list): each reading makes the phone lay the page out
function carteTient() {
  if (carteUI.tient) return () => {};
  carteUI.tient = true;
  const col = narrow() ? $view.querySelector(".carte-mapcol") : null, avant = col ? col.getBoundingClientRect().top : Infinity;
  return () => { carteUI.tient = false; const d = avant < window.innerHeight / 2 ? col.getBoundingClientRect().top - avant : 0; if (Math.abs(d) >= 1) window.scrollBy(0, d); };
}
// lot 1, PR 13 (Léa read « Mot compris : licence » as « only licence was understood »): every typed word the search used is
// said, the recognised ones (acronyms, places, corrections) first, then « Mots cherchés » for the plain words; with a keyword
// around a town, the order is said in words
function kwChips(kw, autour) {
  const seen = new Set(kw.interp.map((i) => foldText(i.value)));
  const plain = (kw.terms || []).filter((g) => g.length === 1 && !g[0].startsWith(" ")).map((g) => g[0]).filter((w) => ![...seen].some((v) => v.split(" ").includes(w)));
  const chips = [...kw.interp.map((i) => `<span class="badge">${esc(INTERP_LABEL[i.type] || i.type)} : ${esc(i.value)}</span>`),
    plain.length ? `<span class="badge">Mots cherchés : ${esc(plain.map((w) => String(kw.q || "").split(/\s+/).find((t) => foldText(t).replace(/[^a-z0-9]/g, "") === w) || w).join(", "))}</span>` : ""].join("");
  const ordre = autour ? '<span class="small muted">Les formations dont le nom contient le plus de vos mots d\'abord, puis les plus proches.</span>' : "";
  return chips || ordre ? `<div class="toolbar kw-chips"><span class="small muted">Recherche comprise :</span>${chips}${ordre}</div>` : "";
}
// owner, 2026-11-27: the weights the jury gives to the five fields, as the fiche publishes them (never a score)
function carteJury(f) {
  if (!Array.isArray(f.jury)) return "";
  const names = juryMeta().length ? Object.fromEntries(juryMeta().map((c) => [c.key, c.titre])) : {};
  const parts = JURY_KEYS.map((k, i) => `${esc(names[k] || k)} ${fmt(f.jury[i])} %`).filter((x, i) => names[JURY_KEYS[i]]);
  return parts.length ? `<p class="cjury small"><span class="muted">Ce que regarde le jury (fiche Parcoursup, la fiche fait foi) :</span> ${parts.join(" · ")}</p>` : "";
}
// Codex (PR #125): an apprenticeship offer listed apart is kept or left out by the jury filter too: its card shows the same
// published weights, folded alone (never the admission figures such an offer does not have)
const carteJuryMore = (f) => (carteJury(f) ? `<details class="cc-more"><summary class="small">Ce que regarde le jury</summary>${carteJury(f)}</details>` : "");
function carteMore(f, reo, pos) {
  const app = appOffers(f.offres_app), jury = carteJury(f);
  const inner = `${pos || ""}${reo ? "" : `${carteBacs(f)}${carteMajo(f)}`}${jury}${app}`;
  const what = [pos ? (/<strong>/.test(pos) ? "vos chiffres et leurs sources" : / places?\b/.test(pos) ? "places, académie" : "académie") : "", reo ? "" : "par bac, profil des admis", jury ? (reo ? "Ce que regarde le jury" : "jury") : "", app ? (reo && !jury ? "Aussi en apprentissage" : "aussi en apprentissage") : ""].filter(Boolean).join(" · ");
  return inner ? `<details class="cc-more"><summary class="small">Détail<span class="sr-only"> : ${what.charAt(0).toLowerCase()}${what.slice(1)}</span></summary>${inner}<p class="small"><a href="#/f/${esc(f.cod_aff_form)}">Voir la fiche complète<span class="sr-only"> : ${esc(f.etablissement || "")}</span> →</a></p></details>` : "";
}
function carteMajo(f) {
  const m = f.majo;
  if (!m) return "";
  return `<p class="cmajo small"><span class="muted">Le plus représenté chez les admis :</span> <strong>${esc(rpLabel(m.libelle))}</strong> <span class="muted">(${esc({ bg: "bac général", bt: "bac techno", bp: "bac pro" }[m.bac] || "")}${m.exaequo ? ", ex æquo" : ""})</span></p>`;
}
// sprint A4 (owner, 2026-12-06): ONE figure per search card, the profile's, big, with its source in words; the official rate
// small under it; the admits' position, the other bacs' rates and the most represented line in the card's fold (never removed).
// The figure is the one Mes vœux and L'essentiel read for the same profile (a published figure replaces an estimate, never
// beside it): bac général = the formation's own report line of the pair (« Autres » bucket included), else the similar
// formations' estimate, else the national group's, else the route's figure (carte.bac_lines); bac techno / pro = the student's
// line of the report (pickVoie), else the route's total of the report, else the site's estimation (carte.bac_lines);
// outside terminale = the estimated access outside terminale. Never a chance.
const WAIT_SRC = '<div class="estim">chargement…</div>';
const REO_VOIE_SCOLAIRE = '<div class="estim estim-bloc">voie scolaire, sans apprentissage : aucun chiffre n\'est publié pour l\'apprentissage, qui demande aussi un employeur</div>';
function carteProfil(f, ctx) {
  if (f.stats === false) return null;
  if (ctx.reo) {
    if (f.reo === undefined) return { k: "Propositions reçues hors terminale", v: '<span class="muted">…</span>', src: WAIT_SRC, wait: true };
    if (f.reo === false) return { k: "Propositions reçues hors terminale", v: "—", src: '<div class="estim">indisponible pour le moment : rechargez la page plus tard</div>' };
    if (f.reo && f.reo.ferme) return { k: "Hors terminale", v: "", src: reoFermeHtml(f.reo), ferme: reoFermeHtml(f.reo, true) };      // PR 17.4
    const r = reoParts(f.reo && { ...f.reo, taux_acces_ens: f.taux_acces_ens });        // the same wording as every other reo figure
    // audit 8 (Karim): a search that asks for apprenticeship read this figure as the apprenticeship route's: it is the school route's
    // ctx.app() is read at each draw (Codex, PR 224): the reconnaissance codes and the search filters can arrive or change after the page opens
    const codes = r.v !== "—" && typeof ctx.app === "function" ? ctx.app() : null;
    const app = !!(codes && codes.has(f.cod_aff_form));
    return { k: "Propositions reçues hors terminale", ...r, src: app ? `${r.src}${REO_VOIE_SCOLAIRE}` : r.src, kind: r.v === "—" ? undefined : "publie" };
  }
  if (!ctx.ok) return null;
  const bg = ctx.serie === "bg", k = bg ? "Vos deux spécialités" : "Votre bac";
  const ch = ctx.chiffres.get(f.cod_aff_form);
  if (ch === undefined || ch === null) return { k, v: '<span class="muted">…</span>', src: WAIT_SRC, wait: true };
  if (ch === false) return { k, v: "—", src: '<div class="estim">indisponible pour le moment : rechargez la page plus tard</div>' };
  const pub = (r, what) => ({ k, v: r.taux === 0 ? "aucune proposition" : pct1(r.taux), kind: "publie",
    src: `<div class="estim">publié · rapport du jury ${esc(r.session)}${what ? `, ${what}` : ""}${r.recoupe === false ? `, pas encore recoupé avec les chiffres de ${esc(r.session)}` : ""}${isNum(r.en_position) && isNum(r.confirmes) ? ` · ${fmt(r.en_position)}${what ? "" : ` candidat${Number(r.en_position) > 1 ? "s" : ""}`} classé${Number(r.en_position) > 1 ? "s" : ""} assez haut sur ${fmt(r.confirmes)}` : ""}</div>` });
  // audit 8 third pass (D1): the card prints the rate its zone is read on (zoneRatePick, journey.stage2's chain)
  if (f.bacs === undefined) return { k, v: '<span class="muted">…</span>', src: WAIT_SRC, wait: true };
  if (f.bacsKo) return { k, v: "—", src: '<div class="estim">indisponible pour le moment : rechargez la page plus tard</div>' };
  const b = f.bacs && f.bacs[ctx.serie];
  const bac = b && b.source === "rapport" && !b.masque && isNum(b.taux) ? { taux: b.taux, n: b.n, session: b.session } : null;
  const estimate = () => {                    // the row's own rate of a bac techno / pro: the route's estimated access
    const r = ch.route;
    if (!r || !isNum(r.acces)) return { k, v: "—", src: '<div class="estim">pas de chiffre publié pour votre bac</div>' };
    if ((r.acces === 0 || r.taux === 0) && isNum(r.candidats) && r.candidats > 0) return { k, v: "aucune proposition", src: `<div class="estim">${esc(zeroPublieTxt(r.candidats, null))}</div>` };
    return { k, v: pct1(r.acces), kind: "estimation", src: estimTag(`taux d'accès officiel de cette formation, ajusté à votre bac${(r.candidats || 0) < DBL_SEUIL ? ` · peu de candidats (${fmt(r.candidats || 0)})` : ""}`, true) };
  };
  if (bg) {
    const d = dblParts({ ...ch, rapport_bac: ch.rapport_bac || bac, taux_acces_ens: f.taux_acces_ens, taux_suivant: f.taux_suivant, an: ctx.session });
    // audit 7 round 9 (Léa): a figure that counts every bac général candidate (the fiche, the report's total) is named so;
    // the official rate (D1: no figure published for the profile) is named so too, and not printed twice
    return d ? { k: d.source === "officiel" ? d.tete || "Taux d'accès officiel" : ["fiche", "rapport_bac"].includes(d.source) ? "Votre bac général" : d.titre || k, ...d, ...(d.court ? { src: d.court } : {}), officiel: d.source === "officiel" } : { k, v: "—", src: '<div class="estim">pas de chiffre publié</div>' };
  }
  // owner, 2026-12-22: the next campaign's own line first, then its published rate of the bac (journey.rates_next), else the ministry's
  const V26 = ch.voies_suivant, p26 = V26 ? pickVoie(V26, ctx.serie, ctx.prof.voie || null) : null;
  if (p26 && p26.source === "voie" && ligneForte(p26)) return pub({ ...p26, session: V26.session }, `candidats « ${esc(rpRowLabel(p26, ctx.serie))} »`);
  const suiv = !!(b && b.session), pv = !suiv && ch.voies ? pickVoie(ch.voies, ctx.serie, ctx.prof.voie || null) : null;
  const pick = zoneRatePick(ctx.serie, pv && { ...pv, recoupe: ch.voies.recoupe }, ch.fiche, bac);
  if (pick === "ligne") return pub({ ...pv, session: ch.voies.session, recoupe: ch.voies.recoupe }, `candidats « ${esc(rpRowLabel(pv, ctx.serie))} »`);
  if (pick === "fiche") return { k, v: ficheTxt(ch.fiche), kind: "publie", src: `<div class="estim">${ficheSrc(ch.fiche, ctx.serie)}</div>` };
  if (pick === "rapport_bac") return { k, v: bac.taux === 0 ? "aucune proposition" : pct1(bac.taux), kind: "publie", src: `<div class="estim">publié · rapport du jury ${esc(bac.session || ctx.session)} · tous les candidats de votre bac${isNum(bac.n) ? ` (${fmt(bac.n)} confirmés)` : ""}</div>` };
  return estimate();
}
// the admits' position for the profile (the zone's reading): folded in the card since sprint A4
// audit 7 round 8 (Léa: « Vœu ambitieux » above « 57 % des admis avaient une moyenne plus basse que la vôtre » read as a
// contradiction): beside an ambitious zone, one sentence says the share is among the ADMITS and the zone reads the candidates
// Codex (PR #215): « ambitieux » comes from a low access rate OR a low share of admits at or below the level (ZONE_RULES): never name one cause
// owner, 2026-12-13 (option A): the note sits in the small bubble: short, still no single cause (the reason is in « Pourquoi cette zone ? »)
const POS_AMB = "parmi les admis, pas parmi les candidats";
const posAmb = (zone) => (zone === "ambitieux" ? `<div class="estim">${POS_AMB}</div>` : "");
// audit 8 (Léa): the left figure is a share of CANDIDATS classés assez haut, the right one a share of admits: both said
const CARTE_NOT_CHANCE = "Une part de candidats et une part d'admis, pas vos chances d'admission.";
// a share never leaves its « % » alone on the next line of a narrow bubble (« 65,2 % – 100 % »)
const nbspPct = (h) => String(h).replace(/(\d) %/g, "$1\u00a0%");
// sprint 9: a figure is never cut from its « % » or its « € »
const insec = (h) => String(h).replace(/(\d) (?=[%€])/g, "$1\u00a0");
function cartePosLine(f, ctx) {
  if (f.stats === false || ctx.reo || !ctx.ok) return "";
  const pos = cartePosition((ctx.lec || {})[f.cod_aff_form], f.taux_acces_ens, ctx.band, ctx.g);
  // the figure alone, estimated or published; whose admits and the ambitious zone's note are in « Détail » (carteDetail)
  const court = (t) => t.replace(/^entre (.+) et (.+)$/, "$1 à $2").replace(/^([\d,]+) % – ([\d,]+ %)$/, "$1 à $2");
  const v = pos ? court(pos.moyenne ? posMainTxt(pos) : mentionShareTxt(pos.lo, pos.hi)) : "—";
  // our count over several campaigns, never « publié »; a wide range is not the estimate: the average's own reading follows it, tagged
  const tous = pos && !pos.serie ? "tous bacs" : "", seule = pos && pos.moyenne && posMainTxt(pos) !== mentionShareTxt(pos.lo, pos.hi) ? `<div>avec votre moyenne : ${nbspPct(court(mentionShareTxt(pos.lo, pos.hi)))}</div>` : "";
  return `<div class="cpos"><span class="cf-k">${ctx.g !== null && ctx.g !== undefined ? "Admis sous votre moyenne" : "Admis avec votre mention ou moins"}${tous && pos.moyenne ? ", tous bacs" : ""}</span> <strong class="cpos-v">${nbspPct(v)}</strong><div class="cprof-src small">${!pos ? '<div class="estim">non publié</div>' : pos.moyenne ? `${seule}${estimTag(posFragile(pos) ? `peu d'admis (${fmt(pos.n)})` : "")}` : `<div class="estim">${tous ? `${tous}, ` : ""}campagnes réunies</div>`}</div></div>`;
}
// owner, 2026-12-22: the rate of the campaign the ministry has not published yet, by the ministry's own ratio over the counts of the
// formation's report (carte.suivants): a computed figure, always tagged and with its year
const SUIV_EXPLAIN = (y) => ` Le taux ${esc(y)} de tous les candidats est calculé sur les nombres de candidats et de propositions publiés par Parcoursup : le ministère n'a pas encore publié le sien.`;
// audit 12: a rate of the next campaign read on fewer than 20 candidates says so wherever it is printed (rapports.peu; twin: seo.suivant_peu)
// sprint 9: its badge is in a fold now
const suivAttente = (sv) => (rpNonRecoupe(sv) ? ` · chiffre ${esc(sv.session)} pas encore recoupé` : "");
const suivPeu = (sv) => (sv && isNum(sv.peu) ? ` · ${fmt(sv.peu)} candidat${sv.peu > 1 ? "s" : ""} seulement : chiffre fragile` : "");
function tauxTousLigne(taux, session, sv) {
  return sv && isNum(sv.taux) ? `<span class="muted">Tous candidats :</span> <strong>${pct(sv.taux)}</strong> <span class="muted">en ${esc(sv.session)}, ${pct(taux)} en ${esc(session)} (officiel)${suivPeu(sv)}</span>`
    : `<span class="muted">Taux d'accès officiel ${esc(session)} :</span> <strong>${pct(taux)}</strong>`;
}
// audit 10, PR 4 (24 December 2026: 26,7 % on the card, 67 % on the sheet handed to the teacher): the all-candidates rate reads the
// same in every list, on paper and in the comparator: the newest campaign first, tagged, the ministry's own under it, both dated
const TOUS_HEAD = "Taux d'accès, tous candidats";
function tauxTousCell(taux, session, sv) {
  if (sv && isNum(sv.taux)) return `${nbspPct(pct(sv.taux))}<div class="muted small tous-src">${esc(sv.session)}${suivPeu(sv)}</div>${isNum(taux) ? `<div class="muted small tous-src">${esc(session)} (officiel) : ${nbspPct(pct(taux))}</div>` : ""}`;
  return isNum(taux) ? `${nbspPct(pct(taux))}<div class="muted small tous-src">${esc(session)} (officiel)</div>` : "—";
}
const tousNote = (rows, tag = "p") => { const v = rows.find((x) => x.taux_suivant); return v ? `<${tag} class="muted small tous-note">${SUIV_EXPLAIN(v.taux_suivant.session)}</${tag}>` : ""; };
// owner, 2026-12-27 (decision 6: cards seen whole on an iPhone, a Pixel, a Redmi Note): the card keeps the figure, whether it is
// published or estimated and its year; the counts, the all-candidates rate, the academy and the places are one tap
// away. What would mislead if folded stays in sight: few candidates, the school route's note, the zone read on another figure
const CARTE_AN = /(?:rapport public|rapport du jury|fiche Parcoursup|campagne)[^<0-9]{0,40}(20\d\d)/;
// audit 14 review: « Votre bac : 100 % » was the rate of EVERY bac pro on 8 cards of 10: the label says whose figure it is
const carteQui = (P, ctx) => (P.kind === "publie" && !ctx.reo && ctx.serie !== "bg" && /tous les (?:lycéens|candidats) /.test(String(P.src || "")) ? `Tous les bacs ${ctx.serie === "bp" ? "pros" : "technos"}`
  : P.k === "Paires peu fréquentes, dont la vôtre" ? "Autres paires, dont la vôtre" : P.k);
function carteSrcCourt(P, ctx) {
  const src = String(P.src || ""), an = CARTE_AN.exec(src), peu = /chiffre fragile|peu de candidats/.test(src) ? " · peu de candidats" : "";
  const quand = an ? an[1] : ctx && ctx.reo && ctx.session ? String(ctx.session) : "";      // the adults' counts are the last campaign's: their source has no year
  // facts without which the figure misleads stay in sight: the zone read another year's rate; no proposal is rare, not closed
  const lu = /officiel (\d{4}) : ([^·<]*?), lu par votre zone/.exec(src), zero = /publié : 0 proposition pour ([^,<]*?) hors terminale/.exec(src);
  if (zero) return `<div class="estim">publié${/^\d{4}$/.test(quand) ? `, ${quand}` : ""} : 0 proposition pour ${zero[1]}, rare cette année-là, pas forcément fermé</div>${src.includes(REO_VOIE_SCOLAIRE) ? REO_VOIE_SCOLAIRE : ""}`;
  if (P.kind === "publie" && /^(?:aucune|une seule) proposition/.test(String(P.v).replace(/<[^>]*>/g, "").trim())) {     // the same words as for an adult
    return `<div class="estim">publié${an ? `, ${an[1]}` : ""} : rare, mais pas exclu</div>`;      // how many asked is in « Détail »
  }
  return `<div class="estim">${P.kind === "officiel" ? `tous candidats${lu ? ` · zone lue sur ${lu[1]} : ${lu[2]}` : ""}` : `publié${/^\d{4}$/.test(quand) ? `, ${quand}` : ""}`}${peu}</div>${src.includes(REO_VOIE_SCOLAIRE) ? REO_VOIE_SCOLAIRE : ""}`;
}
// a bac pro's note keeps its two facts in two lines instead of four (every word is in « Détail »); the other line is short already
const carteZvue = (h) => (/zaxis-spe/.test(h) ? '<div class="small zaxis zaxis-spe">Zone lue sur le taux de votre spécialité, pas sur la part d\'admis.</div>' : /Zone lue sur le taux/.test(h) ? h : "");
// audit 14: what the badge and its reliability mean was in a hover title only: never read on a phone, with the keyboard or by a screen reader
function carteSens(f, z, ctx) {
  if (!ctx.ok || !ZONES[z] || z === "autre") return "";
  const fi = fiabiliteOf({ ...f, zone: z }), large = isLargeShown(z, !!f.uncertain || !!f.small_cohort, f.large);     // as the badge (zoneBadgeOf)
  return `<p class="small"><strong>${esc(ZONES[z].label)}${large ? " large" : ""} :</strong> ${esc(zoneHelp(large ? "securite_large" : z))}</p>${fi ? `<p class="small">${esc(FIAB_HELP[fi])}</p>` : ""}`;
}
function carteDetail(f, ctx) {
  if (f.stats === false) return "";
  const z = carteZone(f), P = carteProfil(f, ctx), zx = carteZaxis(f, z, ctx);
  const pos = ctx.reo || !ctx.ok ? null : cartePosition((ctx.lec || {})[f.cod_aff_form], f.taux_acces_ens, ctx.band, ctx.g);
  return `${P ? `<div class="small"><strong>${esc(P.k)} :</strong> ${P.v}</div><div class="small">${P.kind === "estimation" ? `${ESTIM_SANS} : ` : ""}${P.src}</div>${P.officiel ? "" : `<div class="cof-petit small">${tauxTousLigne(f.taux_acces_ens, ctx.session, f.taux_suivant)}</div>`}` : ""}${pos ? `<div class="small"><strong>${ctx.g !== null && ctx.g !== undefined ? "Admis sous votre moyenne" : "Admis avec votre mention ou moins"} :</strong> ${cartePosFigure(pos, true, ctx.serie)}${posAmb(z)}</div>` : ""}${carteZvue(zx) === zx ? "" : zx}<p class="small">${[f.capa_fin != null ? `${ICONS.places}${fmt(f.capa_fin)} places` : "", f.academie ? `académie ${acadDe(f.academie)}` : ""].filter(Boolean).join(" · ")}${RECO && RECO.cat[f.cod_aff_form] === "national" ? ` · ${recoBadge(f.cod_aff_form)}` : ""}</p>`;
}
// audit 14: the profile's figure is only an estimate: the card leads with the formation's own rate, as the formation page does
// (estimLeadTile); the estimate keeps its line in « Détail » (carteDetail)
function carteTous(f, ctx, zone) {
  const sv = f.taux_suivant && isNum(f.taux_suivant.taux) ? f.taux_suivant : null;
  return { k: sv ? `Taux d'accès ${sv.session}` : `Taux d'accès officiel ${ctx.session}`, v: pct(sv ? sv.taux : f.taux_acces_ens), kind: "publie", tous: true,
    src: `<div class="estim">tous candidats${suivPeu(sv)} · ${zoneEstimee(f, zone) ? "zone estimée" : "pas votre bac"}</div>` };
}
// the card's figures: the profile's big, the official rate small (no profile: the official rate big, and the prompt)
function carteFigures(f, ctx) {
  if (f.stats === false) return "";
  const z = carteZone(f);
  const nonSel = f.select_form === "formation non sélective" && f.taux_acces_ens != null && f.taux_acces_ens < 100 ? " · non sélective, mais plus de candidats que de places" : "";
  const P = carteProfil(f, ctx);
  if (!P) {
    return `<div class="crates"><div class="cofficiel">${f.taux_suivant ? `<span class="cf-k">Taux d'accès ${esc(f.taux_suivant.session)}</span> <strong class="cf-big">${pct(f.taux_suivant.taux)}</strong> <span class="muted small">officiel ${esc(ctx.session)} : ${pct(f.taux_acces_ens)}${nonSel}${suivPeu(f.taux_suivant)}</span>`
      : `<span class="cf-k">Taux d'accès ${esc(ctx.session)}</span> <strong class="cf-big">${pct(f.taux_acces_ens)}</strong> <span class="muted small">officiel${nonSel}</span>`}</div></div>
    <p class="small muted"><a href="#/profil">Indiquez votre profil</a> : le taux de votre bac ou de vos deux spécialités, votre zone et votre moyenne parmi les admis.</p>`;
  }
  // owner, 2026-12-13 (option A, reverses sprint A4's fold of the position): two bubbles side by side, the profile's figure with its
  // source and the official rate in small type under it; the admits at or below the student's level (the zone's reading) beside it.
  // Two key figures, never a chance: the line under them says so
  const pos = ctx.reo ? "" : cartePosLine(f, ctx);
  const D = P.kind === "estimation" ? carteTous(f, ctx, z) : P;
  return `<div class="crates cprofil${pos ? " cduo" : ""}">
    <div class="cprof" data-cfig="${esc(f.cod_aff_form)}"><span class="cf-k">${esc(carteQui(D, ctx))}</span>${D.ferme ? "" : ` <strong class="cf-big">${D.v}</strong>`}<div class="cprof-src small">${D.ferme ? D.ferme : D.wait || !D.kind || D.tous ? D.src : carteSrcCourt(D, ctx)}</div></div>${pos}</div>${carteZvue(carteZaxis(f, z, ctx))}${pos ? `<p class="small muted cnc">${nonSel ? `${nonSel.replace(/^ · n/, "N")}. ` : ""}<span class="cnc-nc">${CARTE_NOT_CHANCE}</span></p>` : nonSel ? `<p class="small muted">${nonSel.replace(/^ · n/, "N")}.</p>` : ""}`;
}
// audit 14: forty « Ajouter à mes vœux » in a row told a screen reader nothing: `nom` says which formation, for the ear only (kept in
// data-nom, so that a button drawn again keeps it). The words change with the state, so no aria-pressed (« Retirer… », pressed)
function compareButton(cod, nom) {
  const inB = basket.get().includes(cod), full = !inB && basket.get().length >= 6;
  return `<button type="button" class="btn-sec" data-cmp="${esc(cod)}" ${full ? 'disabled title="6 formations au plus dans le comparateur"' : ""} ${nom ? ` data-nom="${esc(nom)}"` : ""}>${inB ? "Retirer du comparateur" : full ? "Comparateur plein" : "Comparer"}${nom ? `<span class="sr-only"> : ${esc(nom)}</span>` : ""}</button>`;
}
// global audit 2026-12-20 (V6-01, Yanis, bac pro MELEC): rule 3 (owner, 2026-12-18) reads a bac pro sécurité on the access rate of the
// student's own specialty alone, while the card and L'essentiel print the admits-under-your-average share beside it (« 17 % » read as
// the opposite of a sécurité). One line, never folded, says which figure the zone was read on and that the share does not decide it
// (the card names no figure: its « Votre bac » bubble is the rate, and the card row does not carry it; the fiche's target does)
function speAxisTxt(f, z, avg, withRate) {
  if (!f || z !== "securite" || !f.lec || !f.lec.spe) return "";
  const off = isNum(f.taux_acces_ens) && f.taux_acces_ens < ZONE_RULES.securite_access;
  const rate = withRate && isNum(tauxZone(f)) ? ` (${pct1(tauxZone(f))})` : "";
  return `Bac pro : la zone se lit sur le taux de votre spécialité${rate}, ${off ? "ni sur le taux officiel ni" : "pas"} sur ${avg ? "les admis sous votre moyenne" : "les admis avec votre mention ou moins"}.`;
}
// audit 7 round 2 (Léa): a « sécurité » beside an official rate under the sécurité threshold looks contradictory; the card says in
// one line which rate the zone was read on (journey's taux_zone: the pair's report line for a bac général, the bac's estimate
// otherwise). Only then: other cards stay as they were (phone page budget)
function carteZaxis(f, z, ctx) {
  const spe = ctx.ok ? speAxisTxt({ ...f, lec: (ctx.lec || {})[f.cod_aff_form] }, z, ctx.g !== null && ctx.g !== undefined) : "";
  if (spe) return `<div class="small zaxis zaxis-spe">${esc(spe)}</div>`;
  if (ctx.ok && f.zone_tous && f.taux_suivant) return `<div class="muted small zaxis">Zone lue sur le taux ${esc(f.taux_suivant.session)} de tous les candidats, passé sous ${fmt(ZONE_RULES.securite_access)} %, pas sur le chiffre de ${esc(ctx.session)}.</div>`;
  if (ctx.ok && z === "ouvert") return `<div class="muted small zaxis">Licence non sélective : presque tous les candidats de votre bac${ctx.serie === "bg" ? ", ou de vos spécialités," : ""} ont été classés assez haut. Cela ne dit rien de la réussite.</div>`;
  if (!ctx.ok || z !== "securite" || typeof f.taux_acces_ens !== "number" || !(f.taux_acces_ens < ZONE_RULES.securite_access)) return "";
  return `<div class="muted small zaxis">${ctx.serie === "bg" ? "Sécurité lue sur le taux de vos deux spécialités, sinon du bac général, pas sur ce taux officiel." : "Sécurité lue sur le taux de votre bac, publié sinon estimé, pas sur ce taux officiel."}</div>`;
}
function carteCard(f, ctx, pinned) {
  const z = carteZone(f), zc = ctx.ok && z !== "autre" ? ZONES[z].color : null;
  const url = f.stats === false ? carteFiche(f) : null;
  // a heading per card (a screen reader goes from one to the next), its link naming the programme too: « Institut Catholique de Lyon » 18 times in a list
  const quoi = titreCourt(String(f.formation || "").replace(/\s+/g, " ").trim()), nom = [quoi, f.etablissement].filter(Boolean).join(", ");
  const dit = `${esc(f.etablissement)}${quoi ? `<span class="sr-only">, ${esc(quoi)}</span>` : ""}`;
  const title = `<h3 class="rc-h">${f.stats === false && !f.nouvelle ? (url ? `<a class="rc-title" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${dit} ↗</a>` : `<span class="rc-title">${dit}</span>`)
    : `<a class="rc-title" href="#/f/${esc(f.cod_aff_form)}">${dit}</a>`}</h3>`;
  const sel = f.select_form === "formation sélective" ? '<span class="badge sel">Sélective</span>' : f.select_form === "formation non sélective" ? '<span class="badge" title="Non sélective : le dossier ne peut pas faire refuser un candidat. Quand il y a plus de candidats que de places, la formation les classe et les appelle dans l\'ordre.">Non sélective</span>' : "";
  return `<div class="result rc carte-rc${zc ? " rc-z" : ""}${pinned ? " carte-pinned" : ""}"${zc ? ` style="--zc:${zc}"` : ""} role="listitem" data-pick="${esc(f.cod_aff_form)}" data-rdip="${esc(f.diplome || "")}" data-groupe="${esc(f.groupe || "")}"${carteUI.sel === f.cod_aff_form ? ' aria-current="true"' : ""}>
    <div class="rc-badges">${f.stats === false ? (f.nouvelle ? arriveeBadge(f) : `<span class="badge">en apprentissage</span>${f.pas_encore ? ` <span class="badge warnb">pas encore sur la carte ${esc(ABS && ABS.session || "")}</span>` : ""}`) : `${ctx.ok && f.zone !== undefined && !(f.zone === null && typeof ctx.ready === "function" && !ctx.ready()) ? (z === "autre" ? carteZoneBadge(f.zone, CARTE_OTHER.label, f.uncertain, f.fiabilite) : zoneBadgeOf({ zone: z, uncertain: f.uncertain, large: f.large, small_cohort: f.small_cohort, hesite: f.hesite, pres_seuil: !!f.pres_seuil, hors_secteur: f.hors_secteur, plafond: f.plafond }, true)) : ""}${voieBadges(f)}${autresBadge(f)}${absBadge(f.cod_aff_form)}`}</div>
    <div class="rc-main">${title}
      <div class="rc-sub">${titreHtml(f.formation)}${f.diplome === "Licence Accès Santé (L.AS)" && !/\bL\.?AS\b/i.test(String(f.formation || "")) ? " (L.AS)" : ""}${carteMentionTail(f)}</div>${f.precision ? `<div class="small rc-prec">${esc(f.precision)}</div>` : ""}${f.stats === false && appParcours(f) ? `<div class="small">En apprentissage : ${appParcours(f)}</div>` : ""}
      <div class="rc-tags small"><span class="rc-ville">${esc(f.ville)}${f.stats === false && f.academie ? `, académie ${acadDe(f.academie)}` : ""}${lieuxTxt(f.lieux)}${f.dist != null ? `, à ${fmt(f.dist)} km${f.distDe ? ` de ${esc(f.distDe)}` : ""}` : ""}${f.stats === false && f.capa_fin != null ? ` · ${fmt(f.capa_fin)} places` : ""}</span><span class="badge statut st-${esc(f.statut || "")}">${esc(STATUT_LABEL[f.statut] || f.contrat_etab || "")}</span>${sel}${lasBadge(f.diplome === "Licence Accès Santé (L.AS)")}${f.stats === false ? (f.nouvelle ? fraisBadge(f.cod_aff_form) : "") : (RECO && RECO.cat[f.cod_aff_form] === "national" ? "" : recoBadge(f.cod_aff_form)) + tensionBadge(f.cod_aff_form) + fraisBadge(f.cod_aff_form)}${f.lat == null ? '<span class="badge">non localisée</span>' : ""}</div>
    </div>
    ${f.stats === false && f.nouvelle ? `${f.taux_suivant ? `<div class="crates"><div class="cofficiel"><span class="cf-k">Taux d'accès ${esc(f.taux_suivant.session)}</span> <strong class="cf-big">${pct(f.taux_suivant.taux)}</strong> <span class="muted small">tous candidats${suivPeu(f.taux_suivant)}</span></div></div>` : ""}<p class="small muted">${esc(arriveeTxt(f, lastYear()))}</p>${avantFold(f.cod_aff_form)}` : f.stats === false ? `<p class="small muted">${f.pas_encore ? `${esc(PAS_ENCORE_TXT(ABS && ABS.session || ""))} ` : ""}Pas de statistiques d'admission publiées pour l'apprentissage <button type="button" class="tip" aria-label="i : explication" aria-description="${esc(CARTE_APP_NOTE)}" data-tip="${esc(CARTE_APP_NOTE)}">i</button></p>${carteJuryMore(f)}` : `${carteFigures(f, ctx)}
    ${carteAppTool(f)}`}
    <div class="toolbar ctools">${f.stats === false && f.nouvelle ? `${voeuButton(f.cod_aff_form, false, nom)}<a href="#/f/${esc(f.cod_aff_form)}" aria-label="Fiche : ${esc(nom)}">Fiche →</a>` : f.stats === false ? appVoeuButton(f.cod_aff_form, nom) : `${voeuButton(f.cod_aff_form, false, nom)}${compareButton(f.cod_aff_form, nom)}${carteMore(f, ctx.reo, carteDetail(f, ctx) + carteSens(f, z, ctx))}`}${pinned ? '<button type="button" class="btn-sec" data-unpin>Fermer</button>' : ""}</div>
  </div>`;
}
// audit 7 round 8 (Yanis typed « apprentissage » and left with four vœux in lycées: the CFA's button was folded in « Voir le
// détail »): when the search asks for apprenticeship (the keyword's option or the filter « en apprentissage »), the attached
// offer's own button comes out of the fold, beside the card's main one (the fold keeps every offer)
const carteWantsApp = () => !!(carteUI.kw && carteUI.kw.app) || (((store.get("carteFiltres2", {}) || {}).app) || []).includes("oui");
function carteAppTool(f) {
  const o = (Array.isArray(f.offres_app) ? f.offres_app : []).filter((x) => /^\d{1,9}$/.test(x.cod_aff_form || ""));
  if (!o.length || !carteWantsApp()) return "";
  return `<div class="capp-tool small"><span class="muted">En apprentissage${o.length > 1 ? ` (${fmt(o.length)} offres, voir le détail)` : ` : ${esc(o[0].etablissement || "")}`}</span> ${appVoeuButton(o[0].cod_aff_form, appNom(o[0]))}</div>`;
}
// audit PR 8: an element of the search page is written again only when its content changes (each rewrite of an unchanged
// line made a new « largest paint » seconds later, and the browser laid it out again for nothing)
function setHtml(el, html) {
  if (!el || el.__html === html) return;
  el.__html = html;
  el.innerHTML = html;
}
// a late answer (figures, zones) draws the cards again: a « Détail » the student has just opened stays open
function gardeOuverts(box, dessine) {
  const code = (d) => (d.closest("[data-pick]") || { dataset: {} }).dataset.pick, ouverts = new Set([...box.querySelectorAll(".cc-more[open]")].map(code));
  dessine();
  if (ouverts.size) box.querySelectorAll(".cc-more").forEach((d) => { if (ouverts.has(code(d))) d.open = true; });
}
function carteList(rows, ctx, empty) {
  const PAGE = cartePage(), start = carteUI.page * PAGE, part = rows.slice(start, start + PAGE);
  return `<div class="carte-list" role="list">${part.map((f) => carteCard(f, ctx, false)).join("") || `<p class="muted small">${esc(empty || "Aucune formation ne correspond à ces filtres dans cette partie de la carte.")}</p>`}</div>
    <div class="toolbar">${carteUI.page ? `<button type="button" data-cpage="-1">← Précédentes</button>` : ""}${rows.length > start + PAGE ? `<button type="button" data-cpage="1">Suivantes (${fmt(start + PAGE + 1)}–${fmt(Math.min(rows.length, start + 2 * PAGE))}) →</button>` : ""}</div>`;
}
// R9/R10: several types of diploma and mention groups at once. sel = { d: [diploma, ...], m: { diploma: [group, ...] } };
// an EMPTY list keeps everything (owner, 2026-11-13: unticking every diploma shows every formation, as on Parcoursup).
// Only known labels are kept: a stored value is never trusted.
function carteSelection(FAC, dArg, mArg, stored) {
  const known = (d) => FAC.diplomes.find((x) => x.label === d);
  if (dArg && known(dArg)) {
    const g = known(dArg).mentions.find((x) => x.label === mArg || (x.variantes || []).includes(mArg));
    return { d: [dArg], m: { [dArg]: g ? [g.label] : [] } };
  }
  const d = [...new Set((stored && Array.isArray(stored.d) ? stored.d : []).filter((x) => typeof x === "string" && known(x)))];
  const m = {};
  for (const x of d) { const ok = known(x).mentions.map((g) => g.label); m[x] = [...new Set((((stored && stored.m) || {})[x] || []).filter((g) => ok.includes(g)))]; }
  return { d, m };
}
// the stored profile's académie, only when the layer knows it (a stored profile is never trusted), else "" (nothing sent)
function carteNear(acads) {
  const p = store.get("profile", null), a = p && typeof p === "object" && typeof p.academie === "string" ? p.academie : "";
  return a && acads.includes(a) ? a : "";
}
const carteSortName = (f) => String(f.etablissement || "").replace(/^[^\p{L}\p{N}]+/u, "");
// sprint Vitesse: one collator for every French sort of the search page (the same order as localeCompare(…, "fr"))
const FR_COLL = new Intl.Collator("fr");
// the rank of every name in that order, computed once per layer: equal names (for the collator) share their rank, so sorting
// by rank gives exactly the collator's order (red team VT9)
function carteNameRank(C) {
  if (!C.nameRank) {
    const names = [...new Set(C.rows.map(carteSortName))].sort(FR_COLL.compare), r = new Map();
    let k = -1;
    names.forEach((n, i) => { if (i === 0 || FR_COLL.compare(names[i - 1], n) !== 0) k++; r.set(n, k); });
    C.nameRank = r;
  }
  return C.nameRank;
}
const foldText = (x) => String(x || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const carteHash = (sel) => (sel.d.length === 1 && (sel.m[sel.d[0]] || []).length <= 1
  ? `#/carte/${encodeURIComponent(sel.d[0])}${(sel.m[sel.d[0]] || []).length ? `/${encodeURIComponent(sel.m[sel.d[0]][0])}` : ""}` : "#/carte");
// owner, 2026-11-21: a double licence is listed under each of its two disciplines (carte.groupes_of: groupe + groupe2)
const carteGroupes = (f) => (f.groupe2 ? [f.groupe, f.groupe2] : [f.groupe]);
const carteKeep = (f, sel) => !sel.d.length || (sel.d.includes(f.diplome) && (!(sel.m[f.diplome] || []).length || carteGroupes(f).some((g) => sel.m[f.diplome].includes(g))));
