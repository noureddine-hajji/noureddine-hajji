"""La « version observée » on the formation page (owner, 2026-12-15: « Coder cette version »; pre-registration v48).

What a student reads, under L'essentiel and in the card « Après la formation »:
- the employment figure of the confidence ladder (v14): a PUBLISHED figure (level A) or an ESTIMATED range (C, D, E) with its
  confidence; stable employment for InserSup, salaried employment for a BTS (InserJeunes publishes no stability);
- the share going to the end of the diploma (licence: its university and discipline; BUT, BTS, IFSI, social work, DCG: national);
- never a class, a score or a chance.

`stabilite` is v48's test S1 (a published figure against the previous published promotion, the v11 rules applied again with
the promotion used and every later or pooled one removed); `scripts/observee_stabilite.py` runs it ONCE into
`docs/robustesse/observee-stabilite.json`. `for_formation` reads that file to decide, per group, whether a published figure is
shown alone or with the previous promotion's.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import re
from pathlib import Path

import duckdb

from . import robustesse_socle as S

VERSION = "obs-1"
ROOT = Path(__file__).resolve().parents[1]
PREENREG = "docs/robustesse/preenregistrement-v48.md"
RESULTAT = "docs/robustesse/observee-stabilite.json"
EMPREINTE_RESULTAT = "8baf3a621561ada5e979a3a58f1d58280e938d9b4a2db95b56e0ac617cc6f0c1"        # SHA-256 of RESULTAT, set in its own commit after the single run (v48 5)
# the first run read a BTS's previous cumul at the first horizon it publishes (24 months) instead of the displayed one (12):
# against v48's « même horizon », every BTS came out « autre horizon ». Kept apart, read by nothing; only the BTS group differs.
# pre-registration v49 (owner 2026-12-15, « Je t'autorise à recalculer »): a licence's level-C range on its LEAVERS alone
PREENREG_49 = "docs/robustesse/preenregistrement-v49.md"
LICENCE = "docs/robustesse/licence-sortants-v49.json"
EMPREINTE_LICENCE = "b56d366e46649d5090b44d719bb9ade4f9dc3f28a5ced6350be80f43f989cb20"        # SHA-256 of LICENCE, set in its own commit after the single run (v49 4)
FILI_LICENCE = ("Licence", "Licence_Las")
FAUTIF = "docs/robustesse/observee-stabilite-code-fautif.json"
EMPREINTE_FAUTIF = "546d572b6abdb28684a522234216165d9e68d3a6f75214188ea821245c6d8d61"

# v48 2: the rule, per group
S1_PROCHE, S1_PART_PROCHE = 10.0, 0.80      # |Δ| <= 10 points for >= 80 % of the tested formations
S1_LOIN, S1_PART_LOIN = 20.0, 0.05          # |Δ| > 20 points for <= 5 %
S1_MIN = 50                                 # fewer tested formations = « non concluant »
GROUPES = ("bts", "licence", "licence_master", "ecoles")

# « aller au bout »: national shares where no own figure exists (v28 6 compilation, owner upload of 2026-12-14). Each carries
# what it measures, said on the card: only the BTS and the IFSI follow a cohort; social work and the DCG are exam pass rates.
BOUT_NATIONAL = {
    "BTS": (58.6, "cohorte", "des élèves entrés en BTS en 2022 sous statut scolaire l'ont obtenu en 2 ou 3 ans (en France). Ce chiffre "
                            "ne compte ni l'apprentissage, ni les BTS agricoles ou maritimes, ni les écoles privées hors contrat"),
    "IFSI": (76.0, "cohorte", "de diplômés en 2022 pour 100 entrés en 2019 en institut infirmier (en France)"),
    "EFTS": (89.0, "examen", "des candidats présentés aux diplômes du travail social les réussissent (en France) : ce n'est pas "
                             "la part des inscrits qui va au bout"),
    "DCG": (43.0, "examen", "des candidats présentés au DCG le réussissent (en France) : ce n'est pas la part des inscrits qui "
                            "va au bout"),
}
# the page where the share is printed, linked on the card (rule 6); only a source that was opened and read (the BTS note on
# 2026-12-28: total 58,6, its « Champ » and « Méthodologie » give the three exclusions)
BOUT_SOURCES = {"BTS": {"nom": "ministère de l'Enseignement supérieur (SIES), note flash n° 8 de 2026",
                        "url": "https://www.enseignementsup-recherche.gouv.fr/sites/default/files/2026-05/nf-sies-2026-08-40206.pdf"}}
_DCG = re.compile(r"dipl[ôo]me de comptabilit[ée] et de gestion", re.I)


# ------------------------------------------------------------------------------------------------------------- test S1
def _prev_cell(orig):
    """v48 2: the same cell rule, on the same rows minus the promotion used, every later one and every pooled one; same horizon."""
    def prev(rows, horizons=S.H_INSERSUP):
        cur = orig(rows, horizons)
        if not cur or "raison" in cur:
            return cur
        if cur.get("cumul"):
            return {"raison": "cumul"}
        y = max(S.years(cur["promo"]))
        rest = [r for r in rows if len(S.years(r["promo"])) == 1 and S.years(r["promo"])[0] < y]
        return orig(rest, (cur["h"],)) or {"raison": "sans_precedente"}
    return prev


@contextlib.contextmanager
def _previous_rules():
    orig = S.cell_e1
    S.cell_e1 = _prev_cell(orig)
    try:
        yield
    finally:
        S.cell_e1 = orig


def ij_precedent(con) -> tuple[dict, str | None, str | None]:
    """InserJeunes rows of the cumul that does not overlap the one served ({(source, uai, libelle): [row]}, served, previous)."""
    from . import insertion as INS
    from . import staging
    out: dict = {}
    served = prev = None
    for src, tag in (("inserjeunes_lycee", "lycee"), ("inserjeunes_cfa", "apprentissage")):
        rel = staging.relation(con, src)
        if rel is None:
            continue
        annees = [a for (a,) in con.execute(f"SELECT DISTINCT annee FROM {rel}").fetchall() if a]
        if not annees:
            continue
        last = max(annees, key=lambda a: max(S.years(a) or (0,)))
        first = min(S.years(last) or (0,))
        older = [a for a in annees if S.years(a) and max(S.years(a)) < first]
        if not older:
            continue
        p = max(older, key=lambda a: max(S.years(a)))
        served, prev = served or last, prev or p
        for u, lib, etab, t12, t18, t24 in con.execute(
                f"""SELECT uai, libelle_formation, libelle, taux_emploi_12_mois, taux_emploi_18_mois, taux_emploi_24_mois
                    FROM {rel} WHERE annee = ?""", [p]).fetchall():
            out.setdefault((tag, u, lib), []).append({"etab": etab, **{f"taux_emploi_{h}": INS._num(v)[0]
                                                                       for h, v in ((12, t12), (18, t18), (24, t24))}})
    return out, served, prev


def groupe(fili: str) -> str | None:
    return ("bts" if fili == "BTS" else "licence" if fili in S.FILI_LICENCE else "ecoles" if fili in S.FILI_ECOLE
            else "but" if fili == "BUT" else None)


def paires(inp: dict, cells: dict, niveaux: dict, ij_prev: dict) -> dict:
    """{cod: {"groupe", "e1", "prev", "promo", "prev_promo", "h", ...} or {"raison"}} for every level-A formation (v48 2)."""
    out = {}
    prev_inp = dict(inp)
    prev_inp["ij"] = ij_prev
    for cod, niv in niveaux.items():
        if niv != "A":
            continue
        f = inp["forms"].get(cod)
        c = cells.get(cod) or {}
        g = groupe(f["fili"]) if f else None
        if g is None or c.get("e1") is None:
            continue
        if g == "but":
            out[cod] = {"groupe": "but", "raison": "une_seule_promotion"}
            continue
        if g == "bts":
            # v48 2: the previous cumul read AT THE DISPLAYED HORIZON (never the first one it publishes)
            h = c.get("h")
            at_h = {k: [{"etab": r.get("etab"), f"taux_emploi_{h}": r.get(f"taux_emploi_{h}")} for r in rows]
                    for k, rows in ij_prev.items()}
            p = S._bts(cod, dict(prev_inp, ij=at_h))
            if p.get("e1") is None:
                pp = S._bts(cod, prev_inp)
                why = "autre_horizon" if pp.get("e1") is not None else p.get("raison", "sans_precedente")
                out[cod] = {"groupe": g, "raison": why}
            else:
                out[cod] = {"groupe": g, "e1": c["e1"], "prev": p["e1"], "h": h}
            continue
        with _previous_rules():
            p = S.formation_cell(cod, f, inp)
        if g == "licence":
            if p.get("e1_licence") is None:
                out[cod] = {"groupe": g, "raison": p.get("raison", "sans_precedente")}
            else:
                out[cod] = {"groupe": g, "e1": c["e1_licence"], "prev": p["e1_licence"], "promo": c.get("promo"),
                            "prev_promo": p.get("promo"), "h": c.get("h")}
                if c.get("e1_masters") is not None and p.get("e1_masters") is not None:
                    out[cod]["master"] = {"e1": c["e1_masters"], "prev": p["e1_masters"]}
            continue
        if p.get("e1") is None:
            out[cod] = {"groupe": g, "raison": p.get("raison", "sans_precedente")}
        else:
            out[cod] = {"groupe": g, "e1": c["e1"], "prev": p["e1"], "promo": c.get("promo"), "prev_promo": p.get("promo"),
                        "h": c.get("h")}
    return out


def verdict(deltas: list[float]) -> dict:
    """v48 2: S1a, S1b, S1c on one group's |Δ|."""
    n = len(deltas)
    if n < S1_MIN:
        return {"n": n, "reussi": False, "statut": "non_concluant"}
    proche = sum(1 for d in deltas if abs(d) <= S1_PROCHE) / n
    loin = sum(1 for d in deltas if abs(d) > S1_LOIN) / n
    ok = proche >= S1_PART_PROCHE and loin <= S1_PART_LOIN
    srt = sorted(abs(d) for d in deltas)
    return {"n": n, "part_proche": round(proche, 4), "part_loin": round(loin, 4), "mediane_abs": round(srt[n // 2], 2),
            "reussi": ok, "statut": "reussi" if ok else "rate"}


def stabilite(pairs: dict) -> dict:
    """{groupe: verdict + not-tested counts by reason}."""
    out = {}
    for g in (*GROUPES, "but"):
        ds = []
        sans: dict = {}
        for p in pairs.values():
            if g == "licence_master":
                if p.get("groupe") == "licence" and "master" in p:
                    ds.append(p["master"]["e1"] - p["master"]["prev"])
                continue
            if p.get("groupe") != g:
                continue
            if "raison" in p:
                sans[p["raison"]] = sans.get(p["raison"], 0) + 1
            else:
                ds.append(p["e1"] - p["prev"])
        out[g] = {**verdict(ds), "non_testees": dict(sorted(sans.items()))}
    return out


def run(con, src: Path) -> dict:
    """v48: the single real run (the script calls it once)."""
    from . import robustesse_echelle14 as E14
    inp = S.inputs(con, {}, Path(src))
    if inp is None or "forms" not in inp:
        raise SystemExit("socle inputs missing")
    det = S.detail(con) or {}
    cells = det.get("cellules") or {}
    lad = (E14.detail(con) or {}).get("formations") or {}
    niveaux = {c: e.get("niveau") for c, e in lad.items()}
    # the cells the page reads are the STORED ones; the previous promotion is computed from the same inputs
    ij_prev, served, prev = ij_precedent(con)
    full = dict(inp, ins_by=_by(inp))
    # the current rules on the same inputs must give back every stored level-A cell before any previous promotion is read
    differ = [c for c, n in niveaux.items() if n == "A" and c in inp["forms"]
              and S.formation_cell(c, inp["forms"][c], full).get("e1") != (cells.get(c) or {}).get("e1")]
    if differ:
        raise SystemExit(f"{len(differ)} stored cells not reproduced (e.g. {differ[:3]}): rebuild the warehouse first")
    prs = paires(full, cells, niveaux, ij_prev)
    return {"version": VERSION, "preenregistrement": hashlib.sha256((ROOT / PREENREG).read_bytes()).hexdigest(),
            "inserjeunes": {"affiche": served, "precedent": prev}, "groupes": stabilite(prs),
            "formations": {c: {k: v for k, v in p.items() if k != "groupe"} | {"g": p["groupe"]} for c, p in sorted(prs.items())}}


def licence_sortants(inp12: dict, lad: dict, t_d: dict) -> dict:
    """v49 1-2: version 13's level-C model, effects, folds, reference horizon and test on the licences' LEAVERS (e1_licence at
    h_licence); accepted = every licence the v14 ladder puts at level C reads it, else version 13's level D (stored δ, w)."""
    from . import robustesse_echelle as E12
    from . import robustesse_echelle13 as E13
    forms, cells = inp12["forms"], inp12["cells"]
    units = []
    for c in sorted(forms):
        f, cell = forms[c], cells.get(c) or {}
        if f["fili"] not in FILI_LICENCE or (lad.get(c) or {}).get("niveau") != "A" or cell.get("e1_licence") is None:
            continue
        units.append({"code": c, "e1": cell["e1_licence"], "y": E12.logit(cell["e1_licence"]), "h": cell.get("h_licence"),
                      "discipline": E13.discipline(f), "etab": f.get("etab_cle"), "region": f.get("region")})
    if any(u["h"] is None for u in units):
        raise SystemExit("a licence cell has no h_licence: the socle must be recomputed with the current code")
    eff = E13.C_EFFETS["licence"]
    test = E13.c_test(units, eff) if len(units) >= 2 else {"n": 0, "accepte": False}
    cibles = sorted(c for c, e in lad.items() if e.get("niveau") == "C" and e.get("famille") == "licence")
    out: dict = {}
    if test["accepte"]:
        m, href = E12.c_fit(units, eff), E13.ref_horizon("licence", units)
        for c in cibles:
            f = forms[c]
            p = E12.c_predict(m, {"discipline": E13.discipline(f), "etab": f.get("etab_cle"), "region": f.get("region")}, href)
            out[c] = {"niveau": "C", "e1": round(p["e1"], 2), "bas": round(p["b80"][0], 2), "haut": round(p["b80"][1], 2),
                      "h": p["h"], "confiance": E13.CONFIANCE["C"]}
        regle = "C_sortants"
    else:
        cer = E12.cereq_e1(inp12.get("cereq") or [])
        delta, w = t_d.get("delta"), t_d.get("demi_largeur")
        for c in cibles:
            gs, rule = E12.d_groups(forms[c])
            vals = [cer.get(g) for g in gs]
            if t_d.get("accepte") and vals and all(v is not None for v in vals):
                corr = [E12._clip(v - delta) for v in vals]
                out[c] = {"niveau": "D", "groupes": list(gs), "regle": rule, "e1": corr[0] if len(gs) == 1 else None,
                          "bas": E12._clip(min(corr) - w), "haut": E12._clip(max(corr) + w), "confiance": E13.CONFIANCE["D"]}
            else:
                out[c] = {"niveau": None, "raison": "d_refuse" if not t_d.get("accepte") else "groupe_sans_chiffre"}
        regle = "D_repli"
    return {"version": VERSION, "unites": len(units), "test": test, "regle": regle, "cibles": len(cibles), "formations": out}


def run_licence(con, src: Path) -> dict:
    """v49 4: the single real run (the script calls it once). The socle is recomputed with the current code (h_licence), after
    checking it gives back every stored level-A licence figure."""
    from . import robustesse_echelle as E12
    from . import robustesse_echelle13 as E13
    from . import robustesse_echelle14 as E14
    inp = S.inputs(con, {}, Path(src))
    if inp is None or "forms" not in inp:
        raise SystemExit("socle inputs missing")
    det = S.compute(inp)[1]
    stored = (S.detail(con) or {}).get("cellules") or {}
    lad = (E14.detail(con) or {}).get("formations") or {}
    differ = [c for c, e in lad.items() if e.get("niveau") == "A" and (inp["forms"].get(c) or {}).get("fili") in FILI_LICENCE
              and (det["cellules"].get(c) or {}).get("e1") != (stored.get(c) or {}).get("e1")]
    if differ:
        raise SystemExit(f"{len(differ)} stored licence cells not reproduced (e.g. {differ[:3]}): rebuild the warehouse first")
    inp12 = E12.inputs(con, inp, det)
    t_d = ((E13.stored(con) or {}).get("tests") or {}).get("D") or {}
    res = licence_sortants(inp12, lad, t_d)
    res["preenregistrement"] = hashlib.sha256((ROOT / PREENREG_49).read_bytes()).hexdigest()
    return res


_LIC: dict = {}


def licence_resultat() -> dict | None:
    """v49's single run, only when its digest is the frozen one (else the pooled range with its disclosure)."""
    if "r" not in _LIC:
        p = ROOT / LICENCE
        r = None
        if p.exists() and EMPREINTE_LICENCE and hashlib.sha256(p.read_bytes()).hexdigest() == EMPREINTE_LICENCE:
            r = json.loads(p.read_text())
        _LIC["r"] = r
    return _LIC["r"]


def _by(inp: dict) -> dict:
    by: dict = {}
    for r in inp["ins"]:
        by.setdefault((r["pid"], r["type"]), []).append(r)
    return by


# ----------------------------------------------------------------------------------------------------------- serving
_RES: dict = {}


def resultat() -> dict | None:
    """The single run's file, only when its digest is the frozen one (else no group passes: every figure with its caveat)."""
    if "r" not in _RES:
        p = ROOT / RESULTAT
        r = None
        if p.exists() and EMPREINTE_RESULTAT and hashlib.sha256(p.read_bytes()).hexdigest() == EMPREINTE_RESULTAT:
            r = json.loads(p.read_text())
        _RES["r"] = r
    return _RES["r"]


_DET: dict = {}


def _details(con) -> tuple[dict, dict]:
    """The ladder and the socle cells, read once per warehouse (a few hundred ms)."""
    from . import robustesse_echelle14 as E14
    if "d" not in _DET:
        _DET["d"] = ((E14.detail(con) or {}).get("formations") or {}, (S.detail(con) or {}).get("cellules") or {})
    return _DET["d"]


def _annees_bts(con) -> str | None:
    """The school years of leavers the ministry pools in the BTS rates served (« 2023-2024 »); None when it names no pool of two."""
    if "an" not in _DET:
        try:
            a = (con.execute("SELECT max(annee) FROM core.inserjeunes_bts").fetchone() or ("",))[0] or ""
        except duckdb.CatalogException:       # a warehouse without the source
            a = ""
        m = re.fullmatch(r"cumul (\d{4}-\d{4})", a)
        _DET["an"] = m.group(1) if m else None
    return _DET["an"]


def reset() -> None:
    _DET.clear()
    _RES.clear()


def _bout(con, cod: str, fili: str, titre: str | None) -> dict | None:
    from . import success as SU
    if fili in S.FILI_LICENCE:
        link = SU.lien(con, cod)
        if link and link[0] and link[1]:
            r = SU._row(con, "reussite34", link[0], link[1])
            if r and r.get("inscrits") and r.get("n_reussite") is not None:
                return {"taux": round(100 * r["n_reussite"] / r["inscrits"], 1), "portee": "formation", "mesure": "cohorte",
                        "texte": "des inscrits en première année de cette licence l'obtiennent en 3 ou 4 ans "
                                 "(cette université, cette discipline)", "petit": bool(r.get("small"))}
        r = SU._row(con, "reussite34", SU.NATIONAL, "toutes")
        if r and r.get("inscrits") and r.get("n_reussite") is not None:
            return {"taux": round(100 * r["n_reussite"] / r["inscrits"], 1), "portee": "national", "mesure": "cohorte",
                    "texte": "des inscrits en première année de licence l'obtiennent en 3 ou 4 ans (en France, toutes "
                             "disciplines)"}
        return None
    if fili == "BUT":
        b = con.execute("SELECT n_reussite, inscrits FROM core.but_success WHERE kind = 'reussite3' AND etab = ?",
                        [SU.NATIONAL]).fetchone()
        if b and b[1] and b[0] is not None:
            return {"taux": round(100 * b[0] / b[1], 1), "portee": "national", "mesure": "cohorte",
                    "texte": "des inscrits en première année de BUT l'obtiennent en 3 ans (en France)"}
        return None
    key = fili if fili in BOUT_NATIONAL else "DCG" if fili == "Autre formation" and _DCG.search(titre or "") else None
    if key is None:
        return None
    t, m, txt = BOUT_NATIONAL[key]
    return {"taux": t, "portee": "national", "mesure": m, "texte": txt, **({"source": BOUT_SOURCES[key]} if key in BOUT_SOURCES else {})}


SANTE_SOCIAL = [420]        # the Céreq's group « diplômes bac+2 à bac+4 de la santé et du social »
VETERINAIRE = [532]         # « doctorat santé »: alone, only the six veterinary schools (a PASS is read with a licence)
# Parcoursup's own types for a year (or a class) that leads to other studies, never to a job
ANNEES_PREPA = ("Mise à niveau", "Année préparatoire", "Classe préparatoire aux études supérieures")


def sans_estimation(e: dict, fili: str | None, type_: str | None = None) -> str | None:
    """Audit 12 (2026-12-26): why a level-D estimate is withheld, None when it is shown. It was one range for a whole diploma (44 à 68 %
    on 768 health and social schools, 23 à 64 % on 287 PASS): the national survey lowered by a gap measured on universities and
    schools of other fields, none of these publishing a figure to check it. The ladder itself is untouched (v48, v49 frozen)."""
    if e.get("niveau") != "D":
        return None
    if fili in ("PASS", "CPGE") or type_ in ANNEES_PREPA:
        return "etudes"
    # sprint 12: a veterinary school leads to its job, so « on continue presque toujours ses études » would be false: its reason is the
    # health schools' one, no school of the kind publishes a figure
    return "sante_social" if list(e.get("groupes") or []) in (SANTE_SOCIAL, VETERINAIRE) else None


def for_formation(con, cod: str, fili: str | None, titre: str | None = None, type_: str | None = None) -> dict | None:
    """The block the formation page reads (tile + card), or None when the ladder has no line for it."""
    try:
        lad, cells = _details(con)
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001 - older warehouse without the ladder
        return None
    e = lad.get(str(cod))
    if not e or (e.get("e1") is None and (e.get("bas") is None or e.get("haut") is None)):
        return None            # a level-D line spanning two Céreq groups has a range and no point: the range is shown
    if sans := sans_estimation(e, fili, type_):
        return {"version": VERSION, "emploi": None, "sans": sans, "bout": _bout(con, str(cod), fili or "", titre)}
    c = cells.get(str(cod)) or {}
    g = groupe(fili or "")
    stable = not (fili == "BTS" or e.get("source") == "inserjeunes" or c.get("source") == "inserjeunes")
    emploi = {"stable": stable, "h": e.get("h"), "niveau": e.get("niveau"), "confiance": e.get("confiance")}
    if g == "but":
        emploi["sortants"] = "but"      # owner, 2026-12-27: InserSup follows the leavers (one BUT graduate in three), the ladder learnt them
    if g == "bts":
        emploi["sortants"] = "bts"      # audit 14 (données, 4): InserJeunes follows the leavers only, the ladder learnt them
    if e.get("niveau") == "A":
        val = c.get("e1_licence") if g == "licence" and c.get("e1_licence") is not None else e["e1"]
        emploi.update(kind="publie", valeur=round(val), promo=c.get("promo"), source=c.get("source"))
        # Codex, PR #236: InserSup publishes a licence for the whole university (all disciplines) and a school's level for all its
        # programmes of that level (socle ECARTS « licence_universite »): the page says whose figure it is
        if g == "bts" and (an := _annees_bts(con)):
            emploi["cumul"] = an            # two years pooled by the ministry, never « une seule promotion »
        if g == "licence":
            emploi["portee"] = "universite"
        elif g == "ecoles":
            emploi["portee"] = "ecole"
        if g == "licence" and c.get("e1_licence") is not None:
            # Codex, PR #236: the licence's own horizon, never the minimum pooled with its masters'; a warehouse built before
            # h_licence existed says no month when the horizons were mixed
            emploi["h"] = c.get("h_licence") or (None if c.get("horizons_meles") else e.get("h"))
        if g == "but" or c.get("provisoire"):
            emploi["une_seule"] = True
            emploi["provisoire"] = True
        res = resultat()
        grp = (res or {}).get("groupes", {}).get(g or "", {})
        mine = (res or {}).get("formations", {}).get(str(cod)) or {}
        if g != "but" and not grp.get("reussi"):
            if mine.get("prev") is not None and abs(mine.get("e1", -1) - (val or 0)) < 0.01:
                lo, hi = sorted((round(val), round(mine["prev"])))
                if lo != hi:
                    emploi["plage"] = [lo, hi]
                    ij = (res or {}).get("inserjeunes") or {}     # the pool compared does not overlap: not the publication just before (review)
                    if emploi.get("cumul") and ij.get("affiche") == f"cumul {emploi['cumul']}" and ij.get("precedent"):
                        emploi["cumul_avant"] = ij["precedent"].replace("cumul ", "")
            elif "cumul" not in emploi:
                emploi["une_seule"] = True
        if g == "licence" and c.get("e1_masters") is not None:
            m = {"valeur": round(c["e1_masters"]), "n_masters": c.get("n_masters"), "h": c.get("h_masters")}
            gm = (res or {}).get("groupes", {}).get("licence_master", {})
            pm = mine.get("master") or {}
            if not gm.get("reussi") and pm.get("prev") is not None and abs(pm["e1"] - c["e1_masters"]) < 0.01:
                lo, hi = sorted((round(c["e1_masters"]), round(pm["prev"])))
                if lo != hi:
                    m["plage"] = [lo, hi]
            emploi["master"] = m
    else:
        bas, haut = e.get("bas"), e.get("haut")
        if bas is None or haut is None:
            return None
        emploi.update(kind="estime", bas=max(0, round(bas)), haut=min(100, round(haut)), famille=e.get("famille"),
                      voie=e.get("voie"))
        if g == "licence":
            lr = ((licence_resultat() or {}).get("formations") or {}).get(str(cod)) if e.get("famille") == "licence" else None
            if lr and lr.get("bas") is not None and lr.get("haut") is not None:
                # v49: the licence's range on its leavers alone (level C refit on e1_licence, or v13's level D on Céreq leavers)
                emploi.update(bas=max(0, round(lr["bas"])), haut=min(100, round(lr["haut"])), niveau=lr["niveau"],
                              confiance=lr.get("confiance"), h=lr.get("h"), sortants=True)
            elif lr is not None:
                return None             # v49: no leavers' figure for this licence (said on the page as « no figure »)
            else:
                # Codex, PR #236: before v49's file, the ladder's licence model (v13) learnt the socle's pooled E1: said
                emploi["portee"] = "licence_master"
    return {"version": VERSION, "emploi": emploi, "bout": _bout(con, str(cod), fili or "", titre)}
