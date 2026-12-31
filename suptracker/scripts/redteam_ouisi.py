"""Red team of « oui, si » explained by SupCompass (owner, 29 December 2026, « Texte validé »).

    python scripts/redteam_ouisi.py [--real] [--browser] [--db data/suptracker.duckdb]

OS1 the owner's words: the box of « Après le 1er juin » (run in Node) and the two glossary entries, word for word, bold and links included;
    a new name for the answer goes on the line glossary.OUI_SI and in the three sentences of app.js (OS4), and is approved here (`NOM`,
    the one line of this file to change)
OS2 every claim is still held by the official texts and the fiches kept in the repository, read here without the site's code: the calendar
    (every version), service-public F2861, the three fiches the text cites, the other campus said by Aix-Marseille alone, the fiches that
    say nothing (« le plus souvent »)
OS3 the box only under the quotes it points to: nothing without F2861; last of its card; hostile names and addresses; a link that cannot be
    read leaves its words; the server's answer on crafted rows
OS4 one name: « oui, si » is written the same way wherever a student reads it, at the places listed here; the glossary finds it as it is typed,
    and still does under a new name, by the former name (searched, never displayed) and by the new one;
    no other sentence says that an admission proposal is « refusée »
OS5 wiring and docs
OS6 (--browser) light and dark, 1280, 360 and 320 px: the box and its words seen, no sideways scroll, contrast, links inside their sentence (so
    not held to 44 px) and none covered; nothing without F2861; 0 JS error
OS7 every seeded bug is caught by OS1 to OS5
OS8 (--browser) every seeded bug is caught by OS6, in the browser
"""
from __future__ import annotations

import argparse
import ast
import copy
import csv
import gzip
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unicodedata
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import jstext  # noqa: E402
import memoire  # noqa: E402  (CLAUDE.md, the rules and the decisions journal)
import redteam_apresjuin as AJ  # noqa: E402  (the page's stand-ins in Node)
import redteam_clavier_tel as K  # noqa: E402  (the server of the browser checks)
import redteam_robustesse as RB  # noqa: E402

csv.field_size_limit(10**9)
FICHES, STATIC = ROOT / "data" / "fiches", ROOT / "suptracker" / "static"
CHECKS: list = []
HOSTILE = '<img src=x onerror=alert(1)>"\''

# ------------------------------------------------------------------ what the owner approved, copied by hand from the text he read
NOM = "« oui, si »"                      # the name he read; another one is his to approve
ANCIEN = "Réponse « oui, si »"           # what the glossary's search keeps, whatever the name; never displayed
CAL_URL = "https://www.parcoursup.gouv.fr/sites/default/files/database/documents/2026-10/calendrier-parcoursup-2027-805_1.pdf"
SP_URL = "https://www.service-public.gouv.fr/particuliers/vosdroits/F2861"
BLOC = [
    f"**La réponse {NOM}**",
    "Explication de SupCompass",
    "C'est une proposition d'admission, comme un « oui » : les règles citées plus haut s'appliquent. La formation vous admet à condition de suivre un accompagnement, par exemple des cours de remise à niveau.",
    "**Si vous acceptez**, vous acceptez aussi cet accompagnement. Des formations écrivent clairement qu'il est obligatoire. Parfois, la licence dure 4 ans au lieu de 3 : une année de plus. Dans des licences d'Aix-Marseille, vos cours peuvent aussi avoir lieu sur un autre campus que celui que vous avez choisi.",
    "**Si vous renoncez**, vous perdez cette proposition.",
    "**Notre conseil :** lisez la proposition dans votre dossier Parcoursup, car, le plus souvent, la fiche de la formation n'en parle pas. Demandez à la formation ce qui n'est pas clair : contenu, durée, lieu, possibilité de changer ensuite. Répondez dans les délais.",
    "Sources : [calendrier Parcoursup](CAL) ; [service-public.gouv.fr](F2861) ; fiches [Chimie, Avignon](20394), [Chimie, Aix-Marseille](39155) et [Chimie, Orléans](39185). Chaque fiche ne parle que de sa formation. Parcoursup fait foi.",
]
GLOSSAIRE = {
    "oui_si": (f"Réponse {NOM}", "Une proposition d'admission à condition de suivre un accompagnement, par exemple des cours de remise à niveau. Dans certaines formations, les études durent alors un an de plus. Lisez la proposition dans votre dossier Parcoursup avant de répondre."),
    "proposition": ("Proposition d'admission", f"Une réponse « oui » ou {NOM} d'une formation à un vœu. Vous pouvez l'accepter ou y renoncer. Les admis sont ceux qui ont accepté."),
}
CITEES = {"20394": "Avignon", "39155": "Aix-Marseille", "39185": "Orléans"}


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path | None = None, real: bool = False, browser: bool = False):
        self.db = Path(db) if db and Path(db).exists() else None
        self.real, self.browser = real and self.db is not None, browser
        self.src = {p.name: p.read_text(encoding="utf-8") for p in apitext.fichiers()}
        self.js, self.css = (STATIC / "app.js").read_text(encoding="utf-8"), (STATIC / "style.css").read_text(encoding="utf-8")
        self.pages = {n: (STATIC / n).read_text(encoding="utf-8") for n in ("stats.js", "entree.js", "index.html")}
        self.readme, self.memoire = (ROOT / "README.md").read_text(encoding="utf-8"), memoire.texte()
        self.durations = (ROOT / "tests" / "durations.json").read_text(encoding="utf-8")
        self.officiel = officiel()


def module(c: Ctx, nom: str):
    m = types.ModuleType(f"suptracker.{nom}_os")
    m.__package__, m.__file__ = "suptracker", str(ROOT / "suptracker" / f"{nom}.py")
    exec(compile(c.src[f"{nom}.py"], m.__file__, "exec"), m.__dict__)  # noqa: S102  (our own source, mutated in memory)
    return m


# ------------------------------------------------------------------ the page, in Node
NOMS = tuple(dict.fromkeys(AJ.PAGE_NAMES + ("ficheLink", "ajOuiSi")))


def fiche_url(cod: str) -> str:
    return f"https://dossierappel.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod={cod}&typeBac=0&originePc=0"


