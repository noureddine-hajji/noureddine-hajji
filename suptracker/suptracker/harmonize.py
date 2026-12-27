"""Raw SIES Parquet -> unified DuckDB analytical schema.

Tables produced
  core.formation_year   one row per (session, cod_aff_form), canonical columns + flags
  core.specialites      specialty-doublette outcomes, long format
  core.cartographie     latest fiche URL / coordinates per cod_aff_form
  meta.schema_audit     which upstream column fed each canonical field, per vintage
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

import duckdb

from . import config
from .schema import VOEUX_FIELDS, Field, norm, resolve, resolve_by_keywords

FICHE_TEMPLATE = (
    "https://dossierappel.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation"
    "?g_ta_cod={cod}&typeBac=0&originePc=0"
)

# Labels identifying concours communs whose sub-wishes share one applicant pool.
SUBWISH_LABEL_RE = r"\bconcours\b|puissance alpha|\bgeipi\b|\bconcours avenir\b|\badvance\b|\bsesame\b"


def q(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'


ID_FIELDS = {"cod_uai", "cod_aff_form", "dep"}


def _text(col: str, is_id: bool = False) -> str:
    v = f"CAST({q(col)} AS VARCHAR)"
    if is_id:  # ids exported as floats ("6170.0") must match their text form
        v = f"regexp_replace({v}, '\\.0$', '')"
    return f"NULLIF(TRIM({v}), '')"


def _num(col: str) -> str:
    return f"TRY_CAST(REPLACE(TRIM(CAST({q(col)} AS VARCHAR)), ',', '.') AS DOUBLE)"


def cast_expr(f: Field, col: str | None) -> list[str]:
    if f.dtype == "GEO":
        if col is None:
            return ["NULL::DOUBLE AS lat", "NULL::DOUBLE AS lon"]
        g = f"CAST({q(col)} AS VARCHAR)"
        return [geo_expr(g, "lat") + " AS lat", geo_expr(g, "lon") + " AS lon"]
    if col is None:
        return [f"NULL::{f.dtype} AS {f.name}"]
    if f.dtype == "VARCHAR":
        return [f"{_text(col, f.name in ID_FIELDS)} AS {f.name}"]
    if f.dtype == "BIGINT":
        return [f"TRY_CAST(ROUND({_num(col)}) AS BIGINT) AS {f.name}"]
    return [f"{_num(col)} AS {f.name}"]


def geo_expr(g: str, part: str) -> str:
    """Parse ODS geo points: native GEOMETRY ('POINT (lon lat)' WKT, what the SIES Parquet
    exports carry with DuckDB >= 2.0), a {lon, lat} struct, or 'lat, lon' text."""
    wkt = f"regexp_extract({g}, 'POINT\\s*\\(\\s*(-?[0-9.]+)\\s+(-?[0-9.]+)', {2 if part == 'lat' else 1})"
    keyed = f"regexp_extract({g}, '''?{part}''?\\s*[:=]\\s*(-?[0-9.]+)', 1)"
    positional = (
        f"regexp_extract({g}, '(-?[0-9.]+)\\s*,', 1)" if part == "lat"
        else f"regexp_extract({g}, ',\\s*(-?[0-9.]+)', 1)"
    )
    return (f"TRY_CAST(CASE WHEN {g} ILIKE 'POINT%' THEN {wkt} WHEN {g} ILIKE '%{part}%' THEN {keyed} "
            f"ELSE {positional} END AS DOUBLE)")


def columns_of(con: duckdb.DuckDBPyConnection, path: Path) -> list[tuple[str, str]]:
    rows = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{path}')").fetchall()
    return [(r[0], r[1]) for r in rows]


def build_formation_year(con: duckdb.DuckDBPyConnection, raw_dir: Path) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS core; CREATE SCHEMA IF NOT EXISTS meta;")
    con.execute("""CREATE OR REPLACE TABLE meta.schema_audit (
        session BIGINT, canonical VARCHAR, upstream VARCHAR, status VARCHAR)""")
    selects = []
    for year in config.YEARS:
        path = raw_dir / f"parcoursup_{year}.parquet"
        if not path.exists():
            con.execute("INSERT INTO meta.schema_audit VALUES (?, '*', NULL, 'missing_file')", [year])
            continue
        cols = [c for c, _ in columns_of(con, path)]
        mapping = resolve(VOEUX_FIELDS, cols)
        exprs = []
        for f in VOEUX_FIELDS:
            src = mapping[f.name]
            status = "missing" if src is None else ("exact" if norm(src) == f.name else "alias")
            con.execute("INSERT INTO meta.schema_audit VALUES (?, ?, ?, ?)", [year, f.name, src, status])
            if f.name == "session":
                # Trust the registry year; keep the upstream value only to audit it.
                exprs.append(f"{year}::BIGINT AS session")
                exprs.append(
                    (f"TRY_CAST({_num(src)} AS BIGINT)" if src else "NULL::BIGINT") + " AS session_upstream")
                continue
            exprs.extend(cast_expr(f, src))
        mapped = set(v for v in mapping.values() if v)
        for c in cols:
            if c not in mapped:
                con.execute("INSERT INTO meta.schema_audit VALUES (?, NULL, ?, 'unmapped_upstream')", [year, c])
        selects.append(f"SELECT {', '.join(exprs)} FROM read_parquet('{path}')")
    if not selects:
        raise RuntimeError(f"no Parcoursup vintages found in {raw_dir}")

    con.execute("CREATE OR REPLACE TABLE core._stack AS " + " UNION ALL BY NAME ".join(selects))
    dup = con.execute("""SELECT count(*) FROM (SELECT session, cod_aff_form FROM core._stack
                         GROUP BY ALL HAVING count(*) > 1)""").fetchone()[0]
    if dup:
        raise RuntimeError(f"{dup} duplicated (session, cod_aff_form) keys in raw data")

    con.execute(f"""
    CREATE OR REPLACE TABLE core.formation_year AS
    WITH base AS (
      SELECT *,
        strip_accents(lower(concat_ws(' ', lib_for_voe_ins, lib_comp_voe_ins, detail_forma))) AS _lbl
      FROM core._stack WHERE cod_aff_form IS NOT NULL
    ),
    pools AS (   -- identical candidate counts on 4 independent fields across >=3 programmes
      SELECT session, fili, voe_tot, voe_tot_f, nb_voe_pp, nb_voe_pc,
             md5(concat_ws('|', session, fili, voe_tot, voe_tot_f, nb_voe_pp, nb_voe_pc)) AS pool_id
      FROM base WHERE voe_tot >= 100
      GROUP BY ALL HAVING count(DISTINCT cod_aff_form) >= 3
    )
    SELECT b.* EXCLUDE (_lbl),
      regexp_matches(b._lbl, '{SUBWISH_LABEL_RE}') AS subwish_label_flag,
      p.pool_id IS NOT NULL AS subwish_pool_flag,
      (regexp_matches(b._lbl, '{SUBWISH_LABEL_RE}') OR p.pool_id IS NOT NULL) AS subwish_flag,
      CASE WHEN p.pool_id IS NOT NULL THEN p.pool_id
           WHEN regexp_matches(b._lbl, '{SUBWISH_LABEL_RE}')
             THEN md5(concat_ws('|', b.session, b.fili, b.voe_tot, b.nb_voe_pp))
      END AS subwish_group_id,
      coalesce(b.acc_tot < {config.LOW_N_THRESHOLD}, TRUE) AS low_n_flag,
      -- SIES breakdowns are published on néo-bacheliers; a few upstream rows do not add up
      coalesce(b.acc_bg + b.acc_bt + b.acc_bp <> b.acc_neobac, FALSE) AS series_sum_mismatch,
      coalesce(b.acc_sansmention + b.acc_ab + b.acc_b + b.acc_tb + b.acc_tbf + b.acc_mention_non_renseignee
               <> b.acc_neobac, FALSE) AS mention_sum_mismatch,
      strip_accents(lower(concat_ws(' ', b.g_ea_lib_vx, b.ville_etab, b.cod_uai, b.form_lib_voe_acc,
                                    b.fil_lib_voe_acc, b.lib_for_voe_ins, b.lib_comp_voe_ins))) AS search_text
    FROM base b
    LEFT JOIN pools p USING (session, fili, voe_tot, voe_tot_f, nb_voe_pp, nb_voe_pc)
    """)
    con.execute("DROP TABLE core._stack")


SPE_RULES = {
    "year": [("annee",), ("session",)],
    "formation_type": [("regroupement",), ("formation",), ("filiere",)],
    "doublette": [("doublette",), ("enseignement", "specialite"), ("specialite",)],
}
SPE_EXTRA_RULES = {   # 2025 export: several aggregation levels in one file
    "aggregation_level": [("niveau", "agregation")],
    "formation_detail": [("formation",)],
}
# The SIES column named "voeux" counts CANDIDATES (people: a candidate with at least one vœu in the group of
# formations counts once). Checked on real data: its acceptations equal the admits of the formations (Licence
# Sciences juridiques 2025: 34 576 vs 34 550 bacheliers généraux) while it is 4x smaller than their vœux (90 397
# vs 347 976). Propositions are candidates with at least one proposal. Red team D1 re-checks it at every build.
SPE_COUNT_RULES = {
    "n_candidats": [("voeux",), ("confirm",), ("candidat",)],
    "n_proposition": [("propos",), ("recu",)],  # SIES: propositions_d_admissions
    "n_accepte": [("accept",), ("admis",)],
}


def audit_raw_columns(con: duckdb.DuckDBPyConnection, raw_dir: Path) -> None:
    """meta.raw_columns: every upstream column and its physical type, per raw file."""
    con.execute("CREATE OR REPLACE TABLE meta.raw_columns (dataset VARCHAR, column_name VARCHAR, column_type VARCHAR)")
    for path in sorted(raw_dir.glob("*.parquet")):
        for col, typ in columns_of(con, path):
            con.execute("INSERT INTO meta.raw_columns VALUES (?, ?, ?)", [path.stem, col, typ])


def build_specialites(con: duckdb.DuckDBPyConnection, raw_dir: Path) -> None:
    parts = []
    for key in ("specialites_2021_2024", "specialites_2025"):
        path = raw_dir / f"{key}.parquet"
        if not path.exists():
            con.execute("INSERT INTO meta.schema_audit VALUES (NULL, ?, NULL, 'missing_file')", [key])
            continue
        cols = columns_of(con, path)
        text_cols = [c for c, t in cols if t == "VARCHAR"]
        num_cols = [c for c, t in cols if t != "VARCHAR"]
        m = resolve_by_keywords(text_cols + [c for c in num_cols if "annee" in c.lower()
                                              or "session" in c.lower()], SPE_RULES)
        # an exact "formation" column beats e.g. "regroupement_de_formations_abrege"
        rest = sorted((c for c in text_cols if c not in m.values()), key=lambda c: norm(c) != "formation")
        m.update(resolve_by_keywords(rest, SPE_EXTRA_RULES))
        m.update(resolve_by_keywords([c for c in num_cols if c != m.get("year")], SPE_COUNT_RULES))
        for canon, src in m.items():
            con.execute("INSERT INTO meta.schema_audit VALUES (NULL, ?, ?, ?)",
                        [f"{key}.{canon}", src, "keyword" if src is not None else
                         # the 2021-2024 file has a single level (the group): no aggregation level or detail to read
                         "sans_objet" if canon in SPE_EXTRA_RULES else "missing"])
        sel = [
            (f"TRY_CAST({_num(m['year'])} AS BIGINT)" if m["year"] else "NULL::BIGINT") + " AS session",
            (_text(m["formation_type"]) if m["formation_type"] else "NULL") + " AS formation_type",
            (_text(m["doublette"]) if m["doublette"] else "NULL") + " AS doublette",
        ] + [(_text(m[c]) if m[c] else "NULL::VARCHAR") + f" AS {c}" for c in SPE_EXTRA_RULES] + [
            (f"TRY_CAST(ROUND({_num(m[c])}) AS BIGINT)" if m[c] else "NULL::BIGINT") + f" AS {c}"
            for c in SPE_COUNT_RULES
        ]
        parts.append(f"SELECT {', '.join(sel)}, '{key}' AS source FROM read_parquet('{path}')")
    if parts:
        con.execute(
            "CREATE OR REPLACE TABLE core.specialites AS SELECT * FROM ("
            + " UNION ALL ".join(parts) + f") WHERE session IN {tuple(config.YEARS)}")
    else:
        con.execute("""CREATE OR REPLACE TABLE core.specialites (session BIGINT, formation_type VARCHAR,
            doublette VARCHAR, aggregation_level VARCHAR, formation_detail VARCHAR, n_candidats BIGINT,
            n_proposition BIGINT, n_accepte BIGINT, source VARCHAR)""")


CARTO_RULES = {
    "cod_aff_form": [("gta",), ("g_ta_cod",), ("cod_aff_form",)],
    "fiche_url": [("fiche",), ("lien",), ("url",)],
    "geo": [("gps",), ("geo",), ("coord",)],
    "year": [("annee",), ("session",)],
    # offer attributes (field names of the ODS export, then its labels)
    "apprentissage": [("app",), ("apprentissage",)],
    "internat": [("int",), ("internat",)],
    "amenagement": [("amg",), ("amenagement",)],
}
CARTO_COLS = """cod_aff_form VARCHAR, fiche_url VARCHAR, lat DOUBLE, lon DOUBLE, carto_session BIGINT, etablissement_id_paysage VARCHAR, composante_id_paysage VARCHAR,
  apprentissage BOOLEAN, internat VARCHAR, distance VARCHAR, amenag_sport BOOLEAN, amenag_art BOOLEAN,
  etab_uai VARCHAR, etab_nom VARCHAR, types_etab VARCHAR, type_formation VARCHAR, nom_long VARCHAR, mention_lib VARCHAR,
  commune VARCHAR, departement VARCHAR"""
# the cartographie's own labels (ODS field names): the map lists the apprenticeship offers SIES does not publish
CARTO_LABELS = {"etab_uai": "etab_uai", "etab_nom": "etab_nom", "types_etab": "tc", "type_formation": "tf", "nom_long": "nm",
                "mention_lib": "fl", "commune": "commune", "departement": "departement"}


def _exact_first(cols: list[str], rules: dict) -> dict:
    """Short ODS field names (app, int, amg) are substrings of longer ones: prefer exact names."""
    exact = {norm(c): c for c in cols}
    m = resolve_by_keywords(cols, rules)
    for canon, alts in rules.items():
        hit = exact.get(alts[0][0]) if len(alts[0]) == 1 else None
        if hit:
            m[canon] = hit
    return m


def carto_flags(app: str | None, internat: str | None, amg: str | None) -> dict:
    """Python twin of the SQL decoding below (used by tests and the red team)."""
    f = lambda s: (unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())  # noqa: E731
    a, i, g = f(app), f(internat), f(amg)
    return {
        "apprentissage": None if app is None else "apprentissage" in a,
        "internat": None if internat is None else "non" if "internat" not in i else
        ("mixte" if "filles" in i and "garcons" in i else "filles" if "filles" in i
         else "garcons" if "garcons" in i else "oui"),
        "distance": None if amg is None else "partielle" if "partiellement a distance" in g else
        "totale" if "a distance" in g else "aucune",
        "amenag_sport": None if amg is None else "sportif" in g,
        "amenag_art": None if amg is None else "artiste" in g,
    }


# The cartographie lists a formation's several types and mentions in one cell. Until 2026-11-25 the export joined them with
# « , »; since 2026-11-26 with « | » (« …hôtellerie restauration|BTS - BTSA - BTSM »). Every rule reads the comma form (type
# lists, BUT items, label votes), so the new separator is written back as « , » here, once, for every session: a format-only
# change, the same labels as before (a type whose own name holds a comma is cut as it always was). Red team TY6.
CARTO_LISTS = ("type_formation", "mention_lib")


def _list_sep(expr: str) -> str:
    return f"replace({expr}, '|', ',')"


# audit 3 (2026-11-28): 10 names of the latest export carry an SQL-escaped apostrophe (« COMMERCES DE L''ALIMENTATION »);
# written back as one apostrophe, format only (red team TY6)
CARTO_QUOTES = ("etab_nom", "nom_long", "mention_lib", "commune")
TWO_QUOTES, ONE_QUOTE = "'" * 4, "'" * 2          # SQL literals of « '' » and « ' »


def _label(k: str, src: str, pays) -> str:
    e = _list_sep(pays(src)) if k in CARTO_LISTS else pays(src)
    return f"replace({e}, '{TWO_QUOTES}', '{ONE_QUOTE}')" if k in CARTO_QUOTES else e


# PR T2 (owner's answers to the red team of 2 Dec 2026): a NEW cartographie session (the 2027 map, published around mid-December)
# is served only once it lists at least CARTO_GUARD_SHARE of the formations of the session before it; until then the site keeps
# the previous session whole (map, apprenticeship offers, fiche harvest, « vérifiez qu'elle existe toujours »). Sessions up to
# CARTO_GUARD_FROM - 1 were served before the guard existed: never held back. The measure is kept in meta.carto_garde.
# 80 %, not the 90 % first planned: measured on the real export (2026-12-02), the complete 2026 map lists 89.5 % of the 2025
# formations (23,118 of 25,827): a normal year loses about 10 % of its formations, and 90 % would have held a complete map.
# A partial early publication (the risk) lists far fewer; red team DS6 checks a normal year still passes with margin.
CARTO_GUARD_SHARE = 0.80
CARTO_GUARD_FROM = 2027


def carto_guard(con, path: Path, year_col: str | None, cod_col: str) -> dict:
    """The newest session S, the one before P, how many of P's formations S lists, and whether S is held back."""
    out = {"session_nouvelle": None, "session_precedente": None, "connues": 0, "retrouvees": 0, "couverture": None,
           "seuil": CARTO_GUARD_SHARE, "retenue": False}
    if not year_col:
        return out
    yr, cod = f"TRY_CAST({_num(year_col)} AS BIGINT)", _text(cod_col, True)
    src = f"(SELECT {yr} AS s, {cod} AS c FROM read_parquet('{path}')) t"
    sess = [r[0] for r in con.execute(f"SELECT DISTINCT s FROM {src} WHERE s IS NOT NULL AND c IS NOT NULL ORDER BY s DESC").fetchall()]
    if len(sess) < 2:
        out["session_nouvelle"] = sess[0] if sess else None
        return out
    s_new, s_prev = sess[0], sess[1]
    known, found = con.execute(f"""
        SELECT count(DISTINCT c), count(DISTINCT c) FILTER (WHERE c IN (SELECT c FROM {src} WHERE s = ?))
        FROM {src} WHERE s = ? AND c IS NOT NULL""", [s_new, s_prev]).fetchone()
    cov = found / known if known else None
    out.update(session_nouvelle=s_new, session_precedente=s_prev, connues=known, retrouvees=found, couverture=cov,
               retenue=bool(s_new >= CARTO_GUARD_FROM and known and cov < CARTO_GUARD_SHARE))
    return out


