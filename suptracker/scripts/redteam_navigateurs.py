"""Red team of the old browsers (owner, January 2027): nothing the browser receives is beyond an iPhone kept on iOS 15 (6s, 7, first SE).

    python scripts/redteam_navigateurs.py [--real]
    python scripts/redteam_navigateurs.py --table <@mdn/browser-compat-data/data.json>     writes scripts/navigateurs_ios15.json again

All the page code is ONE script: one piece of syntax the browser cannot read and no page of the app opens. A lookbehind in a pattern did that from
18 December 2026 to January 2027 on every WebKit before iOS 16.4. The floor is iOS 15.0. The parser is acorn, the copy Node carries (Node is on every
runner, nothing to install); scripts/navigateurs_lire.js says what it refuses and why. The names come from MDN's compatibility data, not from memory.

  NA1 every script of the site is read (static/**/*.js; no other script in index.html, in the app's own loads nor in the server's pages) and holds no
      syntax beyond ECMAScript 2021 and no lookbehind, in a pattern or in a text
  NA2 no call to something later than iOS 15.0, unless the code checks it is there (each use of a name kept in a variable too) or brings its own version,
      outside any function that may never run
  NA3 the style sheets: no rule an old WebKit drops whole with the page's look (a late selector in a plain list, ranges in @media, nesting, @layer, @container),
      no unit or colour function (`rgb(from …)` included) later than iOS 15.0 without its fallback
  NA4 the contact links: `ctTrouve` finds exactly what the pattern with the lookbehind finds (the same places, groups and texts), on hostile texts
      and, with --real, on every fiche, jury report, criterion and open day that prints a contact
  NA5 « Mon profil » without `requestSubmit`: the fields are checked, then « submit » is said once; a browser that has it keeps its own
  NA6 mutation test: every seeded bug is caught
  NA7 wiring and docs: README, journal, rules, test file and its CI duration
What it cannot see: a name that an older object has too (`filter` of an iterator, `union` given by the site itself), a window name the site also gives to a
variable, `window` or the flags of a pattern under another name, most late selectors in a script, and how a page looks. `:nth-child(1 of .b)` is not late: Safari 9.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import random
import re
import shutil
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (CLAUDE.md + .claude/rules)
import nodefile  # noqa: E402

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
TABLE = ROOT / "scripts" / "navigateurs_ios15.json"
LIRE = ROOT / "scripts" / "navigateurs_lire.js"
PLANCHER = 15.0
COEUR = ("Array", "String", "Object", "Promise", "RegExp", "Map", "Set", "Math", "Number", "TypedArray")     # never the name of a function of the site


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, real: bool = False):
        self.real = real
        self.js = {str(p.relative_to(STATIC)): p.read_text(encoding="utf-8") for p in sorted(STATIC.rglob("*.js"))}
        self.css = {str(p.relative_to(STATIC)): p.read_text(encoding="utf-8") for p in sorted(STATIC.rglob("*.css"))}
        self.html = {str(p.relative_to(STATIC)): p.read_text(encoding="utf-8") for p in sorted(STATIC.rglob("*.html"))}
        self.py = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "suptracker").glob("*.py"))}


# ------------------------------------------------------------------ the table of names
def depuis(c: dict | None, nom: str = "safari_ios", partiel: bool = False) -> float | None:
    """The first Safari on iOS that has it with nothing to turn on, inf when none, None when the data do not say.
    `partiel`: a first version that did less counts too (the name was there: `devicePixelRatio`, `::marker`)."""
    s = ((c or {}).get("support") or {}).get(nom)
    if s is None:
        return None
    best = float("inf")
    for x in s if isinstance(s, list) else [s]:
        if any(x.get(k) for k in ("flags", "prefix", "alternative_name")) or (x.get("version_removed") and not (partiel and x.get("partial_implementation"))):
            continue
        v = x.get("version_added")
        best = min(best, 0.0 if v is True else float(str(v).lstrip("≤").replace("preview", "inf")) if v else float("inf"))
    return best


def table(data: dict) -> dict:
    """{"js", "api": names every object that has them got after PLANCHER; "statiques": « Object.hasOwn »; "globaux": « structuredClone »;
    "fenetre": the late names MDN files under Window; "selecteurs": {CSS selector: its first iOS, null for none}; "relatives": the colours with `from`}."""
    membres, stat, glob = {}, {}, {}

    def groupe(o: dict, js: bool):
        for i, v in o.items():
            if i == "__compat":
                continue
            s = depuis(v.get("__compat"))
            if s is not None:
                glob.setdefault(i, []).append(s)
            for m, w in v.items():
                s = depuis(w.get("__compat")) if m not in ("__compat", i) and not m.endswith("_event") else None
                n = m.removesuffix("_static")
                if s is None or not n.isidentifier() or (js and "_" in n):
                    continue
                membres.setdefault(n, []).append((js and i in COEUR, s))
                if js or m.endswith("_static"):
                    stat.setdefault(f"{i}.{n}", []).append(s)
    b = data["javascript"]["builtins"]
    for o, js in ((b, True), (b["Intl"], True), (data["api"], False)):
        groupe(o, js)
    tard = lambda d: {n: l for n, l in d.items() if all((x[1] if isinstance(x, tuple) else x) > PLANCHER for x in l)}  # noqa: E731
    t = tard(membres)
    return {"js": sorted(n for n, l in t.items() if any(c for c, _ in l)), "api": sorted(n for n, l in t.items() if not any(c for c, _ in l)),
            "statiques": sorted(tard(stat)), "globaux": sorted(n for n in tard(glob) if n.isidentifier()),
            "fenetre": sorted(n for n, w in data["api"]["Window"].items() if n.isidentifier() and not n.startswith("__") and not n.endswith("_event")
                              and n not in glob and (depuis(w["__compat"], partiel=True) or 0) > PLANCHER),
            "selecteurs": selecteurs(data["css"]["selectors"]),
            "relatives": sorted(n for n, w in data["css"]["types"]["color"].items() if (depuis(w.get("relative_syntax", {}).get("__compat")) or 0) > PLANCHER)}


def selecteurs(d: dict) -> dict:
    """The selectors an iPhone on iOS 15.0 cannot read. Safari on the Mac says so too: the parser is the same (`::selection` is read on the phone, where it shows
    nothing). Any `::-webkit-…` is read, known or not. Nesting has its own check."""
    out = {}
    for n, w in d.items():
        vus = [v for v in (depuis(w.get("__compat"), x, True) for x in ("safari_ios", "safari")) if v is not None]
        if vus and min(vus) > PLANCHER and not n.startswith("-webkit-") and n not in ("nesting", "headingfunction"):
            out[n] = None if min(vus) == float("inf") else min(vus)
    return dict(sorted(out.items()))


def ecrire_table(src: Path):
    data = json.loads(src.read_text(encoding="utf-8"))
    d = {"source": "MDN browser-compat-data (npm @mdn/browser-compat-data, CC0-1.0), safari_ios", "version": data["__meta"]["version"],
         "date": data["__meta"]["timestamp"][:10], "plancher": str(PLANCHER), **table(data)}
    TABLE.write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in d.items()) + "\n}\n", encoding="utf-8")
    print({k: len(v) if isinstance(v, list) else v for k, v in d.items()})


# ------------------------------------------------------------------ the scripts
@lru_cache(maxsize=None)
def node() -> str | None:
    exe = shutil.which("node")
    if not exe and os.environ.get("CI"):
        raise RuntimeError("no Node on this runner: the scripts are not read")       # never a silent skip in CI
    return exe


@lru_cache(maxsize=None)
def noms() -> dict:
    return json.loads(TABLE.read_text(encoding="utf-8"))


def lire(textes: dict[str, str], seuls: bool = False) -> dict | None:
    """{"parseur", "pallies", "out": {file: [finding]}}, None without Node. `seuls`: each file as if it were alone."""
    if not node():
        return None
    r = nodefile.run([node(), "--expose-internals", str(LIRE)], input=json.dumps({"textes": textes, "table": noms(), "seuls": seuls}), capture_output=True, text=True, timeout=180)
    if r.returncode:
        raise RuntimeError(f"the scripts are not read: {r.stderr[-400:]}")
    d = json.loads(r.stdout)
    d["out"] = {f: sorted(set(v)) for f, v in d["out"].items()}
    return d


SYNTAXE = ("syntax iOS 15", "lookbehind", "a RegExp iOS 15", "a group iOS 15")


def constats(c: Ctx, syntaxe: bool) -> tuple[list[str], str]:
    d = lire(c.js)
    if d is None:
        return [], "skipped (node not installed)"
    return [f"{f}: {x}" for f, v in d["out"].items() for x in v if any(s in x for s in SYNTAXE) is syntaxe], f"acorn {d['parseur']}, {len(c.js)} scripts"


@check("NA1 scripts: every script of the site is read, no syntax beyond ECMAScript 2021, no lookbehind")
def na1(c: Ctx):
    bad = []
    for f, h in c.html.items():
        for m in re.finditer(r"<script\b([^>]*)>(.*?)</script>", h, re.S):
            s = re.search(r'src="/static/([^"?]+)', m.group(1))
            if not s or s.group(1) not in c.js:
                bad.append(f"{f}: a script nobody reads here: {m.group(0)[:80]}")
    for f, t in c.py.items():
        for m in re.finditer(r"<script\b([^>]*)>", t):
            if "application/ld+json" not in m.group(1) and f != "seo.py" or "src=" in m.group(1):
                bad.append(f"{f}: a script nobody reads here: {m.group(0)[:80]}")
    for f, t in c.js.items():
        for s in re.findall(r"/static/([\w./-]+\.js)", t):
            if s not in c.js:
                bad.append(f"{f} loads {s}, which is not here")
        if re.search(r"serviceWorker\s*\.\s*register|new (?:Shared)?Worker\(|importScripts\(", t):
            bad.append(f"{f} starts a worker: its script must be read here too")
    found, note = constats(c, True)
    return not (bad + found), f"{note}; {(bad + found)[:4]}"


@check("NA2 calls: nothing later than iOS 15.0 without a check that it is there")
def na2(c: Ctx):
    found, note = constats(c, False)
    t = noms()
    bad = [n for n, k in (("at", "js"), ("findLast", "js"), ("toSorted", "js"), ("checkVisibility", "api"), ("requestSubmit", "api"), ("Object.hasOwn", "statiques"),
                          ("AbortSignal.timeout", "statiques"), ("structuredClone", "globaux"), ("scheduler", "globaux"),
                          ("requestIdleCallback", "fenetre"), ("cookieStore", "fenetre")) if n not in t[k]]
    bad += [n for n in ("devicePixelRatio", "orientation", "scrollTo", "innerWidth") if n in t["fenetre"]]
    bad += [n for n in ("map", "filter", "replaceChildren", "share", "replaceAll", "closest") if n in t["js"] + t["api"]]
    return not (bad + found) and t["plancher"] == str(PLANCHER), f"{note}, MDN {t['version']} ({t['date']}); table {bad}; {found[:4]}"


# ------------------------------------------------------------------ the style sheets
DECOR = {"border-color", "box-shadow", "background", "color", "outline", "outline-offset", "text-decoration", "text-decoration-thickness"}
REPLI_U, REPLI_F = re.compile(r"\d(?:d|s|l)v(?:h|w|min|max|b|i)\b|\dcq\w+\b"), re.compile(r"\b(?:color-mix|oklch|oklab|light-dark|round|linear)\(", re.I)


def decoupe(s: str, sep: str) -> list[str]:
    """Split at `sep`, never inside parentheses, brackets or quotes."""
    out, cur, depth, q = [], "", 0, ""
    for ch in s:
        if q:
            q = "" if ch == q else q
        elif ch in "\"'":
            q = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == sep and not depth and not q:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    return [x for x in [*out, cur.strip()] if x]


def regles(css: str) -> list[tuple[tuple[str, ...], str]]:
    """[((the rules around, its selector), its declarations)] of every block."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out, pile, cur, q = [], [], "", ""
    for ch in css:
        if q:
            q = "" if ch == q else q
            cur += ch
        elif ch in "\"'":
            q = ch
            cur += ch
        elif ch == "{":
            tete = cur.rpartition(";")[2].strip()
            if pile:
                pile[-1][1] += cur[:len(cur) - len(cur.rpartition(";")[2])]
            pile.append([tete, ""])
            cur = ""
        elif ch == "}":
            tete, corps = pile.pop()
            out.append((tuple(p[0] for p in pile) + (tete,), corps + cur))
            cur = ""
        else:
            cur += ch
    return out


