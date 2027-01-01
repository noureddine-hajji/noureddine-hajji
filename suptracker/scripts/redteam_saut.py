"""Red team: no « fiabilité forte » on a « cible » or an « ambitieux » whose published rate changed band in one year (owner, 28 December 2026).

6438 (BTS, Vannes) called 8 % of the bacs pros in 2025, 37 % in 2026: its « Vœu cible » read « fiabilité : forte ».

  SA1 (--real) every formation, four profiles: the flag re-derived here from the fiches' own rows; a flagged « cible » / « ambitieux » is never
      « forte », every other row keeps its reliability, and no zone, no « sécurité » and no « incertain » moves
  SA2 (--real) the reason, on the ministry's rates: a rate of 30 to 70 % stayed there a year later less often when the year before was outside
  SA3 the page reads the same: the badge with and without an average, the map's compact answer (the server's bit is the page's bit)
  SA4 words: the two published rates and their years, the threshold(s) crossed, never « 0 % », never a chance; at most 30 words a sentence
  SA5 wiring: Mes vœux and Plan B carry the two rates, « Pourquoi cette zone ? » quotes them, the definition says it
  SA6 mutants, in memory

Run: python scripts/redteam_saut.py [--real]
"""
from __future__ import annotations

import argparse
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from redteam_audit8g import node, top  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"
FICHIERS = {k: ROOT / "suptracker" / v for k, v in {"js": "static/app.js", "jpy": "journey.py", "carte": "carte.py", "voeux": "voeux.py", "planb": "planb.py"}.items()}
PROFILS = (("bp", "ab", None), ("bt", "b", None), ("bg", "ab", "MATHS+PC"), ("bg", "b", "HGGSP+SES"))
LIRE = ("isNum", "ZONE_RULES", "FIAB_ZONES", "MIN_BOUNDS_N", "BANDS", "BAND_SIGMA", "erf", "withinBand", "wilsonCI", "zoneOf", "classifyZone", "isLarge", "seriesPos", "lecAt", "lire", "presSeuilDe",
        "tauxZone", "presSeuil", "sautDe", "fiabiliteOf")
MOTS = ("isNum", "fmt", "pct1", "ZONE_RULES", "sautTxt")


def module(src: str, nom: str):
    m = types.ModuleType("suptracker.saut_mut")
    m.__package__, m.__file__ = "suptracker", str(FICHIERS["jpy"])
    sys.modules["suptracker.saut_mut"] = m
    exec(compile(src, nom, "exec"), m.__dict__)  # noqa: S102  (our own source, mutated in memory)
    return m


def bande(t: float) -> str:
    return "bas" if t < 30 else "milieu" if t < 70 else "haut"


def attendu(con, serie: str) -> dict:
    """The fiches' own rows: 2026 as the zones read it (a rate, or nought or one proposal), 2025 as published and equal to the ministry's
    candidates, 20 candidates at both, the ministry's campaign with at least one proposal."""
    zero = {c for (c,) in con.execute(f"SELECT cod_aff_form FROM core.formation_year WHERE session = 2025 AND prop_tot_{serie} = 0").fetchall()}
    r = {}
    for c, a, n, t, p, ok in con.execute("SELECT cod_aff_form, annee, candidats, taux, propositions, concorde FROM core.fiche_profil WHERE bac = ? AND candidats >= 20", [serie]).fetchall():
        if a == 2025 and t is not None and ok is True and c not in zero:
            r.setdefault(c, {})[2025] = t
        if a == 2026 and (t is not None or (p is not None and p <= 1)):
            r.setdefault(c, {})[2026] = t if t is not None else 100 * p // n
    return {c for c, v in r.items() if len(v) == 2 and bande(v[2025]) != bande(v[2026])}


def lignes(J, con, serie, mention, paire, **k):
    types_ = [r[0] for r in con.execute("SELECT DISTINCT spe_type_key FROM core.taxonomy_rule").fetchall() if r[0]]
    cods = [r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchall()]
    return J.stage2(con, paire, mention, J.SANS_TYPE, serie=serie, only=cods, types=[*types_, J.SANS_TYPE], limit=99999, villes=False, **k)["formations"]


