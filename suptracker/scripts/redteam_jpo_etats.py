"""Red team of the open days' three states (external audit SC-18; owner's plan, step 9): dated, site read without a date, site not
checked. The fiche said « ni par l'Onisep ni sur le site de l'établissement » of sites SupCompass had never been able to read.

  JE1 the server on a crafted warehouse, against an independent oracle: `site_lu` of each formation's block and the agenda's
      `n_lu_sans_date`: a site read once, refused, never tried, one of two establishments read, a dated formation, a university's day
  JE2 the page (Node), hostile names included: the fiche, « ma liste » and the open-days page say « no date » only of a site read;
      three counts that add up; an agenda stored before this rule claims nothing; sentences of 30 words at most
  JE3 mutation test: every seeded bug is caught
  --real: 40 undated formations of the warehouse, `site_lu` against a plain SQL reading

    python scripts/redteam_jpo_etats.py [--real] [--db data/suptracker.duckdb]
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from datetime import date
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import redteam_robustesse as RB  # noqa: E402
import redteam_seo as RS  # noqa: E402

JPO, JS = ROOT / "suptracker" / "jpo.py", ROOT / "suptracker" / "static" / "app.js"
TODAY = date(2026, 11, 27)
HOSTILE = "<img src=x onerror=alert(1)>"
FORMS = {"1": ["U1"], "2": ["U2"], "3": ["U3"], "4": ["U4"], "5": ["U5", "U6"], "7": ["U7"], "8": ["U8", "U3"], "9": ["U9"],
         "10": ["U10"], "11": ["U11"]}       # not listed by Onisep: U10 read, U11 not (Codex, PR 303)
SITES = [("U2", "error ConnectTimeout"), ("U2", "http 403"), ("U3", "ok"), ("U3", "error ReadTimeout"), ("U5", "http 503"),
         ("U7", "error ConnectError"), ("U8", "robots"), ("U9", "http 403"), ("UNI", "ok"),
         ("U10", "ok"), ("U11", "http 403")]
HORS_ONISEP = {"U10", "U11"}
DATED = {"1", "7"}
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db, real):
        from suptracker import jpo
        self.db, self.real, self.J, self.js = db, real, jpo, JS.read_text()


def oracle() -> dict:
    ok = {u for u, s in SITES if s == "ok"}
    return {c: any(u in ok for u in us) for c, us in FORMS.items()}


def crafted(J) -> tuple[dict, dict]:
    from suptracker import carte as CA
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.formation_year (cod_aff_form VARCHAR, cod_uai VARCHAR, session INT, lib_for_voe_ins VARCHAR, "
                "lib_comp_voe_ins VARCHAR, fil_lib_voe_acc VARCHAR)")
    con.executemany("INSERT INTO core.formation_year VALUES (?, ?, 2025, 'BTS', 'X', 'BTS')", [(c, us[0]) for c, us in FORMS.items()])
    con.execute("CREATE TABLE core.cartographie (cod_aff_form VARCHAR, etab_uai VARCHAR)")
    con.executemany("INSERT INTO core.cartographie VALUES (?, ?)", [(c, us[1]) for c, us in FORMS.items() if len(us) > 1])
    con.execute("CREATE TABLE core.jpo_date (uai VARCHAR, debut DATE, fin DATE, heures VARCHAR, remarque VARCHAR, virtuel BOOLEAN, "
                "ref_url VARCHAR, source VARCHAR, as_of VARCHAR, latest BOOLEAN)")
    for u, d in (("U1", "2027-01-10"), ("U7", "2027-01-12"), ("U2", "2026-01-17"), ("UNI", "2026-01-24")):
        con.execute("INSERT INTO core.jpo_date VALUES (?, ?, NULL, NULL, NULL, false, NULL, 'onisep', '2026-11-20', true)", [u, d])
    con.execute("CREATE TABLE core.jpo_etab (uai VARCHAR, nom VARCHAR, onisep_url VARCHAR, modif VARCHAR, kind VARCHAR, "
                "univ_uai VARCHAR, univ_nom VARCHAR)")
    for u in sorted({x for us in FORMS.values() for x in us} - HORS_ONISEP):
        con.execute("INSERT INTO core.jpo_etab VALUES (?, ?, NULL, NULL, 'x', ?, ?)",
                    [u, f"E {u}", *(("UNI", "Université") if u == "U9" else (None, None))])
    con.execute("CREATE TABLE core.jpo_site (uai VARCHAR, url VARCHAR, status VARCHAR, checked VARCHAR)")
    con.executemany("INSERT INTO core.jpo_site VALUES (?, 'https://x.fr/', ?, '2026-11-20')", SITES)
    rows = [{"cod_aff_form": c, "formation": "BTS", "etablissement": f"E{c}", "lat": 45.0, "lon": 5.0, "ville": "V"} for c in FORMS]
    src, layer = J._src, CA._layer
    try:
        J._src, CA._layer = (lambda _c: (con, "core.")), (lambda _c: ({"BTS": rows}, None, None))
        return J.agenda(con, TODAY), {c: J.for_formation(con, c, TODAY) for c in FORMS}
    finally:
        J._src, CA._layer = src, layer
        con.close()


@check("JE1 server, crafted: site_lu of each formation and the agenda's three counts = an independent oracle")
def je1(c: Ctx):
    A, blocks = crafted(c.J)
    want, bad = oracle(), []
    got = {k: bool((b or {}).get("site_lu")) for k, b in blocks.items()}
    if got != want:
        bad.append(("site_lu", {k: v for k, v in got.items() if v != want[k]}))
    if {k for k, b in blocks.items() if (b or {}).get("dates")} != DATED:
        bad.append("the dated formations moved")
    if not (blocks["9"] or {}).get("universite") or blocks["9"].get("site_lu") is not False:
        bad.append("the university's site read stands for the formation's own")
    n = sum(v for k, v in want.items() if k not in DATED)
    if (A["n_formations"], A["n_avec_date"], A.get("n_lu_sans_date")) != (len(FORMS), len(DATED), n):
        bad.append(("agenda", A["n_avec_date"], A.get("n_lu_sans_date"), n))
    if c.real and c.db and Path(c.db).exists():
        con = duckdb.connect(str(c.db), read_only=True)
        s, p = c.J._src(con)
        ok = {r[0] for r in s.execute(f"SELECT uai FROM {p}jpo_site WHERE status = 'ok'").fetchall()}
        seen = 0
        for cod, uai in con.execute("""SELECT cod_aff_form, any_value(cod_uai ORDER BY session DESC) FROM core.formation_year
                                       GROUP BY 1 ORDER BY hash(cod_aff_form) LIMIT 200""").fetchall():
            b = c.J.for_formation(con, cod)
            if (b and b["dates"]) or seen >= 60:       # no block at all = « not checked » on the page: read too
                continue
            seen += 1
            m = con.execute("SELECT etab_uai FROM core.cartographie WHERE cod_aff_form = ?", [cod]).fetchone()
            if bool((b or {}).get("site_lu")) != any(str(u).strip().upper() in ok for u in (uai, m and m[0]) if u):
                bad.append(("real", cod))
        con.close()
        if not seen:
            bad.append("no undated formation read on real data")
    return not bad, f"{n} read without a date, {len(FORMS) - len(DATED) - n} not checked; problems {bad[:4]}"


PAGE = """
const D = JSON.parse(require("fs").readFileSync(0, "utf8"));
const S = { debut: "2026-09-01", fin: "2027-05-01", annees: "2026-2027" };
const j = (lu, env) => ({ saison: S, dates: [], site_lu: lu, environ: env ? { texte: "fin janvier", annees: ["2026"] } : null, sites_verifies: [],
  etablissements: [{ uai: "U", nom: D.hostile, onisep_url: null }] });