def sans_is(sel: str) -> str:
    """A selector without what :is() and :where() hold: these two forgive what they do not know (iOS 14)."""
    while (m := re.search(r":(?:is|where)\(", sel)):
        i, d = m.end(), 1
        while i < len(sel) and d:
            d += {"(": 1, ")": -1}.get(sel[i], 0)
            i += 1
        sel = sel[:m.start()] + sel[i:]
    return sel


@lru_cache(maxsize=None)
def tardifs() -> tuple[re.Pattern, re.Pattern]:
    """(a late selector, a relative colour): « :modal », « rgb(from … ) »."""
    t = noms()
    return (re.compile(r"::?(" + "|".join(sorted(map(re.escape, t["selecteurs"]), key=len, reverse=True)) + r")(?![\w-])", re.I),
            re.compile(r"(?<![\w-])(?:" + "|".join(t["relatives"]) + r"|rgba|hsla)\(\s*from\b", re.I))


def lisible(sel: str, sauf: bool, connus: set[str] = frozenset()) -> float:
    """The first iOS that reads this selector; `sauf`: what `:focus-visible` loses is left out; `connus`: asked for round the rule."""
    sel = re.sub(r"\\.|\"[^\"]*\"|'[^']*'", "", sans_is(sel))
    vus = [m.group(1).lower() for m in tardifs()[0].finditer(sel)]
    return max([PLANCHER, *(noms()["selecteurs"][n] or float("inf") for n in vus if n not in connus and not (sauf and n == "focus-visible"))])


def genres(v: str) -> set[str]:
    """What a value or a tested condition holds that is later than iOS 15.0: its late units, functions and relative colours."""
    return {re.sub(r"^\d+", "", m.group(0).lower()).rstrip("(") for r in (REPLI_U, REPLI_F) for m in r.finditer(v)} | ({"from"} if tardifs()[1].search(v) else set())


