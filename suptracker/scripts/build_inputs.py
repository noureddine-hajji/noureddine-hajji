"""The code files the warehouse is built from (sprint A2, 2026-12-05).

The data workflow commits three database files (about 115 MB) whenever its fingerprint moves. That fingerprint took EVERY
file of the package and of scripts/: a change to a page, a red team or the API alone made a branch build commit a new
warehouse, though none of them can change a byte of it. This script lists what the build really runs: the modules
`suptracker.ingest` and `suptracker.build` import, followed through every import statement of the package (inside functions
too), read from the source text, never by running it.

  python scripts/build_inputs.py            the files, one per line, relative to suptracker/ (the workflow's fingerprint)
  python scripts/build_inputs.py --outside  the package modules the build does not run

A module the build runs only through a name computed at run time would be missed: red team PK3 fails on any
`import_module` / `__import__` in the package and checks the list against the modules a real build loads.
"""
from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = "suptracker"
ENTRY = ("ingest", "build")          # what the data workflow runs: python -m suptracker.ingest, python -m suptracker.build


def imports(path: Path) -> set[str]:
    """Names of the package's modules this file imports (any depth of the tree: a function's own imports count)."""
    out: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            for a in node.names:
                parts = a.name.split(".")
                if parts[0] == PKG and len(parts) > 1:
                    out.add(parts[1])
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level == 1 or mod == PKG or mod.startswith(PKG + "."):
                rest = mod if node.level == 1 else mod[len(PKG) + 1:]
                if rest:
                    out.add(rest.split(".")[0])
                else:                                   # from . import a, b / from suptracker import a
                    out.update(a.name for a in node.names)
    return out


def closure(pkg: Path | None = None, entry=ENTRY) -> list[str]:
    """The package modules reachable from the entry points, sorted."""
    pkg = pkg or ROOT / PKG
    seen: set[str] = set()
    todo = list(entry)
    while todo:
        m = todo.pop()
        if m in seen or not (pkg / f"{m}.py").exists():
            continue
        seen.add(m)
        todo += sorted(imports(pkg / f"{m}.py") - seen)
    return sorted(seen)


def files(pkg: Path | None = None) -> list[str]:
    return [f"{PKG}/__init__.py"] + [f"{PKG}/{m}.py" for m in closure(pkg)]


def outside(pkg: Path | None = None) -> list[str]:
    pkg = pkg or ROOT / PKG
    inside = set(closure(pkg))
    return sorted(p.stem for p in pkg.glob("*.py") if p.stem not in inside and p.stem != "__init__")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outside", action="store_true")
    a = ap.parse_args(argv)
    print("\n".join(outside() if a.outside else files()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
