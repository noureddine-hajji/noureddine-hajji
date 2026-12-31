"""Red team of « Sources des données » on « Qualité des données » (30 December 2026): the online sources, the day we read each.

    python scripts/redteam_sources.py [--db data/suptracker.duckdb] [--real] [--browser]

SO1  every online source has its plain words, once: name, publisher, use, period, group; no developer word, no long sentence
SO2  links: https, or said to have none; a source the site quotes elsewhere (observee.BOUT_SOURCES) is in the register
SO3  the days read, on a small warehouse made here: the oldest file of a source, the failed readings left out, a site that stopped answering
SO4  a source without a date has none (never the day of the build), and a hostile manifest takes no other source with it
SO5  without a warehouse the list stands, without its dates; out of memory is an error, never a list without dates
SO6  periods read in the data, in words
SO7  --real: every day and every period served, re-derived by other queries; none in the future nor after the build
SO8  the page's own code in Node: hostile names and addresses, the five date sentences, the counts
SO9  the texts around the list, the glossary without its table, the race check, the legal pages
SO10 browser: phone 360 and 390 px, light and dark; the list answering 500; the address #/qualite/sources from a slow start
SO11 mutants, in memory
SO12 docs
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import tempfile
import types
import zlib
from datetime import date, timedelta
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

FILES = {"js": "static/app.js", "sources": "sources.py", "api": "api.py", "legal": "legal.py", "css": "static/style.css"}
HOSTILE = '"><img src=x onerror=alert(1)></script>'
# a word only a developer or a statistician knows: the register's own titles are full of them
JARGON = re.compile(r"\b(?:SIES|MESR|DEPP|ISCO|FAP|O\*NET|ROME|PCS|NF|UAI|SOC|RNCP|WP|CSV|XLSX|API|OGR|ESCO|dataset|open data)\b", re.I)
INCONNUE = "Date de lecture non connue."
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db, real, browser=False, **src):
        self.db, self.real, self.browser = Path(db), real, browser
        self.src = {k: src.get(k) or apitext.chemin(ROOT / "suptracker" / p).read_text(encoding="utf-8") for k, p in FILES.items()}
        self.js = self.src["js"]
        self._s = None

    @property
    def S(self):
        """sources.py as this context holds it."""
        if self._s is None:
            m = types.ModuleType("suptracker.sources")
            m.__package__, m.__file__ = "suptracker", str(ROOT / "suptracker" / "sources.py")
            exec(compile(self.src["sources"], m.__file__, "exec"), m.__dict__)  # noqa: S102 - the repository's own code
            self._s = m
        return self._s


def node(prog):
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def bloc(js, debut, fin):
    i = js.index(debut)
    return js[i:js.index(fin, i)]


def plat(h):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h)).split())


def par_cle(rows):
    return {r["key"]: r for r in rows}


# ------------------------------------------------------------------ the register
# three sources read by hand on 31 December 2026: who publishes them, what they serve, the year of the figures (the gendarmerie's is not the armed forces')
_DEFENSE = "le ministère des Armées (Observatoire économique de la défense)"
DITS = {"armees_soldes": (_DEFENSE, "le salaire moyen des officiers, des sous-officiers et des militaires du rang", "2023"),
        "gendarmerie_soldes": (_DEFENSE, "le salaire moyen des officiers et des sous-officiers de la gendarmerie", "2022"),
        "igf_igj_droit": ("le ministère de la Justice, pour deux inspections : celle des finances (ministère de l'Économie) et celle de la justice",
                          "le revenu des notaires et de quatre autres professions à leur compte", "2024, rapport de février 2026")}


@check("SO1 every online source has plain words, once")
def so1(c: Ctx):
    S, bad = c.S, []
    vues = {s["key"]: s for s in S.SOURCES if s["status"] == "en_ligne"}
    dits = [k for _, f in S.FICHES for k, *_ in f]
    if sorted(dits) != sorted(vues):
        bad.append(("forgotten or not online", sorted(set(vues) ^ set(dits)), len(dits) - len(set(dits))))
    rows = S.registre()
    if len(rows) != len(vues) or any(r["status"] != "en_ligne" for r in rows):
        bad.append(("rows served", len(rows), len(vues)))
    if len({r["nom"] for r in rows}) != len(rows):
        bad.append("two sources with one name")
    if len(S.FICHES) != 7 or len({r["groupe"] for r in rows}) != 7:
        bad.append(("groups", len(S.FICHES)))
    if {k: tuple(par_cle(rows)[k][x] for x in ("publie", "sert", "periode")) for k in DITS} != DITS or any("defense.gouv.fr" not in vues[k]["granularity"] for k in ("armees_soldes", "gendarmerie_soldes")):
        bad.append("who publishes the pay of the military and the income of the legal professions, what it serves, its year")
    for r in rows:
        if not all(isinstance(r[k], str) and r[k].strip() for k in ("nom", "publie", "sert", "groupe", "licence_courte")):
            bad.append((r["key"], "a word missing"))
        if (r["periode"] is None) != (r["key"] in S.PERIODES):
            bad.append((r["key"], "a period typed that moves with the data, or none at all"))
        for k in ("nom", "publie", "sert", "periode"):
            t = r[k] or ""
            if (m := JARGON.search(t)) or len(t.split()) > 20 or t.endswith(".") or re.search(r"(?i)\b(tu|ton|ta|tes)\b|publié le\b|\bchances?\b", t):
                bad.append((r["key"], k, m and m.group(0) or t))
        if len(r["licence_courte"].split()) > 28:
            bad.append((r["key"], "a long licence"))
        if (r["key"] in S.DEPOTS) != (r["access"] == "owner_upload"):
            bad.append((r["key"], "the day of a deposited file"))
    # the edge of a shallow clone is no day of deposit; the first file came with the first figures of success
    for k, d in S.DEPOTS.items():
        if date.fromisoformat(d) < date(2026, 11, 1) or d == "2026-11-29":
            bad.append((k, d))
    noms = {r["licence_courte"] for r in rows if re.match(r"Licence Ouverte [\dv/]|Licence Ouverte$|ODbL|Open Database|CC BY 4\.0(?: \(|$)|MIT", r["licence_courte"])}
    if noms != {"Licence Ouverte 2.0", "ODbL 1.0", "CC BY 4.0", "MIT"}:
        bad.append(("licences", noms))
    return not bad, str(bad[:5] or f"{len(rows)} sources, {len(S.FICHES)} groups")


@check("SO2 links: https or said to have none; what the site quotes elsewhere is in the register")
def so2(c: Ctx):
    from suptracker import jpo as JPO
    from suptracker.observee import BOUT_SOURCES
    rows, bad = c.S.registre(), []
    for r in rows:
        if r["url"] is not None and not re.fullmatch(r"https://[^\s\"'<>]+", r["url"]):
            bad.append((r["key"], r["url"]))
    if {r["key"] for r in rows if not r["url"]} != {"sites_etablissements", "sites_concours"}:
        bad.append(("without a link", [r["key"] for r in rows if not r["url"]]))
    if [(x["nom"], x["url"]) for x in par_cle(rows)["sites_concours"]["liens"]] != [(k[1], k[3]) for k in JPO.CONCOURS] or any(r["liens"] for r in rows if r["key"] != "sites_concours"):
        bad.append("the concours' own sites")
    urls = {r["url"] for r in rows}
    bad += [("quoted, not registered", k) for k, s in BOUT_SOURCES.items() if s["url"] not in urls]
    if len(re.findall(re.escape(BOUT_SOURCES["BTS"]["url"]), c.src["sources"])):
        bad.append("the BTS address typed a second time")
    return not bad, str(bad[:5] or f"{len(urls) - 1} addresses")


# ------------------------------------------------------------------ the days read
# read by hand on 31 December 2026: the sources of the salaries that no workflow downloads
LUS_MAIN = ("insee_pcs_titres", "armees_soldes", "gendarmerie_soldes", "igf_igj_droit")
BUILT = "2031-05-05T10:00:00+00:00"


def petit(manifest):
    """A small warehouse, every date chosen here. The tables beside the warehouse are in core, as in the tests' warehouses."""
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core; CREATE SCHEMA meta; CREATE SCHEMA ref; CREATE TABLE meta.build (key VARCHAR, value VARCHAR)")
    con.execute("INSERT INTO meta.build VALUES ('built_at', ?), ('manifest', ?)", [BUILT, manifest if isinstance(manifest, str) else json.dumps(manifest)])
    con.execute("CREATE TABLE core.fiche_grille (session INT, lu_le VARCHAR); INSERT INTO core.fiche_grille VALUES (2027, '20300203101112'), (2026, '20300109000000'), (NULL, NULL)")
    con.execute("CREATE TABLE core.rapport (session INT, capture VARCHAR, source VARCHAR); INSERT INTO core.rapport VALUES (2030, '20300401', 'archive'), (2028, '20300302', 'live'), (2029, '20300215', 'live')")
    con.execute("""CREATE TABLE core.aides (data VARCHAR); INSERT INTO core.aides VALUES ('{"lu_le": "2030-02-28", "bourse": {"annee": "2030-2031"}}')""")
    con.execute("CREATE TABLE core.jpo_date (uai VARCHAR, source VARCHAR, as_of VARCHAR, latest BOOLEAN)")
    con.execute("""INSERT INTO core.jpo_date VALUES ('A', 'onisep', '2030-01-20', true), ('A', 'onisep', '2029-12-01', false), ('A', 'site', '2030-01-01', true),
                   ('B', 'site', '2029-12-24', true), ('C', 'site', '2029-10-01', false), ('A', 'fiche', '2029-09-01', true)""")
    con.execute("CREATE TABLE core.jpo_site (uai VARCHAR, status VARCHAR, checked VARCHAR)")
    con.execute("INSERT INTO core.jpo_site VALUES ('A', 'ok', '2030-01-10'), ('B', 'http 403', '2030-01-31'), ('D', 'ok', '2030-01-22'), ('E', 'error ConnectError', '2029-08-01')")
    con.execute("CREATE TABLE core.jpo_concours_site (concours VARCHAR, status VARCHAR, checked VARCHAR); INSERT INTO core.jpo_concours_site VALUES ('x', 'ok', '2030-01-05'), ('y', 'http 500', '2030-01-09')")
    con.execute("CREATE TABLE core.transports_data (data BLOB)")
    con.execute("INSERT INTO core.transports_data VALUES (?)", [zlib.compress(json.dumps({"lu_le": {"tarifs_tgv": "2030-01-02", "gares": "2030-01-03"}}).encode())])
    return con


