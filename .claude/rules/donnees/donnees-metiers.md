---
paths:
  - "suptracker/suptracker/onisep.py"
  - "suptracker/suptracker/parcours.py"
  - "suptracker/suptracker/salaires_metier.py"
  - "suptracker/scripts/redteam_parcours.py"
  - "suptracker/tests/test_parcours.py"
  - "suptracker/scripts/redteam_salaires_metier.py"
  - "suptracker/tests/test_salaires_metier.py"
---

# Jobs: Onisep, ROME, employment to 2030, AI, pay per job

- **Onisep jobs (sprint 8 follow-up).**
  - Idéo-Fiches formations + Idéo-Fiches métiers, committed by the owner under data/sources/ (detected by XML root). ODbL:
    credit "Source : Onisep, Idéo (licence ODbL)" on the card.
  - The list is NATIONAL and belongs to the diploma, never to the establishment; never a promise of a job.
  - Link by national title: BTS same title or all its options; BUT specialty without parcours; licence mention (never a
    licence pro); IFSI = DE infirmier; EFTS = the named DE. Other filières: no card.
  - `onisep.BTS_SPELLING` (owner, 2026-11-20): one explicit rule per SIES BTS label Onisep spells otherwise (renamed option,
    abbreviation, « Spécialité » for « option »), read after the general rules, never fuzzy (rule `bts_ecriture`). Red team O6.
  - National titles (owner, 2026-11-20): CS, DEUST, BPJEPS (« Autre formation ») and the apprenticeship offers' CS/CSA, DEUST,
    BPJEPS and titres professionnels (`match_offer`) take the Onisep sheet of the SAME type and exact title (`national_key`: format
    only, brackets dropped on the RAW title); a FCIL never; `NATIONAL_SPELLING` = explicit rules for renamed/abbreviated titles
    (rule `titre_national_ecriture_*`); one with no sheet keeps `<type>_sans_fiche` and shows the « pas de fiche » jobs card
    (owner, 2026-11-20: kept). Red teams O7, O8.
  - Access flag: job minimum level vs diploma level (BTS 2, BUT/licence/IFSI/EFTS 3); unknown level = no flag.
- **Du métier aux formations (sprint 12).**
  - The job page is the formation jobs card read backwards (same sheets, same link, same flag): red team M3 checks both ways.
  - The diploma level is the matched Onisep sheet's (`onisep.sheet_level`; 3-year BTS orthoprothésiste / podo-orthésiste are bac+3);
    the filière's usual level is only a fallback.
  - `/api/metiers` takes no parameter: the search runs in the browser (`metierMatch`, accent/case-insensitive, labels and synonyms;
    a close match is shown as such and never outranks a full one). National list, no promise, no ranking by chances.
- **Job reference (sprint 13).**
  - ROME × qualification → FAP-2021 / FAP-2009 are official Dares code-to-code tables; when the family depends on the
    qualification, every family is shown with its classes, none is picked. FAP-2009 classes are France Travail's
    (4 = highly qualified worker): never named with FAP-2021 names. The SAS program is read; the xls is the cross-check.
  - ROME → ISCO-08 goes through job TITLES (Dares titles × Insee G44, status column from the qualification class): several
    codes per ROME, each with its count of DISTINCT titles, NEVER shown as a share of jobs. Partial codes (2100) show as 21xx.
  - Codes, not figures: no grade, no percentage. Red team N3 cross-checks via PCS (Dares PCS → FAP, Insee PCS → ISCO).
  - Jobs without a usable Onisep ROME code are linked by NAME (Dares title, else France Travail appellation, only ROME codes
    the Dares tables know): the Onisep code always wins, one method per job, flagged "moins sûr" with the method's check
    (right code for n of N jobs whose Onisep code is known) measured at build, never hard-coded. Red team N8.
  - Homonym corrections are owner-confirmed only (`TITLE_LINK_OVERRIDES`: a code by analogy with its reason, or None; several
    codes as a tuple, `override_codes`). Owner, 2026-11-20: MET.942 → H3402+H3403, MET.8064 and MET.117 → H1210, MET.402 → H1209,
    MET.442 (conseiller énergie) → F1103 (diagnostic de performance énergétique, nearest linked sheet); MET.7984 → L1302
    (MET.666 and MET.684 keep their Onisep code H3202, which has no ISCO code: no score).
  - Owner-checked name links (2026-12-09, `data/sources/Metiers.xlsx`, « Oui » on all 59 rows): `TITLE_LINKS_CHECKED`, method
    `nom_verifie` (« retrouvé par le nom … puis vérifié à la main », moins sûr, half weight in the observed-links confidence). Codes =
    the owner's comment, else the row's proposal; a ROME 4.0 sheet the Dares tables do not link is replaced by its sheet of
    attachment (the note names it); non-ROME tokens (« 05M20 ») dropped; replaces MET.60's former « homonyme » override. Red team N9
    re-reads the workbook (5 table mutants).
