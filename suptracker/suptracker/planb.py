"""Plan B: the same programme elsewhere, more accessible for the student's profile.

For a target formation and a student profile (bac series, specialties for bac général, expected
mention, académie), the formations of the *same detailed programme* (fil_lib_voe_acc) and of its related ones (audit 8, fourth
pass: voeux.related_filieres, each read in its own type) are placed
with the "Mon parcours" engine (journey.stage2), and those that are more accessible for this
profile are proposed. Nothing here is a probability: zones and shares describe past admitted
cohorts, exactly as in "Mon parcours".
"""
from __future__ import annotations

import hashlib
import math

from . import journey as J
from . import profil_officiel as PO
from .search import clean_complement, fold

# owner, 2026-12-26: « Accès très ouvert » (journey.tres_ouvert) sits under the sécurité: more open than a cible, never a solid one
ZONE_RANK = {"hors_profil": 0, "ambitieux": 1, "cible": 2, "ouvert": 3, "securite": 4}
SAME_ZONE_ACCESS_GAIN = 15.0      # points of access needed to call a same-zone formation more accessible
MAX_PER_ETABLISSEMENT = 2
# Private institutions outside the state contract may charge substantial fees: never proposed
# unless the student asks for them (and then flagged). Public and "privé sous contrat
# d'association" (state-paid teachers, low or no fees) are always eligible.
PAID_CONTRACTS = ("Privé enseignement supérieur", "Privé hors contrat")
DEFAULT_LIMIT = 6
OUVERT_DEJA = "l'accès à cette licence est déjà très ouvert pour votre profil"      # twin: app.js OUVERT_DEJA
# why no Plan B when the target has no zone: the student read the zone's internal name (« (indetermine) »). Printed after
# « Plan B indisponible : », the same reasons as « Pourquoi cette zone ? » (app.js ZW_NO_ZONE). Twin: app.js PB_SANS_ZONE
SANS_ZONE = {
    "ferme": "d'après ses groupes d'appel publiés, cette formation n'accepte pas votre bac",
    "ferme_bg": "presque aucun admis de cette formation n'a le bac général, ou elle ne l'accepte pas",
    "rare": "les bacheliers généraux sont trop rares dans cette formation pour la comparer à d'autres",
    "fragile": f"moins de {J.MIN_SERIES_CANDIDATES} candidats de votre bac, c'est trop peu pour comparer cette formation à d'autres",
    "mentions": "les mentions au bac des admis ne sont pas publiées pour cette formation",
    "taux": "le taux d'accès de cette formation n'est pas publié",
}


def _tiebreak(cod: str) -> str:
    # attribute-neutral: never favours a name, a size or a selectivity level
    return hashlib.blake2b(f"planb|{cod}".encode(), digest_size=8).hexdigest()


def haversine_km(a: tuple | None, b: tuple | None) -> float | None:
    if not a or not b or None in (*a, *b):
        return None
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))


def _pos(f: dict) -> float | None:
    return f["spos"]["cdf_used"] if f.get("spos") else f.get("cdf")


def usable(f: dict) -> bool:
    """A formation can only be proposed if its reading for this profile is solid and it appears on the active map."""
    return (f["zone"] in ZONE_RANK and not f.get("rate_fragile") and not f.get("small_cohort")
            and not f.get("absente_carte") and f.get("taux_acces_ens") is not None and _pos(f) is not None)


# two positions equal up to floating-point noise are equal: the page's twin (whyBetter) computes the same share with another
# libm, and a 1-ulp difference must never decide whether a formation is proposed
POS_EPS = 1e-9


def _tz(f: dict):
    """The access rate the zone was read on (owner, 2026-11-19: the student's pair rate when the formation's own report
    publishes it, else the official rate): Plan B compares the same figure the zones are read on."""
    v = f.get("taux_zone")
    return v if v is not None else f.get("taux_acces_ens")


def sans_zone(t: dict) -> str:
    """The plain sentence of a target without a zone, never the zone's internal name (the order of app.js zoneWhyData)."""
    lec = t["lec"]
    if lec["ferme"]:
        return SANS_ZONE["ferme_bg" if t.get("serie") == "bg" else "ferme"]
    return SANS_ZONE["rare" if lec["rare"] else "fragile" if lec["fragile"] else "taux" if _tz(t) is None else "mentions"]


def why_better(target: dict, c: dict) -> str | None:
    """Why `c` is more accessible than `target` for this profile, or None if it is not."""
    zt, zc = ZONE_RANK.get(target["zone"]), ZONE_RANK[c["zone"]]
    if zt is None:                                  # target not readable: compare nothing
        return None
    if zc > zt and not c["uncertain"]:
        return "zone"
    if zc >= zt and _tz(c) >= (_tz(target) or 0) + SAME_ZONE_ACCESS_GAIN \
            and (_pos(c) or 0) >= (_pos(target) or 0) - POS_EPS:
        return "acces"
    return None


def same_pool(target: dict, c: dict) -> bool:
    """Schools of one concours commun (sous-vœux of a vœu multiple) share a single applicant pool,
    published under the same complement label: one is not an alternative to another."""
    return bool(target.get("subwish_flag") and c.get("subwish_flag")
                and c.get("complement") and c.get("complement") == target.get("complement"))


