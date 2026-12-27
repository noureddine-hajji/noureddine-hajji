"""Red team of the zone filter's eight boxes (owner, 2026-12-24: « Autre ou non situé » mixed apprenticeship offers, new formations,
rare ones and hors-profil; a sécurité that is not solid was in no box at all).

  FS1 partition (Node): every kind of row falls in exactly ONE box, the one an independent reading gives; the boxes add up
  FS2 legend, marks and names: the legend's counts add up to the rows; a zone not read is never named; labels approved by the owner
  FS3 wiring: the panel, the counts and the active filter use the same list; the former « autre » filter ticks the four new boxes
  FS4 server (warehouse): `sans_chiffres` = the indéterminés whose bac had enough candidates and admits, re-derived from the counts
  FS5 mutation test: every seeded bug is caught

    python scripts/redteam_filtre_zone.py
"""
from __future__ import annotations

import argparse
import itertools
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import redteam_robustesse as RB  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
DB = ROOT / "data" / "suptracker.duckdb"
LABELS = [["securite", "Vœu de sécurité"], ["confirmer", "Sécurité à confirmer"], ["ouvert", "Accès très ouvert"], ["cible", "Vœu cible"], ["ambitieux", "Vœu ambitieux"],
          ["hors_profil", "Hors-profil"], ["rare", "Rare pour votre bac"], ["apprentissage", "En apprentissage"],
          ["sans", "Nouvelle ou sans chiffres publiés"]]
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self):
        self.js, self.carte = (STATIC / "app.js").read_text(), (ROOT / "suptracker" / "carte.py").read_text()


def tops(js: str, *names) -> str:
    out = [RB.top(js, n) for n in names]
    if not all(out):
        raise RuntimeError(f"not found in the page: {[n for n, t in zip(names, out) if not t]}")
    return "\n".join(out)


PAGE = ("esc", "CARTE_ZONES", "CARTE_SORTES", "CARTE_SORTES_AUTRE", "carteSorte", "carteSorteLabel", "carteMotZone", "carteLegende")
STUB = """
const fmt = (x) => String(x), ZONES = { securite: { label: "Vœu de sécurité" }, ouvert: { label: "Accès très ouvert" }, cible: { label: "Vœu cible" }, ambitieux: { label: "Vœu ambitieux" } };
const CARTE_SHAPE = { securite: "rond", ouvert: "losange", cible: "carré", ambitieux: "triangle" }, carteColor = () => "x", carteLabel = (z) => ZONES[z].label;
const D = JSON.parse(require("fs").readFileSync(0, "utf8"));
"""


def rows() -> list[dict]:
    zones = ("securite", "ouvert", "cible", "ambitieux", "hors_profil", "non_ouvert", "indetermine", None)
    out = [{"zone": z, "uncertain": u, "small_cohort": s, "sans_chiffres": x}
           for z, u, s, x in itertools.product(zones, (False, True), (False, True), (False, True)) if not (x and z != "indetermine")]
    return out + [{"stats": False, "nouvelle": n, "zone": None} for n in (True, False, None)]


def box(r: dict) -> str:
    """The box, from the owner's words, not from the page's code."""
    if r.get("stats") is False:
        return "sans" if r["nouvelle"] else "apprentissage"
    return {"securite": "confirmer" if r["uncertain"] or r["small_cohort"] else "securite", "ouvert": "ouvert", "cible": "cible", "ambitieux": "ambitieux",
            "hors_profil": "hors_profil", "non_ouvert": "rare", "indetermine": "sans" if r["sans_chiffres"] else "rare", None: "sans"}[r["zone"]]


@check("FS1 partition: every row in exactly one box, the one an independent reading gives")
def fs1(c: Ctx):
    rs = rows()
    got = RB.node(STUB + tops(c.js, *PAGE, "carteHas") + """
process.stdout.write(JSON.stringify(D.map((f) => CARTE_SORTES.map(([k]) => k).filter((k) => carteHas(f, "zones", k)))));""", rs)
    bad = [(r, g) for r, g in zip(rs, got) if g != [box(r)]]
    return not bad, f"{len(rs)} kinds of rows, boxes used {len({box(r) for r in rs})}/8; problems {bad[:3]}"


