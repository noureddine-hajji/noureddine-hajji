"""Red team of the audit 7 round 7 fixes (2026-12-06, score 87.7): what the four testers still read wrong.

    python scripts/redteam_tour7.py [--checks TS1,TS2]

  TS1 the formation continue fee is never « plus bas » (Sarah read « cheaper » for 9 000 € against 175 €): the tile note, the
      year's total and the adult's total say it is written further down the page and often higher, with no amount
  TS2 L'essentiel's uncertain zone never says « peu de données » (Dubois: 810 candidates on the pair line): it points to « Pourquoi
      cette zone ? », where the reason is
  TS3 the small-cohort badge says the students of the bac who finally ENTERED (Yanis: « ont accepté une place » beside « 64 sur 93 »
      still read as a contradiction); its help keeps « ont accepté une place » and that being ranked high is not being admitted
  TS4 « Pourquoi cette zone ? »: when the badge's name is the « incertaine » one, the conclusion says so (Yanis: « Donc « Sécurité
      incertaine » : les deux repères de la sécurité sont atteints » read as nonsense), run on crafted rows
  TS5 a shared list read with zones carries the folded zone legend (Dubois: « Hors-profil » with no key); without zones, none
  TS6 the home's guide card takes the profile bar's OWN reading of the list (same query), never a request of its own, and redraws
      when the bar's answer arrives (Léa: « À lire dans Mes vœux » beside « 1 solide »)
  TS7 mutation test: every seeded bug is caught by the check it targets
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
import nodefile  # noqa: E402

CHECKS = []
STATIC = ROOT / "suptracker" / "static"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, js: str | None = None):
        self.js = js if js is not None else (STATIC / "app.js").read_text()


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def defs(js: str, names) -> str:
    return "\n".join(top(js, n) for n in names)


def node(prog: str, data=None):
    r = nodefile.run(["node", "-e", "const IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog],
                     input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def const(js: str, name: str) -> str | None:
    m = re.search(rf'^const {name} = (["`])(.*?)\1;$', js, re.M)
    return m.group(2) if m else None


# ------------------------------------------------------------------------------------------------------------- TS1 FC fee
@check("TS1 the formation continue fee is never « plus bas »")
def ts1(c: Ctx):
    bad = []
    try:
        pre = "const isNum = (x) => typeof x === 'number' && isFinite(x);\n"
        o = node(pre + defs(c.js, ["FC_RE", "hasFc", "fraisALire", "coutFraisNote"])
                 + "\nprocess.stdout.write(JSON.stringify(coutFraisNote({ montant: 175, lignes: [{ rubrique: 'Formation continue', texte: '9000 €' }] })));")
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    texts = {"tile note": o, "total": const(c.js, "FC_TOTAL"), "adult total": const(c.js, "FC_TOTAL_REO")}
    for k, t in texts.items():
        if not t:
            bad.append((k, "missing"))
            continue
        if "plus bas" in t or "moins cher" in t:
            bad.append((k, "reads as cheaper", t))
        if "plus loin" not in t or "plus élevé" not in t or "formation continue" not in t:
            bad.append((k, "does not say where it is and that it is often higher", t))
        if re.search(r"\d", t):
            bad.append((k, "an amount typed", t))
    return not bad, f"{len(texts)} texts; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------------- TS2 tile note
@check("TS2 L'essentiel's uncertain zone points to its reason")
def ts2(c: Ctx):
    js = c.js
    bad = []
    if "peu de données" in js:
        bad.append("« peu de données » still printed")
    m = re.search(r'else if \(target && (?:target\.uncertain|\(target\.uncertain \|\| presSeuil\(target\) \|\| sautDe\(target\)\)) && fiab\) el\.querySelector\("\.sum-note"\)\.textContent = [`"]([^`"]*)[`"];', js)
    if not m or "Pourquoi cette zone" not in m.group(1) or ("incertaine" not in m.group(1) and "fiabilité" not in m.group(1)):
        bad.append(("note", m and m.group(1)))
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------------- TS3 small cohort
@check("TS3 the small-cohort badge says who entered")
def ts3(c: Ctx):
    bad = []
    try:
        o = node("const SMALL_COHORT = 10;\n" + defs(c.js, ["SMALL_COHORT_TXT", "SMALL_COHORT_HELP", "SMALL_COHORT_COURT"])
                 + "\nprocess.stdout.write(JSON.stringify([SMALL_COHORT_TXT, SMALL_COHORT_HELP, SMALL_COHORT_COURT]));")
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    t, h, k = o
    if "moins de 10" not in t or "entrés" not in t or "ont accepté" in t:
        bad.append(("badge", t))
    if "entrés" not in k or len(k) > len(t):
        bad.append(("short", k))
    if "ont accepté une place" not in h or "entrés" not in h or "ne veut pas dire être admis" not in h:
        bad.append(("help", h))
    return not bad, f"{o}; problems {bad}"


# ------------------------------------------------------------------------------------------------------------- TS4 zone why
ZW_NAMES = ["esc", "fmt", "isNum", "ZONE_NOT_CHANCE", "zwNum", "zonePublie", "ZONE_BAC_NOM", "zonePublieTxt", "ficheTxt", "avantTxt", "FIAB_ZONES", "presSeuil", "sautDe", "fiabiliteOf", "plafondTxt", "TENUE_FAM", "TENUE_TAUX", "tenueOf", "zoneWhyHtml"]
ZW_HARNESS = r"""
const ZONE_RULES = { ambitieux_access: 40, securite_access: 70, large_access: 85, hors_profil_cdf: 0.1, ambitieux_cdf: 0.3, securite_cdf: 0.7, large_cdf_lo: 0.6 };
const ZONES = { securite: { label: "Vœu de sécurité", unc: "Sécurité incertaine" }, cible: { label: "Vœu cible", unc: "Cible incertaine" },
  ambitieux: { label: "Vœu ambitieux", unc: "Ambitieux incertain" }, hors_profil: { label: "Hors-profil" } };
