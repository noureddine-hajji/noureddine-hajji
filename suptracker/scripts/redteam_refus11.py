"""Red team of audit 11, PR 7 (owner, 2026-12-25): the shared computer, the anonymous audience count, the removed contacts, the server.

    python scripts/redteam_refus11.py [--db data/suptracker.duckdb] [--real] [--browser]

RE1 a tab opened by `#/classe` never offers the earlier person's data; the box of « Mon profil » still leads back to one's own computer
RE2 a shared list read on a shared computer leaves neither its codes nor its profile in the address; « tout effacer » forgets it; an ordinary
    computer keeps the address; the pages say that the browser's history remains
RE3 the count is anonymous, for everyone: the page says it first, nothing stored holds the address, the browser or a key that links two days;
    no box to refuse it (owner, 2026-12-26: « l'objectif est surtout d'être anonymisé »), the browser's own signal is still obeyed
RE4 a removed contact is held as a keyed digest: never readable, found in every written form, and no key means a stop, never a publication
RE5 the server: a body over the limit is dropped while it is read, an unreadable size is not an error 500, ten wrong tokens then a wait,
    « Bearer » required, a store reached over https only; the tests' workflow only reads
RE6 browser: the shared list's address, the classroom entry
RE7 mutants, in memory
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

FILES = {"js": "static/app.js", "api": "api.py", "analytics": "analytics.py", "coordonnees": "coordonnees.py", "legal": "legal.py", "contact": "contact.py"}
WF = ROOT.parent / ".github" / "workflows" / "suptracker.yml"
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db, real, browser=False, **src):
        self.db, self.real, self.browser = db, real, browser
        self.src = {k: src.get(k) or apitext.chemin(ROOT / "suptracker" / p).read_text(encoding="utf-8") for k, p in FILES.items()}
        self.js = self.src["js"]

    def mod(self, name):
        m = types.ModuleType(f"suptracker.{name}")
        m.__package__, m.__file__ = "suptracker", str(ROOT / "suptracker" / f"{name}.py")
        sys.modules[f"_re_{name}"] = m
        exec(compile(self.src[name], m.__file__, "exec"), m.__dict__)  # noqa: S102 - the repository's own code
        return m


def node(prog):
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def top(js, name):
    i = re.search(rf"^(?:async )?function {name}\(", js, re.M).start()
    return js[i:js.index("\n}", i) + 2]


STORE = r"""
function mk() { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)),
  removeItem: (k) => m.delete(k), clear: () => m.clear(), keys: () => [...m.keys()].sort(), get length() { return m.size; }, key: (i) => [...m.keys()][i] }; }
let localStorage = mk(), sessionStorage = mk(); const profileBar = { render() {} };
"""


def bloc(js):
    i = js.index("const PARTAGE_KEY")
    return js[i:js.index("partagePurge();\n", i) + len("partagePurge();\n")]


def avant(js):
    i = js.index("let partageDemande")
    return js[i:js.index(': "");', i) + 6]


@check("RE1 a classroom tab never offers the earlier person's data")
def re1(c: Ctx):
    o = node(STORE + bloc(c.js) + avant(c.js) + r"""
const out = {};
localStorage.setItem("profile", '{"serie":"bg"}'); localStorage.setItem("voeux", '["1"]');
partageClasse(); out.classe = partageAvantHtml(); out.on = partageOn();
localStorage = mk(); sessionStorage = mk();
localStorage.setItem("profile", '{"serie":"bg"}'); localStorage.setItem("voeux", '["1"]');
partageSet(true); out.boite = partageAvantHtml();
process.stdout.write(JSON.stringify(out));""")
    bad = []
    if not o["on"] or 'id="pf-avant"' not in o["classe"]:
        bad.append(("the earlier data are not said", o["classe"][:80]))
    if "quitter" in o["classe"] or "nouvel onglet" in o["classe"] or "elles y restent" not in o["classe"]:       # sprint 13.5: no way there through a new tab either
        bad.append("the classroom entry offers to leave the mode, over someone else's data")
    if "pf-avant-quitter" not in o["boite"]:
        bad.append("one's own computer has no way back")
    for h in (o["classe"], o["boite"]):
        if h.count("<details") != h.count("</details>") or h.count("<div") != h.count("</div>") or "${" in h or "`" in h:
            bad.append("broken markup")
    return not bad, str(bad or "no way to the earlier data from #/classe")


@check("RE2 the shared list leaves the address; the pages say the history remains")
def re2(c: Ctx):
    corps = c.js[c.js.index("const listesLues = new Map();"):]
    corps = corps[:corps.index("  const ids = shareCodes(rawCodes);")] + "  return [rawCodes, rawProfile]; }\n"
    prog = STORE + bloc(c.js) + r"""