const f = (jpo) => ({ cod_aff_form: "1", formation: D.hostile, etablissement: D.hostile, jpo });
const liste = (jpo) => jpoListeCard({ saison: S, formations: [f(jpo)], concours: {} }, ["1"]);
const out = { fiche: {}, liste: {}, po: D.agendas.map(poSansDate) };
for (const [k, x] of [["lu", j(true)], ["non", j(false)], ["vieux", j(undefined)], ["luEnv", j(true, 1)], ["nonEnv", j(false, 1)]]) { out.fiche[k] = jpoCard(x); out.liste[k] = liste(x); }
out.liste.nul = liste(null);
process.stdout.write(JSON.stringify(out));"""
STUB = """
const localIso = () => "2026-11-27"; const jpoConcours = () => ""; const titreHtml = (s) => esc(s); const jpoUrl = () => null;
const JPO_KIND_LINE = () => ""; const JPO_LISTE_FIRST = 6; const jpoListeEvents = () => []; const jpoSrc = () => ""; const jpoHeures = () => "";
const frDate = (s) => String(s); const jpoWhen = () => "";"""
AGENDAS = [{"n_formations": 10, "n_avec_date": 4, "n_lu_sans_date": 5}, {"n_formations": 10, "n_avec_date": 4, "n_lu_sans_date": 6},
           {"n_formations": 23330, "n_avec_date": 13577, "n_lu_sans_date": 5715}, {"n_formations": 10, "n_avec_date": 4},
           {"n_formations": 10, "n_avec_date": 4, "n_lu_sans_date": HOSTILE}, {"n_formations": 10, "n_avec_date": 4, "n_lu_sans_date": 0}]
NON = "n'a pas pu vérifier le site de l'établissement"


def plain(h: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", h).split()).replace("\u202f", " ").replace("\xa0", " ")


@check("JE2 page: « no date » only of a site read, on the fiche, the list and the open-days page; counts add up; nothing raw")
def je2(c: Ctx):
    prog = STUB + "\n" + "\n".join(RB.top(c.js, n) for n in ("esc", "fmt", "JPO_NON_LU", "poSansDate", "jpoCard", "jpoListeCard")) + PAGE
    o = RB.node(prog, {"hostile": HOSTILE, "agendas": AGENDAS})
    if o is None:
        return None, "skipped (node not installed)"
    bad = []
    F, L, P = {k: plain(v) for k, v in o["fiche"].items()}, {k: plain(v) for k, v in o["liste"].items()}, [plain(x) for x in o["po"]]
    if "ni sur le site de l'établissement" not in F["lu"] or NON in F["lu"] or NON in F["luEnv"] or "encore annoncée" not in F["luEnv"]:
        bad.append("fiche: a site read")
    for k in ("non", "vieux", "nonEnv"):
        if NON not in F[k] or "Aucune date trouvée" not in F[k] or "ni sur le site" in F[k] or "encore annoncée" in F[k]:
            bad.append(("fiche: a site not read", k))
    if "fin janvier" not in F["nonEnv"]:
        bad.append("fiche: the past period lost")
    if "site de l'établissement vérifié" not in L["lu"] or "non vérifié" in L["lu"] + L["luEnv"]:
        bad.append("list: a site read")
    for k in ("non", "vieux", "nonEnv", "nul"):
        if "aucune date trouvée (site de l'établissement non vérifié)" not in L[k]:
            bad.append(("list: a site not read", k))
    if not (P[0].startswith("Pour 5 autres, le site") and f"Pour 1, SupCompass {NON}" in P[0]):
        bad.append(("three counts", P[0]))
    if NON in P[1] or "5 715" not in P[2] or "4 038" not in P[2] or not P[5].startswith("Pour 6, SupCompass"):
        bad.append(("counts", P[1], P[2], P[5]))
    if len({P[3], P[4]}) != 1 or re.search(r"\d", P[3]) or "à notre connaissance" not in P[3]:
        bad.append(("an older agenda claims something", P[3], P[4]))
    if "${poSansDate(A)}" not in c.js or "pas encore annoncé." in RB.top(c.js, "viewPortesOuvertes"):
        bad.append("the open-days page does not say the states")
    raw = "".join([*o["fiche"].values(), *o["liste"].values(), *o["po"]])
    if "<img" in raw:
        bad.append("a raw name")
    long = [s for t in [*P, F["non"], F["nonEnv"]] for s in re.split(r"(?<=[.?!])\s", t) if len(s.split()) > 30]
    if long:
        bad.append(("over 30 words", long[0]))
    return not bad, f"problems {bad[:4]}" if bad else P[2]


PY = [("own read replaced by the university's", 'ub["universite"], ub["site_lu"] = {"uai": u[0], "nom": u[1]}, lu',
       'ub["universite"], ub["site_lu"] = {"uai": u[0], "nom": u[1]}, True'),
      ("a refused site counted as read", "jpo_site WHERE status = 'ok'\")", 'jpo_site")'),
      ("every establishment asked for", "n_lu += any(u in read_ok", "n_lu += all(u in read_ok"),
      ("dated formations counted too", "        if not dates:\n            n_lu +=", "        if True:\n            n_lu +="),
      ("a site read lost without an Onisep entry (Codex)", ' and not out["sites_verifies"]:', ":"),
      ("the state never sent", '        own["site_lu"] = lu\n', "        pass\n")]
PAGES = [("the fiche's old claim", ': j.site_lu ? `<p class="muted">Aucune', ': true ? `<p class="muted">Aucune'),
         ("a period without the warning", '${j.site_lu ? "" : ` ${JPO_NON_LU}.`}', ""),
         ("the list says verified", "lu = !!(f.jpo && f.jpo.site_lu)", "lu = true"),
         ("the unread count forgotten", "${non ? ` Pour", "${false ? ` Pour"),
         ("an older agenda read as zero", "if (A.n_lu_sans_date == null || !(lu >= 0) || !(non >= 0))", "if (false)")]


@check("JE3 mutation test: every seeded bug is caught")
def je3(c: Ctx):
    missed, J, js = [], c.J, c.js
    real, c.real = c.real, False
    try:
        for name, a, b in PY:
            m = RS.mutated("suptracker._mutjpo", JPO, a, b)
            if m is None:
                missed.append(name + " (anchor)")
                continue
            c.J = m
            if je1(c)[0]:
                missed.append(name)
        c.J = J
        for name, a, b in PAGES:
            if js.count(a) != 1:
                missed.append(name + " (anchor)")
                continue
            c.js = js.replace(a, b)
            if je2(c)[0]:
                missed.append(name)
    finally:
        c.J, c.js, c.real = J, js, real
        sys.modules.pop("suptracker._mutjpo", None)
    n = len(PY) + len(PAGES)
    return not missed, f"{n - len(missed)}/{n} caught; missed {missed}"


def run(db=None, real=False, checks=None) -> list[dict]:
    c, out = Ctx(db or ROOT / "data" / "suptracker.duckdb", real), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path)
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(a.checks.split(",")) if a.checks else None)
    for r in res:
        print("SKIP" if r["ok"] is None else "PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"], f"({r['s']} s)")
    return 1 if any(r["ok"] is False for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
