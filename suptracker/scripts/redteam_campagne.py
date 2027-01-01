"""Red team: the next campaign's report on the formation page (owner, 2026-12-19: « exploiter au max les données 2026 tout en
respectant les méthodologies des années précédentes … les taux calculés qui reprennent la même méthode que les taux officiels »).

  CS1 the method: where a cross-checked report and SIES both exist, candidates ranked high enough / confirmed (the report's totals)
      gives SIES's official access rate within one point for >= 99 % of them, and the report's numerator is SIES's ran_grp sum for
      >= 99 % (real warehouse; skipped without one)
  CS2 rapports.campagne_suivante on crafted warehouses, re-derived independently: the overall rate and every bac's rate from the
      published counts, a masked table = no figure, fewer than 20 confirmed = fragile, the previous campaign's OFFICIAL rate beside
      it; nothing on an older campaign's page, nothing once SIES publishes that campaign, nothing without a later report
  CS3 the card (Node): escaped, the estimation label on the per-bac figures (the all-candidates rate is checked against the fiches: redteam_taux_suivant TS6), the counts printed, « pas encore recoupé », the
      student's bac marked, a masked bac said, « pas des chances », no arrow nor « hausse / baisse », vouvoiement, empty without a rate
  CS4 wiring: /api/formation serves it, the page shows it under the official card, and NO zone, prévision, Plan B, Mes vœux or
      journey code reads it (display only); red team LA2 lists the card among the estimate renderers
  CS5 mutation test: seeded bugs in rapports.py and in the card are each caught
  CS6 docs: README section, memory rule
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402
import nodefile  # noqa: E402
import redteam_langage as LA  # noqa: E402
from suptracker import rapports as RP  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
MOD = ROOT / "suptracker" / "rapports.py"
CHECKS: list = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


# ------------------------------------------------------------------ crafted warehouses
def crafted(sies_sessions=(2024, 2025), report_sessions=(2025, 2026), masked=("bp",), small_bt=True) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.formation_year (cod_aff_form VARCHAR, session INTEGER, taux_acces_ens DOUBLE)")
    for s in sies_sessions:
        con.execute("INSERT INTO core.formation_year VALUES ('42', ?, ?), ('7', ?, 50)", [s, 60.0 + s % 10, s])
    con.execute("""CREATE TABLE core.rapport (cod_aff_form VARCHAR, session INTEGER, digest VARCHAR, capture VARCHAR, url VARCHAR,
        confirmes INTEGER, en_position INTEGER, acceptes INTEGER, methode VARCHAR, n_formations INTEGER, source VARCHAR, recoupe BOOLEAN)""")
    con.execute("""CREATE TABLE core.rapport_doublette (cod_aff_form VARCHAR, session INTEGER, bac VARCHAR, rang INTEGER, libelle VARCHAR,
        doublette_key VARCHAR, autres BOOLEAN, confirmes INTEGER, classes INTEGER, en_position INTEGER, acceptes INTEGER)""")
    con.execute("CREATE TABLE core.rapport_masque (cod_aff_form VARCHAR, session INTEGER, bac VARCHAR)")
    for s in report_sessions:
        live = s > max(sies_sessions)
        con.execute("INSERT INTO core.rapport VALUES ('42', ?, ?, '20261219093000', 'https://dossier.parcoursup.fr/x?g_ti_cod=42', ?, ?, 9, "
                    "'code_imprime', 1, ?, ?)", [s, f"D{s}", 900 + s % 10, 301 + s % 10, "live" if live else "archive", not live])
        rows = [("bg", 1, "Mathématiques & Physique-Chimie", "MATHS+PC", False, 400, 180), ("bg", 2, "Autres doublettes", None, True, 200, 40),
                ("bt", 1, "STI2D", None, False, 12 if small_bt else 120, 5 if small_bt else 50), ("bt", 2, "Autres", None, True, 30, 6)]
        for bac, rang, lib, key, autres, c, p in rows:
            con.execute("INSERT INTO core.rapport_doublette VALUES ('42', ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)", [s, bac, rang, lib, key, autres, c, c, p])
        for b in masked:
            con.execute("INSERT INTO core.rapport_masque VALUES ('42', ?, ?)", [s, b])
    return con


def expected(con, cod, page_session):
    """Independent re-derivation (never through rapports.py)."""
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    if page_session != latest:
        return None
    nxt = con.execute("SELECT max(session) FROM core.rapport WHERE cod_aff_form = ? AND session > ?", [cod, latest]).fetchone()[0]
    if nxt is None:
        return None
    conf, pos = con.execute("SELECT confirmes, en_position FROM core.rapport WHERE cod_aff_form = ? AND session = ?", [cod, nxt]).fetchone()
    bacs = {}
    masked = {b for (b,) in con.execute("SELECT bac FROM core.rapport_masque WHERE cod_aff_form = ? AND session = ?", [cod, nxt]).fetchall()}
    for b in ("bg", "bt", "bp"):
        if b in masked:
            bacs[b] = {"taux": None, "masque": True}
            continue
        c, p = con.execute("SELECT sum(confirmes), sum(en_position) FROM core.rapport_doublette WHERE cod_aff_form = ? AND session = ? AND bac = ?",
                           [cod, nxt, b]).fetchone()
        if c:
            bacs[b] = {"taux": round(100 * p / c, 1), "confirmes": c, "en_position": p, "fragile": c < 20}
    prev = con.execute("SELECT taux_acces_ens FROM core.formation_year WHERE cod_aff_form = ? AND session = ?", [cod, latest]).fetchone()[0]
    return {"session": nxt, "taux": round(100 * pos / conf, 1), "confirmes": conf, "en_position": pos, "bacs": bacs,
            "precedent": {"session": latest, "taux": prev}}


def cs2_problems(mod) -> list:
    bad = []
    con = crafted()
    got, want = mod.campagne_suivante(con, "42", 2025), expected(con, "42", 2025)
    if not got:
        return ["no block for a 2026 report on the 2025 page"]
    for k in ("session", "taux", "confirmes", "en_position", "bacs", "precedent"):
        if got.get(k) != want[k]:
            bad.append((k, got.get(k), want[k]))
    if got.get("recoupe") is not False or got.get("source") != "live" or not str(got.get("archive", "")).startswith("https://"):
        bad.append(("pending, live, its link", got.get("recoupe"), got.get("source"), got.get("archive")))
    if mod.campagne_suivante(con, "42", 2024) is not None:
        bad.append("a block on an older campaign's page")
    if mod.campagne_suivante(con, "7", 2025) is not None:
        bad.append("a block for a formation with no later report")
    if mod.campagne_suivante(con, "42", None) is not None:
        bad.append("a block without a session")
    pub = crafted(sies_sessions=(2025, 2026), report_sessions=(2025, 2026))
    if mod.campagne_suivante(pub, "42", 2026) is not None or mod.campagne_suivante(pub, "42", 2025) is not None:
        bad.append("a block once SIES publishes the campaign")
    big = crafted(masked=(), small_bt=False)
    g2, w2 = mod.campagne_suivante(big, "42", 2025), expected(big, "42", 2025)
    if not g2 or g2["bacs"] != w2["bacs"] or g2["bacs"].get("bt", {}).get("fragile") is not False:
        bad.append(("bacs, nothing masked, 150 confirmed", g2 and g2["bacs"], w2["bacs"]))
    empty = duckdb.connect()
    if mod.campagne_suivante(empty, "42", 2025) is not None:
        bad.append("a block on a warehouse without reports")
    return bad


# ------------------------------------------------------------------ the card in Node
CARD_PROG = r"""
var STORE = {}, PHONE = false; globalThis.matchMedia = () => ({ matches: PHONE }); const store = { get: (k, x) => (k in STORE ? STORE[k] : x) };
const H = "<img src=x onerror=alert(1)>";
const base = { session: 2026, source: "live", capture: "20261219093000", archive: "https://dossier.parcoursup.fr/x?a=" + H, recoupe: false,
  confirmes: 905, en_position: 307, taux: 33.9,
  bacs: { bg: { taux: 36.7, confirmes: 600, en_position: 220, fragile: false }, bt: { taux: 26.2, confirmes: 42, en_position: 11, fragile: false },
          bp: { taux: null, masque: true } },
  precedent: { session: 2025, taux: 35 } };