def build_cartographie(con: duckdb.DuckDBPyConnection, raw_dir: Path) -> None:
    path = raw_dir / "cartographie.parquet"
    con.execute("""CREATE OR REPLACE TABLE meta.carto_garde (session_nouvelle BIGINT, session_precedente BIGINT, connues BIGINT,
                   retrouvees BIGINT, couverture DOUBLE, seuil DOUBLE, retenue BOOLEAN)""")
    if not path.exists():
        con.execute("INSERT INTO meta.schema_audit VALUES (NULL, 'cartographie', NULL, 'missing_file')")
        con.execute(f"CREATE OR REPLACE TABLE core.cartographie ({CARTO_COLS})")
        con.execute(f"CREATE OR REPLACE TABLE core.carto_nouvelle AS SELECT * FROM core.cartographie")
        con.execute("""CREATE OR REPLACE TABLE meta.carto_suivi (session_nouvelle BIGINT, session_precedente BIGINT,
                       initiales_connues BIGINT, initiales_retrouvees BIGINT, app_connues BIGINT, app_retrouvees BIGINT)""")
        return
    cols = [c for c, _ in columns_of(con, path)]
    m = _exact_first(cols, CARTO_RULES)
    for canon, src in m.items():
        con.execute("INSERT INTO meta.schema_audit VALUES (NULL, ?, ?, ?)",
                    [f"cartographie.{canon}", src, "missing" if src is None else "keyword"])
    if not m["cod_aff_form"]:
        raise RuntimeError("cartographie: no formation id column (gta / g_ta_cod) found")
    g = f"CAST({q(m['geo'])} AS VARCHAR)" if m["geo"] else "NULL"

    def pays(col):   # Paysage ids (sprint 3 register); absent from older or synthetic exports
        return f"nullif(trim(CAST({q(col)} AS VARCHAR)), '')" if col in cols else "NULL::VARCHAR"
    order = _num(m["year"]) + " DESC NULLS LAST" if m["year"] else "1"
    guard = carto_guard(con, path, m["year"], m["cod_aff_form"])
    con.execute("INSERT INTO meta.carto_garde VALUES (?, ?, ?, ?, ?, ?, ?)", [guard[k] for k in (
        "session_nouvelle", "session_precedente", "connues", "retrouvees", "couverture", "seuil", "retenue")])
    held = (f"WHERE TRY_CAST({_num(m['year'])} AS BIGINT) IS NULL OR TRY_CAST({_num(m['year'])} AS BIGINT) <= "
            f"{int(guard['session_precedente'])}") if guard["retenue"] else ""
    con.execute(f"CREATE OR REPLACE TABLE core.cartographie AS {_carto_select(m, path, g, pays, order, held)}")
    build_carto_suivi(con, path, m, guard, g, pays, order)


