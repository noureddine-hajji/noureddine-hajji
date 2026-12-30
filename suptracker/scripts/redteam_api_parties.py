"""Red team of the server cut into parts (sprint 8.3): `suptracker/api_*.py` behind the front door `api.py`.

    python scripts/redteam_api_parties.py            # all but AP5: no warehouse needed
    python scripts/redteam_api_parties.py --real     # AP5 too, on the real warehouse

  AP1 each part is a real module: every name it reads is defined or imported, a name lives in one part only, a part imports only the
      parts loaded before it (no cycle), no `global` (the other parts and the door would keep the former value)
  AP2 one app, each address answered by one route, the middlewares around every route in their order (security outermost)
  AP3 the front door: every name readable, a name set there is set in every part that uses it and comes back; the memos, the counters and
      the connection are ONE object for all the parts
  AP4 no script or test opens api.py as if it still held the server (scripts/apitext.py reads it whole)
  AP5 (--real) the parts put back together as one module answer the same bytes as the parts
  AP6 mutation test
  AP7 the order of the routes: the door loads the parts in the order of PARTIES and the routes are declared in it; of two routes that answer one
      address, the more precise one is first (« /api/projet/liste » before « /api/projet/{cod} »), whatever parts they are in
  AP8 an edit in any part selects, on a draft push, at least the tests that read the server (scripts/tiers.py)
  AP9 the tool that cuts (scripts/decoupe_api.py, while it exists): two parts that come to need one another are said name by name, settled
      by moving a helper, refused when the name answers a request or is long
The comparison with the server before the cut is scripts/comparer_api.py (766 calls), run when the code is moved, not at each PR.
"""
from __future__ import annotations

import argparse
import ast
import asyncio
import builtins
import os
import re
import symtable
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402

CHECKS = []
MIDDLEWARES = ["_security", "_prive", "_cache_policy", "_count_server_errors", "GZipMiddleware"]
MODULE = ("__file__", "__name__")
DIRECT = re.compile(r'/ "(?:suptracker/)?api\.py"|\bPath\((?:api|API|A|_api|api_mod)\.__file__\)|open\([^)]*\bapi\.py')
CLE = re.compile(r'(?<!chemin)\([^()]*(?:/ "suptracker"|\bPKG) / f"\{\w+\}\.py"\)\.read_text')
NOMME = re.compile(r"""["']api["']""")          # the file names the module « api » somewhere: its readers by name must go through apitext
# the same reader fed by a table of files (`ROOT / "suptracker" / FILES[k]`) that holds « api.py »
TABLE = re.compile(r'(?<!chemin)\([^()]*(?:/ "suptracker"|\bPKG) / \w+(?:\[\w+\])?\)\.read_text')
TABLE_PY = re.compile(r"""^(\w+) = [{\[(][^}\])]*["']api\.py["']""", re.M)
OUTILS = ("apitext.py", "decoupe_api.py", "comparer_api.py", "redteam_api_parties.py")


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


# ------------------------------------------------------------------------------------------------------------ reading a part
def definis(n: ast.stmt) -> list[str]:
    """The names a top-level statement defines."""
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [n.name]
    cibles = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, (ast.AnnAssign, ast.AugAssign, ast.For)) else []
    out = [x.id for c in cibles for x in ast.walk(c) if isinstance(x, ast.Name)]
    if isinstance(n, (ast.For, ast.If, ast.With, ast.Try)):
        out += [d for m in n.body for d in definis(m)]
    return out


def lus(texte: str) -> set[str]:
    """The names of the module a text reads (never a local of its functions), its annotations included."""
    out = set()

    def descend(t):
        for s in t.get_symbols():
            if s.is_referenced() and (s.is_global() or t.get_type() == "module"):
                out.add(s.get_name())
        for c in t.get_children():
            descend(c)
    descend(symtable.symtable(texte, "bloc", "exec"))
    for n in ast.walk(ast.parse(texte)):
        for a in [getattr(n, "annotation", None), getattr(n, "returns", None)]:
            if a is not None:
                out |= {x.id for x in ast.walk(a) if isinstance(x, ast.Name)}
    return out


