"""Sprint 11: "Mes vœux", the student's list of up to 30 formations, read for the CURRENT profile.

Every vœu is placed with the "Mon parcours" engine (journey.stage2, restricted to the listed codes:
the same row as the full type, so the zone here is the zone of "Mon parcours" and of Plan B). The list
is read with fixed rules that only COUNT zones: nothing is multiplied or combined, never a chance of
getting at least one vœu (vœux are not independent and these are past admitted cohorts).

The list itself lives in the student's browser. The page sends the codes and the profile, as
"Mon parcours" and Plan B do; nothing is stored or counted on the server (no analytics event here).
"""
from __future__ import annotations

import re

import duckdb

from . import carte_suivie as CS
from . import doublettes as DB
from . import rapports as RP
from . import voies as VO
from . import semblables as SB
from . import journey as J
from . import planb as PB

MAX_VOEUX = 30                         # Parcoursup: 10 vœux + up to 20 sous-vœux (30 formations max)
CODE = re.compile(r"^\d{1,9}$")
SITUATED = ("securite", "ouvert", "cible", "ambitieux", "hors_profil")
ROW_KEYS = ("cod_aff_form", "etablissement", "ville", "academie", "filiere", "complement", "zone", "uncertain", "large", "hesite", "fiabilite", "pres_seuil",
            "taux_acces_ens", "taux_zone", "taux_zone_source", "taux_acces_all", "serie", "select_form", "rate_fragile", "rare_for_serie",
            "small_cohort", "zero_publie", "plafond", "hors_secteur", "home_academie", "internat", "apprentissage", "distance", "fiche_url",
            "lat", "lon",                      # owner, 2026-11-15: the distance from the profile's town, computed in the browser
            "fili")                            # audit 7 (M. Dubois): the type of diploma, printed before the filière on the list


def reussite_licence(con, serie: str) -> dict | None:
    """audit 11, PR 6: the share of the bacs techno / pro of one cohort who got the licence in 3 or 4 years, France, as the ministry
    prints it (« parcours complet », core.poursuite_national); None for the bac général and on a warehouse without the table."""
    if serie not in ("bt", "bp"):
        return None
    try:
        r = con.execute("""SELECT licence34, cohort FROM core.poursuite_national WHERE source_kind = 'master_chain' AND dim = 'bac' AND code = ?
                           AND licence34 IS NOT NULL ORDER BY cohort DESC LIMIT 1""", [serie]).fetchone()
    except duckdb.CatalogException:
        return None
    return {"taux": r[0], "cohorte": int(r[1])} if r else None


def clean_ids(ids: list[str]) -> list[str]:
    """Codes as sent by the page: trimmed, deduplicated in order. ValueError on a bad code or more than 30."""
    out = []
    for c in ids:
        c = c.strip()
        if not c:
            continue
        if not CODE.match(c):
            raise ValueError("code formation invalide")
        if c not in out:
            out.append(c)
    if len(out) > MAX_VOEUX:
        raise ValueError(f"{MAX_VOEUX} formations au maximum")
    return out


def position(f: dict) -> float | None:
    """'Ta mention ou moins' among the admitted: the bac-série reading when it exists (as Mon parcours)."""
    return f["spos"]["cdf_used"] if f.get("spos") else f.get("cdf")


