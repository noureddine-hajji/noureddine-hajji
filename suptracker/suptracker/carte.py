"""Sprint "Carte": the formations on an OpenStreetMap map, filtered like the Parcoursup map (latest campaign).

Two levels of diploma, as the owner asked (2026-11-08): the TYPE of diploma (BTS, BUT, Licence, Double licence, CPGE ECG,
CPGE ECT, CPES...) then its MENTION (BUT Science des données, CPGE ECG Mathématiques appliquées + ESH...). Both are read
from the published labels (fili, form_lib_voe_acc, fil_lib_voe_acc, lib_for_voe_ins) by fixed rules (`diplome_of`).

The neutral layer comes from here. The zones (sécurité / cible / ambitieux) are NEVER computed here: `zones` asks
journey.stage2 for the formations' own types with `only=` their codes, so a zone is exactly the one of "Mon parcours",
Plan B and "Mes vœux". The visitor's position is never sent: the "around a town" filter runs in the browser.

Apprenticeship (owner's request, 2026-11-08): SIES publishes no statistics for apprenticeship offers after 2022 (they have
their own codes, absent from the vœux files), so the map adds them from the Parcoursup CARTOGRAPHIE, latest session, as
listed offers only: no zone, no access rate, no "Mes vœux" (which reads SIES rows); the page links to their Parcoursup page.
Their type of diploma and mention are those of the SIES formations that carry the SAME cartographie labels (a vote,
`label_votes`), their académie that of their establishment (UAI), else of their département. Apprenticeship training is free
for the apprentice (Code du travail, art. L6211-1): a private establishment outside State contract is "prive_app", never the
fee-charging "prive" of Plan B's rule.

Merge (owner's request, 2026-11-09): an apprenticeship offer of the SAME establishment (UAI) for the SAME diploma and mention
(the same cartographie labels) as an initial formation of the latest SIES campaign is not listed apart: it is attached to that
formation (`rattachee`), which then carries both labels, "Formation initiale" and "Apprentissage", and the CFA's name and
Parcoursup page. Only the same UAI counts: another establishment of the same town is another school.
"""
from __future__ import annotations

from . import tables as TB

import gzip
import json
import re
import threading
import unicodedata
from collections import Counter

import duckdb

from . import carte_suivie as CS
from . import domaines as DOM
from . import journey as J
from . import planb as PB

FIELDS = ["cod_aff_form", "etablissement", "formation", "ville", "academie", "lat", "lon", "contrat_etab", "select_form",
          "internat", "distance", "amenag_sport", "amenag_art", "taux_acces_ens", "type_key"]


def statut_of(contrat: str | None) -> str:
    """Parcoursup's three kinds of establishment; the fee-charging private ones (Plan B's rule) are 'prive'."""
    if contrat == "Public":
        return "public"
    if contrat in PB.PAID_CONTRACTS:
        return "prive"
    return "contrat"                      # private under contract with the State (and the EESC)


def statut_sies(contrat: str | None, apprentissage) -> str:
    """statut_of, but free for the apprentice: a private SIES formation « en apprentissage » is never under the fee-charging rule."""
    s = statut_of(contrat)
    return "prive_app" if apprentissage and s == "prive" else s


def nom_carte(f: dict) -> dict:
    """What a row of « Où je me situe » (journey.stage2, complete) prints of the search card of the same formation, by the card's own rules
    (_layer): its title, its mention when the title does not say it (carteMentionTail), its parcours, its kind of establishment when it is
    the fee-charging one. Only what would be printed is sent: 3,000 rows an answer."""
    titre = f.get("formation") or f.get("filiere") or ""
    rec = {"lib_comp_voe_ins": f.get("complement"), "detail_forma": f.get("detail_forma"), "g_ea_lib_vx": f.get("etablissement"),
           "lib_for_voe_ins": f.get("formation"), "fili": f.get("fili"), "form_lib_voe_acc": f.get("form_lib_voe_acc"), "fil_lib_voe_acc": f.get("filiere")}
    _, mention = diplome_of(rec["fili"], rec["form_lib_voe_acc"], rec["fil_lib_voe_acc"], rec["lib_for_voe_ins"])
    out = {"formation": titre}
    if mention and mention.lower() not in titre.lower():
        out["mention"] = mention
    if prec := PB.complement_fiche(rec):
        out["precision"] = prec
    if statut_sies(f.get("contrat_etab"), f.get("apprentissage")) == "prive":
        out["statut"] = "prive"
    return out


def statut_carto(types_etab: str | None) -> str | None:
    """The cartographie's three kinds of establishment, for an apprenticeship offer (free for the apprentice)."""
    t = (types_etab or "").strip()
    if t == "Publics":
        return "public"
    if "hors contrat" in t:               # "Privés hors contrat" (older sessions) is outside contract, not under it
        return "prive_app"
    if "contrat" in t:
        return "contrat"
    if t.startswith("Priv"):
        return "prive_app"
    return None


def statut_initiale(types_etab: str | None) -> str | None:
    """The cartographie's kinds of establishment for an INITIAL formation (a new one of the newest map, Codex on PR 288): a private
    establishment outside State contract is the fee-charging "prive" of Plan B's rule, as statut_of says of SIES's « Privé hors
    contrat » and « Privé enseignement supérieur »; never the apprenticeship's free "prive_app"."""
    t = (types_etab or "").strip()
    if t == "Publics":
        return "public"
    if "contrat" in t and "hors contrat" not in t:
        return "contrat"
    if t.startswith("Priv"):
        return "prive"
    return None


def _fold(x: str | None) -> str:
    return unicodedata.normalize("NFKD", x or "").encode("ascii", "ignore").decode().lower().strip()


FICHE_PREFIX = "https://dossierappel.parcoursup.fr/"


def diplome_of(fili: str | None, form: str | None, fil: str | None, lib: str | None) -> tuple[str, str]:
    """(type of diploma, mention) of a formation, from its published labels, by fixed rules."""
    fili, form, fil, lib = fili or "", (form or "").strip(), (fil or "").strip(), (lib or "").strip()
    if re.match(r"(?i)double licence", lib):
        m = re.sub(r"(?i)^double licence\s*-\s*", "", lib).strip(" -")
        return "Double licence", m or fil
    if fili == "BTS":
        return "BTS - BTSA - BTSM", fil
    if fili == "BUT":
        return "BUT", fil
    if fili == "Licence_Las":
        return "Licence Accès Santé (L.AS)", fil
    if fili == "PASS":
        return "PASS - Parcours d'accès spécifique santé", fil or "PASS"
    if form.startswith("LP"):
        return "Licence professionnelle", fil
    if fili == "Licence":
        return "Licence", fil
    if form == "Classe préparatoire économique et commerciale":
        if fil.startswith("ECG"):
            return "CPGE ECG", fil.replace("ECG - ", "", 1)
        if fil.startswith("ECT"):
            return "CPGE ECT", fil.replace("ECT - ", "", 1)
        return "CPGE économique (ENS)", fil
    if form == "Classe préparatoire scientifique":
        return "CPGE scientifique", fil
    if form == "Classe préparatoire littéraire":
        return "CPGE littéraire", fil
    if form == "CPES":
        return "CPES", re.sub(r"^Cycle pluridisciplinaire d'Études Supérieures\s*-\s*", "", fil)
    if form.startswith("CUPGE"):
        return "CUPGE", fil
    rules = [(r"^D\.E secteur sanitaire", "Études de santé (diplômes d'État)"), (r"^D\.E secteur social", "Formations du travail social"),
             (r"écoles d'ingénieurs", "Écoles d'ingénieurs"), (r"écoles de commerce", "Écoles de commerce et de management"),
             (r"^Sciences politiques", "Sciences Po - Instituts d'études politiques"), (r"^(Certificat de Spécialisation|FCIL)", "Certificats de spécialisation et FCIL"),
             (r"^(BPJEPS|DEJEPS)", "Formations aux métiers du sport"), (r"(?i)^Diplôme d'(Université|[EÉé]tablissement)", "Diplômes d'université ou d'établissement"),
             (r"écoles supérieures de cuisine", "Formations aux métiers de l'hôtellerie restauration"),
             (r"^(Mise à niveau|Année préparatoire|Classe préparatoire aux études supérieures)", "Formations préparatoires à l'enseignement supérieur"),
             (r"^(DN MADE|Diplôme National d'Art|Formation des écoles supérieures d'art)", "Formations d'art et de design"),
             (r"^C\.M\.I", "C.M.I - Cursus Master en Ingénierie")]
    for pat, label in rules:
        if re.search(pat, form):
            return label, fil
    return form or fili or "Autre formation", fil


# ---- owner, 2026-11-21: a BUT is classed by its SPECIALTY, its parcours listed apart ----
# The cartographie writes a BUT's mention as the parcours it opens then the specialty, each item « BUT - <name> »
# (« BUT - Marketing digital, e-business et entrepreneuriat,BUT - Techniques de commercialisation »). An apprenticeship offer
# often opens only some parcours of the IUT's initial formation, so its labels differ from it: without this rule it kept the
# raw list as its mention and stayed apart from the initial formation of the same specialty at the same IUT.
BUT_ITEM = re.compile(r",(?=BUT - )")


def but_specialties(con) -> set:
    """The BUT specialties as SIES publishes them in its latest campaign (fil_lib_voe_acc of the BUT rows)."""
    return {r[0] for r in con.execute("""SELECT DISTINCT fil_lib_voe_acc FROM core.formation_year
        WHERE fili = 'BUT' AND fil_lib_voe_acc IS NOT NULL AND session = (SELECT max(session) FROM core.formation_year)""").fetchall()}


def but_specialite(mention_lib: str | None, specialites: set) -> tuple[str, list] | None:
    """(specialty, parcours) of a BUT cartographie mention: every item « BUT - <name> », exactly ONE item a specialty SIES
    publishes, the others its parcours (as printed, spaces normalised, order kept). Anything else: None (labels kept)."""
    items = [" ".join(x.split()) for x in BUT_ITEM.split(mention_lib or "")]
    if not items or not all(x.startswith("BUT - ") for x in items):
        return None
    names = [x[len("BUT - "):] for x in items]
    spec = [x for x in names if x in specialites]
    if len(spec) != 1:
        return None
    return spec[0], [x for x in names if x != spec[0]]


