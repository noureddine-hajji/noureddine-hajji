"""Pre-registration v58 (v57's run, its arrival condition amended): the 2035 projection redone ONCE with the borrowed outlook of the 60 formations without exit.

Same checks as v51 (warehouse pin, gate, v39 and v47 checks, formations summary); the published v56 run must carry its digests;
the rerun must equal it except in the fields v57 names (`robustesse_projection.ecarts_v57`: the 60 borrowers' own rows, the
per-type count of formations without link nor exit, the new `emprunts_v57` counts). Otherwise the stopped run is kept apart (`*-v58-arrete*.json`, with every
difference) and nothing is published. Refuses when either v58 result file exists: never re-run. The digests are set in
`robustesse_projection_gel` in their own commit.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb                                            # noqa: E402

from suptracker import config                            # noqa: E402
from suptracker import robustesse_projection as P        # noqa: E402
from suptracker import robustesse_projection_gel as G    # noqa: E402


def _encode(d) -> bytes:
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8") + b"\n"


def main() -> int:
    d = G.PROJECTION_V58.parent
    for p in (G.PROJECTION_V58, G.PROJECTION_FORMATIONS_V58, d / "demande-offre-projection-v58-arrete.json"):
        if p.exists():
            print(f"refus : {p.name} existe déjà ; la version 58 ne refait pas la projection")
            return 2
    anciens = {}
    for p, h in ((G.PROJECTION_V56, G.EMPREINTE_PROJECTION_V56),
                 (G.PROJECTION_FORMATIONS_V56, G.EMPREINTE_PROJECTION_FORMATIONS_V56)):
        body = p.read_bytes() if p.exists() else b""
        if h is None or hashlib.sha256(body).hexdigest() != h:
            print(f"refus : {p.name} absent ou modifié ; la version 56 le publie avec son empreinte")
            return 3
        anciens[p] = json.loads(body)
    t0 = time.time()
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    try:
        fam, form = P.calcule(con, log=lambda m: print(f"[{time.time() - t0:7.0f} s] {m}", flush=True))
    except P.Refus as e:
        print(f"refus : {e}")
        return 3
    fam, form = json.loads(_encode(fam)), json.loads(_encode(form))     # compared as they would be read back
    emprunteuses = set(P.entrees(con)["emprunts_v57"])
    print(f"formations qui empruntent (versions 57 et 58) : {len(emprunteuses)}", flush=True)
    if len(emprunteuses) != 60:
        print("arrêt : la version 57 attend exactement 60 formations qui empruntent ; rien de publié")
        return 4
    ecarts = (P.ecarts_v57(anciens[G.PROJECTION_V56], fam, emprunteuses)
              + [f"formations:{e}" for e in P.ecarts_v57(anciens[G.PROJECTION_FORMATIONS_V56], form, emprunteuses,
                                                         formations=True)])
    if ecarts:
        for nom, obj in (("demande-offre-projection-v58-arrete.json", fam),
                         ("demande-offre-projection-formations-v58-arrete.json", form),
                         ("demande-offre-projection-v58-arrete-ecarts.json", {"ecarts": ecarts})):
            (d / nom).write_bytes(_encode(obj))
            print(nom, hashlib.sha256((d / nom).read_bytes()).hexdigest())
        print(f"arrêt : {len(ecarts)} écart(s) hors des champs nommés par les versions 57 et 58 ; calcul gardé à part, rien de publié")
        for e in ecarts[:40]:
            print("  ", e)
        return 4
    G.PROJECTION_V58.write_bytes(_encode(fam))
    G.PROJECTION_FORMATIONS_V58.write_bytes(_encode(form))
    for p in (G.PROJECTION_V58, G.PROJECTION_FORMATIONS_V58):
        print(p.name, hashlib.sha256(p.read_bytes()).hexdigest(), f"{p.stat().st_size / 1e6:.1f} Mo")
    print(f"fini en {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
