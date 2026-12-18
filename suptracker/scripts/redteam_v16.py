"""Red team of pre-registrations v16 and v17 (`suptracker/robustesse_v16.py`): the version 1 chain of the specification's revision 125.

  VK1 wiring: nothing a student reads uses the module; the build never estimates; the method page prints it right after T4; the
      frozen forecasts stay out of the Vercel bundle; every step of scripts/v16_chaine.py refuses to run out of order or twice;
      NumPy is imported on the first calculation only.
  VK2 constants = the deposited texts of v16 and v17; v17's digest published.
  VK3 reader on crafted staging tables: the key carries the UAI (two sites of one establishment = two units), a key carried twice
      raises, national rows kept only for « all » diplomas, cells under 20 leavers dropped, E1 = t_sal x p / 100 + t_ns, the
      employment rate = t_sal + t_ns, the salary's noise, an InserJeunes cumul = its last year.
  VK4 prices: crafted Insee files: the annual mean of twelve months, an incomplete year not read, a changed label refused, the two
      control series checked; constant 2021 euros of promotion + 2.
  VK5 the model by own oracles: the process correlation built from the AR(1) recursion itself; the log posterior by a dense normal
      density and the priors; each formation's law by the dense conditional normal; the hyperparameters recovered on a simulated
      world.
  VK6 ELECTRE Tri-B by an own scalar implementation: concordance, veto, q / p / v rules, pessimistic assignment, lambda.
  VK7 small rules: weighted centile, the class shown (70 %), the most probable class (tie to the higher), salary thresholds
      (middle of three, BUT -> licence professionnelle), the licence mixture, T3's Dirichlet (CV 25 % on the largest weight), the
      reference's change share.
  VK8 method page: sentences follow the files; pending sentences without them; a verdict that disagrees raises; escaped; <= 30
      words a sentence.
  VK9 real data: the published profiles are reproduced exactly; the published files match their digests; the classes file was
      computed on the current inputs (else said); every formation of the latest campaign is in it.
  VK10 mutation test: every seeded bug is caught.
  VK11 v61: the salary's veto only on a published salary (own oracle), never a drawn salary, the stable employment alone without
      one (A and B), B blind to an unpublished salary, a published one still vetoes; the business-school bachelor rule (« Bac + 3 »
      or « + 4 » only, the same title at « Bac + 5 »); at least 5 published salaries per type; seed 2030; the run script refuses to
      run twice and checks the warehouse digest.

Run: python scripts/redteam_v16.py [--real]
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import redteam_echelle as RT12  # noqa: E402  (module loader, text)

SRC = {"v": ROOT / "suptracker" / "robustesse_v16.py", "mr": ROOT / "suptracker" / "methode_robustesse.py",
       "build": ROOT / "suptracker" / "build.py", "sc": ROOT / "scripts" / "v16_chaine.py"}
DOC16 = ROOT / "docs" / "robustesse" / "preenregistrement-v16.md"
DOC17 = ROOT / "docs" / "robustesse" / "preenregistrement-v17.md"
DOC18 = ROOT / "docs" / "robustesse" / "preenregistrement-v18.md"
DOC19 = ROOT / "docs" / "robustesse" / "preenregistrement-v19.md"
CHECKS = []
text = RT12.text


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, real: bool = False, src: dict | None = None):
        self.real = real
        self.src = {k: p.read_text() for k, p in SRC.items()}
        self.src.update(src or {})
        self.V = RT12.load(SRC["v"], "suptracker.robustesse_v16_rt", self.src["v"])
        self.MR = RT12.load(SRC["mr"], "suptracker.methode_robustesse_rt16", self.src["mr"])
        self.MR.V16 = self.V


# ------------------------------------------------------------------------------------------------------------- VK1, VK2
@check("VK1 wiring: shadow only, nothing estimated at build, page after T4, forecasts out of the bundle, steps in order")
def vk1(c: Ctx):
    bad = []
    if "robustesse_v16" in c.src["build"]:
        bad.append("the build imports the v16 chain (it must never estimate)")
    if "{t4_html()}\n{v16_html()}" not in c.src["mr"]:
        bad.append("the method page does not print the v16 chain right after T4")
    # robustesse_projection (v51/v52) reads the v50 gate's classes through the v16 chain; it is run by its own script only and
    # the build never imports it
    if "robustesse_projection" in c.src["build"]:
        bad.append("the build imports the 2035 projection (it must never estimate)")
    for p in sorted((ROOT / "suptracker").rglob("*.py")):
        if (p.name not in ("robustesse_v16.py", "methode_robustesse.py", "robustesse_projection.py")
                and "robustesse_v16" in p.read_text()):
            bad.append(f"{p.name} reads the v16 chain")
    for p in (ROOT / "suptracker" / "static").glob("*.js"):
        if "v16" in p.read_text() and re.search(r"robustesse_v16|v16-classes|profils-v16", p.read_text()):
            bad.append(f"{p.name} reads the v16 chain")
    if "**/docs/robustesse/t4-v16-previsions-*.json" not in (ROOT / ".vercelignore").read_text().splitlines():
        bad.append("the v16 forecasts are not kept out of the Vercel bundle")
    sc = c.src["sc"]
    for need, why in (('if not _published(V.PROFILS_JSON, V.EMPREINTE_PROFILS):', "steps after the profiles before their digest"),
                      ('if not _published(V.EDM_JSON, V.EMPREINTE_EDM):', "the test before the MDE's digest"),
                      ('if not (ROOT / V.RESULTAT_JSON).exists():', "the forecasts before the retrospective result"),
                      ('if V.EMPREINTE_PROFILS is not None or (ROOT / V.PROFILS_JSON).exists():', "profiles recomputed"),
                      ('if V.EMPREINTE_EDM is not None or (ROOT / V.EDM_JSON).exists():', "MDE recomputed"),
                      ('if (ROOT / V.RESULTAT_JSON).exists():', "retrospective recomputed"),
                      ('if V.EMPREINTE_PREVISIONS is not None or (ROOT / V.PREVISIONS_JSON).exists():', "forecasts recomputed"),
                      ('c["t"] < V.CONF[c["source"]]', "forecasts read the target promotion"),
                      ('c["t"] < min(y[s] for y in V.RETRO for s in V.HORIZONS)', "the MDE reads the target promotions")):
        if need not in sc:
            bad.append(f"v16_chaine.py allows {why}")
    for need, why in (('w = master_weight(mweights, pid, disc, mrows, t, h)', "a licence's masters weighed at another promotion (v25)"),
                      ('e1, sal, pub_sal = rec["alt24"]["e1"], rec["alt24"]["sal"], rec["alt24"].get("sal_pub", False)',
                       "the 24-month alternative keeps the 30-month salary or its status (v24)"),
                      ('rec["alt24"] = alt_entry(a_e1, a_sal, predictive(T_LICENCE, me1, 24, sp_own=spec[u]), a_pub)',
                       "a licence's alternative without its salary status (v24 1) or its line's attributes (v26 1)"),
                      ('predictive(typ, me1, 24, sp_own=spec[u]), a_pub)',
                       "a school's alternative without its salary status (v24 1) or its line's attributes (v26 1)"),
                      ('sp_s = remplacement_salaire(sp, sp_own) if loi_salaire == "b" else sp',
                       "the salary replacement law ignores the adoption test (v26 1)"),
                      ('adoption = V.adoption_salaire(M["cells_sal"], M["salaire"]["lam"])', "no adoption test before the laws (v26 1)"),
                      ('loi_salaire=adoption["loi"])', "the laws do not read the adopted salary law (v26 1)"),
                      ('t3_conf = previous.get("t3_confirmatoire")', "the confirmatory T3 recomputed (v26 3)"),
                      ('t3_conf = V.t3(laws, prof, sd, ref_change, graine=V.GRAINE_CONF, statut="confirmatoire")',
                       "the confirmatory T3 without seed 2028 (v26 3)"),
                      ('"porte": V.porte(cov, res_t4, t3_conf)', "the gate reads the exploratory T3 (v26 3)"),
                      ('V.donnees_nouvelles(M["cells_e1"] + M["cells_sal"])',
                       "the confirmatory T3 started by raw rows the models do not read (v26 3, Codex PR #210)"),
                      ('e1_pub=bts_pub(hh, t)', "an extrapolated BTS counted as published (v23 1)"),
                      ('pr = predictive(T_LICENCE, me1, h, sp_own=spec[u])', "a licence's replacement law read at another horizon (v23 2)"),
                      ('pr = predictive(typ, me1, h, sp_own=spec[u])', "a school's replacement law read at another horizon (v23 2)"),
                      ('pred_e1, pred_sal = rec["alt24"].get("pred_e1"), rec["alt24"].get("pred_sal")',
                       "the 24-month alternative replaced by 30-month laws (v23 2)"),
                      ('ECHELLE_LUE = {"E": "réduite", "D": "faible", "C": "réduite"}', "the chain does not read the ladder's C last (v22 1)"),
                      ('if e and e.get("niveau") in ECHELLE_LUE and', "the chain reads ladder levels outside E, D, C (v22 1)"),
                      ('        sp = spec_at(sp, t, xmap)\n', "a unit's law reads another promotion's composition (v21 1)"),
                      ('autre_type = sp["type"] not in sal_types', "the salary fallback ignores the convertible promotions (v21 2)"),
                      ('pub = sal_publie(hz_sal, sp.get("unite"), h, tt)', "a salary counted published at another promotion (v21 3)"),
                      ('val = sans_x([train[i] for i in val_i], sub)', "the lambda choice reads a composition the fit cannot estimate (v20 1)"),
                      ('compo, _ = V.composition(con, r, V.socle_inputs(con, SRC), cibles=V.CONF)', "the 2025 forecasts without the composition (v20 3)"),
                      ('tag = bts_tag(ln)', "a BTS's type is not read from its linked cell (v19 2)"),
                      ('pr = predictive(f"BTS {tag}", mij, 24)', "a BTS's predictive law is not its own type's (v19 2)")):
        if need not in c.src["v"] and need not in c.src["sc"]:
            bad.append(why)
    if re.search(r"^(import numpy|from numpy)", c.src["v"], re.M) or "np = _NumpyOnFirstUse()" not in c.src["v"]:
        bad.append("the v16 module imports NumPy when the site loads it")
    if c.src["v"] == SRC["v"].read_text() and c.src["mr"] == SRC["mr"].read_text():
        prog = ("import sys; sys.modules['numpy'] = None; sys.modules['pandas'] = None\n"
                "import suptracker.api\nfrom suptracker import robustesse_v16 as V\nV.stored()\n")
        r = subprocess.run([sys.executable, "-c", prog], cwd=ROOT, capture_output=True, text=True, timeout=300)
        if r.returncode:
            bad.append("the site does not start without NumPy: " + (r.stderr.strip().splitlines() or ["?"])[-1])
    return not bad, "; ".join(bad) or "build never estimates; page after T4; bundle light; steps guarded; site starts without NumPy"


@check("VK2 constants = the deposited texts of v16 and v17; digest of v17 published")
def vk2(c: Ctx):
    V, bad = c.V, []
    d16, d17 = " ".join(DOC16.read_text().split()), " ".join(DOC17.read_text().split())
    want = {"POIDS": (0.60, 0.40), "LAMBDA": 0.67, "SEUIL_SEUL": 0.70, "Q_E1": 2.0, "Q_SAL": 0.02,
            "CENTILES": (0.10, 0.30, 0.70, 0.90), "PROMOS_PROFILS": (2019, 2020, 2021), "N_TIRAGES": 2000, "GRAINE": 2027,
            "GRAINE_CONF": 2028, "N_T3": 5000, "N_T3_TIRAGES": 500, "T3_CV": 0.25, "T3_TABLES": 0.10, "T3_SEUIL": (0.9, 1.1),
            "T3_MEME": 0.90, "T3_DEUX": 0.01, "BETA_A": 8.0, "BETA_B": 2.0, "SEUIL_SORTANTS": 20, "PORTE_COUVERTURE": 0.60,
            "IPC_ANNEE_EUROS": 2021, "MESURE_DECALAGE": 2, "DEMI_LARGEUR_Z": 1.645, "CLASSE_PLAFOND": 3,
            "HORIZONS": {"insersup": (6, 12, 18, 24, 30), "inserjeunes": (6, 12, 18, 24)},
            "JUGES": {"insersup": (6, 12, 18), "inserjeunes": (6, 12)}, "E1_JUGE": {"promo": 2023, "h": 30},
            "NM_TOL": 1e-6, "NM_MAX": 2000, "NM_START": (0.3, 0.3, 0.8, 0.8, 0.3), "T3_REF_CLES": ("poids", "correspondances"),
            "SEUIL_SUBSTITUT": {"Bachelor universitaire de technologie": "Licence professionnelle"},
            "PROMOS_SALAIRE_COURT": (2020, 2021, 2022), "H_SALAIRE_COURT": (12, 18),
            "CLASSES": ("Très exposée", "Plus exposée", "Dans la moyenne", "Robuste", "Très robuste")}
    for k, v in want.items():
        if getattr(V, k) != v:
            bad.append(f"{k} = {getattr(V, k)!r}, the texts say {v!r}")
    for s in ("poids 0,60", "0,40", "λ = 0,67", "70 %", "q = 2 points", "0,02 pour le rapport", "10ᵉ, 30ᵉ, 70ᵉ et 90ᵉ",
              "5 000 perturbations", "500 tirages", "Bêta(8 ; 2)", "demi-normale d'écart-type 1", "graine 2027", "1,645",
              "2 000 tirages", "moins de 20 sortants"):
        if s not in d16:
            bad.append(f"v16 no longer says {s!r}")
    for s in ("UAI", "10⁻⁶", "2 000 évaluations", "σ = 0,3, ρ = 0,8", "ρ_m^{|m − m′| / 6}", "valeur du milieu des trois",
              "licence professionnelle", "6 et 12 mois", "(haut − bas) / 2", "les poids et les tables de passage",
              "`poids` et `correspondances`", "s'ajoute"):
        if s not in d17:
            bad.append(f"v17 no longer says {s!r}")
    d18 = " ".join(DOC18.read_text().split())
    for s in ("promotions **2020, 2021 et 2022**", "**12 et 18 mois seulement**", "(bas + haut) / 2", "écart au cahier des charges",
              "« Prendre 2020-2022 »", "2 708 formations sur 2 708", "s'ajoute"):
        if s not in d18:
            bad.append(f"v18 no longer says {s!r}")
    d19 = " ".join(DOC19.read_text().split())
    for s in ("**et** la promotion", "`docs/robustesse/profils-v19.json`", "« code fautif »", "**de son type**",
              "« BTS en apprentissage »", "les compositions des admis", "`docs/robustesse/v16-t3-code-fautif.json`",
              "aucune règle n'en a été tirée", "s'ajoute"):
        if s not in d19:
            bad.append(f"v19 no longer says {s!r}")
    for v, doc in (("17", DOC17), ("18", DOC18), ("19", DOC19)):
        row = [r for r in c.MR.PREENREGISTREMENT if r[0] == v]
        if not row or row[0][2] != f"docs/robustesse/preenregistrement-v{v}.md" or row[0][3] != hashlib.sha256(doc.read_bytes()).hexdigest():
            bad.append(f"v{v}'s published digest is not the file's")
    return not bad, "; ".join(bad) or "every constant is the texts'; v17's digest published"


# ------------------------------------------------------------------------------------------------------------------ VK3
def crafted_db(path: Path, dup: bool = False):
    import duckdb
    con = duckdb.connect(str(path))
    con.execute("CREATE SCHEMA ref")
    hs = (6, 12, 18, 24, 30)
    metr = ("nb_sortants", "nb_poursuivants", "tx_sortants_en_emploi_sal_fr", "tx_sortants_en_emploi_stable",
            "tx_sortants_en_emploi_non_sal", "nb_sortants_en_emploi_sal_fr", "salaire_q1", "salaire_q2", "salaire_q3")
    mcols = [f"{m}_{h}" for m in metr for h in hs if not (m == "nb_sortants_en_emploi_sal_fr" and h == 6)]
    base = ["id_paysage_actuel", "id_paysage", "type_diplome_long", "diplome", "libelle_diplome", "sectdis", "reg_nom",
            "etablissement", "promo", "discipli_lib"]
    con.execute(f"CREATE TABLE ref.insersup ({', '.join(c + ' VARCHAR' for c in base + mcols)})")

    def row(pid, typ, dip, uai, promo, n, sal, st, ns, q=("1500", "1700", "1900"), reg="R1"):
        vals = {"nb_sortants": n, "nb_poursuivants": "10", "tx_sortants_en_emploi_sal_fr": sal,
                "tx_sortants_en_emploi_stable": st, "tx_sortants_en_emploi_non_sal": ns, "nb_sortants_en_emploi_sal_fr": "15",
                "salaire_q1": q[0], "salaire_q2": q[1], "salaire_q3": q[2]}
        return [pid, pid, typ, dip, "Lib " + dip, "s" if dip != "all" else "all", reg, uai, promo, "Droit"] + \
            [vals[m] for m in metr for h in hs if not (m == "nb_sortants_en_emploi_sal_fr" and h == 6)]
    rows = [row("P1", "Master LMD", "d1", "U1", "2022", "30", "80", "70", "5"),
            row("P1", "Master LMD", "d1", "U2", "2022", "40", "70", "60", "4,5"),            # second site: second unit
            row("P1", "Master LMD", "d1", "U1", "2023", "19", "80", "70", "5"),              # under 20 leavers
            row("all", "Master LMD", "all", None, "2021", "900", "75", "65", "3", reg="National"),
            row("all", "Master LMD", "d9", None, "2021", "900", "75", "65", "3", reg="National"),   # not an « all » diploma
            row("P2", "Licence générale", "all", "U3", "2022&2023", "30", "50", "50", "1")]   # pooled promotion
    if dup:
        rows.append(row("P1", "Master LMD", "d1", "U1", "2022", "30", "81", "70", "5"))
    con.executemany(f"INSERT INTO ref.insersup VALUES ({', '.join(['?'] * len(rows[0]))})", rows)
    ij = ("annee VARCHAR, uai VARCHAR, region VARCHAR, {} VARCHAR, libelle_formation VARCHAR, type_diplome VARCHAR, "
          "taux_emploi_6_mois VARCHAR, taux_emploi_12_mois VARCHAR, taux_emploi_18_mois VARCHAR, taux_emploi_24_mois VARCHAR")
    con.execute(f"CREATE TABLE ref.inserjeunes_lycee ({ij.format('code_formation_mefstat11')})")
    con.execute(f"CREATE TABLE ref.inserjeunes_cfa ({ij.format('code_formation_apprentissage')})")
    con.executemany("INSERT INTO ref.inserjeunes_lycee VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        ("cumul 2022-2023", "0750001A", "IDF", "32031234567", "BTS X", "BTS", "61", "66", "70", "72,5"),
        ("cumul 2023-2024", "0750003A", "IDF", "40031234567", "CAP Y", "CAP", "61", "66", None, None),
        ("cumul 2022-2024", "0750002A", "IDF", "32031234567", "BTS X", "BTS", "61", "66", None, None)])
    con.close()


@check("VK3 reader: key with the UAI, a duplicated key raises, national rows, thresholds, E1, the employment rate, salaries")
def vk3(c: Ctx):
    import duckdb
    bad = []
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "w.duckdb"
        crafted_db(f)
        con = duckdb.connect(str(f), read_only=True)
        r = c.V.rows(con)
        con.close()
        units = sorted({x["unite"] for x in r["insersup"] if x["pid"] == "P1"})
        if units != ["S|P1|Master LMD|d1|Lib d1|s|R1|U1", "S|P1|Master LMD|d1|Lib d1|s|R1|U2"]:
            bad.append(f"the two sites are not two units: {units}")
        if any(x["pid"] == "all" and x["diplome"] != "all" for x in r["insersup"]):
            bad.append("a national row of a single diploma is kept")
        if any(x["t"] != 2022 and x["pid"] == "P2" for x in r["insersup"]):
            bad.append("a pooled promotion is read")
        e1 = {(x["unite"], x["t"], x["h"]): x["p"] for x in c.V.cells(r, "e1")}
        em = {(x["unite"], x["t"], x["h"]): x["p"] for x in c.V.cells(r, "emploi")}
        sa = [x for x in c.V.cells(r, "salaire") if x["unite"].endswith("U1") and x["h"] == 30]
        k1 = ("S|P1|Master LMD|d1|Lib d1|s|R1|U2", 2022, 30)
        if abs(e1.get(k1, -1) - (70 * 60 / 100 + 4.5)) > 1e-9 or abs(em.get(k1, -1) - 74.5) > 1e-9:
            bad.append(f"E1 or the employment rate wrong: {e1.get(k1)}, {em.get(k1)}")
        if any(k[1] == 2023 for k in e1 if k[0].startswith("S|")) or any(k[0].startswith("S|all") for k in e1):
            bad.append("a cell under 20 leavers or a national row reaches the model")
        own_s2 = (math.pi / 2) * ((1900 - 1500) / 1.349) ** 2 / (15 * 1700 ** 2)
        if not sa or abs(sa[0]["y"] - math.log(1700)) > 1e-12 or abs(sa[0]["s2"] - own_s2) > 1e-12:
            bad.append("the salary cell or its noise is wrong")
        ij = [x for x in c.V.cells(r, "e1") if x["source"] == "inserjeunes"]
        if sorted((x["t"], x["h"], x["p"]) for x in ij) != [(2023, 6, 61.0), (2023, 12, 66.0), (2023, 18, 70.0), (2023, 24, 72.5)]:
            bad.append(f"InserJeunes cells wrong: {sorted((x['t'], x['h'], x['p']) for x in ij)}")
        f2 = Path(d) / "w2.duckdb"
        crafted_db(f2, dup=True)
        con = duckdb.connect(str(f2), read_only=True)
        try:
            c.V.rows(con)
            bad.append("a key carried twice did not stop the calculation")
        except ValueError:
            pass
        con.close()
    return not bad, "; ".join(bad) or "UAI in the key, duplicate stops, every rule of v16 2 / 4"


# ------------------------------------------------------------------------------------------------------------------ VK4
def crafted_ipc(d: Path, *, drop: str | None = None, label: str | None = None, shift: float = 0.0):
    ep = d / "epoque"
    ep.mkdir(parents=True, exist_ok=True)
    months = [f"{y}-{m:02d}" for y in (2019, 2020, 2021, 2022, 2023) for m in range(1, 13)] + ["2024-01", "2024-02"]
    idx = {k: 80 + 0.25 * i + (0.3 if k.endswith("-07") else 0.0) for i, k in enumerate(months)}
    if drop:
        idx.pop(drop)

    def series(code, lab, vals):
        lines = [f'"Libellé";"{lab}";"Codes"', f'"idBank";"{code}";""', '"Mises à jour";"11/12/2026";""', '"Période";"";""']
        lines += [f'"{k}";"{v}";"A"' for k, v in sorted(vals.items(), reverse=True)]
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("valeurs_mensuelles.csv", "\n".join(lines))
        return b.getvalue()
    var, gl = {}, {}
    ks = sorted(idx)
    for i, k in enumerate(ks):
        if i and ks[i - 1] in idx:
            var[k] = round(100 * (idx[k] / idx[ks[i - 1]] - 1), 1) + shift
        p = f"{int(k[:4]) - 1}-{k[5:]}"
        if p in idx:
            gl[k] = round(100 * (idx[k] / idx[p] - 1), 1)
    V = RT12.load(SRC["v"], "suptracker.robustesse_v16_ipc", SRC["v"].read_text())
    for key, vals in (("indice", idx), ("variation", var), ("glissement", gl)):
        name, code, lab = V.IPC[key]
        (ep / name).write_bytes(series(code, label if (label and key == "indice") else lab, vals))
    return idx


@check("VK4 prices: annual means of twelve months, incomplete year out, exact labels, controls, 2021 euros")
def vk4(c: Ctx):
    bad = []
    with tempfile.TemporaryDirectory() as d:
        idx = crafted_ipc(Path(d))
        a = c.V.ipc(Path(d))
        for y in (2019, 2020, 2021, 2022, 2023):
            own = sum(v for k, v in idx.items() if k.startswith(str(y))) / 12
            if abs(a["annuel"].get(y, -1) - own) > 1e-9:
                bad.append(f"annual mean {y}: {a['annuel'].get(y)} vs {own}")
        if 2024 in a["annuel"]:
            bad.append("an incomplete year is read")
        if not a["controle"]["ok"]:
            bad.append(f"the controls fail on consistent series: {a['controle']}")
        own2021 = 1000 * a["annuel"][2021] / a["annuel"][2021]
        if abs(c.V.en_2021(1000, 2019, a["annuel"]) - own2021) > 1e-9 or c.V.en_2021(1000, 2022, a["annuel"]) is not None:
            bad.append("2021 euros of promotion + 2 wrong (or an incomplete measure year converted)")
    with tempfile.TemporaryDirectory() as d:
        crafted_ipc(Path(d), drop="2021-05")
        if 2021 in c.V.ipc(Path(d))["annuel"]:
            bad.append("a year with eleven months is read")
    with tempfile.TemporaryDirectory() as d:
        crafted_ipc(Path(d), label="Indice des prix - Base 2015 - Ensemble")
        try:
            c.V.ipc(Path(d))
            bad.append("a changed label was accepted")
        except ValueError:
            pass
    with tempfile.TemporaryDirectory() as d:
        crafted_ipc(Path(d), shift=0.3)
        if c.V.ipc(Path(d))["controle"]["ok"]:
            bad.append("a control series that does not follow passed")
    return not bad, "; ".join(bad) or "means, incomplete year, labels, controls, 2021 euros"


# ------------------------------------------------------------------------------------------------------------------ VK5
def own_cov(cells, sk, sa, ry, rm, om=0.0, s2=None):
    """The process covariance built from the AR(1) recursion itself (v16 4): within a promotion step by step from 6 months; across
    promotions through the 6-month values. Var(alpha(k)) + Var(process) + noise."""
    n = len(cells)
    K = np.zeros((n, n))
    for i, (t1, h1) in enumerate(cells):
        for j, (t2, h2) in enumerate(cells):
            # Cov(a(t1,6), a(t2,6)) = sa^2 ry^|t1-t2|; a(t,h) = rm^((h-6)/6) a(t,6) + innovations of promotion t
            if t1 == t2:
                lo, hi = min(h1, h2), max(h1, h2)
                cv = sa * sa * rm ** ((hi - lo) / 6)
            else:
                cv = sa * sa * ry ** abs(t1 - t2) * rm ** ((h1 - 6) / 6) * rm ** ((h2 - 6) / 6)
            K[i, j] = sk * sk + cv
    K += np.diag((np.array(s2) if s2 is not None else np.zeros(n)) + om * om)
    return K


def sim_world(seed=11, units=150, hyper=(0.4, 0.3, 0.7, 0.85, 0.1)):
    sk, sa, ry, rm, om = hyper
    rng = np.random.default_rng(seed)
    out = []
    pts = [(t, h) for t in range(2019, 2024) for h in (6, 12, 18, 24, 30)]
    K = own_cov(pts, sk, sa, ry, rm, om)
    L = np.linalg.cholesky(K)
    for u in range(units):
        z = L @ rng.normal(size=len(pts))
        for (t, h), v in zip(pts, z):
            out.append({"source": "insersup", "unite": f"S|u{u}", "etab": f"P:e{u % 30}", "type": "Master LMD", "disc": "S:x",
                        "region": "R", "t": t, "h": h, "p": 50.0, "y": 0.3 + 0.02 * h + v, "s2": 0.0, "n": None, "x": None})
    return out


@check("VK5 the model by own oracles: correlation, log posterior, laws, hyperparameters recovered")
def vk5(c: Ctx):
    V, bad = c.V, []
    pts = ((2020, 6), (2020, 18), (2022, 12), (2022, 30))
    K = own_cov(pts, 0.0, 1.0, 0.6, 0.8)
    for i, a in enumerate(pts):
        for j, b in enumerate(pts):
            if abs(V._corr(a, b, 0.6, 0.8) - K[i, j]) > 1e-12:
                bad.append(f"correlation {a} {b}: {V._corr(a, b, 0.6, 0.8)} vs {K[i, j]}")
    rng = np.random.default_rng(3)
    units = {f"u{i}": [((2020, 6), rng.normal(), 0.01), ((2020, 12), rng.normal(), 0.02), ((2021, 6), rng.normal(), 0.0)]
             for i in range(6)}
    units["v"] = [((2019, 30), 0.4, 0.05)]
    th = [math.log(0.4), math.log(0.3), math.log(0.7 / 0.3), math.log(0.85 / 0.15), math.log(0.1)]
    got = V.neg_log_post(th, V._groups(units))
    own = 0.0
    for cs in units.values():
        cs = sorted(cs)
        Kc = own_cov([x[0] for x in cs], 0.4, 0.3, 0.7, 0.85, 0.1, [x[2] for x in cs])
        r = np.array([x[1] for x in cs])
        own += 0.5 * np.linalg.slogdet(Kc)[1] + 0.5 * r @ np.linalg.solve(Kc, r)
    own += 0.5 * (0.4 ** 2 + 0.3 ** 2 + 0.1 ** 2) - (7 * math.log(0.7) + math.log(0.3)) - (7 * math.log(0.85) + math.log(0.15))
    if abs(got - own) > 1e-8:
        bad.append(f"log posterior {got} vs own {own}")
    model = {"hyper": {"sk": 0.4, "sa": 0.3, "ry": 0.7, "rm": 0.85, "om": 0.1}, "units": units}
    cs = sorted(units["u0"])
    Kc = own_cov([x[0] for x in cs], 0.4, 0.3, 0.7, 0.85, 0.1, [x[2] for x in cs])
    tgt = (2022, 18)
    full = own_cov([x[0] for x in cs] + [tgt], 0.4, 0.3, 0.7, 0.85, 0.0)
    kv = full[-1, :-1]
    r = np.array([x[1] for x in cs])
    m_own, v_own = kv @ np.linalg.solve(Kc, r), full[-1, -1] - kv @ np.linalg.solve(Kc, kv)
    m, v = V.effect_law(model, "u0", tgt)
    if abs(m - m_own) > 1e-10 or abs(v - v_own) > 1e-10:
        bad.append(f"formation law ({m}, {v}) vs dense conditional ({m_own}, {v_own})")
    if abs(V.effect_law(model, None, tgt)[1] - (0.4 ** 2 + 0.3 ** 2)) > 1e-12:
        bad.append("a unit without cells is not given the prior variance")
    fit = V.fit(sim_world())
    h = fit["hyper"]
    if not (0.25 < h["sk"] < 0.55 and 0.18 < h["sa"] < 0.42 and 0.45 < h["ry"] < 0.9 and 0.7 < h["rm"] < 0.95):
        bad.append(f"hyperparameters not recovered on a simulated world: {({k: round(x, 3) for k, x in h.items()})}")
    return not bad, "; ".join(bad) or f"oracles agree; recovered {({k: round(x, 2) for k, x in h.items()})}"


# ------------------------------------------------------------------------------------------------------------------ VK6
def own_class(g, profs, q0s, w, lam, veto_on=None):
    """v16 6 by hand: one draw, scalar loops; veto_on (v61 2.3) = whether each criterion's veto applies."""
    def thr(b, q0, i):
        v = b[i] - b[i - 1] if i else b[1] - b[0]
        p = min(2 * q0, v / 2)
        q = p / 2 if p == v / 2 else q0
        return q, p, v
    for hgt in (3, 2, 1, 0):
        C, veto = 0.0, False
        for j, x in enumerate(g):
            b = profs[j][hgt]
            q, p, v = thr(profs[j], q0s[j], hgt)
            if x >= b - q:
                cj = 1.0
            elif x <= b - p:
                cj = 0.0
            else:
                cj = (x - (b - p)) / (p - q)
            C += w[j] * cj
            if x < b - v and (veto_on is None or veto_on[j]):
                veto = True
        if C >= lam - 1e-12 and not veto:
            return hgt + 2
    return 1


