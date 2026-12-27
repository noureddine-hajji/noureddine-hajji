"""Red team of « how often a solid sécurité's rate held », per bac and type of formation (owner, 27 December 2026; tenue.py, META.tenue).

    python scripts/redteam_tenue.py [--real] [--db data/suptracker.duckdb]

TN1 --real: every served group re-derived here in plain Python (level 80, floor 70, 20 candidates at both ends, 5 admits, the latest
    transition, no pooled « Autres » line, 50 formations at least); the figures differ enough between groups to be worth saying
TN2 a crafted warehouse: only the last transition, small ends, few admits, the pooled line, a bac's rate never counted for another
TN3 the page: a sentence only beside a sécurité of « fiabilité : forte », for the source its zone reads; silent without a measure
TN4 words: rates of formations, never a chance; vouvoiement; at most 30 words; escaped; the same sentence in the panel
TN5 wiring: META, Mes vœux, the zone tile, « Pourquoi cette zone ? », the type of formation served; no page says « not yet measured »
TN6 mutants, in memory
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import types
from collections import defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
from redteam_audit8g import node, top  # noqa: E402

PY = ROOT / "suptracker" / "tenue.py"
APP = ROOT / "suptracker" / "static" / "app.js"
NOMS = ("META", "isNum", "fmt", "esc", "ZONE_RULES", "FIAB_ZONES", "presSeuil", "fiabiliteOf", "TENUE_FAM", "TENUE_TAUX", "tenueOf", "tenueHtml")
FAM = {"licence": {"Licence", "Licence_Las", "PASS"}, "bts": {"BTS"}, "but": {"BUT"}, "cpge": {"CPGE"}, "ifsi": {"IFSI"}, "ingenieur": {"Ecole d'Ingénieur"},
       "commerce": {"Ecole de Commerce"}, "efts": {"EFTS"}}
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db, real, js=None, py=None):
        self.db, self.real = db, real
        self.js, self.py = js or APP.read_text(encoding="utf-8"), py or PY.read_text(encoding="utf-8")

    def mod(self):
        m = types.ModuleType("suptracker.tenue")
        m.__package__, m.__file__ = "suptracker", str(PY)
        exec(compile(self.py, str(PY), "exec"), m.__dict__)  # noqa: S102  (our own source, mutated in memory)
        return m


def refait(con) -> dict:
    """The same groups, without the module's SQL."""
    an = con.execute("SELECT max(annee) FROM core.fiche_profil").fetchone()[0]
    adm = {(c, b): v for c, *x in con.execute("SELECT cod_aff_form, acc_bg, acc_bt, acc_bp FROM core.formation_year WHERE session = ?", [an - 1]).fetchall()
           for b, v in zip(("bg", "bt", "bp"), x)}
    fam = {c: next((k for k, v in FAM.items() if f in v), None) for c, f in con.execute("SELECT cod_aff_form, fili FROM core.formation_year WHERE session = ?", [an - 1]).fetchall()}
    lus = defaultdict(dict)
    for c, a, b, n, t in con.execute("SELECT cod_aff_form, annee, bac, candidats, taux FROM core.fiche_profil").fetchall():
        if n is not None and n >= 20 and t is not None:
            lus["fiche", c, b, ""][a] = t
    for c, a, b, lib, autres, n, k in con.execute("SELECT cod_aff_form, session, bac, libelle, autres, confirmes, en_position FROM core.rapport_doublette").fetchall():
        if not autres and n is not None and n >= 20 and k is not None and k <= n:
            lus["ligne", c, b, lib][a] = 100.0 * k / n
    g = defaultdict(lambda: [set(), 0, 0])
    for (src, c, b, _), t in lus.items():
        if an - 1 in t and an in t and t[an - 1] >= 80 and fam.get(c) and (adm.get((c, b)) or 0) >= 5:
            x = g[f"{b}|{src}|{fam[c]}"]
            x[0].add(c)
            x[1] += 1
            x[2] += t[an] >= 70
    return {"de": an - 1, "a": an, "lignes": {k: [len(x[0]), x[1], x[2]] for k, x in g.items() if len(x[0]) >= 50}}


