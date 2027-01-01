"""Red team: rule 6 (owner, 2026-12-18), the next campaign's « selon mon profil » figures that the formation's Parcoursup fiche
publishes, quoted with their year on the formation page beside the ministry's latest campaign.

  FS1 profil_officiel.suivante on crafted warehouses, re-derived independently from the stored rows: the fiche's own counts and
      rate per bac as printed, a bac without any candidate left out, the latest such campaign only, nothing on an older
      campaign's page, nothing once the ministry publishes that campaign, nothing without fiche rows or tables
  FS2 with --real, the harvested file: every 2026 row the warehouse would serve equals data/fiches/profil/profil.csv
  FS3 the card (Node): escaped, the year in the title, the source and the caveat, the rate printed as on the fiche (no decimal,
      nothing recomputed, no estimate label), the counts, fewer than 20 candidates said fragile, the student's bac first and
      marked, « pas des chances », zones said to stay on the ministry's campaign, vouvoiement, empty without figures; on a phone
      the student's bac and the caveat stay in sight, the rest folds
  FS4 wiring: /api/formation serves it, the page shows it right after the next-campaign report card, and NO zone, prévision,
      Plan B, Mes vœux, search or journey code reads it (display only)
  FS5 mutation test: seeded bugs in profil_officiel.suivante and in the card are each caught
  FS6 docs: README section, memory rule, test file and its CI duration
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402
import nodefile  # noqa: E402
import redteam_langage as LA  # noqa: E402
from suptracker import profil_officiel as PO  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
MOD = ROOT / "suptracker" / "profil_officiel.py"
CSV = ROOT / "data" / "fiches" / "profil" / "profil.csv"
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


# ------------------------------------------------------------------ crafted warehouses
def crafted(sies=(2024, 2025), fiche=(2025, 2026)) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.formation_year (cod_aff_form VARCHAR, session INTEGER)")
    for s in sies:
        con.execute("INSERT INTO core.formation_year VALUES ('42', ?), ('7', ?)", [s, s])
    con.execute("""CREATE TABLE core.fiche_profil (cod_aff_form VARCHAR, annee INTEGER, bac VARCHAR, candidats INTEGER, classes INTEGER,
        propositions INTEGER, taux INTEGER, integres INTEGER, ministere INTEGER, concorde BOOLEAN)""")
    rows = {"bg": (3758, 2973, 1281, 34, 72), "bt": (12, 9, 7, 58, 2), "bp": (0, None, None, None, None)}
    for y in fiche:
        for bac, (c, cl, p, t, i) in rows.items():
            k = 0 if y == max(fiche) else 1     # the older campaign's figures differ: never served in place of the newer
            con.execute("INSERT INTO core.fiche_profil VALUES ('42', ?, ?, ?, ?, ?, ?, ?, NULL, NULL)",
                        [y, bac, c + k if c else c, cl, p, t, i])
    return con


def expected(con, cod, page):
    """Independent re-derivation (never through profil_officiel.py)."""
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    if page is None or page != latest:
        return None
    years = [y for (y,) in con.execute("SELECT DISTINCT annee FROM core.fiche_profil WHERE cod_aff_form = ?", [cod]).fetchall() if y > latest]
    if not years:
        return None
    y = max(years)
    bacs = {b: {"candidats": c, "classes": cl, "propositions": p, "taux": t}
            for b, c, cl, p, t in con.execute("""SELECT bac, candidats, classes, propositions, taux FROM core.fiche_profil
                WHERE cod_aff_form = ? AND annee = ?""", [cod, y]).fetchall() if c}
    return {"annee": y, "bacs": bacs} if bacs else None


def fs1_problems(mod) -> list:
    bad = []
    con = crafted()
    got, want = mod.suivante(con, "42", 2025), expected(con, "42", 2025)
    if got != want:
        bad.append(("the 2026 figures on the 2025 page", got, want))
    if got and "bp" in got["bacs"]:
        bad.append("a bac without any candidate kept")
    if mod.suivante(con, "42", 2024) is not None:
        bad.append("shown on an older campaign's page")
    if mod.suivante(con, "7", 2025) is not None:
        bad.append("a block for a formation without fiche rows")
    if mod.suivante(con, "42", None) is not None:
        bad.append("a block without a session")
    pub = crafted(sies=(2025, 2026))
    if mod.suivante(pub, "42", 2026) is not None or mod.suivante(pub, "42", 2025) is not None:
        bad.append("a block once the ministry publishes that campaign")
    three = crafted(fiche=(2025, 2026, 2027))
    g3 = mod.suivante(three, "42", 2025)
    if not g3 or g3["annee"] != 2027 or g3 != expected(three, "42", 2025):
        bad.append(("not the latest fiche campaign", g3))
    if mod.suivante(duckdb.connect(), "42", 2025) is not None:
        bad.append("a block on a warehouse without the tables")
    return bad


# ------------------------------------------------------------------ the card in Node
CARD_PROG = r"""
var STORE = {}, PHONE = false; globalThis.matchMedia = () => ({ matches: PHONE }); const store = { get: (k, x) => (k in STORE ? STORE[k] : x) };
const H = "<img src=x onerror=alert(1)>";
const r = { session: 2025, fiche_url: "https://dossierappel.parcoursup.fr/x?g_ta_cod=42&a=" + H, cod_aff_form: "42" };
const f = { annee: 2026, bacs: { bg: { candidats: 3758, classes: 2973, propositions: 1281, taux: 34 },
  bt: { candidats: 12, classes: 9, propositions: 7, taux: 58 }, bp: { candidats: 15, classes: 15, propositions: 1, taux: null } } };
