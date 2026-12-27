"""Pre-registration v62: freeze today's clear messages, and the two tests that will judge them (docs/robustesse/preenregistrement-v62.md).

    python scripts/messages_v62.py geler      writes docs/robustesse/messages-v62.json ONCE (refuses when it exists)
    python scripts/messages_v62.py test-a     test A: the frozen messages against the blocks of the warehouse opened (section 5)
    python scripts/messages_v62.py passe      the gap of the frozen groups on PAST Dares employment (described, never a verdict)
    python scripts/messages_v62.py test-b     test B, only when the Dares file contains 2027 (section 6)

Read only on the warehouse. The digest of the frozen file is `methode_robustesse.EMPREINTE_MESSAGES`, set in its own commit.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

GEL = ROOT / "docs" / "robustesse" / "messages-v62.json"
NETS = ("favorable", "regarder")
GARDE_MIN, ASSEMBLAGES_MIN = 0.90, 21                          # test A
AVANT, APRES = (2022, 2023, 2024), (2025, 2026, 2027)          # test B
REPARTITION = (2019, 2020, 2021)                               # the years that split a job over its FAP families, frozen
TIRAGES, GRAINE, REFUTE, COMPARABLES_MIN = 20000, 2031, 1.0, 0.80


def encode(d) -> bytes:
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8") + b"\n"


def lire_blocs():
    import duckdb
    from suptracker import config
    from suptracker import rapports as RP
    c = duckdb.connect(str(RP.textes_path(Path(config.DB_PATH))), read_only=True)
    forms = {k: json.loads(d) for k, d in c.execute("SELECT cod_aff_form, data FROM r35_formation").fetchall()}
    jobs = {k: json.loads(d) for k, d in c.execute("SELECT met_id, data FROM r35_metier").fetchall()}
    r = c.execute("SELECT data FROM r35_diagnostic WHERE cle = 'debouches_v62'").fetchone()
    c.close()
    return forms, jobs, json.loads(r[0]) if r else None


def familles(con, mets, emploi: dict) -> dict:
    """{job: {FAP-2021 family (228): share}}: its families through its ROME codes, split by their mean employment of REPARTITION."""
    liens: dict = {}
    for m, f in con.execute("""SELECT DISTINCT mr.met_id, f.fap228 FROM (SELECT met_id, rome FROM core.onisep_metier_rome
            UNION SELECT met_id, rome FROM core.onisep_metier WHERE rome IS NOT NULL UNION SELECT met_id, rome FROM core.nomen_metier_rome_titre) mr
            JOIN core.nomen_rome_fap2021 r USING (rome) JOIN core.nomen_fap2021 f USING (fap341)""").fetchall():
        if m in mets and f in emploi:
            liens.setdefault(m, set()).add(f)
    out = {}
    for m, fs in liens.items():
        e = {f: moyenne(emploi[f], REPARTITION) or 0.0 for f in sorted(fs)}
        t = sum(e.values())
        if t:
            out[m] = {f: v / t for f, v in e.items() if v}
    return out


def moyenne(serie: dict, annees):
    v = [serie[a] for a in annees if serie.get(a) is not None and not math.isnan(serie[a])]
    return sum(v) / len(v) if v else None


def geler() -> int:
    if GEL.exists():
        print(f"refus : {GEL.name} existe déjà ; un gel ne se refait pas")
        return 2
    import duckdb
    from suptracker import config
    from suptracker import robustesse as RJ
    from suptracker import robustesse_formation as RF
    from suptracker import robustesse_message as RM
    forms, jobs, deb = lire_blocs()
    if not deb or any(forms[c].get("model_version") != RF.MODEL_VERSION for c in deb["formations"]):
        print("refus : l'entrepôt n'a pas été construit avec cette version")
        return 3
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    titres = {c: " | ".join(x for x in v if x) for c, *v in con.execute("""SELECT cod_aff_form, any_value(form_lib_voe_acc), any_value(fil_lib_voe_acc)
        FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) GROUP BY 1""").fetchall()}
    groupes: dict = {}
    for c, i in deb["formations"].items():
        if forms[c]["message"] in NETS:
            groupes.setdefault((forms[c]["message"], i), []).append(c)
    fam = familles(con, {m for _, i in groupes for m in deb["assemblages"][i]}, RJ.dares_emploi())
    lignes = []
    for (message, i), codes in sorted(groupes.items(), key=lambda kv: (kv[0][0], -len(kv[1]), kv[0][1])):
        poids, f = deb["assemblages"][i], {}
        t = sum(w for m, w in poids.items() if m in fam)
        for m, w in poids.items():
            for k, v in fam.get(m, {}).items():
                f[k] = f.get(k, 0) + w * v / t
        lignes.append({"message": message, "ocde_confirme": forms[codes[0]]["ocde_confirme"], "diplomes": sorted({titres[c] for c in codes}),
                       "formations": sorted(codes), "metiers": poids, "familles": {k: round(v, 10) for k, v in sorted(f.items())}})
    mets = sorted({m for a in lignes for m in a["metiers"]})
    from suptracker import methode_robustesse as MR
    d = {"version": "62", "date": "2026-12-27", "preenregistrement": {e[0]: e[3] for e in MR.PREENREGISTREMENT}["62"],
         "modele": {"metiers": RJ.MODEL_VERSION, "formations": RF.MODEL_VERSION},
         "regle": {"part": RM.PART, "tirages": RM.TIRAGES, "tenue": RM.TENUE, "graine": RM.GRAINE, "distincts": RM.MIN_DISTINCTS,
                   "moitie": RM.MOITIE, "lectures": list(RM.LECTURES)},
         "metiers": {m: {"s2": jobs[m]["scenarios"]["S2"], "exposition": jobs[m]["composantes"]["exposition"],
                         "demande": jobs[m]["composantes"]["demande"]} for m in mets},
         "assemblages": lignes}
    GEL.write_bytes(encode(d))
    print(len(lignes), "assemblages,", sum(len(a["formations"]) for a in lignes), "formations ;", hashlib.sha256(GEL.read_bytes()).hexdigest())
    return 0


# ------------------------------------------------------------------------------------------------------------ test A
def test_a(gel: dict, forms: dict) -> dict:
    """Section 5: the rule replayed on new data (the warehouse's own blocks) against the frozen messages."""
    n = gardes = parties = opposes = 0
    tenus = []
    for a in gel["assemblages"]:
        restent = [forms[c] for c in a["formations"] if (forms.get(c) or {}).get("message")]
        ok = sum(b["message"] == a["message"] for b in restent)
        n, gardes, parties = n + len(restent), gardes + ok, parties + len(a["formations"]) - len(restent)
        opposes += sum(b["message"] in NETS and b["message"] != a["message"] for b in restent)
        tenus.append(bool(restent) and ok == len(restent))
    return {"formations": n, "gardees": gardes, "parties": parties, "opposees": opposes, "assemblages_gardes": sum(tenus),
            "bouges": [a["diplomes"][0] for a, t in zip(gel["assemblages"], tenus) if not t],
            "reussi": bool(n) and gardes / n >= GARDE_MIN and sum(tenus) >= ASSEMBLAGES_MIN and not opposes}


# ------------------------------------------------------------------------------------------------------------ test B
def ecart(gel: dict, emploi: dict, avant=AVANT, apres=APRES) -> dict:
    """Section 6: G in points of log employment a year, clustered on the FAP domains (first letter), bounds by sign flips."""
    import numpy as np
    noms = sorted({f for a in gel["assemblages"] for f in a["familles"]})
    ans = sum(apres) / len(apres) - sum(avant) / len(avant)
    brut = {f: (math.log(y / x) * 100 / ans) for f in noms
            if (x := moyenne(emploi.get(f, {}), avant)) and (y := moyenne(emploi.get(f, {}), apres))}
    commun = sum(brut.values()) / len(brut)
    x = np.array([brut.get(f, commun) for f in noms])
    P = np.array([[a["familles"].get(f, 0.0) for f in noms] for a in gel["assemblages"]])
    fav = np.array([a["message"] == "favorable" for a in gel["assemblages"]])
    d = P[fav].mean(0) - P[~fav].mean(0)
    s = d * (x - P.mean(0) @ x)
    dom = sorted({f[0] for f in emploi})
    grappes = np.array([s[[f[0] == q for f in noms]].sum() for q in dom])
    signes = np.random.default_rng(GRAINE).choice([-1, 1], (TIRAGES, len(dom)))
    hasard = (signes * grappes).sum(1)
    g, marge = float(d @ x), float(np.quantile(hasard, 0.95))
    bas, haut, part = g - marge, g + marge, len(brut) / len(noms)
    confirme, refute = bas > 0, haut < REFUTE
    verdict = "indécis" if part < COMPARABLES_MIN or confirme == refute else "confirmé" if confirme else "réfuté"
    return {"G": round(g, 2), "erreur_type": round(float((grappes ** 2).sum() ** 0.5), 2), "bas": round(bas, 2), "haut": round(haut, 2),
            "p_bilaterale": round(float((abs(hasard) >= abs(g) - 1e-12).mean()), 3), "domaines": len(dom), "comparables": round(part, 3),
            "verdict": verdict}


def main(argv) -> int:
    quoi = argv[0] if argv else ""
    if quoi == "geler":
        return geler()
    if quoi not in ("test-a", "passe", "test-b"):
        print(__doc__)
        return 2
    from suptracker import methode_robustesse as MR
    corps = GEL.read_bytes()
    if hashlib.sha256(corps).hexdigest() != MR.EMPREINTE_MESSAGES:
        print("refus : le fichier gelé n'a pas l'empreinte publiée")
        return 3
    gel = json.loads(corps)
    if quoi == "test-a":
        print(json.dumps(test_a(gel, lire_blocs()[0]), ensure_ascii=False))
        return 0
    from suptracker import robustesse as RJ
    emploi = RJ.dares_emploi()
    if quoi == "passe":
        for av, ap in (((2012, 2013, 2014), (2022, 2023, 2024)), ((2004, 2005, 2006), (2022, 2023, 2024))):
            r = ecart(gel, emploi, av, ap)
            r.pop("verdict")                       # the past never gives a verdict
            print(av[0], ap[-1], json.dumps(r, ensure_ascii=False))
        return 0
    if max(a for v in emploi.values() for a in v) < APRES[-1]:
        print("trop tôt : le fichier de la Dares ne contient pas encore 2027")
        return 4
    print(json.dumps(ecart(gel, emploi), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
