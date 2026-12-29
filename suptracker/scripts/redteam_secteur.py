"""Red team of audit 11, PR 2 (owner, 2026-12-25): the fiche's cap on the candidates of another sector, beside the zone.

    python scripts/redteam_secteur.py [--db data/suptracker.duckdb] [--real]

SE1 the cap: re-derived in plain SQL from the fiche's own lines (the maximum on candidates from outside the sector or the académie, the lowest
    when two are printed, none when the newest all-candidates rate is 100 %); a minimum, a boursier line or a bac line is never a cap
SE2 who is elsewhere: Paris, Créteil and Versailles are one, an unknown académie and a lycée abroad are never « elsewhere »; server = page
SE3 the zone keeps its category; a sécurité is never solid for a student from elsewhere, every other reliability is at most « moyenne »;
    nothing changes for the other formations, nor without an académie; Mes vœux's count follows; Plan B carries the cap
SE4 the page (Node): badge, sentence and reliability agree with the server; the figure is the fiche's; hostile values escaped; nothing
    is said to a student of the same académie; the map marks its rows itself (the académie is never sent with the map's zones)
SE6 the 50 % line on the ministry's own figures: under it the cap bites, at 50 % it rarely does
SE5 mutants, in memory
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import redteam_taux_suivant as TS  # noqa: E402  (node harness and the all-candidates rate in plain SQL)

APP = ROOT / "suptracker" / "static" / "app.js"
FILES = {k: ROOT / "suptracker" / f"{k}.py" for k in ("quotas", "journey", "planb", "voeux")}
IDF = {"Paris", "Créteil", "Versailles"}


def loin(a, moi) -> bool:
    """This file's own reading of « elsewhere »."""
    return bool(a) and bool(moi) and moi != "Etranger" and a != moi and not {a, moi} <= IDF


def oracle(con) -> dict:
    y = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    neuf = TS.tous(con, y + 1)
    off = dict(con.execute("SELECT cod_aff_form, taux_acces_ens FROM core.formation_year WHERE session = ?", [y]).fetchall())
    out: dict = {}
    for cod, taux, qui, sens in con.execute("SELECT cod_aff_form, taux, qui, sens FROM core.fiche_quota").fetchall():
        if sens != "maximum" or not re.search(r"hors du secteur|résidents dans l'académie", qui or ""):
            continue
        if taux >= 50:                         # rarely bites: see SE6
            continue
        r = neuf.get(cod, off.get(cod))
        if r is not None and r >= 100:
            continue
        out[cod] = min(out.get(cod, 101), taux)
    return out


def mini():
    """A tiny warehouse with the lines a reader could confuse."""
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core; CREATE TABLE core.formation_year (cod_aff_form VARCHAR, session INTEGER, taux_acces_ens DOUBLE)")
    con.execute("CREATE TABLE core.rapport (cod_aff_form VARCHAR, session INTEGER, confirmes INTEGER, en_position INTEGER)")
    con.execute("CREATE TABLE core.fiche_quota (cod_aff_form VARCHAR, taux DOUBLE, annee INTEGER, qui VARCHAR, sens VARCHAR)")
    sect, acad = "candidats ayant leur résidence hors du secteur géographique de référence", "candidats non résidents dans l'académie"
    con.executemany("INSERT INTO core.fiche_quota VALUES (?, ?, 2026, ?, ?)", [
        ("cap", 5, sect, "maximum"), ("large", 50, sect, "maximum"), ("aca", 20, acad, "maximum"), ("two", 30, sect, "maximum"), ("two", 10, acad, "maximum"), ("full", 5, sect, "maximum"),
        ("fullnew", 5, sect, "maximum"), ("notfull", 5, sect, "maximum"), ("bours", 9, "lycéens boursiers", "minimum"), ("bmax", 9, "lycéens boursiers", "maximum"),
        ("smin", 9, sect, "minimum"), ("norate", 7, sect, "maximum")])
    con.executemany("INSERT INTO core.formation_year VALUES (?, 2025, ?)", [("cap", 60), ("large", 60), ("aca", 60), ("two", 60), ("full", 100), ("fullnew", 80), ("notfull", 100),
                                                                          ("bours", 60), ("bmax", 60), ("smin", 60), ("norate", None)])
    con.executemany("INSERT INTO core.rapport VALUES (?, 2026, 100, ?)", [("fullnew", 100), ("notfull", 90)])
    return con


