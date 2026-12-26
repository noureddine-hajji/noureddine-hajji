"""Ranking criteria each formation used in its last campaign, on its formation page (owner, 2026-12-18: « Affiche les critères
de classement sur la fiche formation (dans l'onglet ce que le jury attend) »).

The harvest (scripts/criteres_classement.py, workflow mode "criteres") reads, on each live fiche, « le(s) descriptif(s)
détaillé(s) des critères de classement utilisés en 2026 », one per class of candidates (bac général, each techno series, bac pro,
…) and stores its rows in data/criteres/. Two formats:
  * « oad »: the page Parcoursup generates from its decision tool: the evaluations of the global note and their coefficients
    (grouped as notes, qualitative evaluations, Fiche Avenir), the subjects each one reads with their coefficient and source
    (bulletins of première / terminale, bac exams), the extra points (« modulations »), the Fiche Avenir grid, and how many files
    were handled, ranked and refused, with the global note under which a file was refused;
  * « libre »: the national template the formation filled by hand: its own text, section by section.

Rules:
  * Published values only, as printed: no coefficient is turned into a percentage, a weight or a score here; never a chance.
    A ranked file is not an admitted one, and the page says so.
  * The build checks what it can (an oad class whose evaluations do not add up to its printed total is left out whole, never
    half shown); every left-out class is in core.criteres_audit.
  * Size (Vercel's function limit, scripts/bundle.py): the rows go beside the warehouse (rapports.textes_path, like the fiches'
    grids), 64 formations per lzma block, each subject by its id in one dictionary; a free text keeps sections 02, 03 and the
    usual profile, each cut at LIBRE_MAX characters on a word, the rest on the fiche (measured 2026-12-19 on 856 fiches:
    about 7 MB for all 26,509).
  * Contacts as printed (owner, 2026-12-18), but those removed at their owner's request (coordonnees.RETIRES), masked again here.
"""
from __future__ import annotations

import csv
import json
import lzma
import re
from pathlib import Path

from . import coordonnees as CO
from . import rapports as RP
from . import tables as TB

CRITERES = Path(__file__).resolve().parents[1] / "data" / "criteres"
# the 2027 fiches link the descriptions « utilisés en 2026 »; a row read before the harvest stored the session (2026-12-18/19)
# is one of those
SESSION_DEFAUT = 2026
SRC = {"Bulletins de Première": "P", "Bulletins de Terminale": "T", "Épreuve de baccalauréat": "B", "Épreuve de baccaulauréat": "B"}
SRC_LABEL = {"P": "Bulletins de première", "T": "Bulletins de terminale", "B": "Épreuves du bac"}
GROUPES = {"notes": "Notes des bulletins et du bac", "qualitatif": "Éléments qualitatifs", "fiche_avenir": "Fiche Avenir"}
FA = {"methode": "Méthode de travail", "autonomie": "Autonomie", "engagement": "Engagements et responsabilités",
      "investissement": "Capacité à s'investir dans le travail", "avis": "Avis du chef d'établissement sur la capacité à réussir"}
# the classes of candidates, in the page's order; a code not listed keeps the series name the description prints
CLASSES = {"Generale": "Bac général", "STI2D": "Bac STI2D", "STMG": "Bac STMG", "ST2S": "Bac ST2S", "STL": "Bac STL",
           "STD2A": "Bac STD2A", "STAV": "Bac STAV", "STHR": "Bac STHR", "S2TMD": "Bac S2TMD", "P": "Bac professionnel",
           "PA": "Bac professionnel agricole", "E": "Bac européen", "BMA": "Brevet des métiers d'art", "BT": "Brevet de technicien"}
LIBRE_SECTIONS = ("02", "03", "profils")
LIBRE_MAX = 500
BLOC = 64
RULE_START = re.compile(r"^[+\-−×x]\s?\d")


def _read(path: Path) -> list[dict]:
    """One table of the criteria reading; a big one (matieres.csv) is stored in parts in a folder of the same name, by formation
    code (scripts/criteres_classement.py PARTS), and read back whole."""
    d = path.with_suffix("")
    files = sorted(d.glob("part-*.csv"), key=lambda p: int(p.stem.split("-")[1])) if d.is_dir() else []
    if files:
        return [r for p in files for r in csv.DictReader(open(p, encoding="utf-8"))]
    return list(csv.DictReader(open(path, encoding="utf-8"))) if path.exists() else []


