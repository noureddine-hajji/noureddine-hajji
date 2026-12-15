"""The sub-code weights of v47's adopted bridge, frozen ONCE (pre-registration v47 section 5, Codex on PR #234).

    python scripts/pont_v47_poids.py    # writes docs/robustesse/pont-v47-poids.json

v47 says the confirmatory judgements read the bridge « avec les poids du bloc A et du bloc B gelés tels que calculés ici ».
`pont-v47.json` holds the adoption figures, not the weights, so a later Dares release revising 2014-2015 would refit another
bridge. This script refits the weights on the same inputs as the published run and writes them only if the adoption figures they
give equal the published ones (tolerance 1e-12); refused when the bridge is not published and adopted, or the weights exist.
Its SHA-256 then goes into `robustesse_demande_offre.EMPREINTE_POIDS_V47`.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402

from suptracker import config  # noqa: E402
from suptracker import robustesse_demande_offre as D  # noqa: E402
from suptracker import robustesse_t1 as T  # noqa: E402

TOL = 1e-12


def proche(a, b) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(proche(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(proche(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= TOL * max(1.0, abs(b))
    return a == b


def main() -> int:
    st = D.stored_pont_v47()
    if not st or not st["adoption"]["adopte"]:
        print("v47's bridge is not published and adopted: no weights to freeze.")
        return 1
    if D.POIDS_V47.exists():
        print("The v47 weights are already frozen: not rewritten.")
        return 1
    if hashlib.sha256(T.M2022_CSV.read_bytes()).hexdigest() != D.EMPREINTE_TABLEAU_B:
        print("Tableau B is not the frozen file: nothing is written.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    fams = D.familles(con)
    publie = {c: e for c, e in con.execute("SELECT fap87, emploi_2019 FROM core.m2030_famille").fetchall()}
    emp = D.emploi_familles(fams, pont="v47")
    if not proche(json.loads(json.dumps(D.adoption_v47(fams, emp, publie), default=float)), st["adoption"]):
        print("The refitted bridge does not give the published adoption figures: nothing is written.")
        return 1
    from collections import defaultdict
    raw = defaultdict(dict)
    for y, c, _l, v in T.portraits(annee_max=D.ANNEE_BASE):
        raw[c][y] = v
    src, x = D.poids_souscodes_v47(raw, fams, T.metiers2022())
    res = {"souscodes": src, "x": [float(v) for v in x],
           "pont_v47": D.EMPREINTE_PONT_V47, "preenregistrement": st["preenregistrement"]}
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    D.POIDS_V47.write_text(body)
    print(len(src), "weights,", sum(1 for v in x if v <= 0), "at zero")
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
