"""The rm16 chain of pre-registrations v16 and v17, one step per call, in this order (v16 section 11):

    python scripts/v16_chaine.py profils      # docs/robustesse/profils-v19.json (v19: profils-v16.json read one promotion per unit), ONCE; its digest -> EMPREINTE_PROFILS (own commit)
    python scripts/v16_chaine.py edm          # docs/robustesse/edm-t4-v16.json, ONCE; its digest -> EMPREINTE_EDM (own commit)
    python scripts/v16_chaine.py essai        # docs/robustesse/t4-v16-resultat.json, ONCE (exploratory)
    python scripts/v16_chaine.py previsions   # docs/robustesse/t4-v16-previsions-2025.json, ONCE; digest -> EMPREINTE_PREVISIONS
    python scripts/v16_chaine.py classes      # docs/robustesse/v16-classes.json: classes, T3, gate, for the inputs read

Each step refuses to run before the previous one is published with its digest, and a written file is never recomputed (the
classes are recomputed only for other inputs: their digest is stored in the file). The build estimates nothing.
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
from suptracker import robustesse_v16 as V  # noqa: E402

SRC = config.DATA_DIR / "sources"


def _digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _published(rel: str, dg: str | None) -> bool:
    p = ROOT / rel
    return dg is not None and p.exists() and _digest(p) == dg


def _write(rel: str, obj: dict, compact: bool = False) -> str:
    # The classes file (rewritten for each set of inputs, no frozen digest) is written compact: it ships in the
    # Vercel function, whose size the red team TP7 caps (v26 added classement B: +1.5 MB indented).
    sep = {"separators": (",", ":")} if compact else {"indent": 1}
    body = json.dumps(obj, ensure_ascii=False, sort_keys=True, default=float, **sep) + "\n"
    (ROOT / rel).write_text(body)
    return hashlib.sha256(body.encode()).hexdigest()


def main(step: str) -> int:
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    if step == "profils":
        if V.EMPREINTE_PROFILS is not None or (ROOT / V.PROFILS_JSON).exists():
            print("The v16 profiles are already published: never recomputed.")
            return 1
        ann = V.ipc(SRC)
        if not ann["controle"]["ok"]:
            print("The Insee series 011814613 / 011814614 do not follow from 011814612: stopped.", ann["controle"])
            return 1
        r = V.rows(con)
        res = V.profils(r, V.socle_inputs(con, SRC), ann["annuel"], V.master_weights(con))
        res["ipc_controle"] = ann["controle"]
        print(json.dumps(res["profils"], ensure_ascii=False), json.dumps(res["bts"]))
        print("SHA-256", _write(V.PROFILS_JSON, res))
        return 0
    if not _published(V.PROFILS_JSON, V.EMPREINTE_PROFILS):
        print("The profiles are not published with their digest: refused (v16 6).")
        return 1
    r = V.rows(con)
    if step == "edm":
        if V.EMPREINTE_EDM is not None or (ROOT / V.EDM_JSON).exists():
            print("The minimum detectable effect is already published: never recomputed.")
            return 1
        compo, _ = V.composition(con, r, V.socle_inputs(con, SRC))
        cells = [c for c in V.cells(r, "emploi", compo) if c["t"] < min(y[s] for y in V.RETRO for s in V.HORIZONS)]
        res = V.edm(cells)
        print(json.dumps(res, ensure_ascii=False))
        print("SHA-256", _write(V.EDM_JSON, res))
        return 0
    if step == "essai":
        if not _published(V.EDM_JSON, V.EMPREINTE_EDM):
            print("The minimum detectable effect is not published with its digest: test refused.")
            return 1
        if (ROOT / V.RESULTAT_JSON).exists():
            print("The retrospective T4 of v16 has already run: never recomputed.")
            return 1
        from suptracker import robustesse_t4 as T4
        e = json.loads((ROOT / V.EDM_JSON).read_text())
        compo, _ = V.composition(con, r, V.socle_inputs(con, SRC))
        res = V.essai(V.cells(r, "emploi", compo), V.cells(r, "e1", compo), e, T4.reference_links(con))
        _write(V.RESULTAT_JSON, res)
        print(json.dumps({k: res[k] for k in ("verdict", "porte_t4")}, ensure_ascii=False, default=float))
        return 0
    if step == "previsions":
        if not (ROOT / V.RESULTAT_JSON).exists():
            print("The retrospective result comes first (v16 11): refused.")
            return 1
        if V.EMPREINTE_PREVISIONS is not None or (ROOT / V.PREVISIONS_JSON).exists():
            print("The v16 forecasts of promotion 2025 are already frozen: never recomputed.")
            return 1
        # v20 3: training cells with their composition, each 2025 target with its own entry session's
        compo, _ = V.composition(con, r, V.socle_inputs(con, SRC), cibles=V.CONF)
        cells = [c for c in V.cells(r, "emploi", compo) if c["t"] < V.CONF[c["source"]]]
        res = V.previsions(cells, xs={k: v for k, v in compo.items() if k[2] == V.CONF[k[0]]})
        res["composition_cibles"] = sum(1 for k in compo if k[2] == V.CONF[k[0]])
        res["empreinte_cellules"] = V.empreinte_cellules(cells)
        print("cells", len(res["cellules"]), "SHA-256", _write(V.PREVISIONS_JSON, res))
        return 0
    if step == "classes":
        t0 = time.time()
        dg = V.inputs_digest(con, SRC)
        p = ROOT / V.CLASSES_JSON
        previous = json.loads(p.read_text()) if p.exists() else {}
        if previous.get("entrees") == dg:
            print("The classes are already computed for these inputs.")
            return 1
        prof = json.loads((ROOT / V.PROFILS_JSON).read_text())
        ann = V.ipc(SRC)["annuel"]
        M = V.build_models(con, SRC)
        mw = V.master_weights(con)
        seuils = {(k.split("|")[0], int(k.split("|")[1])): v for k, v in prof["seuils_salaire"].items()}
        from suptracker import robustesse_echelle14 as E14
        from suptracker import robustesse_socle as S
        # v26 1: the salary replacement law's adoption test, run before the laws are drawn
        adoption = V.adoption_salaire(M["cells_sal"], M["salaire"]["lam"])
        laws = V.formation_laws(M["inp"], r, M, seuils, ann, mw, (E14.detail(con) or {}).get("formations", {}),
                                loi_salaire=adoption["loi"])
        sd = V.fill_salaries(laws)
        rows_ = V.summarise(laws, prof, sd)
        ref_change = V.reference_change()
        t3 = V.t3(laws, prof, sd, ref_change)                        # v26 3: exploratory, seed 2027, A and B
        # v26 3: the confirmatory T3 (seed 2028) once, on the first classes built with newer insertion data; kept afterwards
        t3_conf = previous.get("t3_confirmatoire")
        if t3_conf is None and V.donnees_nouvelles(M["cells_e1"] + M["cells_sal"]):
            t3_conf = V.t3(laws, prof, sd, ref_change, graine=V.GRAINE_CONF, statut="confirmatoire")
        res_t4 = json.loads((ROOT / V.RESULTAT_JSON).read_text()) if (ROOT / V.RESULTAT_JSON).exists() else None
        cov = ((S.stored(con) or {}).get("couverture") or {}).get("couverture")
        out = {"version": V.VERSION, "entrees": dg, "modeles": {k: {"hyper": {a: round(b, 4) for a, b in M[k]["hyper"].items()},
                                                                   "lambda": M[k]["lam"], "cellules": M[k]["cellules"]}
                                                               for k in ("e1", "e1_ij", "salaire")},
               "composition": M["compo"], "ecart_type_salaire": round(sd, 4), "loi_salaire": adoption,
               "comptes": V.counts(rows_), "comptes_B": V.counts(rows_, cle="classeB"), "t3": t3,
               "t3_confirmatoire": t3_conf, "porte": V.porte(cov, res_t4, t3_conf), "formations": rows_}
        _write(V.CLASSES_JSON, out, compact=True)
        print(json.dumps({k: out[k] for k in ("loi_salaire", "comptes", "comptes_B", "t3", "porte")}, ensure_ascii=False,
                         default=float)[:4000])
        print("seconds", round(time.time() - t0))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
