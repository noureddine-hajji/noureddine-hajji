"""What the published warehouse held, and what the new one may not lose (30 December 2026).

    python scripts/comptes.py relever FILE      before the build: what every table of the published databases holds
    python scripts/comptes.py comparer FILE     after it: exit 1 when a table, or one of its sessions, is empty or under half of what it held

A source read half can pass every check on its own content: that day the map lost its newest session and four tables came out empty.
Counted: the rows of each table; those of each session or year of a table that stacks several; the size of a table that keeps everything
in one row. A table the code no longer makes is said, not refused. A fall somebody wants is written in BAISSES_VOULUES, in the pull
request that causes it. A table fed only by an optional source is said, not refused, when that source did not come this time.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASES = ("suptracker.duckdb", "rapport_textes.duckdb", "sources_brutes.duckdb")
PART = 0.5            # less than half is a loss
PETITE = 20           # under 20 rows, only an empty table counts
GROUPES = ("session", "annee", "carto_session", "year")
TROP = 40             # a column with more values than this is not a campaign
OCTETS = 1000         # a one-row table under this size is a setting, not a store
# stores that empty by themselves: the open days' agenda holds one season, and starts again on 2 May (jpo.current_season); the tables
# it is made from are counted
PAS_PESES = {"rapport_textes.duckdb:main.jpo_agenda"}
# "base.duckdb:schema.table" -> why the fall is wanted; taken out by the next pull request
BAISSES_VOULUES: dict[str, str] = {}
# tables fed only by optional sources of config.DATASETS: « a failed download never blocks the refresh »
FACULTATIVES = {
    "suptracker.duckdb:core.vie_loyer": ("loyers_app12_2025",),
    "suptracker.duckdb:core.vie_crous": ("crous_logement",),
    "suptracker.duckdb:core.vie_resto": ("crous_restauration",),
    "suptracker.duckdb:meta.vie_audit": ("loyers_app12_2025", "crous_logement", "crous_restauration"),
}


def _nom(*p: str) -> str:
    return ".".join('"' + x.replace('"', '""') + '"' for x in p)


def relever(data: Path) -> dict[str, int]:
    import duckdb
    out = {}
    for b in BASES:
        if not (data / b).exists():
            continue
        con = duckdb.connect(str(data / b), read_only=True)
        try:
            for s, t in con.execute("SELECT table_schema, table_name FROM information_schema.tables WHERE table_type = 'BASE TABLE'").fetchall():
                k, q = f"{b}:{s}.{t}", _nom(s, t)
                n = out[k] = con.execute(f"SELECT count(*) FROM {q}").fetchone()[0]
                cols = con.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = ? AND table_name = ?", [s, t]).fetchall()
                if n == 1:
                    gros = [f"coalesce({'octet_length' if ty == 'BLOB' else 'strlen'}({_nom(c)}), 0)" for c, ty in cols if ty in ("BLOB", "VARCHAR")]
                    if gros:
                        out[k + "#octets"] = con.execute(f"SELECT {' + '.join(gros)} FROM {q}").fetchone()[0]
                g = next((c for w in GROUPES for c, _ in cols if c.lower() == w), None)
                if g and n >= PETITE:
                    par = con.execute(f"SELECT CAST({_nom(g)} AS VARCHAR), count(*) FROM {q} WHERE {_nom(g)} IS NOT NULL GROUP BY 1").fetchall()
                    if len(par) <= TROP:
                        out.update({f"{k}#{g}={v}": m for v, m in par})
        finally:
            con.close()
    return out


def pertes(avant: dict[str, int], apres: dict[str, int], voulues: dict[str, str] | None = None, absentes: set[str] = frozenset()) -> tuple[list[str], list[str]]:
    """(what stops the publication, what is only said). `absentes`: the optional sources that did not come this time."""
    voulues = BAISSES_VOULUES if voulues is None else voulues
    refus, dits = [], []

    def valeurs(d, t, col):
        return {x.split("=", 1)[1]: c for x, c in d.items() if x.startswith(f"{t}#{col}=")}
    for k, n in sorted(avant.items()):
        t, _, groupe = k.partition("#")
        m = apres.get(k)
        if groupe == "octets":
            if n < OCTETS or t in PAS_PESES:
                continue
        elif groupe:
            if n < PETITE or t.endswith("_audit"):    # a handful of rows, or a list of what was set aside: free to move
                continue
            col, v = groupe.split("=", 1)
            a, b = valeurs(avant, t, col), valeurs(apres, t, col)
            if m is None and b:                # the table is there, one of its sessions is gone
                if v == min(a) and max(b) > max(a):
                    dits.append(f"{k}: {n} before, the oldest campaign left as a new one came")
                    continue
                m = 0
            # a table that keeps one row per formation at its newest session (the map), or each sector's newest file: the rows moved on
            plus = sum(c for w, c in b.items() if w > v) - sum(c for w, c in a.items() if w > v)
            if m is not None and m < n * PART and plus >= n - m:
                dits.append(f"{k}: {n} before, {m} now, {plus} more in the sessions after it")
                continue
        if m is None:
            if not groupe:
                dits.append(f"{k}: {n} before, no longer made")
            continue
        if n <= 0 or not (m == 0 or (n >= PETITE and m < n * PART)):
            continue
        ligne = f"{k}: {n} before, {m} now"
        if t in voulues:
            dits.append(f"{ligne} (wanted: {voulues[t]})")
        elif set(FACULTATIVES.get(t, ())) & set(absentes):
            dits.append(f"{ligne} (optional source not read this time)")
        else:
            refus.append(ligne)
    # a whole database that is gone is a loss, not a decision of the code
    for b in sorted({k.split(":")[0] for k in avant} - {k.split(":")[0] for k in apres}):
        refus.append(f"{b}: no table left")
    return refus, dits


def sources_absentes(data: Path) -> set[str]:
    """The optional sources the ingestion could not read this time (its manifest); none when there is no manifest."""
    f = data / "raw" / "manifest.json"
    if not f.exists():
        return set()
    lu = json.loads(f.read_text(encoding="utf-8"))
    return {s for v in FACULTATIVES.values() for s in v if s not in lu or lu[s].get("error")}


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    if len(a) not in (2, 3) or a[0] not in ("relever", "comparer"):
        print(__doc__)
        return 2
    data, f = Path(a[2]) if len(a) == 3 else ROOT / "data", Path(a[1])
    ici = relever(data)
    if a[0] == "relever":
        f.write_text(json.dumps(ici, indent=1, sort_keys=True), encoding="utf-8")
        print(f"{len(ici)} counts kept")
        return 0
    avant = json.loads(f.read_text(encoding="utf-8"))
    if not avant:                              # nothing to compare with is said, never taken for a success in silence
        print("::warning title=Comptes::aucune base publiée avant la reconstruction : rien à comparer")
        return 0
    refus, dits = pertes(avant, ici, absentes=sources_absentes(data))
    for x in dits:
        print(f"::warning title=Comptes::{x}")
    for x in refus:
        print("  LOST", x)
    if refus:
        print(f"::error::{len(refus)} loss(es); the warehouse is not published (scripts/comptes.py)")
        return 1
    print(f"nothing lost ({len(avant)} counts before, {len(ici)} now)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
