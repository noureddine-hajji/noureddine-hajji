"""Audit 8 ninth pass (lot W, speed): « does this table exist? » asked once per warehouse file, not ~40 times per request.

The speed specialist measured about 40 `information_schema` probes (2-3 ms each) and 6-13 warehouse fingerprints (3.5 ms
each) on every formation page, Mes vœux list or cards' figures: about 0.1 s of server time on the critical path.

* `stamp(con)`: the attached database files with their size and modification time (one PRAGMA, then `os.stat`). An
  in-memory database, or a file that cannot be read, has no stamp: nothing is kept for it (the tests' fixtures).
* `has(con, schema, table)`: a table seen once in a stamped warehouse is remembered; an ABSENT table is asked again each
  time (so a table created later in the same file is never missed). A rewritten file has another stamp: everything is read
  again. Views count as tables, as `information_schema.tables` says.
* `fingerprint(con, compute)`: `compute(con)` (carte._fingerprint) once per stamp.
* `une_reponse()` (audit 12, lot 2): the formation page asked the stamp 54 times and the same rows three times for ONE answer. Inside
  this block the stamp and the database's name are asked once, and `lire(con, sql, params)` gives the rows already read by the same
  question. Kept in a ContextVar: one request never sees another's, and nothing outlives the block.
"""
from __future__ import annotations

import os
import threading
from contextlib import contextmanager
from contextvars import ContextVar

import duckdb

_LOCK = threading.Lock()
_SEEN: dict = {}          # stamp -> set of (schema, table) seen to exist
_FP: dict = {}            # stamp -> fingerprint


_REPONSE: ContextVar = ContextVar("suptracker_reponse", default=None)


@contextmanager
def une_reponse():
    """One answer built from ONE warehouse: what is asked twice inside is read once. Every read inside must be on that warehouse."""
    jeton = _REPONSE.set({})
    try:
        yield
    finally:
        _REPONSE.reset(jeton)


def reponse_unique(build):
    """`build` inside une_reponse(), for the keepers that call it later (garde.Memo.run)."""
    def une():
        with une_reponse():
            return build()
    return une


def _une_fois(key, compute):
    garde = _REPONSE.get()
    if garde is None:
        return compute()
    if key not in garde:
        garde[key] = compute()
    return garde[key]


def lire(con, sql: str, params=()) -> list:
    """The rows of a read; the same question inside one answer is asked once. The caller never changes the list."""
    return _une_fois(("lire", sql, repr(params)), lambda: con.execute(sql, params).fetchall())


def base(con) -> str:
    return _une_fois("base", lambda: con.execute("SELECT current_database()").fetchone()[0])


def stamp(con):
    return _une_fois("stamp", lambda: _stamp(con))


def _stamp(con):
    try:
        files = [r[2] for r in con.execute("PRAGMA database_list").fetchall()]
    except duckdb.OutOfMemoryException:
        raise
    except Exception:  # noqa: BLE001 - no stamp: nothing kept
        return None
    out = []
    for f in files:
        if not f:
            return None                                   # an in-memory database: never kept
        try:
            st = os.stat(f)
        except OSError:
            return None
        out.append((f, st.st_mtime_ns, st.st_size))
        try:                                              # a write not yet checkpointed changes the WAL, not the file
            w = os.stat(f + ".wal")
            out.append((f + ".wal", w.st_mtime_ns, w.st_size))
        except OSError:
            pass
    return tuple(out) or None


def _ask(con, schema: str, table: str) -> bool:
    return bool(con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = ? AND table_name = ?",
                            [schema, table]).fetchone()[0])


def has(con, schema: str, table: str) -> bool:
    s = stamp(con)
    if s is not None:
        with _LOCK:
            seen = _SEEN.get(s)
            if seen is not None and (schema, table) in seen:
                return True
    ok = _ask(con, schema, table)
    if ok and s is not None:
        with _LOCK:
            if len(_SEEN) > 8:
                _SEEN.clear()
            _SEEN.setdefault(s, set()).add((schema, table))
    return ok


def has_column(con, schema: str, table: str, column: str) -> bool:
    """As `has`, for one column (kept under a name no table can carry)."""
    key, s = (schema, f"{table}\0{column}"), stamp(con)
    if s is not None:
        with _LOCK:
            if key in _SEEN.get(s, ()):
                return True
    ok = bool(con.execute("""SELECT count(*) FROM information_schema.columns WHERE table_schema = ? AND table_name = ?
                             AND column_name = ?""", [schema, table, column]).fetchone()[0])
    if ok and s is not None:
        with _LOCK:
            if len(_SEEN) > 8:
                _SEEN.clear()
            _SEEN.setdefault(s, set()).add(key)
    return ok


def kept(cache: dict, con, key, compute, maxi: int = 16):
    """compute() once per warehouse file and current database, in the caller's own `cache` (a fact of the warehouse, asked several
    times per request); an in-memory database is asked again each time. The caller never changes what it receives."""
    s = stamp(con)
    if s is None:
        return compute()
    k = (s, base(con), key)
    with _LOCK:
        if k in cache:
            return cache[k]
    v = compute()
    with _LOCK:
        if len(cache) > maxi:
            cache.clear()
        cache[k] = v
    return v


def fingerprint(con, compute):
    s = stamp(con)
    if s is None:
        return compute(con)
    with _LOCK:
        if s in _FP:
            return _FP[s]
    fp = compute(con)
    with _LOCK:
        if len(_FP) > 8:
            _FP.clear()
        _FP[s] = fp
    return fp


def forget() -> None:
    """Tests: start from nothing."""
    with _LOCK:
        _SEEN.clear()
        _FP.clear()