def assure(cond: str, absent) -> bool:
    """Does this @supports let the block in ONLY where the browser has the feature? `absent(text)`: does this test speak of it?
    Read as a browser without the feature: that test is false (0), any other may be true or false (.5). The whole must be false whatever the others are worth."""
    jetons = re.findall(r"\b(?:not|and|or)\b(?=\s|\()|selector\(|[()]|[^()\s]+|\s+", re.sub(r"^@supports", "", cond, flags=re.I), re.I)

    def groupe(i):          # (the text up to the closing bracket, the next place)
        d, j = 1, i
        while j < len(jetons) and d:
            d += {"(": 1, ")": -1}.get(jetons[j][-1], 0)
            j += 1
        return "".join(jetons[i:j - 1]), j

    def lit(i):
        val, op, nie = None, None, False
        while i < len(jetons) and jetons[i] != ")":
            j = jetons[i].lower()
            if j in ("and", "or"):
                op = j
            elif j == "not":
                nie = not nie
            elif j[-1] == "(":
                corps, fin = groupe(i + 1)
                v = lit(i + 1) if j == "(" and re.match(r"\s*(?:\(|not\b|selector\()", corps, re.I) else 0 if absent(corps) else .5
                v, nie, i = 1 - v if nie else v, False, fin - 1
                val = v if val is None else min(val, v) if op == "and" else max(val, v)
            i += 1
        return .5 if val is None else val
    return lit(0) == 0


def css_constats(css: str) -> list[str]:
    bad = []
    for tetes, corps in regles(css):
        t = tetes[-1]
        if re.match(r"@(layer|container|scope|starting-style)\b", t):
            bad.append(f"{t[:60]}: an old WebKit drops everything inside")
        if t.startswith("@media") and re.search(r"[<>]", t):
            bad.append(f"{t[:60]}: a range in @media (iOS 16.4)")
        decl = [x.partition(":")[::2] for x in decoupe(corps, ";")]
        if not t.startswith("@") and any(not p.startswith("@") for p in tetes[:-1]) and not any(re.match(r"@(-webkit-)?keyframes", p) for p in tetes[:-1]):
            bad.append(f"{t[:60]}: a rule inside a rule (iOS 16.5)")
        autour = [p for p in tetes[:-1] if p.startswith("@supports")]
        if not t.startswith("@"):
            decor = all(k.strip() in DECOR or (k.strip(), v.strip()) == ("outline", "none") for k, v in decl)
            connus = {n for m in tardifs()[0].finditer(t) if any(assure(p, lambda c, n=m.group(1).lower(): n in (x.group(1).lower() for x in tardifs()[0].finditer(c))) for p in autour)
                      for n in [m.group(1).lower()]}          # asked for round the rule
            lus = [lisible(x, decor, connus) for x in decoupe(t, ",")]
            if lus and min(lus) < max(lus):          # one selector of the list is read later than the others: until then they are lost with it
                bad.append(f"{t[:80]}: a late selector in a plain list, the whole rule is dropped before iOS {max(lus)}".replace("before iOS inf", "on every iOS"))
        for i, (k, v) in enumerate(decl):          # a variable (`--x`) takes any text: the line before it is lost, so it is no fallback
            manque = [g for g in genres(v) if not any(assure(p, lambda c, g=g: g in genres(c)) for p in autour)]
            if manque and not any(k2.strip() == k.strip() and k.strip()[:2] != "--" and not genres(v2) for k2, v2 in decl[:i]):
                bad.append(f"{t[:60]}: {k.strip()}: {v.strip()[:40]} has no fallback before it")
    return bad


@check("NA3 style sheets: no rule dropped whole, no late unit or colour without its fallback")
def na3(c: Ctx):
    bad = [f"{f}: {x}" for f, t in c.css.items() for x in css_constats(t)]
    if not any(t[-1] == ".toolbar > label" and "max-width: 100%" in d for t, d in regles(c.css["style.css"])):
        bad.append("a long list pushes the page sideways where `label:has(> select)` is not read (iOS 15.0-15.3)")
    n = sum(len(regles(t)) for t in c.css.values())
    s = noms()["selecteurs"]
    bad += [f"table: {x}" for x in ("has", "focus-visible", "modal", "user-invalid", "details-content") if x not in s]
    bad += [f"table: {x}" for x in ("selection", "marker", "nth-child", "not", "is", "where", "placeholder", "-webkit-scrollbar") if x in s]
    return not bad and n > 1000, f"{n} rules; {bad[:4]}"


# ------------------------------------------------------------------ the contact links
AVANT = r"/([\p{L}\p{N}_.+-]+@[\p{L}\p{N}_-]+(?:\.[\p{L}\p{N}_-]+)+)|((?<!\d)(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d))/gu"
COMPARE = r"""
const d = JSON.parse(require('fs').readFileSync(0, 'utf8')), avant = %s;
const ctTrouve = new Function(d.js + '; return ctTrouve;')();
const dit = (l) => JSON.stringify(l.map((m) => [m.index, ...m]));
let n = 0, mails = 0, tels = 0; const bad = [];
for (const t of d.textes) { n++; const a = [...t.matchAll(avant)], b = ctTrouve(t); a.forEach((m) => { if (m[1]) mails++; else tels++; });
  if (dit(a) !== dit(b)) bad.push([t.slice(0, 80), dit(a).slice(0, 120), dit(b).slice(0, 120)]); }
console.log(JSON.stringify({ n, mails, tels, bad: bad.slice(0, 3), nbad: bad.length }));
""" % AVANT
T = "0612345678"
HOSTILES = ["9" + T, T + T, "1+33612345678", "12+33 6 12 34 56 78", "0033612345678", "+330612345678", "++33612345678", T + " " + T, T + "/" + T, "7" + T + "@x.fr",
            T + "a@b.fr", "9 " + T + "x@y.fr", "06.12.34.56.78.90", "06 12 34 56 78 07 12 34 56 78", "00612345678", "006 12 34 56 78", "\u0663" + T, "\U0001d7d7" + T,
            "é" + T, "\U0001f600" + T, "9\u00a0" + T, "", "0", "+33", "@", "a@b", "a@b.c.d.", "-06 12 34 56 78-", "1 234 567 890 12 34", "0123456789012345678 0123456789"]
MORCEAUX = ("0", "1", "6", "12", "34", "56", "78", "+33", "+", " ", ".", "-", "a", "@", "b.fr", "é", "\U0001f600", T, "+33 6 12 34 56 78", "x@y.fr", "\u00a0", "/", "06123456")


def hostiles(n: int = 40000) -> list[str]:
    r = random.Random(20270101)
    return HOSTILES + ["".join(r.choice(MORCEAUX) for _ in range(r.randint(2, 16))) for _ in range(n)]