def _has_labels(con) -> bool:
    return TB.has_column(con, "core", "cartographie", "type_formation")


def label_votes(con) -> tuple[dict, dict]:
    """{(type_formation, mention_lib): (type, mention)} and {type_formation: type}: the most frequent reading among the SIES
    formations of the latest campaign that carry these cartographie labels (ties: alphabetical)."""
    rows = con.execute("""SELECT c.type_formation, c.mention_lib, f.fili, f.form_lib_voe_acc, f.fil_lib_voe_acc, f.lib_for_voe_ins
        FROM core.formation_year f JOIN core.cartographie c USING (cod_aff_form)
        WHERE f.session = (SELECT max(session) FROM core.formation_year) AND c.type_formation IS NOT NULL""").fetchall()
    pair, typ = {}, {}
    for tf, fl, *lab in rows:
        dm = diplome_of(*lab)
        pair.setdefault((tf, fl), Counter())[dm] += 1
        typ.setdefault(tf, Counter())[dm[0]] += 1
    best = lambda c: sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]  # noqa: E731
    return {k: best(v) for k, v in pair.items()}, {k: best(v) for k, v in typ.items()}


def _parts(tf: str | None) -> list:
    return [x.strip() for x in (tf or "").split(",") if x.strip()]


def part_votes(con) -> dict:
    """Owner, 2026-11-21: {(type part, mention_lib): (type, mention)} when EVERY SIES formation of the latest campaign whose
    cartographie type LIST contains that part, with that mention label, reads the same. The cartographie files an initial
    formation under several types (« Formations aux métiers de l'hôtellerie restauration,BTS - BTSA - BTSM ») and its
    apprenticeship offers under one (« BTS - BTSA - BTSM »): the whole-label vote misses them. Read only for an offer whose
    labels no SIES formation carries as a whole; a split reading = no entry."""
    rows = con.execute("""SELECT c.type_formation, c.mention_lib, f.fili, f.form_lib_voe_acc, f.fil_lib_voe_acc, f.lib_for_voe_ins
        FROM core.formation_year f JOIN core.cartographie c USING (cod_aff_form)
        WHERE f.session = (SELECT max(session) FROM core.formation_year) AND c.type_formation IS NOT NULL""").fetchall()
    seen: dict = {}
    for tf, fl, *lab in rows:
        dm = diplome_of(*lab)
        for p in _parts(tf):
            seen.setdefault((p, fl), set()).add(dm)
    return {k: next(iter(v)) for k, v in seen.items() if len(v) == 1}


def _type_of(tf: str | None, typ: dict) -> str:
    """A cartographie type no SIES formation carries as a whole: a list "A,B" takes its first part SIES knows, else its
    first part; any other label is kept as published."""
    if tf in typ:
        return typ[tf]
    parts = [x.strip() for x in (tf or "").split(",") if x.strip()]
    return next((typ[x] for x in parts if x in typ), parts[0] if parts else "Autre formation")


_CACHE: dict = {}
# sprint 3 (load test, 2026-11-21): 50 visitors arriving on a fresh server each built the map layer at once (40 of 50 waited
# more than 60 s). Every answer built once per warehouse is now built by ONE request; the others wait for it and share it.
# audit 8 tenth pass (lot X): ONE lock per cache, never one for all: a fresh instance's /api/meta waited 2.7 s behind a zones
# build. Each lock is re-entrant (the layer's answer builds the per-diploma layer it slices: another cache, its own lock).
_LOCKS: dict = {}
_LOCKS_GUARD = threading.Lock()
_MISSING = object()


def _lock_of(cache: dict):
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(id(cache), threading.RLock())


def once(cache: dict, key, build):
    """cache[key], built by build() the first time only, by one request at a time per cache (the others wait, then read it);
    two different caches build at the same time."""
    v = cache.get(key, _MISSING)
    if v is not _MISSING:
        return v
    with _lock_of(cache):
        if key not in cache:
            value = build()
            cache.clear()
            cache[key] = value
        return cache[key]


def _fingerprint(con) -> tuple:
    """The warehouse's identity, computed once per database file (tables.fingerprint; audit 8 ninth pass, lot W)."""
    return TB.fingerprint(con, _fingerprint_now)


def _fingerprint_now(con) -> tuple:
    db = tuple(r[2] for r in con.execute("PRAGMA database_list").fetchall())
    n = con.execute("""SELECT (SELECT count(*) FROM core.cartographie), (SELECT count(*) FROM core.formation_year),
                              (SELECT max(session) FROM core.formation_year)""").fetchone()
    return db + tuple(n)


def apprentissage(con) -> list[dict]:
    """The apprenticeship offers of the latest cartographie session that SIES does not publish (no statistics), each with
    the initial formations it is attached to (`rattachee`: same UAI, same diploma and mention). Cached per warehouse."""
    if not _has_labels(con):
        return []
    return once(_CACHE, _fingerprint(con), lambda: _apprentissage(con))


def _apprentissage(con) -> list[dict]:
    # owner, 2026-12-22 (carte_suivie): from the 2027 map on, the newest map's offers, and while the apprenticeship rule waits
    # the session before's offers the newest map does not list yet (`pas_encore`)
    e = CS.etat(con)
    rows = con.execute(CS.app_rows_sql(e) if e["actif"] else """
        SELECT c.cod_aff_form, c.etab_nom, c.nom_long, c.commune, c.departement, c.etab_uai, c.lat, c.lon, c.types_etab,
               c.type_formation, c.mention_lib, c.internat, c.distance, c.amenag_sport, c.amenag_art, c.fiche_url, c.carto_session,
               false AS pas_encore
        FROM core.cartographie c
        WHERE c.apprentissage AND c.carto_session = (SELECT max(carto_session) FROM core.cartographie)
          AND c.cod_aff_form NOT IN (SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year))
        ORDER BY c.etab_nom, c.cod_aff_form""").fetchall()
    return _offres(con, rows, app=True)


def nouvelles(con) -> list[dict]:
    """owner, 2026-12-22 (carte_suivie): the newest map's initial formations the latest SIES campaign does not publish, read
    like the apprenticeship offers (labels, place, fiche) and listed with no figure. Cached per warehouse."""
    if not _has_labels(con):
        return []
    return once(_NOUV, _fingerprint(con), lambda: _nouvelles(con))


def _nouvelles(con) -> list[dict]:
    """Each with how it came to the map (owner, 2026-12-25: a CPES open since 2022 was called « nouvelle »): `arrivee` = « nouvelle »
    (first listed by the newest map), « code » (the same formation under another code, avant.py), « ouverte » (a session after the
    ministry's) or « deja » (listed before); `depuis` = its first session; and its rate of the campaign after the ministry's, from
    FRAGILE candidates on."""
    from . import avant as AV
    out = _offres(con, [(*r, False) for r in CS.nouvelles_rows(con)], app=False)
    liens, places = AV.liens(con)["avant"], CS.autres_lieux(con)
    arr = CS.arrivees(con, [x["cod_aff_form"] for x in out])
    rates = {}
    if TB.has(con, "core", "rapport"):
        y = CS._latest(con) + 1
        rates = {c: {"taux": round(100 * k / n, 1), "session": y} for c, n, k in con.execute("""SELECT cod_aff_form, confirmes, en_position
            FROM core.rapport WHERE session = ? AND confirmes >= ? AND en_position <= confirmes""", [y, FRAGILE]).fetchall()}
    for x in out:
        c = x["cod_aff_form"]
        kind, y = arr[c]
        if kind != "deja" and liens.get(c, ("",))[0] == "meme":
            kind = "code"
        if kind != "nouvelle":                # « nouvelle » is what the page says by default: the list travels lighter
            x["arrivee"], x["depuis"] = kind, y
        if c in rates:
            x["taux_suivant"] = rates[c]
        if ln := lieu_dit(places.get(c), x["etablissement"], x["ville"]):
            x["lieux"] = ln
    return out


FRAGILE = 20          # CLAUDE.md, product principle 3: under 20 candidates a rate is withheld or said fragile; the card withholds it


def lieu_dit(p: dict | None, etablissement: str | None, *villes: str | None) -> dict | None:
    """What the card and the page add for a formation with several numbers on Parcoursup: the partner its printed name leaves out,
    the towns it does not show yet (`villes`: those printed beside it), the other numbers."""
    if not p:
        return None
    mots = lambda t: " ".join(re.findall(r"[a-z0-9]+", _fold(t)))  # noqa: E731 - « CY - Ecole de Design » is « CY Ecole de Design »
    avec = p["avec"] if p["avec"] and mots(p["avec"]) not in mots(etablissement) else None
    dites = {re.sub(r"\s+arrondissement$", "", mots(v)) for v in villes if v}         # « Paris 5e  Arrondissement » is « Paris 5e »
    return {"avec": avec, "villes": [v for v in p["villes"] if mots(v) not in dites], "codes": p["codes"]}


_NOUV: dict = {}
# owner, 2026-12-22: the 2027 map's « Licence Portail Santé » (LPS), which replaces PASS and L.AS, is a type no SIES campaign
# knows: listed under its own name (the first known part of its type list, « Etudes de santé », would file it with the State
# diplomas of nursing), its mention the one its name prints (« Licence Portail Santé - Psychologie »: Psychologie)
NEW_TYPES = {"LPS - Licence Portail Santé": "Licence Portail Santé (LPS)"}


LAB_SPLIT = re.compile(r",(?=(?:L1|BTS|BTSA|BTSM|BUT) - |D\.E )")
LAB_PREFIX = re.compile(r"^(?:L1|BTS|BTSA|BTSM|BUT) - ")


def lib_carte(label: str | None) -> str:
    """A cartographie mention label no SIES formation carries, written as a student reads it: « L1 - Histoire,L1 - Sociologie »
    is « Histoire / Sociologie », « BTS - X » is « X », a discipline printed twice is said once. Any other label is kept."""
    return " / ".join(dict.fromkeys(LAB_PREFIX.sub("", x).strip() for x in LAB_SPLIT.split(label or "")))


