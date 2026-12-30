"""Red team of sprint 1, PR 1.2 (owner, 2026-11-29): a student's personal list never travels in an address.

    python scripts/redteam_prive.py [--db data/suptracker.duckdb] [--real] [--browser]

The host keeps every requested address, query string included, in its technical logs beside the IP address. A list of
vœux (the codes of its formations, with the profile) is personal data of a minor: the page asks the list routes with POST,
the query string in a JSON body; the server reads it exactly as the GET. The coarse, shared-cached routes (stage 2, the map's
zones, Plan B) keep their GET and the privacy page says so.

  PV1 one closed list: api.PRIVE_ROUTES = app.js API_PRIVE; each is a GET route of the app, never shared-cached (cache.py
      NO_STORE); every GET route taking a list of codes (`ids`) and answering no-store is in it (a new list route must be)
  PV2 the server: for each route, POST {"params": q} gives the GET's status, type and body (real warehouse); a non-JSON body
      is a 415, a bad body (not an object, `params` not a string, too long, broken JSON) a 422; a POST to any other GET route
      stays 405; every POST answer carries the security headers and no-store
  PV3 the page's transport (Node, the page's own apiFetch): every private route goes out as POST to the bare path with the
      query string in the body, nothing after « ? »; any other path is the plain GET of the same address; api() uses it
  PV4 no private route in an address anywhere in the page code: every literal naming one is an api( / apiFetch( call or the
      list itself; the .ics of the list is a button (no href to the route)
  PV5 the privacy page says it, and what the code does: the list in the body, never in the address; the coarse profile in the
      address of the cached routes; the pseudonym computed from the IP address, the browser and the day (analytics.visitor_id's
      own inputs), with a secret key, not stored; the legal basis (intérêt légitime)
  PV6 browser (--browser): Mes vœux with a list and a profile on a phone: no request address carries `ids=`, the list routes go
      out as POST, the .ics button gives a file, 0 JS errors
  PV7 mutation test of PV1-PV5 and PV8 (mutants built in memory)
  PV8 audit fix P0 (owner, 2026-12-20): the privacy page says exactly what the audience measurement reads in the browser
      (each browser read of the beacon's code has its sentence; « sans rien lire sur votre appareil » is gone; a read the page
      does not name fails) and has its section on the contacts the formations publish (sources, as printed, the legal basis,
      removal through the contact form, coordonnees.RETIRES behind it); owner's choices: no per-contact removal link in the
      page, no opt-out button (Do Not Track and Global Privacy Control stay the way out)
  PV9 audit 10, PR 7: the map's cards ask their figures by number, never by distance (the nearest formations tell the town); the
      typed words past their retention are deleted by the monitor's speed reading, not only when the owner opens the dashboard;
      the privacy page and /accompagner say nothing false on what is sent or counted
"""
from __future__ import annotations

import argparse
import contextlib
import html as H
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
STATIC = ROOT / "suptracker" / "static"
CHECKS = []

import nodefile  # noqa: E402

NODE = shutil.which("node")
# written here, independently of api.py: the routes that read the student's list (codes) -> a list route never in an address
OWN_ROUTES = {"/api/voeux", "/api/voeux/completer", "/api/reorientation/voeux", "/api/apres-juin/voeux",
              "/api/apprentissage/voeux", "/api/liste/verifier", "/api/jpo/liste", "/api/jpo/liste.ics",
              "/api/compare", "/api/projet/liste",                  # sprint A4: the comparator's basket, the projets' list
              "/api/planb",                                         # audit 8 fifth pass: a vœu's code beside the profile
              "/api/carte/chiffres", "/api/search/codes"}           # audit 10: the nearest formations tell the town; typed words


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path | None, real: bool = False, browser: bool = False):
        self.db = db if db and Path(db).exists() else None
        self.real, self.browser = real and self.db is not None, browser
        self.js = (STATIC / "app.js").read_text()
        self.src = {k: apitext.chemin(ROOT / "suptracker" / f"{k}.py").read_text() for k in ("api", "cache", "legal", "analytics", "seo")}
        self.readme = (ROOT / "README.md").read_text()
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""
        self.prive = None            # a mutant may replace the server's list


