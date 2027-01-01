// ---- Sprint 11: "Mes vœux" (the list read for the CURRENT profile) ----------
// sprint 20: the student's row of each vœu's report (bac techno and pro), with its source; never a chance
// R9: ONE rendering of the figure for the student's doublette (Mes vœux and the map's list read the same voeux.figures answer)
// « Vos deux spécialités »: ONE picker (sprint A4: the search card shows the same figure big, Mes vœux in its cell), the
// formation's own report line (its counts), else similar formations, else the national group's estimate for the formation
// audit 11, PR 4 (Léa, 8490: « Vos deux spécialités 27,1 % » over a line pooling every pair the report does not detail): the figure is titled for what it is
function dblParts(v) {
  // audit 8 third pass (D1): the figure the zone reads (zoneRatePick's order, inlined so this helper keeps its own
  // dependencies), never a weaker line or an estimate beside it
  const off = v.taux_acces_ens, L = v.rapport, B = v.rapport_bac;
  const dit = (t) => (t === 0 ? "aucune proposition" : pct1(t));      // the formation page's words for a zero (profileRateTile), never « 0 % » in big
  const pick = L && ligneForte(L) && L.recoupe !== false ? "ligne" : v.fiche && Number.isFinite(v.fiche.taux) ? "fiche"
    : B && isNum(B.taux) && (isNum(B.n) ? B.n : B.confirmes || 0) >= DBL_SEUIL ? "rapport_bac" : "taux";
  if (pick === "ligne") return { v: dit(v.rapport.taux), kind: "publie", ...(v.rapport.source === "autres" ? { titre: "Paires peu fréquentes, dont la vôtre" } : {}), src: `<div class="estim">${isNum(v.rapport.en_position) && isNum(v.rapport.confirmes) ? `${fmt(v.rapport.en_position)} candidat${Number(v.rapport.en_position) > 1 ? "s" : ""} sur ${fmt(v.rapport.confirmes)} classés assez haut pour recevoir une proposition · ` : ""}rapport public ${esc(v.rapport.session)}${v.rapport.source === "autres" ? ", autres paires de spécialités" : ""}${v.rapport.recoupe === false ? `, pas encore recoupé avec les chiffres de ${esc(v.rapport.session)}` : ""}</div>` };
  if (pick === "fiche") return { v: ficheTxt(v.fiche), kind: "publie", source: "fiche", src: `<div class="estim">${ficheSrc(v.fiche, "bg")}</div>` };
  if (pick === "rapport_bac") return { v: dit(v.rapport_bac.taux), kind: "publie", source: "rapport_bac", src: `<div class="estim">publié · rapport du jury${v.rapport_bac.session || v.bg_table ? ` ${esc(v.rapport_bac.session || v.bg_table)}` : ""} · tous les candidats de votre bac${isNum(v.rapport_bac.n) ? ` (${fmt(v.rapport_bac.n)} confirmés)` : ""}</div>` };
  // sprint 1 of January 2027 (audit 13, speed M1): no figure for the profile = the all-candidates rate of the newest campaign, dated
  // (`taux_suivant`, the figure the next column and the zone read), the ministry's own beside it with its year (`v.an`, the page's
  // official campaign, when the caller knows it); the words on few candidates are suivPeu's, inlined (this helper keeps its own
  // dependencies)
  const sv = v.taux_suivant && isNum(v.taux_suivant.taux) ? v.taux_suivant : null, session = v.an || null;
  const none = "pas de chiffre publié pour vos deux spécialités ni pour le bac général";
  if (sv) {
    const court = `tous candidats${isNum(off) && session ? ` · officiel ${esc(session)} : ${fmt(off, 1)}\u00a0%${sv.taux > off ? ", lu par votre zone" : ""}` : ""} · ${none}${isNum(sv.peu) ? ` · ${fmt(sv.peu)} candidat${sv.peu > 1 ? "s" : ""} seulement : chiffre fragile` : ""}`;
    return { v: dit(sv.taux), kind: "officiel", source: "officiel", suiv: true, session: sv.session, tete: `Taux d'accès ${esc(sv.session)}`,
      court: `<div class="estim">${court}</div>`, src: `<div class="estim">campagne ${esc(sv.session)}, ${court}</div>` };
  }
  if (!isNum(off)) return null;
  if (session) return { v: dit(off), kind: "officiel", source: "officiel", tete: `Taux d'accès officiel ${esc(session)}`, src: `<div class="estim">taux d'accès officiel ${esc(session)} de la formation, tous candidats : ${none}</div>` };
  return { v: dit(off), kind: "officiel", source: "officiel", src: '<div class="estim">taux d\'accès officiel de la formation, tous candidats : pas de chiffre publié pour vos deux spécialités ni pour le bac général</div>' };
}
function dblFigure(v) {
  const p = dblParts(v);
  return p ? `${p.v}${p.titre ? `<div class="small">${p.titre}</div>` : ""}${p.src}` : "—";
}
// ... and of the student's line in the report for bac techno / pro
function voieFigure(r, prof) {
  return r ? `${r.taux === 0 ? "aucune proposition" : pct1(r.taux)}<div class="estim">${fmt(r.en_position)} candidat${Number(r.en_position) > 1 ? "s" : ""} sur ${fmt(r.confirmes)} classés assez haut pour recevoir une proposition · rapport public ${esc(r.session)} de la formation${r.source === "autres" ? `, candidats « ${esc(rpLabel(r.libelle, prof && prof.serie))} »` : ""}${r.recoupe === false ? `, pas encore recoupé avec les chiffres de ${esc(r.session)}` : ""}</div>` : prof.voie ? '<span class="muted small">pas de ligne publiée</span>' : '<a class="small" href="#/profil">indiquez votre série</a>';
}
// lot 1, PR 11: ONE figure for the student's bac in Mes vœux: the report's line (published), else the estimated access the zone
// reads (taux d'accès officiel x the series' proposal ratio), said; never both side by side (the audit's 34 % beside 31,2 %)
function vxVoieFigure(v, prof) {
  if (v.status !== "ok" && v.status !== "nouvelle") return "—";
  // audit 8 third pass (D1): the figure the zone reads (zoneRatePick): the own line from DBL_SEUIL, else the fiche, else the
  // report's total from DBL_SEUIL, else the estimate; the « Autres » line and weaker lines stay in the formation page's detail
  const pick = zoneRatePick(prof.serie, v.rapport, v.fiche, v.rapport_bac);
  if (pick === "ligne") return voieFigure(v.rapport, prof);
  if (pick === "fiche") return `${ficheTxt(v.fiche)}<div class="estim">${ficheSrc(v.fiche, prof.serie)}</div>`;
  if (pick === "rapport_bac") return `${v.rapport_bac.taux === 0 ? "aucune proposition" : pct1(v.rapport_bac.taux)}<div class="estim">publié · rapport du jury${v.rapport_bac.session ? ` ${esc(v.rapport_bac.session)}` : ""} · tous les candidats de votre bac${isNum(v.rapport_bac.n) ? ` (${fmt(v.rapport_bac.n)} confirmés)` : ""}</div>`;
  if (!isNum(v.taux_acces_ens)) return `<span class="muted small">${ESTIM_SANS}</span>`;
  if (v.zero_publie) return `aucune proposition<div class="muted small">${esc(zeroPublieTxt(v.zero_publie.candidats, v.zero_publie.session, v.zero_publie))}</div>`;
  return `<span class="muted small">${ESTIM_SANS}</span>${estimTag(`${pct1(v.taux_acces_ens)}${v.rate_fragile ? " · peu de candidats de votre bac" : ""}${zoneEstimee(v, v.zone) ? " · votre zone est lue sur ce chiffre" : ""}`, true)}`;
}
// audit 11, PR 6 (pedagogy M3): for a bac techno or pro a green sécurité in licence said nothing of what follows. The ministry's own
// national share, quoted with its cohort; no zone changes
const licencePhrase = (r, serie) => (r && isNum(r.taux) && ["bt", "bp"].includes(serie) ? `En France, ${pct1(r.taux)} des bacheliers ${serie === "bp" ? "professionnels" : "technologiques"} entrés en licence en ${esc(r.cohorte)} l'ont obtenue en 3 ou 4 ans` : "");
const licenceNote = (r, serie) => (licencePhrase(r, serie) ? `<div class="info small lic-note">Être admis en licence n'est pas la réussir. ${licencePhrase(r, serie)} (ministère de l'Enseignement supérieur). Demandez si la licence propose un accompagnement (« oui, si »), et comparez avec un BTS ou un BUT.</div>` : "");
const licenceDe = (vs) => (vs || []).some((v) => ["Licence", "Licence_Las"].includes(v.fili) || (v.status === "nouvelle" && /^(Double )?licence(?! pro)/i.test(v.formation || "")));
// owner, 2026-12-30: every solid sécurité of a bac techno or pro is a licence: « solide » describes the entry, said right under the count and in
// place of the note above. The solid ones are the reading's own (solides_codes, voeux.read_list and readList), never read again here
function licencesSeules(L, vs) {
  const codes = (L && L.solides_codes) || [];
  return codes.length && codes.every((c) => licenceDe((vs || []).filter((v) => v.cod_aff_form === c))) ? codes.length : 0;
}
function licenceSeuleTxt(L, vs, r, serie) {
  const n = licencesSeules(L, vs), fait = licencePhrase(r, serie);
  return n && fait ? `${n > 1 ? `Vos ${fmt(n)} sécurités solides sont toutes des licences` : "Votre seule sécurité solide est une licence"}. «\u00a0Solide\u00a0» décrit l'entrée, pas la réussite. ${fait} (ministère de l'Enseignement supérieur). Si possible, ajoutez aussi un vœu de sécurité en BTS${serie === "bt" ? " ou en BUT" : ""}. Demandez si ${n > 1 ? "ces licences proposent" : "la licence propose"} un accompagnement (« oui, si »).` : "";
}
function vxVoieCell(v, prof) {
  return `<td class="num" data-label="Pour votre bac">${vxVoieFigure(v, prof)}</td>`;
}
// lot 1, PR 11: « Admis sous votre moyenne » / « Admis avec votre mention ou moins » in Mes vœux = the search card's figure
// (cartePosFigure over the same reading: the average's position range, else the mention share), never another range
function vxPos(v, withAverage) {
  if (withAverage) {
    const p = v.position_moyenne;
    return p ? { lo: Math.min(p.normale, p.uniforme), hi: Math.max(p.normale, p.uniforme), moyenne: true, serie: !!p.serie, n: p.n, bornes: p.serie ? p.bornes || null : null } : null;
  }
  if (v.bounds) return { lo: v.bounds[0], hi: v.bounds[1], serie: true, moyenne: false };
  return isNum(v.position) ? { lo: v.position, hi: v.position, serie: false, moyenne: false } : null;
}
// primary (sprint Q5): the formation page's one main action is adding the formation to Mes vœux
function voeuButton(cod, primary, nom) {
  const inV = voeux.has(cod), full = !inV && voeux.get().length >= voeux.MAX;
  return `<button type="button" data-voeu="${esc(cod)}"${primary && !inV && !full ? ' class="primary"' : ""} ${full ? `disabled title="${voeux.MAX} formations au maximum dans cette liste"` : ""}${nom ? ` data-nom="${esc(nom)}"` : ""}>${inV ? "Retirer de mes vœux" : full ? "Mes vœux : liste pleine" : "Ajouter à mes vœux"}${nom ? `<span class="sr-only"> : ${esc(nom)}</span>` : ""}</button>`;
}
function bindVoeuButton(after) {
  $view.querySelectorAll("[data-voeu]").forEach((el) => {
    el.onclick = () => voeuAction(el.dataset.voeu, after, [`[data-voeu="${el.dataset.voeu}"]`, "h1"]);
  });
}
// messages: one fixed rule each, read from the server's counts (voeux.read_list); never a combined chance
// the net's sentence says what the tiles show: the ones displayed « Vœu de sécurité », the fee-charging ones, the ones left out
function filetTxt(L, vx) {
  const codes = L.filets_codes || [], n = L.filets, les = (vx || []).filter((v) => codes.includes(v.cod_aff_form));
  const sec = les.filter((v) => v.zone === "securite").length, pay = les.filter((v) => v.paid === true || v.payant === true).length;
  const hors = (L.zones.ouvert || 0) - (n - sec), un = n === 1;
  const dont = [sec ? `${un ? "affichée" : `${fmt(sec)} affichée${sec > 1 ? "s" : ""}`} « Vœu de sécurité »` : "", pay ? `${un ? "" : `${fmt(pay)} `}dans un établissement privé payant` : ""].filter(Boolean).join(", ");
  return `Pas de vœu de sécurité solide, mais ${fmt(n)} licence${un ? "" : "s"} à l'accès très ouvert ${un ? "sert" : "servent"} de filet.${dont ? ` ${un ? "Elle est" : "Parmi elles :"} ${dont}.` : ""}${hors > 0 && vx ? ` ${hors > 1 ? `${fmt(hors)} autres ne comptent pas : c'est écrit à côté de leur` : "Une autre ne compte pas : c'est écrit à côté de sa"} zone.` : ""} Cela décrit l'entrée, pas la réussite en première année : parlez-en avec votre professeur principal.`;
}
// a marked licence that is no net says so on its own row; read without the académie (a shared list), a licence that could carry the marker does
const ouvertSiSecteur = (v) => !!(v && v.lec && v.lec.ouv && !v.lec.chez && ["cible", "ambitieux", "hors_profil"].includes(v.zone));
// a sécurité that is a net for the student only by its secteur: no net can be read here
const filetSiSecteur = (v) => !!(v && v.serie === "bg" && v.zone === "securite" && v.uncertain && v.lec && v.lec.ouv && v.lec.bac && !v.lec.chez && !v.lec.une && !v.small_cohort && !v.absente_carte);
const filetTag = (v, L, sansAcad) => v && v.zone === "ouvert" && !(L.filets_codes || []).includes(v.cod_aff_form) ? '<div class="small muted zs-line">Ne compte pas comme filet de sécurité</div>'
  : sansAcad && ouvertSiSecteur(v) ? '<div class="small muted zs-line">« Accès très ouvert » si l\'élève vit dans ce secteur</div>'
  : sansAcad && filetSiSecteur(v) ? '<div class="small muted zs-line">Peut servir de filet si l\'élève vit dans ce secteur</div>' : "";
