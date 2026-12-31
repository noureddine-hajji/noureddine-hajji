"""Red team of the « version observée » (owner 2026-12-15; pre-registration v48).

OB1  S1's previous promotion: the v11 rules again, minus the promotion used, every later and every pooled one, same horizon
     (crafted rows with a known answer; an independent re-derivation).
OB2  S1's rule: 80 % within 10 points, at most 5 % beyond 20, at least 50 tested, per group (crafted deltas at the edges).
OB3  BTS: the cumul that does not overlap the served one, same horizon (another horizon = not tested).
OB4  the frozen file: written once, its digest the frozen one, the pre-registration's digest inside; the page reads its verdicts.
OB5  serving: a published figure alone only when its group passed, else with the previous promotion (or « une seule promotion »);
     an estimate always a range; a BTS never « stable »; no class, no score, no chance (crafted ladder + real warehouse with --real).
OB6  the page: tile + card wording, escaping, one figure per question (browser with --browser).
OB7  v49: a licence's estimate learns its LEAVERS (e1_licence at h_licence), never the pooled E1; a refused test falls back to
     version 13's level D with its stored δ and w; the page serves the frozen file's range, or nothing for a target without one.
Mutants: each seeded bug must be caught.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import nodefile                                         # noqa: E402
from suptracker import observee as O                    # noqa: E402
from suptracker import robustesse_socle as S            # noqa: E402

CHECKS = []


def check(name):
    def deco(f):
        CHECKS.append((name, f))
        return f
    return deco


# ------------------------------------------------------------------------------------------------------------ crafted
def row(pid, typ, promo, h, t, p, ns, diplome="all", libelle="x", n=100, c=20, discipline=None):
    r = {"pid": pid, "type": typ, "diplome": diplome, "libelle": libelle, "uai": "U", "uo_lib": "Univ", "discipline": discipline,
         "promo": promo}
    for hh in (12, 18, 24, 30):
        for k in ("tx_sal", "tx_stable", "tx_ns", "nb_sortants", "nb_poursuivants", "nb_sal"):
            r[f"{k}_{hh}"] = None
    r.update({f"tx_sal_{h}": t, f"tx_stable_{h}": p, f"tx_ns_{h}": ns, f"nb_sortants_{h}": n, f"nb_poursuivants_{h}": c})
    return r


def crafted():
    """Formations whose previous figure is known by hand."""
    E = "Ecole d'Ingénieur"
    ins = [
        # école e1: 2022 at 30 months is the latest single (80 x 50 % + 5 = 45); 2021 at 30 = 60 x 50 % + 5 = 35; 2023 only at 18;
        # a pooled 2020-2021 row must never be read as the previous one
        row("P1", "Diplôme d'ingénieurs", "2022", 30, 80, 50, 5),
        row("P1", "Diplôme d'ingénieurs", "2021", 30, 60, 50, 5),
        row("P1", "Diplôme d'ingénieurs", "2023", 18, 90, 90, 0),
        row("P1", "Diplôme d'ingénieurs", "2019, 2020 et 2021", 30, 10, 10, 0),
        row("P1", "Diplôme d'ingénieurs", "2020", 24, 99, 99, 0),        # another horizon: never the previous at 30
        # école e2: no previous single promotion at 30 (only pooled)
        row("P2", "Diplôme d'ingénieurs", "2022", 30, 70, 50, 0),
        row("P2", "Diplôme d'ingénieurs", "2020 et 2021", 30, 70, 50, 0),
        # école e3: the previous is two years before (2020), 2021 not published at 30
        row("P3", "Diplôme d'ingénieurs", "2022", 30, 50, 100, 0),
        row("P3", "Diplôme d'ingénieurs", "2020", 30, 30, 100, 0),
        # école e4: the previous single promotion is published only at another horizon: not tested (never read at 24 months)
        row("P5", "Diplôme d'ingénieurs", "2022", 30, 50, 100, 0),
        row("P5", "Diplôme d'ingénieurs", "2021", 24, 40, 100, 0),
        # licence l1 (L line 2022 -> 2021) with one master (2022 -> 2021)
        row("P4", S.T_LICENCE, "2022", 30, 50, 40, 2, n=100, c=100),
        row("P4", S.T_LICENCE, "2021", 30, 40, 50, 2, n=100, c=100),
        row("P4", S.T_MASTER, "2022", 30, 90, 80, 0, diplome="M1", discipline="droit"),
        row("P4", S.T_MASTER, "2021", 30, 80, 80, 0, diplome="M1", discipline="droit"),
    ]
    forms = {"e1": {"fili": E, "titre": "Diplôme d'ingénieur Bac + 5", "admis": 10},
             "e2": {"fili": E, "titre": "Diplôme d'ingénieur Bac + 5", "admis": 10},
             "e3": {"fili": E, "titre": "Diplôme d'ingénieur Bac + 5", "admis": 10},
             "e4": {"fili": E, "titre": "Diplôme d'ingénieur Bac + 5", "admis": 10},
             "l1": {"fili": "Licence", "titre": "Licence Droit", "admis": 10},
             "b1": {"fili": "BTS", "titre": "BTS MCO", "admis": 10},
             "b2": {"fili": "BTS", "titre": "BTS NDRC", "admis": 10}}
    ij_now = {("lycee", "U1", "MCO"): [{"etab": "L1", "taux_emploi_12": 70.0, "taux_emploi_18": None, "taux_emploi_24": None}],
              ("lycee", "U2", "NDRC"): [{"etab": "L2", "taux_emploi_12": None, "taux_emploi_18": None, "taux_emploi_24": 66.0}]}
    # the previous cumul publishes 24 AND 12 months: it is read at the displayed 12 months (the first run read 24: v48 fault)
    ij_prev = {("lycee", "U1", "MCO"): [{"etab": "L1", "taux_emploi_12": 58.0, "taux_emploi_18": 63.0, "taux_emploi_24": 90.0}],
               ("lycee", "U2", "NDRC"): [{"etab": "L2", "taux_emploi_12": 61.0, "taux_emploi_18": None, "taux_emploi_24": None}]}
    links = {"bts": {"b1": [("lycee", "U1", "MCO")], "b2": [("lycee", "U2", "NDRC")]},
             "lic": {"l1": ("E", "droit", "P4")}, "but": {},
             "ecole": {"e1": "P1", "e2": "P2", "e3": "P3", "e4": "P5"}}
    inp = {"forms": forms, "ins": ins, "ij": ij_now, "links": links, "spe": None}
    inp["ins_by"] = O._by(inp)
    cells = {c: S.formation_cell(c, f, inp) for c, f in forms.items()}
    return inp, cells, ij_prev


EXPECT = {"e1": (45.0, 35.0), "e3": (50.0, 30.0), "l1": (22.0, 22.0), "b1": (70.0, 58.0)}
EXPECT_MASTER = (72.0, 64.0)
EXPECT_RAISON = {"e2": "sans_precedente", "e4": "sans_precedente", "b2": "autre_horizon"}


@check("OB1 previous promotion: same rules minus the one used, every later and pooled one, same horizon")
def ob1(c):
    inp, cells, ij_prev = crafted()
    prs = O.paires(inp, cells, {k: "A" for k in inp["forms"]}, ij_prev)
    bad = []
    for cod, (now, prev) in EXPECT.items():
        p = prs.get(cod) or {}
        if p.get("e1") != now or p.get("prev") != prev:
            bad.append(f"{cod}: {p.get('e1')} / {p.get('prev')} instead of {now} / {prev}")
    m = (prs.get("l1") or {}).get("master") or {}
    if (m.get("e1"), m.get("prev")) != EXPECT_MASTER:
        bad.append(f"licence master {m}")
    for cod, why in EXPECT_RAISON.items():
        if (prs.get(cod) or {}).get("raison") != why:
            bad.append(f"{cod}: {prs.get(cod)} should be « {why} »")
    if S.cell_e1.__name__ != "cell_e1":
        bad.append("the socle's rule was left patched")
    return not bad, bad


@check("OB2 S1 rule per group: 80 % within 10 points, <= 5 % beyond 20, >= 50 tested")
def ob2(c):
    bad = []
    cases = [([5.0] * 80 + [15.0] * 17 + [25.0] * 3, True),      # 80 % / 3 %
             ([5.0] * 79 + [15.0] * 18 + [25.0] * 3, False),     # 79 %
             ([5.0] * 79 + [11.0] + [15.0] * 17 + [25.0] * 3, False),   # 11 points is not within 10
             ([5.0] * 90 + [10.0] * 4 + [21.0] * 6, False),      # 6 % beyond 20
             ([10.0] * 95 + [20.0] * 5, True),                   # edges included
             ([1.0] * 49, False),                                # too few
             ([-12.0] * 10 + [-3.0] * 90, True)]                 # signs do not matter
    for ds, ok in cases:
        v = O.verdict(ds)
        if v["reussi"] != ok:
            bad.append(f"{len(ds)} deltas: {v}")
    if O.verdict([1.0] * 49)["statut"] != "non_concluant":
        bad.append("49 tested must be « non concluant »")
    st = O.stabilite({"a": {"groupe": "bts", "e1": 50, "prev": 49}, "b": {"groupe": "bts", "raison": "masque"},
                      "c": {"groupe": "licence", "e1": 1, "prev": 1, "master": {"e1": 5, "prev": 30}}})
    if st["bts"]["n"] != 1 or st["bts"]["non_testees"] != {"masque": 1} or st["licence_master"]["n"] != 1:
        bad.append(f"stabilite {st}")
    return not bad, bad


@check("OB3 BTS: the previous non-overlapping cumul (real staging with --real)")
def ob3(c):
    bad = []
    if not c.real:
        return True, "crafted only (OB1 b1/b2)"
    ij, served, prev = O.ij_precedent(c.con)
    ys, yp = S.years(served), S.years(prev)
    if not ys or not yp or max(yp) >= min(ys):
        bad.append(f"served {served}, previous {prev}: they overlap")
    if not ij:
        bad.append("no previous InserJeunes row")
    return not bad, f"{served} vs {prev}, {len(ij)} keys; {bad}"


@check("OB4 the frozen file: digest, pre-registration digest inside, groups and formations")
def ob4(c):
    p = ROOT / O.RESULTAT
    if not p.exists():
        return O.EMPREINTE_RESULTAT is None, "not computed yet (allowed only while no digest is set)"
    bad = []
    if hashlib.sha256(p.read_bytes()).hexdigest() != O.EMPREINTE_RESULTAT:
        bad.append("file digest differs from EMPREINTE_RESULTAT")
    r = json.loads(p.read_text())
    if r.get("preenregistrement") != hashlib.sha256((ROOT / O.PREENREG).read_bytes()).hexdigest():
        bad.append("the file does not carry v48's digest")
    for g in (*O.GROUPES, "but"):
        v = r.get("groupes", {}).get(g)
        if not v:
            bad.append(f"group {g} missing")
            continue
        ds = [f["e1"] - f["prev"] for f in r["formations"].values() if g != "licence_master" and f.get("g") == g and "prev" in f]
        if g == "licence_master":
            ds = [f["master"]["e1"] - f["master"]["prev"] for f in r["formations"].values() if "master" in f]
        again = O.verdict(ds)
        if again["n"] != v["n"] or again["reussi"] != v["reussi"]:
            bad.append(f"{g}: stored verdict {v['statut']} / {v['n']} != recomputed {again['statut']} / {again['n']}")
    return not bad, bad


class FakeCon:
    """Enough of a connection for observee's completion reads (no licence link, no BUT row)."""
    def execute(self, *a, **k):
        return self

    def fetchone(self):
        return None

    def fetchall(self):
        return []


