"""Links between formations and jobs validated by the owner (pre-registration v54, shadow, method page only).

The owner's consolidated table `data/sources/liens-v52-verifies.xlsx` (three reviews) decides each proposed link under five rules
(v54 section 3); the frozen table `docs/robustesse/liens-v52-proposes.csv` says which row of the table each formation belongs to
(the table the workbook was built from). Both are read only through their SHA-256 digests. π of a newly linked formation:
each ROME code weighs the same, each of its FAP-2009 codes kept by the level rule weighs the same, summed by family (v31).
"""
from __future__ import annotations

import collections
import csv
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = ROOT / "data" / "sources" / "liens-v52-verifies.xlsx"
PROPOSES = ROOT / "docs" / "robustesse" / "liens-v52-proposes.csv"
EMPREINTE_TABLE = "921ab6cc4c480af51d93ab47a8d2c17278402d563fbe908e18f9b8d5c108caa6"
EMPREINTE_PROPOSES = "08c1bd4f86a18eaa282fc3812123699a1bbd75f711f727e8be48d5a581714fec"

# v54 section 3: the sheets read and the columns that key their rows (exact names; a missing name stops the run)
CLES = {"Titres nationaux": ("Type", "Diplôme lu"), "Écoles": ("Établissement", "UAI"), "Masters": ("Mention",),
        "Replis": ("Type", "Formation"), "Règles annexes": ("Règle", "Fiche lue")}
COL_OK, COL_TYPE, COL_PROPOSES, COL_JUSTES, COL_CIBLES = (
    "Correct ?", "Type de correction", "Métiers (codes ROME)", "Codes justes (ROME v3)",
    "Familles FAP-2009 cibles (règle de niveau Dares)")
SANS_LIEN_TYPES = ("Séparer les formations ou niveaux", "Rattacher chaque formation à son titre exact",
                   "Vérifier le diplôme lu", "Codes à préciser (pas de consensus")          # rule 5
CORRIGES_TYPES = ("Codes ROME à corriger", "Code ROME invalide à corriger", "filtrer les familles par niveau")   # rule 2
# v54 section 4: the « Sans lien » rows that become « sans sortie » (preparatory years and établissement diplomas, no source)
SANS_LIEN_FEUILLE = "Sans lien"
COL_STATUT, COL_POURQUOI = "Statut de la proposition", "Pourquoi"
STATUT_PREPARATOIRE = "Pas de lien direct (année préparatoire)"
DIPLOMES_ETABLISSEMENT = ("Diplôme d'Etablissement", "Diplôme d'Université")
AUCUNE_SOURCE = "aucune source"
_ROME = re.compile(r"^\s*([A-N]\d{4})\b", re.M)
_FAM = re.compile(r"\b([A-Z]\d[A-Z])\b")


class Refus(RuntimeError):
    """A frozen input differs or a name is missing: nothing is read."""


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def codes_rome(cell) -> list[str]:
    """The ROME codes written at the start of each line of a cell (« F1101 Architecture… »), in order, once each."""
    return list(dict.fromkeys(_ROME.findall(str(cell or ""))))


def familles_cibles(cell) -> list[str]:
    """The three-character FAP-2009 families of the « Familles cibles » cell, before « ; écarter » (the families set aside)."""
    txt = str(cell or "").split(";")[0]
    return list(dict.fromkeys(_FAM.findall(txt)))


def decision(row: dict) -> dict:
    """v54 section 3, rules 1, 2 and 5: {statut, codes, cibles} of one row of the validated table."""
    ok = str(row.get(COL_OK) or "").strip()
    typ = str(row.get(COL_TYPE) or "")
    cibles = familles_cibles(row.get(COL_CIBLES))
    if ok == "Oui":
        return {"statut": "oui", "codes": codes_rome(row.get(COL_PROPOSES)), "cibles": cibles}
    if ok == "Non":
        if any(t in typ for t in SANS_LIEN_TYPES):
            return {"statut": "a_reprendre", "codes": [], "cibles": []}
        if any(t in typ for t in CORRIGES_TYPES):
            return {"statut": "corrige", "codes": codes_rome(row.get(COL_JUSTES)), "cibles": cibles}
    return {"statut": "a_reprendre", "codes": [], "cibles": []}