// under « aucun vœu de sécurité solide »: why the open licences of the list do not answer it
function ouvertPasFilet(L, vx, ce) {
  const n = L.zones.ouvert || 0, s = ((vx || []).find((v) => v.zone === "ouvert") || {}).serie;
  if (!n) return "";
  return s === "bt" || s === "bp" ? ` Pour ${ce ? "ce" : "votre"} bac, l'accès très ouvert d'une licence ne suffit pas comme filet de sécurité.`
    : ` ${n > 1 ? `Les ${fmt(n)} licences à l'accès très ouvert ne comptent pas comme filet${ce ? "" : " : « Pourquoi cette zone ? » en donne la raison"}` : `La licence à l'accès très ouvert ne compte pas comme filet${ce ? "" : " : « Pourquoi cette zone ? » en donne la raison"}`}.`;
}
// the marker needs the student's académie: a licence that could carry it says what is missing (never read as a promise)
function vxSansAcad(vx, p) {
  const n = p && p.academie ? 0 : vx.filter((v) => v.lec && v.lec.ouv && ["cible", "ambitieux", "hors_profil"].includes(v.zone)).length;
  return n ? `<p class="small vx-acad">Pour ${n > 1 ? `${fmt(n)} licences` : "une licence"} de votre liste, la zone dépend aussi de votre académie. <a href="#/profil">Indiquez-la dans « Mon profil »</a>.</p>` : "";
}
const VX_MSG = {
  aucune_securite: "Aucun vœu de sécurité solide dans votre liste. Ajoutez au moins une formation plus sûre, et parlez-en à votre professeur principal.",
  majorite_ambitieuse: "Plus de la moitié des vœux situés sont ambitieux ou hors-profil.",
  get hors_profil() { return `Au moins un vœu est hors-profil : moins de 2 % des admis ${yearsSpan()} avaient votre mention ou moins.`; },
  non_ouvert: "Au moins un vœu n'est pas ouvert à votre série (groupes d'appel, ou presque aucun admis de votre série) : vérifiez la fiche Parcoursup.",
  hors_carte: "Un ou plusieurs vœux sont absents de la carte des formations Parcoursup : ils n'ont pas de zone et ne sont comptés dans aucune. Vérifiez-les sur Parcoursup avant de compter dessus.",
  non_situe: "Certains vœux ne peuvent pas être situés pour votre profil (trop peu de candidats de votre série, formation non rattachée à une filière, ou absente de la dernière campagne).",
  aucune_cible: "Aucun vœu cible pour l'instant.",
  nouvelle: "Votre liste compte au moins une formation sans chiffres du ministère : elle n'a pas de zone et ne compte pas comme un vœu de sécurité. Lisez sa fiche Parcoursup.",
  une_seule_securite: "Un seul vœu de sécurité solide : visez-en au moins deux. Un taux d'accès peut baisser d'une campagne à l'autre.",
  equilibree: "Votre liste combine des vœux de sécurité et des vœux cibles ou ambitieux.",
  aucune_securite_large: `Aucun de vos vœux de sécurité n'est une « sécurité large ». Pour un vœu de secours très solide, ajoutez une formation au taux d'accès d'au moins ${ZONE_RULES.large_access} % où la plupart des admis avaient votre niveau ou moins.`,
};
const VX_PLANB = ["ambitieux", "hors_profil", "cible"];
// owner, 2026-12-29 (audit 14: every message asked for more safety, none said that aiming high costs nothing once the net is there):
// said only with a solid sécurité and vœux left (two at least while a second sécurité is still advised), never to a list already
// mostly ambitious; Parcoursup ranks no vœu, so one more takes nothing from the others
function plusHautTxt(L, vx) {
  const solides = L.securite_sure || 0, reste = VOEUX_PARCOURSUP_MAX - vxCompte(vx);
  if (!solides || reste < (solides > 1 ? 1 : 2) || (L.messages || []).some((m) => m.code === "majorite_ambitieuse")) return "";
  return `Votre liste a ${solides > 1 ? `${fmt(solides)} sécurités solides` : "une sécurité solide"}. Il vous reste ${fmt(reste)} vœu${reste > 1 ? "x" : ""} : une formation qui vous attire vraiment, même ambitieuse, ne retire rien aux autres.`;
}
// after the last day to make a vœu (the official calendar's date), nothing is « left »
function plusHautClos(cal, today) {
  const fin = listeDate(cal, "fin_voeux"), el = $view.querySelector("[data-plus-haut]");
  if (el && fin && today > fin) el.remove();
}
// a formation added from the page itself: the page is drawn again, the change is said, and at the keyboard the student stays near the place of the button
function vxAjoute(cod, sels) {
  const avant = voeux.has(cod), seq = routeSeq, y = window.scrollY;      // y before the profile's bar, above the page, is drawn again
  if (!voeux.add(cod)) return false;
  tientPlace(y);
  // another page opened before this one is drawn again: nothing is said over its title
  gardeFocus(viewVoeux().then(() => seq === routeSeq || new Promise(() => {})), auClavier(...sels, "#vx-h", "h1"), listeDit(avant, true, voeux.get().length, "votre liste de vœux"));
  return true;
}
async function viewVoeux() {
  const ids = voeux.get();
  // before the list is read, its vœux cannot be counted; once read, vxLimitesFill says what exceeds the official limits, if anything
  const overTen = `<div data-vx-limites>${ids.length > VOEUX_PARCOURSUP_MAX ? `<p class="info small">Parcoursup accepte ${VOEUX_PARCOURSUP_MAX} vœux. Plusieurs établissements d'un même BTS, d'un même BUT ou d'une même prépa comptent pour un seul vœu.</p>` : ""}</div>`;
  // audit 8 fifth pass (measures M1): without a stored profile, the list is never read for an invented one (it coloured zones
  // and raised « aucune sécurité » for a bac général Maths + SES): the page asks for the profile, as the one-page list does
  if (!store.get("profile", null)) {
    $view.innerHTML = `<div class="card"><h1 data-title="Mes vœux">Mes vœux ${tip("voeux")}</h1>${overTen}<p>${ids.length ? `Votre liste compte ${fmt(ids.length)} formation${ids.length > 1 ? "s" : ""}. ` : "Aucune formation dans votre liste pour l'instant. "}Pour la lire, SupCompass a besoin de votre profil (bac, spécialités ou voie, mention), ou de savoir que vous n'êtes plus en terminale.</p><p><a href="#/profil">Indiquer mon profil</a></p>${voeuxPartage()}</div>${APP_SECTION}${transferCard()}`;
    $view.dataset.rendered = "voeux:noprofile";
    loadAppVoeux("voeux:noprofile");
    bindTransfer();
    return;
  }
  const p = store.get("profile", null);
  const prof = vxProfile(p);                                             // stored profile: never trusted
  if (isReo(prof)) return viewVoeuxReo(ids, prof, overTen);                      // sprint 21: no zone, no Plan B, no "Compléter"
  const { serie, mention } = prof;
  const who = `${{ bg: "bac général", bt: "bac technologique", bp: "bac professionnel" }[serie]}${serie === "bg" ? (p.spe1 && p.spe2 ? ` ${esc(speName(p.spe1))} + ${esc(speName(p.spe2))}` : "") : prof.voie_label ? `, ${esc(prof.voie_label)}` : ""}, ${mentionWords(p)}${p.academie ? `, académie ${acadDe(p.academie)}` : ""}`;
  // owner, 2026-12-13 (option A): on a phone the three tools fold under one line (never removed)
  const head = `<div class="card"><h1 data-title="Mes vœux">Mes vœux ${tip("voeux")}</h1>
    <p class="small no-print">Lue pour votre profil actuel : ${narrow() && store.get("profile", null) ? profileLine(p, serie) : who}. <a href="#/profil">Modifier dans « Mon profil »</a></p>${overTen}${narrow() ? '<details class="vx-outils no-print"><summary class="small">Outils : les 5 étapes, vos projets motivés, la liste en une page</summary>' : ""}<p class="small no-print liens-rang"><a href="#/guide">Construire ma liste : les 5 étapes</a> · <a href="#/projet">Préparer mes projets de formation motivés</a> · <a href="#/une-page">Ma liste en une page, pour mon professeur principal</a></p>${narrow() ? "</details>" : ""}<p class="print-only small">Liste lue sur SupCompass le ${esc(frDate(localIso()))}. Chiffres officiels Parcoursup ${yearsSpan()} : des parts d'admis, pas des chances d'admission.</p>${voeuxPartage()}</div>`;
  const howto = `<p class="muted small">Ajoutez des formations depuis leur fiche, « Où je me situe » ou un plan B (${VOEUX_PARCOURSUP_MAX} vœux au maximum sur Parcoursup, hors sous-vœux ; jusqu'à ${voeux.MAX} formations suivies ici). Sur Parcoursup, les vœux ne sont pas classés : l'ordre de votre liste ne compte pas.</p>`;
  if (!ids.length) {
    $view.innerHTML = `${head}<div class="card"><p class="muted">Votre liste est vide.</p>${howto}<p class="cal-next small no-print" data-cal-next hidden></p></div>${APP_SECTION}${transferCard()}`;
    $view.dataset.rendered = "voeux:0";
    loadAppVoeux("voeux:0");
    calFill("voeux:0");                                                 // PR T8: the next official step
    bindTransfer();                                                     // Codex (PR 18): an apprenticeship-only list travels too
    return;
  }
  const qs = vxQuery(ids, prof);                                        // the profile bar sends the same query
  const marker = `voeux:${qs}`;
  $view.dataset.rendered = marker;
  $view.innerHTML = `${head}<div class="card"><p class="muted small">Lecture de votre liste…</p></div>`;
  let d;
  // audit 11, PR 10: the list never waits for its badges (138 KB, every formation in France: 0.9 s, or 15 s on a request that
  // hangs); each row keeps an empty mark, filled when they come
  recoLoad().then(recoFill);
  // sprint Vitesse: the profile bar sent this very query a moment ago: its answer is read here, never asked twice
  const req = profileBar.key === qs.toString() && profileBar.req ? profileBar.req : api(`/api/voeux?${qs}`);
  try { d = voeuxLocal(await req, prof); } catch (e) {
    if ($view.dataset.rendered === marker) $view.innerHTML = `${head}${errBox(e)}`;
    return;
  }
  if ($view.dataset.rendered !== marker) return;                       // the user navigated meanwhile
  const L = d.lecture, z = L.zones;
  // audit 8 fifth pass (Léa: « Taux d'accès 61 % » beside Mes vœux's « Vos deux spécialités 86,2 % »): the column says it is the official rate
  // audit 8 eighth pass (Yanis M3: « lue sur le rapport public : 85,4 % » beside « Accès estimé pour votre série 100 % »): for a bac
  // techno / pro the column is the rate the zone is read on (tauxZone), named as in Mes vœux, one figure for the student's bac
  const rate = serie === "bg" ? TOUS_HEAD : "Pour votre bac";    // the Compléter table's own column (its figure)
  const avg = d.moyenne !== null && d.moyenne !== undefined;
  const posHead = avg ? "Admis sous votre moyenne" : "Admis avec votre mention ou moins";
  // owner, 2026-12-04 (phone-light version): on a phone a vœu reads shorter: the places join the name block (their own cell is
  // hidden there by CSS), the estimation's explanation sits behind its « i »; the remarks under the list are folded
  const phone = narrow(), noms = vxNoms(d.voeux.filter((v) => v.status !== "absente"));
  const rows = d.voeux.map((v) => {
    const name = v.status === "absente" ? `<span class="muted">Formation ${esc(v.cod_aff_form)} absente de la campagne ${d.session}</span>`
      : `<a href="#/f/${esc(v.cod_aff_form)}">${esc(noms[v.cod_aff_form] || v.etablissement)}</a><div class="muted small">${filiTxt(v)}${esc(v.filiere)}${v.complement ? ` · ${esc(v.complement)}` : ""} · ${esc(v.ville)}${v.academie ? ` (${esc(acadLabel(v.academie))})` : ""}${v.home_academie ? ' · <span class="badge exact">votre académie</span>' : ""}${kmFromHome(v.lat, v.lon) ? ` · ${esc(kmFromHome(v.lat, v.lon))}` : ""}${paidBadge(v, " · ")}${v.capa_fin != null ? `<span class="vx-pl"> · ${fmt(v.capa_fin)} places ${d.session}</span>` : ""}</div>${recoMarks(v.cod_aff_form)}`;
    const flags = v.status !== "ok" ? "" : `${tenueHtml(v)}${v.rate_fragile ? ' <span class="badge warnb">peu de candidats de votre série</span>' : ""}${v.rare_for_serie ? ` <span class="badge warnb">rare pour les ${SERIE_SHORT[serie]}</span>` : ""}${autresBadge(v)}`;
    return `<tr><td>${name}${vmRowTag(v, d.voeux)}</td><td data-label="Zone">${vxConnue(v) ? zoneBadgeOf(v) + filetTag(v, L) : zoneBadge(v.zone, v.uncertain, v.large)}${v.status === "ok" ? zoneWhyHtml(v, prof) : ""}${v.status === "ok" ? zoneAxisNote(v, serie === "bg" ? v.rapport : null, false, true) : ""}${flags}</td>
      ${serie === "bg" ? `<td class="num" data-label="${(dblParts({ ...v, an: d.session }) || {}).tete || "Pour votre profil"}">${dblFigure({ ...v, an: d.session })}</td>` : vxVoieCell(v, prof)}
      <td class="num" data-label="${TOUS_HEAD}">${tauxTousCell(v.status === "ok" ? (serie === "bg" ? v.taux_acces_ens : v.taux_acces_all) : null, d.session, v.taux_suivant)}</td>
      <td class="num" data-label="${posHead}">${v.status === "ok" ? `${cartePosFigure(vxPos(v, avg), false, serie)}${vxPos(v, avg) ? posAmb(v.zone) : ""}` : "—"}</td>
      <td class="num vx-places" data-label="Places">${v.capa_fin != null ? fmt(v.capa_fin) : "—"}</td>
      <td class="acts">${v.status === "ok" && VX_PLANB.includes(v.zone) ? `<button type="button" class="small planb-btn" data-vxplanb="${esc(v.cod_aff_form)}" aria-expanded="false" ${nomDe(v, "Voir un plan B")}>Voir un plan B</button>` : ""}<button type="button" class="small" data-vxdel="${esc(v.cod_aff_form)}" ${nomDe(v, "Retirer")}>Retirer</button></td></tr>`;
  }).join("");
  const haut = plusHautTxt(L, d.voeux);
  const seules = licenceSeuleTxt(L, d.voeux, d.reussite_licence, serie);
  $view.innerHTML = `${head}
  <section class="card summary vx-read" aria-label="Lecture de votre liste"><h2>Lecture de votre liste</h2>
    ${zoneTiles(z, z.hors_profil + z.non_ouvert + z.indetermine + z.non_situe + (z.hors_carte || 0) + (z.nouvelle || 0), L.securite_large, vxCompte(d.voeux) === d.voeux.length ? "vœu" : "formation", L.securite_sure)}
    ${zoneLegend()}
    ${L.securite_sure > 0 ? `<div class="info">${solideCountTxt(L.securite_sure)}</div>` : ""}
    ${seules ? `<div class="info small lic-note" data-lic-seules>${seules}</div>` : ""}
    ${haut ? `<div class="info" data-plus-haut>${haut}</div>` : ""}
    ${vxMessages(L, phone, (vxLastRows = d.voeux))}${vxSansAcad(d.voeux, prof)}${!seules && licenceDe(d.voeux) ? licenceNote(d.reussite_licence, serie) : ""}
    <details class="vx-lire"><summary>Pas vos chances d'admission : comment lire ces repères</summary>${solideNote(serie)}
    <p class="muted small">Ces repères comptent les zones de votre liste, une par formation. Ils ne disent pas vos chances d'être admis quelque part : les zones décrivent les admis des campagnes passées, et vos vœux ne se combinent pas en une probabilité.</p></details></section>
  <div class="card"><h2 id="vx-h">${vxTitre(d.voeux)}</h2>
    <div class="scroll"><table class="stack vx-table"><tr class="stack-head"><th>Formation</th><th>Zone pour votre profil</th>${serie === "bg" ? '<th class="num">Pour votre profil</th>' : '<th class="num">Pour votre bac</th>'}<th class="num">${TOUS_HEAD}</th><th class="num">${posHead}</th><th class="num">Places ${d.session}</th><th><span class="sr-only">Actions</span></th></tr>
    ${rows}</table></div>
    ${phone ? '<p class="muted small">Parts d\'admis des campagnes passées, pas des chances d\'admission. Vérifiez chaque fiche Parcoursup.</p><details class="vx-notes"><summary class="small">À savoir sur ces chiffres et sur votre liste</summary>' : ""}
    <p class="muted small">Parts d'admis des campagnes ${yearsSpan()}, pas des chances d'admission.${tousNote(d.voeux, "span")} Vérifiez chaque fiche Parcoursup.${serie === "bg" ? " Vos deux spécialités : le chiffre sur lequel la zone est lue, sauf si elle nomme un taux plus récent. C'est celui de vos deux spécialités dans le rapport public de la formation, à partir de 20 candidats. Sinon, c'est celui de tout le bac général, sur la fiche Parcoursup ou dans le rapport. À défaut, c'est le taux de tous les candidats, avec son année. La zone se lit alors sur le taux officiel ; si un taux plus récent ne confirme plus une sécurité, elle le suit." : " Pour votre bac : le chiffre sur lequel la zone est lue, sauf si elle nomme un taux plus récent. C'est celui de votre série (ou de votre spécialité de bac pro) dans le rapport public de la formation, à partir de 20 candidats. Sinon, c'est celui de tout votre bac, sur la fiche Parcoursup ou dans le rapport. À défaut, c'est une estimation : le taux d'accès officiel ajusté à votre série. Jamais deux chiffres à la fois."}</p>
    <p class="muted small">Votre liste reste dans ce navigateur. Pour la lire, la page envoie les codes des formations et votre profil, comme « Où je me situe », sauf votre moyenne : elle reste dans ce navigateur, qui la place lui-même dans votre mention ; rien n'en est enregistré sur le serveur. Le site compte seulement, sans savoir de quelle formation il s'agit, qu'un vœu a été ajouté et, une fois par jour, si votre liste compte au moins un vœu de sécurité solide (oui ou non) (mesure d'audience par un pseudonyme qui change chaque jour, sans cookie, désactivée si votre navigateur demande de ne pas être suivi).</p>${howto}${phone ? "</details>" : ""}</div>${APP_SECTION}<section class="card" id="vx-verifier"><p class="muted small">Vérification de votre liste…</p></section><section class="card" id="vx-jpo"><p class="muted small">Portes ouvertes de votre liste…</p></section>${juryListeCard(d.voeux)}${robVoeuxCard(d.voeux, (v) => (v.status === "ok" ? zoneBadgeOf(v) : "—"))}${shareCard(ids, !!store.get("profile", null))}${transferCard()}${nextSteps("voeux")}${feedbackBox("voeux")}`;
  if (!L.securite_sure && d.voeux.length) {      // a net (filet_ouvert) is no sécurité solide: the suggestions stay open
    // audit PR 5: right under the « aucune sécurité » alert (it was below the whole list, out of sight on a phone)
    $view.querySelector("section.summary").insertAdjacentHTML("afterend", '<section class="card" id="vx-completer" aria-live="polite"><p class="muted small">Recherche de vœux de sécurité dans les filières de votre liste…</p></section>');
    loadCompleter(qs, marker, rate, false, prof);
  } else if (d.voeux.some((v) => v.status === "ok")) {
    // audit 8 third pass (Léa, owner « lot C »): a list with a sure safety keeps the card, folded: opened, it reads the same
    // suggestions (the server's `plus`), never shown unasked
    const last = $view.querySelectorAll("section.card, div.card");
    last[last.length - 1].insertAdjacentHTML("afterend", '<details class="card cp-plus" id="vx-completer-plus"><summary>Voir d\'autres vœux de sécurité dans les filières de votre liste</summary><section id="vx-completer" aria-live="polite"><p class="muted small">Recherche de vœux de sécurité dans les filières de votre liste…</p></section></details>');
    const det = document.getElementById("vx-completer-plus");
    det.addEventListener("toggle", () => { if (det.open && !det.dataset.lu) { det.dataset.lu = "1"; loadCompleter(`${qs}&plus=true`, marker, rate, false, prof); } });
  }
  bindVxAgir();
  if (L.messages.some((m) => m.code === "aucune_securite" || m.code === "filet_ouvert")) vxAireRelire(L, d.voeux, prof, marker, qs);
  vxLimitesFill(d.voeux);
  // its own reading of the calendar: the checklist below may fail while the calendar answers (Codex, PR 388)
  if (haut) calLoad().then((cal) => { if ($view.dataset.rendered === marker) plusHautClos(cal, localIso()); }, () => {});
  loadVerifier(ids, marker, { noms: vxNoms(d.voeux.filter((v) => v.status !== "absente")),
    securite: verifSecurite(L), tache: () => tacheAire(L, d.voeux, vxProfile(prof)) });
  // PR 1.2b (owner, 2026-11-29): the site's success indicator, oui / non only, the server keeps the first of the day
  track("liste", { sure: L.securite_sure > 0 });
  loadJpoListe(ids, marker);
  loadAppVoeux(marker);                                                 // PR 18: the separate apprenticeship list
  $view.querySelectorAll("[data-vxdel]").forEach((el) => { el.onclick = () => { tientPlace(window.scrollY); voeuAction(el.dataset.vxdel, viewVoeux, ["#vx-h", "h1"]); }; });
  bindShare(ids, store.get("profile", null) ? prof : null);             // sprint 22: never a default profile (review)
  bindTransfer();                                                       // PR 17: the same person, on another device
  $view.querySelectorAll("[data-vxplanb]").forEach((el) => {
    const nom = (el.getAttribute("aria-label") || "").replace(/^Voir un plan B/, "");
    const dit = (mots) => { el.textContent = mots; el.setAttribute("aria-label", mots + nom); };   // the name follows the visible words
    el.onclick = () => {
      const tr = el.closest("tr");
      const open = tr.nextElementSibling && tr.nextElementSibling.classList.contains("planb-row");
      if (open) { tr.nextElementSibling.remove(); dit("Voir un plan B"); el.setAttribute("aria-expanded", "false"); return; }
      const row = document.createElement("tr");
      row.className = "planb-row";
      row.innerHTML = `<td colspan="${tr.children.length}"><div class="planb-inline" aria-live="polite"></div></td>`;
      tr.after(row);
      dit("Masquer le plan B");
      el.setAttribute("aria-expanded", "true");
      track("action", { a: "planb" });
      loadPlanB(el.dataset.vxplanb, { box: row.querySelector(".planb-inline"), profile: prof, inline: true, onPin: (a) => {
        // the row of the vœu whose plan B it was, never its button: a second Enter would open it again
        if (vxAjoute(a.cod_aff_form, [() => { const b = $view.querySelector(`[data-vxplanb="${CSS.escape(el.dataset.vxplanb)}"]`); return b && b.closest("tr"); }])) return;
        if (voeux.get().length >= voeux.MAX) announceLimit(`${voeux.MAX} formations au maximum : retirez-en une d'abord.`, row.querySelector(".planb-inline"));
      } });
    };
  });
}