def paid(f: dict) -> bool:
    return f.get("contrat_etab") in PAID_CONTRACTS


def plan_b(con, cod: str, *, serie: str = "bg", dkey: str | None = None, mention: str = "ab",
           academie: str | None = None, include_paid: bool = False, limit: int = DEFAULT_LIMIT,
           moyenne: float | None = None, pool: bool = False, voie: str | None = None) -> dict:
    """R6 `pool` (owner, 2026-11-12): the page keeps the student's average and reads the zones itself. Instead of the selection,
    the answer carries the target and EVERY candidate the rules that do not depend on the average keep (same filière, not the
    target, not the same concours pool, not closed, no proposal to the bac in the newest fiche left out, not fragile, not a small cohort, a published rate), each with its reading
    ingredients (`lec`), its exact distance and its tie-break; the page's twin `planBLocal` applies the zone rules, the paid
    filter, the order and the caps exactly as below."""
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    row = con.execute("""
        SELECT r.spe_type_key, fy.fil_lib_voe_acc, fy.g_ea_lib_vx, fy.lat, fy.lon
        FROM core.formation_year fy
        LEFT JOIN core.taxonomy_link t USING (session, cod_aff_form)
        LEFT JOIN core.taxonomy_rule r USING (rule_id)
        WHERE fy.cod_aff_form = ? AND fy.session = ?""", [cod, latest]).fetchone()
    if row is None:
        raise LookupError(f"formation {cod} absente de la campagne {latest}")
    type_key, filiere, etab, lat, lon = row
    base = {"cod_aff_form": cod, "filiere": filiere, "session": latest, "serie": serie, "mention": mention, "moyenne": moyenne}
    # audit 8 fourth pass (owner, F1: « je suis tes recommandations »): the related filières too, as « Compléter ma liste » reads
    # them (voeux.related_filieres: FILIERE_ALIAS, a double licence under each discipline), each read in its own type
    from . import voeux as VX
    rel = VX.related_filieres(con, latest, filiere)
    fils = set(rel)
    # R9: a formation with no SIES type (CPES, CMI...) is read with the untyped formations of its own filière AND of the related
    # ones (Codex, PR 232)
    type_key = type_key or J.SANS_TYPE
    types = [type_key, *sorted({x or J.SANS_TYPE for tks in rel.values() for x in tks} - {type_key})]
    # sprint 4 (peak of January): only the formations of these filières are placed, in one reading (voeux.lues), not every formation
    # of the type (3,100 licences for one licence): the rest was thrown away below. A row read alone is the row of its type (R5; V2)
    par_type = VX.lues(con, sorted(rel), types, [cod], dkey, mention, academie, serie=serie, moyenne=moyenne, voie=voie)
    rows = [f for t in types for f in par_type.get(t, [])]
    by_cod = {f["cod_aff_form"]: f for f in rows}
    target = by_cod.get(cod)
    if target is None:
        return {**base, "status": "non_disponible", "reason": "formation absente du positionnement",
                "target": None, "alternatives": []}
    from . import liste as LI
    absent = set(LI.absentes(con)["codes"])
    # owner, 2026-12-27 (« écarte les formations qui n'ont fait aucune proposition en 2026 au type de bac de l'élève du plan B »): never an
    # alternative, whatever its zone; its page, the search and Mes vœux still show it with that zero
    sans_prop = PO.sans_proposition(con, [f["cod_aff_form"] for f in rows], serie)
    # owner, 2026-12-04: « Pourquoi cette zone ? » re-reads the target's zone in the page from the same ingredients as the map
    t_view = {**_view(target, None), "lec": target["lec"]}
    ab = LI.absentes(con)
    if ab.get("retirees") and cod in absent:         # audit 11, PR 1: off the newest map = no zone, on its own page too (voeux.evaluate)
        return {**base, "status": "hors_carte", "alternatives": [], "reason": f"formation absente de la carte {ab['carte_session']}",
                "target": {**t_view, "hors_carte": ab["carte_session"], "zone": None, "uncertain": None, "large": None, "hesite": None,
                           "fiabilite": None, "position": None, "bounds": None}}   # read for the band asked, not for the page's average: none
    if pool:
        here = (lat, lon)
        cands = []
        for c in rows:
            if (c["cod_aff_form"] == cod or c["cod_aff_form"] in absent or c["cod_aff_form"] in sans_prop or c["filiere"] not in fils
                    or same_pool(target, c) or c["lec"]["ferme"]
                    or c.get("rate_fragile") or c.get("small_cohort") or c.get("taux_acces_ens") is None):
                continue
            km = haversine_km(here, (c["lat"], c["lon"]))
            cands.append(_pool_view(c, km))
        return {**base, "status": "pool", "target": _pool_view(target, None), "candidates": cands,
                "include_paid": include_paid, "type_key": type_key, "limit": limit}
    if target["zone"] not in ZONE_RANK:
        return {**base, "status": "non_disponible", "target": t_view, "alternatives": [], "reason": sans_zone(target)}
    if target["zone"] == "securite" and not target["uncertain"]:
        return {**base, "status": "deja_accessible", "target": t_view, "alternatives": [],
                "reason": "la formation visée est déjà un vœu de sécurité pour votre profil"}
    if target["zone"] == "ouvert":
        return {**base, "status": "deja_accessible", "target": t_view, "alternatives": [], "reason": OUVERT_DEJA}
    here = (lat, lon)
    pool, hidden_paid = [], 0
    for c in rows:
        if c["cod_aff_form"] == cod or c["cod_aff_form"] in absent or c["filiere"] not in fils or not usable(c):
            continue
        if same_pool(target, c):
            continue
        if c["cod_aff_form"] in sans_prop:
            continue
        reason = why_better(target, c)
        if reason and paid(c) and not include_paid:
            hidden_paid += 1
            continue
        if reason:
            pool.append((c, reason, haversine_km(here, (c["lat"], c["lon"]))))
    # owner, 2026-12-18 (« Lancer le lot N ainsi que tes recommandations sauf le 9 »): distance first (reverses « académie, then
    # distance »: Léa saw Saint-Étienne, 54 km, before Vienne, 29 km in another académie); the académie stays printed
    pool.sort(key=lambda x: (x[2] if x[2] is not None else float("inf"),
                             -ZONE_RANK[x[0]["zone"]], _tiebreak(x[0]["cod_aff_form"])))
    out, per_etab = [], {}
    for c, reason, km in pool:
        key = (c["etablissement"], c["ville"])
        if per_etab.get(key, 0) >= MAX_PER_ETABLISSEMENT:
            continue
        per_etab[key] = per_etab.get(key, 0) + 1
        out.append(_view(c, reason, km))
        if len(out) >= limit:
            break
    return {**base, "status": "ok" if out else "aucune", "target": t_view, "alternatives": out,
            "n_candidates": len(pool), "hidden_paid": hidden_paid, "include_paid": include_paid,
            "type_key": type_key,
            "reason": None if out else "aucune formation de la même filière n'est plus accessible pour votre profil"}