def sa1(s: dict, real: bool, profils=PROFILS) -> list:
    if not real:
        return []
    import duckdb
    J, con, bad = module(s["jpy"], "journey"), duckdb.connect(str(DB), read_only=True), []
    for serie, mention, paire in profils:
        want, n = attendu(con, serie), 0
        for f in lignes(J, con, serie, mention, paire):
            c, z = f["cod_aff_form"], f["zone"]
            if f["lec"]["saut"] != (c in want) or bool(f.get("saut")) != f["lec"]["saut"]:
                bad.append((serie, c, "flag", f["lec"]["saut"], c in want))
            vise = z in ("cible", "ambitieux") and c in want
            n += vise
            sans = J.fiabilite(z, f["hesite"], f["uncertain"], f["small_cohort"], f["hors_secteur"], f["pres_seuil"])      # pres_seuil: written again in redteam_fiabilite FB1 and FB6
            if f["fiabilite"] != ("moyenne" if vise and sans == "forte" else sans):
                bad.append((serie, c, z, sans, f["fiabilite"]))
        if n < 300:
            bad.append((serie, "too few cases", n))
    con.close()
    return bad[:8]


def sa2(real: bool) -> list:
    if not real:
        return []
    import duckdb
    con = duckdb.connect(str(DB), read_only=True)
    r = dict((k, (n, m)) for k, n, m in con.execute("""WITH y AS (SELECT cod_aff_form c, session s, taux_acces_ens t FROM core.formation_year WHERE taux_acces_ens IS NOT NULL)
        SELECT a.t >= 30 AND a.t < 70, count(*), avg(CASE WHEN d.t >= 30 AND d.t < 70 THEN 1.0 ELSE 0 END) FROM y a JOIN y b ON b.c = a.c AND b.s = a.s + 1 JOIN y d ON d.c = a.c AND d.s = a.s + 2
        WHERE b.t >= 35 AND b.t < 65 GROUP BY 1""").fetchall())
    # the same under 25 % (« ambitieux »): was the year before under 30 % too?
    b = dict((k, (n, m)) for k, n, m in con.execute("""WITH y AS (SELECT cod_aff_form c, session s, taux_acces_ens t FROM core.formation_year WHERE taux_acces_ens IS NOT NULL)
        SELECT a.t < 30, count(*), avg(CASE WHEN d.t < 30 THEN 1.0 ELSE 0 END) FROM y a JOIN y b ON b.c = a.c AND b.s = a.s + 1 JOIN y d ON d.c = a.c AND d.s = a.s + 2
        WHERE b.t < 25 GROUP BY 1""").fetchall())
    con.close()
    return [x for x in (r, b) if not (min(x[True][0], x[False][0]) > 100 and x[True][1] - x[False][1] > 0.15)]


def sa3(s: dict) -> list:
    base = {"n": 200, "kt": 60, "kb": 30, "s": [], "ferme": False, "rare": False, "une": False, "route": False, "spe": False, "sect": False, "chez": False, "fragile": False, "ouv": False,
            "bac": False, "bas": False, "muet": False}
    cas = [(t, saut) for t in (12.0, 50.0, 20.0, 85.0) for saut in (False, True)]
    out = node(s["js"], LIRE, """IN.map(([L, t]) => { const plat = { zone: zoneOf(t, L.kt / L.n), taux_zone: t, lec: L }, m = lire(L, t, "ab", 12.9, true);
        return [plat.zone, fiabiliteOf(plat), m.zone, m.uncertain, fiabiliteOf({ ...plat, ...m }), presSeuil({ ...plat, ...m })]; })""", [[{**base, "saut": saut}, t] for t, saut in cas])
    bad = []
    for (t, saut), (z, fi, zm, unc, fm, pm) in zip(cas, out):
        if z not in ("cible", "ambitieux") or fi != ("moyenne" if saut else "forte") or fm == "forte" and saut or not saut and not unc and not pm and fm != "forte":
            bad.append((t, saut, z, fi, zm, fm))
    # a « sécurité » and a « hors profil » keep their own rules
    autres = node(s["js"], LIRE, "IN.map((f) => fiabiliteOf(f))", [{"zone": z, "taux_zone": 95.0, "lec": {**base, "saut": True}} for z in ("securite", "hors_profil")])
    if autres != ["forte", "forte"]:
        bad.append(("another zone moved", autres))
    # the map: the server writes the bit the page reads; a card has no rate of its own, `proches` says it
    C = module(s["carte"], "carte")
    F = {"taux_acces_ens": 50.0, "taux_zone": 50.0}
    d = {"petites": [], "sans_chiffres": [], "tous": [], "zeros": {}, "lectures": {str(100 + i): {**F, "lec": {**base, "s": [], k: True} if k else {**base, "saut": False}} for i, k in enumerate((*C.LEC_DRAPEAUX, None))}}
    for x in d["lectures"].values():
        x["lec"].setdefault("saut", False)
    lu = node(s["js"], ("LEC_DRAPEAUX", "lecturesDe"), "lecturesDe(IN).lectures", C.colonnes(d))
    for c, x in d["lectures"].items():
        if any(lu[c]["lec"][k] != x["lec"][k] for k in C.LEC_DRAPEAUX):
            bad.append(("bit", c))
    if node(s["js"], ("LEC_DRAPEAUX",), "LEC_DRAPEAUX") != list(C.LEC_DRAPEAUX):
        bad.append("the two lists of flags")
    carte = node(s["js"], (*LIRE, "carteZonesLocal"), """carteZonesLocal(IN, {}).proches""".replace("carteZonesLocal(IN", "(globalThis.lectureOf = () => ({ band: 'ab', g: 12.9 }), globalThis.vxProfile = () => ({ serie: 'bg' }), carteZonesLocal)(IN"),
                 {"lectures": {str(i): {**F, "lec": {**base, "kb": 10, "saut": i == 1}} for i in (1, 2)}})
    if carte != ["1"]:
        bad.append(("the map's list", carte))
    if '(f["lec"]["saut"] and f["zone"] in ("cible", "ambitieux"))' not in s["carte"]:
        bad.append("the server's own list for the map")
    return bad


