#!/usr/bin/env python3
"""Red team: the all-candidates access rate reads the same on every page (audit 10, PR 4).

MC1 the 2026 rate of a list row, of the adult's list, of the comparator and of « Compléter ma liste » is the search card's, the formation
    page's and the plain division of the report's own counts; a formation without a report of that campaign carries none
MC2 the comparator says which formation is off the newest map, exactly the ones Mes vœux says
MC3 the page's one cell: the newest campaign first (« 2026 » alone: owner, 24 December 2026), the ministry's own figure under it, both dated, escaped
MC4 the wiring: the six lists draw that cell, under one name; the comparator has both rows; the computed rate is explained under each
MC5 browser (--browser): one figure for one formation on Mes vœux, the printed page, the shared list and the comparator; 0 JS errors
MC6 mutants, in memory
Usage: python scripts/redteam_memes_chiffres.py [--real] [--browser] [--db path]"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time
import types
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import duckdb  # noqa: E402

import nodefile  # noqa: E402
import redteam_robustesse as RB  # noqa: E402

RP_PY, VX_PY, API_PY, APP = (ROOT / "suptracker" / x for x in ("rapports.py", "voeux.py", "api.py", "static/app.js"))
API_PY = apitext.API
top = RB.top
HOST = "<img src=x>"


def module(path: Path, src: str, name: str):
    m = types.ModuleType(f"suptracker.{name}")
    m.__package__, m.__file__ = "suptracker", str(path)
    exec(compile(src, str(path), "exec"), m.__dict__)  # noqa: S102
    return m


def crafted():
    """A small warehouse: 1 = both campaigns, 2 = no 2026 report, 3 = a 2026 report without a confirmed vœu, 4 = more ranked than
    confirmed (never a rate), 5 = new on the map with its first report, 6 = a report of the ministry's own campaign only."""
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.formation_year AS SELECT * FROM (VALUES ('1', 2025), ('2', 2025), ('3', 2025), ('4', 2025), ('6', 2025), ('1', 2024)) t(cod_aff_form, session)")
    con.execute("CREATE TABLE core.rapport AS SELECT * FROM (VALUES ('1', 2026, 300, 80), ('1', 2025, 300, 201), ('3', 2026, 0, 0), ('4', 2026, 10, 12),"
                " ('5', 2026, 8, 1), ('6', 2025, 10, 5)) t(cod_aff_form, session, confirmes, en_position)")
    return con


def mc1_crafted(R) -> list:
    con = crafted()
    try:
        got = R.taux_suivants(con, list("123456"))
        want = {"1": {"session": 2026, "taux": 26.7}, "5": {"session": 2026, "taux": 12.5, "peu": 8}}      # audit 12: 8 candidates, said
        out = [] if got == want else [("crafted", got)]
        if R.taux_suivants(con, []) != {} or R.taux_suivants(duckdb.connect(), ["1"]) != {}:
            out.append("no code, or no table")
        return out
    finally:
        con.close()


def reference(con) -> dict:
    if not con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'rapport'").fetchone()[0]:
        return {}
    y = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0] + 1
    return {c: (y, 100 * k / n) for c, n, k in con.execute(
        "SELECT cod_aff_form, confirmes, en_position FROM core.rapport WHERE session = ? AND confirmes > 0 AND en_position <= confirmes", [y]).fetchall()}