@contextlib.contextmanager
def served(ladder, cells, res):
    old_d, old_r = dict(O._DET), dict(O._RES)
    O._DET.clear()
    O._RES.clear()
    O._DET["d"] = (ladder, cells)
    O._RES["r"] = res
    try:
        yield
    finally:
        O._DET.clear()
        O._DET.update(old_d)
        O._RES.clear()
        O._RES.update(old_r)


def ob5_cases(fn=None):
    fn = fn or O.for_formation
    ladder = {"a": {"niveau": "A", "e1": 45.2, "h": 30, "confiance": "élevée"},
              "b": {"niveau": "A", "e1": 70.0, "h": 12, "confiance": "moyenne", "source": "inserjeunes"},
              "c": {"niveau": "C", "e1": 60.0, "bas": 48.6, "haut": 103.0, "confiance": "réduite"},
              "k": {"niveau": "C", "e1": 55.0, "bas": 45.0, "haut": 66.0, "confiance": "réduite", "famille": "licence"},
              "u": {"niveau": "A", "e1": 50.0, "h": 18, "confiance": "moyenne"},
              "d": {"niveau": "D", "e1": None, "bas": 19.3, "haut": 55.9, "confiance": "faible"},
              # audit 12: withheld (health and social alone, PASS, a prépa read on the survey), and what must stay shown
              "si": {"niveau": "D", "e1": 55.8, "bas": 43.8, "haut": 67.8, "confiance": "faible", "groupes": [420]},
              "mx": {"niveau": "D", "e1": None, "bas": 40.0, "haut": 60.0, "confiance": "faible", "groupes": [420, 441]},
              "ps": {"niveau": "D", "e1": None, "bas": 23.0, "haut": 64.0, "confiance": "faible", "groupes": [532, 441]},
              "pd": {"niveau": "D", "e1": 52.0, "bas": 40.0, "haut": 64.0, "confiance": "faible", "groupes": [512]},
              # sprint 12: the veterinary schools (532 alone) and the preparatory years; a type that only looks like one stays shown
              "ve": {"niveau": "D", "e1": 52.29, "bas": 40.29, "haut": 64.29, "confiance": "faible", "groupes": [532]},
              **{k: {"niveau": "D", "e1": None, "bas": 33.5, "haut": 68.23, "confiance": "faible", "groupes": [400, 500]} for k in ("an", "mn", "cp", "du", "xx", "nt")},
              "ap": {"niveau": "A", "e1": 50.0, "h": 18, "confiance": "élevée"},
              "pe": {"niveau": "E", "e1": 64.0, "bas": 57.0, "haut": 72.0, "confiance": "réduite", "voie": True},
              "l": {"niveau": "A", "e1": 40.0, "h": 18, "confiance": "élevée"},
              "m": {"niveau": "A", "e1": 40.0, "h": 18, "confiance": "élevée"}}
    cells = {"a": {"e1": 45.2, "promo": "2022", "source": "insersup"}, "b": {"e1": 70.0, "source": "inserjeunes"},
             "u": {"e1": 50.0, "promo": "2024", "provisoire": True, "source": "insersup"},
             # a licence at 30 months whose masters publish at 18: the pooled h is 18, the leavers' figure is at 30 (Codex)
             "l": {"e1": 40.0, "e1_licence": 28.0, "e1_masters": 49.0, "n_masters": 2, "h": 18, "h_licence": 30, "h_masters": 18,
                   "horizons_meles": True, "promo": "2023", "source": "insersup"},
             # the same, stored before h_licence existed: no month rather than the masters' one
             "m": {"e1": 40.0, "e1_licence": 28.0, "e1_masters": 49.0, "n_masters": 2, "h": 18, "horizons_meles": True,
                   "promo": "2023", "source": "insersup"}}
    form = {"a": {"e1": 45.2, "prev": 38.9, "g": "ecoles"}, "b": {"e1": 70.0, "prev": 58.0, "g": "bts"}}
    out = {}
    for ok in (True, False):
        res = {"groupes": {g: {"reussi": ok} for g in (*O.GROUPES, "but")}, "formations": form}
        with served(ladder, cells, res):
            types = {"ve": "Formations des écoles vétérinaires", "an": "Année préparatoire", "mn": "Mise à niveau", "cp": "Classe préparatoire aux études supérieures",
                     "du": "Diplôme d'Université", "xx": "Année préparatoire <img src=x>", "ap": "Année préparatoire"}
            out[ok] = {k: fn(FakeCon(), k, "Autre formation", None, types.get(k)) for k in ("ve", "an", "mn", "cp", "du", "xx", "nt", "ap")}
            out[ok] |= {k: fn(FakeCon(), k, f) for k, f in (("a", "Ecole d'Ingénieur"), ("b", "BTS"), ("c", "BTS"), ("u", "BUT"),
                                                                    ("d", "Autre formation"), ("si", "IFSI"), ("mx", "Autre formation"), ("ps", "PASS"), ("pd", "CPGE"), ("pe", "CPGE"), ("l", "Licence"), ("m", "Licence"), ("k", "Licence"))}
    return out