def sa4(s: dict) -> list:
    cas = [({"taux": 37, "avant": 8, "session": 2026}, "bp", ("8 %", "37 %", "2025", "2026", "le repère de 30 %", "professionnels")),
           ({"taux": 12, "avant": 81, "session": 2026}, "bt", ("81 %", "12 %", "les repères de 30 % et de 70 %", "technologiques")),
           ({"taux": 0, "avant": 40, "session": 2026, "propositions": 0, "candidats": 83}, "bg", ("40 %", "2025", "le repère de 30 %", "généraux", "En 2026, aucun des 83 candidats n'a pu recevoir de proposition"), "voie"),
           ({"taux": 1, "avant": 40, "session": 2026, "propositions": 1, "candidats": 59}, "bt", ("En 2026, un seul candidat sur 59 a pu recevoir une proposition",), "voie"),
           ({"taux": 72, "avant": 66, "session": 2026}, "bg", ("le repère de 70 %",))]
    bad = []
    for (_x, _serie, mots, *_), t in zip(cas, node(s["js"], MOTS, "IN.map(([x, s, src]) => sautTxt(x, s, src).replace(/\\u00a0|\\u202f/g, ' '))", [[c[0], c[1], c[3] if len(c) > 3 else "fiche"] for c in cas])):
        if any(m not in t for m in mots) or re.search(r"(?<!\d)0 %|chance|garanti|probab|\btu\b|undefined|NaN", t) or any(len(p.split()) > 30 for p in re.split(r"[.?!:] ", t)):
            bad.append(t)
    if "candidats" in node(s["js"], MOTS, "sautTxt(IN, 'bg', 'fiche')", cas[2][0]):
        bad.append("said twice beside the fiche's own line")
    m = re.search(r'^  moyenne: "(.*)",$', s["js"], re.M)
    if not m or "de l'autre côté l'année d'avant" not in m.group(1) or any(len(p.split()) > 30 for p in re.split(r"[.?!:] ", m.group(1))):
        bad.append("the definition")
    return bad


def sa5(s: dict, real: bool) -> list:
    bad = []
    for k, w in (("js", "if (!x.unc && sautDe(f) && f.saut) more.push(sautTxt(f.saut, x.serie, x.src && x.src.source));"), ("js", "presSeuil(target) || sautDe(target)"),
                 ("voeux", '**({"saut": f["saut"]} if f.get("saut") else {})'), ("planb", 'v["saut"] = f["saut"]')):
        if s[k].count(w) != 1:
            bad.append((k, w))
    if real and not bad:
        import duckdb
        from suptracker import voeux as V
        con = duckdb.connect(str(DB), read_only=True)
        f = V.evaluate(con, ["6438"], serie="bp", mention="ab")["voeux"][0]
        # Plan B and « Compléter ma liste »: rows without `lec`, then with an average the page strips it (unpool): the badge drawn is the server's
        from suptracker import planb as PB, voeux as VX  # noqa: F401
        vues = [c for cible, serie, dk in (("11263", "bg", "MATHS+PC"), ("11432", "bg", "MATHS+PC"), ("15691", "bp", None), ("11432", "bp", None))
                for c in PB.plan_b(con, cible, serie=serie, dkey=dk, mention="ab")["alternatives"]]
        d = VX.completer(con, ["10845"], serie="bg", dkey="MATHS+PC", mention="ab")
        vues += [c for g in d["filieres"] for c in (*g["formations"], *g.get("atteignables", []))]
        vu = node(s["js"], LIRE, "IN.map((f) => fiabiliteOf(f))", [{k: v for k, v in c.items() if k != "lec"} for c in vues])
        n = sum(1 for c in vues if c.get("saut"))
        if n < 3 or any(a != c["fiabilite"] for a, c in zip(vu, vues)):
            bad.append(("Plan B, Compléter", n, [(c["cod_aff_form"], c["fiabilite"], a) for a, c in zip(vu, vues) if a != c["fiabilite"]][:4]))
        con.close()
        if f.get("saut") != {"taux": 37.0, "avant": 8.0, "session": 2026} or f["fiabilite"] != "moyenne" or not f["lec"]["saut"]:
            bad.append((f.get("saut"), f["fiabilite"]))
    return bad


