---
paths:
  - "suptracker/front/01-textes.js"
  - "suptracker/front/21-chiffres.js"
  - "suptracker/front/26-pages.js"
  - "suptracker/suptracker/seo.py"
  - "suptracker/suptracker/legal.py"
  - "suptracker/suptracker/observatoire.py"
  - "suptracker/suptracker/selectivite.py"
  - "suptracker/suptracker/chiffres.py"
  - "suptracker/suptracker/academies.py"
  - "suptracker/suptracker/diplomes.py"
  - "suptracker/suptracker/contact.py"
  - "suptracker/suptracker/sources.py"
  - "suptracker/scripts/redteam_academies.py"
  - "suptracker/tests/test_academies.py"
  - "suptracker/scripts/redteam_appel.py"
  - "suptracker/tests/test_appel.py"
  - "suptracker/scripts/redteam_conformite.py"
  - "suptracker/tests/test_conformite.py"
  - "suptracker/scripts/redteam_diplomes.py"
  - "suptracker/tests/test_diplomes.py"
  - "suptracker/scripts/redteam_google11.py"
  - "suptracker/tests/test_google11.py"
  - "suptracker/scripts/redteam_pages_courtes.py"
  - "suptracker/tests/test_pages_courtes.py"
  - "suptracker/scripts/redteam_seo.py"
  - "suptracker/tests/test_seo.py"
  - "suptracker/scripts/redteam_titres.py"
  - "suptracker/tests/test_titres.py"
  - "suptracker/suptracker/tension.py"
---

# Public and explanatory pages, titles, legal

- **Indexable pages (sprint 17).** Page figures are the PUBLISHED ones (same as `/api/formation`), with the "pas des chances" caveat;
  every stored string escaped in HTML, attributes and JSON-LD (`json_ld` escapes `<`, `>`, `&`). Sitemap = latest campaign's
  formations + every job + the five sprint-Q1 pages + the sprint-Q4 help page; an older formation is `noindex`; a preview (`VERCEL_ENV=preview`) is never indexed; the canonical
  origin is `VERCEL_PROJECT_PRODUCTION_URL`, never the visitor's Host. robots.txt never blocks the data the pages render from
  (only search, vœux, stats); a failed load goes through `showError`, which keeps the server summary (Codex). A new public page needs a cache policy and a sitemap
  decision. Red team `redteam_seo.py` (G1-G11; its mutants are built IN MEMORY: never write source files from a test).
  Audit 11, PR 8: a title is unique in its town and says only a year whose rate the page shows; a formation off the newest map is `noindex`
  and a new one is indexed; `/lps` lists the LPS with Parcoursup's quoted rules and no rate (`redteam_google11.py`).
- **Comprendre l'appel and Vraie sélectivité (owner, 2026-11-09).** The app PREPARES the choice of vœux: the student has no rank
  yet, so no page asks for one. Depth of call = SUM of the calling groups' last-called ranks (groups split the candidates) /
  ranked (`nb_cla_pp`), capped: at or beyond the ranked count it reads "toute la liste", never > 100 % (2022-2024: ~10 % of rows
  exceed). Per type: medians (depth; the three published timing shares, zero-admit rows out). Matrix: x = official
  `taux_acces_ens`, y = `pct_b + pct_tb + pct_tbf` (disjoint shares of the néo-bachelier admits); < 10 néo-bachelier admits or
  no rate = not placed; quadrant lines = medians of the selection; names describe a position, never a cause ("élite",
  "auto-censure" banned) or a chance. A formation the matrix cannot place (a quarter of a campaign) is NAMED under the graph
  with its reason (`selectivite.raison`) and its published counts, never only counted. Red team `redteam_appel.py` (A1-A7).
