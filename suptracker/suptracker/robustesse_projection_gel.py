"""Frozen facts of the v51 projection (robustesse_projection) that the method page prints, kept apart so the page never
imports NumPy (red team TR12: the site does not serve it). The digests are set in their own commit once the single run of
`scripts/projection_v53_calcul.py` is written (v51 9, v52 2, v53 2)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECTION = ROOT / "docs" / "robustesse" / "demande-offre-projection.json"
# One row per formation, left out of the Vercel function (.vercelignore, v51 8: bundle headroom); the page prints its digest
PROJECTION_FORMATIONS = ROOT / "docs" / "robustesse" / "demande-offre-projection-formations.json"
EMPREINTE_PROJECTION: str | None = "fb19de0bfefd2bcfbf9a91440156546fb39432a28d72c486f668cd0c41363e2b"
EMPREINTE_PROJECTION_FORMATIONS: str | None = "f62fe7ff479bca255274a6fe67165810fece002654416da5b3181ecf92f90eb0"
# v52 2: the single v51 run, kept apart (masters absent from the latest MonMaster session kept candidates), read by no page
# as a result; the v52 rerun must equal it except in the fields v52 names
PROJECTION_V51_FAUTIF = ROOT / "docs" / "robustesse" / "demande-offre-projection-v51-code-fautif.json"
PROJECTION_FORMATIONS_V51_FAUTIF = ROOT / "docs" / "robustesse" / "demande-offre-projection-formations-v51-code-fautif.json"
EMPREINTE_PROJECTION_V51_FAUTIF = "e3bdf60181957a05c4d1cec5be725e31f41d6b26948e8778a765d7a1feb76750"
EMPREINTE_PROJECTION_FORMATIONS_V51_FAUTIF = "404877342db94516a00a1379697c3615d1018bed3a192e40c091fca6e7dd40f0"
# v54 6: the projection redone once with the owner's validated links (the reference); v53's files stay published beside it
PROJECTION_V54 = ROOT / "docs" / "robustesse" / "demande-offre-projection-v54.json"
PROJECTION_FORMATIONS_V54 = ROOT / "docs" / "robustesse" / "demande-offre-projection-formations-v54.json"
EMPREINTE_PROJECTION_V54: str | None = "6b69aae1253549568838b270678d1374a21cfc0515a63d5bc277dc8c7a43ca19"
EMPREINTE_PROJECTION_FORMATIONS_V54: str | None = "f7a6842bf91af2bf26f748173e6ddf38d5f887ca5514c55abc25b10a25cdcacf"
# v55 3: the v54 run redone once with the classified diploma type in the per-formation results (Codex); v54 stays published
PROJECTION_V55 = ROOT / "docs" / "robustesse" / "demande-offre-projection-v55.json"
PROJECTION_FORMATIONS_V55 = ROOT / "docs" / "robustesse" / "demande-offre-projection-formations-v55.json"
EMPREINTE_PROJECTION_V55: str | None = "1e8bb4c9b2d826f67f6769b840c79af8a3115175df4995740cdfb25b8765f209"
EMPREINTE_PROJECTION_FORMATIONS_V55: str | None = "15263938a15de398dd028615d6fffcbad16ed2d051c0d41c2d135c247fd1bf30"
# v56 6: the v55 run redone once with the owner's reprised links; v55 stays published
PROJECTION_V56 = ROOT / "docs" / "robustesse" / "demande-offre-projection-v56.json"
PROJECTION_FORMATIONS_V56 = ROOT / "docs" / "robustesse" / "demande-offre-projection-formations-v56.json"
EMPREINTE_PROJECTION_V56: str | None = "655b01a16ff5dd685053932a99a4b29e63f15165d63abdade44124de94119a6a"
EMPREINTE_PROJECTION_FORMATIONS_V56: str | None = "d66a23ec11f8cdad5c399ee4e264d965568e5cccea5baf98111ded42df0cecb4"
# v57 4 / v58 3: the v56 run redone once with the borrowed outlook of the 60 formations without exit; v56 stays published
PROJECTION_V58 = ROOT / "docs" / "robustesse" / "demande-offre-projection-v58.json"
PROJECTION_FORMATIONS_V58 = ROOT / "docs" / "robustesse" / "demande-offre-projection-formations-v58.json"
EMPREINTE_PROJECTION_V58: str | None = "ab90749669c7b8eac00d92536d0befe0a252f5b77ddce7db711316f5a0bde99b"
EMPREINTE_PROJECTION_FORMATIONS_V58: str | None = "a09e2841ddc5428b06446e4f9bed794d9f068256902ba3d3027319f9135d5c2a"


def stored(path: Path | None = None) -> dict | None:
    """The published families file; None when absent or before its digest is frozen; another file raises."""
    p = path or PROJECTION
    if not p.exists() or EMPREINTE_PROJECTION is None:
        return None
    body = p.read_bytes()
    if hashlib.sha256(body).hexdigest() != EMPREINTE_PROJECTION:
        raise ValueError("projection 2035 : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def stored_v54(path: Path | None = None) -> dict | None:
    """v54 6: the reference families file (the owner's validated links); None when absent or before its digest is frozen."""
    p = path or PROJECTION_V54
    if not p.exists() or EMPREINTE_PROJECTION_V54 is None:
        return None
    body = p.read_bytes()
    if hashlib.sha256(body).hexdigest() != EMPREINTE_PROJECTION_V54:
        raise ValueError("projection 2035 (version 54) : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def stored_v55(path: Path | None = None) -> dict | None:
    """v55 3: the reference families file (diploma types in the summary); None when absent or before its digest is frozen."""
    p = path or PROJECTION_V55
    if not p.exists() or EMPREINTE_PROJECTION_V55 is None:
        return None
    body = p.read_bytes()
    if hashlib.sha256(body).hexdigest() != EMPREINTE_PROJECTION_V55:
        raise ValueError("projection 2035 (version 55) : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def stored_v56(path: Path | None = None) -> dict | None:
    """v56 6: the reference families file (the owner's reprised links); None when absent or before its digest is frozen."""
    p = path or PROJECTION_V56
    if not p.exists() or EMPREINTE_PROJECTION_V56 is None:
        return None
    body = p.read_bytes()
    if hashlib.sha256(body).hexdigest() != EMPREINTE_PROJECTION_V56:
        raise ValueError("projection 2035 (version 56) : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def stored_v58(path: Path | None = None) -> dict | None:
    """v57 4 / v58 3: the borrowed outlooks' families file; None when absent or before its digest is frozen."""
    p = path or PROJECTION_V58
    if not p.exists() or EMPREINTE_PROJECTION_V58 is None:
        return None
    body = p.read_bytes()
    if hashlib.sha256(body).hexdigest() != EMPREINTE_PROJECTION_V58:
        raise ValueError("projection 2035 (version 58) : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def affichee() -> tuple[dict | None, str | None, str | None]:
    """The projection the method page shows (v58, else v56, v55, v54, v53) with ITS two digests (v55 2, Codex)."""
    for lire, fam, form in ((stored_v58, EMPREINTE_PROJECTION_V58, EMPREINTE_PROJECTION_FORMATIONS_V58),
                            (stored_v56, EMPREINTE_PROJECTION_V56, EMPREINTE_PROJECTION_FORMATIONS_V56),
                            (stored_v55, EMPREINTE_PROJECTION_V55, EMPREINTE_PROJECTION_FORMATIONS_V55),
                            (stored_v54, EMPREINTE_PROJECTION_V54, EMPREINTE_PROJECTION_FORMATIONS_V54),
                            (stored, EMPREINTE_PROJECTION, EMPREINTE_PROJECTION_FORMATIONS)):
        pj = lire()
        if pj:
            return pj, fam, form
    return None, None, None
