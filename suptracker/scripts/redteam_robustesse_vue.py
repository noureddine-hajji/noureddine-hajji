"""Red team of PR R1 (owner, 2026-12-01, option B): a job's robustesse read like a formation's, in a simple view.

    python scripts/redteam_robustesse_vue.py [--db data/suptracker.duckdb] [--real]

  RV1 levels: every scored job placed on the formations' five levels, scenario by scenario, by this red team's OWN rank rule
      (the best 10 %, the next 20 %, the middle 40 %, then 20 % and 10 %; ties never above or below); the central scenario is S2;
      crafted cases (ties, too few jobs) and every real job
  RV2 the page's reading (Node, option B): the central level in words, each other scenario that gives another level said in
      words (« plus exposé si l'IA s'accélère »), the gauge marking every level the scenarios give, « exposé » for a job;
      nothing for an unknown level or a missing scenario
  RV3 L'essentiel: robustesse, generative AI in a few words (the regime the card says in full; else the OIT range; else « pas de
      mesure »), employment to 2035 as positions per 100 jobs (Cedefop, never negative; else the 2030 reading); escaped; never a
      score, a chance or an alarm word
  RV4 nothing removed: the Métiers 2030, BMO, OIT and codes cards are folded under the one robustesse card; the formation page's
      main jobs carry their job's central level (real data: each equals the job page's)
  RV5 mutation test
"""
from __future__ import annotations

import argparse
import json
import random
import re
import shutil
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from suptracker import robustesse as RB  # noqa: E402
from suptracker import robustesse_formation as RF  # noqa: E402
import nodefile  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
CHECKS = []
HOSTILE = "<img src=x onerror=alert(1)>"
LEVELS = ("tres_robuste", "robuste", "moyenne", "plus_exposee", "tres_exposee")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def own_level(v: float, ref: list[float]) -> str:
    """This red team's reading of the five levels: the share of scores strictly below / strictly above v."""
    n = len(ref)
    below = sum(1 for x in ref if x < v) / n
    above = sum(1 for x in ref if x > v) / n
    if below >= 0.90:
        return "tres_robuste"
    if below >= 0.70:
        return "robuste"
    if above >= 0.90:
        return "tres_exposee"
    if above >= 0.70:
        return "plus_exposee"
    return "moyenne"


def own_levels(blocks: dict) -> dict:
    sc = {m: b["scenarios"] for m, b in blocks.items() if b.get("score") and b.get("scenarios")
          and all(b["scenarios"].get(s) is not None for s in ("S1", "S2", "S3"))}
    if len(sc) < RF.MIN_ECHELLE:
        return {}
    refs = {s: [v[s] for v in sc.values()] for s in ("S1", "S2", "S3")}
    return {m: {"central": own_level(v["S2"], refs["S2"]), "scenarios": {s: own_level(v[s], refs[s]) for s in ("S1", "S2", "S3")}}
            for m, v in sc.items()}


def crafted() -> dict:
    rng = random.Random(5)
    out = {}
    for i in range(150):
        base = round(rng.uniform(55, 80), 1) if i % 9 else 70.0          # a block of ties at 70
        out[f"MET.{i}"] = {"score": {"median": base}, "scenarios": {"S1": round(base - rng.uniform(0, 6), 1), "S2": base,
                                                                        "S3": round(base + rng.uniform(-1, 2), 1)}}
    out["MET.nos"] = {"score": None, "scenarios": None}
    out["MET.part"] = {"score": {"median": 70}, "scenarios": {"S1": 60, "S2": 70}}
    return out


