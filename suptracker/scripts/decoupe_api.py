"""Sprint 8.3: cuts `suptracker/api.py` into one file per domain, by moving its code, never by rewriting it.

    python scripts/decoupe_api.py            # api.py still whole: writes suptracker/api_*.py and the new api.py, then checks them
    python scripts/decoupe_api.py --verifier # checks only (every block of the original moved once and unchanged when --origine is given)
    python scripts/decoupe_api.py --porter <base> <branche>
                                             # after the cut: brings into the parts what a branch that knows only the whole api.py
                                             # changed since <base> (both sides are cut the same way, then merged file by file)
    python scripts/decoupe_api.py --lecteurs # the scripts and tests that open api.py read it through scripts/apitext.py

It can be run again on any later version of the whole file: a new function goes where PLAN says, else into the part of the block
written just before it (said on the screen). Two parts that come to need one another (a later version makes one read a name of the
other): said, name by name, then settled when it is safe, by moving to api_socle the smallest set of helpers that ends it (`resoudre`:
nothing that answers a request, nothing long), else refused with what to change in PLAN. Refused too: a name read that nobody defines, one
name defined twice, a comment that would be lost. To delete, with this file, once no open branch holds the whole api.py any more.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apitext  # noqa: E402
from redteam_api_parties import MODULE, NOMME, definis, fautes, lus  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "suptracker"
API = PKG / "api.py"

# part -> (what it holds, the names defined at the top level of the original file; a trailing * = a prefix)
PLAN: dict[str, tuple[str, str]] = {
    "api_socle": ("The server's base: the warehouse's connection and its limits, the app itself, and what several domains share (the profile's\n"
                  "parameters, the bodies as bytes, the « very busy » answer).",
                  "STATIC WarehouseMissing _db_path _con _duck_memory DUCK_MEMORY _DUCK _duck_tmp _duck_limits rows fold VALEUR_MAX _adresse_connue app "
                  "MENTION_PATTERN Campagne MOYENNE _mention _journey_ready _dkey _body _bytes_body OCCUPE _json_bytes _direct _occupe _lu _hdrs _base"),
    "api_methode": ("The method in plain French: the texts of METHODOLOGY, sent by /api/meta and read on the glossary page.", "METHODOLOGY"),
    "api_recherche": ("The search: a formation from words, a code or the address of its Parcoursup fiche.",
                      "SUMMARY_COLS _warm_search_index search keyword_codes MOTS_FIELDS either_groups word_groups words_matched search_codes"),
    "api_formations": ("One formation: its page, its history, the comparator, the texts of its fiche, the figures of its filière.",
                       "_record _warnings _grouped formation _formation _bacs_block _fiche_* _insertion_block _but_block OFFER DECOMP _annees lineage "
                       "_carto_nom COMPARE_* _hors_carte _compare_* compare specialites filiere projet_liste projet"),
    "api_zones": ("The zones and the student's list: « Où je me situe », the map and its cards, Plan B, « Mes vœux ». Nothing here records an event.",
                  "carte_facets carte_absentes carte_avant frais_signales carte_formations carte_couche ZONES_* CHIFFRES_* LISTE_* VOEUX_* carte_zones "
                  "_chiffres_body carte_chiffres selectivite journey_vocab journey_stage1 _sante_completer _sante journey_stage2 _academies _academie "
                  "_stage2 planb_prive planb voeux _with_groups reorientation apres_juin_voeux liste_verifier apprentissage_voeux _jpo_codes jpo_liste jpo_liste_ics "
                  "reorientation_voeux voeux_completer"),
    "api_reperes": ("The answers without a profile that the pages load whole: metadata, sources, calendar, lycées, jobs, towns, national overviews.",
                    "_JURY _jury_meta _SOURCES sources_register _TENUE _tenue _recente meta verification journey_persona _RECO _reco_body comprendre observatoire "
                    "LYCEE_FIELDS IVAL_FIELDS lycees calendrier calendrier_ics apres_juin _JPO_AGENDA JPO_EMPTY jpo_agenda _COMMUNES communes_liste "
                    "transports_data reconnaissance_liste metiers interets metiers_apres metiers_apres_codes metier continuity"),
    "api_audience": ("The audience count, and the owner's token that opens it.",
                     "sante_vitesse event _fiche_labels stats ESSAIS_* _ESSAIS _ESSAIS_LOCK _owner"),
    "api_contact": ("The contact form and the owner's reading of the messages.", "_small_body contact_post contact_messages contact_delete"),
    "api_pages": ("The pages a search engine reads, the shell of the app and its files.",
                  "legal_page _ASSET_TYPES _asset_br static_asset _asset_route _name FEATURES _asset_version _commit version _shell_cached _shell index "
                  "_html_404 formation_page metier_page lps_page lps_api _legal_route _slug observatoire_page diplome_page diplomes_page diplome_api "
                  "diplomes_api kit_page _seasonal_slug sitemap_xml robots_txt GOOGLE_PREUVE google_preuve"),
    "api_serveur": ("What every request goes through: the error count, the cache policy, the private POST, the security headers, the error answers, and\n"
                    "the two probes. Loaded last: the outermost middleware is the last one declared.",
                    "_signature _count_server_errors _cache_policy _HeadOnly PRIVE_* _lu ADRESSE _prive _security _not_found _warehouse_missing "
                    "_memoire_pleine healthz readyz"),
}
PLAN["api_serveur"] = (PLAN["api_serveur"][0], PLAN["api_serveur"][1].replace(" _lu ", " "))
# statements without a name of their own: the first text found in them
SANS_NOM = {"app.add_middleware(GZipMiddleware": "api_socle", 'app.mount("/static"': "api_pages"}

PORTE = '''"""The server's front door: `uvicorn suptracker.api:app --port 8000`. The code lives in one file per domain, each a real module:

