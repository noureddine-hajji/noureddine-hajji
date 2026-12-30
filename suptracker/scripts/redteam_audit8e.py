"""Red team of the audit 8 fifth pass (owner, 2026-12-15: « Lancer le lot G »; lot G and its two decisions).

    python scripts/redteam_audit8e.py [--checks AE1,AE9]

  AE1 Mes vœux never makes up a profile: without a stored one it asks for it (« voeux:noprofile »), and no page reads the profile
      with a default object (`store.get("profile", {`)
  AE2 search: a name that starts like a town (« Saint- », « Nouvelle », search.NAME_STARTS) is read as part of a name when the
      place gives nothing, and says so (PLACE_AS_WORDS); a real town stays a place; junk stays empty (real warehouse)
  AE3 a town typed in the search words replaces the home circle (kwTownMove): its words leave the query, the circle is drawn
      around that town, the km kept
  AE4 privacy: Plan B is a private route (api.PRIVE_ROUTES = app.js API_PRIVE), the page asks `/api/planb?cod=…`, never the code
      in the path
  AE5 decision 1 (« jamais non ouvert quand un chiffre existe »): a bac général formation with few bac général admits is « rare »
      (indéterminé) when bac général candidates got proposals in the latest campaign or the profile has a published figure;
      « non ouvert » otherwise (CPGE ECT, every one): licence LEA 23577 reads rare; every « non ouvert » row of every type has
      no bac général proposal (real warehouse, MATHS + SES, mention AB)
  AE6 wording: « campagnes réunies » next to every pooled admits share (mentionWho), singular for 0 and 1 (« 1 candidat »), the
      comparator says its rank and mention rows in words (no « percentile », « TB + TBF », « Lignée »), the per-bac bar is drawn
      under the bold access figure, the demand caution never says « chances »
  AE7 adults: a capped 100 % estimate is folded (reoFar); the one-page list puts the published share before the official rate
  AE8 the public kit (/kit) prints the same « Points de vigilance » as the app (KIT_VIGILANCE, one source)
  AE9 mutation test: every seeded bug is caught by the check it targets
  Decision 2 (owner): nothing about the IFSI three-year condition until an official page we read says it (nothing to check here).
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


# ------------------------------------------------------------------ AE1
@check("AE1 Mes vœux never makes up a profile: without one it asks for it")
def ae1(c: Ctx):
    bad = []
    v = top(c.js, "viewVoeux")
    # the profile form (viewParcours) pre-fills its fields; every other page reads a stored profile or none, never a made-up pair
    rest = c.js.replace(top(c.js, "viewParcours"), "")
    if re.search(r'store\.get\("profile", \{\s*spe1', rest):
        bad.append("a page reads the profile with a made-up pair")
    if 'if (!store.get("profile", null))' not in v or '"voeux:noprofile"' not in v or "Indiquer mon profil" not in v:
        bad.append("Mes vœux does not ask for the profile when none is stored")
    return not bad, "; ".join(bad) or "no default profile; Mes vœux asks for one"


# ------------------------------------------------------------------ AE2
@check("AE2 search: « Saint- » / « Nouvelle » read as a name when the place gives nothing; towns stay places")
def ae2(c: Ctx):
    S = c.mod("search")
    bad = []
    if "saint" not in S.NAME_STARTS or "nouvelle" not in S.NAME_STARTS:
        bad.append("NAME_STARTS lost saint / nouvelle")
    k = con()
    if k is None:
        return not bad, "; ".join(bad) or "word lists only (no warehouse)"
    try:
        r = S.search(k, "lycée Saint-Louis prépa", limit=5)
        if not r["total"]:
            bad.append("« lycée Saint-Louis prépa » finds nothing")
        elif not any("lus comme une partie d'un nom" in n for n in r["notes"]):
            bad.append("the retry is not said")
        for q in ("LGT Saint-Stanislas MPSI", "Sorbonne Nouvelle"):
            if not S.search(k, q, limit=5)["total"]:
                bad.append(f"« {q} » finds nothing")
        r = S.search(k, "BTS Saint-Etienne", limit=5)
        if not any(i.get("type") == "lieu" for i in r["interpretation"]):
            bad.append("« BTS Saint-Etienne » lost its place")
        if S.search(k, "xyz grenoble", limit=5)["total"]:
            bad.append("« xyz grenoble » finds formations")
        # Codex (PR 237, second review): the name retry keeps the apprenticeship option the query named
        r = S.search(k, "lycée Saint-Louis prépa apprentissage", limit=5)
        if not r["apprentissage"] or not any("lus comme une partie d'un nom" in n for n in r["notes"]):
            bad.append("the name retry lost « apprentissage »")
        # Codex (PR 237): a query that never reads a place (a UAI, an option alone) still answers
        for q in ("0750654D", "internat", "apprentissage"):
            try:
                S.search(k, q, limit=5)
            except Exception as e:      # noqa: BLE001
                bad.append(f"« {q} » raises {type(e).__name__}")
    finally:
        k.close()
    return not bad, "; ".join(bad) or "names read as names, towns kept, junk empty"


# ------------------------------------------------------------------ AE3
@check("AE3 a typed town replaces the home circle: its words leave the query, the circle moves, km kept")
def ae3(c: Ctx):
    data = {"lieux": [["Grenoble (38)", {"t": "ville", "v": "Grenoble", "lat": 45.19, "lon": 5.72}],
                      ["Isère (38)", {"t": "dep", "v": "38"}],
                      ["Saint-Étienne (42)", {"t": "ville", "v": "Saint-Étienne", "lat": 45.43, "lon": 4.39}]]}
    names = ["foldText", "foldTxt", "lieuKey", "carteLieu", "autresLieux", "carteKm", "kwTownMove"]
    out = node(c.js, names, """[
      kwTownMove({interp: [{type: "lieu", value: "grenoble"}]}, "licence economie Grenoble", new Map(IN.lieux)),
      kwTownMove({interp: [{type: "lieu", value: "isere"}]}, "licence isere", new Map(IN.lieux)),
      kwTownMove({interp: [{type: "lieu", value: "grenoble"}]}, "Grenoble", new Map(IN.lieux)),
      kwTownMove({interp: [{type: "lieu", value: "saint etienne"}]}, "BTS St Étienne", new Map(IN.lieux))]""", data)
    bad = []
    a, b, z, st = out
    if not st or st.get("q") != "BTS":            # Codex (PR 237): « St » read as « saint » like the place matcher
        bad.append(f"« BTS St Étienne » keeps a town word: {st}")
    if not a or a.get("q") != "licence economie" or a.get("label") != "Grenoble (38)":
        bad.append(f"town not moved out of the query: {a}")
    if b is not None:
        bad.append("a département is moved like a town")
    if z is not None:
        bad.append("a query of the town alone is emptied")
    i = c.js.find("  async function doSearch()")           # nested in viewCarte: read up to its closing brace
    d = c.js[i: c.js.find("\n  }\n", i)] if i >= 0 else ""
    if "kwTownMove(" not in d or "F.autour" not in d:
        bad.append("doSearch does not move the circle")
    return not bad, "; ".join(bad) or "town moved to the place field, circle around it"


# ------------------------------------------------------------------ AE4
@check("AE4 privacy: Plan B is a private route, its code never in the path")
def ae4(c: Ctx):
    bad = []
    pr = re.search(r"PRIVE_ROUTES = \(([^)]*)\)", c.api, re.S)
    ap = re.search(r"const API_PRIVE = \[([^\]]*)\]", c.js, re.S)
    py = set(re.findall(r'"(/api/[^"]+)"', pr.group(1))) if pr else set()
    jsr = set(re.findall(r'"(/api/[^"]+)"', ap.group(1))) if ap else set()
    if "/api/planb" not in py or "/api/planb" not in jsr:
        bad.append("/api/planb is not private on both sides")
    if py != jsr:
        bad.append(f"private lists differ: {sorted(py ^ jsr)}")
    if '@app.get("/api/planb")' not in c.api:
        bad.append("no /api/planb route")
    if re.search(r"(?:api|planbAsk)\(`/api/planb/\$\{", c.js):
        bad.append("the page puts the code in the path")
    if 'planbAsk(`/api/planb?${qs}`)' not in c.js:
        bad.append("the page does not ask /api/planb?…")
    return not bad, "; ".join(bad) or "Plan B posted, code in the body"


# ------------------------------------------------------------------ AE5
@check("AE5 « non ouvert » only when bac général got no proposal; proposals or a published figure read « rare »")
def ae5(c: Ctx):
    rule = 'if (pr and (pr.get("taux") or 0) > 0) or (x["bg_prop_latest"] or 0) > 0:'
    k = con()
    if k is None:
        ok = rule in c.journey
        return ok, "rule text only (no warehouse)" if ok else "the rule is gone"
    J = c.mod("journey")
    d = J.doublette_key("MATHS", "SES")
    bad, n_no, n_rare = [], 0, 0
    try:
        f = J.stage2(k, d, "ab", "licence lea", only=["23577"])["formations"]
        if not f or f[0]["zone"] == "non_ouvert":
            bad.append("licence LEA 23577 (18 proposals to bac général) non ouvert")
        types = [r[0] for r in k.execute("SELECT DISTINCT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL").fetchall()]
        for t in types:
            for x in J.stage2(k, d, "ab", t)["formations"]:
                if x["zone"] == "non_ouvert":
                    n_no += 1
                    if (x.get("bg_prop_latest") or 0) > 0:
                        bad.append(f"{x['cod_aff_form']} non ouvert with {x['bg_prop_latest']} proposals to bac général")
                elif x.get("rare_for_serie") and x["zone"] == "indetermine":
                    n_rare += 1
                if "ECT" in (x.get("filiere") or "") and x["zone"] != "non_ouvert":
                    bad.append(f"CPGE ECT {x['cod_aff_form']} open to bac général")
    finally:
        k.close()
    return not bad, "; ".join(bad[:5]) or f"23577 rare; {n_no} « non ouvert », none with a proposal to bac général; CPGE ECT closed"


# ------------------------------------------------------------------ AE6
@check("AE6 wording: pooled campaigns said, plurals, comparator in words, bar under the access figure, no « chances »")
def ae6(c: Ctx):
    bad = []
    w = node(c.js, ["mentionWho"], "[mentionWho(true, 'bp'), mentionWho(false)]")
    if not all("campagnes réunies" in x for x in w):
        bad.append(f"pooled share unsaid: {w}")
    # measures m9 (« 1 candidats sur 21 »): every count printed with its noun is singular for 0 and 1
    for noun in ("candidat", "proposition", "acceptation", "formation", "campagne"):
        if not re.search(rf'\$\{{fmt\(([\w.]+)\)\}} {noun}\$\{{Number\(\1\) > 1 \? "s" : ""\}}', c.js):
            bad.append(f"no singular-aware « {noun} »")
    for raw in ('["… percentile filière"', "% TB + TBF", '["Lignée"', "candidats sur ${fmt(", "ne seront pas ajoutée "):
        if raw in c.js:
            bad.append(f"raw wording « {raw} »")
    if "rateBar(acc[s].taux" not in c.js:
        bad.append("the per-bac bar is not drawn under the access figure")
    if "chances" in c.mod("tension").PRUDENCE:
        bad.append("the demand caution says « chances »")
    return not bad, "; ".join(bad) or "pooled said, plurals, words, bar, caution"


# ------------------------------------------------------------------ AE7
@check("AE7 adults: a capped estimate is folded; the one-page list leads with the published share")
def ae7(c: Ctx):
    bad = []
    names = ["pct1", "reoShare", "REO_FAR", "reoFar"] if top(c.js, "pct1") else ["reoShare", "REO_FAR", "reoFar"]
    r = node(c.js, ["fmt"] + names if top(c.js, "fmt") else names, """[
      reoFar({candidats: 100, propositions: 72, acces_estime: 100}),
      reoFar({candidats: 100, propositions: 72, acces_estime: 80}),
      reoFar({candidats: 100, propositions: 30, acces_estime: 60})]""")
    if r != [True, False, True]:
        bad.append(f"reoFar wrong: {r}")
    u = top(c.js, "viewUnePage") or c.js
    if "${reo ? figTd + offTd : offTd + figTd}" not in u:
        bad.append("one-page row: the official rate before the published share outside terminale")
    if '${reo ? `<th class="num">${esc(figHead)}</th><th class="num">${TOUS_HEAD}</th>` : `<th class="num">${TOUS_HEAD}</th><th class="num">${esc(figHead)}</th>`}' not in u:
        bad.append("one-page header not in the row's order")
    return not bad, "; ".join(bad) or "capped folded, published share first"


# ------------------------------------------------------------------ AE8
@check("AE8 the public kit prints the app's « Points de vigilance »")
def ae8(c: Ctx):
    K = c.mod("kit")
    items = node(c.js, ["KIT_VIGILANCE"], "KIT_VIGILANCE")
    body = K.body()
    import html
    txt = html.unescape(re.sub(r"<[^>]+>", " ", body))
    txt = re.sub(r"\s+", " ", txt)
    miss = [x for x in items if re.sub(r"\s+", " ", x) not in txt]
    bad = []
    if len(items) < 4:
        bad.append(f"only {len(items)} items")
    if miss:
        bad.append(f"{len(miss)} items missing from /kit")
    if "Points de vigilance" not in body:
        bad.append("/kit has no « Points de vigilance »")
    if "KIT_VIGILANCE.map(" not in c.js:
        bad.append("the app does not print KIT_VIGILANCE")
    return not bad, "; ".join(bad) or f"{len(items)} items, one source"


# ------------------------------------------------------------------ AE9
def mutants(c: Ctx):
    js = c.js

    def m(src, a, b):
        assert a in src, a
        return src.replace(a, b, 1)
    yield "AE1", "default profile back", {"js": m(js, 'if (!store.get("profile", null))', 'if (false)')}
    yield "AE1", "made-up pair in Mes vœux", {"js": m(js, "  const p = store.get(\"profile\", null);\n  const prof = vxProfile(p);", "  const p = store.get(\"profile\", { spe1: \"MATHS\", spe2: \"SES\" });\n  const prof = vxProfile(p);")}
    yield "AE2", "no retry", {"search": m(c.search, "if place and not ranked and places:",
                                         "if False:")}
    yield "AE2", "partial name retry kept", {"search": m(c.search, 'if again["total"] and not again["partial"]:', 'if again["total"]:')}
    yield "AE2", "place unset before the retry", {"search": m(c.search, "    place = None    # Codex (PR 237)", "    # Codex (PR 237)")}
    yield "AE2", "retry on the stripped query", {"search": m(c.search, "again = search(con, typed, fili=fili,", "again = search(con, q, fili=fili,")}
    yield "AE2", "saint as a place prefix", {"search": c.search.replace('"saint", ', "", 1)}
    yield "AE3", "town words kept", {"js": m(js, "!lieuKey(w).split(\" \").every((x) => gone.has(x))", "true")}
    yield "AE3", "abbreviation kept in the query", {"js": m(js, "!lieuKey(w).split(\" \").every((x) => gone.has(x))", "!foldTxt(w).split(\" \").every((x) => gone.has(x))")}
    yield "AE3", "search never moves", {"js": m(js, "kwTownMove(kw, q, lieux, C.rows, ktKm) : null;", "null : null;")}
    yield "AE3", "départements moved", {"js": m(js, '&& carteLieu(lieux, i.value).t === "ville"', "")}
    yield "AE4", "planb public again", {"api": m(c.api, '"/api/planb"', '"/api/planb-x"')}
    yield "AE4", "code in the path", {"js": m(js, "d = await planbAsk(`/api/planb?${qs}`)",
                                          "d = await planbAsk(`/api/planb/${encodeURIComponent(cod)}?${qs}`)")}
    yield "AE5", "old rule", {"journey": m(c.journey, ' or (x["bg_prop_latest"] or 0) > 0:', ":")}
    yield "AE5", "always rare", {"journey": m(c.journey, ' or (x["bg_prop_latest"] or 0) > 0:', " or True:")}
    yield "AE6", "campaigns unsaid", {"js": m(js, ' : "tous bacs, pas de chiffre pour votre bac seul"}, campagnes réunies`;', ' : "tous bacs"}`;')}
    yield "AE6", "plural always", {"js": js.replace('${fmt(pr.en_position)} candidat${Number(pr.en_position) > 1 ? "s" : ""}', "${fmt(pr.en_position)} candidats").replace('candidat${Number(', "candidats${'' && Number(")}
    yield "AE6", "percentile back", {"js": m(js, '["… place parmi les formations de la même filière"', '["… percentile filière"')}
    yield "AE6", "chances back", {"tension": m(c.tension, "ne veut pas dire un taux d'accès bas", "ne veut pas dire peu de chances")}
    yield "AE7", "capped shown", {"js": m(js, "return b.acces_estime >= 100 || b.acces_estime >", "return b.acces_estime >")}
    yield "AE7", "official first", {"js": m(js, "${reo ? figTd + offTd : offTd + figTd}", "${offTd + figTd}")}
    yield "AE8", "kit without vigilance", {"kit": m(c.kit, '"KIT_VIGILANCE", ', "")}


@check("AE9 mutation test: every seeded bug is caught by the check it targets")
def ae9(c: Ctx):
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