def _num(x):
    try:
        v = float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return int(v) if v == int(v) else v


def cut(text: str, n: int = LIBRE_MAX) -> tuple[str, bool]:
    """(text, cut or not): at most n characters, ended on a sentence when one ends in the second half, else on a word."""
    t = re.sub(r"\s+", " ", text or "").strip()
    if len(t) <= n:
        return t, False
    head = t[:n]
    end = max(head.rfind(". "), head.rfind(" ; "))
    if end >= n // 2:
        return head[:end + 1].rstrip(" ;"), True
    return head[:head.rfind(" ")].rstrip(" ,;:") if " " in head else head, True


def join_rules(rows: list[str]) -> list[str]:
    """The extra-point rules as printed: a line that does not start a rule (« + 1 si … », « - 2 … ») continues the previous one
    (the PDF wraps long rules over two lines)."""
    out = []
    for r in rows:
        r = (r or "").strip()
        if not r:
            continue
        if out and not RULE_START.match(r):
            out[-1] = f"{out[-1]} {r}"
        else:
            out.append(r)
    return out


def _b36(n: int) -> str:
    s, o = "0123456789abcdefghijklmnopqrstuvwxyz", ""
    while True:
        o, n = s[n % 36] + o, n // 36
        if not n:
            return o


def encode_subjects(rows: list[tuple], ids: dict) -> str:
    """« T:0,3*2;P:1 »: per source, each subject's id (base 36), « *coef » when its coefficient is not 1, in the printed order."""
    by = {}
    for nom, src, coef in rows:
        by.setdefault(src, []).append(_b36(ids[nom]) + ("" if coef == 1 else f"*{coef:g}" if isinstance(coef, float) else f"*{coef}"))
    return ";".join(f"{s}:{','.join(v)}" for s, v in by.items())


def decode_subjects(code: str, names: dict) -> list[dict]:
    out = []
    for part in (code or "").split(";"):
        if ":" not in part:
            continue
        s, items = part.split(":", 1)
        for it in items.split(","):
            if not it:
                continue
            i, _, c = it.partition("*")
            out.append({"matiere": names.get(int(i, 36)), "source": SRC_LABEL.get(s, s), "coef": _num(c) if c else 1})
    return out