# owner, 2026-12-22 (« Oui, applique tes recommandations », then « Oui, ajoute les nouvelles formations dans la même PR »): the
# site follows the NEWEST map session even while the guard holds it (carte_suivie.py reads these). core.carto_nouvelle = that
# session's rows (the columns of core.cartographie); meta.carto_suivi = how many of the session before's codes it lists,
# initial formations and apprenticeship offers apart (the apprenticeship rule waits for SUIVI_APP_SHARE of them). Empty
# before CARTO_GUARD_FROM: earlier sessions were served before the rule existed.
def build_carto_suivi(con, path, m, guard, g, pays, order) -> None:
    con.execute("""CREATE OR REPLACE TABLE meta.carto_suivi (session_nouvelle BIGINT, session_precedente BIGINT,
                   initiales_connues BIGINT, initiales_retrouvees BIGINT, app_connues BIGINT, app_retrouvees BIGINT)""")
    con.execute("CREATE OR REPLACE TABLE core.carto_origine (cod_aff_form VARCHAR, groupe VARCHAR, premiere_session BIGINT)")
    s_new, s_prev = guard.get("session_nouvelle"), guard.get("session_precedente")
    if not m.get("year") or s_new is None or s_prev is None or s_new < CARTO_GUARD_FROM:
        con.execute(f"CREATE OR REPLACE TABLE core.carto_nouvelle AS {_carto_select(m, path, g, pays, order, 'WHERE false')}")
        return
    yr = f"TRY_CAST({_num(m['year'])} AS BIGINT)"
    con.execute(f"CREATE OR REPLACE TABLE core.carto_nouvelle AS {_carto_select(m, path, g, pays, order, f'WHERE {yr} = {int(s_new)}')}")
    # owner, 2026-12-25 (« Corriger en premier »): a code absent from the ministry's figures is not new for that. For each code of the
    # newest map: the first session of the export that lists it, and Parcoursup's own group of the formation (gti)
    gti = _text("gti", True) if any(c == "gti" for c, _ in columns_of(con, path)) else "NULL::VARCHAR"
    con.execute(f"""INSERT INTO core.carto_origine SELECT c, any_value(g) FILTER (WHERE s = {int(s_new)}), min(s)
        FROM (SELECT {yr} AS s, {_text(m['cod_aff_form'], True)} AS c, {gti} AS g FROM read_parquet('{path}')) t
        WHERE c IN (SELECT cod_aff_form FROM core.carto_nouvelle) GROUP BY c""")
    app = f"contains({_fold(m['apprentissage'])}, 'apprentissage')" if m.get("apprentissage") else "false"
    src = f"(SELECT {yr} AS s, {_text(m['cod_aff_form'], True)} AS c, {app} AS a FROM read_parquet('{path}')) t"
    r = con.execute(f"""SELECT count(DISTINCT c) FILTER (WHERE NOT a), count(DISTINCT c) FILTER (WHERE NOT a AND c IN (SELECT c FROM {src} WHERE s = ?)),
                               count(DISTINCT c) FILTER (WHERE a), count(DISTINCT c) FILTER (WHERE a AND c IN (SELECT c FROM {src} WHERE s = ?))
                        FROM {src} WHERE s = ? AND c IS NOT NULL""", [s_new, s_new, s_prev]).fetchone()
    con.execute("INSERT INTO meta.carto_suivi VALUES (?, ?, ?, ?, ?, ?)", [s_new, s_prev, *r])


