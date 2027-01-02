---
paths:
  - "suptracker/front/04-zones.js"
  - "suptracker/front/19-voeux.js"
  - "suptracker/suptracker/journey.py"
  - "suptracker/suptracker/calibration.py"
  - "suptracker/scripts/redteam_audit8i.py"
  - "suptracker/tests/test_audit8i.py"
  - "suptracker/scripts/redteam_fiabilite.py"
  - "suptracker/tests/test_fiabilite.py"
  - "suptracker/scripts/redteam_moyenne.py"
  - "suptracker/tests/test_moyenne.py"
  - "suptracker/scripts/redteam_regle5.py"
  - "suptracker/tests/test_regle5.py"
  - "suptracker/scripts/redteam_securite_large.py"
  - "suptracker/tests/test_securite_large.py"
  - "suptracker/scripts/redteam_zone_paire.py"
  - "suptracker/tests/test_zone_paire.py"
  - "suptracker/scripts/redteam_zone_pourquoi.py"
  - "suptracker/tests/test_zone_pourquoi.py"
  - "suptracker/scripts/redteam_zone_unique.py"
  - "suptracker/tests/test_zone_unique.py"
  - "suptracker/suptracker/tables.py"
  - "suptracker/suptracker/rapports.py"
---

# Zones, reliability, average, « sécurité solide »

- **Continuous average (sprint R5, owner 2026-11-12).** Six bands: rattrapage (8-10, counted in "sans mention" by SIES), sans mention
  (8-12, centre 11), AB 12-14 (13), B 14-16 (15), TB 16-18 (17), TBF 18-20 (19). An optional average (8-20, to the tenth) sets the band
  and places the student INSIDE it: share = (lower bands + w x the band) / known mentions, w = truncated normal (sigma 1) centred on
  the band (the zone's reading), the uniform spread the other end of the range, the band's bottom and top the published bounds; a zone
  is "incertain" when the uniform reading gives another zone; bac général bounds mixed with the same w. No average = the band's top
  (w = 1, the pre-R5 reading, unchanged). Never a chance: SIES publishes no marks and no candidates by mention. Every zone route takes
  `moyenne` (same zone everywhere); a mismatch / rattrapage >= 10 / out of range is a 422; an answer read for an average is never
  shared-cached; the repère keeps only the access-rate range then; a shared list carries the average only when the student ticks « Joindre aussi ma moyenne » (rule 5, owner 2026-12-19, redteam_regle5). The page sends the
  profile's own codes (`mentionParams`; the map's old `sm` code is read as sans mention). Twins `withinBand`, `positionMoyenne`.
  Red team `redteam_moyenne.py` (MO1-MO9).
- **« Sécurité large » (owner, 2026-11-19).** A NUANCE of a sure sécurité, never a zone (five zones were tested and rejected:
  less stable, little information). Bac général only: access >= `large_access` (85) AND the LOWER bound of the share's 95 %
  interval >= `large_cdf_lo` (0.60), under both within-band hypotheses with an average (`journey.is_large`, twin `isLarge` in
  `lire`). Its stability is measured on its own back-test row (`calibration.persistence_key`, « securite_large »), never typed.
  Shown wherever a zone shows (pill/badge third argument, never on an uncertain one), its own mark and help from ZONE_RULES;
  Mes vœux counts it and informs (never alerts) when no sure safety is large; the « aucune sécurité » alert and Compléter are
  unchanged. Red team `redteam_securite_large.py` (SL1-SL8); LE compares the flag, K re-derives the split.
- **Zone read on the pair rate (owner, 2026-11-19).** Bac général: the zone's access axis (`taux_zone`, twin `tauxZone`) is the
  formation's OWN cross-checked report of the latest campaign, bac général table: the student's pair line, else its « Autres »
  line; never « Autres » beside an unknown pair label (arts), never < 20 confirmed or en_position > confirmed (`journey.pick_pair`,
  same guard in `rapports.pick` / `pickRapport`); else the official rate. The official rate is still the one DISPLAYED as such;
  zone, incertain, large and Plan B's +15 read `taux_zone`; a note (`zoneAxisNote`) says what it was read on at every zone spot.
  Pair-read zones have their own back-test rows (« paire:… », `calibration.pair_persistence`). Red team `redteam_zone_paire.py` (ZP1-ZP8).
