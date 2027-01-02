---
paths:
  - "suptracker/front/19-voeux.js"
  - "suptracker/suptracker/voeux.py"
  - "suptracker/suptracker/liste.py"
  - "suptracker/suptracker/planb.py"
  - "suptracker/scripts/redteam_alerte_voeux.py"
  - "suptracker/tests/test_alerte_voeux.py"
  - "suptracker/scripts/redteam_apprentissage_voeux.py"
  - "suptracker/tests/test_apprentissage_voeux.py"
  - "suptracker/scripts/redteam_guide.py"
  - "suptracker/tests/test_guide.py"
  - "suptracker/scripts/redteam_lisible2.py"
  - "suptracker/tests/test_lisible2.py"
  - "suptracker/scripts/redteam_liste.py"
  - "suptracker/tests/test_liste.py"
  - "suptracker/scripts/redteam_payant.py"
  - "suptracker/tests/test_payant.py"
  - "suptracker/scripts/redteam_tour4.py"
  - "suptracker/tests/test_tour4.py"
  - "suptracker/scripts/redteam_unepage.py"
  - "suptracker/tests/test_unepage.py"
  - "suptracker/suptracker/apprentissage.py"
---

# Mes vœux, Plan B, Compléter, the guide, the one-page list

- **Mes vœux (sprint 11).**
  - Zones come from `journey.stage2(..., only=codes)`: the same row as the full type, hence the zone of "Mon parcours" and
    Plan B (red team V1-V2). Never a frozen zone: the list is re-read for the current profile.
  - The reading only COUNTS zones with fixed rules; an uncertain safety is not sure, nor one read on fewer than 5 admits of the
    student's bac (`small_cohort`, as `planb.usable`; audit 4, 2026-11-28); never a combined chance of admission.
    Parcoursup vœux are not ranked: no ordering.
  - The list lives in localStorage (codes only, validated, deduplicated, max 10); `/api/voeux` records no analytics event.
  - **The alert « Aucun vœu de sécurité solide » (sprint 13.1, 31 December 2026)**: three sentences, ONE action, the professeur principal; everything else
    under « Pourquoi ? » (closed, open on paper): each own sécurité held back with ITS reason (`vxRaisons` = `zoneWhyData`), then the general list. A new
    reason that holds a sécurité back goes in `VX_RAISON` and in that list. The button after « Compléter ma liste » counts before it opens
    (`bindAutour`, on the search page's own answers): « 1 solide, 22 à confirmer », never added up without a word; « Accès très ouvert » ticked and named
    for a bac général only, once its académie is given (before: unknown, so never « ni accès très ouvert », and the card asks for it); nothing there = the
    places around with their counts, never an empty page. The shared and one-page lists keep their own short words, unfolded. Red team
    `redteam_alerte_voeux.py` (AV1-AV10).
  - **Almost no solid sécurité around the student (`tacheAire`, owner, 1 January 2027)**: fewer than `AIRE_PEU` = 5 in the 50 km of the
    town and the académie TOGETHER (`aireAutour`; every filière, fee-charging schools left out, said so) AND no solid suggestion near in « Compléter ma liste
    » (`cpSolidePres`) = the alert, the guide's step, the strip and the checklist ask for what CAN be done (`T.etat`): two sécurités to confirm (bac
    général: or a very open licence that is a net), done then; the académie first for a bac général without one; the solid one when the area holds fewer than two
    to confirm; a talk with the professeur principal or a CIO, « Hors du site » in the guide, when it holds neither or France holds none. Never ask for two
    where the area holds fewer. What does not count among the two, and the box says why: a sécurité with fewer than 5 admits of the bac; one whose fiche limits the
    other secteurs, for a student of another one (académie not given: unknown, so not counted, and asked for). Two = two Parcoursup vœux (`vxCompte`), in the list and around.
    Beside the button of « Compléter ma liste », one sentence says how many of the formations to confirm it counts can be one of the two, and why the others cannot (`aireReste`), only while two
    are asked for and the two numbers differ. Fewer than two count within 50 km: the sentence says how many count in the académie, by the task's own count, and a button opens it, unless the card offers it already (`aireResteMene`). A count of solid ones says how many are entirely at a distance (`aireLoin`). Neither a town nor an académie: the box carries « Indiquer mon académie ». Those vœux are never
    called « solide »; the server's messages do not move. The box drawn in the place of another is read out once. The browser keeps the counts (`aireSolides`: a hash, seven numbers, the day, the vœux read), never sent.
  - "Compléter ma liste" (owner, 2026-11-10): only on `aucune_securite`; Plan B's rules restricted to a SURE safety (same
    `fil_lib_voe_acc` as a listed vœu, `planb.usable`, not listed, no shared concours pool, paid only on request and flagged, 2 per
    establishment, 3 per filière, académie then distance to the nearest vœu of the filière; since PR T5 formations taught entirely at
    a distance LAST); `/api/voeux/completer` no-store, no analytics. Red team V7-V9, PC4.
