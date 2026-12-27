"""Red team of the audit 7 round 4 fixes (2026-12-04, score 87.8): what the four testers still found contradictory or hard to read.

    python scripts/redteam_tour4.py [--db PATH] [--real] [--checks RQ1,RQ2]

  RQ1 « Compléter ma liste » prints the figure Mes vœux prints for the same formation: completerLocal keeps the average's position
      (position_moyenne), the column is « Admis sous votre moyenne » / « Admis avec votre mention ou moins » (Mes vœux's own heads),
      the cell is cartePosFigure over vxPos (never the old bounds-only line beside it), with its data-label
  RQ2 the small-cohort badge says what an admit is (« y sont finalement entrés », round 7; « ont accepté une place » in its help), so « classés assez haut » beside it no longer reads as
      a contradiction; never « moins de 10 admis » bare
  RQ3 Mes vœux names each formation once: two formations of the same establishment get their mention / town (vxNoms; a code only if
      still equal), in the list rows of both situations and in « Avant de confirmer »; a formation absent from the map says WHY it may
      be (ABSENTE_POURQUOI, singular and plural) and an absent formation whose older fiche names a vœu multiple of the list is said
      to count apart, never merged by hand
  RQ4 the specialties' lift says what it compares with (« fois leur part toutes filières confondues », « Par rapport à toutes les
      filières »), never « fois la moyenne »
  RQ5 the profile form invents nothing: no default specialty or mention, both specialty lists start on « Choisissez » (required), a
      draft is never saved with Maths + SES it did not pick, the deduced mention sits right after the average's sentence (no stray
      line after a fold), and the sticky save bar leaves the flow while a text field is typed in
  RQ6 the insertion tables (masters, BUT) are stacked: every cell carries its column's name, the reliability letters are explained in
      words under the table
  RQ7 the apprentice pay summary QUOTES one amount (the 18-20 cell of the first year, as printed, escaped), never a computed one; no
      amount when the cell is not one line naming euros
  RQ8 the year's total of a student outside terminale quotes the fiche's formation continue fee line (verbatim, escaped, cut at 140
      characters), adds it to no total, and stays silent when the fiche prints none
  RQ9 mutation test: every seeded bug is caught by the check it targets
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
    def __init__(self, db: Path, real: bool = False, js: str | None = None, css: str | None = None):
        self.db, self.real = db, real
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.css = css if css is not None else (STATIC / "style.css").read_text()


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


# ------------------------------------------------------------------------------------------------------------- RQ1 Compléter
HEADS = ('"Admis sous votre moyenne"', '"Admis avec votre mention ou moins"')


@check("RQ1 Compléter prints Mes vœux's position figure")
def rq1(c: Ctx):
    bad = []
    cl = top(c.js, "completerLocal")
    if "position_moyenne: c._pm" not in cl:
        bad.append("completerLocal drops the average's position")
    lc = top(c.js, "loadCompleter")
    m = re.search(r"const posHead = local \? (\"[^\"]*\") : (\"[^\"]*\")", lc)
    if not m or (m.group(1), m.group(2)) != HEADS:
        bad.append(("Compléter's heads", m and m.groups()))
    vv = top(c.js, "viewVoeux")
    mv = re.search(r"const posHead = avg \? (\"[^\"]*\") : (\"[^\"]*\")", vv)
    if not mv or (m and mv.groups() != m.groups()):
        bad.append(("Mes vœux's heads differ", mv and mv.groups()))
    if '<td class="num" data-label="${posHead}">${cartePosFigure(vxPos(f, local), true, serie)}${vxPos(f, local) ? posAmb(f.zone) : ""}</td>' not in lc:
        bad.append("the cell is not cartePosFigure over vxPos with its label")
    if '<th class="num">${posHead}</th>' not in lc:
        bad.append("the column head is not posHead")
    if "f.bounds ?" in lc:
        bad.append("the old bounds-only line is back")
    # the two paths give the same figure Mes vœux gives (vxPos: the average's range, else the series bounds, else the share)
    try:
        o = node("const isNum = (x) => typeof x === 'number' && isFinite(x);\n" + defs(c.js, ["vxPos"])
                 + "\nprocess.stdout.write(JSON.stringify(IN.map(([v, a]) => vxPos(v, a))));",
                 [[{"position_moyenne": {"normale": 0.62, "uniforme": 0.55}, "bounds": [0.1, 0.2]}, True],
                  [{"bounds": [0.1, 0.2]}, False], [{"position": 0.4}, False], [{"bounds": [0.1, 0.2]}, True]])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    # audit 8 (second pass): vxPos also says whose admits it counts (serie) and, with an average, how many (n)
    if {k: o[0].get(k) for k in ("lo", "hi", "moyenne")} != {"lo": 0.55, "hi": 0.62, "moyenne": True} or o[1]["lo"] != 0.1 or o[2]["lo"] != 0.4 or o[3] is not None:
        bad.append(("vxPos", o))
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RQ2 small cohort
@check("RQ2 the small-cohort badge says what an admit is")
def rq2(c: Ctx):
    bad = []
    try:
        o = node("const SMALL_COHORT = 10;\n" + defs(c.js, ["SMALL_COHORT_TXT", "SMALL_COHORT_HELP", "SMALL_COHORT_COURT"])
                 + "\nprocess.stdout.write(JSON.stringify([SMALL_COHORT_TXT, SMALL_COHORT_HELP, SMALL_COHORT_COURT]));")
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    t, h, k = o
    if "y sont finalement entrés" not in t or "moins de 10 élèves de votre bac" not in t:
        bad.append(("badge", t))
    if "ont accepté une place" not in h or "y sont finalement entrés" not in h or "ne veut pas dire être admis" not in h:
        bad.append(("help", h))
    if "y sont entrés" not in k:
        bad.append(("short", k))
    if re.search(r"moins de \$\{SMALL_COHORT\} admis\b", c.js) or "moins de 10 admis" in " ".join(o):
        bad.append("« moins de 10 admis » bare")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RQ3 names, absence
STUBS = """
const calLine = () => ""; const projetLoad = () => ({}); const frDate = (x) => String(x); const jour = (x) => String(x);
const listeDate = () => null; const listeJours = () => null; const localIso = () => "2026-12-04";
"""


@check("RQ3 one name per formation; an absence explained; an older fiche's vœu multiple said apart")
def rq3(c: Ctx):
    bad = []
    vs = [{"cod_aff_form": "1", "etablissement": "IFSI du CHU", "complement": "", "ville": "Rennes"},
          {"cod_aff_form": "2", "etablissement": "IFSI du CHU", "complement": "", "ville": "Brest"},
          {"cod_aff_form": "3", "etablissement": "IFSI du CHU", "complement": "", "ville": "Brest"},
          {"cod_aff_form": "4", "etablissement": "Lycée Victor Hugo", "complement": "BTS SIO", "ville": "Paris"},
          {"cod_aff_form": "5", "etablissement": "<b>Lycée</b>", "complement": "", "ville": "Lyon"},
          {"cod_aff_form": "6", "etablissement": "Université X", "complement": "Droit", "ville": "Nantes"},
          {"cod_aff_form": "7", "etablissement": "Université X", "complement": "Histoire", "ville": "Nantes"}]
    try:
        n = node(defs(c.js, ["vxNoms"]) + "\nprocess.stdout.write(JSON.stringify(vxNoms(IN)));", vs)
    except Exception as e:  # noqa: BLE001
        return False, f"vxNoms does not run: {str(e)[-300:]}"
    if len(set(n.values())) != len(vs):
        bad.append(("two formations share a name", n))
    if n.get("4") != "Lycée Victor Hugo" or n.get("5") != "<b>Lycée</b>":
        bad.append(("a lone establishment renamed", n.get("4"), n.get("5")))
    if "Rennes" not in n.get("1", "") or "code 2" not in n.get("2", "") or "Droit" not in n.get("6", "") or "code" in n.get("6", ""):
        bad.append(("names", n))
    for where, fn in (("Mes vœux", "viewVoeux"), ("reorientation", "viewVoeuxReo")):
        try:
            t = top(c.js, fn)
        except Exception:  # noqa: BLE001
            t = ""
        if not re.search(r"\bnoms = vxNoms\(", t) or "${esc(noms[v.cod_aff_form] || v.etablissement)}" not in t:
            bad.append(f"{where}: rows not named by vxNoms")
    for fn in ("viewListe", "viewApresJuin"):
        if "vxNoms(" not in top(c.js, fn) or "<a href=\"#/f/${esc(v.cod_aff_form)}\">${esc(v.etablissement)}</a>" in top(c.js, fn):
            bad.append(f"{fn}: a list row not named by vxNoms")
    # out of terminale the names are read once for the rows and for this card (audit 10, PR 2: a new formation is named too)
    if "loadVerifier(ids, marker, { noms: vxNoms(" not in c.js or "loadVerifier(ids, marker, { noms, securite: null });" not in c.js or "noms = vxNoms(d.voeux.filter(vxConnue))" not in c.js:
        bad.append("« Avant de confirmer » not named by vxNoms in both situations")
    # « Avant de confirmer »: the absence says why; an absent formation whose older fiche names a listed vœu multiple is apart
    f = {"carte_session": "2026", "voeux": [
        {"cod_aff_form": "1", "dans_carte": True, "voeu_multiple": {"nom": "IFSI <Bretagne>", "session": "2026", "formation": "Diplôme d'État d'infirmier", "n_formations": 4}},
        {"cod_aff_form": "2", "dans_carte": True, "voeu_multiple": {"nom": "IFSI <Bretagne>", "session": "2026", "formation": "Diplôme d'État d'infirmier", "n_formations": 4}},
        {"cod_aff_form": "3", "dans_carte": False, "voeu_multiple": {"nom": "IFSI <Bretagne>", "session": "2025", "formation": "Diplôme d'État d'infirmier", "n_formations": 4}}]}
    f1 = {"carte_session": "2026", "voeux": [{"cod_aff_form": "9", "dans_carte": False}]}
    f2 = {"carte_session": "2026", "voeux": [{"cod_aff_form": "8", "dans_carte": False}, {"cod_aff_form": "9", "dans_carte": False}]}
    try:
        o = node(STUBS + defs(c.js, ["esc", "fmt", "vmKey", "vxCompte", "SOUS_VOEUX", "SOUS_VOEUX_LIEN", "vxSous", "vxSousTxt", "vxParamedical", "vxParamedicalTxt", "vxCompteTxt", "ABSENTE_POURQUOI", "verifierCard"])
                 + "\nprocess.stdout.write(JSON.stringify(IN.map((f) => verifierCard(f.voeux.map((v) => v.cod_aff_form), f, {regles: {}}, {noms: {}}))));",
                 [f, f1, f2])
    except Exception as e:  # noqa: BLE001
        return False, f"verifierCard does not run: {str(e)[-300:]}"
    why = "elle a pu changer de nom ou de code, être regroupée avec une autre formation ou ne plus recruter"
    if f"2026&nbsp;: {why}" not in o[1] or "Vérifiez sur Parcoursup qu'elle existe toujours" not in o[1]:
        bad.append(("singular reason", o[1][-400:]))
    if "elles ont pu changer de nom ou de code, être regroupées" not in o[2] or "qu'elles existent toujours" not in o[2]:
        bad.append(("plural reason", o[2][-400:]))
    if "porte le nom du vœu multiple" not in o[0] or "campagne 2025" not in o[0] or "comptée à part" not in o[0]:
        bad.append(("older fiche not said apart", o[0][-500:]))
    if "IFSI <Bretagne>" in o[0] or "IFSI &lt;Bretagne&gt;" not in o[0]:
        bad.append("the vœu multiple's name not escaped")
    if "porte le nom" in o[1] or "porte le nom" in o[2]:
        bad.append("the apart sentence without a vœu multiple")
    if "fermée" in " ".join(o):
        bad.append("« fermée »")
    try:
        a = node(defs(c.js, ["ABSENTE_POURQUOI", "absenteText"]) + "\nprocess.stdout.write(JSON.stringify(absenteText('2026')));")
    except Exception as e:  # noqa: BLE001
        return False, f"absenteText does not run: {str(e)[-300:]}"
    if why not in a or "existe toujours" not in a:
        bad.append(("absenteText", a))
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RQ4 lift
@check("RQ4 the lift says what it compares with")
def rq4(c: Ctx):
    bad = []
    if "fois la moyenne" in c.js:
        bad.append("« fois la moyenne » left")
    if c.js.count("${fmt(f.lift, 2)} fois leur part toutes filières confondues</td>") < 2:
        bad.append("a lift cell not worded")
    if c.js.count("Par rapport à toutes les filières") < 3:
        bad.append("a lift head not worded")
    if "Par rapport à la moyenne" in c.js:
        bad.append("« Par rapport à la moyenne » left")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RQ5 profile form
@check("RQ5 the profile form invents nothing; the save bar leaves the typed field")
def rq5(c: Ctx):
    bad = []
    try:
        d = node(defs(c.js, ["PF_DEFAULT"]) + "\nprocess.stdout.write(JSON.stringify(PF_DEFAULT));")
    except Exception as e:  # noqa: BLE001
        return False, f"PF_DEFAULT does not run: {str(e)[-300:]}"
    if d.get("spe1") or d.get("spe2") or d.get("mention"):
        bad.append(("a default specialty or mention", d))
    pf = top(c.js, "profileForm")
    if '<select name="spe1" aria-label="Spécialité 1" required>${p.spe1 ? "" : \'<option value="" selected disabled>Choisissez</option>\'}' not in pf:
        bad.append("first specialty without its « Choisissez » placeholder")
    if '<select name="spe2" aria-label="Spécialité 2" required>${!p.spe2 || p.spe2 === p.spe1 ? \'<option value="" selected disabled>Choisissez</option>\' : ""}' not in pf:
        bad.append("second specialty without its « Choisissez » placeholder")
    if "${p.spe1 && p.spe2 === p.spe1 ?" not in pf:
        bad.append("« deux fois la même spécialité » shown on an empty draft")
    i, j = pf.find("jamais une chance d'admission)."), pf.find("Mention déduite")   # A4: the sentence ends in parentheses
    k = pf.find('<details class="pf-more"', i)
    if not (0 <= i < j < k):
        bad.append("the deduced mention not right after the average's sentence")
    # readForm on a draft (no stored profile): nothing picked stays empty; a stored profile keeps its fallback
    stub = ("const voieFromForm = () => ({}); const bandOf = () => null; const validMoyenne = () => null;"
            "const spe2Of = (a, b) => (a === b ? '' : b);"
            "const fdOf = (o) => ({ get: (k) => (k in o ? o[k] : null) }); const form = { querySelector: () => null };")
    try:
        r = node(stub + defs(c.js, ["readForm"]) + "\nprocess.stdout.write(JSON.stringify(IN.map(([fd, p, raw]) => readForm(fdOf(fd), p, 'bg', null, form, raw))));",
                 [[{"serie": "bg"}, {}, None], [{"serie": "bg", "spe1": "PHY"}, {}, None], [{"serie": "bg"}, {}, {"spe1": "SVT"}]])
    except Exception as e:  # noqa: BLE001
        return False, f"readForm does not run: {str(e)[-300:]}"
    if r[0]["spe1"] or r[0]["spe2"] or r[1]["spe1"] != "PHY" or r[1]["spe2"]:
        bad.append(("a draft invents its specialties", r[0], r[1]))
    if r[2]["spe1"] != "MATHS" or r[2]["spe2"] != "SES":
        bad.append(("a stored profile lost its fallback", r[2]))
    # Codex: a draft whose second specialty is picked first, then the same one as first: the second goes back to empty (never the
    # first different specialty of the list); a stored profile keeps its swap fallback
    try:
        q = node("const JV = { specialties: [{ code: 'MATHS' }, { code: 'PHY' }, { code: 'SVT' }] };" + defs(c.js, ["spe2Of"])
                 + "\nprocess.stdout.write(JSON.stringify([spe2Of('SVT', 'SVT', '', false), spe2Of('SVT', 'SVT', 'PHY', false), spe2Of('SVT', 'SVT', '', true)]));")
    except Exception as e:  # noqa: BLE001
        return False, f"spe2Of does not run: {str(e)[-300:]}"
    if q[0] != "" or q[1] != "PHY" or q[2] != "MATHS":
        bad.append(("a draft collision picks a specialty the student never chose", q))
    if 'fd.get("spe2"), p.spe1, !!raw)' not in top(c.js, "readForm"):
        bad.append("readForm does not tell spe2Of it reads a draft")
    if not re.search(r'\.pf-page:has\(#pf input:not\(\[type="checkbox"\]\):not\(\[type="radio"\]\):focus\) \.pf-saved \{ position: static; \}', c.css):
        bad.append("the save bar still covers a typed field")
    if '<div class="pf-page">' not in c.js or '<form id="pf">' not in c.js:
        bad.append("the CSS rule names a page or form the app does not draw")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RQ6 insertion
@check("RQ6 insertion tables stacked, every cell named, reliability explained")
def rq6(c: Ctx):
    bad = []
    row = top(c.js, "insRow")
    cells = re.findall(r"<td([^>]*)>", row)
    if len(cells) != 3 or any("data-label=" not in x for x in cells):
        bad.append(("insRow cells", cells))
    head = top(c.js, "INS_HEAD")
    if 'class="stack-head"' not in head:
        bad.append("head not a stack-head")
    fiab = top(c.js, "INS_FIAB")
    if not all(w in fiab for w in ("A · solide", "B · à nuancer", "C · fragile")):
        bad.append("letters not explained")
    for fn in ("insertionCard", "butInsertion"):
        t = top(c.js, fn)
        if '<table class="stack">${INS_HEAD}' not in t or "${INS_FIAB}" not in t:
            bad.append(f"{fn} not stacked or without the letters' words")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RQ7 apprentice pay
OFF = {"source": "https://www.service-public.gouv.fr/particuliers/vosdroits/F2918", "titre": "Salaire minimum", "verifie": "1er janvier 2026",
       "ages": ["16-17 ans", "18-20 ans", "21-25 ans", "26 ans et plus"],
       "annees": [{"annee": "1re année", "cellules": [["27 % du Smic, soit 487,08 €"], ["43 % du Smic, soit 815,86 €"], ["53 %"], ["100 %"]]},
                  {"annee": "2e année", "cellules": [["39 %"], ["51 %"], ["61 %"], ["100 %"]]}]}


@check("RQ7 the apprentice pay summary quotes one official amount")
def rq7(c: Ctx):
    bad = []
    no_eur = json.loads(json.dumps(OFF))
    no_eur["annees"][0]["cellules"][1] = ["43 % du Smic"]
    two = json.loads(json.dumps(OFF))
    two["annees"][0]["cellules"][1] = ["43 % du Smic", "soit 815,86 €"]
    hostile = json.loads(json.dumps(OFF))
    hostile["annees"][0]["cellules"][1] = ["<img src=x> 815 €"]
    try:
        o = node("const SP_HOST = /^https:\\/\\/www\\.service-public\\.gouv\\.fr\\//;\n" + defs(c.js, ["esc", "appOfficiel"])
                 + "\nprocess.stdout.write(JSON.stringify(IN.map((x) => { const h = appOfficiel(x, false); const m = h.match(/<summary>([\\s\\S]*?)<\\/summary>/); return m ? m[1] : null; })));",
                 [OFF, no_eur, two, hostile])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    if not o[0] or "en 1re année, à 18-20 ans, « 43 % du Smic, soit 815,86 € » brut par mois" not in o[0]:   # audit 8 lot B: age after the year
        bad.append(("summary", o[0]))
    if any(x is None or "€" in x or "brut par mois" in x for x in (o[1], o[2])):
        bad.append(("an amount without a one-line euro cell", o[1], o[2]))
    if o[3] is None or "<img" in o[3]:
        bad.append(("not escaped", o[3]))
    if re.search(r"\d[\d\s]*,\d\d\s*€", re.sub(r"« [^»]* »", "", o[0] or "")):
        bad.append("an amount outside the quote")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RQ8 FC fee quote
@check("RQ8 the year's total quotes the fiche's formation continue fee for an adult")
def rq8(c: Ctx):
    bad = []
    long = "Tarif " + "x" * 200
    cases = [{"lignes": [{"rubrique": "Frais de scolarité", "texte": "170"}, {"rubrique": "Formation continue", "texte": "9 000 € par an, <pris en charge>"}]},
             {"lignes": [{"rubrique": "Frais de scolarité", "texte": "170"}]},
             {"lignes": [{"rubrique": "Autres", "texte": "Formation continue : 9000"}]},
             {"lignes": [{"rubrique": "Formation continue", "texte": long}]},
             None]
    try:
        o = node("const fmt = (n) => n.toLocaleString('fr-FR');\n" + defs(c.js, ["esc", "FC_RE", "fraisTexte", "fcQuote"])
                 + "\nprocess.stdout.write(JSON.stringify(IN.map((x) => fcQuote(x))));", cases)
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    if "« 9 000 € par an, &lt;pris en charge&gt; »" not in o[0] or "La fiche indique pour la formation continue" not in o[0]:
        bad.append(("verbatim, escaped", o[0]))
    if o[1] or o[4]:
        bad.append(("a quote with no formation continue line", o[1], o[4]))
    if "Formation continue : 9000" not in o[2]:
        bad.append(("line named in its text", o[2]))
    q = re.search(r"« (.*) »", o[3] or "")
    if not q or len(q.group(1)) != 140 or not q.group(1).endswith("…"):
        bad.append(("cut at 140", o[3][:80] if o[3] else o[3]))
    cc = top(c.js, "coutCard")
    if '${hasFc(fr) ? (isReo(store.get("profile", null)) ? `${FC_TOTAL_REO}.${fcQuote(fr)}` : FC_TOTAL) : ""}' not in cc:
        bad.append("the adult's total does not quote it (or the student's does)")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RQ9 mutation test
def _mut(s: str, old: str, new: str) -> str:
    assert s.count(old) >= 1, old
    return s.replace(old, new, 1)


def mutants(js: str, css: str):
    yield "RQ1", "average's position dropped", dict(js=_mut(js, "const vue = (c) => ({ ...unpool(c), position_moyenne: c._pm }),", "const vue = unpool,"))
    yield "RQ1", "Compléter's own head", dict(js=_mut(js, 'const posHead = local ? "Admis sous votre moyenne"', 'const posHead = local ? "Position de votre moyenne"'))
    yield "RQ1", "cell without the average", dict(js=_mut(js, "${cartePosFigure(vxPos(f, local), true, serie)}", "${cartePosFigure(vxPos(f, false), false, serie)}"))
    yield "RQ1", "cell unlabelled", dict(js=_mut(js, '<td class="num" data-label="${posHead}">${cartePosFigure(', '<td class="num">${cartePosFigure('))
    yield "RQ2", "« admis » bare", dict(js=_mut(js, "élèves de votre bac y sont finalement entrés`;", "admis de votre bac`;"))
    yield "RQ2", "short badge bare", dict(js=_mut(js, "de votre bac (toutes séries) y sont entrés`;", "admis de votre bac`;"))
    yield "RQ5", "draft collision filled (Codex)", dict(js=_mut(js, '  if (!fill) return "";', ""))
    yield "RQ5", "draft flag dropped (Codex)", dict(js=_mut(js, 'fd.get("spe2"), p.spe1, !!raw)', 'fd.get("spe2"), p.spe1)'))
    yield "RQ3", "names not told apart", dict(js=_mut(js, "const named = vs.map((v) => [v, base.get(v.etablissement || \"\") > 1", "const named = vs.map((v) => [v, false"))
    yield "RQ3", "no code on a tie", dict(js=_mut(js, "last.get(t) > 1 ? `${t} (code ${v.cod_aff_form})` : t", "t"))
    yield "RQ3", "Mes vœux rows by establishment", dict(js=_mut(js, "noms = vxNoms(d.voeux.filter((v) => v.status !== \"absente\"));", "noms = {};"))
    yield "RQ3", "shared list by establishment", dict(js=_mut(js, "${esc(noms[v.cod_aff_form] || v.etablissement)}</a><div class=\"muted small\">${filiTxt(v)}${titreHtml(v.filiere || v.formation", "${esc(v.etablissement)}</a><div class=\"muted small\">${filiTxt(v)}${titreHtml(v.filiere || v.formation"))
    yield "RQ3", "reason dropped", dict(js=_mut(js, '.replace("être regroupée", "être regroupées") : ABSENTE_POURQUOI}. ', '.replace("être regroupée", "être regroupées") : ""}. '))
    yield "RQ3", "apart unsaid", dict(js=_mut(js, "x.g.session !== v.voeu_multiple.session));", "false));"))
    yield "RQ3", "vœu multiple unescaped", dict(js=_mut(js, "porte le nom du vœu multiple «&nbsp;${esc(v.voeu_multiple.nom)}", "porte le nom du vœu multiple «&nbsp;${v.voeu_multiple.nom}"))
    yield "RQ4", "« la moyenne » again", dict(js=_mut(js, "${fmt(f.lift, 2)} fois leur part toutes filières confondues</td>", "${fmt(f.lift, 2)} fois la moyenne</td>"))
    yield "RQ5", "Maths by default", dict(js=_mut(js, 'const PF_DEFAULT = { serie: "bg", spe1: ""', 'const PF_DEFAULT = { serie: "bg", spe1: "MATHS"'))
    yield "RQ5", "draft invents Maths", dict(js=_mut(js, 'spe1: fd.get("spe1") || p.spe1 || (raw ? "MATHS" : ""),', 'spe1: fd.get("spe1") || p.spe1 || "MATHS",'))
    yield "RQ5", "draft invents SES", dict(js=_mut(js, ': (p.spe2 || (raw ? "SES" : "")),', ': (p.spe2 || "SES"),'))
    yield "RQ5", "warning on an empty draft", dict(js=_mut(js, "${p.spe1 && p.spe2 === p.spe1 ?", "${p.spe2 === p.spe1 ?"))
    yield "RQ5", "save bar over the field", dict(css=_mut(css, ":focus) .pf-saved { position: static; }", ":focus) .pf-saved { opacity: .9; }"))
    yield "RQ6", "a cell unnamed", dict(js=_mut(js, '<td class="num" data-label="Emploi stable, parmi ceux en emploi salarié">', '<td class="num">'))
    yield "RQ6", "BUT table plain", dict(js=_mut(js, 'Insertion après le BUT ${tip("insertion")}</h3><div class="scroll"><table class="stack">', 'Insertion après le BUT ${tip("insertion")}</h3><div class="scroll"><table>'))
    yield "RQ6", "letters unexplained", dict(js=_mut(js, 'Tous les masters, France</strong>", x.france)}</table></div>${INS_FIAB}', 'Tous les masters, France</strong>", x.france)}</table></div>'))
    yield "RQ7", "cell unescaped", dict(js=_mut(js, "if (c.length === 1 && /€/.test(c[0])) return `à ${esc(o.ages[i])}, « ${esc(c[0])} »`;", "if (c.length === 1 && /€/.test(c[0])) return `à ${esc(o.ages[i])}, « ${c[0]} »`;"))
    yield "RQ7", "any cell quoted", dict(js=_mut(js, ".filter((c) => Array.isArray(c) && c.length === 1 && /€/.test(c[0]))", ".filter((c) => Array.isArray(c) && c.length >= 1)"))
    yield "RQ8", "quote unescaped", dict(js=_mut(js, "continue : « ${esc(t.length > 140", "continue : « ${(t.length > 140"))
    yield "RQ8", "quote not cut", dict(js=_mut(js, "t.length > 140 ? `${t.slice(0, 139)}…` : t", "t"))
    yield "RQ8", "adult's total silent", dict(js=_mut(js, "`${FC_TOTAL_REO}.${fcQuote(fr)}`", "`${FC_TOTAL_REO}.`"))


@check("RQ9 mutation test")
def rq9(c: Ctx):
    missed, n = [], 0
    for target, name, kw in mutants(c.js, c.css):
        n += 1
        m = Ctx(c.db, False, js=kw.get("js", c.js), css=kw.get("css", c.css))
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
