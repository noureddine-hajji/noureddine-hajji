---
paths:
  - "suptracker/front/02-serveur.js"
  - "suptracker/front/03-listes.js"
  - "suptracker/front/17-profil-parcours.js"
  - "suptracker/suptracker/analytics.py"
  - "suptracker/scripts/redteam_lecture.py"
  - "suptracker/tests/test_lecture.py"
  - "suptracker/scripts/redteam_navigation.py"
  - "suptracker/tests/test_navigation.py"
  - "suptracker/scripts/redteam_partage.py"
  - "suptracker/tests/test_partage.py"
  - "suptracker/scripts/redteam_prive.py"
  - "suptracker/tests/test_prive.py"
  - "suptracker/scripts/redteam_retour.py"
  - "suptracker/tests/test_retour.py"
  - "suptracker/scripts/redteam_transfert.py"
  - "suptracker/tests/test_transfert.py"
---

# Profile, what stays in the browser, shared computer, transfer

- **Journey menus and "Mon profil" (sprint R1, owner 2026-11-11).** Phone bar: Explorer, Mon profil, Mes vœux, Calendrier + Plus
  (the six reading aids + Parents et professeurs); wide screen: the same four, "Comprendre ▾" (comparator, appel, sélectivité,
  spécialités, qualité, glossaire), Parents et professeurs and the profile chip (escaped, `vxProfile`, hidden on stats and a shared
  list). Explorer = Formations (the one search page, sprint H) | Métiers (`explorerViews`) + every formation page; Mon profil = `#/profil`, `#/parcours` (shown as
  "Où je me situe"), `#/reorientation`, `#/premiere`. `#/profil` is the ONE place the profile is edited (`profileForm`, `readForm`):
  situation first, only its fields, each with what it is used for; first save explicit, later changes saved at once; outside
  terminale the stored fields are kept and no bac field is invented; erase asks first. Profile prompts link `#/profil`. A new page
  needs a TAB_OF entry and a closed analytics route. Scroll (audit, 2026-11-23): each history entry keeps its position in its
  state (`savedY`) and the texts at the top of the screen (`state.r`, `reperes`), a new entry opens at the top, back/forward puts the same text back at the same
  height after drawing and holds it until the student's first gesture (`retour`, nothing saved meanwhile: `redteam_retour.py`), `history.scrollRestoration = "manual"`.
  Red team `redteam_navigation.py` (U1-U9).
- **The average stays in the browser (sprint R6, owner 2026-11-12).** The page sends the BAND only (`mentionParams`, rattrapage ->
  sansmention) and reads the zone itself from each row's `lec` (counts + per-campaign series bounds of the band and the band below +
  `ferme`/`fragile`): twins `lire`/`relire`/`relireVue` of stage 2 with `moyenne`, `planBLocal` / `completerLocal` over `pool=true`
  answers (every candidate the average-independent rules keep, with `dist` and `tb`), `voeuxLocal` + `readList`, `carteZonesLocal`
  (`lecture=true`). No average = the answers as served (no pool). Since sprint H no page sends the average (the search page reads
  its zones in the browser like the map). The server's `moyenne` reading stays the ORACLE: any change to
  stage 2, Plan B, Mes vœux or Compléter must keep its twin equal. JS `erf` is a ~1e-15 series (never Abramowitz-Stegun again).
  Red team `redteam_lecture.py` (LE1-LE9).
