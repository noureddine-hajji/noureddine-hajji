"""Étudier là-bas : what a year of study costs, on site and for the formation (sprint V1, owner 2026-11-15).

Owner's request: the monthly cost on site (housing, food, transport and every other running cost) and the annual cost of
the formation. His choices (2026-11-15): a monthly TOTAL as a range, line by line with each line's source and whether it is
local or national, labelled "estimation"; the rent of a 20 m² studio.

Sources and rules:
  * Rent (LOCAL): "Carte des loyers" 2025 (Ministère de la Transition écologique), 1-2 room flats, asking rent per m²
    CHARGES INCLUDED, per commune, with its published prediction interval. Rent = STUDIO_M2 x the interval's bounds (the
    central value said beside). Linked by the formation's town and department (folded names); a commune predicted from its
    zone ("maille", few listings of its own) is flagged. No town match = no rent and no total, never a neighbour's.
  * Crous residences (LOCAL): the Crous register (SIES portal), within RAYON_CROUS_KM of the formation, nearest first; the
    rent only when the residence's own text prints amounts in euros (as written, with the Crous' date when printed); a
    residence whose text says it is closed is left out. The Crous restaurants within RAYON_RESTO_KM are counted.
  * Everything else (NATIONAL): the Observatoire national de la vie étudiante, survey "Conditions de vie des étudiants
    2023" (brochure "Repères", p. 27): monthly means per item, among the students concerned. They are not this town's
    prices: the page says so. Fixed rule: POSTES_COURANTS enter both bounds of the total; POSTES_SELON (housing costs
    beyond the rent, health insurance, study costs, leisure) only the upper bound. The rent and child care items of the
    survey are never used (the local rent replaces the first; the second concerns 1 % of students).
  * The meal at the university restaurant (Crous): REPAS_RU, the national price, said with its date.
  * Formation (ANNUAL): the tuition fees VERBATIM from the formation's live Parcoursup fiche (data/fiches/frais.csv); an
    amount is read only when the text is a plain sum of euro amounts ("178 euros + 800 euros de frais spécifiques" = 978;
    "Aucun frais" = 0); anything else ("Identique au candidat non boursier, mais remboursement...", an amount mixed with the
    CVEC) shows the text only. The CVEC (CVEC) is national: its amount for the year, said when the fiche prints the CVEC
    paragraph.
  * The year: 10 months on site (an academic year) x the monthly bounds + the tuition read + the CVEC. Only when every part
    is known; always "estimation".
  * Never a budget to plan for a given family, never a promise: ranges, sources and dates; grants and housing aid lower
    the bill (links, not computed).
"""
from __future__ import annotations

from . import tables as TB

import csv
import math
import re
from pathlib import Path

from .reconnaissance import fold

SOURCES_DIR = Path(__file__).resolve().parents[1] / "data" / "sources"
OVE_CSV = SOURCES_DIR / "ove_cdv2023_depenses.csv"
FICHES = Path(__file__).resolve().parents[1] / "data" / "fiches"

STUDIO_M2 = 20
RAYON_CROUS_KM = 10
RAYON_RESTO_KM = 2
KM_PAR_DEGRE = 111.0             # a little under a degree of latitude (111.19 km): only places surely too far are left out
MOIS_PAR_AN = 10
POSTES_COURANTS = ("Frais de vie quotidienne", "Frais de transport", "Frais de restauration universitaire",
                   "Communication (Internet, téléphone, etc.)")
POSTES_SELON = ("Frais liés au logement", "Mutuelle", "Frais liés aux études (hors frais d'inscription)",
                "Frais liés aux activités sociales et de loisirs")
NOMS = {"Frais de vie quotidienne": "Courses et vie quotidienne", "Frais de transport": "Transports",
        "Frais de restauration universitaire": "Repas au restaurant universitaire",
        "Communication (Internet, téléphone, etc.)": "Téléphone et internet",
        "Frais liés au logement": "Énergie, assurance et autres frais du logement", "Mutuelle": "Mutuelle santé",
        "Frais liés aux études (hors frais d'inscription)": "Fournitures et matériel d'études",
        "Frais liés aux activités sociales et de loisirs": "Sorties et loisirs"}
REPAS_RU = {"prix": 1.0, "depuis": "4 mai 2026", "texte": "Repas au restaurant universitaire du Crous : 1 € pour tous les étudiants depuis le 4 mai 2026.",
            "url": "https://www.etudiant.gouv.fr/fr/comment-beneficier-du-repas-crous-1-eu-3123"}   # sprint F: the old page is gone (404); red team checks it against the official page
CVEC = {"montant": 105, "annee": "2026-2027", "url": "https://cvec.etudiant.gouv.fr/",
        "texte": "La CVEC (contribution vie étudiante et de campus) : 105 € en 2026-2027, une fois par an ; les boursiers en sont exonérés."}
OVE = {"titre": "Observatoire national de la vie étudiante, enquête Conditions de vie des étudiants 2023 (Repères, p. 27)",
       "url": "https://www.ove-national.education.fr/enquete/enquete-conditions-de-vie-des-etudiants-2023/"}
LOYERS = {"titre": "Carte des loyers 2025, appartements d'une ou deux pièces, charges comprises (Ministère de la Transition écologique)",
          "url": "https://www.data.gouv.fr/datasets/carte-des-loyers-indicateurs-de-loyers-dannonce-par-commune-en-2025"}
NOMBRE = r"(\d{1,3}(?:[\s \xa0.]\d{3})+|\d+)(?:[,.](\d{1,2}))?"
EURO = NOMBRE + r"\s*(?:€|euros?\b)"


def _num(x) -> float | None:
    try:
        return float(str(x).replace(",", ".").replace(" ", ""))
    except (TypeError, ValueError):
        return None


