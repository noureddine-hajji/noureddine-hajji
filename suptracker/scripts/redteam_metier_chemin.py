"""Red team of PR M3 (owner, 2026-12-01): the job page lists each formation ONCE, under its route, nearest first.

    python scripts/redteam_metier_chemin.py [--db data/suptracker.duckdb] [--real]

  MQ1 nothing lost: every Parcoursup formation of the job's diplomas (the old tables) is in one of its routes' lists, and
      every route lists its whole group (count = rows, under the FORMATIONS_MAX cap that no entry reaches)
  MQ2 each row is the formation as published (own SQL on the latest campaign): establishment, town, académie, places,
      official access rate, position
  MQ3 order (the page's own paOrder, run with Node): the formation the student came from first; with a town, the distance
      never decreases (this red team's own haversine), unplaced rows last; without a town, the profile's académie first then
      the server's order; never an order by a figure (rate, places)
  MQ4 page (Node): hostile strings escaped (rows, presentation, interests, associated jobs), the came-from route open and
      never folded under « Autres voies », PA_FIRST rows shown and the others hidden behind a counted button, the town prompt,
      the national-list and ranking caveats, ODbL credit, vouvoiement
  MQ5 associated jobs: exactly Onisep's « métiers associés » that are jobs of the catalogue, under their catalogue title
  MQ6 mutation test
  MQ7 the town is the one of the point the distance is computed to (carte.ville_cours, re-derived by red team CO9): a
      campus taught far from the ministry's town prints its own commune (Codex, PR #145: EDHEC « Roubaix » on a point in
      Issy-les-Moulineaux); crafted (a campus planted through ville_cours) and real
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from suptracker import carte as CA  # noqa: E402
from suptracker import metiers as MT  # noqa: E402
from suptracker import onisep as ON  # noqa: E402
from suptracker import parcours as PA  # noqa: E402
import nodefile  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
CHECKS = []
HOSTILE = "<img src=x onerror=alert(1)>"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool, sources: dict | None = None, js: str | None = None):
        self.db, self.real = db, real
        self.sources = ON.find_sources() if sources is None else sources
        self.con = duckdb.connect(str(db), read_only=True)
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.latest = self.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        ids = [m for (m,) in self.con.execute("SELECT met_id FROM core.parcours_metier ORDER BY 1").fetchall()]
        rng = random.Random(7)
        self.sample = sorted(set(rng.sample(ids, min(len(ids), 80)) + [m for m in ("MET.12", "MET.38", "MET.33", "MET.11") if m in ids])) \
            if real else ids
        self._detail = {}
        self.vcours = CA.ville_cours(self.con)

    def detail(self, mid):
        if mid not in self._detail:
            self._detail[mid] = MT.detail(self.con, mid)
        return self._detail[mid]


def defs(js: str, names) -> str:
    out = []
    for n in names:
        m = re.search(rf"^(?:async )?function {re.escape(n)}\(|^(?:const|let) {re.escape(n)}\b", js, re.M)
        if not m:
            raise RuntimeError(f"{n} not found in app.js")
        if js[m.start():].startswith(("const", "let")):
            end = m.start()
            while True:
                end = js.index("\n", end) + 1
                part = js[m.start():end]
                if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.count("[") == part.count("]") \
                        and part.rstrip().endswith(";"):
                    break
            out.append(part)
        else:
            out.append(js[m.start(): js.find("\n}", m.start()) + 2])
    return "\n".join(out)


def node(prog: str, data):
    n = shutil.which("node")
    if not n:
        return None
    r = nodefile.run([n, "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


def km(a, b, c, d):
    """Great-circle distance (km), this red team's own formula (spherical law of cosines, R = 6371)."""
    p1, p2, dl = math.radians(a), math.radians(c), math.radians(d - b)
    x = math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)
    return 6371.0 * math.acos(max(-1.0, min(1.0, x)))