@check("FS2 legend adds up, a zone not read is never named, the owner's labels")
def fs2(c: Ctx):
    rs, bad = rows(), []
    got = RB.node(STUB + tops(c.js, *PAGE) + """
const n = {}; D.forEach((f) => { const k = carteSorte(f); n[k] = (n[k] || 0) + 1; });
process.stdout.write(JSON.stringify({ labels: CARTE_SORTES, leg: carteLegende(n), none: carteLegende({}), un: carteLegende({ securite: 2 }),
  mots: [{ zone: null }, { zone: undefined }, { zone: "cible" }, { stats: false, nouvelle: true }, { stats: false }].map(carteMotZone) }));""", rs)
    if got["labels"] != LABELS:
        bad.append("labels")
    leg = [re.sub(r"<[^>]+>", "", x) for x in re.findall(r"<span>.*?</span>", got["leg"])]
    n = {k: sum(box(r) == k for r in rs) for k, _ in LABELS}
    want = [f"Vœu de sécurité (rond) : {n['securite'] + n['confirmer']}, dont {n['confirmer']} à confirmer", f"Accès très ouvert (losange) : {n['ouvert']}", f"Vœu cible (carré) : {n['cible']}",
            f"Vœu ambitieux (triangle) : {n['ambitieux']}"] + [f"{lb} : {n[k]}" for k, lb in LABELS[5:]]
    if leg != want or sum(int(re.search(r" : (\d+)", x).group(1)) for x in leg) != len(rs):
        bad.append(("legend", leg))
    if got["none"].count("<span>") != 3 or "confirmer" in got["un"]:
        bad.append("an empty kind is listed")
    if got["mots"] != ["", "", ", vœu cible", ", nouvelle ou sans chiffres publiés", ", en apprentissage"]:
        bad.append(("marks", got["mots"]))
    helps = RB.top(c.js, "FI_HELP")
    for w in ("ne garde que les sécurités solides ; les autres sont « à confirmer »", "« Hors-profil » : très peu d'admis avec votre mention ou moins",
              "« Rare pour votre bac » : trop peu de candidats ou d'admis de votre bac"):
        if w not in helps:
            bad.append(("help", w))
    return not bad, f"{len(leg)} legend entries; problems {bad[:3]}"


@check("FS3 wiring: one list for the panel, the counts and the active filter; the former box ticks the four")
def fs3(c: Ctx):
    v, bad = RB.top(c.js, "viewCarte"), []
    for w in ("facetOpts.zones = CARTE_SORTES.map(([k]) => k);", 'CARTE_SORTES.map(([k]) => box2("zones", k, zoneLabel(k)))',
              "F.zones.map(carteSorteLabel)", "const k = carteSorte(f); counts[k] = (counts[k] || 0) + 1;", "carteLegende(counts)",
              "(Zraw.sans_chiffres || []).forEach((c) => sans.add(c));", "f.sans_chiffres = sans.has(f.cod_aff_form);",
              "`${f.etablissement}${carteMotZone(f)}`"):
        if v.count(w) != 1:
            bad.append(w)
    m = re.search(r"  F\.zones = ok && Array\.isArray\(F\.zones\).*?;\n", v)
    if not m:
        return False, "stored filter not read"
    got = RB.node(STUB + tops(c.js, "CARTE_SORTES", "CARTE_SORTES_AUTRE") + "const ok = true;\nprocess.stdout.write(JSON.stringify(D.map((z) => { const F = { zones: z };\n"
                  + m.group(0) + "return F.zones; })));", [["autre"], ["cible", "autre"], ["securite"], ["zzz"], None, ["rare", "rare"]])
    four = ["hors_profil", "rare", "apprentissage", "sans"]
    if got != [four, ["cible", *four], ["securite"], [], [], ["rare"]]:
        bad.append(("stored", got))
    return not bad, f"problems {bad[:3]}"


