"""« Ce que regarde le jury » (owner, 2026-11-27): the search page's filter on the weights a formation's jury gives to the five
fields of its Parcoursup fiche (« Critères généraux d'évaluation »), as the LIVE fiche prints them (grilles.py, core.fiche_champ).

- The weights are PUBLISHED values (one per field, the five summing to 100 on every verified grid); a field the grid does not
  list weighs 0 (the jury does not count it). Never a score, a ranking or a chance: a filter only, the list is never sorted by it.
- FIVE levels per field (owner, 2026-11-28; three before), « Très peu », « Peu », « Moyennement », « Beaucoup », « Énormément », cut
  by a FIXED rule measured on the grids of the fiches' campaign (never typed): four cut points c1 < c2 < c3 < c4 taken from GRID =
  1 and the multiples of 5 (read at a glance: « moins de 15 % »; a cut at 1 makes « 0 % », the field the fiche does not count, a
  level of its own), every band at least a twentieth of the grids (MIN_BAND), the five bands nearest to a fifth each (lower limit
  in, upper out); ties: the smallest cut points. Each field has its own cut points: they differ a lot (engagement: 28 % of the
  grids give it 0 %, a quarter 5 %, a quarter 10 %; results: half give 30 % or more). The level keys are n1..n5 (the three-level
  keys of a stored selection are dropped, never re-read with another meaning).
- A formation whose fiche publishes no verified grid has no level: the page says how many such formations a ticked level leaves out.
Red team `redteam_jury.py` (JU1-JU8).
"""
from __future__ import annotations

# (key, the field as the fiche prints it, the page's words)
CHAMPS = (("res", "Résultats scolaires", "Résultats scolaires"),
          ("eng", "Engagement et activités", "Engagement et activités"),
          ("mot", "Motivation", "Motivation"),
          ("se", "Savoir-être", "Savoir-être"),
          ("met", "Méthodes de travail", "Méthodes de travail"))
LEVELS = ("n1", "n2", "n3", "n4", "n5")
WORDS = ("Très peu", "Peu", "Moyennement", "Beaucoup", "Énormément")


def weights(con) -> dict[str, list[int]]:
    """{code: [weight of each field of CHAMPS]} for every formation with a verified grid (a field not listed = 0)."""
    try:
        rows = con.execute("""SELECT c.cod_aff_form, c.champ, c.poids FROM core.fiche_champ c
            JOIN core.fiche_grille g ON g.cod_aff_form = c.cod_aff_form AND g.grille""").fetchall()
    except Exception:  # noqa: BLE001 - a warehouse built without the fiches: no grid, no filter
        return {}
    idx = {name: i for i, (_, name, _) in enumerate(CHAMPS)}
    out: dict[str, list[int]] = {}
    for cod, champ, poids in rows:
        if champ in idx and poids is not None:
            out.setdefault(cod, [0] * len(CHAMPS))[idx[champ]] = int(poids)
    return out


def of_codes(con, codes: list[str]) -> dict[str, list[int]]:
    """Sprint A6 (owner, 2026-12-06): the published weights of a list's formations only (same rule as `weights`: a verified grid,
    a field not listed = 0); a formation without a verified grid is absent."""
    if not codes:
        return {}
    try:
        rows = con.execute(f"""SELECT c.cod_aff_form, c.champ, c.poids FROM core.fiche_champ c
            JOIN core.fiche_grille g ON g.cod_aff_form = c.cod_aff_form AND g.grille
            WHERE c.cod_aff_form IN ({",".join("?" * len(codes))})""", list(codes)).fetchall()
    except Exception:  # noqa: BLE001 - a warehouse built without the fiches
        return {}
    idx = {name: i for i, (_, name, _) in enumerate(CHAMPS)}
    out: dict[str, list[int]] = {}
    for cod, champ, poids in rows:
        if champ in idx and poids is not None:
            out.setdefault(cod, [0] * len(CHAMPS))[idx[champ]] = int(poids)
    return out


STEP = 5                                 # cut points are 1 or multiples of 5 %
GRID = (1,) + tuple(range(STEP, 100, STEP))
MIN_BAND = 0.05                          # no band under a twentieth of the grids (else the field gets no filter)


def cuts(values: list[int]) -> tuple[int, ...] | None:
    """The fixed rule: len(LEVELS) - 1 cut points from GRID, increasing, minimising the largest gap of the bands to an equal share;
    ties: the smallest cut points (first in lexicographic order). None when no choice leaves every band at least MIN_BAND of the
    values."""
    import bisect
    from itertools import combinations
    n = len(values)
    if n == 0:
        return None
    srt = sorted(values)
    below = {v: bisect.bisect_left(srt, v) for v in GRID}          # how many values are < v
    k, share, best = len(LEVELS), 1 / len(LEVELS), None
    for cs in combinations(GRID, k - 1):
        b = [0] + [below[c] for c in cs] + [n]
        parts = [b[i + 1] - b[i] for i in range(k)]
        if min(parts) < MIN_BAND * n:
            continue
        gap = max(abs(p / n - share) for p in parts)
        if best is None or gap < best[0] - 1e-12:
            best = (gap, cs)
    return tuple(best[1]) if best else None


def level(v: int | None, c: tuple[int, ...] | list | None) -> str | None:
    """The level of a weight (lower limit in, upper out); twin `juryLevel` in app.js."""
    if v is None or not c:
        return None
    return LEVELS[sum(1 for x in c if v >= x)]


def labels(c: tuple[int, ...]) -> dict[str, str]:
    """Each band in words: « 0 % » (a cut at 1), « moins de a % », « de a à b-1 % » (« a % » for one value), « d % ou plus »."""
    out = {}
    edges = [0, *c, None]
    for i, lv in enumerate(LEVELS):
        lo, hi = edges[i], edges[i + 1]
        if hi is None:
            out[lv] = f"{lo} % ou plus"
        elif lo == 0:
            out[lv] = "0 %" if hi == 1 else f"moins de {hi} %"
        else:
            out[lv] = f"{lo} %" if hi - 1 == lo else f"de {lo} à {hi - 1} %"
    return out


def meta(con) -> dict:
    """What the page reads (META.jury): every field with its cut points, its bands' words and counts, the grids' campaign."""
    w = weights(con)
    try:
        session = con.execute("SELECT max(session) FROM core.fiche_grille WHERE grille").fetchone()[0]
    except Exception:  # noqa: BLE001
        session = None
    champs = []
    for i, (key, name, words) in enumerate(CHAMPS):
        vals = [x[i] for x in w.values()]
        c = cuts(vals)
        if c is None:
            continue
        n = {lv: sum(1 for v in vals if level(v, c) == lv) for lv in LEVELS}
        champs.append({"key": key, "champ": name, "titre": words, "cuts": list(c), "labels": labels(c), "n": n})
    return {"n_grilles": len(w), "session": session, "champs": champs} if champs else {"n_grilles": 0, "session": None, "champs": []}