def assemble(src: Path) -> tuple[dict, dict, list[tuple]]:
    """({formation: [class, …]} in the stored form, {subject name: id}, audit rows)."""
    docs = _read(src / "documents.csv")
    ev, ma, mo, fa, li = {}, {}, {}, {}, {}
    for r in _read(src / "evaluations.csv"):
        ev.setdefault((r["cod_aff_form"], r["classe"]), []).append(r)
    for r in _read(src / "matieres.csv"):
        ma.setdefault((r["cod_aff_form"], r["classe"], r["evaluation"]), []).append(r)
    for r in _read(src / "modulations.csv"):
        mo.setdefault((r["cod_aff_form"], r["classe"], r["evaluation"]), []).append(r["regle"])
    for r in _read(src / "fiche_avenir.csv"):
        fa.setdefault((r["cod_aff_form"], r["classe"]), []).append(r)
    for r in _read(src / "libre.csv"):
        li.setdefault((r["cod_aff_form"], r["classe"]), []).append(r)
    count = {}
    for rows in ma.values():
        for r in rows:
            count[r["matiere"]] = count.get(r["matiere"], 0) + 1
    ids = {n: i for i, n in enumerate(sorted(count, key=lambda n: (-count[n], n)))}
    out, audit = {}, []
    for d in docs:
        cod, cl, fmt = d["cod_aff_form"], d["classe"], d["format"]
        x = {"c": cl, "s": d.get("serie") or "", "f": fmt, "y": _num(d.get("session")) or SESSION_DEFAUT}
        if fmt == "oad":
            evs = sorted(ev.get((cod, cl), []), key=lambda r: int(r["rang"] or 0))
            tot = _num(d.get("total"))
            if not evs:
                if d.get("manuel") != "oui":
                    audit.append((cod, cl, "écartée : aucune évaluation lue"))
                    continue
            elif tot is not None and abs(sum(_num(r["coef"]) or 0 for r in evs) - tot) > 0.01:
                audit.append((cod, cl, f"écartée : coefficients {sum(_num(r['coef']) or 0 for r in evs):g} ≠ total {tot:g}"))
                continue
            elif any(_num(r["coef"]) is None or r["groupe"] not in GROUPES for r in evs):
                audit.append((cod, cl, "écartée : évaluation sans coefficient ou sans groupe"))
                continue
            x["man"] = d.get("manuel") == "oui"
            x["tot"] = tot
            x["e"] = []
            for r in evs:
                subj = [(m["matiere"], SRC.get(m["source"], "?"), _num(m["coef"])) for m in ma.get((cod, cl, r["nom"]), [])]
                subj = [s for s in subj if s[2] is not None and s[1] != "?"]
                rules = [CO.garde(z) for z in join_rules(mo.get((cod, cl, r["nom"]), []))]
                x["e"].append([r["groupe"], CO.garde(r["nom"]), _num(r["sur"]), _num(r["coef"]), encode_subjects(subj, ids), rules])
            rows = fa.get((cod, cl))
            x["a"] = [[r["element"], r["pris"] == "oui", _num(r["coef"]), [_num(v) for v in r["valeurs"].split("|") if v]]
                      for r in rows if r["element"] in FA] if rows else None
            x["b"] = [_num(d.get(k)) for k in ("traites", "classes", "refuses", "seuil")]
        elif fmt == "libre":
            secs = []
            for r in li.get((cod, cl), []):
                if r["section"] in LIBRE_SECTIONS and r["texte"].strip():
                    t, c = cut(CO.garde(r["texte"]))
                    secs.append([r["section"], CO.garde(r["titre"]), t, c])
            secs.sort(key=lambda s: LIBRE_SECTIONS.index(s[0]))
            if not secs:
                audit.append((cod, cl, "écartée : texte libre sans section lisible"))
                continue
            x["l"] = secs
        out.setdefault(cod, []).append(x)
    order = list(CLASSES)
    for v in out.values():
        v.sort(key=lambda x: (order.index(x["c"]) if x["c"] in order else len(order), x["c"]))
    return out, ids, audit


def build(con, textes: Path | None = None, src: Path | None = CRITERES) -> dict:
    """core.criteres_audit in the warehouse; criteres_bloc (lzma JSON of 64 formations), criteres_index and criteres_matiere
    beside it (`textes`), or in core when there is no such file (tests)."""
    con.execute("CREATE SCHEMA IF NOT EXISTS core")
    con.execute("CREATE OR REPLACE TABLE core.criteres_audit (cod_aff_form VARCHAR, classe VARCHAR, decision VARCHAR)")
    for t in ("criteres_bloc", "criteres_index", "criteres_matiere"):
        con.execute(f"DROP TABLE IF EXISTS core.{t}")
    forms, ids, audit = assemble(src) if src is not None and (src / "documents.csv").exists() else ({}, {}, [])
    RP._insert(con, "INSERT INTO core.criteres_audit VALUES (?, ?, ?)", audit)
    keys = sorted(forms, key=lambda c: (len(c), c))
    blocs, index = [], []
    for b, i in enumerate(range(0, len(keys), BLOC)):
        part = {c: forms[c] for c in keys[i:i + BLOC]}
        blocs.append((b, lzma.compress(json.dumps(part, ensure_ascii=False, separators=(",", ":")).encode(), preset=9)))
        index += [(c, b) for c in part]
    names = sorted((i, n) for n, i in ids.items())

    def write(c, prefix):
        c.execute(f"CREATE OR REPLACE TABLE {prefix}criteres_bloc (bloc INTEGER, body BLOB)")
        c.execute(f"CREATE OR REPLACE TABLE {prefix}criteres_index (cod_aff_form VARCHAR, bloc INTEGER)")
        c.execute(f"CREATE OR REPLACE TABLE {prefix}criteres_matiere (id INTEGER, nom VARCHAR)")
        for b, body in blocs:
            c.execute(f"INSERT INTO {prefix}criteres_bloc VALUES (?, ?)", [b, body])
        RP._insert(c, f"INSERT INTO {prefix}criteres_index VALUES (?, ?)", index)
        RP._insert(c, f"INSERT INTO {prefix}criteres_matiere VALUES (?, ?)", names)

    if textes is None or not textes.exists():
        write(con, "core.")
    else:
        import duckdb
        tc = duckdb.connect(str(textes))
        try:
            write(tc, "")
            tc.execute("CHECKPOINT")
        finally:
            tc.close()
    return {"formations": len(forms), "classes": sum(len(v) for v in forms.values()), "ecartees": len(audit),
            "octets": sum(len(b) for _, b in blocs)}


