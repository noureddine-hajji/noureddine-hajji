"""Red team of sprint 1, PR 1.2b (owner, 2026-11-29): a shared computer, the success indicator, a shorter contact retention.

    python scripts/redteam_partage.py [--db data/suptracker.duckdb] [--real] [--browser]

  PT1 one storage door: every read and write of the student's data goes through lsStore(); the only direct localStorage
      accesses are the mode's own helpers; every key the page stores (store.get / store.set / lsStore()) is in SITE_KEYS
  PT2 the mode in Node, the page's own helpers on fake storages: normal mode writes to localStorage; turning the mode on moves
      every key to sessionStorage and leaves only the flag; a write in the mode goes to sessionStorage; a NEW TAB (new
      sessionStorage, same localStorage) finds nothing of the student's; a stray key in localStorage is purged at load;
      turning it off moves the tab's data back and removes the flag
  PT3 browser (--browser): « Mon profil » on a phone: tick « ordinateur partagé », save a profile, add a vœu; the computer's
      localStorage then holds the flag only, a new tab shows no profile, 0 JS errors
  PT4 the success indicator: the beacon is { t: "liste", sure: <bool> } and nothing else (a code, a list, a string refused);
      one answer per visitor and day, the first wins; the dashboard shows nothing under K_ANON answers, else the share and its
      Wilson interval; the page sends it once, from Mes vœux in terminale, with the reading's own « aucune sécurité » test
  PT5 the words: the privacy page says the shared-computer box, the indicator (oui / non, never the list, k) and 6 months for a
      message (contact.retention_months() = 6 = 183 days); Mes vœux and the dashboard's method say the indicator
  PT6 wiring and docs: README section, CLAUDE.md rule, test file and its CI duration, PT3 in the nightly browser suite
  PT8 messages stored under the former 12-month TTL (Codex, PR #139): every read of the messages deletes the ones past their day
      + 183 days and caps the others' expiry (SQLite store, and an Upstash store through a fake endpoint)
  PT9 the class kit leads to the class link, never to the box, and names the button as « Mon profil » prints it
  PT7 mutation test of PT1-PT6, PT8 and PT9 (mutants built in memory)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
STATIC = ROOT / "suptracker" / "static"
CHECKS = []
NODE = shutil.which("node")

import nodefile  # noqa: E402

OWN_MONTHS, OWN_DAYS = 6, 183            # owner, 2026-11-29 (roadmap): a message is kept 6 months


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
        self.stats_js = (STATIC / "stats.js").read_text()
        self.src = {k: (ROOT / "suptracker" / f"{k}.py").read_text() for k in ("analytics", "legal", "contact")}
        self.readme = (ROOT / "README.md").read_text()
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""
        self.nightly = (ROOT / "scripts" / "browser_nightly.py").read_text()


def block(js: str) -> str:
    """The mode's helpers, as the page has them."""
    i, j = js.find("const PARTAGE_KEY"), js.find("partagePurge();\n")
    return js[i: j + len("partagePurge();\n")] if i >= 0 and j > i else ""


def site_keys(js: str) -> list:
    m = re.search(r"const SITE_KEYS = \[(.*?)\];", js, re.S)
    return re.findall(r'"([^"]+)"', m.group(1)) if m else []


# ------------------------------------------------------------------ PT1
@check("PT1 one storage door: the student's data only through lsStore(); every stored key is in SITE_KEYS")
def pt1(c: Ctx):
    bad = []
    b = block(c.js)
    rest = c.js.replace(b, "") if b else c.js
    direct = [m.start() for m in re.finditer(r"\blocalStorage\.", rest)]
    if not b or direct:
        bad.append(("direct localStorage outside the helpers", [rest[max(0, i - 30): i + 40] for i in direct[:3]]))
    used = set(re.findall(r'store\.(?:get|set)\("([^"]+)"', c.js)) | set(re.findall(r'lsStore\(\)\.(?:get|set)Item\("([^"]+)"', c.js))
    dyn = re.findall(r'store\.(?:get|set)\((?!")', c.js)
    keys = set(site_keys(c.js))
    if used - keys or dyn:
        bad.append(("stored keys missing from SITE_KEYS", sorted(used - keys), len(dyn)))
    for name in ("store = {", "const voeux = {", "const voeuxApp = {", "const basket = {"):
        i = c.js.find(name)
        body = c.js[i: c.js.find("\n};", i)] if i >= 0 else ""
        if not body or "lsStore()" not in body:
            bad.append(("does not go through lsStore", name))
    return not bad, f"{len(used)} keys stored, {len(keys)} listed; problems {bad[:3]}"


