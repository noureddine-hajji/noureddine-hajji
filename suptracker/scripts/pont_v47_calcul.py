"""The corrected bridge of pre-registration v47: computed ONCE and written.

    python scripts/pont_v47_calcul.py    # writes docs/robustesse/pont-v47.json

Refused unless v47 is published with its digest, Tableau B is the frozen file, v46's reading is published and no v47 result
exists yet. It first redoes v46's published reading on v28's bridge (same draws) and must find it exactly, else it stops and
writes nothing (v47 section 6). It then computes v47's bridge, its adoption rule against « Les métiers en 2030 » 2019 employment
(section 3), v28's figures under the same rule for comparison, and, only when adopted, v46's reading on the new bridge (section 4).
The result is published once, whatever it says; its SHA-256 then goes into `robustesse_demande_offre.EMPREINTE_PONT_V47`.
A first run anchored block B on Tableau B's 2022 projection instead of its 2010-2012 base (Codex on PR #234); it is kept as
`pont-v47-erreur.json` and this corrected run names it.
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
from suptracker import methode_robustesse as M  # noqa: E402
from suptracker import robustesse_demande_offre as D  # noqa: E402
from suptracker import robustesse_t1 as T  # noqa: E402

V47 = "docs/robustesse/preenregistrement-v47.md"
CLES = ("scores", "R_P", "R_T", "medianes", "m_fin", "pente", "intervalles", "regles", "reussi")


def _publie() -> str | None:
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    if publies.get("47") != hashlib.sha256((ROOT / V47).read_bytes()).hexdigest():
        return None
    return publies["47"]


def main() -> int:
    empreinte = _publie()
    if not empreinte:
        print("Pre-registration v47 is not published with its digest: nothing is computed.")
        return 1
    if D.PONT_V47.exists():
        print("The v47 bridge is already published: not recomputed.")
        return 1
    if hashlib.sha256(T.M2022_CSV.read_bytes()).hexdigest() != D.EMPREINTE_TABLEAU_B:
        print("Tableau B is not the frozen file: nothing is computed.")
        return 1
    if not D.stored_pont_v47_erreur():
        print("The first v47 run is not kept as published: nothing is computed.")
        return 1
    v46 = D.stored_stock_v46()
    if not v46:
        print("v46's reading is not published: nothing is computed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    fams = D.familles(con)
    publie = {c: e for c, e in con.execute("SELECT fap87, emploi_2019 FROM core.m2030_famille").fetchall()}
    emp28 = D.emploi_familles(fams)
    redo = D.stock_v46(fams, emp28)
    if json.loads(json.dumps({k: redo["module"][k] for k in CLES})) != {k: v46["module"][k] for k in CLES}:
        print("v46's published reading is not reproduced on v28's bridge: nothing is written.")
        return 1
    emp47 = D.emploi_familles(fams, pont="v47")
    adoption = D.adoption_v47(fams, emp47, publie)
    res = {"adoption": adoption, "adoption_v28": D.adoption_v47(fams, emp28, publie),
           "lecture_v46": D.stock_v46(fams, emp47) if adoption["adopte"] else None,
           "preenregistrement": {"version": "47", "empreinte": empreinte},
           "premier_calcul": {"empreinte": D.EMPREINTE_PONT_V47_ERREUR,
                              "erreur": "bloc B ancré sur l'emploi projeté de 2022 du tableau B au lieu de sa base 2010-2012"}}
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1, default=float) + "\n"
    D.PONT_V47.write_text(body)
    a = adoption
    print(json.dumps({"adopte": a["adopte"], "mediane": a["mediane"], "sous_plancher": a["sous_plancher"], "part_10": a["part_10"],
                      "v28": {k: res["adoption_v28"][k] for k in ("mediane", "sous_plancher", "part_10")},
                      "lecture": res["lecture_v46"] and {k: res["lecture_v46"]["module"][k] for k in ("regles", "scores", "pente")}},
                     ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