def _carto_select(m, path, g, pays, order, where: str) -> str:
    """One row per code of the cartographie export rows `where` keeps (the newest session first): core.cartographie's columns."""
    return f"""
    SELECT cod_aff_form, fiche_url, lat, lon, carto_session, etablissement_id_paysage, composante_id_paysage,
      CASE WHEN app_raw IS NULL THEN NULL ELSE contains(app_raw, 'apprentissage') END AS apprentissage,
      CASE WHEN int_raw IS NULL THEN NULL WHEN NOT contains(int_raw, 'internat') THEN 'non'
           WHEN contains(int_raw, 'filles') AND contains(int_raw, 'garcons') THEN 'mixte'
           WHEN contains(int_raw, 'filles') THEN 'filles' WHEN contains(int_raw, 'garcons') THEN 'garcons'
           ELSE 'oui' END AS internat,
      CASE WHEN amg_raw IS NULL THEN NULL WHEN contains(amg_raw, 'partiellement a distance') THEN 'partielle'
           WHEN contains(amg_raw, 'a distance') THEN 'totale' ELSE 'aucune' END AS distance,
      CASE WHEN amg_raw IS NULL THEN NULL ELSE contains(amg_raw, 'sportif') END AS amenag_sport,
      CASE WHEN amg_raw IS NULL THEN NULL ELSE contains(amg_raw, 'artiste') END AS amenag_art,
      {", ".join(CARTO_LABELS)}
    FROM (
      SELECT {_text(m['cod_aff_form'], True)} AS cod_aff_form,
             {(_text(m['fiche_url']) if m['fiche_url'] else 'NULL')} AS fiche_url,
             {geo_expr(g, 'lat') if m['geo'] else 'NULL::DOUBLE'} AS lat,
             {geo_expr(g, 'lon') if m['geo'] else 'NULL::DOUBLE'} AS lon,
             {f"TRY_CAST({_num(m['year'])} AS BIGINT)" if m['year'] else 'NULL::BIGINT'} AS carto_session,
             {_fold(m['apprentissage'])} AS app_raw, {_fold(m['internat'])} AS int_raw,
             {_fold(m['amenagement'])} AS amg_raw,
             {pays('etablissement_id_paysage')} AS etablissement_id_paysage,
             {pays('composante_id_paysage')} AS composante_id_paysage,
             {", ".join(f"{_label(k, src, pays)} AS {k}" for k, src in CARTO_LABELS.items())},
             row_number() OVER (PARTITION BY {_text(m['cod_aff_form'], True)} ORDER BY {order}) AS rn
      FROM read_parquet('{path}') {where}) WHERE rn = 1 AND cod_aff_form IS NOT NULL
    """


