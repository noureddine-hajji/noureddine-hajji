"""Robustesse 2035 of a FORMATION, read as one of three messages or a silence (pre-registration v62, frozen before this code:
`docs/robustesse/preenregistrement-v62.md`, SHA-256 in `methode_robustesse.PREENREGISTREMENT`). The score of a JOB does not move.

Step A, not judged (`non_calcule`): a licence or L.AS (`masters`), a family link (`apres_etudes`), fewer than 3 DISTINCT scored
jobs unless the diploma is made for one profession (`peu_de_metiers`). Step B, a clear message (`favorable`, `regarder`), needs
ALL FOUR: the formation is in the top or bottom 30 % of the formations' own blocks; it stays there in 80 % of 2,000 weight draws;
it stays there in each of six named readings; the raw exposure AND the demand of its jobs are both on the right side of the median
formation (each clause of the sentence a student reads is true). Step C, `pas_net`: `milieu` or `partage`. The OECD reading is
DISPLAYED (`ocde_confirme`), it never decides.

The draws' law, the readings and the vectorised model are robustesse_diagnostics' own: nothing is copied. A build-only module
(NumPy): the site reads the stored `message`, `cause` and `ocde_confirme` through robustesse_formation.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import robustesse as RJ
from . import robustesse_diagnostics as RD
from . import robustesse_formation as RF

MESSAGES = ("favorable", "regarder", "pas_net", "non_calcule")
NETS = ("favorable", "regarder")
CAUSES = {"pas_net": ("milieu", "partage"), "non_calcule": ("masters", "apres_etudes", "peu_de_metiers", "hors_comparaison")}
PART = 0.30                          # v62, 2.3 (1): the share of the formations at each end
TIRAGES, TENUE, GRAINE = 2000, 0.80, 2027      # v62, 2.3 (2)
MIN_DISTINCTS = 3                    # v62, 2.2 (3)
MOITIE = 0.50                        # v62, 2.3 (4)
LECTURES = ("exposition_lift", "sans_cedefop", "sans_metiers_2030", "sans_bmo", "sans_aei", "sans_arbitrage")    # all required
CONTROLE = "exposition_ocde"         # displayed only
LICENCES = ("Licence", "Licence_Las")
FAVORABLE, MILIEU, REGARDER = 0, 1, 2
GEL = Path(__file__).resolve().parents[1] / "docs" / "robustesse" / "messages-v62.json"
N_REPRISES, TIRAGES_REPRISE, GRAINE_REPRISES = 500, 100, 5     # the published re-run test (v63, 1: described, never « T3 réussi »)
GARDE_MIN, ASSEMBLAGES_MIN = 0.90, 21      # test A (v62, 5)
N_ISCO, CONF_ALARME = 200, 0.5       # v62, 8: build alarms


# ------------------------------------------------------------------------------------------------------------ places
def places(np, v, poids):
    """(below, above): the share of the formations strictly under / over each value, per column. One row = one job mix, counted as
    many times as it has formations (`poids`); a tie never counts."""
    v = v[:, None] if v.ndim == 1 else v
    o = np.argsort(v, axis=0, kind="stable")
    s = np.take_along_axis(v, o, 0)
    c = poids[o]
    cu = np.cumsum(c, axis=0)
    n = poids.sum()
    neuf = np.ones(s.shape, dtype=bool)
    neuf[1:] = s[1:] != s[:-1]
    fin = np.ones(s.shape, dtype=bool)
    fin[:-1] = neuf[1:]
    sous = np.maximum.accumulate(np.where(neuf, cu - c, 0.0), axis=0)
    jusque = np.minimum.accumulate(np.where(fin, cu, n)[::-1], axis=0)[::-1]
    below, above = np.empty(s.shape), np.empty(s.shape)
    np.put_along_axis(below, o, sous / n, 0)
    np.put_along_axis(above, o, (n - jusque) / n, 0)
    return below, above


def bouts(np, v, poids, part: float = PART):
    """Per value: FAVORABLE (top `part`), REGARDER (bottom `part`) or MILIEU."""
    below, above = places(np, v, poids)
    out = np.full(below.shape, MILIEU, dtype=np.int8)
    out[above >= 1 - part] = REGARDER
    out[below >= 1 - part] = FAVORABLE
    return out


# ------------------------------------------------------------------------------------------------------------ step B
def score_mix(np, mod, r):
    """The weighted mean of the jobs' scores of each job mix, both rounded to 0.1 as every published score. The 9th decimal first:
    two equal means never part on the last bit of a sum (another processor adds in another order)."""
    return np.round(np.round(mod.W @ np.round(r, 1), 9), 1)


def lire(np, mod, w=(RJ.W_IA, RJ.W_DEM), wd=(RJ.W_CED, RJ.W_M2030, RJ.W_BMO), exp=None, tirages: int = TIRAGES,
         graine: int = GRAINE, part: float = PART, publie: bool = True) -> dict:
    """The four conditions of step B on every job mix. `publie`: the central score is the STORED one (what the site says);
    False re-computes it from other central weights or another exposure (the re-run test)."""
    poids = np.bincount(mod.f_map, minlength=len(mod.W)).astype(float)
    exp = mod.exp if exp is None else exp
    ia = mod.ia(exp=exp)
    centre = bouts(np, score_mix(np, mod, mod.s2 if publie else mod.jobs(ia, w=w, wd=wd)), poids, part)[:, 0]
    rng = np.random.default_rng(graine)
    tenu, tient_milieu = np.zeros(len(mod.W)), np.zeros(len(mod.W))
    for debut in range(0, tirages, RD.CHUNK):
        n = min(RD.CHUNK, tirages - debut)
        wj, wq = RD.tirage_poids(np, rng, w, n), RD.tirage_poids(np, rng, wd, n)
        b = bouts(np, score_mix(np, mod, mod.jobs(ia, w=tuple(wj), wd=tuple(wq))), poids, part)
        tenu += (b == centre[:, None]).sum(1)
        tient_milieu += (b == MILIEU).sum(1)
    lect = {k: bouts(np, score_mix(np, mod, r), poids, part)[:, 0] for k, r in RD.lectures(np, mod, w, wd, exp).items()}
    sources = np.all([lect[k] == centre for k in LECTURES], axis=0)
    mieux_e, moins_e = places(np, -np.round(np.round(mod.W @ exp, 9), 4), poids)
    dem = mod.jobs(ia, w=(0.0, 1.0), wd=wd)
    mieux_d, moins_d = places(np, score_mix(np, mod, dem), poids)
    haut = (mieux_e >= MOITIE) & (mieux_d >= MOITIE)
    bas = (moins_e >= MOITIE) & (moins_d >= MOITIE)
    moities = np.where(centre == FAVORABLE, haut[:, 0], bas[:, 0])
    seuil = TENUE * tirages - 1e-9
    poids_ok = tenu >= seuil
    net = (centre != MILIEU) & poids_ok & sources & moities
    return {"centre": centre, "poids": poids_ok, "sources": sources, "moities": moities, "ocde": lect[CONTROLE] == centre,
            "net": net, "milieu": (centre == MILIEU) & (tient_milieu >= seuil) & sources}


# ------------------------------------------------------------------------------------------------------------ step A
def distincts(ids, jobs: dict) -> int:
    """Scored jobs counted once per set of measures (exposure, augmentation, Cedefop, Métiers 2030, BMO)."""
    return len({json.dumps([(jobs[m].get("composantes") or {}).get(k) for k in
                            ("exposition", "augmentation", "cedefop", "m2030", "tension")])
                for m in ids if (jobs.get(m) or {}).get("score")})


def cause_non_juge(d: dict, fili: str | None, ids, jobs: dict) -> str | None:
    """Step A, first cause that applies. `ids`: the formation's jobs, None when the block does not list them all."""
    if fili in LICENCES:
        return "masters"
    if d.get("methode") == "famille":
        return "apres_etudes"
    n = distincts(ids, jobs) if ids is not None else (d.get("metiers") or {}).get("n_notes") or 0
    return "peu_de_metiers" if n < MIN_DISTINCTS and not RF.metier_seul(d) else None


