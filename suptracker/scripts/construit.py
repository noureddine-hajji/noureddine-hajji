"""Audit 14 (28 December 2026): what the data build made passes from the job that builds to the job that publishes, as one folder.

    python scripts/construit.py emballer <folder>      in the build (packages installed, outside files opened: no key to the repository)
    python3 scripts/construit.py deballer <folder>     in the job that publishes (nothing installed, no outside file opened)

The three databases, the verification report and the SIES exports' digests, nothing else: `deballer` takes the folder as hostile, checks all of it,
then writes. It refuses another file, a folder or a link, a missing or oversized database, a file that is not a DuckDB database, a report that is
not text and a manifest that is not digests. Standard library only. Red team scripts/redteam_construit.py."""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

BASES = ("suptracker.duckdb", "rapport_textes.duckdb", "sources_brutes.duckdb")
RAPPORTS = ("verification/persona.json", "verification/persona.md", "verification/verification.json", "verification/verification.md")
MANIFESTE = "raw/manifest.json"
TOUS = (*BASES, *RAPPORTS, MANIFESTE)
MAX_BASE, MAX_TEXTE = 95_000_000, 5_000_000


def plat(nom: str) -> str:
    return nom.replace("/", "__")


def emballer(dossier: Path, data: Path = Path("data")) -> int:
    dossier.mkdir(parents=True)
    for n in TOUS:
        shutil.copyfile(data / n, dossier / plat(n))
    return len(TOUS)


def deballer(dossier: Path, data: Path = Path("data")) -> int:
    """Checks the WHOLE folder, then writes it. Raises ValueError, nothing written, on the first thing out of place."""
    vus = {p.name: p for p in dossier.iterdir()}
    if set(vus) != {plat(n) for n in TOUS}:
        raise ValueError(f"fichiers inattendus ou manquants : {sorted(set(vus) ^ {plat(n) for n in TOUS})[:5]}")
    for n in TOUS:
        p, base = vus[plat(n)], n in BASES
        if p.is_symlink() or not p.is_file():
            raise ValueError(f"lien ou dossier à la place d'un fichier : {n}")
        if not 0 < p.stat().st_size < (MAX_BASE if base else MAX_TEXTE):
            raise ValueError(f"taille refusée : {n}")
        if base:
            with p.open("rb") as f:
                if f.read(12)[8:] != b"DUCK":
                    raise ValueError(f"pas une base DuckDB : {n}")
        elif n.endswith(".json"):
            json.loads(p.read_text(encoding="utf-8"))
        else:
            p.read_text(encoding="utf-8")
    m = json.loads(vus[plat(MANIFESTE)].read_text(encoding="utf-8"))
    if not isinstance(m, dict) or not m or any(not isinstance(v, dict) or not (v.get("sha256") is None and "error" in v or re.fullmatch(r"[0-9a-f]{64}", str(v.get("sha256")))) for v in m.values()):
        raise ValueError("la liste des exports SIES n'est pas une liste d'empreintes")
    for n in TOUS:
        cible = data / n
        if cible.is_symlink() or cible.is_dir():
            raise ValueError(f"lien ou dossier à la place de {n} dans le dépôt")
    for n in TOUS:
        (data / n).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(vus[plat(n)], data / n)
    return len(TOUS)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("emballer", "deballer"):
        sys.exit("usage: construit.py emballer|deballer <dossier>")
    try:
        k = {"emballer": emballer, "deballer": deballer}[sys.argv[1]](Path(sys.argv[2]))
    except (ValueError, OSError) as e:
        sys.exit(f"::error::construit : {e}")
    print(f"construit : {k} fichiers ({sys.argv[1]})")
