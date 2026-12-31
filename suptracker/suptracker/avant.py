"""« Ce qui existait avant » (owner, 2026-12-22, step 4 of the plan): a formation new on the newest Parcoursup map has no figure of
its own; this module names the older formation(s) it follows, with THEIR published rates under their old name and year.

Three links, and nothing guessed beyond them:
  * `meme`: the same establishment (UAI) and the same printed name as a formation that left the map (carte_suivie.retirees), one to one
    on both sides. A name two formations share, or an entry month (« rentrée de février ») only one side prints, links nothing;
    since 31 December 2026 also (`_memes_lieux`) when the name differs by a small word only (« rentrée en / de septembre »), when the school's
    printed name tells apart two formations of one title, or when the school itself changed its number (Évry, Guyancourt) and stayed in place;
  * `sante`: a « Licence Portail Santé » replaces PASS and L.AS (the owner's words, Parcoursup's page): the PASS of the same university
    (ref.formation_etablissement's identifier), and its L.AS of the same subject; those of the same town alone when there are some.
  * `mention` (audit 10, PR 12): a licence whose code changed with its name (« Licence - Histoire » became « Licence - Histoire - Histoire »):
    the licences of the same mention, at the same establishment, that left the map. A list to read, never « the same formation ».
Never a rate, a zone or a chance FOR the new formation: the public and the places change.
"""
from __future__ import annotations

import math
import re
import unicodedata

from . import carte_suivie as CS
from . import tables as TB

MAX_LIGNES = 6          # older formations listed for one health licence; the rest is counted
_CACHE: dict = {}


