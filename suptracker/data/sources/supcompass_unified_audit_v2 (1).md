# SupCompass — Unified Red-Team Re-Evaluation (Dec 21 `HEAD` + Codex Dec 1 Audit)

> [!IMPORTANT]
> **Critical Baseline Difference:** Codex audited commit `37634dc` (**1 Dec 2026**) using live local Chromium + axe-core + warehouse replays, whereas our repository is at `9e57bfc` (**21 Dec 2026**).  
> Every single one of Codex's **24 findings (`SC-01`–`SC-24`)** has now been verified line-by-line against current `HEAD` (`9e57bfc`).

---

## 1. Executive Verdict: Concur with "HOLD SCHOOL ROLLOUT" (Narrowed to 4 Active Holds)

Between Dec 1 and Dec 21, the team **already fixed 3 of Codex's 5 Rollout Holds** (`SC-01`, `SC-03`, `SC-04`) plus `SC-20`, and partially fixed 7 more. However, **13 Codex findings remain fully open and 7 partially open** in `HEAD`, and Codex uncovered severe product/statistical/QA bugs via browser & warehouse replay that pure static review missed (notably `SC-02`, `SC-06`, `SC-07`, `SC-08`, `SC-09`, `SC-14`, `SC-15`, `SC-19`, `SC-22`, `SC-23`).

Conversely, because Codex ran on Dec 1 (before the Dec 6–20 Robustesse 2035 sprint) and had no AppSec/Vercel access, **our Dec 21 audit caught critical risks Codex could not see**: the **234.1 / 250 MB Vercel bundle cliff**, the **19k-LOC / 165 MB Robustesse 2035 shadow lab** inside `build.py`, the live **`suptracker-data.yml` fingerprint discard bug**, the **`DATA-LICENSE.md` vs `coordonnees.py` RGPD contradiction**, **`/api/e` cross-site poisoning**, **sync Upstash blocking FastAPI's event loop**, **empty `/` SSR `<main>`**, and **`parcoursup.gouv.fr` clicks dropped by analytics**.

**Combined Rollout Decision:** **HOLD wider school rollout** until these **4 active Hold blockers** are resolved:
1. **SC-02 (Codex Hold — STILL OPEN):** Programmes absent from the current map still earn `sécurité large` in `Mes vœux` and are suggested by Plan B.
2. **SC-11 (Codex Hold — PARTIALLY FIXED):** Teacher `/kit` shared-computer mode is still opt-in (absent from `voeux`/`confirmer` steps) and `"Effacer mon profil"` leaves `voeux`, `projet` drafts, and `basket` behind while `legal.py:177` claims it erases everything.
3. **P0-5 (Dec 21 Hold):** Vercel serverless bundle is at **234.1 / 250 MB** (10–15 MB from hard-failing deployments).
4. **P0-8 (Dec 21 Hold):** `DATA-LICENSE.md` claims emails/phones are masked while public DuckDB releases republish nominative personal emails/phones (RGPD Art. 14 / 6(1)(f)).

---

## 2. Re-Evaluated Scorecard (Merged)