{liste}

Every name of the parts is readable here (`api._con`, `api.METHODOLOGY`), and a name SET here is set in every part that uses it: the
tests and the red teams replace a function or a module of the server in one place, as when it was one file.
"""
from __future__ import annotations

import sys
from types import ModuleType

from . import (
{imports}
)
from .api_socle import app

# the parts are loaded in this order, above and here: each one after those it uses, their routes declared in it (of two that answer one
# address, the first wins), and api_serveur last, its middlewares around everything declared before them
PARTIES = ({parties})

globals().update({{k: v for p in PARTIES for k, v in vars(p).items() if not k.startswith("__")}})


class _Porte(ModuleType):
    """Reading costs nothing more than a module's; only a test writes."""

    def __setattr__(self, nom, valeur):
        if not nom.startswith("__"):
            for p in [p for p in PARTIES if nom in vars(p)] or PARTIES:      # known of no part: a builtin replaced, everywhere
                setattr(p, nom, valeur)
        super().__setattr__(nom, valeur)

    def __delattr__(self, nom):
        for p in PARTIES:
            vars(p).pop(nom, None)
        super().__delattr__(nom)


sys.modules[__name__].__class__ = _Porte
'''


class Refus(Exception):
    pass


# ------------------------------------------------------------------------------------------------------------ reading
def blocs(src: str) -> list[tuple[ast.stmt, str]]:
    """Every top-level statement after the imports, with the comments written above it (and the blank lines)."""
    entete, reste = apitext.corps(src)
    tree, lines, out, prev = ast.parse(reste), reste.splitlines(keepends=True), [], 0
    for n in tree.body:
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            raise Refus(f"an import after the code: {ast.unparse(n)}")
        out.append((n, "".join(lines[prev:n.end_lineno])))
        prev = n.end_lineno
    if "".join(lines[prev:]).strip():
        raise Refus("a comment after the last statement would be lost")
    return out


def _place() -> tuple[dict[str, str], list[tuple[str, str]]]:
    exact, prefixes = {}, []
    for part, (_, noms) in PLAN.items():
        for n in noms.split():
            if n.endswith("*"):
                prefixes.append((n[:-1], part))
            elif n in exact:
                raise Refus(f"PLAN: {n} is in two parts")
            else:
                exact[n] = part
    return exact, prefixes


# ------------------------------------------------------------------------------------------------------------ the cut
class Bloc:
    """A top-level statement, its comments, the names it defines, the names it reads (its own left out)."""

    def __init__(self, n: ast.stmt, texte: str, part: str):
        self.noms, self.texte, self.part = definis(n), texte, part
        self.lit = lus(texte)
        agit = n.decorator_list if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else [n]
        # a route, a middleware, an error answer, a bare statement: where it is declared counts, it never moves by itself
        self.agit = not self.noms or any(isinstance(x, ast.Name) and x.id == "app" for a in agit for x in ast.walk(a))
        self.lignes = len(texte.strip("\n").splitlines())


def repartir(src: str, dire=print) -> list[Bloc]:
    exact, prefixes = _place()
    out: list[Bloc] = []
    ou: dict[str, str] = {}
    avant, vus = "api_socle", set()
    for n, texte in blocs(src):
        noms = definis(n)
        part = next((exact[x] for x in noms if x in exact), None) or next((p for x in noms for pre, p in prefixes if x.startswith(pre)), None)
        if part is None and not noms:
            part = next((p for t, p in SANS_NOM.items() if t in texte), None)
        if part is None:
            dire(f"  not in PLAN: {', '.join(noms) or texte.strip()[:60]!r} -> {avant}, the part of the block above it")
            part = avant
        for x in noms:
            if ou.get(x, part) != part or (x in ou and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))):
                raise Refus(f"{x} is defined twice")
            ou[x] = part
        vus |= set(noms)
        out.append(Bloc(n, texte, part))
        avant = part
    if absents := sorted(set(exact) - vus):
        dire(f"  in PLAN, no longer in the file: {', '.join(absents)}")
    resoudre(out, dire)
    return out


# ------------------------------------------------------------------------------------------------------------ parts that need one another
SOCLE, SERVEUR = "api_socle", "api_serveur"
MAX_LIGNES = 40                                             # beyond, it is no longer a helper: a person decides


def liens(bs: list[Bloc]) -> dict[tuple[str, str], dict[str, list[str]]]:
    """{(part, the part it needs): {name read there: the blocks that read it}}."""
    ou = {x: b.part for b in bs for x in b.noms}
    out: dict = {}
    for b in bs:
        for x in sorted(b.lit):
            if ou.get(x, b.part) != b.part:
                out.setdefault((b.part, ou[x]), {}).setdefault(x, []).append(b.noms[0] if b.noms else "a bare statement")
    return out


def noeuds(ls) -> list[tuple[str, str]]:
    """The links that make a loop, and any link to api_serveur, which is loaded last."""
    def atteint(p, but, vus):
        return any(b == but or b not in vus and atteint(b, but, vus | {b}) for a, b in ls if a == p)
    return sorted((p, q) for p, q in ls if q == SERVEUR or atteint(q, p, {q}))


def resoudre(bs: list[Bloc], dire=print) -> None:
    """Ends the loops by moving helpers to api_socle, the smallest set first; refuses, with every name of the loop, when none can."""
    while boucle := noeuds(ls := liens(bs)):
        chez: dict[str, list[Bloc]] = {}
        for b in bs:
            for x in b.noms:
                chez.setdefault(x, []).append(b)
        phrases = [f"{p} reads {x}, defined in {q} (read by {', '.join(sorted(set(par))[:4])})" for p, q in boucle for x, par in ls[p, q].items()]
        choix, contre = [], []
        for p, q in boucle:
            if q == SOCLE:                                  # already where everybody may read
                continue
            lot, todo = [], [b for x in ls[p, q] for b in chez[x]]
            while todo:                                     # the names, and what they read themselves outside api_socle
                b = todo.pop()
                if b not in lot and b.part != SOCLE:
                    lot.append(b)
                    todo += [c for x in b.lit for c in chez.get(x, [])]
            noms, n = sorted(x for b in lot for x in b.noms), sum(b.lignes for b in lot)
            if fixes := sorted((b.noms or [b.texte.strip()[:40]])[0] for b in lot if b.agit):
                contre.append(f"{', '.join(noms[:6])}: {', '.join(fixes[:4])} answers requests or acts on the app, its place counts")
            elif n > MAX_LIGNES:
                contre.append(f"{', '.join(noms[:6])}: {n} lines, more than a helper ({MAX_LIGNES})")
            else:
                choix.append((n, noms, lot))
        texte = "parts that need one another:\n    " + "\n    ".join(phrases)
        if not choix:
            raise Refus(texte + "\n  not settled by itself:\n    " + "\n    ".join(sorted(set(contre))) + "\n  give one of these names another part in PLAN, or cut the function in two")
        n, noms, lot = min(choix, key=lambda c: c[:2])
        for b in lot:
            b.part = SOCLE
        dire(f"  {texte}\n  settled: {', '.join(noms)} ({n} lines, nothing that answers a request) moved to {SOCLE}. Write it there in PLAN")


def assembler(textes: list[str]) -> str:
    """The blocks one after the other, each as written; two blank lines before a function, as everywhere."""
    out = ""
    for t in textes:
        if out:
            vides = len(t) - len(t.lstrip("\n"))
            fonction = re.search(r"^(@|def |async def |class )", t, re.M) is not None
            t = "\n" * (max(vides, 2) if fonction else vides) + t.lstrip("\n")
        else:
            t = t.lstrip("\n")
        out += t if t.endswith("\n") else t + "\n"
    return out


def couper(src: str, dire=print) -> dict[str, str]:
    """{file name: text} of the parts and of the front door."""
    entete, _ = apitext.corps(src)
    bs = repartir(src, dire)
    textes = {p: assembler([b.texte for b in bs if b.part == p]) for p in PLAN if any(b.part == p for b in bs)}
    ou = {x: p for p, t in textes.items() for n in ast.parse(t).body for x in definis(n)}
    offerts = {}
    for x in entete:
        for a in x.names:
            offerts[a.asname or a.name.split(".")[0]] = (x, a)
    besoin: dict[str, set[str]] = {}
    out = {}
    for p, t in textes.items():
        noms = lus(t) - {x for x, q in ou.items() if q == p}
        inconnus = sorted(x for x in noms if x not in ou and x not in offerts and not hasattr(builtins, x) and x not in MODULE)
        if inconnus:
            raise Refus(f"{p} reads names nobody defines: {inconnus}")
        groupes: dict[int, list[str]] = {0: [], 1: [], 2: []}  # Python's own, the libraries, ours; in the original's order
        for x in entete:
            gardes = [a for a in x.names if (a.asname or a.name.split(".")[0]) in noms]
            if gardes:                                      # only what this part reads
                y = ast.Import(names=gardes) if isinstance(x, ast.Import) else ast.ImportFrom(module=x.module, names=gardes, level=x.level)
                racine = "" if isinstance(x, ast.ImportFrom) and x.level else (x.module if isinstance(x, ast.ImportFrom) else x.names[0].name).split(".")[0]
                groupes[2 if not racine else 0 if racine in sys.stdlib_module_names else 1].append(ast.unparse(y))
        besoin[p] = {ou[x] for x in noms if x in ou}
        for q in textes:
            if q in besoin[p]:
                ligne = f"from .{q} import " + ", ".join(sorted((x for x in noms if ou.get(x) == q), key=lambda s: (s.lstrip("_").lower(), s)))
                groupes[2] += _plier(ligne)
        lignes = "\n\n".join("\n".join(g) for g in groupes.values() if g)
        out[f"{p}.py"] = f'"""{PLAN[p][0]}{chr(10) if chr(10) in PLAN[p][0] else ""}"""\n' + "from __future__ import annotations\n\n" + lignes + ("\n\n" if lignes else "") + _debut(t)
    ordre: list[str] = []
    while len(ordre) < len(textes):
        libres = [p for p in textes if p not in ordre and besoin[p] <= set(ordre)]
        if not libres:
            raise Refus(f"parts that need one another: { {p: sorted(besoin[p] - set(ordre)) for p in textes if p not in ordre} }")
        ordre.append(libres[0])
    out["api.py"] = PORTE.format(liste="\n".join(f"  {p:<15} {PLAN[p][0].split(chr(10))[0].split(':')[0].rstrip('.')}" for p in ordre),
                                 imports="\n".join(f"    {p}," for p in ordre), parties=", ".join(ordre) + ",")
    out["api.py"] = re.sub(r"^PARTIES = \((.*)\)$", lambda m: "PARTIES = (" + "\n           ".join(_lignes(m.group(1), 110)) + ")", out["api.py"], flags=re.M)
    return out


def _debut(t: str) -> str:
    return t if not re.match(r"(@|def |async def |class |#[^\n]*\n(?:#[^\n]*\n)*(?:@|def |async def |class ))", t) else "\n" + t


def _lignes(s: str, n: int) -> list[str]:
    out = [""]
    for m in s.split(" "):
        if len(out[-1]) + len(m) > n:
            out.append("")
        out[-1] = (out[-1] + " " + m).strip()
    return out


def _plier(ligne: str) -> list[str]:
    if len(ligne) <= 140:
        return [ligne]
    tete, noms = ligne.split(" import ")
    return [f"{tete} import (", *[f"    {x}" for x in _lignes(noms + ",", 130)], ")"]


# ------------------------------------------------------------------------------------------------------------ the proof
def empreintes(src: str) -> Counter:
    return Counter(t.strip("\n") for _, t in blocs(src))


def verifier(origine: str | None, pkg: Path = PKG) -> list[str]:
    """What is wrong with the parts as they are on the disk."""
    textes = {p: (pkg / f"{p}.py").read_text(encoding="utf-8") for p in apitext.parties(pkg)}
    bad = fautes(textes)
    fichiers = {p.stem for p in pkg.glob("api_*.py")}
    if fichiers != set(textes):
        bad.append(f"files and PARTIES differ: {sorted(fichiers ^ set(textes))}")
    try:
        compile(apitext.recoller(list(textes.values())), "api", "exec")
    except SyntaxError as e:
        bad.append(f"the parts put back together do not compile: {e}")
    if origine is not None:
        a, b = empreintes(origine), sum((empreintes(t) for t in textes.values()), Counter())
        bad += [f"lost: {t[:80]!r}" for t in (a - b)] + [f"added: {t[:80]!r}" for t in (b - a)]
    return bad


def ecrire(fichiers: dict[str, str], pkg: Path = PKG) -> None:
    for nom, t in fichiers.items():
        (pkg / nom).write_text(t, encoding="utf-8")


def entier(ref: str) -> str:
    """The whole api.py of a commit; a commit whose server is already cut has none."""
    s = subprocess.run(["git", "show", f"{ref}:suptracker/suptracker/api.py"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    if re.search(r"^PARTIES = ", s, re.M):
        raise Refus(f"{ref}: api.py is already cut there")
    return s


def porter(base: str, branche: str, pkg: Path = PKG, dire=print) -> int:
    """Three-way merge, part by part. Returns the number of conflicts (left in the files, with git's marks)."""
    a, b, conflits = couper(entier(base), lambda *_: None), couper(entier(branche), dire), 0
    for nom in sorted(set(a) | set(b)):
        if a.get(nom) == b.get(nom):
            continue
        with tempfile.TemporaryDirectory() as d:
            for k, t in (("base", a.get(nom, "")), ("branche", b.get(nom, ""))):
                (Path(d) / k).write_text(t, encoding="utf-8")
            if not (pkg / nom).exists():
                (pkg / nom).write_text("", encoding="utf-8")
            r = subprocess.run(["git", "merge-file", "-L", "ici", "-L", base, "-L", branche, str(pkg / nom), f"{d}/base", f"{d}/branche"], check=False).returncode
        dire(f"  {nom}: {'merged' if r == 0 else f'{r} conflict(s) to settle by hand'}")
        conflits += max(r, 0)
    return conflits


# ------------------------------------------------------------------------------------------------------------ the readers
CHEMIN = r"(?:ROOT|RACINE|H|PKG|pkg|SRC)"
LECTEURS = [(re.compile(rf'\({CHEMIN} / "suptracker" / "api\.py"\)|\({CHEMIN} / "suptracker/api\.py"\)|\((?:PKG|pkg|SRC) / "api\.py"\)'), "apitext.API"),
            (re.compile(rf'{CHEMIN} / "suptracker" / "api\.py"|{CHEMIN} / "suptracker/api\.py"|(?:PKG|pkg|SRC) / "api\.py"'), "apitext.API"),
            (re.compile(r"\bPath\((?:api|API|A|_api|api_mod)\.__file__\)"), "apitext.API")]
# a reader that takes the module by its name (`f"{k}.py"`), in a file that names « api »
PAR_CLE = (re.compile(rf'(?<!chemin)\(((?:{CHEMIN} / "suptracker"|PKG) / f"\{{\w+\}}\.py")\)\.read_text\('), r"apitext.chemin(\1).read_text(")
MODULES = re.compile(r'sorted\(\((?:ROOT|RACINE) / "suptracker"\)\.glob\("\*\.py"\)\)|sorted\(PKG\.glob\("\*\.py"\)\)')
# the red teams that reach the server another way: (file, its text, the text instead). A line that has changed is said, to be settled by hand
REPRISES = [
    ("redteam_analytics.py", 'cache[name] = (ROOT / "suptracker" / name).read_text()', 'cache[name] = apitext.chemin(ROOT / "suptracker" / name).read_text()'),
    ("redteam_bloque.py", 'x in ("static/app.js", "aides.py", "liste.py", "api.py"))', 'x in ("static/app.js", "aides.py", "liste.py", "api.py"))\nAPI = apitext.API'),
    ("redteam_lieux_metiers.py", 'x in ("static/app.js", "metiers.py", "api.py"))', 'x in ("static/app.js", "metiers.py", "api.py"))\nAPI = apitext.API'),
    ("redteam_memes_chiffres.py", 'x in ("rapports.py", "voeux.py", "api.py", "static/app.js"))', 'x in ("rapports.py", "voeux.py", "api.py", "static/app.js"))\nAPI_PY = apitext.API'),
    ("redteam_google11.py", '(ROOT / "suptracker" / p).read_text(', 'apitext.chemin(ROOT / "suptracker" / p).read_text('),
    ("redteam_refus11.py", '(ROOT / "suptracker" / p).read_text(', 'apitext.chemin(ROOT / "suptracker" / p).read_text('),
    ("redteam_textes14.py", '(ROOT / "suptracker" / FILES[k]).read_text(', 'apitext.chemin(ROOT / "suptracker" / FILES[k]).read_text('),
    ("redteam_langage.py", 'py_visible(ROOT / "suptracker" / f)', 'py_visible(apitext.chemin(ROOT / "suptracker" / f))'),
    ("redteam_seo.py", 'py_visible = [ROOT / "suptracker" / f for f in', 'py_visible = [apitext.chemin(ROOT / "suptracker" / f) for f in'),
    ("redteam_tenir.py", 'return ((ROOT / "scripts" if name in SCRIPTS else PKG) / f"{name}.py").read_text()',
     'return apitext.chemin((ROOT / "scripts" if name in SCRIPTS else PKG) / f"{name}.py").read_text()'),
    ("redteam_janvier.py", 'return self.py.get(nom) or p.read_text(encoding="utf-8")', 'return self.py.get(nom) or apitext.chemin(p).read_text(encoding="utf-8")'),
    ("redteam_janvier.py", 'if m != "search" and (not m', 'if m != "search" and not m.startswith("api_") and (not m'),
    ("redteam_janvier.py", "KeyError in api.formation_page", "KeyError in api_pages.formation_page"),
    ("redteam_liste_legere.py", 'src = Path(mod.__file__).read_text(', 'src = apitext.chemin(mod.__file__).read_text('),
    ("redteam_comparateur.py", 'exec(compile(src.replace(old, new), api.__file__, "exec"), api.__dict__)  # noqa: S102 - our own source', "apitext.poser(api, src.replace(old, new))"),
    ("redteam_comparateur.py", 'exec(compile(body.replace(old, new).replace(old2, new2), api.__file__, "exec"), api.__dict__)  # noqa: S102',
     "apitext.poser(api, body.replace(old, new).replace(old2, new2))"),
    ("redteam_securite.py", 'lambda _c: api.__dict__.pop("hasattr", None)', 'lambda _c: delattr(api, "hasattr")'),
]
# those which hold the package's files by name, « api.py » among them
PAR_NOM = ("redteam_annees.py", "redteam_justes.py", "redteam_ouisi.py", "redteam_zone_unique.py", "redteam_moyennes_admis.py")
SANS = ("apitext.py", "decoupe_api.py", "comparer_api.py", "redteam_api_parties.py")


def lecteurs(racine: Path = ROOT, dire=print) -> list[str]:
    """The scripts and tests that open api.py take `apitext.API` instead; returns the files changed. Run again, it changes nothing more."""
    out = []
    for f in sorted([*(racine / "scripts").glob("*.py"), *(racine / "tests").glob("*.py")]):
        if f.name in SANS:
            continue
        t = s = f.read_text(encoding="utf-8")
        for rx, mis in LECTEURS:
            t = rx.sub(mis, t)
        if NOMME.search(t):
            t = PAR_CLE[0].sub(PAR_CLE[1], t)
        if f.name in PAR_NOM:
            t = MODULES.sub("apitext.fichiers()", t)
        for nom, ancien, nouveau in REPRISES:
            if nom == f.name and nouveau not in t:
                if ancien not in t:
                    dire(f"  {nom}: to settle by hand, no longer there: {ancien[:90]}")
                t = t.replace(ancien, nouveau)
        if t != s:
            f.write_text(_importer(t), encoding="utf-8")
            out.append(f.name)
    return out


def _importer(t: str) -> str:
    """Adds the import, after the first line that puts scripts/ on the path, else (scripts/ is then a namespace) the one that puts the root."""
    if re.search(r"^(import apitext|from scripts import apitext)\b", t, re.M):
        return t
    corps, lignes = ast.parse(t).body, t.splitlines(keepends=True)
    chemins = [(n.end_lineno, ast.unparse(n)) for n in corps if re.search(r"path(\.insert\(|\[:0\])", ast.unparse(n)) and not isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    la = next((n for n, x in chemins if "scripts" in x or "abspath(__file__)" in x or x.endswith(".resolve().parent))")), None)
    if la is not None:
        lignes.insert(la, "import apitext  # noqa: E402  (sprint 8.3: the server, whole)\n")
    else:
        la = chemins[0][0] if chemins else [n for n in corps if isinstance(n, (ast.Import, ast.ImportFrom))][-1].end_lineno
        lignes.insert(la, "from scripts import apitext  # noqa: E402  (sprint 8.3: the server, whole)\n")
    return "".join(lignes)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--verifier", action="store_true")
    p.add_argument("--origine", help="a commit whose api.py is whole: every one of its blocks must be in the parts, unchanged")
    p.add_argument("--porter", nargs=2, metavar=("BASE", "BRANCHE"))
    p.add_argument("--lecteurs", action="store_true")
    a = p.parse_args()
    origine = entier(a.origine) if a.origine else None
    if a.lecteurs:
        r = lecteurs()
        print(f"{len(r)} files now read the server through apitext:", ", ".join(r))
        return 0
    if a.porter:
        n = porter(*a.porter)
        if n:
            return 1
    elif not a.verifier:
        origine = API.read_text(encoding="utf-8")
        if re.search(r"^PARTIES = ", origine, re.M):
            print("api.py is already cut: --verifier, or --porter <base> <branche>")
            return 1
        ecrire(couper(origine))
    bad = verifier(origine)
    for x in bad[:30]:
        print(" -", x)
    for q in apitext.parties():
        print(f"  {q + '.py':<20} {len((PKG / f'{q}.py').read_text(encoding='utf-8').splitlines()):>5} lines")
    print("the parts are right" if not bad else f"{len(bad)} faults", "(every original block moved once, unchanged)" if origine and not bad else "")
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Refus as e:
        print("refused:", e)
        sys.exit(1)