- **"Construire ma liste" (sprint R7, owner 2026-11-12).** `#/guide` (tab "Mes vœux"): five steps (profil, explorer, vœux, a SURE
  safety, partager), statuses from what is in this browser only (profile, list, flags `guideVu` set by `viewFormation`, `guidePartage`
  by the share card); step 4 reads the list with the profile bar's `vxQuery` + `voeuxLocal` (reused when the bar has it; no request
  without a readable profile, outside terminale or with an empty list); outside terminale step 4 is "sans objet" and links
  `#/reorientation`. No event of its own (the page view only, closed route list). Home card before the four doors, link in Mes vœux.
  Red team `redteam_guide.py` (GU1-GU8).
- **Vérifier et confirmer ma liste (sprint 5, owner 2026-11-21).** Card « Avant de confirmer sur Parcoursup » in both Mes vœux views
  (`verifierCard`, `loadVerifier`; `/api/liste/verifier`, `liste.py`: codes only, no-store, no event). Rules = `calendrier.regles` (fixed
  rules on the official PDF, every version identical, else None and « vérifiez sur parcoursup.gouv.fr », never a typed number); dates =
  the calendar's verified steps (« 1er »). Concours = a NAMED common entrance exam in the labels (`jpo.concours_of`) or « concours
  commun », never harmonize's broad flag or its count-based pools; absent from the latest cartographie = « vérifiez qu'elle existe
  toujours ». Statuses in words; never « liste valide » (SupCompass does not see the Parcoursup file). Red team `redteam_liste.py` (LI1-LI7).
- **Mes vœux en apprentissage (PR 18, owner 2026-11-28).** The owner reversed the 2026-11-08 « never Mes vœux » rule: a SEPARATE
  list of apprenticeship offers of the latest map (`voeuxApp`, localStorage key `voeuxApp`, codes cleaned like the list, 10 at most),
  its own card and counter in both Mes vœux views (empty list included), read by `/api/apprentissage/voeux` (`apprentissage.voeux`:
  codes only, no-store, no event): each offer with its Parcoursup page and the initial formation the map attaches; absent from the
  latest map = « vérifiez qu'elle existe toujours ». NO zone, NO rate, NO SIES figure, never counted in the list's reading, never a
  safety, never sent with the zones (profile bar, Plan B, Compléter, « Avant de confirmer », guide: red team AV6 lists who may read
  it). The number allowed only from `calendrier.regles` (else « vérifiez »). The transfer link carries it (`p=`). The contract and the
  minimum pay are QUOTED from service-public.gouv.fr F2918 (`aides.r_apprenti`: the table's cells verbatim, its notes, the page's two
  contract sentences, « Vérifié le », its own links; fixed checks: 3 years in order, rising with the year, never falling with the age;
  else no item, said in the audit), folded, in both apprenticeship cards; euro amounts only inside that quote, never a salary
  computed for the student. Red team `redteam_apprentissage_voeux.py` (AV1-AV8).
- **Paid badge and Compléter (PR T5, 2026-12-03).** ONE paid rule (`planb.paid`) on every row that names a formation (Mes vœux read
  or not, reorientation list, job routes' rows = `entry_formations`' 10th value, Plan B, Compléter), ONE badge `paidBadge` (« privé
  payant »), never a hand-written one. Job routes COUNT their paid formations (`paPaidLine`), never reorder. Compléter: `distance` =
  « totale » last (`voeux.remote`, twin `pbOrder(…, true)`; never Plan B's order), badge « entièrement à distance »; « loin de vos
  vœux » = > `LOIN_KM` (150 since audit 8 lot B) km from the nearest vœu of the filière AND outside the student's académie (`voeux.loin`,
  twin `loinDe`), folded behind « Voir quand même » (`cpSplit`), never shown first; one near suggestion per filière shown, the others folded; rules and introduction folded, the « pas des chances » line visible. Mes vœux's
  solide definition and counting caveat are folded under « Pas vos chances d'admission : comment lire ces repères ». The list's card
  starts within 2.5 phone screens (Pixel 5). Red team `redteam_payant.py` (PC1-PC7; PC7 nightly).