def _ids(cod: str, d: dict, omega: dict):
    if cod in omega:
        return list(omega[cod])
    m = d.get("metiers") or {}
    p = [i for i, _ in m.get("principaux") or []]
    return p if len(p) == m.get("n") else None


def _pose(d: dict, message: str | None, cause: str | None = None, ocde: bool | None = None) -> None:
    d["message"], d["cause"], d["ocde_confirme"] = message, cause, ocde


def with_message(rows: dict, jobs: dict, omega: dict, fili: dict, diplomes: dict | None = None) -> dict:
    """v62: every scored block's `message`, `cause` and `ocde_confirme` (True / False on a clear message only). omega: each OWN
    block's outlets (robustesse_formation.build's trace); diplomes: an inheriting offer -> the formations of its diploma."""
    for d in rows.values():
        _pose(d, None)
    propres = {c: d for c, d in rows.items() if d.get("score") and d.get("nationaux") and RF.own_block(d) and c in omega}
    if len(propres) < RF.MIN_ECHELLE:                       # a synthetic warehouse, never the real one
        return rows
    import numpy as np
    mod = RD.Model(np, jobs, propres, omega)
    lu = lire(np, mod)
    for cod, i in zip(mod.f_ids, mod.f_map):
        d = rows[cod]
        cause = cause_non_juge(d, fili.get(cod), list(omega[cod]), jobs)
        if cause:
            _pose(d, "non_calcule", cause)
        elif lu["net"][i]:
            _pose(d, "favorable" if lu["centre"][i] == FAVORABLE else "regarder", None, bool(lu["ocde"][i]))
        else:
            _pose(d, "pas_net", "milieu" if lu["milieu"][i] else "partage")
    herites = []
    for cod, d in rows.items():
        if not d.get("score") or d["message"]:
            continue
        if d.get("herite"):
            herites.append(cod)
        else:                                               # a neighbour, an offer's sheet, a certification: never a clear message
            _pose(d, "non_calcule", cause_non_juge(d, fili.get(cod), _ids(cod, d, omega), jobs) or "hors_comparaison")
    for cod in herites:
        lus = {(s.get("message"), s.get("cause"), s.get("ocde_confirme")) for c in (diplomes or {}).get(cod, ()) if (s := rows.get(c))}
        m = lus.pop() if len(lus) == 1 else (None, None, None)       # two answers for one diploma: none is copied
        _pose(rows[cod], *(m if m[0] else ("non_calcule", "hors_comparaison")))
    return rows