# ------------------------------------------------------------------ PT2
NODE_PROG = r"""
function mk() { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)),
  removeItem: (k) => m.delete(k), clear: () => m.clear(), keys: () => [...m.keys()].sort(), get length() { return m.size; },
  key: (i) => [...m.keys()][i] }; }
let localStorage = mk(), sessionStorage = mk();
const profileBar = { render() {} };
__BLOCK__
const store = {
  get(k, d) { try { return JSON.parse(lsStore().getItem(k)) ?? d; } catch (_) { return d; } },
  set(k, v) { try { lsStore().setItem(k, JSON.stringify(v)); } catch (_) {} },
};
const out = {};
store.set("profile", { serie: "bg" }); store.set("voeux", ["1"]);
out.normal = { ls: localStorage.keys(), ss: sessionStorage.keys() };
partageSet(true);                                        // an earlier person's data: a blank session, nothing erased, nothing shown
out.blank = { ls: localStorage.keys(), ss: sessionStorage.keys(), profile: store.get("profile", null), avant: partageAvant() };
partagePurge(); partageSet(false);                       // neither a reload nor the box may erase or hand it over
out.wait = { ls: localStorage.keys(), flag: partageOn() };
partageReprendre();                                      // audit 10, PR 6: this tab did not tick the box over its own data: nothing
out.refus = { ss: sessionStorage.keys(), profile: store.get("profile", null), moi: partageMoi() };
localStorage.removeItem("ordiPartage"); localStorage.removeItem("ordiPartageAvant");
partageSet(true, true); out.moi = partageMoi();          // the box of « Mon profil », over the data on its screen
partageReprendre();
out.on = { ls: localStorage.keys(), ss: sessionStorage.keys(), profile: store.get("profile", null) };
store.set("villeDepart", { nom: "Lyon" });
out.write = { ls: localStorage.keys(), ss: sessionStorage.keys() };
sessionStorage = mk();                                   // a new tab: its own sessionStorage, the same localStorage
out.newTab = { profile: store.get("profile", null), flag: partageOn() };
localStorage.setItem("voeux", "[\"9\"]");                 // a stray write (an old page, another tool)
partagePurge();
out.purge = localStorage.keys();
store.set("profile", { serie: "bt" });
partageSet(false);
out.off = { ls: localStorage.keys(), ss: sessionStorage.keys(), profile: store.get("profile", null), flag: partageOn() };
localStorage = mk(); sessionStorage = mk();
store.set("voeux", ["7"]); partageSet(true); store.set("voeux", ["8"]); partageEffacerAvant();
out.erase = { ls: localStorage.keys(), voeux: store.get("voeux", null), avant: partageAvant() };
localStorage = mk(); sessionStorage = mk();
store.set("voeux", []); store.set("guideVu", 1); partageSet(true);
out.settings = { ls: localStorage.keys(), avant: partageAvant() };
localStorage = mk(); sessionStorage = mk();
store.set("voeux", ["7"]); partageSet(true, true); sessionStorage = mk(); partageReprendre();      // the next tab has no such right
out.autre = { moi: partageMoi(), voeux: store.get("voeux", null), html: partageAvantHtml() };
store.set("voeux", ["8"]); store.set("villeDepart", { nom: "Lyon" }); partageQuitter();      // one's own computer: the mode is left
out.quitte = { ls: localStorage.keys(), ss: sessionStorage.keys(), voeux: store.get("voeux", null), flag: partageOn(), avant: partageAvant() };
localStorage = mk(); sessionStorage = mk();
out.c1 = partageClasse();                                // #/classe, first opening: the mode on, nothing to erase
store.set("voeux", ["3"]); store.set("profile", { serie: "bp" }); sessionStorage.setItem("metierQ", "infirmier");
out.c2 = partageClasse();                                // the next student opens #/classe in the tab left open
out.classe = { ls: localStorage.keys(), ss: sessionStorage.keys(), voeux: store.get("voeux", null), dit: partageNeufHtml().includes("est effacé"), une: partageNeufHtml() };
out.c3 = partageClasse();
// owner, 2026-12-27: another tab says « C'est mon ordinateur : quitter ce mode » while the class tab is open
localStorage = mk(); sessionStorage = mk();
store.set("voeux", ["7"]); partageClasse(); store.set("voeux", ["3"]);
const eleve = sessionStorage; sessionStorage = mk(); partagePurge(); store.set("voeux", ["4"]);    // Ctrl + click: a second tab of the student
const deux = sessionStorage; sessionStorage = mk(); partagePurge(); partageQuitter();        // the other tab, opened in the mode too: it leaves
const autre = { flag: partageOn(), voeux: store.get("voeux", null), seance: localStorage.getItem("ordiPartageSeance") };
sessionStorage = deux; const second = { flag: partageOn(), voeux: store.get("voeux", null) }; store.set("voeux", ["4", "5"]); second.ls = localStorage.getItem("voeux");
sessionStorage = eleve;                                                                      // back in the class tab
const vu = { flag: partageOn(), voeux: store.get("voeux", null), avant: partageAvant(), carte: /id="pf-partage" checked disabled/.test(partageCard()) && partageCard().includes("il reste dans ce mode jusqu'à sa fermeture") };
sessionStorage.setItem("metierQ", "infirmier");
store.set("voeux", ["3", "4"]); partagePurge(); partageSet(false);
const ecrit = { ls: localStorage.getItem("voeux"), ss: sessionStorage.getItem("voeux") };
localStorage.setItem("ordiPartage", "1"); localStorage.setItem("ordiPartageAvant", "1"); eraseAllData(true);       // « de cet onglet » on screen, the box ticked again elsewhere
const course = { ls: localStorage.getItem("voeux"), avant: localStorage.getItem("ordiPartageAvant") };
localStorage.removeItem("ordiPartage"); localStorage.removeItem("ordiPartageAvant"); sessionStorage.setItem("metierQ", "infirmier"); store.set("voeux", ["3"]);
eraseAllData();
const fini = { mots: sessionStorage.getItem("metierQ"), ls: localStorage.getItem("voeux"), voeux: store.get("voeux", null), reste: hasSiteData() };
store.set("voeux", ["5"]);                                                                   // the next student reopens #/classe in this tab
const suivant = { neuf: partageClasse(), flag: localStorage.getItem("ordiPartage"), seance: localStorage.getItem("ordiPartageSeance") === new Date().toDateString(), avant: partageAvant(), voeux: store.get("voeux", null), ls: localStorage.getItem("voeux") };
out.seule = { autre, second, vu, ecrit, course, fini, suivant };
localStorage = mk(); sessionStorage = mk();
partageClasse(); store.set("voeux", ["3"]); partageSet(false);                               // the box unticked in the class tab itself: as before
out.decoche = { flag: partageOn(), ls: localStorage.keys(), ss: sessionStorage.keys() };
localStorage = mk(); sessionStorage = mk();
partageSet(true, true); const un = sessionStorage; sessionStorage = mk(); partagePurge();        // one's own computer: the box, then a second tab
const chez = { pendant: partageOn() }; const bis = sessionStorage; sessionStorage = un; partageSet(false);
sessionStorage = bis; partagePurge(); store.set("voeux", ["6"]);
out.chezsoi = { ...chez, flag: partageOn(), ls: localStorage.getItem("voeux"), ss: sessionStorage.keys() };
localStorage = mk(); sessionStorage = mk();
partageClasse(); localStorage.setItem("ordiPartageSeance", "Mon Jan 04 2021"); sessionStorage = mk(); partagePurge();      // #/classe opened another day
out.lendemain = { flag: partageOn(), ss: sessionStorage.keys() };
localStorage = mk(); sessionStorage = mk();
store.set("projet", { 1: "x" }); partageSet(true); eraseAllData();
out.all = { ls: localStorage.keys(), avant: partageAvant() };
process.stdout.write(JSON.stringify(out));
"""