@check("VK6 ELECTRE Tri-B by an own scalar implementation (concordance, veto, q / p / v, pessimistic, lambda)")
def vk6(c: Ctx):
    V, bad = c.V, []
    rng = np.random.default_rng(5)
    pe, ps = [40.0, 52.0, 66.0, 74.0], [0.85, 0.95, 1.05, 1.18]
    g = np.vstack([rng.uniform(30, 85, 4000), rng.uniform(0.7, 1.3, 4000)])
    thr = [V.seuils_electre(pe, 2.0), V.seuils_electre(ps, 0.02)]
    got = V.classe_draws(g, [pe, ps], thr, (0.6, 0.4), 0.67)
    n = 0
    for i in range(g.shape[1]):
        own = own_class(g[:, i], [pe, ps], [2.0, 0.02], (0.6, 0.4), 0.67)
        if own != got[i]:
            n += 1
            if n <= 3:
                bad.append(f"draw {g[:, i].round(3)}: {got[i]} vs {own}")
    tight = [50.0, 51.0, 70.0, 71.0]
    t = V.seuils_electre(tight, 2.0)
    if t[1] != (0.25, 0.5, 1.0) or t[0] != (0.25, 0.5, 1.0) or t[2] != (2.0, 4.0, 19.0):
        bad.append(f"q / p / v rule wrong: {t}")
    # T3 draws weights: with one weight above lambda the veto is what keeps a very low salary out of the class above
    for w2 in ((0.8, 0.2), (0.25, 0.75)):
        got2 = V.classe_draws(g, [pe, ps], thr, w2, 0.67)
        if any(own_class(g[:, i], [pe, ps], [2.0, 0.02], w2, 0.67) != got2[i] for i in range(0, g.shape[1], 7)):
            bad.append(f"weights {w2}: differs from the oracle (veto)")
    one = V.classe_draws(np.array([[73.0, 50.0]]), [pe], [V.seuils_electre(pe, 2.0)], (1.0,), 0.67)
    if list(one) != [own_class([73.0], [pe], [2.0], (1.0,), 0.67), own_class([50.0], [pe], [2.0], (1.0,), 0.67)]:
        bad.append("the one-criterion BTS scale differs from the oracle")
    return not bad, "; ".join(bad) or f"{g.shape[1]} draws equal to the own implementation"


