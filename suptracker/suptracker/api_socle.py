"""The server's base: the warehouse's connection and its limits, the app itself, and what several domains share (the profile's
parameters, the bodies as bytes, the « very busy » answer).
"""
from __future__ import annotations

import json
import math
import os
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Annotated

import duckdb
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.requests import ClientDisconnect

from . import analytics as A
from . import config
from . import journey as J
from . import cache as CACHE
from . import precomp as PC
from . import seo as SEO
from . import carte as CA
from . import voies as VO

STATIC = Path(__file__).parent / "static"


class WarehouseMissing(RuntimeError):
    pass


def _db_path() -> Path:
    return Path(os.environ.get("SUPTRACKER_DB", config.DB_PATH))


@lru_cache(maxsize=1)  # failures are not cached, so the app picks the warehouse up once it is built
def _con() -> duckdb.DuckDBPyConnection:
    db = _db_path()
    if not db.exists():
        raise WarehouseMissing(f"warehouse {db} not found: run python -m suptracker.build")
    con = duckdb.connect(str(db), read_only=True)
    _duck_limits(con)
    _DUCK["epoch"] += 1          # a new connection (a test switching warehouse or code): nothing kept before it is served
    return con


# ---- sprint A2 « Tenir le pic »: DuckDB's own limits. By default it takes 80 % of the machine's memory and spills to a folder
# beside the database, which is read-only on Vercel: a query too large for the function would be killed with it. The limit is
# well above what the site's queries use (the heaviest answer, every zone of the map, runs under 160 MB, two at once under 256 MB of DuckDB's own accounting, not the process's memory: red team TP4); over it a
# query spills to the system's temporary folder, and fails alone if that is not enough. $SUPTRACKER_DUCKDB_MEMORY overrides it.
def _duck_memory(value: str | None, default: str = "512MB") -> str:
    """A memory size DuckDB reads (« 512MB », « 1GB »), else the default: never an arbitrary string in a SET statement."""
    import re
    v = (value or "").strip().upper()
    if not re.fullmatch(r"[1-9]\d{0,4}(MB|GB)", v):
        return default
    mb = int(v[:-2]) * (1024 if v.endswith("GB") else 1)
    return v if 64 <= mb <= 64 * 1024 else default          # under 64 MB the site's own queries would fail


DUCK_MEMORY = _duck_memory(os.environ.get("SUPTRACKER_DUCKDB_MEMORY"))
# shown: how DuckDB prints DUCK_MEMORY back (« 488.2 MiB »), learnt on the first connection; epoch: the number of connections
# this process has opened (one in production; a test opens one per warehouse or per seeded bug)
_DUCK = {"shown": None, "epoch": 0}


def _duck_tmp() -> str:
    import tempfile
    return str(Path(tempfile.gettempdir()) / "suptracker-duckdb")


def _duck_limits(con) -> None:
    """Sets the memory limit and the spill folder on this database instance unless they already are (the server keeps ONE
    connection per process, `_con`: this runs once). The settings belong to the instance, which a test may share through a
    connection of its own: DuckDB refuses to move a spill folder already in use, the instance then keeps its own."""
    mem, tmp = con.execute("SELECT current_setting('memory_limit'), current_setting('temp_directory')").fetchone()
    if mem != _DUCK["shown"]:
        con.execute(f"SET memory_limit='{DUCK_MEMORY}'")
        _DUCK["shown"] = con.execute("SELECT current_setting('memory_limit')").fetchone()[0]
    want = _duck_tmp()
    if tmp != want:
        try:
            con.execute("SET temp_directory='" + want.replace("'", "''") + "'")
        except duckdb.Error:
            pass


def rows(sql: str, params: list | None = None) -> list[dict]:
    cur = _con().cursor()
    cur.execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    out = []
    for r in cur.fetchall():
        out.append({c: (None if isinstance(v, float) and math.isnan(v) else v) for c, v in zip(cols, r)})
    return out