def journal(dossier: Path) -> Path:
    (dossier / "a.pdf.txt").write_text("x", encoding="utf-8")
    (dossier / "fetch_log.json").write_text(json.dumps([
        {"url": "https://x/a.pdf", "status": 200, "file": "a.pdf", "fetched": "2030-01-07T08:00:00+00:00"},
        {"url": "https://x/calendrier", "status": 403, "fetched": "2030-01-09T08:00:00+00:00"}]), encoding="utf-8")
    return dossier


MANIFEST = {"parcoursup_2022": {"fetched_at": "2030-01-15T23:59:00+00:00"}, "parcoursup_2023": {"fetched_at": "2030-01-12T01:00:00+00:00"},
            "parcoursup_2026": {"error": "404"}, "insersup": {"fetched_at": "2030-01-16T01:00:00+00:00"}, "cartographie": {"error": "timeout"}}
ATTENDU = {"parcoursup": ("2030-01-12", "2030-01-12"), "insersup": ("2030-01-16", "2030-01-16"), "fiches_parcoursup": ("2030-01-09", "2030-02-03"),
           "rapports_publics_parcoursup": (None, "2030-03-02"), "aides_etudiantes": ("2030-02-28", "2030-02-28"), "onisep_structures": ("2030-01-20", "2030-01-20"),
           "sites_etablissements": ("2029-12-24", "2030-01-22"), "sites_concours": ("2030-01-05", "2030-01-05"), "sncf_tarifs_tgv": ("2030-01-02", "2030-01-02"),
           "sncf_gares": ("2030-01-03", "2030-01-03"), "calendrier_parcoursup": ("2030-01-07", "2030-01-07"), "reussite_bts": ("2026-12-28", "2026-12-28"), **dict.fromkeys(LUS_MAIN, ("2026-12-31", "2026-12-31"))}


