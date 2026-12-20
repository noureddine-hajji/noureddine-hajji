"""The size of what Vercel packs into the site's one function (sprint A2, 2026-12-05).

Vercel refuses a function over 250 MB once unpacked (the site already overflowed once, when a folder of data/ was not
ignored). Each check until now looked at one file (the warehouse under 95 MB); nothing added up what the function really
carries: every committed file `.vercelignore` keeps, plus the serving libraries of requirements.txt. This script adds them.

  python scripts/bundle.py            prints the total and its largest parts; exit 1 at or above LIMIT
  python scripts/bundle.py --json
  python scripts/bundle.py --elaguer  deletes, in a throwaway checkout, every file .vercelignore drops (deploy workflow)

LIMIT (240 MB) leaves 10 MB under Vercel's own limit (owner, 2026-12-17: it was 225 MB with a 25 MB reserve for what this
script cannot see); ALERT (230 MB) is said as a warning, in time to make room before a campaign adds its 8 MB. The deploy
workflow prints the TRUE unpacked size after `vercel build`: 218.9 MB on 2026-12-17 (this estimate read about 224 MB), but
234.1 MB on 2026-12-20 when this estimate, on the same databases, read 231.9 MB: the estimate can run about 2 MB BELOW the
real size, so read that printed line, not only this total. Audit fix P0 (2026-12-20): the texts file is copied with ZSTD on
its long-text tables at the end of the build (staging.compact_textes, 58.2 -> 46.1 MB).
"""
from __future__ import annotations

import argparse
import importlib.metadata as md
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

VERCEL_MAX = 250_000_000      # Vercel's limit for a function, unpacked
LIMIT = 240_000_000
ALERT = 230_000_000
PIN = re.compile(r"^([A-Za-z0-9_.-]+)==")


def tracked(root: Path = ROOT) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z", "."], cwd=root, capture_output=True, text=True, check=True).stdout
    return [f for f in out.split("\0") if f]


def kept(files: list[str], ignore_text: str, root: Path = ROOT) -> list[tuple[str, int]]:
    """(file, bytes) of every committed file Vercel keeps, read as Vercel reads .vercelignore (from the repository root)."""
    from redteam_metiers import vercel_ignored
    base = root.name
    return [(f, (root / f).stat().st_size) for f in files
            if (root / f).is_file() and not vercel_ignored(f"{base}/{f}", ignore_text)]


def ignored_by_git(paths: list[str], ignore_text: str) -> list[str]:
    """The paths (relative to the repository root) git's own matcher drops with ignore_text as a .gitignore at the root:
    Vercel's reading of .vercelignore, the same matcher as vercel_ignore.sh."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "init", "-q", tmp], check=True)
        Path(tmp, ".gitignore").write_text(ignore_text)
        r = subprocess.run(["git", "-C", tmp, "check-ignore", "--no-index", "-z", "--stdin"],
                           input="\0".join(paths) + "\0", capture_output=True, text=True)
        if r.returncode > 1:
            raise RuntimeError(f"git check-ignore failed: {r.stderr.strip()}")
        return [f for f in r.stdout.split("\0") if f]


def prune(root: Path = ROOT) -> tuple[int, int]:
    """Delete under root every file .vercelignore drops (tracked or not: the databases fetched from their release too).

    A git deployment uploads only what .vercelignore keeps; `vercel build` on a runner packs every file of the project's
    folder, ignore file or not (the first run of suptracker-deploiement, 2026-12-08: 521.88 MB for a 500 MB limit). Run it
    in the deploy workflow's throwaway checkout only, never in a working copy. Returns (files deleted, bytes freed)."""
    base = root.name
    files = sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and ".git" not in p.relative_to(root).parts)
    gone = set(ignored_by_git([f"{base}/{f}" for f in files], (root / ".vercelignore").read_text()))
    n = freed = 0
    for f in files:
        if f"{base}/{f}" in gone:
            q = root / f
            freed += q.stat().st_size
            q.unlink()
            n += 1
    return n, freed


