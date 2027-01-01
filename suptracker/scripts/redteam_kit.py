"""Red team of sprint 6, PR 6.1 (28 December 2026): the class kit a teacher can use without having met the site before.

KC1 one source: before, one line read aloud, after and the school's lines are on the app's kit and on /kit, whole and escaped, in the
    order of a session; the student sheet ends with three lines to write on
KC2 the two invented students' lists (--real, through /api/voeux as the page reads them): every formation on the newest map, a sécurité,
    a cible and an ambitieux in each, a solid sécurité in one of the two at least (the kit asks which), a specialty of bac pro the site knows
KC3 the school's lines say what the privacy page says, sentence by sentence; nothing more reassuring than it
KC4 Parcoursup's own simulator: one sentence, three pages, and the official calendar names the tool
KC5 plain French: sentences of at most 30 words, vous, never a chance, no figure
KC6 mutants: each seeded bug is caught
KC8 (sprint 13.4) two addresses, each named with its use; the answer to « which list has a solid sécurité » once, in the teacher's part; the
    sentence about the access rate in the plan, never on the pupil's sheet
KC7 (--browser) the student sheet of each session prints on ONE A4 page, its name line written on paper and absent from the screen
"""
from __future__ import annotations

import argparse
import csv
import html as H
import json
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from suptracker import chiffres as CH  # noqa: E402
from suptracker import kit as KIT  # noqa: E402
from suptracker import legal as L  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
CALENDRIER = ROOT / "data" / "calendrier" / "calendrier-parcoursup-2027-805_0.pdf.txt"
DB = ROOT / "data" / "suptracker.duckdb"
LISTES = ("KIT_AVANT", "KIT_APRES", "KIT_ETAB")
CHECKS = []


def check(nom):
    def deco(f):
        CHECKS.append((nom, f))
        return f
    return deco


class Ctx:
    def __init__(self, db: Path = DB, real: bool = False):
        self.js = APP.read_text(encoding="utf-8")
        self.db, self.real = db, real and db.exists()


def lire(js: str) -> tuple[dict, str]:
    """The kit's literals and the public page, read from a given page code."""
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "app.js"
        p.write_text(js, encoding="utf-8")
        return KIT.kit(p), KIT.body(p)


def vue(js: str) -> str:
    i = js.index("async function viewKit(")
    return js[i:js.index("\n}\n", i)]