def lus(S, manifest):
    with tempfile.TemporaryDirectory() as d:
        return {r["key"]: r["lu"] and (r["lu"]["du"], r["lu"]["au"]) for r in S.registre(petit(manifest), None, journal(Path(d)))}


@check("SO3 the days read: the oldest file, no failed reading, a site that stopped answering")
def so3(c: Ctx):
    got = {k: v for k, v in lus(c.S, MANIFEST).items() if v}
    bad = [(k, got.get(k), ATTENDU.get(k)) for k in sorted(set(got) | set(ATTENDU)) if got.get(k) != ATTENDU.get(k)]
    return not bad, str(bad[:4] or f"{len(got)} sources dated")


@check("SO4 no date is ever guessed; a hostile manifest takes nothing else with it")
def so4(c: Ctx):
    S, bad = c.S, []
    sains = set(ATTENDU) - {"parcoursup", "insersup"}
    for quoi, m in (("not JSON", "{"), ("a list", []), ("a number", "3"), ("empty", {}), ("wrong types", {"insersup": "2030-01-01", "parcoursup_2022": {"fetched_at": 12}, "specialites_2025": None}),
                    ("no day", {"insersup": {"fetched_at": "hier"}, "crous_logement": {"fetched_at": "2030-13-45T00:00"}, "communes_geo": {}}), ("a tag", {"insersup": {"fetched_at": HOSTILE}})):
        got = {k: v for k, v in lus(S, m).items() if v}
        if set(got) != sains:
            bad.append((quoi, sorted(set(got) ^ sains)))
    if any(BUILT[:10] in (v or ()) for v in lus(S, MANIFEST).values()):
        bad.append("the day of the build given as a day of reading")
    r = par_cle(S.registre(duckdb.connect()))                       # an empty warehouse: nothing but what is written in the code, and the calendar's log
    if len(r) != len(S.registre()) or {k for k, x in r.items() if x["lu"]} - {"reussite_bts", *LUS_MAIN, "calendrier_parcoursup"}:
        bad.append(("an empty warehouse", [k for k, x in r.items() if x["lu"]]))
    return not bad, str(bad[:4] or "refused alone")


class Plein:
    """A connection out of memory at the first read of `mot`."""
    def __init__(self, con, mot):
        self.con, self.mot = con, mot

    def execute(self, q, *a):
        if self.mot in q:
            raise duckdb.OutOfMemoryException("out")
        return self.con.execute(q, *a)

    def cursor(self):
        return self


def route(c: Ctx, con):
    """The route's own code, on this connection (a function: what `_con` does)."""
    src = bloc(c.src["api"], '@app.get("/api/sources")', "\n\n\n")
    ns = {"app": types.SimpleNamespace(get=lambda p: lambda f: f), "_con": con, "SRC": c.S, "duckdb": duckdb, "_SOURCES": {}, "_db_path": lambda: Path("/nowhere/x.duckdb"),
          "RP": types.SimpleNamespace(textes_path=lambda p: None),
          "CA": types.SimpleNamespace(_fingerprint=lambda x: 1, once=lambda d, k, b: b())}
    exec(src, ns)  # noqa: S102 - the repository's own code
    return ns["sources_register"]


@check("SO5 without a warehouse the list stands; out of memory is an error")
def so5(c: Ctx):
    bad = []

    def absent():
        raise RuntimeError("no warehouse")
    r = route(c, absent)()
    if len(r) != len(c.S.registre()) or any(x["lu"] for x in r):
        bad.append(("no warehouse", len(r)))
    d = [x for x in route(c, lambda: petit(MANIFEST))() if x["key"] == "insersup"][0]
    if not d["lu"] or d["periode"] is not None:                      # that small warehouse has no core.insersup: a date, no period
        bad.append(("with one", d["lu"], d["periode"]))
    for mot in ("meta.build", "core.rapport", "core.jpo_site", "core.fiche_profil"):
        try:
            route(c, lambda mot=mot: Plein(petit(MANIFEST), mot))()
            bad.append(("out of memory hidden", mot))
        except duckdb.OutOfMemoryException:
            pass
    return not bad, str(bad[:4] or "stands, or fails")


@check("SO6 the periods, read in the data and said in words")
def so6(c: Ctx):
    con = petit({})
    con.execute("CREATE TABLE core.formation_year (session INT); INSERT INTO core.formation_year VALUES (2027), (2028), (2029), (2028)")
    con.execute("CREATE TABLE core.specialites (session INT); INSERT INTO core.specialites VALUES (2025), (2028), (2027)")
    con.execute("CREATE TABLE core.cartographie (carto_session INT); INSERT INTO core.cartographie VALUES (2020), (2028); CREATE TABLE core.carto_nouvelle (carto_session INT); INSERT INTO core.carto_nouvelle VALUES (2029)")
    con.execute("CREATE TABLE core.fiche_profil (annee INT); INSERT INTO core.fiche_profil VALUES (2029); CREATE TABLE core.insersup (promo VARCHAR); INSERT INTO core.insersup VALUES ('2025&2026'), ('2027'), (NULL)")
    con.execute("CREATE TABLE core.inserjeunes_bts (annee VARCHAR); INSERT INTO core.inserjeunes_bts VALUES ('cumul 2028-2029')")
    con.execute("CREATE TABLE ref.lycee (rentree VARCHAR); INSERT INTO ref.lycee VALUES ('2029-2030'), ('2030-2031'); CREATE TABLE ref.lycee_ival (session INT); INSERT INTO ref.lycee_ival VALUES (2030)")
    con.execute("CREATE TABLE core.salaire_pcs (secteur VARCHAR, annee INT); INSERT INTO core.salaire_pcs VALUES ('public', 2027), ('prive', 2028); CREATE TABLE core.bmo_metier (annee INT)")
    want = {"parcoursup": "campagnes 2027 à 2029", "specialites": "2025, 2027 et 2028", "cartographie": "cartes 2028 et 2029", "fiches_parcoursup": "campagnes 2026 et 2027",
            "fiches_parcoursup_profil": "campagne 2029", "rapports_publics_parcoursup": "campagnes 2028 à 2030", "insersup": "diplômés de 2025 à 2027", "inserjeunes": "sortants de 2028 et 2029",
            "aides_etudiantes": "année 2030-2031", "ips_lycees": "année 2030-2031", "ival_lycees": "session 2030", "insee_salaires_prive_pcs": "2028", "insee_salaires_public_pcs": "2027"}
    got = {k: r["periode"] for k, r in par_cle(c.S.registre(con)).items() if k in c.S.PERIODES and r["periode"]}
    bad = [(k, got.get(k), want.get(k)) for k in sorted(set(got) | set(want)) if got.get(k) != want.get(k)]
    return not bad, str(bad[:4] or f"{len(got)} periods; an empty table and a missing one say none")


