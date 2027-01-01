"use strict";
// SupCompass front-end: hash router + dependency-free SVG charts.

// An iPhone kept on iOS 15 (6s, 7, first SE) has no `requestSubmit` (iOS 16): without it a choice in « Mon profil » is never saved. The same
// steps: the fields are checked, then « submit » is said to the form, whose own code does the rest (red team redteam_navigateurs.py)
if (typeof HTMLFormElement === "function" && !HTMLFormElement.prototype.requestSubmit) HTMLFormElement.prototype.requestSubmit = function () {
  if (!this.noValidate && !this.reportValidity()) return;
  if (this.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }))) this.submit();
};

const $view = document.getElementById("view");
let META = null;
// PR T3 (owner, 2026-12-02): the campaigns' span read from the served years (/api/meta, config.YEARS), never typed in a page:
// adding a campaign to config.YEARS moves every « 2022–2025 » of the site with no edit here (tests/test_rehearsal.py)
function metaYears() { return (typeof META !== "undefined" && META && Array.isArray(META.years) ? META.years : []).filter((y) => Number.isInteger(y)); }
// audit 10, PR 10: the home said 2022–2025 alone while the pages lead with the 2026 figures the fiches publish
const recentTxt = () => (META && META.recente ? `, et ceux de ${esc(META.recente)} quand les fiches les publient` : "");
function yearsSpan() { const y = metaYears(); return y.length ? `${Math.min(...y)}–${Math.max(...y)}` : ""; }
function yearsA() { const y = metaYears(); return y.length ? `${Math.min(...y)} à ${Math.max(...y)}` : ""; }
const HOME_TITLE = "SupCompass — Les chiffres officiels de l'orientation post-bac, expliqués";   // sprint Q1 (owner): legal.TAGLINE

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
// lot 1, PR 10: two académie labels come unaccented from the official files; the page prints them accented, the value (filters,
// profile, requests) stays the published one
const ACAD_LABEL = { Besancon: "Besançon", Etranger: "Étranger" };
const acadLabel = (a) => (a && ACAD_LABEL[a]) || a;
// audit 3 (Léa): the ministry's group names of « Où je me situe », DISPLAYED in words (the keys stay as published)
const TYPE_WORDS = { "BUT Service": "BUT, secteur des services", "BUT Production": "BUT, secteur de la production",
  "BTS Service": "BTS, secteur des services", "BTS Production": "BTS, secteur de la production", "BTS Agricole": "BTS agricole",
  "D.E  social": "Diplômes d'État du travail social", "D.E sanitaire": "Diplômes d'État paramédicaux",
  "Licence Psychlogie, Sciences cognitives": "Licence Psychologie, sciences cognitives", "Ecoles d'ingénieurs": "Écoles d'ingénieurs",
  "Ecoles de Commerce": "Écoles de commerce", "Licence Archéologie, Ethno, Préhistoire, Anthropologie": "Licence Archéologie, ethnologie, préhistoire, anthropologie" };
// audit 7 (M. Dubois): a list row names its type of diploma (« BUT · Informatique », « Licence · Economie et gestion »): the published
// `fili`, a few words made readable; « Autre formation » (a residual group) prints nothing
const FILI_TXT = { "Licence_Las": "Licence (L.AS)", "Ecole d'Ingénieur": "École d'ingénieurs", "Ecole de Commerce": "École de commerce",
  "CPGE": "Prépa (CPGE)", "IFSI": "Institut de formation en soins infirmiers", "EFTS": "École du travail social" };
// sprint A1 (audit of 2026-12-05): the ministry gives a licence and its « accès santé » twin (L.AS) the SAME name; only the
// type tells them apart, so every place that names such a formation says it (search card, formation page; the lists: filiTxt)
const LAS_HELP = "La formation de ce nom, plus des enseignements de santé pour candidater en médecine, maïeutique, odontologie, pharmacie ou kinésithérapie. Ce n'est pas la formation classique. À la rentrée 2027, la Licence Portail Santé (LPS) remplace le PASS et les L.AS.";
// owner, 2026-12-22: every sentence of the server that names the LPS carries Parcoursup's official page (its canonical address)
const LPS_URL = "https://www.parcoursup.gouv.fr/trouver-une-formation/zoom-sur-des-formations-en-sante-lps-et-ifsi/comment-acceder-aux-etudes-de-5689";
// audit 11, PR 6: the reform was named, its rules were not. Each sentence between « » is Parcoursup's own page (10 December 2026, kept in
// data/sources), word for word (red team TX1): the bold words are the site's
const LPS_REGLES = [["Une licence non sélective.", "Non, le nouveau parcours d'accès, licence portail santé (LPS), est une licence non sélective."],
  ["Entrer en santé n'est pas garanti.", "L'inscription en licence portail santé ne garantit pas une admission en études de santé."],
  ["Il faut tout valider.", "vous devez obtenir 60 crédits ECTS et valider le bloc santé et le bloc disciplinaire, sans compensation possible."],
  ["Le classement final ne lit que la santé.", "les étudiants des différentes disciplines sont ensuite interclassés à partir des notes obtenues dans le bloc santé uniquement."],
  ["Première année validée sans être admis en santé : votre discipline continue.", "Vous avez validé votre première année de LPS : vous pouvez poursuivre en deuxième année de licence (L2) dans la discipline que vous avez étudiée et vous pourrez éventuellement présenter une seconde candidature aux études de santé à la fin de cette L2."],
  ["Redoubler ne permet pas de retenter tout de suite.", "vous ne pourrez pas candidater aux études de santé à l'issue de votre année de redoublement."]];
