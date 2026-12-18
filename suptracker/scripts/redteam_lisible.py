"""Red team of the audit 7 fixes (2026-12-03): what the four testers could not read, find or trust, made readable.

    python scripts/redteam_lisible.py [--db PATH] [--real] [--checks LS1,LS2]

  LS1 report pair lines in the profile's short names: app.js `rpLabel` (Node) against an oracle built here from
      journey.SPECIALTIES / SPECIALTY_SHORT (every ordered pair of the 12 named specialties, « Spécialité » and the « X- Y » hyphen
      spellings SIES prints); a side the vocabulary does not name (Arts plastiques, Cinéma, Théâtre...) only loses its « Spécialité »
      word; non-pair labels keep the earlier rules (« Autres paires de spécialités », « Management (X) »); seo.rp_label = rpLabel on
      every crafted label and, --real, on EVERY report label of the warehouse (bg, bt, bp); no bg pair line keeps « Spécialité » or « & »
  LS2 places typed on a phone: `carteLieu` finds « saint etienne », « St Etienne », « st-étienne », « ste foy les lyon »,
      « l isle d abeau », « 42 », and NEVER a near name (« saint etiene », « etienne ») nor turns « Stains » into « Saint... »
  LS3 Inserjeunes rows: the row whose label IS the formation's title (accents, case, punctuation off) prints the page's title, an
      option row its own label with a capital, never the page's title; the figures are the ones served; the table is `table.stack` and
      EVERY figure cell carries its `data-label`; escaped
  LS4 « sans mention », never « mention sans mention »: `mentionWords` and `profileLine` evaluated in Node on every mention code
  LS5 a list row names its type of diploma: voeux.ROW_KEYS carries `fili`; `filiTxt` (Node) maps the published value, escapes it,
      prints nothing for « Autre formation » or no value; the three list renderers call it; --real: every published `fili` of the latest
      campaign has a readable name (no underscore)
  LS6 the contact form types no retention: the help line names no month count (the privacy page says contact.retention_months())
  LS7 small cohort and reorientation: the help (also L'essentiel's zone tile title) says being ranked high enough is not being admitted;
      the reorientation estimate names « taux d'accès officiel ajusté » before its counts
  LS8 licence jobs: `lmJobsHint` counts DISTINCT jobs over the masters' sheets (singular/plural, nothing when none or not ok), opens
      the « reussite » tab's `#lm-card`; the jobs tab calls it after the jobs card; the master card carries that id
  LS9 apprentice pay: the official table comes BEFORE the contract sentences in `appOfficiel`, whose summary names the salary
  LS10 the profile's sticky save bar holds the button alone (the hint above it), lifted over the phone tab bar
  LS11 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
import time
import unicodedata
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
    def __init__(self, db: Path, real: bool = False, js: str | None = None, css: str | None = None, seo_rp=None):
        self.db, self.real = db, real
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.css = css if css is not None else (STATIC / "style.css").read_text()
        from suptracker import seo
        self.seo_rp = seo_rp or seo.rp_label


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


# ------------------------------------------------------------------------------------------------------------- LS1 report labels
def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bspecialite\b", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def oracle_label(x: str) -> str:
    from suptracker import journey as J
    short = {fold(v): J.SPECIALTY_SHORT[k] for k, v in J.SPECIALTIES.items() if k != "ART"}
    s = x.replace("''", "'")
    if s.lower() == "autres doublettes":
        return "Autres paires de spécialités"
    s = re.sub(r"Msgn/\s*([^&·]+?)(?=\s*(?:&|·|$))", r"Management (\1)", s)
    if "&" not in s:
        return s
    out = []
    for side in s.split("&"):
        t = side.strip()
        out.append(short.get(fold(t)) or re.sub(r"(\S)- ", r"\1-", re.sub(r"\s+Spécialité$", "", t)))
    return " + ".join(out)


def crafted_labels() -> list[str]:
    from suptracker import journey as J
    names = [v for k, v in J.SPECIALTIES.items() if k != "ART"]
    spell = names + [n.replace("-", "- ") for n in names if "-" in n] + [n.replace(" Spécialité", "") for n in names]
    pairs = [f"{a} & {b}" for a, b in itertools.permutations(spell[:12], 2)]
    return pairs + [f"{a} & {b}" for a, b in zip(spell[12:], spell[:12])] + [
        "Arts Plastiques Spécialité & Mathématiques Spécialité", "Cinéma- Audiovisuel Spécialité & Humanités, Littérature et Philosophie",
        "Théâtre-Expression dramatique Spécialité & Langues, littératures et cultures étrangères et régionales",
        "Autres doublettes", "Msgn/ Mercatique & Droit et Economie", "Série STMG : Droit et Economie · Msgn/ Gestion et Finance",
        "Systemes d''information", "<b>Mathématiques Spécialité</b> & SES", "Bac pro Commerce", ""]


def rp_js(js: str, labels: list[str]) -> list[str]:
    line = next(ln for ln in js.splitlines() if ln.startswith("const rpLabel = "))     # one line: other red teams read it so
    return node(line + "\nprocess.stdout.write(JSON.stringify(IN.map(rpLabel)));", labels)


@check("LS1 report pair lines in short names, twin seo.rp_label")
def ls1(c: Ctx):
    bad = []
    labels = crafted_labels()
    if c.real and c.db.exists():
        import duckdb
        con = duckdb.connect(str(c.db), read_only=True)
        labels += [r[0] for r in con.execute("SELECT DISTINCT libelle FROM core.rapport_doublette WHERE libelle IS NOT NULL").fetchall()]
    try:
        got = rp_js(c.js, labels)
    except Exception as e:  # noqa: BLE001
        return False, f"rpLabel does not run on its own line: {e}"
    for x, g in zip(labels, got):
        if g != oracle_label(x):
            bad.append(("oracle", x, g, oracle_label(x)))
        py = c.seo_rp(x)
        if py != g:
            bad.append(("twin", x, py, g))
        if "&" in x and "<" not in x and ("Spécialité" in g or " & " in g):
            bad.append(("raw words left", x, g))
    if "Mathématiques + SES" not in got:
        bad.append("the testers' pair not read")
    return not bad, f"{len(labels)} labels, {len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------------------- LS2 places
PLACES = [["Saint-Étienne", {"t": "ville", "v": "Saint-Étienne"}], ["Saint-Étienne-du-Rouvray", {"t": "ville", "v": "Saint-Étienne-du-Rouvray"}],
          ["Sainte-Foy-lès-Lyon", {"t": "ville", "v": "Sainte-Foy-lès-Lyon"}], ["L'Isle-d'Abeau", {"t": "ville", "v": "L'Isle-d'Abeau"}],
          ["Stains", {"t": "ville", "v": "Stains"}], ["Loire (42)", {"t": "dep", "v": "42"}],
          ["Auvergne-Rhône-Alpes (région)", {"t": "reg", "v": "Auvergne-Rhône-Alpes"}], ["Académie de Lyon", {"t": "acad", "v": "Lyon"}]]
TYPED = {"saint etienne": "Saint-Étienne", "St Etienne": "Saint-Étienne", "st-étienne": "Saint-Étienne", "SAINT ETIENNE": "Saint-Étienne",
         "saint etienne du rouvray": "Saint-Étienne-du-Rouvray", "ste foy les lyon": "Sainte-Foy-lès-Lyon", "l isle d abeau": "L'Isle-d'Abeau",
         "l'isle-d'abeau": "L'Isle-d'Abeau", "stains": "Stains", "42": "42", "auvergne rhone alpes": "Auvergne-Rhône-Alpes",
         "academie de lyon": "Lyon", "saint etiene": None, "etienne": None, "saint": None, "st": None, "saint stains": None}


@check("LS2 places typed on a phone")
def ls2(c: Ctx):
    try:
        got = node(defs(c.js, ["foldText", "lieuKey", "carteLieu"]) + """
