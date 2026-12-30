"""Red team of audit 11, PR 10 (owner, 2026-12-25): the first screen comes sooner, and it is the page asked for.

    python scripts/redteam_vite11.py [--browser] [--db data/suptracker.duckdb]

VI1 the lighter copies: every line removed from app.js and stats.js is a comment (hostile scripts included), Node reads the result, the same
    program runs the same; a doubt, or no Node, keeps the whole file; the sheet loses its comments and nothing else
VI2 the wiring: entree.js before the sheet, versioned with the others, in the fingerprint, allowed by the security policy; Mes vœux waits for no badge
VI3 browser: Mes vœux is drawn while the badges' file hangs, its badges and its jobs' card come after, the same as before
VI4 browser: an address « #/… » never shows the home, before app.js, with a failing API or without app.js (a message, a way out); « / » is untouched
VI5 every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import types
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db: str = "", browser: bool = False, **over):
        self.db, self.browser, self.over = db, browser, over
        lire = lambda k, p: over.get(k) or p.read_text(encoding="utf-8")  # noqa: E731
        self.js, self.entree = lire("js", STATIC / "app.js"), lire("entree", STATIC / "entree.js")
        self.html, self.css = lire("html", STATIC / "index.html"), lire("css", STATIC / "style.css")
        self.api, self.assets = lire("api", apitext.API), lire("assets", ROOT / "scripts" / "assets_br.py")
        self.A = types.ModuleType("assets_br_sous_test")
        self.A.__file__ = str(ROOT / "scripts" / "assets_br.py")
        exec(compile(self.assets, "assets_br.py", "exec"), self.A.__dict__)  # noqa: S102 - the repository's own code


def corps(js: str, debut: str) -> str:
    i = js.index(debut)
    return js[i:js.index("\n}\n", i)]


@check("VI1 the lighter copies lose comments and nothing else")
def vi1(c: Ctx):
    bad = []
    for n in ("app.js", "stats.js"):
        raw = (STATIC / n).read_bytes()
        lignes = [x for x in raw.decode().split("\n") if not re.match(r"\s*//", x)]
        court = c.A.allege(n, raw).decode()
        if court != "\n".join(lignes) or len(court) > 0.98 * len(raw.decode()):
            bad.append((n, "not the file without its full-line comments", len(court)))
    pieges = {"text": 'const x = `a\n// kept\nb`;\nconsole.log(x);\n', "nested": 'const f = (a) => a;\nconst x = `a${f(`\n  // kept ${1}\n`)}`;\nconsole.log(x);\n',
              "comment and text": '// gone\nconst x = `\n// kept\n`;\n// gone too\nconsole.log(x);\n',
              "a regex line": '// gone\n/x/.test("x") && console.log("ran");\n',
              "address": 'const u = "https://a.b";   // stays\n// gone\nconsole.log(u, /\\/\\/`/.test("//`"));\n'}
    for nom, src in pieges.items():
        court = c.A.allege("app.js", src.encode()).decode()
        r = [nodefile.run(["node", "-e", s], capture_output=True, text=True, timeout=60) for s in (src, court)]
        if r[0].stdout != r[1].stdout or r[1].returncode or not r[0].stdout:
            bad.append((nom, r[1].stdout, r[1].stderr[-80:]))
    if "gone" in c.A.allege("app.js", pieges["address"].encode()).decode():
        bad.append("a comment stayed")
    vrai = c.A.subprocess
    c.A.subprocess = types.SimpleNamespace(run=lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError()), TimeoutExpired=subprocess.TimeoutExpired)
    try:
        if c.A.allege("app.js", b"// a\nlet x = 1;\n") != b"// a\nlet x = 1;\n":
            bad.append("cut without Node")
    finally:
        c.A.subprocess = vrai
    css = (STATIC / "style.css").read_text(encoding="utf-8")
    court = c.A.allege("style.css", css.encode()).decode()
    # re-derived another way: a reader that walks the sheet character by character
    out, i, q = [], 0, ""
    while i < len(css):
        if q:
            out.append(css[i])
            if css[i] == "\\":
                out.append(css[i + 1])
                i += 1
            elif css[i] == q:
                q = ""
        elif css.startswith("/*", i):
            i = css.index("*/", i) + 2
            continue
        else:
            q = css[i] if css[i] in "\"'" else ""
            out.append(css[i])
        i += 1
    if re.sub(r"\s+", " ", "".join(out)).strip() != re.sub(r"\s+", " ", court).strip() or "/*" in court:
        bad.append("the sheet lost more, or less, than its comments")
    if c.A.allege("style.css", b'a::before{content:"/* x */"}/* y */b{}') != b'a::before{content:"/* x */"}b{}':
        bad.append("a text of the sheet was cut")
    return not bad, str(bad[:3] or "app.js, stats.js, style.css; 5 trapped scripts")


@check("VI2 wiring: the small script first, versioned; no page waits for the badges")
def vi2(c: Ctx):
    bad = []
    tag = '<script src="/static/entree.js"></script>'
    if tag not in c.html or c.html.index(tag) > c.html.index('rel="stylesheet"') or c.html.index(tag) > c.html.index("<body>"):
        bad.append("entree.js is not before the sheet")
    if c.api.count('"stats.js", "entree.js", "style.css"') != 2:
        bad.append("entree.js is not in the fingerprint and the versioned names")
    if "html.arrive #view > * { display: none; }" not in c.css or 'html.arrive #view::before { content: "Chargement…"' not in c.css:
        bad.append("the home is not hidden")
    for f in ("async function viewVoeux() {", "async function viewVoeuxReo("):
        b = corps(c.js, f)
        if "recoLoad().then(recoFill);" not in b or re.search(r"await reco|recoP", b):
            bad.append((f, "waits for the badges, or never fills them"))
    if "arrivee(); showError(e)" not in c.js or "\n  arrivee();\n" not in corps(c.js, "async function boot() {"):
        bad.append("the hidden home is never let go")
    # 2026-12-27: one early request and no other: the filters of the search page (no parameter), on the search page only
    tot = 'if (/^#\\/(carte|recherche|s)(\\/|$)/.test(location.hash)) {\n  const l = document.createElement("link");\n  l.rel = "preload";\n  l.as = "fetch";\n' \
          '  l.crossOrigin = "anonymous";\n  l.href = "/api/carte";\n  document.head.appendChild(l);\n}\n'
    if tot not in c.entree or c.entree.count("/api/") != 2 or "return ctrl ? fetch(path, sig) : fetch(path);" not in c.js:
        bad.append("the search page's early request")
    # one scope for both scripts: a name declared in the two is a syntax error that stops the whole site (seen on « dire », 2026-12-28)
    if re.search(r"^(?:const|let|var|function|async function|class)\b", c.entree, re.M):
        bad.append("entree.js declares a name app.js could declare too")
    if len(c.entree) > 2500 or re.search(r"innerHTML|eval|localStorage|fetch", c.entree.replace(tot, "")):
        bad.append("entree.js does more than its part")
    pub = (ROOT / "README.md").read_text(encoding="utf-8"), json.loads((ROOT / "tests" / "durations.json").read_text())
    if "redteam_vite11.py" not in pub[0] or "tests/test_vite11.py" not in pub[1]:
        bad.append("README or duration")
    return not bad, str(bad[:4] or "ok")


PROFIL = {"serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab", "statut": "terminale", "academie": "Lyon"}


@contextlib.contextmanager
def servi(db):
    """The site on this warehouse, on a free port, without the audience store."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT,
                           env={**os.environ, "SUPTRACKER_DB": str(db), "SUPTRACKER_ANALYTICS": "off"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=2)
                break
            except OSError:
                time.sleep(0.5)
        yield f"http://127.0.0.1:{port}"
    finally:
        srv.terminate()
        srv.wait(timeout=20)