def node_mode(js: str):
    if not NODE:
        return None
    b = block(js)
    if not b:
        return {"error": "no helpers"}
    b = b.replace("partagePurge();\n", "")            # the load-time purge runs explicitly below
    b += js[js.find("const partageNeufHtml"): js.find("function bindPartage(")]      # what the page then says
    r = nodefile.run([NODE, "-e", NODE_PROG.replace("__BLOCK__", b)], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout) if r.returncode == 0 else {"error": r.stderr[-300:]}


@check("PT2 the mode on fake storages: a blank session, the earlier data asked about, then only the flag left in localStorage; a new tab finds nothing; purge; off = back")
def pt2(c: Ctx):
    o = node_mode(c.js)
    if o is None:
        return True, "node absent: not run"
    if "error" in o:
        return False, o["error"]
    want = {
        "normal": {"ls": ["profile", "voeux"], "ss": []},
        "blank": {"ls": ["ordiPartage", "ordiPartageAvant", "profile", "voeux"], "ss": [], "profile": None, "avant": True},
        "wait": {"ls": ["ordiPartage", "ordiPartageAvant", "profile", "voeux"], "flag": True},
        "erase": {"ls": ["ordiPartage"], "voeux": ["8"], "avant": False},
        "settings": {"ls": ["ordiPartage"], "avant": False},
        "all": {"ls": ["ordiPartage"], "avant": False},
        "refus": {"ss": [], "profile": None, "moi": False}, "moi": True,
        "quitte": {"ls": ["villeDepart", "voeux"], "ss": [], "voeux": ["7"], "flag": False, "avant": False},
        "c1": False, "c2": True, "c3": False,
        "classe": {"ls": ["ordiPartage", "ordiPartageSeance"], "ss": ["ordiPartageClasse", "ordiPartageNeuf", "ordiPartageOnglet"], "voeux": None, "dit": True, "une": ""},
        "on": {"ls": ["ordiPartage"], "ss": ["profile", "voeux"], "profile": {"serie": "bg"}},
        "write": {"ls": ["ordiPartage"], "ss": ["profile", "villeDepart", "voeux"]},
        "newTab": {"profile": None, "flag": True},
        "purge": ["ordiPartage"],
        "seule": {"autre": {"flag": False, "voeux": ["7"], "seance": None},                                          # the owner of the computer: back home
                  "second": {"flag": True, "voeux": ["4"], "ls": '["7"]'}, "course": {"ls": '["7"]', "avant": "1"},      # their second tab; the race
                  "vu": {"flag": True, "voeux": ["3"], "avant": False, "carte": True},                 # the student: nothing has changed
                  "ecrit": {"ls": '["7"]', "ss": '["3","4"]'}, "fini": {"mots": None, "ls": '["7"]', "voeux": None, "reste": False},
                  "suivant": {"neuf": True, "flag": "1", "seance": True, "avant": True, "voeux": None, "ls": '["7"]'}},
        "chezsoi": {"pendant": True, "flag": False, "ls": '["6"]', "ss": []},      # the box ticked at home: no tab is left behind
        "lendemain": {"flag": True, "ss": []},
        "decoche": {"flag": False, "ls": ["voeux"], "ss": []},
        "off": {"ls": ["profile"], "ss": [], "profile": {"serie": "bt"}, "flag": False},
    }
    bad = [(k, o.get(k), v) for k, v in want.items() if o.get(k) != v]
    a = o["autre"]
    if a["moi"] or a["voeux"] is not None or "pf-avant-mine" in a["html"] or "pf-avant-del" not in a["html"] or a["html"].index("pf-avant-quitter") < a["html"].index("<details"):
        bad.append(("another tab is offered the earlier data", a))
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ PT3
BROWSER = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const base = process.argv[process.argv.length - 2], code = process.argv[process.argv.length - 1];
  const b = await chromium.launch(); const errs = [];
  const ctx = await b.newContext({ ...devices['Pixel 5'] }); let p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message));
  await p.goto(base + '/#/profil'); await p.waitForSelector('#pf-partage', { timeout: 60000 });
  await p.evaluate((c) => { store.set('profile', { statut: 'terminale', serie: 'bt', mention: 'tb' }); voeux.add(c); }, code);   // student A, normal mode
  await p.close(); p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message));                                    // A leaves; B opens the class entry
  await p.goto(base + '/#/classe'); await p.waitForSelector('#pf-avant', { timeout: 60000 });
  const blank = await p.evaluate(() => ({ profile: store.get('profile', null), voeux: voeux.get().length, tab: document.querySelector('#view').innerText.includes('technologique') && !!store.get('profile', null), offered: !!document.querySelector('#pf-avant-mine') }));
  await p.click('#pf-avant-del'); await p.waitForTimeout(300);
  const gone = await p.evaluate(() => !document.querySelector('#pf-avant') && Object.keys(localStorage).sort().join() === 'ordiPartage,ordiPartageSeance');
  await p.evaluate((c) => { store.set('profile', { statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'b' }); voeux.add(c); }, code);
  const ls = await p.evaluate(() => Object.keys(localStorage).sort());
  const ss = await p.evaluate(() => Object.keys(sessionStorage).filter((k) => !k.startsWith('fb:')).sort());
  const info = await p.evaluate(() => !!document.querySelector('#pf-partage-card [role=status]'));
  const p2 = await ctx.newPage(); p2.on('pageerror', (e) => errs.push(e.message));
  await p2.goto(base + '/#/voeux'); await p2.waitForSelector('#view h1', { timeout: 60000 });
  const tab2 = await p2.evaluate(() => ({ profile: store.get('profile', null), voeux: voeux.get().length }));
  // audit 10, PR 6: the box ticked over one's own data gives them back; the tab left open and reopened on #/classe does not
  await p.goto(base + '/#/voeux'); await p.waitForSelector('#view h1', { timeout: 60000 });
  await p.evaluate(() => { location.hash = '#/classe'; });
  await p.waitForSelector('#pf-neuf', { timeout: 60000 });
  const next = await p.evaluate(() => ({ profile: store.get('profile', null), voeux: voeux.get().length, hash: location.hash }));
  await p.evaluate((c) => { store.set('profile', { statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'b' }); voeux.add(c); }, code);
  await p.goBack(); await p.waitForTimeout(1500);
  const back = await p.evaluate(() => ({ voeux: voeux.get().length, neuf: !!document.querySelector('#pf-neuf') }));
  process.stdout.write(JSON.stringify({ blank, gone, ls, ss, info, tab2, next, back, errs }));
  await b.close();
})();
"""


@check("PT3 browser: shared computer ticked on a phone: localStorage keeps the flag only, a new tab is empty, 0 JS errors")
def pt3(c: Ctx):
    if not (c.browser and c.real and NODE):
        return True, "browser check skipped (--browser with the real warehouse)"
    import socket
    import subprocess
    import time
    import urllib.request
    import duckdb
    con = duckdb.connect(str(c.db), read_only=True)
    code = con.execute("SELECT max(cod_aff_form) FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchone()[0]
    con.close()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT,
                           env={**os.environ, "SUPTRACKER_DB": str(c.db), "SUPTRACKER_ANALYTICS": "off"},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/version", timeout=2)
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        r = nodefile.run([NODE, "-e", BROWSER, f"http://127.0.0.1:{port}", str(code)], capture_output=True, text=True,
                         timeout=300, cwd=ROOT)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    if r.returncode:
        return False, r.stderr[-300:]
    o = json.loads(r.stdout)
    bad = []
    if o["blank"] != {"profile": None, "voeux": 0, "tab": False, "offered": False} or not o["gone"]:
        bad.append(("student B meets student A's data", o["blank"], o["gone"]))
    if o["ls"] != ["ordiPartage", "ordiPartageSeance"]:        # the flag and the date of the class session
        bad.append(("localStorage", o["ls"]))
    if "profile" not in o["ss"] or "voeux" not in o["ss"]:
        bad.append(("sessionStorage", o["ss"]))
    if not o["info"]:
        bad.append("the mode is not said on the page")
    if o["tab2"] != {"profile": None, "voeux": 0}:
        bad.append(("a new tab sees the data", o["tab2"]))
    if o["next"] != {"profile": None, "voeux": 0, "hash": "#/profil"}:
        bad.append(("#/classe in the tab left open", o["next"]))
    if o["back"] != {"voeux": 1, "neuf": False}:
        bad.append(("« Back » starts another session", o["back"]))
    if o["errs"]:
        bad.append(("JS errors", o["errs"][:2]))
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ PT4
def indicator_problems(analytics_src: str, js: str, db: Path | None) -> list:
    import types
    bad = []
    A = types.ModuleType("suptracker._pt_analytics")
    A.__package__, A.__file__ = "suptracker", str(ROOT / "suptracker" / "analytics.py")
    sys.modules[A.__name__] = A
    try:
        exec(compile(analytics_src, A.__file__, "exec"), A.__dict__)
        good = [{"t": "liste", "sure": True}, {"t": "liste", "sure": False}]
        refused = [{"t": "liste"}, {"t": "liste", "sure": "oui"}, {"t": "liste", "sure": 1}, {"t": "liste", "sure": True, "cod": "12"},
                   {"t": "liste", "sure": True, "ids": ["1", "2"]}, {"t": "liste", "sure": None}]
        for e in good:
            try:
                if A.validate_client_event(e) != ("liste", {"sure": e["sure"]}):
                    bad.append(("validated as", e))
            except A.Rejected:
                bad.append(("refused", e))
        for e in refused:
            try:
                A.validate_client_event(e)
                bad.append(("accepted", e))
            except A.Rejected:
                pass
        from datetime import date
        day = date(2027, 2, 1)
        k = A._day_keys(day)
        o1 = A.ops_for("liste", {"sure": True}, "v1", day)
        o2 = A.ops_for("liste", {"sure": False}, "v1", day)
        tok = [x for x in o1 + o2 if x[0] == "o"]
        if len(tok) != 2 or tok[0][4] != tok[1][4] or tok[0][2] != "liste:oui" or tok[1][2] != "liste:non" or tok[0][1] != k["d"]:
            bad.append(("one answer per visitor-day, first wins", tok))
        if any("cod" in repr(x) or "voeu" in repr(x).lower() for x in o1):
            bad.append("the list leaks into the counters")
        # the dashboard figure through the real store, under and over K_ANON
        tmp = tempfile.mkdtemp(prefix="pt-an-")
        A.reset_store(A.SqliteStore(Path(tmp) / "c.sqlite"))
        os.environ.pop("UPSTASH_REDIS_REST_URL", None)
        os.environ.pop("KV_REST_API_URL", None)

        def run_day(sures):
            A.reset_store(A.SqliteStore(Path(tempfile.mkdtemp(prefix="pt-an-")) / "c.sqlite"))
            for i, s in enumerate(sures):
                A.record("liste", {"sure": s}, {"x-real-ip": f"10.9.0.{i + 1}", "user-agent": "Mozilla/5.0 PT"})
                A.record("liste", {"sure": not s}, {"x-real-ip": f"10.9.0.{i + 1}", "user-agent": "Mozilla/5.0 PT"})   # same visitor: ignored
            return A.summarize(7).get("liste")
        low = run_day([True, False])
        high = run_day([True, True, True, False])
        if not low or low.get("share") is not None or low.get("oui") is not None or not low.get("hidden"):
            bad.append(("under K_ANON something shown", low))
        if not high or high.get("oui") != 3 or high.get("non") != 1 or abs((high.get("share") or 0) - 0.75) > 1e-9 \
                or not (high.get("ci") and 0 <= high["ci"][0] <= 0.75 <= high["ci"][1] <= 1):
            bad.append(("dashboard figure", high))
    except Exception as e:  # noqa: BLE001
        bad.append(("crash", f"{type(e).__name__}: {e}"))
    finally:
        sys.modules.pop(A.__name__, None)
    calls = re.findall(r'track\("liste",[^\n]*', js)
    i = js.find("async function viewVoeux(")
    vv = js[i: js.find("\n}\n", i)] if i >= 0 else ""
    if len(calls) != 1 or 'track("liste", { sure: L.securite_sure > 0 });' not in vv:
        bad.append(("the page's beacon", calls))
    j = js.find("async function viewVoeuxReo(")
    if j >= 0 and 'track("liste"' in js[j: js.find("\n}\n", j)]:
        bad.append("sent outside terminale (no zone there)")
    return bad


@check("PT4 indicator: { t: liste, sure: bool } only; one answer per visitor-day; nothing shown under K_ANON; sent once from Mes vœux")
def pt4(c: Ctx):
    import os as _os
    saved = _os.environ.get("SUPTRACKER_ANALYTICS")
    _os.environ["SUPTRACKER_ANALYTICS"] = "on"
    try:
        bad = indicator_problems(c.src["analytics"], c.js, c.db)
    finally:
        if saved is None:
            _os.environ.pop("SUPTRACKER_ANALYTICS", None)
        else:
            _os.environ["SUPTRACKER_ANALYTICS"] = saved
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ PT5
def text_of(fragment: str) -> str:
    import html
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


@check("PT5 words: the privacy page says the box, the indicator and 6 months; Mes vœux and the dashboard say the indicator")
def pt5(c: Ctx):
    import importlib
    CT = importlib.import_module("suptracker.contact")
    LG = importlib.import_module("suptracker.legal")
    try:
        t = text_of(c.page if hasattr(c, "page") else LG.confidentialite())
        tc = text_of(LG.contact()) if hasattr(LG, "contact") else ""
    except Exception as e:  # noqa: BLE001
        return False, f"page: {e}"
    need = {
        "the box": "cochez dans « Mon profil » la case « Ordinateur partagé »" in t and "s'effacent quand vous le fermez" in t,
        "the indicator": "il compte une seule réponse, oui ou non" in t and "Ni la liste ni ses formations ne sont envoyées" in t
        and "au moins 3 réponses" in t,
        "6 months (page)": f"{OWN_MONTHS} mois" in t and "12 mois" not in t,
        "6 months (code)": getattr(CT, "RETENTION_DAYS", None) == OWN_DAYS and CT.retention_months() == OWN_MONTHS,
        "6 months (contact page)": not tc or (f"{OWN_MONTHS} mois" in tc and "12 mois" not in tc),
        "Mes vœux": "si votre liste compte au moins un vœu de sécurité solide (oui ou non)" in c.js,
        "the class tab erases itself only": all(c.js.count('Tout effacer de ${' + x + ' ? "cet onglet" : "ce navigateur"}') == 1 for x in ("ongletSeul()", "eraseSeul"))
            and "eraseSeul = ongletSeul();" in c.js and "eraseAllData(eraseSeul);" in c.js and "eraseAllData(seul); all();" in c.js,
        "dashboard": "L'indicateur de réussite compte, une fois par visiteur et par jour" in c.stats_js
        and "${listeIndic(d.liste)}" in c.stats_js,
    }
    bad = [k for k, v in need.items() if not v]
    return not bad, f"missing {bad}"


# ------------------------------------------------------------------ PT6
@check("PT6 wiring and docs: README, CLAUDE.md, test file and its CI duration, PT3 in the nightly browser suite")
def pt6(c: Ctx):
    durations = (ROOT / "tests" / "durations.json").read_text()
    need = {"README": "## Ordinateur partagé, indicateur de réussite (sprint 1, PR 1.2b" in c.readme,
            "CLAUDE.md": "**Shared computer and success indicator (sprint 1, PR 1.2b" in c.claude,
            "test file": (ROOT / "tests" / "test_partage.py").exists() and '"tests/test_partage.py"' in durations,
            "nightly": '"partage": ("PT3",)' in c.nightly}
    bad = [k for k, v in need.items() if not v]
    return not bad, f"missing {bad}"


# ------------------------------------------------------------------ PT8
def retention_problems(CT) -> list:
    """Messages stored under the former 12-month TTL (Codex, PR #139): every read caps them at their day + 183 days."""
    import time
    from datetime import date, timedelta
    bad = []
    now, today = time.time(), date.today()

    def rec(days_ago, n):
        d = today - timedelta(days=days_ago)
        mid = f"{d:%Y%m%d}-{n:012x}"
        return mid, json.dumps({"id": mid, "jour": d.isoformat(), "type": "autre", "message": "x" * 12, "page": None, "code": None,
                                "email": None})
    old, recent, fresh = rec(OWN_DAYS + 17, 1), rec(100, 2), rec(1, 3)
    st = CT.SqliteStore(Path(tempfile.mkdtemp(prefix="pt-ct-")) / "c.sqlite")
    saved = CT._STORE
    CT.reset_store(st)
    try:
        for mid, v in (old, recent, fresh):
            st.put(f"{CT.PREFIX}:msg:{mid}", v, 365 * 86400)             # stored before PR 1.2b: a 12-month TTL
        got = [m["id"] for m in CT.messages()]
        if old[0] in got or recent[0] not in got or fresh[0] not in got:
            bad.append(("messages read", got))
        with st._db() as c:
            exp = {k.rsplit(":", 1)[1]: e for k, _, e in c.execute("SELECT * FROM msg")}
        if old[0] in exp:
            bad.append("an expired message is still stored")
        for mid, days_ago in ((recent[0], 100), (fresh[0], 1)):
            left = (exp.get(mid, 0) - now) / 86400
            if not (OWN_DAYS - days_ago - 1 <= left <= OWN_DAYS - days_ago + 1.01):
                bad.append(("expiry not capped at the day + 183", mid, round(left, 1)))
    finally:
        CT.reset_store(saved)
    # Upstash: the same rule through its commands (a fake REST endpoint)
    calls = []
    up = CT.UpstashStore("https://example.invalid", "t")
    values = {f"{CT.PREFIX}:msg:{m}": v for m, v in (old, recent)}

    def fake(path, body):
        calls.append(body[0] if isinstance(body[0], str) else body[0][0])
        if body[0] == "SCAN":
            return {"result": ["0", list(values)]}
        if body[0] == "MGET":
            return {"result": [values[k] for k in body[1:]]}
        if body[0] == "DEL":
            values.pop(body[1], None)
            return {"result": 1}
        return {"result": 1}
    up._call = fake
    CT.reset_store(up)
    try:
        CT.enforce_retention(now)
    finally:
        CT.reset_store(saved)
    if calls.count("DEL") != 1 or calls.count("EXPIREAT") != 1:
        bad.append(("upstash commands", calls))
    return bad


@check("PT8 messages stored under the 12-month TTL: every read deletes the ones past 183 days and caps the others (SQLite, Upstash)")
def pt8(c: Ctx):
    import types
    CT = types.ModuleType("suptracker._pt_contact")
    CT.__package__, CT.__file__ = "suptracker", str(ROOT / "suptracker" / "contact.py")
    sys.modules[CT.__name__] = CT
    try:
        exec(compile(c.src["contact"], CT.__file__, "exec"), CT.__dict__)
        bad = retention_problems(CT)
    except Exception as e:  # noqa: BLE001
        bad = [("crash", f"{type(e).__name__}: {e}")]
    finally:
        sys.modules.pop(CT.__name__, None)
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ PT7
@check("PT9 the class kit leads to the class link, never to the box, and names the button that a class tab shows")
def pt9(c: Ctx):
    i, j = c.js.index("const KIT_INTRO"), c.js.index("async function viewKit")
    kit, sheet = c.js[i:j], c.js[j:j + 6000]
    fin, bad = "« Fin de séance : tout effacer maintenant »", []
    for old in ("Tout effacer de ce navigateur", "Je suis sur un ordinateur partagé", "« Ordinateur partagé »"):
        if old in kit or old in sheet:
            bad.append(("the kit still says", old))
    got = (kit.count("lien de classe"), kit.count(fin), sheet.count(fin), kit.count("l'adresse du site suivie de « #/classe »"))
    if got != (10, 4, 1, 2) or "ouvrez d'abord le lien de classe : <strong>${esc(site)}#/classe</strong>" not in sheet:
        bad.append(("class link, button in the kit, on the sheet, address told", got))
    if 'id="pf-partage-erase">' + fin.strip("« »") + "</button>" not in c.js:
        bad.append("the button named by the kit is not on « Mon profil »")
    return not bad, f"{bad}" if bad else f"{got[0]} mentions of the class link, the button named {got[1] + got[2]} times as « Mon profil » prints it"


MUTANTS = [
    ("the kit sends back to the box", "js", "il ouvre d'abord le lien de classe.", "il coche d'abord « Ordinateur partagé ».", {"PT9"}),
    ("the kit names a button a class tab does not show", "js", "il clique enfin sur « Fin de séance : tout effacer maintenant »", "il clique enfin sur « Tout effacer de ce navigateur »", {"PT9"}),
    ("the sheet does not give the class address", "js", "<strong>${esc(site)}#/classe</strong>", "<strong>${esc(site)}</strong>", {"PT9"}),
    ("the button renamed without the kit", "js", 'id="pf-partage-erase">Fin de séance : tout effacer maintenant', 'id="pf-partage-erase">Tout effacer', {"PT9"}),
    ("any tab may take the earlier data (audit 10)", "js", "  if (!partageMoi()) return;\n", "  if (!partageAvant()) return;\n", {"PT2"}),
    ("every tab is said to be theirs", "js", 'if (moi && partageAvant()) sessionStorage.setItem(MOI_KEY, "1"); else', 'if (partageAvant()) sessionStorage.setItem(MOI_KEY, "1"); else', {"PT2"}),
    ("#/classe keeps the session of the tab left open", "js", "    [...avant, MOI_KEY].forEach((k) => sessionStorage.removeItem(k));\n", "", {"PT2"}),
    ("#/classe forgets the job page's words", "js", "const avant = [...SITE_KEYS, ...SESSION_ONLY_KEYS].filter", "const avant = [...SITE_KEYS].filter", {"PT2"}),
    ("leaving the mode replaces the earlier list", "js", "if (v !== null && !plein(localStorage.getItem(k))) localStorage", "if (v !== null) localStorage", {"PT2"}),
    ("the earlier data imported (SC-11)", "js", "      if (!partageAvant()) SITE_KEYS.forEach((k) => localStorage.removeItem(k));\n      if (moi", "      partageMove(localStorage, sessionStorage);\n      if (moi", {"PT2"}),
    ("the earlier data erased without a word", "js", "  if (partageAvant()) return;      // an earlier", "  // an earlier", {"PT2"}),
    ("the box hands the earlier data over", "js", "if (on === partageFlag() || (!on && partageAvant())) return;", "if (on === partageFlag()) return;", {"PT2"}),
    ("a direct localStorage write left", "js", 'set(k, v) { try { lsStore().setItem(k, JSON.stringify(v)); }', 'set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); }', {"PT1"}),
    ("a key missing from SITE_KEYS", "js", '"villeDepart", "projet",', '"projet",', {"PT1", "PT2"}),
    ("the flag kept in sessionStorage", "js", 'const partageFlag = () => { try { return localStorage.getItem(PARTAGE_KEY) === "1"; }',
     'const partageFlag = () => { try { return sessionStorage.getItem(PARTAGE_KEY) === "1"; }', {"PT1", "PT2"}),
    ("the class tab leaves the mode with the computer (27 December)", "js", "return partageFlag() || ongletPartage(); }", "return partageFlag(); }", {"PT2"}),
    ("the class tab erases the computer's own list", "js", "seul || ongletSeul() ? [sessionStorage] : [localStorage, sessionStorage]", "[localStorage, sessionStorage]", {"PT2"}),
    ("« tout effacer » forgets the job page's words", "js", "[...SITE_KEYS, ...SESSION_ONLY_KEYS].forEach((k) => lieux", "SITE_KEYS.forEach((k) => lieux", {"PT2"}),
    ("the locked box gives no reason", "js", '${ongletSeul() ? \'<p class="small">Cet onglet', '${false ? \'<p class="small">Cet onglet', {"PT2"}),
    ("the class tab claims to erase the whole browser", "js", 'id="pf-erase-all">Tout effacer de ${ongletSeul() ? "cet onglet" : "ce navigateur"}<', 'id="pf-erase-all">Tout effacer de ce navigateur<', {"PT5"}),
    ("the class tab purges the computer's own list", "js", "  if (!partageFlag()) return;\n", "  if (!partageOn()) return;\n", {"PT2"}),
    ("the class tab says the computer's own data are its own", "js", "(!ongletSeul() && localStorage.getItem(k) !== null)", "(localStorage.getItem(k) !== null)", {"PT2"}),
    ("#/classe reopened does not put the computer back in the mode", "js", "    partageSet(true);                                  // the computer", "    // the computer", {"PT2"}),
    ("unticking the box leaves the class tab stuck in the mode", "js", "(k) => localStorage.removeItem(k)); [CLASSE_KEY, ONGLET_KEY].forEach((k) => sessionStorage.removeItem(k)); }", "(k) => localStorage.removeItem(k)); }", {"PT2"}),
    ("a second tab of the student leaves with the computer", "js", 'if (seanceDuJour()) sessionStorage.setItem(ONGLET_KEY, "1");', "", {"PT2"}),
    ("the box ticked at home leaves its other tabs stuck in the mode", "js", 'if (seanceDuJour()) sessionStorage', "sessionStorage", {"PT2"}),
    ("the class session not told from the box", "js", 'localStorage.setItem(SEANCE_KEY, new Date().toDateString());', "", {"PT2"}),
    ("the class session never ends", "js", "localStorage.getItem(SEANCE_KEY) === new Date().toDateString();", "localStorage.getItem(SEANCE_KEY) !== null;", {"PT2"}),
    ("the session outlives the mode (left)", "js", "[AVANT_KEY, PARTAGE_KEY, SEANCE_KEY]", "[AVANT_KEY, PARTAGE_KEY]", {"PT2"}),
    ("the session outlives the mode (box unticked)", "js", "[PARTAGE_KEY, SEANCE_KEY].forEach", "[PARTAGE_KEY].forEach", {"PT2"}),
    ("« Fin de séance » erases the computer's list when the box is ticked again meanwhile", "js", "eraseAllData(seul); all();", "eraseAllData(); all();", {"PT5"}),
    ("one's own computer: the tab that leaves stays in the mode", "js", "[MOI_KEY, ONGLET_KEY].forEach", "[MOI_KEY].forEach", {"PT2"}),
    ("« de cet onglet » erases the computer's list when the box is ticked again meanwhile", "js", "seul || ongletSeul() ? [sessionStorage]", "ongletSeul() ? [sessionStorage]", {"PT2"}),
    ("a box that does nothing left clickable", "js", '${partageAvant() || ongletSeul() ? " disabled" : ""}', '${partageAvant() ? " disabled" : ""}', {"PT2"}),
    ("turning on copies instead of moving", "js", "if (v !== null) to.setItem(k, v); from.removeItem(k); });", "if (v !== null) to.setItem(k, v); });", {"PT2"}),
    ("no purge at load", "js", "  try { SITE_KEYS.forEach((k) => localStorage.removeItem(k)); } catch (_) { /* storage blocked */ }", "  return;", {"PT2"}),
    ("the indicator carries a code", "analytics", 'if not isinstance(sure, bool) or set(e) - {"t", "sure"}:', "if not isinstance(sure, bool):", {"PT4"}),
    ("every reading counted", "analytics", 'f"liste|{vid}"))', 'f"liste|{vid}|{p[\'sure\']}"))', {"PT4"}),
    ("shown under k", "analytics", "if oui + non >= K_ANON else", "if oui + non >= 1 else", {"PT4"}),
    ("the beacon sends the list", "js", 'track("liste", { sure: L.securite_sure > 0 });',
     'track("liste", { sure: L.securite_sure > 0, ids });', {"PT4"}),
    ("the indicator not said in Mes vœux", "js", "si votre liste compte au moins un vœu de sécurité solide (oui ou non)", "", {"PT5"}),
    ("the dashboard drops the figure", "stats_js", "${listeIndic(d.liste)}", "", {"PT5"}),
    ("old messages kept (no enforcement on read)", "contact", "def messages(now: float | None = None) -> list[dict]:\n    enforce_retention(now)\n",
     "def messages(now: float | None = None) -> list[dict]:\n", {"PT8"}),
    ("expired messages kept, only capped", "contact", "        if lim <= now:\n            gone += bool(s.delete(key))\n        else:", "        if False:\n            pass\n        else:", {"PT8"}),
    ("the cap never applied", "contact", "            c.execute(\"UPDATE msg SET exp = min(exp, ?) WHERE k = ?\", [ts, key])", "            pass", {"PT8"}),
    ("upstash never capped", "contact", '        self._call("", ["EXPIREAT", key, str(int(ts))])', "        pass", {"PT8"}),
]


@check("PT7 mutation test: each seeded defect is caught by its check")
def pt7(c: Ctx):
    import types
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, n = [], 0
    for name, where, old, new, expect in MUTANTS:
        n += 1
        if where == "js":
            text = c.js
        elif where == "stats_js":
            text = c.stats_js
        else:
            text = c.src[where]
        if old not in text:
            missed.append(f"{name} (anchor gone)")
            continue
        saved = (c.js, c.stats_js, dict(c.src))
        if where == "js":
            c.js = text.replace(old, new, 1)
        elif where == "stats_js":
            c.stats_js = text.replace(old, new, 1)
        else:
            c.src = dict(c.src, **{where: text.replace(old, new, 1)})
        try:
            caught = False
            for k in expect:
                try:
                    ok, _ = by[k](c)
                except Exception:  # noqa: BLE001
                    ok = False
                caught |= not ok
            if not caught:
                missed.append(name)
        finally:
            c.js, c.stats_js, c.src = saved
    # the retention, through the module (PT5)
    import importlib
    CT = importlib.import_module("suptracker.contact")
    n += 1
    keep = CT.RETENTION_DAYS
    CT.RETENTION_DAYS = 365
    try:
        if pt5(c)[0]:
            missed.append("a 12-month retention")
    finally:
        CT.RETENTION_DAYS = keep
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