- **Transfert vers un autre appareil et kit enseignant (owner, 2026-11-27, PR 17).** « Transférer sur mon autre appareil » (Mes vœux,
  Mon profil): `#/transfert/<…>` (`transferLink` / `transferRead`, after « # », never sent, nothing stored) carries the list's codes and
  the profile WITH the average (owner: the same person, an exception to the old « a shared list never carries the average », which rule 5 relaxed to « only when ticked »), never the
  académie, the lycée, the town, « boursier » or the drafts; every field validated, an unreadable part dropped and said, never a default.
  The other device replaces only after a second click (an empty device installs at once), keeps its own académie, lycée and boursier
  (`transferProfile`); « ajouter » merges the codes only; the hash is cleared after. QR codes: qrcode-generator 1.4.4 (MIT) vendored
  unchanged in static/vendor/qrcode (digest checked, credited on the legal page), loaded on demand, black on white, level M.
  Kit `#/kit` (tab Parents et professeurs): six timed steps, our words, no figure, never a chance, the students' sheet printed apart
  with the site's QR code. Red team `redteam_transfert.py` (TF1-TF9; TF3 = the Python qrcode package as oracle, pipeline only).
- **Personal lists out of addresses (sprint 1, PR 1.2, owner 2026-11-29).** A route that reads the student's list is in
  `api.PRIVE_ROUTES` = app.js `API_PRIVE`: the page asks it with `POST {"params": "<query string>"}` through `apiFetch` (inside
  `api()`), the `_prive` middleware reads it as the GET (415 non-JSON, 422 bad body; POST elsewhere stays 405); never a link or a
  hand-made fetch carrying the codes (the list's .ics is a button). A new no-store route taking `ids` goes in both lists. The coarse
  shared-cached routes (stage 2, map zones, Plan B) keep their GET and carry no list. The privacy page says both, and the
  pseudonym's real inputs (IP + browser + day, secret key, not stored) and legal basis. Red team `redteam_prive.py` (PV1-PV7).
- **Shared computer and success indicator (sprint 1, PR 1.2b, owner 2026-11-29).** Every read and write of the student's data
  goes through `lsStore()` (localStorage, or sessionStorage when the flag `ordiPartage` is set in localStorage); every stored key
  is in `SITE_KEYS` (a new key goes there too: PT1). « Mon profil » has the box (`partageCard`, `partageSet`, `partagePurge` at load).
  The indicator = ONE beacon `{t: "liste", sure}` from Mes vœux in terminale, closed (any other field refused), one answer per
  visitor-day, the dashboard shows nothing under K_ANON. Contact messages: 183 days (`contact.retention_months()` = 6). The privacy
  page says all three. Red team `redteam_partage.py` (PT1-PT7). A tab opened during a class session (`#/classe`) stays in it until it
  is closed, whatever another tab does (`partageOn` = the computer's flag or the tab's own mark; owner, 2026-12-27).
  A phone is asked whose it is first (`telephone`, `viewClasse`), then « Est-ce bien à vous ? » over data the mode had set aside (`retourDemande`); a list is never erased without a question that says what goes (`partageQuoi`);
  « Mes vœux » and the home page say that earlier data are still there (`avantLigne`); one block « Fin de séance » (`finSeanceCard`, PT10; 2026-12-31). « C'est mon appareil : quitter ce mode » on a phone only, « mon ordinateur » elsewhere (owner, 2026-12-31). The header and the phone bar of every page, and the home page, print neither the average nor the mention (`sansNote`); paper says them only once
  the box is ticked (`discret`: « sans mention » for « bac au rattrapage »), and says when the zones are read with a result it does not show, in the same words for every « sans mention » sheet (`luAvec`). In the mode, data set aside come back only after a question (`retourDemande`, `quitterDemande`), a transfer address is cleaned at once, its
  content kept in the tab's storage until installed or left (`transfertGarde`) and in the page's memory until the tab is closed, loaded again or erased (PT11, TF4; 2026-12-31). A storage is only named inside a `try`: a browser may refuse it.
- **Profile bar (point 4 of the UI brief).** `#profile-bar` sits in the shell, above `<main>`, on every page except the stats.
  It shows the stored profile (escaped) and the Mes vœux zone COUNTS, read with the same query as the page (`vxQuery`).
  The alert comes only from the server's `aucune_securite` message. There is no request when the list is empty, and a prompt
  when there is no profile. Red team K7.
