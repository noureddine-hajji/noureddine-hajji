// ---- « Quels métiers après chaque parcours ? » (owner, 2026-12-28: « construis le tableau avec 2019 comme année de comparaison ») ----
// The diplomas of Parcoursup, the jobs they lead to and the word of the job page on the CDI hires of young people against 2019. Read in the
// browser from two answers without a parameter: a search, a vœu are never sent. Diplomas by name, jobs by title inside each step: never
// ranked by a hiring figure. The gauge repeats the words, it never replaces them.
const AP_FIRST = 6, AP_SANS_ETUDES = 3, AP_PAGE = 40, AP_LIGNES = 20, AP_VOEUX = 6, AP_FILTRE = 30;
let AP_VERS = "";      // the job whose diploma is being opened: its step is the one shown open
let APRES = null, APRES_CODES = null, AP_ETATS = {};      // AP_ETATS: what was open at each address of the page, for a return
// the types as a student names them, for the pills: [key, label, types of diplomes.py]
const AP_TYPES = [["bts", "BTS", /^BTS/], ["but", "BUT", /^BUT/], ["licence", "Licence", /^Licence(?! Portail)|^Double licence/], ["prepa", "Prépa", /^CPGE|^CUPGE|^CPES/], ["sante", "Santé, social", /^Études de santé|^Formations du travail social|^Licence Portail/], ["ecoles", "Écoles, art", /^Écoles|^Sciences Po|^Formations Bac \+ 5|^Formations des écoles|^Formations d'art/], ["autres", "Autres", null]];
const apType = (d) => (AP_TYPES.find((t) => t[2] && t[2].test(d)) || AP_TYPES[AP_TYPES.length - 1])[0];
// the names a pupil reads: the official group, its type said once; the few lines that gather several groups have their own name
const AP_NOMS = [[/^Écoles d'ingénieurs · .*Bac\s?\+\s?3/, "École d'ingénieurs, bachelor en trois ans (sans le titre d'ingénieur)"], [/^Écoles d'ingénieurs · .*Bac\s?\+\s?4/, "École d'ingénieurs, formation en quatre ans (sans le titre d'ingénieur)"],
  [/^CPGE ECG/, "Prépa commerce ECG"], [/^CPGE ECT/, "Prépa commerce ECT"], [/^CPGE littéraire · Lettres$/, "Prépa littéraire (hypokhâgne, khâgne)"], [/^CPGE littéraire · B\/L/, "Prépa littéraire B/L, lettres et sciences sociales"],
  [/^Écoles d'ingénieurs · .*Bac\s?\+\s?5/, "École d'ingénieurs après le bac"], [/^Écoles de commerce.*Bac\s?\+\s?5/, "École de commerce après le bac, en cinq ans"], [/^Écoles de commerce.*Bac\s?\+\s?3.*Bac\s?\+\s?4/, "École de commerce, en trois ou quatre ans (bachelor)"],
  [/^Écoles de commerce.*Bac\s?\+\s?4/, "École de commerce, en quatre ans"], [/^Écoles de commerce.*Bac\s?\+\s?3/, "École de commerce, en trois ans (bachelor)"], [/^Écoles de commerce/, "École de commerce après le bac"], [/^Formations préparatoires.*Hôtellerie restauration/, "Mise à niveau en hôtellerie restauration, avant le BTS"], [/^Formations d'art et de design · Diplôme National d'Art/, "École d'art (DNA, DNSEP)"], [/écoles supérieure d'art Bac \+ 3/, "École supérieure d'art, en trois ans"], [/écoles supérieure d'art Bac \+ 5/, "École supérieure d'art, en cinq ans"],
  [/^Sciences Po.*Grade Licence/, "Sciences Po, premier cycle (grade de licence)"], [/^Sciences Po.*Grade Master/, "Sciences Po, cursus en cinq ans (grade de master)"], [/^Sciences Po/, "Sciences Po et instituts d'études politiques"], [/^Formations Bac \+ 5 · Architecture$/, "École d'architecture"], [/vétérinaires/, "École vétérinaire après le bac"], [/^DCG/, "DCG, comptabilité et gestion"],
  [/^Formations aux métiers du sport/, "Formation d'éducateur sportif (BPJEPS)"], [/ · FCIL$/, "FCIL (formation complémentaire d'initiative locale)"], [/^Licence professionnelle/, "Licence professionnelle"], [/Portail Santé/, "Licence Portail Santé (LPS)\u00a0: médecine, pharmacie, dentaire, sage-femme, kiné"],
  [/^BTS.*Cybersécurité/, "BTS CIEL\u00a0: cybersécurité, informatique et réseaux, électronique"],
  [/^Licence · Langues étrangères appliquées/, "Licence LEA (langues étrangères appliquées)"], [/^Licence · .*civilisations étrangères/, "Licence LLCER (langue, littérature et civilisation)"], [/^Licence · Mathématiques et informatique appliquées/, "Licence MIASHS (maths et informatique appliquées)"],
  [/^CPGE économique.*ENS Cachan D2/, "Prépa économie et gestion D2 (ENS Paris-Saclay)"], [/^CPGE économique.*ENS Rennes D1/, "Prépa droit et économie D1 (ENS Rennes)"], [/BTS MASEN$/, "Mise à niveau, avant le BTS maintenance des systèmes électro-navals"], [/Université - PAREO$/, "DU PAREO, un an pour préciser son projet d'études"],
  [/^Formations Bac \+ 5 · Paysage/, "École de paysage"], [/^Formations Bac \+ 5 · Bicursus/, "Double diplôme d'architecte et d'ingénieur"], [/^Formations Bac \+ 5 · Conservation/, "École de conservation-restauration du patrimoine"]];
// the short name everyone uses, after the official one
const AP_SIGLES = [[/Services informatiques aux/, "SIO"], [/Management Commercial Opé/i, "MCO"], [/Négociation et digit/, "NDRC"], [/action managériale/, "SAM"], [/Gestion de la PME/, "GPME"], [/^BTS.*secteurs sanitaire et social/, "SP3S"], [/^BTS.*conomie sociale fam/, "ESF"], [/^BTS.*Management en hôtellerie/, "MHR"],
  [/^BUT.*Gestion des entreprises et des adm/, "GEA"], [/^BUT.*Gestion administrative et com/, "GACO"], [/^BUT.*Techniques de commercialisation/, "TC"], [/^BUT.*multimédia et de l'internet/, "MMI"], [/^BUT.*mécanique et productique/, "GMP"], [/^BUT.*électrique et informatique ind/, "GEII"], [/^Licence.*Administration économique et sociale/, "AES"]];
const AP_COURT = [[/^BTS - BTSA - BTSM$/, "BTS\u00a0: "], [/^CPGE scientifique$/, "Prépa scientifique\u00a0: "], [/^CPGE littéraire$/, "Prépa littéraire\u00a0: "], [/^CPGE économique/, "Prépa économique\u00a0: "],
  [/^Formations préparatoires/, ""], [/^C\.M\.I/, "CMI\u00a0: "], [/^Diplôme de spécialisation/, "DSP\u00a0: "], [/^Certificats de spécialisation et FCIL$/, "Certificat de spécialisation\u00a0: "], [/^Formations d'art et de design$/, "DN MADE\u00a0: "], [/^(Études de santé|Formations du travail social)/, ""]];
// the agricultural diplomas are called BTSA by pupils, schools and the ministry of agriculture
const AP_BTSA = /^(Agronomie|Aménagements paysagers|Analyse, conduite|Analyses biologiques|Aquaculture|Développement et animation de projets|Génie des équipements agricoles|Gestion et ma[iî]trise de l'eau|Gestion et protection de la nature|Gestion forestière|Métiers de l'élevage|Métiers du [Vv]égétal|QUalité, ALim|Technico-commercial|Viticulture)/i;
// letters and spaces of the source
const AP_LETTRES = [[/([^\s\u00a0]): /gu, "$1\u00a0: "], [/maitrise de l'eau/, "maîtrise de l'eau"], [/oenologie/, "œnologie"], [/ - 1ère année commune$| \(1ère année commune\)$/, ""], [/^(Classe préparatoire aux études supérieures) - /, "$1\u00a0: "], [/Techn\. en/, "Technicien en"]];
function apNom(f) {
  const d = String(f[0]), g = f[1].map((x) => titreCourt(x).replace(/^DSP - /, "").replace(/^D\.E\.? (.*)$/, "$1 (diplôme d'État)")).join(", "), tout = `${d} · ${f[1].join(", ")}`;
  const btsa = d === "BTS - BTSA - BTSM" && AP_BTSA.test(g), n = AP_NOMS.find((x) => x[0].test(tout)), sg = AP_SIGLES.find((x) => x[0].test(tout)), c = AP_COURT.find((x) => x[0].test(d)), t = n ? n[1] : !g ? d : g.startsWith(d) ? g : `${btsa ? "BTSA\u00a0: " : c ? c[1] : `${d}\u00a0: `}${g}`;
  // the source's capitals: without their accent (« Educateur », « Echanges »), or in the middle of a name (« Commercial Opérationnel »)
  const accent = t.replace(/(^|[^\p{L}])E(?=(?:co|du|di|le|t[ua]|ch)[a-zéè])/gu, "$1É");
  const bas = /^(BTS|BUT|Licence$|Études de santé|Formations du travail)/.test(d) && !n ? accent.replace(/QUalité, ALim/, "Qualité, alim").replace(/([^:] |\/|-|')(?!État)(\p{Lu})(?=\p{Ll}{2,})/gu, (_, a, l) => a + l.toLowerCase()) : accent;
  const u = bas + (sg && !t.includes(sg[1]) ? ` (${sg[1]})` : "");
  const net = AP_LETTRES.reduce((x, [a, b]) => x.replace(a, b), u);
  return net.charAt(0).toUpperCase() + net.slice(1);
}
// the address of a line, from its name: « #/metiers-apres/licence-droit »
const apSlug = (nom) => mfold(nom).replace(/ /g, "-");
// one sentence under a diploma whose list needs it; « inge »: a way to the engineering schools that Onisep's links do not carry
const AP_MOTS = [[/^Écoles d'ingénieurs/, "Chaque école prépare à une partie de ces métiers, selon sa spécialité."], [/^Écoles de commerce/, "Ces métiers dépendent de l'école et de la spécialité."], [/^Sciences Po/, "Beaucoup de ces métiers demandent d'aller jusqu'au bout des cinq ans."],
  [/^CPGE (scientifique|EC)/, "Ces métiers dépendent de l'école que vous rejoindrez après la prépa."], [/^CPGE/, "Après la prépa, on rejoint une licence, ou une école sur concours. Les métiers dépendent de ce choix."],
  [/^BUT/, "Ces métiers dépendent aussi du parcours choisi dans le BUT."], [/^BTS.* · (Métiers de l'audio|Management en hôtellerie|Maintenance des systèmes$|Fluide|Services informatiques|Technico-commercial)/, "Ces métiers dépendent aussi de l'option choisie dans le BTS."],
  [/^C\.M\.I/, "Le CMI (cursus master en ingénierie) dure cinq ans à l'université\u00a0: une licence renforcée, puis un master."], [/^DEUST/, "Le DEUST est un diplôme de l'université, en deux ans."], [/DSP\b/, "Le DSP (diplôme de spécialisation professionnelle) se prépare en un an, juste après le bac."],
  [/^Licence · (Arts$|Lettres, langues|Pluridisciplinaire|Langues, litt)/, "Ces métiers dépendent du parcours choisi dans la licence."], [/^Certificats de spé/, "Ce certificat se prépare en un an, après un premier diplôme du même domaine."], [/Portail Santé/, "Cette licence remplace le PASS et les L.AS. Médecin, dentiste, pharmacien, sage-femme, kiné\u00a0: chaque filière a ses propres métiers. Cherchez le vôtre ci-dessous."], [/^Formations d'art et de design · (?!Diplôme)/, "Cette liste vaut pour cette mention. Les autres mentions du DN MADE mènent à d'autres métiers."]];
const AP_INGE = /^BUT · (Chimie|Génie|Informatique|Mesures|Métiers de la Transition|Packaging|Qualité|Réseaux|Science)|^BTS.* · (Aéronautique|Agronomie|Analyses|Assistance technique|Bâtiment|Bioanalyses|Biotechnologie|Concept|Contrôle industriel|Cybersécurité|Electrotechnique|Fluide|Maintenance des systèmes|Métiers de la (chimie|mesure)|Métiers du géomètre|Motorisations|Photonique|Pilotage|Services informatiques|Traitement des mat|Travaux publics)|^Licence · (Chimie|Electronique|Génie|Informatique|Math|Mécanique|Physique|Sciences (de la (vie|terre|Terre)|et technologies|pour l'ing))/;
const AP_COMMERCE = /^BUT · (Gestion|Information|Techniques de com)|^Licence · (Administration [ée]conomique|[EÉ]conomie|Gestion)/;
// what pupils type for a diploma whose official name does not hold the word; the official groups are always searched too
const AP_ALIAS = [[/Portail Santé/, "médecine médecin pass las l.as pharmacie pharmacien dentaire dentiste sage-femme kiné études de santé"], [/Activités Physiques et Sportives/i, "staps sport eps"], [/^Écoles de commerce/, "commerce management bachelor business"], [/^CPGE EC/, "commerce management hec cpge"],
  [/^CPGE/, "prépa cpge"], [/^CPGE scientifique/, "maths maths sup ingénieur"], [/^CPGE littéraire/, "khâgne hypokhâgne ens"], [/Services informatiques aux/, "sio"], [/^BTS.*Cybersécurité/, "ciel"], [/Management Commercial Opé/, "mco vente commerce"],
  [/Négociation et digit/, "ndrc vente commerce"], [/Gestion de la PME/, "gpme"], [/action managériale/, "sam assistant direction"], [/^BTS.*secteurs sanitaire et social/, "sp3s"], [/^BTS.*(Electrotechnique|Électrotechnique)/, "électricité électricien"], [/^BTS.*(véhicules|automobile)/i, "automobile mécanique garage"],
  [/^BTS.*Management en hôtellerie/i, "mhr hôtellerie cuisine"], [/^BTS.*[EÉ]conomie sociale fam/i, "esf cesf"], [/^BTS.*coiffure/i, "coiffure coiffeur"], [/^BTS.*(Travaux publics|Bâtiment)|^BUT.*[Gg]énie [Cc]ivil/, "btp chantier"], [/^BTS.*(agricole|agronomie|productions animales|Viticulture)/i, "agriculture btsa agricole"],
  [/^BUT/, "dut iut"], [/Techniques de commercialisation/, "tc vente commerce"], [/Gestion des entreprises et des adm/, "gea rh ressources humaines"], [/multimédia et de l'internet/i, "mmi"], [/^BUT.*Information.communication/i, "infocom journalisme journaliste"], [/^Licence.*Information.*communication/i, "infocom journalisme journaliste"],
  [/Langues étrangères appliquées/, "lea anglais espagnol allemand"], [/civilisations étrangères/, "llcer anglais espagnol allemand"], [/Infirmier/, "infirmière école d'infirmière ifsi"], [/^Formations d'art/, "design art beaux-arts dnmade"], [/vétérinaires/, "véto animaux"], [/^BTS.*(élevage|animales)/i, "animaux"], [/^Formations d'art.*Graphisme/, "graphiste designer"], [/Sciences? des données/i, "data"], [/^Écoles d'ingénieurs/, "insa"], [/Opticien/i, "optique"],
  [/Administration économique et sociale/, "aes"], [/Professorat des [EÉ]coles/i, "prof professeur enseignant maître maîtresse"], [/^Licence · Math/, "maths"], [/^Licence · .*Sciences de la vie/, "svt biologie biologiste"], [/^Licence · .*Physique/, "physique"], [/^Licence · Droit/, "notariat notaire avocat juriste magistrat police"],
  [/^Licence professionnelle/, "licence pro"], [/^Licence · Musicologie/, "musique"], [/^Formations Bac \+ 5 · Architecture$/, "architecte"], [/^DCG|Comptabilité et gestion$/, "comptable compta expert-comptable"], [/^Licence · Psychologie/, "psychologue psy"], [/^BUT · Techniques de commercialisation|Management Commercial Opé|^Licence · Gestion/, "marketing"],
  [/^Licence · ([EÉ]conomie|Gestion)|^BTS.*Banque|^BUT · Gestion des ent/, "finance banque"], [/^Licence · Langues étrangères appliquées/, "traducteur traductrice"], [/action managériale|Gestion de la PME/, "secrétaire"], [/^Licence · Géographie/, "urbanisme urbaniste"], [/^BTS.*Maintenance des véhicules/, "mécanicien"], [/^Licence · /, "double licence"], [/^Sciences Po/, "iep"], [/Assistant de Service Social/i, "assistante sociale"], [/[EÉ]ducateur de Jeunes Enfants/i, "eje éducatrice"], [/^Formations aux métiers du sport/, "bpjeps coach sportif"], [/^Licence · Sciences de l'[ée]ducation/i, "professeur enseignant"]];
const apAlias = (f) => { const t = `${f[0]} · ${f[1].join(" · ")}`; return AP_ALIAS.filter((x) => x[0].test(t)).map((x) => x[1]).join(" "); };
const apCherchable = (f) => { const t = `${f[0]} · ${f[1].join(" · ")}`; return [apNom(f), t, apAlias(f)].join(" "); };
// why a job has no figure, in a few words (the closed list of embauches.py; the job page says it in full)
const AP_SANS = { serie: "aucun chiffre publié", concours: "recrutement surtout par concours, pas de chiffre", courts: "surtout des contrats courts, pas de chiffre",
  champ: "employeurs absents de la source, pas de chiffre", independants: "métier exercé surtout à son compte, pas de chiffre", covid: "comparaison faussée par le Covid, pas de chiffre" };
// five boxes for the seven words of the job page, in the order of the server: « autant ou moins » fills two of them
const AP_CASES = [[0, 0], [1, 1], [1, 2], [2, 2], [2, 3], [3, 3], [4, 4]];
const apChiffre = (e) => Array.isArray(e);
function apEmbauche(e, an) {
  if (!apChiffre(e)) return `Embauches de jeunes\u00a0: ${(typeof e === "string" && Object.prototype.hasOwnProperty.call(AP_SANS, e) && AP_SANS[e]) || "pas de chiffre sûr pour ce métier"}.`;
  const [mots, petite, publics, seuls] = e, dits = Object.values(EMB_MOTS), a = mots[0], z = mots[mots.length - 1];
  const large = AP_CASES[z][1] - AP_CASES[a][0] > 1;      // three boxes or more out of five read as a high score: the words alone
  // two neighbours that share « à peu près autant » are one word; at the end of a range it is said short
  const un = a === z ? a : a === 3 && z === 4 ? 4 : a === 2 && z === 3 ? 2 : -1, court = (i) => ((i === z && a < 2 && i === 2) || (i === a && z > 4 && i === 4) ? dits[3] : dits[i]);
  const txt = un >= 0 ? `<strong>${embMot(Object.keys(EMB_MOTS)[un], esc(an))}</strong>` : `${large ? "très variables selon le poste, " : ""}<strong>de «\u00a0${court(a)}\u00a0» à «\u00a0${court(z)}\u00a0»</strong> qu'en ${esc(an)}${large ? "" : ", selon le poste"}`;
  return `${large ? "" : `<div class="ap-jauge" aria-hidden="true">${[0, 1, 2, 3, 4].map((i) => `<i${i >= AP_CASES[a][0] && i <= AP_CASES[z][1] ? ' class="on"' : ""}></i>`).join("")}</div><div class="ap-ech" aria-hidden="true"><span>moins</span><span>comme en ${esc(an)}</span><span>plus</span></div>`}
    <p class="small">Embauches de jeunes en CDI\u00a0: ${txt}.${publics ? " Embauches du public non comptées." : ""}${seuls ? " Indépendants non comptés." : ""}${petite ? " Chiffre fragile." : ""}</p>`;
}
const apBac = (n) => (n > 0 ? `bac\u00a0+\u00a0${n}` : "le bac");
// `k`: the step it is listed under (null: listed by itself). A job open earlier by another way says so: « après un master », « bac + 2 »
// side by side read as a contradiction
function apMetier(p, id, k = null, plus = "", mot = "", muet = false) {
  const m = p.metiers[id], e = apEmbauche(m[3], p.base), chiffre = apChiffre(m[3]), avant = k !== null && p.niveaux[k] > m[5] && m[1];
  const niveau = !m[1] ? "Niveau non précisé" : avant ? `Aussi accessible dès ${m[5] < 0 ? "un CAP" : apBac(m[5])}, par une autre voie` : `Niveau minimum\u00a0: ${esc(m[1])}`;
  const conc = m[4] >= 2 ? (k !== null && p.cles[k] === "concours" ? "" : ` Concours ouvert ${m[4] === 3 ? "aux licences STAPS" : "à toutes les licences"}, dès la troisième année.`) : m[3] === "concours" ? " Recrutement surtout par concours." : m[4] ? " Accès sur concours." : "";
  return `<li class="ap-m"><a class="ap-t" href="#/metiers/${esc(id)}">${esc(m[0])}</a>
    <p class="small muted">${niveau}.${conc}${chiffre ? "" : muet ? "" : m[3] === "concours" ? " Pas de chiffre d'embauche." : ` ${e}`}</p>${mot ? `<p class="small">${esc(mot)}</p>` : ""}${chiffre ? e : ""}${plus}</li>`;
}
const apIds = (f) => f[4].flatMap((x) => x[1]);
// one step of a diploma, folded; `o`: what the reader opened in this line ({etapes, vus, q})
const apTitre = (p, f, k) => (/^Licence$/.test(f[0]) && p.cles[k] === "licpro" ? "Avec une licence professionnelle, après deux ans de licence" : p.etapes[k]);
const apDebut = (cle) => (/s$/.test(cle) ? AP_SANS_ETUDES : AP_FIRST);      // the jobs open without studies are said short: they are not why one reads the page
function apEtape(p, f, k, ids, o) {
  const besoin = ids.filter((i) => !p.metiers[i][2]), sans = ids.filter((i) => p.metiers[i][2]), n = ids.length, reperes = ids.filter((i) => apChiffre(p.metiers[i][3])).length, muet = n > 1 && !reperes;
  const liste = (l, cle) => {
    const vus = l.length <= apDebut(cle) + 2 ? l.length : o.vus[cle] || apDebut(cle), reste = l.length - vus;
    return `<ul class="ap-l">${l.slice(0, vus).map((i) => apMetier(p, i, k, "", (f[5] || {})[i], muet)).join("")}</ul>${reste > 0 ? `<button type="button" class="btn-sec" data-ap-plus="${cle}">${reste === 1 ? "Voir l'autre métier"
      : reste <= AP_PAGE ? `Voir les ${fmt(reste)} autres métiers` : `Voir ${fmt(AP_PAGE)} métiers de plus, sur ${fmt(reste)}`}</button>` : ""}`;
  };
  return `<details class="ap-e" data-ap-e="${k}"${o.etapes.has(k) ? " open" : ""}><summary><span><h3>${esc(apTitre(p, f, k))}</h3> <span class="small">${fmt(n)} métier${n > 1 ? "s" : ""}${reperes ? `, ${fmt(reperes)} avec un repère d'embauche` : ""}</span></span></summary>${p.cles[k] === "concours" ? `<p class="small">La réussite ouvre un master de deux ans, rémunéré.</p>` : ""}${muet ? `<p class="small muted">Pas de chiffre d'embauche sûr pour ces métiers.</p>` : ""}
    ${besoin.length ? liste(besoin, `${k}`) : ""}${sans.length ? `<p class="small"><strong>Aussi accessibles sans études après le bac</strong></p>${liste(sans, `${k}s`)}` : ""}</details>`;
}
// the word of the field for the jobs that do not hold it: « médecine » showed two jobs, « médecin » thirteen
const AP_METIER_ALIAS = [[/^Médecin|^Chirurgien \/|^Pédiatre|^Psychiatre/, "médecine"], [/^Journaliste/, "journalisme"], [/clientèle banque|^Guichetier|agence bancaire/, "banquier banquière banque"], [/^Psychologue/, "psychologie psy"],
  [/^Vétérinaire/, "véto"], [/^Comptable|^Expert-comptable|^Chef \/ Cheffe comptable|expertise comptable/, "comptabilité compta"]];
const apTitres = (p, i) => `${p.metiers[i][0]} ${p.metiers[i][7] || ""} ${AP_METIER_ALIAS.filter((x) => x[0].test(p.metiers[i][0])).map((x) => x[1]).join(" ")}`;      // its title and the words of its other names
function apEtapes(p, f, o) {
  const q = mfold(o.q);
  if (!q) return f[4].map(([k, ids]) => apEtape(p, f, k, ids, o)).join("");
  const l = f[4].map(([k, ids]) => [k, apTrouve(o.q, ids.map((i) => apTitres(p, i))).map((i) => ids[i])]).filter((x) => x[1].length), tout = { etapes: new Set(l.map((x) => x[0])), vus: o.vus };
  return l.length ? l.map(([k, ids]) => apEtape(p, f, k, ids, tout)).join("") : `<p class="small muted">Aucun métier de ce nom après ce parcours.</p>`;
}
// the order of what a search finds: the diploma that starts by the words, then a school, then any other that has them whole in its name or its
// aliases, then the one that has them in part, then the others; the most formations first
function apOrdre(p, noms, q, l) {
  // singular or plural alike; « (sans le titre d'ingénieur) » is not a course for an engineer
  const un = (t) => mfold(String(t).replace(/\(sans [^)]*\)/g, "")).replace(/([a-z]{3,})[sx]\b/g, "$1"), w = un(q), propres = new Set(apTrouve(q, noms)), dans = (t) => ` ${un(t)} `.includes(` ${w} `);
  const rang = (i) => { const f = p.familles[i], debut = mfold(noms[i].split("\u00a0: ").pop()); return `${debut} `.startsWith(`${mfold(q)} `) ? 5 : !dans(noms[i]) && !dans(apAlias(f)) ? (debut.startsWith(w) ? 2 : propres.has(i) ? 1 : 0) : apType(f[0]) === "ecoles" ? 4 : 3; };
  return [...l].sort((a, b) => rang(b) - rang(a) || p.familles[b][3] - p.familles[a][3] || a - b);
}
// a diploma Onisep links to no job: said, never silently absent
function apVide(f) {
  return /^CPGE|^CUPGE|^CPES|préparatoires/.test(f[0]) ? "Cette classe prépare à des écoles ou à l'université\u00a0: les métiers dépendent des études choisies ensuite."
    : "L'Onisep n'a pas relié ce parcours à ses fiches métiers. Il mène quand même à des métiers\u00a0: posez la question lors d'une journée portes ouvertes.";
}
function apFamille(p, f, o) {
  const n = apIds(f).length, lien = `<p class="small"><a href="${esc(f[2])}">${f[3] > 1 ? `Voir les ${fmt(f[3])} formations` : "Voir la formation"} dans la recherche</a></p>`;
  if (!n) return `<p class="small">${apVide(f)}</p>${lien}`;
  const tout = `${f[0]} · ${f[1].join(", ")}`, mot = AP_MOTS.find((x) => x[0].test(tout)), suite = AP_INGE.test(tout) ? ["ingénieurs", /^Écoles d'ingénieurs.*Bac\s?\+\s?5/] : AP_COMMERCE.test(tout) ? ["commerce", /^Écoles de commerce.*Bac\s?\+\s?5/] : null, ecole = suite && p.familles.find((x) => suite[1].test(`${x[0]} · ${x[1].join(", ")}`) && x[4].length), peu = n <= 3 && f[3] >= 20;
  return `${mot ? `<p class="small">${mot[1]}</p>` : ""}${n > AP_FILTRE ? `<input class="wide" type="search" autocomplete="off" data-ap-filtre aria-label="Chercher un métier dans ce parcours" placeholder="Un métier parmi ${fmt(n)}" value="${esc(o.q)}">` : ""}
    <div class="ap-es">${apEtapes(p, f, o)}</div>${ecole ? `<p class="small">Après ce parcours, on peut aussi demander une école ${suite[0] === "commerce" ? "de commerce" : "d'ingénieurs"}.</p><p class="small"><a href="#/metiers-apres/${esc(apSlug(apNom(ecole)))}">Voir les métiers après une école ${suite[0] === "commerce" ? "de commerce" : "d'ingénieurs"}</a></p>` : ""}<p class="small${peu ? "" : " muted"}">${peu ? "L'Onisep relie très peu de métiers à ce parcours. Il mène aussi à d'autres métiers." : "Liste incomplète\u00a0: ce parcours peut mener à d'autres métiers."}${/^Licence$/.test(f[0]) && !f[4].some(([k]) => p.cles[k] === "concours") ? " Une licence permet aussi de passer les concours de professeur des écoles, de professeur et de CPE (vie scolaire)." : ""}</p>${lien}${o.seul ? "" : `<p class="small"><a href="#/metiers-apres/${esc(apSlug(apNom(f)))}">Ouvrir la page de ce parcours (son adresse se partage)</a></p>`}`;
}
function apLigne(p, f, i, o, cle = i) {
  const ids = apIds(f), n = ids.length, k = ids.filter((x) => apChiffre(p.metiers[x][3])).length;
  return `<details class="ap-f" data-ap-f="${cle}"${o ? " open" : ""}><summary><span><strong>${esc(apNom(f))}</strong>
    <span class="small">${n ? `${fmt(n)} métier${n > 1 ? "s" : ""}, ${!k ? "sans repère d'embauche" : k < n ? `${fmt(k)} avec un repère d'embauche` : `${n > 1 ? "tous " : ""}avec un repère d'embauche`}` : "Aucun métier relié"}</span></span></summary><div class="ap-b">${o ? apFamille(p, f, o) : ""}</div></details>`;
}
// what the search reads: the indexes of the names where every word typed starts a word; a word of up to three letters
// that exists as such is read whole (« pro », « tc »)
function apCherche(q, noms, libre = false) {
  const lu = (x) => mfold(String(x).replace(/\bl\.?\s?as\b/gi, "las")), mots = lu(q).split(" ").filter((w) => w && !["de", "du", "des", "en", "et", "la", "le", "les", "d", "l", "un", "une"].includes(w));
  if (!mots.length) return [];
  const lus = noms.map((n) => lu(n).split(" ")), entier = mots.map((x) => !libre && x.length <= 3 && lus.some((w) => w.includes(x)));
  return lus.map((w, i) => [mots.every((x, j) => (entier[j] ? w.includes(x) : w.some((y) => y.startsWith(x)))), i]).filter((x) => x[0]).map((x) => x[1]);
}
// a short word begins a longer one (« jeu vidéo », « jeux vidéo ») and a plural finds the singular (« avocats »), only when the word as typed finds nothing
function apTrouve(q, noms) {
  const un = String(q).replace(/(\p{L}{3,})[sx](?=\s|$)/gu, "$1");
  for (const [x, libre] of [[q, false], [q, true], [un, false], [un, true]]) { const l = apCherche(x, noms, libre); if (l.length) return l; }
  return [];
}
// the lines of the student's formations, and how many of these formations are on no line
function apMiens(lignes, codes) {
  const vus = new Set(), l = [];
  (lignes || []).forEach((ecarts, i) => {
    let c = 0;
    const ici = ecarts.map((e) => String(c += e)).filter((x) => codes.has(x));
    if (ici.length) l.push(i);
    ici.forEach((x) => vus.add(x));
  });
  return { lignes: l, sans: codes.size - vus.size };
}
// the diplomas that lead to a job, step by step, each one a link to its line
function apFaitPour(p, i, k) {
  const t = `${p.familles[i][0]} · ${p.familles[i][1].join(" · ")}`;
  return p.cles[k] === "sante" ? Number(/Portail Santé/.test(t)) : p.cles[k] === "concours" ? (/Professorat des [EÉ]coles/i.test(t) ? 2 : Number(/Sciences de l'éducation/.test(t))) : 0;
}
function apVoies(p, noms, voies, ouvert, id) {
  const acces = p.metiers[id][6];
  if (!voies || !voies.length) return `<p class="small">${esc(acces || "L'Onisep ne relie aucun parcours de Parcoursup à ce métier. Sa fiche dit comment y accéder.")}</p>`;
  const par = new Map(), mot = (i) => (p.familles[i][5] || {})[id], lien = (i) => `<a href="#/metiers-apres/${esc(apSlug(noms[i]))}">${esc(noms[i])}</a>${mot(i) ? ` <span class="ap-p muted">${esc(mot(i))}</span>` : ""}`;
  voies.forEach(([k, i]) => par.set(k, [...(par.get(k) || []), i]));
  const rang = (k) => (p.cles[k] === "suite" ? p.cles.length : k);      // a change of studies after the usual way: a notary starts by the licence of law
  return `<div class="ap-v">${acces ? `<p class="small">${esc(acces)}</p>` : ""}${[...par].sort((a, b) => rang(a[0]) - rang(b[0])).map(([k, l]) => {
    // the diploma made for the job is never folded behind the alphabet: the health licence, the licence of the primary school teachers
    const tri = [...l].sort((a, b) => apFaitPour(p, b, k) - apFaitPour(p, a, k) || a - b), tete = tri.slice(0, 4), reste = tri.slice(4);
    return `<p class="small"><strong>${k === 0 ? "Parcours qui y mènent directement" : p.cles[k] === "concours" ? "Licences les plus proches de ce concours" : `${esc(p.etapes[k])}, en partant de`}</strong></p><ul class="small">${tete.map((i) => `<li>${lien(i)}</li>`).join("")}</ul>${reste.length
      ? `<details data-ap-v="${esc(id)}:${k}"${ouvert.has(`${id}:${k}`) ? " open" : ""}><summary class="small">et ${fmt(reste.length)} autre${reste.length > 1 ? "s" : ""}</summary><ul class="small">${reste.map((i) => `<li>${lien(i)}</li>`).join("")}</ul></details>` : ""}`;
  }).join("")}</div>`;
}
async function viewMetiersApres(cod = "") {
  const el = $view, marque = `metiers-apres:${cod}`, code = /^\d{1,9}$/.test(cod);
  if (cod && !code && !/^[a-z0-9-]{2,160}$/.test(cod)) return viewIntrouvable();
  el.innerHTML = `<div class="card"><h1>Quels métiers après chaque parcours ?</h1><p class="muted">Chargement…</p></div>`;
  el.dataset.rendered = marque;
  const siens = new Set((code ? [cod] : cod ? [] : [...voeux.get(), ...voeuxApp.get()]).map(String));
  const [p0, c0] = await Promise.all([APRES || api("/api/metiers-apres"), !siens.size ? null : APRES_CODES || api("/api/metiers-apres/codes").then((x) => x.lignes, () => null)]);
  APRES = p0; if (c0) APRES_CODES = c0;
  if (el.dataset.rendered !== marque) return;
  const p = APRES, noms = p.familles.map(apNom), mots = p.familles.map(apCherchable), ids = Object.keys(p.metiers).sort((a, b) => FR_COLL.compare(p.metiers[a][0], p.metiers[b][0]));
  const choisi = cod && !code ? noms.findIndex((n) => apSlug(n) === cod) : -1;
  const perdu = !!cod && !code && choisi < 0;      // a well-formed address whose diploma changed its name
  const miens = apMiens(APRES_CODES, siens), titres = ids.map((i) => apTitres(p, i));
  // back from a job page: the same lines open, the same search. A new visit starts afresh
  const retour = !!(AP_ETATS[cod] && history.state && history.state.ap);
  const st = AP_ETATS[cod] = retour ? AP_ETATS[cod] : { mode: "parcours", q: "", type: "", n: AP_LIGNES, lignes: {}, voies: new Set() };
  if (perdu && !retour && apTrouve(cod.replace(/-/g, " "), mots).length) st.q = cod.replace(/-/g, " ");
  const seul = choisi >= 0 ? choisi : code && miens.lignes.length === 1 ? miens.lignes[0] : -1;      // the diploma of the address, shown first
  try { history.replaceState({ ...(history.state || {}), ap: 1 }, ""); } catch (e) { /* ignore */ }
  const voulu = AP_VERS; AP_VERS = "";
  const neuve = (i) => {
    const e = p.familles[i][4], x = (i === seul && e.find((y) => y[1].includes(voulu))) || e[0], n = x ? x[1].indexOf(voulu) + 1 : 0;      // far enough in the list for this job to be seen
    return { etapes: new Set(x ? [x[0]] : []), vus: n > AP_SANS_ETUDES ? { [x[0]]: Math.max(n, AP_FIRST), [`${x[0]}s`]: n } : {}, q: "", seul: i === choisi };
  };
  if (!retour && seul >= 0) st.lignes.c = neuve(seul);
  const vers = {};                                                     // job -> [step, diploma] of every way to it
  p.familles.forEach((f, i) => f[4].forEach(([k, l]) => l.forEach((m) => (vers[m] = vers[m] || []).push([k, i]))));
  el.innerHTML = `${explorerViews("metiers")}<div class="card" id="ap"><h1${choisi >= 0 ? ` data-title="${esc(`Métiers après ${noms[choisi].replace("\u00a0:", "")}`)}"` : ""}>Quels métiers après chaque parcours ?${choisi >= 0 ? `<span class="sr-only"> Parcours choisi\u00a0: ${esc(noms[choisi])}</span>` : ""}</h1>
    <p class="small">Voyez où mène un parcours, ou quels parcours mènent à un métier. Pour certains métiers, un repère compare les embauches de jeunes à celles de ${esc(p.base)}. ${estimTag("", false, true)}</p>
    ${seul >= 0 ? `<div id="ap-seul"><h2>${code ? "Le parcours de cette formation" : "Le parcours choisi"}</h2>${apLigne(p, p.familles[seul], seul, st.lignes.c, "c")}</div><h2>Chercher un autre parcours ou un métier</h2>` : ""}${perdu ? `<p>Ce parcours a changé d'adresse, ou n'existe pas. Cherchez son nom ci-dessous.</p>` : ""}
    <div class="ap-modes" role="group" aria-label="Point de départ"><button type="button" data-ap-mode="parcours" aria-pressed="true">Par parcours</button>
      <button type="button" data-ap-mode="metier" aria-pressed="false">Par métier</button></div>
    <input id="ap-q" class="wide" type="search" autocomplete="off">
    <div class="obs-pills mt-pills" id="ap-types" role="group" aria-label="Type de parcours">${AP_TYPES.map(([k, l]) => `<button type="button" data-ap-type="${k}" aria-pressed="false">${l}</button>`).join("")}</div>
    <p class="sr-only" role="status" id="ap-dit"></p><div id="ap-out"></div>
    <p class="small muted" id="ap-groupe">Le repère d'embauche vaut pour un groupe de métiers proches\u00a0: tous les juristes, par exemple, ont le même.</p>
    <details class="more-card"><summary>Comment lire ces repères ?</summary>
      <p class="small">Nous comparons les embauches en CDI des 21-29 ans, sur les douze mois jusqu'à ${robMois(p.mois)}, à celles de ${esc(p.base)}. La case du milieu veut dire «\u00a0à peu près autant\u00a0». À gauche, moins d'embauches\u00a0; à droite, plus.</p>
      <p class="small">«\u00a0À peu près autant\u00a0»\u00a0: 10\u00a0% d'écart au plus. «\u00a0Nettement\u00a0»\u00a0: 30\u00a0% ou plus.</p>
      <p class="small">«\u00a0À peu près autant, ou moins\u00a0» (ou plus)\u00a0: le résultat dépend des mois de ${esc(p.base)} que l'on compte. La source lisse ses courbes\u00a0: la chute de 2020 déborde sur la fin de ${esc(p.base)}.</p>
      <p class="small">Seuls les salariés du privé sont comptés, hors agriculture, intérim et particuliers employeurs. Les fonctionnaires et les indépendants n'y sont pas. Ce sont des faits passés, pas une prévision ni des chances d'embauche.</p>
      <p class="small">Les métiers et les parcours viennent de l'Onisep. Des relectures par IA ont corrigé des liens manquants ou trompeurs. Les métiers sont rangés par nom, jamais par niveau d'embauche.</p>
      <p class="small">Sources\u00a0: <a href="https://heclift.github.io/website/ai-trackers/metiers-exposes/" target="_blank" rel="noopener">LIFT, HEC Paris ↗</a> d'après la Dares (CC BY 4.0), estimation SupCompass\u00a0; Onisep, Idéo (licence ODbL). <a href="#/info/robustesse-technique/embauches">Comment ce chiffre est calculé</a></p></details></div>`;
  const page = el.querySelector("#ap"), box = el.querySelector("#ap-out"), input = el.querySelector("#ap-q"), types = el.querySelector("#ap-types"), dit = el.querySelector("#ap-dit");
  let pause = 0;
  const annonce = (t) => { clearTimeout(pause); pause = setTimeout(() => { dit.textContent = t; }, 400); };      // once, when the typing stops
  const suite = (reste, quoi) => (reste > 0 ? `<button type="button" class="btn-sec" data-ap-suite>Voir plus de ${quoi} (${fmt(reste)})</button>` : "");
  const lignes = (l) => l.slice(0, st.n).map((i) => apLigne(p, p.familles[i], i, st.lignes[i])).join("") + suite(l.length - st.n, "parcours");
  const voirMetiers = (n) => `<button type="button" class="btn-sec" data-ap-metiers>Voir ${n > 1 ? `les ${fmt(n)} métiers trouvés` : "le métier trouvé"} avec ce mot</button>`;
  const cherches = () => {
    let l = p.familles.map((_, i) => i);
    if (mfold(st.q)) l = apOrdre(p, noms, st.q, apTrouve(st.q, mots));
    if (st.type) l = l.filter((i) => apType(p.familles[i][0]) === st.type);
    if (!mfold(st.q)) l.sort((a, b) => FR_COLL.compare(noms[a], noms[b]));
    if (st.type === "licence" && !mfold(st.q)) l.sort((a, b) => /^Double/.test(p.familles[a][0]) - /^Double/.test(p.familles[b][0]) || a - b);      // the ordinary licences first
    return l;
  };
  const parcours = () => {
    const q = !!mfold(st.q);
    if (!q && !st.type) {
      if (seul >= 0) return `<p class="small">Tapez un nom, ou choisissez un type de parcours ci-dessus.</p>`;
      const l = [...miens.lignes].sort((a, b) => !p.familles[a][4].length - !p.familles[b][4].length || a - b), m = l.slice(0, st.tous ? l.length : AP_VOEUX);
      if (l.length === 1 && !st.vu) { st.vu = 1; st.lignes[l[0]] = st.lignes[l[0]] || neuve(l[0]); }
      const rate = siens.size > 0 && !APRES_CODES;
      const manque = !code && APRES_CODES && miens.sans ? `<p class="small">${miens.sans > 1 ? `${fmt(miens.sans)} formations de vos vœux ne sont` : "Une formation de vos vœux n'est"} pas dans cette page.</p>` : "";
      return m.length ? `<h2>${code ? "Le parcours de cette formation" : "Les parcours de vos vœux"}</h2>${m.map((i) => apLigne(p, p.familles[i], i, st.lignes[i])).join("")}${l.length > m.length
        ? `<button type="button" class="btn-sec" data-ap-tous>Voir les ${fmt(l.length)} parcours de vos vœux</button>` : ""}${manque}`
        : `${manque}<p class="small">${rate ? `${code ? "Le parcours de cette formation n'a pas pu être chargé" : "Les parcours de vos vœux n'ont pas pu être chargés"}. Rechargez la page, ou cherchez ici. ` : code ? "Nous ne relions pas cette formation à des métiers. " : ""}Tapez un nom, ou choisissez un type de parcours ci-dessus.</p>`;
    }
    const aussi = q ? apTrouve(st.q, titres).length : 0;
    const tous = cherches(), pleins = tous.filter((i) => p.familles[i][4].length), l = q ? [...pleins, ...tous.filter((i) => !p.familles[i][4].length)] : pleins, vides = tous.length - l.length;
    if (l.length) {
      if (q && l.length === 1 && !(l[0] in st.lignes)) st.lignes[l[0]] = neuve(l[0]);
      annonce(`${fmt(l.length)} parcours`);
      return `<h2>${fmt(l.length)} parcours</h2>${aussi ? voirMetiers(aussi) : ""}${lignes(l)}${vides ? `<p class="small">L'Onisep ne relie aucun métier à ${vides > 1 ? `${fmt(vides)} autres parcours` : "un autre parcours"} de ce type.</p>` : ""}`;
    }
    const ailleurs = st.type ? apTrouve(st.q, mots).length : 0;
    annonce("Aucun parcours trouvé");
    return `<p class="muted">${aussi && !ailleurs ? "Aucun parcours ne porte ce nom, mais des métiers oui." : `Aucun parcours trouvé${st.type ? " dans ce type" : ""}. ${ailleurs ? "" : mfold(st.q).includes(" ") ? "Essayez un seul mot, ou le nom d'une matière." : "Essayez le nom d'une matière ou d'un diplôme, ou vérifiez l'orthographe."}`}</p>${ailleurs ? `<button type="button" class="btn-sec" data-ap-type="${esc(st.type)}">Chercher dans tous les parcours (${fmt(ailleurs)})</button>` : ""}${aussi
      ? voirMetiers(aussi) : `<p class="small"><a href="#/metiers" data-ap-tout>Vous cherchez un métier ? Chercher parmi tous les métiers</a></p>`}`;
  };
  const metiers = () => {
    if (!mfold(st.q)) return `<p class="small">Tapez le nom d'un métier.</p><p class="small"><a href="#/metiers">Pas d'idée précise ? Parcourir tous les métiers</a></p>`;
    const t = new Set(apTrouve(st.q, ids.map((i) => p.metiers[i][0]))), tous = apTrouve(st.q, titres), propres = tous.filter((i) => t.has(i)).map((i) => ids[i]);
    const l = [...propres, ...tous.filter((i) => !t.has(i)).map((i) => ids[i])], par = l.length ? 0 : apTrouve(st.q, mots).length, n = propres.length;
    const cartes = (x) => (x.length ? `<ul class="ap-l">${x.map((m) => apMetier(p, m, null, apVoies(p, noms, vers[m], st.voies, m))).join("")}</ul>` : "");
    annonce(l.length ? `${fmt(l.length)} métier${l.length > 1 ? "s" : ""}` : "Aucun métier trouvé");
    return l.length ? `<h2>${fmt(l.length)} métier${l.length > 1 ? "s" : ""}</h2><p class="small">Listes incomplètes\u00a0: d'autres parcours peuvent mener à ${l.length > 1 ? "ces métiers" : "ce métier"}.</p>${cartes(l.slice(0, Math.min(n, st.n)))}${l.length > n && st.n > n ? `<p class="small">${n ? "D'autres métiers proches de ce mot" : "Métiers proches de ce mot"}\u00a0:</p>${cartes(l.slice(n, st.n))}` : ""}${suite(l.length - st.n, "métiers")}`
      : (par ? `<p class="muted">Aucun métier trouvé avec ce mot, mais des parcours oui.</p><button type="button" class="btn-sec" data-ap-parcours>Voir ${par > 1 ? `les ${fmt(par)} parcours trouvés` : "le parcours trouvé"} avec ce mot</button>`
        : `<p class="muted">Aucun métier trouvé avec ce mot. Vérifiez l'orthographe, ou essayez un mot plus court.</p><p class="small">Cette page montre surtout les métiers qui demandent des études après le bac.</p><p class="small"><a href="#/metiers" data-ap-tout>Chercher parmi tous les métiers</a></p>`);
  };
  const dessine = () => {
    const par = st.mode === "parcours";
    clearTimeout(pause);
    dit.textContent = "";
    input.placeholder = par ? "Ex. droit, BTS informatique…" : "Ex. infirmière, architecte…";
    input.setAttribute("aria-label", par ? "Parcours recherché" : "Métier recherché");
    types.hidden = !par || (!!mfold(st.q) && !st.type);
    el.querySelectorAll("[data-ap-mode]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.apMode === st.mode)));
    types.querySelectorAll("[data-ap-type]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.apType === st.type)));
    box.innerHTML = par ? parcours() : metiers();
    groupe();
  };
  const groupe = () => { page.querySelector("#ap-groupe").hidden = !page.querySelector(".ap-jauge"); };      // what a mark covers: said once one is on the page
  const ligneDe = (x) => { const d = x.closest(".ap-f"), c = d.dataset.apF; return [c === "c" ? seul : Number(c), st.lignes[c], d]; };
  input.value = st.q;
  input.oninput = () => { st.q = input.value; st.n = AP_LIGNES; dessine(); };
  page.addEventListener("input", (ev) => {
    if (!ev.target.matches("[data-ap-filtre]")) return;
    const [i, o, d] = ligneDe(ev.target);
    o.q = ev.target.value;
    d.querySelector(".ap-es").innerHTML = apEtapes(p, p.familles[i], o);
    const k = d.querySelectorAll(".ap-m").length;
    annonce(!mfold(o.q) ? "" : k ? `${fmt(k)} métier${k > 1 ? "s" : ""}` : "Aucun métier de ce nom");
  });
  page.addEventListener("click", (ev) => {
    const ici = ev.target.closest('a[href^="#/metiers-apres/"]'), de = ici && ici.closest(".ap-m");
    AP_VERS = de ? de.querySelector(".ap-t").getAttribute("href").split("/").pop() : "";
    if (ici && seul >= 0 && ici.getAttribute("href") === location.hash) {      // the diploma already shown above: the address does not change, the page goes up to it
      ev.preventDefault();
      const d = page.querySelector("#ap-seul .ap-f"), s = d.querySelector("summary");
      AP_VERS = "";
      d.open = true; s.scrollIntoView({ block: "center" }); s.focus({ preventScroll: true });
      return;
    }
    if (ev.target.closest("[data-ap-tout]")) { mtSession("metierQ", st.q); mtSession("metierInt", ""); mtSession("metierNiv", ""); }      // the word typed follows, in this tab only
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.apMode) { st.mode = b.dataset.apMode; st.type = ""; st.n = AP_LIGNES; dessine(); }
    else if (b.dataset.apType) { const ici = box.contains(b); st.type = st.type === b.dataset.apType ? "" : b.dataset.apType; st.n = AP_LIGNES; dessine(); if (ici) (box.querySelector(".ap-f > summary") || input).focus(); }
    else if (b.hasAttribute("data-ap-metiers") || b.hasAttribute("data-ap-parcours")) { st.mode = b.hasAttribute("data-ap-metiers") ? "metier" : "parcours"; st.type = ""; st.n = AP_LIGNES; dessine(); input.focus(); }
    else if (b.hasAttribute("data-ap-tous")) { st.tous = 1; dessine(); const x = box.querySelectorAll(".ap-f > summary")[AP_VOEUX]; if (x) x.focus(); }
    else if (b.hasAttribute("data-ap-suite")) { const n = st.n; st.n += AP_LIGNES; dessine(); const x = box.querySelectorAll(st.mode === "parcours" ? ".ap-f > summary" : ".ap-m > .ap-t")[n]; if (x) x.focus(); }
    else if (b.dataset.apPlus) {
      const [i, o, d] = ligneDe(b), cle = b.dataset.apPlus, n = o.vus[cle] || apDebut(cle), ul = [...d.querySelectorAll("[data-ap-plus]")].indexOf(b);
      const place = [...d.querySelectorAll(".ap-l")].indexOf(b.previousElementSibling);
      o.vus[cle] = n + AP_PAGE;
      if (ul >= 0) { d.querySelector(".ap-es").innerHTML = apEtapes(p, p.familles[i], o); const x = d.querySelectorAll(".ap-l")[place].children[n]; if (x) x.querySelector("a").focus(); }
    }
  });
  // a diploma's jobs are drawn when it is opened (276 jobs after an engineering school); what is open is kept for the return
  page.addEventListener("toggle", (ev) => {
    const d = ev.target;
    if (!d.isConnected || !d.matches) return;
    if (d.matches(".ap-f")) {
      const c = d.dataset.apF, [i] = ligneDe(d), b = d.querySelector(".ap-b");
      if (!d.open) { delete st.lignes[c]; b.innerHTML = ""; return; }
      if (st.lignes[c] && b.firstElementChild) return;
      st.lignes[c] = st.lignes[c] || { ...neuve(i), seul: c === "c" && choisi >= 0 };
      b.innerHTML = apFamille(p, p.familles[i], st.lignes[c]);
      groupe();
    } else if (d.matches(".ap-e")) {
      const [, o] = ligneDe(d), k = Number(d.dataset.apE);
      if (o && !mfold(o.q)) o.etapes[d.open ? "add" : "delete"](k);
    } else if (d.dataset.apV) st.voies[d.open ? "add" : "delete"](d.dataset.apV);
  }, true);
  dessine();
}