def _groupes(d: str, m: str | None, dom) -> dict:
    """The layer's group keys of an offer or a new formation: `groupe2` too for a double licence, as facets counts it."""
    gs = groupes_of(d, m, dom)
    return {"groupe": gs[0], **({"groupe2": gs[1]} if len(gs) > 1 else {})}


def _offres(con, rows, app: bool) -> list[dict]:
    """Map rows (carte._apprentissage's columns, then pas_encore) read as list items: the diploma and mention the SIES
    formations with these labels carry; an apprenticeship offer also its attached initial formations (`rattachee`)."""
    if not rows:
        return []
    pair, typ = label_votes(con)
    parts = part_votes(con)
    specs = but_specialties(con)
    initial_but: dict = {}                 # (UAI, BUT specialty) -> initial BUT formations of the latest campaign (owner, 2026-11-21)
    for cod, uais, fil in con.execute("""SELECT f.cod_aff_form, list_distinct([f.cod_uai, c.etab_uai]), f.fil_lib_voe_acc
            FROM core.formation_year f JOIN core.cartographie c USING (cod_aff_form)
            WHERE f.session = (SELECT max(session) FROM core.formation_year) AND f.fili = 'BUT'
              AND NOT coalesce(f.apprentissage, false)""").fetchall():
        for u in uais:
            if u:
                initial_but.setdefault((u, fil), set()).add(cod)
    initial: dict = {}                     # (UAI, type label, mention label) -> initial formations of the latest campaign
    initial_part: dict = {}                # (UAI, one part of the type label, mention label) -> {(code, its reading)}
    for cod, uais, tf, fl, *lab in con.execute("""SELECT f.cod_aff_form, list_distinct([f.cod_uai, c.etab_uai]), c.type_formation,
                   c.mention_lib, f.fili, f.form_lib_voe_acc, f.fil_lib_voe_acc, f.lib_for_voe_ins
            FROM core.formation_year f JOIN core.cartographie c USING (cod_aff_form)
            WHERE f.session = (SELECT max(session) FROM core.formation_year) AND c.type_formation IS NOT NULL
              AND NOT coalesce(f.apprentissage, false)""").fetchall():
        dm = diplome_of(*lab)
        for u in uais:
            if u:
                initial.setdefault((u, tf, fl), set()).add(cod)
                for p in _parts(tf):
                    initial_part.setdefault((u, p, fl), set()).add((cod, dm))
    acad_rows = con.execute("""SELECT cod_uai, dep_lib, acad_mies FROM core.formation_year
                               WHERE session = (SELECT max(session) FROM core.formation_year) AND acad_mies IS NOT NULL""").fetchall()
    by_uai, by_dep = {}, {}
    for uai, dep, ac in acad_rows:
        by_uai.setdefault(uai, Counter())[ac] += 1
        by_dep.setdefault(_fold(dep), Counter())[ac] += 1
    top = lambda c: sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] if c else None  # noqa: E731
    out = []
    for (cod, etab, nom, commune, dep, uai, lat, lon, tc, tf, fl, internat, distance, sport, art, fiche, sess, pe) in rows:
        d, m = pair.get((tf, fl)) or parts.get((tf, fl)) or (_type_of(tf, typ), fl or "")
        nt = next((NEW_TYPES[x] for x in _parts(tf) if x in NEW_TYPES), None)
        if nt:                             # a type no SIES campaign knows yet: its own label, the mention its name prints
            d, m = nt, (nom or "").split(" - ", 1)[1].strip() if " - " in (nom or "") else (fl or "")
        if m == fl:                        # no SIES formation carries the label: the map's own words, without its codes
            m = lib_carte(fl)
        if not app and d == "Licence Accès Santé (L.AS)" and not re.search(r"acces sante|l\.?as\b", _fold(nom)):
            d = "Licence"                  # the labels' vote says L.AS, the formation's own name does not (the reform ends the L.AS)
        if not app and d == "Double licence" and "/" in m.split(" - ")[0]:
            m = m.split(" - ")[0].strip()  # its two disciplines, never the parcours of the SIES formation that shares the labels
        att = set(initial.get((uai, tf, fl), ())) if uai and app else set()
        if uai and app:                            # owner, 2026-11-21: same UAI, the offer's type is ONE of the formation's types, same
            att |= {y for y, dm in initial_part.get((uai, tf, fl), ()) if dm == (d, m)}   # mention label, same reading
        bs = but_specialite(fl, specs) if d == "BUT" else None
        if bs:                             # a BUT: its specialty is the mention, attached to the IUT's formation of that specialty
            m = bs[0]
            att |= initial_but.get((uai, m), set()) if uai and app else set()
        out.append({"cod_aff_form": cod, "etablissement": etab or "", "formation": nom or fl or "", "ville": commune or "",
                    "academie": top(by_uai.get(uai)) or top(by_dep.get(_fold(dep))),
                    "lat": None if lat is None else round(lat, 4), "lon": None if lon is None else round(lon, 4),
                    "contrat_etab": tc, "select_form": None, "internat": internat, "distance": distance, "amenag_sport": sport,
                    "amenag_art": art, "taux_acces_ens": None, "type_key": None, "diplome": d, "mention": m,
                    "statut": statut_carto(tc) if app else statut_initiale(tc),
                    "payant": not app and statut_initiale(tc) == "prive", "apprentissage": app, "stats": False, "session_offre": sess,
                    "fiche": fiche if (fiche or "").startswith(FICHE_PREFIX) else None,
                    "parcours": bs[1] if bs else [], "rattachee": sorted(att),
                    **({"pas_encore": True} if pe else {}), **({} if app else {"nouvelle": True})})
    return out


# ---- R10 (owner, 2026-11-13): per formation, the access rate of each bac route and the most represented line among the admits ----
BACS = ("bg", "bt", "bp")
BAC_NAME = {"bg": "bac général", "bt": "bac techno", "bp": "bac pro"}
_LINES: dict = {}


SPE_SHORT = {"MATHS": "Maths", "PC": "Physique-chimie", "SVT": "SVT", "SES": "SES", "HGGSP": "HGGSP", "LLCER": "LLCER", "HLP": "HLP",
             "NSI": "NSI", "SI": "SI", "LLCA": "LLCA", "EPPCS": "EPPCS", "ART": "Arts", "BIOECO": "Biologie-écologie"}


def _line_label(bac: str, libelle: str, dkey: str | None = None) -> str:
    """A report line as a student reads it: bac général 'SES & HGGSP' (short names from the doublette key, else the printed
    label without 'Spécialité'); bac techno 'SERIE · specialty'; bac pro the specialty as printed."""
    if bac == "bg" and dkey and all(p in SPE_SHORT for p in dkey.split("+")):
        return " & ".join(SPE_SHORT[p] for p in dkey.split("+"))
    if bac == "bt":
        from . import voies as VO
        k = VO.voie_key("bt", libelle)
        if k in VO.BT_NAME:
            serie, spe = VO.BT_NAME[k]
            return f"{serie} · {spe}"
        return re.sub(r"^Msgn/\s*", "STMG · ", " ".join(libelle.split()))
    return " ".join(re.sub(r"\s+Spécialité\b", "", libelle).split())


def bac_lines(con) -> dict:
    """{code: {"bacs": {bac: {taux, source, n}}, "majo": {...} | None}} for the latest SIES campaign.
    - Rate per bac: first the rate the formation's Parcoursup fiche publishes for the route (`source` "fiche", PR 2), else
      the formation's own report of that campaign (verified, cross-checked), en_position / confirmes over every
      line of the bac (its "Autres" bucket included): published counts, the Parcoursup fiche's "taux d'accès" of that bac, for
      candidates in terminale in France; a masked table = no figure (`masque`). No report: the site's ESTIMATED access of the
      route (journey.series_access_sql, capped at 100), flagged `source` "estimation" and `fragile` below 20 candidates.
    - Most represented line among the admits (owner): the route with the most admits in the SIES campaign (acc_bg / acc_bt /
      acc_bp; a tie = none), then that route's report line with the most admits (`acceptes`, never the "Autres" bucket); a tie on
      the top = `exaequo`. No report, a masked table or no admits = none."""
    return once(_LINES, _fingerprint(con), lambda: _bac_lines(con))


