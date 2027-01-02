---
paths:
  - "suptracker/suptracker/admis.py"
  - "suptracker/suptracker/profil_officiel.py"
  - "suptracker/suptracker/multiples.py"
  - "suptracker/scripts/redteam_admis.py"
  - "suptracker/tests/test_admis.py"
  - "suptracker/scripts/redteam_doublettes.py"
  - "suptracker/tests/test_doublettes.py"
  - "suptracker/scripts/redteam_moyennes_admis.py"
  - "suptracker/tests/test_moyennes_admis.py"
  - "suptracker/scripts/redteam_multiples.py"
  - "suptracker/tests/test_multiples.py"
  - "suptracker/scripts/redteam_profil_officiel.py"
  - "suptracker/tests/test_profil_officiel.py"
  - "suptracker/scripts/redteam_voies.py"
  - "suptracker/tests/test_voies.py"
  - "suptracker/scripts/redteam_zone_profil.py"
  - "suptracker/tests/test_zone_profil.py"
  - "suptracker/suptracker/doublettes.py"
  - "suptracker/suptracker/voeux.py"
  - "suptracker/suptracker/voies.py"
---

# The rate for the student's own profile, doublettes, admits

- **Lycée profile (sprint 4).**
  - The lycée is CONTEXT only: no open data crosses admissions with the lycée of origin, so it never
    changes a positioning. The one published lycée effect is `pct_etab_orig` (formation in the lycée).
  - IPS references are per lycée type × sector; IVAL's académie label is truncated: use the IPS one.
  - Privacy: `/api/lycees` takes no parameter and is searched in the browser; the lycée is never sent.
- **Doublettes.** The SIES specialty column "voeux" counts CANDIDATES (`n_candidats`; acceptations = formations' bac général
  admits). Doublette figures are per GROUP of formations, national, bac général only, never per establishment; techno and pro
  have only per-formation route rates (`journey.series_rate_sql`). Rare = < 20 candidates over the campaigns; the rare ones are
  pooled into "Autres doublettes", shown only in place of a rare doublette, always "estimation". Counting-break campaigns
  (`BREAK_*`: candidates > 2x the group's minimum with proposals < 1.5x, groups with >= 2 000 proposals) are left out of every
  rate, stage 1 included, and out of that group's NATIONAL denominators too (destination share, index: same campaigns as the
  numerator, red team D11). Mon parcours shows all-"insuffisant" filières only when every one is (a student's filter is honoured);
  it says "rare" only from the rows' `rare` flags. Route colours are `--voie-*` tokens, never a zone's or the accent, always with the route's name.
  NO per-formation estimate from the group's national ratio (owner, 2026-12-13: `doublettes.estimate` / `estimateDoublette` are
  REMOVED and must not come back): measured on 2025's published pair lines, the ratio does no better than the bac général
  access alone (7 pairs of 8; MAE 7.3 vs 6.5 MATHS+PC, 9.9 vs 7.6 PC+SVT; rare pairs 9.7 vs 8.6) while moving the figure up to 20
  points in median. With no published figure and no similar-formations estimate, the pages show the formation's bac général
  figure, named « Votre bac général »: `voeux.figures` `route` (the route's estimated access, latest campaign) through `dblParts`
  (source "route", « ajusté à votre bac général : pas de chiffre pour vos deux spécialités », few candidates said), L'essentiel's
  `route()`. The group's national figures stay national (stage 1, « Détail national du groupe », the national curve); a year
  with no published line and no similar-formations estimate has no point on the pair's evolution chart.
  Red team `redteam_doublettes.py` (D1-D12; D10 keeps the estimate removed; D12: proposals above candidates: up to a tenth = 100 % (`cale`), beyond = no rate nor estimated access (`trop`), the page says why), CJ3 (the validation: the access alone must stay no worse than the ratio was).
- **Bac techno and bac pro, "votre ligne" (sprint 20, owner 2026-11-11).** Report rows of bac techno are a series + its two
  specialties, of bac pro the specialty; `voies.BT_RULES` (one explicit rule per printed label) and `voies.bp_key` (format-only
  normalisation; a reformed diploma keeps its own key) give each row a `voie` key. The student's row = own key, else the formation's
  own bucket, else nothing (`pick_voie`, page twin `pickVoie`); masked table = nothing, said. Published counts only, with the
  terminale-en-France caveat; zones unchanged. The choice lives in the stored profile and is sent only to `/api/voeux` (`voie=`).
  Red team `redteam_voies.py` (W1-W8).
- **Qui sont les admis ? (owner, 2026-11-10).** `acc_neobac` (passed the bac that year) and `acc_at` (other admits: SIES does not
  split them) are PUBLISHED counts; they add up to `acc_tot` except on 21 (2022) and 15 (2023) rows. The formation page's bar is drawn
  only when they add up, and says the mention and series shares cover néo-bacheliers only. The list label "Majorité d'admis hors
  néo-bacheliers" = counts add up, >= 10 admits, `acc_at > acc_neobac` (tie = no label), one rule in `admis.py`, added to NEW dicts
  (search results are shared index documents: never modify them). Apprenticeship offers and non-situated vœux are never labelled.
  Own tokens `--adm-*`. Red team `redteam_admis.py` (H1-H6).
- **Vœux multiples (audit PR 7, owner 2026-11-25).** No open data names a group (SIES and the cartographie: one row per
  formation). The LIVE fiche's heading (`h2#libelle-etab-ff`) names the vœu multiple in place of « <establishment> (<town> -
  <dep>) »; fiche reader version 5 keeps it with the formation line (`fiche_parse.voeu_multiple`, identite.csv, masked).
  `multiples.py`: a group = same fiche campaign + same name + same formation line, >= 2 formations (a lone name = no group);
  `compte` (twin `vxCompte`) counts each group once. Mes vœux « N formations, soit M vœux », one line per group, the concours
  hedge only for formations no fiche groups; the formation page note (`vmNote`). BTS, BUT, DN MADE, DCG, CPGE, the four
  diplomas of social work and the DNA are grouped by RULE (owner, 2026-12-27, Parcoursup's page kept word for word in
  `data/regles/sous_voeux_2027.txt`): `multiples.familles` reads the speciality on the NEWEST map (`mention_lib`, last item, never
  the SIES label: BTS were renamed), one vœu per speciality, one sous-vœu per establishment (the ECG options of a lycée: one), 10 per
  vœu, 20 in all (`sous_voeux`, twins `vxSous` / `vxLimites`). The rule comes before a name on the fiche; apprenticeship is counted
  apart; off the newest map = no rule. The Licences Portail Santé of Île-de-France: one vœu, no
  limit; a paramedical filière: 5 vœux (`paramedical`). The groups fiches name have no limit. Read the page again each campaign. Fees: « X € (droits) + Y € (CVEC) » = ONE closed shape (`vie.montant_hors_cvec`), the CVEC then counted at its
  official amount; other wordings stay text, tile « À lire ci-dessous », never a dash. Red team `redteam_multiples.py` (VM1-VM13).