def fautes(textes: dict[str, str]) -> list[str]:
    """What is wrong with the parts, given in the order the door loads them."""
    bad, noms, ou = [], list(textes), {}
    for p, t in textes.items():
        for n in ast.parse(apitext.corps(t)[1]).body:
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                bad.append(f"{p}: an import below the code: {ast.unparse(n)}")
            for x in definis(n):
                if ou.setdefault(x, p) != p:
                    bad.append(f"{x} is defined in {ou[x]} and in {p}")
    for i, (p, t) in enumerate(textes.items()):
        entete, reste = apitext.corps(t)
        offerts = {a.asname or a.name.split(".")[0] for x in entete for a in x.names} | {x for x, q in ou.items() if q == p}
        for x in entete:
            if isinstance(x, ast.ImportFrom) and x.level and ((x.module or "").startswith("api") or any(a.name.startswith("api") for a in x.names)):
                if x.module not in noms[:i]:
                    bad.append(f"{p} imports {x.module or x.names[0].name}, which is not a part loaded before it")
                bad += [f"{p} takes {a.name} from {x.module}, which does not define it" for a in x.names if ou.get(a.name) != x.module]
        bad += [f"{p} reads {x}, neither defined nor imported there" for x in sorted(lus(reste)) if x not in offerts and not hasattr(builtins, x) and x not in MODULE]
        bad += [f"{p}: a `global` statement" for n in ast.walk(ast.parse(reste)) if isinstance(n, ast.Global)]
    return bad


class Ctx:
    def __init__(self, real: bool = False, db: str | None = None, **over):
        self.real, self.db = real, db or str(ROOT / "data" / "suptracker.duckdb")
        self.porte = over.get("porte") or (apitext.PKG / "api.py").read_text(encoding="utf-8")
        self.textes = over.get("textes") or {p: (apitext.PKG / f"{p}.py").read_text(encoding="utf-8") for p in apitext.parties()}
        self.fichiers = {p.stem for p in apitext.PKG.glob("api_*.py")}
        self.scripts = over.get("scripts") or {p.name: p.read_text(encoding="utf-8") for d in ("scripts", "tests") for p in (ROOT / d).glob("*.py") if p.name not in OUTILS}


@check("AP1 the parts: names defined once and imported where they are read, no cycle, no `global`")
def ap1(c):
    bad = fautes(c.textes)
    if c.fichiers != set(c.textes):
        bad.append(f"files and PARTIES differ: {sorted(c.fichiers ^ set(c.textes))}")
    return bad, f"{len(c.textes)} parts, {sum(t.count(chr(10)) for t in c.textes.values())} lines"


@check("AP2 one app, one route per address and method, the middlewares in their order")
def ap2(c, app=None):
    from suptracker import api
    app, bad, vus = app or api.app, [], {}
    for r in app.router.routes:
        for m in getattr(r, "methods", None) or ["*"]:
            k = (m, re.sub(r"\{[^}]*\}", "{}", r.path))
            if k in vus:
                bad.append(f"{k} is answered twice")
            vus[k] = r
    noms = [getattr(m.kwargs.get("dispatch"), "__name__", None) or m.cls.__name__ for m in app.user_middleware]
    if noms != MIDDLEWARES:
        bad.append(f"middlewares {noms}")
    if list(c.textes)[-1] != "api_serveur" or list(c.textes)[0] != "api_socle":
        bad.append("api_socle comes first and api_serveur last")
    if len([p for p in c.textes if re.search(r"\bFastAPI\(", c.textes[p])]) != 1:
        bad.append("more than one app")
    return bad, f"{len(vus)} addresses and methods"


@check("AP3 the front door: read, set and removed everywhere; one memo, one connection, one count of tries for all the parts")
def ap3(c, porte=None):
    from suptracker import api
    p, bad = porte or api, []
    for part in p.PARTIES:
        bad += [f"{part.__name__}.{k} is not the door's" for k, v in vars(part).items() if not k.startswith("__") and vars(p).get(k, bad) is not v]
    for nom in ("_con", "SEO", "COMPARE_GARDE", "PlainTextResponse", "hasattr"):          # the last one: a builtin a red team replaces
        connu, vrai, faux = nom in vars(p), vars(p).get(nom), object()
        chez = [m for m in p.PARTIES if nom in vars(m)] or list(p.PARTIES)
        setattr(p, nom, faux)
        if any(vars(m).get(nom) is not faux for m in chez) or getattr(p, nom) is not faux:
            bad.append(f"{nom}: set at the door, not in every part")
        if connu:
            setattr(p, nom, vrai)
        else:
            delattr(p, nom)
        if any(vars(m).get(nom) is not vrai for m in chez):
            bad.append(f"{nom}: not put back")
    return bad, f"{len(p.PARTIES)} parts"