# one Node program for both checks: D = the served address, the store of the page, the changed files of the context (given by interception)
BROWSER = r"""
const { chromium } = require('playwright'), D = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 390, height: 844 } }), out = {};
  const donner = async (k, nom, type) => { if (D.over[k]) await p.route(nom, (r) => r.fulfill({ body: D.over[k], contentType: type + '; charset=utf-8' })); };
  const APP = /\/static\/app\.js/;
  await donner('entree', /\/static\/entree\.js/, 'text/javascript'); await donner('css', /\/static\/style\.css/, 'text/css'); await donner('js', APP, 'text/javascript');
  if (D.quoi === 'liste') {
  await p.addInitScript((d) => { localStorage.setItem('profile', d.profil); localStorage.setItem('voeux', d.ids); }, D);
  const lire = () => p.evaluate(() => ({ b: [...document.querySelectorAll('.vx-table .reco, .vx-table .tension, .vx-table .badge.app')].map((x) => x.textContent),
    rob: !!document.getElementById('vx-robustesse'), vides: document.querySelectorAll('[data-reco],[data-rob-voeux]').length }));
  const venus = async () => { await p.waitForFunction(() => RECO !== null, null, { timeout: 20000 }); await p.waitForTimeout(400); };
  await p.goto(D.base + '/#/voeux'); await p.waitForSelector('.vx-table', { timeout: 20000 }); await venus();
  out.avant = await lire();
  const retenu = []; await p.route('**/api/reconnaissance*', (r) => { retenu.push(r); });
  await p.reload(); await p.waitForSelector('.vx-table', { timeout: 8000 }); out.sans = await lire(); out.retenu = retenu.length;
  for (const r of retenu) await r.continue();
  await venus(); out.apres = await lire();
  } else {
  const voir = () => p.evaluate(() => { const v = document.getElementById('view'), s = v.querySelector('[data-seo]');
    return { accueil: !!s && s.offsetHeight > 0, avant: getComputedStyle(v, '::before').content, arrive: document.documentElement.className, texte: v.innerText.slice(0, 200) }; });
  const attente = [], retenir = (r) => { attente.push(r); };
  await p.route(APP, retenir);
  await p.goto(D.base + '/#/calendrier', { waitUntil: 'commit' }); await p.waitForSelector('#trust', { state: 'attached' });
  // the page is read before its sheet on a busy machine, when nothing is painted yet: what a student sees starts with the sheet
  await p.waitForFunction(() => [...document.styleSheets].some((x) => /style\.css/.test(x.href || '')), null, { timeout: 20000 }); await p.waitForTimeout(200);
  out.avantApp = await voir();
  for (const r of attente) await r.abort();
  await p.waitForTimeout(300); out.sansApp = await voir();
  // app.js comes but an old browser cannot read it; app.js never answers: half a minute, then the message (the clock is advanced)
  await p.unroute(APP, retenir); await p.goto('about:blank');
  const casse = (r) => r.fulfill({ body: 'const a = ;', contentType: 'text/javascript' }), muet = () => {};
  // sprint 4: a page the server wrote (the home, a formation), app.js cut or unreadable: the page stays, one message above it
  const coupe = (r) => r.abort(); out.ecrites = {};
  for (const [nom, u, f] of [['accueil', '/', coupe], ['fiche', '/formation/' + D.cod, coupe], ['vieux', '/', casse], ['plante', '/', (r) => r.fulfill({ body: 'throw new TypeError(1);', contentType: 'text/javascript' })]]) {
    await p.route(APP, f); await p.goto(D.base + u); await p.waitForTimeout(300);
    out.ecrites[nom] = await p.evaluate(() => { const a = document.querySelectorAll('#view > [role=alert]'), s = document.querySelector('#view [data-seo]'); return { n: a.length, premier: a[0] === document.getElementById('view').firstElementChild, texte: a.length ? a[0].textContent : '', reste: !!s && s.offsetHeight > 0 }; });
    await p.unroute(APP, f); await p.goto('about:blank');
  }
  await p.route(APP, casse); await p.goto(D.base + '/#/calendrier'); await p.waitForTimeout(300); out.casse = await voir();
  await p.unroute(APP, casse); await p.goto('about:blank'); await p.route(APP, muet);
  const h = await b.newPage(); if (D.over.entree) await h.route(/\/static\/entree\.js/, (r) => r.fulfill({ body: D.over.entree, contentType: 'text/javascript' }));
  await h.route(APP, muet); await h.clock.install(); await h.goto(D.base + '/#/calendrier', { waitUntil: 'commit' }); await h.waitForSelector('#trust', { state: 'attached' });
  await h.clock.runFor(31000); out.ecrites.muet = null;
  out.muet = await h.evaluate(() => ({ arrive: document.documentElement.className, texte: document.getElementById('view').innerText.slice(0, 200) })); 
  // a page the server wrote, app.js never answers: the same half minute, then one message above it
  await h.goto('about:blank'); await h.goto(D.base + '/', { waitUntil: 'commit' }); await h.waitForSelector('#trust', { state: 'attached' }); await h.clock.runFor(31000);
  out.ecrites.muet = await h.evaluate(() => { const a = document.querySelectorAll('#view > [role=alert]'), s = document.querySelector('#view [data-seo]'); return { n: a.length, premier: a[0] === document.getElementById('view').firstElementChild, texte: a.length ? a[0].innerText : '', reste: !!s && s.offsetHeight > 0 }; });
  await h.close();
  await p.unroute(APP, muet); await p.route(APP, retenir);
  await p.unroute(APP, retenir); await p.goto('about:blank');
  await p.goto(D.base + '/#/calendrier'); await p.waitForSelector('#view h1:visible', { timeout: 20000 }); await p.waitForTimeout(300);
  out.page = await voir(); out.h1 = await p.innerText('#view h1');
  await p.goto('about:blank'); await p.route('**/api/meta*', (r) => r.fulfill({ status: 500, body: '{}' }));
  await p.goto(D.base + '/#/calendrier'); await p.waitForSelector('#err-retry', { timeout: 20000 }); out.refus = await voir();
  await p.unroute('**/api/meta*'); await p.goto('about:blank');
  await p.goto(D.base + '/', { waitUntil: 'domcontentloaded' }); out.accueil = await voir();
  // the app runs: an error later is not this message's subject
  await p.waitForFunction(() => document.documentElement.dataset.app); out.tard = await p.evaluate(() => { dispatchEvent(new ErrorEvent('error', { message: 'SyntaxError: x', filename: '/static/app.js' })); return document.querySelectorAll('#entree-dit').length; });
  }
  await b.close(); process.stdout.write(JSON.stringify(out)); })().catch((e) => { console.error(e); process.exit(1); });
"""


