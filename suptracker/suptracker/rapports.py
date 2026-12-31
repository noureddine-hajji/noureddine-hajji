"""Parcoursup public reports ("rapports publics des commissions d'examen des vœux"), per formation.

Source: the report PDFs archived by the Internet Archive, harvested and parsed by scripts/rapports_harvest.py (the
`suptracker-rapports` workflow) into data/rapports/harvest/: pdf_index.csv, synthese.csv, doublettes.csv, masked.csv,
qualitatif.jsonl.gz. Nothing here downloads anything.

A report is USED only when it is identified and verified:
  * its formation code is printed in its tables "(1234)" (2024 on), else it is the g_ti_cod of its link (older reports),
  * and its candidates who confirmed the vœu (summed over the calling groups) EQUAL the SIES nb_voe_pp of that code and
    session. Any other report is left out (counted in core.rapport_audit).
One report per (code, session): the latest verified capture.
Not yet cross-checked (owner's choice, 2026-11-09): a report read on the formation's LIVE fiche, for a session SIES has not
published yet, whose formation code is printed in its tables (and whose counts hold together: confirmed > 0, en position <=
confirmed), is kept with `recoupe` = false; the page says "pas encore recoupé avec les chiffres de <session>". Once SIES
publishes that session the ordinary check applies (a mismatch drops it). An archived report is never kept unverified.

Figures: per bac type and doublette, as published (confirmed, ranked, "en position de recevoir une proposition",
accepted). The rate shown is en_position / confirmed: the formation's own access rate broken down by doublette, computed
from published counts (never a chance of admission). "Autres doublettes" is the formation's own bucket.
Texts: the jury's criteria (with their published importance), the specialties it takes into account and their weight,
eliminating criteria, method, algorithm, advice: verbatim, never interpreted. Options (maths expertes...) are only
QUOTED when the jury names them. Signatures are never stored.
"""
from __future__ import annotations

from . import tables as TB

import csv
import gzip
import json
import re
from functools import lru_cache
from pathlib import Path

from . import config
from . import journey as J
from . import voies as VO

HARVEST = Path(__file__).resolve().parents[1] / "data" / "rapports" / "harvest"
BAC = {"Baccalauréat Général": "bg", "Baccalauréat Technologique": "bt", "Baccalauréat Professionnel": "bp"}
IMPORTANCE = ("Essentiel", "Très important", "Important", "Complémentaire")
USABLE = ("ok", "ok_repare")          # ok_repare: rebuilt by qpdf and COMPLETE (scripts/rapports_harvest.complete)
LINK_RE = re.compile(r"g_ea_cod=([0-9A-Z]+)|g_ti_cod=(\d+)|c_ja_cod=(\d+)")


def clean_eds_list(items: list) -> list:
    """Twin of scripts/rapports_parse.clean_eds_list: the list stops at the first line that is not a specialty."""
    out = []
    for x in items:
        x = str(x).strip()
        if not x or "?" in x or len(x) > 90 or re.match(r"(?i)(crit[èe]res?|vous avez|pr[ée]ciser|non,|oui,)", x):
            break
        out.append(x)
    return out


def _bac(label: str) -> str | None:
    for k, v in BAC.items():
        if label.startswith(k):
            return v
    return None


def _link(url: str) -> dict:
    out = {}
    for m in LINK_RE.finditer(url or ""):
        if m.group(1):
            out["g_ea_cod"] = m.group(1)
        if m.group(2):
            out["g_ti_cod"] = m.group(2)
        if m.group(3):
            out["c_ja_cod"] = m.group(3)
    return out


def _int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


_VALUES = re.compile(r"\s*INSERT INTO (\S+) VALUES \(\?(?:, \?)*\)\s*")