@check("AP4 nobody opens api.py as if it still held the server")
def ap4(c):
    bad = []
    for f, t in c.scripts.items():
        cle, tables = NOMME.search(t), re.compile("|".join([rf"\b{x}\b" for x in TABLE_PY.findall(t)]) or "(?!)")
        bad += [f"{f}:{i}" for i, ligne in enumerate(t.splitlines(), 1) if not ligne.lstrip().startswith("#")
                and (DIRECT.search(ligne) or cle and CLE.search(ligne) or TABLE.search(ligne) and tables.search(ligne))]
    return bad, f"{len(c.scripts)} files; remedy: python scripts/decoupe_api.py --lecteurs, or apitext.API"


APPELS = [("GET", "/api/formation/{0}"), ("GET", "/api/compare?ids={0},{1}"), ("GET", "/api/planb/{0}?mention=ab&serie=bt"), ("GET", "/api/voeux?ids={0},{1}&serie=bp&mention=b"),
          ("GET", "/api/search/codes?q=droit"), ("GET", "/api/search?q={0}"), ("GET", "/formation/{0}"), ("GET", "/api/meta"), ("GET", "/api/journey/vocab"), ("GET", "/"),
          ("GET", "/api/formation/{0}?x=1"), ("HEAD", "/kit"), ("GET", "/inconnue"), ("GET", "/api/inconnue"), ("GET", "/api/version"), ("GET", "/api/contact/messages"),
          ("GET", "/readyz"), ("GET", "/sitemap.xml"), ("GET", "/api/carte/avant?cod={1}"), ("GET", "/api/calendrier")]


@check("AP5 real: the parts and the same code in one module answer the same bytes")
def ap5(c, api=None):
    if not c.real:
        return [], "skipped: no real warehouse asked"
    import comparer_api as CMP
    from suptracker import api as vrai
    avant = {k: os.environ.get(k) for k in ("SUPTRACKER_DB", "SUPTRACKER_ANALYTICS")}
    os.environ.update({"SUPTRACKER_DB": c.db, "SUPTRACKER_ANALYTICS": "off"})
    try:
        vrai._con.cache_clear()
        cods = [r["cod_aff_form"] for r in vrai.rows("SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY md5(cod_aff_form) LIMIT 2")]
        un = types.ModuleType("suptracker.api_entier")
        un.__package__, un.__file__ = "suptracker", str(apitext.API)
        exec(compile(apitext.recoller(list(c.textes.values())), un.__file__, "exec"), un.__dict__)  # noqa: S102 - our own source
        for m in (vrai, un):
            m._con().execute("SET threads = 1")       # several threads change the order of the ties, before the cut as after it
        bad = []

        async def tout():
            for i, (m, u) in enumerate(APPELS):
                call = {"method": m, "target": u.format(*cods), "headers": {}, "body": None}
                a, b = await CMP._demander((api or vrai).app, call, i), await CMP._demander(un.app, call, i)
                if a != b:
                    bad.append(f"{m} {u}: {a[0]} / {b[0]}, {len(a[2])} / {len(b[2])} bytes")
        asyncio.run(tout())
        un._con.cache_clear()
        return bad, f"{len(APPELS)} calls"
    finally:
        for k, v in avant.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        vrai._con.cache_clear()


@check("AP7 the parts loaded in the order of PARTIES; of two routes that answer one address, the more precise one first")
def ap7(c, routes=None):
    import comparer_api as CMP
    from suptracker import api
    m, bad = re.search(r"^from \. import \(\n(.*?)^\)", c.porte, re.M | re.S), []
    charges = re.findall(r"\w+", m.group(1)) if m else []
    if charges != [x for x in re.findall(r"\w+", re.search(r"^PARTIES = \(([^)]*)\)", c.porte, re.M).group(1))]:
        bad.append(f"the door loads {charges}, not in the order of PARTIES")
    rs = list(routes or api.app.router.routes)
    rang = {p.__name__: i for i, p in enumerate(api.PARTIES)}
    vus = [rang[r.endpoint.__module__] for r in rs if getattr(getattr(r, "endpoint", None), "__module__", None) in rang]
    if vus != sorted(vus):
        bad.append("the routes are not declared in the order of PARTIES")
    pairs = CMP.recouvrements(rs)
    for gagne, perd, u, _ in pairs:
        if not (u == gagne and u != perd):          # the winner writes the address word for word, the other one only fits it
            bad.append(f"{u}: {gagne} answers before {perd}, which is as precise or more")
    if len(rs) > 50 and ["/api/projet/liste", "/api/projet/{cod}"] not in [x[:2] for x in pairs]:
        bad.append("the pair /api/projet/liste, /api/projet/{cod} is no longer seen: this check reads nothing")
    return bad, f"{len(rs)} routes, {len(pairs)} addresses that two of them answer"


