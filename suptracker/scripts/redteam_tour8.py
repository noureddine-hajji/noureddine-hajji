"""Red team of the audit 7 round 8 fixes (2026-12-12, score 87.5): what the four testers still read wrong.

    python scripts/redteam_tour8.py [--checks TU1,TU2]

  TU1 a pair estimate built on fewer than DBL_SEUIL bac général candidates is never printed (Léa read « Vos deux spécialités : 0 % »
      on a DE with ONE bac général candidate, official rate 40 %): dblParts skips it, profileRate too, the route's figure says why
  TU2 a job's other scenario never reads as a contradiction (Sarah: « Très robuste · robuste si la transition écologique
      s'accélère »): a lower robust word or a lower exposed word is introduced by « seulement »; the other cases are unchanged
  TU3 the « absente de la carte » badge carries its reason as a tap-readable « i » (Sarah, on a phone: no hover)
  TU4 a search that asks for apprenticeship (the keyword's option or the filter « en apprentissage ») shows the attached offer's
      « Ajouter à mes vœux en apprentissage » outside the fold (Yanis left with four lycée vœux); otherwise nothing changes
  TU5 beside an « ambitieux » zone, the admits' position says it is a share of the ADMITS (Léa: « Vœu ambitieux » above « 57 % des
      admis avaient une moyenne plus basse que la vôtre »), on the search card and in Mes vœux; no other zone gets it
  TU6 the search's first visit starts from the profile's TOWN when it has one, the académie only without a town (Yanis, Roubaix:
      Valenciennes and Calais came first); the profile texts say the same
  TU7 outside terminale the jury tab opens on what Parcoursup's file holds for an adult's path (Sarah: « tout est écrit pour un élève
      de terminale »), in vouvoiement, no chance, the fiche prevails; in terminale nothing is added
  TU8 a bac techno / pro report line is named by its candidates (« candidats « Management (Mercatique) + … » »), never « ligne »
      (Yanis); the method text under the search's list folds after its first sentence (Léa: 20 lines of method)
  TU10 round 9 (Sarah, Yanis): a sub-wish the list holds with another of its vœu multiple says so on its own row, in both
      situations (the count « N formations, soit M vœux » checked line by line; same key as vxCompte); a sécurité tile with no
      solid one writes « dont 0 solide » in bold, never in small grey type
  TU11 round 9 (Léa): on the search card, a bac général figure that counts every bac général candidate (the fiche's route rate,
      the report's total) is labelled « Votre bac général », never « Vos deux spécialités »; a pair line keeps its label
  TU9 mutation test: every seeded bug is caught by the check it targets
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


PRE = """const esc = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
const isNum = (x) => typeof x === "number" && isFinite(x);
const fmt = (x, d = 0) => Number(x).toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });
const pct1 = (x) => `${fmt(x, 1)} %`;
const estimTag = (d) => `<span class="estim">estimation ${d}</span>`;
const ficheSrc = () => "fiche";
const ligneForte = (x) => !!x && (x.confirmes || 0) >= 20;
"""


# ------------------------------------------------------------------------------------------------------------- TU1 fragile estimate
@check("TU1 a pair estimate on too few bac général candidates is never printed")
def tu1(c: Ctx):
    bad = []
    # owner, 2026-12-13: no estimate from the pair's national ratio; the bac général route figure says its few candidates
    # audit 8 third pass (owner, 2026-12-14, D1): with no published figure for the pair or the bac, the lists print the
    # official rate, said official: no pair estimate, fragile or not, and no route estimate for a bac général
    est = lambda fr: {"doublette": {"taux": 39.9, "source": "doublette", "formation": {"taux": 61.0, "fragile": fr}},  # noqa: E731
                      "route": {"acces": 31.0, "candidats": 5 if fr else 50, "taux": 30.0}, "taux_acces_ens": 57,
                      "rapport": None, "semblable": None, "bg_table": None, "fiche": None, "rapport_bac": None}
    sem = lambda fr: {"doublette": None, "rapport": None, "semblable": {"taux": 12.0, "n_rapports": 4, "fragile": fr},  # noqa: E731
                      "bg_table": None, "fiche": None, "rapport_bac": None, "taux_acces_ens": 57}
    try:
        o = node(PRE + 'const DBL_SEUIL = 20; const zeroPublieTxt = () => "aucune";\n' + top(c.js, "dblParts") + "\nprocess.stdout.write(JSON.stringify(IN.map((v) => { const p = dblParts(v); return p ? p.v + '|' + p.src : null; })));",
                 [est(True), est(False), sem(True), sem(False)])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    if any(not x or not x.startswith("57") or "officiel" not in x or "estim" in x.split("|")[1].replace('class="estim"', "") for x in o):
        bad.append(("an estimate in the lists where the official rate belongs", o))
    pr = top(c.js, "profileRateAn")
    if "estimateSemblable(" in pr or 'source: "officiel" }' not in pr or "estimateDoublette" in c.js:
        bad.append("profileRate prints an estimate where the official rate belongs (L'essentiel and the card would differ)")
    return not bad, f"{o}; problems {bad}"


# ------------------------------------------------------------------------------------------------------------- TU2 scenarios
@check("TU2 a job's other scenario never reads as a contradiction")
def tu2(c: Ctx):
    cases = [("tres_robuste", {"S1": "tres_robuste", "S2": "tres_robuste", "S3": "robuste"}, ["seulement robuste si la transition écologique s'accélère"]),
             ("tres_exposee", {"S1": "tres_exposee", "S2": "tres_exposee", "S3": "plus_exposee"}, ["seulement plus exposé si la transition écologique s'accélère"]),
             ("moyenne", {"S1": "plus_exposee", "S2": "moyenne", "S3": "robuste"}, ["plus exposé si l'IA s'accélère", "robuste si la transition écologique s'accélère"]),
             ("robuste", {"S1": "moyenne", "S2": "robuste", "S3": "tres_robuste"}, ["dans la moyenne si l'IA s'accélère", "très robuste si la transition écologique s'accélère"]),
             ("plus_exposee", {"S1": "tres_exposee", "S2": "plus_exposee", "S3": "plus_exposee"}, ["très exposé si l'IA s'accélère"])]
    try:
        o = node(defs(c.js, ["ECHELLE_M", "ROB_SI", "metierNiveau"])
                 + "\nprocess.stdout.write(JSON.stringify(IN.map(([c, s]) => metierNiveau({ central: c, scenarios: s }).autres)));",
                 [[a, b] for a, b, _ in cases])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    bad = [(cases[i][0], got, cases[i][2]) for i, got in enumerate(o) if got != cases[i][2]]
    return not bad, f"{len(cases) - len(bad)}/{len(cases)} cases; wrong {bad}"


# ------------------------------------------------------------------------------------------------------------- TU3 absent badge
@check("TU3 the « absente de la carte » badge carries a tap-readable reason")
def tu3(c: Ctx):
    try:
        o = node(PRE + defs(c.js, ["tipTxt", "absBadge"]) + """