def fold(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


VALEUR_MAX = 300          # characters of one value; the longest the page sends is the name of a diploma


async def _adresse_connue(request: Request):
    """Audit 12, lot 2: a shared answer is kept by its whole address, so `?x=1`, `?x=2`... each made the server read again and filled
    the CDN with copies. On a public API route, a parameter the route does not have, a repeated one or an endless value is refused
    before any work (422, never kept). The routes that are never shared keep their own rules."""
    route = request.scope.get("route")
    path = request.url.path
    if not path.startswith("/api/") or (CACHE.policy(path) or (CACHE.NO_STORE,))[0] == CACHE.NO_STORE:
        return
    recus = request.query_params.multi_items()
    if not recus:
        return
    connus = {p.alias for p in route.dependant.query_params}
    noms = [k for k, _ in recus]
    if set(noms) - connus or len(noms) != len(set(noms)):
        raise HTTPException(422, "paramètre inconnu ou répété", headers={"Cache-Control": CACHE.NO_STORE})
    if any(len(v) > VALEUR_MAX for _, v in recus):
        raise HTTPException(422, "valeur trop longue", headers={"Cache-Control": CACHE.NO_STORE})
    d = dict(recus)
    if d.get("serie") in ("bt", "bp") and (d.get("spe1") or d.get("spe2")) or d.get("serie", "bg") == "bg" and d.get("voie"):
        # audit 14: specialties of the bac général beside another bac, or the reverse. The page sends neither; the answer did not read
        # them, yet each invented value was computed again and kept apart
        raise HTTPException(422, "profil impossible", headers={"Cache-Control": CACHE.NO_STORE})


def _voie_connue(request: Request, serie: str | None = None, voie: str | None = None, spe1: str | None = None, spe2: str | None = None) -> None:
    """Audit 14: a series or a bac pro specialty nobody publishes is read as « not given », as before (a profile saved before a data
    build may still hold an old one: a 422 would leave the student without a page), but its answer is never shared. Nor is the answer
    to a specialty written another way (« mATHS » is read as « MATHS »: 128 addresses for one answer of 2.6 MB)."""
    if any(x and x not in J.SPECIALTIES for x in (spe1, spe2)):
        request.state.hors_partage = True
    if serie in ("bt", "bp") and voie and VO.valid(_con().cursor(), serie, voie) is None:
        request.state.hors_partage = True


# owner, 2026-12-02 (red team of 2 Dec): no API documentation in production; /docs and /redoc loaded Google fonts and jsDelivr
app = FastAPI(title="SupCompass", version="1.0", docs_url=None, redoc_url=None, openapi_url=None, dependencies=[Depends(_adresse_connue)])
# load test, 26 December 2026: level 6, not the library's 9: 0.06 s instead of 0.26 s of processor for the zones (900 KB), 4 % heavier
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)


async def _lu(request: Request, cap: int) -> bytes | None:
    """The body, or None as soon as it is over `cap` bytes: the announced size is read first, an unreadable one is not trusted.
    None too when the visitor left before the end (a closed tab, a tunnel): nobody reads the answer, and it is no error of the site."""
    dit = request.headers.get("content-length", "")
    if dit.isascii() and dit.isdigit() and int(dit[:12]) > cap:
        return None
    body = b""
    try:
        async for chunk in request.stream():
            body += chunk
            if len(body) > cap:
                return None
    except ClientDisconnect:
        return None
    return body


# Sprint R5 (owner, 2026-11-12): the mention bands a student can pick (rattrapage and TB félicitations included) and the
# optional average (8-20) that places them inside their band (journey.resolve_mention). The average is used for this answer only:
# never stored, never in an audience event (every route that takes it is no-store, cache.py).
MENTION_PATTERN = "^(rattrapage|sansmention|ab|b|tb|tbf)$"
Campagne = Annotated[int | None, Query(ge=config.YEARS[0], le=config.LATEST_YEAR + 1)]   # sprint 4: a campaign the site does not hold is refused, never an empty answer the CDN keeps a day (one more: the fiches come before the ministry's files)
MOYENNE = Query(None, ge=8, le=20)


def _mention(mention: str | None, moyenne: float | None, default: str | None = "ab") -> tuple[str, float | None]:
    """(band, average); with neither, the route's old default mention (an average alone sets its band)."""
    if mention is None and moyenne is None:
        if default is None:
            raise HTTPException(422, "une mention ou une moyenne est requise")
        mention = default
    try:
        return J.resolve_mention(mention, moyenne)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


