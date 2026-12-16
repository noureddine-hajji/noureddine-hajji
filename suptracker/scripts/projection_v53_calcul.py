"""Pre-registrations v52 and v53: the 2035 projection redone ONCE after the masters' last-campaign fix (Codex, PR #241).

The v52 rerun stopped (its list missed the per-formation leavers) and wrote nothing; v53 completes the list. Same checks as v51
(warehouse pin, gate, v39 and v47 checks, formations summary); the v51 run kept apart must carry its digests; the rerun must
equal it except in the fields v53 names (`robustesse_projection.ecarts_v53`). Otherwise the stopped run is kept apart
(`*-v53-arrete.json`, with every difference) and nothing is published. Refuses when either result file exists: never re-run. The digests are set in `robustesse_projection_gel` in their own
commit.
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
    for p in (P.PROJECTION, P.PROJECTION_FORMATIONS):
        if p.exists():
            print(f"refus : {p.name} existe déjà ; la version 53 ne refait pas la projection")
            return 2
    anciens = {}
    for p, h in ((G.PROJECTION_V51_FAUTIF, G.EMPREINTE_PROJECTION_V51_FAUTIF),
                 (G.PROJECTION_FORMATIONS_V51_FAUTIF, G.EMPREINTE_PROJECTION_FORMATIONS_V51_FAUTIF)):
        body = p.read_bytes() if p.exists() else b""
        if hashlib.sha256(body).hexdigest() != h:
            print(f"refus : {p.name} absent ou modifié ; la version 52 le garde à part avec son empreinte")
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
    absents = P.absents_derniere(P.entrees(con)["formations"])
    print(f"formations absentes de la dernière campagne de leur source : {len(absents)}", flush=True)
    ecarts = (P.ecarts_v53(anciens[G.PROJECTION_V51_FAUTIF], fam, absents)
              + [f"formations:{e}" for e in P.ecarts_v53(anciens[G.PROJECTION_FORMATIONS_V51_FAUTIF], form, absents,
                                                         formations=True)])
    if ecarts:
        d = P.PROJECTION.parent
        for nom, obj in (("demande-offre-projection-v53-arrete.json", fam),
                         ("demande-offre-projection-formations-v53-arrete.json", form),
                         ("demande-offre-projection-v53-arrete-ecarts.json", {"ecarts": ecarts})):
            (d / nom).write_bytes(_encode(obj))
            print(nom, hashlib.sha256((d / nom).read_bytes()).hexdigest())
        print(f"arrêt : {len(ecarts)} écart(s) hors des champs nommés par la version 53 ; calcul gardé à part, rien de publié")
        for e in ecarts[:40]:
            print("  ", e)
        return 4
    P.PROJECTION.write_bytes(_encode(fam))
    P.PROJECTION_FORMATIONS.write_bytes(_encode(form))
    for p in (P.PROJECTION, P.PROJECTION_FORMATIONS):
        print(p.name, hashlib.sha256(p.read_bytes()).hexdigest(), f"{p.stat().st_size / 1e6:.1f} Mo")
    print(f"fini en {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