@check("SO7 the real answer: every day and period re-derived, none in the future")
def so7(c: Ctx):
    if not c.real:
        return True, "needs the warehouse"
    from suptracker import jpo as JPO
    con, bad = duckdb.connect(str(c.db), read_only=True), []
    t = duckdb.connect(str(c.db.with_name("rapport_textes.duckdb")), read_only=True)
    rows = par_cle(c.S.registre(con, c.db.with_name("rapport_textes.duckdb")))
    tout = lambda q, k=con: [x[0] for x in k.execute(q).fetchall() if x[0] is not None]  # noqa: E731
    compact = lambda s: f"{s[:4]}-{s[4:6]}-{s[6:8]}"  # noqa: E731
    build = dict(con.execute("SELECT key, value FROM meta.build").fetchall())
    man, want = json.loads(build["manifest"]), {}
    for s in c.S.SOURCES:
        js = sorted(man[d]["fetched_at"][:10] for d in s.get("datasets", ()) if "fetched_at" in man.get(d, {}))
        if js:
            want[s["key"]] = (js[0], js[0])
    g = sorted(tout("SELECT lu_le FROM core.fiche_grille"))
    want["fiches_parcoursup"] = (compact(g[0]), compact(g[-1]))
    want["rapports_publics_parcoursup"] = (None, compact(sorted(x for x, s in con.execute("SELECT capture, source FROM core.rapport").fetchall() if s == "live")[-1]))
    want["aides_etudiantes"] = (json.loads(tout("SELECT data FROM core.aides")[0])["lu_le"],) * 2
    o = sorted(tout("SELECT as_of FROM jpo_date WHERE source = 'onisep' AND latest", t))
    want["onisep_structures"] = (o[0], o[-1])
    ok = {u: d for u, s, d in t.execute("SELECT uai, status, checked FROM jpo_site").fetchall() if s == "ok"}
    vieux = [d for u, d in t.execute("SELECT uai, as_of FROM jpo_date WHERE source LIKE 'site%' AND latest").fetchall() if ok.get(u, "") < d]
    lu = sorted([*ok.values(), *vieux])
    want["sites_etablissements"] = (lu[0], lu[-1])
    k = sorted(d for s, d in t.execute("SELECT status, checked FROM jpo_concours_site").fetchall() if s == "ok")
    want["sites_concours"] = (k[0], k[-1])
    tr = json.loads(zlib.decompress(bytes(tout("SELECT data FROM transports_data", t)[0])))["lu_le"]
    want.update({a: (tr[b], tr[b]) for a, b in (("sncf_tarifs_tgv", "tarifs_tgv"), ("sncf_gares", "gares"), ("prix_carburants", "carburants"))})
    cal = sorted(x["fetched"][:10] for x in json.loads((ROOT / "data" / "calendrier" / "fetch_log.json").read_text()) if x["status"] == 200 and x["file"].endswith(".pdf"))
    want["calendrier_parcoursup"], want["reussite_bts"] = (cal[0], cal[-1]), ("2026-12-28",) * 2                    # the second and the next ones: read by hand
    want.update(dict.fromkeys(LUS_MAIN, ("2026-12-31",) * 2))
    got = {key: (r["lu"]["du"], r["lu"]["au"]) for key, r in rows.items() if r["lu"]}
    bad += [(x, got.get(x), want.get(x)) for x in sorted(set(got) | set(want)) if got.get(x) != want.get(x)]
    # the calendar's log and the BTS note are read outside the warehouse (tracked files moved without a build): only the future is refused there
    demain = (date.today() + timedelta(days=1)).isoformat()
    fin = min((date.fromisoformat(build["built_at"][:10]) + timedelta(days=1)).isoformat(), demain)
    bad += [(x, "after the build or in the future", d) for x, d in got.items()
            if d[1] > (demain if x in ("calendrier_parcoursup", "reussite_bts", *LUS_MAIN) else max(fin, c.S.DEPOTS.get(x, ""))) or (d[0] or d[1]) > d[1]]
    rates = {x for x, s in t.execute("SELECT concours, status FROM jpo_concours_site").fetchall() if s != "ok"}
    if rows["sites_concours"]["lu"].get("non_lus") != [k[1] for k in JPO.CONCOURS if k[0] in rates] or any("non_lus" in (r["lu"] or {}) for x, r in rows.items() if x != "sites_concours"):
        bad.append(("concours not read", rows["sites_concours"]["lu"], sorted(rates)))
    # the years, by the smallest and the largest value; the words around them are SO6's
    a, b = "min({0}), max({0})", {}
    for x, q in {"parcoursup": a.format("session") + " FROM core.formation_year", "specialites": a.format("session") + " FROM core.specialites", "monmaster": a.format("session") + " FROM core.monmaster",
                 "insersup": a.format("last_year") + " FROM core.insersup", "fiches_parcoursup_profil": a.format("annee") + " FROM core.fiche_profil",
                 "rapports_publics_parcoursup": a.format("session") + " FROM core.rapport", "ival_lycees": a.format("session") + " FROM ref.lycee_ival", "bmo": a.format("annee") + " FROM core.bmo_metier",
                 "fiches_parcoursup": a.format("session") + " FROM core.fiche_grille", "insee_salaires_prive_pcs": a.format("annee") + " FROM core.salaire_pcs WHERE secteur = 'prive'",
                 "insee_salaires_public_pcs": a.format("annee") + " FROM core.salaire_pcs WHERE secteur = 'public'", "inserjeunes": "min(right(annee, 9)[1:4]), max(right(annee, 4)) FROM core.inserjeunes_bts",
                 "ips_lycees": "min(rentree[1:4]), max(right(rentree, 4)) FROM ref.lycee", "aides_etudiantes": "data->'bourse'->>'annee', NULL FROM (SELECT data::JSON AS data FROM core.aides)",
                 "cartographie": "(SELECT max(carto_session) FROM core.cartographie), max(carto_session) FROM core.carto_nouvelle"}.items():
        v = con.execute(f"SELECT {q}").fetchone()
        b[x] = sorted({y for w in v if w is not None for y in re.findall(r"\d{4}", str(w))})
        dit = re.findall(r"\d{4}", rows[x]["periode"] or "")
        if sorted({dit[0], dit[-1]} if dit else ()) != b[x]:
            bad.append((x, rows[x]["periode"], b[x]))
    if set(b) != set(c.S.PERIODES):
        bad.append(("periods not re-derived", set(b) ^ set(c.S.PERIODES)))
    from suptracker import config
    if rows["parcoursup"]["periode"] != f"campagnes {config.years_span(' à ')}":
        bad.append(("not the site's campaigns", rows["parcoursup"]["periode"]))
    sans = [x for x, r in rows.items() if not r["lu"] and not r["depose_le"]]
    return not bad, f"{len(got)} days read, {len(c.S.DEPOTS)} days of deposit, {len(sans)} not known, {len(b)} periods; {bad[:4]}"