def se1(QU, con=None) -> list:
    m = mini()
    got = {k: (v["taux"], v["qui"], v["annee"]) for k, v in QU.plafonds(m, [r[0] for r in m.execute("SELECT cod_aff_form FROM core.formation_year").fetchall()]).items()}
    want = {"cap": (5.0, "secteur", 2026), "aca": (20.0, "academie", 2026), "two": (10.0, "academie", 2026), "notfull": (5.0, "secteur", 2026), "norate": (7.0, "secteur", 2026)}
    bad = [] if got == want else [(got, want)]
    if QU.plafonds(duckdb.connect(), ["cap"]) or QU.plafonds(m, []):
        bad.append("no table, no code: no cap")
    if con is not None:
        o = oracle(con)
        g = {k: v["taux"] for k, v in QU.plafonds(con, [r[0] for r in con.execute("SELECT DISTINCT cod_aff_form FROM core.fiche_quota").fetchall()]).items()}
        if g != o or len(o) < 500:
            bad.append(("real caps", len(g), len(o), [k for k in {*g, *o} if g.get(k) != o.get(k)][:3]))
    return bad


PAIRES = [("Paris", "Créteil"), ("Versailles", "Paris"), ("Paris", "Lille"), ("Lille", "Paris"), ("Lille", "Lille"), ("Lille", None), ("Lille", ""), (None, "Lille"),
          ("Lille", "Etranger"), ("Créteil", "Créteil"), ("Corse", "Nice")]


def se2(QU, js: str) -> list:
    page = TS.node(js, ["IDF_ACADS", "ailleurs"], f"{json.dumps(PAIRES)}.map(([a, b]) => ailleurs(a, b))")
    return [(p, QU.ailleurs(*p), w) for p, w in zip(PAIRES, page) if QU.ailleurs(*p) != loin(*p) or w != loin(*p)]


def se3(con, J, VX, PB) -> tuple[list, str]:
    bad, n, otees = [], 0, 0
    caps = oracle(con)
    types_ = [t for (t,) in con.execute("""SELECT r.spe_type_key FROM core.fiche_quota k JOIN core.taxonomy_link l ON l.cod_aff_form = k.cod_aff_form
        JOIN core.taxonomy_rule r USING (rule_id) WHERE k.sens = 'maximum' AND r.spe_type_key IS NOT NULL GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 3""").fetchall()]
    for serie, dkey in (("bg", J.doublette_key("MATHS", "PC")), ("bt", None), ("bp", None)):
        for t in types_:
            sans = {f["cod_aff_form"]: f for f in J.stage2(con, dkey, "ab", t, None, serie=serie)["formations"]}
            for moi in ("Lille", "Créteil"):
                for f in J.stage2(con, dkey, "ab", t, moi, serie=serie)["formations"]:
                    c, g = f["cod_aff_form"], sans[f["cod_aff_form"]]
                    hs = c in caps and loin(f["academie"], moi)
                    n += 1
                    if f["hors_secteur"] != hs or (f["plafond"] or {}).get("taux") != caps.get(c) or f["lec"]["sect"] != hs or g["hors_secteur"]:
                        bad.append((c, moi, "the mark", f["hors_secteur"], f["plafond"]))
                    if f["zone"] == "ouvert":      # owner, 2026-12-26: « Accès très ouvert » needs the académie; never on a capped licence of another secteur
                        if hs or f["fiabilite"] is not None or not f["lec"]["ouv"]:
                            bad.append((c, moi, "« ouvert » out of its secteur"))
                        continue
                    if f["zone"] != g["zone"] or f["taux_zone"] != g["taux_zone"] or f["hesite"] != g["hesite"]:
                        bad.append((c, moi, "the category moved", g["zone"], f["zone"]))
                    want = "moyenne" if hs and g["fiabilite"] == "forte" else g["fiabilite"]
                    if f["fiabilite"] != want or f["uncertain"] != (g["uncertain"] or (hs and f["zone"] == "securite")):
                        bad.append((c, moi, "the reliability", g["fiabilite"], f["fiabilite"]))
                    otees += hs and g["fiabilite"] == "forte" and f["zone"] == "securite"
                    if hs and f["large"]:
                        bad.append((c, moi, "a large sécurité"))
    if not otees:
        bad.append("no solid sécurité lowered: the rule is never read")
    # Mes vœux and Plan B on one solid sécurité with a cap
    J0 = J.stage2(con, J.doublette_key("MATHS", "PC"), "ab", types_[0], None, serie="bg")["formations"]
    cas = [f for f in J0 if f["fiabilite"] == "forte" and f["zone"] == "securite" and loin(f["academie"], "Lille") and f["cod_aff_form"] in caps][:1]
    for f in cas:
        for moi, solide in ((None, 1), ("Lille", 0)):
            e = VX.evaluate(con, [f["cod_aff_form"]], serie="bg", dkey=J.doublette_key("MATHS", "PC"), mention="ab", academie=moi)
            v = e["voeux"][0]
            if VX.read_list(e["voeux"])["securite_sure"] != solide or bool(v["hors_secteur"]) != (not solide) or v["plafond"]["taux"] != caps[f["cod_aff_form"]]:
                bad.append(("Mes vœux", moi, v.get("fiabilite")))
            t = PB.plan_b(con, f["cod_aff_form"], serie="bg", dkey=J.doublette_key("MATHS", "PC"), mention="ab", academie=moi)["target"]
            if bool(t.get("hors_secteur")) != (not solide) or not t.get("plafond"):
                bad.append(("Plan B", moi, t.get("plafond")))
    if not cas:
        bad.append("no case for Mes vœux")
    return bad, f"{n} rows, {otees} solid sécurités lowered"