def table(path: Path | None = None) -> dict:
    """{(sheet, key...): decision} of the validated table, refused unless its digest is the frozen one."""
    import openpyxl
    p = path or TABLE
    if path is None and _sha(p) != EMPREINTE_TABLE:
        raise Refus("la table validée n'est pas celle du pré-enregistrement 54")
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    out = {}
    for feuille, cles in CLES.items():
        if feuille not in wb.sheetnames:
            raise Refus(f"feuille absente : {feuille}")
        rows = list(wb[feuille].iter_rows(values_only=True))
        h = [str(x) if x is not None else "" for x in rows[0]]
        for col in cles + (COL_OK, COL_TYPE, COL_PROPOSES, COL_JUSTES, COL_CIBLES):
            if col not in h:
                raise Refus(f"colonne absente : {feuille} / {col}")
        for r in rows[1:]:
            d = dict(zip(h, r))
            if d.get(COL_OK) is None:
                continue
            k = (feuille,) + tuple(str(d[c]) for c in cles)
            if k in out:
                raise Refus(f"ligne en double : {k}")
            out[k] = decision(d)
    return out


def sans_sortie(path: Path | None = None) -> set:
    """v54 section 4: {(type, formation title)} of the « Sans lien » rows read as « sans sortie »: a preparatory year, or an
    établissement diploma (« Diplôme d'Etablissement », « Diplôme d'Université »), with no source (« aucune source »)."""
    import openpyxl
    p = path or TABLE
    if path is None and _sha(p) != EMPREINTE_TABLE:
        raise Refus("la table validée n'est pas celle du pré-enregistrement 54")
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    if SANS_LIEN_FEUILLE not in wb.sheetnames:
        raise Refus(f"feuille absente : {SANS_LIEN_FEUILLE}")
    rows = list(wb[SANS_LIEN_FEUILLE].iter_rows(values_only=True))
    h = [str(x) if x is not None else "" for x in rows[0]]
    for col in ("Type", "Formation", COL_STATUT, COL_POURQUOI):
        if col not in h:
            raise Refus(f"colonne absente : {SANS_LIEN_FEUILLE} / {col}")
    out = set()
    for r in rows[1:]:
        d = dict(zip(h, r))
        if d.get("Type") is None:
            continue
        if str(d.get(COL_POURQUOI) or "").strip() != AUCUNE_SOURCE:
            continue
        if str(d.get(COL_STATUT) or "").strip() == STATUT_PREPARATOIRE or str(d.get("Formation")) in DIPLOMES_ETABLISSEMENT:
            out.add((str(d["Type"]), str(d["Formation"])))
    return out


