"""The audience count, and the owner's token that opens it."""
from __future__ import annotations

import hmac
import json
import os
import threading
import time

from fastapi import BackgroundTasks, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from . import analytics as A
from . import contact as CT
from . import securite as SEC
from .api_socle import app, _hdrs, _lu, rows


@app.get("/api/sante/vitesse")
def sante_vitesse():
    """Sprint « fiabilité et vitesse », PR B: has the speed real visitors live got worse? Verdicts only (bon / moyen / lent /
    insuffisant) of the last two days against the seven before, per device class: no count, no page, no visitor. Read by the
    monitor (scripts/monitor.py), which opens the « Site en panne ou dégradé » issue on a degradation. Fails open."""
    try:
        try:
            return A.vitals_health()
        except Exception:  # noqa: BLE001 - one slow answer of the store is not an outage: asked once more before the alarm
            return A.vitals_health()
    except Exception:  # noqa: BLE001 - never an error page; audit 10, PR 13: said, so the monitor turns red (it read « store off »)
        return {"mesure": False, "magasin": "injoignable"}


@app.post("/api/e", status_code=204)
async def event(request: Request, bg: BackgroundTasks):
    """Beacon from the front-end (see suptracker/analytics.py for what is, and is not, kept)."""
    if SEC.cross_site(request.headers, request.headers.get("x-forwarded-host") or request.headers.get("host")):
        raise HTTPException(403, "cross-site request refused")
    body = await _lu(request, A.MAX_BODY)
    if body is None:
        raise HTTPException(413, "payload too large")
    try:
        t, props = A.validate_client_event(json.loads(body or b"null"))
    except (ValueError, A.Rejected):
        await run_in_threadpool(A.record_invalid, _hdrs(request))
        raise HTTPException(422, "invalid event") from None
    bg.add_task(A.record, t, props, _hdrs(request))
    return Response(status_code=204)


def _fiche_labels(cods: list[str]) -> dict:
    try:
        rs = rows("""SELECT cod_aff_form, g_ea_lib_vx, fil_lib_voe_acc, ville_etab FROM core.formation_year
                     WHERE cod_aff_form IN (SELECT unnest(?)) QUALIFY row_number() OVER
                     (PARTITION BY cod_aff_form ORDER BY session DESC) = 1""", [cods])
    except Exception:  # noqa: BLE001 - the dashboard still works without the warehouse
        return {}
    return {r["cod_aff_form"]: {"etablissement": r["g_ea_lib_vx"], "filiere": r["fil_lib_voe_acc"],
                                "ville": r["ville_etab"]} for r in rs}


@app.get("/api/stats")
def stats(request: Request, days: int = Query(30, ge=7, le=180)):
    """Audience dashboard data. Requires `Authorization: Bearer $SUPTRACKER_STATS_TOKEN`."""
    _owner(request)
    try:
        data = A.summarize(days, labels=_fiche_labels)
    except Exception as exc:  # noqa: BLE001 - e.g. the analytics store is unreachable
        raise HTTPException(502, f"Stockage des mesures injoignable : {type(exc).__name__}") from None
    return JSONResponse(data, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})


# audit 11, PR 7: the owner's token opens the messages: ten wrong tries by one address in a quarter of an hour, then a wait. Counted in
# the server's memory only (the address is never written, and is forgotten after that quarter of an hour)
ESSAIS_MAX, ESSAIS_S, ESSAIS_ADRESSES = 10, 900, 1000
_ESSAIS: dict[str, list[float]] = {}
_ESSAIS_LOCK = threading.Lock()


def _owner(request: Request) -> None:
    token = os.environ.get("SUPTRACKER_STATS_TOKEN", "")
    if len(token) < 16:
        raise HTTPException(503, "Tableau de bord désactivé : définissez SUPTRACKER_STATS_TOKEN "
                                 "(au moins 16 caractères) dans les variables d'environnement.")
    qui, now = CT.cap_address(A.client_ip(_hdrs(request)) or ""), time.monotonic()   # an IPv6 home holds a whole /64: one visitor
    with _ESSAIS_LOCK:
        for k in [k for k, v in _ESSAIS.items() if now - v[-1] > ESSAIS_S]:
            del _ESSAIS[k]
        if sum(1 for t in _ESSAIS.get(qui, ()) if now - t <= ESSAIS_S) >= ESSAIS_MAX:
            raise HTTPException(429, "Trop d'essais : réessayez dans un quart d'heure.", headers={"Retry-After": str(ESSAIS_S)})
    given = request.headers.get("authorization", "")
    if not given.startswith("Bearer ") or not hmac.compare_digest(given[7:].strip().encode(), token.encode()):
        with _ESSAIS_LOCK:                                   # a request without a token guesses nothing: not counted
            if given and (qui in _ESSAIS or len(_ESSAIS) < ESSAIS_ADRESSES):
                _ESSAIS[qui] = [*_ESSAIS.get(qui, ())[-ESSAIS_MAX:], now]
        raise HTTPException(401, "Jeton invalide")
