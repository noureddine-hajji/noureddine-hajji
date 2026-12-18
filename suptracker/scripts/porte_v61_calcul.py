"""Pre-registration v61: no drawn salary, no veto on an unpublished one; business-school bachelors also read on the following
diploma (« sous condition de poursuite d'études »), both readings published.

    python scripts/porte_v61_calcul.py      # writes docs/robustesse/porte-v61.json ONCE

Refused unless v61 is published with its digest and no v61 result exists yet. On the warehouse of the day (v61 5):
  1. the v50 profiles rule (every published promotion, the published salary threshold);
  2. the classes A and B with v61's rules (2,000 draws), the commerce bachelors' second reading beside;
  3. a control reading WITHOUT the v61 rules on the same warehouse and draws (no T3), to split the rules' effect from the file's;
  4. the T3 of v50 section 3, seed 2030, per formation; the second readings' own T3;
  5. the gate, the classement kept and the confidence indices of v50 section 4, unchanged.
It stops without writing if the warehouse digest moved during the run. The result is written once, whatever it says; its
SHA-256 then goes into `robustesse_v16.EMPREINTE_PORTE_V61` in its own commit.
"""
from __future__ import annotations

import collections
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

SRC = config.DATA_DIR / "sources"


def _publie() -> str | None:
    publies = {e[0]: e[3] for e in M.PREENREGISTREMENT}
    if publies.get("61") != hashlib.sha256((ROOT / V.DOC61).read_bytes()).hexdigest():
        return None
    return publies["61"]


def lecture_txt(x: list | None) -> str | None:
    return "".join(map(str, x)) if x else None


def non_voisines(code: str | None) -> bool:
    """A reading of two classes that do not touch (« 13 »)."""
    return bool(code) and len(code) == 2 and int(code[1]) - int(code[0]) > 1


def origine_salaire(rec: dict) -> str:
    """v61 4.3: where the salary of a classed record comes from."""
    if rec.get("sal") is None:
        return "aucun"
    return "publié" if rec.get("sal_pub") else "formations proches"


def resume(rows_: dict, t3: dict, porte: dict) -> dict:
    """Per formation, compact: classes A and B, stability and two-apart share under the classement kept, confidence (v50 4.3)."""
    k = porte["classement"]
    pf = t3["par_formation"][k]
    out = {}
    for cod, x in sorted(rows_.items()):
        if not x.get("classe"):
            continue
        st, dx = pf.get(cod, (None, None))
        conf = V.confiance_formation_v50(st, dx, porte["confiance"]) if st is not None else None
        out[cod] = [lecture_txt(x["classe"]), lecture_txt(x["classeB"]), st, dx, conf]
    return out