const out = {};
STORE.profile = { serie: "bt", voie: "STI2D" }; out.bt = ficheSuivanteCard(f, r);
STORE.profile = null; out.none = ficheSuivanteCard(f, r);
out.hostile = ficheSuivanteCard({ annee: H, bacs: { bg: { candidats: 40, propositions: 10, taux: H } } }, { ...r, session: H, fiche_url: "javascript:alert(1)" });
out.empty = ficheSuivanteCard({ annee: 2026, bacs: {} }, r);
out.nothing = ficheSuivanteCard(null, r);
PHONE = true; STORE.profile = { serie: "bt", voie: "STI2D" }; out.phone = ficheSuivanteCard(f, r);
STORE.profile = null; out.phoneNone = ficheSuivanteCard(f, r);
process.stdout.write(JSON.stringify(out));
"""
DEFS = ("esc", "fmt", "pct", "ZONE_RULES", "VOIES", "voiePill", "narrow", "FS_SEUIL", "ficheSuivanteLine", "ficheSuivanteCard")


def card_problems(js: str) -> list:
    node = shutil.which("node")
    if not node:
        return []
    prog = "\n".join(LA.defn(js, n) for n in DEFS) + CARD_PROG
    r = nodefile.run([node, "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return [("node", r.stderr[-400:])]
    o = json.loads(r.stdout)
    bad = []
    text = {k: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", v)) for k, v in o.items()}
    for k in ("bt", "none", "hostile", "phone", "phoneNone"):
        h, t = o[k], text[k]
        if "<img" in h or "javascript:" in h:
            bad.append((k, "unescaped or an unsafe link"))
        if "pas des chances" not in t:
            bad.append((k, "« pas des chances » missing"))
        if 'class="estim-tag"' in h or "estimation" in t:
            bad.append((k, "a quoted figure labelled as an estimate"))
        if re.search(r"\b(tu|ton|ta|tes|toi)\b", t, re.I):
            bad.append((k, "tutoiement"))
        if re.search(r"chances d'admission", t.replace("pas des chances d'admission", "")) or re.search(r"[↑↓▲▼]|\bhausse\b|\bbaisse\b", t):
            bad.append((k, "a chance, an arrow or a trend"))
    t = text["bt"]
    for want in ("Campagne 2026 · fiche Parcoursup", "34 %", "1 281 sur 3 758 candidats ont pu recevoir une proposition",
                 "58 %", "7 sur 12 candidats", "moins de 20 candidats : chiffre fragile",
                 "1 seul candidat sur 15 a pu recevoir une proposition", "chiffres 2026", "se lisent sur les chiffres 2026 quand ils existent pour votre profil, sinon sur ceux de 2025",
                 "La fiche fait foi", "voir la fiche"):
        if want not in t:
            bad.append(("bt", "missing", want))
    if re.search(r"\b(?:34|58|33),\d", t):
        bad.append(("bt", "the printed rate recomputed or given decimals"))
    if text["bt"].count("chiffre fragile") != 2:
        bad.append(("bt", "fragile said on a bac with 20 candidates or more, or missed", text["bt"].count("chiffre fragile")))
    lis = re.findall(r"<li[^>]*>.*?</li>", o["bt"], re.S)
    if not lis or 'class="cs-mine"' not in lis[0] or "Bac techno" not in lis[0] or "(toutes séries confondues)" not in lis[0]:
        bad.append(("bt", "the student's bac not first and marked"))
    if "confondues)" in o["none"] or [re.search(r"Bac \w+", x).group(0) for x in re.findall(r"<li[^>]*>.*?</li>", o["none"], re.S)] != ["Bac général", "Bac techno", "Bac pro"]:
        bad.append(("none", "without a profile: no mark, bacs in the usual order"))
    if "voir la fiche" in text["hostile"]:
        bad.append(("hostile", "a link that is not https"))
    ph = o["phone"]
    fold = ph.find("<details")
    if fold < 0:
        bad.append(("phone", "nothing folded"))
    else:
        above, below = re.sub(r"<[^>]+>", " ", ph[:fold]), re.sub(r"<[^>]+>", " ", ph[fold:])
        for want in ("58 %", "(toutes séries confondues)", "pas des chances", "Campagne 2026"):
            if want not in above:
                bad.append(("phone", "not in sight", want))
        for want in ("34 %", "La fiche fait foi", "Les autres bacs"):
            if want not in below:
                bad.append(("phone", "not in the fold", want))
    if "<details" in o["bt"] or "<details" in o["phoneNone"]:
        bad.append(("a wide screen, or a phone without a profile, folds the card"))
    if o["empty"] or o["nothing"]:
        bad.append(("a card without figures", o["empty"][:60], o["nothing"][:60]))
    return bad


# ------------------------------------------------------------------ checks
class Ctx:
    def __init__(self, real: bool):
        self.real = real
        self.js = APP.read_text(encoding="utf-8")


@check("FS1 suivante re-derived on crafted warehouses: the fiche's figures as printed, when shown, latest campaign only")
def fs1(c: Ctx):
    bad = fs1_problems(PO)
    return not bad, f"problems {bad[:4]}"


@check("FS2 --real: the next campaign's rows served equal the harvested file")
def fs2(c: Ctx):
    db = ROOT / "data" / "suptracker.duckdb"
    if not c.real or not db.exists() or not CSV.exists():
        return True, "skipped (needs --real, the warehouse and the harvested file)"
    con = duckdb.connect(str(db), read_only=True)
    try:
        latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        served = {(a, str(y), b): (cd, p, t) for a, y, b, cd, p, t in con.execute(
            "SELECT cod_aff_form, annee, bac, candidats, propositions, taux FROM core.fiche_profil WHERE annee > ?", [latest]).fetchall()}
    finally:
        con.close()
    num = lambda s: int(s) if s not in ("", None) else None  # noqa: E731
    harvested = {(r["cod_aff_form"], r["annee"], r["bac"]): (num(r["candidats"]), num(r["propositions"]), num(r["taux"]))
                 for r in csv.DictReader(open(CSV, encoding="utf-8")) if int(r["annee"]) > latest}
    wrong = [k for k, v in served.items() if harvested.get(k) != v]
    return not wrong, f"{len(served)} rows of a campaign after {latest} served ({len(harvested)} harvested); different {wrong[:4]}"


@check("FS3 the card (Node): escaped, year, quoted rate and counts, fragile, the student's bac first, caveat, source, phone fold")
def fs3(c: Ctx):
    if not shutil.which("node"):
        return True, "skipped (node not installed)"
    bad = card_problems(c.js)
    return not bad, f"problems {bad[:4]}"


READERS = ("journey.py", "voeux.py", "planb.py", "prevision.py", "calibration.py", "liste.py", "carte.py", "search.py")      # audit 11, PR 8: the indexable page quotes them (seo.py), no figure is made of them
ZONE_FUNCS = ("zoneOf", "zoneRatePick", "profileRate", "profileRateAn", "voeuxFigures", "vxRender", "planbRender", "previsionCard", "lire", "presSeuilDe")


@check("FS4 wiring: served, shown after the next-campaign report card, read by no zone / prévision / Plan B / Mes vœux code")
def fs4(c: Ctx):
    bad = []
    api = apitext.API.read_text(encoding="utf-8")
    if '"fiche_suivante": _fiche_suivante_block(rec),' not in api or "PO.suivante(_con().cursor(), rec[\"cod_aff_form\"], rec[\"session\"])" not in api:
        bad.append("the API does not serve it")
    if "${campagneCard(d.campagne_suivante, r)}${ficheSuivanteCard(d.fiche_suivante, r)}" not in c.js:
        bad.append("not shown after the next-campaign report card")
    from redteam_robustesse import top
    # sprint 9.1 (2027): the published rates of the three bacs, in sight without a profile, quote it too (no zone there)
    # sprint 12.4: bacRetour reads the number of candidates of the student's bac there (« moins de 20 »), never its rate
    ret = top(c.js, "bacRetour")
    if ret.count("fiche_suivante") != 1 or "f.taux" in ret or "f.propositions" in ret:
        bad.append("bacRetour reads more than the number of candidates")
    ailleurs = c.js.replace(top(c.js, "viewNouvelle"), "").replace(top(c.js, "tauxBacsLigne"), "").replace(ret, "")      # audit 10, PR 2: the page of a formation new on the map quotes it too, no zone there
    if ailleurs.count("d.fiche_suivante") != 1:
        bad.append(("the page reads fiche_suivante elsewhere", ailleurs.count("d.fiche_suivante")))
    for f in READERS:
        src = (ROOT / "suptracker" / f).read_text(encoding="utf-8")
        if "fiche_suivante" in src or re.search(r"\bsuivante\(", src):
            bad.append(("a figure module reads it", f))
    for n in ZONE_FUNCS:
        body = LA.defn(c.js, n)
        if body and ("fiche_suivante" in body or "ficheSuivante" in body):
            bad.append(("a zone / list function reads it", n))
    return not bad, f"problems {bad}"


PY_MUTANTS = [
    # sprint 12.4: the gate is rapports.page_courante, shared with the report (red team revenues)
    ("shown on an older page", "latest = RP.page_courante(con, cod, session) if _has(con) else None", "latest = RP.page_courante(con, cod, 2025) if _has(con) else None"),
    ("the ministry's campaign served too", "WHERE cod_aff_form = ? AND annee > ?\", [str(cod), int(latest)]", "WHERE cod_aff_form = ? AND annee >= ?\", [str(cod), int(latest)]"),
    ("an empty bac kept", "        if cand:\n            bacs[bac] =", "        if True:\n            bacs[bac] ="),
    ("the oldest campaign after the ministry's", "r = con.execute(\"SELECT max(annee) FROM core.fiche_profil WHERE cod_aff_form = ? AND annee > ?\"",
     "r = con.execute(\"SELECT min(annee) FROM core.fiche_profil WHERE cod_aff_form = ? AND annee > ?\""),
    ("rate and proposals swapped", "bacs[bac] = {\"candidats\": cand, \"classes\": cla, \"propositions\": prop, \"taux\": taux}",
     "bacs[bac] = {\"candidats\": cand, \"classes\": cla, \"propositions\": taux, \"taux\": prop}"),
]
JS_MUTANTS = [
    ("unescaped year", "<h2>Campagne ${yr} · fiche Parcoursup</h2>", "<h2>Campagne ${f.annee} · fiche Parcoursup</h2>"),
    ("the rate recomputed from the counts", "<strong>${esc(String(x.taux))} %</strong>", "<strong>${fmt(100 * p / n, 1)} %</strong>"),
    ("fragile not said", "return got + (n < FS_SEUIL ? ' <span class=\"muted small\">· moins de 20 candidats : chiffre fragile</span>' : \"\");", "return got;"),
    ("no « pas des chances »", "Ce sont des résultats passés, pas des chances d'admission.${narrow() && mine", "${narrow() && mine"),
    ("the student's bac not first", "const order = mine ? [mine, ...[\"bg\", \"bt\", \"bp\"].filter((b) => b !== mine)] : [\"bg\", \"bt\", \"bp\"];",
     "const order = [\"bg\", \"bt\", \"bp\"];"),
    ("any link kept", "const link = /^https:\\/\\//.test(r.fiche_url || \"\") ?", "const link = r.fiche_url ?"),
    ("one proposal said as none", "${p === 1 ? \"1 seul\" : \"Aucun\"} candidat", "Aucun candidat"),
    ("the phone card not folded", "if (narrow() && mine) {", "if (false) {"),
    ("the phone card folds the caveat", "${head}<ul class=\"cs-bacs\">${item(mine)}</ul>${caveat}<details", "${head}<ul class=\"cs-bacs\">${item(mine)}</ul><details"),
    ("a card without figures", "if (!f || !f.bacs || !Object.keys(f.bacs).length) return \"\";", "if (!f) return \"\";"),
    ("the zones' campaign unsaid", "Les zones de SupCompass se lisent sur les chiffres ${yr} quand ils existent pour votre profil, sinon sur ceux de ${esc(r.session)}", "les zones de SupCompass sont à jour"),
]


def load_mod(src: str):
    m = types.ModuleType("profil_officiel_mutant")
    m.__dict__["__name__"] = "suptracker.profil_officiel_mutant"
    m.__dict__["__package__"] = "suptracker"
    exec(compile(src, str(MOD), "exec"), m.__dict__)  # noqa: S102
    return m


@check("FS5 mutation test: seeded bugs in profil_officiel.suivante and in the card are each caught")
def fs5(c: Ctx):
    src = MOD.read_text(encoding="utf-8")
    missed, bad_anchor = [], []
    for name, a, b in PY_MUTANTS:
        if src.count(a) != 1:
            bad_anchor.append(name)
            continue
        try:
            caught = bool(fs1_problems(load_mod(src.replace(a, b))))
        except Exception:  # noqa: BLE001
            caught = True
        if not caught:
            missed.append(name)
    n_js = 0
    if shutil.which("node"):
        for name, a, b in JS_MUTANTS:
            if c.js.count(a) != 1:
                bad_anchor.append(name)
                continue
            n_js += 1
            if not card_problems(c.js.replace(a, b)):
                missed.append(name)
    n = len(PY_MUTANTS) + n_js
    return not missed and not bad_anchor, f"{n - len(missed) - len(bad_anchor)}/{n} caught; missed {missed}; anchors not found {bad_anchor}"


@check("FS6 docs: README section, memory rule, test file and its CI duration")
def fs6(c: Ctx):
    bad = []
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if "redteam_fiche_suivante.py" not in readme or "Campagne 2026 · fiche Parcoursup" not in readme:
        bad.append("README")
    if "redteam_fiche_suivante.py" not in memoire.texte():
        bad.append("memory rule")
    if not (ROOT / "tests" / "test_fiche_suivante.py").exists():
        bad.append("test file")
    if '"tests/test_fiche_suivante.py"' not in (ROOT / "tests" / "durations.json").read_text(encoding="utf-8"):
        bad.append("durations.json")
    return not bad, "; ".join(bad) or "README, memory, test, duration"


def run(real: bool = False) -> list[dict]:
    c = Ctx(real)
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
    a = ap.parse_args(argv)
    res = run(a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"])
        print("       " + str(r["detail"])[:600])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