const lpsRegles = (ouvert) => `<details class="lps-regles"${ouvert ? " open" : ""}><summary><strong>La Licence Portail Santé en 6 règles</strong></summary><ol>${LPS_REGLES.map(([a, b]) => `<li class="small"><strong>${a}</strong> « ${b} »</li>`).join("")}</ol><p class="muted small">Entre « », les mots de Parcoursup, page du 10 décembre 2026. <a href="${LPS_URL}" target="_blank" rel="noopener">Lire la page officielle ↗</a></p></details>`;
// owner, 2026-12-22 (the sentence) and 2026-12-27 (where): the PASS and the L.AS left the 2027 map; every place that still sent a
// student to them says what replaces them, and opens the list of the LPS. `lien` false: on paper, where a link is of no use
const LPS_PHRASE = "À la rentrée 2027, la Licence Portail Santé (LPS) remplace le PASS et les L.AS.";
const lpsPhrase = (lien = true) => `${LPS_PHRASE}${lien ? ' <a href="#/lps">Voir les Licences Portail Santé</a>.' : ""}`;
const lpsListe = (vs, lien = true) => ((vs || []).some((v) => v && v.lps) ? lpsPhrase(lien) : "");      // once per list
const lpsText = (t) => `${esc(t)}${/Licence Portail Santé/.test(String(t || "")) ? ` <a href="${LPS_URL}" target="_blank" rel="noopener">Ce qu'en dit Parcoursup ↗</a>` : ""}`;
// A1 left open, 2026-12-12: a badge that explains itself only by `title` cannot be read on a phone (no hover): the badges of
// these three rules carry the site's « i » button (`tipTxt`: tapped, it shows the same text), the title kept for a mouse
// audit 10, PR 9: the text was the button's NAME, so a heading that holds one was read with its whole method (up to 1,053
// characters at each jump from heading to heading): a short name, the text in its description
const tipTxt = (t) => (t ? `<button type="button" class="tip" aria-label="i : explication" aria-description="${esc(t)}" data-tip="${esc(t)}">i</button>` : "");
const lasBadge = (isLas) => (isLas ? `<span class="badge las-b" title="${esc(LAS_HELP)}">L.AS · option accès santé</span>${tipTxt(LAS_HELP)}` : "");
// audit 8 eleventh pass (Karim): « BUT · BUT - Carrières sociales »: the type is not repeated when the label already starts with it
const filiTxt = (v) => {
  if (!v || !v.fili || v.fili === "Autre formation") return "";
  const t = FILI_TXT[v.fili] || v.fili, lib = String(v.filiere || v.formation || "");
  return lib.toLowerCase().startsWith(String(t).toLowerCase()) || lib.toLowerCase().startsWith(String(v.fili).toLowerCase()) ? "" : `${esc(t)} · `;
};
// owner, 2026-12-19: a short title read at once, linked to the official one: only words of the official title (in its order,
// its parts said once), the category of a BTS dropped, a long « Langues… (LLCER) » said by its acronym when the title prints it
// again, three school prefixes renamed (TITRE_PREFIXES); never a word cut, never reworded otherwise. The official title stays
// on the formation page (« Intitulé officiel ») and as the hover title of every short one (titreHtml).
const TITRE_PREFIXES = [
  [/^Formation des écoles de commerce et de management(?: (Bac \+ \d))?$/i, (m) => `École de commerce${m[1] ? `, ${m[1]}` : ""}`],
  [/^Formation d'ingénieur (Bac \+ \d)$/i, (m) => `École d'ingénieurs, ${m[1]}`],
  [/^Formation des écoles supérieures? d'art (Bac \+ \d)$/i, (m) => `École d'art, ${m[1]}`],
];
const TITRE_SIGLES = [
  [/Langues,? littératures et civilisations étrangères et régionales/gi, "LLCER"],
  [/Langues étrangères appliquées/gi, "LEA"],
  [/Sciences et techniques des activités physiques et sportives/gi, "STAPS"],
  [/Mathématiques et informatique appliquées aux sciences humaines et sociales/gi, "MIASHS"],
];
const TITRE_DOMAINES = new Set(["Services", "Production", "Agricole", "Maritime"]);
const TITRE_VIDES = new Set(["de", "des", "du", "la", "le", "les", "et", "en", "l", "d", "a", "au", "aux", "pour", "mention", "parcours", "option"]);
const titreMots = (t) => new Set(foldText(t).replace(/\./g, "").split(/[^a-z0-9-]+/).filter((w) => w.length > 1 && !TITRE_VIDES.has(w)));
function titreCourt(s) {
  let t = String(s || "").replace(/\s+/g, " ").trim();
  // the licence names Parcoursup itself prints by their acronym (the acronym is what students type and read)
  for (const [re, ac] of TITRE_SIGLES) t = t.replace(re, ac);
  t = t.replace(/\b(LLCER|LEA|STAPS|MIASHS) \(\1\)/g, "$1");
  // « Langues, littératures… (LLCER) » said by its acronym when the title prints the acronym again
  t = t.replace(/([A-ZÀ-Ý][^()\-\/\[\]]{25,}?) \(([A-Z][A-Z.]{2,9})\)/g, (all, long, ac) => (t.split(ac).length > 2 ? ac : all));
  let seg = t.split(" - ").map((x) => x.trim()).filter(Boolean);
  if (seg[0] === "BTS" && seg.length > 2 && TITRE_DOMAINES.has(seg[1])) seg.splice(1, 1);
  const mots = seg.map(titreMots);
  // (a hyphenated word is one word: « Mathématiques-Informatique » does not repeat « Mathématiques »)
  // a general part said again by a later, fuller part (« Double licence » … « Double Licence mention … ») goes; a later part is
  // never dropped (an option, a parcours: what tells two offers apart) unless it only repeats an earlier one, same words
  seg = seg.filter((x, i) => !(mots[i].size && mots.some((m, j) => j !== i && [...mots[i]].every((w) => m.has(w)) && (j > i ? m.size > mots[i].size : m.size === mots[i].size))));
  for (const [re, f] of TITRE_PREFIXES) { const m = seg.length && seg[0].match(re); if (m) { seg[0] = f(m); break; } }
  return seg.join(" - ") || t;
}
// the short title, the official one as its hover title when they differ (the formation page prints it in words)
const titreHtml = (s) => { const t = String(s || "").replace(/\s+/g, " ").trim(), c = titreCourt(t);
  return c === t ? esc(t) : `<span class="titre-court" title="${esc(`Intitulé officiel : ${t}`)}">${esc(c)}</span>`; };
const typeName = (l) => String(TYPE_WORDS[l] || l || "").replace(/\bl (?=[aeiouyéèê])/gi, "l'");
// audit 3: « l'académie d'Aix-Marseille », « de Lyon »: the elided article before a vowel, the name escaped here
const acadDe = (a) => { const l = String(acadLabel(a) || ""); return /^[AEIOUYÀÂÉÈÊÎÔ]/i.test(l) ? `d'${esc(l)}` : `de ${esc(l)}`; };
// the place an académie is in the search's place list (displayed words; unescaped, it fills an input's value); « Étranger » is no académie
const acadLieu = (a) => { const l = String(acadLabel(a) || ""); return a === "Etranger" ? l : `Académie ${/^[AEIOUYÀÂÉÈÊÎÔ]/i.test(l) ? `d'${l}` : `de ${l}`}`; };
// audit 8, eighth pass (speed): ONE Intl formatter per number of decimals, kept (toLocaleString with options built one per call:
// 142 ms on the phone's search list); the same formatter and options, hence the same text
// (self-contained: the red teams copy `fmt` alone into their programs)
const fmt = ((nf) => (v, d = 0) => (v === null || v === undefined || Number.isNaN(v)) ? "—" : (nf.get(d) || nf.set(d, new Intl.NumberFormat("fr-FR", { maximumFractionDigits: d })).get(d)).format(Number(v)))(new Map());
const pct = (v) => (v === null || v === undefined) ? "—" : `${fmt(v, 1)} %`;
// owner, 29 December 2026: 40 words at most (glossary.BULLES); the whole method is one step away, on the glossary page (tipPanneau's link)
// « key:serie »: the same method said for one bac, when one sentence cannot be true of all (glossary.BULLES)
const tip = (key) => {
  const cle = key.split(":")[0], t = META?.bulles?.[key] || META?.methodology?.[cle];
  return t ? `<button type="button" class="tip" aria-label="i : explication" aria-description="Méthodologie : ${esc(t)}" data-tip="${esc(t)}" data-methode="${esc(cle)}" aria-haspopup="dialog">i</button>` : "";
};
const label = (f) => META?.fields?.[f]?.label || f;
// Sprint 1 (owner, 2026-11-29): the official composition share of the student's OWN route (a bac pro read « part des élèves de
// terminale générale 8 % » on a BTS where 49 % came from terminale pro); no profile or outside terminale = générale, as before
const PART_GEN = ["part_terminale_generale_en_position_admis_pp", "terminale générale"];
const PART_VOIE = { bg: PART_GEN,
  bt: ["part_terminale_techno_en_position_admis_pp", "terminale technologique"], bp: ["part_terminale_pro_en_position_admis_pp", "terminale professionnelle"] };
const partVoie = (p) => PART_VOIE[p && p.serie] || PART_GEN;
const partVoieLabel = (p) => `Parmi les candidats appelés, part des élèves de ${partVoie(p)[1]} (phase principale) ${tip(partVoie(p)[0])}`;

// ---- sprint Q4 (owner, 2026-11-13): plain language. ONE "estimation" label for every figure the site computes, with the same
// short explanation everywhere (the detail says which calculation); zones explained in words from their own rules (ZONE_RULES);
// an "Et maintenant ?" block on the pages where a student decides; a page of human help (#/info/aide, aide.py).
// Red team scripts/redteam_langage.py (LA1-LA8).
const ESTIM_DEF = "Estimation : un chiffre calculé par SupCompass à partir de chiffres officiels publiés. Ce n'est pas un chiffre officiel, ni une chance d'admission.";
// block: a line under the figure (div); plain: inside a button (a summary tile), where a second button cannot sit
function estimTag(detail, block, plain) {
  const t = block ? "div" : "span";
  const tipBtn = plain ? "" : `<button type="button" class="tip" aria-label="i : explication" aria-description="${esc(ESTIM_DEF)}" data-tip="${esc(ESTIM_DEF)}">i</button>`;
  return `<${t} class="estim"><span class="estim-tag">estimation</span>${tipBtn}${detail ? ` · ${detail}` : ""}</${t}>`;
}
// audit 14 (28 December 2026; the owner's rule of 18 and 24 December: ONE large figure, the newest all-candidates rate, never the site's
// estimate): when no figure is published for the student's bac, the estimate is small everywhere (search card, Mes vœux, comparator,
// printed and shared lists), after the words that say so, and the zone that reads it says so. Before: « 99,7 % » on the card from 9
// candidates, « 18,2 % » on the formation page. Red team scripts/redteam_estimation.py
const ESTIM_SANS = "pas de chiffre publié pour votre bac";
// a zone read on the estimate: the three zones a rate decides, no published figure read instead (taux_zone_source, zone_tous)
const zoneEstimee = (f, zone) => ["securite", "cible", "ambitieux"].includes(zone) && !f.zone_tous && !f.taux_zone_source && !f.hors_carte;
// what each zone means, in words, from the zone rules themselves (journey.py constants, mirrored in ZONE_RULES)
// PR T4 (owner, 2026-12-02): the zone texts follow the student's bac: « vos deux spécialités » only for a bac général; for a bac techno
// or pro the rate a zone reads is the estimated access of the bac (journey.series_access_sql), said as such. No profile = bac général
// (the red teams evaluate these helpers alone, without the page's store: the guard keeps them working)
function zoneSerie() {
  try { const b = typeof bacProfile === "function" ? bacProfile() : null; return b && ["bt", "bp"].includes(b.serie) ? b.serie : "bg"; } catch (_) { return "bg"; }
}
const ZONE_TAUX = { general: "Ce taux est celui de vos deux spécialités quand le rapport du jury le publie. Sinon, c'est celui du bac général sur la fiche Parcoursup ou dans le rapport, à défaut le taux d'accès officiel de la formation.", voie: "Ce taux est celui de votre bac exact (votre série, par exemple) quand le rapport du jury le publie. Sinon, c'est celui de votre bac sur la fiche Parcoursup ou dans le rapport, à défaut l'accès estimé de votre bac : une estimation." };
function zoneHelp(z, serie = zoneSerie()) {
  const R = ZONE_RULES, sur100 = (x) => Math.round(x * 100), tx = serie === "bt" || serie === "bp" ? ZONE_TAUX.voie : ZONE_TAUX.general;
  return {
    securite_large: `Une sécurité encore plus solide : taux d'accès d'au moins ${R.large_access} %. Même dans la lecture la moins favorable, au moins ${sur100(R.large_cdf_lo)} admis sur 100 avaient un niveau au bac égal ou inférieur au vôtre. ${tx}`,
    // owner's rule 3 (Codex, PR 256): read on the bac pro specialty's own row, the access alone makes a sécurité
    securite: `La plupart des candidats ont été appelés (taux d'accès d'au moins ${R.securite_access} %) et au moins ${sur100(R.securite_cdf)} admis sur 100 avaient un niveau au bac égal ou inférieur au vôtre.${serie === "bp" ? ` Pour un bac professionnel, quand ce taux est celui de votre bac exact dans le rapport du jury, il suffit seul : la part des admis n'est pas demandée.` : ""} ${tx}`,
    ouvert: `Licence non sélective de votre secteur où au moins ${R.ouvert_access} % des candidats de votre bac${tx === ZONE_TAUX.general ? ", ou de vos spécialités," : ""} ont été classés assez haut pour recevoir une proposition. Cela décrit l'entrée, pas la réussite en première année.`,
    cible: "Entre sécurité et ambitieux : des admis des années passées avaient un niveau proche du vôtre.",
    ambitieux: `Peu de candidats ont été appelés (taux d'accès sous ${R.ambitieux_access} %), ou moins de ${sur100(R.ambitieux_cdf)} admis sur 100 avaient un niveau au bac égal ou inférieur au vôtre. ${tx}`,
    hors_profil: `Presque aucun admis (moins de ${sur100(R.hors_profil_cdf)} sur 100) n'avait un niveau au bac égal ou inférieur au vôtre.`,
  }[z] || "";
}
// PR T4 (owner, 2026-12-02): « sécurité solide », never « sûre », in what a student reads. A sécurité counts as solide when it is
// read without uncertainty on at least SMALL_COHORT admits of the student's bac (voeux.read_list, planb.usable); how often such a
// bac-général zone stayed a sécurité the next campaign is measured at build (calibration.solide), no longer printed (2026-12-22)
const SMALL_COHORT = 5;   // journey.SMALL_COHORT (owner, 2026-12-24; 10 before)
// audit 8 ninth pass (Yanis, Inès): a bac techno or pro read the bac général definition (« vos deux spécialités », « sinon le taux
// d'accès de la formation ») and a measured stability: since lots B and I a techno / pro sécurité is solid only on the student's
// OWN series row of the jury report (lec.route), on two campaigns (lec.une), and that rule's stability is not measured
// owner, 2026-12-26: or on the rate the fiche publishes for every techno (or pro), from solide_route at two campaigns running
function solideDef(serie) {
  const R = ZONE_RULES;
  if (serie === "bt" || serie === "bp") return `Pour un bac ${serie === "bt" ? "technologique" : "professionnel"}, un vœu de sécurité solide est une formation où le taux publié pour votre ${serie === "bt" ? "série" : "spécialité de bac pro"} dans le rapport du jury atteignait au moins ${R.solide_access} % à la dernière campagne publiée, et au moins ${R.securite_access} % à la précédente${serie === "bp" ? `. La part des admis avec votre mention n'est alors pas demandée : la ligne de votre spécialité dit déjà jusqu'où les candidats comme vous ont été appelés` : `, et où au moins ${Math.round(R.securite_cdf * 100)} admis sur 100 avaient votre mention ou moins`}. Si le rapport ne publie pas ce taux, c'est celui de tous les bacs ${serie === "bt" ? "technologiques" : "professionnels"} sur la fiche Parcoursup qui compte. Il doit alors atteindre au moins ${R.solide_route} % deux campagnes de suite${serie === "bp" ? `, et au moins ${Math.round(R.securite_cdf * 100)} admis sur 100 avaient votre mention ou moins` : ""}. Combien de ces taux ont tenu l'année suivante est écrit à côté de la zone, quand au moins 50 formations comparables permettent de le mesurer. Sous ${R.tenue_min} sur 100, la sécurité n'est pas solide. Entre ${R.solide_access} et ${R.mesure_access} %, il nous faut aussi la preuve que des taux comparables tiennent un an après. Sinon, la sécurité n'est pas solide. Exception : les classes préparatoires et les écoles d'ingénieurs et de commerce, dont les taux ont mieux tenu pour le bac général.`;
  return `Un vœu de sécurité solide est une formation où, les années passées, le taux retenu pour votre profil atteignait au moins ${R.solide_access} % et au moins ${Math.round(R.securite_cdf * 100)} admis sur 100 avaient votre mention ou moins, sans incertitude et sur au moins ${SMALL_COHORT} admis de votre bac. Quand la fiche Parcoursup publie aussi le taux du bac général de la campagne précédente, il doit atteindre au moins ${R.securite_access} %. Le taux retenu est celui de vos deux spécialités ou de votre bac quand le rapport ou la fiche Parcoursup le publie, sinon le taux d'accès de la formation. C'est ${R.solide_access - R.securite_access} points de plus que le repère de la sécurité, parce qu'un taux bouge d'une campagne à l'autre. La sécurité n'est pas solide non plus quand moins de ${R.tenue_min} taux comparables sur 100 ont tenu l'année suivante. Entre ${R.solide_access} et ${R.mesure_access} %, il nous faut aussi la preuve que des taux comparables tiennent un an après. Sinon, la sécurité n'est pas solide. Exception : les classes préparatoires et les écoles d'ingénieurs et de commerce, dont les taux ont mieux tenu pour le bac général.`;
}
// ---- Sprint A3 « Chiffres justes » (owner, 2026-12-05): an indicator whose calculation changed (config.RUPTURES, served with
// what rupture.py measured at build as META.ruptures). No curve joins the two sides, no sentence compares them, and every
// chart or table that shows both says so; the figures of the note are the measured ones, never typed.
const RUPT_TAUX = "taux_acces_ens", RUPT_RANGS = "rang_dernier_appele", PART_EN_POSITION = "part_terminale_generale_en_position_admis_pp";
function ruptureOf(ind) {
  const R = typeof META !== "undefined" && META && META.ruptures ? META.ruptures[ind || RUPT_TAUX] : null;
  return R && Number.isInteger(R.depuis) ? R : null;
}
// the index in `years` of the first campaign of the new calculation when the list shows both sides of it, else -1
function ruptureCut(years, ind) {
  const r = ruptureOf(ind), i = r ? (years || []).map(Number).indexOf(r.depuis) : -1;
  return i > 0 ? i : -1;
}
// twin of rupture.phrase: what was measured on the formations' public reports (nothing typed; no measure = the fact alone).
// court (owner, 29 December 2026): what the « i » says, 40 words at most; the figures are read whole on the glossary page, under the method.
// ind: the note on the ranks of the last candidate called has its own « i » (rupture.mesure_rangs, on the ministry's own figures)
function ruptureTxt(court, ind) {
  const rangs = ind === RUPT_RANGS, r = ruptureOf(rangs ? RUPT_RANGS : RUPT_TAUX);
  if (!r) return "";
  const d = r.depuis, a = r.apres, b = r.avant, ok = (m) => m && Number.isFinite(m.egal) && Number.isFinite(m.ecart) && Number.isInteger(m.n) && m.n > 0;
  let s = `À partir de ${d}, le taux d'accès publié par le ministère n'est plus calculé comme avant : les taux de ${d} et ceux des campagnes précédentes ne se comparent pas directement.`;
  if (rangs) return `Depuis ${d}, les rangs publiés du dernier candidat appelé ne sont plus comptés comme avant : ne comparez pas les rangs de ${d} et d'avant.${ok(a) && ok(b) ? " C'est notre constat, fait sur les chiffres du ministère. Nous n'avons pas trouvé d'annonce." : ""}`;
  if (court) return `Depuis ${d}, le taux d'accès n'est plus calculé comme avant : ne comparez pas les taux de ${d} et d'avant.${ok(a) && ok(b) ? " C'est notre constat, fait sur les rapports publics des formations. Nous n'avons pas trouvé d'annonce du ministère." : ""}`;
  if (!ok(a) || !ok(b)) return s;
  s += ` C'est notre constat, fait sur les rapports publics des formations : nous n'avons pas trouvé d'annonce du ministère. En ${d}, le taux officiel est le chiffre du rapport pour ${fmt(100 * a.egal, 1)} % des ${fmt(a.n)} formations comparées.`;
  // elite red team: the effect is not the same for every formation, so both strata are printed when both are measured
  const st = r.strates && typeof r.strates === "object" ? r.strates : {}, x = (st.selective || {}).avant, y = (st.non_selective || {}).avant;
  return s + (ok(x) && ok(y)
    ? ` Avant, il l'était pour ${fmt(100 * x.egal, 0)} % des ${fmt(x.n)} formations sélectives comparées (il dépassait ce chiffre de ${fmt(x.ecart, 1)} points en moyenne) et pour ${fmt(100 * y.egal, 0)} % des ${fmt(y.n)} formations non sélectives comparées : le changement touche surtout les formations sélectives.`
    : ` Avant, il l'était pour ${fmt(100 * b.egal, 0)} % des ${fmt(b.n)} formations comparées et le dépassait de ${fmt(b.ecart, 1)} points en moyenne.`);
}
const RUPT_WHAT = { [RUPT_TAUX]: "le taux d'accès n'est plus calculé comme avant", [RUPT_RANGS]: "les rangs publiés du dernier appelé ne sont plus comptés comme avant" };
// the line under a chart or a table that shows both sides: one short sentence, the measure behind an « i » (no method tells the ranks' change: no link)
function ruptureNote(years, ind, extra) {
  if (ruptureCut(years, ind) < 0) return "";
  const r = ruptureOf(ind), t = ruptureTxt(true, ind);
  return `<p class="small rupt-note"><span class="rupt-mark" aria-hidden="true"></span> À partir de ${esc(r.depuis)}, ${RUPT_WHAT[ind || RUPT_TAUX]} : ${esc(extra || `les chiffres de ${r.depuis} ne se comparent pas à ceux d'avant`)}.${t ? ` <button type="button" class="tip" aria-label="i : explication" aria-description="${esc(t)}" data-tip="${esc(t)}"${ind === RUPT_RANGS ? "" : ` data-methode="${RUPT_TAUX}" aria-haspopup="dialog"`}>i</button>` : ""}</p>`;
}
// owner, 2026-12-22: « environ 9 sécurités solides sur 10 » is withdrawn: it was measured on the official rate, which almost no zone
// reads any more, and on campaigns before 2026; calibration.solide stays built, no page prints it
function solideNote(serie) {
  return `<p class="muted small">${esc(solideDef(serie))}</p>`;
}
const ZONE_NOT_CHANCE = "Votre niveau, c'est votre mention, ou votre moyenne si vous l'avez indiquée. Une zone décrit les admis des années passées : ce n'est jamais une chance d'admission.";
// owner, 2026-11-19: the rate a zone is read on
// PR 3 (owner, 2026-12-12): a zone read on the fiche's rate has no measured stability (the fiche exists for one campaign): said in both
const ZONE_AXIS = "Le taux lu est celui de vos deux spécialités quand le rapport public de la formation le publie, pour au moins 20 candidats. Sinon, c'est le taux du bac général publié sur la fiche Parcoursup, puis le taux d'accès officiel. Les chiffres les plus récents sont lus d'abord ; l'année est toujours écrite. Un ancien chiffre ne donne pas de vœu de sécurité quand le taux de tous les candidats est ensuite passé sous 70 %. La stabilité d'une zone lue sur la fiche n'est mesurée que pour une sécurité solide, quand au moins 50 formations comparables le permettent.";
const ZONE_AXIS_VOIE = "Pour un bac technologique ou professionnel, le taux lu est celui publié pour votre bac exact (votre série, par exemple) dans le rapport public, à partir de 20 candidats. Sinon, c'est celui de votre bac publié sur la fiche Parcoursup, puis le total de votre bac dans le rapport public. Sinon, c'est l'accès estimé de votre bac : le taux d'accès officiel ajusté par le taux de proposition des candidats de votre bac, une estimation. Les chiffres les plus récents sont lus d'abord ; l'année est toujours écrite. Un ancien chiffre ne donne pas de vœu de sécurité quand le taux de tous les candidats est ensuite passé sous 70 %. La stabilité d'une zone lue sur la fiche n'est mesurée que pour une sécurité solide, quand au moins 50 formations comparables le permettent.";
// owner, 27 December 2026 (tenue.py, META.tenue): « fiabilité : forte » covered rates that held 40 to 100 times in 100. Beside a solid
// sécurité, how many of the published rates at the level of the one its zone reads (80 to 85, 85 to 90, 90 % and more; the server lists the
// narrow bands first) still held at the next campaign, for the student's bac, the source read and the type of formation. Rates of
// formations, never a chance; silent for a band too small to be measured, and for PASS and L.AS (never measured on their own)
const TENUE_FAM = { "Licence": ["licence", "en licence"], "BTS": ["bts", "en BTS"], "BUT": ["but", "en BUT"], "CPGE": ["cpge", "en classe préparatoire"],
  "IFSI": ["ifsi", "en formation d'infirmier"], "Ecole d'Ingénieur": ["ingenieur", "en école d'ingénieurs"], "Ecole de Commerce": ["commerce", "en école de commerce"], "EFTS": ["efts", "en école du travail social"] };
const TENUE_TAUX = { fiche: { bg: "du bac général", bt: "des bacs technologiques", bp: "des bacs professionnels" }, ligne: { bg: "de paires de spécialités", bt: "de séries technologiques", bp: "de spécialités de bac pro" } };
// txt: the sentence and its source; court: the same figure inside the « lue sur » line, for the pages without the sentence; mini: two lines under
// the pill of the formation page (its tabs start within 2.2 phone screens, MB5), « Pourquoi cette zone ? » having the rest; raw, escaped where printed. n formations, m rates (a formation can publish several lines): the figure counts rates
function tenueOf(f) {
  const T = typeof META !== "undefined" && META && META.tenue, s = f && f.taux_zone_source, fam = f && TENUE_FAM[f.fili], t = f && f.taux_zone;
  if (!T || !T.lignes || !s || !fam || !Number.isFinite(t) || f.zone !== "securite" || f.hors_carte || f.absente_carte) return null;
  const L = f.lec || {}, bas = !!L.bas && !(f.hesite || f.small_cohort || f.hors_secteur || L.une || L.route || L.sect);   // the measure itself makes it « moyenne »
  if (!bas && fiabiliteOf(f) !== "forte") return null;
  const src = s.source === "fiche" ? "fiche" : s.source === "paire" || s.source === "voie" ? "ligne" : null;
  const r = src && (T.lignes[[f.serie, src, fam[0]].join("|")] || []).find((x) => t >= x[0] && (t < x[1] || x[1] >= 100));
  const an = src && (T.annees || {})[src];
  if (!r || !(r[3] > 0) || !an) return null;
  const niveau = r[1] >= 100 ? `d'au moins ${fmt(r[0])} %` : `entre ${fmt(r[0])} et ${fmt(r[1])} %`;
  const part = fmt(Math.round(100 * r[4] / r[3])), encore = `étaient encore à ${fmt(ZONE_RULES.securite_access)} % ou plus en ${an[1]}`;
  return { n: r[2], m: r[3], txt: `Taux ${TENUE_TAUX[src][f.serie]} ${niveau} en ${an[0]}, ${fam[1]} : ${part} sur 100 ${encore}. Notre calcul, à partir ${src === "fiche" ? "des fiches Parcoursup" : "des rapports publics des formations"}.`,
    court: `${fam[1]}, sur 100 taux ${niveau} en ${an[0]}, ${part} ${encore} (notre calcul)`,
    mini: `Notre calcul : ${part} taux comparables sur 100 étaient encore à ${fmt(ZONE_RULES.securite_access)} % ou plus un an après.` };
}
const tenueHtml = (f, id) => { const t = tenueOf(f); return t ? `<div class="muted small zaxis zn-tenue"${id ? ` id="${esc(id)}"` : ""}>${esc(id ? t.mini : t.txt)}</div>` : ""; };
const zoneAxis = (serie = zoneSerie()) => (serie === "bt" || serie === "bp" ? ZONE_AXIS_VOIE : ZONE_AXIS);
// what the zone was read on, said beside it when it is the student's pair rate (journey.pick_pair), never a figure of our own
// audit 7 round 5 (Léa): Mes vœux printed the same figure twice per vœu (« lue sur vos deux spécialités : 68 % » under the zone,
// then « Vos deux spécialités, cette formation 68 % »): where the row shows that very figure (`beside`), the note names it instead
// PR 3 (owner, 2026-12-12): the zone read on the route's PUBLISHED rate (journey.profil_rates): the fiche Parcoursup's, else
// the total of the route in the formation's own report; named in words wherever the zone's rate is named
// audit 8 lot B: "voie" = the student's own series / specialty row of the report (journey.voie_rates), a published figure too
const zonePublie = (s) => !!s && (s.source === "fiche" || s.source === "rapport_bac" || s.source === "voie" || s.source === "tous");
// audit 11, PR 1: a fiche prints no rate under two proposals, only the counts (`propositions` is served on those rows alone): the
// count in words, never a « 0 % » nor a rate of ours; every other rate as printed
const ficheTxt = (x) => (x && x.propositions === 0 ? "aucune proposition" : x && x.propositions === 1 ? "une seule proposition" : pct1(x.taux));
// audit 11, PR 1: the figure of the campaign before, left aside; ours is said to be an estimate
const avantTxt = (s) => `${pct1(s.avant.taux)}${s.avant.estime ? ", estimation" : ""}`;
const ZONE_BAC_NOM = { bg: "du bac général", bt: "des bacs technologiques", bp: "des bacs professionnels" };
function zonePublieTxt(s, serie) {
  const bac = ZONE_BAC_NOM[serie] || "de votre bac";
  if (s.source === "voie") return `le chiffre de votre ${serie === "bp" ? "spécialité" : "série"} dans le rapport public ${esc(s.session)}`;
  // audit 11, PR 1 (journey.zone_rate): the newest all-candidates rate took a sécurité of the campaign before away
  if (s.source === "tous") return `le taux d'accès ${esc(s.session)} de tous les candidats`;
  if (isNum(s.propositions)) return `la fiche Parcoursup ${esc(s.session)}, pour ${fmt(s.candidats)} candidats ${bac}`;
  return s.source === "fiche" ? `le taux ${bac} publié sur la fiche Parcoursup ${esc(s.session)}` : `le total ${bac} du rapport public ${esc(s.session)}`;
}
// a sécurité whose OFFICIAL rate is under the sécurité threshold says the official rate is not the one read (bac général: the
// row's taux_acces_ens is the official rate; bac techno / pro rows carry the estimate there, never named « officiel »)
function zoneOffNote(f) {
  return f.serie !== "bt" && f.serie !== "bp" && f.zone === "securite" && isNum(f.taux_acces_ens) && f.taux_acces_ens < ZONE_RULES.securite_access
    ? `, pas sur le taux d'accès officiel (${fmt(f.taux_acces_ens)} %)` : "";
}
// audit 8 tenth pass (Yanis M3): « fiabilité : forte » beside « stabilité non mesurée » read as a contradiction: a bac techno / pro
// sécurité read on the student's own row that holds the previous campaign too (lec.une false, the rule of 2026-12-15) says so
// owner, 2026-12-26: a techno / pro sécurité solid on the whole route's published rate (journey: lec.route false without an own row)
const routeSolide = (f) => !!f && (f.serie === "bt" || f.serie === "bp") && !!f.lec && f.lec.route === false && !!f.taux_zone_source && f.taux_zone_source.source === "fiche";
// `dit`: the page already prints the whole sentence of tenueOf (tenueHtml): never the figure twice, never « mesurée » without it
function zoneStabTxt(f, dit) {
  const L = f && f.lec, tn = tenueOf(f), mesure = tn && !dit ? esc(tn.court) : "";
  return (f.serie === "bt" || f.serie === "bp") && f.zone === "securite" && L && L.une === false && !f.uncertain && !f.small_cohort
    ? (routeSolide(f) ? `au moins ${fmt(ZONE_RULES.solide_route)} % aussi à la campagne précédente` : `taux de votre bac d'au moins ${fmt(ZONE_RULES.securite_access)} % aussi à la campagne précédente`) + (mesure && ` · ${mesure}`) : tn ? mesure : L && L.bas && f.zone === "securite" ? "" : "stabilité non mesurée";   // lec.bas: measured, « Pourquoi cette zone ? » says it
}
function zoneAxisNote(f, beside, court, dit) {
  const s = f && !f.hors_carte && f.taux_zone_source;
  if (!s) return "";
  // « Compléter ma liste » (court): one short line, the list's card must start within 2.5 phone screens (PC7); the
  // stability sentence is in the card's folded rules
  if (zonePublie(s) && court) return `<div class="muted small zaxis">lue sur ${s.source === "fiche" ? "la fiche Parcoursup" : s.source === "tous" ? zonePublieTxt(s, f.serie) : "le rapport public"} : ${ficheTxt(s)}</div>`;
  const stab = zonePublie(s) ? zoneStabTxt(f, dit) : "";
  if (zonePublie(s)) return `<div class="muted small zaxis">lue sur ${zonePublieTxt(s, f.serie)} : ${ficheTxt(s)}${s.source === "tous" ? `, pas sur le chiffre de ${esc(s.avant.session)} (${avantTxt(s)})` : ""}${zoneOffNote(f)}${stab && ` · ${stab}`}</div>`;
  const what = s.source === "autres" ? "la ligne « Autres paires de spécialités »" : "vos deux spécialités";
  // the same report line = the same published counts and session (the row's rate is rounded, the zone's is not)
  // audit 7 round 6 (Léa): « Vœu de sécurité » beside « taux d'accès officiel 34 % » read as an error: a sécurité whose OFFICIAL rate
  // is under the sécurité threshold says, in the same line, that the official rate is not the one read
  const off = zoneOffNote(f);
  if (beside && isNum(beside.confirmes) && beside.confirmes === s.confirmes && beside.en_position === s.en_position && String(beside.session) === String(s.session))
    return `<div class="muted small zaxis">lue sur le chiffre « ${s.source === "autres" ? "Paires peu fréquentes, dont la vôtre" : "Vos deux spécialités"} » de ce vœu (rapport public ${esc(s.session)})${off}</div>`;
  return `<div class="muted small zaxis">lue sur ${what} : ${pct1(s.taux)} (rapport public ${esc(s.session)})${off}</div>`;
}
// « Pourquoi cette zone ? » (owner, 2026-12-04): the zone's own rule, re-read from the row's `lec` with the very functions that
// set it (lecAt, classifyZone, zoneOf, withinBand): the rate the zone was read on and the share of admits at or below the
// student's level, each beside the thresholds of ZONE_RULES, then the rule that decided, why it is uncertain, a small cohort, a
// « large » sécurité. Shown only when this re-reading gives the zone the page shows (never a second answer); never a chance.
// A value is printed with the decimals that keep it on its side of every threshold (69.6 % is never printed « 70 % »).
function zwNum(v, thr, d0 = 0) {
  for (const d of [0, 1, 2, 3].filter((x) => x >= d0)) {
    const r = Number(v.toFixed(d));
    if (thr.every((t) => (v < t) === (r < t))) return `${fmt(r, d)} %`;
  }
  return `${fmt(v, 3)} %`;
}
function zoneWhyData(f, p) {
  if (!f || !f.zone || !f.lec || !ZONES[f.zone]) return null;
  const L = f.lec, lc = p ? lectureOf(p) : { band: null, g: null };
  const avg = lc.g !== null && lc.g !== undefined && !!lc.band;
  if (L.ferme) return f.zone === "non_ouvert" ? { zone: "non_ouvert", serie: f.serie } : null;
  if (L.rare) return f.zone === "indetermine" ? { zone: "indetermine", why: "rare" } : null;
  if (L.fragile) return f.zone === "indetermine" ? { zone: "indetermine", why: "fragile" } : null;
  const taux = tauxZone(f), w = avg ? withinBand(lc.g, lc.band) : 1, r = lecAt(L, w);
  const c = classifyZone(taux, r.cz, r.ciz[0], r.ciz[1], L.spe);
  if (f.zone === "ouvert") return L.ouv && L.chez && ["cible", "ambitieux", "hors_profil"].includes(c.zone)
    ? { zone: "ouvert", taux, share: r.cz, avg, serie: f.serie, src: f.taux_zone_source || null, une: !!L.une, bac: !!L.bac, small: !!f.small_cohort } : null;
  if (c.zone === "indetermine") return f.zone === "indetermine" ? { zone: "indetermine", why: isNum(taux) ? "mentions" : "taux" } : null;
  let unc = null, alt = null, altShare = null;
  if (c.uncertain) {
    unc = "intervalle";
    const R = ZONE_RULES, probes = [r.ciz[0], r.ciz[1], ...[R.hors_profil_cdf, R.ambitieux_cdf, R.securite_cdf].filter((x) => r.ciz[0] <= x && x <= r.ciz[1])];
    alt = probes.map((v) => zoneOf(taux, v, L.spe)).find((z) => z !== c.zone) || null;
  } else if (avg) {
    const wu = withinBand(lc.g, lc.band, "uniforme");
    if (wu !== w) {
      const u = lecAt(L, wu), cu = classifyZone(taux, u.cz, u.ciz[0], u.ciz[1], L.spe);
      if (cu.zone !== c.zone) { unc = "moyenne"; alt = cu.zone; altShare = u.cz; }
    }
  }
  if (!unc && L.une && c.zone === "securite") unc = "une";       // owner's decision 2 (audit 8 sixth pass)
  if (!unc && L.route && c.zone === "securite") unc = "route";   // owner, audit 8 seventh pass: read on the route, not the series
  if (!unc && c.zone === "securite" && taux < ZONE_RULES.solide_access) unc = "proche";   // owner, 2026-12-24: too near the threshold
  if (!unc && L.bas && c.zone === "securite") unc = "tenue";     // owner, 2026-12-28: the comparable rates held too rarely
  if (!unc && L.muet && c.zone === "securite") unc = "muet";     // owner, 2026-12-30: from 80 to 90 %, no proof for this case that such rates hold
  if (!unc && L.sect && c.zone === "securite") unc = "secteur";  // audit 11, PR 2: the fiche caps the candidates of another sector (said by its own line, whatever the reason named above)
  if (c.zone !== f.zone || !!unc !== !!f.uncertain) return null;
  return { zone: c.zone, unc, alt, altShare, taux, share: r.cz, ci: r.ciz, bounds: r.sp ? r.sp.bounds : null, avg, serie: f.serie, spe: !!L.spe,
    sect: f.plafond ? { ...f.plafond, hors: !!f.hors_secteur, inconnu: !(p && p.academie) } : null,
    src: f.taux_zone_source || null, large: !!f.large, small: !!f.small_cohort, zero: f.zero_publie || null,
    // audit 8 tenth pass (Yanis M3): the previous-campaign check a bac techno / pro sécurité passed (said in « Pourquoi »)
    prevOk: (f.serie === "bt" || f.serie === "bp") && c.zone === "securite" && !unc && L.une === false && !f.small_cohort, prevRoute: routeSolide(f) };
}
// owner, 2026-12-18 (rule 3; journey._zone spe): why this share does not hold back a bac pro sécurité read on the specialty's row
const ZW_SPE_CONCL = "le taux de votre spécialité atteint le repère de la sécurité ; la part des admis n'est pas demandée.";
// owner, 2026-12-26: the second way a techno / pro sécurité is solid (journey: ZONE_RULES.solide_route), said wherever the first is
const ROUTE_SINON = () => `Sinon, le taux de votre bac publié sur la fiche Parcoursup doit atteindre au moins ${fmt(ZONE_RULES.solide_route)} % deux campagnes de suite.`;
const ZW_SPE = "Repère non demandé ici : le taux lu sur la ligne de votre spécialité dit déjà jusqu'où les candidats comme vous ont été appelés.";
const ZW_NO_ZONE = {
  fragile: "Pas de zone : moins de 20 candidats de votre bac, trop peu pour lire un taux.",
  rare: "Pas de zone : les bacheliers généraux sont rares parmi les candidats ou les admis de cette formation. Elle n'est pas fermée pour autant : des candidats de votre bac y ont reçu une proposition.",
  mentions: "Pas de zone : les mentions au bac des admis ne sont pas publiées pour cette formation.",
  taux: "Pas de zone : le taux d'accès de cette formation n'est pas publié.",
};
// audit 8 seventh pass (M. Dubois): on paper « 90,6 % » beside « Cible incertaine » could not be explained: a list's zone cell
// also prints the second figure the zone reads (the share of admits at this mention or below, or under this average)
const SHARE_WIDE = 0.2;
function zoneShareLine(f, p) {
  const x = zoneWhyData(f, p);
  if (!x || !isNum(x.share)) return "";
  // audit 8 eighth pass (mesures M2, Léa, M. Dubois): the same share as the search card, L'essentiel and Mes vœux (cartePosition's
  // range, its label), never a rounded single figure nor « cette moyenne » on a sheet that hides the average
  const lc = lectureOf(p), pos = cartePosition(f.lec, f.taux_acces_ens, lc.band, lc.g);
  // audit 8 tenth pass (Léa M3): on a shared list a range like « 12,6 % – 95,7 % » meant nothing to the parent: a range 20 points
  // wide or more says it is wide and that the mention alone cannot tell more (the zone's own reading is in « Pourquoi »)
  const wideM = pos && !x.avg && pos.hi - pos.lo >= SHARE_WIDE;
  const txt = pos ? `${nbspPct(pos.moyenne ? posMainTxt(pos) : mentionShareTxt(pos.lo, pos.hi))}${posWide(pos) ? ` <span class="zs-large">(calculé)</span> ; avec votre moyenne : ${nbspPct(mentionShareTxt(pos.lo, pos.hi))}` : wideM ? " <span class=\"zs-large\" title=\"La mention seule ne permet pas de dire mieux.\">(fourchette large)</span>" : ""}`
    : `${fmt(Math.round(100 * x.share))}&nbsp;%`;
  // audit 8 ninth pass (M. Dubois): a space before the block, so a copied or read-aloud text never says « fiabilité : forteAdmis »
  // audit 8 eleventh pass (M. Dubois M1): on paper a share read from 16 admits looked official: the same estimation tag and
  // « peu d'admis » warning as Mes vœux
  return ` <div class="small muted zs-line">${x.avg ? "Admis sous votre moyenne" : "Admis avec votre mention ou moins"} : ${txt} ${estimTag("", false, true)}${posFragile(pos)}</div>`;
}
// owner, 2026-12-26: « Accès très ouvert » is read on the rate alone; the share of admits is printed, said not to decide, and the success
// after the entry has its own line. A safety net for a bac général only (voeux.filet)
const OUVERT_REUSSITE = "Entrer en licence n'est pas la réussir : ce repère ne dit rien de la première année. Parlez-en avec votre professeur principal.";
const OUVERT_DEJA = "l'accès à cette licence est déjà très ouvert pour votre profil";      // twin: planb.OUVERT_DEJA
// why a marked licence is no net for a bac général (voeux.filet), the first reason that applies; "" when it is one
function ouvertHors(x) {
  return x.small ? SMALL_COHORT_TXT : !x.bac ? (x.src && isNum(x.src.tout_bac) ? `sur tout le bac général, son taux était de ${fmt(Math.floor(x.src.tout_bac))} % en ${x.src.session}, sous ${fmt(ZONE_RULES.ouvert_access)} %`
    : "son taux sur tout le bac général n'est pas publié")
    : x.une ? `l'année d'avant, le taux de votre bac y était sous ${fmt(ZONE_RULES.securite_access)} %` : "";
}
const planbHors = (t) => { const h = t && t.lec ? ouvertHors({ small: !!t.small_cohort, bac: !!t.lec.bac, une: !!t.lec.une, src: t.taux_zone_source }) : ""; return h ? ` Elle ne compte pourtant pas comme filet de sécurité : ${esc(h)}.` : ""; };
function ouvertWhy(x) {
  const seuil = fmt(ZONE_RULES.ouvert_access), src = x.src ? (zonePublie(x.src) ? zonePublieTxt(x.src, x.serie).replace(/^l[ea] /, "")
    : x.src.source === "autres" ? `ligne « Autres paires de spécialités » du rapport public ${x.src.session}` : `taux de vos deux spécialités, rapport public ${x.src.session}`) : "";
  const filet = x.serie !== "bg" ? "Pour votre bac, ce repère ne suffit pas comme filet de sécurité : gardez au moins un vœu de sécurité solide à côté."
    : ouvertHors(x) ? `Dans votre liste, elle ne compte pas comme filet de sécurité : ${ouvertHors(x)}.`
    : "Dans votre liste, elle compte comme un filet de sécurité, mais pas comme une sécurité solide.";
  return `<ul class="zwhy-list"><li><strong>Taux retenu : ${zwNum(x.taux, [ZONE_RULES.ouvert_access], 1)}</strong> <span class="muted small">(${esc(src)})</span><div class="small">${seuil} % ou plus : repère de l'accès très ouvert atteint.</div></li>
    <li><strong>Licence non sélective, sans limite de secteur pour vous</strong><div class="small">Votre dossier ne peut pas y faire refuser votre candidature. S'il y a plus de candidats que de places, elle les classe et les appelle dans l'ordre : certains attendent, ou ne sont pas appelés. Elle peut aussi répondre « oui, si » : vous êtes admis à condition de suivre un accompagnement.</div></li>
    ${isNum(x.share) ? `<li><strong>${x.avg ? "Admis sous votre moyenne" : "Admis avec votre mention ou moins"} : ${pc1(x.share)}</strong>${x.avg ? ' <span class="muted small">(estimation)</span>' : ""}<div class="small">Cette part ne décide pas du repère ici.</div></li>` : ""}</ul>
    <p class="small">${esc(filet)}</p><p class="small">${esc(OUVERT_REUSSITE)}</p>`;
}
// journey.saut, quoted: the same published figure at two campaigns, and the threshold(s) it crossed
function sautTxt(s, serie, src) {
  const lim = [ZONE_RULES.ambitieux_access, ZONE_RULES.securite_access].filter((v) => (s.avant < v) !== (s.taux < v)).map((v) => `${fmt(v)} %`);
  // « aucun candidat », never « 0 % »; the line of the rate already says it when the zone reads the fiche itself
  const rien = isNum(s.propositions) && src !== "fiche" ? ` En ${s.session}, ${s.propositions ? `un seul candidat sur ${fmt(s.candidats)} a pu recevoir une proposition` : `aucun des ${fmt(s.candidats)} candidats n'a pu recevoir de proposition`}.` : "";
  const qui = `les bacs ${serie === "bt" ? "technologiques" : serie === "bp" ? "professionnels" : "généraux"}`;      // the whole bac, even when the zone reads the student's own line
  return `${isNum(s.propositions) ? `En ${s.session - 1}, le taux publié pour ${qui} était de ${pct1(s.avant)}.${rien}` : `Le taux publié pour ${qui} est passé de ${pct1(s.avant)} en ${s.session - 1} à ${pct1(s.taux)} en ${s.session}.`} Il a donc franchi ${lim.length > 1 ? "les repères" : "le repère"} de ${lim.join(" et de ")}. Un taux qui vient de franchir un repère le repasse plus souvent : la fiabilité est au mieux moyenne.`;
}
function zoneWhyHtml(f, p, id) {
  const x = zoneWhyData(f, p);
  if (!x) return "";
  const R = ZONE_RULES, open = (body) => `<details class="zwhy"${id ? ` id="${esc(id)}"` : ""}><summary><span>Pourquoi<span class="zw-long">&nbsp;cette zone</span>&nbsp;?</span></summary>${body}<p class="muted small">${esc(ZONE_NOT_CHANCE)}</p></details>`;
  if (x.zone === "non_ouvert") return open(`<p class="small">${esc(x.serie === "bg"
    ? "Pas de zone : presque aucun admis n'a le bac général (moins de 5 sur 100), ou la formation ne l'accepte pas."
    : "Pas de zone : d'après ses groupes d'appel publiés, la formation n'accepte pas votre bac.")}</p>`);
  if (x.zone === "indetermine") return open(`<p class="small">${esc(ZW_NO_ZONE[x.why])}</p>`);
  if (x.zone === "ouvert") return open(ouvertWhy(x));
  const thrT = [R.ambitieux_access, R.securite_access, R.large_access], thrS = [R.hors_profil_cdf, R.ambitieux_cdf, R.securite_cdf, R.large_cdf_lo].map((v) => 100 * v);
  const T = (v) => zwNum(v, thrT, 1), S = (v) => zwNum(100 * v, thrS, 1), P = (v) => `${fmt(100 * v)} %`;
  const voie = x.serie === "bt" || x.serie === "bp";
  const srcTxt = zonePublie(x.src) ? zonePublieTxt(x.src, x.serie).replace(/^l[ea] /, "")
    : voie && x.zero && x.taux === 0 ? `aucune proposition à ${x.zero.candidats > 1 ? `${fmt(x.zero.candidats)} candidats` : "un candidat"} de votre bac, chiffres publiés`   // audit 8 fourth pass: a published zero is no estimate
    : voie ? "accès estimé de votre bac, une estimation"
    : x.src ? (x.src.source === "autres" ? `ligne « Autres paires de spécialités » du rapport public ${x.src.session}` : `taux de vos deux spécialités, rapport public ${x.src.session}`)
    : `taux d'accès officiel${lastYear() ? ` ${lastYear()}` : ""}, phase principale`;   // January 2027, sprint 1: dated, a newer rate may stand beside it
  const rateV = x.taux < R.ambitieux_access ? `Sous ${fmt(R.ambitieux_access)} % : repère « ambitieux ».`
    : x.taux >= R.securite_access ? `${fmt(R.securite_access)} % ou plus : repère de la sécurité atteint.`
    : `Entre ${fmt(R.ambitieux_access)} % et ${fmt(R.securite_access)} % : ni repère « ambitieux », ni repère de la sécurité.`;
  const lvl = x.avg ? "une moyenne plus basse que la vôtre" : "votre mention ou moins";
  // owner, 2026-12-18 (rule 3): read on the student's own specialty row at 70 % or more, no mention share is asked
  const shareV = x.spe && x.taux >= R.securite_access ? ZW_SPE
    : x.share < R.hors_profil_cdf ? `Moins de ${P(R.hors_profil_cdf)} : hors-profil.`
    : x.share < R.ambitieux_cdf ? `Moins de ${P(R.ambitieux_cdf)} : repère « ambitieux ».`
    : x.share >= R.securite_cdf ? `${P(R.securite_cdf)} ou plus : repère de la sécurité atteint.`
    : `Entre ${P(R.ambitieux_cdf)} et ${P(R.securite_cdf)} : ni repère « ambitieux », ni repère de la sécurité.`;
  const who = x.bounds ? mentionWho(true, x.serie) : "tous bacs";
  const lcW = lectureOf(p), posW = x.avg && f ? cartePosition(f.lec, f.taux_acces_ens, lcW.band, lcW.g) : null;
  const range = x.bounds && x.bounds[1] - x.bounds[0] >= 0.005 && !x.avg
    ? ` Les chiffres publiés la placent entre ${S(x.bounds[0])} et ${S(x.bounds[1])} ; la zone retient ${S(x.share)}.`
    // audit 8 tenth pass (Léa M1): the wide published range for the student's bac, said HERE only (never a second figure on the page)
    : posWide(posW) ? ` Pour votre bac, les chiffres calculés disent seulement « entre ${S(posW.bornes[0])} et ${S(posW.bornes[1])} » ; l'estimation suit tous les admis à l'intérieur de cette fourchette.` : "";
  // the name the zone's badge prints (zoneBadgeOf, owner 2026-12-16): the category, then its reliability (audit 8 ninth pass: the
  // conclusion still said « Sécurité incertaine », a name no badge prints any more)
  const fl = fiabiliteOf(f), weak = !!(x.unc || (x.small && x.zone === "securite"));
  const label = `${ZONES[x.zone].label}${fl ? ` · fiabilité : ${fl}` : ""}`;
  const concl = {
    hors_profil: `moins de ${P(R.hors_profil_cdf)} des admis avaient ${lvl}. Cette règle passe avant le taux.`,
    ambitieux: "un des deux repères « ambitieux » est atteint.",
    // owner's rule 3 (Codex, PR 256): an own-row bac pro sécurité reads the access only
    securite: x.spe && x.taux >= R.securite_access ? ZW_SPE_CONCL : "les deux repères de la sécurité sont atteints.",
    cible: "aucun repère « ambitieux », mais pas les deux repères de la sécurité.",
  }[x.zone] + (weak ? ` Mais la lecture est ${x.unc ? "incertaine" : "moins solide"} : voir ci-dessous.` : "");
  const lines = [`<li><strong>Taux retenu : ${x.src && isNum(x.src.propositions) ? ficheTxt(x.src) : T(x.taux)}</strong> <span class="muted small">(${esc(srcTxt)})</span><div class="small">${esc(rateV)}</div></li>`,
    ...(isNum(x.share) ? [`<li><strong>${x.avg ? "Admis sous votre moyenne, valeur retenue pour la zone" : "Admis avec votre mention ou moins"} : ${S(x.share)}</strong> <span class="muted small">(${esc(who)}${x.avg ? ", estimation" : ""})</span><div class="small">${esc(shareV + range)}</div></li>`] : [])];
  const more = [];
  // sprint 12 (journey._prev_route_ok): where the campaign before is read. The page may show our estimate on the other side of 70 % (10310, 14565)
  const avantLu = "Pour cette campagne, nous lisons le taux publié sur la fiche Parcoursup pour au moins 20 candidats, sinon notre estimation.";
  if (x.src && x.src.source === "tous") more.push(`Le chiffre de ${x.src.avant.session} atteignait le repère de la sécurité (${avantTxt(x.src)}). En ${x.src.session}, le taux de tous les candidats est passé sous ${fmt(R.securite_access)} % : c'est lui qui est retenu.`);
  if (x.src && isNum(x.src.propositions)) more.push(`En ${x.src.session}, ${x.src.propositions ? `un seul candidat de votre bac sur ${fmt(x.src.candidats)} a pu recevoir une proposition` : `aucun des ${fmt(x.src.candidats)} candidats de votre bac n'a pu recevoir de proposition`} : ${ZERO_RARE}.`);
  if (x.unc === "intervalle") more.push(`Incertaine : avec ce nombre d'admis, la part peut aller de ${S(x.ci[0])} à ${S(x.ci[1])}.${x.alt && ZONES[x.alt] ? ` Dans cette fourchette, la zone pourrait être « ${ZONES[x.alt].label} ».` : ""}`);
  if (x.unc === "moyenne") more.push(`Incertaine : votre moyenne peut se placer plus haut ou plus bas dans votre mention. L'autre lecture donne ${S(x.altShare)}, soit « ${ZONES[x.alt].label} ».`);
  if (x.unc === "route" && p && ["bt", "bp"].includes(p.serie) && !p.voie) more.push(`Incertaine : indiquez votre ${p.serie === "bt" ? "série" : "spécialité de bac pro"} dans « Mon profil ». Une sécurité est comptée solide si elle est lue sur la ligne de votre ${p.serie === "bt" ? "série" : "spécialité"} dans le rapport du jury. ${ROUTE_SINON()}`);
  else if (x.unc === "route") more.push(`Incertaine : le rapport de la formation ne publie pas de ligne d'au moins 20 candidats pour votre série ou votre spécialité. La zone est lue sur tous les bacs ${zoneSerie() === "bp" ? "professionnels" : "technologiques"}. Une sécurité est comptée solide si elle est lue sur votre propre ${zoneSerie() === "bp" ? "spécialité" : "série"}. ${ROUTE_SINON()}`);
  if (x.unc === "une" && x.serie === "bg") more.push(`Incertaine : à la campagne précédente, le taux du bac général publié sur la fiche Parcoursup était sous ${fmt(R.securite_access)} %. Un taux qui vient de monter redescend plus souvent.`);
  else if (x.unc === "une") more.push(`Incertaine : à la campagne précédente, le taux de votre bac n'atteignait pas ${fmt(R.securite_access)} %, ou n'est pas connu. ${avantLu} Une sécurité d'un bac technologique ou professionnel est comptée solide seulement si elle tient deux campagnes de suite.`);
  if (x.unc === "proche") more.push(`Incertaine : ce taux est à moins de ${fmt(R.solide_access - R.securite_access)} points du repère de ${fmt(R.securite_access)} %. Entre ${fmt(R.securite_access)} et ${fmt(R.solide_access)} %, un taux est repassé sous ce repère environ une fois sur deux à la campagne suivante. Sous ${fmt(R.solide_access)} %, une sécurité n'est jamais comptée solide.`);
  if (x.unc === "tenue") more.push(`Incertaine : parmi les taux comparables, moins de ${fmt(R.tenue_min)} sur 100 sont restés à ${fmt(R.securite_access)} % ou plus un an après. La fiabilité est donc au mieux moyenne.`);
  if (x.unc === "muet") more.push(`Incertaine : ce taux est entre ${fmt(R.solide_access)} et ${fmt(R.mesure_access)} %. Pour ce cas, nous n'avons pas la preuve que des taux comparables tiennent un an après. La fiabilité est donc au mieux moyenne.`);
  if (!x.unc && presSeuil(f)) more.push(`Taux proche d'une limite de zone : il est à moins de ${fmt(R.pres_seuil)} points du repère de ${fmt(x.taux < R.ambitieux_access + R.pres_seuil ? R.ambitieux_access : R.securite_access)} %. Un taux aussi proche passe souvent de l'autre côté à la campagne suivante. La fiabilité est donc au mieux moyenne.`);
  if (!x.unc && sautDe(f) && f.saut) more.push(sautTxt(f.saut, x.serie, x.src && x.src.source));
  if (x.sect && x.sect.hors) more.push(`${plafondTxt(x.sect)} Votre académie n'est pas celle de la formation : cette limite peut vous concerner. Le taux affiché compte tous les candidats, d'ici et d'ailleurs. La fiabilité est donc au mieux moyenne.`);
  else if (x.sect && x.sect.inconnu) more.push(`${plafondTxt(x.sect)} Indiquez votre académie dans « Mon profil » pour savoir si cette limite peut vous concerner.`);
  if (x.small) more.push(`Lecture moins solide : ${x.zero ? smallCohortTxt({ zero_publie: x.zero }) : `${SMALL_COHORT_TXT} lors de la dernière campagne`}. Elle n'est jamais comptée comme sécurité solide.`);
  if (x.prevOk) more.push(`Tenue sur deux campagnes : à la campagne précédente aussi, ${x.prevRoute ? `le taux de votre bac publié sur la fiche Parcoursup atteignait ${fmt(R.solide_route)} %` : `le taux de votre bac atteignait ${fmt(R.securite_access)} %`}. C'est ce qui permet de la compter comme sécurité solide pour un bac technologique ou professionnel.${x.prevRoute ? "" : ` ${avantLu}`}`);
  const tn = tenueOf(f);
  if (tn) more.push(`${tn.txt} Mesuré sur ${tn.m > tn.n ? `${fmt(tn.m)} taux de ` : ""}${fmt(tn.n)} formations. C'est la tenue des taux publiés, pas une chance d'admission.`);
  if (x.large && !x.unc && !x.small) more.push(`Sécurité large : taux d'au moins ${fmt(R.large_access)} %, et au moins ${P(R.large_cdf_lo)} des admis avaient ${lvl}. Cela tient même en comptant large pour les petits effectifs : la part pourrait descendre à ${S(x.ci[0])}.`);
  return open(`<ul class="zwhy-list">${lines.join("")}</ul><p class="small"><strong>Donc « ${esc(label)} »</strong> : ${esc(concl)}</p>${more.map((m) => `<p class="small">${esc(m)}</p>`).join("")}`);
}
// audit 8 fourth pass (Léa): the alert asks for a « sécurité solide », no badge says « solide »: the legend says which badges are
// audit 8 ninth pass (four testers): the legend named the retired « Sécurité incertaine » badge; since 2026-12-16 the badge keeps its
// category and a reliability chip beside it: a sécurité solide is a « Vœu de sécurité » (or « … large ») with « fiabilité : forte »
const SOLIDE_BADGES = "Sécurité solide : un badge « Vœu de sécurité » (ou « Vœu de sécurité large ») suivi de « fiabilité : forte ». Avec « fiabilité : moyenne » ou « faible », ce n'est pas une sécurité solide.";
function zoneLegend() {
  return `<details class="zone-legend"><summary>Que veulent dire les zones ?</summary><ul>${["securite", "ouvert", "cible", "ambitieux", "hors_profil"].map((z) =>
    `<li>${zonePillHtml(z)} ${esc(zoneHelp(z))}</li>`).join("")}<li>${zonePillHtml("securite", false, true)} ${esc(zoneHelp("securite_large"))}</li></ul><p class="small">${esc(SOLIDE_BADGES)}</p><p class="small">La fiabilité dit si nos chiffres suffisent pour lire la zone. Ce n'est pas une chance d'admission. Un vœu ambitieux avec une fiabilité forte est donc nettement ambitieux.</p><p class="small muted">${esc(zoneAxis())}</p><p class="small muted">${esc(ZONE_NOT_CHANCE)}</p></details>`;
}
// "Et maintenant ?": a few next actions, always ending with a person to talk to. Links only (no figure, no ranking).
const AIDE_STEP = { href: "#/info/aide", text: "En parler à quelqu'un : professeur principal, psychologue de l'Éducation nationale, CIO, Mon orientation en ligne" };
const NEXT_STEPS = {
  apresjuin: [{ href: "#/calendrier", text: "Noter les dates de Parcoursup" },
    { href: "#/voeux", text: "Revoir votre liste Mes vœux" }],
  formation: [{ href: "#/voeux", text: "Voir votre liste Mes vœux et l'équilibre de ses zones" },
    { href: "#/guide", text: "Construire une liste équilibrée, avec au moins un vœu de sécurité solide" }],
  parcours: [{ href: "#/guide", text: "Choisir des vœux dans plusieurs zones, avec au moins un vœu de sécurité solide" },
    { href: "#/carte", text: "Voir ces formations sur la carte, près de chez vous" }],
  voeux: [{ href: "#/guide", text: "Vérifier votre liste étape par étape, puis la partager avec un adulte" },
    { href: "#/calendrier", text: "Noter les dates de Parcoursup" },
    { href: "https://www.parcoursup.gouv.fr/contenus/les-solutions-si-vous-n-avez-pas-recu-de-proposition-d-admission-3456", text: "Sans proposition en juillet : la phase complémentaire, puis la commission d'accès (CAES)" }],
  reorientation: [{ href: "#/voeux", text: "Garder vos formations dans Mes vœux" },
    { href: "#/calendrier", text: "Noter les dates de Parcoursup" }],
  metier: [{ href: "#/metiers", text: "Comparer avec d'autres métiers" },
    { href: "#/carte", text: "Voir les formations sur la carte" }],
  chiffres: [{ href: "#/carte", text: "Chercher une formation, avec son taux d'accès officiel" },
    { href: "#/glossaire", text: "Retrouver un mot dans le glossaire" }],
  observatoire: [{ href: "#/carte", text: "Chercher une formation, avec son taux d'accès officiel" },
    { href: "#/selectivite", text: "Voir la vraie sélectivité d'un type de formation" }],
  premiere: [{ href: "#/specialites", text: "Voir quelles spécialités ont les admis de chaque type de formation" },
    { href: "#/calendrier", text: "Noter les dates de Parcoursup" }],
};
const NEXT_KINDS = Object.keys(NEXT_STEPS);
const NEXT_SELF = { voeux: "#/voeux", parcours: "#/parcours", chiffres: "#/chiffres", observatoire: "#/observatoire", premiere: "#/premiere", apresjuin: "#/apres-juin" };
// sprint 7 (PR 7.1): « Partager » opens the phone's own list (messages, mail…); without it, or when it fails, the link is copied, else shown to
// copy by hand. Only the address of a public page leaves, by the application the student picks: nothing of the profile, nothing by the site
async function partager(url, titre, dire) {
  if (typeof navigator.share === "function") {
    try { await navigator.share({ title: titre, url }); return true; }
    catch (e) { if (e && (e.name === "AbortError" || e.name === "InvalidStateError")) return false; }      // closed by the student, or tapped twice while it opens: nothing copied
  }
  try { await navigator.clipboard.writeText(url); dire("Lien copié."); } catch (_) { dire(`Copiez ce lien : ${url}`); }
  return true;                                                          // shared, copied or shown: never when the student closed the list
}
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("[data-partager]");
  if (!b) return;
  partager(location.origin + b.dataset.partager, document.title, (t) => { const m = b.parentElement.querySelector("[data-partage-dit]"); if (m) m.textContent = t; });
});
// audit 5 (Sarah): outside terminale, a page's next steps are the adult's (no « vœu de sécurité », no professeur principal)
function nextSteps(kind, extra) {
  const reo = typeof isReo === "function" && typeof store !== "undefined" && isReo(store.get("profile", null));
  const k = reo && ["formation", "parcours", "voeux"].includes(kind) ? "reorientation" : kind;
  const aide = reo ? { href: "#/info/aide", text: "En parler à quelqu'un : le service d'orientation de votre université ou un CIO si vous êtes étudiant ; sinon conseil en évolution professionnelle, mission locale, France Travail" } : AIDE_STEP;
  // audit 7 round 6 (Sarah): never a link to the page the student is on (« Garder vos formations dans Mes vœux » on Mes vœux)
  const items = [...(extra || []), ...(NEXT_STEPS[k] || []).filter((x) => x.href !== NEXT_SELF[kind]), aide];
  return `<section class="card next-steps" aria-labelledby="next-${kind}"><h2 id="next-${kind}">Et maintenant ?</h2><ul>${items.map((x) =>
    `<li><a href="${esc(x.href)}"${/^https:/.test(x.href) ? ' target="_blank" rel="noopener"' : ""}>${esc(x.text)}${/^https:/.test(x.href) ? " ↗" : ""}</a></li>`).join("")}</ul></section>`;
}

