---
paths:
  - "suptracker/front/05-graphiques.js"
  - "suptracker/front/06-accueil.js"
  - "suptracker/front/27-navigation.js"
  - "suptracker/suptracker/static/*.css"
  - "suptracker/scripts/redteam_a11y.py"
  - "suptracker/tests/test_a11y.py"
  - "suptracker/scripts/redteam_allege.py"
  - "suptracker/tests/test_allege.py"
  - "suptracker/scripts/redteam_design.py"
  - "suptracker/tests/test_design.py"
  - "suptracker/scripts/redteam_fiche_courte.py"
  - "suptracker/tests/test_fiche_courte.py"
  - "suptracker/scripts/redteam_focus_listes.py"
  - "suptracker/tests/test_focus_listes.py"
  - "suptracker/scripts/redteam_methode_courte.py"
  - "suptracker/tests/test_methode_courte.py"
  - "suptracker/scripts/redteam_mobile.py"
  - "suptracker/tests/test_mobile.py"
  - "suptracker/scripts/redteam_tableaux.py"
  - "suptracker/tests/test_tableaux.py"
  - "suptracker/scripts/redteam_trois_pas.py"
  - "suptracker/tests/test_trois_pas.py"
  - "suptracker/scripts/redteam_visuel.py"
  - "suptracker/tests/test_visuel.py"
---

# Design, home, phone, accessibility