const absenteText = (s) => `Pas sur la carte ${s} : raison`;
var ABS = { session: "2026", codes: new Set(["12"]) };
process.stdout.write(JSON.stringify([absBadge("12"), absBadge("13")]));""".replace("var ABS", "ABS"))
    except Exception as e:  # noqa: BLE001
        try:
            o = node(PRE + "let ABS = { session: '2026', codes: new Set(['12']) };\nconst absenteText = (s) => `Pas sur la carte ${s} : raison`;\n"
                     + defs(c.js, ["tipTxt", "absBadge"]) + "\nprocess.stdout.write(JSON.stringify([absBadge('12'), absBadge('13')]));")
        except Exception as e2:  # noqa: BLE001
            return False, f"does not run: {str(e)[-200:]} / {str(e2)[-200:]}"
    ok = 'class="tip"' in o[0] and "Pas sur la carte 2026 : raison" in o[0] and "absente de la carte 2026" in o[0] and o[1] == ""
    return ok, f"{o}"


# ------------------------------------------------------------------------------------------------------------- TU4 apprenticeship
TU4_HARNESS = """
const voeuxApp = { MAX: 10, get() { return []; }, has() { return false; } };
const carteUI = { kw: null };
let STORE = {};
const store = { get(k, d) { return k in STORE ? STORE[k] : d; } };
"""


@check("TU4 a search for apprenticeship shows the offer's own button outside the fold")
def tu4(c: Ctx):
    f1 = {"offres_app": [{"cod_aff_form": "777", "etablissement": "CFA Nord"}]}
    f2 = {"offres_app": [{"cod_aff_form": "777", "etablissement": "CFA Nord"}, {"cod_aff_form": "778", "etablissement": "CFA Sud"}]}
    f0 = {"offres_app": []}
    try:
        o = node(PRE + TU4_HARNESS + "const titreCourt = (s) => s;\n" + defs(c.js, ["appNom", "appVoeuLabel", "appVoeuButton", "carteWantsApp", "carteAppTool"]) + """
