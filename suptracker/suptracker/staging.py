"""Raw staging tables kept BESIDE the warehouse, never in it (sprint 3 « Solidité avant le pic », owner 2026-11-21).

Six staging tables hold source rows exactly as published, so the red teams can re-derive what the build stores from them:
MonMaster, InserSup, Inserjeunes (lycées and CFA), IPS and IVAL. The site never reads them once the warehouse is built. In
the warehouse they took 16 MB of its 95 MB budget (GitHub refuses a file over 100 MB), leaving 1 MB of room before the next
SIES campaign. So at the end of the build they are moved into `sources_brutes.duckdb` beside the warehouse:
  * the same table names (`ref.<name>`), the same rows;
  * committed by the data workflow, kept out of the Vercel bundle (.vercelignore: the site never opens it);
  * read back through `relation()`: the warehouse's own table when it is there (a build in progress, an older warehouse),
    else the side file attached read-only.
"""
from __future__ import annotations

from pathlib import Path

BRUT_FILE = "sources_brutes.duckdb"
TABLES = ("monmaster_raw", "insersup", "inserjeunes_lycee", "inserjeunes_cfa", "lycee_ips_raw", "lycee_ival_raw")
ALIAS = "brut"


def path(db_path: Path) -> Path:
    return Path(db_path).with_name(BRUT_FILE)


def _has(con, schema_sql: str, name: str) -> bool:
    return bool(con.execute(f"SELECT count(*) FROM duckdb_tables() WHERE {schema_sql} AND schema_name = 'ref' AND table_name = ?",
                            [name]).fetchone()[0])


def move(con, db_path: Path) -> dict:
    """Write every staging table of the warehouse being built into a fresh side file, then drop it from the warehouse.
    Returns {table: rows}. The side file is written beside, then swapped in (never half written)."""
    final = path(db_path)
    tmp = final.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    here = [t for t in TABLES if _has(con, "database_name = current_database()", t)]
    out = {}
    con.execute(f"ATTACH '{tmp}' AS {ALIAS}_new")
    try:
        con.execute(f"CREATE SCHEMA {ALIAS}_new.ref")
        for t in here:
            con.execute(f"CREATE TABLE {ALIAS}_new.ref.{t} AS SELECT * FROM ref.{t}")
            out[t] = con.execute(f"SELECT count(*) FROM {ALIAS}_new.ref.{t}").fetchone()[0]
    finally:
        con.execute(f"DETACH {ALIAS}_new")
    for t in here:
        con.execute(f"DROP TABLE ref.{t}")
    tmp.replace(final)
    return out


def relation(con, name: str) -> str | None:
    """The SQL name of a staging table for a connection on a warehouse: `ref.<name>` when the warehouse holds it, else
    `brut.ref.<name>` from the side file (attached read-only, once), else None (no such table anywhere)."""
    if name not in TABLES:
        raise ValueError(f"not a staging table: {name}")
    if _has(con, "database_name = current_database()", name):
        return f"ref.{name}"
    attached = con.execute("SELECT count(*) FROM duckdb_databases() WHERE database_name = ?", [ALIAS]).fetchone()[0]
    if not attached:
        db = con.execute("SELECT path FROM duckdb_databases() WHERE database_name = current_database()").fetchone()
        f = path(Path(db[0])) if db and db[0] else None
        if f is None or not f.exists():
            return None
        con.execute(f"ATTACH '{f}' AS {ALIAS} (READ_ONLY)")
    return f"{ALIAS}.ref.{name}" if _has(con, f"database_name = '{ALIAS}'", name) else None


# PR 342 (2026-12-26): the warehouse's heaviest column, 4.4 MB lighter in ZSTD (19.4 -> 15.0 MB for its table). No page reads it:
# the search reads mart.search_index; only scripts/eval_search.py scans it. Every other column keeps DuckDB's own choice.
COLONNES_ZSTD = {("core", "formation_year"): ("search_text",)}