@check("OB5 serving: alone only when the group passed, else both promotions; estimate a range; BTS never « stable »")
def ob5(c):
    out = ob5_cases()
    bad = []
    a, b = out[True]["a"]["emploi"], out[True]["b"]["emploi"]
    if a.get("valeur") != 45 or "plage" in a or a.get("kind") != "publie":
        bad.append(f"passed group: {a}")
    a2, b2 = out[False]["a"]["emploi"], out[False]["b"]["emploi"]
    if a2.get("plage") != [39, 45] or b2.get("plage") != [58, 70]:
        bad.append(f"failed group must show both promotions: {a2} / {b2}")
    if b.get("stable") or b2.get("stable"):
        bad.append("a BTS figure is salaried employment, never « stable »")
    ce = out[True]["c"]["emploi"]
    if ce.get("kind") != "estime" or (ce.get("bas"), ce.get("haut")) != (49, 100) or "valeur" in ce:
        bad.append(f"estimate: {ce}")
    d = (out[True].get("d") or {}).get("emploi") or {}
    if (d.get("bas"), d.get("haut")) != (19, 56):
        bad.append(f"a range without a point must still be shown: {d}")
    for k, want in (("si", "sante_social"), ("ps", "etudes"), ("pd", "etudes"), ("mx", None), ("pe", None),
                    ("ve", "sante_social"), ("an", "etudes"), ("mn", "etudes"), ("cp", "etudes"), ("du", None), ("xx", None), ("nt", None), ("ap", None)):
        r = out[True].get(k) or {}
        if r.get("sans") != want or bool(r.get("emploi")) != (want is None) or "bout" not in r:
            bad.append(f"withheld estimate {k}: {r}")
    lic, old = out[True]["l"]["emploi"], out[True]["m"]["emploi"]
    if out[True]["k"]["emploi"].get("portee") != "licence_master" or "portee" in out[True]["c"]["emploi"]:
        bad.append("a licence's estimate pools leavers and master graduates (the ladder learnt the socle's E1): it must say so (Codex)")
    if lic.get("portee") != "universite" or out[True]["a"]["emploi"].get("portee") != "ecole" or "portee" in out[True]["u"]["emploi"]:
        bad.append("a licence's figure is the whole university's, a school's the whole level's: the block must say so (Codex)")
    if lic.get("valeur") != 28 or lic.get("h") != 30:
        bad.append(f"a licence's tile must carry the leavers' own horizon (30), not the pooled one: {lic}")
    if old.get("h") is not None:
        bad.append(f"mixed horizons with no h_licence stored must say no month: {old}")
    for ok in (True, False):
        u = out[ok]["u"]["emploi"]
        if not u.get("une_seule") or "plage" in u or u.get("sortants") != "but" or "sortants" in (out[ok]["a"].get("emploi") or {}) or (out[ok]["b"].get("emploi") or {}).get("sortants") != "bts":
            bad.append(f"BUT: {u}")
    api = " ".join((ROOT / "suptracker" / "api_formations.py").read_text(encoding="utf-8").split())
    if 'rec.get("fil_lib_voe_acc"), rec.get("form_lib_voe_acc"))' not in api:
        bad.append("the page does not say the formation's type: no preparatory year is withheld")
    txt = json.dumps(out, ensure_ascii=False).lower()
    for w in ("chance", "probab", "score", "classe"):
        if w in txt:
            bad.append(f"« {w} » in the served block")
    if c.real:
        import duckdb
        from suptracker import config
        con = duckdb.connect(str(config.DB_PATH), read_only=True)
        O.reset()
        n = miss = 0
        sans, prepa, veto = {}, 0, 0
        for cod, fili, titre, typ, etab in con.execute("""SELECT cod_aff_form, any_value(fili), any_value(fil_lib_voe_acc), any_value(form_lib_voe_acc), any_value(g_ea_lib_vx) FROM core.formation_year
                WHERE session = (SELECT max(session) FROM core.formation_year) GROUP BY 1""").fetchall():
            n += 1
            r = O.for_formation(con, str(cod), fili, titre, typ)
            if r is None:
                miss += 1
                continue
            e = r["emploi"]
            # sprint 12, by words this red team reads itself: the national veterinary schools, the years that prepare other studies
            if "vétérinaire" in (typ or "").lower():
                veto += 1
                if e or r["sans"] != "sante_social":
                    bad.append(f"{cod} {etab}: a veterinary school with a range, or « on continue ses études »")
            elif fili == "Autre formation" and re.search(r"^(mise à niveau|année préparatoire|classe préparatoire)", (typ or "").lower()):
                prepa += 1
                if e or r["sans"] != "etudes":
                    bad.append(f"{cod} {etab} {typ}: an employment rate after a preparatory year")
            if e is None:
                sans[(fili, r["sans"])] = sans.get((fili, r["sans"]), 0) + 1
                continue
            if e["kind"] == "estime" and (e["bas"], e["haut"]) in ((44, 68), (23, 64)) and fili in ("IFSI", "EFTS", "PASS"):
                bad.append(f"{cod}: the one range of a whole diploma is back")
            if e["kind"] == "estime" and not (0 <= e["bas"] <= e["haut"] <= 100):
                bad.append(f"{cod}: range {e}")
            if fili == "BTS" and e["stable"]:
                bad.append(f"{cod}: BTS read as stable")
        if not (veto and prepa):
            bad.append(f"{veto} veterinary schools, {prepa} preparatory years read")
        if miss:
            bad.append(f"{miss} of {n} formations without a figure")
        if {k for k in sans} != {("IFSI", "sante_social"), ("EFTS", "sante_social"), ("Autre formation", "sante_social"), ("Autre formation", "etudes"), ("PASS", "etudes"), ("CPGE", "etudes")}:
            bad.append(f"withheld: {sans}")
    return not bad, bad[:6]


