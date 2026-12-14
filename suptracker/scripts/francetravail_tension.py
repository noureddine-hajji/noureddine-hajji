"""The official tension indicator per job, read from the France Travail « Marché du travail » API (owner 2026-12-14: the owner
subscribed to it, stored the application keys as GitHub secrets and confirmed the data may be republished).
    FT_CLIENT_ID=... FT_CLIENT_SECRET=... python scripts/francetravail_tension.py data/francetravail
For every ROME code of the API's own referential, at national level (France), the yearly `stat-perspective-employeur` answer
with the `TYPE_TENSION` breakdown: the main indicator (`PERSPECTIVE`) and its seven components, each with its decimal value
and its level 1-5. Written to data/francetravail/tension_rome.csv (one row per code x component x year) with a log
(tension_rome.json: date, codes asked, codes answered, codes empty, failures). The same is asked for the other activity
types the API knows (`types_activite`), so the Dares families can be compared directly when the API serves them.
Nothing here reaches the site; the comparison with the Dares publication is done before any module reads it.
Secrets: read from the environment only, never written or printed; the token is never written.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from francetravail_sonde import BASE, records, token  # noqa: E402

TYPES_ACTIVITE = ("ROME", "FAP", "FAP2021", "FAP225", "FAP228", "FAP87")
CORPS = {"codeTypeTerritoire": "NAT", "codeTerritoire": "FR", "codeTypePeriode": "ANNEE",
         "codeTypeNomenclature": "TYPE_TENSION"}
INTERVALLE = 0.11            # seconds between the starts of two calls: the API allows 10 calls a second (owner 2026-12-14)
_dernier = [0.0]


def attendre() -> None:
    """Wait until INTERVALLE has passed since the previous call started, whatever the call (token, referential, indicator)."""
    reste = _dernier[0] + INTERVALLE - time.monotonic()
    if reste > 0:
        time.sleep(reste)
    _dernier[0] = time.monotonic()
CHAMPS = ("type_activite", "code", "libelle", "annee", "composante", "libelle_composante", "valeur", "niveau", "date_maj")


def rows_of(rec: dict, type_act: str) -> list:
    """One CSV row per record of an answer (a record = one component for one year)."""
    return [{"type_activite": type_act, "code": r.get("codeActivite"), "libelle": r.get("libActivite"),
             "annee": r.get("codePeriode"), "composante": r.get("codeNomenclature"),
             "libelle_composante": r.get("libNomenclature"), "valeur": r.get("valeurPrincipaleDecimale"),
             "niveau": r.get("valeurPrincipaleNombre"), "date_maj": r.get("datMaj")} for r in rec]


def ask(client, h: dict, type_act: str, code: str):
    """The records for one code; a 429 waits and asks again (three times at most)."""
    for essai in range(4):
        attendre()
        r = client.post(f"{BASE}/indicateur/stat-perspective-employeur", headers=h,
                        json={**CORPS, "codeTypeActivite": type_act, "codeActivite": code})
        if r.status_code == 429:
            time.sleep(2 * (essai + 1))
            continue
        if r.status_code == 204:
            return r.status_code, []
        if r.status_code != 200:
            return r.status_code, None
        return 200, [x for p in records(r.json()) for x in (p.get("listeValeursParPeriode") or [p])]
    return 429, None


def main(out_dir: str) -> int:
    import os
    import httpx
    cid, secret = os.environ.get("FT_CLIENT_ID", ""), os.environ.get("FT_CLIENT_SECRET", "")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    log = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "base": BASE, "corps": CORPS, "types": {}}
    if not cid or not secret:
        print("secrets FRANCE_TRAVAIL_CLIENT_ID / FRANCE_TRAVAIL_CLIENT_SECRET absents")
        return 1
    rows = []
    with httpx.Client(timeout=60, follow_redirects=False) as client:
        tok, log["jeton"] = token(client, cid, secret)
        if not tok:
            (out / "tension_rome.json").write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            return 1
        h = {"Authorization": f"Bearer {tok}", "Accept": "application/json"}
        t0 = time.time()
        for type_act in TYPES_ACTIVITE:
            attendre()
            ref = client.get(f"{BASE}/referentiel/activites/{type_act}", headers=h)
            if ref.status_code != 200:
                log["types"][type_act] = {"referentiel": ref.status_code}
                continue
            codes = [(a.get("codeActivite"), a.get("libelleActivite")) for a in records(ref.json())]
            st = {"referentiel": 200, "codes": len(codes), "repondus": 0, "vides": [], "echecs": []}
            for code, _lib in codes:
                if time.time() - t0 > 50 * 60:          # a token lives about an hour: ask a new one before it ends
                    tok, _ = token(client, cid, secret)
                    h["Authorization"] = f"Bearer {tok}"
                    t0 = time.time()
                status, rec = ask(client, h, type_act, code)
                if rec is None:
                    st["echecs"].append([code, status])
                elif not rec:
                    st["vides"].append(code)
                else:
                    st["repondus"] += 1
                    rows += rows_of(rec, type_act)
            log["types"][type_act] = st
    with open(out / "tension_rome.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CHAMPS)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["type_activite"], str(r["code"]), str(r["annee"]), str(r["composante"]))))
    log["lignes"] = len(rows)
    text = json.dumps(log, ensure_ascii=False, indent=1)
    for s in (cid, secret):
        if s and s in text:
            text = text.replace(s, "[masqué]")
    (out / "tension_rome.json").write_text(text + "\n", encoding="utf-8")
    print(json.dumps({k: {kk: (len(vv) if isinstance(vv, list) else vv) for kk, vv in v.items()}
                      for k, v in log["types"].items()}, ensure_ascii=False), len(rows))
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "data/francetravail"))