const seen = []; const history = { state: null, replaceState: (s, t, u) => { history.state = s; seen.push(u); } };
""" + corps + r"""
(async () => {
  const out = {};
  out.chez = [await viewListe("1,2", "s=bg&n=14.5"), seen.length];
  partageSet(true);
  out.lu = [await viewListe("1,2", "s=bg&n=14.5"), [...seen]];
  out.retour = await viewListe("", "");
  out.gardee = [hasSiteData(), partageClasse(), await viewListe("", ""), partageClasse()];   // the next student opens #/classe
  // two lists in one tab: each history entry finds its own again, an entry of neither finds none
  history.state = { y: 40 }; await viewListe("1,2", "s=bg&n=14.5"); const a = history.state;
  history.state = null; await viewListe("7,8", "s=stmg"); const b = history.state;
  history.state = a; out.deux = [await viewListe("", ""), a.y];
  history.state = b; out.deux.push(await viewListe("", ""));
  history.state = { y: 3 }; out.deux.push(await viewListe("", ""));
  history.state = null; await viewListe("1,2", "s=bg&n=14.5");
  eraseAllData();
  out.efface = await viewListe("", "");
  process.stdout.write(JSON.stringify(out));
})();"""
    o, bad = node(prog), []
    lu = ["1,2", "s=bg&n=14.5"]
    if o["chez"] != [lu, 0]:
        bad.append(("an ordinary computer", o["chez"]))
    if o["gardee"][:2] != [True, True] or o["gardee"][2] == lu or o["gardee"][3]:
        bad.append(("the class opened over a list just read", o["gardee"]))
    if o["lu"] != [lu, ["#/liste"]] or o["retour"] != lu:
        bad.append(("on a shared computer", o["lu"], o["retour"]))
    if o["deux"] != [lu, 40, ["7,8", "s=stmg"], ["", ""]]:
        bad.append(("two lists opened in the same tab", o["deux"]))
    if any(o["efface"]):
        bad.append(("the list survives « tout effacer »", o["efface"]))
    legal = " ".join(c.src["legal"].split())
    for wh, t in (("page", c.js), ("legal", legal)):
        if "Rien ne reste pour la personne suivante" in t:
            bad.append(f"{wh}: « rien ne reste » is false")
    if "L'historique du navigateur, lui, garde les pages ouvertes" not in legal or "navigation privée" not in legal or "fenêtre de navigation privée" not in c.js:
        bad.append("the history is not said")
    return not bad, str(bad or "address shortened, memory erased, history said")


@check("RE3 the count is anonymous, for everyone")
def re3(c: Ctx):
    import datetime as dt
    A, bad = c.mod("analytics"), []
    ip, ua, j = "203.0.113.7", "Navigateur-Test/1.0", dt.date(2026, 12, 26)
    un, meme, demain, autre = (A.visitor_id(*x) for x in ((ip, ua, j), (ip, ua, j), (ip, ua, j + dt.timedelta(days=1)), ("203.0.113.8", ua, j)))
    if un != meme or un in (demain, autre) or ip in un or ua in un or len(un) > 20:
        bad.append(("the day's pseudonym", un, demain))
    if not A.opted_out({"dnt": "1"}) or not A.opted_out({"sec-gpc": "1"}) or A.opted_out({}):
        bad.append("the browser's own signal")
    legal = " ".join(c.src["legal"].split())
    partie = legal[legal.index("2. Mesure d'audience, sans cookie"):legal.index("<h2>3.")]
    if not 0 < partie.find("sans chercher à savoir qui vous êtes") < partie.find("il ne reste que des totaux par jour, sans lien avec vous") < partie.find("la page lit dans votre navigateur"):
        bad.append("the page does not say it first")
    if re.search(r"(?i)ne (pas|plus) compter mes visites|neComptePas|refus-mesure", c.js + legal):
        bad.append("a box to refuse the count (owner: none)")
    return not bad, str(bad or "one pseudonym a day, linked to nothing; said first; no box")


CLE = "k" * 40


@check("RE4 removed contacts are keyed digests")
def re4(c: Ctx):
    CO, bad = c.mod("coordonnees"), []
    if any(not re.fullmatch(r"h:[0-9a-f]{64}", x) for x in CO.RETIRES):
        bad.append("a contact in clear in RETIRES")
    old = os.environ.get(CO.CLE)
    try:
        os.environ[CO.CLE] = CLE
        r = frozenset({CO.empreinte("Jean.Martin@univ-exemple.fr"), CO.empreinte("05 61 55 66 77")})
        if any("martin" in x.lower() or "0561556677" in x for x in r) or not all(re.fullmatch(r"h:[0-9a-f]{64}", x) for x in r):
            bad.append("the digest shows the contact")
        t = "Contact : jean.martin@univ-exemple.fr, +33 5 61 55 66 77, 05.61.55.66.77 ou autre@univ-exemple.fr"
        g = CO.garde({"a": [t]}, r)["a"][0]
        if g.count(CO.RETIRE_MASK) != 3 or "autre@univ-exemple.fr" not in g:
            bad.append(("masked", g))
        if CO.empreinte("a@b.fr", "x" * 40) == CO.empreinte("a@b.fr"):
            bad.append("the digest does not depend on the key: a phone number is found by trying them all")
        os.environ[CO.CLE] = ""
        try:
            CO.garde(t, r)
            bad.append("no key: the removed contact is published")
        except RuntimeError:
            pass
        if CO.garde(t, frozenset()) != t:
            bad.append("no removal, no key: nothing should stop")
    finally:
        os.environ.pop(CO.CLE, None) if old is None else os.environ.__setitem__(CO.CLE, old)
    lit = "\n".join((WF.parent / f"suptracker-{w}.yml").read_text(encoding="utf-8") for w in ("data", "lecture", "jpo", "criteres"))
    if lit.count("SUPTRACKER_RETIRES_CLE: ${{ secrets.SUPTRACKER_RETIRES_CLE }}") != 4:
        bad.append("a workflow that reads contacts has not the key")
    return not bad, str(bad or "never readable, found in every form, a stop without the key")


class Req:
    """A request sent in pieces: `lus` says how many the server read."""

    def __init__(self, n, headers=None, bout=1000, fin=None):
        self.headers, self.n, self.bout, self.lus, self.fin = headers or {}, n, bout, 0, fin

    async def stream(self):
        for _ in range(self.n):
            self.lus += 1
            yield b"x" * self.bout
        if self.fin:
            raise self.fin()


@check("RE5 the server's protections")
def re5(c: Ctx):
    from fastapi import HTTPException
    from starlette.requests import ClientDisconnect
    bad, api = [], c.src["api"]
    ns: dict = {"ClientDisconnect": ClientDisconnect}
    exec(compile("from __future__ import annotations\n" + top_py(api, "async def _lu("), "lu", "exec"), ns)  # noqa: S102
    lu = ns["_lu"]
    for nom, r, want, lus in (("over, in pieces", Req(1000), None, 6), ("over, announced", Req(1000, {"content-length": "1000000"}), None, 0),
                              ("not a number", Req(2, {"content-length": "douze"}), b"x" * 2000, 2), ("a number of 30 digits", Req(1, {"content-length": "9" * 30}), None, 0),
                              ("negative", Req(1, {"content-length": "-5"}), b"x" * 1000, 1), ("another script's digit", Req(1, {"content-length": "²"}), b"x" * 1000, 1),
                              ("the visitor left", Req(2, fin=ClientDisconnect), None, 2)):
        try:
            got = asyncio.run(lu(r, 5000))
        except ClientDisconnect:
            got = b"counted as an error of the site"
        if got != want or r.lus > lus:
            bad.append((nom, None if got is None else len(got), r.lus))
    # an answer nobody waits for any more is not counted; the same failure with the visitor still there is, and so is any other
    for nom, exc, parti, want in (("left before the answer", RuntimeError("No response returned."), True, ("499", 0)), ("no answer, visitor there", RuntimeError("No response returned."), False, ("levée", 1)),
                                  ("a real failure, visitor gone", ValueError("x"), True, ("levée", 1))):
        vus: list = []

        async def pool(f, *a):
            f(*a)

        async def suite(_):
            raise exc

        async def absent():
            return parti
        from fastapi.responses import Response
        m = {"Response": Response, "run_in_threadpool": pool, "A": types.SimpleNamespace(record_server_error=lambda *a: vus.append(a)), "_signature": lambda *a: "x"}
        exec(compile("from __future__ import annotations\n" + top_py(api, "async def _count_server_errors("), "compte", "exec"), m)  # noqa: S102
        try:
            r = str(asyncio.run(m["_count_server_errors"](types.SimpleNamespace(is_disconnected=absent), suite)).status_code)
        except (RuntimeError, ValueError):
            r = "levée"
        if (r, len(vus)) != want:
            bad.append((nom, r, len(vus)))
    if re.search(r"int\(request\.headers\.get\(\"content-length\"", api) or api.count("await _lu(request") != 3 or "await request.body()" in api:
        bad.append("a route reads its body another way")
    # the owner's token
    i = api.index("ESSAIS_MAX, ")
    src = api[i:api.index("\n\n\n", api.index("def _owner("))]
    import hmac
    import threading
    clock = types.SimpleNamespace(t=1000.0, monotonic=lambda: clock.t)
    env = {"SUPTRACKER_STATS_TOKEN": "t" * 20}
    n = {"hmac": hmac, "threading": threading, "time": clock, "os": types.SimpleNamespace(environ=env), "HTTPException": HTTPException,
         "A": types.SimpleNamespace(client_ip=lambda h: h.get("ip", "")), "CT": c.mod("contact"), "_hdrs": lambda r: r.headers}
    exec(compile("from __future__ import annotations\n" + src, "owner", "exec"), n)  # noqa: S102

    def code(auth, ip="1"):
        try:
            n["_owner"](types.SimpleNamespace(headers={"authorization": auth, "ip": ip}))
            return 200
        except HTTPException as e:
            return e.status_code
    ok = "Bearer " + "t" * 20
    if code(ok) != 200 or code("t" * 20) != 401 or code("Bearer é") != 401:
        bad.append("the token without « Bearer », or not ASCII")
    if any(code("", "9") != 401 for _ in range(30)):
        bad.append("a request without a token is counted as a try")
    serie = [code("Bearer non") for _ in range(12)]
    if serie != [401] * 8 + [429] * 4 or code(ok) != 429 or code(ok, "2") != 200:
        bad.append(("ten tries then a wait, for that address only", serie))
    six = [code("Bearer non", f"2a01:cb00:1:2::{k:x}") for k in range(1, 12)]
    if six != [401] * 10 + [429] or code(ok, "2a01:cb00:1:3::1") != 200:
        bad.append(("one IPv6 home changes address at will", six))
    clock.t += 901
    if code(ok) != 200 or n["_ESSAIS"]:
        bad.append("the wait does not end, or the address stays in memory")
    for k in range(3000):
        code("Bearer non", f"a{k}")
    if len(n["_ESSAIS"]) > 1000:
        bad.append(f"the memory of tries grows without end: {len(n['_ESSAIS'])}")
    if api.count("_owner(request)") < 3 or '"Jeton invalide"' in api.replace(src, ""):
        bad.append("a route checks the token on its own, without the limit")
    A = c.mod("analytics")
    for u, good in (("https://x.upstash.io/", True), ("http://x.upstash.io", False), ("http://127.0.0.1:9", True), ("http://127.0.0.1.evil.fr", False), ("ftp://x", False)):
        try:
            A.UpstashStore(u, "t")
            got = True
        except ValueError:
            got = False
        if got != good:
            bad.append(f"store address {u}: {'accepted' if got else 'refused'}")
    if "A.adresse_sure(url)" not in (ROOT / "suptracker" / "contact.py").read_text(encoding="utf-8"):
        bad.append("the messages' store takes any address")
    import yaml
    if yaml.safe_load(WF.read_text(encoding="utf-8")).get("permissions") != {"contents": "read"}:
        bad.append("the tests' workflow may write")
    return not bad, str(bad or "bodies bounded, tries bounded, https only, read-only tests")


def top_py(src, head):
    i = src.index(head)
    return re.split(r"\n(?=\S)", src[i:], maxsplit=1)[0] + "\n"


BROWSER = r"""
const { chromium } = require('playwright');
(async () => {
  const base = process.argv[1], b = await chromium.launch(), out = { errs: [] };
  const open = async (init) => { const x = await b.newContext({ viewport: { width: 390, height: 844 }, locale: 'fr-FR' }); if (init) await x.addInitScript(init);
    const p = await x.newPage(); p.on('pageerror', (e) => out.errs.push(String(e))); p.ev = [];
    p.on('request', (r) => { const u = new URL(r.url()); if (u.pathname === '/api/e') p.ev.push(1); }); return p; };
  let p = await open();
  await p.goto(base + '/#/info/confidentialite'); await p.waitForSelector('article.legal'); await p.waitForTimeout(500); out.avant = p.ev.length;
  await p.screenshot({ path: process.argv[2] + '/mesure.png' });
  out.large = await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth);
  p = await open(() => { Object.defineProperty(navigator, 'globalPrivacyControl', { get: () => true }); });
  await p.goto(base + '/#/info/confidentialite'); await p.waitForSelector('article.legal'); await p.waitForTimeout(500); out.signal = p.ev.length;
  p = await open();
  await p.goto(base + '/'); await p.evaluate(() => { localStorage.setItem('voeux', '["8279"]'); localStorage.setItem('profile', '{"serie":"bg"}'); });
  await p.goto(base + '/#/classe'); await p.waitForSelector('#pf-avant'); out.classe = [await p.locator('#pf-avant-quitter').count(), await p.textContent('#pf-avant')];
  await p.goto(base + '/#/liste/8279,39677/s=bg&m=ab&a=MATHS&b=SES&n=14.5'); await p.waitForSelector('#liste-print'); out.adresse = p.url();
  await p.goto(base + '/#/f/8279'); await p.waitForTimeout(600); await p.goBack(); await p.waitForSelector('#liste-print'); out.retour = p.url();
  const vus = () => p.evaluate(() => [...document.querySelectorAll('#view a[href^="#/f/"]')].map((a) => a.getAttribute('href').slice(4)));
  out.a = await vus(); await p.goto(base + '/#/f/8279'); await p.waitForTimeout(600);
  await p.goto(base + '/#/liste/39677/s=stmg'); await p.waitForSelector('#liste-print'); out.b = await vus();
  await p.goBack(); await p.waitForTimeout(600); await p.goBack(); await p.waitForSelector('#liste-print'); out.a2 = await vus();
  await b.close(); process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""


def servi(db):
    """The page on this warehouse, on a free port, without the audience store."""
    import socket
    import subprocess
    import tempfile
    import time
    import urllib.request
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
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}", os.environ.get("REFUS_SHOTS") or tempfile.mkdtemp()],
                         capture_output=True, text=True, timeout=300, cwd=ROOT)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


