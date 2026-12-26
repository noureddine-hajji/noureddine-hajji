"""Audit 11, PR 9 (owner, 2026-12-25): what a harvest read passes from the job that reads to the job that writes, as one file.

    python scripts/moisson.py emballer <archive.zip> data/x [data/y ...]     in the job that opens outside files (no key to the repository)
    python3 scripts/moisson.py deballer <archive.zip> data/x [data/y ...]    in the job that commits (no package, no outside file opened)

A PDF, a page or a package that takes over the reading job can then only change data under the folders its workflow names: `deballer` takes the
archive as hostile. It refuses a path outside these folders, a link, a hidden name (.gitattributes), a kind of file no harvest writes, a file
larger than GitHub takes, a content that differs from its digest, and a file another run changed meanwhile (as the rebase conflict did before).
Standard library only. Red team scripts/redteam_moisson.py."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

MANIFESTE = "moisson.json"
# what the harvests write (a new kind is added here, seen in a pull request): never code, a workflow, a database
SUFFIXES = (".csv", ".json", ".txt", ".html", ".pdf", ".zip", ".xls", ".xlsx", ".ods", ".xml", ".md", ".gz")
MAX_FICHIER, MAX_TOTAL, MAX_NOMBRE = 95_000_000, 600_000_000, 20_000


def _git(*args, cwd: Path) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def empreinte_git(racine: Path, chemin: str, ref: str = "HEAD") -> str | None:
    """The blob git holds for `chemin` (relative to `racine`), None when it holds none."""
    r = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{ref}:./{chemin}"], cwd=racine, capture_output=True, text=True)
    return r.stdout.strip() or None


def dossiers_ok(dossiers: list[str]) -> list[str]:
    if not dossiers or any(not re.fullmatch(r"data/[a-z0-9_]+(/[a-z0-9_]+)*", d) for d in dossiers):
        raise ValueError(f"dossiers refusés : {dossiers}")
    return dossiers


def emballer(archive: Path, dossiers: list[str], racine: Path = Path(".")) -> int:
    """Every file under `dossiers` that differs from HEAD (new, changed, deleted). Returns how many."""
    dossiers = [d for d in dossiers_ok(dossiers) if (racine / d).exists() or _git("ls-files", "--", d, cwd=racine)]
    lignes = []
    if dossiers:
        _git("add", "-A", "--", *dossiers, cwd=racine)                    # the git index applies .gitignore for us
        lignes = _git("diff", "--cached", "--name-status", "--no-renames", "--relative", "-z", "HEAD", "--", *dossiers, cwd=racine).split("\0")[:-1]
    fichiers, supprimes = [], []
    archive.unlink(missing_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for etat, chemin in zip(lignes[::2], lignes[1::2]):
            avant = empreinte_git(racine, chemin)
            if etat == "D":
                supprimes.append({"chemin": chemin, "avant": avant})
                continue
            octets = (racine / chemin).read_bytes()
            fichiers.append({"chemin": chemin, "avant": avant, "sha256": hashlib.sha256(octets).hexdigest()})
            z.writestr("f/" + chemin, octets)
        z.writestr(MANIFESTE, json.dumps({"fichiers": fichiers, "supprimes": supprimes}))
    return len(fichiers) + len(supprimes)


def chemin_ok(chemin, dossiers: list[str]) -> bool:
    if not isinstance(chemin, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*(/[A-Za-z0-9_][A-Za-z0-9_.\-]*)+", chemin) or ".." in chemin:
        return False
    return any(chemin.startswith(d + "/") for d in dossiers) and chemin.lower().endswith(SUFFIXES)


def deballer(archive: Path, dossiers: list[str], racine: Path = Path(".")) -> int:
    """Checks the WHOLE archive, then writes it. Raises ValueError, nothing written, on the first thing out of place."""
    dossiers = dossiers_ok(dossiers)
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        noms = [i.filename for i in infos]
        if len(noms) != len(set(noms)) or len(noms) > MAX_NOMBRE or MANIFESTE not in noms:
            raise ValueError("archive illisible : noms en double, trop de fichiers ou sans liste")
        if any(i.file_size > MAX_FICHIER for i in infos) or sum(i.file_size for i in infos) > MAX_TOTAL:
            raise ValueError("archive trop lourde")
        m = json.loads(z.read(MANIFESTE))
        fichiers, supprimes = m["fichiers"], m["supprimes"]
        tous = [x["chemin"] for x in fichiers + supprimes]
        mauvais = [c for c in tous if not chemin_ok(c, dossiers)]
        if mauvais or len(tous) != len(set(tous)) or set(noms) != {MANIFESTE} | {"f/" + x["chemin"] for x in fichiers}:
            raise ValueError(f"chemins refusés : {mauvais[:5]} (ou liste et contenu différents)")
        base = racine.resolve()
        for x in fichiers + supprimes:
            cible = base / x["chemin"]
            if cible.is_symlink() or cible.resolve() != cible or cible.is_dir():
                raise ValueError(f"lien ou dossier à la place d'un fichier : {x['chemin']}")
            if empreinte_git(base, x["chemin"]) != x["avant"]:
                raise ValueError(f"{x['chemin']} a changé sur la branche pendant la lecture : rien n'est écrit")
        contenus = {}
        for x in fichiers:
            octets = z.read("f/" + x["chemin"])
            if hashlib.sha256(octets).hexdigest() != x["sha256"]:
                raise ValueError(f"contenu différent de son empreinte : {x['chemin']}")
            contenus[x["chemin"]] = octets
    for c, octets in contenus.items():
        (base / c).parent.mkdir(parents=True, exist_ok=True)
        (base / c).write_bytes(octets)
    for x in supprimes:
        (base / x["chemin"]).unlink(missing_ok=True)
    return len(tous)


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[1] not in ("emballer", "deballer"):
        sys.exit("usage: moisson.py emballer|deballer <archive.zip> data/<dossier> [...]")
    try:
        n = {"emballer": emballer, "deballer": deballer}[sys.argv[1]](Path(sys.argv[2]), sys.argv[3:])
    except (ValueError, KeyError, TypeError, zipfile.BadZipFile) as e:
        sys.exit(f"::error::moisson : {e}")
    print(f"moisson : {n} fichier{'s' if n > 1 else ''} ({sys.argv[1]})")
