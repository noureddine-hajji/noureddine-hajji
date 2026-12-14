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
_SUBST = ("substitutions", "substitution")
_ENTITES = ("", "/metier", "/metiers", "/appellation", "/appellations", "/competence", "/contexte-travail", "/savoir",
            "/entite", "/entites")
CHEMINS = ("/rome-metiers/v1/metiers/metier/A1102", "/rome-metiers/v1/metiers/domaine-professionnel") + tuple(
    f"/rome-substitutions/v1/{r}{e}" for r in _SUBST for e in _ENTITES) + (
    "/rome-substitutions/v1/metier", "/rome-substitutions/v1/appellation", "/rome-substitutions/v1/metiers/metier")
# Second run (owner 2026-12-14): the first one met a 429 on its 8th call, and every later call answered 403, even a path
# that answered 200 before: the ROME 4.0 APIs allow fewer calls per second than « Marché du travail ». One call every
# 1.2 s, a 429 waits then retries, and each path is asked with the token of its own API only.
INTERVALLE = 1.2
ATTENTES_429 = (15, 30, 60)
EN_TETES = ("content-type", "retry-after", "www-authenticate", "allow")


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
        jeton = {}
        for sc, tok in toks:     # the first token of an API carries « nomenclatureRome »: without it every call is a 403
            jeton.setdefault(sc.split()[0], (sc, tok))   # « insufficient_scope » (second run, 2026-12-14)
        for path in CHEMINS:
            sc = "api_rome-metiersv1" if path.startswith("/rome-metiers/") else "api_rome-substitutionsv1"
            if sc not in jeton:
                continue
            sc, tok = jeton[sc]
            for attente in ATTENTES_429 + (None,):
                r = client.get(API + path, headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"})
                time.sleep(INTERVALLE)
                if r.status_code != 429 or attente is None:
                    break
                time.sleep(attente)
            sm = summary(r)
            sm["scope"] = sc
            sm["en_tetes"] = {h: r.headers[h] for h in EN_TETES if h in r.headers}
            out["chemins"].setdefault(path, []).append(sm)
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
