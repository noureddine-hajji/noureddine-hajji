---
paths:
  - "suptracker/suptracker/vie.py"
  - "suptracker/suptracker/aides.py"
  - "suptracker/suptracker/transports.py"
  - "suptracker/suptracker/grilles.py"
  - "suptracker/suptracker/handicap.py"
  - "suptracker/suptracker/immersion.py"
  - "suptracker/scripts/redteam_aides.py"
  - "suptracker/tests/test_aides.py"
  - "suptracker/scripts/redteam_grilles.py"
  - "suptracker/tests/test_grilles.py"
  - "suptracker/scripts/redteam_handicap.py"
  - "suptracker/tests/test_handicap.py"
  - "suptracker/scripts/redteam_transports.py"
  - "suptracker/tests/test_transports.py"
  - "suptracker/scripts/redteam_vie.py"
  - "suptracker/tests/test_vie.py"
  - "suptracker/scripts/redteam_voiepro.py"
  - "suptracker/tests/test_voiepro.py"
  - "suptracker/suptracker/reconnaissance.py"
  - "suptracker/scripts/fiche_parse.py"
  - "suptracker/scripts/transports_fetch.py"
---

# Grids, costs, aid, housing, travel, handicap read for a formation

- **Evaluation grids of the Parcoursup fiches (owner, 2026-11-13).** Read on the LIVE fiche (`scripts/fiche_parse.py`, harvest
  `scripts/fiches_grilles.py` into data/fiches/, workflow mode "grilles", daily "quotidien" = live + grilles): global view (field
  weights, sum 100, "Au total" 100), detailed view (criterion, elements, importance 1-4 whose label and "n sur 4" agree, captions
  repeating the weight), attendus nationaux / complémentaires, conseils. Any inconsistency rejects the WHOLE fiche (reason kept);
  the build (`grilles.py`) checks again and drops a formation whole, never half shown. Published values verbatim, escaped, never
  merged, averaged or scored, never a chance; the card names the fiche's own campaign, "la fiche fait foi", "lu le …" + link.
  A one-field grid (Geipi Polytech) has no "Au total" row; an apprenticeship fiche prints "n'examine pas les candidatures"
  (kept verbatim, `info`); an error page is not a fiche (failed read, stored grid kept); `fiche_parse.VERSION` re-reads first the
  fiches an older reader could not use. E-mail addresses and phone numbers are kept as printed (owner 2026-12-18, reader version 8 also
  keeps the referent's and ambassador's contacts); only a `coordonnees.RETIRES` one is masked, at reading and at build (`GR.read_texts`).
  Texts an older reader masked are read again first (`masked_fiches`). Texts once by digest (`textes.csv.gz`
  members appended; `grille_texte` and the grids' JSON `grille_data` in rapport_textes.duckdb, never in the warehouse: 95 MB budget). The fingerprint takes the content files and the (code, status) of etat.csv, never its dates (Codex); data/fiches
  stays out of the Vercel bundle. Jury tab: the grid first, then the own report (or the similar formations'). Red team
  `redteam_grilles.py` (GR1-GR9; GR1 = an independent BeautifulSoup reading of the saved pages).
  Owner, 2026-11-18: with both the fiche and the jury's OWN report, the jury tab is ONE card (`juryMerged`): the fiche first and
  prevailing (its grid replaces the report's criteria, said; its advice the report's); the report adds only what the fiche does
  not publish (specialties, options, eliminating criteria, how the files were examined, algorithm) under its session; with no grid
  the report's criteria come back, said; both sources credited. GR10.
- **Étudier là-bas (sprint V1, owner 2026-11-15).**
  - Badge = the State label the LIVE fiche prints (`fiche_parse.badges`, version 3, `data/fiches/identite.csv`), sorted by fixed rules
    on its words (`reconnaissance.RULES`), the label verbatim beside it, "la fiche fait foi". Engineer (CTI) = grade de master; a prépa
    is controlled, not a diploma; an unknown label stays "autre" and is listed in `meta.reconnaissance_audit`. No label = "Aucun label
    de l'État sur la fiche", NEVER "non reconnu"; RNCP without a label only from a Parcoursup title naming a professional title.
    Lists read `/api/reconnaissance` (no parameter, shared-cached).
  - Cost (owner's choices: a monthly TOTAL as a range, line by line with its source; a 20 m² studio): rent = 20 m² x the Carte des
    loyers 2025 interval (1-2 rooms, charges included) of the formation's town AND department, zone-predicted communes flagged, no
    match = no rent and no total; Crous residences <= 10 km (rent only when the text prints euros, closed ones out, https links);
    every other item is a NATIONAL mean of the OVE 2023 survey (brochure kept in data/sources, amounts transcribed, red team V5
    checks the PDF), POSTES_COURANTS in both bounds, POSTES_SELON in the upper one only, the survey's rent and child care never.
    Fees verbatim from the fiche; an amount only from a plain sum of euro amounts. Year = 10 months + fees + CVEC (when printed),
    only when every part is known. Always "estimation", never a budget or a promise; only the rent is local (said).
    Red team `redteam_vie.py` (V1-V9).
- **Bac techno / pro, apprenticeship, demand, distance (sprint V2, owner 2026-11-15).** The profile already carries the bac route:
  no new door, everything merged into the existing pages.
  - Demand = `nb_voe_pp / capa_fin` (published counts, labelled), placed per (campaign, `fili`): >= p90 "Forte demande" (lists),
    >= p75 "Demande élevée"; < 20 formations or no places = no position. Always "pas peu de chances", never a zone colour.
  - Apprenticeship: free tuition (L6211-1) and a salary in words with the official simulator, NEVER a computed amount (since PR 18
    the official table is QUOTED, below); links on La bonne alternance and the quoted service-public page only. The BTS route comparison is the MEDIAN OF ESTABLISHMENTS publishing (Inserjeunes has no headcount),
    >= 5 DISTINCT establishments per route (a multi-code UAI = the median of its own rows, counted once; built after insertion.build:
    Codex), labelled, on every BTS page. `propose` = an attached offer or a SIES apprenticeship formation.
  - Size: `mart.tension` stores the classes only (ratio re-read from formation_year); the communes are ONE zlib JSON value in
    `rapport_textes.duckdb` (as a warehouse table they pushed it to 95.96 MB).
  - Distance: `/api/communes` (API Géo, no parameter, public cache), searched and computed in the browser; the town lives in
    `store.villeDepart` (validated), never sent. Owner, 2026-11-15: the town is ENTERED ONLY in "Mon profil" (`villeField`,
    `bindVille`, erased with the profile); the formation page only READS it (L'essentiel line + cost tab, no input there), the map
    offers "Autour de ma ville", Mes vœux prints each vœu's distance (`kmFromHome`, the rows' lat/lon). Red team VP4, U4.
  - Grids harvest: a page titled "Fiche formation" is a fiche (never the closed-site words); failed fiches re-read next run;
    gone from the cartographie = `hors_campagne`. Red team `redteam_voiepro.py` (VP1-VP8), grilles GR5.
- **Financer vos études (sprint F, owner 2026-11-15).** Every amount, condition and link is READ from the official pages
  (`suptracker-aides` workflow, official hosts only, into data/aides; service-public, etudiant.gouv.fr, CVEC; Légifrance refuses
  robots) by ONE fixed rule per item in `aides.py`; a rule that stops matching drops its item and names it in the audit, never a
  typed fallback; data/aides is in the warehouse fingerprint. Never the student's échelon (the official simulator), never a promise,
  the bourse never subtracted. The boursier's year drops the CVEC, and the fee ONLY for a public establishment whose fiche fee is 0
  or a national tariff of the year (the official table, every row up to "Transfert d'inscription"); IFSI/EFTS = the Region's
  sentence, no Crous table; overseas = +majoration on every échelon. Mention, bac route and académie are compared in the browser
  (`aidesHint`), never sent. vie.py's CVEC and meal must equal the official pages. Page links: `.gouv.fr` https only.
  `aides_fetch.py` also reads an official PDF (text only; anything else at a .pdf address refused). Each address is read in a child
  process (90 s, 2 GB): any failure is one log row, the run goes on and the text read before stays. The run stops asking at 7 minutes
  (the job at 10): what was read is written, the rest named « not asked ». A text kept is not replaced by an answer without text, of
  another type, cut short, or under half as long (a person accepts it: delete the kept .txt on a work branch, run the workflow there).
  Each address of a redirect chain is checked BEFORE it is requested: official hosts only, plus the same address on
  parcoursup.gouv.fr without « www »; dossier.parcoursup.fr (the sign-in page) is never requested. Red team `redteam_aides.py` (AI1-AI10).
- **Travel costs (owner, 2026-11-18).** `transports.py`, workflow `suptracker-transports` (monthly; `transports_fetch.py`, official
  hosts only: SNCF « Tarifs TGV INOUI et OUIGO » + « Gares de voyageurs », ODbL; « Prix des carburants », Licence Ouverte) into
  data/transports (fingerprint, out of the bundle); ONE parameter-less answer `/api/transports` (shared-cached, a zlib JSON value in
  rapport_textes.duckdb): stations with a position, 2nd class « Tarif Normal » ranges per origin-destination (both directions pooled),
  fuel MEDIANS of the last 30 days, national and per department (>= 10 stations; the page uses the student's department fuel by fuel,
  else the national one, and says which), the fixed HYPOTHESES of the car estimate (road 1.2-1.3 x crow-fly, 5-7 L/100 km, 90-110 km/h;
  owner-reviewable, printed on the page). The page computes the round trip from `villeDepart` (never sent): car = fuel only, tolls and
  parking said not counted, estimation label, NONE across the sea or a border (`trLand`: each land with roads named by its coordinates, the continent, Corsica, Guiana,
  New Caledonia's main island, Réunion, Martinique, Guadeloupe's two bridged islands, Mayotte's Grande-Terre, Tahiti; any other place
  gets no car even next door: Codex, PR #86; checked on every formation); TGV = among EVERY fare station within 30 km of each end (a city has several), the pair
  with the lowest published normal fare, its range x 2, plus the SNCF's own « Tarif Élève - Étudiant - Apprenti » range where published
  (none when one station serves both ends); the plane (from 500 km or across the sea) and the ferry have no public
  price: a line without a figure; NO carpooling or bus line (owner, 2026-11-18: no public data); no
  third-party route planner such as Rome2rio; official open data only, refreshed monthly). Card in « Combien ça coûte » after the cost card. Red team `redteam_transports.py` (TR1-TR8).
- **Handicap, ambassador, immersions (sprint 4, owner 2026-11-21).** Fiche reader version 4 reads the « Contacter » tab
  (`fiche_parse.contact`, `data/fiches/contact.csv`, in both fingerprints).
  - `handicap.py`: the disability callout verbatim, whether a referent's contact is printed (oui / néant = non / no line = unknown,
    never « non »), the establishment's paragraphs on disability with http(s) links, and (reader version 8, owner 2026-12-18) the
    referent's and the ambassador's contacts as printed, clickable (a link URL carrying a contact is still dropped whole). Never « accessible » / « adapté »; the student is never asked about a disability
    (same card for everyone). Card in « Réussir et poursuivre ».
  - `immersion.py`: sentences of the formation's OWN texts (conseils, attendus complémentaires, criteria, notice, « Informations
    supplémentaires »; never the national expectations) naming KEYWORDS (immersion, mini-stage, cours ouverts, étudiant d'un jour),
    verbatim, cut only over 420 characters (« … »), with their source; never a date or a promise (« contactez la formation »). Card
    « Découvrir la formation de l'intérieur » right after `jpoCard` in « Y entrer », with the ambassador line and its contact.
  - Red team `redteam_handicap.py` (HA1-HA8).
