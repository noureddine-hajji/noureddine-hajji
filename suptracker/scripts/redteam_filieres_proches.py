"""Red team of « Chercher dans des filières proches » (Mes vœux, card « Compléter ma liste », 26 December 2026).

    python scripts/redteam_filieres_proches.py [--db data/suptracker.duckdb] [--real]

FP1 the choice, on crafted formations: solid sécurités only, never the list's own filières, near the vœux or in the académie, two per
    establishment, licences last for a bac techno or pro, the paid ones only when asked
FP2 the wiring: on request only, the search page's own two addresses, the server reads the chosen ones, a late answer never drawn
FP3 the words: no chance, the source named, short sentences, everything escaped by the card's own row
FP4 real: lists of a bac techno in BUT TC and GEA get solid sécurités, each one re-read by the server; a nursing list gets none, said so
FP5 mutants, in memory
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

APP = ROOT / "suptracker" / "static" / "app.js"
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db=None, real=False, js=None):
        self.db, self.real, self.js = db, real, js or APP.read_text(encoding="utf-8")


def top(js, name):
    m = re.search(rf"^(?:async )?(?:function {name}\(|const {name} = )", js, re.M)
    t = js[m.start():]
    return t[:t.index("\n") + 1] if t.startswith("const") else t[:t.index("\n}\n") + 3]


NOMS = ("filieresProches", "PROCHE_MIN", "haversineKm", "LOIN_KM", "cpCles", "cpProches")


def node(js, prog, noms=NOMS, avant=""):
    src = "\n".join([avant, *(top(js, n) for n in noms), "const CP_PROCHES_LUS = 12;", prog])
    r = nodefile.run(["node", "-e", src], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return json.loads(r.stdout)


# jobs: [id, title, statut, interests, families, after]; families: [diploma, group]
MONDE = """
const P = { familles: [["BUT","TC"],["BTS","MCO"],["Licence","Eco"],["BUT","Chimie"],["BTS","Seul"]],
  metiers: [[1,"a","",[],[0,1],[]],[2,"b","",[],[0,1],[]],[3,"c","",[],[0,2],[]],[4,"d","",[],[0,2],[]],[5,"e","",[],[0,2],[]],[6,"f","",[],[3],[]],[7,"g","",[],[4],[]]] };
const F = (cod, diplome, groupe, lat, o = {}) => ({ cod_aff_form: cod, diplome, groupe, lat, lon: 3, academie: "Lille", etablissement: "E" + cod, ville: "V", statut: "public", stats: true, ...o });
const rows = [F("1","BUT","TC",50), F("2","BUT","TC",50.1), F("10","BTS","MCO",50.2), F("11","BTS","MCO",50.4), F("12","BTS","MCO",50.05, {statut:"prive"}),
  F("13","BTS","MCO",44, {academie:"Nice"}), F("14","BTS","MCO",44), F("15","Licence","Eco",50.01), F("16","BUT","Chimie",50.01), F("17","BUT","TC",50.01),
  F("18","BTS","MCO",50.01), F("19","BTS","MCO",50.02), F("20","BTS","MCO",50.03), F("21","BTS","MCO",50.03, {stats:false}),
  F("30","BTS","MCO",50.5,{etablissement:"M"}), F("31","BTS","MCO",50.6,{etablissement:"M"}), F("32","BTS","MCO",50.7,{etablissement:"M"}), F("33","BTS","MCO",null)];
const zones = Object.fromEntries(rows.map((f) => [f.cod_aff_form, "securite"])); zones["11"] = "cible";
const Z = { zones, incertaines: ["18"], petites: ["19"], hesitantes: ["20"] };
const run = (serie, payant, sans = ["1","2"], prof = {}) => cpProches(rows, P, sans, ["1","2"], Z, { serie, academie: "Lille", ...prof }, payant).map((x) => x.cod);
console.log(JSON.stringify({ bt: run("bt", false), bg: run("bg", false), paye: run("bt", true), rien: run("bt", false, []), ailleurs: run("bt", false, ["1"], { academie: "" }),
  seul: cpProches(rows.concat(F("9","BTS","Seul",50)), P, ["9"], ["9"], Z, { serie: "bt" }, false).map((x) => x.cod) }));