# -------------------------------------------------------------------------------------------------- published measures
def _messages(np, mod, lu: dict, juge):
    """The message index of each formation (MILIEU = no clear message), step A applied."""
    return np.where(juge & lu["net"][mod.f_map], lu["centre"][mod.f_map], MILIEU)


def mesures(np, mod, forms: dict) -> dict | None:
    """What the method page publishes: the whole rule re-run with other central weights, then with the OECD's or the LIFT's index
    as the central one, against the stored messages. Never « T3 réussi »: most kept messages are silent by rule."""
    blocs = [forms[c] for c in mod.f_ids]
    if not blocs or any(not b.get("message") for b in blocs):
        return None
    juge = np.array([b["message"] != "non_calcule" for b in blocs])
    ref = np.array([{"favorable": FAVORABLE, "regarder": REGARDER}.get(b["message"], MILIEU) for b in blocs])
    net = ref != MILIEU
    part = lambda ok, qui: RD.r4(ok[qui].mean()) if qui.any() else None  # noqa: E731

    def compare(y):
        ok = y == ref
        return {"meme": part(ok, np.ones(len(ref), bool)), "meme_juges": part(ok, juge), "nets_gardes": part(ok, net),
                "favorables_gardes": part(ok, ref == FAVORABLE), "regarder_gardes": part(ok, ref == REGARDER),
                "opposes": int((np.abs(y.astype(int) - ref.astype(int)) == 2).sum())}
    rng = np.random.default_rng(GRAINE_REPRISES)
    runs, tenus = [], np.zeros(len(mod.W))
    for _ in range(N_REPRISES):
        w = tuple(RD.tirage_poids(np, rng, (RJ.W_IA, RJ.W_DEM), 1)[:, 0])
        wd = tuple(RD.tirage_poids(np, rng, (RJ.W_CED, RJ.W_M2030, RJ.W_BMO), 1)[:, 0])
        lu = lire(np, mod, w, wd, tirages=TIRAGES_REPRISE, graine=int(rng.integers(1_000_000_000)), publie=False)
        y = _messages(np, mod, lu, juge)
        tenus += np.bincount(mod.f_map, (y == ref) & net, len(mod.W))         # never a licence that shares the list: silent, it always « keeps »
        runs.append(compare(y))
    moy = lambda k: (lambda v: RD.r4(sum(v) / len(v)) if v else None)([r[k] for r in runs if r[k] is not None])  # noqa: E731
    out = {"reprises": {**{k: moy(k) for k in runs[0] if k != "opposes"}, "opposes": sum(r["opposes"] for r in runs), "n": N_REPRISES}}
    # v63, 1: two standard errors of the published mean, so a page never reads the seed's noise as a side of the bar
    v = np.array([r["meme_juges"] for r in runs if r["meme_juges"] is not None], float)
    out["reprises"]["marge"] = RD.r4(2 * v.std(ddof=1) / len(v) ** 0.5) if len(v) > 1 else None
    # each clear mix by its first formation: how often its own message comes back
    effectif = np.bincount(mod.f_map, net, len(mod.W))
    premier: dict = {}
    for c, i, n in zip(mod.f_ids, mod.f_map, net):
        if n:
            premier.setdefault(int(i), c)
    out["reprises"]["assemblages"] = {c: RD.r4(tenus[i] / effectif[i] / N_REPRISES) for i, c in sorted(premier.items(), key=lambda kv: kv[1])}
    for cle, nom in RD.INDEX_KEYS:
        lu = lire(np, mod, exp=RD.substituted(np, mod, cle), tirages=500, publie=False)
        out[nom] = compare(_messages(np, mod, lu, juge))
    out["graine_2"] = int((_messages(np, mod, lire(np, mod, graine=1), juge) != ref).sum())
    compte: dict = {}
    for b in blocs:
        k = b["message"] if b["message"] in NETS else b["cause"]
        compte[k] = compte.get(k, 0) + 1
    out.update(n=len(blocs), juges=int(juge.sum()), comptes=dict(sorted(compte.items())),
               assemblages={m: len(set(mod.f_map[ref == i].tolist())) for m, i in (("favorable", FAVORABLE), ("regarder", REGARDER))},
               ocde_non_confirmes=sum(1 for b in blocs if b.get("ocde_confirme") is False))
    return out