def _insert(con, sql: str, rows: list) -> None:
    """The rows into the table, in their order. DuckDB runs executemany row by row (the growing harvests made it 6 of the
    synthetic build's 12 minutes, 2026-11-26): the rows go in as ONE Arrow table instead, each column typed by pyarrow from its
    Python values; a column pyarrow cannot type (mixed values) falls back to executemany, the same rows either way."""
    if not rows:                               # DuckDB refuses an empty executemany (e.g. no report matches the warehouse)
        return
    m = _VALUES.fullmatch(sql)
    if m:
        try:
            import pyarrow as pa
            cols = list(zip(*rows))
            table = pa.table({f"c{i}": pa.array(list(col)) for i, col in enumerate(cols)})
        except Exception:  # noqa: BLE001  (pyarrow absent or a column it cannot type: the row-by-row path)
            table = None
        if table is not None and table.num_columns == sql.count("?"):
            con.register("_rows_insert", table)
            try:
                con.execute(f"INSERT INTO {m.group(1)} SELECT * FROM _rows_insert")
                return
            except Exception:  # noqa: BLE001  (a type DuckDB will not cast: one statement, nothing inserted, row by row then)
                pass
            finally:
                con.unregister("_rows_insert")
    con.executemany(sql, rows)


def _read(path: Path) -> list[dict]:
    return list(csv.DictReader(open(path, encoding="utf-8"))) if path.exists() else []