# ------------------------------------------------------------------------------------------------------------------ VK7
@check("VK7 small rules: centile, class shown, most probable, thresholds, licence mixture, Dirichlet, reference")
def vk7(c: Ctx):
    V, bad = c.V, []
    vals, w = [5, 1, 3, 2, 4], [1, 1, 1, 1, 6]
    if [V.weighted_centile(vals, w, s) for s in (0.1, 0.3, 0.7, 0.9)] != [1, 3, 4, 4]:
        bad.append(f"weighted centile wrong: {[V.weighted_centile(vals, w, s) for s in (0.1, 0.3, 0.7, 0.9)]}")
    if V.affichee([0, 0, 0.7, 0.3, 0]) != [3] or V.affichee([0, 0.3, 0.69, 0.01, 0]) != [2, 3] \
            or V.affichee([0.4, 0, 0, 0, 0.4]) != [1, 5]:
        bad.append("class shown wrong (70 % alone, else the two most probable)")
    if V.probable(np.array([2, 2, 4, 4])) != 4 or V.probable(np.array([1, 1, 1, 5])) != 1:
        bad.append("most probable class wrong (a tie goes to the higher)")
    ann = {2021: 100.0, 2022: 104.0, 2023: 108.0}
    r = {"insersup": [{"pid": "all", "diplome": "all", "sect": "all", "type": "Licence professionnelle", "t": t,
                       "salaire_q2_30": q} for t, q in ((2019, 1600.0), (2020, 1700.0), (2021, 1650.0))]}
    th = V.thresholds(r, {**ann, 2023: 108.0, 2021: 100.0, 2022: 104.0})
    own = sorted([1600.0 * 100 / 100, 1700.0 * 100 / 104, 1650.0 * 100 / 108])[1]
    if abs(th.get(("Licence professionnelle", 30), -1) - own) > 1e-9:
        bad.append(f"threshold not the middle of three in 2021 euros: {th.get(('Licence professionnelle', 30))} vs {own}")
    if th.get(("Bachelor universitaire de technologie", 30)) != th.get(("Licence professionnelle", 30)):
        bad.append("the BUT does not take the licence professionnelle's threshold")
    # v18 1: at 12 and 18 months the threshold reads 2020-2022 (2019 « nd »); at 30 a 2022 row is never read
    ann2 = {2021: 100.0, 2022: 104.0, 2023: 108.0, 2024: 110.0}
    r2 = {"insersup": [{"pid": "all", "diplome": "all", "sect": "all", "type": "Master LMD", "t": t, "salaire_q2_18": q,
                        "salaire_q2_30": q} for t, q in ((2019, None), (2020, 2000.0), (2021, 2100.0), (2022, 2300.0))]}
    th2 = V.thresholds(r2, ann2)
    own18 = sorted([2000.0 * 100 / 104, 2100.0 * 100 / 108, 2300.0 * 100 / 110])[1]
    if abs(th2.get(("Master LMD", 18), -1) - own18) > 1e-9 or ("Master LMD", 30) in th2:
        bad.append(f"v18 thresholds wrong: 18 months {th2.get(('Master LMD', 18))} vs {own18}; 30 months {th2.get(('Master LMD', 30))}")
    m_, s_ = V.echelle_loi({"bas": 20.0, "haut": 60.0, "e1": None})
    if abs(m_ - 40.0) > 1e-12 or abs(s_ - 20.0 / 1.645) > 1e-12:
        bad.append(f"ladder law wrong: ({m_}, {s_})")
    if abs(V._mix(60.0, 80.0, 30, 10) - 65.0) > 1e-12 or V._mix(60.0, None, 30, 10) != 60.0 or V._mix(60.0, 80.0, 30, None) != 60.0:
        bad.append("licence mixture wrong")
    seen = []
    orig = V.classify
    try:
        def spy(rec, prof, sd, rng, k=None, w=None, **kw):
            seen.append(w[0])
            raise StopIteration
        V.classify = spy
        V._G.update(laws={"x": {"src": 2}}, prof={}, ref={"x": 3}, ref_b={"x": 3}, ref_l={"x": [3]}, ref_lb={"x": [3]}, codes=["x"],
                   sd_sal=0.1)
        for i in range(4000):
            try:
                V._t3_one(i)
            except StopIteration:
                pass
    finally:
        V.classify = orig
        V._G.clear()
    d = np.array(seen)
    if len(d) < 4000 or abs(d.std() / d.mean() - 0.25) > 0.02 or abs(d.mean() - V.POIDS[0]) > 0.01:
        bad.append(f"T3 weights: CV of the largest {d.std() / max(d.mean(), 1e-9):.3f}, mean {d.mean():.3f} (want 25 %, 0.60)")
    # one whole T3 perturbation on every kind of formation (own cell, predictive law, ladder without salary law, BTS), seeded
    rg = np.random.default_rng(4)
    prof = {"profils": {"30": {"e1": [30.0, 42.0, 58.0, 69.0], "salaire": [0.88, 0.95, 1.03, 1.10]}},
            "bts": {"e1": [52.0, 62.0, 76.0, 85.0]}}
    def law(**k):
        base = {"echelle": "30", "e1": rg.normal(55, 3, 600), "e1_pub": True, "sal": rg.normal(1.0, 0.05, 600), "sal_pub": True}
        base.update(k)
        return base
    laws = {"own": law(src=1, pred_e1=rg.normal(50, 5, 600), pred_sal=rg.normal(1.0, 0.1, 600)),
            "pred": law(src=2, e1_pub=False, sal_pub=False, pred_e1=None, pred_sal=None),
            "ladder": law(src=3, e1_pub=False, sal_pub=False),
            "bts": {"src": 1, "echelle": "bts", "e1": rg.normal(70, 3, 600), "e1_pub": True, "pred_e1": rg.normal(68, 6, 600)}}
    try:
        V._G.update(laws=laws, prof=prof, ref={k: 3 for k in laws}, ref_b={k: 3 for k in laws}, ref_l={k: [3] for k in laws},
                    ref_lb={k: [3] for k in laws}, codes=sorted(laws), sd_sal=0.08)
        outs = [V._t3_one(i) for i in range(40)]
        if any(o[2] != len(laws) for o in outs):
            bad.append(f"a T3 perturbation dropped formations: {sorted({o[2] for o in outs})}")
        # v46 1.2: a one-class reading equal to the reference class gives v16's measure; a five-class reading is always stable
        if any((o[5], o[6], o[7], o[8]) != (o[0], o[1], o[3], o[4]) for o in outs):
            bad.append("v46 reading measure: a one-class reading does not give v16's measure")
        V._G.update(ref_l={k: [1, 2, 3, 4, 5] for k in laws}, ref_b={k: 2 for k in laws}, ref_lb={k: [2] for k in laws})
        outs = [V._t3_one(i) for i in range(40)]
        if any((o[5], o[6]) != (1.0, 0.0) or (o[7], o[8]) != (o[3], o[4]) for o in outs) or all(o[3] == 1.0 for o in outs):
            bad.append("v46 reading measure: membership, B's own reading or distance to the nearest shown class wrong")
        V._G.update(ref_lb={k: [2, 4] for k in laws})
        if any(V._t3_one(i)[8] != 0.0 for i in range(40)):
            bad.append("v46 reading measure: two classes apart counted from a class that is not the nearest")
    except Exception as e:  # noqa: BLE001
        bad.append(f"a T3 perturbation fails: {type(e).__name__}: {e}")
    finally:
        V._G.clear()
    # v19 1: a profile cell is (unit, promotion); a unit read by two formations still counts once per promotion.
    # The Codex example: one unit with E1 10, 50, 90 over 2019-2021 gives three values and spread boundaries.
    unit = {"kind": "but", "pid": "P9", "type": "Licence professionnelle", "diplome": "d9", "libelle": "L9", "uai": "U9"}
    rows9 = [{"pid": "P9", "type": "Licence professionnelle", "diplome": "d9", "libelle": "L9", "uai": "U9", "t": t,
              "unite": "S|P9|LP|d9|L9|s|R|U9", "discipli_lib": None, "tx_sortants_en_emploi_sal_fr_30": e,
              "tx_sortants_en_emploi_stable_30": 100.0, "tx_sortants_en_emploi_non_sal_30": 0.0, "nb_sortants_30": 30}
             for t, e in ((2019, 10.0), (2020, 50.0), (2021, 90.0))]
    orig_ou = V.observed_units
    try:
        V.observed_units = lambda inp: {"111": unit, "222": dict(unit)}
        pr9 = V.profils({"insersup": rows9, "inserjeunes": [{"t": 2019, "taux_emploi_24": 70.0}]}, {}, {2021: 100.0}, {})
        p30 = (pr9.get("profils") or {}).get("30") or {}
        if p30.get("valeurs") != 3 or p30.get("e1") != [10.0, 10.0, 90.0, 90.0]:
            bad.append(f"profiles do not count every promotion once: {p30.get('valeurs')} values, {p30.get('e1')}")
    except Exception as e:  # noqa: BLE001
        bad.append(f"profiles fail on a crafted unit: {type(e).__name__}: {e}")
    finally:
        V.observed_units = orig_ou
    # v19 2: a BTS's predictive type is its linked cell's own type
    if V.bts_tag({"source": "apprentissage"}) != "cfa" or V.bts_tag({"source": "scolaire"}) != "lycee" or V.bts_tag({}) != "lycee":
        bad.append("a BTS's predictive type is not its linked cell's (apprentissage = cfa, else lycee)")
    # v19 3: the classes' input digest moves with the MonMaster weights and with the admits' composition
    from suptracker import robustesse_echelle14 as E14

    class FakeCon:
        def __init__(self, rows):
            self.rows = rows

        def execute(self, sql, *a):
            rows = self.rows

            class R:
                def fetchall(self):
                    return list(rows)
            return R()
    saved = (V.rows, V.master_weights, E14.detail)
    REGLES0 = V.REGLES_CLASSES
    with tempfile.TemporaryDirectory() as d9:
        crafted_ipc(Path(d9))
        try:
            V.rows = lambda con: {"insersup": [], "inserjeunes": []}
            E14.detail = lambda *a, **k: {}
            mw = {("P1", "eco", "x"): 10.0}
            V.master_weights = lambda con: dict(mw)
            base = V.inputs_digest(FakeCon([("1", 2024, 30, 50, 30, 20, 10, 5, 1, 20)]), Path(d9))
            mw[("P1", "eco", "x")] = 11.0
            if V.inputs_digest(FakeCon([("1", 2024, 30, 50, 30, 20, 10, 5, 1, 20)]), Path(d9)) == base:
                bad.append("the classes' input digest ignores the MonMaster weights")
            mw[("P1", "eco", "x")] = 10.0
            if V.inputs_digest(FakeCon([("1", 2024, 31, 50, 30, 20, 10, 5, 1, 20)]), Path(d9)) == base:
                bad.append("the classes' input digest ignores the admits' composition")
            V.REGLES_CLASSES = "autre"
            if V.inputs_digest(FakeCon([("1", 2024, 30, 50, 30, 20, 10, 5, 1, 20)]), Path(d9)) == base:
                bad.append("the classes' input digest ignores the rules' version")
        except Exception as e:  # noqa: BLE001
            bad.append(f"the input digest fails on crafted inputs: {type(e).__name__}: {e}")
        finally:
            V.rows, V.master_weights, E14.detail = saved
            V.REGLES_CLASSES = REGLES0
    # v21 1-3: composition and salary read at the promotion read
    xm = V.composition_map([{"source": "inserjeunes", "unite": "J|u", "t": 2023, "x": None},
                            {"source": "inserjeunes", "unite": "J|u", "t": 2024, "x": (0.3,) * 5}])
    sp_u = {"type": "BTS lycee", "source": "inserjeunes", "unite": "J|u", "x": (0.3,) * 5}
    sp_t = {"type": "BTS lycee", "unite": None, "x": None}
    if V.spec_at(sp_u, 2023, xm)["x"] is not None or V.spec_at(sp_u, 2024, xm)["x"] != (0.3,) * 5 \
            or V.spec_at(sp_t, 2023, xm) != sp_t or sp_u["x"] != (0.3,) * 5:
        bad.append("spec_at: a unit read at a promotion does not carry that promotion's composition")
    if V.types_salaire([{"type": "BUT", "t": 2024}, {"type": "LP", "t": 2020}, {"type": "M", "t": 2023}], 2023) != {"LP", "M"}:
        bad.append("types_salaire: a type with salary cells only after the last convertible promotion counts")
    hzs = {"u": {24: [2021, 2022]}}
    if not V.sal_publie(hzs, "u", 24, 2022) or V.sal_publie(hzs, "u", 24, 2023) or V.sal_publie(hzs, "u", 30, 2022) \
            or V.sal_publie(hzs, None, 24, 2022):
        bad.append("sal_publie: a salary counted as published at a promotion or horizon that does not publish it")
    # v23 1-2: an extrapolated BTS is not published; the alternative carries its own 24-month replacement laws
    if not V.bts_pub({24: [2023], 18: [2024]}, 2023) or V.bts_pub({24: [2023], 18: [2024]}, 2024) or V.bts_pub({18: [2024]}, 2024):
        bad.append("bts_pub: a BTS counted published at a promotion that does not publish its 24-month rate")
    ae = V.alt_entry("e", "s", {"e1": "pe", "sal": "ps"})
    if ae != {"e1": "e", "sal": "s", "sal_pub": False, "pred_e1": "pe", "pred_sal": "ps"} or V.alt_entry("e", None, None)["pred_e1"] is not None:
        bad.append("alt_entry: the 24-month alternative does not carry its own replacement laws")
    if V.alt_entry("e", "s", None, True)["sal_pub"] is not True or V.alt_entry("e", "s", None)["sal_pub"] is not False \
            or V.alt_entry("e", None, None, True)["sal_pub"] is not False:
        bad.append("alt_entry: the alternative's salary status is not its own (v24 1)")
    lw = {"a": {"src": 1, "echelle": "30", "h": 30, "e1": np.zeros(7), "sal": None,
                "alt24": {"e1": np.zeros(7), "sal": None, "sal_pub": True}},
          "b": {"src": 1, "echelle": "30", "h": 30, "e1": np.zeros(7), "sal": np.ones(7), "sal_pub": True,
                "alt24": {"e1": np.zeros(7), "sal": np.full(7, 2.0), "sal_pub": True}}}
    V.fill_salaries(lw)
    if lw["a"]["alt24"]["sal"] is None or len(lw["a"]["alt24"]["sal"]) != 7 or lw["a"]["alt24"]["sal_pub"] \
            or not np.all(lw["b"]["alt24"]["sal"] == 2.0) or not lw["b"]["alt24"]["sal_pub"]:
        bad.append("fill_salaries: a 24-month alternative without a salary is not drawn from N(1, sd), or a present one is touched")
    # v25: Codex's example, leavers 90/10 in 2023 and 10/90 in 2024: a licence read at 2023 weighs 90 and 10
    rows_m = {2023: {"libelle": "Master A", "nb_sortants_30": 90}, 2024: {"libelle": "Master A", "nb_sortants_30": 10}}
    if V.master_weight({}, "p", "d", rows_m, 2023, 30) != 90 or V.master_weight({}, "p", "d", rows_m, 2024, 30) != 10 \
            or V.master_weight({}, "p", "d", rows_m, 2022, 30) != 1.0 \
            or V.master_weight({("p", "d", __import__("suptracker.licence_master", fromlist=["key"]).key("Master A")): 7},
                               "p", "d", rows_m, 2023, 30) != 7:
        bad.append("master_weight: the fallback is not the leavers of the promotion classified (v25)")
    bad += v26_checks(V)
    # v20 1: a composition is read only where the fitted cells identify it
    rows_x = [{"t": 2024, "x": (0.1,) * 5}, {"t": 2025, "x": (0.2,) * 5}]
    if V.sans_x(rows_x, [{"x": None}, {"x": (0.0,) * 5}]) != rows_x or \
            any(r["x"] is not None for r in V.sans_x(rows_x, [{"x": None}])) or rows_x[0]["x"] is None:
        bad.append("sans_x: a composition read without a fitted one, dropped where identified, or the input changed")
    # v20 3: a future target carries its own entry session's composition (xs), never its last cell's; none when untrained
    seen_x = []
    saved = (V.fit, V.law)
    try:
        V.fit = lambda train: {"dummy": True}
        V.law = lambda model, cell, target, **k: (seen_x.append((cell["unite"], cell.get("x"))) or (0.0, 1.0))
        base_c = {"source": "inserjeunes", "h": 24, "etab": "U:1", "type": "BTS lycee", "disc": None, "region": "R",
                  "s2": 0.0, "n": None, "y": 0.0, "p": 70.0}
        tr = [{**base_c, "unite": "J|u1", "t": 2023, "x": None}, {**base_c, "unite": "J|u1", "t": 2024, "x": (0.5,) * 5}]
        V.predict(tr, {"inserjeunes": 2025}, 1, with_competitors=False, juges={"inserjeunes": (24,)},
                  xs={("inserjeunes", "J|u1", 2025): (0.9,) * 5})
        tr0 = [{**c, "x": None} for c in tr]
        V.predict(tr0, {"inserjeunes": 2025}, 1, with_competitors=False, juges={"inserjeunes": (24,)},
                  xs={("inserjeunes", "J|u1", 2025): (0.9,) * 5})
        if seen_x != [("J|u1", (0.9,) * 5), ("J|u1", None)]:
            bad.append(f"forecast targets' composition wrong (want own session's, none when untrained): {seen_x}")
    except Exception as e:  # noqa: BLE001
        bad.append(f"predict fails on crafted cells: {type(e).__name__}: {e}")
    finally:
        V.fit, V.law = saved
    # v20 3: composition of future targets, centred by the OBSERVED cells' mean; observed values unchanged
    class ComCon:
        def execute(self, sql, *a):
            rows = [(2022,), (2023,)] if "DISTINCT session" in sql else [
                ("c1", 2022, 10, 50, 30, 20, 10, 5, 1, 20), ("c1", 2023, 10, 70, 20, 10, 20, 10, 2, 40)]

            class R:
                def fetchall(self):
                    return list(rows)
            return R()
    saved_ou = V.own_units
    try:
        V.own_units = lambda inp, r: {"J|u1": ["c1"]}
        rr = {"insersup": [], "inserjeunes": [{"unite": "J|u1", "type": "BTS lycee", "t": 2024}]}
        obs, _ = V.composition(ComCon(), rr, {"forms": {"c1": {"titre": "BTS x"}}})
        both, rep_ = V.composition(ComCon(), rr, {"forms": {"c1": {"titre": "BTS x"}}}, cibles={"inserjeunes": 2025})
        k24, k25 = ("inserjeunes", "J|u1", 2024), ("inserjeunes", "J|u1", 2025)
        want25 = tuple(round(a - b, 9) for a, b in zip((0.7, 0.2, 0.1, (20 + 10 + 2) / 100, 0.4), (0.5, 0.3, 0.2, 0.16, 0.2)))
        if obs != {k24: (0.0,) * 5} or both.get(k24) != (0.0,) * 5 or tuple(round(v, 9) for v in both.get(k25, ())) != want25 \
                or rep_["cellules"] != 1:
            bad.append(f"composition of future targets wrong: observed {obs}, with targets {both}, report {rep_}")
    except Exception as e:  # noqa: BLE001
        bad.append(f"composition fails on crafted data: {type(e).__name__}: {e}")
    finally:
        V.own_units = saved_ou
    return not bad, "; ".join(bad) or "centile, display, ties, thresholds, mixture, Dirichlet, every promotion, BTS type, input digest, composition in T4"