def _journey_ready():
    try:
        rows("SELECT 1 FROM mart.spe_filiere LIMIT 1")
        rows("SELECT 1 FROM core.taxonomy_link LIMIT 1")
    except duckdb.CatalogException:
        raise HTTPException(503, "Couche « parcours » absente de cet entrepôt : relancer python -m suptracker.build")


def _dkey(spe1: str, spe2: str) -> str:
    a, b = spe1.upper(), spe2.upper()
    if a not in J.SPECIALTIES or b not in J.SPECIALTIES or a == b:
        raise HTTPException(422, "Choisir deux enseignements de spécialité distincts")
    return J.doublette_key(a, b)


def _body(request: Request, con, c: dict) -> Response:
    """An answer built and compressed once per warehouse ({"json", "gzip", "etag"}): a matching If-None-Match is a 304;
    sprint Vitesse: the brotli body stored at build for exactly these JSON bytes (precomp) goes to a browser that accepts
    it, with its own ETag; else gzip, else plain JSON. Every variant decodes to the same bytes."""
    if not PC.accepts_br(request):
        br = None
    elif "br" in c:                                  # a body stored with its warehouse (decision 4): its own brotli, if any
        br = c["br"]
    else:
        br = PC.lookup(con, c["json"])
    etag = c["etag"][:-1] + '-br"' if br is not None else c["etag"]
    if request.headers.get("if-none-match") in (etag, c["etag"]):
        return Response(status_code=304, headers={"ETag": etag, "Vary": "Accept-Encoding"})
    headers = {"ETag": etag, "Vary": "Accept-Encoding"}
    if br is not None:
        headers["Content-Encoding"] = "br"
        return Response(br, media_type="application/json", headers=headers)
    if "gzip" in (request.headers.get("accept-encoding") or "").lower():
        headers["Content-Encoding"] = "gzip"
        return Response(c["gzip"], media_type="application/json", headers=headers)
    if c["json"] is None:                            # a stored body: the plain JSON is its gzip, decompressed (rare client)
        import gzip as _gz
        return Response(_gz.decompress(c["gzip"]), media_type="application/json", headers=headers)
    return Response(c["json"], media_type="application/json", headers=headers)
OCCUPE = "Le site est très demandé en ce moment. Réessayez dans quelques secondes."


def _json_bytes(d) -> bytes:
    """The bytes FastAPI's own JSON answer would send for `d` (same separators, no ASCII escape, NaN refused)."""
    return json.dumps(d, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def _direct(d) -> Response:
    """A large answer made of plain values, sent without FastAPI's own walk through every field: on « Mon parcours » (2 MB) that
    walk took half of the route's time. Same bytes; a value JSON does not know goes through the walk, as before."""
    try:
        body = _json_bytes(d)
    except TypeError:
        body = _json_bytes(jsonable_encoder(d))
    return Response(body, media_type="application/json")


def _occupe() -> JSONResponse:
    return JSONResponse({"detail": OCCUPE}, status_code=503, headers={"Retry-After": "5"})


def _bytes_body(store: dict, con, make) -> dict:
    """A parameter-less answer as bytes ({"json", "gzip", "etag"}), built once per warehouse; _body then sends the brotli body
    the build stored for exactly these bytes (precomp.bodies), else gzip (audit 8 eleventh pass, lot Y)."""
    import gzip
    import hashlib

    def build():
        raw = PC.json_bytes(make(), sort_keys=True)
        return {"json": raw, "gzip": gzip.compress(raw, 6, mtime=0), "etag": '"' + hashlib.sha256(raw).hexdigest()[:20] + '"'}
    return CA.once(store, CA._fingerprint(con), build)


# ---------------------------------------------------------------- audience measurement
def _hdrs(request: Request) -> dict:
    """Request headers plus the socket peer, the IP fallback when no proxy header is set
    (direct uvicorn, Docker without a proxy). Always overwritten, so a client cannot forge it."""
    h = dict(request.headers)
    h[A.PEER_KEY] = request.client.host if request.client else ""
    return h


def _base(request: Request) -> str:
    return SEO.base_url(request.headers.get("x-forwarded-host") or request.headers.get("host"))
