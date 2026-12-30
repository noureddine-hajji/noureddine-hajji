"""Red team of the lighter « Où je me situe » (audit 12, lot 2, 27 December 2026).

    python scripts/redteam_situe_leger.py [--db data/suptracker.duckdb] [--real] [--browser]

SL1 the answer is the old one minus the fields named here, every other value untouched (written again here: the oracle)
SL2 no function the page's list goes through reads a dropped field of a formation
SL3 real: on the largest types, the same oracle on the served bytes, at least a fifth lighter
SL4 browser: « Où je me situe » rendered from the served answer and from the complete one is the same page, letter for letter, and the page
    reads none of the dropped fields, whatever the formations drawn (every read of them is recorded)
SL5 mutants, in memory
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from suptracker import journey as J  # noqa: E402

CHECKS: list = []
# the list decided on 27 December 2026, written apart from the code; 31 December 2026: `filiere` too, the row prints its search card's title
# (`formation` and its three companions of carte.nom_carte, added by the address before the same view: redteam_situe_noms.py)
RETIRES = {"filiere", "complement", "contrat_etab", "fiche_url", "select_form", "subwish_flag", "s_camps", "s_zero_camps", "years", "academie"}
SOUS = {"trend": {"acc_tot"}, "group": {"group", "specialty_split"}}
# what a row of the list goes through in app.js, from the answer to the cell
PAGE = ("stage2Local", "relire", "lire", "presSeuilDe", "lecturesDe", "zoneBadgeOf", "zoneAxisNote", "situeTaux", "bgCell", "moyRange", "scatter",
        "carteSortName", "spark", "offerBadges", "offerList", "repereCell", "presSeuil", "sautDe", "fiabiliteOf",
        "situeMention", "situeTitre", "situeMots", "situeCle", "situeMemes", "situeNumero", "situePayant", "situeFrais", "situeNomHtml", "situeBouton")


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db=None, real=False, browser=False):
        self.db, self.real, self.browser = db, real, browser
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text(encoding="utf-8")


def attendu(f: dict, passee: bool) -> dict:
    """The served formation, from the complete one: the plain definition."""
    out = {}
    for k, v in f.items():
        if k in J.STAGE2_DROPPED or k in RETIRES or (k == "repere" and passee):
            continue
        s = SOUS.get(k, set())
        if isinstance(v, list) and s:
            v = [{a: b for a, b in x.items() if a not in s} for x in v]
        elif isinstance(v, dict) and s:
            v = {a: b for a, b in v.items() if a not in s}
        out[k] = J._round(v)
    return out


FAUX = {"cod_aff_form": "1", "etablissement": "Lycée é", "zone": "cible", "cdf": 0.1234567891, "filiere": "Droit", "complement": "x", "contrat_etab": "Public",
        "fiche_url": "https://x", "fili": "BTS", "select_form": "s", "subwish_flag": True, "s_camps": 2, "s_zero_camps": 0, "years": 4,
        "academie": "Lyon", "apprentissage": False, "bg": 1, "repere": {"taux_hat": 0.5}, "home_academie": True, "fiabilite": "forte",
        "trend": [{"session": 2025, "cdf": 0.7654321987, "taux_acces_ens": 12.0, "acc_tot": 30, "kt": 3, "kb": 1, "n": 9}, {"session": 2024, "cdf": None}],
        "group": {"group": 1, "label": "Tous", "last_called_rank": 9, "specialty_split": False, "ambiguous": False}, "lec": {"n": 3, "s": [[1, 2]]}}


@check("SL1 the served formation is the complete one minus the named fields; the ranges go only once their campaign is over")
def sl1(c):
    bad = []
    for cal, passee in (({"passee": True, "level": 0.8}, True), ({"passee": False}, False), (None, False)):
        for f in (FAUX, {**FAUX, "group": None, "trend": []}):
            avant = json.dumps(f)
            got = J.public_stage2({"session": 2025, "calibration": cal, "formations": [f]})
            if got != {"session": 2025, "calibration": cal, "formations": [attendu(f, passee)]}:
                bad.append(("answer", passee))
            if json.dumps(f) != avant:
                bad.append("the complete formation was changed")
    return not bad, bad


def corps(js: str, nom: str) -> str:
    m = re.search(r"^(?:async )?function " + nom + r"\(|^const " + nom + r" = ", js, re.M)
    if not m:
        raise LookupError(nom)
    fin = re.search(r"^(?:async )?function |^const |^let |^// ----", js[m.end():], re.M)
    return js[m.start():m.end() + (fin.start() if fin else 0)]


@check("SL2 no function a row of the list goes through reads a dropped field; one page only asks this answer")
def sl2(c):
    bad = []
    for nom in PAGE:
        b = corps(c.js, nom)
        bad += [(nom, k) for k in RETIRES if re.search(r"\b(?!META\b)\w+\??\." + k + r"\b", b)]
        bad += [(nom, f"group.{k}") for k in SOUS["group"] if re.search(r"\bgroup\??\." + k + r"\b", b)]
    vue = corps(c.js, "viewParcours")
    bad += [("viewParcours", f"group.{k}") for k in SOUS["group"] if re.search(r"\bgroup\??\." + k + r"\b", vue)]
    bad += [(nom, "trend.acc_tot") for nom in ("spark", "relire", "lire", "presSeuilDe") if "acc_tot" in corps(c.js, nom)]
    bad += [("viewParcours", k) for k in RETIRES if re.search(r"(?<!\w)f\??\." + k + r"\b", vue)]
    if len(re.findall(r"api\(`/api/journey/stage2", c.js)) != 1 or "api(`/api/journey/stage2" not in vue:
        bad.append("another page asks this answer: check what it reads")
    return not bad, bad


@check("SL3 real: the served bytes of the largest types are the oracle's, at least a fifth lighter")
def sl3(c):
    if not c.real:
        return True, "skipped (run with --real)"
    from suptracker import api as A, calibration as CAL, carte as CA
    bad, poids = [], {}
    for serie, dkey, m, t in (("bg", "HGGSP+SES", "ab", "bts service"), ("bt", None, "b", "but production"), ("bp", None, "sansmention", "bts agricole")):
        con = A._con().cursor()
        res = J.stage2(con, dkey, m, t, "Lyon", serie=serie)
        gone = set(A.CSV.retirees(con))
        res["formations"] = [{**f, **CA.nom_carte(f)} for f in res["formations"] if f["cod_aff_form"] not in gone]
        CAL.attach(con, res, m)
        passee = bool((res["calibration"] or {}).get("passee"))
        lourd = {**res, "formations": [{k: J._round(v) for k, v in f.items() if k not in J.STAGE2_DROPPED} for f in res["formations"]]}
        body = A._stage2(dkey, m, t, "Lyon", None, serie, None, None, None).body
        if json.loads(body) != json.loads(A._json_bytes({**res, "formations": [attendu(f, passee) for f in res["formations"]]})):
            bad.append((serie, t, "not the oracle"))
        poids[t] = round(1 - len(body) / len(A._json_bytes(lourd)), 3)
        if passee and poids[t] < 0.2:
            bad.append((t, "not lighter", poids[t]))
    return not bad, bad or poids


BROWSER = r"""
const { chromium } = require("playwright");
(async () => {
  const base = process.argv[1], b = await chromium.launch(), out = [], errs = [];
  const cas = [
    [{ serie: "bg", spe1: "SES", spe2: "HGGSP", mention: "ab", academie: "Versailles", boursier: true }, "licence staps", 1200],
    [{ serie: "bg", spe1: "MATHS", spe2: "PC", mention: "ab", moyenne: 13.5, academie: "Lyon" }, "cpge s", 390],
    [{ serie: "bt", spe1: "", spe2: "", mention: "b", academie: "Lille" }, "but service", 390],
    [{ serie: "bp", spe1: "", spe2: "", mention: "ab", academie: "Lille" }, "bts agricole", 1200],
    [{ serie: "bg", spe1: "SES", spe2: "HGGSP", mention: "ab", academie: "Aix-Marseille" }, "licence sciences de l education", 1200],     // « Apprentissage » (review)
    [{ serie: "bp", spe1: "", spe2: "", mention: "ab", academie: "Rennes" }, "bts production", 390]];
  const pleins = JSON.parse(require("fs").readFileSync(process.argv[2], "utf8"));
  await Promise.all(cas.map(async ([profil, type, large], i) => {
    const p = await (await b.newContext({ viewport: { width: large, height: 844 } })).newPage();
    p.on("pageerror", (e) => errs.push(String(e)));
    await p.goto(`${base}/#/aide`, { waitUntil: "domcontentloaded" });
    await p.waitForSelector("h1");
    out[i] = await p.evaluate(async ({ profil, type, plein, retires }) => {
      store.set("profile", profil); store.set("drill", { type, label: type }); store.set("allPositions", true);
      store.set("villeDepart", { nom: "Lyon", dep: "69", lat: 45.76, lon: 4.84 });
      const vrai = api; let lourd = false, servi = 0;
      window.api = async (u) => {
        const d = await vrai(u);
        if (!u.startsWith("/api/journey/stage2")) return d;
        servi = d.formations.length;
        return lourd ? JSON.parse(plein) : d;
      };
      // every read of a dropped field by the page, once the answer is in its hands (nested ones too)
      const lus = new Set(), garde = (o, noms, ou) => new Proxy(o, { get: (t, k) => { if (noms.includes(k)) lus.add(ou + k); return t[k]; } });
      const local = stage2Local;
      window.stage2Local = (...x) => { const d = local(...x); return !d || !d.formations ? d : { ...d, formations: d.formations.map((f) => garde({ ...f,
        trend: (f.trend || []).map((t) => garde(t, retires.trend, "trend.")), group: f.group && garde(f.group, retires.group, "group.") }, retires.f, "")) }; };
      location.hash = "#/parcours";
      await new Promise((r) => setTimeout(r, 1500));
      const page = async () => { await viewParcours(); return $view.innerHTML.replace(/ tabindex="-1"/g, ""); };       // the router's focus lands when it wants
      await page();                                          // the first drawing also settles the page's own state
      for (let k = 0; k < 20 && !FRAIS.lu; k += 1) { await fraisLoad(); if (!FRAIS.lu) await new Promise((r) => setTimeout(r, 500)); }      // the fee marks are filled when their answer comes
      const a = await page(); lourd = true; const c = await page();
      let j = 0; while (j < a.length && a[j] === c[j]) j += 1;
      return { type, servi, lus: [...lus], badges: $view.querySelectorAll('.badge[title="En apprentissage"]').length, lignes: $view.querySelectorAll("#stage3 table.stack tr").length, pareil: a === c, ici: a === c ? "" : a.slice(Math.max(0, j - 60), j + 80) + " // " + c.slice(Math.max(0, j - 60), j + 80) };
    }, { profil, type, plein: pleins[i], retires: JSON.parse(process.argv[3]) });
  }));
  console.log(JSON.stringify({ out, errs }));
  await b.close();
})();
"""


@check("SL4 browser: the page is the same, letter for letter, from the served answer and from the complete one")
def sl4(c):
    import os
    import socket
    import subprocess
    import tempfile
    import time
    from suptracker import api as A, calibration as CAL, carte as CA
    if not c.browser:
        return True, "skipped (run with --browser)"
    pleins = []
    for serie, dkey, m, moy, aca, t in (("bg", "HGGSP+SES", "ab", None, "Versailles", "licence staps"), ("bg", "MATHS+PC", "ab", None, "Lyon", "cpge s"),
                                        ("bt", None, "b", None, "Lille", "but service"), ("bp", None, "ab", None, "Lille", "bts agricole"),
                                        ("bg", "HGGSP+SES", "ab", None, "Aix-Marseille", "licence sciences de l education"),
                                        ("bp", None, "ab", None, "Rennes", "bts production")):
        con = A._con().cursor()
        res = J.stage2(con, dkey, m, t, aca, serie=serie, moyenne=moy)
        gone = set(A.CSV.retirees(con))
        res["formations"] = [{**f, **CA.nom_carte(f)} for f in res["formations"] if f["cod_aff_form"] not in gone]
        CAL.attach(con, res, m)
        passee = bool((res["calibration"] or {}).get("passee"))          # before the end of its campaign the page reads the ranges
        pleins.append(A._json_bytes({**res, "formations": [J._round(f) for f in res["formations"]]}).decode())
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                           cwd=str(ROOT), env=dict(os.environ))
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8") as f:
            json.dump(pleins, f)
            f.flush()
            r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}", f.name,
                              json.dumps({"f": sorted(RETIRES | ({"repere"} if passee else set())), **{k: sorted(v) for k, v in SOUS.items()}})], capture_output=True, text=True, timeout=300)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-400:]
    d = json.loads(r.stdout)
    bad = [x for x in d["out"] if not x["pareil"] or x["lus"] or x["lignes"] < 5 or not x["servi"]]
    if not any(x["badges"] for x in d["out"]):
        bad.append("no « Apprentissage » badge drawn: the case it was added for is gone")
    return not bad and not d["errs"], bad or d["errs"][:3] or [(x["type"], x["servi"], x["badges"]) for x in d["out"]]


MUTANTS = (
    ("a field the page reads goes too", ('                   "academie")', '                   "academie", "home_academie")')),
    ("the badge « Apprentissage » loses its field (review)", ('                   "academie")', '                   "academie", "apprentissage")')),
    ("the ministry's filière comes back", ('("filiere", "complement",', '("complement",')),
    ("a field comes back", ('"contrat_etab", "fiche_url", ', '"contrat_etab", ')),
    ("the shares of a campaign go", ('"trend": frozenset(("acc_tot",))', '"trend": frozenset(("acc_tot", "kt"))')),
    ("the calling group keeps its inner number", ('frozenset(("group", "specialty_split"))', 'frozenset(("specialty_split",))')),
    ("the ranges go before their campaign is over", ('if (res.get("calibration") or {}).get("passee") else ()', "")),
    ("the ranges of a past campaign are sent", ('*(("repere",) if (res.get("calibration") or {}).get("passee") else ())', "")),
    ("the inner values are no longer rounded", ("    return _round(v)\n\n\ndef public_stage2", "    return v\n\n\ndef public_stage2")),
    ("the dropped fields of before come back", ("out = {*STAGE2_DROPPED, *STAGE2_AILLEURS", "out = {*STAGE2_AILLEURS")),
)
JS_MUTANTS = (
    ("the zone badge reads the establishment's contract", "function zoneBadgeOf(", "function zoneBadgeOf(v0) { return v0.contrat_etab; }\nfunction zoneBadgeVieux("),
    ("the offer badges read the contract", "function offerList(", "function offerList(r) { return r.contrat_etab; }\nfunction offerVieux("),
    ("the calling group read inside", "function zoneAxisNote(", "function zoneAxisNote(f) { return f.group.specialty_split; }\nfunction zoneAxisVieux("),
    ("the small chart reads the admits", "function spark(", "function spark(t) { return t[0].acc_tot; }\nfunction sparkVieux("),
    ("another page asks the answer", "async function viewParcours(", "async function viewAutre() { return api(`/api/journey/stage2?x`); }\nasync function viewParcours("),
)


@check("SL5 mutants")
def sl5(c):
    global J
    import types
    vrai, survivent = J, []
    src = Path(vrai.__file__).read_text(encoding="utf-8")
    try:
        for nom, (a, b) in MUTANTS:
            if src.count(a) != 1:
                survivent.append((nom, "anchor"))
                continue
            m = types.ModuleType("suptracker.journey")
            m.__dict__.update({"__file__": vrai.__file__, "__package__": "suptracker"})
            exec(compile(src.replace(a, b), "journey_mutant", "exec"), m.__dict__)
            J = m
            try:
                if sl1(c)[0]:
                    survivent.append(nom)
            except Exception:
                pass
    finally:
        J = vrai
    js = c.js
    try:
        for nom, a, b in JS_MUTANTS:
            if js.count(a) != 1:
                survivent.append((nom, "anchor"))
                continue
            c.js = js.replace(a, b)
            if sl2(c)[0]:
                survivent.append(nom)
    finally:
        c.js = js
    return not survivent, {"mutants": len(MUTANTS) + len(JS_MUTANTS), "survive": survivent}


def run(db=None, real=False, browser=False):
    c, out = Ctx(db, real, browser), []
    for name, fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": name, "ok": bool(ok), "detail": detail})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "" if r["detail"] in ([], "") else r["detail"])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)
