"""« Je ne sais pas quoi faire » (owner, 2026-12-11): from Onisep's « centres d'intérêt » to the jobs, then to the Parcoursup
diplomas those jobs' studies start from.

Nothing new is measured: a job's interests are the ones its Onisep sheet prints (`core.onisep_metier_interet`), its routes the
ones of its job page (`parcours.py`, the routes that page shows open: `principale`), a family of diplomas a page of
`diplomes.py` (type, mention group), or a whole type when the route is the whole filière (PASS, L.AS, business schools).

One parameter-less answer (`payload`, built once per warehouse); the student's ticks never leave the browser. `lire` is the
reading of a selection, the oracle of the page's twin:

- jobs first (owner): a job carrying ALL the ticked interests comes before one carrying two, then one; equal ones by title;
- families: those of the jobs with the most ticked interests first, then the most SPECIFIC: the share of the selection's jobs
  that start there against the share of all jobs that do (compared as integers, n / base: no rounding, no float);
- a family nearly every job can start from (>= GENERALE of the jobs with a Parcoursup route: engineering schools and their
  prépas) is listed apart, never first;
- audit 11, PR 3: MIN_METIERS keeps the list short and drops the diploma made for ONE job (éducateur de jeunes enfants, orthophoniste).
  The families of a job none of whose families is named are listed too, after the others (`precis`): no job with its own route is silent;
- a job that needs no studies after the bac (`sans_postbac`) has routes too, to go further: listed apart (`apres`), never counted among
  the jobs that start by a Parcoursup diploma;
- a selection whose jobs mostly need no higher studies, or studies outside Parcoursup, says so (`peu`).

Counts of jobs only: never an admission figure, a chance or an advice. National lists (Onisep, ODbL)."""
from __future__ import annotations

import functools
import json
from urllib.parse import quote, urlencode

from . import carte as CA
from . import diplomes as D
from . import metiers as MT
from . import parcours as PA
from .onisep import fold

CHOIX_MAX = 3            # interests ticked at once
GENERALE = 0.15          # a family >= 15 % of the jobs with a route start from: listed apart
MIN_METIERS = 3          # a family is named from 3 jobs of the selection...
PETIT = 12               # ...unless the selection has fewer than 12 jobs with a route (then every family is shown)
PEU = 0.25               # under a quarter of the selection's jobs have a Parcoursup route: said
LISSAGE = 10             # audit 8 fourth pass (owner: « je te laisse évaluer le meilleur ordre »): a family's share of matching jobs
                         # is read as n_tier / (its jobs + 10), so a family of 1 to 5 jobs no longer leads on one or two jobs
VARIANTES = ("Double licence", "Licence Accès Santé (L.AS)")   # reached through the licence's own page, never a family
_PAYLOAD: dict = {}


def type_link(d: str) -> str:
    """The search page with a whole type ticked (the shared-search link, as diplomes.carte_link without a group)."""
    return "/#/recherche/" + quote(urlencode([("d", d)]), safe="")


_FAM: dict = {}


def _familles(con) -> tuple[dict, dict, dict, dict]:
    """Read once per warehouse: two pages ask for it (the interests, the jobs after each diploma)."""
    return CA.once(_FAM, CA._fingerprint(con), lambda: _lire_familles(con))