def evaluate(con, ids: list[str], *, serie: str = "bg", dkey: str | None = None, mention: str = "ab",
             academie: str | None = None, voie: str | None = None, moyenne: float | None = None) -> dict:
    cods = CS.principaux(con, clean_ids(ids))
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    meta = {}
    if cods:
        for cod, tk, fil, etab, ville, capa, contrat in con.execute("""
            SELECT fy.cod_aff_form, r.spe_type_key, fy.fil_lib_voe_acc, fy.g_ea_lib_vx, fy.ville_etab, fy.capa_fin, fy.contrat_etab
            FROM core.formation_year fy
            LEFT JOIN core.taxonomy_link t USING (session, cod_aff_form)
            LEFT JOIN core.taxonomy_rule r USING (rule_id)
            WHERE fy.session = ? AND list_contains(?, fy.cod_aff_form)""", [latest, cods]).fetchall():
            # PR T5: Plan B's paid rule on every row of the list, read or not (planb.paid: one rule, one badge)
            meta[cod] = {"type_key": tk, "filiere": fil, "etablissement": etab, "ville": ville, "capa_fin": capa,
                         "paid": PB.paid({"contrat_etab": contrat})}
        from . import carte as CA            # sprint 1: the town of the point (and of its distance), as the search card prints it
        vcours = CA.ville_cours(con)
        for cod in meta:
            if cod in vcours:
                meta[cod]["ville"] = vcours[cod]
    by_type = {}
    for c in cods:
        if c in meta:          # R9: a formation with no SIES type is read under J.SANS_TYPE (its own published counts)
            by_type.setdefault(meta[c]["type_key"] or J.SANS_TYPE, []).append(c)
    rows = {}
    # audit 8, eighth pass (speed): the whole list in ONE stage 2 query (`types` + `only`): each row is read from its own lineage
    # under its own type, so it is the row of one query per type (red team VT2); measured 0.37 -> 0.06 s for a list of ten
    if by_type:
        tks = sorted(by_type, key=str)
        for f in J.stage2(con, dkey, mention, tks[0], academie, serie=serie, only=[c for t in tks for c in by_type[t]],
                          moyenne=moyenne, voie=voie, types=tks)["formations"]:
            rows[f["cod_aff_form"]] = f
    from . import liste as LI
    abs_ = LI.absentes(con)
    absent = set(abs_["codes"])
    # owner, 2026-12-22: a formation off the newest Parcoursup map keeps its past figures but has NO zone in the student's list, is
    # counted in none, and says why on its own row (`hors_carte` = the map's session); only while that map leads the lists
    parti = abs_["carte_session"] if abs_.get("retirees") else None
    figs = figures(con, [c for c in cods if c in rows], {c: meta[c]["type_key"] for c in meta}, serie=serie, dkey=dkey, voie=voie)
    # audit 10, PR 2: a formation new on the newest map (nouvelle.py): named, NO zone, never counted as a safety; its profile figure
    # is the one its own report or fiche publishes for the next campaign, by the same function as every row
    from . import nouvelle as NV
    neuves = {c: x for c in cods if c not in meta and (x := NV.vue(con, c))}
    nfigs = figures(con, list(neuves), dict.fromkeys(neuves), serie=serie, dkey=dkey, voie=voie) if neuves else {}
    out = []
    for c in cods:
        if c in neuves:
            out.append({**neuves[c], **nfigs[c]})
        elif c not in meta:
            out.append({"cod_aff_form": c, "status": "absente", "zone": None})
        elif c not in rows:
            out.append({"cod_aff_form": c, "status": "non_situable", "zone": None,
                        **{k: meta[c][k] for k in ("filiere", "etablissement", "ville", "capa_fin", "paid")}})
        else:
            f = rows[c]
            out.append({"status": "ok", **{k: f.get(k) for k in ROW_KEYS}, **({"saut": f["saut"]} if f.get("saut") else {}),
                        "complement": PB._view(f, None)["complement"],      # cleaned exactly as Plan B shows it
                        "position": position(f), "paid": meta[c]["paid"],
                        "absente_carte": c in absent,                       # Wave 0 (SC-02): unverified in active map
                        "bounds": f["spos"]["bounds"] if f.get("spos") else None, "capa_fin": meta[c]["capa_fin"],
                        # R5: the average's range among the admits (estimation); audit 8 (second pass): the student's own
                        # bac when its bounds are published (twin of app.js lire's _pm), else every bac with its count
                        "position_moyenne": ({**f["position_serie"], "serie": True} if f.get("position_serie")
                                             else f.get("position") and {**f["position"], "n": f["lec"]["n"]}),
                        "lec": f["lec"],                           # R6: the page re-reads the zone with the average it keeps
                        "type_key": meta[c]["type_key"], **figs[c]})
            if parti and c in absent:
                out[-1].update({"hors_carte": parti, "zone": None, "uncertain": None, "large": None, "hesite": None, "fiabilite": None})
    dater(con, out)
    return {"session": latest, "reussite_licence": reussite_licence(con, serie), "serie": serie, "mention": mention, "moyenne": moyenne, "doublette": dkey, "academie": academie,
            "max": MAX_VOEUX, "voeux": out, "lecture": read_list(out)}