def chaines(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from chaines(v)
    elif isinstance(o, list):
        for v in o:
            yield from chaines(v)


def reels() -> tuple[list[str], int]:
    """Every text of the databases that holds something like a contact, the compressed columns included, and how many columns were read."""
    import gzip
    import lzma
    import zlib

    import duckdb
    filtre, out, cols = r"@|(\+33|0)[\s]?[1-9]([\s.-]?\d{2}){4}", set(), 0
    quasi = re.compile(filtre)
    for db in ("suptracker", "rapport_textes", "sources_brutes"):
        con = duckdb.connect(str(ROOT / "data" / f"{db}.duckdb"), read_only=True)
        for sc, t, col, ty in con.execute("SELECT table_schema, table_name, column_name, data_type FROM information_schema.columns").fetchall():
            if "VARCHAR" in ty or "JSON" in ty or "STRUCT" in ty:
                cols += 1
                vals = [r[0] for r in con.execute(f'SELECT DISTINCT CAST("{col}" AS VARCHAR) FROM "{sc}"."{t}" WHERE regexp_matches(CAST("{col}" AS VARCHAR), ?)', [filtre]).fetchall()]
            elif ty == "BLOB" and t != "precomp_br":          # the same bodies as precomp_corps, in brotli
                cols, vals = cols + 1, []
                for (b,) in con.execute(f'SELECT "{col}" FROM "{sc}"."{t}"').fetchall():
                    b = bytes(b)
                    raw = lzma.decompress(b) if b[:2] == b"\xfd7" else gzip.decompress(b) if b[:2] == b"\x1f\x8b" else zlib.decompress(b)
                    vals += chaines(json.loads(raw))
            else:
                continue
            for v in vals:
                # a stored JSON body is read string by string, as the page prints it
                out.update(p for p in (re.split(r'["\n\r]', v) if len(v) > 2000 else [v]) if quasi.search(p))
        con.close()
    return sorted(out), cols


def comparer(js: str, textes: list[str]) -> dict:
    a = js.index("const CT_RE = ")
    b = js.index("\nconst CT_SKIP", a)
    r = nodefile.run([node(), "-e", COMPARE], input=json.dumps({"js": js[a:b], "textes": textes}), capture_output=True, text=True, timeout=600)
    if r.returncode:
        raise RuntimeError(r.stderr[-300:])
    return json.loads(r.stdout)


@check("NA4 contact links: exactly those of the pattern with the lookbehind, on hostile texts and (--real) on every contact text")
def na4(c: Ctx):
    if not node():
        return True, "skipped (node not installed)"
    try:
        d = comparer(c.js["app.js"], hostiles())
    except (ValueError, RuntimeError) as e:
        return False, f"does not run: {e}"
    ok, note = not d["nbad"] and d["tels"] > 1000 and d["mails"] > 1000, f"hostile {d}"
    if ok and c.real and (ROOT / "data" / "suptracker.duckdb").exists():
        textes, cols = reels()
        d = comparer(c.js["app.js"], textes)
        ok, note = not d["nbad"] and d["mails"] > 1000 and d["tels"] > 1000, f"{note}; real, {cols} columns: {d}"
    return ok, note


# ------------------------------------------------------------------ « Mon profil » without requestSubmit
FORMULAIRE = r"""
const js = require('fs').readFileSync(0, 'utf8'), out = [];
for (const [valide, noValidate, arrete, deja] of [[1, 0, 1, 0], [0, 0, 1, 0], [0, 1, 1, 0], [1, 0, 0, 0], [1, 0, 1, 1]]) {
  const vu = []; class HTMLFormElement { reportValidity() { vu.push('valide'); return !!valide; } submit() { vu.push('envoie'); }
    dispatchEvent(e) { vu.push(e.type + e.bubbles + e.cancelable); return !arrete; } }
  if (deja) HTMLFormElement.prototype.requestSubmit = function () { vu.push('le sien'); };
  new Function('HTMLFormElement', 'Event', js)(HTMLFormElement, class { constructor(t, o) { Object.assign(this, { type: t }, o); } });
  const f = new HTMLFormElement(); f.noValidate = !!noValidate; f.requestSubmit(); out.push(vu.join(' ')); }
console.log(JSON.stringify(out));
"""
ATTENDU = ["valide submittruetrue", "valide", "submittruetrue", "valide submittruetrue envoie", "le sien"]


@check("NA5 « Mon profil » without requestSubmit: the fields checked, « submit » said once; a browser that has it keeps its own")
def na5(c: Ctx):
    if not node():
        return True, "skipped (node not installed)"
    js = c.js["app.js"]
    a = js.find("if (typeof HTMLFormElement")
    if a < 0 or a > js.index("const $view"):
        return False, "the page no longer brings its own requestSubmit before anything else"
    r = nodefile.run([node(), "-e", FORMULAIRE], input=js[a:js.index("\n};\n", a) + 4], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout) if not r.returncode else r.stderr[-200:]
    return got == ATTENDU and js.count(".requestSubmit()") >= 3, f"{got}"


# ------------------------------------------------------------------ NA6 mutants
FIN = "\ncontactLinks(document.body);\n"
MUT_JS = [      # (what, the check that must see it, code added at the end of app.js)
    ("a lookbehind in a pattern", na1, "const zz = /(?<!\\d)0/;"), ("a positive lookbehind", na1, "const zz = (s) => s.replace(/(?<=a)b/g, '');"),
    ("a lookbehind in a RegExp text", na1, "const zz = new RegExp('(?<!a)b');"), ("a lookbehind in a template", na1, "const zz = (k) => new RegExp(`(?<=${k})b`);"),
    ("a lookbehind in two pieces", na1, "const zz = (k) => new RegExp('(?<' + k + 'a)b');"), ("a class static block", na1, "class Zz { static { Zz.a = 1; } }"),
    ("a class field", na1, "class Zz { a = 1; }"), ("a private name", na1, "class Zz { #a() {} }"), ("the v flag", na1, "const zz = /[a--b]/v;"),
    ("the d flag", na1, "const zz = /a/d;"), ("a modifier group", na1, "const zz = /(?i:a)b/;"), ("one group name twice", na1, "const zz = /(?<a>x)|(?<a>y)/;"),
    ("an await alone", na1, "await 0;"), ("a worker", na1, "const zz = () => new Worker('/w.js');"),
    ("a script that is not here", na1, "const zz = '/static/vendor/autre.js';"),
    ("Object.hasOwn", na2, "const zz = (o) => Object.hasOwn(o, 'a');"), ("Object.hasOwn given to a list", na2, "const zz = (l, o) => l.filter(Object.hasOwn);"),
    (".at()", na2, "const zz = (l) => l.at(-1);"), (".at by its text", na2, "const zz = (l) => l['at'](-1);"),
    ("findLast", na2, "const zz = (l) => l.findLast(Boolean);"),
    ("toSorted", na2, "const zz = (l) => l.map(Number)?.toSorted();"), ("structuredClone", na2, "const zz = (o) => structuredClone(o);"),
    ("AbortSignal.timeout", na2, "const zz = () => fetch('/', { signal: AbortSignal.timeout(9) });"), ("showModal", na2, "const zz = (d) => d.showModal();"),
    ("a test of something else", na2, "const zz = (l) => (l.length ? l.at(-1) : null);"),
    ("the test the wrong way round", na2, "const zz = (l) => (!l.at ? l.at(-1) : null);"),
    ("the test after an or", na2, "const zz = (l) => l.at || l.at(-1);"),
    ("a test that ends nothing", na2, "const zz = (l) => { if (!l.at) l.length; return l.at(-1); };"),
    ("a try that loses the rest", na2, "const zz = (l) => { try { return l.at(-1); } catch (_) { return null; } };"),
    ("navigator.connection read through", na2, "const zz = () => navigator.connection.saveData;"),
    (":has() asked in the page", na2, "const zz = () => document.querySelector('p:has(a)');"),
    ("IntersectionObserver of the new kind", na2, "const zz = () => new ViewTimeline();"),
    ("startViewTransition", na2, "const zz = (f) => document.startViewTransition(f);"),
    ("requestIdleCallback called bare", na2, "requestIdleCallback(() => 1);"), ("requestIdleCallback?.() is an error too", na2, "requestIdleCallback?.(() => 1);"),
    ("cookieStore read bare", na2, "const zz = () => cookieStore.get('a');"), ("navigation used bare", na2, "navigation.addEventListener('navigate', () => 1);"),
    ("window.requestIdleCallback", na2, "window.requestIdleCallback(() => 1);"),
    ("window.cookieStore read through", na2, "const zz = () => window.cookieStore.get('a');"),
    ("window.structuredClone", na2, "const zz = (o) => window.structuredClone(o);"), ("self.structuredClone", na2, "const zz = (o) => self.structuredClone(o);"),
    ("globalThis.structuredClone handed on", na2, "const zz = (l) => l.map(globalThis.structuredClone);"),
    ("window['structuredClone']", na2, "const zz = (o) => window['structuredClone'](o);"),
    ("window.structuredClone kept and never tested", na2, "const copie = window.structuredClone; const zz = (o) => copie(o);"),
    ("window.Object.hasOwn", na2, "const zz = (o) => window.Object.hasOwn(o, 'a');"),
    ("a late new on the window", na2, "const zz = () => new window.ViewTimeline();"),
    ("the comparison the wrong way round", na2, "if (window.navigation === undefined) window.navigation.navigate('/');"),
    ("a late object called with a late name", na2, "const zz = () => scheduler.yield();"),
    ("the window tested for something else", na2, "const zz = (o) => (window.fetch ? window.structuredClone(o) : o);"),
    ("hasOwn taken out of Object", na2, "const { hasOwn } = Object; const zz = (o) => hasOwn(o, 'a');"),
    ("hasOwn under another name", na2, "const { keys, hasOwn: a } = Object; const zz = (o) => a(o, keys);"),
    ("at taken out of a prototype", na2, "const { at } = Array.prototype; const zz = (l) => at.call(l, -1);"),
    ("structuredClone taken out of the window", na2, "const { structuredClone: c } = window; const zz = (o) => c(o);"),
    ("connection taken out of navigator", na2, "const { connection } = navigator; const zz = () => connection.saveData;"),
    ("hasOwn taken out later", na2, "let hasOwn; ({ hasOwn } = Object); hasOwn({}, 'a');"),
    ("Array.prototype.at.call", na2, "const zz = (l) => Array.prototype.at.call(l, -1);"), ("[].at.call", na2, "const zz = (l) => [].at.call(l, -1);"),
    ("l.findLast.bind", na2, "const zz = (l) => l.findLast.bind(l);"),
    ("a late method of every element, by its prototype", na2, "const zz = (e) => Element.prototype.checkVisibility.call(e);"),
    ("a late method kept", na2, "const dernier = Array.prototype.at; const zz = (l) => dernier.call(l, -1);"),
    ("a text's own .at is no help to a list", na2, "if (!String.prototype.at) String.prototype.at = function (i) { return this[i]; }; [1].at(0);"),
    ("nor to what nobody knows", na2, "if (!String.prototype.at) String.prototype.at = function (i) { return this[i]; }; const zz = (l) => l.at(-1);"),
    ("a list's own .at is no help to a text", na2, "if (!Array.prototype.at) Array.prototype.at = function (i) { return this[i]; }; 'abc'.at(0);"),
    ("its own version under a test of something else", na2, "if (window.fetch) Object.hasOwn = (o, k) => k in o; Object.hasOwn({}, 'a');"),
    ("structuredClone taken out under its own name", na2, "const { structuredClone } = window; const zz = (o) => structuredClone(o);"),
    ("structuredClone kept under its own name", na2, "const structuredClone = window.structuredClone; const zz = (o) => structuredClone(o);"),
    ("l.at.apply", na2, "const zz = (l) => l.at.apply(l, [-1]);"),
    ("??= null replaces nothing", na2, "let own = Object.hasOwn; own ??= null; own({}, 'a');"),
    ("nor || undefined", na2, "let own = Object.hasOwn; own = own || undefined; own({}, 'a');"),
    ("nor « if (!own) own = null »", na2, "let own = Object.hasOwn; if (!own) own = null; own({}, 'a');"),
    ("nor Object.hasOwn || null", na2, "const own = Object.hasOwn || null; own({}, 'a');"),
    ("an optional call further on", na2, "const zz = (l) => l.at(-1).dire?.();"),
    ("its own version of something else", na2, "const o = {}; if (!o.at) o.at = () => 1; const zz = (l) => l.at(-1);"),
    ("an alias tested, then called all the same", na2, "const own = Object.hasOwn; if (!own) console.warn('missing'); own({}, 'a');"),
    ("an alias tested in one function, called in another", na2, "const own = Object.hasOwn; const zz = () => (own ? own({}, 'a') : 0), zy = () => own({}, 'a');"),
    ("an alias tested the wrong way round", na2, "const own = Object.hasOwn; if (!own) own({}, 'a');"),
    ("an alias tested, then read through", na2, "const at = Array.prototype.at; if (at) 1; const zz = (l) => at.call(l, -1);"),
    ("an alias tested, then handed on", na2, "const own = Object.hasOwn; if (own) 1; const zz = (l) => l.filter(own);"),
    ("an alias of an alias", na2, "const own = Object.hasOwn; if (own) 1; const sien = own; sien({}, 'a');"),
    ("two aliases at once", na2, "let a, b; a = b = Object.hasOwn; if (b) b({}, 'a'); a({}, 'a');"),
    ("an alias tested under the name of another variable", na2, "const own = Object.hasOwn; const zz = (own) => own && own(); own({}, 'a');"),
    ("an alias given the late name again", na2, "let own; if (!own) own = Object.hasOwn; own({}, 'a');"),
    ("a var that leaves its block", na2, "if (window.fetch) { var own = Object.hasOwn; if (own) 1; } const zz = () => own({}, 'a');"),
    ("a property tested, then called all the same", na2, "const sait = { copie: window.structuredClone }; if (sait.copie) 1; const zz = (o) => sait.copie(o);"),
    ("a property taken out of its object", na2, "const sait = { copie: window.structuredClone }; if (sait.copie) 1; const { copie } = sait; copie({});"),
    ("a property of the window called bare", na2, "window.copie = window.structuredClone; if (window.copie) 1; copie({});"),
    ("a property tested, then called on another name of its object", na2, "const sait = { clone: window.structuredClone }; if (sait.clone) 1; const b = sait; b.clone({});"),
    ("a property tested, then called on the object handed on", na2, "const sait = { clone: window.structuredClone }; if (sait.clone) 1; const zz = (o) => o.clone({}); zz(sait);"),
    ("a property tested, then called on what was copied", na2, "const sait = { clone: window.structuredClone }; if (sait.clone) 1; const { ...b } = sait; b.clone({});"),
    ("a property tested, then called by a method", na2, "const sait = { clone: window.structuredClone, zz(o) { return this.clone(o); } }; if (sait.clone) 1;"),
    ("a property tested, then called by a method set later", na2, "const sait = { clone: window.structuredClone }; if (sait.clone) 1; sait.zz = function (o) { return this.clone(o); };"),
    ("a property tested, then called by a function that becomes a method", na2, "const sait = { clone: window.structuredClone }; if (sait.clone) 1; function zz(o) { return this.clone(o); } sait.zz = zz;"),
    ("a property tested, its object under two names", na2, "let b; const sait = b = { clone: window.structuredClone }; if (sait.clone) 1; b.clone({});"),
    ("a property of this tested, then called", na2, "class A { constructor() { this.h = Object.hasOwn; if (this.h) 1; } zz() { return this.h({}, 'a'); } }"),
    ("a property of an object on the window", na2, "window.sait = { clone: window.structuredClone }; if (sait.clone) 1; window.sait.clone({});"),
    ("an alias tested the wrong way round in a case", na2, "const own = Object.hasOwn; const zz = (x) => { switch (x) { case 1: if (own) return; own({}, 'a'); } };"),
    ("an alias tested, one way out of two", na2, "const own = Object.hasOwn; const zz = (x) => { if (!own) { if (x) return 1; else console.warn('missing'); } own({}, 'a'); };"),
    ("hasOwn taken out, tested, then called", na2, "const { hasOwn: a } = Object; if (!a) console.warn('missing'); a({}, 'a');"),
    ("its own version in a function nobody calls", na2, "function zz() { if (!Object.hasOwn) Object.hasOwn = (o, k) => k in o; } Object.hasOwn({}, 'a');"),
    ("its own window name in a function nobody calls", na2, "const zz = () => { window.structuredClone = window.structuredClone || function (o) { return o; }; }; structuredClone({});"),
    ("its own .at when the page is ready", na2, "document.addEventListener('load', () => { Array.prototype.at ??= function (i) { return this[i]; }; }); [1].at(0);"),
    ("its own version in a generator", na2, "(function* () { Object.hasOwn ||= (o, k) => k in o; })(); Object.hasOwn({}, 'a');"),
    ("its own version after an await", na2, "(async () => { await 0; Object.hasOwn ||= (o, k) => k in o; })(); Object.hasOwn({}, 'a');"),
    ("its own version on the document, in a function", na2, "const zz = () => { if (!document.startViewTransition) document.startViewTransition = (f) => f(); }; document.startViewTransition(zz);"),
    ("RegExp with the v flag", na1, "const zz = (t) => new RegExp(t, 'v');"), ("RegExp with the d flag among others", na1, "const zz = (t) => RegExp(t, 'gd');"),
    ("RegExp with d added", na1, "const zz = (t, i) => new RegExp(t, (i ? 'i' : '') + 'd');"),
    ("RegExp on the window", na1, "const zz = (t) => new window.RegExp(t, `v`);"),
    ("a modifier group in a RegExp text", na1, "const zz = new RegExp('(?i:a)b');"),
    ("a modifier group in a template", na1, "const zz = (k) => new RegExp(`(?i:${k})b`);"),
    ("the flag v one way out of two", na1, "const zz = (t, i) => new RegExp(t, i ? 'iv' : 'i');"),
    ("a modifier taken away", na1, "const zz = (s) => s.match('(?-i:a)b');"), ("one group name twice in a text", na1, "const zz = new RegExp('(?<a>x)|(?<a>y)');"),
]
# what is checked, or exists at iOS 15: must be accepted, or the check would be switched off at the first good code it refuses
PERMIS = ["const zz = (l) => (l.at ? l.at(-1) : l[l.length - 1]);", "const zz = (l) => l.at?.(-1);", "const zz = (l) => { if (!l.at) return null; return l.at(-1); };",
          "const zz = (e) => !e.checkVisibility || e.checkVisibility();", "const zz = (o) => (typeof structuredClone === 'function' ? structuredClone(o) : o);",
          "const zz = () => navigator.connection && navigator.connection.saveData;", "const zz = (o) => ('hasOwn' in Object ? Object.hasOwn(o, 'a') : false);",
          "const zz = /(?<nom>a)(?!b)(?=c)\\p{L}/u;",
          "const zz = (s) => s.replaceAll('a', 'b'); let zy; zy ??= 1_000;",
          "const zz = { getSize() { return 1; } }; zz.getSize();",
          "const zz = async () => { for await (const x of []) Promise.any([x]); };", "const zz = (l) => l.filter(Boolean).flatMap((x) => x).sort();",
          "if (window.requestIdleCallback) requestIdleCallback(() => 1); else setTimeout(() => 1, 1);",
          "const zz = (f) => (window.requestIdleCallback || setTimeout)(f);",
          "const zz = (f) => { const plus_tard = window.requestIdleCallback; if (plus_tard) plus_tard(f); else setTimeout(f, 1); };",
          "window.requestIdleCallback?.(() => 1);",
          "const own = Object.hasOwn || null; const zz = (o) => (own ? own(o, 'a') : 'a' in o);",
          "let own = Object.hasOwn || null; own ||= (o, k) => k in o; own({}, 'a');",
          "const nav = window.navigation || null; if (nav) nav.back();",
          "const zz = (f) => (typeof requestIdleCallback === 'function' ? requestIdleCallback(f) : setTimeout(f, 1));",
          "if ('cookieStore' in window) cookieStore.get('a');",
          "const zz = (o) => ('structuredClone' in window ? window.structuredClone(o) : JSON.parse(JSON.stringify(o)));",
          "const zz = !!globalThis.structuredClone, zy = typeof self.structuredClone === 'function';",
          "window.navigation?.addEventListener('navigate', () => 1);",
          "if (window.navigation && window.navigation.canGoBack) history.back();",
          "const sait = { copie: window.structuredClone }; const zz = (o) => (sait.copie ? sait.copie(o) : o);",
          "const zz = (o) => { const { orientation, external, restore } = o; external(orientation); restore(); return o.navigation.external + o.viewport; };",
          "const zz = (c) => { c.save(); c.restore(); return { external: 1, orientation: window.orientation, d: window.devicePixelRatio || 1 }; };",
          "function navigation(external) { return external.viewport; } navigation({});",
          "window.structuredClone = window.structuredClone || function (o) { return JSON.parse(JSON.stringify(o)); }; window.structuredClone({}); structuredClone({});",
          "if (!Object.hasOwn) Object.hasOwn = (o, k) => Object.prototype.hasOwnProperty.call(o, k); Object.hasOwn({}, 'a');",
          "if (!Array.prototype.at) Array.prototype.at = function (i) { return this[i]; }; [1].at(0);",
          "const { keys, assign } = Object, { min } = Math; keys(assign({}, { min }));",
          "const { hasOwn = (o, k) => k in o } = Object; hasOwn({}, 'a');",
          "const { connection } = navigator; const zz = () => connection && connection.saveData;",
          "const zz = (l) => (Array.prototype.at ? Array.prototype.at.call(l, -1) : l[l.length - 1]);",
          "const zz = (l) => Array.prototype.slice.call(l, 1).concat([].map.call(l, String));",
          "const zz = (t, i) => new RegExp('(^|\\\\s)(?:' + t + ')(?=/|$)', i ? 'giu' : 'my');",
          "const zz = new RegExp('a/[/]\\n(?<nom>b)\\\\p{L}', 'u'), zy = new RegExp('(?!a)(?::)', 's');",
          "let v = true; try { new RegExp('', 'v'); } catch (_) { v = false; }",
          "let d = false; try { d = !!new RegExp('a', 'd'); } catch (_) { d = false; }",
          "if (!Array.prototype.at) Array.prototype.at = function (i) { return this[i]; }; const zz = (l) => l.at(-1);",
          "const { fetch, structuredClone } = window; const zz = (o) => (structuredClone ? structuredClone(o) : fetch(o));",
          "if (window.navigation !== undefined) window.navigation.navigate('/');", "if (window.cookieStore == null) 1; else cookieStore.getAll();",
          "window.viewport = { a: 1 }; window.viewport.a; viewport.a;", "const zz = 'une phrase (?) : voir (?ici)';",
          "const own = Object.hasOwn; const zz = (o) => { if (!own) return 'a' in o; return own(o, 'a'); }, zy = (o) => own?.(o, 'a'), zx = (l) => (own && l.every((o) => own(o, 'a')));",
          "const own = Object.hasOwn || ((o, k) => k in o); own({}, 'a');", "const own = Object.hasOwn, sien = own || ((o, k) => k in o); sien({}, 'a');",
          "let own = Object.hasOwn; if (!own) own = (o, k) => k in o; own({}, 'a');", "let own = Object.hasOwn; own ??= (o, k) => k in o; own({}, 'a');",
          "const own = Object.hasOwn; const zz = (own) => own(), zy = () => { const own = String; return own(1); }; if (own) own({}, 'a');",
          "const at = Array.prototype.at; const zz = (l) => (typeof at === 'function' ? at.call(l, -1) : l[l.length - 1]), zy = (l) => at?.call(l, -1);",
          "const sait = { copie: window.structuredClone }; const { copie } = sait; const zz = (o) => (copie ? copie(o) : o), zy = (o) => sait.copie?.(o);",
          "const a = { copie: window.structuredClone }, b = { copie: a.copie }; if (b.copie) b.copie({});",
          "const sait = { clone: window.structuredClone }; const zz = (o) => (sait.clone ? sait.clone(o) : o), zy = (r) => r.clone(), zx = (r) => { const { clone } = r; return clone(); };",
          "const sait = { clone: window.structuredClone, zz(o) { return this.clone ? this.clone(o) : o; } }, b = { clone() { return 1; }, zz() { return this.clone(); } };",
          "const sait = {}; sait.idle = window.requestIdleCallback; const zz = (t) => t.idle(), zy = (f) => { if (!sait.idle) return f(); sait.idle(f); };",
          "let sait; sait = { clone: window.structuredClone }; class B { clone() { return 1; } zz() { return this.clone(); } } const zz = (o) => sait.clone?.(o);",
          "window.sait = { clone: window.structuredClone }; const zz = (r, o) => (sait.clone ? sait.clone(o) : r.clone());",
          "window.clone = window.structuredClone; const zz = (r, o) => (window.clone ? window.clone(o) : r.clone());",
          "const own = Object.hasOwn; const zz = (x) => { switch (x) { case 1: if (!own) return; own({}, 'a'); } };",
          "const own = Object.hasOwn; const zz = (x) => { if (!own) { if (x) return 1; else return 2; } own({}, 'a'); };",
          "const own = Object.hasOwn; const zz = (o) => { if (own) console.log('ok'); else return false; return own(o, 'a'); };",
          "(function () { if (!Object.hasOwn) Object.hasOwn = (o, k) => k in o; })(); Object.hasOwn({}, 'a');",
          "(() => { Array.prototype.at ??= function (i) { return this[i]; }; }).call(window); [1].at(0);",
          "try { if (!Object.hasOwn) Object.hasOwn = (o, k) => k in o; } catch (_) { 1; } Object.hasOwn({}, 'a');",
          "if (window.Object) { window.structuredClone = window.structuredClone || ((o) => o); } structuredClone({});"]
MUT_TXT = [     # (what, check, file, old, new)
    ("the old pattern back", na1, "app.js", "|((?:\\+33", "|((?<!\\d)(?:\\+33"),
    ("a number after a digit becomes a link", na4, "app.js", "if (m[2] && /\\d/.test(v.charAt(m.index - 1)))", "if (false)"),
    ("the search starts again too far", na4, "app.js", "CT_RE.lastIndex = m.index + 1;", "CT_RE.lastIndex = m.index + m[0].length;"),
    ("an address after a digit refused", na4, "app.js", "if (m[2] && /\\d/", "if (/\\d/"),
    ("the two characters before read", na4, "app.js", "v.charAt(m.index - 1)", "v.slice(Math.max(0, m.index - 2), m.index)"),
    ("no requestSubmit of its own", na2, "app.js", "HTMLFormElement.prototype.requestSubmit = function", "HTMLFormElement.prototype.autre = function"),
    ("the browser's own replaced", na5, "app.js", "&& !HTMLFormElement.prototype.requestSubmit)", ")"),
    ("the fields no longer checked", na5, "app.js", "if (!this.noValidate && !this.reportValidity()) return;", ""),
    ("noValidate forgotten", na5, "app.js", "if (!this.noValidate && !this.reportValidity())", "if (!this.reportValidity())"),
    ("a submit nobody can stop", na5, "app.js", "{ bubbles: true, cancelable: true }))) this.submit()", "{ bubbles: true }))) this.submit()"),
    ("hasOwn back in the merged numbers", na2, "app.js", "Object.prototype.hasOwnProperty.call(f, c)", "Object.hasOwn(f, c)"),
    ("the coloured tiles lost again", na3, "style.css", ":is(.pf-opt:has(input:checked)), .po-day {", ".pf-opt:has(input:checked), .po-day {"),
    ("the tiles' columns lost again", na3, "style.css", ":is(.summary .sum-grid:has(> :nth-child(5)))", ".summary .sum-grid:has(> :nth-child(5))"),
    ("a long list out of the page", na3, "style.css", ".toolbar > label { max-width: 100%; }", ""),
    ("the height without its fallback", na3, "style.css", "max-height: 65vh; max-height: 65dvh;", "max-height: 65dvh;"),
]
MUT_CSS = [("a range in @media", "@media (width >= 600px) { .a { color: red; } }"), ("a rule in a rule", ".a { color: red; .b { color: blue; } }"), ("& in a rule", ".a { &:hover { color: blue; } }"),
           ("@layer", "@layer base { .a { color: red; } }"), ("@container", "@container (min-width: 1px) { .a { color: red; } }"), ("color-mix alone", ".a { color: color-mix(in srgb, red, blue); }"),
           ("svh alone", ".a { min-height: 100svh; }"), (":has() after a plain one", "@media print { .a, .b:has(i) { display: none; } }"),
           (":focus-visible in a list that lays out", ".a:hover, .a:focus-visible { display: block; }"),
           (":modal in a list", ".a, .b:modal { color: red; }"),
           (":user-invalid in a list", "input.faux, input:user-invalid { border-color: red; }"),
           ("::details-content in a list", ".a, details::details-content { color: red; }"),
           (":not(:modal) in a list", ".a, .b:not(:modal) { color: red; }"),
           (":has() lost a little longer with :modal", ".a:modal, .b:has(i) { color: red; }"),
           ("a name of another browser", ".a, .b::-moz-range-thumb { color: red; }"),
           ("rgb(from …) alone", ".a { color: rgb(from red r g b / 50%); }"),
           ("hsl(from …) in a shadow", ".a { box-shadow: 0 0 2px HSL( from var(--c) h s l); }"),
           ("color(from …) alone", ".a { color: color(from red srgb r g b); }"),
           ("rgba(from …) after another one", ".a { color: lab(from red l a b); color: rgba(from red r g b / .5); }"), ("a fallback in a variable", ".a { --c: red; --c: rgb(from red r g b); }"),
           ("@supports true without it", "@supports (height: 100svh) or (display: grid) { .a { min-height: 100svh; } }"),
           ("@supports not", "@supports not (height: 100svh) { .a { min-height: 100svh; } }"),
           ("@supports of another late value", "@supports (height: 100svh) { .a { color: rgb(from red r g b); } }"),
           ("@supports for one of the two", "@supports (height: 100svh) { .a { min-height: max(100svh, 9cqw); } }"),
           ("@supports true without the selector", "@supports selector(:has(a)) or (display: grid) { .a, .b:has(i) { color: red; } }"),
           ("@supports of another selector", "@supports selector(:modal) { .a, .b:has(i) { color: red; } }"),
           ("@supports not something else", "@supports not (color: oklch(0 0 0)) { .a { min-height: 100svh; } }"),
           ("@supports not something else, and", "@supports (not (gap: 1px)) and (display: grid) { .a { min-height: 100svh; } }"),
           ("@supports true without it, by a not", "@supports (height: 100svh) or (not (gap: 1px)) { .a { min-height: 100svh; } }"),
           ("@supports not another selector", "@supports not selector(:modal) { .a, .b:has(i) { color: red; } }"),
           ("@supports about something else", "@supports (display: grid) { .a { color: rgb(from red r g b); } }")]
CSS_PERMIS = [".a { min-height: 100vh; min-height: 100svh; }", ".a:has(b), .c:has(d) { display: none; }", ".a, :is(.b:has(i)) { display: none; }", ".a:hover, .a:focus-visible { color: red; }",
              "@supports selector(:has(a)) { .a, .b:has(i) { color: red; } }", ".a::after { content: \"{;}\"; }", "@keyframes x { from { opacity: 0; } to { opacity: 1; } }",
              ".a { color: red; } .b:modal, .c:modal { color: red; }",
              "input:user-invalid, input:user-valid { color: red; }",
              "@supports selector(::details-content) { .a, .b::details-content { color: red; } }",
              ".a, li:nth-child(1 of .b), li:nth-last-child(2 of .b) { color: red; }",
              ".a::selection, .b::marker, .c::placeholder, .d::-webkit-scrollbar-thumb { color: red; }",
              ".a, .b:is(:modal, .c) { color: red; }",
              ".sm\\:open, .heading:hover, .a\\:modal, [title=\":modal\"] { color: red; }",
              ".a { color: red; color: rgb(from red r g b / 50%); }",
              "@supports (height: 100svh) and (display: grid) { .a { min-height: 100svh; } }",
              "@supports (not (not (height: 100svh))) { .a { min-height: 100svh; } }",
              "@supports ((height: 100svh) and (display: grid)) or ((height: 1svh) and (gap: 1px)) { @media print { .a { min-height: 100svh; } } }",
              "@supports (height: 100svh) and (not (color: oklch(0 0 0))) { .a { min-height: 100svh; } }",
              "@supports not ((not (height: 100svh)) or (gap: 1px)) { .a { min-height: 100svh; } }",
              "@supports not (height: 100svh) { .a { min-height: 100vh; } }",
              "@supports (display: grid) and (selector(:has(a))) { .a, .b:has(i) { color: red; } }",
              "@supports (color: rgb(from red r g b)) { .a { color: rgb(from red r g b); } }",
              ".a { background: conic-gradient(from 45deg, red, blue); color: rgb(1 2 3 / 50%); }"]


def passe(fn, c: Ctx) -> bool:
    try:
        return fn(c)[0]
    except (ValueError, RuntimeError, KeyError, IndexError):
        return False


@check("NA6 mutation test: every seeded bug is caught, and good code is accepted")
def na6(c: Ctx):
    if not node():
        return True, "skipped (node not installed)"
    base = copy.copy(c)
    base.real = False
    if rouge := [f.__name__ for f in (na1, na2, na3, na4, na5) if not passe(f, base)]:
        return False, f"the unmutated code fails {rouge}: mutants not counted"
    vus, rates = 0, []

    def essai(nom, fn, champ, fichier, texte):
        nonlocal vus
        m = copy.copy(base)
        setattr(m, champ, {**getattr(base, champ), fichier: texte})
        if passe(fn, m):
            rates.append(nom)
        else:
            vus += 1
    # the added pieces are read together, one small script each: the parser reads app.js once per text mutant only
    d = lire({str(i): x for i, (_, _, x) in enumerate(MUT_JS)} | {f"ok{i}": x for i, x in enumerate(PERMIS)}, seuls=True)["out"]
    for i, (nom, fn, x) in enumerate(MUT_JS):
        if d[str(i)] and any(s in z for z in d[str(i)] for s in SYNTAXE) is (fn is na1):
            vus += 1
        elif nom in ("a worker", "a script that is not here"):
            essai(nom, fn, "js", "app.js", c.js["app.js"] + x)
        else:
            rates.append(nom)
    refuses = [f"{x[:50]} {d[f'ok{i}']}" for i, x in enumerate(PERMIS) if d[f"ok{i}"]]
    bon = "\nconst zzSait = { clone: window.structuredClone }; const zzF = (o) => (zzSait.clone ? zzSait.clone(o) : o);"        # Leaflet has a `this.clone()` of its own
    refuses += [f"next to Leaflet: {x}" for v in lire({**c.js, "app.js": c.js["app.js"] + bon})["out"].values() for x in v]
    essai("a mutant at the end of app.js is read", na1, "js", "app.js", c.js["app.js"] + MUT_JS[0][2])
    essai("a fault in a vendored script", na2, "js", "vendor/qrcode/qrcode.js", c.js["vendor/qrcode/qrcode.js"] + "\nvar zz = [1].at(-1);")
    essai("a script written in the page", na1, "html", "index.html", c.html["index.html"].replace("</body>", "<script>/(?<!a)b/</script></body>"))
    for nom, fn, f, old, new in MUT_TXT:
        champ = "css" if f.endswith(".css") else "js"
        src = getattr(c, champ)[f]
        if old not in src:
            rates.append(f"{nom} (not found in {f})")
        else:
            essai(nom, fn, champ, f, src.replace(old, new))
    for nom, x in MUT_CSS:
        if css_constats(x):
            vus += 1
        else:
            rates.append(nom)
    refuses += [x for x in CSS_PERMIS if css_constats(x)]
    return not rates and not refuses, f"mutants caught {vus}/{vus + len(rates)}; missed {rates}; good code refused {refuses}"


@check("NA7 wiring and docs: README section, journal, rules, test file and its CI duration")
def na7(c: Ctx):
    bad = []
    if "## Old iPhones" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append("no README section")
    if "redteam_navigateurs.py" not in memoire.texte():
        bad.append("not in the rules")
    if "tests/test_navigateurs.py" not in json.loads((ROOT / "tests" / "durations.json").read_text(encoding="utf-8")):
        bad.append("no CI duration")
    if not (ROOT / "tests" / "test_navigateurs.py").exists():
        bad.append("no test file")
    return not bad, f"{bad}"


def run(real: bool = False) -> list[dict]:
    c, out = Ctx(real), []
    for fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--table", type=Path)
    a = ap.parse_args(argv)
    if a.table:
        ecrire_table(a.table)
        return 0
    res = run(a.real)
    for r in res:
        print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['check']}\n      {r['detail']}")
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
