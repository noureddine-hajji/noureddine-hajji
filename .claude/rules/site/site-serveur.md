---
paths:
  - "suptracker/front/18-mesure.js"
  - "suptracker/suptracker/api*.py"
  - "suptracker/suptracker/garde.py"
  - "suptracker/suptracker/securite.py"
  - "suptracker/scripts/monitor.py"
  - "suptracker/scripts/bundle.py"
  - "suptracker/scripts/chauffe.py"
  - "suptracker/scripts/redteam_api_parties.py"
  - "suptracker/tests/test_api_parties.py"
  - "suptracker/scripts/redteam_decoupe.py"
  - "suptracker/tests/test_decoupe.py"
  - "suptracker/scripts/redteam_enligne.py"
  - "suptracker/tests/test_enligne.py"
  - "suptracker/scripts/redteam_limite_fiche.py"
  - "suptracker/tests/test_limite_fiche.py"
  - "suptracker/scripts/redteam_navigateurs.py"
  - "suptracker/tests/test_navigateurs.py"
  - "suptracker/scripts/redteam_pic.py"
  - "suptracker/tests/test_pic.py"
  - "suptracker/scripts/redteam_securite.py"
  - "suptracker/tests/test_securite.py"
  - "suptracker/scripts/redteam_tenir.py"
  - "suptracker/tests/test_tenir.py"
  - "suptracker/scripts/redteam_vitesse_vecue.py"
  - "suptracker/tests/test_vitesse_vecue.py"
  - "suptracker/suptracker/analytics.py"
  - "suptracker/scripts/fraicheur.py"
---

# Server, security, peak, releases, script and browsers

- **The server is in parts (sprint 8.3).** `api.py` is the front door only; a route goes in the `api_*.py` of its domain, on the one `app` of
  `api_socle`. A part imports only the parts loaded before it (`api.PARTIES`), never the door; no `global` statement (the other parts keep the
  former value): a mutable state is an object changed in place. A red team reads the server with `apitext.API`, never the door's text, and
  replaces one of its names at the door (`api.X = ...`), which sets it in every part. Red team `redteam_api_parties.py` (AP1-AP9).
- **Security (sprint Q2, owner 2026-11-13).** ONE definition (`securite.py`), one middleware (`_security` in api_serveur.py, the
  outermost): every answer, errors included, carries the CSP (scripts/fonts/data from 'self' only; images 'self', `data:` and
  the map's tile host = `securite.TILE_HOST` = app.js `CARTE_TILES`; inline style attributes allowed, NEVER inline script or
  eval; object-src/frame-ancestors 'none'), nosniff, Referrer-Policy strict-origin-when-cross-origin, Permissions-Policy (no
  camera/microphone/geolocation/payment/USB), X-Frame-Options DENY, COOP same-origin, HSTS on HTTPS only; FastAPI's /docs and
  /redoc alone get the wider CDN policy. An unhandled error is logged and answered with a plain 500 (headers, no traceback).
  HEAD = GET without a body on every route, except the search (it records an event). The contact form refuses a cross-site
  post (403: Sec-Fetch-Site cross-site, a foreign or `null` Origin) and a non-JSON body (415). A new external host a page
  loads needs the CSP, the privacy page and red teams QC2 and SE2. Never an inline `on…=` handler, `javascript:` URL or
  `eval` in the page code. Red team `redteam_securite.py` (SE1-SE10, SE4 = 1,827 hostile requests, SE9 browser CSP check).
- **Holding the peak (sprint 1, PR 1.3, owner 2026-11-29).** The monitor runs every hour from 15 January to 1 April included
  (`monitor.PEAK`, UTC: three cron lines on the hours the 4-hourly one skips), checks Mes vœux by POST and the search layer, and
  opens / comments / closes the issue « Site en panne ou dégradé » (never closed by a run that checked nothing). `docs/incident.md`
  is the owner's procedure (French, click by click: Instant Rollback, Hobby = previous production deployment only, Promote to
  resume, GitHub Revert, external probe on `/readyz`); a name it quotes must be the workflows'. `suptracker-miroir.yml`: monthly
  release `miroir-YYYY-MM-DD` (data minus warehouses + the warehouses, SHA-256), three kept, only `miroir-*` deleted. Red team
  `redteam_pic.py` (PI1-PI7).
- **Speed lived by visitors (sprint « fiabilité et vitesse », PR B, owner 2026-11-30).** One beacon `vitesse` per page load, sent
  when the page is hidden: landing route, device class, LCP / INP / CLS / TTFB in BANDS (`analytics.VITALS` = app.js `VITALS` +
  `vitalBand`), never a time, a formation or the network; closed validation; nothing under DNT / GPC. Dashboard: verdict of the 75th
  percentile per Google's limits, nothing under `VITAL_MIN` (50) loads. `/api/sante/vitesse` = verdicts only (2 days vs 7), read by
  the monitor (a degradation opens the issue). The privacy page says it. Red team `redteam_vitesse_vecue.py` (VV1-VV9).
