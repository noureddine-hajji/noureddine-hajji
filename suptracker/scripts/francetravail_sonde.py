"""Probe of the France Travail « Marché du travail » API (owner 2026-12-14: the owner subscribed to it and stored the two
application keys as GitHub secrets; api.francetravail.io is blocked in the development sandbox, so this runs in a workflow).
    FT_CLIENT_ID=... FT_CLIENT_SECRET=... python scripts/francetravail_sonde.py data/francetravail
It asks for a token (client credentials), then calls the referentials and the indicators the API is known to serve for ONE
national job (M1607, secretary) and writes data/francetravail/sonde.json: per call the HTTP status, the field names, the number
of records and at most three records. Nothing it writes reaches the site; it only tells what the API really serves before any
module reads it (CLAUDE.md « Check the data first »).
Secrets: the keys are read from the environment only, never written, never printed; the token is never written; a token error
is recorded by its status and its « error » code alone (never the body, which could echo the client id).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

TOKEN_URL = "https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=%2Fpartenaire"
BASE = "https://api.francetravail.io/partenaire/stats-offres-demandes-emploi/v1"
SCOPES = ("api_stats-offres-demandes-emploiv1 offresetdemandesemploi", "api_stats-offres-demandes-emploiv1")
REFERENTIELS = ("/referentiel/types-territoire", "/referentiel/territoires/NAT", "/referentiel/types-activite",
                "/referentiel/activites/ROME", "/referentiel/types-periode", "/referentiel/nomenclatures",
                "/referentiel/caracteristiques")
INDICATEURS = ("stat-offres", "stat-demandeurs", "stat-dynamique-emploi", "stat-embauches", "stat-perspective-employeur",
               "stat-tension", "stat-tensions", "salaire-rome-fap", "stat-demandeurs-entrants")
CORPS = {"codeTypeTerritoire": "NAT", "codeTerritoire": "FR", "codeTypeActivite": "ROME", "codeActivite": "M1607",
         "codeTypePeriode": "ANNEE"}
MAX_RECORDS = 3


def records(payload):
    """The list of records an answer carries (the API wraps them under one key, or answers a list)."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for v in payload.values():
            if isinstance(v, list):
                return v
    return []


def summary(resp) -> dict:
    """What one answer tells: status, top-level fields, record count, first records (no header, no token)."""
    out = {"status": resp.status_code}
    try:
        payload = resp.json()
    except ValueError:
        out["texte"] = resp.text[:300]
        return out
    out["champs"] = sorted(payload) if isinstance(payload, dict) else "liste"
    recs = records(payload)
    out["nb"] = len(recs)
    out["exemples"] = recs[:MAX_RECORDS]
    if not recs and isinstance(payload, dict):
        out["reponse"] = {k: v for k, v in list(payload.items())[:12]}
    return out


def token(client, cid: str, secret: str) -> tuple[str | None, list]:
    log = []
    for scope in SCOPES:
        r = client.post(TOKEN_URL, data={"grant_type": "client_credentials", "client_id": cid, "client_secret": secret,
                                         "scope": scope})
        err = None
        try:
            err = r.json().get("error")
        except ValueError:
            pass
        log.append({"scope": scope, "status": r.status_code, "error": err})
        if r.status_code == 200:
            return r.json().get("access_token"), log
    return None, log


def main(out_dir: str) -> int:
    import os
    import httpx
    cid, secret = os.environ.get("FT_CLIENT_ID", ""), os.environ.get("FT_CLIENT_SECRET", "")
    out = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "base": BASE, "corps": CORPS}
    if not cid or not secret:
        out["erreur"] = "secrets FRANCE_TRAVAIL_CLIENT_ID / FRANCE_TRAVAIL_CLIENT_SECRET absents"
    else:
        with httpx.Client(timeout=30, follow_redirects=False) as client:
            tok, out["jeton"] = token(client, cid, secret)
            if tok:
                h = {"Authorization": f"Bearer {tok}", "Accept": "application/json"}
                out["referentiels"] = {p: summary(client.get(BASE + p, headers=h)) for p in REFERENTIELS}
                out["indicateurs"] = {i: summary(client.post(f"{BASE}/indicateur/{i}", headers=h, json=CORPS))
                                      for i in INDICATEURS}
    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, ensure_ascii=False, indent=1)
    for s in (cid, secret):
        if s and s in text:                      # never write a key, whatever an answer echoed
            text = text.replace(s, "[masqué]")
    (p / "sonde.json").write_text(text + "\n", encoding="utf-8")
    print(json.dumps({"jeton": out.get("jeton"), "erreur": out.get("erreur"),
                      "indicateurs": {k: v.get("status") for k, v in out.get("indicateurs", {}).items()}}, ensure_ascii=False))
    return 0 if "indicateurs" in out else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "data/francetravail"))