def se6(con) -> tuple[list, str]:
    """The 50 % line rests on what the ministry published: how often the admits from another académie come within a fifth of the cap,
    outside Île-de-France (there, « another académie » is not « another sector »), formations with 20 néo-bacheliers admitted or more."""
    r = dict(con.execute("""WITH q AS (SELECT cod_aff_form, min(taux) t FROM core.fiche_quota WHERE sens = 'maximum'
            AND regexp_matches(qui, 'hors du secteur|résidents dans l''académie') GROUP BY 1)
        SELECT q.t < 50, avg((100.0 * (f.acc_neobac - f.acc_aca_orig) / f.acc_neobac >= 0.8 * q.t)::INT) FROM q JOIN core.formation_year f USING (cod_aff_form)
        WHERE f.session = 2025 AND f.acc_neobac >= 20 AND f.taux_acces_ens < 100 AND f.acad_mies NOT IN ('Paris', 'Créteil', 'Versailles') GROUP BY 1""").fetchall())
    return ([] if r.get(True, 0) > 0.5 and r.get(False, 1) < 0.2 else [r]), f"under 50 %: {r.get(True, 0):.0%} near the cap, at 50 %: {r.get(False, 1):.0%}"


def se4(js: str) -> list:
    bad = []
    noms = ["esc", "fmt", "isNum", "ZONE_RULES", "tauxZone", "FIAB_ZONES", "presSeuil", "sautDe", "fiabiliteOf", "plafondTxt", "secteurBadge"]
    o = TS.node(js, noms, """{ f: [{ zone: "securite", hors_secteur: true }, { zone: "cible", hors_secteur: true }, { zone: "cible" }, { zone: "securite", hesite: true, hors_secteur: true },
        { zone: "indetermine", hors_secteur: true }].map(fiabiliteOf),
        t: [plafondTxt({ taux: 5, annee: 2026, qui: "secteur" }), plafondTxt({ taux: 12.5, qui: "academie" })],
        b: secteurBadge({ taux: 5, annee: '"><img src=x>', qui: "secteur" }) }""")
    if o["f"] != ["moyenne", "moyenne", "forte", "faible", None]:
        bad.append(("reliability", o["f"]))
    if o["t"] != ["La fiche Parcoursup limite à 5 % en 2026 la part des candidats venant d'un autre secteur.",
                  "La fiche Parcoursup limite à 12,5 % la part des candidats venant d'une autre académie."]:
        bad.append(("the sentence", o["t"]))
    if "<img" in o["b"] or "5&nbsp;% au plus" not in o["b"] or "autre secteur" not in o["b"]:
        bad.append(("the badge", o["b"]))
    top = lambda n: TS.top(js, n)  # noqa: E731
    for ou, quoi in ((top("zoneBadgeOf"), "f.hors_secteur && f.plafond && READ_ZONES.includes(f.zone) ? secteurBadge(f.plafond)"),
                     (top("lire"), "(L.une || L.route || L.sect) && zone === \"securite\""), (top("zoneWhyData"), 'L.sect && c.zone === "securite") unc = "secteur"'),
                     (top("zoneWhyHtml"), "x.sect && x.sect.hors"), (top("zoneWhyHtml"), "x.sect && x.sect.inconnu"), (top("fillZoneTile"), "target.hors_secteur && target.plafond && z"),
                     (top("carteCard"), "hors_secteur: f.hors_secteur, plafond: f.plafond"),
                     (js, "f.hors_secteur = ok && !!f.zone && !!f.plafond && ailleurs(f.academie, VP.academie);"),
                     (js, 'if (f.hors_secteur && f.zone === "securite") { f.uncertain = true; f.large = false; }')):
        if quoi not in ou:
            bad.append(("the page does not say it", quoi[:70]))
    for m in re.finditer(r"/api/carte/zones\?[^`]*`", js):
        if "academie" in m.group(0):
            bad.append("the académie is sent with the map's zones")
    return bad