def _bac_lines(con) -> dict:
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    est = ", ".join(f"{J.series_access_sql(b)}, {J.series_candidates_sql(b)}, fy.prop_tot_{b}" for b in BACS)
    fy = con.execute(f"""SELECT fy.cod_aff_form, fy.acc_bg, fy.acc_bt, fy.acc_bp, {est}
                         FROM core.formation_year fy WHERE fy.session = ?""", [latest]).fetchall()
    has = lambda t: con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = ?", [t]).fetchone()[0]  # noqa: E731
    rows, masked, reports = {}, set(), set()
    if has("rapport") and has("rapport_doublette"):
        rec = "AND r.recoupe" if con.execute("""SELECT count(*) FROM information_schema.columns WHERE table_schema = 'core'
                                                AND table_name = 'rapport' AND column_name = 'recoupe'""").fetchone()[0] else ""
        # a report EXISTS apart from its detail rows: 2,816 cross-checked 2025 reports print no line (every table masked,
        # or no candidate of a bac); they are reports, never "no report" (Codex)
        reports = {c for (c,) in con.execute(f"SELECT DISTINCT r.cod_aff_form FROM core.rapport r WHERE r.session = ? {rec}", [latest]).fetchall()}
        for cod, bac, rang, lib, dkey, autres, conf, pos, acc in con.execute(f"""
                SELECT d.cod_aff_form, d.bac, d.rang, d.libelle, d.doublette_key, d.autres, d.confirmes, d.en_position, d.acceptes
                FROM core.rapport_doublette d JOIN core.rapport r ON r.cod_aff_form = d.cod_aff_form AND r.session = d.session
                WHERE d.session = ? {rec} ORDER BY d.cod_aff_form, d.bac, d.rang""", [latest]).fetchall():
            rows.setdefault(cod, {}).setdefault(bac, []).append((rang, lib, bool(autres), conf or 0, pos or 0, acc or 0, dkey))
        if has("rapport_masque"):
            masked = {(c, b) for c, b in con.execute(f"""SELECT m.cod_aff_form, m.bac FROM core.rapport_masque m
                      JOIN core.rapport r ON r.cod_aff_form = m.cod_aff_form AND r.session = m.session
                      WHERE m.session = ? {rec}""", [latest]).fetchall()}
    # PR 2 (owner, 2026-12-11): the rate the formation's Parcoursup fiche PUBLISHES for the route comes first (usable rows
    # only: printed, the ministry's candidates, at least 20), before the report's total and the estimate
    from . import profil_officiel as PO
    fiche = {b: PO.route(con, [r[0] for r in fy], b, latest) for b in BACS}
    out = {}
    for cod, abg, abt, abp, ebg, nbg, pbg, ebt, nbt, pbt, ebp, nbp, pbp in fy:
        acc, estim, cand = {"bg": abg, "bt": abt, "bp": abp}, {"bg": ebg, "bt": ebt, "bp": ebp}, {"bg": nbg, "bt": nbt, "bp": nbp}
        prop = {"bg": pbg, "bt": pbt, "bp": pbp}
        mine = rows.get(cod, {}) if cod in reports else None
        bacs = {}
        for b in BACS:
            if cod in fiche[b]:
                bacs[b] = {"taux": fiche[b][cod]["taux"], "source": "fiche", "n": fiche[b][cod]["candidats"]}
            elif (cod, b) in masked:
                bacs[b] = {"taux": None, "source": "rapport", "masque": True}
            elif mine is not None and mine.get(b):
                c = sum(x[3] for x in mine[b])
                bacs[b] = {"taux": round(100 * sum(x[4] for x in mine[b]) / c, 1) if c else None, "source": "rapport", "n": c}
            elif mine is not None:
                bacs[b] = {"taux": None, "source": "rapport", "n": 0}          # the report prints no candidate of this bac
            else:                                     # no report: the site's estimated access of the route (journey), flagged
                n = cand[b] or 0
                bacs[b] = {"taux": None if estim[b] is None or not n else round(estim[b], 1), "source": "estimation", "n": n,
                           "fragile": n < J.MIN_SERIES_CANDIDATES}
                if n > 0 and prop[b] == 0:
                    # PR T4 (owner, 2026-12-02): no proposal published for the route's candidates: their published counts and
                    # « rare », never an estimated 0 % (read as « fermée »)
                    bacs[b] = {"taux": None, "source": "publie", "n": n, "zero": True}
        majo = None
        a = {b: (acc[b] or 0) for b in BACS}
        top = max(a.values())
        route = [b for b in BACS if a[b] == top]
        if top > 0 and len(route) == 1 and mine is not None and (cod, route[0]) not in masked:
            lines = [x for x in mine.get(route[0], []) if not x[2] and x[5] > 0]
            if lines:
                best = max(x[5] for x in lines)
                win = [x for x in lines if x[5] == best]
                majo = {"bac": route[0], "libelle": _line_label(route[0], win[0][1], win[0][6]), "acceptes": best,
                        "exaequo": len(win) > 1, "admis_route": a[route[0]]}
        out[cod] = {"bacs": bacs, "majo": majo}
    return out


_SUIVANTS: dict = {}


def suivants(con) -> dict:
    """Owner, 2026-12-22 (« présenter proprement les taux 2026 »): {code: {"taux": {taux, session} | None, "bacs": {bac: {taux,
    source, n, session}}}}, the campaign AFTER the ministry's latest one, by the ministry's own ratio (en_position / confirmes)
    over the counts the formation's report publishes, and per bac the fiche's published rate first. Floors and order =
    journey.rates_next. bac_lines stays the ministry's campaign: the zones' fallback reads it."""
    return once(_SUIVANTS, _fingerprint(con), lambda: _suivants(con))