def dater(con, rows: list[dict]) -> None:
    """Audit 10, PR 4: each row of a list carries the next campaign's all-candidates rate (`taux_suivant`), as the search card."""
    sv = RP.taux_suivants(con, [r["cod_aff_form"] for r in rows])
    for r in rows:
        if r["cod_aff_form"] in sv:
            r["taux_suivant"] = sv[r["cod_aff_form"]]


def figures(con, cods: list[str], types: dict, *, serie: str = "bg", dkey: str | None = None, voie: str | None = None) -> dict:
    """{code: {"doublette", "rapport", "semblable"}}: the figure for the student's doublette (bac général) or line (bac techno /
    pro) in each formation, as Mes vœux shows it. R9: the map's list reads the SAME function (one figure everywhere).
    `types`: {code: SIES type key or None}."""
    tks = {types.get(c) for c in cods} - {None}
    groups = DB.for_groups(con, tks) if serie == "bg" and dkey else {}
    # the report of the campaign the site serves when the formation has one, as its page reads it (rehearsal of the 2027
    # switch, 2026-12-13: with no session the lists took a newer, not yet cross-checked report while the page and the zone
    # read the campaign's own: two figures for one question); else its most recent one, its session always said
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]

    report = RP.for_formations(con, cods, latest).get  # without the jury texts; every read below is one for all the codes (PR 13)
    voies = DB.series_many(con, cods)
    proches = SB.pooled(con, cods, dkey) if serie == "bg" and dkey else {}

    def dbl(tk, cod=None):
        """The student's doublette in the formation's NATIONAL group, as a national figure; no trend here. Owner, 2026-12-13:
        no per-formation estimate from it any more (the national ratio was no nearer the published pair lines than the bac
        général access alone, and moved the figure by up to 20 points)."""
        x = DB.pick(groups.get(tk), dkey)
        return {k: v for k, v in x.items() if k != "trend"} if x else None

    def route(cod):
        """The route's estimated access of the latest campaign (doublettes.series, the figure L'essentiel and the search card
        read when nothing is published for the route), with its candidates and proposal rate."""
        t = next((x for x in (voies[cod].get(serie) or {}).get("trend") or [] if x["session"] == latest), {})
        return {"acces": t.get("acces"), "candidats": t.get("candidats"), "taux": t.get("taux")}
    def rapport(cod):
        if serie in ("bt", "bp"):                      # sprint 20: the student's series / specialty row (or the formation's bucket)
            b = report(cod)
            x = VO.pick_voie(b, serie, voie)
            return {"session": b["session"], "source": x["source"], "taux": x["taux"], "confirmes": x["confirmes"],
                    "en_position": x["en_position"], "recoupe": b["recoupe"], "libelle": x["libelle"]} if x else None
        if serie != "bg" or not dkey:
            return None
        b = report(cod)
        x = RP.pick(b, dkey)
        return {"session": b["session"], "source": x["source"], "taux": x["taux"], "confirmes": x["confirmes"],
                "en_position": x["en_position"], "recoupe": b["recoupe"]} if x else None
    def semblable(cod):
        """Where the formation's own report has no bac général table: the estimate from its similar formations' reports."""
        if serie != "bg" or not dkey:
            return None
        b = report(cod)
        if b and (b["doublettes"].get("bg") or []):
            return None
        est = SB.estimate(voies[cod]["bg"], proches.get(cod), dkey)
        return {k: v for k, v in est.items() if k != "trend"} if est else None
    def bg_table(cod):
        """Sprint A4 (elite red team): the session of the formation's own report when it prints a bac général table, the rule
        of L'essentiel (profileRate / ownHasBg): no line for the pair there = said, never an estimate beside it."""
        if serie != "bg" or not dkey:
            return None
        b = report(cod)
        return b["session"] if b and (b["doublettes"].get("bg") or []) else None
    # PR 2 (owner, 2026-12-11): the fiche's PUBLISHED rate of the student's bac route (profil_officiel.route: usable rows of
    # the latest campaign only), which the page puts after the student's own report line and before every estimate
    from . import profil_officiel as PO
    fiche = PO.route(con, cods, serie)
    from . import carte as CA
    lignes = CA.bac_lines(con)

    def rapport_bac(cod):
        """The route's total in the formation's own cross-checked report of the latest campaign (carte.bac_lines, the search
        card's « taux d'accès de ce bac »): published, never the estimate, never a masked table."""
        b = ((lignes.get(cod) or {}).get("bacs") or {}).get(serie)
        return {"taux": b["taux"], "n": b.get("n")} if b and b.get("source") == "rapport" and not b.get("masque") \
            and b.get("taux") is not None else None
    # owner, 2026-12-22: the next campaign's figure first, the very one the zone reads (journey.rates_next); the ministry's latest
    # campaign stays where it is missing. No `recoupe` key: there is nothing to compare it with yet
    nx = J.rates_next(con, cods, latest, serie, dkey, voie)
    de_voie = [(c, x["session"]) for c, x in nx.items() if x and x["source"] == "voie"]
    rapport_suivant = {c: b for s in {s for _c, s in de_voie} for c, b in RP.for_formations(con, [c for c, y in de_voie if y == s], s).items()}

    def suivant(cod):
        x = nx.get(cod)
        if not x:
            return {}
        s, out = x["session"], {"rapport": None, "fiche": None, "rapport_bac": None, "semblable": None, "bg_table": None}
        if x["source"] == "fiche":
            return {**out, "fiche": {"taux": x["taux"], "candidats": x["candidats"], "annee": s, **({"propositions": x["propositions"]} if "propositions" in x else {})}}
        if x["source"] == "rapport_bac":
            return {**out, "rapport_bac": {"taux": round(x["taux"], 1), "n": x["confirmes"], "session": s}, "bg_table": s if serie == "bg" else None}
        lib = None
        if x["source"] == "voie":
            lib = (VO.pick_voie(rapport_suivant.get(cod), serie, voie) or {}).get("libelle")
        return {**out, "bg_table": s if serie == "bg" else None,
                "rapport": {"session": s, "source": "doublette" if x["source"] == "paire" else x["source"], "taux": RP.rate(x["en_position"], x["confirmes"]),
                            "confirmes": x["confirmes"], "en_position": x["en_position"], **({"libelle": lib} if lib else {})}}
    return {c: {"doublette": dbl(types.get(c), c), "rapport": rapport(c), "semblable": semblable(c), "bg_table": bg_table(c),
                "fiche": fiche.get(c), "rapport_bac": rapport_bac(c), "route": route(c), **suivant(c)} for c in cods}


