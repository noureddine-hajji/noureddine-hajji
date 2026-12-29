"""Red team of the audit 8 third pass (owner, 2026-12-14: « Lancer lots C et D »; « attention je souhaite maintenir la
robustesse »: D5 dropped, Robustesse 2035 stays in L'essentiel).

    python scripts/redteam_audit8c.py [--checks AC1,AC7]

  AC1 D1 the profile figure is the rate the zone reads: zoneRatePick (the page) agrees with an independent Python twin of
      journey.stage2's chain on a grid of crafted inputs (own line >= 20 confirmed and cross-checked, a bac techno / pro own
      row only, never « Autres »; then the fiche; then the report's route total >= 20; then the official rate / the route's
      estimate); dblParts follows the same order inline, prints the official rate « officiel » with no estimate tag; the
      formation page, the search card, Mes vœux and the one-page list all read it
  AC2 D2 a bac général share under MIN_GENERAL_SHARE: « rare » (no zone); « non ouvert » only when bac général candidates
      got no proposal in the latest campaign (amended by the fifth pass, lot G decision 1); the page explains « rare » as « pas fermée »
  AC3 D3 « Prévision » hidden once its campaign is over (prevision.passee: from 1 September of the target year), said with the
      next campaign; the formation page's other readers of the forecast skip it then
  AC4 D4 outside terminale the PUBLISHED share of proposals leads (reoShare, rounded once), the estimate second and labelled, the
      cap said; under min_candidats or with incoherent counts « — » and the reason
  AC5 lot C: the sources register speaks French (no workflow path), the kit says the list is stored on no server, the
      comparator's chart heading is a h2, « la seule trouvée », the project page never widens a phone, the one-page list keeps
      the apprenticeship vœux, a search card waits for the zones instead of « Autre ou non situé », the admits' share says
      « tous bacs » in words, Robustesse stays in L'essentiel (D5 refused)
  AC7 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import datetime as dt
import itertools
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402  (lot 1, PR 9: Node programs through a file)

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
MIN = 20


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, **over):
        self.js = over.get("js", (STATIC / "app.js").read_text())
        self.css = over.get("css", (STATIC / "style.css").read_text())
        self.journey = over.get("journey", (PKG / "journey.py").read_text())
        self.prevision = over.get("prevision", (PKG / "prevision.py").read_text())
        self.sources = over.get("sources", (PKG / "sources.py").read_text())

    def mod(self, name: str):
        """The package module, or (a mutant) the module built from the text held here."""
        import importlib
        import types
        real = importlib.import_module(f"suptracker.{name}")
        src = getattr(self, name)
        if src == (PKG / f"{name}.py").read_text():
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
            if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.rstrip().endswith(";"):
                return part
    return js[m.start(): js.find("\n}", m.start()) + 2]


BASE = ("esc", "fmt", "pct", "pct1", "isNum", "ESTIM_DEF", "estimTag", "DBL_SEUIL", "ligneForte", "FICHE_BAC", "ficheWho",
        "ficheSrc", "zoneRatePick")


def node(js: str, names, expr: str, data=None):
    defs = "\n".join(top(js, n) for n in (*BASE, *names))
    prog = ("const IN = " + json.dumps(data) + ";\n" if data is not None else "") + defs \
        + "\nprocess.stdout.write(JSON.stringify(" + expr + "));"
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


# ------------------------------------------------------------------ AC1
def ref_pick(serie, line, fiche, bac):
    """journey.stage2's order, written again from the owner's decision (not from the page)."""
    if line and line.get("taux") is not None and (line.get("confirmes") or 0) >= MIN and line.get("recoupe") is not False \
            and (serie == "bg" or line.get("source") == "voie"):
        return "ligne"
    if fiche and fiche.get("taux") is not None:
        return "fiche"
    if bac and bac.get("taux") is not None and (bac.get("n") if bac.get("n") is not None else bac.get("confirmes") or 0) >= MIN:
        return "rapport_bac"
    return "taux"


def grid():
    lines = [None, {"taux": 40.5, "confirmes": 25, "source": "voie"}, {"taux": 40.5, "confirmes": 19, "source": "voie"},
             {"taux": 33.0, "confirmes": 60, "source": "autres"}, {"taux": 50.0, "confirmes": 80, "source": "voie", "recoupe": False},
             {"taux": 12.0, "confirmes": 20, "source": "doublette"}]
    fiches = [None, {"taux": 61, "annee": 2025, "candidats": 300}]
    bacs = [None, {"taux": 44.0, "n": 120}, {"taux": 44.0, "n": 7}, {"taux": 70.0, "confirmes": 30}]
    return [(s, l, f, b) for s, l, f, b in itertools.product(("bg", "bt", "bp"), lines, fiches, bacs)]


@check("AC1 D1: the profile figure is the zone's rate: zoneRatePick = journey's chain, dblParts inline, four pages read it")
def ac1(c: Ctx):
    bad = []
    g = grid()
    got = node(c.js, (), "IN.map(([s, l, f, b]) => zoneRatePick(s, l, f, b))", g)
    diff = [(x, y, ref_pick(*x)) for x, y in zip(g, got) if y != ref_pick(*x)]
    if diff:
        bad.append(("zoneRatePick differs from the chain", len(diff), diff[:2]))
    # dblParts (bac général) follows the same order inline, and the official rate is said official, never an estimate
    vs = [{"rapport": l, "fiche": f, "rapport_bac": b, "taux_acces_ens": 57}
          for s, l, f, b in g if s == "bg"]
    out = node(c.js, ("ficheTxt", "avantTxt", "dblParts"), "IN.map((v) => dblParts(v))", vs)
    want = {"ligne": None, "fiche": "fiche", "rapport_bac": "rapport_bac", "taux": "officiel"}
    for v, p in zip(vs, out):
        k = ref_pick("bg", v["rapport"], v["fiche"], v["rapport_bac"])
        if (p or {}).get("source") != want[k] or (k == "ligne" and p["v"] != f"{v['rapport']['taux']:.1f}".replace(".", ",").replace(",0", "") + " %"):
            bad.append(("dblParts order", k, p and p.get("source")))
            break
        if k == "taux" and ("officiel" not in p["src"] or "estim-tag" in p["src"] or p["v"] != "57 %"):
            bad.append(("the official rate not said official, or tagged as an estimate", p))
            break
    # the four places a student reads the profile figure use the zone's order
    for fn in ("profileRateAn", "carteProfil", "vxVoieFigure", "upFig"):
        if "zoneRatePick(" not in top(c.js, fn):
            bad.append((fn, "does not read zoneRatePick"))
    if "dblParts(" not in top(c.js, "carteProfil") or "dblParts(" not in top(c.js, "dblFigure"):
        bad.append("the search card or Mes vœux does not read dblParts")
    return not bad, f"{len(g)} crafted inputs; problems {bad[:3]}"


# ------------------------------------------------------------------ AC2
@check("AC2 D2: a rare bac général reads « rare » (no zone); « non ouvert » only when bac général got no proposal")
def ac2(c: Ctx):
    bad = []
    j = c.journey
    i = j.find("rare_bg = False")
    blk = j[i:i + 1000] if i >= 0 else ""
    # audit 8 fifth pass (owner, lot G decision 1): « non ouvert » only when bac général candidates got no proposal
    if not re.search(r'if \(pr and \(pr\.get\("taux"\) or 0\) > 0\) or \(x\["bg_prop_latest"\] or 0\) > 0:\s*\n\s*rare_bg = True'
                     r'\s*\n\s*else:\s*\n\s*eligible = False', blk) \
            or "pct_serie < MIN_GENERAL_SHARE" not in blk:
        bad.append("journey: the rare rule is not « a figure or proposals to bac général => rare, else non ouvert »")
    if '{"zone": "indetermine", "uncertain": True} if rare_bg' not in j or '"rare": rare_bg' not in j \
            or '"rare_for_serie": rare_bg or' not in j:
        bad.append("journey: a rare bac général is not indéterminé, flagged rare")
    zw = top(c.js, "zoneWhyData")
    if 'if (L.rare) return f.zone === "indetermine" ? { zone: "indetermine", why: "rare" } : null;' not in zw:
        bad.append("the page does not explain « rare »")
    nz = top(c.js, "ZW_NO_ZONE")
    rare = re.search(r'rare: "([^"]+)"', nz)
    if not rare or "pas fermée" not in rare.group(1) or "reçu une proposition" not in rare.group(1):
        bad.append("« rare » not said « pas fermée » with candidates of the bac who got a proposal")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ AC3
@check("AC3 D3: « Prévision » hidden once its campaign is over, said with the next campaign; its readers skip it")
def ac3(c: Ctx):
    bad = []
    P = c.mod("prevision")
    cases = [((2026, dt.date(2026, 12, 14)), True), ((2026, dt.date(2026, 8, 31)), False), ((2026, dt.date(2026, 9, 1)), True),
             ((2027, dt.date(2026, 12, 14)), False), ((2025, dt.date(2026, 3, 1)), True)]
    for (t, d), want in cases:
        if P.passee(t, d) is not want:
            bad.append(("passee", t, str(d), want))
    if '"passee": passee(' not in c.prevision:
        bad.append("for_formation does not say whether the campaign is over")
    o = node(c.js, ("PV_PASSEE",), "PV_PASSEE({ target: 2026 })")
    if "2026" not in o or "2027" not in o or "terminée" not in o:
        bad.append(("PV_PASSEE", o))
    if "if (p.passee)" not in top(c.js, "previsionCard") or 'if (p && p.passee) return "";' not in top(c.js, "pvLine"):
        bad.append("the card or the line still shows a finished campaign's forecast")
    if "passee" not in top(c.js, "accesEvolutionCard"):
        bad.append("the evolution chart still draws a finished campaign's forecast")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ AC4
REO_NAMES = ("reoWhy", "reoShare", "reoParts", "REO_FAR", "reoFar", "REO_FAR_TXT")


@check("AC4 D4: outside terminale the published share leads, the estimate second (labelled, cap said); « — » with a reason")
def ac4(c: Ctx):
    bad = []
    cases = [{"candidats": 47, "propositions": 23, "acces_estime": 51.4, "plafonne": False, "min_candidats": 20},
             {"candidats": 40, "propositions": 40, "acces_estime": 100, "plafonne": True, "min_candidats": 20},
             {"candidats": 7, "propositions": 3, "acces_estime": None, "min_candidats": 20},
             {"candidats": 30, "propositions": 31, "acces_estime": None, "min_candidats": 20},
             {"candidats": 60, "propositions": 0, "acces_estime": None, "taux_acces_ens": None, "min_candidats": 20},
             None]
    out = node(c.js, REO_NAMES, "IN.map((b) => reoParts(b))", cases)
    txt = [re.sub(r"<[^>]+>", " ", o["src"]) for o in out]
    if out[0]["v"] != "48,9 %" or "accès estimé : 51,4 %" not in txt[0] or "estim-tag" not in out[0]["src"] \
            or "23 propositions pour 47 candidats hors terminale" not in txt[0] or txt[0].find("publié") > txt[0].find("51,4"):
        bad.append(("the share first, then the labelled estimate", out[0]["v"], txt[0][:200]))
    if out[1]["v"] != "100 %" or "(plafonné à 100 %)" not in txt[1]:
        bad.append(("the cap", txt[1][:160]))
    if out[2]["v"] != "—" or "moins de 20 candidats hors terminale (7)" not in txt[2]:
        bad.append(("few candidates", out[2]))
    if out[3]["v"] != "—":
        bad.append(("incoherent counts printed", out[3]))
    if out[4]["v"] != "0 %" or "estim-tag" in out[4]["src"] or "rare cette année-là" not in txt[4]:
        bad.append(("a published zero", out[4]))
    if out[5]["v"] != "—":
        bad.append(("no block", out[5]))
    # the summary tile and the search card print the same share (one helper)
    at = top(c.js, "accesTile")
    if "reoShare(d.reorientation)" not in at or "acces_estime)}</span>" in at:
        bad.append("L'essentiel's tile does not lead with the share")
    if "reoParts(" not in top(c.js, "carteProfil"):
        bad.append("the search card does not read reoParts")
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ AC5
@check("AC5 lot C: French sources, kit wording, h2, singular, phone width, apprenticeship vœux, loading badge, « tous bacs », Robustesse kept")
def ac5(c: Ctx):
    bad = []
    if re.search(r"fetched by|workflow into data/", c.sources):
        bad.append("the sources register shows a workflow path")
    if c.js.count("Le profil et la liste de l'élève ne sont enregistrés sur aucun serveur.") < 3:
        bad.append("the kit does not say the list is stored on no server")
    if "<h2>Taux d'accès ${yearsSpan()}</h2>${lineLegend(series)}" not in top(c.js, "viewCompare"):
        bad.append("the comparator's chart heading is not a h2")
    if "les ${fmt(paid)} trouvée${" in c.js or '"la seule trouvée est"' not in c.js:
        bad.append("« les 1 trouvée »")
    if not re.search(r"\.projet[^{]*\{[^}]*overflow-wrap:\s*anywhere", c.css):
        bad.append("the project page can widen a phone")
    if "async function upApp(" not in c.js or "upApp(marker)" not in top(c.js, "viewUnePage"):
        bad.append("the one-page list drops the apprenticeship vœux")
    if "!(f.zone === null && typeof ctx.ready === \"function\" && !ctx.ready())" not in top(c.js, "carteCard"):
        bad.append("a search card shows « Autre ou non situé » before its zone arrives")
    if "tous bacs" not in top(c.js, "moyenneCard"):
        bad.append("the admits' share does not say « tous bacs »")
    # owner, 2026-12-18 (reverses 2026-12-14's refusal of D5): Robustesse 2035 is no longer in L'essentiel
    if re.search(r"\brob[A-Z]\w*\(|formationRob", top(c.js, "summaryBand")):
        bad.append("Robustesse is back in L'essentiel")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ AC7
def mutants(c: Ctx):
    js, J = c.js, c.journey

    def m(src, old, new):
        assert src.count(old) >= 1, old
        return src.replace(old, new, 1)
    yield "AC1", "fiche before the own line", {"js": m(js, 'if (line && ligneForte(line) && line.recoupe !== false && (serie === "bg" || line.source === "voie")) return "ligne";',
                                                        'if (fiche && Number.isFinite(fiche.taux)) return "fiche";\n  if (line && ligneForte(line) && line.recoupe !== false && (serie === "bg" || line.source === "voie")) return "ligne";')}
    yield "AC1", "« Autres » row of a bac techno read as the student's", {"js": m(js, '(serie === "bg" || line.source === "voie")', "true")}
    yield "AC1", "a not cross-checked line kept", {"js": m(js, "line && ligneForte(line) && line.recoupe !== false &&", "line && ligneForte(line) &&")}
    yield "AC1", "a weak route total kept", {"js": m(js, "(isNum(bac.n) ? bac.n : bac.confirmes || 0) >= DBL_SEUIL) return \"rapport_bac\";", "true) return \"rapport_bac\";")}
    yield "AC1", "dblParts: official rate as an estimate", {"js": m(js, "kind: \"officiel\", source: \"officiel\", src: '<div class=\"estim\">taux d\\'accès officiel",
                                                                       "kind: \"officiel\", source: \"officiel\", src: '<div class=\"estim\"><span class=\"estim-tag\">estimation</span>taux d\\'accès officiel")}
    yield "AC1", "Mes vœux techno off the chain", {"js": m(js, "function vxVoieFigure(", "function vxVoieFigureOld(")}
    yield "AC2", "rare without classés candidates", {"journey": m(J, 'if (pr and (pr.get("taux") or 0) > 0) or (x["bg_prop_latest"] or 0) > 0:\n                rare_bg = True', 'if True:\n                rare_bg = True')}
    yield "AC2", "rare read as closed again", {"journey": m(J, '{"zone": "indetermine", "uncertain": True} if rare_bg', '{"zone": "non_ouvert", "uncertain": False} if rare_bg')}
    yield "AC2", "« rare » unexplained", {"js": m(js, 'if (L.rare) return f.zone === "indetermine" ? { zone: "indetermine", why: "rare" } : null;', "")}
    yield "AC3", "over from 1 January", {"prevision": m(c.prevision, ">= (int(target), 9)", ">= (int(target), 1)")}
    yield "AC3", "the line shown after the campaign", {"js": m(js, '  if (p && p.passee) return "";', "")}
    yield "AC3", "the card shown after the campaign", {"js": m(js, "  if (p.passee) return `<div class=\"card\"><h2>Prévision", "  if (false) return `<div class=\"card\"><h2>Prévision")}
    yield "AC4", "the estimate leads again", {"js": m(js, "return { v: reoShare(b), src:", "return { v: b.acces_estime != null ? pct1(b.acces_estime) : reoShare(b), src:")}
    yield "AC4", "share not rounded once", {"js": m(js, "pct1(Math.round(1000 * b.propositions / b.candidats) / 10)", "`${100 * b.propositions / b.candidats} %`")}
    yield "AC4", "a share from too few candidates", {"js": m(js, "b.candidats >= (b.min_candidats || 20) &&", "")}
    yield "AC4", "the estimate unlabelled", {"js": m(js, ": estimTag(`accès estimé : ${pct1(b.acces_estime)}", ": String(`accès estimé : ${pct1(b.acces_estime)}")}
    yield "AC5", "workflow path back in the glossary", {"sources": c.sources.replace("(relevé par SupCompass à la source officielle)", "(fetched by the suptracker-aides workflow into data/aides/)", 1)}
    yield "AC5", "Robustesse removed from L'essentiel", {"js": m(js, '${""/* owner, 2026-12-18 (« Lancer le lot N', '${robMetiers(d.robustesse)}${""/* owner, 2026-12-18 (« Lancer le lot N')}
    yield "AC5", "loading badge dropped", {"js": m(js, "!(f.zone === null && typeof ctx.ready === \"function\" && !ctx.ready())", "true")}


@check("AC7 mutation test: every seeded bug is caught by the check it targets")
def ac7(c: Ctx):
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