@check("TN1 --real: every served group re-derived; the groups differ enough to be said apart")
def tn1(c: Ctx):
    if not c.real:
        return True, "needs --real"
    con = duckdb.connect(str(c.db), read_only=True)
    try:
        got, want = c.mod().mesure(con), refait(con)
    finally:
        con.close()
    bad = [] if got == want else [("differs", {k: (got["lignes"].get(k), want["lignes"].get(k)) for k in {*got["lignes"], *want["lignes"]} if got["lignes"].get(k) != want["lignes"].get(k)}, got["de"], want["de"])]
    parts = sorted(100 * x[2] / x[1] for x in got["lignes"].values())
    if len(parts) < 12 or parts[-1] - parts[0] < 15:
        bad.append(("one figure would do", parts))
    return not bad, f"{len(parts)} groups, from {parts[0]:.0f} to {parts[-1]:.0f} in 100; {str(bad)[:400]}"


def entrepot() -> duckdb.DuckDBPyConnection:
    k = duckdb.connect()
    k.execute("CREATE SCHEMA core")
    k.execute("CREATE TABLE core.fiche_profil (cod_aff_form VARCHAR, annee INT, bac VARCHAR, candidats INT, taux DOUBLE)")
    k.execute("CREATE TABLE core.rapport_doublette (cod_aff_form VARCHAR, session INT, bac VARCHAR, libelle VARCHAR, autres BOOLEAN, confirmes INT, en_position INT)")
    k.execute("CREATE TABLE core.formation_year (cod_aff_form VARCHAR, session INT, fili VARCHAR, acc_bg INT, acc_bt INT, acc_bp INT)")
    for i in range(60):
        c = f"b{i}"
        k.execute("INSERT INTO core.formation_year VALUES (?, 2025, 'BTS', 9, 9, 9), (?, 2024, 'BTS', 9, 9, 9)", [c, c])
        # 2024 -> 2025 all fall; 2025 -> 2026: 45 of 60 hold
        k.execute("INSERT INTO core.fiche_profil VALUES (?, 2024, 'bt', 50, 95), (?, 2025, 'bt', 50, 80), (?, 2026, 'bt', 50, ?)", [c, c, c, 70 if i < 45 else 69])
        k.execute("INSERT INTO core.rapport_doublette VALUES (?, 2025, 'bt', 'STI2D', false, 40, 40), (?, 2026, 'bt', 'STI2D', false, 40, ?)", [c, c, 40 if i < 30 else 10])
        k.execute("INSERT INTO core.rapport_doublette VALUES (?, 2025, 'bt', 'Autres', true, 40, 40), (?, 2026, 'bt', 'Autres', true, 40, 40)", [c, c])
    for i, (n0, n1, adm, t0) in enumerate([(19, 50, 9, 90), (50, 19, 9, 90), (50, 50, 4, 90), (50, 50, 9, 79.9)] * 15):       # none may count
        c = f"x{i}"
        k.execute("INSERT INTO core.formation_year VALUES (?, 2025, 'BTS', 9, ?, 9)", [c, adm])
        k.execute("INSERT INTO core.fiche_profil VALUES (?, 2025, 'bt', ?, ?), (?, 2026, 'bt', ?, 10)", [c, n0, t0, c, n1])
    for i in range(49):                                                                                    # one short of the floor
        k.execute("INSERT INTO core.formation_year VALUES (?, 2025, 'BUT', 9, 9, 9)", [f"u{i}"])
        k.execute("INSERT INTO core.fiche_profil VALUES (?, 2025, 'bg', 50, 90), (?, 2026, 'bg', 50, 90)", [f"u{i}", f"u{i}"])
    return k


