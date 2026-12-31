"""Sprint 12: "Du métier aux formations", the reverse of the formation page's jobs card.

A job (Onisep Idéo fiche métier) is linked to the Onisep diploma sheets that list it; each diploma sheet that
matches a Parcoursup filière (onisep.match: BTS, BUT, licence, IFSI, EFTS) brings the formations of the latest
campaign that prepare it. Everything is the formation card read backwards, so both pages always agree
(red team M3): same sheets, same access flag ("accessible avec ce diplôme" when the job's minimum level is at most
the diploma's level read from its own sheet, "après une poursuite d'études" otherwise).

The list is NATIONAL: an establishment is listed because it prepares the diploma, never because it places its
students in the job. Nothing here is a chance or a promise of a job. Formations are listed in a neutral order
(académie, town, establishment), never by selectivity or "chances".

The job catalogue is sent whole (`/api/metiers` takes no parameter) and searched in the browser: what a student
looks for never reaches the server (as for the lycée, sprint 4).
"""
from __future__ import annotations

import re

from . import bmo as BMO
from . import salaires_metier as SM
from . import emploi2030 as E30
from . import ia_exposition as IA
from . import nomenclatures as NM
from . import onisep as ON
from . import parcours as PA
from .search import _db_key, clean_complement, fold

MET_ID = re.compile(r"^MET\.\d{1,6}$")
ORDER = {"direct": 0, None: 1, "poursuite": 2}


def _has(con) -> bool:
    return ON._has(con, "onisep_metier") and ON._has(con, "onisep_metier_libelle")


def titre(nom: str | None, masculin: str | None, feminin: str | None) -> str:
    """The job's name as a title (PR M1, owner 2026-12-01): « Infirmier / Infirmière » from the sheet's own masculine and
    feminine forms, one form when they are the same word (« Comptable »), the sheet's name when it prints no form."""
    cap = lambda x: x[:1].upper() + x[1:]
    m, f = (masculin or "").strip(), (feminin or "").strip()
    if not m and not f:
        return cap((nom or "").strip())
    if not m or not f or fold(m) == fold(f):
        return cap(m or f)
    # one form already written as both (MET.8236: « ingénieur / ingénieure d'exploitation… »): that form as printed
    if (" / " in f) != (" / " in m):
        return cap(f if " / " in f else m)
    # a synonym in brackets is read apart: « Webmestre (administrateur / administratrice de site) »
    pa, pb = (re.fullmatch(r"([^()]+) \(([^()]+)\)", x) for x in (m, f))
    if pa and pb and pa[2] != pb[2]:
        tete = cap(pa[1]) if fold(pa[1]) == fold(pb[1]) else _deux(cap(pa[1]), cap(pb[1]))
        return f"{tete} ({_deux(pa[2], pb[2])})"
    return _deux(cap(m), cap(f))


def _deux(m: str, f: str) -> str:
    """The words both forms end with are written once: « Développeur / Développeuse informatique »."""
    a, b = m.split(), f.split()
    k = 0
    while k < min(len(a), len(b)) - 1 and a[-1 - k] == b[-1 - k]:
        k += 1
    tail = " " + " ".join(a[len(a) - k:]) if k else ""
    return f"{' '.join(a[:len(a) - k])} / {' '.join(b[:len(b) - k])}{tail}"


def _genres(con, met_id: str | None = None) -> dict:
    if not ON._has(con, "onisep_metier_genre"):
        return {}
    sql = "SELECT met_id, masculin, feminin FROM core.onisep_metier_genre" + (" WHERE met_id = ?" if met_id else "")
    return {m: (a, b) for m, a, b in con.execute(sql, [met_id] if met_id else []).fetchall()}


FIRST_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-ÖØ-Ý«])")


def first_sentence(text: str | None) -> str | None:
    """The first sentence of the sheet's presentation, whole (the list clamps it to two lines; never cut and « … »-ed here)."""
    t = " ".join((text or "").split())
    return FIRST_SENTENCE.split(t, 1)[0] if t else None