# ------------------------------------------------------------------ the page
def dessine(c: Ctx, rows, meth="sourcesHtml(S)"):
    js = c.js
    prog = [bloc(js, "const esc = ", "\n"), bloc(js, "const jpoUrl = ", "\n"), bloc(js, "const fr1er = ", "\n"), bloc(js, "const frDate = ", "\n"), bloc(js, "const frJour = ", "\n"),
            bloc(js, "function srcLu(s)", "const SOURCES_CARD = ")]
    return node("\n".join(prog) + f"\nconst S = {json.dumps(rows)};\nprocess.stdout.write(JSON.stringify({meth}));")


@check("SO8 the page's own code: hostile text, the five date sentences, the counts")
def so8(c: Ctx):
    bad = []
    base = {"key": "k", "groupe": "G", "nom": "N", "publie": "P", "sert": "U", "periode": "2025", "lu": None, "depose_le": None, "licence_courte": "MIT", "url": "https://x/a", "liens": []}
    J = {"du": "2026-12-30", "au": "2026-12-30"}
    cas = [(J, None, "Lu le 30 décembre 2026."), ({"du": "2026-12-22", "au": "2026-12-30"}, None, "Lu entre le 22 et le 30 décembre 2026."),
           ({"du": "2026-11-16", "au": "2026-12-30"}, None, "Lu entre le 16 novembre et le 30 décembre 2026."), ({"du": "2026-12-01", "au": "2027-01-02"}, None, "Lu entre le 1er décembre 2026 et le 2 janvier 2027."),
           ({"du": "2026-12-01", "au": "2026-12-03"}, None, "Lu entre le 1er et le 3 décembre 2026."), ({"du": None, "au": "2026-12-28"}, "2026-01-01", "Derniers rapports lus le 28 décembre 2026."),
           (None, "2026-12-22", "Fichier ajouté au site le 22 décembre 2026."), (None, None, INCONNUE)]
    dits = dessine(c, [{**base, "lu": lu, "depose_le": d} for lu, d, _ in cas], "S.map(srcLu)")
    bad += [(w, g) for (_, _, w), g in zip(cas, dits) if w != g]
    rate = plat(dessine(c, [{**base, "lu": {**J, "non_lus": ["Concours Un", "Concours Deux"]}}]))
    if "Lu le 30 décembre 2026. Site non lu à cette date : Concours Un, Concours Deux. MIT" not in " ".join(rate.replace("Licence : ", "").split()):
        bad.append(("a site not read", rate[:200]))
    if "non lu" in dessine(c, [{**base, "lu": {**J, "non_lus": []}}, {**base, "lu": J}]):
        bad.append("a site not read, said of none")
    mal = {**base, **{k: HOSTILE for k in ("groupe", "nom", "publie", "sert", "periode", "licence_courte")}}
    h = dessine(c, [{**mal, "url": "javascript:alert(1)", "liens": [{"nom": HOSTILE, "url": "javascript:alert(2)"}, {"nom": HOSTILE, "url": "https://x/" + HOSTILE}, {"nom": HOSTILE, "url": "https://x/ok"}]},
                     {**mal, "url": 'https://x/" onclick="y'}, mal])
    if "<img" in h or "javascript:" in h or "onclick" in h or "</script>" in h or h.count("<a ") != 2 or h.count("Pas de lien unique") != 1:
        bad.append(("hostile", h[:300]))
    rows = c.S.registre()
    h = dessine(c, rows)
    tetes, want = re.findall(r"<summary>(.*?)</summary>", h, re.S), {}
    for r in rows:
        want[r["groupe"]] = want.get(r["groupe"], 0) + 1
    if [plat(t) for t in tetes] != [f"{g} ({n} sources)" for g, n in want.items()] or "(1 source)" not in plat(dessine(c, [base])):
        bad.append(("groups", [plat(t) for t in tetes]))
    lis = re.findall(r"<li>(.*?)</li>", h, re.S)
    for r, li in zip(rows, lis):
        t = plat(li)
        if not t.startswith(r["nom"]) or f"Publié par {r['publie']}." not in t or f"Utilisé pour : {r['sert']}." not in t or not re.search(r"\bLu \w|lus le|ajouté au site le|" + re.escape(INCONNUE), t):
            bad.append((r["key"], t[:160]))
        if ("Période : " in t) != bool(r["periode"]) or "Licence : Licence" in t or "undefined" in t or "null" in t:
            bad.append((r["key"], "period or licence", t[:200]))
    if len(lis) != len(rows) or h.count('target="_blank" rel="noopener"') != h.count("<a ") or h.count("(nouvel onglet)") != h.count("<a "):
        bad.append(("entries", len(lis), h.count("<a ")))
    return not bad, str(bad[:4] or f"{len(lis)} entries in {len(tetes)} groups")