def navigue(c: Ctx, quoi: str, **plus) -> dict:
    with servi(c.db) as base, tempfile.TemporaryDirectory() as t:
        f = Path(t) / "d.json"
        f.write_text(json.dumps({"base": base, "quoi": quoi, "over": {k: v for k, v in c.over.items() if k in ("js", "entree", "css")}, **plus}))
        r = nodefile.run(["node", "-e", BROWSER, str(f)], capture_output=True, text=True, timeout=120, cwd=ROOT)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def codes(db: str) -> list:
    import duckdb
    con = duckdb.connect(db, read_only=True)
    try:
        return [str(r[0]) for r in con.execute("select cod_aff_form from core.formation_year where session=(select max(session) from core.formation_year) and fili in ('BUT','BTS','Licence') order by capa_fin desc nulls last, 1 limit 6").fetchall()]
    finally:
        con.close()


@check("VI3 browser: Mes vœux is drawn while the badges' file hangs, and its badges come after")
def vi3(c: Ctx):
    if not c.browser:
        return True, "skipped: needs --browser"
    ids = codes(c.db)
    o = navigue(c, "liste", profil=json.dumps(PROFIL), ids=json.dumps(ids))
    avant, sans, apres = o["avant"], o["sans"], o["apres"]
    ok = o["retenu"] > 0 and bool(avant["b"]) and avant["rob"] and not sans["b"] and not sans["rob"] and sans["vides"] == len(ids) + 1 and apres == avant and not apres["vides"]
    return ok, f"{len(avant['b'])} badges; drawn without them: {sans}; then the same: {apres == avant}"


