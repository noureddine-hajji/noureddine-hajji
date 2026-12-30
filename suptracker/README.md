# SupCompass: longitudinal Parcoursup analytics, 2022–2025

*(Formerly SupTracker. The Python package, folder and environment variables keep the technical name `suptracker`.)*

This is an analytical web app built on the official SIES / MESR open data for the last four completed
Parcoursup campaigns: **2022, 2023, 2024 and 2025**. It has three layers:

1. A **DuckDB / Parquet pipeline** that ingests the raw SIES exports and harmonises their schemas.
2. A **longitudinal crosswalk** that links each formation across campaigns, with an explicit confidence flag.
3. **Statistical safeguards** enforced in the data model, the API and the UI.

```
suptracker/
  suptracker/config.py       dataset registry (ODS ids, years, thresholds)
  suptracker/ingest.py       ODS v2.1 Parquet export download + manifest (sha256, rows)
  suptracker/schema.py       canonical schema, alias table, funnel stage of every field
  suptracker/harmonize.py    raw → core.formation_year / core.specialites / core.cartographie
  suptracker/crosswalk.py    entity resolution + continuity report
  suptracker/indicators.py   within-filière peer quantiles
  suptracker/build.py        orchestrator (atomic warehouse swap)
  suptracker/api.py          the server's front door (FastAPI + static SPA, suptracker/static/); its code is in suptracker/api_*.py
  scripts/verify_ground_truth.py   accounting-identity & fidelity verification suite
  tests/                     pytest suite on a SYNTHETIC fixture (tests/synthetic.py)
```

## Run

```bash
cd suptracker
pip install -r requirements-pipeline.txt
python -m suptracker.ingest            # downloads data/raw/*.parquet from data.enseignementsup-recherche.gouv.fr
python -m suptracker.build             # builds data/suptracker.duckdb
python scripts/verify_ground_truth.py --live 25 --strict   # writes data/verification/verification.{md,json}
uvicorn suptracker.api:app             # http://127.0.0.1:8000
```

## Deploy on Vercel (serverless)

On Vercel the app runs as a read-only serverless function, so it cannot download or build data at
start-up. The data is built ahead of time instead:

1. **Build the data on GitHub.** The workflow `.github/workflows/suptracker-data.yml` runs on a GitHub
   runner, which can reach SIES. It ingests, builds and verifies the data, then commits
   `suptracker/data/suptracker.duckdb` and `suptracker/data/verification/`. It runs monthly; to run it
   by hand, go to **Actions → suptracker-data → Run workflow**.
2. **Create the Vercel project.** Import the repo with these settings:
   - Root Directory: `suptracker`
   - Application Preset: **FastAPI**
   - Build and Output Settings: leave as is
   - Environment Variables: none needed

   Vercel installs the slim runtime declared in `pyproject.toml` (duckdb, fastapi, uvicorn), and
   `[tool.vercel] entrypoint = "suptracker.api:app"` tells it which app to serve.
3. **Redeploys are automatic.** Every data commit on `main` triggers one. Until the first data commit
   exists, the site loads but the API answers 503.

`requirements.txt` holds only the serving runtime, to fit Vercel's 250 MB function limit. The pipeline
and tests use `requirements-pipeline.txt`. duckdb is pinned exactly (`2.0.0`) because the warehouse
file must be read by the same version that wrote it.

### Pinned libraries (`scripts/versions.py`, workflow `suptracker-versions`)

On 4 December 2026 `opentelemetry-api` 1.46.0 came out in the afternoon and a fresh Vercel build answered every request with a
500: FastAPI 0.165's built-in telemetry calls a function whose signature changed, and `requirements.txt` only bounded FastAPI
from below. Since then **`requirements.txt` and `pyproject.toml` pin every library the server installs, exactly, with the same
list** (15 pins: duckdb, fastapi, uvicorn and what they install on Python 3.12). A Vercel build therefore installs what the
test suite ran (CI installs `requirements-pipeline.txt`, which starts with `-r requirements.txt`).

A pin moves only in a pull request, whose full suite then runs on the new version. To know which updates are safe, the
weekly workflow `suptracker-versions` (Monday 05:17 UTC, or by hand) installs the LATEST version of every pinned library
(`python scripts/versions.py --names`; duckdb stays exact because of the warehouse) in a fresh environment, then asks the app
every parameter-less GET route on the committed warehouse (`python scripts/versions.py --smoke`: none may answer 500, the key
pages must answer 200 with a body). It never changes a pin and never commits:
- if the site would break, it opens (or comments) the issue « Bibliothèques : une mise à jour casserait le site », which
  GitHub e-mails to you; it closes it when the latest versions work again;
- if the site answers and newer versions exist, the issue « Bibliothèques : mises à jour testées » lists them. Ask Claude to
  update the pins; the pull request's suite checks them before the merge.

Red team `scripts/redteam_versions.py` (VS1-VS7): exact and identical pins in both files, a closed set installed at its pins,
the smoke catches a seeded break (a route raising, a 500, a key page in 404), the workflow's triggers, permissions and issues,
and a mutation test (15 seeded bugs).

## Deploy with Docker (Render, Fly.io, VPS)

The app is one container: FastAPI + DuckDB, with a persistent volume at `/data`.

```bash
docker build -t suptracker-sies .                          # or: --build-arg PREBUILD=1 to bake data in
docker run -p 8000:8000 -v suptracker-data:/data suptracker-sies
```

- **First start:** if `/data/suptracker.duckdb` is missing, the entrypoint serves right away and then
  downloads the SIES exports and builds the warehouse in the background (a few minutes). During that
  time, `/healthz` returns 200 with `ready: false`, while `/readyz` and the API return 503. The build
  swaps the finished warehouse in atomically. The verification report is written to
  `/data/verification/verification.md` (shown on the data-quality page).
- **Hosting:** `render.yaml` (at the repo root) is a ready Render blueprint (web service, Docker, 2 GB disk at `/data`).
  Fly.io, Railway, Cloud Run or a VPS work the same way: build the Dockerfile, mount a volume at
  `/data`, and set `$PORT` if the platform requires it.
- **Environment variables:**

  | variable | default | purpose |
  |---|---|---|
  | `PORT` | `8000` | port the app listens on |
  | `SUPTRACKER_DATA` | `/data` | data directory |
  | `SUPTRACKER_DB` | `$SUPTRACKER_DATA/suptracker.duckdb` | warehouse path |
  | `SUPTRACKER_AUTOBUILD` | `1` | build the warehouse on first start; `0` to turn off |
  | `SIES_ODS_BASE` | SIES v2.1 API | API base URL |

- **Base image:** if Docker Hub rate-limits your builder, pass
  `--build-arg BASE_IMAGE=mirror.gcr.io/library/python:3.12-slim`.
- **Refreshing data:** run `make refresh` (or `python -m suptracker.ingest --force && python -m suptracker.build`)
  inside the container, then restart it. The running process keeps its connection to the previous
  warehouse until it restarts.
- **Network:** the host that builds the data must be able to reach `data.enseignementsup-recherche.gouv.fr`.

## Search (`suptracker/search.py`)

Students type what they would say out loud: *prépa HEC Lyon*, *BTS NDRC*, *IUT informatique
Toulouse*, *sciences po*, *infirmière Bordeaux*, *kiné*. The engine is an in-memory index over the
latest campaign of every lineage (16k documents, 67 MB). It is built once per warehouse and warmed
in the background when the app loads.

- **Normalisation**, applied to documents and queries alike:
  - accents, case and full-width characters are folded;
  - dotted acronyms are collapsed ("I.U.T" → "iut");
  - "St" and "Ste" become "Saint" and "Sainte";
  - plurals and "-ière" feminines are stemmed.
- **Acronym tags.** About 90 student phrasings (NDRC, GEA, MPSI, hypokhâgne, sciences po, école
  d'ingé, …) map to tags that programmes carry deterministically from their official labels. A few
  English queries (law, nursing, engineering school, …) work too.
- **Place detection.**
  - The longest town, département, académie or region name in the query becomes a filter. Formations
    in the named town rank above the rest of the académie.
  - A single word is only taken as a place if it names more locations than it appears in programme
    labels, so discipline words are never mistaken for places.
  - A word such as "clermont" or "aix" covers every place it names.
- **Ranking.**
  - Weights by field: tag > discipline > establishment > place > complement > broad family.
  - Words are weighted by IDF.
  - Matching tries exact, then prefix, then one or two typos.
  - A programme whose own label contains the word the student typed outranks one that only carries
    the tag ("Parcours Kinésithérapie" before any L.AS).
  - Ties break on the latest campaign, then the student's académie if their profile has one, then a
    deterministic hash. **Never on selectivity, size or name**: alphabetical order would favour "A…"
    establishments, and capacity order favoured large, accessible programmes (Spearman −0.46 against
    access rate, found by the red team).
- **Honest fallbacks.**
  - If no programme matches every word, the least informative free word is dropped and the results are
    flagged *partiels*. Recognised concepts are never dropped first.
  - If most of the query is unknown, the engine returns nothing rather than guessing.
  - Professions with no Parcoursup programme of their own (médecine, kiné, sage-femme, véto) return the
    access programmes with an explanatory note.
- **Disjunctive facets.** Each filter is counted with the other active filters applied, so every
  count shown is exactly what clicking it returns.

### Measured quality (real 2022–2025 warehouse)

A query passes when at least 4 of its top 5 results are relevant, or, when fewer than 5 relevant
formations exist, when all of them come first.

| Set | Queries | Previous search | New search | New, first blind run |
|---|---|---|---|---|
| Gold (`scripts/eval_search.py`) | 46 | 34.8%, 15 empty | **100%**, 0 empty | – (used for tuning) |
| Holdout 1 (`scripts/holdout_search.py`) | 30 | 63.3%, 4 empty | **100%** | 93.3% |
| Holdout 2, harder phrasings (`scripts/holdout2_search.py`) | 20 | 60.0%, 4 empty | **100%** | 90.0% |

Latency in-process: p50 about 3–6 ms, p95 under 15 ms; through the API, about 16 ms median.

**Red team** (`scripts/redteam_search.py`), 13/13 pass:

| # | Attack | Criterion |
|---|---|---|
| R1 | Hostile, malformed and huge inputs | No crash, under 250 ms |
| R2 | Junk words | No confident results |
| R3 | Stop-words only | Nothing returned |
| R4 | SQL, wildcard and regex shapes | Inert |
| R5 | 10 normalisation equivalences | Same top results |
| R6 | 23 discipline words | Never taken as places |
| R7 | Filters, including combined | Exact counts |
| R8 | Pagination | Disjoint and deterministic |
| R9 | Health professions | Access programmes, with a note |
| R10 | Junk next to a real word | Junk dropped and flagged |
| R11 | Ranking vs access rate | \|Spearman\| < 0.3 |
| R12 | Load (1,000 random queries) | p95 under 60 ms |
| R13 | Every echoed string in the UI | Escaped (mutation-tested: removing an `esc()` makes it fail) |

`tests/test_search.py` runs the gold set, both holdouts and the red team against the committed
warehouse on every push.

## Which version is live?

- **Footer.** It shows the deployed commit (`VERCEL_GIT_COMMIT_SHA` on Vercel, `SUPTRACKER_COMMIT` in Docker), or the front-end fingerprint when no commit is known.
- **`GET /api/version`.** It returns the commit, the branch, the environment, the asset fingerprint and the list of shipped features. It is never cached.
- **Assets.** `app.js`, `stats.js` and `style.css` are referenced with a content fingerprint (`?v=…`), and the page itself is served `no-cache`. So a browser never keeps an old front-end after a deployment.
- **CI guard.** `tests/test_release.py` fails if any shipped feature loses its entry point in the front-end.

**If the site looks out of date**, compare the footer or `/api/version` with the latest commit of `main`. If they differ, open Vercel → Deployments: the Production deployment must come from branch `main`. Then redeploy it, or promote the latest `main` deployment.

## Audience measurement & dashboard (`#/stats`)

First-party, privacy-first measurement (`suptracker/analytics.py`). It answers: who comes, from where,
what students search, what they **do not find**, which pages help them, and whether the app breaks.

**What is measured.** Page views by section, distinct visitors, searches (with the masked query),
searches with no result, formations consulted, clicks to the official Parcoursup fiche, use of
"Mon parcours", 👍/👎 feedback with a closed list of reasons, device class, traffic source, and JS
and server errors.

**What is never stored.** No cookie, no identifier, no IP address, no user agent and no free text
other than the search query. A visitor is a daily pseudonym, HMAC(salt, day | IP | browser), that
rotates every day, so the unit is the *visitor-day*. Only aggregated daily counters are kept (400
days). Queries are folded, and emails, URLs and digit runs are masked. A fiche appears on
the dashboard only once **k = 3** distinct visitor-days produced it, a query only once 3 distinct visitors typed it on one same day. Do-Not-Track and GPC are
honoured, and bots are filtered.

**Dashboard.**
- Insights in plain language, each with an action.
- Six KPIs with deltas against the previous period. Counts use an exact-test approximation and
  rates a two-proportion z-test, with a **Holm correction** so noise is not reported as a change.
  Rates carry Wilson 95 % intervals.
- Daily small multiples over the Parcoursup calendar, with crosshair, keyboard reading and a table
  view.
- The student funnel: visit → search → fiche → click to Parcoursup.
- Satisfaction per page with intervals, and feedback reasons.
- The "not found" queries, each linking to its reproduction: they are the next gold-set cases for
  the search engine.
- Top formations, sources and devices.
- A measurement-quality panel, and CSV export.

### Set it up on Vercel (5 minutes)

1. **Storage.** In the Vercel project, go to **Storage** → **Create** → **Upstash for Redis** (free
   tier) and connect it to the project. It injects `KV_REST_API_URL` and `KV_REST_API_TOKEN`
   (`UPSTASH_REDIS_REST_URL`/`_TOKEN` work too). Without it, the counters go to `/tmp`, which is wiped
   on every cold start, and the dashboard says so.
2. **Environment variables** (Settings → Environment Variables):
   - `SUPTRACKER_STATS_TOKEN`: a long random value, at least 16 characters. It opens `#/stats`. Without
     it, the dashboard is disabled.
   - `SUPTRACKER_ANALYTICS_SALT`: another long random value, kept secret. Without it, a visitor can
     be counted once per server instance.
   - Optional: `SUPTRACKER_ANALYTICS=off` disables all measurement.
3. **Redeploy.** Then open `https://<your-site>/#/stats` and paste the token. It stays in the tab
   only (sessionStorage).

Generate the secrets with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

**Docker / local.** Counters go to a SQLite file under the data directory (`$SUPTRACKER_DATA/analytics`, i.e. the `/data` volume in Docker), or `SUPTRACKER_ANALYTICS_DIR`.
`make demo-stats` seeds 90 invented days into `/tmp/st-demo` and serves the dashboard with the
token `demo-token-0123456789`.

**Our own checks are not visitors (28 December 2026).** From 30 November to 27 December 2026, the browser that checked each Vercel
preview (`scripts/apercu.py`) kept a phone's name and was counted: replayed on a test server, one preview is one visitor, nine page views and
about 230 commands. The live store is most likely the previews' too (its curves follow them; not read on Vercel itself). With 844 previews
from 1 to 27 December, about 196,000 of that month's 328,000 commands, **the audience figures of December 2026 are inflated: do not
quote them**. A preview now counts nothing (`analytics.enabled`), and the check says it is a robot. The daily purge of
the typed words runs once for all the server's instances (it was read again by each new one: about 55 commands each time).

### Red team (`scripts/redteam_analytics.py`, run in CI by `tests/test_analytics.py`)

| # | Attack or promise | Result |
|---|---|---|
| R1–R3 | Oversized, malformed, out-of-list or extra-field payloads | 413/422, only an `invalid` counter |
| R4 | PII in queries (email, phone, address, URL), IP and UA | nothing stored (full store dump scanned) |
| R5–R6 | Do-Not-Track / GPC; bots, curl, headless browsers | nothing recorded but a counter |
| R7 | Counter inflation by one client | daily budget per pseudonym |
| R8 | Revealing a rare query by repeating it | k-anonymity counts *distinct* visitors |
| R9 | Dashboard access | 503 without a strong token, 401 otherwise, token never in URL, `no-store` |
| R10–R11 | Cardinality floods (queries, spoofed referrers) | capped per day / closed list of sources |
| R12 | Store down | the app keeps answering (fail-open); dashboard 502 |
| R13–R14 | Pseudonym linkability; ballot stuffing | rotates daily; one vote per page and day |
| R15 | Stored XSS through queries | every stored text is escaped (static check plus mutation test) |
| R16 | Latency overhead on `/api/search` | about +3 ms (median of interleaved pairs) |
| R17 | Redis (Upstash, Lua) path vs SQLite path | identical dashboards (fakeredis + lupa) |
| R18–R20 | Statistics (Wilson, z-test, Holm); empty period; side-effect-free reads | pass |
| R21 | No proxy header (direct uvicorn, Docker) | visitors told apart by socket address, which a client cannot forge |
| R22 | Outbound click with no recorded view (past midnight, lost beacon) | funnel stays nested, rates stay in [0, 1] |
| R27 | Commands billed by the store (Upstash bills each command of the script) | an ordinary visit: 116 instead of 165, same data and expiries as the long form of the script (random events, 8 mutants) |

## Offer timing and offer options (A2, A4)

**When do offers arrive? (fiche → "Quand arrivent les propositions ?")**
- **What is shown.** The official SIES shares `pct_acc_debutpp`, `pct_acc_datebac` and `pct_acc_finpp`, shown as they are. They are the share of admits who had their offer at the opening of the main phase, before the baccalauréat results, and before the end of the main phase.
- **How the shares behave.** They are cumulative. Verified on the real 2022–2025 data:
  - 0 non-monotonic rows out of 55,844;
  - every row is consistent with `acc_tot` as the denominator (all admits, complementary phase included).

  The last segment of the bar is therefore "after the main phase".
- **What the student reads.** A 4-year table and a plain sentence: "not having an offer on day one is not a refusal: X % of the admits got theirs later". A low-n warning appears below 10 admits.

**Options ("Bon à savoir", search filters, comparator)**
- **Source.** The latest Parcoursup cartographie listing, decoded from the `int` and `amg` fields: internat (girls and boys / girls / boys), teaching fully or partly at a distance, and arrangements for high-level athletes or artists. The listing session is shown with each item.
- **Phrasing.** "avec internat" in a query becomes the internat filter.
- **Facets.** Option counts are exact: each one is what a click returns, whatever else is active.
- **Not offered: apprenticeship.**
  - **Why.** The SIES statistics stopped listing apprenticeship programmes after 2022: 302, then 12, 5 and 3 in 2025, against about 16,700 in the cartographie. A filter would wrongly suggest that almost none exist.
  - **Instead.** A query mentioning apprenticeship or alternance gets a note that points to Parcoursup's own filter.
  - **What stays.** The badge remains on the few fiches concerned, also read from the SIES label.
  - **A word is not a contract (owner, 27 December 2026).** « Parcours Education et apprentissages à l'école primaire » (42866) and
    « Biologie en apprentissage par problème » (31728) carried the badge wrongly. The label no longer counts when the word is plural
    or followed by « par » (`harmonize.label_apprentissage`, O21). It reaches the site with the data rebuild that follows the merge.
- **Not claimed: disability support.** The data has no such field (`amg` covers distance teaching and sport or art arrangements only). The methodology points to the référent handicap listed on each Parcoursup fiche.

**Red team (`scripts/redteam_offer.py`, 21 checks, run in CI by `tests/test_offer.py`).** It covers:
- closed domains;
- parity between the SQL decoder and its Python twin;
- cumulative and bounded timing;
- shares consistent with counts;
- latest listing wins;
- coverage (14,250 of 14,252);
- plausibility (internat: CPGE 78 % vs licence 0 %);
- exact facets in 3 filter contexts;
- filters that never reorder results and combine as AND;
- hostile options refused;
- compatibility with older warehouses;
- no raw or unescaped text;
- no reading as a chance of admission;
- no disability claim;
- no misleading filter;
- student phrasing.

O19 suppresses timing for the 617 zero-admit rows that SIES still publishes with 0 % shares. O20 checks that every surface (fiche, search, comparator) receives the options. A mutation test seeded 5 bugs in the search filters (apprenticeship filter back, wrong facet count, missing "filles", reordering, an "internat" query losing its filter). All 5 were caught.

## Mention among bac-général admits (A3, "Mon parcours")

**The problem.** A bac-général student was placed among *all* néo-bacheliers admitted, because SIES publishes the mention ladder for all series combined.

**What SIES publishes, and what it does not.** It never publishes the mention × series table. It publishes only its margins:
- the all-series ladder, from sans mention to TBF, plus "mention not reported";
- how many admits of each series hold *a* mention: `acc_bg_mention`, `acc_bt_mention` and `acc_bp_mention`.

**Partial identification.** The bac-général share is therefore partially identified, and `journey.bg_cdf_bounds` gives its sharp bounds. Let K be the number of bac-général admits with the student's mention or lower:

    max(0, p − U) + max(0, A − om)  ≤  K  ≤  p + min(A, gm)

where:
- p is the number of bac-général admits without a mention;
- U is the number of admits whose mention is not reported;
- A is the number of admits, all series, whose mention runs from AB up to the student's;
- om is the number of admits of the other series holding a mention;
- gm is the number of bac-général admits holding a mention.

**Rules for pooling and consistency.**
- **Pooling.** Bounds are computed **campaign by campaign** and their ends are added. Pooling the margins first would drop each campaign's own constraints; this was found in review. In the random-table red team (M12), the per-campaign intervals are strictly tighter in 11,749 cases and never wider.
- **Consistency.** A campaign whose margins contradict each other is left out, with its admits. Both halves are checked: admits holding a mention, and admits without one.

**What changes for the student.**
- **Display.** "Mon parcours" shows the interval, which collapses to an exact value for cohorts that are all bac général. Each end is widened by Wilson 95 % sampling error.
- **Zone.** The zone uses the all-series share projected into the interval, that is, the closest value consistent with the data. It is flagged *incertain* if any value inside the widened interval would change it.
- **Small cohorts.** Below 10 pooled bac-général admits, the all-series view is kept and labelled as such.

**On real 2022–2025 data, about 27,300 formation × mention readings:**
- the old all-series share was *incompatible* with the bac-général bounds in 30.6 % of them;
- 524 zones change;
- the median interval width is 0.9 point, and 63 % of intervals are at most 5 points wide.

**Red team (`scripts/redteam_mentions.py`, 12 checks, run in CI by `tests/test_mentions.py`):**
- **Validity.** The bounds held on all 30,000 random tables.
- **Sharpness.** Brute force over every consistent table reaches both bounds, on 400 small tables.
- **Degenerate and inconsistent cases.** They are handled, including inconsistent no-mention margins (found in review).
- **Pooling.** Pooled bounds equal the per-campaign reference, and are never wider than pooling the margins (found in review).
- **Zones.** A zone marked certain holds over its whole interval.
- **Monotonicity.** A better mention never ranks lower.
- **Real-data premises.**
  - The by-series mention identity holds on 55,844 of 55,844 rows.
  - `pct_bg_mention` is over `acc_neobac`, not `acc_bg`. This red-team finding corrected a wrong label, and the fixture, which had the same mistake.
- **Display and method.** The interval display and the methodology text are checked.
- **Mutation test.** Four seeded bugs were all caught. A fifth "bug" proved to be an equivalent mutant: a redundant constraint, now removed.
- **Reference persona.** `verify_persona.py` also checks that each zone matches the rules, that the position used lies inside its bounds, and that the margin contains the bounds.

## Plan B: the same programme elsewhere, more accessible (formation page)

Each formation page shows, for the student's profile (series, specialties for bac général, mention, académie, stored with "Mon parcours"), up to 6 formations of the **same detailed programme** that are more accessible for that profile. The engine is the "Mon parcours" one (`journey.stage2`); `suptracker/planb.py` adds the selection rules.

**What counts as more accessible.** A suggestion qualifies in one of two ways:
- it is in a **strictly better zone**, and not uncertain;
- or it is in a zone at least as good, with access **at least 15 points higher** and a mention position that is not worse.

**What is never suggested.**
- **Unreliable readings.** Formations that are closed to the series, fragile or tiny (fewer than 20 series candidates or fewer than 10 admits), or unreadable.
- **The same applicant pool.** Schools of the same concours commun, since they share one pool of candidates.
- **No proposal in 2026 to the student's type of bac** (owner, 27 December 2026). The fiche of the newest campaign says that none of the
  candidates of that bac received one (`profil_officiel.sans_proposition`). Such a formation could be offered to a student whose target is
  « Hors profil », because « Vœu ambitieux » is a better zone: ID 2037 for a bac techno, ID 10456 for a bac pro, for example. It stays in the search and
  on its own page, with that zero. A formation whose fiche gives no count is not concerned.
- **More than 2 per establishment.**
- **Fee-charging private institutions, by default.** "Privé enseignement supérieur" and "privé hors contrat" may charge substantial fees, so they appear only if the student ticks a box, then flagged *frais possibles*. The number hidden is shown. Public and "privé sous contrat d'association" are always eligible.

**Order.** The nearest to the target first (haversine on the formation coordinates; owner, 18 December 2026).

**Already accessible.** A target that is already a safe choice gets no plan B, and the page says so.

**Libellés.** `search.clean_complement` stripped nothing when the establishment name itself contains " - " (for example, "Université Lumière - Lyon 2"). This was found while building Plan B and is fixed for search too. Plan B also shows `detail_forma`, which is often the only thing that tells two parcours of one programme apart.

**Red team (`scripts/redteam_planb.py`, run in CI by `tests/test_planb.py`).** It covers:
- independent re-derivation from "Mon parcours" that each suggestion is more accessible;
- same programme;
- no unreadable formation;
- no fee-charging private institution by default, with an exact hidden count;
- never the target or its concours pool, and at most 2 per establishment;
- académie-then-distance order, and determinism;
- safe targets get no plan B;
- API validation;
- no promise wording, and escaping;
- the libellé fix;
- latency;
- usefulness on selective targets;
- no navigation race: a late answer never fills or rebinds another formation's card (found in review).

### "Voir un plan B" in "Mon parcours"

In the positioning table of "Mon parcours", every **ambitious** or **hors profil** row has a *Voir un plan B* button. Rows that are already *cible* or *sécurité* have none, since a plan B is only useful for a hard target.

- **Where it opens.** The plan B opens under the row. It stays pinned to the visible part of the wide table, so it reads on a phone without scrolling sideways. A second click closes it.
- **Profile.** It uses the profile shown on the page, with the series validated, not a stored copy.
- **Pinning.** Each suggestion can be pinned to the simulated wish list directly, and the list audit updates in place.
- **Late answers.** Every request stamps its box. Only the latest request for a box still on the page may fill it, so a late answer, a superseded paid-private toggle or a closed row is dropped (this also fixes the same race on the formation page's toggle).

The red team adds four checks:
- **B15:** the button is only on ambitious rows, uses the page's profile, is escaped and opens and closes under its row.
- **B16:** on real data, the Plan B opened from an ambitious row reads that formation in the **same zone** as the row and never answers "déjà accessible".
- **B14 (updated):** the stamp is set before the request and checked after it.
- **B17, mutation test:** eight seeded UI bugs and two seeded rule bugs (the +15-point threshold dropped, an uncertain zone accepted) must each be caught.
- **B20 (30 December 2026):** when the formation has no zone for the student's profile, the card used to print the zone's internal
  name (« … pour votre profil (indetermine) », read on 36211 with a bac pro). It now says why, in one sentence: fewer than 20 candidates
  of that bac, too few bac général students, the bac not accepted, mentions or access rate not published (`planb.SANS_ZONE`, twin
  `PB_SANS_ZONE` in `app.js`, the same order as « Pourquoi cette zone ? »). The check reads both twins on crafted targets, allows 30
  words at most, and refuses any zone code printed as text; 7 seeded bugs.

## Success in licence (B1, formation page)

Each **public licence** page shows how the students who entered L1 in the same **university and broad discipline** fared. The source is SIES Note Flash 2025-29, *Tableaux réussite et passage par discipline et établissement*.

**Getting the source.** The ministry site rejects automated downloads, so the owner downloads the Excel file and commits it under `data/sources/sies_reussite_licence*.xlsx`. The warehouse build (`success.attach`) reads it, and the data workflow's fingerprint includes it, so a new file triggers a rebuild. The `suptracker-data` workflow also has a `probe_page` mode, which downloads and commits the files linked from an official page so a new source can be inspected first.

**What SIES publishes (checked on the real file).**
- **Granularity.** 70 universities × 5 broad disciplines: droit and science politique; économie and AES; arts, lettres, langues and SHS; sciences and santé; STAPS. Nothing is published per formation, so the page says the figures cover *all* the university's L1 entrants in that discipline, not this licence alone.
- **Three cohorts:**
  - the year after L1 for 2023 entrants: passage to L2, repeat, reorientation, exit (a partition of the entrants, within 1);
  - licence in 3 years for 2021 entrants;
  - licence in 3 or 4 years for 2020 entrants.
- **Expected rate and value added.** Each indicator has an observed rate, a *simulated* rate (what the entrants' profile would give at national rates) and a *value added* equal to observed minus simulated, exactly.
- **Masks.** Small cohorts are masked (`ns`), and some cells are `nd` or `.`. They are stored as NULL, never 0, and shown as "petit effectif, non publié". Rows under 100 entrants are flagged.
- **Name quirks.**
  - A university's discipline rows can carry a shorter name than its total row: "UNIVERSITE TOULOUSE 1" under "UNIVERSITE TOULOUSE 1 (CAPITOLE)". Rows are therefore grouped by block.
  - Its total row can be named differently in another sheet ("INST NATIONAL UNIVERSITAIRE" for "INU CHAMPOLLION"). These are aliased.
- **National reference.** Of the two national rows, the universities add up to *Inscriptions principales*, not *Etudiants*, so that row is the national reference for the same discipline.

**Linking a Parcoursup licence.**
- **University.** The SIES file has no establishment code, so links are made by name, through one explicit rule per university. A Parcoursup establishment is linked only if exactly one rule matches. The tricky cases are:
  - an Université de Montpellier antenna in Perpignan or Nîmes;
  - Paris 1, 3 and 13, Sorbonne Université, Paris 2's Melun antenna;
  - Lyon 1, 2 and 3; Rennes and Rennes 2; Bordeaux and Bordeaux Montaigne.
  - Paris-Saclay campuses that SIES may count under Évry or Versailles stay **unlinked**, as do INALCO, Sciences Po, lycées and private institutions.
  - Coverage: 97 % of public licences.
- **Discipline.** The licence's programme (`fil_lib_voe_acc`) maps to one of the five disciplines. Double or cross-field licences (MIASHS, droit-économie, sciences sanitaires et sociales…) get no figure rather than a guess.

**What is shown.** For each cohort:
- the university's rate;
- the expected rate with its gap ("écart", in points);
- the national rate for the same discipline;
- a bar of what became of the entrants one year later, for the university and for France.

The page says these are past cohorts, not chances of success, and that the gap to the expected rate does not rank universities.

**Red team (`scripts/redteam_success.py`, run in CI by `tests/test_success.py`).** The workbook is re-read independently and the B1 tables are rebuilt in memory. The checks are:
- **S1.** SIES identities: discipline sums, universities = *Inscriptions principales*, partition, value added = observed − simulated, rate = count / entrants.
- **S2.** Stored = published, cell by cell (8,689 cells), and masked cells stay NULL.
- **S3.** The national reference.
- **S4.** Every university has a rule, a label and all three cohorts.
- **S5.** A truth table of hard names, no double link, only public licences, coverage.
- **S6.** The discipline map.
- **S7.** The page block shows the right university, discipline and national rows; no block for non-licences; private licences are out of scope.
- **S8.** UI escaping and wording.
- **S9.** The methodology text.
- **S10.** The published warehouse equals a fresh rebuild.
- **S11.** A mutation test: 15 seeded bugs, all caught. Among them: `ns` read as 0, `Etudiants` as the national row, rows grouped by their short name, Psychologie filed under droit, an unanchored Perpignan rule, Paris-Saclay taking its Évry campus, a typographic apostrophe dropped before folding.

The red team found two real link bugs while B1 was built, both now fixed:
- "Campus d’Evry" was folded to "devry", so it was linked to Paris-Saclay.
- The Guyancourt campus of Paris-Saclay was linked to UVSQ.

## Data foundation: establishment register, reliability, sources, glossary (sprint 3)

This is the base the next sprints build on: success, gateways and insertion are all keyed by establishment.

**Paysage ids.** SIES publishes, on every Parcoursup campaign, the Paysage id of a formation's parent establishment (the university of a UFR or an antenna) and of its component. `core.formation_year` now carries both. What the data showed:
- **Coverage.** The id is filled for about 96–98 % of public licences, BUT and PASS in 2022–2024. It is rare for lycée formations (BTS, CPGE: 15–25 %).
- **2025 is empty.** The id is **empty in the 2025 export**. `ref.formation_etablissement` fills it from the cartographie, then from the same formation's previous campaign, and records the source of every id.

**Register and successions.**
- **Register.** The MESR register *Principaux établissements d'enseignement supérieur* (245 rows, ingested by the data workflow) gives `ref.etablissement`.
- **Mergers and renamings.** Merged or renamed universities appear in older campaigns under a former id. `ref.succession` derives the successor from the data, in two ways:
  - **transition:** the same formation moves to a register id the next campaign;
  - **UAI vote:** the old id's formations are listed under a UAI that the register gives, as current or former UAI, to one establishment.
- **Rules.** A succession needs 80 % of the evidence and at least 5 formations. A former UAI shared by two establishments names neither, so it is ignored (Antilles-Guyane, and one shared by Polynésie and Nouvelle-Calédonie).
- **Found this way:** Bourgogne → Bourgogne Europe, Franche-Comté → Marie et Louis Pasteur, Brest → Bretagne Occidentale, Montpellier 3 → Paul-Valéry, Saint-Étienne → Jean Monnet, Toulouse III → Université de Toulouse, Rennes 1 → Université de Rennes, Toulouse 1 → Capitole, Nîmes.

**Coverage (2025).** 93 % of public licences and 97 % of public BUT reach the register.

**B1 on ids.** The 70 SIES universities map to Paysage ids (`success.SIES_PAYSAGE`, checked against the register).
- **The id comes first.** On the 2,966 formations that both methods link, the id and the name rules **never disagree**.
- **Ambiguous campuses.** The id settles the Paris-Saclay campuses that the name rules left unlinked: they go to Évry or UVSQ.
- **Fallback.** Formations without any id (new in 2025) keep the name rule, and their figures are graded B.

**Maillon and reliability (`evidence.py`).** Every figure of a journey step travels in one envelope: value, national and expected references, granularity, population, cohort, headcount, source, link method and caveat. Reliability is graded by fixed rules:
- **A:** at least 100 people, a cohort 3 years old at most, an official id;
- **B:** fewer than 100 people, an older cohort, or a link by name;
- **C:** fewer than 30 people;
- **no grade:** a masked value.

The chain is never multiplied into one score: each step describes a different population. B1 shows the grade, with its reasons, under each indicator.

**Source register (`sources.py`).** Every dataset is listed with:
- producer and access (`ods`, `owner_upload` or `planned`);
- granularity, keys and what it feeds;
- status, and the sprint for planned sources.

The *Glossaire* page lists the sources for students, including the planned ones (IPS, IVAL, MonMaster, InserSup, Inserjeunes).

**A5 glossary (V1, `#/glossaire`).** 22 Parcoursup and statistics terms in plain French, searchable. Each term links to the detailed method when there is one.

**Red team (`scripts/redteam_referentiel.py`, run in CI by `tests/test_referentiel.py`).** The links are rebuilt in memory and each rule is re-derived independently in Python. The checks are:
- **F1.** Register integrity; shared UAIs never vote.
- **F2.** SIES's own id kept; the 2025 fill order.
- **F3.** Successions re-derived with the red team's own thresholds.
- **F4.** Succession plausibility by name.
- **F5.** Coverage.
- **F6.** The SIES → Paysage table.
- **F7.** B1 by id vs by name, and link labels.
- **F8.** Grades re-derived everywhere they are served.
- **F9.** Source register ↔ ingested datasets and committed files.
- **F10.** Glossary methods, wording and escaping.
- **F11.** The badge.
- **F12.** The published warehouse equals a fresh rebuild.
- **F14.** Known mergers resolve to the right current establishment.
- **F13, mutation test:** 11 seeded bugs, all caught.

**What it found while being written:**
- the register's shared former UAIs;
- a test blind spot: the red team read the thresholds it was testing from the module itself;
- the Brest label (now *Université de Bretagne Occidentale*).

## The student's lycée (sprint 4, "Mon parcours")

In "Mon parcours", the student can pick their lycée (optional). The page then shows a **"Ton lycée, en contexte"** card, and the académie follows from the lycée. The page says the lycée **does not change the positioning**: no open dataset crosses Parcoursup admissions with the lycée of origin.

**Sources.** Both come from the Education ministry portal and are ingested by the data workflow (`config.Dataset.base`):
- *IPS des lycées*: rentrée 2023 and later;
- *IVAL des lycées GT*.

**What the data showed.**
- **IPS:**
  - one row per lycée and school year (3 rentrées, ~3,650 lycées), with numbers stored as text;
  - the GT-track IPS is empty for vocational lycées;
  - the reference IPS (académie, France) is published per lycée **type** (LEGT, LPO, LP) and **sector**, so the card compares each lycée to the average of its own type and sector.
- **IVAL:**
  - sessions 2012–2025, ~2,300 lycées; the card shows the 3 latest bac sessions of the file;
  - value added is often negative (2,596 rows on 2023–2025);
  - the académie label is **truncated** ("NORMAIE", "CLERMONT-FERRA"), so the académie always comes from the IPS file. It maps to the Parcoursup académie by name, except Saint-Pierre-et-Miquelon and Wallis-et-Futuna, which have no Parcoursup offer.
- **The one lycée effect SIES publishes** is `pct_etab_orig`, the share of a formation's admits who came from that same establishment: 26 % on average for BTS and 10 % for CPGE hosted in lycées. When a formation is in the student's lycée, both "Mon parcours" and the formation page say so, with that official share.

**Maths expertes.** It can be ticked with a maths specialty. The page says Parcoursup data do not publish Terminale options, so the option does not change the positioning.

**Reliability.** The IVAL rows carry the A/B/C grade of `evidence.grade`, computed by the server: headcount present at the bac, session age, official UAI.

**From the search bar.** A search that names a lycée ("lycée valbonne") still lists the formations that lycée hosts, but first asks **"C'est ton lycée ?"** and offers to set it as the profile's lycée in one click. The click keeps the rest of the profile, sets the académie and opens "Mon parcours". The match runs in the browser on the full list, and the suggestion is dropped if the user has navigated away meanwhile. This came from the owner's first test of the feature.

**Privacy.** `/api/lycees` sends the whole list (3,662 lycées, ~170 kB gzipped, cacheable) and takes **no parameter**. The page searches it locally, so the chosen lycée stays in the browser and never reaches the server or the audience measure.

**Red team (`scripts/redteam_lycee.py`, run in CI by `tests/test_lycee.py`).** The checks are:
- **Y1.** Latest school year, values equal to the raw file.
- **Y2.** IPS references of the lycée's own type and sector.
- **Y3.** Académie mapping, with a truth table; IVAL's truncated labels are never used.
- **Y4.** The 3 latest IVAL sessions equal the raw file, and negative value added is kept.
- **Y5.** The list is served whole, without parameter and cacheable, with server-side grades re-derived independently.
- **Y6.** Privacy: no API call or audience event carries the lycée.
- **Y7.** The same-lycée share equals the official field.
- **Y8.** UI escaping and wording; the same-lycée badge appears only for the student's own lycée.
- **Y9.** Methodology and glossary.
- **Y10.** Mutation test: 11 seeded bugs, all caught.

## Next-campaign "repère": calibrated ranges, back-tested (sprint 5, "Mon parcours")

**Why not a probability.** Open data cannot calibrate a chance of admission: SIES publishes the mentions of *admits*, never those of *candidates*. What can be calibrated honestly is how the published indicators move from one campaign to the next. For each formation and the student's mention, the "Mon parcours" table therefore shows a **repère for the next campaign**:
- an 80 % range for the official access rate;
- for bac général, an 80 % range for the share of admits with the student's mention or lower (all series);
- for bac général, how often the row's zone was confirmed the next campaign in comparable cases.

**What the data showed (`suptracker/calibration.py`).**
- **Access rate:** it moves about ±9–10 points a year. 2025 shifted down: a 10th-percentile change of −21 points, against −15 in earlier years.
- **Share of admits:** it is stable in large formations (mean error 4.7 points at 100+ admits) and noisy in small ones (13.8 points under 30). The ranges are therefore set per stratum: selectivity × number of past campaigns for the access rate, admits headcount for the share.

**Method, fixed before looking at the hold-out.**
- **Point forecast of the access rate:** among last campaign, mean of the last two, and mean of all, the predictor with the lowest error on 2024 (mean of the last two; on 2024 it ties with the overall mean).
- **Point forecast of the share:** counts pooled over every campaign, as "Mon parcours" does.
- **Ranges:** the point forecast plus the 10th–90th percentiles of the errors on the 2023 and 2024 transitions.
- **Hold-out:** 2025 is forecast without being seen. **76.6 %** of the 2025 access rates and **76.5 %** of the shares fell in their 80 % range. The page prints these figures as they are, read from the data, never hard-coded.
- **Served ranges:** the ranges served for 2026 use the errors of every transition, 2025 included.

**Zone stability.**
- **How it is measured:** the zone computed from campaigns up to *Y* − 1 is compared with the zone the next campaign alone gives. Both use the reading the page shows for bac général: the all-series share is projected into the bac-général bounds when they are usable (`journey.zone_reading`, shared by stage 2 and `calibration.zone_of`). Formations closed to bac général in practice are left out, like on the page.
- **Results:** zones not flagged *incertain* held 79–81 % of the time (95 % for "hors profil"); zones flagged *incertain* held 53–73 %. This confirms the *incertain* flag after the fact.
- **Scope:** it is shown only for bac général, because bac techno and pro zones use an estimated series access that is not comparable.

**Red team (`scripts/redteam_calibration.py`, run in CI by `tests/test_calibration.py`).** The checks are:
- **K1.** An independent numpy re-implementation of the hold-out gives the published coverage exactly.
- **K2.** The predictor is chosen on 2024 only.
- **K3.** The served ranges stay within bounds and contain the point; their width equals the stratum's error range; only current formations get one.
- **K4.** Pooled shares.
- **K5.** Zone stability is re-derived independently (bac-général bounds summed campaign by campaign) on the next campaign alone; uncertain zones are less stable.
- **K6.** The API attaches the right forecast and stability.
- **K7.** The page reads the coverage from the data, says it is not a chance, and gates the series-specific parts.
- **K8, mutation test:** 10 seeded bugs, all caught: the hold-out leaking into its own history, 90 % quantiles announced as 80 %, the predictor chosen on the hold-out, a same-year "stability", a stability measured on the all-series zone instead of the displayed one, unclipped ranges, and UI bugs.
- **K9.** For every zone stage 2 shows (three formation types, two mentions), the back-test classifier gives the same zone and *incertain* flag.

## Success beyond licence: BUT and master (sprint 6, formation page)

**What the student sees.**
- **On a BUT page, a "Réussite en BUT" card** shows:
  - the share of the university's BUT entrants who got the diploma in 3 years, with the rate expected from their profile and the national rate;
  - what the graduates did the next year: continuation, and the shares in master, business school and engineering school;
  - the national rate of the BUT's specialty;
  - two national rows matching the student's profile, read from the browser: their bac series (with their général doublette when SIES publishes it) and their mention.
- **On a licence page, an "Et après la licence : le master" card** shows:
  - for the same university and discipline as B1: the M1 → M2 transition with the full outcome bar, and the master obtained in 2 or 3 years, each with the expected and national rates;
  - nationally: the share of licence graduates entering master each year from 2021 to 2024, and the 2017 L1 cohort followed to master, by the student's bac type and by their mention.

**Data (`suptracker/poursuite.py`).** Five SIES workbooks that the owner commits under `data/sources/`:
- **The files:**
  - BUT: NF 2025-26, "Tableaux par établissement" and "Tableaux réussite en IUT";
  - master: NF 2025-30, "Réussite et passage par discipline et établissement", "Réussite en master" and "Poursuites d'études en master".
- **Recognition:** each file is recognised by its sheets and table titles, not by its name. The B1 licence workbook is not mistaken for one of them.

Facts checked on the real files before coding:
- **BUT is per university only.** No IUT, no specialty. Success is credited to the university of first enrolment. Nothing is published below 100 entrants.
- **Specialty, series and mention are national.** They are margins: SIES never crosses them, so "MATHS+SES with Assez bien" does not exist. The page shows separate rows and says so.
- **Master is per university × the five B1 disciplines.** The population is every M1 entrant, wherever they come from, not the graduates of this licence. Nothing is published below 50 entrants (measured: the largest masked cohort is 46, the smallest published is 50).
- **National reference.** The universities add up to "Inscriptions principales", which is therefore the reference, exactly as in B1. "Etudiants" counts a person once and does not add up.
- **Names.** The same university is spelled differently from one table to the next ("CY CERGY PARIS UNIVERSITE (EPE)", "CY CERGY UNIVERSITE"). Discipline rows can carry a shorter name than their block. Rows are grouped by block, and every spelling maps to the B1 university through `NAME_ALIASES`.
- **Two published quirks, shown as is.**
  - At Grenoble, the seven M1 outcome shares add up to 99.0 % (alsh) and 99.5 % (all disciplines).
  - The 2017 chain's "master in 5 to 7 years" can exceed "entered master after 3 or 4 years" (L1 SVT: 32.8 vs 32.6), because some students enter master later.
- **Two national sources disagree.** The continuation of licence graduates into master differs between the two national files (droit 2024: 78.3 vs 79.5, different groupings). The page uses the "Réussite en master" table, which has the five B1 disciplines and four years.

**Links.**
- **BUT → university.**
  - The Paysage id comes first: 792 of 820 formations link this way.
  - The IUT de Toulouse has no id in the register; one explicit rule links its 20 formations to Toulouse 3 (grade B).
  - The IUT de Nîmes is a component of the Université de Montpellier (confirmed by the owner), but its formations carry the id of the Université de Nîmes, which has no BUT row. An explicit site override links its 5 formations to Montpellier (grade B). An override is allowed only where the id names a university with no BUT row, and the red team checks this.
  - The Polynesia antenna of the IUT de Bordeaux carries the id of a university with no BUT row and stays unlinked rather than guessed. In total, 817 of 820 formations are linked.
  - On real data, the B1 name rules and the id agree on all 116 formations where both apply.
- **BUT → specialty.** Every Parcoursup BUT programme (36 labels) maps to one of the 24 SIES specialties. The "parcours …" suffix is dropped, and there are 3 explicit aliases, among them "Science des données", the 2024 name of STID.
- **Licence → master.** The master card uses exactly the B1 link (university, discipline).

**Reliability.**
- **Grades.** Every university figure is an `evidence.maillon` with a new granularity, "l'université, toutes spécialités". The cohorts (2021) are more than 3 years old, so they are graded B at best.
- **National rows.** National rows are references and carry no grade.
- **No multiplication.** No figure is multiplied by another.

**Red team (`scripts/redteam_poursuite.py`, run in CI by `tests/test_poursuite.py`).** On the real data, 12/12 checks pass and 25/25 mutants are caught.
- **P1.** Independent re-read of every cell: 6,637 cells, 0 differ. Masked cells are NULL, never 0. The committed warehouse equals a fresh build.
- **P2.** Every block maps to one B1 university, with no collision inside a table.
- **P3.** Identities:
  - the universities add up to "Inscriptions principales", and disciplines add up to their block;
  - rates equal counts, and VA = observed − simulated;
  - the M1 outcomes partition the entrants (Grenoble listed);
  - BUT graduates equal the BUT successes;
  - the national tables agree with each other.
- **P4.** The masking rule holds at the measured thresholds.
- **P5.** BUT links: truth table of the hard sites (Toulouse, Nîmes → Montpellier, Polynesia), no override over a usable id, id vs name rules, 100 % of programmes mapped to a specialty, and a specialty truth table.
- **P6.** The licence → master link is B1's for all 3,202 linked licences.
- **P7.** The API blocks match the warehouse, with grades by the fixed rules and the out-of-scope cases handled.
- **P8.** National margins: doublettes use the journey's specialty codes, and the chain is ordered.
- **P9.** Spellings: each of the 153 SIES spellings (rows and blocks) shares a distinctive word and its numbers with the university it is mapped to (Cergy is not Sorbonne, Paris 1 is not Paris 2). Two explicit exceptions, each with its reason: Chambéry → Savoie Mont Blanc (its seat), "Inst national universitaire" → INU Champollion.
- **P10.** National margins = published: the three national workbooks (BUT by series, doublette, mention and specialty; master continuation by discipline and year; the 2017 chain) are re-read by fixed positions with the red team's own label rules. All 96 rows and 320 values match, with the right code for each label. A SIES specialty code is matched to the journey's code by a word of its label, not by copying the build's table.
- **P11.** The page escapes every stored string, keeps the wording card by card, never multiplies rates, and keeps the profile in the browser with its values validated.
- **P12, mutation test.**
  - Data mutants: "Etudiants" as the reference, masked as 0, an alias collision, discipline rows not grouped by block, a loose IUT rule, the Nîmes override dropped, a wrong specialty alias, the master block off B1's discipline.
  - National mutants: "Très bien" and "Bien" swapped, PHY_CHI read as SVT, bac général and technologique swapped, droit and eco swapped, an L1 discipline mapped to another, the 2nd- and 3rd-year columns swapped, a graduation year shifted, a national row emitted twice (Codex: duplicates are counted on the row list, before the lookup keeps one).
  - The alias collision used to slip through without `--real`: CY Cergy's figures under Sorbonne's name collide with nothing, because Sorbonne has no BUT row. P9 now catches it.
  - UI mutants: escaping (3), wording (2), a multiplied chain, the profile sent to the server, the stored series trusted, the card not wired.

**UI check (Playwright):** light, dark and mobile, including an unlinked IUT. 0 JS errors, no horizontal scroll.

## Gateways: reorientation after L1 and the university's masters (sprint 7, formation page)

**What the student sees.**
- **On a licence page, a "Passerelles" card** shows, for the same university and discipline as B1:
  - **after the L1:** the share of L1 entrants who change course the next year, and where they go: outside the university (BTS in apprenticeship or not, CPGE, business or engineering school) or at the university (BUT, nursing diploma), against France;
  - **after the licence:** the university's masters in this discipline on MonMaster:
    - offers, admitted students and applications (labelled as vœux);
    - the share of admitted students already enrolled at the university, with France as reference;
    - where the admitted students came from;
    - the largest master mentions.
- **On a BUT page, one line:** how many BUT graduates the university's masters admitted, against France.

**Data (`suptracker/passerelles.py`), checked on real data before the design.**
- **Reorientation sheet** (B1 workbook, NF 2025-29, 2023 entrants):
  - every rate is a share of the **L1 entrants**, not of the reoriented students;
  - reoriented = hors université + à l'université, exactly for every university;
  - the published detail is **not exhaustive**, and the page says so; nothing is computed by difference;
  - masked below 100 entrants (largest masked cohort 95, smallest published 101);
  - the universities add up to "Inscriptions principales"; on that national row, hors + université exceeds the total by 1 to 3 students (multiple enrolments);
  - one spelling differs from B1's ("UNIVERSITE PARIS 13 SORBONNE PARIS NORD", explicit alias);
  - where both are published, entrants and reoriented equal B1's "Devenir" table.
- **MonMaster** (SIES open data, ingested by the data workflow):
  - 2024, 2025 and 2026 sessions (2026 served since 13 December 2026, owner); the 2023 file has another layout and no "admitted from the same establishment" field;
  - one row per offer (`ifc`: programme × site × apprenticeship), unique per session;
  - identities hold on every row: origins add up to the admitted students, main + complementary phase = total, the funnel never grows, published percentages = counts; nothing is masked;
  - **units:** applications summed over programmes are vœux; admitted students are people;
  - **never a chance:** no proposals / applications ratio is shown.
- **Link.**
  - Masters are tied to a licence through B1's university (its Paysage id, 69 of the 70 universities found in MonMaster) and the broad discipline (`MASTER_DISCIPLINE`).
  - MEEF masters (teaching, open to every licence) are kept apart, and so is 2026's « Masters enseignement (M2E et MEEF) », the
    reform's new name for them; mixed droit-éco-AES and theology masters get no discipline.

**Red team (`scripts/redteam_passerelles.py`, run in CI by `tests/test_passerelles.py`).** On the real data, 8/8 checks pass and 13/13 mutants are caught.
- **Q1.** The reorientation sheet is re-read cell by cell (5,292 cells, 0 differ). Masked cells are NULL, never 0. The warehouse equals a fresh build.
- **Q2.** Identities, masking at 100, the entrants' sum, the cross-check with the "Devenir" table, and every block a B1 university.
- **Q3.** MonMaster staging: 16,257 offers, totals = raw, origins = admitted students, funnel.
- **Q4.** Every discipline label is mapped explicitly; truth table; MEEF never in a discipline.
- **Q5.** Masters aggregates are re-derived from the raw rows with pandas for every university × discipline pair (295 pairs, 277 with masters).
- **Q6.** The API rows and grades follow the fixed rules; out-of-scope cases are handled; BUT → master counts are re-derived.
- **Q7.** The page escapes stored strings and keeps the wording. It shows no proposal ratio and no remainder by difference.
- **Q8, mutation test.**
  - Data mutants: "Etudiants" as the national row, masked as 0, no block grouping, MEEF in its listed discipline, a mixed master guessed as droit, masters not restricted to the university.
  - UI mutants: escaping (2), the vœux caveat, the incomplete-detail caveat, a proposal ratio, a remainder, the card not wired.

**UI check (Playwright):** light, dark and mobile. 0 JS errors, no horizontal scroll.

## Does the job match the training? (sprint 8 follow-up, Céreq, formation page)

**What the student sees.** A card "Le métier correspond-il à la formation ?" on the formation page. It compares the group of the diploma the formation prepares with all leavers. For a licence, it adds the master of the same field ("si tu poursuis"). The rows:
- the share of the employed who say their job matches their training, 6 and 3 years after leaving;
- the share employed at their skill level (3 years);
- the employment rate (among all leavers);
- open-ended jobs, managers and intermediate professions (among the employed);
- the median monthly income.

Each row states its denominator. A BUT page explains why it has no figure.

**Data (`suptracker/cereq.py`), checked on the real file before the design.**
- **Source.** The Céreq Génération 2017 survey: 746,000 young people who left initial education in 2016-2017, surveyed in 2020 (25,000 respondents) and 2023 (8,750). The file comes from the "chiffres clés par diplôme" data visualisation. A button of an interactive application produces it, so no robot can fetch it: the owner commits it under `data/sources/`, and it is recognised by its content.
- **Granularity.** About twenty groups of HIGHEST diploma, national, nested by level and broad field. Every group adds up to its parent (±1), and every distribution to 100 (±2).
- **The adequacy indicator.** `correspondance_ok` is declared by the employed at 3 and 6 years. `competence_ok` is published at 3 years only.
- **Population.** A national figure for everyone whose highest diploma is in the group, not this formation's students. Someone who goes on studying joins another group, and the page says so.
- **Link: one fixed rule per filière.**
  - **BTS.** Industrial or tertiary by the NSF field of the diploma: digits 7-9 of the Inserjeunes MEFSTAT11 code, digits 4-6 of a CFD code, matched on the same BTS title or its options, in any establishment. NSF 200-255 is industrial, 300-345 tertiary. On real data, 84 % of BTS get a field. The others (renamed BTS such as SIO, CIEL, Banque) get the bac+2 total.
  - **Licence.** The B1 discipline gives humanities-law-management or sciences. The card shows bac+3/4, plus the master of the same field.
  - **Other filières.** IFSI and EFTS map to health and social work. Engineering and business schools map to their own group. Scientific CPGE map to engineering schools, ECG/ECT to business schools.
  - **No figure.** BUT (created in 2021, absent from the 2017 cohort), PASS, literary CPGE and other formations get none.

**Red team (`scripts/redteam_cereq.py`, run in CI by `tests/test_cereq.py`).** On the real data, 6/6 checks pass and 12/12 mutants are caught.
- **C1.** The workbook is re-read cell by cell: 86 rows × 16 indicators, 0 differ.
- **C2.** Hierarchy sums and partitions hold; `competence_ok` is published at 3 years only.
- **C3.** The link of all 14,252 formations of the latest campaign is re-derived with the red team's own rules, plus a truth table of real BTS titles.
- **C4.** The API serves the stored values; the reference is all leavers; "si tu poursuis" appears for licences only.
- **C5.** The page escapes stored strings and states every denominator and caveat; published shares are never summed.
- **C6, mutation test.** NSF read at the wrong digits (a bug made and caught during development), sides swapped, BUT given the old DUT figures, discipline ignored, horizons swapped, a neighbouring column read, an unpublished value stored as 0, and 5 UI mutants.

**UI check (Playwright):** BTS, licence, CPGE, BUT and an unknown-field BTS, in light, dark and mobile. 0 JS errors, no horizontal page scroll.

## Interface for 16-20 year olds, phone first (UI lot 1)

The app was re-read as a student on a phone (iPhone 13): the menu took a quarter of the first screen, the home page
opened on column names (`voe_tot`, `nb_voe_pp`), search filters filled the first screen before any result, the tone
mixed "vous" and "tu", and 83 of 121 controls on a formation page were under 32 px.

**What changed:**
- **Home page with three doors:** "Je cherche une formation", "Je pars d'un métier", "Je veux savoir où je me situe",
  plus example searches. No technical note.
- **Bottom tab bar on a phone:** Chercher, Mon parcours, Métiers, Mes vœux, and "Plus" (Comparateur, Spécialités,
  Qualité des données, Glossaire). The current tab is marked (`aria-current`); counts hide at 0. The top menu stays on wide screens.
- **Vouvoiement everywhere** a student reads (the owner's choice): page, method texts, glossary, server messages; the
  older "tu" texts (lycée, Mes vœux, métiers) now say "vous" too.
- **No column names** in method texts or labels (the formation header says "n° Parcoursup", "code établissement").
- **Touch targets of at least 44 px** on a phone; the small "i" buttons keep their look with a hidden 45 px zone.
- **Search results first:** filters fold under "Filtrer" on a phone (open on wide screens); active filters stay visible
  as removable chips. The first result moved from below the first screen to 242 px.

The honesty rules are unchanged: no chance, no single score, ranges and parts d'admis.

**Red team** (`scripts/redteam_ux.py`, run by `tests/test_ux.py`; `--browser` measures real phone screens with Playwright):
8/8 checks, 14/14 mutants caught.
- **X1.** No "tu / ton / ta / tes / toi / le tien / t'a" or tu-imperative in any student-facing text (the page script
  without comments, the shell, method texts, glossary, server string constants).
- **X2.** No column name in method texts, glossary or the home page.
- **X3.** Navigation: the 4 main pages in the bottom bar, the 4 others under "Plus", every top-menu page reachable, the tab marked.
- **X4.** The 44 px rule in the phone CSS; the "i" zone.
- **X5.** Filters folded on a phone, open on a wide screen, active ones removable and escaped (run with Node).
- **X6.** Home: three doors, escaped examples, no technical note (run with Node).
- **X7.** `--browser`: 12 phone screens (light and dark): 0 JS errors, no horizontal scroll, every control ≥ 44 px,
  the first search result on the first screen, no column name in the visible text.

## Design system and page structure (UI lot 2, Claude design guidelines)

Lot 2 applies the Claude design guidelines to the student pages: a summary before the detail, cards used sparingly,
state shown by form and semantic colour, no emoji as markers, one type scale, self-hosted fonts, reduced motion.

**Measured on a phone (iPhone 13), same formation and job, before → after:**
- formation page (Licence Psychologie, Caen): **31.8 → 9.4 screens**, the summary in the first screen;
- job page (assistant/e en ressources humaines, 37 diplomas, 1 094 formations): **138.6 → 5.8 screens**.

**What changed:**
- **Design tokens** (`style.css`): five font sizes (`--fs-xs` 12 to `--fs-xl` 28 px), three radii (`--r-sm`, `--r-md`,
  `--r-pill`), a "prune" accent with neutrals biased toward it, light and dark. The zone colours are their own tokens
  (`--zone-securite`, `--zone-cible`, `--zone-ambitieux`), never the accent, so a zone never reads as a link.
- **Fonts, self-hosted** (`static/fonts/`, SIL OFL): Space Grotesk for titles and text since the Neo Brutalism design (2026-11-22;
  before: Plus Jakarta Sans + Atkinson Hyperlegible in style B, Bricolage Grotesque and Figtree in lot 2). No request to a font
  host, so no visitor's address leaves the site.
- **Formation page:** one highlighted card first, **"L'essentiel"**, with four tiles: the official access rate, **your
  zone** (a coloured pill filled from the same Plan B answer as "Mon parcours"; without a profile, a link to it), admits
  and places, and the number of jobs of the Onisep sheet. It says "pas des chances d'admission". Then four tabs named
  after the student's questions: **Y entrer** (indicators, forecast, offer, timing, lycée, Plan B, funnel, position),
  **Réussir et poursuivre** (success, master, gateways, licence → master, BUT), **Emploi et métiers** (insertion, Céreq,
  Onisep jobs), **Historique** (lineage). Inside a tab, sections are plain blocks separated by a rule, not cards. An empty
  tab is not shown. Tabs have ARIA roles and arrow-key navigation; each tile opens its tab.
- **Job page:** a summary (minimum level, number of diplomas and formations, the 2030 reading with sprint 16's fixed rule:
  all read families agree or "Pas de conclusion", the ILO task-score range with "pas un risque de perte d'emploi"), then
  two tabs, **Diplômes et formations** (one folded block per diploma, opened when it holds the formation the student came
  from) and **Avenir du métier** (2030, BMO, AI, codes).
- **Drawn SVG icons** replace the emoji of the home doors and offer options; they are hidden from screen readers.
- **Reduced motion:** `prefers-reduced-motion` turns off animations and transitions.

Every red-team-checked caveat is kept word for word; only new texts follow the plain-language guideline.

**Red team** (`scripts/redteam_ux.py`, X9-X13; 13/13 checks, 13/13 design mutants and 14/14 lot-1 mutants caught):
- **X9.** Tokens: exactly five sizes and three radii, every size and radius in the stylesheet goes through them (chart
  marks of 2-4 px excepted), zone tokens in all three themes and distinct from the accent, reduced motion present.
- **X10.** No font host anywhere (Google Fonts, Typekit, Bunny...), every `@font-face` file shipped, each family with its licence.
- **X11.** No emoji in the page script or shell; offer options and home doors are drawn icons.
- **X12.** Run with Node: the summary has its four tiles and caveat, values escaped, the zone pill from Plan B (neutral zones
  in ink), tabs with roles where only the first panel shows and empty groups are dropped, the summary before the tabs, the
  job page folded by diploma.
- **X7** (`--browser`) now also opens a formation and a job page on a phone: the summary on the first screen, at most 14
  and 9 screens.

## Proposal rates by doublette and by bac route (sprint "Doublettes")

**What the data really holds (checked on the real warehouse first):**
- The SIES specialty files publish, per GROUP of formations (e.g. "Licence Sciences juridiques"), national, bac général
  only, and per doublette: candidates, candidates with at least one proposal, and acceptations.
- **The column named "voeux" counts candidates (people).** Its acceptations equal the formations' bac général admits
  (34 576 vs 34 550 for Licence Sciences juridiques in 2025), while it is 4× smaller than their vœux (90 397 vs 347 976).
  It is now ingested as `n_candidats`, so the data-quality page no longer says "missing".
  The owner's CSV export of the same dataset (`data/sources/fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-2.csv`,
  registered as a cross-check) names the column "Nombre de candidats bacheliers ayant confirmé au moins un vœu"; its
  13 455 rows for 2022-2024 equal the ingested ones, and red team D1 compares them row by row. It also shows that L.AS
  already had about 266 000 "candidates" in 2021, about 70 % of all bac général candidates, which is implausible: this
  supports the counting-break rule below.
- **There is no doublette for bac techno or pro.** Each formation publishes its own counts per series: the per-route
  ("voie") proposal rate of that formation.
- **Counting break.** In three groups (Licence L.AS, Sciences de l'univers, Formation générale aux métiers de
  l'ingénieur), the 2023 and 2024 rows count 2-3× more "candidates" while the proposals stay flat (L.AS: 96 307 →
  272 454 → 262 625 → 103 979 candidates for about 55 000 proposals each year). A fixed rule leaves such campaigns out of
  every rate of the group:
  - it applies to groups with at least 2 000 proposals a year;
  - a campaign is left out when it has more than 2× the smallest candidate count, with proposals under 1.5× the smallest;
  - the page lists the excluded campaigns.
  - in "Mon parcours", a group's left-out campaigns are also left out of its national denominators: the destination
    share and the index compare the same campaigns (Licence L.AS for Maths + SVT: 11.9 %, not 5.8 %).

**What changed (`suptracker/doublettes.py`, `mart.spe_group`, `mart.spe_break`):**
- **Route colours.** General, techno and pro have their own colour tokens (`--voie-bg/bt/bp`, light and dark), far
  from the zone colours and the accent. They always appear with the route's name.
- **Formation page, tab "Y entrer": a "Selon votre bac" block.**
  - The proposal rate of each route for THIS formation, with fewer than 20 candidates flagged.
  - The proposal rate of each doublette in the formation's group, national. The student's doublette comes first, then
    all bac général candidates, the main doublettes and "Autres doublettes".
  - A formation without a group (1 077 of 14 252) says no doublette figure exists.
- **"Autres doublettes"** (owner's rule).
  - In a group, a doublette with fewer than 20 candidates over the campaigns is rare (2 931 of 5 603 group × doublette
    pairs).
  - The rare ones are pooled; the bucket replaces the student's doublette only when that doublette is rare.
  - It is always labelled as an estimation.
- **The student's doublette in THIS formation: an estimate** (owner's request after the preview). No open data
  crosses doublette × establishment: the owner's CSV and the SIES exports stop at the group of formations.
  - The figure is this formation's published bac général proposal rate × the doublette's ratio in its group (doublette
    rate / all bac général candidates of the group, pooled, counting breaks left out), capped at 100.
  - It is the same construction as the site's per-series estimate. Example: Licence Psychologie, Caen, SES + HGGSP:
    45.9 % × 48.8 / 54.6 = 41.0 %.
  - It is always labelled "estimation", with its calculation and the assumption that the national ratio holds in this
    establishment. **Removed on 2026-12-13** (see « No estimate from the national pair ratio »). The national detail of the group stays below it; Mes vœux and the 4-year curve use the same estimate.
- **Évolution sur 4 ans.** Two new charts in the route colours:
  - each route's rate for the formation;
  - the student's doublette (or the bucket) next to all bac général candidates of the group.
- **Mon parcours, step 2.**
  - The doublette's proposal rate comes first, with a bar; rows stack on a phone.
  - A rare doublette no longer leaves an empty list: its filières are shown with each one's "Autres doublettes"
    estimation, and a note explains why.
- **Mes vœux.** Each vœu shows the student's doublette rate in its group (national), or the bucket.
- One figure everywhere: stage 1, the formation page, the vœux list and the curves read the same rows. The profile picks
  the row in the browser; it is never sent with the formation page.

**Red team** (`scripts/redteam_doublettes.py`, run by `tests/test_doublettes.py`): 10/10 checks on real data, 21/21 mutants
caught, built in memory.
- **D1. Units.** On real data: acceptations equal the formations' bac général admits (±5 %) in 80 % of the groups (the
  rest is the group mapping), with candidates below the vœux everywhere they match. The audit maps `voeux` to `n_candidats`.
- **D2. Independent re-derivation.** Every figure of a group is recomputed: each doublette, all candidates, the bucket,
  pooled and per campaign. The break rule is re-implemented, and the build is re-run on a scratch copy with a crafted
  L.AS-like group.
- **D3. Rules.** The threshold of 20 and the bucket, with the Python twin and the page twin compared on crafted cases.
- **D4. Route rates** re-derived from the published counts of each campaign.
- **D5. Colour distances,** by token name, in every theme.
- **D6. One figure everywhere.** Stage 1, the formation page, the vœux list and the curves agree.
- **D7. Wording.**
- **D8. The page run with Node on hostile names,** including a rare doublette in Mon parcours.
- **D10. The per-formation estimate** re-derived with independent arithmetic on real formations, compared with the page
  twin (Node) and the vœux list, and checked for the cap at 100 and its labelling.

**After merging (owner):** nothing to do. The warehouse is rebuilt by the `suptracker-data` workflow on the branch
before the merge.

## The map of formations, coloured by the student's zone (sprint "Carte")

**What the page does (`#/carte`, menu "Carte"; on a phone under "Plus"; from "Mon parcours": "Voir ces formations sur la
carte"):**
- **Choosing, in two levels like the owner asked (2026-11-08):** the TYPE of diploma (BTS - BTSA - BTSM, BUT, Licence, Double licence,
  Licence Accès Santé, PASS, CPGE ECG, CPGE ECT, CPGE scientifique, CPES, DCG, écoles d'ingénieurs...: 34 types covering the
  14 252 formations, each exactly once), then its MENTION (BUT Science des données, CPGE ECG Mathématiques appliquées + ESH,
  Double licence Mathématiques / Informatique...). Both come from the published labels by fixed rules (`carte.diplome_of`).
- **The map.** It is OpenStreetMap (the owner's choice, 2026-11-08: the site's own drawn map was removed).
  - Every formation of the latest campaign is placed on the map.
  - With a profile, it is coloured by the student's zone with the site's zone tokens, and each zone also has its own shape:
    sécurité round, cible square, ambitieux triangle.
  - Without a profile, the points are neutral and the page invites the student to fill "Mon parcours".
  - Close points form a group: a ring split by zone, with its count. Clicking it zooms in. From zoom 16, every formation
    is drawn on its own.
  - Clicking a formation opens a short card: zone, official access rate, "Ajouter à mes vœux", the full page.
- **Filters, inspired by the Parcoursup map** (each option with its count among what the other filters keep): types
  of establishment (public; private under contract / EESC; private, i.e. fee-charging, shown with its « payant » badge since 18 December 2026),
  boarding (mixed, girls, boys), arrangements (on site, partly or fully at a distance, top-level athletes, confirmed
  artists), others (selective or not), the student's zone; plus name or town, académie and around a town (10 to 200 km;
  the map centres on it); and **Apprentissage** (hors apprentissage / en apprentissage), as on Parcoursup.
- **Apprenticeship offers (owner's request, 2026-11-08).** SIES has published no statistics for apprenticeship offers since
  2022: they have their own codes, absent from the vœux files (3 left in 2025, against 11 251 in the 2026 cartographie). The
  map lists them from the Parcoursup cartographie, latest session:
  - only the offers absent from the latest SIES campaign, each once (`carte.apprentissage`);
  - no zone, no access rate, never "Ajouter à mes vœux" (which reads SIES rows); the card says so and links to the
    offer's Parcoursup page (only a `https://dossierappel.parcoursup.fr/` link is kept);
  - the type of diploma and the mention are those of the SIES formations that carry the same cartographie labels (the
    most frequent reading, `carte.label_votes`); a label no SIES formation carries keeps its published type and mention
    (a list of types, "A,B", takes its first part SIES knows);
  - the académie is that of the establishment (UAI) in SIES, else of its département;
  - a private establishment outside State contract offering apprenticeship gets its own box, "Privés hors contrat, en
    apprentissage (gratuit pour l'apprenti)", ticked by default: apprenticeship training is free for the apprentice (Code
    du travail, art. L6211-1), so Plan B's paid rule does not apply; it is never the "Privés (payants)" box;
  - a formation whose selectivity is not published counts as neither selective nor non-selective.
- **Merged with the initial formation (owner's request, 2026-11-09).** An apprenticeship offer of the SAME establishment (UAI)
  for the same diploma and mention (the same cartographie type and mention labels) as an initial formation of the latest
  campaign is not listed apart: it is attached to that formation, which then carries both labels, "formation initiale" and
  "apprentissage" (the filter's "hors apprentissage" keeps it, and so does "en apprentissage"), and lists the CFA with its
  Parcoursup page, on the map card and in the formation page's "Bon à savoir" card. On real data 2 383 offers are attached
  to 2 387 initial formations (14 offers match two); an offer of another establishment in the same town (2 153) stays apart,
  since it is another school.
- **The list.** It shows the formations in view, plus those without coordinates ("non localisée"), in pages of 20 on a
  phone and 40 on a wide screen. It is sorted by name, or by distance around a town, never by chances.

**Rules:**
- The zones are NOT computed by the map: they are the `/api/journey/stage2` rows, the same as "Mon parcours", Plan B and
  Mes vœux.
- `/api/carte` gives the types of diploma and mentions, `/api/carte/formations` the neutral layer; `/api/carte/zones` asks
  `journey.stage2` on each formation's own type with `only=` its codes (all cacheable).
- The town and the radius stay in the browser: no API call to the site carries a position.
- **OpenStreetMap:**
  - Leaflet 1.9.4 is self-hosted in `static/vendor/leaflet/` (BSD-2 licence) and loaded by the map page only, never by
    the page shell or a CDN.
  - The tiles come from `tile.openstreetmap.org` (one constant, `CARTE_TILES`, to change provider), with the attribution.
  - The page says that OpenStreetMap's servers see the visitor's IP address, and that the profile and filters are not
    sent to them.
  - If the map cannot load, the list still works.
  - OpenStreetMap's tile servers are meant for moderate use. If the audience grows, switch `CARTE_TILES` to a tile
    provider.

**Red team** `scripts/redteam_carte.py` (C1-C10), via `tests/test_carte.py`:
- C1: zones = "Mon parcours", run in Node.
- C2: every drawn formation in exactly one group, and none without coordinates dropped from the list.
- C3: the filters against an independent Python reading.
- C4: the neutral layer by SQL.
- C5: OpenStreetMap hosting, attribution and the IP note.
- C6: hostile data, markers naming their zone, distinct shapes, wording, no position sent.
- C7: the wiring.
- C8: about 30 mutants built in memory, all caught (a mutant is skipped where the data cannot show it: no paid institution, no double licence, no non-Parcoursup link).
- C9: the apprenticeship layer re-derived by SQL (latest offer, not in SIES, once), no figure, status, type and mention vote,
  académie, the Parcoursup link only, and the card on hostile data in Node.
- C10: the merge re-derived by SQL (same UAI, same labels), both labels, the CFA listed on the map and the formation page,
  never apart; the card on hostile data.

## Each formation's own public report: doublettes and what the jury looks at (sprint "Rapports publics")

**What exists, checked before coding:**
- Every Parcoursup formation publishes a "rapport public" of its commission d'examen des vœux (a PDF). It contains tables
  per calling group, per bac type and mention, and per **doublette** (bac général) or specialty (techno, pro). Each table
  gives the candidates who confirmed the vœu, ranked, "en position de recevoir une proposition", and who accepted. The
  report also contains the jury's own texts:
  - its criteria, with their published importance;
  - the specialties it takes into account and their weight;
  - its eliminating criteria;
  - how files were examined;
  - whether an algorithm was used;
  - its advice to candidates.
- The Parcoursup site overwrites the reports at each campaign, and it was in maintenance during the probe. The **Internet
  Archive** keeps them: the archived fiche pages carry the exact report link (`g_ea_cod`, `g_ti_cod`, `c_ja_cod`), and the
  PDFs are archived at that link. The archive sorts query parameters, so the harvest lists them by PATH prefix.
- On the owner's report and on 10 probe reports (24 formations), the candidates who confirmed equal the SIES `nb_voe_pp`
  exactly. In 2025, "en position" also equals `ran_grp` per group. In 2024 it often differs, because the report is
  frozen on 11 July and SIES later. For IUT de Nice 2327 the parser gives 66 / 54 / 52 / 26 % (bac général) and 10 / 14 %
  (bac techno), the figures the owner showed.

**Pipeline:**
- `suptracker-rapports` (GitHub Action, the hosts are blocked in the sandbox) runs `scripts/rapports_harvest.py`:
  - CDX enumeration of every archived `telechargerRapportPublic` PDF (one row per distinct file);
  - download, then parsing by `scripts/rapports_parse.py` (pdfplumber table extraction: continuation pages, repeated
    headers, title rows, masked bac types; the jury's sections by their headings, never the signature);
  - CSVs plus `qualitatif.jsonl.gz` in `data/rapports/harvest/`.
  - `rapports.build` checks each report against SIES. The jury texts of the reports it keeps go to `data/rapport_textes.duckdb`, a
    file beside the warehouse that is built and committed with it. With the live harvest (about 12 000 texts, 19 MB), keeping
    them in the warehouse pushed it over the 95 MB guard.
  - It is resumable: each run stops after its time budget, and pushing `data/rapports/request.json` again continues it.
  - **Repair** (`"mode": "repair"`, `--repair`): the files left unread (a download answering 404, a damaged PDF) are tried
    again on every other capture of the same URL, newest first, as archived then rebuilt by qpdf (pikepdf). A rebuilt file
    is used only when COMPLETE: every page has text and the report's last section (the signature line) is there. Otherwise
    it stays "incomplet" and is never used, since a table cut by the damage could still pass the SIES check. Red team R7.
  - **Coverage.** The archive kept 5 408 distinct PDFs; 4 962 reports are verified after the repair (4 339 of the 14 252 formations of 2025): of the 32 files left
    unread, 7 were read on another capture, 8 rebuilt complete, 6 set aside as cut short, 11 had no readable capture.
    Parcoursup publishes no list of its reports: each one is linked from its formation's fiche, and only during a campaign.
  - **Live harvest** (`scripts/rapports_live.py`, mode `"live"`, and every day at 04:17 UTC on `main`): it reads every fiche
    of the latest cartographie session (about 25 000), follows its report link(s) and parses each PDF into the same harvest
    files (`source` = `live`), so the build verifies them exactly like the archived ones. While the fiches are closed
    (between campaigns), the run stops after three fiches and writes nothing; once they reopen (December), each daily run
    collects for up to 5 h 30 and the next one resumes (`data/rapports/live/fiches.csv`). A PDF the archive already had is
    not stored twice. The page credits the fiche ("lu le … sur la fiche Parcoursup"). Red team R8.
  - **Read again (2026-12-18).** The owner found 2026 reports (CPES Paris-Saclay, Tours géographie) behind the SAME links the
    first pass had read in November with their 2025 report: a fiche once read was never read again, so the daily runs found
    no new PDF. A fiche read before is now read again once its reading is a week old (`REFRESH_DAYS`), after the fiches
    never read; first those whose fiche already shows the 2027 campaign (read by the grids reader), whose link serves the
    2026 report. A failed re-reading keeps what the fiche had. A 2026 report is kept « pas encore recoupé » until SIES
    publishes 2026 (R9). The daily budget reads about 3 000 fiches: the 2027 fiches come first, the whole set in about ten
    days. Red team R8 (+ 4 mutants).
  - **Four at once, saved along the way (2026-12-20).** One fiche at a time (about 3.5 s each) read about 2 500 fiches in the
    daily 150 minutes, short of the weekly re-reading of ~26 000 fiches (~3 800 a day). The harvest now reads `WORKERS` = 4
    fiches at once, as the criteria reader already does: each worker keeps its own 1 s pause and the back-off on 429/5xx, so
    the load is at most 4 requests a second, and the results are merged one fiche at a time, in the order they were due (a
    PDF two fiches share is credited to the first). On 2026-12-20 a whole run's reading (2 972 fiches) was refused at its
    only push, at the end: the harvest files are now committed and pushed every 30 minutes through `git_push_retry.sh`
    (rebase, never forced). Since audit 11, PR 9, the reading itself never commits: it is cut in five parts, one after the
    other, each written by a job of its own (« Harvests that cannot write »). A push made with the workflow token starts no
    deployment: the site still updates once, after the run. Red team R11, MO5.
  - **Fiche archive (2026-12-18).** When a fiche shows the 2027 campaign, what it printed for 2026 (grid and weights,
    criteria, expectations, State label, fees, contact, printed rates) is kept under `data/fiches/archive/2026/` before
    the 2027 reading replaces it, so each campaign's fiche stays readable next to the SIES figures of the same year. The
    5,742 fiches already switched that morning were archived from the previous commit. Red team GR11 (+ 4 mutants).
  - **First full live pass (2026-11-08 to 2026-11-10, 2025 reports on dossier.parcoursup.fr, 4 runs).** All 26 509 fiches
    were read:
    - 16 090 link a report;
    - 8 812 link none;
    - 1 607 failed twice.

    The build verifies 13 215 reports (3 785 set aside by the SIES check). In 2025 that is 12 592 of the 14 252 formations
    (4 339 from the archive alone), and 9 776 of them have a per-doublette table.
  - **Not yet cross-checked (the owner's choice, 2026-11-09).** In December 2026 the fiches carry the 2026 reports, and SIES
    has not published 2026. Such a report is shown when it was read on the formation's live fiche, prints the formation's
    code in its tables and its counts hold together (confirmed > 0, en position <= confirmed); it carries the mark "pas encore
    recoupé avec les chiffres de 2026" on the doublette card, the jury card and in Mes vœux. Once SIES publishes 2026, the
    ordinary check applies and a report that does not match is dropped. An archived report is never shown unverified.
    Red team R9.
- `suptracker/rapports.py` (at build) keeps a report only when it is identified and verified:
  - the formation code is the one printed in its tables (2024 on), or the `g_ti_cod` of its link for older reports;
  - its confirmed candidates must equal the SIES `nb_voe_pp` of that code and session;
  - when several captures exist, the latest verified one is kept;
  - everything else is counted in `core.rapport_audit`.

**On the page:**
- **Tab "Y entrer", card "Selon votre bac".** A table "Dans cette formation, par doublette (rapport public SESSION)":
  - one table per bac route, giving the access rate as en_position / confirmed, with the published counts;
  - the student's doublette is highlighted, or the formation's own "Autres doublettes" row when it is not detailed;
  - masked routes are said to be unpublished.
  - This published figure replaces the per-formation ESTIMATE; the estimate stays only when the formation has no report.
- **New tab "Ce que regarde le jury".**
  - The criteria, by field, with an importance badge (a neutral ink scale, never a zone colour).
  - The specialties taken into account, with the student's own ones marked, and their weight.
  - Options and courses the jury names (maths expertes, maths complémentaires, DGEMC, langues anciennes, LV3, sections
    européennes, certifications), shown only as quoted sentences.
  - A student who follows maths expertes is told whether this report names them, never what that means for them.
  - Eliminating criteria, method, algorithm and advice, folded.
  - The source line gives the session, the capture date and a link to the archived PDF.
- **Mes vœux** shows the formation's published figure when its report exists.

**Red team** `scripts/redteam_rapports.py` (R1-R6), via `tests/test_rapports.py`:
- R1: the parser on the committed probe PDFs (SIES identity, a known table read cell by cell, no signature);
- R2: the selection rules on a crafted harvest built from the warehouse (unverified report rejected, wrong `g_ti_cod`
  rejected, latest capture, concours split);
- R3: the figures and the twins;
- R4: a Node render on hostile texts (escaping, labels, estimate replaced only by a published figure, source, caveat);
- R5: the wording and the register;
- R6: 14 mutants built in memory, all caught.

## Campagne suivante : le rapport du jury avant le ministère

Owner, 2026-12-19: « exploiter au max les données 2026 tout en respectant les méthodologies des années précédentes », with
« les taux calculés qui reprennent la même méthode que les taux officiels ».

- **What.** When the live harvest has read a formation's report of a campaign SIES has not published yet (`recoupe` false), the
  formation page of SIES's latest campaign shows « Campagne 2026 · rapport du jury » right under « Chiffres officiels du ministère ».
  It is served by `/api/formation` as `campagne_suivante` (`rapports.campagne_suivante`) and drawn by `campagneCard`.
- **Method = the official one.** Access rate = candidates ranked high enough to receive a proposal ÷ candidates who confirmed the
  vœu, phase principale (the report's totals). On 2025, where both exist, this ratio gives SIES's `taux_acces_ens` within one point
  for 99.94 % of 12,591 cross-checked reports, and its numerator equals `ran_grp1 + ran_grp2 + ran_grp3` for 99.89 %. Per bac: the
  same ratio over every line of the bac (its « Autres » bucket included), as the search cards read the latest report; a masked
  table gives no figure; fewer than 20 confirmed is « chiffre fragile ».
- **Shown with.** The counts, an « estimation » label (« calculé comme le taux d'accès officiel »), « pas encore recoupé avec les
  chiffres de 2026 », the previous campaign's official rate « pour comparer » (no arrow), the student's bac marked, the source link.
- **Display only.** No zone, prévision, Plan B or Mes vœux check reads it. Those move to 2026 when SIES publishes the campaign and
  2026 joins `config.YEARS`; the owner decided (2026-12-19) to make that switch during the vœux freeze too.
- **Red team** `scripts/redteam_campagne.py` (CS1-CS6: the method measured on the real warehouse, an independent re-derivation on
  crafted warehouses, the card in Node, wiring, 16 mutants, docs); `tests/test_campagne.py`.

## Campagne 2026 · fiche Parcoursup (rule 6, owner, 2026-12-18)

**Why.** Since the 2027 map opened (17 December 2026), each formation's Parcoursup fiche publishes its « selon mon profil »
figures of the 2026 campaign, bac by bac, before the ministry publishes 2026. They are official figures: quoted, never
recomputed, with their year.

**What.** `profil_officiel.suivante` (served as `fiche_suivante` by `/api/formation`) gives, on the page of the ministry's
latest campaign only, the fiche's rows of the latest campaign after it (`core.fiche_profil`, harvested by
`scripts/fiches_profil.py`), per bac: candidates, ranked, proposals and the rate as printed; a bac without any lycéen is left
out. The card « Campagne 2026 · fiche Parcoursup » comes right after the next-campaign report card:
- each bac's rate as the fiche prints it (no decimal, no estimate label: nothing is computed), « 1 281 sur 3 758 candidats ont
  pu recevoir une proposition »; fewer than 20 candidats = « moins de 20 candidats : chiffre fragile »;
- the student's bac first and marked « (votre bac) »;
- « Résultats passés, pas des chances d'admission », and the zones said to stay on the ministry's campaign;
- the source, « la fiche fait foi », and the link to the fiche (https only);
- on a phone with a profile, the student's bac and the caveat stay in sight; the other bacs and the source fold.

Display only: no zone, prévision, Plan B, Mes vœux or search code reads it (the indexable page quotes it since audit 11, PR 8). When the ministry publishes 2026 and
`config.YEARS` takes it, the card disappears by itself (the fiche's campaign is then the ministry's).

**Red team** `scripts/redteam_fiche_suivante.py` (FS1-FS6; `tests/test_fiche_suivante.py`): FS1 re-derives the block on crafted
warehouses (as printed, empty bac left out, latest campaign only, never on an older page, never once the ministry publishes);
FS2 (`--real`) every served row equals the harvested file; FS3 the card in Node (escaping, the year, quoted rate and counts,
fragile, the student's bac first, caveat, https link, phone fold); FS4 wiring and no figure module reading it; FS5 16 seeded
bugs (5 in the server, 11 in the card), all caught; FS6 docs.

## Found by search engines, and renamed SupCompass (sprint 17)

**The name.** The site is now **SupCompass** ("Sup" of Parcoursup + compass), the owner's choice. Every visible place says
so: page title, header, footer, API title, monitor user agent. The footer adds that the site is independent, not
affiliated with Parcoursup or the ministry. The Python package, folder, workflows and Vercel settings keep the technical
name `suptracker`, so the owner's settings keep working.

**The problem.** Every view lived after a `#` (`#/f/2882`), and search engines do not index those. Only the home page
existed for Google: about 14 000 formations and 1 100 jobs were invisible.

**What changed (`suptracker/seo.py`):**
- **`/formation/<code>` and `/metier/<MET.id>`** are real pages. Each one is the app shell with:
  - in its `<head>`: a title ("Licence - Portail Psychologie à Caen (Université de Caen Normandie) : taux d'accès 2025 | SupCompass"),
    a meta description (official figures and the caveat first), a canonical address, Open Graph tags and schema.org JSON-LD
    (`EducationalOccupationalProgram`, `Occupation`);
  - inside `<main id="view">`: a short server-rendered summary with the published access rate, admits and places (never
    recomputed), the "pas des chances d'admission" caveat, the jobs of the Onisep sheet and the other formations of the
    same filière in the académie, as plain links (they let a crawler move from page to page).
- The app then boots on that address and shows the full page (summary, tabs). Once the visitor navigates, the address
  goes back to `/#/…`, so the app's usual links stay the same.
- **`/sitemap.xml`** lists the 14 252 formations of the latest campaign and the 1 124 jobs (15 376 URLs, under the 50 000 limit).
  **`/robots.txt`** points to it. It keeps crawlers off search, vœux and stats, but leaves open the data the pages are
  rendered from: a crawler that runs the app must be able to load it. If that data cannot be loaded, the server summary
  stays, with the error shown above it, never in its place (Codex finding).
- **Indexing rules.**
  - A formation absent from the latest campaign is served with `noindex`.
  - A Vercel preview deployment is never indexed: `noindex` everywhere, `Disallow: /`, empty sitemap.
  - The canonical origin is the production domain Vercel declares (`VERCEL_PROJECT_PRODUCTION_URL`), never the visitor's `Host`.
- **Unknown addresses** answer an HTML 404 page with `noindex`; the API keeps its JSON errors.
- **Cache.** Pages are kept by the CDN for one deployment (`s-maxage`) and always revalidated by browsers (`max-age=0`),
  because they point to the current asset fingerprint. `HEAD` is answered (crawlers use it).

**Red team** (`scripts/redteam_seo.py`, run by `tests/test_seo.py` on the synthetic and the real warehouse): 11/11 checks.
- **G1.** The sitemap is re-derived from the warehouse: exactly the latest campaign's formations plus every job.
- **G2.** On formation pages, the figures in the title, description and body are the published ones and equal
  `/api/formation`; head tags, canonical and JSON-LD are present.
- **G3.** Job pages list every diploma of `/api/metier`, and their formation links point to real pages.
- **G4.** Hostile names are escaped everywhere, including the JSON-LD (no `</script>` can close it).
- **G5.** Malformed or unknown addresses return a 404 with `noindex`, never cached.
- **G6.** Older formations, previews and the canonical origin follow the indexing rules.
- **G7.** The router maps the two paths to the same views (run with Node) and returns to `/#/…` on navigation. A failed data
  load keeps the server summary.
- **G8.** The SupCompass name and the independence notice are present; "SupTracker" appears nowhere a visitor reads.
- **G9.** The cache policies hold.
- **G10.** 24 mutants are each caught. They are built in memory: the red team never writes a source file, so the
  parallel test workers are safe.
- **G11** (`--browser`). On a phone, light and dark, the app boots on these addresses with 0 JS errors. Without
  JavaScript, and with `/api/` blocked, the server summary stays readable.

**For the owner after the merge:** declare the site in Google Search Console and submit `/sitemap.xml` (steps in the PR).

## The working pages in the same format (UI lot 3)

Lot 3 brings the lot-2 rules (summary first, detail folded, state by form and colour) to the four pages a student uses to
build a list.

**Measured on a phone (iPhone 13), before → after:**

| Page | Before | After |
|---|---|---|
| Recherche (« licence psychologie », 103 results) | 11.1 screens | 5.7 screens (20 results per page on a phone, 40 on a wide screen) |
| Mon parcours, positioning step (Licence Sciences juridiques, 270 formations) | 39.7 screens | 14.5 screens (20 rows first, then « Afficher les … formations ») |
| Mes vœux (4 vœux) | 3.1 screens, the table cut on the right | 3.6 screens, nothing cut, the zone counts first |
| Comparateur (3 formations) | 3.0 screens, labels squeezed | 2.8 screens, the label column stays in place |

**What changed:**
- **Mes vœux:** "Lecture de votre liste" is the summary card: one tile per zone (sécurité, cible, ambitieux) with its count
  and the zone's own colour, plus "Autres". The list becomes one block per vœu on a phone, each figure with its label
  (zone, access rate, "votre mention ou moins", places); the "how to add" note moves to the end.
- **Mon parcours:** once a profile is stored, the form folds under one line ("bac général · SES + HGGSP · mention assez bien
  · académie de Normandie", Modifier). The positioning table shows 20 rows first, one labelled block per formation on a phone.
- **Recherche:** 20 results per page on a phone; the session and number of campaigns become plain text instead of two badges.
- **Comparateur:** the label column is pinned while the formations slide; a one-line hint says so on a phone.

Every caveat and every red-team-checked string is unchanged. Plan B, the pin buttons and "Voir un plan B" work as before
(their red teams pass unchanged).

**Red team** (`scripts/redteam_ux.py`):
- **X14.** Run with Node: the zone tiles use the zone tokens and count each zone, the profile line is escaped, 20/40
  per page. Static: every figure of the stacked tables keeps its label, the profile folds when stored, 20 rows first,
  the comparator column is sticky. The phone CSS hides the header row.
- **X15.** 9 mutants, each caught: accent instead of zone colour, unescaped profile, a lost label, profile never folded,
  every row at once, 40 results on a phone, header row shown, comparator column not pinned.
- **X7** (`--browser`) now fills a profile, a list and a comparator basket, then measures Mes vœux, the comparator and
  Mon parcours on a phone: summary tiles present, profile folded, header rows hidden, search at most 8 screens.

## From the licence to the master, side by side (sprint 16, licence page)

A licence page gets a card **"De la licence au master : chaque master côte à côte"** (`suptracker/licence_master.py`,
tables `core.master_onisep` and `core.metier_axes`). For every master mention of the licence's university in the same
B1 discipline (the sprint-7 link, MonMaster latest session), one row brings together what earlier sprints showed apart:
- **MonMaster:** admits (people) and vœux (applications summed over programmes, not people); never a ratio of the two.
- **InserSup (sprint 8):** the same university's master with the same title, latest national class: salaried employment
  at 18 months among the leavers; pooled classes flagged; a master published in parts gets no figure; "taux non publié"
  when masked.
- **Onisep:** the jobs of the national master sheet with the same title ("master mention X"). The sheet belongs to the
  diploma, not to this university.
- **Sprints 13-15 for those jobs:** the RANGE of the ILO task scores and of θ over every code of every job, and the
  COUNT of jobs per 2030 reading. A job's 2030 class is a fixed rule: every read family says "débutants insuffisants" →
  insuffisants; every one says "débutants nombreux" → nombreux; otherwise incertain; no family read → sans projection.
- **Landmarks** (fixed rules), only when two ranges are DISJOINT: the master's jobs vs the licence's own Onisep jobs
  (ILO all below / all above; θ all above / all below). Overlapping ranges say nothing. Never an average, never a single score.

**What we checked first:**
- MonMaster mention ↔ Onisep sheet by national title: 200 of 315 mentions by exact title, plus 5 with two explicit
  spelling rules ("STAPS:" written out, "(MEEF)" dropped) and 1 recovered by the red team (a curly apostrophe, see below).
  Other mentions (MEEF 2nd degré, LLCER, droit pénal, ...) have no Onisep sheet: "métiers non documentés".
- InserSup ↔ MonMaster at the same university by title: 85 % of the latest class's masters.
- Per-job axes cost 58 ms each: they are computed once at build (`core.metier_axes`, about 1 min); a page answers in ~0.1 s.
- Coverage: 298 of 330 sampled licences get the card; of 5,116 master rows, 81 % have documented jobs, 4,650 an insertion
  figure, 230 a landmark.

**Red team** (`scripts/redteam_licence_master.py`, run by `tests/test_licence_master.py`): 7/7 checks and 16/16 mutants
caught on real data (a crash counts as missed).
- **L1.** Mention → sheet re-derived with an independent normalisation. It caught a real bug: the curly apostrophe of
  "… DE L’ESPACE" was dropped ("lespace"), so the mention lost its sheet; the key now treats it as a separator.
- **L2.** Per-job axes re-derived from the job page for all 1,124 jobs.
- **L3.** Serving re-derived on 114 licence cards (1,864 rows): mentions and counts, insertion, jobs, ranges, counts, landmarks.
- **L4.** Coverage. **L5.** The card run with Node on hostile data (escaping, units, years without a thousands separator,
  "taux non publié", wording). **L6.** Upkeep.
- **L7.** Mutants: apostrophe dropped, spelling rules dropped, fuzzy prefix links, 2030 class from one family, θ range
  cut, ILO range averaged, insertion from another university, landmark on overlapping ranges, and 8 page mutants.
- On a phone the table becomes one block per master (`table.lm`), the column name before each value.

## Generative AI and the job's tasks (sprint 15, job page)

The job page gets a card **"L'IA générative et les tâches du métier"** (`suptracker/ia_exposition.py`, tables
`core.ia_oit_isco` and `core.ia_rome_tag`). It comes from two files committed by the owner:
- **ILO 2025** (Gmyrek, Berg et al., Working Paper 140, CC BY 4.0): 3,265 ISCO-08 tasks of 427 unit groups, each scored
  0-1, and per group the PUBLISHED mean (2 decimals), standard deviation and exposure class (not exposed, minimal
  exposure, exposed gradient 1 to 4);
- **France Travail ROME 4.0 tags**: the "Transition numérique" tag per ROME sheet (Oui 213, Non 1,331, not assessed 379).

**What we checked first:**
- **Published values are served.** The published mean equals the rounded mean of the tasks for 98.8 % of codes (4 ties
  at .005). One real upstream inconsistency: ISCO 7126 (0.18 published, its tasks average 0.15); we serve the published
  value and the red team names it.
- **The classes are not cut-offs of the mean alone.** The ILO class also uses the spread between tasks: the 4 exposed
  gradients are ordered bands of the mean (G1 0.28-0.39 … G4 0.60-0.70), but two close means can get two classes. The
  card says so.
- **Coverage.** 389 of the 397 unit groups our jobs reach have an ILO score (missing: armed forces 0110 / 0210 / 0310,
  1439, 3139, 3435, 5249, 7319). 913 of the 928 jobs with a usable ROME code get at least one score (98.4 %).

**On the page:**
- One row per 4-digit ISCO-08 code of the job (sprint 13, through job titles), main codes first, with the count of job
  titles behind it, the ILO class and the published mean ("0,53"); a code without an ILO score says so.
- The RANGE of the published means ("de 0,43 à 0,60 sur 1"), never an average, never a composite with sprint 14's figures.
- The France Travail tag of each ROME sheet, as a fact.
- The wording: a technical potential of the TASKS, not a forecast of job losses nor a risk for the student; an exposed
  job is more often transformed than replaced.
- **Human complementarity θ** (second part, `core.ia_theta_onet`, `core.ia_theta_lien`): the IMF method (Pizzinelli
  et al. 2023) rebuilt from O*NET 31.0 per the owner's guide. 11 Work Context elements on the CX scale (1-5 → 0-100,
  Degree of Automation reversed), 5 dimension means plus the Job Zone (20 × zone), θ = mean of the 6 dimensions.
  - It is an ADAPTED estimate (reliability C), never the IMF 2023 score: O*NET 31.0 merged Job Zones 1 and 2 (code 2),
    and the outdoor element is the guide's proxy (4.C.2.a.1.c).
  - Data check: 911 occupations with 11/11 CX values, one per occupation × element; the 5 with a suppressed element get
    no θ (906 left). The lowest is 51-9031 Hand Cutters and Trimmers (0.38), the IMF's own lowest occupation (0.31 there).
  - It reaches ISCO-08 only through official tables: O*NET-SOC 2019 → SOC 2018 (O*NET), SOC 2018 → SOC 2010 (BLS,
    November 2017), SOC 2010 → ISCO-08 (BLS). 1,380 links; 2 occupations the BLS maps only to 3-digit groups stay unlinked.
  - 391 of the 397 unit groups our jobs reach get θ. Each code shows the RANGE over its US occupations and their count
    (median width 0.05, at most 0.28), never an average, never combined with the ILO score.
- **C-AIOE is not computed.** The Felten AIOE appendix (SOC 2010, registered) is centred-reduced (values down to −2.67);
  the guide forbids the IMF correction on such a scale.

**Red team** (`scripts/redteam_ia.py`, run by `tests/test_ia_exposition.py`): 9/9 checks and 25/25 mutants caught on real data
(a mutant that crashes counts as missed).
- **I1.** The ILO file re-read with openpyxl: stored mean, sd, class and task count; task means re-derived (only the
  known 7126 differs); exposed gradients are ordered bands.
- **I2.** Tags re-read: stored values equal; only Oui, Non or not assessed.
- **I3.** Serving: exactly the job's 4-digit ISCO codes, published values, min / max range, no average, unscored codes
  listed, main codes first.
- **I4.** Coverage.
- **I5.** The card is run with Node on hostile data: escaped, wording, two decimals, unscored codes, no alarming words.
- **I6.** Upkeep: register, methodology, feature, warehouse size.
- **I7.** Mutation test: re-computed means served, 2023 scores served as 2025, gradient shifted, Transition écologique
  read as the digital tag, partial ISCO codes served, range collapsed to an average; for θ: automation not reversed,
  outdoor element swapped, 12 variables weighted equally, Job Zone read on a 1-5 scale, suppressed elements kept, response
  shares (CXP) read as scores, SOC 2018 code taken as SOC 2010, 3-digit groups padded, θ range collapsed; 10 page mutants.
- **I8.** θ re-derived with the `csv` module from the guide's formula; plausibility against the IMF's lowest occupation.
- **I9.** The official chain re-read with openpyxl and xlrd: stored links equal, 4-digit ISCO only.
- `tests/test_ia_exposition.py` also checks the guide's worked example (θ = 415 / 600).

## Hiring planned in 2026 (BMO, sprint 14 follow-up, job page)

A second card, **"Les recrutements prévus en 2026"** (`suptracker/bmo.py`, table `core.bmo_metier`), gives the
short-term context. It comes from France Travail's "Besoins en main-d'œuvre" survey: employers' declared hiring
INTENTIONS for the year (not job offers, not hires), and how many they expect to be difficult. It says nothing
about 2030.

**What we checked first:**
- **The data's finest level.** The owner's workbook keeps France Travail's open-data base at its finest level: job ×
  employment area (× local committee in 2026), with "*" where a value below 5 is masked.
- **Totals re-summed independently.** The France totals are re-summed here from those 53,786 cells, and equal the
  workbook's own France sheet for all 217 jobs.
- **Codes.** The jobs are FAP-2021 228 codes with the Dares labels, so a job reaches them through sprint 13's
  FAP-2021 families.
- **Masked cells.** 24 % of the 2026 project cells are masked and count as 0. Every total is therefore a floor
  ("au moins"): 2.24 million published projects against about 2.3 million announced. In 2025 the published total
  covers 98.7 % of France Travail's official figure.
- **No 2025 comparison.** In 2026, areas are split into local committees, so more cells are masked and the floors fall
  for that reason alone. A drop would be partly an artefact.

**On the page:**
- One row per FAP-228 family of the job (every family when it depends on the qualification).
- Each row gives "au moins N" projects, the share expected to be difficult and the share seasonal, next to the all-jobs
  shares (43 % and 32 %).
- A share is flagged **fragile** when the masked cells could move it by more than 5 points, if each masked cell held
  up to 4.
- 878 of the 928 jobs with a usable ROME code get figures (94.6 %).

**Red team** (`scripts/redteam_bmo.py`, run by `tests/test_bmo.py`): 7/7 checks and 12/12 mutants caught on real data.
- **B1.** Sums re-derived with openpyxl from the basin cells; they equal both the stored table and the workbook's
  France sheet.
- **B2.** Consistency, codes and labels.
- **B3.** Serving: families, shares, fragility, national reference.
- **B4.** Coverage.
- **B5.** The card is run with Node on hostile data: escaped, wording, floors, fragile badge, no 2025 comparison.
- **B6.** Upkeep.
- **B7.** Mutation test: masked cells counted as 5, 2025 served as 2026, wrong denominator, 341 code instead of its
  228 parent, fragility never flagged, masking bound ignored, and 6 page mutants.

## Employment to 2030 (sprint 14, job page)

The job page gets a card **"L'emploi dans ce métier d'ici 2030"** (`suptracker/emploi2030.py`, table
`core.m2030_famille`). It comes from the Dares / France Stratégie projections "Les métiers en 2030" (2022), annex 4,
synthesis tables A and B, committed by the owner.

**What we checked on the real workbook first:**
- 79 FAP-2009 families at the 87 level. For each: 2019 employment, and over 2019-2030 the net job creations,
  end-of-career departures, positions to fill, young entrants, and the potential imbalance (positions − entrants) in
  the reference scenario and in 4 variants. Every row satisfies creations + departures = positions and
  positions − entrants = imbalance; table B is table A divided by 2019 employment.
- Six worker families are only published inside their domain: D0Z + D3Z and F0Z..F3Z. Their group is the domain
  minus its published families, which adds up on every column; it is shown as **calculated**. Craftsmen (K0Z) are
  mixed with elected officials and clergy in "Autres": no figure.
- There is no figure beyond 2030. No official projection per job exists for 2035, so the page says so and invents none.

**On the page:**
- A job reaches its families through its official codes (sprint 13): ROME → FAP-2009 → 87-group. When the family
  depends on the qualification of the post, every family is shown with its own figures.
- Figures are rounded to the thousand, with signs. The imbalance is shown as the range of the 5 scenarios, with the
  reference value.
- A fixed rule reads the range: positive in all scenarios = "les jeunes débutants ne suffiraient pas"; negative in
  all = "plus de débutants que de postes"; otherwise "on ne peut pas conclure".
- The card states that this is a projection under assumptions, not a forecast or a promise, and that the figures
  belong to the whole family.
- 906 of the 928 jobs with a usable ROME code get figures (97.6 %).

**Red team** (`scripts/redteam_emploi2030.py`, run by `tests/test_emploi2030.py`): 7/7 checks and 15/15 mutants
caught on real data.
- **E1.** Values re-read with pandas; the identities are checked.
- **E2.** The groups are re-derived; K0Z gets no figure.
- **E3.** Serving: the families are exactly the job's 87-groups; the range and the reading rule are checked.
- **E4.** Coverage.
- **E5.** The card is run with Node on hostile data: escaped, wording, readings, rounding, signs, no 2035 figure.
- **E6.** Upkeep.
- **E7.** Mutation test: column order, group base, reference-only range, a single family picked, reading on one
  scenario, unmapped groups, craftsmen given the "Autres" figure, and 8 page mutants.

## The official codes of a job (sprint 13, job page)

Each job page (`#/metiers/<id>`) ends with a card **"Les codes officiels de ce métier"**. It is the job reference
that sprints 14 (employment to 2030) and 15 (AI task exposure) read their figures through. It shows codes, not
figures about the job market.

**Where each link comes from** (`suptracker/nomenclatures.py`, tables `core.nomen_*`, all from files the owner
committed under `data/sources/`):

| Link | Official table | Kind |
| --- | --- | --- |
| job → ROME | Onisep job sheet (every ROME code, sprint 12) | code to code |
| ROME × qualification → FAP-2021 | Dares, `Table_passage_ROME_Qualif_to_FAP2021` | code to code |
| ROME × qualification → FAP-2009 | Dares SAS program `passage_fap2009_romev3.txt` (the Dares xls is the cross-check) | code to code |
| ROME × qualification → ISCO-08 | Dares PCS 2020 job titles joined by title to the Insee ISCO codification (G44) | through job titles |

**What we checked on the real files first:**
- **FAP families.** All 532 ROME codes are in the Dares table. For 282 of them the FAP-2021 family depends on the
  qualification class (0 not specified, 1-3 workers, 4 independent, 5-6 employees, 7 technicians, 8 supervisors,
  9 engineers and executives). Every family is shown with the classes it applies to; none is picked for the student.
- **FAP-2009.** The SAS program and the Dares xls give the same 5,310 (ROME, qualification, family) rows. Their
  qualification classes are France Travail's (4 = highly qualified worker), not the FAP-2021 ones: the page never
  names them with FAP-2021 names.
- **ISCO-08.** 97.1 % of the 107,050 Dares job titles find their Insee code. G44 codes a title per employment
  status; the status follows the qualification class.
  - A ROME code has several possible ISCO codes; each comes with the number of DISTINCT job titles behind it.
    No weight is published along this path, so this count is never shown as a share of jobs.
  - Some titles only allow a partial code (2100 = sub-major group 21). It is shown as `21xx`, with no label invented.
- **Coverage.** Of the 1,124 Onisep jobs, 928 have a known ROME code. Per job, the median is 2 FAP-2021
  families, 1 FAP-2009 family and 4 full ISCO codes. 193 jobs have no ROME code; the page says so.

**Jobs without an Onisep ROME code** (196, owner's choice: link them by their name).
- A job name equal to a Dares job title gives that title's ROME code (30 jobs). Otherwise, a name equal to a France
  Travail appellation (ROME tree, `*rome_arboprincipale*.xlsx`) gives its code (10 more jobs).
- The tree is ROME 4.0 (1,923 sheets): only the 532 codes the Dares tables know are kept. A newer code would have no
  FAP nor ISCO link.
- Homonyms the owner reviewed (`nomenclatures.TITLE_LINK_OVERRIDES`, reason shown on the page): "énergéticien/ne" (a
  boiler-room operator on its Onisep sheet) gets I1308 by its ROME appellations; "secrétaire des Affaires étrangères"
  gets K1405 like "diplomate"; "économe de flux" stays unlinked (its ROME 4.0 sheet has no Dares link). Result: 27 jobs by
  Dares title, 10 by appellation, 2 by reviewed analogy (39).
- The Onisep code always wins; one method per job. These links are less sure and the page says so, with the
  method's check measured at each build on the jobs whose Onisep code is known: Dares titles find a right code for
  356 of 420 jobs, appellations for 341 of 382. Homonyms explain the misses (an "énergéticien" engineer matches the
  well-being title).
- 157 jobs stay unlinked (armed forces, State and Senate bodies, recent jobs whose ROME 4.0 code has no Dares link).

**Red team** (`scripts/redteam_nomenclatures.py`, run by `tests/test_nomenclatures.py`): 8/8 checks and 24/24
mutants caught on real data (N8 re-derives the name links, checks the Onisep code always wins and the page flags them).
Its first runs found two bugs: the Dares CSV files are Windows-1252, not Latin-1 (`’` and `œ`
became invisible control characters), and the curly apostrophe was dropped before the join key was folded. No title in use
carries either today, so the red team checks both with witness inputs.
- **N1.** Every stored table equals the raw file re-read with pandas; FAP-2009 SAS = xls row for row.
- **N2.** ROME → ISCO is re-derived independently (pandas merge, independent status rule): same 57,215 rows.
- **N3.** Cross-check by another official path, ROME → FAP-2021 → PCS 2020 (Dares, probabilistic) → ISCO (Insee
  matrix): the two ISCO sets meet for 97.6 % of ROME codes. The Dares title and ROME tables agree on the family for
  99.8 % of rows.
- **N4.** Serving: the qualification classes are covered exactly once; FAP-2009 classes carry no FAP-2021 name;
  title counts are distinct; partial codes carry no label; odd and unknown codes are handled; each job page carries
  the codes of its own ROME codes.
- **N5.** The card is run with Node on hostile data: everything is escaped, no percentage, the wording is present.
- **N6.** Upkeep: the source register, the methodology, `xlrd` in the pipeline requirements, a safe empty build,
  the warehouse under 95 MB (72.9 MB).
- **N7.** Mutation test: wrong status column, unfolded titles, the qualification-dependent FAP-2009 format ignored,
  every code taken as a full unit group, non-distinct counts, wrong "toutes qualifications", families dropped,
  a Latin-1 reading, a weaker fold, and 8 page mutants.

## From a job to the formations (sprint 12, `#/metiers`)

**What the student sees.** A "Métiers" page in the menu. The student types a job and the matching Onisep jobs appear as they type. Matching is insensitive to accents and case, and works on masculine and feminine forms and on the Onisep synonyms: "infirmière", "gestionnaire de paie", "développeur web" all find a job. When no job contains every word, the closest ones are shown and labelled as such.

A job page lists:
- the diplomas whose Onisep sheet cites the job, from the lowest level to the highest, each flagged "accessible avec ce diplôme" or "après une poursuite d'études";
- under each diploma, the Parcoursup formations of the latest campaign that prepare it, with access rate, places and "Ajouter à mes vœux";
- "Mon académie seulement" as an option: the académie stays in the browser.

From a formation page, each job of the "Les métiers visés" card has a "formations" link. The job page then shows that formation first ("la formation que tu regardais"), even beyond the 40 rows displayed.

**Design (`suptracker/metiers.py`, `GET /api/metiers`, `GET /api/metier/{id}`).**
- **The jobs card read backwards.** Same Onisep sheets, same link (`onisep.match`), same access flag. Both pages always agree; red team M3 checks it both ways.
- **The diploma level now comes from the matched Onisep sheet itself** (`onisep.sheet_level`), not from the filière. The sprint-8 card assumed every BTS was bac+2, but the BTS orthoprothésiste and podo-orthésiste last 3 years ("bac + 3"). On those pages a bac+3 job was wrongly shown "après une poursuite d'études". Fixed for both pages; the filière's usual level is only a fallback.
- **All of a job's codes and labels are kept.** The Onisep parsing keeps every ROME code of a job (34 jobs have several; up to 4) and every masculine, feminine and synonym label: `core.onisep_metier_rome`, `core.onisep_metier_libelle`.
- **Privacy.** The catalogue (1,124 jobs, 51 KB compressed) is sent whole by a route that takes no parameter and is searched in the browser: what a student looks for never reaches the server. Both routes are public and cached by the CDN; no audience event is recorded beyond the page view.
- **Wording.** The list is national: an establishment is listed because it prepares the diploma, not because its students do the job. It is not a promise of a job. Formations are listed by académie and town, never by chances.
- **Coverage on real data.**
  - 981 of the 1,124 jobs are linked to at least one diploma; 331 of them reach Parcoursup formations.
  - The other 650 are reached only through diplomas outside Parcoursup (masters, engineering and other schools, CAP…), and their page says so.
  - 143 jobs have no diploma at all.

**Upkeep.**
- **Source register.** Every file committed for the Horizon 2030 sprints is registered with the new status `depose`, its sprint and its role (source, context, or cross-check only), so red team F9 stays green.
  - The status means "committed, not ingested yet".
  - The sources page shows "déposée, pas encore intégrée · étape N".
  - A pattern that matches no committed file is now caught.
- **Monitor.** It retries twice, 2 s apart, when the CDN is still filling right after a deployment. An answer never served from the cache stays red.
- **Deployment.** `data/sources/` was already outside the Vercel bundle (`.vercelignore`); red team M7 now guards it.

**Red team (`scripts/redteam_metiers.py`, run in CI by `tests/test_metiers.py`).** On the real data, 8/8 checks pass and 16/16 mutants are caught.
- **M1.** The raw XML is re-read: every ROME code and every label.
- **M2.** 97 job pages are re-derived from the raw links: diplomas, formations, flags, status, order.
- **M3.** 322 job ↔ formation pairs are checked both ways.
- **M4.** The page's own JavaScript runs under Node:
  - truth queries, typed with and without accents;
  - accent and case invariance;
  - close matches never outranking full ones;
  - hostile queries.
- **M5.** API: no parameter, cache headers, malformed ids, no audience event.
- **M6.** Page: escaping, noopener, wording, ODbL credit, race guard, the formation the student came from pinned, wiring.
- **M7.** Upkeep.
- **M8, mutation test.**
  - Page: unescaped strings, noopener, the three caveats, the race guard, the pin, the card's link.
  - Search: accents kept, synonyms ignored, an empty query matching everything.
  - Data and deployment: inverted flag, a dropped formation, the filière's level instead of the sheet's, `data/sources` back in the bundle.

The first red-team run found:
- the 3-year BTS level bug;
- the formation a student came from lost at rank 86 of 86;
- an all-words-only search that found nothing for "développeur web";
- a misleading "après le bac+3" for school diplomas such as aide-soignant;
- literal combining characters in the accent-stripping regex, which hid the mutant meant to test it.

**UI check (Playwright):** search and job pages in light, dark and mobile; the link from a formation card; no request carries the query. 0 JS errors, no horizontal page scroll.

## Scale: CDN cache, lighter answers, one CI run, live monitoring (sprint 10)

**Measured first (real warehouse, before the sprint).**
- **Mon parcours.** A type can hold 3,096 formations (BTS services). Its positioning answer weighed 5.9 MB, 634 KB compressed, and took 0.65–1.3 s.
- **Caching.** No answer was cacheable by Vercel's CDN, so every visit ran the Python function again.
- **Assets.** The versioned front-end files (`app.js?v=…`) were re-validated at every visit.
- **CI.** Every push to a pull-request branch ran the 23-minute suite twice (push + pull_request).

**Design.**
- **One cache policy per route (`suptracker/cache.py`, applied by a middleware).**
  - Public data answers (formation pages, lineage, comparator, positioning, Plan B, meta…) are `public, max-age=300, s-maxage=86400, stale-while-revalidate=86400`. The Vercel CDN serves a repeated URL without running the function, and drops its cache at each deployment.
  - **Never shared-cached:** routes that record an audience event (search), personal lists ("Mes vœux"), the beacon, the dashboard, `/api/version`, health checks, every error (non-200) and every unknown route.
  - Versioned assets are `immutable` for a year, but only with the live fingerprint.
- **The "Mon parcours" count moves to the page.** A CDN hit would skip a count made by the server, so the page now sends `journey` (`stage1` / `stage2`) through the beacon, validated on a closed list. The dashboard is unchanged.
- **Lighter positioning answers.** `journey.public_stage2` drops 13 fields the page never reads and rounds numbers to 6 decimals. The rounding is guarded: a value close to a printed half-step keeps its full precision, so no printed number changes. Zones are computed before, on full precision. Plan B and "Mes vœux" use the full rows. Result: −26 % compressed on BTS services (634 → 471 KB).
- **CI.**
  - `main` runs on push; branches run through their pull request. A newer push cancels the older run.
  - The tests run in parallel (`pytest-xdist`, one file per worker), with a pip cache.
  - The red teams that measure time (analytics R16, Plan B B11, search R12) run alone afterwards. The first CI run of this sprint ran Plan B in parallel and its p95 latency rose to 1.26 s; red team S6 now finds every red team that calls the clock and requires its test in the serial step.
- **Live monitoring.** `.github/workflows/suptracker-monitor.yml` runs `scripts/monitor.py` every 6 hours against the repository variable `SUPTRACKER_URL`. It checks:
  - readiness;
  - that the page points to the live assets, and that they are immutable;
  - search;
  - a formation page (shared-cached) and "Mes vœux" (never shared-cached). Each is asked twice and judged on Vercel's client-visible `x-vercel-cache` (HIT/STALE), because Vercel consumes `s-maxage` and strips it from the response (Codex review); off Vercel, the monitor reads `Cache-Control`;
  - the positioning, with time limits.

  The monitor sends `DNT: 1` and a robot user agent, so it is never counted in the audience. A red run makes GitHub e-mail the owner.

**Red team (`scripts/redteam_scale.py`, run in CI by `tests/test_scale.py`).** On the real data, 7/7 checks pass and 14/14 mutants are caught.
- **S1.** Every one of the 25 GET routes has a policy and a working sample request.
- **S2.** Every route is CALLED with the audience recorder patched: the only route that records (search) is never shared-cached, and neither is "Mes vœux".
- **S3.** Headers as served: errors, unknown routes and POST are `no-store`; assets are immutable only with the live fingerprint; no cached answer sets a cookie.
- **S4.** On 13,910 real rows: the dropped fields are never read by the page, no zone changes, and no printed number changes. The printing is reproduced exactly as the browser does it (`toLocaleString` rounds the exact binary value half away from zero).
  - The first version rounded without the guard. The red team found 78 printed numbers that would have changed (74.4 % shown as 74.5 %), which led to the guard.
- **S5.** Plan B and "Mes vœux" keep full rows; the page sends both counts; hostile beacons are rejected; the dashboard key is written; the server no longer records.
- **S6.** Workflows: CI on push only for `main`, stale runs cancelled, every timed red team serial, the monitor scheduled. The monitor passes against the app and behind a simulated Vercel CDN that strips `s-maxage` (the first version failed there, found by Codex), and fails on a site that is down, where Vercel never caches the formation or serves "Mes vœux" from its cache, serves an old front-end, has non-immutable assets or shares "Mes vœux".
- **S7, mutation test.**
  - Cache policy: search or "Mes vœux" shared-cached, a route without a policy, errors cached, assets immutable whatever their version.
  - Lighter answers: a read field dropped, coarse rounding, rounding without the guard.
  - Audience: the page's count rejected.
  - Workflows: CI on every branch push, no cancellation, the analytics or Plan B timing check in parallel, the monitor unscheduled.

**UI check (Playwright):** "Mon parcours" on BTS services with the lighter answer (table, inline Plan B, adding to "Mes vœux"), in light, dark and mobile. 0 JS errors, no horizontal page scroll, and both `journey` beacons sent.

## "Mes vœux": the student's list, read for the current profile (sprint 11, `#/voeux`)

**What the student sees.** A "Mes vœux" page in the menu (with a counter) holds up to 10 formations, as on Parcoursup. A vœu is added from:
- a formation page ("Ajouter à mes vœux");
- the "Mon parcours" table or matrix;
- a plan B.

For the CURRENT profile (series, specialties, mention, académie of "Mon parcours"), each vœu shows:
- its zone;
- the access rate (official for bac général, "accès estimé pour ta série" for techno and pro);
- where the student's mention sits among the admitted;
- the places;
- a "Voir un plan B" button.

A "lecture de ta liste" counts the zones and prints fixed messages:
- no sure safety vœu;
- more than half ambitious or out of profile;
- an out-of-profile vœu;
- a vœu not open to the series;
- vœux that cannot be placed;
- no target vœu;
- otherwise "balanced".

The page says that Parcoursup vœux are not ranked, and that zones never combine into a chance of admission.

**Red-team review of the previous list ("4 · Ma liste de vœux simulée" in "Mon parcours"), which this sprint replaces.**
- Zones were frozen when a vœu was pinned: after a change of mention or specialties, the reading was stale.
- An *uncertain* safety vœu counted as safe, while Plan B rejects it.
- Vœux not open to the series raised no warning.
- Bac techno and pro saw "Taux d'accès" over an estimated rate.
- Vœux could only be added from "Mon parcours".

The old list is migrated once, codes only, and re-read for the current profile.

**Design (`suptracker/voeux.py`, `GET /api/voeux`).**
- **Same zones as everywhere else.** Each vœu is placed by `journey.stage2` restricted to the listed codes (`only=`). Every row is computed from its own lineage, so the row is identical to the full type's row (red team V2) and 30× faster. A zone here is therefore the zone of "Mon parcours" and of Plan B.
- **Coverage.** On real data, 93 % of the 2025 formations can be placed: all CPGE, BUT, IFSI, EFTS, PASS and schools, 99.6 % of BTS, 97.7 % of licences, and 46 % of "Autre formation". The others are "non situés", with the reason given.
- **Counts only.** The reading only counts zones. Nothing is multiplied, and the page never shows a chance of getting at least one vœu: the vœux are not independent, and the zones describe past admitted cohorts. An uncertain safety vœu does not count as sure.
- **Privacy.** The list stays in the browser (`localStorage`, codes only, validated, deduplicated, capped at 10). The page sends the codes and the profile, as "Mon parcours" and Plan B already do. The endpoint records no analytics event; only the page view "voeux" is counted, like any page.

**Red team (`scripts/redteam_voeux.py`, run in CI by `tests/test_voeux.py`).** On the real data, 6/6 checks pass and 18/18 mutants are caught.
- **V1.** 196 vœux × 4 profiles get exactly the full-type stage2 zone, uncertainty, rate and position, and Plan B's target zone.
- **V2.** The `only` restriction changes no row.
- **V3.** The reading is re-derived with the red team's own rules on 400 synthetic lists and the real ones; the counts add up.
- **V4.** The API rejects hostile input: 11 codes, SQL-like or non-numeric codes, missing or equal specialties, an unknown mention or series. Duplicates are kept once, unknown codes are flagged, no analytics event is recorded, and the mention changes the zones.
- **V5.** The page escapes every string and validates the stored list, guards against the navigation race, and has the wording (no chance, no ranking, privacy). It has a message for every rule and the wiring (menu, route, formation-page button, analytics route).
- **V6, mutation test.** An uncertain safety counted as sure, "half" read as "more than half", closed vœux not flagged, the all-series position, duplicates kept, no cap, series ignored, mention frozen, and 10 UI mutants.

**UI check (Playwright):** light, dark and mobile, with the old list migrated (one entry tampered) and vœux added from formation pages, "Mon parcours" and a plan B. 0 JS errors, no horizontal page scroll.

## The jobs a diploma leads to (sprint 8 follow-up, Onisep, formation page)

**What the student sees.** A card "Les métiers visés" on BTS, BUT, licence, IFSI and EFTS pages. It lists the jobs Onisep links to the diploma, each with a link to its Onisep sheet. Each job is flagged "accessible avec ce diplôme" or "après une poursuite d'études", by comparing the job's minimum access level with the diploma's level (BTS bac+2; BUT, licence, IFSI, EFTS bac+3). Jobs with no published level get no flag. The card says that the list is national and belongs to the diploma, not to this establishment, that it is not a promise of a job, and credits "Source : Onisep, Idéo (licence ODbL)". When a diploma has several sheets (BTS options), the card says the jobs come from all of them.

**Data (`suptracker/onisep.py`), checked on the real files before the design.**
- **Source.** Onisep Idéo open data: "Idéo-Fiches formations" (2,397 diploma sheets, 7,040 diploma → job links) and "Idéo-Fiches métiers" (1,124 jobs, with the minimum access level and ROME code). The Onisep site rejects robots, so the owner commits the zips under `data/sources/`. They are recognised by their XML root (`formations`, `metiers`), whatever the file name. The other two files (Métiers CSV, Actions de formation) are not used.
- **Licence.** ODbL: the derived tables are shared under the same licence, with the attribution on the page.
- **Link: by national diploma title, never by establishment.**
  - **BTS.** Same title after normalisation; a BTS published by options takes all its options; a Parcoursup option falls back to the BTS without option.
  - **BUT.** Same specialty, the parcours removed.
  - **Licence.** Same mention, never a licence pro.
  - **IFSI.** The state nursing diploma. **EFTS.** The state diploma named by the formation ("D.E Educateur Spécialisé" → diplôme d'État d'éducateur spécialisé).
  - **Other filières** (CPGE, schools, PASS...) get no card.
  - **Coverage** of the latest campaign: BTS 92.7 %, BUT 100 %, licence 91.3 %, IFSI and EFTS 100 %. A formation without a sheet says so.

**Red team (`scripts/redteam_onisep.py`, run in CI by `tests/test_onisep.py`).** On the real data, 5/5 checks pass and 13/13 mutants are caught.
- **O1.** The XML files are re-read independently: diplomas, links, jobs and access-level ranks.
- **O2.** The link of all 14,252 formations of the latest campaign is re-derived with the red team's own normalisation, plus a truth table of real titles, a same-family check and coverage floors.
- **O3.** The API serves the union of the matched sheets' jobs, and every access flag is re-derived.
- **O4.** The page escapes every Onisep string and URL, external links carry `rel="noopener"`, the caveats and the ODbL credit are present.
- **O5, mutation test.** A BTS borrowing a BUT or licence sheet, a licence pro linked to a licence, BTS options ignored, a BUT parcours kept, a wrong diploma level, "bac ou équivalent" left unparsed, the access flag inverted, and 6 UI mutants. Edge rows are injected so that every link mutant bites on any data.

**UI check (Playwright):** BTS with options, licence, BUT, IFSI, EFTS and a BTS without a sheet, in light, dark and mobile. 0 JS errors, no horizontal page scroll.

## Next-campaign forecast of every indicator (formation page)

**What the student sees.**
- Under the three headline indicators of a formation page, a "Prévision 2026" line:
  - the access rate;
  - the share of terminales générales among the candidates called in the main phase;
  - the number of admits.
- A "Prévision 2026" card lists every forecast indicator in three groups: access and called candidates, volumes (vœux, ranked, proposals, admits, capacity), and the admits' profile. Each row shows:
  - the 2025 published value;
  - the 2026 range at 80 %;
  - the share of 2025 values that fell inside their range when the method was tested.
- An indicator tested below 75 % is flagged "moins fiable".
- A past campaign's page shows no forecast.

**Method (`suptracker/prevision.py`), the sprint-5 "repère" generalised, checked on real data first.**
- **Which formations.** A formation needs at least 2 campaigns with a value. It must be in the latest campaign. For the access rate, the count is of campaigns with a published rate, not sprint 5's campaign count (found by Codex's review).
- **Point forecast.** The last campaign, the mean of the last two, or the mean of all, chosen per indicator on 2024. The mean of the last two wins everywhere, except capacity (the last campaign).
- **80 % range.** The 10th and 90th percentiles of the past errors, per stratum: size of the last campaign × campaigns of history.
  - Rates use errors in points and are clipped to [0, 100].
  - Counts use proportional errors (`log((y + 1) / (hat + 1))`) and are rounded outwards to whole numbers.
- **Hold-out.** The method is set on 2024 and tested on 2025 without seeing it. The served 2026 ranges use the errors of 2024 and 2025.
- **Access rate.** It is not re-forecast: its range is sprint 5's (`mart.forecast`), so "Mon parcours" and the formation page agree.
- **Zero-admit campaigns.** Their admits' shares (`pct_*`) are 0 % by convention. They are ignored, never forecast from or for.
- **What the hold-out showed (2025).**
  - Coverage is measured on the range the page SHOWS: counts are rounded outwards to whole numbers, so they cover more than the nominal 80 %. Admits reach 86 %, admits by bac 92 % and vœux 84 %. The admits' profile is at 78-81 % (found by Codex's review).
  - The share of terminales générales among called candidates reaches only 70 % and is flagged.
  - The ranges are wide for small formations. For the access rate, about ±8 points for 100+ admits and -18/+16 points under 30. For admits, ×0.88-1.08 at 100+ and ×0.67-1.50 under 30.
  - The forecast beats "same as last year" only slightly.
- **Size.** 384,000 rows add 5.5 MB to the warehouse.

**Red team (`scripts/redteam_prevision.py`, run in CI by `tests/test_prevision.py`).** On the real data, 7/7 checks pass and 17/17 mutants are caught.
- **P1.** Independent re-implementation (own SQL loader, numpy quantiles, own strata and bounds). For all 29 indicators, the predictor chosen on 2024 and the 2025 coverage equal the report.
- **P2.** All 383,581 served ranges are re-derived (point, bounds, last value, campaigns). Counts are whole, rates are within [0, 100].
- **P3.** No admits' share is forecast for a zero-admit campaign.
- **P4.** The 13,292 access-rate ranges equal sprint 5's, each with two published rates, and so does its coverage.
- **P5.** The API serves only the latest campaign's page, in order, with the fragile flag.
- **P6.** The page escapes labels, reads every figure from the data, and never says "chance".
- **P7, mutation test.** Two edge formations are injected so every mutant can bite: a zero-admit latest campaign, and a formation that stopped.
  - Data mutants: hold-out leakage, predictor and ranges set on the hold-out, additive count ranges, unclipped rates, one campaign served, strata without size, 90 % instead of 80 %, zero-admit shares used, stopped formations forecast, coverage tested on the unrounded interval.
  - UI mutants: the card not wired, a headline line not wired, an unescaped label, a hard-coded level, the caveat dropped, the flag dropped, a probability wording.

**UI check (Playwright):** light, dark and mobile, plus a past campaign. 0 JS errors, no horizontal page scroll.

## Professional insertion (sprint 8, formation page)

**What the student sees.**
- **On a BTS page, an "Insertion professionnelle" card** for the BTS of this establishment (Inserjeunes):
  - the share of final-year students who continue their studies, who are employed 6 months later and in other situations;
  - the employment rates at 6, 12 and 24 months, among those who left their studies;
  - when Parcoursup groups options that Inserjeunes publishes separately, one row per option, never averaged.
- **On a licence page,** the masters of the same university and discipline as B1 (InserSup): salaried employment in France 18 months after the diploma (among leavers) and stable employment (among those in salaried employment, as SIES publishes it), against all the university's masters and France.
- **On a BUT page,** the same figures for the specialty in the university, all its BUT, and France.

**Data (`suptracker/insertion.py`), checked on real data before the design.**
- **Inserjeunes** (DEPP, lycées and CFA, two datasets): the latest pooled years "cumul 2023-2024".
  - Continuing + employed at 6 months + other = 100 on every published row.
  - The employment rates are among the leavers: `taux_emploi_6 = part_emploi / (100 − poursuite)`, within rounding.
  - The formation code is part of the key (one establishment can publish the same label twice).
  - No headcount is published, so no reliability grade is given.
- **InserSup** (SIES): graduates, every gender, nationality and regime, per establishment (Paysage id) and per diploma (master mention, BUT specialty, LP), plus the total per diploma type.
  - The employment rate is among the graduates who left their studies ("sortants"); the stable-employment rate is among those in salaried employment (stable jobs / salaried, exact on all 24,952 rows with both counts; found by Codex's review). `nd` is NULL, never 0.
  - Fewer than 20 leavers: two classes are pooled (flag `*`).
  - The served horizon is 18 months, the latest published for every recent class; the latest class is served per diploma.
  - **Merged universities.** SIES keeps the former establishments' UAIs with their old classes (Paris Cité 2019 next to 2024). A diploma is therefore keyed by Paysage id, diploma, label and sector, never by UAI.
    - Only diplomas with a class in the latest national year are shown; closed or renamed ones are counted in a note.
    - A diploma or university total published in several parts that year gets no single figure (found by Codex's review).
  - SIES publishes no discipline aggregate per university, so masters are listed one by one.
  - Some stable-employment rates above 100 % exist at 24–30 months (SIES quirk); they are not served.
- **Size.** The full sources weigh about 130 MB. The warehouse stores a column profile (`ref.insertion_profile`) and only the rows a page can use.
- **BTS link.** Same UAI, plus a normalised label (accents, small words, plural, "1re année commune"). Statuses: ok 3,530, options 386, establishment absent 694, not published 247, not found 494.
  - Renamed or new BTS (CIEL, Banque…) have no exit cohort under their new name: no figure rather than the old diploma's.

**Red team (`scripts/redteam_insertion.py`, run in CI by `tests/test_insertion.py`).** On the real data, 9/9 checks pass and 18/18 mutants are caught.
- **I1–I2.** Inserjeunes rows are re-read value by value; masked = NULL; the partition and the leaver identity hold.
- **I3.** BTS link: same establishment only, options apart, renamed BTS never linked, truth table, coverage at least 75 %.
- **I4–I5.** InserSup staging re-derived with the full key (1,516,086 values, 0 differ); identities (employment among leavers, stable jobs among the salaried employed), bounds, ordered quartiles, pooling flag.
- **I6–I7.** Licence and BUT blocks: B1's university and discipline, MEEF apart, latest class per diploma, totals and France. InserSup spells BUT specialties as Parcoursup does ("Science des données", former STID): sprint 6's `SPECIALTY_ALIASES` apply, and all 24 specialties keep their national row (found by Codex's review).
- **I8.** The page escapes stored strings and keeps the wording (leavers, salaried in France, not chances, options apart); nothing is averaged.
- **I9, mutation test.** Oldest class served, a former UAI's old class served, a closed diploma served, BUT aliases ignored, `nd` as 0, masked value as 0, a link across establishments, a renamed BTS key, MEEF in a discipline, the staging filter dropped, and 8 UI mutants (one drops the stable rate's denominator).

**UI check (Playwright):** light, dark and mobile. 0 JS errors, no horizontal scroll.

## Bac technologique and bac professionnel students (B4, "Mon parcours")

"Mon parcours" now serves every series. The student picks *bac général*, *technologique* or *professionnel*; techno and pro students do not pick specialties.

**What SIES allows, and what it does not.**
- **No access rate by series.** `part_terminale_generale/techno/pro` is **not** one. The three add up to 100 % on 99.2 % of rows: each is the series' **share among the candidates in a position to get an offer**. The site used to present the general one as an access rate (fiche, comparator, evolution chart, peer metric). That is fixed everywhere.
- **Official counts by series.** These exist: candidates in the main and complementary phases (`nb_voe_pp_*`, `nb_voe_pc_*`), proposals (`prop_tot_*`) and admits.
- **No detail inside a series.** STMG, STI2D, ST2S and so on are never told apart, and neither are the bac pro specialties. The site says so.

**Stage 1 (which formation types recruit the series).** It counts **admits**, which are people (each néo-bachelier accepts one formation). It never sums candidates across formations, which would count vœux. For each type it shows:
- where the series' admits go;
- the series' share among admits;
- a representation index;
- the median estimated access.

The gates are the same as for bac général.

**Stage 2 (formations of one type).**
- **Estimated access for the series.** The official taux d'accès, scaled by the series' proposal rate relative to all candidates', and capped at 100 %. The raw proposal rate is a different quantity: it counts proposals actually sent, fewer than candidates in a position to get one. It is not comparable with the zone thresholds, so it is shown only as a detail, next to the official rate.
- **Fragile rates.** Below 20 candidates of the series, the zone is *indéterminé*. A techno class with 2 candidates and 2 proposals would otherwise read as "100 %, sécurité".
- **Mention position.** The sharp mention bounds of A3, generalised to every series.
- **Calling groups.** They are read for the student's series, covering all 23 labels of the 2022–2025 exports.
- **No closure by share.** A low share of the series among admits flags the formation as *rare*, never *closed*. A licence de droit stays open to bacs technos, unlike the CPGE ECT rule for bac général.

**Red team (`scripts/redteam_series.py`, 12 checks, run in CI by `tests/test_series.py`).**
- **Group routing.** Every real label is routed correctly for each series. This caught "sauf les Bac technologiques **et** Bac professionnels", which wrongly admitted bacs pros, and a "STI2D" group that wrongly admitted bacs pros.
- **Composition wording.** `part_terminale_*` is never called an access rate again.
- **Counts.** Series counts are consistent.
- **Estimated access.** It is bounded, equals the official rate when the series does as well as everyone, and is monotone.
- **Undefined estimates.** An undefined estimate stays undefined: DuckDB's `least(100, NULL)` returns 100. Found in review: a formation with no proposal at all read as "100 %, sécurité".
- **No zone without a rate.** On real data, 39,525 readings, and none is zoned without a rate.
- **Units.** Stage 1 counts people, not vœux.
- **No false closure.** Licence de droit: 0 of 270 closed. The techno CPGE (TSI, TB, TPC) come out sécurité or cible, and MPSI never does.
- **Fragile rates.** A rate over fewer than 20 candidates never sets a zone.
- **Mention bounds.** They are valid and sharp for bac techno and pro too.
- **Bac général unchanged.** It gives identical results, and the persona check passes.
- **API.** The series is a closed list.
- **Disclosure.** The UI states what is estimated and that STMG, STI2D and ST2S cannot be told apart.
- **Plausibility.** BTS and BUT are predilection types for the series; PASS and L.AS never are for bac pro.

A mutation test seeded 5 bugs, and all 5 were caught.

## Student positioning journey (`#/parcours`)

This feature takes a general-bac student's Terminale specialty doublette, expected mention, home
académie (optional) and boursier status (optional). It positions them in two separate stages. The two
SIES sources are **never multiplied together**: the specialty table is national and has no mentions,
while the establishment table has mentions only for final admits. Combining them would be ecological
inference.

**Data layer** (`suptracker/journey.py`, built into the warehouse):

- `core.spe_doublette` parses the 77 SIES doublette strings against the 13-specialty vocabulary.
  Several specialty names contain commas, so the strings are never split on ",". The key is an
  unordered pair, e.g. `MATHS+SES`.
- `core.taxonomy_link` / `core.taxonomy_rule` form a deterministic, ordered rule table. It maps each
  formation's `(fili, form_lib_voe_acc, fil_lib_voe_acc)` to one formation type of the specialty
  dataset, with an `exact` / `approx` quality flag. It covers 92% of 2025 formations; the rest are
  certificates and other catch-all formations with no type in the specialty data.
- `mart.spe_filiere` holds doublette × type × year counts, from aggregation levels 0–1 only, with type
  labels normalised across vintages.
- `group_applies` / `student_group` is the parser for `lib_grp1..3`. It selects the calling group that
  applies to a general-bac student and reports its last-called rank (`ran_grp`). It also handles
  specialty-split labels such as "spécialité Maths + une spécialité non scientifique". **Finding:**
  the 2022–2025 SIES exports contain no specialty-split group; their 23 distinct labels are based on
  series, gender, campus or CEP. So on real data the parser applies the series rules.

**Stage 1, national gate** (unit: candidates, confirmed on real data; years 2022–2025 pooled):

- **Offer rate:** candidates of the doublette with at least one proposition in the filière, divided by
  those with at least one wish there. It's compared with the offer rate of all candidates in the same
  filière, because the doublette's national offer rate (95.5% for Maths+SES) is too high to be a
  useful bar.
- **Lift:** the doublette's share of the filière's admits, divided by its share of all admits.
- **Destination share:** the share of the doublette's admitted candidates who accepted this filière.
- **Gates:**
  - *atypique:* the doublette is under 2% of the filière's admits;
  - *prédilection:* lift ≥ 1.5 and relative offer rate ≥ 1;
  - *accessible:* everything else;
  - *insuffisant:* fewer than 100 pooled candidates.

**Stage 2, establishment positioning** (per formation, pooled over its 2022–2025 lineage):

- **CDF:** the share of admitted néo-bacheliers *with a known mention* whose mention is at or below the
  student's. The denominator is the sum of the known mention categories. That matches
  `acc_neobac − acc_mention_non_renseignee` wherever the SIES identity holds, and stays within [0, 1]
  on the 2022 rows where it doesn't. It is never computed against `acc_term`, which is not the mention
  base.
- **Confidence interval:** a 95% Wilson interval. A formation is flagged *uncertain* when a value
  inside that interval would change its zone.
- **Other indicators shown:**
  - the exact-mention share;
  - the official `taux_acces_ens`;
  - the bac-général share. SIES does not cross mentions with bac series, so a formation where fewer
    than 50% of admits are bac général gets a "comparabilité limitée" badge;
  - the scholarship share;
  - home académie, with `pct_aca_orig` for non-selective Licences;
  - fewer than 10 bac-général admits (`acc_bg`).
- **Excluded formations:** those closed to bac général, either because their calling groups exclude it
  or because fewer than 5% of admits are bac général (e.g. CPGE ECT).
- **Zones:**
  - *hors-profil:* CDF < 2%;
  - *ambitieux:* access rate < 30% or CDF < 15%;
  - *sécurité:* access rate ≥ 70% and CDF ≥ 50%;
  - *cible:* everything else.

**UI:** a profile bar, then a matrix of filières, then a positioning scatter (`taux_acces_ens` against
the CDF, with zone shading), then a simulated wish list (stored in the browser) with a balance audit.
The page never shows an individual admission probability.

**Calibration:** `scripts/verify_persona.py` runs the persona *Maths + SES, mention AB*. It runs in the
data workflow with `--strict`, and the app shows its report on the data-quality page. It checks:

- Stage 1 gates: CPGE ECG, éco-gestion, AES, Droit and BUT Service pass; CPGE S, which contains MPSI
  and PCSI, is atypique;
- that the national baseline equals the deduplicated "Ensemble des bacheliers" row;
- CPGE ECG stratification (real data: median CDF 6% in the selective half against 45% in the
  accessible half; Henri IV is hors-profil);
- maths invariants, with the CDF recomputed independently in SQL;
- that Stage 2 results do not depend on the doublette (no ecological inference);
- that no output field is a probability.

## 1. Ingestion and schema harmonisation

| key | ODS dataset id (tried in order) |
|---|---|
| parcoursup_2025 | `fr-esr-parcoursup` |
| parcoursup_2024 / 2023 / 2022 | `fr-esr-parcoursup_2024`, `_2023`, `_2022` |
| specialites_2021_2024 | `fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-2`, then the original id without `-2` |
| specialites_2025 | `fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-3` |
| cartographie | `fr-esr-cartographie_formations_parcoursup` |

SIES re-published the specialty dataset under new ids (`-2` for 2021–2024, `-3` for 2025). The registry
therefore tries the current ids first.

Exports come from `/api/explore/v2.1/catalog/datasets/{id}/exports/parquet` and are stored untouched.
`schema.py` maps every canonical field to its upstream aliases. Matching is case-, accent- and
punctuation-insensitive. Each vintage's mapping is written to `meta.schema_audit` with one of these
statuses: `exact`, `alias`, `missing` or `unmapped_upstream`. A field missing from a vintage is NULL and
is shown on the *Qualité des données* page. It is never imputed and never dropped silently. The
specialty and cartographie datasets have looser layouts, so their columns are resolved by keyword. The
match each one used is audited too.

## 2. Longitudinal entity resolution

| pass | rule | flag |
|---|---|---|
| 1 | same `(cod_uai, cod_aff_form)` in consecutive campaigns | `exact_id_match` |
| 2 | `cod_aff_form` changed: candidates limited to the same `cod_uai` **and** the same `fili`. Score = token-set Jaccard on normalised `form_lib_voe_acc` + `fil_lib_voe_acc` + `lib_comp_voe_ins`. Accepted only if score ≥ 0.60, the pair is **mutually best**, and the margin over the runner-up is ≥ 0.10 | `inferred_uai_track_match` |
| 3 | same `(cod_uai, cod_aff_form)` across a one-campaign gap | `exact_id_match` |

Links are strictly one-to-one, so a lineage is a simple chain anchored on its most recent campaign.
Rejected candidates, whether ambiguous, not mutually best or below the score threshold, go to
`core.crosswalk_audit` and are **never** linked. A missed link only shortens a series, but a wrong link
would merge two programmes. A lineage containing at least one inferred link carries the inferred flag,
and the UI badges it. Missing years appear as gaps in the charts and are never interpolated.

## 3. Methodological rules enforced

- **Funnel stages are kept apart.** Each field records its stage (`candidates`, `ranked_offered`,
  `admitted`). The UI shows the stages side by side without ratios between them.
- **Official indicators are used as published.** `taux_acces_ens` and `part_acces_gen` (exposed as
  `part_terminale_generale_en_position_admis_pp`) are never recomputed. A test fails the build if any
  source file divides `prop_tot` by `voe_tot` or `nb_voe_pp`. Tooltips explain why SIES limits these
  indicators to the phase principale.
- **Sub-wishes (vœux multiples / concours communs) are flagged in two ways.** One is a label rule
  (`concours`, `Puissance Alpha`, `Geipi`, …). The other is a data rule: at least 3 formations with
  identical `voe_tot`, `voe_tot_f`, `nb_voe_pp` and `nb_voe_pc` (with `voe_tot` ≥ 100) form one shared
  pool. Aggregates count each `subwish_group_id` only once.
- **The admitted cohort is decomposed over the 4 years.** It is split by bac series, bac mention,
  scholarship holders, gender, and academic / school origin.
- **Peer quantiles are computed within each `fil_lib_voe_acc` × session.** They give p10, p25, p50, p75,
  p90 and a mid-rank percentile. Formations with `acc_tot < 10` are flagged and are left out of the
  reference distribution for cohort-profile metrics. `taux_acces_ens` rests on the phase-principale
  applicant pool, so it is still ranked for them. Fewer than 5 peers marks the distribution unstable.

## 4. Interface

- **Search** accepts an establishment name, a city, a `cod_uai`, a filière, or a pasted `parcoursup.fr`
  fiche URL. The URL's `g_ta_cod` is extracted by regex and only parcoursup.fr hosts are accepted.
- **Views:** formation profile (with filière benchmarks), multi-formation comparator (up to 6),
  4-year cohort evolution, specialty-doublette matrix, and a data-quality / continuity page.
- **Fiche URL resolution** uses the cartographie dataset first, then `lien_form_psup`, then the canonical
  `g_ta_cod` URL template.

The specialty dataset is published by SIES at national level, by formation type and doublette, not per
formation. The matrix therefore benchmarks types of formation, and its unit is candidates (persons).

## 5. Verification suite

`scripts/verify_ground_truth.py` checks, for every campaign:

- the series identity, `acc_bg + acc_bt + acc_bp == acc_neobac`;
- the mention identity, sum of the six mention fields `== acc_neobac`;
- `series + acc_at == acc_tot`.

The first run on the real SIES exports showed that both breakdowns add up to `acc_neobac`
(néo-bacheliers), not to `acc_term`. The series identity holds on 100% of rows in all four years,
against about 1.5% for `acc_term`. The `acc_term` sums are kept as diagnostics.

Every identity is evaluated twice: on the warehouse and on the raw upstream file. A row that
violates it identically in both is an inconsistency inside the SIES export itself, for example a few
hundred 2022 rows whose mention counts are off by up to 12. Those rows are reported as
`upstream_inconsistency` and flagged on the formation page; they do not fail the build. Any
difference the pipeline introduces is a `fail`.

The suite also checks:

- `taux_acces_ens` in the warehouse against the raw upstream Parquet, re-read independently with
  pyarrow;
- `taux_acces_ens` against the live SIES records API on a random sample (`--live N`). One value that differs is a `fail`, however
  many calls were lost. A call without an answer is asked again in three later rounds (after 5, 15 and 40 s), and the whole check
  stops asking after 180 s (2026-12-30: one lost call of 40 had thrown away an hour of build). A year with fewer than half of its
  sample answered is `not_evaluable` and stops `--strict`, as before; above that, the lost calls are printed and counted
  (`n_errors`, `n_degraded_checks`) and the report passes. The page « Qualité » shows under « Évaluables » the values really
  compared (asked less lost). An API slower than 9 s a call (four campaigns; 7 s with five) leaves too few answers and stops the build. Red teams DS9 and DS10
  (`redteam_donnees.py`);
- that bounds hold, keys are unique, links are one-to-one, and every row belongs to exactly one lineage.

It then writes the **longitudinal continuity report**: the share of 2025 formations linked to each of
2024, 2023 and 2022, the share covering the full span (in total and exact-only), and the share with an
inferred link, both overall and by `fili`. Rows with NULL components count as *not evaluable*, never as
passes. `--strict` returns a non-zero exit code on failure.


## Comprendre l'appel and Vraie sélectivité (owner's request, 2026-11-09)

The owner shared a UI brief built on students' and teachers' feedback about Parcoursup. SupCompass PREPARES the choice of
vœux: the student has no rank yet, so these pages never ask for one. Three things from the brief can be answered with
published figures only.

**How far the list was called (formation page, tab "Y entrer").**
- **Data check.** The calling groups split the candidates without overlap. So the SUM of the groups' last-called ranks
  (`ran_grp1..3`) is the number of ranked candidates who got an offer in the main phase.
  - In 2025 this sum equals the ranked count (`nb_cla_pp`) for 5 646 formations and exceeds it for 1 of 14 191.
  - In 2022-2024 about one row in ten exceeds it.
- **The card.** For every campaign it shows the candidates, the ranked, each group's last-called rank, the share of the ranked
  who were called (min(1, sum / ranked)) and the places.
  - A sum at or beyond the ranked count reads "toute la liste", never a share above 100 %.
  - Example: BUT Mesures physiques in Le Mans, 2025: 740 + 108 = 848 = every ranked candidate, for 78 places.

**Page "Comprendre l'appel" (`#/comprendre`).**
- It explains three figures not to confuse: the access rate, the last-called rank, and the waiting-list position (which only
  exists after the vœux).
- Per type of diploma (types of at least 20 formations), it gives the median share of the ranked who were called and the share
  of formations that called their whole list.
- It gives the medians of the three published offer-timing shares: from the opening, before the bac results, before the end of
  the main phase. Zero-admit rows are left out.

**Page "Vraie sélectivité" (`#/selectivite/<type>/<mention>`).**
- Each formation of the chosen type (and mention) is placed by two published figures:
  - x: its official access rate;
  - y: the share of its néo-bachelier admits with a "Bien" mention or better (`pct_b + pct_tb + pct_tbf`; the mention shares
    are disjoint and add up to 100 %).
- Formations that cannot be placed are **named** under the graph ("Non placées sur le graphique"), each with its reason and
  its published counts, e.g. "6 admis néo-bacheliers sur 28 admis" (owner, 2026-11-10: the BUT Science des données of
  Carcassonne could not be found, the page only gave a count).
  - This is a quarter of the latest campaign: 3 441 of 14 252 formations in 2025.
  - One reason per formation, the first that applies: no admit (179), fewer than 10 néo-bachelier admits (3 262), access
    rate not published, mention shares not published.
  - The list shows the official access rate and candidates per place; 40 rows first, like the quadrants.
- The quadrant lines are the medians of the selection. The four names (Plus accessible, Très demandée, Admis souvent
  mentionnés, Très sélective) describe a position, never a cause or a chance.
- Each quadrant lists its formations with candidates per place: vœux divided by places, an order of magnitude.

**Not taken from the brief, because nothing published supports it:** the admits' grades (no median /20 exists), the day-by-day
call curve, an "algorithmic score", and rank bonuses for maths expertes, boursier status or the lycée.

**Red team** `scripts/redteam_appel.py` (A1-A7), via `tests/test_appel.py`:
- A1: the depth re-derived by SQL.
- A2: the per-type medians.
- A3: the matrix: placement, exclusions, medians and quadrants; the reason and counts of every formation left out, and
  one crafted formation per reason.
- A4: both pages in Node on hostile data: escaping, labelled cells, "toute la liste", the caveat, no rank input.
- A5: wording.
- A6: wiring.
- A7: 16 in-memory mutants, one skipped where the data cannot show it.

## Profile bar and similar formations (owner's request, 2026-11-10)

**Profile bar (point 4 of the UI brief).**
- What it shows, at the top of every page:
  - the stored profile: bac, doublette, mention, académie;
  - the zone counts of Mes vœux, for example « 3 sécurité · 0 cible · 2 ambitieux ».
- An alert appears when the server's reading of the list says there is no safe vœu (`aucune_securite`), the same message as
  the Mes vœux page.
- It sends the same query as Mes vœux (`vxQuery`), so both always count the same zones.
- Without a profile, it links to Mon parcours. With an empty list, it sends nothing. On a phone it wraps under the search bar.

**Similar formations (`semblables.py`).** When a formation's own public report has no bac général table by doublette, or no
readable jury texts, the page reads the verified reports of the formations of the same diploma and mention: same SIES `fili`
and `fil_lib_voe_acc`, for example every BUT Gestion des entreprises et des administrations, same session.
- **Data check (2026-11-10, 2025 session, a shared report counted in each group it covers):**
  - 7 582 formations have no bac général table of their own. 4 198 of them get similar-formation figures (2 229 for
    Maths + SES).
  - 1 660 formations have no verified report. 1 526 of them get the jury counts of their similar formations.
  - FCIL and "Licence professionnelle" group unrelated formations, so they get none.
- **Doublettes.**
  - For a doublette, the reports that detail it are added up: candidates in position to receive a proposal, out of
    candidates who confirmed. "All bac général" is taken from the same reports.
  - A formation's own "Autres doublettes" row is never pooled.
  - Minimum: 3 reports and 20 candidates. Reports not yet cross-checked are left out, and a concours report counts once in each group of similar formations it covers, read from that group's own formation.
  - The figure for the formation is an estimation: its bac général proposal rate × (doublette / all bac général in those
    reports), capped at 100.
  - It comes before the national group estimate. A figure from the formation's own report is never shown beside it. The
    formation page, the evolution chart and Mes vœux show the same figure.
- **Jury.**
  - Counts of reports per evaluation field and published importance (the highest one when a report rates several rows of the
    field), per specialty and per option cited. Never a mean or a score.
  - The card says it is not this formation's report and that the formation's Parcoursup page prevails.
  - It links the similar formations' own pages, where their texts are shown in full.
- **Build.** The pooled figures are precomputed: `mart.semblable_dbl`, `mart.semblable_jury`.
- **Red team `redteam_semblables.py`:**
  - K1: crafted reports with hand-computed answers.
  - K2: SQL re-derivation, and jury counts with an independent field mapping.
  - K3: the own report is never read through this block.
  - K4: the Python and page twins of the estimate agree.
  - K5: the same figure on every page.
  - K6: rendering on hostile data.
  - K7: the profile bar.
  - K8: wording and wiring.
  - K9: mutation test.

## Faster CI: three runners and one synthetic build per input set (2026-11-10)

PR #41's single CI job took 56 minutes (52 for the parallel step), past the old 60-minute limit once the timed tests ran.

- **Where the time went (measured per file, local run, 4 workers).** The parallel step is 141 CPU-minutes.
  - The real-data red teams weigh the most: carte 15 min, doublettes 10 min.
  - 32 of the 36 test files rebuilt the same synthetic warehouse, 1 to 2 minutes each.
- **Three runners.** `tests/conftest.py` adds `--shard i/n`. It spreads the test files by their measured duration
  (`tests/durations.json`, heaviest first onto the lightest shard). A file missing from the table still runs, with a default weight.
  - The workflow runs shards 1/3, 2/3 and 3/3 side by side.
  - The timed red teams (analytics, Plan B, search) get a runner of their own, so nothing else runs beside them.
  - A final `test` job is green only when every shard and the timed job are green; it keeps the check name the repository knows.
- **One synthetic build per input set.** `tests/synthetic.py` `cached_build` builds once and copies the warehouse to each test.
  The visit counters (`data/analytics/`) are not part of the inputs: the tests write them, and each write used to ask for a new build (30 December 2026).
  - The key covers everything the build reads: the package code, the fixture, the raw files and the argument files (by content),
    the `SUPTRACKER*` environment, and every `data/` file that is not a build output (by size and time).
  - Any change of input is a new build, so a copy is never stale. xdist workers share it through a file lock.
  - `SUPTRACKER_NO_BUILD_CACHE=1` builds every time.
- **Guards.**
  - `tests/test_shards.py` collects each CI shard and checks that every test file runs in exactly one, with no empty shard.
    It also checks that `durations.json` lists exactly the parallel files, and that the build cache key changes with each input.
  - Red team S6 checks that the matrix lists shards 1..n with `--shard=i/n`, and that the `test` job fails when any job fails.
    S7 adds four mutants: a shard left out, another shard count, the timed job ignored, and the gate skipped on a failure.

## Ready for the 2027 campaign (2026-11-10)

The 2027 campaign opens in December (catalogue) and January (vœux). Three things would have gone wrong silently.

- **The SIES rollover.**
  - `fr-esr-parcoursup` always holds the latest campaign. When SIES publishes 2026 (expected early 2027, as 2025 came out
    in March 2026), it moves to 2026, and 2025 gets a frozen `fr-esr-parcoursup_2025`.
  - The registry read `parcoursup_2025` from the rolling id and trusted its own year over the file's. The monthly refresh would
    have loaded 2026 under 2025 and dropped 2025.
  - Now each vœux file is kept only if its own `session` column (SIES alias `annee`) is the registry year
    (`ingest.check_session`). `parcoursup_2025` tries the frozen id first, then the rolling one.
  - If the rolling id already holds 2026 before the frozen copy is out, the refresh stops with an error: it never publishes
    the wrong year.
  - `parcoursup_2026` is an optional slot. When SIES publishes it, the file is ingested and the run shows a warning
    "Nouvelle campagne SIES". The site is not built on it until `config.YEARS` is updated (labels, forecasts, hold-outs).
  - The live check in `verify_ground_truth` reads each campaign from the id it was really ingested from.
- **New reports reached the site only when code changed.**
  - The warehouse fingerprint left out `data/rapports/harvest`, so a day's new reports never published a new warehouse.
    They are now part of the fingerprint.
  - The data workflow also runs after each successful harvest run on `main` (`workflow_run`). It rebuilds only when the
    harvest files differ from those of the last published warehouse (`data/harvest_fingerprint.txt`). While the fiches are
    closed, the harvest writes nothing and no build runs.
  - The scheduled refresh is now weekly (Mondays), so the 2027 cartographie (mid-December) and the SIES 2026 campaign reach
    the site within a week.
- **The live harvest's order.**
  - Formations come first when they have no report of the NEWEST report session read (`max(core.rapport.session)`).
    It used to be the latest SIES session.
  - In January the fiches link 2026 reports while SIES stops at 2025. Under the old rule, every formation already holding a
    2025 report would have waited behind the others.
  - Those 2026 reports stay "pas encore recoupé" until SIES 2026 is built (rule R9), then they are cross-checked or dropped.
- **Tests (`tests/test_campaign.py`).**
  - Today's layout; the rollover; a rollover before the frozen id exists (the refresh stops); the session check on text values.
  - The live harvest's order.
  - The data workflow: the trigger, the harvest in the fingerprint, the gate, the weekly schedule.

## "Compléter ma liste" in Mes vœux (owner's request, 2026-11-10)

When the reading of the list says "aucun vœu de sécurité sûr", the page shows a card of safety vœux in the filières the
student already chose.

- **Rules (`voeux.completer`, `/api/voeux/completer`).** These are Plan B's rules, restricted to a safety read with certainty:
  - for each (type, programme `fil_lib_voe_acc`) of the student's vœux;
  - the formations in the zone "sécurité" without uncertainty, with a solid reading (`planb.usable`);
  - not already listed, and not of the same concours pool as a listed vœu;
  - fee-charging private institutions only on request, then flagged "privé payant";
  - at most 2 per establishment and 3 per filière;
  - the student's académie first, then the distance to the nearest vœu of that filière.
  - A filière with no such formation is said so. With a sure safety in the list, nothing is computed.
- **Data check (real warehouse, bac général MATHS + SES).**
  - For a list of selective formations: 58 safety alternatives in Droit, 25 in Informatique, 2 in BUT GEA, none in some
    Psychologie programmes.
  - It takes about one second per list.
  - "Informatique" is both a licence and a BUT, so each group carries its type.
- **Route and privacy.** The route takes the same inputs as `/api/voeux`. It records no analytics event and is `no-store`.
- **Page.**
  - The card loads only on the `aucune_securite` message, and its render is race-guarded.
  - Each row has "ajouter à mes vœux" (disabled at 10 vœux). A box shows the paid institutions left out.
  - Every figure cell carries its `data-label`.
  - The text says these are zones of past admitted cohorts, "pas des chances d'admission".
  - Playwright: light, dark and phone views, no JS error, no horizontal scroll, and adding a suggestion updates the list.
- **Red team (`redteam_voeux.py`).**
  - V7 re-derives every suggestion independently, with the paid toggle on and off. It also runs with 10 per filière on a
    programme where one establishment has 3 or more safeties, so the cap of 2 shows.
  - V8 checks the route's inputs, the absence of analytics, `no-store`, and the card's escaping, labels, race guard, wording and wiring.
  - V9 is the mutation test: 17 mutants (10 Python, 7 page), all caught on real data.

## The carte red team no longer sets the CI pace (2026-11-10)

On real data, the carte red team took 13 minutes, 12.4 of them in C8, its mutation test.
- `redteam_carte.run` now takes `checks=` and `part=(i, n)`.
- `tests/test_carte.py` runs every check but C8 on real data.
- `tests/test_carte_mutants_{1,2,3}.py` each run every third mutant. They are separate files, so the CI shard planner
  spreads them. Each part must catch all its mutants, and the three parts cover every mutant once.

## Product audit, 2026-11-10: three defects found and fixed

A full walk through the app on a phone, the warehouse and the live monitor's logs found three defects.

- **The Spécialités page was broken.**
  - Opened from the menu, it sent `session=` (empty). The API answers 422, and the page showed "[object Object]".
  - The page now sends only the parameters it has.
  - `apiErrorText` never shows a raw validation error: a FastAPI 422 carries a list of objects.
- **The first search of an instance took about 4 s on the live site** (monitor logs: 4.0 s and 4.1 s; 2 s locally).
  - The index was built at the first search. The background warm-up gets no CPU between requests on a serverless instance.
  - The build now stores the index in `mart.search_index` as compressed JSON (2.3 MB; the warehouse is 85.5 MB), never a
    pickle. Loading it takes 0.3 s.
  - `INDEX_VERSION` is the digest of `search.py`. An index stored by another version of the code is ignored and rebuilt on
    the spot, so a stale index is never served.
  - The documents are read in a fixed order, so the stored index and a rebuilt one are equal.
  - The text functions (`fold`, `stem`, tokens, place keys) are memoised: same results, a rebuild in 1.4 s instead of 2 s.
- **The profile bar told a new visitor "les zones de vos vœux ne peuvent pas être lues"** when they have no vœu yet. With an
  empty list it now says what the profile brings.
- **Measured on the rebuilt warehouse (84.7 MB):** the first search of a fresh process takes 0.37 s instead of 2.06 s.
- **Guard.** A test fails when the committed warehouse carries the index of another version of `search.py`: the warehouse must
  be rebuilt on the branch (data workflow) before such a change is merged.
- **Tests (`tests/test_search.py`).**
  - The stored index equals a rebuilt one and is the one used.
  - Another code version rebuilds it.
  - The blob is JSON.
  - The error text never contains "object".
  - The Spécialités call and API (200 by default, 422 on the old call).

## Qui sont les admis ? Néo-bacheliers and other admits (owner's request, 2026-11-10)

A quarter of the admits are not néo-bacheliers, and a page that reads only the bac mentions hides them. SIES publishes, per
formation and campaign, the admits, the néo-bachelier admits (they passed the bac that year) and the other admits (already
holding the bac or another route: reorientation, return to studies...). SIES does not split the other admits further.

**What the data says (2025).**
- 175 502 of the 660 752 admits are not néo-bacheliers (26.6 %).
- They are the majority in 2 067 formations. The share varies by type: travail social 58 %, IFSI 37 %, licence 35 %, BTS 23 %,
  BUT 17 %, CPGE 6 %.
- The two published counts add up to the total on every row of 2024 and 2025, and on all but 21 (2022) and 15 (2023) rows,
  where they miss it by one or two.

**Formation page.** "L'essentiel" gets a line "Qui sont les admis <session> ?":
- a two-part bar from the published counts, drawn only when they add up to the published total (otherwise the counts are given
  and the page says they do not add up);
- the counts, and the published share of néo-bacheliers;
- a note: the mentions and bac series SIES publishes cover the néo-bacheliers only.

**Lists.** Search, map (list and card), comparator ("Néo-bacheliers / autres admis" row) and Mes vœux carry the label "Majorité
d'admis hors néo-bacheliers" when, in the campaign shown, the counts add up, there are at least 10 admits and the other admits
strictly outnumber the néo-bacheliers (5 220 formation-campaigns, 1 434 in 2025).
- One rule, on the server (`suptracker/admis.py`); the routes add the flag to NEW dicts (search results come from shared index
  documents, which are never modified, so the search index and its version do not change).
- Apprenticeship offers of the map and vœux that are not situated are never labelled.
- Own colour tokens `--adm-neo` / `--adm-autres` in both themes, never a zone's, a route's or the accent; every colour is named
  in text.

**Red team** `scripts/redteam_admis.py` (H1-H6), via `tests/test_admis.py`:
- H1: the rule re-derived in SQL on all 55 844 rows, edge rows, and a crafted warehouse (two campaigns that disagree, a tie,
  counts that miss the total, rows outside the list, untouched inputs).
- H2: every route (search by words and by code, formation, comparator, map, Mes vœux) against SQL; the index documents untouched.
- H3: the page in Node: the bar, its widths and text alternative, the label only from the flag, the comparator cell.
- H4: wording. H5: wiring and design tokens.
- H6: 24 seeded bugs, each caught (on the synthetic and the real warehouse). 11 s on real data.

## Sprint 18: measuring what students do (owner's go, 2026-11-11)

Until now the audience dashboard counted page views, searches, formation pages, clicks to Parcoursup and feedback votes. It
could not tell whether students used the tools that matter. Three actions are now counted, with the same rules as everything else
(no cookie, no identifier, daily pseudonym, Do-Not-Track and GPC honoured, closed lists):
- **vœu added** to the list (counted once it is really added, never an attempt on a full list);
- **Plan B opened** ("Voir un plan B" in Mon parcours and in Mes vœux);
- **a formation-page tab opened** (closed list: Y entrer, jury, réussir, emploi, historique).

**Never the formation concerned**: the list a student considers is not recorded, only that an action happened. The beacon refuses
any other action or tab (422), and a formation code sent with an action is dropped.

Dashboard (`#/stats`): a KPI "Visiteurs ajoutant un vœu" (a rate of visitors, Wilson interval, Holm-corrected with the others), an
"Actions des élèves" table (distinct visitor-days and number of actions) and the tabs opened. Mes vœux gets its "Cette page vous a
aidé ?" box. The Mes vœux privacy sentence now says what is counted: "rien n'en est enregistré sur le serveur. Le site compte
seulement, sans savoir de quelle formation il s'agit, qu'un vœu a été ajouté".

**Red team** `scripts/redteam_analytics.py`: R23 closed list (4 accepted, 6 refused, no code stored), R24 counting (events and
distinct visitors, the KPI a rate in [0, 1], the Mes vœux vote), R25 page wiring (counted after the addition, never a code, fiche
tabs only, both Plan B buttons, the texts), R26 mutation test (11 seeded bugs in the server, the page and the dashboard, each caught).

## Sprint 19: a shorter formation page (2026-11-11)

**Measured before**: on an iPhone 13 the formation page was 17.6 screens long, and its summary ("L'essentiel") started below the
first screen when the profile bar showed an alert.

**Changes**
- "Y entrer" keeps five cards in view: official indicators, your doublette, how far the list was called, Plan B, options and good
  to know. Five are folded under "Plus de chiffres sur l'admission": next-campaign ranges, offer timing, lycées of origin, the
  three-stage funnel and the comparison with the filière (its "P93" percentiles).
- "L'essentiel" links to the jury tab: "Ce que regarde le jury : son rapport public 2025 →", or "Ce que regardent les jurys de
  formations semblables (pas de rapport pour celle-ci) →". The link and the tab come from the same render, so a link never points
  to a missing tab. It is a link, not a checklist (the "projet motivé" feature stays rejected).
- The header has two rows: the establishment code moved to the history tab; the session, evolution, Parcoursup and map links sit
  under the summary.

**Measured after**: 10.3 to 11.7 phone screens instead of 17.6; the summary is in the first screen with the alert shown.

**Red team** `scripts/redteam_ux.py`: X16 (five cards in view, five folded, link and tab from one render, escaped session, compact
header), X17 (6 seeded bugs, each caught); X7's phone limit lowered from 14 to 13 screens.

## Sprint 20: bac techno and bac pro, "votre ligne" in the jury report (owner's go, 2026-11-11)

**Why.** In 2026, 12.5 % of bac pro and 5.6 % of bac techno candidates got no offer, against 1.4 % in bac général. On the site,
"Mon parcours" leaves 25.6 % of formations "indéterminé" for bac techno and 41.4 % for bac pro (bac général: 0.7 %).

**What the data says (verified reports, 2025).**
- The reports print one table per bac route. For bac techno a row is a series with its two terminale specialties
  ("Msgn/ Mercatique & Droit et Economie" is STMG Mercatique); for bac pro it is the specialty. Each table ends with the
  formation's own bucket ("Autres doublettes" / "Autres spécialités").
- 6 195 formations print a bac techno table and 3 144 a bac pro table; the table is not published (small numbers) in 5 791 and
  8 453.
- 13 techno labels (STMG x 4, STI2D, ST2S, STL x 2, STD2A, STAV, STHR spelt two ways, S2TMD music and dance) and 62 bac pro
  specialties. For an STMG Mercatique student: own row in 2 590 formations, the bucket in 3 538.
- The rows count only candidates schooled in terminale in France (about 40 % of the techno vœux SIES counts): said on the card.

**What changes.**
- `suptracker/voies.py`: one explicit rule per techno label (`BT_RULES`); bac pro labels normalised (`bp_key`: accents, case, a
  leading "Bac pro", "opt." = "option", punctuation). A reformed diploma keeps its own key. Every report row gets a `voie` key.
- Profile ("Mon parcours"): bac techno students pick "Série et spécialités", bac pro students their specialty, or "Autre". The
  choices come from the reports (`/api/journey/vocab` → `voies`), with the number of formations printing each row.
- Formation page: "Votre ligne dans cette formation : 36,1 %", the row's name, its counts, the row marked in the table; else the
  formation's bucket ("votre série en fait partie"); "le tableau n'est pas publié" when masked; a prompt when no choice is made.
- Mes vœux: a column "Votre ligne dans le rapport du jury (cette formation)" for bac techno and pro (`/api/voeux?voie=`).
- Mon parcours: "Une part faible veut dire « rare », pas « fermé »", and for bac pro a link to the map's apprenticeship offers.
- The zones are unchanged: this does not reduce the "indéterminé" readings of small formations, and the page never says it does.

**Red team** `scripts/redteam_voies.py` (W1-W8), via `tests/test_voies.py`:
- W1: every printed techno label read twice (rules and an independent keyword reading), no unused rule.
- W2: bac pro format variants merge, different words never do (crafted and warehouse).
- W3: 1 120 picks on the warehouse re-derived by SQL, plus crafted cases (own row, bucket, masked, no choice, bac général).
- W4: the vocabulary (counts re-derived, a crafted warehouse), Mes vœux against SQL, bac général unchanged, hostile values.
- W5: the page in Node (twin of `pick_voie`, one row marked and named, bucket, masked, escaping, profile line, query).
- W6: wording. W7: wiring.
- W8: 19 seeded bugs, each caught, on the synthetic and the real warehouse.

## Sprint 21: "Je me réoriente ou je reprends mes études" (owner's choices, 2026-11-11)

**Why.** About 30 % of Parcoursup candidates are not in terminale (reorientation, return to studies, other routes). SIES
publishes no access rate, no mention and no series for them, so "Mon parcours" had nothing to show them.

**What the data says (SIES exports).**
- SIES publishes, per formation, the "autres candidats" (not in terminale): `nb_voe_pp_at`, `nb_voe_pc_at`, `prop_tot_at`, next to
  the totals and each terminale series. They were not ingested before; they are now (`schema.py`), and used as published.
- Cross-check: the three series plus the others equal the total for the candidates on every row but 2 (2025), for the proposals on
  every row but 64 (2022, where the published figure differs from the difference: the published one is used).
- 44 rows of 2023 and 14 of 2024 publish more proposals than candidates for this group: no figure there.
- 2025: 22.8 % of these vœux got a proposal, against 33.7 % for the néo-bacheliers (CPGE 4.7 vs 31.7; engineering schools 28.2
  vs 49.1; EFTS 36.2 vs 29.1). 12 462 of 14 252 formations have at least 20 such candidates.
- The first version rebuilt the group as total minus the three series; the independent review found the published columns.

**What changes.**
- `suptracker/reorientation.py`: the "accès estimé hors terminale" = official access rate × (the group's proposal rate ÷ all
  candidates' proposal rate), capped at 100 (flagged when capped). It is the series rule of "Mon parcours" applied to this
  group. It is always an estimation, shown with its counts. There is no figure below 20 candidates or when the counts do not hold.
- Home: a fourth door, "Je me réoriente ou je reprends mes études" (`#/reorientation`).
- The page lists every formation of a type of diploma (and mention) of the latest campaign. Each row shows the estimated access,
  the official rate and the share of admits who are not néo-bacheliers (sprint 18's published counts). Filters: type, mention,
  the student's académie, and "admis hors néo-bacheliers majoritaires". Order: the student's académie first, then the name, never
  a figure. The académie never leaves the browser (`/api/reorientation?diplome=&mention=`, shared cache).
- Profile: "Situation: En terminale / Je ne suis plus en terminale" (or "C'est ma situation" on the page). With that status:
  - "Mon parcours" opens this page;
  - the formation page's summary shows "Accès estimé hors terminale" instead of the zone;
  - Plan B is not offered (it compares zones), and the page says why;
  - "Mes vœux" reads `/api/reorientation/voeux` (codes only, `no-store`, no audience event). It shows no zone tiles, no alert,
    no Plan B and no "Compléter ma liste", and says why;
  - the profile bar makes no zone request.
- The old bac series is not asked: SIES does not split this group.

**Red team** `scripts/redteam_reorientation.py` (E1-E8), via `tests/test_reorientation.py`:
- E1: the block re-derived in SQL from the published columns on every row of every campaign (55 844 real rows), the published
  counts measured against the series (above), plus 16 crafted edge rows: threshold, cap, exactly 100, negative or excessive
  counts, a published count that differs from the difference, NULLs, no proposal, admits that miss the total, a tie.
- E2: the listing equals the latest campaign's SIES formations of the type; apprenticeship offers are never listed; each block
  equals E1's; rows carry only the keys the page reads; unknown or hostile types get a 404.
- E3: cache policies, no audience event, hostile or too many codes (a 422, never a 500), formation and Mes vœux blocks.
- E4: the page in Node: escaping, `data-label` on every cell, the reason when there is no estimate, the order (académie, then
  name; shuffled figures give the same order), paging, filters, the situation button, nothing personal sent.
- E5: the profile status (validated, escaped), the profile bar, Mes vœux, Plan B and the "Mon parcours" delegation, in Node.
- E6: the formation summary tile. E7: wording and wiring.
- E8: 49 seeded bugs in the rule, the routes, the page, the profile and the wording, each caught.

**Independent review** (a second agent, not shown the red team's conclusions). Its findings, all fixed:
- the published "autres candidats" columns (above);
- a visitor with no profile who picked an académie got a half-filled terminale profile, with zones: the académie is now kept apart;
- a reorientation profile kept its old bac fields, still read by the map zones, the doublette and jury cards, the evolution chart
  and the BUT rows: every such read goes through `bacProfile()`, which returns nothing outside terminale;
- a late answer could draw the list over another page (marker set before the first await);
- the formation page had the estimate without its counts: a folded card in "Plus de chiffres sur l'admission";
- "0 %" now says "rare cette année-là, pas forcément fermé"; four doors in a 2 x 2 grid; a clear 404 for an unknown mention.
Each gap it found in the red team is now a check and a mutant.

## Sprint 22: accompaniment (owner's go, 2026-11-11)

**Why.** Students choose their vœux with an adult (parents, professeur principal). They also need the campaign's dates, and the
seconde/première students choose specialties before Parcoursup. The product audit found no way to share a list and no calendar.

**What the data says.**
- The 2027 calendar is a PDF on parcoursup.gouv.fr (published October 2026). That host is blocked in the sandbox, so a new
  workflow, `suptracker-calendrier`, fetches it with `scripts/calendrier_fetch.py`, which only accepts parcoursup.gouv.fr
  addresses. It is triggered by a push of `data/calendrier/request.json`.
- The workflow stores three versions of the PDF and their text. The dates agree, but the first version's heading reads
  "samedi 10 juin 2027" where the others read "samedi 10 juillet". 10 June 2027 is a Thursday.
- The seconde/première entry uses the stage-1 figures of "Mon parcours" (share of each doublette among a filière's bac général
  admits, 2022-2025, counting-break campaigns excluded).

**What changes.**
- `suptracker/calendrier.py` reads each official step with one fixed rule anchored on its wording. A date is served only if
  every version prints it identically with its true weekday; otherwise the step says "date à vérifier sur parcoursup.gouv.fr".
  All 9 steps are verified, from the opening of the 2027 formation map (17 December 2026) to the end of the complementary phase
  (9 September 2027).
- Calendar routes and page:
  - `/api/calendrier` and `/api/calendrier.ics` (shared cache; all-day events, the same file for everyone).
  - `#/calendrier`: the next step and its countdown, the three official steps, what to do on SupCompass at each one, and
    "le calendrier officiel fait foi".
- `#/accompagner`, for parents and professeurs principaux: what the figures show, what SupCompass never does (no admission
  prediction, no ranking, no account), how to look at the student's list together, and questions for the conversation.
  The page is printable.
- `#/premiere`: three specialties of première give the three possible terminale doublettes. For each filière, the page shows
  the share of each doublette among the admits. Rows are ordered by where these bacheliers go, never by a chance. The page says
  it is a composition of admits, not advice.
- Mes vœux gets "Partager ou imprimer ma liste":
  - The link is `#/liste/<codes>[/<profile>]`. Everything after "#" stays in the browser, and nothing is stored.
  - The profile (bac, specialties, mention) is in the link only if the student ticks the box. The académie and the lycée are
    never in it.
  - `#/liste` reads zones only with a joined terminale profile, the estimated access outside terminale, and official rates
    otherwise.
  - "Ajouter à ma liste" merges up to 10 vœux. It never replaces the recipient's list or profile.
- Printing hides the menus and buttons and adds the date and "pas des chances d'admission".
- Menus: "Calendrier" and "Accompagner un élève". The home page gets links to seconde/première, the calendar and the adult page.

**Red team** `scripts/redteam_accompagnement.py` (T1-T8), via `tests/test_accompagnement.py`:
- T1: the calendar re-derived independently from every version (each date printed with its true weekday next to its wording;
  the known misprint never read), plus crafted versions: disagreement, wrong weekday, missing step, a range ending before it
  starts, hostile text, no file.
- T2: the .ics parsed independently (CRLF, lines of at most 75 octets, exclusive end, unique ids, escaping, a stable file).
- T3: routes, cache, no audience event, the fetch script refusing foreign hosts, the source register, and the Vercel bundle
  (PDFs out, text in).
- T4: the calendar page at fixed dates (countdown, states, unverified date said, escaping, race).
- T5: seconde/première (pairs, each cell its own share, order, missing and rare doublettes, stored choices validated).
- T6: the shared list (validation, link round trip, profile only on request, reading per profile, merge, race).
- T7: wording and wiring.
- T8: seeded bugs, each caught.

**Independent review** (a second agent, not shown the red team's conclusions). All its findings are fixed:
- The shared list showed the bac techno / pro series ESTIMATE under "Taux d'accès officiel": it now shows the official rate.
- A student with no stored profile could share the page's default profile (MATHS + SES): the box is offered only with a stored
  profile.
- Unread dates: the page said "campagne terminée" and the .ics was an empty file. The page now says the dates must be checked,
  and the .ics answers 404.
- Fetch script:
  - a run that reads no PDF keeps the previous log and fails;
  - a redirect off parcoursup.gouv.fr is refused;
  - the PDFs are no longer committed (their illustrations are not under the Licence Ouverte), only their text and digest;
  - the workflow runs weekly.
- Printing in dark mode gave light text on white paper: the print rules redefine the colour tokens.
- Robustness:
  - a cut link ("%E0%A4%A") no longer breaks the router;
  - races before the page marker are closed;
  - a choice made while the doublettes load is kept;
  - a server failure is no longer said as "absent".
- The shared list hides the recipient's own profile bar and tab.
- "Today" is Paris's date.
- The link no longer carries the bac pro route (data minimisation), and codes are trimmed.
- Wording: official step names, and the complementary phase as the PDF words it.
Each review gap is now a red-team check with a mutant.

## Sprint R1: menus that follow the student's journey, and an explained "Mon profil" (owner's choices, 2026-11-11)

The site was rebuilt around the journey of a student, a parent or a *professeur principal*. The owner chose the four options
recommended in the redesign proposal: one "Explorer", one sourced figure for the profile (R2), the profile sent but never kept
for the zone filter (R3), and navigation + profile first (this sprint).

**Menus.**
- On a phone, the bottom bar is **Explorer · Mon profil · Mes vœux · Calendrier · Plus**. "Plus" holds the comparator,
  Comprendre l'appel, Vraie sélectivité, Spécialités, Qualité des données, Glossaire, and "Parents et professeurs".
- On a wide screen, the top menu has the same four entries, a **Comprendre ▾** menu (the same six reading aids) and
  "Parents et professeurs". On the right, a **profile chip** shows "bac général · MATHS + SES · bien" (or "Créer mon profil")
  and opens the profile page. Both menus open on a click and close on Escape (focus back on their button) or on a click elsewhere.
- **Explorer** is one place with three views of the same offer: **Liste** (search), **Carte** and **Métiers**. The switch sits
  at the top of the home, the search results, the map and the job catalogue. Every formation page counts as Explorer.
- **Mon profil** covers the profile page, "Où je me situe" (the former "Mon parcours", same address `#/parcours`),
  "Je me réoriente" and the seconde/première page. Old addresses keep working.

**"Mon profil" (`#/profil`)** is the one place the profile is edited.
1. *Votre situation*: en terminale, je ne suis plus en terminale (reorientation, sprint 21), or a link for seconde/première.
2. *Votre bac*: series, then the two specialties (bac général) or the series and specialties / bac pro specialty (sprint 20),
   Mathématiques expertes when Maths is chosen.
3. *Votre mention visée*.
4. *Où vous êtes*: académie, lycée (optional), boursier.

Every field says what it is used for, in plain words (no column name). Only the fields of the chosen situation are shown:
outside terminale, the académie alone. The **first save is explicit** ("Enregistrer mon profil": nothing is read for the student
before it); once a profile exists, each change is saved at once. Switching to "Je ne suis plus en terminale" keeps the bac fields
already entered, and switching back restores them. With none stored, the form shows the defaults and asks to save again: a bac
field is never invented. "Effacer mon profil" asks for a confirmation in the page and keeps the vœux list.

The page then lists what the profile changes (formation page, map, Mes vœux, Où je me situe) and what happens to it. It stays
in the browser. To read the zones, the pages send the bac, specialties, mention and académie: answers are not stored and no
audience figure carries them. The lycée is searched in the browser and never sent. A shared list includes the profile only when
the box is ticked. The page itself sends nothing but the vocabulary request.

Every prompt that used to point at "Mon parcours" to fill in a profile now opens "Mon profil". The home page says which profile
the figures are read for, or invites the student to create one.

**Red team** `scripts/redteam_navigation.py` (U1-U8; `tests/test_navigation.py`):
- U1: the menus, and every page reachable from both.
- U2: the route → tab tables and the closed analytics routes.
- U3: the chip, run in Node (escaped, validated, hidden on the stats and on a shared list).
- U4: the form, run in Node (fields per situation, an explanation per field, escaping, explicit first save).
- U5: reading the form (no invented bac field, validated status, a bac techno/pro route kept only with the same bac).
- U6: the browser flow (`--browser`): first save, saving on change, situations, erase, menus, phone screens.
- U7: wording and privacy.
- U8: 27 mutants built in memory.

Red teams that read the old menu or the old form location were updated: ux X3/X6/X12/X14, reorientation E5/E7, lycée Y8,
voies W7/W8, semblables K7/K9, accompagnement T7/T8.

**Independent review (before Codex): seven defects fixed, each now caught by the red team.**
1. "Retirer" (lycée) saved the profile before "Enregistrer".
2. Enter in the lycée box saved it too.
3. A situation switch with no saved profile stored at once and lost the draft. It is now part of the draft, and the bac fields,
   lycée and boursier come back when switching back.
4. "C'est votre lycée ?" from a search stored invented bac fields. Without a profile it now only pre-fills "Mon profil".
5. "Où je me situe" could draw over "Mon profil" after a late answer. It now has a render marker, checked after every await.
6. The chip and the profile bar stayed visible on the stats page: their `display` beat the `hidden` attribute.
7. The focus went back to the first situation radio after a switch.

Smaller fixes from the same review:
- identical specialties are flagged on "Mon profil", and "Où je me situe" links there;
- "Mathématiques expertes" is kept when its box is not drawn;
- a menu closes on a click on one of its links.

## Sprint R2: "Pour votre profil", one sourced figure beside the official access rate (owner's choice, 2026-11-11)

The formation page's summary ("L'essentiel") now shows two rates side by side. First comes the **official access rate**
(all candidates, main phase). Next to it comes **one figure for the student's profile**, with its source in words. The owner
chose this option, "Un seul chiffre sourcé": one figure, never several competing ones.

The figure is the one the "Selon votre bac" card already shows, chosen by the same rules in the same order (`profileRate`).
A published figure replaces an estimate and never sits beside it.

| Profile | Figure, in this order | Shown as |
| --- | --- | --- |
| Bac général | the formation's own report, when it has a bac général table: the student's doublette row, else its "Autres doublettes" line | "publié · rapport du jury 2025" |
| | otherwise, the similar formations' estimate (`estimateSemblable`) | "estimation · rapports de N formations semblables" |
| | otherwise, the card's "votre bac" row: the formation's bac général proposal rate, from published counts | "taux de proposition de cette formation (effectifs publiés)" |
| Bac techno / pro | the student's line of the report (`pickVoie`, sprint 20) | "publié" |
| | otherwise, the card's "votre bac" row: this formation's proposal rate for the student's route, for the page's own campaign | "taux de proposition de cette formation (effectifs publiés)"; "peu de candidats (n)" below 20, as on the card |
| Not in terminale | the estimated access outside terminale (sprint 21), in its own tile | (no zone tile) |

If the report has a bac général table but no row and no "Autres" line for the student's doublette, the tile says so. No
estimate stands in for it. A report figure is shown with its counts ("7 sur 9 candidats"). A bac général profile without two
distinct specialties gets a link to "Mon profil", never a figure.

A report SIES has not cross-checked yet carries "pas encore recoupé". The tile opens the "Y entrer" tab, where the card gives
the calculation.

The summary has 5 tiles with a terminale profile: official rate, for your profile, zone, admits, jobs. It has 4 without a
profile (one tile invites the student to create one) and 4 outside terminale. On a phone the tiles sit two by two and the fifth
spans the row. The page only rearranges figures it already had: no new request and no new data.

**Two arts specialties (owner's rule, 2026-11-12).** In terminale a student keeps two different specialties of the three of
première, and only one of them can be artistic. The form has a single "Arts" code, and its second list never offers the
specialty picked first. What the form shows is what is stored (Codex): when the first specialty is set to the second one, the
pair is made distinct before it is saved (the former first specialty takes the second place, `spe2Of`). A stored profile with two
identical specialties (an older one) is shown as invalid: "Choisissez" is selected in the second list, with a warning that zones are
not read before, and nothing is replaced until the student picks. The national `ART+ART` rows are not a doublette a student can
hold, so they are never asked for. Red team navigation U4-U6 checks the rule, its wording, the save and the browser (7 mutants).

**Independent review (before Codex).** The first version filled the bac techno / pro fallback from Plan B. That was the latest
campaign's estimated series access, and it caused four problems:
- it ignored the "fewer than 20 candidates" rule;
- it used its own "rare" rule;
- it was unlabelled on an older-session page;
- it was a figure the card does not show.

The tile now shows the card's own "votre bac" row for the page's campaign, with the card's "peu de candidats" flag.

**Codex (PR #54).** The route rate and the estimates carry every campaign of the formation's lineage, and their top-level figure
is the latest one. A 2022 page could therefore show a 2025 rate beside "Taux d'accès 2022". The tile now reads the trend entry
of the page's own campaign; with no entry, it shows no figure. Red team Z1 now also covers about 140 real older pages.

The same independent review led to these wording fixes:
- the rate computed from published counts is no longer called "publié";
- a report figure now carries its counts;
- labels replace raw specialty codes.

**Red team** `scripts/redteam_tauxprofil.py` (Z1-Z6; `tests/test_tauxprofil.py`):
- Z1: the page's figure equals the one re-derived in Python from the modules' twins (`rapports.pick`, `semblables.estimate`,
  `doublettes.estimate`, `voies.pick_voie`).
  - Cases: about 420 real formation × profile pairs, plus crafted report and similar-formation payloads, so every branch is
    tested on the synthetic warehouse too.
- Z2: the card's headline or its "votre bac" row equals the tile, and a published tile never has an estimate beside it.
- Z3: the tile and the summary, run in Node: escaping, sources and counts in words, the "peu de candidats" flag, tile counts and
  order.
- Z4: wiring, layouts, feature and docs.
- Z5: the browser check on real formations (`--real`).
- Z6: 15 mutants, run only on a passing baseline.

The ux (X12, X16) and reorientation (E6) harnesses now load the R2 helpers.

## Sprint R3: advanced filters shared by the search and the map (owner's choices, 2026-11-12)

The search and the map now offer the same filters, cut with the same limits (`suptracker/filtres.py`, served in `/api/meta` as
`filtres` and read by the page):

| Group | Values | What it reads |
| --- | --- | --- |
| Zone pour votre profil | sécurité, cible, ambitieux, autres | the zone of "Où je me situe" for the profile sent with the search (search only; the map already had its zones) |
| Type d'établissement | public, privé sous contrat, privé payant | `contrat_etab` (Plan B's rule for the paid ones) |
| Capacité | < 20, 20-49, 50-99, ≥ 100 places | the published capacity of the formation's own campaign |
| Phase complémentaire | admitted candidates / none | admits in the complementary phase of its own campaign: admits of a past campaign, never places this year (the page says so) |
| Taux d'accès officiel | < 30 %, 30-59 %, 60-89 %, ≥ 90 % | the official rate; a formation without a published rate is in no band |

Each band includes its lower limit and excludes its upper one.

**The data (2025, checked first).** The capacity is published on every row: P25 18 places, median 30, P75 50, P90 110. 6,186 of
14,252 formations admitted candidates in the complementary phase, and 8,009 received complementary vœux. There are 11,108
public formations, 1,938 private under contract and 1,206 fee-charging private ones. 15 rows carry no official rate.

**How the search filters.** `/api/search?avance=true` takes the whole result set of the search, with its own option filters,
and adds the formations' own campaign rows: capacity, complementary admits and status. When a profile is sent (bac, specialties,
mention), it also reads the zones of the latest campaign's results: `journey.stage2` on each formation's own type, with `only` its
codes. These are the zones of "Où je me situe", Mes vœux and the map. A result of an older campaign never takes the zone of
the latest one, even with the same code (red-team finding).

The search's own filters (type, académie, selectivity) are applied on the server too. Every group, the search's own included,
is counted with the other groups applied, so a count is exactly what a click returns. Options stay conjunctive.

The order is the search's relevance order: nothing is sorted by a figure.

Every result set gets its zones: the cost grows with the number of types, from about 1 s for "informatique" (800 results,
23 types) to 1.5–2.5 s for the broadest queries ("lycee", 7,206 results; "universite"). The answers sit in a small in-process
cache, keyed by warehouse, campaign, profile, type and codes, so paging and ticking reuse them.

The independent review found that a first 6,000-result limit made a zone filter silently empty on broad searches, and that the
limit was counted before the student's own filters. The limit is gone. The review's other fixes:
- outside terminale, the zone group says nothing (no invitation to create a profile);
- a zone chip left in a shared link without a profile is dropped.

**Privacy (owner's choice "Profil envoyé, rien gardé").**
- The profile is sent only from a terminale profile with two distinct specialties.
- It is used for this answer only. `/api/search` stays no-store.
- The audience event keeps the query, the total and the refined flag, never the profile or the zone.
- A zone filter without a profile, an unknown key, two identical specialties or an unknown series are refused (422).

**The page.** The groups sit under "Filtrer", with their counts. Every ticked option is a removable chip. Each result shows its
zone pill, its capacity and an "admis en phase complémentaire 2025" badge. Without a profile, the zone group links to "Mon
profil".

**The map.** The map gets the capacity, complementary-phase and official-rate groups, with the same bands, from the payload's
`capa_fin` and `acc_pc`. Apprenticeship offers have no figure and fall in no band.

**Red team** `scripts/redteam_filtres.py` (FI1-FI9; `tests/test_filtres.py`):
- FI1: the bands, Python and page alike.
- FI2: the filtered search re-derived independently on 60 searches (6 queries × 10 filter combinations, 3 profiles): the
  kept list, the total and every facet. The zones come from the FULL type, not the `only=` call.
- FI3: privacy and validation.
- FI4: the order.
- FI5: the page, run in Node.
- FI6: the map payload and the map's filter against a Python filter.
- FI7: the browser check.
- FI8: 15 mutants, on a passing baseline.
- FI9: wording and docs.

## Sprint R4: result cards, zone shapes, charts and colour tokens (owner's go, 2026-11-12)

The last step of the redesign changes no figure. It changes how the figures are drawn. Some ideas come from the design
references in `docs/design-references/`: a single data colour (WattVision), a coloured left edge on cards (Flip7), restraint and
tabular figures (Genesis). The rest comes from the brief in `docs/brief-ui/`: a palette coded twice, with shapes and labels, for
colour-blind readers. The brief's scores and simulated ranks stay out: SupCompass never shows a chance.

**Zones: a colour, a shape and a name, everywhere.**
- One helper, `zoneShape`, draws every zone with the map's shapes: rond = sécurité, carré = cible, triangle = ambitieux, and an
  empty ring for every other reading.
- It draws the map markers, the "Où je me situe" chart, the pills (`zonePillHtml`), the badges (`zoneBadge`), the result cards,
  Plan B, the shared list and the summary tile.
- A zone is never drawn by hand any more. The map card and list used to show a coloured word, and Mes vœux and Plan B a coloured
  border: they now use the same badge.
- Hors-profil, indéterminé and non ouvert have their own readable token, `--zone-autre`. Before, `indéterminé` was drawn in the
  border colour and could not be read on a white card.

**Search result cards (`resultCard`).**
- When the zones are read for the profile, the card takes its zone's token as its left edge, never the accent, and its pill.
- The figure column says what the figure is: "taux d'accès officiel".
- For a bac techno or bac pro profile, the card adds the same stage-2 row's estimated access for the series. This is the
  "Accès estimé" of Mon parcours, said as an estimation, with "peu de candidats" below 20 candidates of the series.
  `filtres.zones` carries it, read from the full type's row.
- Data check (real warehouse, three searches): 358 of the 360 zoned bac techno or pro results have an estimate, and 70 of them
  are fragile. Bac général gets no second figure here: its doublette figure needs the formation page (R2).
- Capacity has a drawn icon, and figures use tabular numbers.

**Charts: colour only where it means something.**
- Two chart colours were the zones' own (`--c1` = cible blue, `--c2` = ambitieux orange), and a third was close to sécurité
  green. The admits-by-mention bars therefore looked like zones.
- The data series now use a neutral ramp (`--c1` darkest to `--c6` lightest, biased like the page's neutrals). It is ordered for
  the mention bars and the offer timing (which was a blue ramp, the cible blue).
- On a line chart, each neutral series also has its own dash pattern, and `lineLegend` draws the same dash.
- Colour stays only for the zones, the bac routes and the accent. The national doublette line no longer borrows the bac techno
  colour.
- Every chart has an accessible name: its series and its years.
- The ⚠ emoji markers became a drawn icon or a text badge (`n<20`, `sous-vœu`), and the "Filtrer" gear became a drawn icon.

**Tokens.**
- `--zone-ambitieux` is darker in the light theme (`#b9460f`). The pill's white text read 4.41:1 on the old orange, below WCAG
  AA; it now reads 5.3:1, while staying far from the bac techno colour.
- Shadows are tokens (`--shadow-tip`, `--shadow-pop`) with a dark-theme value.

**Red team `scripts/redteam_visuel.py` (VI1-VI10), `tests/test_visuel.py`.**
- **VI1, tokens:** no colour literal in a rule or in app.js; the same tokens in the three theme blocks; no emoji as a CSS marker;
  no bac route colour on a doublette line.
- **VI2, data ramp:** neutral, ordered, at least 60 RGB apart from every zone, route and accent colour.
- **VI3, contrast:** text 4.5, pill text 4.5, zone marks 3, in every theme.
- **VI4, zone marks:** shapes, mark and name, escaping, one helper.
- **VI5, the card:** escaping, edge, official rate labelled, estimate only when given (0 % included), no chance wording.
- **VI6, the API:** each estimate re-derived from the full type's stage-2 row.
- **VI7, charts:** names, dashes, the legend's dashes, gaps, no emoji marker.
- **VI8, browser:** light, dark and phone, bac général and techno; card edge colour = pill colour, charts named.
- **VI9, docs.**
- **VI10, mutation test:** 26 mutants, all caught.
- The red teams that drew zones by hand (carte, ux, voeux, admis, filtres) now load the shared helpers.

## Sprint R5: a continuous average inside the mention (owner's choices, 2026-11-12)

The owner asked for a finer profile: six bands and a continuous reading of the student's average, with a normal curve centred on
the middle of each band. The owner chose the honest version: a continuous POSITION among the admits, shown as a range and never as
a chance. SIES publishes how many admits hold each mention, never their marks and never the candidates by mention. An admission
probability per mark therefore has no denominator and cannot be computed.

**Bands.**

| Band | Marks | Centre |
| --- | --- | --- |
| Rattrapage | 8 to 10 | (counted in sans mention) |
| Sans mention | 8 to 12 | 11 |
| Assez bien | 12 to 14 | 13 |
| Bien | 14 to 16 | 15 |
| Très bien | 16 to 18 | 17 |
| TB félicitations | 18 to 20 | 19 |

SIES counts the bac obtained at the rattrapage with "sans mention" and does not publish it apart. The sans mention band is
therefore 8-12, centred on 11 as the owner asked: a rattrapage sits at its bottom, and the position stays continuous at 10 and
never decreases with the average.

**The reading** (`journey.within`, `journey.resolve_mention`, page twins `withinBand`, `positionMoyenne`).
- share of admits below the average = (admits of the lower bands + w × admits of the student's band) / admits with a known mention;
- w is the within-band fraction under a normal curve centred on the band (σ = 1 point, truncated to the band), the reading the
  zone uses;
- the uniform spread gives the other end of the range;
- the published bounds (the band's bottom and top) frame both;
- a zone is "incertain" when the uniform hypothesis gives another zone;
- for bac général, the bounds of the mention × series table are mixed with the same w (`series_position`).

Without an average, the reading stays that of the band's top (w = 1). A regression check compared the new and old stage-2 code
without an average: 5,080 identical rows.

**Data check.** "Assez bien" alone holds a third of the néo-bachelier admits (33 %), and 35 % of the admits of a median formation.
Inside one band, the average moves the position by up to 30 points. Example, a BTS biologie médicale:
- 12.4 → 45 %, 13.0 → 59 %, 13.9 → 79 %;
- the mention alone → 80 %.

**Everywhere a zone is read.**
- "Où je me situe", Mes vœux, Compléter, Plan B, the map and the search zones all take `moyenne` (8-20) and give the same zone.
- A mention that contradicts the average, a rattrapage at 10 or more, and an average out of 8-20 are refused (422).
- An answer read for an average is never shared-cached (`cache.header(..., fine=True)`): the public routes were cacheable for a
  coarse band, while an average to the tenth is a fine profile.
- The repère keeps only the access-rate range with an average: its share ranges and zone stability were measured per band.
- A shared list never carries the average.

**Bug fixed on the way.** The map asked for zones only for the codes `sm/ab/b/tb`, while the profile stores `sansmention`, so a
sans-mention student never saw zones on the map. The page now sends the profile's own codes, and the API still reads the old `sm`
as "sans mention".

**Pages.**
- "Mon profil" lists the six bands with their marks and takes an optional average ("13,4" or "13.4", rounded to the tenth). The
  average sets the band (the list follows it). An invalid average is said, never saved or silently dropped.
- The tables say "admis sous votre moyenne (estimation)" and show the range of the two hypotheses.
- The formation page has a new folded card, "Votre moyenne parmi les admis". Its curve runs from 8 to 20: the published points sit
  at the band edges, with the two hypotheses between them and the student's average marked. It states:
  - the range, said as an estimation;
  - the published bounds;
  - the rattrapage note;
  - a small cohort flagged;
  - all bacs (mentions are not published by series);
  - "des repères, pas des chances".
- New method text "moyenne" and glossary entry. The "mention" entry now lists the six bands.

**Red team `scripts/redteam_moyenne.py` (MO1-MO9), `tests/test_moyenne.py`.**
- MO1, the model: the within-band fraction re-derived by integrating the truncated normal density, every edge, resolve_mention.
- MO2, the Node twins on real mention counts (erf within 1e-6).
- MO3, stage 2 re-derived from independent counts on 12,128 rows: continuity at 6,064 band edges, never decreasing, the band's top
  without an average, uncertain when the hypotheses disagree (with the page's own bac-général reading).
- MO4, the API: same zone on every route, 422 cases, no-store, the old `sm`.
- MO5, the page in Node.
- MO6, wiring.
- MO7, browser.
- MO8, mutation test: 17 mutants, all caught.
- MO9, the method text and glossary.

**Independent review.** It found four defects, all fixed, each with a red-team check.
- Mes vœux printed "mention undefined" for TBF and rattrapage profiles.
- Plan B named the raw stored mention.
- The success-beyond-licence card read the "assez bien" row for TBF (TBF now reads the "très bien" row) and for the rattrapage
  (now the published "passable, 2nd groupe" row).
- A rattrapage profile without an average was told "sous votre moyenne". The routes now echo the student's OWN average, and the
  scatter labels follow the stored profile.

A known limit, said rather than hidden: at exactly 8/20, both hypotheses put the student at the very bottom of "sans mention", so
almost every formation reads "hors profil". The position is a model, and the card shows the published bounds beside it.

## Sprint R6: the average stays in the browser (owner, 2026-11-12)

Since R5, the student's average ("13,4") travelled with every request that reads a zone. Every such answer was then computed on
demand instead of being served by Vercel's cache, and a fine personal figure left the phone. R6 keeps the average in the browser,
as the lycée and the map position already were.

**How.**
- The page sends the mention BAND only (`mentionParams`; a rattrapage is sent as "sans mention", the band SIES publishes it in).
  The answers are the same for every student of a band, so they stay shared-cached.
- Every stage-2 row carries what the reading needs (`lec`): admits with a known mention, admits up to the band, admits in the band,
  and per campaign the series bounds of the band and of the band below; plus the two rules that do not depend on the average
  (closed to the series, fragile series rate). Each trend point carries its own three counts.
- The page reads the zone itself (`relire`, `lire`): the twin of `journey.stage2` with an average (`zone_reading`,
  `series_position`, `wilson`, `classify_zone`, the uniform reading that makes a zone uncertain). `erf` is now a series accurate to
  ~1e-15 (it was Abramowitz-Stegun, 1.5e-7), so the twin agrees with Python's `math.erf`.
- Plan B and Compléter ask with `pool=true`: the server returns every candidate the average-independent rules keep (same filière,
  not the target or a listed vœu, not the same concours pool, not closed, not fragile, not a small cohort, a published rate), with
  its ingredients, exact distance and tie-break. The page applies the zone rules, the paid filter, the order and the caps
  (`planBLocal`, `completerLocal`). Mes vœux re-reads its rows and its list reading (`voeuxLocal`, twin `readList`); the map asks
  `lecture=true` (`carteZonesLocal`).
- Without an average, the pages use the answers as before (no pool, no re-reading).
- The one exception, said in the method text: the search's zone filter is applied by the server on every result, so the search
  still sends the average. The search is never cached and never records the profile.
- The server still reads `moyenne` (unchanged, still never cached). It is the ORACLE the red team compares every twin with.

**Red team `scripts/redteam_lecture.py` (LE1-LE9), `tests/test_lecture.py`.**
- LE1: every row's ingredients re-derived from an independent SQL read of the lineage; invariants.
- LE2: stage 2, the page's reading of the band answer = the server's reading with the average, for 5 types, 3 series and every
  band (edges, rattrapage with and without an average): 15,552 rows, zones and "incertain" exactly, shares, intervals, series
  bounds, positions and trends within 1e-9.
- LE3: Plan B, 126 answers (ok, aucune, déjà accessible), every alternative in order.
- LE4: Mes vœux, 104 lists × averages, every row and the list reading; `readList` = `read_list` on 200 random lists.
- LE5: Compléter asks only when the page's own reading finds no sure safety, then shows the server's suggestions in order.
- LE6: the map (86,128 zones), the cache policy of each answer, the pool answers.
- LE7: wiring and wording (no query carries the average except the search; every zone goes through the twin).
- LE8: browser, no request carrying the average.
- LE9: mutation test.

## Sprint R7: "Construire ma liste", the site in five steps (owner, 2026-11-12)

Everything a student needs already existed. What was missing was the thread for a 17-year-old who lands on the site without
knowing where to start. `#/guide` puts the five steps in one place, in any order the student likes:

| Step | Done when | Its links |
| --- | --- | --- |
| 1. Mon profil | the profile can be read: outside terminale, or a bac, a mention or an average and, for bac général, two different specialties | Mon profil |
| 2. Explorer les formations | a formation page was opened in this browser, or the list has a vœu | search, map, jobs |
| 3. Ajouter des vœux | the list has a vœu (n of 10 said; Parcoursup vœux are not ranked) | Mes vœux |
| 4. Garder au moins un vœu de sécurité sûr | the list's reading counts a sure safety; "sans objet" outside terminale (no zone is published), with a link to "Je me réoriente" | Mes vœux (Compléter ma liste) |
| 5. Partager ma liste | the link was copied or the list printed in this browser | Mes vœux (share card) |

- **Local only.** The guide reads the stored profile, the list and two flags set in this browser (`guideVu` by a formation page,
  `guidePartage` by the share card). It records no event of its own and sends nothing to follow the progress; the page view is
  counted like any other page (closed route list).
- **One reading.** Step 4 reads the list with the profile bar's own query (`vxQuery`) and the R6 twin (`voeuxLocal`), so the
  average stays in the browser. It reuses the bar's reading when it has one. There is no request without a profile, outside
  terminale, or with an empty list. A failed reading is said, and a late answer never draws over another page.
- **Wording.** A sure safety is described with its fixed rule (access rate at least 70 %, at least half of the admits with the
  student's mention or lower, no uncertainty); "des repères, pas des chances d'admission"; vouvoiement.
- **Entry points.** A card on the home page (before the four doors, with the steps done), a link in Mes vœux, the route `#/guide`
  in the "Mes vœux" tab.

**Red team `scripts/redteam_guide.py` (GU1-GU8), `tests/test_guide.py`.**
- GU1: `guideState` against the rules written again in Python, on 3,000 random states (every status seen).
- GU2: the page drawn for 302 states (links, progress ARIA value, the next step highlighted and linked, escaping, wording, the
  drawn check mark).
- GU3: the reading with a fake API (no request in three cases, the bar's query, reuse, failure, race, escaping, and a row the
  server reads "cible" that the browser reads as a sure safety with the average).
- GU4: the flags stay in the browser; GU5: entry points and docs; GU6: a student walks the five steps on a phone (browser);
  GU7: outside terminale; GU8: mutation test, 28/28.

## Sprint R8: accessibility audit, WCAG 2.1 AA (owner, 2026-11-12)

**Audit.** axe-core 4.10 (WCAG 2.1 A and AA rules, plus best practices) on the 21 pages, each on a phone and a wide screen, in light
and dark (84 page-modes), followed by checks no scanner does: keyboard paths, focus after a navigation, page titles, reflow at
320 px, the contrast of every colour token, tooltips. Before the fixes:

| Finding | WCAG | Fix |
| --- | --- | --- |
| `<main>` was a live region: a screen reader read whole pages aloud at every change | 4.1.3 | `<main>` is focusable and silent; one polite status line says "Page : <titre>" |
| every page had the same tab title | 2.4.2 | the title is the page's h1, "<h1> — SupCompass" |
| after a click the focus stayed on a link that no longer existed | 2.4.3 | the focus moves to the new page's heading (never on the first load); a page left before its answer came never takes the focus back (Codex) |
| no way to skip the menus | 2.4.1 | a skip link, the first Tab stop |
| five pages had no h1 (search, comparator, specialties, quality, glossary); a heading skipped a level | 1.3.1 | one h1 per page, headings in order |
| scrolling tables could not be reached with the keyboard | 2.1.1 | each is a focusable region with its own name |
| tooltips: their text never reached screen readers, and Escape did not hide them | 1.3.1, 1.4.13 | the text is the button's name; Escape hides it until the pointer or focus leaves |
| form fields' edges at 1.3:1 | 1.4.11 | `--line-input` at 3.6:1 (light) and 3.6:1 (dark) |
| the specialties page and the evolution charts overflowed a 320 px screen | 1.4.10 | the select and the chart grid shrink |
| the lycée list had no name; empty table headers; the map's attribution link by colour alone | 4.1.2, 1.3.1, 1.4.1 | named list, "Actions" / "Indicateur" headers for screen readers, underlined link |
| an unreadable average was said but not tied to its field | 3.3.1 | `aria-invalid` on the field, removed once valid |

After the fixes: 0 axe violations on the 84 page-modes, 0 JS errors.

**Red team `scripts/redteam_a11y.py` (A1-A6), `tests/test_a11y.py`.**
- A1, the shell: language, skip link first, `<main>` focusable and silent, one status line, search and menu landmarks.
- A2, the page code: tooltips, title + status + focus after every navigation (errors included), reachable and uniquely named
  tables, named lycée list, `aria-invalid`, no empty header.
- A3, contrast with the WCAG formulas on every token, light and dark: text and links >= 4.5:1; field edges, focus ring and zone
  marks >= 3:1.
- A4, browser (`--browser` / `--real`; axe-core when installed, `AXE_CORE_JS` or a global npm install): every page, one h1 and
  its title, no horizontal scroll at 320 px, the skip link, the focus after a click, the menu with the keyboard, Escape on a
  tooltip, the tables.
- A5, mutation test: 24/24. A6, docs.

Still to test by hand with a real screen reader (VoiceOver, NVDA, TalkBack): the map (Leaflet's markers; the list beside it
carries the same information), and the reading order of long tables on a phone.


## Sprint R9: searching from the map (owner's eight points, 2026-11-12)

The owner reviewed the map page and asked for eight changes. Analysis first (real data, campaign 2025), then the choices he made.

**What was wrong.**
- One type of diploma and one mention at a time, chosen from two drop-down lists above the page.
- Mentions are the institutions' own labels: 224 "mentions" for 237 double licences ("Mathématiques / Informatique" in ten spellings, and "Informatique / Mathématiques" too), 24 for 27 CUPGE, 17 for 26 CPES.
- Order: mentions by number of formations; diplomas by a case-only sort, so "Écoles d'ingénieurs" and "Études de santé" fell after "Sciences Po".
- One figure per formation (the official access rate).
- 1,077 formations of the latest campaign never had a zone (CPES 26, CMI 70, licences pro 30, DU 91, FCIL 480, preparatory years 128...). The zone reads only the formation's own published counts, but stage 2 only ran on the types of the SIES specialty dataset, which has none for them.

**What changed.**
- **Layout.** Wide screen: filters and map on the left, the list in the middle, the chosen formation on the right (owner's choice). Up to 1,180 px: filters and map, then the chosen formation above the list. Phone: one column, filters folded under "Filtrer", nothing wider than the screen. Choosing a formation in the list no longer moves the map (the list follows the map: it shrank to one row).
- **Several diplomas and mentions at once.** Checkboxes with counts. Each type of diploma is loaded on its own (one cacheable answer per type), the mention groups are kept in the browser. A link `#/carte/<diplôme>[/<mention>]` still works, an old raw mention label opens its group; a stored selection is never trusted (unknown labels dropped).
- **Mention groups by fixed rules (`carte.groupe_of`), never fuzzy matching.**
  - Double licence: the unordered pair of disciplines, each under one spelling (`DL_DISCIPLINE`). "Économie" and "Économie et gestion" are one discipline, "Gestion" another (owner). 224 → 75 groups.
  - CUPGE and CPES: one rule per family, read in order (`FAMILY_RULES`). CUPGE 24 → 6, CPES 17 → 8.
  - Licence and L.AS: only near-duplicates (the three "Théologie", "Cinéma" / "Cinéma et audiovisuel", "Histoire de l'art").
  - Every other diploma keeps its labels. The formation keeps its own label in the list; each group lists the labels it gathers.
- **French alphabetical order** (`carte.sort_key`: accents and case ignored) for diplomas and groups.
- **Zones for formations with no SIES type.** `journey.stage2` reads them under `J.SANS_TYPE`, ONLY for listed codes (`only`): never a national list of unrelated formations. A row does not depend on the set it is read with. The map, Mes vœux, Plan B (with the untyped formations of the same filière), "Compléter ma liste" and the search's zone filter all read them. 1,077 of 1,077 placed.
- **Three figures per formation, always in the same place.**
  - The official access rate.
  - The figure for the student's doublette: `voeux.figures`, the function Mes vœux reads, now shared (`/api/carte/chiffres`, one page of the list, 40 codes at most, coarse profile, shared-cached like the zones). Own report row first, else similar formations, else the national group: the same figure as Mes vœux and the formation page. Bac techno / pro: the report's lines come back and the page picks the student's line (`pickVoie`): the series or specialty is still sent only to `/api/voeux`.
  - The average's position among the formation's néo-bachelier admits, a RANGE read in the browser from stage 2's `lec` (normal and uniform hypotheses; without an average, the band's published bounds), labelled "estimation". **SIES publishes no access rate by mention or average**: the page says so and never calls it a rate or a chance.
- **Speed.** The jury texts are no longer read for lists (`rapports.for_formation(textes=False)`), and each report is read once per answer: Mes vœux and the map's figures are about twice as fast (40 formations ≈ 1.2 s).

**Red team (`scripts/redteam_carterecherche.py`, CR1-CR10, `tests/test_carterecherche.py`).**
- CR1: every untyped formation gets the stage 2 zone, the same on the map, in Mes vœux and in Plan B; a row read alone = read with its filière; `SANS_TYPE` without `only` is refused.
- CR2: each mention in exactly one group, counts add up; double licence groups = an independent parse of the pair (no pair split, no two pairs merged); the owner's examples as a truth table (Maths/Info = Info/Maths, Maths/Éco = Éco/Maths = Maths/Éco-gestion, Droit/Gestion ≠ Droit/Éco-gestion); other diplomas untouched.
- CR3: French order, re-derived with Unicode decomposition.
- CR4: the API's group filter = the group's formations; page twins `carteSelection`, `carteKeep`, `carteHash` in Node (old link, hostile stored selection).
- CR5: `/api/carte/chiffres` = Mes vœux's figures for 40 formations; for bac techno, the page's `pickVoie` = Mes vœux's line for every printed key; 41 codes or a bad code refused (422); no series line or average in the endpoint or the page's call; shared cache policy.
- CR6: the page's `cartePosition` (Node) = the server's stage 2 `position` read with the average, on 480 formation × band cases, typed and untyped; without an average, the published bounds.
- CR7: wording (no chance, no "taux d'accès" for the position, the caveat in the footnote, vouvoiement), three labelled figures, the doublette figure rendered by Mes vœux's `dblFigure`.
- CR8 (`--browser` / `--real`): three columns in order on a wide screen, the map in the left column, no horizontal scroll at 390 and 320 px, multi-select and a mention group filter in the page, CPES placed in a zone, 0 JS errors.
- CR9: 15 mutants (a map marker's choice that never asks its figures (Codex: the figure stayed at « … »), pair kept in printed order, Gestion merged with Économie, order with accents, untyped formations without a zone, another figure than Mes vœux, no limit on codes, bounds swapped, one hypothesis only, mention filter ignored, stored diploma trusted, series line sent, "chance" wording, caveat dropped, another doublette rendering), all caught.

## Sprint R10: the map page as on Parcoursup (owner, 2026-11-13)

The owner compared the map page with Parcoursup's own search (filters on the left, the list in the middle, the map on the right)
and with a Parcoursup table listing, per formation, the specialties most represented among the admits.

**Data first.** No SIES file publishes a "most represented specialty" per formation, and SIES publishes no access rate per bac
route. The formations' own jury reports, which the site already reads and checks (12,592 formations of the 2025 campaign), print
for each bac route (général, techno, pro) and each line (doublette, series, specialty) the confirmed candidates, those in a
position to receive a proposal and the admits who accepted. These are published counts, the source of the Parcoursup fiche's "taux d'accès" per bac.

**What changed.**
- **Layout.** Filters on the left, the list in the middle, the map on the right (sticky, as high as the screen). A formation
  chosen on the map is pinned at the top of the list with its full card and a close button; one chosen in the list is marked.
  Up to 1,180 px: filters, then the map above the list; phone: filters folded, map, list.
- **Nothing ticked = everything.** Unticking every type of diploma shows every formation, as on Parcoursup (one cacheable answer
  per diploma); every other group has a "Tout décocher" button. The list and the map come first, the zones after
  ("Zones en cours de chargement…"); the server builds the whole layer once per warehouse (23,120 formations in 1.2 s instead of 34 passes).
- **Compact card.** Statut (Public, Privé sous contrat, Privé hors contrat (payant), Privé en apprentissage) and selectivity as
  badges (the "Sélectivité" filter); the zone; name, place, places; the official access rate; the rate of each bac route; the
  line most admits come from; the two figures for the profile; "Ajouter à mes vœux", "Comparer" (the comparator, 6 at most) and "Fiche".
- **Rate per bac route** (`carte.bac_lines`): the formation's report of the latest campaign (cross-checked), en_position /
  confirmes over every line of the route, its "Autres" bucket included; a masked table says "non publié". Without a report: the
  site's estimated access of the route (`journey.series_access_sql`, capped at 100), starred, "(estimation)" for screen readers,
  "peu de candidats" below 20. 37,776 report rates (2,816 cross-checked reports print no line: every table masked, "non publié", never an estimation) and 4,980 estimations.
- **Most represented line among the admits** (owner's rule: one line, with its bac): the route with the most admits in the SIES
  campaign (a tie = none), then that route's report line with the most admits (never the "Autres" bucket); a tie on the top line
  says "ex æquo". Bac général as "Maths & Physique-chimie", bac techno as "STMG · Mercatique", bac pro as printed. 8,710 formations.
- **Order.** Formations with published figures first, then the apprenticeship offers; then the name without its leading
  punctuation ("(CFA …)" sorted with C). Never by a figure.

**Red team (`scripts/redteam_carterecherche.py`, CR1-CR13).**
- CR11: the rate per bac and the line re-derived from the report tables, the masks and the SIES counts for all 14,252 formations of the campaign, with an independent short-name table.
- CR12: the card's pieces in Node (masked, starred and named estimation, escaped line, ex æquo, statut words, compare states, sort).
- CR13: nothing ticked = everything, the clear buttons, the list before the zones, no sort by a figure.
- CR8 (browser): filters < list < map from left to right, the map on the first screen, each card with the official rate, three bac routes, two profile figures and a compare button.
- CR9: 25 mutants, all caught.

## Sprint Q1: trust and compliance (owner's choices, 2026-11-13)

The red-team evaluation of 2026-11-13 scored the site 75/100. Its weakest points were a missing legal notice, privacy page and
accessibility statement, no contact, and the tagline "les vrais chiffres". Owner's choices:
- the publisher is shown as "M. N. HAJJI, à titre personnel", also publication director;
- the contact is an on-site form (no address published), with messages kept 12 months;
- the new tagline is "Les chiffres officiels de l'orientation post-bac, expliqués".

- **Five pages, one source** (`legal.py`): À propos, Contact, Mentions légales, Politique de confidentialité and Déclaration
  d'accessibilité.
  - Each is served at its own indexable address (`/a-propos`, `/contact`, `/mentions-legales`, `/confidentialite`,
    `/accessibilite`), rendered by the server and readable without JavaScript. They are also in the sitemap.
  - The app gets the same HTML from `/api/page/<slug>` (route `#/info/<slug>`).
  - The footer links them on every page ("Accessibilité : non conforme").
- **Legal notice.**
  - Publisher and director, and the host (Vercel Inc., 440 N Barranca Ave #4133, Covina, CA 91723).
  - The LCEN sentence for a non-professional publisher, and independence from Parcoursup and the ministry.
  - Every served source with its licence, generated from `sources.py`, plus OpenStreetMap, Leaflet and the fonts.
- **Privacy page.** It says what is sent, what is kept and for how long. The retentions are read from the code's constants:
  - the profile and the list stay in the browser;
  - the audience measurement uses no cookie and no IP (400 days, k = 3, DNT/GPC);
  - the contact form keeps messages 12 months;
  - the map tiles are fetched from the OpenStreetMap Foundation;
  - the third parties are Vercel and Upstash;
  - the page lists the visitor's rights and the CNIL.
- **Accessibility statement.** No conformity is claimed without an audit ("non conforme" in the RGAA sense). It lists the checks
  actually run, the known limits (map, charts, jury PDFs, no screen-reader test yet), a contact and the Défenseur des droits.
- **Contact form** (`contact.py`, `POST /api/contact`).
  - **Fields.** A closed list of subjects, a message of 10 to 1,000 characters, the page and formation (prefilled from a
    formation page's "Signaler une erreur" link) and an optional reply address.
  - **What is stored.** Only these fields and the day, with no IP, user agent or pseudonym. Each message has its own 12-month expiry.
  - **Anti-abuse.** A hidden field, 5 messages per visitor and day (the daily pseudonym is kept only as a two-day counter key)
    and 300 a day in all.
  - **Failure.** The form fails closed: a message that was not stored is a 503 "non envoyé", never a fake success.
  - **Reading.** The owner reads and deletes messages on `#/stats` with the stats token (`/api/contact/messages`, no-store,
    every field escaped).
- **Tagline.** One tagline in the shell, the home head and the app's titles.
- **Codex review.**
  - The privacy page now lists every personal parameter a page sends. This includes the académie (search, Plan B, « Où je
    me situe », Mes vœux), which the first version wrongly said was never sent. QC2 compares the page with the page code.
  - A blocked visitor no longer consumes the global daily quota: the visitor's cap is checked first, atomically in Redis.
  - On Vercel without Redis, the form refuses messages (503) instead of keeping them in a /tmp that is wiped.
  - The store is called off the event loop.

Red team `scripts/redteam_conformite.py` (QC1-QC11):
- QC1-QC3 check the three legal pages against values written independently in the red team (publisher, host and address,
  store, tile operator) and against the source register.
- QC4-QC7 check the form: 16 hostile payloads, the store dump, the limits, a failing store, the token, caching, robots and
  the sitemap.
- QC8 checks the single tagline, and QC9 the wiring and vouvoiement.
- QC10 runs in the browser: the five pages on a phone, wide dark and 320 px, with axe, a sent message, a 503 said, and the
  tile host as the only third party.
- QC11 is the mutation test.

## Sprint Q2: security (owner, 2026-11-13)

The second sprint of the plan to reach 90/100 (security was scored 5.5/8).

- **One definition** (`securite.py`), applied by one middleware in `api_serveur.py` to EVERY answer, errors included (an unhandled
  error is logged and answered with a plain 500 that carries the headers, never a traceback).
  - **Content-Security-Policy.** Scripts, fonts and data come from the site only. Images come from the site, `data:` URIs
    and the map's tile host (the only third party a page contacts). Inline `style` attributes are allowed (the templates
    use them); inline scripts and `eval` are not. Nothing is allowed for objects, other sites cannot frame the site
    (`frame-ancestors 'none'`), and `<base>` and forms are limited to the site. Since 2 December 2026 FastAPI's `/docs`,
    `/redoc` and `/openapi.json` are off in production (their viewer loaded a CDN and Google fonts): one policy everywhere.
  - **Other headers.**
    - `X-Content-Type-Options: nosniff`.
    - `Referrer-Policy: strict-origin-when-cross-origin`: other sites see the site's origin, never which formation was
      read; OpenStreetMap's tile policy needs that origin.
    - `Permissions-Policy`: no camera, microphone, geolocation, payment or USB.
    - `X-Frame-Options: DENY` and `Cross-Origin-Opener-Policy: same-origin`.
    - `Strict-Transport-Security` on HTTPS only.
- **HEAD.** Every GET route answers HEAD with the same status and headers and no body (FastAPI answered 405 to monitors and
  crawlers). The exception is the search, which records an audience event.
- **Contact form.** A post another site makes in the visitor's browser is refused (403: Sec-Fetch-Site cross-site, or an
  Origin that is not the site, `null` included). So is a body that is not JSON (415): a cross-site HTML form cannot send
  JSON without a CORS preflight, which the site never grants.

Red team `scripts/redteam_securite.py` (SE1-SE10):
- SE1 checks the headers on every route (49 GET routes, plus 404, 405, 422, an error, POST, DELETE and static files) against
  rules written in the red team.
- SE2 checks that the page code fits the policy (no inline handler, eval or `javascript:`, only the site's own scripts and
  JSON-LD, loaded hosts equal to the CSP's), and SE3 checks HEAD.
- SE4 sends hostile inputs on every GET parameter of the OpenAPI schema: 1,827 requests (SQL, script, traversal, control
  and unicode characters, huge and edge numbers), with no 5xx and no script echoed.
- SE5 runs 10 cross-site cases on the contact form. SE6 checks HSTS and the plain 500, SE7 that no CORS grant or cookie is
  set, and SE8 that no secret is in the tracked files.
- SE9 runs in the browser: 24 pages with a stored profile raise no CSP violation, and the form sends under the policy.
- SE10 catches 20/20 mutants.

## Sprint Q3: speed of the map (owner, 2026-11-13)

The third sprint of the plan to reach 90/100 (performance was scored 6/10). Measured first, on a phone emulated in Chromium
(Pixel 5, CPU 4x slower, slow 4G):
- the map showed its list after 17 s and its zones after 23 s;
- the browser computed for less than a second;
- the server answered 34 per-diploma layers (22 MB of JSON, each re-encoded and re-compressed at every call), then 34 zone
  answers (7.5 s of server time even warm, half of it re-reading the same calling-group labels with regexes).

Changes (no figure changes, see the red team):
- **One compact layer** (`carte.couche`, `GET /api/carte/couche`).
  - **Encoding.** The whole map in rows of values under a few key templates; repeated names are sent once.
  - **Caching.** It is built and gzip-compressed ONCE per warehouse (the build checks that every row reads back exactly), with
    an ETag (304), `Vary: Accept-Encoding` and the public cache.
  - **Two parts.** `base` holds what the list, the map and the filters read (569 KB compressed). `details` holds what only the
    cards read: rates per bac, most represented line, apprenticeship offers, Parcoursup page (385 KB). It comes after the list,
    and the cards say "chargement…" for the rates meanwhile.
  - **Early request.** The page asks for the layer at once, beside the types of diploma.
- **Zones in one query per answer.** `journey.stage2(types=…)` reads several types in one query: every row is still read from
  its own lineage, so it is the same row. When nothing is ticked, `/api/carte/zones?diplome=*` gives every diploma's zones in
  ONE answer (about 2 s of server time instead of 7.5 s over 34 answers).
- **Memoised readings.** The calling-group reading (`journey.group_applies`) and the label folding are memoised: pure functions
  of a few dozen labels.
- **Result on the same emulated phone:** list after 7.5 s instead of 17.3 s, zones after 12.8 s instead of 23.1 s, and
  1 layer request + 1 details request + 1 zones request instead of 68.

Red team `scripts/redteam_vitesse.py` (VT1-VT8):
- VT1 decodes the layer by the server's decoder AND the page's twin (Node). It gives exactly the 23,120 formations, keys,
  values and order of the per-diploma answers.
- VT2 checks that the one-query zones equal the type-by-type algorithm, re-implemented, for 4 profiles × every diploma (57,008
  zones), and that `*` equals their union.
- VT3 checks serving and the byte budget, VT4 the page wiring, and VT5 that the memoised readings equal the plain ones.
- VT6 runs the emulated phone budget in the browser (`--browser`).
- 27 December 2026: `/api/carte` takes 2 to 5 seconds on a server that has just started, and app.js asked it about 3 seconds after the
  opening; the list then waited for it, then for the map library. `entree.js` now asks it at once on the search page (a preload, reused by
  app.js: one request), and app.js asks the library beside the layer. First list on the emulated phone, cold server, two processors:
  7.8 to 8.0 s before, 7.2 to 7.3 s after. VT4 and VI2 (`redteam_vite11.py`) guard both. The budget did not move.
- VT8 is the mutation test.

## The student's académie first among equally relevant results (owner, 2026-11-16)

The owner agreed to send the profile's académie with the search words. With it, the search engine's own rule (`search.search`,
`near`) puts the formations of that académie first among results that are EQUALLY relevant to the words. It never filters a
result out and never places one above a better match: it only reorders ties.
- **The page.** It sends the académie stored in "Mon profil" (`carteNear`), and only when the map layer knows it. It never
  sends the place typed in the bar, a filter or the académie kept apart for « Je me réoriente ». The request is
  `/api/search/codes?q=…&near=…`.
- **The server.** `api.keyword_codes(con, q, near)` passes it to the engine. The audience event still records the cleaned words
  only, never the académie. The answer stays `no-store`.
- **The privacy page** says that the search sends the words and, if indicated, the académie, and what the académie does.
- **Red team** `redteam_recherche.py`:
  - RS1: with `near`, the codes are the engine's own answer with `near` (3 académies × 8 queries), the same set as without it;
    the route passes it, and the event never contains it;
  - RS3: the one query of the page (`kwQuery`) and the source of `near`;
  - RS8: 4 new mutants (the académie ignored, used as a filter, the typed place sent instead, a stored académie not checked).

## Sprint Vitesse sur téléphone: the search page on a slow phone (owner, 2026-11-16)

The one search page (sprint H) was measured on a phone emulated in Chromium: Pixel 5, CPU 4x slower, slow 4G (1.6 Mbit/s,
150 ms). The measures below are for a student with a profile.

| Step | Before | After |
|---|---|---|
| Heading shown | 4.0 s | 2.5 s |
| List shown | 8.8 s | 6.9 s |
| Zones shown | 16.2 s | 7.5 s |
| Keyword search ("droit") | 5.3 s | 0.8 s |
| Place ("Lyon") | 5.4 s | 0.3 s |
| A ticked filter | 2.3 s | 0.2 s |
| Total time the page was frozen (long tasks) | 18.2 s | 3.2 s |
| Longest freeze | 5.3 s | 1.2 s |

What made it slow, and what changed. No figure changes: the red team checks every one.
- **The counts beside the filters.** Each option's count re-filtered every formation, once per option (about 40 times). Each
  pass also re-folded the accents of the apprenticeship offers' names. Now `carteFacets` counts everything in ONE pass:
  - a formation every ticked group keeps counts in every group;
  - one that a single group leaves out counts in that group only;
  - the folded names are kept per formation (`carteText`).
- **The sort by name.** It now uses one French collator, and each name's rank is computed once per layer
  (`carteNameRank`): the same order as before.
- **The bytes.** The map layer and the lists' badges (`/api/reconnaissance`) are the same for everyone. Brotli at its highest
  quality makes them about a third smaller than gzip:
  - layer: 630 KB → 430 KB;
  - details: 387 KB → 263 KB;
  - badges: 158 KB → 77 KB.

  Brotli at that quality takes seconds, so it is done ONCE at build (`precomp.py`). The compressed bodies are stored beside
  the warehouse (`rapport_textes.duckdb`), each under the SHA-256 of the exact JSON it encodes. The server builds its JSON as
  before and looks its digest up:
  - found: the brotli body goes to a browser that accepts it, with its own ETag;
  - not found (another warehouse, a code change since the build): gzip, as before.

  The build checks every body by decompressing it. `/api/reconnaissance` is now written with sorted keys: its rows come
  from SQL without an order, so its bytes, its digest and its ETag changed from one process to the next.
- **The order of the requests.**
  - The zones are asked at once, beside the layer: the server reads them (2 s for a new profile) while the layer downloads.
  - With a profile, the cards' details wait for the zones: on a slow line they share the bandwidth.
  - The badges no longer delay the page's heading.
  - 2026-12-08: nor the list. They shared the phone's slow line with the layer and the list went past 9 s (9.3-10.1 s
    measured). They are now asked once the layer is in; the cards are redrawn when they come (list 7.7-8.4 s). The
    « Robustesse 2035 » filter, hidden while they are missing, then appears: at once on a wide screen, with the zones'
    redraw when it is still due, and on opening « Filtrer » on a phone. A kept robustesse filter is applied again.
- **Mes vœux.** The page and the guide read the profile bar's own request: one `/api/voeux` request instead of two. A failed
  request is asked again.

Red team `scripts/redteam_vitesse.py`, new checks:
- **VT9** runs the page's code in Node, on the real layer and on crafted rows:
  - the one-pass counts equal the option-by-option filtering (7 filter states, every group, keyword codes and words, place,
    radius);
  - the rank sort equals the French collator, names it calls equal included;
  - the folded-name cache follows a changed name;
  - the request order.
- **VT10** checks the serving:
  - the brotli bodies decode to exactly the JSON served;
  - brotli goes only to a browser that accepts it (`br;q=0` refused), with its own ETag;
  - gzip and plain JSON otherwise, and a 304 for every ETag;
  - `/api/reconnaissance` gives the same bytes under two hash seeds.
- **VT11** checks that Mes vœux and the guide never send the profile bar's query twice.
- **VT6** (browser) adds budgets: keyword < 2.5 s, filter < 1 s, zones < 11 s, and one `/api/voeux` request on Mes vœux.
- **VT8** adds 13 mutants.

« Où je me situe » and the jobs pages were measured the same way (owner, 2026-11-16). They were already fast, so nothing was
changed in them:

| Page | Step | Measured |
|---|---|---|
| Où je me situe | filières shown | 2.4-2.7 s |
| Où je me situe | a filière opened | 0.9 s |
| Métiers | results after typing | 0.1-0.2 s |
| Métiers | a job opened from the list | 0.5 s |
| A job page opened from a link | diplomas shown | 2.2-3.1 s |

Long tasks stay at 0.2 s or less, and the answers are small (51 KB for the whole job catalogue). The rest of the time is the
page code, the same on every page. VT6 now also holds these pages to a budget: 5 s, 1 s and 5 s.

### The map's zones on a phone, again (owner, 2026-12-18)

On the CI's phone (Pixel 5, CPU x4 slower, slow 4G) the map's zones came at 11.1-11.3 s, over VT6's 11 s, on the branch and
on `main` alike. A local waterfall showed where the time went:

| Step | Before |
|---|---|
| Page shell and its code | 2.6 s |
| Waiting for `/api/carte` before asking the zones | 0.8 s |
| **The server's zones answer** (first request of a fresh server) | **3.7 s** |
| Download (84 KB) and drawing | 0.9 s |

Three changes, not one figure changed:

- **The zones of every diploma without the map's layer.** `/api/carte/zones?diplome=*` read its formations from the layer's
  Python catalogue, which no other map answer builds any more (they are stored at build): the first zones request built it,
  about 2 s. `carte._zone_types` reads the same formations and types in one query (the layer's own join).
- **Stage 2 without the towns** (`journey.stage2(..., villes=False)`): the zones print no town, so the map no longer builds
  them; the bounds' sums read 52,000 times per answer are written out (`_bounds_margins`, `_bounds_upto`, same integers).
- **The zones asked first.** When nothing will be ticked, the page asks the zones of every diploma before `/api/carte`
  (same cached request), so the server reads them while the layer downloads.

| Measure (this machine) | Before | After |
|---|---|---|
| Zones of every diploma, fresh server | 3.6 s | 2.0 s |
| Zones for a new profile, warm server | 1.7 s | 1.35 s |
| VT6 phone: zones shown | 7.6-8.2 s | 7.2 s |

The answers are equal byte for byte on 18 profile and diploma combinations (bac général with and without an average, bac
techno, bac pro). Red team `redteam_vitesse.py` VT13: `_zone_types` = the layer's stats rows, the layer never built for the
zones of every diploma, `zones(*)` = the layer's path for every profile, `villes=False` changes no other field, the written-out
bounds = the former sums on real and crafted margins, the page asks early; 6 mutants.

**The filter's answer (VT6 « filter », budget 1 s).** On the CI's phone it measured 1048 and 1166 ms (main's nightly: 908). A CPU
profile of the step put about 210 ms (CPU x4) in matching the keyword against the apprenticeship offers' names: each count runs
the match again for every offer (about 46,000 calls for one ticked box). `carteOfferMatch` now keeps each answer per keyword
(`kw.om`, keyed by the folded name), and `carteText` compares its three fields instead of joining them again. Same answers
(VT9: two keywords, one name under two codes, a renamed offer; 3 mutants). Measured here: 840-1340 ms before, 490-575 ms after.

## Sprint Q4: plain language and human help (owner, 2026-11-13)

The fourth sprint of the plan to reach 90/100. The orientation expert (Psy-EN) scored 11/15. Their reasons:
- jargon: « doublette », « en position de recevoir », « votre ligne »;
- six different ways of saying "estimation";
- zones never explained in words;
- no "what now?" and no way to reach a person.

Changes:
- **Plain words.**
  - « doublette » becomes « paire de spécialités » or « vos deux spécialités ». The official word is taught once: in « Mon profil »
    ("on dit aussi « doublette »") and in the glossary title.
  - « en position de recevoir une proposition » becomes « classés assez haut pour recevoir une proposition », with a glossary entry.
  - « votre ligne » becomes « votre bac » (« le chiffre de votre bac »).
  - The method texts, the glossary, the indicator labels and the privacy page are covered too.
- **One estimation label.** `estimTag(detail)` draws the same "estimation" label with the same short explanation
  (`ESTIM_DEF`: a figure computed by SupCompass from published official figures, not an official figure, not a chance). The
  detail says which calculation. Every renderer of a computed figure uses it. Inside a summary tile (a button) it keeps the
  label without its own button.
- **Zones explained.**
  - `zoneHelp(z)` writes each zone's meaning from the zone rules themselves (`ZONE_RULES` = `journey.ZONE_RULES`). For example:
    access rate of at least 70 % and at least 50 admits in 100 with a level at most yours.
  - Every zone pill and badge carries it as a title.
  - A folded legend « Que veulent dire les zones ? » sits on L'essentiel, Mes vœux and Où je me situe. It ends with « jamais une
    chance d'admission ».
- **« Et maintenant ? ».** A block of 2-3 next actions sits on the formation page (with the Parcoursup fiche), Où je me situe,
  Mes vœux, Je me réoriente, the job page (with the Onisep sheet) and the seconde/première page. The block holds links only:
  no figure, no ranking. It always ends with a person to talk to.
- **Se faire aider** (`aide.py`, `/aide` and `#/info/aide`, in the footer and both menus). It lists six official, free services,
  each with who it is for and how to reach it:
  - the lycée (two professeurs principaux in terminale, the Psy-EN);
  - the CIO (the Education ministry's directory);
  - Mon orientation en ligne (Onisep, 01 77 77 12 25);
  - Parcoursup's numéro vert (0 800 400 070) and the « Contact » messaging;
  - the référent handicap (Mon parcours handicap);
  - Fil Santé Jeunes (0 800 235 236).

  The numbers were checked on the services' sites on 13 November 2026. Opening hours are not printed because they change: the
  page sends to each service's site.

  Owner, 13 December 2026: a block « Des associations qui peuvent aussi vous aider » comes after the public services, with Inspire
  (volunteer students who answer questions, a programme of the association Article 1). It says « pas des services publics », only
  what the association's own site says, never a label, a figure or a phone number (`aide.ASSOCIATIONS`, red team LA5).

Red team `scripts/redteam_langage.py` (LA1-LA8):
- LA1 reads 3,594 student-facing texts and finds no banned word. The texts come from the page script's visible strings (a small
  tokenizer, `scripts/jstext.py`, equal to acorn's reading), index.html, the method texts, the glossary, every legal.py page and
  the modules' messages.
- LA2 checks the one estimation label and its explanation. It also checks that no raw badge is left and that each renderer has
  its number of labelled figures.
- LA3 checks the zone texts against `journey.ZONE_RULES`, in Node, and checks the legend and titles.
- LA4 checks the next-step blocks and their links.
- LA5 checks the help page: official hosts, the red team's own copy of the phone numbers, tel: links, no opening hours, and the
  page's wiring.
- LA6 checks readability: no sentence over 30 words in the short texts, and Kandel-Moles (the French Flesch score) ≥ 70. The
  glossary scores 75, the help page 81. Method sentences stay under 70 words.
- LA7 is a browser check (`--browser`).
- LA8 checks the tokenizer against acorn and runs the mutation test: 26/26 mutants are caught.

## Sprint Q5: the home and the formation page on a phone, read by a screen reader (owner, 2026-11-13)

The fifth sprint of the plan to reach 90/100. The designer scored 11/15 and accessibility 8.5/10, for three reasons:
- the home stacked a search, a profile banner, a title and a profile card, with a discreet "Créer mon profil";
- the formation page was long and its tabs were two screens down;
- no screen-reader check had been run.

Changes:
- **One main action on the home.** `homeCta()` sits in the hero, right under the title and its sentence.
  - Without a profile, it is "Créer mon profil", with "1 minute, sans compte" and a link "Ou cherchez directement une
    formation".
  - With a profile, it is "Voir où je me situe".
  - It is the only filled button of the page. The guide card, the doors, the profile line (now a sentence with a link) and the
    Liste / Carte / Métiers switch (now an outlined pill) are secondary.
  - On the home without a profile, the profile bar is hidden: the hero already carries the call. Every other page keeps it.
- **The formation page on a phone.**
  - "Ajouter à mes vœux" is the main (filled) button and "Comparer" is a secondary one.
  - The tab bar is sticky at the top of the screen. A tab chosen down a long section opens its section from the start, just
    under the bar.
  - The long official label is smaller on a phone, and the definitions of the "Qui sont les admis" bar are folded.
  - On the latest campaign's longest titles, the tabs now start at 1,346 to 1,414 px instead of 1,481, within two phone
    screens.

Red team `scripts/redteam_mobile.py` (MB1-MB8):
- MB1-MB4 read the code: the one main action, no repeated call, the formation header, and the sticky tabs.
- MB5 runs on an emulated Pixel 5 (`--browser` / `--real`, and in CI on the committed warehouse). It checks:
  - the home's main action is on the first screen;
  - the tabs start within two screens on the three longest titles;
  - exactly one accent-filled control is in `<main>`;
  - the bar sticks at 0 and an opened section starts under it;
  - there is no horizontal scroll and no JS error.
- MB6 reads Chromium's accessibility tree, as a screen reader would. It checks:
  - the skip link is the first Tab stop;
  - there is one banner, one main and one contentinfo, and every navigation is named;
  - there is one h1, first in `<main>`, and the main action is the first control after it;
  - every link, button, summary and tab has a name;
  - the tabs form a valid tablist;
  - the focus is on the h1 after a navigation;
  - no "undefined", "null" or "NaN" is read.
- MB8 is the mutation test: 13 source mutants and 9 page mutants (the DOM altered before MB5/MB6 read it), each caught by the
  very problem it targets, new against the unmutated page.
- Review fixes: a navigation landmark is named by `aria-label` / `aria-labelledby` only, never by the text of its links (Codex).
  The overflow checks compare with `clientWidth`, because an emulated phone widens `innerWidth` to fit a too wide block (LA7 too).
- Audit fix: on a phone, the map's markers (Leaflet panes, z-index 400-1000) covered the bottom tab bar, which could not be
  tapped there. The map now forms its own stacking context, and MB5 taps five points of the bar on the map page.

**Manual check with a real screen reader** (10 minutes; the automated MB6 reads the same tree but is not a screen reader):
1. On a phone, iPhone with **VoiceOver** (Réglages > Accessibilité > VoiceOver) or Android with **TalkBack**; on a computer,
   **NVDA** (free, nvaccess.org) with Firefox or Chrome.
2. Home page: swipe right (or Tab). Expect "Aller au contenu", the menus, then the title "Trouvez votre voie après le bac",
   its sentence, and the "Créer mon profil" link.
3. Open a formation from the search: the title is read first. Then "L'essentiel", the tiles and "Que veulent dire les
   zones ?". The tabs are read as "onglet, 1 sur 5, sélectionné".
4. Choose a tab: its content is read. Scroll down: the tab bar stays at the top of the screen.
5. Note anything read twice, unnamed ("bouton" alone) or in the wrong order, and send it through the contact form.

## The evaluation grids of the Parcoursup fiches (owner, 2026-11-13)

The owner asked for the evaluation grid of each formation, as its Parcoursup fiche publishes it: the weight of each field in %
(the global view), each criterion with its importance (the detailed view), and the national expectations. His example is the
CPGE ECG of Lycée Kléber in Strasbourg (code 31389).

**What the fiche publishes.** This was checked on 9 live fiches of every kind (CPGE, BUT, BTS, licence, PASS, IFSI, EFTS,
school), saved by the "liveprobe" mode in `data/rapports/live/fiches_live/`. Every fiche has the same structure:
- **Global view.** A table of 4 or 5 fields with their weight. The fields are Résultats scolaires, Méthodes de travail,
  Savoir-être, Motivation, and Engagement et activités. The weights add up to 100 %, with a last row "Au total".
  For example, Kléber ECG reads 50 / 30 / 10 / 5 / 5.
- **Detailed view.** One table per field, in the same order. Its caption repeats the weight ("comptent pour 50%"). Each row
  gives a criterion, the elements read and the importance: Complémentaire (1 on 4), Important (2), Très important (3) or
  Essentiel (4).
- **Texts.** "Les attendus nationaux" is on every fiche. "Les attendus complémentaires" appears on some licences and PASS.
  A "Conseils aux candidats" box follows.
- **Campaign.** The fiche says which campaign it serves ("analysent les candidatures en avril-mai 2026").

The fiches also name people, for example the disability referent's e-mail address. Those are never stored.

**What the first harvest taught (2026-11-14, 13,000 fiches read).** 9,128 grids read, 292 rejected, 3,580 without a grid,
1,607 not reached. Twelve masked samples of the unusable fiches (mode `grilles_echantillon`) showed three cases, now read:
- the Geipi Polytech competition (the 292 rejections) has ONE field, "Résultats scolaires 100 %", and prints no "Au total"
  row. A one-field grid is accepted without it; several fields still need it, and it must say 100;
- apprenticeship formations print, instead of a grid, "Cette formation n'examine pas les candidatures : tous les candidats
  … sont invités à rechercher un contrat d'apprentissage …". The notice is kept verbatim (`info`) and shown on the card;
- some answers are an error page ("Oups…", "Mise à jour de données"): not a fiche, so a failed read retried later, never
  "no grid", and a grid already stored is kept.

The reader carries a version (`fiche_parse.VERSION`): the fiches an older reader could not use are read again first. The
design and diagnosis pages the repository keeps are stored masked (e-mail addresses and phone numbers).

**How it is read.**
- `scripts/fiche_parse.py` (stdlib only) reads one fiche. It rejects the whole fiche, with a reason, if any of these fail:
  - the weights must add up to 100;
  - the "Au total" row must say 100;
  - there must be one detailed table per field;
  - each caption must give its field's weight;
  - each importance label must match its "n sur 4".
- Texts are kept verbatim. E-mail addresses and phone numbers are masked.
- `scripts/fiches_grilles.py` reads every fiche of the latest SIES campaign and cartographie session into `data/fiches/`:
  - `etat.csv`: the status, the reading date and the campaign of each fiche;
  - `champs.csv` and `criteres.csv`: the grids;
  - `attendus.csv`: the expectations;
  - `textes.csv.gz`: each text stored once by digest, in appended gzip members. A national text is shared by every formation
    of its mention.
- The harvest can resume where it stopped. A fiche is read again after 20 days: the grids change with each campaign, and the
  2027 fiches open in December. A closed site (three fiches answering 404 or "indisponible") writes nothing.
- **Workflow.** `suptracker-rapports` runs mode "grilles" by hand. The daily schedule runs "quotidien": the live reports
  (150 min at most), then the grids (140 min: a slow fiche with its retries can overrun a budget by ~30 min, and the job stops at 355).
  - The warehouse fingerprint takes the grids' content files, so a changed grid publishes a new warehouse.
  - Of `etat.csv`, which is rewritten with every reading date, it takes only each fiche's code and status: the build keeps a
    fiche by its status, so a fiche that fails or comes back with the same content still publishes a new warehouse (Codex).
  - `data/fiches/` is kept out of the Vercel bundle.

**In the warehouse.** `suptracker/grilles.py` checks everything again at build:
- the weights add up to 100;
- the field ranks have no gap;
- every criterion belongs to a field;
- every importance is between 1 and 4;
- every text id resolves.

A formation that fails is left out whole, never half shown. It builds three tables:
- `core.fiche_grille`: one row per formation (campaign, reading date, link, grid or not);
- `core.fiche_champ`: the field weights, for later SQL;
- `core.fiche_audit`.

The grids themselves (JSON with text ids, `grille_data`) and the texts (`grille_texte`) go to `rapport_textes.duckdb` beside the
warehouse: at half the harvest the JSON already took 5 MB of the warehouse (85.5 -> 90.7 MB, budget 95 MB). `/api/formation` returns
`grille` (`grilles.for_formation`).

**On the formation page.** The tab "Ce que regarde le jury" opens with the card "Comment votre dossier sera examiné · fiche
Parcoursup 2026". The formation's own jury report (the past session) follows, or else the similar formations'.
- **Global view.** One bar per field, with its weight. The bars are neutral ink: the label and the % carry the meaning.
- **Detailed view.** One folded section per field, with a table of criterion, what is read and importance. Importance shows the
  official label and four dots.
- **Texts.** The national expectations, the formation's own and its advice are folded, verbatim and escaped.
- **Credit and caveat.** "Lu le … sur la fiche Parcoursup" with its link. The card says the grid can change from one campaign
  to the next, that the fiche fait foi, and that it describes how files are examined, not chances of admission.
- **Summary link.** With no own report, the summary's jury link names the grid.

Red team `scripts/redteam_grilles.py` (GR1-GR9):
- GR1 re-reads the 9 saved pages with BeautifulSoup and its own rules (independent reading).
- GR2 holds the owner's example as ground truth (50/30/10/5/5, 8+2+2+1+1 criteria) and the invariants of every fiche.
- GR3 checks privacy: 71 addresses in the raw pages, none in what is read.
- GR4 feeds hostile pages: weights summing to 99 with an agreeing caption, a total of 90, a caption that differs, a label
  against its score, the last table missing, a row without importance, several fields without "Au total", markup in a
  criterion, junk. It also reads the three kept cases: the one-field grid, the apprenticeship notice, the error page.
- GR5 runs the harvest against a fake Parcoursup. It checks closed, open, rerun, refresh after 25 days (a fiche rejected on
  refresh loses its old grid), texts stored once, and retry then failed.
- GR6 runs the round trip from harvest to build to API, plus 5 tampered stores dropped whole.
- GR7 renders the card in node: escaping, weights, labels and dots, campaign, "fait foi", no chance, vouvoiement.
- GR8 checks the plumbing.
- GR9 is the mutation test: 39 mutants, each caught.

## From each job to its first formations on Parcoursup (owner, 2026-11-14)

The owner asked for every job to be linked to the routes students can start after the bac. His example was pédiatre: PASS or LAS,
then medical studies, then the doctorate and the specialty. He asked for a Pareto approach covering at least 80 %, and 100 % when
possible. A job that needs no higher studies should say so and link its diploma outside Parcoursup.

**What the data says** (Onisep Idéo-Fiches, 2026-09-15). Before this change, only 331 of the 1,124 jobs reached a Parcoursup
formation, and none of the long-study jobs did. Onisep gives three things:
- **Required diplomas.** Each job sheet names its required diploma(s) (`formations_min_requise`, 987 jobs).
- **Continuations.** Each diploma sheet lists its continuations (`poursuites_etudes`: licence → master…). Followed backwards,
  they lead to a Parcoursup diploma for 341 more jobs.
- **Access in words.** Each diploma says in words how one gets in (`descriptif_acces`). The doctor of medicine says "PASS ou LAS",
  and every health-rule diploma's text names PASS or LAS.

**The routes** (`suptracker/parcours.py`), read backwards from the required diploma with fixed rules:
1. **Direct.** The diploma itself is a Parcoursup formation (onisep.match: BTS, BUT, licence, LAS, IFSI, EFTS).
2. **Graph.** Onisep's continuations are followed backwards, at most 4 steps, up to a Parcoursup diploma. The chain is shown.
3. **Family rules.** One rule per family, each written from Onisep's access texts:
   - médecine, pharmacie, odontologie, maïeutique → PASS and LAS;
   - kinésithérapie → PASS, LAS, STAPS;
   - each paramedical state diploma → its OWN institutes on Parcoursup, one rule per profession (Codex: a shared rule sent
     the orthophonie certificate to ergotherapy, podiatry and radiography schools too);
   - vétérinaire → the national vet schools and BCPST/TB;
   - engineers → post-bac engineering schools and scientific CPGE;
   - business schools → schools and ECG/ECT;
   - architecture (never a computing job: "architecte réseaux", "ingénieur système", Codex), IEP, DN MADE, art schools, the DCG;
   - law professions → a law licence;
   - a master whose mention contains a licence's name → that licence.
4. **No diploma at all.** The job's own name goes through the same rules (expert-comptable → DCG). Otherwise the routes of
   Onisep's "métiers associés" are used, flagged on the page (psychiatre → médecin spécialiste → PASS/LAS).

**Entries and the 80 % rule.** An entry is a GROUP of Parcoursup formations of the latest campaign (a diploma's formations, or a
programme), with its count and places (`capa_fin`). A programme reached by two rules is counted once.
- **Coverage.** Among the 737 jobs that need higher studies, 642 have a route: 87.1 %, measured at build (`core.parcours_mesure`)
  and printed. The 95 others go through a doctorate, a civil-service or military competition, or a school after a first degree.
  Their page says so and quotes Onisep's access text.
- **Ranking.** On each job, entries are ranked by places. The first ones that gather 80 % of them are open ("voies principales");
  the others are folded. Places are a proxy: no open data counts who reached a job by which route, and the page says so.
- **Jobs at the bac or below** (387): "Ce métier ne demande pas d'études après le bac". The page shows the diplomas with their
  Onisep sheet (lycée professionnel, apprenticeship, CFA), plus any routes "pour aller plus loin".

**On the job page.** The tab "Diplômes et formations" opens with "Le chemin vers ce métier", which shows:
- each route as entry → steps → diploma, with its count and places, and the entry's OWN formations folded under "Voir les n
  formations" (the same SQL group its count sums, at most 400, the student's académie first, each with its own Parcoursup title).
  It used to link a search on the entry's label, which found only part of them (Codex);
- the rules' sentences;
- Onisep's access text, folded and credited (ODbL).

The warehouse grows by about 2 MB (`core.parcours_*`).

Red team `scripts/redteam_parcours.py` (PA1-PA8). It builds on a copy of the warehouse with the module under test.
- PA1 checks coverage ≥ 80 %, the recount, and statuses by level.
- PA2 checks every direct or graph chain against an independent reading of the XML.
- PA3 checks every rule route against an independent keyword table, and that the health texts name PASS/LAS.
- PA4 re-sums every entry by SQL and checks the 80 % prefix.
- PA4 also checks that each entry's listed formations are exactly its group (capped at 400).
- PA5 holds the ground truth: pédiatre, psychiatre, expert-comptable, vétérinaire, an engineer, orthophoniste, architecte vs
  architecte réseaux, a CAP job.
- PA6 renders the card in node.
- PA7 checks the plumbing.
- PA8 is the mutation test.


## The job pages say the same thing everywhere (PR M1, owner 2026-12-01)

The owner asked for a detailed review of « Du métier aux formations » before improving its display. The review, on the real
warehouse (phone, wide screen, light, dark), found four errors fixed here; the display itself changes in PR M2 (the search) and
PR M3 (the job page).

- **Dead links.** Two links pointed to `#/metier/<id>`, a route the router does not have: they opened the home. They were the
  formation page's « Principaux métiers visés » and the job page's « métiers proches ». Both now open `#/metiers/<id>`.
  Red team MP1 reads every literal internal link of app.js, stats.js and the server pages and fails on a route the router lacks.
- **One count where the studies start.** The list and L'essentiel counted only the formations that prepare the job's diploma
  directly, so « avocat » read « aucune formation Parcoursup » above a route through 264 law licences. They now print the
  formations where the studies can START: the DISTINCT formations of the job's routes (`parcours.start_counts`, built once per
  warehouse; `n_depart` in `/api/metiers` and `/api/metier/<id>`). 456 jobs that had no direct formation now show where to start.
  A job with no route says why (« pas d'études nécessaires après le bac », « pas de voie Parcoursup trouvée »).
- **One route per set of formations.** Onisep publishes a BUT by parcours and a BTS by option, and SIES publishes neither: the
  three parcours of the BUT informatique were three identical routes (49 formations, 4,396 places each), and they counted three
  times in the 80 % rule. Routes with the same formations and the same steps are now ONE route, labelled with the diploma and its
  parcours (or options); the open routes are the 80 % prefix of the merged routes (`parcours.merge_routes`, at serve time:
  the stored routes, and red team PA4, are unchanged). 244 jobs had such duplicates (713 routes).
- **A school is an example.** A family rule (engineering, business schools, IEP) reached its entry through ONE school's diploma
  that Onisep cites: « développeur informatique » read « diplôme d'ingénieur de l'Institut d'ingénierie informatique de
  Limoges ». The step now reads « diplôme d'ingénieur », with that school « par exemple » (`parcours.generic_step`, one fixed
  rule per family on the folded label; « ingénieur du son » keeps its name).
- **The job's name.** The title is the sheet's own masculine and feminine forms (`core.onisep_metier_genre`, read from the
  Idéo XML): « Infirmier / Infirmière », the words both forms end with written once (« Développeur / Développeuse
  informatique »), one form when they are the same word. One sheet prints its feminine form as both (« ingénieur / ingénieure
  d'exploitation… »): that form as printed. The minimum level is no longer repeated under the title (L'essentiel has it).

Red team `scripts/redteam_metier_page.py` (MP1-MP7): links; the titles re-read from the XML; the start counts re-derived by its own
SQL for every job; merged routes (no duplicate left, every entry kept, labels rebuilt, the 80 % prefix of the served routes,
crafted cases); the generic step (crafted and real); the page run with Node (escaping, wording per status); 11 mutants.

## Finding a job without knowing its name (PR M2, owner 2026-12-01)

The job search (`#/metiers`) was a text box and a dense list: nothing to explore without typing, the same sentence fifteen
times, raw names (« développeur/euse »). It is now a page of cards, still read entirely in the browser.

- **Explore by interest.** Without typing, the page offers Onisep's own 32 « centres d'intérêt » as published on each job
  sheet (« J'ai le sens du contact », « Je veux être utile aux autres »…), each with the number of jobs it covers: the 8 that
  cover the most jobs first, the others folded. A click lists the jobs carrying it, by title in French order.
- **A level band.** « Niveau d'études minimum »: Tous, Bac ou moins, Bac + 1 ou 2, Bac + 3 ou 4, Bac + 5 et plus, from the
  sheet's own minimum level. The interest and the level always narrow (AND); with a query they never re-rank its results.
- **Cards.** Each result shows the job's title (PR M1), the FIRST WHOLE SENTENCE of the sheet's presentation (« accroche »,
  clamped to two lines by the page, never cut by the server), the level as a badge, and where its studies start (PR M1).
  Twenty cards, then « Voir plus de métiers ». While typing, the interests step aside so the results come right under the field.
- **Privacy.** `/api/metiers` still takes no parameter: what the student types or picks stays in the browser (sessionStorage,
  every read guarded, a stored value never trusted). No audience event.
- **Data.** The presentation, the interests and Onisep's « métiers associés » are read from the Idéo XML
  (`onisep.read_metier_fiches`: `core.onisep_metier_fiche`, `core.onisep_metier_interet`, `core.onisep_metier_associe`) as
  published, ODbL credited on the page. The catalogue grows from about 49 to 137 KiB compressed, loaded once per visit.

Red team `scripts/redteam_metier_recherche.py` (MR1-MR5): the XML re-read independently; the catalogue's interests, counts,
indexes, first sentences and levels; the page's own filter run with Node against an oracle for every interest and level band;
the page (escaping, validated stored choices, the parameter-less request, wording); 8 mutants.

## One list of formations per route, nearest first (PR M3, owner 2026-12-01)

The job page listed the same formations twice: once under each route of « Le chemin vers ce métier », and again in one table
per diploma, cut at 40 rows and ordered by académie alphabetically (Aix-Marseille first for a student from Lille). « Infirmier »
was 14.8 phone screens long.

- **The job first.** Under the title: the sheet's own presentation (Onisep, ODbL) and its « centres d'intérêt » (PR M2).
- **Routes as steps.** The tab « Comment y arriver » draws each route as steps on a line: « Après le bac » + the Parcoursup entry
  (its parcours or options, count, places), then « Puis » + each later step (a school's diploma « par exemple », PR M1).
- **One list per route.** Each route's own formations (the group its count sums) are the ONE list: each row with its official
  access rate and places as published and the « Ajouter à mes vœux » button (what the diploma tables offered). Every formation
  of the old tables is in a route's list (measured on all jobs: none missing, red team MQ1). The lists are now whole
  (`parcours.FORMATIONS_MAX` 600; the largest entry has 527 formations) so the nearest are never cut.
- **Nearest first.** With the town of « Mon profil », the rows are ordered by distance (computed in the browser, the town never
  sent), each with its distance; else the profile's académie first; never by a figure. Without a town the tab says where to
  set it. The formation the student came from is always first, its route open and never folded under « Autres voies ».
  Ten rows show, the others behind « Voir les N autres formations ».
- **The diplomas** Onisep ties to the job are one folded list (level, Onisep sheet, access flag, number of formations).
- **Métiers proches.** Onisep's « métiers associés » that are jobs of the catalogue, by title, after the tabs.
- « Infirmier » is now 4.2 phone screens (5.2 with its list open), « développeur informatique » 6.4 (was 8.5).

Red team `scripts/redteam_metier_chemin.py` (MQ1-MQ6): nothing lost from the old tables, whole lists; every row re-read by its
own SQL; the page's order run with Node against its own distance; the page (escaping, came-from route open and unfolded, ten
rows then a counted button, prompts and caveats); associated jobs against the XML; 7 mutants. Red teams PA6 and M6/M8 follow the
new drawing.
## Étudier là-bas: is the diploma recognised, and what does a year there cost? (owner, 2026-11-15)

The owner asked for two things in one sprint:
- the monthly cost on site (housing, food, transport and the other running costs) and the annual cost of the formation;
- one recognition badge: diplôme national, diplôme visé, grade de licence or de master, titre RNCP, or none.

His choices: a monthly total given as a range, line by line, with each line's source; the rent of a 20 m² studio.

**The badge** (`reconnaissance.py`) is the State label each live Parcoursup fiche prints in its identity card, next to an image
`labellisation/DL_xx.svg` ("Diplôme national de licence contrôlé par l'Etat", "BTS contrôlé par l'Etat", "Diplôme d'Etat
contrôlé", "Classe préparatoire contrôlée par l'Etat", "Diplôme d'ingénieur contrôlé par l'Etat"…).
- The fiche reader (`scripts/fiche_parse.py`, version 3) reads the label with the establishment and grants badges. The harvest
  stores them in `data/fiches/identite.csv`, and every fiche an older reader read is read again first.
- Fixed rules on the label's words (`RULES`, first match) give one category; the label is shown verbatim beside it, and the
  fiche fait foi. A diploma of engineer controlled by the State confers the grade de master; a preparatory class is a
  controlled formation, not a diploma.
- A label no rule knows keeps its text under "autre" and is listed in `meta.reconnaissance_audit`.
- Harvest of 2026-11-15 (two runs, 24,130 fiches; 13,425 of the 14,252 formations of the 2025 campaign): BTS, licence,
  BUT, DCG, DEUST, DNMADE, DTS and the agriculture "certificat de spécialisation" (national) 15,819, diplôme d'État 1,152,
  prépa 1,011, ingénieur 525, grade de licence 309, visé 144, grade de master 92, no label 5,041; still "autre" and shown
  verbatim: "Formation DU PAREO" (19), "Diplôme de spécialisation professionnelle" (17), "Formation PPPE" (1). Fee amounts
  read on 21,591 of the 24,130 "Par année" lines; the others are ranges or texts, shown alone. 2,379 fiches did not
  answer (an error page or no fiche): read again by the next runs.
- No label means "Aucun label de l'État sur la fiche", never "non reconnu". The only exception is a Parcoursup title that
  names a professional title (RNCP).
- The badge appears on the formation page header, in a "Ce diplôme est-il reconnu par l'État ?" card (tab "Réussir et
  poursuivre"), on search results, map cards, Mes vœux and the comparator.
- The lists read one no-parameter answer, `/api/reconnaissance` (codes grouped by category, shared-cached).

**The cost** (`vie.py`, tab "Combien ça coûte" of the formation page; comparator rows):
- **Rent, local.** "Carte des loyers" 2025 (Ministère de la Transition écologique): asking rents of 1-2 room flats per m²,
  charges included, per commune, with the published prediction interval.
  - Rent = 20 m² × the interval's bounds, rounded to 10 €, the average said beside it.
  - Linked by the formation's town AND department; no match means no rent and no total.
  - A commune predicted from its zone (few listings of its own) is flagged.
- **Crous, local.** The Crous residences within 10 km (Crous register, SIES portal), nearest first.
  - A rent is shown only when the residence's text prints euros in a sentence about a rent or a room, never a deposit, an advance or fees, quoted with the Crous' date; a range sharing one euro sign
    ("351,57 à 404,24 €") keeps both ends.
  - Closed residences are left out, and only https links are kept.
  - The Crous restaurants within 2 km are counted, with the national meal price (1 € since 4 May 2026).
- **Everything else, national.** The OVE survey "Conditions de vie des étudiants 2023" (brochure "Repères", p. 27), monthly
  means among the students concerned. The brochure is kept in `data/sources/` (fetched through the Internet Archive:
  the OVE site refuses automated downloads), and its amounts are transcribed into `ove_cdv2023_depenses.csv`.
  - Running items, in both bounds: daily life 95 €, transport 76 €, university restaurant 50 €, phone and internet 40 €.
  - Items "selon votre situation", in the upper bound only: other housing costs 115 €, health insurance 47 €, study costs
    43 €, leisure 73 €.
  - The survey's rent and child care items are never used. The page says that only the rent is local.
- **The formation, annual.** The tuition-fee lines of the live fiche, verbatim (`data/fiches/frais.csv`).
  - An amount is read only from a plain sum of euro amounts: "178 euros + 800 euros de frais spécifiques" = 978,
    "Aucun frais" = 0; cents are kept and the sum rounded to the euro ("2329,79 €" = 2,330, never 2,329 or 232,979).
  - A text mixing the CVEC or giving several figures shows the text only.
  - The CVEC (105 € in 2026-2027) is added when the fiche prints its paragraph; grant holders are exempt.
- **The year.** 10 months × the monthly bounds + the fees read + the CVEC, only when every part is known. Every computed
  figure carries the "estimation" label, and links to the grant file and the CAF simulator close the card.

Red team `scripts/redteam_vie.py` (V1-V9):
- V1: the reader against an independent BeautifulSoup reading of the saved fiches.
- V2: label ground truth and an independent keyword reading of every label.
- V3: fee ground truth, hostile texts, and each real amount equal to the numbers its text prints.
- V4: a fixture warehouse for rent, Crous (independent haversine), totals and the year.
- V5: the transcribed CSV against the brochure's page 27.
- V6: the page in node (escaping, estimation labels, wording, safe links).
- V7: the real tables re-derived.
- V8: plumbing.
- V9: 29 mutants.

## Bac techno, bac pro and apprenticeship in the pages, demand per place, distance from home (owner, 2026-11-15)

The owner asked for the "voie pro et apprentissage" and "formations en tension" sprints together, plus the distance from the
student's town and the fiches that did not answer. The profile already knows the bac route, so nothing new is asked: the
figures for a bac techno or bac pro (the route proposal rate in L'essentiel, the estimated access in the lists) stay where
they were, and what was missing is merged into the existing pages.

**Demand per place** (`tension.py`):
- vœux in the main phase / places, two PUBLISHED counts, so the page labels the ratio (estimTag) and shows both counts;
- only the classes are stored (`mart.tension`); the ratio is re-read from the two published counts;
- placed among the formations of the same type and campaign: the top 10 % "Forte demande", the top 25 % "Demande élevée",
  no position for a type of fewer than 20 formations or without places;
- L'essentiel's admits tile says "pour N places · X vœux par place"; the folded "Plus de chiffres sur l'admission" opens on
  "Combien de candidats pour une place ?"; the lists (search, map, Mes vœux, comparator) show "Forte demande";
- always with the caveat: many vœux per place is not few chances, the official access rate says who received a proposal.
  The badge uses the warning tokens, never a zone colour or the accent.

**Apprenticeship** (`apprentissage.py`):
- L'essentiel says when the formation can also be done as an apprentice, and its link opens the cost tab;
- the cost tab's "Et en apprentissage ?" card: free tuition (Code du travail L6211-1), a salary set as a share of the Smic
  (the official simulator, never a computed amount), an employer to find (La bonne alternance), the establishments that
  offer it with their Parcoursup page;
- on EVERY BTS page, "Après ce BTS : en apprentissage ou en lycée ?": per route, the median of the employment rate (6 months)
  and of the share continuing, among the establishments that publish them (Inserjeunes publishes no headcount, so no national
  rate exists; at least 5 establishments, the spread and their number shown; labelled as an estimation). An establishment counts
  ONCE: Inserjeunes can publish several diploma codes of one title at the same UAI (a renewed BTS), reduced first to the median of
  its own values (Codex); the comparison is built after Inserjeunes is loaded (244 title x route rows on 2026-11-15);
- the lists show "aussi en apprentissage" (attached offers and SIES apprenticeship formations).

**Distance from home**: in the cost tab, "Votre ville" searches the communes of the API Géo (DINUM, `/api/communes`, no
parameter, shared-cached; one compressed value kept in `rapport_textes.duckdb` beside the warehouse, which stays under 95 MB)
in the browser; the distance between the communes' centres is computed there (labelled, "la route est
plus longue"), the town kept in this browser only and never sent.

**After the main phase**: Mes vœux' next steps and the help page link the official Parcoursup page on the phase complémentaire
and the CAES (commission d'accès à l'enseignement supérieur).

**The fiches that did not answer** (2,379 on 2026-11-15): 1,607 were real fiches the report harvest's closed-site test refused
(a fiche may print "internat indisponible"); the grids harvest now accepts any page titled "Fiche formation", reads a failed
fiche again at the next run, and marks "hors_campagne" a formation the current cartographie no longer offers (716 of them),
never a failure. Red team `redteam_grilles.py` GR5 and GR9 (39 mutants).
After the re-read of 2026-11-15: 22,222 fiches with a grid, 3,515 without one, 716 "hors_campagne", 56 still failed (read
again by the daily run); 25,737 identities, which cover 13,536 of the 14,252 formations of the 2025 campaign (the other 716
are the formations no longer offered). Fee amounts are read on 23,167 of the 25,737 "Par année" lines.

Red team `scripts/redteam_voiepro.py` (VP1-VP8):
- VP1: demand per place re-derived on a fixture (ratio, percentiles by linear interpolation, the class rule, the lists' codes).
- VP2: route medians re-derived per establishment (multi-code establishments counted once), the 5-establishment threshold, when
  the block exists, the codes, official links only. VP6 fails on an empty comparison; VP7 checks it is built after Inserjeunes.
- VP3: the cards and badges in node (escaping, estimation labels, no chance, no salary amount, https links, no zone colour).
- VP4: the distance (independent haversine, a tampered stored town refused, nothing sent, API Géo flattened).
- VP5: CAES and phase complémentaire on the help page and in Mes vœux.
- VP6: the real tables re-derived once built.
- VP7: plumbing.
- VP8: the mutation test (23 mutants, each caught).

## Financer vos études: bourse, aids and exemptions in the cost tab (owner, 2026-11-15)

The cost tab ("Combien ça coûte") now has a "Financer vos études" card. Every amount, condition and link is read from the
official pages, never typed by hand:
- the pages are fetched by the `suptracker-aides` workflow (official hosts only: service-public.gouv.fr, etudiant.gouv.fr,
  cvec.etudiant.gouv.fr; Légifrance refuses robots, service-public cites its decree) into `data/aides/` as text plus the
  page's links; it runs weekly on the default branch, or on a push of `data/aides/request.json` on a claude/ branch, and
  commits only when a page's text changed;
- `aides.py` reads each item with ONE fixed rule anchored on the page's wording. A rule that no longer matches leaves its
  item out and names it in the audit (`core.aides`, built with the warehouse; `data/aides` is in the warehouse fingerprint).

What the card shows (2026-11-15 reading, year 2026-2027, "vérifié le" dates printed):
- the bourse sur critères sociaux: the 8 échelons, 1,454 € (0 bis) to 6,335 € (7) a year, paid in 10 instalments, +300 € a
  year when the formation is overseas; the official simulator and the DSE. The site never computes the student's échelon
  (it needs the family's income);
- the boursier's year here: the cost card's year without the CVEC (boursiers are exempt) and without the fee only when the
  establishment is PUBLIC and the fiche's fee is a national tariff of the year (the official table: 178 € licence, 255 €
  master, 630 / 2,620 € engineering, the health tariffs...). Any other fee is kept and said to be the establishment's own.
  The bourse itself is never subtracted (the card is not a budget);
- the aide au mérite (900 € a year, 10 × 90 €; bourse + mention très bien) and the aide à la mobilité Parcoursup (500 €,
  lycée scholarship + a vœu accepted outside the académie of residence; 1,500 € more for a bac pro boursier of
  Île-de-France going outside the region), with their official conditions verbatim. The student's mention, bac route and
  académie are compared in the browser (`aidesHint`), never sent;
- IFSI and social-work schools (EFTS): their bourses are managed by the Regions (official sentence), so the Crous table is
  replaced by that sentence and the regions' page; a private establishment: the bourse needs an establishment "habilité
  à recevoir des boursiers" (said);
- the housing aid: the CAF simulator as linked by service-public.

The V1 cost card linked a Crous meal page that is gone (404) and a CAF address nobody had checked: both now come from the
official pages, and vie.py's CVEC amount and meal are checked against them.

Red team `scripts/redteam_aides.py` (AI1-AI10):
- AI1: every item read and equal to an independent re-reading (own patterns); service-public and etudiant.gouv.fr agree on
  the mérite and mobility amounts; official links only. It caught a first rule that stopped the tariff table too early.
- AI2: tampered pages (a lost row, non-increasing amounts, a broken product, two mobility amounts, a foreign simulator link,
  a missing page) leave only their item out and say so; the fetcher keeps official hosts.
- AI3: the per-formation rules on a fixture (exemption, Region, overseas majoration, boursier year, CVEC never counted).
- AI4: the card in node (escaping, estimation label, `.gouv.fr` links only, no échelon or promise, no request, the three
  profile hints).
- AI5: vie.py's CVEC and meal equal the official pages; no gone link.
- AI6 (`--real`): the warehouse's aids equal `data/aides`, and the rules hold on 400 real formations.
- AI7: plumbing. AI8: the mutation test (each mutant caught). AI9: the DSE window's tense.
- AI10: the fetcher on a fake network, with hostile answers (below).

**Official PDFs, and pages redirected to the sign-in page (December 2026).** To explain the answer « Oui, si », the site needs
Parcoursup's own presentations, which are PDFs. `aides_fetch.py` now reads an official PDF like `calendrier_fetch.py` does
(pdfplumber, pinned in `requirements-pipeline.lock`): the text page by page, never the file itself.
- An address in .pdf that answers a web page is refused. A damaged, locked or image-only PDF is named in the log. In each case
  nothing is written, the text read before stays, and the other pages are still fetched.
- Every address is read in its own child process, killed after 90 s in all (connection, first byte, body, decoding, PDF, regular
  expressions) and limited to 2 GB of memory. A slow start, an endless page, a charset Python cannot decode or any other error is one
  named row of the log (« error too long: over 90 s », « error LookupError »): it does not stop the run, and the text read before stays.
- The text kept is not replaced by an answer without text, of another type (an image, no type), or cut short: a body that stops before
  its announced end, a body with no announced end, a gzip stream that does not finish. Nor by a text under half as long as the one
  kept. The row says why. What this does not see: a wrong page that is long enough (on
  etudiant.gouv.fr the menus alone are over half of a page), any page when no text was kept yet, a redirect to another page of an
  official host of the list, a page the site itself cuts. After a wrong page twice as long, the good one is refused in its turn:
  the run shows a warning for each « under half » row, and a row that comes back every week means the text kept must be looked at.
- To accept a page that was really shortened: on a work branch, delete the .txt file the row names, push, and run the workflow
  `suptracker-aides` on that branch. With no text kept, the shorter page is written.
- Three sizes are refused with their own words: a body over 40 MB, a PDF over 300 pages, over 5 MB of text and links kept. A redirect's
  own body is never read. A host that does not accept the connection is left after 8 s, one that accepts and says nothing after 30 s.
- The whole run has 7 minutes, because the job stops at 10 and a stopped job loses every page. Five addresses that use all their time
  spend it. The one being read is then stopped, the next ones are not asked for (« error not asked: … »), and what was read is
  written with the log. The files of the addresses not reached stay as they were, until the next run. What this does not cover: an
  installation of over about 3 minutes before the run, or a failure of GitHub's machine.
- Each address of a chain of redirects is checked before it is asked for. It must be on an official host of the list, and not a
  folder above the page asked for: « / », or « /fr » for « /fr/aide… », are home pages. One exception is named: the same address on parcoursup.gouv.fr, without « www ».
  dossier.parcoursup.fr, the candidates' sign-in page, is on neither: it is never requested, even to come back from it.
- On 29 December 2026 parcoursup.gouv.fr redirected our robot to that sign-in page, where it answered 403 before. It is the same
  refusal, so the owner's copy in `data/aides/depot/` serves these pages again, under the same canonical-link rule.
- `request.json` asks for four more pages: three Parcoursup presentations and etudiant.gouv.fr on the number of bourse years.
  Nothing on the site reads them yet. Légifrance is not asked: it refuses robots.

### Your town is entered once, in "Mon profil" (owner, 2026-11-15)

The town box of the cost tab ("Depuis chez vous") is gone. The town is now a field of "Mon profil" ("Où vous êtes", in both
situations), searched in the commune list in the browser and kept in this browser only (erased with the profile). Every page
that needs it reads it:
- the formation page: a line in L'essentiel ("À 88 km de Arras (62) à vol d'oiseau : loyer et transports →") and the distance
  in the cost tab; without a town, a link to Mon profil;
- the map: "Autour de ma ville" fills the town-and-radius filter (50 km by default);
- Mes vœux: each vœu says how far it is from home (the vœu rows now carry the formation's coordinates).
Nothing is sent: red team VP4 checks the line, the field and the rows' distance; U4 checks the form.

## Sprint H: one search page (owner, 2026-11-15)

The owner asked for a home without the search bar at the top, the list search and the map search merged, a Parcoursup-like
bar (keyword and/or town, département, région) and every map filter as a dropdown. There is now ONE search page,
"Rechercher une formation" (`#/carte`):
- **the bar**: "Formation, établissement, mot-clé" and "Ville, département, région" (a suggestion list: the profile's town
  first, then the 18 régions, the départements with their code, the académies, the formations' towns), plus a radius when a
  town is chosen (10 to 200 km). "Autour de ma ville" uses the town of Mon profil;
- **the keyword** goes to the search engine through `GET /api/search/codes?q=` (no-store, one audience event as before): the
  codes it matches, in the engine's relevance order, each code once at its best rank (the engine answers per formation AND
  campaign: 188 of the 1,217 answers for "kiné" were older campaigns of a code already listed). The engine's reading (sigle,
  place, corrected word) and its notes are shown above the list;
- **the place, the radius and every filter stay in the browser**: the layer of the map already carries the région and the
  département of every formation (`carte._layer`; apprenticeship offers take their académie's majority région and their
  cartographie département). The privacy page now says that the search sends only the typed words;
- **the filters** are dropdowns in one bar: Type de formation (BUT, Licence, Double licence...), Mention ou spécialité (with
  its own search box when long), Type d'établissement (Public, Privé sous contrat, Privé hors contrat payant, CFA privé),
  Votre zone (with a terminale profile), Internat, Apprentissage, Aménagements, Sélectivité, Capacité, Phase
  complémentaire, Taux d'accès officiel. Each option has its count among what the other filters keep (the types and
  mentions too: after "BTS NDRC" in the Nord, only the types that remain are offered, with their counts); one dropdown is open
  at a time, Escape or a click elsewhere closes it, a ticked box keeps it open, the pill shows the ticked count when the
  group differs from its default, and "Réinitialiser les filtres" resets them. On a phone the bar is folded under
  "Filtrer (n actifs)" and the list comes before the map, 10 cards a page (the cards carry three figures);
- **no filter field lost** (owner, 2026-11-16: "des drop down list sans pour autant supprimer des champs de filtrage"): every
  field of the two earlier pages is a dropdown or a field of the bar. List search (up to R3): Type, Académie, Sélectivité,
  options Internat / Apprentissage / À distance / Sportifs / Artistes, Type d'établissement, Capacité, Phase complémentaire,
  Taux d'accès officiel, Zone. Map (up to R10): Type de diplôme, Mention, Nom ou ville (now the keyword), Académie, Autour de +
  Rayon (now the place field), Votre zone, Types d'établissement, Apprentissage, Internat, Aménagements, Sélectivité and the R3
  bands. The académie, at first only typed in the place field, is again a dropdown of its own (several at once, counted like
  the others). Red team RS9 checks every field and option, RS6 checks the dropdowns on the page and the académie count;
- **the order** is unchanged: published figures first, then distance around a town, then the engine's relevance, then the
  name; never a figure;
- **the home** has no search bar and no list/map switch: the "Je cherche une formation" door and the hero's link open the
  search page; the search ideas and every old `#/s/<mots>` link open it with their words. Explorer has two views:
  Formations and Métiers.

The old list page (its result cards, its advanced filters and its `?avance=true` call) is gone from the page code; the
API routes stay for older links. The result cards are the map list's cards (`carteCard`, sprint R4's rules: zone edge only
with a profile, official rate labelled, estimated bac lines starred and said).

Red team `scripts/redteam_recherche.py` (RS1-RS8):
- RS1: the keyword route = the engine's answer re-derived for 13 queries (hostile included), codes and fiche URLs, 422 for a
  blank, a foreign URL or > 200 characters, no-store, one audience event with the cleaned words only (a profile, a place, a
  position or an average sent beside it is never recorded). It caught the duplicated codes.
- RS2: the place list and its reading (accents and case off, with or without "(région)" or the code, a code alone, unknown =
  nothing) in node against an independent Python reading, on crafted rows and on the 169 real places.
- RS3: the page's requests: the keyword is the only thing sent; the privacy page says so.
- RS4: no search bar in the shell, no switch on the home, the door and links open the search page, old links keep their words.
- RS5: the order (never a figure), a failed keyword keeps the whole list and says so, an unknown place is said (escaped).
- RS6 (`--browser` / `--real`): "BTS NDRC" then "Nord (59)" give the counts an independent Python filter gives (247, 13);
  no request carries the place; the dropdowns open one at a time, close on Escape and outside, keep a ticked box; a town with
  10 km keeps cards within 10 km; on a phone the filters are folded and the list comes first; no JS error, no scroll.
- RS7: plumbing. RS8: the mutation test (each mutant caught).
- RS9: every field and option of the earlier list and map pages is a dropdown or a field of the bar (owner, 2026-11-16).
The red teams of the old page were moved to the new one: carte C3/C7, filtres FI3/FI5-FI8, visuel VI5/VI8-VI10, ux X5/X6/X14,
mobile MB1, a11y A1/A2, navigation U1, langage LA2, lycée Y8.

## Search links to share, and the old advanced search removed (owner, 2026-11-16)

**"Partager cette recherche".** At the bottom of the search page (owner, 2026-11-16: not in the search bar), a block with a
button copies a link (`#/recherche/<parameters>`, everything after
"#": the browser never sends it to the site, the site stores nothing). The link carries the words, the place as typed with its
radius, the ticked types and mentions, and every filter group that differs from its default. It never carries "Ma ville" (the
profile's town), the zones (they belong to the reader's own profile) or any profile key. When the link is opened, every value is
checked: words and place cut to their fields' sizes, the radius one of the offered values, types and mentions through
`carteSelection` (published labels only), each group's options among its own keys; anything else is dropped, never replaced by a
default. The reader's own zone filter is cleared and the place is read in the reader's browser like a typed one (an unknown place
is said). The privacy page says what the link contains.

**The old advanced search is gone.** Since sprint H the search page asks the engine for its keyword's codes and filters in the
browser. `/api/search` keeps the plain engine search (old links, the engine's own red teams) but no longer takes the R3
parameters (`avance`, `capacite`, `complementaire`, `statut`, `taux`, `zone`) or a profile (`serie`, `spe1`, `spe2`, `mention`,
`moyenne`): sent anyway, they change nothing and are never recorded. `filtres.py` keeps the shared bands only (`vocab`, `band`);
its server-side filtering and zone reading are removed, with the dead CSS and page code of the old list page (`.rc-est`,
`.rc-fig`, `details.filters`, the old map side panel, `carteAppDetail`).

Red teams: `redteam_recherche.py` RS10 (round trip, hostile and personal keys, 6 mutants) and RS6 (the shared link opened in a
blank browser gives the same 13 formations); `redteam_filtres.py` FI2-FI4 now check that the server filters nothing (no advanced
parameter, a profile sent changes nothing and is not recorded, nothing sorted by a figure; 13 mutants);
`redteam_visuel.py` VI6 and `redteam_moyenne.py` check that the search reads no profile.


## Nos chiffres et ceux de Parcoursup (owner, 2026-11-16)

A page that explains, in plain words, how the site's figures relate to those of the Parcoursup fiche, and why the site never gives a
probability of admission. One source (`suptracker/chiffres.py`), served like the trust pages of `legal.py`: `/nos-chiffres`
(indexable, readable without JavaScript, in the sitemap) and `/api/page/nos-chiffres` (`#/info/nos-chiffres`), linked from the footer
and from the guide "Construire ma liste".

- **What the fiche shows**, as read on the live fiches kept in `data/rapports/live/fiches_live/` (checked on 16 November 2026): the
  global figures of the last campaign for every candidate, and the block « accès à la formation selon mon profil », which counts only
  lycéens de terminale by type of bac and which the fiche itself says is not comparable with the first block.
- **Why no probability**: the public data describe past admits, never a candidate's file; the site shows shares of admits and zones,
  every figure with its source, every computed figure labelled « estimation ».
- **What the site adds**: four campaigns side by side with a range for the next one, the jury's public report by pair of specialties,
  the fiche's evaluation grid, Plan B, the list read at once, the cost of living and the aids.
- **When two figures differ**: they may not count the same people (all candidates or terminale only) or the same year; the official
  rate is shown as published. The Parcoursup fiche prevails.

Red teams: the page is one of `legal.SLUGS` (conformité QC1-QC11, langage LA1-LA8, SEO sitemap, navigation, scale S1, security SE1).

## Journées portes ouvertes (owner, 2026-11-16)

Each formation page shows the open days of its establishment: a line in « L'essentiel » (the next date, or the usual period) and a
card « Les portes ouvertes » at the top of the « Combien ça coûte » tab.

**Sources** (`suptracker/jpo.py`, fetched by the `suptracker-jpo` workflow on Monday, Wednesday and Friday, every 48 to 72 hours and never more often (owner, 2026-12-16), blocked in the development sandbox):
- Onisep, *Idéo-Structures d'enseignement supérieur* and *d'enseignement secondaire* (the lycées that host BTS and CPGE), ODbL. The
  field « journées portes ouvertes » reads « le 06/02/2027 de 09h00 à 16h00 (sur inscription) voir https://… | le … ». Every version
  whose content changed is kept in `data/jpo/onisep/` (`versions.csv`); older versions are read from the Internet Archive (CDX, one
  capture a day, each capture read once: `archive_lues.txt`).
- The establishment's own site: the Onisep « voir » link and the cartographie's « site internet », visited oldest check first
  (robots.txt honoured, one request per host a second apart, at most 4 pages on the same site). Only the lines around « portes
  ouvertes » / « JPO » are kept (e-mail addresses and phone numbers masked) in `data/jpo/sites/extraits.csv.gz`.

**Rules** (owner's words, fixed in code, red team `scripts/redteam_jpo.py` J1-J10):
- A date is shown only if it falls in the season **1 September Y-1 - 1 May Y** (both included). The season shown contains today, else
  it is the next one: on 16 November 2026, from 1 September 2026 to 1 May 2027. A date of 22 May 2027 is never shown.
- A future date must be in the **latest** Onisep version (or on the site): a date Onisep removed is never announced. A passed date of
  the season from an older version is shown as « passée » (Onisep drops passed open days).
- A date read on Onisep and on the site says « date retrouvée sur le site de l'établissement ». A site date counts only on the line of
  the words « portes ouvertes » (or under a short heading), never right after « publié le », never on a line naming a collège or a
  primary school, with its year printed or its weekday printed and true for the season (« samedi 31 janvier » is refused in 2027: a
  Sunday, so another year's page).
- The first real run (16 November 2026) showed why the site is only a check: university and network sites list the open days of OTHER
  campuses or components on the same page. So a site date only CONFIRMS a date Onisep lists for an establishment that has Onisep dates
  this season; it is added (« à vérifier », with the page and the day it was read) only where Onisep has none; a page printing more
  than 4 dates in a season is an agenda: its dates only confirm, never add, never feed the past-season period.
- **The formation's own Parcoursup fiche** (owner, 2026-11-16, for a view as complete as possible): its free texts (attendus
  complémentaires, conseils, informations, already harvested in `data/fiches/`) are read sentence by sentence with the site rules (the
  reading day is the fiche's campaign). A dated sentence never takes the next one; a text printing more than 4 dates in a season (salons)
  is never used. These are mostly LAST year's dates: they feed the past-season period (275 formations with a period instead of 99 on
  the first real build). A fiche date of the season counts like Onisep's; with Onisep's same date it is one open day, said « aussi sur
  la fiche Parcoursup ».
- **The university** (owner, 2026-11-16): Onisep names the university each component belongs to (« université de rattachement »,
  kept by the fetch with the rows that name one). A formation with no date of its own this season shows its university's open days,
  named (« Voici les portes ouvertes de son université : Université X »); a component with its own date keeps its own; an attachment
  that is not a university (an institute, a group) lends nothing. With no date anywhere, the formation's own past period comes first,
  else the university's.
- Virtual open days (« , en virtuel » in the Onisep field) are said « en ligne ». No copy of the Onisep files exists in the Internet
  Archive (checked on the first run): the past-season periods come from the versions this workflow keeps from now on and from the
  past dates the establishments' pages still print.
- **No date this season**: the dates of at most 3 past seasons give a period by thirds of the month (1-9 « début », 10-20 « mi- »,
  21-31 « fin »): « aux alentours de mi-janvier », with the years read, « c'est une période, pas une date : à confirmer ». Never a day.
- Formations are linked by **exact UAI** (the SIES UAI of the latest campaign, then the cartographie UAI), never by name. The open days
  are the establishment's: the card names it.

The warehouse fingerprint takes the Onisep versions, the site extracts and each site's status, never a check date alone. The tables (`jpo_date`, `jpo_etab`,
`jpo_site`, `jpo_meta`) are written in `rapport_textes.duckdb` beside the warehouse: in the warehouse they pushed it to 95.7 MB, over
its 95 MB budget (first data build, 2026-11-16).

**Waiting is not being wrong (2026-12-30).** The open days are fetched on Monday, Wednesday and Friday, some fiches are read again
every day, and the warehouse is built once a day at most, some hours later. In between, J9 was red on `main` and on every pull
request without any defect. `scripts/attente.py` now tells the two apart, without any tolerated share of differences:
- only the PUBLISHED warehouse (digests of `data/entrepot.json`) may wait, and only when the harvest fingerprint changed since it; a
  warehouse just built is compared whole (`data_gate.py`);
- the readings later than the newest one it holds are set aside, the rest of `data/jpo` is built again and must equal it row for row;
- a fiche replaces its older reading: its rows may differ only when it was read again since the build;
- a reading older than the build must be in it (6 hours of margin, counted by day for the sites and Onisep), none is dated after
  today, and none waits more than 3 days (`fraicheur.WAIT_DAYS`: a Friday fetch, Monday's build).

**What it does not see:** the rows of a fiche read again since the build are not compared until the next one, even when the text did
not change: 2 to 148 fiches on quiet days, about 3,000 on others, 6,552 on 26 December (a third of the 19,357 whose fiche gives
open days). The build's gate had compared the published warehouse whole. A fiche keeps only its last reading day, so one that
changed a week ago and was read again today counts 0 days. A fetch whose only effect is a fiche read again with the same text starts
no build and is not waited for: J9 is then red until the next build.

J9 then passes with a sentence that says the warehouse waits, and since which day. J12 seeds what must still fail (a wrong, missing or
added row, a late build, a new warehouse, a reading dated in the future) on 37 cases with 25 mutants. Replayed on every
fetch pushed to `main` from 16 to 30 December.

## Robustesse 2035 of each job (owner's PRD, 2026-11-16)

Every job page shows a « Robustesse 2035 » tile in « L'essentiel » and a card first in « Avenir du métier »: an **estimation of the
model**, never a forecast for a person, a promise or a chance. The owner lifted, for this feature, the rule « never one composite
score », with guardrails: the MEDIAN of three scenarios is shown with the range from the least to the most favourable one under it,
the components are always shown, and « D'où vient ce chiffre ? » gives the sources, their years and the model version.

**What the page leads with (owner, 2026-11-17).** The scores form a tight bell: on the 2026-11-17 build, 876 scored jobs from
49 to 83, 80 % between 64 and 75 (standard deviation 4.5), so 70 and 72 mean almost nothing. The tile and the card therefore lead
with a REPÈRE in three levels, the job's place among the scored jobs: « Parmi les 20 % de métiers les plus robustes » (median score
at or above the 80th percentile, 73.3), « Dans la moyenne », « Parmi les 20 % … les moins robustes » (at or below the 20th, 67.2);
the cut points are measured at build (`robustesse.with_repere`), never typed, and there is no repère without a score. Then three
plain facts from the job's components: positions to fill by 2035 for 100 current jobs (Cedefop), the uses out of 10 where generative
AI helps rather than does the task (AEI), the hirings out of 10 judged difficult in 2026 (BMO). The score, its range, the scenarios,
the components, the confidence and the OECD / ESCO controls are folded under « Détail du calcul ». Lowest: agent de constatation
des douanes (49), secretaries (51); highest: chef d'exploitation des remontées mécaniques (83).

**Per ISCO-08 unit group of the job** (sprint 13's codes, weighted by their count of distinct titles; `robustesse.py`, model 2027.1):
- exposure `Exp` = the OIT 2025 mean task score (0-1), as published (the OECD 2026 measure never enters it: see below);
- augmentation `Aug` = Anthropic Economic Index, May 2026, Claude.ai, global: augmentation / (augmentation + automation) of the
  O*NET occupations linked to the code by official tables; none published = the mean of their SOC major groups, flagged;
- `IA = 100 × (1 − Exp × (1 − Aug))`: exposure is not replacement, a job where AI mostly helps keeps a high score.

**Demand** (0-100 between FIXED bounds, so versions stay comparable): `Dem = 0.5 Cedefop + 0.3 Métiers 2030 + 0.2 BMO`.
- Cedefop Skills Forecast 2026 (France, ISCO 2 digits): positions to fill 2024-2035 / employment 2023 (growth + replacement).
  The French series carry the **2021 labour-force-survey break**. Owner's rule: the growth is the EU-27 one when the group moved by
  more than 25 % between 2020 and 2021 or when its 2023-2035 growth differs from the EU-27 one by more than 30 points (19 of 40
  groups), said « moyenne européenne »; replacement stays French. Bounds −10 % / 90 %.
- Les métiers en 2030: positions to fill 2019-2030 / employment 2019 of the job's families (bounds 0 / 60 %).
- BMO 2026: share of hiring projects judged difficult (bounds 0 / 100 %).

**Score**: `R = (0.35 IA + 0.25 Dem) / 0.60` (the PRD's weights of these two terms; the formation adds insertion and diversity).
Scenarios: S1 AI accelerated (Exp × the job's OECD « +1 cognitive level » ratio, else × 1.25, capped at 1; Aug × 0.8), S2 central, S3 fast transition (the official low-carbon variant
of Métiers 2030 instead of ESCO green skills). « Dépend du scénario » when the range exceeds 15 points.

**Confidence** = the lowest of four components: freshness (each source's age, weighted by its weight), observed links (a code
from the Onisep ROME = 1, by name = 0.5, a major-group augmentation × 0.75), agreement of the sources (Cedefop vs Métiers
2030, and the OIT vs OECD ranks below; the lower is kept), coverage of the terms. Below 0.4 the page says « données insuffisantes »
and shows no number.

**OECD 2026 (owner's choices, 2026-11-17).** The OECD AI exposure measure (AI Papers n° 59, CC BY 4.0, 879 O*NET occupations) is
`1 − capability gap / 23`, another notion on another scale: Pearson 0.02 with the OIT score over 414 ISCO codes. So it is a
CROSS-CHECK, never part of the exposure:
- per ISCO code, the mean over the O*NET occupations linked by the official tables (`core.ia_theta_lien`), for the baseline and the
  « +1 cognitive level » scenario (a scenario ratio only when every linked occupation has one);
- the job's RANK (0-1, ties averaged, among the codes with both measures) under each measure; a gap above 15 points lowers the
  agreement by one point per point, never under 0.5 (the value of an unknown agreement: the measures are uncorrelated by
  construction, so a disagreement alone never hides a score). On the 2026-11-17 build, 950 jobs have both ranks and 773 of them
  differ by more than 15 points: 185 jobs move from « haute » to « moyenne », none is hidden;
- S1 multiplies the OIT exposure by scenario / baseline (median 1.07, at most 1.35) instead of the PRD's fixed 1.25;
- the card prints both places side by side (« plus exposé que X % des métiers mesurés », OIT then OECD).

**ESCO v1.2.1 (owner's choice, 2026-11-17): a control beside S3.** ESCO publishes, per ISCO-08 4-digit group, the share of
« green » skills of its occupations (`greenShareOcc`, the mean of the occupations' shares: re-derived exactly by the red team; the
occupations' own shares equal green skills / skills for 2,982 of 3,039 occupations, a diagnostic printed by RB10). The card prints the
job's title-weighted share beside the national median and says it does not enter the score: S3 stays the official low-carbon variant
of Métiers 2030, and neither the score, the scenarios nor the confidence change with ESCO. On the 2026-11-17 build, 956 jobs carry
the share (426 ISCO groups published, national median 1.5 %).

First build (2026-11-17): 876 of 1,124 jobs scored, median 70 (half between 68 and 73); confidence high for 612, medium 264,
insufficient 248 (with the OECD cross-check: high 427, medium 449, insufficient 248). Red team `scripts/redteam_robustesse.py`
(RB1-RB11; RB7 prints the order's Spearman stability at ±10 weight points; RB9 re-reads the OECD workbook from its total-gap column;
RB10 re-derives ESCO's green shares; RB11 the repère's cut points).


## A job's robustesse read like a formation's (PR R1, owner 2026-12-01, option B)

> Superseded for the formations' screens by pre-registration v62 (last section of this file): a formation no longer shows a level; the job page keeps its five.

The owner asked for the job page's AI and robustesse information to be as simple as the formation side. The review (real data,
phone) found the job read on another scale (a 20 % repère in three levels) than the formation (five levels), generative AI explained
five times with five figures (a « 0,43 à 0,60 » tile, a sentence, a share of uses, three controls, a second card), employment told
three ways (« Prévisions divergentes », a Cedefop line, a table per family), and an « Avenir du métier » tab of 3.3 to 5.4 phone
screens.

- **Five levels, option B.** Every scored job (882) is placed on the formations' five levels (10/20/40/20/10 %), scenario by scenario,
  with the formations' own rule (`robustesse.echelle_levels`, `robustesse_formation.niveau5`; computed once per warehouse from the
  stored scenarios, `robustesse.echelles`, no new build step). The page leads with the CENTRAL scenario's level and says in words each
  other scenario that gives another level: « Très robuste · robuste si la transition écologique s'accélère ». The gauge marks every
  level the scenarios give, « exposé » for a job. 520 jobs read the same in the three scenarios, 302 change only if AI speeds up,
  33 only with a fast ecological transition, 27 in both.
- **L'essentiel**: Robustesse 2035 (the level), « IA générative » in a few words (the model's own regime: « Peu exposé », « Surtout
  une aide », « Aide et remplace », « Fait souvent la tâche »; else the OIT range; else « pas de mesure »), « Emploi d'ici 2035 » as
  positions to fill per 100 jobs (Cedefop, never below 0; else the 2030 reading).
- **« Avenir du métier »** = ONE card: the level, the gauge, three plain lines (AI in one sentence, demand to 2035, hard hiring in
  2026), then « Détail du calcul » (score, scenarios, components, the share of uses where AI helps, the 20 % repère, confidence, the
  OECD / usage / LIFT controls, the young people's CDI hiring trend) and « Les chiffres par source » (the Métiers 2030, BMO, OIT and
  official codes cards, folded, never removed). The tab is now about one phone screen.
- **Formation pages**: the main jobs a formation leads to carry their job's central level (the same word as the job page).

Red team `scripts/redteam_robustesse_vue.py` (RV1-RV5): the levels by its own rank rule (crafted ties and every real job); the page's
reading run with Node (each scenario case, the gauge, « exposé »); the three tiles and their fallbacks; nothing removed and the
formation's main jobs equal to their job pages; 9 mutants. Red team `redteam_robustesse.py` RB5/RB13 follow the new card.
## Robustesse 2035 des formations (owner, 2026-11-17)

> Superseded for the formations' screens by pre-registration v62 (last section of this file): the model below still computes the score; the page leads with a message.

Every formation page of the latest campaign shows a « Robustesse 2035 de la formation » card, first in « Emploi et métiers »:
an **estimation of the model** built on the per-job model above, never a chance of a job, a forecast for a person or a promise.
A formation is read, as the owner put it, as the result of the skills it develops through theory, practice and the company:

**1. Its outlets ω** (one method per formation, said on the card; `robustesse_formation.py`, model 2027.1-f):
- « direct »: the jobs of the diploma's Onisep sheet, equal weights (Onisep gives none); they are also « avec ce diplôme seul »;
- « poursuite » (licence, LAS; decision 4): the masters of the same university and discipline (sprint 16), weighted by their
  MonMaster admits (people), then each master's Onisep jobs; the licence-only jobs are shown apart (« Avec ce diplôme seul »), and
  the gain through a master is the two medians side by side;
- « famille » (CPGE, PASS, schools, others without an Onisep sheet): the jobs whose route (`parcours.py`) enters through this
  formation's Parcoursup group, equal weights, a less sure link (confidence × 0.5).

**2. Its skills**: the RNCP fiche of the diploma (France Compétences export, fetched by the `suptracker-rncp` workflow into
`data/rncp/`: Onisep's own France Compétences link for licences and DE, else the national BTS title before its options, the BUT
specialty and parcours; among fiches with content, the ACTIVE one, then the latest decision; never a fuzzy title) gives the ROME
codes it targets; the ROME 4.0 open data of France Travail gives their competences. Portable = classed « transverse » by France
Travail, or shared by at least 20 job sheets. The card prints the portable share, the digital and ecological competences, and the
RNCP skill blocks verbatim with the fiche's link. No text matching.

**3. Its practice**: apprenticeship possible (the RNCP access routes); for a licence, the stable-employment rate 18 months after
its masters (InserSup, mean of the published masters weighted by their admits, labelled « estimation »). BTS insertion is measured
at 6 months and stays apart, out of the score (decision 2).

**Score per scenario** (decisions 3 and 5): `R = 0.60 Σω R_job + 0.10 Ins + 0.15 Div + 0.15 Comp`, renormalised over the terms
available (a missing term lowers the coverage, never a typed value). `Div` = 100 × Shannon entropy of ω over the ISCO major groups /
ln 10; `Comp` = 100 × portable share. The median of the three scenarios with min-max, the confidence = the lowest of freshness,
observed links (method weight 1 / 0.8 / 0.5 × the jobs' own), agreement and coverage; < 0.4 = « données insuffisantes ».

**A second repère, among ALL formations (owner, 2026-11-17).** The full score drops the terms a formation lacks (insertion, skills),
so comparing full scores across filières would favour those with fewer data. The national repère therefore reads `score_national`:
the median of the three scenarios of `(0.60 jobs + 0.15 diversity) / 0.75`, the only terms every formation has, and places it among
every scored formation (same rank rule, top / bottom 20 %). Its line says when the counted jobs come after more studies: a licence's
masters (« après la licence et un master, bac+5 »), a family route (« souvent après d'autres études ») — so a prépa or a school is
not read as « safer » than a short diploma. The scale is tight (p20 61.3, median 65.0, p80 66.7 on the 2026-11-17 build): never a
rank, only the three levels.

**What the card leads with**: a REPÈRE among the scored formations of the SAME filière computed with the SAME terms (decision 1):
top / bottom 20 % by rank (ties never count as above or below). Formations of a filière that share their outlets share their score:
with fewer than 5 distinct scores (CPGE, écoles d'ingénieurs et de commerce, PASS, IFSI) the card says they lead to the same jobs and
are not ranked among themselves; fewer than 20 formations = too few to compare. Then the plain facts (outlets in the top / bottom
20 % of jobs, portable share, the masters, apprenticeship), « Avec ce diplôme seul », « Après un master de l'université », the main
jobs (listed only when the cut does not split equal weights), the RNCP blocks; the score in « Détail du calcul ».

First build (2026-11-17): 12,513 formations with a block, 12,185 scored (85.5 % of the latest campaign); methods direct 6,780,
poursuite 3,044, famille 2,689; skills for 9,117 (144 RNCP fiches). Repère: BTS 805 high / 3,016 average / 874 low, licence
587 / 1,931 / 491, BUT 147 / 486 / 124; CPGE, engineering and business schools, PASS and IFSI not ranked (same outlets). Tables
`r35_formation` and `r35_rncp` in `rapport_textes.duckdb` (the warehouse stays at 93.9 MB). Red team
`scripts/redteam_robustesse_formations.py` (RF1-RF8); on the data workflow's warehouse of 2026-11-17, RF7 re-derives every
repère, 150 direct blocks, the skills of 400 sampled formations and 40 API answers with no difference.

## Robustesse 2035: observed AI use as a second cross-check, the vœux comparator and the method page (owner, 2026-11-17)

> Superseded for the formations' screens by pre-registration v62 (last section of this file): Mes vœux shows the message, not the repères.

**Observed AI use (model 2027.2 / 2027.2-f).** The Anthropic Economic Index also publishes, per detailed O*NET occupation, the
share of all Claude.ai conversations of the month (`pct`, global, May 2026, 718 occupations, 209 of them rounded to 0.00 %). Per
ISCO-08 code it is the MEAN over the occupations linked by the official tables (a sum would make a code linked to many occupations
look « more used »); major groups are not read (their share is a sum, another scale). Like the OECD measure, it is a CROSS-CHECK of
the OIT exposure by RANK only (ties averaged, among the codes with both): a gap above 15 points lowers the agreement, never under
0.5; it never enters the exposure, the score or the scenarios. On the 2026-11-17 build: 378 ISCO codes ranked, Spearman OIT /
usage 0.61 (the OECD one is 0.02), 176 codes more than 15 points apart; 15 jobs move from « haute » to « moyenne » confidence, no
score moves. The job card prints both places in « Détail du calcul ». Red team RB12 (`redteam_robustesse.py`, 46/46 mutants).

**Mes vœux: admission and the jobs after it, side by side.** `/api/reconnaissance` (no parameter, shared-cached, brotli at build)
now also carries both robustesse repères of every formation (`robustesse_formation.compact`: levels → codes). Mes vœux (and its
version outside terminale) shows a card « Admission et avenir des métiers, côte à côte »: one row per vœu in the list's own order,
the zone for the profile in its own cell, the repère within the filière and the repère among all formations in two other cells,
with the later-studies caveat; never one combined mark, never a sort by either. No new request and nothing personal sent.

**Method page and changelog.** `methode_robustesse.py`, a `legal.SLUGS` page (`/robustesse`, `#/info/robustesse`, footer « Méthode
de la robustesse 2035 », sitemap): what the score weighs (every weight and threshold READ from the modules' constants), the
repères, the confidence and the two controls, Mes vœux, and `CHANGELOG`, every model version (the modules' `MODEL_VERSION` must
be listed). Both robustesse cards and the comparator link it. Red team RF9-RF10 (`redteam_robustesse_formations.py`, 36/36 mutants).

**BUT parcours (Codex, PR #82).** A BUT's RNCP fiche is now always the fiche of its OWN parcours: the same title once folded
(« éco-conception » = « Ecoconception », curly and straight apostrophes alike), else the one parcours of the specialty whose title is
a prefix of the other (« … des matériaux » = « … des matériaux et des produits »); with no such parcours the formation has no RNCP
skills. The former fallback to any fiche of the specialty linked e.g. « animation sociale et socio-culturelle » to « Villes et
territoires durables ». On the real export: 78 of 85 BUT sheets linked, each to its own parcours (red team RF2, real mode).

**A licence needs enough masters (owner, 2026-11-18; model 2027.3-f).** A licence is scored through its university's masters
only when they cover enough jobs: at least 2 masters or 5 jobs (`robustesse_formation.enough_masters`). Otherwise it is scored on
the licence's own Onisep jobs (else its family route), the masters stay on the card and a plain sentence says why they were set
aside. Found while ranking the most robust formations: every science licence of one university led the national ranking through a
single documented master (3 agri-food jobs). On the 2026-11-18 build: 47 licences moved (25 to their own jobs, 22 to their family
route), 3 have no block left; poursuite 2,994, direct 6,805, famille 2,711. Red team RF3 (truth table), RF5 (the sentence), RF7
(every stored block obeys the rule), 42/42 mutants. Checked on the data workflow's warehouse of 2026-11-18: RB7, RB12, RF1-RF10
and VT10 (the brotli body of `/api/reconnaissance` with the repères) pass on real data.

**Threshold re-set (owner, 2026-11-18; model 2027.4-f).** The owner set the thresholds to 1 master or 1 job
(`MIN_MASTERS, MIN_MASTER_JOBS = 1, 1`): a licence is scored through its masters as soon as one documented master leads to a job,
else on its own jobs, else on its family route. Every licence with a documented master with jobs passes, so on the 2026-11-18 build
no licence is set aside (poursuite 3,044, direct 6,780, famille 2,689, as before the rule); the single-master licences are scored
through that master again, and the card still says how many masters and jobs the score rests on. Red team RF3 truth table and
mutants follow the new thresholds (43/43). Checked on the data workflow's warehouse of 2026-11-18 (21e03d8): RB, RF and VT
red teams pass on real data.

## Robustesse 2035: the published insertion beside it, and a search filter (owner, 2026-11-18)

> Superseded for the formations' screens by pre-registration v62 (last section of this file): the insertion stays beside; the search filter and the line on the cards are gone.

**Beside the score, never in it.** The formation's robustesse card now shows, in its own framed block « À côté : l'insertion
publiée », what the official sources publish about this diploma's insertion, the facts the model leaves out of the score:
- a BTS: Inserjeunes for THIS establishment (`insertion.for_bts`, the « Insertion professionnelle » card's own rows): employed 6
  months after among the students who LEFT studies, continuing studies among the final-year students; each option on its own line,
  never averaged; a masked value says « non publié »;
- a BUT: InserSup (`insertion.for_but`): this specialty at the university, else every BUT of the university, else the specialty in
  France; employed in France 18 months after among the graduates who left, the stable share among the salaried; most BUT graduates
  go on studying and are not counted (said).
The block says the figures stay beside the robustesse, never in it (past classes, a few months after the diploma; the robustesse
reads the jobs of 2030-2035), never a chance of a job. It appears even when the model has no estimate. No new request: the formation
page passes its own `insertion` and `but.insertion` blocks. On the 2026-11-18 warehouse: 3,916 of 5,351 BTS have Inserjeunes rows
(employment at 6 months published on 1,571 of 4,707 rows, continuation on 3,412), 53 of a 56-BUT sample have their own specialty.

**Search filters.** The search page (`#/carte`) has two more dropdowns, « Robustesse 2035 dans sa filière » and « Robustesse 2035,
toutes formations » (top 20 %, average, bottom 20 %, « non classée » / « pas de repère »), read from the lists' payload
`/api/reconnaissance` (no request of its own, nothing sent), counted like every group, kept in the shared link and the reset. Each
dropdown carries the estimation label, its help text and the method link; the dropdowns are hidden when the repères did not load
(the filter then keeps every formation). Each result card with a repère prints it in one line, apart from the zone and the rates.
The list is NEVER sorted by a repère. On the real layer: 21,914 formations, 1,666 in the top 20 % of their filière.

Red team RF11 (`redteam_robustesse_formations.py`): the block re-read from crafted Inserjeunes and InserSup rows (options named and
apart, masked said, specialty first then the fallbacks, the out-of-score sentence, the block before « Détail du calcul »), the
formation model never reads Inserjeunes or the BUT insertion, every filter option re-derived from the compact payload (« sans » = no
level), the counts equal to the other groups' selection, no filter without the repères, card lines without unknown levels, no sort by
a repère; 64/64 mutants caught.

## Robustesse 2035: more formations scored (owner, 2026-11-20)

An analysis of the formations with no robustesse score (10,935 of the 23,120 the search page lists, paid private ones included)
found three causes: apprenticeship offers SIES does not publish (8,868, never built), SIES formations with no Onisep sheet linked
(1,739), and formations whose jobs have no usable data (328). Two of them are addressed here; model 2027.5-f.

**BTS labels Onisep spells otherwise.** `onisep.BTS_SPELLING` holds one explicit rule per SIES label (20 rules, checked one by one
on the real files): a renamed option (« Territoires métropolitains » is now « transition agricole dans les territoires
métropolitains »; the renovated BTS MV calls option A « véhicules légers »), an abbreviation (« Métiers de l'audio-visuel opt :
techn. d'ingeniérie… »), « Spécialité » where Onisep writes « option » (BTSA technico-commercial), a missing word (« maritime »).
It is read only after the title, options and no-option rules failed (rule `bts_ecriture`), never fuzzy: 383 more formations of
the latest campaign reach their sheet, hence their jobs card, the job pages and a robustesse score. Métiers de la coiffure and
Edition have no BTS sheet at Onisep and stay without one. Red team O6: every rule names ONE real BTS sheet, is needed (the
general rules do not already match it), is used on real data, and keeps its own option (another sheet of the same BTS never fits
the label better; swapped options, a missing sheet and a dead rule are mutants); O5 seeds « rules ignored ».

**Apprenticeship offers take their diploma's score.** The score of a formation read through its diploma's jobs belongs to the
DIPLOMA (the same Onisep sheet, the same RNCP fiche), not to the establishment. An apprenticeship offer of the cartographie that
SIES does not publish (`carte.apprentissage`, not attached to an initial formation) now carries the block of its diploma
(`robustesse_formation.inherited`) when EVERY formation of the latest campaign with the same type and mention has a scored block
and all those blocks are identical; the cartographie's acronym prefix (« BTS - … ») is dropped before comparing, from a closed
list. The block carries `herite` (how many formations share it), is added AFTER the repères (never ranked), and the compact
payload lists it (`herite`), so the search card prints the repères on an apprenticeship card too, with « Repères du diplôme : les
mêmes pour toutes les formations qui y préparent. » The offer still has no zone, no rate and no SIES figure. Red team RF13
(crafted cases, the real offers re-derived, the order, the card; 8 mutants).

**National titles (owner, 2026-11-20).** Certificats de spécialisation, DEUST and BPJEPS (SIES files them under « Autre
formation ») are now linked to the national Onisep sheet of the SAME title and type (`onisep.NATIONAL`, `NATIONAL_FORM`, rule
`titre_national_*`): format only (the acronym, a bracketed gender or level, « - en apprentissage »), never fuzzy; a FCIL is local
and never takes a sheet. 330 SIES formations (255 CS, 52 DEUST, 23 BPJEPS). The cartographie's apprenticeship offers are read the
same way through their mention's acronym (`onisep.match_offer`, titres professionnels included: « FP - Titre professionnel - »):
544 offers reach their sheet. An offer whose diploma SIES never publishes is scored on its OWN sheet as a « direct » formation
(`robustesse_formation.offer_blocks`): no filière repère (no SIES formation of its filière), its national repère PLACED among the
SIES formations' national scores (never added to them), `diplome_offre` saying the rule; the search card prints « Repères du
diplôme ». Red teams O7 (crafted truth, the real offers re-derived, 4 mutants) and RF14 (crafted, real, order; 4 mutants).
Follow-up (owner, 2026-11-20): an Onisep title's brackets (« CS technicien(ne) ascensoriste (service et modernisation) ») are now
dropped on the RAW title, before folding turned them into words (23 more SIES formations); and `onisep.NATIONAL_SPELLING` holds
four explicit rules for labels Onisep writes otherwise: the two « Techn. en énergies renouvelables opt. a / b » certificats, the
BPJEPS mention « activités physiques pour tous » (replaced by « multi-activités physiques ou sportives pour tous », which Onisep
says succeeds it) and « Judo-Jujitsu » (« activités de judo-jujitsu »): 62 more SIES formations (rule `titre_national_ecriture_*`).
Red team O8 (one sheet of its type, needed, used, its own option; 3 table mutants); O7 seeds « title folded before its brackets ».
A CS, BPJEPS or DEUST with no national sheet keeps its own rule (`cs_sans_fiche`, `bpjeps_sans_fiche`, `deust_sans_fiche`), so its
page shows the jobs card « L'Onisep ne publie pas de fiche pour ce diplôme », like a BTS without a sheet (owner, 2026-11-20: kept).

**Neighbour formations (owner, 2026-11-20; model 2027.6-f).** A formation with no outlets of its own that leads DIRECTLY to a
scored one borrows its block (`robustesse_formation.neighbours`), one explicit rule each (`NEIGHBOUR_RULES`), validated by the owner:
a Cursus Master en Ingénierie takes the block of the licence of the same mention at the same establishment (same UAI; 59 of the 70
CMI), the « mise à niveau » hôtellerie-restauration year takes the BTS Management en hôtellerie restauration's (every one of the 82
shares one block; 57 formations). Every neighbour must be scored and identical; the confidence is multiplied by 0.8 (below 0.4 =
« données insuffisantes »); no filière repère; the national repère is PLACED among the SIES formations' own scores, never added to
them; `voisine` names the neighbour. The formation card opens with « Repère emprunté à la formation voisine … » (a link to it for a
CMI), L'essentiel and the search card say it. Literary CPGE and ENS D1/D2 prépas were proposed and left out (weak links). 116
formations; 1,745 formations of the search page still have no score. Red team RF15 (crafted, real re-derivation, order, page; 5 mutants).

**No score on purpose, said (owner, 2026-11-20).** The 77 bachelors of engineering schools (« Formation Bac + 3 / 4 »,
grade de licence; 59 in fee-charging private schools) have no Onisep jobs: Onisep publishes six « bachelor en sciences et
ingénierie » sheets, school-specific (cybersécurité, IA, agro) with one to four jobs, and none carries the exact title of a SIES
bachelor (32 of the 77 labels name a specialty at all). Every scored engineering diploma (508, « Formation d'ingénieur Bac + 5 »)
shares ONE family block (66.8), and a bachelor is another diploma whose route to the engineering cycle is not automatic: it borrows
nothing. `robustesse_formation.absent` (one rule per case, `ABSENT_RULES`, no warehouse change) sends `{"absent": rule}` in place of
the block, and the formation card and L'essentiel say why (« Onisep ne publie pas les métiers de ce bachelor »), never a figure; an
unknown reason reads « pas d'estimation ». Only « Formation Bac + 3 » and « + 4 » are bachelors (a « Bac + 5 » is not: review).
A borrowed block keeps its later studies (a CMI's licence scored through its masters still says « après un master »), and the
notice names the neighbour and gives the reason in two sentences (<= 30 words with a long label). Red team RF16 (crafted rule,
real: the rule names only unscored formations; 7 mutants), RF15.

**Apprenticeship offers read through their RNCP certification (owner, 2026-11-20; model 2027.7-f).** The 476 cartographie offers
« FP - … » left without a block are titres professionnels of the Ministère du Travail and private RNCP certifications (Onisep
publishes 91 titre professionnel sheets and none for the private ones). `robustesse_formation.cert_blocks` reads such an offer
through the RNCP fiche of the SAME title in the France Compétences export (`cert_title`: the closed prefix « FP - », then « Titre
professionnel - » / « Formation professionnelle - », brackets and level dropped; `cert_key` = format only, never fuzzy), only when
EVERY ACTIVE fiche of that title carries the SAME ROME codes (`cert_fiches`): 20 titles have several certifiers with other codes
(« Gestionnaire de paie »: four) and get no figure, an expired fiche alone neither. Its jobs are the Onisep jobs of those ROME codes
(`core.onisep_metier_rome`): method « certification », observed links x 0.5 like a family route (a ROME sheet groups more jobs than
a diploma's own list), skills from the fiche's ROME codes, no filière repère, the national repère PLACED among the SIES formations'
own scores (never added), `certification` = the fiches, codes and title; the fiche is linked only when the title has one. Read
after the offers' own Onisep sheets. The search card says « Métiers lus par les codes de la certification du même intitulé (France
Compétences) : lien moins sûr ». 296 offers (281 with a score). Red team RF17 (crafted titles, ambiguity, expired fiches, real
re-derivation with its own title reading, order, card; 7 mutants, RF8 104/104).

**Jobs without data: codes by analogy (owner-confirmed, 2026-11-20).** The five jobs behind most of the 328 have no ROME
code at Onisep and no exact title in the Dares tables or the ROME appellations; their own ROME 4.0 sheets (F1114, H1224…) are new
ones the Dares tables do not link to FAP or ISCO yet. The owner confirmed the nearest linked sheet for all five
(`nomenclatures.TITLE_LINK_OVERRIDES`, method « analogie », the reason printed on the job page): technicien/ne en traitement des
matériaux → H3402 + H3403 (an override may now carry several codes, `override_codes`), technicien/ne de recherche en biologie →
H1210, technicien/ne prototypiste en agroéquipement → H1210, microtechnicien/ne → H1209, conseiller/ère énergie → F1103 (« Contrôle et diagnostic technique du bâtiment », where
France Travail files « diagnostiqueur performance énergétique bâtiment »; the owner asked for the nearest sheet). One more after the national titles linked new BTS: chargé/e de post-production → L1302 (France
Travail's « chargé de postproduction », written without the hyphen). Technicien/ne plasturgiste and régleur/euse plasturgie
keep their own Onisep code H3202 (the Onisep code always wins), which has a FAP family but no ISCO code in the tables: no score. Red team N8 checks every override as written,
several codes included; N7 seeds « several override codes cut to the first » on real data.

## Robustesse 2035: five levels instead of the score (owner, 2026-11-22, model 2027.8-f)

> Superseded for the formations' screens by pre-registration v62 (last section of this file): the five levels stay stored, no formation screen shows them.

Parents and students read the score « 66,8 / 100 » and the « top 20 % » repères with difficulty. The owner asked for a simpler
scale.

- **Why not a 0-100 from the lowest to the highest formation.** On 2026-11-22 the scores went from 40.4 to 73.1, most of them
  between 48 and 67. A min-max scale would turn 1 raw point into 3 shown points, amplifying gaps the model does not measure.
  It would also move every formation whenever one extreme changes.
- **Five levels among the Parcoursup formations.** The levels are read on the national basis, the terms every formation has
  (its jobs and their diversity):
  - « Très robuste »: the best 10 %;
  - « Robuste »: the next 20 %;
  - « Dans la moyenne »: the 40 % in the middle;
  - « Plus exposée »: the next 20 %;
  - « Très exposée »: the last 10 %.
- **How a formation is placed.** Each of the three scenarios places the formation among that scenario's own scores. Ties never
  count as above or below, as for the repères. The reference holds the formations' OWN blocks only: an inherited, borrowed,
  offer or certification block is placed, never counted (13 176 formations).
- **When the scenarios disagree.** This happens for 14.2 % of the formations, almost always on two neighbouring levels (14
  formations over three). The page then says « Entre « robuste » et « dans la moyenne » » and fills both cells of the gauge.
- **What the pages show.**
  - L'essentiel's tile, the search card and Mes vœux show the level in words with a five-cell gauge (« exposée » to
    « robuste »; the word is always written).
  - The formation's job tab leads with the level and its reference count.
  - The score and both earlier repères (filière, all formations) stay in « Détail du calcul ».
  - The search filter « Robustesse 2035 » has the five levels; a formation between two is kept by either. The filière filter
    stays.
- **Wiring.**
  - Code: `robustesse_formation.ECHELLE`, `ECHELLE_PARTS`, `niveau5`, `with_echelle` (after every block exists); per-scenario
    `nationaux` in each block.
  - Payload: `compact()["echelle"]`, a code listed under each of its levels.
  - Page: `echelleWords` / `echelleJauge`.
  - Method page (`/robustesse`): the levels read from the constants and the changelog entry 2027.8-f.
- **Red team.**
  - RF18 re-derives every stored level with its own oracle, on a crafted set and on the real blocks. It also checks that
    borrowed blocks stay out of the reference, that no level is shown without a score, and that no level is read among too
    few formations.
  - RF5, RF9, RF11, RF12 and RF13 check the pages; RF8 adds the new mutants.

## Robustesse 2035: the LIFT index as a third control, young people's hiring, recent studies (owner, 2026-11-28; model 2027.3 / 2027.9-f)

The owner uploaded `data/sources/ia-metiers.zip` (the LIFT open data of HEC Paris, « Métiers exposés à l'IA générative »,
CC BY 4.0 according to the pack's README, with the pack author's derived tables and a register of recent studies) and
`VEILLE_IA_METIERS.md`. Four uses, none of which moves a score:

1. **A third rank control of the OIT exposure.** The LIFT index is per ROME 4.0 sheet (1,584 sheets, scored by an AI model,
   salaried workers only, April 2026 capabilities); the OIT one per ISCO code. The common unit is the JOB: each job's sheets
   (sprint 13's `codes`, name-linked ones included) give its mean LIFT centile; the OIT exposure and that centile are RANKED among
   the jobs having both (ties averaged); a gap above 15 points lowers the agreement like the OECD and AEI usage controls (floor
   0.5, so it never hides a score alone) and the confidence is recomputed (`robustesse.apply_lift`, a second pass before the
   repères). On the 2026-11-28 build: 973 jobs with LIFT rows, 956 ranked, Spearman OIT / LIFT 0.67, 429 jobs more than 15 points
   apart, 71 agreements lowered; 25 jobs and 864 formations move from « haute » to « moyenne » confidence; no score, repère or
   five-level placement moves.
2. **Young people's CDI hiring, a plain fact.** (Replaced on the job page on 28 December 2026 by the job's reviewed profession: see
   « The hiring figure of a job page is the job's own profession ». What follows is what the warehouse still stores.) For each sheet, its main Insee profession (largest share of employees, ties
   kept), read through its PCS 2003 code then its PCS 2020 codes, directly or through the professions file's grouped row; the
   Dares series published by the LIFT, latest month (March 2026), change since November 2022, by age (21-29, 30-49, 50+). The job
   card says it before « Détail du calcul » (a range when the job's sheets lead to several professions, « ce n'est pas un effet
   prouvé de l'IA »), each profession's three ages inside it. 781 jobs have a youth trend. The raw files are recognised by their
   EXACT columns; the pack's derived tables are never read as raw ones and serve as the red team's oracle (1,584 / 1,584 sheets
   equal).
3. **« Détail du calcul »** prints both places (OIT and LIFT) and the index's limits: notes given by an AI model, not by experts;
   capabilities of April 2026; salaried workers only.
4. **The method page** (`/robustesse`) now says « trois contrôles », explains the youth hiring line, and adds « Ce que disent les
   études récentes »: four sentences of synthesis in our words, then the register's dated rows (26 of 29, https links only, every
   string escaped), stored at build in `rapport_textes.duckdb` (`r35_etudes`; `data/sources` is out of the Vercel bundle) and read
   by `robustesse.etudes()`.

Source register: `lift_ia_metiers` is now `en_ligne` (feeds `robustesse_2035`, licence « CC BY 4.0 (selon le README du dépôt
LIFT) », the tracker's URL; its site is not reachable from the sandbox, so the licence is the README's). Red team RB13
(`redteam_robustesse.py`: own reading of a crafted pack with decoy derived tables, ranks among the jobs, agreement and
confidence, page and method page escaped; real: the pack's derived table as oracle, stored ranks re-derived), 67/67 mutants;
RB7 now expects the lower of its own agreement and the stored LIFT one; RF10's changelog mutant follows the new version.

The question left to the owner, mixing the LIFT index INTO the exposure, was simulated apart (not shipped).

## Robustesse 2035: LIFT checked against young people's hiring, on the method page (owner, 2026-11-29)

The owner's question after the simulation: does mixing LIFT into the exposure follow the facts better? `robustesse.lift_validation`
answers it at every build (beside the warehouse, `r35_validation`), per Insee PROFESSION (the hiring series are per profession; jobs
sharing one would count twice): the mean OIT exposure and the mean LIFT centile of the ROME sheets whose main profession it is, against
its CDI hiring trend of the 21-29 (Dares via LIFT, latest month vs November 2022), and against the young minus the 30-49; the mix of
the simulation (LIFT rank mapped onto the OIT distribution, half and half); the medians of the most and least exposed fifths; the 95 %
interval of LIFT minus OIT by resampling the professions (fixed seed). On the 2026-11-28 warehouse: 115 professions, rank correlation
with young hiring −0.34 (OIT), −0.36 (LIFT), −0.37 (mix), LIFT minus OIT in [−0.13 ; 0.10]; the most exposed fifth lost 27 % of its
young hirings against 14 % for the least exposed, and 28 % against 12 % for the 30-49: against the young minus the 30-49 both measures
are at 0. The owner's decision (2026-11-29): LIFT stays a control, never in the score. The method page prints the stored figures under
« Notre vérification avec les embauches », each sentence chosen by the figures (same link / one clearer; the mix better or not; all
ages or the young first), with its limits. Red team RB14 (own recomputation on crafted professions, three page scenarios, real
stored = recomputed), 79/79 mutants.

## Robustesse 2035: why there is no level, said on the card (owner, 2026-11-29)

1,285 visible formations have no robustesse level. The owner asked why, then chose, after a measurement, to SAY the reason rather than
change the computation. The measurement (on copies of the committed databases): 74 jobs are « données insuffisantes » only because
the two demand sources disagree (Cedefop and « Les métiers en 2030 » more than 30 points apart on 100). A floor of 0.5 on that agreement
would give 258 visible formations a level and move 2,266 already-leveled ones; a level per source would give the 258 a range, never a
single level (EJE: « très exposée » by Cedefop, « plus exposée » by Métiers 2030), and move 4,200; the same rule for every job, 11,300.

Now every block without a level carries `manque`, by fixed rules read on its own figures, never a figure and never a level borrowed:
- a job (`robustesse.manque`, in this order): no AI exposure measure (`ia_inconnue`, 168 jobs), no demand source, the two demand sources
  disagree (`demande_desaccord`, 74 jobs), else its lowest confidence component under 0.4;
- a formation (`robustesse_formation.manque`): when none of its jobs has a level, their own reasons (one shared by all, else « plusieurs »
  with the count of each); else its lowest confidence component under 0.4, in a fixed order; a borrowed block pushed under 0.4 by the
  neighbour's link says « lien trop indirect ». On the rebuilt copy: 182 formations « demande_desaccord », 36 « ia_inconnue », 4 indirect
  links, 1 too few estimated jobs. No block, score, scenario or level changes (checked block by block).

The page says it after « données insuffisantes » (`ROB_MANQUE`, `robManque`): L'essentiel's tile, the formation card (« Pour les métiers
de cette formation, les deux sources sur l'emploi de demain se contredisent. Ce sont le Cedefop, une agence européenne, et « Les métiers
en 2030 », de France Stratégie et de la Dares. Nous préférons ne pas donner de niveau. »), the job page's tile and card, the search card
(`manque` in the lists' payload, `/api/reconnaissance`) and Mes vœux. An unknown key keeps « données insuffisantes » alone. Formations
with no block at all (FCIL, literary CPGE, titres professionnels without a usable fiche…) are unchanged. Red teams RB15 and RF19 (own
readings on crafted jobs and formations, the payload, every page renderer, escaped, sentences under 30 words; real: every unscored block
has a known reason, none for a scored one), with their mutants.

## Robustesse 2035: the Dares observed employment settles the two demand sources (owner, 2026-12-09, model 2027.4 / 2027.10-f)

74 jobs had no level because Cedefop and « Les métiers en 2030 » disagree (agreement under 0.4). The owner chose to settle them with
the employment the Dares OBSERVED, for these jobs only, with a degraded confidence said on every page.

- **Rule** (`robustesse.arbitrages`, run at build before LIFT): the job's FAP-2021 families (every family of its ROME codes, every
  qualification), their summed employment from the Dares series (read only through `robustesse_t1.portraits`), growth = mean of the
  three latest years / mean of the same three years ten years earlier (2012-2014 → 2022-2024 today). The growth, the Cedefop term and
  the Métiers 2030 term are RANKED (0-1, ties averaged) among the jobs having all three; the source whose rank is nearer the observed
  one by at least 0.10 is kept with BMO, the other left out of the demand (S3 too when Cedefop is kept); the demand agreement is set to
  0.4 and the confidence reads « réduite ». No family, no series, or a margin under 0.10: « données insuffisantes » as before.
- **Measured on the warehouse of this PR (with the 59 owner-checked links below):** 76 jobs disagree, 72 settled (25 keep Cedefop,
  47 Métiers 2030), 4 stay without a level (margin under 0.10); 1,010 of 1,124 jobs leveled (882 before this PR). The families are
  the 228-level parents of the ROME codes' 341-level families (`fap228`, Codex): reading the 341 codes left out families such as
  « R4X90b ». Latest campaign: 13,394 of 14,252 formations leveled; every EFTS (the DE Éducateur de jeunes enfants is now settled).
- **Said:** the job card (« Confiance réduite. … Nous avons gardé celle du Cedefop, qui va dans le sens de l'emploi observé par la
  Dares : +12 % d'emploi entre 2012-2014 et 2022-2024. L'autre source est écartée. », the left-out row marked « écartée »), the job
  tile (« confiance réduite »), a formation's main jobs (« , confiance réduite ») and the method page (counts measured at build,
  `r35_validation` « arbitrage_dares »: past employment does not predict future employment, it only settles).
- Red team RB16: an independent re-derivation of the window, growth, ranks, margin and choice on crafted jobs; the demand without
  the left-out source; « réduite » only for a shown arbitrated job; the card, tile and hostile fields; real mode re-reads every
  arbitrated job's growth from the Dares series and its choice from its stored ranks. 13 mutants.

### The 59 jobs linked by their name, checked by the owner (2026-12-09)

`data/sources/Metiers.xlsx` lists the 59 jobs whose Onisep sheet gives no ROME code and that were linked by their NAME; the owner
answered « Oui » on every row, often with the ROME code to use. `nomenclatures.TITLE_LINKS_CHECKED` copies those decisions (method
`nom_verifie`: « retrouvé par le nom … puis vérifié à la main », still « moins sûr », half weight in the observed-links confidence).
Codes = the owner's comment, else the row's proposal. A ROME 4.0 sheet the Dares tables do not link yet (K1722, K1214, K1223, D1248,
M1506, G1213, K2320, K1308, N4108, D1415, B1814, H1237) is replaced by its sheet of attachment (France Travail's `code_rome_parent`),
and the job page says so; « 05M20 » (not a ROME code) is dropped; MET.60's former « homonyme » override gives way to the owner's Oui.
Measured on a copy of the warehouse (Dares rule applied in both runs): 56 more jobs leveled (1,004 of 1,124, 948 before), no job
loses its level; formations: none gains or loses a level, 1,771 of 21,684 leveled change level (the levels are placed among the
scored outlets). Red team N9 re-reads the workbook and compares it with the table (5 mutants); N8 checks the method and its note.

## Robustesse 2035: engineering bachelors and national diplomas through their RNCP fiche (owner, 2026-12-09, model 2027.11-f)

Two ways to give a level to formations that had none, both « moins sûr » and said on the card, the L'essentiel tile and the search card.

**Engineering bachelors** (reverses the 2026-11-20 « no score on purpose »). A bachelor of an engineering school (« Formation Bac + 3 /
4 ») borrows the engineering cycles listed by Parcoursup at the SAME address (UAI), when every one of them is scored and identical
(`bachelor_cycle_ingenieur` in `robustesse_formation.NEIGHBOUR_RULES`). The page says « si vous y poursuivez : le passage n'est pas
automatique » and « c'est le niveau du cycle ingénieur, pas celui de la spécialité du bachelor ». The confidence value is kept (the cycle's
block already reads the engineering family at half weight: any further cut puts it under the 0.4 floor) and read « réduite »
(`VOISIN_REDUITE`). Measured: every one of the 508 engineering cycles carries the same block (the national engineering family, « Robuste »,
confidence 0.475): no school or specialty figure exists in the sources. 61 of the 77 bachelors borrow it; the 16 whose school lists no
engineering cycle at that address keep « pas d'estimation », with that reason.

**National diplomas through their RNCP fiche.** A SIES formation with no block whose diploma is a national one registered at France
Compétences (`SIES_CERT`: BTS, certificat de spécialisation, BPJEPS, DEJEPS, DEUST, DSP, diplôme d'État sanitaire; one rule per type) reads
the RNCP fiche of the same TYPE (`Abrege_Libelle`) and the same title (`typed_index`; a JEPS by its spécialité and mention, `jeps_key`),
active, all with the same ROME codes, exactly as the apprenticeship offers' titles professionnels (method « certification », x 0.5, no
filière repère, national repère placed among the formations' own scores). The type settles « Métiers de la coiffure » (one active BTS fiche
beside a CAP and a bac pro of the same title). A title whose fiches are all inactive follows France Compétences' own « nouvelle
certification » column (`successors`, `read_rncp` `suivantes`), never a near title: the 54 « Animation-gestion de projets dans le secteur
sportif » CS read « Encadrement secteur sportif option multi-activités physiques ou sportives pour tous », said on the card (« la fiche
RNCP de cet intitulé n'est plus active ») and the search card. FCIL, diplômes d'université / d'établissement, licences, CPGE and
preparatory years are never read this way (no national fiche of their own).

Measured on a copy of the warehouse: 13,555 of the 14,252 formations of the latest campaign have a level (13,394 before): 61 bachelors,
92 « autres formations » (54 CS through a successor, 2 CS, 25 BPJEPS, 2 DEJEPS, 5 DSP, 3 DE technicien de laboratoire médical, 1 DEUST),
8 BTS (7 Métiers de la coiffure, Édition). No other formation changes level (the borrowed and certification blocks are placed, never
counted). With the apprenticeship offers that inherit these diplomas: 21,991 blocks with a level, 21,754 before.

Red team: RF20 (own reading of the types, titles, JEPS keys and successions, crafted + real with the succession re-read from France
Compétences' file), RF15 (bachelor cases and card), RF16 (only bachelors without a cycle say why), RF17 (offers only), RF9 (payload keys
`ingenieur`, `succession`); 17 more mutants in RF8.

## Robustesse 2035: CUPGE and preparations for teaching borrow a level (owner, 2026-12-17, pre-registration 59, model 2027.12-f)

> Superseded for the formations' screens by pre-registration v62 (last section of this file): these formations now say that no tendency is computed, and which jobs were read.

Two more neighbour rules in `robustesse_formation.NEIGHBOUR_RULES`, both « moins sûr », said on the card, the L'essentiel tile and the
search card. The confidence value of the borrowed block is KEPT and read « réduite » (`VOISIN_REDUITE`): the usual x 0.8 cut puts both
under the 0.4 floor (0.475 → 0.38 for the CPGE, 0.40 → 0.32 for the teacher's job), and the page would show nothing.

- **`cupge_cpge`**: a CUPGE « Sciences, technologie, santé » without a level borrows the scientific CPGE of its discipline, read in its
  title (`cupge_cpge`, whole words: vie / agro / véto → BCPST; informatique → MP2I; chimie → PCSI; « sciences pour l'ingénieur » → PTSI;
  else MPSI), when every CPGE of that filière carries the same scored block. Measured: 20 CUPGE (of 23 « CUPGE - Sciences »), all get
  « parmi les plus robustes », confidence 0.475 réduite; Vannes (36350) reads MP2I. Pre-registration 59 says 15: its listing was cut.
- **`pppe_professeur_ecoles`**: a preparation for teaching (title cites professorat / PPPE) without a level gets the block of the jobs of
  ROME K2106 (`PPPE_ROME`, `pppe_blocks`, run after the jobs are read and before the national diplomas' fiches). Measured: 4 formations
  (36321, 39949, 45906, 48012), confidence 0.40 réduite. The other preparations keep their licence's level.

They replace section 6 of pre-registration 57 (CUPGE → its three licences; PPPE → the teacher's job with the x 0.8 cut): measured on the
real data, those gave a level to nobody, and they were never published. The 2035 projection does not move (CPGE and preparations stay
« sans sortie » there). Red team RF15 (crafted CUPGE and PPPE cases, 9 more mutants).

## Robustesse 2035: diagnostics and stability of the current model (remodel phase 1, owner, 2026-12-06)

The owner launched the remodel of Robustesse 2035 from its specification. Phase 1 measures the model published today (2027.3 /
2027.9-f) before anything changes; it is SHADOW: nothing a student reads changes, only the method page (`/robustesse`) prints it.

- `robustesse_diagnostics.py`, run at build right after `robustesse_formation.build` (which hands over each own block's outlet
  weights, `trace=`), stores one block `r35_diagnostic` beside the warehouse (key `robustesse_rm1`).
- **Reproduction first:** a vectorised copy of the model must give back every stored score within 0.15 point (measured: 0.054 for
  jobs, 0.086 for formations); otherwise no perturbation is read.
- **Diagnostics 1.8** with thresholds fixed in the pre-registration: redundancy of Cedefop and « Les métiers en 2030 » per FAP family
  (Spearman 0.25, alert > 0.8), first principal component of the three demand terms (48 %, alert > 70 %), effective weights against
  nominal ones (alert above 10 points: formations' jobs term 63 % of the variance for 80 % nominal, diversity 37 % for 20 %), diversity
  vs transferable skills (−0.25), insertion's effect (mean gap 1.06 points, narrowest class 3.0).
- **Stability T3:** 5,000 draws, seed 2027: Dirichlet weights (coefficient of variation 25 % on the largest weight) per stage and all
  together, one source removed at a time, the OIT exposure replaced by the OECD's or LIFT's rank (the job's own index value, ranked with ties over the tested jobs), three other normalisations, a drawn
  ISCO code per job. The reference is the published scores (rounded to 0.1) and every perturbed score is rounded the same way at
  each stage before its level, so the test measures the levels students actually read. The specification's bar (≥ 90 % same class, ≤ 1 % two classes away) is NOT met: with every weight drawn, 60 % of
  formations and 70 % of jobs keep their level (the published levels give back 99.95 % of formations and every job unperturbed). Said as measured, never typed.
- **Lighter META:** the source register the glossary lists is served by `/api/sources` (no parameter, public cache), no longer inside
  `/api/meta`, which every page loads: the phone's search list went from 9.04 s to 8.74 s (VT6 budget 9 s).
- `docs/robustesse/preenregistrement-v0.md` fixes, before any estimation, the estimands, tests T1-T4, competitors, freeze and
  withdrawal rules and the six owner decisions still open; its SHA-256 is printed on the method page (`PREENREGISTREMENT`): a new
  version is added with its own digest, never edited in place.
- `docs/robustesse/preenregistrement-v1.md` (owner, 2026-12-06: public data only, no CASD) replaces point by point the estimands
  that need individual data (E1a, E1b, E2, E3) and tests T1 (origin 2015 only) and T2: a triple difference on the LIFT pack's CDI hires
  per profession x age x month, declared as partly seen (the method page's November check), with the 12 months the LIFT publishes after
  the deposit as the only confirmatory test. Red team DG7 checks every digest and what a later version must restate.
- `docs/robustesse/preenregistrement-v2.md` (owner, 2026-12-07) records the answers to the six open decisions: the level stays the
  answer, InserSup's published stable-employment rate goes in its « i » tooltip (a past population, never a chance); the OECD index
  stays OUT of the exposure (rank correlation −0.07 with the OIT) and a control; LIFT, Eloundou and Felten agree with the OIT and
  WIDEN its interval instead of entering the point; five levels by ELECTRE Tri-B with four boundary profiles frozen at the reference
  model's 10/30/70/90th percentiles (q, p = 5 % / 15 % of b4 − b1, λ = 0.70, no veto; pessimistic and optimistic rules give
  « Entre X et Y »); an interval replaces « données insuffisantes »; no entry profiles (InserSup publishes no bac of origin);
  the new model runs in SHADOW until T1-p and T3 pass.
- The method page also prints the exact formula, every weight and bound read from the constants (`formule_html`).

- **Module 3.1 start: five measures of exposure to AI, compared** (`robustesse_indices.py`, `r35_indices`). The OIT exposure (the one
  the score reads), the OECD capability gap, Eloundou et al.'s GPT-4 β (« GPTs are GPTs », the authors' file, MIT,
  `data/sources/eloundou_gpts_occ_level.csv`), Felten-Raj-Seamans' AIOE (centred and reduced: ranks only) and LIFT's index per ROME
  sheet, each on ISCO-08 4-digit groups through the official tables only, a group taking the mean of its linked occupations or sheets.
  On the 381 groups the site's jobs reach (367 covered by all five): OIT, Eloundou and Felten agree (Spearman 0.84-0.90), LIFT follows
  (0.59-0.74), the OECD index goes its own way (−0.34 to 0.19); GPT-4 and the human raters agree (0.93). The method page prints the
  pairs, sentences driven by fixed thresholds (≥ 0.7 agree, < 0.3 contradict). Nothing enters the score.
- `docs/robustesse/inventaire-t1.md`: the vintage forecasts and outcome series a backtest T1 could use (origins 2007, 2012, 2015).

Red team `scripts/redteam_diagnostics.py` (DG1-DG13: wiring and shadow, reproduction, independent statistics, each diagnostic on a
crafted warehouse, stability tallies, the page's sentences follow the figures, the digest, real data, the five indices' wiring,
statistics, reading and page, 32 seeded bugs).

## Robustesse 2035: rule 3.8 of the specification, in shadow (pre-registration v3, owner, 2026-12-07)

The owner asked to follow the specification (« cahier des charges ») as closely as public data allow. Pre-registration v3 (frozen,
digest on the method page) writes its rule 3.8; `robustesse_regle38.py` (version rm3) computes it at build, after
`robustesse_formation.build` (its outlets) and `poursuite.build`, and stores it beside the warehouse: `r38_ombre` (the page's figures,
3 KB) and `r38_detail` (every formation's draws, components and outlets, zlib, 0.6 MB, for the red team). **Nothing a student reads
changes**: the levels stay those of 2027.9-f; only the method page prints the section « La prochaine règle de classement, calculée en
ombre ».

- **Three criteria per formation of the latest campaign, judged for its entrants.** C1 (0.50) stable employment at 30 months = Σ
  P(exit) × E(exit), E a share of the LEAVERS (InserSup: salaried-in-France rate × stable share among them; Céreq: employment rate ×
  open-ended share); licence = success (SIES) × (master continuation × the university's masters weighted by MonMaster admits +
  the rest × the university's licence générale) + failure × the Céreq exit at bac level of the admits' routes; BUT likewise with its
  continuations; BTS = first-year dropout drawn in [0, 50 %] + Inserjeunes continuation and 12-month employment × the Céreq BTS share.
  C2 (0.25) share above the national median salary of the exit level (bac + 3: 1,799.67 €, bac + 5: 2,427.56 €; InserSup quartiles,
  uniform between bounds), withdrawn for BTS and BUT (weights 0.50 / 0.50 since pre-registration v6; v3 gave 2/3, 1/3). C3 (0.25) optionality: the Métiers 2030 families reachable
  through the ROME 4.0 mobility (regulated sheets and the job's own families out) × their employment share × their relative Insee
  private FTE salary; a formation = its outlets' O weighted as the published model weighs them.
- **Five levels by ELECTRE Tri-B**, pessimistic, λ 0.67, profiles = P10/30/70/90 of the base formations (own figures of the 2019-2021
  classes) per exit level, FROZEN in value (`PROFILS_GELES`, SHA-256 `PROFILS_EMPREINTE`); q 2 points (2 % of b4 − b1 for C3), veto =
  the gap to the profile below, p = min(2q, v/2); floor at « Dans la moyenne » when C2 or C3 is under b1 in more than half the draws.
- **Probabilised class**: 10,000 draws (seed 2027) of every component without an own figure (national ± 15 points) or with a published
  range; a class alone from 70 %, else « Entre X et Y »; sensitivity 60/70/80 %, ordered pairs (90 %), correlations, stability T3
  (Dirichlet weights, CV 25 %, and each criterion removed), the cross-table with today's levels.
- **Measured on 2026-12-07**: 5,335 of 14,252 formations get a class (the others: no published insertion for their type, not linked
  with certainty, Inserjeunes masked, national figures only, or a BTS published in several Inserjeunes rows); 69 % are « Entre »; the
  floor lowers 78; the nominal class is the most probable one (a tie to the higher class); T3 reads the most probable class under
  each of 5,000 weight draws on 500 common draws of the formation's own figures: 83.1 % keep the reference's class (criterion: 90 %)
  and 2.1 % move by two classes or more (criterion: 1 %): **the rule does not pass T3 yet**, said on the page. Inserjeunes publishes
  only « cumul 2023-2024 »: the BTS profiles come from that vintage (gap `bts_base_millesime`, printed). The sensitivity to
  ± 25 points (v3 4.1, Codex): the same frozen profiles with the national components drawn ± 25 instead of ± 15
  (`largeur_sens`, stored as `sensibilite_largeur`, each formation's `dist_large` in the detail), printed on the method page.
  Measured: every classed formation has at least one national component (the Céreq exits); at ± 25 points 86.4 % keep their
  most probable class, 11.0 % move by two classes or more, and « Entre » rises from 69.3 % to 72.8 %.
- Every place where public data cannot follow v3 to the letter is listed (`ECARTS`) and printed. Sobol, the transition variant and the
  geometric control are not computed yet (said).

Red team `scripts/redteam_regle38.py` (RG1-RG16: wiring and shadow, constants = the deposited text, salary shares, thresholds,
a scalar ELECTRE, the probabilised class, the criteria by hand, the frozen digest, ordered pairs by brute force, end to end with an
own Monte-Carlo, optionality on a crafted ROME export, the method page, real data re-derived formation by formation, T3 re-derived
with its own scalar loop (weights, common draws, removal, floor), 34 seeded bugs).
It found that 727 Inserjeunes rows share their (source, UAI, label) key with another row (two diploma codes): such a BTS gets no
figure, never one of its rows.

### Pre-registration v6: weights without a salary, and a T3 to redo (owner, 2026-12-09)

The stability test T3 failed (81.5 % of formations at the same level, 2.07 % two levels or more). For BTS and BUT, which have no
published salary, v3's weights 2/3 and 1/3 put criterion 1 alone 0.003 under λ (0.67): the slightest weight draw turned the class.
`docs/robustesse/preenregistrement-v6.md` (frozen, digest on the method page) sets them to 0.50 / 0.50 (`W_SANS_C2`, version rm6;
v4's readings reuse it). Measured on the data already seen: 91.8 % at the same level, 2.02 % two levels or more (the two-level
jumps still fail: licences whose two most probable classes are not adjacent; the owner kept that as it is). This measure is
EXPLORATORY: the weights were changed after seeing a result. The confirmatory T3 runs on the first warehouse with newer insertion
data (an Inserjeunes vintage ending after 2024, or an InserSup class after 2024; missing or older data stay exploratory:
`t3_statut`), with seed 2028 (`SEED_T3_CONF`). Both measures are stored and printed, confirmatory first; a later build keeps the
exploratory measure and the first confirmatory one from the previous stored block (`t3_blocs`). Nothing a student reads changes. Red team RG2 (v6 values), RG12, RG16.

### Module 3.1: one common AI exposure from the five indices (pre-registration v7, owner, 2026-12-09)

The specification asks for ONE AI exposure drawn from several measures. `robustesse_facteur.py` (version rm7-f) fits v3 section 3's
one-factor model on the site's ISCO-08 groups having at least two of the five indices: each continuous index (OECD, Eloundou GPT-4
β, Felten AIOE, LIFT) as rank normal scores, the OIT's published gradient as an ordered probit on its six classes, one shared error
for the three indices rated by a language model (OIT, Eloundou, LIFT). `docs/robustesse/preenregistrement-v7.md` (frozen, digest on
the method page) fixed every computation choice before the real estimate: Gauss-Hermite 40 x 40, BFGS with the exact gradient,
200 resamples (seed 2027), loadings with their 5-95 % interval, and the exact reading of the acceptance criterion (each index left
out, its own equation re-estimated on the reduced model, its value predicted from the others, 70-90 % of groups covered by the
10-90 % predictive band; 79-80 % on data simulated from the model itself).

- **Computed once, outside the build.** The estimation takes about an hour on four processors (2,200 re-fits).
  `scripts/facteur_calcul.py` runs it (checkpoints, resumable) and writes `docs/robustesse/facteur-resultat.json` with the digest
  of its inputs. The build NEVER estimates: it stores that result in `r35_facteur` only when the digest matches the warehouse's
  inputs; otherwise the method page says « à refaire » and prints no figure. The file is in the data workflow's fingerprint.
- **Result (9 December 2026, 380 groups):** accepted. Each index is recovered by the others for 81-84 % of groups (OIT 82.6 %,
  OECD 81.2 %, Eloundou 81.4 %, Felten 83.9 %, LIFT 82.7 %). Loadings: OIT 1.32, Felten 0.96, Eloundou 0.83, LIFT 0.52, OECD
  −0.26 (90 % interval −0.37 to −0.11): the OECD index goes the other way, said on the page. Shared language-model error γ 0.48.
- SHADOW: only the method page reads it; no level a student reads changes. The per-group exposure (mean and 80 % interval) is
  stored for later use (v3's a and u are not computed).

Red team `scripts/redteam_facteur.py` (FA1-FA11): wiring and the build that never estimates, v7's values, rank scores, the
likelihood and its gradient against an own scalar loop (own Golub-Welsch nodes), a maximum and its signs, recovery on simulated
data, the coverage rules by hand, the page's sentences, real data (digest, likelihood re-derived at the stored parameters), the
build's three cases, 21 seeded bugs.

### Pre-registration v8: passerelles, inflow of graduates, simulations by groups (owner, 2026-12-10)

Three parts of the specification the model lacked, all in SHADOW (`robustesse_v8.py`, version rm8, built after v4's block;
`r8_ombre` / `r8_detail` beside the warehouse, read by the method page only). `docs/robustesse/preenregistrement-v8.md` (frozen,
digest on the method page) fixed every rule, threshold and seed first.

- **Passerelles (3.4).** Distance between two ROME sheets = 1 − Jaccard of their « Principale » skill items. Validity first: the
  AUC of the distance, France Travail's « mobilités » links against as many random unlinked pairs (seed 2027), must reach 0.70.
  Measured: **0.84, passed**; the scale s = median distance of the links (0.94). O_d = Σ over the other sheets of their weight ×
  exp(−D / s), regulated professions never a destination. Rank correlation with rule 3.8's criterion 3: 0.04 (jobs), 0.00
  (formations): the two read different things, said.
- **Inflow of graduates (3.5).** Admits × outlet weights, shared equally over the FAP-87 families of each job, divided by the yearly
  openings of Métiers 2030 (postes 2019-2030 / 11); only the rank centile is kept. Validity: Spearman with Métiers 2030's young
  entrants ≥ 0.30. Measured: **0.45 on 70 families, passed**; 96 % of the 660,752 admits of 2025 reached.
- **Simulations (3.7).** Sobol indices by GROUP on the published model (central scenario): technology (t · (S1 − S2)), macro
  (u · (S3 − S2)), measurement (ISCO code draws + Dirichlet outlet weights, CV 25 %), structure (Dirichlet model weights + exposure
  index OIT / OECD / LIFT). Demography and candidates' behaviour stay EMPTY (no public data), said. Saltelli 2010 first order +
  Jansen total, 2,000 base points (12,000 evaluations), seed 2027, convergence on the first 1,000. Then 10,000 joint draws: a level
  alone from 70 %, else « Entre X et Y ». **Measured: structure dominates (median total effect 0.95); 99.9 % of formations depend on
  the method; 8 % keep one level, 92 % fall between two.**
- **One departure from the frozen text, disclosed on the page:** the first-order index is computed on outputs centred on their mean
  (as SALib does). Decided after a first full run whose uncentred first order was too noisy; the index measures the same thing.

Red team `scripts/redteam_v8.py` (HT1-HT11): wiring (no other module or page reads the block), v8's constants and digest, own
Jaccard / AUC / pairs, passerelles and inflow re-derived, Sobol estimators on functions with known indices (unbiased over seeds),
the chain against an own scalar computation, the class reading, the page's sentences, real data, 28 seeded bugs.

### Pre-registration v4: classifying the formations with no own figure (owner, 2026-12-07)

8,917 formations get no class from rule 3.8. Each of the owner's three decisions has its own route. `docs/robustesse/preenregistrement-v4.md`
(frozen, its SHA-256 in `methode_robustesse.PREENREGISTREMENT`, red team DG7) fixes every rule and threshold BEFORE either test is
computed. Each formation is read in this order, and never twice:

1. **Own figure.** The figure of version 3.
2. **School (engineering, business).** Its OWN InserSup row:
   - found by the resolved Paysage id, of the type its Parcoursup title's « Bac + N » names;
   - two candidate types = no figure;
   - an engineering school's bachelor never takes the engineer's row;
   - dropout drawn in [0, 50 %] as for a BTS, continuation from the same row;
   - bac + 5 profiles from the school base, frozen before use.
3. **BTS.** The MEDIAN of ≥ 3 classed BTS of the same title:
   - peers from the académie, else the region, else France;
   - each value drawn within ± the P90 of the leave-one-out errors, measured at build;
   - ALWAYS shown « Entre X et Y », labelled « chiffre emprunté aux BTS de même intitulé ».
4. **Outlet jobs.** For any remaining formation:
   - the Dares « Qualité de l'emploi » CDI share and median salary of 2023-2025, per FAP-2021 post, over the job's ROME codes;
   - never the headcounts nor 2003-2005: T1-p's guard;
   - mapped onto each criterion by RANKS among the own-figure formations of the same exit level;
   - « Entre X et Y » only.

Acceptance, frozen:

- The « Entre » label must contain the own class for ≥ 85 % of the held-out formations.
- It must beat the naive label (the two most frequent classes) by ≥ 5 points.
- BTS: leave-one-out at every build. This is a control on data already explored; the confirmatory test is the next Inserjeunes vintage.
- Jobs: 5 folds by title, seed 2027, per exit level and per outlet method (≥ 200 classed formations of that method).
- A failed test means no class by that route, and the method page says so.

Public licences without a B1 discipline are linked only by one owner-validated rule per mention. Nothing a student reads changes.

Module `robustesse_emprunts.py` (version rm4) runs at build right after rule 3.8, with the same outlets. `r4_ombre` (page figures) and
`r4_detail` (zlib detail per formation and per test) live beside the warehouse; only the method page reads them. Red team
`scripts/redteam_emprunts.py` (EM1-EM14: own re-derivations of « Entre », the ranks, the peers, the school types and criteria, the
Dares guard on a crafted workbook, the tests recomputed from their detail on real data, the licence rules (EM15), 34 seeded bugs).

First build (2026-12-07, main's warehouse):

| Route | Formations |
|---|---|
| Own figure (rule 3.8) | 5,335 |
| School, own InserSup row | 300 |
| BTS, borrowed from its peers | 1,723 |
| Through its jobs | 0 |
| Licence linked by an owner-validated rule (added 2026-12-07, below) | 78 |
| **With a shadow level** | **7,436 of 14,252** |

- **BTS control passed.** 1,341 classed BTS have ≥ 3 peers (772 in the académie, 196 in the region, 373 in France). Widths: ± 18.0
  points of continuation, ± 13.7 of stable employment. « Entre X et Y » contains the own class for 87.9 % of them; the naive label for
  51.2 %.
- **Job test failed at every level, so no formation is read through its jobs.** Bac + 2: 79.1 % (naive 31.4 %), under 85 %. Bac + 3:
  79.2 %, under the naive 87.0 %. Bac + 5: 100 % = naive 100 %, no gain (294 schools, all read through one family of jobs).
- **Bac + 5 profiles** come from 286 base schools (promotions 2019-2021). They were frozen in the module with their digest
  (`9812f0b0…`) before any school class was read. Their four criterion-3 thresholds are equal: criterion 3 does not separate the
  schools, and the page says so.
- **Licence rules (owner, 2026-12-07, two rounds).** A public licence without a ministry discipline is linked only by a written
  rule per title (`LICENCE_DISCIPLINE`, dated `LICENCE_DISCIPLINE_VALIDEE`, its source in `LICENCE_SOURCE`). Each rule follows a
  ministry classification. Round 1, the MonMaster master of the SAME title: Tourisme -> économie, Administration publique -> droit,
  Études européennes et internationales -> lettres-langues-SHS, Administration et échanges internationaux -> économie, Sciences
  cognitives -> SHS, Sciences de la vigne et du vin -> sciences, Théologie (catholique, protestante) -> SHS (amends the November choice
  for the robustesse only). Round 2, the licence's OWN row in the ministry's « Principaux diplômes et formations préparés » table
  (licence LMD, rentrée 2024, read by the data workflow into `data/sources/sies_licence_disciplines_2024.json`): MIASHS, sciences
  sanitaires et sociales, sciences et humanités, transition écologique et sociétale, sciences et société -> sciences; sciences,
  enseignement, médiation, pluridisciplinaire, santé et société -> SHS; and the double mentions the ministry files under ONE
  discipline: Économie-Science politique -> droit, Droit-Informatique -> droit, Droit-Sciences et innovation -> sciences,
  STAPS-Sciences pour l'ingénieur -> sciences, Économie-Mathématiques -> économie. Droit-Économie (« pluridisciplinaire droit,
  sciences économiques, AES ») keeps none. Tourisme's own licence row says SHS: the owner kept économie (its master). 78 licences
  gain a shadow level. The formation « Langues, enseignement, médiation en milieu amazonien » and the engineering « Bac + 5 »
  titles have no row and stay without. Red team EM15 checks each round-2 rule against the committed table (own discipline map),
  each round-1 rule against the same-title master on real data, that a double mention has a rule only from the licence's own single
  discipline, and that the method page prints every rule with its source and date.
- **Still without a level: 6,816.** Job test failed for their level 3,640; no exit level (CPGE and other titles without « Bac + N »)
  2,233; no outlet jobs 854; schools without their own figure 77; BTS without peers 10; jobs without a Dares figure 2.

### Backtest T1-p: the era sources, and the outcome kept shut (pre-registration v3, step 3a, 2026-12-08)

T1-p replays the demand model as it could have been computed at the end of 2015, from sources published before then. It then
compares the model with the employment observed afterwards. Version 3, section 7, fixes the order: first deposit the era sources,
then freeze the demand module in a new pre-registration, then simulate the minimum detectable effect on 2004-2015 only, and only
then open T1-p. This step is the deposit. Nothing a student reads changes, and no model is computed.

`suptracker/robustesse_t1.py` (version t1-0) reads each source. `scripts/t1_sources.py` writes it to `data/sources/epoque/`:

| Source (published) | File | What it holds |
| --- | --- | --- |
| « Les métiers en 2022 », France Stratégie and Dares (April 2015), annex Tableau B | `metiers2022_tableau_b.csv`, and the table's pdftotext text `metiers2022_tableau_b.txt` | 83 FAP-2009 families (three published merged: D0Z-D3Z, F0Z-F1Z, F2Z-F3Z; « Autres »), 20 domains and the national row: employment 2022, net creations 1992-2002 and 2002-2012, net creations and posts to fill 2012-2022 under the cible, central and crise scenarios (thousands) |
| Frey and Osborne, « The Future of Employment » (17 September 2013), appendix | `frey_osborne_2013.csv` | 702 SOC 2010 occupations: rank, probability of computerisation, the 70 hand labels |
| Pôle emploi, BMO 2015 survey (fetched by the data workflow's probe from the address data.gouv.fr gives; `data/sources/bmo_donnees_consolidees_2015.zip`) | `bmo2015_metiers.csv` | 199 BMO métiers (FAP-2009 five-character codes), summed over the employment basins: total, difficult and seasonal hiring plans (reweighted values, not masked), 1,739,278 in all |

- **The outcome stays shut.** `portraits()` is the only reader of the Dares employment series (FAP-2021, 2004-2024). It refuses any
  year after 2015 while `EMPREINTE_EDM` (the digest of the published minimum detectable effect) is unset. It also drops the rows of
  later years while it streams the workbook, so they are never kept. No other code names the file.
- **Cedefop 2015** gives no per-occupation figure: its country note shows only the 9 major groups, in charts. The competitor
  « Cedefop seul » therefore cannot be built per family from it. The next pre-registration must say how this is handled.
- **Red team `scripts/redteam_t1.py` (TP1-TP8).**
  - TP1: the guard, on a crafted workbook (2013-2017) and on the real file (years read: 2004-2015, 87 FAP86 families).
  - TP2: no other reader of the employment file.
  - TP3: Tableau B is read a second, independent way, from the PDF by column position (pdfplumber words: 9 right-aligned columns,
    a lone « – » sign belongs to the column on its right). This reading must equal the module's parse and the CSV, and the kept
    text must equal pdftotext's output when poppler is installed.
  - TP4: families add up to their domain and domains to the national row, within the published rounding.
  - TP5: Frey and Osborne read independently: ranks 1-702, probabilities non-decreasing, 70 hand labels.
  - TP6: BMO re-summed independently with pandas; every métier is a code of the Dares FAP-2009 matrix.
  - TP7: every era source dated before the end of 2015.
  - TP8: 13 seeded bugs, all caught.

### Backtest T1-p: the demand module frozen (pre-registration v5, 2026-12-08)

Second step of version 3's order: `docs/robustesse/preenregistrement-v5.md` freezes the demand module BEFORE the minimum detectable
effect is computed and before any year after 2015 is read. Its SHA-256 is on the method page beside versions 0-4 (version 3 named
this step « version 4 »; that number went to the borrowing rules). It freezes:

- **the era sources and crosswalks, each with its SHA-256** (Métiers 2022 Tableau B, Frey and Osborne, BMO 2015, the Dares
  portraits, the bascule matrix, BLS SOC → ISCO, Insee PCS × ISCO, Dares PCS 2020 → FAP86). The bascule probabilities were estimated by
  the Dares on data after 2015: a leak limited to how a family is split, declared, the same for every forecaster;
- **the passages to the 86 FAP86 families** (the portraits' « ENS » total row excluded): sub-code weights x(c) by multiplicative
  non-negative least squares on the 2014-2015 FAP228 employment, W(j, c) = x(c) P(j | c); Frey and Osborne through SOC → ISCO (mean),
  ISCO → PCS 2020 (weighted by PCT, « ns » dropped), PCS → family (Dares probability), never by names;
- **the module**: y = x'θ + domain effect + own error, x = (1, 4 × trend slope since 2004, 4 × Métiers 2022 central growth, Frey and
  Osborne centred, BMO difficult share centred); prior θ ~ N((0, 0.5, 0.5, 0, 0), sd (0.03, 0.3, 0.3, 0.05, 0.05)); fitted on pseudo-
  origins 2009, 2010, 2011 (four-year targets, all before 2016), σ and τ by marginal likelihood on a fixed grid, the posterior covariance
  x 3 for the overlapping windows; a normal predictive law, scaled by h / 4 for another horizon;
- **the competitors**: trend alone, Métiers 2022 alone, the rebuilt reference (the published formula on era inputs, IA = 100 (1 − FO),
  58/42), equal weights; each gets its law by isotonic distributional regression on the same pseudo-origins. « Cedefop seul » cannot be
  built (no per-family figure in 2015) and leaves the success rule, said;
- **the tests**: CRPS gain against each of the four, domain-block bootstrap (10,000 draws, seed 2027), 5th percentile > 0; Spearman
  non-inferiority margin 0.05; 50 % and 80 % coverage not rejected (Bonferroni);
- **the simulation of the minimum detectable effect**: random walk with drift per family, within-domain correlated shocks, 1,000
  repetitions, skill injected by moving the module's mean toward the simulated truth (κ from 0 to 0.60), the effect = the mean gain
  where 80 % of repetitions succeed, the largest over the four competitors; above 15 % or never reached, T1-p is « non concluant ».

What was looked at before (all 2004-2015) is listed in its section 0, including a prototype of the module tried on the 2011
pseudo-origin (RMSE 0.119 vs 0.124 for « zero »): written after, so not a test. Red team TP9: every file the document lists has the
digest it froze; DG7 checks the document's own digest and restated numbers.

**The code** is `suptracker/robustesse_t1p.py` (version t1-1): `donnees` (86 families through `robustesse_t1.portraits`, still shut
after 2015), `entrees`, `module_fit` / `module_loi`, `idr_fit` / `idr_loi`, `scores`, `crps_*`, `gain_test`, `edm`. Before the
deposit, its red team found a reading error: « D0Z-D3Z » is TWO families (D0Z and D3Z, the unqualified workers; D1Z and D2Z have
rows of their own), not a range; fixed, the figures of section 0 are unchanged to the hundredth (said there). `scripts/t1_edm.py`
writes the effect ONCE to `docs/robustesse/edm-t1p.json`; its SHA-256 then goes into `robustesse_t1.EMPREINTE_EDM` in a commit of
its own.

Red team `scripts/redteam_t1p.py` (TQ1-TQ10):
- TQ1: every constant equals the number v5 prints;
- TQ2: the Woodbury / closed-form fit equals a DENSE marginal likelihood at every grid point, its argmax and posterior (crafted
  and real), the design rows and targets re-derived;
- TQ3: the isotonic laws equal an independent min-max formula, monotone in score and threshold, interpolation and horizon rule;
- TQ4: both CRPS formulas equal a numerical integral;
- TQ5: the rebuilt reference re-derived from `robustesse.W_*` and `BOUNDS`;
- TQ6: Frey and Osborne re-derived by pandas merges, Métiers 2022 with an own reading of the merged pairs, NNLS at its fixed
  point (KKT 1.7e-07, R² 0.996);
- TQ7: the bootstrap equals an explicit resampling loop;
- TQ8: the simulated process (drift, sd, within-domain correlation clipped to [0, 0.95], Cholesky) and the power interpolation;
- TQ9: the module names no file and never asks for a year after 2015; the run is reproducible;
- TQ10: the seeded bugs (37), all caught;
- TQ11: the test itself (`essai`, v5 section 5) re-derived on crafted outcomes 2004-2024: CRPS gains and their domain-block
  bootstrap by explicit expanded samples, Spearman of the predicted medians with plain average ranks (a draw whose medians are all
  equal is left out and counted), the 50 % / 80 % coverage and their 97.5 % intervals, AUC (ties one half), Brier, PIT, deciles, the
  success rule (`regle`) and the verdict (« non concluant » whenever the published effect says so);
- TQ12: the method page prints the published files as they are and refuses a verdict that disagrees with the effect; neither it
  nor `robustesse_t1` imports numpy (not in the site's requirements: the verdict is written into the result file).

**The test, written before the outcome is opened.** `robustesse_t1p.essai` fits the module and the four competitors on 2004-2015,
then scores them on h = 4 (2018-2019, the rule), h = 9 (2023-2024) and the Covid years (2020-2021), both published outside the
rule. `scripts/t1_essai.py` runs it ONCE, only when `EMPREINTE_EDM` is the digest of `docs/robustesse/edm-t1p.json`, and writes
`docs/robustesse/t1p-resultat.json` with its verdict; the method page section « Le test sur le passé (T1-p) » reads both files.

**The minimum detectable effect, published (2026-12-08).** One run of `scripts/t1_edm.py` (1,000 repetitions, seed 2027, years
2004-2015 only; within-domain correlation 0.11): trend 11.9 %, Métiers 2022 15.3 %, equal weights 18.2 %, rebuilt reference 18.8 %.
The largest is above 15 %: T1-p is « non concluant » before anything after 2015 is read. Against three competitors the test already
succeeds in 87-95 % of the simulations with NO skill added (the simulated employment follows its trend, which the module reads): the
effect measures their weakness in that world more than the test's power, and the method page says so. The file's SHA-256 is
`robustesse_t1.EMPREINTE_EDM` (its own commit), which opened the years after 2015.

**The test, run once (2026-12-08).** `docs/robustesse/t1p-resultat.json`, verdict « non concluant ». Main horizon (2014-2015 to
2018-2019, 86 families): CRPS gain of the module +11.1 % against the prolonged trend (5th percentile +5.7 %) and +8.2 % against
Métiers 2022 alone (+3.9 %): both beaten; +6.6 % against equal weights (−0.5 %) and +0.9 % against the published formula rebuilt with
the 2015 sources (−7.7 %): not shown. Rank non-inferiority holds against the first two, not the last two. Calibration rejected: 62 %
of the families fall in the 50 % interval (too wide), 86 % in the 80 % one. Published outside the rule: to 2020-2021 the module beats
the trend, Métiers 2022 and equal weights; to 2023-2024 the trend and equal weights. Reading: the demand module adds nothing sure
over the published formula fed with the same era sources; it beats naive forecasts. Red team TQ12 reproduces the file exactly.

### Backtest T1-p at a second origin, 2012 (pre-registration v8 section 4 and v9, exploratory, 2026-12-10)

The same test, replayed from the end of 2012 with the only projection published that year, « Les métiers en 2020 » (CAS and Dares,
March 2012). **Exploratory**: the employment of 2004-2024 was already read for 2015, so it never enters T1-p's rule.

- **Source.** `robustesse_t1.metiers2020` reads the synthesis table of the PDF (82 FAP-2009 families + « Autres » + 20 domains +
  Ensemble, the same codes as Métiers 2022); pre-registration v9 freezes the PDF, its CSV and its text by SHA-256 and changes no rule.
  Red team TP10 (an independent pdfplumber reading, sums, posts = creations + departures) and TP11 (the digests).
- **Module** `robustesse_t1o.py` (t1o-0): x = (1, 4T, 4M), priors (0, 0.5, 0.5) / (0.03, 0.3, 0.3), pseudo-origins 2007 and 2008,
  covariance x 2, h = 4 from 2011-2012 to 2015-2016. No BMO (none national before 2014: the owner's files start in 2015) and no Frey and
  Osborne (2013). The 2012 families reach today's through v5's sub-code weights of 2014-2015 (said on the page).
- **Competitors**: the trend, « Les métiers en 2020 » alone, the reference (its posts-to-fill share normalised like Métiers 2030);
  equal weights would be the reference itself.
- **Pooled.** The origins 2012 and 2015 in ONE domain bootstrap, published apart with no verdict; 2015's per-family scores are rebuilt
  by the frozen code and their means equal the published file (red team TO6).
- **Run once.** `scripts/t1o_edm.py` -> `docs/robustesse/edm-t1o-2012.json` (1,000 simulations on 2004-2012): 11.9 % against the
  trend, 15.4 % against Métiers 2020 alone, 18.1 % against the reference, so « non concluant » before opening (and, with no skill
  added, the test already beats the last two in >= 80 % of simulations). Its digest went into `EMPREINTE_EDM` in its own commit, then
  `scripts/t1o_essai.py` -> `docs/robustesse/t1o-2012-resultat.json`: verdict « non concluant ». Module CRPS gain +6.2 % against the
  trend (5th percentile −0.5 %: not sure), +15.2 % against Métiers 2020 alone (+9.0 %), +14.4 % against the reference (+7.2 %);
  calibration not rejected (55 % in the 50 % interval, 84 % in the 80 %). Pooled 2012 + 2015: +8.6 % against the trend (+4.6 %),
  +12.0 % against the projections alone (+7.9 %), +8.4 % against the reference (+2.4 %).
- **Page**: `methode_robustesse.t1o_html`, read from the two JSON files. Red team `scripts/redteam_t1o.py` (TO1-TO12, 24 seeded bugs).
- **Next**: the tests that use the BMO 2016-2026 (rolling origins 2016-2020; forecasts frozen from 2024 and checked as the Dares
  series grows, the only confirmatory one) need pre-registration v10.

### Tests B and C with the BMO 2016-2026 (pre-registration v10, 2026-12-10)

The owner uploaded every national BMO survey from 2015 to 2026 (`data/sources/epoque/bmo/`). Pre-registration v10 freezes the eleven
2016-2026 files by SHA-256, the reading rules and two tests of v5's demand module.

- **Reading** `robustesse_t1r.bmo`: one row per basin x département x métier summed per métier, an exact repeat counted once; the
  difficult share over the rows where projects AND difficult projects are published (« * » masked from 2018). 2016-2023 codes are
  FAP-2009 sub-codes (spread to the 86 families with v5's NNLS weights of the origin's two years); 2024-2026 codes are FAP-2021, a
  family = the first three characters. National totals 1.83 million projects (2016) to 3.02 million (2022), 2.24 million in 2026.
- **Test B (exploratory)**: five rolling origins 2016-2020, each with « Les métiers en 2022 », its own year's BMO and Frey and Osborne,
  pseudo-origins o - 6 .. o - 4, h = 4; measures pooled in one domain bootstrap (a drawn domain brings its families at every origin),
  each origin and the origins 2018-2019 (no window touching 2020) published apart. The minimum detectable effect (1,000 simulations)
  is published first (`scripts/t1r_edm.py` -> `docs/robustesse/edm-t1r-b.json`, digest in `EMPREINTE_EDM_B` in its own commit),
  then `scripts/t1r_essai.py` runs once.
  Measured (2026-12-10): MDE 20.8 % (> 15 %: « non concluant » before opening; the reference formula, Métiers 2022 and equal weights
  are already beaten by 17-21 % in a simulated world with no skill, the trend by 4 %); result (`t1r-b-resultat.json`, 430 rows): the
  module beats the trend (+10.0 %, p5 +5.1 %) and equal weights (+8.8 %, p5 +3.0 %), not Métiers 2022 (+1.9 %, p5 -2.1 %) nor the
  reference formula (+1.9 %, p5 -3.0 %); calibration accepted (50 % interval 52.6 %, 80 % interval 79.1 %); origins 2018-2019 alone
  give the same reading. Never re-run.
- **Test C (confirmatory)**: the laws at the origin 2024 (« Les métiers en 2030 », BMO 2024, pseudo-origins 2018-2020) for h = 1..4,
  plus the same with BMO 2025 and 2026 (sensitivity, outside the rule), frozen ONCE in `docs/robustesse/t1r-c-previsions-2024.json`
  (`scripts/t1r_previsions.py`, digest in `EMPREINTE_PREVISIONS_C`); no year after 2024 is read. `juge_c` scores them when the Dares
  publishes 2025-2028 (seed 2028, h = 4 principal, under 80 % comparable families = non concluant), and only with C's own
  minimum detectable effect published first (`edm_c_publie`: `docs/robustesse/edm-t1r-c.json` + `EMPREINTE_EDM_C`; above 15 % = non
  concluant, measures still published).
- **Page**: `methode_robustesse.t1r_html`. Nothing a student reads changes. Red team `scripts/redteam_t1r.py` (TR1-TR11: an own
  openpyxl reading of the eleven workbooks, the weights against v5's own NNLS, Métiers 2030 by hand, the module at 2015 = v5's, later
  years never move a fit, the pooled bootstrap against an explicit loop, the judgement of C on crafted outcomes, 25 seeded bugs).

### The socle and the coverage report (pre-registration v11, CDC revision 109 step 1, 2026-12-10)

The owner re-wrote the specification (CDC revision 109, open data only). Its first step is the socle: one insertion figure E1 per
formation from the published data, three crosswalks, a coverage report and a hand check. Pre-registration v11 freezes all of it
(`docs/robustesse/preenregistrement-v11.md`, digest in `methode_robustesse.PREENREGISTREMENT`).

- **E1** = share of leavers in stable employment: InserSup `tx_sal_fr x tx_stable / 100 + tx_non_sal` at 30 months, else 24, 18, 12
  (never 6), the latest single class (a pooled class only when no single class publishes; several rows of one class = no figure);
  InserJeunes `taux_emploi` 24 -> 18 -> 12 for a BTS; a licence = (s E_L + c E_M) / (s + c) with its masters; a BUT its specialty row at
  the university (18 or 12 months, provisional); schools version 4's types by the title's « Bac + N »; other filières no figure.
- **Coverage** (latest campaign, CPGE out): the share of admits whose formation has its OWN figure, threshold 60 %. Measured on
  2026-12-10: 60.2 % (372,113 of 618,666 admits) -> édition possible; licence 95 %, L.AS 97 %, BUT 56 %, BTS 33 %, engineering schools
  52 %, business schools 18 %, PASS / IFSI / EFTS / others 0. Variants by filière, horizon, linked without figure and all-BUT.
- **National check**: Master LMD 2021 at 30 months recomputed from the rows within 0.5 point of the published national row
  (69.63 vs 69.47, gap 0.16).
- **Crosswalks 2 and 3**: π0 per formation over the FAP-87 families (12,500 formations, 97 % of admits); the LIFT pack's PCS 2003
  professions to their family (362 of 362).
- **The 200 pairs**: drawn ONCE (seed 2027, `scripts/socle_paires.py` -> `docs/robustesse/socle-paires.json` and `.xlsx`, digest in
  `robustesse_socle.PAIRES_EMPREINTE`); the owner answers « Oui / Non » and commits `data/sources/socle-paires-verifiees.xlsx`; >= 190
  « Oui » (Wilson interval printed) validates crosswalk 1.
- **Shadow**: `robustesse_socle.py` (rm11) runs at build after v8; `r11_socle` / `r11_detail` in rapport_textes.duckdb; only the method
  page reads them (`socle_html`). Schema checks (InserSup 101 columns, InserJeunes, LIFT headers) stop the block, said. Red team
  `scripts/redteam_socle.py` (SK1-SK13: own E1 per cell, coverage re-summed, the draw re-made, 28 seeded bugs).

### One figure for every formation: the confidence ladder (pre-registration v12, 2026-12-10)

The owner asked for every formation to have a figure, with a clear method and confidence, CPGE included. Pre-registration v12
(`docs/robustesse/preenregistrement-v12.md`) freezes a four-level ladder; the first level that gives a figure wins, and a level is
used only when its own test, fixed beforehand, passes. SHADOW: only the method page reads it.

- **A**: the formation's own cell (version 11); confidence « élevée » at 30 months, « moyenne » at 18-24, « réduite » at 12.
- **B**: B1 a BUT takes its university's « all BUT » row; B2 a BTS the median of same-title BTS (académie, région, France, >= 3).
  Test: leave-one-out on the A formations, >= 30 units, mean error <= 0.8 x the national median's; interval ± P80 of the errors.
- **C**: the reduced hierarchical model of module 3.6 per family (horizon fixed effect; discipline, establishment, region random
  effects, deterministic backfitting). Test: 5 folds by establishment (SHA-256 of « 2027: » + establishment), 80 % interval coverage
  in [0.72, 0.88], 50 % in [0.42, 0.58], no worse than the median; its 80 % interval.
- **D**: the Céreq national group (Génération 2017, 3 years, `taux_emploi x taux_edi / 100`) the formation prepares or leads to, one
  rule per filière and per map type; PASS reads « santé or licence » as a range. Test: 4 of 5 Céreq / InserSup national pairs within
  10 points.
- **Measured once (2026-12-10)**: B1 refused (11.3 vs 12.5 points, needs 20 % better), B2 refused (8.8 vs 9.3); C accepted for BTS
  (80 % / 51 % coverage, 8.4 vs 9.3 points) and BUT (79 % / 51 %, 9.6 vs 12.5), refused for licences and engineering schools (their
  intervals cover too much: 94 % and 89 %) and business schools (23 units); D refused (Céreq is 6 to 21 points above InserSup: 1 pair
  of 5 within 10). Coverage: 71.9 % of all admits (A 56.3 %, C 15.6 %), 76.8 % without the CPGE; every BTS and BUT has a figure.
- **Module** `robustesse_echelle.py` (rm12), built right after the socle with its inputs and cells (`keep=`); `r12_echelle` /
  `r12_detail` beside the warehouse. Red team `scripts/redteam_echelle.py` (EC1-EC10: own oracle of the ladder, own numpy
  backfitting, own groups typed from the text, own Céreq and InserSup readings, 27 seeded bugs).

### Up to every formation: the ladder, version 13 (pre-registration v13, 2026-12-10, exploratory)

Version 12 left 28 % of the admits without a figure. Pre-registration v13 (`docs/robustesse/preenregistrement-v13.md`, written
AFTER seeing version 12's results, hence exploratory) changes three things and keeps everything else; version 12 stays computed and
printed as it is. SHADOW: only the method page reads it.

- **C, one-sided test**: an interval that covers too much is no longer a refusal; coverage 80 % >= 0.72, 50 % >= 0.42, mean error
  no worse than the median.
- **Schools pooled**: engineering and business schools are ONE family « écoles »; the filière plays the discipline's role.
- **D corrected**: the Céreq figure minus δ, the median of the five Céreq - InserSup gaps; tested by leaving one pair out
  (residual = the gap minus the median of the four others, 4 of 5 within 10 points); half-width = the largest residual rounded up
  (at least 5 points). Confirmed later on Génération 2021 per diploma (« en attente » on the page).
- **Measured once (2026-12-10)**: C accepted for BTS, BUT, licences (94 % / 62 %, 7.96 vs 8.70 points) and the pooled schools
  (304 units, 88 % / 64 %, 5.72 vs 6.73); D accepted (δ 16.86 points, 4 of 5 within 10, half-width 12). Coverage: 100 % of the
  admits, CPGE included (A 56.2 %, C 21.4 %, D 22.4 %).
- **Module** `robustesse_echelle13.py` (rm13), built right after version 12 with the same inputs; `r13_echelle` / `r13_detail`
  beside the warehouse. Red team `scripts/redteam_echelle13.py` (EK1-EK10: own one-sided verdict, own leave-one-out of D, own
  oracle of the ladder, A / C / D pairs equal to version 12's on real data, 23 seeded bugs).

### Prépas and BPJEPS: published figures chained, version 14 (pre-registration v14, 2026-12-11, exploratory)

Level D reads one national Céreq figure per group of diplomas, with a 12-point half-width. Pre-registration v14
(`docs/robustesse/preenregistrement-v14.md`, written AFTER seeing the sources and a first run, hence exploratory) adds a level E,
« chiffres publiés enchaînés », used BEFORE D and never instead of A, B or C; versions 12 and 13 stay computed and printed as they
are, and version 13's ladder is read as stored. SHADOW: only the method page reads it.

- **Prépas**: the SIES notes 2025-10, 2025-11 and 2025-14 give where the students who entered each track in 2019 are four years
  later; each destination is read at the national InserSup E1 of its diploma (latest class at 30 months: engineer, business school
  grade de master, master, licence générale; the literary « université » between licence and master); a destination without a
  figure (ENS, vet schools, IEP, art schools, other formations, leavers, blank cells) counts 0 low and 100 high. A track is kept when
  its half-width is <= 12 points. MP2I reads MPSI (owner's proxy), ECG appliquées ECE, ECG approfondies ECS (said on the page).
- **BPJEPS**: the INJEP IDJEPS 2025 survey (Educateur sportif = Sport, Animateur = Animation): employment rate of the leavers x
  (permanent + self-employed), « autres » contracts in the high bound only.
- **Set aside after reading**: the PASS / L.AS note (no public insertion of the health studies after it), the Culture inspection
  report (no figure per school), the 2025-13 note (context).
- **Measured once (2026-12-11)**: kept MPSI (MP2I), PCSI, PTSI, ECE, ECS, D1, D2 and both BPJEPS specialties; refused BCPST, TSI,
  TB, TPC, ECT, A/L, B/L, Chartes (half-widths 15 to 27 points). 682 prépas and 79 BPJEPS move from D to E, 29,390 admits (4.4 %).
- **Module** `robustesse_echelle14.py` (rm14), built right after version 13; `r14_echelle` / `r14_detail` beside the warehouse. Red
  team `scripts/redteam_echelle14.py` (EL1-EL9: own cell scan of the four workbooks and 7 hostile copies, own interval oracle, own
  title rules, own ladder oracle, every E re-derived on real data from an own SQL of the national InserSup rows, 25 seeded bugs).

### Short-term insertion model and test T4, version 15 (pre-registration v15, 2026-12-11)

Step 2 of the specification (revision 109): the public version of module 3.6 forecasts each formation's employment rate at
6, 12 and 18 months, and test T4 compares it with the last published rate and the diploma-type mean.

- **Model** (`suptracker/robustesse_t4.py`, t4-0): logit scale; a ridge mean (type unpenalised; discipline, establishment,
  region penalised, lambda chosen by leaving out the last training promotion); a year shock per type; a formation effect and a
  formation x promotion effect estimated by moments; a normal predictive law, 2,000 draws (seed 2027). Sources: InserSup
  (salaried in France + self-employed, single-promotion rows, >= 20 leavers) and InserJeunes BTS (lycées and CFA).
- **Competitors**: the last published rate and the diploma-type mean, each with a law made of its own errors on the previous
  transition; the published reference compared on ranks only (Spearman), on the cells the socle links to a Parcoursup formation.
- **Order, frozen**: the text and its digest; then the minimum detectable effect on the 2022 transition (`scripts/t4_edm.py`,
  `edm-t4.json`, 2.76 %, digest in `EMPREINTE_EDM`); then the retrospective test run ONCE (`scripts/t4_essai.py`,
  `t4-resultat.json`); then the confirmatory laws of promotion 2025 frozen (`scripts/t4_previsions.py`,
  `t4-previsions-2025.json`, 26,565 cells, digest in `EMPREINTE_PREVISIONS`, kept out of the Vercel bundle: 21 MB).
- **Retrospective result (exploratory)**: « raté ». 2023: +1.3 % over the last published rate, 5th percentile -1.3 % (InserSup
  +14.6 %, BTS -20.0 %: two successive BTS cumuls share a year of leavers); 2024: +5.2 %, 5th percentile +3.4 %. Over the
  type mean +25 % and +32 %. Intervals too wide (80 % intervals hold 82-85 %). Ranks: 0.90 / 0.87 vs the reference's 0.68 / 0.57.
- **Gap said on the page**: the text reads a lycée BTS's discipline in digits 4-6 of its MEFSTAT11 code, which is not the NSF
  group (digits 7-9); the model followed the text.
- The build estimates nothing; the method page reads the two small files and prints the forecasts' digest. Red team
  `scripts/redteam_t4.py` (IT1-IT9; IT8 reproduces the three files on the same cells, `EMPREINTE_CELLULES`; the retrospective result exactly in the row order it was reproduced on, `ORDRE_AMBIGU` and `ORDRE_COMPLET`, within the stated tolerance in any other order: a rebuild may return the same rows in another order).
- `vercel_ignore.sh` now reads the ignore rules of the commit being deployed (`git show "$head:…"`), so that red team VI4
  replays each past push with its own rules.

### Common scale, corrected formulas and priors, version 16 (pre-registration v16, 2026-12-11)

`docs/robustesse/preenregistrement-v16.md` follows step 2 of the cahier des charges (revision 125, section 6). Only the document
is frozen here; its digest is on the method page. The rm16 chain that applies it comes next, in shadow: nothing a student reads
changes. It fixes:

- one common scale for every filière but BTS (24-month scale of their own);
- the corrected 3.6 model (persistent formation effect, autoregression across horizons and promotions, licence weighted by the
  share going on to a master) and an InserSup unit key that includes the region;
- stable employment E1 in percentage points throughout; T4 keeps the version-15 employment rate, through a second fit of the
  same model on it (E1 is never scored against the employment rate);
- version 1 of the classement: stable employment (0.60) and the salary ratio (0.40), the salary threshold frozen in constant
  2021 euros with the Insee consumer price index the owner uploaded (`insee_ipc_2025` in the register);
- every formation classed, prépas included (owner's decision, a gap to the cahier des charges said in the journal des écarts);
- the priors table with its three blocking prior predictive checks, the gate to version 2 and the withdrawal rule.

### The version 16 chain in shadow (pre-registrations v16 and v17, 2026-12-11)

`suptracker/robustesse_v16.py` (rm16) applies v16, with the precisions frozen by `preenregistrement-v17.md` BEFORE any calculation
(the InserSup key gains the UAI: v16's key left 125 rows of multi-site establishments ambiguous, which v16 says stops the
calculation). Nothing a student reads changes; only the method page prints it (right after T4).

- **Model 3.6 corrected**, estimated per source and outcome (InserSup E1, InserJeunes E1 at the BTS scale, the nominal log
  salary): a ridge mean, the year shocks, a formation effect plus an AR(1) process across promotions and horizons, hyperparameters
  at the posterior mode (priors Beta(8, 2) and half-normal(1), Nelder-Mead written in NumPy: no SciPy).
- **Classement version 1**: E1 (0.60) and the salary over the frozen threshold in constant 2021 euros (0.40), ELECTRE Tri-B
  pessimistic with veto, draw by draw on 2,000 draws; a class alone from 70 %, else « Entre X et Y »; a criterion read without
  its own figure and too uncertain caps the class at « Dans la moyenne ». Every formation of the latest campaign: its own cell,
  else its type's predictive law, else the ladder's level E then D (prépas included, the owner's decision).
- **Order, each file once, each digest in its own commit** (`scripts/v16_chaine.py`): `profils` (profiles and thresholds,
  `profils-v19.json`, `EMPREINTE_PROFILS`), `edm` (`edm-t4-v16.json`, `EMPREINTE_EDM`), `essai` (retrospective T4,
  `t4-v16-resultat.json`), `previsions` (promotion 2025 frozen, `t4-v16-previsions-2025.json`, out of the Vercel bundle,
  `EMPREINTE_PREVISIONS`; since v20 `t4-v20-previsions-2025.json`), `classes` (`v16-classes.json`, recomputed only for new inputs; T3 on 5,000 perturbations, the gate).
- The three prior predictive checks of v16 need the equations of modules 3.3-3.4, absent from the specification's text: v17
  postpones them (they block nothing in version 1) and the page says so.
- **Pre-registration v18** (owner's choice, after a dry run, declared): InserSup publishes no salary at 12 and 18 months for
  promotion 2019, so at those two horizons the salary threshold and profiles read promotions 2020-2022 (without it the BUT had no
  class); a ladder figure given as an interval takes its middle (the figure itself wherever there is one: 2,708 of 2,708).
- **Pre-registration v19** (found by the code review after the first classes, declared): a profile cell is a line AND its
  promotion, so the profiles count every promotion of the window (`profils-v16.json` kept only the first one per line: it stays,
  marked faulty, and nothing reads it); a BTS takes the predictive law of its own linked cell's type (apprenticeship or lycée) in
  T3; the classes' input digest also covers the MonMaster weights and the admits' composition. The first T3, measured on the
  faulty code (82.4 % / 4.95 %), is kept apart in `v16-t3-code-fautif.json` and printed as replaced.
- **Pre-registration v20** (code review): the T4 model has the classes' structure, the admits' composition included; a
  composition is read only where the fitted cells identify it, a future target with its own entry session's. No training cell of
  the MDE or the retrospective test has one, so both stand as published; the 2025 forecasts are frozen a second time
  (`t4-v20-previsions-2025.json`: InserSup identical, the BTS with their composition), the first file kept and never judged.
- **Pre-registration v21** (code review): the classes read the admits' composition and the salary at the PROMOTION they read
  (`spec_at`, `types_salaire`, `sal_publie`). **Pre-registration v22**: a formation with no own cell and no covered type reads the
  confidence ladder E, then D, then C last (`ECHELLE_LUE`, confidence « réduite » for C): the one formation left without a class
  (an engineering school's Bac + 4 bachelor) is classed. **Pre-registration v23** (code review): a BTS whose 24-month rate is
  extrapolated is not published (`bts_pub`, the cap applies); T3's replacement laws are read at the classified horizon, the
  24-month alternative with its own (`alt_entry`). **Pre-registration v24** (code review): that alternative keeps its own salary
  status, and a missing 24-month salary reads N(1, σ), never the 30-month draws. **Pre-registration v25** (code review): a
  licence's master without MonMaster admits weighs its leavers of the promotion classified (`master_weight`), as in the profiles.
  All declared as written after reading the results.
- **Results (2026-12-11)**: profiles frozen (`profils-v19.json`, 1,188 values per horizon; E1 at 30 months 32.7 / 43.2 / 59.4 / 71.6
  points; BTS at 24 months 52 / 62 / 76 / 85);
  MDE 2.76 % (the test can decide); retrospective T4 « réussi » (+7.2 % over the last published rate on promotion 2023, 5th
  percentile +4.9 %; +10.0 % on 2024); promotion 2025 forecasts frozen (27,519 cells); every formation classed under v25
  (14,252, 100 % of the admits; 3,387 with one class, 5,804 capped); **T3 not passed** (81.4 % keep their class for 90 % required, 4.67 %
  move two classes for 1 % at most), so the gate to version 2 stays closed.
- **Pre-registration v26 (owner, 2026-12-12)**, after a diagnosis perturbation by perturbation (the salary drives the failure: its
  threshold ±10 % alone keeps 87.8 %, its removal 86.9 %). Three parts, all declared as written after reading the results:
  - a better salary replacement law for a formation read by its own cell: the type + its line's discipline and region
    (`remplacement_salaire`), adopted only if it beats the type alone on cells held out by establishment (5 groups,
    `adoption_salaire`). Measured: 19,986 cells, error 0.0833 vs 0.1016 (log salary): adopted;
  - classement B beside A: E1 alone in the concordance (`POIDS_B`), the salary only through its veto. B departs from CDC 3.8
    (owner's decision, said on the page);
  - T3 is EXPLORATORY on the data already seen (seed 2027): A 81.3 % same class / 4.82 % two apart, B 84.4 % / 2.44 %: both fail.
    Only a CONFIRMATORY T3 (seed 2028, the first build with insertion data newer than 2024, kept afterwards) can open the gate:
    A if it passes, else B with the gap said, else closed (`porte`).
  Classes: A 3,387 with one class, B 3,458; 14,252 classed in both.
- Red team `scripts/redteam_v16.py` (VK1-VK10: wiring, constants vs the three texts, crafted staging and price files, the model by
  a dense normal oracle and a simulated world, ELECTRE by a scalar oracle, small rules, a whole T3 perturbation, page sentences,
  real-data reproduction, v26's adoption test, classement B, gate and freshness on the model cells, 56 mutants).

### Demand and supply, modules 3.3 and 3.4: pre-registration v27 (owner, 2026-12-13)

`docs/robustesse/preenregistrement-v27.md` (digest in `methode_robustesse.PREENREGISTREMENT`) freezes, before any calculation, the
seven points CDC rev 125 leaves open for modules 3.3 (demand) and 3.4 (supply), as the owner's development brief lists them, and the
answers to its data checks:

1. **h** (from the demand-supply gap to tension): the Dares 2025 per-family tension level (228 -> 87 by published employment), h
   calibrated on the domains' yearly tension changes 2012-2024 against employment growth, a positive normal around the estimate.
2. **ρ_C, μ_k, υ, ψ, η, n**: ρ_C an AR(1) per diploma type on Parcoursup candidates 2022-2025 by Anderson-Hsiao
   first differences (2025 change on 2024 change, instrumented by 2022; weak instrument = the pooled estimate, else uniform; masters,
   three MonMaster sessions only, take the pooled estimate, sd doubled; the half-panel jackknife first written was not identified,
   replaced before the merge after Codex's review); ψ the CDC priors; η from the Dares employment series 2015-2024; n centred, 2 % a year.
3. **z**: only the scenarios « Les métiers en 2030 » publishes per family (low-carbon, crisis); the rest left out and said.
4. **g and d after 2030**: the 2019-2030 yearly pace, an error growing each year, sized on Métiers 2020 vs Dares.
5. **A** (AI adoption): an S curve with a random end point; the LIFT series of job offers citing AI (under 0.1 % of offers) is a
   CONTROL of its direction, never its level (a scale of 0 to 1 is adoption, not offers).
6. **σ = 0** while the gate is closed, sensitivities up to 0.3.
7. **τ_k** per diploma (BTS 2, BUT 3, licence 3, LP 1, master 2, schools 5, IFSI 3, BPJEPS 1); prépas, PASS and L.AS are not exits.

Outputs are kept as quantiles (seed 2027). The France Travail API, when used, is a cross-check only, its key a GitHub secret.
Nothing is computed yet; the R table (manual inputs) is shown to the owner before any run. Nothing a student reads changes.

**Table R frozen (owner, 2026-12-14).** The owner checked the proposed table row by row
(`data/sources/table-R-barriere-reglementaire-verifiee.xlsx`): 26 rows kept, 55 corrected with their reason (e.g. Certiphyto for
farmers, electrical clearances, the CNAPS card covers only private security, concours and posts opened are NOT training quotas, a rule
covering part of a family is 0.5). `suptracker/robustesse_barriere.py` reads it (« Oui » = the proposed scores, « Non » = the
comment's first line « Monopole x Quota y Responsabilité z R = w »; any doubt raises) and freezes it as `docs/robustesse/table-R.csv`
(SHA-256 in `EMPREINTE_R`; `table()` refuses another file). 81 families: R = 1 for nurses/midwives and doctors only, 0.5 for 61, 0
for 18. Red team `scripts/redteam_barriere.py` (RR1-RR6: an own reading of the workbook, the frozen file and its digest, 7 hostile
workbooks refused, the pre-registration and the register, the warehouse's Métiers 2030 families, 10 mutants).

**Modules 3.3 and 3.4 coded and computed in shadow (owner, 2026-12-14: « fige le pré-enregistrement 28 et code les modules »).**
Pre-registration v28 fixes the families and passages (81 Métiers 2030 families, the Dares FAP-2021 employment bridged to them with the
total kept to 0.1 %, exposure `a` through ROME -> ISCO -> module 3.1, the leavers' π through Onisep sheets, the owner's compilation of
national completion rates); v29 fixes, before the first real run, every precision left open (base year 2024, candidates panels, ρ_C
by filière, keyed generators, prior checks, criteria, and what runs while the gate is closed). `suptracker/robustesse_demande_offre.py`
(rm28) has three layers: loaders, draws (one generator per group, seed 2027, keyed by formation block and draw chunk), pure equations
(Δln L, the AI shock, leavers, stock, tension change, E2, spectral radius); numpy is imported on first use (the method page reads
`stored` only). `scripts/demande_offre_calcul.py` runs ONCE into `docs/robustesse/demande-offre-resultat.json`, its digest in its own
commit (`EMPREINTE_RESULTAT`); `projection()` refuses while the version-2 gate is closed (v27 section 13): no 2035 figure exists.
The first run added Métiers 2030's entrants (THOUSANDS) to the Dares employment (PERSONS) in the stock criterion: kept apart with its
digest (`demande-offre-resultat-code-fautif.json`), v30 converts the unit, the run is redone once and differs only in the stock.
Codex then found two code faults in that run: the υ residuals read each ρ_C law's location instead of its mean once truncated to
[0, 0.99] (4.735 instead of 0.500 for the pooled law), and π weighed each family reached by a ROME code equally instead of each
FAP-2009 code (H2912: 1/3 D1Z, 2/3 D6Z). v31 declares both before any recomputation; v30's run is kept apart
(`demande-offre-resultat-code-fautif-v30.json`), the run is redone once and differs only in υ (0.11 to 0.37 instead of 0.11 to
1.47) and the laws' means, now published beside each law. Codex then found that a school's socle cell kept its leavers `n` but
not its continuers `c`, so every engineering and business school read its type's national continuation share; v32 declares it,
the socle's school cell keeps `c`, the warehouse is rebuilt, v31's run is kept apart (`demande-offre-resultat-code-fautif-v31.json`)
and the run is redone once: only the continuation shares and leavers per type may differ. That run STOPPED itself: one master
also moved. 26 masters change title across MonMaster sessions and the code kept the last row read, in no fixed order; v33 reads
the latest session's title (`mention_recente`), keeps the stopped run apart (`demande-offre-resultat-arrete-v32.json`) and redoes
the run once on the same warehouse: only the masters' links moved (281 engineering and 23 business schools now read their own
continuation share). v34 (Codex): a capacity published at ZERO was read as absent, i.e. unlimited (`capacite`: only an
unpublished capacity is absent); v33's run is kept apart (`demande-offre-resultat-code-fautif-v33.json`) and the run redone once
on the same warehouse: only the leavers of a BPJEPS and a BTS type moved (BPJEPS 1,600.3 -> 1,596.4). v35 (Codex): the leavers
skipped a latest campaign published with ZERO candidates and read the one before; they now read the latest campaign's count, zero
included (`C_dernier`, `derniers_candidats`; the ln C panel keeps positive counts, a log of 0 does not exist); v34's run kept apart
(`demande-offre-resultat-code-fautif-v34.json`), only leavers per type moved (3 Parcoursup formations, 19 masters).
v36 (Codex): a BTS's own continuation share needs ONE InserJeunes row for its link, masked rows counted (`lignes_ij`), as the socle's
single-row rule; the code dropped masked rows first, so 135 BTS read a rate that was not their link's only row. v35's run kept apart
(`demande-offre-resultat-code-fautif-v35.json`); v36's run stopped by its own rule (the BTS count by continuation source moved too,
not named in v36's list: `demande-offre-resultat-arrete-v36.json`); v37 adds that count to the list, and the one rerun equals the
stopped run but for the version (BTS leavers 32,702.5 -> 32,734.0).
v38/v39 (owner, after the stock diagnosis): the entrants published by « Les métiers en 2030 » replace only ~93 % of the
departures (median), so the reconstructed stock fell (26.3 -> 26.0 million, 2015-2024) while the Dares employment rose to 28.6
million. The stock now receives every post to fill, departures + creations (`postes_a_pourvoir`); the projection, once the gate
opens, adds the other entrants (`autres_entrants`) to the formations' leavers. v38 omitted three version-0 frozen numbers: v39
restates them and replaces it (DG7 `REMPLACEE_PAR`). The 80 % threshold is unchanged; two references are published for
information (2015 held: 37 % in 2024; each family's 2005-2015 trend: 63 %). v37's run kept apart (`demande-offre-resultat-v37.json`,
not faulty: v28's rule), the one rerun moved only the stock: 43 % of families within 10 % in 2024 (31 % before), still NOT
accepted; exploratory (the years were read before).
Measured: the three prior checks pass (employment 99.98 %, AI shock 98.7 %, radius 100 %), E[Λ − Λ̄] and the T1 verdicts pass, the
STOCK criterion fails (v39: 81 % of families within 10 % up to 2018, 43 % in 2024): module 3.4 is not accepted. ρ_C: BTS 0.97 (F 103),
prépas −0.57 (F 108), every other filière weak, the pooled estimate 4.7 (F 12.7) outside [0, 0.99], said on the page. The tension
LEVEL per family comes from the France Travail API (pre-registration v40, below). Method page section `demande_offre_html`.
Red team `scripts/redteam_demande_offre.py` (DO1-DO12: the v27 unit tests, an own 2SLS for Anderson-Hsiao, keyed draws, every
equation re-derived, the unit of the stock, the published files and digests, the gate, the page, the real run redone exactly,
v31's truncated means, υ residuals and π per FAP-2009 code re-derived, v32's school cell, v33's master title, v34's zero capacity, v35's zero candidate count, v36's masked BTS row, v39's stock fed by every post to fill and its references, 34 mutants; DO10 compares floats within 1e-9 relative, the CI's numpy build
summing in another order).

**The tension level per family (pre-registration v40, owner 2026-12-14).** The Dares publishes its 2025 tension for 59 jobs only;
the France Travail API « Marché du travail » serves the same official indicator for every ROME code (1,794 codes, 2016-2025). The
download (`suptracker-francetravail.yml`, the owner's key as GitHub secrets only, never in the repository; at most 10 calls per
second, 1 per second for the ROME APIs) is stored in `data/francetravail/tension_rome.csv` and frozen by its digest. Only the ROME
codes of the official Dares tables are read: the ROME 4.0 sheets added since have no official link (the « Substitutions » API lists
no job replacement; a link through the sheets' ISCO code or titles was measured and added nothing). A family's raw level is the
simple mean of its codes; the line `Dares = α + β × API`, fitted on the 59 published jobs at the 228-family level, puts it on the
Dares scale; below a rank agreement of 0.5, or with β <= 0, no level would be kept. Computed once (`scripts/tension_niveau_calcul.py`
-> `docs/robustesse/tension-niveau.json`, digest in its own commit): agreement 0.78, R² 0.57, 77 of the 81 families; the four
public-service families (P0Z, P1Z, P2Z, P4Z) have none, France Travail does not measure them. The v39 run is not redone. Shadow
only: the method page (`tension_niveau_html`). Red team `scripts/redteam_tension_niveau.py` (TN1-TN8: own readers of both files, an
own line and rank correlation with a hand case, a crafted warehouse re-derived end to end, the frozen digests, the real result
re-derived, the page's figures, 13 mutants).

**Families nobody measures (pre-registration v41, owner 2026-12-14).** The four public-service families recruit by concours: no
public source measures their tension (no value in the API for their sheets, none at the Dares or in BMO 2026, and an imbalance proxy
from « Les métiers en 2030 » does not follow the measured families: rank correlation 0.06). Each gets a neutral value, never shown
as a measure: the median of the 77 measured levels (0.48 on the Dares scale), with their standard deviation (0.78) as its
uncertainty and a low confidence (`niveaux_complets`, computed at read time from v40's frozen file). A tension built from the
concours (candidates per post, DGAFP) would replace it through a new pre-registration. Red team TN9 (odd, even and unpublished
cases, the real families, the page; 18 mutants in all).

**Public-service families read in the concours (pre-registration v42, owner 2026-12-15).** The DGAFP's annual report 2026
(« Recrutements externes », owner upload `data/sources/ra_2026_*`) gives, per concours, the posts offered, the registered, the
present and the admitted. A table of 62 corps, validated line by line by the owner (`docs/robustesse/table-concours-familles.csv`,
frozen), sends each concours to a family: P0Z, P1Z, P2Z, P4Z are MEASURED this way; 15 families France Travail already measures
serve as REPÈRES. Per concours: 0.45 scarcity (−ln present per post) + 0.40 unfilled posts (1 − admitted per post, floored at 0) +
0.15 absence (1 − present per registered), each a z-score over the retained concours (a missing component: the weights brought
back to 1); the long series use their last three sessions; fewer than 10 posts or no one present = set aside. A family = the
posts-weighted mean of its concours. An OLS line on the repère families puts it on the Dares scale, used only with >= 8 families,
a rank agreement >= 0.5 and β > 0. Computed ONCE (`scripts/tension_concours_calcul.py` -> `docs/robustesse/tension-concours.json`,
`EMPREINTE_RESULTAT`): 55 concours, agreement 0.82 on 15 families, R² 0.50, residual sd 0.59 (the measured families' law);
P0Z 0.36 and P1Z −0.19 (one concours each: confidence « faible »), P2Z 0.40 and P4Z 0.42 (« réduite »). Not covered: national
police, gendarmerie, armed forces and State corps other than attachés and administrateurs (said on the page). v41's neutral value
stays for a family v42 does not measure. Shadow only: the method page (`concours_html`). Red team
`scripts/redteam_tension_concours.py` (TC1-TC7: own readers of the workbooks, own index and calibration, crafted ties, a session
without registered, a negative slope; 21 mutants).

**The stock criterion on the smoothed employment (pre-registration v43, owner 2026-12-15).** The Dares employment of a family comes
from a survey and moves about 2 % a year on its own, and v39's stock criterion read that noise twice (start and target). v43,
frozen before any smoothed reading was computed, starts v39's unchanged equation from the smoothed 2015 employment (trailing mean
2013-2015) and compares each year with the smoothed employment (t − 2 to t); threshold unchanged (10 %, 80 % of the families, every
year 2015-2024); one attempt, no other window. Computed ONCE (`scripts/stock_lisse_calcul.py`, which first reproduces v39's
published shares exactly) into `docs/robustesse/stock-lisse-v43.json` (`EMPREINTE_STOCK_LISSE`): 48 % of the families within 10 %
in 2024 (v39: 43 %), it holds until 2018; references 40 % (2015 held) and 68 % (2006-2015 trend). **Not met: module 3.4 stays not
accepted.** Exploratory (the years were read before). Method page only (`stock_lisse_html`, both readings side by side). Red team
`scripts/redteam_stock_lisse.py` (SL1-SL5: an own pure-Python re-derivation on crafted and real data, v39 reproduced; 12 mutants).

**The stock fed by « Les métiers en 2022 » (pre-registration v44, owner 2026-12-15).** v39 fed the stock with Métiers 2030's posts
to fill, a forecast for 2019-2030 applied to 2015-2024. v44, frozen before any reading, feeds it with the forecast of the tested
period itself: « Les métiers en 2022 » (Tableau B, April 2015, central scenario, 2012-2022). Its families are mapped onto v39's
(a pair « X-Y » is X and Y; « AUTRES » left out; D0Z+D3Z and F0Z-F3Z by their pairs); departure rate d = (posts − creations) /
2012 employment / 10, with 2012 employment = 2022 employment − creations; N[t+1] = N[t](1 − d) + posts / 10, the same flux kept for
2023-2024. Verdict on the observed employment (v39's reading), the smoothed reading (v43) printed for information; one attempt.
Computed ONCE (`scripts/stock_m2022_calcul.py`, which first checks Tableau B's frozen digest and reproduces v39) into
`docs/robustesse/stock-m2022-v44.json` (`EMPREINTE_STOCK_M2022`): 42 % of the families within 10 % in 2024 (median gap 13 %),
47 % on the smoothed reading. **Not met: module 3.4 stays not accepted.** Exploratory. Method page `stock_m2022_html` (versions
39, 43 and 44 side by side). Red team SL6-SL9 in the same file (own Tableau B reading and reconstitution, crafted and real; 23
mutants in all).

**The stock judged against two simple methods and on its drift (pre-registration v45, owner 2026-12-15).** After versions 39, 43
and 44 all missed « 80 % of families within 10 % », the owner chose a new acceptance rule (« Figer A D et C »), frozen before any of
its figures was computed and declared in the journal as decided after reading. v39's reconstitution (the one the projection would
use, observed employment) is scored by the mean absolute log error over 2016-2024, weighted by 2015 employment, against the 2015
employment held (P) and the 2005-2015 trend (T); intervals by 5,000 draws of professional domains (seed 2027). Met when A1 (ratio
to P, upper bound < 1), A2 (ratio to T, upper bound <= 1.15), D1 (|weighted median signed error of 2024| <= 5 %) and D2 (|slope of
the yearly medians| <= 1 point a year, interval containing 0) all hold; C (share of employment within 10 %) and v27's shares are
published beside. Computed ONCE (`scripts/stock_criteres_calcul.py`, which first reproduces v39's shares and both references) into
`docs/robustesse/stock-criteres-v45.json` (`EMPREINTE_STOCK_CRITERES`): A1 met (0.84, upper 0.98), **A2 not** (1.04, upper 1.23),
D1 met (−3.9 %), D2 met (−0.52 point a year): **not met, module 3.4 stays not accepted**; exploratory. C in 2024: module 50 %,
held 41 %, trend 65 %. The CONFIRMATORY judgement (same rules on the first Dares year after 2024, seed 2028) is written once by
`--confirmatoire`, which refuses while the series ends in 2024. Method page `stock_criteres_html`. Red team SL10-SL13 in
`scripts/redteam_stock_lisse.py` (own pure-Python scores, weighted medians, slopes, the same domain draws and type-7 quantiles;
a steady drift refused by D2 alone; 40 mutants in all).

**Two parts of pre-registration v46 (owner 2026-12-15: « Figer le 46 »).** Frozen before any figure, declared in the journal as
decided after reading. (1) The stock COMBINED: `ln Ñ = 0.5 ln N39 + 0.5 ln NT` (v39's reconstitution and the 2005-2015 trend,
equal weights), judged by v45's rules unchanged (`robustesse_demande_offre.stock_v46`, written ONCE by `scripts/stock_v46_calcul.py`,
which first reproduces v45's reading of v39 on the same draws, into `docs/robustesse/stock-v46.json`, `EMPREINTE_STOCK_V46`). A2 is
met by construction (its bound cannot exceed (upper R_T of v39 + 1) / 2 = 1.115), said on the page. Measured: score 0.062 against
0.065 for the trend and 0.081 for the employment held; A1 met (0.76, upper 0.89), A2 met (0.94), D1 met (−2.1 %), **D2 not** (slope
−0.41 point a year, interval −0.92 to −0.01, excluding 0): **not met, module 3.4 stays not accepted**; exploratory. The confirmatory
runs of v45 and v46 read only the years the Dares file holds (`derniere_annee_dares`, Codex). Method page `stock_v46_html`. Red team
SL14-SL17. (2) T3 judged on the DISPLAYED reading (`robustesse_v16.t3`, `lecture`, `ecart_lecture`): under each perturbation a
formation is stable when its most probable class stays inside what it shows unperturbed (one class at >= 70 %, else « Entre X et
Y »), two apart when it falls two classes or more from it; thresholds, perturbations, the 70 % rule and both classements unchanged.
Written ONCE by `scripts/t3_v46_calcul.py`, which first reproduced v26's published T3 exactly, into `docs/robustesse/t3-v46.json`
(`EMPREINTE_T3_V46`): classement A 88.3 % stable, 2.2 % two apart; B 91.3 % stable, 1.3 % two apart: **both fail** (A on both
thresholds, B on the two-class one); exploratory, it cannot open the gate. The gate now reads this measure in the CONFIRMATORY T3
(seed 2028). Method page `t3_lecture_html`; red team VK7-VK9 (`redteam_v16.py`, 65 mutants).

**The anchored employment bridge, pre-registration v47 (owner 2026-12-15: « Valide la robustesse avant tout »).** v28's bridge
(multiplicative NNLS of the FAP-2009 sub-code weights on the FAP-2021 employment of 2014-2015) gave five sub-codes a weight of zero
(not identified), so five families had almost no employment. v47 stacks a second block: each family's sub-codes sum to its
« Les métiers en 2022 » employment (Tableau B, 2010-2012, merged rows once), scaled to block A's total; rows divided by their target,
same solver (`poids_souscodes_v47`, `nnls_relatif`, `emploi_familles(pont="v47")`). Adoption judged on « Les métiers en 2030 »'s 2019
employment, which the bridge never reads (`adoption_v47`): no family under half of it and a median gap <= 13.5 % (v28's). Written ONCE
by `scripts/pont_v47_calcul.py` (which first finds v46's published reading again on v28) into `docs/robustesse/pont-v47.json`
(`EMPREINTE_PONT_V47`): **adopted**, median gap 8.3 % (v28 13.5 %), no family under half (v28: 8), 58 % within 10 % (v28: 43 %).
v46's combined stock redone once on it: score 0.059 against 0.065 for the trend, **A1, A2, D1 and D2 met** (slope −0.41 point a
year, interval −0.76 to +0.04): **module 3.4 accepted, exploratory** (the confirmatory year decides). Block B reads Tableau B's
2010-2012 base (`emploi_2022 − créations centrales`, as v44): a first run read its 2022 projection by mistake (Codex), gave 9.3 %
and D2 failed; it is kept as `docs/robustesse/pont-v47-erreur.json` (`EMPREINTE_PONT_V47_ERREUR`) and said on the page. The confirmatory runs read the adopted bridge
(`pont_adopte()`) with the sub-code weights frozen at adoption (`docs/robustesse/pont-v47-poids.json`, written once by
`scripts/pont_v47_poids.py` after checking they give the published adoption, `EMPREINTE_POIDS_V47`; Codex), never a refit on a
revised Dares history. T1-p keeps its own weights. Method page `pont_v47_html`; red team SL18-SL22.

## Sprint 1, PR 1.1: quick fixes from the roadmap review (owner, 2026-11-29)

Five elite reviews (orientation adviser, four personas on a phone, competition, data and law, product and engineering) found four
small defects; each is fixed with its red-team check and seeded bugs.

- **The search dropped the formation's own word.** « BTS electrotechnique apprentissage limousin » read « limousin » as a word to
  find in labels (the regions before 2016 were unknown to the index), the relaxing rule dropped « electrotechnique » and the answer was
  empty. `search.ANCIENNES_REGIONS` (loi n° 2015-29: each region before 2016 = its départements by code) makes them places of the
  index; the search page's place box offers them too (`ANCIENNES_REGIONS` in app.js, « Limousin (ancienne région) »). Gold set and
  holdouts stay at 100 %. Red team SC8 (own table by département NAMES = the engine's codes = the page's twin; on real data four
  queries read the region as a place and keep every word) and RS2 (the place list re-derived), 3 + 2 mutants.
- **The DSE window in the past.** The official page prints the request window of its own year (« le 1er mars et le 31 mai 2026 »):
  `dseDemande` reads the last date printed; past it, the sentence says « se faisait » and that the next dates are not published yet,
  never a date guessed. Red team AI9 (own date reading, 6 windows), 4 mutants.
- **Bac général words for a bac pro.** The formation page and the comparator print the official composition share of the student's
  OWN route (`partVoie`: terminale technologique or professionnelle, with their own method texts; générale with no profile); the route
  table of « Où je me situe » says « Peu courant avec votre bac » (`gateLabel`), never « avec vos spécialités ». Red team W9, 4 mutants.
- **One town per point.** « EDHEC Lille » read « Roubaix · 209 km » while its point is at Issy-les-Moulineaux. `carte.ville_cours`: when
  the cartographie's commune differs from the ministry's town, the SERVED point (the one the map, Mes vœux and Plan B use) lies more than
  50 km from that town's centre (API Géo, same département), and the cartographie's own point is that point (within 5 km: Codex, PR #136,
  « Bègles » would have been printed on a point in Lille), the layer, Mes vœux, Plan B (through `journey.stage2`) and the formation page
  (« Cours à … d'après la carte Parcoursup (établissement : …) ») print the cartographie's commune: 13 formations on the 2025 warehouse.
  Red team CO9 (own rule on 13 crafted rows and the real warehouse, the layer's town at its own point, the answers compared), 7 mutants.
- **The few-admits warning in its tab.** The nightly browser check MB5 was red on `main` (tabs at 1,648 px on a phone for 24466,
  budget 1,599): the « peu d'admis » caveat (9 admits) sat above L'essentiel. It is about the admits' shares, so it now opens « Y entrer »,
  in plain words (« Peu d'admis (9) : les parts d'admis par bac, par mention ou par origine reposent sur trop peu d'élèves… »); every
  other warning stays on top. MB5 passes (1,563 px).

## Rien de personnel dans les adresses (sprint 1, PR 1.2, owner 2026-11-29)

SupCompass is used by minors. The host keeps every requested ADDRESS, query string included, in its technical logs beside the
IP address (an hour on the current plan). Until now Mes vœux asked `/api/voeux?ids=…&serie=…&spe1=…`: the student's whole list
and profile sat in those logs.

- **The list goes in the body.** The eight routes that read the student's list (`api.PRIVE_ROUTES` = app.js `API_PRIVE`: Mes vœux,
  Compléter ma liste, the list outside terminale, after 1 June, the apprenticeship list, « Avant de confirmer », the list's open
  days and their .ics) are asked with `POST {"params": "<the same query string>"}`. One middleware (`_prive`) reads it as the GET:
  the routes, their validation and their answers do not change, and a GET still works for scripts and the red teams. A non-JSON
  body is a 415, a bad one a 422; a POST anywhere else stays 405. These routes were already `no-store`: nothing slows down.
- **The page** sends them through ONE function, `apiFetch` (used by `api()`): the call sites are unchanged. The .ics of the list
  is a button that posts the codes and saves the file from a blob (it was a link carrying the codes).
- **What stays in an address.** « Où je me situe », the map's zones and Plan B send the coarse profile (series, specialties,
  mention band, académie when given) and NO formation of the list: their answers are the same for every student of that profile,
  which is what lets the host cache them before the vœux peak. The privacy page says it.
- **Privacy page.** It says the list is in the body; what the cached addresses carry; that the audience pseudonym is computed at
  each request from the IP address, the browser's name and the day with a secret key, then the IP and browser are forgotten
  (`analytics.visitor_id`'s own inputs); and the legal basis of the audience count (the publisher's legitimate interest).

Red team `redteam_prive.py` (PV1-PV7): one closed list (server = page = the red team's own list; every no-store GET route taking
`ids` must be in it), POST = GET on the real warehouse (status, type, bytes) with the 415 / 422 / 405 cases, the page's own
transport run in Node, no private route in any address of the page code, the privacy words matched to the code, a browser run on a
phone (no `ids=` in any address, the .ics downloads), 10 seeded bugs all caught.

## Ordinateur partagé, indicateur de réussite (sprint 1, PR 1.2b, owner 2026-11-29)

- **Ordinateur partagé.** At the CDI, in a computer room or a library, the next student must find nothing. « Mon profil » has a
  box « Je suis sur un ordinateur partagé ». Ticked, everything the student enters (profile, lists, town, drafts, filters: the
  closed `SITE_KEYS` list) moves to the tab's `sessionStorage` and is gone when the tab closes; the computer's `localStorage`
  keeps only the flag `ordiPartage`, so the mode stays on for the next student. A new tab starts empty; any stray key is purged
  at load. Unticked, the tab's data goes back to `localStorage`. Every read and write goes through one door, `lsStore()`.
- **Success indicator** (roadmap decision). When Mes vœux reads a terminale student's list, the page sends ONE beacon
  `{ t: "liste", sure: true | false }`: does the list hold at least one sure safety (the reading's own « aucune sécurité » test)?
  Never the list, a code or the profile; anything else in the beacon is refused. The server keeps one answer per visitor and day
  (the first). The dashboard shows the share and its Wilson interval, and nothing at all under `K_ANON` (3) answers.
- **Contact messages are kept 6 months** (183 days, `contact.retention_months()`), no longer 12: a minor's message is kept no
  longer than an answer needs. Every page reads the months from the constant.
- The privacy page says all three.

Red team `redteam_partage.py` (PT1-PT7): one storage door and a closed key list (it found `carteFiltres2` missing), the page's own
helpers run in Node on fake storages (normal, on, a write, a new tab, a stray key, off), a phone browser run, the indicator end to
end (closed beacon, one per visitor-day, hidden under k, sent once from Mes vœux), the words, 12 seeded bugs all caught.

## Tenir le pic (sprint 1, PR 1.3, owner 2026-11-29)

The vœux are chosen between 18 January and 11 March 2027 and confirmed until 1 April: the site must hold, and the owner must know
within the hour when it does not.

- **Hourly in the peak.** `suptracker-monitor.yml` keeps its 4-hourly schedule and adds three schedules on the hours it skips,
  from 15 January to 1 April included (`monitor.PEAK`, UTC): one check every hour of the peak, every 4 hours otherwise. The
  repository is public, so the extra runs cost nothing.
- **Two more checks.** Mes vœux asked the page's way (POST, the list in the body: same answer as the GET, never cached) and the
  search page's layer (`/api/carte/couche`: served in time, with its ETag).
- **An issue, not a silent red run.** A failed check opens (or comments) the issue « Site en panne ou dégradé » with a French
  report (failed checks first, the procedure named); GitHub e-mails the owner. The first green run closes it; a run that checked
  nothing (address not set) never does.
- **A written procedure**, `docs/incident.md`, for the owner, click by click: Vercel's status page, the Deployments tab, Instant
  Rollback (on Hobby, only to the previous production deployment), the deploy workflow disabled first (since audit 10 PR 14 every
  production run promotes its version, so a rollback alone would not hold), the GitHub Revert of the faulty pull request, what an Upstash, data or GitHub outage means, and an external probe to
  install once (a free uptime service on `/readyz` every 5 minutes: GitHub's schedules can be late and stop when GitHub is down).
  Since audit 12, `/readyz` reads one real formation of the latest campaign (its public page and the main tables of the site's own record):
  503 when it no longer reads, a warehouse that is empty or cannot be opened included. A crowded site stays green there: that is the
  « très demandé » alarm of `/api/sante/vitesse`. Damage that spares this formation is not seen: the monitor's own checks come on top.
- **A monthly mirror** (`suptracker-miroir.yml`, the 3rd of every month and by hand): one GitHub release `miroir-YYYY-MM-DD` with
  `suptracker/data` minus the warehouses (owner uploads, harvested fiches and reports, official pages read) and the three
  warehouses, with their SHA-256; the three latest are kept, no other release is touched. It survives a rewrite of the Git history
  (planned after the peak).

Red team `redteam_pic.py` (PI1-PI7): every hour of 2027 and 2028 read through the crons with its own cron reader; the monitor on the
app itself and on six broken sites; the issue steps; the mirror's pack and keep steps RUN on crafted data with a fake `gh`; the
procedure's words against the workflows' names and the peak dates; 18 seeded bugs all caught. Red team S6 / S7 follow the new
schedules.

## Contrôles avant la fusion (sprint « fiabilité et vitesse », PR A, owner 2026-11-30)

The nightly browser checks (`suptracker-browser.yml`) had been red for six nights on main: a check after the merge lets a
regression reach the live site. Two guards now run BEFORE the merge.

- **The browser checks on every pull request.** The CI workflow (`suptracker.yml`) has a « browser » job: the 33 red teams of
  `browser_nightly.py` on the pull request's own code and committed warehouse, split over 3 runners (`--shard i/3`, each red team
  in exactly one shard, balanced by its measured seconds `SECONDS`, about 9 minutes each), same pinned Playwright, axe-core and
  runner image as the nightly. The « test » check waits for them. A failure keeps 2,000 characters of its reason in the report (240
  cut MB5's off).
- **The Vercel preview, checked** (by hand only since 27 December 2026: see « deploys by itself » below). After a preview,
  `suptracker-apercu.yml` (main's own code, never the pull request's) runs `scripts/apercu.py` against that deployment and posts
  the check « Aperçu Vercel » on the pull request's commit: the deployed commit is the pull request's, the live monitor's checks
  (assets, caches, Mes vœux never cached, the search layer), and 8 pages opened in Chromium on a phone and a wide screen (home,
  search, keyword, formation, Mes vœux, Où je me situe, Mon profil, the indexable page): drawn, titled, 0 JavaScript error, no
  horizontal scroll. Only `https://<name>.vercel.app` is accepted from the event, and its address and commit reach the shell
  through the environment only.
- **A protected preview.** If Vercel Authentication protects previews, the check is « neutral » and says what to do: in Vercel,
  Settings > Deployment Protection > « Protection Bypass for Automation », then the value as the GitHub Actions secret
  `VERCEL_AUTOMATION_BYPASS_SECRET`. The header `x-vercel-protection-bypass` then goes to the deployment's own host only, and a
  redirect to another host is never followed with it (`monitor.SameOrigin`; Codex: urllib forwards custom headers across
  redirects). The browser never receives the secret: only Vercel's bypass cookie, asked once with it and scoped to the
  deployment's host; every request to another host is aborted.
- **Vercel's preview toolbar.** On a preview Vercel injects its own toolbar script (`https://vercel.live/_next-live/…`); the
  site's CSP refuses it, as it should, and Chromium logs that refusal (first real run, 2026-11-30: 8 phone pages « failed » on
  it alone). The check ignores exactly that one message (`VERCEL_TOOLBAR`): any other refusal, host or error still fails (AP9).
- **The six red nights, fixed.** On a phone the search card's three buttons fit one line again (the card's precision line had
  pushed « Fiche » to a second row: 680 px cards on a 656 px screen, UC8) and the official rate stays on one line; on a wide
  screen the « Filtres gardés » reset is a link of its sentence (the map shows its first 258 px on the first screen again, CR8);
  the « Réinitialiser les filtres » button keeps its text inside its edge.
- **A slowdown caught on the first run.** The pull request's browser job found the phone's search list at 9.7 s for a 9 s budget
  (VT6; 7.2-7.5 s in the earlier nightlies). Bisected on the same machine: 8.2 s before PR 1.1, 10.6 s after. A Codex fix of
  PR 1.1 changed the layer's JSON (the town of the served point) AFTER the last data build, so no brotli body matched it and the
  base layer went out in gzip (705 KiB). The warehouse is rebuilt on this branch, and VT10 now fails on the COMMITTED warehouse
  too when a body is missing (it accepted that before): such a change cannot reach main silently again.
- **Lighter zones.** The zones then measured 11.1 and 11.7 s for an 11 s budget (and 9.5-11.9 s on main): `/api/carte/zones?…
  &lecture=true` sent the reading ingredients of all 14,252 formations (3.5 MB, 454 KB gzip), sharing slow 4G with the layer. They
  are needed for all formations only when the profile has an average (the page reads the zones with it); the cards need them for
  the 20-40 formations on screen. Without an average the page now asks the zones alone (270 KB raw) and the cards' ingredients come
  with their figures (`/api/carte/chiffres?…&mention_bac=`, `carte.zones(…, codes=)`: the same rows). Measured on this machine:
  zones 9.5 s → 8.4 s (they now arrive with the list). Red team VT12: the ingredients equal on both routes for four profiles,
  none without the band, the light answer 5x smaller, the page's wiring; three seeded bugs caught.

Red team `redteam_apercu.py` (AP1-AP8): 20 hostile addresses refused; the secret only on the deployment's requests; the verdict
on the app itself (a wrong commit fails, a 401 or an SSO redirect is « protected », a broken site fails); the workflow's
triggers, permissions and outside data; the script against the app on 127.0.0.1 in a browser (nightly); the French report;
22 seeded bugs all caught. Red team BN6 (`redteam_navigateur.py`) checks the pull request's job and the shard plan, S7 the
« test » gate.

## Vitesse vécue par les visiteurs (sprint « fiabilité et vitesse », PR B, owner 2026-11-30)

The speed budgets were only measured on an emulated phone. Now every real page load measures itself, without changing what the
student sees (the beacon leaves when the page is hidden).

- **What the page measures.** The browser's own Core Web Vitals of the load: the largest drawing (LCP), the slowest answer to a
  tap or a key (INP; the first tap always counts), the largest window of layout shifts (CLS, input-driven shifts left out; 0 when
  nothing moved) and the server's first byte (TTFB). Safari measures neither LCP nor INP: its loads count for the other two.
- **What it sends.** ONE beacon `vitesse` per load, when the page is hidden: the landing route, the device class and the four
  values cut into BANDS at fixed limits (`analytics.VITALS` = page twin `VITALS` + `vitalBand`: LCP 1 / 2.5 / 4 / 8 s, INP 0.1 /
  0.2 / 0.5 s, CLS 0.05 / 0.1 / 0.25, TTFB 0.2 / 0.8 / 1.8 / 4 s). Never a time, a formation, the network or anything typed;
  nothing under Do Not Track / GPC. The server validates it against closed lists like every beacon.
- **The dashboard** (`#/stats`, « Vitesse vécue par les visiteurs »): per device class and metric, the verdict « bon / moyen /
  lent » of the 75th percentile (Google's limits: bands 1-2 good, the last two poor), the share « bon », the loads, the previous
  period's verdict when it differs; the LCP per landing page. Under 50 loads: no reading (and no bands under k = 3).
- **The alert.** `/api/sante/vitesse` (no parameter, five minutes at the CDN, fails open) gives VERDICTS only, per device class,
  for LCP and INP: the last two days against the seven before, and `degrade` when a verdict got worse with 50 loads on both
  sides. The live monitor reads it (check « speed lived by visitors »): a degradation opens the « Site en panne ou dégradé »
  issue, as a breakdown does.
- **The privacy page** says what is sent: the four measures in bands, the landing page, the device class, never an exact time or
  the formation seen.

Red team `redteam_vitesse_vecue.py` (VV1-VV9): 19 hostile beacons rejected; the limits and the band function equal on both sides
at every edge (Node); 260 loads through the real store, the share « bon », the 75th-percentile band and the verdict re-derived;
degradation seen, no false alarm, verdicts only, fail-open; the monitor's check; the page's beacon run in Node (once, only when
hidden, never under DNT, a still page = band 1); a real phone load in Chromium (nightly); 25 seeded bugs all caught.

## Le site en ligne, après chaque mise en ligne et chaque jour (sprint « fiabilité et vitesse », PR B, parts C and D, owner 2026-11-30)

`suptracker-enligne.yml` (main's code; Vercel's `vercel.deployment.success` for PRODUCTION, every day at 05:23 UTC, by hand) reads
the production address from the repository variable `SUPTRACKER_URL` (the monitor's).

- **C, warming after a release** (`scripts/chauffe.py`, after a production deployment only, never failing the run): the heavy,
  parameter-less answers the first screens load (`WARM`: meta, the map's layer and its details, the absent list, reconnaissance,
  vocabulary, jobs, calendar, open days, Observatoire, communes, fares, comprendre, après juin) plus the page and its versioned
  assets, each with Chrome's and Safari's Accept-Encoding (the CDN keeps one copy per encoding), twice: the second ask must come
  from the CDN (`x-vercel-cache` HIT / STALE), so a broken cache policy shows. The report names the edge region (`x-vercel-id`).
  Honest limit: the GitHub runner reaches Vercel from the United States; a French edge may still fill at its first visitor, but
  the function is warm.
- **D, the phone on the live site** (`scripts/vitesse_live.py`, after each production deployment and every day): red team VT6's
  own browser program and budgets (Pixel 5, CPU x4, slow 4G: the list 9 s, the zones 11 s, home 4 s, a formation 5 s…) against the
  live address, Vercel included. A page over budget is measured again; slow twice in a row opens (or comments) the issue
  « Site lent sur téléphone », closed by the first run back within budget. Never counted in the audience: a robot user agent, `DNT`,
  `navigator.doNotTrack`, every `/api/e` aborted.

Red team `redteam_enligne.py` (EL1-EL7): the warm list against the app's routes and cache policies; warming the app itself (both
encodings, the versioned assets; a CDN filling on the second ask passes, an answer never kept or a 500 fails); the live check is
VT6's program and budgets, invisible to the audience, https domains only, slow only when every try is; the workflow's triggers,
permissions and issue; the French reports; 18 seeded bugs all caught.

## The formation page, tidied (owner, 2026-11-18)

**L'essentiel.** The official access rate and the figure for the profile are ONE cell (`accesTile`), two halves side by side and
one short sentence: « Officiel : la part de tous les candidats qui ont reçu une proposition. Pour votre profil : le même taux,
pour les candidats qui ont votre bac ou vos deux spécialités. » (outside terminale the second half is the estimated access of
sprint 21). The cell spans two columns; the other tiles follow three by row (two on a phone): the zone, the admits, a new
« Robustesse 2035 » tile and the jobs. The robustesse tile (`formationRobTile`) shows the median score « / 100 » with the two
repères in words (within the filière, among all formations) and the estimation label; no score = « données insuffisantes »,
no block = « pas d'estimation ». Tile counts are unchanged: 5 with a terminale profile, 4 otherwise (red team Z3).

**Open days and webinars, in « Y entrer ».** The card « Portes ouvertes et webinaires » is now the first card of « Y entrer »,
before the SIES indicators (the L'essentiel line opens that tab). On-site sessions and online ones (Onisep's « en virtuel »:
webinars, virtual visits) are listed apart. A formation recruited through a concours (`jpo.CONCOURS`: Puissance Alpha 195
formations, Avenir 77, Geipi Polytech 76, SESAME 60, Advance 23, ACCÈS 10 in the 2025 campaign, matched on the words of its
Parcoursup labels) also gets the concours's own sessions: the `suptracker-jpo` workflow reads each concours's OFFICIAL site
(robots.txt honoured, up to 5 pages: the home page and its same-site links to webinars, information days, agenda) into
data/jpo/concours/ (event lines, masked; `etat.csv` with `nomme` = the home page names the concours). `jpo.concours_events` keeps
a date only on a line carrying an event word (webinaire, visio, live, portes ouvertes, JPO, journée/réunion/session d'information,
salon), never on a line about registration, the exam or its results, with the same date rules as the establishments' sites;
online = webinar words; the event's line (or heading + line) must NAME the concours (`CONCOURS_NAMES`: the concours agendas also
list single schools' fairs and open days); a range of days (« les 8-9 janvier », « du 19, 20 au 21 novembre ») counts from its
first day; a page with more than 12 sessions a season is an agenda and is dropped. The page shows the season's dates
of the latest reading, each « à vérifier » with the page and the day read; the official site only when a reading succeeded AND
named the concours (a wrong or moved address shows nothing). The concours sites are a source of their own (`sites_concours`) and
in the warehouse fingerprint. First real reading (2026-11-18): Geipi Polytech, SESAME, Advance and ACCÈS read and named, Puissance
Alpha and Avenir unreachable from the runner (connection error: nothing shown, retried each day); events kept: the ACCÈS webinar
on the 2027 selection (17 November 2026), Geipi Polytech at two fairs (8 and 22 January 2027). SESAME's agenda listed only single
schools' fairs and open days (LEM Strasbourg, EMLV): none kept, by the naming rule written after this reading. On the refreshed
warehouse (2026-11-18): every Geipi Polytech formation shows the two fairs with the agenda page and the reading day; J9 passes
(2,628 of 14,252 formations with a date this season, 708 with a period from past seasons).

**Ce que regarde le jury: one card.** When the formation has both its Parcoursup fiche (the coming campaign) and its jury's own
report (the past session), the tab is ONE card « Comment votre dossier est examiné » (`juryMerged`): the fiche comes first and
prevails, its grid replaces the report's criteria (said) and its advice the report's; the report adds only what the fiche does not
publish (the specialties taken into account, the options cited, eliminating criteria, how the files were examined, the algorithm)
under « Ce que le rapport du jury 2025 ajoute »; with no grid on the fiche the report's criteria come back, said; both sources are
credited at the bottom. A formation with only one of them keeps that card; without an own report, the similar formations' card.

Red teams: J11 (`redteam_jpo.py`, an independent reading of the concours pages, the named-site rule, the placement; 62/62
mutants), GR10 (`redteam_grilles.py`, one card, fiche first, report additions; 45/45), RF12 (`redteam_robustesse_formations.py`,
the tile; 71/71), Z3-Z6 (`redteam_tauxprofil.py`, the access cell; 16/16); ux X16 and reorientation E5/E6 follow the new code.

## Travel costs (owner, 2026-11-18)

**What.** In « Combien ça coûte », a card « Venir depuis chez vous : le trajet » gives, for the town stored in Mon profil, a round
trip to the formation by car and by TGV, and a line without a price for the plane (and the ferry across the sea), « à titre
d'information ». No carpooling or bus line (owner, 2026-11-18: no public price or timetable to read).

**Data, official only.** The `suptracker-transports` workflow (monthly, `scripts/transports_fetch.py`) fetches into
data/transports/, keeping only the columns read, a file rewritten only when its content changed:
- SNCF « Tarifs TGV INOUI et OUIGO » (ODbL): the one-way price RANGE per origin-destination; `transports.py` keeps the 2nd class
  « Tarif Normal » rows (the fare without a discount card) and pools both directions (lowest minimum, highest maximum);
- SNCF « Gares de voyageurs » (ODbL): the position of the stations the fares name (UIC code); a station without one is left out and
  counted in the audit;
- « Prix des carburants en France, flux instantané v2 » (Ministère de l'Économie, Licence Ouverte): the MEDIAN price of gazole,
  SP95-E10 and SP95 over the stations updated in the last 30 days before the newest update, with the count and the date; the same
  median PER DEPARTMENT (owner, 2026-11-18: « au plus proche ») when at least 10 stations of the department updated that fuel in
  the window (`transports.MIN_STATIONS_DEP`). On the 2026-11-18 file: 96 departments for gazole (2.064 to 2.230 €), 94 for SP95-E10
  (1.929 to 2.048 €), 91 for SP95 (1.979 to 2.239 €).
The build stores one compressed JSON value beside the warehouse; `/api/transports` serves it with no parameter (shared cache).

**In the browser, never sent.** The town never leaves the browser (it lives in `villeDepart`). From the crow-fly distance:
- car: the FIXED hypotheses printed on the page (`transports.HYPOTHESES`: road 1.2 to 1.3 times the crow-fly distance, 5 to 7 litres
  per 100 km, 90 to 110 km/h; Paris-Lyon: about 4 h 20 to 5 h 40), the lowest fuel median with the lowest consumption and the highest with the highest, round trip; time
  one way; « carburant seul, péages et parking non compris », labelled estimation. Each fuel's price is the median of the student's
  department when published, else the national one, and the page says which (fuel by fuel). No car estimate when the sea or a border
  lies between the town and the formation (`trLand`: each land with roads is named by its coordinates: the continent, Corsica,
  French Guiana, New Caledonia's main island (a band along its axis), Réunion, Martinique, Guadeloupe's Basse-Terre and Grande-Terre
  (bridged), Mayotte's Grande-Terre, Tahiti; every other place, Marie-Galante, Les Saintes, Petite-Terre, Moorea or a formation
  abroad, gets no car estimate even next door: Codex on PR #86 found Marie-Galante → Les Abymes, 49 km, priced by car); the
  plane row then shows whatever the distance and a ferry row (no price) appears where Corsica or two islands are concerned. On the real cartographie, all 10,184 formation positions fall on their department's land;
- TGV: every fare station within 30 km of the town and of the formation (Paris has several), the pair with the lowest published
  normal fare; its range x 2 with the carriers (OUIGO, TGV INOUI), « plein tarif, 2de classe », and the SNCF's own published
  « Tarif Élève - Étudiant - Apprenti » range x 2 where it exists (on the real file: 2nd class Tarif Normal 5,248 rows, student fare
  4,443; 230 stations with a position, 15 left out; 3,691 station pairs). None when no station is near, when one station serves both
  ends, or when no fare is published between them (a TER or a trip with a change may exist: SNCF Connect link). Paris → Lyon on the
  2026-11-18 files: 51 to 230 € round trip at the normal fare, 40 € at the student fare;
- plane (from 500 km, or across the sea) and ferry: no public price, never a figure, a sentence only.
Euros are rounded outwards; the travel time is not computed for the train (no timetable read): the SNCF Connect link.

Red team `redteam_transports.py` (TR1-TR8): an independent reading of crafted SNCF and fuel files, the page arithmetic re-derived in
Python on a grid of towns, the page text (escaping, no figure where no price is public, the plane only from 500 km, credits, safe
links), privacy (no parameter, the town never sent, no late fill), the fetcher (columns by name, official hosts), the plumbing; the
real data check prints the share of formations with a fare station nearby and checks every formation's land against its department.
34/34 mutants caught. Checked on the refreshed warehouse (2026-11-18): TR7 passes (the served payload equals data/transports;
230 stations, 3,691 fares, fuel medians of 96 departments; 4,745 of the 5,797 latest-campaign formations within 30 km of a fare
station). Data refresh: the transports workflow runs on the 3rd of every month; the data workflow rebuilds the
warehouse when the fetched files changed (they are in its fingerprint). Fuel medians on the 2026-11-18 file: gazole 2.139 € (9,331
stations), SP95-E10 1.977 € (7,521), SP95 2.020 € (2,637).

## Sécurité large (owner, 2026-11-19)

**Why.** A zone analysis on the real warehouse (bac général, 12,660 formations, 2024 and 2025 back-tests) showed that five
zones instead of three would cost stability (77 % of zones confirmed by the next campaign → 67-69 %) for little information
(+3 points of the next campaign's zone explained), because the access rate moves 6 points a year (median), 15 at the 80th
percentile. One split was robust: the safest safeties. The owner chose a NUANCE of « sécurité » rather than a new zone.

**Rule** (`journey.is_large`, `ZONE_RULES.large_access` / `large_cdf_lo`, twin `isLarge`): a SURE sécurité (not uncertain),
bac général only (the thresholds were chosen on its back-test; bac techno / pro read an estimated access rate), with an
access rate >= 85 % AND the LOWER bound of the share's 95 % interval >= 60 % (the share of admits at or below the student's
level, read on the series bounds when they exist). With an average, the bound must hold under both within-band hypotheses,
as « incertain » does. Variants tested before the choice (share of sure safeties covered / still « sécurité » the next
campaign): point 85/75 64 % / 89.9 %, bound 85/75 45 % / 90.0 %, bound 90/75 37 % / 92.9 %, **bound 85/60 60 % / 90.1 %**,
bound 80/75 53 % / 87.4 %. The other sure safeties: 64-65 %.

**Stability, measured apart.** The back-test (`calibration.zone_persistence`) keys a large safety on its own row
(`persistence_key`: « securite_large »), so the stability the page prints beside a large safety is its own: 90.3 % of 12,762
readings stayed « sécurité » the next campaign, against 65.6 % of 9,038 for the other sure safeties (2026-11-19 warehouse).
No rate is typed in the page: it is read from `mart.zone_persistence`.

**Page.** The pill and the badge say « sécurité large » (the sécurité circle inside a ring: shape and name, never the colour
alone) with their own help (written from `ZONE_RULES`), on every place a zone shows: Où je me situe, Mes vœux (and the
comparator), Plan B, Compléter ma liste, L'essentiel, the search and map cards, the shared list. The legend explains it. Mes
vœux counts them in the sécurité tile; when a sure safety exists and none is large, an INFORMATION (never an alert) says so.
The « aucune sécurité sûre » alert and « Compléter ma liste » are unchanged.

Red team `redteam_securite_large.py` (SL1-SL8): an independent oracle of the rule on real stage-2 rows (both hypotheses, the
real `zone_reading`), the page twin, the list's reading, the stability re-derived and served, the page texts and every zone
spot, the plumbing, the real-data coverage and published stability, a mutation test. Red team LE (the twins) compares the flag
in every row, view and map answer; red team K (calibration) re-derives the split.

## The zone read on your pair of specialties (owner, 2026-11-19)

**Why.** The same zone analysis showed that the official access rate mixes every candidate, while a bac général student is
compared with candidates of the same pair of specialties when the formation's own report publishes that line: on the 2024 →
2025 back-test the pair rate predicted the next campaign's pair rate better (median error 4.9 points against 7.5 for the
official rate) and changed about a quarter of the zones where it exists.

**Rule** (`journey.pick_pair`, `journey.pair_rates`, served as `taux_zone` + `taux_zone_source`): bac général only, the
formation's OWN cross-checked report (`recoupe`) of the latest campaign, its bac général table. The student's pair line, else
the report's « Autres » line (the formation's own bucket); never the « Autres » line when the detail carries a pair label no
rule knows (arts specialties are one code in the profile but named in the reports: the unknown line may be the student's);
never a line with fewer than 20 confirmed candidates or more candidates « en position » than confirmed. Otherwise the zone
reads the official rate, which stays displayed as it is everywhere. The zone, « incertain », « sécurité large » and Plan B's
« +15 points » read `taux_zone` (twin `tauxZone`); the rate is rounded at the source so the page and the server read the very
same number. The report card's own pick (`rapports.pick`, twin `pickRapport`) follows the same guard.

**Stability.** Pair-read zones are back-tested with their own method (`calibration.pair_persistence`: the pair line of the
report of year N-1 against the zone of year N read on that year's pair line) and served from their own rows (« paire:… »,
`persistence_key`), never mixed with the official-rate rows.

**Page.** Beside every zone (Où je me situe, Mes vœux, Plan B, L'essentiel), a short note says what the zone was read on:
« lue sur vos deux spécialités : x % (rapport public 2025) », or « lue sur la ligne « autres paires de spécialités » ». The legend says the rule; the method text (`journey_zones`) too.

Red team `redteam_zone_paire.py` (ZP1-ZP8): the rate re-derived from an independent read of the reports, the zone re-read on it
with the real `classify_zone`, the page twin for averages, Plan B (server and page), the pair stability re-derived and served,
the guard (server, report card, page), the note, plumbing and docs, a mutation test (19 seeded bugs). The positioning chart of « Où je me situe » places each formation on the rate its zone
is read on (its axis says « votre paire de spécialités, sinon officiel » when a pair rate is used; the tooltip gives both): a point
always sits in the shaded region of its own zone (Codex). Plan B's « same
or better position » compares positions with a 1e-9 tolerance on both sides (`planb.POS_EPS`, page `POS_EPS`): the server
and the page compute the same share with different libm, and a 1-ulp difference must never decide a proposal.

## Browser checks on a phone and a cold server (2026-11-19)

Three browser-only checks (they need Playwright and are not run in CI) failed on `main`; each was diagnosed before any change.

- **VI8 (search cards).** Not a site bug: the check counted the cards' rates per bac before they arrived. Since sprint
  Vitesse they load just after the zones (« chargement… »). The check now waits for them; 9 estimated lines are starred on
  the first 40 cards, as intended.
- **A4 (one h1 per page).** A real gap on a cold server: the search page waited for `/api/carte` (~2.8 s) and the formation
  page for its fiche (~3.8 s) before writing ANY heading. Both now write their heading and name the tab before their first
  request (« Rechercher une formation », « Fiche formation » + « Chargement de la fiche… »). The server's own summary of an
  indexable page (`[data-seo]`) is never replaced (`showError` keeps it). Red team A2 checks the order; three mutants (31/31).
- **MB5 / X7 (formation page on a phone).** The tabs started at up to 1,552 px (limit: two screens of 727 px) and the page
  measured 13.03 screens (limit 13). Nothing is removed. On a phone, the spacing of the profile bar, the header card, the
  summary card, its tiles and the admits bar is tightened (one block at the END of style.css, so it wins over the base
  rules). The access tile's sentence no longer repeats « pas des chances »: the summary's own last line says it. Tabs now at
  1,376-1,444 px, X7 passes.

## Ready for the vœux peak (owner, 2026-11-19)

From January to March the students create their vœux on Parcoursup: the traffic peak. Measured on 2026-11-19, then prepared:

- **Server.** A fresh process imports the API in 0.4-0.7 s; its first formation page costs 0.65 s (of which 0.5 s builds the
  apprenticeship offers once per process, `carte.apprentissage`, then cached), the next ones 0.3 s; `/readyz` 0.04 s,
  `/api/meta` 0.5 s on a cold process, the keyword search 0.06 s. The live site answers formation pages from the CDN (0.1 s)
  and was 2.8 s on a cold `/readyz`. No bottleneck worth a risky change: nothing was precomputed further.
- **Monitoring.** `suptracker-monitor.yml` checks the live site **every hour from January to March** (`41 * * 1-3 *`) and every
  6 hours the rest of the year (`41 */6 * 4-12 *`): a failure is known within the hour during the peak (red team S6 requires
  both schedules; mutant « no hourly check during the vœux peak »).
- **CI.** Five shard runners instead of four: the slowest of four took 34 of its 45 minutes; five bring each to about 27
  (same greedy plan from `tests/durations.json`, `tests/test_shards.py` unchanged).

## Style B, « appli bento » (owner, 2026-11-19; replaced by Neo Brutalism on 2026-11-22)

The owner chose, among nine directions drawn on a canvas, the recommendation in style B: the same reading levels, a new look.
Only the appearance changed; every block, rule, text and check of the earlier sprints stays.

- **Type.** Plus Jakarta Sans (titles, key figures, menus; weight 800) and Atkinson Hyperlegible (body; drawn by the Braille
  Institute for legibility, it also helps dyslexic readers). Both are self-hosted in `static/fonts/` with their OFL licences:
  no font host is contacted (red team X10).
- **Colour.** A warm ground (`--bg`), white tiles, ink bands (`--hero`). ONE lime call to action per page (`--cta`, ink text):
  red team MB now counts the controls filled with `--cta` (one on the home, one on a formation page). `--accent` is the
  links' and the selected states' colour (deep violet, lime in the dark theme), kept at least 60 apart from the zones, the bac
  routes and the data ramp (red teams X9, VI2, D5). The zones keep their tokens, shapes and names.
- **Shapes.** Three radii only (`--r-sm` 12 px, `--r-md` 24 px, pill) and five sizes (X9). Menus are pills: the chosen page in
  ink and lime; on a phone the tab bar floats as an ink pill above the page.
- **« L'essentiel ».** An ink band; its tiles keep the paper's colours through scoped tokens (`--paper-*`), so every pill, badge
  and note inside a tile reads as before (contrast checked by axe, red team A4). The same band carries Mes vœux's zone tiles.
- **Home.** The ink hero with the one lime action, then « Construire ma liste » drawn as a line of five stops (statuses read in
  this browser only, `guideCard`), then the four doors as tinted tiles.
- **Search page.** Every filter of sprint H is kept (red team RS9); the dropdowns are pills, the chosen ones in ink; result cards
  are white tiles keeping the zone's edge (never the accent); the map and the list are unchanged.

## Neo Brutalism, design version 3 (owner, 2026-11-22)

The owner picked version 3 among four directions drawn on a canvas, for the whole site at once. Only the look changed: every
block, rule, text and check of the earlier sprints stays.

- **Owner's answers.**
  - Intensity « équilibré »: thick ink edges and hard offset shadows everywhere. Tilted badges and capitals only on the home
    and on the search cards. Data pages and tables stay straight.
  - One bright yellow call to action per page (`--cta` #FFD93D, ink text). Zones keep their meaning, in a more vivid tone, with
    their shapes.
  - A brutal dark theme: near-black ground, cream edges and shadows, the same tiles slightly dimmed.
  - Space Grotesk everywhere. Motion: only the press of a button, nothing under « reduced motion ».
  - « L'essentiel »: a white card with a 4 px edge and an 8 px shadow. The access cell is peach (coral first; the owner
    switched to peach after the review), the robustness cell pale violet, the others pale yellow.
  - The logo is a sticker. Links are ink with a thick underline. Selected states (open tab, chosen filter, current menu entry)
    are pale violet `#C4B5FD` with an ink edge.
  - On a phone, the profile bar folds to one line (profile, zone counts by their marks, a « ! » when the list has no sure safety)
    and opens on a tap.
  - Secondary text reads at 14 px on a phone; the budgets moved by one screen: formation page <= 14 phone screens, search
    <= 13, tabs within 2.2 screens (red teams X7, MB5).
- **Tokens** (`style.css`): `--edge`, `--bw` / `--bw-big`, `--sh` / `--sh-big`, `--select`, `--tile-peach` / `--tile-yellow` /
  `--tile-violet`.
  - The `--paper-*` reading tokens are re-pointed inside every coloured tile, so its text stays ink in both themes.
  - Three radii (4 px, 8 px, pill) and five sizes, as before (X9).
  - The dark accent `#e033ff` (focus ring) is at least 60 apart from every zone, route and ramp colour (VI2).
- **Red team `redteam_design.py` (DE1-DE10).** A design score out of 100, from measurements only.
  - 56 points read in the stylesheet:
    - tokens and contrast: ink on every tile >= 4.5, edges and focus ring >= 3, dark blocks equal;
    - fonts: Space Grotesk only, latin + latin-ext, licence, no dead file;
    - motion: the press only under `no-preference`, no transition;
    - intensity: tilts and capitals only on the allowed selectors;
    - shadows: no blur anywhere;
    - one call-to-action colour;
    - links and selected states.
  - 44 points measured in Chromium (nightly suite) on seven pages × phone light / dark, 320 px, wide light / dark:
    - JS errors and the press effect;
    - horizontal scroll;
    - contrast of every rendered text;
    - 44 px controls;
    - exactly one yellow action where one is expected;
    - the font loaded;
    - the dark edges.
  - DE10 seeds 22 design bugs; each is caught.
- **Score (owner's rule).** 0.6 × the measured score + 0.4 × an independent screenshot review must reach 90, and the review
  alone 80.
  - The review is `scripts/design_review.json`. Each round, a reviewer agent that saw only 21 screenshots, never the code,
    scored 10 classic UX criteria out of 10, each with its reason.
  - Rounds 73, 71, 78, 79, 82, 83. Each fixed what the previous one found: the profile bar, nested boxes, capitals on data pages,
    soft callouts, dark glare, the count badge, container widths, info boxes without shadows; round 6 (after the merge): the access
    cell stacked under 480 px, a stronger « aucune sécurité » alert, five distinct Observatoire dashes, one spelling of « Autres
    paires », the step tracker's next step in peach, one notice family.
  - Measured 100/100. Design score 0.6 × 100 + 0.4 × 83 = **93.2/100**.
- **Found on the way.**
  - The browser run caught zone pills with white text on a light fill in the dark « L'essentiel » (fixed).
  - X7 already failed on `main` (formation page 13.4 screens of 13: the data grew). It is fixed with the new spacing.
  - Codex: the folded phone profile bar lost the keyboard focus when it opened (it is redrawn). The focus now returns to its
    button; DE11 checks the code and DE8 presses Enter then Space on it in the browser.

## Nightly browser checks (owner, 2026-11-19)

The CI runners have no browser, so every red-team check that opens the site in Chromium (phone screens, dark mode,
headings, page lengths, the map, the speed budgets) **skips itself** in the `suptracker` workflow. Three of them failed on
`main` without anyone seeing it.

- `scripts/browser_nightly.py` runs the browser checks of the 20 red teams that have one (`SUITE`), on the committed
  warehouse, each through the red team's own `run()` (real warehouse, browser on, restricted to those checks when the red team
  allows it). Any failure, any SKIPPED browser check, any browser check that did not run, a crash, or a missing Playwright,
  Chromium or warehouse fails the run (exit 1). It writes a Markdown report.
- `.github/workflows/suptracker-browser.yml` runs it every night at 02:23 UTC on `main`, and by hand (Actions >
  suptracker-browser > Run workflow). It installs Node 22, Playwright 1.56.1 (the version the checks were written with,
  found by `require` from any folder through `NODE_PATH`), axe-core 4.14.0 (red team A4's WCAG audit of every page) and
  Chromium with its system libraries, on a runner pinned to `ubuntu-24.04`.
  - On failure it opens the issue « Contrôles navigateur en échec » (or comments on it) with the report: GitHub e-mails the owner.
  - When the checks are green again, it closes that issue with a comment.
- Red team `redteam_navigateur.py` (BN1-BN5):
  - every red team with a `--browser` switch is in the suite, and every listed check is a browser check (its title says
    « browser », its body skips without one);
  - the verdict (failure, skip, absence, crash) and the setup failures;
  - the workflow's triggers, pinned version, `NODE_PATH`, issue steps, permissions and time limit;
  - a mutation test (17/17), including a floating or unsupported runner image.
- Audit of 2026-11-23: the nightly had never run a check. `ubuntu-latest` had moved to Ubuntu 26.04, where Playwright 1.56.1
  cannot install Chromium, so every night failed at installation. Run by hand, the suite found three real regressions, all fixed:
  - G11: the robustesse gauge (« exposée ▢▢▢▢▢ robuste ») was 235 px wide in a half-width tile and pushed the phone page to
    439 px. Its five cells now stay together and its two words wrap only where room lacks. In the phone's half-width summary
    tile, where the level word is written just above, the cells stand alone, so the tabs stay within 2.2 screens (MB5); a
    two-row gauge in every search card pushed the phone search page past its 13 screens on GitHub's runner (X7).
  - X7: a formation page reached 14.3 phone screens (budget 14). When the formation's own report already gives the student's
    bac général figure, « Selon votre bac » folds the national detail by pair (« Le même détail pour tout le groupe de
    formations, en France »); nothing is removed. The page measured falls to 12.7 screens.
  - Z5 failed through the same overflow.
  - Scroll: the site is one document, so a new page kept the previous page's scroll (Mes vœux opened 3,400 px down). Each
    history entry now keeps its own position: a new page opens at its top, « back » returns where the student was.
    Red team U9 + U6 (phone).
- First full run (2026-11-19), all fixed before shipping:
  - CR8 waited a fixed 5 s on a cold server, clicked a mention box hidden in its dropdown since sprint H, and still expected
    three columns: it now waits for the map and the cards, opens the dropdown first and checks today's layout (filter bar
    above, list then map).
  - A4 had never run axe: the site's CSP (sprint Q2) refuses the injected script. Only the test browser bypasses it
    (`bypassCSP`), the site is unchanged.
  - axe then found a real WCAG 2.5.3 (« label in name ») failure on every page. The profile bar's two links and the header
    chip had an `aria-label` that replaced their visible text. They now keep their visible text as their name, with the
    explanation as hidden text (`sr-only`). Red team U3 checks it, with one more mutant (U8 45/45). axe finds nothing on
    any page, on a phone in light mode and on a wide screen in dark mode.


## Observatoire (owner, 2026-11-19)

`#/observatoire` (menu « Comprendre » on a wide screen, « Plus » on a phone) gives three national overviews of the published
SIES figures, read for nobody: `GET /api/observatoire` takes no parameter and is shared-cached (`observatoire.py`).

- **Les vœux par place, 2022 → 2025.** Per type of diploma (the map's types, `carte.diplome_of`) and campaign: the main-phase
  vœux SUMMED / the places SUMMED over the formations that publish both (places > 0), the MEDIAN of the official access rates
  (never recomputed) and the number of formations, since the offer changes (FCIL 117 → 480). A type is followed only with at
  least 20 formations in every campaign (27 types). The chart shows five types at most, each with its own dash and a ramp shade
  that keeps 3:1 on the card; the table lists them all. Vœux are not people, and many vœux per place is not a low chance (the
  page reuses `tension.PRUDENCE`). Real data: the vœux per place rose in 21 types of 27 (BUT 17.8 → 22.0, engineering schools
  29.5 → 36.2; BTS 13.7 → 12.4).
- **Où la demande est la plus forte (latest campaign).** The same ratio per académie and type (or all types), with its counts;
  no figure under 5 formations or 100 places. SIES spells Besançon two ways (« Besançon » 2022, « Besancon » 2023-2025): labels
  are folded, the accented spelling is shown. On the map, a metropolitan académie sits at the mean position of its
  formations; Paris, Créteil and Versailles are one Île-de-France bubble (the ratio of their summed counts, from the server),
  each keeps its table row; overseas académies and « Etranger » are listed apart. Bubbles: four classes from the quartiles of
  the shown values, radius AND shade; the coastline is a coarse landmark, never data.
- **Rester près de chez soi ou partir loin (latest campaign).** The néo-bachelier admits from the formation's académie
  (`acc_aca_orig`) / all néo-bachelier admits (`acc_neobac`), both summed (people). SIES publishes it for néo-bacheliers only:
  the page says so. No figure under 100 admits or 5 formations; a row with more same-académie admits than néo-bacheliers would
  be left out (none in 2022-2025; `pct_aca_orig` = their ratio on every row). Types under 20 formations are folded.

The page is app-only (no indexable twin, not in the sitemap), like « Comprendre l'appel ». Red team
`scripts/redteam_observatoire.py` (OB1-OB8): SQL re-derivation of every figure, a crafted warehouse (two spellings, Île-de-France,
places 0, an incoherent row, a type missing a campaign, overseas, an académie without a position), the page in Node on hostile
data, wording, wiring, and 27 mutants, all caught.

### Who the admits are (owner, 2026-11-19)

Three more sections on `#/observatoire`, from `observatoire.profils` (same answer, same cache, no parameter). Published counts are
summed per type over coherent rows; they count people.

- **Filles et garçons.** Girls among all admits (`acc_tot_f / acc_tot`) beside girls among the confirmed vœux
  (`voe_tot_f / voe_tot`: vœux, not people), latest campaign. Each row is a dumbbell: a hollow mark for the vœux, a filled one
  for the admits. The page computes the largest gap among the types with at least 20 formations (7 points on real data) and
  prints it, never a typed figure. Real data: 56.3 % of admits are girls; 28.6 % in engineering schools, 85.4 % in health.
- **Bac général, techno ou pro.** `acc_bg|bt|bp / acc_neobac` (néo-bachelier admits only, said), rows whose three counts add up
  (all of them), sorted by the general share. Route colours are the `--voie-*` tokens, named in the legend. « Rare », never
  « fermé ». BTS: 37.3 % techno, 44.7 % pro.
- **Les mentions au bac des admis.** Five mentions over `acc_neobac`, SIES's own denominator, first and latest campaigns. In
  2022, 356 rows publish one admit fewer in their mentions than in `acc_neobac` (456 admits). They are kept: leaving them out
  moved engineering schools from 30.7 % to 27.0 % « très bien ou plus ». A row whose mentions exceed `acc_neobac` is left out.
  Each mention is a shade of the neutral ramp. The page says this is neither the level required nor a chance, and that no
  mention is published per bac series.

Every section shows the 10 types with the most formations (a fixed rule, never a figure), in its own order, and folds the
rest. No figure appears under 100 admits or 5 formations. Red team OB9 to OB11:
- OB9: SQL re-derivation, and on real data every 2022 row is kept;
- OB10: a crafted table checks the incoherent rows and the one-admit gap;
- OB11: the page runs in Node on hostile data.

The mutation test catches 43/43 mutants.

### The Observatoire on search engines (owner, 2026-11-20)

`/observatoire` is a real page, like `/formation/<code>`. It has its own title, meta description, canonical address and a
schema.org `Dataset` JSON-LD (2022/2025, France, based on the SIES dataset of `sources.py`). Inside `<main id="view">`, the server
renders every table of the app page: vœux par place, demand per académie, same-académie admits, girls, bac routes and
mentions. These are the figures of `/api/observatoire`, so the page reads without JavaScript. The caveats are the same as on the
app page:
- past campaigns, never chances;
- vœux are not people;
- « rare », never « fermé »;
- neither the level required nor a chance.

The address is in the sitemap and has the `PAGE` cache policy. The app boots on it (`pathRoute`) and keeps the server summary
while its data loads.

Red team `redteam_seo.py` G12 checks that the page equals the API table by table, along with the head tags, the JSON-LD, the
caveats, labelled cells, one h1, hostile labels escaped, the cache and the loading rule. Eight new mutants are caught, and G1
and G7 cover the sitemap and the router.

### CI timings measured on every run (2026-11-20)

With `--shard`, `tests/conftest.py` prints a line `measured-durations {...}` for each CI shard. The line gives the seconds per
test file, setup with its module fixtures plus call plus teardown, summed over the workers. `tests/durations.json` is refreshed
from these lines rather than guessed, so the five shards stay balanced. On 2026-11-19 one shard took 43 of its 45 minutes.
Refresh rule: take each file's MINIMUM over several CI runs, never one run. A file's measured time includes the shared synthetic
warehouse when that file happens to be the first of its shard to need it: about 400 to 600 seconds that land on a different file
in each run. Examples: `test_securite_large` measured 17 then 529 seconds, `test_recherche` 411 then 42. A table from a single run
therefore moves those seconds around. On 2026-11-20 the first single-run refresh still left one shard at 38 minutes (shards
19 to 38 minutes). The minimum over three runs removes that build time from every file. Every shard then plans the same 3,970
seconds of its own work plus one warehouse build.

## Préparer mes projets de formation motivés (owner, 2026-11-20)

Sprint 1 of the 2026-2027 plan: the « projet de formation motivé » is the most stressful part of the vœux. The page `#/projet`
(tab « Mes vœux », linked from the list) shows, for each vœu of the stored list, what the formation itself publishes on its live
Parcoursup fiche (`projet.py`, `/api/projet/<code>`, read through `grilles.for_formation`):

- its expectations (« attendus » nationaux, then the formation's own), split on the fiche's line breaks, words untouched;
- what its jury examines: every criterion of the detailed grid with its field and the field's weight, from the most important to
  the least (importance as printed, then the fiche's own order): reordered only, never merged, scored or rewritten;
- its advice to candidates; the campaign of the fiche, the day it was read, « la fiche fait foi » and its link.

A formation whose fiche could not be read says so and links its Parcoursup fiche (an https parcoursup.fr address only). The site
never writes the project: no model text. The student ticks the criteria the draft covers and writes the draft in a text field;
both stay in this browser (localStorage key `projet`, read back through `projetLoad`, which drops any hostile shape and cuts a
draft at 20,000 characters) and are NEVER sent: the page requests `/api/projet/<code>` per vœu and nothing else. The counter
counts characters as a person does (an accent or an emoji is one) against 1,500 characters, spaces included, the usual limit
per Parcoursup's and Onisep's guidance, and says that the limit Parcoursup shows for each vœu prevails; a warning appears only
beyond it. The answer is the same for everyone (one code, no profile): publicly cached, no audience event; the page view is in
the closed route lists. The privacy page says the drafts and ticks stay in the browser.

Measured on the warehouse: 94.5 % of a sample of 1,000 latest-campaign formations show their fiche with the jury's criteria; all
have at least a link to their fiche. Red team `redteam_projet.py` (PJ1-PJ8: an independent re-derivation of the answer, the
route, the card's escaping and wording, browser-only storage, the counter, entry points; 26 mutants).

## Solidité avant le pic (sprint 3, owner 2026-11-21)

Three things that would break during the January-March vœux peak, made solid before it.

**Room in the warehouse.** `data/suptracker.duckdb` was 93.9 MB for a 95 MB budget (GitHub refuses a file over 100 MB), and each
SIES campaign adds about 8 MB. Two changes bring it to about 71 MB:

- the six raw staging tables only the red teams re-read (MonMaster, InserSup, Inserjeunes lycées and CFA, IPS, IVAL: 16 MB) are
  moved at the end of the build into `data/sources_brutes.duckdb` beside the warehouse (`staging.py`): same names, same rows,
  committed by the data workflow, kept out of the Vercel bundle (`.vercelignore`); the red teams read them through
  `staging.relation()`, which also reads an older warehouse that still holds them;
- `mart.peer_rank` no longer repeats its group's distribution (n, p10 to p90, unstable) on each of its 446,752 rows: the
  formation route joins `mart.peer_distribution` when it reads them (6 MB less, the same answer);
- DuckDB never shrinks a file, so the blocks of every table dropped during a build stayed in it: the build now ends by copying
  the warehouse into a fresh file (`staging.compact`, `COPY FROM DATABASE`, 3 s).

The data workflow checks the side file's size and warns as soon as the warehouse goes above 85 MB.

**The 2027 fiches.** Parcoursup opens the next campaign's fiches in December. The harvest reads three fiches first to check the site is open; it
now also reads their campaign. As soon as one shows a newer campaign than the stored readings, every fiche still read for
the older one goes to the front of the next runs (oldest reading first, once a day), instead of waiting for its 20-day refresh
(`fiches_grilles.newest_session`, `older_campaign`). A third of the fiches (7,735 apprenticeship offers SIES does not publish)
print no « analysent les candidatures en … » line: their campaign is now read from their capacity line (« 359 places en 2026 »).

**Hundreds of visitors at once.** `scripts/charge.py` starts one server process on the committed warehouse (127.0.0.1 only,
no analytics store) and sends N virtual visitors at once, each running a real visit: home, the search page's layer, a keyword,
a formation page and its indexable page, its zones for a profile, Mes vœux, the motivation page, a job page. It prints the
median, 95th percentile and slowest time per route and fails on any error:

    python scripts/charge.py --visiteurs 50

What it found (2026-11-21, one process, every request reaching it):

- the map layer and the badges were built once per warehouse, but not under a lock. On a fresh server, every first request
  built them at the same time: with 50 visitors, 40 layer requests waited more than 60 s. They are now built by ONE request
  (`carte.once`, a re-entrant lock); the others wait and share it;
- after the fix, 50 simultaneous visitors (500 requests): no error, 39 s in all; the map layer 3.4 s at the 95th percentile,
  « Où je me situe » 9.8 s, Mes vœux 14.4 s;
- 300 simultaneous visitors on ONE process (3,000 requests): 12 requests a second, 168 answers later than 60 s (650 before the
  fix). One request alone takes 0.7 s (« Où je me situe »), 0.4 s (Mes vœux), 0.3 s (a formation page).

On Vercel each instance runs such a process and new instances start with the load; the shared-cached answers (the map layer,
a formation page, a profile's zones without an average) are served by the CDN without reaching them. Mes vœux and the search
words are never shared-cached (personal list, audience event): they are the load that always reaches a server.

Red team `redteam_solidite.py` (SO1-SO8): staging moved and read back, compaction keeps every row, the size budget, the
benchmark re-derived independently in pandas (crafted and on the warehouse), the Vercel bundle, the load test's safety, docs,
one build per warehouse under concurrency (SO9); 22 mutants. Red team `redteam_grilles.py` GR11 covers the campaign switch.

## Serai-je accompagné ? La formation me plaira-t-elle ? (sprint 4, owner 2026-11-21)

Two worries the site said nothing about. Both answers come from what each formation prints on its live Parcoursup fiche.

**Disability support** (`handicap.py`, card « Situation de handicap : être accompagné » in « Réussir et poursuivre »). The fiche's
tab « Contacter et échanger avec l'établissement » is now read too (reader version 4, `fiche_parse.contact`):

- the callout « Sur l'accompagnement pour les situations de handicap », verbatim;
- whether a « Référent handicap » line gives a contact: yes, « néant » (no), or no line (not said);
- the paragraphs of the establishment's « Informations supplémentaires » that speak of disability, with their http(s) links.

The contact itself is never stored or shown: an address may name a person. The card says the fiche gives one and links the
fiche. It never says the place is « accessible » or « adapté ». The site never asks the student about a disability: the card is
the same for everyone.

**Immersions and mini-stages** (`immersion.py`, card « Découvrir la formation de l'intérieur » right after the open days in
« Y entrer »). No open data lists immersion days, but 1,893 formations write of them in their own fiche texts (2,213
sentences, 2026-11-21): their advice, their own expectations, their jury's criteria, their notice and the establishment's
information. The national expectations are left out: they are shared by every formation of a mention. Each sentence naming an
immersion, a mini-stage, « cours ouverts » or « étudiant d'un jour » is quoted verbatim with where it was found (two shown,
the others folded). The card never computes a date or promises a day: it says to ask the formation. It also says when the fiche
gives a student ambassador's contact, never the contact itself.

The reader's version change makes the harvest read every fiche again: the disability and ambassador parts appear as the daily
runs reach each fiche (about four days); the immersion quotes are there at once. Red team `redteam_handicap.py` (HA1-HA8):
an independent BeautifulSoup reading of the 9 saved fiches, privacy on hostile fiches (no address or phone read, harvested,
built or served), hostile links and « néant », the build round trip, every quote re-derived on the real harvest, the cards'
escaping and wording, the plumbing; 29 mutants.

First real run (2026-11-21): 15,455 fiches read with the « Contacter » tab (all print a referent line; 4,070 a student ambassador;
1,680 with the establishment's own disability paragraphs, 882 links, none carrying contact details); immersion quotes for 2,098
formations. 10,282 fiches still read by version 3 are re-read by the daily runs. The re-derivation matches keywords as whole words,
like the build: an address « …/stage-dimmersion/ » is not a sentence about an immersion.

## Vérifier et confirmer ma liste (sprint 5, owner 2026-11-21)

Before the Parcoursup deadlines, « Mes vœux » shows a card « Avant de confirmer sur Parcoursup ». It lists what SupCompass can
check, each line with its status in words (Fait / À vérifier / À savoir):

- **the number of vœux**, compared with the rules the OFFICIAL calendar prints. `calendrier.regles` reads them with one fixed
  rule each: « jusqu'à 10 vœux », « 10 vœux supplémentaires pour des formations en apprentissage », sous-vœux for some
  formations, apprenticeship vœux still possible after the confirmation day. A rule is served only when every version of the
  PDF prints it identically; otherwise the card says to check parcoursup.gouv.fr;
- **a common entrance exam**: a vœu whose Parcoursup labels name one (Puissance Alpha, Avenir, Geipi Polytech, SESAME, Advance,
  ACCÈS, or « concours commun ») may count as a sub-wish on Parcoursup (`liste.concours`, reusing `jpo.concours_of`).
  « Préparation aux concours » is not an exam. SIES's count-based pools are a deduction and are never used:
  SupCompass cannot know how Parcoursup groups a vœu multiple;
- **the map of formations**: a vœu absent from the latest cartographie session is to be checked on Parcoursup
  (716 latest-campaign formations on 2026-11-21);
- **a sure safety** (the list's own reading, terminale only), **the motivation drafts** written in this browser (sprint 1);
- **the two dates**: the last day to formulate and the last day to confirm, from the calendar (« 1er avril »), with the days
  left and the agenda (.ics) link.

The card never says the list is valid: SupCompass does not see the Parcoursup file, and every vœu is confirmed on Parcoursup.
`/api/liste/verifier?ids=` (`liste.py`) receives the list's codes only, is never shared-cached and records no audience event.
Red team `redteam_liste.py` (LI1-LI7): an independent reading of the calendar's rules, an independent re-derivation of the facts
(crafted and 600 real codes), the route, the card's statuses, escaping and wording, the page's wiring; 20 mutants.


## BUT par spécialité, parcours en apprentissage (owner 2026-11-21)

The Parcoursup map of formations writes a BUT's mention as the parcours it opens, then the specialty, each item « BUT - <name> »
(« BUT - Marketing digital, e-business et entrepreneuriat,BUT - Techniques de commercialisation »). An apprenticeship offer often
opens only some of the parcours of the IUT's initial formation, so its labels differ from it. Before this change, 2 offers kept the
raw list as their mention (Auxerre 10802, Aix-en-Provence 2710) and 34 stayed listed apart although their IUT teaches the same
specialty in initial training.

- **The specialty** (`carte.but_specialite`, one fixed rule): every item starts with « BUT - », exactly one is a BUT specialty SIES
  publishes in its latest campaign; it becomes the mention, the other items are the parcours (as printed, spaces normalised, order
  kept). Anything else (no specialty, two, an item of another diploma) keeps the labels as before.
- **The attachment**: a BUT apprenticeship offer is attached to the initial BUT formation(s) of the SAME specialty at the SAME UAI
  (the owner's merge rule, 2026-11-09, with the specialty as the mention), never across IUTs; SIES's own apprenticeship rows are
  not initial. 127 of the 135 BUT offers of the 2026 map are attached (95 before); the 8 left are at an IUT without that specialty
  in initial training. An offer that opens only SOME of the initial formation's parcours is attached all the same (owner,
  2026-11-21), its parcours named on the CFA line.
- **The parcours** open in apprenticeship are shown on the CFA line (« Aussi en apprentissage » on the search card, « Et en
  apprentissage ? » on the formation page) and on an offer listed apart, each name quoted (a parcours name may hold a comma).
- **The mention filter**: SIES names three specialties with their parcours (Carrières sociales, Génie biologique, Information
  communication: 15 mentions); `carte.groupe_of` groups them under the specialty (any case of « parcours »), each formation keeping
  its own label: 24 BUT groups instead of 36.
- Checked: all 135 offers are apprenticeship ones (their fiche: « les frais sont à la charge de l'employeur »). Three initial BTS
  formations print BUT parcours in their Parcoursup mention (Laval 6194, 6195; Lempdes 23461): they are classed from SIES, unchanged.

Red team `redteam_but.py` (BU1-BU7): an independent reading of the rule on hostile labels, a crafted warehouse checked against a
table written by hand, every real BUT offer re-derived (the owner's two examples included), the grouping, the page (Node), the docs;
17 mutants. The map red team's C9 / C10 re-derive the BUT rule on their own.

## Types en liste : les offres BTS en apprentissage sous leur spécialité (owner 2026-11-21)

The Parcoursup map of formations files an initial formation under SEVERAL types when it belongs to several families
(« Formations aux métiers de l'hôtellerie restauration,BTS - BTSA - BTSM »), and its apprenticeship offers under one
(« BTS - BTSA - BTSM »). The reading of an offer (its type and mention, `carte.label_votes`) and its attachment to the initial
formation of the same establishment both compared the WHOLE type label, so 607 BTS offers kept their raw label as their mention
(« BTS - Management en hôtellerie restauration », « BTS - Services et prestations des secteurs sanitaire et social », « BTSA -
Aménagements paysagers », « BTS - Economie sociale familiale », the five « Métiers de l'audio-visuel » options) and stayed
apart from the initial formation of their lycée.

- **Reading** (`carte.part_votes`): an offer whose two labels no SIES formation carries as a whole takes the reading of the SIES
  formations whose type LIST contains its type, with the same mention label, only when they ALL read the same (a split
  reading keeps the raw label, as before). On the 2026 map: 607 BTS offers, no other type.
- **Attachment**: same UAI, the offer's type is ONE of the initial formation's types, same mention label and same reading
  (the owner's merge rule of 2026-11-09, read on each part of the list); SIES's own apprenticeship rows are never initial.
  153 more offers are attached (2,567 of 11,251).
- **Filter**: the BTS mention filter has 118 groups instead of 127; every group is a BTS mention SIES publishes.
- Checked first (owner's question): elsewhere, the offers listed apart are at CFAs without an initial formation of the same
  kind (DCG, DEUST, CS/CSA, sport, social work), not a label mismatch. Grouping BTS options, prefixes such as « DEUST - » and
  BPJEPS mentions were proposed and not chosen.
- Red team `scripts/redteam_types_liste.py` (TY1-TY6): a crafted warehouse against a table written by hand, every real offer
  re-derived, the filter, docs, 10 mutants. The map red team's C9 / C10 re-derive the rule on their own (`rt_reading`).
- **List separator (2026-11-26).** The cartographie export now joins a formation's types and mentions with « | »
  (« …hôtellerie restauration|BTS - BTSA - BTSM »), where it used « , ». Every rule reads the comma form, so
  `harmonize.build_cartographie` writes « | » back as « , » in `type_formation` and `mention_lib` (`CARTO_LISTS`), for every
  session: the format changes, the labels are the ones read before. TY6 builds a crafted export with each separator and
  requires the same table.

## Filtre des mentions allégé (owner 2026-11-21)

The search page's mention filter listed every published label: 134 professional titles (76 with one or two formations), 75
double-licence pairs, each BTS option apart, BPJEPS mentions one by one, acronyms such as « DEUST - » or « DSP - DSP - » in the
names. The owner chose to group them (« lance le point 1 », then « ajoute les points 2 et 3 avec tes reco »). Only the GROUP a
formation is listed under changes: every formation keeps its own label on its card and page.

- **Professional titles by official domain** (`domaines.py`, `core.fp_domaine`, built from the RNCP export already fetched by the
  `suptracker-rncp` workflow): the NSF code (nomenclature des spécialités de formation) the RNCP fiches of the SAME title print
  (`robustesse_formation.cert_title`, format only). Active fiches first, else the expired ones; one NSF group (3 digits, letter
  suffix dropped) = that group; several groups of one sub-domain = the sub-domain's own plurivalent code (230, 310, 320…); else
  « Autres titres : plusieurs domaines » or « Autres titres : domaine non publié ». The labels are the export's own. On the 2026
  map: 134 titles in 34 groups (90 one group, 17 plurivalent, 21 several domains, 6 without a fiche).
- **Options and spécialités**: the options of one BTS or certificate share its group (« Métiers de l'audio-visuel », « Maintenance
  des systèmes », « Technico-commercial », « Aéronautique »); a BPJEPS / DEJEPS « Spécialité X - Mention Y » is listed under X
  (sport: 14 groups -> 5). One fixed cut on « option / opt. / opt : / - Spécialité », for these three types only.
- **Prefixes**: a closed list of acronyms (BTS, BTSA, DEUST, CS, CSA, DSP, BPJEPS, DEJEPS, repeated ones included) and the
  « - en apprentissage » suffix are left out of the group name, for the types that print them only.
- **Double licence by discipline**: a double licence is listed under EACH of its two disciplines (`carte.groupes_of`, the layer's
  `groupe2`, the page's `carteGroupes`): 32 disciplines instead of 75 pairs; its count appears in both.
- Red team `scripts/redteam_filtres_mentions.py` (FM1-FM7): a table of labels written by hand against an independent reading, a
  crafted RNCP export for every NSF case, every real title re-derived by an own reader, the filter and the layer counted against
  each other, the page in Node, docs, 20 mutants.

## Évolution de la cohorte in colour, with the student's own curves (owner, 2026-11-22)

The owner found the evolution page's grey charts unreadable and asked for the student's own curves over the years.

- **Colours.** A categorical set `--k1..--k4` and a mention ramp `--m1..--m5`, defined in every theme block (print takes the
  light values).
  - k1 is navy in light, cream in dark; k2 raspberry; k3 sky blue; k4 is the neutral reference.
  - The mention ramp runs from espresso (TB félicitations) to sand (sans mention), in the same order in both themes. « Non renseignée »
    stays grey. The first legend item sits on top of each bar; shares >= 12 % are printed on a chip inside their segment.
  - Every colour is >= 60 (RGB) away from the zones, bac routes and accent, so a chart never borrows a zone's meaning.
  - Lines are >= 3:1 on the card. Colours stay apart under deuteranopia, protanopia and tritanopia (Machado 2009), and each line
    keeps its own dash. Stacked bars and their swatches carry the ink edge.
  - Bac routes keep their own `--voie-*` colours.
- **« Vous parmi les admis »** (`mentionEvolutionCard`, `mentionYears`). Year by year, the share of néo-bachelier admits (mention
  known) with the student's mention or lower, and the share strictly lower. Both are computed from published counts.
  - With an average, the page adds the estimated share below it: R5's reading (curve centred in the band; the uniform spread in
    the tooltip).
  - All bacs, since mentions are not published by series. Hollow points below 20 admits.
  - Computed in the browser: the average never leaves it. Outside terminale there is no card; without a profile, a link to
    « Mon profil ».
- **The pair, year by year** (`pairByYear`, `rapports.lineage_pairs`, `/api/lineage` → `rapports`).
  - A year with the formation's own cross-checked report uses that campaign's bac général table: the pair's line, else
    « Autres ». An unknown pair label, or a table without either line, gives no point that year.
  - Other years use the formation page's estimate (similar formations, then the national group).
  - A published point is a square, an estimate a diamond, never both the same year. A key under the chart says which is which.
  - On real data, own pair tables exist only since 2024 (290 formations in 2024, 6 670 in 2025). 243 lineages have two published
    years.
- **Red team** `scripts/redteam_evolution.py` (EV1-EV12):
  - tokens; colours (distance, contrast, colour-blind ΔE); wiring;
  - the mention reading against an independent Python reading (crafted and 40 real lineages);
  - the pair against an independent pick (crafted and 12 real lineages); the API on a crafted warehouse and on real reports;
  - privacy and words; accessibility; browser (light, dark, phone, 320 px, four profiles);
  - a quality score; 29 mutants; docs.
- **The student's own curve** is drawn heavier, bold in its legend, with « vous » / « votre bac » at its last point (placed clear of the
  other lines). The two personal cards come first, under one sentence with the official access rate of the first and latest campaign.
  A bac techno or pro profile gets no pair card; a visitor without a profile gets a short prompt. Phone charts are taller.
- **Six context curves** (owner, 2026-11-22, « lance les 6 propositions »; `evolution.py`, `/api/lineage` → `contexte`):
  - *Access rate* with, behind it, the middle half (P25–P75) of the formations of the same `fil_lib_voe_acc` that campaign (>= 20
    formations), and after the last year the next campaign's range from `prevision.py` (sprint 5's access-rate range), its tested
    coverage printed as measured.
  - *Votre bac, année par année* (bac techno / pro): the formation's own report line that campaign (`pickVoie`: the route's line,
    else « Autres », never beside an unknown label), else the route's proposal rate; squares for the report.
  - *Vœux par place* (tension.py's ratio) with the median of the same type; the « Forte demande » threshold (the type's 90th
    percentile) in words; tension's caution.
  - *Jusqu'où la liste a été appelée*: appel.py's capped depth, « toute la liste » named.
  - *Quand arrivent les propositions*: the three published cumulative shares, zero-admit campaigns left out.
  - Red team EV13-EV18: independent quartiles and depth on crafted and real campaigns, the page's cards in Node, 12 more mutants.
- **Quality score** (EV10): 0.6 × the measured checks + 0.4 × an independent screenshot review (`scripts/evolution_review.json`).
  It must reach >= 90, and the review alone >= 80. Nine fresh reviewers in all (69, 76, 75, 75, 78, 80, 80, then 77 and 82 once the six
  context curves were added): 0.6 × 100 + 0.4 × 82 = 92.8.

## One figure per question (audit PR 2, 2026-11-23)

The audit's four testers each met a formation printed with several neighbouring percentages under similar names. On one licence
they read « Bac général 41,2 % » on the search card and « Bac général 14,1 % » on the formation page. They also read « Votre
mention parmi les admis 43 à 89 % » on the card against « 81,1 % – 100 % » in Mes vœux. These were different figures under one
name:
- a report's access rate per bac against the ministry's proposal rate, every phase;
- a [strictly lower ; lower or equal] range against the bac général's exact bounds.

A name now always means the same figure:

| Name | Figure | Where |
|---|---|---|
| Taux d'accès de ce bac | the formation's own cross-checked report of the latest campaign (en position / confirmés over the bac's lines), else the site's estimation (starred), a masked table « non publié » (`carte.bac_lines`) | search card; « Selon votre bac » on the formation page, first column (`/api/formation` → `bacs`) |
| Propositions reçues, toutes phases | the ministry's proposal rate of the route (every phase, every candidate of that bac) | « Selon votre bac », second column |
| Admis avec votre mention ou moins | the zone's reading with no average: the series' exact bounds (« bacs généraux admis »), else the all-bacs share (« tous bacs ») | search card, Mes vœux, Où je me situe |
| Admis sous votre moyenne | the R5 range of the average's position, an estimation | the same places, with an average |
| Vos deux spécialités | the formation's report line, else similar formations, else the national group (`dblFigure`) | search card, Mes vœux, and L'essentiel's « Pour votre profil » |

One function draws each figure (`bacAccesHtml`, `mentionShareOf` + `mentionShareTxt` + `mentionWho`, `dblFigure`). The old
names (« Votre mention parmi les admis », « Taux de proposition pour vos deux spécialités (cette formation, estimation) ») are
gone.

Red team `scripts/redteam_chiffres.py` (CH1-CH5, `tests/test_chiffres.py`):
- **CH1**: the shared renderings and names, read statically.
- **CH2**: the formation answer's `bacs` equals the card's source for 25 latest-campaign formations; none on an older page.
- **CH3**: the card's share (Node twin) equals what Mes vœux prints on 240 real rows, for bac général, techno and pro.
- **CH4**: in a browser, a real licence found through the search page shows the same three figures on the card, on the
  formation page and in Mes vœux (nightly suite).
- **CH5**: 13 seeded bugs, all caught.

## Plain words everywhere (audit PR 3, 2026-11-23)

The four testers of the audit all met jargon the earlier language red team could not see. Some came from the code; others
came from data printed as is:
- column abbreviations « (PP) »;
- « cohorte finale »;
- a « cod_aff_form » column heading;
- « 4 an(s) » and « n<10 »;
- the internal gate name « Atypique / prérequis non alignés »;
- a search chip « Reconnu : licence »;
- specialty codes « MATHS + SES »;
- reports' own labels « Autres doublettes » and « Msgn/ Mercatique & Droit et Economie ».

| Before | Now |
|---|---|
| (PP) / (PC) | (phase principale) / (phase complémentaire), in the page and in the server's labels |
| Admis (cohorte finale) | Admis (toute la campagne) |
| cod_aff_form | Code Parcoursup |
| 4 an(s) | 4 campagnes |
| n<10 | moins de 10 admis… |
| Atypique / prérequis non alignés | Peu courant avec vos spécialités |
| Part de destination / Indice | Où vont les admis ayant vos spécialités / Par rapport à la moyenne |
| Reconnu : licence | Mot compris : licence |
| Groupe : BUT Production | Groupe de formations du ministère : « BUT Production » |
| MATHS + SES | Mathématiques + SES (`SPE_SHORT` = the vocabulary's short names) |
| Autres doublettes | Autres paires de spécialités (`rpLabel`) |
| Msgn/ Mercatique & Droit et Economie | Management (Mercatique) & Droit et Economie (`rpLabel`) |

« Néo-bacheliers » and « phase principale » stay: they are Parcoursup's own words, explained on the page.

Report labels change on screen only. Every rule (the student's line, « Autres », the pair key) still reads the published label or
its key.

The language red team gains two checks:
- **LA9** reads the page strings and the server's labels for these words. It runs `SPE_SHORT` and `rpLabel` in Node, against the
  vocabulary and on real labels, and checks every place a report label or a specialty is printed. 11 new mutants bring the total
  to 37/37.
- **LA10** opens the real pages in a browser for a bac général and a bac techno profile, with folded blocks and tabs open:
  - home, profile, Où je me situe, Mes vœux, Calendrier, the job search, Première and the comparator;
  - formation pages with a STMG report and with « Autres » lines.

  It reads the text a student sees and finds none of these words (24 pages). LA10 joins the nightly browser suite.


## Nothing hidden without saying so (audit PR 4, 2026-11-24)

The audit found four silent gaps on the search page. Measured on the real warehouse before the change:
- **Paid private formations.** Their box was unticked by default until 18 December 2026 (shown since, with a « payant » badge), and the list did not say so. « école de commerce
  Lyon » found 24 formations, all paid, and showed none of them.
- **Acronyms and apprenticeship offers.** The offers listed apart are matched on their names in the browser. « BTS MCO » found
  none of the 988 offers its full title finds.
- **Apprenticeship words.** « apprentissage » was shown as « Ignoré », with a note saying the results were « sous statut scolaire ».
  The cards carried the apprenticeship badge at the same time.
- **Kept filters.** A filter kept from an earlier visit (a zone) gave 0 results, and nothing on screen named it.

What changed:
- Under the count, the list says « N formations d'établissements privés payants masquées — les afficher ». The count is the paid
  formations the other criteria keep (`carteHiddenPaid`). The button ticks their box again once the student has unticked it.
- `search.offer_terms` gives, for each word of the keyword, the typed word or, for an acronym or a known phrase, its tag's label
  phrases (`TAG_RULES` literals only, never fuzzy). `/api/search/codes` serves them as `terms`, and the page matches the offers'
  folded names on them (`carteOfferMatch`). « BTS MCO » and its full title now list the same 1,338 formations.
- A keyword naming apprenticeship is an option, like « internat ». The engine strips the word and says « Option : apprentissage ».
  It sets `apprentissage`, and the page keeps the formations offered in apprenticeship. The note now says where these offers come
  from: the Parcoursup cartographie, with no rate or zone.
- On entering the page, the filters that differ from their default are named once, with a reset: « Filtres gardés de votre
  dernière visite : … ». A shared link never shows it, and any change of filter clears it. A search with no result names the
  active filters, with the same reset.

The « Mot compris » chip now says the words typed (« ecole de commerce »), never the engine's tag name (« ecom »).

One more bug, found by the browser check: the testers' « Cannot set properties of null ». If the visitor left the page while the
map was still zooming, the map's last move redrew a list that was gone and saved invalid bounds. On the way back, « Bounds are not
valid. » replaced the whole search page. `draw` and `panel` now return when the page is gone, and only valid bounds are kept and
restored.

Codex's review found one more gap. « avec internat » is an option the engine applies to its own codes, but the offers matched on
their names skipped it: « BTS avec internat » let 7,138 offers without an internat through. `/api/search/codes` now says
`internat`, and the page applies it to every row (`KW_INTERNAT` = the engine's option values).

The browser check then showed why « Bounds are not valid. » could still come back. Two openings of the page close together both
loaded Leaflet, and the second copy did not recognise the first copy's bounds. Leaflet is now loaded once (one shared promise),
and the bounds are kept as plain numbers.

Red team `redteam_masque.py` (MQ1-MQ8):
- MQ1 checks the offer terms, and that an acronym finds exactly the offers its title finds (seven pairs on real data).
- MQ2 runs the page's twin in Node against a Python reading. MQ3 checks the apprenticeship option and the note.
- MQ4 checks the hidden paid count (crafted rows and the real layer) and its button. MQ5 checks the kept-filter notice.
- MQ6 checks all of it on the real page in a browser, phone included, leaving the page during a search too. It joins the
  nightly browser suite.
- MQ7 is the mutation test: 31 mutants, all caught. MQ8 checks the docs.

`search.py` changed, so the search index stored in the warehouse is rebuilt by the data workflow.

## Every workflow push survives a concurrent push (audit PR A, 2026-11-24)

On 2026-11-23 the warehouse rebuild was rejected by GitHub (« fetch first »). The official calendar fetch had pushed to `main` a
few minutes earlier. The rebuilt warehouse never reached `main`, which kept a warehouse older than its own open-day files, and red
team J9 failed on `main` and on every PR until the warehouse was rebuilt by hand.

Every workflow that commits now pushes through `scripts/git_push_retry.sh`: eight steps in seven workflows (the data rebuild and
its probe, reports, open days, calendar, student aids, fares, RNCP):
- it fetches the branch, replays the workflow's commit on top (rebase) and pushes;
- a push rejected because another workflow pushed meanwhile is tried again, up to 5 times with a growing wait;
- a real conflict (the same file changed on both sides) aborts the rebase and fails, with an error line. It never force-pushes.
  Workflows write disjoint paths, so this happens only if two runs of the same workflow overlap.

Red team `redteam_enregistrement.py` (EN1-EN5):
- EN1 reads every workflow: each committing step pushes through the script with its own branch, with no bare push and no force-push.
- EN2 runs the script on real git repositories (a bare origin, two clones, a server hook):
  - a push made meanwhile to another file is kept, and ours lands on top;
  - a push rejected once is retried and lands;
  - a conflict fails, with origin unchanged and the clone out of the rebase;
  - endless rejection fails after the configured attempts.
- EN3 checks the script's own guarantees, EN4 is the mutation test (9 mutants, all caught), EN5 the docs.
- EN6 (2026-12-21): a queued run starts from the branch's latest commit. GitHub checks a workflow out at the commit of its
  trigger. The daily harvest, queued behind a harvest started by hand, read the same profile files again from that old commit,
  and its whole day was lost on the rebase conflict. Each checkout of a committing workflow (12 in 10 workflows) is now followed
  by `git pull --ff-only` of the workflow's own branch; EN6 checks it, with 4 mutants (pull removed, another branch, a merge,
  the queue cancelled).

**CI: seven shards.** This PR's CI cancelled shard 4 at the 45-minute limit, while shard 2 of the same plan finished in 23
minutes: each of the six shards planned 4.8 thousand seconds, too close to the limit on a slow runner. Seven shards plan about
4.1 thousand seconds each (same greedy plan from `tests/durations.json`; `tests/test_shards.py` reads the count from the
workflow; red team S6's mutant now splits the seven-shard command).

**CI: eight shards (2026-11-26).** Three shards of PR 12 hit the 45-minute limit while every file of the two that finished
ran 1.5 to 2 times slower than the same files earlier that day (doublettes 542 -> 1,116 s, robustesse mutants 469 -> 837 s): the
runner, not a test. An eighth shard brings each plan back under about 3.7 thousand seconds; `tests/test_shards.py` reads the count
from the workflow and red team S6 checks `--shard=i/n` against the matrix.

**CI: ten shards (2026-12-12).** The suite had grown to about 48 thousand measured seconds: a balanced shard of about
6,000 seconds took 40 to 45 minutes, and three pull requests in a row were cut at the limit with no failing test, a refreshed
table no longer helping. Ten runners bring a shard to about 4,800 planned seconds (about 32 minutes).

**CI: the longest files start first (2026-12-23).** xdist hands out the files with the most tests first, and always queues a second
file behind the running one. A 15-minute file of one test began at minute 35, and shards were cut at 45 minutes with no failing
test. `conftest.start_order` starts the longest files first, with the shortest right behind them.

**CI: a shard says which test is running (2026-12-12).** With `--shard`, `tests/conftest.py` prints one line when each test starts and one when it ends (`shard-progress <seconds>s start|done <test>`, controller process only, on stderr, flushed). pytest's dots reach the CI log only with their newline, so a shard cut at its 45-minute limit had printed nothing; its log now ends with the tests that had started and not finished. `tests/test_shards.py` runs a shard as the CI does and reads these lines.

## A shorter formation page on a phone (audit PR 5, 2026-11-24)

The audit's testers met four obstacles on a phone, each fixed where it was:
- « Emploi et métiers » opened on the Robustesse 2035 model, and the Onisep jobs came last. The tab now opens on the jobs, then
  the published insertion (Inserjeunes / InserSup), the apprenticeship comparison, Céreq, and the robustesse model last, its
  detail still folded. The owner kept the Robustesse tile in « L'essentiel » (2026-11-23), unchanged.
- A summary link opened its tab at the top: the apprenticeship card was 5.8 phone screens below « Cette formation se fait aussi en
  apprentissage → ». A link about one card now carries `data-goto-card`, and the page scrolls to that card, under the sticky tab
  bar: the apprenticeship link to its card, the Robustesse tile to its card (at 66 px on a Pixel 5).
- « Compléter ma liste » sat at the bottom of Mes vœux, far below the « aucune sécurité » alert that points to it. It now comes
  right after the reading of the list (457 px under the alert), and the alert says « juste en dessous ».
- « i » buttons are drawn at 17 px, with an invisible 44 px zone around them. That zone was clipped in stacked tables, because the
  cell hid its overflow to contain its floated label. The cell now uses `display: flow-root`, which contains the label without
  clipping, and the wrapper of a stacked table no longer clips sideways (a stacked table never scrolls sideways).
- The hard shadow (4 px) of the « Partager » icon covered the « É » of « Évolution 4 ans » (30 December 2026). The icon now keeps 8 px on
  its right, taken from the gap after « Session »: the line keeps its width and the tabs do not move.

The salary of an apprentice stays in words with the official simulator, never a computed amount (sprint V2 rule).

Red team `redteam_fiche_telephone.py` (FT1-FT6):
- FT1 checks the Emploi order. FT2 checks the links' landing and the unclipped tap zones. FT3 checks Compléter's place.
- FT4 runs on an emulated Pixel 5, on real data the red team picks itself (a BTS offered in apprenticeship with its jobs and a
  robustesse card, and a list with no sure safety):
  - both links land on their cards;
  - the Emploi tab opens on the jobs;
  - each « i » button answers a tap anywhere in a 44 x 44 px square (26 buttons);
  - Compléter sits within a screen of the alert;
  - there is no JS error and no horizontal scroll.
- FT5 is the mutation test (14 mutants). FT4 joins the nightly browser suite.

## The reorientation journey, completed (audit PR 6, 2026-11-24)

The audit of 2026-11-23 found « Je me réoriente ou je reprends mes études » incomplete. Each gap is fixed where it was:

- **Search cards outside terminale.** A student outside terminale saw the rates per bac and « Indiquez votre profil ». The card now
  shows the estimated access outside terminale, the same cell as « Je me réoriente » and Mes vœux (`reoCell`), with its counts and
  the word « estimation ». The figure needs no profile, so it travels in the map layer's card details (`reo`,
  `reorientation.latest`, a `carte.DETAIL_KEYS` entry), shared-cached like the rates per bac. A student in terminale sees the card
  unchanged.
- **An adult going back to studies.** Six public services, each with who it is for and what it does, in our words:
  - the conseil en évolution professionnelle (CEP), with the page to find its operator;
  - the mission locale;
  - France Travail (the CPF of a job seeker, the pay during an approved training, the agencies);
  - the compte personnel de formation;
  - the projet de transition professionnelle (through the association Transitions Pro of the region);
  - the validation des acquis de l'expérience.

  The list lives in ONE place (`aide.ADULTES`). It is shown on the help page (`/aide`) and, folded, on « Je me réoriente »
  (`META.reprise`). The development sandbox cannot reach these sites: the `suptracker-aides` workflow read the pages
  (`data/aides`, service-public.gouv.fr). Every link is one of those pages, checked against its own title, or a link such a page
  prints (the mission locale and France Travail directories). No amount, age limit or condition is typed: the official page says
  them. travail-emploi.gouv.fr and sante.gouv.fr answered a bot check; no official page on the nursing schools' route outside
  Parcoursup could be read, so nothing is said about it beyond « the formation's Parcoursup fiche prevails ».
- **The door.** The « Je me réoriente » door sat at 841 px on a 768 px laptop, and two screens down on a phone. The hero names it
  in one link, right after the main action. A student already outside terminale is sent there by « Voir où je me situe », so
  the link is not repeated.
- **Shorter sentences.** The method was one 32-word sentence. It is now four sentences, and the intro and notes are simpler. The
  page's prose scores 75 on Kandel-Moles (bar: 70), with every sentence at 30 words or fewer.
- **A fetcher bug found on the way.** etudiant.gouv.fr's home printed a link to « MesServicesEtudiant.gouv.fr » followed by a
  no-break space. httpx refused it and the whole fetch failed. `aides_fetch.page_links` now skips a link it cannot parse
  (red team AI2).

Red team `scripts/redteam_reprise.py` (RP1-RP8; run in CI by `tests/test_reprise.py`, RP6 in the nightly browser suite):
- RP1 re-derives the card's figure in SQL for every formation of the latest campaign (the reorientation red team's reading).
- RP2 renders the card in Node: outside terminale, in terminale, before the details, with no estimate, escaped.
- RP3 checks every service link against the fetched pages (status 200, title, or printed by the page), our words only (no
  amount, age or chance, 30 words at most per sentence), the help page, `/api/meta` and the folded card (escaped, https only).
- RP4 checks the hero line: a link, after the main action, not repeated outside terminale; the door stays.
- RP5 measures readability: Kandel-Moles of the page's texts and the services ≥ 70, 30 words at most per sentence.
- RP6 runs in the browser: the hero link in the first screen (laptop and phone), the card's estimate equal to the layer's, the
  services open, the page's prose ≥ 70.
- RP7 is the mutation test.
- RP8 checks the wiring and docs.

## Vœux multiples, and the audit's small fixes (audit PR 7, 2026-11-25)

**Vœux multiples.** The audit found that three nursing schools (IFSI) of one regroupement counted as « 3 vœux sur 10 ». Parcoursup
counts them as ONE vœu multiple whose sub-wishes are the schools.

- **What the data say.** SIES and the cartographie publish one row per formation, and no column names a group: an IFSI row
  carries its own candidates. The live Parcoursup fiche does name it. Its heading prints « <establishment> (<town> - <dep>) » then
  the formation on an ordinary fiche. For a sub-wish of a group that Parcoursup fixes, the name of the vœu multiple replaces the
  establishment. Examples from 26 sampled fiches: « Regroupement IFSI Université de Lille » (three Lille schools),
  « Regroupement IFSI Université de Bordeaux » (eight), « Réseau ScPo – concours commun » (the Sciences Po network),
  « Concours Geipi Polytech », and the multi-site schools of social work (« ASKORIA »).
- **The reader.** The fiche reader (version 5, `fiche_parse.voeu_multiple`) keeps that name and the formation line verbatim
  (`data/fiches/identite.csv`, masked like every fiche text). Every fiche was read again by the `suptracker-rapports` workflow
  (two runs, 25,737 fiches; 716 out of the campaign and 56 that did not answer keep their earlier reading).
- **Measured on 2026-11-25.** 289 vœux multiples group 1,763 formations: 329 of the 344 IFSI of 2025 (35 regroupements, up to 22
  schools each), 429 of 585 engineering schools (Puissance Alpha, Geipi Polytech, Avenir, Advance, CESI, INSA), 154 of 256
  business schools, 76 of 243 schools of social work, 50 of 287 PASS and 182 licences taught on several sites of one university.
  No BTS, BUT or CPGE fiche names a group (Parcoursup groups them by a rule: see the last section).
- **The groups.** `multiples.py` builds `core.voeu_multiple`. A group is the same name AND the same formation line in the same
  fiche campaign: Geipi's bac général and bac techno concours are two vœux. A group needs at least two formations; a name printed
  on one fiche alone is not counted as a group.
- **The same BTS in several lycées** was counted one by one until 27 December 2026. It is now one vœu, by Parcoursup's rule.
- **What changes on the pages.**
  - Mes vœux, card « Avant de confirmer sur Parcoursup »: « Votre liste compte 5 formations, soit 3 vœux sur Parcoursup ». Each
    group of the list gets one line naming its formations: « sous-vœux du même vœu multiple « … » (nom écrit sur leurs fiches
    Parcoursup). Ensemble, ils comptent pour un seul vœu ». The concours hedge (« elles peuvent compter comme sous-vœux ») stays
    only for the formations no fiche groups.
  - The formation page says it under its buttons.
  - The guide counts formations, not vœux.
- **The number of sub-wishes** Parcoursup allows is read since 27 December 2026 (« Vœux and sous-vœux by Parcoursup's rule »).

**Small fixes found by the audit.**

- **Fees.** « 175 € (Droits de scolarité) + 103 € (CVEC) » printed a dash in the fee tile. One closed shape is now read
  (`vie.montant_hors_cvec`): two terms, each one euro amount with at most one label, one naming the CVEC. The tuition is
  kept, and the CVEC is counted with its official amount of the year. This gives an amount to 93 more fiches. Any other
  wording keeps the text alone, and the tile says « À lire ci-dessous » instead of a dash. A bare number (« Formation continue :
  9000 ») is shown in euros, as the fiche's own note says.
- **Travel.** « 6 à 6 km » on a short trip: two ends that print the same are one value (`trRange`), for the road distance, the
  time and the fuel price.
- **The « Audience » link.** The public footer no longer links the owner's dashboard. Its sign-in form no longer prints the name
  of an environment variable (red team QC9).
- **Layout shift.** The footer was in the first phone screen while a page loaded, then the content pushed it down (CLS 0.11 to
  0.17 on six pages). `main` now reserves one screen (`min-height: 100vh`): CLS 0 on the app's pages and 0.055 on the indexable
  formation page, measured with Lighthouse.
- **Speed of the indexable formation page.** The audit's 61/100 did not reproduce. Measured again, warm, `/formation/35341`
  scores 88 to 90, the same as `#/f/35341`. The 61 came from the first run of a fresh browser, whose start-up task (1.9 s) is
  counted as blocking time. Nothing was changed for it.
- **Already fixed.** The zone filter kept from an earlier visit (0 results) has been named with a reset since PR 4. The
  « Cannot set properties of null » error (PR 4) and the profile saved without a town do not reproduce.

Red team `scripts/redteam_multiples.py` (VM1-VM8; run in CI by `tests/test_multiples.py`):
- VM1 checks the reader against an independent BeautifulSoup reading of every saved fiche and of crafted headings.
- VM2 re-derives the groups on crafted rows (campaign, name, formation line, two formations).
- VM3 checks the count in Python and its page twin (`vxCompte`) on 300 random lists.
- VM4 renders the Mes vœux card in Node.
- VM5 checks the formation page's note and the API keys.
- VM6 (`--real`) re-derives every stored group from `data/fiches/identite.csv` and measures the IFSI coverage.
- VM7 checks the wiring.
- VM8 is the mutation test.
- VM13 (2026-12-30): fiches read again since the build may wait for the next one, under the rule of « Journées portes ouvertes »
  (`scripts/attente.py`): they count with the name the warehouse holds, and the groups must then be equal.

The fee rules are in red team V3/V4/V6 (`redteam_vie.py`), the travel ranges in TR3 (`redteam_transports.py`).

## One count, one message, one name (audit PR 8, 2026-11-25)

**Why.** The re-audit of 2026-11-25 (same rubric, sample and testers as 2026-11-23) found five defects. I re-checked each one by hand:
- Mes vœux outside terminale said « 3 vœux » and « Mes 3 vœux », while its « Avant de confirmer » card said « 3 formations, soit
  2 vœux ». PR 7 counted the vœux multiples in that card only.
- « école de commerce » + Lyon printed « Aucune formation ne correspond » twice, while 22 paid formations were only hidden.
- The formation page of the licence of Lyon 2 (35342) said « Economie et gestion ». Mes vœux and Plan B showed its parcours
  « Economie et gestion - Informatique », and the tester thought she had added the wrong formation.
- « Mon profil » threw « Failed to set the 'innerHTML' property … moved in a 'blur' event handler » before the first save.
- The search page blocked a phone longer than before: Lighthouse 49-51, 1.0-1.6 s of blocking time.

**What changes.**
- **Count:** `/api/voeux` and `/api/reorientation/voeux` give each row its vœu multiple (`multiples.of_codes`) and `n_voeux`. The
  page uses one wording everywhere (`vxCompteTxt`, `vxTitre`): « Mes 3 formations (2 vœux sur Parcoursup) » and « 3 formations,
  soit 2 vœux sur Parcoursup ». It appears in the list's title, the reading outside terminale and the « Avant de confirmer » card.
  The zone tiles count formations when the list holds sub-wishes, and the home link counts formations.
- **Search:** when the criteria keep nothing but hidden paid formations, the status says « Les N formations qui correspondent à
  votre recherche sont dans des établissements privés payants, masqués par défaut » with « Les afficher », and the list's empty
  line says the same. « Aucune formation ne correspond » is never printed beside them.
- **One name:** `planb.complement_of` is THE rule Plan B and Mes vœux show. `planb.complement_fiche` gives the formation page the
  parts the page does not already print (its title, its h1), served by `/api/formation` as `complement` and printed escaped after
  the title. On 2025, 1,834 of 14,252 formations get a line: parcours, mineure, concours, IFSI regroupement.
- **« Mon profil »:** a change fired by a field losing focus is acted on once the blur is over, and only if the form is still the
  page's. A change of the focused field (a select) is acted on at once.
- **Search page speed:**
  - the zones are written on the layer's own rows (`carteMerge`; the copy of 21,000 formations is gone);
  - the cards' details are decoded in slices of 1,500 rows (`coucheDetailsParts`) and not copied a second time;
  - details and profile figures redraw the cards only (`drawCards`);
  - zones already here are read before the first draw;
  - the status, count and legend lines are written only when they change (`setHtml`);
  - the thousands of place suggestions are written when the field is first used;
  - the loading card says what loads.

  Measured on an emulated phone (CPU ×4): 1 full draw without a profile instead of 2, and 2 with one instead of 4. Long tasks
  total 2.0-2.7 s instead of 2.7-3.9 s. Lighthouse (search page, mobile): 74-80 instead of 49-51, with 0.4-0.9 s of blocking time
  and a 3.0 s LCP instead of 7.9 s.

**Red team** `scripts/redteam_coherence.py` (CO1-CO8), via `tests/test_coherence.py`, and CO6 in the nightly browser suite:
- CO1 count: the wording against an independent one on 124 lists, the APIs on a real group.
- CO2 search: the paid-only message.
- CO3 one name: every part Mes vœux shows is on the formation page, checked on every formation of the warehouse.
- CO4 profile: the deferred redraw.
- CO5 speed twins: the sliced decode equals the one-task decode on the real layer; no copy; unchanged lines kept.
- CO6 browser: the draws counted on a phone, the paid ones, the parcours, a vœu multiple counted once, the profile saved without
  error.
- CO7: every seeded bug caught.
- CO8: wiring.

## Anti-breakage tooling (lot 1, PR 9, 2026-11-26)

**Why.** Audit PR 8 needed four extra CI rounds:
- nine red teams pinned exact code strings that the PR rewrote, and nobody ran them before pushing;
- one red team (rapports R4) broke because its Node program, passed as `node -e <program>`, grew past Linux's 128 KiB cap on a single argument.

**What changes.**
- `scripts/nodefile.py`: `run()` takes `subprocess.run`'s arguments. For `[node, "-e", program, …]` it writes the program
  to a temporary file and runs it. Stdin, stdout, stderr, exit code, environment, timeout and `process.argv` stay the same, and the file is always removed.
  All 53 scripts that ran `node -e` (78 calls) now go through it.
- `scripts/blast.py`: the blast radius of a diff. It lists the red teams and test files concerned by a change, in two tiers:
  - « certain »: a text the red team holds verbatim (16 characters or more) is gone from the code;
  - « possible »: the red team names a touched JS function, or a touched Python function called as code.

  `--run` runs their test files, and `--certain` limits the run to the first tier.
  - Replayed on audit PR 8's first commit (`--base 6486067 --head acb3e8b --readers-at 6486067`), it names all ten red teams that broke in CI, seven of them « certain ».
  - Before every push: `python scripts/blast.py --run --certain`, then the « possible » ones that look relevant.

**Red team** `scripts/redteam_outillage.py` (OU1-OU8), run by `tests/test_outillage.py`:
- **OU1:** `nodefile` behaves exactly like `node -e`, and runs a 300 KiB program that `-e` refuses.
- **OU2:** no script calls `node -e` directly any more.
- **OU3:** checks the tiers on a crafted git repository.
- **OU4:** replays audit PR 8.
- **OU5:** 12 seeded bugs, each caught.
- **OU6:** wiring.
- **OU7 (2026-11-28):** every camelCase function that `app.js` and `stats.js` call must be declared in them, or be a browser global.
  - PR 11 removed `moyRange` while « Où je me situe » still called it, so the live phone page showed « moyRange is not defined ».
  - CI has no browser, so OU7 reads the code instead of running it.
  - Its 3 seeded bugs are each caught: a removed declaration, an unknown name called inside a template, a name kept only as an object key.
  - The helper is back: under the bac général figure, the page again shows the range between the two estimates of where an average falls within its mention band, marked « estimation ».
- **OU8 (2026-11-30, Codex on PR #137):** every browser program a red team keeps as a module constant must parse (`node --check`).
- **OU9 (2026-12-26, Codex on PR #329):** no plain string of the page scripts holds a `${…}`: between simple or double quotes it is never computed, and the student read « un taux sous ${fmt(…)} % ». The scan found a second sentence, on the profile's map of points, already online.
  - A `//` comment had swallowed the `});` of a one-line callback in VT6: CI has no browser, so only the nightly run would have seen it.
  - Its 3 seeded bugs are each caught: that comment, an unclosed template, a stray brace.

## Plain words, the testers' list (lot 1, PR 10, 2026-11-26)

**Why.** In two audits (2026-11-23 and 2026-11-25), the testers quoted the words they could not read. Language was their lowest criterion.

**What changes.** Only display text changes: the data, filter keys and rules still read the raw values.
- « néo-bachelier(s) » becomes « nouveau(x) bachelier(s) » in every page string and server text. The glossary entry is titled « Nouveau bachelier » and adds: « Les chiffres officiels disent « néo-bachelier ». ».
- « SIES » alone becomes « le ministère ». Examples: « Chiffres officiels du ministère », « Données : ministère de l'Enseignement supérieur (SIES) ».
- Two words are replaced:

  | Before | After |
  |---|---|
  | « Pas de conclusion » | « Prévisions divergentes », with the note « les projections pour ce métier ne s'accordent pas » |
  | « ×1,8 » | « 1,8 fois la moyenne » |

- Académies are printed with their accents through `acadLabel`: Besançon, Étranger. The filter and the profile keep the raw keys.
- L'essentiel's « Pour votre profil » prints report lines through `rpLabel`. For example, « Msgn/ Mercatique » becomes « Management (Mercatique) ».
- Job page: these codes are folded under « Détail du calcul et sources » and « Voir les familles et les codes officiels », never removed:
  - ISCO, FAP and O*NET;
  - the ILO task table;
  - θ.

  The summary tile says « note de 0 à 1 des tâches (Organisation internationale du travail), pas un risque de perte d'emploi ».
- Quality page: column names become sentences, for example « Taux d'accès = fichier officiel brut ». The persona list and the schema audit are folded.
- Comprendre l'appel: « Jusqu'où la liste a été appelée ». A sentence replaces « Part des terminales générales parmi les appelés ».

**Red team** `scripts/redteam_langage.py`:
- **LA11:** none of the quoted words is left in the page or server texts. It also runs `acadLabel` and checks that `profileRate` goes through `rpLabel`.
- **LA12 (browser, nightly):** opens these pages on the real warehouse, with every fold open except the « Détail du calcul » folds:
  - home, profile, Où je me situe, Mes vœux, quality, observatoire, reorientation;
  - a formation whose report has a STMG Mercatique line;
  - formations of Besançon and Étranger;
  - three job pages.

  It reads them for three profiles: bac général, bac techno STMG with its route, and reorientation. It looks for the quoted words and for JS errors.
- **LA13:** a mutation test of 8 seeded returns, every one caught by LA11.


## One figure per question, kept in percent (lot 1, PR 11, 2026-11-26)

**Why.** In the 2026-11-25 audit, all 4 testers found several neighbouring percentages for the same question:
- Léa read four on one page: 28 % official, 60,7 % « Pour votre profil », 39,7 % « Taux d'accès de ce bac » and 21,3 % « Propositions reçues ».
- A bac techno student saw « Accès estimé pour votre série » 34 % beside the jury report's 31,2 % in Mes vœux.
- « Admis sous votre moyenne » was 77,7–78,3 % on the search card but 12,6–89,2 % in Mes vœux.
- « Tous les candidats : 6 316 » (a last-called rank) was read as a headcount.

**The percent stays the figure (owner, analysed).** It is comparable across formations of every size, and it is the unit of Parcoursup's own « taux d'accès ». A count alone (« 54 sur 89 ») cannot be compared with « 540 sur 890 ». The counts the percent comes from stay printed beside it, smaller, so the student sees how many candidates it rests on.

**What changes.**
- **Mes vœux, bac techno / pro:** one column, « Pour votre bac (cette formation) ». It shows the report's line when it is published, otherwise the estimated access the zone reads, labelled as an estimation. It never shows both (`vxVoieFigure`). The rate column is the official rate for every bac (`taux_acces_all` outside the bac général).
- **Mes vœux, position:** « Admis sous votre moyenne » and « Admis avec votre mention ou moins » are the search card's figure. They come from the same reading through `vxPos` and `cartePosFigure`. The mention's wide bounds no longer sit under the average's name.
- **« Selon votre bac »:** the card opens on « Pour votre profil » (`profileLead`). This is L'essentiel's figure, with the same rules, its counts or its estimation label, and the sentence « Le même chiffre que dans « L'essentiel » ». The per-route table is folded under « Les chiffres de chaque voie de bac, pour comparer », never removed.
- **Comprendre l'appel:** each group reads « <groupe> : rang 6 316 ».
- **Search card ≤ one phone screen:**
  - the per-bac rates, the most represented line and the apprenticeship offers are folded in one `<details>` (`carteMore`, its summary naming « aussi en apprentissage »);
  - the two profile figures sit side by side down to 340 px;
  - the actions are tighter, and « des admis sous votre moyenne » is no longer repeated under its own label.

  On a Pixel 5, every card measured is now at most the visible screen: 488–651 px for 655 px, down from 516–736 px.
- **Search, after « Rechercher »:** the page goes down to the count of results on a phone, and the count is said in the status line. The focus goes to the count (audit 10; it stayed in the field before). On a wide screen the page does not move.
- **Prévision:** the range under the published access rate and admits is folded (« Prévision 2026 »). The prévision card opens no group.
- **Shared list:** a bac techno / pro route rides the link (`v=`, checked against the vocabulary, dropped when it cannot be checked). The list says that its zones are read with the mention alone, since the link never carries the average.

**Red team** `scripts/redteam_unchiffre.py` (UC1-UC10), run by `tests/test_unchiffre.py`:
- **UC2:** replays real `/api/voeux` answers and prints the card's figure and Mes vœux's figure for 180 rows, 120 of them with an average. They are identical.
- **UC8 (browser, nightly):** measures every card of three searches × three profiles on a phone, and checks the jump to the results.
- **UC9:** 17 seeded defects, each caught.


## The adult path, finished (lot 1, PR 12, 2026-11-26)

**Why.** The 2026-11-25 audit's adult tester was an aide-soignante who wants to become a nurse. Outside terminale she found:
- « Selon votre bac » before the block that concerns her (the last of a fold);
- an IFSI absent from the 2026 map offered with no warning by the search and its page;
- « formation continue : 9 000 € » without saying whom it concerns;
- aids for lycéens in the tiles;
- nothing on the continuing-education route into an IFSI;
- « 783 propositions pour 4 836 candidats (16 %) » beside the 22 % estimate;
- a help page and a share card written for lycéens.

**What changes.**
- **« Y entrer », outside terminale:** the tab opens on « Candidats qui ne sont plus en terminale », before « Selon votre bac ». In terminale it stays folded where it was. The card leads with the estimated access; the published counts come under it, as what the estimate is computed from. L'essentiel's tile points to it.
- **Absent from the latest Parcoursup map:** `liste.presence` / `liste.absentes`, the rule « Avant de confirmer » already used. The formation page warns « Absente de la carte des formations Parcoursup 2026 : vérifiez sur Parcoursup qu'elle existe toujours », never « fermée ». The search card carries a badge « absente de la carte 2026 », read from `/api/carte/absentes` (no parameter, public cache, 716 codes today).
- **Fees « formation continue »:** a note says whom they concern, in our own words, with no amount, no age and no condition. It asks the student to check with the formation which tariff applies, and links the help page (`fcNote`).
- **The IFSI route for professionals:** the parcoursup.gouv.fr page « Les formations en soins infirmiers (IFSI) » is fetched by the `suptracker-aides` workflow. Its own sentence on the formation professionnelle continue (« … hors Parcoursup ») is quoted verbatim on IFSI pages (`aides.r_ifsi_fpc`, `ifsiFpcCard`). A changed page drops the item and says so in the audit.
  parcoursup.gouv.fr answers 403 to robots for its HTML pages (its calendar PDFs are served). The page is never read around that
  refusal (no archive copy, no other host). The owner saved the page in a browser and committed it as
  `data/aides/depot/les-formations-en-soins-1652.html` (2026-11-26): when the live page answers 403 (or redirects elsewhere), `aides_fetch.depot_answer` reads that copy,
  only because its own canonical link is the requested URL, and logs it `via` « depot » with the live status. With no copy, the item waits in
  `aides.EN_ATTENTE` (« waiting » in the audit, card hidden). The copy stays out of the Vercel bundle (red team AI1, AI2, AI8).
- **Outside terminale:**
  - the two aids tied to the lycée and the year's bac (mérite, mobilité Parcoursup) are folded, never removed;
  - the help page opens on the adults' services;
  - the share card names « un proche ou le conseiller qui vous accompagne ».

**Red team** `scripts/redteam_adulte.py` (AD1-AD9), run by `tests/test_adulte.py`:
- **AD2:** re-derives the absent codes in SQL and checks the route's cache and parameters.
- **AD7 (browser, nightly):** checks an absent IFSI with a reorientation and a terminale profile.
- **AD8:** a mutation test of 13 seeded defects.


## The search says what it understood (lot 1, PR 13, 2026-11-26)

**Why.** In the 2026-11-25 audit, Léa searched « licence économie gestion » with « Autour de ma ville ». The list showed licences of any mention first, sorted by distance, and the chip said « Mot compris : licence », which she read as « only licence was understood ». The engine already ranked « Économie et gestion » first; it was the page that sorted by distance before relevance.

**What changes.**
- **Sorting:** `/api/search/codes` returns, for each code, how many of the typed word groups its own names carry (`api.words_matched`). The word groups come from `search.offer_terms`: a word, or an acronym's own label phrases. The names checked are the filière, the mention, the labels and the establishment; never the broad domain « Droit-économie-gestion », never a place. With a keyword, the page sorts the formations that carry more of the words first, BEFORE the distance; then come the distance, the engine's rank and the name. The list is never sorted by a figure. `search.py` is untouched, so the stored search index does not change.
- **The chips:** they say every typed word the search used:
  - the recognised ones with their kind (« Mot compris », « Lieu », « Mot approché »…);
  - the others under « Mots cherchés », as typed, accents kept;
  - around a town, one sentence gives the order: « Les formations dont le nom contient le plus de vos mots d'abord, puis les plus proches ».
- **Léa's search around Lyon** now lists five « Licence - Economie et gestion » first.

**Red team** `scripts/redteam_compris.py` (SC1-SC6), run by `tests/test_compris.py`:
- **SC1:** re-counts 1,705 codes over 8 queries with its own folding.
- **SC4 (browser, nightly):** replays Léa's search.
- **SC5:** a mutation test.

## The repository is public (owner, 2026-11-27)

**Why.** GitHub Actions ran about 55,500 runner minutes in 30 days (87 % of them the test suite), and the account's minutes ran
out on 2026-11-26. The owner made the repository public, where standard runners are free, and asked for an audit first.

**Audit (what a public repository must not hold).**
- **Contacts of named staff.** The Parcoursup reports and fiches print e-mail addresses and phone numbers. They are now masked
  everywhere the repository keeps that material:
  - the probe pages (`data/rapports/probe`), the live probe and the harvested jury texts (`qualitatif.jsonl.gz`) were masked in place;
  - the writers mask before writing (`fiche_parse.mask`, `rapports_harvest.masked`);
  - the build masks the jury texts again (`rapports.mask_contacts`, the fiche reader's patterns), so the page never shows them.
- **Report PDFs** (signature, contacts): the probe and the harvest write no PDF any more. The ten probe PDFs stay, frozen, as the
  parser's test set (red team rapports R1, R7, R8 read real reports): official reports as Parcoursup published them, also public in
  the Internet Archive. The owner can still have them removed (those three checks then lose their real-PDF input).
- **Secrets:** no token in the tracked files or the history present in a clone (only the « demo » values of the local examples).
  The site's tokens live on Vercel only, and no workflow reads a secret.
- **Workflows:** no `pull_request_target`; the one workflow a pull request triggers (the tests) reads no secret, cannot write the
  repository and runs no pull-request text.
- **Not changed here:** older commits keep their content (rewriting a public history breaks every clone). The commits authored
  with the owner's personal address keep it.

**Fewer runner minutes** (still useful when free: less waiting, a lighter history).
- A merge no longer re-runs the whole suite on `main`; `main` runs it every Sunday and on demand.
- The reports and grids harvest runs daily from December to March (the campaign), weekly otherwise.
- The data workflow checks the two daily fetches once a day (10:37 UTC) instead of building after each: one warehouse a day at
  most in `main`'s history.
- The live monitor runs every 4 hours all year (owner).
- Workflow artifacts are kept 7 days.

**Red team** `scripts/redteam_public.py` (PB1-PB7), run by `tests/test_public.py`:
- **PB1:** no contact in the kept material nor in the warehouse's jury texts (own patterns; hex digests are not phones).
- **PB2:** report PDFs only in the parser's frozen test set; none written.
- **PB3:** the writers and the build mask (a crafted report through `store`).
- **PB4:** no secret in a tracked file or a workflow.
- **PB5:** the workflows are safe for a public repository.
- **PB6:** a mutation test.

## Ce que regarde le jury (owner, 2026-11-27)

**Why.** The owner asked for a search filter on what each formation's jury looks at. The fiche Parcoursup publishes it: its
evaluation grid weighs five fields (« Résultats scolaires », « Engagement et activités », « Motivation », « Savoir-être »,
« Méthodes de travail »). 22,222 formations of the 2026 campaign have a verified grid, and each grid sums to 100.

**What changes.**
- **The filter:** one dropdown « Ce que regarde le jury » on the search page.
  - Five fields, FIVE levels each since 2026-11-28 (owner; three before): « Très peu », « Peu », « Moyennement », « Beaucoup »,
    « Énormément », drawn as gradation bars 1 to 5, with their words and % range (« Énormément : 60 % ou plus »).
  - Several levels of a field are OR, several fields AND; each level is counted with the other filters applied.
  - A formation whose fiche publishes no verified grid is left out when a level is ticked, and the dropdown and the list say how many.
- **The levels** (`jury.py`) follow a fixed rule measured on the grids, never typed.
  - Four cut points, taken among 1 % and the multiples of 5 %.
  - Every band holds at least a twentieth of the grids, and the bands are as near a fifth each as possible.
  - A cut at 1 % makes « 0 % » a level of its own: the field the fiche does not count at all. Without it, « Engagement et activités »
    could not have five levels: 28 % of the grids give it 0 %, a quarter 5 %, a quarter 10 %.
  - The levels' keys changed (`n1`…`n5`), so a selection saved under the three-level filter is dropped, never read with another meaning.
  - On 2026-11-28 the cut points were:
    - Résultats scolaires: 25 / 35 / 45 / 60 %;
    - Engagement et activités: 1 / 5 / 10 / 15 % (« 0 % », « de 1 à 4 % », « de 5 à 9 % », « de 10 à 14 % », « 15 % ou plus »);
    - Motivation: 10 / 20 / 25 / 30 %;
    - Savoir-être: 10 / 15 / 20 / 25 %;
    - Méthodes de travail: 1 / 15 / 20 / 25 %.
  - Each band holds 7 % to 27 % of the grids.
- **Published weights only:** a field the grid does not list weighs 0 %. Never a note, a ranking or a chance, and the list is never
  sorted by a weight. The card's folded block prints the five weights, with « la fiche fait foi ».
- **The weights** travel in the search layer's base (`carte._layer`, key `jury`), and the cut points travel in `META.jury`
  (computed once per warehouse).
- **« Robustesse 2035 dans sa filière »:** this filter is gone from the page (owner). The repère stays in the payload and in
  « Détail du calcul », and the five-level filter stays.

**Red team** `scripts/redteam_jury.py` (JU1-JU8), run by `tests/test_jury.py`:
- **JU1:** re-derives the cut points with its own search, including crafted skewed fields (the engagement shape) and an unverified grid.
- **JU2:** checks the layer.
- **JU3:** checks the page's twins and the filter.
- **JU4:** checks what a student reads.
- **JU5:** checks the API and the removed filter.
- **JU6 (browser, nightly):** checks the page in a browser.
- **JU7:** a mutation test, 20/20 caught (five levels: no « 0 % » level, a third instead of a fifth, a tenth instead of a twentieth,
  a band's words off by one, three levels again on the page).

## Portes ouvertes et webinaires de ma liste (owner, 2026-11-27, PR 16)

**Why.** In the 2026-11-25 audit, Yanis found no open day for his list. The season runs from January to March, and the owner
asked for the formations' and the concours's webinars too.

**What changes.**
- **Mes vœux** gets a block « Portes ouvertes et webinaires de ma liste », in terminale and outside it.
  - It reads `/api/jpo/liste?ids=` (`jpo.for_list`): each code's block is the formation page's own (`jpo.for_formation`: Onisep,
    the fiche, the establishment's site, the university's open days when the formation has none), and each concours is
    listed once with the formations of the list it concerns.
  - Coming dates only, one line per establishment, day and kind (on site / online), naming the formations it concerns. The next
    five dates are shown and the others folded. The formations without a coming date are listed, with their usual period when
    one is known.
  - « Ajouter ces dates à mon agenda »: `/api/jpo/liste.ics` gives the same coming dates as all-day events. Each event says its
    source and « À vérifier ».
  - The list's codes only are sent: no-store, no audience event.
- **A page « Portes ouvertes et webinaires près de chez moi »** (`#/portes-ouvertes`, from the calendar page).
  - It shows every open day of the season: `jpo.agenda`, built at build time (`build_agenda`, one compressed JSON value beside
    the warehouse), with one event per establishment, day and kind, for the formations of the search page (offers included).
  - It reads `/api/jpo/agenda`, which takes no parameter and is shared-cached. The town is the one entered in « Mon profil » and
    is never sent: the distance is computed in the browser.
  - Filters: distance (an online session is shown whatever the distance), type, period and a formation word.
  - The list is sorted by date, then distance, never by a figure.
  - The coverage is measured at build and printed. On 2026-11-27, 6,552 of the 22,936 formations (28.6 %) had a date this
    season.
  - The concours's webinars and information days have their own section, read on their official sites.

**Red team** `scripts/redteam_portes.py` (PO1-PO8), run by `tests/test_portes.py`:
- **PO1:** the agenda follows the formation page's rules both ways, for every formation dated through its university or its
  fiche.
- **PO2:** the coverage is measured, never typed.
- **PO3:** the list route, the no-store policy and the 422 on bad codes.
- **PO4:** the .ics follows RFC 5545 and always carries the source and « À vérifier ».
- **PO5:** the page's twins in Node; the town is never in a request.
- **PO6 (browser, nightly):** the page in a browser.
- **PO7:** mutation test.


## Portes ouvertes et webinaires près de chez moi, la page refaite (owner, 2026-12-18)

**Why.** The owner asked for a page « beaucoup plus ergonomique, visuellement plus agréable et clairement compréhensible ». An
independent red team (a separate reviewer, screenshots and code) scored the page 53/100 before the change. The main problems:
- year-long ranges and passed dates came first;
- on a wide screen each date was one bullet held together by line breaks;
- the phone's « Filtrer » never said what was set;
- an empty result was a dead end;
- the formation box was 21 px high.

**What changes** (nothing removed, only regrouped; order still date, then distance; the town never sent).
- Header: what the page is for, in one sentence, and the town of « Mon profil » with a link to change it. Without a town, a
  yellow tile and a link « Indiquer ma ville dans Mon profil ».
- Filters are chips with `aria-pressed` under a legend: type, period, distance (no `<select>`). The formation box is 44 px.
  « Réinitialiser les filtres » appears when a filter differs from its default (`PO_DEFAULT`). On a phone the filters fold under
  « Filtrer », whose summary prints the active values (`#po-fsum`).
- One persistent status (`#po-count`, `role="status"`) gives the count, on site and online, outside the redrawn list.
- The dates are grouped by day on every screen, under a pale yellow heading tile (`h3.po-day`, paper tokens). Each event is one
  card:
  - kind (drawn icon + « Sur place » / « En ligne ») and hours (on a wide screen in a left column);
  - the establishment in bold;
  - the place and the distance, or « À suivre en ligne, d'où que vous soyez »;
  - the remark as « À savoir : … »;
  - the formations (`poNames`: two formations of one name are one name with « fiche 1 · fiche 2 »);
  - the source, always in sight.
- `poGroups`: a range of more than two weeks (`PO_LONG_DAYS`) and the passed dates are folded groups after the coming days, never
  first.
- `poWiden`: an empty result names the active filters and offers one button for each thing to widen. There is no distance button
  when only online sessions are asked for.
- 20 dates a page on a phone, 40 on a wide screen. The « Voir les N dates suivantes » button says how many remain.
- The concours card says « Le concours …, commun à plusieurs écoles, organise ses propres webinaires… » (`jpoConcours(…, "agenda")`).
- After a second independent review (72/100):
  - a day heading counts its dates over the whole group (`poDayGroups`), and says « (N affichées ici) » when the page cuts it;
  - a day of more than eight dates folds the rest (`PO_DAY_FIRST`);
  - a card names two formations on a wide screen;
  - the establishment is an `h4`;
  - a date read on the establishment's site carries an « À vérifier » badge;
  - « Voir les dates suivantes » moves the focus to the first new card, and an empty result's buttons to the count;
  - the status waits for the end of typing;
  - the pages already opened are kept, so « retour » finds the same place;
  - on a phone, « Filtrer » prints the count and ends with « Voir les N dates »;
  - « et N autres formations » is a 44 px summary of its own. Its earlier `::before` tap zone lay over the formation link above
    it, which made the link untouchable on a phone. PU5 now checks that no formation link is covered.
- After a third independent review (77.5/100):
  - « En ligne » alone disables the distance chips and says « La distance ne compte pas pour les sessions en ligne. »;
  - the status counts by kind only when both kinds are shown (« 30 dates en ligne. », never « 0 sur place »); an empty result's
    status says « 0 date : élargissez vos critères ci-dessous. » instead of repeating the box;
  - the formation box redraws the list and the status together after a pause (`PO_TYPE_MS`), never a status older than the list;
  - « Vérifiez la date … avant de vous déplacer » sits right above the list; the « À vérifier » badge says why in its title and
    in spoken text (`PO_VERIF`); the bottom paragraph is a short list;
  - each card is shorter: the source sits on the place's line; a date with no hours says « horaires non indiqués »;
  - the wide filters fit two rows (type, period, formation, then the distance on one row): the first dates are above the fold;
  - « détails ↗ » says « (nouvel onglet) » to a screen reader.
- After the fourth and fifth reviews (78 and 76/100):
  - a page shows WHOLE days (`poDayGroups`): « Voir les jours suivants » never reopens a day cut in two, the focus goes to
    the first new card and the status says how many were added;
  - the distance sits beside the kind and the hours; on a phone the town line moves inside « Filtrer » (its summary names
    the town) and « Les dates » is for screen readers only, so a date shows on arrival;
  - a day's fold is a button named after the day; « et N autres formations » carries a mark; the distance's note comes
    before its chips (`aria-describedby`); every new-tab link of the page says so; plainer link words
    (« voir la page de l'établissement », « voir la page du concours »).

**Checked by.** `scripts/redteam_portes_ui.py`:
- PU1-PU3 are Node twins with an oracle;
- PU4 checks the page statically;
- PU5 checks the browser (wide, dark, phone, 320 px), nightly and in `browser_nightly.SUITE`;
- PU6 is the mutation test (84/84 caught);
- PU8 checks the place chosen on the page, PU9 the agenda file;
- `tests/test_portes_ui.py` runs them.

Six independent reviews, each by a reviewer who had not seen the earlier scores: 53/100 before the change, then 72, 77.5, 78,
76 and 75. The owner then took the three decisions the last reviews asked for (2026-12-18, « oui avec les trois »):
- each date names its source in a few words (`poSrc`, `PO_SRC_SHORT`), the formation page's whole sentence (`jpoSrc`) in its
  title, the page read or the details still linked, « À vérifier » still on the date;
- on a phone the lead sentence and the whole warning fold under « Comment lire cette liste » (`.po-lirefold`), a one-line
  warning stays above the list, the « Filtrer » summary no longer repeats the count;
- on a phone 20 dates a page, a day going on on the next page (`poDayGroups(…, false)`; its heading says so); whole days
  stay on a wide screen.
- Review 7 (79/100), then: the day heading stays in sight while its dates scroll (sticky); a remark over `PO_REM_MAX` (120)
  characters shows its start and folds the rest (« lire la suite », never dropped); an empty list has no warning above it,
  no « ci-dessous », and its box says « Pour voir des dates : »; the concours with dates come first; under « En ligne » no
  distance chip reads as chosen; plainer words for « À vérifier ».
- Review 8 scored 78/100. Eight independent reviews in all (53 before; 72, 77.5, 78, 76, 75, 79, 78 after): the 90 asked for
  is NOT reached. Review 8's remaining majors are new features (a town field on the page or a département filter, « Ajouter
  à mon agenda » per date) and the density of the official labels, left to the owner.
- The owner then asked for both features (2026-12-18, « ajouter les deux »):
  - **a place on the page.** The first filter is « Ville ou département », written with the town of « Mon profil » at first.
    It takes any commune of the official list (`/api/communes`, searched in the browser) or a département (its label, its
    code or its whole name: `poLieuParse`; homonyms ask to choose). A town keeps the distance chips (« 12 km d'Arras »,
    `poDe`); a département keeps the dates of its places and every online session (`poKeep`); an empty box is the whole of
    France. The place lives in the visit only (`poUI.lieu`): never stored, never sent, « Mon profil » unchanged (said
    under the box). Each place's département is read at serve time (`jpo.with_departements`, the commune of the same name
    nearest the point within `DEP_KM` 20 km, « Lyon 7e Arrondissement » = Lyon; no match = none, never a guess); the
    agenda adds `departements` (labels of the latest campaign, `dep_label`: « Val-d'Oise »). Measured: 7,311 of 7,363
    places get one; it agrees with the establishment's UAI for 99.6 % of single-place dates (the rest are establishments
    attached to another département).
  - **« Ajouter à mon agenda ».** Under every coming date (not a range of weeks: `poIcsOk`) and, for the whole list, when it
    holds `PO_ICS_MAX` (200) dates at most. The .ics file is written in the browser (`poIcs`, `poSave`), nothing is sent;
    `jpo.ics_agenda` is its oracle (one event per date, timed when the hours read « 14h00 à 17h00 », else all day; place in
    LOCATION, « En ligne » for a webinar; a reminder the day before; its source and « à vérifier », the webinar's own wording;
    `ICS_FORMS` formations named, each once). Over 200 dates, a line says why the list's button is absent.
    The page's one status says « Fichier prêt ».
  - Independent review 9 (81/100) found a stale list under a place not understood, homonyms reachable through the
    suggestions only, « Lyon 7e » refused and a thin file. Fixed: an unclear place is marked (`aria-invalid`) and says what
    the list still shows; homonyms are buttons (`poHomonymes`); « Lyon 7e » is Lyon; « Revenir à ma ville »; the wide
    screen prints the active criteria.
  - Independent review 10 (87/100): the « trop de dates » line moved UNDER the list (never the first line), the list's
    button says which dates it leaves out (passed, ranges of weeks), and the file's LOCATION names the establishment and
    its town, with the page the date was read on as URL.
  - Independent reviews 11 and 12 (84/100): hours are the establishment's own clock written in UTC (`jpo.ICS_TZ` from the
    UAI's département overseas, else Paris; `ics_utc`, twin `poUtc`), so a calendar in La Réunion shows a Paris webinar
    right; the list's button names what it leaves out (passed dates, ranges of weeks); over 200 dates one neutral line says
    how to add the list; the place's message is tied to its box (`aria-describedby`) and still says which list shows under
    an ambiguous name; « Lyon 7e » says the arrondissement is not distinguished.
  - Independent review 13 (86/100): a date with no page of its own links, in the file, the SupCompass page of its first
    formation that has one (`/formation/<code>` on the page's origin, `jpo.ics_page`, twin `poPage`; never an
    apprenticeship offer); a date without hours says « horaires non indiqués ».
  - Codex (PR 251): an event of several campuses wrote its FIRST campus in the file while the card showed the nearest one
    (a Calais card downloaded « Lille »). The card and both downloads now read the town with ONE helper (`poVilleVue`,
    `poAvecVille`): the nearest campus to a chosen town, the campus inside a chosen département, else the event's own.
  - Red team PU8 (the place; the server's départements re-derived from the UAI) and PU9 (the file, byte for byte against
    the oracle on 431 real and hostile dates, RFC 5545 lines); PU5 types a département, another town and downloads both
    files in a browser; PU6 now catches 84 seeded bugs out of 84.

## Titres courts des formations (owner, 2026-12-19)

**Why.** Official titles are long (57 characters on average, up to 282): « Double licence - Langues, littératures et civilisations
étrangères et régionales / Langues, littératures… - Double Licence mention … (LLCER) [Espagnol] - mention LLCER [Portugais] ». The
owner asked for a clear title, shorter, read at once, that a student can still link to the official one.

**What.** `titreCourt` (app.js) keeps only the official title's words, in their order:
- the BTS category (« Services », « Production », « Agricole », « Maritime ») goes: « BTS - Comptabilité et gestion »;
- a general part said again by a later, fuller part goes (« Licence - Théologie - Parcours Théologie protestante » → « Licence -
  Parcours Théologie protestante »); a later part (an option, a parcours) is never dropped, so two offers stay apart;
- four licence names Parcoursup prints by their acronym (LLCER, LEA, STAPS, MIASHS), three school prefixes renamed (« École de
  commerce, Bac + 3 », « École d'ingénieurs, Bac + 5 », « École d'art, Bac + 3 »).

Every list, card and table prints `titreHtml` (the official title as the hover title); the formation page prints the short title
and « Voir l'intitulé officiel » under it (folded: five lines on a phone otherwise). Search, rules, keys, the history table and the indexable pages keep the official title.
On the warehouse: average 57.5 → 47.3 characters, about 45 % of the distinct titles shortened, 0 collisions within one
establishment and campaign.

**Red team `scripts/redteam_titres.py` (TI1-TI6), `tests/test_titres.py`.** Fixed examples and escaping (TI1); on every title of
the warehouse: never longer, idempotent, no word outside the official title and the closed list (TI2); no two official titles of one
establishment and campaign sharing a short title (TI3); wiring: no official title printed raw outside the formation page, the
official title under a shortened one, no rule reading the short title (TI4); mutation test 14/14 (TI5); docs (TI6).

## Transférer ma liste sur un autre appareil et kit pour la classe (owner, 2026-11-27, PR 17)

**Why.** SupCompass keeps no account: the list and the profile live in one browser. A student who prepares her list on a school
computer had no way to find it on her phone. A teacher in the 2026-11-25 audit, M. Dubois, could help one student at a time but
had nothing for a whole class.

**What changes.**
- **« Transférer sur mon autre appareil »**: a card in Mes vœux (in terminale and outside it) and in Mon profil.
  - The link `#/transfert/<…>` carries the list's codes and the profile, **the average included**. The owner allowed this
    exception (2026-11-27) to « a shared list never carries the average », because it is the same person.
  - It never carries the académie, the lycée, the town, the « boursier » box or the project drafts. The card says so and tells
    the student the link is for herself only.
  - Everything sits after the « # »: nothing is sent to the server, nothing is stored.
  - The QR code is drawn in the browser by qrcode-generator 1.4.4 (MIT, Kazuhiko Arase), vendored unchanged in
    `static/vendor/qrcode/` and loaded on demand. It is black on white in both themes, and the legal page credits the library.
- **The other device** reads the link (`transferRead`: codes cleaned, every field validated; an unreadable average, pair or
  route is dropped and said, never defaulted) and shows what it holds next to what the device already has.
  - On a device with no list and no profile, « Installer sur cet appareil » does it in one click.
  - Otherwise « Remplacer » asks a second click. The device keeps its own académie, lycée and « boursier » box. « Ajouter
    seulement les formations » merges the codes and never touches the profile.
  - The link is then removed from the address bar.
- **The teacher's kit** (`#/kit`, linked from « Accompagner un élève »): a one-hour session in six timed steps, points to watch
  (never a chance, the fiche prevails, no name, mark or rank asked), and a students' sheet that prints on its own page with
  the site's address as a QR code.

**Red team** `scripts/redteam_transfert.py` (TF1-TF9), run by `tests/test_transfert.py`:
- **TF1:** the round trip.
- **TF2:** hostile links against an independent oracle.
- **TF3:** the QR matrix equals the Python `qrcode` package's for the same version, level M and byte mode
  (`requirements-pipeline.txt` only, never shipped).
- **TF4:** installing: what is kept, the second click, the cleared link.
- **TF5:** the kit's wording (vouvoiement, no chance, sentences of 30 words at most, no figure).
- **TF6:** privacy, credits, and the vendored file's digest.
- **TF7 (browser, nightly):** both devices in a browser.
- **TF9:** a mutation test, 20 seeded bugs caught.

## Mes vœux en apprentissage (owner, 2026-11-28, PR 18)

The owner reversed the 2026-11-08 rule that kept apprenticeship offers out of « Mes vœux »: a student who wants an apprenticeship
(the testers' Yanis) keeps them in a **separate list**, with its own counter.

**The list.**
- « Ajouter à mes vœux en apprentissage » sits on the search card of an offer listed apart and beside each CFA of a formation
  (the search card's apprenticeship block and the formation page's « Et en apprentissage ? » card).
- The list lives in this browser (`voeuxApp`, key `voeuxApp`): codes only, cleaned like the main list, 10 at most.
- « Mes vœux » shows it in its own card, in both situations (terminale and « Je me réoriente »), even when the main list is empty.
  It is read by `/api/apprentissage/voeux?ids=` (`apprentissage.voeux`): codes only, `no-store`, no audience event.
- Each offer comes with its Parcoursup page, its town and distance, and the initial formation of the same establishment when the
  map attaches it. An offer absent from the latest map says « vérifiez sur Parcoursup qu'elle existe toujours ».
- **No zone, no rate, no SIES figure**: none is published for these offers. They are never counted in the reading of the list,
  never a safety, never sent with the zones (the profile bar, Plan B, « Compléter », « Avant de confirmer » do not read them).
- The number of apprenticeship vœux Parcoursup allows comes from the official calendar (`calendrier.regles`: « 10 vœux
  supplémentaires », and apprenticeship vœux still possible after the last day); unknown = « vérifiez sur parcoursup.gouv.fr ».
- « Transférer sur mon autre appareil » carries the list too (`p=` in the link, cleaned like the list).

**The contract and the minimum pay, quoted.** `aides.r_apprenti` reads service-public.gouv.fr's « Contrat d'apprentissage » page
(F2918, fetched by the `suptracker-aides` workflow): the table « Rémunération brute mensuelle minimale d'un apprenti » (4 age
columns, 3 contract years, every cell's printed lines verbatim, only the page's « : titleContent » markers dropped), its three
notes, the page's two sentences on the work contract and the employer, its « Vérifié le » date and its own links. Fixed checks:
three years in order, the percentages rise with the year and never fall with the age; any mismatch drops the item and the audit
says so. The quote is shown, folded, in the apprenticeship card of « Mes vœux » and of the formation page. **SupCompass never
computes a salary**: the euro amounts shown are the page's own, inside the quote.

Red team `scripts/redteam_apprentissage_voeux.py` (AV1-AV8): an independent reading of the official table, doctored pages, the
list re-derived (crafted and 60 real offers), the route, the card in Node (escaping, no zone or rate, the calendar's number or
« vérifiez », euro amounts only quoted), the store and who reads it, the wiring, and 25 mutants.

## Après le 1er juin (PR 19, owner 2026-11-28)

**Why.** From 1 June, the formations answer the vœux on Parcoursup. Students then need to know what each answer means, when to reply, and what to do without a proposal. The plan of 2026-11-26 cut one idea: printing last year's last-called rank next to a student's real waiting-list position would build a probability.

**What changes.** A new page `#/apres-juin`, in the Calendrier tab, linked from the calendar page and from its « classez » and « phase complémentaire » steps.
- **The dates:** step 3 of the official calendar, as the calendar page reads it.
- **The calendar's own sentences, quoted word for word:**
  - « Consultez dans votre dossier… (Oui ou Oui-si) »;
  - « Faites votre choix : vous devez répondre dans les délais… »;
  - « Entre le … inclus : classez vos vœux en attente. »
  - Each sentence is matched WHOLE by a fixed rule in `calendrier.REGLES_ADMISSION`, and only when every version of the PDF prints it; otherwise it is not shown.
  - The number of new vœux in the complementary phase is read the same way, else « vérifiez sur parcoursup.gouv.fr ».
- **The formations' answers and what you can do:** quoted from service-public.gouv.fr « Première inscription » (F2861, checked on 6 November 2026), fetched by the `suptracker-aides` workflow.
  - What is quoted: the three answers (« Proposition d'admission », « En attente d'une place », « Refus »), the four « Si vous recevez … » sentences (the last names the commission d'accès à l'enseignement supérieur) and the « 3e étape : l'inscription définitive ».
  - It is read by one fixed rule, `aides.r_reponses`. Its checks: three answers, the first a proposal, one a waiting place; four situations, one naming the commission. A page that no longer matches drops the block: the card then says so and links the official page.
  - The meanings are quoted, with one exception: no page read here explains « oui, si » (the calendar names it, F2861 does not). SupCompass
    explains it itself, in the owner's words, in a box marked « Explication de SupCompass » (see « Oui, si » below).
- **Your vœux:** each vœu's name and a link to its own page (how far its list was called), plus « Comprendre l'appel ». There is no depth beside the list, no input field, and never a rank asked.
- **Phase complémentaire:**
  - First, the official live list on Parcoursup, from the date the calendar prints.
  - Then, to prepare, the formations that admitted candidates in the complementary phase in the latest campaign. The link opens the search page with that filter.
  - Then how often that repeats, measured on the two latest campaigns: 73.6 % (4,479 of 6,087) of those that admitted some in 2024 did again in 2025, against 19.1 % (1,423 of 7,453) of the others.
  - These are labelled « estimation », with their counts, and « pas des places cette année ».
- **Routes:**
  - `/api/apres-juin` takes no parameter and is shared-cached.
  - `/api/apres-juin/voeux?ids=` reads the list's codes only: no-store, no audience event.

**Red team** `scripts/redteam_apresjuin.py` (AJ1-AJ8), run by `tests/test_apresjuin.py`:
- **AJ1:** an independent reading of every PDF version, plus doctored versions.
- **AJ2:** the repeat counted with Python sets, on crafted rows and on the real data.
- **AJ3:** the routes.
- **AJ4:** the page rendered in Node: escaping, quotes shown only when read, no typed number, no rank asked.
- **AJ5:** wiring.
- **AJ6:** plain words.
- **AJ7:** the official answers: an independent reading of the page, plus 6 doctored pages.
- **AJ8:** mutation test.

**PR 20 (owner, 2026-11-28): option A.** The « Robustesse 2035 » tile stays in L'essentiel as it is; no code change. RF12 keeps guarding it.

## Audit 3 fixes (PR 22, 2026-11-28)

The third global audit (same rubric, four independent testers, Lighthouse, axe, the nightly browser suite) found eleven
points below the 90/100 target. Each fix keeps the existing rules and has a red-team check that fails without it.

- **Search, two acronyms that never go together** (`search._either`, red team SC7). « BTS MCO NDRC » returned 0 results: the
  engine dropped « BTS », then looked for formations that are both MCO and NDRC. Recognised words (tags) whose formations are
  pairwise disjoint are now read as alternatives (« Au choix : mco ou ndrc »), every other word still required; never « partial ».
  A concept that IS dropped loses its « Mot compris » chip. Gold set and both holdouts stay at 100 %. `INDEX_VERSION` changes:
  the data workflow rebuilds the index.
- **Identical search cards** (layer detail `precision`, red team CO3). Five « Licence - Economie et gestion » of one university
  looked the same: each card now prints the formation page's own line (`planb.complement_fiche`: « Economie et gestion -
  Droit », « - Sociologie »…), escaped.
- **Open days, formation box** (red team PO5). The box also uses the search engine's codes for the typed words
  (`/api/search/codes`, words only, never the town), so « BUT GEA » or « IFSI » find their days.
- **Compléter ma liste** says what each zone was read on (`zoneAxisNote`), like every other zone spot.
- **Phone tooltips** are a band above the tab bar, never cut by the screen's edge.
- **Outside terminale**: the lycée aids (mérite, mobilité Parcoursup) are folded with their tiles and the help page for adults
  is linked (red team AI4); « Selon votre bac » is titled « Selon le bac des candidats en terminale » (AD7); the estimate's method
  stays said once (REO_METHOD), never repeated on every row of a list (Sarah: 13 phone screens).
- **Town in « Mon profil »**: a name only ONE commune carries is saved as typed; homonyms still ask to choose (VP4).
- **Words**: « Hors-profil » (no « statistique »), « l'académie d'Aix-Marseille » (`acadDe`), « Ce n'est pas une chance
  d'admission » in L'essentiel's access tile, no PR number or « retraitement du propriétaire » in the public source titles,
  and the 10 map names with an SQL-escaped apostrophe (« L''ALIMENTATION ») written back as one (`harmonize.CARTO_QUOTES`, TY6).
- **Second pass on the testers' notes**: « Compléter ma liste » says what its zones were read on (ZP7; the search card
  already prints the pair figure); the « moins de 10 admis » badge says « lecture moins solide »; the ministry's group names of « Où je me situe » are
  displayed in words (`typeName`: « BUT, secteur des services », « l'univers », LA11; keys unchanged); the job page's hiring and
  2030 cards are headed by the family's name, its code kept in « Détail du calcul »; the phone's « i » buttons are 24 px.
- **Third pass (audit 4 testers)**: the open-days box also reads the engine's word groups on an apprenticeship offer's name
  (« BTS MCO » near Roubaix: 2 days, now 15; PO5); a warning badge wraps instead of widening Mes vœux (417 px for 390); the
  formation tabs wrap on a wide screen (« Historique » cut at 1366 px); the quality page prints French dates and decimals
  (`frStamp`); report labels drop an SQL-escaped apostrophe (`rpLabel`, « Systemes d''information »); a search card says
  « · académie de Nantes » (never « Angers (Nantes) »); the transfer button is « Copier le lien de transfert »; the prévision card
  says the target year is not yet published (LA11/LA13).
- **Fourth pass (audit 4, provisional 87.7/100)**: a safety read on fewer than 10 admits of the student's bac is no longer
  counted « sûre » (`voeux.read_list` = `readList`, as Plan B and Compléter already rule; SL3, V, LE); the search page names a kept
  type of diploma with the other kept filters (« BUT GEA » gave 0 results, MQ); no zone badge while the zones load; the
  profile's mention must be chosen (no preset « Assez bien ») and the first save is confirmed where the student looks;
  « Où je me situe » opens on one sentence (where the admits with the student's pair went, shares, never a chance); near home the
  cost card says a studio's rent may not apply (VP4); « Je me réoriente » keeps the type and mention chosen; the card's average
  share says « des admis » and L'essentiel's profile figure « ont reçu une proposition ».
- **Audit 5 (88.1/100) fixes**: the dates say « 1er » (`fr1er`); Escape no longer empties the search place; L'essentiel describes
  the official rate as published (« classés assez haut pour recevoir une proposition »); outside terminale « Et maintenant ? » gives
  the adult's steps; « Je me réoriente » says how many formations its filters keep; the absent badge says « vérifiez qu'elle existe
  toujours » in words; the zone help says the rate is the pair's when the jury publishes it; a non-selective card under 100 % says
  « plus de candidats que de places »; Mes vœux explains a safety that is not sure (small cohort or uncertain); a bac techno /
  pro student is never asked for specialties in « Selon votre bac »; « Suivantes » opens the new page at its top; the engine's
  alternatives make one word group for the apprenticeship offers' names (`api.either_groups`, SC7: « BTS MCO NDRC apprentissage »
  kept no CFA).

## Combien gagnent les diplômés ? (PR S1, owner 2026-12-01)

The « Emploi et métiers » tab of a formation page carries a salary card (`salaires.py`, `/api/formation` key `salaires`,
`salairesCard` in `app.js`), right after the insertion card.

- **InserSup** (higher-education ministry, Licence Ouverte): net monthly salary converted to a full-time equivalent, of the graduates
  in salaried employment in France 18 months after the diploma, as the three published values (a quarter earned less than the
  first, half less than the median, a quarter more than the third). The salary is published for older classes only (2022 in the
  2026-07 release, while the employment rates reach 2024): each type's salary class is read from its national row
  (`salary_year`), never assumed. No salary is published for the BUT (said on the page).
  - Licence / LAS: the masters of the licence's university in its discipline (the sprint-7 link), the university's and France's
    « all masters », then « si vous vous arrêtez après la licence » (the university's « toute licence générale », France's).
    Masters are listed by leavers, never by salary; masked ones are counted, a diploma published in several parts is named
    without a figure; an unknown discipline keeps the university's totals.
  - « Ecole d'Ingénieur » / « Ecole de Commerce »: the school's own totals (Paysage id), every entry route mixed (said), beside France.
- **Céreq Génération 2017**: the median monthly income (net, bonuses included, NOT converted to a full time) of the young people in
  employment 3 and 6 years after leaving, France as a whole, by highest diploma. It moved from the Céreq card to this card (one
  figure, one place).
- Never recomputed, averaged or merged; never « vous gagnerez » (« ce sont des salaires passés »).

Red team `scripts/redteam_salaires.py` (SA1-SA5: independent SQL re-derivation, invariants, Node render, wiring, 16 mutants) on a
crafted warehouse and, with `--real`, on the committed one; `tests/test_salaires.py`.

## Combien on gagne, par métier (PR S2, owner 2026-12-01)

The job page has a « Combien on gagne » tab (`salaires_metier.py`, `metiers.detail` key `salaires`, `metierSalairesCard`).

- **Source:** Insee, « Salaires dans le secteur privé / dans la fonction publique par catégorie socioprofessionnelle détaillée »
  (Licence Ouverte), fetched by the `suptracker-salaires` workflow into `data/salaires/` (resource URLs read from the data.gouv.fr API,
  Insee hosts only; the host is blocked in the sandbox). Checked on the first files: only the MEAN net monthly salary converted to a
  full time is published per profession (no median, no quartile), with the full-time headcount; 365 private professions (2025) and
  71 public ones (2024), with the under-30 band. The newest file of each dataset is read.
- **Link:** job ROME codes -> FAP-2009 families (sprint 13) -> PCS 2003 professions of each family (Dares xls « Table de
  correspondance PCS-2003, Rome-V3 vers Fap-2009 ») -> the Insee PCS-ESE code of the same code. A 2017 split code the table does not
  carry gets no link. 932 of the 1,124 Onisep jobs get at least one profession with a salary (measured 2026-12-01).
- **Page:** the range over professions (lowest - highest mean, never an average), then each profession with its private mean, its
  under-30 mean and its public mean when published, ordered by headcount (never by salary); « en moyenne », « pas de médiane », the
  under-30 band is not a starting salary, name-linked codes flagged « moins sûr », never « vous gagnerez ».
- The Dares « Portraits statistiques des métiers » page refuses robots: no Dares figure yet (the owner may commit its file by hand).

Red team `scripts/redteam_salaires_metier.py` (SM1-SM9: own parse of the Insee files and of the Dares xls, own join, Node render,
wiring, 25 mutants) on crafted files and, with `--real`, on the committed ones; `tests/test_salaires_metier.py`.

### What the figures leave out (PR S3, owner 2026-12-01)

- **Own account.** Many professions of a job's families belong to the self-employed groups of the PCS 2003 (1 farmers, 2 craftsmen,
  shopkeepers and business owners, category 31 liberal professions). An independent's income is not a salary: the card names these
  professions, folded, and says the figures count only employees (292 jobs). Insee still publishes the salaried part of some of them
  (salaried dentists 311C, company heads paid as employees 23x, « artisans salariés de leur entreprise » 210X). A job whose
  professions are all of these groups and have no figure says « Ce métier s'exerce à son compte ».
- **No figure.** The salaried professions of the families that the Insee files do not carry are named, folded (237 jobs), never given
  another profession's figure. The search for an official passage: Insee says PCS-ESE 2017 = PCS-ESE 2003 plus 17 public-service codes
  (« Table de correspondance 2003/2017 », kept in data/salaires), and publishes NO table between the household PCS 2003 the Dares
  tables use and the PCS-ESE. The 40 jobs without a salary all reach one of 7 household codes the PCS-ESE splits (342e, 342a, 561a,
  461a, 543d, 352b, 656a): they keep « pas de salaire publié » until the owner confirms each split.
- **Splits confirmed by the owner (PR S4, 2026-12-01).** `salaires_metier.PCS_ESE_SPLITS`: 342e -> 342f/342g/342h, 342a -> 342b,
  561a -> 561b/561c, 461a -> 461b, 543d -> 543g/543h, 656a -> 656c (table `core.salaire_pcs_split`). Each split code is absent
  from Insee's PCS-ESE 2017 list, each target present with the same first 3 digits (red team SM9 reads Insee's own lists). A
  profession reached that way names the older one (« Ancienne profession : « … », découpée par l'Insee »). 352b « auteurs
  littéraires » is NOT split (the same code exists in the PCS-ESE): Insee publishes no salary for it. Coverage: 969 of 1,124 jobs
  (+37); 3 jobs left without a salary (écrivain, écrivain public, scénariste).
- The workflow now also keeps the Insee PCS 2003 lists (levels 1-4), the PCS-ESE 2017 lists and the added-codes file
  (`insee_pcs_*`, registered as `insee_pcs_nomenclatures`); red team SM7 reads the self-employed groups from Insee's own level-4 ->
  level-1/2 file, never from the module's digit rule.


## Trust before the map opens (PR T1, owner's answers to the red team of 2 December 2026)

- **No API documentation in production** (decision 10). FastAPI is created with `docs_url`, `redoc_url` and `openapi_url` set to
  `None`: `/docs`, `/redoc`, `/openapi.json` answer the site's 404 with the ordinary security policy. The wider documentation
  policy (`securite.CSP_DOCS`, jsDelivr and Google fonts) and its cache rule are gone. The red teams still read the schema in
  memory (`api.app.openapi()`).
- **The privacy page says what the analytics code does.** The pseudonym changes each day, so it never links two DAYS (the page
  no longer says « deux visites », which was false within a day). A typed search appears once at least `K_ANON`
  different visitors typed it on one same day (SC-12, 2026-12-22; the page said « jours différents » until 2026-12-24). For `SEEN_TTL` seconds
  (2 days, one constant now read by the Redis Lua script, its SQLite twin and the page) the day's pseudonym stays beside what
  it was counted for (fiches seen, typed searches, actions, the list answer), only so that each visitor counts once a day.
  The storage keeps that promise (Codex): the Redis `seen` set gets its expiry ONCE (its first token), never pushed back by later
  events; distinct visitors live in HyperLogLogs (no member kept); the SQLite fallback keeps a pseudonym `SEEN_TTL` only, counts
  each day key's distinct visitors in a `pc:<key>` counter (a group of days is their sum: the pseudonym changes daily), purges
  at every write, and cuts back a file written by the old code (members kept 400 days) when it opens.
- **Prévision.** The card no longer says the official figures of the next campaign are « pas encore publiés » (the fiche may
  already show some): the ranges replace no official figure, and a published one prevails (decision 1; preparing the 2026
  data for 2027 ranges is PR T3).
- **`DATA-LICENSE.md`** at the repository root, generated from `sources.py` (`data_license_md`): the tables derived from the
  four ODbL sources (Onisep Idéo, Onisep structures, SNCF fares, SNCF stations) are offered under the ODbL 1.0 (share-alike);
  every other figure keeps its producer's licence, listed.
- Red team `scripts/redteam_confiance.py` (CF1-CF5, 13 mutants): the documentation paths, the privacy text against the code
  (the visitor-day threshold re-derived from the dashboard's own code, the TTL from the Lua script), the Prévision wording,
  the licence file against the register with its own ODbL rule. `redteam_securite` SE1 checks the paths answer 404 with the
  ordinary policy (mutant: Swagger served again); QC2 reads the visitor-day sentence.


## Safe data before the map opens (PR T2, owner's answers to the red team of 2 December 2026)

- **The daily build's gate.** Before a new warehouse is committed, `scripts/data_gate.py` runs the red teams of what the daily
  harvests feed, in their real-data mode, on the NEW warehouse: jury reports (`redteam_rapports`), the fiches' grids
  (`redteam_grilles`) and the open days (`redteam_jpo`), about 6 minutes in all. A red check stops the job before its commit step:
  the site keeps its previous warehouse. Until now only the SIES identities and the persona were checked there. The build's
  timeout goes from 60 to 90 minutes.
- **« Données pas à jour ».** `.github/workflows/suptracker-fraicheur.yml` runs `scripts/fraicheur.py` every day at 13:23 UTC,
  after the 10:37 build, and opens (or comments) the issue « Données pas à jour » when the last data build on main failed, new
  inputs have waited more than 3 days for a published warehouse (the harvest fingerprint differs and the first commit after
  `built_at` on a content path the fingerprint hashes is older; the paths are read from `harvest_fingerprint.sh`, so a date-only
  refresh of `etat.csv` or a fetch's `last_run.json` never starts the timer: Codex), more than 10 % of the fiches of the newest map's formations could not be read, an official aid stopped matching its
  rule (the aids waiting for the owner's copy are named, never an alarm), the 2027 map is held and the site's
  list of formations does not follow it, or the archive nears 4 GB. Green
  again: the issue is closed. An unreachable GitHub API is said, never an alarm. Measured on 2 December: 56 of 25,793 fiches unread
  (0.2 %), every aid read (IFSI waiting for the owner's copy), archive 2.08 GB. Since 26 December the alert no longer rings for two
  expected states: the fiches of formations gone from the 2027 map (2,812 of the 3,133 unread), and a map held for the apprenticeship
  offers only while the site already lists the 2027 formations (89.4 % of the initial ones known in 2026; both are said in the report).
- **2027 map guard.** A NEW cartographie session (from `CARTO_GUARD_FROM` = 2027) is served only once it lists at least 80 % of
  the formations of the session before it (`harmonize.carto_guard`); until then the site keeps the previous session whole (map,
  apprenticeship offers, fiche harvest, « vérifiez qu'elle existe toujours »). The measure is stored in `meta.carto_garde` and
  printed by the freshness check. 80 %, not the 90 % first planned: on the real export the complete 2026 map lists 89.5 % of the
  25,827 formations of the 2025 map (23,118): a normal year loses about 10 %, and 90 % would have held a complete map. Red team
  DS6 checks that a normal year still passes with at least 5 points of margin. The owner confirmed 80 % on 2 December.
  A held map is no longer a failing check (owner, 20 December, when the 2027 map listed 72.7 % of 2026's formations): DS6 then
  requires the 2026 map served whole and the freshness report saying it; DS8 judges that rule on crafted cases, with five mutants.
- **Decision 9.** Once the repository's archive reaches 3.5 GB (`ARCHIVE_ALERT`), the scheduled builds (daily and after a fetch)
  run on Monday, Wednesday and Friday only (`fraicheur.py --rythme`, asked by `suptracker-data` before its fingerprint); the
  weekly Monday build and a manual run never ask. An unknown size never skips a build. The size is measured on every freshness run
  and written in its summary (no commit: a commit to main would redeploy the site).
- Red team `scripts/redteam_donnees.py` (DS1-DS10): the guard on crafted exports (85 %, 89.95 % held; 90.0 %, 97.5 %
  served; 2026 never held), each alarm alone flipping its own check with exact edges, the rhythm by weekday, the gate's place
  before the commit and its behaviour with a red or crashing red team (swapped in memory), the freshness workflow; DS6 on real data.


## Ready for the 2026 campaign (PR T3, owner's answers to the red team of 2 December 2026)

The owner keeps Prévision n+1 (decision 1) and asked that the arrival of the 2026 SIES data be prepared so the ranges move to
2027 on their own; the switch itself waits for the end of the freeze (decision 7: no 2026 data before 12 March 2027).

- **One place for the years.** `config.YEARS` decides everything: `calibration.HOLDOUT` = the latest campaign, the calibration
  transitions = the two before it, the zone stability = the two latest transitions (`PERSISTENCE_TARGETS`), the Prévision's
  calibration year = the hold-out minus one. Today: hold-out 2025, (2023, 2024), (2024, 2025), 2024, as before (no figure moves).
- **No typed span.** Every « 2022–2025 » or « 2022 à 2025 » a student reads comes from `config.years_span()` / `years_a()` (method
  texts, 404 messages, the trust page, the home summary, the calendar note, the source register) or, in the page, from
  `/api/meta`'s years (`yearsSpan()`, `yearsA()`; « Mes vœux »'s out-of-profile message is a getter so it reads them when shown).
- **Rehearsal.** `tests/test_rehearsal.py` builds a synthetic warehouse with a 2026 campaign (config patched in a fresh process,
  as the owner's update will do): years 2022-2026, forecasts for 2027 from 2026, hold-out 2026, serving rows for 2027.
- **The day of the switch (after 11 March 2027):** add 2026 to `config.YEARS`, run the data workflow on the branch, read the
  red teams; nothing else to edit.
- Red team `scripts/redteam_annees.py` (AN1-AN7, 16 mutants): no span typed (an `ast` scan of the package's strings, docstrings
  aside, and the page files), the texts and years of a process with 2026 added, the page helpers in Node, the rehearsal (AN4),
  and the freeze (AN5: until 11 March 2027 included, `config.YEARS` ends in 2025).
- The single years of the calibration are read too (Codex): the Prévision and repère method texts, the glossary's
  « Prévision » entry and the repère note under « Où je me situe » take the calibration and hold-out campaigns from
  `calibration` / `prevision` (the calibration summary serves `calibration`). With 2026 added, they read « réglée sur 2024
  et 2025, puis testée sur 2026 » (AN7: no year typed beside these verbs, the texts of a process with 2026 added, the
  note in Node).


## One zone, one answer (PR T4, owner's answers to the red team of 2 December 2026)

Decision 2: a student reads « sécurité solide », never « sécurité sûre », and learns how often such a sécurité stayed one.

- **« Sécurité solide ».** The words change everywhere a student reads them (profile bar, Mes vœux, the guide, « Avant de
  confirmer », the dashboard, the privacy page, the method texts). The rule does not: a sécurité that is not « incertaine » and
  not read on fewer than `journey.SMALL_COHORT` (10) admits of the student's bac, as `voeux.read_list` and `planb.usable` count
  it. The definition (`solideDef`) reads `ZONE_RULES` and `SMALL_COHORT`, never a typed threshold. The « aucune sécurité » alert,
  « Compléter ma liste » and the success indicator are unchanged.
- **Measured stability.** `calibration.solide_persistence` counts the bac général sécurités solides of each transition of
  `PERSISTENCE_TARGETS` still sécurités the next campaign; stored in `mart.solide_persistence`, served in `/api/meta` (`solide`),
  printed under the definition (« environ 8 sécurités solides sur 10 … Un repère mesuré, pas une promesse ») for a bac général
  only; nothing when the table is absent. On real data: 11,666 sécurités, 82 %.
- **Small cohort everywhere a zone is drawn.** `zoneBadgeOf(row)` draws the zone with the « peu d'admis de votre bac » badge
  (a small-cohort sécurité is drawn « incertaine », never « large »): « Où je me situe », Mes vœux, the search cards
  (`/api/carte/zones` carries `incertaines` and `petites`, `carteZonesLocal` keeps them), L'essentiel's zone tile, Plan B's target,
  the shared list, the robustesse card of Mes vœux.
- **Texts per bac route.** `zoneHelp`, `zoneAxis` and the legend say « vos deux spécialités » to a bac général only; to a bac
  techno / pro they say the zone is read on the estimated access of the student's bac. « Filière accessible » reads « On y
  trouve des bacs technos / pros » for those routes (`gateLabel`, rows and legend).
- **Published zeros.** Where SIES publishes candidates of the route and 0 proposals, the page says « aucune proposition », the
  count and « rare pour ce bac », never « 0 % » or « fermé »: stage 2's `zero_publie`, the search card (`carte.bac_lines` `zero`,
  617 lines on real data), Mes vœux, « Où je me situe », L'essentiel.
- Red team `scripts/redteam_zone_unique.py` (ZU1-ZU7, 29 mutants); `tests/test_zone_unique.py`.

## Paid formations and a shorter « Compléter ma liste » (PR T5, owner's answers to the red team of 2 December 2026)

Decision 8, plus the recommendations the owner accepted: a fee-charging private formation is named the same way everywhere, and
the student's own list comes sooner on a phone.

- **One paid rule, one badge.** `planb.paid` (« Privé enseignement supérieur » / « Privé hors contrat », the map's `prive`) is
  carried by:
  - every row of Mes vœux, read or not (`voeux.evaluate`);
  - the reorientation list (`/api/reorientation/voeux`);
  - the job routes' formations (`parcours.entry_formations`, 10th value);
  - Plan B and Compléter.

  The page draws one helper, `paidBadge` (« privé payant », its help in the title), on Mes vœux (both situations), the shared
  list, Plan B, Compléter, the reorientation list and the job page's rows. It replaces the hand-written « privé : frais possibles »
  and « privé, frais de scolarité ».
- **Job routes count, never reorder.** A route says how many of its formations are paid (`paPaidLine`: « 2 formations sur 9 sont
  dans des établissements privés payants »). Routes keep their order by places, rows their order by the student's town.
- **Compléter ma liste.**
  - Formations taught ENTIRELY at a distance (the cartographie's `distance` = « totale ») come last (`voeux.remote`, page twin
    `pbOrder(…, true)`; Plan B's order is unchanged). They carry the badge « entièrement à distance ».
  - « Loin de vos vœux » marks a suggestion more than `LOIN_KM` (200 km) from the nearest vœu of its filière AND outside the
    student's académie (`voeux.loin`, twin `loinDe`).
  - One suggestion per filière is shown and the others are folded (« Voir les N autres suggestions »).
  - The rules and the card's introduction are folded under « Comment ces suggestions sont choisies »; the « pas des chances »
    sentence stays visible.
- **The list sooner.** In « Lecture de votre liste », the definition of a sécurité solide and the counting caveat are folded under
  « Pas vos chances d'admission : comment lire ces repères » (nothing removed). On an emulated Pixel 5 the list's card now starts at
  2.45 screens (2.85 before; budget 2.5).
- Red team `scripts/redteam_payant.py` (PC1-PC7, 20 mutants; PC7 measures the phone in `--browser` and in the nightly suite);
  `tests/test_payant.py`. On real data PC1 compares 2,084 rows with the contract column; PC4 replays Compléter for 56 filières
  (14 remote and 274 far suggestions met).

## « Vente » and « commerce » in the search (PR T6, owner's answers to the red team of 2 December 2026)

The red team typed what a student says: « BTS vente », « BTS commerce ». No BTS label carries those words (the ministry writes
« Management commercial opérationnel », « Négociation et digitalisation de la relation client »), so the engine dropped the word
(« Ignoré : vente ») and listed every BTS, industrial ones first; « vente » alone gave 18 formations, none an MCO or NDRC. « BTS
MUC » and « BTS NRC », the former names families still use, listed every BTS too.

- **Concept words.** `search.CONCEPTS` maps vente, vendre, vendeur, vendeuse, commerce, commercial, commerciale and commerciaux to
  the concept `t_vente`: the formations whose title is a sales diploma (MCO, NDRC, commerce international, CCST, BUT TC,
  technico-commercial specialties, vendeur-conseil, vente à distance). The word keeps every formation its own text matches
  (écoles de commerce, a licence « parcours vente ») and the concept's formations are ADDED, weighed as a match in the title. The
  chip says it: « Mot compris : vente → vente et commerce ». Banking, insurance and real estate are not in the concept.
- **Former names.** « MUC » / « management des unités commerciales » read as MCO, « NRC » / « négociation (et) relation client »
  as NDRC: the same answers, the chip naming what was typed.
- **The page agrees.** `search.offer_terms` gives a concept word its concept's label phrases, so the apprenticeship offers named
  « Management commercial opérationnel » match « vente », and the sort counts the word as carried.
- **Nothing else moves.** Every other gold-set and holdout query gives the same codes in the same order; the gold set (51 queries,
  5 new) and the holdouts (30 and 23, 3 new) pass at 100 %. The new queries failed before (gold 92.2 %, holdout 2 91.3 %).
- **A dropped word says nothing more (Codex).** When no formation carries every word (« BTS vente maintenance »), the relaxing rule
  drops one; a dropped concept word loses its « → vente et commerce » chip and only « Ignoré : vente » remains.
- Red team `scripts/redteam_vente.py` (VE1-VE7, 8 mutants; crafted warehouse + `--real`); `tests/test_vente.py`.

## « Comprendre les chiffres » and a shorter « Mes vœux » (PR T7, owner's answers to the red team of 2 December 2026)

- **One entry for the national figures.** « Comprendre » (wide screen) and « Plus » (phone) listed seven reading aids. Five of them
  read national figures for analysts (Comprendre l'appel, Vraie sélectivité, Observatoire, Spécialités, Qualité des données): they now
  sit behind one page, `#/chiffres` « Comprendre les chiffres », which names each page with one sentence and links « Nos chiffres et
  ceux de Parcoursup ». The menus keep Comparateur, Comprendre les chiffres and Glossaire. Every page keeps its address, its analytics
  route, its indexable version and its content; opened, it marks the hub's entry in the menus.
- **Mes vœux on a phone.** Three secondary cards are folded under their title: « Admission et avenir des métiers, côte à côte »
  (decision 4), « Partager ou imprimer ma liste » and « Transférer sur mon autre appareil ». Their content is unchanged. The list, its
  reading, « Compléter ma liste » and « Avant de confirmer » stay open. Measured on a Pixel 5 with five vœux on the real warehouse:
  13.6 screens before, 10.5 after.
- Red team `scripts/redteam_pages_courtes.py` (PG1-PG6, 15 mutants; PG6 drives the menus and measures the folds in a browser, in the
  nightly suite and before each merge); `tests/test_pages_courtes.py`. The red teams that listed the menus (navigation U1, appel A6,
  observatoire OB7) read the hub instead; the guide and transfer browser checks open the folded card before clicking in it.


## Concrete landmarks before the map opens (PR T8, owner's answers to the red team of 2 December 2026)

- **« Salaire » on the job page.** L'essentiel gains a sixth tile (decision 5). It shows the range of the Insee means of the job's
  professions, the same figures as « Combien on gagne »: private sector and civil service on two lines, each with its own year (owner,
  2026-12-03: « les deux »). It is never an average computed by the site, never « vous gagnerez ». With no figure, the tile says why
  (« surtout exercé à son compte » or « pas de salaire publié par l'Insee »). A click opens the « Combien on gagne » tab.
- **Countdown to the next official step.** The home (under the hero), Mes vœux (both situations: under the explanation of an empty list,
  as the first line of « Avant de confirmer » for a list, never in the heading, where it pushed the list past PC7's 2.5 phone screens), the calendar
  page and the kit print one line: « Prochaine étape dans 14 jours : Ouverture de la carte des formations 2027… », « demain » or
  « aujourd'hui » on the last days, and the step in progress. It reads only the VERIFIED dates of the official calendar
  (`/api/calendrier`, no parameter, asked once per visit). A step whose date is not verified gets no count, only « à vérifier sur
  parcoursup.gouv.fr ». A step already started puts every earlier step behind it. Nothing about the student is sent.
- **Teacher kit by period.** Four one-hour sessions follow the calendar: before the vœux open, while they are formulated, before the
  confirmation, and during the answers. The page picks the session from the verified dates (an unread date shows the first session and
  says so), and the teacher can choose another. The students' sheet prints the QR code, three actions and a check list on one page.
  Our own words only: official rules (deadlines, what an answer means) stay quoted on « Après le 1er juin ». The red team found that
  PR 17's session summed to 55 minutes for « une heure »: « Explorer et choisir » now lasts 20 minutes.
- Red team `scripts/redteam_reperes.py` (RC1-RC6, 17 mutants). RC1 re-derives each tile from the professions (crafted cases, then
  every 15th real job). RC2 checks the countdown against an oracle written another way on 4,011 calendars. RC4 checks the kit's period
  against an interval oracle on 2,011 calendars. RC6 is a browser check, in the nightly suite and before each merge. The test file is
  `tests/test_reperes.py`. Red team TF5 now sums the kit's minutes instead of reading fixed durations.

## Public pages before the map opens (PR T9, owner's choices of 3 December 2026)

- **« Nos chiffres » and the 2027 fiches.** A new section, « Les fiches de la campagne 2027 », gives the map's opening date only when
  the official calendar verifies it (« Le 17 décembre 2026 »); otherwise it says « à vérifier sur parcoursup.gouv.fr ». It explains
  that each fiche gives the previous campaign's figures. Those read on 16 November 2026 showed 2025. The 2027 fiches should show 2026,
  while SupCompass stops at its latest published year (read from `config.YEARS`, never typed). It names the fiche's « selon mon
  profil » block as Parcoursup's own tool, for students in terminale only. It says our zones are our own reading, that the two are not
  calculated the same way, and that the fiche prevails. The simulator's exact wording could not be read from the build environment
  (the Parcoursup hosts refuse it), so the page names only what the saved fiches show.
- **« Enregistrer mon profil » always in sight.** The save bar of « Mon profil » sticks to the bottom of the screen, above the phone's
  tab bar. On a Pixel 5 it sits on the first screen and stays there while the form scrolls.
- **A shorter « Réussir et poursuivre ».** The « licence → master » card shows the 5 masters with the most admits first. The others
  are under « Voir les N autres masters », and none is lost. The AI exposure and human complementarity columns moved into « Détail du
  calcul », with every master and the explanation of the ranges. On a phone the tab went from 17.9 to 9.6 screens (a big licence) and
  from 13.0 to 9.7 screens.
- **A public `/kit`.** The teachers' kit has an address that can be read without JavaScript and is in the sitemap. The address shows
  the introduction, then the four sessions with their period, their timed steps, the students' three actions and their check list. It
  has its own LearningResource JSON-LD and the page cache policy. The kit has ONE source, the page code: `kit.py` reads `KIT_INTRO`,
  `KIT_SESSIONS` and `KIT_ORDER` from `app.js` with a strict reader that refuses anything outside its subset. When the script loads,
  the app draws the full kit over it.
- **Richer indexable formation pages.** `/formation/<code>` adds « Qui sont les admis » (the published shares of the new bacheliers
  admitted, by bac and by mention). It also adds « Le rapport public du jury » when the formation's OWN report of the page's campaign
  is cross-checked: the total, then one stacked table per bac with the published counts and the rate they give. Masked bacs are said,
  and the source is credited. Another session's report or an unchecked one is never shown. Names are printed without their double
  spaces, the related formations' too. Report labels go through `seo.rp_label`, the twin of `rpLabel`.
- Red team `scripts/redteam_pages_publiques.py` (PP1-PP6, 23 mutants). PP2 compares `kit.py`'s reading with Node's evaluation of the
  same lines of `app.js`. PP4 re-derives every report row from `core.rapport_doublette` (not through `rapports.for_formation`) on 50
  real formations, every masked case and the names with double spaces. PP6 is a browser check (the save bar on a Pixel 5 in light and
  dark, `/kit` and a formation page without JavaScript), in the nightly suite and before each merge. The test file is
  `tests/test_pages_publiques.py`. `redteam_licence_master.py` checks the 5 + folded layout on a crafted 7-master licence (6 new
  mutants), and `redteam_seo.py` lists `/kit` in the sitemap and the router.

## What the testers could not read (audit 7, 3 December 2026)

Four independent testers (a bac général student, a bac pro student, an adult changing course and a teacher) and the measurements
scored the site 88.3 / 100. These fixes answer each problem they hit and that was checked on the real pages.

- **Pair lines in short names.** A report line « Mathématiques Spécialité & Sciences Economiques et Sociales Spécialité » now reads
  « Mathématiques + SES », the names the profile uses (`rpLabel`, twin `seo.rp_label`). A specialty the profile does not name (arts
  plastiques, cinéma, théâtre) only loses its « Spécialité » word. The keys the rules read do not change.
- **Places typed on a phone.** « saint etienne », « St Etienne », « ste foy les lyon » and « l isle d abeau » find their town
  (`lieuKey`: hyphens and apostrophes are spaces, « st » / « ste » are « saint » / « sainte »). A near name is never accepted.
- **Inserjeunes labels.** The ministry prints its BTS labels in lower case without accents. The row that IS this formation is printed
  with the page's own title (`titre`, served with the block), and an option row with a capital. The table is stacked on a phone, each
  figure with its label.
- **« sans mention »**, never « mention sans mention » (`mentionWords`, `profileLine`).
- **The type of diploma on list rows.** Mes vœux, the shared list and the side-by-side robustesse card print « BUT · Informatique »,
  « Licence (L.AS) · … » from the published `fili` (`filiTxt`; « Autre formation » prints nothing).
- **Contact.** The form no longer types « 12 mois ». The retention is the one the privacy page reads from the code (6 months).
- **Classed is not admitted.** Where a small cohort sits beside « classés assez haut », the help says that being ranked high enough
  for an offer does not mean being admitted (the small-cohort help, and L'essentiel's zone tile title: a line there pushed the phone's
  tabs past 2.2 screens, MB5).
- **The reorientation estimate** says it is the official access rate adjusted on the group's proposals, before its counts (22 %
  beside « 783 pour 4 836 » no longer looks like a mistake).
- **A licence's jobs.** Right above the jobs card (round 2), one line says the jobs below are the licence's alone, counts the distinct
  jobs its university's masters lead to and opens their card in « Réussir et poursuivre » (`lmJobsHint`).
- **Apprentice pay.** The official table comes first in its fold, and the fold is named after it. The contract sentences follow.
- **The profile's save bar** holds the button alone, lifted over the phone tab bar. The hint is a line above it.
- Red team `scripts/redteam_lisible.py` (LS1-LS11, 18 mutants). LS1 builds its own oracle from `journey.SPECIALTIES` on every ordered
  pair and on every real report label, and compares `seo.rp_label`. The test file is `tests/test_lisible.py`, which also checks that
  `/api/formation` serves the title with a real BTS's insertion block.

### Round 2 (4 December 2026)

The second round scored 87.6 / 100. Its testers found figures that seemed to contradict each other. Each one was checked on the real
pages; these fixes make the page say why the two figures differ, or remove the gap.

- **How many sécurités are solid.** Mes vœux's sécurité tile adds « dont N solide(s) » from the server's own count
  (`securite_sure`). A list with a solid one says so in a line, « pas une garantie d'admission » (`solideCountTxt`). Before, the tile
  said « 1 » while the alert said « aucune sécurité solide ».
- **Plan B's table** is stacked on a phone, with each figure under its column's name. For a bac techno or pro, the rate column says
  it is an estimate.
- **A sécurité beside a lower official rate.** When a search card shows « sécurité » next to an official rate under 70 %, one line
  says which rate the zone was read on: the pair's report line for a bac général, the bac's estimate otherwise (`carteZaxis`). Other
  cards are unchanged.
- **One point per formation.** The cost card's point keeps the list rows' precision (5 decimals). The same formation read 3 km on its
  page and 4 km in Mes vœux.
- **Open days of another BUT.** A date read on an IUT page whose address names another BUT specialty (« …-b-u-t-gaco ») is no longer
  given to this BUT (`jpo.other_specialty_page`). The IUT's general page still counts.
- **Formation continue fee.** When the fiche also prints a formation continue fee, the year's total says which fee it counts
  (`FC_TOTAL`, no second amount).
- Red team `scripts/redteam_lisible2.py` (RL1-RL8, 17 mutants). RL5 compares the cost card's point with the list's on real and
  synthetic data. RL6 checks, on real data, that no BUT is given a date from another specialty's page. The test file is
  `tests/test_lisible2.py`.

### Round 3 (4 December 2026)

The third round scored 88.4 / 100. Its fixes:

- **An uncertain zone is one badge.** « Vœu de sécurité » beside a separate « incertain » was read as « sécurité ». The badge is
  now « Sécurité incertaine », « Cible incertaine » or « Ambitieux incertain » (`ZONES[z].unc`), with a dashed edge. Its shape and
  colour do not change.
- **The masters' jobs are named.** The line above the jobs card names up to six of the jobs the university's masters lead to, each
  linked to its job page. They are listed in the masters' order, each once, « par exemple ». The masters' fold says « Voir l'autre
  master » when there is one. The 2030 counts speak of « jeunes diplômés », not « débutants ».
- **Long job lists are folded.** Past 10 jobs, the first 8 show and the others are under « Voir les N autres métiers ». No job is
  removed. The insertion figures that follow are no longer several screens down.
- **Plain words.** The tile reads « dont 2 solides et 2 « sécurité large » ». The formation header says « académie de Nantes »,
  never « Nantes · Nantes ». The search card's fold starts with « Voir le détail : » and is underlined. Outside terminale, the
  year's total says the formation continue fee may be the one that applies (`FC_TOTAL_REO`, no amount).
- Red team `redteam_lisible2.py` RL9-RL12 (30 mutants in all).

### Round 4 (4 December 2026)

The fourth round scored 87.8 / 100. Its fixes:

- **« Compléter ma liste » shows the Mes vœux figure.** Its position column is now « Admis sous votre moyenne », or « Admis avec
  votre mention ou moins » without an average. It is the figure Mes vœux shows for the same formation (`cartePosFigure` over
  `vxPos`). `completerLocal` keeps the average's position.
- **The small-cohort badge says what an admit is.** It reads « moins de 10 candidats de votre bac ont accepté une place ». So
  « 64 sur 93 classés assez haut » next to it no longer looks like a contradiction. The help text adds that being ranked high
  enough is not being admitted.
- **One name per formation in Mes vœux.** Two formations of the same establishment get their mention or town after the name
  (`vxNoms`, a code only if they are still equal). This applies in both situations' list rows and in « Avant de confirmer ».
  - A formation absent from the map gives the possible reasons: renamed or recoded, grouped with another, or no longer recruiting
    (`ABSENTE_POURQUOI`).
  - Sometimes an absent formation's older fiche names a vœu multiple of the list. It is then said to count apart, and is never
    merged by hand.
- **The specialties' lift says what it compares with.** « 5,69 fois leur part toutes filières confondues », under « Par rapport à
  toutes les filières ». « fois la moyenne » is gone.
- **The profile form invents nothing.**
  - It has no default specialty or mention: both specialty lists start on « Choisissez ».
  - A draft is never saved with Maths and SES the student did not pick.
  - The deduced mention follows the average's sentence directly (the stray line after a fold is gone).
  - While a text field is being typed in (town, lycée, average), the sticky save bar stays in the page flow. It no longer covers the
    field or its suggestions.
- **The insertion tables are stacked on a phone.** In the masters and BUT tables, every figure sits under its column's name. The
  reliability letters A, B and C are explained in words under the table.
- **The apprentice pay summary names one amount.** It quotes the official 18-20 cell for the first year, as printed (« 43 % du Smic,
  soit 815,86 € »). Nothing is computed. When that cell is not one line naming euros, no amount is shown.
- **The formation continue fee is quoted for an adult.** Outside terminale, the year's total quotes the fiche's formation continue
  line, verbatim and cut at 140 characters (`fcQuote`). It is never added to the total.
- Red team `scripts/redteam_tour4.py` (RQ1-RQ9, 26 mutants). The test file is `tests/test_tour4.py`.

### Audit 7, round 5 fixes (4 December 2026, score 87.6)

- **One zone on L'essentiel.** The « Votre zone » tile drew an uncertain sécurité, or one read on fewer than 10 admits of the
  student's bac, as a plain « de sécurité ». The search card and Mes vœux said « Sécurité incertaine ». The tile now takes the same
  reading (`fillZoneTile`, the rule of `zoneBadgeOf`).
- **One pair figure per vœu in Mes vœux.** The zone's note printed « lue sur vos deux spécialités : 68 % », and the next column
  printed 68 % again.
  - When the column shows the same report line (same counts, same session), the note now names the column instead of repeating
    the figure.
  - Stacked explanations under a figure read left-aligned on a phone.
- **Bac général pairs folded for a bac techno or pro.** « Selon votre bac » folds them under « Les paires de spécialités du bac général
  (autres candidats, pour comparer) ». They are never removed.
- **A named count.** The BTS route comparison says « Établissements qui publient ce taux ».
- **No « anonyme ».** The footer and Mes vœux describe the audience measure as « par un pseudonyme qui change chaque jour, sans
  cookie », as the privacy page does.
- **The fiche's CVEC and formation continue fee.**
  - Some fiches print another CVEC amount (32 print 103 €). The cost card then says so beside the official amount of the year, and
    says whether the total counts it.
  - The amount is read word-first (« CVEC : 91 € »), and only between 50 and 200 €.
  - The fee tile says it shows the formation initiale tariff and that the fiche also prints a formation continue tariff.
- **A town in the keyword orders by distance.** « BUT informatique Nantes » read Nantes as the académie, so IUT Laval came first.
  - A town named in the keyword (a town, never an académie or a département) now orders the list by distance, after the typed words.
  - This applies only when no place is typed. Nothing is filtered.
- **No car time in town.** Under 20 km of road the duration says « selon la circulation », since the 90-110 km/h hypothesis does not
  hold in town.
- **« Pas vos chances » in sight on a phone.** The access tile's fold now opens on « Pas vos chances d'admission : que veulent dire
  ces deux chiffres ? ».
- **The map legend outside terminale** says « pas de zone hors terminale ».
- Red team `scripts/redteam_tour5.py` (RT1-RT10, 21 mutants). The test file is `tests/test_tour5.py`.

### Audit 7, round 6 fixes (5 December 2026, score 88.7)

- **« Explorer » opens the search page.** Both menus, the guide's step and « Mon profil » sent the student to the home, so they had to
  click again. After the first save, « Mon profil » also names the next step (« Étape suivante : chercher une formation »).
  Since 30 December 2026 it offers buttons instead (« Three approved texts », at the end).
- **« Pourquoi cette zone ? »** kept its space: on a wide screen the summary read « Pourquoicette zone ».
- **Open days, matched formations first.** With a formation typed, a line names the formations it matches first. « BTS MCO » was
  folded under « et 5 autres », behind « BTS Comptabilité ». The others keep their order, and none is dropped.
- **Outside terminale, the estimate opens its card.** L'essentiel's « Accès estimé hors terminale » now scrolls to the card that
  computes it, which is below the open days' cards. The tile no longer says « en tête de l'onglet ».
- **No self-link in « Et maintenant ? ».** Mes vœux, outside terminale, linked to « Garder vos formations dans Mes vœux ».
- **The distance names its place.** A search card says « 12 km de Lyon », measured from the typed town, where it used to say « 12 km ».
  The formation page says « de chez vous ».
- **Candidates counted in each filière.** Under « Où je me situe », a line says that a candidate who asks several filières is counted
  in each. Added up, the counts exceed the number of people.
- **A title mostly typed comes first.** « licence informatique » with Nantes listed the Licence MIASHS first: both names carry the
  two words, and MIASHS was nearer.
  - Among formations carrying as many typed words, the one whose title is mostly typed words now comes first (`kwFit`), before the
    distance.
  - This is a sort on words only, never on a figure.
- **Two BTS of one lycée** are named by their speciality in Mes vœux (« Lycée X – BTS MCO, Services, Lille »). A code is printed only
  when everything else is the same.
- **A sécurité below 70 % official.** When a sécurité is read on the pair line while the official rate is under the sécurité
  threshold, its note now adds « pas sur le taux d'accès officiel (34 %) ».
- **« Rechercher » on a laptop.** At 1366×768 the filters filled the screen and no result showed. The page now scrolls to the count
  when the count sits below the screen's lower half.
- **A campus prints its own commune.** When the served point is more than 2 km from the ministry's town and nearer its own commune,
  the card prints its own commune (Carquefou, not Nantes). This affects 417 formations. Red team coherence CO9 re-derives the rule.
- Red team `scripts/redteam_tour6.py` (SX1-SX13, 21 mutants). The test file is `tests/test_tour6.py`.

### Audit 7, round 7 fixes (6 December 2026, score 87.7)

- **The formation continue fee is never « plus bas ».** A tester read « cheaper » where the fiche gave 9,000 € against 175 €.
  - The fee tile now says the continuing-education fee is « indiqué plus loin, souvent plus élevé ».
  - So does the year's total, in both situations.
  - No amount is typed.
- **An uncertain zone in L'essentiel** says « lecture incertaine : la raison est dans « Pourquoi cette zone ? » ». It no longer says
  « peu de données », which a tester saw beside 810 candidates.
- **Small cohorts.** The badge now says « moins de 10 élèves de votre bac y sont finalement entrés ».
  - Its help keeps « ont accepté une place » and that being ranked high is not being admitted.
  - « Ont accepté une place » beside « 64 sur 93 » was still read as a contradiction.
- **« Pourquoi cette zone ? »** When the badge reads « Sécurité incertaine », the conclusion now adds « Mais la lecture est incertaine
  (or moins solide) : voir ci-dessous ». It used to end on « les deux repères de la sécurité sont atteints ».
- **A shared list read with zones** carries the folded zone legend, so « Hors-profil » has a key.
- **The home's guide card** takes the profile bar's own reading of the list.
  - It uses the same query, never a request of its own.
  - It is redrawn when that reading arrives. « À lire dans Mes vœux » no longer sits beside « 1 solide ».
- Red team `scripts/redteam_tour7.py` (TS1-TS7, 14 mutants). The test file is `tests/test_tour7.py`.

### Audit 7, round 8 fixes (12 December 2026, score 87.5)

- **No pair estimate built on too few candidates.** A tester read « Vos deux spécialités : 0 % » on a DE whose official rate was
  40 %: the estimate started from ONE bac général candidate. An estimate (pair or similar formations) that starts from fewer than 20
  bac général candidates is no longer printed, on the search card, in Mes vœux and in L'essentiel alike; the route's figure says
  the counts (« aucune proposition à son candidat de ce bac : rare pour ce bac »).
- **A job's other scenario.** « Très robuste · robuste si la transition écologique s'accélère » read as a contradiction. A lower
  robust word, or a lower exposed one, now starts with « seulement ».
- **« Absente de la carte »** carries its reason as an « i » a phone can tap.
- **Apprenticeship.** A tester typed « apprentissage » and left with four lycée vœux: the CFA's button was folded. When the search
  asks for apprenticeship (the keyword's option or the filter « en apprentissage »), the attached offer's « Ajouter à mes vœux en
  apprentissage » comes out of the fold. The fold keeps every offer.
- **« Ambitieux » beside « 57 % des admis avaient une moyenne plus basse ».** One sentence says the share is among the admits, not
  the candidates, on the search card and in Mes vœux.
- **The search starts from the profile's town** when it has one (it was the académie first: from Roubaix, Valenciennes and Calais
  came before two BTS 1 km away). The académie is used only without a town; « Mon profil » says so.
- **Outside terminale, the jury tab** opens on what the Parcoursup file holds for an adult's path (the projet de formation motivé,
  « Activités et centres d'intérêt »), our words, the fiche prevailing.
- **Plain words.** A bac techno or pro report line is named by its candidates (« candidats « Management (Mercatique) + … » »),
  never « ligne »; the search's method text folds after its first sentence; the Mes vœux tile « Autres » says what it counts in words.
- Red team `scripts/redteam_tour8.py` (TU1-TU9, 16 mutants). The test file is `tests/test_tour8.py`.

### Audit 7, round 9 fixes (13 December 2026, score 87.4; audit closed by the owner)

- **A sub-wish says so on its row.** A tester read « 3 formations, soit 2 vœux » and could not find which two make one vœu. In
  Mes vœux (both situations), each formation that belongs to a vœu multiple of the list prints « Sous-vœu de « name » : avec
  l'autre formation de ce vœu dans votre liste, compte pour un seul vœu » under its name (`vmRowTag`, the same key as the count).
- **No solid safety is written in bold.** « dont 0 solide » in small grey type under a green « 1 » read as a safety; it is now
  strong. The tile « Autres » says « profil rare parmi les admis, pas ouverte ou sans adresse » (shorter: the list still starts
  within 2.5 phone screens, red team PC7).
- **« Votre bac général ».** A search card's big figure that counts every bac général candidate (the fiche's route rate or the
  report's bac général total) is labelled « Votre bac général », never « Vos deux spécialités ».
- Red team `scripts/redteam_tour8.py` TU10-TU11 (22 mutants in TU9).
- The owner closed audit 7 at 87.4 on 13 December 2026 (option B). The lighter version proposed as option A (fewer figures per
  formation, shorter cards) was shown as mock-ups only; nothing of it is in the code.

### Two key figures side by side (owner's choice of 13 December 2026, option A)

After seeing mock-ups, the owner asked for two bubbles of the same size: on the left the figure for the profile, on the right the
share of admits at or below the student's level. Together they say how the profile compares with the formation's admits, never a
chance: the line « Des parts d'admis, pas vos chances d'admission » sits right under both.

- **Search card.** The left bubble is the profile's figure (« Vos deux spécialités », « Votre bac général », « Votre bac ») with its
  counts and source, then the official rate in the same small type (« Taux d'accès officiel 2025 : 40 % »). The right bubble is
  « Admis avec votre mention ou moins » (or « Admis sous votre moyenne »), the zone's own reading (`cartePosLine`), with who it
  counts and, beside an ambitious zone, « parmi les admis, pas parmi les candidats ». A share keeps its « % » with its number
  (`nbspPct`). It reverses sprint A4's fold of the position: the fold keeps the rates per bac, the most represented line, the jury,
  the apprenticeship offers and, on a phone, the robustesse line. A student outside terminale, or with no profile, reads the card as
  before. The line saying on which rate a « sécurité » was read now sits under the two bubbles.
- **The card's other facts** (statut, selectivity, L.AS, State label, demand, fees) are one line of small text instead of a row of
  badges; their tap-readable « i » stays. The zone badges, the bac routes, the « majorité » label and the « vérifiez qu'elle existe
  toujours » warning stay on top.
- **L'essentiel.** With a terminale profile, the access cell is the same two bubbles: « Pour votre profil » with its source and the
  official rate in small type, then « Admis avec votre mention ou moins », filled with the zone from the SAME row (Plan B's target and
  its `lec`, read by the search card's functions: one figure on every page). The explanation says what each figure counts. Without a
  profile or outside terminale, the official rate keeps its own half as before.
- **Mes vœux on a phone.** The three tools (the 5 steps, the motivated projects, the list on one page) fold under one line.
- Red team `scripts/redteam_bulles.py` (BB1-BB5, 17 mutants); the browser half is in `redteam_allege.py` AL8 (bubbles side by
  side, one small type for their notes, the same share on the card and in L'essentiel for the same formation and profile). A search
  card measures 0.78-0.92 phone screen with an average (budget 0.95).


## A lighter phone version (owner's choices of 4 December 2026)

On a phone, five places read shorter. Nothing is removed: each block that leaves the screen is folded under a summary that says
what it holds. Wide screens are unchanged (every change goes through `narrow()` or a `@media (max-width: 720px)` block).

- **Header.** The tagline under « SupCompass » is not drawn on a phone. The page's title and the home already say it.
- **Search card (option B).** The card reads three lines: the official access rate, « Vos deux spécialités » and « Admis avec
  votre mention ou moins » (or « Admis sous votre moyenne »). Then one fold, « Voir le détail », holds the rates per bac, the jury,
  the apprenticeship offers and the robustesse line, each named in its summary.
- **Formation page.** The six tabs sit in two rows of three, with no sideways swipe. Several blocks fold under a summary:
  - the sentence of the access tile, under « Que veulent dire ces deux chiffres ? »;
  - who the admits are: the heading keeps the share of nouveaux bacheliers and the label in sight;
  - every line of the report: the student's own line stays in sight;
  - the campaigns of the call: their lead sentence stays;
  - the plans B after the first two, under « Voir les N autres plans B ».
- **Mes vœux.**
  - The zone tiles are short, and « dont N solide » stays.
  - A vœu's places join its name block.
  - Two or more information lines fold under « N remarques sur votre liste ». The alerts, « aucune sécurité » first, never fold.
  - The notes fold under « À savoir sur ces chiffres et sur votre liste ». The « pas des chances » line stays in sight.
- **Open days.**
  - The filters fold under « Filtrer : distance, sur place ou en ligne, période, formation ».
  - A day is a heading over its establishments.
  - A line names its first formation and folds the others.
  - Its source, « à vérifier » included, stays in sight.
- **The Robustesse 2035 tile is kept as it is** (the owner's choice).
- **Measured** on a Pixel 5 with the same profile and the same six vœux, before → after:

  | Page | Before | After |
  |---|---|---|
  | Formation page | 12.2 screens | 7.6 screens |
  | Open days | 20 screens | 11.7 screens |
  | Mes vœux | 11.2 screens | 10.5 screens |
  | A search card | 0.79 screen | 0.69 screen |
  | Search page | 11.2 screens | 10.2 screens |

- In Mes vœux the position keeps its sentence (« … avaient une moyenne plus basse que la vôtre ») on a phone too.
- Red team `scripts/redteam_allege.py` (AL1-AL8, 33 mutants).
  - AL4 draws the Mes vœux messages in Node.
  - AL8 measures the phone and the wide screen in a browser, in the browser suite before each merge and nightly.
    The formation page has three budgets since 23 December 2026: its plans B (1.8 screens: they unfold only when the formation is no
    sécurité for the profile), the page without them nor its « Campagne suivante » card (8.5 screens, was 9 with them), and
    that card alone (1.8 screens; 2.3 since 21 December 2026, when « Campagne 2026 · fiche Parcoursup » is measured with it): the card appears when the day's live reports give the formation its next campaign's report.
    Mes vœux has two budgets since 8 December 2026: the page without its open-days card (10.5 screens) and that card alone
    (3.5 screens). The card's height follows the day's data (five dates, each with its establishment's whole remark: 1.8 screens
    on 4 December, 2.8 on 8 December).
  - Test: `tests/test_allege.py`. Six red teams that anchored the moved code read the new anchors.


## Pourquoi cette zone ? (owner, 4 December 2026)

Each zone now explains itself, folded under its badge in Mes vœux and on the formation page (« Y entrer », top of the Plan B card;
the « Votre zone » tile of L'essentiel opens it). The explanation is the zone's own rule, never a second reading:

- **Same ingredients, same functions.** The page re-reads the row's `lec` (the published counts the map and Mes vœux already
  carry; the Plan B target now carries it too, server and local twin) with the functions that set the zone (`lecAt`, shared with
  `lire`; `classifyZone`, `zoneOf`, `withinBand`). If that re-reading does not give the zone and the uncertainty the page shows,
  nothing is printed (`zoneWhyData` returns null).
- **What it says.** The rate the zone was read on (the pair's line of the formation's own report, its « Autres » line, the official
  rate, or the estimated access of a bac techno / pro) and the share of admits with the student's mention or lower (with an average:
  the value the zone keeps, an estimation), each beside its thresholds from `ZONE_RULES`; then the rule that decided (« Donc « Vœu
  cible » : aucun repère « ambitieux », mais pas les deux repères de la sécurité »); why it is uncertain (the share's interval, or the
  average's other placement in its band), a small cohort (« jamais comptée comme sécurité solide »), a « large » sécurité; for no
  zone, why (closed, fewer than 20 candidates, mentions or rate not published). It ends with `ZONE_NOT_CHANCE`.
- **Printing.** A value is printed with the decimals that keep it on its side of every threshold (69.6 % is never « 70 % »);
  shares to the tenth, as the tables. The conclusion names the zone as its badge does (an uncertain zone, or a sécurité on a small
  cohort, is « … incertaine »). The Plan B card no longer says « Bonne nouvelle » of a small-cohort sécurité.
- **Red team** `scripts/redteam_zone_pourquoi.py` (ZW1-ZW8): crafted rows with an independent share (the truncated normal written
  again), every reason, rounding at the thresholds, escaping; no explanation when the reading differs; on the warehouse, every row of
  sampled types for the three bacs, with and without an average, against `journey.stage2` (2,492 rows on 2026-12-04, no difference);
  the page's wiring; the words (vouvoiement, no chance, sentences of at most 30 words); a browser check (nightly, ZW7); 21 mutants.

## Une page par diplôme (owner, 5 December 2026)

« Licence Économie et gestion », « BTS Management commercial opérationnel »: each diploma has its own page, indexable by a search
engine (`/diplome/<type>/<mention>`, list `/diplomes`), with every formation of the latest campaign and its published figures side by
side. It answers a search drowned in double licences, and brings visitors from search engines.

- **The search page's own groups.** A page = one type of diploma and one mention group of the search page's mention filter
  (`carte.diplome_of`, `carte.groupes_of`, read from the map layer): a double licence is listed under each of its two disciplines.
  Only SIES formations of the latest campaign (apprenticeship-only offers stay on the map). 468 pages on 2026-12-05 (14,252
  formations, 215 on two pages); a page of one formation is kept but `noindex` and out of the sitemap (384 addresses).
- **Published figures, never a ranking.** Official access rate, places and admits as published (`core.formation_year`), rows by
  académie, town, establishment, never by a figure. The summary counts formations, académies and places, and gives the median of the
  official rates labelled « calcul SupCompass ». Paid private formations carry the site's « privé payant » badge. A formation's own
  title is printed when it says more than the page's name; twins SIES prints with the same words carry their n° Parcoursup.
- **One rendering.** `diplomes.body` writes the page once: the server's indexable page and the app (`#/diplome/…` through
  `/api/diplome/…`, as the legal pages) print the same HTML. « Voir sur la carte et filtrer » opens the search page with this type and
  this group ticked (its shared-search address). « Dans la même discipline » links the licence, L.AS and double licence pages of the
  same discipline. The formation page links its diploma page(s) (« … partout en France »).
- **Red team** `scripts/redteam_diplomes.py` (DP1-DP9): coverage re-derived from the search page's own answer, figures against a
  fresh SQL read and an independent formatter, order and addresses, escaping, the served pages (canonical, ItemList, cache, 404, the
  router), the map link, the twins with app.js, 15 mutants; DP9 (browser, nightly) follows the formation page's link and the map link.

### Fees someone else pays and the comparator across the break (13 December 2026)

Two findings left open by the earlier red teams, fixed on the owner's request:

- **« frais à lire »** (`vie.pas_frais_annuels`): fixed rules on the fee line's own words drop an amount the line says someone else
  pays (« pris en charge par la région / le Conseil régional / les OPCO / l'État », « couverts par »), an allowance the student
  receives, and a one-off « frais de dossier ». A plain sum that passes 1,000 € only with its application fee is no longer flagged.
  On the real warehouse 16 formations lose a wrong badge (social-work and health schools whose training cost a Region pays, three
  with a State allowance, one plain sum with its application fee); none gains one.
- **Fee of the students the Region does not fund** (owner, 13 December 2026: kept): a line giving 1,000 € or more for students
  « non éligibles au financement de la Région » keeps « frais à lire », written « frais à lire : selon le financement », its « i »
  saying whom it concerns (for example an adult returning to studies), that an employer or a vocational-training body may pay it,
  and that students the Region funds do not (`/api/frais` lists them in `non_eligibles`; 3 nursing institutes today).
- **Comparator**: the row is named « Taux d'accès officiel », like every other page. A formation the latest campaign no longer
  publishes is compared on its own latest campaign; when the table puts a rate of the former calculation beside one of the new, the
  older one is marked « ancien calcul, <year> » (the note under the table came with PR #218; sprint A3: nothing crosses a break unsaid).
- Red teams: `redteam_debloques.py` PD4 (new cases, own oracles for the application fee and the non-eligible fee, seven new
  mutants), `redteam_justes.py` CJ6 (two new mutants).
### The search page points to the diploma page (owner, 5 December 2026)

The search page shows a « Diplômes » line instead of a third tab, which would have been confused with « Formations ».

- **When the results are one diploma.** When every formation the search keeps (apprenticeship offers aside) carries the same type and
  mention group, and that page has at least 2 formations, a pale-yellow block under « Formations trouvées » names it: « Licence ·
  Économie et gestion : toutes les formations de France, côte à côte », with a link. Typed words alone also name a page when every word
  of its group was typed and its type and group cover every typed word (the page with the fewest untyped words; a tie names none), and
  then the block says the search shows other diplomas too. Stop words are left out.
- **Why the counts differ.** When the search shows fewer formations than the page, the block says why: hidden paid private
  formations (their count, when that is the whole gap), else « vos critères écartent les autres ».
- **The list of diplomas.** The search page's footer links « Parcourir la liste des diplômes » (`#/diplomes`). `/api/diplomes` also
  carries the pages with at least 2 formations (`diplomes.pages_api`), fetched once per visit.
- **Accents.** SIES writes some capitals without their accent (« Economie », « Etudes »). The pages' names put the accent back when
  the accented form of the word is the more frequent one in the campaign's own labels (`diplomes.accents`): 20 names on 2026-12-05.
  Display only: keys, addresses and map links keep the published label.
- **Red team** DP10 (Node vs an independent oracle on crafted and real row sets, every page's own words, the sentences, escaping, 7
  page-code mutants) and DP11 (the accents re-derived, only accents change, links unchanged); DP9 checks the line in a browser.

**A cold server.** A fiche links to its diploma page(s). The build stores those links beside the map layer's answers (`diplomes_fiche`,
`precomp.CORPS_NAMES`), so the first fiche of a server just started no longer rebuilds the whole layer (about 4 s) for them. Without
them (an older warehouse) they are built as before. Red team DP12. The groups live in `diplomes_liens.py`, apart from the pages' wording, so that a word changed on a page never asks for a
new data build (red team tenir TP5).

## Parcours débloqués (sprint A1, owner, 5 December 2026)

The global audit of 5 December 2026 (six independent red teams on real data) found six places where a student was stopped
or misled. The owner agreed the sprint; Robustesse 2035 stays as it is.

| What the audit found | What the site does now |
|---|---|
| « Où je me situe » for a bac techno or pro: the filières table was 798 px wide on a 393 px phone | the table is stacked like the bac général one (`table.stack`, every figure cell its `data-label`) |
| With no profile the Plan B card read a default profile (bac général Maths + SES, assez bien) and still said « pour votre profil » | nothing is read: no request; the card says a plan B compares for the student's own bac and mention and links « Mon profil » |
| « Compléter ma liste » promised suggestions and gave none to most bac pro lists | the alert says the card « cherche »; when no filière of the list has a solid sécurité the heading says so, with why (in words, no figure) and where to look: « Où je me situe », the search's zone filter, the professeur principal |
| A consular school at 7,800 € a year, public by status, carried no flag | `vie.signal` / `GET /api/frais` (no parameter, shared cache): formations of the latest campaign outside the paid contracts whose fiche prints, on its « Par année » line, a fee of at least `FRAIS_SEUIL` (1,000 €). The badge prints the amount only when the line is a plain sum (`montant_annuel`); otherwise « frais à lire sur la fiche », never a figure (the largest amount of such a line may be a four-year total or an income bracket: measured). 1,521 formations on the 2025 campaign, 732 « à lire » |
| A licence and its « accès santé » twin (L.AS) carry the same ministry name (470 pairs in 2025) | badge « L.AS · option accès santé » on the search card, the formation page and the indexable page (title and heading) |
| `/metier/<id>` (what a search engine reads) said « 0 formation » for two jobs in three while the app counted 993 | the page reads the app's own answer (`parcours.for_metier`): `n_depart`, each route with its formations, places and next diplomas |

The paid rule is unchanged: `planb.paid` (the contract) alone hides, orders and counts; the fee badge only says what the fiche
prints, on every row that already carried the paid badge (`paidBadge` falls back to `fraisBadge`).

Red team `scripts/redteam_debloques.py` (PD1-PD9): the stacked table; Plan B run in Node with no profile (no request); the
bac pro dead end found on real data and read through `voeux.completer`; the fees re-derived with the red team's own reading
of the fiche lines; the L.AS label read from the layer's own rule; every sampled job page against the app's answer; a phone
browser check of the five journeys (nightly and on pull requests); 25 seeded bugs, all caught.

### Elite red team of sprint A1 (5 December 2026)

Three independent reviewers (figures on the real warehouse, journeys in a browser, code and rules) read the sprint. Fixed:

- **No page waits for the fees.** A slow `/api/frais` delayed the search list, the job page and « Je me réoriente » by its
  own time, and a shared list opened cold showed no fee badge. A row drawn before the answer now leaves a hidden mark
  (`data-frais`) that `fraisFill` completes; the first row that needs it asks (`fraisBadge`; asked by the router it cost the phone's search list 0.1-0.5 s of a 9 s budget), the router fills the marks after each page (`a11yAfterRoute`), nothing awaits it; the
  answer is warmed after a release (`chauffe.WARM`).
- **Fees for every student only.** 38 formations at the national fee (IFSI, public engineering schools) carried « frais à
  lire » because their line also cites the fee of students from outside the European Union: `vie.montants_cites` leaves
  that amount out (the words go with the amount before them, or after them when a new clause starts). 50 formations whose
  fee is written without « € » (« 2200,00 », « Entre 2 500 et 11 700 selon les revenus », « 1559 EUR ») or in pounds now
  carry « frais à lire » (`montants_nus`, `frais_a_lire`), never a figure. Third-party text is read on 2,000 characters.
- **Job page.** `/metier/<id>` prints the app's count and routes whatever the job's status; its formation rows are said to be
  examples and carry « privé payant ».
- **Plan B.** A stored profile that cannot be read (no mention, a bac général without two distinct specialties) is no
  profile: the last « Maths + SES, assez bien » fallbacks are gone.
- **Words.** The fee badge says the amount may differ for boursiers; « Compléter ma liste » names the search filter as the
  page does (« Filtrer », « Votre zone ») and says « sécurité solide ».

### Left open by the A1 red team, fixed (12 December 2026)

Five small defects the sprint's red team had listed as « minor, not fixed », fixed before the map opens on 17 December:

- **Badges a phone can read.** « privé payant », « frais : … € par an », « frais à lire sur la fiche » and « L.AS · option
  accès santé » explained themselves by a `title` only, which no phone shows. Each now carries the site's « i » button
  (`tipTxt`) with the same text: tapped, it shows it.
- **320 px.** The phone tab bar is a `<nav>`, and every `nav` wraps: on a 320 px screen « Plus » fell to a second row (134 px
  of bar). It now keeps one row (82 px), the gaps dropped under 360 px; the « Votre situation : … » badge of « Je me
  réoriente », 30 px past the screen, wraps.
- **« Compléter ma liste »** when only some filières of the list have no solid sécurité: the heading counts the filières with
  a suggestion (« … dans 1 des 2 filières de vos vœux ») and one line points to « Où je me situe » for the others
  (`cpPartiel`). All empty keeps the A1 heading.
- **A L.AS in the reorientation list of Mes vœux** is named (« Licence (L.AS) ») as in the terminale list: the route serves
  `fili`.
- **« Où je me situe », bac techno / pro.** Stacked on a phone, the table hides its header row and the estimate's « i » with
  it; the access cell now carries it (`.tip-stack`, shown only where the table stacks).

Red team `scripts/redteam_ouverts.py` (OV1-OV8): the badges run with Node (same text in title, label and tip, escaped); the
stylesheet's phone and narrow blocks; `cpPartiel` on six lists; the route and the row, a real L.AS read back; the stacked
cell; OV6 in a browser (nightly) at 320 px with a reorientation and a bac techno profile: no sideways scroll, one-row tab bar
with every label on screen, a tap on the paid badge's « i » shows its text, the stacked « i » shown; 20 mutants.

## Tenir le pic (sprint A2, owner, 5 December 2026)

The audit of 5 December measured what would give way first during the vœux peak. This sprint bounds it; nothing a student
reads changes, except one patient retry on the search page.

- **The map's zones (`/api/carte/zones`).** The route refuses any unknown or repeated parameter (422), validates the two
  specialties like every other route, and reads the diploma and mention against the layer (`carte.zone_key`; an unknown one
  is the empty answer, computed by nobody). Its answer depends on a coarse profile only: `garde.Memo` keeps the serialised
  bytes per (diploma, mention, pair, band, series, lecture) for one warehouse, 24 MB at most (least recently used out first),
  ONE computation per key (the others wait and share it), two computations at once whatever the keys; a request that waits
  more than 8 seconds for its turn gets `503` + `Retry-After: 5` (never cached), and so does a computation DuckDB's own limit
  stops. An answer read for an AVERAGE is bounded the same way and never kept. `carte.zones` reads the layer in place (no
  copy of 21,000 rows per request); its output is unchanged, byte for byte.
- **The page.** `apiFetch` asks once more after the server's `Retry-After` (5 to 7 seconds) on a 503, the zones and the cards' figures included; any other failure is
  read as `api()` reads it and never asked twice.
- **Second red team (server and load).** 407 answers byte-identical to the code before, no key collision. Fixed: at most
  `queue` (8) requests WAIT at once per guard, one more is refused at once, and a request for another's build waits 8 s, not
  38 (60 waiting requests held the 40 worker threads: every route answered after 7 to 11 s); `/api/carte/chiffres` has its own
  guard (3 at once, 4 s, queue 6; codes checked before a turn); DuckDB's out-of-memory is logged. Left open: the process's
  own memory is NOT bounded by DuckDB's limit (326 MB warm, 0.8 GB high-water under two builds, 1.3 GB with `lecture` and
  16 other threads): the function needs more than 1 GB; a second 503 leaves the search page without zones and without a
  message; an answer read for an average is never kept, so a script can keep the two turns busy; off Vercel the contact
  cap trusts the address header.
- **DuckDB.** The server's connection carries a memory limit (`SUPTRACKER_DUCKDB_MEMORY`, closed shape `<n>MB|GB`, 64 MB to
  64 GB, default 512 MB) and a spill folder in the system's temporary directory. Measured on the real warehouse: every zone
  of the map runs under 160 MB, two at once under 256 MB (DuckDB's own accounting, not the process's memory).
- **A narrower data fingerprint.** `scripts/build_inputs.py` lists the modules the build really imports (55 of 80): a change
  to a page, a route or a text no longer rebuilds and commits a 115 MB pair of warehouses.
- **Alarms for tasks that stopped.** `scripts/fraicheur.py` reads the last run of every scheduled workflow (`VEILLE`): one
  that has not run within its limit (monitor 13 hours, 6 during the peak; daily tasks 2 days; weekly 9; monthly 35) is named
  in the issue « Données pas à jour », with what to click.
- **One bundle-size check.** `scripts/bundle.py` measures what Vercel would deploy (tracked files `.vercelignore` keeps +
  the installed serving libraries) against the 250 MB limit: it warns from 210 MB and fails at 225 MB (198 MB today).
- **Contact form.** The visitor cap is counted per ADDRESS (an IPv6 /64), no longer per address and browser: changing the
  User-Agent no longer resets it. Nothing more is stored (the pseudonym is still not kept with the message).
- **External probe.** `docs/incident.md` gives the owner the steps (a free outside monitor on `/readyz` every 5 minutes):
  GitHub's own scheduler delivered a third of the monitor's runs.

Red team `scripts/redteam_tenir.py` (TP1-TP11, `tests/test_tenir.py`): the route against `carte.zones` as oracle, hostile
addresses, the memo alone under threads, the limits on the real warehouse, the import closure read two other ways, crafted
workflow runs, the bundle on crafted trees, the cap under changed browsers and addresses, and a mutation test.

## Chiffres justes (sprint A3, owner, 5 December 2026)

Four figures were wrong or said two things. Each fix starts from a measure on the real warehouse.

**1. The 2025 access rate is another calculation.** Two independent measures, stored at build (`rupture.py`, `mart.rupture`):

| campaign | official rate = the public report's « classés assez haut » / confirmed (within 1 point) | official rate = Σ last-called ranks / confirmed vœux |
|---|---|---|
| 2022-2024 | 61 % of 412 verified reports (2024), the official rate 3.7 points above on average | 27-30 % of the formations |
| 2025 | 99.9 % of 10,865 verified reports | 100 % |

We found no announcement by the ministry: the site says « notre constat ». `config.RUPTURES` declares the first campaign
of a new calculation (the access rate and the last-called ranks); `config.meme_calcul` / `config.transitions` are the only readers.
Consequences, all enforced by red team CJ2 and CJ6:

- no forecast error is measured across the break; the access-rate ranges come from the transitions inside one calculation; a
  forecast reads only the campaigns calculated like the latest; the rate's hold-out is its own latest in-calculation campaign
  (`calibration.TAUX_HOLDOUT`, printed as measured);
- zone stability (`PERSISTENCE_TARGETS`) is measured on transitions inside one calculation;
- every chart that shows both sides lifts its pen at the break (a dotted upright, `lineChart({ cut })`), no sentence compares
  the two sides (`evoTakeaway`), the observatoire's median rate has no arrow across, and a note (`ruptureNote`, twin
  `rupture.phrase`) prints the measured figures served in `META.ruptures`. Nothing is typed.

The three `part_terminale_*_en_position_admis_pp` shares are declared too (elite red team, below): no forecast range for them
until two campaigns share one calculation.

**2. Pair estimates on the access scale.** `doublettes.estimate` and `semblables.estimate` started from the bac général PROPOSAL
rate and stood in for a report figure that is an ACCESS rate. They now start from the bac général estimated access (official rate x
bac général proposal rate / all proposal rate, capped at 100; `journey.series_access_sql`). Against the published 2025 pair lines:
bias −11.2 → +0.2 points, mean absolute error 13.3 → 7.3.

**3. One figure for a bac techno / pro.** L'essentiel and « Selon votre bac » showed the route's proposal rate while the zone and the
search card used the route's estimated access. `profileRate` now gives the estimated access of the page's campaign everywhere,
labelled by `estimTag`; a report line still replaces it, and so does the report's published total for the route
(`rapport_bac`, the search card's figure) when the table is not masked.

**4. Stability per stratum.** `calibration.solide_strates` measures how often a « sécurité solide » is still a sécurité the next
campaign, per bac route and selectivity (`mart.solide_strate`); bac techno / pro zones are read as the page reads them. Served only
when measured on at least `STRATE_MIN` (100) zones, printed for the student's own route (`solideStrates`).

Red team `scripts/redteam_justes.py` (CJ1-CJ8; CJ8 = 53 seeded bugs), `tests/test_justes.py`.

### Elite red team of A3 (independent, 5 December 2026): findings fixed

- **The break is visible on selective formations only.** In 2024 the official rate was the report's figure for 55 % of the 352
  selective formations compared (4.3 points above on average) and for 97 % of the 60 non-selective ones. `rupture.mesure(strate)`
  measures both strata (`mart.rupture.strate`, `MIN_STRATE` 50), `served()` gives them and the note says « le changement touche
  surtout les formations sélectives ». Curves are still cut for every formation (one rule).
- **Pair chart** (`doubletteCharts`): the student's line lifts its pen, the note is outside the fold, the caption says the group
  line is another measure. **Call card** (`appelCard`): the note about the ranks.
- **Two figures for a bac techno / pro** when the report publishes the route's total: L'essentiel now shows that total
  (`rapport_bac`), the search card's; masked = the estimate.
- **`part_terminale_*`** declared in `config.RUPTURES`; `prevision.history` / `errors` read `meme_calcul` for every indicator and
  an indicator with no measurable hold-out gets no range.
- **Method texts**: « nous n'avons pas trouvé d'annonce du ministère » (never « le ministère ne l'a pas annoncé »); the rate's own
  calibration and test campaigns come from `calibration.taux_phrase()` (method texts, glossary, repère note); « Nos chiffres »
  says the change.
- **Robustness**: `repereNote` and `solideStrates` ignore malformed values; « N fois sur 100 dans les formations … ».

The national pair ratio, which adds no skill over the bac général access alone, was removed on 2026-12-13 (section « No estimate
from the national pair ratio »). Left to the owner (measured, not changed): the zone of a bac techno / pro still reads the estimate where a report publishes the route's total;
the comparator's table shows campaigns of both calculations side by side with the note only on the charts.

## Moins de chiffres, plus clair (sprint A4, owner, 6 December 2026)

The testers of audit 7 read too many figures side by side and did not know which one was theirs. The owner agreed eight
changes; no calculation changes, Robustesse 2035 stays as it is.

| Point | What the site does now |
|---|---|
| One figure per search card | the profile's figure big, with its source in words: bac général = the pair's line of the formation's own jury report (its « Autres » line included), else the similar formations' estimate, else the pair's national gap, else the national group, else the route's figure; bac techno / pro = the student's report line, else the route's figure (report total, else the site's estimation); outside terminale = the estimated access. Every computed figure carries « estimation ». The official rate is printed small under it; the zone badge stays; the admits' position, the other bacs' rates and the most represented line are in the card's « Voir le détail » (never removed). No profile: the official rate big and « Indiquez votre profil » |
| Tabs that open on an answer | each tab of the formation page starts with one short paragraph (`ficheAnswers`, `.tab-answer`): the profile's figure and the official rate with « des résultats passés, pas vos chances d'admission »; the field(s) the jury weighs most on the fiche; the monthly cost range (estimation); the L1 → L2 passage of the university's discipline; the number of Onisep jobs; the campaigns published. Only what the page already holds |
| The search starts from the profile | on a first visit with a stored profile and no shared or old link, the search starts from the profile's académie (else its town, 50 km around), said in one line with « Chercher dans toute la France » (remembered); a kept « Votre zone » filter is said with a button that clears it; the default radius is 50 km (was 25) |
| A shorter « Mon profil » | each field says in one sentence « Ce que ça change : … », the longer explanation folded under « En savoir plus »; the average and the lycée / bourse are folded (opened when filled) |
| « Page introuvable » | an unknown route, a formation, job or page that does not exist (a 404 answer) and the server's unknown addresses (status 404) draw one view: its heading, the reason, a search field, the job search and the home (`viewIntrouvable`, `seo.not_found_body`) |
| Link preview | `static/og.png` (1200 x 630, drawn by `scripts/og_image.js` with the site's own fonts), `og:image` absolute on the canonical page's origin with the file's digest as cache key, its size, type and alt tags, `twitter:card` |
| « D'où viennent ces chiffres ? » | one block in the shell, between the page and the footer, on every page that shows figures (never the home, the information pages, the job pages or an unknown page): the ministry's open data and its campaigns (from `META.years`), official figures as published, ours marked « estimation », the fiche prevails, and a link to « Nos chiffres et ceux de Parcoursup » |
| Privacy | typed search words are kept `analytics.QUERY_RETENTION_DAYS` (62) days, the other counters 400 (op « w », in the SQLite store and the Upstash Lua script); the comparator's basket (`/api/compare`) and the projets' list (`/api/projet/liste`, one request for the whole list) are asked with POST, codes in the body, never shared-cached (`PRIVE_ROUTES` = `API_PRIVE`); the privacy page and the dashboard say it |

Red team `scripts/redteam_clair.py` (MC1-MC13): the card's figure against an independent oracle of its order on 20 crafted
cards; the card's fold; the tab answers run in Node (top jury field, labels, escaping, « pas vos chances »); the search
default's guards; the profile form rendered for three profiles; the 404 view in the app and on the server; the preview image
and its tags (the Host header never names its origin); the trust block's pages and words; the search words' expiry re-read
in a SQLite store and in the Lua script, the private routes by POST; a phone browser journey (nightly and on pull requests);
47 seeded bugs, all caught; MC13 (real data) compares the card's big figure with L'essentiel's « Pour votre profil »
(`profileRate`) on 652 cards (163 formations x 4 profiles: bac général with two pairs, techno, pro): no difference.

An independent elite red team read the sprint before the pull request. Its valid findings, all fixed:

- a bac général card could show the GROUP's national figure where L'essentiel shows « pas de ligne pour vos deux
  spécialités » (the formation's own report has a bac général table without that pair) or falls back to the route: the card
  now reads the same order (`voeux.figures` gives `bg_table`; the group's national figure alone is no longer a card figure);
- a masked report made the card print « — » where L'essentiel shows the route's estimate: `/api/carte/chiffres` carries
  the route's estimated access of the latest campaign (`route`), read in the same order as `profileRate`;
- a failed figures or details request left « chargement… » forever: it now says « indisponible pour le moment : rechargez
  la page plus tard »;
- a 404 or 422 from `/api/formation`, `/api/metier` or a page gives « Page introuvable » (with the server's own sentence
  when the page was served by the server), any other failure « Page indisponible » with one h1; the comparator with a
  stale basket offers « Vider le comparateur »;
- the automatic place says « Académie de X » the way the place box writes it (« Étranger » never a default), is stored
  with the filters and cleared once the student changes the place;
- the tab answers name a formation continue fee, say « passés en L2 », the singular for one campaign, and trim job names;
- the SQLite store no longer reads an expired search word (the hash rows' own expiry).


## A lighter project memory (A5.3, owner, 13 December 2026)

The project memory (`CLAUDE.md`, 224,000 characters) was loaded whole by every Claude Code session. It is now split:

- `CLAUDE.md` (about 31,000 characters, under Claude Code's 40,000-character launch warning) keeps what every session needs: the
  layout, deployment, the workflow, the core statistical rules, plain wording, the test tiers, the status and the calendar.
- `.claude/rules/robustesse.md`, `donnees.md` and `site.md` keep each domain's rules. Their `paths` frontmatter names the files the
  rules talk about; Claude Code loads a rule file only when a session reads or edits one of them.
- Every rule was moved whole, unchanged: no line of the former file is lost.
- Red teams read the whole memory through `scripts/memoire.py` (`memoire.texte()`), never one file, so a rule stays found wherever it
  lives. Red team `scripts/redteam_memoire.py` (MM1-MM6): the launch size, the frontmatter and its patterns, each rule written once,
  no direct read of CLAUDE.md, every named module in its file's paths, and a mutation test.

## A short constitution and a decisions journal (owner, 19 December 2026)

`CLAUDE.md` (39,000 characters) mixed principles, working rules and dated decisions. It is now a short constitution of about
7,000 characters, read by every session:

- ten product principles that protect the students (official figures quoted, never a probability of admission, honest units,
  the student's profile first, plain French, sources, privacy, phone first, speed, neutrality);
- the working rules: one subject per PR, at most two Codex rounds per PR (a valid finding after that becomes the next PR or a
  question to the owner), a rule that matters is a test;
- the data and deployment essentials, and where the rest lives.

The former `CLAUDE.md` is kept word for word in `.claude/decisions.md`, the decisions journal. It is not loaded at launch; new
dated decisions go at its end. `scripts/memoire.py` reads it after the rule files, so every red team still finds every rule.
Red team `scripts/redteam_memoire.py` MM7 (with three mutants): the constitution stays under 15,000 characters, keeps its working
rules and names the journal, and the journal is read.

## Three test tiers (sprint A5, owner, 6 December 2026)

A merged pull request used to cost about 970 runner-minutes, because every push ran the whole suite: 8 shards, the timed
job and 3 browser runners. The CI now has three tiers, chosen by `scripts/tiers.py` in a first `plan` job.

| Tier | When | What runs |
|---|---|---|
| **rapide** | a push to a **draft** pull request | the test files that read what the push changed, plus `test_release.py` and `test_shards.py` |
| **complet** | a pull request **ready for review** (opened ready, `ready_for_review`, every push after), main's nightly run, a manual run | every shard, the timed job, the browser checks, less the heavy files a pull request does not touch (below); only this tier writes the `test` check |
| **nuit** | every night on main | the whole « complet » tier, nothing left out, and the browser checks (`suptracker-browser.yml`) |

**How « rapide » selects.** The diff is the push's own (`before..after`), so a fix round runs only the few files it
concerns. The selection takes:
- the red teams and test files `blast.py` finds reading the touched code, « certain » and « possible »;
- the test files the push edits;
- the test files importing a script the push edits;
- for a stylesheet, the page shell or another asset blast.py does not read: the test files naming it and the test files
  of the red teams naming it (a `style.css` change selects about 30 files, `test_design.py` and `test_unepage.py` among
  them);
- for a package module whose diff touches a line outside every function or class (a constant such as `jury.MIN_BAND`,
  an import, a module-level table: blast.py reads functions only), the test files importing the module and the test files
  of the red teams importing it (Codex, PR #174).

The timed files get their own runner. The browser red teams are those of the nightly `SUITE` whose test file is
selected. Runners: one per ~3,000 planned seconds (at most 8), and at least one per file planned 400 seconds or more
(`HEAVY_SECONDS`: the real-data mutant files vary 2-3x from run to run, four of them on one runner timed out on PR #179), and
at most 3 browser runners.

**Lighter pull requests** (owner, 27 December 2026). 26 heavy files, the split mutation tests and the Robustesse red teams, take 131 of
the suite's 705 minutes (153 of 728 before the open-day check kept its reads, PR #362). A pull request ready for review leaves out those that reach no file the WHOLE pull request changed (the diff from its fork point with
main, `tiers.skipped`). A heavy file reaches its red team, their helper scripts and the package modules, followed from import to import
and from quoted file name to quoted file name. It also reaches the documents they name and the folders they list. Which function
changed never counts: choosing by function name missed the map's and the open days' mutation tests on the very pull requests that
changed them. Nothing is left out for a broad change, any path under `data/`, or no fork point. Each shard prints the files it
leaves to the night.

The rule is wide, so the gain is almost nothing. Replayed on 27 December on the last twelve pull requests merged (#346 to #357, their diffs,
that day's tests), 1 would have saved 10 minutes (PR #354, two files), the 11 others nothing. 8 of those touch the build, the requirements, the test
durations or the data; in 3, every heavy test reaches a changed file. That is under 1 minute of 728 a pull request on average. What this
change really brings is the night: main now runs every file every night (once a week before), after the day's harvest. On 27 December two
checks were red on the new data alone, and a pull request that had nothing to do with them paid for it.

A red night opens the issue « Tests de la nuit en échec » (`suptracker-nuit.yml`, which checks no code out and may only read the runs and
write issues); a green one closes it. A cancelled night speaks too (a manual run on main stops the one under way), unless a later night
is already green. A night GitHub never started ends no run: `scripts/fraicheur.py` says it after 48 hours, in the issue « Données pas à
jour », as for the other daily tasks. Red teams TI10 and TP6.

**Broad changes.** A draft push that touches what every test reads runs « complet »: the build, the synthetic fixture,
the sharding, the requirements, the workflow, the warehouses.

**Merging.** A pull request is merged only on a green `test` check on its head, which only « complet » writes. The
« rapide » verdict is the separate check « tests rapides ». While fixing a red pull request, convert it to draft, push
the fixes (each push runs « rapide »), then mark it ready: the whole suite runs once on the final head.

**Red team.** `scripts/redteam_paliers.py` (TI1-TI7, `tests/test_paliers.py`) checks:
- the workflow wiring (the `test` gate never written by « rapide », plan outputs through `env`);
- the decision;
- the selection on a crafted two-commit repository (a stylesheet's readers and a module constant's importers included; a
  change inside a function never selects every importer);
- the plan's parts and the GitHub outputs;
- 19 seeded bugs, every one caught.

**Rapide first, fail fast (owner, 2026-12-19).** A push to a READY pull request first runs the rapide selection of that push
(`tiers.first_plan`, plan output `first`); the complet jobs (shard, timed, browser) `need` « tests rapides » and are skipped when it
is red, which writes `test` red. No pre-check for `ready_for_review` / opened (the draft pushes ran theirs), a BROAD path, an
ALWAYS-only selection, or a selection over `FIRST_MAX_SECONDS` (12,000 s). The shard and browser matrices are fail-fast: one red
part cancels its matrix. No job gets a write permission (the owner's rule for pull-request workflows). Codex reviews the draft
(« @codex review ») before it is marked ready, so the full suite runs once, on the reviewed head. Shards rebalanced from the four
latest green full runs (slowest shard / mean, replayed on six runs: 1.44 -> 1.15). Red team TI8-TI9.

## My list on one page, and what the juries look at (sprint A6, owner, 6 December 2026)

**What the juries of my list look at.** Mes vœux has a folded card, « Ce que regardent les jurys de ma liste », in both
situations. It counts the formations of the list for each of the five fields of the Parcoursup fiche's grid and each of
the five levels of the search filter (same cut points, `META.jury`). It is a count, never a mean, a note or a chance.
- The formations without a verified grid are counted apart and named.
- A folded detail prints each formation's published weights with the level word.
- `/api/voeux` and `/api/reorientation/voeux` carry the weights per row (`jury.of_codes`, the rule of `jury.weights`
  restricted to the list's codes, verified grids only).

**My list on one page.** `#/une-page` (tab Mes vœux; linked from the list's heading, the reorientation heading and the
share card) is a sheet the student prints for the professeur principal: one A4 page for a list of 10.
- It shows the profile in words, the zone counts (« dont N solides ») and the « aucune sécurité » alert.
- It has one row per vœu: name, paid badge, zone, the official access rate, the profile's figure (Mes vœux's figure,
  shortened; an estimate keeps its label) and the field(s) the jury weighs most (« grille non publiée » otherwise).
- It carries « Avant de confirmer » (the dates, then only what needs checking on paper), the next verified step of the
  calendar, four questions to ask, a notes box and a QR code of the shared list. The profile goes into the QR code only
  if the box is ticked.
- Nothing is sent: the page reads the same answer as Mes vœux. With no profile it asks for one and sends no request.
- Outside terminale it reads the reorientation list: the estimate, no zone.
- The average is printed only when the student ticks the box.
- On paper the font tokens are rescaled inside `.up-page`. No size is written in pixels for the page itself.

**Red team.** `scripts/redteam_unepage.py` (UP1-UP6, `tests/test_unepage.py`):
- UP1: the server's weights against an independent reading of the grids.
- UP2: the card against a Python oracle (hostile name, no grid, absent formation).
- UP3: the sheet's figure and jury column against Mes vœux's.
- UP4: the page rules and the print CSS.
- UP5: 17 seeded bugs, every one caught.
- UP6 (browser, nightly): one printed A4 page for a bac général, a bac techno and a reorientation list of 10, the jury
  counts, no horizontal scroll, the QR code.

## Fewer Vercel builds (owner, 2026-12-07)

On 7 December 2026 the free Vercel account was blocked, and every page answered 402 until the owner unblocked it. Over the
previous 30 days, main had received 168 pushes, and every one rebuilt the whole site (about 200 MB). Every push to a work
branch had also built a preview. The owner asked to consume less, at no cost.

`vercel_ignore.sh` is Vercel's « Ignored Build Step », wired by `vercel.json` (`ignoreCommand`). Vercel runs it before each
build: exit 0 skips the build, exit 1 builds.

- **A push is skipped** when no file the function carries changed since the branch's last successful deployment
  (`VERCEL_GIT_PREVIOUS_SHA`). A file counts as carried when it is under `suptracker/` and `.vercelignore` keeps it.
  - The ignore file is read with git's own matcher, from the repository root, as Vercel reads it.
  - The harvest commits touch only ignored folders: reports, open days, salaries, fiches.
- **A preview is also skipped** when only `data/` changed. The data workflow checks the warehouse and the function's size
  itself; main always gets its data.
- **Any doubt builds:** no previous deployment, its commit missing from the clone, git failing, or
  `SUPTRACKER_FORCE_BUILD=1` set on Vercel. A skipped build that was needed would leave the site behind its code.
- **Replay of the latest 80 pushes on main:** 18 would have been skipped, and none of them changed a deployed file.

Red team `scripts/redteam_vercel_ignore.py`:
- VI1: the script's matcher equals the repository's model of Vercel (`redteam_metiers.vercel_ignored`), on every file under
  `suptracker/`.
- VI2: real git repositories:
  - code, a deletion, a rename out of the bundle and a non-ASCII name build;
  - harvest-only pushes and changes outside `suptracker/` skip;
  - the warehouse builds on production and skips on a preview;
  - doubt builds.
- VI3: wiring (`vercel.json`, both files shipped, bash and git only, `exit 0` only to skip).
- VI4: replay of the branch's own history against an independent re-derivation.
- VI5: 12 seeded bugs, every one caught.
- VI6: docs.

## Les bases de données hors de git (sprint A5.2, owner, 6 December 2026)

The three databases the data workflow builds (`data/suptracker.duckdb`, `data/rapport_textes.duckdb`,
`data/sources_brutes.duckdb`) grew the repository by about 100 MB per build. The owner chose to move them out of git: they become
the assets of a GitHub release, and Vercel is deployed from a GitHub Action. The history is NOT rewritten.

**Step 1 (8 December 2026, deployed by hand): the release, the pointer and the deploy workflow.**

- `scripts/entrepot.py` (standard library only):
  - `publier`: the data workflow creates ONE release per content, tagged `entrepot-<day>-<12 hex of the digests>`. It is never
    the repository's « latest » release. The workflow uploads the three files, checks the size and digest GitHub stored, and only
    then writes the pointer `data/entrepot.json` (tag, each file's SHA-256 and size), committed with the databases. It keeps the
    60 newest `entrepot-*` releases: each pruned release goes with its tag, and other releases (`miroir-*`) are never touched.
    A network cut or a GitHub 5xx starts it again (4 tries, 28 December 2026: one upload timed out and a 75-minute build was
    lost). The same release is completed: a file GitHub holds whole is kept, a half-sent one is replaced; a refusal stops at once.
    A call is given up after 3 silent minutes (a slow upload that moves goes on) and all stops after 30, so a long build and its publication fit in the job (120 minutes).
  - `recuperer`: downloads from `github.com` only. Each file goes to a temporary file, is checked against the pointer's size and
    digest, then is renamed into place. A wrong file is refused at once and the file in place is kept. A cut connection is tried
    again (4 tries). A file that already matches is not downloaded.
  - `verifier`: exits 1 when a local file differs from the pointer.
- `.github/workflows/suptracker-deploiement.yml` (by hand in step 1):
  - fetches and checks the databases, deletes every file `.vercelignore` drops (`python scripts/bundle.py --elaguer`: on a
    runner `vercel build` packs the whole folder, the ignore file applies only to a git upload), installs a pinned `uv` (Vercel's
    Python builder needs it), then `vercel build` on the runner and `vercel deploy --prebuilt` (no Vercel build minute);
  - pins the CLI (`vercel@66.5.0`);
  - deploys production only from `main` (« production » ticked), otherwise a preview that `suptracker-apercu` then checks;
  - never runs on a pull request event;
  - with no `VERCEL_TOKEN` secret, deploys nothing and ends green with a notice.
- `docs/deploiement.md` gives the owner the click-by-click steps: the token, a preview, then production.

**Step 2 (owner, 8 December 2026: « Lance l'étape 2 », after step 1 deployed production by hand).**

- The three databases left the tree (`git rm --cached`, listed in `.gitignore`); the history is NOT rewritten, so every old
  commit still carries its own copy.
- Every job that reads them calls the composite action `.github/actions/entrepot` right after its checkout: the runner's cache
  (keyed by the pointer's hash), then `entrepot.py recuperer` and `verifier` (a cached copy is checked like a download). The CI
  (every shard, timed and browser job of both tiers), the nightly browser checks, the data build, the open-days and reports
  harvests, the weekly library check, the monthly mirror and the freshness check use it. The data workflow no longer commits a
  database: it publishes them, then commits only the pointer (an unchanged fingerprint skips only once a pointer exists).
- Vercel's git deployments are off (`vercel.json` `git.deploymentEnabled: false`). `suptracker-deploiement.yml` deploys by
  itself:
  - a push to `main` → production; a push to a work branch deploys nothing (owner, 27 December 2026: a prebuilt version still
    opens a Vercel build machine for some ten seconds, billed at least one minute, and 521 of the 674 versions sent since
    7 December were automatic previews);
  - after a workflow that commits data succeeded on `main` (`workflow_run`; a push made with the workflow token starts no
    workflow), only for a run of this repository;
  - by hand, always: from a `claude/` branch a preview, then `suptracker-apercu` (dispatched with the address and commit: Vercel's
    `vercel.deployment.success` came from its git deployments only); production only when ticked and from `main`. A pull request
    that changes what the server installs or packs is tried this way before its merge;
  - after a production deployment, `suptracker-enligne` is dispatched with `chauffe` (warm the caches, then the phone check).
  - A push or a data run deploys only when `vercel_ignore.sh` says a deployed file changed since the branch's previous
    deployment: `scripts/deploiement.py precedent` reads it back from Vercel's API (the `commit` and `branche` metadata every
    deployment carries), the same rule as the git deployments had; any doubt (no previous deployment, an API error) deploys.
  - `scripts/deploiement.py cible` decides the branch and the target from the event (`main` or `claude/…` only, production only
    from `main`); the event's text reaches the shell through `env` only.
- `scripts/bundle.py` counts the fetched databases (from the pointer when they are absent) in the function's size.

**Red team `scripts/redteam_entrepot.py` (ET1-ET10, `tests/test_entrepot.py`).** Every check runs against local servers: a release
download server and a fake GitHub API.

- ET1 fetching: byte for byte, nothing twice; a wrong or longer file is refused and the old one kept, with no partial file; cut
  connections are retried; another host (even `localhost`) is never asked.
- ET2: 17 hostile pointers are refused (a `../x` repository was accepted and is now refused); the tag is recomputed
  independently.
- ET3 publishing: idempotent; a stale asset is replaced; an upload GitHub stored wrong fails with no pointer; pruning is checked.
- ET4: the workflows' guarantees (step 2: no workflow adds or checks out a database from git; the deploy's triggers, the
  data workflows it follows never started by a pull request, no fork's run, no expression in a shell line, the previous
  deployment's rule, the preview check and the production warm-up); with `--real`, a local pointer must match the local
  databases.
- ET5: the docs.
- ET6: 57 seeded bugs in the script, the workflows and the prune, all caught.
- ET8: `deploiement.py cible` replayed on 504 event × branch × production cases against an independent statement of the rule;
  `precedent` on 12 crafted deployment lists; the command line against a local Vercel API (query, token, an error = deploy).
- ET9: step 2's state: the databases untracked and ignored, git deployments off, the action (cache keyed by the pointer, fetch
  then check, the three files), every job that reads the databases fetching them after its checkout (one exemption with its
  reason: the live checks read the site over HTTPS).
- ET10: 20 seeded bugs in `deploiement.py` and step 2's state, all caught.

## The fiche's « selon mon profil » block, harvested (owner, 10 December 2026)

**Why.** For a bac techno or bac pro student the site shows an ESTIMATED access rate (the official rate x the route's share of
proposals). Parcoursup itself publishes, on each fiche, the access rate of the lycéens of each type of bac (tab « Visualiser les
chiffres d'accès à la formation », block « selon mon profil »). Measured on 199 fiches of the 2025 campaign (formations with at
least 20 candidates of the bac): the estimate is 2.0 points from the published rate for the median bac général formation, 4.1
for bac techno, 4.8 for bac pro, and about one bac techno / pro formation in five is more than 10 points away. The published
figure is better than any estimate: this first step HARVESTS it. Nothing a student reads changes yet.

**What the block publishes**, per type of bac, for the lycéens of terminale of the previous campaign: candidates, ranked,
candidates who could receive a proposal, the access rate (truncated), candidates who joined; over the last one to three years,
the terminale averages of those who joined as bands (1 student in 10, 8 in 10, 1 in 10; fewer when bands merge) and their
combinations of specialties from the most to the least common; whether the official simulator is offered.

**How.**
- `scripts/profil_parse.py`: closed rules on the block's own sentences (every shape seen on 628 real blocks). An unknown
  sentence, counts that contradict one another, a rate that is not the truncated ratio proposals / candidates: the block is
  REJECTED whole with its reason. Nothing is guessed, nothing recomputed.
- `scripts/fiches_profil.py`: three requests per formation (the address the fiche's own page calls; no parameter but the
  formation and the type of bac), paced, the shared generic User-Agent, the fiches' hosts only. Stored in
  `data/fiches/profil/`: `etat.csv` (status per formation) and `profil.csv` (one row per formation x year x bac). A formation
  is never stored with a bac missing; a refused block keeps the stored rows; a NEW year's rows are added and the older year's
  kept; a closed site writes nothing.
- Workflow `suptracker-rapports`: mode `profil` by hand (push `data/rapports/request.json` with `{"mode": "profil"}`), and the
  daily run gives it the time left before minute 310. The files are committed with the other fiche files, stay out of the
  Vercel bundle. Since 11 December 2026 `profil.csv` is in the data fingerprint (the build reads it, section below).
- **The 2027 map's fiches (campaign 2026), 20 December 2026.** From 17 December the blocks show the 2026 campaign with two
  new wordings, and the reader refused every one (« période du profil inconnue »), so the daily harvest found the site
  « closed » and kept the 2025 rows. Step 4 now opens with a fixed sentence on the weighting of the three last campaigns
  (the block's own year, then the two before, checked), and the years of the averages are read in « Parmi les élèves qui
  ont intégré cette formation les N dernières années » (1 to 3). Each pair of specialties now carries its share of those
  who joined (« soit 78.5 % »): it is dropped from the labels, not used yet. Reader version 2, so every formation is read
  again; measured on 120 live fiches: 73 read for 2026, 34 without any lycéen, 13 without a block, none refused. The 2026
  rows are stored beside the 2025 ones; every page and zone reads the campaign it serves (2025), so nothing a student reads
  changes until the owner validates how the 2026 figures are shown (rule 6).
  The first branch harvest still saw the site « closed »: its ten probes were the head of the list, whose formations have
  no block on the 2027 map. Up to 40 probes are now spread over the whole list (live: the 2nd probe answered).

**Red team** `scripts/redteam_profil.py` (PR1-PR7; `tests/test_profil.py`):
- PR1: the reader equals an independent reading (BeautifulSoup on the page's structure, years of the averages included) of
  25 frozen real blocks (`data/fiches/profil/echantillon`; 7 of the 2026 campaign since 20 December 2026).
- PR2: 26 hostile or doctored pages are rejected with a reason; markup in a label never leaves the text.
- PR3: the harvester on an in-memory site (closed site, no block, one bac down, refused block, new year, budget, queue, hosts).
- PR4: every stored row re-checked; with `--real`, the share of rows whose candidates equal the ministry's published count
  for that bac and campaign is measured and printed (floor 70 %; 82-90 % on the first sample).
- PR5: workflow mode and commit, bundle, fingerprint, source register, no e-mail address or phone number in the frozen pages.
- PR6: 37 seeded bugs (23 in the reader, 14 in the harvester, built in memory), all caught by a finding, never by a crash.
- PR7: this section, the CLAUDE.md rule, the test file and its CI duration.

**Next step (needs the owner's go, it changes figures):** show the published rate of the student's bac in place of the
estimate (bac techno and pro first), the average bands where published, and a link to Parcoursup's own estimate.

## The fiche's figures per bac in the warehouse (owner, 11 December 2026)

**Why.** The owner's rule for « le taux pour votre profil »: as close to the student's profile as the official figures allow
(the pair of specialties in bac général, the series and its specialties in bac techno, the specialty in bac pro), and when
no such figure exists, the PUBLISHED rate of the route (général, techno, pro), before any estimate. This first step puts the
harvested figures in the warehouse and measures what each source can answer. Nothing a student reads changes.

**What.** `suptracker/profil_officiel.py`, called by the build after the reports:
- `core.fiche_profil`: one row per formation x year x bac, the fiche's candidates, ranked, proposals, access rate (as
  printed, truncated, never recomputed) and those who joined. Every row is checked again; a (formation, year) is kept WHOLE
  (its three bacs, each once and coherent) or dropped with its reason.
- `ministere` and `concorde`: the ministry's own main-phase count of that bac for that campaign, and whether both counts are
  within 5 % of the larger one (true / false; NULL when the ministry publishes nothing to compare with, never false). The
  fiche counts the lycéens of the MAIN phase only. On the 2025 harvest: 27,511 of 27,621 rows with at least 20 candidates agree.
- `usable(row)`: the rule a page will apply (rate printed, counts agree, at least 20 candidates).
- `niveaux(con)`: a MEASURE for the owner, never served. Share of the 2025 main-phase candidates each source can answer,
  nearest first (a candidate of a bac in a formation is a vœu, not a person):

| Source | Bac général | Bac techno | Bac pro |
|---|---|---|---|
| Own line of the formation's cross-checked report (at least 20 candidates) | 68.5 % | 68.0 % | 44.7 % |
| The report's « Autres » line (at least 20) | 17.0 % | 13.1 % | 21.4 % |
| The fiche's published rate of the bac | 11.2 % | 14.3 % | 23.5 % |
| The report's total of the bac | 0.0 % | 0.0 % | 0.0 % |
| The site's estimate | 3.0 % | 3.1 % | 6.7 % |
| Nothing (fewer than 20 candidates) | 0.3 % | 1.4 % | 3.7 % |

  Counted by FORMATIONS that still have candidates the report's lines do not answer (Codex, PR #208: a formation whose lines
  answer everyone uses no fallback and is not counted), the fiche answers for 4,050 formations in bac général, 4,782 in bac
  techno and 4,060 in bac pro; the estimate is left with 765, 1,050 and 1,379.
- `data/fiches/profil/profil.csv` is now in the data fingerprint (`scripts/harvest_fingerprint.sh`).

### « Le taux pour votre profil », one order on every page (owner, 11 December 2026, step 2)

The owner's rule: stay as close as possible to the student's own profile, and to the official figures. ONE order, on the
formation page (« Pour votre profil », `profileRate`), the search card (`carteProfil`), Mes vœux (`dblParts`,
`vxVoieFigure`) and the one-page list (`upFig`):

1. the student's OWN line of the formation's cross-checked report (the pair of specialties in bac général, the series and
   its specialties in bac techno, the specialty in bac pro; the report's « Autres » line when the student's has none), put
   forward from 20 confirmed candidates (`ligneForte`);
2. else the rate the formation's Parcoursup fiche PUBLISHES for the bac route (`profil_officiel.route`: rate printed, the
   ministry's candidates, at least 20), as printed, with who it counts: every lycéen of the route, main phase;
3. else a report line under 20 candidates, then the report's total of the route;
4. last the site's estimates (similar formations, the pair estimate, the route's estimated access), labelled as before.

- Served by `voeux.figures` (`fiche`, `rapport_bac`: Mes vœux, the search card's `/api/carte/chiffres`, the one-page list)
  and by `/api/formation` (`fiche_profil`, the page's own campaign only).
- « Taux d'accès de ce bac » (`carte.bac_lines`, the search card's fold and « Selon votre bac ») reads the fiche first too
  (`source` "fiche"), then the report's total, then the estimate. Measured on the 2025 campaign, formations with a rate per
  bac: 8,186 -> 11,333 (bac général), 7,526 -> 9,801 (techno), 4,303 -> 7,476 (pro); the fiche fills 3,147 / 2,274 / 3,170
  tables the reports mask; where it replaces the report's total the median move is 1.3 / 1.8 / 1.7 points, where it replaces
  the estimate 1.1 / 2.5 / 3.3 points (74 / 97 / 88 formations move by more than 10).
- The ZONES are unchanged in this step: they still read the pair line, else the official rate (step 3, after the owner
  validates the count of zones that move).
- Red team `redteam_profil_officiel.py` FO8-FO10; `redteam_tauxprofil.py` Z1's reference follows the same order.

**Red team** `scripts/redteam_profil_officiel.py` (FO1-FO7; `tests/test_profil_officiel.py`):
- FO1: the table equals an independent reading of the file and of the ministry's counts (crafted, and the 40,305 real rows).
- FO2: 14 doctored files, each dropped whole with its reason while the sound formation stays; no file = an empty table.
- FO3: `concorde` case by case, and the rule of a usable rate.
- FO4: `niveaux` equals its own re-derivation (crafted with a by-hand expectation, and the real warehouse); the shares add up.
- FO5: build order, data fingerprint, register; no page or route reads the table while the register says « prevu ».
- FO6: 25 seeded bugs of the module (built in memory), all caught.
- FO7: this section, the CLAUDE.md rule, the test file and its CI duration.
## « Je ne sais pas quoi faire », part 1: from interests to diplomas (owner, 2026-12-11)

A student who has no idea yet ticks one to three of Onisep's 32 « centres d'intérêt ». Part 1 is the data and its reading
(`suptracker/interets.py`, `GET /api/interets`); the page comes in part 2.

**What was measured first (real data, campaign 2025).** Ranking the Parcoursup diplomas by the NUMBER of jobs they lead to
puts « CPGE MPSI, CPGE PCSI, école d'ingénieurs » first for 16 interests of 32 (they lead to 42 % of all jobs with a route).
Ranking by SPECIFICITY (the share of the selection's jobs that start there against the share of all jobs) gives BUT
informatique for « accro au numérique », BTSA gestion et protection de la nature for « protéger la planète ». Some interests
have almost nothing on Parcoursup (« le sport est ma passion »: 4 jobs of 32 with a route) and 253 pairs of interests of 496
share no job with a route: ticks ADD UP, they are never an intersection.

**The answer** (no parameter, shared cache, built once per warehouse): the interests in the job catalogue's order, the jobs
(title, route status, interests, families) and the families: a page of `diplomes.py` (type, mention group), or a whole type
when the job's route is the whole filière (PASS, L.AS, business schools). Only the routes the job page shows open
(`principale`); a double licence or a L.AS mention is never a family (the licence's own page leads there); a family no job
starts from is not served. 149 families, 185 KB.

**The reading** (`interets.lire`, the oracle of the page's twin):

- jobs first, the owner's rule: a job carrying ALL the ticked interests, then two, then one; equal ones by title;
- families: those of the jobs with the most ticked interests first, then by n / base (jobs of that tier starting there over
  all the jobs starting there), compared as a product of integers so the page computes the same order exactly;
- a family is named from 3 jobs of the selection and only when the selection starts there more often than average; a
  selection of fewer than 12 jobs with a route shows every family;
- a family >= 15 % of all jobs start from is listed apart (« des voies qui mènent à beaucoup de métiers »), never first;
- `peu`: under a quarter of the selection's jobs have a Parcoursup route (said by the page, with the jobs' Onisep diplomas).

Counts of jobs only: no admission figure, never a chance or an advice; what a student ticks never leaves the browser.

**STAPS.** Onisep has no sheet « licence mention STAPS », only four parcours sheets, so the 133 STAPS licences had no jobs
card and no job led to them. `onisep.LICENCE_PARCOURS` (one explicit label): that mention takes ALL its parcours sheets, as a
BTS takes all its options (rule `licence_parcours`); never a prefix match for another licence. The data workflow must run
for the link to be stored.

Red team `scripts/redteam_interets.py` (IN1-IN7): the answer re-derived independently (own reading of an entry key, the map
layer's own types and groups), `lire` against an own reading with exact fractions (every single, every pair, 400 sampled
triples, crafted ties), the owner's order as invariants, hostile selections, links, the STAPS rule, 20 mutants. The families come from the routes the job page shows open
(`parcours.open_entries`: named and merged as the page does, then the main ones), never from the flags stored before the merge
(Codex: 144 of 1,124 jobs differed); the red team re-derives the merge on its own.

### Les zones lues sur le taux pour votre profil (owner, 12 December 2026, step 3)

A zone has two axes: an access rate and the share of admits at or below the student's level. Since step 3 the access rate is
the figure the pages already show for the profile, never an estimate where a published figure exists:

| Bac | Rate the zone is read on, in this order |
|---|---|
| Général | the student's pair line of the formation's own cross-checked report (else its « Autres » line), 20 confirmed candidates at least; else the bac général rate PUBLISHED on the Parcoursup fiche; else the bac général total of the report; else the official rate |
| Techno, pro | the route's rate PUBLISHED on the fiche; else the route's total of the report; else the site's estimated access of the route |

- `journey.profil_rates` gives the published route rate (`profil_officiel.route`: rate printed, the ministry's candidates
  within 5 %, 20 candidates at least, never where the ministry publishes no proposal; then `carte.bac_lines`' report total over
  20 confirmed candidates at least, never a masked table). `journey.stage2` writes it in `taux_zone` with its
  `taux_zone_source` (`source` "fiche" or "rapport_bac"); every page twin already reads `taux_zone` (`tauxZone`), so Plan B's
  +15 points, « Compléter ma liste », Mes vœux, the map and « sécurité large » follow without a second rule.
- A route with fewer than 20 candidates in the ministry's counts stays « indéterminé ».
- **Stability is not measured** for these zones: the fiche publishes the rate for one campaign only.
  `calibration.persistence_key` gives them a key with no row, the served repère carries no confirmation rate, and the page
  says « stabilité non mesurée » in the note under the zone, in the legend and in the repère cell.
- Measured on the 2025 campaign before the change (mention assez bien): 1,007 zones of 12,802 change for a bac général
  (7.9 %; 636 « cible » become « sécurité », 36 the other way), 1,122 of 14,250 for a bac technologique (7.9 %), 822 of 14,252
  for a bac professionnel (5.8 %). The owner validated these counts on 12 December 2026.

Red team `scripts/redteam_zone_profil.py` (ZF1-ZF7): the rate and its source re-derived with its own SQL, the zone on that
rate, the page twin for an average, no stability row, the map and Plan B on the same rate, the page's words, 24 mutants.

    python scripts/redteam_zone_profil.py --real

### Moyennes de terminale des élèves entrés dans la formation (owner, 12 December 2026, display only)

**What a student sees.** On the formation page, in « Y entrer », under « Plus de chiffres sur l'admission »: the card
« Moyennes de terminale des élèves entrés dans la formation ». It prints what the formation's Parcoursup fiche prints for the
student's type of bac: « 1 élève sur 10 avait entre 14 et 15 de moyenne générale », « 8 élèves sur 10 avaient entre 15 et
17,99 », « 1 élève sur 10 avait entre 18 et 19 », with the number of years the fiche computed them on, the campaign, a link to
the fiche and « la fiche fait foi ». With an average stored in « Mon profil », one sentence says which band it falls in
(below the lowest, above the highest, on a shared bound); the placement is computed in the browser and nothing is sent. The
other bacs are folded « pour comparer »; without a profile, or outside terminale, the bacs are listed and nobody is placed.

**What it is not.** The pupils counted are the lycéens of that bac who JOINED the formation, not those who were offered a
place: the card says so, and that it does not tell the chances of admission. The profile's average is the one aimed at for
the bac, the fiche counts the terminale general average: the card says the two may differ. No zone, list, search or Plan B
reads these bands (step 1 of three: reading the level on them would change zones and needs the owner's validation first).

**The data.** `profil_officiel.build` keeps the harvested bands in `core.fiche_moyennes` (formation, year, bac, years
covered, bands) for the formations whose fiche rows are kept. `profil_officiel.tranches` accepts the fiche's four shapes only
(1-8-1, 1-9, 9-1, 10 pupils out of ten), ordered, touching or one hundredth apart, inside 0-20, with one to three years; one
unreadable cell drops every band of its formation, never half. `profil_officiel.moyennes` serves them with `/api/formation`
(`fiche_moyennes`) on the page of that campaign only, and only for a bac whose candidates are the ministry's (within 5 %):
another population's averages are not this formation's. On the 2025 harvest: 10,262 bands of 7,703 formations (5,459 bac
général, 2,888 technologique, 1,915 professionnel), none unreadable, 25 left unserved because the candidates differ.

**Limits.** About 5,000 to 6,500 formations with at least 20 candidates of a bac print no band for it: the card says « la
fiche ne publie pas ces moyennes ». The bands are tenths of pupils, not a distribution: nothing is interpolated between them.

Red team `scripts/redteam_moyennes_admis.py` (MA1-MA7): the table re-read from the harvest by an independent reader, 25
hostile cells, the serving re-derived with its own SQL, the card run in Node (484 placements against an oracle, 11 cards:
wording, escaping, no percentage), display only (no other module reads the bands), 27 mutants.

    python scripts/redteam_moyennes_admis.py --real

### Part 2: the page `#/interets`

**What a student sees.** A fifth door on the home (« Je ne sais pas quoi faire », a link: the hero keeps the one main action)
and a link on the jobs page. The page lists Onisep's centres d'intérêt as buttons; the student ticks one to three (a fourth
is refused and said). Then:

- **the jobs**, grouped by the number of ticked interests they carry (owner's rule): « vos 3 centres d'intérêt », « 2 sur 3 »,
  « 1 sur 3 », eight shown per group, the rest folded, each a link to its job page;
- **the diplomas those jobs start from**: the families of the closest jobs first, then the most specific; per family the count
  of the selection's jobs, three examples, the number of formations, a link to the search page already filtered and to the
  diploma's page; eight shown, the rest folded;
- **« Des voies qui mènent à beaucoup de métiers »** apart (prépas scientifiques, écoles d'ingénieurs);
- a sentence when few of the jobs go through Parcoursup, and the Onisep credit (ODbL).

No admission figure, no percentage, no advice (« des pistes à explorer, pas des conseils ni des chances d'admission »). One
parameter-less request (`/api/interets`); the ticks stay in the browser (session storage, re-validated on reading), no audience
event but the page view (closed route `interets`).

**On a phone** (owner, 2026-12-11) the 32 interests took about three screens: they fold under eight themes (`INT_THEMES`,
`interetsThemes`), one line per theme with its count of ticked interests, a theme holding a tick open on return; the choice
fits one screen. The themes are SupCompass's own grouping and the page says so; every label stays Onisep's, verbatim; a label
no theme names goes under « Autres centres d'intérêt », never dropped. A wide screen keeps the one alphabetical list. The
« 3 at most » rule, the reading and the session storage are unchanged.

**How.** `interetsLire` is the twin of `interets.lire`; the answer serves its jobs by (title, id) so the page orders equal
jobs by index, with integers only.

**Red team, part 2** (`redteam_interets.py`):
- IN8: the twin run in Node equals the oracle on crafted answers, every single interest, a third of the pairs and 150 seeded
  triples; hostile stored choices are cleaned as the red team's own rule says.
- IN9: route, Explorer tab, closed analytics route, the home's five doors and one primary action, one request, no event,
  nothing stored outside the session, escaping, credit, caveat, vouvoiement.
- IN10: 16 seeded bugs of the twin, built in memory, all caught.
- IN12: the page's theme function run in Node: every served interest in exactly one theme and in the page's order, an unknown
  label under « Autres »; on real data every one of the 32 labels is themed and every themed label is served; 6 seeded bugs.
  IN11 also checks, on the phone, the themes folded at first, the choice within one screen, each theme's ticked count and the
  themes reopened on return; on a wide screen, no theme.
- IN11 (browser, nightly and on pull requests): light, dark, phone; three ticks kept and a fourth refused; the oracle's jobs
  and diplomas in its order; no percentage; controls >= 44 px; no horizontal scroll; 0 JS errors; no request carries a ticked
  interest; a diploma opens the search and « back » finds the ticks again.

## Rehearsal of the 2027 switch (owner, 13 December 2026)

The Parcoursup map opens on 17 December 2026: the fiches move to the 2027 campaign, they link the jury reports of the 2026
session (which the ministry has not published as open data) and the open-data map gets a 2027 session. The switch was
rehearsed on copies of the real warehouse (2026 reports not yet cross-checked for the 8,266 formations read on the live
fiches; a 2027 map keeping 89.5 % of the 2026 formations, the share measured from 2025 to 2026) and by reading the harvests.

What the rehearsal found and what was done:

- **Two figures for one question.** Mes vœux and the search card read a formation's most recent report
  (`rapports.for_formation` with no session), its page and its zone the report of the campaign the site serves: after the
  switch, 400 of 400 sampled formations showed another « vos deux spécialités » figure in the lists than on their page.
  `voeux.figures` and `carte.chiffres` now ask for the campaign's own report first, like the page; a formation with only a
  newer report still shows it, marked « pas encore recoupé ». Nothing changes on today's data (no formation has both).
  Red team R10 (`redteam_rapports.py`): 24 real formations given a newer report, 6 of them left with it alone; 2 mutants.
- **A new fiche layout would have erased the stored grids in silence.** A fiche the reader still recognises but whose grid it
  refuses loses its stored grid when read again (GR5, on purpose for one fiche); at a campaign switch every fiche is read
  again within days, and « rejetee » raised no alarm. The harvest now has a circuit breaker (`BREAK_MIN` 50 fiches read again,
  `BREAK_SHARE` 30 % of them losing their grid or their State label): it stops, writes nothing but
  `last_run.json` « lecteur_a_revoir », and the daily freshness check opens « Données pas à jour » with the counts. Red teams
  GR12 (`redteam_grilles.py`, 7 mutants) and DS2 (`redteam_donnees.py`, 3 mutants).

What will change on the site and is NOT an error: about 2,170 formations of the 2025 campaign (716 today) will carry
« vérifiez qu'elle existe toujours » (the 2027 map is two campaigns away from the ministry's latest figures); the grids card
names the 2027 campaign as each fiche is read again (a few days for 26,500 fiches); a vœu multiple read over two campaigns
is split until both fiches are re-read. Already safe: the 2027 map guard (under 80 % of the known formations = held), the
fiche's « selon mon profil » block (a new year is added, the site reads the campaign it serves), an error page (the stored
grid is kept), the zones (the campaign's own cross-checked report only).

## No estimate from the national pair ratio (owner, 2026-12-13)

Until this change, a bac général student whose pair of specialties had no published line for a formation (and no estimate from
similar formations) read an estimate: the formation's bac général access x the pair's NATIONAL ratio in its group of
formations (`doublettes.estimate`, page twin `estimateDoublette`). It is removed.

**Why.** Measured against the pair lines the reports really publish for 2025 (3,000 sampled formations, lines of at least 20
confirmed candidates), the ratio does not bring the figure nearer:

| Pair | Lines | Mean error with the ratio | With the bac général access alone |
| --- | --- | --- | --- |
| Maths + Physique-chimie | 907 | 7.3 | 6.5 |
| Maths + SES | 389 | 7.8 | 6.4 |
| Physique-chimie + SVT | 409 | 9.9 | 7.6 |
| HGGSP + SES | 530 | 6.5 | 6.8 |
| HLP + LLCER | 127 | 4.4 | 4.3 |
| Maths + NSI | 130 | 7.6 | 7.5 |
| HGGSP + HLP | 168 | 5.0 | 4.3 |
| SES + SVT | 184 | 9.4 | 8.6 |

Nor where the pair is rare in the formation (under 5 % of its candidates: 9.7 with, 8.6 without, 80 lines). Yet it moved the
figure shown by up to 20 points in median (HGGSP + SES). It was the figure shown for 2 to 3 % of the formations.

**What a student reads instead.** The formation's bac général figure, named « Votre bac général », with its source: the fiche's
published rate or the report's total when there is one, else the route's estimated access (« taux d'accès officiel de cette
formation, ajusté à votre bac général : pas de chiffre pour vos deux spécialités », few candidates said). One rule on the four
pages: `dblParts` (Mes vœux, search card, one-page list) reads `voeux.figures`' `route`; L'essentiel's `profileRate` falls to
its `route()`. « Selon votre bac » keeps the group's national detail (national figures, said national); the pair's evolution
chart draws no point for a year with neither a published line nor a similar-formations estimate. Zones do not read this
figure: none changes.

**Guards.** Red team D10 (`redteam_doublettes.py`) fails if the estimate, its ratio or its wording come back, and re-reads
`route` from `doublettes.series`; CJ3 (`redteam_justes.py`) re-measures on real data that the access alone is no worse than
the ratio was; Z (`redteam_tauxprofil.py`), MC1 / MC13 (`redteam_clair.py`), FO10, TU1, TU11, UP3, K5 follow the new order.

## Audit 8: what the five testers read wrong (owner, 14 December 2026)

An elite red team of five independent testers ran on the real data and the code of `main` on 13 December 2026: a bac général
student, a bac techno and a bac pro student, two adults (one changing career, one changing course), a teacher and a parent, and a
measurement member (cross-page consistency on 40 formations x 3 profiles, axe-core in both themes, keyboard, 320 px and 200 % zoom,
phone speed, about 750 page loads, a wording sweep). Each tester scored the site out of 100 (understanding 25, accuracy and honesty
20, tasks done alone 25, phone 15, trust 15; measurements: consistency 30, accessibility 25, speed 20, robustness 15, wording 10).
Global score = 0.8 x the testers' mean + 0.2 x the measurements: **78.9** (80, 79.5, 78.5, 72; measurements 84.5). This grid is not
audit 7's (no formula of audit 7 was kept), so the two scores are not comparable; the re-audit uses the same grid.

What changes (red team `scripts/redteam_audit8.py`, AU1-AU10):

- **Plan B on the zone's rate (lot 1).** Plan B printed the row's `taux_acces_ens`, which for a bac techno / pro row is the older
  route estimate (96 % beside a zone read on 64 %): every row and the target now print `tauxZone` with `zoneAxisNote`, the zone's
  own badge (`zoneBadgeOf`: an uncertain sécurité is named so) and the admits' position of Mes vœux and Compléter
  (`cartePosFigure(vxPos(...))`; `planBLocal` keeps the average's position).
- **One zone, everywhere (lot 1).** The search card names a formation's own reading (« Hors-profil », « Indéterminé ») instead of
  « Autre ou non situé »; the shared list (`#/liste`) gets the one-page list's zone summary (`upZonesHtml`: counts, « N solides, M
  incertaines », the « aucune sécurité » alert), what each zone was read on and the profile's figure; the kit, the parents' page and
  the next steps ask for a « sécurité solide »; the definition of a sécurité solide names « le taux retenu »; L'essentiel's zone tile
  prints the rate the zone was read on.
- **The profile's figure says what it counts (lot 1).** « 864 candidats sur 1 514 classés assez haut »; the line under the card's
  two figures says « Une part de candidats et une part d'admis, pas vos chances d'admission ».
- **Adults and wording (lot 2).** The IFSI route outside Parcoursup is headed « Vous travaillez déjà ? » (the official sentence
  names professionals in general); a student who changes course has an entry of her own on the help page (service-public F31063,
  read by the `suptracker-aides` workflow); « Je me réoriente » hides paid formations by default and says how many; an
  apprenticeship search says the estimate outside terminale is the school route's; « Mon profil » says what is sent outside
  terminale; Mes vœux sends an adult to « Mon profil »; an unknown info page or a later unknown job says « introuvable » in its own
  words; plurals on the job page; no repository path in the glossary; the quality page calls a denominator check's gap expected;
  readable type names on the interests, quality and specialties pages; a line without JavaScript; the formation tabs scroll on a
  very low screen (200 % zoom).
- **Money has a door (owner, 2026-12-14).** The help page opens with « Financer ses études »: the formation's « Combien ça coûte »
  tab for one formation, then four official pages the aids workflow already reads (`aides.PAGES`: bourse, logement, régions,
  apprentissage), each by the page's own stored title; adults are pointed to the CPF and PTP entries further down. No menu entry
  (the « Plus » menu stays grouped, owner 2026-12-02). Red team AU11.
- **The owner's four decisions (lot 3, 2026-12-14).** (1) For a bac without a mention, the « aucune sécurité » alert says why a
  sécurité solide is rare (from `ZONE_RULES.securite_cdf`); the threshold and the alert are unchanged. (2) Outside terminale, the
  apprentice pay's summary quotes the table's oldest age column (« 26 ans et plus »), never the 18-20 one. (3) « Compléter ma
  liste » reads « Economie » with « Economie et gestion » and a double licence (« Droit, Economie ») under each of its disciplines
  (`voeux.filiere_keys`, `voeux.related_filieres`), each formation still read in its own type: a Lyon « Economie et gestion » list
  now gets the Saint-Étienne licence Économie. (4) Mes vœux puts the profile's figure first, named as on the search card
  (« Vos deux spécialités », « Pour votre bac »).
- **Second pass, lot A (78.9 on the same grid).** With an average, the admits' position is read among the admits of the
  student's OWN bac wherever the page has that reading (`lire` keeps `position_serie`: the search card, L'essentiel, Mes vœux, Plan B
  and the one-page list); under 30 admits it says « peu d'admis : chiffre fragile »; the shared list speaks of the student in the
  third person; whole-bac figures are named so; the kit says « Ordinateur partagé »; an adult's calendar reads its own lines; the
  report's « Autres » row is named for the student's bac; a focus ring on the home doors, scroll padding under the fixed bars.
  Red team AU12-AU14.
- **Second pass, lot B (owner's five decisions).** (1) A bac techno / pro zone reads the student's own series / specialty row of the
  formation's cross-checked report when it has at least 20 confirmed candidates (`journey.voie_rates`), never the « Autres »
  bucket; otherwise the route's published rate as before. Every route that reads zones takes the route key (`voie`, checked by
  `voies.valid`): `/api/journey/stage2`, `/api/carte/zones` (memo keyed on it), `/api/carte/chiffres`, `/api/planb`,
  `/api/voeux`, `/api/voeux/completer`; the page names the row (« la ligne de votre série dans le rapport public 2025 ») and the
  zone has no measured stability. Measured before shipping on the 2025 campaign: 1.0 to 2.7 % of zones change for the five main
  techno series, 0.4 to 1.0 % for the three main bac pro specialties (mention assez bien). (2) « peu d'admis » (lot A). (3)
  « Compléter ma liste »: `LOIN_KM` 150 (was 200), and a far suggestion waits behind « Voir quand même » (`cpSplit`). (4) Adults:
  the IFSI card adds the Parcoursup page's own sentence on who resumes studies there (`aides.r_ifsi_fpc` « reprise », after the
  next aids run); outside terminale the formation page names the VAE and the CPF in the help page's own words; « Je me réoriente »
  shows each formation's apprenticeship offer and its button (`reorientation.listing` « app »). (5) The apprentice pay summary
  quotes the 18-20 AND the « 26 ans et plus » columns to an adult. Red team `redteam_audit8b.py` (AB1-AB9).
- **Third pass, lots C and D (78.2 on the same grid; owner « Lancer lots C et D »).** (D1) The profile figure on every page is
  the rate the zone reads (`zoneRatePick`, the page twin of `journey.stage2`'s chain): the student's own line from 20 confirmed
  candidates and cross-checked, else the bac's published rate on the Parcoursup fiche, else the report's total for the bac from
  20, else the formation's official rate (bac général, named « Taux d'accès officiel ») or the route's estimate (techno / pro,
  labelled). The « Autres » line and weaker lines stay in the formation page's report detail. (D2) A bac général share under
  `MIN_GENERAL_SHARE` with candidates classés reads « rare » (no zone), never « non ouvert ». (D3) « Prévision » is hidden once
  its campaign is over (`prevision.passee`). (D4) Outside terminale the published share of proposals leads (« Propositions reçues
  hors terminale », `reoShare`), the estimated access second. Lot C: a loading badge while zones arrive, series written in
  full, « tous bacs » named, « Compléter ma liste » folded, plain source names on the sources page, wrapping of long project
  names. Robustesse 2035 stays in L'essentiel (owner: « je souhaite maintenir la robustesse »). Red team
  `redteam_audit8c.py` (AC1-AC7).
- **Fourth pass, lots E and F (81.1 on the same grid; owner « Oui lance e et f », 2026-12-15).** (F1) Plan B reads the related
  filières as « Compléter ma liste » does (`voeux.related_filieres`: Économie = Économie et gestion, a double licence under each
  part), each suggestion in its own type. (F2) An official 100 % access rate makes every bac's estimated rate 100
  (`journey.series_access_sql`). (F3) Outside terminale an estimate above 1.5 times the published share (`REO_FAR`) is folded
  under « Une estimation bien plus haute : laquelle lire ? ». (F4) The Robustesse tiles say « un repère sur l'emploi, pas un
  risque de perdre son emploi » (`ROB_PAS_RISQUE`); Robustesse stays in L'essentiel. Lot E: the call card says what its rank is
  (not proposals, not the access rate), a stored profile that could not have been entered is no profile (`profileOk`: no
  made-up pair), a shared link's values are capped, a formation page drops a stale answer, the official rate is named on Mes
  vœux and the one-page list, a zero published rate says « aucune proposition », the legend says which badges are solid
  sécurités, a bac techno's report row names its series (`rpRowLabel`), the apprenticeship age limit quoted from the official
  page (`aides.r_apprenti` `age`), the IFSI continuing-education route linked, adult wording on the home door and the one-page
  list, « (L.AS) » on the search card, « Où je me situe » says « chiffre fragile » under 30 admits and folds its method note,
  the licence success sentence, and printing (the shared list and the kit flow across pages, « Imprimer la fiche élève
  seule »). Red team `redteam_audit8d.py` (AD1-AD8).
  Follow-up (owner, 2026-12-15: « je te laisse évaluer le meilleur ordre » for « Je ne sais pas quoi faire »; « l'académie par
  défaut sur « Où je me situe » »): within a tier, a diplome family ranks by the share of ITS jobs that match the choices,
  smoothed (`interets.LISSAGE` = 10 jobs: a diploma leading to 3 jobs does not pass ahead for 1 or 2), the card says « sur les N
  auxquels ce diplôme mène » and the page says why; « Où je me situe » lists the student's académie first, then the closest to
  the student's average, and says what to do before a filière is chosen. The owner added nothing for a réorienté's grades or the
  IFSI 3-year condition (no official text). Red teams `redteam_interets.py` (IN3, mutants) and `redteam_audit8d.py` AD9.
- **Fifth pass, lot G (80.2 on the same grid; owner « Lancer le lot G », 2026-12-15).** Mes vœux never reads the list for a
  made-up profile: without a stored one it asks for it (the one-page list did already). The search reads a name that starts like
  a town (« Saint- », « Nouvelle », `search.NAME_STARTS`) as part of a name when the place gives nothing, and says so
  (`PLACE_AS_WORDS`); a town typed in the search words (« licence économie Grenoble ») becomes the place and moves the circle,
  the radius kept (`kwTownMove`). Plan B is a private route (`/api/planb`, POST with the code in the body; the old path route
  stays for links). Decision 1 (« jamais non ouvert quand un chiffre existe »): a bac général formation with few bac général admits
  reads « rare » (no zone) when its bac général candidates got proposals in the latest campaign or the profile has a published
  figure; « non ouvert » only otherwise (CPGE ECT, routes reserved to a bac techno). For Maths + SES: 883 formations move from
  « non ouvert » to « rare », 354 stay « non ouvert ».
  The admits' mention share says « campagnes réunies » (it pools the formation's campaigns); counts are singular for 0 and 1;
  the comparator names its rank and mention rows in words; the per-bac bar is drawn under the bold access figure; Plan B prints
  the zone's rate rounded like the other lists; the demand caution says « un taux d'accès bas », never « chances ». Adults: a
  capped 100 % estimate is folded like a far one, and the one-page list puts the published share first. The kit's « Points de
  vigilance » are one list (`KIT_VIGILANCE`) printed by the app and by `/kit`. Decision 2: nothing about the IFSI three-year
  condition until an official page we read says it. Not done: the grant's age condition (not in the pages `aides.py` reads),
  the speed and the specialty filter of « Où je me situe » for the BTS. Red team `redteam_audit8e.py` (AE1-AE9).

  Sixth pass (83.7, owner « Ok » to lot H and its two decisions, 2026-12-15). Decision 1: the « aucune sécurité » alert (Mes vœux,
  the one-page and shared lists) and « Compléter ma liste » quote the Parcoursup fiches' own sentence on reserved places for a bac
  pro in BTS (« En BTS, un nombre de places est priorisé pour les bacheliers professionnels. ») and a bac techno in BUT (« … avec un
  objectif de 50 % par établissement »), with the link to the fiche of one such vœu of the list, where the percentage is written
  (`PLACES_PRIO`, read on live fiches 2608 and 7438). Decision 2: a bac techno / pro « sécurité » counts as solid only when the
  previous campaign's access of the route also reached 70 % (`journey._prev_route_ok`, `lec.une`, the page's `lire` twin);
  otherwise « Sécurité incertaine », and « Pourquoi cette zone ? » says why. Measured on the warehouse (generic series, every
  type): STI2D-like bac techno 599 → 486 sure sécurités with mention AB (912 → 727 with B, 380 → 312 without mention); bac pro
  287 → 253 with AB (553 → 470 with B, 14 → 14 without mention).
  Lot H: the official rate as the profile's figure is named « Taux d'accès officiel » on L'essentiel and printed once; hors-profil
  has an uncertain name; the small-cohort note sits under reading zones only; the one-page and shared lists say why a solid
  sécurité is rare without a mention; « Avant de confirmer » says « à vérifier » once the next campaign's map is open (official
  calendar, `liste.carte_suivante`); with no place typed the search puts the profile's académie before the share of typed words; a
  stored place or stored words fit the map on a fresh page (an overseas search no longer opens empty); « Compléter ma liste » reads
  a double licence under both disciplines its name gives (`voeux.double_parts`); the click to Parcoursup sends no formation code
  and the privacy page names the click, the vote and the error count; adults get one factual line from published shares in Mes
  vœux, the adult reading help on the search page and a pointer to the help page for « VAE », « CPF », « reconversion »; the step
  counter says « sans objet » apart; the one-page caption says « candidats » outside terminale and prints the next step once;
  focus returns to « Ajouter à mes vœux »; the job page's interest badges wrap at 320 px. Red team `redteam_audit8f.py` (AF1-AF9).
  Seventh pass (83.2, owner « Lance le lot I », 2026-12-16; red team `redteam_audit8g.py` AG1-AG8). Owner's decision: a bac
  techno / pro « sécurité » counts as solid only when it is read on the student's OWN series or specialty row of the jury report
  (`voie_rates`, at least 20 confirmed candidates; `lec.route` otherwise, the page's `lire` twin); read on the whole route's rate
  it is « Sécurité incertaine », and « Pourquoi cette zone ? » says why; a profile without its series is told to give it
  (`vxVoieNote`). Measured on the warehouse (every type, sure sécurités before → after): STI2D 313 → 33 without mention, 491 → 83
  with AB, 749 → 157 with B; STMG (mercatique) 305 → 125, 474 → 172, 713 → 211; bac pro (gestion des organisations) 14 → 4,
  257 → 32, 476 → 45; a bac techno / pro profile without its series has none. Owner's decision: the job page's salary tile adds
  the PUBLISHED under-30 means of the same professions (private sector) beside the all-ages range.
  Lot I: the search card names an uncertain hors-profil « Hors-profil incertain »; the zone filter « Vœu de sécurité » keeps the
  solid sécurités only and says so; the header strip says how many sécurités are solid; the one-page and shared lists print the
  second figure each zone reads (« Admis à cette mention ou moins », `zoneShareLine`) and what a zone crosses; the shared list
  speaks of the student in the third person (spécialité, professeur principal) and prints its legend open; « Imprimer » in Mes
  vœux opens the one-page sheet; the cost tab quotes the grant's age condition from Service-public (`aides.r_bourse` `age`); the
  Céreq-based employment estimate says it is corrected downward; the adults' method says to read the published share first and
  glosses « deux phases »; a range in « Admis avec votre mention ou moins » is explained; « Où je me situe » folds its plot and
  each row's secondary figures under « Plus de chiffres » on a phone; the privacy page names the « Où je me situe » step; the
  shared list without a profile carries the parcours.

## The rates a fiche prints, read for 2027 (owner, 15 December 2026)

Every Parcoursup fiche prints, under « Action mise en œuvre pour favoriser l'égalité d'accès dans l'enseignement supérieur »,
the rates the law applies to this formation for the campaign: « 14% de boursiers au minimum en 2026 », « 50% de candidats
non résidents dans l'académie au maximum en 2026 », and on BUT and BTS fiches « 50% de bacheliers technologiques en 2026 » /
« 60% de bacheliers professionnels en 2026 » (places prioritised; the line names no « minimum »).

- **Reader version 6** (`scripts/fiche_parse.py`, `quotas`): the callout's explanatory dialogs are removed first; each bold
  line gives a rate between 0 and 100 and its words verbatim; who, direction and campaign are read only when the words say
  them. A new 2027 wording is kept as printed, never dropped. The version bump makes the daily harvest read every fiche again.
- **Stored** in `data/fiches/quotas.csv` (masked like every fiche text), replaced when the fiche is read again.
- **Reader version 7** (2026-12-17, the 2027 fiches). The daily harvest of 17 December stopped itself (circuit breaker,
  « lecteur_a_revoir »): of 5,086 fiches read again that had a State label, 1,526 lost it. 36 such fiches were saved
  (`grilles_echantillon`): the label is still printed, but its image now carries a content hash (« DL_01.01bd70….svg »),
  which the reader's pattern missed. Three changes: the hash is accepted; the rates are read in the new layout too (the words
  first, then « : » and the rate: « Taux minimum de lycéens boursiers fixé pour cette formation en 2026 : 36% », « Taux minimum
  de bacheliers technologiques pour cette formation de BUT en 2026 », « Taux maximum de candidats ayant leur résidence hors du
  secteur géographique de référence de la formation en 2026 »; who, direction and year read from those words); and a licence
  fiche printing neither campaign line is dated from the previous session's public report it links (« … de la session 2026 »
  = the 2027 campaign; 21 of 21 fiches printing both agree). The rates are still the 2026 ones on 17 December. The version
  bump makes the next harvest read every fiche again. Red team grilles GR13 (2027 truths) and GR14 (52 of 52 saved labels
  read back the same; the campaign read independently; hostile image names), 6 more mutants; vie V-checks read the label
  from the image's file name.
- **Not shown yet:** the card waits for the 2027 fiches (map open 17 December) so that every wording is seen before it is
  written for students.
- Red team: GR13 in `scripts/redteam_grilles.py` (an independent BeautifulSoup reading agrees on every saved fiche, ground
  truth on four fiches, hostile lines, the harvest writes and replaces the rows, 11 mutants caught).

## The Céreq card folded when the formation has its own figures (owner, 15 December 2026)

The Céreq card (« Le métier correspond-il à la formation ? ») reads national figures by highest diploma, not this formation's.
When the formation publishes its OWN insertion figures (an Inserjeunes rate for this BTS here, the InserSup masters of its
university, its BUT), the card is folded under its title with « (chiffres nationaux, pour comparer) »; one tap opens it,
nothing is removed. Otherwise it stays open. The travel-cost and immersion cards stay as they are. Red team: C7 in
`scripts/redteam_cereq.py` (seven cases, the same content folded or not, escaping, six mutants caught).

## Robustesse 2035: a method page for families, a technical page apart (owner, 2026-12-15)

The owner asked for a method page « accessible au plus grand nombre », without jargon or version history.
`/robustesse` (`#/info/robustesse`) is now written for parents and lycéens. In order: a short « En bref », four points
« À retenir » (what « Plus exposée » means, the level can move by one step so never choose between two formations one level
apart, « Très robuste » is no promise, the level does not judge the school), what to do with an exposed vœu, one invented example,
how the level is built (the jobs, then their variety over ten broad groups; five levels; three futures), and how reliable it is.
Every figure is read from the modules or the stored results: the weights, the level shares, the displayed method's failed
stability test, the hiring check, the three tests on the past and the new method's stability and gate. Sources, the
« Détail du calcul », the checks and the exact weights are folded.
`/robustesse-technique` (`#/info/robustesse-technique`) keeps the former full page: every source, formula, test and model version.
Four independent readers (a parent, a lycéen, a teacher, a statistician) scored each version on a frozen rubric, and the page was
revised after each round. Red team: RF10 in `scripts/redteam_robustesse_formations.py` (both pages, whole-word jargon list, figures
read from the modules, the one-level rule, no promise either way, both slugs served; mutants in RF8).

## « Version observée »: what past leavers did, on the formation page (owner, 2026-12-15)

The owner chose to show the OBSERVED side of the robustesse work on every formation page, without any class: the v16 classement
failed its stability test (T3) and stays in shadow.

- **L'essentiel** gains a tile « Emploi stable » (« En emploi » for a BTS: InserJeunes publishes no stability) beside
  « Robustesse 2035 ». **« Emploi et métiers »** gains the card « Après la formation »: aller au bout, trouver un emploi, the jobs
  aimed at in 2035 (a link to the robustesse card, unchanged).
- **The figure** is the confidence ladder's (v14): level A = the formation's PUBLISHED figure (a licence: its leavers' figure,
  with the figure « si vous obtenez un master de cette université » beside it); levels C, D and E = an ESTIMATED range, always a
  range, with its confidence and the site's « estimation » tag. Every formation of the campaign has one.
- **Aller au bout:** a licence's own share in 3 or 4 years (its university and discipline, the « Réussir et poursuivre » figure);
  BUT, BTS and IFSI national cohort shares; social work and DCG national EXAM pass rates, said as such; nothing for schools and
  prépas (« aucun chiffre public »).
- **Stability test S1 (pre-registration v48, frozen before any delta was computed):** each published figure against the previous
  published promotion (the v11 rules applied again without the promotion used, later or pooled ones; same horizon; a BTS's
  non-overlapping cumul). Rule per group: >= 80 % within 10 points, <= 5 % beyond 20, >= 50 tested. Run ONCE by
  `scripts/observee_stabilite.py` into `docs/robustesse/observee-stabilite.json` (digest `observee.EMPREINTE_RESULTAT`):
  licence 100 % / 0 %, licence with master 87.8 % / 1.8 %, schools 92.3 % / 0.7 %: shown alone; BTS 59.7 % / 11.1 %: FAILED, a
  BTS shows its two latest cumuls (« 78 à 85 % selon la promotion »); BUT: one promotion only, « chiffre provisoire ». A first
  run read a BTS's previous cumul at 24 months instead of the displayed 12 (against v48's « même horizon »): kept apart as
  `observee-stabilite-code-fautif.json` (`EMPREINTE_FAUTIF`), only the BTS group differs.
- **Phone budget (MB5, tabs within 2.2 screens):** « Emploi stable » takes the « Métiers visés » tile's place in L'essentiel (the jobs
  stay first in « Emploi et métiers » and in « Après la formation »); the zone sits beside the robustesse and the places beside the
  employment; the tile's note drops « publié » (the card keeps it). The faulty S1 file and README.md are out of the Vercel bundle
  (TP7: 225 MB).
- **Whose figure (Codex, PR #236):** a licence's published figure is its university's (all disciplines) and a school's covers its
  whole level: the tile and the card say so (`portee`); a licence's month is its leavers' own (`h_licence`).
- **A licence's estimate on its leavers (pre-registration v49, owner: « Je t'autorise a recalculer »):** v13's level-C model learnt
  the socle's pooled figure (leavers + master graduates). v49 refits the SAME model, effects, folds and test on `e1_licence` at
  `h_licence`, run ONCE by `scripts/licence_sortants_calcul.py` into `docs/robustesse/licence-sortants-v49.json` (digest
  `observee.EMPREINTE_LICENCE`): 3,277 licences, 80 % coverage 97.0 %, 50 % coverage 78.2 %, error 5.54 vs 5.61 naive: accepted;
  the 288 licences at level C read it (median range 30 points instead of 36, median 31 % instead of 39 %). A refused test would
  have fallen back to v13's level D. The v14 ladder itself is unchanged.
- **Withheld where nothing checks it (audit 12, 26 December 2026; `observee.sans_estimation`).** Level D read the Céreq's national survey,
  lowered by a gap measured on formations of other fields: one range for a whole diploma, « 44 à 68 % » on 768 health and social
  schools (344 IFSI, 243 EFTS, 181 other State diplomas), « 23 à 64 % » on 287 PASS. None of these publishes a figure to check it. They
  and the 304 CPGE at level D show no tile and no range; the card says why. A CPGE read on its students' next schools (level E) keeps
  its range. The ladder, its digests (v48, v49) and the Robustesse scores are untouched. Check OB8.
- **Whom the BTS share counts (28 December 2026).** « 58,6 % » is the total of the SIES note flash n° 8 of May 2026, opened and read. Its
  field: students first entered in September 2022, the whole course under school status, State or private « sous contrat » schools,
  without agricultural or maritime BTS. The card now says so and links the note (`observee.BOUT_SOURCES`). The shares of the IFSI,
  social work and DCG keep no link until their own document is opened. Check OB10.
- Module `suptracker/observee.py` (`for_formation`, payload key `observee`); red team `scripts/redteam_observee.py` (OB1-OB10, 25
  mutants; OB6 in the browser suite); `tests/test_observee.py`.

## Robustesse 2035: judged with today's public data, the gate kept open (owner, 2026-12-15, pre-registration v50)

The owner asked that the robustesse be computed and judged with the open public data available today, never waiting for a
future file, and that the gate towards version 2 stay open with a confidence index.

- **Profiles on every published promotion.** The class boundaries (centiles 10, 30, 70, 90) read every promotion published from
  2019 (InserSup up to 2023 at 24-30 months, 2024 at 12-18 months; Inserjeunes 2019-2023). The salary threshold is unchanged.
- **The T3 of the day.** Classes A and B recomputed once, then v46's stability test on the reading shown (5,000 perturbations,
  seed 2028), with each formation's own stability. Written once by `scripts/porte_v50_calcul.py` into
  `docs/robustesse/porte-v50.json` (digest `EMPREINTE_PORTE_V50`), « mesuré sur des données déjà vues ». The script first finds
  the published profiles exactly (MonMaster session 2025, the one they were written with) and checks the warehouse is the one the
  published classes were built on.
- **The gate.** Coverage >= 60 % and T4 open it; the T3 no longer closes it (a gap to the specification, the owner's decision).
  Classement A if A passes v46's rule, else B.
- **Confidence index.** Overall: élevée when v46's rule passes, moyenne from 85 % stable and 2 % two classes apart, else faible.
  Per formation: élevée from 90 % / 1 %, moyenne from 70 % / 5 %, faible otherwise, never above the overall index.
- **Later data are controls.** InserSup 2025, the Dares employment after 2024, Céreq Génération 2021, LIFT: a passed control
  adds « confirmé », a failed one lowers the overall index by one level.
- Nothing changes for students before the owner sees a mockup. Red team `scripts/redteam_porte_v50.py` (PV1-PV5, 8 mutants).

## Robustesse 2035: no drawn salary, commerce bachelors read « sous condition de poursuite d'études » (owner, 2026-12-18, pre-registration v61)

Two defects of the new method (classements A and B), found while preparing the formation-page mockup, fixed by pre-registration v61
(the owner's three comments written in before freezing).

- **No salary drawn at random.** A formation's salary is its own published one (InserSup, at the horizon AND promotion read,
  v21 3), else the model 3.6 law of the same diploma type and level (with its discipline and region) when that type publishes at
  least 5 salaries at the horizon (`V61_MIN_SALAIRES`), else none: classed on the stable employment alone (A and B). Neither the
  N(1, sd) law of v17 2.9 nor the licence professionnelle fallback is used any more.
- **The salary's veto only on a published salary** (`classe_draws(..., veto=)`, `classify` reads `rec["v61"]`).
- **Business-school bachelors** (« Ecole de Commerce », « Bac + 3 » / « + 4 »): also read « sous condition de poursuite
  d'études », on their school's bac + 5 grade master cell, else on France's bac + 5 grade master type law at 30 months (own random
  stream `[seed, 61]`). A bachelor with its own cell keeps it as the reading that counts; the second reading is published beside it
  (`seconde_lecture`), never mixed nor compared as one diploma.
- **One run** (`scripts/porte_v61_calcul.py` → `docs/robustesse/porte-v61.json`, digest `EMPREINTE_PORTE_V61`): the warehouse of
  the day (InserSup of 17 December), v50's profiles rule, a control reading without the rules (to split their effect from the new
  file's), the T3 with seed 2030 (`GRAINE_V61`), the gate and confidence indices of v50 unchanged. The v50 result stays published.
- **First run, faulty code (18 December, digest `86501fc1…`, kept as `porte-v61-code-fautif.json`).** Classement B was still
  capped by an unpublished salary's uncertainty, against v61 2.4 (Codex, PR #251). Its figures: Readings of two classes that do not touch: 2,450 → 8 (B), 2,628 → 8 (A; the 8
  are BUTs). Business-school bachelors in class 1 (B): 181 → 5; 176 read only « sous condition de poursuite d'études », 12 with
  both readings. Salary of the classed formations: published 4, model law 4,401, none 9,847. T3 (seed 2030): A 91.2 % stable and
  1.31 % two classes apart, B 93.8 % and 2.56 %; both fail v46's rule; classement B kept, overall confidence « faible » (v50
  was « moyenne »). The gate stays open.
- **Result (18 December, digest `7a8a89fc…`, after the three fixes below).** Readings of two classes that do not touch: 2,450 → 9
  (B), 2,628 → 8 (A). Business-school bachelors in class 1 (B): 181 → 5; 176 read only « sous condition de poursuite d'études »
  (46 on their school's bac + 5 grade master, 142 on the national law), 12 with both readings. Salary of the classed formations:
  published 4, model law 4,401, none 9,847. T3 (seed 2030): A 91.2 % stable and 1.32 % two classes apart, B 95.5 % and 1.62 %;
  both fail v46's rule (at most 1 %); classement B kept, confidence « moyenne » for 12,025 formations and « faible » for 2,227. The
  gate stays open.
- **Second defect (Codex, PR #251).** T3 kept a published salary it withdrew without a replacement law. Fixed, the run redone
  once: byte-identical result (no real formation was concerned).
- **Third defect (Codex, PR #251).** The « suite » reading went through the school cell lookup, which accepts both bac + 5 types:
  21 bachelors whose school publishes both were read nationally instead of on the school's grade master cell (v61 3.2). Fixed
  (`cellule_bac5_master`: 46 school readings instead of 25); that run is kept as `porte-v61-code-fautif-2.json` and the run redone
  once.
- Nothing changes for students. Red team `scripts/redteam_v16.py` VK11 (+ 12 mutants).

## Robustesse 2035: the 2035 projection (owner, 2026-12-16, pre-registration v51)

The owner asked to freeze pre-registration v51 and compute the projection once, with the gate of v50 open.

- **What is projected.** For each of the 81 job families and each year 2026-2035: employment, the stock of workers able to fill
  it, the tension, and E2 (the share of draws where employment in 2035 is more than 10 % under 2030). For each formation linked to
  jobs: its « perspective », the change in its jobs' employment between 2030 and 2035, as a 5-95 % range, and its E2.
- **How.** `suptracker/robustesse_projection.py` (rm51): 10,000 joint draws (seed 2027, generators keyed by group, formations by
  blocks of 500), the stock by v46's rule (half v39's flows, half the 2005-2015 trend) on v47's adopted bridge, the tension from
  2026 on v40/v42's 2025 levels, the AI shock widening the range around the public Métiers 2030 centre (the T2 test has no result
  yet). Four sensitivities on the first 2,000 draws (fast adoption, concentration 2 and 20, the class effect on candidates) and
  first-order and total Sobol indices on six groups (2,048 points); a formation is « dépendante de la méthode » when the structure
  group wins in at least 90 % of 200 bootstrap resamples.
- **Checks before the run.** v39's values reproduce its published checks exactly; with v47's bridge the checks pass; spectral
  radius under 1 in every draw; the LIFT series of offers mentioning AI rises (0.002 % in 2023 to 0.017 % in 2025).
- **Measured.** 24,312 formations, 17,036 linked to jobs (the others by type on the page), 784 « dépendantes de la méthode ».
  Families: employment 2025-2035 from −22.6 % (P0Z) to +29.2 % (B7Z); the « macro » group weighs most for all 81.
- **Files, written once.** `scripts/projection_v51_calcul.py` writes `docs/robustesse/demande-offre-projection.json` and the
  per-formation `demande-offre-projection-formations.json` (9.5 MB, out of the Vercel bundle), digests frozen in
  `suptracker/robustesse_projection_gel.py`. The site never imports NumPy: the method page reads the files through that module.
- Method page only (`projection_html`, after the gate): nothing a student reads changes. Red team
  `scripts/redteam_projection.py` (PJ1-PJ9, 27 mutants).
- **Pre-registration v52 (Codex, PR #241).** A MonMaster code absent from the latest session kept its own last count in 2026
  (the source's last session) and a projection after it, against v51's first writing precision; measured: 786 masters last seen
  in 2024, 1,807 in 2025. Its last campaign is now its OWN (`avec_derniere`), 0 candidates from the year after. The v51 run is
  kept apart (`demande-offre-projection*-v51-code-fautif.json`, digests in `robustesse_projection_gel`); the projection was redone
  once by `scripts/projection_v52_calcul.py`, which writes nothing if a field moves outside `V52_CHAMPS_MOBILES` (stock, tension
  and their sensitivities). Red team PJ1, PJ2, PJ4, PJ8 (30 mutants).
- **Pre-registration v53.** The v52 rerun stopped itself: 92,878 differences, all the per-formation leavers (`G_sort`) of the
  masters absent from the latest session, a field v52 had not named; it wrote nothing. v53 names that field for those formations
  only (`ecarts_v53`, `absents_derniere`) and keeps any stopped run apart. Rerun once by `scripts/projection_v53_calcul.py`
  (2,593 formations absent from their source's last campaign): the stock moved in 37 families, employment, E2, Sobol and the 784
  « dépendantes de la méthode » did not. Red team PJ1, PJ8 (32 mutants).
- **Pre-registration v54: the owner's validated links (2026-12-16).** `robustesse_liens.py` reads the owner's table
  (`data/sources/liens-v52-verifies.xlsx`) and the frozen formation-to-row table `docs/robustesse/liens-v52-proposes.csv` (5,482
  formations), both by SHA-256: « Oui » keeps the proposed ROME codes, a correcting « Non » takes the right ones, only the target
  families the codes reach are kept, each code then each kept FAP code weighs the same; every other row stays without a link,
  counted. `robustesse_projection.applique_liens_v54` gives a π only to a formation that had none (4,515 newly linked, 17,036 ->
  21,551), retypes 9 DN MADE « Animation » (with the BPJEPS until now) and makes 113 preparatory years and établissement diplomas
  « sans sortie ». A new link draws π̃ on its own stream (the structure key followed by 54), so every formation linked before draws
  exactly what it drew in v53. `scripts/projection_v54_calcul.py` redoes the projection once against the published v53 run
  (`ecarts_v54`); v53 stays published beside it. Red teams `redteam_liens.py` (LI1-LI6, 13 mutants) and PJ10 (40 mutants).
  Run once (2026-12-16, 52 min): no difference outside v54's list; family employment, E2 and Sobol unchanged; the stock moved in 47
  families (2035 median: W0Z −3.7 %, every other within 0.4 %); 967 formations remain without a link (507 to rework, 458 « Sans
  lien », 2 whose codes reach no target). The method page prints v54 as the reference (`stored_v54`) and v53's digest.
- **Pre-registration v55 (Codex, PR #241).** The per-formation results and their per-type summary wrote the filière that picks
  the ρ_C law, so DCG, paramedical diplomas, DN MADE and others sat under « Autre formation » (1,815 formations) and the page
  could not join their leavers' share. v55 (frozen first) writes the classified diploma type (`type_nom` = `f["type"]`, the
  leavers' summary's), ρ_C still by filière; the page prints the digests of the files it shows (`robustesse_projection_gel.affichee`).
  `scripts/projection_v55_calcul.py` redid the projection once against the published v54 files (`ecarts_v55`: only `par_type`
  and each row's `type` may move): 1,815 types changed, nothing else. v54 stays published. Red team PJ11 (43 mutants in all).
- **Pre-registration v56 (owner, 2026-12-16: « Figer le 56 »).** The owner's reprises of the links v54 left open
  (`data/sources/liens-v54-reprises-final.xlsx`, digest `EMPREINTE_REPRISES`) are read by `robustesse_liens.reprises` /
  `liens_v56`: « À reprendre » takes every code of « Codes ROME justes » (any separator, `codes_tous`); a « Sans lien » group's
  « Oui » keeps its proposal, « Non » takes the right codes; a formation's « Oui » takes its group, « Non » its own codes,
  « Non » without code becomes « sans sortie » (no double count: hôtellerie mise à niveau, CUPGE, professorat preparations).
  Level rule: « Bac + N » in the title, else master 5 / licence and BUT 3 / BTS 2; FAP-2009 level = its fourth character
  (9 cadres, 7-8 intermediate); Bac + 5 keeps cadres, Bac + 3/4 intermediate and cadres, Bac + 2 intermediate; a code with
  none at that level keeps all its families (counted). `robustesse_projection.applique_liens_v56` applies them after v54's
  links (π only where empty), new links on their own stream (key + 56); `scripts/projection_v56_calcul.py` redid the
  projection once against v55 (`ecarts_v56`). Measured: 672 formations linked, 60 without an exit, 1 left without a family
  (B1302/B1402 lead only to K0Z, outside the 81 families), 76 level fallbacks; nothing moved outside v56's list; families'
  employment and E2 unchanged, 45 families' 2035 stock median moved (−0.02 % to +0.14 %); 22,223 of 24,312 formations linked.
  v55 stays published. Red teams LI7-LI9 (27 mutants) and PJ12 (52 mutants in all).


  v57 / v58 (owner 2026-12-17, « Figer le 57 », « Figer le 58 »): the 60 formations « sans sortie » of v56 BORROW an outlook
  (`emprunts_v57`, `emprunte`): the 57 mises à niveau hôtellerie-restauration take the BTS MHR of their own UAI, the CUPGE of Vannes
  (36350) the mean of 35541, 35543 and 36346, the two preparations for teaching (36321, 45906) the family W0Z. They stay without exit
  (no double count: stock, tension and families unchanged); `lie` True, `emprunt` names the arrivals; confidence low. v58 amends v57:
  an arrival must be LINKED, not have its own exit (licence 35543 is a L.AS, linked, no exit of its own). Run
  `scripts/projection_v58_calcul.py` once against v56 (`ecarts_v57`: only the 60 rows and `par_type` « sans lien » may move).
  Red team PJ13.

## Zone reliability: forte, moyenne, faible (owner, 2026-12-16)

A zone keeps its category (sécurité, cible, ambitieux, hors-profil) and its reliability is said beside it:
« fiabilité : forte », « moyenne » or « faible ».

- **forte**: the reading is sure and enough admits of the student's bac stand behind it. For a sécurité this is exactly
  a « sécurité solide », so the « aucune sécurité solide » alert and its count are unchanged.
- **faible**: the figures themselves hesitate between two zones (the share's interval, or the two within-band
  hypotheses when an average is given).
- **moyenne**: every other uncertain or small-cohort zone: one campaign only, the route's rate instead of the student's
  own series row, fewer than 10 admits of the student's bac.

The server sets `hesite` and `fiabilite` on every stage-2 row (`journey.fiabilite`); Plan B views, Mes vœux rows and the
map's zones (`hesitantes`) carry them. The page reads the same level for an average (`lire`, `fiabiliteOf`) and prints
it with `fiabChip` after the zone's name in `zoneBadgeOf` and on the search card; the one-page list says how many of its
sécurités are of « fiabilité forte » (the server's sure count), each row printing its own level: still one A4 page. Measured on 2025, mention assez bien: bac général Maths + SES 1,632 / 1,929 / 1,262 sécurités forte /
moyenne / faible; STI2D 83 / 2,198 / 1,322.

Red team `scripts/redteam_fiabilite.py` (FB1-FB5): the level re-derived from the row's ingredients, a « forte »
sécurité equal to a « sécurité solide », the page twin with an average, the wiring, the wording, 15 seeded bugs.

## Audit 8, eighth pass: clearer words, adults, and a faster site (owner, 16 December 2026)

The eighth pass of the audit (score 82.25) gave two lots, launched by the owner with his four decisions (« Lancer J et V »).
Red team `scripts/redteam_audit8h.py` (AH1-AH9, 25 mutants), test `tests/test_audit8h.py`.

**Lot J (quality).**
- The profile's figure says where it was read: « publié, fiche Parcoursup 2025 », « publié, rapport du jury 2025 », or the estimate's
  label (`prSrcShort`). When no figure is published for the profile, the official rate is named as such, never « Pour votre profil ».
- L'essentiel's zone pill carries the zone's full name and « fiabilité : … » (the 2026-12-16 rule), never « Sécurité incertaine ».
- The one-page list prints the same range as the other pages for « Admis sous votre moyenne ».
- The « Selon votre bac » route table names its row « tous les bacs … dont le vôtre »; the short small-cohort badge says « toutes séries ».
- Adults: an IFSI's « Vous travaillez déjà ? » box shows without a profile, with one line leading to the help page's projet de
  transition professionnelle; the no-profile tile names the figure for candidates after terminale.
- The indexable page `/formation/<code>` prints the fiche's per-bac rates with their candidates, like the app.
- The search reads a school name as words when the place it took finds nothing (« INSA Rouen », « Lycée Albert de Mun »).
- A formation address that is not a code is « Page introuvable » at once.

**Owner's decisions.** (1) « Des résultats passés, pas vos chances d'admission » is shown once per list of search cards (every card
keeps it for a screen reader; the stylesheet hides the repeats). (2) On a phone the zone sits on the same tile as the profile's figure.
(3) « Je me réoriente » is in « Plus ». (4) The map layer's finished answers (gzip, brotli, ETag) are stored at build under a stamp
the warehouse itself carries (`meta.build` `corps_stamp`, `precomp.build_corps` / `stored`): a cold server sends them in 0.01 s
instead of rebuilding the layer for 5-12 s; another stamp or none = built as before.

**Lot V (speed).**
- The dashboard's script loads on `#/stats` only; `/api/meta` is preloaded while `app.js` downloads (same request mode).
- The number and date formatters are kept (same text); on a phone the filter counts wait for « Filtrer » to be opened.
- Mes vœux reads its list in ONE stage 2 query (`types` + `only`) and « Compléter » reads a type once per request: the same
  answers on 18 real lists, 40 % and 28 % faster; its three slow answers are kept in the tab's memory (never on disk).
- The formation page asks Plan B beside its fiche (one slot, used once): the zone tile no longer waits for the fiche.
- `/api/interets` is warmed after each production deployment.

## Audit 8, ninth pass: one name for a solid sécurité, adults, paper, and a faster server (owner, 17 December 2026)

The ninth pass of the audit (score 82.3) gave two lots, launched by the owner (« Lancer K et W »). Red team
`scripts/redteam_audit8i.py` (AI1-AI6, 29 seeded bugs).

Lot K (quality):
- A solid sécurité has ONE name: the badge « Vœu de sécurité » with « fiabilité : forte ». The counts say « dont N solide(s) »
  everywhere, the legend defines it by its badge, and « Pourquoi cette zone ? » ends on the badge's own name.
- A bac techno or pro reads its own definition (its series or specialty row in the jury's report, two campaigns in a row, the
  stability not measured yet); no stratum measured on the old rule is printed for it.
- « Admis sous votre moyenne »: when the published bounds for the student's bac are wide, the line says the figure is an estimate
  for that bac (the all-bacs share placed within its bounds, never labelled « tous bacs », Codex) and gives its published range.
- Compléter prints each suggestion's own title when it is not the searched filière.
- Adults: the all-candidates share beside the published share, a list that counts formations, no « vœu de sécurité » clause for
  their apprenticeship offers, the filter « Discipline (mention du diplôme) », a student pointed to the university's orientation
  service or a CIO first.
- Paper: no countdown is printed (« dans 32 jours » goes stale), the date stays; the one-page sheet says when the zones read a
  hidden average; the teachers' page says exactly what leaves the browser.
- Small words: « académie d'Amiens », the why-zone rate with one decimal, « 1 recrutement sur 10 est jugé », « BTS », the job tile
  says what its count counts, the search counts its apprenticeship offers apart, every « i » button's name contains « i ».

Lot W (speed):
- The deploy writes brotli copies of `app.js`, `stats.js` and `style.css` (`scripts/assets_br.py`, checked before the build). The
  server sends one only when the browser accepts brotli and the copy's SHA-256 still names the file (`api.static_asset`).
  app.js goes from 993 KB to 239 KB on the wire.
- The background warm thread builds the search index only. Warming the diploma catalogue there too (tried in this pass) held
  a fresh instance's Python while it served the home: on CI the home had no heading after 2.5 s (a11y A4), so it was removed.
- « Does this table exist? » and the warehouse fingerprint are asked once per warehouse file (`suptracker/tables.py`, keyed by
  the files' size and modification time, the WAL included; an absent table is asked again; an in-memory database is never kept).

## Audit 8, tenth pass: one figure per question, adults, and the server's locks (owner, 18 December 2026)

The tenth pass of the audit (score 82.2) gave two lots, launched by the owner (« Lancer L et X avec tes recommandations »). Red
team `scripts/redteam_audit8j.py` (AJ1-AJ8, 27 seeded bugs).

Lot L (quality):
- A published zero for the student's bac counts its campaigns beside « rare »: « aucune non plus sur 4 campagnes publiées
  (0 sur 4) » or « au moins une proposition lors de 3 des 4 campagnes » (journey counts them on the formation's lineage). The
  zone tile and « Pourquoi cette zone ? » say this zero instead of « moins de 10 élèves de votre bac », and Plan B's view carries
  it, so the formation page never calls a published 0 % an estimate. « rare » is kept (owner).
- A bac techno / pro sécurité read on the student's own row that held the previous campaign says so beside its rate and in
  « Pourquoi » (« accès de votre bac d'au moins 70 % aussi à la campagne précédente »), never « stabilité non mesurée » beside
  « fiabilité : forte ».
- One admits' figure: a wide published range for the student's bac is said once, in « Pourquoi »; a mention-or-less share 20
  points wide or more says « fourchette large ». The shared list prints a Nom / Classe line and its legend in the third person.
  « Compléter ma liste » shows each formation once, at its nearest distance, its badge with its reliability.
- Adults: on « Je me réoriente » the published share stays open; the all-candidates share and the estimate are folded on every
  row. The apprenticeship offers attached to no formation (CFA, schools) are counted per académie (`reorientation.listing`,
  `app_seules`) and one line links to the search with the type, the mention, apprenticeship and the académie ticked.
- IFSI: the Céreq card says why it does not compare with « Emploi stable » (all jobs of the highest-diploma generation, France,
  6 years after; there, CDI, civil servants and self-employed among this formation's former students). The threshold of a bac pro
  without a mention is unchanged (owner).
- A bac row names its two figures and counts (« lycéens de terminale » for the fiche's rate, « Candidats, toutes phases » for the
  ministry's proposals) and says why they differ.
- Small items: a multi-day open day never prints a backward range (« de 14h00 à 12h00 »); the privacy page names the referring
  site; the kit says the average is never sent, and its student sheet starts with the shared computer; no internal status on
  the source register; no « prévision » in the summary once it is over; an old campaign link opens the latest campaign and says
  so; no early Plan B for an impossible code; past calendar events readable (opacity .8, as main already set); the example profile reads « ces deux
  spécialités »; « sécurité large » reads as more margin; the trust page's tense follows the date.

Lot X (speed):
- One lock per cache in `carte.once` (an RLock per cache dict): a slow build of one cache no longer blocks another (META waited
  2.7 s behind the map layer on a fresh instance).
- « Où je me situe » asks its vocabulary, its two stages and the lycées together.
- Without an average the light zones of the search start beside the map layer; with one they follow it.
- Not done: the map layer rebuilt from stored brotli bodies (they drop keys the layer needs), and drawing Mes vœux before the
  recognition data (a second draw would ask /api/voeux again).

## Audit 8, eleventh pass: towns on the card, honest paper, the published bracket (owner, 18 December 2026)

The eleventh pass of the audit (score 81.6) gave two lots, launched by the owner (« Lancer M et Y ») with the three
recommendations. Red team `scripts/redteam_audit8k.py` (AK1-AK9, 20 seeded bugs; `--real` searches the real warehouse).

Lot M (quality):
- Search by the town a card prints: the cartographie's commune is indexed beside the SIES town (« infirmier Avon » finds the
  IFSI whose card says Avon). « Paris 12e », « Lyon 1er », « Paris 12 arrondissement » read the arrondissement (`_arr_key`,
  `_arr_tokens`, keys « paris 12e »); a bare « Paris 1 » or « Paris 12 » stays a university name.
- The one-page sheet: the admits' share carries the estimation tag and « peu d'admis (n) : chiffre fragile »; a « Copier le
  lien » button sits beside the QR code. The QR caption and « Accompagner un élève » say the link reads the mention only (the
  average never travels), so its zones may look more favourable.
- The search card says a published zero (« aucune proposition à votre bac (0 sur 4 campagnes) : rare », the map zones' `zeros`)
  instead of « moins de 10 »; a bac pro reads « toutes spécialités ». The formation page of a BUT (bac techno) or a BTS (bac pro)
  quotes the reserved places with its own fiche link (`placesPrioFiche`).
- Wording: no « BUT · BUT - » (`filiTxt`), « 1 proposition pour 42 candidats », the call card's places in their own sentence,
  « académie d'Amiens » on the no-JS page.
- « Compléter ma liste »: the distance is to the nearest placed vœu of any filière, as the column says.
- Filters: a right-hand dropdown opens towards the left when it would leave the window (800-1280 px).

The owner's three decisions:
- With an average, a published bracket 15 points wide or more is THE figure (« entre 12,5 % et 73 % », « chiffres calculés » since 30 December),
  the narrow estimate second (`posMainTxt`, `posWhoTxt`), on the search card, L'essentiel, Mes vœux and the one-page sheet.
- Without a keyword, the formations absent from the latest Parcoursup map come last in the search list (`absLast`).
- A zone of medium or weak reliability is drawn dashed and lighter (`z-fiab-moyenne`, `z-fiab-faible`).

Lot Y (speed):
- /api/communes and /api/jpo/agenda are built once per warehouse and sent as the brotli bodies the build stores
  (`precomp.bodies`, `_bytes_body`); before the next data build they fall back to gzip.
- Not done: Compléter in one stage-2 call, batched per-list queries, a lighter zones answer with an average, and the other
  structural items of the synthesis; the adults' reading order, the IFSI card's place and the job page's route order.

## The ranking criteria used in 2026 (owner, 18 December 2026)

Since the 2027 campaign, each Parcoursup fiche links « le(s) descriptif(s) détaillé(s) des critères de classement utilisés en
2026 »: one PDF per class of candidates (bac général, each techno series, bac pro…), or one for everyone.

- **Probe first.** 24 documents from 11 fiches (CPGE, BTS, BUT, licence, IFSI, EFTS and the owner's two examples) were fetched
  from the GitHub runner on 2026-12-18 (`criteresprobe` mode) and kept as masked text in `data/criteres/probe/docs`. Two
  formats: 20 generated by Parcoursup's decision tool (« OAD »), 4 written by hand on the national template.
- **Reader** (`scripts/criteres_classement.py`). OAD: the weighted evaluations (marks, qualitative, Fiche Avenir) and their
  total, each subject with its source (Première, Terminale, bac exam) and coefficient (a coefficient wrapped onto its own line
  or the next page is still read), extra points, the Fiche Avenir grid (values per level and coefficient, or « non pris en
  compte », or oui/non), files handled, computed, modified, typed, ranked and refused, the threshold. A class « sans calcul »
  is said as such. Template: blocks 01 to 04, 06 and the usual admits, the template's instructions removed, masked.
- **Harvest** (mode `criteres`, daily at 00:47 UTC (its 355-minute job ends before the 10:37 data build) from December to March, 300 minutes): each fiche once, its descriptions
  after it; the fiches already in the 2027 campaign first; a fiche with no link yet looked at again after a week; a fiche or
  a description that does not answer keeps what was read. Rows in `data/criteres/*.csv`; no PDF kept.
- **As fast as possible** (owner, 19 December: « Je veux que cela soit fait au plus vite »). The 00:47 run of 19 December
  never came (GitHub dropped it) and one reading at a time took about 8 s a fiche. Since then the reading has its own workflow,
  `suptracker-criteres.yml` (own concurrency group, as it commits its own folder; since 21 December it gives way to a report
  harvest reading the fiches): four fiches read at once (`WORKERS`, each keeping its 1 s pause and the back-off on 429/5xx, so at most four
  requests a second), 300 minutes a run, then the run starts the next one from main while fiches are left (`--reste`: todo and
  retry; none when the last run read none, so a closed site stops the chain). The 00:47 line of `suptracker-rapports.yml` now
  only starts it, and restarts a chain a failed run stopped. Red team CR10.
- **A site in trouble** (night of 19-20 December). The first run read 7,014 fiches in five hours; from about 21:30 UTC the site
  answered pages without any criteria link (licences and BTS that publish theirs), then nothing: 13,474 fiches were stored
  without link and 529 failed. Three guards since then: a page is a fiche only when its title is « Fiche formation » (as the
  fiche reader's `is_fiche`); a fiche without link counts so only when a later run sees it again (`retry` first); 20 of the last
  40 fiches without a page or a link stop the run (`BREAK_N`, `BREAK_BAD`, « arret »: « site » in `last_run.json`, and
  `--reste` then answers 0, so the daily start tries again). The fiches stored without link or failed in that night
  (`NIGHT`) are read again, once. Red team CR11.
- **Outages cost nothing; the reports go first** (21 December). The runs of 20 December at 09:36 and 15:09 UTC stopped after
  47 fiches each (the site answered no page), but those 94 fiches had been stored failed or without link with that day's date,
  so they would have waited a week. Now a run the site stops (« arret ») puts back the state and the date of every fiche it
  could not read; the fiches it did read stay. The fiches of those two runs are read again, once (`OUTAGES`, with `NIGHT`).
  And the criteria reading gives way to the report harvest (`suptracker-rapports.yml`, owner 2026-12-20: the two never load
  Parcoursup together): with the run's token it looks at the report runs in progress (`rapports_busy`, fail-open), waits for
  their end before its first fiche, and stops starting fiches when one begins (every `YIELD_EVERY` = 300 s; « cede »:
  « rapports » in `last_run.json`, and the chain goes on). Red team CR11.
- **The breaker hears only fiches expected to answer** (21 December). The probe of that morning found the criteria links in
  place (9 fiches of 11), yet the run started at 05:24 UTC stopped after 30 seconds, as had those of 09:36 and 15:09 the day
  before: the due list began with about 40 fiches already stored failed (formations gone from the map, such as codes 8 to 35),
  so 20 of the first 40 « failed » at once while the site was answering. It was never a load problem (four fiches at once
  stay). Now a fiche already stored failed or without link (`KNOWN_BAD`) that is so again is not counted by the breaker, and
  the fiches stored failed come last. Of the fiches of the 2027 map, 10,085 of 10,173 had their criteria read by then; the
  13,000 fiches without link are mostly fiches still in the 2026 campaign, which link no description. Red team CR11.
  The same day, the run of 06:49 UTC read again, once, the 13,400 fiches stored during the outages of 19-20 December: 7,721
  have no fiche page any more (stored failed), 5,650 answered again without link and wait for their second reading, 4 gave
  criteria. Those 5,650 then began the due list of the next run and stopped it at once: a fiche waiting for its second
  reading after a bad one (retry with a reason) is not counted by the breaker either (`heard`).
- **The subjects table in parts** (21 December). `matieres.csv` reached 90 MB (1.08 million rows), and GitHub refuses a file
  over 100 MB: one more growth and no reading could be committed. It is now kept in eight parts, `data/criteres/matieres/part-0.csv`
  to `part-7.csv` (about 11 MB each), by formation code (a formation's rows stay in one part, in their order). The reader
  (`scripts/criteres_classement.py`, `PARTS`) writes the parts and removes the single file; it and `suptracker/criteres.py`
  read the parts back as one table, and still read a single file where no part exists. The build is unchanged (same stored
  criteria, same subject ids, checked on the real data); the harvest fingerprint covers the folder. Red team CR12 (mutants:
  one file, parts not by code, the old file kept, a part skipped; `--real`: no file of `data/criteres` over 50 MB).
- **Red team** `redteam_criteres.py`: CR1 the probed documents (coefficients add up to the printed total, ranked + refused
  never above handled, computed + modified + typed = handled, listed subjects counted independently, a page number never read
  as a coefficient), CR2 the harvest on a fake site, CR3 masking and no PDF, CR4 the reader's mutants.
- **Reader fixes of 19 December.** A second probe (the 9 fiches whose rows did not hold) showed what the first reader missed:
  an unnumbered « Evaluation qualitative », the « autres séries » that « font l'objet d'aucun calcul », a source parenthesis
  wrapped onto its own line, pages whose words came out glued (read again more finely). Each description now carries its
  campaign (« SESSION 2026 »). The fiches read before the fix whose rows do not hold (449 of the first 856) are read again,
  first, once (`misread`, `READER_FIX`).

### On the formation page (owner, 19 December 2026)

« Affiche les critères de classement sur la fiche formation (dans l'onglet ce que le jury attend) ».

- **Where.** A card « Comment les dossiers ont été classés en 2026 » in the jury tab, after the fiche's grid and before the
  jury's report; it opens the tab when the formation has neither.
- **What.** The description of the student's own bac first (bac général, their techno series or else another techno one,
  bac pro, else the one for every candidate), the others in a list. For a computed class: the global note's elements by group
  (marks, qualitative evaluations, Fiche Avenir) with their coefficients « X sur Y » and a bar, the subjects of each mark
  (folded: subject, where the mark is taken, coefficient; the student's specialty marked by its full name), the extra points,
  the Fiche Avenir grid, the bilan (files examined, ranked, refused, the note above which a file was ranked) and « être
  classé ne veut pas dire recevoir une proposition ». A class read by hand says so; a free text shows its sections 02, 03 and
  the usual profile, cut with « la suite est sur la fiche Parcoursup ». Published values only, never a percentage or a chance;
  the coming campaign's fiche prevails.
- **Store** (`suptracker/criteres.py`). A class whose coefficients miss their total, without any evaluation, or with an
  unknown group is left out whole (`core.criteres_audit`). The rows go beside the warehouse in `rapport_textes.duckdb`
  (`criteres_bloc`: 64 formations per lzma block, each subject by its id in `criteres_matiere`, `criteres_index`), about 7 MB
  for every fiche; reading one formation takes about 20 ms. A side file from another build gives nothing, never a guess.
- **Red team** `redteam_criteres.py` CR5 (the store), CR6 (the card in Node), CR7 (browser: desktop, phone, dark), CR8
  (wiring), CR9 (mutants of the store and the card).

## Audit 8, twelfth pass: the town in the words, one large published figure, the owner's rule changes

Score 82.7 (11th pass 81.6); Parcoursup, read with the same grid, 73. Owner, 2026-12-18: « Lancer le lot N ainsi que tes
recommandations sauf le 9, il faut que les zones soient affichées ». This pull request holds lot N's first part and the rule
changes 1, 2, 4 and 7; rules 3, 5, 6, 8 and lot N's second part follow.

- **Search:** a town named in the words becomes the place only when the best match lies in its circle (« I.U.T de Dijon -
  Antenne de Nevers » stays words); a town the page moved is dropped at the next search; an empty list names the place.
- **Zero:** a route with no published proposal reads « aucune proposition … rare » in « Selon votre bac » and L'essentiel.
- **Job pages:** Onisep's own routes first, then the family rules; each rate says « tous candidats ».
- **Adults:** no VAE card on a nursing page (the state diploma is not obtained through VAE).
- **One-page sheet:** the next official dates are printed; the QR caption says what the code carries.
- **Rule changes:** L'essentiel's large figure is the official rate when the profile's figure is an estimate (folded under it);
  Robustesse 2035 left L'essentiel; Plan B by distance first; paid private establishments shown by default on the search page.
- Red team `redteam_audit8l.py` (AL1-AL8, 15 mutants).

## Contacts kept and clickable (owner, 18 December 2026)

The owner chose to keep every e-mail address and phone number the public sources print, after being told that the repository is
public and that some addresses name a person (« Tous les contacts »). This reverses the masking of 27 November 2026.

- **One rule, `suptracker/coordonnees.py`.** Every reader keeps the contacts as printed: the fiche reader (`fiche_parse.mask`), the
  jury reports (`rapports_harvest.masked`, `rapports.mask_contacts` at build), the open days (`jpo.mask`) and the ranking criteria.
  The fiche texts are read through `grilles.read_texts`, which applies the rule again at build.
- **Removal on request.** A person who asks for their address or number to be removed (RGPD, right to object) goes in
  `coordonnees.RETIRES`, as a keyed digest (« Retrait de coordonnées » below). It is then masked everywhere with its own words
  (`RETIRE_MASK`), at reading and again at build.
- **What the fiche gives now (reader version 8).** The disability referent's and the student ambassador's contacts, shown on the
  formation page under « Situation de handicap » and « Parler à un étudiant ». Every fiche is read again once for them. A fiche
  whose stored texts still carry an older mask (« [adresse sur la fiche Parcoursup] ») is read again first (2,584 fiches measured).
  A warehouse built before version 8 still serves the card, without the contacts.
- **Clickable on every page.** `app.js` `contactLinks` turns every address into a `mailto:` link and every phone into a `tel:` link
  (international form). The e-mail opens with a subject and a text already written, naming the page's formation (« Question sur
  « Licence Droit » »). Nothing changes inside a link, a button, a field, code or the student's own text. A block the router adds
  later is linked too. Long addresses wrap on a phone (`a.ct-link`).
- **Not changed.** The site's own privacy rules stay: no search query, IP or identifier is kept (`analytics.py` still drops an
  address typed in the search box). A link URL that carries a contact is still dropped whole (the address in the text is shown).
- Red team `scripts/redteam_coordonnees.py` (CO1-CO6, CO4 in the browser, nightly), with the readers' own red teams updated
  (public PB1-PB7, handicap HA2/HA6, open days J4/J7/J11, grilles GR3/GR5/GR13, vœux multiples VM1, criteria CR3).

## Rule 3: a bac pro sécurité read on the specialty's own row (owner, 18 December 2026)

A bac pro without a mention almost never met the sécurité's second threshold (half the admits with the student's mention or
less), so a list stayed without any sécurité whatever it held. When the formation's cross-checked jury report publishes the
student's OWN bac pro specialty row (at least 20 candidates, `journey.voie_rates`), that row already says how far candidates like
the student were called: the zone is then a sécurité on the access threshold alone (70 %). Every other zone keeps both thresholds
(bac général, bac techno, and a bac pro zone read on the route's published rate).

- Server: `journey._zone(taux, cdf, spe)` and `classify_zone(..., spe)`; `stage2` sets `lec.spe` for a bac pro row read on its
  specialty row. Page twin: `zoneOf` / `classifyZone` with `lec.spe` (`lire`, `zoneWhyData`).
- Words: the bac pro solid definition and the « aucune sécurité » note no longer ask for a mention share; « Pourquoi cette zone ? »
  says why (`ZW_SPE`). The solid rules of the sixth and seventh passes (two campaigns, own row) are unchanged.
- Measured before the change (2025, 12 commonest specialties, sans mention): 481 formations would leave « cible » for « sécurité »,
  nearly all BTS, about 75 of them with a strong reliability.
- **The axis line (global audit, 20 December 2026, V6-01).** A tester with a bac pro read a green « Vœu de sécurité » beside
  « Admis sous votre moyenne : 17,1 % » and took it as a contradiction. Under rule 3 that share does not decide the zone, so an
  own-row bac pro sécurité now says it in one line, never folded: on the search card (« Bac pro : la zone se lit sur le taux de
  votre spécialité, ni sur le taux officiel ni sur les admis sous votre moyenne. ») and in L'essentiel, with the rate
  (`speAxisTxt`). No zone, figure or threshold changes. Plan B's « déjà un vœu de sécurité » on a small cohort names the badge
  and its reliability, never the retired « Sécurité incertaine » (V6-02).
- Red team `scripts/redteam_regle3.py` (R31-R36, 27/27 mutants caught).

## Rule 5: the average in the shared list, only when ticked (owner, 19 December 2026)

The shared list used to read its zones with the mention alone (« the average never travels »): a parent or a professeur
principal saw other zones than the student, and the printed sheet and the link disagreed. A second box, « Joindre aussi ma
moyenne », now sits under « Joindre mon profil » in Mes vœux's share card and under the one-page list's QR code. It stays disabled
(and unticked) until the profile box is ticked, and shows only when the stored profile has an average and is in terminale.

- Link: `shareLink(ids, prof, withAvg)` adds `y=<average>` through `validMoyenne`; never the académie, the town or the lycée;
  never outside terminale.
- Reader: `SHARE_KEYS.y`; `vxProfile` reads it through `validMoyenne` (an unreadable one is dropped and the page says so). The
  zones are read in the browser (`voeuxLocal`); the server gets the mention band only, as before.
- Words: the shared list says whether the average was joined, unreadable or absent; the one-page caption has three states; the
  parents' page, the guide, the in-page privacy summary and the privacy page say the average travels only when ticked.
- Red team `scripts/redteam_regle5.py` (R51-R56, 13/13 mutants caught).

## Rule 8: the IFSI three years, quoted from Parcoursup's FAQ (owner, 19 December 2026)

A working adult may enter an IFSI through continuing education, outside Parcoursup, after three years of contributions to a
social protection scheme. The plan was to quote it from each institute's fiche, but no fiche writes it: 0 of the 339 stored IFSI
fiches and 0 of 38 live 2027 fiches read on 19 December (« 3 ans » is the length of the studies there). Parcoursup's own FAQ
(« Formuler ses vœux ») writes it, so the owner chose to quote that page.

- `aides.PAGES["ifsi_3ans"]` (the FAQ), `r_ifsi_3ans`: the one sentence naming three years AND a social protection scheme,
  verbatim; `for_formation` gives it to an IFSI only. parcoursup.gouv.fr refuses robots, so the page is a waiting item
  (`EN_ATTENTE`): it is read from the owner's saved copy in `data/aides/depot/` (its canonical link must be the FAQ's URL),
  and nothing is shown before (the audit says it waits).
- Page: `ifsi3ansQuote` inside « Vous travaillez déjà ? » (`ifsiFpcCard`): the quote and « Lire la question dans la FAQ
  officielle de Parcoursup ↗ »; the footer says the sentences come from the official pages. The site never writes the
  condition in its own words, and never widens the FAQ's wording (it names the aides-soignants).
- Red team `scripts/redteam_regle8.py` (R81-R85, 13/13 mutants caught); `redteam_aides.py` AI1 accepts the two waiting pages.

## Global audit of 20 December 2026: the first fixes (owner, 20 December 2026)

The global audit (six areas, 75.8/100) found three things to fix before 2 January. The owner chose the scope: « Lance 1 »;
no « Demander le retrait » link beside each contact; no « Ne pas compter mes visites » button.

- **A lighter Vercel function.** On 20 December the function weighed 234.1 MB once unpacked, for Vercel's 250, and the texts
  file beside the warehouse grows with every 2026 jury report and ranking criteria read. DuckDB keeps most long French texts
  uncompressed; ZSTD stores them in less than half. The build now ends with `staging.compact_textes`: the long-text tables
  (`TEXTES_ZSTD`: report texts, fiche grids, robustesse per formation and per job) are copied with ZSTD forced, every other table
  with DuckDB's own choice. Measured on the 20 December file: 58.2 -> 46.1 MB, every row the same, a lookup 1-3 ms slower.
  `scripts/bundle.py` now says that its estimate can run about 2 MB below the real size printed by the deploy workflow.
  Red team `redteam_solidite.py` SO10.
- **What the audience measurement reads, said exactly.** The privacy page said « sans rien lire sur votre appareil ». It now
  names each read: the screen width (phone, tablet or computer), the site you come from, the browser's own load timings, the
  Do Not Track / Global Privacy Control signal, and the « Cette page vous a aidé ? » mark kept in the open tab only.
- **The contacts the formations publish.** A new section 5 of the privacy page: where the e-mail addresses and phone numbers
  come from (fiches, jury reports, ranking criteria, open days), that they are kept as printed (a person's included), why
  (helping students reach the formation), that they are also in the public data files, and how to have one removed (the contact
  form, then `coordonnees.RETIRES` masks it everywhere).

Red team `redteam_prive.py` PV8 holds both texts to the code: every browser read of the beacon has its sentence, an unnamed read
fails, the contacts section and its removal path are there, and the owner's two refusals stay refused.

## Lot N part 2: reserved places and the search list's sort (owner, 18 December 2026)

- **Reserved places on every fiche** (`suptracker/quotas.py`, table `core.fiche_quota`): the rates of the fiche's « égalité
  d'accès » callout (minimum share of boursiers, of bacheliers professionnels or technologiques, maximum share of candidates from
  outside the sector or the académie), harvested by `scripts/fiches_grilles.py` into `data/fiches/quotas.csv`, quoted word for
  word in the fiche's own layout, with its link and « La fiche fait foi ». The line of the student's bac (pro, techno) is marked
  « votre bac ». Only fiches still read are served; the generic BTS / BUT sentence stays for a fiche printing no rate.
- **« Trier par »** above the search list: Pertinence (the previous order, the default), Distance (place typed, the keyword's town,
  else the profile's town), Taux d'accès officiel (highest first, « ce taux n'est pas vos chances d'admission »), Nom. Formations
  with figures stay first; the choice lasts the visit only. A folded « Comment chercher » help under the list.
- **An old jury grid is said**: after the map's switch, a grid read on the previous campaign's fiche says so, with the fiche link
  (`grilles.for_formation` serves `campagne_ouverte`, the newest campaign read).
- **The 2027 fiche's « À savoir » events** (reader 9, `fiche_parse.evenements`): each accordion of the block (« Journée Portes
  Ouvertes », « Journée d'immersion », « Webinaire / Visio-conférence », « Salons ou Forum ») with its days, hours, mode and link,
  stored in `identite.csv` and read by the open days (`jpo.fiche_events`). Fiche 8279 announced its 23 January open day there only.
- Only the fiche's open days are kept, never its webinars, immersions or fairs (a fair is often off site). A fiche open day
  on the establishment's date gives that day its hours, last day, mode and link.
- One open day of an establishment carried by two formations keeps the hours, remark and link either copy has, whatever their order, in the agenda, the list's calendar and the page's list (`jpo.fill_details`, `jpoFill`; Codex, PR 261).
- Red team `scripts/redteam_lotn2.py` (Q1-Q10, 54 mutants), test `tests/test_lotn2.py`.


## The site follows the 2027 Parcoursup map (owner, 2026-12-22)

The owner asked to show only the formations of the new Parcoursup map (« n'afficher et rendre accessible seulement les formations
disponibles depuis cette référence »), then approved the two rules below and the new formations in the same PR.

- **The newest map is read even while the 80 % guard holds it.** `harmonize.build_carto_suivi` stores the newest session's rows in
  `core.carto_nouvelle` (the columns of `core.cartographie`) and, in `meta.carto_suivi`, how many of the session before's codes it
  lists, initial formations and apprenticeship offers apart. Nothing before the 2027 map. `carte_suivie.py` reads them.
- **Initial formations off the newest map leave the lists**: the search and its map, the facets, Mon parcours, Plan B and
  « Compléter ma liste ». Their page stays reachable by a link and says « Absente de la carte des formations Parcoursup 2027 :
  formation sans doute fermée ou renommée » (the owner's words), without the add button unless the vœu is already listed. A vœu
  already listed stays, with that note in « Avant de confirmer ».
- **New formations of the newest map are listed with no figure**: name, place, Parcoursup fiche, the badge « nouvelle sur la
  carte 2027 », no zone, no rate, no vœu button. The « Licence Portail Santé », which replaces PASS and L.AS on the 2027 map, is a
  type of its own (`carte.NEW_TYPES`). The list's count says the new ones apart from the apprenticeship offers.
- **Apprenticeship offers** follow the newest map once it lists 90 % of the session before's (`carte_suivie.SUIVI_APP_SHARE`).
  Until then an offer it does not list yet stays, marked « pas encore sur la carte 2027 » (the CFA add their offers through the
  campaign).
- Measured on 22 December 2026 (by code): the 2027 map lists 89.2 % of the 2026 initial formations and 53.8 % of the 2026
  apprenticeship offers; 2,090 formations of the 2025 campaign leave the lists (about 800 PASS and L.AS), 1,736 new formations
  are listed (328 Licences Portail Santé), 5,202 apprenticeship offers wait.
- **Health studies (owner, 2026-12-22, from Parcoursup's official page and its two leaflets, kept in `data/sources/`).** From the
  2027 intake the « Licence Portail Santé » (LPS) replaces PASS and L.AS. « PASS », « L.AS », « LPS », « médecine », « pharmacie »,
  « dentaire », « sage-femme » and « kiné » find the map's 328 LPS (`search.TAG_RULES`, a tag matched on the name), with one sentence and
  the official link (`LPS_URL`). A job page that started by PASS or L.AS starts by the LPS, first and with no figure
  (`parcours._lps`, at serve time); its other entries still read the 2025 campaign. Physiotherapy: LPS, or a STAPS or biology licence. The public page `/formation/<code>` of a formation off the map says so and leaves the sitemap.
- The new formations took the map's base answer over its 700 KB budget (719): coordinates are sent with 4 decimals (11 m; the page
  prints whole kilometres) and compressed at level 9 (690 KB).
- Red team `scripts/redteam_carte_suivie.py` (CV1-CV11, 40 mutants; `--real` or `--db PATH` reads a warehouse), test
  `tests/test_carte_suivie.py`.

## A vœu off the newest map has no zone (2026-12-22)

A formation missing from the Parcoursup map that leads the lists may be closed or renamed. `voeux.evaluate` marks it `hors_carte` (the
map's session) and removes its zone and reliability, in the browser's own reading too; `read_list` counts it apart and adds one warning. Its past
figures stay. `zoneBadgeOf` prints the reason on every page of the list. `python scripts/redteam_hors_carte.py --real`.

## When something fails

A network cut, a refused request or an HTML answer is said in French (`apiAbortErr`, `apiErrorText`), never with the browser's or the
host's sentence. Every page that could not be read carries « Réessayer » (`errBox`). The server has 15 s to start answering and 60 s to
finish, so a slow phone line is waited for. Zones that could not be read are said in the search: no card says « Autre ou non situé »
and a kept zone filter is suspended. `#/carte?q=droit` opens the search on those words. `python scripts/redteam_pannes.py --real`.

## The next campaign's figures first (2026)

The ministry's files end in 2025 (`config.YEARS[-1]`), while Parcoursup already publishes the 2026 jury reports and the « selon mon
profil » block of the fiches. Every rate and zone reads 2026 first and falls back to 2025, each figure with its year.

- **The profile's figure and the zone** (`journey.rates_next`), the order of 2025: the student's own report line (series or
  specialty; for bac général the pair, else the report's « Autres paires » line, `pick_pair`), then the fiche's rate for the student's
  bac, then the report's total for that bac; from 20 candidates on. Without any of them, the 2025 figures apply unchanged.
- **All candidates** (`carte.suivants`): the same ratio as the official rate (candidates ranked high enough / confirmed), computed on
  the report's counts and labelled as an estimate; the official 2025 rate stays beside it. On 2025 the ratio is within one point of
  the official rate for 12,583 reports out of 12,591.
- **Not measured:** the stability of a zone read on 2026 (one campaign only).
- The search layer is stored in the warehouse: a change here needs a data rebuild.
- **Fewer than 20 candidates (audit 12, 26 December 2026):** the all-candidates rate of 2026 was printed bare on tiny cohorts (39932:
  18,2 % on 11 candidates, 81 % officially the year before). `rapports.peu` now sends the count under 20 candidates, and every place that
  prints the rate says « 11 candidats seulement : chiffre fragile » (`suivPeu`; `seo.suivant_peu` on the indexable page). 511 of the
  15,765 formations with a 2026 rate. No rate and no zone changes. Check TS8.

`python scripts/redteam_taux_suivant.py --real`.

## « Ce qui existait avant » on a new formation

A formation new on the newest Parcoursup map has no figure of its own. `avant.py` links it to the older one(s) it follows, on two facts only:
the same establishment and the same printed name, one to one (55 formations on 22 December 2026), or a Licence Portail Santé and the PASS and
L.AS of its university (306 of 333). Its card unfolds their official access rates under their own name and year (`/api/carte/avant?cod=`); the old
page names the new code. Never a rate, a zone or a chance for the new formation. `python scripts/redteam_avant.py --real`.

## A blank session on a shared computer

« Ordinateur partagé » (the box of « Mon profil » or the kit's `#/classe`) opens on an empty session. Data an earlier person left on the
computer are not shown and not erased without a word: `AVANT_KEY` marks them and « Mon profil » asks first, take them back in this tab or erase
them. `python scripts/redteam_partage.py --real --browser` plays two students in a row (PT2, PT3).

## A site that answers but says nothing, and the peak

Step 7 of the plan (22 December 2026; external audit SC-22 and SC-24).

- **The monitor reads the answers.** `scripts/monitor.py` used to accept any 200 from « Mon parcours ». It now fails when no formation is
  positioned, when the formations have no code or no name, and when Mes vœux loses the vœu it was asked about.
- **A production deployment checks itself.** `suptracker-deploiement.yml` asks the public address for the commit it has just deployed
  (`monitor.py --deploiement --expected-commit`, three tries). A release that is not online turns the run red. The four-hourly monitor
  does not compare commits: a merge under way, or a rollback, would open a false alert.
- **The load test asks as the page asks.** `scripts/charge.py` posts the lists in the body, on Mes vœux, « Compléter ma liste », the
  comparator and Plan B. Any answer from 400 up is an error.
- **« Très demandé »: the page asks once more by itself.** Past a few heavy computations at once, the server answers 503 with the wait
  it wants (`api.OCCUPE`). The page waits that long, plus up to two seconds drawn at random, and asks a second time before saying so.
- Red teams: `redteam_pic.py` (PI2), `redteam_solidite.py` (SO6), `redteam_entrepot.py` (ET4), `redteam_pannes.py` (PN1).

## What our GitHub workflows run is pinned

Step 8 of the plan (22 December 2026; external audit P1-Sec).

- Every GitHub action is named by its exact commit, with its version beside it (`actions/checkout@<commit> # v4`). A tag can be moved by
  whoever controls the action; a commit cannot. The commits are the ones our own runs were already using that day.
- Libraries installed by name carry an exact version. `suptracker-versions` still installs the newest ones on purpose: it tries them.
- A value from outside (the mode asked by hand, the request file) reaches a command through the environment, never inside its text.
- To move an action to a newer version, change its commit everywhere at once: the red team refuses two commits for one action.
- Audit 12, lot 6 (26 December 2026). The deployment's tools live in `.github/outils/`: `requirements.txt` (brotli, uv) and
  `package-lock.json` (the Vercel CLI and what it installs), each file by its digest. The step that runs them holds the deployment
  key, so a changed package must not run. To move the CLI, in a pull request: write the version in `package.json`, then
  `npm install --package-lock-only` in that folder. The preview deployment of the pull request tries it.
- The alert issues (site down, data late, browser checks) are looked up among those our own workflow opened
  (`author:app/github-actions`). The repository is public: anyone can open an issue with the same title, and the alert would have gone there.
- Red team `scripts/redteam_epingles.py` (EP1-EP8), `tests/test_epingles.py`.

## The comparator at the peak

Owner, 23 December 2026: « allège aussi le comparateur avant le gel ». It was the first route to refuse visitors in the load test.

- A column of the comparator depends on the formation and its campaign only: nothing of the student, no date. The server keeps it,
  already serialised, until the warehouse changes (`api.COMPARE_GARDE`, 8 MB). A comparison takes one turn for the columns not known
  yet, and none when all are known, so a popular comparison is answered even when every turn is taken.
- Three readers shared with the formation page do less: the residences and restaurants around a place are first cut by latitude, the
  apprenticeship offers by formation are built once per warehouse, and one column probe is remembered.
- The refusals came less from the comparator (4 % of the server's work) than from its three turns on a busy server. It has eight now.
- « Mon parcours » (2 MB) is sent without FastAPI's own walk through its 250,000 fields (`api._direct`). The state of the 2027 map, the
  formations off it and the reports' columns are read once per warehouse (`tables.kept`).
- Measured with `scripts/charge.py --visiteurs 50` on one local process: refused comparisons 12 of 50, then none; « Mon parcours »
  median 15.8 s, then 5.8 s. The other routes hardly move: one process stays saturated, and the site runs several.
- Every answer compared (163 comparisons, 27 « Mon parcours ») is the same, byte for byte, as before the change.
- **A long list (audit 12, 26 December 2026).** The comparator keeps six codes before it resolves any, and its address is bounded like
  every list route (299 characters). Every code of the address was resolved first, about 10 ms each: 300 unknown codes held a worker
  3.7 s, 12,000 more than two minutes. An address over the bound is answered 422 and resolves nothing (CP7).
- Red team `scripts/redteam_comparateur.py` (CP1-CP7), `tests/test_comparateur.py`.

## Open days: dated, checked without a date, not checked (audit SC-18, owner's plan step 9)

A formation without an open day was said « pas encore annoncé », and its fiche « ni par l'Onisep ni sur le site de l'établissement », even
when SupCompass had never been able to read that site (timeout, refusal, no address). Three states now, by one rule: `site_lu` is true when
the site of the formation's OWN establishment was read once (`jpo_site`, status ok; its university's site does not count). The fiche, « ma
liste » and the open-days page say « no date » only then; else « SupCompass n'a pas pu vérifier le site de l'établissement ». On
23 December 2026: 23,330 formations, 13,577 dated, 5,715 checked without a date, 4,038 not checked. The open-days page reads its counts from
the agenda stored at build (`n_lu_sans_date`); an older agenda claims nothing. `python scripts/redteam_jpo_etats.py --real`.

## The stability of a zone read on « Autres » (audit SC-08, owner's plan step 11)

How often a zone was confirmed the next year is measured apart for a pair with its own line and for the « Autres » line. Every measured
« Autres » case mixed the two: a pair named one year and inside « Autres » the other (two populations). Those transitions are left out, and
the right case, « Autres » in both reports, is now measured once per formation (`calibration.HORS_LISTE`). On 23 December 2026: ambitieux
82.9 % on 193 cases (was 92.9 % on 70), sécurité 70.2 % on 94 (was 90.9 % on 22). `python scripts/redteam_zone_paire.py --real` (ZP5).

## Keyboard, screen reader, paper (audit 9, owner's plan step 10)

After adding, removing or comparing a formation, the focus returns to the same button (else to the list's heading) and the change is said
(« Formation ajoutée à votre liste de vœux : 4 formations »); a late answer on the search page keeps it too. A tile of « L'essentiel »
moves the focus with the page. Each tab bar is one Tab stop, with the arrows, Home and End. Every line or stacked chart has « Voir les
chiffres », a folded table of the values it draws. Repeated buttons carry the formation's name; the comparator has row headers. On paper
the tiles and the zone print and the comparator is no longer cut. `python scripts/redteam_acces.py`. No real screen reader was tried yet.

## The zone filter in eight boxes (owner, 2026-12-24)

The search map's « Autre ou non situé » mixed cases that share nothing: for a student with SES and HGGSP and a mention assez bien, 12,865
formations, of which 9,394 apprenticeship offers and 1,759 formations new on the 2027 map. It also hid « Hors-profil », which is a reading,
the hardest one. And a sécurité that is not solid was in no box at all. Every formation is now in exactly one of eight (`carteSorte`):

- « Vœu de sécurité » (solid ones only), « Sécurité à confirmer », « Vœu cible », « Vœu ambitieux »;
- « Hors-profil »: under 2 % of the admits had the student's mention or a lower one;
- « Rare pour votre bac »: too few candidates or admits of the bac to give a zone, or no proposal to that bac (the cards marked
  « Indéterminé » or « Non ouvert à votre série »);
- « En apprentissage »: the ministry publishes no figure;
- « Nouvelle ou sans chiffres publiés »: new on the map, or a figure missing (84 formations for a bac général, 8 techno, 4 pro).

No zone changes: only the filter, the legend and the words read by a screen reader on the map. The map keeps one grey ring for the last four.
The server says which few « Indéterminé » lack a published figure (`sans_chiffres` in `/api/carte/zones`). A filter kept from before ticks
the four boxes that replace it. `python scripts/redteam_filtre_zone.py` (FS1-FS5).

## The fiches of the newest map are read, even while it is held (2026-12-24)

The 2027 map guard keeps `core.cartographie` at 2026 until 80 % of the known formations are found again. The fiche harvests read their list
there, so 1,573 formations of the 2027 map, 334 « Licence Portail Santé » among them, were never asked for: no open day read on their fiche,
and no jury weight for the filter « Ce que regarde le jury ». `rapports_live.newest_map` reads the newest session (`core.carto_nouvelle`)
for the reports, the grids and the profile figures. The same map says which formations Parcoursup still offers: a formation off it whose
fiche is gone is « hors campagne », not an unread fiche. Of the 3,132 the freshness check counted (12.1 %, limit 10 %), 246 are on the 2027
map. The limit does not change. `python scripts/redteam_grilles.py` (GR5, held map).

## A place named in the search words (24 December 2026)

A first search starts from the profile's town or académie. That place stayed when the student named another one: « infirmière Bordeaux »
from the académie de Lille gave 0 result. Now a place the **page** chose gives way to the place the words name (owner, 2026-12-24):

- a town with other words (« BUT GEA Villeurbanne ») becomes the place, with its circle, as it already did for the home town;
- a town alone (« Toulouse ») or a région (« BUT GEA Bretagne ») is searched in the whole of France, by its words.

A search that names no place keeps the page's place, and a place the **student** typed is never replaced. Red team
`scripts/redteam_lieu_nomme.py` (LN1-LN4): the page's own `doSearch` runs in Node, 8 seeded bugs caught.

## A « sécurité solide » starts at 80 % (24 December 2026)

A rate just above the 70 % threshold is a poor safety: between 70 and 80 %, about one published rate in two was back under 70 % at the next
campaign. A sécurité is now « solide » from 80 % (owner, 2026-12-24). Under it the zone stays « sécurité », with a « moyenne » reliability:
not counted by the alert, nor proposed by « Compléter ma liste ». A bac techno or pro still needs its own line and at least 70 % the campaign before.

- **Method:** `docs/methode-securite-solide.md` (question, data, rejected rule, out-of-sample test, limits, criterion written before the 2027 data).
- **Effect:** 16 to 22 % fewer solid sécurités for the bac général profiles measured, 24 to 30 % for the techno ones, 40 % for one bac pro.
- **Where:** `journey.ZONE_RULES["solide_access"]`, applied in `stage2`; the page's twin in `lire` and « Pourquoi cette zone ? ».
  Red team `scripts/redteam_solide80.py`.

## A word typed in a list of « Mon profil » is one answer (24 December 2026)

Audit 10 found that typing « Paris » in the closed list of académies stored Reims, silently, and « Phys » stored HGGSP: the form was
redrawn at the first letter, the list was a new one, and the browser started its search again. Now each letter's answer is kept at
once, but the page is redrawn only when the word is over (`PF_TYPING`, 1.1 s, longer than the browser's own pause between two letters),
or when the student leaves the list. The arrows, a tap and an opened list still act at once. The focus returns to the control it was on,
« En savoir plus » included. The other lists of the site do not redraw themselves and were not affected (checked on four pages).

Red team: `scripts/redteam_saisie.py` (SA4 types in Chromium; 16 seeded bugs, 8 of them in the browser). Not tested: Firefox and Safari.

## A formation new on the 2027 map has a page and joins « Mes vœux » (24 December 2026)

Audit 10: 1,760 initial formations of the 2027 map (337 Licences Portail Santé, 136 teaching licences...) could be found, but had no page
and could not join the list. They now have both (`suptracker/nouvelle.py`). The page (`#/f/<code>`) carries what Parcoursup already
publishes: the jury's criteria, open days, reserved places, and the formation it replaces with its past figures.

Many are not new to Parcoursup: 836 were already on the 2026 map and more than 600 publish 2026 figures per bac. The site used to say
« aucun chiffre d'admission n'est encore publié », which was untrue for them. It now says that the formation is not in the ministry's 2025
figures, and quotes the 2026 figure of the fiche or of the report, with its year.

A new formation has **no zone**: it is counted apart, never among the safeties, and « Mes vœux » says so. It cannot join the comparator
(four campaigns side by side) nor start a Plan B. Its public address answers, but asks search engines not to index it yet.

Red team: `python scripts/redteam_nouvelle.py --real --browser` (14 seeded bugs).

## « Je ne sais pas quoi faire » and the job pages know the two new licences (24 December 2026)

Audit 10: ticking « Ma vocation est de soigner » named nursing, then engineering prépas. The 38 jobs whose studies started by a PASS or an
L.AS had lost every diploma when those left the map. The **Licence Portail Santé** is now a family of `#/interets` like any other: it comes
first for « soigner » (23 of its jobs).

« Professeur des écoles » said « pas de voie Parcoursup », while its own Onisep text names the licence opened in 2026. A job whose Onisep
access text names the **licence professorat des écoles** now starts by it (`parcours.servies`, one job today), with the count of the newest
map (136: 135 the search lists as licences, and one selective French-German double degree). No word of ours decides it: a text that only speaks of the « professorat des écoles » opens nothing.

The search reads « professeur des écoles », « prof des écoles » and « instituteur » as that licence (`search.PHRASES`).

Red teams: `redteam_carte_suivie.py` (CV11), `redteam_interets.py` (IN1), `redteam_metier_page.py` (MP3).


## One all-candidates access rate on every page (24 December 2026)

Audit 10: the DEUST of Amiens read 26.7 % (2026) on its card and 67 % (2025) on the sheet handed to the teacher. 11,400 formations of the
map have a 2026 rate, and 1,700 of them moved by 20 points or more. « Mes vœux », the one-page list, the shared list, « Compléter ma
liste », the two adult tables and the comparator now read the same figure as the card: the 2026 rate first, the
ministry's 2025 rate under it, both dated. The 2026 rate reads « 2026 », without « estimation » (owner, 24 December 2026): on 300
formations drawn at random, the counts printed on the live Parcoursup fiche give our rate for all the 292 that print them (290 to the
tenth, two within 0.1 point; the seven others were withdrawn from Parcoursup, one prints no count). The same division gives the ministry's
own 2025 rate within a point for 99.9 % of 12,591 formations. A sentence under each table says that the counts are Parcoursup's and the
division ours. The per-bac figures of the report keep their label. The 292 fiches are kept in `data/fiches/verification_2026.csv` and
compared again at every run (`redteam_taux_suivant.py`, TS6).
One function draws the cell (`tauxTousCell`), under one name (« Taux d'accès, tous candidats »).

The comparator also says when a formation is off the newest Parcoursup map (« sans doute fermée ou renommée »), as « Mes vœux » does.
Its chart and its rank keep the ministry's campaigns only. The lists of the job pages keep the official rate, named so.

Red team: `python scripts/redteam_memes_chiffres.py --real --browser` (13 seeded bugs).

## « Sécurité solide »: five admits, two campaigns, two vœux (24 December 2026)

Audit 10 and the study of the zones: almost no bac pro could ever have a solid safety, and the site then blamed the list. The zones do
not change. A sécurité is solid when its rate reaches 80 %, on at least **5** admits of the student's bac (10 before). A bac général is
now also asked for the previous campaign: held back when the fiche published its rate under 70 % (`journey.prev_route`), and then no
stability figure is given to it (`calibration.persistence_key`). On a phone, « Compléter ma liste » says each figure in fewer words.

« Mes vœux » says two more things. With one solid safety alone, aim for two (`une_seule_securite`). For a techno or pro list whose rate
is high, confirmed by the previous campaign, but whose bac has too few published figures, it says our figures are missing, never that
the list is at fault (`vxPeuPublie`).

Method and measures: `docs/methode-securite-solide.md`, section 4 bis. Red team: `python scripts/redteam_solide80.py` (SO8 to SO10).

## A shared computer never hands the previous list over (24 December 2026)

Audit 10: in « Ordinateur partagé », the next student got the previous one's list in one click (« Ce sont les miennes »), or by opening
`#/classe` again in a tab left open. Now only the tab where the box was ticked over its own data may take them back. `#/classe` always
starts a blank session: it erases what the tab still holds, loads the page again and says so. It leaves no entry in the history, so
« Back » never erases a student's work.

Data written before the mode, outside it, are erased with one button. Their owner, on a personal computer, leaves the mode to find them
(a folded answer). Limit: the site cannot tell a personal computer from a school one, so a student who says « C'est mon ordinateur » on
a school computer still reads data left there outside the mode, as anyone opening the site would. The kit tells teachers to erase.

Red team: `python scripts/redteam_partage.py --real --browser` (PT2, PT3).

## What the student gives stays theirs: three small leaks closed (24 December 2026, audit 10)

- **The town cannot be guessed any more.** The search page asked the figures of the cards in the order of distance: the first codes, in the
  address of the request, were the formations of the student's town. They are now asked by number, and in the body of the request, like
  the words of a search (they may hold a name). Neither is left in the host's list of addresses beside the IP.
- **Typed searches are erased every day**, even when nobody opens the statistics: the monitoring call, every four hours, does it.
- **The sentences say what happens.** « Accompagner » said that no personal data reached the server; the profile and the list are read to
  answer, and never kept. The shared link says when apprenticeship vœux are not in it. The one-page sheet no longer prints the académie.

Red team: `python scripts/redteam_prive.py --real` (PV9).

## A failure is told as a failure (24 December 2026, audit 10)

- **A part of a page that could not be read** (the zone and Plan B on a formation page, « Avant de confirmer », the list's open days) says
  so, with « Réessayer » for that part alone. The tiles say « indisponible pour le moment », never « non publié pour votre profil ».
- **A browser that refuses to store** (private window, locked school computer): one message, above the phone's tab bar. A refused vœu is
  never told as added, a refused profile never as « enregistré ».
- **A damaged comparator list** no longer stops every page: it is cleaned like the list of vœux.
- **Two tabs**: a list or a profile changed in one tab is read at once in the other. A page being typed in is never drawn again.

Red team: `python scripts/redteam_pannes.py --real` (PN5, PN6).

## The search page with a keyboard, a screen reader and a slow phone (24 December 2026, audit 10)

- **The zones of a student who gave an average** arrive with the ingredients of all 14,000 formations. They now travel as one list per
  figure instead of one object per formation: about 240 KB compressed instead of 440. The page rebuilds the same objects. VT6 measures
  this student too (budget unchanged: 11 s); before, it only measured a student without an average. A server that
  has not read this profile yet takes about 4 s: the page now tells it to start at once (`lecture=prete`, an empty answer), while the list
  downloads; the zones still come after the list, which is never slowed down (measured too, 9 s).
  That empty answer is kept five minutes at most (`cache.AMORCE`): kept a day, it could outlive the zones and stop telling the server.
- **A tap on « Ajouter à mes vœux », « Comparer » or « Suivantes »** redraws the cards alone. It filtered, sorted and drew the whole map again.
- **The keyboard stays where the student is**: on the box just ticked, on the menu when the zones arrive late, on the count after a search or
  a new page, and on the screen after « Retirer ».
  A menu that is open stays open when the panel is drawn again, even before the browser has said « toggle »: on a slow machine it
  closed by itself (found by CK3 on GitHub, PR 320).
- **A screen reader hears the new count** after a filter, an order or a type, and « Page 2 : formations 41 à 80 sur … ».
- **Help buttons** are named « i : explication »; their text is their description. A heading was read with up to 1,053 characters of method.

Red teams: `python scripts/redteam_carte_clavier.py --real --browser` (CK1-CK4), `python scripts/redteam_vitesse.py --real --browser` (VT6, VT14).

## What SupCompass adds, and which years it holds (24 December 2026, audit 10)

- **The home** says what the site adds to Parcoursup: years of history, the whole list read for the profile, a Plan B, what graduates become.
- **The years**: « 2022–2025, et ceux de 2026 quand les fiches les publient ». The newer campaign is read from the warehouse
  (`profil_officiel.recente`), never typed: the sentence goes away the day the ministry's files catch up.
- **Three sites, three uses**, for parents, teachers and the class: MonProjetSup (Avenir(s), Onisep) to find ideas, SupCompass to read a list
  again, Parcoursup to apply.
- **After « Profil enregistré »** the next step is « Où je me situe » (the bare search list opened on names starting with a digit).
- **`/calendrier`** prints the official dates, only those every version of the ministry's document agrees on, with its link.

Red team: `python scripts/redteam_apport.py` (AP1-AP6).

## No student left stuck (24 December 2026, audit 10)

- **IFSI**: the formation's page and « Avant de confirmer » quote two official sentences: the self-positioning test is compulsory to confirm a
  vœu, and the vœux are limited to 5 by type. Read from the stored Parcoursup pages (`aides.r_ifsi_test`, `r_ifsi_max`); a page that
  changes prints nothing.
- **Scholarship**: `#/calendrier` prints the window of the request (`dseDemande`, as on the cost card) with the official links.
- **« Compléter ma liste » finds nothing near**: one button opens the search on « Vœu de sécurité » and « Sécurité à confirmer », within 50 km of
  the student's town, else in the académie. It names no school.
- **No result**: the search offers the same words in the whole country (with their count), the jobs, and « Je ne sais pas quoi faire ».
- **« je ne sais pas quoi faire »** typed in the search opens that page.
- **The student's town or académie** comes back at the next search, after a town typed in the words had replaced it.
- **Without a word or a town**, the paid private schools come after the others, and the order sentence says so. They all stay in the list.

Red team: `python scripts/redteam_bloque.py` (BL1-BL9).

## Figures better explained (24 December 2026, audit 10)

- **A diploma made for one profession** (orthophoniste, ergothérapeute: 17 professions, `METIERS_DIPLOME`) has no Robustesse 2035 level of its own. The scale of the formations counts
  the diversity of the jobs, so such a diploma read « Plus exposée » beside a job « robuste ». The page shows the job's level instead
  (`robustesse_formation.metier_seul`). The stored scores and the ranking do not move; the search filter lists it under « Pas de niveau ».
  Onisep listing one job is not enough: it lists « écrivain » alone for the licences of languages, which keep the formation's level.
- **« Emploi stable »** is worked out from the rates InserSup publishes (share in salaried work, stable share among them, self-employed): said as
  computed, no longer « publié ». InserSup counts who works abroad among the leavers without
  a job in France; the Céreq survey (level D) counts their job; a prépa (level E) is computed from InserSup's rates: each figure says its own rule (`obsAbroad`).
- **The method page** says that the zones read the 2026 rate first, else the ministry's 2025 one (`journey.rates_next`).
- **A re-coded licence** (« Licence - Histoire » became « Licence - Histoire - Histoire ») lists, under « Ce qui existait avant », the licences of
  the same mention at the same establishment that left the map, with their own rates (`avant.py`, genre `mention`): 146 on 24 December.

Red team: `python scripts/redteam_explique.py` (EX1-EX6). The lists' levels are precomputed: a warehouse build carries them.

## Hold in January (24 December 2026, audit 10)

- **A statistics store that hangs** no longer slows the pages. Counts are sent by the pages' own 40 threads: at most 8 at once, and after 3
  failures in a row none for 60 seconds, then one trial (`analytics.UpstashStore._compte`). The dashboard and the monitor still ask the store.
- **It is said**: `/api/sante/vitesse` answers `magasin: injoignable`, and the monitor's « statistics and contact store » turns red.
- **Errors met by visitors** turn the monitor red when they are three times more frequent per page seen than the week before, from 20 in two
  days (`_erreurs`: yes or no, never a count). The site's own « très demandé, réessayez » (503 with Retry-After) is counted apart, and
  turns the monitor red above 3 answers per 100 pages seen, from 20 in two days, or from 30 within one hour (`occ:HH`, one more field of the same
  command: nothing more is billed): an hour of crowd used to drown in two days of pages.
- **A new failure is named** (audit 12, lot 2): `/api/sante/vitesse` lists under `nouvelles` the failures met at least 3 times in two days and
  new (or ten times more frequent than the week before), as « type in module.function, route template » (`analytics.signature_erreur`): never a message, an address or a
  count. The monitor's « new server error » puts them in the issue (JA12).
- **« Mes vœux » and « Plan B »** run under one bound (`VOEUX_GARDE`: 12 at once, 5 waiting), and DuckDB's memory limit answers « très demandé »
  on every route. Measured on one processor, 30 students at once: up to 15 errors (500) before, none after; those turned away are served by the
  page's own second request.
- **« Compléter ma liste » and « Où je me situe »** run under one bound (`LISTE_GARDE`: 2 at once, 6 waiting; six at once answered
  after the page's 15 s for the same number of answers a minute). Nothing of a student is kept.
- **A full memory is never an older warehouse**: the reads that fall back on `except Exception` first let `duckdb.OutOfMemoryException`
  through (JA11 reads every serving module; `search.py`, whose stored index is keyed on the file, changes with a data build). Before,
  a formation page could be answered with parts missing and kept a day by the CDN. A page opened by its address gets a readable 503.
- **The statistics store** is asked twice before the alarm, and a refusal inside a 200 is an error. Made-up codes are never kept in memory.
- **The cards' figures** are kept per formation for one coarse profile (`_chiffres_body`, 18 MB): a list computes only what is missing.
- **One read for all the cards**: the base was asked 7 times per card; now a few times per list (`rapports.for_formations`,
  `doublettes.series_many`, `semblables.pooled`). 40 cards: 0.25 s instead of 2.5 s measured here, the same answers.
- **The load test** also asks the map's zones and the figures of 40 cards.
- **The runbook** (`docs/incident.md`) covers a blocked Vercel account (402), the paid plan, the pause of the deployments after a rollback, and
  four things to check before 18 January.

Red team: `python scripts/redteam_janvier.py` (JA1-JA11).

## Publish more safely (24 December 2026, audit 10)

- **Checked before it is online**: a production version is deployed without the site's address (`vercel deploy --prod --skip-domain`), checked
  on its own address (`scripts/apercu.py`, three tries), then put online (`scripts/deploiement.py promouvoir`). A version that fails stays aside: the site keeps
  the previous one, and the issue « Mise en ligne en échec » is opened. A version whose address cannot be read (key missing) stays aside too,
  except on a run started by hand. A refused version is never « the previous deployment »
  (`deploiement.precedent`), so the next run deploys again.
- **The same tools everywhere**: `requirements-pipeline.lock` holds one version and the SHA-256 of every package the data build and the tests
  install (`pip install --require-hashes`). Made from `requirements-pipeline.txt`; its first lines say how to refresh it.
- **The key stays out of reach**: the warehouse build checks out without keeping the key that writes to the repository; only the commit step
  has it (`GIT_PUSH_TOKEN`, read by `git_push_retry.sh`). The deployment tools are installed in a step without a secret.

- **Put online by the API**, not by `vercel promote` (25 December 2026): that command also asks who the user is, and the key limited to this
  project is nobody (« User not found », first run). `deploiement.py promouvoir` reads the version back (this commit, ready, built for
  production), moves the address, and follows the move; the check of the live site then decides.

Red team: `python scripts/redteam_publier.py` (PU1-PU9).

## What « nouvelle » means (25 December 2026)

The owner found existing CPES called « nouvelle » (ENS de Lyon, Montpellier). The site called « nouvelle » every formation of the 2027 map
absent from the ministry's 2025 figures: 1,762, of which 837 were already on an earlier Parcoursup map.

- **How a formation came to the map** (`carte_suivie.arrivees`): the build keeps, for each code of the newest map, the first session whose map
  listed it (`core.carto_origine`, from the official file, every session since 2020). « Nouvelle »: the newest map is the first (885).
  « Ouverte en 2026 »: a session after the ministry's (736). « Sans chiffres 2025 »: already listed before, never in the ministry's 2025 figures
  (32). « Nouveau code »: the same name in the same establishment as a formation that left the map (55, `avant.py`).
- **Two numbers, one formation** (`carte_suivie.lieux`, 54; owner: « je souhaite que les fiches fusionnent »): a CPES taught at the ENS and at the lycée du Parc has two codes on the map
  and one page on Parcoursup (the second code's page answers « Erreur 404 »). It has no line of its own: its formation says « avec Lycée du
  Parc, aussi à Lyon 6e » on its card and its page, and the search finds it by both. The rule asks two things at once: no page read, and one
  formation of the same Parcoursup group (`gti`), school and title that has one. So a page missed by the harvest hides nothing.
- **Never two different formations**: the full title, parcours included, must be the same word for word. Montpellier's three CPES (économie,
  sciences de la matière, sciences de la vie) stay three, the two of the ENS de Lyon (sciences, économie et société) two. On the official file the 54 pairs differ only by number, link and place.
- **The other number opens the formation itself**: page, search, Mes vœux, comparator, shared list and draft (`fusion` in the page, from
  `/api/meta`), API, Plan B, projet; `/formation/<other>` answers 301. The page prints « n° Parcoursup 36722 et 36775 ».
- **The 2026 rate** of the formations that publish one is on their card, from 20 candidates on; still no zone.
- **Found from each campus**: the map's own names (« emlyon », « Sciences Po Reims »), the partner, the other towns, and the place filter, the
  distance and the pins of every campus (`lieux.points`); a circle counts the formation once.
- **« Lycée du Parc » no longer finds « Parcours : … »**: « parc » is a whole word (2,690 results before, 36 now), and « parcours », which heads one
  option in six, is a boost, never asked beside another word.
- A warehouse built before this table shows the badge « nouvelle » as before.

Red team: `python scripts/redteam_arrivee.py --real` (AR1-AR6, 35 seeded bugs).

Red team: `python scripts/redteam_arrivee.py --real` (AR1-AR6, 30 seeded bugs).

Red team: `python scripts/redteam_publier.py` (PU1-PU8).

## No sécurité on last year's news (25 December 2026, audit 11)

The zone reads the newest figure of the student's profile. Three cases still showed a « vœu de sécurité » that the 2026 figures deny:
- **A fiche with 0 or 1 proposal was skipped**, because it prints counts and no rate (« Aucun candidat sur 83 »): the zone fell back on
  2025. It is now read by the fiche's own formula, and said in words (« aucune proposition », « une seule proposition »), never as a rate
  of ours. 991 such figures over at least 20 candidates (63 bac général, 345 techno, 583 pro).
- **No 2026 figure for the profile, but a 2026 rate for all candidates under 70 %**: a 2025 sécurité is withdrawn and the zone reads that
  rate (`journey.zone_rate`, source `tous`); the tile, the search card, Plan B and « Pourquoi cette zone ? » say so. The rule never
  raises a zone (it takes a sécurité away, or lowers a cible whose new rate is under 30 %). Why not read the all-candidates rate everywhere: on the 22,722 bac figures known both years, a 2025 sécurité is
  false in 2026 (under 70 %) in 23 % (bac général), 32 % (techno) and 32 % (pro) of cases; with the rule, 1 %, 7 % and 8 %. Reading it
  everywhere would have doubled the zones that are too good for the small bac pro groups. About 670 sécurités fall for a sample of three profiles.
- **A formation off the newest map** still had a zone on its own page and in Plan B: it has none now (`status: hors_carte`), as in Mes vœux.
  Since 27 December 2026 the warehouse's own flag alone says what an apprenticeship is there too: the licence 42866, whose label only holds the
  word « apprentissages », has left the lists.

Red team: `python scripts/redteam_taux_suivant.py --real` (TS1, TS2, TS7, mutants).

### The cap on candidates from another sector, beside the zone (25 December 2026, audit 11)

Some fiches cap the share of candidates called from outside the formation's sector or académie. It was on the formation page
only: a student of Lille read « Vœu de sécurité, fiabilité forte » on a Paris licence that keeps 95 % of its calls for its own sector.

- **Which caps count** (`quotas.plafonds`): the printed maximum, when it is **under 50 %** and the newest all-candidates rate is
  under 100 % (everyone called: no cap was felt). Measured outside Île-de-France on formations with 20 néo-bacheliers admitted or
  more: under 50 %, the admits from another académie come within a fifth of the cap in 78 % of the formations; at 50 %, in 18 %.
- **Who is concerned** (`quotas.ailleurs`): the student's académie is known and is not the formation's. Paris, Créteil and Versailles
  count as one. A lycée abroad has no sector: nothing is said.
- **What changes**: never the category. A « sécurité » is no longer solid (Mes vœux, « Compléter », Plan B and the search filter follow), and
  the reliability is « moyenne » at best. The cap is written beside the zone, with its figure, and in « Pourquoi cette zone ? ».
  Without an académie in the profile, « Pourquoi cette zone ? » alone says the cap exists and how to know if it matters.
- **What it cannot say**: the fiche does not publish the rate of the candidates from another sector, so none is given.
- The search page sends no académie with the zones: the map carries the cap and the page compares.

Red team: `scripts/redteam_secteur.py` (SE1-SE6), `tests/test_secteur.py`.

### « Je ne sais pas quoi faire »: no job left without its diploma (25 December 2026, audit 11)

The page named a diploma only when three jobs of the selection start there, and ignored the routes of the jobs that need no studies
after the bac. « Je veux m'occuper d'enfants » never named the éducateur de jeunes enfants; « Je veux travailler de mes mains » named no BTS.

- **« Les diplômes des autres métiers de votre sélection »** (`precis`): when none of a job's diplomas is in the first list, they are shown
  under it, in the same order rule (most ticked interests, then the smoothed share). The first list keeps its rule.
- **« Des métiers sans études obligatoires après le bac »** (`apres`): the open routes of those jobs' own pages, to go further. They have their own
  counts and are never mixed with the jobs that start by a Parcoursup diploma. The block comes first when under a quarter of
  the selection starts by one, and for a bac professionnel profile.
- The « peu » sentence says how many jobs start by a Parcoursup diploma and how the others are learnt.
- MonProjetSup, the public service, is named and linked at the top of the page.

Red team: `scripts/redteam_interets.py` (IN1, IN2, IN8 re-derive both lists; mutants added).

### « Compléter ma liste » reads the new formations, and opens on close fields (25 December 2026, audit 11)

- **A formation new on the 2027 map** was skipped by « Compléter ma liste » without a word. It now reads the published filière its name joins
  (`nouvelle.filiere`: the filière published under the very name, else the one that holds more than half of the same diploma and mention group; a LPS reads the licence it is built
  on): 1,373 of 1,708. For the others the card says that no past filière compares. A new formation still has no zone and no figure.
- **« Voir les vœux de sécurité à moins de 50 km »** opens the search in a fifth order, « Proche de vos vœux »: the filières of the list, then
  the ones that lead to the same jobs on Onisep's sheets (a job many filières lead to counts less, `filieresProches`), then the others; the
  solid sécurités first in each. The order is written, and a list with nothing close says so. The list's codes stay in the browser. The
  paid private schools follow the card's own box (left out by default, counted, one button to show them).
- **The pooled line** of a report (« Autres paires de spécialités ») is titled « Paires peu fréquentes, dont la vôtre », no longer « Vos deux spécialités ».
- **« Où je me situe »** lists the student's own académie first, then by distance to their town (by name without one), and says it.

Red team: `scripts/redteam_completer.py` (CM1-CM7).

### The comparator, two formations side by side on a phone (25 December 2026, audit 11)

- **« Votre zone » and « Pour votre profil »** are the first two rows, read by the functions of « Mes vœux » (`cmpMoi`, `/api/voeux`): the same zone,
  the same figure. Without a profile one line asks for it; outside terminale there is no zone, as everywhere.
- **Two columns fit from 360 px**: the badges wrap and the label column is narrower. One badge on a single line made each column 216 px wide.
- The counts (vœux, classés, proposés, shares of women…) wait behind « Voir les autres chiffres »; none was removed.
- An open « i » is no longer covered by the next label. On the map, Enter and Space open a pin or a group of pins, as a tap does.

Red team: `scripts/redteam_comparer_moi.py` (CX1-CX5, the browser part nightly).

### Sentences that were false, rules that were missing (25 December 2026, audit 11)

- **The Licence Portail Santé in five rules**, each quoted word for word from Parcoursup's page of 10 December 2026 (stored in `data/sources`)
  and linked: on the 337 new LPS pages, and folded under the health searches.
- **148 job pages** said « hors de Parcoursup » above a list of Parcoursup formations. The sentence now appears only when no diploma named has a
  direct route.
- **Licence success of the bacs techno and pro** (17,6 % and 6,4 %, cohort 2017, SIES, already in `core.poursuite_national`): one quoted line on the
  formation page under a sécurité in licence, in « Mes vœux » and on the printed page. No zone reads it.
- **The class kit** lasts 45 minutes, plus 5 in option, and still erases the computer last. It has a way for the student without an idea, and the
  list of an invented student to project. The student sheet prints on one page (it was two).
- « 10 vœux et sous-vœux » (the sous-vœux are not counted), « 10 au maximum » for a list that holds 30, and « Presque tous les métiers » are gone.
- Red team: `scripts/redteam_textes11.py` (TX1-TX6, `--real`), `tests/test_textes11.py`.

## Shared computer, anonymous count, removed contacts, server (audit 11, PR 7)

- **Class entry.** A tab opened by `#/classe` says that earlier data exist and offers to erase them, never to take them back: « C'est mon
  ordinateur » stays on the box of « Mon profil » only.
- **Shared list on a shared computer.** `#/liste/<codes>/<profile>` becomes `#/liste` once read; the list stays in the page's memory for
  « Précédent », one per history entry (two lists opened in the same tab stay apart), and goes with « tout effacer ». The pages now say that the browser's history keeps the addresses opened, and advise a private window.
- **The count is anonymous, for everyone.** `/confidentialite` says it first: no search for who you are, and after two days at most only
  totals per day remain. No box to refuse it (owner, 20 then 26 December 2026); Do Not Track and Global Privacy Control are still obeyed.
- **Server.** A body is read up to its limit and no further (`_lu`), an unreadable `Content-Length` is no longer an error 500; ten wrong tokens
  by one address in a quarter of an hour then a wait (`_owner`, in memory only); « Bearer » required; the store's address must be https.
  The tests' workflow only reads the repository, and a pull request still reads no secret.
- Red team `scripts/redteam_refus11.py` (RE1-RE7, 22 mutants).

### Retrait de coordonnées

A person may ask for the removal of their address or number (`/contact`). The repository is public: the contact is never written in it.

1. Once, for the first removal: create the repository secret `SUPTRACKER_RETIRES_CLE` (GitHub, Settings, Secrets and variables, Actions), a random
   text of at least 32 characters. Keep a copy: with another key the digests already written no longer match.
2. On a computer that has the key: `SUPTRACKER_RETIRES_CLE=… python -m suptracker.coordonnees`, then type the contact and Enter. Put the
   `h:…` it prints in `coordonnees.RETIRES`, and one line below with the date.
3. Run the data build. It masks the contact in what the site serves, then stops (`redteam_public.py --only PB1`) if a kept file under `data/`
   still holds it: harvest that file again, or mask it there. The site keeps its previous data until then.
4. The repository's history keeps the older files. Removing them from it is a separate decision of the owner.

Removals: none so far.

## What a search engine reads (audit 11, PR 8)

- **Titles.** `seo.titre_debut`: the formation as a student types it (« BUT Informatique », « PASS », « L.AS Portail Droit »), its town, then
  the newest year whose all-candidates rate the page shows. The establishment, the option, then the Parcoursup number are added only when
  another formation of the town would have the same title (`titre_niveau`): no two titles alike, median 99 characters instead of 132.
  The heading holds the formation and the establishment.
- **2026.** The indexable page quotes the 2026 rate beside the official 2025 one, and the 2026 fiche's rates per bac, from the app's own
  functions (`rapports.taux_suivants`, `profil_officiel.suivante`). 0 or 1 proposal is said in words, no rate.
- **Withdrawn and new formations.** A formation off the newest map is served with « absente de la carte Parcoursup » and `noindex`. The new ones
  (1,708 in 2027) are indexed, in the sitemap, with links to their neighbours of the same diploma.
- **`/lps`** (`lps.py`): the 337 Licences Portail Santé by académie, with Parcoursup's five rules word for word, no rate. The PASS and L.AS pages
  link to it.
- **In the app**, the title of the page a search engine opened stays until the student moves (`a11yAfterRoute`).
- **Google Search Console.** The owner's proof file answers at the root (`/google5a62cea0cce6a333.html`, `api.GOOGLE_PREUVE`), byte for byte;
  removing it ends the declaration. Then submit `/sitemap.xml` there.
- Red team `scripts/redteam_google11.py` (GO1-GO9, 23 mutants, `--real`, `--browser`), `tests/test_google11.py`.

## Harvests that cannot write in the repository (audit 11, PR 9)

Nine workflows open files from outside (Parcoursup reports, establishments' sites, official pages, exports). A booby-trapped PDF or a
compromised package could have used the key their job held to change the site's code.

- **Two jobs.** The one that reads has `contents: read`, keeps no key (`persist-credentials: false`) and installs its packages from
  `requirements-pipeline.lock`, digests checked. It leaves its files in one archive (the run's artifact `moisson`, 7 days). The job
  « ecrire » installs nothing, opens no outside file, and commits.
- **`scripts/moisson.py`** passes the files. `deballer` takes the archive as hostile and refuses it whole, nothing written: a path outside the
  folders of that workflow, a hidden name, a kind of file no harvest writes, a link, a size GitHub refuses, a wrong digest, or a file
  another run changed on the branch meanwhile. A harvest that writes a new kind of file adds it to `SUFFIXES`.
- **`suptracker-rapports`** calls `suptracker-lecture.yml` (the two jobs) for each reading: five live parts of 30 minutes, then the grids, then
  the profile block. A failed or stopped part loses only its own reading.
- What stays possible: a hostile file can still falsify the data of its own folder. The build's gate (`data_gate.py`) and the red teams read them.
  And `suptracker-data.yml`, the build, still installs packages, handles the ministry's files and pushes in one job: it is not split yet.
- Red team `scripts/redteam_moisson.py` (MO1-MO6, 19 mutants), `tests/test_moisson.py`.

## The first screen comes sooner (audit 11, PR 10)

- **Mes vœux waits for no badge.** The list was held until the badges' file came (138 KB, every formation in France: 0.9 s more, 15 s when
  that request hung). Each row now keeps an empty mark, and `recoFill` completes the marks and the jobs' card when the file arrives.
- **« Chargement… » instead of the home.** The server cannot see what follows « # », so every link inside the app first showed the home.
  `static/entree.js` runs before the first paint and hides it; without `app.js`, it says so and links to the home.
- **Lighter copies.** The brotli copies written at deploy leave out the full-line comments: `app.js` 289 → 225 KB, `style.css` 28 → 18 KB. The
  repository keeps them. A line inside a text is never taken for a comment (Node reads a trapped version first); on a doubt the whole file is sent.
- The profile bar no longer touches the edge of a phone.
- Red team `scripts/redteam_vite11.py` (VI1-VI5, 18 mutants), `tests/test_vite11.py`.

## An official rate the ministry's own counts contradict (26 December 2026)

- **What the data says.** The access rate is the share of the main phase's candidates ranked high enough for a proposal, so it cannot be
  under the share who received one. For a few formations it is: 20283 (Decazeville, 2025) publishes 12 %, and its 8 candidates all received a
  proposal. More than 10 points too low: 0 formations in 2022, 22 in 2023, 19 in 2024, 12 of 14,237 in 2025. Likely cause, not confirmed by
  the ministry: the rate reads the last rank of one calling group when there are several.
- **What the page does** (owner, 26 December 2026). The rate stays as published and the zone is not touched. A sentence above « L'essentiel »,
  and on the page Google reads, says that the rate seems too low. `taux_bas.py` holds the rule: the proposals of both phases, less everyone
  ranked in the complementary phase, over the candidates of the main phase.
- Limit: the search cards, Mes vœux and the comparator show the rate without the sentence.
- Red team `scripts/redteam_taux_bas.py` (TB1-TB6, 13 mutants, `--real`), `tests/test_taux_bas.py`.

## A class opens the search page together (load test, 26 December 2026)

- **What the test found.** `scripts/charge.py --paliers 35,70,140 --pause 15`: visitors who read about 15 seconds before each new page, on one
  local server that has just started. With 35 of them, 9 were refused the zones of the search page twice, and the others waited 11 s: each new
  pair of specialties and mention cost 2 s of one processor, two at a time. Every other page held.
- **What changed.** Each column of the page's answer depends on the mention, on the pair of specialties, or on neither. The build reads the
  78 pairs and the 5 mentions once (82 readings, about 3 minutes) and stores the pieces (1.5 MB, `carte.zones_morceaux`, `precomp`); the
  server joins three of them. Every bac général profile, same bytes as before: 0.2 s on a server that has just started instead of 3.5 s.
  A search in one type of diploma is the whole answer's rows of that type.
- **After.** One class of 35: no refusal, the zones in 0.07 s (median). Two classes (70) on the same single server: the zones, the formation pages and Mes vœux
  hold; « Compléter ma liste » (21 of 70) and « Où je me situe » (22 of 70) are refused twice: the next limit.
- **When it does not apply.** Bac techno and pro, a warehouse without the pieces, or a column that would depend on something else: the server
  computes, as before.
- **Compression.** Level 6 instead of 9 on every answer: 0.06 s of processor instead of 0.26 s for the zones, 4 % heavier.
- **A typed word with an accent** that a program sends as it is no longer cuts the connection. The page always wrote it as an address.
- **Limit.** Measured on one local process. Vercel keeps some answers and adds servers; its guide reserves load tests to its Enterprise
  offer, so nothing was run there.
- Red team `scripts/redteam_classe.py` (CL1-CL8, 20 mutants, `--real`), `tests/test_classe.py`.
- **Size of the published function.** The prepared answers added 1.8 MB and took the function to 230.5 MB, over the 230 MB alert
  (`tests/test_wave0_bundle_headroom.py`). The final copy of the warehouse (`staging.compact`) now writes `core.formation_year.search_text` in ZSTD:
  4.5 MB less, all 112 tables identical row by row. No page reads that column. Red team `redteam_solidite.py` SO2.

## Solid sécurités for a bac techno or pro without a line of their own (26 December 2026)

- **What was missing.** A techno or pro sécurité was solid only on the student's own series line in the jury report. Without a series in the
  profile, a student had none in France, and Mes vœux always warned them. With STI2D or STMG, 122 to 173 formations.
- **The rule** (owner, 26 December 2026). The rate the fiche publishes for every bac techno (or pro) also makes a sécurité solid when it reaches
  90 % at two campaigns running (`journey.route_solide`, `ZONE_RULES.solide_route`). The student's own line still comes first. The zone does not change.
- **Why 90 and not 80.** At 80 % the students grouped in the « Autres » line are not protected: `docs/methode-securite-solide.md`, 4 ter.
- **What it gives,** without a series: 372 formations for a bac techno with « assez bien », 243 without a mention, 376 for a bac pro with « bien ».
  On 18 made-up lists per profile, « Compléter ma liste » leads a bac pro to two solid sécurités 11 times (0 before), a bac techno twice
  (0 before): the IFSI and many BUT have none in their own filière.
- **On the page.** The definition, « Pourquoi cette zone ? » and the messages of Mes vœux say both ways to be solid.
- Red team `scripts/redteam_solide_voies.py` (SV1-SV6, 14 mutants, `--real`, `--tableau`), `tests/test_solide_voies.py`.

## Mes vœux: solid sécurités in close filières (26 December 2026)

- **What was missing.** « Compléter ma liste » only reads the filières of the list. For a bac techno in BUT TC or GEA it often said « aucune »: of 24
  made-up lists of a bac techno (6 académies, their 4 most asked filières), 17 had no solid sécurité to suggest.
- **What the card does.** When a filière of the list has none near the student, a button « Chercher dans des filières proches » reads the filières
  that share jobs with it on Onisep's sheets (`filieresProches`, the order « Proche de vos vœux » of the search). At most three solid sécurités, within
  150 km of a vœu or in the académie, two per establishment. 11 of the 17 lists are helped: BTS MCO or NDRC for a BUT TC, for example.
- **Order.** The closest filières first; for a bac techno or pro the licences come last, with the ministry's figure on their success.
- **When there is none** (the nursing lists: Onisep links their filière to no other close one), the card says so.
- **Load.** Only on request. The page reuses the search page's two answers, kept by the browser and by Vercel; the server then reads at most 12
  formations, as for any list. Nothing new is stored and no address carries the list.
- Red team `scripts/redteam_filieres_proches.py` (FP1-FP5, 18 mutants, `--real`), `tests/test_filieres_proches.py`.

## « Compléter ma liste » reads less (26 December 2026)

- **What the load test showed.** « Compléter ma liste » and « Où je me situe » were refused to 3 visitors in 10 when two classes opened them together on
  one server: each answer took up to 2.4 s of a processor.
- **What changed.** The card read every formation of each type of diploma in the list (every licence in France for one licence). It now reads
  the related filières only, all groups in one reading (`voeux._lues`). The answers are the same, byte for byte: 1.1 s of processor on average before, 0.4 s after.
- **Same test after** (`scripts/charge.py --paliers 35,70 --pause 15`, one local server). One class: 0.3 s (median) instead of 1.5 s. Two classes: 13
  refusals instead of 36, 4 on the card and 9 on « Où je me situe », the next limit.
- **« Où je me situe »** only gains on the rounding of its figures (`journey._round`, same values): about a tenth of a second less on the largest type.
- Red team `scripts/redteam_liste_legere.py` (LL1-LL4, 10 mutants, `--real`), `tests/test_liste_legere.py`.

## One answer, one read (audit 12, lot 2)

The formation page is the heaviest answer of the site: 250 reads of the warehouse for a licence, many of them the same question. The
answer is unchanged, byte for byte; the server's work for it falls by a third (median 350 ms → 234 ms of processor on the same machine).

- `tables.une_reponse()`: inside one answer, the warehouse's stamp is asked once (54 times before) and `tables.lire(con, sql, params)`
  gives the rows the same question already gave. It lives in a ContextVar: one request never sees another's reads, nothing outlives it.
- A filière's quartiles and the keys of a campaign's reports are facts of the warehouse: kept until the file changes (`tables.kept`).
- The page read only the campaigns of its lineage, but computed the evolution page's links, reports and quartiles too: `api._annees`.
- Red team `scripts/redteam_reponse.py` (RE1-RE7: the answer built with every shortcut off is the oracle), `tests/test_reponse.py`.

## A shared answer has one address (audit 12, lot 2)

The CDN keeps a public answer by its whole address. An address with a made-up parameter (`/api/formation/3?x=1`, `?x=2`...) was a new
answer each time: read again by the server, and one more copy at the CDN. Only the map's zones refused it.

- `api._adresse_connue`, on every public `/api/` route: a parameter the route does not have, a repeated one, or a value longer than 300
  characters is refused (422, never kept) before the warehouse is read. A new parameter of a route is known from its signature.
- Unchanged: the pages themselves (a shared link often carries `utm_source` or `fbclid`), and the routes that are never shared.
- Red team `scripts/redteam_adresse.py` (AD1-AD5), `tests/test_adresse.py`.

## « Accès très ouvert » on an open licence (owner, 26 December 2026)

- **Why.** In a non-selective licence the file cannot refuse a candidate. Yet a student without a mention read « Vœu ambitieux », sometimes
  « Hors-profil », on licences that called nearly every candidate of their bac: the zone weighs the past admits' mentions first.
- **The rule** (`journey.tres_ouvert`, page twin in `lire`). A non-selective licence (L.AS included, PASS not), of the student's own secteur,
  whose rate PUBLISHED for the profile is 90 % or more over at least 20 candidates. The marker then replaces « Hors-profil », « ambitieux » and
  « cible »; a sécurité stays one. An estimate or the all-candidates rate never gives it. It carries no reliability.
- **The secteur** needs the académie of « Mon profil »: without it, the zone of before. The map never sends the académie: the page compares.
- **In the list** (`voeux.filet`) it is a safety net for a bac général only, never a « sécurité solide »: the red alert becomes a calm line, the
  suggestions of « Compléter ma liste » stay open, the site's own count still says no solid sécurité. Not a net when the campaign before is
  published under 70 %, nor under 5 admits of the bac. The two other bacs keep the alert, which says why the marker does not answer it.
  A marker read on the line of two specialties is a net only where the whole bac général's rate, published for the same campaign, is at
  90 % or more too (`journey.bac_ouvert`, `lec.bac`): the evidence below is measured on that rate. 7 to 45 licences lose the net for each of five pairs
  read without a mention, every académie together. The reason is quoted (« 63 % en 2026 »), or « pas publié ».
- **Said on each row**: a marker that is no net says so beside its zone. A list read without the académie (a shared link) says which
  licences may carry the marker for the student. The link never carries the académie.
- **The evidence.** Licences at 90 % or more on the fiche in 2025, still at 70 % or more in 2026: 96,7 % for the bac général (1,199), 87,5 %
  for the bac technologique (585), 83,7 % for the bac professionnel (312, 20 candidates each year). Between 70 and 89 %, for the
  bac général, only 62,3 % held (207). One transition only.
- **The success has its own line** on « Pourquoi cette zone ? », L'essentiel and Mes vœux: entering a licence is not passing its first year.
- Red team `scripts/redteam_ouvert.py` (OU1-OU9, 46 mutants), `tests/test_ouvert.py`.

## « Où je me situe » weighs less (audit 12, lot 2)

The page asks one answer for every formation of a type: 6.6 MB before compression for the 3,096 BTS of the services, a third of it
never read. The answer is now about 27 % lighter, and the page is the same, letter for letter.

- `journey.STAGE2_AILLEURS`, `STAGE2_SOUS`: the fields that only other pages read leave this answer (`public_stage2`). Mes vœux, Plan B and
  the map read `stage2` itself and are not concerned.
- The « Repère » ranges of a campaign already over were not shown (`prevision.passee`): they are no longer read nor sent. They come back
  by themselves with a new target campaign.
- A new field read by this page must not be in these lists: SL2 looks for it in the code, SL4 records every read in the browser. The badge
  « Apprentissage » (3 formations) needs its field: the independent review found it gone, the first check had not.
- Red team `scripts/redteam_situe_leger.py` (SL1-SL5, 14 mutants, `--real`; SL4 in the browser suite), `tests/test_situe_leger.py`.

## « Fiabilité moyenne » near a zone's threshold (owner, 27 December 2026)

A formation at 68 % read « Vœu cible · fiabilité : forte », two points under the sécurité's threshold. Measured on two transitions, such a
zone kept its category 63 % of the time (cible) and 48 % (ambitieux), against 86 % and 91 % ten points away. Tables, for the three bacs, in
`docs/methode-securite-solide.md` (4 quater).

- `journey.pres_seuil(zone, taux)`, twin `presSeuil` in app.js: 25-30 % for an « ambitieux », 30-35 % and 65-70 % for a « cible », on the
  rate the zone is read on. The reliability is then « moyenne » at best. Zones, rates, `uncertain` and the solid sécurité are untouched.
- The search cards have no rate of their own: `/api/carte/zones` lists the codes (`proches`); with an average the page finds them itself.
- « Pourquoi cette zone ? » gives the reason with the threshold concerned; the chip's help and the formation page's tile lead to it.
- Red team `scripts/redteam_fiabilite.py` (FB6 the rule and its twins, FB7 the evidence re-measured), 30 mutants; `redteam_zone_pourquoi.py` ZW1.

## No figure for the profile: the newest campaign's rate, dated (sprint 1 of January 2027, owner, 27 December 2026)

A bac général student whose two specialties have no line in the formation's report, and whose bac has no published total, read the
ministry's rate of the last official campaign as the big figure, with no year: 9641 showed « Taux d'accès officiel 99 % » while Mes vœux,
the zone and the page without a profile read the 2026 rate, 51 %. About one formation in six is in that case for such a student.

- Formation page (`profileRate`, `profileRateTile`, `profileLead`, `ficheAnswers`): « Taux d'accès 2026 : 51 % », then « tous les
  candidats · officiel 2025 : 99 % · pas de chiffre publié pour vos deux spécialités ni pour le bac général ». With no 2026 rate, the
  ministry's rate keeps its place and gains its year: « Taux d'accès officiel 2025 ».
- Lists (`dblParts(v, session)`: search card, Mes vœux, comparator, printed list): the same figure, the same year, the same sentence.
- Also when the ministry gives no 2025 rate (50172: the page said « — » where the card said 65,5 %). A rate of 0 % reads « aucune
  proposition », counted on all the candidates, never « rare pour ce bac » (28363: 0 of 5).
- A newer all-candidates rate lowers a zone, never raises it: when it is above the ministry's, the page says « officiel 2025 : 20 %, lu
  par votre zone » (41081: 79,7 % in 2026).
- A figure published for the profile (its pair's line, the fiche, the report's total of the bac) is untouched; no zone changes.
- Red team `scripts/redteam_taux_tous.py` (TT1 the rule, TT2 the page, TT3 the lists, TT4 `--real` the page and the list agree on real
  answers, TT5 wiring and wording, TT6 mutants); `tests/test_taux_tous.py`. A zero rate reads « aucune proposition » in the lists too, as on the page (Codex; 41 formations have a zero 2025 rate).

## Vœux and sous-vœux by Parcoursup's rule (owner, 27 December 2026)

Mes vœux counted twelve BTS « Management Commercial Opérationnel » as twelve vœux. Parcoursup counts one vœu and twelve sous-vœux, and accepts
ten. The owner supplied the official page « Formuler ses vœux » (campaign 2027); what bears on the count is kept word for word in
`data/regles/sous_voeux_2027.txt`.

- **The rule.** BTS, BUT, DN MADE, DCG, CPGE, the diplomas of social work (EFTS) and the DNA: one speciality = one vœu for the whole country, one
  establishment = one sous-vœu, 10 sous-vœux per vœu at most, 20 in all. The IFSI, the concours communs and the schools of architecture
  (one common vœu from 2027) have no such limit: their fiches name the group, as before.
- **Where the speciality is read.** `multiples.familles` reads the newest map (`mention_lib`, its last item: a BUT lists its parcours
  first). SIES keeps the old names of the renamed BTS (« Support à l'action managériale »), which would split one vœu in two.
- **Measured.** 7,631 of the 7,874 SIES formations of these families are on the 2027 map, in 190 specialities; the other 243 are off it and
  counted one by one. No other formation is caught by the rule.
- **The Licences Portail Santé of Île-de-France** are one vœu for the region, without limit of sous-vœux: the page says so, no fiche does. Elsewhere
  a university's group counts only when its fiches name it. **Paramedical filières:** 5 vœux at most in each; the page says when a list passes them.
- **Four readings.** An institute on two sites whose fiches name one group (Berck and Loos in ergothérapie) stays one vœu. Two formations of one school in one speciality (three DNA options) may be one sous-vœu: the count is said
  « jusqu'à 3 ». The four ECG option pairs of one lycée are one sous-vœu (the page says so). A BUT whose map prints the parcours in
  its name (« Carrières sociales Parcours assistance sociale ») is one speciality of its own.
- **On the pages.** The title and each row count these groups (« Mes 20 formations (4 vœux sur Parcoursup) »). « Avant de confirmer » gives one line
  per speciality held twice or more, and the number of sous-vœux that count towards the 20 (nothing when no speciality is
  held twice: no limit can be passed before the ten vœux). A limit passed is said at the top of the list, with the official
  page linked. The formation page says it under its buttons. The counter of the student's Parcoursup file prevails.
- Red team `scripts/redteam_multiples.py` (VM9 the rule against the official page, VM10 the families, VM11 the count and its twin, VM12 the page),
  55 mutants. An independent review (74/100, then 89/100 once corrected) found the Île-de-France and paramedical rules missing, then the point below.
- **The IFSI sentences** (compulsory test, 5 vœux) were shown to 165 other paramedical formations, which SIES filed under IFSI in 2024 alone. They now
  follow the newest map, else the formation's last campaign (`liste._ifsi`).
- **Left as it was:** a concours whose fiches were read in two campaigns is counted as two vœux until every fiche is read again.

## The fees of a formation new on the 2027 map (sprint 1 of January 2027, owner, 27 December 2026)

The 1,708 formations new on the map had no cost section, and 303 of them (277 private under contract, 26 public) print a yearly fee of
1,000 € or more on their fiche with no badge on the site. Example: the Licence Portail Santé of the Institut catholique de Lille (56536),
« Privé sous contrat », 6 547 € to 11 407 € a year.

- `vie.signal` (route `/api/frais`) applies its rule to those formations too: their status comes from the map. Every list that
  prints the fee badge gets it: search (its card in the list and the one pinned from the map), « Mes vœux », « Compléter », Plan B, the
  page itself.
- The fee of students from outside the EU alone is no badge. Two more wordings are read: « candidats non ressortissants de l'UE » (52362)
  and « pour les autres » after an amount given « pour les étudiants de l'UE » (55565). Both are public formations at 178 €.
- Their page has a card « Combien ça coûte »: the fiche's own lines, word for word (`vie.seuls`, drawn by `coutCard`). No rent and no
  year's total: no campaign of the ministry has published these formations yet.
- `/lps` says the fee in the words of the badge (`vie.frais_mot`).
- Computed when asked, from the warehouse as it is: no rebuild.
- Red team `scripts/redteam_frais_nouvelles.py` (FN1 to FN7); the rule is re-derived on the new formations by `redteam_debloques.py` PD4.

## PASS and L.AS lead to the Licence Portail Santé (owner, 27 December 2026)

« Où je me situe » still offered « PASS, 287 établissements » and « Licence L.AS, 513 établissements ». None of the 800 is on the 2027 map: the button
opened « 0 formations » and an empty table. MATHS + PC and PC + SVT, among the most common pairs, had them in their first rows.

- **The rule.** `lps.sante_remplacee`: the newest map leads the lists, holds Licences Portail Santé, and none of the latest campaign's PASS
  and L.AS. One of them back on the map, and the ordinary button returns by itself.
- **The sentence** is the owner's of 22 December, one constant in app.js (`LPS_PHRASE`), followed by one link to `#/lps`. It takes the place of the button in
  both tables. The past figures of the two rows stay as published.
- **An earlier choice.** The page remembers the last filière opened: a student who had chosen PASS reads the sentence, no longer the empty card.
- **« Compléter ma liste »** said of them « aucune formation de cette filière n'est une sécurité solide », as if they were too selective: it gives
  the sentence instead (`_sante_completer`).
- **Lists.** Mes vœux, the shared list and the list of an adult say it once, whatever the number of PASS and L.AS; the sheet to print says it
  without the link. So does the page of a retired PASS or L.AS.
- **Checked:** the two are the only filières of the 59 with no formation left on the map, so no other button opens an empty list.
- Red team `scripts/redteam_sante_lps.py` (SP1-SP8, 21 mutants, `--real`), `tests/test_sante_lps.py`.

## No proposal rate above 100 % (owner, 27 December 2026)

« Quatre ans d'évolution » drew « Bac techno 2024 : 350 % »: 4 candidates and 14 proposals in the ministry's own file. In 2023 and 2024 only, 216
points of the formations still present in 2025 have more proposals than candidates for a bac route, and 295 of the formations that ended before.

- **Close to 100 %** (up to a tenth more proposals than candidates: 107 points of 86 formations of 2025): the rate reads 100 %, and the page says
  « le ministère publie un peu plus de propositions que de candidats. Nous affichons donc 100 %. » Formation 8590, bac pro 2023: 55 proposals for
  53 candidates. The estimated access reads the same 100 %, for the bac as for all candidates (`_acces_sql`).
- **Beyond** (109 points of 78 formations, 10 of them with 20 candidates or more, 10 with no candidate at all): no point and no estimated access, and
  the page says that the counts contradict each other. Where the official rate is 100 % the estimate goes too: one rule, one sentence.
- The zones read the latest campaign, where the case does not exist. `calibration.py` still measures the reliability of the bac techno and bac pro zones
  on the 2023 and 2024 estimates as they were: not measured again.
- `doublettes.depasse` marks the campaign (`cale` / `trop`), its candidates are untouched; `voiesTrop` writes the sentences, naming the bac and the
  years, only where it happens: under the chart, under the « Par voie de bac » table of a formation that ended with such a campaign, and
  under « Votre bac, année par année » (`trop` only) for a year with neither a report nor an estimate.
- « Candidats qui ne sont plus en terminale » compared with « 366,7 % pour l'ensemble des candidats » on three formations that ended in 2023: same rule
  (`reorientation.block`), and the comparison is left out when there is no rate.
- Red team `scripts/redteam_doublettes.py` (D4, D12, 14 more mutants): crafted counts, then marks, rates and estimates by SQL alone on every code of the
  real warehouse, ended formations included; `redteam_reorientation.py` (E1, E6, 2 more mutants).

## Four sentences put right (sprint 1 of January 2027, owner, 27 December 2026)

Audit of 27 December 2026; each point was measured on the warehouse before it was changed.

- **« Toute la liste a reçu une proposition »** was false on 2,885 formation pages: the last rank called says how far the list went, not
  how many proposals left. It now reads « la liste a été appelée jusqu'au dernier des 6 039 candidats classés » with the reason.
- **Two 2026 figures « (votre bac) »** stood one above the other (50612: 50,3 % and 37 %). The jury's report and the Parcoursup fiche
  do not count the same candidates (the report counts more 97 times out of 100; the rates differ by 5 points or more one time in
  seven). Once « Pour votre profil » is answered by a 2026 figure both blocks are folded, « pour comparer », and the page says why they
  differ. They stay open when they are the only 2026 answer, also beside a 2025 figure for the profile (6853: 9 % in 2025, 65 % in 2026).
  They read « Bac général (toutes spécialités confondues) », never « votre bac ».
- **« Admis sous votre moyenne »** was « publié » and « estimation » on one figure in the shared list. With an average the bounds are read
  inside the mention, so no source prints them: the list now reads « entre X et Y (calculé) ; avec votre moyenne : Z », under
  « estimation ». « Où je me situe » keeps « (estimation) » in its header and on a phone; the cell no longer says « Valeur exacte ».
  Since 30 December 2026 (owner) the search card, L'essentiel, « Mes vœux » and « Pourquoi cette zone ? » say « calculé » on that range too, never « publié ».
- **Vœux per place of a shared exam**: the seven Sciences Po (eight sites) of the concours commun publish the same 10,668 candidates. They are divided
  by the 1,163 places of the exam (9 per place), not by one school's (71). The eight lose « Forte demande », in the lists too.
  `tension.PLACES_SQL` and `tension.concours`; right as soon as the server restarts, whatever class the warehouse stored. « 1 vœu ».
- « Vraie sélectivité » prints the same 9,2 for these eight, « (tout le concours) » beside it (`concours` in `selectivite.points`).
- Observatoire (`observatoire.VOEUX_SQL`): the Sciences Po exam's candidates were counted at each of its eight schools; counted once and
  spread by places, the Sciences Po type goes from 39,8 to 13,5 vœux par place in 2025 (the girls' share of the vœux: once too).
  Only this exam publishes one list. The others (Geipi, Avenir, business and veterinary schools) are still added up school by school:
  the page and its indexed twin say both.
- The two 2026 publications are folded only under a 2026 figure published for the profile (`suivant`), never under an estimate or a silent tile.
- Red team `scripts/redteam_phrases.py` (PH1 to PH6), `scripts/redteam_observatoire.py`.
- The open-day red team keeps what it has read of the warehouse between two seeded bugs (`redteam_portes.Lue`): each rebuilt agenda takes 6 seconds, not 260,
  with the same answer. Its second half had grown to 43 minutes and was cut at the shard's limit. No mutant removed.

## The class tab stays in the shared mode (owner, 27 December 2026)

A tab opened by `#/classe` followed the computer: « C'est mon ordinateur : quitter ce mode », clicked in another tab, made it leave the mode
without a word. The student then saw the earlier person's list, and the next vœu was kept on the computer, mixed with that list. So did a
second tab of theirs (Ctrl + click on a link).

- `partageOn()` is true for the computer's flag (`partageFlag`) or for a tab of a class session (`ongletPartage`): the tab of `#/classe`, and
  every tab opened the same day (`ordiPartageSeance`: the date of the session, removed when the mode is left). Such a tab stays in the mode
  until it is closed or leaves it itself. From the next day on, the flag is only the box's. The button to leave the mode stays where it was (24 December).
- **The box ticked at home changes nothing:** no tab is marked, all of them leave the mode with the computer, and a vœu added in another
  tab is kept (a review found that marking every tab lost it).
- Once the computer has left the mode (`ongletSeul`), a tab of the session neither reads, writes, purges nor erases what the computer keeps.
  The box of « Mon profil » has nothing left to do there: ticked and disabled, with its reason. « Tout effacer » then says « de cet onglet », and
  both erase buttons do what the page said when it was drawn, even when the mode comes back in between.
- Limits. A student who ticks the box in a school room, without `#/classe`, is not protected from another tab leaving the mode: the class link is
  the way in. It is opened on the day itself: prepared the evening before, a second tab is not protected. At home, on the
  day the class link was opened, a vœu added in a second tab goes with that tab. « Fin de séance », in a class tab, also erases what waits from the earlier person. The box unticked in the class tab itself, while the computer is in the mode, still leaves it. A tab opened before the session and
  not reloaded since, or opened after the computer has left the mode, is an ordinary tab. A tab of the computer's owner reloaded during a
  session counts as one of the session.
- `#/classe` opened again in that tab puts the computer back in the mode: the earlier data wait for an answer, as at a first opening.
- **The class kit** (owner, 28 December 2026): the four sessions, the student sheet and the public /kit page send to the class link
  (`#/classe`), no longer to the box, and name the button that such a tab shows, « Fin de séance : tout effacer maintenant ». The box
  stays on « Mon profil » and on the privacy page for a student alone at the CDI. Checked by PT9 (4 mutants).
- Red team `scripts/redteam_partage.py` (PT2, PT5, 19 more mutants); followed in several tabs of a real browser, before and after.

## « Retour » shows the page, and the profile leads back to the formation (sprint 2 of January 2027, owner, 27 December 2026)

- **« Retour »**: a page with its own address (`/formation/<code>`, `/metier/<id>`, `/kit`, the guides) opens the app's links as `/#/…`
  in the same document. Going back changed the address only: the browser fires `popstate`, the app listened to `hashchange`. The app now
  redraws when the path changed (`routedPath`), once (`popHref`): a student coming from Google no longer stays on the wrong page.
- **« Mon profil » opened from a formation** offers « Revenir à la formation que vous regardiez » once the profile is in place. The
  formation is kept in this tab's memory only (`pfOrigine`): never stored, never sent, gone with a reload or when the profile is erased.
- **The same text at the same height** (29 December 2026): on a small phone each « back » to a formation landed some 200 px lower than the time before,
  to the comparator 660 px. The height in pixels was put back before Plan B arrived above; the browser then moved the scroll to keep the
  text in place, and the moved height was saved over the good one. Each entry of the history now keeps, beside its height `y`, three texts of the top of the
  screen (`state.r`, `reperes`: their tag, length, number, rank and height, never their words) and the folds left open on the screen.
  Back and forward put the first one the page holds at the same height (`retour`), and hold it there while late answers arrive, on Safari
  too, which does not hold the scroll by itself. Meanwhile nothing is saved, so the error can no longer add up. The heights are kept to a tenth of a pixel
  and put back from half a pixel: rounded to the pixel, a page with fractional heights slipped by one pixel at each « back ». Until one of the three texts is there (a screen
  full of Plan B), the height `y` is put back; the profile's bar that grows above and the phone turned move nothing either, and another page opened over it ends the hold.
  The « i » left for its method goes through the same function. The student's first gesture ends it, as does a scroll without a gesture (a screen reader,
  the top of an iPhone), in a page still loading too. No storage, no request, no measure, the same address and focus. A list
  opened further (« Voir plus ») or a fold that asks the server when opened is not opened again: the height in pixels then remains.
- Red team `scripts/redteam_retour.py` (RB1 six journeys in a browser, RB2 the way back, RB3 nothing stored nor sent, RB4 wiring, RB5
  mutants served in memory, RB7 eight pages back and forward, RB8 with late answers, RB9 the first gesture, folds, what is kept,
  a Plan B still to come, the profile's bar, the phone turned, an address typed); every night in
  `browser_nightly.py`; `tests/test_retour.py`.

## « Marseille » is a place, « dentiste » is a job (sprint 2 of January 2027, owner, 27 December 2026)

- **Marseille**: the ministry files its formations by arrondissement only, so « Marseille » named no place and the whole country was
  searched. `carteLieux` adds the city itself, at the middle of its formations, when no town nor département has that name (Lyon has its
  own, Paris is its département). « Marseille 13e » is read without the word « arrondissement ».
- **A job typed in the search** (« dentiste », « avocat », « notaire » gave 0 result): `metiers.nommes` finds the Onisep job whose name or
  search label IS the typed words, places out; `/api/search/codes` sends it (`metiers`) and the page says « Vous cherchez le métier « … » ?
  Voir le métier et les études qui y mènent » above the results. Never a near name (« droit », « ingénieur » give none).
  The little words around are dropped (« dentiste à Marseille »), a job's own name goes alone (« écrivain » is also an Onisep synonym of
  « critique d'art »), and « maçon » is not only the town Mâcon. A synonym that is a word of another job's name (« interprète ») says nothing. Names
  and typed words are compared at the singular, so « interprètes » says nothing either.
  A hyphenated place is dropped whole (« avocat Île-de-France »).
- Left for after 11 March: saying « aucun BUT Informatique à moins de 50 km » when only a neighbouring diploma carries the word.
- Red team `scripts/redteam_lieux_metiers.py` (LM1 to LM6); `tests/test_lieux_metiers.py`.

## The keyboard keeps its place, long explanations can be read on a phone (audit 12, lot 3, 28 December 2026)

- **Focus**: seventeen controls of « Où je me situe », « Je me réoriente » and the shared-computer card redrew the page and sent the keyboard back to
  its top. Each now goes through `gardeFocus`: the same control, else a heading, a line of text, the first row a list gained or the last one it kept, never another
  control (a key pressed twice would use it: the review of 28 December found an erase followed by the box unticked). The page moves by less than a
  screen, for the mouse and the finger too: a button under a list that grew is far below, so the focus goes to the row, not to the button. A student
  who scrolled during a slow answer (wheel, finger, scroll bar or keys) stays where they are.
- **« Votre académie »** of « Je me réoriente »: the three lists stay in place while the rest is drawn again (`autour`). A new list at each letter
  started the browser's search again, and « Paris » became Reims. A choice made while another type or discipline is on its way is kept and read
  by the page that comes; a redraw then threw the answer away. The fold « Se faire accompagner » stays open.
- **Long explanations**: on a phone, the bubble of a text over 600 characters was cut at the top of the screen and could not be scrolled (it is drawn
  by the style sheet). It opens as a panel over the page (`tipPanneau`), like any bubble cut because the text is enlarged: it scrolls under a finger
  and with the arrows, and « Fermer », a tap elsewhere, Escape, Tab, a new page or a turned phone closes it, the keyboard back on its « i ». Other texts and computers keep the bubble
  (since 29 December, the « i » of a method opens it everywhere: see « Short help bubbles »).
  No text changed.
- Known limit: with a slow answer, a student who went on with Tab comes back to the control they pressed.
- Red team `scripts/redteam_focus_page.py` (FP1-FP4, 49 mutants; FP3 presses real keys, once and twice, and drags a finger, in the browser suite);
  `tests/test_focus_page.py`. No real iPhone nor screen reader was tried.

## « Emploi stable » of a licence or a BUT counts only those who stop studying (owner, 27 December 2026)

InserSup follows the leavers: about one licence graduate in six, one BUT graduate in three. The tile of L'essentiel and the card « Après la formation » now say
« seulement ceux qui arrêtent leurs études après la licence » (« après le BUT »), for the published figure of the whole university and for the estimate of v49; for the 820 BUT, published or estimated.
The card says it right under the figure it is about, before the rate after a master. The Céreq card names the same people.
No figure changes. Checks: OB9 of `scripts/redteam_observee.py` (one formation in seven re-read with `--real`, nine seeded bugs) and C7 of
`scripts/redteam_cereq.py`.

## No solid sécurité nearby: the most reachable formations (owner, 27 December 2026)

A bac pro, a bac technologique without a mention or an overseas student often read « aucune sécurité solide » with nothing under it: for a
bac pro no BUT and most BTS have one. « Compléter ma liste » now shows, in each filière with no solid sécurité near the student, up to three
formations of the same filière near their vœux or in their académie: a sécurité whose reading is less sure, then « Accès très ouvert », then
the cibles, the highest rate first (`voeux.ATTEINDRE`). One whose fiche caps the candidates of another sector or académie, when the student
is one of them, comes after all the others (a remote one included) with the badge « autre secteur : 5 % au plus »: its rate counts every
candidate. The page writes this order. Each keeps its own zone and reliability, and the card says they are not solid sécurités. Never an
ambitieux, a formation off the 2027 map, a far one, or a fee-charging school unless asked. No zone changes.
When another filière of the card has a solid sécurité near, the list is folded under « Aucune sécurité solide ici : voir les 3 formations les
plus accessibles » (Mes vœux keeps its length on a phone, AL8); with none anywhere it stays open.
With an average the page reads the same list itself (`completerLocal`), compared row by row by `redteam_lecture.py` LE5.
Red team: CM8 and CM9 of `scripts/redteam_completer.py`.

## The keyboard, the fields and the map on a phone (sprint 5, PR 5.1, 28 December 2026)

Each point was seen in a browser first, at 320 and 390 px (the sixth of the plan, the « i » bubble, already measured 24 px).
- **Mon profil**: a field the keyboard reaches stops above « Enregistrer mon profil », which hid up to three of them.
- **An empty profile saved** says each missing list under it, in French, until the next choice (`PF_VIDE`, tied by `aria-describedby`): the
  browser's own bubble spoke the browser's language and left after a few seconds.
- **The tab bar**: each tab takes the width of its word, so the five hold on one line from 320 px (68 px high instead of 82); spaced-out text
  (WCAG 1.4.12) goes to a second line, never over the next tab.
- **Fields at 16 px** on a phone: under that, an iPhone zooms the page at every tap.
- **OpenStreetMap** is asked for its images when the map comes on the screen: on a phone it is thousands of pixels below the list. The privacy
  page says so.

Red team `scripts/redteam_clavier_tel.py` (KT1 to KT3, seven bugs seeded in the browser, every night); `tests/test_clavier_tel.py`.

## Each page prints the date of its own text (audit 12, 28 December 2026)

The privacy page said « 20 décembre 2026 » after four changes of its text (24, 24, 26 and 28 December). `legal.UPDATED` now holds one date a page,
and QC12 of `scripts/redteam_conformite.py` fails when the text of a dated page changes without its date.

## What « fiabilité » says beside a zone (audit 12, owner, 28 December 2026)

« Vœu ambitieux » beside « fiabilité : forte » could be read as good chances. « Que veulent dire les zones ? » now says that the reliability
tells whether our figures are enough to read the zone, that it is not a chance of admission, and that an ambitieux with a « forte » reliability
is clearly ambitieux (one under 5 points from a limit is never « forte »: `journey.ZONE_RULES`, `pres_seuil`). Red team: AD4 of `scripts/redteam_audit8d.py`.

## « Fiabilité : forte » says how often such a rate held (owner, 27 December 2026)

Beside a solid sécurité, « Mes vœux » and « Pourquoi cette zone ? » say how many of the published rates at that level still held at the
next campaign: « Taux du bac général entre 80 et 85 % en 2025, en licence : 70 sur 100 étaient encore à 70 % ou plus en 2026. Notre calcul, à
partir des fiches Parcoursup. » The figure follows the student's bac, the rate the zone reads (the fiche's, or the student's own line of the
report), the type of formation and the level of that rate: 80 to 85, 85 to 90, 90 % and more, or 80 to 90 when a half is too small
(`tenue.py`, served once in `/api/meta`). It counts rates, not formations: « Pourquoi cette zone ? » gives both numbers. The zone tile of a
formation page keeps two lines, for its tabs to stay near on a phone: « Notre calcul : 70 taux comparables sur 100 étaient encore à 70 % ou plus
un an après. » Plan B, the comparator, « Où je me situe » and a shared list print the same figure inside their « lue sur… » line, when the
zone reads the fiche or the row of a techno or pro series. No zone changes; nothing is said for a band under 50 formations, a PASS, an L.AS, nor for
another « moyenne » or a « faible ».

Under 70 in 100 (owner, 28 December 2026) the sécurité is « fiabilité : moyenne », no longer solid, and the figure is its reason
(`tenue.basse`, `lec.bas`, `ZONE_RULES.tenue_min`; 4 to 9 % of the solid sécurités of a bac général or techno, mostly BTS, BUT and IFSI).
The search page's stored zones carry the list of flags they were built with: older ones are computed again, never served without the rule. The
alert of « Mes vœux » names this reason. Method: `docs/methode-securite-solide.md`, 4 quinquies. Red team `scripts/redteam_tenue.py` (TN1 to TN9);
`tests/test_tenue.py`.

## The hiring figure of a job page is the job's own profession, compared with 2019 (owner, 28 December 2026)

**The fault.** The youth hiring line of a job page read the Insee profession weighing the most in the job's ROME sheet. That is often another
occupation: an architect had the gardeners' figure, a dental assistant the care assistants', a hospital director the home helps'. Two
independent readings of the 1,124 jobs agreed on it: 475 of the 832 figures shown belonged to another profession. The Robustesse score was never
touched: it does not read this figure.

**The table.** `data/embauches/metier_profession.csv` gives each job its profession(s), or none, with the reason. Two AI readers classified every
job separately; a third one tried to refute the 530 links they agreed on, an arbiter settled 165 disagreements, and a last reader checked a
sample (14 jobs lost their profession, 6 got back the only one Insee's own index of titles gives). A second review then checked every kept title
against that index, small linking words left aside (23 reviewed exceptions, written in the red team) and gave three jobs their profession back. 430 jobs keep a profession, 408 have a
figure. The others say why, from a closed list: no sure profession, no published series, recruitment by competition, short contracts,
employers out of the source's field (the army, families, farms, town halls), a job mostly done on one's own account (ski instructor; podiatrist, speech
therapist and orthoptist, whose Insee profession is mostly other jobs), or the Covid fall. A job whose professions do not all have a figure has none.

**The figure.** `scripts/embauches_metiers.py` writes `data/embauches/metiers.json` from the table and the LIFT pack (Dares, private sector without
agriculture, temp agencies and private-household employers): the mean of the last twelve months against 2019, and against November 2022. Against 2019
it is a **range**. The source publishes smoothed trends by profession, and the Covid fall of 2020 leaks into the end of 2019: the first 6, 9 or
12 months of that year do not give the same change, and the range holds the three. The pack also gives raw counts, by fifth of exposure and never by
profession. On its 120 comparable series, against the change measured on the raw calendar 2019:

| Months of 2019 counted | 3 | 6 | 9 | 12 |
| --- | --- | --- | --- | --- |
| Mean gap, in points | -5.6 | -2.6 | +0.4 | +3.5 |

So the first three months, too low on every series, are not in the range. They still tell whether 2019 is a base at all: when the four readings
spread over more than 20 printed points, the smoothed year halves under the Covid fall, and there is no figure (waiters, cooks, hotel staff: 14 jobs).
This control is made on large groups, never by profession: the page of the method says that the range does not measure every uncertainty.

**Who is left out.** The source counts neither the self-employed nor the public sector. The page quotes two Dares figures (portraits statistiques
des métiers, 2023-2025), from 25 % on: the share of the self-employed (65 jobs: architects, hairdressers, plumbers...) and the share of employees
whose employer is public (33 jobs: nurses, youth workers...). The first line then says « salariés seulement », « dans le privé seulement » or both.
The share is said of the family, never of the job. A detailed family without a published share takes the one above it, under its own name. `data/embauches/famille_dares.csv` is
the reviewed link between a job, or its profession, and the Dares family; the family is named on the page. It has a row for every profession whose
first Dares family reaches the threshold: a family, or the reason why none is named (the family of jurists is mostly barristers).

**The page** says a word, names the closest Insee profession, and rounds the figures to 5 points. The word is chosen on the rounded range: « nettement »
(30 % and more) and « à peu près autant » (10 % and less) only when both ends say it; one end « autant », the other lower: « à peu près autant, ou moins ». A job with
several professions has one word when their words agree or their printed ranges follow one another; otherwise « dont les chiffres diffèrent ». It is
labelled as an estimate and says that it does not enter the score. It says what happened after the end of 2022, when hires stood above 2019 then (for one profession, or
several that moved alike, and only when the printed figures say so too), that fewer hires are not fewer jobs beside any fall of 15 % or more or of the 30-49, that these hires fell in most professions since the end of 2022 beside a fall since then (owner, 28 December:
193 of the 289 professions of the source are down 15 % or more; counted by the script, unsaid if it stops being most), and
when fewer than 3,000 employees are under 30. Its link opens the section of the method page, which takes the focus. The check of that page
(« Notre vérification avec les embauches ») keeps November 2022, the date of its stored conclusion, and says so.

**Serving.** `embauches.for_metier` puts it in `robustesse.embauches`; the trend stored in the warehouse (`lift.embauches`) no longer leaves the server.
No rebuild is needed. After a new LIFT pack: run the script (`--verifier` says whether the file is up to date).

Red team `scripts/redteam_embauches.py` (EM1-EM11: ranges re-derived by another reading, the three readings measured on the raw counts, the known
faults cannot come back, every kept title against Insee's index, 40 well-known jobs written by hand and the whole table sealed by a digest, the
Dares shares read again from the workbooks, every threshold, both dates, escaping, the 408 pages read as printed, browser on light, dark and phone, 88 mutants);
test `tests/test_embauches.py`.

## Around a town: the whole radius, on every screen (audit 14, 28 December 2026)

The search list keeps what the map shows. The map was drawn at a fixed zoom, narrower on a phone than the chosen circle: « infirmier » within
50 km of Rennes listed 3 formations of 5, « BTS » around Lille 444 of 531. The first view is now fitted to the circle (`carteCercle`), so the list
holds every formation of the radius; moving the map still narrows it. Red team `scripts/redteam_rayon.py` (RA1 on 200 real places and five radii,
RA2 `--browser` on two phones and a laptop, five seeded bugs); `tests/test_rayon.py`.


## Search cards seen whole on a phone (owner, 27 December 2026)

A result card now usually fits under half of the screen of an iPhone, a Pixel or a Redmi Note: about 250 to 320 px instead of 497 to 570
(a small 360 px phone: usually under 410 instead of 595 to 666). In sight: the zone and its reliability, the school, the course, the town and distance, the status,
the fees, the profile's figure and the admits' share, the rate « publié » with its campaign or « estimation », and « Tous les bacs pros »
or « technos » when the figure counts them all. What prevents a misreading stays in
sight too: few candidates, a zone read on another rate or another year (« zone lue sur 2025 : 44 % »), a published zero (« rare,
mais pas exclu »), a non-selective course with more candidates than places. The admits' share is our count over several campaigns: it reads
« campagnes réunies » or « estimation » (« tous bacs » when it counts every bac), never « publié »; a wide range is followed by the average's own estimate. « Détail », beside the buttons,
opens the rest on the card's full width: the source's own words and counts, the all-candidates rate, places, académie, « Diplôme national »,
the rates per bac, the jury, apprenticeship offers, Robustesse 2035 and the link to the page. Nothing was removed.
Longer cards, by design: a bac pro's first card on a 360 px phone (445 px: the note on its zone and the sentence said once for the list) and an
apprenticeship search (up to about 460 px), and the cards with long badges (« moins de 5 de votre bac… », « Majorité d'admis hors nouveaux
bacheliers »: up to 470 px on « école art design »).
Red team `scripts/redteam_cartes_courtes.py` (CC1 to CC6; `--real` reads real rows, `--browser` measures sixteen screens and opens « Détail » on the card pinned from the map);
`tests/test_cartes_courtes.py`.


## An estimate is never the large figure (audit 14, 28 December 2026)

For a bac techno or pro with no figure published for the formation, the search card printed the site's own estimate in large type (« 99,7 % »,
from 9 candidates) while the formation page led with its 2026 rate (« 18,2 % »). Now the search card leads with the formation's rate too
(« tous candidats · pas votre bac », or « zone estimée »; « Détail » gives the reason and the estimate);
in Mes vœux, the comparator, the printed list and the shared list the estimate follows « pas de chiffre publié pour votre bac », small and
labelled. Where the zone was read on that estimate, the same line says so (the printed sheet keeps two words, « non publié »,
to stay on one A4 page); the formation page no longer says it when no zone was read.
Two texts follow (seen by the second audit): the checklist of Mes vœux names the net of a list without a solid sécurité, and the graph of
« Où je me situe » says « moins de 5 élèves de votre bac », the real limit, for the three bacs.
Red team `scripts/redteam_estimation.py` (ES1-ES8, `--real`, `--browser`); `tests/test_estimation.py`.

**How wrong the estimate can be (owner, 29 December 2026).** The fold « Estimation pour votre profil » of the formation page ends on one
sentence (`estimEcart`), chosen by the number of candidates of the student's bac there: beyond 13 points about one time in three under 20
candidates, one in four from 20 to 49, one in ten from 50. An estimate of 100 % gets no sentence: its gap is rarer than any of the three. Bac
techno and pro only (a bac général student is never shown an estimate there). It stays in the closed fold: never a margin beside a figure
(24 December), never on an official figure, never a chance. An unknown number says nothing (none on the data). Every sentence opens with « Là où
Parcoursup publie le chiffre », because the fold stands under « aucun chiffre publié ».

Measured on the 2025 campaign: the site's estimate, which reads the ministry's counts and no published figure of the bac, against the rate the
Parcoursup fiche publishes for that bac (share beyond 13 points). « Like the folds shown » gives each fold the page really shows the share of the
comparisons with as many candidates in the main phase, the only ones the fiche counts.

| Candidates of the bac | The page says | Techno, all comparisons | Techno, like the folds shown | Pro, all comparisons | Pro, like the folds shown |
|---|---|---|---|---|---|
| under 20, estimate under 100 % | one in three | 31.1 % of 833 | 33.5 % (938 folds) | 34.6 % of 1,027 | 37.2 % (1,208 folds) |
| 20 to 49, under 100 % | one in four | 20.2 % of 1,829 | 23.6 % (227 folds) | 19.0 % of 1,887 | 22.5 % (194 folds) |
| 50 or more, under 100 % | one in ten | 9.2 % of 6,154 | 13.0 % (134 folds) | 9.7 % of 4,082 | 12.1 % (46 folds) |
| any, estimate of 100 % | nothing | 3.7 % of 1,895 | | 7.0 % of 1,913 | |

The owner had approved the idea on two example figures (one in ten from 20 candidates, one in five below). They averaged opposite cases the page
can tell apart, so they were adapted. From 20 to 49 candidates, one in four rather than one in five: more than a third of those folds have
fewer than 20 candidates in the main phase, and miss more often. The reports' own counts agree (20.7 % for the techno groups of 20
to 49, 9.6 % and 10.2 % from 50). The counts are those of 2025; a formation
that ended in 2022-2024 shows the same fold, and the sentences hold there too. Limits, not said on the page: under 10 candidates the gap is wider still (37 % techno, 45 % pro);
under 20, an estimate from 90 to 99.9 % misses far less often (10 % techno, 14 % pro) than the one in three it is given; from 50
candidates a pro estimate of 100 % is beyond 13 points 14 % of the time (5 folds shown); the published rate of a small group moves by 5 points or
more with one candidate; the gap is measured within one campaign, and the next campaign's rate moves more than that. ES10 (`--real`) measures
all this again under the sentence the page itself writes, and fails when one stops being true (share outside 0.7 to 1.4 times what it says);
ES9 checks the texts and the closed fold, ES11 (`--browser`) the screens.

## « Quels métiers après chaque parcours ? » (owner, 28 December 2026)

The owner asked for a table that places jobs beside the studies that lead to them, for pupils, parents and teachers, and chose the first of three
proposals: `#/metiers-apres`. Two starting points: a diploma (371 lines) or a job (918).

**A diploma.** Its jobs, by what is still to be studied: with this diploma, after a licence professionnelle, a licence, an engineering school,
a master... The routes are the job pages' own (`core.parcours_metier`, Onisep), read by `suptracker/apres.py`; the shortest way is kept. The last
diploma of a route may be the family's own (orthophonists, architects): « Avec ce diplôme ». A job above the diploma's level never stands there; a
route borrowed from a neighbouring job, or that ends with another school's own diploma, is left out. The jobs open without studies after the bac
stand apart. The schools of commerce are three diplomas (three, four, five years): a job above the years of a bachelor is « after a master ».
The number of formations of a line is the number its link opens in the search (new ones and apprenticeships included). Diplomas of one type whose ten or more jobs are the same share one line (scientific prépas).

**The reviewed table.** Onisep's links have gaps and odd ends (a khâgne without a job, a computer job after a BCPST). Five AI readers read all 3,686
pairs against Onisep's own text on how one enters each job, two others tried to refute each correction (55 dropped of 1,599), and the rules the readers
gave were applied everywhere. The result is `data/apres/paires.csv`, 2,824 rows with their reason: 779 pairs removed, about 1,120 added, the rest a
better step or a short condition (« Avec l'option réseaux (SISR). »). It has the last word on Onisep's routes. It lives here only: the job pages keep Onisep's links.
`data/apres/acces.csv` gives one sentence on the way in to a job that no diploma of Parcoursup reaches (50 today). The 14 diplomas still without a job
(FCIL, preparatory years...) keep a line that says so. The page says that AI readings corrected the links and that the list is not complete.

**A job.** Its minimum level (Onisep), whether one enters by a competition (41 jobs, reviewed one by one), and whether young people are hired more or
less than in 2019: the word and the rules of the job page (`embauches.py`), on a neutral five-box scale. No figure: the reason, in a few words.
The list is in alphabetical order, never ranked by hires. It is said to be past facts, not a forecast nor chances of being hired.

**Search.** By the names pupils type (médecine, STAPS, SIO, IFSI) besides the official ones. What is typed stays in the browser. Each diploma has its own
address (`#/metiers-apres/licence-droit`), a formation page opens its diploma (`#/metiers-apres/<code>`), and the pupil's own vœux come first, read in
the browser: the codes of every line are sent whole (31 kB, only when the browser holds a saved formation). Coming back from a job page finds the same lines open.

**Serving.** `/api/metiers-apres` (61 kB) and `/api/metiers-apres/codes` take no parameter, are shared-cached and warmed. No rebuild is needed.

Red team `scripts/redteam_apres.py` (MA1-MA7: every diploma / job pair re-derived by another road, 21 known pairs by hand, names and search, texts,
wiring, browser on light, dark and phone, 80 mutants); test `tests/test_apres.py`.

## 44 px under the thumb (audit 12, lot 3 [f], 28 December 2026)

Measured at 390 px: 293 links of the list of diplomas were 21 px high, the zoom of the map 30 px (our 44 px rule lost to `leaflet.css`, read after
ours), the logo 36 px, the boxes of « Mon profil » 32 px, the title of a search card 21 or 42 px, the formations of a job page and of the tables 21
px. On a phone's screen they now answer a finger over 44 px in height. Paper and a computer's page do not move, except the zoom of the map (44 px
everywhere).

Where a taller line would lengthen the page, the link is padded (an inline link's padding moves nothing) or has an invisible zone: no page of the
red team wins more than 160 px with its folds closed; an open group of diplomas is about half as long again. `.lien-seul` marks a link alone on its
line, `.liens-rang` a line of links. In a `.liens-rang` and under the title of a fiche the « · » is no longer drawn on a phone (`font-size: 0`: red
team X9 accepts it for these two only; the text stays in the page).

Not changed: a phone held sideways (over 720 px wide); links inside a sentence and the footer (24 px, WCAG 2.5.8); the small links of the open days
(32 px); the pins of the map; the list of the health licences (`/lps`, 337 lines of 18 px) and the glossary's table of sources, which would grow by
several screens.

Red team `scripts/redteam_pouce.py`, on twenty-five pages at 320, 360 and 390 px, asks the browser what answers 21 px above and below each target, at
its start and near its end; that its words are drawn; that no invisible zone lies over a neighbour (PO2). A link that is the whole of its cell, line
or paragraph, or one of a line of links, is never short, whatever its name. The keyboard's ring goes around the words, never through them. Nothing
moves at 721 px (PO3). Forty-three seeded bugs, every night; `tests/test_pouce.py`.

## « Où je me situe » opens on five rows on a phone (owner, 29 December 2026)

On a phone each row is a block of figures: with fifteen filières and twenty formations at once the page was 17,658 px long at 390 px (bac
général, licence de droit). Both lists now open in three steps, and the page is 7,693 px long.

- **Filières**: 5, then « Afficher 10 filières de plus » (15), then « Afficher les N filières », then « Réduire ».
- **Formations**: 5, then « Afficher 15 formations de plus » (20), then all or « les 80 premières formations » as before, then « Réduire ».
- **Short lists**: a step never adds one lone row. Six rows are shown at once; sixteen filières or twenty-one formations follow the first five in
  one press. The button gives the number it really adds.
- **The order is unchanged** (académie, then distance, or name without a town; never chances), and the first five are never called the best.
- **The sentence under the table** gives the number shown and the total, and sends to the cloud of points, folded higher up. When a formation has
  no figure to be placed with, the sentence says how many the cloud holds instead of « toutes ».
- **What the browser keeps** (`allFilieres`, `allPositions`): `false`, `"suite"` (the middle step) or `true`. The values of before still work; an
  unknown one reads as the first step. Another filière chosen on a phone opens at five formations again. So do both lists
  after another bac or other specialties. A line beside the button says « 5 filières affichées sur 64. ».
- **A computer** keeps its 15 and 20 rows, its buttons and its sentence, word for word.
- **Keyboard**: the focus goes to the first row added, or to the last one kept, even when the phone was turned in between.

Code: `pasDeListe`, `pasBouton`. Red team `scripts/redteam_trois_pas.py` (TP1-TP5: the rule written again for every length up to 130, both tables
with hostile names, words and order, a browser on three phones and a computer, 33 mutants); `tests/test_trois_pas.py`.

## « Voir la carte », « Revenir à la liste » on a phone (owner, 29 December 2026)

On a phone the search page shows its list first (owner, 16 November 2026) and the map under it: 4,000 to 6,400 px down without a filter, 5 to 11 screens, and nothing
said it existed. Under the count, « Voir la carte » brings the map to the top of the screen, whole above the tab bar from 320 × 568 px, with the
focus on it. Above the map, « Revenir à la liste » goes back to « Formations trouvées » with the focus. Up to 720 px wide only (elsewhere the map is
beside or above the list), never on paper, never animated. It is not a switch: both stay on the page, in the same order.

- **No button** when the map's library did not load, with 0 result, or when none of the formations found has a place on the map.
- **The place holds.** The zones, the figures and the letters of the page arrive after the tap and lengthen the list by up to 1,500 px: the map is
  placed again until the student touches the page (`carteVers`): a finger, the wheel, a scrolling key, Space included unless it presses a button.
  When the list is drawn again above a map on the screen (the map moved: ten cards become none), the page follows by the same height
  (`carteTient`): some browsers, the iPhone's among them, do not do it by themselves.
- **« Voir ces formations sur la carte → »** (« Où je me situe ») ends on the map on a phone, by the same function, once the list is drawn above it. It
  stays at the top of the page if the student has scrolled or tapped since, on a wider screen, or when no map is available.
- **A marker tapped** shows its card from its top, with « Voir la carte » whole above it. The keyboard's ring of the map is drawn inside its box, above
  the images, in two colours (it was cut by the box, and the images cover an outline).
- **The legend is under the map on a phone.** Above it, its up to 230 px came with the zones and pushed the map under the tab bar.
- **OpenStreetMap** is still asked for nothing before the map comes on the screen, so not before the tap; its sentence stays right under the map.

Red team `scripts/redteam_vers_carte.py` (VC1 to VC4, on three phones, answers held back, with and without the browser's own scroll anchoring;
thirty-two seeded bugs, twenty-eight of them in the browser, every night); `tests/test_vers_carte.py`.

## Short help bubbles, the whole method one step away (owner, 29 December 2026)

The « i » beside a figure printed its whole method: 38 of the 40 texts were over 40 words, the longest 353. Each now says 40 words at most: the answer to
the student's question first, then the caution that prevents a misreading (small groups, an estimate, past campaigns, never a chance of admission).

- **The texts** are `glossary.BULLES`, one per key that `tip()` receives (36), served by `/api/meta` as `bulles` (about 2 kB more, compressed). Seven are the glossary's own
  definitions, word for word; twelve are new glossary entries (steps of the selection, position in the filière, salaries...), written once for both.
  No method (`METHODOLOGY`) was shortened nor reworded.
- **The whole method** stays under « Méthode détaillée » on the glossary page, each at its own address, `#/glossaire/methode-<key>`: the page opens on the
  word, the method unfolded (on the method itself when a long definition would leave it at the bottom of a small screen). A method shared by two words has one address.
- **The way to it**: a bubble is drawn by the style sheet and cannot hold a link. A tap, a click or Enter on the « i » opens the small panel of 28 December
  (`tipPanneau`) with « Lire la méthode complète » and « Fermer », on a computer too, where it takes the bubble's place (`tipPlace`). The mouse still
  shows the bubble, which ends with « Appuyez sur « i » pour lire la méthode complète. ». The description read aloud is the same short text.
- **Two dead « i »**: those of « Mes vœux » and « Du métier aux formations » asked for keys that do not exist and never showed. They do now; the
  list of a student outside terminale, which has no zones, no longer asks for one.
- **One sentence per bac when one cannot be true of all**: `journey_zones:bp` is what a bac pro reads under « Positionnement » (a rate read on their own
  specialty makes a sécurité alone, `journey._zone(spe=True)`); same method, same address. Both name « hors-profil » and « accès très
  ouvert », which takes the place of the three other zones for a non-selective licence of the student's secteur.
- **The change of 2025** (`ruptureTxt(true)`): its « i » says the caution and « notre constat » in 40 words, and leads to the method of the access rate, where the
  measured figures (`ruptureTxt()`, unchanged) are printed whole. The badge's text on the L.AS is under 40 words too. One exception, by name
  (`LONGS` in the red team): the fees « selon le financement » keep the owner's text of 13 December. These texts have no method, so no link.
  The note on the ranks of the last candidate called (`ruptureTxt(true, RUPT_RANGS)`, formation page and `#/evolution`) has its own words, measured on the
  ministry's figures (`rupture.mesure_rangs`); no method tells that change, so no link either.
- **Back from the method**: the open tab of `tabbed()` (formation and job pages) is kept in the history entry (`history.state.onglet`), and so is the « i » left
  for its method (`state.i`: its key, its rank, its height on the screen). Back or forward opens the same tab and shows the same « i » at the same place, its fold open
  and the focus on it, its bubble closed: the next Tab goes on from there (`retour`, below; an answer that comes late is followed until then). The first gesture of the
  student ends it and forgets the « i »; the page's own scroll does not, so a second back finds it too. The address never says the tab, and a plain visit opens the first one.
- The words are sorted without their accents (« Étapes » at E).
- Red team `scripts/redteam_methode_courte.py` (MC1-MC8: coverage, headings tied to their text, length and words of every « i », numbers with their direction
  and denominator, against the method and the code's constants, the zones' sentences played against `journey._zone`, cautions listed by hand, the glossary page run in
  Node; MC6 opens every « i » of ten pages (thirteen readings, by bac) at 360 and 1280 px, of the four main ones at 320, 390 and 1440 px, light and dark, with a finger and with the keyboard, and goes back to the same
  tab and the same « i », with a late answer too; MC7: 155 seeded bugs, 89 of them a bubble turned into its contrary); `tests/test_methode_courte.py`.

## The prépas meant for bacs pros can be found (audit 14, 28 December 2026)

Eleven CPGE « en 3 ans, destinée aux bacs professionnels » (TSI, ECT) take 220 of the 223 bacs pros admitted in CPGE in 2025; a twelfth class
préparatoire, outside the CPGE, is reserved for them in Marseille. The search « prépa bac pro » ignored « pro » (1,007 results) and « prépa
réservée aux bacs pros » found nothing. A prépa and a bac pro in one query are now one concept (`search._prepa_pro`, tag `t_prepapro`), in any
order and with any link word: a specialty or a subject typed beside it is the word ignored, never « bac pro », even when it is also a diploma's
name (CIEL, MCO). A town without such a class says
so and lists the others. « Où je me situe » tells a bac pro student they exist, above a table that mixes them with every other prépa.
Changing `search.py` changes the stored index: this ships with a data rebuild.
Red team `scripts/redteam_bacpro_prepa.py` (BP1-BP6, `--real`); `tests/test_bacpro_prepa.py`.

## « Mes vœux » also says when a student may aim higher (29 December 2026)

Every message of the page asked for more safety; none said that aiming high costs nothing once the net is there (audit 14, pedagogy). The owner
chose the sentence: « Votre liste a une sécurité solide. Il vous reste 4 vœux : une formation qui vous attire vraiment, même ambitieuse, ne retire
rien aux autres. » The number is 10 minus the list's vœux (sub-wishes of one vœu multiple count once). It is said only with a solid sécurité and
vœux left, two at least while the page still advises a second sécurité, and never to a list already mostly ambitious. After the official last day
to make a vœu it leaves the page, even when the checklist below did not load. Red team `scripts/redteam_viser.py` (VI1-VI5); `tests/test_viser.py`.

to make a vœu it leaves the page. Red team `scripts/redteam_viser.py` (VI1-VI5); `tests/test_viser.py`.

## Holding the January peak: less work per visit (sprint 4, 28 December 2026)

- **Plan B** placed every formation of the type (3,100 licences for one licence), then kept its own filières. It now places these filières
  alone, in one reading (`voeux.lues`, shared with « Compléter ma liste »). Same answer byte for byte; on 72 formation and profile pairs, asked
  both ways, the slowest twentieth went from 0.50 s to 0.16 s, the median from 0.16 s to 0.10 s.
- Plan B, « Mes vœux » and « Compléter ma liste » ask the warehouse once what they ask twice (`tables.reponse_unique`): about a tenth less.
- **The home** is kept by the CDN for one deployment, as the formation pages; browsers still revalidate it. A home written without its warehouse
  is never kept.
- **An absurd year** (`session` outside the campaigns the site holds and the next one, 2022 to 2026 today) is refused (422) and never kept, instead of an
  empty answer kept a day. An old link with such a year still opens the formation on its latest campaign, and says so.
- **Without `app.js`**, the home and the formation pages the server wrote stay readable and say « Cette page n'a pas pu se charger en entier.
  Vérifiez votre connexion, puis rechargez-la. » (`entree.js`).
- Red teams: LL5 and LL6 of `scripts/redteam_liste_legere.py`, VI4 of `scripts/redteam_vite11.py`; `tests/test_liste_legere.py`, `tests/test_vite11.py`.

Red team `scripts/redteam_bacpro_prepa.py` (BP1-BP5, `--real`); `tests/test_bacpro_prepa.py`.

## « Fiabilité forte » also looks at the campaign before (owner, 28 December 2026)

A BTS that called 8 % of the bacs pros in 2025 and 37 % in 2026 read « Vœu cible, fiabilité : forte ». The rate the fiche Parcoursup publishes for
the student's bac is now compared with the campaign before: in another band (under 30 %, 30 to 70 %, from 70 %), a « cible » or an « ambitieux » is
« fiabilité : moyenne » at best, and « Pourquoi cette zone ? » quotes the two rates (`journey.saut`, `lec.saut`, app.js `sautDe`, `sautTxt`).
- The same figure at both campaigns, the whole bac's: never a pair's or a specialty's line against it. A missing figure is not judged.
- No zone, no sécurité and no « incertain » moves. Among the « forte » cible and ambitieux of four profiles, 20 to 32 in 100 become « moyenne ».
- Why: on the ministry's rates, a rate of 35 to 65 % stays between 30 and 70 % a year later clearly less often when the year before was outside.
- `carte.LEC_DRAPEAUX` has a tenth flag: the stored zones are built with it, so this ships with a data rebuild (an older store is computed).
Red team `scripts/redteam_saut.py` (SA1-SA6, `--real`); `tests/test_saut.py`.

## Holding the January peak: the guide and the refusals by hour (sprint 4, 28 December 2026)

- `docs/incident.md` says the fast lane of a fix during the freeze: roll back first, one change with a check that failed before, a green `test`, the
  owner's yes; and that no load is ever sent to Vercel, preview included, without its written agreement.
- The site's own refusals (« très demandé, réessayez ») are counted by hour of Paris since PR 383 (audit 12). The private dashboard now names the three busiest hours. A count of the server, with nothing about the visitor.
- Not done, on purpose: asking the periodic monitor for the exact version. The deployment already checks it, and a rollback, a merge whose
  deployment is on its way or a commit that deploys nothing would each open a false alert.
- After the fix is merged the guide says to restart the deployments only: step 4 as a whole would revert the fix (independent review).
- Red teams: JA4 of `scripts/redteam_janvier.py`, PI5 of `scripts/redteam_pic.py`.

## Robustesse 2035: three messages or a silence for a formation (pre-registration v62, model 2027.13-f)

A formation no longer receives one of five levels. It receives one of three messages, or says that no tendency is computed. A **job**
keeps its five levels and its score does not move. Rule frozen before the code: `docs/robustesse/preenregistrement-v62.md`, corrected on
four points that do not touch the rule by `preenregistrement-v63.md` after two independent reviews.

- **Rule** (`robustesse_message.py`, run at build after every block exists; NumPy is imported there only, never by the site):
  - Not judged (`non_calcule`): licences and L.AS (`masters`), family links (`apres_etudes`), fewer than 3 distinct scored jobs outside
    the closed list of one-profession diplomas (`peu_de_metiers`).
  - Clear (`favorable`, `regarder`): all four of the top or bottom 30 % of formations; kept in 80 % of 2,000 weight draws; kept in each
    of six readings (LIFT, no Cedefop, no Métiers 2030, no BMO, no AEI, no Dares arbitration); raw exposure and demand both on the right
    side of the median formation.
  - Otherwise `pas_net`, cause `milieu` or `partage`. The OECD reading is stored (`ocde_confirme`), it never decides.
  - An offer that inherits copies its diploma's message. A neighbour, an offer read through its sheet or a certification is never clear
    (cause `hors_comparaison` when no other cause applies).
- **Measured on the 13,278 own blocks:** 598 `favorable` (10 job mixes), 1,562 `regarder` (13), 3,355 `pas_net` (136 `milieu`, 3,219
  `partage`), 7,763 `non_calcule` (3,521 / 2,624 / 1,618). With the inheriting offers: 737 and 4,879 clear.
- **Its stability is published, not claimed as a pass:** the whole rule re-run 500 times with other central weights keeps the answer of 90.3 %
  (± 0.5) of the formations it can judge, about its own bar of 90 %, and 80 % of the clear messages. The page compares with the bar only
  outside that margin (60 re-runs gave 89 to 91 % depending on the seed). BTS MCO keeps its message in 62 % of the re-runs, BTS FED option
  froid in 36 % and BUT MLT in 39 %: said on the method page. With the OECD's index as the central one, 41 %.
- **What the pages receive:** `compact()` = `{message, manque}` for Mes vœux (`/api/reconnaissance`: 971,772 → 640,362 bytes, 139,799 →
  95,959 in brotli); on a formation `message`, `cause`, `ocde_confirme` and two answers per job (`exposition_ia`, `recrutement`). When
  the main jobs cannot be cut at eight without splitting a tie (5,019 formations, BTS MCO first), `metiers.liste` gives every job. `echelle`, `repere`, `repere_national` stay stored and are not sent.
- **What a student reads** (`app.js`, `formationRobustesseCard`): the title, its reason, one added line (a diploma that leads to one job, or jobs that our
  sources do not tell apart, get their own sentence: `robPourquoi`; the stored cause does not change); then the diploma-alone line on
  a BTS or BUT with the published share who go on studying, the OECD line when that measure does not confirm, the muted caveats; then the
  jobs one by one, and every detail folded. Mes vœux writes the message in muted text beside the zone. The search shows nothing and has
  no robustesse filter: an old link that carries it opens, the filter ignored. A job page keeps its five levels, headed « Sa place parmi
  les métiers ».
- **What the method pages say is unknown** (`inconnues_html`): the thin favourable side, the contested BTS MCO, no proof on hiring, who
  receives the warning, no outside reader.
- **The two tests that will judge the messages** (`scripts/messages_v62.py`): `docs/robustesse/messages-v62.json` freezes the 23 clear
  mixes, their jobs, weights and Dares families, digest in `methode_robustesse.EMPREINTE_MESSAGES`. Every build runs test A
  (`robustesse_message.test_a`), stores its result and prints a GitHub `::warning::` when it fails; the technical page then says so. The
  same warning tells of a clear message with a low confidence, one that depends on the ISCO codes chosen, one that enters or leaves.
  `test-b` runs once, on the first Dares file that contains 2027.
- **By hand, not coded: what follows a failed test A.** A build does not know the previous one. The owner decides with v62, section 5:
  a mix that moved to the opposite message is silenced until it holds in two builds in a row; a second failure in a row removes both messages.
- **What the expert jury changed (28 December 2026, four experts and two contradictors; words only, the rule and every message stand):**
  only the PLACE among the 30 % is tried, not each of the two reasons, and the OECD's reading is not one of the trials; the OECD's zero on the
  favourable side is printed beside its mean of 41 %; one or two linked jobs are « the jobs our sources link », never « its » jobs; « too few
  jobs » is said to be our rule's silence, never « ni un bon ni un mauvais signe »; without a trend the folds give no share of robust jobs;
  « à regarder » says that licences and prépas are not judged; the comparison group is named (among BTS and BUT alone, 7 of the 21 lists would lose
  their message: MS16 recomputes it). Second reading, the same day: the four experts vote « publier »; their last points of wording are in.

Red team `scripts/redteam_robustesse_messages.py` (MS1-MS16): the rule written a second time with its own draws, every real message
and the published re-runs re-derived, the alarms and the two tests on crafted data, the wording, the screens cut from `app.js` and run in
Node, 98 seeded defects. The counts of v62 are compared only on the data of v62 (a digest): a new campaign does not fail the tests.

## The search page answers a touch while it loads (sprint 5, PR 5.2, 28 December 2026)

Audit 13 measured several freezes per load on a phone. The page did in one go what it now does in steps, with a pause (`souffle`)
between two of them: the layer's 23,297 rows decoded by slices, the names ranked, the place list, the zones, the list, then the map's
points (thousands of pixels under the cards on a phone). After each pause the page checks that it is still the one shown.
The first list no longer waits for the map's zoom animation. The same rows, zones, order and counts: nothing a student reads changes.

What stays: reading the JSON answer itself is one step of the browser, that a page cannot cut.

Red team: `scripts/redteam_coherence.py` CO5 (slices = the whole, a pause without its check, an old draw's points) and CO6 (one full
draw without a profile, two with one, the ranking apart). Owner's budgets unchanged (VT6).
## « Oui, si » explained by SupCompass (owner, 29 December 2026)

The official calendar names the answer « oui, si »; no page the site quotes says what it means. The owner approved a text (« Texte validé »), then
one corrected sentence and its publication under the calendar's name: the new one, « Oui, avec aménagement », seen only in a search engine, is not in any
official text read here (Parcoursup refuses our reader).

- **« Après le 1er juin »**: a box at the end of « Les réponses des formations, et ce que vous pouvez faire », marked « Explication de SupCompass »
  (`ajOuiSi`). It points to the quotes of service-public.gouv.fr above it, so it is drawn only when they are.
- **Its sources are links**: the latest calendar read, the F2861 page, and three fiches (chimie in Avignon, Aix-Marseille and Orléans) at the address
  their own pages on SupCompass use (`apres_juin.ouisi`). An address that cannot be read leaves its words without a link.
- **Glossary**: a new entry, « Réponse « oui, si » », and « Proposition d'admission » corrected: a proposal is accepted or given up, never « refusée ». The
  search of the glossary finds both for « oui si » and « oui-si ».
- **What a new name requires** (three places on the site and one in the red team, all in the same PR):
  - `glossary.OUI_SI`: the box's title and both glossary entries follow it.
  - The two sentences of `app.js` that name the answer: « Pourquoi cette zone ? » of a non-selective licence, and the note on the success in licence.
  - `NOM` in `scripts/redteam_ouisi.py`, where the owner's approval is recorded: the red team fails while one of these places keeps the former name.
  - Nothing for the search: `glossary.SYNONYMES` keeps « oui, si », searched and never displayed, so the glossary is found by both names.
  - The calendar's own sentence (« Oui ou Oui-si ») is a quotation: it changes only with the calendar (`calendrier.REGLES_ADMISSION` and the quote in `app.js`).
- **What is not said**, since no official text read here says it: what happens after a late answer, the scholarship, which formations may answer so.

Red team `scripts/redteam_ouisi.py` (OS1 the approved words; OS2 each claim against the calendar, service-public and the fiches kept in the repository; OS3 when
and where the box is drawn, hostile input; OS4 one name everywhere, and the glossary's search under a new one; OS5 wiring; OS6 in the browser; OS7 and OS8 the seeded bugs); `tests/test_ouisi.py`.

to make a vœu it leaves the page. Red team `scripts/redteam_viser.py` (VI1-VI5); `tests/test_viser.py`.

## Google, the agenda and « Partager » (sprint 7, PR 7.1, 28 December 2026)

Under its table, a diploma page lists the map's newest formations (no figure of the ministry yet) by académie, each linked to its own page: the
number in the title is the number of links on the page (audit 14; checks DF1 and the diplomas' own red team).

- **Titles.** The 399 diploma pages said « les N formations Parcoursup 2025 » in Google, though they list the formations of the 2027 map.
  They now say « N formations de la carte Parcoursup 2027 »: the rows of the table plus the map's newest formations, which the page counts under
  its title for want of a 2025 figure. The map's offers in apprenticeship only are not on the page: 112 titles say « hors apprentissage », and the
  page says how many there are (1,047 BTS MCO on the map, 339 on the page). The description says the title's number, and a new formation of a
  fee-charging private school has its badge (independent review). The list of diplomas names no year, and says that the map's other diplomas, without a 2025 figure of the ministry, have no page.
- **Agenda.** Each date of `/api/calendrier.ics` links the calendar page and rings the day before at 9 a.m.
- **« Partager »** on a formation page, a new formation's page and « Mes vœux » opens the phone's own list (messages, mail…). Closed by the
  student, it does nothing; where there is none, the link is copied, or shown to copy by hand. A formation's link is its public address; the
  list's link holds what its two boxes say, as before: the average only when ticked.
- **Not done: a date of update per page in the sitemap.** No table says when a page really changed. One date on 17,000 pages would be false, and
  Google ignores dates it finds unreliable.

Red team `scripts/redteam_diffusion.py` (DF1 to DF4, 22 seeded bugs); `tests/test_diffusion.py`.


Red team `scripts/redteam_diffusion.py` (DF1 to DF4, 16 seeded bugs); `tests/test_diffusion.py`.

## The class kit for a teacher who does not know the site (sprint 6, PR 6.1, 28 December 2026)

Audit 13 said that the kit had never met a class: nothing before the session, nothing after it, one example only.

- **Kit** (`#/kit`, and `/kit` without JavaScript, one source in `static/app.js`: `KIT_AVANT`, `KIT_LIRE`, `KIT_APRES`, `KIT_ETAB`):
  « Avant la séance », « Lire une ligne de la liste en trois phrases », « Après la séance », « Pour votre établissement » (what the
  privacy page says, in six lines). The paper version carries the kit's address and its QR code. The student sheet ends with three
  lines to write on (`KIT_SESSIONS[…].lignes`: at the confirmation, what is left to finish; during the answers, the proposal and its last day), and still holds on one A4 page.
- **Two invented students** to project (`KIT_LISTES`): bac général maths-SES, and bac professionnel électricité. The kit asks the class
  which of the two sécurités is solid; `--real` checks that one is.
- **Parcoursup's own simulator** (`KIT_SIMULATEUR`): one sentence on the kit, « Accompagner un élève » and « Nos chiffres et ceux de
  Parcoursup ». The official 2027 calendar names the tool; the harvest of the fiches says it is on many of them, not for every bac
  (`--real`). The fiche prevails.

Red team `scripts/redteam_kit.py` (KC1-KC6, `--real`), test `tests/test_kit.py`.
Audit 14: the paper sheet starts with « Nom et classe : », written by hand and absent from the screen (nobody types a name on the site); the four
sheets each hold on one A4 page, measured in the browser (KC7, `python scripts/redteam_kit.py --browser`).


## « Je ne sais pas quoi faire » keeps your pistes (sprint 6, PR 6.2, 28 December 2026)

- **Five diplomas first**, then « Voir les autres diplômes » (eight before): three interests gave 115 blocks.
- **« Garder cette piste »** on each diploma, ten at most. The kept ones show at the top of the page, « Mes pistes à discuter », and print:
  on a sheet of their own after the one-page list of vœux (which keeps its one page), or alone when there is no vœu yet, with three questions to ask.
- **Where they live.** The browser keeps a short code of each diploma (its type and name, hashed), never sent; the names always come from the
  server's list. A diploma that left the map is counted and said, never replaced by another. The key follows the shared computer's mode, « tout
  effacer » and the transfer link, which ADDS them to those of the other device and never erases them; a link or QR code on screen follows a change made in another tab. A link of pistes alone leaves the
  other device's vœux and profile as they are; what the limit of ten refuses is said.
- Red team `scripts/redteam_pistes.py` (PI1 to PI6, 18 seeded bugs; `--real` reads the 187 diplomas, `--browser` a phone); `tests/test_pistes.py`.

## The data build never holds the key that puts the site online (audit 14, 29 December 2026)

A push to `main` is put online. The data build installs packages and reads outside files, and its last step received the key that pushes: code
that took over an earlier step could have used it. The harvests were already split (`moisson.py`); the build now is too.

- **`build-data`** can only read the repository. It builds, checks, and hands over eight files (`scripts/construit.py emballer`): the three
  databases, the four verification files, the digests of the SIES exports.
- **`publier`** holds the key. It installs nothing and opens no outside file: `construit.py deballer` refuses another file, a link, a size or a
  kind out of place before one byte is written, then the release is published and its pointer committed.
- If an input of the warehouse changed on the branch during the build, nothing is published and the run is red, even when nothing else was new:
  start it again, or leave it to the next daily build.
- The probe of a new source is split in the same way.

Plan B and « Où je me situe » refuse (422) an académie the ministry never named: each invented value was a new answer to compute.

**Impossible profiles** (30 December 2026). The page never sends specialties of the bac général with another bac, nor a techno series with a bac
général: every shared route refuses both (422). A series or a bac pro specialty nobody publishes is still answered, as « not given »: a profile
saved before a data build may hold an old one, and a refusal would leave the student without a page. That answer is no longer shared by the CDN, so
invented values fill nothing. The same for a specialty written another way (« mATHS »): 128 addresses held one answer of 2.6 MB.

Red team `scripts/redteam_construit.py` (CO1 to CO6, `--real`), test `tests/test_construit.py`.

## A visitor who leaves is not an error of the site (30 December 2026)

A tab closed, or a train entering a tunnel, while a request was being sent or answered counted as an error of the server: at the peak these would
hide the real ones in the owner's statistics. `api._lu` (the body cut on its way) and `api._count_server_errors` (gone before the answer) now stop
there, silently; an answer that is missing while the visitor waits is still counted. Measured with real cut connections: two errors before, none
after. `redteam_refus11.py` RE5 holds it, with three seeded bugs.

## The formation page opens on what decides (sprint 9.1, January 2027)

On a phone the page took 7 to 11 screens with « Y entrer » open, and repeated the student's rate up to ten times. No published figure has left it.
The owner approved it on the before/after screenshots on 30 December 2026 (`.claude/decisions.md`):

- « Y entrer » opens on « Portes ouvertes, coût, dossier » (`enBrefCard`; the title names only the blocks the card holds), with sentences of its own: none points at a text of another tab. The four
  links that stood under L'essentiel (jury, apprenticeship, open days, distance) stand there, once. An IFSI names its compulsory test, quoted below.
- **Open days** (`jpoLine`): the next date on site first, with its hours; an online one is said « En ligne », and shown beside it when it comes
  sooner; then how many other dates there are. No Parcoursup deadline is in the page's data, so the block is not called « Dates ».
- **Without a profile**, « Tous les taux d'accès » comes right after this card and its title gives the published rate of each bac, with the source and
  the year (`tauxBacsLigne`): « Fiche Parcoursup 2026 : bac général 12 %, bac techno 1 %, bac pro 2 % » where all candidates together read 10,6 %.
  The ministry's published zeros count too (« Chiffres du ministère 2025 : bac techno aucune proposition (rare) »). An estimate is never in this line
  (« non publié »; with estimates only, it says that they are inside); under 20 candidates it says so.
- When the site has no fee to show, the card says so: « Frais de la formation : non connus ici, à demander à l'établissement » (not for a
  formation given in apprenticeship only: it is free).
- In L'essentiel the tiles of the rate and of the admits open « Tous les taux d'accès », the fold that holds both.
- With a profile: the places kept for their bac, then Plan B. On a phone the plans B are one tap away; an « ambitieux » keeps the first one in view.
  Outside terminale the student's own estimate comes before everything (owner, 26 November 2026).
- Every other card is the same card, folded under its own title (`pli`): « Tous les taux d'accès », « Places réservées » (« dont une limite hors
  secteur » when the fiche prints one), « Jusqu'où la liste a été appelée », « Portes ouvertes et webinaires », « Immersions », « Bon à savoir »,
  then « Plus de chiffres sur l'admission » as before.
- L'essentiel says « chiffre 2026 pas encore recoupé » beside a rate of the 2026 jury report: the badge that said it is now in a fold (`suivAttente`;
  `PR_SOURCE.officiel` when that rate stands in the profile's place, no figure being published for the student's bac).
- A figure is never cut from its « % » or « € » in the first card, the rates' title, Plan B and the notes of L'essentiel's rate (`insec`).
- A link to a folded card opens its folds; printing opens them all, the plans B too, and closes them afterwards.
- Length on a 360 x 780 phone, without the site's header and footer: 4.3 to 5.1 screens, 5.4 to 5.6 with a plan B in view, 6 to 6.4 outside terminale
  and for an IFSI (its official cards stay open), 7.3 to 7.5 for both at once (an IFSI read outside terminale; 23078: 10.2 before).
  On 80 formations drawn at random, without a profile: 3.8 to 6.5; on 100, with five profiles in turn: 4.3 to 6.2.
- Red team `scripts/redteam_fiche_courte.py` (FC1 order, FC2 every figure of the API still in the tab and the length, FC3 links, paper, « Retour »,
  « Partager », plans B, 44 px, FC4 words, FC5 53 seeded bugs, FC6 made-up and hostile input, FC7 real pages derived again from the API; `--real 80`
  reads 80 formations drawn at random, with five profiles in turn), `tests/test_fiche_courte.py`.

## The search with a keyboard and a screen reader (audit 14, 28 December 2026)

- **« Retour »** gives the focus back to the formation just opened, in the search, in « Mes vœux » and on every list: the page came back to
  its place, but the keyboard was on the title, thousands of pixels above, and the next key jumped to the top. The link is kept in this
  tab's history beside the scroll position (`history.state.de`), never stored nor sent. A page links a formation several times: the very link
  opened is found again, waited for five seconds at most while the page fills; opened from a fold, the fold is opened again and `retour` puts its texts back at their height.
  Only a link on the screen takes the focus: nothing is scrolled for it. The fold is told by a number of its title: by the
  rank alone, a page still filling opened another fold, which stayed open. The title of a fold, or the link opened in it, keeps the focus when a
  late answer redraws the cards. « Retour » before a reloaded page is drawn is announced and has the focus too (independent review).
- **A card** has a heading whose link names the school and the programme, and its buttons name the formation (for the ear only): a list
  showed « Institut Catholique de Lyon » 18 times and « Ajouter à mes vœux » 40 times. « Retirer du comparateur » is no longer said « pressed ».
  An apprenticeship button names the diploma, its route and the CFA: up to five offers of one CFA had the same name.
- **« Détail »** says in words what the zone and its reliability mean: it was in a hover title, unread on a phone or with a keyboard.
- On the one-page list a count never leaves its zone at the end of a line.

Red team `scripts/redteam_lecteur.py` (LE1 to LE4, `--browser`), test `tests/test_lecteur.py`. No real screen reader has been run yet.

## False or outdated texts (audit 14, 29 December 2026)

- **A BTS's employment figure** pools the leavers of two years (InserJeunes, « cumul 2023-2024 ») and counts only those who stop studying: the
  tile says both, where it said « une seule promotion » (`observee._annees_bts`, `emploi.cumul`).
- **The glossary** gives the main phase the months of the official calendar, and says what the figures can tell apart: the ministry's only have
  three routes, the jury's report also the séries.
- **LPS**: a sixth rule, Parcoursup's own sentence, says it is a non-selective licence.
- **Google's page of a new formation** prints its 2026 rate, when its report gives one, and the fees its fiche prints.
- **« Portes ouvertes » and « première »** no longer promise what the site does not do. One vœu is « Mon vœu ». The offer's source is dated.
- The frame around a page's title shows only for a keyboard (`:focus-visible`).

Red team `scripts/redteam_textes14.py` (TF1-TF6, `--real`); `tests/test_textes14.py`.

## Who pays, and what happens to your data, in plain words (sprint 7, PR 7.2)

The owner approved five short texts on 29 December 2026, word for word: who pays for the site and what would happen if it stopped (`/a-propos`), a
three-line summary at the top of `/confidentialite`, the contact counter told as it is (a pseudonym drawn from the IP address, erased after two days), the
right to restriction, and « Gratuit, indépendant, sans compte. » under the home's button.

On 30 December the owner accepted four corrections a review asked for: print the list before the site stops; the searched words are received and kept 62 days
at most; the storage provider keeps that counter too; how to find a message again.

`redteam_conformite.py` QC13 holds these texts and checks the counter's two days in both stores; changing one needs the owner's new answer.

## Tables as a screen reader gets them (sprint 10, PR 10.1, 29 December 2026)

Read in Chromium's accessibility tree on 31 pages (a computer, folds open): 457 of 553 table headers did not say whether they head a column or a
row (RGAA 5.7), 115 tables of 127 had no header on their rows (5.6), none had a name (5.4). The frame around a table took the first heading of its card, with
the letter of the « i »: « Combien gagnent les diplômés ? i (2) » for « Si vous vous arrêtez après la licence ». axe-core reports none of this.

- **One rule, no hand edit.** `a11yTables` (`app.js`) runs with `a11yScrollRegions`, on every table drawn, now or later: each `<th>` gets its `scope`, the
  first cell of a row gets `role="rowheader"` (RGAA 5.6.2 accepts it; not for an empty cell nor a note across columns), the table gets the name of its
  frame. What a template already marks is kept. Going down a column, a screen reader can then say the formation before the figure.
- **Names.** `a11yNom`: the nearest heading or fold title before the table, never one of another fold, without the « i », cut between two words. A
  second « Voir les 2 autres » says of which diploma.
- **Signs.** The +, −, ▾ and ! drawn by the style sheet beside a fold's title or an alert have an empty text for a screen reader.
- Nothing changes on the screen. Not verified: a real screen reader (none here); on a phone the stacked tables hide their header row, each cell says its
  label, and Safari's reading of a stacked table needs an iPhone.

Red team `scripts/redteam_tableaux.py` (TB1-TB6: wiring, signs, crafted tables and the real site in Chromium, seeded bugs); `tests/test_tableaux.py`.

## The page script is written by domain and served in one file (sprint 8.2, 30 December 2026)

`static/app.js` had grown past 13,000 lines. It is now written in 27 files, `front/01-textes.js` to `front/27-navigation.js`, one per domain. The student
still receives one script: `static/app.js` is those files put end to end, not a byte more, and it stays committed.

- **To change the page**: edit a file of `front/`, then `python scripts/decoupe.py assembler`. To edit `static/app.js` itself: edit it, then
  `python scripts/decoupe.py decouper`. Commit both sides. A forgotten command turns `tests/test_decoupe.py` red on the first push.
- **The rule that keeps an edit from being lost in silence**: a side is written over without a question only when its exact bytes are those of the last
  agreement. That is what the command itself last wrote, or found the same on both sides, if HEAD has not moved since (a stamp in the git directory of
  the worktree, never committed; a new branch on the same commit is not a move); else HEAD, when both sides agree in it. In every other case nothing is written: the diff of what would change is printed
  (60 lines, and how many are not shown). `--force` writes. The command reads no history and does not guess what a merge did.
- **What is written over is always saved first**, whole, in `reports/decoupe/` (never in git), and the command says how many lines went out and in:
  one dated file for each `--force`, and `app-avant.js` or `front-avant.js` for the last run without it.
- **Refused even with `--force`**, by the name of the file: a side to read that holds the marks of a conflict, Windows line ends or no last line end; a
  subfolder or an unknown file in `front/` (an editor's hidden file is left alone).

What to type on the usual days (`A` is `python scripts/decoupe.py assembler`, `D` the same with `decouper`):

| The day | What to type |
|---|---|
| Edit `front/`, look at the page, edit again | `A` after each edit |
| Edit `static/app.js` | `D` |
| A merge where both branches changed both sides, no conflict | nothing (`python scripts/decoupe.py` says OK) |
| A conflict in both | settle it in `front/`, `A`: refused, read the diff; `A --force` (or settle it in `static/app.js`, then `D --force`) |
| An open branch that knows only `static/app.js` merges main in | `D`: refused, read the diff; `D --force`, once |
| The same branch merged into a branch that has `front/` | `git merge --no-commit <branch>`, `D`, commit; after a merge already committed, `D --force` |
| One side committed, the command forgotten | the command for the side edited: refused, read the diff; then `--force` |
| Work not committed taken back (`git restore`, `git stash`), or a commit that leaves it out | `python scripts/decoupe.py` before the next edit; else one `--force` |

- **What the rule lets through**: bytes that are an agreement. During a merge not committed yet, a side left exactly as in HEAD is written over: its text is in
  HEAD. After a run, `static/app.js` taken back from git by hand then `D` writes over a `front/` still as that run left it: `D` means « app.js is right ».
  That text is then only in `reports/decoupe/front-avant.js`, until the next run that writes.
- **Line ends**: `.gitattributes` keeps LF on both sides, on Windows too.
- **Where a domain starts**: a top-level name of the table `DOMAINES`, with the comment right above it. When that name goes, the command says so and
  writes nothing: give the domain another first name.
- **What did not change**: the page asks for the same file at the same address; the version digest, the brotli copy, the kit (`kit.py`) and every check read
  the same bytes. `front/` is not deployed (`.vercelignore`) and no address serves it.
- **Why no minified script**: the brotli copy already leaves the comments out (258 KB instead of 330 KB). Taking the spaces out too would save 17 KB,
  renaming the variables 34 KB, for a new tool in the deployment and errors nobody can read.

Red team `scripts/redteam_decoupe.py` (DC1-DC5): DC3 plays a table of scenarios in both directions, then random histories, each command judged by an oracle
that takes nothing from the tool; 34 seeded bugs for the rule, 9 for the check. `tests/test_decoupe.py`.

## The map read whole (30 December 2026)

On 30 December 2026 the ministry's portal answered « 200 » with the first 40,000 rows of the Parcoursup map, out of 178,556: the sessions 2020 to 2022. Every
check of the data build passed, the warehouse went online, and the site lost the 2027 map: its new formations, and the « absent from the 2027 map » notes.

- **Asked whole**: `config.parquet_export_url` ends with `?limit=-1`. The cut comes and goes (the plain address was whole again at 15:42 UTC, two minutes
  after a cut answer), so this alone proves nothing: the count below is the protection.
- **Counted**: `ingest.official_rows` reads the portal's own `records_count`; a file with fewer rows is removed and the build stops (`check_rows`). An
  optional source is left out instead. When the portal gives no count, the file is kept and the run shows a warning.
- **The publication gate** (`scripts/data_gate.py`) runs the red team below on the new warehouse, before the commit step: the newest map must be session 2027 or
  later, with at least 18,000 formations. The site then keeps the warehouse it had. That floor moves up by hand with a new map, never down.

- **Read again** (second pull request): a cut or unreadable file is downloaded again after 60, then 180 seconds, before the build stops. An outage
  or a silent count between two tries changes nothing, and a cut file never sends the build to another dataset.
- **Counted before and after** (`scripts/comptes.py`): the data workflow counts the three published databases before the build, and compares after it:
  the rows of each table, those of each session or year of a table that stacks several, the size of a table that keeps everything in one row. What
  comes out empty or under half (from 20 rows up), or a database gone, stops the publication.
- **Rows that move on are not lost**: the map keeps one row per formation, at its newest session, and the salaries the newest file of each sector.
  A session that falls is let through when the sessions after it gained as many rows. The open days' agenda is not weighed: it starts again on 2 May.
- **Said, not refused**: a table the code no longer makes; the oldest campaign that leaves as a new one comes; the rents, Crous residences and
  restaurants when their optional source did not come (`FACULTATIVES`); a fall somebody wants, written with its reason in `BAISSES_VOULUES` in the
  pull request that causes it, and taken out by the next one.

Red team `scripts/redteam_carte_entiere.py` (CE1-CE8; 35 seeded bugs, and 4 small warehouses cut in four ways). `tests/test_carte_entiere.py`.

## The server in parts (sprint 8.3, 30 December 2026)

`suptracker/api.py` had grown to more than 2,500 lines. It is now a front door of 60 lines; its code moved, unchanged, into one file per domain:

| File | What it holds |
|---|---|
| `api_socle.py` | the warehouse's connection and its limits, the app, what several domains share |
| `api_methode.py` | the texts of the method (`METHODOLOGY`) |
| `api_recherche.py` | the search |
| `api_formations.py` | the formation page, its history, the comparator, the fiche texts, the filière |
| `api_zones.py` | « Où je me situe », the map and its cards, Plan B, « Mes vœux » |
| `api_reperes.py` | the answers without a profile that pages load whole |
| `api_audience.py`, `api_contact.py` | the audience count and the owner's token; the contact form |
| `api_pages.py` | the pages a search engine reads, the app's shell and files |
| `api_serveur.py` | middlewares, error answers, the two probes; loaded last |

- **Nothing changes for a visitor.** `suptracker.api:app` stays the entry point. Every name stays readable at the door, and a name set there (a test
  replacing `api._con`) is set in every part that uses it.
- **The proof** (`scripts/comparer_api.py`): 766 calls, GET, POST, HEAD and refused methods, errors and hostile input, five settings (normal, no
  warehouse, no token, preview, every bounded computation busy), compared on the status, the headers in their order and the body as sent, then on what
  the calls left in the audience and message stores, on the table of routes and on which route wins where two answer one address. Run it before and
  after any change that must change nothing: `appels`, `capturer --racine <tree>` twice (the same UTC day), `comparer`. What two runs of the same code
  may change is listed in `VOLATILE`.
- **Two things do change, out of a visitor's sight.** The order in which the routes are registered (the two probes are now last; no address is answered
  by another route). And the names under which a server error is counted: « KeyError in api_pages.formation_page » instead of « api.formation_page »,
  so an error already known before the cut is announced once more as new.
- **The red teams read the server whole** through `scripts/apitext.py` (`apitext.API.read_text()`): the parts put back together as one module, which
  runs, so their mutants of the server still do. Red team `redteam_api_parties.py` (AP1-AP9, 29 seeded bugs): names, cycles, `global`, routes, middlewares,
  the door, readers, the tool; `--real` compares the parts with the same code in one module.
- **The order of the parts** is `api.PARTIES`: the door loads them in it, so the routes are declared in it. Of two routes that answer one address, the
  more precise one must come first (`/api/projet/liste` before `/api/projet/{cod}`), whatever parts they are in (AP7).
- **An edit in a part runs the tests of the whole server on a draft push** (`scripts/tiers.py`): nobody names a part, so the readers of a part are those of
  `api` and of `apitext`. Without this rule, a changed constant ran 2 to 4 test files instead of about 170 (AP8, TI3).
- **A branch that only knows the whole file** (`scripts/decoupe_api.py`, to delete once there is none left): run on the whole `api.py`, it cuts it again;
  when a later version makes two parts need one another, it says which names do and moves the smallest helper to `api_socle`, or refuses and says why (AP9);
  `--porter <base> <branch>` merges that branch's changes into the parts; `--lecteurs` turns its red teams to `apitext`.

## /lps and /observatoire read once per warehouse (30 December 2026)

Nothing changes for a visitor. The list of the Licences Portail Santé (`lps.lignes`) and the Observatoire (`observatoire.build`) take no
parameter, yet were computed again at every request the CDN did not hold. On a development machine: about 0.9 s and 0.5 s each time.

- **Kept** by `tables.kept`, as the other facts of the warehouse: until the file changes, never for a database in memory. An error, a lack of memory
  included, is raised and nothing is kept.
- **Who reads them:** `/lps`, `/api/lps` and the sitemap; `/observatoire` and `/api/observatoire`. Each receives its own copy (about 4 ms).
- **The first list too:** it asked the file's stamp and the database's name about a thousand times, for one answer. Inside `tables.une_reponse()` they
  are asked once.
- **Measured** (second request, same machine): `/lps`, `/api/lps`, `/observatoire` and `/api/observatoire` 10 to 40 ms, `/sitemap.xml` 40 to 115 ms (1.1 s
  before; the rest is its 15,000 or so addresses).
- **The proof:** `scripts/comparer_api.py`, 806 calls on both versions, these five addresses asked again and again: no difference.
- Red team `scripts/redteam_listes_gardees.py` (LG1-LG7, 11 seeded bugs; `--real` reads the warehouse and the routes), `tests/test_listes_gardees.py`.
- **A new warehouse is a new process** (it is, on Vercel): a file replaced under a connection still open would be kept with the new file's stamp.

## Four small defects of audit 14 (sprint 10, 30 December 2026)

- **The comparator with a code no longer published.** One such code out of six hid the five others and the only way out was to empty the list.
  `/api/compare` now answers the known ones and names the rest in `absents` (the key is there only when there is something to say; only unknown codes
  stay a 404). The page tells it by its short
  title and establishment (owner, 30 December) and removes it only when the student asks. A formation that is gone has no title left in the data: it is
  kept beside the list, in this browser (`basketNoms`, erased with the list), when a formation is added or shown; without it, the number is said.
- **A stored profile without a mention** was read « assez bien », zone included, while the home said « à faire ». With neither mention nor average it
  is no profile (`profileOk`); « Mon profil » opens with the rest filled in and nothing is saved before « Enregistrer ».
- **Words after an address.** `#/f/9220/licence-droit` said « la campagne licence-droit n'est plus publiée »; `#/diplome/licence/droit/abc` stayed on
  « chargement… » for ever. Only four digits are a campaign, and a diploma's page is recognised with or without words after it.
- **200 letters without a space** read back in a message made a phone lay the page out at 1,560 px: `overflow-wrap: anywhere` on the messages
  (`break-word` does not lower the narrowest width of a grid).

Red team `redteam_petits.py` (PT1-PT5): the bytes of each answer against the same codes asked alone, nine stored profiles, the title of every formation
(over 90 characters it is cut at a word, « … » says so, and the establishment stays whole), a phone, 34 seeded bugs.

## Three approved texts: a licence as the only solid sécurité, the step after the profile, the Céreq (30 December 2026)

The owner approved three texts, word for word. No figure, no zone and no rule changes.

- **A licence as the only solid sécurité** (bac pro and bac techno). « Solide » measures the entry, and it holds for licences as well as for BTS. But a
  student could read it as a safe year. When ALL the solid sécurités of the list are licences, a sentence says so right under their count, in « Mes vœux »
  and on the one-page list. It replaces the usual note there, and the one-page list's footer does not repeat the figure. With one solid BTS or BUT in the
  list, today's note is unchanged; a bac général sees nothing new.
  - The rate (17,6 % techno, 6,4 % pro) and its cohort come from the warehouse (`voeux.reussite_licence`); no figure, no sentence.
  - « Solid » keeps its one definition: `voeux.read_list` and its twin `readList` now also return the codes they counted (`solides_codes`), and the page
    (`licenceSeuleTxt`) only looks at the diploma of these codes.
  - The shared list, read by someone else, does not carry the sentence.
- **After « Enregistrer mon profil »** (`pfSuite`). The next step was an 18 px link in the text. It is now « Et maintenant ? » and real buttons: « Voir où je me
  situe », « Chercher une formation », « Je ne sais pas quoi faire », each with a line of help. Outside terminale there are two: « Voir les formations » and « Je
  ne sais pas quoi faire ». « Revenir à la formation que vous regardiez » stays first, and then it is the page's one yellow button. The card « Ce que votre profil
  change » hides its two buttons that lead to the same pages while these are shown; they come back on the next visit or the next change.
- **The Céreq sentence** of the card « Après la formation »: « Les enquêtes du Céreq comptent aussi l'emploi à l'étranger. C'est une des raisons de notre correction
  vers le bas. » It is printed at level D only, the only estimates made by lowering the Céreq's figure. The tile does not repeat it, and it never gives a number of
  points: the share due to work abroad was never measured.

Red teams extended, none added: `redteam_textes11.py` TX3 (both readings on 12 lists, the two real cases, 11 more seeded bugs), `redteam_tour6.py` SX1 (6 more),
`redteam_apport.py` AP3 and `redteam_explique.py` EX3 (4 more).