MUTANTS = [
    ("SA1", "jpy", "the rule forgotten", 'or (x["lec"]["saut"] and x["zone"] in ("cible", "ambitieux"))', ""),
    ("SA1", "jpy", "a sécurité held back too", 'x["lec"]["saut"] and x["zone"] in ("cible", "ambitieux")', 'x["lec"]["saut"]'),
    ("SA1", "jpy", "the 2026 rate not read", "if annee > latest else PO.route(con, codes, serie, annee)", "if False else PO.route(con, codes, serie, annee)"),
    ("SA1", "jpy", "a line of the report against the fiche", 'if f.get("source", "fiche") == "fiche" and tranche', "if tranche"),
    ("SA1", "jpy", "the thresholds of the bands", 'return None if taux is None else 0 if taux < ZONE_RULES["ambitieux_access"]', "return None if taux is None else 0 if taux < 35"),
    ("SA3", "js", "the page's badge", " || sautDe(f) ? ", " ? "),
    ("SA3", "js", "every zone on the page", '&& (f.zone === "cible" || f.zone === "ambitieux");', ";"),
    ("SA3", "js", "another bit", "saut: !!(f & 512)", "saut: !!(f & 256)"),
    ("SA3", "js", "the map with an average", " || sautDe({ zone: r.zone, lec: x.lec })) proches", ") proches"),
    ("SA3", "carte", "the map without an average", ' or (f["lec"]["saut"] and f["zone"] in ("cible", "ambitieux"))', ""),
    ("SA5r", "js", "Plan B's rows, without `lec`", "(f.saut || (f.lec && f.lec.saut))", "(f.lec && f.lec.saut)"),
    ("SA4", "js", "the 2026 result unsaid", ' && src !== "fiche" ? ` En', ' && false ? ` En'),
    ("SA4", "js", "« 0 % » printed", "${isNum(s.propositions) ? `En", "${false ? `En"),
    ("SA4", "js", "the wrong threshold", "(s.avant < v) !== (s.taux < v)", "true"),
    ("SA4", "js", "the wrong year", "en ${s.session - 1} à", "en ${s.session} à"),
    ("SA5", "voeux", "Mes vœux without the two rates", ', **({"saut": f["saut"]} if f.get("saut") else {})', ""),
]


def run(real: bool = False) -> list[dict]:
    s, out = {k: p.read_text(encoding="utf-8") for k, p in FICHIERS.items()}, []

    def dit(nom, bad):
        out.append({"check": nom, "ok": not bad, "detail": str(bad)[:900]})
    dit("SA1 every formation, four profiles: the flag, the reliability, nothing else" + ("" if real else " (skipped: --real)"), sa1(s, real))
    dit("SA2 a rate that has just entered the middle band leaves it more often" + ("" if real else " (skipped: --real)"), sa2(real))
    dit("SA3 the page and the map read the same", sa3(s))
    dit("SA4 the words", sa4(s))
    dit("SA5 the two rates reach the pages that explain the zone", sa5(s, real))
    manque, vus = [], 0
    faits = {"SA1": lambda x: sa1(x, real, PROFILS[2:3]), "SA3": sa3, "SA4": sa4, "SA5": lambda x: sa5(x, False), "SA5r": lambda x: sa5(x, True)}
    for cible, ou, nom, a, b in MUTANTS:
        if s[ou].count(a) != 1:
            manque.append((nom, "anchor", s[ou].count(a)))
        elif cible in ("SA1", "SA5r") and not real:
            continue
        elif not faits[cible]({**s, ou: s[ou].replace(a, b)}):
            manque.append(nom)
        vus += 1
    dit(f"SA6 mutation test: {vus - len(manque)}/{vus} caught", manque)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    res = run(ap.parse_args().real)
    for x in res:
        print("PASS" if x["ok"] else "FAIL", x["check"], "" if x["ok"] else "\n       " + x["detail"])
    sys.exit(0 if all(x["ok"] for x in res) else 1)
