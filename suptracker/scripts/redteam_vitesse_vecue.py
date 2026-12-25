"""Red team, the speed real visitors live (sprint « fiabilité et vitesse », PR B, owner 2026-11-30).

    python scripts/redteam_vitesse_vecue.py [--db data/suptracker.duckdb] [--real] [--browser]

The page measures each load with the browser's own Core Web Vitals (LCP, INP, CLS, TTFB), cuts them into BANDS at fixed
limits (`analytics.VITALS`, page twin `VITALS` + `vitalBand`) and sends one beacon `vitesse` when the page is hidden, with the
landing route and the device class: never a time, a formation or anything typed. The dashboard reads the bands (share « bon »,
the band of the 75th percentile, verdict bon / moyen / lent per Google's limits); `/api/sante/vitesse` gives only verdicts of the
last two days against the seven before, and the monitor turns red on a degradation.

  VV1 closed validation: every valid beacon kept as sent; extra keys, unknown routes or devices, bands out of range, floats,
      booleans, strings, a formation code, all-empty: rejected
  VV2 twins: the page's limits = analytics.VITALS; the page's vitalBand = an independent band function at every limit, just
      above it, 0, negatives, NaN, Infinity (Node)
  VV3 counting and reading through the real store: loads counted per device / metric / band and per landing page (LCP);
      the share « bon », the 75th-percentile band and the verdict re-derived independently from the raw loads; under 50 loads
      no reading (and no bands under k = 3); nothing but closed fields in the counters
  VV4 health (/api/sante/vitesse): a worse verdict recently = degrade, the same or too few loads = not; store off or failing =
      « mesure: false », never a 500; the answer carries verdicts only (no count); a cache policy with a 5-minute CDN life
  VV5 the monitor: its check « speed lived by visitors » red on a degradation, green when not degraded or not measured
  VV6 the page's beacon (Node, the page's own code): sent ONCE, only when hidden (or pagehide), never under DNT / GPC, never
      before a route is known; its keys are page, device and the four bands only; observers wrapped (a browser lacking one
      still sends the others)
  VV7 browser (--browser, nightly): a real phone load of the home, the page hidden: exactly one `vitesse` beacon, closed keys,
      bands in range, LCP, TTFB, CLS and the tap measured by Chromium; with Do Not Track, none
  VV8 the dashboard, the privacy page and the wiring: stats.js reads every band label and says « moins de 50 chargements »; the
      privacy page says what is sent (tranches, page d'arrivée, appareil, jamais un temps exact ni la formation); README,
      CLAUDE.md, test file, CI duration, nightly suite
  VV9 mutation test: every seeded bug is caught
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import types
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
STATIC = ROOT / "suptracker" / "static"
CHECKS = []

import nodefile  # noqa: E402

NODE = shutil.which("node")
# written here, independently: Google's « good » / « poor » limits per metric (web.dev/vitals) and the bands' upper limits
OWN_CUTS = {"lcp": (1000, 2500, 4000, 8000), "inp": (100, 200, 500), "cls": (0.05, 0.1, 0.25), "ttfb": (200, 800, 1800, 4000)}
GOOGLE = {"lcp": (2500, 4000), "inp": (200, 500), "cls": (0.1, 0.25), "ttfb": (800, 1800)}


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
        self.an = (ROOT / "suptracker" / "analytics.py").read_text()
        self.js = (STATIC / "app.js").read_text()
        self.stats = (STATIC / "stats.js").read_text()
        self.legal = (ROOT / "suptracker" / "legal.py").read_text()
        self.cache = (ROOT / "suptracker" / "cache.py").read_text()
        self.monitor = (ROOT / "scripts" / "monitor.py").read_text()
        self.readme = (ROOT / "README.md").read_text()
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""

    def A(self):
        """analytics.py as written in this context (a mutant may change it), as a module of the suptracker package."""
        import suptracker  # noqa: F401  the package, for the relative import of config
        m = types.ModuleType("suptracker.analytics_vv")
        m.__file__ = str(ROOT / "suptracker" / "analytics.py")
        m.__package__ = "suptracker"
        sys.modules[m.__name__] = m
        exec(compile(self.an, m.__file__, "exec"), m.__dict__)
        return m

    def M(self):
        m = types.ModuleType("monitor_vv")
        m.__file__ = str(ROOT / "scripts" / "monitor.py")
        exec(compile(self.monitor, m.__file__, "exec"), m.__dict__)
        return m


def own_band(m: str, v) -> int | None:
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v < 0:
        return None
    return 1 + sum(1 for c in OWN_CUTS[m] if v > c)


def own_read(bands: list[int], m: str) -> tuple[float, int, str]:
    """share « bon », band of the 75th percentile (the smallest band b with at least 75 % of loads at b or better), verdict."""
    n = len(bands)
    srt = sorted(bands)
    p75 = srt[math.ceil(0.75 * n) - 1]
    good_cut, poor_cut = GOOGLE[m]
    good_bands = [b for b in range(1, len(OWN_CUTS[m]) + 2) if (OWN_CUTS[m] + (math.inf,))[b - 1] <= good_cut]
    poor_from = 1 + sum(1 for c in OWN_CUTS[m] if c <= poor_cut)
    good = sum(1 for b in bands if b in good_bands) / n
    verdict = "bon" if p75 in good_bands else "lent" if p75 >= poor_from else "moyen"
    return good, p75, verdict


def fresh_store(A):
    A.reset_store(A.SqliteStore(Path(tempfile.mkdtemp(prefix="vv-")) / "c.sqlite"))


HDR = lambda i: {"x-real-ip": f"10.7.{i // 250}.{i % 250 + 1}", "user-agent": "Mozilla/5.0 VV"}  # noqa: E731


# ------------------------------------------------------------------ VV1
@check("VV1 closed validation: valid beacons kept as sent; extra keys, unknown routes, bad bands, codes, all-empty rejected")
def vv1(c: Ctx):
    A = c.A()
    ok_ev = [{"t": "vitesse", "page": "home", "device": "mobile", "lcp": 2, "inp": None, "cls": 1, "ttfb": 3},
             {"t": "vitesse", "page": "fiche", "device": "desktop", "lcp": 5, "inp": 4, "cls": 4, "ttfb": 5},
             {"t": "vitesse", "page": "search", "device": "tablet", "ttfb": 1}]
    kept = []
    for e in ok_ev:
        t, p = A.validate_client_event(e)
        exp = {"page": e["page"], "device": e["device"], **{m: e.get(m) for m in ("lcp", "inp", "cls", "ttfb")}}
        kept.append(t == "vitesse" and p == exp)
    base = {"t": "vitesse", "page": "home", "device": "mobile", "lcp": 2, "inp": 2, "cls": 1, "ttfb": 2}
    hostile = [{**base, "cod": "123"}, {**base, "ms": 1234}, {**base, "net": "4g"}, {**base, "page": "evil"}, {**base, "device": "watch"},
               {**base, "lcp": 0}, {**base, "lcp": 6}, {**base, "inp": 5}, {**base, "cls": 5}, {**base, "ttfb": 6}, {**base, "lcp": 2.5},
               {**base, "lcp": True}, {**base, "lcp": "2"}, {**base, "lcp": -1}, {**base, "lcp": 2300},
               {"t": "vitesse", "page": "home", "device": "mobile"}, {"t": "vitesse", "page": "home", "device": "mobile", "lcp": None},
               {**base, "page": None}, {**base, "q": "licence"}]
    let_in = []
    for e in hostile:
        try:
            A.validate_client_event(e)
            let_in.append({k: v for k, v in e.items() if k not in base or base[k] != v})
        except A.Rejected:
            pass
    return all(kept) and not let_in, f"{sum(kept)}/{len(ok_ev)} valid kept as sent; {len(hostile)} hostile, let in {let_in[:3]}"


# ------------------------------------------------------------------ VV2
def js_fn(js: str, name: str) -> str:
    i = js.find(f"function {name}(")
    return js[i: js.find("\n}\n", i) + 2] if i >= 0 else ""


@check("VV2 twins: the page's limits = analytics.VITALS = the red team's own; vitalBand = an independent band function at every edge")
def vv2(c: Ctx):
    A = c.A()
    m = re.search(r"const VITALS = (\{[^\n]*\});", c.js)
    page = json.loads(re.sub(r"(\w+):", r'"\1":', m.group(1))) if m else {}
    same = {k: tuple(v) for k, v in page.items()} == {k: tuple(v) for k, v in A.VITALS.items()} == OWN_CUTS
    if not NODE:
        return same, f"limits equal {same}; Node absent: band function not run"
    cases = []
    for k, cuts in OWN_CUTS.items():
        for x in cuts:
            cases += [[k, x], [k, x * 1.0001], [k, x * 0.9999]]
        cases += [[k, 0], [k, -1], [k, 1e9], [k, None], [k, "NaN"], [k, "Inf"]]
    prog = (c.js[c.js.find("const VITALS = "): c.js.find("\n", c.js.find("const VITALS = "))] + "\n" + js_fn(c.js, "vitalBand")
            + f"\nconst C = {json.dumps(cases)};\nprocess.stdout.write(JSON.stringify(C.map(([k, v]) => vitalBand(k, v === 'NaN' ? NaN : v === 'Inf' ? Infinity : v))));")
    r = nodefile.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return False, r.stderr[-300:]
    got = json.loads(r.stdout)
    exp = [own_band(k, (math.nan if v == "NaN" else math.inf if v == "Inf" else v)) for k, v in cases]
    exp = [None if (v == "Inf") else e for (k, v), e in zip(cases, exp)]
    bad = [(cs, g, e) for cs, g, e in zip(cases, got, exp) if g != e]
    return same and not bad, f"limits equal {same}; {len(cases)} values banded, mismatches {bad[:3]}"


# ------------------------------------------------------------------ VV3
@check("VV3 counting and reading through the real store: counts, share « bon », p75 band and verdict re-derived; nothing under 50")
def vv3(c: Ctx):
    A = c.A()
    saved = {k: os.environ.get(k) for k in ("UPSTASH_REDIS_REST_URL", "KV_REST_API_URL", "SUPTRACKER_ANALYTICS")}
    for k in ("UPSTASH_REDIS_REST_URL", "KV_REST_API_URL"):
        os.environ.pop(k, None)
    os.environ["SUPTRACKER_ANALYTICS"] = "on"
    bad = []
    try:
        fresh_store(A)
        import random
        rnd = random.Random(7)
        loads = []
        for i in range(260):
            dev = "mobile" if i % 4 else "desktop"
            page = ("home", "fiche", "search")[i % 3]
            e = {"page": page, "device": dev, "lcp": rnd.choice([1, 2, 2, 3, 3, 4, 5]), "inp": rnd.choice([None, 1, 2, 3, 4]),
                 "cls": rnd.choice([1, 1, 2, 3, 4]), "ttfb": rnd.choice([1, 2, 3, 4, 5])}
            loads.append(e)
            r = A.record("vitesse", e, HDR(i))
            if r != "ok":
                bad.append(("not recorded", r))
                break
        A.record("vitesse", {"page": "home", "device": "tablet", "lcp": 2, "inp": None, "cls": None, "ttfb": None}, HDR(999))
        v = A.summarize(7)["vitesse"]
        for dev in ("mobile", "desktop"):
            for m in OWN_CUTS:
                bands = [e[m] for e in loads if e["device"] == dev and e[m] is not None]
                x = v["devices"][dev][m]
                counts = [bands.count(b) for b in range(1, len(OWN_CUTS[m]) + 2)]
                if x["n"] != len(bands):
                    bad.append((dev, m, "n", x["n"], len(bands)))
                elif len(bands) >= 50:
                    g, p75, verdict = own_read(bands, m)
                    if x["bands"] != counts or abs(x["good"] - g) > 1e-9 or x["p75"] != p75 or x["verdict"] != verdict:
                        bad.append((dev, m, x, (g, p75, verdict)))
                elif x["verdict"] != "insuffisant" or x["p75"] is not None:
                    bad.append((dev, m, "read under 50", x))
        t = v["devices"]["tablet"]["lcp"]
        if t["verdict"] != "insuffisant" or t["bands"] is not None or t["good"] is not None:
            bad.append(("one tablet load shown", t))
        if v["loads"] != {"mobile": sum(e["device"] == "mobile" for e in loads), "desktop": sum(e["device"] == "desktop" for e in loads), "tablet": 1}:
            bad.append(("loads", v["loads"]))
        for page in ("home", "fiche", "search"):
            bands = [e["lcp"] for e in loads if e["page"] == page]
            x = v["pages"].get(page)
            if len(bands) >= 50 and (not x or x["p75"] != own_read(bands, "lcp")[1]):
                bad.append(("landing page", page, x))
        if set(v["pages"]) - {"home", "fiche", "search"}:
            bad.append(("pages never loaded", set(v["pages"])))
        # every counter written is one of the closed fields
        day = A._day_keys(A.today())["d"]
        fields = [f for f in A.store().hgetall_many([day])[0] if f.startswith("vit:")]
        rx = re.compile(r"vit:(n:(mobile|tablet|desktop)|(lcp|inp|cls|ttfb):(mobile|tablet|desktop):[1-5]|lcp@(%s):[1-5])$" % "|".join(A.ROUTES))
        stray = [f for f in fields if not rx.fullmatch(f)]
        if stray:
            bad.append(("stray counters", stray[:3]))
    except Exception as e:  # noqa: BLE001
        bad.append(("crash", f"{type(e).__name__}: {e}"))
    finally:
        for k, val in saved.items():
            if val is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = val
        A.reset_store(None)
    return not bad, f"260 loads read; problems {bad[:3]}"


# ------------------------------------------------------------------ VV4
@check("VV4 health: worse recently = degrade, same or too few = not; store off or failing = no reading, never a 500; verdicts only")
def vv4(c: Ctx):
    A = c.A()
    saved = {k: os.environ.get(k) for k in ("UPSTASH_REDIS_REST_URL", "KV_REST_API_URL", "SUPTRACKER_ANALYTICS")}
    for k in ("UPSTASH_REDIS_REST_URL", "KV_REST_API_URL"):
        os.environ.pop(k, None)
    os.environ["SUPTRACKER_ANALYTICS"] = "on"
    bad, end = [], date(2027, 1, 20)

    def scenario(ref_band, recent_band, n_ref=80, n_recent=80, m="lcp"):
        fresh_store(A)
        for day, band, n in ((end - timedelta(days=4), ref_band, n_ref), (end, recent_band, n_recent)):
            k = A._day_keys(day)
            ops = []
            for i in range(n):
                p = {"page": "home", "device": "mobile", "lcp": None, "inp": None, "cls": None, "ttfb": None, m: band}
                ops += A.ops_for("vitesse", p, f"v{i}", day)
            A.store().apply(k["rl"] + ":x", k["d"], [o for o in ops if o[0] == "h"])
        return A.vitals_health(end)

    try:
        worse = scenario(2, 4)
        same = scenario(3, 3)
        better = scenario(4, 2)
        few = scenario(2, 5, n_recent=20)
        inp = scenario(1, 3, m="inp")
        if not worse["degrade"] or not worse["appareils"]["mobile"]["lcp"]["degrade"] or worse["appareils"]["mobile"]["lcp"]["recent"] != "lent":
            bad.append(("worse not seen", worse["appareils"]["mobile"]))
        if same["degrade"] or better["degrade"] or few["degrade"]:
            bad.append(("alarm without cause", same["degrade"], better["degrade"], few["degrade"]))
        if not inp["degrade"]:
            bad.append(("INP worse not seen", inp["appareils"]["mobile"]))

        def ints(o, path=""):
            if isinstance(o, dict):
                return [x for k, v in o.items() for x in ints(v, f"{path}.{k}")]
            return [path] if isinstance(o, int) and not isinstance(o, bool) else []
        counts = [p for p in ints(worse) if not p.startswith(".jours")]
        if counts:
            bad.append(("counts in the public answer", counts[:3]))
        os.environ["SUPTRACKER_ANALYTICS"] = "off"
        if A.vitals_health(end) != {"mesure": False}:
            bad.append("store off still read")
    except Exception as e:  # noqa: BLE001
        bad.append(("crash", f"{type(e).__name__}: {e}"))
    finally:
        for k, val in saved.items():
            if val is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = val
        A.reset_store(None)
    # the route: fails open, its cache policy
    from fastapi.testclient import TestClient

    from suptracker import analytics as RA
    from suptracker import api
    real = RA.vitals_health
    RA.vitals_health = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("store down"))
    try:
        r = TestClient(api.app).get("/api/sante/vitesse")
        down = r.status_code == 200 and r.json() == {"mesure": False, "magasin": "injoignable"}   # audit 10 PR 13: said
    finally:
        RA.vitals_health = real
    pol = re.search(r'\(r"/api/sante/vitesse", "([^"]+)"', c.cache)
    policy = bool(pol) and "s-maxage=300" in pol.group(1) and "no-store" not in pol.group(1)
    if not down:
        bad.append(("store failing: not fail-open", r.status_code))
    if not policy:
        bad.append(("cache policy", pol and pol.group(1)))
    return not bad, f"degradation seen, no false alarm, verdicts only, fail-open, policy; problems {bad[:3]}"


# ------------------------------------------------------------------ VV5
@check("VV5 the monitor: « speed lived by visitors » red on a degradation, green when not degraded or not measured")
def vv5(c: Ctx):
    M = c.M()

    def site(health):
        def fetch(base, path, timeout, body=None):
            if path == "/api/sante/vitesse":
                return 200, {}, json.dumps(health).encode(), 0.01
            return 503, {}, b"", 0.01
        return fetch
    deg = {"mesure": True, "degrade": True, "appareils": {"mobile": {"lcp": {"recent": "lent", "reference": "bon", "degrade": True},
                                                                       "inp": {"recent": "bon", "reference": "bon", "degrade": False}}}}
    calm = {**deg, "degrade": False, "appareils": {"mobile": {"lcp": {"recent": "bon", "reference": "bon", "degrade": False}}}}
    res = {}
    for name, h in (("degraded", deg), ("calm", calm), ("off", {"mesure": False})):
        row = [x for x in M.checks("http://x", 8, fetch=site(h)) if x[0] == "speed lived by visitors"]
        res[name] = row[0] if row else None
    ok = (res["degraded"] and not res["degraded"][1] and "mobile lcp bon → lent" in res["degraded"][2]
          and res["calm"] and res["calm"][1] and res["off"] and res["off"][1])
    return ok, f"{ {k: (v[1], v[2][:60]) if v else None for k, v in res.items()} }"


# ------------------------------------------------------------------ VV6
NODE_BEACON = r"""
const sent = []; const listeners = {}; const obs = {};
globalThis.document = { visibilityState: 'visible', addEventListener: (t, f) => { (listeners[t] = listeners[t] || []).push(f); } };
globalThis.window = { addEventListener: (t, f) => { (listeners[t] = listeners[t] || []).push(f); }, innerWidth: 390 };
globalThis.performance = { getEntriesByType: () => [{ responseStart: 950, activationStart: 0 }] };
// like a browser: an unknown type is IGNORED by observe() (no error), and listed apart in supportedEntryTypes
const TYPES = ['largest-contentful-paint', 'layout-shift', 'event', 'first-input'].filter((t) => !(MISSING_EVENT && t === 'event') && !(NO_LAYOUT && t === 'layout-shift'));
globalThis.PerformanceObserver = class { constructor(cb) { this.cb = cb; } observe(o) { if (TYPES.includes(o.type)) obs[o.type] = this.cb; } };
PerformanceObserver.supportedEntryTypes = TYPES;
let PRIVACY_OFF = PRIVACY;
const track = (t, p) => sent.push([t, p]);
%(code)s
const fire = (type, entries) => obs[type] && obs[type]({ getEntries: () => entries });
const hide = () => { document.visibilityState = 'hidden'; (listeners.visibilitychange || []).forEach((f) => f()); };
// before a route is known: nothing
hide(); const before = sent.length; document.visibilityState = 'visible';
vitals.page = 'home'; vitals.device = 'mobile';
fire('largest-contentful-paint', [{ startTime: 1800, renderTime: 2600 }]);
if (!NO_SHIFT) fire('layout-shift', [{ startTime: 100, value: 0.04, hadRecentInput: false }, { startTime: 600, value: 0.05, hadRecentInput: false },
  { startTime: 700, value: 0.5, hadRecentInput: true }, { startTime: 3000, value: 0.02, hadRecentInput: false }]);