def montant_annuel(texte: str | None) -> int | None:
    """The yearly amount a fee line states when it is a PLAIN sum of euro amounts, else None (the text is shown alone).
    "Aucun frais" / "Gratuit" / "0" = 0. The year in "(Montant pour 2025/2026)" and a trailing "par an" are not amounts;
    a text naming the CVEC is never summed (the CVEC is shown apart)."""
    t = re.sub(r"\s+", " ", (texte or "")).strip()
    if not t:
        return None
    f = fold(t)
    if re.fullmatch(r"(aucun frais|gratuit|gratuite|0|0 ?(€|euros?))[ .]*(\(montant pour 20\d\d/20\d\d\))?\.?", f) \
            or re.fullmatch(r"aucun frais (?:les )?frais (?:sont )?a la charge de l employeur\.?", f):
        return 0
    if "cvec" in f:
        return None
    t2 = re.sub(r"\(montant pour 20\d\d/20\d\d\)", "", t, flags=re.I)
    # "par an", "/an" (glued to the euro sign: no word boundary before the slash), "pour l'année" and its school year
    t2 = re.sub(r"\bpar an(?:née)?\b|\bannuels?\b|/ ?an\b|\bpour l[’']année(?: 20\d\d ?[-/] ?20\d\d)?", "", t2, flags=re.I).strip(" .")
    # "1 415 € - Possibilité de régler en plusieurs fois sans frais": a comment without any figure after a dash
    m = re.fullmatch(r"(.*?\d.*?)\s+-\s+([^\d+]*)", t2)
    if m:
        t2 = m.group(1).strip(" .")
    # a bare number ("777") on a line headed "Par année" is an amount in euros (the fiche's note: "sauf indication
    # contraire les sommes indiquées sont en euros")
    if re.fullmatch(r"\d{1,3}(?:[\s \xa0.]\d{3})*|\d+", t2):
        return int(re.sub(r"\D", "", t2))
    terms = re.split(r"\s*\+\s*", t2)
    cents = 0
    for term in terms:
        m = re.fullmatch(EURO + r"(?:\s+de frais [a-zéèêàç ]+)?", term.strip(" ."), flags=re.I)
        if not m:
            return None
        # "2329,79 €" is 2,329.79 euros (never 2,329 nor 232,979): the cents are kept, the sum rounded to the euro, half up
        cents += int(re.sub(r"\D", "", m.group(1))) * 100 + int((m.group(2) or "0").ljust(2, "0"))
    return (cents + 50) // 100


# audit PR 7 (2026-11-25): "175 € (Droits de scolarité) + 103 € (CVEC)" printed a dash in the fee tile. ONE closed shape is
# read: two terms joined by "+" or a comma, each ONE euro amount with at most one label, one label naming the CVEC and the
# other a tuition label (or none); tariff-year notes are dropped. Any other wording stays the text alone.
_FRAIS_MOT = r"(?:(?:droits?|frais)[ -]+(?:d[e'] ?)?(?:inscription|scolarite)(?: universitaire)?|inscription)"
_CVEC_MOT = r"(?:cvec|contribution (?:de )?vie etudiante(?: et de campus)?(?: \(cvec\))?)"
_LAB = rf"(?:{_FRAIS_MOT}|{_CVEC_MOT})"
_TERME = re.compile(rf"(?:({_LAB})\s*[-:]?\s*)?{EURO}(?:\s*(?:de\s+)?(?:\(\s*({_LAB})\s*\)|({_LAB})))?", re.I)


