"""Tension of the public-service families read in the DGAFP concours (pre-registration v42, shadow).

The France Travail API measures no tension for P0Z, P1Z, P2Z, P4Z (recruitment by concours): v41 gave them the median of the
measured families. v42 reads the DGAFP annual report 2026 (« Recrutements externes », owner upload) through the owner-validated
table `docs/robustesse/table-concours-familles.csv`:

- an index per concours = 0.45 rareté + 0.40 postes non pourvus + 0.15 absentéisme, each component centred and reduced over the
  retained concours (weights brought back to 1 when one is missing);
- a family's index = the mean of its concours weighted by their posts;
- the Dares scale by an OLS line over the « repère » families (v40 levels), published only with >= 8 families, a rank correlation
  >= 0.5 and β > 0; the measured families then get α + β x, the residual standard deviation, confidence « réduite » (« faible »
  on one concours).

Computed ONCE by `scripts/tension_concours_calcul.py` into `docs/robustesse/tension-concours.json` (`EMPREINTE_RESULTAT`); read
afterwards from that frozen file only (`stored`). Nothing a student reads changes.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "rm42"
SOURCE = ROOT / "data" / "sources" / "ra_2026_recrutements_externes.zip"
EMPREINTE_SOURCE = "b1a4b0876c3657778332eb925575a3cd959e619cdc6b47f3f553b6cc5c148373"
TABLE = ROOT / "docs" / "robustesse" / "table-concours-familles.csv"
EMPREINTE_TABLE = "8f7587afcf2ddac0ac720671ef62d5a88da179451a83ae7c83ca05d244fcd5e4"
RESULTAT = ROOT / "docs" / "robustesse" / "tension-concours.json"
EMPREINTE_RESULTAT = "984570e93cc14591fbc1add2a35b36c2361e4cddd2f373a2384d0399cf08a0cf"   # set in its own commit once the result is computed

CLASSEUR_FPT = "RA2026_Recrutements_externes_donnees_comp_FPT.xlsx"
CLASSEUR_SERIES = "RA2026_Recrutements_externes_donnees_comp_indicateurs_pour_certains_concours.xlsx"

POIDS = {"rarete": 0.45, "non_pourvus": 0.40, "absenteisme": 0.15}
POSTES_MIN = 10
SESSIONS_SERIE = 3
FAMILLES_MIN = 8
ACCORD_MIN = 0.5
MESUREES = ("P0Z", "P1Z", "P2Z", "P4Z")
COUVERTURE = ("la police nationale, la gendarmerie, l'armée et les corps de l'État autres que les attachés et les "
              "administrateurs")


class DonneeManquante(ValueError):
    pass


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def table(path: Path | None = None, empreinte: str | None = EMPREINTE_TABLE) -> list[dict]:
    """The frozen corps table (v42 section 1); another file raises."""
    p = path or TABLE
    if empreinte is not None and _sha(p) != empreinte:
        raise ValueError("tableau des concours : le fichier n'a pas l'empreinte gelée")
    with p.open(newline="") as f:
        return [r | {"n": int(r["n"])} for r in csv.DictReader(f)]


def _num(v) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        s = v.strip().replace(" ", "").replace(" ", "").replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return None
    return None


def _txt(v) -> str:
    return re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else ""


def _col(head: list, nom: str) -> int:
    for i, v in enumerate(head):
        if _txt(v).lower().startswith(nom.lower()):
            return i
    raise DonneeManquante(f"colonne « {nom} » absente")


def lire_figure_corps(rows: list[tuple]) -> dict:
    """A 2024 figure by corps (FPT figure 4 or figure 7): label -> postes, inscrits, présents, admis (women + men totals).

    The header row names « Postes offerts », « Inscrits », « Présents », (« Admissibles »), « Admis »; each count but the posts
    has three sub-columns H, F, Total: the total is the third. A label read twice gets no figure (no row order decides)."""
    head = next((list(r) for r in rows if any(_txt(v).lower().startswith("postes offerts") for v in r)), None)
    if head is None:
        raise DonneeManquante("en-tête « Postes offerts » absent")
    cp = _col(head, "Postes offerts")
    ci, cpr = _col(head, "Inscrits") + 2, _col(head, "Présents") + 2
    adm = [i for i, v in enumerate(head) if _txt(v) == "Admis"]
    if len(adm) != 1:
        raise DonneeManquante("colonne « Admis » absente ou double")
    ca = adm[0] + 2
    out = {}
    for r in rows:
        lab = _txt(r[0]) if r else ""
        if not lab or len(r) <= max(cp, ci, cpr, ca):
            continue
        po = _num(r[cp])
        if po is None:
            continue
        if lab in out:
            out[lab] = None                     # a label read twice: no figure
            continue
        out[lab] = {"postes": po, "inscrits": _num(r[ci]), "presents": _num(r[cpr]), "admis": _num(r[ca])}
    return out


def _annee(v) -> int | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool) and 1980 <= v <= 2100 and float(v).is_integer():
        return int(v)
    m = re.match(r"\s*((?:19|20)\d\d)", v) if isinstance(v, str) else None
    return int(m.group(1)) if m else None


def lire_serie(rows: list[tuple], bloc: str) -> dict:
    """A long series (« indicateurs pour certains concours »): the FIRST block whose name is `bloc`, its rows Postes, Inscrits,
    Présents, Admis per year (H and F rows skipped; « Admissibles » and « Sélectivité » are not read)."""
    head = next((r for r in rows if sum(_annee(v) is not None for v in r[1:]) >= 5), None)
    if head is None:
        raise DonneeManquante("ligne des années absente")
    ans = {i: _annee(v) for i, v in enumerate(head) if i and _annee(v) is not None}
    # a block's name may carry a footnote star (« Concours externe* », directeur d'hôpital): the star is not part of the name
    deb = next((k for k, r in enumerate(rows) if r and _txt(r[0]).rstrip("*").strip() == bloc
                and not any(_num(v) is not None for v in r[1:])), None)
    if deb is None:
        raise DonneeManquante(f"bloc « {bloc} » absent")
    lus = {}
    for r in rows[deb + 1:]:
        lab = _txt(r[0]) if r else ""
        if lab and not any(_num(v) is not None or _txt(v) in ("-", "nd") for v in r[1:]):
            break                               # the next block's name
        cle = ("postes" if lab.lower().startswith("postes") else "inscrits" if lab == "Inscrits" else
               "presents" if lab == "Présents" else "admis" if lab == "Admis" else None)
        if cle and cle not in lus:
            lus[cle] = {a: _num(r[i]) if i < len(r) else None for i, a in ans.items()}
    if "presents" not in lus or "admis" not in lus:
        raise DonneeManquante(f"bloc « {bloc} » : présents ou admis absents")
    out = {}
    for a in sorted(set(ans.values())):
        out[a] = {k: lus[k].get(a) if k in lus else None for k in ("postes", "inscrits", "presents", "admis")}
    return out


def sessions_serie(serie: dict, n: int = SESSIONS_SERIE) -> list[dict]:
    """v42 section 1: the last `n` years where the présents and the posts (else, with no posts row at all, the admits) are
    published and positive. A series with no posts row takes its admits as posts (`postes_admis`)."""
    sans_postes = all(v["postes"] is None for v in serie.values())
    bons = []
    for a in sorted(serie):
        v = serie[a]
        po = v["admis"] if sans_postes else v["postes"]
        if v["presents"] and v["presents"] > 0 and po and po > 0:
            bons.append({"annee": a, "postes": po, "inscrits": v["inscrits"], "presents": v["presents"],
                         "admis": None if sans_postes else v["admis"], "postes_admis": sans_postes})
    return bons[-n:]


def composantes(sessions: list[dict]) -> dict | None:
    """v42 section 2: each component per session, then the mean of the sessions; None when no session or < 10 posts."""
    if not sessions:
        return None
    postes = sum(s["postes"] for s in sessions) / len(sessions)
    if postes < POSTES_MIN or any(not s["presents"] or s["presents"] <= 0 for s in sessions):
        return None
    r = [-math.log(s["presents"] / s["postes"]) for s in sessions]
    d = [max(0.0, 1 - s["admis"] / s["postes"]) for s in sessions if s["admis"] is not None]
    a = [1 - s["presents"] / s["inscrits"] for s in sessions if s["inscrits"]]
    moy = lambda v: sum(v) / len(v) if len(v) == len(sessions) else None    # a component is read in every session or not at all
    return {"postes": postes, "rarete": moy(r), "non_pourvus": moy(d), "absenteisme": moy(a),
            "sessions": [s.get("annee", 2024) for s in sessions]}


def indices(comps: dict) -> dict:
    """v42 section 2: centred-reduced components over the retained concours (n − 1), weights brought back to 1 when missing."""
    z = {}
    for k in POIDS:
        v = [c[k] for c in comps.values() if c[k] is not None]
        if len(v) < 2:
            raise DonneeManquante(f"composante {k} : moins de deux concours")
        m = sum(v) / len(v)
        s = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        if s == 0:
            raise DonneeManquante(f"composante {k} : aucune dispersion")
        z[k] = (m, s)
    out = {}
    for n, c in comps.items():
        num = den = 0.0
        for k, w in POIDS.items():
            if c[k] is not None:
                num += w * (c[k] - z[k][0]) / z[k][1]
                den += w
        out[n] = num / den
    return out


def familles(lignes: list[dict], comps: dict, idx: dict) -> dict:
    """v42 section 3: a family's index = the mean of its retained concours weighted by their posts."""
    acc = {}
    for l in lignes:
        n = l["n"]
        if n not in idx:
            continue
        a = acc.setdefault(l["famille"], {"role": l["role"], "num": 0.0, "postes": 0.0, "concours": []})
        if a["role"] != l["role"]:
            raise ValueError(f"famille {l['famille']} : deux rôles dans le tableau")
        a["num"] += comps[n]["postes"] * idx[n]
        a["postes"] += comps[n]["postes"]
        a["concours"].append(n)
    return {f: {"role": a["role"], "indice": a["num"] / a["postes"], "postes": a["postes"], "concours": sorted(a["concours"])}
            for f, a in acc.items()}