def sample(con, n: int = 24) -> list[str]:
    """Codes of the latest campaign, half with a 2026 report far from the ministry's rate, some without one, some off the map."""
    ref = reference(con)
    y = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    rows = con.execute("SELECT cod_aff_form, taux_acces_ens FROM core.formation_year WHERE session = ? AND taux_acces_ens IS NOT NULL ORDER BY hash(cod_aff_form)", [y]).fetchall()
    loin = [c for c, t in rows if c in ref and abs(ref[c][1] - t) >= 20][: n // 2]
    sans = [c for c, _ in rows if c not in ref][: n // 4]
    from suptracker import liste as LI
    a = LI.absentes(con)
    return list(dict.fromkeys(loin + sans + (list(a["codes"])[: n // 4] if a.get("retirees") else []) + [c for c, _ in rows]))[:n]


def close(got, want) -> bool:
    return (got is None and want is None) if want is None or got is None else got["session"] == want[0] and abs(got["taux"] - want[1]) <= 0.051


def mc1(con, R, V, real: bool) -> list:
    ref, out, cods = reference(con), [], sample(con)
    from suptracker import carte as CA
    got = R.taux_suivants(con, cods)
    card = CA.suivants(con)
    page = module(RP_PY, RP_PY.read_text(encoding="utf-8"), "rapports_page")
    s = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    for c in cods:
        if not close(got.get(c), ref.get(c)):
            out.append(("the report's own counts", c, got.get(c), ref.get(c)))
        k = (card.get(c) or {}).get("taux")
        if (k or None) != got.get(c):
            out.append(("the search card's", c, got.get(c), k))
        p = page.campagne_suivante(con, c, s) if c in got else None
        if c in got and (not p or p["taux"] != got[c]["taux"] or p["session"] != got[c]["session"]):
            out.append(("the page's", c, got[c], p and p["taux"]))
    V.RP = R
    for serie, d in (("bg", "MATHS+PC"), ("bt", None)):
        r = V.evaluate(con, cods, serie=serie, dkey=d, mention="ab")
        for v in r["voeux"]:
            if v.get("taux_suivant") != got.get(v["cod_aff_form"]):
                out.append(("Mes vœux", serie, v["cod_aff_form"], v.get("taux_suivant")))
    if real and not (sum(c in got for c in cods) >= 8 and sum(c not in got for c in cods) >= 4):
        out.append("sample")
    return out[:4]


def mc2(con, db: Path, cods: list[str]) -> list:
    """The routes, on the real warehouse: comparator, adult's list, « Compléter »."""
    os.environ["SUPTRACKER_DB"] = str(db)
    os.environ.setdefault("SUPTRACKER_ANALYTICS", "off")
    from fastapi.testclient import TestClient

    from suptracker import carte_suivie as CS
    from suptracker.api import _con, app
    _con.cache_clear()            # the app keeps its connection: the run before this one read another warehouse
    cl, ref, out = TestClient(app), reference(con), []
    gone, e = set(CS.retirees(con)), CS.etat(con)
    for i in range(0, 12, 6):
        for f in cl.get("/api/compare", params={"ids": ",".join(cods[i:i + 6])}).json()["formations"]:
            c = f["record"]["cod_aff_form"]
            if not close(f.get("taux_suivant"), ref.get(c)):
                out.append(("comparator", c, f.get("taux_suivant"), ref.get(c)))
            if f.get("hors_carte") != (e["session"] if e["actif"] and c in gone else None):
                out.append(("comparator off the map", c, f.get("hors_carte")))
    d = [g for g in gone if con.execute("SELECT count(*) FROM core.formation_year WHERE cod_aff_form = ? AND session = 2025", [g]).fetchone()[0]][:2]
    if d:
        for f in cl.get("/api/compare", params={"ids": ",".join(d)}).json()["formations"]:
            if f.get("hors_carte") != e["session"]:
                out.append(("comparator off the map not said", f["record"]["cod_aff_form"]))
    for v in cl.get("/api/reorientation/voeux", params={"ids": ",".join(cods[:20])}).json()["voeux"]:
        if not close(v.get("taux_suivant"), ref.get(v["cod_aff_form"])):
            out.append(("adult's list", v["cod_aff_form"], v.get("taux_suivant")))
    fs = cl.get("/api/reorientation", params={"diplome": "BUT"}).json()["formations"]
    bad = [f["cod_aff_form"] for f in fs if not close(f.get("taux_suivant"), ref.get(f["cod_aff_form"]))]
    if bad or not fs:
        out.append(("adults' table", len(fs), bad[:3]))
    amb = [c for (c,) in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
        AND taux_acces_ens < 40 AND fili = 'Licence' AND fil_lib_voe_acc ILIKE '%Economie et gestion%' ORDER BY cod_aff_form LIMIT 2""").fetchall()]
    r = cl.get("/api/voeux/completer", params={"ids": ",".join(amb), "serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "ab"}).json()
    rows = [f for g in r.get("filieres") or [] for f in g["formations"]]
    # with an average the page asks for the pool and reads it itself (completerLocal): the same rates on its candidates
    r = cl.get("/api/voeux/completer", params={"ids": ",".join(amb), "serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "ab", "pool": "true"})
    reserve = [f for g in r.json().get("filieres") or [] for f in g["candidates"]] if r.status_code == 200 else []
    for name, fs in (("Compléter", rows), ("Compléter with an average", reserve)):
        if any(not close(f.get("taux_suivant"), ref.get(f["cod_aff_form"])) for f in fs) or not fs:
            out.append((name, len(fs)))
    return out[:4]


CELL = r"""
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const isNum = (x) => typeof x === "number" && Number.isFinite(x), pct = (x) => (isNum(x) ? `${String(x).replace(".", ",")} %` : "—"), nbspPct = (x) => x;
const estimTag = () => "[ESTIM]";
"""


def mc34(js: str) -> list:
    out = []
    H = HOST
    src = CELL + "\n".join((re.search(r"(?m)^const SUIV_EXPLAIN = .*$", js)[0], re.search(r"(?m)^const tousNote = .*$", js)[0], re.search(r"(?m)^const suivPeu = .*$", js)[0], top(js, "tauxTousCell")))
    src += f"""
console.log(JSON.stringify([tauxTousCell(67, 2025, {{session: 2026, taux: 26.7}}), tauxTousCell(67, 2025, null), tauxTousCell(null, 2025, {{session: 2026, taux: 0}}),
  tauxTousCell(null, 2025, null), tauxTousCell(67, {json.dumps(H)}, {{session: {json.dumps(H)}, taux: 5}}), tauxTousCell(67, 2025, {{session: 2026, taux: null}}),
  tousNote([{{}}, {{taux_suivant: {{session: 2026, taux: 1}}}}]), tousNote([{{}}]), tauxTousCell("67", 2025, undefined)]));"""
    r = nodefile.run(["node", "-e", src], capture_output=True, text=True, timeout=30)
    if r.returncode:
        return [("node", r.stderr[-300:])]
    a = json.loads(r.stdout)
    txt = [re.sub(r"<[^>]+>", "|", x) for x in a]
    if not re.fullmatch(r"26,7 %\|2026\|\|2025 \(officiel\) : 67 %\|", txt[0]):
        out.append(("both campaigns, the newest first, no estimate word", txt[0]))
    if txt[1] != "67 %|2025 (officiel)|" or txt[5] != txt[1] or txt[3] != "—" or txt[8] != "—":
        out.append(("one campaign or none", txt[1], txt[3], txt[5], txt[8]))
    if not txt[2].startswith("0 %|2026|") or "officiel" in txt[2]:
        out.append(("a published zero, no figure of the ministry", txt[2]))
    if "<img" in a[4]:
        out.append(("escape", a[4][:120]))
    if "publiés par Parcoursup" not in a[6] or "2026" not in a[6] or a[7] != "":
        out.append(("the sentence under the table", a[6][:120], a[7]))
    for name, n in (("viewVoeux", 1), ("viewUnePage", 1), ("viewListe", 1), ("viewReorientation", 1), ("viewVoeuxReo", 1), ("loadCompleter", 1)):
        b = lists(js).get(name, "")
        if b.count("tauxTousCell(") != n:
            out.append(("a list without the one cell", name, b.count("tauxTousCell(")))
        if name != "loadCompleter" and "tousNote(" not in b:
            out.append(("a list that does not explain the computed rate", name))
    if re.search(r'data-label="Taux d\'accès officiel(, tous candidats| \$\{esc\(d\.session\)\})"', js):
        out.append("an official-only column is back")
    c = top(js, "viewCompare")
    i, j = c.find("Taux d'accès ${esc(cmpSv.session)}, tous candidats`"), c.find('["Taux d\'accès officiel "')
    if not 0 < i < j or "...(cmpSv ? [[" not in c or "pct(f.taux_suivant.taux)" not in c or "${tousNote(F)}" not in c:
        out.append("the comparator's two rows")
    if "f.hors_carte ?" not in c or "Absente de la carte Parcoursup ${esc(f.hors_carte)}" not in c or "fermée ou renommée" not in c:
        out.append("the comparator's word on a formation off the map")
    return out


def lists(js: str) -> dict:
    """The text of each view that draws a list, by a mark only it carries (from its own top-level function)."""
    marks = {"viewVoeux": 'class="stack vx-table"', "viewUnePage": 'class="stack up-table"', "viewListe": 'id="liste-print"', "viewReorientation": 'id="reo-me"',
             "viewVoeuxReo": "`voeux:reo:", "loadCompleter": "/api/voeux/completer?"}
    starts = [m.start() for m in re.finditer(r"(?m)^(?:async )?function ", js)] + [len(js)]
    out = {}
    for name, mark in marks.items():
        k = js.find(mark)
        if k >= 0:
            a = max(x for x in starts if x <= k)
            out[name] = js[a:min(x for x in starts if x > k)]
    return out


BROWSER = r"""
const {chromium} = require('playwright');
(async () => {
  const [base, cod, off] = process.argv.slice(-3), b = await chromium.launch(), errs = [];
  const p = await b.newPage({ viewport: { width: 390, height: 844 } });
  p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(base + '/#/aide'); await p.waitForSelector('#view h1');
  await p.evaluate(([c, o]) => { store.set('profile', { serie: 'bg', spe1: 'MATHS', spe2: 'PC', mention: 'b', academie: 'Lyon' }); voeux.add(c); basket.set([c, o]); }, [cod, off]);
  const o = {};
  for (const [k, h, sel] of [['voeux', '#/voeux', '.vx-table'], ['page', '#/une-page', '.up-table'], ['liste', `#/liste/${cod}`, '.stack'], ['cmp', '#/compare', 'table.cmp']]) {
    await p.goto(base + '/' + h); await p.waitForSelector('#view ' + sel, { timeout: 45000 });
    o[k] = await p.evaluate((s) => document.querySelector('#view ' + s).innerText.replace(/[\u202f\u00a0]/g, ' '), sel);
    o.large = Math.max(o.large || 0, await p.evaluate(() => document.documentElement.scrollWidth - innerWidth));
  }
  console.log(JSON.stringify({ ...o, errs })); await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def check(name: str):
    def deco(f):
        f.check_name = name
        return f
    return deco


@check("MC5 browser: one figure on four pages")
def mc5(con, db: Path) -> list:
    """Skipped without --browser and the real warehouse: run() says so; the nightly and the CI's browser jobs fail on a skip."""
    from suptracker import carte_suivie as CS
    ref, gone = reference(con), sorted(CS.retirees(con))
    y = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    cod, off_rate = next((c, t) for c, t in con.execute("SELECT cod_aff_form, taux_acces_ens FROM core.formation_year WHERE session = ? AND taux_acces_ens > 50 "
                                                        "ORDER BY cod_aff_form", [y]).fetchall() if c in ref and t - ref[c][1] > 25 and c not in gone)
    hors = next(c for c in gone if con.execute("SELECT count(*) FROM core.formation_year WHERE cod_aff_form = ? AND session = ?", [c, y]).fetchone()[0])
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           env={**os.environ, "SUPTRACKER_DB": str(db), "SUPTRACKER_ANALYTICS": "off"})
    try:
        for _ in range(240):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=2)
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}", cod, hors], capture_output=True, text=True, timeout=300)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    if r.returncode:
        return [("browser", r.stderr[-300:])]
    o = json.loads(r.stdout)
    f = lambda x: f"{x:.1f}".replace(".", ",").removesuffix(",0") + " %"  # noqa: E731
    out = [("the newest rate or the official one is missing", k, cod) for k in ("voeux", "page", "liste", "cmp") if f(ref[cod][1]) not in o[k] or f(off_rate) not in o[k]]
    if "fermée ou renommée" not in o["cmp"] or o["large"] > 0 or o["errs"]:
        out.append((o["large"], o["errs"], "off the map" if "fermée ou renommée" not in o["cmp"] else ""))
    return out


RP_M = [("the ministry's own campaign", "    y = con.execute(\"SELECT max(session) FROM core.formation_year\").fetchone()[0] + 1\n    return {c:",
         "    y = con.execute(\"SELECT max(session) FROM core.formation_year\").fetchone()[0]\n    return {c:"),
        ("upside down", '{c: {"session": y, "taux": rate(k, n), **peu(n)} for c, n, k', '{c: {"session": y, "taux": rate(n, k), **peu(n)} for c, n, k'),
        ("more ranked than confirmed", "WHERE session = ? AND confirmes > 0 AND en_position <= confirmes AND list_contains", "WHERE session = ? AND confirmes > 0 AND list_contains")]
VX_M = [("Mes vœux forgets it", "    dater(con, out)\n", ""),
        ("one rate for every row", 'r["taux_suivant"] = sv[r["cod_aff_form"]]', 'r["taux_suivant"] = next(iter(sv.values()))')]
JS_M = [("« estimation » back in the cell", "${esc(sv.session)}${suivPeu(sv)}</div>${isNum(taux)", '${esc(sv.session)} ${estimTag("", false, true)}</div>${isNum(taux)'),
        ("the official figure dropped", "${esc(session)} (officiel) : ${nbspPct(pct(taux))}</div>` : \"\"}`;", '</div>` : ""}`;'),
        ("unescaped year", 'tous-src">${esc(sv.session)}', 'tous-src">${sv.session}'),
        ("a text drawn as a number", 'return isNum(taux) ? `${nbspPct(pct(taux))}<div class="muted small tous-src">', 'return taux ? `${nbspPct(pct(taux))}<div class="muted small tous-src">'),
        ("the printed page back on last year", "tauxTousCell(v.status === \"ok\" ? off : null, d.session, v.taux_suivant)", "pct(off)"),
        ("the shared list back on last year", "${tauxTousCell(rate, d.session, v.taux_suivant)}", "${pct(rate)}"),
        ("the comparator's newest row gone", "...(cmpSv ? [[", "...(false ? [["),
        ("off the map unsaid in the comparator", "f.hors_carte ?", "false ?")]


def run(db: Path, real: bool, browser: bool = False) -> list[dict]:
    con = duckdb.connect(str(db), read_only=True)
    try:
        rp, vx, js = (p.read_text(encoding="utf-8") for p in (RP_PY, VX_PY, APP))

        def server(a: str, b: str) -> list:
            R = module(RP_PY, a, "rapports_mc")
            return mc1_crafted(R) + mc1(con, R, module(VX_PY, b, "voeux_mc"), real)
        out = [("MC1 one 2026 rate: the report's counts, the card, the page, Mes vœux", server(rp, vx)), ("MC3-4 one cell, one name, in every list", mc34(js))]
        if real:
            out.append(("MC2 comparator, adults, Compléter; off the map said", mc2(con, db, sample(con))))
        if real and browser:
            out.append((mc5.check_name, mc5(con, db)))
        else:
            skip = {"check": mc5.check_name, "ok": True, "detail": "browser check skipped (--browser with the real warehouse)"}
        missed = []
        for src, muts, f in ((rp, RP_M, lambda s: mc1_crafted(module(RP_PY, s, "rapports_mc"))), (vx, VX_M if real else [], lambda s: server(rp, s)), (js, JS_M, mc34)):
            for lab, x, y in muts:
                if src.count(x) != 1:
                    missed.append(f"{lab}: anchor found {src.count(x)} times")
                    continue
                try:
                    if not f(src.replace(x, y)):
                        missed.append(lab)
                except Exception:  # noqa: BLE001  a crash is a catch
                    pass
        n = len(RP_M) + len(VX_M if real else []) + len(JS_M)
        out.append((f"MC6 mutants: {n - len(missed)}/{n} caught", missed))
        return [{"check": k, "ok": not v, "detail": str(v[:3])} for k, v in out] + ([] if real and browser else [skip])
    finally:
        con.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = ap.parse_args()
    res = run(a.db, a.real, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "" if r["ok"] else r["detail"][:900])
    sys.exit(any(not r["ok"] for r in res))


if __name__ == "__main__":
    main()