def donnees(nom: str = NOM) -> dict:
    return {"nom": nom, "calendrier": CAL_URL, "fiches": {k: fiche_url(k) for k in CITEES}}


def reponses() -> dict:
    return {"titre": "Études supérieures", "verifie": "6 novembre 2026", "source": SP_URL, "intro": "INTRO :",
            "reponses": ["Proposition d'admission", "En attente d'une place", "Refus"],
            "situations": ["Si vous recevez une seule proposition d'admission, vous pouvez accepter ou renoncer."],
            "inscription": {"titre": "3e étape", "texte": ["Après avoir accepté."]}}


def cas(rep, oui) -> dict:
    return AJ.page_case(ids=[], list=None, page={"reponses": rep, "ouisi": oui})


def pages(js: str, cases: list[dict]) -> list[str]:
    parts = [RB.top(js, n) for n in NOMS]
    if not all(parts):
        raise ValueError(f"missing {[n for n, p in zip(NOMS, parts) if not p]}")
    prog = AJ.PAGE_STUB + "\n".join(parts)
    return RB.node(prog + jstext.titre_defs(js, prog) + "\n" + AJ.PAGE_PROG, {"cases": cases})


def boite(page: str) -> str | None:
    """The box alone, up to its own closing tag (it holds no other <div>)."""
    m = re.search(r'<div class="[^"]*\baj-ouisi\b[^"]*">(.*?)</div>', page, re.S)
    return m.group(1) if m else None


def marque(h: str, liens: dict[str, str]) -> list[str]:
    """The box as the owner's text is written: one line per block, **bold**, [words](source); the site's ↗ and hard spaces are not words."""
    def lien(m):
        a, t = m.group(1), m.group(2)
        url = html.unescape(re.search(r'href="([^"]*)"', a).group(1))
        ok = 'target="_blank"' in a and 'rel="noopener"' in a
        return f"[{re.sub(r'(&nbsp;| )↗$', '', t)}]({liens.get(url, url) if ok else 'opens in this tab'})"
    h = re.sub(r"<a ([^>]*)>(.*?)</a>", lien, h, flags=re.S)
    h = re.sub(r"</?(?:strong|h3)>", "**", h)
    h = re.sub(r"</?em>", "", h)
    return [" ".join(html.unescape(x).replace("\u00a0", " ").split()) for x in re.split(r"</p>|\n", re.sub(r"<p[^>]*>", "", h)) if x.strip()]


@check("OS1 the owner's words, word for word: the box of « Après le 1er juin », its bold words and its links, and the two glossary entries")
def os1(c: Ctx):
    bad, g = [], module(c, "glossary")
    if g.OUI_SI != NOM:
        bad.append(("a name the owner did not approve here", g.OUI_SI))
    for k, (terme, texte) in GLOSSAIRE.items():
        if g.GLOSSARY.get(k, ("", ""))[:2] != (terme, texte):
            bad.append((k, g.GLOSSARY.get(k)))
    ordre = [x["terme"] for x in g.as_list()]
    if not any(x["key"] == "oui_si" and x["definition"] == GLOSSAIRE["oui_si"][1] and x["methode"] is None for x in g.as_list()):
        bad.append("not served with the glossary")
    if ordre != sorted(ordre, key=lambda t: "".join(x for x in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(x))):
        bad.append("the order of the words")
    if not shutil.which("node"):
        return not bad, f"node absent: the box not run; problems {bad[:3]}"
    p = pages(c.js, [cas(reponses(), donnees()), cas(reponses(), donnees("« oui, si » (ou « nouveau nom »)"))])
    h = boite(p[0])
    vu = marque(h, {CAL_URL: "CAL", SP_URL: "F2861", **{fiche_url(k): k for k in CITEES}}) if h else []
    bad += [("not the owner's words", v, a) for v, a in zip(vu + [""] * len(BLOC), BLOC) if v != a]
    if len(vu) != len(BLOC):
        bad.append(("lines", len(vu), len(BLOC)))
    if "<h3>La réponse « oui, si » (ou « nouveau nom »)</h3>" not in p[1]:
        bad.append("the name is typed in the page: a new one would need another line")
    return not bad, f"{len(vu)} lines, {len(GLOSSAIRE)} entries; problems {bad[:3]}"


# ------------------------------------------------------------------ OS2 the official texts, read here
OUISI = re.compile(r"\boui[\s\-,«»\"'’]*si\b", re.I)
FAUX = re.compile(r"\?\s*oui[\s,]*si\b", re.I)          # « fait pour vous ? Oui si vous aimez… »: a sentence, not an answer


def plat(s: str) -> str:
    s = "".join(x for x in unicodedata.normalize("NFKD", s.replace("’", "'").replace("→", " ").replace("œ", "oe")) if not unicodedata.combining(x))
    return re.sub(r"\b([cf]) (onsultez|aites)\b", r"\1\2", " ".join(s.lower().split())).replace("les propositions sur parcoursup.gouv.fr d'", "les propositions d'")


def officiel() -> dict:
    """The calendar, F2861 and what the fiches of the latest campaign say of the answer, from the files of the repository alone."""
    with gzip.open(FICHES / "textes.csv.gz", "rt", encoding="utf-8", newline="") as f:
        textes = {r["id"]: r["texte"] for r in csv.DictReader(f) if OUISI.search(r["texte"]) and not FAUX.search(r["texte"])}
    lignes = {n: list(csv.DictReader((FICHES / f"{n}.csv").open(encoding="utf-8", newline=""))) for n in ("attendus", "champs", "criteres")}
    derniere = max(int(r["session"]) for r in lignes["attendus"] if r["session"])
    lignes = {n: [r for r in ls if r["session"] == str(derniere)] for n, ls in lignes.items()}
    dits: dict = {}
    toutes = {r["cod_aff_form"] for r in lignes["attendus"]}
    for ls in lignes.values():
        for r in ls:
            for k, v in r.items():
                if k.endswith("_id") and v in textes:
                    dits.setdefault(r["cod_aff_form"], set()).add(textes[v])
    sp = ROOT / "data" / "aides" / "www.service-public.gouv.fr_particuliers_vosdroits_F2861.txt"
    return {"session": derniere, "fiches": len(toutes), "dits": {k: "\n".join(sorted(v)) for k, v in dits.items()},
            "calendriers": [p.read_text(encoding="utf-8") for p in sorted((ROOT / "data" / "calendrier").glob("*.pdf.txt"))],
            "f2861": sp.read_text(encoding="utf-8") if sp.exists() else ""}


