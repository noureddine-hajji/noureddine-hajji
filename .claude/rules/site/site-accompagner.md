---
paths:
  - "suptracker/front/25-accompagner.js"
  - "suptracker/suptracker/calendrier.py"
  - "suptracker/suptracker/kit.py"
  - "suptracker/suptracker/projet.py"
  - "suptracker/suptracker/apres_juin.py"
  - "suptracker/scripts/redteam_accompagnement.py"
  - "suptracker/tests/test_accompagnement.py"
  - "suptracker/scripts/redteam_apresjuin.py"
  - "suptracker/tests/test_apresjuin.py"
  - "suptracker/scripts/redteam_ouisi.py"
  - "suptracker/tests/test_ouisi.py"
  - "suptracker/scripts/redteam_pages_publiques.py"
  - "suptracker/tests/test_pages_publiques.py"
  - "suptracker/scripts/redteam_projet.py"
  - "suptracker/tests/test_projet.py"
  - "suptracker/suptracker/config.py"
  - "suptracker/scripts/calendrier_fetch.py"
---

# Calendar, shared list, kit, projects, after 1 June

- **Accompaniment (sprint 22, owner 2026-11-11).**
  - Calendar: the OFFICIAL PDF only (parcoursup.gouv.fr, fetched by the `suptracker-calendrier` workflow into data/calendrier/, every
    version kept; `calendrier_fetch.py` refuses any other host). One fixed rule per step anchored on its wording; a date is served only
    if every version prints it identically with its TRUE weekday (the first 2027 version's heading says "samedi 10 juin 2027", a
    misprint), else "date à vérifier sur parcoursup.gouv.fr". The step names are official; "Sur SupCompass" is our own text, kept apart;
    "le calendrier officiel fait foi". `/api/calendrier` and `.ics` are shared-cached (no parameter); PDFs are kept out of the Vercel bundle.
  - Seconde / première: three specialties of première -> the three terminale doublettes; each cell is stage 1's `share` of THAT
    doublette in THAT filière (composition of admits), rows ordered by destination share, never a chance or advice.
  - Shared list: `#/liste/<codes>[/<profile>]`, everything after "#" (never sent to a server, nothing stored). Codes as the stored list
    (digits, 1-9, deduplicated, max 10); the profile ONLY if the student ticks the box, whitelisted keys (series, specialties, mention,
    route, statut), never the académie or the lycée; an invalid series or mention = no profile (never a default). Zones only with a joined
    terminale profile, the estimate outside terminale, official rates otherwise. "Ajouter à ma liste" merges up to 10 and never replaces
    the recipient's list or profile. Printing hides menus and buttons and adds the date and the "pas des chances" line.
  - The adult page (`#/accompagner`) addresses parents and teachers, still in vouvoiement. Red team `redteam_accompagnement.py` (T1-T8).
- **Préparer mes projets de formation motivés (sprint 1, owner 2026-11-20).** `projet.py`, `/api/projet/<code>` (public cache, no
  event), page `#/projet` (tab Mes vœux, linked from the list): per vœu, the fiche's attendus, its jury's criteria from the most
  important (importance as printed, then the fiche's order; reordered only, never merged or scored) and its advice, verbatim and
  escaped, with the fiche's campaign, « lu le » and « la fiche fait foi »; no fiche = said + its parcoursup.fr link. The site NEVER
  writes the project (no model text). Ticks and draft live in localStorage (`projet`, validated by `projetLoad`) and are NEVER
  sent; the counter counts code points against 1,500 characters spaces included and says each vœu's own limit prevails.
  Red team `redteam_projet.py` (PJ1-PJ8).
- **Après le 1er juin (PR 19, owner 2026-11-28).** `apres_juin.py`, page `#/apres-juin` (tab Calendrier): the answers' meaning and the
  deadlines are QUOTED, never written (one exception, owner 29 December 2026: « oui, si », below): the calendar PDF's sentences matched WHOLE by `calendrier.REGLES_ADMISSION` (every version identical, else
  not shown; the complementary phase's number of vœux likewise, else « vérifiez »), the answers and what to do with them from service-public F2861
  (`aides.r_reponses`: 3 answers, 4 « Si vous recevez » sentences naming the commission, the « 3e étape »; quoted verbatim; unread = a
  warning and the official link; F2861 does not define « Oui-si », only the calendar names it: SupCompass explains it, in the owner's approved words, in a box marked
  « Explication de SupCompass » drawn only under F2861's quotes; its name in `glossary.OUI_SI` and in two sentences of `app.js`, the former one still searched, `glossary.SYNONYMES`; `redteam_ouisi.py`). Per vœu only its name and a link to its own page (how far its list was
  called) + « Comprendre l'appel »: no depth beside the list, NEVER a rank asked (a waiting-list position beside last year's last-called
  rank would make a probability). Complementary phase: the official live list first, then the latest campaign's `acc_pc` > 0 formations
  (the search filter) and how often that repeats, MEASURED on the two latest campaigns (counts, « estimation », « pas des places cette
  année »). `/api/apres-juin` public, no parameter; `/api/apres-juin/voeux` codes only, no-store, no event. Red team
  `redteam_apresjuin.py` (AJ1-AJ8).
- **Public pages before the map opens (PR T9, owner 2026-12-03; the per-card switch was dropped).** « Nos chiffres »
  (`chiffres.nouvelle_campagne`): the map's opening date only when the official calendar verifies it, else « à vérifier »; « the
  fiches give the previous campaign » with the year READ on the fiches (`FICHE_YEAR_SEEN`) and the site's from `config.YEARS`; the
  « selon mon profil » block = Parcoursup's tool, terminale only; our zones our own reading; the fiche prevails (the simulator's wording
  was unreadable from here: name only what the saved fiches show). « Mon profil »: `.pf-saved` sticky above the phone tab bar.
  Licence → master card: `LM_FIRST` (5) masters with the most admits, the rest under « Voir les N autres masters » (`.lm-more`), the
  AI / θ columns of EVERY master in « Détail du calcul ». `/kit` (`kit.py`): ONE source, app.js's `KIT_INTRO` / `KIT_SESSIONS` /
  `KIT_ORDER` read by a strict literal reader (anything else raises), PAGE cache, sitemap, `pathRoute`. `/formation/<code>`: names
  `tidy` (own and related), « Qui sont les admis » (published shares), the OWN cross-checked report of the PAGE's campaign only
  (`rapport_of`), stacked tables with labels, masked bacs said, `rp_label` = `rpLabel`. Red team `redteam_pages_publiques.py`
  (PP1-PP6; PP6 nightly).