TEXTES = (
    "Voici les sources publiques que SupCompass utilise, et la date à laquelle nous avons lu chacune.",
    "« Lu le » donne le jour où nous avons lu la version affichée. Ce n'est pas sa date de publication. Quand la date n'est pas disponible ici, nous l'écrivons.",
    "D'autres documents ont servi à préparer ou à vérifier la méthode de la Robustesse 2035. Lire la méthode détaillée .",
    "La liste des sources n'a pas pu être chargée. Elle figure aussi, sans les dates, dans les mentions légales .")


@check("SO9 the texts around the list, the glossary without its table, the race check, the legal pages")
def so9(c: Ctx):
    js, bad = c.js, []
    vue = bloc(js, "const SOURCES_CARD = ", "\n}\n")
    bad += [("text", t[:50]) for t in TEXTES if t not in plat(vue)]
    bad += [("a long sentence", s[:60]) for t in TEXTES for s in re.split(r"(?<=[.!?])\s", t) if len(s.split()) > 30]
    if 'if (document.getElementById("ql-src") !== src) return;' not in vue or 'if (document.getElementById("ql-src") === src) src.innerHTML' not in vue:
        bad.append("a late answer written on another page")
    if 'if (a === "qualite") return await viewQualite(b || "");' not in js or 'ou === "sources"' not in vue or "geste === gardeFocus.geste" not in vue:
        bad.append("the address of the card")
    gl = bloc(js, "function viewGlossaire(q)", "\n}\n")
    if "/api/sources" in gl or "<table" in gl or "prévue" in gl or "ACCESS_LABEL" in js:
        bad.append("the glossary's table")
    if "D'où viennent les chiffres : les sources et leurs dates ." not in plat(gl) or 'href="#/qualite/sources"' not in gl:
        bad.append("the glossary's line")
    if "Les sources et leurs dates, ce qui manque dans les fichiers publics, et comment SupCompass les vérifie." not in js:
        bad.append("the hub")
    L = types.ModuleType("suptracker.legal")
    L.__package__, L.__file__ = "suptracker", str(ROOT / "suptracker" / "legal.py")
    exec(compile(c.src["legal"], L.__file__, "exec"), L.__dict__)  # noqa: S102 - the repository's own code
    propos, ml = L.a_propos(), L.mentions_legales()
    if "Les sources et leur date de lecture sont sur Qualité des données . Leurs licences figurent aussi dans les mentions légales ." not in plat(propos) or "licences figure " in plat(propos):
        bad.append("À propos")
    if "La date de lecture de chaque source est sur la page Qualité des données ." not in plat(ml) or any(h.count('href="/#/qualite/sources"') != 1 for h in (propos, ml)):
        bad.append("mentions légales")
    if ml.count("<li>") < len(c.S.registre()):
        bad.append("the legal list lost a source")
    return not bad, str(bad[:5] or "as written")