def compact(db_file: Path, zstd: dict | None = None) -> None:
    """Copy a finished warehouse into a fresh file and put it in its place. DuckDB never shrinks a file: the blocks of every
    table dropped during the build (staging, intermediate tables) stay in it. COPY FROM DATABASE writes only what is there;
    the tables of `zstd` ({(schema, table): columns}, COLONNES_ZSTD) are then written again with those columns in ZSTD."""
    import duckdb
    db_file = Path(db_file)
    fresh = db_file.with_name(db_file.name + ".compact")
    fresh.unlink(missing_ok=True)
    con = duckdb.connect()
    try:
        con.execute(f"ATTACH '{db_file}' AS src (READ_ONLY)")
        con.execute(f"ATTACH '{fresh}' AS dst")
        zstd = COLONNES_ZSTD if zstd is None else zstd
        cols = {t: con.execute("""SELECT column_name, data_type FROM duckdb_columns() WHERE database_name = 'src' AND schema_name = ? AND table_name = ?
                                  ORDER BY column_index""", list(t)).fetchall() for t in zstd}
        lourdes = {t: c for t, c in cols.items() if {n for n, _ in c} & set(zstd[t])}      # a crafted warehouse may have neither
        if not lourdes:
            con.execute("COPY FROM DATABASE src TO dst")
        else:
            con.execute("COPY FROM DATABASE src TO dst (SCHEMA)")
            for s, t in con.execute("SELECT schema_name, table_name FROM duckdb_tables() WHERE database_name = 'src' ORDER BY ALL").fetchall():
                if (s, t) in lourdes:
                    champs = ", ".join(f'"{n}" {ty}' + (" USING COMPRESSION zstd" if n in zstd[s, t] else "") for n, ty in lourdes[s, t])
                    con.execute(f'DROP TABLE dst."{s}"."{t}"')
                    con.execute(f'CREATE TABLE dst."{s}"."{t}" ({champs})')
                con.execute(f'INSERT INTO dst."{s}"."{t}" SELECT * FROM src."{s}"."{t}"')
                n, m = (con.execute(f'SELECT count(*) FROM {d}."{s}"."{t}"').fetchone()[0] for d in ("src", "dst"))
                if n != m:
                    raise RuntimeError(f"{s}.{t}: {m} lignes copiées sur {n}")
    finally:
        con.close()
    fresh.replace(db_file)


# Audit fix P0 (owner, 2026-12-20: « Lance 1 »): the Vercel function was at 234.1 MB of 250 on 2026-12-20, and the texts file
# grows with every 2026 report and criteria read. DuckDB picks its own compression per column; for these long French texts it
# keeps most row groups uncompressed or FSST, while ZSTD stores them in less than half (measured on the 2026-12-20 file:
# 58.2 -> 46.1 MB, every row the same; a lookup by key takes 1-3 ms more). Only the tables listed here are forced to ZSTD;
# the others (brotli bodies, numbers, dates) keep DuckDB's own choice, which ZSTD does not beat.
TEXTES_ZSTD = ("rapport_texte", "grille_texte", "grille_data", "r35_formation", "r35_metier")


def compact_textes(db_file: Path, zstd: tuple = TEXTES_ZSTD) -> dict:
    """Copy the texts file beside the warehouse into a fresh one: the `zstd` tables first with ZSTD forced, then every other
    table with DuckDB's own choice, then put it in its place. The file holds tables only; a view, an index or a macro would
    not be copied, so any of them stops the copy (never a silent loss). Returns {table: rows} of the copy."""
    import duckdb
    db_file = Path(db_file)
    fresh = db_file.with_name(db_file.name + ".compact")
    fresh.unlink(missing_ok=True)
    con = duckdb.connect()
    try:
        con.execute(f"ATTACH '{db_file}' AS src (READ_ONLY)")
        extra = con.execute("""SELECT (SELECT count(*) FROM duckdb_views() WHERE database_name = 'src' AND NOT internal)
                                    + (SELECT count(*) FROM duckdb_indexes() WHERE database_name = 'src')
                                    + (SELECT count(*) FROM duckdb_functions() WHERE database_name = 'src' AND NOT internal)
                                    + (SELECT count(*) FROM duckdb_sequences() WHERE database_name = 'src')""").fetchone()[0]
        if extra:
            raise RuntimeError(f"{db_file.name}: {extra} vue(s), index ou macro(s) que la copie ne garderait pas")
        tables = con.execute("SELECT schema_name, table_name FROM duckdb_tables() WHERE database_name = 'src' "
                             "ORDER BY schema_name, table_name").fetchall()
        con.execute(f"ATTACH '{fresh}' AS dst")
        for s in sorted({s for s, _ in tables} - {"main"}):
            con.execute(f'CREATE SCHEMA dst."{s}"')
        rows = {}
        for forced in (True, False):
            con.execute(f"PRAGMA force_compression='{'zstd' if forced else 'auto'}'")
            for s, t in tables:
                if (t in zstd) == forced:
                    con.execute(f'CREATE TABLE dst."{s}"."{t}" AS SELECT * FROM src."{s}"."{t}"')
                    rows[f"{s}.{t}"] = con.execute(f'SELECT count(*) FROM dst."{s}"."{t}"').fetchone()[0]
            con.execute("CHECKPOINT dst")   # each group compressed with its own setting
        con.execute("PRAGMA force_compression='auto'")
    finally:
        con.close()
    fresh.replace(db_file)
    return rows
