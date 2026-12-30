"""The search: a formation from words, a code or the address of its Parcoursup fiche."""
from __future__ import annotations

from fastapi import BackgroundTasks, HTTPException, Query, Request

from . import admis as ADM
from . import carte_suivie as CSV
from . import analytics as A
from . import metiers as MT
from . import search as S
from .urls import extract_cod_aff_form
from .api_socle import app, _con, _hdrs, rows

SUMMARY_COLS = """fy.session, fy.cod_aff_form, fy.cod_uai, fy.g_ea_lib_vx, fy.ville_etab, fy.fili,
  fy.form_lib_voe_acc, fy.fil_lib_voe_acc, fy.lib_for_voe_ins, fy.lib_comp_voe_ins, fy.acc_tot,
  fy.taux_acces_ens, fy.subwish_flag, fy.low_n_flag, l.lineage_id, l.lineage_confidence, l.lineage_years,
  fy.carto_session, fy.apprentissage, fy.internat, fy.distance, fy.amenag_sport, fy.amenag_art"""


def _warm_search_index():
    """Build the search index in the background as soon as the app loads (it takes ~2 s on a
    cold serverless start), so the student's first search does not pay for it."""
    import threading

    def run():
        try:
            S.get_index(_con().cursor())
        except Exception:  # noqa: BLE001 - warming is best effort; search builds on demand anyway
            pass
        # audit 8 ninth pass: the diploma catalogue (the map's Python layer) is NOT warmed here: its 2.7 s of Python held the
        # GIL while a fresh instance served the home's first requests (CI: no h1 after 2.5 s, red team a11y A4, twice)
    threading.Thread(target=run, daemon=True).start()


@app.get("/api/search")
def search(request: Request, bg: BackgroundTasks,
           q: str = Query(..., min_length=1, max_length=2000), fili: str | None = None,
           academie: str | None = None, selective: bool | None = None, near: str | None = None,
           options: str | None = Query(None, max_length=200, description="comma-separated: " + ",".join(S.OPTIONS)),
           offset: int = Query(0, ge=0, le=20_000), limit: int = Query(40, ge=1, le=200)):
    """Student search: acronyms, places, typos, notes and facets (see suptracker/search.py).
    A pasted parcoursup.fr fiche URL or a bare formation code goes straight to that formation.
    Owner, 2026-11-16: the advanced mode of sprint R3 (filters and a profile read on the server, `avance=true`) is gone: the
    search page reads its keyword from /api/search/codes and filters in the browser. This route takes no profile any more."""
    q = q.strip()
    cod = extract_cod_aff_form(q)
    if q.lower().startswith(("http", "www.")) and not cod:
        raise HTTPException(422, "URL non reconnue : attendu une fiche parcoursup.fr contenant g_ta_cod=…")
    if cod or (q.isdigit() and len(q) <= 9):
        code = CSV.principal(_con().cursor(), cod or q)       # the other number of a formation finds it (independent review)
        res = rows(f"""
          SELECT * EXCLUDE (rn) FROM (
            SELECT {SUMMARY_COLS}, fy.acad_mies,
              row_number() OVER (PARTITION BY l.lineage_id ORDER BY fy.session DESC) AS rn
            FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)
            WHERE l.lineage_id IN (SELECT l2.lineage_id FROM core.lineage l2 WHERE l2.cod_aff_form = ?))
          WHERE rn = 1""", [code])
        return {"mode": "cod_aff_form", "resolved_cod_aff_form": code, "query": q, "results": ADM.mark(_con().cursor(), res),
                "total": len(res), "offset": 0, "limit": limit, "interpretation": [], "notes": [],
                "partial": False, "facets": {}}
    opts = tuple(o for o in (options or "").split(",") if o)
    try:
        res = S.search(_con().cursor(), q, fili=fili, academie=academie, selective=selective, near=near,
                       options=opts, offset=offset, limit=limit)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    res = {**res, "results": ADM.mark(_con().cursor(), res["results"])}   # new dicts: the index documents stay untouched
    if offset == 0:   # pagination is not a new search
        refined = any(v is not None and v != "" for v in (fili, academie, selective, options))  # near = profile
        bg.add_task(A.record, "refine" if refined else "search",
                    {"q": A.clean_query(q), "total": res["total"], "partial": bool(res.get("partial"))},
                    _hdrs(request))
    return res