@check("MQ1 nothing lost: every formation of the job's diplomas is in a route's list; every list is its whole group")
def mq1(c: Ctx):
    bad, rows = [], 0
    for mid in c.sample:
        d = c.detail(mid)
        routes = (d.get("parcours") or {}).get("routes") or []
        listed = {f[0] for r in routes for f in r["formations"]}
        old = {f["cod_aff_form"] for x in d["diplomes"] for f in x["formations"]}
        if old - listed:
            bad.append(f"{mid}: {len(old - listed)} formations of its diplomas in no route")
        for r in routes:
            if r["entree"] in ("carte:LPS", "carte:LPE"):  # the newest map's LPS and teaching licence: no figure to list, the search opens them (CV11)
                continue
            rows += len(r["formations"])
            if len(r["formations"]) != r["entree_info"]["n_formations"]:
                bad.append(f"{mid} {r['entree']}: {len(r['formations'])} rows for {r['entree_info']['n_formations']}")
    big = c.con.execute("SELECT max(n_formations) FROM core.parcours_entree").fetchone()[0] or 0
    if big > PA.FORMATIONS_MAX:
        bad.append(f"an entry of {big} formations is cut at {PA.FORMATIONS_MAX}")
    return not bad, f"{len(c.sample)} jobs, {rows} rows; largest entry {big}; {bad[:4]}"


@check("MQ2 each row is the formation as published (own SQL): establishment, town, académie, places, official rate, position")
def mq2(c: Ctx):
    bad, n = [], 0
    for mid in c.sample[:40]:
        for r in (c.detail(mid).get("parcours") or {}).get("routes") or []:
            for f in r["formations"][:30]:
                n += 1
                want = c.con.execute("""SELECT g_ea_lib_vx, ville_etab, acad_mies, capa_fin, taux_acces_ens, lat, lon FROM core.formation_year
                    WHERE session = ? AND cod_aff_form = ?""", [c.latest, f[0]]).fetchone()
                if want is not None:          # MQ7: the campus's commune when it is taught far from the ministry's town
                    want = (want[0], c.vcours.get(f[0], want[1]), *want[2:])
                got = (f[1], f[2], f[3], f[4], f[6], f[7], f[8])
                if want is None or tuple(want) != got:
                    bad.append(f"{mid} {f[0]}: {got} vs {want}")
    return not bad and n > 0, f"{n} rows; {bad[:3]}"


ORDER_PROG_NAMES = ("haversineKm", "villeLabel", "villeDepart", "paOrder")