- **Trust and compliance (sprint Q1, owner 2026-11-13).** Five pages from ONE source (`legal.py`): À propos, Contact, Mentions
  légales, Confidentialité, Accessibilité, served at `/<slug>` (indexable, sitemap, readable without JS) and to the app by
  `/api/page/<slug>` (`#/info/<slug>`); the footer links them on every page. Publisher = "M. N. HAJJI, à titre personnel", also
  publication director (owner's wording; never another name). Legal notice: host Vercel Inc. + postal address, LCEN sentence,
  every `sources.py` source "en_ligne" with its licence (generated). Privacy: every third party a page loads is named (only the
  OSM tile host today; a new external host needs its operator in the page and in red team QC2's OPERATOR table), retentions
  read from the code's constants. Accessibility: "non conforme" until an RGAA audit exists, never "partiellement/totalement
  conforme". The privacy page says every PERSONAL parameter a page sends (série, spécialités, mention band, voie, the
  académie with Plan B/stage 2/Mes vœux and the search's equal-relevance ties, the list's codes; the search sends its typed words and that académie only; never the lycée):
  red team QC2's PERSONAL table fails on a parameter sent and not said (Codex). Audit fix P0 (owner, 2026-12-20): the audience
  paragraph names each browser read of the beacon (screen width for the device, the referring site, the load timings, Do Not
  Track / GPC, the « Cette page vous a aidé ? » mark in sessionStorage), never « sans rien lire sur votre appareil »; a new read
  in the beacon needs its words in the page (red team PV8 BEACON_READS / UNSAID_READS). Section 5 « Coordonnées publiées par les
  formations »: sources, kept as printed, a person's included, legal basis, also in the public data files, removal through the
  contact form then `coordonnees.RETIRES`. RETIRES holds keyed digests only (`coordonnees.empreinte`), never a contact.
  Owner's choices: NO per-contact « Demander le retrait » link, NO « Ne pas compter mes visites » box (2026-12-20, again 2026-12-26: what
  matters is that the count is anonymous, said first on the page; DNT / GPC stay obeyed). Contact form (`contact.py`): closed subjects,
  10-1,000 characters, optional reply address, hidden field, 5 per visitor-day then 300 a day (the visitor's cap checked FIRST:
  a blocked visitor never consumes the global quota; one atomic Lua script in Redis), ONLY the form's fields + day stored (no IP,
  user agent or pseudonym), 12-month TTL per message, fails CLOSED (503 "non envoyé"; on Vercel without Redis the store is
  `Unavailable`, never /tmp), submitted off the event loop (`run_in_threadpool`), read/deleted on `#/stats` with the stats
  token (escaped). Tagline = `legal.TAGLINE`
  everywhere ("les vrais chiffres" is gone). Red team `redteam_conformite.py` (QC1-QC11).
- **Nos chiffres et ceux de Parcoursup (owner, 2026-11-16).** `chiffres.py`, a `legal.SLUGS` page (`/nos-chiffres`, `#/info/nos-chiffres`):
  what the fiche shows (global figures; « selon mon profil » = terminale only, by bac type, not comparable, as the fiche says), why no
  probability, what the site adds, why two figures may differ; the fiche prevails. Every red team listing the trust pages lists it.
- **Observatoire (owner, 2026-11-19).** `observatoire.py`, `#/observatoire` (Comprendre / Plus), `/api/observatoire` (no parameter,
  shared cache, app-only page, not in the sitemap). Per `carte.diplome_of` type: vœux par place = SUM(nb_voe_pp) / SUM(capa_fin)
  over rows with places > 0 (vœux, not people; `tension.PRUDENCE`), the MEDIAN official rate, formation counts; followed only with
  >= 20 formations in every campaign. Per académie (latest campaign, labels FOLDED: Besançon/Besancon): same ratio, none under 5
  formations or 100 places; Paris + Créteil + Versailles = one map bubble (server sums); overseas listed apart. Same-académie share =
  SUM(acc_aca_orig) / SUM(acc_neobac), néo-bacheliers only (said), none under 100 admits or 5 formations. Académies and types may be
  ranked, never formations; never a chance. Chart: <= 5 series, own dash + shade >= 3:1 (never --c5/--c6). Red team OB1-OB8.
  Who the admits are (`observatoire.profils`, owner 2026-11-19): girls among admits (`acc_tot_f/acc_tot`) beside girls among
  vœux (`voe_tot_f/voe_tot`, vœux not people); bac routes over `acc_neobac` (rows adding up, `--voie-*` + names, « rare »
  never « fermé »); mentions over `acc_neobac` (SIES's denominator), first and latest campaigns, 2022's 356 one-admit gaps
  KEPT, rows exceeding left out; never the required level or a chance. 10 types with the most formations shown, the rest
  folded; no figure under 100 admits or 5 formations; the girls' vœux/admits gap is computed, never typed. Red team OB9-OB11.
  Indexable (owner, 2026-11-20): `/observatoire` = `seo.observatoire_body` (every table, the /api/observatoire figures, same caveats,
  Dataset JSON-LD), sitemap, PAGE cache, `pathRoute`; the app keeps the `[data-seo]` summary while loading. Red team G12.
- **Short formation titles (owner, 2026-12-19).** « Un titre de formation clair, raccourci, vite compris, que l'on peut relier au
  titre original »: every place that NAMES a formation prints `titreHtml(official)` (the short title, the official one as its hover
  title) or `titreCourt`; the formation page prints the short title and, when it differs, « Voir l'intitulé officiel » under it (folded, one tap, 44 px); the
  formation's history table, the indexable pages (seo.py) and every rule, search or key read the OFFICIAL title (display only).
  `titreCourt`: only the official title's words, in its order (the BTS category « Services / Production / Agricole / Maritime »
  dropped; a general part said again by a LATER fuller part dropped, a later part never, unless it repeats an earlier one word for
  word; a hyphenated word is one word), plus a closed list (`TITRE_SIGLES`: LLCER, LEA, STAPS, MIASHS; `TITRE_PREFIXES`: « École de
  commerce, Bac + n », « École d'ingénieurs, Bac + n », « École d'art, Bac + n »); never a word cut. Two official titles of one
  establishment and campaign never share a short title (0 on the warehouse). A new acronym or prefix only with the owner. Red team
  `redteam_titres.py` (TI1-TI6).