@check("VI4 browser: an address « #/… » never shows the home")
def vi4(c: Ctx):
    if not c.browser:
        return True, "skipped: needs --browser"
    o, bad = navigue(c, "arrivee", cod=codes(c.db)[0]), []
    for k, v in o["ecrites"].items():
        if v["n"] != 1 or not v["premier"] or not v["reste"] or "n'a pas pu se charger en entier" not in v["texte"]:
            bad.append(("a page the server wrote, without app.js: " + k, v))
    if "se charger en entier" in o["accueil"]["texte"]:
        bad.append("the message on a home that works")
    if o["tard"]:
        bad.append("an error after the start of the app shows the message")
    if o["avantApp"]["accueil"] or "Chargement" not in o["avantApp"]["avant"]:
        bad.append(("before app.js", o["avantApp"]))
    if o["sansApp"]["arrive"] or "n'a pas pu se charger" not in o["sansApp"]["texte"] or "accueil" not in o["sansApp"]["texte"]:
        bad.append(("without app.js", o["sansApp"]))
    for k in ("casse", "muet"):
        if o[k]["arrive"] or "n'a pas pu se charger" not in o[k]["texte"]:
            bad.append((k, o[k]))
    if o["page"]["arrive"] or o["page"]["accueil"] or "alendrier" not in o["h1"]:
        bad.append(("the page asked for", o["page"], o["h1"]))
    if o["refus"]["arrive"] or o["refus"]["accueil"]:
        bad.append(("the API refuses", o["refus"]))
    if o["accueil"]["arrive"] or "Chargement" in o["accueil"]["avant"]:
        bad.append(("the home itself", o["accueil"]))
    return not bad, str(bad[:2] or "hidden before app.js, a message without it, the page after, nothing on « / »")