def filet(v: dict) -> bool:
    """Owner, 2026-12-26: « Accès très ouvert » is a safety net in the reading of the list, never a « sécurité solide », and for a
    bac GÉNÉRAL only (of the licences at 90 % or more for the WHOLE bac général, 97 in 100 were still at 70 % or more the next campaign;
    88 for a bac techno, 84 for a bac pro, who keep being told to look for a real sécurité). So a marker read on the line of two
    specialties is a net only where the whole bac's rate reaches 90 % too (`lec.bac`). As a sécurité, it is not read on a small
    cohort, nor against a previous campaign published under the sécurité threshold, nor off the newest map."""
    L = v.get("lec") or {}
    return bool(v.get("serie") == "bg" and v.get("zone") in ("ouvert", "securite") and L.get("ouv") and L.get("chez") and L.get("bac")
                and not L.get("une") and not v.get("small_cohort") and not v.get("absente_carte"))


def read_list(voeux: list[dict]) -> dict:
    """Fixed rules over the zones (counts only, never a combined chance)."""
    z = [v.get("zone") for v in voeux]
    n = {k: z.count(k) for k in (*SITUATED, "indetermine", "non_ouvert")}
    n["non_situe"] = sum(1 for v in voeux if v["status"] not in ("ok", "nouvelle"))
    n["nouvelle"] = sum(1 for v in voeux if v["status"] == "nouvelle")      # audit 10, PR 2: new on the newest map, no zone, said apart
    n["hors_carte"] = sum(1 for v in voeux if v.get("hors_carte"))
    # audit 4 (Yanis) + Wave 0 (SC-02): a safety read on fewer than SMALL_COHORT admits of the student's bac (small_cohort) OR absent from the
    # latest Parcoursup map (absente_carte) is never counted as « sure » or « large » while unverified
    ok = [v for v in voeux if v.get("zone") == "securite" and not v.get("uncertain")
          and not v.get("small_cohort") and not v.get("absente_carte")]
    sure = len(ok)
    large = sum(1 for v in ok if v.get("large"))
    sure_bg = sum(1 for v in ok if v.get("serie") == "bg")
    situated = sum(n[k] for k in SITUATED)
    nets = [v for v in voeux if filet(v)]
    msgs = []
    if voeux:
        if not sure:
            msgs.append(("info", "filet_ouvert") if nets else ("warn", "aucune_securite"))
        if n["hors_carte"]:
            msgs.append(("warn", "hors_carte"))
        if situated and n["ambitieux"] + n["hors_profil"] > situated / 2:
            msgs.append(("warn", "majorite_ambitieuse"))
        if n["hors_profil"]:
            msgs.append(("warn", "hors_profil"))
        if n["non_ouvert"]:
            msgs.append(("warn", "non_ouvert"))
        if n["indetermine"] + n["non_situe"]:
            msgs.append(("info", "non_situe"))
        if situated and not n["cible"] and not n["ouvert"]:          # the marker took the place of a cible
            msgs.append(("info", "aucune_cible"))
        # audit 10, PR 5 (owner, 2026-12-24): ONE solid safety is not enough: its rate falls under 50 % at the next campaign 4 to
        # 10 times in 100, two at once less than once in 100
        if sure == 1:
            msgs.append(("info", "une_seule_securite"))
        if not msgs:
            msgs.append(("info", "equilibree"))
        if sure_bg and not large:
            # owner, 2026-11-19: a sure safety of the bac général exists, but none is « large » (information, never an alert;
            # the nuance is read for the bac général only)
            msgs.append(("info", "aucune_securite_large"))
        if n["nouvelle"]:
            msgs.append(("info", "nouvelle"))
    return {"n": len(voeux), "zones": n, "securite_sure": sure, "solides_codes": [v.get("cod_aff_form") for v in ok], "securite_large": large, "filets": len(nets), "filets_codes": [v.get("cod_aff_form") for v in nets], "situes": situated,
            "messages": [{"niveau": a, "code": b} for a, b in msgs]}