- **Employment to 2030 (sprint 14).**
  - "Les métiers en 2030" annex 4 tables A/B, per FAP-2009 87-group (79 published): values as published, the
    imbalance as the RANGE of the 5 scenarios plus the reference; a fixed sign rule reads it; never a chance or a promise.
  - D0Z+D3Z and F0Z..F3Z are a CALCULATED group (domain minus published families), flagged; K0Z (craftsmen, in "Autres")
    gets no figure. Every family of the job is shown (qualification), none picked; never averaged over a diploma's jobs.
  - No figure beyond 2030: no official per-job projection exists for 2035 (a Cedefop ISCO forecast would need an upload).
- **BMO 2026 (sprint 14 follow-up).**
  - Employers' hiring INTENTIONS for one year, never offers, hires or a 2030 statement. Totals are re-summed from the basin
    cells (masked "*" = 0), so they are FLOORS ("au moins"); a share is fragile when masked cells (each up to 4) could move it
    by > 5 points. Linked through sprint 13's FAP-2021 families (228 parent). No 2025 comparison (2026 adds local committees,
    more masking). The workbook's FAP → ISCO expert table and tension classes are not used.
- **AI exposure (sprint 15).**
  - ILO 2025 (Gmyrek et al., CC BY 4.0): the PUBLISHED mean, sd and class per ISCO-08 unit group are served as they are; the red
    team re-derives the task means (known upstream inconsistency: 7126 only). The class also uses the spread: never re-cut it from the mean.
  - Reached through sprint 13's 4-digit ISCO codes only (partial 21xx codes get no score); every code shown with its titles count;
    the RANGE of the means, never an average, never a composite with sprint 14/BMO figures. A technical potential of TASKS, never
    a forecast of job losses, a risk for the student or a chance.
  - France Travail's "Transition numérique" tag per ROME sheet as a fact (Oui / Non / not assessed); never the ecological column.
  - θ (IMF complementarity, `theta_onet31_adapte`): O*NET 31.0, 11 CX elements -> 0-100, automation reversed, 6 dimensions at equal
    weight, Job Zone x 20 (4 groups, codes 2-5); always "estimation adaptée", reliability C, never the IMF 2023 score. A suppressed or
    missing element = no θ. ISCO only through official tables (O*NET 2019 -> SOC 2018 -> BLS SOC 2010 -> BLS ISCO-08, 4 digits only),
    never by matching codes; per ISCO code the RANGE over its US occupations and their count, never an average, never combined with ILO.
  - C-AIOE is NOT computed: the Felten AIOE appendix is centred-reduced (negative values); needs a validated positive scale first.

