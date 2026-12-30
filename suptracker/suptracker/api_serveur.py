"""What every request goes through: the error count, the cache policy, the private POST, the security headers, the error answers, and
the two probes. Loaded last: the outermost middleware is the last one declared.
"""
from __future__ import annotations

import json
import logging
from urllib.parse import quote

import duckdb
from fastapi import Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from starlette.concurrency import run_in_threadpool

from . import analytics as A
from . import cache as CACHE
from . import seo as SEO
from . import securite as SEC
from .api_socle import app, _base, _con, _db_path, DUCK_MEMORY, _lu, OCCUPE, _occupe, WarehouseMissing
from .api_formations import _record
from .api_pages import _asset_version, _html_404, _shell


def _signature(exc, statut: int, request: Request) -> str:
    """The route's template (`/api/formation/{cod}`), never the address asked."""
    return A.signature_erreur(exc, statut, getattr(request.scope.get("route"), "path", None))


@app.middleware("http")
async def _count_server_errors(request: Request, call_next):
    try:
        resp = await call_next(request)
    except Exception as e:
        # the visitor left before the answer (Starlette's own words for it): nobody reads it, and it is no error of the site
        if isinstance(e, RuntimeError) and str(e) == "No response returned." and await request.is_disconnected():
            return Response(status_code=499)
        await run_in_threadpool(A.record_server_error, False, _signature(e, 500, request))
        raise
    if resp.status_code >= 500:
        await run_in_threadpool(A.record_server_error, resp.status_code == 503 and "retry-after" in resp.headers,
                                _signature(None, resp.status_code, request))
    return resp


@app.middleware("http")
async def _cache_policy(request: Request, call_next):
    """Sprint 10: one explicit Cache-Control per route (suptracker/cache.py)."""
    resp = await call_next(request)
    h = CACHE.header(request.method, request.url.path, request.query_params.get("v"), resp.status_code,
                     _asset_version(), fine="moyenne" in request.query_params or getattr(request.state, "hors_partage", False),
                     amorce=request.url.path == "/api/carte/zones" and request.query_params.get("lecture") == "prete")
    if h is not None:
        resp.headers["Cache-Control"] = h
    return resp


class _HeadOnly(Response):
    """A HEAD answer: the GET answer's status and headers exactly (Content-Length, Content-Encoding and the rest describe
    the representation a GET would get), and no body."""

    def __init__(self, status_code: int, raw_headers: list):
        self.status_code, self.background, self.raw_headers, self.body = status_code, None, list(raw_headers), b""

    async def __call__(self, scope, receive, send):
        await send({"type": "http.response.start", "status": self.status_code, "headers": self.raw_headers})
        await send({"type": "http.response.body", "body": b""})


# Sprint 1, PR 1.2 (owner, 2026-11-29): the student's personal lists never travel in an address. The host keeps the requested
# address, search parameters included, in its technical logs (an hour on the current plan) beside the IP address: a list of
# vœux there is personal data of a minor. The page asks these routes with POST {"params": "<the same query string>"}; the
# server reads it exactly as the GET (the routes do not change; a GET still works for scripts and the red teams). Never for a
# shared-cached route (its coarse profile is what makes it cacheable: said on the privacy page).
PRIVE_ROUTES = ("/api/voeux", "/api/voeux/completer", "/api/reorientation/voeux", "/api/apres-juin/voeux",
                "/api/apprentissage/voeux", "/api/liste/verifier", "/api/jpo/liste", "/api/jpo/liste.ics",
                "/api/compare", "/api/projet/liste",      # sprint A4: the comparator's basket and the projets' list too
                "/api/planb",                             # audit 8 fifth pass: a vœu's code beside the profile, never in an address
                # audit 10, PR 7: the cards' codes are the formations NEAREST the town the student gave, the first ones being in it,
                # and the typed words may hold a name: neither is left in the host's log of addresses beside the IP
                "/api/carte/chiffres", "/api/search/codes")
PRIVE_MAX = 2000


ADRESSE = "".join(map(chr, range(33, 127)))          # what an address may hold as it is, « % » included: nothing is written twice


@app.middleware("http")
async def _prive(request: Request, call_next):
    if request.method != "POST" or request.url.path not in PRIVE_ROUTES:
        return await call_next(request)
    if (request.headers.get("content-type") or "").split(";")[0].strip().lower() != "application/json":
        return JSONResponse({"detail": "corps JSON attendu"}, status_code=415)
    # audit 11, PR 7: read up to the limit and no further (the whole body was kept in memory before its size was looked at)
    raw = await _lu(request, PRIVE_MAX + 50)
    try:
        params = json.loads(raw) if raw is not None else None
    except ValueError:
        params = None
    params = params.get("params") if isinstance(params, dict) else None
    if not isinstance(params, str) or len(params) > PRIVE_MAX:
        return JSONResponse({"detail": "paramètres invalides"}, status_code=422)
    request.scope["method"] = "GET"
    # an address is ASCII: a letter the client left as it is (« médecine ») is written the way the page writes it. The server's own
    # layer cut the connection on it (load test, 26 December 2026)
    request.scope["query_string"] = quote(params, safe=ADRESSE).encode("ascii")
    return await call_next(request)


