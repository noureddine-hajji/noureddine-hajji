"""Pre-registration v56: the 2035 projection redone ONCE with the owner's reprised links between formations and jobs.

Same checks as v51 (warehouse pin, gate, v39 and v47 checks, formations summary); the published v55 run must carry its digests;
the rerun must equal it except in the fields v56 names (`robustesse_projection.ecarts_v56`: π and the linked list, the exits
removed by section 4 and what follows from them). Otherwise the stopped run is kept apart (`*-v56-arrete*.json`, with every
difference) and nothing is published. Refuses when either v56 result file exists: never re-run. The digests are set in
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
    d = G.PROJECTION_V56.parent
    for p in (G.PROJECTION_V56, G.PROJECTION_FORMATIONS_V56, d / "demande-offre-projection-v56-arrete.json"):
        if p.exists():
            print(f"refus : {p.name} existe déjà ; la version 56 ne refait pas la projection")
            return 2
    anciens = {}
    for p, h in ((G.PROJECTION_V55, G.EMPREINTE_PROJECTION_V55),
                 (G.PROJECTION_FORMATIONS_V55, G.EMPREINTE_PROJECTION_FORMATIONS_V55)):
        body = p.read_bytes() if p.exists() else b""
        if h is None or hashlib.sha256(body).hexdigest() != h:
            print(f"refus : {p.name} absent ou modifié ; la version 55 le publie avec son empreinte")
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
    F = P.entrees(con)["formations"]
    nouvelles = {str(f["cle"]) for f in F if f.get("nouveau56")}
    sans_sortie = {str(f["cle"]) for f in F if f.get("retype56")}
    print(f"formations reliées par la version 56 : {len(nouvelles)} ; sans sortie : {len(sans_sortie)}", flush=True)
    ecarts = (P.ecarts_v56(anciens[G.PROJECTION_V55], fam, nouvelles, sans_sortie)
              + [f"formations:{e}" for e in P.ecarts_v56(anciens[G.PROJECTION_FORMATIONS_V55], form, nouvelles, sans_sortie,
                                                         formations=True)])
    if ecarts:
        for nom, obj in (("demande-offre-projection-v56-arrete.json", fam),
                         ("demande-offre-projection-formations-v56-arrete.json", form),
                         ("demande-offre-projection-v56-arrete-ecarts.json", {"ecarts": ecarts})):
            (d / nom).write_bytes(_encode(obj))
            print(nom, hashlib.sha256((d / nom).read_bytes()).hexdigest())
        print(f"arrêt : {len(ecarts)} écart(s) hors des champs nommés par la version 56 ; calcul gardé à part, rien de publié")
        for e in ecarts[:40]:
            print("  ", e)
        return 4
    G.PROJECTION_V56.write_bytes(_encode(fam))
    G.PROJECTION_FORMATIONS_V56.write_bytes(_encode(form))
    for p in (G.PROJECTION_V56, G.PROJECTION_FORMATIONS_V56):
        print(p.name, hashlib.sha256(p.read_bytes()).hexdigest(), f"{p.stat().st_size / 1e6:.1f} Mo")
    print(f"fini en {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
