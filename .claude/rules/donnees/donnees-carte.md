---
paths:
  - "suptracker/suptracker/carte.py"
  - "suptracker/suptracker/domaines.py"
  - "suptracker/scripts/redteam_but.py"
  - "suptracker/tests/test_but.py"
  - "suptracker/scripts/redteam_carte.py"
  - "suptracker/tests/test_carte.py"
  - "suptracker/scripts/redteam_filtres_mentions.py"
  - "suptracker/tests/test_filtres_mentions.py"
  - "suptracker/scripts/redteam_semblables.py"
  - "suptracker/tests/test_semblables.py"
  - "suptracker/scripts/redteam_types_liste.py"
  - "suptracker/tests/test_types_liste.py"
  - "suptracker/suptracker/journey.py"
  - "suptracker/suptracker/semblables.py"
---

# Map data and similar formations

- **Carte (map of formations).**
  - The zones are the `journey.stage2` rows (`/api/journey/stage2`), never recomputed. With no profile, there are no zones.
  - Two levels: type of diploma, then mention (`carte.diplome_of`, fixed rules on the published labels; every formation in
    exactly one type). Filters follow the Parcoursup map (statut, internat, aménagements, sélectivité, zones), each option
    with its count among what the other groups keep. Paid private institutions: the "Privés (payants)" box is unticked by
    default (Plan B's rule). Zones: `/api/carte/zones` = journey.stage2 per own type, `only=`.
  - Apprenticeship (owner's request, 2026-11-08): the offers of the LATEST cartographie session absent from the latest SIES
    campaign (`carte.apprentissage`, own codes) are LISTED only: no zone, no rate, no paid flag, never the main "Mes vœux" list (since PR 18: its own list, below), a link to their
    Parcoursup page (only `https://dossierappel.parcoursup.fr/`). Type and mention = the vote of the SIES formations carrying the
    same cartographie labels (`label_votes`); académie by UAI, else département. A private CFA outside State contract is
    `prive_app` (free for the apprentice, Code du travail L6211-1), ticked by default; never the paid `prive`. Filter
    "Apprentissage" (hors / en). Unknown selectivity is neither sélective nor non sélective. Red team C9.
  - Merge (owner, 2026-11-09): an apprenticeship offer of the SAME establishment (UAI, SIES or cartographie) for the SAME
    cartographie type and mention as an initial formation of the latest SIES campaign is attached to it (`rattachee`), never listed
    apart: the formation carries both labels ("formation initiale" + "apprentissage"; filter "hors" = `initiale`, "en" =
    `apprentissage`) and lists the CFA with its Parcoursup page (map card and formation page, "Bon à savoir"). Another
    establishment of the same town is NOT merged. Red team C10.
  - BUT by specialty (owner, 2026-11-21): a BUT's cartographie mention is « BUT - <parcours>,…,BUT - <specialty> »; `carte.but_specialite`
    takes the ONE item SIES publishes as a BUT specialty as the mention, the others as `parcours` (shown quoted on the CFA lines and on
    an offer listed apart); a BUT apprenticeship offer is attached to the initial BUT formation of the SAME specialty at the SAME UAI
    (the specialty is the mention of the merge rule), never across IUTs, even when it opens only some of its parcours (owner, 2026-11-21). `groupe_of("BUT", …)` groups SIES's « X Parcours Y » mentions
    under X. Red team `redteam_but.py` (BU1-BU7); C9 / C10 re-derive the rule.
  - Types in a list (owner, 2026-11-21): the cartographie files an initial formation under several types (« …,BTS - BTSA - BTSM ») and
    its offers under one; an offer whose labels no SIES formation carries whole takes `carte.part_votes` (the SIES formations whose
    type list CONTAINS its type, same mention label, ALL reading the same; split = raw label), and is attached at the SAME UAI to an
    initial formation of which its type is one part, same mention label and same reading (607 BTS offers read, 153 more attached).
    Since 2026-11-26 the export joins the lists with « | »: `harmonize.CARTO_LISTS` writes it back as « , » for every session
    (format only, the labels as before; red team TY6). Red team `redteam_types_liste.py` (TY1-TY6); C9 / C10 `rt_reading`.
  - Lighter mention filter (owner, 2026-11-21): only the GROUP changes, each formation keeps its label. `carte.groupes_of` (fixed
    rules): professional titles « FP - … » by the NSF domain of their RNCP fiches of the SAME title (`domaines.py`, `core.fp_domaine`
    built at build: active fiches first, one NSF 3-digit group, several in one sub-domain = its plurivalent X0 code, else « Autres
    titres : plusieurs domaines / domaine non publié »); BTS / certificate options under the diploma; BPJEPS / DEJEPS under their
    spécialité; a closed list of acronym prefixes and « - en apprentissage » out of the group name; a double licence under EACH of
    its two disciplines (`groupe2` in the layer, `carteGroupes` in the page, counted in both). Red team `redteam_filtres_mentions.py` (FM1-FM7).
  - The town and radius filter runs in the browser: no API call carries a position.
  - Each zone has its colour token AND its shape (rond, carré, triangle); every marker names its zone.
  - The base map is OpenStreetMap (owner's choice, 2026-11-08; the site's own drawn map was removed). Leaflet is self-hosted
    in `static/vendor/leaflet/` and loaded by the map page only (never the page shell, never a CDN); one tile URL
    (`CARTE_TILES`), the attribution, and a note that OpenStreetMap's servers see the IP address. The list works without the map.
  - The list is never sorted by chances. Red team `redteam_carte.py` (C1-C10).
- **Formations semblables (owner, 2026-11-10).**
  - Used ONLY where the formation's own report lacks the part: no own bac général table (doublettes), no readable own texts
    (jury). Similar = same `fili` + `fil_lib_voe_acc`, same session. Verified reports only (`recoupe`); a concours report counts
    once (digest) WITHIN EACH group it covers, read from that group's own formation (Codex). FCIL and "Licence professionnelle" group unrelated formations, so they get none.
  - Doublette k: pooled over the reports that DETAIL k, with "all bac général" taken from the same reports; a formation's own
    "Autres doublettes" is never pooled. Thresholds: 3 reports and 20 candidates.
    The figure for the formation is an ESTIMATION: its bac général proposal rate x (k / all), capped at 100
    (`semblables.estimate`, page twin `estimateSemblable`). It comes before the bac général route figure; a published figure is
    never beside it. The formation page, the evolution chart and Mes vœux show the same figure.
  - Jury: COUNTS of reports per field and importance (the field's highest importance in each report), per specialty and per
    option cited; never a mean or a score. The card says "pas le rapport de cette formation", the fiche Parcoursup fait foi, and
    it links the formations' own pages. Precomputed at build (`mart.semblable_dbl`, `mart.semblable_jury`).
    Red team `redteam_semblables.py` (K1-K9).