@check("AP8 an edit in any part selects the tests that read the server")
def ap8(c, lecteurs=None):
    import tiers
    lit, bad, n = lecteurs or tiers.module_readers, [], []
    serveur = lit("api", ROOT) | lit("apitext", ROOT)
    for p in c.textes:
        got = lit(p, ROOT)
        n.append(len(got))
        if serveur - got:
            bad.append(f"{p}: {len(got)} test files, without {len(serveur - got)} readers of the server")
    if len(serveur) < 100:
        bad.append(f"only {len(serveur)} test files read the server")
    return bad, f"{len(serveur)} test files read the server; per part {min(n)} to {max(n)}"


def _outil(ancien: str = "", nouveau: str = ""):
    """decoupe_api.py, one line changed."""
    p = ROOT / "scripts" / "decoupe_api.py"
    src = p.read_text(encoding="utf-8")
    if ancien and src.count(ancien) != 1:
        raise LookupError(ancien[:60])
    m = types.ModuleType("decoupe_api_essai")
    m.__file__ = str(p)
    exec(compile(src.replace(ancien, nouveau) if ancien else src, str(p), "exec"), m.__dict__)  # noqa: S102 - our own source
    return m


@check("AP9 the tool: a loop between two parts is said, settled when a helper is enough, refused when a route or a long function makes it")
def ap9(c, outil=None, cas=()):
    if outil is None and not (ROOT / "scripts" / "decoupe_api.py").exists():
        return [], "the tool is gone, as planned"
    o, bad = outil or _outil(), []
    entier = apitext.recoller(list(c.textes.values()))
    plan, avant = dict(o.PLAN), o.empreintes(entier)

    def coupe(change=None, ajout=""):
        """(the files or None, what the tool says) with `change` {name: (from, to)} made to PLAN and `ajout` written under the server."""
        o.PLAN.clear()
        o.PLAN.update(plan)
        for nom, (de, vers) in (change or {}).items():
            o.PLAN[de] = (plan[de][0], re.sub(rf"(?<!\S){nom}(?!\S)", "", plan[de][1]))
            o.PLAN[vers] = (o.PLAN[vers][0], f"{o.PLAN[vers][1]} {nom}")
        dit = []
        try:
            return o.couper(entier + ajout, dit.append), "\n".join(dit)
        except o.Refus as e:
            return None, f"{e}"
        finally:
            o.PLAN.clear()
            o.PLAN.update(plan)

    def juste(f, combien=0):
        """Nothing wrong in the parts, every block of the server there once."""
        parts = re.findall(r"\w+", re.search(r"^PARTIES = \(([^)]*)\)", f["api.py"], re.M).group(1))
        n = sum((o.empreintes(f[f"{p}.py"]) for p in parts), type(avant)())
        return not fautes({p: f[f"{p}.py"] for p in parts}) and not avant - n and sum((n - avant).values()) == combien and parts[-1] == "api_serveur"

    aide = "\n\ndef _zz_contact(x):\n    return {0}(x)\n"                   # the reader: a new function of the part of the contact form, which api_serveur does not read
    chez = {"_zz_contact": ("api_socle", "api_contact")}

    def tel_quel():
        f, dit = coupe()
        return f is not None and juste(f) and "need one another" not in dit, dit

    def base():                                     # what happened on 29 December 2026: calendrier_ics came to call _base, which PLAN put with the pages
        f, dit = coupe({"_base": ("api_socle", "api_pages")})
        return f is not None and juste(f) and "def _base(" in f["api_socle.py"] and all(x in dit for x in (
            "api_reperes reads _base, defined in api_pages", "calendrier_ics", "api_pages reads _recente", "settled: _base")), dit

    def deux():                                     # a helper that reads another one, both in the part loaded last: both move
        f, dit = coupe({**chez, "_aide_un": ("api_socle", "api_serveur"), "_aide_deux": ("api_socle", "api_serveur")},
                       "\n\ndef _aide_un(x):\n    return x\n\n\ndef _aide_deux(x):\n    return _aide_un(x)\n" + aide.format("_aide_deux"))
        return f is not None and juste(f, 3) and "settled: _aide_deux, _aide_un" in dit and "def _aide_un" in f["api_socle.py"], dit

    def route():
        f, dit = coupe(chez, aide.format("healthz"))
        return f is None and all(x in dit for x in ("api_contact reads healthz, defined in api_serveur", "_zz_contact", "answers requests")), dit

    def longue():
        f, dit = coupe({**chez, "_longue": ("api_socle", "api_serveur")}, "\n\ndef _longue(x):\n" + "    x += 1\n" * 60 + "    return x\n" + aide.format("_longue"))
        return f is None and "62 lines, more than a helper" in dit, dit
    faits = [t for t in (tel_quel, base, deux, route, longue) if not cas or t.__name__ in cas]
    for t in faits:
        ok, dit = t()
        if not ok:
            bad.append(f"{t.__name__}: {dit[:300]}")
    return bad, f"{len(faits)} cuts of the server in memory"


