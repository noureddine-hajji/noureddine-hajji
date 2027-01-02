---
paths:
  - "suptracker/front/07-recherche-filtres.js"
  - "suptracker/front/09-carte-lecture.js"
  - "suptracker/front/10-carte-page.js"
  - "suptracker/suptracker/search.py"
  - "suptracker/suptracker/filtres.py"
  - "suptracker/suptracker/precomp.py"
  - "suptracker/suptracker/carte.py"
  - "suptracker/scripts/redteam_carterecherche.py"
  - "suptracker/tests/test_carterecherche.py"
  - "suptracker/scripts/redteam_coherence.py"
  - "suptracker/tests/test_coherence.py"
  - "suptracker/scripts/redteam_compris.py"
  - "suptracker/tests/test_compris.py"
  - "suptracker/scripts/redteam_filtres.py"
  - "suptracker/tests/test_filtres.py"
  - "suptracker/scripts/redteam_lotn2.py"
  - "suptracker/tests/test_lotn2.py"
  - "suptracker/scripts/redteam_masque.py"
  - "suptracker/tests/test_masque.py"
  - "suptracker/scripts/redteam_recherche.py"
  - "suptracker/tests/test_recherche.py"
  - "suptracker/scripts/redteam_tour6.py"
  - "suptracker/tests/test_tour6.py"
  - "suptracker/scripts/redteam_tour8.py"
  - "suptracker/tests/test_tour8.py"
  - "suptracker/scripts/redteam_vente.py"
  - "suptracker/tests/test_vente.py"
  - "suptracker/scripts/redteam_vers_carte.py"
  - "suptracker/tests/test_vers_carte.py"
  - "suptracker/scripts/redteam_vitesse.py"
  - "suptracker/tests/test_vitesse.py"
  - "suptracker/suptracker/harmonize.py"
---

# Search page, map, filters, search words

- **Search.**
  - The index is stored at build in `mart.search_index` (compressed JSON, never pickle; `INDEX_VERSION` = digest of `search.py`, a
    stale version is rebuilt on the spot). The first search of a serverless instance must never build it (4 s on the live site):
    after ANY change to `search.py`, run the data workflow on the branch (a test fails on a committed warehouse with another version).
  - Gold set and holdouts must stay at 100 %.
  - The tie-break is an attribute-neutral hash.
  - `clean_complement` handles establishment names containing " - ".
- **Advanced filters (sprint R3, owner 2026-11-12).** One definition (`filtres.py`, served as META.filtres): capacité (< 20, 20-49,
  50-99, ≥ 100 places, `capa_fin` of the row's campaign), phase complémentaire (`acc_pc` > 0 of the row's campaign: past ADMITS, never
  places this year, said), statut (`carte.statut_of`), taux d'accès officiel (4 bands; no rate = no band), zone (read in the browser for the stored profile). Lower limit in, upper out, twin `filtreBand`. Owner, 2026-11-16: the
  server-side filtering (`/api/search?avance=true`, a profile read with the search) is REMOVED: `/api/search` takes no R3 or profile
  parameter (sent anyway: nothing changes, nothing recorded), `filtres.py` keeps `vocab`/`band` only; every group is counted in the
  browser with the others applied, never a sort by a figure. Red team `redteam_filtres.py` (FI1-FI9; FI2-FI4 check the removal).
- **Searching from the map (sprint R9, owner 2026-11-12).** Wide screen: filters + map left, list middle, chosen formation right;
  several diplomas and mention groups at once (`carteSelection`, stored selection never trusted, one cacheable answer per diploma);
  choosing in the list never moves the map. Mentions grouped by FIXED rules only (`carte.groupe_of`: double licence = unordered pair,
  `DL_DISCIPLINE` with Économie = Économie et gestion, Gestion apart (owner); `FAMILY_RULES` for CUPGE/CPES; licence near-duplicates);
  French order (`sort_key`). Formations with no SIES type are read by stage 2 under `J.SANS_TYPE`, ONLY with `only` codes (map, Mes
  vœux, Plan B and Compléter with the untyped formations of the same filière, search zones). Three figures per formation: official
  rate; the doublette figure from `voeux.figures` (shared with Mes vœux, `/api/carte/chiffres` <= 40 codes, coarse profile; bac
  techno/pro lines picked by the page, the series is never sent); the average's position among the admits as a RANGE from `lec`,
  "estimation", never an access rate or a chance (none is published by mention). Red team `redteam_carterecherche.py` (CR1-CR10).