def build(con, harvest: Path | None = HARVEST, textes: Path | None = None) -> dict:
    """textes: the file the jury texts go to (the full build: beside the warehouse, which they alone would push over GitHub's
    100 MB limit); None keeps them in core.rapport_texte (tests, red teams)."""
    con.execute("CREATE SCHEMA IF NOT EXISTS core")
    con.execute("""CREATE OR REPLACE TABLE core.rapport (cod_aff_form VARCHAR, session INTEGER, digest VARCHAR, capture VARCHAR,
        url VARCHAR, confirmes INTEGER, en_position INTEGER, acceptes INTEGER, methode VARCHAR, n_formations INTEGER, source VARCHAR,
        recoupe BOOLEAN)""")
    con.execute("""CREATE OR REPLACE TABLE core.rapport_doublette (cod_aff_form VARCHAR, session INTEGER, bac VARCHAR, rang INTEGER,
        libelle VARCHAR, doublette_key VARCHAR, autres BOOLEAN, confirmes INTEGER, classes INTEGER, en_position INTEGER,
        acceptes INTEGER)""")
    con.execute("CREATE OR REPLACE TABLE core.rapport_masque (cod_aff_form VARCHAR, session INTEGER, bac VARCHAR)")
    con.execute("CREATE OR REPLACE TABLE core.rapport_texte (digest VARCHAR, data VARCHAR)")
    con.execute("""CREATE OR REPLACE TABLE core.rapport_audit (digest VARCHAR, session INTEGER, code VARCHAR, methode VARCHAR,
        confirmes INTEGER, sies INTEGER, decision VARCHAR)""")
    if harvest is None or not (harvest / "pdf_index.csv").exists():
        return {"rapports": 0}
    idx = {r["digest"]: r for r in _read(harvest / "pdf_index.csv") if r.get("status") in USABLE}
    syn: dict = {}
    for r in _read(harvest / "synthese.csv"):
        syn.setdefault(r["digest"], []).append(r)
    sies = {(c, s): (v, e) for c, s, v, e in con.execute("""SELECT cod_aff_form, session, nb_voe_pp,
        coalesce(ran_grp1, 0) + coalesce(ran_grp2, 0) + coalesce(ran_grp3, 0) FROM core.formation_year""").fetchall()}
    max_sies = max((s for _, s in sies), default=None)
    chosen, audit = {}, []
    for dig, r in idx.items():
        s = _int(r.get("session"))
        rows = syn.get(dig, [])
        codes = [c for c in (r.get("codes") or "").split(";") if c]
        if codes:
            cands = [(c, "code_imprime", [x for x in rows if x["code"] == c]) for c in codes]
        else:                                   # older reports print no code: the link's g_ti_cod, checked below
            ti = _link(r["original"]).get("g_ti_cod")
            cands = [(ti, "g_ti_cod", rows)] if ti else []
        for code, how, rs in cands:
            conf = sum(_int(x["confirmes"]) or 0 for x in rs)
            pos = sum(_int(x["en_position"]) or 0 for x in rs)
            acc = sum(_int(x["acceptes"]) or 0 for x in rs)
            ref = sies.get((code, s))
            ok = bool(rs) and ref is not None and ref[0] == conf
            pending = (not ok and bool(rs) and ref is None and r.get("source") == "live" and how == "code_imprime"
                       and s is not None and max_sies is not None and s > max_sies and conf > 0 and pos <= conf)
            audit.append((dig, s, code, how, conf, ref[0] if ref else None,
                          "retenu" if ok else "retenu, non recoupé" if pending else "écarté"))
            if not (ok or pending):
                continue
            k = (code, s)
            if k not in chosen or r["timestamp"] > chosen[k]["capture"]:
                chosen[k] = {"cod_aff_form": code, "session": s, "digest": dig, "capture": r["timestamp"], "url": r["original"],
                             "confirmes": conf, "en_position": pos, "acceptes": acc, "methode": how, "n_formations": len(cands),
                             "source": "live" if r.get("source") == "live" else "archive", "recoupe": ok}
    _insert(con, "INSERT INTO core.rapport_audit VALUES (?, ?, ?, ?, ?, ?, ?)", audit)
    keys = ["cod_aff_form", "session", "digest", "capture", "url", "confirmes", "en_position", "acceptes", "methode", "n_formations", "source",
            "recoupe"]
    _insert(con, f"INSERT INTO core.rapport VALUES ({', '.join('?' * len(keys))})", [[v[k] for k in keys] for v in chosen.values()])
    used = {(v["digest"], v["cod_aff_form"]): v for v in chosen.values()}
    by_dig = {}
    for v in chosen.values():
        by_dig.setdefault(v["digest"], []).append(v)
    dbl, rank = [], {}
    for r in _read(harvest / "doublettes.csv"):
        dig = r["digest"]
        targets = [used[(dig, r["code"])]] if r["code"] and (dig, r["code"]) in used else \
            (by_dig.get(dig, []) if not r["code"] and len(by_dig.get(dig, [])) == 1 else [])
        for v in targets:
            bac = _bac(r["bac"])
            if bac is None:
                continue
            k = (v["cod_aff_form"], v["session"], bac)
            rank[k] = rank.get(k, 0) + 1
            p = J.parse_doublette(r["doublette"].replace("&", " "))
            autres = r["doublette"].strip().lower().startswith("autres")
            dbl.append((v["cod_aff_form"], v["session"], bac, rank[k], r["doublette"], J.doublette_key(*p) if p and bac == "bg" else None,
                        autres, _int(r["confirmes"]), _int(r["classes"]), _int(r["en_position"]), _int(r["acceptes"])))
    _insert(con, "INSERT INTO core.rapport_doublette VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", dbl)
    msk = set()
    for r in _read(harvest / "masked.csv"):
        dig = r["digest"]
        targets = [used[(dig, r["code"])]] if r["code"] and (dig, r["code"]) in used else \
            (by_dig.get(dig, []) if not r["code"] and len(by_dig.get(dig, [])) == 1 else [])
        for v in targets:
            if (b := _bac(r["bac"])):
                msk.add((v["cod_aff_form"], v["session"], b))
    _insert(con, "INSERT INTO core.rapport_masque VALUES (?, ?, ?)", sorted(msk))
    texts = []
    q = harvest / "qualitatif.jsonl.gz"
    if q.exists():
        with gzip.open(q, "rt", encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                if d["digest"] in by_dig:
                    eds = d.get("eds") or {}
                    if eds.get("liste"):                # harvested before the parser stopped there: same rule, applied here
                        eds["liste"] = {k: clean_eds_list(v) for k, v in eds["liste"].items() if clean_eds_list(v)}
                    texts.append((d["digest"], json.dumps({k: mask_contacts(d.get(k)) for k in TEXT_KEYS}, ensure_ascii=False)))
    if textes is None:
        _insert(con, "INSERT INTO core.rapport_texte VALUES (?, ?)", texts)
    else:
        con.execute("DROP TABLE core.rapport_texte")
        _write_texts(textes, texts)
    return {"rapports": len(chosen), "doublettes": len(dbl), "textes": len(texts), "ecartes": sum(1 for a in audit if a[-1] == "écarté")}


# Contacts (owner, 2026-12-18, reverses 2026-11-27): the jury texts keep the e-mail addresses and phone numbers the reports
# print, clickable on the page; only those removed at their owner's request (coordonnees.RETIRES) are masked, again at build
from . import coordonnees as CO  # noqa: E402

CONTACT_EMAIL, CONTACT_PHONE = CO.EMAIL, CO.PHONE
MASK_EMAIL, MASK_PHONE = "[adresse dans le rapport Parcoursup]", "[numéro dans le rapport Parcoursup]"


def mask_contacts(v):
    """Every string inside v (str, list, dict) as printed, but for the contacts in coordonnees.RETIRES."""
    return CO.garde(v)


TEXT_KEYS = ("criteres", "eds", "options_citees", "eliminatoires", "modalites", "algorithme", "conseils")


_COLS: dict = {}          # the columns of core.rapport, read once per warehouse (tables.kept)


def _has(con, schema, table) -> bool:
    return TB.has(con, schema, table)          # audit 8 ninth pass (lot W): once per warehouse file


def rate(pos, conf):
    return None if not conf or pos is None else round(100 * pos / conf, 1)


def for_formation(con, cod: str, session: int | None = None, textes: bool = True) -> dict | None:
    """The report block of a formation page: the report of this session when there is one, else the most recent one of
    this code (its session is always shown). `textes=False` (lists: Mes vœux, the map) skips the jury texts."""
    got = _blocs(con, [cod], session).get(cod)
    if not got:
        return None
    b, dig = got
    t = texte(con, dig) if textes else None
    return {**b, "textes": json.loads(t) if t else None}


def for_formations(con, cods: list[str], session: int | None = None) -> dict:
    """{code: the block `for_formation(textes=False)` gives} for the codes that have a report, in four reads for all of them (audit 10,
    PR 13: five reads per card before)."""
    return {c: b for c, (b, _dig) in _blocs(con, cods, session).items()}


def _blocs(con, cods: list[str], session: int | None) -> dict:
    """{code: (block, digest of its texts)}."""
    if not cods or not _has(con, "core", "rapport"):
        return {}
    have = TB.kept(_COLS, con, "rapport", lambda: {c for (c,) in con.execute("""SELECT column_name FROM information_schema.columns
        WHERE table_schema = 'core' AND table_name = 'rapport'""").fetchall()})
    cols = f"{'source' if 'source' in have else chr(39) + 'archive' + chr(39)}, {'recoupe' if 'recoupe' in have else 'true'}"   # older warehouses
    q = ", ".join("?" * len(cods))
    chef, sessions = {}, {}
    for c, *r in TB.lire(con, f"""SELECT cod_aff_form, session, digest, capture, url, confirmes, en_position, methode, n_formations, {cols}
            FROM core.rapport WHERE cod_aff_form IN ({q}) ORDER BY cod_aff_form, session""", cods):
        sessions.setdefault(c, []).append(r[0])
        if c not in chef or chef[c][0] != session:        # the asked session wins, else the most recent one (sessions ascend)
            chef[c] = r
    if not chef:
        return {}
    voies, masked = {}, {}
    for c, s, bac, rang, lib, dkey, autres, n, cl, p, a in TB.lire(con, f"""SELECT cod_aff_form, session, bac, rang, libelle, doublette_key,
            autres, confirmes, classes, en_position, acceptes FROM core.rapport_doublette WHERE cod_aff_form IN ({q})
            ORDER BY bac, rang""", cods):
        if c in chef and chef[c][0] == s:
            voies.setdefault(c, {}).setdefault(bac, []).append(
                {"libelle": lib, "key": dkey, "voie": VO.voie_key(bac, lib, autres), "autres": autres,
                 "confirmes": n, "classes": cl, "en_position": p, "acceptes": a, "taux": rate(p, n)})
    for c, s, bac in TB.lire(con, f"SELECT cod_aff_form, session, bac FROM core.rapport_masque WHERE cod_aff_form IN ({q}) ORDER BY bac", cods):
        if c in chef and chef[c][0] == s:
            masked.setdefault(c, []).append(bac)
    keys = {s: VO.session_keys(con, s) for s in {r[0] for r in chef.values()}}
    out = {}
    for c, (s, dig, cap, url, conf, pos, how, nf, src, recoupe) in chef.items():
        live = src == "live"              # read on the Parcoursup fiche itself: the link is Parcoursup's (until the next campaign)
        out[c] = ({"session": s, "sessions": sessions[c], "capture": cap, "source": "live" if live else "archive", "recoupe": bool(recoupe),
                   "archive": url if live else f"https://web.archive.org/web/{cap}/{url}",
                   "confirmes": conf, "en_position": pos, "taux_global": rate(pos, conf), "methode": how, "concours": nf > 1,
                   "doublettes": voies.get(c, {}), "masques": masked.get(c, []), "textes": None, "voie_keys": keys[s]}, dig)
    return out


def lineage_pairs(con, years: list[dict]) -> list[dict]:
    """The evolution page's per-campaign pair rates (owner, 2026-11-22): for each (session, code) of a lineage, the bac général
    table of THAT code's report of THAT session (never another session's: `for_formation` would fall back to the latest one),
    cross-checked only (`recoupe`). Published counts; the page picks the student's row with pickRapport, year by year."""
    if not _has(con, "core", "rapport"):
        return []
    have = {c for (c,) in con.execute("""SELECT column_name FROM information_schema.columns WHERE table_schema = 'core'
                                          AND table_name = 'rapport'""").fetchall()}
    src_col = "source" if "source" in have else "'archive'"
    ok_col = "recoupe" if "recoupe" in have else "true"          # older warehouses
    out = []
    for y in years:
        cod, s = y["cod_aff_form"], y["session"]
        r = con.execute(f"""SELECT capture, url, confirmes, en_position, {src_col} FROM core.rapport
                            WHERE cod_aff_form = ? AND session = ? AND {ok_col}""", [cod, s]).fetchone()
        if not r:
            continue
        cap, url, conf, pos, src = r
        voies = {"bg": [], "bt": [], "bp": []}
        for bac, lib, dkey, autres, c, p in con.execute("""SELECT bac, libelle, doublette_key, autres, confirmes, en_position
                FROM core.rapport_doublette WHERE cod_aff_form = ? AND session = ? ORDER BY bac, rang""", [cod, s]).fetchall():
            if bac in voies:          # bac techno / pro rows carry their route key (voies.voie_key), as for_formation's do
                voies[bac].append({"libelle": lib, "key": dkey, "voie": VO.voie_key(bac, lib, autres), "autres": autres,
                                   "confirmes": c, "en_position": p, "taux": rate(p, c)})
        masque = con.execute("SELECT count(*) FROM core.rapport_masque WHERE cod_aff_form = ? AND session = ? AND bac = 'bg'",
                             [cod, s]).fetchone()[0] > 0
        live = src == "live"
        out.append({"session": s, "cod_aff_form": cod, "capture": cap, "source": "live" if live else "archive",
                    "archive": url if live else f"https://web.archive.org/web/{cap}/{url}", "confirmes": conf, "en_position": pos,
                    "masque_bg": masque, "doublettes": voies, "voie_keys": VO.session_keys(con, s)})
    return out


TEXTES_FILE = "rapport_textes.duckdb"   # the jury texts, beside the warehouse: they alone would push it over GitHub's 100 MB limit


def textes_path(db_path: Path) -> Path:
    return db_path.with_name(TEXTES_FILE)


def _write_texts(path: Path, texts: list) -> None:
    """A fresh file (written beside, then swapped in), sorted by digest."""
    import duckdb
    tmp = path.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    tc = duckdb.connect(str(tmp))
    try:
        tc.execute("CREATE TABLE rapport_texte (digest VARCHAR, data VARCHAR)")
        _insert(tc, "INSERT INTO rapport_texte VALUES (?, ?)", sorted(texts))
        tc.execute("CHECKPOINT")
    finally:
        tc.close()
    tmp.replace(path)


def texte(con, dig: str) -> str | None:
    """A report's texts: in the warehouse when it holds them (test fixtures, older warehouses), else in the file beside it."""
    if con.execute("""SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core'
                      AND table_name = 'rapport_texte'""").fetchone()[0]:
        t = con.execute("SELECT data FROM core.rapport_texte WHERE digest = ?", [dig]).fetchone()
        return t[0] if t else None
    db = next(iter(TB.lire(con, "SELECT path FROM duckdb_databases() WHERE database_name = current_database()")), None)
    f = textes_path(Path(db[0])) if db and db[0] else None
    if f is None or not f.exists():
        return None
    t = _texts_con(str(f), f.stat().st_mtime_ns).cursor().execute(
        "SELECT data FROM rapport_texte WHERE digest = ?", [dig]).fetchone()
    return t[0] if t else None


@lru_cache(maxsize=2)
def _texts_con(path: str, _mtime: int):
    import duckdb
    return duckdb.connect(path, read_only=True)


def pick(block: dict | None, dkey: str | None) -> dict | None:
    """The student's row in THIS formation's report: its own doublette, else the formation's 'Autres doublettes' (Python twin
    of the page's pickRapport)."""
    if not block or not dkey:
        return None
    rows = block["doublettes"].get("bg") or []
    mine = next((x for x in rows if x["key"] == dkey), None)
    if mine:
        return {**mine, "source": "doublette"}
    if any(x["key"] is None and not x["autres"] for x in rows):
        return None                      # owner, 2026-11-19: a pair label no rule knows may be the student's (arts): never the bucket
    other = next((x for x in rows if x["autres"]), None)
    return {**other, "source": "autres"} if other else None


# ---------------------------------------------------------------------------------------------------------------------------
# Campagne suivante (owner, 2026-12-19: « exploiter au max les données 2026 tout en respectant les méthodologies des années
# précédentes … les taux calculés qui reprennent la même méthode que les taux officiels »).
# A formation whose LIVE report of a campaign SIES has not published yet was read (`recoupe` false, see build) gets, on the page
# of the latest SIES campaign, that campaign's figures computed EXACTLY as the official ones:
#   * access rate = candidates ranked high enough to receive a proposal / candidates who confirmed the vœu, phase principale,
#     summed over the calling groups (the report's own totals). Measured on 2025, where both exist (12,591 cross-checked
#     reports): this ratio gives SIES's `taux_acces_ens` within one point for 99.9 % of them (mean gap 0.25 point), and the
#     report's numerator equals SIES's ran_grp1 + ran_grp2 + ran_grp3 for 99.9 %: the same numerator and denominator;
#   * per bac: the same ratio over every line of the bac (its « Autres » bucket included), as `carte.bac_lines` reads the
#     latest campaign's verified report; a masked table = no figure; fewer than SEUIL_LIGNE confirmed = fragile.
# Display only: never in a zone, a prévision, Plan B or Mes vœux's checks (those move to the new campaign when SIES publishes it
# and `config.YEARS` takes it). No arrow against the previous campaign. Red team `redteam_campagne.py`.
SEUIL_LIGNE = 20        # = journey.MIN_SERIES_CANDIDATES, the page's DBL_SEUIL


def page_courante(con, cod: str, session: int | None) -> int | None:
    """The ministry's latest campaign when `session` is the page a student opens for `cod`: the page of that campaign, or, for a
    formation that campaign does not hold (back on Parcoursup after a year without: sprint 12.4), the page of its own newest one. None on
    any older page: the campaign after the ministry's latest one is never quoted there."""
    if session is None or not _has(con, "core", "formation_year"):
        return None
    latest = TB.lire(con, "SELECT max(session) FROM core.formation_year")[0][0]
    if latest is None or int(session) > int(latest):
        return None
    if int(session) < int(latest) and TB.lire(con, "SELECT max(session) FROM core.formation_year WHERE cod_aff_form = ?", [str(cod)])[0][0] != int(session):
        return None
    return int(latest)


def absente(session: int, latest: int) -> dict:
    """{"absente": the ministry's latest campaign} on the page of a formation it does not hold: no zone there, and the pages say so."""
    return {"absente": latest} if int(session) < latest else {}


def profil_suivant(con, cod: str, session: int | None) -> dict | None:
    """Owner, 2026-12-22: the next campaign's published figures the page's « pour votre profil » reads by the same chain as the
    ministry's latest campaign (journey.rates_next is the zones' twin): {"session", "rapport", "fiche": {bac: {taux, annee,
    candidats}}, "bacs": {bac: {taux, source, n}}}, on the page a student opens only (page_courante). The report block carries
    no `recoupe` (the choice of a figure must not discard it) but `a_venir`: the ministry has no figure of that campaign yet to
    compare it with, and the page says so (Codex, PR 295)."""
    latest = page_courante(con, cod, session)
    if latest is None:
        return None
    from . import profil_officiel as PO
    y, rp, fiche, bacs = int(latest) + 1, None, {}, {}
    if _has(con, "core", "rapport"):
        b = for_formation(con, cod, y, textes=False)
        if b and b["session"] == y:
            rp = {k: b[k] for k in ("session", "source", "capture", "archive", "doublettes", "masques", "voie_keys", "confirmes", "en_position", "taux_global")}
            rp["a_venir"] = True
            for bac, rows in b["doublettes"].items():
                if bac not in b["masques"] and all(x["confirmes"] is not None and x["en_position"] is not None for x in rows):
                    n, k = sum(x["confirmes"] for x in rows), sum(x["en_position"] for x in rows)
                    if n and k <= n:
                        bacs[bac] = {"taux": rate(k, n), "source": "rapport", "n": n}
    for bac, r in PO.of_codes(con, [cod], y).get(cod, {}).items():
        n, p = r["candidats"] or 0, r["propositions"]
        if n >= PO.MIN_CANDIDATS and r["taux"] is not None:
            fiche[bac] = {"taux": r["taux"], "annee": y, "candidats": n}
        elif n >= PO.MIN_CANDIDATS and p is not None and p <= 1:            # audit 11, PR 1: counts printed, no rate (journey.rates_next)
            fiche[bac] = {"taux": 100 * p // n, "annee": y, "candidats": n, "propositions": p}
    return {"session": y, "rapport": rp, "fiche": fiche, "bacs": bacs} if rp or fiche else None


def peu(confirmes) -> dict:
    """Audit 12 (2026-12-26): {"peu": n} under SEUIL_LIGNE candidates, nothing otherwise. The all-candidates rate of the campaign after
    the ministry's latest one was printed bare on 2 candidates out of 11 (39932): every page says the count and « chiffre fragile »."""
    return {"peu": int(confirmes)} if confirmes and confirmes < SEUIL_LIGNE else {}


def taux_suivants(con, cods: list[str]) -> dict[str, dict]:
    """Audit 10, PR 4 (« une seule réponse par question »): {code: {"session", "taux"}}, the all-candidates rate of the campaign
    after the ministry's latest one, for the lists, the printed page and the comparator: the very figure of the formation page
    (campagne_suivante) and of the search card (carte.suivants), by the ministry's own ratio. Always computed, tagged by the page."""
    if not cods or not _has(con, "core", "rapport") or not _has(con, "core", "formation_year"):
        return {}
    y = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0] + 1
    return {c: {"session": y, "taux": rate(k, n), **peu(n)} for c, n, k in con.execute("""SELECT cod_aff_form, confirmes, en_position FROM core.rapport
        WHERE session = ? AND confirmes > 0 AND en_position <= confirmes AND list_contains(?, cod_aff_form)""", [y, list(cods)]).fetchall()}


def campagne_suivante(con, cod: str, session: int | None) -> dict | None:
    """The newest report of `cod` for a campaign after SIES's latest one, on the page a student opens only (page_courante).
    `precedent`: the official rate of the page's own campaign, only when both are calculated alike (config.RUPTURES: 2024 and 2026 are not)."""
    latest = page_courante(con, cod, session) if _has(con, "core", "rapport") else None
    if latest is None:
        return None
    r = con.execute("SELECT max(session) FROM core.rapport WHERE cod_aff_form = ? AND session > ?", [cod, latest]).fetchone()
    if not r or r[0] is None:
        return None
    b = for_formation(con, cod, r[0], textes=False)
    if not b or b["session"] != r[0] or not b["confirmes"]:
        return None
    bacs = {}
    for bac in ("bg", "bt", "bp"):
        if bac in b["masques"]:
            bacs[bac] = {"taux": None, "masque": True}
            continue
        rows = b["doublettes"].get(bac) or []
        c = sum(x["confirmes"] or 0 for x in rows)
        p = sum(x["en_position"] or 0 for x in rows)
        if c:
            bacs[bac] = {"taux": rate(p, c), "confirmes": c, "en_position": p, "fragile": c < SEUIL_LIGNE}
    prev = con.execute("SELECT taux_acces_ens FROM core.formation_year WHERE cod_aff_form = ? AND session = ?", [cod, session]).fetchone()
    return {"session": b["session"], "source": b["source"], "capture": b["capture"], "archive": b["archive"], "recoupe": b["recoupe"],
            "confirmes": b["confirmes"], "en_position": b["en_position"], "taux": b["taux_global"], **peu(b["confirmes"]), "bacs": bacs, **absente(session, latest),
            "precedent": {"session": session, "taux": prev[0] if prev else None} if config.meme_calcul("taux_acces_ens", session, b["session"]) else None}