| EdTech Function | Initial (Dec 21) | Revised (Merged) | Why It Moved |
|---|---:|---:|---|
| **Product & Pedagogy** | 8.0 | **7.0 / 10** | `SC-02` (absent map = safety), `SC-06` (identical PASS names), `SC-09` (waiting-list fallacy), `SC-11` (kit erase gap), `SC-14` (silent draft revert). *(Note: `SC-01`, `SC-03`, `SC-04` already fixed.)* |
| **Security (AppSec & CI/CD)** | 7.5 | **7.5 / 10** | Codex did not perform AppSec/pentest; our Dec 21 findings stand (`api.py`, proxy headers, `/api/e`, `/api/compare`, CI SHA pins). |
| **Privacy (RGPD/CNIL) & Legal** | 7.5 | **7.0 / 10** | `SC-10` (print leaking academy/average), `SC-11` (`legal.py:177` false erase-all promise), `SC-12` (1 visitor × 3 days passes `k=3`). *(Note: `SC-20` already fixed.)* |
| **Data Science & Methodology** | 7.4 | **6.5 / 10** | `SC-07` (58.5% vs 98.5% coverage spread hidden by pooling), `SC-08` (`autres` inheriting `paire:` stability), `SC-23` (40 timeouts passing `verify_ground_truth.py`). |
| **Growth, SEO & Positioning** | 6.8 | **6.3 / 10** | `SC-06` (1,991 duplicate SEO titles), `SC-19` (300% funnel conversion bug in `stats.js`), plus empty `/` `<main>` and dropped `parcoursup.gouv.fr` clicks. |
| **UX & Accessibility** | 6.5 | **6.0 / 10** | `SC-13` (10 unguarded async views), `SC-15` (`.dd-panel label` breaking `[hidden]`), `SC-16` (missing history table & repeated `Retirer`), `SC-17` (18px map pins). |
| **Engineering & Architecture** | 5.5 | **5.5 / 10** | `SC-13` reinforces the monolith/state-management risk in `app.js`. |
| **Performance & Reliability** | 5.0 | **4.5 / 10** | `SC-22` (green monitor accepting stale/empty payloads), `SC-23` (timeouts passing), `SC-24` (`charge.py` using `GET` instead of `POST`, unproven Vercel peak). |
| **Weighted Overall** | **6.8** | **6.2 / 10** | **High-trust mission; needs targeted hardening before Jan 18 freeze & school pilots.** |

---

## 3. Exact `HEAD` (`9e57bfc`) Verification of All 24 Codex Findings