def main() -> int:
    t0 = time.time()
    empreinte = _publie()
    if not empreinte:
        print("Pre-registration v61 is not published with its digest: nothing is computed.")
        return 1
    out_path = ROOT / V.PORTE_V61_JSON
    if out_path.exists():
        print("The v61 result is already published: never recomputed.")
        return 1
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    entrees = V.inputs_digest(con, SRC)
    r = V.rows(con)
    ann = V.ipc(SRC)["annuel"]
    inp = V.socle_inputs(con, SRC)
    if not inp or "forms" not in inp:
        print("The socle inputs are not readable: nothing is computed.")
        return 1
    mw = V.master_weights(con)
    prof16 = json.loads((ROOT / V.PROFILS_JSON).read_text())
    fen = V.fenetres_v50(r)
    prof = V.profils(r, inp, ann, mw, fenetres=fen)
    seuil_bouge = prof["seuils_salaire"] != prof16["seuils_salaire"]
    prof["seuils_salaire"] = prof16["seuils_salaire"]          # v50 2: the published threshold, unchanged
    seuils = {(k.split("|")[0], int(k.split("|")[1])): v for k, v in prof16["seuils_salaire"].items()}
    print("profiles", json.dumps({h: p["e1"] for h, p in prof["profils"].items()}), "threshold recomputed differs:",
          seuil_bouge, round(time.time() - t0), flush=True)
    models = V.build_models(con, SRC)
    from suptracker import robustesse_echelle14 as E14
    from suptracker import robustesse_socle as S
    adoption = V.adoption_salaire(models["cells_sal"], models["salaire"]["lam"])
    ech = (E14.detail(con) or {}).get("formations", {})
    ctrl = V.formation_laws(models["inp"], r, models, seuils, ann, mw, ech, loi_salaire=adoption["loi"])
    sd = V.fill_salaries(ctrl)
    rows_ctrl = V.summarise(ctrl, prof, sd)
    del ctrl
    print("control", json.dumps(V.counts(rows_ctrl, cle="classeB")), round(time.time() - t0), flush=True)
    laws = V.formation_laws(models["inp"], r, models, seuils, ann, mw, ech, loi_salaire=adoption["loi"], v61=True)
    sd61 = V.fill_salaries(laws)
    rows_ = V.summarise(laws, prof, sd61)
    suites = {c: rec["suite"] for c, rec in laws.items() if rec.get("suite")}
    rows_s = V.summarise(suites, prof, sd61) if suites else {}
    print("v61", json.dumps(V.counts(rows_)), json.dumps(V.counts(rows_, cle="classeB")), round(time.time() - t0), flush=True)
    t3 = V.t3(laws, prof, sd61, V.reference_change(), graine=V.GRAINE_V61,
              statut="du jour, sur des données déjà vues", par_formation=True)
    t3s = V.t3(suites, prof, sd61, None, graine=V.GRAINE_V61, statut="seconde lecture des bachelors",
               par_formation=True) if suites else None
    res_t4 = json.loads((ROOT / V.RESULTAT_JSON).read_text()) if (ROOT / V.RESULTAT_JSON).exists() else None
    cov = ((S.stored(con) or {}).get("couverture") or {}).get("couverture")
    porte = V.porte_v50(cov, res_t4, t3)
    par = resume(rows_, t3, porte)
    par_s = resume(rows_s, t3s, porte) if t3s else {}
    repartition = {n: sum(1 for v in par.values() if v[4] == n) for n in V.NIVEAUX_CONF_V50}

    # v61 5: the counts published
    p50 = json.loads((ROOT / V.PORTE_V50_JSON).read_text())["formations"]
    fili = {c: x["fili"] for c, x in rows_.items()}
    com = {c for c, rec in laws.items() if rec.get("condition") == "poursuite" or rec.get("suite")}
    nv = {"v50_A": sum(non_voisines(v[0]) for v in p50.values()), "v50_B": sum(non_voisines(v[1]) for v in p50.values()),
          "controle_A": sum(non_voisines(lecture_txt(x.get("classe"))) for x in rows_ctrl.values()),
          "controle_B": sum(non_voisines(lecture_txt(x.get("classeB"))) for x in rows_ctrl.values()),
          "v61_A": sum(non_voisines(v[0]) for v in par.values()), "v61_B": sum(non_voisines(v[1]) for v in par.values())}
    def par_classe(d, i):
        return dict(collections.Counter(d[c][i] for c in sorted(com) if c in d))
    ecoles = {"formations": len(com),
              "seule_lecture_poursuite": sum(1 for c in com if laws[c].get("condition") == "poursuite"),
              "deux_lectures": len(suites),
              "lecture": dict(collections.Counter((laws[c] if laws[c].get("condition") == "poursuite" else laws[c]["suite"])
                                                  .get("lecture") for c in sorted(com))),
              "v50_B": par_classe(p50, 1), "v61_B": par_classe(par, 1),
              "v61_B_poursuite_des_deux_lectures": dict(collections.Counter(v[1] for v in par_s.values()))}
    origine = dict(collections.Counter(origine_salaire(rec) for c, rec in laws.items() if c in par))
    def changes(a: dict, b: dict, i: int) -> int:
        return sum(1 for c in a if c in b and a[c][i] != b[c][i])
    ctrl_c = {c: [lecture_txt(x.get("classe")), lecture_txt(x.get("classeB"))] for c, x in rows_ctrl.items() if x.get("classe")}
    changements = {"regles_A": changes(ctrl_c, par, 0), "regles_B": changes(ctrl_c, par, 1),
                   "fichier_A": changes(p50, ctrl_c, 0), "fichier_B": changes(p50, ctrl_c, 1)}
    if V.inputs_digest(con, SRC) != entrees:
        print("The warehouse moved during the run: nothing is written (v61 5.6).")
        return 1
    from suptracker import passerelles as PA
    res = {"preenregistrement": {"version": "61", "empreinte": empreinte}, "entrees": entrees,
           "session_monmaster": PA.latest_session(con), "seuil_recalcule_different": seuil_bouge,
           "fenetres": {"e1": {str(h): list(v) for h, v in fen["e1"].items()}, "bts": list(fen["bts"])},
           "profils": prof["profils"], "bts": prof["bts"], "seuils_salaire": prof["seuils_salaire"],
           "comptes": V.counts(rows_), "comptes_B": V.counts(rows_, cle="classeB"),
           "controle": {"comptes": V.counts(rows_ctrl), "comptes_B": V.counts(rows_ctrl, cle="classeB")},
           "t3": {k: v for k, v in t3.items() if k != "par_formation"},
           "t3_seconde_lecture": {k: v for k, v in t3s.items() if k != "par_formation"} if t3s else None,
           "porte": porte, "confiance_formations": repartition, "non_voisines": nv, "ecoles_commerce": ecoles,
           "origine_salaire": origine, "changements": changements, "formations": par, "seconde_lecture": par_s,
           "poursuite": sorted(c for c in com if laws[c].get("condition") == "poursuite"),
           "colonnes": ["classe A", "classe B", "stabilité (classement retenu)", "deux classes d'écart", "confiance"]}
    body = json.dumps(res, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=float) + "\n"
    out_path.write_text(body)
    print(json.dumps({"lecture": t3["lecture"], "B": t3["B"]["lecture"], "porte": porte, "confiance": repartition,
                      "non_voisines": nv, "ecoles": ecoles, "origine": origine, "changements": changements},
                     ensure_ascii=False, default=float))
    print("SHA-256", hashlib.sha256(body.encode()).hexdigest(), "bytes", len(body), "seconds", round(time.time() - t0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