# ------------------------------------------------------------------------------------------------------------------ VK8
def _adoption_world(shared: bool, seed: int = 5) -> list[dict]:
    """Salary cells of 60 establishments. shared: 4 disciplines and 3 regions shared across establishments, with strong
    effects (the line's attributes carry signal to a held-out establishment); not shared: every establishment has its own
    discipline and region (nothing transfers to a held-out establishment)."""
    rng = np.random.default_rng(seed)
    disc_eff = {f"S:{k}": e for k, e in enumerate((-0.4, -0.1, 0.15, 0.4))}
    out = []
    for e in range(60):
        for t in (2020, 2021):
            for j in range(3):
                if shared:
                    d, reg = f"S:{rng.integers(4)}", f"R{rng.integers(3)}"
                    y = 7.5 + disc_eff[d] + rng.normal(0, 0.05)
                else:
                    d, reg = f"S:e{e}", f"R{e}"
                    y = 7.5 + rng.normal(0, 0.3) + (0.5 if e % 2 else -0.5)
                out.append({"type": "T", "h": 30, "t": t, "disc": d, "region": reg, "etab": f"P:{e}", "x": None,
                            "unite": f"u{e}-{j}", "y": float(y)})
    return out


def v26_checks(V) -> list[str]:
    """v26 1-3 by own expectations: replacement spec, adoption groups and strictness, classement B, gate, new data, T3 A + B."""
    bad = []
    st = {"type": "L", "disc": None, "etab": None, "region": None, "x": None, "unite": None}
    own = {"type": "L", "disc": "S:1", "etab": "P:9", "region": "R", "x": (1.0,), "unite": "u", "source": "insersup"}
    if V.remplacement_salaire(st, own) != {**st, "disc": "S:1", "region": "R"} or V.remplacement_salaire(st, None) != st:
        bad.append("remplacement_salaire: the replacement law reads more than the line's discipline and region (v26 1)")
    if any(V.groupe_adoption(k) != hashlib.sha256(k.encode()).digest()[0] % 5 for k in ("P:1", "U:0750001A", "P:zz")):
        bad.append("groupe_adoption: the group is not the first byte of the establishment's SHA-256 modulo 5 (v26 1)")
    yes = V.adoption_salaire(_adoption_world(True), 1.0)
    if not yes["adoptee"] or yes["loi"] != "b" or not yes["erreur_discipline_region"] < yes["erreur_type"] \
            or yes["cellules"] != 360:
        bad.append(f"adoption_salaire: shared disciplines with strong effects not adopted {yes} (v26 1)")
    no = V.adoption_salaire(_adoption_world(False), 1.0)
    if no["adoptee"] or no["loi"] != "a" or abs(no["erreur_discipline_region"] - no["erreur_type"]) > 1e-9:
        bad.append(f"adoption_salaire: attributes that cannot transfer to a held-out establishment adopted {no} (v26 1)")
    prof = {"profils": {"30": {"e1": [40.0, 52.5, 66.0, 74.0], "salaire": [0.85, 0.95, 1.05, 1.18]}}}

    def rec(sal: float) -> dict:
        return {"src": 1, "echelle": "30", "h": 30, "e1": np.full(20, 80.0), "sal": np.full(20, sal), "e1_pub": True,
                "sal_pub": True}
    cls = lambda r, **k: int(V.probable(V.classify(r, prof, 0.1, None, **k)[0]))
    if (cls(rec(0.97)), cls(rec(0.97), regle="B"), cls(rec(0.80), regle="B")) != (3, 4, 2) \
            or cls(rec(0.97), regle="B", w=(0.0, 1.0)) != 4 or cls(rec(0.97), w=(1.0, 0.0)) != 4:
        bad.append("classify: classement B is not E1 alone with the salary veto, or it reads the perturbed weights (v26 2)")
    # v46 1.4: the gate reads the reading measure ("lecture"), never v16's measure (set opposite here)
    ex = {"statut": "exploratoire", "reussi": True, "lecture": {"reussi": True}, "B": {"reussi": True, "lecture": {"reussi": True}}}
    cf = lambda a, b: {"statut": "confirmatoire", "reussi": not a, "lecture": {"reussi": a},
                       "B": {"reussi": not b, "lecture": {"reussi": b}}}
    t4 = {"porte_t4": {"reussie": True}}
    got = [(V.porte(0.61, t4, x)["classement"], V.porte(0.61, t4, x)["franchie"])
           for x in (ex, cf(True, True), cf(False, True), cf(True, False), cf(False, False), None)]
    if got != [(None, False), ("A", True), ("B", True), ("A", True), (None, False), (None, False)] \
            or V.porte(0.61, t4, ex)["t3_statut"] != "en attente" or V.porte(0.5, t4, cf(True, True))["franchie"] \
            or V.porte(0.61, t4, {"statut": "confirmatoire", "reussi": True, "B": {"reussi": True}})["franchie"]:
        bad.append(f"porte: the gate does not follow v26 3 / v46 1.4 (confirmatory reading measure only, A then B) {got}")
    # freshness is read on the model cells (Codex, PR #210): a newer national row or a fully masked one is not a cell
    seen = [{"source": "insersup", "t": 2024}, {"source": "inserjeunes", "t": 2023}]
    if V.donnees_nouvelles(seen) or not V.donnees_nouvelles(seen + [{"source": "inserjeunes", "t": 2025}]) \
            or not V.donnees_nouvelles(seen + [{"source": "insersup", "t": 2025}]):
        bad.append("donnees_nouvelles: newer insertion data not recognised (v26 3)")
    base = {"pid": "p1", "unite": "u", "type": "Master", "sect": "s", "region": "r", "t": 2025}
    raw = {"insersup": [{**base, "pid": "all", "nb_sortants_30": 500, "tx_sortants_en_emploi_sal_fr_30": 80.0,
                         "tx_sortants_en_emploi_stable_30": 70.0, "tx_sortants_en_emploi_non_sal_30": 3.0},
                        {**base, "nb_sortants_30": 500}], "inserjeunes": []}
    if V.donnees_nouvelles(V.cells(raw, "e1") + V.cells(raw, "salaire")):
        bad.append("donnees_nouvelles: a 2025 national row or a fully masked row starts the confirmatory T3 (Codex, PR #210)")
    good = {**raw, "insersup": raw["insersup"][:1] + [{**raw["insersup"][0], "pid": "p1"}]}
    if not V.donnees_nouvelles(V.cells(good, "e1") + V.cells(good, "salaire")):
        bad.append("donnees_nouvelles: a usable 2025 InserSup cell does not start the confirmatory T3 (v26 3)")
    # T3 on two crafted formations: B on its salary veto boundary moves with the salary threshold; A and B same perturbations
    laws = {"x": rec(0.85), "y": rec(1.10)}
    t = V.t3(laws, prof, 0.1, 0.5, n=24, procs=1, graine=2028, statut="confirmatoire")
    if t.get("statut") != "confirmatoire" or t.get("graine") != 2028 or "B" not in t or not t["B"]["meme_classe"] < 1.0:
        bad.append(f"t3: classement B is not measured on the perturbations, or the status / seed is not said {t} (v26 3)")
    return bad