const out = [];
out.push(carteAppTool(IN.f1));
carteUI.kw = { app: true }; out.push(carteAppTool(IN.f1), carteAppTool(IN.f2), carteAppTool(IN.f0));
carteUI.kw = null; STORE = { carteFiltres2: { app: ["oui"] } }; out.push(carteAppTool(IN.f1));
STORE = { carteFiltres2: { app: ["non"] } }; out.push(carteAppTool(IN.f1));
process.stdout.write(JSON.stringify(out));""", {"f1": f1, "f2": f2, "f0": f0})
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    bad = []
    if o[0] or o[3] or o[5]:
        bad.append("a button without a search for apprenticeship (or without an offer)")
    if 'data-appvoeu="777"' not in o[1] or "CFA Nord" not in o[1] or 'data-appvoeu="777"' not in o[4]:
        bad.append("no button when the search asks for apprenticeship")
    if "2 offres" not in o[2]:
        bad.append("several offers not said")
    if "${carteAppTool(f)}" not in top(c.js, "carteCard"):
        bad.append("the card does not print it")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------------- TU5 ambitious
@check("TU5 the admits' position beside an ambitious zone says it is among the admits")
def tu5(c: Ctx):
    bad = []
    try:
        o = node(PRE + defs(c.js, ["POS_AMB", "posAmb"]) + "\nprocess.stdout.write(JSON.stringify(['ambitieux', 'cible', 'securite', null].map(posAmb)));")
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    if "parmi les admis, pas parmi les candidats" not in o[0] or any(o[1:]):
        bad.append(("note", o))
    if "posAmb(z)" not in top(c.js, "carteDetail"):
        bad.append("the search card's position has no note")
    if c.js.count("posAmb(v.zone)") < 1 or c.js.count("posAmb(f.zone)") < 1:
        bad.append("Mes vœux's position (both views) has no note")
    if re.search(r"chance|probabilit|garanti", c.js[c.js.find("const POS_AMB"):c.js.find("const posAmb")], re.I):
        bad.append("a chance in the note")
    if re.search(r"la plupart des candidats|d'où la zone", o[0] or ""):          # Codex: ambitieux has two causes, never name one
        bad.append("the note names one cause of « ambitieux »")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------------- TU6 town first
@check("TU6 the search starts from the profile's town before its académie")
def tu6(c: Ctx):
    bad = []
    v = top(c.js, "viewCarte")
    i = v.find("if (!procheOu && (proche || (fresh && !share && !fromOldLink && !firstStore)) && !F.lieu && !F.autour) {")
    blk = v[i:i + 1400] if i >= 0 else ""
    a, b = blk.find('carteUI.lieuAuto = "ville"'), blk.find('carteUI.lieuAuto = "academie"')
    first = "const a = carteNear(CARTE_ACADS);\n    if (home && Number.isFinite(home.lat) && Number.isFinite(home.lon)) {"
    if i < 0 or a < 0 or b < 0 or not a < b or first not in blk or "} else if (a && a !== \"Etranger\")" not in blk:
        bad.append("the town is not tried first (or the académie is not the fallback)")
    if "à votre première visite, la recherche part de votre ville." not in c.js or "sans ville indiquée, la recherche part de votre académie" not in c.js:
        bad.append("the profile texts do not say the order")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------------- TU7 adult jury
@check("TU7 outside terminale the jury tab opens on an adult's note")
def tu7(c: Ctx):
    bad = []
    m = re.search(r"^const JURY_REO = `(.*?)`;$", c.js, re.M)
    if not m:
        return False, "no JURY_REO"
    t = m.group(1)
    if "projet de formation motivé" not in t or "fait foi" not in t or "contactez" not in t:
        bad.append("the note misses the file, the fiche or the contact")
    if re.search(r"\b(tu|ton|ta|tes|toi)\b|chance|garanti|probabilit", t, re.I):
        bad.append("tutoiement or a chance in the note")
    if 'const juryHtml = grHtml + crHtml + repHtml ? (isReo(store.get("profile", null)) ? JURY_REO : "") + grHtml + crHtml + repHtml : "";' not in c.js \
            or '["jury", "Ce que regarde le jury", juryHtml, ANS.jury]' not in c.js:
        bad.append("the tab does not open on it outside terminale only")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------------- TU8 words
@check("TU8 a bac techno / pro line is named by its candidates; the search's method text folds")
def tu8(c: Ctx):
    bad = []
    for fn in ("carteProfil", "voieFigure"):
        if "ligne «" in top(c.js, fn):
            bad.append(f"{fn} says « ligne »")
    pr = top(c.js, "profileRateAn")
    if "votre bac, ligne" in pr or "votre bac, candidats « ${rpRowLabel(v, serie)} »" not in pr:
        bad.append("profileRate's bac line")
    if "rapport public ${esc(rp.session)}, ligne « ${esc(rpLabel(mineV.libelle))}" in c.js:
        bad.append("« Selon votre bac » says « ligne »")
    v = top(c.js, "viewCarte")
    # lot N part 2: the order sentence is carteOrdreTxt's (« Trier par »), still the first line, before the folded method
    i, j = v.find('id="cs-ordre">${carteOrdreTxt('), v.find('<details class="cs-lire small muted"><summary>Comment lire ces chiffres</summary>')
    k = v.find("Taux d'accès : officiel (Parcoursup).")
    if not (0 <= i < j < k):
        bad.append("the method text is not folded after its first sentence")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------------- TU9 mutation test
# -------------------------------------------------------------------------------------------- TU10 sub-wish rows, no solid safety
@check("TU10 a sub-wish row says its vœu multiple; a tile with no solid safety says so in bold")
def tu10(c: Ctx):
    bad = []
    g = {"nom": "Regroupement <IFSI>", "formation": "D.E Infirmier", "session": 2026, "n_formations": 14}
    lst = [{"cod_aff_form": "1", "voeu_multiple": g}, {"cod_aff_form": "2", "voeu_multiple": None},
           {"cod_aff_form": "3", "voeu_multiple": dict(g)}, {"cod_aff_form": "4", "voeu_multiple": dict(g, session=2025)}]
    try:
        o = node(PRE + defs(c.js, ["vmKey", "vmRowTag", "vxCompte"]) + """
