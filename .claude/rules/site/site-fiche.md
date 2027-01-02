---
paths:
  - "suptracker/front/08-fiche-profils.js"
  - "suptracker/front/11-fiche-resume.js"
  - "suptracker/front/13-fiche-vie.js"
  - "suptracker/front/14-fiche-page.js"
  - "suptracker/front/15-fiche-suites.js"
  - "suptracker/front/16-comparateur.js"
  - "suptracker/suptracker/evolution.py"
  - "suptracker/suptracker/prevision.py"
  - "suptracker/scripts/redteam_audit8h.py"
  - "suptracker/tests/test_audit8h.py"
  - "suptracker/scripts/redteam_audit8j.py"
  - "suptracker/tests/test_audit8j.py"
  - "suptracker/scripts/redteam_audit8k.py"
  - "suptracker/tests/test_audit8k.py"
  - "suptracker/scripts/redteam_audit8l.py"
  - "suptracker/tests/test_audit8l.py"
  - "suptracker/scripts/redteam_bulles.py"
  - "suptracker/tests/test_bulles.py"
  - "suptracker/scripts/redteam_chiffres.py"
  - "suptracker/tests/test_chiffres.py"
  - "suptracker/scripts/redteam_clair.py"
  - "suptracker/tests/test_clair.py"
  - "suptracker/scripts/redteam_debloques.py"
  - "suptracker/tests/test_debloques.py"
  - "suptracker/scripts/redteam_evolution.py"
  - "suptracker/tests/test_evolution.py"
  - "suptracker/scripts/redteam_fiche_telephone.py"
  - "suptracker/tests/test_fiche_telephone.py"
  - "suptracker/scripts/redteam_langage.py"
  - "suptracker/tests/test_langage.py"
  - "suptracker/scripts/redteam_lisible.py"
  - "suptracker/tests/test_lisible.py"
  - "suptracker/scripts/redteam_ouverts.py"
  - "suptracker/tests/test_ouverts.py"
  - "suptracker/scripts/redteam_tauxprofil.py"
  - "suptracker/tests/test_tauxprofil.py"
  - "suptracker/scripts/redteam_tour5.py"
  - "suptracker/tests/test_tour5.py"
  - "suptracker/scripts/redteam_tour7.py"
  - "suptracker/tests/test_tour7.py"
  - "suptracker/scripts/redteam_unchiffre.py"
  - "suptracker/tests/test_unchiffre.py"
  - "suptracker/suptracker/vie.py"
---

# Formation page, comparator, one figure per question