def fake_files():
    prof = {"profils": {"30": {"e1": [40.0, 52.5, 66.0, 74.0], "salaire": [0.85, 0.95, 1.05, 1.18], "valeurs": 1200,
                               "valeurs_salaire": 900}, "18": {"e1": [35.0, 45.0, 60.0, 70.0], "salaire": None, "valeurs": 300}},
            "bts": {"e1": [50.0, 60.0, 70.0, 75.0], "valeurs": 4000, "h": 24}}
    edm = {"edm": 0.08, "non_concluant": False}
    res = {"verdict": "raté", "porte_t4": {"promotion": 2023, "gain_C1": 0.02, "p5": 0.004, "reussie": True},
           "annees": [{"visees": {"insersup": 2023}, "C1": {"gain": 0.02, "p5": 0.004}, "C2": {"gain": 0.3, "p5": 0.2}},
                      {"visees": {"insersup": 2024}, "C1": {"gain": -0.01, "p5": -0.03}, "C2": {"gain": 0.25, "p5": 0.2}}],
           "e1_base_30": {"promotion": 2023, "h": 30, "cellules": 1500, "C1": {"gain": 0.05, "p5": 0.01}}}
    cl = {"comptes": {"formations": 100, "classees": 98, "part_admis_classes": 0.99, "seules": 40, "plafonnees": 7,
                      "par_source": {"1": 50, "2": 30, "3E": 8, "3D": 10}, "sans_classe": ["<b>x</b>", "123"]},
          "comptes_B": {"seules": 55},
          "loi_salaire": {"cellules": 19986, "groupes": 5, "erreur_type": 0.1016, "erreur_discipline_region": 0.0833,
                          "adoptee": True, "loi": "b"},
          "t3": {"perturbations": 5000, "graine": 2027, "statut": "exploratoire", "meme_classe": 0.93, "deux_classes": 0.004,
                 "reussi": True, "B": {"meme_classe": 0.88, "deux_classes": 0.02, "reussi": False}},
          "t3_confirmatoire": {"perturbations": 5000, "graine": 2028, "statut": "confirmatoire", "meme_classe": 0.92,
                               "deux_classes": 0.005, "reussi": True, "B": {"meme_classe": 0.95, "deux_classes": 0.001,
                                                                            "reussi": True}},
          "porte": {"couverture": 0.6006, "couverture_ok": True, "t4_ok": True, "t3_ok": True, "t3_statut": "confirmatoire",
                    "classement": "A", "franchie": True}}
    fautif = {"t3": {"meme_classe": 0.8243, "deux_classes": 0.0495}}
    t46 = {"lecture": {"stables": 0.934, "stables_p5": 0.9, "deux_classes": 0.0031, "classe_seule": 0.41, "reussi": True},
           "B": {"lecture": {"stables": 0.877, "stables_p5": 0.85, "deux_classes": 0.012, "classe_seule": 0.5, "reussi": False}}}
    return {"profils": prof, "edm": edm, "resultat": res, "previsions": {"empreinte": "ab" * 32}, "classes": cl, "t3_fautif": fautif,
            "t3_v46": t46}