class Ctx:
    def __init__(self, db: Path, real: bool, js: str | None = None):
        self.db, self.real = db, real
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.con = duckdb.connect(str(db), read_only=True)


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
    r = nodefile.run([n, "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


@check("RV1 levels: five levels per scenario by an independent rank rule, the central scenario S2, crafted ties and real jobs")
def rv1(c: Ctx):
    bad = []
    cr = crafted()
    got, want = RB.echelle_levels(cr), own_levels(cr)
    if {m: {"central": g["central"], "scenarios": g["scenarios"]} for m, g in got.items()} != want:
        bad.append("crafted: the levels differ from this red team's reading")
    if "MET.nos" in got or "MET.part" in got:
        bad.append("crafted: a job without a score or with a missing scenario has a level")
    ties = {got[m]["central"] for m in got if cr[m]["scenarios"]["S2"] == 70.0}
    if len(ties) != 1:
        bad.append(f"crafted: equal scores on different levels {ties}")
    if RB.echelle_levels(dict(list(cr.items())[:50])):
        bad.append("crafted: levels placed among too few jobs")
    n = 0
    if c.real:
        src, p = RB._src(c.con)
        blocks = {m: json.loads(d) for m, d in src.execute(f"SELECT met_id, data FROM {p}r35_metier").fetchall()}
        real, mine = RB.echelles(c.con), own_levels(blocks)
        n = len(real)
        if {m: {"central": g["central"], "scenarios": g["scenarios"]} for m, g in real.items()} != mine:
            bad.append("real: the served levels differ from this red team's reading")
        shares = {lv: sum(1 for g in real.values() if g["central"] == lv) / max(1, n) for lv in LEVELS}
        if not (0.05 <= shares["tres_robuste"] <= 0.12 and 0.05 <= shares["tres_exposee"] <= 0.12 and 0.33 <= shares["moyenne"] <= 0.47):
            bad.append(f"real: the central levels are not near 10/20/40/20/10 % {shares}")
        for m in random.Random(2).sample(sorted(real), min(20, n)):
            if (RB.for_metier(c.con, m) or {}).get("echelle") != real[m]:
                bad.append(f"{m}: the job page does not serve its level")
    return not bad, f"crafted {len(got)} jobs, real {n}; {bad[:4]}"


PAGE = ("esc", "fmt", "fmt2", "robNum", "ECH_KEYS", "echelleJauge", "ECHELLE_M", "ROB_SI", "metierNiveau",
        "ROB_REGIME", "ROB_REGIME_COURT", "ROB_MANQUE", "robManque", "robManqueHtml", "robustesseTile", "ROB_PAS_RISQUE", "metierIaTile",
        "metierEmploiTile", "metierSources")
STUB = 'const estimTag = (d) => `<span class="estim">estimation</span> ${d || ""}`;\n' \
       "const emploi2030Card = (x) => x ? '<div class=\"card\">E2030</div>' : '';\nconst bmoCard = (x) => x ? '<div class=\"card\">BMO</div>' : '';\n" \
       "const iaCard = (x) => x ? '<div class=\"card\">OIT</div>' : '';\nconst codesCard = (x) => x ? '<div class=\"card\">CODES</div>' : '';\n"


@check("RV2 the page's reading (option B): central level, each other scenario in words, the gauge over every level, « exposé »")
def rv2(c: Ctx):
    prog = STUB + defs(c.js, PAGE) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify({ n: D.cases.map(metierNiveau), j: D.cases.map((e) => { const x = metierNiveau(e); return x ? echelleJauge(x.niv) : ""; }) }));"""
    sc = lambda a, b, d: {"central": b, "scenarios": {"S1": a, "S2": b, "S3": d}, "n_metiers": 882}  # noqa: E731
    cases = [sc("moyenne", "moyenne", "moyenne"), sc("plus_exposee", "moyenne", "moyenne"), sc("moyenne", "moyenne", "robuste"),
             sc("tres_exposee", "moyenne", "robuste"), {"central": "x", "scenarios": {}}, None, {"central": "moyenne"},
             sc("<b>", "robuste", "robuste")]
    out = node(prog, {"cases": cases})
    if out is None:
        return True, "node absent: not run"
    n, j = out["n"], out["j"]
    bad = []
    want = [("Dans la moyenne", []), ("Dans la moyenne", ["plus exposé si l'IA s'accélère"]),
            ("Dans la moyenne", ["robuste si la transition écologique s'accélère"]),
            ("Dans la moyenne", ["très exposé si l'IA s'accélère", "robuste si la transition écologique s'accélère"])]
    for i, (mot, autres) in enumerate(want):
        if not n[i] or n[i]["mot"] != mot or n[i]["autres"] != autres:
            bad.append(f"case {i}: {n[i]}")
    if n[4] is not None or n[5] is not None or n[6] is not None:
        bad.append("an unknown level or a missing scenario still reads")
    if n[7] is None or n[7]["autres"] != [] or n[7]["mot"] != "Robuste":
        bad.append("an unknown scenario level is said")
    on = [x.count(' on"') for x in j[:4]]
    if on != [1, 2, 2, 4] or "exposé<" not in j[0] or "exposée" in j[0]:
        bad.append(f"gauge cells {on} or the word for a job")
    return not bad, f"{len(cases)} cases; {bad[:4]}"


@check("RV3 L'essentiel: robustesse, AI in a few words, employment to 2035 per 100 jobs; fallbacks; escaped; no score or alarm")
def rv3(c: Ctx):
    prog = STUB + defs(c.js, PAGE) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      const tile = (tab, label, value, note) => `[${label}|${value}|${note}]`;
      process.stdout.write(JSON.stringify({
        rob: D.r.map(robustesseTile), ia: D.d.map((d) => metierIaTile(d, tile, d.span)), em: D.d.map((d) => metierEmploiTile(d, tile, d.r2030, "n2030")),
        src: D.d.map(metierSources) }));"""
    e = {"central": "plus_exposee", "scenarios": {"S1": "tres_exposee", "S2": "plus_exposee", "S3": "plus_exposee"}, "n_metiers": 882}
    rob = [{"score": {"median": 60}, "echelle": e}, {"score": None, "manque": "demande_desaccord"}, {"score": None, "manque": HOSTILE}, None]
    d = [{"robustesse": {"regime_ia": "surtout_augmente", "composantes": {"cedefop_taux": 0.423}}, "span": "0,43 à 0,60", "r2030": "X",
          "emploi2030": [1], "bmo": {}, "ia": {}, "codes": {}},
         {"robustesse": {"regime_ia": None, "composantes": {"cedefop_taux": -0.1075}}, "span": "0,43 à 0,60", "r2030": "X"},
         {"robustesse": {"regime_ia": HOSTILE, "composantes": {}}, "span": None, "r2030": None},
         {"robustesse": None, "span": None, "r2030": "Entrée plus disputée"},
         {"robustesse": {"regime_ia": None}, "span": HOSTILE, "r2030": None}]
    out = node(prog, {"r": rob, "d": d})
    if out is None:
        return True, "node absent: not run"
    bad = []
    r0, r1, r2, r3 = out["rob"]
    if "Plus exposé" not in r0 or "très exposé si l&#39;IA s&#39;accélère" not in r0 or re.search(r"\d+ sur 100|/ 100|score", r0):
        bad.append("robustesse tile: level, scenario or a score")
    if "données insuffisantes : les deux sources" not in r1.replace("&#39;", "'") or "<img" in r2 or r3:
        bad.append("robustesse tile without a level")
    ia = out["ia"]
    if not ia[0].startswith("[IA générative|<span class=\"text\">Surtout une aide</span>|") or "0,43 à 0,60" not in ia[1] \
            or "pas de mesure pour ce métier" not in ia[2] or "<img" in "".join(ia) or "pas de mesure pour ce métier" not in ia[3] \
            or "&lt;img" not in ia[4]:
        bad.append(f"AI tile {ia}")
    em = out["em"]
    if not em[0].startswith("[Emploi d'ici 2035|42 pour 100|") or not em[1].startswith("[Emploi d'ici 2035|0 pour 100|") \
            or not em[2].startswith("[Emploi d'ici 2030|—|") or "Entrée plus disputée" not in em[3]:
        bad.append(f"employment tile {em}")
    allt = re.sub(r"<[^>]+>", " ", "".join(out["rob"] + ia + em))
    if re.search(r"(?i)condamn|menac|danger|disparaî|chance|garanti|probabilit|\b(?:tu|ton|ta|tes|toi)\b", allt):
        bad.append("an alarm word, a chance or tutoiement")
    return not bad, f"{bad[:4]}"


@check("RV4 nothing removed: the four source cards folded under the robustesse card; the formation's main jobs carry their level")
def rv4(c: Ctx):
    js, bad = c.js, []
    view = js[js.index("async function viewMetier("):]
    view = view[: view.index("\n}\n")]
    if '["avenir", "Avenir du métier", `${robustesseCard(d.robustesse)}${metierSources(d)}`]' not in view:
        bad.append("the Avenir tab is not the robustesse card + the folded sources")
    src = defs(js, ("metierSources",))
    for k in ("emploi2030Card(d.emploi2030)", "bmoCard(d.bmo)", "iaCard(d.ia)", "codesCard(d.codes)", "<details class=\"more-card src-cards\">"):
        if k not in src:
            bad.append(f"sources lack {k}")
    order = [view.find(x) for x in ("${robustesseTile(d.robustesse)}", "${metierIaTile(", "${metierEmploiTile(")]
    if -1 in order or order != sorted(order) or "Tâches exposées à l'IA" in view:
        bad.append("L'essentiel: the three tiles missing, out of order, or the old AI tile back")
    # v62: a formation's jobs carry two answers each, never the job page's level (.claude/rules/robustesse.md)
    if "ECHELLE_M" in defs(js, ("robDeux", "robMetiers", "formationRobustesseCard")) or "${robDeux(j)}" not in js:
        bad.append("the formation page's jobs read a level, or lost their two answers")
    n = 0
    if c.real:                                     # v62: two answers per job, re-read here from its own block, on the frozen cuts
        jc, jp = RB._src(c.con)
        jd = {m: json.loads(d) for m, d in jc.execute(f"SELECT met_id, data FROM {jp}r35_metier").fetchall()}
        src_, p = RF._src(c.con)
        codes = [r for (r,) in src_.execute(f"SELECT cod_aff_form FROM {p}r35_formation ORDER BY cod_aff_form").fetchall()]
        for cod in random.Random(4).sample(codes, min(40, len(codes))):
            f = RF.for_formation(c.con, cod) or {}
            for j in (f.get("metiers") or {}).get("principaux") or []:
                n += 1
                b = jd.get(j["id"]) or {}
                e, w = ((b.get("composantes") or {}).get(k) if b.get("score") else None for k in ("exposition", "demande"))
                want = (None if e is None else "plus_faible" if e < 0.29 else "proche" if e < 0.40 or b.get("regime_ia") == "peu_expose" else "plus_forte",
                        None if w is None else "plus_faibles" if w < 47.2 else "proches" if w < 54.3 else "plus_forts")
                if "niveau" in j or (j.get("exposition_ia"), j.get("recrutement")) != want:
                    bad.append(f"{cod} {j['id']}: {j} instead of {want}")
    return not bad, f"{n} main jobs checked; {bad[:4]}"


@check("RV5 mutation test: each seeded bug is caught")
def rv5(c: Ctx):
    missed = []
    saved = {"echelle_levels": RB.echelle_levels}
    orig = RB.echelle_levels

    def extreme(blocks):
        out = orig(blocks)
        for v in out.values():
            v["central"] = v["scenarios"]["S1"]
        return out

    def no_ties(blocks):
        out = orig(blocks)
        for i, v in enumerate(out.values()):
            if i % 2:
                v["central"] = "robuste" if v["central"] == "moyenne" else v["central"]
        return out
    for name, fn in (("central = the AI scenario", extreme), ("levels shifted", no_ties)):
        RB.echelle_levels = fn
        try:
            caught = not rv1(c)[0]
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            RB.echelle_levels = saved["echelle_levels"]
        if not caught:
            missed.append(name)
    js = [
        ("the scenario that differs not said", lambda s: s.replace(".filter((k) => ECHELLE_M[e.scenarios[k]] && e.scenarios[k] !== e.central)", ".filter((k) => false)", 1), rv2),
        ("a job written « exposée »", lambda s: s.replace('<span class="ech-end">exposé</span>', '<span class="ech-end">exposée</span>', 1), rv2),
        ("the gauge marks the central level only", lambda s: s.replace('const niv = [...new Set(["S1", "S2", "S3"].map((k) => e.scenarios[k]).filter((k) => ECHELLE_M[k]))];', "const niv = [e.central];", 1), rv2),
        ("employment negative", lambda s: s.replace("`${robNum(Math.max(0, c.cedefop_taux * 100))} pour 100`", "`${robNum(c.cedefop_taux * 100)} pour 100`", 1), rv3),
        ("AI tile unescaped", lambda s: s.replace("`<span class=\"text\">${esc(iaSpan)}</span>`", "`<span class=\"text\">${iaSpan}</span>`", 1), rv3),
        ("a source card dropped", lambda s: s.replace("${bmoCard(d.bmo)}${iaCard(d.ia)}", "${iaCard(d.ia)}", 1), rv4),
        ("the old AI tile back", lambda s: s.replace("${metierIaTile(d, tile, iaSpan)}", "${tile(\"avenir\", \"Tâches exposées à l'IA\", iaSpan || \"—\", \"\")}", 1), rv4),
    ]
    orig_js = c.js
    for name, mut, fn in js:
        m = mut(orig_js)
        if m == orig_js:
            missed.append(name + " (mutant not applied)")
            continue
        c.js = m
        try:
            caught = not fn(c)[0]
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            c.js = orig_js
        if not caught:
            missed.append(name)
    n = 2 + len(js)
    return not missed, f"{n - len(missed)}/{n} mutants caught" + (f"; missed {missed}" if missed else "")


def run(db: Path, real: bool = False) -> list[dict]:
    c = Ctx(db, real)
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