# ---- "Compléter ma liste" (owner, 2026-11-10): when the list has no SURE safety, safety vœux of the same filières ----
# Plan B's rules, restricted to the zone "sécurité" read with certainty: same detailed programme (fil_lib_voe_acc) as a vœu
# of the list, a solid reading (planb.usable), never a formation already listed or of the same concours pool, fee-charging
# private institutions only on request (flagged), at most 2 per establishment, the student's académie first, then the
# distance to the nearest vœu of that filière. Zones of past admitted cohorts, never a chance.
# PR T5 (owner, 2026-12-02 decision 8 and 2026-12-03): a formation taught ENTIRELY at a distance (the cartographie's own
# « à distance » arrangement, harmonize.carto_flags: distance = "totale"; a partly remote one is not) comes LAST, whatever its
# académie or distance; one farther than LOIN_KM from the nearest vœu of its filière AND outside the student's académie (none
# stored = outside) is flagged `loin` (« loin de vos vœux »), never dropped. Page twins: pbOrder(…, remoteLast), loinDe.
SUGG_PER_FILIERE = 3
LOIN_KM = 150   # audit 8 lot B (owner, 2026-12-14): 200 -> 150, and the page folds them behind « Voir quand même »


def remote(f: dict) -> bool:
    return f.get("distance") == "totale"


# owner, 27 December 2026: where a filière of the list has no solid sécurité near the student (every BUT, most BTS for a bac pro, the overseas
# académies), the most reachable formations near them, never called a sécurité: a sécurité on thin figures, a net, then the cibles, by rate. One whose
# fiche caps the candidates of another sector, when the student is one of them, comes after all the others: its rate counts every candidate
ATTEINDRE = ("securite", "ouvert", "cible")