- **Le taux pour votre profil, au plus proche des chiffres officiels (owner, 2026-12-11; three PRs).** The owner's order: (1) the
  student's OWN line of the formation's cross-checked report (pair in bac général, series + specialties in bac techno, specialty
  in bac pro; at least 20 candidates to be put forward or read by a zone); (2) else the fiche's PUBLISHED rate of the route, only
  when `profil_officiel.usable` (rate printed, fiche candidates within `CONCORDE` 5 % of the ministry's main-phase count, >= 20);
  (3) else the report's total of the route; (4) last the site's estimate, labelled. Source said in words; the present estimates
  (semblables; the pair estimate until its removal on 2026-12-13) fold under the official route rate. PR 1 (done): `profil_officiel.py`, `core.fiche_profil`
  (rows kept whole or dropped, rate never recomputed, `concorde` NULL when nothing to compare), `niveaux` = a measure for the
  owner, never served; `profil.csv` in the data fingerprint; NO page reads the table while the register says « prevu » (FO5).
  PR 2 (done): ONE order in `profileRate`, `carteProfil`, `dblParts`, `vxVoieFigure`, `upFig`: own line (its « Autres » line
  when it has none) from 20 confirmed candidates (`ligneForte`), else the fiche (`profil_officiel.route`, served by
  `voeux.figures` `fiche` / `rapport_bac` and `/api/formation` `fiche_profil`, page's own campaign), else a weaker line, the
  report's total, the estimates last; `ficheSrc` says who is counted (lycéens of the route, main phase); `carte.bac_lines`
  reads the fiche first (`source` "fiche"); a change to it needs the data workflow on the branch (layer details). PR 3 (done, owner validated the counts on 2026-12-12:
  1,007 / 1,122 / 822 zones change for bg / bt / bp, mention assez bien): the zone's rate (`taux_zone`) = the pair line (bac général,
  unchanged), else `journey.profil_rates`: the fiche's route rate, else the report's route total over >= 20 confirmed, else the
  rate of before (official for bg, the route's estimate for bt / bp); `taux_zone_source.source` "fiche" / "rapport_bac"
  (`OFFICIEL_SOURCES`); < 20 route candidates stays « indéterminé »; page twins read `taux_zone` only (no second rule). NO
  stability for these zones (`calibration.persistence_key` « publie: », no row; the note, the legend and the repère cell say
  « stabilité non mesurée »); a bac techno / pro row's `taux_acces_ens` is the estimate, never named « officiel » (`zoneOffNote`).
  The student's own bac techno / pro report line does NOT set the zone (stage 2 does not receive the series). Red team
  `redteam_zone_profil.py` (ZF1-ZF7). Red team `redteam_profil_officiel.py` (FO1-FO10).
- **Moyennes de terminale des élèves entrés (owner, 2026-12-12: « commence par l'affichage des moyennes des admis »; step 1 =
  DISPLAY only).** The fiche prints, per bac, the terminale general averages of the lycéens who JOINED, in tenths of pupils
  (shapes 1-8-1, 1-9, 9-1, 10; over 1-3 years). `profil_officiel.tranches` (closed shapes; one bad cell drops ALL the bands of
  its formation), `core.fiche_moyennes`, `profil_officiel.moyennes` -> `/api/formation` `fiche_moyennes` (the page's own
  campaign, a bac whose candidates are the ministry's only). Card `ficheMoyennesCard` in the folded « Plus de chiffres sur
  l'admission »: bands verbatim, years covered, fiche link, « la fiche fait foi », `FM_NOT_CHANCE`; a stored average is placed
  in the browser (`fmPlace`), with the sentence that the profile's average is the bac's and the fiche's the terminale's; never
  a percentage, an interpolation or a required level. NO zone, list or search reads the bands: reading the level on them
  (steps 2-3) was MEASURED and DECLINED (owner, 2026-12-12: « on ne lit pas les zones sur les moyennes de la fiche »): the bands are too wide (8 pupils in 10 in one band: four zones in five would turn « incertain », the solid sécurités of a mention assez bien fall from 1,534 to 33 in bac général) and the fiche counts the terminale average, not the bac's. The bands stay a display. Red team `redteam_moyennes_admis.py` (MA1-MA7).