def debouches(np, mod) -> dict:
    """The outlets each own formation was read with, one entry per job mix: what a red team, the frozen file and test A need to
    redo the rule from the stored blocks alone."""
    return {"assemblages": [{mod.ids[j]: round(float(ligne[j]), 10) for j in np.flatnonzero(ligne)} for ligne in mod.W],
            "formations": {c: int(i) for c, i in zip(mod.f_ids, mod.f_map)}}


def test_a(gel: dict, forms: dict, campagne=()) -> dict:
    """Test A (v62, 5; v63, 2): the rule replayed on new data (the warehouse's own blocks) against the frozen messages. Only a formation
    ABSENT from the data read has left; one still there without a message has not kept it. campagne: the codes of the latest
    campaign, for a formation still published whose block is gone altogether (no job linked any more)."""
    n = gardes = parties = opposes = 0
    tenus = []
    for a in gel["assemblages"]:
        restent = [(forms.get(c) or {}).get("message") for c in a["formations"] if c in forms or c in campagne]
        ok = sum(m == a["message"] for m in restent)
        n, gardes, parties = n + len(restent), gardes + ok, parties + len(a["formations"]) - len(restent)
        opposes += sum(m in NETS and m != a["message"] for m in restent)
        tenus.append(bool(restent) and ok == len(restent))
    return {"formations": n, "gardees": gardes, "parties": parties, "opposees": opposes, "assemblages_gardes": sum(tenus),
            "assemblages": len(tenus), "bouges": [a["diplomes"][0] for a, t in zip(gel["assemblages"], tenus) if not t],
            "reussi": bool(n) and gardes / n >= GARDE_MIN and sum(tenus) >= ASSEMBLAGES_MIN and not opposes}