- **Map page as on Parcoursup (sprint R10, owner 2026-11-13).** Filters left, list middle, map right (sticky); a formation chosen on
  the map is pinned atop the list. Nothing ticked in a group = everything (diplomas included: one cacheable answer each; the layer is
  built ONCE per warehouse, `carte._LAYER`); list first, zones after. Card: statut + selectivity badges, official rate, rate per bac
  route (`carte.bac_lines`: the cross-checked report's en_position / confirmes over the route's lines incl. "Autres", masked = "non
  publié" even when the report prints no line (a report exists apart from its detail rows: Codex); no report = `journey.series_access_sql` estimation, starred and named, fragile < 20), the most represented line among the
  admits (route with the most SIES admits, tie = none; that route's report line with the most `acceptes`, never "Autres"; tie =
  "ex æquo"), profile figures, Mes vœux / Comparer (basket, 6) / Fiche. Sorted stats first then name (punctuation off), never by a
  figure. Red team CR11-CR13 in `redteam_carterecherche.py`.
- **One search page (sprint H, owner 2026-11-15).** No search bar in the shell; the list search and the map are ONE page
  (`#/carte`, "Rechercher une formation"; `#/s/<mots>` opens it with its words, `carteUI.pendingQ`). Bar: keyword + place (town
  with a radius, département, région, académie: `carteLieux` / `carteLieu`, accents and case off, a code alone). The keyword goes to
  `GET /api/search/codes` (`api.keyword_codes`: the engine's codes, each ONCE at its first rank since the engine answers per
  campaign; no-store; one audience event, the cleaned words only) with, as `near`, the STORED profile's académie when the layer
  knows it (owner, 2026-11-16: the engine's own tie rule, equally relevant results only, never a filter; never the typed place, a
  filter or `reoAcademie`; never recorded); the place, the radius, every filter and the average stay in the
  browser (the layer carries `region`, `dep`, `dep_lib`). Filters = `<details class="dd">` dropdowns, one open at a time (Escape,
  outside click), a group marked only when it differs from its default, options counted with the other groups applied, one reset;
  folded under "Filtrer (n actifs)" on a phone, list before the map there. « Voir la carte » / « Revenir à la liste » there (owner, 2026-12-29, never a switch; `carteVers`, `carteTient`; `redteam_vers_carte.py`). NO filter field of the earlier pages may be lost
  (owner, 2026-11-16): type, mention, statut, académie (its own dropdown, `CARTE_ACADS`), apprentissage, internat,
  aménagements, sélectivité, capacité, phase complémentaire, taux, zone, keyword, place + radius (red team RS9). Order (figures first; with a keyword, the number of typed words the formation's names carry, `api.words_matched`, lot 1 PR 13; then distance, the engine's
  relevance, name; never a figure). The home has no switch and no search field (door + hero link). Shared link (owner,
  2026-11-16): `#/recherche/<parameters>` (`carteShareLink` / `carteShareRead`, after "#", never sent): words, TYPED place + radius,
  types, mentions, groups differing from their default; NEVER "Ma ville", the zones or a profile key; every value checked on opening
  (unknown = dropped), the reader's zone filter cleared. Red team `redteam_recherche.py` (RS1-RS10).
  Lot N part 2 (owner 2026-12-18, approved with the Parcoursup audit's recommendations): « Trier par » above the list
  (`CARTE_TRIS`: Pertinence = the order above, the default; Distance from the place typed, else the town the keyword names, else
  the profile's town, none = the default; Taux d'accès officiel, highest first; Nom). The student's choice, kept for the visit only
  (`carteUI.tri`, never stored); « figures first » stays the first key whatever the order; the sentence under the list says the
  order chosen (`carteOrdreTxt`), and the rate order says « Ce taux n'est pas vos chances d'admission ». The default order is never
  by a figure. A folded « Comment chercher » under the list, beside « Comment lire ces chiffres » (the map stays on the first screen, CR8). Red team `redteam_lotn2.py` (Q6; an old jury grid Q7).
- **Speed (sprint Q3, owner 2026-11-13).** The map reads ONE compact layer (`carte.couche`, `/api/carte/couche`): rows of values
  under key templates, DICT_KEYS strings sent once, built and gzipped ONCE per warehouse (round-trip checked at build; ETag, 304,
  Vary, public cache); `base` = what the list, the map and the filters read, `details` (`carte.DETAIL_KEYS` = app.js
  `CARTE_DETAIL_KEYS`: bacs, majo, offres_app, fiche) = what only the cards read, loaded after the list ("chargement…", cleared on
  failure). base + details = /api/carte/formations for every diploma (red team VT1, page twin `coucheDec`). The list, the map and
  the filters must never read a detail key. Zones: `journey.stage2(types=…)` reads several types in ONE query (same rows: each
  is read from its own lineage, VT2); `/api/carte/zones?diplome=*` = every diploma at once (the page when nothing is ticked).
  `journey.group_applies` and `_fold` are memoised (pure: never make them depend on mutable state). Budget on an emulated phone
  (Pixel 5, CPU x4, slow 4G): list < 9 s, zones < 15 s (VT6, `--browser`). Red team `redteam_vitesse.py` (VT1-VT8).
- **Speed on a phone (sprint Vitesse, owner 2026-11-16).** Search page counts: `carteFacets`, ONE pass (equal to `carteFilter`
  option by option; never a filter per option again); folded names cached (`carteText`); the sort by name = the per-layer rank
  of one `FR_COLL` (`carteNameRank`, equal names share a rank). Zones asked beside the layer; the cards' badges (`/api/reconnaissance`) are asked after it and never awaited before the first draw (2026-12-08, VT6 list 9.3-10.1 -> 7.7-8.4 s): the cards are redrawn when they come, the panel then too unless the zones' redraw is still due or the phone's « Filtrer » is folded (redrawn on opening); with a profile the details wait
  for the zones; the badges never delay the heading. Brotli bodies of the parameter-less heavy answers (layer base/details,
  `/api/reconnaissance`) are built ONCE at build (`precomp.py`, brotli in requirements-pipeline only, never at serve time),
  stored in rapport_textes.duckdb under the SHA-256 of the exact JSON, served only when that digest matches and the browser
  accepts br (own ETag, `-br`), else gzip. An answer built from SQL rows without ORDER BY is written with sorted keys
  (digest stable across processes). Mes vœux and the guide reuse the profile bar's request (`profileBar.req`). Red team
  `redteam_vitesse.py` VT9-VT11 (+ VT6 phone budgets: keyword < 2.5 s, filter < 1 s, zones < 11 s; « Où je me situe » < 5 s,
  jobs search results < 1 s, a job page's diplomas < 5 s: measured 2.4-2.7 s, 0.1-0.2 s, 2.2-3.1 s, no bottleneck found).
- **The map's zones on a phone (owner, 2026-12-18: « corrige la vitesse de la carte sur téléphone »).** The zones of every
  diploma never build the map's Python layer (`carte._zone_types`, the layer's SIES rows and types in one query; zone_key(*)
  answers without it), stage 2 reads them with `villes=False` (no town: the zones print none), and the page asks them BEFORE
  `/api/carte` when nothing will be ticked (same `loadZ` request). The bounds' sums of `journey._bounds_margins` /
  `_bounds_upto` are written out (same integers). Red team VT13 (equal answers, layer unbuilt, early request; 6 mutants).
  The filter's answer: an offer's keyword match is kept per keyword object (`kw.om`, keyed by the folded name, never by code), and
  `carteText` compares its fields (VT9).
- **Nothing hidden without saying so (audit PR 4, owner 2026-11-24).** The search page never hides a formation silently.
  - Paid private formations are shown with their badge (owner, 2026-12-18); when the student unticks them, the list says « N formations d'établissements privés payants masquées — les
    afficher » (`carteHiddenPaid`: the paid ones the other criteria keep), and the button ticks their box.
  - Apprenticeship offers listed apart match the engine's `terms` (`search.offer_terms`: the typed word, or an acronym's
    `TAG_RULES` label phrases, never fuzzy), so an acronym finds what its full title finds (`carteOfferMatch`).
  - A keyword naming apprenticeship is an option (« Option : apprentissage », flag `apprentissage`): the page keeps the formations
    offered in apprenticeship; never « Ignoré », never « statut scolaire ». « avec internat » likewise (flag `internat`, Codex): the
    page applies it to every row, offers included (`KW_INTERNAT` = search.OPTIONS' values).
  - Leaflet is loaded ONCE (`carteUI.leafletP`); the map bounds are kept as numbers; `draw` / `panel` never write into a page that
    is gone (the testers' « Cannot set properties of null », then « Bounds are not valid. » on the way back).
  - Filters kept from an earlier visit are named on entering, with a reset (never for a shared link; a change clears it); a search
    with no result names the active filters. Red team `redteam_masque.py` (MQ1-MQ8).
- **One count, one message, one name (audit PR 8, owner 2026-11-25).** A list's size has ONE wording (`vxCompteTxt`, `vxTitre`:
  formations, then the Parcoursup vœux they make) in the list's title, its reading (both situations) and « Avant de confirmer »; `/api/voeux`
  and `/api/reorientation/voeux` rows carry `voeu_multiple` and `n_voeux`. The search page never prints « Aucune formation ne correspond »
  when hidden paid formations match: it says so with « Les afficher ». The formation page prints `planb.complement_fiche` (the parts of
  `complement_of`, THE Plan B / Mes vœux rule, that its title and h1 do not print). « Mon profil » acts on a blur-fired change after the
  blur (form still on the page). Search page: the zones are written on the layer's rows (never a copy of 21,000 formations), details decoded
  in slices (`coucheDetailsParts` = `coucheDetails`∘`coucheDecode`), details and figures redraw the cards only (`drawCards`), unchanged lines
  kept (`setHtml`), place suggestions on first use; one full draw without a profile, two with one. Red team `redteam_coherence.py` (CO1-CO8).
- **The search says what it understood (lot 1, PR 13, owner 2026-11-26).** `/api/search/codes` carries `mots`: per code, the typed word
  groups (`search.offer_terms`) its own names carry (`api.words_matched`: filière, mention, labels, establishment; never the domain
  « Droit-économie-gestion », never a place); the page sorts figures first, then (keyword) more words first, then distance, rank, name;
  search.py untouched (no index rebuild). Chips (`kwChips`): recognised words with their kind (« Mot compris »…), the others « Mots cherchés » as
  typed; the order said around a town. Red team `redteam_compris.py` (SC1-SC6).
- **Audit 3 fixes (PR 22, 2026-11-28).** Search: recognised words whose formations are pairwise disjoint are ALTERNATIVES
  (`search._either`, chip « Au choix »), every other word still required; a dropped concept loses its « Mot compris » chip (SC7;
  gold set and holdouts 100 %). A search card prints `planb.complement_fiche` (layer detail `precision`, CO3). The open-days box
  also reads `/api/search/codes` (words only, PO5). Outside terminale: lycée aids folded + help page linked (AI4), « Selon le bac
  des candidats en terminale » (AD7). A commune name only one commune carries is saved (VP4). `acadDe` for « académie d'… »;
  `harmonize.CARTO_QUOTES` writes « '' » back as « ' » (TY6). No PR number in a public source title. « Compléter ma liste » prints `zoneAxisNote`
  (ZP7). Ministry group names are displayed through
  `typeName` (LA11); a job-page family heading is its name, never its code.
- **Sprint 1 quick fixes (PR 1.1, 2026-11-29).** Regions before 2016 are places (`search.ANCIENNES_REGIONS` = app.js twin, SC8); the DSE
  sentence's tense follows the last official date printed (`dseDemande`, AI9); the official composition share and « peu courant » follow
  the student's route (`partVoie`, `gateLabel`, W9); a formation whose served point is > 50 km from the ministry's town shows the cartographie's
  commune everywhere its distance is shown, only when the cartographie's own point is that point (<= 5 km; Codex) (`carte.ville_cours`, CO9).
- **Sales words in the search (PR T6, 2026-12-03).** A word of `search.CONCEPTS` (vente, vendre, vendeur/vendeuse, commerce,
  commercial/e/aux) keeps every formation its own text matches and ADDS its concept's formations (`t_vente` in TAG_RULES: MCO, NDRC,
  commerce international, commercialisation, technico-commercial, vendeur-conseil, vente à distance), weighed as a title match; chip
  « Mot compris : <word> → vente et commerce »; `offer_terms` gives the word + the concept's literals. Never a replacement, never
  fuzzy; banking, insurance, real estate are NOT in the concept. Former names « MUC », « NRC » (and their full titles) = t_mco /
  t_ndrc. A new concept word or label needs the owner and red team `redteam_vente.py` (VE1-VE7; VE1's own label list fails on a new label).
- **Audit 7 round 6 (2026-12-05).** « Explorer » = `#/carte` (both menus, `GUIDE_STEPS`, « Mon profil »; `pf-next` after the first save);
  the open days' line names the typed formation's matches first (`poHit` shared with `poKeep`, `poOrdered`); L'essentiel's estimate
  outside terminale opens `#reo-card`; « Et maintenant ? » never links its own page (`NEXT_SELF`, both situations); a search card's
  distance names its place (`carteLieuNom`, `f.distDe`); « Où je me situe » says a candidate counts in each filière (`S1_PLUSIEURS`);
  equal typed-word counts sort by the share of the title typed (`kwFit`, before the distance, words only); `vxNoms` adds the filière
  before a code; `zoneAxisNote` adds « pas sur le taux d'accès officiel » to a sécurité under `securite_access`; `carteJump` scrolls a
  wide screen whose count is below half; `carte.ville_cours_of` prints the campus's own commune when the point is > `LIEU_PROCHE_KM`
  (2) km from the ministry's town and nearer its own (CO9). Red team `redteam_tour6.py` (SX1-SX13).
- **Audit 7 round 8 (2026-12-12, score 87.5).** A pair or similar-formations estimate starting from fewer than `DBL_SEUIL` bac général
  candidates is never printed (`dblParts`, `profileRate`: the route says the counts); a job's lower robust / exposed scenario word starts
  with « seulement »; the apprenticeship offer's button leaves the card's fold when the search asks for apprenticeship (`carteAppTool`);
  « ambitieux » beside the admits' position gets `posAmb`; outside terminale the jury tab opens on `JURY_REO`; a bac techno / pro
  report line is « candidats « X » », never « ligne ». Red team `redteam_tour8.py` (TU1-TU9).