| ID | Codex Priority | Status at `HEAD` (`9e57bfc`) | Verified Evidence in Current Code |
|---|---|---|---|
| **SC-01** | Hold | **ALREADY FIXED** | [`app.js`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/static/app.js#L7655-L7661) now checks `if (!store.get("profile", null))` before computing zones. |
| **SC-02** | Hold | **STILL OPEN** | [`voeux.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/voeux.py#L189-L191) & [`planb.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/planb.py#L45-L48) still count/suggest codes absent from `core.cartographie`. |
| **SC-03** | Hold | **ALREADY FIXED** | [`journey.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/journey.py#L1048-L1057) only sets `non_ouvert` when `bg_prop_latest == 0` too; otherwise `rare_bg`. *(Minor copy leftover at `app.js:7191`.)* |
| **SC-04** | Hold | **ALREADY FIXED** | [`app.js`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/static/app.js#L10235-L10242) `viewListe` now renders `zoneBadgeOf`, `fiabiliteOf`, `smallCohortBadge`, and `upZonesHtml`. |
| **SC-05** | High | **STILL OPEN** | [`voeux.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/voeux.py#L22-L44) & [`app.js`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/static/app.js#L531) still cap at 10 codes; `shareLink` (`10155`) excludes `voeuxApp`. *(Caught by both audits.)* |
| **SC-06** | High | **STILL OPEN** | [`api.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/api.py#L1074-L1077), [`app.js`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/static/app.js#L6566-L6569), [`seo.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/seo.py#L368-L374) still omit option/campus/code on identical-name programmes. |
| **SC-07** | High | **STILL OPEN** | [`calibration.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/calibration.py#L146-L194) still stratifies only by `size_bucket`, pooling all 4 mention bands (58.5% vs 98.5%). |
| **SC-08** | High | **STILL OPEN** | [`calibration.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/calibration.py#L228-L236) maps `"autres"` to `"paire:"` confirmation rates (`513-514`). |
| **SC-09** | High | **STILL OPEN** | [`app.js`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/static/app.js#L6295-L6302) still prints `"les listes d'attente bougent peu"` when early-offer share > 90%. |
| **SC-10** | High | **PARTIALLY FIXED** | `#/une-page` hides average by default, **but** still prints `academie`/bac/spé (`app.js:10083`), and `Ctrl+P` on `#/voeux` (`app.js:7666`) still prints exact average & academy. |
| **SC-11** | Hold | **PARTIALLY FIXED** | `decouvrir` kit mentions `Ordinateur partagé`, **but** still opt-in, missing in `voeux`/`confirmer` (`app.js:10480-10505`), and `"Effacer mon profil"` leaves `voeux`/`projet` intact while [`legal.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/legal.py#L177) says `"Vous pouvez tout effacer"`. |
| **SC-12** | High | **PARTIALLY FIXED** | Retention cut 400d → 62d & notice updated (`legal.py:194-197`), **but** 1 visitor × 3 days still passes `k=3` (`analytics.py:826-827`) and singleton free-text stays 62d. |
| **SC-13** | High | **PARTIALLY FIXED** | `viewFormation`/`viewVoeux`/`viewProjet` guarded, **but 10 async views** (`viewCompare`, `viewEvolution`, `viewObservatoire`, `viewDiplome`, etc.) still overwrite `$view` without a `routeSeq` guard. |
| **SC-14** | High | **STILL OPEN** | `store.set` ([`app.js`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/static/app.js#L6668)) swallows quota errors; counter updates anyway (`1391-1398`); 20k cap silently truncates; delete has no undo. |
| **SC-15** | High | **PARTIALLY FIXED** | Paid-school opt-out copy fixed, **but** `.dd-panel label { display: flex }` ([`style.css`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/static/style.css#L900)) still overrides `[hidden]` on mention filter (`app.js:3366`). |
| **SC-16** | High | **STILL OPEN** | Compare SVG chart lacks year-by-programme table (`app.js:6573`), repeated `"Retirer"` buttons (`6569,7712`), tabs lack roving `tabindex` (`4001-4088`). |
| **SC-17** | Medium | **PARTIALLY FIXED** | `.cal-passe` contrast fixed (5.27:1) & zoom 44px, **but** map pins are `18×18` (`app.js:3506`) & attribution links unsized (`style.css:741`). |
| **SC-18** | Medium | **STILL OPEN** | [`jpo.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/jpo.py#L677-L680) drops scrape timeouts/errors; [`app.js`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/static/app.js#L4961) labels them `"n'en ont pas encore annoncé"`. |
| **SC-19** | High | **STILL OPEN** | [`analytics.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/analytics.py#L820-L822) + [`stats.js`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/static/stats.js#L185-L190) divide independent stage counts, allowing >100% conversion. |
| **SC-20** | Medium | **ALREADY FIXED** | [`contact.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/contact.py#L40-L44), [`legal.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/legal.py#L101), [`app.js`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/suptracker/static/app.js#L10725) all aligned on 6 months / 183 days. |
| **SC-21** | Medium | **PARTIALLY FIXED** | `KIT_VIGILANCE` mentions hors-terminale, **but** printable `kit-sheet` (`app.js:10565-10572`) still centers on `"vœu de sécurité solide"`. |
| **SC-22** | High | **STILL OPEN** | [`monitor.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/scripts/monitor.py#L75-L125) passes on stale commit, empty `{}` JSON, missing telemetry, and skips if `SUPTRACKER_URL` unset. |
| **SC-23** | High | **STILL OPEN** | [`verify_ground_truth.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/scripts/verify_ground_truth.py#L190-L335) returns `PASS` on 40 timeouts (`not_evaluable`); [`git_push_retry.sh`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/scripts/git_push_retry.sh#L16-L25) rebases without re-hashing inputs. |
| **SC-24** | High | **STILL OPEN** | [`charge.py`](file:///home/antigravity/noureddine-hajji/noureddine-hajji/suptracker/scripts/charge.py#L70-L126) uses `GET` for lists instead of `POST` and only runs single-process local `uvicorn`. |

---

## 4. Updated Prioritized PR Plan (Merged & Deduplicated)

### Wave 0 — Immediate Rollout Holds & Active Breakages (Do First, Before Jan 10)
1. **PR 1 — Unify `suptracker-data.yml` harvest fingerprint + fix `verify_ground_truth.py` / `git_push_retry.sh` (`P0-1` + `SC-23`):** Stop silent warehouse discards, fail/warn on all-timeout live checks, and verify input hash hasn't drifted on rebase.
2. **PR 2 — Decouple 11 Robustesse shadow modules from `build.py` (`P0-5`):** Pull Vercel bundle well below 200 MB and cut CI load.
3. **PR 3 — Require active-cycle map presence for safety count & Plan B (`SC-02` Hold):** Absent-from-map codes stay readable but never complete `securite_sure`/`securite_large` and are filtered out of `planb.py`/`completer`.
4. **PR 4 — Safe-by-default classroom `/kit` & real "Effacer toutes mes données" (`SC-11` Hold + `SC-21`):** Auto-enable temporary session for `/kit` (all 4 sessions), add an explicit "Tout effacer" action (profile + vœux + drafts + basket) alongside "Effacer mon profil", and add a hors-terminale branch to the printable `kit-sheet`.
5. **PR 5 — Reconcile `DATA-LICENSE.md` & mask nominative personal contacts in open-data DuckDB (`P0-8` Hold):** Keep institutional contacts; mask individual nominative emails/mobiles in public release exports.

### Wave 1 — High-Impact Pre-Freeze Fixes (Before Jan 18, 2027)
6. **PR 6 — Statistical integrity: `classify_zone` access-rate CI + `calibration.py` by-mention coverage + drop `autres` from `paire:` stability (`P0-2` + `SC-07` + `SC-08` + `SC-09`):** Propagate Wilson CI on `taux`, stratify calibration by mention band, suppress `paire:` confirmation on `"autres"`, and fix the >90% early-offer waiting-list claim in `app.js:6295`.
7. **PR 7 — Disambiguate identical programme names in Comparator, API & SEO titles (`SC-06`):** Include `detail_forma`/campus/`cod_aff_form` in `/api/compare`, `viewCompare`, chart legends, `Retirer` buttons (`SC-16`), and `seo.py:formation_title`.
8. **PR 8 — Raise `Mes vœux` cap to 30 (*sous-vœux*) & include `voeuxApp` clarity in share links (`SC-05` / `P0-4`)**.
9. **PR 9 — Bulletproof *Projet de formation motivé* drafts (`P0-3` + `SC-14`):** Check `store.set` return value, surface quota failure with copy/download `.txt`, disclose 20k cap, add undo on delete, and add `beforeunload` in shared mode.
10. **PR 10 — Fix frontend bugs: `routeSeq` guard on remaining 10 async views (`SC-13`), `[hidden]` CSS fix in `.dd-panel` (`SC-15`), and `Ctrl+P` / `#/une-page` print privacy (`SC-10`)**.
11. **PR 11 — API security & reliability (`P1-Sec` + `P1-SRE`):** `SEC.cross_site()` on `/api/e`, `garde.Memo` + slim `/api/compare`, `run_in_threadpool` for Upstash, `AbortController` 12s timeout + Retry in `apiFetch`, `@lru_cache` on `_shell()`.
12. **PR 12 — Fix analytics accuracy (`P0-11` + `SC-19` + `SC-12`):** Track `parcoursup.gouv.fr`, stop dividing independent stage counts (>100% funnel bug) in `stats.js`, sync `ROUTE_LABEL`, add non-PII action counts, and drop arbitrary free-text search storage in favor of catalogue categories.
13. **PR 13 — Harden `monitor.py` & June 2 coverage (`SC-22` + `P1-Obs`):** Validate expected commit + non-empty JSON payloads, fail loudly when `SUPTRACKER_URL` is unset, extend hourly monitoring through May 25–Jul 15, and wire external 5-min `/readyz` probe.
14. **PR 14 — Unlock SEO on `/` & top seasonal pages (`P0-9` + `P0-10`):** SSR homepage hero + trust strip + hub links and SSR `/calendrier`, `/portes-ouvertes`, `/accompagner`, `/premiere`, `/apres-juin`.

### Wave 2 & 3 — Peak Resilience & Post-Freeze Structural Refactors
15. **PR 15 — Realistic peak load test & hosting upgrade (`SC-24` + `P0-7`):** Fix `charge.py` to use `POST` for lists, run staging peak test, offload `/static/*` from Python with `?v=` immutable caching, CDN-cache `/api/search`, and upgrade off Vercel Hobby.
16. **PR 16 — JPO scrape-failure honesty (`SC-18`), mobile Web Share API (`P1-Growth`), & CI/RGPD polish (`P1-Sec`).**
17. **PR 17–21 — Post-freeze (Spring 2027):** Split/minify `app.js` via `esbuild`, paginate server-side search/map, simplify `Mon profil`/`Mes vœux`/Robustesse UX, finish a11y (history table, roving `tabindex`, WCAG 1.4.13 tooltips, 44px map targets `SC-16`/`SC-17`), split `api.py`, and launch `/academie/*` SEO.