- **Audit 7 round 2 (2026-12-04).** Mes vœux's sécurité tile says « dont N solide(s) » from `securite_sure` (+ one line when > 0,
  `solideCountTxt`, never « sûre »); Plan B's table stacked with `data-label`s, its techno/pro rate head « estimation »; a search card
  « sécurité » beside an official rate < `securite_access` says the axis it was read on (`carteZaxis`, nothing otherwise); vie's point =
  the list rows' point (5 decimals); an open-day date from an IUT page whose address names ANOTHER BUT specialty is dropped
  (`jpo.other_specialty_page`, `BUT_PAGE`); a fiche with a formation continue fee: the year's total names the fee it counts
  (`FC_TOTAL`, no amount; outside terminale `FC_TOTAL_REO`: that fee may be hers). Round 3: an uncertain zone is ONE badge named for
  it (`ZONES[z].unc`, « Sécurité incertaine », dashed edge), never « Vœu de sécurité » + « incertain »; the masters' jobs line names up
  to 6 jobs (masters' order, each once); a jobs list past 10 shows 8 and folds the rest; « jeunes diplômés », never « débutants ».
  Red team `redteam_lisible2.py` (RL1-RL12).
- **Audit 7 round 4 (2026-12-04).** « Compléter ma liste » prints Mes vœux's position (`cartePosFigure(vxPos(f, local))`, same heads;
  `completerLocal` keeps `position_moyenne`); the small-cohort badge says « … candidats de votre bac ont accepté une place »; Mes vœux
  names each formation once (`vxNoms`: mention / town, else code) in both situations and « Avant de confirmer »; an absence says why
  (`ABSENTE_POURQUOI`) and an older fiche's vœu multiple is said apart; the lift = « fois leur part toutes filières confondues »; the
  profile form has NO default specialty or mention (`PF_DEFAULT`, « Choisissez », a draft never gets Maths + SES), the save bar leaves
  the flow while a text field is typed in; insertion tables stacked + `INS_FIAB`; the apprentice summary QUOTES the 18-20 first-year
  cell (one line naming euros, else none); outside terminale the total quotes the fiche's formation continue line (`fcQuote`, never
  added). Red team `redteam_tour4.py` (RQ1-RQ9).
- **Ma liste en une page and the juries of my list (sprint A6, owner 2026-12-06).** Mes vœux's folded card « Ce que regardent les
  jurys de ma liste » (`juryListeCard`, both situations) COUNTS the list's formations per grid field x level (the search filter's
  `META.jury` cut points, `juryLevel`), formations without a verified grid counted apart and named; never a mean, a note or a chance.
  Rows of `/api/voeux` and `/api/reorientation/voeux` carry `jury` (`jury.of_codes` = `jury.weights` restricted to the codes).
  `#/une-page` (tab Mes vœux, route name `unepage`): the list for the professeur principal on ONE A4 page for 10 vœux (profile,
  zone counts « dont N solides », the alert, per vœu zone + official rate + the profile's figure `upFig` = Mes vœux's figure shortened
  + `upJuryTop` (highest published weight, ties kept), « Avant de confirmer », next verified step, questions, QR of the shared list,
  profile in it only if ticked); same request as Mes vœux, none without a profile, the average printed only if ticked; outside
  terminale the reorientation estimate, no zone. Print sizes are `--fs-*` tokens rescaled inside `.up-page`. Red team
  `redteam_unepage.py` (UP1-UP6; UP6 nightly: one printed page for bg, bt, reo). Outside terminale the official rate is
  `v.reorientation.taux_acces_ens` (`upOfficiel`; the reorientation route has no top-level rate: Codex).
- **Audit 7 round 9 (2026-12-13, score 87.4; owner closed audit 7 there, option B).** A sub-wish of a vœu multiple says so on its Mes
  vœux row (`vmRowTag`, both situations); « dont 0 solide » is bold in the sécurité tile (short: PC7's 2.5 screens); a search card's
  big figure counting every bac général candidate (`fiche` / `rapport_bac`) is « Votre bac général ». Red team TU10-TU11.