def _change(textes: dict, part: str, old: str, new: str) -> dict:
    if textes[part].count(old) < 1:
        raise LookupError(f"{part}: {old[:60]}")
    return {**textes, part: textes[part].replace(old, new, 1)}


def _porte(source: str):
    """A front door made from another text, on the parts already loaded (each one's names put back by the caller's check itself)."""
    m = types.ModuleType("suptracker.porte_mutante")
    m.__package__ = "suptracker"
    sys.modules[m.__name__] = m
    try:
        exec(compile(source, "porte", "exec"), m.__dict__)  # noqa: S102 - our own source
    finally:
        sys.modules.pop(m.__name__, None)
    return m


@check("AP6 mutation test: every seeded bug is caught")
def ap6(c):
    from fastapi import FastAPI
    t, vivants = c.textes, []

    def essai(nom, fn):
        try:
            if not fn()[0]:
                vivants.append(nom)
        except LookupError as e:
            vivants.append(f"{nom}: anchor gone {e}")

    def avec(**k):
        return Ctx(real=False, **k)
    for nom, textes in {
            "a cycle": lambda: _change(t, "api_socle", "from . import config\n", "from . import config\nfrom .api_pages import _shell\n"),
            "the door imported by a part": lambda: _change(t, "api_zones", "from . import config\n", "from . import config\nfrom . import api\n"),
            "an import lost": lambda: _change(t, "api_zones", "from . import voeux as VX\n", ""),
            "a name of an annotation lost": lambda: _change(t, "api_audience", "BackgroundTasks, ", ""),
            "a function copied into two parts": lambda: {**t, "api_contact": t["api_contact"] + "\n\ndef _shell():\n    return ''\n"},
            "a `global`": lambda: _change(t, "api_zones", "    return CA.facets(", "    global ZONES_MEMO\n    return CA.facets("),
            "a part not listed": lambda: {k: v for k, v in t.items() if k != "api_contact"}}.items():
        essai(nom, lambda: ap1(avec(textes=textes())))
    essai("the middlewares not last", lambda: ap2(avec(textes={"api_serveur": t["api_serveur"], **t})))
    essai("an app without its middlewares", lambda: ap2(c, FastAPI()))
    for nom, a, b in (("set at the door only", "for p in [p for p in PARTIES if nom in vars(p)] or PARTIES:", "for p in ():"),
                      ("set in the first part only", "[p for p in PARTIES if nom in vars(p)] or PARTIES", "[p for p in PARTIES if nom in vars(p)][:1] or PARTIES"),
                      ("a builtin replaced nowhere", " or PARTIES:", ":"), ("never removed", "vars(p).pop(nom, None)", "pass"),
                      ("a plain module", "sys.modules[__name__].__class__ = _Porte", "pass")):
        essai(nom, lambda: _mute(c, a, b))
    essai("a red team reading the door", lambda: ap4(avec(scripts={"redteam_x.py": 'src = (ROOT / "suptracker" / "api.py").read_text()\n'})))
    essai("a red team reading the door by a name", lambda: ap4(avec(scripts={"redteam_x.py": 'src = {k: (ROOT / "suptracker" / f"{k}.py").read_text() for k in ("api", "cache")}\n'})))
    essai("a red team reading the door by a table of files", lambda: ap4(avec(scripts={"redteam_x.py": 'FILES = {"api": "api.py"}\nsrc = (ROOT / "suptracker" / FILES[k]).read_text()\n'})))
    essai("a red team reading the door by its module", lambda: ap4(avec(scripts={"redteam_x.py": "src = Path(api.__file__).read_text()\n"})))
    # AP7: the order of the parts and of the routes
    m = re.search(r"^from \. import \(\n(.*?)^\)", c.porte, re.M | re.S)
    essai("the parts loaded in the order of the alphabet", lambda: ap7(avec(porte=c.porte.replace(m.group(1), "".join(sorted(m.group(1).splitlines(True)))))))
    app = FastAPI()
    app.add_api_route("/x/{cod}", lambda cod: 1, methods=["GET"])
    app.add_api_route("/x/liste", lambda: 2, methods=["GET"])
    essai("a general route before the precise one", lambda: ap7(c, app.router.routes))
    from suptracker import api
    essai("the routes of two parts exchanged", lambda: ap7(c, list(api.app.router.routes)[::-1]))
    # AP8: the selection before this rule
    import tiers
    src = (ROOT / "scripts" / "tiers.py").read_text(encoding="utf-8")
    for nom, a in (("an edit in a part read by nobody", '*(("api", "apitext") if stem.startswith("api_") else ())'), ("the readers of apitext forgotten", ', "apitext") if')):
        def vieux(a=a):
            if src.count(a) != 1:
                raise LookupError(a)
            t2 = types.ModuleType("tiers_essai")
            t2.__file__ = tiers.__file__
            exec(compile(src.replace(a, "" if a.startswith("*") else ",) if"), "tiers", "exec"), t2.__dict__)  # noqa: S102 - our own source
            return ap8(c, t2.module_readers)
        essai(nom, vieux)
    outils = (("a route moved by itself", "self.agit = not self.noms or", "self.agit = False and", "route"),
              ("a long function moved by itself", "elif n > MAX_LIGNES:", "elif False:", "longue"),
              ("a helper moved without what it reads", "todo += [c for x in b.lit for c in chez.get(x, [])]", "pass", "deux"),
              ("a part that needs the last one not seen", "if q == SERVEUR or atteint", "if atteint", "deux"),
              ("a loop settled in silence", '        dire(f"  {texte}\\n  settled', '        str(f"  {texte}\\n  settled', "base"),
              ("a loop refused, never settled", "        if not choix:", "        if True:", "base"))
    if (ROOT / "scripts" / "decoupe_api.py").exists():
        for nom, a, b, cas in outils:
            essai(nom, lambda: ap9(c, _outil(a, b), (cas,)))
    n = 23 + (len(outils) if (ROOT / "scripts" / "decoupe_api.py").exists() else 0)
    return vivants, f"{n - len(vivants)}/{n} seeded bugs caught"


