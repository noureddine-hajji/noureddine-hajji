"""Sprint 10 (scale): one explicit HTTP cache policy per route.

Vercel's CDN keeps a GET response only when it carries `s-maxage`; it keys it by the full URL (path and
query) and drops it at every new deployment. The warehouse is read-only within a deployment, so a public
data answer depends only on its URL and can be served by the CDN without running the function again.

Rules (red team S1-S3):
  - a route that records an audience event, or that carries a personal list, is NEVER shared-cached
    (a CDN hit would skip the count, or keep the list): `no-store`;
  - only successful answers (200) are cached; errors are `no-store`;
  - versioned assets (`?v=` equal to the current fingerprint) are immutable for a year; anything else short;
  - every route is in the table: a new route without a policy fails the red team;
  - R5 (owner, 2026-11-12): an answer read for the student's AVERAGE (`moyenne` in the query) is never shared-cached: the
    public routes were read for a coarse profile (a mention band), an average to the tenth is a fine one.
"""
from __future__ import annotations

import re

PUBLIC = "public, max-age=300, s-maxage=86400, stale-while-revalidate=86400"
# audit 10, PR 9: the map's empty early answer (`lecture=prete`: « read these zones now »). Kept a day like the zones, it could outlive
# them and the server would no longer be told; never kept, a page opened at the peak would make the server read zones the CDN already
# holds. Five minutes: one reading at most per profile and per five minutes, and no old answer in the way
AMORCE = "public, max-age=300, s-maxage=300"
IMMUTABLE = "public, max-age=31536000, immutable"
SHORT = "public, max-age=300"
NO_STORE = "no-store"
# an HTML page points to the current asset fingerprint: browsers always revalidate it, the CDN keeps it for the deployment
PAGE = "public, max-age=0, must-revalidate, s-maxage=86400"

