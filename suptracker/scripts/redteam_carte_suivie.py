"""Red team: the site follows the newest Parcoursup map (owner, 2026-12-22: « n'afficher et rendre accessible seulement les
formations disponibles depuis cette référence », « Oui, applique tes recommandations », « Oui, ajoute les nouvelles formations
dans la même PR »). carte_suivie.py, harmonize.build_carto_suivi, and the lists and pages that read them.

  CV1 harmonize.build_carto_suivi on crafted exports, re-derived here from the rows: core.carto_nouvelle holds the newest
      session's codes (even while the 80 % guard holds the map), with core.cartographie's columns; meta.carto_suivi counts the
      session before's initial formations and apprenticeship offers the newest lists, apart; nothing before the 2027 map
  CV2 carte_suivie on crafted warehouses, re-derived with Python sets: the shares, the apprenticeship switch at exactly 90 %
      (not below), the formations off the newest map (apprenticeship ones only once the switch is on), the new ones, the waiting
      offers (marked, only while the switch is off, never one the newest map lists), no rule without the tables
  CV3 liste on crafted warehouses: absentes = the formations off the newest map (flagged), presence says « retirée » or
      « pas encore », the newest map's year; with no rule in force the old answer, unchanged
  CV4 --real (or --db PATH): on a warehouse where the rule is in force, no formation off the newest map in the map layer, the
      facets or Mon parcours' list; every new formation listed once, with no figure; the waiting offers marked
  CV5 the page: « à vérifier » and the same two sentences on the page, the badge, Mes vœux, the comparator and the server's page; never « sans
      doute fermée » (owner, 31 December 2026), never on a waiting apprenticeship
      offer; a new formation's card has no zone, no rate, no vœu button, its fiche link; the count says the new ones apart;
      the add button hidden on a retired formation's page unless it is already listed; sentences of at most 30 words, escaped
  CV6 mutation test: seeded bugs in carte_suivie, build_carto_suivi and the page are each caught
  CV7 docs: README section, memory rule, decision, test file and its CI duration
  CV11 the health studies (owner, 2026-12-22): « PASS », « L.AS », « LPS », « médecine », « sage-femme », « kiné » find the 2027
      map's « Licence Portail Santé »; a job page that started by PASS or L.AS starts by the LPS, first and with no
      figure, its other routes unchanged; the public page of a retired formation says so and leaves the sitemap; the
      sentence carries Parcoursup's official page; --real: every LPS of the map found by every word
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402
import nodefile  # noqa: E402
from suptracker import carte_suivie as CS  # noqa: E402
from suptracker import harmonize as H  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
MOD = ROOT / "suptracker" / "carte_suivie.py"
HZ = ROOT / "suptracker" / "harmonize.py"
CA_PATH = ROOT / "suptracker" / "carte.py"
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, real=False, db=None):
        self.real, self.db = real, db


# ------------------------------------------------------------------ CV1: the build, on crafted exports
def export_rows(years=(2026, 2027)):
    """(annee, gta, app, nm) rows: session before 10 initial + 10 apprenticeship; newest 8 initial of them + 2 new + 6 offers."""
    a, b = years
    rows = [(a, f"I{i}", None, f"Licence {i}") for i in range(10)] + [(a, f"P{i}", "Formations en apprentissage", f"BTS {i}") for i in range(10)]
    rows += [(b, f"I{i}", None, f"Licence {i}") for i in range(8)] + [(b, f"N{i}", None, f"Licence Portail Santé - X{i}") for i in range(2)]
    rows += [(b, f"P{i}", "Formations en apprentissage", f"BTS {i}") for i in range(6)] + [(b, "Q0", "Formations en apprentissage", "BTS Q")]
    return rows


def build(H_mod, rows) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    for s in ("core", "meta"):
        con.execute(f"CREATE SCHEMA {s}")
    con.execute("CREATE TABLE meta.schema_audit (session INTEGER, field VARCHAR, src VARCHAR, how VARCHAR)")
    d = Path(tempfile.mkdtemp())
    con.execute("CREATE TABLE x (annee VARCHAR, gta VARCHAR, app VARCHAR, nm VARCHAR, etab_nom VARCHAR, commune VARCHAR)")
    con.executemany("INSERT INTO x VALUES (?, ?, ?, ?, 'Université d''Ici', 'Ici')", [(str(y), c, ap, nm) for y, c, ap, nm in rows])
    con.execute(f"COPY x TO '{d / 'cartographie.parquet'}' (FORMAT parquet)")
    H_mod.build_cartographie(con, d)
    return con


def cv1_problems(H_mod) -> list:
    bad = []
    rows = export_rows()
    con = build(H_mod, rows)
    new = {c for y, c, _, _ in rows if y == 2027}
    got = {r[0] for r in con.execute("SELECT cod_aff_form FROM core.carto_nouvelle").fetchall()}
    if got != new:
        bad.append(f"carto_nouvelle {sorted(got ^ new)}")
    if con.execute("SELECT DISTINCT carto_session FROM core.carto_nouvelle").fetchall() != [(2027,)]:
        bad.append("carto_nouvelle session")
    cols = lambda t: [r[0] for r in con.execute(f"SELECT column_name FROM information_schema.columns WHERE table_schema = 'core' AND table_name = '{t}' ORDER BY ordinal_position").fetchall()]  # noqa: E731
    if cols("carto_nouvelle") != cols("cartographie"):
        bad.append("columns differ from core.cartographie")
    prev_i = {c for y, c, ap, _ in rows if y == 2026 and not ap}
    prev_a = {c for y, c, ap, _ in rows if y == 2026 and ap}
    want = (2027, 2026, len(prev_i), len(prev_i & new), len(prev_a), len(prev_a & new))
    r = con.execute("SELECT * FROM meta.carto_suivi").fetchone()
    if r != want:
        bad.append(f"carto_suivi {r} != {want}")
    g = con.execute("SELECT retenue FROM meta.carto_garde").fetchone()[0]
    if not g:
        bad.append("crafted export should be held by the 80 % guard (16 of 20)")
    if con.execute("SELECT count(*) FROM core.cartographie WHERE carto_session = 2027").fetchone()[0]:
        bad.append("the held session leaked into core.cartographie")
    old = build(H_mod, export_rows((2025, 2026)))      # before the 2027 map: no rule
    if old.execute("SELECT count(*) FROM core.carto_nouvelle").fetchone()[0] or old.execute("SELECT count(*) FROM meta.carto_suivi").fetchone()[0]:
        bad.append("a rule before the 2027 map")
    return bad


@check("CV1 build_carto_suivi on crafted exports: newest session's codes, same columns, coverage counted apart, nothing before 2027")
def cv1(c: Ctx):
    bad = cv1_problems(H)
    return not bad, "; ".join(bad) or "counts and codes re-derived"


# ------------------------------------------------------------------ CV2/CV3: carte_suivie and liste, on crafted warehouses
CARTO_COLS17 = ("cod_aff_form VARCHAR, etab_nom VARCHAR, nom_long VARCHAR, commune VARCHAR, departement VARCHAR, etab_uai VARCHAR, "
                "lat DOUBLE, lon DOUBLE, types_etab VARCHAR, type_formation VARCHAR, mention_lib VARCHAR, internat VARCHAR, "
                "distance VARCHAR, amenag_sport BOOLEAN, amenag_art BOOLEAN, fiche_url VARCHAR, carto_session BIGINT, apprentissage BOOLEAN")


def warehouse(n_app_new: int, tables=True, counts=None) -> duckdb.DuckDBPyConnection:
    """SIES 2025: I0..I9 initial, S0 apprenticeship. Map 2026 (served, held): I0..I9, S0, P0..P9. Map 2027: I0..I7, N0, N1, S0
    when n_app_new >= 10, and P0..P(n_app_new - 1)."""
    con = duckdb.connect()
    for s in ("core", "meta"):
        con.execute(f"CREATE SCHEMA {s}")
    con.execute("CREATE TABLE core.formation_year (session INTEGER, cod_aff_form VARCHAR, apprentissage BOOLEAN, lib_for_voe_ins VARCHAR)")
    con.executemany("INSERT INTO core.formation_year VALUES (2025, ?, false, 'Licence')", [(f"I{i}",) for i in range(10)])
    con.execute("INSERT INTO core.formation_year VALUES (2025, 'S0', true, 'BTS en apprentissage'), (2024, 'OLD', false, 'Licence')")
    # 27 December 2026 (licence 42866): a label that only holds the word is no apprenticeship, off the map it leaves the lists
    con.execute("UPDATE core.formation_year SET lib_for_voe_ins = 'Licence - Education et apprentissages à l''école' WHERE cod_aff_form = 'I9'")
    con.execute(f"CREATE TABLE core.cartographie ({CARTO_COLS17})")
    row = lambda c, s, a: (c, "E", "F", "V", "D", None, None, None, None, None, None, None, None, None, None, None, s, a)  # noqa: E731
    ins = lambda t, rs: con.executemany(f"INSERT INTO {t} VALUES ({', '.join('?' * 18)})", rs)  # noqa: E731
    ins("core.cartographie", [row(f"I{i}", 2026, False) for i in range(10)] + [row("S0", 2026, True)] + [row(f"P{i}", 2026, True) for i in range(10)])
    if tables:
        con.execute("CREATE TABLE core.carto_nouvelle AS SELECT * FROM core.cartographie WHERE false")
        ins("core.carto_nouvelle", [row(f"I{i}", 2027, False) for i in range(8)] + [row(f"N{i}", 2027, False) for i in range(2)]
            + [row(f"P{i}", 2027, True) for i in range(n_app_new)] + ([row("S0", 2027, True)] if n_app_new >= 10 else []))
        con.execute("""CREATE TABLE meta.carto_suivi (session_nouvelle BIGINT, session_precedente BIGINT, initiales_connues BIGINT,
                       initiales_retrouvees BIGINT, app_connues BIGINT, app_retrouvees BIGINT)""")
        con.execute("ALTER TABLE core.carto_nouvelle ADD COLUMN etablissement_id_paysage VARCHAR")      # read by avant.py
        for col in ("fili", "cod_uai", "g_ea_lib_vx", "detail_forma"):
            con.execute(f"ALTER TABLE core.formation_year ADD COLUMN {col} VARCHAR")
        a_prev = 11                                    # P0..P9 and S0
        a_found = n_app_new + (1 if n_app_new >= 10 else 0)
        if counts:                                     # the switch read on given counts (exactly 90 %)
            a_prev, a_found = counts
        con.execute("INSERT INTO meta.carto_suivi VALUES (2027, 2026, 10, 8, ?, ?)", [a_prev, a_found])
    return con


def cv2_problems(CS_mod) -> list:
    bad = []
    for n_app, share, counts in ((9, 9 / 11, None), (10, 11 / 11, None), (9, 0.9, (10, 9))):
        con = warehouse(n_app, counts=counts)
        e = CS_mod.etat(con)
        on = share >= 0.9
        if not e["actif"] or e["session"] != 2027 or abs(e["initiales"] - 0.8) > 1e-9 or abs(e["apprentissage"] - share) > 1e-9:
            bad.append(f"etat {e}")
        if e["app_actif"] != on:
            bad.append(f"apprenticeship switch at {share:.3f}: {e['app_actif']}")
        newest = {r[0] for r in con.execute("SELECT cod_aff_form FROM core.carto_nouvelle").fetchall()}
        sies_i = {f"I{i}" for i in range(10)}
        want_ret = sorted((sies_i - newest) | ({"S0"} - newest if on else set()))
        if CS_mod.retirees(con, e) != want_ret:
            bad.append(f"retirees {CS_mod.retirees(con, e)} != {want_ret}")
        nouv = sorted(r[0] for r in CS_mod.nouvelles_rows(con, e))
        if nouv != ["N0", "N1"]:
            bad.append(f"nouvelles {nouv}")
        app = con.execute(CS_mod.app_rows_sql(e)).fetchall()
        codes = [r[0] for r in app]
        prev_app = {f"P{i}" for i in range(10)}
        want = sorted((newest & prev_app) | (set() if on else prev_app - newest))
        if sorted(codes) != want or len(codes) != len(set(codes)):
            bad.append(f"apprenticeship offers {sorted(codes)} != {want}")
        marked = sorted(r[0] for r in app if r[-1])
        if marked != ([] if on else sorted(prev_app - newest)):
            bad.append(f"pas_encore marks {marked}")
        for cod in ("P9", "P0", "I9"):
            want_pe = (not on) and cod in prev_app and cod not in newest
            if CS_mod.pas_encore(con, cod, e) != want_pe:
                bad.append(f"pas_encore({cod})")
        if CS_mod.dans(con, "I9", e) is not False or CS_mod.dans(con, "N0", e) is not True:
            bad.append("dans")
    none = warehouse(9, tables=False)
    e = CS_mod.etat(none)
    if e["actif"] or CS_mod.retirees(none) or CS_mod.nouvelles_rows(none) or CS_mod.dans(none, "I9") is not None:
        bad.append("a rule without the tables")
    return bad


@check("CV2 carte_suivie re-derived on crafted warehouses: shares, the 90 % switch, retired, new, waiting offers, no tables")
def cv2(c: Ctx):
    bad = cv2_problems(CS)
    return not bad, "; ".join(bad) or "every set re-derived"


@check("CV3 liste: absentes and presence follow the newest map, unchanged without the rule; Mon parcours, Plan B, Compléter read it")
def cv3(c: Ctx):
    from suptracker import liste as LI
    bad = []
    con = warehouse(9)
    a = LI.absentes(con)
    if a != {"carte_session": 2027, "session": 2025, "codes": ["I8", "I9"], "retirees": True, "avant": []}:
        bad.append(f"absentes {a}")
    p = LI.presence(con, "I9")
    if p != {"session": 2027, "dans": False, "retiree": True, "pas_encore": False, "apres": None}:
        bad.append(f"presence I9 {p}")
    p = LI.presence(con, "P9")
    if p != {"session": 2027, "dans": False, "retiree": False, "pas_encore": True, "apres": None}:
        bad.append(f"presence P9 {p}")
    if LI.presence(con, "I0")["dans"] is not True:
        bad.append("presence I0")
    old = warehouse(9, tables=False)
    a = LI.absentes(old)
    if a.get("retirees") or a["carte_session"] != 2026 or a["codes"] != []:
        bad.append(f"no rule: absentes {a}")
    if LI.presence(old, "I9") != {"session": 2026, "dans": True, "retiree": False, "pas_encore": False, "apres": None}:
        bad.append("no rule: presence")
    api = apitext.API.read_text(encoding="utf-8")
    body = api[api.find("def journey_stage2"):][:3000]
    if 'gone = set(CSV.retirees(_con().cursor()))' not in body or 'f.get("cod_aff_form") not in gone' not in body:
        bad.append("Mon parcours (/api/journey/stage2) does not drop the formations off the newest map")
    for f in ("planb.py", "voeux.py"):
        if 'LI.absentes(con)["codes"]' not in (ROOT / "suptracker" / f).read_text(encoding="utf-8"):
            bad.append(f"{f} no longer reads liste.absentes")
    return not bad, "; ".join(bad) or "absentes, presence, the year"


# ------------------------------------------------------------------ CV4: the real warehouse
@check("CV4 --real: no formation off the newest map in the layer, facets or Mon parcours; new ones listed once with no figure")
def cv4(c: Ctx):
    if not (c.real or c.db):
        return True, "skipped (no --real / --db)"
    from suptracker import carte as C
    path = c.db or str(ROOT / "data" / "suptracker.duckdb")
    con = duckdb.connect(path, read_only=True)
    e = CS.etat(con)
    if not e["actif"]:
        return True, f"rule not in force on {Path(path).name} (built before the 2027 map or before this PR): nothing to read"
    bad = []
    gone = set(CS.retirees(con, e))
    by, _, offre = C._layer(con)
    rows = [x for v in by.values() for x in v]
    leak = [x["cod_aff_form"] for x in rows if x["cod_aff_form"] in gone]
    if leak:
        bad.append(f"{len(leak)} retired in the layer")
    nouv = [x for x in rows if x.get("nouvelle")]
    want = {r[0] for r in CS.nouvelles_rows(con, e)}
    if sorted(x["cod_aff_form"] for x in nouv) != sorted(want):
        bad.append("new formations listed != the newest map's new codes (or twice)")
    if any(x.get("stats") is not False or x.get("taux_acces_ens") is not None or x.get("apprentissage") for x in nouv):
        bad.append("a new formation with a figure or filed as apprenticeship")
    waiting = [x for x in C.apprentissage(con) if x.get("pas_encore")]
    if e["app_actif"] and waiting:
        bad.append("waiting offers once the switch is on")
    if offre != e["session"]:
        bad.append(f"offers' session {offre}")
    n_facets = sum(d["n"] for d in C.facets(con)["diplomes"])
    if n_facets != len(rows):
        bad.append(f"facets count {n_facets} != layer {len(rows)}")
    return not bad, "; ".join(bad) or (f"{len(gone)} retired, {len(nouv)} new, {len(waiting)} waiting apprenticeship offers, "
                                        f"initial {e['initiales']:.1%}, apprenticeship {e['apprentissage']:.1%}")


# ------------------------------------------------------------------ CV5: the page
def sentences(t: str) -> list:
    return [s for s in re.split(r"(?<=[.!?])\s+", t) if s]


A_VERIFIER = "Elle a pu fermer, changer de nom ou être réorganisée. Demandez à l'établissement si elle est toujours proposée."


def page_problems(js: str) -> list:
    bad = []
    m = {k: re.search(rf"const {k} = \(session\) => `([^`]*)`;", js) for k in ("RETIREE_TXT", "PAS_ENCORE_TXT", "NOUVELLE_TXT")}
    if not all(m.values()):
        return ["the three texts are missing"]
    ret, pe, nv = (m[k].group(1).replace("${session}", "2027") for k in ("RETIREE_TXT", "PAS_ENCORE_TXT", "NOUVELLE_TXT"))
    if ret != f"Absente de la carte des formations Parcoursup 2027 : à vérifier. {A_VERIFIER}":
        bad.append("the owner's words on the page")
    if js.count(A_VERIFIER) != 4 or re.search(r"sans doute ferm", re.sub(r"(?m)^\s*//.*$", "", js)):
        bad.append(("not said the same way everywhere", js.count(A_VERIFIER)))
    if js.count("Elles ont pu fermer, changer de nom ou être réorganisées. Demandez aux établissements si elles sont toujours proposées.") != 1:
        bad.append("several vœux off the map: the same two sentences in the plural")
    if "fermée" in pe or "fermée" in nv:
        bad.append("« fermée » on a waiting offer or a new formation")
    for t in (ret, pe, nv):
        if any(len(s.split()) > 30 for s in sentences(t)) or re.search(r"\b(tu|ton|ta|tes)\b", t) or "chance" in t:
            bad.append(f"wording: {t[:60]}")
    if not re.search(r"ABS\.retirees \? `<span class=\"badge warnb\" title=\"\$\{esc\(RETIREE_TXT\(ABS\.session\)\)\}\">absente de la carte \$\{esc\(ABS\.session\)\} : à vérifier</span>", js):
        bad.append("the badge does not say the owner's words when the rule is in force")
    if "d.carte.retiree ? (d.carte.lps ? PARTIE_TXT : RETIREE_TXT)(d.carte.session) : d.carte.pas_encore ? PAS_ENCORE_TXT(d.carte.session)" not in js:
        bad.append("the formation page's note")
    if 'd.carte && d.carte.retiree && !voeux.has(r.cod_aff_form) ? "" : `${voeuButton(r.cod_aff_form, true)}`' not in js:
        bad.append("the add button on a retired page")
    card = js[js.find("function carteCard(f, ctx, pinned)"):]
    card = card[:card.find("\n}\n")]
    if '<p class="small muted">${esc(arriveeTxt(f, lastYear()))}</p>${avantFold(f.cod_aff_form)}`' not in card:
        bad.append("the new formation's note on its card")
    # audit 10, PR 2 (owner, 2026-12-24): a new formation joins Mes vœux and has its page (redteam_nouvelle.py); never the comparator
    if '${f.stats === false && f.nouvelle ? `${voeuButton(f.cod_aff_form, false, nom)}<a href="#/f/${esc(f.cod_aff_form)}"' not in card:
        bad.append("a new formation's card offers no vœu button or no page")
    if "carteFigures(f, ctx)" in card.split("f.stats === false && f.nouvelle ?")[1].split(": f.stats === false ?")[0]:
        bad.append("a figure on a new formation's card")
    if "(f.nouvelle ? arriveeBadge(f) :" not in card:
        bad.append("the new formation's badge")
    if 'nNew ? `${fmt(nNew)} sans chiffres du ministère` : ""' not in js or "nNoStat - nNew ? `${fmt(nNoStat - nNew)} en apprentissage sans chiffres`" not in js:
        bad.append("the count does not tell the new formations from the apprenticeship offers")
    if "retirees: !!d.retirees" not in js:
        bad.append("the page does not read the rule's flag")
    return bad


@check("CV5 the page: the owner's words, no figure or vœu button on a new formation, counts apart, retired page, wording")
def cv5(c: Ctx):
    bad = page_problems(APP.read_text(encoding="utf-8"))
    return not bad, "; ".join(bad) or "texts, badge, card, count, page"


# ------------------------------------------------------------------ CV8 (Codex on PR 288)
TYPES = [("Publics", "public", False), ("Privés en contrat avec l’Etat / EESC", "contrat", False),
         ("Privés sous contrat d'association", "contrat", False), ("Privés", "prive", True),
         ("Privés hors contrat", "prive", True), (None, None, False)]
APP_STATUT = {"Publics": "public", "Privés en contrat avec l’Etat / EESC": "contrat", "Privés sous contrat d'association": "contrat",
              "Privés": "prive_app", "Privés hors contrat": "prive_app", None: None}


def cv8_problems(CA) -> list:
    """A new INITIAL formation of the newest map reads its establishment as an initial formation does (a private one outside
    State contract is the fee-charging « prive », Plan B's rule); an apprenticeship offer keeps the free « prive_app »."""
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.formation_year (cod_aff_form VARCHAR, cod_uai VARCHAR, session INT, fili VARCHAR, apprentissage BOOLEAN,"
                " fil_lib_voe_acc VARCHAR, form_lib_voe_acc VARCHAR, lib_for_voe_ins VARCHAR, dep_lib VARCHAR, acad_mies VARCHAR)")
    con.execute("INSERT INTO core.formation_year VALUES ('1', 'U0', 2025, 'BTS', false, 'X', 'BTS', 'BTS', 'Rhône', 'Lyon')")
    con.execute("CREATE TABLE core.cartographie (cod_aff_form VARCHAR, etab_uai VARCHAR, type_formation VARCHAR, mention_lib VARCHAR)")
    saved = (CA.label_votes, CA.part_votes, CA.but_specialties)
    bad = []
    try:
        CA.label_votes, CA.part_votes, CA.but_specialties = (lambda _c: ({}, {})), (lambda _c: {}), (lambda _c: set())
        for app in (False, True):
            rows = [(f"N{i}", "E", "BTS - X", "Lyon", "Rhône", f"U{i}", 45.0, 5.0, tc, "BTS", "X", None, None, None, None, None, 2027, False)
                    for i, (tc, _s, _p) in enumerate(TYPES)]
            got = {r["cod_aff_form"]: (r["statut"], r["payant"], r["apprentissage"]) for r in CA._offres(con, rows, app=app)}
            for i, (tc, st, paid) in enumerate(TYPES):
                want = (APP_STATUT[tc], False, True) if app else (st, paid, False)
                if got.get(f"N{i}") != want:
                    bad.append((("apprenticeship" if app else "initial"), tc, got.get(f"N{i}"), want))
    finally:
        CA.label_votes, CA.part_votes, CA.but_specialties = saved
        con.close()
    return bad


@check("CV8 a new initial formation's establishment reads as an initial one (« Privés » = payant); apprenticeship stays free (Codex)")
def cv8(c: Ctx):
    from suptracker import carte as CA
    bad = cv8_problems(CA)
    return not bad, f"problems {bad}" if bad else "6 kinds x initial / apprenticeship, against the oracle"


# ------------------------------------------------------------------ CV9: the names a student reads
LABELS = [("L1 - Histoire,L1 - Sociologie", "Histoire / Sociologie"), ("L1 - Physique, chimie", "Physique, chimie"),
          ("L1 - Langues étrangères appliquées,L1 - Langues étrangères appliquées", "Langues étrangères appliquées"),
          ("BTS - Froid, climatisation et transition énergétique", "Froid, climatisation et transition énergétique"),
          ("L1 - Sciences de l'éducation et de la formation,D.E Educateur de Jeunes Enfants",
           "Sciences de l'éducation et de la formation / D.E Educateur de Jeunes Enfants"),
          ("D.E Infirmier", "D.E Infirmier"), ("CS - Première Main Haute Couture", "CS - Première Main Haute Couture"), (None, "")]
LAS, DL = "Licence Accès Santé (L.AS)", "Double licence"
# (name, the vote's reading) -> (diploma, mention) of a new formation
READ = [("Licence - Sciences pour la santé", (LAS, "Sciences pour la santé"), ("Licence", "Sciences pour la santé")),
        ("Licence - Droit - Accès Santé", (LAS, "Droit"), (LAS, "Droit")),
        ("Double licence - Histoire / Langues - Allemand", (DL, "Histoire / Langues - Parcours Mondes anglophones"), (DL, "Histoire / Langues")),
        ("Licence - Théâtre", None, ("Licence", "Théâtre")),
        ("Double licence - Sciences - Droit", (DL, "Sciences - Droit"), (DL, "Sciences - Droit"))]


def cv9_problems(CA) -> list:
    bad = [("label", a, CA.lib_carte(a)) for a, b in LABELS if CA.lib_carte(a) != b]
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.formation_year (cod_aff_form VARCHAR, cod_uai VARCHAR, session INT, fili VARCHAR, apprentissage BOOLEAN,"
                " fil_lib_voe_acc VARCHAR, form_lib_voe_acc VARCHAR, lib_for_voe_ins VARCHAR, dep_lib VARCHAR, acad_mies VARCHAR)")
    con.execute("CREATE TABLE core.cartographie (cod_aff_form VARCHAR, etab_uai VARCHAR, type_formation VARCHAR, mention_lib VARCHAR)")
    saved = (CA.label_votes, CA.part_votes, CA.but_specialties)
    try:
        CA.label_votes = lambda _c: ({(f"T{i}", "x"): r for i, (_n, r, _w) in enumerate(READ) if r}, {"Licence": "Licence"})
        CA.part_votes, CA.but_specialties = (lambda _c: {}), (lambda _c: set())
        rows = [(f"N{i}", "E", n, "Lyon", "Rhône", "U", 45.0, 5.0, "Publics", f"T{i}" if _r else "Licence", "x" if _r else "L1 - Théâtre", None, None, None, None, None, 2027, False)
                for i, (n, _r, _w) in enumerate(READ)]
        got = {r["cod_aff_form"]: (r["diplome"], r["mention"]) for r in CA._offres(con, rows, app=False)}
        bad += [("reading", n, got.get(f"N{i}")) for i, (n, _r, w) in enumerate(READ) if got.get(f"N{i}") != w]
    finally:
        CA.label_votes, CA.part_votes, CA.but_specialties = saved
        con.close()
    if CA._groupes(DL, "Histoire / Droit", None) != {"groupe": "Droit", "groupe2": "Histoire"} or CA._groupes("BTS", "X", None) != {"groupe": "X"}:
        bad.append(("groups", CA._groupes(DL, "Histoire / Droit", None)))
    return bad


@check("CV9 a new formation's names: no raw « L1 - » / « BTS - » label, no false L.AS, a double licence under its two disciplines only")
def cv9(c: Ctx):
    from suptracker import carte as CA
    bad = cv9_problems(CA)
    n = 0
    if c.real or c.db:
        con = duckdb.connect(c.db or str(ROOT / "data" / "suptracker.duckdb"), read_only=True)
        items = CA.nouvelles(con) + CA.apprentissage(con)
        n = len(items)
        bad += [("raw label", x["cod_aff_form"], x["mention"]) for x in items if re.search(r"(?:^|,)(?:L1|BTS[AM]?|BUT) - ", x["mention"] or "")]
        con.close()
    return not bad, f"problems {bad[:4]}" if bad else f"{len(LABELS)} labels, {len(READ)} readings, {n} real items"


# ------------------------------------------------------------------ CV10: where a new formation stands in a search
RANK_JS = """
const foldText = (s) => String(s || '').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase();
%s
const lieu = [{ type: 'lieu', value: 'Aix-en-Provence' }, { type: 'filiere', value: 'Licence' }];
process.stdout.write(JSON.stringify([
  carteMotsTapes({ terms: [['licence'], ['economie'], ['gestion']], interp: [] }),
  carteMotsTapes({ terms: [['licence'], ['aix'], ['en'], ['provence'], [' economie ', ' eco ']], interp: lieu }),
  carteMotsTapes({ terms: [] }),
  carteApres({ stats: false, nouvelle: true }, {}), carteApres({ stats: false, nouvelle: true }, null),
  carteApres({ stats: false }, {}), carteApres({ stats: true }, null)]));
"""
RANK_WANT = [3, 2, 0, False, True, True, False]


def cv10_problems(js: str) -> list:
    m = re.search(r"function carteMotsTapes\(kw\) \{.*?\n\}\nconst carteApres = [^\n]+\n", js, re.S)
    if not m:
        return ["ranking helpers not found"]
    r = nodefile.run(["node", "-e", RANK_JS % m.group(0)], capture_output=True, text=True, timeout=30)
    bad = [] if r.returncode == 0 and json.loads(r.stdout) == RANK_WANT else [("helpers", (r.stdout or r.stderr)[-200:])]
    if ".sort((a, b) => carteApres(a, kw) - carteApres(b, kw) ||" not in js:
        bad.append("the list does not read carteApres first")
    if "if (kw) { const n = carteMotsTapes(kw); kept.forEach((f) => { if (f.nouvelle) kw.mots.set(f.cod_aff_form, n); }); }" not in js:
        bad.append("a new formation's typed words not counted")
    return bad


@check("CV10 a typed search ranks a new formation by its words, among those with figures; without a keyword it stays after them")
def cv10(c: Ctx):
    if not shutil.which("node"):
        return True, "skipped (node not installed)"
    bad = cv10_problems(APP.read_text(encoding="utf-8"))
    return not bad, f"problems {bad}" if bad else "7 readings, the sort and the count wired"


# ------------------------------------------------------------------ CV11: the health studies start by the LPS from 2027
HEALTH = ("PASS", "L.AS", "LAS", "LPS", "médecine", "pharmacie", "dentaire", "sage-femme", "kiné", "licence portail santé")
LPS_NOMS = ("Licence Portail Santé - Droit", "Licence Portail Santé - Sciences de la vie")
SEO_PATH, PA_PATH, SE_PATH = (ROOT / "suptracker" / f"{n}.py" for n in ("seo", "parcours", "search"))


def _reads(S, q: str, nom: str) -> bool:
    text = f" {S.fold(nom)} "
    return all(any(a in text for a in g) for g in S.offer_terms(q))


def cv11_search(S) -> list:
    bad = [(q, n) for q in HEALTH for n in LPS_NOMS if not _reads(S, q, n)]
    bad += [(q, "reads another licence") for q in ("PASS", "médecine", "LPS") if _reads(S, q, "Licence - Droit")]
    if _reads(S, "PASS droit", LPS_NOMS[1]) or not _reads(S, "PASS droit", LPS_NOMS[0]):
        bad.append("« PASS droit » does not keep the discipline")
    for tag in ("t_pass", "t_las", "t_lps", "t_mmopk", "t_maieutique"):
        if not S.NOTES.get(tag, "").startswith("À la rentrée 2027, la Licence Portail Santé (LPS) remplace le PASS et les L.AS."):
            bad.append(("note", tag))
    kine = S.NOTES.get("t_kine", "")
    if not all(w in kine for w in ("Licence Portail Santé (LPS)", "STAPS ou biologie", "Vérifiez")) or "PASS" in kine:
        bad.append(("note", "t_kine"))
    return bad


def _lps_db():
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core; CREATE SCHEMA meta")
    con.execute("""CREATE TABLE core.formation_year (session INTEGER, cod_aff_form VARCHAR, fili VARCHAR, fil_lib_voe_acc VARCHAR,
        form_lib_voe_acc VARCHAR, lib_for_voe_ins VARCHAR, apprentissage BOOLEAN, capa_fin INTEGER)""")
    con.executemany("INSERT INTO core.formation_year VALUES (2025, ?, ?, ?, NULL, ?, false, ?)", [
        ("1", "PASS", "PASS", "PASS", 100), ("2", "Licence_Las", "Droit", "Licence - Droit", 50),
        ("3", "Licence", "STAPS", "Licence - STAPS", 200), ("4", "Licence", "STAPS", "Licence - STAPS", 30)])
    con.execute("CREATE TABLE core.carto_nouvelle (cod_aff_form VARCHAR, nom_long VARCHAR, apprentissage BOOLEAN, carto_session INTEGER)")
    con.executemany("INSERT INTO core.carto_nouvelle VALUES (?, ?, ?, 2027)", [
        ("3", "Licence - STAPS", False), ("10", "Licence Portail Santé - Droit", False), ("11", "Licence Portail Santé - Chimie", False), ("13", "Licence Portail Santé - Physique", False),
        ("12", "Licence Portail Santé - Chimie", True),
        # audit 10, PR 3: the teaching licence, a bilingual one, one more of its double diplomas, an apprenticeship one, a licence that only prepares it
        ("20", "Licence - Professorat des Ecoles", False), ("21", "Licence - Professorat des Ecoles - Bilingue Breton", False),
        ("22", "Licence - Double diplôme - Licence Professorat des Ecoles - DU Langue", False), ("23", "Licence - Professorat des Ecoles", True),
        ("24", "Licence - Lettres - Parcours Professorat des écoles", False), ("25", "CUPGE - Licence Professorat des Ecoles", False)])
    con.execute("CREATE TABLE core.cartographie AS SELECT * FROM core.carto_nouvelle WHERE false")
    con.execute("CREATE TABLE meta.carto_suivi AS SELECT 2027 a, 2026 b, 4 c, 1 d, 10 e, 5 f")
    con.execute("""CREATE TABLE core.parcours_entree (entree VARCHAR, libelle VARCHAR, kind VARCHAR, fili VARCHAR, n_formations INTEGER,
        places INTEGER, recherche VARCHAR)""")
    con.executemany("INSERT INTO core.parcours_entree VALUES (?, ?, 'programme', ?, ?, ?, ?)", [
        ("ps:PASS", "PASS", "PASS", 1, 100, "PASS"), ("ps:Licence_Las", "LAS", "Licence_Las", 1, 50, "LAS"),
        ("ps:Licence:STAPS", "STAPS", "Licence", 2, 230, "STAPS")])
    step = [{"id": "D1", "libelle": "diplôme", "niveau": "bac + 5"}]
    route = lambda k: {"entree": k, "etapes": step, "comment": "regle", "regle": "kine", "principale": True}  # noqa: E731
    con.execute("CREATE TABLE core.parcours_metier (met_id VARCHAR, statut VARCHAR, data VARCHAR)")
    con.execute("INSERT INTO core.parcours_metier VALUES ('MET.1', 'postbac', ?)", [json.dumps({
        "routes": [route("ps:PASS"), route("ps:Licence_Las"), route("ps:Licence:STAPS")],
        "regles": [{"id": "kine", "texte": "ancien texte PASS"}]})])
    cible = [{"id": "F1", "libelle": "master", "niveau": "bac + 5", "url": "https://x"}]
    for mid, acces in (("MET.2", "La licence professorat des écoles (ouverture rentrée 2026) prépare au métier."), ("MET.3", "Un master, puis le professorat des écoles.")):
        con.execute("INSERT INTO core.parcours_metier VALUES (?, 'hors_parcoursup', ?)", [mid, json.dumps({"routes": [], "cibles": cible, "acces": acces})])
    con.execute("CREATE TABLE core.onisep_link (for_id VARCHAR, cod_aff_form VARCHAR, session INTEGER)")
    con.execute("CREATE TABLE core.parcours_mesure AS SELECT 1 a_besoin, 1 couverts, 1.0 couverture")
    return con


def cv11_jobs(PA) -> list:
    con, bad = _lps_db(), []
    PA.entry_formations = lambda _c, key, _s: [["3"], ["4"]] if "STAPS" in key else [["1"]]
    try:
        got = PA.for_metier(con, "MET.1")
        rs = got["routes"]
        if [r["entree"] for r in rs] != ["carte:LPS", "ps:Licence:STAPS"]:
            bad.append(("routes", [r["entree"] for r in rs]))
        else:
            e, s = rs[0]["entree_info"], rs[1]["entree_info"]
            if (e["n_formations"], e["places"], e["carte_session"], rs[0]["principale"], rs[0]["formations"]) != (3, None, 2027, True, []):
                bad.append(("LPS route", e))
            if (s["n_formations"], s["places"], rs[1]["formations"]) != (2, 230, [["3"], ["4"]]):
                bad.append(("another route changed", s))
        if got["n_depart"] != 5:
            bad.append(("n_depart", got["n_depart"]))
        if "PASS" in json.dumps(got["regles"]):
            bad.append("the stored sentence still sends to PASS")
        PA._START.clear()
        starts = PA.start_counts(con)
        if starts["MET.1"][1] != got["n_depart"]:
            bad.append("the job list and the job page count differently")
        pe, autre = PA.for_metier(con, "MET.2"), PA.for_metier(con, "MET.3")
        r = (pe["routes"] or [{}])[0]
        if (pe["statut"], pe["n_depart"], r.get("entree"), r.get("comment")) != ("postbac", 3, "carte:LPE", "acces") or [x["libelle"] for x in r["etapes"]] != ["master"]:
            bad.append(("teaching licence route", pe["statut"], pe["n_depart"], r.get("entree")))
        if (autre["statut"], autre["routes"]) != ("hors_parcoursup", []) or starts["MET.2"] != ("postbac", 3) or starts["MET.3"] != ("hors_parcoursup", 0):
            bad.append(("a job whose text does not name the licence", autre["statut"], starts))
    finally:
        PA._START.clear()
        con.close()
    return bad


def cv11_seo(SEO) -> list:
    pages = {f: SEO.retiree_html({"retiree": 2027, "fili": f}) for f in ("PASS", "Licence_Las", "BTS")}
    bad = [f for f, h in pages.items() if "Absente de la carte des formations Parcoursup 2027" not in h or (f": à vérifier. {A_VERIFIER}" in h) != (f == "BTS") or "sans doute ferm" in h]
    bad += [(f, "its reason and the doubt together, or no way on") for f, h in pages.items() if f != "BTS" and ("à vérifier" in h or "toujours proposée" in h
                                                                                                        or not h.endswith("</a>. Demandez à votre université comment entrer dans ces études.</p>"))]
    bad += [(f, "LPS sentence") for f, h in pages.items() if ("remplace le PASS et les L.AS" in h and SEO.LPS_URL in h) != (f != "BTS")]
    if SEO.retiree_html({"retiree": None, "fili": "PASS"}):
        bad.append("a formation on the map says it left")
    if "{retiree_html(r)}" not in Path(SEO.__file__).read_text(encoding="utf-8"):
        bad.append("the page does not print it")
    return bad


def cv11_page(js: str) -> list:
    from suptracker import seo as SEO
    want = {"official address": f'const LPS_URL = "{SEO.LPS_URL}";', "search note": "kw.notes.map((n) => `<div class=\"info\">${lpsText(n)}</div>`)",
            "job sentence": ".map((t) => `<li>${lpsText(t)}</li>`)", "escaped": "const lpsText = (t) => `${esc(t)}",
            "no figure on the new route": "nouvelle voie, pas encore dans les chiffres du ministère", "search button": "carteUI.pendingQ = b.dataset.paQ"}
    return [k for k, w in want.items() if w.replace("d'admission", "d\\'admission") not in js and w not in js]


@check("CV11 health studies: PASS, L.AS, médecine… find the LPS, the job pages start by it, retired pages say it, official source linked")
def cv11(c: Ctx):
    from suptracker import parcours as PA, search as S, seo as SEO
    saved = PA.entry_formations
    try:
        bad = cv11_search(S) + cv11_jobs(PA)
    finally:
        PA.entry_formations = saved
    bad += cv11_seo(SEO) + cv11_page(APP.read_text(encoding="utf-8"))
    n = 0
    if c.real or c.db:
        con = duckdb.connect(c.db or str(ROOT / "data" / "suptracker.duckdb"), read_only=True)
        noms = [r[0] for r in con.execute("""SELECT nom_long FROM core.carto_nouvelle WHERE NOT coalesce(apprentissage, false)
            AND nom_long LIKE 'Licence Portail Santé%'""").fetchall()]
        n = len(noms)
        bad += [(q, sum(_reads(S, q, x) for x in noms), n) for q in HEALTH if not all(_reads(S, q, x) for x in noms)]
        gone = {f"/formation/{x}" for x in CS.retirees(con)}
        if gone & set(SEO.sitemap_entries(con)):
            bad.append("a retired formation in the sitemap")
        con.close()
    return not bad, f"problems {bad[:4]}" if bad else f"{len(HEALTH)} searches, 2 job routes, 3 public pages, {n} real LPS"


CV11_MUTANTS = [
    ("search", "the LPS out of the health words", '    ("t_lps t_pass t_las t_mmopk t_maieutique t_kine", "fil", r"licence portail sante"),\n', ""),
    ("search", "« L.AS » with a dot not read", '"l as": "t_las",', ""),
    ("search", "the old note back", '"t_pass": LPS_REMPLACE +', '"t_pass": ""  +'),
    ("parcours", "PASS and L.AS kept", "dict(x, entree=LPS_KEY) if x[\"entree\"] in LPS_REMPLACEES else x", "x"),
    ("parcours", "the job list counts PASS", "statut, routes = servies(statut, json.loads(data), neuves)", 'routes = json.loads(data)["routes"]'),
    ("parcours", "the LPS after the counted routes", 'routes.sort(key=lambda x: x["entree"] not in neuves)', "routes.sort(key=lambda x: 0)"),
    ("parcours", "every teaching word opens the licence", 'r"\\blicences? (?:de )?professorat des ecoles\\b"', 'r"professorat des ecoles"'),
    ("parcours", "the teaching licence never served", 'if LPE_KEY in neuves and', 'if False and'),
    ("parcours", "apprenticeship licences counted", "WHERE NOT coalesce(apprentissage, false)\n        AND regexp", "WHERE true\n        AND regexp"),
    ("parcours", "the stored sentence kept", 'dict(g, texte=RULE_TEXT.get(g["id"], g["texte"]))', "dict(g)"),
    ("seo", "retired public page silent", 'if not r.get("retiree"):', "if True:"),
    ("seo", "every retired page sent to the LPS", '''    if r.get("fili") in ("PASS", "Licence_Las"):
        return (f'<p class="warn">Absente''', '''    if True:
        return (f'<p class="warn">Absente'''),
    ("seo", "a former PASS told as any other", '''    if r.get("fili") in ("PASS", "Licence_Las"):
        return (f'<p class="warn">Absente''', '''    if False:
        return (f'<p class="warn">Absente'''),
    ("app", "note without its source", "${lpsText(n)}</div>", "${esc(n)}</div>"),
    ("app", "note not escaped", "const lpsText = (t) => `${esc(t)}", "const lpsText = (t) => `${t}"),
]


def cv11_missed() -> list:
    paths = {"search": (SE_PATH, cv11_search), "parcours": (PA_PATH, cv11_jobs), "seo": (SEO_PATH, cv11_seo)}
    missed, js = [], APP.read_text(encoding="utf-8")
    for where, name, a, b in CV11_MUTANTS:
        try:
            if where == "app":
                caught = js.count(a) == 1 and cv11_page(js.replace(a, b))
            else:
                caught = paths[where][1](load(paths[where][0], a, b, f"suptracker.{where}_mut11"))
        except RuntimeError:
            caught, name = False, f"{name} (anchor)"
        if not caught:
            missed.append(name)
    return missed


# ------------------------------------------------------------------ CV6: mutation test
PY_MUTANTS = [
    ("switch below 90 %", "SUIVI_APP_SHARE = 0.90", "SUIVI_APP_SHARE = 0.80"),
    ("switch strict", "app >= SUIVI_APP_SHARE", "app > SUIVI_APP_SHARE"),
    ("retirees take apprenticeship before the switch", 'app = "" if e["app_actif"] else', 'app = "" if True else'),
    ("the word in a label keeps a licence listed", '"AND NOT coalesce(f.apprentissage, false)"', '"AND NOT coalesce(f.apprentissage, false) AND f.lib_for_voe_ins NOT ILIKE \'%apprentissage%\'"'),
    ("retirees ignore the newest map", "AND f.cod_aff_form NOT IN (SELECT cod_aff_form FROM core.carto_nouvelle) ORDER BY 1",
     "ORDER BY 1"),
    ("new formations include apprenticeship", "WHERE NOT coalesce(c.apprentissage, false)\n", "WHERE true\n"),
    ("waiting offers never marked", "true AS pas_encore FROM core.cartographie", "false AS pas_encore FROM core.cartographie"),
    ("waiting offers kept after the switch", '    if e["app_actif"]:\n        return f"{new} ORDER BY 2, 1"', '    if False:\n        pass'),
    ("waiting offers duplicate the newest", " AND c.cod_aff_form NOT IN (SELECT cod_aff_form FROM core.carto_nouvelle)\")", "\")"),
]
HZ_MUTANTS = [
    ("coverage swaps initial and apprenticeship", "count(DISTINCT c) FILTER (WHERE NOT a), count(DISTINCT c) FILTER (WHERE NOT a AND",
     "count(DISTINCT c) FILTER (WHERE a), count(DISTINCT c) FILTER (WHERE a AND"),
    ("newest table holds every session", "f'WHERE {yr} = {int(s_new)}'", "'WHERE true'"),
    ("rule before 2027", "s_new < CARTO_GUARD_FROM:", "s_new < 2000:"),
]
CV9_MUTANTS = [
    ("raw labels back", '            m = lib_carte(fl)\n', '            m = fl\n'),
    ("a comma inside a name splits it", 'LAB_SPLIT = re.compile(r",(?=(?:L1|BTS|BTSA|BTSM|BUT) - |D\\.E )")', 'LAB_SPLIT = re.compile(r",")'),
    ("a false L.AS kept", 'if not app and d == "Licence Accès Santé (L.AS)" and', 'if False and'),
    ("another formation's parcours kept", 'if not app and d == "Double licence" and', 'if False and'),
    ("one discipline only", '**({"groupe2": gs[1]} if len(gs) > 1 else {})', '**{}'),
]
CA_MUTANTS = [
    ("new initial formations read as apprenticeship", '"statut": statut_carto(tc) if app else statut_initiale(tc),', '"statut": statut_carto(tc),'),
    ("new private initial formations not paid", '"payant": not app and statut_initiale(tc) == "prive",', '"payant": False,'),
    ("outside contract read as under contract", '    if "contrat" in t and "hors contrat" not in t:\n        return "contrat"\n    if t.startswith("Priv"):\n        return "prive"\n    return None\n\n\ndef _fold',
     '    if t.startswith("Priv"):\n        return "contrat"\n    return None\n\n\ndef _fold'),
]
JS_MUTANTS = [
    ("called closed again", "${session} : à vérifier. Elle a pu fermer", "${session} : formation sans doute fermée. Elle a pu fermer"),
    ("no vœu button on new formations", '${f.stats === false && f.nouvelle ? `${voeuButton(f.cod_aff_form, false, nom)}', '${f.stats === false && f.nouvelle ? `'),
    ("retired page keeps the add button", 'd.carte && d.carte.retiree && !voeux.has(r.cod_aff_form) ? "" : `${voeuButton', 'false ? "" : `${voeuButton'),
    ("new ones counted as apprenticeship", 'nNew ? `${fmt(nNew)} sans', 'false ? `${fmt(nNew)} sans'),
    ("flag dropped", "retirees: !!d.retirees", "retirees: false"),
]


CV10_MUTANTS = [
    ("new formations always last", "f.stats === false && !(kw && f.nouvelle)", "f.stats === false"),
    ("new formations first without a keyword", "f.stats === false && !(kw && f.nouvelle)", "f.stats === false && !f.nouvelle"),
    ("the place's words counted", "every((w) => place.has(w))", "every((w) => false)"),
    ("typed words not counted", "if (f.nouvelle) kw.mots.set(f.cod_aff_form, n);", "if (false) kw.mots.set(f.cod_aff_form, n);"),
]


def load(path: Path, a: str, b: str, name: str):
    src = path.read_text(encoding="utf-8")
    if src.count(a) != 1:
        raise RuntimeError(f"anchor not found once: {a[:60]}")
    m = types.ModuleType(name)
    m.__package__ = "suptracker"
    m.__file__ = str(path)
    sys.modules[name] = m                                  # a dataclass looks its module up by name
    try:
        exec(compile(src.replace(a, b), str(path), "exec"), m.__dict__)  # noqa: S102
    finally:
        del sys.modules[name]
    return m


@check("CV6 mutation test: seeded bugs in carte_suivie, build_carto_suivi and the page are each caught")
def cv6(c: Ctx):
    missed = []
    for name, a, b in PY_MUTANTS:
        if not cv2_problems(load(MOD, a, b, "suptracker.carte_suivie_mut")):
            missed.append(name)
    for name, a, b in HZ_MUTANTS:
        if not cv1_problems(load(HZ, a, b, "suptracker.harmonize_mut")):
            missed.append(name)
    for name, a, b in CA_MUTANTS:
        try:
            if not cv8_problems(load(CA_PATH, a, b, "suptracker.carte_mut")):
                missed.append(name)
        except RuntimeError:
            missed.append(f"{name} (anchor)")
    for name, a, b in CV9_MUTANTS:
        try:
            if not cv9_problems(load(CA_PATH, a, b, "suptracker.carte_mut9")):
                missed.append(name)
        except RuntimeError:
            missed.append(f"{name} (anchor)")
    js = APP.read_text(encoding="utf-8")
    for name, a, b in JS_MUTANTS:
        if js.count(a) != 1:
            missed.append(f"{name} (anchor)")
        elif not page_problems(js.replace(a, b)):
            missed.append(name)
    for name, a, b in CV10_MUTANTS if shutil.which("node") else []:
        if js.count(a) != 1:
            missed.append(f"{name} (anchor)")
        elif not cv10_problems(js.replace(a, b)):
            missed.append(name)
    missed += cv11_missed()
    n = len(CV11_MUTANTS) + len(CV10_MUTANTS) + len(PY_MUTANTS) + len(HZ_MUTANTS) + len(CA_MUTANTS) + len(CV9_MUTANTS) + len(JS_MUTANTS)
    return not missed, f"{n} mutants, missed {missed}" if missed else f"{n}/{n} mutants caught"


@check("CV7 docs: README section, memory rule, decision, test file and its CI duration")
def cv7(c: Ctx):
    bad = []
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if "redteam_carte_suivie.py" not in readme:
        bad.append("README")
    mem = memoire.texte()
    if "redteam_carte_suivie.py" not in mem:
        bad.append("memory rule")
    if "« Oui, remplace partout par le texte « à vérifier » »" not in (ROOT.parent / ".claude" / "decisions.md").read_text(encoding="utf-8"):
        bad.append("decision")
    if not (ROOT / "tests" / "test_carte_suivie.py").exists():
        bad.append("test file")
    if '"tests/test_carte_suivie.py"' not in (ROOT / "tests" / "durations.json").read_text(encoding="utf-8"):
        bad.append("durations.json")
    return not bad, "; ".join(bad) or "README, memory, decision, test, duration"


def run(real: bool = False, db: str | None = None) -> list[dict]:
    c = Ctx(real, db)
    out = []
    for name, fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"name": name, "ok": ok, "detail": detail})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--db", help="a warehouse file to read for CV4 (default with --real: data/suptracker.duckdb)")
    a = ap.parse_args(argv)
    res = run(a.real, a.db)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"])
        print("       " + str(r["detail"])[:600])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
