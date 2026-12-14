"""Modules 3.3 and 3.4 (pre-registration v29, section 7, « maintenant »): run the estimates, the three prior checks and the
criteria that project nothing ONCE and write them.

    python scripts/demande_offre_calcul.py     # writes docs/robustesse/demande-offre-resultat.json

Refused unless v29 to v39 are published with their digests and the faulty runs of v29 (entrants in thousands added to
persons), v30 (υ at the truncated law's location, π per family) and v31 (schools' continuation share national) are kept apart
with their digests, and v32's run, stopped by its own rule (v33), v33's (a published zero capacity read as absent, v34) v34's (a published zero candidate count skipped, v35) and v35's (a masked InserJeunes row skipped in a BTS's single-row link, v36) v36's run, stopped by its own rule (v37), and v37's run (v28's stock rule, replaced by v39's) too; and once the result exists: it is published once, whatever it says. Its
SHA-256 then goes into `robustesse_demande_offre.EMPREINTE_RESULTAT` in its own commit. No 2035 projection is computed while
the version-2 gate is closed (v27 section 13).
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

PREENREGISTREMENTS = {"29": "docs/robustesse/preenregistrement-v29.md", "30": "docs/robustesse/preenregistrement-v30.md",
                      "31": "docs/robustesse/preenregistrement-v31.md", "32": "docs/robustesse/preenregistrement-v32.md",
                      "33": "docs/robustesse/preenregistrement-v33.md",
                      "34": "docs/robustesse/preenregistrement-v34.md",
                      "35": "docs/robustesse/preenregistrement-v35.md",
                      "36": "docs/robustesse/preenregistrement-v36.md",
                      "37": "docs/robustesse/preenregistrement-v37.md",
                      "38": "docs/robustesse/preenregistrement-v38.md",
                      "39": "docs/robustesse/preenregistrement-v39.md"}


def main() -> int:
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    for v, chemin in PREENREGISTREMENTS.items():
        if publies.get(v) != hashlib.sha256((ROOT / chemin).read_bytes()).hexdigest():
            print(f"Pre-registration v{v} is not published with its digest: nothing is computed.")
            return 1
    if not D.RESULTAT_FAUTIF.exists() or hashlib.sha256(D.RESULTAT_FAUTIF.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF:
        print("v29's faulty run is not kept apart with its digest: nothing is computed (v30).")
        return 1
    if not D.RESULTAT_FAUTIF_V30.exists() or hashlib.sha256(D.RESULTAT_FAUTIF_V30.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF_V30:
        print("v30's faulty run is not kept apart with its digest: nothing is computed (v31).")
        return 1
    if not D.RESULTAT_FAUTIF_V31.exists() or hashlib.sha256(D.RESULTAT_FAUTIF_V31.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF_V31:
        print("v31's faulty run is not kept apart with its digest: nothing is computed (v32).")
        return 1
    if not D.RESULTAT_ARRETE_V32.exists() or hashlib.sha256(D.RESULTAT_ARRETE_V32.read_bytes()).hexdigest() != D.EMPREINTE_ARRETE_V32:
        print("v32's stopped run is not kept apart with its digest: nothing is computed (v33).")
        return 1
    if not D.RESULTAT_FAUTIF_V33.exists() or hashlib.sha256(D.RESULTAT_FAUTIF_V33.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF_V33:
        print("v33's faulty run is not kept apart with its digest: nothing is computed (v34).")
        return 1
    if not D.RESULTAT_FAUTIF_V34.exists() or hashlib.sha256(D.RESULTAT_FAUTIF_V34.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF_V34:
        print("v34's faulty run is not kept apart with its digest: nothing is computed (v35).")
        return 1
    if not D.RESULTAT_FAUTIF_V35.exists() or hashlib.sha256(D.RESULTAT_FAUTIF_V35.read_bytes()).hexdigest() != D.EMPREINTE_FAUTIF_V35:
        print("v35's faulty run is not kept apart with its digest: nothing is computed (v36).")
        return 1
    if not D.RESULTAT_ARRETE_V36.exists() or hashlib.sha256(D.RESULTAT_ARRETE_V36.read_bytes()).hexdigest() != D.EMPREINTE_ARRETE_V36:
        print("v36's stopped run is not kept apart with its digest: nothing is computed (v37).")
        return 1
    if not D.RESULTAT_V37.exists() or hashlib.sha256(D.RESULTAT_V37.read_bytes()).hexdigest() != D.EMPREINTE_V37:
        print("v37's run is not kept apart with its digest: nothing is computed (v39).")
        return 1
    if D.RESULTAT.exists():
        print("The result of modules 3.3 and 3.4 is already published: not recomputed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    res = D.calcule(con)
    res["preenregistrement"] = {"version": "39", "empreinte": publies["39"], "v38": publies["38"], "v37": publies["37"], "v36": publies["36"], "v35": publies["35"], "v34": publies["34"], "v33": publies["33"], "v32": publies["32"], "v31": publies["31"],
                                "v30": publies["30"], "v29": publies["29"]}
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, indent=1, default=float) + "\n"
    D.RESULTAT.write_text(body)
    c = res["controles_prealables"]
    print(json.dumps({"controles": {"emploi": c["emploi"]["parts"], "ia": c["ia"]["part"], "rayon": c["rayon"]["part"],
                                    "reussis": c["reussis"]},
                      "criteres": {k: v.get("reussi") for k, v in res["criteres"].items()},
                      "h": [res["h"]["h"], res["h"]["se"], res["h"]["loi"]], "eta": res["eta"]["et"],
                      "sigma_g": res["sigma_g"]["sigma_g"],
                      "rho_c": {t: [round(e["rho"], 3), round(e["F"], 1), round(e["se"], 3), e["n"]]
                                for t, e in res["rho_c"]["par_type"].items()},
                      "rho_c_commune": res["rho_c"]["commune"]}, ensure_ascii=False, default=float))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest())
    return 0


if __name__ == "__main__":
    sys.exit(main())