- **Comprendre les chiffres and shorter Mes vœux (PR T7, 2026-12-03; decisions 3 and 4 of 2026-12-02).** The five analyst pages
  (appel, sélectivité, observatoire, spécialités, qualité) are listed by ONE hub `#/chiffres` (`viewChiffres`, `CHIFFRES_PAGES`: title
  + one sentence each, campaigns from `yearsSpan()`, « aucune ne donne de chances d'admission », link to « Nos chiffres »); « Comprendre »
  and « Plus » = Comparateur, Comprendre les chiffres, Glossaire (+ Parents et professeurs, Se faire aider in Plus); each page keeps its
  route, its analytics name, its indexable page and its content, and is marked under the hub's tab (TAB_OF = « chiffres »). Mes vœux
  folds the robustesse « côte à côte », share and transfer cards (`<details class="card vx-fold">`, closed, 44 px summary, content
  unchanged); the list, its reading, « Compléter ma liste » and « Avant de confirmer » stay open (phone, real data: 13.6 -> 10.5
  screens). A browser check opening a folded card opens it first. Red team `redteam_pages_courtes.py` (PG1-PG6; PG6 nightly).
- **Pages par académie (sprint 10).** `academies.py`: `/academie/<slug>` and `/academies`, the newest map's formations by type then diploma, new ones
  apart; html shared with `#/academie/…`. Names, places, statuses and counts of formations only: never a rate, a vœux figure, an open day or an
  order by size. The number is « hors apprentissage », the one its search link opens on. No page for « Étranger » or Nouvelle-Calédonie; Polynésie is
  never « académie » and shows no amount (its fiches print francs CFP). Red team `redteam_academies.py` (AC1-AC13; AC11 nightly).
- **Page par diplôme (owner, 2026-12-05).** `diplomes.py`: one indexable page per (type, mention group) of the search page's mention
  filter (`/diplome/<type-slug>/<group-slug>`, `/diplomes`; slugs accent-free, unique, « -2 » on a collision), built from the map
  layer (latest campaign, SIES rows only; a double licence on its two disciplines' pages). Rows = published rate, places, admits, by
  académie / town / establishment, never by a figure; the median of the official rates is labelled « calcul SupCompass »; `privé
  payant` badge = app.js; a page of one formation is noindex and out of the sitemap. ONE rendering (`diplomes.body`): the server page
  and `#/diplome/…` (`/api/diplome/…` html, as `/api/page`). The map link = the shared-search address with the type and group;
  the formation page links its page(s) (`/api/formation` `diplomes`, `diplomeLinks`). Red team `redteam_diplomes.py` (DP1-DP11; DP9 nightly).
  Search line (owner, 2026-12-05: NO « Diplômes » tab, it would be confused with « Formations »): `#carte-dip` names the page when the
  kept rows with figures share ONE type + group key (`diplomeOfRows`, offers aside, page n >= 2), else when typed words cover a page's
  type + group with every group word typed (`diplomeOfWords`, fewest untyped words, tie = none; « montre aussi d'autres diplômes »);
  the gap is said (paid hidden when that is the whole gap, else « vos critères »); footer link `#/diplomes`. Names put back a
  capital's accent only when the accented word is more frequent in the campaign's labels (`diplomes.accents`), display only. DP10, DP11.
