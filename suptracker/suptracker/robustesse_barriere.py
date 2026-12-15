"""Table R, the regulatory barrier per family (pre-registration v27, section 8; owner-validated 2026-12-14).

For each Métiers 2030 family three scores, 0, 0.5 or 1: monopole d'exercice, quota de formation, responsabilité personnelle;
R = their maximum. The owner checked every row of the proposed table (`data/sources/table-R-barriere-reglementaire-verifiee.xlsx`):
« Oui » keeps the proposed scores and reason; « Non » replaces them by the scores the comment's FIRST line gives
(« Monopole x   Quota y   Responsabilité z   R = w »), the rest of the comment being the reason. The table is frozen as
`docs/robustesse/table-R.csv` with its SHA-256 in `EMPREINTE_R`: it changes only with a new pre-registration. Shadow only: nothing a
student reads uses it.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLASSEUR = ROOT / "data" / "sources" / "table-R-barriere-reglementaire-verifiee.xlsx"
TABLE = ROOT / "docs" / "robustesse" / "table-R.csv"
EMPREINTE_R = "6afdb80de265eb7794a20b9545648b70d116b6846d635abbaf9e9a39500f8941"   # the frozen file of 14 December 2026
VALIDEE = "14 décembre 2026"
SCORES = (0.0, 0.5, 1.0)
COLONNES = ("fap87", "famille", "monopole", "quota", "responsabilite", "R", "verdict", "raison")
HEAD = ("Code", "Famille de métiers", "Qualification", "Monopole d'exercice", "Raison", "Quota de formation", "Raison",
        "Responsabilité personnelle", "Raison", "R = maximum", "Correct ? (Oui / Non)", "Commentaire")
LIGNE = re.compile(r"^\s*Monopole\s+([01](?:,5)?)\s+Quota\s+([01](?:,5)?)\s+Responsabilit[ée]\s+([01](?:,5)?)\s+R\s*=\s*([01](?:,5)?)\s*$")


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def _score(v) -> float:
    x = float(v)
    if x not in SCORES:
        raise ValueError(f"score {v!r} not in 0, 0.5, 1")
    return x


def lire_classeur(path: Path = CLASSEUR) -> list[dict]:
    """The owner's workbook -> one row per family. Any doubt raises (a header, a verdict, a comment's first line)."""
    from openpyxl import load_workbook
    ws = load_workbook(path, data_only=True, read_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    if tuple(rows[0][:len(HEAD)]) != HEAD:
        raise ValueError("unexpected header")
    out, seen = [], set()
    for r in rows[1:]:
        if not r or r[0] is None:
            continue
        code, fam = str(r[0]).strip(), str(r[1]).strip()
        if code in seen:
            raise ValueError(f"{code} twice")
        seen.add(code)
        verdict = str(r[10] or "").strip()
        comment = str(r[11] or "").strip()
        if verdict == "Oui":
            m, q, s = _score(r[3]), _score(r[5]), _score(r[7])
            raison = "; ".join(x for x in (str(r[4] or ""), str(r[6] or ""), str(r[8] or ""))
                               if x and x not in ("aucun", "aucune"))
            if _score(r[9]) != max(m, q, s):
                raise ValueError(f"{code}: R is not the maximum")
        elif verdict == "Non":
            first, _, rest = comment.partition("\n")
            g = LIGNE.match(first)
            if not g:
                raise ValueError(f"{code}: the comment's first line does not give the four scores")
            m, q, s, rr = (_num(x) for x in g.groups())
            for x in (m, q, s, rr):
                _score(x)
            if rr != max(m, q, s):
                raise ValueError(f"{code}: R = {rr} is not the maximum of {m}, {q}, {s}")
            raison = " ".join(rest.split())
            if not raison:
                raise ValueError(f"{code}: a « Non » without its reason")
        else:
            raise ValueError(f"{code}: verdict {verdict!r} is neither Oui nor Non")
        out.append({"fap87": code, "famille": fam, "monopole": m, "quota": q, "responsabilite": s,
                    "R": max(m, q, s), "verdict": verdict, "raison": raison})
    return out


def csv_texte(rows: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLONNES)
    for r in sorted(rows, key=lambda x: x["fap87"]):
        w.writerow([r["fap87"], r["famille"], f'{r["monopole"]:g}', f'{r["quota"]:g}', f'{r["responsabilite"]:g}',
                    f'{r["R"]:g}', r["verdict"], r["raison"]])
    return buf.getvalue()


def empreinte(path: Path = TABLE) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def table(path: Path = TABLE) -> dict:
    """{fap87: {monopole, quota, responsabilite, R, raison}} from the frozen file; refused if its digest is not EMPREINTE_R."""
    if EMPREINTE_R is None or empreinte(path) != EMPREINTE_R:
        raise ValueError("table R: the frozen file's digest is not the published one")
    out = {}
    for r in csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))):
        out[r["fap87"]] = {k: float(r[k]) for k in ("monopole", "quota", "responsabilite", "R")} | {"raison": r["raison"]}
    return out


def familles(path: Path = TABLE) -> dict:
    """{fap87: {"famille": label}} from the frozen file (its digest checked by `table`)."""
    table(path)
    return {r["fap87"]: {"famille": r["famille"]} for r in csv.DictReader(io.StringIO(path.read_text(encoding="utf-8")))}


if __name__ == "__main__":       # write the frozen file from the owner's workbook (once; a change = a new pre-registration)
    TABLE.write_text(csv_texte(lire_classeur()), encoding="utf-8")
    print(TABLE, empreinte())