@check("VK8 method page: sentences follow the files, pending without them, inconsistent verdict raises, escaped, <= 30 words")
def vk8(c: Ctx):
    MR, V, bad = c.MR, c.V, []
    tmp = Path(tempfile.mkdtemp())
    (tmp / V.T3_V46_JSON).parent.mkdir(parents=True)
    (tmp / V.T3_V46_JSON).write_text('{"lecture": {}}')
    keep_dg = V.EMPREINTE_T3_V46
    try:
        V.EMPREINTE_T3_V46 = "00" * 32
        if V.stored(tmp)["t3_v46"] is not None:
            bad.append("a v46 reading whose digest is not the frozen one is read")
        V.EMPREINTE_T3_V46 = hashlib.sha256((tmp / V.T3_V46_JSON).read_bytes()).hexdigest()
        if V.stored(tmp)["t3_v46"] != {"lecture": {}}:
            bad.append("the v46 reading with the frozen digest is not read")
    finally:
        V.EMPREINTE_T3_V46 = keep_dg
    full = fake_files()
    orig = V.stored
    try:
        V.stored = lambda root=None: full
        h = MR.v16_html()
        t = text(h)
        for s in ("40,0 ; 52,5 ; 66,0 ; 74,0", "0,85 ; 0,95 ; 1,05 ; 1,18", "8,0 %", "Le test peut trancher", "raté",
                  "93 %", "0,4 %", "réussi", "franchie", "98 formations sur 100", "99 %", "plafonnées à « Dans la moyenne »",
                  "Les 2 formations sans classe", "mesuré avec le code fautif, donnait 82 %", "4,95 % à deux classes",
                  "Il est remplacé par la mesure ci-dessous", "Le pré-enregistrement 19 corrige trois erreurs du code",
                  "Le pré-enregistrement 20 ajoute la composition des admis", "ne seront pas jugées",
                  "Le pré-enregistrement 21 corrige la lecture des classes",
                  "Le pré-enregistrement 22 complète la règle « toutes les formations classées »",
                  "Le pré-enregistrement 23 corrige deux points trouvés en relecture",
                  "Le pré-enregistrement 24 corrige le salaire lu à 24 mois",
                  "Le pré-enregistrement 25 corrige le poids d'un master",
                  "Le pré-enregistrement 26 répond à l'échec du test T3", "un second classement, B",
                  "19 986 cellules, laissées de côté par établissement", "erreur moyenne est de 0,102", "de 0,083 avec la discipline",
                  "La loi avec la discipline et la région est donc adoptée", "Classement B : 55 formations ont une classe seule",
                  "contre 40 dans le classement A", "Test de stabilité T3 exploratoire, sur 5 000 perturbations (graine 2027)",
                  "Test de stabilité T3 confirmatoire, sur 5 000 perturbations (graine 2028)", "Classement B : 88 %",
                  "Ce test est exploratoire : il ne peut pas ouvrir la porte", "qui n'a pas de poids",
                  "T3 confirmatoire réussi par le classement A",
                  "Le même test jugé sur ce que lit l'élève (pré-enregistrement 46), exploratoire",
                  "Classe seule affichée pour 41 % des formations", "pour 93 % des formations, la classe la plus probable",
                  "Pour 0,3 %, elle s'en éloigne", "Classement B : pour 88 % des formations", "Pour 1,2 %, elle s'en éloigne",
                  "il ne peut pas ouvrir la porte", "2,0 % changent de deux classes ou plus (1 % au plus). Le test est raté",
                  "&lt;b&gt;x&lt;/b&gt;", "60 %"):
            if s not in (h if s.startswith("&") else t):
                bad.append(f"the page does not say {s!r}")
        if "<b>x</b>" in h:
            bad.append("a stored string is not escaped")
        blocks = text(re.sub(r"</(h\d|p|li|summary|td|th|caption)>", ". ", h))
        long_ = [s for s in re.split(r"(?<=[.!?])\s+", blocks) if len(s.split()) > 30]
        if long_:
            bad.append(f"sentences over 30 words: {long_[:1]}")
        bad_v = json.loads(json.dumps(full))
        bad_v["edm"]["non_concluant"] = True
        V.stored = lambda root=None: bad_v
        try:
            MR.v16_html()
            bad.append("a verdict that disagrees with the MDE did not raise")
        except ValueError:
            pass
        flip = json.loads(json.dumps(full))
        flip["classes"]["t3"].update(reussi=False, meme_classe=0.7)
        flip["classes"]["t3_confirmatoire"] = None
        flip["classes"]["porte"].update(t3_ok=False, franchie=False, classement=None, t3_statut="en attente")
        tf = text((setattr(V, "stored", lambda root=None: flip), MR.v16_html())[1])
        if "fermée" not in tf or "le calcul reste sur ce qui est observé" not in tf or "Le test est raté" not in tf \
                or "le T3 confirmatoire attend de nouvelles données d'insertion" not in tf or "T3 confirmatoire, sur" in tf:
            bad.append("the sentences do not follow a failed T3 and a closed gate")
        onlyb = json.loads(json.dumps(full))
        onlyb["classes"]["t3_confirmatoire"].update(reussi=False)
        onlyb["classes"]["porte"].update(classement="B")
        tb = text((setattr(V, "stored", lambda root=None: onlyb), MR.v16_html())[1])
        if "réussi par le classement B" not in tb or "Le classement B s'écarte du cahier des charges" not in tb:
            bad.append("a gate opened by classement B does not say so with the gap to the cahier des charges (v26 3)")
        ad = json.loads(json.dumps(full))
        ad["classes"]["loi_salaire"].update(adoptee=False, loi="a", erreur_discipline_region=0.11)
        ta = text((setattr(V, "stored", lambda root=None: ad), MR.v16_html())[1])
        if "La loi du type seul est donc gardée" not in ta or "est donc adoptée" in ta:
            bad.append("the adoption sentence does not follow the test (v26 1)")
        V.stored = lambda root=None: {k: None for k in full}
        t0 = text(MR.v16_html())
        if "en cours de calcul" not in t0 or "93 %" in t0:
            bad.append("no pending sentence without files")
    finally:
        V.stored = orig
    return not bad, "; ".join(bad) or "every sentence follows the files"


# ------------------------------------------------------------------------------------------------------------------ VK9
@check("VK9 real data: published profiles reproduced, digests, classes on the current inputs, every formation in them")
def vk9(c: Ctx):
    if not c.real:
        return True, "skipped (run with --real)"
    import duckdb
    from suptracker import config
    V, bad, notes = c.V, [], []
    for rel, dg in ((V.PROFILS_JSON, V.EMPREINTE_PROFILS), (V.EDM_JSON, V.EMPREINTE_EDM), (V.PREVISIONS_JSON, V.EMPREINTE_PREVISIONS)):
        p = ROOT / rel
        if dg is not None and (not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != dg):
            bad.append(f"{rel}: digest differs from the published one")
    # v20 3: the v16 forecasts stay with their digest; InserSup (no composition before 2025) is identical in both files
    p16, p20 = ROOT / V.PREVISIONS_V16_JSON, ROOT / V.PREVISIONS_JSON
    if not p16.exists() or hashlib.sha256(p16.read_bytes()).hexdigest() != V.EMPREINTE_PREVISIONS_V16:
        bad.append("the v16 forecasts file is gone or changed (it is kept, never judged)")
    elif p20.exists():
        a16 = {(x["source"], x["unite"], x["h"]): x["q"] for x in json.loads(p16.read_text())["cellules"]}
        a20 = {(x["source"], x["unite"], x["h"]): x["q"] for x in json.loads(p20.read_text())["cellules"]}
        if set(a16) != set(a20) or any(a16[k] != a20[k] for k in a16 if k[0] == "insersup"):
            bad.append("the v20 forecasts do not keep the v16 cells or change an InserSup law")
    if not config.DB_PATH.exists():
        return not bad, "; ".join(bad) or "no warehouse: digests only"
    con = duckdb.connect(str(config.DB_PATH), read_only=True)
    src = config.DATA_DIR / "sources"
    pp = ROOT / V.PROFILS_JSON
    if pp.exists():
        stored_p = json.loads(pp.read_text())
        ann = V.ipc(src)
        again = V.profils(V.rows(con), V.socle_inputs(con, src), ann["annuel"], V.master_weights(con))
        again["ipc_controle"] = ann["controle"]
        if json.loads(json.dumps(again, sort_keys=True, default=float)) != stored_p:
            notes.append("the published profiles differ from today's data (a revised file: said, the published file stays)")
    cp = ROOT / V.CLASSES_JSON
    if cp.exists():
        cl = json.loads(cp.read_text())
        if cl.get("entrees") != V.inputs_digest(con, src):
            notes.append("the classes were computed on other inputs: to be recomputed (scripts/v16_chaine.py classes)")
        session = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        cods = {str(x) for (x,) in con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = ?",
                                               [session]).fetchall()}
        if cods - set(cl["formations"]):
            notes.append(f"{len(cods - set(cl['formations']))} formations of the latest campaign are not in the classes file")
        k = cl["comptes"]
        if k["classees"] != sum(1 for x in cl["formations"].values() if x.get("classe")):
            bad.append("the counts do not follow the formations")
        for cod, x in cl["formations"].items():
            if x.get("classe") and (abs(sum(x["p"]) - 1) > 1e-3 or x["classe"] != V.affichee(x["p"])):
                bad.append(f"{cod}: probabilities or class shown inconsistent")
                break
        t46p = ROOT / V.T3_V46_JSON
        if t46p.exists():
            t46 = V.stored().get("t3_v46")
            if t46 is None:
                bad.append("the v46 T3 reading is published without its frozen digest")
            else:
                keys = ("meme_classe", "meme_classe_p5", "deux_classes", "reussi")
                if any(t46[k] != cl["t3"][k] for k in keys) or any(t46["B"][k] != cl["t3"]["B"][k] for k in keys) \
                        or t46["formations"] != cl["t3"]["formations"]:
                    bad.append("the v46 reading does not carry v26's published T3 (v46 1.5)")
                for x in (t46["lecture"], t46["B"]["lecture"]):
                    if x["reussi"] != (x["stables"] >= V.T3_MEME and x["deux_classes"] <= V.T3_DEUX
                                       and 1 - x["stables"] <= t46["reference_changements"] / 2):
                        bad.append("a v46 reading verdict disagrees with its own figures")
                if t46.get("statut") != "exploratoire" or t46.get("graine") != 2027:
                    bad.append("the v46 reading is not the exploratory one (seed 2027)")
    con.close()
    return not bad, "; ".join(bad + notes) or "profiles reproduced, digests, classes current"


