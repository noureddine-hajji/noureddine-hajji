"""Estimate the common AI-exposure model (module 3.1, pre-registration v7) ONCE and publish its result.

The estimation takes hours on four processors (200 resamples, then the acceptance criterion: 5 x 200 re-fits), far beyond a
data build, so it runs here, by hand, on the warehouse the build will read; the build only stores the published result when it
was computed on the SAME inputs (`robustesse_facteur.empreinte`), else the method page says it must be redone.

Run (resumable: checkpoints in --reprise, keyed by the inputs):
    python scripts/facteur_calcul.py [--db data/suptracker.duckdb] [--reprise /tmp/suptracker-facteur]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main(argv=None) -> int:
    import duckdb
    from suptracker import config
    from suptracker import rapports as RP
    from suptracker import robustesse_facteur as F

    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=config.DB_PATH)
    ap.add_argument("--sources", type=Path, default=ROOT / "data" / "sources")
    ap.add_argument("--reprise", type=Path, default=Path(tempfile.gettempdir()) / "suptracker-facteur")
    ap.add_argument("--sortie", type=Path, default=F.RESULTAT)
    a = ap.parse_args(argv)
    con = duckdb.connect(str(a.db), read_only=True)
    try:
        data = F.entrees(con, a.sources, RP.textes_path(a.db))
    finally:
        con.close()
    dig = F.empreinte(data)
    old = F.publie(a.sortie)
    if old and old.get("empreinte") == dig and old.get("version") == F.VERSION:
        print(f"déjà publié pour ces données ({dig[:12]}) : rien à refaire")
        return 0
    if len(data["groupes"]) < 30:
        print("moins de 30 groupes avec deux indices : rien à estimer")
        return 1
    t0 = time.time()
    res = F.estimer(data, log=lambda m: print(m, flush=True), reprise=a.reprise)
    res["empreinte"] = dig
    res["calcule_le"] = dt.date.today().isoformat()
    res["secondes"] = round(time.time() - t0)
    a.sortie.write_text(json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("groupes", "loglik", "gamma", "poids", "critere", "accepte")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