@check("OB8 the page: a withheld estimate has no tile and no figure, its reason in plain words; an unknown reason shows nothing")
def ob8(c, js: str | None = None):
    import re
    js = js or (ROOT / "suptracker" / "static" / "app.js").read_text(encoding="utf-8")
    src = js[js.index("const OBS_SRC = {"):js.index("function summaryBand(")]
    pre = """const esc = (s) => String(s ?? "").replace(/</g, "&lt;"), fmt = String, nbspPct = (s) => s, isNum = Number.isFinite, estimTag = () => "[E]";\n"""
    b = {"taux": 76, "texte": "de diplômés<img>"}
    cas = [{"emploi": None, "sans": "sante_social", "bout": b}, {"emploi": None, "sans": "etudes", "bout": None}, {"emploi": None, "sans": "<img>", "bout": b},
           {"emploi": {"kind": "estime", "stable": True, "bas": 1, "haut": 2, "niveau": "D"}, "bout": None}]
    r = nodefile.run(["node", "-e", f"{pre}{src}\nconsole.log(JSON.stringify({json.dumps(cas)}.map((o) => [observeeTile(o), apresCard(o, null)])))"],
                     capture_output=True, text=True, timeout=60)
    if r.returncode:
        return False, r.stderr[-300:]
    (t0, c0), (t1, c1), (t2, c2), (t3, c3) = json.loads(r.stdout)
    bad = []
    if t0 or t1 or t2 or c2 or not t3 or "1 à 2 %" not in c3 or "Sources : InserSup" not in c3:
        bad.append("tile or card shown on the wrong case")
    if "76 %" not in c0 or "aucune formation de ce type ne publie" not in c0 or "Ces chiffres décrivent" not in c0 or "<img>" in c0:
        bad.append(f"health and social: {c0[:200]}")
    if "on continue presque toujours ses études" not in c1 or "Ces chiffres décrivent" in c1:
        bad.append(f"studies: {c1[:200]}")
    if any(w in c0 + c1 for w in ("undefined", "NaN", "null", "InserSup", "[E]")):
        bad.append("an estimate's words without an estimate")
    for m in re.findall(r'"([^"]+)"', src[src.index("const OBS_SANS"):src.index("function apresCard")]):
        bad += [f"over 30 words: {p[:40]}" for p in re.split(r"[.:] ", m) if len(p.split()) > 30]
    return not bad, bad


def arret(e: dict) -> str:
    return "ceux qui arrêtent leurs études après " + {"but": "le BUT", "bts": "le BTS"}.get(e.get("sortants"), "la licence")


def licence_dite(js: str, blocs: list) -> list:
    """For each served block: its tile and its card must say « only those who stop studying » exactly when it is a licence's, a BUT's or (audit 14) a BTS's own figure;
    the card says whose figure it is right under that figure, before the master's rate and the 2035 jobs; the Céreq card names the same people."""
    src = js[js.index("const OBS_SRC = {"):js.index("function summaryBand(")]
    pre = """const esc = (s) => String(s ?? "").replace(/</g, "&lt;"), fmt = String, nbspPct = (s) => s, isNum = Number.isFinite, estimTag = () => "[E]";\n"""
    src += js[js.index("const CQ_VS_WHO = {"):js.index("function cereqCard(")]
    r = nodefile.run(["node", "-e", f"{pre}{src}\nconsole.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0, 'utf8')).map((o) => [observeeTile(o), apresCard(o, null), cqVsObs(o.emploi)])))"],
                     input=json.dumps(blocs), capture_output=True, text=True, timeout=60)
    if r.returncode:
        return [r.stderr[-300:]]
    bad = []
    for o, (tile, card, cereq) in zip(blocs, json.loads(r.stdout)):
        e = o["emploi"]
        want, ARRET = e.get("portee") == "universite" or bool(e.get("sortants")), arret(e)
        autres = [f"études après {d}" for d in ("la licence", "le BUT", "le BTS") if not ARRET.endswith(d)]
        if any(a in tile + card + cereq for a in autres):
            bad.append((e.get("portee"), e.get("sortants"), "names the other diploma"))
        if (f"seulement {ARRET}" in tile) != want or (f"Ce chiffre ne compte que {ARRET}. Ceux qui continuent" in card) != want:
            bad.append((e.get("portee"), e.get("sortants"), tile[-220:]))
        sous = card[card.index("Trouver un emploi</h3>"):card.index("Les métiers visés d'ici 2035</h3>")].split("</p>")[1:2]   # the paragraph after the figure
        dit = [t for t in (f"Ce chiffre ne compte que {ARRET}", "Le ministère ne publie pas ce chiffre", "Cette estimation mêle") if t in card]
        if any(card.count(t) != 1 or t not in sous[0] for t in dit) or bool(dit) != (want or bool(e.get("portee"))):
            bad.append((e.get("portee"), e.get("sortants"), "whose figure it is: not said right under the figure", dit))
        if e.get("stable") and want and ("anciens élèves de cette formation" in cereq or not re.search(r"parmi (les sortants de licence|des étudiants qui ont arrêté leurs études après (la licence|le BUT))", cereq)):
            bad.append((e.get("portee"), e.get("sortants"), "the Céreq card names other people", cereq[-160:]))
    return bad