@check("OS2 every claim is held by the calendar, service-public and the fiches of the latest campaign kept in the repository")
def os2(c: Ctx):
    o, bad = c.officiel, []
    d = {k: plat(v) for k, v in o["dits"].items()}
    cal = [plat(t) for t in o["calendriers"]]
    if not cal or not all("les propositions d'admission (oui ou oui-si)" in t and "consultez dans votre dossier" in t
                          and "vous devez repondre dans les delais a chaque proposition d'admission" in t for t in cal):
        bad.append("the calendar: a proposal, read in the file, answered in time")
    if "si vous recevez une seule proposition d'admission, vous pouvez accepter ou renoncer" not in plat(o["f2861"]):
        bad.append("F2861: accept or give up")
    if not re.search(r"inscrits sous condition \(\W*oui si\W*\)", d.get("20394", "")) or "enseignements de remediations (uer) obligatoires" not in d.get("20394", ""):
        bad.append("Avignon: under condition, catch-up lessons, compulsory")
    oblige = [k for k in ("20394", "39185", "31729") if re.search(r"obligat|impose", d.get(k, ""))]
    if len(oblige) < 2 or not re.search(r"oui si \(disp : obligation de suivre 20h de soutien", d.get("39185", "")):
        bad.append(("several fiches write that it is compulsory", oblige))
    if "la licence se fera en 4 ans au lieu de 3" not in d.get("39155", ""):
        bad.append("Aix-Marseille: 4 years instead of 3")
    if "finir sa licence en 3 ans" not in d.get("4185", ""):
        bad.append("« parfois »: no fiche keeps the three years any more")
    ailleurs = sorted(k for k, t in d.items() if re.search(r"pourront etre sur un autre site|site d'affectation peut differer", t))
    if "39155" not in ailleurs or len(ailleurs) < 2:
        bad.append(("another campus, in several licences", ailleurs))
    part = 100 * len(d) / o["fiches"] if o["fiches"] else 100
    if part >= 50 or o["fiches"] < 5000:
        bad.append(("« le plus souvent, la fiche n'en parle pas »", len(d), o["fiches"]))
    detail = ""
    if c.real:
        with duckdb.connect(str(c.db), read_only=True) as con:
            noms = {r[0]: r[1:] for r in con.execute("""SELECT cod_aff_form, arg_max(g_ea_lib_vx, session), arg_max(lib_for_voe_ins, session), arg_max(select_form, session)
                                                        FROM core.formation_year GROUP BY 1""").fetchall()}
        for cod, ville in CITEES.items():
            e, f, _ = noms.get(cod, ("", "", ""))
            if ville not in e or "Licence" not in f or "Chimie" not in f:
                bad.append(("the fiche named", cod, e, f))
        intrus = [(k, noms[k][0]) for k in ailleurs if k in noms and "Aix-Marseille" not in noms[k][0]]
        if intrus or not all("Licence" in noms[k][1] for k in ailleurs if k in noms):
            bad.append(("another campus elsewhere than in a licence of Aix-Marseille", intrus[:3]))
        detail = f"; {sum(k in noms for k in ailleurs)} of them named, all of Aix-Marseille"
    return not bad, f"campaign {o['session']}: {len(d)} fiches of {o['fiches']} speak of it ({part:.1f} %), another campus in {len(ailleurs)}{detail}; problems {bad[:4]}"


# ------------------------------------------------------------------ OS3 when and where
def serveur(c: Ctx) -> list:
    """`ouisi` on crafted rows: the latest campaign's address, one that is not a fiche dropped, the latest calendar."""
    bad, m = [], module(c, "apres_juin")
    m.GL = module(c, "glossary")
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core; CREATE TABLE core.formation_year (cod_aff_form VARCHAR, session INTEGER, fiche_url VARCHAR)")
    con.executemany("INSERT INTO core.formation_year VALUES (?, ?, ?)", [
        ("20394", 2025, fiche_url("20394")), ("20394", 2024, "https://dossier.parcoursup.fr/old"), ("39155", 2025, "javascript:alert(1)"),
        ("39185", 2023, fiche_url("39185")), ("1", 2025, fiche_url("1"))])
    r = m.ouisi(con, [{"url": "https://www.parcoursup.gouv.fr/a.pdf"}, {"url": CAL_URL}])
    if r != {"nom": NOM, "calendrier": CAL_URL, "fiches": {"20394": fiche_url("20394"), "39185": fiche_url("39185")}}:
        bad.append(("the server's answer", r))
    if m.ouisi(con, [])["calendrier"] is not None:
        bad.append("a calendar typed when none was read")
    return bad


