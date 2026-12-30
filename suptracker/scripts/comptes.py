"""What the published warehouse held, and what the new one may not lose (30 December 2026).

    python scripts/comptes.py relever FILE      before the build: rows of every table of the published databases
    python scripts/comptes.py comparer FILE     after it: exit 1 when a table is empty or holds less than half of what it held

A source read half can pass every check on its own content: that day the map lost its newest session and four tables came out empty.
A table the code no longer makes is not a loss. A fall somebody wants is written in BAISSES_VOULUES, in the pull request that causes it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASES = ("suptracker.duckdb", "rapport_textes.duckdb", "sources_brutes.duckdb")
PART = 0.5            # less than half of the rows is a loss
PETITE = 20           # under 20 rows, only an empty table counts
# "base.duckdb:schema.table" -> why the fall is wanted; taken out by the next pull request
BAISSES_VOULUES: dict[str, str] = {}


def relever(data: Path) -> dict[str, int]:
    import duckdb
    out = {}
    for b in BASES:
        if not (data / b).exists():
            continue
        con = duckdb.connect(str(data / b), read_only=True)
        try:
            for s, t in con.execute("SELECT table_schema, table_name FROM information_schema.tables WHERE table_type = 'BASE TABLE'").fetchall():
                q = '"' + s.replace('"', '""') + '"."' + t.replace('"', '""') + '"'
                out[f"{b}:{s}.{t}"] = con.execute(f"SELECT count(*) FROM {q}").fetchone()[0]
        finally:
            con.close()
    return out


def pertes(avant: dict[str, int], apres: dict[str, int], voulues: dict[str, str] | None = None) -> list[str]:
    voulues = BAISSES_VOULUES if voulues is None else voulues
    out = []
    for t, n in sorted(avant.items()):
        m = apres.get(t)
        if m is None or t in voulues or n <= 0:
            continue
        if m == 0 or (n >= PETITE and m < n * PART):
            out.append(f"{t}: {n} rows before, {m} now")
    # a whole database that is gone is a loss, not a decision of the code
    for b in sorted({t.split(":")[0] for t in avant} - {t.split(":")[0] for t in apres}):
        out.append(f"{b}: no table left")
    return out


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    if len(a) not in (2, 3) or a[0] not in ("relever", "comparer"):
        print(__doc__)
        return 2
    data, f = Path(a[2]) if len(a) == 3 else ROOT / "data", Path(a[1])
    ici = relever(data)
    if a[0] == "relever":
        f.write_text(json.dumps(ici, indent=1, sort_keys=True), encoding="utf-8")
        print(f"{len(ici)} tables counted")
        return 0
    avant = json.loads(f.read_text(encoding="utf-8"))
    if not avant:                              # nothing to compare with is said, never taken for a success in silence
        print("::warning title=Comptes::aucune base publiée avant la reconstruction : rien à comparer")
        return 0
    p = pertes(avant, ici)
    for x in p:
        print("  LOST", x)
    if p:
        print(f"::error::{len(p)} table(s) lost their rows; the warehouse is not published (scripts/comptes.py)")
        return 1
    print(f"no table lost its rows ({len(avant)} counted before, {len(ici)} now)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