- **"Pour votre profil" (sprint R2, owner 2026-11-11).** L'essentiel shows the official access rate, then ONE figure for the profile
  with its source in words (`profileRate`, `profileRateTile`): the figure the "Selon votre bac" card shows, same rules, same order:
  bac général = own report row (doublette, else its "Autres" line) when the report has a bac général table (no row = said, never an
  estimate), else similar formations, else the card's "votre bac" row (the national-group estimate was removed on 2026-12-13); bac techno/pro = own report line
  (`pickVoie`), else the card's "votre bac" row (this formation's route proposal rate, the page's campaign, "peu de candidats"
  below 20; never Plan B's latest-campaign estimate: review). Route rates and estimates are read at the PAGE's campaign (their
trend entry; the top-level figure is the lineage's latest: Codex). Report figures carry their counts; no two distinct specialties = a
  link to Mon profil. Outside terminale the estimate takes the profile's place. Published replaces estimate, never beside it.
  Owner, 2026-11-18: the official rate and the profile's figure are ONE cell (`accesTile`, two halves + one short sentence saying
  what each is), spanning two columns; then the zone, admits and jobs tiles (Robustesse 2035 left L'essentiel). Two DIFFERENT specialties in terminale, one artistic at most (owner, 2026-11-12): the
  form's second list never offers the first; the pair is made distinct BEFORE it is saved (`spe2Of`, a swap), a stored identical
  pair shows "Choisissez" and a warning, never another specialty it does not carry (Codex). Red team
  `redteam_tauxprofil.py` (Z1-Z6).
- **Évolution de la cohorte (owner, 2026-11-22).** The evolution charts are COLOURED: categorical `--k1..--k4` (k4 = neutral
  reference) and the mention ramp `--m1..--m5` (TB félicitations darkest in BOTH themes), every theme block + print, each >= 60 from zones, routes and
  accent, lines >= 3:1, apart under three colour-blindnesses, each line its own dash (an exception to R4's grey ramp, for this page
  only; routes keep `--voie-*`). « Vous parmi les admis » (`mentionYears`): per year, admits (néo-bacheliers, mention known) with the
  student's mention or lower / strictly lower from published counts; with an average the R5 estimate below it; all bacs; browser only.
  The pair per year (`pairByYear`, `/api/lineage` `rapports` = `rapports.lineage_pairs`: THAT code's report of THAT session,
  cross-checked): own line, else « Autres » (never beside an unknown label), else no point; other years the page's estimate; a published
  point is a square, an estimate a diamond, never both the same year. The student's curve is heavier, tagged « vous » / « votre bac »;
  personal cards first; no pair card for a bac techno / pro profile. Six context curves (`evolution.py`, `/api/lineage` `contexte`, each
  campaign with its OWN code): access rate + band P25-P75 of the same `fil_lib_voe_acc` (>= 20) + prevision.py's next range (coverage as
  measured); « Votre bac » per year for techno/pro (`pickVoie` on that campaign's report, else the route rate); vœux par place vs the
  type median, « Forte demande » = type P90 in words; capped call depth; offer timing without zero-admit campaigns. Red team EV13-EV18. Red team `redteam_evolution.py` (EV1-EV12; quality >= 90 = 0.6 measured
  + 0.4 independent screenshot review `scripts/evolution_review.json`, the review alone >= 80).
- **Formation page on a phone (audit PR 5, owner 2026-11-24).** « Emploi et métiers » opens on the jobs (metiersCard), the
  robustesse message last (no tile in L'essentiel). A link about one card carries `data-goto-card` (its card an id): the
  page scrolls to that card under the sticky tab bar (apprenticeship link -> `#app-card`, the « Après la formation » link -> `#robustesse`).
  « Compléter ma liste » comes right after the reading of the list. Stacked cells are `display: flow-root` (never overflow:
  hidden, which clipped the « i » buttons' 44 px zone) and a stacked table's `.scroll` shows overflow. Red team
  `redteam_fiche_telephone.py` (FT1-FT6; FT4 taps every « i » button on an emulated phone).
- **One figure per question (audit PR 2, owner 2026-11-23).** A name always means the same figure on every page.
  - « Taux d'accès de ce bac » = `carte.bac_lines` (own cross-checked report of the latest campaign, else the site's estimation
    starred, a masked table « non publié »), drawn by ONE function `bacAccesHtml` on the search card and in « Selon votre bac »
    (`/api/formation` `bacs`, latest campaign only); the ministry's proposal rate there is « Propositions reçues, toutes phases ».
  - « Admis avec votre mention ou moins » = the zone's reading with no average (`mentionShareOf`: the series' exact bounds,
    else the all-bacs share), ONE formatter (`mentionShareTxt`) with who it counts (`mentionWho`), on the card and in Mes vœux;
    with an average, « Admis sous votre moyenne » (the R5 range, estimation). Never the [strictly lower ; lower or equal] range.
  - « Vos deux spécialités » = `dblFigure` (voeux.figures) on the card and in Mes vœux = L'essentiel's « Pour votre profil ».
  - Red team `redteam_chiffres.py` (CH1-CH5; CH4 compares the three pages in a browser on real data).
- **Plain words, the testers' list (lot 1, PR 10, owner 2026-11-26).** « nouveau(x) bachelier(s) », never « néo-bachelier » (only quoted as
  the official word, glossary); « SIES » only beside « ministère »; « Prévisions divergentes » (never « Pas de conclusion »); « N fois la
  moyenne » (never « ×N »); an académie DISPLAYED through `acadLabel` (Besançon, Étranger; keys raw); `profileRate` prints report lines
  through `rpLabel`; job-page codes (ISCO, FAP, O*NET, θ, the ILO table) only inside `details.more-card` « Détail du calcul »,
  folded, never removed. Red team `redteam_langage.py` LA11-LA13 (LA12 browser, nightly).