def _lire_familles(con) -> tuple[dict, dict, dict, dict]:
    """({entry: [family key]}, {family key: its row}). A family key is (type, group) or (type, None) for a whole type."""
    cat = D._cat(con)
    session, by_cod = cat["session"], cat["by_cod"]
    types = {t["diplome"]: t for t in D.catalogue(con)["types"]}
    rows: dict = {}

    def fam(d: str, g: str | None):
        if (d, g) not in rows:
            if g is None:
                rows[(d, g)] = {"diplome": d, "groupe": None, "nom": types[d]["dnom"], "url": "/diplomes", "recherche": type_link(d),
                                "n_formations": types[d]["n"]}
            else:
                p = cat["pages"][cat["by_label"][(d, g)]]
                rows[(d, g)] = {"diplome": d, "groupe": g, "nom": D.name(p), "url": D.url(*p["slug"]),
                                "recherche": D.carte_link(d, g), "n_formations": p["n"]}
        return (d, g)

    of, info, codes = {}, {}, {}
    for entree, lab, places in con.execute("SELECT entree, libelle, places FROM core.parcours_entree ORDER BY 1").fetchall():
        sql, args = PA.entry_codes_sql(entree)
        cods = [r[0] for r in con.execute(sql, [session] + args).fetchall()]
        info[entree], codes[entree] = {"libelle": lab, "places": places}, frozenset(cods)
        pages = [(p["diplome"], p["groupe"]) for c in sorted(cods) for p in by_cod.get(c, [])]
        whole = entree.startswith("ps:") and entree.count(":") == 1
        if whole:                                   # the whole filière: one family, its type (every code is of that type)
            ds = sorted({d for d, _g in pages})
            of[entree] = [fam(ds[0], None)] if len(ds) == 1 else []
        else:
            of[entree] = [fam(d, g) for d, g in dict.fromkeys(pages) if d not in VARIANTES]
    # audit 10, PR 3: a route of the newest map (Licence Portail Santé, licence professorat des écoles) is a family too: 38 health jobs
    # had none since PASS and L.AS left the map
    for entree, cods in PA.carte_codes(con)[0].items():
        e = PA.CARTE_ENTREES[entree]
        d, g = e["diplome"], e["groupe"]
        rows[(d, g)] = {"diplome": d, "groupe": g, "nom": e["libelle"], "url": "/diplomes",
                        "recherche": type_link(d) if g is None else D.carte_link(d, g), "n_formations": len(cods)}
        of[entree], info[entree], codes[entree] = [(d, g)], {"libelle": e["libelle"], "places": None}, cods
    return of, rows, info, codes


def _build(con) -> dict:
    cat = MT.catalogue(con)
    if not cat.get("rows") or not PA.ON._has(con, "parcours_metier"):
        return {"interets": [], "familles": [], "metiers": [], "n_parcours": 0, "regles": regles()}
    of, frows, info, codes = _familles(con)
    routes, neuves = {}, PA.carte_codes(con)[0]
    for mid, st, data in con.execute("SELECT met_id, statut, data FROM core.parcours_metier").fetchall():
        # the routes the job page shows open (merged first, then the main ones), never the flags stored before the merge; a route of the
        # newest map is always open there
        rs = PA.servies(st, json.loads(data), neuves)[1]
        ouvertes = [e for e in dict.fromkeys(r["entree"] for r in rs) if e in neuves] + [e for e in PA.open_entries(rs, info, codes) if e not in neuves]
        keys = [k for e in ouvertes for k in of.get(e, [])]
        routes[mid] = list(dict.fromkeys(keys))
    statut = {r[0]: r[7] for r in cat["rows"]}
    used = {k for mid, keys in routes.items() if statut.get(mid) in ("postbac", "sans_postbac") for k in keys}   # a family no job leads to is not served
    order = sorted(used, key=lambda k: (CA.sort_key(frows[k]["nom"]), frows[k]["nom"], k[0], k[1] or ""))
    pos = {k: i for i, k in enumerate(order)}
    metiers, base, base_apres = [], [0] * len(order), [0] * len(order)
    for r in sorted(cat["rows"], key=lambda r: (fold(r[6]), r[0])):   # the reading's own order of equal jobs: the page sorts by index
        mid, statut = r[0], r[7]
        fams = sorted(pos[k] for k in routes.get(mid, [])) if statut == "postbac" else []
        apres = sorted(pos[k] for k in routes.get(mid, [])) if statut == "sans_postbac" else []
        for i in fams:
            base[i] += 1
        for i in apres:
            base_apres[i] += 1
        metiers.append([mid, r[6], statut, list(r[10]), fams, apres])
    n = sum(1 for m in metiers if m[2] == "postbac")
    familles = [[frows[k]["diplome"], frows[k]["groupe"], frows[k]["nom"], frows[k]["url"], frows[k]["recherche"],
                 frows[k]["n_formations"], base[i], bool(n) and base[i] >= GENERALE * n, base_apres[i]] for i, k in enumerate(order)]
    return {"interets": [[lab, cnt] for _i, lab, cnt in cat["interets"]], "familles": familles, "metiers": metiers,
            "n_parcours": n, "regles": regles(),
            "champs": {"familles": ["diplome", "groupe", "nom", "url", "recherche", "n_formations", "n_metiers", "generale", "n_apres"],
                       "metiers": ["id", "titre", "statut", "interets", "familles", "apres"]}}