"""


@check("FP1 the choice of the formations to read")
def fp1(c):
    r, bad = node(c.js, MONDE), []
    if r["bt"] != ["10", "30", "31", "14", "33", "15"]:                      # near first, 2 at « M », the académie's far one, no place known, the licence last
        bad.append(("techno", r["bt"]))
    if r["bg"][0] != "15" or sorted(r["bg"]) != sorted(r["bt"]):              # the closest filière first for a bac général
        bad.append(("général", r["bg"]))
    if "12" not in r["paye"] or set(r["paye"]) - {"12"} != set(r["bt"]):
        bad.append(("paid", r["paye"]))
    if r["rien"] or r["seul"]:
        bad.append(("no close filière", r["rien"], r["seul"]))
    if set(r["ailleurs"]) & {"13", "14", "33"}:                              # no académie given: within 150 km only
        bad.append(("no académie", r["ailleurs"]))
    return not bad, bad


@check("FP2 on request only, the search page's addresses, the server reads the chosen ones, a late answer is never drawn")
def fp2(c):
    lire, carte, load, bad = top(c.js, "cpProchesLire") + top(c.js, "zonesDeTous"), top(c.js, "viewCarte"), top(c.js, "loadCompleter"), []
    adresse = lambda t, v: re.search(r"api\(`(/api/carte/zones\?diplome=.*?)`\)\.then\(lecturesDe\)", t).group(1).replace("bandParam(VP)", v).replace("encodeURIComponent(d)", "encodeURIComponent(CARTE_TOUS)")  # noqa: E731
    if adresse(lire, "band") != adresse(carte, "band"):
        bad.append("the zones are asked at another address than the search page's: read twice by the server")
    if 'garde("couche", () => api("/api/carte/couche").then(coucheDecode))' not in lire or "z|${CARTE_TOUS}|${sq}${vq}|${band}|${avg}" not in lire:
        bad.append("not the search page's cache")
    if "...zonesDeTous(prof)" not in top(c.js, "cpProchesLire"):      # sprint 13.1: one reader for the two buttons
        bad.append("not read where it is checked")
    if load.count("cpProchesLire(") != 1 or "if (bp) bp.onclick = chercher;" not in load:
        bad.append("read without being asked")
    h = load[load.index("const chercher = async"):load.index("if (bp) bp.onclick")]
    if h.count("if (!current()) return;") != 2:
        bad.append("a late answer can be drawn on another page")
    for w in ("!v.hors_carte", 'v.zone === "securite"', "!v.uncertain", "!v.small_cohort", "/api/voeux?${vxQuery("):
        if w not in lire:
            bad.append(("the server's reading", w))
    if "zone.focus(" not in h or 'role="status"' not in load:
        bad.append("the keyboard or the screen reader loses the answer")
    return not bad, bad


@check("FP3 the words")
def fp3(c):
    load, bad = top(c.js, "loadCompleter"), []
    h = load[load.index("const sansProche"):load.index("const sansFil")] + load[load.index("const chercher = async"):load.index("if (bp) bp.onclick")]
    dits = re.sub(r"\$\{[^{}]*\}", " 150 ", re.sub(r"<[^>]*>", " ", h))
    phrases = [p.strip() for p in re.findall(r"[A-ZÉ][^`<>{}]*?[.](?=[ `<$])", dits) if len(p.split()) > 3]
    if len(phrases) < 6:
        bad.append(("sentences read", phrases))
    bad += [p for p in phrases if len(p.split()) > 30 or re.search(r"(?i)chances? (de|d')|probabilit|garanti|\btu\b", p)]
    if h.count("selon l'Onisep") + h.count("Selon l'Onisep") != 2 or "licencePhrase(r.reussite, serie)" not in h:
        bad.append("the source, or the licences' results")
    if "g.titre ? esc(g.titre)" not in load:
        bad.append("title not escaped")
    return not bad, bad


@check("FP4 real: BUT TC and GEA lists of a bac techno are helped, a nursing list is told the truth")
def fp4(c):
    if not c.real:
        return True, "skipped: no real warehouse"
    import duckdb
    from suptracker import carte as CA, interets as IN, journey as J, voeux as VX
    con, bad, dits = duckdb.connect(str(c.db), read_only=True), [], {}
    items = CA._zone_types(con)
    types_ = sorted({f["type_key"] or J.SANS_TYPE for f in items})
    rows = J.stage2(con, None, "ab", types_[0], None, serie="bt", only=[f["cod_aff_form"] for f in items], types=types_, limit=len(items) + 1, villes=False)["formations"]
    Z = {"zones": {f["cod_aff_form"]: f["zone"] for f in rows}, "petites": [f["cod_aff_form"] for f in rows if f["small_cohort"]],
         "incertaines": [f["cod_aff_form"] for f in rows if f["uncertain"]], "hesitantes": []}
    listes = {}
    for a, fil in (("Lille", "Techniques de commercialisation"), ("Lyon", "Gestion des entreprises et des administrations"), ("Lille", "D.E Infirmier")):
        listes[f"{a} {fil}"] = (a, [x for x, in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = 2025 AND acad_mies = ? AND fil_lib_voe_acc = ?
            ORDER BY nb_voe_pp_bt DESC NULLS LAST LIMIT 3""", [a, fil]).fetchall()])
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "d.json"
        f.write_text(json.dumps({"couche": json.loads(CA.couche(con)["json"]), "P": IN.payload(con), "Z": Z, "L": listes}, default=str), encoding="utf-8")
        out = node(c.js, f"""const D = JSON.parse(require('fs').readFileSync({json.dumps(str(f))}, 'utf8')), CARTE_SLICE = 1500;
            coucheDecode(D.couche).then(({{ rows: R }}) => console.log(JSON.stringify(Object.fromEntries(Object.entries(D.L).map(([k, [a, ids]]) => [k, cpProches(R, D.P, ids, ids, D.Z, {{ serie: "bt", academie: a }}, false)])))));""",
                   (*NOMS, "souffle", "coucheDec", "coucheDecode"))
    for k, xs in out.items():
        a, ids = listes[k]
        ev = VX.evaluate(con, [x["cod"] for x in xs], serie="bt", dkey=None, mention="ab", academie=a)["voeux"] if xs else []
        sol = [v for v in ev if v["zone"] == "securite" and not v["uncertain"] and not v["small_cohort"] and not v.get("hors_carte")]
        dits[k] = [f"{v['filiere'][:28]} ({v['ville']})" for v in sol[:3]]
        fil = k.split(" ", 1)[1]
        if ("Infirmier" in k) != (not sol):
            bad.append((k, len(sol)))
        bad += [(k, "own filière") for v in sol if v["filiere"] == fil]
        if len(sol) < 0.6 * len(xs):
            bad.append((k, "the server refuses most of the choice", len(sol), len(xs)))
    return not bad, {"proposed": dits, "bad": bad}