def _rangs(v: list[float]) -> list[float]:
    o = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(o):
        j = i
        while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
            j += 1
        for k in o[i:j + 1]:
            r[k] = (i + j) / 2
        i = j + 1
    return r


def _pearson(x: list[float], y: list[float]) -> float:
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return sxy / (sx * sy) if sx and sy else float("nan")


def calage(fams: dict, niveaux: dict) -> dict:
    """v42 section 4: OLS y = α + β x over the repère families having a v40 level; the gate; the measured families' levels."""
    rep = sorted(f for f, v in fams.items() if v["role"] == "repère" and f in niveaux)
    x, y = [fams[f]["indice"] for f in rep], [niveaux[f] for f in rep]
    res = {"repere": rep, "n": len(rep), "seuil_familles": FAMILLES_MIN, "seuil_accord": ACCORD_MIN}
    if len(rep) < 3:
        return res | {"publie": False, "spearman": None, "alpha": None, "beta": None, "ecart_type": None, "niveaux": {}}
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxx = sum((a - mx) ** 2 for a in x)
    beta = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx
    alpha = my - beta * mx
    ssr = sum((b - alpha - beta * a) ** 2 for a, b in zip(x, y))
    tot = sum((b - my) ** 2 for b in y)
    rho = _pearson(_rangs(x), _rangs(y))
    et = math.sqrt(ssr / (len(rep) - 2))
    publie = len(rep) >= FAMILLES_MIN and rho >= ACCORD_MIN and beta > 0
    nv = {}
    if publie:
        for f in MESUREES:
            if f in fams and fams[f]["role"] == "mesurée":
                nv[f] = {"niveau": alpha + beta * fams[f]["indice"], "ecart_type": et,
                         "confiance": "faible" if len(fams[f]["concours"]) == 1 else "réduite"}
    return res | {"publie": publie, "spearman": rho, "alpha": alpha, "beta": beta, "r2": 1 - ssr / tot if tot else None,
                  "ecart_type": et, "niveaux": nv}