BROWSER = r"""
const { chromium } = require('playwright');
(async () => {
  const base = process.argv[1], shots = process.argv[2], b = await chromium.launch(), o = { errs: [], bad: [], n: 0, g: 0 };
  for (const [w, t] of [[360, 'light'], [390, 'light'], [360, 'dark'], [390, 'dark']]) {
    const ctx = await b.newContext({ viewport: { width: w, height: 844 }, isMobile: true, hasTouch: true, colorScheme: t, locale: 'fr-FR' });
    const p = await ctx.newPage(); p.on('pageerror', (e) => o.errs.push(String(e))); const dit = (x) => o.bad.push([w, t, x]);
    await p.goto(base + '/#/glossaire'); await p.waitForSelector('.gl-item'); if (await p.locator('#view table').count()) dit('a table in the glossary');
    await p.click('#view a[href="#/qualite/sources"]'); await p.waitForSelector('#ql-src details'); await p.waitForTimeout(400);
    const la = await p.evaluate(() => [document.activeElement.id, document.getElementById('ql-sources').getBoundingClientRect().top]);
    if (la[0] !== 'ql-sources' || la[1] < 0 || la[1] > 250) dit(['not on the card', la]);
    if (await p.locator('#ql-src details[open]').count()) dit('a group open on arrival');
    await p.screenshot({ path: `${shots}/sources-${w}-${t}.png` });
    await p.evaluate(() => document.querySelectorAll('#ql-src details').forEach((d) => (d.open = true))); await p.waitForTimeout(200);
    const r = await p.evaluate(() => {
      const box = document.querySelector('#ql-src'), bad = [], haut = (e) => e.getBoundingClientRect().height;
      for (const e of box.querySelectorAll('summary, a')) if (haut(e) < 43.5) bad.push([e.textContent.trim().slice(0, 40), haut(e)]);
      for (const li of box.querySelectorAll('li')) {
        if (!/Lu le \d|Lu entre le \d|lus le \d|ajouté au site le \d|Date de lecture non connue\./.test(li.textContent)) bad.push(['no date line', li.textContent.slice(0, 60)]);
        for (const l of li.querySelectorAll('.small')) if (l.textContent.split(/\s+/).length > 30) bad.push(['long', l.textContent]);
        if (li.getBoundingClientRect().right > innerWidth) bad.push(['too wide', li.textContent.slice(0, 40)]);
      }
      if (/prévue|Invalid|undefined|null/.test(box.textContent)) bad.push('a word that should not be there');
      return { n: box.querySelectorAll('li').length, g: box.querySelectorAll('details').length, bad, large: document.documentElement.scrollWidth - innerWidth };
    });
    o.n = r.n; o.g = r.g; r.bad.forEach(dit); if (r.large > 0) dit(['horizontal scroll', r.large]);
    await ctx.close();
  }
  // a slow start, the address typed: the card, not the top of the page; then the list answering 500, and a late answer after leaving
  for (const cas of ['slow', '500', 'late']) {
    const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, locale: 'fr-FR' }), p = await ctx.newPage(); p.on('pageerror', (e) => o.errs.push(String(e)));
    await p.route(cas === 'slow' ? '**/api/meta' : '**/api/sources', async (r) => {
      if (cas === '500') return r.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"x"}' });
      await new Promise((z) => setTimeout(z, 1800)); r.continue().catch(() => {});
    });
    await p.goto(base + '/#/qualite/sources'); await p.waitForSelector('#ql-src', { timeout: 60000 });
    if (cas === 'late') { await p.evaluate(() => { location.hash = '#/chiffres'; }); await p.waitForTimeout(2600); if (await p.locator('#view details.src-g').count() || !(await p.textContent('h1')).includes('Comprendre')) o.bad.push('a late answer drawn elsewhere'); }
    if (cas === 'slow') { await p.waitForSelector('#ql-src details'); await p.waitForTimeout(400); const y = await p.evaluate(() => document.getElementById('ql-sources').getBoundingClientRect().top); if (y < 0 || y > 250) o.bad.push(['slow start', y]); }
    if (cas === '500') { await p.waitForFunction(() => /n'a pas pu être chargée/.test(document.getElementById('ql-src').textContent), null, { timeout: 30000 }).catch(() => o.bad.push('no failure sentence')); if (await p.locator('#view h2').count() < 4) o.bad.push('the rest of the page left'); }
    await ctx.close();
  }
  await b.close(); process.stdout.write(JSON.stringify(o));
})().catch((e) => { console.error(e); process.exit(1); });
"""


def servi(db):
    """The page on this warehouse, on a free port, without the audience store."""
    import socket
    import subprocess
    import time
    import urllib.request
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT,
                           env={**os.environ, "SUPTRACKER_DB": str(db), "SUPTRACKER_ANALYTICS": "off"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=2)
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}", os.environ.get("SOURCES_SHOTS") or tempfile.mkdtemp()],
                         capture_output=True, text=True, timeout=300, cwd=ROOT)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


@check("SO10 browser: a phone, light and dark; a slow start; the list answering 500")
def so10(c: Ctx):
    if not (c.browser and c.real):
        return True, "skipped: needs --browser and --real"
    o = servi(c.db)
    return not o["bad"] and not o["errs"] and o["n"] == len(c.S.registre()) and o["g"] == 7, str(o)[:900]