def text_of(fragment: str) -> str:
    return " ".join(H.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def js_list(js: str) -> set | None:
    m = re.search(r"const API_PRIVE = \[(.*?)\];", js, re.S)
    return set(re.findall(r'"(/api/[^"]+)"', m.group(1))) if m else None


def py_list(src: str) -> set | None:
    m = re.search(r"^PRIVE_ROUTES = \((.*?)\)\n", src, re.S | re.M)
    return set(re.findall(r'"(/api/[^"]+)"', m.group(1))) if m else None


@contextlib.contextmanager
def client(db: Path | None):
    from fastapi.testclient import TestClient
    saved = os.environ.get("SUPTRACKER_DB")
    if db:
        os.environ["SUPTRACKER_DB"] = str(db)
    from suptracker import api
    try:
        yield TestClient(api.app, raise_server_exceptions=False), api
    finally:
        if saved is None:
            os.environ.pop("SUPTRACKER_DB", None)
        else:
            os.environ["SUPTRACKER_DB"] = saved


# ------------------------------------------------------------------ PV1
@check("PV1 one closed list: server = page = own list; GET routes, no-store; every no-store GET route taking `ids` is in it")
def pv1(c: Ctx):
    from suptracker import api, cache as CACHE
    bad = []
    srv, page = py_list(c.src["api"]), js_list(c.js)
    if srv != OWN_ROUTES or page != OWN_ROUTES:
        bad.append(("lists", sorted((srv or set()) ^ OWN_ROUTES), sorted((page or set()) ^ OWN_ROUTES)))
    gets = {}
    for r in api.app.routes:
        if "GET" in (getattr(r, "methods", None) or ()) and hasattr(r, "dependant"):
            gets[r.path] = {q.name for q in r.dependant.query_params}
    for p in sorted(OWN_ROUTES):
        if p not in gets:
            bad.append(("not a GET route", p))
        pol = CACHE.policy(p)
        if not pol or pol[0] != CACHE.NO_STORE:
            bad.append(("shared-cached", p, pol))
    for p, qs in gets.items():
        pol = CACHE.policy(p)
        if "ids" in qs and pol and pol[0] == CACHE.NO_STORE and p not in (srv or set()):
            bad.append(("a list route left in the address", p))
    return not bad, f"{len(OWN_ROUTES)} private routes; problems {bad[:4]}"


# ------------------------------------------------------------------ PV2
def _codes(db: Path) -> list[str]:
    import duckdb
    con = duckdb.connect(str(db), read_only=True)
    try:
        return [r[0] for r in con.execute("""SELECT cod_aff_form FROM core.formation_year
            WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY cod_aff_form LIMIT 4""").fetchall()]
    finally:
        con.close()


@check("PV2 server: POST {params} = the GET (status, type, body); 415 / 422 on a bad body; other routes 405; headers, no-store")
def pv2(c: Ctx):
    from suptracker import api as A
    bad, compared = [], 0
    routes = sorted(c.prive if c.prive is not None else A.PRIVE_ROUTES)
    with client(c.db) as (tc, api):
        if c.prive is not None:
            saved, api.PRIVE_ROUTES = api.PRIVE_ROUTES, tuple(c.prive)
        try:
            if c.real:
                ids = ",".join(_codes(c.db))
                prof = "serie=bg&spe1=MATHS&spe2=SES&mention=b"
                for p in sorted(OWN_ROUTES):
                    q = f"ids={ids}&{prof}" if p in ("/api/voeux", "/api/voeux/completer") else f"ids={ids}"
                    for qq in (q, "ids=abc"):
                        g = tc.get(f"{p}?{qq}")
                        po = tc.post(p, json={"params": qq})
                        compared += 1
                        if (g.status_code, g.headers.get("content-type"), g.content) != \
                                (po.status_code, po.headers.get("content-type"), po.content):
                            bad.append(("POST differs from GET", p, qq[:20], g.status_code, po.status_code))
                        if po.headers.get("cache-control") != "no-store" or "content-security-policy" not in po.headers:
                            bad.append(("POST headers", p))
            for p in routes[:3] or ["/api/voeux"]:
                cases = {"text body": (tc.post(p, content="ids=1", headers={"content-type": "text/plain"}), 415),
                         "form body": (tc.post(p, data={"params": "ids=1"}), 415),
                         "a list": (tc.post(p, json=["ids=1"]), 422),
                         "params not a string": (tc.post(p, json={"params": {"ids": "1"}}), 422),
                         "too long": (tc.post(p, json={"params": "ids=" + "1," * 2000}), 422),
                         "broken JSON": (tc.post(p, content="{", headers={"content-type": "application/json"}), 422)}
                for k, (r, want) in cases.items():
                    if r.status_code != want or "content-security-policy" not in r.headers:
                        bad.append((p, k, r.status_code))
            for p in ("/api/journey/stage2", "/api/formation/1", "/api/carte/zones", "/api/search"):
                r = tc.post(p, json={"params": "serie=bg"})
                if r.status_code != 405:
                    bad.append(("POST accepted on a public route", p, r.status_code))
        finally:
            if c.prive is not None:
                api.PRIVE_ROUTES = saved
    return not bad, f"{compared} GET/POST pairs compared; problems {bad[:4]}"


# ------------------------------------------------------------------ PV3
def fn_src(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(", js, re.M)
    if not m:
        raise KeyError(name)
    return js[m.start(): js.find("\n}", m.start()) + 2]


TRANSPORT = r"""
const calls = [];
const fetch = (url, opt) => { calls.push({ url, method: (opt && opt.method) || "GET", body: (opt && opt.body) || null,
  type: (opt && opt.headers && opt.headers["Content-Type"]) || null }); return Promise.resolve({ ok: true, json: () => ({}) }); };
__SRC__
(async () => {
  for (const p of JSON.parse(process.argv[process.argv.length - 1])) { await apiFetch(p); }
  process.stdout.write(JSON.stringify(calls));
})();
"""


@check("PV3 page transport: each private route = POST to the bare path, the query in the JSON body; others the plain GET")
def pv3(c: Ctx):
    if not NODE:
        return True, "node absent: not run"
    bad = []
    m = re.search(r"const API_PRIVE = \[.*?\];", c.js, re.S)
    try:
        src = (m.group(0) if m else "const API_PRIVE = [];") + "\nconst AbortController = undefined, API_WAIT_MS = 0, API_BODY_MS = 0;\n" + fn_src(c.js, "apiFetch")
    except KeyError:
        return False, "apiFetch is gone"
    paths = [f"{p}?ids=1,2&serie=bg" for p in sorted(OWN_ROUTES)] + [p for p in sorted(OWN_ROUTES)] + \
            ["/api/journey/stage2?serie=bg&mention=b", "/api/formation/12", "/api/voeuxx?ids=1", "/api/voeux/autre?ids=1"]
    r = nodefile.run([NODE, "-e", TRANSPORT.replace("__SRC__", src), json.dumps(paths)], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return False, r.stderr[-300:]
    calls = json.loads(r.stdout)
    for p, x in zip(paths, calls):
        route, _, q = p.partition("?")
        if route in OWN_ROUTES:
            if x["method"] != "POST" or x["url"] != route or x["type"] != "application/json" \
                    or json.loads(x["body"] or "null") != {"params": q}:
                bad.append(("private", p, x))
        elif x["method"] != "GET" or x["url"] != p or x["body"]:
            bad.append(("public", p, x))
    api_fn = fn_src(c.js, "api")
    if "await apiFetch(path)" not in api_fn or "fetch(path)" in api_fn.replace("apiFetch(path)", ""):
        bad.append("api() does not go through apiFetch")
    return not bad and len(calls) == len(paths), f"{len(paths)} requests; problems {bad[:3]}"


# ------------------------------------------------------------------ PV4
@check("PV4 no private route in an address in the page code: only api( / apiFetch( calls and the list; the .ics is a button")
def pv4(c: Ctx):
    bad = []
    lst = re.search(r"const API_PRIVE = \[.*?\];", c.js, re.S)
    js = c.js.replace(lst.group(0), "") if lst else c.js
    stats = (STATIC / "stats.js").read_text()
    for name, src in (("app.js", js), ("stats.js", stats), ("index.html", (STATIC / "index.html").read_text())):
        for m in re.finditer(r'(["`\'])(/api/[a-z0-9/._-]+)', src):
            if m.group(2) not in OWN_ROUTES:
                continue
            before = src[max(0, m.start() - 10): m.start()]
            if not re.search(r"\b(api|apiFetch|apiKept|planbAsk)\($", before):   # apiKept and planbAsk call api() (audit 8 pass 8)
                bad.append((name, src[max(0, m.start() - 40): m.end() + 10].replace("\n", " ")))
    card = fn_src(c.js, "jpoListeCard")
    if 'data-jpoics="${esc(q.toString())}"' not in card or "href=\"/api/jpo/liste.ics" in c.js:
        bad.append("the .ics of the list is not a button posting the codes")
    if "apiFetch(`/api/jpo/liste.ics?${b.dataset.jpoics}`)" not in c.js:
        bad.append("the .ics button does not go through apiFetch")
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------ PV5
@check("PV5 privacy page: list in the body, coarse profile in the cached addresses, the pseudonym's real inputs, legal basis")
def pv5(c: Ctx):
    from suptracker import legal as LG
    import importlib
    try:
        page = LG.confidentialite()
    except Exception as e:  # noqa: BLE001
        return False, f"page: {e}"
    t = text_of(page)
    need = {
        # sprint A4: the list, the comparator's formations and the projets' list (one plural sentence)
        "list in the body": "sont envoyées dans le corps de la demande, jamais dans son adresse" in t and "Votre liste de vœux" in t,
        "not in the host's logs": "ne figurent donc pas dans les journaux techniques de l'hébergeur" in t,
        "coarse profile in the cached addresses": "la page met dans l'adresse votre série, vos spécialités, votre tranche de mention" in t
        and "Ces adresses ne contiennent aucune formation de votre liste" in t,
        "pseudonym from IP, browser, day": "à partir de votre adresse IP, du nom de votre navigateur et de la date du jour, avec une clé secrète" in t,
        "IP not kept": "L'adresse IP et le navigateur servent à ce calcul puis sont oubliés" in t,
        "legal basis": "intérêt légitime de l'éditeur : savoir quelles pages servent" in t,
        "the old wording is gone": "dans l'adresse de la demande" not in t,
    }
    # what the page says = what the code does: the pseudonym's inputs are the IP, the user agent and the day
    A = importlib.import_module("suptracker.analytics")
    vsrc = fn_src_py(c.src["analytics"], "visitor_id")
    need["the code's inputs"] = bool(re.search(r'f"\{day\.isoformat\(\)\}\|\{ip\}\|\{ua\}"', vsrc)) and hasattr(A, "visitor_id")
    need["README"] = "## Rien de personnel dans les adresses (sprint 1, PR 1.2" in c.readme
    need["CLAUDE.md"] = "**Personal lists out of addresses (sprint 1, PR 1.2" in c.claude
    durations = (ROOT / "tests" / "durations.json").read_text()
    need["test file"] = (ROOT / "tests" / "test_prive.py").exists() and '"tests/test_prive.py"' in durations
    bad = [k for k, v in need.items() if not v]
    return not bad, f"missing {bad}"


# ------------------------------------------------------------------ PV8
# each browser read of the audience code -> the words the privacy page uses for it (audit fix P0, 2026-12-20)
BEACON_READS = {
    "window.innerWidth": "la largeur de l'écran",
    "document.referrer": "le site d'où vous arrivez",
    "PerformanceObserver": "les mesures de vitesse du chargement",
    "navigator.doNotTrack": "le signal « Ne pas me pister »",
    "sessionStorage.setItem(`fb:": "« Cette page vous a aidé ? » est notée dans l'onglet ouvert",
}
# browser reads the page does NOT name: one of them in the audience code fails
UNSAID_READS = ("navigator.userAgent", "navigator.language", "navigator.languages", "screen.width", "screen.height",
                "document.cookie", "localStorage", "navigator.connection", "devicePixelRatio", "Intl.DateTimeFormat",
                "navigator.hardwareConcurrency", "navigator.deviceMemory", "getTimezoneOffset")


def beacon_block(js: str) -> str:
    i, j = js.find("// ---- audience measurement"), js.find("const FB_REASONS")
    k = js.find("function feedbackBox")
    m = js.find("\n}", js.find("document.addEventListener(\"click\", (e) => {\n  const b = e.target.closest?.(\"[data-fb], [data-fbr]\")"))
    return (js[i:j] if 0 <= i < j else "") + (js[k:m] if 0 <= k < m else "")


@check("PV8 privacy page: what the audience code reads, said exactly; the published contacts' section; no removal link, no opt-out")
def pv8(c: Ctx):
    from suptracker import legal as LG
    import importlib
    t = text_of(LG.confidentialite())
    bad = []
    if "sans rien lire sur votre appareil" in t:
        bad.append("the page still says it reads nothing on the device")
    block = beacon_block(c.js)
    if not block:
        bad.append("audience code not found")
    for read, words in BEACON_READS.items():
        if read in block and words not in t:
            bad.append(f"read not said: {read}")
    for read in UNSAID_READS:
        if read in block:
            bad.append(f"the audience code reads {read}, the page does not say it")
    if "Rien n'est gardé sur votre appareil pour cette mesure" not in t or "elle s'efface quand vous le fermez" not in t:
        bad.append("what stays on the device not said")
    # the published contacts
    need = {
        "section": "5. Coordonnées publiées par les formations" in t,
        "sources": "les rapports des jurys, les critères de classement et les pages des journées portes ouvertes publient" in t,
        "as printed": "les reprend tels qu'ils sont publiés" in t,
        "a person's": "parfois ceux d'une personne" in t,
        "basis": "intérêt légitime de l'éditeur : aider les élèves à joindre les formations" in t,
        "public data files": "fichiers de données du site, publiés en accès libre" in t,
        "removal by the form": "vous souhaitez le voir retiré ? Écrivez avec le formulaire de contact" in t,
        "masked everywhere": "Elle est alors masquée sur tout le site" in t,
    }
    bad += [f"contacts: {k}" for k, v in need.items() if not v]
    CO = importlib.import_module("suptracker.coordonnees")
    if not isinstance(getattr(CO, "RETIRES", None), frozenset):
        bad.append("coordonnees.RETIRES missing: the removal the page promises has nothing behind it")
    # the owner's choices (2026-12-20): no per-contact removal link, no opt-out button
    if re.search(r"(?i)demander le retrait|retirer cette coordonn", c.js):
        bad.append("a per-contact removal link in the page (owner: none)")
    if re.search(r"(?i)ne pas compter mes visites|ne plus compter mes visites", c.js + t):
        bad.append("an opt-out button (owner: none)")
    return not bad, f"{len(BEACON_READS)} reads said, contacts section; {bad[:5]}"


def fn_src_py(src: str, name: str) -> str:
    m = re.search(rf"^def {re.escape(name)}\(.*?(?=\n\S)", src, re.S | re.M)
    return m.group(0) if m else ""


# ------------------------------------------------------------------ PV6
BROWSER = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const base = process.argv[process.argv.length - 2], codes = JSON.parse(process.argv[process.argv.length - 1]);
  const b = await chromium.launch(); const errs = [];
  const ctx = await b.newContext({ ...devices['Pixel 5'], acceptDownloads: true }); const p = await ctx.newPage();
  p.on('pageerror', (e) => errs.push(e.message));
  const reqs = []; p.on('request', (r) => reqs.push({ url: r.url(), method: r.method(), body: r.postData() || '' }));
  await p.goto(base + '/');
  await p.evaluate((c) => { localStorage.setItem('voeux', JSON.stringify(c));
    localStorage.setItem('profile', JSON.stringify({ statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'b' })); }, codes);
  await p.goto(base + '/#/voeux'); await p.waitForSelector('#vx-jpo h2', { timeout: 90000 }).catch(() => {});
  await p.waitForTimeout(1500);
  let ics = null;
  const btn = await p.$('[data-jpoics]');
  if (btn) {
    const [d] = await Promise.all([p.waitForEvent('download', { timeout: 30000 }).catch(() => null), btn.click()]);
    if (d) { const path = await d.path(); ics = require('fs').readFileSync(path, 'utf8').slice(0, 40); }
  }
  process.stdout.write(JSON.stringify({ reqs, errs, ics, hasBtn: !!btn }));
  await b.close();
})();
"""


@check("PV6 browser: Mes vœux on a phone sends no `ids=` in any address, the list routes are POSTs, the .ics downloads")
def pv6(c: Ctx):
    if not (c.browser and c.real and NODE):
        return True, "browser check skipped (--browser with the real warehouse)"
    import socket
    import subprocess
    import time
    codes = _codes(c.db)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "SUPTRACKER_DB": str(c.db)}
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        import urllib.request
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=2)
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        r = nodefile.run([NODE, "-e", BROWSER, f"http://127.0.0.1:{port}", json.dumps(codes)], capture_output=True, text=True,
                         timeout=400, cwd=ROOT)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    if r.returncode:
        return False, r.stderr[-400:]
    o = json.loads(r.stdout)
    bad = []
    leaked = [x["url"] for x in o["reqs"] if "ids=" in x["url"]]
    if leaked:
        bad.append(("ids in an address", leaked[:3]))
    posts = {x["url"].split(str(port))[1] for x in o["reqs"] if x["method"] == "POST"}
    if not {"/api/voeux", "/api/jpo/liste", "/api/liste/verifier"} <= posts:
        bad.append(("list routes not posted", sorted(posts)))
    if not o["hasBtn"] or not (o["ics"] or "").startswith("BEGIN:VCALENDAR"):
        bad.append(("the .ics button", o["hasBtn"], o["ics"]))
    if o["errs"]:
        bad.append(("JS errors", o["errs"][:3]))
    return not bad, f"{len(o['reqs'])} requests, POSTs {sorted(posts)}; problems {bad[:3]}"


# ------------------------------------------------------------------ PV7
def mutants():
    """(name, where, old, new, checks expected to fail): page / source mutants on the Ctx, a server list mutant."""
    return [
        ("a route left out of the page's list", "js", '"/api/voeux/completer", "/api/reorientation/voeux"', '"/api/reorientation/voeux"', {"PV1", "PV3"}),
        ("a route left out of the server's list", "api", '"/api/apprentissage/voeux", "/api/liste/verifier"', '"/api/liste/verifier"', {"PV1"}),
        ("the page sends a GET", "js", 'return fetch(route, { method: "POST"', 'return fetch(path, { method: "GET"', {"PV3"}),
        ("the query string kept in the address", "js", "return fetch(route, {", "return fetch(path, {", {"PV3"}),
        ("api() bypasses the transport", "js", "const r = await apiFetch(path);", "const r = await fetch(path);", {"PV3"}),
        ("the .ics back to a link", "js", '`<button type="button" class="btn-sec" data-jpoics="${esc(q.toString())}">Ajouter ces dates à mon agenda (.ics)</button>`',
         '`<a class="btnlink" href="/api/jpo/liste.ics?${q}" download>Ajouter ces dates à mon agenda (.ics)</a>`', {"PV4"}),
        ("a list fetched by hand", "js", "L = await apiKept(`/api/jpo/liste?", "L = await (await fetch(`/api/jpo/liste?", {"PV4"}),
        ("the privacy page silent on the body", "legal", "sont envoyées dans le corps de la demande, jamais dans son adresse",
         "sont envoyées au site", {"PV5"}),
        ("the pseudonym's inputs not said", "legal", "à partir de\nvotre adresse IP, du nom de votre navigateur et de la date du jour",
         "à partir de\nla date du jour", {"PV5"}),
        ("the server's list loses a route", "prive", None, OWN_ROUTES - {"/api/voeux"}, {"PV2"}),
        ("the old « reads nothing » sentence back", "legal", "<p>Pour cela, la page lit",
         "<p>Tout se fait sans rien lire sur votre appareil. Pour cela, la page lit", {"PV8"}),
        ("the screen width not said", "legal", "la largeur de l'écran, le site", "le site", {"PV8"}),
        ("the beacon reads the language", "js", "  const p = { route: routeName, device:",
         "  const lang = navigator.language;\n  const p = { route: routeName, device:", {"PV8"}),
        ("the feedback mark not said", "legal", "Rien n'est gardé sur votre appareil pour cette mesure.", "", {"PV8"}),
        ("the contacts section gone", "legal", "5. Coordonnées publiées par les formations", "5. Autres informations", {"PV8"}),
        ("no removal path", "legal", "vous souhaitez le voir retiré ? Écrivez avec le", "vous souhaitez le voir retiré ? Tant pis, voir le", {"PV8"}),
        ("a per-contact removal link", "js", '    a.className = "ct-link";',
         '    a.className = "ct-link"; a.title = "Demander le retrait";', {"PV8"}),
        ("the cards' codes by distance", "js", ".slice(0, 40).sort((a, b) => a - b);", ".slice(0, 40);", {"PV9"}),
        ("the cards' codes back in the address", "js", '"/api/carte/chiffres", "/api/search/codes"];', '"/api/search/codes"];', {"PV1", "PV3"}),
        ("the typed words back in the address", "js", '"/api/carte/chiffres", "/api/search/codes"];', '"/api/carte/chiffres"];', {"PV1", "PV3"}),
        ("the purge waits for the dashboard", "analytics", "    s = store()\n    _purge_queries_daily(s)\n", "    s = store()\n", {"PV9"}),
        ("a purge at every reading", "analytics", "    if _PURGED_ON == [today(), id(s)]:\n        return\n", "", {"PV9"}),
        ("the false sentence back", "seo", "Vie privée : aucune inscription. ", "aucune donnée personnelle envoyée au serveur. ", {"PV9"}),
        ("searches said not counted", "legal", "Il compte les recherches tapées", "Elles ne sont ni enregistrées ni reliées à vous", {"PV9"}),
        ("the tiles not said", "legal", "ces serveurs voient donc la région", "ces serveurs ne voient rien de la région", {"PV9"}),
    ]


# ------------------------------------------------------------------ PV9 (audit 10, PR 7)
@check("PV9 audit 10: the cards' codes by number (never by distance), typed words purged without the dashboard, true sentences")
def pv9(c: Ctx):
    import importlib
    bad = []
    # the page: the 40 codes asked are sorted by number, so the body itself never says which formation is nearest
    i = c.js.find("function figures(list) {")
    fig = c.js[i: c.js.find("\n  }\n", i)]
    if ".slice(0, 40).sort((a, b) => a - b);" not in fig or "api(`/api/carte/chiffres?codes=${want.join(\",\")}" not in fig:
        bad.append("the cards' codes are not sorted by number")
    # the server: the monitor's speed reading deletes the typed words past their retention, once a day per process
    src = fn_src_py(c.src["analytics"], "vitals_health")
    if "_purge_queries_daily(s)" not in src:
        bad.append("the speed reading never purges")
    A = importlib.import_module("suptracker.analytics")
    ns = {**A.__dict__, "_PURGED_ON": []}
    exec(compile(fn_src_py(c.src["analytics"], "_purge_queries_daily") + "\n" + src, "analytics", "exec"), ns)

    class Faux:
        n = 0

        def purge_old_queries(self):
            self.n += 1

        def hgetall_many(self, keys):
            return [{} for _ in keys]
    f = Faux()
    ns["enabled"], ns["store"] = (lambda: True), (lambda: f)
    ns["vitals_health"](), ns["vitals_health"]()
    if f.n != 1:
        bad.append(("purges in a day", f.n))
    if '"/api/sante/vitesse"' not in (ROOT / "scripts" / "monitor.py").read_text():
        bad.append("the monitor does not ask the speed reading")
    # the sentences: nothing false on what is sent or counted
    from suptracker import legal as LG
    t = text_of(LG.confidentialite())
    seo = c.src["seo"]
    for k, ok in {"« aucune donnée personnelle envoyée » is gone": "aucune donnée personnelle envoyée" not in seo,
                  "searches are counted, said": "ni enregistrées ni reliées" not in t and "Il compte les recherches tapées" in t,
                  "typed words out of the address": "Ces mots sont dans le corps de la demande, jamais dans son adresse" in t,
                  "the map's cards out of the address": "celles que la carte affiche sont envoyées dans le corps de la demande" in t,
                  "the map tiles tell the region": "ces serveurs voient donc la région que vous regardez" in t}.items():
        if not ok:
            bad.append(k)
    return not bad, f"problems {bad}"


@check("PV7 mutation test: each seeded defect is caught by its check")
def pv7(c: Ctx):
    import importlib
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, n = [], 0
    for name, where, old, new, expect in mutants():
        n += 1
        saved = (c.js, dict(c.src), c.prive)
        LG = importlib.import_module("suptracker.legal")
        saved_page = LG.confidentialite
        try:
            if where == "js":
                if old not in c.js:
                    missed.append(f"{name} (anchor gone)")
                    continue
                c.js = c.js.replace(old, new, 1)
            elif where in ("api", "analytics", "seo"):
                if old not in c.src[where]:
                    missed.append(f"{name} (anchor gone)")
                    continue
                c.src[where] = c.src[where].replace(old, new, 1)
            elif where == "legal":
                page = saved_page()
                if old not in page:
                    missed.append(f"{name} (anchor gone)")
                    continue
                LG.confidentialite = lambda p=page: p.replace(old, new, 1)
            elif where == "prive":
                if not c.db:
                    n -= 1
                    continue
                c.prive = new
            caught = False
            for k in expect:
                try:
                    ok, _ = by[k](c)
                except Exception:  # noqa: BLE001 - a crash is a catch
                    ok = False
                caught |= not ok
            if not caught:
                missed.append(name)
        finally:
            c.js, c.src, c.prive = saved[0], saved[1], saved[2]
            LG.confidentialite = saved_page
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(db: Path | None = None, real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db, real, browser)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(Path(a.db), a.real, a.browser)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"]))
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    main()