@check("OB9 a licence's, a BUT's or a BTS's figure says it counts only those who stop studying, tile and card; no other formation says it (owner, 2026-12-27)")
def ob9(c):
    js = (ROOT / "suptracker" / "static" / "app.js").read_text(encoding="utf-8")
    pub = {"kind": "publie", "stable": True, "h": 30, "niveau": "A", "promo": "2023", "valeur": 23}
    est = {"kind": "estime", "stable": True, "bas": 20, "haut": 40, "h": 30, "niveau": "C", "confiance": "réduite"}
    blocs = [{"emploi": e, "bout": None} for e in ({**pub, "portee": "universite", "master": {"valeur": 37, "n_masters": 3}}, {**est, "sortants": True}, {**est, "sortants": True, "portee": "licence_master"},
                                                   {**pub, "portee": "ecole"}, {**pub, "sortants": "but"}, {**est, "sortants": "but"}, {**pub, "stable": False, "sortants": "bts", "cumul": "2023-2024"}, pub, {**est, "stable": False}, {**est, "portee": "licence_master"})]
    blocs.pop(2)                       # v49 never serves both (OB7)
    bad, n = licence_dite(js, blocs), 0
    if c.real:
        real = []
        for cod, fili, titre in c.con.execute("""SELECT cod_aff_form, any_value(fili), any_value(lib_comp_voe_ins) FROM core.formation_year
                WHERE session = (SELECT max(session) FROM core.formation_year) AND hash(cod_aff_form) % 7 = 0 GROUP BY 1""").fetchall():
            o = O.for_formation(c.con, str(cod), fili, titre)
            if o and o.get("emploi"):
                real.append(o)
                x = o["emploi"]
                if ("Licence" in str(fili) or fili == "PASS") != (x.get("portee") == "universite" or x.get("sortants") is True) or (fili == "BUT") != (x.get("sortants") == "but") or (fili == "BTS") != (x.get("sortants") == "bts"):
                    bad.append((cod, fili, "a licence or a BUT without the words, or the words elsewhere"))
        n = len(real)
        bad += licence_dite(js, real)
    vus = 0
    for a, b in (('`${OBS_ARRET}, toute l\'université`', '"toute l\'université"'), ("e.sortants ? `${OBS_ARRET.replace(", "false ? `${OBS_ARRET.replace("), ('(e.sortants === "but" ? "le BUT" : e.sortants === "bts" ? "le BTS" : "la licence")', '"la licence"'),
                 ("e.sortants ? `Ce chiffre ne compte", "false ? `Ce chiffre ne compte"), ("${e.portee === \"universite\" ? \"Ce chiffre", "${false ? \"Ce chiffre"),
                 ('ecole: "toute l\'école à ce niveau"', "ecole: `${OBS_ARRET}`"),
                 ("(e.sortants ? `des étudiants qui ont arrêté", "(false ? `des étudiants qui ont arrêté")):
        assert js.count(a) == 1, a
        vus += bool(licence_dite(js.replace(a, b), blocs))
    dessous = '${scope ? `<p class="small">${esc(scope)}</p>` : ""}'       # moved back under the 2035 jobs, or after the master's rate
    assert js.count(dessous) == 1 and js.count('<p class="muted small">Ces chiffres décrivent d\'anciens') == 1 and js.count('` : ""}</p>${lic}`;') == 1
    sans = js.replace(dessous, "")
    vus += bool(licence_dite(sans.replace('<p class="muted small">Ces chiffres décrivent d\'anciens', '<p class="muted small">${esc(scope)} Ces chiffres décrivent d\'anciens'), blocs))
    vus += bool(licence_dite(sans.replace('` : ""}</p>${lic}`;', '` : ""}</p>${lic}<p class="small">${esc(scope)}</p>`;'), blocs))
    if vus != 9:
        bad.append(f"mutants {vus}/9")
    return not bad, bad[:4] or f"{n} real formations, 9/9 mutants"


BTS_NOTE = {"taux": 58.6, "entree": "2022", "url": "https://www.enseignementsup-recherche.gouv.fr/sites/default/files/2026-05/nf-sies-2026-08-40206.pdf"}
# typed again from the note (28 December 2026), not read from observee.py: total of its table, then its « Champ »


def _carte_bout(js: str, blocs: list) -> list[str]:
    src = js[js.index("const OBS_SRC = {"):js.index("function summaryBand(")]
    pre = """const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;"), fmt = String, nbspPct = (s) => s, isNum = Number.isFinite, estimTag = () => "[E]";\n"""
    o = [{"emploi": None, "sans": "sante_social", "bout": b} for b in blocs]
    r = nodefile.run(["node", "-e", f"{pre}{src}\nconsole.log(JSON.stringify({json.dumps(o)}.map((o) => apresCard(o, null))))"],
                     capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-300:])
    return json.loads(r.stdout)


def _ob10_carte(js: str) -> list:
    b = O._bout(None, "1", "BTS", None)
    hostile = {"taux": 1, "texte": "x", "source": {"nom": "<img>", "url": '"><img>'}}
    c0, c1, c2 = _carte_bout(js, [b, O._bout(None, "1", "IFSI", None), hostile])
    bad = []
    if f'<a href="{BTS_NOTE["url"]}" target="_blank" rel="noopener">' not in c0 or "Source : <a" not in c0 or "note flash n° 8 de 2026" not in c0:
        bad.append("the card does not link the note")
    if "Source : <a" in c1 or "undefined" in c0 + c1:
        bad.append("a source printed where none was read")
    if "<img>" in c2:
        bad.append("source not escaped")
    return bad


@check("OB10 « Aller au bout » of a BTS: the note's figure, whom it counts, its three exclusions, its link on the card")
def ob10(c):
    import re
    b = O._bout(None, "1", "BTS", None)
    bad = []
    if b["taux"] != BTS_NOTE["taux"] or b["portee"] != "national" or (b.get("source") or {}).get("url") != BTS_NOTE["url"]:
        bad.append(f"not the note's figure or link: {b}")
    for w in (BTS_NOTE["entree"], "sous statut scolaire", "2 ou 3 ans", "ni l'apprentissage", "agricoles ou maritimes", "privées hors contrat"):
        if w not in b["texte"]:
            bad.append(f"the sentence forgets « {w} »")
    bad += [f"over 30 words: {p[:40]}" for p in re.split(r"[.:] ", b["texte"]) if len(p.split()) > 30]
    js = (ROOT / "suptracker" / "static" / "app.js").read_text(encoding="utf-8")
    bad += _ob10_carte(js)
    for name, a, z in (("source dropped", "${b.source ? `", "${false ? `"), ("source always", "${b.source ? `", "${(b.source = b.source || {}) ? `"),
                       ("address raw", "${esc(b.source.url)}", "${b.source.url}"), ("name raw", "${esc(b.source.nom)}", "${b.source.nom}")):
        if js.count(a) != 1 or not _ob10_carte(js.replace(a, z)):
            bad.append(f"page mutant missed: {name}")
    if c.real:
        import duckdb
        from suptracker import config
        con = duckdb.connect(str(config.DB_PATH), read_only=True)
        O.reset()
        cods = [x for (x,) in con.execute("""SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE fili = 'BTS'
                    AND session = (SELECT max(session) FROM core.formation_year) ORDER BY 1""").fetchall()]
        ko = [x for x in cods[::40] if ((O.for_formation(con, str(x), "BTS") or {}).get("bout") or {}).get("source", {}).get("url") != BTS_NOTE["url"]]
        if len(cods) < 5000 or ko:
            bad.append(f"{len(ko)} BTS pages without the source, of {len(cods)}")
    return not bad, bad[:6]