def alertes(m: dict | None) -> list[str]:
    """What a build tells the owner, one sentence each (v62, 8; v63, 2): a failed test A, then every alarm that rings. Printed by
    robustesse_diagnostics.build as GitHub warnings; the page of method says a failed test A itself."""
    m, out = m or {}, []
    a = m.get("test_a")
    if a and not a["reussi"]:
        out.append(f"test A raté : {a['gardees']} formations sur {a['formations']} et {a['assemblages_gardes']} assemblages sur {a['assemblages']} gardent "
                   f"leur message, {a['opposees']} passent à l'opposé ({', '.join(a['bouges'][:6])}). Suite à décider : docs/robustesse/preenregistrement-v62.md, section 5")
    dit = {"confiance_basse": "messages nets de confiance basse", "isco_fragiles": "messages nets qui dépendent du code ISCO tiré",
           "entrees": "formations qui reçoivent un message net nouveau", "sorties": "formations qui perdent leur message net gelé"}
    for k, v in (m.get("alarmes") or {}).items():
        if v and k in dit:
            out.append(f"{len(v)} {dit[k]} ({', '.join(v[:10])})")
    return out


def alarmes(np, mod, forms: dict, admis: dict | None = None, gel: Path = GEL) -> dict:
    """v62, 8: what the owner is told at build; no message ever changes for it. admis: code -> (général, techno, pro) admits."""
    nets = [(i, c) for i, c in enumerate(mod.f_ids) if forms[c].get("message") in NETS]
    out = {"confiance_basse": sorted(c for _, c in nets if forms[c]["confiance"]["valeur"] < CONF_ALARME)}
    poids = np.bincount(mod.f_map, minlength=len(mod.W)).astype(float)
    centre = bouts(np, score_mix(np, mod, mod.s2), poids)[:, 0]
    tenu = (bouts(np, score_mix(np, mod, RD.tirage_isco(np, mod, np.random.default_rng(GRAINE), N_ISCO)), poids)
            == centre[:, None]).mean(1)
    out["isco_fragiles"] = sorted(c for i, c in nets if tenu[mod.f_map[i]] < TENUE)
    if gel.exists():
        fige = {c: a["message"] for a in json.loads(gel.read_text(encoding="utf-8"))["assemblages"] for c in a["formations"]}
        now = {c: forms[c]["message"] for _, c in nets}
        out["entrees"] = sorted(c for c in now if fige.get(c) != now[c])
        out["sorties"] = sorted(c for c in fige if (c in forms or c in (admis or {})) and now.get(c) != fige[c])     # still published, its message gone
    if admis:
        tot, reg = [0, 0, 0], [0, 0, 0]
        for c in mod.f_ids:
            for k, v in enumerate(admis.get(c) or ()):
                tot[k] += v or 0
                reg[k] += (v or 0) if forms[c].get("message") == "regarder" else 0
        out["admis_a_regarder"] = {k: RD.r4(r / t) if t else None for k, r, t in zip(("general", "techno", "pro"), reg, tot)}
    return out
