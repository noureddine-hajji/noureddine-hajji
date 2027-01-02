// ---- point 4 of the UI brief: the profile and the zones of "Mes vœux", at the top of every page ----
// The stored profile is never trusted: the same cleaning as "Mes vœux". vxQuery is the ONE query both send, so the bar and
// the page always count the same zones (red team P2). Counts only, never a chance.
// Sprint R5 (owner, 2026-11-12): six bands (rattrapage 8-10 and TB félicitations added) and an optional average ("moyenne
// visée", 8 to 20) that places the student INSIDE the band: twin of journey.BANDS / band_of. "Sans mention" spans 8-12 (the
// rattrapage is published with it), centred on 11. An average always sets its band (the average wins over a stale mention).
const MENTION_CODES = ["rattrapage", "sansmention", "ab", "b", "tb", "tbf"];
const BANDS = { sansmention: [8, 12, 11], ab: [12, 14, 13], b: [14, 16, 15], tb: [16, 18, 17], tbf: [18, 20, 19] };
const BAND_SIGMA = 1;
function validMoyenne(v) {
  if (v === null || v === undefined || v === "") return null;
  const x = typeof v === "number" ? v : Number(String(v).trim().replace(",", "."));
  return Number.isFinite(x) && x >= 8 && x <= 20 ? Math.round(x * 10) / 10 : null;
}
function bandOf(g) {                                                    // the profile's band of an average (rattrapage below 10)
  if (g < 10) return "rattrapage";
  if (g < 12) return "sansmention";
  return ["ab", "b", "tb"].find((m) => g >= BANDS[m][0] && g < BANDS[m][1]) || "tbf";
}
// R6 (owner, 2026-11-12): the average never leaves the browser. A query carries the BAND only ("rattrapage" is read in the
// "sans mention" band, which SIES publishes with it); the page reads the zones inside the band itself (`relire`, below), from
// the counts every answer carries. The answers stay the same for every student of a band, so they stay shared-cached.
function bandParam(p) { return p.mention === "rattrapage" ? "sansmention" : p.mention; }
function mentionParams(qs, p) {
  qs.set("mention", bandParam(p));
  return qs;
}
// the average the page reads with: the profile's own, else the top of 8-10 for a rattrapage (journey.RATTRAPAGE_TOP), else none
function localAverage(p) {
  return p.moyenne !== null && p.moyenne !== undefined ? p.moyenne : p.mention === "rattrapage" ? 10 : null;
}
const moyenneText = (m) => `${fmt(m, 1)}/20`;
// R5 (review): the band and the average in words, from the VALIDATED profile (a stale stored mention never shows)
function mentionWords(p) {
  const v = vxProfile(p);
  // audit 7 (Yanis): « sans mention », never « mention sans mention » (written in place: red teams evaluate this function alone)
  const m = v.mention === "rattrapage" ? "bac au rattrapage" : v.mention === "sansmention" ? "sans mention" : `mention ${MENTION_SHORT[v.mention]}`;
  return v.moyenne !== null ? `${m}, moyenne visée ${moyenneText(v.moyenne)}` : m;
}
function vxProfile(p) {
  const serie = ["bg", "bt", "bp"].includes(p.serie) ? p.serie : "bg";
  const moyenne = validMoyenne(p.moyenne);
  const mention = moyenne !== null ? bandOf(moyenne) : MENTION_CODES.includes(p.mention) ? p.mention : "ab";
  const jv = typeof JV !== "undefined" ? JV : null;                       // the vocabulary, when "Mon parcours" loaded it
  const codes = jv && jv.voies && jv.voies[serie] ? jv.voies[serie].map((x) => x.code) : null;
  const keep = serie !== "bg" && typeof p.voie === "string" && (!codes || p.voie === "autre" || codes.includes(p.voie));
  return { ...p, serie, mention, moyenne, voie: keep ? p.voie : null, voie_label: keep ? p.voie_label : null,
    statut: p.statut === "reorientation" ? "reorientation" : "terminale" };
}
// sprint 21: "Je ne suis plus en terminale" (reorientation, return to studies). No zone exists for this group: SIES publishes
// no mention and no series for it, so the pages show the estimated access outside terminale instead, never a zone or a Plan B.
const REO_LABEL = "Je ne suis plus en terminale";
const isReo = (p) => !!p && typeof p === "object" && p.statut === "reorientation";
// the stored profile of a student in terminale, or null: every page that reads the bac, the specialties or the mention goes
// through it, so a student who is not in terminale never gets a zone, a doublette or a series read from stale fields (review)
function bacProfile() {
  const p = store.get("profile", null);
  return p && typeof p === "object" && !Array.isArray(p) && !isReo(p) ? p : null;
}
// audit 8 lot B (owner, 2026-12-14): the zone of a bac techno / pro reads the student's own series / specialty row of the report
// (journey.voie_rates); every request that reads zones sends the route key the profile keeps (vxProfile: a known one, never « autre »)
const voieParam = (p) => { const v = p && p.serie !== "bg" ? vxProfile(p).voie : null; return typeof v === "string" && v && v !== "autre" ? `&voie=${encodeURIComponent(v.slice(0, 120))}` : ""; };
function vxQuery(ids, prof) {
  const qs = mentionParams(new URLSearchParams({ ids: ids.join(","), serie: prof.serie }), prof);
  if (prof.serie === "bg") { if (prof.spe1) qs.set("spe1", prof.spe1); if (prof.spe2) qs.set("spe2", prof.spe2); }   // never a made-up pair (audit 8, fourth pass)
  if (prof.academie) qs.set("academie", prof.academie);
  if (prof.serie !== "bg" && typeof prof.voie === "string" && prof.voie) qs.set("voie", prof.voie.slice(0, 120));   // sprint 20
  return qs;
}
// ---- R6: the zone read in the browser, twin of journey.stage2 for an average (journey.zone_reading, series_position, wilson,
// classify_zone; the uniform reading that makes a zone uncertain), of planb.plan_b, of voeux.read_list and voeux.completer.
// The server's own reading with `moyenne` stays the reference the red team compares every twin with (redteam_lecture.py).
const ZONE_RULES = { hors_profil_cdf: 0.02, ambitieux_access: 30.0, ambitieux_cdf: 0.15, securite_access: 70.0, securite_cdf: 0.50, solide_access: 80.0, solide_route: 90.0, pres_seuil: 5.0, tenue_min: 70.0, mesure_access: 90.0, large_access: 85.0, large_cdf_lo: 0.60, ouvert_access: 90.0 };
const MIN_BOUNDS_N = 10;                                                // journey.MIN_BG_FOR_BOUNDS
const ZONE_RANK = { hors_profil: 0, ambitieux: 1, cible: 2, ouvert: 3, securite: 4 };
const SAME_ZONE_ACCESS_GAIN = 15.0, MAX_PER_ETABLISSEMENT = 2, POS_EPS = 1e-9;          // planb.py (POS_EPS: equal positions up to float noise)
const VX_SITUATED = ["securite", "ouvert", "cible", "ambitieux", "hors_profil"];
function wilsonCI(k, n) {
  const z = 1.959964;
  if (!n) return [null, null];
  const p = k / n, den = 1 + z * z / n;
  const centre = (p + z * z / (2 * n)) / den, half = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den;
  return [k === 0 ? 0 : Math.max(0, centre - half), k === n ? 1 : Math.min(1, centre + half)];
}
// spe (owner, 2026-12-18, rule 3; journey._zone): a bac pro zone read on the student's own specialty row needs the access only
function zoneOf(taux, cdf, spe) {
  const z = ZONE_RULES;
  if (spe && taux >= z.securite_access) return "securite";        // before every mention cutoff (Codex, PR 256)
  if (cdf < z.hors_profil_cdf) return "hors_profil";
  if (taux < z.ambitieux_access || cdf < z.ambitieux_cdf) return "ambitieux";
  if (taux >= z.securite_access && cdf >= z.securite_cdf) return "securite";
  return "cible";
}
const isNum = (v) => v !== null && v !== undefined;
function classifyZone(taux, cdf, lo, hi, spe) {
  if (spe && isNum(taux) && taux >= ZONE_RULES.securite_access) return { zone: "securite", uncertain: false };   // rule 3: no mention data needed
  if (!isNum(cdf) || !isNum(taux)) return { zone: "indetermine", uncertain: true };
  const zone = zoneOf(taux, cdf, spe);
  const probes = [lo, hi].filter(isNum);
  if (isNum(lo) && isNum(hi)) for (const c of [ZONE_RULES.hors_profil_cdf, ZONE_RULES.ambitieux_cdf, ZONE_RULES.securite_cdf]) if (lo <= c && c <= hi) probes.push(c);
  return { zone, uncertain: probes.some((v) => zoneOf(taux, v, spe) !== zone) };
}
// journey.is_large (owner, 2026-11-19): « sécurité large », a nuance of a SURE sécurité, read on the LOWER bound of the share
function isLarge(zone, uncertain, taux, ciLo) {
  return zone === "securite" && !uncertain && isNum(taux) && isNum(ciLo) && taux >= ZONE_RULES.large_access && ciLo >= ZONE_RULES.large_cdf_lo;
}
// series_position: each campaign's bounds of the band, mixed with the band below by w (a campaign without the band below is
// left out when it mixes), summed in the same order
function seriesPos(s, w, cdfAll) {
  let klo = 0, khi = 0, g = 0, used = 0;
  for (const [b0, b1, p0, p1, gc] of s || []) {
    let lo = b0, hi = b1;
    if (w < 1) {
      if (p0 === null || p0 === undefined) continue;
      lo = (1 - w) * p0 + w * b0; hi = (1 - w) * p1 + w * b1;
    }
    klo += lo; khi += hi; g += gc; used += 1;
  }
  if (g < MIN_BOUNDS_N) return null;
  const lo = klo / g, hi = khi / g, proj = cdfAll === null ? null : Math.min(Math.max(cdfAll, lo), hi);
  return { bounds: [lo, hi], ci: [wilsonCI(klo, g)[0], wilsonCI(khi, g)[1]], width: hi - lo, n: g, campaigns: used,
    cdf_used: proj !== null ? proj : (lo + hi) / 2, projected: cdfAll !== null && !(lo <= cdfAll && cdfAll <= hi) };
}
// the reading of one formation for an average g in band `band` (w: normal curve, wu: uniform spread); bg: a bac général reading
// (the « sécurité large » nuance is read for the bac général only, as journey.stage2 does)
// the share a zone is read from, for a within-band fraction w (w = 1: the band's top, the reading without an average)
function lecAt(L, ww) {
  const k = L.kt - (1 - ww) * L.kb, cdf = L.n ? k / L.n : null, [lo, hi] = wilsonCI(k, L.n), sp = seriesPos(L.s, ww, cdf);
  return { k, cdf, lo, hi, sp, cz: sp ? sp.cdf_used : cdf, ciz: sp ? sp.ci : [lo, hi] };
}
function lire(L, taux, band, g, bg) {
  const w = withinBand(g, band), wu = withinBand(g, band, "uniforme");
  const at = (ww) => lecAt(L, ww);
  const r = at(w);
  let { zone, uncertain } = L.ferme ? { zone: "non_ouvert", uncertain: false } : classifyZone(taux, r.cz, r.ciz[0], r.ciz[1], L.spe);
  let loU = r.ciz[0];
  if (wu !== w && zone !== "non_ouvert" && zone !== "indetermine" && !uncertain) {
    const u = at(wu);
    uncertain = classifyZone(taux, u.cz, u.ciz[0], u.ciz[1], L.spe).zone !== zone;      // R5: the within-band hypothesis decides
    loU = u.ciz[0];
  }
  const hesite0 = uncertain;   // journey.stage2: the reading itself hesitates (« fiabilité faible »)
  if ((L.une || L.route || L.sect) && zone === "securite") uncertain = true;   // journey: two campaigns, and the student's own series row           // journey: two campaigns (a bac général one: only when the fiche publishes the previous rate under the threshold)
  if (zone === "securite" && taux < ZONE_RULES.solide_access) uncertain = true;   // journey, owner 2026-12-24: too near the threshold
  if (zone === "securite" && L.bas) uncertain = true;   // journey, owner 2026-12-28 (tenue.py): under 70 comparable rates in 100 held a year later
  if (zone === "securite" && L.muet) uncertain = true;   // journey, owner 2026-12-30 (tenue.muette): 80 to 90 %, and no measure for this case
  if (L.fragile && zone !== "non_ouvert") { zone = "indetermine"; uncertain = true; }
  // owner, 2026-12-26 (journey.tres_ouvert): a non-selective licence of the student's secteur that called 90 % of their bac or more
  if (L.ouv && L.chez && ["cible", "ambitieux", "hors_profil"].includes(zone)) { zone = "ouvert"; uncertain = false; }
  const large = !!bg && isLarge(zone, uncertain, taux, r.ciz[0]) && isLarge(zone, uncertain, taux, loU);   // both hypotheses, like « incertain »
  const n = L.n;
  // audit 8 (second pass): with an average, the share printed beside the zone is the one the zone reads: the student's own bac
  // (series bounds) when they are published, each within-band hypothesis read the same way; else every bac
  const su = r.sp ? at(wu).sp : null;
  return { ...r, w, wu, zone, uncertain, large, hesite: hesite0 && FIAB_ZONES.includes(zone), pres_seuil: presSeuilDe(zone, taux, r.cz, L.spe),
    position: !n ? null : { normale: r.k / n, uniforme: (L.kt - (1 - wu) * L.kb) / n, bornes: [(L.kt - L.kb) / n, L.kt / n] },
    // audit 8 ninth pass (Léa F1): the bac's own published interval travels with the value placed in it (journey._position_serie)
    position_serie: r.sp && su ? { normale: r.sp.cdf_used, uniforme: su.cdf_used, n: r.sp.n, bornes: r.sp.bounds || null } : null };
}
// owner, 2026-11-19: the rate the zone is read on: the student's pair rate when the formation's own report publishes it (the
// server's taux_zone), else the official one (journey.stage2, planb._tz)
const tauxZone = (f) => (isNum(f.taux_zone) ? f.taux_zone : f.taux_acces_ens);
// audit 8 third pass (Inès, Yanis): « Où je me situe » prints the rate its zone is read on, with its source, never a second rate
function situeTaux(f, serie) {
  const s = f.taux_zone_source, t = tauxZone(f);
  if (f.zero_publie && !zonePublie(s)) return `aucune proposition<div class="muted small">${esc(zeroPublieTxt(f.zero_publie.candidats, f.zero_publie.session, f.zero_publie))}</div>`;
  if (!isNum(t)) return "—";
  const src = s ? (s.source === "fiche" ? "publié · fiche Parcoursup" : s.source === "tous" ? `tous les candidats, ${esc(s.session)}` : "publié · rapport public")
    : serie === "bg" ? "officiel, tous candidats" : null;
  return `${s && isNum(s.propositions) ? ficheTxt(s) : pct1(t)}${src ? `<div class="muted small">${src}</div>` : `<div class="muted small" title="Estimation. Taux de proposition des candidats de votre série : ${f.serie_proposal_rate != null ? `${fmt(f.serie_proposal_rate)} %` : "—"} ; taux d'accès officiel (tous candidats) : ${fmt(f.taux_acces_all)} %">${estimTag(`officiel tous candidats ${fmt(f.taux_acces_all)} %, ajusté à votre bac`, false, true)}</div>`}`;
}
// a stage-2 row (Mon parcours, the map), read for the average
function relire(f, band, g) {
  if (!f || !f.lec || g === null) return f;
  const r = lire(f.lec, tauxZone(f), band, g, f.serie === "bg");
  return { ...f, zone: r.zone, uncertain: r.uncertain, large: r.large, hesite: r.hesite, pres_seuil: r.pres_seuil, fiabilite: fiabiliteOf({ ...f, ...r }), cdf: r.cdf, cdf_ci: [r.lo, r.hi], spos: r.sp, position: r.position,
    trend: Array.isArray(f.trend) ? f.trend.map((t) => (isNum(t.kt) ? { ...t, cdf: t.n ? (t.kt - (1 - r.w) * t.kb) / t.n : null } : t)) : f.trend,
    // calibration.attach(continuous): the share's ranges and the zone's stability were measured on the band's reading
    repere: f.repere ? { ...f.repere, cdf_hat: null, cdf_lo: null, cdf_hi: null, zone_confirmed: null, zone_n: null, cdf_etat: null, continu: true } : f.repere };
}
// a Plan B / Mes vœux view (planb._view): the position is the series reading when it exists, else the all-series share
function relireVue(v, band, g) {
  if (!v || !v.lec || g === null) return v;
  const r = lire(v.lec, tauxZone(v), band, g, v.serie === "bg");
  return { ...v, zone: r.zone, uncertain: r.uncertain, large: r.large, hesite: r.hesite, pres_seuil: r.pres_seuil, fiabilite: fiabiliteOf({ ...v, ...r }), position: r.sp ? r.sp.cdf_used : r.cdf, bounds: r.sp ? r.sp.bounds : null,
    _pm: r.position_serie ? { ...r.position_serie, serie: true } : r.position && { ...r.position, n: v.lec.n } };
}
// the profile's reading: the band sent, the average kept (null = no average: the answer is used as it came)
function lectureOf(p) { const v = vxProfile(p); return { band: bandParam(v), g: localAverage(v), given: v.moyenne }; }
function stage2Local(d, p) {
  const { band, g, given } = lectureOf(p);
  if (!d || g === null) return d;
  return { ...d, moyenne: given, formations: (d.formations || []).map((f) => relire(f, band, g)) };
}
// voeux.read_list: fixed rules over the zones, counts only
function readList(vx) {
  const z = vx.map((v) => v.zone), cnt = (k) => z.filter((x) => x === k).length;
  const n = {};
  for (const k of [...VX_SITUATED, "indetermine", "non_ouvert"]) n[k] = cnt(k);
  n.non_situe = vx.filter((v) => v.status !== "ok" && v.status !== "nouvelle").length;
  n.nouvelle = vx.filter((v) => v.status === "nouvelle").length;
  n.hors_carte = vx.filter((v) => v.hors_carte).length;
  const ok = vx.filter((v) => v.zone === "securite" && !v.uncertain && !v.small_cohort && !v.absente_carte);   // audit 4 + SC-02: = voeux.read_list
  const sure = ok.length;
  const large = ok.filter((v) => v.large).length;
  const sureBg = ok.filter((v) => v.serie === "bg").length;
  const situated = VX_SITUATED.reduce((a, k) => a + n[k], 0);
  // voeux.filet (owner, 2026-12-26): « Accès très ouvert » is a net for a bac général, never a « sécurité solide »
  const nets = vx.filter((v) => v.serie === "bg" && (v.zone === "ouvert" || v.zone === "securite") && v.lec && v.lec.ouv && v.lec.chez && v.lec.bac && !v.lec.une && !v.small_cohort && !v.absente_carte);
  const msgs = [];
  if (vx.length) {
    if (!sure) msgs.push(nets.length ? ["info", "filet_ouvert"] : ["warn", "aucune_securite"]);
    if (n.hors_carte) msgs.push(["warn", "hors_carte"]);
    if (situated && n.ambitieux + n.hors_profil > situated / 2) msgs.push(["warn", "majorite_ambitieuse"]);
    if (n.hors_profil) msgs.push(["warn", "hors_profil"]);
    if (n.non_ouvert) msgs.push(["warn", "non_ouvert"]);
    if (n.indetermine + n.non_situe) msgs.push(["info", "non_situe"]);
    if (situated && !n.cible && !n.ouvert) msgs.push(["info", "aucune_cible"]);
    if (sure === 1) msgs.push(["info", "une_seule_securite"]);
    if (!msgs.length) msgs.push(["info", "equilibree"]);
    if (sureBg && !large) msgs.push(["info", "aucune_securite_large"]);
    if (n.nouvelle) msgs.push(["info", "nouvelle"]);
  }
  return { n: vx.length, zones: n, securite_sure: sure, solides_codes: ok.map((v) => (v.cod_aff_form === undefined ? null : v.cod_aff_form)), securite_large: large, filets: nets.length, filets_codes: nets.map((v) => (v.cod_aff_form === undefined ? null : v.cod_aff_form)), situes: situated, messages: msgs.map(([niveau, code]) => ({ niveau, code })) };
}
function voeuxLocal(d, p) {
  const { band, g, given } = lectureOf(p);
  if (!d || !Array.isArray(d.voeux) || g === null) return d;
  const vx = d.voeux.map((v) => {
    if (v.status !== "ok" || !v.lec) return v;
    const r = relireVue(v, band, g);
    const { _pm, ...rest } = r;
    // owner, 2026-12-22: off the newest map, the share follows the average as on the server, never a zone
    return { ...rest, ...(v.hors_carte ? { zone: null, uncertain: null, large: null, hesite: null, fiabilite: null } : {}), position_moyenne: _pm };
  });
  return { ...d, moyenne: given, voeux: vx, lecture: readList(vx) };
}
// planb.usable / why_better / the order and the caps, over a pool answer
function pbUsable(f) {
  return f.zone in ZONE_RANK && !f.rate_fragile && !f.small_cohort && !f.absente_carte && isNum(f.taux_acces_ens) && isNum(f.position);
}
function whyBetter(t, c) {
  const zt = ZONE_RANK[t.zone], zc = ZONE_RANK[c.zone];
  if (zt === undefined) return null;
  if (zc > zt && !c.uncertain) return "zone";
  if (zc >= zt && tauxZone(c) >= (tauxZone(t) || 0) + SAME_ZONE_ACCESS_GAIN && (c.position || 0) >= (t.position || 0) - POS_EPS) return "acces";
  return null;
}
// the order of voeux.completer: the student's académie first, then the distance; Plan B passes no académie (distance first,
// owner 2026-12-18), then the better zone,
// then the attribute-neutral tie-break computed by the server
// PR T5: « Compléter » (remoteLast) puts a formation taught entirely at a distance LAST, then the same order (voeux.completer)
function pbOrder(academie, withZone, remoteLast) {
  const key = (c) => [remoteLast && c.distance === "totale" ? 1 : 0, academie && c.academie === academie ? 0 : 1, isNum(c.dist) ? c.dist : Infinity, withZone ? -ZONE_RANK[c.zone] : 0, c.tb];
  return (a, b) => {
    const x = key(a), y = key(b);
    for (let i = 0; i < x.length; i++) if (x[i] < y[i]) return -1; else if (x[i] > y[i]) return 1;
    return 0;
  };
}
function capPerEtab(pool, limit) {
  const out = [], per = new Map();
  for (const c of pool) {
    const k = JSON.stringify([c.etablissement, c.ville]);
    if ((per.get(k) || 0) >= MAX_PER_ETABLISSEMENT) continue;
    per.set(k, (per.get(k) || 0) + 1);
    out.push(c);
    if (out.length >= limit) break;
  }
  return out;
}
// a target without a zone: a plain sentence, never the zone's internal name (twin: planb.SANS_ZONE and planb.sans_zone)
const PB_SANS_ZONE = {
  ferme: "d'après ses groupes d'appel publiés, cette formation n'accepte pas votre bac",
  ferme_bg: "presque aucun admis de cette formation n'a le bac général, ou elle ne l'accepte pas",
  rare: "les bacheliers généraux sont trop rares dans cette formation pour la comparer à d'autres",
  fragile: "moins de 20 candidats de votre bac, c'est trop peu pour comparer cette formation à d'autres",
  mentions: "les mentions au bac des admis ne sont pas publiées pour cette formation",
  taux: "le taux d'accès de cette formation n'est pas publié",
};
const pbSansZone = (t) => PB_SANS_ZONE[t.lec.ferme ? (t.serie === "bg" ? "ferme_bg" : "ferme") : t.lec.rare ? "rare" : t.lec.fragile ? "fragile"
  : isNum(tauxZone(t)) ? "mentions" : "taux"];
