"""The exploratory T3 of pre-registration v46 (section 1): stability judged on the reading shown, computed ONCE and written.

    python scripts/t3_v46_calcul.py      # writes docs/robustesse/t3-v46.json

Refused unless v46 is published with its digest, the published classes were built on the current inputs (same input digest) and
no v46 reading exists yet. It rebuilds the formations' laws exactly as the classes step of `v16_chaine.py`, runs T3 (5,000
perturbations, seed 2027, classements A and B) and must first find the PUBLISHED exploratory T3 of v26 (v16's measure, A and B)
exactly, else it stops and writes nothing (v46 section 1.5). The result is published once, whatever it says; its SHA-256 then goes
into `robustesse_v16.EMPREINTE_T3_V46` in its own commit.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import duckdb  # noqa: E402

from suptracker import config  # noqa: E402
from suptracker import methode_robustesse as M  # noqa: E402
from suptracker import robustesse_v16 as V  # noqa: E402

V46 = "docs/robustesse/preenregistrement-v46.md"
SRC = config.DATA_DIR / "sources"
V16_CLES = ("meme_classe", "meme_classe_p5", "deux_classes", "reussi")


def _publie() -> str | None:
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    if publies.get("46") != hashlib.sha256((ROOT / V46).read_bytes()).hexdigest():
        return None
    return publies["46"]


def main() -> int:
    t0 = time.time()
    empreinte = _publie()
    if not empreinte:
        print("Pre-registration v46 is not published with its digest: nothing is computed.")
        return 1
    out_path = ROOT / V.T3_V46_JSON
    if out_path.exists():
        print("The v46 reading is already published: not recomputed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    publie = json.loads((ROOT / V.CLASSES_JSON).read_text())
    if V.inputs_digest(con, SRC) != publie.get("entrees"):
        print("The published classes were not built on the current inputs: nothing is computed.")
        return 1
    r = V.rows(con)
    prof = json.loads((ROOT / V.PROFILS_JSON).read_text())
    ann = V.ipc(SRC)["annuel"]
    models = V.build_models(con, SRC)
    mw = V.master_weights(con)
    seuils = {(k.split("|")[0], int(k.split("|")[1])): v for k, v in prof["seuils_salaire"].items()}
    from suptracker import robustesse_echelle14 as E14
    adoption = V.adoption_salaire(models["cells_sal"], models["salaire"]["lam"])
    laws = V.formation_laws(models["inp"], r, models, seuils, ann, mw, (E14.detail(con) or {}).get("formations", {}),
                            loi_salaire=adoption["loi"])
    sd = V.fill_salaries(laws)
    res = V.t3(laws, prof, sd, V.reference_change())
    ref = publie["t3"]
    if {k: res[k] for k in V16_CLES} != {k: ref[k] for k in V16_CLES} or \
            {k: res["B"][k] for k in V16_CLES} != {k: ref["B"][k] for k in V16_CLES} or res["formations"] != ref["formations"]:
        print("The published v26 T3 is not reproduced: nothing is written.",
              json.dumps({k: res[k] for k in V16_CLES}), json.dumps({k: ref[k] for k in V16_CLES}))
        return 1
    res["preenregistrement"] = {"version": "46", "empreinte": empreinte}
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1) + "\n"
    out_path.write_text(body)
    print(json.dumps({"lecture": res["lecture"], "B": res["B"]["lecture"]}, ensure_ascii=False))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest(), "seconds", round(time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
