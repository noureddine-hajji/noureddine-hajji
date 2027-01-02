---
paths:
  - "suptracker/suptracker/jpo.py"
  - "suptracker/scripts/redteam_jpo.py"
  - "suptracker/tests/test_jpo.py"
  - "suptracker/scripts/jpo_fetch.py"
---

# Open days data

- **Journées portes ouvertes (owner, 2026-11-16).** `jpo.py`, workflow `suptracker-jpo` (Monday, Wednesday, Friday: every 48 to 72 h, never more often, owner 2026-12-16; `jpo_fetch.py`): Onisep Idéo-Structures
  sup + secondaire (ODbL credit on the card), every changed version kept, older ones from the Internet Archive; the establishments'
  sites (Onisep « voir » link, cartographie site; robots.txt, lines around « portes ouvertes » only, contacts as printed). Season = 1 September Y-1 to
  1 May Y included (owner); the season shown contains today else the next. A future date must be in the LATEST Onisep version (or on
  the site); a passed date of the season is shown « passée ». A site date needs its year or a TRUE weekday, the keyword's own
  line (or a short heading above it), no « publié le », no collège line; it only CONFIRMS Onisep's dates where the establishment
  has some (sites show other campuses: first real run), is added « à vérifier » only where Onisep has none, never from an agenda
  page (> 4 dates a season). The formation's own fiche texts (data/fiches, attendus complémentaires / conseils / info) are read the
  same way (mostly last year's dates: the period); no date of its own = its UNIVERSITY's (Onisep « université de rattachement »,
  a university only), named « Université X » (owner, 2026-11-16). Owner, 2026-11-18: the card « Portes ouvertes et webinaires » is the
  FIRST card of « Y entrer » (before the SIES indicators; never in « Combien ça coûte »), on-site and online sessions apart (Onisep
  « en virtuel »); a formation recruited through a concours of `jpo.CONCOURS` (Puissance Alpha, Avenir, Geipi Polytech, SESAME,
  Advance, ACCÈS: label words) also shows the concours's webinars and information days read on its OFFICIAL site (same workflow,
  data/jpo/concours/, `concours_events`: event word and date on one line NAMING the concours (`CONCOURS_NAMES`: agendas list single schools'
  events), a day range from its first day, never registration/exam/results lines, > 12 a season =
  agenda), each « à vérifier » with the page and the day read; the site is shown only when read AND naming the concours. J11. The jpo_* tables live in rapport_textes.duckdb (`jpo._src`), never in the
  warehouse (it went to 95.7 MB with them). No date = a PERIOD by
  thirds of the month (1-9 début, 10-20 mi-, 21-31 fin) from at most 3 past seasons, « aux alentours de mi-janvier », never a day,
  « à confirmer ». Exact UAI only (SIES latest, then cartographie). Line in L'essentiel + card first in « Y entrer » (owner, 2026-11-18). Red team
  `redteam_jpo.py` (J1-J12).
  Lot N part 2 (owner 2026-12-18): the 2027 fiche's « À savoir » block (reader 9, `fiche_parse.evenements`, identite.csv
  `evenements` JSON: type, days, hours, « En Présentiel / En Virtuel », the « En savoir plus » https link) adds the fiche's own
  OPEN DAYS (`jpo.fiche_events`, source « fiche », only a fiche still read at its session): never a webinar, an immersion or a
  fair (often off site, another event than an open day; Codex, PR 261). A fiche open day on the establishment's date gives that
  day its hours, last day, mode and link. Red team Q8-Q9.