@check("FS4 server: sans_chiffres = the indéterminés with enough candidates and admits of the bac, re-derived")
def fs4(c: Ctx):
    if 'if f["zone"] == "indetermine" and not f["lec"]["fragile"]:' not in c.carte or '"sans_chiffres": sorted(sans),' not in c.carte:
        return False, "carte.zones does not carry sans_chiffres"
    if not DB.exists():
        return None, "no warehouse"
    import duckdb
    from suptracker import carte as CA, journey as J
    con, bad, seen = duckdb.connect(str(DB), read_only=True), [], []
    for serie, dkey in (("bg", J.doublette_key("MATHS", "PC")), ("bt", None), ("bp", None)):
        Z = CA.zones(con, CA.TOUS, None, dkey, "ab", serie)
        ind = [k for k, z in Z["zones"].items() if z == "indetermine"]
        rs = J.stage2(con, dkey, "ab", J.SANS_TYPE, None, serie=serie, only=ind, types=sorted({t for t, in con.execute(
            "SELECT DISTINCT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL").fetchall()} | {J.SANS_TYPE}),
            limit=len(ind) + 1, villes=False)["formations"] if ind else []
        # a figure is missing: no access rate, or no admit whose mention is known; and a bac général is not rare there, nor any bac read on a handful
        want = sorted({x["cod_aff_form"] for x in rs if (x["taux_zone"] is None or x["cdf"] is None)
                       and not x["rate_fragile"] and not (serie == "bg" and x["rare_for_serie"])})
        if Z["sans_chiffres"] != want:
            bad.append((serie, len(Z["sans_chiffres"]), len(want)))
        seen.append((serie, len(ind), len(want)))
    con.close()
    return not bad, f"(bac, indéterminés, sans chiffres) {seen}; problems {bad}"


MUTANTS = [
    ("an uncertain sécurité kept as solid", "return f.uncertain || f.small_cohort ? \"confirmer\"", "return f.small_cohort ? \"confirmer\"", "FS1"),
    ("a small cohort kept as solid", "return f.uncertain || f.small_cohort ? \"confirmer\"", "return f.uncertain ? \"confirmer\"", "FS1"),
    ("hors-profil among the rare", '"ambitieux", "hors_profil"].includes(f.zone)) return f.zone;', '"ambitieux"].includes(f.zone)) return f.zone;', "FS1"),
    ("a new formation among the apprenticeships", 'return f.nouvelle ? "sans" : "apprentissage";', 'return "apprentissage";', "FS1"),
    ("a missing figure called rare", 'return f.zone && !f.sans_chiffres ? "rare" : "sans";', 'return f.zone ? "rare" : "sans";', "FS1"),
    ("a zone not read is named", 'f.stats !== false && !f.zone ? "" : `, ', 'false ? "" : `, ', "FS2"),
    ("the sécurités to confirm left out of the legend", 'n(z) + (z === "securite" ? c : 0)', "n(z)", "FS2"),
    ("an empty kind listed", "CARTE_SORTES_AUTRE.filter(n).map(", "CARTE_SORTES_AUTRE.map(", "FS2"),
    ("a stored « autre » filter lost", '|| (F.zones.includes("autre") && CARTE_SORTES_AUTRE.includes(k))', "", "FS3"),
    ("the server's flag not read", "f.sans_chiffres = sans.has(f.cod_aff_form);", "", "FS3"),
]


@check("FS5 mutation test: every seeded bug is caught")
def fs5(c: Ctx):
    by, js, missed = {fn.check_name.split()[0]: fn for fn in CHECKS}, c.js, []
    for name, a, b, target in MUTANTS:
        if js.count(a) != 1:
            missed.append(f"{name} (anchor {js.count(a)})")
            continue
        c.js = js.replace(a, b)
        try:
            caught = by[target](c)[0] is False                # a crash proves nothing: it is reported as missed
        except Exception:  # noqa: BLE001
            caught = False
        finally:
            c.js = js
        if not caught:
            missed.append(name)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


def run(checks=None) -> list[dict]:
    c, out = Ctx(), []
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
    ap.add_argument("--checks")
    a = ap.parse_args(argv)
    res = run(set(a.checks.split(",")) if a.checks else None)
    for r in res:
        print("SKIP" if r["ok"] is None else "PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"], f"({r['s']} s)")
    return 1 if any(r["ok"] is False for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