const L = new Map(IN.places);
process.stdout.write(JSON.stringify(Object.fromEntries(Object.keys(IN.typed).map((k) => { const x = carteLieu(L, k); return [k, x ? x.v : null]; }))));""",
                   {"places": PLACES, "typed": TYPED})
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {e}"
    bad = {k: (got[k], v) for k, v in TYPED.items() if got[k] != v}
    return not bad, f"{len(TYPED)} typed places, wrong: {bad}"


# ------------------------------------------------------------------------------------------------------------- LS3 Inserjeunes
IJ_ROWS = [{"libelle_formation": "management commercial operationnel", "voie": "scolaire", "code": "1", "taux_poursuite": 31.0,
            "taux_emploi_6": 52.4, "taux_emploi_12": 60.1, "taux_emploi_24": 71.9},
           {"libelle_formation": "conception des processus de realisation de produits option a", "voie": "apprentissage", "code": "2",
            "taux_poursuite": 12.0, "taux_emploi_6": 77.7, "taux_emploi_12": None, "taux_emploi_24": 83.3},
           {"libelle_formation": "<b>x</b>", "voie": "scolaire", "code": "3", "taux_poursuite": 1.0, "taux_emploi_6": 2.0,
            "taux_emploi_12": 3.0, "taux_emploi_24": 4.0}]
IJ_TITRE = "Management Commercial Opérationnel"


@check("LS3 Inserjeunes rows readable, table stacked with labels")
def ls3(c: Ctx):
    bad = []
    try:
        o = node("const tip = () => '';\n" + defs(c.js, ["esc", "fmt", "pc1d", "isv", "foldText", "ijKey", "ijLabel", "insertionCard"]) + """
