"""Probe of the France Travail « ROME 4.0 – Métiers » and « Rome 4.0 – Substitutions d'entités » APIs (owner 2026-12-14:
both added to the owner's application; they may give, for each ROME 4.0 sheet, the older sheet it replaces or comes from,
which the Dares ROME -> FAP-2021 table still uses).
    FT_CLIENT_ID=... FT_CLIENT_SECRET=... python scripts/francetravail_rome_sonde.py data/francetravail
Writes data/francetravail/sonde_rome.json: the token answer per scope (status and error code only), then per candidate path
its status, fields and at most three records. Keys and token are never written.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from francetravail_sonde import summary, token  # noqa: E402

API = "https://api.francetravail.io/partenaire"
SCOPES = ("api_rome-metiersv1 nomenclatureRome", "api_rome-metiersv1",
          "api_rome-substitutionsv1 nomenclatureRome", "api_rome-substitutionsv1",
          "api_rome-substitution-entitesv1", "api_rome-substitutionv1")
CHEMINS = ("/rome-metiers/v1/metiers/metier", "/rome-metiers/v1/metiers/metier/A1102",
           "/rome-metiers/v1/metiers/metier/A1101", "/rome-metiers/v1/metiers/grand-domaine",
           "/rome-metiers/v1/metiers/domaine-professionnel", "/rome-metiers/v1/metiers/appellation",
           "/rome-substitutions/v1/substitutions", "/rome-substitutions/v1/substitutions/metier",
           "/rome-substitutions/v1/substitution/metier", "/rome-substitutions/v1/substitutions/metiers",
           "/rome-substitutions/v1/substitutions/appellation", "/rome-substitution/v1/substitutions",
           "/rome-substitution-entites/v1/substitutions", "/rome-substitutions/v1/metiers")
INTERVALLE = 0.11


def main(out_dir: str) -> int:
    import os
    import httpx
    cid, secret = os.environ.get("FT_CLIENT_ID", ""), os.environ.get("FT_CLIENT_SECRET", "")
    out = {"date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "jetons": [], "chemins": {}}
    if not cid or not secret:
        print("secrets absents")
        return 1
    with httpx.Client(timeout=60, follow_redirects=False) as client:
        toks = []
        for sc in SCOPES:
            tok, log = token(client, cid, secret, (sc,))
            out["jetons"] += log
            if tok:
                toks.append((sc, tok))
            time.sleep(INTERVALLE)
        for path in CHEMINS:
            for sc, tok in toks:
                r = client.get(API + path, headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"})
                time.sleep(INTERVALLE)
                sm = summary(r)
                sm["scope"] = sc
                out["chemins"].setdefault(path, []).append(sm)
                if r.status_code == 200:
                    break
    text = json.dumps(out, ensure_ascii=False, indent=1)
    for s in (cid, secret):
        if s and s in text:
            text = text.replace(s, "[masqué]")
    p = Path(out_dir)
    p.mkdir(parents=True, exist_ok=True)
    (p / "sonde_rome.json").write_text(text + "\n", encoding="utf-8")
    print(json.dumps({"jetons": out["jetons"], "chemins": {k: [x["status"] for x in v] for k, v in out["chemins"].items()}},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "data/francetravail"))