# ------------------------------------------------------------------ the mutants
def mutants(c):
    def m(s, a, b):
        assert s.count(a) >= 1, a
        return s.replace(a, b, 1)
    s, js, api, legal = c.src["sources"], c.js, c.src["api"], c.src["legal"]
    yield "SO1", "a group forgotten", {"sources": m(s, "        (\"ips_lycees\", \"Indice de position sociale des lycées\", EDUC, \"situer votre lycée\", None),\n", "")}
    yield "SO1", "two sources with one name", {"sources": m(s, '"Restaurants des Crous"', '"Logements des Crous"')}
    yield "SO1", "a period typed that moves with the data", {"sources": m(s, '"les candidats, les admis et les taux d\'accès", None', '"les candidats, les admis et les taux d\'accès", "campagnes 2022 à 2025"')}
    yield "SO1", "a developer's word", {"sources": m(s, '"Répertoire des métiers"', '"Répertoire ROME 4.0"')}
    yield "SO1", "a deposited source let through", {"sources": m(s, 'if r["status"] == "en_ligne"}', 'if r["status"] != "prevu"}')}
    yield "SO1", "the edge of the clone as a day of deposit", {"sources": m(s, '"bmo": "2026-11-05"', '"bmo": "2026-11-29"')}
    yield "SO1", "a licence in two spellings", {"sources": m(s, '"Licence Ouverte v2.0": "Licence Ouverte 2.0", ', "")}
    yield "SO1", "the gendarmerie's figures of another year", {"sources": m(s, 'sous-officiers de la gendarmerie", "2022")', 'sous-officiers de la gendarmerie", "2023")')}
    yield "SO1", "what the military source serves", {"sources": m(s, '"le salaire moyen des officiers, des sous-officiers et des militaires du rang"', '"le salaire des métiers de la défense"')}
    yield "SO1", "the inspection of the finances given to the ministry of Justice", {"sources": m(s, "celle des finances (ministère de l'Économie)", "celle des finances")}
    yield "SO1", "where the defence's licence was read", {"sources": m(s, "dans les figures 3 et 6) ; licence lue dans les mentions légales de defense.gouv.fr, data.gouv.fr ne la précise pas", "dans les figures 3 et 6)")}
    yield "SO2", "the BTS note removed", {"sources": m(s, 'BOUT_SOURCES["BTS"]["url"]', '"https://www.enseignementsup-recherche.gouv.fr/"')}
    yield "SO2", "the concours without their sites", {"sources": m(s, 'if key == "sites_concours" else []', 'if key == "sites" else []')}
    yield "SO3", "the newest file of a source", {"sources": m(s, 'j and {"du": j["du"], "au": j["du"]}', 'j and {"du": j["au"], "au": j["au"]}')}
    yield "SO3", "a failed site counted", {"sources": m(s, "FROM {p}jpo_site WHERE status = 'ok' UNION ALL", "FROM {p}jpo_site UNION ALL")}
    yield "SO3", "the sites that stopped answering unsaid", {"sources": m(s, "source IN ('site', 'site_agenda') AND latest", "source IN ('site', 'site_agenda') AND NOT latest AND false")}
    yield "SO3", "an archived copy as our reading", {"sources": m(s, " WHERE source = 'live'", "")}
    yield "SO3", "an old version of Onisep's list", {"sources": m(s, "WHERE source = 'onisep' AND latest", "WHERE source = 'onisep'")}
    yield "SO3", "a failed concours counted", {"sources": m(s, "jpo_concours_site WHERE status = 'ok'", "jpo_concours_site")}
    yield "SO4", "the day of the build as a fallback", {"sources": m(s, "    return {k: v for k, v in out.items() if v}", "    b = _essai(lambda: _entre([un(\"SELECT value FROM meta.build WHERE key = 'built_at'\")[0]]))\n    return {s[\"key\"]: out.get(s[\"key\"]) or b for s in SOURCES}")}
    yield "SO4", "one unreadable source empties the list", {"sources": m(s, "    except Exception:  # noqa: BLE001  one source, never the others\n        return None", "    except ZeroDivisionError:\n        return None")}
    yield "SO4", "a stamp kept as it is", {"sources": m(s, 'return date.fromisoformat(f"{t[:4]}-{t[4:6]}-{t[6:8]}" if re.match(r"\\d{8}", t) else t[:10]).isoformat()', "return t[:10]")}
    yield "SO5", "no warehouse, no list", {"api": m(api, "        return SRC.registre()\n", "        raise\n")}
    yield "SO5", "out of memory hidden by the route", {"api": m(api, "    except duckdb.OutOfMemoryException:                   # never an answer without the dates, kept a day by the CDN\n        raise\n", "")}
    yield "SO5", "out of memory hidden by a source", {"sources": m(s, "    except duckdb.OutOfMemoryException:                   # never an answer without it, kept a day by the CDN\n        raise\n", "")}
    yield "SO6", "two years written as a span", {"sources": m(s, "if len(ans) > 2 and ans[-1] - ans[0] == len(ans) - 1", "if len(ans) > 1")}
    yield "SO6", "the two sectors' years mixed", {"sources": m(s, "WHERE secteur = 'prive'", "WHERE secteur <> 'x'")}
    yield "SO6", "the older map forgotten", {"sources": m(s, "SELECT max(carto_session) FROM core.cartographie UNION ", "")}
    yield "SO8", "a name unescaped", {"js": m(js, "<li><strong>${esc(s.nom)}</strong>", "<li><strong>${s.nom}</strong>")}
    yield "SO8", "a line unescaped", {"js": m(js, '`<div class="small">${esc(t)}</div>`', '`<div class="small">${t}</div>`')}
    yield "SO8", "a group unescaped", {"js": m(js, "<summary><h3>${esc(g)}", "<summary><h3>${g}")}
    yield "SO8", "a site not read left unsaid", {"js": m(js, "s.lu && (s.lu.non_lus || []).length ?", "false ?")}
    yield "SO8", "any address followed", {"js": m(js, "const liens = jpoUrl(s.url) ?", "const liens = s.url ?")}
    yield "SO8", "a count typed by hand", {"js": m(js, '(${L.length}&nbsp;source${L.length > 1 ? "s" : ""})', "(9 sources)")}
    yield "SO8", "nothing said of an unknown date", {"js": m(js, ' : "Date de lecture non connue.";', ' : "";')}
    yield "SO8", "the month of the first day lost", {"js": m(js, "const memes = [4, 7].filter((n) => l.du.slice(0, n) === l.au.slice(0, n)).length;", "const memes = 2;")}
    yield "SO9", "the race check removed", {"js": m(js, 'if (document.getElementById("ql-src") !== src) return;', "")}
    yield "SO9", "the reader who scrolled brought back", {"js": m(js, "&& geste === gardeFocus.geste) vise.scrollIntoView()", ") vise.scrollIntoView()")}
    yield "SO9", "« figure »", {"legal": m(legal, "Leurs licences figurent aussi", "Leurs licences figure aussi")}
    yield "SO9", "the legal line gone", {"legal": m(legal, "<p>La date de lecture de chaque source est sur la page", "<p>La date est sur la page")}
    if c.real:
        yield "SO7", "the site's campaigns typed", {"sources": m(s, '"SELECT DISTINCT session FROM core.formation_year"', '"SELECT unnest([2021, 2022, 2023])"')}
        yield "SO7", "the concours read named as not read", {"sources": m(s, "jpo_concours_site WHERE status <> 'ok'", "jpo_concours_site WHERE status = 'ok'")}
        yield "SO7", "the trains' three days mixed", {"sources": m(s, '("sncf_tarifs_tgv", "tarifs_tgv")', '("sncf_tarifs_tgv", "gares")')}


@check("SO11 every mutant is caught by the check it targets")
def so11(c: Ctx):
    fns, vus, rates = {n.split()[0]: f for n, f in CHECKS}, 0, []
    for cible, nom, over in mutants(c):
        try:
            ok = fns[cible](Ctx(c.db, c.real, **{**c.src, **over}))[0]
        except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught)
            ok = False
        vus += 1
        if ok:
            rates.append((cible, nom))
    return not rates, f"{vus} mutants; survivors {rates}"


@check("SO12 docs: the README section, the test and its duration")
def so12(c: Ctx):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    bad = [x for x, ok in (("README", "redteam_sources.py" in readme and "« Date de lecture non connue »" in readme), ("test", (ROOT / "tests" / "test_sources.py").exists()),
                           ("duration", "tests/test_sources.py" in json.loads((ROOT / "tests" / "durations.json").read_text()))) if not ok]
    return not bad, str(bad or "written")


def run(db, real=False, browser=False):
    c, out = Ctx(db, real, browser), []
    for name, fn in CHECKS:
        try:
            ok, d = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "--", r["detail"][:900])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