def _mute(c, a, b):
    """AP3 on a door with one line changed; the parts get their own names back whatever the mutant left."""
    from suptracker import api
    if c.porte.count(a) != 1:
        raise LookupError(a[:60])
    garde = [(p, dict(vars(p))) for p in api.PARTIES]
    try:
        return ap3(c, _porte(c.porte.replace(a, b)))
    except Exception as e:  # noqa: BLE001 - a door that cannot be written is caught
        return [f"{type(e).__name__}"], ""
    finally:
        for p, d in garde:
            for k in set(vars(p)) - set(d):
                del vars(p)[k]
            vars(p).update(d)


def run(real: bool = False, db: str | None = None, only=None) -> list[dict]:
    c, out = Ctx(real, db), []
    for nom, fn in CHECKS:
        if only and nom.split()[0] not in only:
            continue
        try:
            bad, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            bad, detail = [f"error {type(e).__name__}: {e}"], ""
        out.append({"check": nom, "ok": not bad, "detail": f"{detail}; {bad[:6]}" if bad else detail})
        print(("PASS " if not bad else "FAIL ") + nom + " - " + out[-1]["detail"])
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--db")
    ap.add_argument("--checks")
    a = ap.parse_args()
    sys.exit(0 if all(r["ok"] for r in run(a.real, a.db, set(a.checks.split(",")) if a.checks else None)) else 1)
