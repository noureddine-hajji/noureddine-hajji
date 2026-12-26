"""Red team of the place named in the search words (owner, 2026-12-24: a student of the académie de Lille got 0 result for
« BUT GEA Villeurbanne » and « infirmière Bordeaux »: the search stayed on the académie the page had chosen).

The page's own `doSearch` runs in Node with a stubbed form and search engine; what it leaves in the filters is compared with the rule
written here in words:

  LN1 a town named with other words becomes the place, its circle drawn, whatever place the PAGE chose (académie or home town)
  LN2 words naming a place the circle cannot take (a town alone, a région, a formation far from the town of its name): the page's place is dropped
  LN3 never touched: a search that names no place keeps the page's place; a place the STUDENT typed always stays
  LN5 a place opened from a shared link is a chosen one: the flag an earlier visit left is cleared before doSearch can read it
  LN4 mutation test: every seeded bug is caught

    python scripts/redteam_lieu_nomme.py
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import redteam_robustesse as RB  # noqa: E402

JS = ROOT / "suptracker" / "static" / "app.js"
CHECKS: list = []
TOPS = ("foldText", "foldTxt", "mfold", "neSaitPas", "lieuKey", "carteLieu", "lieuAvant", "lieuRendu", "autoTownStep", "kwNommeLieu", "autresLieux", "carteKm", "kwTownMove", "MA_VILLE")
ACAD, HOME, TYPED, EMPTY = "Académie de Lille", "Ma ville : Lille (59)", "Nantes (44)", ""
KM = 50

STUB = """
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), CARTE_KM_DEFAULT = 50, seq = 1;
const haversineKm = (a, b, c, d) => Math.hypot(a - c, (b - d) * 0.7) * 111;
const carteLieuNom = (l, L) => L.v, apiErrorText = String, suggestLycee = () => {}, save = () => {};
const $view = { dataset: { rendered: "carte" } }, C = { rows: D.rows }, lieux = new Map(D.lieux);
"""
RUN = """
(async () => { const out = [];
  for (const t of D.cases) {
    const F = { q: "", ...t.F }, carteUI = { seq: 1, lieuAuto: t.auto }; F.auto = t.auto;
    const qEl = { value: t.q }, lieuEl = { value: t.field }, kmEl = { value: String(D.km), options: [] }, kmBox = { hidden: !t.F.autour };
    const kwLoad = async (q) => ({ q, interp: t.interp, rank: new Map((t.best || []).map((c, i) => [c, i])) });
    %s
    await doSearch();
    out.push({ q: F.q, lieu: F.lieu, autour: F.autour && [F.autour.lat, F.autour.lon, F.autour.km], txt: F.lieuTxt, auto: carteUI.lieuAuto, fauto: F.auto, field: lieuEl.value, box: kmBox.hidden });
  }
  process.stdout.write(JSON.stringify(out)); })();
"""
LIEUX = [["Lille (59)", {"t": "ville", "v": "Lille", "lat": 50.63, "lon": 3.06}], ["Bordeaux (33)", {"t": "ville", "v": "Bordeaux", "lat": 44.84, "lon": -0.58}],
         [HOME, {"t": "ville", "v": "Lille", "lat": 50.63, "lon": 3.06}], [TYPED, {"t": "ville", "v": "Nantes", "lat": 47.22, "lon": -1.55}],
         ["Dijon (21)", {"t": "ville", "v": "Dijon", "lat": 47.32, "lon": 5.04}], [ACAD, {"t": "acad", "v": "Lille"}], ["Bretagne (région)", {"t": "region", "v": "Bretagne"}]]
ROWS = [{"cod_aff_form": "BX", "lat": 44.8, "lon": -0.6}, {"cod_aff_form": "NEVERS", "lat": 46.99, "lon": 3.16}]
PLACES = {"academie": {"F": {"lieu": {"t": "acad", "v": "Lille"}, "autour": None, "lieuTxt": ACAD}, "field": ACAD, "auto": "academie"},
          "ville": {"F": {"lieu": None, "autour": {"lat": 50.63, "lon": 3.06, "km": KM}, "lieuTxt": HOME}, "field": HOME, "auto": "ville"},
          "tape": {"F": {"lieu": None, "autour": {"lat": 47.22, "lon": -1.55, "km": KM}, "lieuTxt": TYPED}, "field": TYPED, "auto": ""},
          "change": {"F": {"lieu": {"t": "acad", "v": "Lille"}, "autour": None, "lieuTxt": ACAD}, "field": TYPED, "auto": "academie"}}


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self):
        self.js = JS.read_text(encoding="utf-8")


def lieu(*values):
    return [{"type": "lieu", "value": v} for v in values]


def search(js: str, cases: list[tuple]) -> list[dict]:
    """(place, words, places the engine read, best formations) → what doSearch left in the filters."""
    i = js.index("  async function doSearch() {")
    body = js[i: js.index("\n  }\n", i) + 4]
    data = {"rows": ROWS, "lieux": LIEUX, "km": KM,
            "cases": [{**PLACES[p], "q": q, "interp": interp, "best": best} for p, q, interp, best in cases]}
    return RB.node(STUB + "".join(RB.top(js, n) + "\n" for n in TOPS) + RUN % body, data)


@check("LN1 a town named with other words becomes the place, whatever place the page chose")
def ln1(c: Ctx):
    cases = [(p, "infirmière Bordeaux", lieu("bordeaux"), ["BX"]) for p in ("academie", "ville")]
    bad = [(k[0], g) for k, g in zip(cases, search(c.js, cases))
           if g["q"] != "infirmière" or g["autour"] != [44.84, -0.58, KM] or g["lieu"] is not None or g["field"] != "Bordeaux (33)"
           or g["txt"] != "Bordeaux (33)" or g["auto"] or g["fauto"] or g["box"]]
    return not bad, f"{len(cases)} searches; problems {bad[:2]}"


@check("LN2 a place the circle cannot take: the page's own place is dropped, the words stay whole")
def ln2(c: Ctx):
    words = [("Bordeaux", lieu("bordeaux"), ["BX"]), ("BUT GEA Bretagne", lieu("bretagne"), []),
             ("IUT de Dijon Antenne de Nevers", lieu("dijon"), ["NEVERS"])]
    cases = [(p, *w) for p in ("academie", "ville") for w in words]
    bad = [(k[:2], g) for k, g in zip(cases, search(c.js, cases))
           if g["q"] != k[1] or g["lieu"] is not None or g["autour"] is not None or g["field"] or g["txt"] or g["auto"] or g["fauto"] or not g["box"]]
    return not bad, f"{len(cases)} searches; problems {bad[:2]}"


@check("LN3 no place named: the page's place stays; a place the student typed always stays")
def ln3(c: Ctx):
    keep = [(p, "BTS NDRC", [{"type": "type", "value": "bts"}], ["BX"]) for p in ("academie", "ville", "tape")]
    typed = [(p, q, lieu(v), b) for p in ("tape", "change") for q, v, b in (("infirmière Bordeaux", "bordeaux", ["BX"]), ("Bordeaux", "bordeaux", ["BX"]), ("BUT Bretagne", "bretagne", []))]
    cases = keep + typed
    bad = []
    for (p, q, *_), g in zip(cases, search(c.js, cases)):
        w = PLACES["tape" if p == "change" else p]
        a = w["F"]["autour"]
        if (g["q"], g["lieu"], g["autour"], g["txt"], g["field"], g["auto"]) != (q, w["F"]["lieu"], a and [a["lat"], a["lon"], KM], w["F"]["lieuTxt"], w["field"], w["auto"]):
            bad.append(((p, q), g))
    return not bad, f"{len(cases)} searches; problems {bad[:2]}"


@check("LN5 a shared link's place is a chosen one: the page's flag from an earlier visit is cleared")
def ln5(c: Ctx):
    i = c.js.index("  if (share) {\n    for (const [gr] of carteGroups())")
    bloc = c.js[i: c.js.index("\n  }\n", i) + 4]
    got = RB.node("""const IN = JSON.parse(require('fs').readFileSync(0, 'utf8')), CARTE_DEFAULT = {}, carteGroups = () => [["types"]];