process.stdout.write(JSON.stringify({ html: insertionCard({ rows: IN.rows, annee: "cumul 2023-2024", titre: IN.titre }),
  none: insertionCard({ rows: IN.rows, annee: "cumul 2023-2024" }) }));""", {"rows": IJ_ROWS, "titre": IJ_TITRE})
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {e}"
    h = o["html"]
    labels = re.findall(r"<tr><td>([^<]*(?:&lt;[^<]*)*)<div", h)
    want = ["Management Commercial Opérationnel", "Conception des processus de realisation de produits option a", "&lt;b&gt;x&lt;/b&gt;"]
    if labels != want:
        bad.append(("labels", labels))
    if "Management Commercial Opérationnel" in o["none"] or "Management commercial operationnel" not in o["none"]:
        bad.append("no page title = the row's own label with a capital")
    if '<table class="stack"><tr class="stack-head">' not in h:
        bad.append("table not stacked")
    cells = re.findall(r'<td class="num"([^>]*)>', h)
    if len(cells) != 4 * len(IJ_ROWS) or any("data-label=" not in a for a in cells):
        bad.append(("figure cells without data-label", len(cells)))
    for x in ("52,4", "77,7", "83,3", "71,9"):
        if x not in h:
            bad.append(("figure lost", x))
    return not bad, f"{len(bad)} problems {bad[:3]}"


# ---------------------------------------------------------------------------------------------------------------- LS4 mentions
@check("LS4 « sans mention », never « mention sans mention »")
def ls4(c: Ctx):
    """The two helpers that write the mention (mentionWords, profileLine) are evaluated in Node on every mention code."""
    bad = []
    names = ["MENTION_SHORT", "MENTION_CODES", "BANDS", "validMoyenne", "bandOf", "moyenneText", "fmt", "esc", "speName", "SPE_SHORT"]
    try:
        o = node("const isReo = () => false; const acadDe = (a) => a; const REO_LABEL = '';\n" + defs(c.js, names)
                 + "\nconst vxProfile = (p) => p;\n" + top(c.js, "mentionWords") + "\n" + top(c.js, "profileLine") + """