const out = {};
STORE.profile = { serie: "bt", voie: "STI2D" }; out.bt = campagneCard(base, {});
STORE.profile = null; out.none = campagneCard(base, {});
out.hostile = campagneCard({ ...base, session: H, bacs: { bg: { taux: 10, confirmes: 12, en_position: 1, fragile: true } } }, {});
out.empty = campagneCard({ ...base, taux: null }, {});
out.nothing = campagneCard(null, {});
PHONE = true; STORE.profile = { serie: "bt", voie: "STI2D" }; out.phone = campagneCard(base, {});
STORE.profile = null; out.phoneNone = campagneCard(base, {});
process.stdout.write(JSON.stringify(out));
"""
DEFS = ("ZONE_RULES", "esc", "fmt", "pct", "isNum", "VOIES", "voiePill", "ESTIM_DEF", "estimTag", "rpNonRecoupe", "rpPending", "rapportSource", "CAMPAGNE_METHODE", "narrow", "campagneCard")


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
    text = {k: re.sub(r"<[^>]+>", " ", v) for k, v in o.items()}
    for k in ("bt", "none", "hostile", "phone", "phoneNone"):
        h, t = o[k], text[k]
        if "<img" in h:
            bad.append((k, "unescaped"))
        if h.count('class="estim-tag"') < 1 or 'class="estim' in h.split("Par bac")[0].split('class="big"')[-1].split("</div>")[1]:
            bad.append((k, "a computed figure without its estimation label"))
        if "pas encore recoupé" not in t:
            bad.append((k, "« pas encore recoupé » missing"))
        if "pas des chances" not in t:
            bad.append((k, "« pas des chances » missing"))
        if re.search(r"[↑↓▲▼↗↘]\s*\d|\bhausse\b|\bbaisse\b|\bprogress", t) or "chances d'admission" in t.replace("pas des chances d'admission", ""):
            bad.append((k, "an arrow, a trend or a chance"))
        if re.search(r"\b(tu|ton|ta|tes|toi)\b", t, re.I):
            bad.append((k, "tutoiement"))
        if re.search(r"\bdoublette", t, re.I):
            bad.append((k, "« doublette » in what a student reads"))
    t = text["bt"]
    for want in ("33,9 %", "307 candidats classés assez haut pour recevoir une proposition, sur 905 confirmés", "36,7 %", "220 classés assez haut sur 600 confirmés",
                 "26,2 %", "11 classés assez haut sur 42 confirmés", "35 % en 2025, chiffre officiel", "non publiés par la formation",
                 "classés assez haut pour recevoir une proposition, divisés par les candidats ayant confirmé ce vœu"):
        if want not in t:
            bad.append(("bt", "missing", want))
    if not re.search(r'class="cs-mine"[^>]*>.*?Bac techno.*?\(toutes séries confondues\)', o["bt"]):
        bad.append(("bt", "the student's bac not marked"))
    if "cs-mine" in o["none"] or "confondues)" in o["none"]:
        bad.append(("none", "a bac marked without a profile"))
    if "chiffre fragile" not in text["hostile"]:
        bad.append(("hostile", "fewer than 20 confirmed not said fragile"))
    # owner, 2026-12-20: on a phone the rate, its counts, the student's bac and the caveat stay in sight; the rest is folded
    ph = o["phone"]
    fold = ph.find("<details")
    if fold < 0 or "</details></div>" not in ph:
        bad.append(("phone", "the details are not folded"))
    else:
        above, below = text["phone"][:len(re.sub(r"<[^>]+>", " ", ph[:fold]))], re.sub(r"<[^>]+>", " ", ph[fold:])
        for want in ("33,9 %", "307 candidats classés assez haut", "26,2 %", "(toutes séries confondues)", "pas des chances"):
            if want not in above:
                bad.append(("phone", "not in sight", want))
        for want in ("36,7 %", "35 % en 2025", "divisés par les candidats ayant confirmé", "non publiés par la formation", "voir le rapport"):
            if want not in below:
                bad.append(("phone", "not in the fold", want))
        if "Les autres bacs" not in below:
            bad.append(("phone", "the fold's summary does not name the other bacs"))
    if "confondues)" in o["phoneNone"] or "36,7 %" not in re.sub(r"<[^>]+>", " ", o["phoneNone"][o["phoneNone"].find("<details"):]):
        bad.append(("phoneNone", "without a profile every bac goes in the fold"))
    if "<details" in o["bt"]:
        bad.append(("bt", "a wide screen folds the card"))
    if o["empty"] or o["nothing"]:
        bad.append(("a card without a rate", o["empty"][:80], o["nothing"][:80]))
    return bad


# ------------------------------------------------------------------ checks
class Ctx:
    def __init__(self, db: Path | None):
        self.db = db if db and Path(db).exists() else None
        self.js = APP.read_text(encoding="utf-8")


@check("CS1 the method: the report's ratio gives SIES's official access rate (within 1 point, >= 99 %) and its numerator")
def cs1(c: Ctx):
    if not c.db:
        return True, "skipped (no warehouse)"
    con = duckdb.connect(str(c.db), read_only=True)
    try:
        if not con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'rapport'").fetchone()[0]:
            return True, "skipped (no reports in this warehouse)"
        n, near, same = con.execute("""SELECT count(*), sum(abs(100.0 * r.en_position / r.confirmes - f.taux_acces_ens) <= 1),
                sum(r.en_position = coalesce(f.ran_grp1, 0) + coalesce(f.ran_grp2, 0) + coalesce(f.ran_grp3, 0))
            FROM core.rapport r JOIN core.formation_year f USING (cod_aff_form, session)
            WHERE r.recoupe AND r.confirmes > 0 AND f.taux_acces_ens IS NOT NULL
              AND r.session = (SELECT max(session) FROM core.formation_year)""").fetchone()
    finally:
        con.close()
    if not n:
        return True, "skipped (no cross-checked report of the latest campaign)"
    ok = n < 200 or (near / n >= 0.99 and same / n >= 0.99)
    return ok, f"{n} cross-checked reports of the latest campaign: within 1 point {near / n:.2%}, same numerator {same / n:.2%}"


@check("CS2 campagne_suivante re-derived on crafted warehouses: rates, bacs, masked, fragile, previous official rate, when shown")
def cs2(c: Ctx):
    bad = cs2_problems(RP)
    return not bad, f"problems {bad[:4]}"


@check("CS3 the card (Node): escaped, labelled, counts, pending mark, the student's bac, masked, no chance, no arrow, vouvoiement")
def cs3(c: Ctx):
    if not shutil.which("node"):
        return True, "skipped (node not installed)"
    bad = card_problems(c.js)
    return not bad, f"problems {bad[:4]}"


READERS = ("journey.py", "voeux.py", "planb.py", "prevision.py", "calibration.py", "liste.py", "carte.py", "search.py")
ZONE_FUNCS = ("zoneOf", "zoneRatePick", "profileRateAn", "voeuxFigures", "vxRender", "planbRender", "previsionCard", "lire", "presSeuilDe")


@check("CS4 wiring: served, shown under the official card, read by no zone / prévision / Plan B / Mes vœux code, listed in LA2")
def cs4(c: Ctx):
    bad = []
    api = apitext.API.read_text(encoding="utf-8")
    if '"campagne_suivante": RP.campagne_suivante(_con().cursor(), rec["cod_aff_form"], rec["session"])' not in api:
        bad.append("the API does not serve it")
    m = re.search(r"Chiffres officiels du ministère · \$\{r\.session\}</h2>.*?</div></div>\s*\$\{plie26\(`\$\{campagneCard\(d\.campagne_suivante, r\)\}", c.js, re.S)
    if not m:
        bad.append("not shown right under the official card")
    from redteam_robustesse import top
    # audit 10, PR 2: the page of a formation new on the map quotes it too, no zone there. January 2027, sprint 1 (owner: « mets le taux
    # 2026 en grand »): « Pour votre profil » prints it in one case only, when no figure is published for the profile
    pr = top(c.js, "profileRate")
    if pr.count("campagne_suivante") != 3 or 'const seul = !!was0 && (was0.source === "officiel" || (was0.kind === "aucun" && !["bt", "bp"].includes(prof.serie)))' not in pr \
            or "const was = !seul ? was0\n" not in pr:
        bad.append("profileRate reads the next campaign's rate outside the no-figure case")
    # sprint 12.4: deuxCalculs reads it to say that two rates are not calculated alike, and prints neither
    dc = top(c.js, "deuxCalculs")
    if dc.count("campagne_suivante") != 1 or "ruptureNote(ans, RUPT_TAUX" not in dc or "sv.taux}" in dc:
        bad.append("deuxCalculs does more than tell the two calculations apart")
    # and L'essentiel's « Votre zone » tile, only to say that there is no zone on a page the ministry's latest campaign does not hold
    zt = "const { absente } = d.campagne_suivante || {};"
    if top(c.js, "summaryBand").count("campagne_suivante") != 1 or c.js.count(zt) != 1:
        bad.append("L'essentiel reads more than the absence from the ministry's latest campaign")
    ailleurs = c.js.replace(top(c.js, "viewNouvelle"), "").replace(pr, "").replace(dc, "").replace(zt, "")
    if ailleurs.count("campagne_suivante") != 3 or "{ campagne_suivante: c26, fiche_suivante: f26 } = d, s26 =" not in c.js or "const c26 = d.campagne_suivante, sv =" not in c.js:      # owner, 2026-12-22: L'essentiel's tile too
        bad.append(("the page reads campagne_suivante elsewhere", ailleurs.count("campagne_suivante")))
    for f in READERS:
        if "campagne_suivante" in (ROOT / "suptracker" / f).read_text(encoding="utf-8"):
            bad.append(("a figure module reads it", f))
    for n in ZONE_FUNCS:
        body = LA.defn(c.js, n)
        if body and ("campagne_suivante" in body or "campagneCard" in body):
            bad.append(("a zone / list function reads it", n))
    if LA.ESTIMATE_RENDERERS.get("campagneCard", 0) < 2:
        bad.append("LA2 does not list campagneCard among the estimate renderers")
    return not bad, f"problems {bad}"


PY_MUTANTS = [
    ("the ratio inverted", "bacs[bac] = {\"taux\": rate(p, c),", "bacs[bac] = {\"taux\": rate(c, p),"),
    ("masked bac read anyway", "        if bac in b[\"masques\"]:\n            bacs[bac] = {\"taux\": None, \"masque\": True}\n            continue\n", ""),
    ("fragile threshold dropped", "\"fragile\": c < SEUIL_LIGNE}", "\"fragile\": False}"),
    # sprint 12.4: the gate is rapports.page_courante, which also opens the page of a formation the latest campaign does not hold (red team revenues)
    ("shown on an older page", "[str(cod)])[0][0] != int(session):\n        return None\n", "[str(cod)])[0][0] != int(session):\n        pass\n"),
    ("the previous campaign's rate from the wrong session", "WHERE cod_aff_form = ? AND session = ?\", [cod, session]).fetchone()\n    return",
     "WHERE cod_aff_form = ? AND session = ?\", [cod, session - 1]).fetchone()\n    return"),
    ("a published campaign kept", "WHERE cod_aff_form = ? AND session > ?\", [cod, latest]", "WHERE cod_aff_form = ? AND session >= ?\", [cod, latest]"),
    ("the Autres bucket left out", "rows = b[\"doublettes\"].get(bac) or []", "rows = [x for x in (b[\"doublettes\"].get(bac) or []) if not x[\"autres\"]]"),
]
JS_MUTANTS = [
    ("unescaped session", "<h2>Campagne ${esc(c.session)} · rapport du jury", "<h2>Campagne ${c.session} · rapport du jury"),
    ("no estimation label", "${estimTag(`même calcul, pour les candidats ${what} scolarisés en terminale en France`, true)}", ""),
    ("no pending mark", "· rapport du jury${rpPending(c)}</h2>", "· rapport du jury</h2>"),
    ("no « pas des chances »", "Résultats passés, pas des chances d'admission.${narrow() ? \"\" : ` ${zones}`}</p>`", "${narrow() ? \"\" : ` ${zones}`}</p>`"),
    ("the phone card not folded (owner, 2026-12-20)", "  if (narrow()) {\n    const own", "  if (false) {\n    const own"),
    ("the phone card hides the student's bac", "${head}${main}${ownHtml}${caveat}<details", "${head}${main}${caveat}<details"),
    ("the phone card folds the caveat", "${head}${main}${ownHtml}${caveat}<details class=\"more-card\"><summary>${others ? \"Les autres bacs, la méthode et la source\" : \"La méthode et la source\"}</summary>", "${head}${main}${ownHtml}<details class=\"more-card\"><summary>${others ? \"Les autres bacs, la méthode et la source\" : \"La méthode et la source\"}</summary>${caveat}"),
    ("the student's bac unmarked", "<li class=\"${b === mine ? \"cs-mine\" : \"\"}\">", "<li class=\"\">"),
    ("fragile not said", "${x.fragile ? \" · peu de candidats : chiffre fragile\" : \"\"}", ""),
    ("masked not said", "const val = x.masque ? '<span class=\"muted small\">chiffres non publiés par la formation (effectifs trop faibles)</span>'",
     "const val = x.masque ? ''"),
    ("a card without a rate", "if (!c || !isNum(c.taux)) return \"\";", "if (!c) return \"\";"),
    ("counts dropped", "sur ${fmt(c.confirmes)} confirmé${Number(c.confirmes) > 1 ? \"s\" : \"\"}${isNum(c.peu)", "${isNum(c.peu)"),
]


def load_mod(src: str):
    import types
    m = types.ModuleType("rapports_mutant")
    m.__dict__["__name__"] = "suptracker.rapports_mutant"
    m.__dict__["__package__"] = "suptracker"
    exec(compile(src, str(MOD), "exec"), m.__dict__)
    return m


@check("CS5 mutation test: seeded bugs in rapports.py and in the card are each caught")
def cs5(c: Ctx):
    src = MOD.read_text(encoding="utf-8")
    missed, bad_anchor = [], []
    for name, a, b in PY_MUTANTS:
        if src.count(a) != 1:
            bad_anchor.append(name)
            continue
        try:
            caught = bool(cs2_problems(load_mod(src.replace(a, b))))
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
            mjs = c.js.replace(a, b)
            if not card_problems(mjs):
                missed.append(name)
    n = len(PY_MUTANTS) + n_js
    return not missed and not bad_anchor, f"{n - len(missed) - len(bad_anchor)}/{n} caught; missed {missed}; anchors not found {bad_anchor}"


@check("CS6 docs: README section and the memory rule")
def cs6(c: Ctx):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    mem = memoire.texte()
    bad = [x for x, ok in (("README « Campagne suivante »", "## Campagne suivante : le rapport du jury avant le ministère" in readme),
                           ("memory rule", "**Campagne suivante (owner, 2026-12-19).**" in mem),
                           ("decision 7 amended", "SWITCH to the 2026 SIES data DURING the freeze" in mem)) if not ok]
    return not bad, f"missing {bad}"


def run(db: Path | None = ROOT / "data" / "suptracker.duckdb") -> list[dict]:
    c = Ctx(db)
    out = []
    for fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args(argv)
    res = run(Path(a.db))
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + r["detail"])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