const out = IN.map(({ auto, share }) => { const F = { auto, lieu: { t: "acad", v: "Lille" }, q: "" }, carteUI = { lieuAuto: auto };
""" + bloc + """ return [F.auto, carteUI.lieuAuto, F.lieuTxt]; });
process.stdout.write(JSON.stringify(out));""", [{"auto": a, "share": {"F": {}, "q": "BTS", "lieuTxt": "Nantes (44)"} if s else None}
                                                  for a in ("academie", "ville") for s in (True, False)])
    want = [["", "", "Nantes (44)"], ["academie", "academie", None], ["", "", "Nantes (44)"], ["ville", "ville", None]]
    return got == want, f"{got}"


MUTANTS = [
    ("a shared place taken for the page's own", 'F.auto = ""; carteUI.lieuAuto = "";            // the link\'s place', "// the link's place", "LN5"),
    ("the académie of the page kept (the owner's case)", " || carteUI.lieuAuto) ? kwTownMove(", ") ? kwTownMove(", "LN1"),
    ("a typed place replaced by the words' town", "const kt = kw && (!lt || lt.startsWith(MA_VILLE) || carteUI.lieuAuto) ?", "const kt = kw ?", "LN3"),
    ("the page's place kept for a town alone or a région", "} else if (carteUI.lieuAuto && kwNommeLieu(kw)) {", "} else if (false) {", "LN2"),
    ("a typed place dropped", "} else if (carteUI.lieuAuto && kwNommeLieu(kw)) {", "} else if (kwNommeLieu(kw)) {", "LN3"),
    ("the page's place dropped without a place named", "} else if (carteUI.lieuAuto && kwNommeLieu(kw)) {", "} else if (carteUI.lieuAuto) {", "LN3"),
    ("any word read as a place", '.some((i) => i.type === "lieu");', ".length > 0;", "LN3"),
    ("the académie forgotten in the filters", 'typed never does\n      lieuAvant(F, lt, carteUI.lieuAuto, kmEl.value); F.autoTown = ""; F.autoVide = q;\n      carteUI.lieuAuto = ""; F.auto = ""; F.lieu = null;', 'typed never does\n      lieuAvant(F, lt, carteUI.lieuAuto, kmEl.value); F.autoTown = ""; F.autoVide = q;\n      carteUI.lieuAuto = ""; F.auto = "";', "LN2"),
    ("the field still names the dropped place", 'F.lieuTxt = ""; lieuEl.value = ""; kmBox.hidden = true;\n    }\n    carteUI.kw', 'F.lieuTxt = ""; kmBox.hidden = true;\n    }\n    carteUI.kw', "LN2"),
]


@check("LN4 mutation test: every seeded bug is caught")
def ln4(c: Ctx):
    js, by, missed = c.js, {f.check_name.split()[0]: f for f in CHECKS}, []
    for name, a, b, target in MUTANTS:
        if js.count(a) != 1:
            missed.append(f"{name}: anchor found {js.count(a)} times")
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
        print("PASS" if r["ok"] else "FAIL", r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