- **One figure per question, in percent (lot 1, PR 11, owner 2026-11-26).** The percent stays the figure (comparable across sizes, Parcoursup's
  unit), its counts printed beside it, smaller. Mes vœux, bac techno / pro: ONE « Pour votre bac » column (report line, else the zone's
  estimate labelled; never both: `vxVoieFigure`), the rate column is the OFFICIAL rate for every bac. Mes vœux's position = the search
  card's (`vxPos` + `cartePosFigure`). « Selon votre bac » opens on L'essentiel's figure (`profileLead`), the per-route table folded « pour
  comparer ». Call history says « rang ». A search card fits the visible phone screen: per-bac rates, most represented line and
  apprenticeship offers in ONE `<details>` (`carteMore`); « Rechercher » scrolls to the count on a phone (`carteJump`, status line, focus
  on the count since audit 10, PR 9). Prévision headlines folded. Shared list: `v=` route (checked), « zones lues sans la moyenne ». Red team `redteam_unchiffre.py` (UC1-UC10).
- **Audit 7 fixes (2026-12-03).** A report pair line prints the profile's short names (« Mathématiques + SES »; `rpLabel` stays
  ONE line, twin `seo.rp_label`; keys unchanged); a typed place reads « st »/« ste » as saint/sainte and hyphens/apostrophes as spaces
  (`lieuKey`, never a near name); Inserjeunes' row that IS the formation prints the page's title (`titre` from `api._insertion_block`),
  its table stacked; « sans mention » in `mentionWords` and `profileLine`; list rows print the diploma type (`filiTxt`, voeux `fili`); no typed contact
  retention; « classé assez haut ne veut pas dire admis » in the small-cohort help (L'essentiel's zone tile: its title, never a line, MB5); the reorientation estimate says « ajusté »; a licence's
  masters' jobs counted right above the jobs card (« les métiers ci-dessous sont ceux de la licence seule ») (`lmJobsHint` -> `#lm-card`); apprentice pay table first. Red team `redteam_lisible.py` (LS1-LS11).
- **Audit 7 round 5 (2026-12-04).**
  - L'essentiel's zone pill takes zoneBadgeOf's weak reading (an uncertain or small-cohort sécurité = « Sécurité incertaine »).
  - Mes vœux's zone note names the « Vos deux spécialités » figure when it is the same report line (same counts and session), never
    printing it twice.
  - Bac général pairs are folded for a bac techno or pro student.
  - « Établissements qui publient ce taux »; no « audience anonyme » (the daily pseudonym is said).
  - A fiche CVEC amount other than the official one is said (`cvecFicheNote`, word-first, 50-200 €); the fee tile names the formation
    continue tariff.
  - A town the keyword names (`kwTown`, towns only, no typed place) orders by distance after the words, never filters.
  - No car duration under `TR_VILLE_KM` (20) km of road.
  - The access fold opens on « Pas vos chances d'admission ».
  - Red team `redteam_tour5.py` (RT1-RT10).
- **Audit 7 round 7 (2026-12-06).** The formation continue fee is « indiqué plus loin, souvent plus élevé » (tile note, `FC_TOTAL`,
  `FC_TOTAL_REO`; never « plus bas », no amount); L'essentiel's uncertain zone names « Pourquoi cette zone ? » (never « peu de
  données »); the small-cohort badge says « … de votre bac y sont finalement entrés » (help keeps « ont accepté une place »);
  `zoneWhyHtml`'s conclusion says when the badge's name is the uncertain one; a shared list with zones prints `zoneLegend()`; the
  home's guide card reads the profile bar's own answer (`guideBarLecture`, same `vxQuery`, never a request) and is redrawn when it
  arrives (`guideCardRefresh`). Red team `redteam_tour7.py` (TS1-TS7).