process.stdout.write(JSON.stringify({tags: IN.map((v) => vmRowTag(v, IN)), n: vxCompte(IN),
  three: vmRowTag(IN[0], IN.concat([{cod_aff_form: "5", voeu_multiple: IN[0].voeu_multiple}]))}));""", lst)
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    t = o["tags"]
    if not (t[0] and t[2]) or t[1] or t[3]:
        bad.append(("rows", t))
    if "&lt;IFSI&gt;" not in t[0] or "<IFSI>" in t[0]:
        bad.append("name not escaped")
    if "l'autre formation" not in t[0] or "les 2 autres formations" not in o["three"] or "un seul vœu" not in t[0]:
        bad.append(("wording", t[0], o["three"]))
    if o["n"] != 3:
        bad.append(("count", o["n"]))
    if c.js.count("${name}${vmRowTag(v, d.voeux)}</td>") != 2:
        bad.append("not on both lists' rows")
    try:
        z = node(PRE + "const zonePillHtml = (k) => k;\n" + defs(c.js, ["zoneTiles"]) + """
process.stdout.write(JSON.stringify([zoneTiles({securite: 1}, 0, 0, "vœu", 0), zoneTiles({securite: 2}, 0, 0, "vœu", 1),
  zoneTiles({securite: 0, cible: 1}, 0, 0, "vœu", 0)]));""")
    except Exception as e:  # noqa: BLE001
        return False, f"tiles do not run: {str(e)[-300:]}"
    if '<strong class="vx-nosolid">' not in z[0] or "dont 0 solide" not in z[0]:
        bad.append(("no solid not bold", z[0][:300]))
    if "vx-nosolid" in z[1] or "dont 1 solide" not in z[1] or "vx-nosolid" in z[2]:
        bad.append(("other tiles", z[1][:200], z[2][:200]))
    css = (STATIC / "style.css").read_text()
    if not re.search(r"\.vx-nosolid\s*\{[^}]*font-weight:\s*700", css):
        bad.append("the bold note has no style")
    return not bad, f"problems {bad}"


# ----------------------------------------------------------------------------------------- TU11 the card names who is counted
@check("TU11 a figure for every bac général candidate is not labelled « Vos deux spécialités »")
def tu11(c: Ctx):
    body = top(c.js, "carteProfil")
    i = body.find("const d = dblParts({ ...ch")
    seg = body[i:i + 600] if i >= 0 else ""
    bad = []
    if '["fiche", "rapport_bac"].includes(d.source) ? "Votre bac général" : d.titre || k' not in seg or 'd.source === "officiel" ? d.tete || "Taux d\'accès officiel"' not in seg:
        bad.append("the fiche / report total keeps the pair's label")
    if 'k = bg ? "Vos deux spécialités" : "Votre bac"' not in body:
        bad.append("the pair's label is gone")
    src = top(c.js, "dblParts")
    if 'source: "fiche"' not in src or 'source: "rapport_bac"' not in src or 'source: "officiel"' not in src:
        bad.append("dblParts no longer names its sources")
    return not bad, f"problems {bad}"


def _mut(js: str, old: str, new: str) -> str:
    assert js.count(old) >= 1, old
    return js.replace(old, new, 1)


def mutants(js: str):
    yield "TU1", "a pair estimate back in the lists", _mut(js, "  const off = v.taux_acces_ens, L = v.rapport, B = v.rapport_bac;", "  const off = v.taux_acces_ens, L = v.rapport, B = v.rapport_bac;\n  if (v.semblable) return { v: pct1(v.semblable.taux), kind: \"estimation\", src: estimTag(\"x\", true) };")
    yield "TU1", "profileRate: the route estimate for a bac général", _mut(js, '    return isNum(off) ? { kind: "publie", taux: off, what: "tous les candidats", source: "officiel" }', "    return isNum(off) ? estimate()")
    yield "TU2", "no seulement", _mut(js, '${odd ? "seulement " : ""}', "")
    yield "TU2", "always seulement", _mut(js, '${odd ? "seulement " : ""}', "seulement ")
    yield "TU3", "no tip", _mut(js, "vérifiez qu'elle existe toujours</span>${tipTxt(absenteText(ABS.session))}`", "vérifiez qu'elle existe toujours</span>`")
    yield "TU4", "never", _mut(js, "if (!o.length || !carteWantsApp()) return \"\";", "return \"\";")
    yield "TU4", "always", _mut(js, "if (!o.length || !carteWantsApp()) return \"\";", "if (!o.length) return \"\";")
    yield "TU4", "not printed", _mut(js, "${carteAppTool(f)}`}", "`}")
    yield "TU5", "every zone", _mut(js, '(zone === "ambitieux" ? `<div', '(zone ? `<div')
    yield "TU5", "card dropped", _mut(js, '${posAmb(z)}', "")
    yield "TU5", "one cause named", _mut(js, 'const POS_AMB = "parmi les admis, pas parmi les candidats";', 'const POS_AMB = "parmi les admis, pas parmi les candidats : la plupart des candidats ne sont pas classés assez haut, d\'où la zone « ambitieux »";')
    yield "TU6", "académie first", _mut(js, "    if (home && Number.isFinite(home.lat) && Number.isFinite(home.lon)) {\n      F.lieuTxt = `Ma ville",
                                        "    if (false) {\n      F.lieuTxt = `Ma ville")
    yield "TU7", "for everyone", _mut(js, '(isReo(store.get("profile", null)) ? JURY_REO : "") + grHtml', "JURY_REO + grHtml")
    yield "TU7", "a promise", _mut(js, "contactez-la directement.</p></div>`;", "contactez-la directement : vos chances sont réelles.</p></div>`;")
    yield "TU8", "ligne back", _mut(js, "`candidats « ${esc(rpRowLabel(pv, ctx.serie))} »`", "`ligne « ${esc(rpRowLabel(pv, ctx.serie))} »`")
    yield "TU10", "rows dropped", js.replace("${name}${vmRowTag(v, d.voeux)}</td>", "${name}</td>")
    yield "TU10", "lone member tagged", _mut(js, "  if (n < 2) return \"\";\n", "")
    yield "TU10", "name unescaped", _mut(js, "Sous-vœu de «&nbsp;${esc(v.voeu_multiple.nom)}", "Sous-vœu de «&nbsp;${v.voeu_multiple.nom}")
    yield "TU10", "grey again", _mut(js, '(sure === 0 ? `, <strong class="vx-nosolid">dont 0 solide</strong>` : ', "(false ? '' : ")
    yield "TU11", "pair label everywhere", _mut(js, '["fiche", "rapport_bac"].includes(d.source) ? "Votre bac général" : d.titre || k', "k")
    yield "TU11", "fiche only", _mut(js, '["fiche", "rapport_bac"].includes(d.source) ? "Votre bac général" : d.titre || k', '["fiche"].includes(d.source) ? "Votre bac général" : d.titre || k')
    yield "TU8", "method unfolded", _mut(js, '<details class="cs-lire small muted"><summary>Comment lire ces chiffres</summary><p>', "")


@check("TU9 mutation test: every seeded bug is caught by the check it targets")
def tu9(c: Ctx):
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