MPY = [
    ("quotas", "a minimum read as a cap", "q.sens = 'maximum' AND ", ""), ("quotas", "every line is a cap", "AND (q.qui ILIKE '%hors du secteur%' OR q.qui ILIKE '%dans l''académie%')", ""),
    ("quotas", "a wide cap counted", "AND q.taux < ? ", "AND ? > 0 "), ("quotas", "the highest of two", "q.taux DESC", "q.taux ASC"), ("quotas", "a full call kept", "dernier is None or dernier < 100", "True"),
    ("quotas", "last year's rate first", 'tous[cod]["taux"] if cod in tous else off', "off"), ("quotas", "Île-de-France split", "formation in ILE_DE_FRANCE and eleve in ILE_DE_FRANCE", "False"),
    ("quotas", "a lycée abroad is elsewhere", ' or eleve == "Etranger"', ""),
    ("journey", "a solid sécurité kept", 'or x["lec"]["route"] or x["hors_secteur"])', 'or x["lec"]["route"])'),
    ("journey", "reliability untouched", "or small_cohort or hors_secteur or pres else", "or small_cohort or pres else"),
    ("journey", "everyone from elsewhere", 'bool(x["plafond"]) and QU.ailleurs(x["academie"], academie)', 'bool(x["plafond"])'),
    ("journey", "the page's ingredient lost", '"sect": x["hors_secteur"],', '"sect": False,'),
    ("planb", "Plan B without the cap", '"zero_publie", "plafond", "hors_secteur")', '"zero_publie")'), ("voeux", "Mes vœux without the cap", '"plafond", "hors_secteur",', ""),
]
MJS = [
    ("strong for everyone", "|| f.small_cohort || f.hors_secteur || presSeuil(f) ||", "|| f.small_cohort || presSeuil(f) ||"), ("Île-de-France split on the page", "!(IDF_ACADS.includes(a) && IDF_ACADS.includes(moi))", "true"),
    ("abroad is elsewhere on the page", ' && moi !== "Etranger"', ""), ("unescaped", 'title="${esc(`${plafondTxt(c)} Votre', 'title="${(`${plafondTxt(c)} Votre'),
    ("the average forgets the cap", "(L.une || L.route || L.sect)", "(L.une || L.route)"), ("the map forgets the solid rule", 'if (f.hors_secteur && f.zone === "securite")', "if (false)"),
    ("the year dropped", '${c.annee ? `en ${c.annee} ` : ""}la part', "la part"),
]


def patched(name: str, src: str):
    m = types.ModuleType(f"suptracker.{name}_se")
    m.__package__, m.__file__ = "suptracker", str(FILES[name])
    sys.modules[m.__name__] = m
    try:
        exec(compile(src, str(FILES[name]), "exec"), m.__dict__)  # noqa: S102
    finally:
        del sys.modules[m.__name__]
    return m


def run(db: Path, real: bool) -> list[dict]:
    from suptracker import journey as J
    from suptracker import planb as PB
    from suptracker import quotas as QU
    from suptracker import voeux as VX
    js, src = APP.read_text(encoding="utf-8"), {k: p.read_text(encoding="utf-8") for k, p in FILES.items()}
    con = duckdb.connect(str(db), read_only=True) if real else None
    try:
        res = [("SE1", se1(QU, con), ""), ("SE2", se2(QU, js), ""), ("SE4", se4(js), "")]
        if real:
            res += [("SE3", *se3(con, J, VX, PB)), ("SE6", *se6(con))]
        manques, n = [], 0
        for mod, nom, a, b in MPY:
            if src[mod].count(a) != 1:
                manques.append((nom, f"anchor ×{src[mod].count(a)}"))
                continue
            if mod != "quotas" and not real:
                continue
            n += 1
            try:
                m = patched(mod, src[mod].replace(a, b))
                vu = bool(se1(m) or se2(m, js)) if mod == "quotas" else bool(se3(con, m if mod == "journey" else J, m if mod == "voeux" else VX, m if mod == "planb" else PB)[0])
            except Exception:  # noqa: BLE001 - a crash is a catch
                vu = True
            if not vu:
                manques.append((nom, "missed"))
        for nom, a, b in MJS:
            n += 1
            if js.count(a) != 1:
                manques.append((nom, f"anchor ×{js.count(a)}"))
                continue
            m = js.replace(a, b)
            if not (se4(m) or se2(QU, m)):
                manques.append((nom, "missed"))
        res.append(("SE5 mutants", manques, f"{n} tried"))
        return [{"check": k, "ok": not bad, "detail": f"{txt} {bad[:3]}"} for k, bad, txt in res]
    finally:
        if con:
            con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