def _plain(t: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFD", t.replace("’", "'"))
    return re.sub(r"\s+", " ", "".join(ch for ch in t if not unicodedata.combining(ch))).strip().lower()


def montant_hors_cvec(texte: str | None) -> int | None:
    """The tuition a fee line prints BESIDE the CVEC, in the one closed shape above, else None. The CVEC itself is never
    taken from the fiche (the official amount of the year is used, shown apart)."""
    t = _plain(texte or "")
    if "cvec" not in t and "contribution vie" not in t:
        return None
    t = re.sub(r"\(montant pour 20\d\d/20\d\d\)", "", t)
    t = re.sub(r"\((?:tarifs?|montant)[^()]*\)|\btarifs? (?:rentree )?20\d\d(?: ?[-/] ?20\d\d)?\b", "", t).strip(" .")
    terms = re.split(r"\s*\+\s*|,\s+", t)
    if len(terms) != 2:
        return None
    fee, cvec = None, 0
    for term in terms:
        m = _TERME.fullmatch(term.strip(" ."))
        if not m:
            return None
        labs = [x for x in (m.group(1), m.group(4), m.group(5)) if x]
        if len(labs) > 1:
            return None
        if labs and re.fullmatch(_CVEC_MOT, labs[0]):
            cvec += 1
            continue
        fee = int(re.sub(r"\D", "", m.group(2))) * 100 + int((m.group(3) or "0").ljust(2, "0"))
    if cvec != 1 or fee is None:
        return None
    return (fee + 50) // 100


def _fees(src: Path) -> dict:
    """{code: {"titre", "lignes": [(rubrique, texte)], "cvec": bool}} from the harvest (texts by id)."""
    from .grilles import read_texts
    rows = list(csv.DictReader(open(src / "frais.csv", encoding="utf-8"))) if (src / "frais.csv").exists() else []
    texts = read_texts(src / "textes.csv.gz") if rows else {}
    out: dict = {}
    for r in sorted(rows, key=lambda r: (r["cod_aff_form"], int(r["rang"] or 0))):
        d = out.setdefault(r["cod_aff_form"], {"titre": r["titre"], "lignes": [], "cvec": False})
        if "CVEC" in r["rubrique"] or "Contribution Vie Etudiante" in r["rubrique"]:
            d["cvec"] = True
            continue
        d["lignes"].append((r["rubrique"], texts.get(r["texte_id"]) or ""))
    return out


def _postes(path: Path = OVE_CSV) -> list[dict]:
    if not path.exists():
        return []
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    return [{"poste": r["poste"], "montant": int(r["montant"]), "part": int(r["part_concernes"])} for r in rows]


def _write_communes(con, rows: list, textes: Path | None) -> None:
    """The communes as ONE compressed JSON value, in the file beside the warehouse (like the report texts and the grids):
    in the warehouse they pushed it over its 95 MB budget (2026-11-15). Tests without that file keep it in core."""
    import json
    import zlib
    payload = sorted(([nom, dep, round(la, 3), round(lo, 3)] for _c, nom, dep, la, lo in rows), key=lambda x: (x[0], x[1]))
    blob = zlib.compress(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)

    def write(c, prefix):
        c.execute(f"CREATE OR REPLACE TABLE {prefix}vie_communes (n INTEGER, data BLOB)")
        c.execute(f"INSERT INTO {prefix}vie_communes VALUES (?, ?)", [len(payload), blob])

    if textes is None or not Path(textes).exists():
        write(con, "core.")
        return
    import duckdb
    tc = duckdb.connect(str(textes))
    try:
        write(tc, "")
        tc.execute("CHECKPOINT")
    finally:
        tc.close()


def build(con, raw_dir: Path, fiches: Path | None = FICHES, ove: Path = OVE_CSV, textes: Path | None = None) -> dict:
    """core.vie_loyer (commune rents), core.vie_crous (residences), core.vie_resto (restaurants), core.vie_poste (national
    items), core.vie_frais (fee lines per formation, verbatim, with the amount read). Returns counts for the audit."""
    from . import rapports as RP
    con.execute("CREATE SCHEMA IF NOT EXISTS core")
    con.execute("""CREATE OR REPLACE TABLE core.vie_loyer (insee VARCHAR, commune VARCHAR, dep VARCHAR, cle VARCHAR, m2 DOUBLE,
        bas DOUBLE, haut DOUBLE, maille BOOLEAN, nbobs INTEGER)""")
    con.execute("""CREATE OR REPLACE TABLE core.vie_crous (nom VARCHAR, zone VARCHAR, lat DOUBLE, lon DOUBLE, loyer_min DOUBLE,
        loyer_max DOUBLE, loyer_date VARCHAR, url VARCHAR, extrait VARCHAR)""")
    con.execute("CREATE OR REPLACE TABLE core.vie_resto (nom VARCHAR, lat DOUBLE, lon DOUBLE)")

    con.execute("CREATE OR REPLACE TABLE core.vie_poste (poste VARCHAR, montant INTEGER, part INTEGER, inclus VARCHAR)")
    con.execute("""CREATE OR REPLACE TABLE core.vie_frais (cod_aff_form VARCHAR, titre VARCHAR, rang INTEGER, rubrique VARCHAR,
        texte VARCHAR, montant INTEGER, cvec BOOLEAN)""")
    con.execute("CREATE SCHEMA IF NOT EXISTS meta")
    con.execute("CREATE OR REPLACE TABLE meta.vie_audit (dataset VARCHAR, colonnes VARCHAR, lignes INTEGER, gardees INTEGER, champs VARCHAR)")
    got = {"loyers": 0, "crous": 0, "resto": 0, "postes": 0, "frais": 0, "communes": 0}
    # sprint V2: the communes and their centre (API Géo), for the distance the browser computes from the student's town
    p = raw_dir / "communes_geo.parquet"
    if p.exists():
        cols = {c for (c,) in con.execute(f"SELECT name FROM parquet_schema('{p}')").fetchall()}
        if {"nom", "code", "codeDepartement", "centre_lat", "centre_lon"} <= cols:
            rows = []
            for code, nom, dep, la, lo in con.execute(f"""SELECT code, nom, "codeDepartement", centre_lat, centre_lon
                    FROM read_parquet('{p}')""").fetchall():
                la, lo = _num(la), _num(lo)
                if nom and la is not None and lo is not None and -90 <= la <= 90 and -180 <= lo <= 180:
                    rows.append((code, nom.strip(), (dep or "").strip(), la, lo))
            if rows:
                _write_communes(con, rows, textes)
            got["communes"] = len(rows)
    # rents
    p = raw_dir / "loyers_app12_2025.parquet"
    if p.exists():
        cols = [c for (c,) in con.execute(f"SELECT name FROM parquet_schema('{p}')").fetchall()]
        need = {"INSEE_C", "LIBGEO", "DEP", "loypredm2", "lwr.IPm2", "upr.IPm2", "TYPPRED"}
        if need <= set(cols):
            rows = con.execute(f"""SELECT "INSEE_C", "LIBGEO", "DEP", "loypredm2", "lwr.IPm2", "upr.IPm2", "TYPPRED",
                {'"nbobs_com"' if 'nbobs_com' in cols else 'NULL'} FROM read_parquet('{p}')""").fetchall()
            out = []
            for insee, lib, dep, m2, lo, hi, typ, nb in rows:
                m2, lo, hi = _num(m2), _num(lo), _num(hi)
                if not lib or m2 is None or lo is None or hi is None or not (lo <= m2 <= hi):
                    continue
                dep = str(dep or "").strip()
                out.append((insee, lib, dep, f"{fold(lib)}|{dep}", m2, lo, hi, (typ or "").strip().lower() != "commune",
                            int(_num(nb)) if _num(nb) is not None else None))
            RP._insert(con, "INSERT INTO core.vie_loyer VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", out)
            got["loyers"] = len(out)
    # Crous residences and restaurants
    for key, table in (("crous_logement", "vie_crous"), ("crous_restauration", "vie_resto")):
        p = raw_dir / f"{key}.parquet"
        if not p.exists():
            continue
        df = con.execute(f"SELECT * FROM read_parquet('{p}')").df()
        cols = {fold(c).replace(" ", "_"): c for c in df.columns}

        def pick(*names, contains: tuple = ()):
            """An exact field name first, else the first field whose name contains one of `contains` (the portal's
            parquet export names its fields itself: checked on the real file through meta.vie_audit)."""
            hit = next((cols[n] for n in names if n in cols), None)
            return hit or next((c for k, c in cols.items() for w in contains if w in k), None)
        c_nom = pick("title", "nom", "name", contains=("title", "nom"))
        c_geo = pick("geolocalisation", "geocalisation", "geo_point", "geo_point_2d", "geo", "localisation",
                     contains=("geo", "locali", "coord"))
        c_txt = [c for c in (pick("infos", "adresse"), pick("short_desc", "description"), pick("zone")) if c]
        c_url = pick("bookingurl", "booking_url", "interneturl", "internet_url")
        rows = []
        for _i, r in df.iterrows():
            lat, lon = _latlon(r[c_geo]) if c_geo else (None, None)
            if lat is None or not c_nom:
                continue
            if table == "vie_resto":
                rows.append((str(r[c_nom]).strip(), lat, lon))
                continue
            text = " ".join(str(r[c]) for c in c_txt if r[c] is not None)
            if re.search(r"fermeture definitive|ferme definitivement|definitivement ferme", fold(text)):
                continue
            amounts, extrait = crous_loyers(text)
            d = re.search(r"\bau (\d{2}/\d{2}/\d{2,4})", text)
            zone = str(r[pick("zone")]).strip() if pick("zone") else None
            url = str(r[c_url]).strip() if c_url and r[c_url] is not None else ""
            rows.append((str(r[c_nom]).strip(), zone, lat, lon, min(amounts) if amounts else None,
                         max(amounts) if amounts else None, d.group(1) if (d and amounts) else None,
                         url if url.startswith("https://") else None, extrait))
        if rows:
            ph = ", ".join("?" * len(rows[0]))
            RP._insert(con, f"INSERT INTO core.{table} VALUES ({ph})", rows)
        got["crous" if table == "vie_crous" else "resto"] = len(rows)
        ex = next((repr(v)[:120] for v in (df[c_geo] if c_geo else []) if v is not None), None)
        con.execute("INSERT INTO meta.vie_audit VALUES (?, ?, ?, ?, ?)",
                    [key, " | ".join(map(str, df.columns))[:2000], len(df), len(rows), f"nom={c_nom} geo={c_geo} exemple={ex}"])
    # national items
    for x in _postes(ove):
        inclus = "toujours" if x["poste"] in POSTES_COURANTS else "selon" if x["poste"] in POSTES_SELON else None
        if inclus:
            con.execute("INSERT INTO core.vie_poste VALUES (?, ?, ?, ?)", [x["poste"], x["montant"], x["part"], inclus])
            got["postes"] += 1
    # tuition fees, verbatim
    if fiches is not None:
        fees = _fees(fiches)
        rows = []
        for cod, d in fees.items():
            if not d["lignes"]:
                rows.append((cod, d["titre"], 0, None, None, None, d["cvec"]))
            amounts = []
            for rub, txt in d["lignes"]:
                a = montant_annuel(txt) if rub.strip().lower() == "par année" else None
                b = montant_hors_cvec(txt) if a is None and rub.strip().lower() == "par année" else None
                amounts.append(a if a is not None else b)
                d["cvec"] = d["cvec"] or b is not None     # the fiche prints the CVEC in that line: it is counted
            for i, ((rub, txt), amount) in enumerate(zip(d["lignes"], amounts)):
                rows.append((cod, d["titre"], i + 1, rub, txt, amount, d["cvec"]))
        if rows:
            RP._insert(con, "INSERT INTO core.vie_frais VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        got["frais"] = len(fees)
    return got


LOYER_MOTS = r"loyer|redevance|chambre|studio|\bt ?[1-5]\b|\bt1 ?bis\b|logement|appartement|colocation|\bm2\b|\bm²|studette|duplex"
# "hors ALS / APL" qualifies a rent (housing aid not deducted): it never excludes a segment
HORS_LOYER = r"depot|caution|garantie|avance|frais de dossier|frais d inscription|cvec|parking|garage|laverie|repas|ticket|internet|forfait"


def crous_loyers(text: str) -> tuple[list[float], str | None]:
    """The rents a residence's text prints: euro amounts (80 to 1,500 €) found only in a segment (a line or a sentence) that
    speaks of a rent or a room AND not of a deposit, a guarantee, fees, parking, laundry or meals (a 100 € deposit
    is not a rent). Returns the amounts and the first such segment (kept for the audit)."""
    out, extrait = [], None
    for seg in re.split(r"[\n;]|(?<=[.!?])\s+(?=[A-ZÉÈ(])", text or ""):
        f = fold(seg)
        if not re.search(LOYER_MOTS, f) or re.search(HORS_LOYER, f):
            continue
        amount = lambda m: _num(m.group(1).replace(" ", "").replace("\u202f", "").replace("\xa0", "").replace(".", "")  # noqa: E731
                                + ("." + m.group(2) if m.group(2) else ""))
        # an amount glued to a letter ("= T1468,86 €" is "T1" then "468,86 €") is not read
        found = [(m.start(), amount(m)) for m in re.finditer(r"(?<![\w,.])" + EURO, seg, flags=re.I)]
        # a range sharing one euro sign ("351,57 à 404,24 €", "404,54 - 509,94 euros"): its lower end too (Codex)
        found += [(m.start(), amount(m)) for m in re.finditer(r"(?<![\w,.])" + NOMBRE + r"(?=\s*(?:à|a|-|–|—)\s*" + EURO + ")",
                                                               seg, flags=re.I)]
        vals = [a for _i, a in sorted(found) if a is not None and 80 <= a <= 1500]
        if vals:
            out += vals
            extrait = extrait or re.sub(r"\s+", " ", seg).strip()[:200]
    return out, extrait


def _latlon(v) -> tuple[float | None, float | None]:
    """A geo point as the portals export it: "lat, lon" text, a [lat, lon] list or a {lat, lon} dict."""
    if v is None:
        return None, None
    if isinstance(v, (bytes, bytearray, memoryview)):
        # the SIES portal's parquet export writes geo points as WKB: byte order, type 1 (point), then x = lon, y = lat
        import struct
        b = bytes(v)
        if len(b) >= 21 and b[0] in (0, 1):
            e = "<" if b[0] == 1 else ">"
            if struct.unpack(e + "I", b[1:5])[0] == 1:
                lon, lat = struct.unpack(e + "dd", b[5:21])
                return (lat, lon) if -90 <= lat <= 90 and -180 <= lon <= 180 else (None, None)
        return None, None
    m = re.match(r"\s*POINT\s*\(\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*\)", str(v), re.I)
    if m:                                                                   # WKT: lon then lat
        return float(m.group(2)), float(m.group(1))
    if isinstance(v, dict):
        return _num(v.get("lat")), _num(v.get("lon"))
    if not isinstance(v, (str, bytes)) and hasattr(v, "__len__") and len(v) == 2:     # a list, tuple or numpy array
        return _num(v[0]), _num(v[1])
    m = re.match(r"\s*\[?\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)", str(v))
    return (float(m.group(1)), float(m.group(2))) if m else (None, None)


def km(lat1, lon1, lat2, lon2) -> float:
    r = math.radians
    a = math.sin(r(lat2 - lat1) / 2) ** 2 + math.cos(r(lat1)) * math.cos(r(lat2)) * math.sin(r(lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))


def _has(con, table: str) -> bool:
    return TB.has(con, "core", table)


def _arrondi(x: float, pas: int = 10) -> int:
    return int(round(x / pas) * pas)


def frais_de(con, cod: str) -> dict | None:
    """The fee lines the fiche of one formation prints, verbatim, with the year's amount when it is a plain sum; None = not read."""
    fr = con.execute("""SELECT titre, rang, rubrique, texte, montant, cvec FROM core.vie_frais WHERE cod_aff_form = ?
        ORDER BY rang""", [cod]).fetchall() if _has(con, "vie_frais") else []
    if not fr:
        return None
    lignes = [{"rubrique": r, "texte": t} for _ti, rg, r, t, _m, _c in fr if rg]
    par_an = next((m for _ti, rg, r, _t, m, _c in fr if (r or "").strip().lower() == "par année"), None)
    return {"titre": fr[0][0], "lignes": lignes, "montant": par_an, "cvec": bool(fr[0][5])}


def seuls(con, cod: str) -> dict | None:
    """The cost card of a formation new on the newest map (January 2027, sprint 1): its fees only. No campaign has published it yet, so
    the ministry's file gives no place to compute a rent or a year's total from. None when its fiche's fees are not read."""
    f = frais_de(con, cod)
    return {"seuls": True, "frais": f, "cvec": CVEC} if f and f["lignes"] else None


def for_formation(con, cod: str) -> dict | None:
    """The cost card of one formation (latest campaign's place). None when nothing is known."""
    if not _has(con, "vie_loyer"):
        return None
    f = con.execute("""SELECT ville_etab, dep, lat, lon FROM core.formation_year WHERE cod_aff_form = ?
        ORDER BY session DESC LIMIT 1""", [cod]).fetchone()
    if not f:
        return None
    ville, dep, lat, lon = f
    lat, lon = (float(lat), float(lon)) if lat is not None and lon is not None else (None, None)
    # audit 7 round 2 (Léa): the SAME point as the list rows (formation_year's own 5 decimals): rounded to 4, a formation 3.5 km
    # away read 3 km on its page and 4 km in Mes vœux
    out = {"commune": ville, "lat": None if lat is None else round(lat, 5), "lon": None if lon is None else round(lon, 5),
           "loyer": None, "crous": [], "crous_n": 0, "resto_n": None, "postes": [], "mensuel": None,
           "frais": None, "annuel": None, "crous_loyers": None, "studio_m2": STUDIO_M2, "mois": MOIS_PAR_AN, "repas_ru": REPAS_RU, "cvec": CVEC,
           "sources": {"loyers": LOYERS, "ove": OVE}}
    nom = re.sub(r"\s+", " ", ville or "")
    key = f"{fold(nom)}|{str(dep or '').strip()}"
    lo = con.execute("SELECT commune, m2, bas, haut, maille, nbobs FROM core.vie_loyer WHERE cle = ? LIMIT 1", [key]).fetchone()
    if lo:
        com, m2, bas, haut, maille, nb = lo
        out["loyer"] = {"commune": com, "m2": round(m2, 1), "bas_m2": round(bas, 1), "haut_m2": round(haut, 1),
                        "min": _arrondi(bas * STUDIO_M2), "max": _arrondi(haut * STUDIO_M2), "central": _arrondi(m2 * STUDIO_M2),
                        "maille": bool(maille), "nbobs": nb}
    if lat is not None and lon is not None:
        res = []
        for nom, zone, la, lo2, lmin, lmax, ldate, url in con.execute(
                """SELECT nom, zone, lat, lon, loyer_min, loyer_max, loyer_date, url FROM core.vie_crous
                WHERE abs(lat - ?) <= ?""", [lat, RAYON_CROUS_KM / KM_PAR_DEGRE]).fetchall():
            d = km(lat, lon, la, lo2)
            if d <= RAYON_CROUS_KM:
                res.append({"nom": nom, "zone": zone, "km": round(d, 1), "loyer_min": lmin, "loyer_max": lmax,
                            "loyer_date": ldate, "url": url})                   # https only, kept so at build
        res.sort(key=lambda x: (x["km"], x["nom"]))
        out["crous"], out["crous_n"] = res[:5], len(res)
        priced = [x for x in res if x["loyer_min"] is not None]
        if priced:                                     # every residence of the radius, not only the five listed
            out["crous_loyers"] = {"min": min(x["loyer_min"] for x in priced), "max": max(x["loyer_max"] for x in priced),
                                   "n": len(priced)}
        if _has(con, "vie_resto"):
            out["resto_n"] = sum(1 for _n, la, lo2 in con.execute("SELECT * FROM core.vie_resto WHERE abs(lat - ?) <= ?",
                                                                       [lat, RAYON_RESTO_KM / KM_PAR_DEGRE]).fetchall()
                                 if km(lat, lon, la, lo2) <= RAYON_RESTO_KM)
    postes = con.execute("SELECT poste, montant, part, inclus FROM core.vie_poste").fetchall()
    order = {p: i for i, p in enumerate(POSTES_COURANTS + POSTES_SELON)}
    out["postes"] = sorted(({"poste": NOMS.get(p, p), "source_poste": p, "montant": m, "part": pa, "inclus": inc}
                            for p, m, pa, inc in postes), key=lambda x: order.get(x["source_poste"], 99))
    toujours = sum(x["montant"] for x in out["postes"] if x["inclus"] == "toujours")
    selon = sum(x["montant"] for x in out["postes"] if x["inclus"] == "selon")
    complete = {x["source_poste"] for x in out["postes"]} == set(POSTES_COURANTS + POSTES_SELON)
    if out["loyer"] and complete:
        out["mensuel"] = {"min": _arrondi(out["loyer"]["min"] + toujours), "max": _arrondi(out["loyer"]["max"] + toujours + selon),
                          "courants": toujours, "selon": selon}
    out["frais"] = frais_de(con, cod)
    if out["mensuel"] and out["frais"] and out["frais"]["montant"] is not None:
        cv = CVEC["montant"] if out["frais"]["cvec"] else 0
        out["annuel"] = {"min": _arrondi(MOIS_PAR_AN * out["mensuel"]["min"] + out["frais"]["montant"] + cv),
                         "max": _arrondi(MOIS_PAR_AN * out["mensuel"]["max"] + out["frais"]["montant"] + cv),
                         "frais": out["frais"]["montant"], "cvec": cv}
    if not (out["loyer"] or out["crous"] or out["frais"] or out["postes"]):
        return None
    return out


def communes(con) -> list:
    """Every commune as [name, department, lat, lon] (3 decimals, ~100 m), sorted by name: the town box of the cost card
    searches it in the browser and computes the distance there. No parameter: the student's town is never sent. Read from the
    warehouse (tests) or from the file beside it."""
    import json
    import zlib
    if _has(con, "vie_communes"):
        r = con.execute("SELECT data FROM core.vie_communes LIMIT 1").fetchone()
    else:
        from . import rapports as RP
        db = con.execute("SELECT path FROM duckdb_databases() WHERE database_name = current_database()").fetchone()
        f = RP.textes_path(Path(db[0])) if db and db[0] else None
        if f is None or not f.exists():
            return []
        c = RP._texts_con(str(f), f.stat().st_mtime_ns).cursor()
        if not c.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = 'vie_communes'").fetchone()[0]:
            return []
        r = c.execute("SELECT data FROM vie_communes LIMIT 1").fetchone()
    if not r or r[0] is None:
        return []
    return json.loads(zlib.decompress(bytes(r[0])).decode("utf-8"))


def compact(con) -> dict:
    """{code: [tuition read or null, monthly min, monthly max]} for the lists (comparator, map card): no parameter."""
    out: dict = {}
    if not _has(con, "vie_frais"):
        return out
    for cod, m in con.execute("""SELECT cod_aff_form, any_value(montant) FILTER (WHERE lower(trim(rubrique)) = 'par année')
            FROM core.vie_frais GROUP BY cod_aff_form""").fetchall():
        out[cod] = m
    return out


# Sprint A1 (audit of 2026-12-05): a formation of a public or under-contract establishment may ask thousands of euros a year
# (a consular school at 7,800 EUR, an IEP, a boarding lycée) and carried no flag, while « privé payant » follows the contract
# only (planb.paid, unchanged: it hides and orders; this flag never does). The lists now SAY what the fiche prints on its
# « Par année » line: the amount when the line is a plain sum (montant_annuel) of at least FRAIS_SEUIL euros; when the line is
# not a plain sum but cites an amount of at least FRAIS_SEUIL euros, only that there are fees TO READ, never a figure (the
# largest amount of such a line may be a four-year total or an income bracket: checked on real data). The national fees of a
# public licence, master or engineering degree stay under the threshold, the fee of students from outside the EU is not read
# (montants_cites). A fee written per month is not multiplied: no badge does not mean « under the threshold ». Never a total,
# never a judgement.
FRAIS_SEUIL = 1000
_EUROS = re.compile(r"(?<![\d.,])(\d{1,3}(?:[ \u00a0\u202f.]\d{3})+|\d+)(?:[.,]\d{1,2})?\s*(?:€|euros?\b)", re.I)
_SIGNAL: dict = {}


# An amount the line gives for students from outside the European Union only (the differentiated fee, 2,895 EUR in 2025) is
# not the fee of the site's readers: 36 public formations at the national fee carried « frais à lire » for it (red team of A1).
_HORS_UE = re.compile(r"hors\s+(?:de\s+l['’]\s*|(?:de\s+la\s+)?zone\s+)?(?:ue\b|u\.e|union|europ|cee\b|eee\b|communaut)|extra[\s-]*communautaire|extra[\s-]*europ"
                      r"|non[\s-]+(?:europ|communautaire|ressortissants?\b)|(?:[ée]tudiants?|[ée]l[èe]ves?|candidats?)\s+(?:internationa(?:l|ux)|[ée]trangers?)\b", re.I)
# « 178 € pour les étudiants de l'UE […]. Pour les autres, 2 909 € » (55565): « les autres » are those students only when the amount just
# before was given « pour les étudiants de l'UE », without an income or grant condition (« les autres » could then be EU students)
_AUTRES = re.compile(r"\bpour\s+les\s+autres\b", re.I)
_POUR_UE = re.compile(r"\bpour\s+les\s+(?:(?:[ée]tudiants?|[ée]l[èe]ves?|candidats?)\s+)?(?:ressortissants?\s+)?(?:de\s+l['’]\s*)?"
                      r"(?:ue\b|union\s+europ|eee\b|espace\s+[ée]conomique)(?!.*(?:bours|revenu|quotient|financ|altern|apprenti))", re.I | re.S)
_CLAUSE = re.compile(r"[.;\n(]| - | / ")
# « 2 895 € (étudiants hors UE) et 770 euros » (23250): a parenthesis opened right after an amount and closed before the next one is about the first
_ENTRE = re.compile(r"\s*\([^()]*\)")
# « + 105 € CVEC […] candidats étrangers Hors UE (2902€) » (23072): the CVEC is the same for every student, such words are never about it
_CVEC_APRES = re.compile(r"\s*(?:de\s+(?:la\s+)?)?\(?\s*CVEC\b", re.I)
FRAIS_TEXTE_MAX = 2000
# Owner's list of 2026-12-13 (left open by the A1 red team): an amount the line says someone else pays (« pris en charge par la
# région / le Conseil régional / les OPCO / l'État », « couverts par »), the fee of students NOT eligible to the Region's
# funding, an allowance the student receives (« allocation … (1 200 €) ») and a one-off application fee (« frais de dossier »)
# are not a year's fee of the reader: never « frais à lire » on them, and a plain sum passing FRAIS_SEUIL only with its
# application fee is not flagged. The owner kept the badge for the non-eligible fee (an adult returning to studies may pay it):
# signal lists those formations apart (`non_eligibles`) and the page says whom the fee concerns. Fixed rules on the line's own
# words, read in the amount's own clause:
_COUVERT = re.compile(r"pris(?:es)?\s+en\s+charge[^+;.\d]{0,60}?(?:r[ée]gion|r[ée]gional|opco|[ée]tat\b)|couverts?\s+par", re.I)
_NON_ELIGIBLE = re.compile(r"non[\s-]+[ée]ligibles?[^+;.\d]{0,60}?r[ée]gion", re.I)
_ALLOCATION = re.compile(r"\ballocation\b", re.I)
_DOSSIER = re.compile(r"\bdossier\b", re.I)              # after the amount: « 120 € de frais de dossier »
_DOSSIER_AVANT = re.compile(r"\bdossier\b[^:\d]{0,30}:\s*$", re.I)   # before it: « Frais de dossier : 55 € », never « dossier et 1625 € »
_AVANT_SEP = re.compile(r"[.;\n]| - | / ")             # the clause an amount's PRECEDING words belong to
_AVANT_SEP_DOSSIER = re.compile(r"[.;,+(\n]| - | / ")
_APRES_SEP = re.compile(r"[+;.\n]| - | / ")             # the clause an amount's FOLLOWING words belong to
_APRES_SEP_DOSSIER = re.compile(r"[+;.,(\n]| - | / ")


def _clauses(t: str, ms: list, k: int, avant: re.Pattern, apres: re.Pattern) -> tuple[str, str]:
    """The words before amount k back to the previous amount or separator, and after it up to the next amount or separator."""
    before = t[ms[k - 1].end() if k else 0: ms[k].start()]
    after = t[ms[k].end(): ms[k + 1].start() if k + 1 < len(ms) else len(t)]
    cuts = list(avant.finditer(before))
    before = before[cuts[-1].end():] if cuts else before
    m = apres.search(after)
    return before, (after[:m.start()] if m else after)


def pas_frais_annuels(texte: str | None) -> list[tuple[int, str | None]]:
    """[(amount, reason)] of a fee line, in its order: reason « couvert », « non_eligible », « allocation » or « dossier »
    when the line's own words make that amount no year's fee of the reader (rules above), else None."""
    t = (texte or "")[:FRAIS_TEXTE_MAX]
    ms = [m for m in _EUROS.finditer(t) if len(re.sub(r"\D", "", m.group(1))) <= 9]
    out = []
    for k, m in enumerate(ms):
        before, after = _clauses(t, ms, k, _AVANT_SEP, _APRES_SEP)
        dbefore, dafter = _clauses(t, ms, k, _AVANT_SEP_DOSSIER, _APRES_SEP_DOSSIER)
        why = ("couvert" if _COUVERT.search(after) else "non_eligible" if _NON_ELIGIBLE.search(before)
               else "allocation" if _ALLOCATION.search(before) else "dossier" if _DOSSIER_AVANT.search(dbefore) or _DOSSIER.search(dafter) else None)
        out.append((int(re.sub(r"\D", "", m.group(1))), why))
    return out


def montants_cites(texte: str | None) -> list[tuple[int, bool]]:
    """[(amount, for students outside the EU only)] of a fee line, in its order. The words naming those students, read
    between two amounts, go with the amount BEFORE them (« 2 895 € pour les étudiants étrangers ») unless a new clause
    starts between that amount and the words (« . Candidats extracommunautaires : 2 850 € »): then with the amount after.
    Only the first FRAIS_TEXTE_MAX characters are read, amounts of at most 9 digits (third-party text)."""
    t = (texte or "")[:FRAIS_TEXTE_MAX]
    ms = [m for m in _EUROS.finditer(t) if len(re.sub(r"\D", "", m.group(1))) <= 9]
    hors = [False] * len(ms)
    for i in range(len(ms) + 1):
        gap = t[ms[i - 1].end() if i else 0: ms[i].start() if i < len(ms) else len(t)]
        for h in _HORS_UE.finditer(gap):
            p = _ENTRE.match(gap) if i else None
            after = i == 0 or (i < len(ms) and not (p and h.start() < p.end())
                               and (_CLAUSE.search(gap[:h.start()]) is not None or _CVEC_APRES.match(gap) is not None))
            j = i if after else i - 1
            if 0 <= j < len(ms):
                hors[j] = True
        for h in _AUTRES.finditer(gap):
            after = i > 0 and i < len(ms) and _CLAUSE.search(gap[:h.start()]) is not None
            ref = gap[:h.start()] if after else t[ms[i - 2].end(): ms[i - 1].start()] if i > 1 else ""     # the words of the amount before
            if _POUR_UE.search(ref):
                hors[i if after else i - 1] = True
    autre = [why is not None for _, why in pas_frais_annuels(t)]      # same amounts, same order (same pattern, same cut)
    return [(int(re.sub(r"\D", "", m.group(1))), hors[k] or autre[k]) for k, m in enumerate(ms)]


def plus_grand_montant(texte: str | None) -> int | None:
    """The largest euro amount a fee line cites for every student (digits right before « € » / « euros »; an amount given
    for students outside the EU only is left out), None when it cites none. Used only to know that the line cites a large
    amount: never shown."""
    amounts = [a for a, hors in montants_cites(texte) if not hors]
    return max(amounts) if amounts else None


# A fee the line writes without « € » (« 2200,00 », « Entre 2 500 et 11 700 selon les revenus », « 1559 EUR ») or in pounds
# (double degrees) is a fee all the same (red team of A1: 50 formations, a public one at 11,700, had no badge). A bare number
# counts when it is not a year (unless it opens the line), a school year, a date, an amount in francs, hours or a percentage. Only « to read »: no figure.
_NU = re.compile(r"(?<![\d.,/\-–])(\d{1,3}(?:[ \u00a0\u202f.]\d{3})+|\d{4,6})(?:[.,]\d{1,2})?"
                 r"(?![\d/\-–]|[.,]\d|\s*(?:CFP|XPF|FCFP|F\b|francs?|h\b|heures?|ans?\b|%|€|euros?))", re.I)


def montants_nus(texte: str | None) -> list[int]:
    """The numbers of a fee line written without a euro sign that read as amounts (see _NU), a lone year left out."""
    out = []
    for m in _NU.finditer((texte or "")[:FRAIS_TEXTE_MAX]):
        digits = re.sub(r"\D", "", m.group(1))
        # a year: four digits from 1900 to 2100, unless the line STARTS with them (« 1950 (inscription comprise) » is a fee)
        if len(digits) > 9 or (re.fullmatch(r"\d{4}", m.group(0)) and 1900 <= int(digits) <= 2100 and m.start() > 0):
            continue
        out.append(int(digits))
    return out


def frais_a_lire(texte: str | None) -> bool:
    """A « Par année » line that is not a plain sum cites a year's fee of at least FRAIS_SEUIL for every student: in euros
    (plus_grand_montant), as a bare number (montants_nus), or in pounds (no conversion: always to read)."""
    t = (texte or "")[:FRAIS_TEXTE_MAX]
    return ((plus_grand_montant(t) or 0) >= FRAIS_SEUIL or any(a >= FRAIS_SEUIL for a in montants_nus(t))
            or ("£" in t and any(a >= FRAIS_SEUIL for a in montants_nus(t.replace("£", " ").replace(",", " ")))))


def signal(con) -> dict:
    """{"seuil", "frais": {code: amount}}: formations of the latest campaign, and those new on the newest Parcoursup map (audit 13:
    303 of them printed no fee anywhere), outside the paid contracts, whose fiche prints
    on its « Par année » line a year's fee of at least FRAIS_SEUIL euros (the amount read), or, the line not being a plain
    sum, cites an amount of at least FRAIS_SEUIL euros (0: fees to read, no figure). No parameter; once per warehouse."""
    from . import carte, nouvelle, planb

    def build():
        out = {"seuil": FRAIS_SEUIL, "frais": {}, "non_eligibles": []}
        if not _has(con, "vie_frais"):
            return out
        last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        new = nouvelle.par_code(con)                                    # no line in the ministry's file yet: the map says their status
        for cod, contrat, texte, montant, vue in con.execute("""
                SELECT f.cod_aff_form, fy.contrat_etab, f.texte, f.montant, fy.cod_aff_form IS NOT NULL FROM core.vie_frais f
                LEFT JOIN core.formation_year fy ON fy.cod_aff_form = f.cod_aff_form AND fy.session = ?
                WHERE lower(trim(f.rubrique)) = 'par année' ORDER BY f.cod_aff_form, f.rang""", [last]).fetchall():
            if cod in out["frais"] or (contrat in planb.PAID_CONTRACTS if vue else cod not in new or new[cod]["payant"]):
                continue
            if montant is not None:
                dossier = sum(a for a, why in pas_frais_annuels(texte) if why == "dossier")
                if montant >= FRAIS_SEUIL and montant - dossier >= FRAIS_SEUIL:
                    out["frais"][cod] = int(montant)
            elif frais_a_lire(texte):
                out["frais"][cod] = 0
            elif any(a >= FRAIS_SEUIL and why == "non_eligible" for a, why in pas_frais_annuels(texte)):
                # owner, 2026-12-13: KEPT « à lire », and said whom it concerns (students the Region does not fund pay it)
                out["frais"][cod] = 0
                out["non_eligibles"].append(cod)
        out["non_eligibles"].sort()
        return out
    return carte.once(_SIGNAL, carte._fingerprint(con), build)


def frais_mot(sig: dict, cod: str) -> str:
    """The words of the page's fee badge (app.js fraisBadge) for the server's own lists; "" = nothing to say."""
    m = sig["frais"].get(cod)
    if m is None:
        return ""
    if m > 0:
        return f"frais : {m:,}".replace(",", "\u202f") + "\u00a0€ par an"
    return "frais à lire : selon le financement" if cod in sig["non_eligibles"] else "frais à lire sur la fiche"
