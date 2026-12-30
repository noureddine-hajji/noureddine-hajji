"""The server's text, whole: `suptracker/api.py` was cut into parts (`api_*.py`, sprint 8.3); the red teams read them here as one file.

    apitext.API                 the path the red teams give for « the server »: `API.read_text()` is the WHOLE server as one module's source
                                (one block of imports, then every part's code, untouched, in the order of `api.PARTIES`). It compiles and
                                runs by itself: a mutant of the server is made from it, as when it was one file
    apitext.chemin(path)        `API` when `path` is the server's front door, else `path`: for the loops over a table of files
    apitext.fichiers()          the package's modules, the server counted once (`API`), its parts left out
    apitext.poser(api, source)  a changed function of the server put in its place, in every part that uses it

No red team opens `api.py` itself: it holds no route any more (tests/test_api_parties.py refuses it).
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

PKG = Path(__file__).resolve().parents[1] / "suptracker"
PORTE = "api.py"


def parties(pkg: Path = PKG) -> list[str]:
    """The parts' names, in the order the front door loads them."""
    m = re.search(r"^PARTIES = \(([^)]*)\)", (pkg / PORTE).read_text(encoding="utf-8"), re.M)
    if m is None:
        raise LookupError(f"{pkg / PORTE} does not list its parts")
    return re.findall(r"\w+", m.group(1))


def _est_entete(n: ast.stmt, i: int) -> bool:
    """The docstring and the imports at the head of a part."""
    return isinstance(n, (ast.Import, ast.ImportFrom)) or (i == 0 and isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))


def corps(src: str) -> tuple[list[ast.stmt], str]:
    """A part's own imports and its code, as written."""
    tree, lines, n = ast.parse(src), src.splitlines(keepends=True), 0
    entete = []
    for i, x in enumerate(tree.body):
        if not _est_entete(x, i):
            break
        n = x.end_lineno
        if not isinstance(x, ast.Expr):
            entete.append(x)
    return entete, "".join(lines[n:]).strip("\n")


def imports(noeuds: list[ast.stmt]) -> list[str]:
    """One import statement per module or package alias, the parts' imports of one another left out."""
    simples, de, alias = [], {}, []
    for x in noeuds:
        if isinstance(x, ast.Import):
            simples += [f"import {a.name}" + (f" as {a.asname}" if a.asname else "") for a in x.names]
        elif x.module == "__future__" or (x.level and (x.module or "").startswith("api_")):
            continue
        elif x.level and not x.module:
            alias += [f"from . import {a.name}" + (f" as {a.asname}" if a.asname else "") for a in x.names]
        else:
            de.setdefault("." * x.level + (x.module or ""), []).extend(a.name + (f" as {a.asname}" if a.asname else "") for a in x.names)
    froms = [f"from {m} import {', '.join(sorted(set(n)))}" for m, n in sorted(de.items())]
    return ["from __future__ import annotations", *sorted(set(simples)), *[f for f in froms if not f.startswith("from .")],
            *sorted(set(alias)), *[f for f in froms if f.startswith("from .")]]


def recoller(textes: list[str]) -> str:
    lus = [corps(t) for t in textes]
    return "\n".join(imports([x for e, _ in lus for x in e])) + "\n\n\n" + "\n\n\n".join(c for _, c in lus if c) + "\n"


class _Serveur(type(Path())):
    """The front door's path, read as the whole server. What is made from it (its folder, a file beside it) is a plain path again."""

    def with_segments(self, *segments):
        return Path(*segments)

    def read_text(self, *_, **__) -> str:
        return recoller([(self.parent / f"{p}.py").read_text(encoding="utf-8") for p in parties(self.parent)])


API = _Serveur(PKG / PORTE)


def chemin(path: Path | str) -> Path:
    return API if Path(path) == PKG / PORTE else Path(path)


def fichiers(pkg: Path = PKG) -> list[Path]:
    dehors = {f"{p}.py" for p in parties(pkg)}
    return [chemin(p) for p in sorted(pkg.glob("*.py")) if p.name not in dehors]


def poser(api, source: str) -> None:
    """Runs `source` (functions of the server, one line changed) among the server's names, then sets what it defines."""
    ns = dict(vars(api))
    exec(compile("from __future__ import annotations\n" + source, "<mutant>", "exec"), ns)  # noqa: S102 - our own source
    for n in ast.parse(source).body:
        setattr(api, n.name, ns[n.name])