def complement_of(rec: dict) -> str | None:
    """What tells this formation apart from the others of its programme, as Plan B, Mes vœux AND the formation page show it
    (audit PR 8: one rule, so a student never sees another name for the formation she added). rec carries the SIES columns."""
    out = clean_complement(rec)
    # the parcours that tells two formations of one programme apart is often only in detail_forma
    detail = rec.get("detail_forma")
    if detail and (not out or fold(detail) not in fold(out)):
        out = f"{out} · {detail}" if out else detail
    return out


def complement_fiche(rec: dict) -> str | None:
    """Audit PR 8: the formation page's heading adds the parts of complement_of that its title (lib_for_voe_ins) and its
    establishment (the h1) do not already print, so the parcours Mes vœux and Plan B name is on the page that was added."""
    full = complement_of(rec)
    if not full:
        return None
    seen = (fold(rec.get("lib_for_voe_ins") or ""), fold(rec.get("g_ea_lib_vx") or ""))
    parts = [p for p in full.split(" · ") if p.strip() and not any(fold(p) in s for s in seen)]
    return " · ".join(parts) or None


def _view(f: dict, reason: str | None, km: float | None = None) -> dict:
    keys = ("cod_aff_form", "etablissement", "ville", "academie", "filiere", "complement", "zone", "uncertain", "large", "hesite", "fiabilite", "pres_seuil",
            "taux_acces_ens", "taux_zone", "taux_zone_source", "taux_acces_all", "serie", "internat", "distance", "apprentissage", "fili",
            # audit 8 tenth pass (Inès M1): the published zero reaches « Pourquoi cette zone ? » of the formation page, never an estimate
            "zero_publie", "plafond", "hors_secteur")
    v = {k: f.get(k) for k in keys}
    if f.get("saut"):                                    # owner, 28 December 2026: the two rates « Pourquoi cette zone ? » quotes
        v["saut"] = f["saut"]
    v["small_cohort"] = bool(f.get("small_cohort"))     # PR T4: L'essentiel's zone tile says it, as every page that draws the zone
    v["complement"] = complement_of({"lib_comp_voe_ins": f.get("complement"), "g_ea_lib_vx": f.get("etablissement"),
                                     "fili": f.get("fili"), "fil_lib_voe_acc": f.get("filiere"),
                                     "form_lib_voe_acc": f.get("form_lib_voe_acc"), "detail_forma": f.get("detail_forma")})
    v["contrat_etab"], v["paid"] = f.get("contrat_etab"), paid(f)
    v.update({"position": _pos(f), "bounds": f["spos"]["bounds"] if f.get("spos") else None,
              "why": reason, "km": None if km is None else round(km)})
    return v


def _pool_view(f: dict, km: float | None) -> dict:
    """R6: a formation of a pool answer: Plan B's view, its reading ingredients, its exact distance and its tie-break."""
    return {**_view(f, None, km), "lec": f["lec"], "dist": km, "tb": _tiebreak(f["cod_aff_form"]),
            "small_cohort": bool(f.get("small_cohort")), "rate_fragile": bool(f.get("rate_fragile"))}