def keyword_codes(con, q: str, near: str | None = None) -> dict:
    """Owner, 2026-11-15: the search page (list + map) asks the search engine only for the codes its keyword matches, in the
    engine's relevance order (acronyms, places, typos, notes as before); the page applies its place and filters itself, in
    the browser. A pasted fiche URL or a bare code gives that formation (red team RS1 re-derives every answer).
    near (owner, 2026-11-16): the académie of the student's profile; the engine's own rule uses it ONLY between equally
    relevant results (never a filter, never above a better match: red team RS1)."""
    q = q.strip()
    if not q:
        raise HTTPException(422, "Recherche vide : tapez au moins un mot.")
    cod = extract_cod_aff_form(q)
    if q.lower().startswith(("http", "www.")) and not cod:
        raise HTTPException(422, "URL non reconnue : attendu une fiche parcoursup.fr contenant g_ta_cod=…")
    if cod or (q.isdigit() and len(q) <= 9):
        # an older campaign's code or fiche: its formation's latest code through the lineage (the page lists the latest
        # campaign), then the code itself (an apprenticeship offer has no lineage) (Codex)
        code = CSV.principal(con, cod or q)              # the other number of a formation finds it (independent review)
        latest = con.execute("""
            SELECT fy.cod_aff_form FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)
            WHERE l.lineage_id IN (SELECT l2.lineage_id FROM core.lineage l2 WHERE l2.cod_aff_form = ?)
            ORDER BY fy.session DESC, fy.cod_aff_form LIMIT 1""", [code]).fetchone()
        codes = list(dict.fromkeys([*(latest or []), code]))
        return {"query": q, "codes": codes, "interpretation": [], "notes": [], "partial": False,
                "terms": [], "apprentissage": False, "internat": False, "mots": [0] * len(codes)}
    res = S.search(con, q, near=near or None, offset=0, limit=10 ** 6)
    # the engine answers per (formation, campaign): a code is kept once, at its best (first) rank
    codes = list(dict.fromkeys(r["cod_aff_form"] for r in res["results"]))
    lieux = {w for i in res.get("interpretation") or [] if i.get("type") == "lieu" for w in S.fold(i.get("value")).split()}
    return {"query": q, "codes": codes, "interpretation": res.get("interpretation", []),
            # January 2027, sprint 2: the job the words name (places out), told above the results: Parcoursup lists no formation « avocat »
            # a hyphenated place (« Île-de-France », « Seine-Saint-Denis ») is one typed word: dropped when all its words are the place's
            # « maçon » is also read as the town Mâcon: nothing left without the places = the words as typed
            "metiers": MT.nommes(con, " ".join(w for w in q.split() if not (S.fold(w).split() and set(S.fold(w).split()) <= lieux)) or q),
            # lot 1, PR 13: how many of the typed words (places out) each formation's own names carry, one per code in the codes'
            # order; the page puts « tous vos mots » before the distance (Léa: « licence économie gestion » around her town)
            "mots": words_matched(res, q, codes),
            "notes": res.get("notes", []), "partial": bool(res.get("partial")),
            # audit PR 4: what the page matches the apprenticeship offers' names on (the engine's acronyms included), and whether
            # the query named apprenticeship (the page then keeps the formations offered in apprenticeship)
            "terms": either_groups(S.offer_terms(q), res.get("interpretation")), "apprentissage": bool(res.get("apprentissage")),
            # Codex (PR #111): « avec internat » is an option the engine applies to its codes; the page applies it to every row,
            # the apprenticeship offers matched on their names included
            "internat": "internat" in (res.get("options") or [])}


MOTS_FIELDS = ("fili", "fil_lib_voe_acc", "lib_for_voe_ins", "lib_comp_voe_ins", "g_ea_lib_vx")   # never the domain (« Droit-économie-gestion »)


def either_groups(groups: list[list[str]], interp: list | None) -> list[list[str]]:
    """Audit 5 (Yanis): the words the engine read as alternatives (« Au choix : mco ou ndrc », search._either) make ONE group, so
    an apprenticeship offer named after either still matches (« BTS MCO NDRC apprentissage » kept no CFA)."""
    alts = {S.fold(w).strip() for i in interp or [] if i.get("type") == "ou" for w in str(i.get("value") or "").split(" ou ")}
    if len(alts) < 2:
        return groups
    out, merged = [], None
    for g in groups:
        if g and S.fold(g[0]).strip() in alts:
            if merged is None:
                merged = []
                out.append(merged)
            merged.extend(a for a in g if a not in merged)
        else:
            out.append(g)
    return out


def word_groups(q: str, interp: list) -> list[list[str]]:
    """The typed words the page counts (search.offer_terms: a word, or an acronym's own label phrases), a place out."""
    # every word of a recognised place: offer_terms splits « aix en provence » into « aix », « provence » (Codex, PR #123)
    place_words = {w for i in interp or [] if i.get("type") == "lieu" for w in S.fold(i.get("value")).split()}
    return [g for g in either_groups(S.offer_terms(q), interp) if not any(set(a.split()) <= place_words for a in g)]


def words_matched(res: dict, q: str, codes: list[str]) -> list[int]:
    """Per code, the number of word groups found in the padded folded names of its first (best-ranked) result: the
    formation's labels and its establishment's name (never a figure, never a place)."""
    groups = word_groups(q, res.get("interpretation"))
    first = {}
    for r in res["results"]:
        first.setdefault(r["cod_aff_form"], r)
    out = []
    for c in codes:
        r = first[c]
        text = f" {S.fold(' '.join(str(r.get(k) or '') for k in MOTS_FIELDS))} "
        out.append(sum(any(a in text for a in g) for g in groups))
    return out


@app.get("/api/search/codes")
def search_codes(request: Request, bg: BackgroundTasks, q: str = Query(..., min_length=1, max_length=200),
                 near: str | None = Query(None, max_length=60)):
    """The keyword of the search page; records the same audience event as /api/search (the typed words only: never `near`,
    the profile's académie that breaks ties between equally relevant results)."""
    d = keyword_codes(_con().cursor(), q, near)
    d["total"] = len(d["codes"])
    bg.add_task(A.record, "search", {"q": A.clean_query(d["query"]), "total": d["total"], "partial": d["partial"]}, _hdrs(request))
    return d