def loin(km: float | None, f_academie: str | None, academie: str | None) -> bool:
    return km is not None and km > LOIN_KM and not (academie and f_academie == academie)


# audit 8 (owner, 2026-12-14): « Économie » and « Économie et gestion » are ONE filière for « Compléter ma liste », and a double
# licence (« Droit, Economie »: two published filière labels joined by « , ») is read under EACH of its two disciplines. A filière's
# keys are its label (aliased), or its two parts when every part is a filière label of its own; two filières are related when their
# keys meet. Zones stay read in each formation's own type (stage 2); nothing else of the rule changes.
FILIERE_ALIAS = {"Economie": "Economie et gestion"}


def filiere_keys(fil: str, singles: set) -> set:
    parts = [x.strip() for x in str(fil or "").split(",")]
    if len(parts) > 1 and all(x in singles for x in parts):
        return {FILIERE_ALIAS.get(x, x) for x in parts}
    return {FILIERE_ALIAS.get(fil, fil)}


DOUBLE_LICENCE = re.compile(r"Double licence\s*-\s*([^/]+?)\s*/\s*([^/]+?)\s*-")


def double_parts(complement: str | None) -> list[str]:
    """Audit 8 sixth pass (Léa, Lyon 1 « Double licence - Mathématiques / Economie - » filed by SIES under Mathématiques alone): the
    two disciplines a double licence's own name gives; « Compléter ma liste » reads it under each part that is a filière label."""
    m = DOUBLE_LICENCE.search(str(complement or ""))
    return [m.group(1).strip(), m.group(2).strip()] if m else []


def related_filieres(con, latest, fil: str) -> dict:
    """{label: set of type keys (None = no SIES type)} of the latest campaign's filières related to `fil` (itself included)."""
    rows = con.execute("""SELECT DISTINCT fy.fil_lib_voe_acc, r.spe_type_key FROM core.formation_year fy
        LEFT JOIN core.taxonomy_link t USING (session, cod_aff_form) LEFT JOIN core.taxonomy_rule r USING (rule_id)
        WHERE fy.session = ? AND fy.fil_lib_voe_acc IS NOT NULL""", [latest]).fetchall()
    singles = {lab for lab, _ in rows if "," not in lab}
    want = filiere_keys(fil, singles)
    out = {}
    for lab, tk in rows:
        if filiere_keys(lab, singles) & want:
            out.setdefault(lab, set()).add(tk)
    out.setdefault(fil, set())
    return out


def _lues(con, plan, listed, dkey, mention, academie, **kw) -> dict:
    """{type key: rows} of the formations « Compléter ma liste » can need: the filières of `plan`, and the list itself."""
    return lues(con, sorted({x for p in plan for x in p[3]}), sorted({t for p in plan for t in p[4]}), listed, dkey, mention, academie, **kw) if plan else {}


def lues(con, labels, types_, listed, dkey, mention, academie, **kw) -> dict:
    """{type key: rows} of the formations of these filières (`labels`) and of these codes (`listed`), in these types: one reading."""
    codes = dict(con.execute(f"""SELECT fy.cod_aff_form, coalesce(r.spe_type_key, '{J.SANS_TYPE}') FROM core.formation_year fy
        LEFT JOIN core.taxonomy_link t USING (session, cod_aff_form) LEFT JOIN core.taxonomy_rule r USING (rule_id)
        WHERE fy.session = (SELECT max(session) FROM core.formation_year) AND list_contains($t, coalesce(r.spe_type_key, '{J.SANS_TYPE}'))
          AND (list_contains($f, fy.fil_lib_voe_acc) OR list_contains($l, fy.cod_aff_form))""", {"t": types_, "f": labels, "l": sorted(listed)}).fetchall())
    out = {}
    for f in J.stage2(con, dkey, mention, types_[0], academie, only=sorted(codes), types=types_, limit=len(codes) + 1, **kw)["formations"]:
        out.setdefault(codes[f["cod_aff_form"]], []).append(f)
    return out