fire('event', [{ interactionId: 0, duration: 900 }, { interactionId: 7, duration: 180 }, { interactionId: 8, duration: 240 }]);
hide(); hide(); (listeners.pagehide || []).forEach((f) => f());
process.stdout.write(JSON.stringify({ before, sent }));
"""


@check("VV6 the page's beacon (Node, the page's own code): once, only when hidden, never under DNT, closed keys, bands only, an unmeasured type empty")
def vv6(c: Ctx):
    if not NODE:
        return True, "skipped (node not installed)"
    i = c.js.find("const VITALS = ")
    j = c.js.find("function trackView(", i)
    code = c.js[i:j]
    if i < 0 or j < 0:
        return False, "the vitals block is gone"

    def run(privacy, missing, still=False, no_layout=False):
        prog = NODE_BEACON.replace("%(code)s", code).replace("PRIVACY;", "true;" if privacy else "false;", 1)
        js_b = lambda x: "true" if x else "false"
        prog = "const MISSING_EVENT = %s;\nconst NO_SHIFT = %s;\nconst NO_LAYOUT = %s;\n" % (js_b(missing), js_b(still), js_b(no_layout)) + prog
        r = nodefile.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise RuntimeError(r.stderr[-300:])
        return json.loads(r.stdout)
    try:
        normal, dnt, partial, still = run(False, False), run(True, False), run(False, True), run(False, False, True)
        safari = run(False, False, True, True)          # observer present, layout-shift not measured (Codex)
    except RuntimeError as e:
        return False, str(e)
    exp = {"page": "home", "device": "mobile", "lcp": 3, "inp": 3, "cls": 2, "ttfb": 3}
    ok_once = normal["before"] == 0 and len(normal["sent"]) == 1 and normal["sent"][0] == ["vitesse", exp]
    ok_dnt = dnt["sent"] == []
    ok_partial = len(partial["sent"]) == 1 and partial["sent"][0][1]["inp"] is None and partial["sent"][0][1]["lcp"] == 3
    ok_still = len(still["sent"]) == 1 and still["sent"][0][1]["cls"] == 1       # measured, nothing moved: the best band
    ok_safari = len(safari["sent"]) == 1 and safari["sent"][0][1]["cls"] is None and safari["sent"][0][1]["lcp"] == 3   # never a made-up band 1
    calls = re.findall(r'track\("vitesse",[^\n]*', c.js)
    one_call = calls == ['track("vitesse", p);']
    return ok_once and ok_dnt and ok_partial and ok_still and ok_safari and one_call, (
        f"one beacon with the expected bands {ok_once} ({normal['sent']}); DNT none {ok_dnt}; no event timing still sends {ok_partial}; still page band 1 {ok_still}; unmeasured CLS empty {ok_safari} ({safari['sent']}); "
        f"one call site {one_call}")


# ------------------------------------------------------------------ VV7
BROWSER = r"""
const { chromium, devices } = require('playwright');
const base = process.argv[process.argv.length - 1];
(async () => {
  const b = await chromium.launch(); const out = {};
  for (const [name, dnt] of [['plain', false], ['dnt', true]]) {
    const ctx = await b.newContext({ ...devices['Pixel 5'] });
    if (dnt) await ctx.addInitScript(() => Object.defineProperty(navigator, 'doNotTrack', { get: () => '1' }));
    const beacons = []; const errs = [];
    await ctx.route('**/api/e', async (r) => { try { beacons.push(JSON.parse(r.request().postData() || 'null')); } catch (_) {} await r.fulfill({ status: 204, body: '' }); });
    const p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message));
    await p.goto(base + '/'); await p.waitForSelector('#view h1', { timeout: 60000 }); await p.waitForTimeout(1500);
    await p.mouse.click(10, 300); await p.waitForTimeout(300);
    await p.evaluate(() => { Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' }); document.dispatchEvent(new Event('visibilitychange')); });
    await p.evaluate(() => { document.dispatchEvent(new Event('visibilitychange')); window.dispatchEvent(new Event('pagehide')); });
    await p.waitForTimeout(800);
    out[name] = { vitesse: beacons.filter((x) => x && x.t === 'vitesse'), errs };
    await ctx.close();
  }
  process.stdout.write(JSON.stringify(out)); await b.close();
})();
"""


@check("VV7 browser: a real phone load, page hidden: exactly one vitesse beacon, closed keys, LCP, TTFB, CLS and the tap measured; none with DNT")
def vv7(c: Ctx):
    if not c.browser:
        return True, "skipped (run with --browser)"
    if not NODE or not c.db or subprocess.run([NODE], input="require('playwright')", capture_output=True, text=True).returncode:
        return True, "skipped (node, playwright or the warehouse not installed)"
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=str(ROOT),
                           env={**os.environ, "SUPTRACKER_DB": str(c.db), "SUPTRACKER_ANALYTICS": "off"},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=2)
                break
            except Exception:  # noqa: BLE001
                time.sleep(1)
        r = nodefile.run([NODE, "-e", BROWSER, f"http://127.0.0.1:{port}"], capture_output=True, text=True, timeout=300, cwd=str(ROOT))
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-400:]
    o = json.loads(r.stdout)
    v = o["plain"]["vitesse"]
    keys = {"t", "page", "device", "lcp", "inp", "cls", "ttfb"}
    one = len(v) == 1 and set(v[0]) <= keys and v[0].get("page") == "home" and v[0].get("device") == "mobile"
    bands = one and all(v[0].get(m) is None or (type(v[0][m]) is int and 1 <= v[0][m] <= len(OWN_CUTS[m]) + 1) for m in OWN_CUTS)
    measured = one and all(v[0].get(m) is not None for m in ("lcp", "ttfb", "cls", "inp"))
    ok = one and bands and measured and o["dnt"]["vitesse"] == [] and not o["plain"]["errs"]
    return ok, f"beacons {v}; DNT {o['dnt']['vitesse']}; JS errors {o['plain']['errs'][:2]}"


# ------------------------------------------------------------------ VV8
@check("VV8 dashboard, privacy page and wiring: band labels, « moins de 50 chargements », what is sent said; docs, test, suite")
def vv8(c: Ctx):
    labels = re.search(r"const VITAL_BANDS = (\{.*?\});", c.stats, re.S)
    lab = json.loads(re.sub(r"(\w+):", r'"\1":', labels.group(1))) if labels else {}
    counts = {k: len(v) for k, v in lab.items()} == {k: len(v) + 1 for k, v in OWN_CUTS.items()}
    dash = counts and "moins de 50 chargements" in c.stats and "vitesseCard(d.vitesse, d.vitesse_avant)" in c.stats
    priv = re.sub(r"\s+", " ", c.legal)
    privacy = all(x in priv for x in ("en tranches", "la page d'arrivée", "type d'appareil", "Jamais un temps exact, ni la formation vue"))
    nightly = '"vitesse_vecue": ("VV7",)' in (ROOT / "scripts" / "browser_nightly.py").read_text()
    dur = json.loads((ROOT / "tests" / "durations.json").read_text())
    test = ROOT / "tests" / "test_vitesse_vecue.py"
    need = {"dashboard": dash, "privacy page": privacy, "nightly": nightly, "CI duration": "tests/test_vitesse_vecue.py" in dur,
            "test file": test.exists() and "redteam_vitesse_vecue" in test.read_text(),
            "README": "Vitesse vécue" in c.readme and "/api/sante/vitesse" in c.readme,
            "CLAUDE.md": "redteam_vitesse_vecue" in c.claude and "VITALS" in c.claude}
    bad = [k for k, v in need.items() if not v]
    return not bad, f"missing {bad}"


# ------------------------------------------------------------------ VV9
MUTANTS = [
    ("an", "an extra field accepted", 'if set(e) - {"t", "page", "device", *VITALS}:', 'if set(e) - {"t", "page", "device", "cod", "ms", "net", "q", *VITALS}:', "VV1"),
    ("an", "a boolean band accepted", "type(b) is not int", "not isinstance(b, int)", "VV1"),
    ("an", "an empty beacon accepted", '        if all(out[m] is None for m in VITALS):\n            raise Rejected("vitesse")\n', "", "VV1"),
    ("an", "a band out of range", "1 <= b <= len(cuts) + 1", "1 <= b <= 9", "VV1"),
    ("an", "a limit moved", '"lcp": (1000, 2500, 4000, 8000)', '"lcp": (1000, 3000, 4000, 8000)', "VV2"),
    ("js", "the page's limit moved", "lcp: [1000, 2500, 4000, 8000]", "lcp: [1000, 2500, 4500, 8000]", "VV2"),
    ("js", "a limit itself in the band above", "while (i < cuts.length && v > cuts[i]) i++;", "while (i < cuts.length && v >= cuts[i]) i++;", "VV2"),
    ("an", "p75 read as the median", "if acc >= 0.75 * n:", "if acc >= 0.5 * n:", "VV3"),
    ("an", "read under 50 loads", "VITAL_MIN = 50 ", "VITAL_MIN = 1 ", "VV3"),
    ("an", "« bon » up to band 3", "VITAL_GOOD = 2 ", "VITAL_GOOD = 3 ", "VV3"),
    ("an", "landing page not counted", "            h(f\"vit:lcp@{p['page']}:{p['lcp']}\")\n", "", "VV3"),
    ("an", "an improvement read as a degradation", "VITAL_ORDER.index(a) > VITAL_ORDER.index(b_)", "VITAL_ORDER.index(a) != VITAL_ORDER.index(b_)", "VV4"),
    ("an", "few loads alarm", 'worse = a in VITAL_ORDER and b_ in VITAL_ORDER and', 'worse = a != b_ and', "VV4"),
    ("an", "counts made public", 'row[m] = {"recent": a, "reference": b_, "degrade": worse}', 'row[m] = {"recent": a, "reference": b_, "degrade": worse, "n": len(R)}', "VV4"),
    ("an", "store off still read", '    if not enabled():\n        return {"mesure": False}\n    s = store()\n    _purge_queries_daily(s)\n    end = end or today()\n    recent',
     '    s = store()\n    _purge_queries_daily(s)\n    end = end or today()\n    recent', "VV4"),
    ("cache", "the health answer never cached", '"public, max-age=60, s-maxage=300"', '"no-store"', "VV4"),
    ("mon", "a degradation stays green", 'add("speed lived by visitors", st == 200 and valid_vitesse and not v.get("degrade") and not worse,', 'add("speed lived by visitors", st == 200,', "VV5"),
    ("js", "sent at every hide", "  if (vitals.sent || PRIVACY_OFF || !vitals.page) return;", "  if (PRIVACY_OFF || !vitals.page) return;", "VV6"),
    ("js", "sent under DNT", "  if (vitals.sent || PRIVACY_OFF || !vitals.page) return;", "  if (vitals.sent || !vitals.page) return;", "VV6"),
    ("js", "a raw time sent", "lcp: vitalBand(\"lcp\", vitals.lcp)", "lcp: vitals.lcp", "VV6"),
    ("js", "input-driven shifts counted", "    if (e.hadRecentInput) return;\n", "", "VV6"),
    ("js", "a non-interaction counted", "if (e.interactionId || e.entryType === \"first-input\") vitals.inp", "if (true) vitals.inp", "VV6"),
    ("js", "an unmeasured type read as measured (Codex)", "    if (!known.includes(type)) return false;", "", "VV6"),
    ("js", "a page that never moved has no stability", "  if (shifts && vitals.cls === null) vitals.cls = 0;", "", "VV6"),
    ("stats", "a band label missing", '"4 à 8 s", "plus de 8 s"]', '"plus de 4 s"]', "VV8"),
    ("legal", "the privacy page silent", "Jamais un temps exact, ni la formation vue.", "", "VV8"),
]
ATTR = {"an": "an", "js": "js", "stats": "stats", "legal": "legal", "cache": "cache", "mon": "monitor"}


@check("VV9 mutation test: every seeded bug is caught")
def vv9(c: Ctx):
    caught, missed = 0, []
    for kind, name, old, new, target in MUTANTS:
        src = getattr(c, ATTR[kind])
        if old not in src:
            missed.append(f"{name} (anchor gone)")
            continue
        m = copy.copy(c)
        setattr(m, ATTR[kind], src.replace(old, new, 1))
        fn = next(f for f in CHECKS if f.check_name.startswith(target + " "))
        try:
            ok = fn(m)[0]
        except Exception:  # noqa: BLE001
            ok = False
        caught += not ok
        if ok:
            missed.append(name)
    return not missed, f"{caught}/{len(MUTANTS)} caught; missed {missed}"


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
