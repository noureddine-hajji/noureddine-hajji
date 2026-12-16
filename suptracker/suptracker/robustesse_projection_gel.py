"""Frozen facts of the v51 projection (robustesse_projection) that the method page prints, kept apart so the page never
imports NumPy (red team TR12: the site does not serve it). The digests are set in their own commit once the single run of
`scripts/projection_v51_calcul.py` is written (v51 9)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECTION = ROOT / "docs" / "robustesse" / "demande-offre-projection.json"
# One row per formation, left out of the Vercel function (.vercelignore, v51 8: bundle headroom); the page prints its digest
PROJECTION_FORMATIONS = ROOT / "docs" / "robustesse" / "demande-offre-projection-formations.json"
EMPREINTE_PROJECTION: str | None = None
EMPREINTE_PROJECTION_FORMATIONS: str | None = None


def stored(path: Path | None = None) -> dict | None:
    """The published families file; None when absent or before its digest is frozen; another file raises."""
    p = path or PROJECTION
    if not p.exists() or EMPREINTE_PROJECTION is None:
        return None
    body = p.read_bytes()
    if hashlib.sha256(body).hexdigest() != EMPREINTE_PROJECTION:
        raise ValueError("projection 2035 : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)
