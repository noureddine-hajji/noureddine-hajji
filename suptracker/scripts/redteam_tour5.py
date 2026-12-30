"""Red team of the audit 7 round 5 fixes (2026-12-04, score 87.6): what the four testers still found contradictory or hard to read.

    python scripts/redteam_tour5.py [--db PATH] [--checks RT1,RT2]

  RT1 L'essentiel's zone tile draws the zone the search card and Mes vœux draw: an uncertain sécurité, or one read on fewer than
      SMALL_COHORT admits of the student's bac, is « Sécurité incertaine », never a plain « de sécurité » (Yanis)
  RT2 Mes vœux prints a figure once per vœu: the zone's note names the « Vos deux spécialités » figure of the row when it is that very
      figure (same rate, same session), and prints its own rate otherwise; stacked explanations read left-aligned (Léa)
  RT3 « Selon votre bac » folds the bac général pairs for a bac techno or pro student, said in its summary, never removed (Yanis)
  RT4 the apprenticeship comparison says what its count is (« Établissements qui publient ce taux »), head and cell label (Yanis)
  RT5 no page calls the audience measure « anonyme »: it says the pseudonym that changes every day (Dubois; the privacy page's own
      wording)
  RT6 the cost card: a fiche whose CVEC amount differs from the official one is said, with the official amount and whether the total
      counts it; the word-then-amount reading first, amounts outside 50-200 € never read as the CVEC; the fee tile names the
      formation continue tariff the fiche also prints (Sarah)
  RT7 a town the keyword names (« BUT informatique Nantes ») orders the list by distance to it, after the typed words, only when no
      place is typed, a town only (never an académie or a département), nothing filtered (Dubois)
  RT8 no car duration under TR_VILLE_KM km of road (the 90-110 km/h hypothesis does not hold in town; never another speed) (Léa)
  RT9 the access tile's folded sentence opens on « Pas vos chances d'admission » on a phone; the map legend outside terminale says
      why there is no zone (Yanis, Sarah)
  RT10 mutation test: every seeded bug is caught by the check it targets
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
    def __init__(self, db: Path, real: bool = False, js: str | None = None, css: str | None = None, html: str | None = None):
        self.db, self.real = db, real
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.css = css if css is not None else (STATIC / "style.css").read_text()
        self.html = html if html is not None else (STATIC / "index.html").read_text()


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



# ------------------------------------------------------------------------------------------------------------- RT1 zone tile
FAKE_DOC = """
const els = {}; const mk = () => ({ textContent: "", innerHTML: "", title: "" });
const el = { v: mk(), n: mk(), title: "", dataset: {}, querySelector: (s) => (s === ".sum-value" ? el.v : el.n) };
const document = { getElementById: () => el };
const ZONES = { securite: {}, cible: {}, ambitieux: {} };
const zonePillHtml = (z, u, l) => JSON.stringify([z, !!u, !!l]);
const SMALL_COHORT_TXT = "moins de 10"; const SMALL_COHORT_HELP = "aide";
const smallCohortTxt = () => SMALL_COHORT_TXT;   // audit 8 tenth pass: the published zero, red team zone_unique ZU5
const fillPosHalf = () => {};
const ouvertSiSecteur = () => false, zoneEstimee = () => false;   // 2026-12-26: the « Accès très ouvert » lines, red team ouvert
const fiabiliteOf = () => null; const presSeuil = () => false, sautDe = () => false;   // audit 8 pass 8: the reliability chip, red team fiabilite FB3   // option A (2026-12-13): L'essentiel's second bubble, red team bulles BB3
"""


@check("RT1 L'essentiel's zone tile draws an uncertain sécurité as uncertain")
def rt1(c: Ctx):
    try:
        o = node(FAKE_DOC + top(c.js, "READ_ZONES") + "\n" + top(c.js, "zonePublie") + "\n" + top(c.js, "fillZoneTile") + "\nprocess.stdout.write(JSON.stringify(IN.map((t) => { fillZoneTile(t); return JSON.parse(el.v.innerHTML); })));",
                 [{"zone": "securite", "uncertain": True}, {"zone": "securite", "small_cohort": True},
                  {"zone": "securite", "large": True}, {"zone": "cible", "uncertain": True}, {"zone": "cible", "small_cohort": True}])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    want = [["securite", True, False], ["securite", True, False], ["securite", False, True], ["cible", True, False], ["cible", False, False]]
    bad = [] if o == want else [("pills", o)]
    # the badge of the other pages reads the same rule
    zb = top(c.js, "zoneBadgeOf")
    if '!!(f && f.uncertain) || (small && f.zone === "securite")' not in zb:
        bad.append("zoneBadgeOf's rule changed: re-derive RT1")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RT2 one figure
@check("RT2 Mes vœux prints the pair figure once per vœu")
def rt2(c: Ctx):
    bad = []
    pre = "const isNum = (x) => typeof x === 'number' && isFinite(x); const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');\nconst pct1 = (x) => `${x} %`;\n"
    try:
        o = node(pre + "\n".join(top(c.js, n) for n in ("zonePublie", "ZONE_BAC_NOM", "zonePublieTxt", "ficheTxt", "avantTxt", "zoneOffNote", "zoneAxisNote")) + "\nprocess.stdout.write(JSON.stringify(IN.map(([f, b]) => zoneAxisNote(f, b))));",
                 [[{"taux_zone_source": {"taux": 67.99569, "session": 2025, "source": "paire", "confirmes": 1856, "en_position": 1262}},
                   {"taux": 68.0, "session": 2025, "confirmes": 1856, "en_position": 1262}],
                  [{"taux_zone_source": {"taux": 67.99569, "session": 2025, "source": "paire", "confirmes": 1856, "en_position": 1262}},
                   {"taux": 61.0, "session": 2025, "confirmes": 1856, "en_position": 1132}],
                  [{"taux_zone_source": {"taux": 67.99569, "session": 2025, "source": "paire", "confirmes": 1856, "en_position": 1262}},
                   {"taux": 68.0, "session": 2024, "confirmes": 1856, "en_position": 1262}],
                  [{"taux_zone_source": {"taux": 68.0, "session": 2025, "source": "autres", "confirmes": 50, "en_position": 34}}, None],
                  [{}, {"taux": 68.0, "session": 2025, "confirmes": 1856, "en_position": 1262}]])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    if "%" in o[0] or "« Vos deux spécialités » de ce vœu" not in o[0]:
        bad.append(("same figure printed twice", o[0]))
    if "67.99569 %" not in o[1] or "67.99569 %" not in o[2] or "68 %" not in o[3] or "Autres paires" not in o[3]:
        bad.append(("another figure: own rate needed", o[1:4]))
    if o[4] != "":
        bad.append(("no source, a note", o[4]))
    vv = top(c.js, "viewVoeux")
    if 'zoneAxisNote(v, serie === "bg" ? v.rapport : null, false, true)' not in vv:
        bad.append("Mes vœux does not pass the row's figure")
    if not re.search(r"table\.stack td\[data-label\] \.estim, table\.stack td\[data-label\] \.zaxis \{ clear: both; text-align: left; \}", c.css):
        bad.append("stacked explanations not left-aligned")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RT3 techno fold
@check("RT3 the bac général pairs fold for a bac techno or pro student")
def rt3(c: Ctx):
    bad = []
    dc = top(c.js, "doubletteCard")
    m = re.search(r': myVoie === "bt" \|\| myVoie === "bp"\s*//[^\n]*\n\s*\? `<details class="more-card dbl-bg-fold"><summary>([^<]+)</summary>\s*<h3>Par paire de spécialités \(bac général\)</h3>\$\{semEst \? estFold\(semBlock\) : semBlock\}\$\{dbl\}</details>`', dc)
    if not m:
        bad.append("no fold for bt / bp")
    elif "bac général" not in m.group(1) or "pour comparer" not in m.group(1):
        bad.append(("summary", m.group(1)))
    if dc.count("${semEst ? estFold(semBlock) : semBlock}${dbl}") != 3:
        bad.append("a branch lost the pairs (never removed)")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RT4 label
@check("RT4 the apprenticeship comparison names its count")
def rt4(c: Ctx):
    a = top(c.js, "apprentiInsertionCard")
    bad = []
    if '<th class="num">Établissements qui publient ce taux</th>' not in a:
        bad.append("head")
    if 'data-label="Établissements qui publient ce taux">${fmt(v.n_emploi)} sur ${fmt(v.n_etab)}' not in a:
        bad.append("cell label")
    if 'data-label="Établissements">' in c.js:
        bad.append("a bare « Établissements » label")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RT5 anonyme
@check("RT5 the audience measure is never called anonymous")
def rt5(c: Ctx):
    bad = []
    html = c.html
    api = apitext.API.read_text()
    for name, t in (("index.html", html), ("app.js", c.js), ("api.py", api)):
        if re.search(r"audience anonyme", t, re.I):
            bad.append(f"{name}: « audience anonyme »")
    if "par un pseudonyme qui change chaque jour" not in html:
        bad.append("footer: the pseudonym unsaid")
    if "pseudonyme qui change chaque jour" not in c.js or "pseudonyme qui change chaque jour" not in api:
        bad.append("Mes vœux: the pseudonym unsaid")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RT6 CVEC, FC tile
CVEC_CASES = [
    ("175 € (Droits de scolarité) + 103 € (CVEC) (Montant pour 2025/2026)", "103", True),
    ("Frais de scolarité 178€ CVEC 105€ Tarifs étudiants", None, True),
    ("Frais de scolarité 178€ CVEC 103€", "103", False),
    ("frais d'inscription 175€ ; CVEC : 91 € (Montant pour 2025/2026)", "91", True),
    ("601 € + 92 € Contribution vie étudiante et de campus (Montant pour 2025/2026)", "92", True),
    ("178 € de frais d'inscription + 105 € de CVEC (montants 2024-2025)", None, True),
    ("792 € CVEC (remboursé)", None, True),
    ("6033 euros + montant de la CVEC (Montant pour 2025/2026)", None, True),
    ("Droits : 175 €", None, True),
]


@check("RT6 the cost card says a fiche's other CVEC amount and the formation continue tariff")
def rt6(c: Ctx):
    bad = []
    pre = ("const isNum = (x) => typeof x === 'number' && isFinite(x); const fmt = (x) => String(x);\n"
           "const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');\n")
    prog = pre + defs(c.js, ["euros", "CVEC_AMT_RE", "cvecFicheNote", "FC_RE", "hasFc", "fraisALire", "coutFraisNote"]) + """