@check("OS3 only under the quotes of F2861, last of its card; nothing hostile; a link that cannot be read leaves its words")
def os3(c: Ctx):
    bad = serveur(c)
    if not shutil.which("node"):
        return not bad, f"node absent: the page not run; problems {bad[:3]}"
    vide = {**reponses(), "situations": []}
    dur = {"nom": HOSTILE, "calendrier": "javascript:alert(1)", "fiches": {"20394": "javascript:alert(2)", "39155": 'https://dossier.parcoursup.fr/x"onclick=alert(3)', "39185": "https://parcoursup.fr.exemple.org/x"}}
    faux = {"nom": NOM, "calendrier": "https://exemple.org/calendrier.pdf", "fiches": {"20394": "http://dossier.parcoursup.fr/x", "39155": 7}}
    p = pages(c.js, [cas(None, donnees()), cas(vide, donnees()), cas({**reponses(), "reponses": []}, donnees()), cas(reponses(), donnees()),
                     cas(reponses(), dur), cas(reponses(), faux), cas(reponses(), None), cas(reponses(), {"nom": NOM, "calendrier": None})])
    for i, quoi in ((0, "no F2861"), (1, "no situation read"), (2, "no answer read")):
        if boite(p[i]) is not None or "Explication de SupCompass" in p[i] or "n'a pas pu être lue" not in p[i]:
            bad.append(("shown without the quotes it points to", quoi))
    plein = p[3]
    carte = re.search(r"<section class=\"card\"><h2>Les réponses des formations, et ce que vous pouvez faire</h2>(.*?)</section>", plein, re.S)
    if not carte or not re.search(r'</blockquote>.*vosdroits/F2861.*<div class="[^"]*aj-ouisi.*?</div>\s*$', carte.group(1), re.S) or plein.count("aj-ouisi") != 1:
        bad.append("not at the end of the card, under the quotes")
    for i in (4, 5, 7):
        h = boite(p[i]) or ""
        liens = re.findall(r'href="([^"]*)"', h)
        if liens != [SP_URL] or "<img" in h or "javascript:" in h or "onclick" in h:
            bad.append(("a hostile or foreign address", i, liens))
        if marque(h, {})[-1:] != ["Sources : calendrier Parcoursup ; [service-public.gouv.fr](" + SP_URL + ") ; fiches Chimie, Avignon, Chimie, Aix-Marseille et Chimie, Orléans. Chaque fiche ne parle que de sa formation. Parcoursup fait foi."]:
            bad.append(("the words lost with their link", i))
    if html.escape(HOSTILE, quote=True).replace("&#x27;", "&#39;") not in (boite(p[4]) or ""):
        bad.append("the name not escaped")
    if boite(p[6]) is not None or "undefined" in p[6]:
        bad.append("a box without its name (an older answer kept by the browser)")
    detail = ""
    if c.real:
        from fastapi.testclient import TestClient
        from suptracker.api import app
        cl = TestClient(app)
        r = cl.get("/api/apres-juin").json()
        g = {x["key"]: (x["terme"], x["definition"]) for x in cl.get("/api/meta").json()["glossary"]}
        memes = {k: cl.get(f"/api/formation/{k}").json()["record"]["fiche_url"] for k in CITEES}      # as each formation's own page links it
        if r["ouisi"]["nom"] != NOM or r["ouisi"]["calendrier"] != CAL_URL or not r["reponses"] or r["ouisi"]["fiches"] != memes:
            bad.append(("the live answer", r["ouisi"], memes))
        if any(g.get(k) != v for k, v in GLOSSAIRE.items()):
            bad.append("the live glossary")
        h = boite(pages(c.js, [cas(r["reponses"], r["ouisi"])])[0]) or ""
        if marque(h, {CAL_URL: "CAL", SP_URL: "F2861", **{u: k for k, u in memes.items()}}) != BLOC:
            bad.append("the page on the live answer")
        detail = "; live answer read"
    return not bad, f"8 pages{detail}; problems {bad[:4]}"


# ------------------------------------------------------------------ OS4 one name, no second meaning
ANCIEN_LU = re.compile(r"(?i)\boui\b(?:&nbsp;|&quot;|[\s\u00a0\u202f,\-«»\"'’])*\bsi\b")
NOM_LU = re.compile(ANCIEN_LU.pattern + "|" + re.escape(NOM.strip("« »")))   # under a new name, the former one left on a page is « another spelling »
CALENDRIER = "(Oui ou Oui-si) des formations"          # the calendar's own words, quoted
# where a student reads the name, outside the calendar's quote: file -> how many times it is written. A new name of the answer goes to these
# four places: the line of glossary.py and the three sentences of app.js, which name it to a student who meets it elsewhere
LIEUX = {"glossary.py": 1, "app.js": 3}
PHRASES = (f"Elle peut aussi répondre {NOM} : vous êtes admis à condition de suivre un accompagnement.",
           f"Demandez si la licence propose un accompagnement ({NOM}), et comparez avec un BTS ou un BUT.",
           f" un accompagnement ({NOM}).")          # licenceSeuleTxt (owner, 30 December 2026): a licence as the only solid sécurité
REFUS = re.compile(r"(?i)refus\w* (?:(?:la|une|cette|sa|votre|les|des|vos) )?propositions?\b|proposition\b[^.;:]{0,30}\b(?:la|l') ?refus(?:er|ez|e)\b")


