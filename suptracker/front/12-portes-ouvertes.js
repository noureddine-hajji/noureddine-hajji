// owner, 2026-11-16: the establishment's open days (jpo.py). Dates of the season as Onisep lists them, checked on the establishment's
// own site; none this season = a PERIOD from the past seasons (« aux alentours de mi-janvier »), never a day; passed dates said
const jpoUrl = (u) => (typeof u === "string" && /^https:\/\/[^\s"'<>]+$/.test(u) ? u : null);
function jpoNext(j) {
  const today = localIso();
  return ((j && j.dates) || []).find((e) => (e.fin || e.date) >= today) || null;
}
// audit 8 tenth pass (prof m5): over several days Onisep glues the first day's start to the last day's end (« de 14h00 à 12h00 »):
// such a range is dropped when the event's own detail gives the hours, or when it runs backwards; one-day hours stay as published
function jpoHeures(e) {
  if (!e || !e.heures) return "";
  const m = /^(\d{1,2})h(\d{2}) à (\d{1,2})h(\d{2})$/.exec(String(e.heures));
  const back = m && 60 * +m[3] + +m[4] <= 60 * +m[1] + +m[2];
  const days = !!(e.fin && e.fin !== (e.date || e.debut));
  return days && (e.remarque || back) ? "" : `, de ${esc(e.heures)}`;
}
function jpoWhen(e) {
  return e.fin ? `du ${frDate(e.date)} au ${frDate(e.fin)}` : frDate(e.date);
}
function jpoLine(j) {
  if (!j) return "";
  const n = jpoNext(j), dates = j.dates || [];
  const who = j.universite ? ` (${esc(j.universite.nom)})` : "";
  if (n) {
    // sprint 9: the next date ON SITE leads; an online one is said online, beside it when it comes sooner; hours, the source's short remark, how many others
    const venir = dates.filter((e) => (e.fin || e.date) >= localIso()), place = venir.find((e) => !e.virtuel), web = venir.find((e) => e.virtuel);
    const vus = [place, web && (!place || web.date < place.date) ? web : null].filter(Boolean), reste = venir.filter((e) => !vus.includes(e)), rw = reste.filter((e) => e.virtuel).length;
    const dit = (e) => `<p>${e.virtuel ? "En ligne" : "Sur place"}${who} : <strong>${esc(jpoWhen(e))}</strong>${jpoHeures(e)}${e.remarque && String(e.remarque).length <= 60 ? ` (${esc(e.remarque)})` : ""}${e.source === "site" ? " (site de l'établissement, à vérifier)" : ""}</p>`;
    return `<div class="sum-jpo">${vus.map(dit).join("")}<p class="small"><button type="button" class="linkish" data-goto="admission" data-goto-card="jpo">${reste.length ? `+ ${fmt(reste.length)} autre${reste.length > 1 ? "s" : ""} date${reste.length > 1 ? "s" : ""}${rw ? ` (${rw === reste.length ? "" : "dont "}${fmt(rw)} en ligne)` : ""}, et les sources` : "La source et les détails"} →</button></p></div>`;
  }
  const txt = dates.length ? `Portes ouvertes${who} ${esc(j.saison.annees)} : déjà passées`
    : j.environ ? `Portes ouvertes${who} : ${esc(j.environ.texte)}, d'après les années passées`
    : "";
  return txt ? `<p class="small sum-jpo"><button type="button" class="linkish" data-goto="admission" data-goto-card="jpo">${txt} →</button></p>` : "";
}
// where an open day was read, in words (one wording for the formation page, « ma liste » and « près de chez moi », PR 16)
function jpoSrc(e) {
  const fiche = e.fiche && e.source !== "fiche" && e.source !== "fiche_site" ? ", aussi sur la fiche Parcoursup de la formation" : "";
  return e.source === "onisep_site" ? `Onisep, date retrouvée sur le site de l'établissement${fiche}`
    : e.source === "onisep" ? `Onisep${fiche}`
    : e.source === "fiche" ? "fiche Parcoursup de la formation"
    : e.source === "fiche_site" ? "fiche Parcoursup de la formation, date retrouvée sur le site de l'établissement"
    : `lue sur le site de l'établissement${e.lu_le ? ` le ${esc(frDate(e.lu_le))}` : ""}, à vérifier${jpoUrl(e.site) ? ` (<a href="${esc(jpoUrl(e.site))}" target="_blank" rel="noopener">voir la page de l'établissement ↗<span class="sr-only"> (nouvel onglet)</span></a>)` : ""}`;
}
// SC-18 (owner's plan, step 9): three states, dated / the establishment's site read without a date / site not checked. « No date » is
// never said of a site SupCompass could not read. `site_lu` = the formation's own establishment (jpo.py)
const JPO_NON_LU = "SupCompass n'a pas pu vérifier le site de l'établissement";
function poSansDate(A) {
  const lu = Number(A.n_lu_sans_date), non = A.n_formations - A.n_avec_date - lu;
  if (A.n_lu_sans_date == null || !(lu >= 0) || !(non >= 0)) return "Les autres n'en ont pas encore, à notre connaissance.";
  return `${lu ? `Pour ${fmt(lu)} autre${lu > 1 ? "s" : ""}, le site de l'établissement a été lu sans qu'une date y soit trouvée.` : ""}${non ? ` Pour ${fmt(non)}, ${JPO_NON_LU} : regardez la fiche Parcoursup.` : ""}`.trim();
}
function jpoCard(j) {
  if (!j) return "";
  const today = localIso(), dates = j.dates || [];
  const noms = [...new Set((j.etablissements || []).map((e) => e.nom).filter(Boolean))];
  const src = jpoSrc;
  const li = (e) => {
    const past = (e.fin || e.date) < today;
    return `<li class="${past ? "muted" : ""}"><strong>${esc(jpoWhen(e))}</strong>${jpoHeures(e)}${e.virtuel ? ", en ligne" : ""}${e.remarque ? ` (${esc(e.remarque)})` : ""}${past ? " · passée" : ""}
      <span class="small muted"> · ${src(e)}${e.source !== "site" && jpoUrl(e.voir) ? ` · <a href="${esc(jpoUrl(e.voir))}" target="_blank" rel="noopener">détails ↗</a>` : ""}</span></li>`;
  };
  // owner, 2026-11-18: the sessions on site and the online ones (webinars, virtual visits: « en virtuel » on Onisep) apart
  const surPlace = dates.filter((e) => !e.virtuel), enLigne = dates.filter((e) => e.virtuel);
  const body = dates.length ? `${surPlace.length ? `${enLigne.length ? "<h3>Sur place</h3>" : ""}<ul class="jpo-list">${surPlace.map(li).join("")}</ul>` : ""}
    ${enLigne.length ? `<h3>En ligne (webinaires, visites virtuelles)</h3><ul class="jpo-list">${enLigne.map(li).join("")}</ul>` : ""}`
    : j.environ ? `<p>${j.site_lu ? "Aucune date n'est encore annoncée" : "Aucune date trouvée"} pour ${esc(j.saison.annees)}. Les années passées (${esc(j.environ.annees.join(", "))}), elles ont eu lieu <strong>${esc(j.environ.texte)}</strong>.</p>
      <p class="small">C'est une période, pas une date : à confirmer sur le site de l'établissement.${j.site_lu ? "" : ` ${JPO_NON_LU}.`}</p>`
    : j.site_lu ? `<p class="muted">Aucune date n'est publiée pour l'instant, ni par l'Onisep ni sur le site de l'établissement.</p>`
    : `<p>Aucune date trouvée chez l'Onisep. ${JPO_NON_LU} : regardez-le, ainsi que la fiche Parcoursup.</p>`;
  const links = (j.etablissements || []).filter((e) => jpoUrl(e.onisep_url))
    .map((e) => `<a href="${esc(jpoUrl(e.onisep_url))}" target="_blank" rel="noopener">fiche Onisep${noms.length > 1 && e.nom ? ` (${esc(e.nom)})` : ""} ↗</a>`);
  const sites = (j.sites_verifies || []).filter((x) => jpoUrl(x.url));
  return `<div class="card" id="jpo"><h2>Portes ouvertes et webinaires</h2>
    ${j.universite ? `<p>Aucune date propre à cette formation n'est publiée. Voici les portes ouvertes de son université : <strong>${esc(j.universite.nom)}</strong>.</p>`
      : noms.length ? `<p class="small">Établissement : ${noms.map(esc).join(" ; ")}. Les portes ouvertes concernent tout l'établissement.</p>` : ""}
    ${body}
    ${jpoConcours(j.concours, today)}
    <p class="muted small">Dates retenues entre le ${esc(frDate(j.saison.debut))} et le ${esc(frDate(j.saison.fin))}. Source : Onisep, Idéo-Structures (licence ODbL)${links.length ? ` · ${links.join(" · ")}` : ""}${dates.some((e) => e.fiche) ? ", et la fiche Parcoursup de la formation" : ""}.${sites.length ? ` Site de l'établissement consulté le ${esc(frDate(sites[0].checked))}.` : ""} Vérifiez la date sur le site de l'établissement avant de vous déplacer.</p></div>`;
}
// sprint 4 (owner, 2026-11-21): « La formation me plaira-t-elle ? ». What the fiche's OWN texts say of immersions and mini-stages
// (immersion.py: sentences verbatim, with where they were found), and the student ambassador's contact as the fiche prints it
// (handicap.py, reader version 8, owner 2026-12-18: contacts kept and clickable). Never a date computed, never a promise that a
// day exists: ask the formation.
const ficheLink = (u) => (typeof u === "string" && /^https:\/\/[a-z0-9.-]*parcoursup\.fr\/[^\s"'<>]*$/.test(u) ? u : null);
function ficheCredit(x) {
  return `Lu sur la fiche Parcoursup${x.session ? ` de la campagne ${esc(x.session)}` : ""}${x.lu_le ? `, le ${esc(frDate(x.lu_le))}` : ""}. La fiche fait foi.`;
}
function decouvrirCard(im, ha) {
  const ph = (im && im.phrases) || [];
  const amb = ha && ha.ambassadeur === true;
  if (!ph.length && !amb) return "";
  const q = (x) => `<li><blockquote class="imm-q">« ${esc(x.texte)} »</blockquote><span class="small muted">${esc(x.label)}</span></li>`;
  const shown = ph.slice(0, 2), rest = ph.slice(2);
  const src = im || ha;
  const url = ficheLink(src.url);
  return `<div class="card" id="decouvrir"><h2>Découvrir la formation de l'intérieur</h2>
    ${ph.length ? `<h3>Immersions et mini-stages</h3>
    <p class="small">Voici ce que la fiche de la formation en dit, mot pour mot.</p>
    <ul class="imm-list">${shown.map(q).join("")}</ul>
    ${rest.length ? `<details><summary class="small">${rest.length === 1 ? "Une autre phrase de la fiche" : `${rest.length} autres phrases de la fiche`}</summary><ul class="imm-list">${rest.map(q).join("")}</ul></details>` : ""}
    <p class="small">Pour savoir s'il y en a cette année et comment s'inscrire, contactez la formation : ses coordonnées sont sur sa fiche Parcoursup.</p>` : ""}
    ${amb ? `<h3>Parler à un étudiant</h3><p class="small">La fiche donne le contact d'un étudiant ambassadeur de la formation. Il peut vous dire comment se passent les cours et la vie sur place.</p>${ha.ambassadeur_contact ? `<p class="ct-line">Contact : ${esc(ha.ambassadeur_contact)}</p>` : ""}` : ""}
    <p class="muted small">${ficheCredit(src)}${url ? ` <a href="${esc(url)}" target="_blank" rel="noopener">Ouvrir la fiche ↗</a>` : ""}</p></div>`;
}
// sprint 4 (owner, 2026-11-21): « Serai-je accompagné ? ». What the fiche prints about disability support (handicap.py): its
// sentence verbatim, whether it names a disability referent and the referent's contact as printed (owner 2026-12-18),
// the establishment's own pages on disability. The site never asks the student about a disability: the card is the same for all.
function handicapCard(ha) {
  if (!ha || (!ha.handicap && ha.referent == null && !(ha.infos || []).length)) return "";
  const url = ficheLink(ha.url);
  const ref = ha.referent === true
    ? `<p>La fiche donne le contact d'un <strong>référent handicap</strong>. C'est la personne à qui parler de vos besoins, avant ou après votre admission.</p>${ha.referent_contact ? `<p class="ct-line">Contact : ${esc(ha.referent_contact)}</p>` : ""}`
    : ha.referent === false ? `<p>La fiche n'indique pas de référent handicap. Les coordonnées de l'établissement sont sur la fiche : vous pouvez lui poser vos questions.</p>` : "";
  const web = (u) => (typeof u === "string" && /^https?:\/\/[^\s"'<>]+$/.test(u) ? u : null);
  const lien = (u) => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(u.replace(/^https?:\/\//, "").slice(0, 60))}${u.length > 68 ? "…" : ""} ↗</a>`;
  const infos = (ha.infos || []).map((x) => {
    const ls = (x.liens || []).map(web).filter(Boolean);
    const t = x.texte && !/^https?:\/\/\S+$/.test(x.texte) ? `« ${esc(x.texte)} »` : "";
    return t || ls.length ? `<li>${t}${ls.length ? ` ${ls.map(lien).join(" ")}` : ""}</li>` : "";
  }).join("");
  return `<div class="card" id="handicap"><h2>Situation de handicap&nbsp;: être accompagné</h2>
    ${ha.handicap ? `<blockquote class="imm-q">« ${esc(ha.handicap)} »</blockquote>` : ""}
    ${ref}
    ${infos ? `<p class="small">L'établissement donne aussi ces informations :</p><ul class="small imm-list">${infos}</ul>` : ""}
    <p class="small">${ha.referent_contact ? "Les autres coordonnées de l'établissement sont" : "Le contact est"} sur la fiche Parcoursup, dans l'onglet « Contacter et échanger avec l'établissement ».${url ? ` <a href="${esc(url)}" target="_blank" rel="noopener">Ouvrir la fiche ↗</a>` : ""}</p>
    <p class="muted small">SupCompass ne vous demande jamais si vous êtes en situation de handicap : cette carte est la même pour tous. ${ficheCredit(ha)}</p></div>`;
}
// owner, 2026-11-18: a formation recruited through a concours: the concours's own webinars and information days, read on its
// OFFICIAL site (jpo.CONCOURS), each with the page read and its day, « à vérifier »; no site read = no link, never a guess
const JPO_KIND = { en_ligne: "en ligne (webinaire)", information: "journée ou réunion d'information" };
function jpoConcours(k, today, ctx) {
  if (!k) return "";
  const site = jpoUrl(k.site);
  const li = (e) => `<li class="${e.passee ? "muted" : ""}"><strong>${esc(frDate(e.date))}</strong>, ${esc(JPO_KIND[e.kind] || "")}${e.passee ? " · passée" : ""}
      <span class="small muted"> · lue sur le site du concours le ${esc(frDate(e.lu_le))}, à vérifier${jpoUrl(e.url) ? ` (<a href="${esc(jpoUrl(e.url))}" target="_blank" rel="noopener">voir la page du concours ↗<span class="sr-only"> (nouvel onglet)</span></a>)` : ""}</span></li>`;
  return `<h3>Le ${esc(k.nom)}</h3>
    <p class="small">${ctx === "agenda" ? `Le ${esc(k.nom)}, commun à plusieurs écoles, organise ses propres webinaires et journées d'information.` : `Cette formation recrute par le ${esc(k.nom)}, commun à plusieurs écoles : il organise aussi ses propres webinaires et journées d'information.`}</p>
    ${(k.dates || []).length ? `<ul class="jpo-list">${k.dates.map(li).join("")}</ul>`
      : `<p class="small muted">Aucune date de webinaire ou de journée d'information n'a été trouvée pour l'instant${site ? " sur le site officiel du concours" : ""}.</p>`}
    ${site ? `<p class="small"><a class="lien-seul" href="${esc(site)}" target="_blank" rel="noopener">Site officiel du ${esc(k.nom)} ↗<span class="sr-only"> (nouvel onglet)</span></a>${k.lu_le ? ` <span class="muted">(consulté le ${esc(frDate(k.lu_le))})</span>` : ""}</p>` : ""}`;
}
// PR 16 (owner, 2026-11-27): « Portes ouvertes et webinaires de ma liste ». The formation page's blocks (jpo.for_list = for_formation
// for each code), coming dates only, ONE line per establishment, day and kind with the formations of the list it concerns; the
// concours's sessions once; an .ics file of the same dates. The list's codes only are sent (no-store, no audience event).
const JPO_KIND_LINE = (e) => (e.virtuel ? "en ligne" : "sur place");
const JPO_LISTE_FIRST = 5;        // the next five dates shown, the others folded (a phone page stays short: X7)
// the details a same-day event lacks, from another formation's copy of it (jpo.fill_details's twin; Codex, PR 261)
function jpoFill(dst, src) {
  for (const k of ["fin", "heures", "remarque", "voir"]) if (!dst[k] && src[k]) dst[k] = src[k];
  return dst;
}
function jpoListeEvents(L, today) {
  const ev = new Map();
  for (const f of L.formations || []) {
    const j = f.jpo;
    if (!j) continue;
    for (const e of j.dates || []) {
      if ((e.fin || e.date) < today) continue;
      const k = `${e.uai}|${e.date}|${e.virtuel ? 1 : 0}`;
      if (!ev.has(k)) ev.set(k, { e: { ...e }, nom: (j.universite && j.universite.nom) || e.nom || f.etablissement || "l'établissement", universite: !!j.universite, forms: [] });
      jpoFill(ev.get(k).e, e);
      ev.get(k).forms.push(f);
    }
  }
  return [...ev.values()].sort((a, b) => (a.e.date < b.e.date ? -1 : a.e.date > b.e.date ? 1 : a.nom < b.nom ? -1 : 1));
}
function jpoListeCard(L, ids) {
  const today = localIso(), evs = jpoListeEvents(L, today), fs = L.formations || [];
  const withDate = fs.filter((f) => f.jpo && (f.jpo.dates || []).some((e) => (e.fin || e.date) >= today));
  const without = fs.filter((f) => !withDate.includes(f));
  const fname = (f) => `<a href="#/f/${esc(f.cod_aff_form)}">${f.formation ? titreHtml(f.formation) : esc(f.cod_aff_form)}</a>${f.etablissement ? ` <span class="muted">(${esc(f.etablissement)})</span>` : ""}`;
  const line = (x) => `<li><strong>${esc(jpoWhen(x.e))}</strong>, ${JPO_KIND_LINE(x.e)}${jpoHeures(x.e)}${x.e.remarque ? ` (${esc(x.e.remarque)})` : ""} · ${esc(x.nom)}${x.universite ? " (portes ouvertes de l'université)" : ""}
      <br><span class="small">Pour : ${x.forms.map(fname).join(" ; ")}</span>
      <br><span class="small muted">${jpoSrc(x.e)}${x.e.source !== "site" && jpoUrl(x.e.voir) ? ` · <a href="${esc(jpoUrl(x.e.voir))}" target="_blank" rel="noopener">détails ↗</a>` : ""}</span></li>`;
  const conc = Object.values(L.concours || {});
  const coming = conc.reduce((n, k) => n + (k.dates || []).filter((e) => e.date >= today).length, 0);
  const sans = without.map((f) => {
    const env = f.jpo && f.jpo.environ, lu = !!(f.jpo && f.jpo.site_lu);
    const non = lu ? "" : " (site de l'établissement non vérifié)";
    return `<li>${fname(f)} : ${env ? `${lu ? "aucune date annoncée" : `aucune date trouvée${non}`} ; les années passées, <strong>${esc(env.texte)}</strong> (une période, à confirmer)` : (f.jpo && (f.jpo.dates || []).length ? "portes ouvertes déjà passées cette saison" : lu ? "aucune date publiée pour l'instant, site de l'établissement vérifié" : `aucune date trouvée${non}`)}</li>`;
  }).join("");
  const q = new URLSearchParams({ ids: ids.join(",") });
  return `<section class="card" id="vx-jpo"><h2>Portes ouvertes et webinaires de ma liste</h2>
    <p>${fmt(withDate.length)} formation${withDate.length > 1 ? "s" : ""} de votre liste sur ${fmt(fs.length)} ${withDate.length > 1 ? "ont" : "a"} une date à venir cette saison (${esc(L.saison.annees)}).</p>
    ${evs.length ? `<ul class="jpo-list">${evs.slice(0, JPO_LISTE_FIRST).map(line).join("")}</ul>` : ""}
    ${evs.length > JPO_LISTE_FIRST ? `<details><summary class="small">${evs.length - JPO_LISTE_FIRST > 1 ? `Voir les ${fmt(evs.length - JPO_LISTE_FIRST)} autres dates` : "Voir l'autre date"}</summary><ul class="jpo-list">${evs.slice(JPO_LISTE_FIRST).map(line).join("")}</ul></details>` : ""}
    ${sans ? `<details${evs.length ? "" : " open"}><summary class="small">Sans date à venir (${fmt(without.length)})</summary><ul class="small">${sans}</ul></details>` : ""}
    ${conc.map((k) => `${jpoConcours(k, today)}<p class="small">Formations de votre liste concernées : ${k.formations.map((c) => fname(fs.find((f) => f.cod_aff_form === c) || { cod_aff_form: c })).join(" ; ")}.</p>`).join("")}
    <div class="toolbar no-print">${evs.length || coming ? `<button type="button" class="btn-sec" data-jpoics="${esc(q.toString())}">Ajouter ces dates à mon agenda (.ics)</button>` : ""}<a href="#/portes-ouvertes">Toutes les portes ouvertes près de chez moi</a></div>
    <p class="muted small">Sources : Onisep, Idéo-Structures (licence ODbL), la fiche Parcoursup de la formation, le site de l'établissement et celui du concours. Vérifiez la date sur le site de l'établissement avant de vous déplacer. Pour lire ces dates, la page envoie seulement les codes des formations de votre liste ; rien n'en est enregistré.</p></section>`;
}
async function loadJpoListe(ids, marker) {
  const box = $view.querySelector("#vx-jpo");
  let L;
  try {
    L = await apiKept(`/api/jpo/liste?${new URLSearchParams({ ids: ids.join(",") })}`);
  } catch (e) {
    if ($view.dataset.rendered === marker && box && box.isConnected) {      // audit 10, PR 8: the card vanished without a word
      box.innerHTML = panneHtml("Les portes ouvertes de votre liste n'ont pas pu être chargées.");
      panneBind(box, () => loadJpoListe(ids, marker));
    }
    return;
  }
  if ($view.dataset.rendered !== marker || !box || !box.isConnected) return;   // the student left or changed the list meanwhile
  box.outerHTML = jpoListeCard(L, ids);
}

// PR 16 (owner, 2026-11-27): « Portes ouvertes et webinaires près de chez moi ». Every open day of the season (jpo.agenda, built
// at build: one event per establishment, day and kind, the formations it concerns), read once; the town is the one entered in
// « Mon profil » and NEVER sent (the distance is computed here); an online session is shown whatever the distance; the list is
// sorted by date, then distance, never by a figure; the coverage printed is the one measured at build.
const PO_KM = [20, 50, 100, 200, 0];
const PO_PAGE = 40;
const PO_PAGE_PHONE = 20;
const PO_DEFAULT = { km: 50, type: "tous", periode: "avenir", q: "" };   // « Réinitialiser les filtres » (owner, 2026-12-18)
const poUI = { ...PO_DEFAULT, n: PO_PAGE, nl: PO_PAGE, np: PO_PAGE, codes: null, terms: null, internat: false, seq: 0 };
// a range longer than two weeks (« toute l'année », « sur rendez-vous ») is listed apart, folded, never at the top (owner, 2026-12-18)
const PO_LONG_DAYS = 14;
const poDays = (x) => (x.fin ? Math.round((Date.parse(`${x.fin}T12:00:00Z`) - Date.parse(`${x.date}T12:00:00Z`)) / 864e5) : 0);
// a line's formations by name: two formations of one name (two programmes of a school) are ONE name with a link to each fiche,
// never twice the same link text (WCAG 2.4.4); the order of poOrdered kept (the typed formation's matches first)
function poNames(codes, A) {
  const by = new Map();
  for (const c of codes) { const f = A.formations[c] || []; const k = `${f[0] || c}|${f[1] === false}`; if (!by.has(k)) by.set(k, []); by.get(k).push(c); }
  return [...by.values()];
}
// the three groups of the page, each in the order it was given (date, then distance): the coming days, the ranges of more than
// two weeks still open (folded), the passed dates (folded; only with « toute la saison »)
function poGroups(xs, today) {
  const next = [], longs = [], past = [];
  for (const x of xs) ((x.fin || x.date) < today ? past : poDays(x) > PO_LONG_DAYS ? longs : next).push(x);
  return { next, longs, past };
}
// an empty result names what to widen, one button each: the typed words, the next distance (never for online sessions only, which
// no distance filters), both kinds, the whole season
function poWiden(F, home) {
  const dep = !!(home && home.t === "dep");   // home = the place of the page (poCentre): a town, a département or none
  const i = PO_KM.indexOf(F.km), wider = home && !dep && F.km && i >= 0 ? PO_KM[i + 1] : null;
  return [F.q.trim() ? ["q", "", `Effacer « ${esc(F.q.trim())} »`] : null,
    wider != null && F.type !== "ligne" ? ["km", String(wider), wider ? `Élargir à ${fmt(wider)} km` : "Chercher dans toute la France"] : null,
    dep && F.type !== "ligne" ? ["lieu", "", "Chercher dans toute la France"] : null,
    F.type !== "tous" ? ["type", "tous", "Sur place et en ligne"] : null,
    F.periode === "avenir" ? ["periode", "saison", "Voir aussi les dates passées"] : null].filter(Boolean);
}
// the days of a group, the first n dates of it: each day with its count over the WHOLE group (a day cut by the page says how many
// are shown, independent review 2026-12-18) and the index of its first date in the group (the focus after « Voir les suivantes »)
const PO_DAY_FIRST = 8;
const PO_TYPE_MS = 250;
const PO_LEAD = "Rencontrez les formations avant de faire vos vœux : sur place près de chez vous, ou en ligne.";
const PO_AVANT = "Vérifiez la date sur le site de l'établissement avant de vous déplacer, surtout celles marquées « À vérifier » (trouvées seulement sur le site de l'établissement, pas confirmées par Onisep).";   // the formation box: list and status drawn together after this pause
const PO_VERIF = "Date lue sur le site de l'établissement, pas confirmée par Onisep ni par la fiche Parcoursup";           // a day of more dates shows eight, the others folded under « Voir les N autres dates de ce jour »
function poDayGroups(xs, n, whole = true) {
  const total = new Map();
  for (const x of xs) { const w = jpoWhen(x); total.set(w, (total.get(w) || 0) + 1); }
  // a page shows WHOLE days (independent review 4: « 31 dates (26 affichées ici) » cut a day between two pages): a day that starts
  // before the n-th date is shown to its end, the next page starts with a new day
  const out = [];
  for (let i = 0; i < xs.length; i++) {
    const x = xs[i], w = jpoWhen(x), g = out[out.length - 1];
    if (g && g.w === w) g.xs.push(x);
    else if (i < n) out.push({ w, xs: [x], total: total.get(w), start: i });
    else break;
    if (!whole && i + 1 >= n) break;   // a phone: 20 dates a page, a day may go on on the next page (owner, 2026-12-18)
  }
  return out;
}
// owner, 2026-12-18 (« oui avec les trois », after six independent reviews): each date names its source in a few words, the whole
// sentence of jpoSrc (the formation page's) in its title; the link to the page read and « À vérifier » stay on the date
const PO_SRC_SHORT = { onisep: "Onisep", onisep_site: "Onisep et site de l'établissement", fiche: "fiche Parcoursup",
  fiche_site: "fiche Parcoursup et site de l'établissement", site: "site de l'établissement" };
function poSrc(x) {
  // the sentence without its own link (the link « voir la page ↗ » is printed beside it), never the link's words twice
  const full = jpoSrc(x).replace(/\s*\(<a [\s\S]*?<\/a>\)/g, "").replace(/<[^>]*>/g, "").replace(/\s+/g, " ").trim();
  const url = x.source === "site" ? jpoUrl(x.site) : jpoUrl(x.voir);
  // 2026-12-19 (review 10): the whole sentence one tap away on a phone (a title shows on hover only), the hover kept;
  // review 12: a button only when the sentence says more than its few words (« Onisep » alone stays plain text)
  const short = PO_SRC_SHORT[x.source] || "site de l'établissement";
  if (foldText(full) === foldText(short)) return `<span>Source : ${short}</span>${url ? ` · <a href="${esc(url)}" target="_blank" rel="noopener">${x.source === "site" ? "voir la page" : "détails"} ↗<span class="sr-only"> (nouvel onglet)</span></a>` : ""}`;
  return `<button type="button" class="linkish po-srcb" aria-expanded="false" title="Source : ${esc(full)}">Source : ${PO_SRC_SHORT[x.source] || "site de l'établissement"}</button><span class="po-srcfull" hidden> (${esc(full)})</span>${url ? ` · <a href="${esc(url)}" target="_blank" rel="noopener">${x.source === "site" ? "voir la page" : "détails"} ↗<span class="sr-only"> (nouvel onglet)</span></a>` : ""}`;
}
// review 7: a remark of several lines (7 on a phone) shows its first words, the whole text one tap away, never dropped
const PO_REM_MAX = 120;
// review 12: a remark that gives a time (« à partir de 17h30 ») is never contradicted by « horaires non indiqués »
const PO_HEURE_RE = /\b\d{1,2} ?h(?: ?\d{2})?\b/i;
function poRem(t) {
  const s = poTxt(t);
  if (s.length <= PO_REM_MAX) return esc(s);
  const cut = s.slice(0, PO_REM_MAX).replace(/\s+\S*$/, "");
  return `<details class="po-remfold"><summary>${esc(cut)}… <span class="po-suite">lire la suite</span></summary>${esc(s)}</details>`;
}
const poTxt = (t) => String(t || "").replace(/\s+/g, " ").trim();   // « Paris  5e  Arrondissement » printed with single spaces
const poCap = (t) => (t ? t[0].toUpperCase() + t.slice(1) : t);
function poHit(c, A, F, q) {
  const name = ((A.formations[c] || [])[0]) || "";
  const offre = (A.formations[c] || [])[1] === false;
  return (F.codes && F.codes.has(c)) || foldText(name).includes(q)
    || (F.terms && F.terms.length > 0 && !F.internat && offre
      && F.terms.every((alts) => alts.some((a) => ` ${foldText(name).replace(/[^a-z0-9]+/g, " ")} `.includes(a))));
}
// audit 7 round 6 (Yanis): with a formation typed, a line names the formations it matches FIRST (« BTS MCO » was folded under
// « et 5 autres » behind « BTS Comptabilité »); the others keep their order
function poOrdered(x, A, F) {
  if (!F.q) return x.formations;
  const q = foldText(F.q), hits = x.formations.filter((c) => poHit(c, A, F, q));
  return [...hits, ...x.formations.filter((c) => !hits.includes(c))];
}
function poKeep(x, A, home, F, today) {
  if (F.periode === "avenir" && (x.fin || x.date) < today) return false;
  if (F.type === "place" && x.virtuel) return false;
  if (F.type === "ligne" && !x.virtuel) return false;
  if (F.q) {
    const q = foldText(F.q);
    // audit 3 (Léa): the search engine's own codes for the words (acronyms: « BUT GEA », « IFSI »), else the names' text
    // and, for an apprenticeship offer the engine does not index, the engine's own word groups (« mco » = « management
    // commercial operationnel »), read on its name like the search page's offers (carteOfferMatch)
    // Codex (PR 22): the word groups read ONLY an apprenticeship offer's name (the engine filtered every formation it indexes,
    // its options included), never when the words ask for an internat (an offer's internat is not known), as on the search page
    if (!x.formations.some((c) => poHit(c, A, F, q)) && !foldText(x.nom || "").includes(q)) return false;
  }
  if (!x.virtuel && home && home.t === "dep") return poLieux(x).some((l) => l[3] === home.v);   // a département: one of its places
  if (!x.virtuel && home && F.km) {
    const near = poNearest(x, home);
    if (!near || near.km > F.km) return false;
  }
  return true;
}
const poLieux = (x) => ((x.lieux && x.lieux.length) ? x.lieux : (x.lat != null ? [[x.lat, x.lon, x.ville]] : []));
// owner, 2026-12-18 (« ajouter les deux », independent review 8): the place is chosen ON the page, a town (any commune of the
// official list, /api/communes) or a département (each place's département is served with the agenda, jpo.with_departements).
// It stays in this visit (poUI.lieu: undefined = the town of « Mon profil », null = the whole of France), never stored, never
// sent, and never changes « Mon profil ».
function poCentre(F, home) {
  if (F.lieu === undefined) return home ? { t: "ville", nom: home.nom, dep: home.dep, lat: home.lat, lon: home.lon, home: true } : null;
  return F.lieu;
}
// « de Lyon », « d'Arras », « du Havre », « des Mureaux » (a town's name, unescaped)
const poDe = (n) => { const t = String(n || ""); return /^Le /.test(t) ? `du ${t.slice(3)}` : /^Les /.test(t) ? `des ${t.slice(4)}` : /^[AEIOUYHÀÂÉÈÊÎÔÛ]/i.test(t) ? `d'${t}` : `de ${t}`; };
const poDepLabel = (code, nom) => `${nom} (département ${code})`;
const poLieuLabel = (L) => (!L ? "" : L.t === "dep" ? poDepLabel(L.v, L.nom) : villeLabel(L));
// a typed place: a département by its label, its code or its whole name; a commune by its label « Nom (dep) » or a name only ONE
// commune carries (homonyms ask to choose, as « Mon profil »); "" = the whole of France; undefined = not understood (nothing changes)
function poLieuParse(txt, communes, deps) {
  const t = String(txt || "").trim();
  if (!t) return null;
  const q = foldTxt(t), D = Object.entries(deps || {});
  for (const [v, nom] of D) if (t === poDepLabel(v, nom) || t.toUpperCase() === v || foldTxt(nom) === q || q === foldTxt(`${nom} ${v}`)) return { t: "dep", v, nom };
  if (!communes) return undefined;
  const exact = communes.find((c) => villeLabel(c) === t);
  if (exact) return { t: "ville", nom: exact.nom, dep: exact.dep, lat: exact.lat, lon: exact.lon };
  const same = poHomonymes(t, communes);
  if (same.length === 1) return { t: "ville", nom: same[0].nom, dep: same[0].dep, lat: same[0].lat, lon: same[0].lon };
  return undefined;
}
// the communes a typed name may mean: « Lyon 7e », « Paris 15e arrondissement » are the commune (review 9), « (dep) » dropped
const PO_ARR = /\s+\d{1,2}\s*(?:er|e|eme|ème)(?:\s+arrondissement)?$/i;
const poHomonymes = (t, communes) => { const k = foldTxt(String(t || "").replace(/\s*\(\w{1,3}\)\s*$/, "").trim().replace(PO_ARR, "")); return (communes || []).filter((c) => c.cle === k); };
// the box's suggestions: départements first (name or code starting with the words), then up to 30 communes
function poLieuOptions(txt, communes, deps) {
  const q = foldTxt(String(txt || "").replace(/\s*\(\w{1,3}\)\s*$/, ""));
  if (q.length < 2 && !/^\d/.test(q)) return [];
  const d = Object.entries(deps || {}).filter(([v, nom]) => foldTxt(nom).startsWith(q) || v.toLowerCase() === q).map(([v, nom]) => poDepLabel(v, nom));
  const c = (communes || []).filter((x) => x.cle.startsWith(q)).slice(0, 30).map(villeLabel);
  return [...d, ...c];
}
// the agenda file (.ics), written HERE (nothing is sent): one all-day event per date, as jpo.ics_agenda (its oracle) writes it
const PO_SRC_WORDS = { onisep: "Onisep", onisep_site: "Onisep, date retrouvée sur le site de l'établissement",
  fiche: "fiche Parcoursup de la formation", fiche_site: "fiche Parcoursup de la formation et site de l'établissement", site: "site de l'établissement" };
const PO_ICS_FORMS = 10, PO_ICS_MAX = 200;
const icsText = (t) => t.replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\n/g, "\\n");
function icsFold(line) {
  const out = []; let cur = "";
  const len = (t) => new TextEncoder().encode(t).length;
  for (const ch of line) {
    if (len(cur + ch) > (out.length ? 74 : 75)) { out.push(cur); cur = ch; } else cur += ch;
  }
  out.push(cur);
  return [out[0], ...out.slice(1).map((x) => ` ${x}`)];
}
// independent review 9: hours « HhMM à HhMM » on ONE day = a timed event in local (floating) time, as jpo.ics_heures
function poIcsHeures(x) {
  const m = /^(\d{1,2})h(\d{2}) à (\d{1,2})h(\d{2})$/.exec(poTxt(x.heures));
  if (!m || x.fin) return null;
  const [h1, m1, h2, m2] = m.slice(1).map(Number);
  if (h1 > 23 || h2 > 23 || m1 > 59 || m2 > 59 || h1 * 60 + m1 >= h2 * 60 + m2) return null;
  const t = (h, mn) => `${String(h).padStart(2, "0")}${String(mn).padStart(2, "0")}00`;
  return [t(h1, m1), t(h2, m2)];
}
// independent review 11: the hours are the establishment's clock (its UAI's département overseas, else Paris), written in UTC
// so a calendar set elsewhere shows them right (twin of jpo.ICS_TZ / ics_utc)
const PO_TZ = { "971": "America/Guadeloupe", "972": "America/Martinique", "973": "America/Cayenne", "974": "Indian/Reunion",
  "975": "America/Miquelon", "976": "Indian/Mayotte", "983": "Pacific/Noumea", "984": "Pacific/Tahiti", "986": "Pacific/Wallis" };
function poUtc(iso, hms, tz) {
  const [y, mo, d] = iso.split("-").map(Number), guess = Date.UTC(y, mo - 1, d, +hms.slice(0, 2), +hms.slice(2, 4));
  const f = new Intl.DateTimeFormat("en-US", { timeZone: tz, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" });
  const off = (t) => { const p = Object.fromEntries(f.formatToParts(t).map((o) => [o.type, o.value])); return Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute, +p.second) - t; };
  let t = guess - off(guess); t = guess - off(t);
  return `${new Date(t).toISOString().replace(/[-:]/g, "").slice(0, 15)}Z`;
}
const icsDay = (iso, plus = 0) => new Date(Date.parse(`${iso}T00:00:00Z`) + plus * 864e5).toISOString().slice(0, 10).replace(/-/g, "");
// independent review 13: a date with no page of its own links the SupCompass page of its first formation that has one
const poPage = (x, A, origin) => { const c = (x.formations || []).find((k) => /^\d+$/.test(k) && (A.formations[k] || [])[1] !== false); return c && origin ? `${origin}/formation/${c}` : ""; };
function poIcs(xs, A, today, origin = "") {
  const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SupCompass//Portes ouvertes et webinaires//FR", "CALSCALE:GREGORIAN",
    "X-WR-CALNAME:Portes ouvertes et webinaires"];
  for (const x of xs) {
    const kind = x.virtuel ? "Portes ouvertes en ligne" : "Portes ouvertes";
    const nom = poTxt(x.nom) || "l'établissement";
    const names = [...new Set((x.formations || []).map((c) => poTxt((A.formations[c] || [c])[0])))];
    const pour = names.slice(0, PO_ICS_FORMS).join(" ; ") + (names.length > PO_ICS_FORMS ? ` et ${names.length - PO_ICS_FORMS} autres` : "");
    const ville = x.virtuel ? "" : poTxt(x.ville), heures = poTxt(x.heures), rem = poTxt(x.remarque);
    const src = x.source === "site" ? jpoUrl(x.site) : jpoUrl(x.voir), page = src ? "" : poPage(x, A, origin), url = src || page;
    const desc = `${kind} : ${nom}${ville ? `, ${ville}` : ""}${heures ? `, de ${heures}` : ", horaires non indiqués"}${rem ? ` (${rem})` : ""}.${pour ? ` Pour : ${pour}.` : ""} Source : ${PO_SRC_WORDS[x.source] || "Onisep"}. ${x.virtuel ? "Vérifiez l'horaire et le lien de connexion sur le site de l'établissement." : "À vérifier sur le site de l'établissement avant de vous déplacer."}${src ? ` ${src}` : page ? ` Page de la formation : ${page}` : ""}`;
    const uid = `jpo-${String(x.uai || "").replace(/[^A-Za-z0-9]/g, "")}-${x.date}-${x.virtuel ? "l" : "p"}`;
    const hh = poIcsHeures(x), lieu = x.virtuel ? "En ligne" : (ville ? `${nom}, ${ville}` : ""), summary = icsText(`${kind} : ${nom}`);
    const tz = (Object.values(PO_TZ).includes(x.tz) && x.tz) || PO_TZ[String(x.uai || "").slice(0, 3)] || "Europe/Paris";
    const when = hh ? [`DTSTART:${poUtc(x.date, hh[0], tz)}`, `DTEND:${poUtc(x.date, hh[1], tz)}`]
      : [`DTSTART;VALUE=DATE:${icsDay(x.date)}`, `DTEND;VALUE=DATE:${icsDay(x.fin || x.date, 1)}`];
    for (const ln of ["BEGIN:VEVENT", `UID:${uid}@supcompass`, `DTSTAMP:${today.replace(/-/g, "")}T000000Z`, ...when, `SUMMARY:${summary}`,
      ...(lieu ? [`LOCATION:${icsText(lieu)}`] : []), `DESCRIPTION:${icsText(desc)}`, ...(url ? [`URL:${url}`] : []),
      "BEGIN:VALARM", "ACTION:DISPLAY", `DESCRIPTION:Demain : ${summary}`, "TRIGGER:-P1D", "END:VALARM", "END:VEVENT"]) lines.push(...icsFold(ln));
  }
  lines.push("END:VCALENDAR");
  return `${lines.join("\r\n")}\r\n`;
}
// a date may go to the agenda when it is still to come and is not a range of more than two weeks
const poIcsOk = (x, today) => (x.fin || x.date) >= today && poDays(x) <= PO_LONG_DAYS;
function poSave(text, name) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/calendar;charset=utf-8" })), a = document.createElement("a");
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
// the town a card shows: the nearest campus to a chosen town, the campus inside a chosen département, else the event's own
// town; the agenda file writes THAT town (Codex, PR 251: a Calais card downloaded « Lille », the first campus)
function poVilleVue(x, L) {
  if (x.virtuel) return x.ville || (poLieux(x).find((l) => l[2]) || [])[2];
  const near = L && L.t !== "dep" ? poNearest(x, L) : null;
  const inDep = L && L.t === "dep" ? poLieux(x).find((l) => l[3] === L.v) : null;
  return near && near.ville ? near.ville : inDep && inDep[2] ? inDep[2] : x.ville || (poLieux(x).find((l) => l[2]) || [])[2];
}
const poAvecVille = (x, L) => (x.virtuel ? x : { ...x, ville: poVilleVue(x, L) || x.ville });
// the nearest place of the formations an event concerns (Codex, PR 16: a university's day concerns campuses in other towns)
function poNearest(x, home) {
  const lieux = (x.lieux && x.lieux.length) ? x.lieux : (x.lat != null ? [[x.lat, x.lon, x.ville]] : []);
  let best = null;
  for (const [lat, lon, ville] of lieux) {
    const km = haversineKm(home.lat, home.lon, lat, lon);
    if (!best || km < best.km) best = { km, ville };
  }
  return best;
}
// the concours's sessions under the same filters (Codex, PR 16): period, type (a « journée d'information » is not online), formation
const poConcQ = (k, F) => !F.q || foldText(k.nom || "").includes(foldText(F.q)) || (k.libelles || []).some((l) => foldText(l).includes(foldText(F.q)));
function poConcKeep(k, F, today) {
  if (!poConcQ(k, F)) return [];
  return (k.dates || []).filter((e) => !(F.periode === "avenir" && e.date < today) && !(F.type === "place" && e.kind === "en_ligne")
    && !(F.type === "ligne" && e.kind !== "en_ligne"));
}
// PR 19 (owner, 2026-11-28): « Après le 1er juin ». The answers' meaning and the deadlines are QUOTED from official pages (the
// calendar PDF's sentences, service-public's « Première inscription » read by aides.r_reponses); what SupCompass adds is said as
// its own, the explanation of « oui, si » included (ajOuiSi). Per vœu only its name and a link to its own page (how far its list
// was called): never a rank asked, no depth beside the list. The complementary phase: the official live list first, then the
// formations that admitted in it in the latest campaign (the search page's filter) with how often that repeated, measured (counts,
// never a promise of places).
const AJ_PC_SEARCH = `#/recherche/${encodeURIComponent("f_complementaire=oui")}`;
const AJ_SANS_PROPOSITION = "https://www.parcoursup.gouv.fr/contenus/les-solutions-si-vous-n-avez-pas-recu-de-proposition-d-admission-3456";
// the calendar prints the year once, at the range's end (« Entre le vendredi 4 juin et le lundi 7 juin 2027 inclus »)
const ajDay = (iso) => fr1er(new Date(`${iso}T12:00:00`).toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" }));
function ajQuote(t) { return `<blockquote class="quote">« ${esc(t)} »</blockquote>`; }
// owner, 29 December 2026 (« Texte validé »): the official pages name « oui, si » and do not explain it, so SupCompass does, in the
// owner's words (red team redteam_ouisi.py) and marked as its own. It points to the quotes above it: drawn only under them. The
// answer's name comes with the data, glossary.OUI_SI. A link that could not be read leaves its words.
function ajOuiSi(O, spUrl) {
  if (!O || !O.nom) return "";
  const lien = (url, t) => (url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${t}&nbsp;↗</a>` : t);
  const cal = /^https:\/\/www\.parcoursup\.gouv\.fr\/[^\s"'<>]*$/.test(O.calendrier || "") ? O.calendrier : null;
  const fiche = (cod, t) => lien(ficheLink((O.fiches || {})[cod]), t);
  return `<div class="info aj-ouisi"><h3>La réponse ${esc(O.nom)}</h3>
    <p class="muted small"><em>Explication de SupCompass</em></p>
    <p>C'est une proposition d'admission, comme un «&nbsp;oui&nbsp;» : les règles citées plus haut s'appliquent. La formation vous admet à condition de suivre un accompagnement, par exemple des cours de remise à niveau.</p>
    <p><strong>Si vous acceptez</strong>, vous acceptez aussi cet accompagnement. Des formations écrivent clairement qu'il est obligatoire. Parfois, la licence dure 4 ans au lieu de 3 : une année de plus. Dans des licences d'Aix-Marseille, vos cours peuvent aussi avoir lieu sur un autre campus que celui que vous avez choisi.</p>
    <p><strong>Si vous renoncez</strong>, vous perdez cette proposition.</p>
    <p><strong>Notre conseil :</strong> lisez la proposition dans votre dossier Parcoursup, car, le plus souvent, la fiche de la formation n'en parle pas. Demandez à la formation ce qui n'est pas clair : contenu, durée, lieu, possibilité de changer ensuite. Répondez dans les délais.</p>
    <p class="muted small">Sources : ${lien(cal, "calendrier Parcoursup")} ; ${lien(spUrl, "service-public.gouv.fr")} ; fiches ${fiche("20394", "Chimie, Avignon")}, ${fiche("39155", "Chimie, Aix-Marseille")} et ${fiche("39185", "Chimie, Orléans")}. Chaque fiche ne parle que de sa formation. Parcoursup fait foi.</p></div>`;
}
function ajReponses(R, O) {
  if (!R || !(R.reponses || []).length || !(R.situations || []).length) {
    return `<p class="warn">La page officielle qui explique les réponses n'a pas pu être lue ici. Lisez-la sur <a href="https://www.service-public.gouv.fr/particuliers/vosdroits/F2861" target="_blank" rel="noopener">service-public.gouv.fr ↗</a>.</p>`;
  }
  const src = /^https:\/\/www\.service-public\.gouv\.fr\//.test(R.source || "") ? R.source : "https://www.service-public.gouv.fr/particuliers/vosdroits/F2861";
  const ins = R.inscription || {};
  return `<p>${esc(R.intro)}</p>
    <ul class="aj-rep">${R.reponses.map((x) => `<li><strong>${esc(x)}</strong></li>`).join("")}</ul>
    ${R.situations.map(ajQuote).join("")}
    ${(ins.texte || []).length ? `<h3>${esc(ins.titre)}</h3>${ins.texte.map(ajQuote).join("")}` : ""}
    <p class="muted small">Citation de la page officielle « ${esc(R.titre || "Première inscription")} » de service-public.gouv.fr${R.verifie ? `, vérifiée le ${esc(R.verifie)}` : ""}. <a href="${esc(src)}" target="_blank" rel="noopener">Lire la page ↗</a> En cas de différence, Parcoursup fait foi.</p>
    ${ajOuiSi(O, src)}`;
}
function ajPersistance(P) {
  if (!P) return "";
  return `<p class="small">Pour préparer : <a href="${AJ_PC_SEARCH}">les ${fmt(P.derniere.avec_pc)} formations</a> (sur ${fmt(P.derniere.formations)}) qui ont admis des candidats en phase complémentaire en ${esc(P.derniere.session)}.</p>
    <p class="small">Parmi les formations qui en avaient admis en ${esc(P.avant)}, <strong>${fmt(P.avec.part, 1)} %</strong> (${fmt(P.avec.encore)} sur ${fmt(P.avec.n)}) en ont encore admis en ${esc(P.apres)}. Parmi les autres, ${fmt(P.sans.part, 1)} % (${fmt(P.sans.puis)} sur ${fmt(P.sans.n)}).${estimTag("calcul de SupCompass à partir des admis publiés par le ministère", true)}</p>
    <p class="muted small">Ce sont des admis des années passées, pas des places cette année : seule la liste de Parcoursup dit où il reste des places.</p>`;
}
async function viewApresJuin() {
  const marker = "apres-juin";
  $view.dataset.rendered = marker;
  $view.innerHTML = `<div class="card"><h1>Après le 1er juin : les réponses des formations</h1><p class="muted small">Chargement…</p></div>`;
  const ids = voeux.get();
  const [d, L] = await Promise.all([api("/api/apres-juin"), ids.length ? api(`/api/apres-juin/voeux?ids=${ids.join(",")}`).catch(() => null) : null]);
  if ($view.dataset.rendered !== marker) return;
  const today = localIso(), g = d.regles || {};
  const ev = (k) => (d.evenements || []).find((e) => e.key === k);
  const when = (e) => (!e || !e.verifie ? "date à vérifier sur parcoursup.gouv.fr" : e.fin ? `du ${frDate(e.debut)} au ${frDate(e.fin)}` : frDate(e.debut));
  const STATE = { passe: "passé", en_cours: "en cours", a_venir: "à venir", inconnu: "date à vérifier" };
  const dates = (d.evenements || []).map((e) => `<li class="cal-item cal-${calState(e, today)}"><div class="cal-when"><strong>${esc(when(e))}</strong> <span class="badge">${STATE[calState(e, today)]}</span></div><div class="cal-what aj-what">${esc(e.libelle)}</div></li>`).join("");
  const quotes = [g.oui_ouisi ? "Consultez dans votre dossier, au fur et à mesure, les propositions d'admission (Oui ou Oui-si) des formations que vous avez demandées." : "",
    g.repondre_delais ? "Faites votre choix : vous devez répondre dans les délais à chaque proposition d'admission reçue." : "",
    g.classez && ev("classement") && ev("classement").verifie ? `Entre le ${ajDay(ev("classement").debut)} et le ${frDate(ev("classement").fin)} inclus : classez vos vœux en attente.` : ""].filter(Boolean);
  const comp = ev("complementaire");
  // audit 7 round 4: two formations of one establishment are told apart (vxNoms), as in Mes vœux
  const ajNoms = L && (L.voeux || []).length ? vxNoms(L.voeux.filter((v) => v.connu)) : {};
  const vx = L && (L.voeux || []).length ? `<ul class="aj-voeux">${L.voeux.map((v) => v.connu
    ? `<li><a href="#/f/${esc(v.cod_aff_form)}">${esc(ajNoms[v.cod_aff_form] || v.etablissement)}</a> <span class="muted small">${titreHtml(v.formation)}${v.ville ? ` · ${esc(v.ville)}` : ""}</span><br><span class="small">${v.appel ? `Sur sa fiche, onglet « Y entrer » : jusqu'où sa liste a été appelée${v.appel !== v.session ? " (dernière année publiée)" : ""} en ${esc(v.appel)}.` : "Sa fiche ne publie pas jusqu'où sa liste a été appelée."}</span></li>`
    : `<li class="muted small">Formation ${esc(v.cod_aff_form)} : introuvable dans les chiffres publiés.</li>`).join("")}</ul>`
    : `<p class="small">Votre liste est vide. <a href="#/voeux">Ouvrir Mes vœux</a></p>`;
  $view.innerHTML = `<div class="card"><h1>Après le 1er juin : les réponses des formations</h1>
    <p>Du 1er juin à septembre, les formations répondent à vos vœux sur Parcoursup. Cette page rassemble ce que disent les pages officielles, et ce que SupCompass peut ajouter.</p>
    <p class="muted small">SupCompass ne voit pas votre dossier Parcoursup. Il ne vous demande jamais votre rang. Parcoursup fait foi.</p></div>
  <section class="card"><h2>Les dates</h2><ol class="cal-list">${dates}</ol>
    ${quotes.length ? `<h3>Ce que dit le calendrier officiel</h3>${quotes.map(ajQuote).join("")}` : ""}
    <p class="muted small">Source : calendrier officiel Parcoursup ${esc(d.campagne - 1)}-${esc(d.campagne)}${d.lu_le ? `, lu le ${esc(frDate(d.lu_le))}` : ""}. <a href="#/calendrier">Tout le calendrier</a></p></section>
  <section class="card"><h2>Les réponses des formations, et ce que vous pouvez faire</h2>${ajReponses(d.reponses, d.ouisi)}</section>
  <section class="card"><h2>Vos vœux</h2>
    <p class="small">Une formation appelle ses candidats dans l'ordre de son classement, au fil des places libérées. Sa fiche montre jusqu'où sa liste a été appelée les années passées. <a href="#/comprendre">Comprendre l'appel</a></p>
    ${vx}
    <p class="muted small">Ce n'est pas une prévision : SupCompass ne compare jamais ces chiffres à votre place sur une liste d'attente.</p></section>
  <section class="card"><h2>La phase complémentaire</h2>
    <p>${comp && comp.verifie ? `À partir du ${esc(frDate(comp.debut))}` : "Pendant la phase complémentaire"}, la liste officielle des formations qui ont encore des places est sur Parcoursup.${g.complementaire_max ? ` Vous pouvez y formuler jusqu'à ${fmt(g.complementaire_max)} nouveaux vœux.` : " Le nombre de nouveaux vœux possibles est sur parcoursup.gouv.fr."}</p>
    <p class="liens-rang"><a href="${esc(d.liens.parcoursup)}" target="_blank" rel="noopener">Parcoursup ↗</a> · <a href="${AJ_SANS_PROPOSITION}" target="_blank" rel="noopener">Sans proposition : les solutions officielles&nbsp;↗</a></p>
    ${ajPersistance(d.persistance)}</section>
  ${nextSteps("apresjuin")}`;
}
// owner, 2026-12-18 (« plus ergonomique, plus agréable, clairement compréhensible »; independent red team 53/100 before): the
// header says what the page is for and where from; the filters are chips (type, period, distance) and a full-size formation box,
// summed up in the phone's « Filtrer » line, with one reset; the dates are grouped by day on every screen (a heading tile per day,
// one card per establishment, day and kind: kind and hours, then the establishment, the place or « en ligne », the remark as
// « À savoir », the formations, the source); a range longer than two weeks and the passed dates are listed apart, folded, never
// first; an empty result names what to widen. Order kept: date, then distance, never a figure; nothing removed, only regrouped.
async function viewPortesOuvertes() {
  const marker = "portes-ouvertes";
  $view.dataset.rendered = marker;
  $view.innerHTML = `<div class="card"><h1>Portes ouvertes et webinaires près de chez moi</h1><p class="muted small">Chargement des dates…</p></div>`;
  const A = await api("/api/jpo/agenda");
  if ($view.dataset.rendered !== marker) return;
  const home = villeDepart(), today = localIso();
  const evs = A.evenements || [];
  const pctCov = A.n_formations ? Math.round(1000 * A.n_avec_date / A.n_formations) / 10 : 0;
  const form = (cs) => { const f = A.formations[cs[0]] || [], name = f[0] || cs[0];
    if (f[1] === false) return `${titreHtml(name)}${/apprentissage/i.test(name) ? "" : ' <span class="muted">(en apprentissage, pas de fiche sur SupCompass)</span>'}${cs.length > 1 ? ` <span class="muted">(${fmt(cs.length)} offres)</span>` : ""}`;
    return cs.length === 1 ? `<a href="#/f/${esc(cs[0])}">${titreHtml(name)}</a>`
      : `${titreHtml(name)} <span class="po-dup">(${cs.map((c, i) => `<a href="#/f/${esc(c)}" title="Fiche ${i + 1} sur ${cs.length} de cette formation">fiche ${i + 1}</a>`).join(" · ")})</span>`; };
  // owner, 2026-12-04 (phone-light version): on a phone a card names its first formation, the others folded (two on a wide screen,
  // independent review of 2026-12-18); the source, « à vérifier » included, stays in sight on every screen
  const phone = narrow(), step = phone ? PO_PAGE_PHONE : PO_PAGE;   // 20 dates a page on a phone, 40 wide (as searchPage)
  // the pages already opened are kept for the visit's return (back from a formation: the router puts the scroll back on a page
  // as long as before); a change of screen size starts again from one page
  if (poUI.step !== step) { poUI.n = step; poUI.nl = step; poUI.np = step; poUI.step = step; }
  const C = () => poCentre(poUI, home), deps = A.departements || {};
  const rows = new Map();   // card key -> its date, for « Ajouter à mon agenda »
  const row = (x, key) => {
    const L = C(), dep = L && L.t === "dep";
    const near = !x.virtuel && L && !dep ? poNearest(x, L) : null, km = near ? Math.round(near.km) : null;
    rows.set(key, x);
    const past = (x.fin || x.date) < today;
    const fs = poNames(poOrdered(x, A, poUI), A), cut = phone ? 1 : 2, shown = fs.slice(0, cut), rest = fs.slice(cut);
    const hh = `${jpoHeures(x)}`.replace(/^, /, "");   // audit 8 tenth pass: jpoHeures drops a glued multi-day range
    const kind = `<span class="badge po-kind${x.virtuel ? " po-ligne" : ""}">${x.virtuel ? ICONS.distance : ICONS.map}${x.virtuel ? "En ligne" : "Sur place"}</span>`;
    const kmTag = x.virtuel ? "" : km != null ? `<span class="po-km"><strong>${fmt(km)} km</strong> ${L.home ? "de chez vous" : esc(poDe(L.nom))}</span>` : "";
    const meta = `${kind}${kmTag}${past ? '<span class="badge">Passée</span>' : ""}${x.source === "site" ? `<span class="badge po-verif" title="${PO_VERIF}">À vérifier<span class="sr-only"> : ${PO_VERIF}</span></span>` : ""}${hh ? `<span class="po-h">${hh}</span>` : x.remarque && (x.heures || PO_HEURE_RE.test(x.remarque)) ? "" : '<span class="po-h po-hnone">horaires non indiqués</span>'}`;
    const ville = poVilleVue(x, L);
    const lieu = x.virtuel ? `À suivre en ligne, d'où que vous soyez${ville ? ` · établissement situé à ${esc(poTxt(ville))}` : ""}`
      : `${ville ? esc(poTxt(ville)) : "Lieu sur le site de l'établissement"}`;
    const pour = `Pour : ${shown.map(form).join(" ; ")}${rest.length ? `<details class="po-more"><summary class="small">et ${fmt(rest.length)} autre${rest.length > 1 ? "s" : ""} formation${rest.length > 1 ? "s" : ""}</summary><div>${rest.map(form).join(" ; ")}</div></details>` : ""}`;
    const src = poSrc(x);
    // the date alone to the agenda (a file written here, nothing sent); never a passed date or a range of weeks
    const ics = poIcsOk(x, today) ? `<button type="button" class="linkish po-ics" data-po-ics="${esc(key)}">${ICONS.calendar}Ajouter à mon agenda<span class="sr-only"> : ${esc(poTxt(x.nom || ""))}, ${esc(jpoWhen(x))}</span></button>` : "";
    return `<li class="po-row${past ? " po-past" : ""}"><div class="po-meta">${meta}</div><div class="po-body">
      <h4 class="po-nom" tabindex="-1" data-po-i="${esc(key)}">${esc(poTxt(x.nom || ""))}${x.universite ? ' <span class="badge">Portes ouvertes de l\'université</span>' : ""}</h4>
      <div class="small po-lieu">${lieu}<span class="muted po-src"> · ${src}</span></div>${x.remarque ? `<div class="small po-rem">À savoir : ${poRem(x.remarque)}</div>` : ""}
      <div class="small po-pour">${pour}</div>${ics ? `<div class="small po-icsl">${ics}</div>` : ""}</div></li>`;
  };
  const conc = Object.values(A.concours || {}).filter((k) => (k.dates || []).length || jpoUrl(k.site));
  const kmTxt = (k) => (k ? `${fmt(k)} km` : "Toute la France");
  const TYPE_TXT = { tous: "sur place et en ligne", place: "sur place", ligne: "en ligne" };
  const PER_TXT = { avenir: "à venir", saison: `toute la saison${A.saison ? ` ${A.saison.annees}` : ""}` };
  const isDefault = () => poUI.lieu === undefined && Object.keys(PO_DEFAULT).every((k) => poUI[k] === PO_DEFAULT[k] || (k === "km" && !C()));
  const placeTxt = () => { const L = C(); return !L ? "Toute la France" : L.t === "dep" ? `${L.nom} (${L.v})` : poUI.km ? `${kmTxt(poUI.km)} autour ${poDe(villeLabel(L))}` : "Toute la France"; };
  const fsum = () => [poUI.type !== "ligne" ? placeTxt() : null, TYPE_TXT[poUI.type], PER_TXT[poUI.periode], poUI.q.trim() ? `«\u00a0${poUI.q.trim()}\u00a0»` : null].filter(Boolean).join(" · ");
  const nDates = (n) => `${fmt(n)} date${n > 1 ? "s" : ""}`;
  const poShown = {};   // dates drawn per group (whole days): « Voir les jours suivants » starts after them and focuses the first new one
  // focus: after « Voir les dates suivantes » the first new card, after an empty result's button the count, never the page's top
  const draw = (opt = {}) => {
    if ($view.dataset.rendered !== marker) return;
    const L = C(), pt = L && L.t !== "dep" ? L : null;
    const kept = evs.filter((x) => poKeep(x, A, L, poUI, today))
      .map((x) => ({ x, km: !x.virtuel && pt ? (poNearest(x, pt) || {}).km ?? null : null }))
      .sort((a, b) => (a.x.date < b.x.date ? -1 : a.x.date > b.x.date ? 1 : (a.km ?? 1e9) - (b.km ?? 1e9) || (a.x.nom < b.x.nom ? -1 : 1)));
    const list = document.getElementById("po-list");
    if (!list) return;
    // three groups, each in the same order: the coming days, the long ranges (folded), the passed dates (folded, whole season only)
    const { next, longs, past } = poGroups(kept.map((k) => k.x), today);
    const moreBtn = (id, shownN, total, suite) => (total > shownN ? `<button type="button" class="btn-sec po-next" data-po-more="${id}">${phone ? `Voir les ${fmt(Math.min(step, total - shownN))} dates suivantes` : "Voir les jours suivants"} (${nDates(total - shownN)} restante${total - shownN > 1 ? "s" : ""})${suite ? `<span class="po-suiteof">dont la suite du ${esc(suite)}</span>` : ""}</button>` : "");
    const open = (id) => ((list.querySelector(`#${id}`) || {}).open || opt.open === id ? " open" : "");
    const daysHtml = (id, xs, n) => { const gs = poDayGroups(xs, n, !phone), shownN = gs.reduce((a, g) => a + g.xs.length, 0);
      poShown[id] = shownN;
      return gs.map((g) => {
      const head = `<h3 class="po-day">${esc(poCap(g.w))} <span class="po-dn">· ${nDates(g.total)}</span></h3>`;
      const li = (x, k) => row(x, `${id}-${g.start + k}`);
      const cut = phone ? g.xs.length : PO_DAY_FIRST;   // a phone's page is already 20 dates: no fold inside a day
      const first = g.xs.slice(0, cut), more = g.xs.slice(cut);
      return `${head}<ul class="jpo-list">${first.map(li).join("")}</ul>${more.length ? `<details class="po-dayrest"><summary>Voir les ${fmt(more.length)} autres dates du ${esc(g.w)}</summary><ul class="jpo-list">${more.map((x, k) => li(x, k + cut)).join("")}</ul></details>` : ""}`;
    }).join("") + moreBtn(id, shownN, xs.length, gs.length && gs[gs.length - 1].total > gs[gs.length - 1].xs.length ? gs[gs.length - 1].w : null); };
    const group = (id, title, intro, xs, n) => (xs.length ? `<details class="po-group" id="${id}"${open(id)}><summary>${title} (${fmt(xs.length)})</summary>${intro}${daysHtml(id, xs, n)}</details>` : "");
    const status = document.getElementById("po-count");
    const nLigne = kept.filter((k) => k.x.virtuel).length;
    // one type chosen: no « 0 en ligne » half; nothing kept: the box below says it, the status only counts (independent review 3)
    const countTxt = !kept.length ? "Aucune date pour ces critères."
      : poUI.type === "tous" ? `${nDates(kept.length)} : ${fmt(kept.length - nLigne)} sur place, ${fmt(nLigne)} en ligne.`
      : `${nDates(kept.length)} ${poUI.type === "ligne" ? "en ligne" : "sur place"}.`;
    // the list and the status change in the SAME draw (the box's typing is debounced before draw, never the status alone)
    if (status) status.textContent = countTxt;
    const sum = document.getElementById("po-fsum");
    if (sum) sum.textContent = fsum();   // the count is right under it (#po-count): said once
    const see = document.getElementById("po-see");
    if (see) see.textContent = kept.length ? `Voir les ${nDates(kept.length)}` : "Aucune date : voir les solutions";
    const avant = document.querySelector(".po-avant"); if (avant) avant.hidden = !kept.length;
    // « En ligne » alone: the distance does nothing, so its chips are disabled and say why (independent review 3, M1); no town
    // chosen (a département or the whole of France): no distance to choose, the chips are not shown
    const kmFs = document.querySelector("#po-filters .po-fs-km"), kmOff = poUI.type === "ligne";
    if (kmFs) { kmFs.hidden = !pt; kmFs.disabled = kmOff; const o = kmFs.querySelector(".po-kmoff"); if (o) o.hidden = !kmOff; }
    // the agenda: every coming date of the list that fits a calendar (not a range of weeks), PO_ICS_MAX at most
    const icsAll = document.getElementById("po-ics-all"), icsN = kept.filter((k) => poIcsOk(k.x, today)).length;
    // (more than PO_ICS_MAX: no button, each date keeps its own; a calendar is not filled with a whole region's season)
    // independent review 10: the over-cap line sits UNDER the list (never a negative first line), the button names the gap
    const gapPast = kept.filter((k) => (k.x.fin || k.x.date) < today).length, gapLong = kept.length - icsN - gapPast;
    const gapTxt = [gapPast ? `${fmt(gapPast)} déjà passée${gapPast > 1 ? "s" : ""}` : "", gapLong ? `${fmt(gapLong)} sur plus de deux semaines` : ""].filter(Boolean).join(" et ");
    if (icsAll) icsAll.innerHTML = !icsN ? "" : icsN > PO_ICS_MAX ? `<span class="muted small">${ICONS.calendar}Tout ajouter à votre agenda : ${fmt(PO_ICS_MAX)} dates au plus (précisez le lieu ou la formation).</span>`
      : `<button type="button" class="btn-sec" data-po-icsall="1">${ICONS.calendar}Ajouter ${icsN > 1 ? `ces ${fmt(icsN)} dates` : "cette date"} à mon agenda (.ics)</button>${gapTxt ? `<span class="muted small po-icsgap"> Hors agenda : ${gapTxt} (voyez-les dans la liste).</span>` : ""}`;
    const icsFar = document.getElementById("po-ics-far");
    if (icsFar) icsFar.textContent = icsN > PO_ICS_MAX ? `Pour ajouter la liste à votre agenda, précisez un lieu ou une formation (${fmt(PO_ICS_MAX)} dates au plus).` : "";
    const nov = document.querySelector(".po-noville"); if (nov) nov.hidden = poUI.lieu !== undefined;
    const crit = document.getElementById("po-crit"); if (crit) crit.textContent = fsum();   // a wide screen: what the list is read for
    const back = document.getElementById("po-lieu-home"); if (back) back.hidden = poUI.lieu === undefined;
    for (const b of document.querySelectorAll("#po-filters [data-po-k]")) {
      if (b.dataset.poK === "reset") b.hidden = isDefault();
      else b.setAttribute("aria-pressed", String(String(poUI[b.dataset.poK]) === b.dataset.poV && !(kmOff && b.dataset.poK === "km")));
    }
    let empty = "";
    if (!kept.length) {
      const acts = poWiden(poUI, L);
      empty = `<div class="po-empty"><p>Vos critères : ${esc(fsum())}. <strong>Pour voir des dates :</strong></p>
        ${acts.length ? `<div class="toolbar">${acts.map(([k, v, t]) => `<button type="button" class="btn-sec" data-po-set="${k}" data-po-v="${esc(v)}">${t}</button>`).join("")}</div>` : ""}</div>`;
    }
    list.innerHTML = empty || `${next.length ? daysHtml("po-next", next, poUI.n)
      : '<p class="small">Aucune date ponctuelle à venir pour vos critères : voyez les dates ci-dessous.</p>'}
      ${group("po-long", "Visites possibles sur une longue période", '<p class="small">Ces dates couvrent plus de deux semaines : demandez à l\'établissement quel jour et à quelle heure venir.</p>', longs, poUI.nl)}
      ${group("po-past", "Déjà passées cette saison", "", past, poUI.np)}`;
    const cbox = document.getElementById("po-conc");
    if (cbox) {
      const shown = conc.map((k) => ({ k, dates: poConcKeep(k, poUI, today) })).filter((c) => c.dates.length || (!(c.k.dates || []).length && poConcQ(c.k, poUI)))   // no date at all: its site, as before
        .sort((a, b) => (b.dates.length > 0) - (a.dates.length > 0));   // review 7: the ones with dates first (stable otherwise)
      cbox.innerHTML = shown.length ? shown.map(({ k, dates }) => `${jpoConcours({ ...k, dates: dates.map((e) => ({ ...e, passee: e.date < today })) }, today, "agenda")}<p class="small">${fmt(k.formations.length)} formation${k.formations.length > 1 ? "s" : ""} recrute${k.formations.length > 1 ? "nt" : ""} par ce concours.</p>`).join("")
        : '<p class="muted small">Aucune session de concours ne correspond à vos critères.</p>';
      const jump = document.getElementById("po-jumps");
      const nConc = shown.reduce((s, c) => s + c.dates.length, 0);
      if (jump) jump.innerHTML = nConc ? `<button type="button" class="linkish" data-po-jump="po-conc-h">Concours : ${nDates(nConc)} <span aria-hidden="true">↓</span></button>` : "";
    }
    // « Voir les jours suivants » is said too (review 4): the count, then how many dates were added
    if (opt.added && status) { const add = (poShown[opt.added] || 0) - opt.from; if (add > 0) status.textContent = `${countTxt} ${fmt(add)} de plus affichée${add > 1 ? "s" : ""} ci-dessous.`; }
    const f = opt.focus ? document.querySelector(opt.focus) : null;
    if (f) { const d = f.closest("details.po-dayrest"); if (d) d.open = true; f.focus({ preventScroll: false }); }
  };
  // a note that says why the chips are inactive comes BEFORE them, tied to the fieldset (review 5)
  const pills = (key, label, opts, note = "", first = false) => `<fieldset class="po-fs po-fs-${key}"${first ? ' aria-describedby="po-kmoff"' : ""}><legend>${label}</legend>${first ? note : ""}<div class="obs-pills po-pills">${opts.map(([k, t]) =>
    `<button type="button" data-po-k="${key}" data-po-v="${esc(String(k))}" aria-pressed="${String(poUI[key]) === String(k)}">${esc(t)}</button>`).join("")}</div>${first ? "" : note}</fieldset>`;
  // owner, 2026-12-18: the place is chosen here (a town or a département), « Mon profil »'s town written in it at first
  const lieuMsg = () => (home ? `Votre ville de « Mon profil » : ${esc(villeLabel(home))}. Choisir un autre lieu ici ne la change pas.` : 'Vide : toute la France. <a href="#/profil">Enregistrer ma ville dans Mon profil</a>');
  const poLieu = `<div class="po-lieuf"><label for="po-lieu">Ville ou département</label>
      <input type="search" id="po-lieu" list="po-lieux" aria-describedby="po-lieu-out" autocomplete="off" placeholder="ex. Lyon (69) ou Rhône" value="${esc(poLieuLabel(C()))}">
      <datalist id="po-lieux"></datalist><p class="small po-lieuout" id="po-lieu-out" aria-live="polite">${lieuMsg()}</p>
      ${home ? `<button type="button" class="linkish po-lieuhome" id="po-lieu-home"${poUI.lieu === undefined ? " hidden" : ""}>Revenir à ma ville : ${esc(villeLabel(home))}</button>` : ""}</div>`;
  $view.innerHTML = `<div class="card po-top"><h1>Portes ouvertes et webinaires près de chez moi</h1>
    ${phone ? "" : `<p class="po-lead">${PO_LEAD}</p>`}
    ${phone && !home ? '<p class="small po-noville">Toutes les dates de France. <button type="button" class="linkish" id="po-lieu-go">Choisir une ville ou un département</button></p>' : ""}
    ${phone ? `<details class="po-fold no-print"><summary>Filtrer <span class="po-fsum" id="po-fsum"></span></summary>` : ""}
    <div class="po-filters no-print" id="po-filters">
      ${poLieu}
      ${pills("type", "Type", [["tous", "Tout"], ["place", "Sur place"], ["ligne", "En ligne"]])}
      ${pills("periode", "Période", [["avenir", "À venir"], ["saison", `Toute la saison ${A.saison ? A.saison.annees : ""}`]])}
      <div class="po-qf"><label for="po-q">Formation</label><input type="search" id="po-q" value="${esc(poUI.q)}" placeholder="BTS, licence, infirmier…" autocomplete="off"></div>
      ${pills("km", "Distance", PO_KM.map((k) => [k, k ? `${k} km` : "Toute la France"]), '<p class="small po-kmoff" id="po-kmoff" hidden>La distance ne compte pas pour les sessions en ligne.</p>', true)}
      <p class="small muted po-note">Le lieu reste dans ce navigateur : la distance, à vol d'oiseau, est calculée ici. Les sessions en ligne sont montrées quel que soit le lieu.</p>
      <div class="po-resetf"><button type="button" class="btn-sec" data-po-k="reset" hidden>Réinitialiser les filtres</button>${phone ? '<button type="button" class="btn-sec" id="po-see">Voir les dates</button>' : ""}</div></div>${phone ? "</details>" : ""}</div>
  <section class="card"><h2 id="po-dates-h" class="po-dates-h" tabindex="-1">Les dates</h2>
    <div class="po-head"><p class="po-count" id="po-count" role="status" tabindex="-1"></p><p class="po-jumps" id="po-jumps"></p></div>
    ${phone ? "" : '<p class="small muted po-crit" id="po-crit"></p>'}
    <p class="po-icsall no-print" id="po-ics-all"></p>
    <p class="small po-avant">${phone ? "Vérifiez chaque date avant de vous déplacer, surtout « À vérifier »." : PO_AVANT}</p>
    <div id="po-list"></div>
    <p class="small muted po-icsfar no-print" id="po-ics-far"></p>
    ${phone ? `<details class="po-lirefold"><summary>Comment lire cette liste</summary><p class="small">${PO_LEAD}</p><p class="small">${PO_AVANT}</p>` : ""}<ul class="muted small po-lire">
      <li>${A.n_formations ? `En France, ${String(pctCov).replace(".", ",")} % des formations ont déjà publié une date cette saison (${fmt(A.n_avec_date)} sur ${fmt(A.n_formations)}). ${poSansDate(A)}` : "Les dates ne sont pas encore disponibles."}</li>
      <li>Chaque ligne regroupe les formations d'un établissement le même jour, sur place ou en ligne. Quand une formation n'a pas de date à elle, on montre les dates de son université.</li>
      <li>Les offres en apprentissage n'ont pas de page sur SupCompass : leur nom n'est pas un lien.</li>
      <li>« Ajouter à mon agenda » prépare un fichier .ics dans ce navigateur, rien n'est envoyé : sous chaque date à venir, et pour toute la liste quand elle compte ${PO_ICS_MAX} dates au plus. Les visites sur une longue période n'y sont pas ajoutées.</li>
      <li>Sources : Onisep, Idéo-Structures (licence ODbL), la fiche Parcoursup de la formation et le site de l'établissement${A.aujourdhui ? `, lus au plus tard le ${esc(frDate(A.aujourdhui))}` : ""}.</li></ul>${phone ? "</details>" : ""}</section>
  ${conc.length ? `<section class="card" id="po-conc-card"><h2 id="po-conc-h" tabindex="-1">Concours : webinaires et journées d'information</h2><div id="po-conc"></div><p class="muted small">Les mêmes critères de type, de période et de formation s'appliquent ; un concours vaut pour toute la France.</p></section>` : ""}`;
  // the controls: one listener on the page's own blocks (never on #view, which outlives the visit)
  const qbox = document.getElementById("po-q");
  const set = (k, v, opt) => {
    if (k === "reset") { Object.assign(poUI, PO_DEFAULT); delete poUI.lieu; lieuShow(); }
    else if (k === "lieu") { poUI.lieu = v ? poUI.lieu : null; lieuShow(); }
    else poUI[k] = k === "km" ? Number(v) : v;
    if (k === "reset" || k === "q") { poUI.codes = null; poUI.terms = null; poUI.internat = false; poUI.seq++; if (qbox) qbox.value = poUI.q; }
    poUI.n = step; poUI.nl = step; poUI.np = step; draw(opt);
  };
  const filters = document.getElementById("po-filters");
  if (filters) filters.onclick = (e) => {
    const b = e.target.closest("button[data-po-k]");
    if (b) set(b.dataset.poK, b.dataset.poV);
    if (e.target.closest("#po-see")) {                 // a phone: close the filters and read the list they give
      const fold = e.target.closest("details.po-fold"); if (fold) fold.open = false;
      const h = document.getElementById("po-count"); if (h) h.focus();
    }
  };
  const results = document.getElementById("po-list") && document.getElementById("po-list").closest("section");
  // the page's ONE status says the file is ready, after the count
  const icsOut = (t) => { const o = document.getElementById("po-count"); if (o) o.textContent = `${o.textContent.replace(/\sFichier prêt\s: .*$/, "")} ${t}`; };
  if (results) results.onclick = (e) => {
    const s = e.target.closest("button[data-po-set]"), m = e.target.closest("button[data-po-more]");
    const one = e.target.closest("button[data-po-ics]"), all = e.target.closest("button[data-po-icsall]");
    if (one && rows.has(one.dataset.poIcs)) {
      const x = rows.get(one.dataset.poIcs);
      poSave(poIcs([poAvecVille(x, C())], A, today, location.origin), `portes-ouvertes-${x.date}.ics`);
      icsOut(`Fichier prêt : ouvrez-le pour ajouter le ${jpoWhen(x)} à votre agenda.`);
    }
    if (all) {
      const xs = evs.filter((x) => poKeep(x, A, C(), poUI, today) && poIcsOk(x, today)).sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0));
      if (xs.length && xs.length <= PO_ICS_MAX) {
        poSave(poIcs(xs.map((x) => poAvecVille(x, C())), A, today, location.origin), "portes-ouvertes.ics");
        icsOut(`Fichier prêt : ouvrez-le pour ajouter ${xs.length > 1 ? `ces ${fmt(xs.length)} dates` : "cette date"} à votre agenda.`);
      }
    }
    const sb = e.target.closest("button.po-srcb");
    if (sb && sb.nextElementSibling) { const o = sb.getAttribute("aria-expanded") !== "true"; sb.setAttribute("aria-expanded", String(o)); sb.nextElementSibling.hidden = !o; }
    if (s) set(s.dataset.poSet, s.dataset.poV, { focus: "#po-count" });
    if (m) {
      const id = m.dataset.poMore, k = { "po-next": "n", "po-long": "nl", "po-past": "np" }[id];
      if (k) { const from = poShown[id] || poUI[k]; poUI[k] = from + step; draw({ focus: `[data-po-i="${id}-${from}"]`, open: id, added: id, from }); }
    }
  };
  // the place box: the communes are loaded on first use (/api/communes, no parameter), searched here; a place understood is
  // applied after a pause, an unclear one changes nothing and says so
  const lbox = document.getElementById("po-lieu"), lout = document.getElementById("po-lieu-out"), llist = document.getElementById("po-lieux");
  function lieuShow() { if (lbox) { lbox.value = poLieuLabel(C()); lbox.removeAttribute("aria-invalid"); } if (lout) lout.innerHTML = lieuMsg(); }
  let lt = null;
  if (lbox) {
    lbox.addEventListener("focus", () => { communesLoad(); }, { once: true });
    lbox.addEventListener("keydown", (e) => { if (e.key === "Enter") e.preventDefault(); });
    lbox.oninput = () => {
      clearTimeout(lt);
      lt = setTimeout(async () => {
        const txt = lbox.value, Cm = await communesLoad();
        if (!lbox.isConnected || lbox.value !== txt) return;
        if (llist) llist.innerHTML = poLieuOptions(txt, Cm, deps).map((o) => `<option value="${esc(o)}">`).join("");
        const L = poLieuParse(txt, Cm, deps);
        if (L === undefined) {
          // review 9: a place not understood says what the list still shows; homonyms are buttons (a datalist is hard to see)
          const hs = poHomonymes(txt, Cm || []).slice(0, 8);
          lbox.setAttribute("aria-invalid", "true");
          if (hs.length > 1 && llist) llist.innerHTML = "";   // review 10: the homonyms once, as buttons, not again in the suggestions
          const st = document.getElementById("po-count"); if (st) st.textContent = st.textContent.replace(/\sFichier prêt\s: .*$/, "");
          if (lout) lout.innerHTML = hs.length > 1 ? `Plusieurs communes portent ce nom : <span class="po-homs">${hs.map((c) => `<button type="button" class="btn-sec" data-po-lieu="${esc(villeLabel(c))}">${esc(villeLabel(c))}</button>`).join("")}</span> La liste montre encore : ${esc(placeTxt())}.`
            : `${Cm ? "Lieu non reconnu : choisissez une commune ou un département dans la liste." : "La liste des communes n'a pas pu être chargée : choisissez un département."} La liste montre encore : ${esc(placeTxt())}.`;
          return;
        }
        lbox.removeAttribute("aria-invalid");
        poUI.lieu = L; poUI.n = step; poUI.nl = step; poUI.np = step;
        if (lout) lout.textContent = !L ? "Toute la France." : L.t === "dep" ? `Dates du département : ${L.nom} (${L.v}).` : `Autour ${poDe(villeLabel(L))}${home && L.lat === home.lat && L.lon === home.lon ? ", votre ville" : ""}.${PO_ARR.test(txt.replace(/\s*\(\w{1,3}\)\s*$/, "").trim()) ? " L'arrondissement n'est pas distingué : la distance part du centre de la commune." : ""}`;
        draw();
      }, PO_TYPE_MS);
    };
  }
  if (lout) lout.onclick = (e) => { const h = e.target.closest("button[data-po-lieu]"); if (h && lbox) { lbox.value = h.dataset.poLieu; lbox.oninput(); lbox.focus(); } };
  const homeBtn = document.getElementById("po-lieu-home");
  if (homeBtn) homeBtn.onclick = () => { delete poUI.lieu; lbox && lbox.removeAttribute("aria-invalid"); lieuShow(); poUI.n = step; poUI.nl = step; poUI.np = step; draw(); if (lbox) lbox.focus(); };
  const go = document.getElementById("po-lieu-go");
  if (go) go.onclick = () => { const f = document.querySelector("details.po-fold"); if (f) f.open = true; if (lbox) lbox.focus(); };
  const jumps = document.getElementById("po-jumps");
  if (jumps) jumps.onclick = (e) => { const j = e.target.closest("button[data-po-jump]"); const t = j && document.getElementById(j.dataset.poJump); if (t) t.focus(); };
  // the formation box: the names' text at once, then the search engine's codes for the same words (the search page's
  // /api/search/codes: the typed words only, never the town); only the latest answer for the words still typed is kept
  let qt = null, dt = null;
  if (qbox) qbox.oninput = () => {
    poUI.q = qbox.value; poUI.codes = null; poUI.terms = null; poUI.internat = false; poUI.n = step; poUI.nl = step; poUI.np = step;
    // the list and its status are drawn once the student pauses (never a status older than the list)
    clearTimeout(dt); dt = setTimeout(() => draw(), PO_TYPE_MS);
    clearTimeout(qt);
    const q = qbox.value.trim(), seq = ++poUI.seq;
    if (q.length < 2) return;
    qt = setTimeout(async () => {
      let d = null;
      try { d = await api(`/api/search/codes?q=${encodeURIComponent(q)}`); } catch (e) { return; }
      if (seq !== poUI.seq || $view.dataset.rendered !== marker || d.partial) return;
      poUI.codes = new Set(d.codes || []); poUI.terms = Array.isArray(d.terms) ? d.terms : null; poUI.internat = !!d.internat; clearTimeout(dt); draw();
    }, 350);
  };
  draw();
}