def regles() -> dict:
    """The constants of the reading, served so that the page's twin never types one."""
    return {"choix_max": CHOIX_MAX, "generale": GENERALE, "min_metiers": MIN_METIERS, "petit": PETIT, "peu": PEU, "lissage": LISSAGE}


def payload(con) -> dict:
    """The parameter-less answer of /api/interets, built once per warehouse."""
    return CA.once(_PAYLOAD, CA._fingerprint(con), lambda: _build(con))


def choix_ok(p: dict, choix) -> list[int] | None:
    """1 to CHOIX_MAX distinct indexes of the served interests, in the order given; None for anything else."""
    if not isinstance(choix, (list, tuple)) or not 1 <= len(choix) <= CHOIX_MAX:
        return None
    if any(type(i) is not int or not 0 <= i < len(p["interets"]) for i in choix) or len(set(choix)) != len(choix):
        return None
    return list(choix)


def lire(p: dict, choix) -> dict | None:
    """The reading of a selection (see the module's rules): {"metiers": [[index, tier]], "familles": [[index, best tier,
    jobs at that tier, jobs]],
    "generales": [[index, n]], "precis" and "apres" (as "familles"), "n_apres": jobs behind "apres", "n_sans": jobs without compulsory studies after the bac, "n": jobs carrying a ticked interest, "n_parcours": those with a Parcoursup route,
    "par_niveau": {tier: jobs}, "peu": bool}. None for an invalid selection."""
    sel = choix_ok(p, choix)
    if sel is None:
        return None
    want = set(sel)
    tiers = [(i, len(want & set(m[3]))) for i, m in enumerate(p["metiers"])]
    hits = [(i, k) for i, k in tiers if k]
    hits.sort(key=lambda x: (-x[1], fold(p["metiers"][x[0]][1]), p["metiers"][x[0]][0]))
    avec = [(i, k) for i, k in hits if p["metiers"][i][2] == "postbac"]
    n_sel = len(avec)

    def compte(jobs, col):                      # family -> [jobs of the selection, best tier, jobs at that tier]
        cnt: dict = {}
        for i, k in jobs:
            for f in p["metiers"][i][col]:
                c = cnt.setdefault(f, [0, 0, 0])
                c[0] += 1
                if k > c[1]:
                    c[1], c[2] = k, 1
                elif k == c[1]:
                    c[2] += 1
        return cnt

    cnt = compte(avec, 4)
    familles, generales = [], []
    for f, (n, tier, n_tier) in cnt.items():
        fam = p["familles"][f]
        if fam[7]:
            generales.append([f, n])
        elif n_sel < PETIT or (n >= MIN_METIERS and n * p["n_parcours"] > fam[6] * n_sel):   # named, and more often than average
            familles.append([f, tier, n_tier, n])

    # the most ticked interests first; then the jobs of that tier against all the jobs that start there, smoothed
    # (n_tier / (base + LISSAGE), compared as a product of integers: exact, the same in the page); then the served order
    def trie(rows, col):
        def cmp(a, b):
            if a[1] != b[1]:
                return b[1] - a[1]
            x, y = a[2] * (p["familles"][b[0]][col] + LISSAGE), b[2] * (p["familles"][a[0]][col] + LISSAGE)
            return (y > x) - (y < x) or a[0] - b[0]
        return sorted(rows, key=functools.cmp_to_key(cmp))

    familles = trie(familles, 6)
    nommees = {x[0] for x in familles}
    muets = {f for i, _k in avec if not nommees & set(p["metiers"][i][4]) for f in p["metiers"][i][4] if not p["familles"][f][7]}
    precis = trie([[f, cnt[f][1], cnt[f][2], cnt[f][0]] for f in muets], 6)
    suite = [(i, k) for i, k in hits if p["metiers"][i][5]]
    apres = trie([[f, c[1], c[2], c[0]] for f, c in compte(suite, 5).items()], 8)
    generales.sort(key=lambda x: x[0])
    par = {}
    for _i, k in hits:
        par[k] = par.get(k, 0) + 1
    return {"metiers": [[i, k] for i, k in hits], "familles": familles, "generales": generales, "precis": precis, "apres": apres,
            "n_apres": len(suite), "n_sans": sum(1 for i, _k in hits if p["metiers"][i][2] == "sans_postbac"), "n": len(hits),
            "n_parcours": n_sel, "par_niveau": par, "peu": bool(hits) and n_sel < PEU * len(hits)}