BROWSER = r"""
const { chromium } = require("playwright");
(async () => {
  const [base, codes] = [process.argv[1], JSON.parse(process.argv[2])];
  const b = await chromium.launch();
  const out = {}, errs = [];
  for (const cod of codes) {
    const p = await b.newPage({ viewport: { width: 390, height: 844 } });
    p.on("pageerror", (e) => errs.push(String(e)));
    p.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
    await p.goto(`${base}/#/f/${cod}`, { waitUntil: "networkidle" });
    await p.waitForSelector("section.summary", { timeout: 30000 });
    const api = await p.evaluate(async (c) => (await (await fetch(`/api/formation/${c}`)).json()).observee, cod);
    const tile = await p.$eval(".sum-obs", (e) => ({ text: e.innerText, h: e.getBoundingClientRect().height })).catch(() => null);
    const wide = await p.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    let card = null, inView = false;
    if (tile) {
      await p.click(".sum-obs");
      await p.waitForTimeout(600);
      card = await p.$eval("#apres", (e) => e.innerText).catch(() => null);
      inView = await p.$eval("#apres", (e) => { const r = e.getBoundingClientRect(); return r.top < window.innerHeight && r.bottom > 0; }).catch(() => false);
    }
    out[cod] = { api, tile, wide, card, inView };
    await p.close();
  }
  console.log(JSON.stringify({ out, errs }));
  await b.close();
})();
"""


def ob7_inputs():
    """80 level-A licences: leavers around 30 + discipline, the pooled E1 25 points higher; three level-C targets."""
    forms, cells, lad = {}, {}, {}
    import random
    rnd = random.Random(7)
    disc = ("droit", "eco", "lettres")
    for i in range(120):
        c = 1000 + i
        d = disc[i % 3]
        e1l = round(30.0 + 10 * (i % 3) + rnd.gauss(0, 5), 1)
        forms[c] = {"fili": "Licence", "discipline": d, "etab_cle": f"E{i % 16}", "region": f"R{i % 4}", "titre": "Licence"}
        cells[c] = {"e1": e1l + 25, "e1_licence": e1l, "h": 18, "h_licence": 30, "horizons_meles": True}
        lad[c] = {"niveau": "A", "e1": e1l + 25, "famille": "licence"}
    for j, d in enumerate(disc):
        c = 2000 + j
        forms[c] = {"fili": "Licence", "discipline": d, "etab_cle": f"E{j}", "region": "R0", "titre": "Licence"}
        lad[c] = {"niveau": "C", "e1": 70.0, "bas": 60.0, "haut": 80.0, "famille": "licence"}
    cereq = [{"code": 441, "horizon": 3, "taux_emploi": 80.0, "taux_edi": 75.0}]
    return {"forms": forms, "cells": cells, "cereq": cereq}, lad


@check("OB7 v49: the licence estimate learns the leavers alone; refused = level D; serving reads the frozen range")
def ob7(c):
    from suptracker import robustesse_echelle13 as E13
    inp12, lad = ob7_inputs()
    seen = {}
    real_test = E13.c_test

    def spy(units, eff):
        seen["u"] = units
        return real_test(units, eff)
    E13.c_test = spy
    try:
        r = O.licence_sortants(inp12, lad, {"accepte": True, "delta": 16.86, "demi_largeur": 12})
    finally:
        E13.c_test = real_test
    us = seen.get("u") or []
    bad = []
    if sorted(u["code"] for u in us) != sorted(k for k in lad if lad[k]["niveau"] == "A"):
        bad.append("units are not the level-A licences")
    if any(u["e1"] != inp12["cells"][u["code"]]["e1_licence"] or u["h"] != 30 for u in us):
        bad.append("a unit is not its leavers' E1 at h_licence")
    f = r["formations"]
    if sorted(f) != [2000, 2001, 2002] or r["cibles"] != 3:
        bad.append(f"targets {sorted(f)}")
    if r["regle"] == "C_sortants":
        for k, v in f.items():
            # leavers' mean is ~40, the pooled one ~65: a range learnt on the leavers stays well under 60
            if not (v["niveau"] == "C" and v["bas"] <= v["e1"] <= v["haut"] < 60 and v["h"] == 30):
                bad.append(f"{k} {v}")
    else:
        bad.append(f"crafted test refused: {r['test']}")
    # refused test: v13's level D, Céreq 80 x 75 / 100 = 60, minus δ 16.86, ± 12
    E13.c_test = lambda units, eff: {"n": len(units), "accepte": False}
    try:
        rd = O.licence_sortants(inp12, lad, {"accepte": True, "delta": 16.86, "demi_largeur": 12})
        rn = O.licence_sortants(inp12, lad, {"accepte": False, "delta": 16.86, "demi_largeur": 12})
    finally:
        E13.c_test = real_test
    for k, v in rd["formations"].items():
        if not (v["niveau"] == "D" and abs(v["e1"] - 43.14) < 0.01 and abs(v["bas"] - 31.14) < 0.01 and abs(v["haut"] - 55.14) < 0.01):
            bad.append(f"D {k} {v}")
    if rd["regle"] != "D_repli" or any(v["niveau"] is not None for v in rn["formations"].values()):
        bad.append("refused D not left without a figure")
    # serving: the frozen file's range, sortants said, no pooled disclosure; a target without a figure = nothing
    ladder = {"s": {"niveau": "C", "e1": 70.0, "bas": 60.0, "haut": 80.0, "confiance": "réduite", "famille": "licence"},
              "n": {"niveau": "C", "e1": 70.0, "bas": 60.0, "haut": 80.0, "confiance": "réduite", "famille": "licence"}}
    old = dict(O._LIC)
    O._LIC.clear()
    O._LIC["r"] = {"formations": {"s": {"niveau": "C", "e1": 41.2, "bas": 33.4, "haut": 49.6, "h": 30, "confiance": "réduite"},
                                  "n": {"niveau": None, "raison": "d_refuse"}}}
    try:
        with served(ladder, {}, {"groupes": {}, "formations": {}}):
            es = O.for_formation(FakeCon(), "s", "Licence")
            en = O.for_formation(FakeCon(), "n", "Licence")
    finally:
        O._LIC.clear()
        O._LIC.update(old)
    e = (es or {}).get("emploi") or {}
    if not (e.get("bas") == 33 and e.get("haut") == 50 and e.get("h") == 30 and e.get("sortants") and "portee" not in e):
        bad.append(f"served {e}")
    if en is not None:
        bad.append("a target without a leavers' figure is served")
    # the frozen file: its digest the frozen one, v49's digest inside, accepted C or D for every target
    fp = ROOT / O.LICENCE
    if fp.exists():
        if hashlib.sha256(fp.read_bytes()).hexdigest() != O.EMPREINTE_LICENCE:
            bad.append("v49 file digest is not EMPREINTE_LICENCE")
        fr = json.loads(fp.read_text())
        if fr.get("preenregistrement") != hashlib.sha256((ROOT / O.PREENREG_49).read_bytes()).hexdigest():
            bad.append("v49 file does not carry v49's digest")
        if fr.get("regle") != ("C_sortants" if fr["test"]["accepte"] else "D_repli"):
            bad.append("v49 rule does not follow its test")
        if O.licence_resultat() is None:
            bad.append("v49 file not read")
    return not bad, "; ".join(bad[:4]) or f"{len(us)} units, C {sorted(f)}, D and serving as frozen"