def libraries(requirements: str) -> tuple[list[tuple[str, int]], list[str]]:
    """(name, installed bytes) of each pinned serving library, and the ones not installed here (never counted as 0 silently)."""
    sizes, missing = [], []
    for line in requirements.splitlines():
        m = PIN.match(line.strip())
        if not m:
            continue
        try:
            d = md.distribution(m.group(1))
        except md.PackageNotFoundError:
            missing.append(m.group(1))
            continue
        sizes.append((m.group(1), sum(p.stat().st_size for p in (f.locate() for f in d.files or []) if p.is_file())))
    return sizes, missing


def databases(root: Path = ROOT) -> dict[str, int]:
    """{path: bytes} of the databases the deploy fetches from their release (sprint A5.2 step 2: no longer in git), read
    from the pointer data/entrepot.json; a file on disk counts with its own size."""
    try:
        p = json.loads((root / "data" / "entrepot.json").read_text(encoding="utf-8"))
        files = p["fichiers"]
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    out = {}
    for name, f in files.items():
        q = root / "data" / name
        out[f"data/{name}"] = q.stat().st_size if q.is_file() else int(f["taille"])
    return out


def served(root: Path = ROOT) -> list[tuple[str, int]]:
    """(path, bytes) of every file the function carries: the tracked files .vercelignore keeps + the fetched databases."""
    ignore = (root / ".vercelignore").read_text()
    from redteam_metiers import vercel_ignored
    tr = tracked(root)
    return kept(tr, ignore, root) + [(f, n) for f, n in databases(root).items()
                                     if f not in tr and not vercel_ignored(f"{root.name}/{f}", ignore)]


def measure(root: Path = ROOT) -> dict:
    files = served(root)
    libs, missing = libraries((root / "requirements.txt").read_text())
    n_files, n_libs = sum(s for _, s in files), sum(s for _, s in libs)
    return {"fichiers": n_files, "bibliotheques": n_libs, "total": n_files + n_libs, "manquantes": missing,
            "plus_gros": sorted(files, key=lambda x: -x[1])[:8], "libs": sorted(libs, key=lambda x: -x[1])[:5]}


def verdict(m: dict) -> tuple[bool, str]:
    """False at or above LIMIT, or when a pinned library could not be measured (the total would be an under-count)."""
    mb = lambda n: f"{n / 1e6:.1f} Mo"  # noqa: E731
    txt = (f"fonction Vercel : {mb(m['total'])} (fichiers {mb(m['fichiers'])} + bibliothèques {mb(m['bibliotheques'])}) ; "
           f"limite {mb(LIMIT)}, alerte {mb(ALERT)}, limite de Vercel {mb(VERCEL_MAX)}")
    if m["manquantes"]:
        return False, txt + f" ; bibliothèques non installées ici, total incomplet : {', '.join(m['manquantes'])}"
    return m["total"] < LIMIT, txt


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--elaguer", action="store_true")
    a = ap.parse_args(argv)
    if a.elaguer:
        n, freed = prune()
        print(f"{n} fichiers écartés par .vercelignore supprimés ({freed / 1e6:.1f} Mo)")
        return 0
    m = measure()
    ok, txt = verdict(m)
    if a.json:
        print(json.dumps({**m, "ok": ok}, ensure_ascii=False))
        return 0 if ok else 1
    print(txt)
    for f, s in m["plus_gros"]:
        print(f"  {s / 1e6:8.1f} Mo  {f}")
    for f, s in m["libs"]:
        print(f"  {s / 1e6:8.1f} Mo  (bibliothèque) {f}")
    if ok and m["total"] >= ALERT:
        print(f"::warning::la fonction Vercel dépasse {ALERT / 1e6:.0f} Mo : faire de la place avant la prochaine campagne")
    if not ok:
        print("::error::la fonction Vercel est trop grosse ou n'a pas pu être mesurée")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