def norm(s) -> str:
    s = unicodedata.normalize("NFKD", s if isinstance(s, str) else "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _rentree(*s) -> str:
    m = re.search(r"rentree (?:de |d |en )?(janvier|fevrier|mars|septembre|octobre)", norm(" ".join(x or "" for x in s)))
    return m.group(1) if m else ""


def _option(nom) -> str | None:
    """« option Psychologie » of a PASS's full name on the map: the only thing that tells a university's PASS apart."""
    m = re.search(r"\boption (.+)$", nom or "")
    return m.group(1).strip() if m else None


# words that say nothing of a licence's subject
VIDES = set("licence portail parcours option et des de du la le les l d en a au aux ou pour".split())


def _mention(nom) -> str:
    """« Licence - Histoire - Histoire » → « histoire »; nothing for another diploma, an L.AS or a Licence Portail Santé."""
    p = [x.strip() for x in re.split(r"\s+-\s+", nom or "")]
    m = norm(p[1]) if len(p) > 1 and norm(p[0]) == "licence" else ""
    return "" if m.startswith("double ") else m         # « Double diplôme » is not a mention


# what a title may gain or lose and stay the same title; the entry month is compared apart (`_rentree`)
PETITS = set("a au aux d de des du en et l la le les ou rentree janvier fevrier mars septembre octobre".split())
# what the name of a school may gain or lose and stay the same school
LIEU = PETITS | set("antenne arrondissement campus ecole institut lycee site universite".split())
PLACE_KM, ECOLE_KM = 1.0, 3.0         # a school whose number changed: its place, or its town's when the whole name is the same


def _mots(s) -> list:
    return norm((s or "").replace("’", " ")).split()            # « Campus d’Evry » is Evry


def _titre(nom) -> tuple:
    return tuple(m for m in _mots(nom) if m not in PETITS)


def _ecole(nom) -> frozenset:
    return frozenset(m for m in _mots(nom) if m not in LIEU)


def _km(a, b) -> float:
    if None in (*a, *b):
        return math.inf
    p = math.pi / 180
    return 6371 * math.hypot((b[0] - a[0]) * p, (b[1] - a[1]) * p * math.cos((a[0] + b[0]) / 2 * p))


def _memes_lieux(new: list, old: list) -> dict:
    """{new code: old code} among the formations nothing links yet, (code, uai, school, title, lat, lon): the same title and entry month,
    in the same school. The school is its number, or its printed name in the same place. One candidate on each side, or nothing."""
    par: dict = {}
    for o in old:
        par.setdefault((_titre(o[3]), _rentree(o[2], o[3])), []).append(o)
    deux, un = {}, {}
    for n in new:
        t, e = _titre(n[3]), _ecole(n[2])
        got = []
        for o in par.get((t, _rentree(n[2], n[3])), ()) if t else ():
            eo = _ecole(o[2])
            loin = PLACE_KM if e != eo else ECOLE_KM
            if n[1] and n[1] == o[1] or e and eo and (e <= eo or eo <= e) and _km(n[4:6], o[4:6]) <= loin:
                got.append((o[0], e == eo))
        if len(got) > 1:                      # one school, one title, several formations: its printed name tells them apart
            got = [g for g in got if g[1]]
        for o, _ in got:
            un.setdefault(n[0], []).append(o)
            deux.setdefault(o, []).append(n[0])
    return {n: os[0] for n, os in un.items() if len(os) == 1 and len(deux[os[0]]) == 1}


def _liens(con) -> dict:
    """{"avant": {new: ("meme" | "mention" | "sante", [old codes])}, "apres": {old: new}} (`meme` only for `apres`)."""
    e = CS.etat(con)
    out = {"avant": {}, "apres": {}}
    if not e["actif"]:
        return out
    latest = CS._latest(con)
    seconds = CS.lieux(con)           # a second place of a formation has no page and no line of its own
    new = [r for r in con.execute("""SELECT cod_aff_form, etab_uai, etab_nom, nom_long, commune, type_formation, etablissement_id_paysage
        FROM core.carto_nouvelle WHERE NOT coalesce(apprentissage, false)
        AND cod_aff_form NOT IN (SELECT cod_aff_form FROM core.formation_year WHERE session = ?) ORDER BY 1""", [latest]).fetchall()
           if r[0] not in seconds]
    gone = CS.retirees(con, e)
    old = con.execute("""SELECT f.cod_aff_form, f.cod_uai, k.etab_uai, f.g_ea_lib_vx, k.etab_nom, k.nom_long, f.lib_for_voe_ins, f.detail_forma
        FROM core.formation_year f LEFT JOIN (SELECT * FROM core.cartographie WHERE carto_session = ?) k USING (cod_aff_form)
        WHERE f.session = ? AND list_contains(?, f.cod_aff_form) ORDER BY 1""", [e["session_precedente"], latest, gone]).fetchall()
    a: dict = {}
    b: dict = {}
    ren = {}
    for cod, uai, etab, nom, *_ in new:
        ren[cod] = _rentree(etab, nom)
        if uai and norm(nom):
            a.setdefault((uai, norm(nom)), set()).add(cod)
    for cod, uai, kuai, etab, ketab, knom, lib, det in old:
        ren[cod] = _rentree(etab, ketab, knom, lib, det)
        for name in {norm(knom), norm(lib), norm(f"{lib or ''} {det or ''}")} - {""}:
            for u in {uai, kuai} - {None}:
                b.setdefault((u, name), set()).add(cod)
    pairs: dict = {}
    for k in a:
        if len(a[k]) == 1 and len(b.get(k, ())) == 1:
            pairs[next(iter(a[k]))] = next(iter(b[k]))
    n_old: dict = {}
    for o in pairs.values():
        n_old[o] = n_old.get(o, 0) + 1
    for n, o in pairs.items():
        if n_old[o] == 1 and ren[n] == ren[o]:
            out["avant"][n] = ("meme", [o])
            out["apres"][o] = n
    lic: dict = {}
    noms = {r[0]: set(norm(f"{r[6] or ''} {r[7] or ''}").split()) for r in old}
    fili = dict(con.execute("SELECT cod_aff_form, fili FROM core.formation_year WHERE session = ?", [latest]).fetchall())
    for cod, uai, kuai, _etab, _ketab, _knom, lib, _det in old:
        if fili.get(cod) == "Licence" and cod not in out["apres"] and _mention(lib):
            for u in {uai, kuai} - {None}:
                lic.setdefault((u, _mention(lib)), []).append(cod)
    for cod, uai, _etab, nom, _ville, typ, _pid in new:
        if cod not in out["avant"] and "Licence" in re.split(r"[,;]", typ or ""):
            got = [o for o in lic.get((uai, _mention(nom)), []) if ren[o] == ren[cod]] if _mention(nom) else []
            if got:                      # the closest names first (the card shows MAX_LIGNES of them)
                mots = set(norm(nom).split()) - set(_mention(nom).split()) - VIDES      # the mention's own words are in every name
                out["avant"][cod] = ("mention", sorted(got, key=lambda o: (-len(mots & noms[o]), len(noms[o] - mots), o)))      # then the plainest name
    lus = {o for _, os in out["avant"].values() for o in os}
    sql = "SELECT cod_aff_form, etab_uai, etab_nom, nom_long, lat, lon FROM core.{} WHERE NOT coalesce(apprentissage, false)"
    restent = {r[0] for r in new} - set(out["avant"])
    for n, o in _memes_lieux([r for r in con.execute(sql.format("carto_nouvelle") + " ORDER BY 1").fetchall() if r[0] in restent],
                             [r for r in con.execute(sql.format("cartographie") + " AND carto_session = ? AND list_contains(?, cod_aff_form) ORDER BY 1",
                                                     [e["session_precedente"], gone]).fetchall() if r[0] not in lus]).items():
        if ren[n] == ren[o]:              # the month may be said by the ministry's own line only (review of PR 437)
            out["avant"][n] = ("meme", [o])
            out["apres"][o] = n
    if not TB.has(con, "ref", "formation_etablissement"):
        return out
    by: dict = {}
    opts = {c: norm(_option(n)) for c, n in con.execute("SELECT cod_aff_form, nom_long FROM core.cartographie WHERE carto_session = ?",
                                                        [e["session_precedente"]]).fetchall()}
    for cod, pid, fili, fil, ville in con.execute("""SELECT f.cod_aff_form, r.id_resolu, f.fili, f.fil_lib_voe_acc, f.ville_etab FROM core.formation_year f
            JOIN ref.formation_etablissement r USING (session, cod_aff_form)
            WHERE f.session = ? AND f.fili IN ('PASS', 'Licence_Las') AND r.id_resolu IS NOT NULL ORDER BY 1""", [latest]).fetchall():
        by.setdefault(pid, []).append((cod, fili, norm(fil), norm(ville)))
    for cod, _uai, _etab, nom, ville, typ, pid in new:
        if "LPS - Licence Portail Santé" not in (typ or ""):
            continue
        sujet = re.sub(r"^licence portail sante ?", "", norm(nom))
        got = []
        for f in ("Licence_Las", "PASS"):         # the same subject first, then the university's PASS
            rows = [r for r in by.get(pid, []) if r[1] == f and (f == "PASS" or (r[2] and (sujet == r[2] or sujet.startswith(r[2] + " "))))]
            here = [r for r in rows if r[3] == norm(ville)]
            # the PASS whose option is the licence's subject comes first
            got += [r[0] for r in sorted(here or rows, key=lambda r: f == "PASS" and not (opts.get(r[0]) and sujet == opts[r[0]]))]
        if got:
            out["avant"][cod] = ("sante", got)
    return out


def liens(con) -> dict:
    from . import carte as CA
    return CA.once(_CACHE, CA._fingerprint(con), lambda: _liens(con))


def lire(con, cod: str) -> dict | None:
    """What the card of the new formation unfolds: {"cod_aff_form", "genre", "autres", "formations": [{cod_aff_form, formation,
    etablissement, ville, sigle, annees: [[session, official rate]]}]}; None when nothing is linked."""
    genre, codes = liens(con)["avant"].get(cod, (None, []))
    if not codes:
        return None
    rows: dict = {}
    noms = dict(con.execute("SELECT cod_aff_form, nom_long FROM core.cartographie WHERE carto_session = ? AND list_contains(?, cod_aff_form)",
                            [CS.etat(con)["session_precedente"], codes]).fetchall())
    for r in con.execute("""SELECT cod_aff_form, session, g_ea_lib_vx, ville_etab, lib_for_voe_ins, detail_forma, fili, taux_acces_ens
            FROM core.formation_year WHERE list_contains(?, cod_aff_form) ORDER BY session""", [codes]).fetchall():
        x = rows.setdefault(r[0], {"cod_aff_form": r[0], "annees": []})
        x.update({"etablissement": r[2], "ville": r[3], "formation": r[4], "precision": (f"option {_option(noms.get(r[0]))}" if r[6] == "PASS" and _option(noms.get(r[0])) else r[5]),
                  "sigle": {"PASS": "PASS", "Licence_Las": "L.AS"}.get(r[6]) if genre == "sante" else None})      # the latest name wins
        x["annees"].append([r[1], None if r[7] is None else float(r[7])])
    fs = [rows[c] for c in codes if c in rows]
    return {"cod_aff_form": cod, "genre": genre, "formations": fs[:MAX_LIGNES], "autres": max(0, len(fs) - MAX_LIGNES)}


def apres(con, cod: str) -> dict | None:
    """The new code of a formation that left the map, for its old page: {"session", "cod_aff_form", "formation", "etablissement", "fiche_url"}."""
    n = liens(con)["apres"].get(cod)
    if not n:
        return None
    r = con.execute("SELECT carto_session, cod_aff_form, nom_long, etab_nom, fiche_url FROM core.carto_nouvelle WHERE cod_aff_form = ?", [n]).fetchone()
    return dict(zip(("session", "cod_aff_form", "formation", "etablissement", "fiche_url"), r)) if r else None