def _classeur(z: zipfile.ZipFile, nom: str):
    import openpyxl
    return openpyxl.load_workbook(io.BytesIO(z.read(nom)), read_only=True, data_only=True)


def lire_source(path: Path | None = None, empreinte: str | None = None) -> dict:
    """The three readers on the owner's zip: {"fpt4": {...}, "vdp7": {...}, "series": {(figure, bloc): {...}}}."""
    p = path or SOURCE
    if empreinte is not None and _sha(p) != empreinte:
        raise ValueError("rapport DGAFP : le fichier n'a pas l'empreinte gelée")
    z = zipfile.ZipFile(p)
    fpt = _classeur(z, CLASSEUR_FPT)
    ser = _classeur(z, CLASSEUR_SERIES)
    return {"fpt4": lire_figure_corps(list(fpt["Figure 4"].iter_rows(values_only=True))),
            "vdp7": lire_figure_corps(list(fpt["Figure 7"].iter_rows(values_only=True))),
            "series": ser}


def calcule(lignes: list[dict], src: dict, niveaux: dict) -> dict:
    """v42 sections 1-4 on read data. `src["series"]` is a workbook or a dict {figure: rows}."""
    comps, lus, ecartes = {}, {}, {}
    for l in lignes:
        if l["role"] == "écarté":
            continue
        n = l["n"]
        if l["lecteur"] in ("fpt4", "vdp7"):
            v = src[l["lecteur"]].get(l["cle"])
            if v is None:
                ecartes[n] = "intitulé absent ou lu deux fois"
                continue
            sess = [v] if v["postes"] and v["postes"] > 0 and v["presents"] is not None else []
        elif l["lecteur"] == "serie":
            ser = src["series"]
            rows = ser[l["figure"]] if isinstance(ser, dict) else list(ser[l["figure"]].iter_rows(values_only=True))
            sess = sessions_serie(lire_serie(rows, l["cle"]))
        else:
            raise ValueError(f"lecteur inconnu : {l['lecteur']}")
        c = composantes(sess)
        if c is None:
            ecartes[n] = f"moins de {POSTES_MIN} postes ou aucun présent"
            continue
        comps[n] = c
        lus[n] = sess
    idx = indices(comps)
    fams = familles(lignes, comps, idx)
    cal = calage(fams, niveaux)
    return {"version": VERSION, "poids": POIDS, "postes_min": POSTES_MIN, "sessions_serie": SESSIONS_SERIE,
            "concours": {str(n): {"corps": next(l["corps"] for l in lignes if l["n"] == n),
                                  "famille": next(l["famille"] for l in lignes if l["n"] == n),
                                  "role": next(l["role"] for l in lignes if l["n"] == n), **comps[n], "indice": idx[n]}
                         for n in sorted(comps)},
            "ecartes": {str(n): r for n, r in sorted(ecartes.items())},
            "familles": fams, "calage": cal, "non_couvert": COUVERTURE}


def stored(path: Path | None = None) -> dict | None:
    """The published result; None when absent; a file whose digest is not `EMPREINTE_RESULTAT` raises."""
    p = path or RESULTAT
    if not p.exists():
        return None
    body = p.read_bytes()
    if EMPREINTE_RESULTAT is None or hashlib.sha256(body).hexdigest() != EMPREINTE_RESULTAT:
        raise ValueError("tension des concours : le fichier publié n'a pas l'empreinte gelée")
    return json.loads(body)


def niveaux_publies(r: dict | None = None) -> dict:
    """v42 section 4: {family: {niveau, ecart_type, confiance}} when the gate passed, else {}."""
    r = stored() if r is None else r
    if not r or not r["calage"]["publie"]:
        return {}
    return r["calage"]["niveaux"]