@app.middleware("http")
async def _security(request: Request, call_next):
    """Sprint Q2: the security headers on EVERY answer, errors included (securite.py); HEAD answered as GET without a body
    (except the search, which records an event); an unhandled error is logged and answered 500 with the same headers."""
    path = request.url.path
    head = request.method == "HEAD" and SEC.head_as_get(path)
    if head:
        request.scope["method"] = "GET"
    try:
        resp = await call_next(request)
    except Exception:  # noqa: BLE001 - logged; the visitor gets a plain 500 that still carries the headers
        logging.getLogger("suptracker").exception("unhandled error on %s", path)
        resp = PlainTextResponse("Internal Server Error", status_code=500)
    if head:
        if hasattr(resp, "body_iterator"):          # a streamed GET answer: computed, its body is not sent
            async for _ in resp.body_iterator:
                pass
        resp = _HeadOnly(resp.status_code, resp.raw_headers)    # the GET's headers kept as they are (Codex)
    for k, v in SEC.headers_for(path, SEC.is_https(request.url.scheme, request.headers)).items():
        resp.headers[k] = v
    return resp


@app.exception_handler(404)
async def _not_found(request: Request, exc):
    """Sprint 17: an unknown page address answers an HTML 404 with noindex; the API keeps its JSON errors."""
    if request.url.path.startswith(("/api/", "/static/")):
        return JSONResponse({"detail": getattr(exc, "detail", "Not Found")}, status_code=404)
    return _html_404(request, "Cette page n'existe pas.")


@app.exception_handler(WarehouseMissing)
def _warehouse_missing(_: Request, exc: WarehouseMissing):
    return JSONResponse({"detail": "Entrepôt de données en cours de construction ou absent. "
                         "Réessayez dans quelques minutes."}, status_code=503)


@app.exception_handler(duckdb.OutOfMemoryException)
def _memoire_pleine(request: Request, exc: duckdb.OutOfMemoryException):
    """Audit 11 (24 to 30 lists read at once on one instance): DuckDB's own memory limit is a full site, not a broken one. On every
    route, the « très demandé » answer the page asks again by itself, never a 500; a page opened from a search engine gets a readable
    one. The reads that treat an error as « an older warehouse » let this one through (redteam_janvier JA11)."""
    logging.getLogger("suptracker").error("%s: DuckDB memory limit %s reached", request.url.path, DUCK_MEMORY)
    if request.url.path.startswith(("/api/", "/static/", "/readyz")):
        return _occupe()
    head = SEO.head_tags(f"Site très demandé | {SEO.SITE}", OCCUPE, _base(request) + "/", False, None)
    return Response(SEO.page(_shell(), head, SEO.occupe_body(OCCUPE)), status_code=503, media_type="text/html", headers={"Retry-After": "5"})


@app.api_route("/healthz", methods=["GET", "HEAD"])
def healthz():
    """Liveness: the process is up. `ready` tells whether the warehouse is queryable."""
    return {"status": "ok", "ready": _db_path().exists()}


@app.api_route("/readyz", methods=["GET", "HEAD"])
def readyz():
    """Asked every 5 minutes by the outside probe (docs/incident.md). It reads one real formation of the latest campaign, the search
    engines' page and the tables of the site's own record, not a bare `SELECT 1`: data that no longer read turn it red in minutes. The answer names
    nothing and counts no visit."""
    try:
        con = _con().cursor()                       # WarehouseMissing -> 503 until the build has finished
        cod = con.execute("""SELECT min(cod_aff_form) FROM core.formation_year
                             WHERE session = (SELECT max(session) FROM core.formation_year)""").fetchone()[0]
        r = SEO.formation(con, cod)
        lue = bool(r) and bool(r["g_ea_lib_vx"]) and cod in SEO.formation_body(r)
        rec = _record(cod, None)                    # the site's own record (its whole answer would cost five times more, 288 times a day)
        lue = lue and bool(con.execute("SELECT count(*) FROM mart.peer_rank WHERE session = ? AND cod_aff_form = ?",
                                       [rec["session"], cod]).fetchone()[0])
    except duckdb.OutOfMemoryException:             # « très demandé », 503 with Retry-After: the handler above
        raise
    except WarehouseMissing:                        # not built yet: its own handler
        raise
    except Exception:  # noqa: BLE001 - whatever the failure, the answer is the same; the host's log says which
        logging.getLogger("suptracker").exception("/readyz: a formation could not be read")
        lue = False
    return {"status": "ready"} if lue else JSONResponse({"status": "unreadable"}, status_code=503)