def completer(con, ids: list[str], *, serie: str = "bg", dkey: str | None = None, mention: str = "ab",
              academie: str | None = None, include_paid: bool = False, per_filiere: int = SUGG_PER_FILIERE,
              moyenne: float | None = None, pool: bool = False, voie: str | None = None, plus: bool = False) -> dict:
    """R6 `pool` (owner, 2026-11-12): the page keeps the average, reads the list itself and asks only when its own reading
    finds no sure safety. Per filière, the answer then carries EVERY candidate the rules that do not depend on the average keep
    (same filière, not listed, not the same concours pool as a listed vœu, not closed, not fragile, not a small cohort, a
    published rate), with its reading ingredients, its exact distance to the nearest vœu and its tie-break; the page's twin
    `completerLocal` applies the zone rule (a SURE safety), the paid filter, the order and the caps exactly as below."""
    ev = evaluate(con, ids, serie=serie, dkey=dkey, mention=mention, academie=academie, moyenne=moyenne, voie=voie)
    # audit 8 third pass (Léa): `plus` = the student opened the folded card of a list that has a sure safety already
    # owner, 2026-12-26: a net (« Accès très ouvert ») quiets the alert, not the search: only a solid sécurité does
    needed = True if pool or plus else bool(ev["voeux"]) and not ev["lecture"]["securite_sure"]
    base = {"session": ev["session"], "needed": needed, "include_paid": include_paid, "per_filiere": per_filiere,
            "filieres": [], "hidden_paid": 0, **({"pool": True} if pool else {})}
    if not needed:
        return base
    from . import liste as LI
    absent = set(LI.absentes(con)["codes"])
    listed = {v["cod_aff_form"] for v in ev["voeux"]}
    # audit 8 eleventh pass (Léa m1): « Distance au plus proche de vos vœux, toutes filières » measured only the vœux of the
    # suggestion's filière (Saint-Étienne at 50 km, 3 km from her BUT GEA there): every placed vœu counts
    placed = [v for v in ev["voeux"] if v.get("status") in ("ok", "nouvelle") and v.get("lat") is not None and v.get("lon") is not None]
    groups = {}
    for v in ev["voeux"]:
        if v["status"] == "ok" and v.get("filiere"):
            groups.setdefault((v.get("type_key") or J.SANS_TYPE, v["filiere"]), []).append(v["cod_aff_form"])
    # audit 11, PR 4: a formation new on the newest map was skipped without a word: it reads the published filière its name joins (a
    # LPS the licence of its mention); with none, the page says so (`sans_filiere`)
    from . import nouvelle as NV
    for v in ev["voeux"]:
        if v["status"] != "nouvelle":
            continue
        fil = NV.filiere(con, v["cod_aff_form"])
        if fil:
            groups.setdefault((fil[1] or J.SANS_TYPE, fil[0]), []).append(v["cod_aff_form"])
        else:
            base.setdefault("sans_filiere", []).append({k: v.get(k) for k in ("cod_aff_form", "formation", "etablissement")})
    hidden = hidden_acces = 0
    # load test of 26 December 2026: only the formations of the related filières are read, all groups in ONE reading. The whole type
    # of each was (every licence in France for one licence of the list): 1.3 s of a processor. A row read alone is the row of its type (V2)
    plan = []
    for (tk, fil), mine in groups.items():
        # R9: a formation with no SIES type is completed from the untyped formations of its own filière
        # audit 8: plus the related filières (FILIERE_ALIAS, double licences), each read in its own type
        rel = related_filieres(con, ev["session"], fil)
        parts = {x for v in ev["voeux"] if v["cod_aff_form"] in mine for x in double_parts(v.get("complement"))}
        for part in sorted(parts - {fil}):
            more = related_filieres(con, ev["session"], part)
            if len(more) > 1 or part in more and more[part]:   # a published filière label, never a free word of the name
                for lab, tks in more.items():
                    rel.setdefault(lab, set()).update(tks)
        reads = {tk}
        for lab, tks in rel.items():
            reads |= {x or J.SANS_TYPE for x in tks}
        plan.append((tk, fil, mine, rel, reads))
    par_type = _lues(con, plan, listed, dkey, mention, academie, serie=serie, moyenne=moyenne, voie=voie)
    for tk, fil, mine, rel, reads in plan:
        rows = [f for t in sorted(reads, key=lambda x: (x != tk, str(x))) for f in par_type.get(t, ())]
        by_cod = {f["cod_aff_form"]: f for f in rows}
        targets = [by_cod[c] for c in mine if c in by_cod]
        if pool:
            cands = []
            for f in rows:
                if (f["filiere"] not in rel or f["cod_aff_form"] in listed or f["cod_aff_form"] in absent
                        or any(PB.same_pool(t, f) for t in targets)
                        or f["lec"]["ferme"] or f.get("rate_fragile") or f.get("small_cohort") or f.get("taux_acces_ens") is None):
                    continue
                kms = [PB.haversine_km((t.get("lat"), t.get("lon")), (f.get("lat"), f.get("lon"))) for t in placed]
                kms = [k for k in kms if k is not None]
                cands.append(PB._pool_view(f, min(kms) if kms else None))
            fili = next((t.get("fili") for t in [*targets, *(f for f in rows if f["filiere"] == fil)] if t.get("fili")), None)
            base["filieres"].append({"filiere": fil, "fili": fili, "type_key": tk, "pour": mine, "candidates": cands})
            continue
        pool_, sous, payants = [], [], 0
        for f in rows:
            if f["filiere"] not in rel or f["cod_aff_form"] in listed or f["cod_aff_form"] in absent or not PB.usable(f):
                continue
            sure = f["zone"] == "securite" and not f["uncertain"]
            if not sure and f["zone"] not in ATTEINDRE:
                continue
            if any(PB.same_pool(t, f) for t in targets):
                continue
            kms = [PB.haversine_km((t.get("lat"), t.get("lon")), (f.get("lat"), f.get("lon"))) for t in placed]
            kms = [k for k in kms if k is not None]
            if PB.paid(f) and not include_paid:
                hidden += sure
                payants += not sure and not loin(min(kms) if kms else None, f.get("academie"), academie)
                continue
            (pool_ if sure else sous).append((f, min(kms) if kms else None))
        pool_.sort(key=lambda x: (1 if remote(x[0]) else 0, 0 if academie and x[0]["academie"] == academie else 1,
                                 x[1] if x[1] is not None else float("inf"), PB._tiebreak(x[0]["cod_aff_form"])))
        out, per_etab = [], {}
        for f, km in pool_:
            key = (f["etablissement"], f["ville"])
            if per_etab.get(key, 0) >= PB.MAX_PER_ETABLISSEMENT:
                continue
            per_etab[key] = per_etab.get(key, 0) + 1
            out.append({**PB._view(f, "securite", km), "loin": loin(km, f.get("academie"), academie)})
            if len(out) >= per_filiere:
                break
        fili = next((t.get("fili") for t in [*targets, *(f for f in rows if f["filiere"] == fil)] if t.get("fili")), None)     # "Informatique" is a licence AND a BUT
        base["filieres"].append({"filiere": fil, "fili": fili, "type_key": tk, "pour": mine, "n_candidates": len(pool_),
                                 "formations": out})
        if all(f["loin"] for f in out):
            hidden_acces += payants        # the « établissements privés payants » box then opens on them too
            sous = [x for x in sous if not loin(x[1], x[0].get("academie"), academie)]
            sous.sort(key=lambda x: (1 if x[0].get("hors_secteur") else 0, 1 if remote(x[0]) else 0, ATTEINDRE.index(x[0]["zone"]), -(PB._tz(x[0]) or 0),
                                     x[1] if x[1] is not None else float("inf"), PB._tiebreak(x[0]["cod_aff_form"])))
            pres, per_etab = [], {}
            for f, km in sous:
                key = (f["etablissement"], f["ville"])
                if per_etab.get(key, 0) < PB.MAX_PER_ETABLISSEMENT and len(pres) < per_filiere:
                    per_etab[key] = per_etab.get(key, 0) + 1
                    pres.append({**PB._view(f, None, km), "loin": False})
            if pres:
                base["filieres"][-1]["atteignables"] = pres
    base["hidden_paid"], base["hidden_paid_acces"] = hidden, hidden_acces      # solid ones; the reachable ones near, where no solid one is
    dater(con, [f for g in base["filieres"] for f in [*g.get("formations", g.get("candidates", [])), *g.get("atteignables", [])]])      # `candidates`: the pool the page reads
    return base
