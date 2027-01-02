---
paths:
  - "suptracker/front/12-portes-ouvertes.js"
  - "suptracker/suptracker/jpo.py"
  - "suptracker/scripts/redteam_portes.py"
  - "suptracker/tests/test_portes.py"
  - "suptracker/scripts/redteam_portes_ui.py"
  - "suptracker/tests/test_portes_ui.py"
---

# Open days pages

- **Portes ouvertes de ma liste et près de chez moi (owner, 2026-11-27, PR 16).** Every line comes from the formation page's rules
  (`jpo.for_formation` / `for_concours`): Mes vœux reads `/api/jpo/liste?ids=` (`jpo.for_list`, codes only, no-store, no event; the
  concours once) and `/api/jpo/liste.ics` (coming dates, one all-day event per establishment, day and kind, source + « À vérifier »);
  `#/portes-ouvertes` (tab Calendrier, linked from the calendar) reads `/api/jpo/agenda` (no parameter, shared cache), built at build
  (`jpo.build_agenda`, beside the warehouse, `today` = the build day: the page flags passed dates itself), coverage MEASURED and
  printed; the town of « Mon profil » never sent (distance in the browser), an online session never filtered by distance, sorted by
  date then distance, never by a figure; five dates first in Mes vœux. An event keeps every campus of the formations it concerns (`lieux`,
  ~1 km): the distance is to the NEAREST; a date's remark (registration) is printed everywhere, the .ics included; the concours sessions
  follow the page's filters (Codex). Red team `redteam_portes.py` (PO1-PO8).
- **Portes ouvertes près de chez moi, la page refaite (owner, 2026-12-18).** `#/portes-ouvertes` groups the dates by day on EVERY
  screen (`h3.po-day`, a pale yellow tile read with the paper tokens), one card per establishment, day and kind (kind + hours, the
  establishment, place or « en ligne », « À savoir : » remark, formations by `poNames`, source in sight); `poGroups`: ranges over
  `PO_LONG_DAYS` (14) days and passed dates are FOLDED groups after the coming days, never first; filters are chips (`aria-pressed`,
  `--select`), never a `<select>`, the phone's « Filtrer » prints the active values, one reset (`PO_DEFAULT`); ONE persistent status
  `#po-count`; an empty result offers what to widen (`poWiden`, no distance for online only); 20 dates a page on a phone. Listeners
  on the page's own blocks. A day heading counts the WHOLE group (`poDayGroups`), eight cards a day then folded; focus moves to the
  first new card after « Voir les suivantes »; no tap zone may lie over a formation link (a `::before` did). « En ligne » alone
  disables the distance (said); the status counts one kind when one is chosen and is drawn WITH the list (typing debounced before
  `draw`, `PO_TYPE_MS`); « Vérifiez … avant de vous déplacer » above the list, « À vérifier » explained (`PO_VERIF`, title + spoken).
  Owner, 2026-12-18 (« oui avec les trois »): a date's source in a few words (`poSrc`, the whole `jpoSrc` sentence as its title);
  on a phone the lead and the whole warning FOLD under « Comment lire cette liste » (folded, never dropped) and 20 dates a page
  even inside a day (wide: whole days, `poDayGroups(…, !phone)`). The day heading is sticky; a remark over `PO_REM_MAX` shows its
  start and folds the rest (`poRem`, never dropped); no warning above an empty list; concours with dates first. Reverses the 2026-12-04
  « wide unchanged » for this page only. Owner, 2026-12-18 (« ajouter les deux »): the place is chosen ON the page (« Ville ou
  département », `poLieuParse`: a commune of `/api/communes` or a département, never a guess between homonyms), kept in the visit
  only (`poUI.lieu`), never stored or sent, « Mon profil » unchanged; a place's département comes from `jpo.with_departements`
  at serve time (same name, nearest, <= `DEP_KM`; none otherwise); « Ajouter à mon agenda » writes the .ics IN THE BROWSER
  (`poIcs` = oracle `jpo.ics_agenda`), per coming date (never a range of weeks) and for the list up to `PO_ICS_MAX`. Review 10
  (2026-12-19): the source's whole sentence opens with a tap (`button.po-srcb`, aria-expanded, a title kept for a mouse; the sentence
  without its own link's words); homonyms are buttons and the suggestions under the box are emptied; « · n dates » never split.
  Review 12: a source button only when its sentence says more than its few words (plain « Source : Onisep » otherwise); a remark
  that gives a time (`PO_HEURE_RE`) never sits beside « horaires non indiqués »; cards and links scroll clear of the sticky day heading.
  Red team `redteam_portes_ui.py` (PU1-PU9).
