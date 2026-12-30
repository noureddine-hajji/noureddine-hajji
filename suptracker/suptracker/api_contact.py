"""The contact form and the owner's reading of the messages."""
from __future__ import annotations

import json

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from . import contact as CT
from . import securite as SEC
from .api_socle import app, _hdrs, _lu
from .api_audience import _owner


# ---------------------------------------------------------------- sprint Q1: contact form and trust pages (contact.py, legal.py)
async def _small_body(request: Request, cap: int) -> bytes:
    body = await _lu(request, cap)
    if body is None:
        raise HTTPException(413, "Message trop long.")
    return body


@app.post("/api/contact", status_code=201)
async def contact_post(request: Request):
    """A message from the contact form. Nothing about the sender is stored but what the form holds (contact.py);
    a message that could not be stored is an error (503), never a fake success. No audience event.
    Sprint Q2: a post another site makes in the visitor's browser is refused (403), and so is a body that is not JSON (415)."""
    if SEC.cross_site(request.headers, request.headers.get("x-forwarded-host") or request.headers.get("host")):
        return JSONResponse({"detail": "Envoi refusé : ce formulaire ne s'envoie que depuis SupCompass."}, status_code=403)
    if not SEC.json_body(request.headers):
        return JSONResponse({"detail": "Le formulaire envoyé est mal formé."}, status_code=415)
    body = await _small_body(request, CT.MAX_BODY)
    try:
        payload = json.loads(body or b"null")
    except ValueError:
        payload = None
    try:   # the store is reached over HTTP (Redis REST): never on the event loop (Codex)
        mid = await run_in_threadpool(CT.submit, payload, _hdrs(request))
    except CT.Invalid as e:
        return JSONResponse({"detail": str(e), "field": e.field}, status_code=422)
    except CT.Limited as e:
        return JSONResponse({"detail": str(e)}, status_code=429)
    except Exception:  # noqa: BLE001 - the store is unreachable: say the message was NOT sent
        return JSONResponse({"detail": "Message non envoyé : le service est momentanément indisponible. Réessayez plus tard."},
                            status_code=503)
    return {"ok": True, "id": mid}


@app.get("/api/contact/messages")
def contact_messages(request: Request):
    """The messages received (owner only, stats token)."""
    _owner(request)
    try:
        msgs = CT.messages()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"Stockage des messages injoignable : {type(exc).__name__}") from None
    return JSONResponse({"messages": msgs, "retention_days": CT.RETENTION_DAYS, "store": CT.store().kind},
                        headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})


@app.delete("/api/contact/messages/{mid}")
def contact_delete(mid: str, request: Request):
    _owner(request)
    try:
        ok = CT.remove(mid)
    except CT.Invalid:
        raise HTTPException(422, "identifiant de message invalide") from None
    if not ok:
        raise HTTPException(404, "message introuvable")
    return {"ok": True}