def _side(con):
    """The cursor that holds the blocks: the warehouse itself (tests), else the file beside it."""
    if RP._has(con, "core", "criteres_index"):
        return con, "core."
    db = next(iter(TB.lire(con, "SELECT path FROM duckdb_databases() WHERE database_name = current_database()")), None)
    f = RP.textes_path(Path(db[0])) if db and db[0] else None
    if f is None or not f.exists():
        return None, ""
    c = RP._texts_con(str(f), f.stat().st_mtime_ns).cursor()
    n = c.execute("""SELECT count(*) FROM information_schema.tables
                     WHERE table_name IN ('criteres_bloc', 'criteres_index', 'criteres_matiere')""").fetchone()[0]
    return (c, "") if n == 3 else (None, "")


def expand(x: dict, names: dict) -> dict:
    """One stored class as the page reads it."""
    autres = "autres" in (x["s"] or "").lower()
    lab = CLASSES.get(x["c"]) or ("Autres bacs et diplômes (étrangers, …)" if autres else f"Série « {x['s']} »" if x["s"] else "Tous les candidats")
    out = {"classe": x["c"], "label": lab, "format": x["f"], "session": x["y"]}
    if x["f"] == "oad":
        out["manuel"] = bool(x.get("man"))
        out["total"] = x.get("tot")
        out["evaluations"] = [{"groupe": g, "groupe_label": GROUPES[g], "nom": n, "sur": s, "coef": c,
                               "matieres": decode_subjects(m, names), "points": p} for g, n, s, c, m, p in x.get("e") or []]
        a = x.get("a")
        out["fiche_avenir"] = None if a is None else [{"element": k, "label": FA[k], "pris": bool(pr), "coef": c, "valeurs": v}
                                                     for k, pr, c, v in a]
        t, cl, rf, se = (x.get("b") or [None] * 4) + [None] * (4 - len(x.get("b") or []))
        out["bilan"] = {"traites": t, "classes": cl, "refuses": rf, "seuil": se}
    elif x["f"] == "libre":
        out["textes"] = [{"section": s, "titre": ti, "texte": te, "coupe": bool(c)} for s, ti, te, c in x.get("l") or []]
    return out


def for_formation(con, cod: str) -> dict | None:
    """{session, classes: [...]} for this formation, or None (not read yet, or nothing usable)."""
    c, prefix = _side(con)
    if c is None:
        return None
    r = c.execute(f"SELECT bloc FROM {prefix}criteres_index WHERE cod_aff_form = ?", [str(cod)]).fetchone()
    if not r:
        return None
    body = c.execute(f"SELECT body FROM {prefix}criteres_bloc WHERE bloc = ?", [r[0]]).fetchone()
    if not body:
        return None
    rows = json.loads(lzma.decompress(bytes(body[0]))).get(str(cod))
    if not rows:
        return None
    used = sorted({int(i, 36) for x in rows for e in x.get("e") or [] for part in (e[4] or "").split(";") if ":" in part
                   for i in (it.partition("*")[0] for it in part.split(":", 1)[1].split(",")) if i})
    names = dict(c.execute(f"SELECT id, nom FROM {prefix}criteres_matiere WHERE id IN ({', '.join('?' * len(used))})", used).fetchall()) if used else {}
    if len(names) != len(used):
        return None                                   # the side file is from another build: nothing rather than a guess
    classes = [expand(x, names) for x in rows]
    return {"session": max(x["session"] for x in classes), "classes": classes}