def _suivants(con) -> dict:
    from . import rapports as RP
    y = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0] + 1
    codes = [c for (c,) in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ?", [y - 1]).fetchall()]
    out: dict = {}
    for b in BACS:
        for cod, x in J.rates_next(con, codes, y - 1, b, None, None).items():
            out.setdefault(cod, {"taux": None, "bacs": {}})["bacs"][b] = {
                "taux": round(x["taux"], 1), "source": "fiche" if x["source"] == "fiche" else "rapport",
                "n": x["candidats"] if x["source"] == "fiche" else x["confirmes"], "session": y,
                **({"propositions": x["propositions"]} if "propositions" in x else {})}
    if TB.has(con, "core", "rapport"):
        for cod, n, k in con.execute("""SELECT cod_aff_form, confirmes, en_position FROM core.rapport
                WHERE session = ? AND confirmes > 0 AND en_position <= confirmes""", [y]).fetchall():
            out.setdefault(cod, {"taux": None, "bacs": {}})["taux"] = {"taux": round(100 * k / n, 1), "session": y, **RP.peu(n)}
    return out


_PAR_FORMATION: dict = {}


def offres_par_formation(con) -> dict:
    """{initial formation code: the apprenticeship offers attached to it (CFA, Parcoursup page)}. Kept per warehouse, as
    `apprentissage` is: every formation page and every column of the comparator built the whole of it again."""
    return once(_PAR_FORMATION, _fingerprint(con), lambda: _offres_par_formation(con)) if _has_labels(con) else {}


def _offres_par_formation(con) -> dict:
    out: dict = {}
    for a in apprentissage(con):
        for cod in a["rattachee"]:
            out.setdefault(cod, []).append({"cod_aff_form": a["cod_aff_form"], "etablissement": a["etablissement"],
                                            "formation": a["formation"], "ville": a["ville"], "fiche": a["fiche"],
                                            "parcours": a["parcours"]})
    return out


def for_formation(con, cod: str) -> list:
    """The apprenticeship offers attached to one initial formation (its page)."""
    return offres_par_formation(con).get(cod, [])


# ---- R9 (owner, 2026-11-12): mentions that name the same thing are grouped by FIXED rules, never by fuzzy matching ----
# Double licence: the unordered pair of disciplines (Maths / Info = Info / Maths), each discipline under one spelling.
# "Economie" and "Economie et gestion" are one discipline, "Gestion" another (owner). Unknown spellings stay as printed.
DL_DISCIPLINE = {
    "economie": "Économie", "economie et gestion": "Économie", "gestion": "Gestion",
    "langues, litteratures et civilisations etrangeres et regionales": "Langues (LLCER)", "llcer": "Langues (LLCER)",
    "langues etrangeres appliquees": "Langues étrangères appliquées (LEA)",
    "mathematiques et informatique appliquees aux sciences humaines et sociales": "MIASHS",
    "physique, chimie": "Physique-chimie", "geographie et amenagement": "Géographie", "geographie": "Géographie",
    "histoire de l'art et archeologie": "Histoire de l'art et archéologie", "lettres, langues": "Lettres",
    "cinema et audiovisuel": "Cinéma", "cinema": "Cinéma", "cinema : pratique et esthetique": "Cinéma",
    "musique et musicologie": "Musicologie", "etudes theatrales": "Études théâtrales", "sciences de l'homme, anthropologie, ethnologie": "Anthropologie, ethnologie",
}
# CUPGE and CPES: one rule per family, read in order on the folded mention (the first that matches wins)
FAMILY_RULES = {
    "CUPGE": [("commerce", "Préparation aux écoles de commerce"), (r"agro|veto|sciences de la vie", "Biologie, préparation agro-véto"),
              (r"lettres", "Lettres"), (r"chimie", "Physique-chimie"),
              (r"informatique|math|physique|mecanique|isima|ingenieur|scientifique", "Maths, physique, informatique"),
              (r".", "Sans précision de discipline")],
    "CPES": [(r"donnees", "Sciences des données"), (r"ingenieur", "Sciences pour l'ingénieur"),
             (r"environnement|ecologique", "Environnement, transition écologique"),
             (r"economie|droit", "Économie, droit, société"), (r"sciences et humanites", "Sciences et humanités"),
             (r"humanites|sciences sociales", "Humanités, sciences sociales"), (r"sciences et societe", "Sciences et société"),
             (r"matiere|sciences de la vie|^sciences$", "Sciences (matière, vie)"), (r".", "Autre CPES")],
}
# Licence and L.AS: only near-duplicates of one national mention
NEAR_DUPLICATES = {"theologie": "Théologie", "theologie catholique": "Théologie", "theologie protestante": "Théologie",
                   "cinema": "Cinéma et Audiovisuel", "cinema et audiovisuel": "Cinéma et Audiovisuel",
                   "histoire de l'art": "Histoire de l'art et archéologie"}


def sort_key(label: str) -> str:
    """Alphabetical order in French: accents and case ignored ("Écoles" sorts with "E", not after "z")."""
    return " ".join(_fold(label).split())


def _dl_discipline(x: str) -> str:
    k = " ".join(_fold(x).split())
    if k in DL_DISCIPLINE:
        return DL_DISCIPLINE[k]
    x = " ".join(x.split())
    return x[:1].upper() + x[1:].lower() if x.isupper() else x


# ---- owner, 2026-11-21: a lighter mention filter. Each formation keeps its own label; only the group it is listed under changes.
# Fixed rules on the published labels, never fuzzy:
#  - a closed list of acronyms the cartographie prints before an offer's title (« DEUST - », « CSA - », « DSP - DSP - ») and its
#    « - en apprentissage » suffix are left out of the GROUP name;
#  - the options of one BTS or certificate share its group (« Métiers de l'audio-visuel opt : … », « Maintenance des systèmes -
#    option A … », « Technico-commercial - Spécialité … »);
#  - a BPJEPS / DEJEPS « Spécialité X - Mention Y » is grouped under its spécialité X;
#  - a professional title « FP - … » under the official NSF domain of its RNCP fiches (domaines.py, core.fp_domaine);
#  - a double licence under EACH of its two disciplines (groupes_of; the layer's « groupe2 »).
GROUP_PREFIX = re.compile(r"^(?:(?:BTSA?|DEUST|CSA?|DSP|BPJEPS|DEJEPS)\s+-\s+)+")
GROUP_SUFFIX = re.compile(r"\s+-\s+en apprentissage$", re.I)
PREFIX_TYPES = ("BTS - BTSA - BTSM", "DEUST", "Certificats de spécialisation et FCIL", "Formations aux métiers du sport",
                "Diplômes d'université ou d'établissement")
OPTION_TYPES = ("BTS - BTSA - BTSM", "Certificats de spécialisation et FCIL", "Formations aux métiers du sport")
OPTION_CUT = re.compile(r"(?:,\s*|\s+-\s*|\s+)(?:option\b|opt\s*[.:])|\s+-\s+Spécialité\s", re.I)
SPORT_SPECIALITE = re.compile(r"^Spécialité\s+(.+?)\s+-\s+Mention\s", re.I)
FP_TYPE = "Formation professionnelle"


def groupes_of(diplome: str, mention: str | None, domaines: dict | None = None) -> list[str]:
    """The group(s) a mention is listed under in the search page's mention filter: one, two for a double licence."""
    m = " ".join((mention or "").split())
    if diplome == "Double licence":        # owner, 2026-11-21: listed under each of its two disciplines
        head = m.split(" - ")[0] if "/" in m.split(" - ")[0] else m
        parts = [p for p in re.split(r"\s*/\s*|\s+-\s+", head) if p.strip()][:2]
        if len(parts) < 2:
            return [m or "Sans précision"]
        return sorted({_dl_discipline(p) for p in parts}, key=sort_key)
    if diplome == FP_TYPE and domaines and m in domaines:
        return [domaines[m]]
    if diplome in FAMILY_RULES:
        f = " ".join(_fold(m).split())
        return [next(label for rx, label in FAMILY_RULES[diplome] if re.search(rx, f))]
    if diplome in ("Licence", "Licence Accès Santé (L.AS)"):
        return [NEAR_DUPLICATES.get(" ".join(_fold(m).split()), m)]
    if diplome == "BUT":                   # owner, 2026-11-21: SIES names some specialties with their parcours: one group
        bp = re.match(r"(.+?)\s+parcours\s+\S", m, re.I)
        return [bp.group(1) if bp else m]
    g = m
    if diplome in PREFIX_TYPES:
        g = GROUP_SUFFIX.sub("", GROUP_PREFIX.sub("", g)).strip() or m
    if diplome in OPTION_TYPES:
        g = OPTION_CUT.split(g, 1)[0].strip() or g
        sp = SPORT_SPECIALITE.match(g) if diplome == "Formations aux métiers du sport" else None
        g = sp.group(1).strip() if sp else g
    return [g]


def groupe_of(diplome: str, mention: str | None, domaines: dict | None = None) -> str:
    """The first (for a double licence) group a mention is listed under (the formation keeps its own label)."""
    return groupes_of(diplome, mention, domaines)[0]


def facets(con) -> dict:
    """Every type of diploma and its mentions, with their number of formations in the latest campaign (and the current
    apprenticeship offers)."""
    out: dict = {}
    dom = DOM.groups(con)
    gone = set(CS.retirees(con))
    rows = con.execute("""SELECT cod_aff_form, fili, form_lib_voe_acc, fil_lib_voe_acc, lib_for_voe_ins FROM core.formation_year
                          WHERE session = (SELECT max(session) FROM core.formation_year)""").fetchall()
    for r in [diplome_of(*r[1:]) for r in rows if r[0] not in gone] + [(a["diplome"], a["mention"]) for a in apprentissage(con)
                                                                        if not set(a["rattachee"]) - gone] \
            + [(a["diplome"], a["mention"]) for a in nouvelles(con)]:
        d, m = r
        x = out.setdefault(d, {"n": 0, "mentions": {}})
        x["n"] += 1
        for gl in groupes_of(d, m, dom):  # a double licence counts in each of its two disciplines
            g = x["mentions"].setdefault(gl, {"n": 0, "variantes": set()})
            g["n"] += 1
            g["variantes"].add(m)
    session = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    # R9: diplomas and mention groups in French alphabetical order; each group lists the published labels it gathers
    return {"session": session, "offre_apprentissage": _offer_session(con), "types": type_diplomes(con),
            "diplomes": [{"label": d, "n": x["n"], "mentions": [{"label": g, "n": v["n"], "variantes": sorted(v["variantes"], key=sort_key)}
                                                                for g, v in sorted(x["mentions"].items(), key=lambda kv: sort_key(kv[0]))]}
                         for d, x in sorted(out.items(), key=lambda kv: sort_key(kv[0]))]}


def _offer_session(con):
    if not _has_labels(con):
        return None
    e = CS.etat(con)                          # owner, 2026-12-22: the newest map, even while the 80 % guard holds it
    return e["session"] if e["actif"] else con.execute("SELECT max(carto_session) FROM core.cartographie").fetchone()[0]


_LAYER: dict = {}


def formations(con, diplome: str, mention: str | None = None) -> dict | None:
    """The neutral layer of a type of diploma (and mention group). R10: the whole layer is built once per warehouse and sliced
    (34 answers when no diploma is ticked); each answer gets its own dicts (callers add keys to them)."""
    by_dip, session, offre = once(_LAYER, _fingerprint(con), lambda: _layer(con))
    out = [dict(x) for x in by_dip.get(diplome, []) if not mention or mention in (x["mention"], x["groupe"], x.get("groupe2"))]
    if not out:
        return None
    return {"diplome": diplome, "mention": mention, "session": session, "offre_apprentissage": offre, "formations": out}


# ---- sprint Q3 (owner, 2026-11-13): the whole map layer in ONE compact answer, built and compressed once per warehouse ----
# The map asked 34 answers (one per type of diploma, 22 MB of JSON when nothing is ticked), each re-encoded and re-compressed
# by the server at every call. `couche` serves the same formations, the same keys and values (red team VT1 decodes it and
# compares it with every per-diploma answer), as rows of values under a few key templates, repeated strings sent once.
TOUS = "*"                 # /api/carte/zones?diplome=* : the zones of every type of diploma at once
DICT_KEYS = ("region", "dep_lib", "etablissement", "ville", "academie", "contrat_etab", "select_form", "internat", "distance", "formation", "mention",
             "groupe", "groupe2", "statut", "diplome")
_COUCHE: dict = {}


DETAIL_KEYS = ("bacs", "majo", "offres_app", "fiche", "reo", "precision", "taux_suivant")   # read by the cards only: sent in a second answer, after the list


def couche(con, mark=None, partie: str = "base") -> dict:
    """{"json": bytes, "gzip": bytes, "etag": str, "n": int} of the whole layer. `mark` = admis.mark (the list label), applied
    as /api/carte/formations applies it. `partie` "base": every key but DETAIL_KEYS (what the list, the map and the filters
    read); "details": for each formation its code and its DETAIL_KEYS present (the cards). base + details = each formation."""
    return once(_COUCHE, _fingerprint(con), lambda: _couche_build(con, mark))[partie]


def _couche_build(con, mark) -> dict:
    import gzip
    import hashlib
    import json
    facs = facets(con)
    parts = {}
    for partie in ("base", "details"):
        parts[partie] = {"strings": [], "sidx": {}, "kinds": [], "kidx": {}, "rows": []}
    session = offre = None
    def enc(P, v, top=False):
        """An object = [-(1 + its key template), values...]; a list = its encoded items; a string of DICT_KEYS (top level)
        = its index in `strings`; anything else as it is."""
        if isinstance(v, dict):
            cols = tuple(v)
            if cols not in P["kidx"]:
                P["kidx"][cols] = len(P["kinds"])
                P["kinds"].append(list(cols))
            out = [-1 - P["kidx"][cols]]
            for c in cols:
                x = v[c]
                if top and c in DICT_KEYS and isinstance(x, str):
                    if x not in P["sidx"]:
                        P["sidx"][x] = len(P["strings"])
                        P["strings"].append(x)
                    out.append(P["sidx"][x])
                else:
                    out.append(enc(P, x))
            return out
        if isinstance(v, list):
            return [enc(P, x) for x in v]
        return v

    for d in [x["label"] for x in facs["diplomes"]]:
        lay = public(formations(con, d))
        if lay is None:
            continue
        session, offre = lay["session"], lay["offre_apprentissage"]
        items = lay["formations"]
        if mark is not None:
            items = mark(con, items, session=lay["session"], only=lambda f: f.get("stats") is not False)
        for f in items:
            f = {**f, "diplome": d}
            pieces = {"base": {k: v for k, v in f.items() if k not in DETAIL_KEYS},
                      "details": {"cod_aff_form": f["cod_aff_form"], **{k: f[k] for k in DETAIL_KEYS if k in f}}}
            for partie, obj in pieces.items():
                P = parts[partie]
                row = enc(P, obj, top=True)
                if dec(row, P["kinds"], P["strings"], top=True) != obj:   # self-check: the page's decoder twin reads it back
                    raise RuntimeError(f"couche: {f.get('cod_aff_form')} does not round-trip")
                P["rows"].append(row)
    out = {}
    for partie, P in parts.items():
        payload = {"partie": partie, "session": session, "offre_apprentissage": offre, "dict_keys": list(DICT_KEYS),
                   "strings": P["strings"], "kinds": P["kinds"], "rows": P["rows"]}
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        out[partie] = {"json": raw, "gzip": gzip.compress(raw, 9, mtime=0),
                       "etag": '"' + hashlib.sha256(raw).hexdigest()[:20] + '"', "n": len(P["rows"])}
    return out


def dec(v, kinds: list, strings: list, top: bool = False):
    """The decoder (the page's twin is `coucheDec` in app.js). An encoded object is a list whose first item is a negative
    int; a plain list never starts with one in this layer (the build checks every row round-trips)."""
    if isinstance(v, list):
        if v and isinstance(v[0], int) and not isinstance(v[0], bool) and v[0] < 0:
            cols = kinds[-1 - v[0]]
            return {c: (strings[x] if top and c in DICT_KEYS and isinstance(x, int) and not isinstance(x, bool)
                        else dec(x, kinds, strings)) for c, x in zip(cols, v[1:])}
        return [dec(x, kinds, strings) for x in v]
    return v


# Sprint 1 (owner, 2026-11-29): the town printed beside a formation must be the one its point (and so its distance) belongs to.
# The ministry's town (SIES `ville_etab`) is the establishment's; the cartographie's point and commune are where the formation is
# taught. When the two communes differ AND the point lies more than LIEU_KM from the ministry's town (its API Géo centre in the
# same département), the page prints the cartographie's commune (« EDHEC Lille », Roubaix, taught at Issy-les-Moulineaux, 218 km).
# Audit 7 round 6 (2026-12-05): also a neighbouring campus, when the point lies more than LIEU_PROCHE_KM from the ministry's town
# and strictly nearer the cartographie commune's own centre (BUT Informatique of the IUT de Nantes: « Carquefou » for the whole
# IUT, taught in Nantes; 417 formations). A town with no centre known is never changed.
LIEU_KM = 50
LIEU_PROCHE_KM = 2
LIEU_MEME_KM = 5          # Codex (PR #136): the commune is the served point's only when the cartographie's own point is that point


def _ville_key(s: str | None) -> str:
    s = _fold(str(s or "").replace("œ", "oe").replace("Œ", "Oe"))
    s = re.sub(r"\b\d+(er|e|eme)?\b|\barrondissement\b|\bcedex\b", " ", s)
    return " ".join(re.sub(r"[^a-z]+", " ", s).split())


def ville_cours_of(rows, centres: dict) -> dict:
    """rows: (code, ministry town, département code, cartographie commune, served lat, served lon, cartographie lat, cartographie lon);
    centres: {(town key, dep): (lat, lon)}. {code: cartographie commune} for the formations whose SERVED point (the one the map,
    Mes vœux and Plan B use) lies more than LIEU_KM from the ministry's town, when the cartographie's commune is that point's
    (its own point within LIEU_MEME_KM of it; Codex, PR #136: « Bègles » printed on a point in Lille)."""
    out = {}
    for cod, ville, dep, commune, lat, lon, clat, clon in rows:
        if not commune or lat is None or lon is None or clat is None or clon is None or _ville_key(commune) == _ville_key(ville):
            continue
        same = PB.haversine_km((lat, lon), (clat, clon))
        if same is None or same > LIEU_MEME_KM:
            continue
        c = centres.get((_ville_key(ville), dep))
        km = PB.haversine_km(c, (lat, lon)) if c else None
        if km is not None and km > LIEU_KM:
            out[cod] = commune
            continue
        own = centres.get((_ville_key(commune), dep))
        near = PB.haversine_km(own, (lat, lon)) if own else None
        if km is not None and near is not None and km > LIEU_PROCHE_KM and near < km:
            out[cod] = commune
    return out


_VILLE_COURS: dict = {}


def ville_cours(con) -> dict:
    """ville_cours_of on the latest campaign, once per warehouse (the layer, Mes vœux and the formation page read it)."""
    def build():
        from . import vie as VI
        centres: dict = {}
        try:
            for nom, dep, la, lo in VI.communes(con):
                centres.setdefault((_ville_key(nom), dep), (la, lo))
        except duckdb.OutOfMemoryException:
            raise
        except Exception:  # noqa: BLE001 - no communes table: no town is changed
            return {}
        rows = con.execute("""
            WITH s AS (SELECT max(session) AS s FROM core.formation_year)
            SELECT f.cod_aff_form, any_value(f.ville_etab), any_value(f.dep), any_value(c.commune), any_value(f.lat), any_value(f.lon),
                   any_value(c.lat), any_value(c.lon)
            FROM core.formation_year f JOIN s ON s.s = f.session JOIN core.cartographie c ON c.cod_aff_form = f.cod_aff_form
            GROUP BY 1""").fetchall()
        return ville_cours_of(rows, centres)
    return once(_VILLE_COURS, _fingerprint(con), build)


def _layer(con) -> tuple:
    rows = con.execute("""
        WITH s AS (SELECT max(session) AS s FROM core.formation_year)
        SELECT f.cod_aff_form, f.g_ea_lib_vx, f.lib_for_voe_ins, f.ville_etab, f.acad_mies, f.lat, f.lon, f.contrat_etab,
               f.select_form, c.internat, c.distance, c.amenag_sport, c.amenag_art, f.taux_acces_ens, r.spe_type_key,
               f.fili, f.form_lib_voe_acc, f.fil_lib_voe_acc, f.apprentissage, f.capa_fin, f.acc_pc,
               f.region_etab_aff, f.dep, f.dep_lib, f.lib_comp_voe_ins, f.detail_forma, f.g_ea_lib_vx
        FROM core.formation_year f JOIN s ON f.session = s.s
        LEFT JOIN core.cartographie c ON c.cod_aff_form = f.cod_aff_form
        LEFT JOIN core.taxonomy_link t ON t.cod_aff_form = f.cod_aff_form AND t.session = f.session
        LEFT JOIN core.taxonomy_rule r USING (rule_id)
        ORDER BY f.g_ea_lib_vx, f.cod_aff_form""").fetchall()
    by_dip: dict = {}
    offres = offres_par_formation(con)
    nxt = suivants(con)                       # owner, 2026-12-22: the next campaign's rates, each with its year
    lines = bac_lines(con)                    # R10: rate per bac and most represented line among the admits
    from . import reorientation as RO         # (reorientation imports this module)
    reo = RO.latest(con)                      # audit PR 6: the card's figure for a candidate outside terminale (no profile)
    dom = DOM.groups(con)
    from . import jury as JU                  # owner, 2026-11-27: the jury's published field weights (the « jury » filter)
    jw = JU.weights(con)
    vcours = ville_cours(con)
    from . import quotas as QU                # audit 11, PR 2: the page compares the académies (never sent with the zones)
    caps = QU.plafonds(con, [r[0] for r in rows])
    gone = set(CS.retirees(con))              # owner, 2026-12-22: absent from the newest map = out of the lists
    places = CS.autres_lieux(con)             # owner, 2026-12-25: its other places have no line of their own
    for r in rows:
        if r[0] in gone:
            continue
        d, m = diplome_of(r[15], r[16], r[17], r[2])
        x = dict(zip(FIELDS, r[:15]))
        if x["lat"] is not None:
            x["lat"], x["lon"] = round(x["lat"], 4), round(x["lon"], 4)   # 4 decimals = 11 m: the page prints whole km, the layer stays under VT3
        gs = groupes_of(d, m, dom)
        x["mention"], x["groupe"], x["statut"] = m, gs[0], statut_sies(x["contrat_etab"], r[18])       # free for the apprentice: never the fee-charging rule
        if len(gs) > 1:
            x["groupe2"] = gs[1]              # owner, 2026-11-21: a double licence is also listed under its second discipline
        x["capa_fin"], x["acc_pc"] = r[19], r[20]       # sprint R3: capacity and complementary-phase admits (the map's filters)
        x["region"], x["dep"], x["dep_lib"] = r[21], r[22], r[23]   # owner, 2026-11-15: the search bar's "région / département"
        if x["cod_aff_form"] in vcours:
            x["ville"] = vcours[x["cod_aff_form"]]      # sprint 1: the town of the point (and of its distance)
        sies_app = bool(r[18])                # SIES's own "en apprentissage" formations (3 in 2025)
        x["stats"], x["fiche"] = True, None
        x["payant"] = x["statut"] == "prive"
        x["offres_app"] = offres.get(x["cod_aff_form"], [])
        ln = lines.get(x["cod_aff_form"]) or {}
        sv = nxt.get(x["cod_aff_form"]) or {}
        x["bacs"], x["majo"] = {**(ln.get("bacs") or {}), **(sv.get("bacs") or {})} or None, ln.get("majo")
        if sv.get("taux"):
            x["taux_suivant"] = sv["taux"]
        if x["cod_aff_form"] in caps:
            x["plafond"] = caps[x["cod_aff_form"]]
        if lieu := lieu_dit(places.get(x["cod_aff_form"]), x["etablissement"], x["ville"]):
            x["lieux"] = lieu
        x["reo"] = reo.get(x["cod_aff_form"])
        x["jury"] = jw.get(x["cod_aff_form"])
        # audit 3 (Sarah): what tells two formations of one programme apart (five « Licence - Economie et gestion » of one
        # university): the formation page's own heading rule, planb.complement_fiche (only the parts its title does not print)
        prec = PB.complement_fiche({"lib_comp_voe_ins": r[24], "detail_forma": r[25], "g_ea_lib_vx": r[26], "lib_for_voe_ins": r[2],
                                    "fili": r[15], "form_lib_voe_acc": r[16], "fil_lib_voe_acc": r[17]})
        if prec:
            x["precision"] = prec
        x["initiale"], x["apprentissage"] = not sies_app, sies_app or bool(x["offres_app"])
        by_dip.setdefault(d, []).append(x)
    # an apprenticeship offer has its académie (UAI, else département), not the SIES region: the region most SIES formations of
    # that académie carry (an académie lies in one academic region)
    acad_region: dict = {}
    for r in rows:
        if r[4] and r[21]:
            acad_region.setdefault(r[4], {}).setdefault(r[21], 0)
            acad_region[r[4]][r[21]] += 1
    acad_region = {a: max(c.items(), key=lambda kv: (kv[1], kv[0]))[0] for a, c in acad_region.items()}
    # and its département: the cartographie's name, coded like the SIES formations of the same département name
    dep_code = {_fold(r[23]): (r[22], r[23]) for r in rows if r[22] and r[23]}
    carto_dep = dict(con.execute("""SELECT cod_aff_form, departement FROM core.cartographie
        WHERE carto_session = (SELECT max(carto_session) FROM core.cartographie)""").fetchall())
    if CS.etat(con)["actif"]:
        carto_dep.update(con.execute("SELECT cod_aff_form, departement FROM core.carto_nouvelle").fetchall())
    for a in apprentissage(con):
        if not set(a["rattachee"]) - gone:    # an offer attached only to formations off the newest map is listed on its own
            dep, dep_lib = dep_code.get(_fold(carto_dep.get(a["cod_aff_form"]) or ""), (None, None))
            a = {**a, "region": acad_region.get(a.get("academie")), "dep": dep, "dep_lib": dep_lib, "jury": jw.get(a["cod_aff_form"])}
            by_dip.setdefault(a["diplome"], []).append({**{k: v for k, v in a.items() if k not in ("diplome", "rattachee")},
                                                        **_groupes(a["diplome"], a["mention"], dom), "initiale": False, "offres_app": []})
    for a in nouvelles(con):                  # owner, 2026-12-22: the newest map's new formations, listed with no figure
        dep, dep_lib = dep_code.get(_fold(carto_dep.get(a["cod_aff_form"]) or ""), (None, None))
        a = {**a, "region": acad_region.get(a.get("academie")), "dep": dep, "dep_lib": dep_lib, "jury": jw.get(a["cod_aff_form"])}
        by_dip.setdefault(a["diplome"], []).append({**{k: v for k, v in a.items() if k not in ("diplome", "rattachee")},
                                                    **_groupes(a["diplome"], a["mention"], dom), "initiale": True, "offres_app": []})
    # owner, 2026-12-25: a formation with several numbers is found from each of its campuses (Sciences Po Paris / Reims): every other
    # place with its département, région and académie, read like the SIES formations of that département
    dep_acad: dict = {}
    for r in rows:
        if r[22] and r[4]:
            dep_acad.setdefault(r[22], Counter())[r[4]] += 1
    for xs in by_dip.values():
        for x in xs:
            if x.get("lieux"):
                pts = []
                for lat, lon, lib in places[x["cod_aff_form"]]["points"]:
                    dep = dep_code.get(_fold(lib or ""), (None,))[0]
                    acad = max(dep_acad[dep].items(), key=lambda kv: (kv[1], kv[0]))[0] if dep in dep_acad else None
                    pts.append([lat, lon, dep, acad_region.get(acad), acad])
                x["lieux"] = {**x["lieux"], "points": pts}
    session = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    return by_dip, session, _offer_session(con)


def public(lay: dict | None) -> dict | None:
    """What the page reads (the type key only serves the zones, computed here)."""
    if lay is None:
        return None
    return {**lay, "formations": [{k: v for k, v in f.items() if k != "type_key"} for f in lay["formations"]]}


def type_diplomes(con) -> dict:
    """{type_key of "Mon parcours": its most frequent type of diploma}, for the link from Mon parcours to the map."""
    rows = con.execute("""SELECT r.spe_type_key, f.fili, f.form_lib_voe_acc, f.fil_lib_voe_acc, f.lib_for_voe_ins
        FROM core.taxonomy_link t JOIN core.taxonomy_rule r USING (rule_id)
        JOIN core.formation_year f ON f.cod_aff_form = t.cod_aff_form AND f.session = t.session
        WHERE t.session = (SELECT max(session) FROM core.formation_year)""").fetchall()
    count: dict = {}
    for tk, *lab in rows:
        d = diplome_of(*lab)[0]
        count.setdefault(tk, {}).setdefault(d, 0)
        count[tk][d] += 1
    return {tk: max(c.items(), key=lambda kv: (kv[1], kv[0]))[0] for tk, c in count.items()}


_ZONE_KEYS: dict = {}
_ZONE_TYPES: dict = {}


def _zone_types(con) -> list[dict]:
    """What zones() reads of the layer for every diploma at once: each SIES formation of the latest campaign with its type
    (the layer's own join), one dict per (formation, type) pair, as the layer's rows with stats=True."""
    rows = con.execute("""
        WITH s AS (SELECT max(session) AS s FROM core.formation_year)
        SELECT DISTINCT f.cod_aff_form, r.spe_type_key
        FROM core.formation_year f JOIN s ON f.session = s.s
        LEFT JOIN core.taxonomy_link t ON t.cod_aff_form = f.cod_aff_form AND t.session = f.session
        LEFT JOIN core.taxonomy_rule r USING (rule_id)
        ORDER BY 1, 2""").fetchall()
    gone = set(CS.retirees(con))              # as _layer: absent from the newest map = out of the lists, so no zone either
    return [{"cod_aff_form": c, "type_key": tk, "stats": True} for c, tk in rows if c not in gone]


def zone_key(con, diplome: str, mention: str | None) -> tuple | None:
    """(type, mention) as zones() reads them, or None when no formation of the layer answers (sprint A2: an unknown type or
    mention gets the empty answer without a computation, and never enters the zones memo). Every type at once has no mention."""
    if diplome == TOUS:          # every type at once: the layer is not needed to say so (zones() reads _zone_types then)
        return (TOUS, None)
    fp = _fingerprint(con)
    by_dip = once(_LAYER, fp, lambda: _layer(con))[0]
    known = once(_ZONE_KEYS, fp, lambda: {d: {lab for x in fs for lab in (x["mention"], x["groupe"], x.get("groupe2")) if lab}
                                          for d, fs in by_dip.items()})
    if diplome not in known or (mention and mention not in known[diplome]):
        return None
    return (diplome, mention or None)


def zones_vide(lecture: bool = False) -> dict:
    return {"zones": {}, "larges": [], "incertaines": [], "petites": [], "hesitantes": [], "sans_chiffres": [], "tous": [], "ouvertes": [], "proches": [], **({"lectures": {}} if lecture else {})}


def zones(con, diplome: str, mention: str | None, dkey: str | None, mention_bac: str, serie: str,
          moyenne: float | None = None, lecture: bool = False, codes: list[str] | None = None, voie: str | None = None) -> dict:
    """{code: zone} for the formations of a diploma (and mention): journey.stage2 on each formation's own type, `only` its
    codes, so every zone is the one "Mon parcours" shows. Formations without a SIES type are read under J.SANS_TYPE (R9).
    `codes` (sprint FV, 2026-11-30): only these formations (one page of the list, `chiffres`), each read exactly as in the
    whole answer (its own type, its own row)."""
    # sprint A2: the layer's own rows, read in place (facets() re-read the campaign and formations() copied every row of the
    # 34 diplomas at each call: half a second of each zones answer); the same formations, red team TP1
    if diplome == TOUS:          # sprint Q3: every type of diploma in one answer (the map when nothing is ticked)
        # owner, 2026-12-18 (« corrige la vitesse de la carte sur téléphone »): the layer's SIES rows, read without the layer.
        # Its Python (2 s on a fresh instance) was built by the first zones request only: every other map answer is stored at
        # build. Same codes and types as the layer's stats rows (its apprenticeship offers carry stats=False), red team VT13
        items = once(_ZONE_TYPES, _fingerprint(con), lambda: _zone_types(con))
    else:
        by_dip = once(_LAYER, _fingerprint(con), lambda: _layer(con))[0]
        items = [x for x in by_dip.get(diplome, []) if not mention or mention in (x["mention"], x["groupe"], x.get("groupe2"))]
        if not items:
            return zones_vide()
    by_type: dict = {}
    keep = set(codes) if codes is not None else None
    for f in items:
        if f.get("stats", True) is not False and (keep is None or f["cod_aff_form"] in keep):   # R9: no SIES type = J.SANS_TYPE
            by_type.setdefault(f["type_key"] or J.SANS_TYPE, []).append(f["cod_aff_form"])
    out, lec = {}, {}
    cods = [c for cs in by_type.values() for c in cs]
    if not cods:
        return {**zones_vide(lecture), "zeros": {}}
    # sprint Q3: every type of the diploma in one stage-2 query (each row is read from its own lineage, the same row)
    rows = J.stage2(con, dkey, mention_bac, next(iter(by_type)), None, serie=serie, only=cods, moyenne=moyenne,
                    types=list(by_type), limit=len(cods) + 1, voie=voie, villes=False)["formations"]
    larges, incertaines, petites, hesitantes, sans, tous, ouvertes, proches, zeros = [], [], [], [], [], [], [], [], {}
    for f in rows:
        out[f["cod_aff_form"]] = f["zone"]
        if f.get("large"):
            larges.append(f["cod_aff_form"])
        # PR T4 (owner, 2026-12-02): one zone, one answer: the map's cards say what Mes vœux and « Où je me situe » say of the
        # same row, an uncertain reading and fewer than 10 admits of the student's bac (journey's small_cohort)
        if f.get("uncertain"):
            incertaines.append(f["cod_aff_form"])
        if f.get("small_cohort"):
            petites.append(f["cod_aff_form"])
            # audit 8 eleventh pass (Inès M2): « moins de 10 » on the card where the ministry published NO proposal to the
            # route on every campaign: the card says the published zero, as the formation page does
            if f.get("zero_publie"):
                zeros[f["cod_aff_form"]] = f["zero_publie"]
        if f.get("hesite"):        # owner, 2026-12-16: « fiabilité faible », the reading hesitates between two zones
            hesitantes.append(f["cod_aff_form"])
        # owner, 2026-12-27: never « fiabilité forte » near the zone's threshold; 28 December: nor when the bac's rate changed band in one year
        if J.pres_seuil(f["zone"], f["taux_zone"]) or (f["lec"]["saut"] and f["zone"] in ("cible", "ambitieux")):
            proches.append(f["cod_aff_form"])
        # owner, 2026-12-24: the filter tells « rare pour votre bac » (too few candidates or admits of the bac: the usual reason of
        # an indéterminé) from a figure the ministry does not publish (no access rate, or the admits' mentions unknown): these few
        if f["zone"] == "indetermine" and not f["lec"]["fragile"]:
            sans.append(f["cod_aff_form"])
        if (f.get("taux_zone_source") or {}).get("source") == "tous":      # audit 11, PR 1: the card says which figure took the sécurité away
            tous.append(f["cod_aff_form"])
        if f["lec"]["ouv"] and f["zone"] in J.OUVERT_REMPLACE:     # owner, 2026-12-26: « Accès très ouvert » in the student's secteur, which
            ouvertes.append(f["cod_aff_form"])                     # the page compares (no académie travels with the zones)
        if lecture:      # R6: what the page needs to read the zone with the average it keeps (journey.stage2's `lec`)
            lec[f["cod_aff_form"]] = {"zone": f["zone"], "uncertain": f["uncertain"], "large": f["large"], "hesite": f["hesite"],
                                      "taux_acces_ens": f["taux_acces_ens"], "taux_zone": f["taux_zone"], "lec": f["lec"]}
    # owner, 2026-11-19: the « sécurité large » nuance, apart (the zone map keeps its plain zone codes)
    return {"zones": out, "larges": sorted(larges), "incertaines": sorted(incertaines), "petites": sorted(petites), "hesitantes": sorted(hesitantes),
            "sans_chiffres": sorted(sans), "tous": sorted(tous), "ouvertes": sorted(ouvertes), "proches": sorted(proches),
            "zeros": zeros,
            **({"lectures": lec} if lecture else {})}


# audit 10, PR 9: with an average a phone received 3.7 MB of zones (441 KB on the line), nine tenths of it the same key names
# written 12,185 times, and the zones came after 11 s for the first student of a pair. The same ingredients, one list per key:
# LEC_NOMBRES and `s` as they are, the eleven yes / no of `lec` as one number. The page reads every zone from them (carteZonesLocal),
# so the served zones and their lists, which it recomputes, are not sent. `lecturesDe` (app.js) gives the answer back, value for value.
LEC_NOMBRES = ("n", "kt", "kb")
LEC_DRAPEAUX = ("ferme", "rare", "une", "route", "spe", "fragile", "ouv", "bac", "bas", "saut", "muet")   # bit 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024


def colonnes(d: dict) -> dict:
    L = d["lectures"]
    cods = sorted(L, key=int)
    lec = [L[c]["lec"] for c in cods]
    return {"petites": d["petites"], "sans_chiffres": d["sans_chiffres"], "tous": d["tous"], "zeros": d.get("zeros") or {},
            "col": {"c": [int(c) - int(p) for p, c in zip(["0", *cods], cods)],                # each code minus the one before
                    "acces": [L[c]["taux_acces_ens"] for c in cods], "tz": [L[c]["taux_zone"] for c in cods],
                    **{k: [x[k] for x in lec] for k in LEC_NOMBRES}, "s": [x["s"] for x in lec],
                    "o": [sum(1 << i for i, k in enumerate(LEC_DRAPEAUX) if x[k]) for x in lec]}}


# ---- load test of 26 December 2026: a class of 35 opening the search page together was refused its zones (9 of 35): each new pair of
# specialties and mention cost 2 s of one processor, two at a time. Each column of the page's answer depends on the mention
# (ZP_MENTION), on nothing the student says (ZP_COMMUN), or on the pair: the build reads the 78 pairs and the 5 mentions once and
# stores the pieces (precomp, under the warehouse's stamp); the server joins three pieces: every bac général profile, same bytes.
ZONES_PRETES = "carte_zones_bg"
ZP_COMMUN, ZP_MENTION = ("c", "acces", "n"), ("kt", "kb", "s")
ZP_MIN = 5000              # formations: under that (test warehouses) a computation is cheap and nothing is stored
_ZONES_PRETES: dict = {}


def zones_morceaux(con, pairs: list[str], mentions: tuple = J.MENTIONS, lire=None) -> dict | None:
    """The pieces of colonnes(zones(TOUS)) for these pairs and mentions. None when a column does not depend on what it is said to
    depend on (checked on every answer read here): the server then computes, as before."""
    lire = lire or (lambda p, m: colonnes(zones(con, TOUS, None, p, m, "bg", lecture=True)))
    textes, rang = [], {}

    def ref(v) -> int:
        t = json.dumps(v, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        if t not in rang:
            rang[t] = len(textes)
            textes.append(t)
        return rang[t]

    out: dict = {"commun": None, "mentions": {}, "paires": {}, "ordre": None, "textes": textes, "drapeaux": list(LEC_DRAPEAUX)}
    for p, m in [(p, mentions[0]) for p in pairs] + [(pairs[0], m) for m in mentions[1:]]:
        d = lire(p, m)
        ordre = [[k for k in d if k != "col"], list(d["col"])]
        refs = {k: ref(d[k]) for k in ordre[0]} | {k: ref(v) for k, v in d["col"].items()}
        commun, ment = {k: refs.pop(k) for k in ZP_COMMUN}, {k: refs.pop(k) for k in ZP_MENTION}
        if ((out["commun"] or commun) != commun or (out["ordre"] or ordre) != ordre or out["mentions"].get(m, ment) != ment
                or out["paires"].get(p, refs) != refs):
            return None
        out["commun"], out["ordre"], out["mentions"][m], out["paires"][p] = commun, ordre, ment, refs
    return out


def zones_joindre(z: dict, dkey: str, mention_bac: str) -> bytes | None:
    """The page's answer for this pair and mention, from the pieces: the bytes the route computes, or None (unknown pair)."""
    if dkey not in z["paires"] or mention_bac not in z["mentions"]:
        return None
    refs = {**z["commun"], **z["mentions"][mention_bac], **z["paires"][dkey]}
    haut, col = (",".join(f'"{k}":{z["textes"][refs[k]]}' for k in ks) for ks in z["ordre"])
    return f'{{{haut},"col":{{{col}}}}}'.encode()


def zones_morceaux_json(con) -> bytes | None:
    """What the build stores (precomp.CORPS_NAMES): the pieces of every pair and mention, or None (small warehouse, or not exact)."""
    if con.execute("SELECT count(*) AS n FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchone()[0] < ZP_MIN:
        return None
    pairs = sorted({J.doublette_key(a, b) for a in J.SPECIALTIES for b in J.SPECIALTIES if a != b})
    z = zones_morceaux(con, pairs)
    return None if z is None else json.dumps(z, ensure_ascii=False, separators=(",", ":")).encode()


def zones_pretes(con, key: tuple, dkey: str | None, mention_bac: str) -> bytes | None:
    """The stored answer of /api/carte/zones (`lecture=colonnes`, bac général, no average), else None: the route computes it.
    One type of diploma is the whole answer's rows of that type (each row is read from its own lineage)."""
    from . import precomp as PC
    st = PC.stamp_of(con)
    if st is None or dkey is None:
        return None

    def charge():
        s = PC.stored(con, ZONES_PRETES)
        return None if s is None else json.loads(gzip.decompress(s["gzip"]))

    z = once(_ZONES_PRETES, st, charge)
    if z is not None and z.get("drapeaux") != list(LEC_DRAPEAUX):      # pieces built before a flag was added: computed, never a rule left out
        return None
    raw = None if z is None else zones_joindre(z, dkey, mention_bac)
    if raw is None or key[0] == TOUS:
        return raw
    by_dip = once(_LAYER, _fingerprint(con), lambda: _layer(con))[0]
    keep = {x["cod_aff_form"] for x in by_dip.get(key[0], []) if not key[1] or key[1] in (x["mention"], x["groupe"], x.get("groupe2"))}
    return zones_filtrer(raw, keep)


def zones_filtrer(raw: bytes, keep: set[str]) -> bytes:
    d, n = json.loads(raw), 0
    cods = [str(n := n + x) for x in d["col"]["c"]]
    ici = [i for i, c in enumerate(cods) if c in keep]
    col = {k: [v[i] for i in ici] for k, v in d["col"].items()}
    col["c"] = [int(cods[i]) - int(cods[p]) if p is not None else int(cods[i]) for p, i in zip([None, *ici], ici)]
    haut = {k: ({c: x for c, x in v.items() if c in keep} if isinstance(v, dict) else [c for c in v if c in keep]) for k, v in d.items() if k != "col"}
    return json.dumps({**haut, "col": col}, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


CHIFFRES_MAX = 40          # one page of the map's list (searchPage: 20 on a phone, 40 on a wide screen)


def chiffres_codes(codes: list[str]) -> list[str]:
    """The codes of one page of the list, each once; ValueError over CHIFFRES_MAX or on anything but digits."""
    cods = list(dict.fromkeys(c.strip() for c in codes if c.strip()))
    if len(cods) > CHIFFRES_MAX or any(not re.fullmatch(r"\d{1,9}", c) for c in cods):
        raise ValueError(f"au plus {CHIFFRES_MAX} codes de formation (chiffres)")
    return cods


def chiffres(con, codes: list[str], serie: str, dkey: str | None, mention_bac: str | None = None) -> dict:
    """R9 (owner, 2026-11-12): for the formations of one page of the map's list, the figure for the student's doublette
    (bac général): voeux.figures, the function Mes vœux reads, so the map, Mes vœux and the formation page show one figure.
    Bac techno / pro: the report's lines of that bac (`voies`), the page picks the student's line itself (pickVoie): the
    series / specialty is sent only to /api/voeux. No zone, no average here: the page reads those from /api/carte/zones.
    With `mention_bac` (sprint FV): `lectures`, these formations' reading ingredients, the same as /api/carte/zones's."""
    from . import rapports as RP
    from . import voeux as V
    cods = chiffres_codes(codes)
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    types = dict(con.execute("""SELECT fy.cod_aff_form, r.spe_type_key FROM core.formation_year fy
        LEFT JOIN core.taxonomy_link t USING (session, cod_aff_form) LEFT JOIN core.taxonomy_rule r USING (rule_id)
        WHERE fy.session = ? AND list_contains(?, fy.cod_aff_form)""", [latest, cods]).fetchall())
    known = [c for c in cods if c in types]
    figs = V.figures(con, known, types, serie=serie, dkey=dkey)
    # the route's estimated access of the latest campaign is voeux.figures' `route` (one function for Mes vœux and the card)
    if serie in ("bt", "bp"):
        propres, suivants = RP.for_formations(con, known, latest), RP.for_formations(con, known, latest + 1)
        for c in known:
            b = propres.get(c)                                      # the campaign's own report first, as the page (voeux.figures)
            figs[c]["voies"] = None if not b else {"session": b["session"], "recoupe": b["recoupe"],
                                                    "doublettes": {serie: b["doublettes"].get(serie) or []},
                                                    "voie_keys": {serie: (b.get("voie_keys") or {}).get(serie)}}
            n = suivants.get(c)                                     # owner, 2026-12-22: the next campaign's lines, read first
            if n and n["session"] == latest + 1 and serie not in n["masques"]:
                figs[c]["voies_suivant"] = {"session": n["session"], "doublettes": {serie: n["doublettes"].get(serie) or []},
                                            "voie_keys": {serie: (n.get("voie_keys") or {}).get(serie)}}
    out = {"session": latest, "serie": serie, "doublette": dkey, "chiffres": figs}
    if mention_bac:
        # sprint FV (2026-11-30): the reading ingredients of THESE formations (the cards' « admis avec votre mention ou
        # moins »), so a profile without an average no longer downloads them for all 14,000 (/api/carte/zones lecture)
        lz = zones(con, TOUS, None, dkey, mention_bac, serie, None, lecture=True, codes=cods)["lectures"]
        out["lectures"] = {c: {"lec": x["lec"], "taux_zone": x["taux_zone"], "taux_acces_ens": x["taux_acces_ens"]} for c, x in lz.items()}
    return out