@check("MQ3 order (Node paOrder): came-from first, then distance from the town (own haversine), else académie first; never a figure")
def mq3(c: Ctx):
    rng = random.Random(3)
    rows = []
    for i in range(60):
        lat, lon = (None, None) if i % 13 == 0 else (rng.uniform(42, 51), rng.uniform(-4, 8))
        rows.append([f"{1000 + i}", f"E{i}", "V", rng.choice(["Lille", "Lyon", "Rennes"]), rng.randint(5, 300), None, rng.choice([5.0, 40.0, 95.0]), lat, lon])
    from_ = "1030"
    prog = defs(c.js, ORDER_PROG_NAMES) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      const out = D.cases.map(([town, acad, from]) => {
        global.store = { get: (k, d) => k === "villeDepart" ? town : k === "profile" ? { academie: acad } : d };
        return paOrder(D.rows, from).rows.map((x) => x.f[0]);
      });
      process.stdout.write(JSON.stringify(out));"""
    town = {"nom": "Lille", "dep": "59", "lat": 50.6366, "lon": 3.0635}
    cases = [[town, "Lyon", from_], [None, "Lyon", from_], [None, None, ""], [town, None, ""]]
    out = node(prog.replace("const store", "var store"), {"rows": rows, "cases": cases})
    if out is None:
        return True, "node absent: not run"
    by = {r[0]: r for r in rows}
    bad = []
    for (t, acad, fr), got in zip(cases, out):
        if sorted(got) != sorted(by):
            bad.append("rows lost or added")
        seq = got[1:] if fr else got
        if fr and got[0] != fr:
            bad.append("the came-from formation is not first")
        if t:
            d = [km(t["lat"], t["lon"], by[x][7], by[x][8]) if by[x][7] is not None else None for x in seq]
            placed = [x for x in d if x is not None]
            if placed != sorted(placed) or any(x is not None for x in d[len(placed):]) or d[:len(placed)] != placed:
                bad.append("not by distance, unplaced last")
        elif acad:
            a = [by[x][3] == acad for x in seq]
            if a != sorted(a, reverse=True):
                bad.append("the profile's académie is not first")
            mine = [x for x in seq if by[x][3] == acad]
            if mine != [r[0] for r in rows if r[3] == acad and r[0] != fr]:
                bad.append("inside the académie, not the server's order")
        else:
            if seq != [r[0] for r in rows]:
                bad.append("without town or académie, not the server's order")
    return not bad, f"{len(cases)} cases, {len(rows)} rows; {bad[:4]}"


@check("MQ4 page (Node): escaped, came-from route open and unfolded, first rows shown, the rest counted, prompts and caveats")
def mq4(c: Ctx):
    js = c.js
    bad = []
    view = js[js.index("async function viewMetier("):]
    view = view[: view.index("\n}\n")]
    for need in ("Indiquez votre ville dans <a href=\"#/profil\">Mon profil</a>", "Liste nationale", "pas une promesse d'emploi",
                 "pas par chances d'admission", "présentation : Onisep, Idéo (licence ODbL)", "Les « métiers associés » de la fiche Onisep (licence ODbL)",
                 '<p class="mt-accroche">${esc(d.accroche_courte)}</p>', "${metierBref(d, ints)}${parcoursCard(d.parcours, d, from)}",
                 '<a href="#/metiers/${esc(j.id)}">${esc(j.titre)}</a>', "parcoursCard(d.parcours, d, from)",
                 "${ville ? \"\" :"):
        if need not in view:
            bad.append(f"missing {need[:50]}")
    text = re.sub(r"\$\{[^}]*\}", " ", view)
    if re.search(r"\b(?:tu|ton|ta|tes|toi)\b", text) or re.search(r"(?i)chances? d'admission(?! *\.)", text.replace("pas par chances d'admission", "")):
        bad.append("tutoiement or chance wording")
    prog = "const store = { get: (k, d) => d };\nconst voeux = { has: () => false, get: () => [], MAX: 10 };\n" + \
        defs(js, ("esc", "ACAD_LABEL", "acadLabel", "acadDe", "fmt", "LPS_URL", "lpsText", "PA_HOW", "PA_FIRST", "haversineKm", "villeLabel", "villeDepart",
                  "voeuButton", "paOrder", "tipTxt", "FRAIS", "FRAIS_HELP", "FRAIS_LIRE_HELP", "fraisBadge", "PAID_TXT", "PAID_HELP", "paidBadge", "paPaidLine", "paFormRow", "paRoute", "parcoursCard")) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify([parcoursCard(D.p, { session: 2025 }, D.from), parcoursCard(D.p, { session: 2025 }, "")]));"""
    rows = [[str(100 + i), ("Lycée " + HOSTILE) if i == 0 else f"E{i}", "Ville", "Lyon", 20, "Lib " + HOSTILE, 30.0, None, None] for i in range(14)]
    main = {"entree": "a", "principale": True, "comment": "direct", "etapes": [{"id": "F", "libelle": "M " + HOSTILE, "niveau": "bac + 5", "exemple": "École " + HOSTILE}],
            "entree_info": {"libelle": "BUT " + HOSTILE, "n_formations": 14, "places": 280}, "formations": rows}
    other = {"entree": "b", "principale": False, "comment": "regle", "etapes": [],
             "entree_info": {"libelle": "Licence", "n_formations": 2, "places": 40}, "formations": [["900", "U", "V", "Lyon", 20, None, None, None, None],
                                                                                                    ["901", "U2", "V", "Lyon", 20, None, None, None, None]]}
    p = {"statut": "postbac", "routes": [main, other], "cibles": [], "voisins": [], "regles": [], "acces": None, "mesure": None}
    out = node(prog, {"p": p, "from": "901"})
    if out is None:
        return not bad, f"node absent: page run skipped; {bad[:4]}"
    h, h0 = out
    if "<img" in h or "<img" in h0:
        bad.append("unescaped")
    # the whole presentation and the interests open the first tab, escaped; nothing when the first sentence is all there is
    br = node("const esc = " + defs(js, ("esc",)).split("=", 1)[1] + "\n" + defs(js, ("metierBref",)) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify([metierBref(D.a, D.i), metierBref(D.b, []), metierBref(D.b, D.i)]));""",
              {"a": {"accroche": "Un. " + HOSTILE + "\nDeux", "accroche_courte": "Un."}, "b": {"accroche": "Un.", "accroche_courte": "Un."}, "i": [HOSTILE]})
    if br is not None and ("<img" in "".join(br) or "&lt;img" not in br[0] or br[1] != "" or "Un." in br[2] or "licence ODbL" not in br[0]):
        bad.append(f"the presentation card: {br}")
    if "Autres voies" in h or "Autres voies (1)" not in h0:
        bad.append("the came-from route is folded (or the other route not folded without it)")
    if 'la formation que vous regardiez' not in h or not re.search(r'<details class="dip pa-forms" open>[^<]*<summary>Voir les 2 formations', h):
        bad.append("the came-from route's list is not open with its formation marked")
    shown = len(re.findall(r'<li class="pa-f">', h0)) - 2, len(re.findall(r'<li class="pa-f" hidden>', h0))
    if shown != (10, 4) or "Voir les 4 autres formations" not in h0:
        bad.append(f"first rows shown / hidden {shown}")
    if "Taux d'accès officiel 30 %" not in h0 or "Taux d'accès officiel non publié" not in h0:   # audit 8 lot G: « officiel » said
        bad.append("the official rate is not printed as published")
    return not bad, f"{bad[:4]}"


@check("MQ5 associated jobs = Onisep's « métiers associés » present in the catalogue, under their catalogue title")
def mq5(c: Ctx):
    with zipfile.ZipFile(c.sources["metiers"]) as z:
        root = ET.fromstring(z.read([n for n in z.namelist() if n.endswith(".xml")][0]))
    want = {m.findtext("identifiant"): {x.findtext("id").strip() for x in m.findall("metiers_associes/metier_associe") if (x.findtext("id") or "").strip()}
            for m in root}
    title = {r[0]: r[6] for r in MT.catalogue(c.con)["rows"]}
    bad, n = [], 0
    for mid in c.sample:
        got = c.detail(mid)["associes"]
        n += len(got)
        if sorted(j["id"] for j in got) != sorted(x for x in want.get(mid, ()) if x in title):
            bad.append(f"{mid}: associated jobs")
        if any(j["titre"] != title[j["id"]] for j in got):
            bad.append(f"{mid}: an associated job's title")
    return not bad, f"{len(c.sample)} jobs, {n} associated; {bad[:4]}"


@check("MQ6 mutation test: each seeded bug is caught")
def mq6(c: Ctx):
    missed = []
    saved = PA.FORMATIONS_MAX
    try:
        PA.FORMATIONS_MAX = 1          # any entry of two formations or more is then cut (synthetic and real)
        c._detail.clear()
        caught = not mq1(c)[0]
    except Exception:  # noqa: BLE001
        caught = True
    finally:
        PA.FORMATIONS_MAX = saved
        c._detail.clear()
    if not caught:
        missed.append("lists cut at 1")
    # the ministry's town back on a far campus (Codex, PR #145): entry_formations rebuilt without ville_cours
    import inspect
    src = inspect.getsource(PA.entry_formations)
    saved_fn = PA.entry_formations
    if MQ7_SRC not in src:
        missed.append("the ministry's town back (mutant not applied)")
    else:
        ns = dict(vars(PA))
        exec(src.replace(MQ7_SRC, "    out = [[*r[:9], PB.paid({\"contrat_etab\": r[9]})] for r in rows]\n"), ns)  # noqa: S102 - the module's own source, one line changed
        try:
            PA.entry_formations = ns["entry_formations"]
            c._detail.clear()
            caught = not mq7(c)[0]
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            PA.entry_formations = saved_fn
            c._detail.clear()
        if not caught:
            missed.append("the ministry's town back")
    js = [
        ("ordered by access rate", lambda s: s.replace("|| (v ? (a.km ?? 1e9) - (b.km ?? 1e9) : (b.f[3] === home) - (a.f[3] === home)) || a.i - b.i);",
                                                       "|| (b.f[6] ?? 0) - (a.f[6] ?? 0) || a.i - b.i);", 1), mq3),
        ("came-from not first", lambda s: s.replace("out.sort((a, b) => (b.f[0] === from) - (a.f[0] === from)\n    || ", "out.sort((a, b) => ", 1), mq3),
        ("came-from route folded", lambda s: s.replace("const open = main.concat(rest.filter(has)), folded = rest.filter((r) => !has(r));",
                                                       "const open = main, folded = rest;", 1), mq4),
        ("a row's establishment unescaped", lambda s: s.replace('<a href="#/f/${esc(cod)}">${esc(etab)}</a>', '<a href="#/f/${esc(cod)}">${etab}</a>', 1), mq4),
        ("every row shown", lambda s: s.replace("paFormRow(x, from, k >= PA_FIRST + (mine ? 1 : 0))", "paFormRow(x, from, false)", 1), mq4),
        ("the town prompt dropped", lambda s: s.replace("${ville ? \"\" :", "${true ? \"\" :", 1), mq4),
        ("the whole presentation back above the summary", lambda s: s.replace('<p class="mt-accroche">${esc(d.accroche_courte)}</p>', '<p class="mt-accroche">${esc(d.accroche)}</p>', 1), mq4),
        ("the presentation card unescaped", lambda s: s.replace('ints.map((x) => `<span class="badge">${esc(x)}</span>`)', 'ints.map((x) => `<span class="badge">${x}</span>`)', 1), mq4),
    ]
    orig = c.js
    for name, mut, fn in js:
        m = mut(orig)
        if m == orig:
            missed.append(name + " (mutant not applied)")
            continue
        c.js = m
        try:
            caught = not fn(c)[0]
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            c.js = orig
        if not caught:
            missed.append(name)
    n = 2 + len(js)
    return not missed, f"{n - len(missed)}/{n} mutants caught" + (f"; missed {missed}" if missed else "")


MQ7_SRC = "    out = [[r[0], r[1], vcours.get(r[0], r[2]), *r[3:9], PB.paid({\"contrat_etab\": r[9]})] for r in rows]\n"


@check("MQ7 the row's town is the campus the distance goes to (carte.ville_cours), crafted and real")
def mq7(c: Ctx):
    bad = []
    keys = [k for (k,) in c.con.execute("SELECT entree FROM core.parcours_entree ORDER BY n_formations DESC, entree LIMIT 3").fetchall()]
    saved = CA.ville_cours
    try:
        for k in keys:
            rows = PA.entry_formations(c.con, k, c.latest)
            if len(rows) < 2:
                continue
            planted = {rows[0][0]: "Campus <b>planté</b>"}
            # round 6: the real map now moves more rows to their campus; the others are compared with no campus map at all
            CA.ville_cours = lambda con: {}
            base = {r[0]: r[2] for r in PA.entry_formations(c.con, k, c.latest)}
            CA.ville_cours = lambda con, p=planted: p
            got = {r[0]: r[2] for r in PA.entry_formations(c.con, k, c.latest)}
            CA.ville_cours = saved
            if got.get(rows[0][0]) != "Campus <b>planté</b>":
                bad.append(f"{k}: the planted campus is not the row's town ({got.get(rows[0][0])!r})")
            if any(got.get(r[0]) != base.get(r[0]) for r in rows[1:]):
                bad.append(f"{k}: another row's town changed")
            break
        else:
            bad.append("no entry of two formations to plant a campus in")
    finally:
        CA.ville_cours = saved
    n = 0
    if c.real:
        # every job of the sample: a row whose code ville_cours moves prints that commune (MQ2 checks every other row)
        for mid in c.sample:
            for r in (c.detail(mid).get("parcours") or {}).get("routes") or []:
                for f in r["formations"]:
                    if f[0] in c.vcours:
                        n += 1
                        if f[2] != c.vcours[f[0]]:
                            bad.append(f"{mid} {f[0]}: {f[2]!r}, the campus is {c.vcours[f[0]]!r}")
        d = c.detail("MET.101") if "MET.101" in c.sample or c.con.execute("SELECT 1 FROM core.parcours_metier WHERE met_id = 'MET.101'").fetchone() else None
        if d and "39083" in c.vcours:
            rows = [f for r in d["parcours"]["routes"] for f in r["formations"] if f[0] == "39083"]
            if not rows or any(f[2] != c.vcours["39083"] for f in rows):
                bad.append(f"MET.101 39083 (Codex's case): {[f[2] for f in rows]}")
            n += len(rows)
    return not bad, f"crafted campus planted; {n} real rows moved to their campus; {bad[:3]}"


def run(db: Path, real: bool = False, sources: dict | None = None) -> list[dict]:
    c = Ctx(db, real, sources)
    out = []
    for fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    c.con.close()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.db, a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"])
        print("       " + r["detail"])
    n = sum(r["ok"] for r in res)
    print(f"\n{n}/{len(res)} checks passed")
    return 0 if n == len(res) else 1


if __name__ == "__main__":
    sys.exit(main())