def propre(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", H.unescape(t)))


# ------------------------------------------------------------------------------------------------ KC1
def source(js: str) -> list:
    k, body = lire(js)
    v, bad = vue(js), []
    for nom in LISTES:
        if len(k[nom]) < 4:
            bad.append((nom, "short"))
        bad += [("/kit", nom, x[:40]) for x in k[nom] if f"<li>{H.escape(x)}</li>" not in body]
        if f"${{{nom}.map((x) => `<li>${{esc(x)}}</li>`).join(\"\")}}" not in v:
            bad.append(("app", nom))
    if len(k["KIT_LIRE"]) != 3 or any(f"<li><strong>{H.escape(t)}.</strong> {H.escape(x)}</li>" not in body for t, x in k["KIT_LIRE"]):
        bad.append("three sentences")
    if "${KIT_LIRE.map(([t, x]) => `<li><strong>${esc(t)}.</strong> ${esc(x)}</li>`).join(\"\")}" not in v:
        bad.append("three sentences in the app")
    for titres, page in ((["Avant la séance", "S.titre", "Lire une ligne de la liste en trois phrases", "Points de vigilance", "Après la séance", "Pour votre établissement", "Fiche élève"], v),
                         (["Avant la séance", "Avant l&#x27;ouverture", "Lire une ligne de la liste en trois phrases", "Points de vigilance", "Après la séance", "Pour votre établissement"], body)):
        pos = [page.find(f"<h2>{t}" if t != "S.titre" else "<h2>${esc(S.titre)") for t in titres]
        if -1 in pos or pos != sorted(pos):
            bad.append(("order", pos))
    sheet = v[v.index("kit-sheet"):]
    ul = re.search(r'<ul class="kit-lignes">(.*?)</ul>', sheet)
    if not ul or ul.group(1) != "${S.lignes.map((x) => `<li>${esc(x)}</li>`).join(\"\")}":
        bad.append("three lines to write")
    if '<p class="print-only kit-nom">Nom et classe :</p>' not in sheet or "<input" in sheet:       # on paper only: nobody types a name on the site
        bad.append("no name on the paper, or a name asked on the site")
    for cle, s in k["KIT_SESSIONS"].items():        # one set of lines a session, on both twins: after the last day to add a vœu, no sécurité to look for
        if len(s["lignes"]) != 3 or body.count("<ul>" + "".join(f"<li>{H.escape(x)}</li>" for x in s["lignes"]) + "</ul>") < 1:
            bad.append((cle, "lines to write"))
        if ("sécurité" in " ".join(s["lignes"])) == (cle in ("confirmer", "reponses")):
            bad.append((cle, "lines of another period"))
    if 'qrSvg(`${site}kit`' not in v or "${esc(site)}kit</strong>" not in v:
        bad.append("the paper has no address of the kit")
    return bad


@check("KC1 one source: before, one line, after, the school; three lines to write; the kit's address on paper")
def kc1(c: Ctx):
    bad = source(c.js)
    return not bad, f"problems {bad[:5]}"


# ------------------------------------------------------------------------------------------------ KC2
def listes(js: str) -> list:
    m = re.search(r"^const KIT_LISTES = (\[.*?^\]);", js, flags=re.M | re.S)
    return json.loads(re.sub(r",\s*\]", "]", m.group(1)))


def reponse(js: str) -> str:
    return re.search(r'^const KIT_REPONSE = "(.*)";$', js, flags=re.M).group(1)


def lecture(js: str, client) -> list:
    bad, series, solides, moins = [], [], [], []
    if "KIT_LISTES.map(([t, h]) => `<a href=\"${esc(h)}\">" not in vue(js):
        bad.append("the kit does not link the lists")
    for nom, href in listes(js):
        ids, q = re.fullmatch(r"#/liste/([\d,]+)/(.+)", href).groups()
        p = {k: v[0] for k, v in parse_qs(q).items()}
        series.append(p["s"])
        body = f"ids={ids}&serie={p['s']}&mention={p['m']}" + (f"&spe1={p['a']}&spe2={p['b']}" if p["s"] == "bg" else f"&voie={p['v']}")
        r = client.post("/api/voeux", json={"params": body})
        if r.status_code != 200:
            bad.append((nom, r.status_code))
            continue
        vx = r.json()["voeux"]
        if len(vx) != 4 or any(v.get("status") != "ok" or v.get("absente_carte") for v in vx):
            bad.append((nom, "a formation off the map"))
        z = [v.get("zone") for v in vx]
        if not {"securite", "cible", "ambitieux"} <= set(z):
            bad.append((nom, "zones", z))
        for v in vx:
            if v.get("zone") == "securite":
                (solides if v.get("fiabilite") == "forte" and not v.get("uncertain") else moins).append((p["s"], v))
        if p["s"] == "bp":
            voies = {x["code"]: x["label"] for x in client.get("/api/journey/vocab").json()["voies"]["bp"]}
            if p["v"] not in voies:
                bad.append((nom, "unknown specialty"))
    if series != ["bg", "bp"]:
        bad.append(("series", series))
    # the kit says that ONE of the two lists has a solid sécurité, and names it to the teacher: read again on the data
    dit = reponse(js)
    if [(s, v["filiere"], v["ville"], v["etablissement"]) for s, v in solides] != [("bp", "Electrotechnique", "Lens", "Lycée Auguste Behal")] \
            or "BTS Électrotechnique du lycée Auguste Béhal, à Lens" not in dit or "liste du bac professionnel" not in dit:
        bad.append(("the answer given to the teacher", [(s, v["filiere"], v["etablissement"]) for s, v in solides]))
    if [(s, v["filiere"], v["ville"], v["fiabilite"], 80 <= v["rapport"]["taux"] < 85) for s, v in moins] != [("bg", "Economie", "Saint-Etienne", "moyenne", True)] \
            or "licence Économie de Saint-Étienne" not in dit or "trop près de la limite" not in dit or "Sa fiabilité est moyenne" not in dit:
        bad.append(("why the other list's sécurité is not solid", [(s, v["filiere"], v["fiabilite"]) for s, v in moins]))
    return bad


@check("KC2 (--real) the two example lists: on the map, the three zones each, a solid sécurité to find")
def kc2(c: Ctx):
    if not c.real:
        bad = [] if [h.split("s=")[1][:2] for _, h in listes(c.js)] == ["bg", "bp"] else ["series"]
        return not bad, f"without the data; problems {bad}"
    from starlette.testclient import TestClient
    from suptracker import api
    bad = lecture(c.js, TestClient(api.app))
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------ KC3
# each promise made to the school, and the words of the privacy page that carry it
APPUIS = [
    ("gratuit, sans compte et sans publicité", ["sans compte, sans cookie et sans publicité"]),
    ("restent dans son navigateur", ["uniquement dans votre navigateur"]),
    ("quand l'onglet se ferme", ["s'effacent quand vous le fermez"]),
    ("sans nom ni identifiant", ["sans aucun identifiant"]),
    ("Il ne les conserve pas", ["ne les conserve pas"]),
    ("L'hébergeur, lui, peut garder brièvement l'adresse IP et l'adresse demandée", ["reçoit l'adresse IP et la page demandée à chaque visite et peut les garder brièvement"]),
    ("Celle-ci peut contenir le bac, les spécialités, la mention et l'académie, jamais la liste", ["peut aussi garder ces adresses, avec l'adresse IP, brièvement dans ses journaux techniques",
                                                                                                "figurent donc pas dans les journaux techniques de l'hébergeur"]),
    ("sans cookie et sans enregistrer d'adresse IP", ["sans cookie", "Aucune adresse IP et aucun identifiant de navigateur n'est enregistré"]),
    ("Les recherches tapées sont comptées aussi", ["Il compte les recherches tapées"]),
]


def confiance(js: str, page: str) -> list:
    k, _ = lire(js)
    dit, bad = " ".join(k["KIT_ETAB"]), []
    for promesse, appuis in APPUIS:
        if promesse not in dit:
            bad.append(("not said", promesse))
        bad += [("not in the privacy page", a) for a in appuis if a not in page]
    if re.search(r"anonym|aucune donnée|totalement|garanti", dit, flags=re.I):
        bad.append("more than the privacy page says")
    v = vue(js)
    if not all(x in v for x in ("#/info/confidentialite", "#/info/mentions-legales", "#/info/contact")):
        bad.append("links")
    return bad


@check("KC3 the school's lines: each one carried by the privacy page, nothing more")
def kc3(c: Ctx):
    bad = confiance(c.js, propre(L.confidentialite()))
    return not bad, f"{len(APPUIS)} promises; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------ KC4
def simulateur(js: str, officiel: str, chiffres: str) -> list:
    k, body = lire(js)
    s, bad = k["KIT_SIMULATEUR"], []
    if "chaque formation" in s or "beaucoup de formations, mais pas pour tous les bacs" not in s:
        bad.append("said to be on every fiche")
    if "simulateur" not in s or "fait foi" not in s:
        bad.append("sentence")
    i = js.index("function viewAccompagner(")
    if "${esc(KIT_SIMULATEUR)}" not in js[i:js.index("\n}\n", i)] or "${esc(KIT_SIMULATEUR)}" not in vue(js):
        bad.append("app")
    if H.escape(s) not in body or H.escape(s) not in chiffres:
        bad.append("public pages")
    if "“simulateur” des admissions" not in officiel or "sur la fiche formation" not in officiel:      # two columns: the sentence is cut
        bad.append("the official calendar does not name it")
    return bad


@check("KC4 Parcoursup's simulator: one sentence on three pages, named by the official calendar")
def kc4(c: Ctx):
    bad = simulateur(c.js, CALENDRIER.read_text(encoding="utf-8"), CH.page())
    if c.real:                                       # the harvest of the fiches says where the tool is: many formations, not all, less for a bac pro
        with open(ROOT / "data" / "fiches" / "profil" / "profil.csv", encoding="utf-8", newline="") as f:
            lignes = [r for r in csv.DictReader(f)]
        an = max(r["annee"] for r in lignes)
        tous, avec = {r["cod_aff_form"] for r in lignes if r["annee"] == an}, {r["cod_aff_form"] for r in lignes if r["annee"] == an and r["simulateur"] == "oui"}
        if not 0.5 < len(avec) / len(tous) < 0.98:
            bad.append(("the sentence no longer fits", len(avec), len(tous)))
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------ KC5
def langue(js: str) -> list:
    k, _ = lire(js)
    textes = [reponse(js)] + [x for n in LISTES for x in k[n]] + [x for _, x in k["KIT_LIRE"]] + [k["KIT_SIMULATEUR"]]
    bad = []
    for t in textes:
        for ph in re.split(r"(?<=[.!?])\s+", t):
            if len(re.findall(r"[\w'’-]+", ph)) > 30:
                bad.append(("long", ph[:50]))
        if re.search(r"\btu\b|\bton\b|\btes\b|chances? d|probabilit|doublette|\d\s?%", t, flags=re.I):
            bad.append(("word", t[:50]))
    lire_ = dict(k["KIT_LIRE"])
    if "que si aucun chiffre récent n'existe pour ce bac, ou s'il montre que l'accès a baissé depuis" not in lire_.get("Le chiffre du profil", ""):
        bad.append("when the all-candidates rate decides")        # journey, source « tous »: the last resort, or a recent fall (formation 7307)
    fiab = lire_.get("La fiabilité", "")
    if any(x not in fiab for x in ("peu d'élèves de ce bac y sont entrés", "trop près d'une limite", "hésitent", "n'est solide qu'avec une fiabilité forte")):
        bad.append("the reasons of the reliability")              # = app.js FIAB_HELP
    return bad


@check("KC5 plain French: 30 words at most, vous, never a chance, no figure")
def kc5(c: Ctx):
    bad = langue(c.js)
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------ KC8
def adresses(js: str) -> list:
    k, body = lire(js)
    v, bad = vue(js), []
    i = v.index('kit-sheet"')
    prof, eleve = v[:i], v[i:]
    m = re.search(r"^const kitAdresses = (.*)$", js, flags=re.M).group(1)
    if "Sur un téléphone :</strong> <span>${esc(site)}</span>${qr}<" not in m or "Sur un ordinateur de la salle :</strong> <span>${esc(site)}#/classe</span>" not in m:
        bad.append("an address without its use")
    if "${kitAdresses(site)}" not in prof or '${kitAdresses(site, " ou ce QR code")}' not in eleve or 'qrSvg(site, "QR code de l\'adresse de SupCompass")' not in v:
        bad.append("the two addresses on both parts")
    if not any("Pour les téléphones : l'adresse du site." in x and "suivie de « #/classe »" in x for x in k["KIT_AVANT"]):
        bad.append("« Avant la séance » does not tell the two apart")
    if v.count("${esc(KIT_REPONSE)}") != 1 or "${esc(KIT_REPONSE)}" not in prof or js.count("KIT_REPONSE") != 2 or "Béhal" in body or "une seule des deux listes a une sécurité solide" not in prof:
        bad.append("the answer anywhere but in the teacher's part")
    phrase = "xpliquez ce que mesure un taux d'accès"
    plan = [c for c, s in k["KIT_SESSIONS"].items() if any(phrase in x for _, _, x in s["steps"])]
    if phrase in eleve or plan != ["decouvrir", "voeux", "confirmer"] or any(phrase in x for s in k["KIT_SESSIONS"].values() for x in s["actions"] + s["check"]):
        bad.append(("the teacher's sentence", plan))
    return bad


@check("KC8 two addresses with their use, the answer for the teacher only, the access rate explained in the plan")
def kc8(c: Ctx):
    bad = adresses(c.js)
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------ KC6
MUTANTS = [
    ("source", "before dropped from the app", '${KIT_AVANT.map((x) => `<li>${esc(x)}</li>`).join("")}', ""),
    ("source", "a line unescaped", '${KIT_ETAB.map((x) => `<li>${esc(x)}</li>`', '${KIT_ETAB.map((x) => `<li>${x}</li>`'),
    ("source", "two sentences only", "${KIT_LIRE.map(", "${KIT_LIRE.slice(1).map("),
    ("source", "no line to write on", '<ul class="kit-lignes">${S.lignes.map(', '<ul class="kit-lignes">${[].map('),
    ("source", "sheets without a name", '<p class="print-only kit-nom">Nom et classe :</p>', ""),
    ("source", "a name typed on the site", 'kit-nom">Nom et classe :</p>', 'kit-nom">Nom et classe :</p><input>'),
    ("source", "June asks for a sécurité", '"Ma proposition, ou « en attente » :"', '"Mon vœu de sécurité solide, ou « à trouver » :"'),
    ("source", "March asks for a sécurité", '"Les vœux que je confirme :"', '"Mon vœu de sécurité solide, ou « à trouver » :"'),
    ("confiance", "what the logged address holds left out", " Celle-ci peut contenir le bac, les spécialités, la mention et l'académie, jamais la liste.", ""),
    ("simulateur", "on every fiche", "sur la fiche de beaucoup de formations, mais pas pour tous les bacs", "sur la fiche de chaque formation"),
    ("langue", "the threshold left out", "quand le taux est trop près d'une limite, ", ""),
    ("source", "no address on paper", "qrSvg(`${site}kit`", "qrSvg(site"),
    ("confiance", "« anonyme »", "Les visites sont comptées sans cookie", "Les visites sont anonymes, sans cookie"),
    ("confiance", "the host's logs forgotten", "  \"L'hébergeur, lui, peut garder brièvement", "  \"L'hébergeur ne garde jamais"),
    ("simulateur", "the fiche no longer prevails", "En cas d'écart, la fiche Parcoursup fait foi.\";", "\";"),
    ("simulateur", "gone from the adults' page", "<p>${esc(KIT_SIMULATEUR)}</p></section>", "</section>"),
    ("langue", "a chance", "elle résume les résultats passés", "elle donne les chances d'admission, d'après les résultats passés"),
    ("adresses", "the phones sent to the class link", "Sur un téléphone :</strong> <span>${esc(site)}</span>", "Sur un téléphone :</strong> <span>${esc(site)}#/classe</span>"),
    ("adresses", "one address on the sheet", '    ${kitAdresses(site, " ou ce QR code")}\n', ""),
    ("adresses", "the answer on the pupil's sheet", '<h3>Trois choses à faire</h3>', '<p>${esc(KIT_REPONSE)}</p><h3>Trois choses à faire</h3>'),
    ("adresses", "both lists said to have one", "une seule des deux listes a une sécurité solide. Laquelle, et pourquoi ?", "cherchez une sécurité solide dans les deux listes."),
    ("adresses", "the teacher's sentence back on the sheet", "le site n'affiche pas de zone. Vérifiez", "le site n'affiche pas de zone. Expliquez ce que mesure un taux d'accès. Vérifiez"),
    ("adresses", "the sentence lost from a session", "Hors terminale, expliquez ce que mesure un taux d'accès. L'élève compare", "Hors terminale, l'élève compare"),
    ("langue", "the last resort denied", "Il ne sert à la zone que si aucun chiffre récent n'existe pour ce bac, ou s'il montre que l'accès a baissé depuis", "Il ne décide pas de la zone"),
]


@check("KC6 mutants: each seeded bug is caught")
def kc6(c: Ctx):
    page, off, manque = propre(L.confidentialite()), CALENDRIER.read_text(encoding="utf-8"), []
    juges = {"source": source, "confiance": lambda js: confiance(js, page), "simulateur": lambda js: simulateur(js, off, CH.page()), "langue": langue, "adresses": adresses}
    lots = [(q, n, a, b) for q, n, a, b in MUTANTS]
    if c.real:
        from starlette.testclient import TestClient
        from suptracker import api
        cl = TestClient(api.app)
        juges["lecture"] = lambda js: lecture(js, cl)
        lots += [("lecture", "no solid sécurité", "#/liste/7377,", "#/liste/6834,"), ("lecture", "another answer given", "du lycée Auguste Béhal, à Lens", "du lycée César Baggio, à Lille"), ("lecture", "a specialty nobody has", "v=metiers+de+l+electricite", "v=metiers+de+l+electricitee")]
    for quoi, nom, a, b in lots:
        if c.js.count(a) != 1:
            manque.append(f"{nom} (anchor {c.js.count(a)})")
            continue
        try:
            bad = juges[quoi](c.js.replace(a, b))
        except Exception as e:  # noqa: BLE001
            bad = [repr(e)]
        if not bad:
            manque.append(nom)
    return not manque, f"{len(lots) - len(manque)}/{len(lots)} caught; missed {manque}"


SHEET_MAX = 0.95    # at least 5 % of the page free: another Chromium lays the sheet out a little longer
PRINT = r"""
const { chromium } = require("playwright");
(async () => {
  const b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 1280, height: 900 } })).newPage(), out = {}, errs = [];
  p.on("pageerror", (e) => errs.push(String(e)));
  await p.goto(process.argv[1] + "/#/kit");
  for (const k of ["decouvrir", "voeux", "confirmer", "reponses"]) {
    await p.locator(`[data-kit="${k}"]`).first().click(); await p.waitForSelector("#kit-qr svg"); await p.waitForTimeout(400);
    const ecran = await p.locator(".kit-nom").isVisible();
    await p.emulateMedia({ media: "print" });
    const seuls = await p.$$eval("#view .card h2, #view .card h3", (x) => x.filter((e) => getComputedStyle(e).breakAfter !== "avoid").map((e) => e.textContent.trim()));      // a title left alone at the bottom of a sheet
    await p.evaluate(() => document.body.classList.add("print-sheet-only"));
    const pdf = await p.pdf({ format: "A4" }), nom = await p.locator(".kit-nom").isVisible();
    await p.setViewportSize({ width: 733, height: 400 });
    const fill = await p.$eval(".kit-sheet", (e) => e.getBoundingClientRect().height) / 1069;
    await p.setViewportSize({ width: 1280, height: 900 }); await p.emulateMedia({ media: "screen" }); await p.evaluate(() => document.body.classList.remove("print-sheet-only"));
    out[k] = [(pdf.toString("latin1").match(/\/Type\s*\/Page[^s]/g) || []).length, Math.round(fill * 1000) / 1000, ecran, nom, seuls];
  }
  console.log(JSON.stringify({ out, errs })); await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


@check("KC7 (--browser): the student sheet of each session on ONE A4 page, the name line on paper only")
def kc7(c: Ctx):
    if not c.browser:
        return True, "skipped: --browser"
    from redteam_focus_page import Serveur
    with Serveur() as base:
        r = nodefile.run(["node", "-e", PRINT, base], capture_output=True, text=True, timeout=200)
    if r.returncode:
        return False, r.stderr[-300:]
    d = json.loads(r.stdout)
    bad = [(k, v) for k, v in d["out"].items() if v[0] != 1 or v[1] > SHEET_MAX or v[2] or not v[3] or v[4]] + d["errs"][:2]
    return not bad and len(d["out"]) == 4, f"{ {k: v[:4] for k, v in d['out'].items()} }; problems {bad[:4]}"


def run(db: Path = DB, real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c, out = Ctx(db, real), []
    c.browser = browser
    for nom, f in CHECKS:
        if checks and nom.split()[0] not in checks:
            continue
        try:
            ok, d = f(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"crash {type(e).__name__}: {e}"
        out.append({"check": nom, "ok": bool(ok), "detail": d})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    ap.add_argument("--db", type=Path, default=DB)
    a = ap.parse_args()
    res = run(a.db, a.real, a.browser, set(filter(None, a.checks.split(","))) or None)
    for x in res:
        print("PASS" if x["ok"] else "FAIL", x["check"], "\n      ", str(x["detail"])[:900])
    sys.exit(0 if all(x["ok"] for x in res) else 1)