def textes_py(src: str) -> list[str]:
    """The strings of a module a reader may get: every literal except the docstrings (f-strings by their fixed parts)."""
    t = ast.parse(src)
    docs = {id(n.body[0].value) for n in ast.walk(t) if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    return [n.value for n in ast.walk(t) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


def renomme(c: Ctx, nom: str) -> list[dict]:
    """The glossary served once the answer's name is `nom`."""
    k = copy.copy(c)
    ligne = re.findall(r"^OUI_SI = .*$", c.src["glossary.py"], re.M)
    assert len(ligne) == 1, ligne
    k.src = {**c.src, "glossary.py": c.src["glossary.py"].replace(ligne[0], f"OUI_SI = {nom!r}")}
    return module(k, "glossary").as_list()


@check("OS4 one name wherever a student reads it, at the places listed; found as it is typed, under a new name too; a proposal is accepted or given up, never « refusée »")
def os4(c: Ctx):
    bad, lieux = [], {}
    lus = {n: textes_py(s) for n, s in c.src.items() if n != "calendrier.py"} | {"app.js": [t for _, t in jstext.strings(c.js)]}
    lus |= {n: [t] for n, t in c.pages.items()}
    for n, ts in lus.items():
        for t in ts:
            if n == "glossary.py" and t == ANCIEN:
                continue                                     # searched, never displayed (checked below)
            for m in NOM_LU.finditer(t):
                if t[m.start() - 8:m.end() + 16].find("(Oui ou Oui-si) des") >= 0:
                    continue
                vu = t[max(0, m.start() - 2):m.end() + 2]
                lieux[n] = lieux.get(n, 0) + 1
                if vu != NOM:
                    bad.append(("another spelling", n, vu))
            if REFUS.search(t):
                bad.append(("a proposal « refusée »", n, REFUS.search(t).group(0)))
    if lieux != LIEUX:
        bad.append(("places", lieux))
    tout = "".join(t for t in lus["app.js"])
    for p in PHRASES:
        if p not in tout:
            bad.append(("a sentence that says the same thing is gone or changed", p[:50]))
    if CALENDRIER not in tout:
        bad.append("the calendar's own words")
    vue, nouveau = RB.top(c.js, "viewGlossaire"), "« Oui, avec aménagement »"
    apres = renomme(c, nouveau)
    if len(re.findall(r"\bcherche\b", re.sub(r"^\s*//.*$", "", vue, flags=re.M))) != 1:
        bad.append("the synonym is read elsewhere than in the search")
    if any(ANCIEN_LU.search(x["terme"] + " | " + x["definition"]) for x in apres) or sum(nouveau in x["terme"] + x["definition"] for x in apres) != 2:
        bad.append("under a new name, the former one is still displayed")
    if shutil.which("node"):
        g = module(c, "glossary").as_list()
        prog = "let META = %s; const esc = (s) => String(s ?? ''), RUPT_TAUX = '', ruptureTxt = () => '', a11yScrollRegions = () => {}, tipVers = () => {};\n" % json.dumps({"glossary": g, "methodology": {}})
        norm = re.search(r"^  const norm = \(x\) => .*;$", vue, re.M)
        filtre = re.search(r"G\.filter\((\(g\) => .*)\);$", vue, re.M)
        if not norm or not filtre:
            return False, "the glossary's search is written otherwise"
        prog += norm.group(0) + "\nprocess.stdout.write(JSON.stringify(JSON.parse(require('fs').readFileSync(0, 'utf8')).map((term) => { const t = norm(term); return META.glossary.filter(%s).map((g) => g.key); })));" % filtre.group(1)
        tape = ["oui si", "oui, si", "Oui-si", "« oui, si »", "OUI  SI", "taux d'accès", "", "zzz"]
        r = dict(zip(tape, RB.node(prog, tape)))
        for t in tape[:5]:
            if {"oui_si", "proposition"} != set(r[t]):
                bad.append(("typed and not found, or found elsewhere", t, r[t]))
        tape2 = tape[:5] + ["Réponse oui si", nouveau, "oui avec amenagement", "Réponse « Oui, avec aménagement »"]
        r2 = dict(zip(tape2, RB.node(prog.replace(json.dumps(g), json.dumps(apres)), tape2)))
        for t in tape2:
            if "oui_si" not in r2[t] or (not t.startswith("Réponse") and "proposition" not in r2[t]) or not set(r2[t]) <= {"oui_si", "proposition"}:
                bad.append(("under a new name, typed and not found", t, r2[t]))
        if "taux_acces" not in r["taux d'accès"] or len(r[""]) != len(g) or r["zzz"]:
            bad.append("the search of the other words")
    return not bad, f"places {lieux}; problems {bad[:4]}"


# ------------------------------------------------------------------ OS5 wiring and docs
@check("OS5 wiring and docs: README (its old sentence gone), rule, dated decision, nightly suite, shard seconds, test file")
def os5(c: Ctx):
    import browser_nightly as BN
    bad = []
    if "## « Oui, si » explained by SupCompass (owner, 29 December 2026)" not in c.readme:
        bad.append("README section")
    if "never writes the meanings itself" in c.readme:
        bad.append("the README still says that the page writes no meaning")
    if "redteam_ouisi.py" not in c.readme or "redteam_ouisi.py" not in c.memoire:
        bad.append("red team not named")
    j = re.search(r"^- \*\*« Oui, si » is explained by SupCompass itself \(owner, 29 December 2026.*?(?=^- |\Z)", c.memoire, re.M | re.S)
    if not j or "Texte validé" not in j.group(0) or "Oui, avec aménagement" not in j.group(0) or "official text" not in j.group(0):
        bad.append("the decision: approved text, own words, the new name awaited")
    if BN.SUITE.get("ouisi") != ("OS6", "OS8") or "ouisi" not in BN.SECONDS or sum("ouisi" in g for g in BN.shard_plan(list(BN.SUITE), BN.SHARDS)) != 1:
        bad.append("browser suite")
    if '"tests/test_ouisi.py"' not in c.durations or not (ROOT / "tests" / "test_ouisi.py").exists():
        bad.append("test file or its CI duration")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ OS6 in the browser
BROWSER = r"""
const { chromium } = require('playwright'), fs = require('fs');
(async () => {
  const [base, js, css, court] = process.argv.slice(2), browser = await chromium.launch(), out = [];
  const ecrans = [[1280, 'light'], [360, 'light'], [320, 'light'], [1280, 'dark'], [360, 'dark'], [320, 'dark']];
  for (const [w, theme] of court === '1' ? [[320, 'dark']] : ecrans) {
    const ctx = await browser.newContext({ viewport: { width: w, height: 800 }, colorScheme: theme, isMobile: w < 700, hasTouch: w < 700 });
    const page = await ctx.newPage(), errs = [];
    page.on('pageerror', (e) => errs.push(String(e)));
    await page.route('**/static/app.js*', (q) => q.fulfill({ contentType: 'text/javascript', body: fs.readFileSync(js, 'utf8') }));
    await page.route('**/static/style.css*', (q) => q.fulfill({ contentType: 'text/css', body: fs.readFileSync(css, 'utf8') }));
    await page.goto(base + '/#/apres-juin');
    await page.waitForSelector('.liens-rang', { timeout: 60000 });
    await page.waitForTimeout(400);
    const r = await page.evaluate(() => {
      const b = document.querySelector('.aj-ouisi'); if (!b) return { boite: false };
      const lum = (c) => { const v = c.match(/[\d.]+/g).slice(0, 3).map((x) => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
      const fond = (e) => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (!/, 0\)$|transparent/.test(c)) return c; } return 'rgb(255, 255, 255)'; };
      const contraste = [...b.querySelectorAll('h3, p, strong, em, a')].map((e) => { const x = lum(getComputedStyle(e).color), y = lum(fond(e)); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); });
      const carte = b.closest('section').getBoundingClientRect(), k = b.getBoundingClientRect(), liens = [...b.querySelectorAll('a')], mal = [], seuls = [];
      document.querySelectorAll('.tabbar, .top').forEach((e) => { e.style.position = 'static'; });
      for (const a of liens) {
        a.scrollIntoView({ block: 'center', behavior: 'instant' });
        for (const q of a.getClientRects()) { if (q.width < 8) continue; const t = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2); if (!t || t.closest('a') !== a) mal.push(a.textContent); }
        const autour = [...a.parentElement.childNodes].filter((n) => n !== a).map((n) => (n.nodeType === 3 ? n.textContent : '')).join('').replace(/[\s·;,.]/g, '');
        if (getComputedStyle(a).display !== 'inline' || autour.length < 20) seuls.push(a.textContent);
      }
      return { boite: b.checkVisibility(), haut: k.height, dans: k.left >= carte.left && k.right <= carte.right + .5, deborde: [b, ...b.querySelectorAll('*')].filter((e) => e.getBoundingClientRect().right > k.right + .5).length,
        derniere: b === b.closest('section').lastElementChild, contraste: Math.min(...contraste), mots: b.innerText, liens: liens.map((a) => a.href), mal, seuls,
        police: Math.min(...[...b.querySelectorAll('p')].map((e) => parseFloat(getComputedStyle(e).fontSize))), fond: getComputedStyle(document.body).backgroundColor };
    });
    r.glisse = await page.evaluate(() => { window.scrollTo(500, 0); const x = window.scrollX; window.scrollTo(0, 0); return Math.max(x, document.documentElement.scrollWidth - document.documentElement.clientWidth); });
    await page.goto(base + '/#/glossaire/' + encodeURIComponent('oui si'));
    await page.waitForSelector('.gl-item', { timeout: 20000 }).catch(() => {});
    r.mot = await page.evaluate(() => [...document.querySelectorAll('.gl-item')].map((e) => e.id));
    r.glisse2 = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    await ctx.close();
    // the same page when service-public could not be read
    const c2 = await browser.newContext({ viewport: { width: w, height: 800 }, colorScheme: theme }), p2 = await c2.newPage();
    p2.on('pageerror', (e) => errs.push(String(e)));
    await p2.route('**/static/app.js*', (q) => q.fulfill({ contentType: 'text/javascript', body: fs.readFileSync(js, 'utf8') }));
    await p2.route('**/api/apres-juin', async (q) => { const a = await q.fetch(), d = await a.json(); d.reponses = null; await q.fulfill({ json: d }); });
    await p2.goto(base + '/#/apres-juin');
    await p2.waitForSelector('.liens-rang', { timeout: 60000 });
    r.sans = await p2.evaluate(() => [document.querySelectorAll('.aj-ouisi').length, document.getElementById('view').innerText.includes("n'a pas pu être lue")]);
    await c2.close();
    out.push({ w, theme, errs, ...r });
  }
  console.log(JSON.stringify(out));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def lire(base: str, js: str, css: str, court: bool = False) -> list[dict] | str:
    with tempfile.TemporaryDirectory() as d:
        fs = [Path(d) / n for n in ("p.js", "app.js", "style.css")]
        for f, t in zip(fs, (BROWSER, js, css)):
            f.write_text(t, encoding="utf-8")
        r = subprocess.run([shutil.which("node"), str(fs[0]), base, str(fs[1]), str(fs[2]), "1" if court else "0"], capture_output=True, text=True, timeout=300, cwd=str(ROOT))
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else r.stderr[-400:]


def mots_lus(t: str) -> str:
    return " ".join(t.replace("\u00a0", " ").replace("↗", "").split()).replace(" ;", ";").replace(" ,", ",").replace(" .", ".")


ATTENDU = mots_lus(" ".join(re.sub(r"\]\([^)]*\)", "", x).replace("[", "").replace("**", "") for x in BLOC))


def fautes(mesures) -> list:
    if isinstance(mesures, str):
        return [mesures]
    bad = []
    for m in mesures:
        ou = (m["w"], m["theme"])
        if not m.get("boite") or m["haut"] < 150:
            bad.append((ou, "the box not seen"))
            continue
        if mots_lus(m["mots"]) != ATTENDU:
            bad.append((ou, "other words on the screen", mots_lus(m["mots"])[:120]))
        if m["glisse"] > 0 or m["glisse2"] > 0 or not m["dans"] or m["deborde"]:
            bad.append((ou, "sideways", m["glisse"], m["glisse2"], m["dans"], m["deborde"]))
        if m["contraste"] < 4.5 or m["police"] < 12:
            bad.append((ou, "hard to read", round(m["contraste"], 2), m["police"]))
        clair = sum(int(x) for x in re.findall(r"\d+", m["fond"])[:3]) > 380
        if clair != (m["theme"] == "light"):
            bad.append((ou, "not the screen meant", m["fond"]))
        if len(m["liens"]) != 5 or m["liens"][:2] != [CAL_URL, SP_URL] or [re.search(r"g_ta_cod=(\d+)", x).group(1) for x in m["liens"][2:]] != list(CITEES):
            bad.append((ou, "links", m["liens"]))
        if m["mal"] or m["seuls"]:
            bad.append((ou, "a link covered, or out of its sentence (44 px asked then)", m["mal"][:2], m["seuls"][:2]))
        if not m["derniere"] or m["sans"] != [0, True]:
            bad.append((ou, "place, or shown without F2861", m["derniere"], m["sans"]))
        if set(m["mot"]) != {"g-oui_si", "g-proposition"}:
            bad.append((ou, "the glossary for « oui si »", m["mot"]))
        if m["errs"]:
            bad.append((ou, "JS errors", m["errs"][:2]))
    return bad


@check("OS6 (--browser) light, dark, 1280, 360 and 320 px: the box whole and read, no sideways scroll, its links in their sentence, nothing without F2861")
def os6(c: Ctx):
    if not c.browser or not shutil.which("node"):
        return True, "skipped (no --browser)"
    srv, base = K.server(c.db)
    try:
        m = lire(base, c.js, c.css)
    finally:
        srv.terminate()
    bad = fautes(m)
    return not bad, f"{len(m) if isinstance(m, list) else 0} screens; problems {str(bad)[:900]}"


# ------------------------------------------------------------------ OS7, OS8 seeded bugs
def m_(src: str, a: str, b: str) -> str:
    assert src.count(a) == 1, (a, src.count(a))
    return src.replace(a, b)


JS = [
    ("OS1", "a word of the owner changed", "vous perdez cette proposition", "vous perdez ce vœu"),
    ("OS1", "« parfois » lost", "Parfois, la licence dure 4 ans", "La licence dure 4 ans"),
    ("OS1", "another number of years", "dure 4 ans au lieu de 3", "dure 5 ans au lieu de 3"),
    ("OS1", "SupCompass's mark lost", '<p class="muted small"><em>Explication de SupCompass</em></p>', ""),
    ("OS1", "a bold word lost", "<strong>Si vous renoncez</strong>", "Si vous renoncez"),
    ("OS1", "two fiches swapped", 'fiche("20394", "Chimie, Avignon")', 'fiche("39185", "Chimie, Avignon")'),
    ("OS1", "the name typed in the page", "<h3>La réponse ${esc(O.nom)}</h3>", f"<h3>La réponse {NOM}</h3>"),
    ("OS1", "a link that leaves the page", 'const lien = (url, t) => (url ? `<a href="${esc(url)}" target="_blank" rel="noopener">${t}&nbsp;↗</a>` : t);\n  const cal', 'const lien = (url, t) => (url ? `<a href="${esc(url)}">${t}&nbsp;↗</a>` : t);\n  const cal'),
    ("OS1", "« fait foi » lost", "Chaque fiche ne parle que de sa formation. Parcoursup fait foi.", "Chaque fiche ne parle que de sa formation."),
    ("OS3", "shown without F2861", 'rel="noopener">service-public.gouv.fr ↗</a>.</p>`;\n  }\n  const src', 'rel="noopener">service-public.gouv.fr ↗</a>.</p>${ajOuiSi(O, "")}`;\n  }\n  const src'),
    ("OS3", "shown with the answers and no quote", "!(R.reponses || []).length || !(R.situations || []).length", "!(R.reponses || []).length"),
    ("OS3", "above the quotes", "return `<p>${esc(R.intro)}</p>", "return `${ajOuiSi(O, src)}<p>${esc(R.intro)}</p>"),
    ("OS3", "the name not escaped", "La réponse ${esc(O.nom)}", "La réponse ${O.nom}"),
    ("OS3", "any address for the calendar", '/^https:\\/\\/www\\.parcoursup\\.gouv\\.fr\\/[^\\s"\'<>]*$/.test(O.calendrier || "") ? O.calendrier : null', "O.calendrier"),
    ("OS3", "any address for a fiche", "lien(ficheLink((O.fiches || {})[cod]), t)", "lien((O.fiches || {})[cod], t)"),
    ("OS3", "the words lost with their link", "rel=\"noopener\">${t}&nbsp;↗</a>` : t);\n  const cal", "rel=\"noopener\">${t}&nbsp;↗</a>` : \"\");\n  const cal"),
    ("OS3", "a box without its name", 'if (!O || !O.nom) return "";', 'if (!O) O = {};'),
    ("OS4", "another spelling in a zone's reason", f"Elle peut aussi répondre {NOM}", "Elle peut aussi répondre « oui si »"),
    ("OS4", "another meaning in a zone's reason", "vous êtes admis à condition de suivre un accompagnement.", "vous n'êtes pas encore admis."),
    ("OS4", "a proposal « refusée »", "<strong>Si vous renoncez</strong>, vous perdez", "<strong>Si vous refusez la proposition</strong>, vous perdez"),
    ("OS4", "« oui si » typed and not found", '.toLowerCase().replace(/[\\s,«»-]+/g, " ");\n  const draw', ".toLowerCase();\n  const draw"),
    ("OS4", "the former name no longer searched", " || norm(g.cherche).includes(t));", ");"),
    ("OS4", "the former name displayed", "<h2>${esc(g.terme)}</h2><p>", "<h2>${esc(g.terme)}</h2><p>${esc(g.cherche)} "),
]
PY = [
    ("OS1", "glossary.py", "a name not approved", f'OUI_SI = "{NOM}"', 'OUI_SI = "« un autre nom »"'),
    ("OS1", "glossary.py", "the old meaning back", "Vous pouvez \"\n                    \"l'accepter ou y renoncer.", "L'élève peut \"\n                    \"l'accepter ou la refuser."),
    ("OS1", "glossary.py", "always a year more", "Dans certaines formations, les études durent alors", "Les études durent alors"),
    ("OS1", "glossary.py", "the words out of order", "for k, (t, d, m) in sorted(GLOSSARY.items(), key=lambda kv: _ordre(kv[1][0]))]", "for k, (t, d, m) in GLOSSARY.items()]"),
    ("OS3", "apres_juin.py", "the oldest address of a fiche", "arg_max(fiche_url, session)", "arg_min(fiche_url, session)"),
    ("OS3", "apres_juin.py", "an address not checked", "if (url := PJ._fiche_url(u))", "if (url := u)"),
    ("OS3", "apres_juin.py", "the first calendar, not the latest", 'sources[-1]["url"] if sources', 'sources[0]["url"] if sources'),
    ("OS3", "apres_juin.py", "a calendar typed", "if sources else None", f'if sources else "{CAL_URL}"'),
    ("OS4", "seo.py", "another spelling on a page for search engines", '"Lire le délai des propositions d\'admission', '"Une réponse « Oui-si » : lire le délai des propositions d\'admission'),
    ("OS4", "glossary.py", "a second name typed", 'f"Une réponse « oui » ou {OUI_SI} d\'une formation', f'"Une réponse « oui » ou {NOM} d\'une formation'),
    ("OS4", "glossary.py", "the title's name typed", '"oui_si": (f"Réponse {OUI_SI}"', '"oui_si": ("Réponse « oui, si »"'),
    ("OS4", "glossary.py", "the former name follows the new one", 'SYNONYMES = {"oui_si": "Réponse « oui, si »"', 'SYNONYMES = {"oui_si": f"Réponse {OUI_SI}"'),
    ("OS4", "glossary.py", "no synonym on the proposal", ', "proposition": "Réponse « oui, si »"}', '}'),
    ("OS4", "glossary.py", "the synonyms not served", 'if k in SYNONYMES else {}', 'if not k else {}'),
]


def textes_faux(o: dict):
    """The official texts, each time without one thing the owner's text rests on."""
    def fiche(cod, a, b):
        d = copy.deepcopy(o)
        assert re.search(a, d["dits"][cod]), (cod, a)
        d["dits"][cod] = re.sub(a, b, d["dits"][cod])
        return d
    yield "the calendar no longer names the answer in one version", {**o, "calendriers": [re.sub("Oui ou Oui-si", "Oui", o["calendriers"][0])] + o["calendriers"][1:]}
    yield "the calendar asks for no answer in time", {**o, "calendriers": [t.replace("dans les délais", "vite") for t in o["calendriers"]]}
    yield "no calendar", {**o, "calendriers": []}
    yield "F2861 no longer says « renoncer »", {**o, "f2861": o["f2861"].replace("accepter ou renoncer", "accepter")}
    yield "Avignon: no longer compulsory", fiche("20394", "obligatoires", "facultatifs")
    yield "Orléans: no longer compulsory", fiche("39185", "obligation", "possibilité")
    yield "Aix-Marseille: three years again", fiche("39155", "en 4 ans au lieu de 3", "en 3 ans")
    yield "Aix-Marseille: the campus chosen", fiche("39155", r"pourront être sur un autre site|peut différer", "restent les mêmes")
    yield "always four years", fiche("4185", "en 3 ans", "en 4 ans")
    yield "most fiches speak of it", {**o, "dits": {**o["dits"], **{f"x{i}": "Oui si" for i in range(o["fiches"] // 2 + 1)}}}


@check("OS7 every seeded bug is caught: the page, the glossary, the server, the official texts and the wiring")
def os7(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    k = copy.copy(c)
    k.real = False
    base = [i for i in ("OS1", "OS2", "OS3", "OS4", "OS5") if not by[i](k)[0]]
    if base:
        return False, f"the unmutated code fails {base}: mutants not counted"
    tous = []
    for cible, nom, a, b in JS:
        m = copy.copy(k)
        m.js = m_(c.js, a, b)
        tous.append((cible, nom, m))
    for cible, f, nom, a, b in PY:
        m = copy.copy(k)
        m.src = {**c.src, f: m_(c.src[f], a, b)}
        tous.append((cible, nom, m))
    for nom, o in textes_faux(c.officiel):
        m = copy.copy(k)
        m.officiel = o
        tous.append(("OS2", nom, m))
    for nom, champ, a, b in (("the README's old sentence back", "readme", "## « Oui, si » explained by SupCompass", "never writes the meanings itself\n\n## « Oui, si » explained by SupCompass"),
                             ("no README section", "readme", "## « Oui, si » explained by SupCompass", "## Other"), ("no CI duration", "durations", '"tests/test_ouisi.py"', '"x"'),
                             ("no decision", "memoire", "- **« Oui, si » is explained by SupCompass itself", "- **Other")):
        m = copy.copy(k)
        setattr(m, champ, m_(getattr(c, champ), a, b))
        tous.append(("OS5", nom, m))
    node = shutil.which("node")
    rates = []
    for cible, nom, m in tous:
        if m.js != c.js and not node:
            continue
        try:
            ok = by[cible](m)[0]
        except Exception:  # noqa: BLE001  a crash is a catch
            ok = False
        if ok:
            rates.append(nom)
    return not rates, f"{len(tous)} mutants{'' if node else ' (those of the page not run: node absent)'}; survivors {rates}"


BOITE_CSS = ".aj-ouisi { margin-top: 16px; font-size: inherit; }"
NAVIGATEUR = [
    ("a box wider than a phone", "css", BOITE_CSS, ".aj-ouisi { margin-top: 16px; font-size: inherit; min-width: 420px; }"),
    ("words on one line", "css", BOITE_CSS, ".aj-ouisi { margin-top: 16px; white-space: nowrap; }"),
    ("the light theme's ink in the dark", "css", BOITE_CSS, ".aj-ouisi, .aj-ouisi p { color: #333; }"),
    ("the box hidden", "css", BOITE_CSS, ".aj-ouisi { display: none; }"),
    ("tiny words", "css", BOITE_CSS, ".aj-ouisi p { font-size: 9px !important; }"),
    ("a veil over the links", "css", BOITE_CSS, ".aj-ouisi { position: relative; } .aj-ouisi::after { content: ''; position: absolute; inset: 0; }"),
    ("each link alone on its line", "css", BOITE_CSS, ".aj-ouisi a { display: block; }"),
    ("the links lost", "js", "return `<div class=\"info aj-ouisi\">", "O = { nom: O.nom }; return `<div class=\"info aj-ouisi\">"),
    ("the box kept without F2861", "js", 'service-public.gouv.fr ↗</a>.</p>`;\n  }\n  const src', 'service-public.gouv.fr ↗</a>.</p>${ajOuiSi(O, "")}`;\n  }\n  const src'),
]


@check("OS8 (--browser) every seeded bug is caught in the browser")
def os8(c: Ctx):
    tous = [(nom, m_(c.js, a, b) if quoi == "js" else c.js, m_(c.css, a, b) if quoi == "css" else c.css) for nom, quoi, a, b in NAVIGATEUR]
    if not c.browser or not shutil.which("node"):
        return True, f"skipped (no --browser), {len(tous)} anchors read"
    srv, base = K.server(c.db)
    try:
        if saine := fautes(lire(base, c.js, c.css, True)):
            return False, f"the unmutated page fails: {str(saine)[:300]}"
        rates = [nom for nom, js, css in tous if not fautes(lire(base, js, css, True))]
    finally:
        srv.terminate()
    return not rates, f"{len(tous)} mutants; survivors {rates}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None, browser: bool = False) -> list[dict]:
    c, out = Ctx(db or ROOT / "data" / "suptracker.duckdb", real, browser), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": f"{detail} ({time.time() - t:.1f} s)"})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:1800])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
