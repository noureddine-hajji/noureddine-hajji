# SupCompass: project constitution for Claude Code

SupCompass is a free, independent web app that helps French lycéens and adults choose their studies with the official
Parcoursup / SIES open data (2022-2025): search, formation pages, comparator, « Mon profil », « Mes vœux », Plan B, job pages.
The visible brand is **SupCompass** (never « Parcoursup » alone, never « SupTracker » in what a user reads). The package,
folders, workflows and env vars keep the technical name `suptracker` (renaming them breaks Vercel and GitHub settings).

This file is short on purpose: it holds the principles every session needs. Details live where they are enforced
(the red teams and tests), in the domain rule files, and in the decisions journal (see « Where the rest lives »).
When a principle and a detail seem to conflict, the principle wins and you tell the owner.

## 1. Working with the owner
- The owner (Noureddine) speaks French: answer in French, simply, short sentences, click-by-click steps for Vercel or GitHub.
  Code, commits, PRs and these files are in English.
- The owner decides product changes and every merge. Ask before anything that changes what a user reads, a figure, a zone,
  or a rule below. Give one recommendation, not a survey of options.
- Say plainly what failed, what was skipped and what is not verified.

## 2. Product principles (they protect the students: never regress them)
1. **Official figures are quoted, never recomputed.** A computed figure is labelled as an estimate (`estimTag`), with its source
   in words (one exception, checked against the fiches: the 2026 all-candidates rate reads « 2026 »). When an official figure exists for the student's own profile, it comes first.
2. **Never a probability of admission.** Past admits' shares, not chances. Zones (sécurité / cible / ambitieux) describe past
   campaigns, with their reliability; « rare », never « closed ».
3. **Units and denominators are honest.** Vœux are not people; a composition is not a rate; a range is shown when the source
   publishes a range. Fewer than 20 candidates: say the figure is fragile or withhold it.
4. **The student's own profile first** (bac series, specialties or specialty, average), read in the browser. Nothing that
   identifies a student leaves the browser unless they tick it (the shared link's average).
5. **Plain French for 16-20 year olds.** Vouvoiement everywhere; no jargon, no column names, no internal labels; sentences of
   at most 30 words. The help page lists official services first; an association only in its own block.
6. **Every source is cited and linked**; the fiche Parcoursup « fait foi ». Contacts are shown as the public source prints them,
   unless the owner removed one (`coordonnees.RETIRES`).
7. **Privacy by default.** No IP, user agent or identifier; daily pseudonym; k = 3; DNT/GPC honoured; closed event lists; fail-open.
8. **Phone first and accessible.** Bottom tab bar, controls ≥ 44 px, no horizontal scroll, light and dark, WCAG AA, 0 JS errors.
9. **Fast on a phone.** A page must stay usable on a mid-range phone on 4G; measured budgets live in the speed red teams.
10. **Neutral.** No paid placement; fee-charging private schools are flagged; Plan B never pushes a school.

## 3. How we work
- **One work branch per session** (its assigned `claude/...` branch), never a side branch nor another session's; after each merge,
  `git merge --ff-only origin/main`.
- **Parallel sessions:** at most two before the freeze, on distant subjects. One session leads: it alone merges and rebuilds the
  data. The other stops at a draft PR. Before editing a page, read the open PRs; tell the owner when one touches the same page.
  After a merge, the open PRs merge main in and pass their tests again.
- **One PR = one subject.** Small PRs; a new subject found during a PR becomes the next PR, not a widening of this one.
- **Check the data first.** Before coding a figure, check on real data what the source publishes (units, denominators, coverage).
- **Implement, then prove it:** a red team `scripts/redteam_<feature>.py` (independent re-derivation, invariants, hostile input,
  escaping, a `--real` mode, a mutation test whose every seeded bug is caught) and `tests/test_<feature>.py`.
  A rule that matters is a test, not only a sentence in these files.
- **Look at it:** Playwright on light, dark and phone; 0 JS errors; no horizontal scroll; read the screenshots.
- **Ship:** README section, commit (message ends with the Co-Authored-By / Claude-Session lines), push, draft PR, subscribe.
  When « tests rapides » is green, ask « @codex review » on the draft: Codex is the only outside reviewer (owner, 2 January 2027), and the
  session that leads checks the PR itself, on the real result, before the merge. **At most two Codex rounds per PR:** after the second,
  a valid remaining finding becomes a follow-up PR or a question to the owner. Then mark ready (full suite) and merge only on
  a green `test` check and the owner's yes.
- Before pushing, `python scripts/blast.py --run --certain`. Run `python -m pytest -q -n auto --dist loadfile` for broad changes.
- **Freeze:** 18 January - 11 March 2027 (the vœux phase): fixes only, plus the money sprint and the 2026 SIES switch.

## 4. Data and deploy essentials
- The warehouse `data/suptracker.duckdb` is built by the GitHub Action `suptracker-data` (the SIES host is blocked here) and
  published as a release asset, never in git. After changing ingestion: push, dispatch the workflow on the branch, pull its
  « Refresh SIES warehouse » commit, then `python scripts/entrepot.py recuperer` and `verifier`. DuckDB is pinned to `==2.0.0`.
- Never `git add` a `.duckdb`. Never a secret in a tracked file: the repository is public.
- Vercel deploys from `.github/workflows/suptracker-deploiement.yml` (a push to main = production; a preview only by hand,
  each version sent is billed). A PR that changes what the server installs or packs gets one before its merge. Serving libraries are
  pinned exactly in `requirements.txt` and `pyproject.toml`; a pin moves only in a PR.
- `.vercelignore` is read from the repository root (inner-slash patterns start with `**/`); the function stays under 240 MB.
- Front-end: never send an empty query parameter; errors through `apiErrorText`; escape every stored string with `esc()`;
  async renders check their target is still on the page.

## 5. Where the rest lives
- **Domain rules** in `.claude/rules/`: three short indexes, `site.md` (pages, wording, design, speed, security), `donnees.md` (pipeline,
  sources, what each figure means), `robustesse.md` (Robustesse 2035 and the frozen pre-registrations), and one file per subject in the
  folder of the same name. They load with the code they are about when Claude reads or edits it, never through the shell: then open the
  subject's file yourself. Before changing a function or a sentence, `grep -rn "<its name>" .claude/rules .claude/decisions.md`.
- **Decisions journal** `.claude/decisions.md`: the former CLAUDE.md word for word, then every dated owner decision since
  (who, when, why, what it reversed). Not loaded at launch; read it before changing a behaviour the owner chose. A new
  dated decision goes at its end.
- **Red teams read the whole memory** through `scripts/memoire.py` (`texte()`: this file, the rule files and the journal).
- **Feature documentation**: one README section per feature.

## 6. Status
- Live on main: every feature listed in the README. Campaigns 2022-2025; `config.YEARS` ends in 2025 until SIES publishes 2026
  (then switch, freeze or not). The Parcoursup map opened on 17 December 2026 (campaign 2027).
- Open: the sprints of `suptracker/docs/sprints_janvier_2027.md` and `sprints_17_a_26.md`, the load test Vercel must first accept in writing,
  the map layer from stored bodies, the class test in January.
- The external probe (UptimeRobot on `/readyz`, every 5 minutes) is live; an incident follows `suptracker/docs/incident.md`.