const POOL_KEYS = ["lec", "dist", "tb", "_pm"];
const unpool = (v) => Object.fromEntries(Object.entries(v).filter(([k]) => !POOL_KEYS.includes(k)));
function planBLocal(d, p, academie) {
  if (!d || d.status !== "pool") return d;
  const { band, g, given } = lectureOf(p);
  const { candidates, limit, ...base } = d;
  const t = relireVue(d.target, band, g);
  const head = { ...base, moyenne: given, target: { ...unpool(t), lec: d.target.lec } };   // « Pourquoi cette zone ? » re-reads it
  if (!(t.zone in ZONE_RANK)) return { ...head, status: "non_disponible", alternatives: [],
    reason: pbSansZone(t) };
  if (t.zone === "securite" && !t.uncertain) return { ...head, status: "deja_accessible", alternatives: [],
    reason: "la formation visée est déjà un vœu de sécurité pour votre profil" };
  if (t.zone === "ouvert") return { ...head, status: "deja_accessible", alternatives: [], reason: OUVERT_DEJA };
  const pool = [];
  let hidden = 0;
  for (const c0 of candidates || []) {
    const c = relireVue(c0, band, g);
    if (!pbUsable(c)) continue;
    const why = whyBetter(t, c);
    if (why && c.paid && !d.include_paid) { hidden += 1; continue; }
    if (why) pool.push({ ...c, why });
  }
  pool.sort(pbOrder(null, true));     // owner, 2026-12-18: Plan B by distance first (planb.plan_b), the académie only printed
  // audit 8 (Léa): an alternative keeps the average's position, so Plan B prints the figure every other page prints
  const out = capPerEtab(pool, limit).map((a) => ({ ...unpool(a), position_moyenne: a._pm }));
  return { ...head, status: out.length ? "ok" : "aucune", alternatives: out, n_candidates: pool.length, hidden_paid: hidden,
    reason: out.length ? null : "aucune formation de la même filière n'est plus accessible pour votre profil" };
}
// PR T5: « loin de vos vœux » = farther than LOIN_KM from the nearest vœu of the filière AND outside the student's académie
// (none stored = outside): voeux.loin, the server's twin; never a filter: audit 8 lot B (owner, 2026-12-14) puts such a suggestion
// behind « Voir quand même » and lowers the distance from 200 to 150 km
const LOIN_KM = 150;
const loinDe = (km, fAcademie, academie) => isNum(km) && km > LOIN_KM && !(academie && fAcademie === academie);
function completerLocal(d, p, academie) {
  if (!d || !d.pool) return d;
  const { band, g } = lectureOf(p);
  let hidden = 0, hiddenAcces = 0;
  const filieres = (d.filieres || []).map((fl) => {
    let payants = 0;
    const pool = [], sous = [], rang = ["securite", "ouvert", "cible"];                  // voeux.ATTEINDRE
    for (const c0 of fl.candidates || []) {
      const c = relireVue(c0, band, g), sure = c.zone === "securite" && !c.uncertain, far = loinDe(c.dist, c.academie, academie);
      if (!pbUsable(c) || !rang.includes(c.zone)) continue;
      if (c.paid && !d.include_paid) { if (sure) hidden++; else if (!far) payants++; continue; }
      if (sure) pool.push({ ...c, why: "securite", loin: far });
      else if (!far) sous.push({ ...c, why: null, loin: false });
    }
    pool.sort(pbOrder(academie, false, true));
    const { candidates, ...rest } = fl;
    // audit 7 round 4 (Léa): a suggestion keeps the average's position (voeuxLocal's position_moyenne), so « Compléter ma liste »
    // prints the figure Mes vœux prints for the same formation (cartePosFigure over vxPos), never the mention share beside it
    const vue = (c) => ({ ...unpool(c), position_moyenne: c._pm }), formations = capPerEtab(pool, d.per_filiere).map(vue);
    // owner, 27 December 2026: no solid sécurité near the student = the most reachable formations near them (voeux.completer's own order:
    // those whose out-of-sector cap applies to the student come after all the others)
    const cle = (c) => [c.hors_secteur ? 1 : 0, c.distance === "totale" ? 1 : 0, rang.indexOf(c.zone), -(tauxZone(c) || 0), isNum(c.dist) ? c.dist : Infinity, c.tb];
    sous.sort((a, b) => { const x = cle(a), y = cle(b), i = x.findIndex((v, k) => v !== y[k]); return i < 0 ? 0 : x[i] < y[i] ? -1 : 1; });
    const sansSolide = formations.every((f) => f.loin), pres = sansSolide ? capPerEtab(sous, d.per_filiere).map(vue) : [];
    if (sansSolide) hiddenAcces += payants;
    return { ...rest, n_candidates: pool.length, formations, ...(pres.length ? { atteignables: pres } : {}) };
  });
  const { pool, ...base } = d;
  return { ...base, filieres, hidden_paid: hidden, hidden_paid_acces: hiddenAcces };
}
// the map: the zones read here from the answer's `lectures` (asked only when the profile has an average)
// audit 10, PR 9: the ingredients come as one list per key (carte.colonnes): the plain answer again, value for value
const LEC_DRAPEAUX = ["ferme", "rare", "une", "route", "spe", "fragile", "ouv", "bac", "bas", "saut", "muet"];
function lecturesDe(z) {
  if (!z || !z.col) return z;
  const { c, acces, tz, n, kt, kb, s, o } = z.col, lectures = {};
  for (let i = 0, cod = 0; i < c.length; i++) {
    cod += c[i];
    const f = o[i];
    lectures[cod] = { taux_acces_ens: acces[i], taux_zone: tz[i],
      lec: { n: n[i], kt: kt[i], kb: kb[i], s: s[i], ferme: !!(f & 1), rare: !!(f & 2), une: !!(f & 4), route: !!(f & 8), spe: !!(f & 16), sect: false, chez: false, fragile: !!(f & 32), ouv: !!(f & 64), bac: !!(f & 128), bas: !!(f & 256), saut: !!(f & 512), muet: !!(f & 1024) } };   // sect, chez: no académie travels with the zones, the page compares (applyZones)
  }
  return { zones: {}, petites: z.petites, sans_chiffres: z.sans_chiffres, tous: z.tous, zeros: z.zeros, lectures };
}
function carteZonesLocal(z, p) {
  const { band, g } = lectureOf(p);
  if (!z || g === null || !z.lectures) return z;
  const zones = {}, larges = [], incertaines = [], hesitantes = [], ouvertes = [], proches = [], bg = vxProfile(p).serie === "bg";
  for (const [cod, x] of Object.entries(z.lectures)) {
    const r = lire(x.lec, tauxZone(x), band, g, bg);
    zones[cod] = r.zone;
    if (r.large) larges.push(cod);
    if (r.uncertain) incertaines.push(cod);
    if (r.hesite) hesitantes.push(cod);
    if (r.pres_seuil || sautDe({ zone: r.zone, lec: x.lec })) proches.push(cod);
    if (x.lec.ouv && ["cible", "ambitieux", "hors_profil"].includes(r.zone)) ouvertes.push(cod);      // the académie is compared by applyZones
  }
  // PR T4: fewer than 10 admits of the student's bac does not depend on the average: the server's list is kept
  return { zones, larges: larges.sort(), incertaines: incertaines.sort(), petites: z.petites || [], hesitantes: hesitantes.sort(), ouvertes: ouvertes.sort(), proches: proches.sort(), zeros: z.zeros || {} };
}
const PB_ZONES = ["securite", "ouvert", "cible", "ambitieux"];
const profileBar = {
  key: "", data: null, tab: "home", open: false,
  render(tab) {
    if (tab) this.tab = tab;
    const el = document.getElementById("profile-bar");
    if (!el) return;
    const raw = store.get("profile", null);
    profileChip(this.tab, raw);
    if (this.tab === "stats" || this.tab === "liste") { el.hidden = true; return; }   // sprint 22: a shared list is someone else's
    if (this.tab === "accueil" && !hasStoredProfile(raw)) { el.hidden = true; return; }  // Q5: the hero carries the one call
    el.hidden = false;
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
      this.key = ""; this.data = null;
      const has = voeux.get().length > 0;
      el.innerHTML = has ? `<span class="pb-who">Pas encore de profil : les zones de vos vœux ne peuvent pas être lues.</span><a class="pb-link" href="#/profil">Créer mon profil</a>`
        : `<a class="pb-link" href="#/profil">Pas encore de profil : créer le mien (1 minute, il ${partageOn() ? "s'efface avec l'onglet" : "reste dans ce navigateur"})</a>`;
      return;
    }
    const prof = vxProfile(raw), ici = sansNote(prof);
    const ids = voeux.get();
    let list, short = "";
    if (isReo(prof)) {                                                   // sprint 21: no zone for this group, no zone request
      this.key = ""; this.data = null;
      list = `<a class="pb-link" href="#/voeux">Mes vœux : ${ids.length ? `${fmt(ids.length)}, accès estimé hors terminale` : "aucun pour l'instant"}</a>`;
    } else if (!ids.length) { this.key = ""; this.data = null; list = `<a class="pb-link" href="#/voeux">Mes vœux : aucun pour l'instant</a>`; }
    else {
      const k = vxQuery(ids, prof).toString();
      if (this.key !== k) {
        this.key = k; this.data = null;
        // R6 (review): the band-only answer is kept RAW and read for the CURRENT profile at every render: an average edited
        // inside its band, or rattrapage <-> sans mention, sends the same query but must change the zones counted here
        // sprint Vitesse: the request itself is kept, so Mes vœux and the guide read the SAME answer instead of asking again
        (this.req = api(`/api/voeux?${k}`)).then((d) => { if (this.key === k) { this.data = d; this.render(); guideCardRefresh(); } })
          .catch(() => { if (this.key === k) { this.req = null; this.data = { error: true }; this.render(); } });   // a failure is asked again
      }
      const d = this.data && !this.data.error ? voeuxLocal(this.data, prof) : this.data;
      if (!d) list = `<span class="pb-list muted">Mes vœux : lecture…</span>`;
      else if (d.error || !d.lecture) list = `<a class="pb-link" href="#/voeux">Mes vœux : ${fmt(ids.length)}</a>`;
      else {
        const z = d.lecture.zones, other = (z.hors_profil || 0) + (z.non_ouvert || 0) + (z.indetermine || 0) + (z.non_situe || 0) + (z.hors_carte || 0) + (z.nouvelle || 0);
        // audit 8 seventh pass (Yanis): « 6 sécurité » beside « dont 3 solides » in Mes vœux: the strip says how many are solid
        const sure = d.lecture.securite_sure, nsec = z.securite || 0;
        const solid = (k2) => (k2 === "securite" && typeof sure === "number" && sure < nsec ? ` (${fmt(sure)} solide${sure > 1 ? "s" : ""})` : "");
        const parts = PB_ZONES.filter((k2) => k2 !== "ouvert" || z[k2]).map((k2) => `<span class="pb-zone"><span style="color:${ZONES[k2].color}">${zoneMark(k2)}</span>${fmt(z[k2] || 0)} ${esc(ZONES[k2].label.replace(/^Vœu (de )?/, "").replace(/^A/, "a"))}${solid(k2)}</span>`);
        if (other) parts.push(`<span class="pb-zone">${fmt(other)} autre${other > 1 ? "s" : ""}</span>`);
        const garde = tacheAire(d.lecture, d.voeux, prof), alert = d.lecture.messages.some((m) => m.code === "aucune_securite") && !(garde && garde.faite)
          ? `<a class="pb-alert" href="#/voeux">Aucun vœu de sécurité solide</a>` : "";
        // WCAG 2.5.3 (axe, 2026-11-19): the accessible name CONTAINS the visible text; the explanation is hidden text, never an aria-label
        list = `<a class="pb-list" href="#/voeux">Mes vœux : ${parts.join('<span class="pb-sep"> · </span>')}<span class="sr-only"> (zones pour votre profil)</span></a>${alert}`;
        // owner, 2026-11-22: on a phone the bar folds to one line, the counts by their marks (each zone's name read aloud) and a "!"
        short = PB_ZONES.filter((k2) => k2 !== "ouvert" || z[k2]).map((k2) => `<span class="pb-c"><span style="color:${ZONES[k2].color}">${zoneMark(k2)}</span>${fmt(z[k2] || 0)}<span class="sr-only"> ${esc(ZONES[k2].label.replace(/^Vœu (de )?/, "").replace(/^A/, "a"))}</span></span>`).join("")
          + (alert ? `<span class="pb-bang">!<span class="sr-only"> aucun vœu de sécurité solide</span></span>` : "");
      }
    }
    const full = `<a class="pb-who" href="#/profil"><span class="sr-only">Votre profil : </span>${profileLine(ici, prof.serie)}<span class="sr-only"> (le modifier dans Mon profil)</span></a><span class="pb-row">${list}</span>`;
    // Codex: the toggle is redrawn below; a keyboard user who had it focused keeps the focus on the new one
    const hadFocus = typeof document !== "undefined" && el.contains && el.contains(document.activeElement)
      && !!document.activeElement.closest && !!document.activeElement.closest(".pb-toggle");
    if (el.classList) el.classList.toggle("pb-open", !!this.open);
    el.innerHTML = `<button type="button" class="pb-toggle" aria-expanded="${this.open ? "true" : "false"}" aria-controls="pb-full"><span class="pb-short">${profileLine(ici, prof.serie)}</span>${short}<span class="pb-chev" aria-hidden="true"></span><span class="sr-only"> : détail du profil et de mes vœux</span></button><div class="pb-full" id="pb-full">${full}</div>`;
    const tog = el.querySelector ? el.querySelector(".pb-toggle") : null;
    if (tog) {
      tog.addEventListener("click", () => { this.open = !this.open; this.render(); });
      if (hadFocus) tog.focus();
    }
  },
};
// R1 (owner, 2026-11-11): the profile chip of the wide-screen header, read from the same stored profile as the bar (escaped,
// validated by vxProfile); hidden where the profile bar is (stats, a shared list)
const MENTION_SHORT = { rattrapage: "rattrapage", sansmention: "sans mention", ab: "assez bien", b: "bien", tb: "très bien", tbf: "très bien félicitations" };
// sprint 13.5: the header and the phone bar stand on every page, and the home page is what anyone sees first on a computer left open: neither the
// average nor the mention there (« bac au rattrapage »; a mention missing for these students alone would tell it just the same). « Mon profil » says them
const sansNote = (p) => ({ ...p, moyenne: null, mention: "" });
function chipLine(p) {
  if (isReo(p)) return REO_LABEL;
  const ser = { bg: "bac général", bt: "bac techno", bp: "bac pro" }[p.serie];
  const what = p.serie === "bg" ? `${esc(speName(p.spe1))} + ${esc(speName(p.spe2))}` : p.voie_label ? esc(p.voie_label) : "";
  return [ser, what].filter(Boolean).join(" · ");
}
function profileChip(tab, raw) {
  const el = document.getElementById("profile-chip");
  if (!el) return;
  if (tab === "stats" || tab === "liste") { el.hidden = true; return; }
  el.hidden = false;
  const has = !!raw && typeof raw === "object" && !Array.isArray(raw);
  el.classList.toggle("empty", !has);
  el.removeAttribute("aria-label");                               // WCAG 2.5.3: the name is the visible text + hidden words
  el.innerHTML = has ? `<span class="sr-only">Votre profil : </span><span>${chipLine(sansNote(vxProfile(raw)))}</span><span class="sr-only"> (le modifier)</span>${ICONS.edit}`
    : `${ICONS.profile}<span>Créer mon profil</span>`;
}