process.stdout.write(JSON.stringify(Object.keys(MENTION_SHORT).map((m) => [mentionWords({ mention: m, moyenne: null }),
  profileLine({ mention: m, spe1: "MATHS", spe2: "SES" }, "bg")])));""")
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {e}"
    for w, line in o:
        if re.search(r"(?i)mention sans mention", w + line):
            bad.append((w, line))
    if o[1][0] != "sans mention" or "· sans mention" not in o[1][1] or o[3][0] != "mention bien":
        bad.append(("words", o[1], o[3]))
    return not bad, f"{len(o)} mentions, {len(bad)} problems {bad}"


# ---------------------------------------------------------------------------------------------------------------- LS5 type
ROW_RENDERERS = ("robVoeuxCard", "viewVoeux", "viewListe")


@check("LS5 a list row names its type of diploma")
def ls5(c: Ctx):
    from suptracker import voeux as V
    bad = []
    if "fili" not in V.ROW_KEYS:
        bad.append("voeux rows do not carry fili")
    try:
        o = node(defs(c.js, ["esc", "FILI_TXT", "filiTxt"]) + """
process.stdout.write(JSON.stringify(IN.map((f) => filiTxt(f === undefined ? {} : { fili: f }))));""",
                 ["BUT", "Licence_Las", "Ecole d'Ingénieur", "Autre formation", None, "<i>"])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {e}"
    if o != ["BUT · ", "Licence (L.AS) · ", "École d&#39;ingénieurs · ", "", "", "&lt;i&gt; · "]:
        bad.append(("names", o))
    for fn in ROW_RENDERERS:
        if "filiTxt(v)" not in top(c.js, fn):
            bad.append(f"{fn} prints no type")
    if c.real and c.db.exists():
        import duckdb
        con = duckdb.connect(str(c.db), read_only=True)
        filis = [r[0] for r in con.execute("""SELECT DISTINCT fili FROM core.formation_year
                                              WHERE session = (SELECT max(session) FROM core.formation_year) AND fili IS NOT NULL""").fetchall()]
        names = node(defs(c.js, ["esc", "FILI_TXT", "filiTxt"]) + "\nprocess.stdout.write(JSON.stringify(IN.map((f) => filiTxt({ fili: f }))));", filis)
        ugly = [f for f, n in zip(filis, names) if "_" in n]
        if ugly:
            bad.append(("raw type names", ugly))
    return not bad, f"{len(bad)} problems {bad}"


# ---------------------------------------------------------------------------------------------------------------- LS6 contact
@check("LS6 the contact form types no retention")
def ls6(c: Ctx):
    m = re.search(r'<p id="cmail-help"[^>]*>(.*?)</p>', c.js)
    if not m:
        return False, "no help line"
    bad = re.findall(r"\d+\s*mois|\d+\s*jours", m.group(1))
    from suptracker import contact
    return not bad, f"help line {m.group(1)[:90]!r}, typed {bad}; retention {contact.retention_months()} months (privacy page)"


# ---------------------------------------------------------------------------------------------------------- LS7 small cohort, reo
@check("LS7 classed is not admitted; the reorientation estimate is an adjusted official rate")
def ls7(c: Ctx):
    bad = []
    help_ = next((ln for ln in c.js.splitlines() if ln.startswith("const SMALL_COHORT_HELP = ")), "")
    if "ne veut pas dire être admis" not in help_:
        bad.append("help")
    if "if (small) el.title = SMALL_COHORT_HELP;" not in top(c.js, "fillZoneTile"):     # a title: the phone's tabs stay within 2.2 screens (MB5)
        bad.append("L'essentiel's zone tile does not carry the help")
    reo = top(c.js, "reoParts")                                   # sprint A4: reoCell = reoParts' value + source
    # audit 8 third pass (owner, D4): the published counts lead, then the estimate, named as the adjusted official rate
    # audit 8 eleventh pass: « proposition${…} pour » (one proposition is singular)
    i, j = reo.find("le taux d'accès officiel de la formation ajusté"), reo.find("} pour ${fmt(b.candidats)}")
    k = reo.find("${est}")                                         # where the estimate is printed: after the counts
    k = reo.find("${est}", reo.find("<details class=\"reo-cmp"))  # audit 8 tenth pass: in the folded comparison, after the counts
    if i < 0 or j < 0 or k < 0 or reo.find("${cmp}") < reo.find("} pour ${fmt(b.candidats)}") or "accès estimé" not in reo:
        bad.append("reorientation: the counts first, then the estimate named as the adjusted official rate")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------ LS8 licence jobs
def lm(mentions, status="ok"):
    return {"status": status, "mentions": [{"metiers": {"metiers": [{"id": i} for i in ids]}} for ids in mentions]}


@check("LS8 licence jobs: one line to the masters' jobs")
def ls8(c: Ctx):
    bad = []
    cases = [lm([["a", "b"], ["b", "c"], []]), lm([["a"]]), lm([[], []]), lm([["a"]], "absent"), None, {"status": "ok"}]
    try:
        o = node(defs(c.js, ["esc", "fmt", "lmJobsHint"]) + "\nprocess.stdout.write(JSON.stringify(IN.map(lmJobsHint)));", cases)
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {e}"
    if ">3 métiers visés par ses " not in o[0] or ">1 métier visé par " not in o[1] or any(o[2:]):
        bad.append(("counts", [x[-160:] for x in o[:2]], o[2:]))
    if 'data-goto="reussite"' not in o[0] or 'data-goto-card="lm-card"' not in o[0]:
        bad.append("does not open the master card")
    if 'id="lm-card"' not in top(c.js, "licenceMasterCard"):
        bad.append("master card has no id")
    tabs = re.search(r'\["emploi", "Emploi et métiers", `(.*?)`\]', c.js, re.S)
    if not tabs or not re.search(r"\$\{lmJobsHint\(d\.licence_master\)\}\s*\$\{metiersCard\(d\.metiers\)\}", tabs.group(1)):
        bad.append("jobs tab: no line right above the jobs card (audit 7 round 2)")
    if "Les métiers ci-dessous sont ceux de la licence seule." not in (o[0] if o else ""):
        bad.append("the line does not say the jobs below are the licence's alone")
    if '["reussite", "Réussir et poursuivre"' not in c.js:
        bad.append("no reussite tab")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------ LS9 apprentice
@check("LS9 apprentice pay table first")
def ls9(c: Ctx):
    o = {"source": "https://www.service-public.gouv.fr/particuliers/vosdroits/F2918", "titre": "Salaire minimum", "ages": ["16-17 ans"],
         "annees": [{"annee": "1re année", "cellules": [["27 % du Smic"]]}], "contrat": ["PHRASE-CONTRAT"], "notes": ["NOTE"], "verifie": "1er"}
    try:
        h = node(defs(c.js, ["esc", "SP_HOST", "appOfficiel"]) + "\nprocess.stdout.write(JSON.stringify(appOfficiel(IN, false)));", o)
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {e}"
    bad = []
    if not (0 <= h.find("app-grille") < h.find("PHRASE-CONTRAT")):
        bad.append("contract before the table")
    summ = re.search(r"<summary>(.*?)</summary>", h)
    if not summ or not summ.group(1).startswith("Salaire minimum"):
        bad.append(("summary", summ and summ.group(1)))
    if "27 % du Smic" not in h:
        bad.append("table lost")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------ LS10 save bar
@check("LS10 the sticky save bar holds the button alone")
def ls10(c: Ctx):
    bad = []
    line = next((ln for ln in c.js.splitlines() if ln.startswith("const PF_SAVE = ")), "")
    bar = re.search(r'<div class="card pf-saved">(.*?)</div>', line)
    if not bar or re.sub(r"<button[^>]*>[^<]*</button>", "", bar.group(1)).strip():
        bad.append(("bar", bar and bar.group(1)))
    if "Vérifiez chaque champ" not in line.split('<div class="card pf-saved">')[0]:
        bad.append("hint not above the bar")
    if not re.search(r"@media \(max-width: 720px\) \{ \.pf-saved \{ bottom: calc\(80px \+ env\(safe-area-inset-bottom\)\)", c.css):
        bad.append("bar not lifted over the phone tab bar")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------ LS11 mutation
def _js_mut(js: str, old: str, new: str) -> str:
    assert js.count(old) >= 1, old
    return js.replace(old, new, 1)


def mutants(js: str, css: str):
    yield "LS1", "a side looked up raw", dict(js=_js_mut(js, 'SHORT[key(t)] || t.replace', 'SHORT[t] || t.replace'))
    yield "LS1", "pairs joined with &", dict(js=_js_mut(js, '}).join(" + "); };', '}).join(" & "); };'))
    yield "LS1", "twin left behind", dict(seo_rp=lambda x: x)
    yield "LS2", "st not read as saint", dict(js=_js_mut(js, '.replace(/\\bst\\b/g, "saint")', ''))
    yield "LS2", "a near name accepted", dict(js=_js_mut(js, "if (lieuKey(label) === k ||", "if (lieuKey(label).startsWith(k) ||"))
    yield "LS3", "raw Inserjeunes label", dict(js=_js_mut(js, "${esc(ijLabel(r.libelle_formation, x.titre))}", "${esc(r.libelle_formation)}"))
    yield "LS3", "option row given the page title", dict(js=_js_mut(js, "titre && ijKey(titre) === ijKey(lib) ?", "titre ?"))
    yield "LS3", "a cell without its label", dict(js=_js_mut(js, '<td class="num" data-label="En emploi 6 mois après">', '<td class="num">'))
    yield "LS4", "mention sans mention back", dict(js=_js_mut(js, '"bac au rattrapage" : v.mention === "sansmention" ? "sans mention" : `mention', '"bac au rattrapage" : `mention'))
    yield "LS4", "profile line says it again", dict(js=_js_mut(js, '"bac au rattrapage" : p.mention === "sansmention" ? "sans mention" : MENTION_SHORT', '"bac au rattrapage" : MENTION_SHORT'))
    yield "LS5", "Autre formation printed", dict(js=_js_mut(js, 'if (!v || !v.fili || v.fili === "Autre formation") return "";', 'if (!v || !v.fili) return "";'))
    yield "LS5", "type unescaped", dict(js=_js_mut(js, '? "" : `${esc(t)} · `;', '? "" : `${t} · `;'))
    yield "LS6", "12 months typed again", dict(js=_js_mut(js, "(durée de conservation indiquée sur cette page)", ", au bout de 12 mois"))
    yield "LS7", "zone tile without the help", dict(js=_js_mut(js, "if (small) el.title = SMALL_COHORT_HELP;", ""))
    yield "LS7", "adjusted rate unnamed", dict(js=_js_mut(js, ", le taux d'accès officiel de la formation ajusté à cette part", ""))
    yield "LS8", "jobs counted twice", dict(js=_js_mut(js, "if (e && e.id && !seen.has(e.id)) seen.set(e.id, e);", "if (e && e.id) seen.set(e.id + \"#\" + seen.size, e);"))
    yield "LS8", "card id dropped", dict(js=_js_mut(js, '<div class="card" id="lm-card">', '<div class="card">'))
    yield "LS9", "contract first again", dict(js=_js_mut(js, '<div class="grille-officielle">\n', '<div class="grille-officielle">\n    ${(o.contrat || []).map((x) => `<p>« ${esc(x)} »</p>`).join("")}\n'))
    yield "LS10", "hint back in the bar", dict(js=_js_mut(js, '<button class="primary">Enregistrer mon profil</button></div>', '<button class="primary">Enregistrer mon profil</button><span>Vérifiez</span></div>'))
    yield "LS10", "bar over the tab bar", dict(css=css.replace("bottom: calc(80px + env(safe-area-inset-bottom))", "bottom: 8px"))


@check("LS11 mutation test")
def ls11(c: Ctx):
    missed = []
    n = 0
    for target, name, kw in mutants(c.js, c.css):
        n += 1
        m = Ctx(c.db, False, js=kw.get("js", c.js), css=kw.get("css", c.css), seo_rp=kw.get("seo_rp"))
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