def browser_codes(db) -> list[str]:
    """One formation per display: a published licence (with masters), a BTS shown on two promotions, an estimate, a licence estimate."""
    import duckdb
    con = duckdb.connect(str(db), read_only=True)
    O.reset()
    lad, _cells = O._details(con)
    rows = con.execute("""SELECT cod_aff_form, any_value(fili), any_value(form_lib_voe_acc) FROM core.formation_year
                          WHERE session = (SELECT max(session) FROM core.formation_year) GROUP BY 1 ORDER BY 1""").fetchall()
    want, got = {"lic": None, "bts": None, "est": None, "lest": None}, []
    for cod, fili, typ in rows:
        o = O.for_formation(con, str(cod), fili, None, typ)
        if not o:
            continue
        e = o["emploi"]
        if e is None:
            continue
        k = ("lic" if fili == "Licence" and e.get("master") else "bts" if fili == "BTS" and e.get("plage")
             else "lest" if fili == "Licence" and e["kind"] == "estime" else "est" if e["kind"] == "estime" else None)
        if k and want[k] is None:
            want[k] = str(cod)
    O.reset()
    return [c for c in want.values() if c]


@check("OB6 browser: the tile says the served figure, opens « Après la formation » in sight, phone width, no JS error")
def ob6(c):
    import os
    import socket
    import subprocess
    import time
    from suptracker import config
    if not c.browser:
        return True, "skipped (run with --browser)"
    codes = browser_codes(config.DB_PATH)
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                           cwd=str(ROOT), env=dict(os.environ))
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}", json.dumps(codes)], capture_output=True, text=True,
                         timeout=600)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-400:]
    o = json.loads(r.stdout)
    bad = list(o["errs"])
    for cod, v in o["out"].items():
        e = (v["api"] or {}).get("emploi") or {}
        if not v["tile"]:
            bad.append((cod, "no tile"))
            continue
        lo_hi = e.get("plage") or ([e["bas"], e["haut"]] if e.get("kind") == "estime" else None)
        want = f"{lo_hi[0]} à {lo_hi[1]}" if lo_hi else f"{e.get('valeur')}"
        if want not in v["tile"]["text"].replace("\u00a0", " "):
            bad.append((cod, "the tile does not say the served figure", want, v["tile"]["text"][:80]))
        if v["tile"]["h"] < 44:
            bad.append((cod, "tile under 44 px"))
        if not v["card"] or "Après la formation" not in v["card"] or not v["inView"]:
            bad.append((cod, "the card is missing or out of sight"))
        if v["wide"] > 0:
            bad.append((cod, "horizontal scroll", v["wide"]))
        if e.get("kind") == "estime" and "estimation" not in v["tile"]["text"]:
            bad.append((cod, "an estimate without its estimation tag"))
        if e.get("portee") == "licence_master" and "master" not in v["tile"]["text"]:
            bad.append((cod, "a licence's pooled estimate not said as such"))
        if e.get("portee") == "universite" and ("toutes disciplines" not in (v["card"] or "") or "université" not in v["tile"]["text"]):
            bad.append((cod, "a licence's university-wide figure not said as such"))
        if "chance" in (v["card"] or "").lower().replace("pas des chances", ""):
            bad.append((cod, "« chance » in the card"))
    return not bad, f"{codes}; {bad[:4]}"


def run(real: bool = True, browser: bool = False, checks: set | None = None) -> list[dict]:
    """The nightly suite's entry point (browser_nightly.call_run): each check as {check, ok, detail}, a crash a failure."""
    c = Ctx(real, browser)
    out = []
    for name, f in CHECKS:
        if checks and name.split()[0] not in checks:
            continue
        try:
            ok, info = f(c)
        except Exception as exc:  # noqa: BLE001
            ok, info = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": name, "ok": bool(ok), "detail": str(info)})
    return out


# ------------------------------------------------------------------------------------------------------------ mutants
def _mut_no_cumul_drop(orig):
    def prev(rows, horizons=S.H_INSERSUP):
        cur = orig(rows, horizons)
        if not cur or "raison" in cur:
            return cur
        y = max(S.years(cur["promo"]))
        rest = [r for r in rows if max(S.years(r["promo"])) < y]
        return orig(rest, (cur["h"],)) or {"raison": "sans_precedente"}
    return prev


def _mut_any_horizon(orig):
    def prev(rows, horizons=S.H_INSERSUP):
        cur = orig(rows, horizons)
        if not cur or "raison" in cur:
            return cur
        y = max(S.years(cur["promo"]))
        rest = [r for r in rows if len(S.years(r["promo"])) == 1 and S.years(r["promo"])[0] < y]
        return orig(rest, horizons) or {"raison": "sans_precedente"}
    return prev


def _mut_keep_used(orig):
    def prev(rows, horizons=S.H_INSERSUP):
        cur = orig(rows, horizons)
        if not cur or "raison" in cur:
            return cur
        y = max(S.years(cur["promo"]))
        rest = [r for r in rows if len(S.years(r["promo"])) == 1 and S.years(r["promo"])[0] <= y]
        return orig(rest, (cur["h"],)) or {"raison": "sans_precedente"}
    return prev