# (path pattern, policy, why); the first match wins. `None` keeps what the route sets itself.
POLICY = [
    (r"/api/search/codes", NO_STORE, "owner, 2026-11-15: the keyword of the search page; records a search event"),
    (r"/api/search", NO_STORE, "records a search event"),
    (r"/api/e", NO_STORE, "audience beacon"),
    (r"/api/voeux", NO_STORE, "the student's personal list: never kept by a shared cache"),
    (r"/api/voeux/completer", NO_STORE, "safety vœux for the student's personal list: never kept by a shared cache"),
    (r"/api/stats", NO_STORE, "private dashboard (token)"),
    (r"/api/version", NO_STORE, "what is live right now"),
    (r"/healthz", NO_STORE, "liveness"),
    (r"/readyz", NO_STORE, "readiness"),
    (r"/api/sante/vitesse", "public, max-age=60, s-maxage=300",
     "sprint FV, PR B: verdicts of the speed real visitors live (no parameter, no count); five minutes at the CDN spare the store"),
    (r"/", None, "the home sets it itself: PAGE as the other pages (sprint 4), no-cache when the warehouse could not be read"),
    (r"/formation/[^/]+", PAGE, "indexable formation page (sprint 17): kept by the CDN for one deployment, revalidated by browsers"),
    (r"/metier/[^/]+", PAGE, "indexable job page (sprint 17)"),
    (r"/observatoire", PAGE, "indexable Observatoire page (owner, 2026-11-20): the national overviews, no parameter"),
    (r"/diplome/[^/]+/[^/]+", PAGE, "indexable diploma page (owner, 2026-12-05): every formation of one type + mention group, published figures"),
    (r"/diplomes", PAGE, "indexable list of the diploma pages (owner, 2026-12-05), no parameter"),
    (r"/lps", PAGE, "indexable list of the Licences Portail Santé (audit 11, PR 8), no parameter"),
    (r"/api/lps", PUBLIC, "the same html for the app's #/lps"),
    (r"/academie/[^/]+", PAGE, "indexable page of one académie (sprint 10): the newest map's formations there, no rate"),
    (r"/academies", PAGE, "indexable list of the académie pages (sprint 10), no parameter"),
    (r"/api/academie/[^/]+", PUBLIC, "the same html for the app's #/academie/…"),
    (r"/api/academies", PUBLIC, "the same html for the app's #/academies"),
    (r"/kit", PAGE, "indexable teachers' kit (PR T9, owner 2026-12-03): the four sessions read from app.js, no parameter"),
    (r"/(?:calendrier|portes-ouvertes|accompagner|premiere|apres-juin)", PAGE, "indexable seasonal guides (P0-10), no parameter"),
    (r"/sitemap\.xml", PAGE, "sitemap (sprint 17)"),
    (r"/robots\.txt", PAGE, "robots.txt (sprint 17)"),
    (r"/google5a62cea0cce6a333\.html", PAGE, "the proof for Google Search Console (owner, 2026-12-26), a constant"),
    (r"/api/lycees", None, "sets its own day-long public cache"),
    (r"/api/meta", PUBLIC, "warehouse metadata"),
    (r"/api/sources", PUBLIC, "RM5: the sources « Qualité des données » lists (no parameter), apart from META"),
    (r"/api/formation/[^/]+", PUBLIC, "formation page data"),
    (r"/api/projet/liste", NO_STORE, "sprint A4: the fiche texts of the student's whole list (POST, codes in the body): never shared-cached"),
    (r"/api/projet/[^/]+", PUBLIC, "« projet de formation motivé »: one formation's fiche texts (no profile, the draft stays in the browser)"),
    (r"/api/lineage/[^/]+", PUBLIC, "lineage"),
    (r"/api/compare", NO_STORE, "sprint A4: the comparator's basket is a personal list (POST, codes in the body): never shared-cached"),
    (r"/api/specialites", PUBLIC, "specialties"),
    (r"/api/filiere", PUBLIC, "filière"),
    (r"/api/verification", PUBLIC, "verification page"),
    (r"/api/continuity", PUBLIC, "continuity report"),
    (r"/api/journey/persona", PUBLIC, "persona"),
    (r"/api/journey/vocab", PUBLIC, "vocabulary"),
    (r"/api/journey/stage1", PUBLIC, "positioning (the audience count is sent by the page)"),
    (r"/api/journey/stage2", PUBLIC, "positioning (the audience count is sent by the page)"),
    (r"/api/planb", NO_STORE, "audit 8 fifth pass: plan B with the vœu's code in the body (POST): never shared-cached"),
    (r"/api/planb/[^/]+", PUBLIC, "plan B for one formation and a coarse profile"),
    (r"/api/carte", PUBLIC, "map: the types of diploma and their mentions (no parameter)"),
    (r"/api/frais", PUBLIC, "sprint A1: fees of at least a threshold printed by the fiches outside the paid contracts (no parameter)"),
    (r"/api/carte/absentes", PUBLIC, "lot 1, PR 12: formations absent from the latest Parcoursup map (no parameter)"),
    (r"/api/carte/avant", PUBLIC, "owner, 2026-12-22: the older formations a new one follows, with their published rates (one code, no profile)"),
    (r"/api/carte/couche", PUBLIC, "sprint Q3: the whole neutral layer of the map in one compact answer (no parameter)"),
    (r"/api/carte/formations", PUBLIC, "map: the neutral layer of a type of diploma (no profile, no position)"),
    (r"/api/carte/chiffres", NO_STORE, "map (R9): the figures of the cards on screen; their codes tell the student's town (audit 10): POST, never kept"),
    (r"/api/carte/zones", PUBLIC, "map: zones of Mon parcours for a coarse profile (the audience count is sent by the page)"),
    (r"/api/comprendre", PUBLIC, "how far the lists were called and when the offers came, per type of diploma (no parameter)"),
    (r"/api/diplome/[^/]+/[^/]+", PUBLIC, "diploma page for the app (owner, 2026-12-05): the indexable page's html, no profile"),
    (r"/api/diplomes", PUBLIC, "list of the diploma pages for the app (owner, 2026-12-05), no parameter"),
    (r"/api/observatoire", PUBLIC, "observatoire: national trends, demand per académie, same-académie admits (no parameter)"),
    (r"/api/selectivite", PUBLIC, "selectivity matrix of a type of diploma (no profile)"),
    (r"/api/reorientation", PUBLIC, "sprint 21: formations of a type for a candidate outside terminale (no profile, no position)"),
    (r"/api/liste/verifier", NO_STORE, "sprint 5: checks on the student's personal list: never kept by a shared cache"),
    (r"/api/apres-juin/voeux", NO_STORE, "PR 19: the names of the student's personal list: never kept by a shared cache"),
    (r"/api/apprentissage/voeux", NO_STORE, "PR 18: the student's personal list of apprenticeship offers: never kept by a shared cache"),
    (r"/api/reorientation/voeux", NO_STORE, "sprint 21: the student's list read outside terminale (a personal list: never shared-cached)"),
    (r"/api/jpo/liste", NO_STORE, "PR 16: the open days of the student's personal list: never kept by a shared cache"),
    (r"/api/jpo/liste\.ics", NO_STORE, "PR 16: the same dates of the student's list as an .ics file (a personal list)"),
    (r"/api/jpo/agenda", PUBLIC, "PR 16: every open day of the season (no parameter: the town and the distance stay in the browser)"),
    (r"/api/apres-juin", PUBLIC, "PR 19: after 1 June, official sentences and a measured share (no parameter)"),
    (r"/api/calendrier", PUBLIC, "sprint 22: the official campaign calendar (no parameter)"),
    (r"/api/calendrier\.ics", PUBLIC, "sprint 22: the same calendar as an .ics file (no parameter)"),
    (r"/api/interets", PUBLIC, "interests -> jobs -> families of diplomas (no parameter: the ticks stay in the browser)"),
    (r"/api/metiers-apres", PUBLIC, "owner, 2026-12-28: the jobs after each diploma (no parameter)"),
    (r"/api/metiers-apres/codes", PUBLIC, "the diploma of each formation, whole (no parameter)"),
    (r"/api/metiers", PUBLIC, "job catalogue (no parameter: searched in the browser)"),
    (r"/api/reconnaissance", PUBLIC, "sprint V1: the State-label badge and tuition of every read fiche (no parameter)"),
    (r"/api/transports", PUBLIC, "owner 2026-11-18: TGV fares, stations, fuel prices for the trip computed in the browser (no parameter)"),
    (r"/api/communes", PUBLIC, "sprint V2: every commune and its centre, for the distance computed in the browser (no parameter)"),
    (r"/api/metier/[^/]+", PUBLIC, "one job and the formations preparing it"),
    (r"/api/contact", NO_STORE, "sprint Q1: a message from the contact form (POST)"),
    (r"/api/contact/messages", NO_STORE, "sprint Q1: the messages received (owner only, token)"),
    (r"/api/contact/messages/[^/]+", NO_STORE, "sprint Q1: deleting one message (owner only, token)"),
    (r"/api/page/[^/]+", PUBLIC, "sprint Q1: a trust and compliance page (legal.py, no parameter)"),
    (r"/a-propos|/contact|/mentions-legales|/confidentialite|/accessibilite|/aide|/nos-chiffres|/robustesse|/robustesse-technique", PAGE, "sprint Q1: trust and compliance pages; Q4: help page; nos-chiffres (owner, 2026-11-16); robustesse method (owner, 2026-11-17)"),
    (r"/static/.+", "asset", "front-end files"),
]
_COMPILED = [(re.compile(f"^{p}$"), pol, why) for p, pol, why in POLICY]


def policy(path: str) -> tuple[str | None, str] | None:
    """(policy, why) of the first matching route, or None when no route matches."""
    for rx, pol, why in _COMPILED:
        if rx.match(path):
            return pol, why
    return None


def header(method: str, path: str, query_v: str | None, status: int, current_version: str, fine: bool = False,
           amorce: bool = False) -> str | None:
    """The Cache-Control to set, or None to leave the response as it is. `fine`: the query carries the student's average;
    `amorce`: the map's empty early answer (AMORCE)."""
    if method not in ("GET", "HEAD"):
        return NO_STORE
    p = policy(path)
    if p is None:
        return NO_STORE                     # unknown route (404 included): never cached
    pol = p[0]
    if pol is None:
        return None
    if status not in (200, 304) or (fine and pol != "asset"):     # Q3: a 304 keeps the stored answer's policy
        return NO_STORE
    if pol == "asset":
        return IMMUTABLE if query_v and query_v == current_version else SHORT
    return AMORCE if amorce and pol == PUBLIC else pol
