"""Every ROME 4.0 job sheet from the France Travail « ROME 4.0 – Métiers » API (owner 2026-12-14: « oui fait »).

The Substitutions API lists no job sheet replacement (0 METIER rows on 2026-12-14): the ROME v3 sheets still exist and
the reform added new sheets beside them, so no official new -> old sheet table exists. Each sheet's professional domain
and ISCO code are what a « less sure » link of a new sheet to the old sheets of the Dares ROME -> FAP table can use.
    FT_CLIENT_ID=... FT_CLIENT_SECRET=... python scripts/francetravail_rome_metiers.py data/francetravail
Writes data/francetravail/rome_metiers.csv (one row per sheet) and rome_metiers.json (the run's log). The ROME APIs
allow 1 call per second (owner): one call every 1.2 s, a 429 waits then retries. Keys and token are never written.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from francetravail_sonde import token  # noqa: E402

API = "https://api.francetravail.io/partenaire/rome-metiers/v1/metiers"
SCOPE = "api_rome-metiersv1 nomenclatureRome"
INTERVALLE = 1.2
ATTENTES_429 = (15, 30, 60, 120)
RENOUVELLE = 20 * 60          # a new token every 20 minutes, and after any 401
COLONNES = ("code", "libelle", "obsolete", "domaine", "libelle_domaine", "grand_domaine", "code_isco",
            "nb_appellations", "appellations_ogr")
_dernier = [0.0]


def attendre() -> None:
    reste = _dernier[0] + INTERVALLE - time.monotonic()
    if reste > 0:
        time.sleep(reste)
    _dernier[0] = time.monotonic()


def ligne(m: dict) -> dict:
    dom = m.get("domaineProfessionnel") or {}
    gd = dom.get("grandDomaine") or {}
    apps = [str(a.get("code")) for a in (m.get("appellations") or []) if a.get("code") is not None]
    isco = m.get("codeIsco")
    if isinstance(isco, dict):
        isco = isco.get("code")
    return {"code": m.get("code"), "libelle": m.get("libelle"), "obsolete": m.get("obsolete"),
            "domaine": dom.get("code"), "libelle_domaine": dom.get("libelle"), "grand_domaine": gd.get("code"),
            "code_isco": isco, "nb_appellations": len(apps), "appellations_ogr": " ".join(apps)}


def main(out_dir: str) -> int:
    import os
    import httpx
    cid, secret = os.environ.get("FT_CLIENT_ID", ""), os.environ.get("FT_CLIENT_SECRET", "")
    if not cid or not secret:
        print("secrets absents")
        return 1
    log = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "statuts": {}, "echecs": []}
    rows = []
    with httpx.Client(timeout=60, follow_redirects=False) as client:
        def nouveau():
            tok, jl = token(client, cid, secret, (SCOPE,))
            log.setdefault("jetons", []).extend(jl)
            return tok, time.monotonic()
        tok, t0 = nouveau()
        if not tok:
            print("pas de jeton")
            return 1

        def get(url):
            nonlocal tok, t0
            r = None
            for attente in ATTENTES_429 + (None,):
                if time.monotonic() - t0 > RENOUVELLE:
                    tok, t0 = nouveau()
                attendre()
                r = client.get(url, headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"})
                if r.status_code == 401:
                    tok, t0 = nouveau()
                    continue
                if r.status_code != 429 or attente is None:
                    break
                time.sleep(attente)
            log["statuts"][str(r.status_code)] = log["statuts"].get(str(r.status_code), 0) + 1
            return r

        r = get(f"{API}/metier")
        liste = r.json() if r.status_code == 200 else []
        codes = [m.get("code") for m in liste if m.get("code")]
        log["nb_liste"] = len(codes)
        for i, code in enumerate(codes):
            r = get(f"{API}/metier/{code}")
            if r.status_code == 200:
                rows.append(ligne(r.json()))
                if "exemple" not in log:      # one raw sheet kept, to check the fields read above
                    log["exemple"] = {k: v for k, v in r.json().items() if k in ("code", "libelle", "obsolete",
                                      "domaineProfessionnel", "codeIsco", "appellations")}
            else:
                log["echecs"].append({"code": code, "status": r.status_code})
            if i % 200 == 0:
                print(i, len(codes), log["statuts"], flush=True)
    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    with open(p / "rome_metiers.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLONNES)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda x: x["code"]))
    log["nb_fiches"] = len(rows)
    text = json.dumps(log, ensure_ascii=False, indent=1)
    for s in (cid, secret):
        if s and s in text:
            text = text.replace(s, "[masqué]")
    (p / "rome_metiers.json").write_text(text + "\n", encoding="utf-8")
    print(json.dumps({k: log[k] for k in ("nb_liste", "nb_fiches", "statuts")}, ensure_ascii=False))
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "data/francetravail"))
