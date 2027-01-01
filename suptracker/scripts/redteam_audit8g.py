"""Red team of the audit 8 seventh pass (owner, 2026-12-16: « Lance le lot I », and the owner's two decisions).

    python scripts/redteam_audit8g.py [--checks AG1,AG8]

  AG1 owner's decision: a bac techno / pro sécurité is solid only when read on the student's OWN series / specialty row
      (journey lec.route: not among voie_rates); the page twin (lire, zoneWhyData) reads it and says why, and a profile without
      its series is told to give it (vxVoieNote, zoneWhyHtml); on the real warehouse no sure techno / pro sécurité has lec.route
  AG2 the search card names an uncertain hors-profil « Hors-profil incertain » (carteZoneBadge carries the flag)
  AG3 the zone filter « Vœu de sécurité » keeps the solid sécurités only, and says so; the header strip says how many are solid
  AG4 lists on paper: the one-page and shared lists print the second figure each zone reads (zoneShareLine) and what a zone
      crosses; the shared list speaks of the student in the third person (spécialité, professeur principal); its legend prints
      open; Mes vœux's print opens the one-page sheet
  AG5 adults: the grant's age condition quoted from Service-public (aides.r_bourse), shown on the cost tab; the Céreq estimate
      says it is corrected downward; the adults' method says which figure to read first and glosses « deux phases »; a range
      in « Admis avec votre mention ou moins » is explained
  AG6 « Où je me situe » on a phone: the plot folds, the secondary cells fold under « Plus de chiffres »; « vœu(x) » is gone
  AG7 job salary: the published under-30 means beside the all-ages range; the privacy page names the « Où je me situe » step;
      the shared list without a profile carries the parcours; the accompaniment page lists what the profile asks
  AG8 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402  (lot 1, PR 9: Node programs through a file)

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
DB = ROOT / "data" / "suptracker.duckdb"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, **over):
        self.js = over.get("js", (STATIC / "app.js").read_text())
        self.journey = over.get("journey", (PKG / "journey.py").read_text())
        self.search = over.get("search", (PKG / "search.py").read_text())
        self.api = over.get("api", apitext.API.read_text())
        self.tension = over.get("tension", (PKG / "tension.py").read_text())
        self.kit = over.get("kit", (PKG / "kit.py").read_text())
        self.voeux = over.get("voeux", (PKG / "voeux.py").read_text())
        self.liste = over.get("liste", (PKG / "liste.py").read_text())
        self.legal = over.get("legal", (PKG / "legal.py").read_text())
        self.css = over.get("css", (STATIC / "style.css").read_text())
        self.aides = over.get("aides", (PKG / "aides.py").read_text())

    def mod(self, name: str):
        """The package module, or (a mutant) the module built from the text held here."""
        import importlib
        import types
        real = importlib.import_module(f"suptracker.{name}")
        src = getattr(self, name)
        if src == apitext.chemin(PKG / f"{name}.py").read_text():
            return real
        m = types.ModuleType(f"suptracker._mut_{name}")
        m.__package__ = "suptracker"
        sys.modules[m.__name__] = m
        try:
            exec(compile(src, f"<mutant {name}>", "exec"), m.__dict__)  # noqa: S102 - our own source, one edit seeded
        finally:
            sys.modules.pop(m.__name__, None)
        return m


def top(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(|^(?:const|let) {re.escape(name)}\b", js, re.M)
    if not m:
        return ""
    if re.match(r"(?:const|let) ", js[m.start():]):
        end = m.start()
        while True:
            end = js.index("\n", end) + 1
            part = js[m.start():end]
            if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.count("[") == part.count("]") \
                    and part.rstrip().endswith(";"):
                return part
    return js[m.start(): js.find("\n}", m.start()) + 2]


def node(js: str, names, expr: str, data=None):
    defs = "\n".join(top(js, n) for n in names)
    prog = ("const IN = " + json.dumps(data) + ";\n" if data is not None else "") + defs \
        + "\nprocess.stdout.write(JSON.stringify(" + expr + "));"
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def con():
    if not DB.exists():
        return None
    import duckdb
    return duckdb.connect(str(DB), read_only=True)





# ------------------------------------------------------------------ AG1
@check("AG1 owner: a bac techno / pro sécurité is solid only on the student's own series row")
def ag1(c: Ctx):
    J = c.mod("journey")
    bad = []
    if '"route": serie != "bg" and not own_line and not route_solide(' not in c.journey:
        bad.append("lec.route is not « not on the student's own row, nor on a route published at 90 % twice » (owner, 2026-12-26)")
    if 'if (x["lec"]["une"] or x["lec"]["route"] or x["hors_secteur"]) and x["zone"] == "securite":\n            x["uncertain"] = True' not in c.journey:
        bad.append("the server does not make a route-read sécurité uncertain")
    if 'if ((L.une || L.route || L.sect) && zone === "securite") uncertain = true;' not in top(c.js, "lire"):
        bad.append("the page twin (lire) ignores lec.route")
    if 'L.route && c.zone === "securite") unc = "route"' not in top(c.js, "zoneWhyData"):
        bad.append("zoneWhyData does not name the route reading")
    zw = top(c.js, "zoneWhyHtml")
    if 'x.unc === "route"' not in zw or "lue sur votre propre ${" not in zw or "indiquez votre" not in zw:
        bad.append("« Pourquoi cette zone ? » does not say why (or what to give)")
    if "vxSansMentionNote(), vxVoieNote()]" not in c.js or "vxVoieNote() ? `<a" not in c.js:
        bad.append("the alert does not ask for the series")
    try:
        o = node(c.js, ("vxVoieNote", "isReo"), "[vxVoieNote({serie:'bt',mention:'b'}), vxVoieNote({serie:'bt',voie:'sti2d'}), vxVoieNote({serie:'bg'}), vxVoieNote({serie:'bp'})]")
        if not (o[0] and "série" in o[0] and not o[1] and not o[2] and "spécialité" in o[3]):
            bad.append(f"vxVoieNote {o}")
    except RuntimeError as e:
        bad.append(f"node: {e}")
    k = con()
    if k is None or bad:
        return not bad, "; ".join(bad) or "rule only (no warehouse)"
    try:
        VO = c.mod("voies") if False else __import__("suptracker.voies", fromlist=["x"])
        ch = VO.choices(k)
        v = max(ch["bt"], key=lambda x: x.get("n") or 0)["code"]
        n = sure = route = 0
        tk = k.execute("select spe_type_key from core.taxonomy_rule where spe_type_key ilike '%BUT%' limit 1").fetchone()
        for x in J.stage2(k, None, "b", tk[0], serie="bt", voie=v)["formations"]:
            n += 1
            route += bool(x["lec"]["route"])
            if x["zone"] == "securite" and not x["uncertain"]:
                sure += 1
                if x["lec"]["route"]:
                    bad.append(f"{x['cod_aff_form']} sure on the route's rate")
                    break
        if not route or route == n:
            bad.append(f"route flag degenerate ({route}/{n})")
        return not bad, "; ".join(bad[:4]) or f"BUT, bac techno {v}: {n} rows, {route} read on the route, {sure} sure all on the own row"
    finally:
        k.close()


# ------------------------------------------------------------------ AG2
@check("AG2 the search card names an uncertain hors-profil")
def ag2(c: Ctx):
    bad = []
    # owner, 2026-12-16: the flag and the reliability (« fiabilité : … ») travel together to the badge
    if "const carteZoneBadge = (zone, fallback, uncertain, fiab) => (zone && ZONES[zone] ? zoneBadge(zone, !!uncertain, false, undefined, fiab)" not in c.js:
        bad.append("carteZoneBadge drops the uncertain flag")
    if "carteZoneBadge(f.zone, CARTE_OTHER.label, f.uncertain, f.fiabilite)" not in top(c.js, "carteCard"):
        bad.append("the card does not pass the row's flag")
    return not bad, "; ".join(bad) or "the card's badge carries the flag"


# ------------------------------------------------------------------ AG3
@check("AG3 the safety filter keeps solid sécurités; the strip says how many are solid")
def ag3(c: Ctx):
    bad = []
    try:
        o = node(c.js, ("carteSorte", "carteHas"),
                 "[carteHas({zone:'securite'},'zones','securite'), carteHas({zone:'securite',uncertain:true},'zones','securite'),"
                 " carteHas({zone:'cible',uncertain:true},'zones','cible'), carteHas({zone:'securite',small_cohort:true},'zones','securite')]")
        if o != [True, False, True, False]:
            bad.append(f"carteHas zones {o}")
    except RuntimeError as e:
        bad.append(f"node: {e}")
    if "« Vœu de sécurité » ne garde que les sécurités solides" not in top(c.js, "FI_HELP"):
        bad.append("the filter's help does not say it")
    if "const sure = d.lecture.securite_sure" not in c.js or "${solid(k2)}</span>`);" not in c.js:
        bad.append("the strip does not say how many are solid")
    return not bad, "; ".join(bad) or "solid only; the strip names the solid ones"


# ------------------------------------------------------------------ AG4
@check("AG4 lists on paper: the zone's second figure, third person, open legend, one-page print")
def ag4(c: Ctx):
    bad = []
    zs = top(c.js, "zoneShareLine")
    if "zoneWhyData(f, p)" not in zs or "x.share" not in zs:
        bad.append("zoneShareLine is not the zone's own reading")
    if "zoneBadgeOf(v, true) + filetTag(v, L, !prof.academie) + zoneShareLine(v, prof)" not in top(c.js, "viewUnePage"):
        bad.append("the one-page list omits it")
    vl = top(c.js, "viewListe")
    if "${zoneShareLine(v, prof)}" not in vl:
        bad.append("the shared list omits it")
    if "La zone croise deux chiffres" not in top(c.js, "viewUnePage"):
        bad.append("the one-page list does not say what a zone crosses")
    t = top(c.js, "LISTE_TIERS")
    if '["votre spécialité", "sa spécialité"]' not in t or '["votre professeur principal", "son professeur principal"]' not in t:
        bad.append("the shared list still says « votre spécialité » / « votre professeur principal »")
    if '.zone-legend").forEach((x) => { x.open = true; })' not in vl:
        bad.append("the shared list's legend prints folded")
    if 'location.hash = "#/une-page"' not in top(c.js, "bindShare"):
        bad.append("Mes vœux's print is not the one-page sheet")
    return not bad, "; ".join(bad) or "second figure, third person, open legend, one-page print"


# ------------------------------------------------------------------ AG5
@check("AG5 adults: grant age quoted, Céreq correction said, which figure first, ranges explained")
def ag5(c: Ctx):
    bad = []
    A = c.mod("aides")
    page = ROOT / "data" / "aides" / "www.service-public.gouv.fr_particuliers_vosdroits_F12214.txt"
    if page.exists():
        txt = page.read_text()
        b = A.r_bourse(txt, json.loads(page.with_suffix(".links.json").read_text()) if page.with_suffix(".links.json").exists() else [])
        if b is not None and not (b.get("age") and b["age"]["max"] == 28 and b["age"]["texte"].startswith("Vous devez avoir moins de 28 ans")):
            bad.append(f"age not read: {b and b.get('age')}")
    m = A.r_bourse("x", [])
    if m is not None:
        bad.append("r_bourse reads a page without its table")
    if '`<p class="small${reo ? "" : " muted"}">Condition d\'âge, d\'après Service-public : « ${esc(b.age.texte)} »</p>`' not in c.js:
        bad.append("the cost tab does not quote it")
    if "corrigées vers le bas" not in top(c.js, "OBS_SRC"):
        bad.append("the Céreq estimate hides its correction")
    if not re.search(r'^const REO_METHOD = "Hors terminale, lisez d\'abord la part publiée', c.js, re.M) or "(la phase principale et la phase complémentaire)" not in top(c.js, "REO_METHOD"):
        bad.append("the adults' method does not say which figure first")
    if "Une fourchette veut dire" not in top(c.js, "POS_EXPLAIN"):
        bad.append("a range is not explained")
    return not bad, "; ".join(bad) or "age quoted, correction said, published share first, ranges explained"


# ------------------------------------------------------------------ AG6
@check("AG6 « Où je me situe » on a phone: plot and secondary figures folded")
def ag6(c: Ctx):
    bad = []
    vp = top(c.js, "viewParcours")
    if 'narrow() ? `<details class="pc-plot"><summary>Voir le nuage de points</summary>${nuage}</details>` : nuage}' not in vp:
        bad.append("the plot is not folded on a phone")
    if "PC_MORE.includes(td.dataset.label)" not in vp or "Plus de chiffres" not in vp:
        bad.append("the rows do not fold their secondary figures")
    more = top(c.js, "PC_MORE")
    for lab in ("Mention exacte", "Boursiers", "Groupe d'appel", "Évolution"):
        if f'"{lab}"' not in more:
            bad.append(f"{lab} stays on the row")
    for keep in ("Taux lu pour votre bac", "Admis avec votre mention ou moins", "Zone"):
        if f'"{keep}"' in more:
            bad.append(f"{keep} folded")
    if "vœu(x)" in c.js:
        bad.append("« vœu(x) » is back")
    return not bad, "; ".join(bad) or "plot and secondary cells folded, the student's figures kept"


# ------------------------------------------------------------------ AG7
@check("AG7 salary under 30, privacy step, shared list parcours, accompaniment wording")
def ag7(c: Ctx):
    bad = []
    st = top(c.js, "metierSalaireTile")
    if "x.fourchette_moins_30" not in st or "${nom(k)}, moins de 30 ans${an[k]" not in st:
        bad.append("the under-30 means are missing")
    if "line(o.s, nom(o.s), o.r) + jeunes(o.s, o.j)" not in st:
        bad.append("the under-30 line is not beside its sector's range")
    flat = " ".join(c.legal.split())
    if "l'ouverture d'une étape de « Où je me situe »" not in flat:
        bad.append("the privacy page omits the journey step")
    if "fil_lib_voe_acc AS filiere, lib_comp_voe_ins AS complement" not in c.api:
        bad.append("the shared list without a profile has no parcours")
    if "Seule la moyenne visée est demandée" in c.js:
        bad.append("the accompaniment page still says only the average is asked")
    return not bad, "; ".join(bad) or "under-30 means, journey step, parcours, wording"


def mutants(c: Ctx):
    def m(text, a, b):
        assert a in text, a
        return text.replace(a, b, 1)
    js = c.js
    yield "AG1", "own row ignored", {"journey": m(c.journey, '"route": serie != "bg" and not own_line and not route_solide(', '"route": False and (')}
    yield "AG1", "server only une", {"journey": m(c.journey, 'if (x["lec"]["une"] or x["lec"]["route"] or x["hors_secteur"]) and', 'if x["lec"]["une"] and')}
    yield "AG1", "page twin", {"js": m(js, '  if ((L.une || L.route || L.sect) && zone === "securite") uncertain = true;', '  if (L.une && zone === "securite") uncertain = true;')}
    yield "AG1", "why silent", {"js": m(js, '  if (!unc && L.route && c.zone === "securite") unc = "route";', "")}
    yield "AG1", "no series hint", {"js": m(js, "vxSansMentionNote(), vxVoieNote()]", "vxSansMentionNote()]")}
    yield "AG1", "hint for everyone", {"js": m(js, 'if (!p || !["bt", "bp"].includes(p.serie) || p.voie) return "";', 'if (!p) return "";')}
    yield "AG2", "flag dropped", {"js": m(js, "carteZoneBadge(f.zone, CARTE_OTHER.label, f.uncertain, f.fiabilite)", "carteZoneBadge(f.zone, CARTE_OTHER.label)")}
    yield "AG3", "uncertain kept", {"js": m(js, 'return f.uncertain || f.small_cohort ? "confirmer" : "securite";', 'return "securite";')}
    yield "AG3", "small cohort kept", {"js": m(js, 'return f.uncertain || f.small_cohort ? "confirmer"', 'return f.uncertain ? "confirmer"')}
    yield "AG3", "strip silent", {"js": m(js, "${solid(k2)}</span>`);", "</span>`);")}
    yield "AG4", "one-page without share", {"js": m(js, "zoneBadgeOf(v, true) + filetTag(v, L, !prof.academie) + zoneShareLine(v, prof)", "zoneBadgeOf(v, true) + filetTag(v, L, !prof.academie)")}
    yield "AG4", "shared without share", {"js": m(js, "${zoneShareLine(v, prof)}${zoneAxisNote(v)}", "${zoneAxisNote(v)}")}
    yield "AG4", "votre spécialité", {"js": m(js, '["votre spécialité", "sa spécialité"], ', "")}
    yield "AG4", "legend folded", {"js": m(js, '.zone-legend").forEach((x) => { x.open = true; })', '.zone-legend").forEach(() => {})')}
    yield "AG4", "print all", {"js": m(js, 'location.hash = "#/une-page"; };', 'window.print(); };')}
    yield "AG5", "age loose", {"aides": m(c.aides, "moins de (\\d{2}) ans", "moins de (\\d) ans")}
    yield "AG5", "age hidden", {"js": m(js, "Condition d'âge, d'après Service-public", "Condition")}
    yield "AG5", "correction hidden", {"js": m(js, ", corrigées vers le bas : là où des formations publient leurs chiffres, elles sont en dessous de ces enquêtes", "")}
    yield "AG5", "estimate first", {"js": m(js, "Hors terminale, lisez d'abord la part publiée", "Hors terminale, lisez d'abord l'estimation")}
    yield "AG6", "plot open", {"js": m(js, 'narrow() ? `<details class="pc-plot"><summary>Voir le nuage de points</summary>${nuage}</details>` : nuage}', 'false ? `<details class="pc-plot"><summary>Voir le nuage de points</summary>${nuage}</details>` : nuage}')}
    yield "AG6", "rows full", {"js": m(js, 'const PC_MORE = ["Mention exacte", ', 'const PC_MORE = [')}
    yield "AG7", "all ages only", {"js": m(js, '+ jeunes(o.s, o.j)).join("")', ').join("")')}
    yield "AG7", "no parcours", {"api": m(c.api, "fil_lib_voe_acc AS filiere, lib_comp_voe_ins AS complement, ", "")}


@check("AG8 mutation test: every seeded bug is caught by the check it targets")
def ag8(c: Ctx):
    missed, n = [], 0
    for target, name, over in mutants(c):
        n += 1
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(Ctx(**over))
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(checks: set | None = None) -> list[dict]:
    c = Ctx()
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"error {type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t0, 1)})
        print(f"{'PASS' if ok else 'FAIL'} {fn.check_name} — {detail} ({out[-1]['s']} s)", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run({x for x in a.checks.split(",") if x} or None)
    sys.exit(0 if all(r["ok"] for r in res) else 1)