@check("RE6 browser: the shared list's address, the classroom entry")
def re6(c: Ctx):
    if not (c.browser and c.real):
        return True, "skipped: needs --browser and --real"
    o, bad = servi(c.db), []
    if not o["avant"] or o["signal"]:
        bad.append(("counted by default, never under the browser's own signal", o["avant"], o["signal"]))
    if o["classe"][0] or "nouvel onglet" in o["classe"][1] or "elles y restent" not in o["classe"][1]:
        bad.append(("classroom", o["classe"]))
    if any(x in o["adresse"] + o["retour"] for x in ("8279", "14.5")):
        bad.append(("address", o["adresse"], o["retour"]))
    if not {"8279", "39677"} <= set(o["a"]) or o["a2"] != o["a"] or "8279" in o["b"]:
        bad.append(("two lists in one tab, « Précédent » twice", o["a"], o["b"], o["a2"]))
    if o["errs"] or not o["large"]:
        bad.append((o["errs"][:2], o["large"]))
    return not bad, str(bad or "seen on a phone")


def mutants(c):
    def m_(s, a, b):
        assert s.count(a) >= 1, a
        return s.replace(a, b, 1)
    js, api, co = c.js, c.src["api"], c.src["coordonnees"]
    yield "RE1", "the class is not noted", {"js": m_(js, '[CLASSE_KEY, ONGLET_KEY].forEach((k) => sessionStorage.setItem', '[ONGLET_KEY].forEach((k) => sessionStorage.setItem')}
    yield "RE1", "a new tab, where the way back is one click", {"js": m_(js, "ne les effacez pas : elles y restent.", "elles y restent : ouvrez SupCompass dans un nouvel onglet.")}
    yield "RE1", "no way back anywhere", {"js": m_(js, "${enClasse() ? ", "${true ? ")}
    yield "RE2", "the address stays", {"js": m_(js, 'try { history.replaceState({ ...(history.state || {}), liste: n }, "", "#/liste"); }', "try { }")}
    yield "RE2", "the list survives the erasing", {"js": m_(js, 'if (typeof viewListe === "function") listesLues.clear();', "")}
    yield "RE2", "one list for the whole tab", {"js": m_(js, "const n = Math.random().toString(36).slice(2);", 'const n = "une";')}
    yield "RE2", "the place in the page forgotten", {"js": m_(js, "{ ...(history.state || {}), liste: n }", "{ liste: n }")}
    yield "RE2", "the class keeps the list just read", {"js": m_(js, "  if (lue) listesLues.clear();\n", "")}
    yield "RE5", "an IPv6 home tries for ever", {"api": m_(api, "CT.cap_address(A.client_ip(_hdrs(request)) or \"\")", "(A.client_ip(_hdrs(request)) or \"\")")}
    yield "RE2", "shortened at home too", {"js": m_(js, "async function viewListe(rawCodes, rawProfile) {\n  if (partageOn()) {", "async function viewListe(rawCodes, rawProfile) {\n  if (true) {")}
    an, le = c.src["analytics"], c.src["legal"]
    yield "RE3", "two days linked", {"analytics": m_(an, 'f"{day.isoformat()}|{ip}|{ua}"', 'f"{ip}|{ua}"')}
    yield "RE3", "the address readable", {"analytics": m_(an, "hashlib.sha256).hexdigest()[:20]", "hashlib.sha256).hexdigest()[:4] + ip")}
    yield "RE3", "the browser's signal ignored", {"analytics": m_(an, 'headers.get("dnt") == "1" or ', "")}
    yield "RE3", "not said on the page", {"legal": m_(le, "sans cookie et sans chercher à savoir qui vous êtes", "sans cookie")}
    yield "RE3", "a box again", {"js": js + "\nconst X = 'Ne pas compter mes visites';"}
    yield "RE4", "a plain hash", {"coordonnees": m_(co, "hmac.new(k.encode(), norme(contact).encode(), hashlib.sha256)", "hashlib.sha256(norme(contact).encode())")}
    yield "RE4", "silent without the key", {"coordonnees": m_(co, "    if len(k) < 32:\n        raise RuntimeError(", "    if len(k) < 32:\n        str(")}
    yield "RE4", "the written form matters", {"coordonnees": m_(co, "norme(contact).encode()", "contact.encode()")}
    yield "RE4", "a contact in clear", {"coordonnees": m_(co, "RETIRES: frozenset = frozenset()", 'RETIRES: frozenset = frozenset({"a@b.fr"})')}
    yield "RE5", "the whole body first", {"api": m_(api, "            if len(body) > cap:\n                return None\n    except ClientDisconnect:\n        return None\n    return body",
                                                         "    except ClientDisconnect:\n        return None\n    return None if len(body) > cap else body")}
    yield "RE5", "an unreadable size crashes", {"api": m_(api, "if dit.isascii() and dit.isdigit() and int(dit[:12]) > cap:", "if int(dit or 0) > cap:")}
    yield "RE5", "no limit of tries", {"api": m_(api, ">= ESSAIS_MAX:", ">= 10**9:")}
    yield "RE5", "« Bearer » optional", {"api": m_(api, 'if not given.startswith("Bearer ") or not hmac.compare_digest(given[7:]', 'if not hmac.compare_digest(given.removeprefix("Bearer ")')}
    yield "RE5", "an answer nobody waits for counted", {"api": m_(api, "            return Response(status_code=499)\n", "            pass\n")}
    yield "RE5", "a missing answer hidden", {"api": m_(api, " and await request.is_disconnected():", ":")}
    yield "RE5", "a visitor who left counted as an error", {"api": m_(api, "    except ClientDisconnect:\n        return None\n", "    except ZeroDivisionError:\n        return None\n")}
    yield "RE5", "the wait never ends", {"api": m_(api, "if now - v[-1] > ESSAIS_S]", "if False]").replace("if now - t <= ESSAIS_S)", "if True)")}
    yield "RE5", "memory without end", {"api": m_(api, "if given and (qui in _ESSAIS or len(_ESSAIS) < ESSAIS_ADRESSES):", "if given:")}
    yield "RE5", "http accepted", {"analytics": m_(c.src["analytics"], 'if u.scheme != "https" and not', "if False and not")}


@check("RE7 every mutant is caught by the check it targets")
def re7(c: Ctx):
    fns, vus, rates = {n.split()[0]: f for n, f in CHECKS}, 0, []
    for cible, nom, over in mutants(c):
        try:
            ok = fns[cible](Ctx(c.db, c.real, **{**c.src, **over}))[0]
        except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught)
            ok = False
        vus += 1
        if ok:
            rates.append((cible, nom))
    return not rates, f"{vus} mutants; survivors {rates}"


def run(db, real=False, browser=False):
    c, out = Ctx(db, real, browser), []
    for name, fn in CHECKS:
        try:
            ok, d = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