def mutants(c: Ctx):
    def m_(s, a, b):
        assert a in s, a
        return s.replace(a, b, 1)
    yield "VI1", "texts cut", {"assets": m_(c.assets, "if not _lisible(", "if False and not _lisible(").replace("or not _lisible(court)", "")}
    yield "VI1", "nothing cut", {"assets": m_(c.assets, 'return court.encode("utf-8")', "return raw")}
    yield "VI1", "a sheet's text cut", {"assets": m_(c.assets, 'm.group(1) or ""', '""')}
    yield "VI1", "more than comments", {"assets": m_(c.assets, r'r"\s*//"', r'r"\s*/"')}
    yield "VI2", "the list waits again", {"js": m_(c.js, "  recoLoad().then(recoFill);\n", "  await recoLoad();\n")}
    yield "VI2", "the script after the sheet", {"html": m_(c.html, '<script src="/static/entree.js"></script>\n', "").replace("</head>", '<script src="/static/entree.js"></script>\n</head>')}
    yield "VI2", "app.js asks in another mode, so twice", {"js": m_(c.js, "return ctrl ? fetch(path, sig) : fetch(path);", 'return fetch(path, { ...sig, credentials: "omit" });')}
    yield "VI2", "a name of entree.js shared with app.js", {"entree": m_(c.entree, "\n  const dire = ", "\n}\nconst dire = ")}
    yield "VI2", "the filters asked late again", {"entree": m_(c.entree, "  document.head.appendChild(l);\n", "")}
    yield "VI2", "the filters asked on every page", {"entree": m_(c.entree, "if (/^#\\/(carte|recherche|s)(\\/|$)/.test(location.hash)) {", "{")}
    yield "VI2", "asked in another mode, so twice", {"entree": m_(c.entree, '  l.crossOrigin = "anonymous";\n', "")}
    yield "VI2", "an old entree.js kept after a release", {"api": m_(c.api, '"stats.js", "entree.js", "style.css", "index.html"', '"stats.js", "style.css", "index.html"')}
    if c.browser:
        yield "VI3", "the marks never filled", {"js": m_(c.js, "  for (const el of $view.querySelectorAll(\"span[data-reco]\"))", "  for (const el of [])")}
        yield "VI3", "the jobs' card lost", {"js": m_(c.js, "if (rob && robAttente)", "if (false)")}
        yield "VI4", "the home shown first", {"entree": m_(c.entree, 'className = "arrive"', 'className = ""')}
        yield "VI4", "« Chargement… » for ever without app.js", {"entree": m_(c.entree, "v.replaceChildren(p);", "")}
        yield "VI4", "« Chargement… » for ever on an old browser", {"entree": m_(c.entree, ' || e.filename', "")}
        yield "VI4", "the home's dead buttons never said", {"entree": m_(c.entree, "v.prepend(p);", "")}
        yield "VI4", "the home replaced by the message", {"entree": m_(c.entree, "prepend(p)", "replaceChildren(p)")}
        yield "VI4", "a page the server wrote says nothing when app.js never answers", {"entree": m_(c.entree, "setTimeout(dire, 30000);", "if (app) setTimeout(dire, 30000);")}
        yield "VI4", "the message on a page that works", {"js": m_(c.js, 'document.documentElement.dataset.app = "1";', "")}
        yield "VI4", "« Chargement… » for ever when app.js never answers", {"entree": m_(c.entree, "setTimeout(dire, 30000);", "")}
        yield "VI4", "« Chargement… » for ever when the API refuses", {"js": m_(c.js, "arrivee(); showError(e)", "showError(e)")}


@check("VI5 every seeded bug is caught by the check it targets")
def vi5(c: Ctx):
    fns, n, rates = {x.split()[0]: f for x, f in CHECKS}, 0, []
    for cible, nom, over in mutants(c):
        try:
            ok = fns[cible](Ctx(c.db, c.browser, **over))[0]
        except Exception:  # noqa: BLE001  (a page that never draws is caught)
            ok = False
        n += 1
        if ok:
            rates.append((cible, nom))
    return not rates, f"{n} mutants; survivors {rates}"


def run(db: str = "", browser: bool = False) -> list[dict]:
    out, c = [], Ctx(db, browser)
    for name, fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": detail})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"])
    sys.exit(any(not r["ok"] for r in res))