def _fiches(con, met_id: str | None = None) -> tuple[dict, dict, dict]:
    """PR M2: ({job: presentation}, {job: [(interest id, label)]}, {job: [associated job]}) as the sheet publishes them."""
    w, a = (" WHERE met_id = ?", [met_id]) if met_id else ("", [])
    acc = dict(con.execute("SELECT met_id, accroche FROM core.onisep_metier_fiche" + w, a).fetchall()) \
        if ON._has(con, "onisep_metier_fiche") else {}
    ints: dict = {}
    if ON._has(con, "onisep_metier_interet"):
        for m, i, lab in con.execute("SELECT met_id, interet, libelle FROM core.onisep_metier_interet" + w + " ORDER BY met_id, interet", a).fetchall():
            ints.setdefault(m, []).append((i, lab))
    ass: dict = {}
    if ON._has(con, "onisep_metier_associe"):
        for m, x in con.execute("SELECT met_id, associe FROM core.onisep_metier_associe" + w + " ORDER BY met_id, associe", a).fetchall():
            ass.setdefault(m, []).append(x)
    return acc, ints, ass


def interest_label(label: str) -> str:
    """Onisep's « j'aime bouger » as a chip: its first letter capitalised, nothing else changed."""
    return label[:1].upper() + label[1:]


def catalogue(con) -> dict:
    """Every job with its search labels and how many diplomas / Parcoursup formations lead to it.
    PR M1: + its title, its route status (parcours.py) and the number of DISTINCT formations where its studies can START
    (`n_depart`, the union of its routes; `n_formations` keeps counting those that prepare its diplomas directly)."""
    if not _has(con):
        return {"fields": [], "rows": []}
    genres, starts = _genres(con), PA.start_counts(con)
    acc, ints, _ass = _fiches(con)
    # PR M2: Onisep's « centres d'intérêt », sent once (id, label, number of jobs), each job carrying the indexes of its own
    seen: dict = {}
    for lst in ints.values():
        for i, lab in lst:
            seen.setdefault(i, [interest_label(lab), 0])[1] += 1
    order = sorted(seen, key=lambda i: fold(seen[i][0]))
    pos = {i: n for n, i in enumerate(order)}
    ranks = dict(con.execute("SELECT met_id, niveau_rang FROM core.onisep_metier").fetchall())
    labels = {}
    for mid, lab in con.execute("SELECT met_id, libelle FROM core.onisep_metier_libelle ORDER BY met_id, kind, libelle").fetchall():
        labels.setdefault(mid, []).append(lab)
    counts = dict((m, (d, f)) for m, d, f in con.execute("""
        SELECT fm.met_id, count(DISTINCT fm.for_id), count(DISTINCT l.cod_aff_form)
        FROM core.onisep_formation_metier fm LEFT JOIN core.onisep_link l USING (for_id) GROUP BY 1""").fetchall())
    rows = []
    for mid, nom, lvl in con.execute("SELECT met_id, nom, niveau_acces_min FROM core.onisep_metier ORDER BY nom").fetchall():
        d, f = counts.get(mid, (0, 0))
        statut, n_dep = starts.get(mid, (None, 0))
        rows.append([mid, nom, lvl, d, f, [x for x in labels.get(mid, []) if x != nom], titre(nom, *genres.get(mid, (None, None))),
                     statut, n_dep, first_sentence(acc.get(mid)), sorted(pos[i] for i, _l in ints.get(mid, [])), ranks.get(mid)])
    return {"fields": ["id", "nom", "niveau_acces_min", "n_diplomes", "n_formations", "libelles", "titre", "statut", "n_depart",
                       "accroche", "interets", "niveau_rang"],
            "interets": [[i, seen[i][0], seen[i][1]] for i in order], "rows": rows}


_NOMS: dict = {}            # {warehouse: {name: [(0 the job's own name / 1 an Onisep synonym, nom, id)]}}, read once (42 ms otherwise, at every search)
_LIAISON = {"a", "au", "aux", "en", "dans", "sur", "pres", "de", "d", "du", "des", "le", "la", "les", "l", "vers", "metier", "metiers", "devenir"}      # « dentiste à Marseille »

# a synonym that is also a word of another job's name says nothing (« interprète »), except these, whose job is the one everybody means
_SURS = {"policier", "policiere", "juge", "enseignant", "enseignante", "auteur", "biologiste", "physicien", "physicienne", "codeur", "codeuse",
         "restaurateur", "restauratrice", "surveillant", "surveillante", "charge de communication", "chargee de communication"}


def _cle(x: str | None) -> str:
    return " ".join(re.sub(r"[-'’/]", " ", fold(x or "")).split())