- **Design (lot 2, Claude design guidelines; Neo Brutalism since 2026-11-22).** Owner, 2026-11-22: version 3 « Neo Brutalism », balanced
  (style B « appli bento » before it). Thick ink edges (`--edge`, `--bw`) and HARD offset shadows (`--sh`, `--sh-big`, never a blur) on cards
  and controls; tilted badges and capitals ONLY on the home and the search cards (`redteam_design.ROTATE_OK` / `UPPER_OK`); data pages,
  tables and figures straight. Space Grotesk everywhere (latin + latin-ext faces, OFL). ONE yellow call to action per page (`--cta`
  `#ffd93d`, ink text; only `CTA_OK` selectors; red team MB counts them). Tiles: peach (`--tile-peach`, the access cell), pale yellow,
  pale violet, ink text in both themes through the scoped `--paper-*` tokens. Links ink, 2 px underline; selected states (tab, view,
  filter, menu, phone bar) `--select` `#c4b5fd` + ink edge; `--accent` = focus ring (`#a3005c`, dark `#e033ff`), >= 60 apart from the
  zones, the bac routes and the ramp. Dark: near-black ground, cream edges and shadows, tiles slightly dimmed. Motion: the press
  (`:active` translate) only inside `prefers-reduced-motion: no-preference`, no transition. Phone: the profile bar folds to one line
  (`.pb-toggle`, counts by their marks, « ! » from the server's `aucune_securite`), secondary text 14 px, budgets formation <= 14 screens,
  search <= 13, tabs within 2.2 (owner). Only the look changed: no block, rule or text removed. Tokens only: 5 sizes `--fs-*`, 3 radii
  `--r-*` (chart marks 2-4 px aside); zone colours are `--zone-*` tokens, never the accent; fonts self-hosted in `static/fonts/` (never a
  font host); no emoji as a marker (drawn `ICONS`). Red team `redteam_design.py` (DE1-DE10): design score = 0.6 x measured (56 static +
  44 browser) + 0.4 x the independent screenshot review (`scripts/design_review.json`, 10 criteria, a reviewer who saw only screenshots)
  >= 90, the review alone >= 80 (owner); a visible change re-runs the review. Formation page = "L'essentiel" summary first (the only
  highlighted card; zone from the Plan B answer), then tabs named after student questions; job page = summary + diplomas folded in
  `<details class="dip">`. A new card goes in a tab, never above the summary. Red team X9-X13 (+ X7 page lengths).
  Sprint 9.1 (January 2027, replaces sprint 19's order; journal, 30 December 2026: approved by the owner): "Y entrer" opens on ONE card
  (`enBrefCard`: « Portes ouvertes, coût, dossier »), then the student's own places and Plan B; every other card is folded under its own title
  (`pli`), then "Plus de chiffres sur l'admission". Without a profile « Tous les taux d'accès » comes right after the first card, the published rate
  of each bac with source and year in its title (`tauxBacsLigne`: never an estimate; the ministry's zeros said « rare »). Outside terminale the student's estimate stays first.
  A new admission card goes in a fold. The first card has its OWN short sentences (`ANS.brefCout`, `ANS.brefDossier`): never one written for another
  tab (« ci-dessous », « plus loin » point at nothing there). An online event is said online, the next date on site leads (`jpoLine`).
  A 2026 rate read on a report not cross-checked yet says so wherever L'essentiel prints it, the profile's place included. Red team
  `redteam_fiche_courte.py` (FC1-FC7, `--real`). The first card links to the jury tab from the same render; two-row header. Red team X16-X17 « Selon votre bac » folds the national group detail by
  pair when the formation's own report gives the bac général figure (2026-11-23: the phone page went past X7's budget); the
  robustesse gauge keeps its five cells on one line (`.ech-cells`), its two words wrap only where room lacks, and in the phone
  summary tile (half width, the level word above) the cells stand alone (G11 caught a 439 px page; MB5 the tabs' position;
  X7 the search page's 13 screens, which a two-row gauge in every card exceeded).
- **Working pages (lot 3).** Mes vœux opens on `zoneTiles` (zone tokens, counts, never a chance); Mon parcours folds a stored
  profile under `profileLine` (escaped); long tables use `table.stack` + `tr.stack-head` and EVERY figure cell carries `data-label`
  (a stacked cell without a label is a bug); positioning shows 20 rows first (on a phone both lists of the page open at 5, `pasDeListe`, red team `redteam_trois_pas.py`); search pages are `searchPage()` (20 phone / 40 wide;
  the one search page's heavier cards `cartePage()`, 10 / 40);
  the comparator is `table.cmp` (sticky label column). Red team X14-X15.
- **Visual improvements (sprint R4, owner 2026-11-12).** A zone = its token + its shape + its name, through ONE helper (`zoneShape`,
  `zoneMark`, `zonePillHtml`, `zoneBadge`: rond sécurité, carré cible, triangle ambitieux, an empty ring otherwise, `--zone-autre`);
  never a zone drawn by hand, never the colour alone. Search results are the map list's `carteCard` (sprint H; `resultCard` is gone): zone token
  as the left edge only with a readable profile (never the accent), the OFFICIAL rate labelled, the bac lines (report, else an
  estimation starred and said, "peu de candidats" below 20). Colour means something only for zones, bac routes and the accent: other chart
  series use the neutral ramp `--c1..--c6` (ordered, far from every semantic colour) plus a dash (`seriesDash`, `lineLegend`); every
  chart has an accessible name; no emoji marker (drawn `ICONS`). Pill text >= 4.5:1 on every zone fill. Red team
  `redteam_visuel.py` (VI1-VI10).
- **Accessibility, WCAG 2.1 AA (sprint R8, owner 2026-11-12).** `<main id="view" tabindex="-1">` is NEVER a live region; one
  `#sr-status` (role status) says "Page : <h1>"; after every navigation (`route` -> `routeView` -> `a11yAfterRoute`, errors included)
  the tab title is "<h1> — SupCompass" and the focus moves to the h1 (not on the first load; a list changed at the keyboard keeps it, « Chargement… » beside it until its page comes: `listeVers`; the gestures that go through `auClavier` move the focus at the keyboard only; « Mes vœux » drawn again by a gesture keeps its place, `tientPlace`: `redteam_focus_listes.py`); a route the student left before it ended (`routeSeq`) never moves the focus,
  announces or shows its error (Codex). Every page has exactly one h1, headings
  in order. A skip link is the first Tab stop. `.scroll` tables become focusable named regions (`a11yScrollRegions`, unique names).
  Every table drawn gets its headers' `scope`, its rows' headers and a name by one rule (`a11yTables`, RGAA 5.4/5.6/5.7; `redteam_tableaux.py`): never by hand.
  Tooltips: the text is the button's description (`aria-description`), Escape hides it; a method's « i » (`tip(key)`) says 40 words at most (`glossary.BULLES`), the method
  whole behind its panel's link, `#/glossaire/methode-<key>` (`redteam_methode_courte.py`); `key:bp` is the sentence of one bac when one cannot be true of all; back
  finds the same tab (`history.state.onglet`) and the same « i » (`state.i`, with the focus), until the student's first gesture. Form fields use `--line-input` (>= 3:1); text and links >= 4.5:1, faded text too (an `opacity:` rule over text keeps
  `--muted` >= 4.5:1, light and dark; A3 `faded_ok`, 18 Dec 2026: past calendar steps at .7 read 4.03);
  no empty `<th>` (sr-only label); a field error sets `aria-invalid`; a link's accessible name CONTAINS its visible text (WCAG 2.5.3:
  never an `aria-label` replacing it, the explanation as `sr-only` text; axe-core runs nightly). Nothing may overflow 320 px. `seo.page` fills the shell's
  `<main id="view" ...>` whatever its attributes (it raises rather than serve a page without content). Red team `redteam_a11y.py` (A1-A6;
  A4 runs axe-core when installed).
- **Home and formation page on a phone (sprint Q5, owner 2026-11-13).** The home has ONE main action, `homeCta()` in the hero
  right after the title and its sentence: "Créer mon profil" (#/profil) without a profile, "Voir où je me situe" (#/parcours) with
  one; it is the only filled (accent) control in `<main>`: other calls are outlined buttons or links (the Liste/Carte/Métiers switch
  is an outlined pill). Without a profile, the profile bar is hidden on the home only (the router passes "accueil"). On the
  formation page the main action is "Ajouter à mes vœux" (`voeuButton(cod, true)`, only when it can be added), "Comparer" is
  secondary; the tab bar is sticky (`top: 0`, opaque) and an opened tab shows its panel under it; the tabs start within two
  phone screens. The map is its own stacking context (`.leaflet-container { isolation: isolate }`): it never covers the phone's tab bar. Red team `redteam_mobile.py` (MB1-MB8; MB6 = Chromium's accessibility tree, the README gives the manual
  NVDA/VoiceOver protocol).
- **Cold server and phone (2026-11-19).** A page writes its h1 and names the tab BEFORE its first request (search page, formation
  page « Fiche formation » while loading; never over a `[data-seo]` summary): red team A2. The phone spacing of the formation
  page lives in ONE block at the end of style.css (tabs within two screens, MB5; page <= 13 screens, X7). Browser checks wait
  for what loads after the list (the cards' rates per bac, VI8), never a fixed delay.
- **Phone-light version (owner, 2026-12-04).** On a phone (`narrow()` + `@media (max-width: 720px)` blocks only; wide unchanged)
  blocks FOLD, never go: header tagline hidden; search card (option B) = official rate, « Vos deux spécialités », « Admis avec votre
  mention ou moins / sous votre moyenne » as lines, then ONE `carteMore(f, reo)` fold (per-bac rates, jury, offers,
  each named in its summary); formation page: tabs 3 x 2, the access tile's sentence (`sum-why`), the admits' bar (`adm-fold`, share
  + label in the summary), the report's lines (own line in sight), the call's campaigns, the plans B (all folded since
  sprint 9.1 of January 2027, two in view before; an « ambitieux » or « hors-profil » keeps the first one in view; never inline Plan B); Mes vœux: short tiles (« dont N solide » kept), places in the name block, `vxMessages` folds 2+ remarks while alerts
  (« warn », « aucune sécurité ») stay open and first, notes folded with the « pas des chances » line in sight; open days: filters
  folded (`po-fold`), a day per heading, first formation named, source (« à vérifier ») in sight. Every
  added summary >= 44 px. Red team `redteam_allege.py` (AL1-AL8; AL8 browser).