# ------------------------------------------------------------------------------------------------------------------ VK10
@check("VK11 v61: veto only on a published salary, no drawn salary, E1 alone without one, commerce bachelors, constants")
def vk11(c: Ctx):
    V, bad = c.V, []
    rng = np.random.default_rng(61)
    pe, ps = [40.0, 52.0, 66.0, 74.0], [0.85, 0.95, 1.05, 1.18]
    thr = [V.seuils_electre(pe, 2.0), V.seuils_electre(ps, 0.02)]
    g = np.vstack([rng.uniform(30, 85, 3000), rng.uniform(0.5, 1.3, 3000)])
    got = V.classe_draws(g, [pe, ps], thr, (0.6, 0.4), 0.67, veto=(True, False))
    if any(own_class(g[:, i], [pe, ps], [2.0, 0.02], (0.6, 0.4), 0.67, veto_on=(True, False)) != got[i]
           for i in range(g.shape[1])):
        bad.append("the veto mask differs from the oracle")
    # a high E1 with a very low salary: vetoed when published, not when unpublished (v61 2.3)
    e1 = np.full(400, 73.0)
    low = np.full(400, 0.5)
    prof = {"profils": {"30": {"e1": pe, "salaire": ps}}}
    base = {"src": 1, "echelle": "30", "h": 30, "e1": e1, "e1_pub": True, "sal": low, "v61": True}
    pub_b = V.probable(V.classify({**base, "sal_pub": True}, prof, 0.25, None, regle="B")[0])
    unp_b = V.probable(V.classify({**base, "sal_pub": False}, prof, 0.25, None, regle="B")[0])
    only = V.probable(V.classe_draws(np.array([e1]), [pe], [V.seuils_electre(pe, V.Q_E1)], (1.0,)))
    if not pub_b < unp_b:
        bad.append(f"a published low salary does not veto ({pub_b} vs {unp_b})")
    if unp_b != only:
        bad.append(f"classement B reads an unpublished salary ({unp_b}, E1 alone {only})")
    # an unpublished salary with wide draws (Codex, PR #251): classement B still reads E1 alone, its uncertainty caps nothing
    wide = np.random.default_rng(7).normal(1.0, 0.5, 400)
    high = np.full(400, 80.0)
    top = V.probable(V.classe_draws(np.array([high]), [pe], [V.seuils_electre(pe, V.Q_E1)], (1.0,)))
    wb = V.probable(V.classify({**base, "e1": high, "sal": wide, "sal_pub": False}, prof, 0.25, None, regle="B")[0])
    if wb != top:
        bad.append(f"an unpublished salary's uncertainty caps classement B ({wb}, E1 alone {top})")
    # a published low salary withdrawn by T3 without a replacement law (Codex, PR #251): no salary is left, E1 alone, no veto
    for kw in ({"e1_pred": True}, {"sans_sal": True}):
        for rg in ("A", "B"):
            wd = V.probable(V.classify({**base, "sal_pub": True, "pred_e1": e1, "pred_sal": None}, prof, 0.25, None,
                                       regle=rg, **kw)[0])
            if wd != only:
                bad.append(f"the withdrawn salary still counts without a replacement ({kw}, {rg}: {wd}, E1 alone {only})")
    # v61 3.2 (Codex, PR #251): a school with both bac + 5 cells is read on its grade master one, never on the plain one, and a
    # school with only the plain one is read nationally
    gm, plain = "Diplôme visé niveau bac + 5 grade master", "Diplôme visé niveau bac + 5"
    def row(t, v):
        return {"pid": "P", "type": t, "diplome": "all", "libelle": t, "uai": "U", "promo": "2022",
                "tx_sal_30": 100.0, "tx_stable_30": v, "tx_ns_30": 0.0, "nb_sortants_30": 50}
    fake = {"links": {"ecole": {"X": "P", "Y": "Q"}},
            "ins_by": {("P", gm): [row(gm, 80.0)], ("P", plain): [row(plain, 40.0)], ("Q", plain): [row(plain, 40.0)]}}
    cx = V.cellule_bac5_master("X", fake)
    if not cx or (cx.get("ligne") or {}).get("type") != gm:
        bad.append(f"the school's grade master cell is not the one read ({cx})")
    if V.cellule_bac5_master("Y", fake) is not None:
        bad.append("a plain bac + 5 cell is read as the school's grade master one")
    if "c5 = cellule_bac5_master(cod, inp)" not in c.src["v"] or "S.formation_cell(cod, {**f, \"titre\"" in c.src["v"]:
        bad.append("the « suite » reading does not use the grade master cell")
    # no salary at all: E1 alone for A and B, never a draw (rng None must not be touched)
    try:
        nosal = {**base, "sal": None, "sal_pub": False, "src": 3}
        na = V.probable(V.classify(nosal, prof, 0.25, None)[0])
        nb = V.probable(V.classify(nosal, prof, 0.25, None, regle="B")[0])
        if (na, nb) != (only, only):
            bad.append(f"without a salary A / B = {na} / {nb}, E1 alone {only}")
    except Exception as e:  # noqa: BLE001
        bad.append(f"without a salary the classification draws one ({type(e).__name__})")
    laws = {"a": {"src": 3, "echelle": "30", "sal": None, "e1": e1, "v61": True},
            "b": {"src": 3, "echelle": "30", "sal": None, "e1": e1},
            "c": {"src": 1, "echelle": "30", "h": 30, "sal": low, "sal_pub": True, "e1": e1}}
    V.fill_salaries(laws)
    if laws["a"]["sal"] is not None or laws["b"]["sal"] is None:
        bad.append("fill_salaries draws a salary for a v61 record, or not for an older one")
    t3 = "Formation des écoles de commerce et de management Bac + 3"
    t4 = t3.replace("+ 3", "+ 4")
    t5 = t3.replace("+ 3", "+ 5")
    if not (V.est_bachelor_commerce("Ecole de Commerce", t3) and V.est_bachelor_commerce("Ecole de Commerce", t4)):
        bad.append("a bac + 3 / + 4 business school is not a bachelor")
    if V.est_bachelor_commerce("Ecole de Commerce", t5) or V.est_bachelor_commerce("Ecole d'Ingénieur", t3):
        bad.append("a bac + 5 business school or an engineering bachelor read as a commerce bachelor")
    if V.titre_bac5(t3) != t5 or V.titre_bac5(t4) != t5:
        bad.append("the bac + 5 title is not the same title at « Bac + 5 »")
    cs = [{"type": "T", "h": 30, "t": 2020, "unite": u} for u in "abcd"]
    cs += [{"type": "T", "h": 30, "t": 2030, "unite": "e"}, {"type": "T", "h": 30, "t": 2021, "unite": "a"}]
    if V.sal_counts(cs, 2023) != {("T", 30): 4}:
        bad.append(f"sal_counts counts promotions or unconvertible cells: {V.sal_counts(cs, 2023)}")
    doc = (ROOT / "docs" / "robustesse" / "preenregistrement-v61.md").read_text()
    if V.V61_MIN_SALAIRES != 5 or "au moins 5 salaires" not in doc:
        bad.append("the 5 published salaries of v61 2.1")
    if V.GRAINE_V61 != 2030 or "2030 pour le T3 de cette version" not in doc:
        bad.append("the T3 seed 2030 of v61 5.4")
    sc = (ROOT / "scripts" / "porte_v61_calcul.py").read_text()
    for need in ("already published: never recomputed", "inputs_digest(con, SRC) != entrees", "v61=True", "GRAINE_V61"):
        if need not in sc:
            bad.append(f"run script lacks « {need} »")
    return not bad, "; ".join(bad) or "veto mask = oracle on 3,000 draws; no drawn salary; E1 alone; bachelor rule; constants"