const cv = { montant: 105, annee: "2026-2027" };
process.stdout.write(JSON.stringify({
  notes: IN.cases.map(([t, , tot]) => cvecFicheNote({ lignes: [{ rubrique: "Frais", texte: t }] }, cv, tot ? { cvec: true } : null)),
  esc: cvecFicheNote({ lignes: [{ rubrique: "x", texte: "<b>103 € (CVEC)" }] }, cv, null),
  fc: coutFraisNote({ montant: 175, lignes: [{ rubrique: "Formation continue", texte: "9000" }] }),
  plain: coutFraisNote({ montant: 175, lignes: [{ rubrique: "Formation initiale", texte: "175 €" }] }) }));"""
    try:
        o = node(prog, {"cases": CVEC_CASES})
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    for (t, want, tot), got in zip(CVEC_CASES, o["notes"]):
        if want is None and got:
            bad.append((t[:40], got))
        elif want is not None and (f"La fiche écrit {want} € pour la CVEC" not in got or "105 €" not in got
                                   or ("celui que compte le total" in got) != tot):
            bad.append((t[:40], got))
    if "<b>" in o["esc"]:
        bad.append("unescaped")
    if "formation continue" not in o["fc"] or "formation initiale" not in o["fc"] or "formation continue" in o["plain"]:
        bad.append(("fee tile", o["fc"], o["plain"]))
    if "${cvecFicheNote(fr, v.cvec, an)}" not in top(c.js, "coutCard"):
        bad.append("the cost card does not print the note")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RT7 town in the keyword
@check("RT7 a town the keyword names orders the list by distance to it")
def rt7(c: Ctx):
    bad = []
    vc = top(c.js, "viewCarte")
    if 'const kwTown = (k) => (k && !F.autour ? k.interp.filter((i) => i.type === "lieu").map((i) => carteLieu(lieux, i.value)).find((L) => L && L.t === "ville") || null : null);' not in vc:
        bad.append("kwTown: a typed-place guard, lieu interpretations, towns only")
    if "const kt = kwTown(kw), kdist = (f) => (kt && f.lat != null ? carteKm(kt, f) : 1e9);" not in vc:
        bad.append("kdist")
    m = re.search(r"\.sort\(\(a, b\) => carteApres\(a, kw\) - carteApres\(b, kw\) \|\| (?:\(kw \? 0 : absLast\(a\) - absLast\(b\)\) \|\| )?(?:\(F\.q \|\| F\.autour \? 0 : \(a\.statut === \x22prive\x22\) - \(b\.statut === \x22prive\x22\)\)\s*\|\| )?\(kw \? \(kw\.mots[^\n]*\n(?:\s*\|\| \(myAcad \? \(b\.academie === myAcad\) - \(a\.academie === myAcad\) : 0\)\n)?(?:\s*\|\| \(kw \? kwFit\(b, typed\) - kwFit\(a, typed\) : 0\)\n)?\s*\|\| \(F\.autour \? \(a\.dist \?\? 1e9\) - \(b\.dist \?\? 1e9\) : kt \? kdist\(a\) - kdist\(b\) : 0\)\n\s*\|\| \(kw \? \(kw\.rank", vc)
    if not m:
        bad.append("the sort: words, then the typed place or the keyword's town, then the engine")
    if "kwChips(kw, F.autour || kt)" not in vc:
        bad.append("the order is not said")
    if re.search(r"kt[^\n]*\.filter\(", vc.split("const kt = kwTown(kw)")[1].split("\n")[0] if "const kt = kwTown(kw)" in vc else ""):
        bad.append("the keyword's town filters")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RT8 car in town
@check("RT8 no car duration under TR_VILLE_KM km of road")
def rt8(c: Ctx):
    bad = []
    if not re.search(r"^const TR_VILLE_KM = 20;$", c.js, re.M):
        bad.append("TR_VILLE_KM")
    if 'car.road[1] < TR_VILLE_KM ? "selon la circulation (trajet court, pas de durée estimée)" : trRange(trHours(car.minutes[0]), trHours(car.minutes[1]))' not in c.js:
        bad.append("the duration cell")
    if re.search(r"vitesse_kmh_ville|30 km/h|50 km/h", c.js):
        bad.append("another speed invented")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RT9 words in sight
@check("RT9 « pas vos chances » in sight on a phone; the map legend outside terminale")
def rt9(c: Ctx):
    bad = []
    at = top(c.js, "accesTile")
    m = re.search(r'<details class="sum-why"><summary class="small">([^<]+)</summary>', at)
    if not m or not m.group(1).startswith("Pas vos chances d"):
        bad.append(("summary", m and m.group(1)))
    vc = top(c.js, "viewCarte")
    if '${isReo(store.get("profile", null)) ? "Formation (pas de zone hors terminale)" : "Formation (sans profil, pas de zone)"}' not in vc:
        bad.append("legend")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RT10 mutation test
def _mut(s: str, old: str, new: str) -> str:
    assert s.count(old) >= 1, old
    return s.replace(old, new, 1)


def mutants(js: str, css: str, html: str):
    yield "RT1", "the tile's plain pill", dict(js=_mut(js, "zonePillHtml(target.zone, weak, target.large && !weak, fiab)", "zonePillHtml(target.zone, false, target.large && !weak, fiab)"))
    yield "RT1", "small cohort not weak", dict(js=_mut(js, "weak = !!(target && target.uncertain) || (small && target.zone === \"securite\");", "weak = !!(target && target.uncertain);"))
    yield "RT2", "the figure twice", dict(js=_mut(js, 'zoneAxisNote(v, serie === "bg" ? v.rapport : null, false, true)', "zoneAxisNote(v)"))
    yield "RT2", "another session hidden", dict(js=_mut(js, " && String(beside.session) === String(s.session))", ")"))
    yield "RT2", "other counts hidden", dict(js=_mut(js, " && beside.en_position === s.en_position", ""))
    yield "RT2", "explanations ragged", dict(css=_mut(css, "table.stack td[data-label] .estim, table.stack td[data-label] .zaxis { clear: both; text-align: left; }", ""))
    yield "RT3", "pairs open for techno", dict(js=_mut(js, '    : myVoie === "bt" || myVoie === "bp"\n', '    : false\n'))
    yield "RT3", "pairs removed for techno", dict(js=_mut(js, '<h3>Par paire de spécialités (bac général)</h3>${semEst ? estFold(semBlock) : semBlock}${dbl}</details>`\n    : `', '</details>`\n    : `'))
    yield "RT4", "bare label", dict(js=_mut(js, 'data-label="Établissements qui publient ce taux">', 'data-label="Établissements">'))
    yield "RT5", "footer anonyme", dict(html=_mut(html, "Mesure d'audience sans cookie, par un pseudonyme qui change chaque jour", "Mesure d'audience anonyme, sans cookie"))
    yield "RT5", "Mes vœux anonyme", dict(js=_mut(js, "(mesure d'audience par un pseudonyme qui change chaque jour, sans cookie,", "(mesure d'audience anonyme,"))
    yield "RT6", "amount-first reading", dict(js=_mut(js, "const CVEC_AMT_RE = [/(?:CVEC", "const CVEC_AMT_RE = [/(?:CVECX"))
    yield "RT6", "any amount", dict(js=_mut(js, "if (n >= 50 && n <= 200 && n !== cvec.montant)", "if (n !== cvec.montant)"))
    yield "RT6", "total always said", dict(js=_mut(js, '${an && an.cvec ? ", celui que compte le total" : ""}', ', celui que compte le total'))
    yield "RT6", "FC tile silent", dict(js=_mut(js, 'return hasFc(fr) ? (bref ? "selon la fiche Parcoursup, tarif', 'return false ? "selon la fiche Parcoursup, tarif'))
    yield "RT7", "département as a town", dict(js=_mut(js, '.find((L) => L && L.t === "ville")', ".find((L) => L && L.lat != null || L)"))
    yield "RT7", "keyword town over the typed place", dict(js=_mut(js, "(k && !F.autour ? k.interp", "(k ? k.interp"))
    yield "RT7", "town before the words", dict(js=_mut(js, ": kt ? kdist(a) - kdist(b) : 0)", ": 0)"))
    yield "RT8", "minutes in town", dict(js=_mut(js, 'car.road[1] < TR_VILLE_KM ? "selon la circulation (trajet court, pas de durée estimée)" : ', ""))
    yield "RT9", "summary without the words", dict(js=_mut(js, "<summary class=\"small\">Pas vos chances d’admission : que veulent dire ces deux chiffres ?</summary>", "<summary class=\"small\">Que veulent dire ces deux chiffres ?</summary>"))
    yield "RT9", "legend sans profil", dict(js=_mut(js, '${isReo(store.get("profile", null)) ? "Formation (pas de zone hors terminale)" : "Formation (sans profil, pas de zone)"}', "Formation (sans profil, pas de zone)"))


@check("RT10 mutation test")
def rt10(c: Ctx):
    missed, n = [], 0
    for target, name, kw in mutants(c.js, c.css, c.html):
        n += 1
        m = Ctx(c.db, False, js=kw.get("js", c.js), css=kw.get("css", c.css), html=kw.get("html", c.html))
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(m)
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real)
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
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