def _fold(col: str | None) -> str:
    """Lower-cased, accent-free text; '' for an empty cell, NULL only when the column is absent."""
    if not col:
        return "NULL::VARCHAR"
    return f"lower(strip_accents(coalesce(CAST({q(col)} AS VARCHAR), '')))"


def label_apprentissage(col: str) -> str:
    """SQL: the SIES label states an apprenticeship contract. « apprentissages à l'école primaire » is a subject and « apprentissage
    par problème » a way of teaching: neither is a contract (owner, 2026-12-27: their badge was wrong)."""
    return f"(coalesce({col}, '') ILIKE '%apprentissage%' AND NOT regexp_matches({col}, 'apprentissages\\b|apprentissage par ', 'i'))"


def attach_fiche(con: duckdb.DuckDBPyConnection) -> None:
    """Resolve the live fiche URL: cartographie > lien_form_psup > canonical g_ta_cod template."""
    tmpl = FICHE_TEMPLATE.replace("{cod}", "' || fy.cod_aff_form || '")
    con.execute(f"""
    CREATE OR REPLACE TABLE core.formation_year AS
    SELECT fy.* EXCLUDE (lat, lon),
      coalesce(fy.lat, c.lat) AS lat, coalesce(fy.lon, c.lon) AS lon,
      -- offer attributes describe the formation as currently listed (cartographie session), not a past
      -- campaign; apprenticeship falls back on the SIES label, which states it ("... en apprentissage")
      c.carto_session,
      CASE WHEN {label_apprentissage('fy.lib_for_voe_ins')} THEN true ELSE c.apprentissage END AS apprentissage,
      c.internat, c.distance, c.amenag_sport, c.amenag_art,
      coalesce(c.fiche_url, fy.lien_form_psup, '{tmpl}') AS fiche_url,
      CASE WHEN c.fiche_url IS NOT NULL THEN 'cartographie'
           WHEN fy.lien_form_psup IS NOT NULL THEN 'lien_form_psup' ELSE 'template' END AS fiche_url_source
    FROM core.formation_year fy LEFT JOIN core.cartographie c USING (cod_aff_form)
    """)