const SMALL_COHORT_TXT = "moins de 10 élèves de votre bac y sont finalement entrés";
const ZW_NO_ZONE = {};
const mentionWho = () => "bacs généraux";
// audit 8 tenth pass: the share's who and the published zero (red teams zone_pourquoi and zone_unique run the real ones)
const lectureOf = (p) => ({ band: null, g: null }); const cartePosition = () => null; const posWide = () => false;
const smallCohortTxt = () => SMALL_COHORT_TXT; const zoneSerie = () => "bg";
let X = null; const zoneWhyData = () => X;
const lastYear = () => 2025;
const out = IN.map((x) => { X = x; return zoneWhyHtml(x.f, {}); });
process.stdout.write(JSON.stringify(out));
"""


@check("TS4 « Pourquoi cette zone ? » says why an uncertain name")
def ts4(c: Ctx):
    base = {"serie": "bg", "taux": 80, "share": 0.8, "bounds": None, "avg": False, "ci": [0.7, 0.9], "src": None}
    # audit 8 ninth pass: the conclusion names the badge as it is printed since 2026-12-16: the category, then « fiabilité : … »
    # (`f` = the formation row fiabiliteOf reads), never the retired « Sécurité incertaine »
    cases = [dict(base, zone="securite", small=True, unc=None, f=dict(zone="securite", small_cohort=True)),   # small cohort: moins solide
             dict(base, zone="securite", small=False, unc="intervalle", alt="cible", ci=[0.5, 0.9], f=dict(zone="securite", uncertain=True, hesite=True)),
             dict(base, zone="securite", small=False, unc=None, f=dict(zone="securite")),          # plain: no « Mais »
             dict(base, zone="cible", taux=60, share=0.5, small=False, unc="intervalle", alt="ambitieux", ci=[0.2, 0.6], f=dict(zone="cible", uncertain=True))]
    try:
        o = node(defs(c.js, ZW_NAMES) + ZW_HARNESS, cases)
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    concl = [re.search(r"<strong>Donc « (.*?) »</strong> : (.*?)</p>", h) for h in o]
    if not all(concl):
        return False, f"no conclusion {[bool(x) for x in concl]}"
    got = [(m.group(1), m.group(2)) for m in concl]
    bad = []
    if got[0][0] != "Vœu de sécurité · fiabilité : moyenne" or "moins solide" not in got[0][1]:
        bad.append(("small cohort", got[0]))
    if got[1][0] != "Vœu de sécurité · fiabilité : faible" or "incertaine" not in got[1][1]:
        bad.append(("interval", got[1]))
    if got[2][0] != "Vœu de sécurité · fiabilité : forte" or "Mais" in got[2][1]:
        bad.append(("plain", got[2]))
    if got[3][0] != "Vœu cible · fiabilité : moyenne" or "incertaine" not in got[3][1]:
        bad.append(("cible", got[3]))
    return not bad, f"{got}; problems {bad}"


# ------------------------------------------------------------------------------------------------------------- TS5 shared list
@check("TS5 a shared list read with zones carries the zone legend")
def ts5(c: Ctx):
    vl = top(c.js, "viewListe")
    # audit 8 tenth pass: the shared list adds its reliability tiers to the legend (tiers(zoneLegend()))
    LEG = '${zoned ? tiers(zoneLegend()) : ""}'
    ok = vl.count(LEG) == 1 and "zoneLegend()" not in vl.replace(LEG, "")
    return ok, f"legend printed only with zones {ok}"


# ------------------------------------------------------------------------------------------------------------- TS6 guide card
TS6_HARNESS = r"""
const profileReady = (r) => !!(r && r.serie);
const isReo = (r) => !!(r && r.statut === "reorientation");
const vxProfile = (r) => r;
const vxQuery = (ids, p) => new URLSearchParams({ ids: ids.join(","), serie: p.serie });
const voeuxLocal = (d) => d;
let profileBar = { key: "", data: null };
const out = IN.map(([raw, ids, key, data]) => { profileBar = { key, data }; return guideBarLecture(raw, ids); });
process.stdout.write(JSON.stringify(out));
"""


@check("TS6 the home's guide card reuses the profile bar's reading")
def ts6(c: Ctx):
    bad = []
    p, lec = {"serie": "bg"}, {"securite_sure": 1}
    k = "ids=1%2C2&serie=bg"
    cases = [[p, ["1", "2"], k, {"lecture": lec}],                         # same query: the bar's reading
             [p, ["1", "2"], "ids=1&serie=bg", {"lecture": lec}],          # another query: none
             [p, ["1", "2"], k, None],                                     # not arrived yet: none
             [{"serie": "bg", "statut": "reorientation"}, ["1", "2"], k, {"lecture": lec}],   # outside terminale: none
             [p, [], k, {"lecture": lec}]]                                 # empty list: none
    try:
        o = node(top(c.js, "guideBarLecture") + TS6_HARNESS, cases)
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    if o != [lec, None, None, None, None]:
        bad.append(("reading", o))
    gc = top(c.js, "guideCard")
    if "guideBarLecture(raw, ids)" not in gc or "api(" in gc or "api(" in top(c.js, "guideBarLecture"):
        bad.append("the card does not take the bar's reading, or asks on its own")
    if "this.data = d; this.render(); guideCardRefresh();" not in c.js:
        bad.append("the card is not redrawn when the bar's answer arrives")
    if 'document.querySelector(".guide-card")' not in top(c.js, "guideCardRefresh"):
        bad.append("the refresh does not target the home card")
    return not bad, f"{o}; problems {bad}"


# ------------------------------------------------------------------------------------------------------------- TS7 mutation test
def _mut(js: str, old: str, new: str) -> str:
    assert js.count(old) >= 1, old
    return js.replace(old, new, 1)


def mutants(js: str):
    yield "TS1", "plus bas back", _mut(js, "souvent plus élevé, indiqué plus loin\"", "plus bas\"")
    yield "TS1", "total cheaper", _mut(js, "(le tarif de formation continue, souvent plus élevé, est indiqué plus loin)", "(formation continue : voir les frais plus bas)")
    yield "TS1", "adult total amount", _mut(js, "(indiqué plus loin, souvent plus élevé)", "(9 000 €, indiqué plus loin, souvent plus élevé)")
    yield "TS2", "peu de données", _mut(js, "fiabilité ${fiab} : la raison est dans « Pourquoi cette zone ? »", "fiabilité ${fiab} : peu de données")
    yield "TS3", "accepted back", _mut(js, "élèves de votre bac y sont finalement entrés`;", "candidats de votre bac ont accepté une place`;")
    yield "TS3", "help loses accepted", _mut(js, "(les admis, qui ont accepté une place)", "(les admis)")
    yield "TS4", "no Mais", _mut(js, ' + (weak ? ` Mais la lecture est ${x.unc ? "incertaine" : "moins solide"} : voir ci-dessous.` : "")', "")
    yield "TS4", "always Mais", _mut(js, "(weak ? ` Mais", "(true ? ` Mais")
    yield "TS5", "legend dropped", _mut(js, '    ${zoned ? tiers(zoneLegend()) : ""}\n', "")
    yield "TS5", "legend always", _mut(js, '${zoned ? tiers(zoneLegend()) : ""}', "${tiers(zoneLegend())}")
    yield "TS6", "card reads nothing", _mut(js, "guideState(raw, ids, guideBarLecture(raw, ids), guideFlags(), guideBarTache(raw, ids))", "guideState(raw, ids, null, guideFlags())")
    yield "TS6", "any query", _mut(js, "if (profileBar.key !== vxQuery(ids, prof).toString() || !profileBar.data", "if (!profileBar.data")
    yield "TS6", "no redraw", _mut(js, "this.data = d; this.render(); guideCardRefresh();", "this.data = d; this.render();")
    yield "TS6", "reo read", _mut(js, "if (!profileReady(raw) || isReo(raw) || !ids.length) return null;\n  const prof = vxProfile(raw);\n  if (profileBar.key",
                                  "if (!profileReady(raw) || !ids.length) return null;\n  const prof = vxProfile(raw);\n  if (profileBar.key")


@check("TS7 mutation test: every seeded bug is caught by the check it targets")
def ts7(c: Ctx):
    missed, n = [], 0
    for target, name, js in mutants(c.js):
        n += 1
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(Ctx(js))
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
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(set(filter(None, a.checks.split(","))) or None)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