- **Parcours débloqués (sprint A1, owner 2026-12-05; Robustesse 2035 kept as it is).** The bac techno / pro filières table of
  « Où je me situe » is `table.stack` like the bac général one. With NO profile the Plan B card reads nothing (no request, never a
  default profile, never « pour votre profil »): it says what a profile adds and links « Mon profil ». « Compléter ma liste »: the
  alert says the card « cherche »; when no filière of the list has a solid sécurité the heading says so and points to « Où je me
  situe », the search's zone filter and the professeur principal (words only, no figure, the same-filière rule unchanged). Fees
  outside « privé payant »: `vie.signal`, `GET /api/frais` (no parameter, PUBLIC cache): latest campaign, never a paid contract,
  the fiche's « Par année » line: the amount ONLY when the line is a plain sum of at least `FRAIS_SEUIL` (1,000 €), else 0 = « frais
  à lire sur la fiche », NEVER the largest amount of the line (it may be a four-year total or an income bracket); `paidBadge` falls
  back to `fraisBadge` on every row; `planb.paid` alone still hides, orders and counts. A L.AS is named (« L.AS · option accès
  santé », `lasBadge`, `seo.las`) on the search card, the formation page and the indexable page: the ministry gives it its licence's
  name. `/metier/<id>` counts what the app counts (`seo.metier_depart` = `parcours.for_metier`'s `n_depart` and routes), never the
  formations of the job's own diploma alone, whatever the job's status (a job « sans études après le bac » with routes prints both);
  its rows are examples (said) and carry « privé payant ». Elite red team of A1 (2026-12-05): NO page waits for `/api/frais` (a row
  drawn before the answer leaves a hidden `data-frais` mark, `fraisFill` completes it; the FIRST ROW needing it asks, never the router before a page's first screen: VT6's phone list); an amount
  the line gives for students outside the EU only is not read (`vie.montants_cites`), a fee written without « € » or in pounds is
  « à lire » (`montants_nus`, `frais_a_lire`; third-party text capped at 2,000 characters); a stored profile that cannot be read is
  no profile (`lisible` in `loadPlanB`, never Maths + SES). Red team `redteam_debloques.py` (PD1-PD9; PD8 browser).
- **Left open by the A1 red team, fixed (2026-12-12).** The « privé payant », « frais » and « L.AS » badges carry the site's « i »
  (`tipTxt`, the title's own text: a phone has no hover); the phone tab bar keeps ONE row (`.tabbar { flex-wrap: nowrap }`: it is a
  `nav`, which wraps; no gaps under 360 px); a toolbar badge may wrap; « Compléter ma liste » with only some filières empty counts
  the others in its heading (`cpPartiel`); the reorientation list of Mes vœux names a L.AS (`fili`, `filiTxt`); the stacked bac
  techno / pro filières table keeps the estimate's « i » in its cells (`.tip-stack`). Red team `redteam_ouverts.py` (OV1-OV8; OV6
  browser, nightly, 320 px).