- **One zone, one answer (PR T4, 2026-12-02).** « sécurité solide » in everything a student reads (never « sûre »): not
  incertaine and >= `journey.SMALL_COHORT` admits of the student's bac (the rule of `voeux.read_list` / `planb.usable`), defined by
  `solideDef` from ZONE_RULES; its stability MEASURED (`calibration.solide_persistence`, `mart.solide_persistence`, META `solide`,
  bac général only, never typed). Every zone badge goes through `zoneBadgeOf` (small-cohort badge, such a sécurité drawn incertaine,
  never large). Zone texts follow the route (`zoneSerie`, `ZONE_TAUX`, `zoneAxis`: « spécialités » to a bac général only); « Filière
  accessible » = « On y trouve des bacs technos / pros » (`gateLabel`). Candidates and 0 proposals published = « aucune proposition »
  + count + « rare », never « 0 % » (`zero_publie`, `bac_lines` `zero`). Red team `redteam_zone_unique.py` (ZU1-ZU7).
- **Pourquoi cette zone ? (owner, 2026-12-04).** A folded `<details class="zwhy">` under the zone badge in Mes vœux and atop the Plan
  B card (`id="zone-why"`, only with a stored profile, never inline; the « Votre zone » tile opens it via `data-goto-card`, a folded
  details opens). `zoneWhyData` re-reads the row's `lec` with the zone's own functions (`lecAt` shared with `lire`, `classifyZone`,
  `withinBand`); a re-reading that differs from the shown zone or uncertainty prints NOTHING. It says the rate read (`tauxZone`'s
  source), the share at or below the student's level, each beside `ZONE_RULES`, the rule that decided, the reason of « incertain »
  (interval or the average's other placement), small cohort, large, or why no zone; values never rounded across a threshold
  (`zwNum`); the badge's own name; `ZONE_NOT_CHANCE` last. The Plan B target carries `lec` (server and `planBLocal`). Never a chance.
  Red team `redteam_zone_pourquoi.py` (ZW1-ZW8; ZW3 = every sampled row vs `journey.stage2`, ZW7 nightly).
- **Zone reliability (owner, 2026-12-16).** A zone keeps its category; its reliability is printed beside it, « fiabilité :
  forte / moyenne / faible » (`journey.fiabilite`, page `fiabiliteOf` + `fiabChip`), never « incertaine » in a name that carries
  the chip. forte = a sure reading and not a small cohort (for a sécurité EXACTLY « sécurité solide »: the alert, its count and
  `securite_sure` unchanged); faible = the reading itself hesitates between two zones (`hesite`, set before the two-campaign and
  own-series rules; since 26 December 2026 a route published at 90 % at two campaigns running counts too, `route_solide`); moyenne = every other uncertain or small-cohort zone, and (owner, 27 December 2026) a « cible » or « ambitieux » whose rate is under
  5 points from the threshold that holds it, where the rate decides the zone and not the share of admits (`journey.pres_seuil`, page `presSeuilDe`, served as `pres_seuil`, the map's `proches`), or (owner, 30 December 2026) a sécurité read from
  80 to 90 % that no band measures (`tenue.muette`, `lec.muet`; CPGE, engineering and business schools spared; red team tenue TN10). Red team `redteam_fiabilite.py` (FB1-FB7).
- **Audit 8, ninth pass (owner, 2026-12-17: « Lancer K et W »; red team `redteam_audit8i.py` AI1-AI6).** A solid sécurité has ONE
  name (« Vœu de sécurité » + « fiabilité : forte », counted « dont N solide(s) »); a bac techno / pro reads `solideDef(serie)` and
  no old-rule stratum; a wide published interval of the bac's admits is said (`posWhoTxt`, POS_WIDE 0.15); a countdown is never
  printed (`.rel-jour`); every `.tip` aria-label starts with « i : ». Speed: brotli copies of the front-end files are written at
  deploy (`scripts/assets_br.py`) and served only when their digest names the file; a table check goes through `tables.has` and
  the fingerprint through `tables.fingerprint` (once per warehouse file); the warm thread builds the search index only, never `diplomes._cat` (it delayed the home on a fresh instance, a11y A4).