def proposes(path: Path | None = None) -> dict:
    """{formation key: (sheet, key...)} from the frozen table of proposed links."""
    p = path or PROPOSES
    if path is None and _sha(p) != EMPREINTE_PROPOSES:
        raise Refus("la table des liens proposés n'est pas celle du pré-enregistrement 54")
    out = {}
    with open(p, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            n = len(CLES.get(r["feuille"], ("", "")))
            out[r["cle"]] = (r["feuille"],) + tuple([r["cle_ligne_1"], r["cle_ligne_2"]][:n])
    return out


def pi_lien(codes: list[str], cibles: list[str], faps: dict, membres: dict) -> tuple[dict, dict]:
    """Rules 3 and 4: {family: share}; a ROME code weighs the same as the others, each of its FAP-2009 codes whose family is a
    target weighs the same, summed by family. Returns (π, counts of codes without a family at the level and targets unreached)."""
    cib = set(cibles)
    gard = {}
    for r in codes:
        kept = sorted(fp for fp in faps.get(r, ()) if fp[:3] in cib and membres.get(fp[:3]) is not None)
        if kept:
            gard[r] = kept
    out: dict = collections.defaultdict(float)
    for r, kept in gard.items():
        for fp in kept:
            out[membres[fp[:3]]] += 1.0 / len(gard) / len(kept)
    atteintes = {fp[:3] for kept in gard.values() for fp in kept}
    pi = {k: v for k, v in sorted(out.items())}
    return pi, {"codes_sans_famille": len(codes) - len(gard), "cibles_non_atteintes": sorted(cib - atteintes)}


def liens(con, fams: list[dict], tab: dict | None = None, prop: dict | None = None) -> dict:
    """{formation key: {statut, feuille, pi, ...}} for every formation of the frozen table of proposed links."""
    from . import robustesse_demande_offre as D
    tab = table() if tab is None else tab
    prop = proposes() if prop is None else prop
    absentes = [k for k in prop.values() if k[0] != "Sans lien" and k not in tab]
    if absentes:                                         # every row matched before the warehouse is read
        raise Refus(f"ligne proposée absente de la table validée : {absentes[0]}")
    mem = D.membre_de(fams)
    faps = collections.defaultdict(set)
    for rome, fap in con.execute("SELECT DISTINCT rome, fap2009 FROM core.nomen_rome_fap2009").fetchall():
        faps[rome].add(fap)
    out = {}
    for cle, k in prop.items():
        if k[0] == "Sans lien":
            out[cle] = {"statut": "sans_lien", "feuille": k[0], "pi": {}}
            continue
        d = tab[k]
        pi, cpt = pi_lien(d["codes"], d["cibles"], faps, mem) if d["codes"] else ({}, {"codes_sans_famille": 0,
                                                                                    "cibles_non_atteintes": []})
        statut = d["statut"] if (d["statut"] == "a_reprendre" or pi) else "aucune_cible"
        out[cle] = {"statut": statut, "feuille": k[0], "pi": pi if statut in ("oui", "corrige") else {}, **cpt}
    return out


# ------------------------------------------------------------------------------------------------- v56: the owner's reprises

REPRISES = ROOT / "data" / "sources" / "liens-v54-reprises-final.xlsx"
EMPREINTE_REPRISES = "e4a42a6e322663614056b89e2721c6989714694f42b15da50d5d1ce0b94f2eb3"
F_REPRENDRE, F_PROPOSITIONS, F_FORMATIONS = "À reprendre", "Sans lien – propositions", "Sans lien – formations"
COL_CODE, COL_JUSTES_V56, COL_PROPOSITION_V56 = "Code formation", "Codes ROME justes", "Proposition (codes ROME v3)"
COL_COMMENTAIRE = "Commentaire"
COLONNES_V56 = {
    F_REPRENDRE: (COL_CODE, "Type", "Formation", COL_JUSTES_V56, COL_COMMENTAIRE),
    F_PROPOSITIONS: ("Type", "Formation", COL_OK, COL_PROPOSITION_V56, COL_JUSTES_V56, COL_COMMENTAIRE),
    F_FORMATIONS: ("Type", "Formation", COL_CODE, COL_OK, COL_JUSTES_V56, COL_COMMENTAIRE),
}
# v56 section 3: the diploma's level (« Bac + N » in its title, else its type) and the FAP-2009 levels kept for it
NIVEAU_TYPE = {"master": 5, "Licence": 3, "BUT": 3, "BTS": 2}
NIVEAUX_FAP = {5: ("cadres",), 4: ("intermediaires", "cadres"), 3: ("intermediaires", "cadres"), 2: ("intermediaires",)}
CONFIANCES = ("haute", "moyenne")
_ROME_TOUS = re.compile(r"\b([A-N]\d{4})\b")
_BAC = re.compile(r"Bac\s*\+\s*(\d)")
_CONF = re.compile(r"^\s*\[Confiance (\w+)\]")


def codes_tous(cell) -> list[str]:
    """v56 1: every ROME code of a cell, whatever the separator (space, comma, new line), in order, once each."""
    return list(dict.fromkeys(_ROME_TOUS.findall(str(cell or ""))))


def niveau_diplome(typ, formation) -> int | None:
    """v56 3: « Bac + N » read in the title, else the type's level; None when neither gives one."""
    m = _BAC.search(str(formation or ""))
    return int(m.group(1)) if m else NIVEAU_TYPE.get(str(typ or ""))


def niveau_fap(code: str) -> str:
    """v56 3: the FAP-2009 code's level, its fourth character (9 cadres, 7 or 8 professions intermédiaires, else employés
    et ouvriers)."""
    c = str(code)[3]
    return "cadres" if c == "9" else ("intermediaires" if c in "78" else "employes_ouvriers")


def confiance(cell) -> str | None:
    m = _CONF.match(str(cell or ""))
    return m.group(1).lower() if m else None


def pi_niveau(codes: list[str], niveau: int | None, faps: dict, membres: dict) -> tuple[dict, dict]:
    """v56 2-3: {family: share}. Each ROME code weighs the same; inside it, each FAP-2009 code of the diploma's levels weighs the
    same (a code with none at that level keeps all its codes: a fallback, counted); summed by family (v31). Returns (π, counts)."""
    gardes = NIVEAUX_FAP.get(niveau)
    gard, replis = {}, 0
    for r in codes:
        tous = sorted(fp for fp in faps.get(r, ()) if membres.get(fp[:3]) is not None)
        if not tous:
            continue
        kept = [fp for fp in tous if gardes is None or niveau_fap(fp) in gardes]
        if not kept:
            kept, replis = tous, replis + 1
        gard[r] = kept
    out: dict = collections.defaultdict(float)
    for r, kept in gard.items():
        for fp in kept:
            out[membres[fp[:3]]] += 1.0 / len(gard) / len(kept)
    return ({k: v for k, v in sorted(out.items())},
            {"codes": len(codes), "codes_sans_famille": len(codes) - len(gard), "replis_niveau": replis,
             "niveau_lu": gardes is not None})


def _feuille(wb, nom: str) -> list[dict]:
    if nom not in wb.sheetnames:
        raise Refus(f"feuille absente : {nom}")
    rows = list(wb[nom].iter_rows(values_only=True))
    h = [str(x) if x is not None else "" for x in rows[0]]
    for col in COLONNES_V56[nom]:
        if col not in h:
            raise Refus(f"colonne absente : {nom} / {col}")
    return [dict(zip(h, r)) for r in rows[1:] if any(v not in (None, "") for v in r)]


def reprises(path: Path | None = None) -> dict:
    """v56 1-2 and 4: {formation key: {statut, feuille, codes, niveau, confiance}}; statut « relie » or « sans_sortie ».
    Refused unless the file's digest is the frozen one; a missing name, a duplicate key, an unknown answer or a formation whose
    group is absent stops the reading."""
    import openpyxl
    p = path or REPRISES
    if path is None and _sha(p) != EMPREINTE_REPRISES:
        raise Refus("le fichier des reprises n'est pas celui du pré-enregistrement 56")
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    out: dict = {}

    def ajoute(cle, d):
        if not cle:
            raise Refus("code formation vide")
        if cle in out:
            raise Refus(f"formation en double : {cle}")
        out[cle] = d

    for r in _feuille(wb, F_REPRENDRE):                                    # rule 1
        codes = codes_tous(r[COL_JUSTES_V56])
        if not codes:
            raise Refus(f"« À reprendre » sans code : {r[COL_CODE]}")
        ajoute(str(r[COL_CODE] if r[COL_CODE] is not None else "").strip(), {"statut": "relie", "feuille": F_REPRENDRE, "codes": codes,
                                          "niveau": niveau_diplome(r["Type"], r["Formation"]),
                                          "confiance": confiance(r[COL_COMMENTAIRE])})
    groupes = {}
    for r in _feuille(wb, F_PROPOSITIONS):                                 # rule 2
        ok = str(r[COL_OK] or "").strip()
        if ok == "Oui":
            codes = codes_tous(r[COL_PROPOSITION_V56])
        elif ok == "Non":
            codes = codes_tous(r[COL_JUSTES_V56])
        else:
            raise Refus(f"réponse inconnue : {F_PROPOSITIONS} / {r['Type']} / {r['Formation']} : {ok!r}")
        k = (str(r["Type"]), str(r["Formation"]))
        if k in groupes:
            raise Refus(f"groupe en double : {k}")
        groupes[k] = codes
    for r in _feuille(wb, F_FORMATIONS):                                   # rule 3
        ok = str(r[COL_OK] or "").strip()
        k = (str(r["Type"]), str(r["Formation"]))
        if k not in groupes:
            raise Refus(f"groupe absent de « {F_PROPOSITIONS} » : {k}")
        if ok == "Oui":
            codes = groupes[k]
        elif ok == "Non":
            codes = codes_tous(r[COL_JUSTES_V56])
        else:
            raise Refus(f"réponse inconnue : {F_FORMATIONS} / {r[COL_CODE]} : {ok!r}")
        ajoute(str(r[COL_CODE] if r[COL_CODE] is not None else "").strip(), {"statut": "relie" if codes else "sans_sortie", "feuille": F_FORMATIONS,
                                          "codes": codes, "niveau": niveau_diplome(r["Type"], r["Formation"]),
                                          "confiance": confiance(r[COL_COMMENTAIRE])})
    return out


def liens_v56(con, fams: list[dict], rep: dict | None = None) -> dict:
    """{formation key: {statut, feuille, pi, confiance, counts}} of every formation of the reprises file (v56 2-4). Every code
    must be in the Dares ROME -> FAP-2009 table; a linked formation that keeps no family is « aucune_famille »."""
    from . import robustesse_demande_offre as D
    rep = reprises() if rep is None else rep
    mem = D.membre_de(fams)
    faps = collections.defaultdict(set)
    for rome, fap in con.execute("SELECT DISTINCT rome, fap2009 FROM core.nomen_rome_fap2009").fetchall():
        faps[rome].add(fap)
    inconnus = sorted({c for d in rep.values() for c in d["codes"] if c not in faps})
    if inconnus:
        raise Refus(f"code ROME absent de la table de la Dares : {inconnus[0]}")
    out = {}
    for cle, d in rep.items():
        if d["statut"] == "sans_sortie":
            out[cle] = {**d, "pi": {}, "codes": len(d["codes"]), "codes_sans_famille": 0, "replis_niveau": 0,
                        "niveau_lu": False}
            continue
        pi, cpt = pi_niveau(d["codes"], d["niveau"], faps, mem)
        out[cle] = {**d, **cpt, "statut": "relie" if pi else "aucune_famille", "pi": pi}
    return out


F_METHODE, LIGNE_A_VERIFIER = "Méthode et sources", "Lignes à vérifier"


def lignes_a_verifier(path: Path | None = None) -> str | None:
    """v56 2 rule 5: the owner's « Lignes à vérifier » sentence of the « Méthode et sources » sheet, as written."""
    import openpyxl
    p = path or REPRISES
    if path is None and _sha(p) != EMPREINTE_REPRISES:
        raise Refus("le fichier des reprises n'est pas celui du pré-enregistrement 56")
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    if F_METHODE not in wb.sheetnames:
        raise Refus(f"feuille absente : {F_METHODE}")
    for r in wb[F_METHODE].iter_rows(values_only=True):
        v = [str(x).strip() for x in r if x not in (None, "")]
        if v and v[0] == LIGNE_A_VERIFIER:
            return " ".join(v[1:]) or None
    return None