MUTANTS = [
    ("v", "v61 veto mask ignored", "            if veto_on is None or veto_on[j]:\n", "            if True:\n", {"VK11"}),
    ("v", "v61 veto on every salary", 'veto=(True, bool(pub_sal)) if rec.get("v61") else None', "veto=None", {"VK11"}),
    ("v", "v61 drawn salary kept", '            if not r.get("v61"):\n                r["sal"]', '            if True:\n                r["sal"]',
     {"VK11"}),
    ("v", "v61 no-salary branch removed", '    if sal is None and v61:', "    if False:", {"VK11"}),
    ("v", "v61 withdrawn salary kept without a replacement", "if pred_sal is not None or v61:", "if pred_sal is not None:",
     {"VK11"}),
    ("v", "v61 salary kept when withdrawn by sans_sal", "(pred_sal if (pred_sal is not None or v61) else sal)",
     "(pred_sal if pred_sal is not None else sal)", {"VK11"}),
    ("v", "v61 bac + 5 schools read as bachelors", "S.bac_n(titre) in (3, 4)", "S.bac_n(titre) in (3, 4, 5)", {"VK11"}),
    ("v", "v61 minimum of salaries moved", "V61_MIN_SALAIRES = 5 ", "V61_MIN_SALAIRES = 2 ", {"VK11"}),
    ("v", "v61 seed moved", "GRAINE_V61 = 2030 ", "GRAINE_V61 = 2029 ", {"VK11"}),
    ("v", "v61 school read on its plain bac + 5 cell", 'ECOLE_TYPES[("commerce", 5)][0], True))',
     'ECOLE_TYPES[("commerce", 5)][1], True))', {"VK11"}),
    ("v", "v61 suite read through formation_cell", "        c5 = cellule_bac5_master(cod, inp)\n",
     '        c5 = S.formation_cell(cod, {**f, "titre": titre_bac5(f.get("titre"))}, inp)\n', {"VK11"}),
    ("v", "v61 B capped by an unpublished salary", ' and not (rec.get("v61") and regle == "B")', "", {"VK11"}),
    ("v", "unit keeps its latest composition", '    return {**sp, "x": xmap.get((sp.get("source"), sp["unite"], t))}', "    return sp",
     {"VK7"}),
    ("v", "salary types ignore the convertible promotions", 'return {c["type"] for c in cells_sal if c["t"] <= conv}',
     'return {c["type"] for c in cells_sal}', {"VK7"}),
    ("v", "salary published at any promotion", 'return t in (hz_sal.get(unite or "", {}).get(h) or [])',
     'return bool(hz_sal.get(unite or "", {}).get(h))', {"VK7"}),
    ("v", "draws without the promotion's composition", "        sp = spec_at(sp, t, xmap)\n", "", {"VK1"}),
    ("v", "extrapolated BTS published", 'return t in (hh.get(24) or [])', 'return True', {"VK7"}),
    ("v", "alternative without its 24-month laws", '"pred_e1": pr["e1"] if pr else None, "pred_sal": pr["sal"] if pr else None}',
     '}', {"VK7"}),
    ("v", "T3 alternative keeps the 30-month replacements",
     '        pred_e1, pred_sal = rec["alt24"].get("pred_e1"), rec["alt24"].get("pred_sal")\n', "", {"VK1"}),
    ("v", "alternative salary always unpublished", '"sal_pub": bool(sal_pub and sal is not None),', '"sal_pub": False,', {"VK7"}),
    ("v", "alternative keeps the 30-month salary",
     'e1, sal, pub_sal = rec["alt24"]["e1"], rec["alt24"]["sal"], rec["alt24"].get("sal_pub", False)',
     'e1, sal = rec["alt24"]["e1"], rec["alt24"]["sal"] if rec["alt24"]["sal"] is not None else sal', {"VK1"}),
    ("v", "alternative salary never drawn", '                a["sal"], a["sal_pub"] = z, False', "                pass", {"VK7"}),
    ("v", "master fallback at the latest promotion", '(mrows.get(t) or {}).get(f"nb_sortants_{h}")',
     'mrows[max(mrows)].get(f"nb_sortants_{h}")', {"VK7"}),
    ("v", "ladder level C never read", 'ECHELLE_LUE = {"E": "réduite", "D": "faible", "C": "réduite"}',
     'ECHELLE_LUE = {"E": "réduite", "D": "faible"}', {"VK1"}),
    ("v", "forecast target keeps its last cell's composition", '"x": (xs or {}).get((source, u, year))}', '}', {"VK7"}),
    ("v", "composition read where untrained", 'tgt = {c["unite"]: c for c in sans_x(list(tgt.values()), train)}', 'pass', {"VK7"}),
    ("v", "future composition not centred", "out[(source, u, t)] = tuple(v[i] - mean[i] for i in range(len(COMPO)))",
     "out[(source, u, t)] = tuple(v)", {"VK7"}),
    ("v", "lambda choice reads an untrained composition", "val = sans_x([train[i] for i in val_i], sub)",
     "val = [train[i] for i in val_i]", {"VK1"}),
    ("v", "profile cell without its promotion", "vals.setdefault(h, {}).setdefault(key + (t,), (e1, w))",
     "vals.setdefault(h, {}).setdefault(key, (e1, w))", {"VK7"}),
    ("v", "CFA BTS reads the lycee type", 'return "cfa" if (ligne or {}).get("source") == "apprentissage" else "lycee"',
     'return "lycee"', {"VK7"}),
    ("v", "BTS predictive law fixed to lycee", 'pr = predictive(f"BTS {tag}", mij, 24)', 'pr = predictive("BTS lycee", mij, 24)',
     {"VK1"}),
    ("v", "digest without MonMaster weights",
     "    h.update(json.dumps(sorted([list(k), v] for k, v in master_weights(con).items()), ensure_ascii=False).encode())\n", "",
     {"VK7"}),
    ("v", "digest without composition", 'for row in con.execute(COMPO_SQL + " ORDER BY 1, 2").fetchall():', "for row in []:",
     {"VK7"}),
    ("v", "UAI out of the key", '"reg_nom",\n               "etablissement")', '"reg_nom")', {"VK3"}),
    ("v", "duplicate silently kept", 'raise ValueError(f"v16 4 / v17 1: two InserSup lines share the key {k}")', "pass", {"VK3"}),
    ("v", "E1 without stability", "return tx_sal * tx_stable / 100.0 + tx_ns", "return tx_sal + tx_ns", {"VK3"}),
    ("v", "threshold 10", "SEUIL_SORTANTS = 20", "SEUIL_SORTANTS = 10", {"VK2", "VK3"}),
    ("v", "eleven months read", "if sorted(v) == list(range(1, 13))", "if len(v) >= 11", {"VK4"}),
    ("v", "measure year = promotion", "y = promo + MESURE_DECALAGE", "y = promo", {"VK4"}),
    ("v", "no AR across horizons", "return rm ** (abs(h1 - h2) / 6.0)", "return 1.0", {"VK5"}),
    ("v", "prior dropped", "    return tot + prior", "    return tot", {"VK5"}),
    ("v", "law without the formation effect", "    c = np.array([h[\"sk\"] ** 2 + h[\"sa\"] ** 2 * _corr(target, p, h[\"ry\"], h[\"rm\"]) for p in pat])",
     "    c = np.array([h[\"sa\"] ** 2 * _corr(target, p, h[\"ry\"], h[\"rm\"]) for p in pat])", {"VK5"}),
    ("v", "veto off", "            veto |= x < b - v", "            pass", {"VK6"}),
    ("v", "optimistic assignment", "    for hgt in range(3, -1, -1):", "    for hgt in range(0, 4):", {"VK6"}),
    ("v", "p not halved", "        p = min(2 * q0, v / 2)", "        p = 2 * q0", {"VK6"}),
    ("v", "short-horizon salary on 2019-2021", "    return PROMOS_SALAIRE_COURT if h in H_SALAIRE_COURT else PROMOS_PROFILS",
     "    return PROMOS_PROFILS", {"VK7"}),
    ("v", "ladder centre = low bound", '    return (e["haut"] + e["bas"]) / 2.0, ((e["haut"] - e["bas"]) / 2.0) / DEMI_LARGEUR_Z',
     '    return e["bas"], ((e["haut"] - e["bas"]) / 2.0) / DEMI_LARGEUR_Z', {"VK7"}),
    ("v", "salary removal reads a missing law", '        sal, pub_sal = (pred_sal if (pred_sal is not None or v61) else sal), False',
     '        sal, pub_sal = pred_sal, False', {"VK7"}),
    ("v", "70 % -> 60 %", "SEUIL_SEUL = 0.70", "SEUIL_SEUL = 0.60", {"VK2", "VK7"}),
    ("v", "tie to the lower", "    return int(len(cnt) - np.argmax(cnt[::-1]))", "    return int(np.argmax(cnt) + 1)", {"VK7"}),
    ("v", "threshold = mean of three", "            out[k] = sorted(v)[1]", "            out[k] = sum(v) / 3", {"VK7"}),
    ("v", "Dirichlet too wide", "a = (1 - POIDS[0]) / (POIDS[0] * T3_CV ** 2) - 1", "a = 2.0", {"VK7"}),
    ("mr", "T3 verdict hardcoded", "Le test est <strong>{'réussi' if x['reussi'] else 'raté'}</strong>",
     "Le test est <strong>réussi</strong>", {"VK8"}),
    ("mr", "exploratory status hidden", '        out += "<p>Ce test est exploratoire : il ne peut pas ouvrir la porte.</p>"',
     "        pass", {"VK8"}),
    ("v", "salary replacement always type-only", 'sp_s = remplacement_salaire(sp, sp_own) if loi_salaire == "b" else sp',
     "sp_s = sp", {"VK1"}),
    ("v", "replacement reads the establishment",
     '"region": sp_own.get("region"), "etab": None, "x": None, "unite": None}',
     '"region": sp_own.get("region"), "etab": sp_own.get("etab"), "x": None, "unite": None}', {"VK7"}),
    ("v", "adoption on a tie", "ok = bool(ea is not None and eb is not None and eb < ea)",
     "ok = bool(ea is not None and eb is not None and eb <= ea)", {"VK7"}),
    ("v", "adoption groups by cell", 'grp = [groupe_adoption(c["etab"]) for c in cells_sal]',
     "grp = [i % ADOPTION_GROUPES for i, c in enumerate(cells_sal)]", {"VK7"}),
    ("v", "classement B keeps the weights", 'POIDS_B if regle == "B" else (w or POIDS)', "(w or POIDS)", {"VK7"}),
    ("v", "exploratory T3 opens the gate",
     'conf = t3_conf if (t3_conf and t3_conf.get("statut") == "confirmatoire") else None', "conf = t3_conf", {"VK7"}),
    ("v", "B before A at the gate", 'classement = "A" if a_ok else "B" if b_ok else None',
     'classement = "B" if b_ok else "A" if a_ok else None', {"VK7"}),
    ("v", "B measured on another perturbation", "cb = probable(classify(rec, prof, _G[\"sd_sal\"], None, regle=\"B\", **kw)[0])",
     "cb = probable(classify(rec, prof, _G[\"sd_sal\"], None, regle=\"B\", k=N_T3_TIRAGES)[0])", {"VK7"}),
    ("sc", "confirmatory T3 redone", 't3_conf = previous.get("t3_confirmatoire")', "t3_conf = None", {"VK1"}),
    ("v", "freshness counts the data already seen", 'return any(c["t"] > DONNEES_VUES[c["source"]]',
     'return any(c["t"] >= DONNEES_VUES[c["source"]]', {"VK7"}),
    ("sc", "freshness read on the rows", 'V.donnees_nouvelles(M["cells_e1"] + M["cells_sal"])', 'V.donnees_nouvelles(r)', {"VK1"}),
    ("mr", "unescaped list", "        items = [esc(x) + (", "        items = [x + (", {"VK8"}),
    ("mr", "page not printed", "{t4_html()}\n{v16_html()}", "{t4_html()}", {"VK1"}),
    ("v", "NumPy at import", "np = _NumpyOnFirstUse()", "import numpy as np", {"VK1"}),
    ("v", "v46 gate reads v16's measure", '    a_ok = bool(conf and (conf.get("lecture") or {}).get("reussi"))',
     '    a_ok = bool(conf and conf.get("reussi"))', {"VK7"}),
    ("v", "v46 B gate reads v16's measure", '    b_ok = bool(conf and ((conf.get("B") or {}).get("lecture") or {}).get("reussi"))',
     '    b_ok = bool(conf and (conf.get("B") or {}).get("reussi"))', {"VK7"}),
    ("v", "v46 stable = the reading's first class", "        stab += c in ref_l[cod]", "        stab += c == ref_l[cod][0]", {"VK7"}),
    ("v", "v46 distance to the farthest shown class", "    return min(abs(c - x) for x in lu)", "    return max(abs(c - x) for x in lu)",
     {"VK7"}),
    ("v", "v46 B reading measure on A's reading", "        stab_b += cb in ref_lb[cod]", "        stab_b += cb in ref_l[cod]", {"VK7"}),    ("mr", "v46 reading block not on the page", '        out += t3_lecture_html(t46, "exploratoire")\n', "        pass\n", {"VK8"}),
    ("mr", "v46 B line reads A", 'ligne("A", t["lecture"]) + (ligne("B", lb) if lb else "")',
     'ligne("A", t["lecture"]) + (ligne("B", t["lecture"]) if lb else "")', {"VK8"}),
    ("mr", "v46 stable share typed", "pour {pct(x['stables'])} des formations, la classe la plus probable",
     "pour 93 % des formations, la classe la plus probable", {"VK8"}),
    ("v", "v46 reading read without its digest", "load(T3_V46_JSON, EMPREINTE_T3_V46)", "load(T3_V46_JSON, None)", {"VK8"}),
]


def run(real: bool = False, src: dict | None = None, only: set | None = None) -> list[tuple[str, bool, str]]:
    c = Ctx(real, src)
    out = []
    for fn in CHECKS:
        tag = fn.check_name.split()[0]
        if only and tag not in only:
            continue
        try:
            ok, msg = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"crash: {type(e).__name__}: {e}"
        out.append((fn.check_name, ok, msg))
    return out


@check("VK10 mutation test: every seeded bug is caught")
def vk10(c: Ctx):
    missed = []
    for key, name, old, new, expect in MUTANTS:
        if c.src[key].count(old) != 1:
            missed.append(f"{name}: anchor found {c.src[key].count(old)} times")
            continue
        res = run(False, {**c.src, key: c.src[key].replace(old, new)}, only=expect)
        if all(ok for _, ok, _ in res):
            missed.append(name)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.real)
    for name, ok, msg in res:
        print(("PASS " if ok else "FAIL ") + name + "\n     " + msg)
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