- **The live site after each release and every day (sprint « fiabilité et vitesse », PR B, owner 2026-11-30).**
  `suptracker-enligne.yml`: after a PRODUCTION deployment `scripts/chauffe.py` warms `WARM` (PUBLIC parameter-less routes only,
  Chrome's and Safari's encodings, the second ask from the CDN; never fails the run), then and daily `scripts/vitesse_live.py` runs
  VT6's own `PHONE_JS` and `PHONE_BUDGET_MS` against `SUPTRACKER_URL` (robot UA, DNT, no beacon; slow twice = issue « Site lent sur
  téléphone »). A new heavy parameter-less answer the first screens load goes in `WARM`. Red team `redteam_enligne.py` (EL1-EL7).
- **Tenir le pic (sprint A2, owner 2026-12-05).** `/api/carte/zones`: closed parameter list (unknown or repeated = 422), `_dkey`
  specialties, `carte.zone_key` (unknown type or mention = the empty answer, never computed); answers kept as BYTES by
  `garde.Memo` (`ZONES_MEMO`: 24 MB, one build per coarse key, 2 builds at once, 8 s wait then 503 + Retry-After 5, never cached; at most `queue` (8) requests WAIT at once, one more
  refused at once: a waiter holds one of the 40 worker threads; `/api/carte/chiffres` under its own `CHIFFRES_GARDE`,
  kept per formation (audit 10 PR 13: `_chiffres_body`); completer and stage2 under `LISTE_GARDE`, nothing kept;
  DuckDB's out-of-memory the same 503); an answer for an AVERAGE goes through `run` and is never kept; the stamp is (warehouse
  fingerprint, connection epoch). A new heavy coarse route uses a `Memo`, never an unbounded build. `carte.zones` reads the layer in
  place (never `formations()` copies). The page retries a 503 once (`apiFetch`, the only retry: never a second one on top; any other failure never asked twice). DuckDB: `_duck_limits` (memory
  `SUPTRACKER_DUCKDB_MEMORY`, closed shape, default 512 MB; spill folder in the system temp; settings SET only when they differ).
  Data fingerprint = `scripts/build_inputs.py` (import closure of ingest + build): a module the build imports through a COMPUTED
  name would be missed (TP5 forbids one). `fraicheur.VEILLE`: every scheduled workflow has a limit or an exemption with its reason
  (a new scheduled workflow goes there). `scripts/bundle.py` in the data workflow: alert 230 MB, fail 240 MB of Vercel's 250 (owner, 2026-12-17: the deploy workflow prints the true unpacked size after `vercel build`, 218.9 MB that day for an estimate of about 224 MB).
  Contact cap per address (`contact.cap_address`, IPv6 /64), never the User-Agent. Red team `redteam_tenir.py` (TP1-TP11).
- **The formation page's own limit (30 December 2026).** `/api/formation/{cod}` reads at most three formations at once
  (`api_formations.FORMATION_GARDE`, a `garde.Memo` that keeps nothing; same formation and campaign = one reading; no turn in 10 s: the
  503 « très demandé » the page asks again). Its waiting requests hold threads of their own (`garde.Fils`), never the 40 of the other
  routes: a new long queue does the same. FORMATION_WAIT + the reading stays under the page's `API_WAIT_MS`. `api.formation()` is the plain function (no
  bound), `formation_route` the route. Red team `redteam_limite_fiche.py` (LF1-LF9).
- **The page script is written by domain (sprint 8.2, 30 December 2026).** `front/*.js` put end to end = `static/app.js`, byte for byte, both committed: after an edit in
  `front/`, `python scripts/decoupe.py assembler`; after an edit in `app.js`, `decouper`. A side is written over without a question only when its exact bytes are
  those of the last agreement (the command's last run if HEAD has not moved since, else HEAD); otherwise the diff is printed: read it, then `--force` saves that side in
  `reports/decoupe/` and writes. No line-by-line analysis of what git did (three reviews found it lost edits). Red team `redteam_decoupe.py` (DC1-DC5).
- **Old iPhones: the floor is iOS 15.0 (January 2027).** The page code is one script: one piece of syntax an old browser cannot read and no page of the app opens.
  No lookbehind `(?<!…)` / `(?<=…)` (iOS 16.4), nothing beyond ES2021; a call later than iOS 15.0 (`Object.hasOwn`, `.at()`, `findLast`, `structuredClone`…) only
  behind a check that it is there. In the style sheet, `:has()` never stands in a plain selector list: `:is(…)` round it, or a rule of its own. Red team `redteam_navigateurs.py` (NA1-NA7).