- **Moins de chiffres, plus clair (sprint A4, owner 2026-12-06).** A search card shows ONE figure big, the profile's
  (`carteProfil` = L'essentiel's `profileRate`, red team MC13 on 652 real cards: bac général = `dblParts`: own report pair
  line incl. « Autres », an own bac général table without it = « — » (`bg_table`), else semblables, never the
  group's national figure or ratio (removed 2026-12-13), else the route; bac techno / pro = `pickVoie` line, else the route: a
  published `carte.bac_lines` report rate, else `/api/carte/chiffres` `route` (the route's estimated access, latest campaign);
  outside terminale = the reo estimate; a failed request says « indisponible », never « chargement » forever), its source in words, every computed one `estimTag`; the official rate small under it; the admits' position, the
  per-bac rates and the most represented line in `carteMore` (never removed). Each formation tab opens on `ficheAnswers`'s
  answer (only what the page holds, « pas vos chances d'admission »); « Y entrer » since sprint 9.1 of January 2027 (approved by the
  owner on 30 December 2026): no opening paragraph where L'essentiel already gives the profile's figure, else kept in « Tous les taux d'accès ». The search starts from the stored profile's town
  (`CARTE_KM_DEFAULT` = 50 km; else its académie: audit 7 round 8, 2026-12-12, the académie first put far towns before ones 1 km
  away) only on a first visit with no shared / old link and no saved filters, said with
  « Chercher dans toute la France » (the map back to `CARTE_FRANCE`: the list keeps what the map shows, Codex); a kept « Votre zone » filter is said with its clear button. « Mon profil »: one « Ce que ça
  change » sentence per field, the rest folded; average and lycée / bourse folded. Unknown route or 404 = `viewIntrouvable` (twin
  `seo.not_found_body`, server status 404). `og:image` = `static/og.png` (1200 x 630, `scripts/og_image.js`) on the CANONICAL
  origin with its digest. A 404 / 422 of a page's own request = `viewIntrouvable` (the server's sentence kept, `NF_WHAT`); any
  other failure « Page indisponible » with one h1. The automatic place is written like the place box (`acadLieu`), stored
  with the filters (`F.auto`), never « Étranger », cleared when the student changes the place. `#trust` « D'où viennent ces chiffres ? » on `TRUST_PAGES` only (never home, info, job pages, an unknown
  page). Typed search words expire after `QUERY_RETENTION_DAYS` (62; op « w », SQLite and Lua), are never read past it
  (`query_day_kept`) and older keys are purged (SQLite store open, the dashboard's read once a day: Codex); `/api/compare` and
  `/api/projet/liste` are private POST routes (no-store). Red team `redteam_clair.py` (MC1-MC13; MC11 browser, nightly; MC13 real).
- **Two key figures side by side (owner, 2026-12-13, option A; REVERSES sprint A4's fold of the position and R2's « official rate
  first » with a terminale profile).** Search card (`carteFigures`): left bubble = the profile's figure (`carteProfil`) + source + the
  official rate in small type (« Taux d'accès officiel <session> : »); right bubble = `cartePosLine` (the zone's reading, never outside
  terminale or without a profile); `CARTE_NOT_CHANCE` under both; `carteMore` no longer holds the position; `nbspPct` keeps « % »
  with its number; `carteZaxis` under the bubbles. Non-zone facts (statut, sel, L.AS, reco, tension, frais) = `.rc-tags`, one line of
  small text, « i » kept; zone badges, routes, autres, absBadge stay in `.rc-badges`. L'essentiel (`accesTile`, `accesDuo`): with a
  terminale profile and a figure, two bubbles: `profileRateTile(pr, offLine, short)` then `#sum-pos` filled by `fillPosHalf` from
  Plan B's target (`lec`, `taux_acces_ens`) with `cartePosition` (same figure as the card); otherwise as before. Mes vœux: the
  three tools fold under `.vx-outils` on a phone. Red team `redteam_bulles.py` (BB1-BB5), browser in AL8 (card <= 0.95 screen).
- **Fees someone else pays, the comparator across the break (owner, 2026-12-13, fixed).** `vie.pas_frais_annuels`: an amount the
  line says the Region / Conseil régional / OPCO / État pays (« pris en charge par », « couverts par »), an allowance received
  (« allocation … (1 200 €) ») and a one-off « frais de dossier » are no year's fee of the reader: never « frais à lire » on them, and
  a plain sum over FRAIS_SEUIL only thanks to its application fee is not flagged (16 formations lose a wrong badge, none gains one).
  The fee of students NOT eligible to the Region's funding (>= FRAIS_SEUIL) KEEPS « frais à lire » (owner, 2026-12-13), written « selon
  le financement » with `FRAIS_NE_HELP` (who pays: an employer or a training body may; funded students do not), `/api/frais`
  `non_eligibles`. The comparator names the row « Taux d'accès officiel »; a rate of
  the former calculation beside one of the new (a formation absent from the latest campaign) is marked « ancien calcul, <year> »
  (`cmpTauxMixte`, `cmpTauxCell`); the note under the table is PR #218's `cmpNote`. Red teams PD4 (cases, oracles, 7 mutants), CJ6.
- **Audit 8, eighth pass (owner, 2026-12-16: « Lancer J et V »; red team `redteam_audit8h.py` AH1-AH9).** The profile figure's source
  says « fiche Parcoursup <year> » / « rapport du jury <year> » (`prSrcShort`); the official rate standing for a profile is never
  « Pour votre profil »; the zone pill with a reliability = full name + chip. Owner's decisions: (1) `CARTE_NOT_CHANCE` stays in
  every card (`.cnc-nc`) and the stylesheet shows it ONCE per list (amends 2026-12-13 option A's « under both » for the list); (2)
  phone: `ZONE_MINI` (zone chip) on the access tile; (3) « Je me réoriente » in « Plus »; (4) the layer's finished answers are served
  under the warehouse's own stamp (`precomp.stored`, `meta.build` `corps_stamp`), built as before otherwise. Speed: stats.js loaded
  by `loadStatsJs` on #/stats only (never a shell tag); `/api/meta` preloaded; `fmt` / `fmt2` / `localIso` keep their Intl formatter
  (ONE line each: red teams copy them alone); the phone's filter counts are drawn when « Filtrer » opens (`carteUI.panelDue`);
  Mes vœux in one stage 2 query, Compléter's types memoised within ONE request (never across); `apiKept` keeps Mes vœux's three
  slow answers in the tab only; Plan B asked beside the fiche (`planbAsk`, one slot). An IFSI's working-adults box shows without a
  profile; a non-numeric `#/f/` is « Page introuvable » at once.
- **Audit 8, tenth pass (owner, 2026-12-18: « Lancer L et X avec tes recommandations »; red team `redteam_audit8j.py` AJ1-AJ8).**
  A published zero carries its campaigns (`zero_publie.campagnes` / `sans`, `zeroCampsTxt`) and replaces « moins de 10 »
  (`smallCohortTxt`); Plan B's `_view` keeps `zero_publie`. A bac techno / pro sécurité that held the previous campaign says so
  (`zoneStabTxt`, `prevOk`). Adults: the comparison share and the estimate are ONE fold on every row (`reo-cmp`); standalone
  apprenticeship offers are counted per académie (`app_seules`, never a row). The Céreq card says it does not compare with
  « Emploi stable » (`cqVsObs`). Open-day hours over several days go through `jpoHeures`. `carte.once` locks per cache.
- **Audit 8, eleventh pass (owner, 2026-12-18: « Lancer M et Y »; red team `redteam_audit8k.py` AK1-AK9).** The search indexes
  the cartographie's commune and the arrondissement (« paris 12e », only with its suffix or « arrondissement »: « Paris 1 » is a
  university). The one-page share carries `estimTag` and `posFragile`; the shared link is said to read the mention only. A
  published zero reaches the search card (`zeros`, `smallCohortCourt`); « toutes spécialités » for a bac pro; `placesPrioFiche`
  on a BUT / BTS page. Compléter's distance counts every placed vœu. Owner's decisions: a wide published bracket (`posWide`) is
  the figure with an average (`posMainTxt`, reverses pass 10's « range in Pourquoi only »); absent formations last without a
  keyword (`absLast`); a medium / weak reliability is drawn dashed and lighter. /api/communes and /api/jpo/agenda go through
  `_body` with the build's brotli (`precomp.bodies`).
- **Audit 8, twelfth pass (owner, 2026-12-18: « Lancer le lot N ainsi que tes recommandations sauf le 9, il faut que les zones soient
  affichées »; red team `redteam_audit8l.py` AL1-AL8).** Lot N part 1: a town word moves to the place only when the engine's best
  match lies in its circle (`kwTownMove(…, rows, km)`), a moved town (`F.autoTown`) is dropped at the next search whose words
  changed, an empty list names the place; a zero profile figure is « aucune proposition … rare » everywhere (`profileLead`,
  `profileRateTile`); job pages put Onisep's own routes before the family rules and say « tous candidats »; no VAE card on a
  nursing page; the one-page sheet prints the next official dates (`upDates`) and its QR caption follows the profile box; the
  profile column is « Pour votre profil ». Owner's rule changes: (1) L'essentiel's large figure is a published one: when the
  profile's figure is an estimate (`ESTIM_SOURCES`: semblables, voie) the official rate is large and the estimate folded
  (`estimLeadTile`; the zone still reads the estimate); (2) Robustesse 2035 left L'essentiel; (4) Plan B by distance first
  (server and `planBLocal`); (7) the search page shows paid private establishments by default with their badge (a filter
  stored with the former default moves, a student's own choice `statutChoisi` never); Plan B and « Compléter » keep them on
  request. Rule 9 (zones asked after the layer) REFUSED: the zones stay. Rules 3, 5, 6, 8 follow in their own pull request.