MUTANTS = [
    ('!== "securite" || douteuses.has(f.cod_aff_form)', '!== "securite"'), ("...(Z.petites || [])", ""), ("...(Z.incertaines || [])", ""), ("f.stats === false || moi.has", "moi.has"),
    ('(f.statut === "prive" && !payant)', "false"), ("miennes.has(cle) ? 0 : M.get(cle)", "M.get(cle)"), ("if (s < PROCHE_MIN) continue;\n    const kms", "const kms"),
    ("km <= LOIN_KM) && !(prof.academie", "true) && !(prof.academie"), ("f.academie === prof.academie)) continue;\n    out", "false)) continue;\n    out"),
    ("a.apres - b.apres || ", ""), ("(par[x.ou] || 0) + 1) <= 2", "0) + 1) <= 2"), ('prof.serie !== "bg" && /licence/i', "/licence/i"),
    (' && !v.uncertain && !v.small_cohort)', ")"), ('!v.hors_carte && v.zone === "securite"', 'v.zone === "securite"'), ("if (bp) bp.onclick = chercher;", "chercher();"),
    ('`/api/voeux?${vxQuery(choix', '`/api/voeux2?${(choix'), ("selon l'Onisep.</span>", ".</span>"), ("lic = licenceDe(r.fs) ? licencePhrase(r.reussite, serie)", "lic = false ? \"\""),
]


@check("FP5 mutants")
def fp5(c):
    rate = []
    for a, b in MUTANTS:
        if c.js.count(a) != 1:
            rate.append(("anchor", c.js.count(a), a))
            continue
        m, vu = Ctx(js=c.js.replace(a, b)), False
        for name, fn in CHECKS[:3]:
            try:
                vu = vu or not fn(m)[0]
            except Exception:
                vu = True
        if not vu:
            rate.append(a)
    return not rate, {"mutants": len(MUTANTS), "survive": rate}


def run(db=None, real=False):
    c, out = Ctx(db, real), []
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
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "" if r["detail"] in ([], "") else r["detail"])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