def mutants():
    import suptracker.observee as M
    verdict = M.verdict
    fff = M.for_formation
    return {
        "pooled rows kept": ("_prev_cell", _mut_no_cumul_drop),
        "horizon not fixed": ("_prev_cell", _mut_any_horizon),
        "promotion used kept": ("_prev_cell", _mut_keep_used),
        "80 % read as 75 %": ("S1_PART_PROCHE", 0.75),
        "10 points read as 12": ("S1_PROCHE", 12.0),
        "5 % read as 10 %": ("S1_PART_LOIN", 0.10),
        "minimum 50 dropped": ("S1_MIN", 1),
        "BTS horizon not checked": ("paires", None),
        "BTS previous at its first horizon": ("paires", "first"),
        "strict < 10": ("verdict", lambda ds: verdict([d * 1.0001 if abs(d) == 10 else d for d in ds])),
        "range kept for a passed group": ("for_formation", lambda con, cod, fili, titre=None, type_=None: _force_range(fff(con, cod, fili, titre, type_))),
        "range without a point dropped": ("for_formation", lambda con, cod, fili, titre=None, type_=None: None if cod == "d" else fff(con, cod, fili, titre, type_)),
        "the withheld estimate shown again": ("sans_estimation", lambda e, fili, t=None: None),
        "a published prépa's schools withheld too": ("sans_estimation", lambda e, fili, t=None: "etudes" if fili in ("PASS", "CPGE") else SANS(e, fili, t)),
        "a range over two groups withheld": ("sans_estimation", lambda e, fili, t=None: SANS(dict(e, groupes=[420] if 420 in (e.get("groupes") or []) else e.get("groupes")), fili, t)),
        "the veterinary schools shown again": ("VETERINAIRE", [999]),
        "a veterinary school said to go on studying": ("sans_estimation", lambda e, fili, t=None: "etudes" if e.get("groupes") == [532] else SANS(e, fili, t)),
        "a preparatory year shown again": ("ANNEES_PREPA", ("Mise à niveau", "Année préparatoire")),
        "every other diploma withheld": ("sans_estimation", lambda e, fili, t=None: SANS(e, fili, t) or ("etudes" if e.get("groupes") == [400, 500] else None)),
        "a type read by its first words": ("sans_estimation", lambda e, fili, t=None: SANS(e, fili, t) or ("etudes" if (t or "").startswith("Année préparatoire") else None)),
        "a published figure withheld": ("sans_estimation", lambda e, fili, t=None: "etudes" if t in O.ANNEES_PREPA else SANS(e, fili, t)),
        "the type not passed on": ("for_formation", lambda con, cod, fili, titre=None, type_=None: fff(con, cod, fili, titre)),
        "BTS read as stable": ("for_formation", lambda con, cod, fili, titre=None, type_=None: _stable(fff(con, cod, fili, titre, type_))),
        "scope of a pooled figure not said": ("for_formation", lambda con, cod, fili, titre=None, type_=None: _no_scope(fff(con, cod, fili, titre, type_))),
        "licence shows the pooled horizon": ("for_formation", lambda con, cod, fili, titre=None, type_=None: _pooled_h(fff(con, cod, fili, titre, type_), cod)),
        "v49 units read the pooled E1": ("licence_sortants", _lic_pooled),
        "v49 level D without δ": ("licence_sortants", lambda inp12, lad, t_d: LIC(inp12, lad, dict(t_d, delta=0.0))),
        "v49 file ignored on the page": ("licence_resultat", lambda: None),
        "a BTS's share said of every BTS student": ("BOUT_NATIONAL", dict(BN, BTS=(58.6, "cohorte", "des élèves entrés en BTS en 2022 l'ont obtenu en 2 ou 3 ans (en France)"))),
        "a BTS's share rounded": ("BOUT_NATIONAL", dict(BN, BTS=(59.0, *BN["BTS"][1:]))),
        "a BTS's source dropped": ("BOUT_SOURCES", {}),
        "v49 no-figure target falls back to the pooled range": ("licence_resultat", _lic_drop_none),
    }


LIC = O.licence_sortants
BN = O.BOUT_NATIONAL
SANS = O.sans_estimation
LIC_RES = O.licence_resultat


def _lic_pooled(inp12, lad, t_d):
    cells = {k: dict(v, e1_licence=v["e1"]) for k, v in inp12["cells"].items()}
    return LIC(dict(inp12, cells=cells), lad, t_d)


def _lic_drop_none():
    r = LIC_RES()
    return r and dict(r, formations={k: v for k, v in r["formations"].items() if v.get("niveau") is not None})


def _force_range(r):
    if r and r["emploi"] and r["emploi"].get("kind") == "publie" and "plage" not in r["emploi"]:
        r["emploi"]["plage"] = [r["emploi"]["valeur"] - 1, r["emploi"]["valeur"]]
    return r


def _no_scope(r):
    if r and r["emploi"]:
        r["emploi"].pop("portee", None)
    return r


def _pooled_h(r, cod):
    if r and cod in ("l", "m"):
        r["emploi"]["h"] = 18
    return r


def _stable(r):
    if r and r["emploi"]:
        r["emploi"]["stable"] = True
    return r


def _paires_no_horizon(inp, cells, niveaux, ij_prev):
    out = ORIG_PAIRES(inp, cells, niveaux, ij_prev)
    for cod, p in out.items():
        if p.get("raison") == "autre_horizon":
            pp = S._bts(cod, dict(inp, ij=ij_prev))
            out[cod] = {"groupe": "bts", "e1": cells[cod]["e1"], "prev": pp["e1"], "h": cells[cod]["h"]}
    return out


def _paires_first(inp, cells, niveaux, ij_prev):
    """The faulty first run: the previous cumul at the first horizon it publishes."""
    out = ORIG_PAIRES(inp, cells, niveaux, ij_prev)
    for cod, p in out.items():
        if p.get("groupe") == "bts" and "prev" in p:
            pp = S._bts(cod, dict(inp, ij=ij_prev))
            if pp.get("h") != cells[cod].get("h"):
                out[cod] = {"groupe": "bts", "raison": "autre_horizon"}
    return out


ORIG_PAIRES = O.paires


def run_mutants(c) -> list[str]:
    missed = []
    for name, (attr, val) in mutants().items():
        old = getattr(O, attr)
        if attr == "paires":
            val = _paires_first if val == "first" else _paires_no_horizon
        setattr(O, attr, val)
        try:
            ok = all(f(c)[0] for n, f in CHECKS if n.startswith(("OB1", "OB2", "OB5", "OB7", "OB9")))
        except Exception:  # noqa: BLE001 - a crash is a catch
            ok = False
        finally:
            setattr(O, attr, old)
        if ok:
            missed.append(name)
    return missed


class Ctx:
    def __init__(self, real: bool, browser: bool = False):
        self.real = real
        self.browser = browser
        self.con = None
        if real:
            import duckdb
            from suptracker import config
            self.con = duckdb.connect(str(config.DB_PATH), read_only=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--no-mutants", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args(argv)
    c = Ctx(a.real, a.browser)
    fails = 0
    for name, f in CHECKS:
        ok, info = f(c)
        print(("PASS " if ok else "FAIL ") + name)
        print("     ", info)
        fails += not ok
    if not a.no_mutants:
        c2 = Ctx(False)
        missed = run_mutants(c2)
        n = len(mutants())
        print(("PASS " if not missed else "FAIL ") + f"mutants: {n - len(missed)} of {n} caught; missed {missed}")
        fails += bool(missed)
    print(f"{len(CHECKS)} checks passed" if not fails else f"{fails} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
