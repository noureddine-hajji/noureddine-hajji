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
INDICATEURS = ("stat-offres", "stat-demandeurs", "stat-dynamique-emploi", "stat-embauches", "stat-perspective-employeur")
PERIODES = ("ANNEE", "TRIMESTRE", "MOIS")
PAUSE = 0.12                                     # seconds between two calls of the sweep (the API counts calls per second)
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


def balayage(client, h: dict, types_nomen: list) -> dict:
    """Each indicator tried with every period type, first without a nomenclature then with each nomenclature type: the
    status of every try, and the first answer that carries records (its fields and three records)."""
    import time
    out = {}
    for ind in INDICATEURS:
        essais, trouve = [], None
        for per in PERIODES:
            for nom in (None, *types_nomen):
                corps = {**CORPS, "codeTypePeriode": per, **({"codeTypeNomenclature": nom} if nom else {})}
                r = client.post(f"{BASE}/indicateur/{ind}", headers=h, json=corps)
                time.sleep(PAUSE)
                essais.append([per, nom, r.status_code])
                if r.status_code == 200 and trouve is None:
                    sm = summary(r)
                    if sm.get("nb") or sm.get("champs"):
                        trouve = {"corps": corps, **sm}
                if r.status_code == 429:
                    time.sleep(2)
        out[ind] = {"reussi": trouve, "essais_200": [e for e in essais if e[2] == 200],
                    "statuts": sorted({e[2] for e in essais})}
    return out


def token(client, cid: str, secret: str, scopes=SCOPES) -> tuple[str | None, list]:
    log = []
    for scope in scopes:
        r = client.post(TOKEN_URL, data={"grant_type": "client_credentials", "client_id": cid, "client_secret": secret,
                                         "scope": scope})
        err = None
        try:
            err = r.json().get("error")
        except ValueError:
            pass
        accorde = None
        try:
            accorde = r.json().get("scope")     # the scopes the server really granted (no secret in it)
        except ValueError:
            pass
        log.append({"scope": scope, "status": r.status_code, "error": err, "accorde": accorde})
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
                nomen = records(client.get(BASE + "/referentiel/nomenclatures", headers=h).json())
                carac = records(client.get(BASE + "/referentiel/caracteristiques", headers=h).json())
                out["nomenclatures"] = nomen                     # 149 short rows: every type of breakdown the API knows
                out["types_caracteristique"] = sorted({c.get("codeTypeCaracteristique") for c in carac})
                out["indicateurs"] = balayage(client, h, sorted({n.get("codeTypeNomenclature") for n in nomen}))
    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, ensure_ascii=False, indent=1)
    for s in (cid, secret):
        if s and s in text:                      # never write a key, whatever an answer echoed
            text = text.replace(s, "[masqué]")
    (p / "sonde.json").write_text(text + "\n", encoding="utf-8")
    print(json.dumps({"jeton": out.get("jeton"), "erreur": out.get("erreur"),
                      "indicateurs": {k: v.get("statuts") for k, v in out.get("indicateurs", {}).items()}}, ensure_ascii=False))
    return 0 if "indicateurs" in out else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "data/francetravail"))