- **From each job to Parcoursup (owner, 2026-11-14).** `parcours.py` reads each job's route BACKWARDS from the diploma Onisep
  requires (else names): direct (a Parcoursup diploma), Onisep's continuations (`poursuites_etudes`, <= 4 steps, a branch ends at a
  Parcoursup diploma), then FAMILY_RULES (one per family, written from Onisep's access texts: PASS/LAS for MMOPK, engineering, business,
  architecture, IEP, DN MADE, art, DCG, law, vet, ONE RULE PER paramedical profession to its own programme only (Codex); a master
  containing a licence's name), then the job's own name, then
  Onisep's "métiers associés" (flagged). Rules match the FOLDED text (no accent, apostrophe or hyphen). An entry = a Parcoursup group of
  the latest campaign with its count and places, counted once; per job, entries ranked by places, the prefix reaching 80 % open, the rest
  folded; places are a proxy (said). An entry lists its OWN formations (the SQL group it counts, <= 400, own title), never a search on
  its label; the architecture rule excludes computing labels (Codex). Coverage of the jobs needing higher studies measured at build (`core.parcours_mesure`, >= 80 %,
  87.1 % on 2026-11-14), printed; a job at the bac or below says "pas d'études après le bac" with its Onisep diploma links. Never a
  chance. Red team `redteam_parcours.py` (PA1-PA8, built on a copy of the warehouse).
- **Combien on gagne, par métier (PR S2, owner 2026-12-01).** `salaires_metier.py`, job-page tab « Combien on gagne ». Insee salaries
  per detailed profession (workflow `suptracker-salaires`, data/salaires, out of the bundle, in the data fingerprint): only the MEAN net
  monthly full-time-equivalent salary is published (no median), private (2025) and public (2024) apart, + the under-30 band of both. Job -> ROME
  -> FAP-2009 (sprint 13) -> PCS 2003 (Dares xls) -> the SAME Insee PCS-ESE code, never a guess (2017 split codes unlinked). The RANGE
  over professions, never an average; professions by headcount, never by salary; « en moyenne / pas de médiane », the under-30 band is
  not a starting salary, name links « moins sûr », never « vous gagnerez ». The Dares portraits page refuses robots (owner may commit
  its file). Red team `redteam_salaires_metier.py` (SM1-SM9).
  PR S3 (2026-12-01): the family's professions of the self-employed PCS 2003 groups (1, 2, category 31) are named « à son compte »
  (an independent's income is not a salary: « ces chiffres ne comptent que les salariés »; Insee still has the salaried part of some,
  23x, 311C, 210X); its salaried professions with no Insee row are named « sans salaire publié », never given another's figure.
  Insee publishes NO table PCS 2003 (household, the Dares codes) -> PCS-ESE (PCS-ESE 2017 = 2003 + 17 public codes): a household
  code the PCS-ESE splits is linked only once the owner confirms its split.
  SM7 reads the groups from Insee's own PCS 2003 files (data/salaires/insee_pcs_*), never from the module's rule.
  PR S4 (owner, 2026-12-01): `PCS_ESE_SPLITS` = the confirmed splits (342e -> 342f/g/h, 342a -> 342b, 561a -> 561b/c, 461a -> 461b,
  543d -> 543g/h, 656a -> 656c; 352b is not split, Insee publishes no salary for it): a profession reached that way names the older
  one (`via`); a new split only with the owner's confirmation. SM9 checks each against Insee's own PCS 2003 / PCS-ESE 2017 lists.
  Sprint 12 (2026-12-31): the page serves `for_metier` = for_codes + WHOSE salary it is. Every profession reached is another job
  (`data/metiers/salaires_exceptions.csv`, read by hand, a reason per line, served from the bundle) = no headline, one sentence, the figures
  folded; else the one profession is named, or the lowest and the highest of several. A line holds only for the professions it was read with.
  Withhold only when NO profession reached can contain the job (Insee has another one for it; civil servants alone for Onisep under private
  figures; another activity or level); never for a salaried side of an own-account trade nor a link the Dares title list confirms at the job's
  entry level. A line added or removed is also added or removed in `RETIRES`, its own profession in `PROPRES` (redteam_salaires_metier.py). SM10, SM11.
  One private figure among several professions (21 jobs, 2026-12-31): both sectors first (`ouverture`), the closest profession's in front
  (`salaires_premieres.csv`, one line per job, also held in `PREMIERES_LUES`; its reason gives the code of any published profession NOT reached that
  carries the job's name or an Onisep synonym, else the job belongs to the exceptions or to the links: MET.136), never a private figure alone; « selon la profession » only over
  several figures. SM12. Tables read when a page is served: `config.REPO_DATA`, never `DATA_DIR`, and copied by the Dockerfile. SM13.
  The private file leaves out the employees of farms, forestry, fishing and private households (Insee's scope): `HORS_CHAMP` names the farm, forestry
  and fishing professions it still publishes; the page says who is not counted, once when true of every private figure, else in the row. SM14.
  Linked by Insee's titles (owner, 2026-12-31): `data/metiers/salaires_liens.csv`, 63 jobs, one line each (professions, ONE sector, the title that
  proves each, the note printed). Their own professions only, side by side, never averaged; never the other job's row; the lawyers' under-30 figure
  never sent; a wide profession is one the job is « compté dans », never « celui des »; an employer outside Insee's scope (ONF) refuses the
  link; a line with a missing figure shows nothing; no table = no salary at all. The own-account profession is the one whose Insee list holds the title
  (`LIENS_INDEPENDANTS`: encadreur 214E, not 214A). A new line needs the owner's yes, Insee's title, `LIENS_LUS` and `LIENS_TEXTES` (redteam_salaires_metier.py); the job then leaves `salaires_exceptions.csv`. SM15, SM16.
  Onisep's sentence on a beginner's salary (owner, 2026-12-31): `data/metiers/salaires_debutant.csv`, 79 lines, `salaires_metier.debutant`. GROSS, no year, no
  method: quoted word for word in its own block, never converted, never beside or mixed with Insee's net means, never on the tile. Any amount under the
  gross Smic of F2918 (`core.aides`) hides the whole sentence; the page says so only when it has no figure (« au moins un des montants » when another one is above). A new line needs a reading, `DEBUTANT_LUS` or
  `DEBUTANT_SOUS_SMIC`, and for a job with an Insee figure `DEBUTANT_AVEC_INSEE`. SM17.
  The military and five legal professions (owner, 2026-12-31): `soldes_metiers.csv` + `soldes_categories.csv` (ministère des Armées) and `revenus_droit.csv` (ministère de la
  Justice), served before Insee's. A soldier's figure is his CATEGORY's (net, bonuses included), the category proven by Onisep's words: two categories = two lines,
  never a range nor a mean; no rank named = no figure; armed forces (2023) and gendarmerie (2022) never together. A legal income is per YEAR, before tax, estimated, never a
  salary nor divided by twelve; its median and quartiles are the OFFICES', not the persons'; a mean above the third quartile is not shown. SM18, SM19.
  The under-30s of the civil service (owner, 2026-12-31): Insee's public under-30 mean (2024; civil servants and contract staff, no apprentice), shown as the private one, with its
  sector and year. Not shown for the professions of `data/metiers/salaires_moins_30_retires.csv` (people paid while still learning the job weigh on it: 333B, 342H, 343A); no table =
  no public under-30 mean. In both sectors, when a single one of a page's several professions has an under-30 mean, it is named, never given as the job's, never on the tile.
  A job whose OWN profession is one of those not shown gets no range of the others' (`metiers` of its line: MET.59, MET.7987). Same rule, both sectors, when Insee publishes none for that own profession:
  `salaires_moins_30_absents.csv`, only jobs that one of Insee's titles names (a préfet is not: never guess). A range that leaves professions out says how many of its SECTOR it covers, tab and tile. Private under-30 means count « alternants » and « stagiaires »,
  public ones no apprentice: the page says both. SM20.