@check("TN2 a crafted warehouse: the last transition alone, the floors, no pooled line")
def tn2(c: Ctx):
    k = entrepot()
    got = c.mod().mesure(k)
    k.execute("DELETE FROM core.fiche_profil WHERE annee = 2026")
    k.execute("DELETE FROM core.rapport_doublette")
    k.execute("DELETE FROM core.fiche_profil WHERE annee = 2024")
    vide = c.mod().mesure(k)
    k.close()
    want = {"de": 2025, "a": 2026, "lignes": {"bt|fiche|bts": [60, 60, 45], "bt|ligne|bts": [60, 60, 30]}}
    return got == want and vide is None, f"{got}; one campaign alone: {vide}"


META = {"tenue": {"de": 2025, "a": 2026, "lignes": {"bt|fiche|bts": [767, 767, 552], "bt|ligne|bts": [593, 658, 451], "bg|ligne|cpge": [303, 613, 588], "bp|fiche|bts": [60, 60, 0]}}}


def page(js, meta, expr, data):
    """The page's own functions, run apart with the answer of /api/meta they would read."""
    return node(f"const META = {json.dumps(meta)};\n" + js, NOMS, expr, data)


def vue(**kw) -> dict:
    return {"serie": "bt", "fili": "BTS", "zone": "securite", "uncertain": False, "hesite": False, "small_cohort": False, "taux_zone": 92, "taux_acces_ens": 92,
            "taux_zone_source": {"source": "fiche", "taux": 92, "session": 2026}, "lec": {}, **kw}


@check("TN3 the page: only beside a solid sécurité, for the source its zone reads; silent without a measure")
def tn3(c: Ctx):
    src = lambda s: {"source": s, "taux": 92, "session": 2026}  # noqa: E731
    dits = [(vue(), "72 sur 100", "des bacs technologiques"), (vue(taux_zone_source=src("voie")), "69 sur 100", "d'une série"),
            (vue(serie="bg", fili="CPGE", taux_zone_source=src("paire")), "96 sur 100", "d'une paire de spécialités"), (vue(serie="bp"), "0 sur 100", "des bacs professionnels")]
    muets = [vue(zone="cible"), vue(uncertain=True), vue(small_cohort=True), vue(hors_carte=2027), vue(absente_carte=True), vue(fili="Autre formation"), vue(fili=None),
             vue(serie="bg"), vue(taux_zone_source=None), vue(taux_zone_source=src("autres")), vue(taux_zone_source=src("tous")), vue(taux_zone_source=src("rapport_bac")), vue(hors_secteur=True)]
    out = page(c.js, META, "[...IN.map((f) => tenueHtml(f)), tenueHtml(null)]", [x[0] for x in dits] + muets)
    bad = [(d[1], h) for d, h in zip(dits, out) if d[1] not in h or d[2].replace("'", "&#39;") not in h or "en 2025" not in h or "en 2026" not in h or "80 %" not in h or "70 %" not in h]
    bad += [("not silent", m.get("zone"), m.get("fili"), h) for m, h in zip([*muets, {}], out[len(dits):]) if h]
    sans = page(c.js, None, "[tenueHtml(IN)]", vue())
    if sans != [""]:
        bad.append(("no measure served", sans))
    return not bad, str(bad)[:500]


@check("TN4 words: rates of formations, never a chance; short; escaped")
def tn4(c: Ctx):
    out = page(c.js, {"tenue": {**META["tenue"], "a": "<b>2026"}}, "[tenueHtml(IN[0]), tenueHtml(IN[1]), tenueHtml(IN[0], 'a\"b')]",
               [vue(), vue(serie="bg", fili="CPGE", taux_zone_source={"source": "paire", "taux": 92, "session": 2026})])
    bad = [h for h in out if "<b>" in h or 'a"b' in h]
    for h in out[:2]:
        t = re.sub(r"<[^>]+>", "", h)
        if len(t.split()) > 34 or re.search(r"chance|probabilit|garanti|risque|doublette|\b(tu|ton|ta|tes)\b", t):      # 34 with « % » and « : » counted as words
            bad.append(t)
    zw = top(c.js, "zoneWhyHtml")
    if "tenueOf(f)" not in zw or "C'est la tenue des taux publiés, pas une chance d'admission." not in zw or "Mesuré sur ${fmt(tn.n)} formations." not in zw:
        bad.append("« Pourquoi cette zone ? » does not say it, its size or that it is no chance")
    return not bad, str(bad)[:400]