// ---- PR 18 (owner, 2026-11-28): « Mes vœux en apprentissage » ----
// The separate list (voeuxApp) read by /api/apprentissage/voeux (codes only, no-store, no event): each offer with its Parcoursup
// page and the initial formation of the same establishment, NO zone and NO rate (none is published), never a safety; Parcoursup's
// own rules from the official calendar (« 10 vœux supplémentaires », still possible after the last day), the contract and the
// minimum pay quoted from service-public.gouv.fr.
const APP_SECTION = '<section class="card" id="vx-app" aria-live="polite"></section>';
async function loadAppVoeux(marker) {
  const box = () => document.getElementById("vx-app");
  const ids = voeuxApp.get();
  if (!box()) return;
  if (!ids.length) {
    box().innerHTML = `<h2>Mes vœux en apprentissage</h2><p class="muted small">Aucune formation en apprentissage dans cette liste à part. Ajoutez-en depuis la recherche (filtre « Apprentissage ») ou depuis la carte « Et en apprentissage ? » d'une fiche formation.</p>`;
    return;
  }
  box().innerHTML = '<h2>Mes vœux en apprentissage</h2><p class="muted small">Lecture de vos vœux en apprentissage…</p>';
  let d, cal;
  try {
    [d, cal] = await Promise.all([api(`/api/apprentissage/voeux?${new URLSearchParams({ ids: ids.join(",") })}`), api("/api/calendrier").catch(() => null)]);
  } catch (e) {
    if ($view.dataset.rendered === marker && box()) box().innerHTML = `<h2>Mes vœux en apprentissage</h2>${errBox(e)}`;
    return;
  }
  if ($view.dataset.rendered !== marker || !box()) return;              // the student left meanwhile
  box().innerHTML = appVoeuxCard(d, cal, isReo(store.get("profile", null)));
  box().querySelectorAll("[data-appdel]").forEach((el) => { el.onclick = () => {
    const cod = el.dataset.appdel, avant = voeuxApp.has(cod);
    voeuxApp.remove(cod); transferRefresh();
    return gardeFocus(loadAppVoeux(marker), ["#vx-app h2", "h1"], listeDit(avant, voeuxApp.has(cod), voeuxApp.get().length, "vos vœux en apprentissage"));
  }; });
}
function appVoeuxCard(d, cal, adulte) {
  const R = (cal && cal.regles) || {}, n = d.voeux.length;
  const max = Number.isInteger(R.apprentissage_max) ? R.apprentissage_max : null;
  const fin = listeDate(cal, "fin_voeux");
  const rule = max !== null ? `Le calendrier officiel le dit : en plus de vos vœux, « il est également possible d'ajouter ${fmt(max)} vœux supplémentaires pour des formations en apprentissage ».${R.apprentissage_apres ? ` Pour ces formations, vous pouvez encore formuler des vœux après le dernier jour des autres vœux${fin ? ` (${esc(frDate(fin))})` : ""}.` : ""}`
    : "Le nombre de vœux en apprentissage permis par Parcoursup n'a pas pu être lu : vérifiez-le sur parcoursup.gouv.fr.";
  const rows = d.voeux.map((v) => {
    if (v.status !== "ok") return `<tr><td data-label="Formation"><span class="muted">Formation ${esc(v.cod_aff_form)} absente de la carte des formations ${esc(d.carte_session || "")} : vérifiez sur Parcoursup qu'elle existe toujours.</span></td><td data-label="Même formation sans apprentissage">—</td><td class="acts"><button type="button" class="small" data-appdel="${esc(v.cod_aff_form)}" ${nomDe(v, "Retirer")}>Retirer</button></td></tr>`;
    const url = carteFiche(v), km = kmFromHome(v.lat, v.lon);
    const ini = (v.rattachee || []).filter((x) => /^\d{1,9}$/.test(x.cod_aff_form || ""));
    return `<tr><td data-label="Formation">${url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(v.etablissement)} ↗</a>` : esc(v.etablissement)}
        <div class="muted small">${titreHtml(v.formation)}${appParcours(v) ? ` · ${appParcours(v)}` : ""} · ${esc(v.ville)}${v.academie ? ` (${esc(acadLabel(v.academie))})` : ""}${km ? ` · ${esc(km)}` : ""}</div><span class="badge">en apprentissage</span>${v.pas_encore ? ` <span class="badge warnb">pas encore sur la carte ${esc(d.carte_session || "")}</span>` : ""}</td>
      <td data-label="Même formation sans apprentissage">${ini.length ? ini.map((x) => `<a href="#/f/${esc(x.cod_aff_form)}">${esc(x.etablissement || x.formation || "Fiche de la formation")}</a>`).join("<br>") : '<span class="muted small">Aucune ici</span>'}</td>
      <td class="acts"><button type="button" class="small" data-appdel="${esc(v.cod_aff_form)}" ${nomDe(v, "Retirer")}>Retirer</button></td></tr>`;
  }).join("");
  return `<h2>Mes vœux en apprentissage (${fmt(n)})</h2>
    <p class="small">${rule}</p>
    <p class="small">Ces offres ne publient aucune statistique d'admission. Elles n'ont donc ni zone ni taux${adulte ? "" : ", et ne comptent jamais comme vœu de sécurité dans la lecture de votre liste"}. Pour entrer en formation, il faut aussi signer un contrat d'apprentissage avec un employeur.</p>
    <div class="scroll"><table class="stack"><tr class="stack-head"><th>Formation en apprentissage</th><th>Même formation sans apprentissage</th><th><span class="sr-only">Actions</span></th></tr>${rows}</table></div>
    <p class="muted small">Chaque offre a sa propre fiche Parcoursup : elle fait foi. Cette liste reste dans ce navigateur. Pour la lire, la page envoie seulement les codes de ces offres, et rien n'en est enregistré.</p>
    ${appOfficiel(d.officiel, false, adulte)}
    <p class="small"><a href="${esc(d.liens.entreprises)}" target="_blank" rel="noopener">Trouver une entreprise qui recrute des apprentis (La bonne alternance) ↗</a></p>`;
}

// ---- sprint 5 (owner, 2026-11-21): « Vérifier et confirmer ma liste » ----
// Before the Parcoursup deadlines, what SupCompass can check on the list (liste.py, /api/liste/verifier: the list's codes only,
// no-store, no event) and the rules and dates of the OFFICIAL calendar (/api/calendrier: `regles` and the dated steps, each served
// only when every version of the PDF agrees). Never « votre liste est valide »: SupCompass does not see the Parcoursup file.
function listeDate(cal, key) {
  const e = cal && (cal.evenements || []).find((x) => x.key === key);
  return e && e.verifie && typeof e.debut === "string" && /^\d{4}-\d{2}-\d{2}$/.test(e.debut) ? e.debut : null;
}
function listeJours(iso, today) {
  const d = Math.round((Date.parse(`${iso}T12:00:00`) - Date.parse(`${today}T12:00:00`)) / 86400000);
  return d > 1 ? `dans ${fmt(d)} jours` : d === 1 ? "demain" : d === 0 ? "aujourd'hui" : "date passée";
}
// audit PR 7 (2026-11-25): the vœu multiple a fiche names (multiples.py). Its sub-wishes count ONCE among the vœux; the key is
// the name AND the formation line of the same fiche campaign (twin of multiples.compte)
const vmKey = (g) => (g && typeof g.nom === "string" && typeof g.formation === "string" ? `${g.session}|${g.nom}|${g.formation}` : null);
// audit 7 round 9 (Sarah): each sub-wish of a vœu multiple that the list holds twice or more says so on its own row, next to its
// name, so the count « N formations, soit M vœux » can be checked line by line (the same key as vxCompte)
function vmRowTag(v, voeux) {
  const k = vmKey(v && v.voeu_multiple);
  if (k === null) return "";
  const n = (voeux || []).filter((x) => vmKey(x.voeu_multiple) === k).length;
  if (n < 2) return "";
  return `<div class="small vm-row">Sous-vœu de «&nbsp;${esc(v.voeu_multiple.nom)}&nbsp;» : avec ${n === 2 ? "l'autre formation" : `les ${fmt(n - 1)} autres formations`} de ce vœu dans votre liste, compte pour un seul vœu</div>`;
}
function vxCompte(voeux) {
  const seen = new Set();
  let n = 0;
  for (const v of voeux || []) {
    const k = vmKey(v.voeu_multiple);
    if (k === null || !seen.has(k)) n += 1;
    if (k !== null) seen.add(k);
  }
  return n;
}
// the limited sub-wishes of the list, per speciality (twin of multiples.sous_voeux): [[speciality, n, establishments], …];
// the official page counts one sous-vœu per establishment: when a list holds two formations of one, the count is said « jusqu'à N »
function vxSous(voeux) {
  const seen = new Map();
  for (const v of voeux || []) {
    const g = v.voeu_multiple;
    if (vmKey(g) === null || g.limite !== true) continue;
    if (!seen.has(g.nom)) seen.set(g.nom, [new Set(), new Set()]);
    seen.get(g.nom)[0].add(g.sous_voeu);
    seen.get(g.nom)[1].add(g.etab);
  }
  return [...seen].map(([nom, x]) => [nom, x[0].size, x[1].size]);
}
const vxSousTxt = (k, e) => `${e < k ? "jusqu'à " : ""}${fmt(k)} sous-vœu${k > 1 ? "x" : ""}`;
// the paramedical filières asked in more than 5 vœux: [[filière, vœux], …]
function vxParamedical(voeux) {
  const noms = [...new Set((voeux || []).map((v) => v.paramedical).filter((x) => typeof x === "string" && x))];
  return noms.map((x) => [x, vxCompte(voeux.filter((v) => v.paramedical === x))]).filter(([, n]) => n > SOUS_VOEUX.paramedical);
}
const vxParamedicalTxt = ([nom, n]) => `Filière ${esc(nom)}&nbsp;: ${fmt(n)} vœux dans votre liste. Parcoursup en accepte ${SOUS_VOEUX.paramedical} par filière paramédicale.`;
// what the list exceeds of Parcoursup's own limits (10 vœux, 10 sub-wishes per vœu, 20 in all); nothing within them
function vxLimites(voeux) {
  const n = vxCompte(voeux), sous = vxSous(voeux), total = sous.reduce((t, x) => t + x[1], 0), etabs = sous.reduce((t, x) => t + x[2], 0), out = [];
  if (n > VOEUX_PARCOURSUP_MAX) out.push(`Votre liste compte ${fmt(n)} vœux : Parcoursup en accepte ${VOEUX_PARCOURSUP_MAX}.`);
  for (const x of vxParamedical(voeux)) out.push(vxParamedicalTxt(x));
  for (const [nom, k, e] of sous) if (k > SOUS_VOEUX.parVoeu) out.push(`«&nbsp;${esc(nom)}&nbsp;» : ${vxSousTxt(k, e)} dans votre liste. Parcoursup en accepte ${SOUS_VOEUX.parVoeu} par vœu.`);
  if (total > SOUS_VOEUX.total) out.push(`Votre liste compte ${vxSousTxt(total, etabs)} en ${SOUS_VOEUX.familles}. Parcoursup en accepte ${SOUS_VOEUX.total} au total.`);
  return out.length ? `<p class="info small">${out.join("<br>")}<br>${SOUS_VOEUX_LIEN}</p>` : "";
}
function vxLimitesFill(voeux) {
  const el = $view.querySelector("[data-vx-limites]");
  if (el) el.innerHTML = vxLimites(voeux);
}
// audit PR 8: ONE wording of a list's size, everywhere a page counts it (reading, heading, « Avant de confirmer »): the
// formations, then the Parcoursup vœux they make when some are sub-wishes of the same vœu multiple
function vxCompteTxt(n, nVx) {
  return nVx === n ? `${fmt(n)} vœu${n > 1 ? "x" : ""}` : `${fmt(n)} formation${Number(n) > 1 ? "s" : ""}, soit ${fmt(nVx)} vœu${nVx > 1 ? "x" : ""} sur Parcoursup`;
}
// the reading's messages: the alerts (« warn », « aucune sécurité » first) always open; owner, 2026-12-04 (phone-light version): on
// a phone two or more information lines fold under one summary that counts them
// audit 8 (owner, 2026-12-14: Inès, bac pro sans mention, read a red alert no list of her field could remove): the alert says why,
// from the zone's own rule (ZONE_RULES.securite_cdf), never a figure of ours; the threshold and the alert are unchanged
// audit 8 seventh pass, owner (2026-12-16): a bac techno / pro sécurité is solid only on the student's OWN series row; a profile
// without its series or specialty has none: the alert says where to give it
function vxVoieNote(given) {
  const raw = given !== undefined ? given : store.get("profile", null), p = raw && typeof raw === "object" && !Array.isArray(raw) && !isReo(raw) ? raw : null;
  if (!p || !["bt", "bp"].includes(p.serie) || p.voie) return "";
  return ` Indiquez votre ${p.serie === "bt" ? "série" : "spécialité de bac pro"} dans « Mon profil » : le rapport du jury publie souvent un taux pour elle. Nous pourrons alors reconnaître plus de sécurités solides.`;
}
// audit 10, PR 5 (owner, 2026-12-24): a bac techno / pro sécurité whose published rate reaches the solid level, held back ONLY because
// little is published for the student's bac (no row of their own in the jury report, or few admits): the alert says it is our
// figures that are missing, never that the list is badly built. Nothing when the profile's series is missing (vxVoieNote asks it),
// nor for a formation its previous campaign does not confirm (lec.une: known and low nine times in ten, Codex on PR 315)
function vxPeuPublie(vx, given) {
  const raw = given !== undefined ? given : store.get("profile", null), p = raw && typeof raw === "object" && !Array.isArray(raw) && !isReo(raw) ? raw : null;
  if (!p || !["bt", "bp"].includes(p.serie) || !p.voie) return 0;
  return (vx || []).filter((v) => v && v.zone === "securite" && !v.absente_carte && !v.hesite && v.lec && isNum(tauxZone(v))
    && tauxZone(v) >= ZONE_RULES.solide_access && !v.lec.une && !v.lec.bas && (v.lec.route || v.small_cohort)).length;
}
function vxSansMentionNote(given) {
  const raw = given !== undefined ? given : store.get("profile", null), p = raw && typeof raw === "object" && !Array.isArray(raw) && !isReo(raw) ? vxProfile(raw) : null;
  if (!p || !["sansmention", "rattrapage"].includes(p.mention)) return "";
  // owner, 2026-12-18 (rule 3): a bac pro sécurité read on the specialty's row asks no mention share; the row itself is what is missing
  if (p.serie === "bp") return ` Pour un bac pro, une sécurité solide se lit d'abord sur la ligne de votre spécialité dans le rapport du jury. ${ROUTE_SINON()} Parlez-en avec votre professeur principal ou un conseiller.`;
  return ` Avec un bac sans mention, une sécurité solide est rare : il faut qu'au moins ${Math.round(ZONE_RULES.securite_cdf * 100)} admis sur 100 aient eu leur bac sans mention. Une liste peut donc rester sans sécurité solide dans votre filière : parlez-en avec votre professeur principal ou un conseiller.`;
}
// audit 8 sixth pass, owner's decision 1 (2026-12-15): the reserved places of a bac pro in BTS and of a bac techno in BUT, quoted
// from the Parcoursup fiches' own sentence (read on fiches 2608 and 7438, « Au bénéfice des bacheliers … »), with the link to the
// fiche of one such vœu of the list: the percentage set for each formation is on its fiche, never typed here
const PLACES_PRIO = {
  bp: { fili: "BTS", txt: "En BTS, un nombre de places est priorisé pour les bacheliers professionnels." },
  bt: { fili: "BUT", txt: "En BUT, un nombre de places est priorisé pour les bacheliers technologiques avec un objectif de 50 % par établissement." },
};
// audit 8 eleventh pass (Yanis/Inès M1): the reserved places were said only in Mes vœux's alert; the formation page of a BUT (bac
// techno) or a BTS (bac pro) quotes the same fiche sentence with the formation's OWN fiche link, never a typed percentage
function placesPrioFiche(r) {
  const raw = store.get("profile", null);
  const p = raw && typeof raw === "object" && !Array.isArray(raw) && !isReo(raw) ? raw : null, P = p ? PLACES_PRIO[p.serie] : null;
  if (!P || !r || r.fili !== P.fili || !/^https:\/\/[a-z.]*parcoursup\.fr\//.test(r.fiche_url || "")) return "";
  return `<p class="card small places-prio">Les fiches Parcoursup le disent : « ${esc(P.txt)} » Le pourcentage fixé pour cette formation est écrit sur <a href="${esc(r.fiche_url)}" target="_blank" rel="noopener">sa fiche Parcoursup ↗</a>.</p>`;
}
// lot N part 2 (owner 2026-12-18): the rates of the fiche's « égalité d'accès » callout, quoted line by line in the fiche's own
// words and layout (2026: « 9 % de boursiers au minimum en 2026 »; 2027: « Taux minimum … en 2026 : 15 % »), never a typed rate;
// the line of the student's own bac (pro / techno) is marked. Replaces the generic PLACES_PRIO sentence when the fiche prints one
const QUOTA_BAC = { bp: /professionnel/i, bt: /technologique/i };
function quotaLine(l, mine) {
  const t = `<strong>${esc(fmt(l.taux, 1))} %</strong>`, words = esc(l.texte || "");
  const body = /^de\s/i.test(l.texte || "") ? `${t} ${words}` : `${words} : ${t}`;
  return `<li${mine ? ' class="qt-mine"' : ""}>${body}${mine ? ' <span class="qt-tag">votre bac</span>' : ""}</li>`;
}
// sprint 9: a share of the places kept for the student's own bac stays in sight; the others fold
function quotaMien(q) {
  const p = bacProfile(), re = p && QUOTA_BAC[p.serie];
  return !!re && ((q && q.lignes) || []).some((l) => l && l.texte && re.test(l.qui || l.texte));
}
// a cap on the candidates from elsewhere is said in the fold's title: it can close a door the other rates only open
function quotaLimite(q) {
  const l = ((q && q.lignes) || []).find((x) => x && x.sens === "maximum" && isNum(x.taux) && /secteur|acad[ée]mie/i.test(`${x.qui || ""} ${x.texte || ""}`));
  return !l ? "" : `, dont une limite hors ${/secteur/i.test(`${l.qui || ""} ${l.texte || ""}`) ? "secteur" : "académie"}`;
}
function quotasCard(q) {
  const L = ((q && q.lignes) || []).filter((l) => l && typeof l.taux === "number" && l.taux >= 0 && l.taux <= 100 && l.texte);
  if (!L.length) return "";
  const raw = store.get("profile", null), p = raw && typeof raw === "object" && !Array.isArray(raw) && !isReo(raw) ? raw : null;
  const re = p && QUOTA_BAC[p.serie];
  const url = q.url && /^https:\/\/[a-z.]*parcoursup\.fr\//.test(q.url) ? q.url : null;
  return `<div class="card quotas"><h2>Places réservées à certains candidats</h2>
    <p class="small">La fiche Parcoursup de la formation publie ces taux, fixés pour l'égalité d'accès :</p>
    <ul class="qt-list">${L.map((l) => quotaLine(l, !!(re && re.test(l.qui || l.texte)))).join("")}</ul>
    <p class="muted small">Recopié de la fiche Parcoursup${q.session ? ` de la campagne ${esc(q.session)}` : ""}${q.lu_le ? `, lue le ${esc(frDate(q.lu_le))}` : ""}. La fiche fait foi.${url ? ` <a href="${esc(url)}" target="_blank" rel="noopener">Voir la fiche ↗</a>` : ""}</p></div>`;
}
let vxLastRows = [];                       // the list Mes vœux last read: « Compléter ma liste » quotes the reserved places from it
function placesPrioNote(vx, given, court) {
  const raw = given !== undefined && given !== null ? given : store.get("profile", null);
  const p = raw && typeof raw === "object" && !Array.isArray(raw) && !isReo(raw) ? vxProfile(raw) : null, P = p && PLACES_PRIO[p.serie];
  const v = P && (vx || []).find((x) => x && x.status === "ok" && x.fili === P.fili && /^https:\/\/[a-z.]*parcoursup\.fr\//.test(x.fiche_url || ""));
  if (!v) return "";
  // the one-page sheet prints on ONE A4 page (red team unepage UP6): the quote alone, the percentage « sur sa fiche »
  if (court) return `<span class="no-print"> Fiches Parcoursup : « ${esc(P.txt)} »</span>`;
  return ` Les fiches Parcoursup le disent : « ${esc(P.txt)} » Le pourcentage fixé pour chaque ${esc(P.fili)} est écrit sur sa fiche, par exemple <a href="${esc(v.fiche_url)}" target="_blank" rel="noopener">${esc(v.etablissement || "la fiche")} ↗</a>.`;
}
const vxPeuCause = (n) => `Nous n'avons pas assez de chiffres publiés pour votre bac pour dire solide${n > 1 ? "s" : ""} ${n > 1 ? `${fmt(n)} de vos vœux` : "un de vos vœux"}. Votre liste n'est pas en cause.`;
const vxPeuTxt = (n) => `Votre liste compte ${fmt(n)} vœu${n > 1 ? "x" : ""} de sécurité au taux élevé, mais nous n'avons pas assez de chiffres publiés pour votre bac pour ${n > 1 ? "les" : "le"} dire solide${n > 1 ? "s" : ""}. Votre liste n'est pas en cause : par prudence, ajoutez-en ${n > 1 ? "d'autres" : "un autre"}. Parlez-en aussi à votre professeur principal.`;
// sprint 13.1 (audit 12: a block of 160 to 230 words, the reasons of the student's own vœux lost in a list of seven): the box says the fact,
// one action and who to talk to; the rest is under « Pourquoi ? », closed: first the reason of each vœu, the very one its row gives
// (zoneWhyData), then the general list
const VX_RAISON = {
  proche: () => `le taux est sous ${fmt(ZONE_RULES.solide_access)} %`,
  muet: () => `le taux est entre ${fmt(ZONE_RULES.solide_access)} et ${fmt(ZONE_RULES.mesure_access)} %, et nous n'avons pas la preuve que des taux comparables tiennent un an après`,
  tenue: () => "des taux comparables ont peu tenu l'année suivante",
  une: (s) => (s === "bg" ? `l'année d'avant, le taux du bac général était sous ${fmt(ZONE_RULES.securite_access)} %` : `l'année d'avant, le taux de votre bac n'atteignait pas ${fmt(ZONE_RULES.securite_access)} %, ou n'est pas connu`),
  route: (s) => `le chiffre publié n'est pas celui de votre propre ${s === "bp" ? "spécialité" : "série"}`,
  intervalle: () => "les chiffres hésitent entre deux zones, faute d'assez d'admis",
  moyenne: () => "les chiffres hésitent entre deux zones, selon la façon de lire votre moyenne",
  secteur: () => "la fiche Parcoursup limite les candidats d'un autre secteur ou d'une autre académie",
  petit: () => SMALL_COHORT_TXT,
  absente: () => "la formation est absente de la dernière carte Parcoursup",
  autre: () => "nos chiffres ne suffisent pas pour le dire solide",
};
// pure: [the name of a vœu, its reasons], in the list's order; every sécurité that is not solid is there once, a solid one never
function vxRaisons(vx, prof) {
  const noms = vxNoms((vx || []).filter((v) => v && v.status !== "absente")), out = [];
  for (const v of vx || []) {
    if (!v || v.zone !== "securite" || !(v.uncertain || v.small_cohort || v.absente_carte)) continue;
    const x = v.lec ? zoneWhyData(v, prof) : null, cles = [...new Set([x && x.unc, v.hors_secteur && v.plafond && "secteur", v.small_cohort && "petit", v.absente_carte && "absente"])].filter((k) => k && Object.prototype.hasOwnProperty.call(VX_RAISON, k));
    out.push([String(noms[v.cod_aff_form] || v.etablissement || `Formation ${v.cod_aff_form}`).replace(/[\s·]+$/, ""), cles.length ? cles : ["autre"]]);
  }
  return out;
}
function vxPourquoi(L, vx, alerte, plus) {
  const R = ZONE_RULES, p = store.get("profile", null), prof = p && typeof p === "object" && !Array.isArray(p) ? vxProfile(p) : null, serie = prof ? prof.serie : "bg";
  const raisons = prof ? vxRaisons(vx, prof) : [], sec = (L.zones.securite || 0) > 0;
  const siens = !sec ? (alerte ? "<p>Aucune formation de votre liste n'est un vœu de sécurité pour votre profil. « Pourquoi cette zone ? », à côté de chaque formation, dit ce qui manque.</p>" : "")
    : `<p>Vos vœux de sécurité ont une fiabilité moyenne ou faible : ils ne comptent donc pas comme solides.</p>${raisons.length ? `<ul>${raisons.map(([nom, ks]) => `<li><strong>${esc(nom)}</strong> : ${esc(ks.map((k, i) => VX_RAISON[k](serie).replace(/^./, (c) => (i ? c.toUpperCase() : c))).join(". "))}.</li>`).join("")}</ul>` : ""}`;
  const general = sec ? `<p>En général, une sécurité n'est pas solide pour une de ces raisons :</p><ul><li>un taux sous ${fmt(R.solide_access)} % ;</li><li>entre ${fmt(R.solide_access)} et ${fmt(R.mesure_access)} %, nous n'avons pas la preuve que des taux comparables tiennent un an après ;</li><li>des chiffres qui hésitent ou des taux comparables qui ont peu tenu ;</li><li>peu d'admis de votre bac, ou une seule campagne ;</li><li>un chiffre qui n'est pas celui de votre propre série ;</li><li>une limite pour les candidats d'un autre secteur.</li></ul>` : "";
  const notes = [siens, plus || "", alerte ? "<p>Nous cherchons une formation où les admis ressemblent à votre profil et où le taux d'accès est élevé.</p>" : "",
    ...(alerte ? [esc(ouvertPasFilet(L, vx)), placesPrioNote(vx), vxSansMentionNote(), vxVoieNote()].map((t) => (t.trim() ? `<p>${t.trim()}</p>` : "")) : []), general].join("");
  return notes ? `<details class="vx-pourquoi"><summary>Pourquoi&nbsp;?</summary>${notes}</details>` : "";
}
// the one action of the alert: a bac techno or pro whose series is not said gives it first (without it, few sécurités can be read as
// solid), everyone else goes to the suggestions just below
function vxAgir() {
  const p = store.get("profile", null);
  return vxVoieNote() ? `<a class="btnlink" href="#/profil">Indiquer ma ${p.serie === "bp" ? "spécialité" : "série"}</a>` : '<button type="button" class="btn-sec" data-vx-agir>Voir des vœux plus sûrs</button>';
}
// sprint 13.1, second part (owner, 1 January 2027): where solid sécurités are almost absent around the student (fewer than AIRE_PEU in
// the 50 km of their town AND their académie taken together, every filière, fee-charging schools left out) and « Compléter ma liste » has none near
// them to offer, « ajoutez-en une » is a task many cannot do. It becomes « gardez au moins AIRE_GARDE vœux de sécurité à confirmer », and is
// done then. One solid suggestion near = the usual alert stays. No zone, threshold or « solide » moves
const AIRE_PEU = 5, AIRE_GARDE = 2;
const aireLieu = (home, acad) => (home ? { autour: { lat: home.lat, lon: home.lon, km: CARTE_KM_DEFAULT } } : acad ? { lieu: { t: "acad", v: acad } } : null);
// the layer does not carry the vœu multiple: in these families one speciality is one vœu for the whole country (multiples.py)
const AIRE_MULTIPLE = /^(?:BTS|BUT|DCG|CPGE|Formations (?:d'art et de design|du travail social)$)/;
const aireVoeu = (f) => (AIRE_MULTIPLE.test(f.diplome || "") ? { voeu_multiple: { session: "", nom: f.diplome, formation: f.diplome === "CPGE ECG" ? "" : f.groupe || "" } } : {});
// pure: the académie counted with the 50 km: the student's own, else the one of the formation nearest to their town
function aireAcad(rows, home, acad) {
  let a = acad, pres = 1e9;
  if (!a && home) for (const f of rows) { const km = f.lat != null && f.academie ? haversineKm(home.lat, home.lon, f.lat, f.lon) : 1e9; if (km < pres) { pres = km; a = f.academie; } }
  return a;
}
// pure: what stands around: the 50 km and the académie together, one of both counted once. A town without an académie takes the one of the
// nearest formation: 50 km alone said « un seul » in Saint-Malo, where the académie holds 114. n: solid; a: solid in the académie given; d, e: the
// ones of n and of a taught entirely at a distance; c: to confirm; o: « accès très ouvert »; both counted in Parcoursup vœux, without the ones
// the list does not count either (aireGardes); f: of any kind, in the whole of France
function aireAutour(lues, rows, home, acad) {
  const a = aireAcad(rows, home, acad), publics = lues.filter(([f]) => f.statut !== "prive"), dans = (f, x) => carteCommon(f, { lieu: null, autour: null, ...x });
  const lieux = [home && aireLieu(home, ""), a && aireLieu(null, a)].filter(Boolean), pres = publics.filter(([f]) => lieux.some((x) => dans(f, x)));
  const de = (k) => vxCompte(pres.filter(([, z, ecarte]) => z === k && !ecarte).map(([f]) => aireVoeu(f))), loin = (l) => l.filter(([f]) => f.distance === "totale").length;
  const n = pres.filter(([, z]) => z === "securite"), ici = acad ? n.filter(([f]) => dans(f, aireLieu(null, acad))) : [];
  return { n: n.length, a: ici.length, d: loin(n), e: loin(ici), c: de("confirmer"), o: de("ouvert"), f: publics.length };
}
// the profile and the place the count was made for, as a number: the browser keeps the count, never a second copy of the profile
function aireCle(prof) {
  const h = villeDepart(), t = JSON.stringify([prof.serie, prof.spe1, prof.spe2, prof.voie, prof.mention, prof.moyenne, prof.academie, h && [h.lat, h.lon]]);
  let n = 5381;
  for (let i = 0; i < t.length; i++) n = (n * 33 + t.charCodeAt(i)) >>> 0;
  return n;
}
const aireCodes = (vx) => (vx || []).filter(Boolean).map((v) => String(v.cod_aff_form));
// kept: k the profile's number, n a d e c o f the counts, j their day, l the vœux for which no solid suggestion stands near (a vœu removed adds none)
function aireGardee(prof) {
  const x = store.get("aireSolides", null);
  return x && typeof x === "object" && ["n", "a", "d", "e", "c", "o", "f"].every((c) => Number.isInteger(x[c]) && x[c] >= 0) && Array.isArray(x.l) && x.k === aireCle(prof) ? x : null;
}
// one solid suggestion near the student in « Compléter ma liste », fee-charging schools left out: the card's own request, asked once
async function cpSolidePres(qs, prof) {
  const q = new URLSearchParams(qs), local = lectureOf(prof).g !== null;
  q.set("paid", "0");
  if (local) q.set("pool", "true");
  const d0 = await apiKept(`/api/voeux/completer?${q}`), d = local ? completerLocal(d0, prof, prof.academie || null) : d0;
  return !d.needed || d.filieres.some((g) => cpSplit(g.formations).proches.length);
}
// the suggestions first: the layer and the zones (600 KB) are read only when there is none near, once a day for a profile
async function aireSolides(prof, vx, qs) {
  const home = villeDepart(), acad = carteAcadDe(prof), k = aireCle(prof), j = localIso(), l = aireCodes(vx), x = aireGardee(prof), lu = x && x.j === j ? x : null;
  if ((!home && !acad) || (navigator.connection && navigator.connection.saveData)) return;
  if (lu && (lu.n >= AIRE_PEU || l.every((c) => lu.l.includes(c)))) return;
  if (await cpSolidePres(qs, prof)) { store.set("aireSolides", { n: -1, ...lu, k, j, l: [] }); return; }
  const N = lu || await aireLire(prof).then(({ rows, lues }) => aireAutour(lues, rows, home, acad));
  store.set("aireSolides", { ...N, k, j, l });
}
// what the list already keeps: its sécurités to confirm and, for a bac général, the « accès très ouvert » that serve as a net (voeux.filet).
// All in Parcoursup vœux (vxCompte): two BTS of one vœu multiple are one. What cannot lift an alert is set apart, each vœu once: petits, fewer
// than five pupils of the bac went there in the end; secteur, the fiche limits the candidates of another secteur, and the student is one;
// inconnus, the same limit while the student has not given an académie: nobody knows yet, so it is asked, never supposed
function aireGardes(L, vx, acad) {
  const nets = new Set((L.filets_codes || []).map(String)), la = (vx || []).filter((v) => v && !v.absente_carte), sec = la.filter((v) => v.zone === "securite" && (v.uncertain || v.small_cohort));
  const motif = (v) => (v.small_cohort ? "petits" : v.plafond && v.hors_secteur ? "secteur" : v.plafond && !acad ? "inconnus" : ""), de = (m) => sec.filter((v) => motif(v) === m);
  let lus = [...de(""), ...la.filter((v) => v.zone === "ouvert" && nets.has(String(v.cod_aff_form)))];
  const n = vxCompte(lus), garde = vxCompte(de("")), g = { sec: garde, ouv: n - garde, meme: lus.length > n, n };
  for (const m of ["petits", "secteur", "inconnus"]) { const k = vxCompte(lus); lus = [...lus, ...de(m)]; g[m] = vxCompte(lus) - k; }
  return g;
}
// null = the usual task (a solid sécurité in the list, or near in the suggestions; an area that holds some; a count not made; a series still to say).
// etat: what can really be done. « lieu »: neither a town nor an académie, so nothing can be counted; « faite »: two are kept; « academie »: not given,
// and a bac général has no very open licence before, nor anyone a vœu whose fiche limits the other secteurs; « deux »: the area holds two;
// « solide »: it holds fewer than two to confirm, but a solid one; « peu »: neither; « rien »: none in France
function tacheAire(L, vx, prof) {
  if (!L || L.securite_sure || isReo(prof) || (prof.serie !== "bg" && !prof.voie)) return null;
  const bg = prof.serie === "bg", x = aireGardee(prof);
  if (!prof.academie && !villeDepart()) return { ...aireGardes(L, vx, ""), gen: bg, aire: 0, acad: 0, etat: "lieu", faite: false };
  if (!x || x.n >= AIRE_PEU) return null;
  const g = aireGardes(L, vx, prof.academie), lus = (vx || []).filter((v) => v && x.l.includes(String(v.cod_aff_form)));
  // a vœu just added, for which no suggestion was looked for yet: a step that was done stays done until the list is read again
  if (lus.length < aireCodes(vx).length && aireGardes(L, lus, prof.academie).n < AIRE_GARDE) return null;
  const acad = carteAcadDe(prof), km = `à moins de ${fmt(CARTE_KM_DEFAULT)} km de votre ville`;
  const etat = g.n >= AIRE_GARDE ? "faite" : !prof.academie && (bg || g.inconnus) ? "academie" : !x.f ? "rien" : x.c + x.o >= AIRE_GARDE ? "deux" : x.n ? "solide" : "peu";
  return { ...g, gen: bg, aire: x.n, loin: x.d, acad: x.a, acadLoin: x.e, etat, faite: etat === "faite", ou: !villeDepart() ? "Dans votre académie" : acad ? `Dans votre académie ou ${km}` : `À moins${km.slice(7)} ou dans l'académie la plus proche` };
}
// a count of solid ones says how many are taught entirely at a distance: for many students it is no choice near home
const aireLoin = (n, loin, tous) => (!loin ? "" : ` (${n === 1 ? "" : loin >= n ? `${tous} ` : `dont ${fmt(loin)} `}entièrement à distance)`);
const tacheAireDit = (T) => `${T.ou}, nous n'en trouvons ${T.aire > 1 ? `que ${fmt(T.aire)}` : T.aire ? "qu'un seul" : "aucun"} pour vous${aireLoin(T.aire, T.loin, "tous")}, hors établissements privés payants.`;
const tacheAireGardes = (T) => [T.sec ? `${fmt(T.sec)} vœu${T.sec > 1 ? "x" : ""} de sécurité à confirmer` : "", T.ouv ? `${fmt(T.ouv)} accès très ouvert${T.ouv > 1 ? "s" : ""}` : ""].filter(Boolean).join(" et ");
// the ones of the list that do not count among the two, and why
const tacheAireEcartes = (T) => {
  const k = T.petits + T.secteur, un = k === 1;
  return `${un ? "Un de vos vœux de sécurité ne compte" : `${fmt(k)} de vos vœux de sécurité ne comptent`} pas ici : ${!T.secteur ? SMALL_COHORT_TXT : T.petits ? `${SMALL_COHORT_TXT}, ou leur fiche limite les candidats d'autres académies`
    : `${un ? "sa fiche limite" : "leurs fiches limitent"} la part des candidats d'autres académies, dont la vôtre`}.`;
};
const tacheAireInconnus = (T) => `${T.inconnus > 1 ? `les fiches de ${fmt(T.inconnus)} de vos vœux limitent` : "la fiche d'un de vos vœux limite"} la part des candidats d'un autre secteur`;
// two lycées of one vœu multiple and nothing else kept: the box itself says why one vœu is missing
const tacheAireMeme = (T) => T.etat === "deux" && T.meme && !(T.petits + T.secteur);
// for a bac général the « accès très ouvert » is a net (voeux.filet): at the rattrapage it is often the only one the académie holds
const tacheAireQuoi = (T, dit) => `au moins deux vœux de sécurité à confirmer${dit ? " (fiabilité moyenne ou faible)" : ""}${T.gen ? " ou à l'accès très ouvert" : ""}`;
const TACHE_PARLER = "Parlez-en à votre professeur principal ou à un CIO : ils peuvent vous aider à élargir votre liste.";
// what is asked for, by what can be done; never two where the area holds fewer, never a search where France holds none
const TACHE_DIT = {
  faite: (T) => [tacheAireDit(T), "Parlez-en à votre professeur principal."],
  lieu: () => ["Indiquez d'abord votre académie : nous pourrons alors chercher des vœux plus sûrs autour de vous.", "Parlez-en aussi à votre professeur principal."],
  academie: (T) => [`Indiquez d'abord votre académie : ${T.inconnus ? tacheAireInconnus(T) : "certaines licences à l'accès très ouvert pourront compter parmi vos vœux plus sûrs"}.`, "Parlez-en aussi à votre professeur principal."],
  deux: (T) => [T.petits + T.secteur ? tacheAireEcartes(T) : tacheAireMeme(T) ? "Vos formations de sécurité comptent pour un seul vœu : c'est la même spécialité, dans plusieurs établissements." : tacheAireDit(T), `Gardez ${tacheAireQuoi(T, true)}, et parlez-en à votre professeur principal.`],
  solide: (T) => [tacheAireDit(T), `${T.aire > 1 ? "Si l'un d'eux vous intéresse" : "S'il vous intéresse"}, ajoutez-le, et parlez-en à votre professeur principal.`],
  peu: (T) => [`${T.ou}, nous trouvons trop peu de vœux de sécurité pour vous, même à confirmer, hors établissements privés payants.`, TACHE_PARLER],
  rien: () => ["Dans toute la France, nous ne trouvons aucune sécurité pour votre profil, même à confirmer, hors établissements privés payants.", TACHE_PARLER],
};
const tacheAireTxt = (T) => [T.faite ? `Votre liste garde ${tacheAireGardes(T)}, mais aucun vœu de sécurité solide.` : "Aucun vœu de sécurité solide dans votre liste.", ...TACHE_DIT[T.etat](T)].join(" ");
// the guide's step: where nothing more can be added around the student, it is a talk, which the site cannot tick
const tacheAireHors = (T) => T.etat === "peu" || T.etat === "rien";
// the step starts where the student must go first: « Mon profil » while the académie is what is missing
const tacheAireProfil = (T) => T.etat === "academie" || (T.etat === "lieu" && T.gen);
const tacheAireTitre = (T) => (tacheAireHors(T) ? "Parler de ma liste à mon professeur principal ou à un CIO" : tacheAireProfil(T) ? "Indiquer mon académie pour trouver des vœux plus sûrs" : T.etat === "solide" || T.etat === "lieu" ? "" : `Garder ${tacheAireQuoi(T)}`);
const TACHE_AIDE = '<a class="btnlink" href="#/info/aide">Trouver à qui en parler</a>';
// the one action of the task; done: only the solid ones of the académie, when it holds some. The sentence above has said how many are at a distance:
// the button says it again only when its own number is another one (a town whose 50 km hold solid ones of elsewhere)
const tacheAireAgir = (T) => (T.etat === "academie" || T.etat === "lieu" ? CP_ACAD : T.etat === "rien" ? TACHE_AIDE
  : T.acad && (T.faite || T.etat === "solide") ? `<button type="button" class="btn-sec" data-vx-solides>Voir ${T.acad > 1 ? `les ${fmt(T.acad)} vœux solides` : "le vœu solide"} de mon académie${T.acad === T.aire ? "" : aireLoin(T.acad, T.acadLoin, "tous")}</button>` : T.faite ? "" : vxAgir());
// what the fold of the task says first: the place, the suggestions, the vœux that do not count, the very open licence
function tacheAirePli(T, peu) {
  const mien = T.aire > 1 ? "l'une d'elles vous intéresse, elle" : "elle vous intéresse, elle";
  const autour = T.etat === "rien" ? "" : T.etat === "lieu" ? "« Compléter ma liste », sur la page « Mes vœux », en cherche déjà dans les filières de vos vœux."
    : `Autour de vous, hors établissements privés payants, il ${T.aire > 1 ? `y a moins de ${fmt(AIRE_PEU)} sécurités solides` : T.aire ? "n'y a qu'une sécurité solide" : "n'y a aucune sécurité solide"}${aireLoin(T.aire, T.loin, "toutes")}, toutes filières réunies.${T.aire ? ` Si ${mien} reste un choix plus sûr.` : ""} Dans les filières de vos vœux, « Compléter ma liste » n'en trouve aucune près de vous.`;
  const inconnus = T.inconnus && T.etat !== "academie" ? `Pour l'instant, ${tacheAireInconnus(T)}. Indiquez votre académie pour savoir si cette limite vous concerne.` : "";
  // « ne compte pas ici » only under a box that counted them: two kept (the box that asks for two says it itself)
  return [autour, T.petits + T.secteur && T.faite ? `${tacheAireEcartes(T)}${T.secteur ? "" : " C'est trop peu d'élèves pour s'y fier."}` : "", inconnus,
    T.meme && (T.faite || T.etat === "deux") && !tacheAireMeme(T) ? "Plusieurs établissements d'un même BTS, d'un même BUT ou d'une même prépa comptent pour un seul vœu." : "",
    T.gen && (T.faite || T.etat === "deux") ? "Une licence à l'accès très ouvert compte aussi parmi les deux quand elle sert de filet. « Pourquoi cette zone ? », à côté de chaque formation, le dit. Ce repère décrit l'entrée, pas la réussite en première année." : "",
    peu ? vxPeuCause(peu) : ""].filter(Boolean).map((x) => `<p>${esc(x)}</p>`).join("");
}
function vxAlerte(L, vx, peu) {
  const p = store.get("profile", null), T = p && typeof p === "object" && !Array.isArray(p) ? tacheAire(L, vx, vxProfile(p)) : null;
  vxTache = T;
  if (T) {
    const agir = tacheAireAgir(T), geste = agir ? `<p class="vx-agir no-print">${agir}</p>` : "";
    const pli = vxPourquoi(L, vx, true, tacheAirePli(T, peu));
    return T.faite ? `<div class="info vx-garde"><p>${esc(tacheAireTxt(T))}</p>${geste}${pli}</div>`
      : `<div class="warn vx-alert"><div class="vx-al"><p>${esc(tacheAireTxt(T)).replace(/^Aucun[^.]*\./, "<strong>$&</strong>")}</p>${geste}${pli}</div></div>`;
  }
  const txt = vxVoieNote() && !peu ? VX_VOIE_TXT(store.get("profile", null).serie) : peu ? vxPeuTxt(peu) : VX_MSG.aucune_securite;
  return `<div class="warn vx-alert"><div class="vx-al"><p>${esc(txt).replace(/^Aucun[^.]*\./, "<strong>$&</strong>")}</p><p class="vx-agir no-print">${vxAgir()}</p>${vxPourquoi(L, vx, true)}</div></div>`;
}
const VX_VOIE_TXT = (serie) => `Aucun vœu de sécurité solide dans votre liste. Indiquez d'abord votre ${serie === "bp" ? "spécialité de bac pro" : "série"} : nous pourrons en reconnaître plus. Parlez-en aussi à votre professeur principal.`;
// one net and nothing else kept: the guide asks for two, so does this box
function vxFilet(L, vx) {
  const p = store.get("profile", null), T = p && typeof p === "object" && !Array.isArray(p) ? tacheAire(L, vx, vxProfile(p)) : null;
  vxTache = T;
  return `<div class="info vx-filet"><span>${esc(filetTxt(L, vx))}${T && T.etat === "deux" ? `${T.petits + T.secteur ? ` ${esc(tacheAireEcartes(T))}` : ""} Gardez-en au moins un deuxième : un vœu de sécurité à confirmer ou un autre accès très ouvert.` : ""}</span>${vxPourquoi(L, vx, false)}</div>`;
}
// beside the button of « Compléter ma liste »: it counts the formations to confirm it opens, the task only the vœux that can be one of the two
// (48 and 19 in Clermont-Ferrand). Said there, in one sentence, while the box asks for two and the two numbers differ
let vxTache = null, cpReste = null;      // the task the box was last drawn for; what the button counts (aireReste)
// pure: why some of them do not count
const aireResteCause = (R, un) => {
  const s = un ? "" : "nt", dit = [R.petits ? `${un ? "a" : "ont"} trop peu d'élèves de votre bac` : "", R.secteur ? `limite${s} les candidats d'autres académies` : "", R.meme ? `double${s} un autre vœu` : ""].filter(Boolean);
  return dit.length > 1 ? `${dit.slice(0, -1).join(", ")} ou ${dit[dit.length - 1]}` : dit[0];
};
// pure: fewer than two count near the town, and the académie (R.ici) holds some: the sentence says how many, never a dead end
const aireResteMene = (R) => !!(R && R.ici && R.ici.n + R.ici.o && (R.plusieurs || R.n + R.o < AIRE_GARDE));
const aireResteOuverts = (o) => `${fmt(o)} accès très ouvert${o > 1 ? "s" : ""}`;
// « 15 des 58 »: the page that opens shows them all. `seule`: no sentence before it, so the reasons stand here
const aireResteIci = (R, seule) => {
  const { m, n, o } = R.ici, ou = R.proche ? "l'académie la plus proche" : "votre académie", un = m - n === 1;
  const sec = n ? `${fmt(n)} ${m > n ? `des ${fmt(m)} sécurités` : `sécurité${n > 1 ? "s" : ""}`} à confirmer` : "";
  const dit = `${[sec, o ? aireResteOuverts(o) : ""].filter(Boolean).join(" et ")} compte${n + o > 1 ? "nt" : ""}`;
  return seule ? `Pour les deux à garder, ${dit} dans ${ou}.${m > n ? ` ${un ? (n ? "L'autre" : "Celle à confirmer") : n ? "Les autres" : "Celles à confirmer"} ${aireResteCause(R.ici, un)}.` : ""}` : `Dans ${ou}, ${dit}.`;
};
// pure: R.plusieurs: the buttons of several places, each with its own number. The reasons of the student's own académie first, the ones found only elsewhere apart
function aireResteLieux(R) {
  const I = R.ici, ici = I ? I.m - I.n : 0, x = R.m - R.n, hors = "Hors de votre académie, ", ne = (un) => `ne compte${un ? "" : "nt"} pas parmi les deux à garder`;
  if (x < 1) return "";
  if (I && !ici) return `${hors}${x === 1 ? "l'une d'elles" : "certaines"} ${ne(x === 1)}. Elle${x === 1 ? "" : "s"} ${aireResteCause(R, x === 1)}.`;
  const S = I || R, un = S.m - S.n === 1, E = I ? { petits: I.petits ? 0 : R.petits, secteur: I.secteur ? 0 : R.secteur, meme: I.meme ? 0 : R.meme } : {}, e = I ? E.petits + E.secteur + E.meme : 0;
  return [`${un ? "L'une d'elles" : "Certaines"} ${ne(un)} : elle${un ? "" : "s"} ${aireResteCause(S, un)}.`, aireResteMene(R) ? aireResteIci(R) : "", e ? `${hors}${e === 1 ? "une autre" : "certaines"} ${aireResteCause(E, e === 1)}.` : ""].filter(Boolean).join(" ");
}
function aireResteTxt(R) {
  const x = R ? R.m - R.n : 0, un = x === 1, mene = aireResteMene(R);
  if (R && R.plusieurs) return aireResteLieux(R);
  if (x < 1) return mene ? aireResteIci(R, true) : "";
  const n = R.n ? `${fmt(R.n)} des ${fmt(R.m)} à confirmer compte${R.n > 1 ? "nt" : ""}` : R.m > 1 ? `aucune des ${fmt(R.m)} à confirmer ne compte` : "la sécurité à confirmer ne compte pas";
  // none or one to confirm counts, but the very open ones make the two: said too, or the button would look useless
  const suite = mene ? ` ${aireResteIci(R)}` : R.n < AIRE_GARDE && R.o ? ` ${R.n ? "" : "Mais "}${aireResteOuverts(R.o)} compte${R.o > 1 ? "nt" : ""}${R.n ? " aussi" : ""}.` : "";
  return `Pour les deux à garder, ${n} : ${R.n ? (un ? "l'autre" : "les autres") : un ? "elle" : "elles"} ${aireResteCause(R, un)}.${suite}`;
}
function cpResteDire() {
  const z = document.getElementById("cp-autour"), t = vxTache && vxTache.etat === "deux" && cpReste ? aireResteTxt(cpReste) : "";
  if (!z) return;
  let p = z.querySelector("#cp-reste"), a = z.querySelector("#cp-acad");
  const b = z.querySelector("[data-cp-autour]"), ou = t && aireResteMene(cpReste) ? cpReste.ou : null;      // several places: the académie has its button already
  if (b) b.setAttribute("aria-describedby", t ? "cp-compte cp-reste" : "cp-compte");
  if (!ou && a) a.remove();
  if (!t) { if (p) p.remove(); return; }
  if (!p) { p = document.createElement("p"); p.id = "cp-reste"; p.className = "small"; z.append(p); }
  if (p.textContent !== t) p.textContent = t;
  if (!ou || a) return;
  a = document.createElement("div"); a.id = "cp-acad";
  a.innerHTML = `<button type="button" class="btn-sec" aria-describedby="cp-reste">${esc(ou.nom)}</button>`;
  a.firstElementChild.onclick = () => ouvreProche(ou.lieu, ou.payant);
  z.append(a);
}
// the box that took the place of another one is read out once, politely: the same words are never said again when the list is drawn again
let vxDit = "";
function vxBoiteDire(box) {
  const p = box.querySelector("p, span"), t = p ? p.textContent.trim() : "";
  if (t && t !== vxDit) { vxDit = t; dire(t); }
}
// the area is counted after the page is drawn: the alert, the checklist, the strip and the guide's card are then read again, the fold and the focus kept
async function vxAireRelire(L, vx, prof, marker, qs) {
  const p = vxProfile(prof), avant = tacheAire(L, vx, p);
  try { await aireSolides(p, vx, qs); } catch (_) { return; }
  const T = tacheAire(L, vx, p), box = $view.querySelector(".vx-read .vx-alert, .vx-read .vx-garde, .vx-read .vx-filet");
  if ($view.dataset.rendered !== marker || JSON.stringify(avant) === JSON.stringify(T)) return;
  if (box) {
    const ouvert = box.querySelector("details[open]"), on = box.contains(document.activeElement), agir = on && document.activeElement.closest(".vx-agir");
    const t = document.createElement("template"); t.innerHTML = L.filets ? vxFilet(L, vx) : vxAlerte(L, vx, vxPeuPublie(vx));
    const neuf = t.content.firstElementChild, pli = neuf.querySelector("summary"); box.replaceWith(neuf);
    if (ouvert && pli) pli.parentElement.open = true;
    const la = on && ((agir && neuf.querySelector(".vx-agir > *")) || pli);
    if (la) la.focus({ preventScroll: true });
    bindVxAgir(); vxBoiteDire(neuf);
  }
  const li = $view.querySelector("[data-vf-securite]");
  if (li && !L.filets) li.innerHTML = T ? vfAireTxt(T) : VF_AUCUNE;
  cpResteDire(); bandeauRelu(); guideCardRefresh();
}
// the strip drawn again with its alert gone or back: the keyboard stays on the link it was on, or on the one before
function bandeauRelu() {
  const liens = () => [...document.querySelectorAll("#profile-bar a, #profile-bar button")], i = liens().indexOf(document.activeElement);
  profileBar.render();
  if (i >= 0) { const l = liens(); (l[i] || l[l.length - 1]).focus({ preventScroll: true }); }
}
const VF_AUCUNE = "Aucun vœu de votre liste n'est une sécurité solide pour votre profil. Voyez « Compléter ma liste » sur cette page.";
const vfAireTxt = (T) => esc(T.faite ? `Votre liste garde ${tacheAireGardes(T)}, sans sécurité solide. Parlez-en à votre professeur principal.` : tacheAireTxt(T));
// the suggestions just below; when they hold no solid one, the button that says what the search would open, or the places that hold some
function bindVxAgir() {
  // the solid ones of the académie alone: the page that opens holds the very number the button gave
  const s = $view.querySelector("[data-vx-solides]");
  if (s) s.onclick = () => ouvreProche({ t: "acad", v: carteAcadDe(vxProfile(store.get("profile", null) || {})), solides: true }, false);
  const b = $view.querySelector("[data-vx-agir]");
  if (!b) return;
  b.onclick = () => {
    const c = document.getElementById("vx-completer"), la = c && c.querySelector("#cp-aucune") && c.querySelector("#cp-autour button, #cp-autour a");
    if (!c) return;
    if (!la) c.tabIndex = -1;
    (la || c).focus({ preventScroll: true }); (la || c).scrollIntoView({ block: la ? "center" : "start" });
  };
}
function vxMessages(L, phone, vx) {
  // audit 8 eighth pass (Inès M1): the alert is a flex box (its « ! » mark): its words sit in ONE block, so a quote's link never
  // becomes a column of its own; its reason names the reliability the rows show (Inès M2), never only « moins de 10 admis »
  const peu = vxPeuPublie(vx);
  vxTache = null;      // a list with a solid one draws no such box: nothing of the former list is left
  const one = (m) => (m.code === "aucune_securite" ? vxAlerte(L, vx, peu) : m.code === "filet_ouvert" ? vxFilet(L, vx)
    : `<div class="${m.niveau === "warn" ? "warn" : "info"}"><span>${esc(VX_MSG[m.code] || "")}${m.code === "hors_carte" && lpsListe(vx) ? ` ${lpsListe(vx)}` : ""}</span></div>`);
  const open = L.messages.filter((m) => m.niveau === "warn" || m.code === "aucune_securite" || m.code === "filet_ouvert"), info = L.messages.filter((m) => !open.includes(m));
  if (!phone || info.length < 2) return L.messages.map(one).join("");
  return `${open.map(one).join("")}<details class="vx-infos"><summary class="small">${fmt(info.length)} remarques sur votre liste</summary>${info.map(one).join("")}</details>`;
}
// audit 7 round 4 (Sarah): three IFSI of one regroupement carried the same name in the list's lines: a name two vœux of the list
// share takes its detail (the complement, else the town), and the code when even that is shared: never the same words twice
function vxNoms(vs) {
  const count = (xs) => xs.reduce((m, x) => m.set(x, (m.get(x) || 0) + 1), new Map());
  const base = count(vs.map((v) => v.etablissement || ""));
  const named = vs.map((v) => [v, base.get(v.etablissement || "") > 1
    ? `${v.etablissement || "Formation"} – ${[v.complement, v.ville].filter(Boolean).join(", ") || `formation ${v.cod_aff_form}`}` : (v.etablissement || `Formation ${v.cod_aff_form}`)]);
  // audit 7 round 6 (Yanis): two BTS of one lycée share « Services, Lille »: the speciality (« Négociation et digitalisation… ») tells
  // them apart before a code ever does
  const again = count(named.map(([, t]) => t));
  const named2 = named.map(([v, t]) => [v, again.get(t) > 1 && v.filiere && !(v.complement || "").includes(v.filiere)
    ? `${v.etablissement || "Formation"} – ${[v.filiere, v.complement, v.ville].filter(Boolean).join(", ")}` : t]);
  const last = count(named2.map(([, t]) => t));
  return Object.fromEntries(named2.map(([v, t]) => [v.cod_aff_form, last.get(t) > 1 ? `${t} (code ${v.cod_aff_form})` : t]));
}
function vxTitre(voeux) {
  const n = (voeux || []).length, nVx = vxCompte(voeux);
  return nVx === n ? (n === 1 ? "Mon vœu" : `Mes ${fmt(n)} vœux`) : `Mes ${fmt(n)} formation${Number(n) > 1 ? "s" : ""} (${fmt(nVx)} vœu${nVx > 1 ? "x" : ""} sur Parcoursup)`;
}
function vmNote(g) {
  if (!vmKey(g)) return "";
  if (g.regle === true && g.limite !== true) return `<p class="small vm-note">Sur Parcoursup, les formations «&nbsp;${esc(g.nom)}&nbsp;» comptent pour un seul vœu. Vous pouvez en choisir plusieurs, sans limite. ${SOUS_VOEUX_LIEN}</p>`;
  if (g.limite === true) return `<p class="small vm-note">Sur Parcoursup, les formations «&nbsp;${esc(g.nom)}&nbsp;» (hors apprentissage) comptent pour un seul vœu, avec ${SOUS_VOEUX.parVoeu} établissements au plus. ${SOUS_VOEUX_LIEN}</p>`;
  return `<p class="small vm-note">Sur Parcoursup, cette formation est un sous-vœu du vœu multiple «&nbsp;${esc(g.nom)}&nbsp;» (${fmt(g.n_formations)} formation${Number(g.n_formations) > 1 ? "s" : ""}, nom écrit sur sa fiche) : avec les autres formations de ce vœu, elle compte pour un seul vœu.</p>`;
}
function verifierCard(ids, f, cal, opts) {
  if (!f || !Array.isArray(f.voeux)) return "";
  const R = (cal && cal.regles) || {}, noms = opts.noms || {}, today = opts.today || localIso();
  const nom = (c) => `« ${esc(noms[c] || `formation ${c}`)} »`;
  const ok = '<span class="vf-st vf-ok">Fait</span>', look = '<span class="vf-st vf-look">À vérifier</span>', info = '<span class="vf-st vf-info">À savoir</span>';
  const li = (st, html) => `<li>${st}<div>${html}</div></li>`;
  const items = [];
  const n = f.voeux.length, app = f.voeux.filter((v) => v.apprentissage), nApp = vxCompte(app);
  const nVx = vxCompte(f.voeux), nSco = vxCompte(f.voeux.filter((v) => !v.apprentissage));
  const max = Number.isInteger(R.voeux_max) ? R.voeux_max : null, maxApp = Number.isInteger(R.apprentissage_max) ? R.apprentissage_max : null;
  const compte = vxCompteTxt(n, nVx);
  items.push(li(max === null ? info : nSco <= max ? ok : look, `Votre liste compte ${compte}${nApp ? `, dont ${fmt(nApp)} en apprentissage` : ""}. ${max !== null
    ? `Parcoursup accepte jusqu'à ${fmt(max)} vœux, sans les classer.` : "Vérifiez le nombre de vœux permis sur parcoursup.gouv.fr."}${maxApp !== null
    ? ` Vous pouvez ajouter jusqu'à ${fmt(maxApp)} vœux en apprentissage en plus.` : ""}`));
  for (const x of vxParamedical(f.voeux)) items.push(li(look, `${vxParamedicalTxt(x)} ${SOUS_VOEUX_LIEN}`));
  // the vœux multiples the fiches name: one line per group of the list, its formations named
  const vms = [];
  for (const v of f.voeux) {
    const k = vmKey(v.voeu_multiple);
    if (k === null) continue;
    const g = vms.find((x) => x.k === k);
    if (g) g.v.push(v); else vms.push({ k, g: v.voeu_multiple, v: [v] });
  }
  // the seven families grouped by the official rule: a line per speciality the list holds twice or more, then their number
  const sous = vxSous(f.voeux), nSous = sous.reduce((t, x) => t + x[1], 0), nEtabs = sous.reduce((t, x) => t + x[2], 0);
  for (const x of vms) {
    if (x.g.regle === true && x.g.limite !== true) {
      if (x.v.length > 1) items.push(li(info, `«&nbsp;${esc(x.g.nom)}&nbsp;»&nbsp;: un seul vœu pour ${x.v.map((v) => nom(v.cod_aff_form)).join(", ")}.`));
      continue;
    }
    if (x.g.limite === true) {
      const [, k, e] = sous.find(([m]) => m === x.g.nom) || [0, 0, 0], trop = k > SOUS_VOEUX.parVoeu;
      if (x.v.length > 1) items.push(li(trop ? look : info, `«&nbsp;${esc(x.g.nom)}&nbsp;»&nbsp;: un seul vœu et ${vxSousTxt(k, e)}.${trop ? ` Parcoursup en accepte ${SOUS_VOEUX.parVoeu} par vœu.` : ""}${k < x.v.length ? " Les options d'un même lycée ne comptent qu'une fois." : ""} Dans votre liste&nbsp;: ${x.v.map((v) => nom(v.cod_aff_form)).join(", ")}.`));
      continue;
    }
    items.push(li(info, x.v.length > 1
      ? `${x.v.map((v) => nom(v.cod_aff_form)).join(", ")}&nbsp;: sous-vœux du même vœu multiple «&nbsp;${esc(x.g.nom)}&nbsp;» (nom écrit sur leurs fiches Parcoursup). Ensemble, ils comptent pour un seul vœu.`
      : `${nom(x.v[0].cod_aff_form)}&nbsp;: sous-vœu du vœu multiple «&nbsp;${esc(x.g.nom)}&nbsp;» (${fmt(x.g.n_formations)} formation${Number(x.g.n_formations) > 1 ? "s" : ""}, nom écrit sur sa fiche Parcoursup). Les autres formations de ce vœu compteraient avec elle pour un seul vœu.`));
  }
  // no speciality twice = as many sous-vœux as vœux: neither limit can be passed before the 10 vœux, so nothing is said
  if (sous.some((x) => x[1] > 1)) items.push(li(nSous > SOUS_VOEUX.total || sous.some((x) => x[1] > SOUS_VOEUX.parVoeu) ? look : ok, `Votre liste compte ${vxSousTxt(nSous, nEtabs)} en ${SOUS_VOEUX.familles}. Parcoursup en accepte ${SOUS_VOEUX.total} au total, ${SOUS_VOEUX.parVoeu} par vœu. Le compteur de votre dossier Parcoursup fait foi. ${SOUS_VOEUX_LIEN}`));
  if (nSous || f.voeux.some((v) => v.paramedical === "soins infirmiers")) items.push(li(info, `<details><summary>Si vous êtes de nationalité étrangère</summary>Des limites plus basses peuvent s'appliquer si vous n'avez pas la nationalité d'un pays de l'Union européenne, de l'Espace économique européen, de la Suisse, de Monaco ou d'Andorre. ${SOUS_VOEUX_LIEN}</details>`));
  const conc = f.voeux.filter((v) => typeof v.concours === "string" && v.concours && vmKey(v.voeu_multiple) === null);
  if (conc.length) {
    // Codex (PR #99): formations of DIFFERENT concours never share a vœu: one line per NAMED concours; « Concours commun » names
    // no concours, so each of those formations stands alone
    const groups = [];
    for (const v of conc) {
      const g = v.concours !== "Concours commun" && groups.find((x) => x.nom === v.concours);
      if (g) g.v.push(v); else groups.push({ nom: v.concours, v: [v] });
    }
    for (const g of groups) {
      const k = g.v.length > 1;
      items.push(li(look, `${g.v.map((v) => nom(v.cod_aff_form)).join(", ")} (${esc(g.nom)})&nbsp;: ${k
        ? "ces formations recrutent par le même concours. Sur Parcoursup, elles peuvent compter comme sous-vœux d'un même vœu. Vérifiez sur leurs fiches."
        : "cette formation recrute par un concours commun. Sur Parcoursup, elle peut compter comme sous-vœu d'un vœu multiple. Vérifiez sur sa fiche."}`));
    }
  } else if (R.sous_voeux === true && !vms.length) {
    items.push(li(info, "Pour certaines formations, Parcoursup permet aussi des sous-vœux. La fiche de chaque formation le précise."));
  }
  const gone = f.voeux.filter((v) => v.dans_carte === false && !v.pas_encore);
  if (gone.length && f.carte_suivie) {
    // owner, 2026-12-22 (carte_suivie): off the newest map = out of the lists; « à vérifier » since 31 December 2026
    items.push(li(look, `${gone.map((v) => nom(v.cod_aff_form)).join(", ")}&nbsp;: absente${gone.length > 1 ? "s" : ""} de la carte des formations Parcoursup ${esc(f.carte_session || "")}, à vérifier. ${gone.length > 1 ? "Elles ont pu fermer, changer de nom ou être réorganisées. Demandez aux établissements si elles sont toujours proposées." : "Elle a pu fermer, changer de nom ou être réorganisée. Demandez à l'établissement si elle est toujours proposée."}`));
  } else if (gone.length) {
    // audit 7 round 4 (Sarah): a formation gone from the map whose (older) fiche names a vœu multiple of the list is counted apart
    // (the group is the SAME fiche campaign, multiples.compte): said, with the reason, never merged by hand
    const apart = gone.filter((v) => vmKey(v.voeu_multiple) !== null && vms.some((x) => x.g.nom === v.voeu_multiple.nom && x.g.session !== v.voeu_multiple.session));
    items.push(li(look, `${gone.map((v) => nom(v.cod_aff_form)).join(", ")}&nbsp;: absente${gone.length > 1 ? "s" : ""} de la carte des formations Parcoursup ${esc(f.carte_session || "")}&nbsp;: ${gone.length > 1 ? ABSENTE_POURQUOI.replace(/^elle a/, "elles ont").replace("être regroupée", "être regroupées") : ABSENTE_POURQUOI}. Vérifiez sur Parcoursup qu'${gone.length > 1 ? "elles existent" : "elle existe"} toujours.${apart.map((v) => ` ${nom(v.cod_aff_form)} porte le nom du vœu multiple «&nbsp;${esc(v.voeu_multiple.nom)}&nbsp;», mais sa fiche date de la campagne ${esc(v.voeu_multiple.session)}&nbsp;: elle est comptée à part. Si elle existe toujours dans ce vœu, elle compte avec les autres pour un seul vœu.`).join("")}`));
  } else if (f.carte_session) {
    // audit 8 sixth pass (M2): once the next campaign's map is open (official calendar), the older map proves nothing: « à vérifier »
    const nx = f.carte_suivante, opened = nx && /^\d{4}-\d{2}-\d{2}$/.test(nx.debut || "") && new Date().toISOString().slice(0, 10) >= nx.debut;
    if (opened) items.push(li(look, `Vos vœux figuraient dans la carte des formations Parcoursup ${esc(f.carte_session)}. Vérifiez-les sur la carte ${esc(nx.campagne)}, ouverte le ${esc(frDate(nx.debut))}.`));
    else items.push(li(ok, `Tous vos vœux figurent dans la carte des formations Parcoursup ${esc(f.carte_session)}.`));
  }
  const TA = opts.securite === "aucune" && opts.tache ? opts.tache() : null;
  if (opts.securite === "aucune") items.push(li(look, `<span data-vf-securite>${TA ? vfAireTxt(TA) : opts.unePage ? `Aucun vœu de votre liste n'est une sécurité solide pour votre profil. La carte « Compléter ma liste » de <a href="#/voeux">Mes vœux</a> en cherche.` : VF_AUCUNE}</span>`));
  else if (opts.securite === "filet") items.push(li(look, "Aucune sécurité solide dans votre liste, mais au moins une licence à l'accès très ouvert sert de filet. Cela décrit l'entrée, pas la réussite en première année."));
  else if (opts.securite === "ok") items.push(li(ok, "Votre liste contient au moins une sécurité solide pour votre profil : un repère tiré des admis passés, pas une promesse d'admission."));
  if (f.ifsi) ifsiRegles(f.ifsi.test, f.ifsi.max).forEach((x) => items.push(li(look, `Vœu en IFSI&nbsp;: ${x}`)));
  const P = projetLoad(), nDraft = ids.filter((c) => P[c] && P[c].brouillon).length;
  const unit = nVx === n ? ["vœu", "vœux"] : ["formation", "formations"];   // audit PR 7: a list with sub-wishes counts formations here
  items.push(li(nDraft === n ? ok : look, `${fmt(nDraft)} ${unit[nDraft > 1 ? 1 : 0]} sur ${fmt(n)} ${nDraft > 1 ? "ont" : "a"} un brouillon de projet de formation motivé. <a href="#/projet">Préparer mes projets</a>`));
  const fin = listeDate(cal, "fin_voeux"), conf = listeDate(cal, "confirmation");
  const jour = (iso) => frDate(iso);          // « jeudi 1er avril » (fr1er, the calendar's own formatter)
  const when = (iso) => (iso ? `<strong>${esc(jour(iso))}</strong><span class="rel-jour"> (${esc(listeJours(iso, today))})</span>` : "date à vérifier sur parcoursup.gouv.fr");
  items.push(li(info, `Dernier jour pour formuler vos vœux&nbsp;: ${when(fin)}.${R.apprentissage_apres === true ? " En apprentissage, vous pourrez encore en formuler ensuite." : ""}`));
  items.push(li(info, `Dernier jour pour compléter votre dossier et confirmer vos vœux&nbsp;: ${when(conf)}. Un vœu se confirme sur Parcoursup, pas ici.${fin || conf ? ' <a href="/api/calendrier.ics">Ajouter ces dates à mon agenda</a>' : ""}`));
  const next = cal ? calLine(cal, today) : "";                          // PR T8: the next official step, with the deadlines
  return `<section class="card" id="vx-verifier"><h2>Avant de confirmer sur Parcoursup</h2>
    ${next ? `<p class="cal-next small no-print" data-cal-next>${next}</p>` : ""}
    <ul class="vf-list">${items.join("")}</ul>
    <p class="muted small">SupCompass ne voit pas votre dossier Parcoursup&nbsp;: ces repères ne remplacent pas la confirmation de chaque vœu. Règles et dates lues sur le calendrier officiel Parcoursup${cal && cal.campagne ? ` ${esc(cal.campagne)}` : ""}, qui fait foi.</p></section>`;
}
// audit 14 (Antigravity v8): the checklist said « aucune sécurité solide » and forgot the net the alert above it names
const verifSecurite = (L) => (L.securite_sure ? "ok" : (L.messages || []).some((m) => m.code === "filet_ouvert") ? "filet" : "aucune");
async function loadVerifier(ids, marker, opts) {
  const box = $view.querySelector("#vx-verifier");
  let f, cal;
  try {
    [f, cal] = await Promise.all([apiKept(`/api/liste/verifier?${new URLSearchParams({ ids: ids.join(",") })}`), calLoad().catch(() => null)]);
  } catch (e) {
    if ($view.dataset.rendered === marker && box && box.isConnected) {      // audit 10, PR 8: the card vanished without a word
      box.innerHTML = panneHtml("La vérification avant de confirmer n'a pas pu être chargée.");
      panneBind(box, () => loadVerifier(ids, marker, opts));
    }
    return;
  }
  if ($view.dataset.rendered !== marker || !box || !box.isConnected) return;   // the student left or changed the list meanwhile
  box.outerHTML = verifierCard(ids, f, cal, opts);
}

// "Compléter ma liste" (owner, 2026-11-10): with no sure safety in the list, safety vœux of the same filières, read by the
// server with Plan B's rules (same programme, a solid reading, 2 per establishment, académie then distance, paid private
// institutions only on request and flagged). Zones of past admitted cohorts: never a chance.
let vxCompleterSeq = 0;
// PR T5: two words on a suggestion, never a filter: a formation taught entirely at a distance (it comes last, voeux.remote), and one
// far from the student's vœux of its filière and outside the académie (voeux.loin, page twin loinDe)
const CP_REMOTE_HELP = "La fiche Parcoursup indique un enseignement entièrement à distance : pas de cours sur place.";
const cpRemote = (f) => (f && f.distance === "totale" ? ` · <span class="badge warnb" title="${esc(CP_REMOTE_HELP)}">entièrement à distance</span>` : "");
const cpLoin = (f) => (f && f.loin ? ` · <span class="badge" title="${esc(`À plus de ${LOIN_KM} km du plus proche de vos vœux, hors de votre académie.`)}">loin de vos vœux</span>` : "");
// A1 left open (2026-12-12): the card's heading, from the filières it read (pure: red team OV3 runs it with Node). No filière
// with a suggestion = « pas de sécurité solide » (sprint A1); only SOME without = the heading counts the filières with one
// and one line says where to look for the others (never the plain « possibles » above an empty filière); no figure
function cpPartiel(filieres) {
  const n = filieres.length, vides = filieres.filter((g) => !g.formations.length).length;
  if (n && vides === n) return { head: "pas de sécurité solide dans ces filières", note: "" };
  if (!n) return { head: "pas de filière à lire", note: "" };
  if (!vides) return { head: "des vœux de sécurité possibles", note: "" };
  return { head: `des vœux de sécurité possibles dans ${fmt(n - vides)} des ${fmt(n)} filières de vos vœux`,
    note: `<p class="small" id="cp-partiel">Dans ${vides > 1 ? `${fmt(vides)} filières de vos vœux` : "une filière de vos vœux"}, aucune autre formation n'est une sécurité solide pour votre profil : ${vides > 1 ? "elles sont indiquées" : "elle est indiquée"} plus bas. Pour en trouver ailleurs, <a href="#/parcours">« Où je me situe »</a> montre les filières qui recrutent le plus votre bac.</p>` };
}
// audit 8 tenth pass (Léa M2): a formation reached through several filières of the list (a related filière, a double licence)
// was suggested under each, with each filière's own nearest vœu (91, 94, 68 km): shown ONCE, under the first filière that
// suggests it, with the nearest of all the list's vœux (the smallest distance served for it)
function cpDedup(filieres) {
  // Codex (PR 250): the nearest distance AND the « far » flag reconciled: a formation near the vœux of ANY of its filières is
  // never far (voeux.loin is « far from the nearest vœu of its filière »: near for one filière is near for the student)
  const best = new Map(), loin = new Map();
  for (const g of filieres) for (const f of g.formations) {
    const k = f.cod_aff_form, b = best.get(k);
    if (b === undefined || (f.km != null && (b == null || f.km < b))) best.set(k, f.km != null ? f.km : (b === undefined ? null : b));
    loin.set(k, (loin.has(k) ? loin.get(k) : true) && !!f.loin);
  }
  const seen = new Set();
  return filieres.map((g) => {
    const kept = g.formations.filter((f) => !seen.has(f.cod_aff_form) && seen.add(f.cod_aff_form));
    const sous = (g.atteignables || []).filter((f) => !best.has(f.cod_aff_form) && !seen.has(f.cod_aff_form) && seen.add(f.cod_aff_form));
    return { ...g, formations: kept.map((f) => ({ ...f, km: best.get(f.cod_aff_form), loin: loin.get(f.cod_aff_form) })), deja: g.formations.length - kept.length, ...(g.atteignables ? { atteignables: sous } : {}) };
  });
}
// audit 8 lot B: the suggestions near the student's vœux (or in the académie), then the far ones, each in the order served
const cpSplit = (fs) => ({ proches: fs.filter((f) => !f.loin), loin: fs.filter((f) => f.loin) });
const carteAcadDe = (p) => (p && typeof p.academie === "string" && p.academie && p.academie !== "Etranger" ? p.academie : "");
// sprint 13.1 (audit 12: the button opened « 0 formation » for a bac général at the rattrapage, and never said how few were solid): what it
// opens is counted before, on the search page's own answers (the layer, the zones), which that page then reads from the memory. « Accès
// très ouvert » is ticked with the sécurités for a bac général, for whom it is a net (voeux.filet); nothing there = the places around, counted
// the marker is read in the student's own académie: while a bac général has not given it, « unknown » is never printed « none »
const ouvertMuet = (prof) => !!prof && prof.serie === "bg" && !prof.academie;
const procheZones = (prof) => (prof && prof.serie === "bg" && prof.academie ? ["securite", "confirmer", "ouvert"] : ["securite", "confirmer"]);
const CP_ACAD = '<a class="btnlink" href="#/profil">Indiquer mon académie</a>';
const cpOuvertMuet = (prof) => (ouvertMuet(prof) ? `<p class="small">Certaines licences ont aussi un « accès très ouvert ». Ce repère dépend de votre académie, et vous ne l'avez pas indiquée : nous ne pouvons pas encore les compter.</p><div class="cp-ou">${CP_ACAD}</div>` : "");
const aireOu = (home, acad) => (home && isNum(home.lat) && isNum(home.lon) ? `à moins de ${fmt(CARTE_KM_DEFAULT)} km de ma ville` : acad ? "de mon académie" : "");
const cpAutourNom = (ou, ouvert, n) => (!ouvert || (n && !n.ouvert) ? `Voir les vœux de sécurité ${ou}`
  : n && !n.securite && !n.confirmer ? `Voir ${n.ouvert > 1 ? `les ${fmt(n.ouvert)} accès très ouverts` : "l'accès très ouvert"} ${ou}` : `Voir les sécurités et les accès très ouverts ${ou}`);
function cpAutour(filieres, home, acad, prof) {
  if (filieres.some((g) => cpSplit(g.formations).proches.length)) return "";
  const ou = aireOu(home, acad);
  // neither a town nor an académie: nothing can be counted around the student, so the card asks for the académie (« Étranger » is an answer)
  if (!ou) return prof && !prof.academie ? `<div class="cp-autour" id="cp-autour"><p class="small">Indiquez votre académie : nous pourrons alors chercher des vœux plus sûrs autour de vous, dans toutes les filières.</p><div class="cp-ou">${CP_ACAD}</div></div>` : "";
  return `<div class="cp-autour" id="cp-autour"><button type="button" class="btn-sec" data-cp-autour aria-describedby="cp-compte">${cpAutourNom(ou, procheZones(prof).includes("ouvert"), null)}</button> <span class="small muted" id="cp-compte">Dans toutes les filières, les sécurités solides d'abord.</span>${cpOuvertMuet(prof)}</div>`;
}
const aireTotal = (n) => n.securite + n.confirmer + n.ouvert;
// « 1 solide, 22 à confirmer »: the two are never added up without a word
const aireTxt = (n, ouvert) => [n.securite ? `${fmt(n.securite)} solide${n.securite > 1 ? "s" : ""}${aireLoin(n.securite, n.loin, "toutes")}` : "aucune solide", `${n.confirmer ? fmt(n.confirmer) : "aucune"} à confirmer`,
  ...(ouvert && n.ouvert ? [`${fmt(n.ouvert)} accès très ouvert${n.ouvert > 1 ? "s" : ""}`] : [])].join(", ");
// pure: the formations of the button's boxes, each in the box the search page puts it in (applyZones, then carteSorte), and whether the list
// would not count it among the two, and why (aireGardes): read on fewer than five admits of the bac, or a limit of the fiche that holds, or may hold
function aireLues(rows, Zr, prof) {
  const Z = carteZonesLocal(Zr, prof), petites = new Set(Z.petites || []), douteuses = new Set((Z.incertaines || []).concat([...petites])), ouvertes = new Set(prof.serie === "bg" ? Z.ouvertes || [] : []), out = [];
  const ecarte = (f) => (petites.has(f.cod_aff_form) ? "petits" : f.plafond && (!prof.academie || ailleurs(f.academie, prof.academie)) ? "secteur" : "");
  for (const f of rows) {
    if (f.stats === false) continue;
    if (ouvertes.has(f.cod_aff_form) && f.academie && prof.academie && !ailleurs(f.academie, prof.academie)) out.push([f, "ouvert", ecarte(f)]);
    else if (Z.zones[f.cod_aff_form] === "securite") out.push([f, douteuses.has(f.cod_aff_form) || (f.plafond && ailleurs(f.academie, prof.academie)) ? "confirmer" : "securite", ecarte(f)]);
  }
  return out;
}
// how many of them a place holds; `prive`: the fee-charging ones left out unless their box is ticked; `loin`: the solid ones entirely at a distance
function aireCompte(lues, lieu, payant) {
  const n = { securite: 0, confirmer: 0, ouvert: 0, prive: 0, loin: 0 };
  for (const [f, sorte] of lues) if (carteCommon(f, { lieu: null, autour: null, ...lieu })) { const k = f.statut === "prive" && !payant ? "prive" : sorte; n[k]++; if (k === "securite" && f.distance === "totale") n.loin++; }
  return n;
}
// pure: m: the formations to confirm these places hold, as the button counts them; n: the vœux they make among the two to keep; why the others do
// not; o: the « accès très ouvert » that count too. n and o: the task's own count (aireAutour: c, o), for these places
function aireReste(lues, lieux, payant) {
  const la = lues.filter(([f]) => (payant || f.statut !== "prive") && lieux.some((x) => carteCommon(f, { lieu: null, autour: null, ...x }))), vus = la.filter(([, sorte]) => sorte === "confirmer");
  const de = (k) => vus.filter(([, , ecarte]) => ecarte === k), bons = de(""), compte = (l) => vxCompte(l.map(([f]) => aireVoeu(f))), n = compte(bons);
  return { m: vus.length, n, o: compte(la.filter(([, sorte, ecarte]) => sorte === "ouvert" && !ecarte)), petits: de("petits").length, secteur: de("secteur").length, meme: bons.length - n, plusieurs: lieux.length > 1 };
}
// the places offered when the student's own holds none: the académie (around a town), the two nearest académies that hold some, then France
function aireOffres(lues, rows, home, acad, payant) {
  const ici = home || acadCentre(rows, acad), out = [], n = (lieu) => aireCompte(lues, lieu, payant), de = (a) => ({ lieu: { t: "acad", v: a }, n: n({ lieu: { t: "acad", v: a } }) });
  if (home && acad) out.push(de(acad));
  const km = (a) => { const c = acadCentre(rows, a); return ici && c ? haversineKm(ici.lat, ici.lon, c.lat, c.lon) : 1e9; };
  const pres = [...new Set(lues.map(([f]) => f.academie))].filter((a) => a && a !== "Etranger" && a !== acad).map((a) => [km(a), a]).sort((x, y) => x[0] - y[0] || (x[1] < y[1] ? -1 : 1));
  out.push(...pres.map(([, a]) => de(a)).filter((x) => aireTotal(x.n)).slice(0, 2));
  const tout = { lieu: null, n: n({}) }, max = Math.max(0, ...out.map((x) => aireTotal(x.n)));
  return [...out, ...(aireTotal(tout.n) > max ? [tout] : [])].filter((x) => aireTotal(x.n));
}
function acadCentre(rows, acad) {
  let n = 0, lat = 0, lon = 0;
  for (const f of rows) if (acad && f.academie === acad && f.lat != null) { n++; lat += f.lat; lon += f.lon; }
  return n ? { lat: lat / n, lon: lon / n } : null;
}
// the layer and the zones of every formation, by the very requests and the very memory of the search page (viewCarte, loadZ)
function zonesDeTous(prof) {
  carteUI.cache = carteUI.cache || new Map();
  const garde = (k, make) => { if (!carteUI.cache.has(k)) carteUI.cache.set(k, make().catch((e) => { carteUI.cache.delete(k); throw e; })); return carteUI.cache.get(k); };
  const sq = prof.serie === "bg" ? `spe1=${encodeURIComponent(prof.spe1)}&spe2=${encodeURIComponent(prof.spe2)}` : `serie=${encodeURIComponent(prof.serie)}`;
  const vq = voieParam(prof), avg = lectureOf(prof).g !== null, band = bandParam(prof);
  return [garde("couche", () => api("/api/carte/couche").then(coucheDecode)),
    garde(`z|${CARTE_TOUS}|${sq}${vq}|${band}|${avg}`, () => api(`/api/carte/zones?diplome=${encodeURIComponent(CARTE_TOUS)}&${sq}${vq}&mention_bac=${encodeURIComponent(band)}${avg ? "&lecture=colonnes" : ""}`).then(lecturesDe))];
}
const aireLire = (prof) => Promise.all(zonesDeTous(prof)).then(([C, Z]) => ({ rows: C.rows, lues: aireLues(C.rows, Z, prof) }));
function ouvreProche(ou, payant) {
  carteUI.pendingProche = true; carteUI.procheOu = ou; carteUI.prochePayant = !!payant;
  store.set("carteSel", { d: [], m: {} }); carteUI.sel = null; location.hash = "#/carte";
}
// pure: what stands in the button's place when the student's own holds nothing: the other places, then the fee-charging schools near, apart
function aireVide(home, prof, prive, offres, payant) {
  const ouvert = procheZones(prof).includes("ouvert"), muet = ouvertMuet(prof);
  const hors = !payant && (prive || !offres.length) ? ", hors établissements privés payants" : "";
  const dit = `${home ? `À moins de ${fmt(CARTE_KM_DEFAULT)} km de votre ville` : "Dans votre académie"}${hors}, nous ne trouvons aucune sécurité${ouvert ? " ni accès très ouvert" : ""} pour votre profil`;
  const ailleurs = offres.length ? `<p class="small">${dit}. Il y en a ailleurs :</p><div class="cp-ou">${offres.map((x, i) => `<button type="button" class="btn-sec" data-cp-ou="${i}">${x.lieu ? esc(acadLieu(x.lieu.v)) : "Toute la France"} : ${aireTxt(x.n, ouvert)}</button>`).join("")}</div>`
    : `<p class="small">${dit}${muet ? "" : ", ni ailleurs en France"}. Votre professeur principal ou un CIO peut vous aider à élargir.</p>`;
  const payants = prive ? `<p class="small">Il y en a aussi dans des établissements privés payants ${home ? "près de votre ville" : "de votre académie"} :</p><div class="cp-ou"><button type="button" class="btn-sec" data-cp-ou="prive">Voir ${prive > 1 ? `les ${fmt(prive)} formations privées payantes` : "la formation privée payante"}</button></div>` : "";
  return { dit, html: ailleurs + payants + cpOuvertMuet(prof) };
}
// the button counts what it would open, once the page is drawn (`current`: still the same list); never an empty page
function bindAutour(box, prof, payant, current) {
  const zone = box.querySelector("#cp-autour"), b = zone && zone.querySelector("[data-cp-autour]");
  cpReste = null;      // never the count of the card before
  if (!b) return;
  const home = villeDepart(), acad = carteAcadDe(prof), ouvert = procheZones(prof).includes("ouvert"), ou = aireOu(home, acad), lieu = aireLieu(home, acad);
  let demande = null;
  const compte = () => (demande = demande || aireLire(prof).then(({ rows, lues }) => {
    const n = aireCompte(lues, lieu, payant);
    if (!current() || !zone.isConnected) return n;
    if (aireTotal(n)) {
      b.textContent = cpAutourNom(ou, ouvert, n);
      zone.querySelector("#cp-compte").textContent = `${aireTxt(n, ouvert).replace(/^./, (c) => c.toUpperCase())}, dans toutes les filières.`;
      // around a town: the académie's own count too, on the same answers, and the way to open it
      const a = home ? aireAcad(rows, home, acad) : "", la = a && aireLieu(null, a), mon = acad ? "de mon académie" : "de l'académie la plus proche";
      cpReste = { ...aireReste(lues, [lieu], payant), ...(la ? { ici: aireReste(lues, [la], payant), proche: !acad, ou: { lieu: la.lieu, payant, nom: cpAutourNom(mon, ouvert, aireCompte(lues, la, payant)) } } : {}) };
      cpResteDire();
      return n;
    }
    const la = zone.contains(document.activeElement), offres = aireOffres(lues, rows, home, acad, payant);
    const X = aireVide(!!home, prof, n.prive, offres, payant);
    // not one in the whole of France: the advice above no longer sends to a search that would stay empty
    const tri = box.querySelector("[data-cp-filtre]"), but = box.querySelector("[data-cp-but]");
    if (!lues.length && !ouvertMuet(prof) && tri && but) { tri.remove(); but.textContent = "Regardez aussi d'autres filières."; }
    zone.innerHTML = X.html;
    if (offres.length) { cpReste = { ...aireReste(lues, offres.map((x) => (x.lieu ? { lieu: x.lieu } : {})), payant), ...(offres[0].lieu && offres[0].lieu.v === acad ? { ici: aireReste(lues, [aireLieu(null, acad)], payant) } : {}) }; cpResteDire(); }
    zone.querySelectorAll("[data-cp-ou]").forEach((x) => { x.onclick = () => (x.dataset.cpOu === "prive" ? ouvreProche(null, true) : ouvreProche(offres[Number(x.dataset.cpOu)].lieu || "france", payant)); });
    if (la) { zone.tabIndex = -1; zone.focus({ preventScroll: true }); dire(X.dit); }
    return n;
  }));
  b.onclick = async () => {
    const mots = b.textContent;
    b.setAttribute("aria-disabled", "true"); b.textContent = "Recherche en cours…";
    let n = null;
    try { n = await compte(); } catch (_) { /* the search page says itself what could not be read */ }
    if (!current() || !b.isConnected) return;
    b.removeAttribute("aria-disabled");
    if (b.textContent === "Recherche en cours…") b.textContent = mots;
    if (!n || aireTotal(n)) ouvreProche(null, payant);
  };
  // 600 KB on a first visit, the ones of the page it opens: not on a line that asks to spare them
  if (!(navigator.connection && navigator.connection.saveData)) compte().catch(() => { demande = null; });
}
// 26 December 2026: no solid sécurité near the student in a filière of the list (a BUT TC for a bac techno): the filières that lead to
// the same jobs on Onisep's sheets (filieresProches, the search's « Proche de vos vœux ») are read, on request only: the layer and
// the zones are the search page's own answers, kept by the browser. The server then reads the few chosen ones as it reads any vœu
const CP_PROCHES_LUS = 12, CP_PROCHES_MAX = 3;
const cpCles = (f) => [`${f.diplome}|${f.groupe ?? ""}`, ...(f.nouvelle && f.diplome === "Licence Portail Santé (LPS)" ? [`Licence|${f.groupe ?? ""}`] : [])];
// pure: the codes to read, in order. `sans` = the vœux whose filières gave nothing near; Z = the zones of every formation, read for the
// profile. A bac techno or pro sees the licences last: few of them finish one (voeux.reussite_licence, said under the suggestions)
function cpProches(rows, P, sans, mes, Z, prof, payant) {
  const moi = new Set(mes), vides = new Set(sans), listees = rows.filter((f) => moi.has(f.cod_aff_form));
  const miennes = new Set(listees.flatMap(cpCles)), M = filieresProches(P, new Set(listees.filter((f) => vides.has(f.cod_aff_form)).flatMap(cpCles)));
  const douteuses = new Set([...(Z.incertaines || []), ...(Z.petites || []), ...(Z.hesitantes || [])]), out = [];
  for (const f of rows) {
    if (Z.zones[f.cod_aff_form] !== "securite" || douteuses.has(f.cod_aff_form) || f.stats === false || moi.has(f.cod_aff_form) || (f.statut === "prive" && !payant)) continue;
    const cle = cpCles(f)[0], s = miennes.has(cle) ? 0 : M.get(cle) || M.get(`${f.diplome}|`) || 0;
    if (s < PROCHE_MIN) continue;
    const kms = f.lat == null ? [] : listees.filter((v) => v.lat != null).map((v) => haversineKm(v.lat, v.lon, f.lat, f.lon));
    const km = kms.length ? Math.min(...kms) : null;
    if (!(km !== null && km <= LOIN_KM) && !(prof.academie && f.academie === prof.academie)) continue;
    out.push({ cod: f.cod_aff_form, s, km, apres: prof.serie !== "bg" && /licence/i.test(f.diplome || "") ? 1 : 0, ou: `${f.etablissement}|${f.ville}` });
  }
  out.sort((a, b) => a.apres - b.apres || b.s - a.s || (a.km ?? 1e9) - (b.km ?? 1e9) || (a.cod < b.cod ? -1 : 1));
  const par = {};
  return out.filter((x) => (par[x.ou] = (par[x.ou] || 0) + 1) <= 2).slice(0, CP_PROCHES_LUS);      // planb.MAX_PER_ETABLISSEMENT
}
// the reading of the chosen ones, by the route of Mes vœux: only a solid sécurité stays (another sector's limit, the 2027 map...)
async function cpProchesLire(sans, prof, payant) {
  const [C, Zr, P] = await Promise.all([...zonesDeTous(prof), INTERETS || api("/api/interets")]);
  INTERETS = P;
  const choix = cpProches(C.rows, P, sans, voeux.get(), carteZonesLocal(Zr, prof), prof, payant);
  if (!choix.length) return { fs: [], reussite: null };
  const d = voeuxLocal(await api(`/api/voeux?${vxQuery(choix.map((x) => x.cod), prof)}`), prof), by = new Map(d.voeux.map((v) => [v.cod_aff_form, v]));
  const fs = choix.map((x) => ({ x, v: by.get(x.cod) })).filter(({ v }) => v && v.status === "ok" && !v.hors_carte && v.zone === "securite" && !v.uncertain && !v.small_cohort)
    .slice(0, CP_PROCHES_MAX).map(({ x, v }) => ({ ...v, km: x.km === null ? null : Math.round(x.km), loin: false }));
  return { fs, reussite: d.reussite_licence };
}
// why a filière of the list gave no solid sécurité. Audit 12: « trop sélectif » was said of a licence that had called everybody: where a
// vœu of the filière, or a suggestion, is « Accès très ouvert », the share of admits is what is missing, not the access
function cpAucunePourquoi(filieres, vx, serie) {
  const parCode = new Map((vx || []).filter(Boolean).map((v) => [String(v.cod_aff_form), v]));
  const ouvert = (g) => (g.pour || []).some((c) => (parCode.get(String(c)) || {}).zone === "ouvert") || (g.atteignables || []).some((f) => f.zone === "ouvert");
  const n = filieres.filter(ouvert).length, peu = serie === "bg" ? "d'admis avaient votre profil" : `de ${SERIE_SHORT[serie]} y ont été admis`;
  const sel = `Soit l'accès y est trop sélectif pour une sécurité, soit trop peu ${peu} pour une lecture solide.`;
  const ouv = "Une licence à l'accès très ouvert n'est pas trop sélective : presque tous les candidats de votre bac pouvaient y recevoir une proposition. Mais trop peu d'admis y avaient votre niveau pour parler de sécurité.";
  return `Ce n'est pas un jugement sur votre dossier. ${n === filieres.length ? ouv : `${sel}${n ? ` ${ouv}` : ""}`}`;
}
async function loadCompleter(qs, marker, rate, paid, prof) {
  const box = () => document.getElementById("vx-completer");
  // Codex (PR #44): the paid toggle can fire twice before the first answer; only the LATEST request may draw the card
  const req = String(++vxCompleterSeq);
  if (box()) box().dataset.req = req;
  const current = () => $view.dataset.rendered === marker && box() && box().dataset.req === req;
  const q = new URLSearchParams(qs);
  q.set("paid", paid ? "1" : "0");
  const local = lectureOf(prof).g !== null;                            // R6: the page read the list itself: every candidate, read here
  if (local) q.set("pool", "true");
  let d;
  try { d = await apiKept(`/api/voeux/completer?${q}`); if (local) d = completerLocal(d, prof, prof.academie || null); } catch (e) {
    const la = current() && box().contains(document.activeElement);
    if (current()) box().innerHTML = `<p class="muted small">Suggestions indisponibles pour le moment.</p>`;
    if (la) gardeFocus(null, auClavier("#vx-h"));                       // the box ticked is gone with the suggestions
    return;
  }
  if (!current()) return;                     // the user navigated, changed the list or toggled again meanwhile
  if (!d.needed) { const la = box().contains(document.activeElement); box().remove(); if (la) gardeFocus(null, auClavier("#vx-h")); return; }
  const full = voeux.get().length >= voeux.MAX;
  // audit 7 round 4 (Léa): the list's own heading and figure (Mes vœux, the search card), never a second name for it
  const posHead = local ? "Admis sous votre moyenne" : "Admis avec votre mention ou moins", serie = vxProfile(prof).serie;
  const fsCp = cpDedup(d.filieres);
  const solides = fsCp.some((g) => cpSplit(g.formations).proches.length);
  const groupe = (g) => {
    const title = g.titre ? esc(g.titre) : `${g.fili ? `${esc(FILI_TXT[g.fili] || g.fili)} · ` : ""}${esc(g.filiere)}`;
    const row = (f) => {
      // audit 8 ninth pass (Léa F2): a suggestion reached through a related filière (a double licence's other part, an alias) names
      // its OWN title: « Licence · Economie » under « Licence · Mathématiques » read as a maths licence, twice
      const own = f.filiere && foldTxt(f.filiere) !== foldTxt(g.filiere || "") ? `<div class="small cp-titre">${f.fili ? `${esc(f.fili)} · ` : ""}${esc(f.filiere)}</div>` : "";
      return `<tr><td><a href="#/f/${esc(f.cod_aff_form)}">${esc(f.etablissement)}</a>${own}<div class="muted small">${f.complement ? `${esc(f.complement)} · ` : ""}${esc(f.ville)}${f.academie ? ` (${esc(acadLabel(f.academie))})` : ""}${paidBadge(f, " · ")}${cpRemote(f)}${cpLoin(f)}</div></td>
        <td data-label="Zone">${zoneBadge(f.zone || "securite", !!f.uncertain, f.large, null, fiabiliteOf({ ...f, zone: f.zone || "securite" }))}${f.hors_secteur && f.plafond ? secteurBadge(f.plafond) : ""}${zoneAxisNote(f, null, true)}</td>
        <td class="num" data-label="${rate}">${serie === "bg" ? tauxTousCell(f.taux_acces_ens, d.session, f.taux_suivant) : isNum(tauxZone(f)) ? `${fmt(tauxZone(f))} %` : "—"}</td>
        <td class="num" data-label="${posHead}">${cartePosFigure(vxPos(f, local), true, serie)}${vxPos(f, local) ? posAmb(f.zone) : ""}</td>
        <td class="num" data-label="Vœu le plus proche">${f.km != null ? `${fmt(f.km)} km` : "—"}</td>
        <td class="acts"><button type="button" class="small" data-vxadd="${esc(f.cod_aff_form)}"${full ? " disabled" : ""}>ajouter à mes vœux</button></td></tr>`;
    };
    const table = (fs) => `<div class="scroll"><table class="stack"><tr class="stack-head"><th>Formation</th><th>Zone pour votre profil</th><th class="num">${rate}${serie === "bg" ? "" : ` ${d.session}`}</th><th class="num">${posHead}</th><th class="num">Distance</th><th><span class="sr-only">Actions</span></th></tr>${fs.map(row).join("")}</table></div>`;
    // owner, 27 December 2026: without a solid sécurité near the student, the most reachable formations near them, said for what they are
    const sous = g.atteignables || [], suite = sous.slice(1);
    // folded when another filière of the card has a solid sécurité near: those come first, and the student's own list stays close
    const liste = sous.length ? `${table([sous[0]])}${suite.length ? `<details class="cp-more"><summary>Voir ${suite.length > 1 ? `les ${fmt(suite.length)} autres` : "l'autre"}</summary>${table(suite)}</details>` : ""}` : "";
    const garde = "près de vos vœux ou dans votre académie. Ce ne sont pas des sécurités solides : gardez aussi un vœu plus sûr dans une autre filière.";
    const acces = !sous.length ? "" : solides
      ? `<details class="cp-acces"><summary>${g.formations.length || g.deja ? "Voir" : "Aucune sécurité solide ici : voir"} ${suite.length ? `les ${fmt(sous.length)} formations les plus accessibles` : "la formation la plus accessible"}</summary><p class="small">Pour votre profil, ${garde}</p>${table(sous)}</details>`
      : `<div class="cp-acces"><p class="small"><strong>Les plus accessibles pour votre profil</strong>, ${garde}</p>${liste}</div>`;
    if (!g.formations.length && g.deja) return `<h3>${title}</h3><p class="muted small">Les sécurités de cette filière sont déjà proposées plus haut.</p>${acces}`;
    if (!g.formations.length && g.lps) return `<h3>${title}</h3><p class="small">${lpsPhrase()}</p>${acces}`;
    if (!g.formations.length) return `<h3>${title}</h3>${acces && solides ? "" : `<p class="muted small">Aucune formation de cette filière n'est une sécurité solide pour votre profil, d'après les admis des campagnes passées.</p>`}${acces}`;
    // PR T5 (owner, 2026-12-03): the first suggestion of each filière, the others folded, so the student's own list comes soon;
    // audit 8 lot B (owner, 2026-12-14): one « loin de vos vœux » is never shown first, it waits behind « Voir quand même »
    const { proches, loin } = cpSplit(g.formations);
    const [first, ...others] = proches;
    const head = first ? table([first]) : `<p class="muted small cp-aucune-proche">Aucune suggestion à moins de ${fmt(LOIN_KM)} km de vos vœux ou dans votre académie.</p>`;
    return `<h3>${title}</h3>${g.lps ? `<p class="small">${LPS_PHRASE} Voici d'autres formations.</p>` : ""}${head}${acces}${others.length ? `<details class="cp-more"><summary>Voir ${others.length > 1 ? `les ${fmt(others.length)} autres suggestions` : "l'autre suggestion"}</summary>${table(others)}</details>` : ""}${loin.length ? `<details class="cp-loin"><summary>Voir quand même ${loin.length > 1 ? `les ${fmt(loin.length)} suggestions loin de vos vœux` : "la suggestion loin de vos vœux"}</summary>${table(loin)}</details>` : ""}`;
  };
  const groups = fsCp.map(groupe).join("");
  const sansProche = fsCp.filter((g) => !cpSplit(g.formations).proches.length && !g.deja).flatMap((g) => g.pour || []);
  const proches = sansProche.length ? `<div id="cp-proches" role="status"><p class="cp-autour"><button type="button" class="btn-sec" data-cp-proches>Chercher dans des filières proches</button> <span class="small muted">Mêmes métiers, selon l'Onisep.</span></p></div>` : "";
  // audit of 2026-12-05 (sprint A1): for a bac techno or pro most filières have no solid sécurité; the card then says so in its
  // heading (never « des vœux de sécurité possibles » above nothing) and where to look next; no figure, no other rule
  const sansFil = d.sans_filiere || [];
  const neuves = sansFil.length ? `<p class="info small" id="cp-neuves">${sansFil.length > 1 ? `${fmt(sansFil.length)} de vos vœux sont absents des chiffres du ministère : nous n'avons pas trouvé leur filière` : `« ${esc(sansFil[0].formation)} » est absente des chiffres du ministère : nous n'avons pas trouvé sa filière`} dans les chiffres des années passées. Aucune sécurité ne peut donc être cherchée à partir ${sansFil.length > 1 ? "d'elles" : "d'elle"}. Prévoyez aussi des vœux dans une filière déjà ouverte.</p>` : "";
  const none = d.filieres.length > 0 && d.filieres.every((g) => !g.formations.length);
  const avecOuvert = procheZones(vxProfile(prof)).includes("ouvert");      // the box would stay empty without the académie
  const ailleurs = none ? `<div class="info" id="cp-aucune"><p>Dans ${d.filieres.length > 1 ? "les filières de vos vœux" : "la filière de vos vœux"}, aucune autre formation à vous suggérer n'est une sécurité solide pour votre profil${d.hidden_paid && !d.include_paid ? " parmi les établissements publics ou sous contrat" : ""}.${d.filieres.every((g) => g.lps) ? "" : ` ${cpAucunePourquoi(d.filieres, vxLastRows, serie)}`}</p>
    <p><span data-cp-but>Pour trouver une sécurité, regardez d'autres filières.</span> <a href="#/parcours">« Où je me situe »</a> montre celles qui recrutent le plus votre bac. <span data-cp-filtre>Dans la <a href="#/carte">recherche</a>, ouvrez « Filtrer », puis « Votre zone », et cochez « ${esc(carteLabel("securite"))} »${avecOuvert ? ` et « ${esc(carteLabel("ouvert"))} »` : ""} pour ne garder que ${avecOuvert ? "les plus accessibles" : "les sécurités"}. </span>Votre professeur principal peut aussi vous aider à choisir.${placesPrioNote(vxLastRows)}</p></div>` : "";
  const { head: cpHead, note: partielNote } = cpPartiel(d.filieres);
  // audit 10, PR 11 (produit M2): no suggestion near the student in ANY filière of the list = one button to the search, with the
  // two sécurité boxes ticked around the profile's town (else in the académie). It names no formation and no school
  const autour = cpAutour(fsCp, villeDepart(), carteAcadDe(prof), vxProfile(prof));
  const ecartes = (d.hidden_paid || 0) + (d.hidden_paid_acces || 0);
  const paidBox = d.include_paid || ecartes ? `<label class="small"><input type="checkbox" id="vx-paid"${d.include_paid ? " checked" : ""}> Montrer aussi les établissements privés payants${d.include_paid ? "" : ` (${fmt(ecartes)} écartés)`}</label>` : "";
  box().innerHTML = `<h2>Compléter ma liste : ${cpHead}</h2>
    ${neuves}${ailleurs}${proches}${autour}${partielNote}${groups}${paidBox}
    <p class="muted small">Ce sont des repères tirés des admis des campagnes ${yearsSpan()}, pas des chances d'admission ; vérifiez chaque fiche Parcoursup.${full ? ` Votre liste compte déjà ${voeux.MAX} formations : retirez-en une pour en ajouter une autre.` : ""}</p>
    <details class="cp-regles"><summary>Comment ces suggestions sont choisies</summary><p class="small">Dans les filières de vos vœux, des formations où votre profil se situe en zone sécurité sans incertitude : les admis ressemblent à votre profil et le taux d'accès est élevé.</p><p class="muted small">Mêmes règles que le plan B : une lecture solide seulement, deux formations au plus par établissement, votre académie d'abord, puis la distance au plus proche de vos vœux de la filière ; les formations entièrement à distance viennent en dernier.</p><p class="muted small">Quand une filière n'a aucune sécurité solide près de vous, nous montrons les formations les plus accessibles près de vous. D'abord les sécurités dont la lecture est moins sûre, puis les accès très ouverts, puis les vœux cibles ; dans chaque groupe, du taux le plus élevé au plus bas. Une formation dont la fiche Parcoursup limite les candidats d'un autre secteur ou d'une autre académie vient après toutes les autres, si cette limite peut vous concerner. Son taux compte tous les candidats, d'ici et d'ailleurs.</p><p class="muted small">Une zone lue sur la fiche Parcoursup repose sur le taux publié pour votre bac. Sa stabilité d'une année sur l'autre n'est mesurée que pour une sécurité solide, quand au moins 50 formations comparables le permettent.</p></details>`;
  const ajouts = (el0) => el0.querySelectorAll("[data-vxadd]").forEach((el) => {
    // the suggestions while they stay open (`section.card`: a list without a sure safety), else the student's list
    el.onclick = () => vxAjoute(el.dataset.vxadd, [el.closest("#vx-completer-plus") ? "#vx-completer-plus" : "section.card#vx-completer"]);
  });
  ajouts(box());
  const bp = box().querySelector("[data-cp-proches]");
  const chercher = async (e) => {
    const zone = document.getElementById("cp-proches"), bouton = zone.innerHTML;
    e.currentTarget.disabled = true; e.currentTarget.textContent = "Recherche en cours…";
    let r;
    try { r = await cpProchesLire(sansProche, prof, !!d.include_paid); } catch (_) {
      if (!current()) return;
      zone.innerHTML = `${bouton}<p class="small">La recherche n'a pas abouti. Réessayez dans un instant.</p>`;
      zone.querySelector("[data-cp-proches]").onclick = chercher;
      return;
    }
    if (!current()) return;
    const lic = licenceDe(r.fs) ? licencePhrase(r.reussite, serie) : "";
    zone.innerHTML = r.fs.length ? `${groupe({ titre: "Dans des filières proches des vôtres", filiere: "", formations: r.fs })}
      <p class="small">Selon l'Onisep, ces filières partagent des métiers avec celles de vos vœux. Leurs cours sont différents : lisez leur fiche avant d'en ajouter une.</p>${lic ? `<p class="small">${lic}.</p>` : ""}`
      : `<p class="small">Aucune sécurité solide trouvée dans une filière proche, à moins de ${fmt(LOIN_KM)} km de vos vœux ou dans votre académie. Votre professeur principal ou un CIO peut vous aider à élargir.</p>`;
    ajouts(zone);
    zone.tabIndex = -1; zone.focus({ preventScroll: true });      // the button pressed is gone: the keyboard stays here
  };
  if (bp) bp.onclick = chercher;
  bindAutour(box(), vxProfile(prof), !!paid, current);
  const cb = document.getElementById("vx-paid");
  if (cb) cb.onchange = () => gardeFocus(loadCompleter(qs, marker, rate, cb.checked, prof), auClavier("#vx-paid"));
}