def _singulier(cle: str) -> str:
    """The names and the typed words are compared without the final « s » of their words: a plural is read as its singular, the
    ambiguity check included (« interprètes » gave the singer's job while « interprète » gave none: Codex, PR 366)."""
    return re.sub(r"(?<=\w\w)s\b", "", cle)


def _noms(con) -> dict:
    base = _db_key(con)                                    # the search index's own key: a rebuilt warehouse is read again
    lu = _NOMS.get(base)
    if lu is None:
        out: dict = {}
        for mid, nom, lab, kind in con.execute("""SELECT m.met_id, m.nom, l.libelle, l.kind FROM core.onisep_metier m
                LEFT JOIN core.onisep_metier_libelle l USING (met_id)""").fetchall():
            for rang, x in ((0, nom), (0 if kind == "metier" else 1, lab)):       # « écrivain » is the masculine of « écrivain/e », a synonym of « critique d'art »
                if x:
                    out.setdefault(_singulier(_cle(x)), set()).add((rang, nom, mid))
        lu = {k: sorted(v) for k, v in out.items()}
        _NOMS.clear()
        _NOMS[base] = lu                                   # returned as read: another request may empty the store meanwhile
    return lu


def sans_liaison(mots: str) -> str:
    """The words without the little ones at both ends (« dentiste à » once the town is out, « le métier de notaire »)."""
    w = _cle(mots).split()
    while w and w[0] in _LIAISON:
        w.pop(0)
    while w and w[-1] in _LIAISON:
        w.pop()
    return " ".join(w)


def nommes(con, mots: str, limite: int = 2) -> list[list[str]]:
    """January 2027, sprint 2 (audit 13: « dentiste », « avocat », « notaire » found nothing): the jobs whose name or Onisep search label
    IS the typed words (case, accents, hyphens, a final « s » and the little words around aside), never a near one. A job's own name
    (masculine, feminine) goes alone: its synonyms are other jobs. A synonym that is also a word of another job's own name
    is ambiguous: nothing is said. [[id, title], ...]"""
    k = _singulier(_cle(mots))
    if len(k) < 3 or not _has(con):
        return []
    noms, vus = _noms(con), []
    k = k if k in noms else _singulier(sans_liaison(mots))             # « forgeron/ne industriel/le » ends with a little word of its own
    trouves = list(noms.get(k, ()))
    if trouves and trouves[0][0]:
        porteurs = {x[2] for cle, xs in noms.items() if re.search(rf"\b{re.escape(k)}\b", cle) for x in xs if not x[0]}
        siens = [t for t in trouves if t[2] in porteurs]   # « kinésithérapeute »: its job's own name carries the word
        if porteurs and not siens and k not in _SURS:
            return []                                      # « interprète »: a synonym of « chanteur », a word of « traducteur-interprète »
        trouves = siens or trouves
    for _rang, nom, mid in [x for x in trouves if x[0] == trouves[0][0]]:
        if mid not in [m for m, _n in vus]:
            vus.append((mid, nom))
    return [[mid, titre(nom, *_genres(con, mid).get(mid, (None, None)))] for mid, nom in vus[:limite]]