@check("TN5 wiring: META, Mes vœux, the zone tile, the panel, the type served; nothing says « not yet measured »")
def tn5(c: Ctx):
    api, pb, bad = (ROOT / "suptracker/api.py").read_text(encoding="utf-8"), (ROOT / "suptracker/planb.py").read_text(encoding="utf-8"), []
    for ok, w in (('"tenue": _tenue(),' in api, "META"), ('"" : `${tenueHtml(v)}' in c.js, "Mes vœux"), ('tenueHtml(target, "sum-tenue")' in top(c.js, "fillZoneTile"), "the zone tile"),
                  ('"apprentissage", "fili",' in pb, "the type of formation of the page's target"), ("n'est pas encore mesurée" not in c.js, "« pas encore mesurée »"),
                  ("La stabilité d'une zone lue sur la fiche n'est pas mesurée" not in c.js + api, "« n'est pas mesurée »"),
                  ("4 quinquies" in (ROOT / "docs/methode-securite-solide.md").read_text(encoding="utf-8"), "the method note")):
        if not ok:
            bad.append(w)
    return not bad, str(bad)


def m_(s, a, b):
    assert s.count(a) == 1, (a, s.count(a))
    return s.replace(a, b)


def mutants(c: Ctx):
    js, py = c.js, c.py
    yield "TN2", "an older transition", {"py": m_(py, "max(annee) - 1 FROM core.fiche_profil", "max(annee) - 2 FROM core.fiche_profil")}
    yield "TN2", "the pooled line counted", {"py": m_(py, " AND NOT a.autres AND NOT b.autres", "")}
    yield "TN2", "few admits counted", {"py": m_(py, " and (admis or 0) >= J.SMALL_COHORT", "")}
    yield "TN2", "a small end counted", {"py": m_(py, "a.candidats >= 20 AND b.candidats >= 20", "a.candidats >= 20")}
    yield "TN2", "a small group served", {"py": m_(py, "MIN_FORMATIONS = 50", "MIN_FORMATIONS = 40")}
    yield "TN2", "held at 80", {"py": m_(py, "g[2] += t1 >= repere", "g[2] += t1 >= seuil")}
    yield "TN2", "from 70", {"py": m_(py, "t0 >= seuil", "t0 >= repere")}
    yield "TN3", "said beside a moyenne", {"js": m_(js, ' || fiabiliteOf(f) !== "forte") return null;', ") return null;")}
    yield "TN3", "the bac's figure for a series", {"js": m_(js, 's.source === "paire" || s.source === "voie" ? "ligne" : null', 's.source === "paire" || s.source === "voie" ? "fiche" : null')}
    yield "TN3", "the pooled line's zone", {"js": m_(js, 's.source === "paire" || s.source === "voie" ? "ligne" : null', '"ligne"')}
    yield "TN4", "raw year", {"js": m_(js, "${esc(t.txt)}</div>` : \"\"; };", "${t.txt}</div>` : \"\"; };")}
    yield "TN4", "a chance", {"js": m_(js, " C'est la tenue des taux publiés, pas une chance d'admission.", "")}
    yield "TN5", "Mes vœux silent", {"js": m_(js, '"" : `${tenueHtml(v)}', '"" : `')}


@check("TN6 every mutant is caught by the check it targets")
def tn6(c: Ctx):
    fns, n, rates = {x.split()[0]: f for x, f in CHECKS}, 0, []
    for cible, nom, over in mutants(c):
        n += 1
        try:
            ok = fns[cible](Ctx(c.db, False, **{"js": c.js, "py": c.py, **over}))[0]
        except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught)
            ok = False
        if ok:
            rates.append((cible, nom))
    return not rates, f"{n} mutants; survivors {rates}"


def run(db=ROOT / "data" / "suptracker.duckdb", real=False) -> list[dict]:
    c, out = Ctx(db, real), []
    for name, fn in CHECKS:
        try:
            ok, d = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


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