def detail(con, met_id: str) -> dict | None:
    """One job: its diplomas (by level), the access flag of each, and the Parcoursup formations preparing them."""
    if not MET_ID.match(met_id or "") or not ON._has(con, "onisep_metier"):
        return None
    job = con.execute("SELECT met_id, nom, niveau_acces_min, niveau_rang FROM core.onisep_metier WHERE met_id = ?", [met_id]).fetchone()
    if job is None:
        return None
    mid, nom, lvl, rank = job
    romes = [r for (r,) in con.execute("SELECT rome FROM core.onisep_metier_rome WHERE met_id = ? ORDER BY rome", [mid]).fetchall()] \
        if ON._has(con, "onisep_metier_rome") else []
    sheets = con.execute("""
        SELECT f.for_id, f.libelle, f.type, f.niveau_etudes FROM core.onisep_formation_metier fm
        JOIN core.onisep_formation f USING (for_id) WHERE fm.met_id = ? ORDER BY f.libelle""", [mid]).fetchall()
    fids = [s[0] for s in sheets]
    by_sheet = {}
    if fids:
        q = ", ".join("?" * len(fids))
        for fid, cod, fili, etab, ville, acad, filiere, comp, taux, capa, sel, form in con.execute(f"""
            SELECT l.for_id, l.cod_aff_form, l.fili, fy.g_ea_lib_vx, fy.ville_etab, fy.acad_mies, fy.fil_lib_voe_acc,
                   fy.lib_comp_voe_ins, fy.taux_acces_ens, fy.capa_fin, fy.select_form, fy.form_lib_voe_acc
            FROM core.onisep_link l JOIN core.formation_year fy ON fy.session = l.session AND fy.cod_aff_form = l.cod_aff_form
            WHERE l.for_id IN ({q})
            ORDER BY fy.acad_mies, fy.ville_etab, fy.g_ea_lib_vx, l.cod_aff_form""", fids).fetchall():
            by_sheet.setdefault(fid, {"fili": fili, "rows": []})["rows"].append(
                {"cod_aff_form": cod, "etablissement": etab, "ville": ville, "academie": acad, "filiere": filiere,
                 "complement": clean_complement({"lib_comp_voe_ins": comp, "g_ea_lib_vx": etab, "fili": fili,
                                                 "fil_lib_voe_acc": filiere, "form_lib_voe_acc": form}) or None,
                 "taux_acces_ens": taux, "capa_fin": capa, "selective": sel != "formation non sélective"})
    dips = []
    for fid, lib, typ, niv in sheets:
        p = by_sheet.get(fid)
        # the diploma level as the formation card reads it (ON.sheet_level), so both pages give the same flag
        level = ON.sheet_level([niv], p["fili"] if p else None)
        acces = None if rank is None or level is None else "direct" if rank <= level else "poursuite"
        dips.append({"id": fid, "libelle": lib, "type": typ, "niveau": niv, "niveau_rang": level, "acces": acces,
                     "url": ON.ONISEP_URL.format(kind="formation", id=fid), "parcoursup": p is not None,
                     "formations": p["rows"] if p else []})
    dips.sort(key=lambda d: (d["niveau_rang"] if d["niveau_rang"] is not None else 99, ORDER[d["acces"]], fold(d["libelle"])))
    n_form = len({f["cod_aff_form"] for d in dips for f in d["formations"]})
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    acc, ints, ass = _fiches(con, mid)
    noms = dict(con.execute(f"SELECT met_id, nom FROM core.onisep_metier WHERE met_id IN ({', '.join('?' * len(ass.get(mid, [])))})",
                            ass[mid]).fetchall()) if ass.get(mid) else {}
    gen = _genres(con) if noms else {}
    return {"accroche": acc.get(mid), "accroche_courte": first_sentence(acc.get(mid)), "interets": [interest_label(lab) for _i, lab in ints.get(mid, [])],
            # PR M2/M3: Onisep's « métiers associés » that are sheets of the catalogue, by title
            "associes": sorted(({"id": x, "titre": titre(noms[x], *gen.get(x, (None, None)))} for x in ass.get(mid, []) if x in noms),
                               key=lambda j: fold(j["titre"])),
            "id": mid, "nom": nom, "titre": titre(nom, *_genres(con, mid).get(mid, (None, None))), "niveau_acces_min": lvl, "niveau_rang": rank, "romes": romes, "session": latest,
            "url": ON.ONISEP_URL.format(kind="metier", id=mid),
            "codes": (codes := NM.for_metier(con, mid, romes)),
            "emploi2030": E30.for_codes(con, codes),
            "bmo": BMO.for_codes(con, codes),
            "ia": IA.for_codes(con, codes),
            # PR S2 (owner, 2026-12-01): the Insee mean salary of each profession of the job's families (salaires_metier.py)
            # sprint 12: withheld when every profession reached is another job, the profession named otherwise
            "salaires": (paie := SM.for_metier(con, mid, codes, (nom, *_genres(con, mid).get(mid, (None, None))))),
            # owner, 31 December 2026: Onisep's sentence on a beginner's gross salary, apart from Insee's net means
            "salaire_debutant": SM.debutant(con, mid, paie),
            # owner, 2026-11-14: the route from the bac to the job (entries on Parcoursup, the steps after them; parcours.py)
            "parcours": PA.for_metier(con, mid),
            "status": "ok" if n_form else "hors_parcoursup" if dips else "sans_diplome",
            "n_formations": n_form, "diplomes": dips}
