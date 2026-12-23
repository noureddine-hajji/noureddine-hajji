"""Red team of what the student sees when something fails (plan of 2026-12-22, step 5).

PN1 the page's own network code, run in Node on simulated failures: no English sentence, a slow answer that is coming in is waited for
PN2 wiring: every page that could not be read offers « Réessayer »; an unread zone is never drawn « Autre ou non situé »; pasted addresses
PN3 --real: the pages in a browser while the server fails, then answers again
PN4 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402

JS = (ROOT / "suptracker" / "static" / "app.js").read_text(encoding="utf-8")
ENGLISH = re.compile(r"failed to fetch|bad gateway|internal server|not found|unexpected token|abort|networkerror|load failed", re.I)


def block(js: str) -> str:
    """The network code of the page, as written: from apiErrorText's list to api()."""
    a = js.index("const API_EN = ")
    b = js.index("// audit 8, eighth pass (speed): Mes vœux's three slow answers")
    return js[a:b]


PROG = r"""
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const res = (status, body, wait = 0) => ({ ok: status < 400, status, statusText: "Bad Gateway", json: async () => { await sleep(wait); if (typeof body === "string") throw new SyntaxError("Unexpected token <"); return body; } });
const abortable = (sig, ms, val) => new Promise((ok, ko) => { const t = setTimeout(() => ok(val), ms); sig.addEventListener("abort", () => { clearTimeout(t); const e = new Error("signal is aborted"); e.name = "AbortError"; ko(e); }); });
const busy = (s) => ({ ...res(503, { detail: "Le site est très demandé en ce moment. Réessayez dans quelques secondes." }), headers: { get: (h) => (h === "Retry-After" ? String(s) : null) } });
const CASES = {
  occupe: null, occupe_longtemps: null, occupe_trop_long: null,
  coupure: () => Promise.reject(new TypeError("Failed to fetch")),
  passerelle: async () => res(502, "<html>"),
  page_html: async () => res(200, "<html>"),
  erreur: async () => res(500, { detail: "Internal Server Error" }),
  liste: async () => res(422, { detail: [{ loc: ["query"], msg: "field required" }] }),
  phrase: async () => res(404, { detail: "Formation absente de cette campagne." }),
  muet: (sig) => abortable(sig, 5000, res(200, {})),
  lent: (sig) => Promise.resolve({ ...res(200, {}), json: () => abortable(sig, 250, { ok: 1 }) }),
  corps_muet: (sig) => Promise.resolve({ ...res(200, {}), json: () => abortable(sig, 5000, { ok: 1 }) }),
};
(async () => {
  const out = {};
  for (const [k, f] of Object.entries(CASES)) {
    globalThis.fetch = (p, o) => f(o && o.signal);
    if (k === "occupe") { let n = 0; globalThis.fetch = async () => (n++ ? res(200, { n }) : busy(5)); }
    if (k === "occupe_longtemps") { let n = 0; globalThis.fetch = async () => { n++; out.essais = { error: "la connexion", n }; return busy(5); }; }
    if (k === "occupe_trop_long") { let n = 0; globalThis.fetch = async () => (n++ ? res(200, { n }) : busy(600)); }
    try { out[k] = { value: await api("/api/x") }; } catch (e) { out[k] = { error: e.message, status: e.status || null }; }
  }
  process.stdout.write(JSON.stringify(out));
})();
"""


def pn1(js: str) -> list:
    code = block(js)
    # the page's two limits, shortened for the test: 100 ms to start answering, 600 ms for the body
    code, n = re.subn(r"const API_WAIT_MS = 15000, API_BODY_MS = 60000;", "const API_WAIT_MS = 100, API_BODY_MS = 600;", code)
    if n != 1:
        return ["the two limits (15 s to start answering, 60 s for the answer) are not the page's"]
    code, n = re.subn(r"s \* 1000 \+ Math\.random\(\) \* API_RETRY_JITTER_MS", "s * 10 + Math.random() * 5", code)
    if n != 1 or "const API_RETRY_MAX_S = 10, API_RETRY_JITTER_MS = 2000;" not in code:
        return ["a busy server: the wait it asked for, spread over 2 s, is not the page's"]
    r = nodefile.run(["node", "-e", code + PROG], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return [r.stderr[-300:]]
    o, bad = json.loads(r.stdout), []
    for k, v in o.items():
        if k == "occupe":
            if v.get("value") != {"n": 2}:
                bad.append(("a busy server is not asked once more", v))
        elif k == "essais":
            if v["n"] != 2:
                bad.append(("a busy server is asked", v["n"], "times, not 2"))
        elif k == "lent":
            if v.get("value") != {"ok": 1}:
                bad.append(("an answer still coming in is cut", v))
        elif not v.get("error") or ENGLISH.search(v["error"]) or "[object" in v["error"]:
            bad.append((k, v))
    want = {"occupe_longtemps": "très demandé", "occupe_trop_long": "très demandé", "coupure": "connexion a échoué", "passerelle": "momentanément indisponible", "page_html": "momentanément indisponible", "erreur": "momentanément indisponible",
            "phrase": "Formation absente de cette campagne.", "muet": "trop de temps", "corps_muet": "trop de temps", "liste": "n'a pas pu être chargée"}
    bad += [(k, "says", o[k].get("error")) for k, w in want.items() if w not in (o[k].get("error") or "")]
    if o["phrase"].get("status") != 404:
        bad.append("the error loses its status")
    return bad


def pn2(js: str) -> list:
    bad = []
    raw = [ln.strip()[:90] for ln in js.splitlines() if '<div class="warn">${esc(e.message)}' in ln and "err-retry" not in ln
           and 'insertAdjacentHTML("afterbegin"' not in ln]                       # an in-place refresh keeps the page it had
    if raw:
        bad.append(("a failed page without « Réessayer »", raw[:3]))
    if js.count("errBox(e)") < 6:
        bad.append(("pages with the failure block", js.count("errBox(e)")))
    if "statusText" in block(js):
        bad.append("the host's English status is read")
    if '[data-err-retry]"); if (b) (META ? route() : boot());' not in js:
        bad.append("the button does not read the page again")
    for want, why in (("if (ok && (!zs.length || zs.some((z) => !z))) { zonesKo = true; return false; }", "zones that failed are taken as read"),
                      ("const Fz = () => (zonesKo ? { ...F, zones: [] } : F);", "a kept zone filter empties the list when the zones fail"),
                      ("carteFilter(shown(), Fz(), undefined, kw)", "the list does not suspend the zone filter"),
                      ("carteFacets(base, Fz(), kw, facetOpts)", "the other filters count 0 while the zones are down (Codex, PR #297)"),
                      ("const zones = ok && !zonesKo ? dd(", "the zone menu counts every formation « Autre ou non situé »"),
                      ("title: zonesKo ? f.etablissement :", "the map's marks say « Autre ou non situé »"),
                      ("Vos zones n'ont pas pu être chargées.", "the failure is not said"),
                      ("history.replaceState(history.state, \"\", words ?", "a pasted « ?q= » address is not repaired")):
        if want not in js:
            bad.append(why)
    if re.search(r"(?:carteNoGrid|carteHiddenPaid)\((?:base|shown\(\)[^;]*?), F, kw\)", js):
        bad.append("a count beside the list keeps the zone filter while the zones are down")
    return bad


BROWSER = r"""
const { chromium, devices } = require('playwright');
const [base, cod] = [process.argv[1], process.argv[2]];
(async () => {
  const b = await chromium.launch(); const out = {}, errs = [];
  const prof = { statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'ab' };
  const open = async (store = {}) => { const ctx = await b.newContext({ ...devices['Pixel 5'] });
    await ctx.addInitScript((s) => { for (const [k, v] of Object.entries(s)) if (localStorage.getItem(k) === null) localStorage.setItem(k, JSON.stringify(v)); }, { profile: prof, voeux: [cod], ...store });
    const p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(e.message)); return p; };
  const txt = (p) => p.evaluate(() => document.querySelector('#view').innerText);
  const until = async (p, f, ms = 45000) => { try { await p.waitForFunction(f, null, { timeout: ms }); return true; } catch (_) { return false; } };
  await Promise.all([
    (async () => { // Mes vœux and the one-page list: cut, then back
      for (const [k, u] of [['voeux', '#/voeux'], ['unepage', '#/une-page']]) {
        const p = await open(); await p.route('**/api/voeux', (r) => r.abort());
        await p.goto(base + '/' + u); const said = await until(p, () => !!document.querySelector('#view [data-err-retry]')); const t = await txt(p);
        await p.unroute('**/api/voeux'); if (said) await p.click('#view [data-err-retry]');
        out[k] = { said, t: t.slice(0, 900), back: await until(p, () => !document.querySelector('#view [data-err-retry]') && !!document.querySelector('#view a[href^="#/f/"]')) };
        await p.context().close(); } })(),
    (async () => { // the search: zones refused, a zone filter kept
      const p = await open({ carteFiltres2: { zones: ['cible'] } }); await p.route('**/api/carte/zones*', (r) => r.fulfill({ status: 502, contentType: 'text/html', body: '<html>Bad Gateway</html>' }));
      await p.goto(base + '/#/carte'); const said = await until(p, () => !!document.querySelector('.cs-zones-ko')); const t = await txt(p);
      const cards = await p.locator('.carte-list [role=listitem], .carte-list article, .carte-list .rc').count(), autre = /Autre ou non situé/.test(t);
      const h = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
      const menu = await p.evaluate(async () => { const f = document.getElementById('dd-fold'); if (f && !f.open) f.querySelector('summary').click(); await new Promise((r) => setTimeout(r, 800));
        const n = [...document.querySelectorAll('#cfilters input[data-g="statut"]')].map((x) => Number((x.closest('label').querySelector('.muted') || {}).textContent.replace(/\D/g, '')));
        return { max: Math.max(0, ...n), zones: document.querySelectorAll('#cfilters input[data-g="zones"]').length }; });
      await p.unroute('**/api/carte/zones*'); if (said) await p.click('.cs-zones-ko [data-err-retry]');
      out.zones = { said, cards, autre, h, menu, back: await until(p, () => !document.querySelector('.cs-zones-ko') && /Vœu de sécurité|Cible|Ambitieux/i.test((document.querySelector('#carte-legend') || {}).innerText || '')) };
      await p.context().close(); })(),
    (async () => { // pasted addresses
      const p = await open(); await p.goto(base + '/#/carte?q=droit'); const ok = await until(p, () => !!document.querySelector('#carte-count') && document.querySelector('#carte-count').innerText.length > 5);
      out.colle = { ok, q: await p.evaluate(() => { const i = document.querySelector('#cs-q, .carte-head input[type=search], input[type=search]'); return i && i.value; }), hash: await p.evaluate(() => location.hash) };
      await p.goto(base + '/#/voeux'); await p.goto(base + '/#/carte?utm_source=x'); out.suivi = await until(p, () => !!document.querySelector('#carte-count') && document.querySelector('#carte-count').innerText.length > 5);
      await p.context().close(); })(),
  ]);
  process.stdout.write(JSON.stringify({ out, errs })); await b.close();
})();
"""


def pn3(port: int | None = None) -> tuple[bool, str]:
    node = shutil.which("node")
    if not node or nodefile.run([node, "-e", "require('playwright')"], capture_output=True).returncode:
        return True, "skipped (node or playwright not installed)"
    import duckdb
    from suptracker import config
    with duckdb.connect(str(config.DB_PATH), read_only=True) as con:
        cod = con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
            AND taux_acces_ens BETWEEN 40 AND 70 ORDER BY cod_aff_form LIMIT 1""").fetchone()[0]
    srv = None
    if port is None:
        s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
        srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT,
                               env={**os.environ, "SUPTRACKER_ANALYTICS_DIR": tempfile.mkdtemp()}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(8)
    try:
        r = nodefile.run([node, "-e", BROWSER, f"http://127.0.0.1:{port}", str(cod)], capture_output=True, text=True, timeout=400, cwd=str(ROOT))
    finally:
        if srv:
            srv.terminate()
    if r.returncode:
        return False, r.stderr[-500:]
    d = json.loads(r.stdout); o, bad = d["out"], []
    for k in ("voeux", "unepage"):
        if not o[k]["said"] or not o[k]["back"] or ENGLISH.search(o[k]["t"]):
            bad.append((k, o[k]))
    z = o["zones"]
    if not z["said"] or not z["cards"] or z["autre"] or z["h"] or not z["back"] or not z["menu"]["max"] or z["menu"]["zones"]:
        bad.append(("zones", z))
    if not o["colle"]["ok"] or o["colle"]["q"] != "droit" or not o["suivi"]:
        bad.append(("a pasted address", o["colle"], o["suivi"]))
    if d["errs"]:
        bad.append(("JS errors", d["errs"][:3]))
    return not bad, f"4 failures, then the server back; {len(bad)} problems {bad[:3]}"


MUTANTS = [
    ("PN1", "a busy server given up on at once", "    if (!s) return r;\n", "    return r;\n"),
    ("PN1", "a wait of ten minutes accepted", "s > 0 && s <= API_RETRY_MAX_S ? s : 0", "s > 0 ? s : 0"),
    ("PN1", "a class comes back in the same second", "s * 1000 + Math.random() * API_RETRY_JITTER_MS", "s * 1000"),
    ("PN1", "the network's English sentence", 'e.name === "TypeError" ? new Error(API_NET_ERR) :', 'false ? null :'),
    ("PN1", "an HTML answer's parse error", 'e.name === "SyntaxError" ? new Error(API_DOWN_ERR) : e', "false ? null : e"),
    ("PN1", "the framework's English sentence", "detail && !API_EN.test(detail)", "detail"),
    ("PN2", "the host's status text", 'let msg = "";', "let msg = r.statusText;"),
    ("PN1", "one limit for the whole answer", "    clear();\n    if (!r) return r;\n    if (ctrl) timer = setTimeout(() => ctrl.abort(), API_BODY_MS);", "    if (!r) return r;"),
    ("PN1", "no limit on the body", "if (ctrl) timer = setTimeout(() => ctrl.abort(), API_BODY_MS);", ""),
    ("PN1", "no limit at all", "ctrl ? setTimeout(() => ctrl.abort(), API_WAIT_MS) : null", "null"),
    ("PN1", "the status lost", "e.status = r.status;", ""),
    ("PN2", "a page without its button", "`${head}${errBox(e)}`", '`${head}<div class="warn">${esc(e.message)}</div>`'),
    ("PN2", "a dead button", "if (b) (META ? route() : boot());", "if (b) return;"),
    ("PN2", "failed zones read as « Autre »", "{ zonesKo = true; return false; }", "{ zonesKo = true; }"),
    ("PN2", "the kept filter empties the list", "zonesKo ? { ...F, zones: [] } : F", "F"),
    ("PN2", "the other filters count 0", "carteFacets(base, Fz(), kw, facetOpts)", "carteFacets(base, F, kw, facetOpts)"),
    ("PN2", "the hidden private schools counted with the filter", "carteHiddenPaid(shown(), Fz(), kw)", "carteHiddenPaid(shown(), F, kw)"),
    ("PN2", "the zone menu counts « Autre »", "ok && !zonesKo ? dd(", "ok ? dd("),
    ("PN2", "the pasted address back", 'words ? `#/s/${encodeURIComponent(words)}` : bare', "location.hash"),
]


def pn4() -> tuple[bool, str]:
    fns, missed = {"PN1": pn1, "PN2": pn2}, []
    for target, name, a, b in MUTANTS:
        if a not in JS:
            missed.append(f"{name} (anchor missing)")
            continue
        try:
            caught = bool(fns[target](JS.replace(a, b, 1)))
        except Exception:  # noqa: BLE001
            caught = True
        if not caught:
            missed.append(name)
    return not missed, f"{len(MUTANTS)} tried, missed {missed}"


def run(real: bool = False, port: int | None = None) -> list[dict]:
    out = []
    for name, fn in (("PN1 network code: French, and a slow answer is waited for", lambda: (lambda b: (not b, str(b[:4])))(pn1(JS))),
                     ("PN2 wiring: retry, zones, pasted addresses", lambda: (lambda b: (not b, str(b[:4])))(pn2(JS))),
                     ("PN3 browser: failures then the server back", (lambda: pn3(port)) if real else (lambda: (True, "skipped (--real)"))),
                     ("PN4 mutants", pn4)):
        t = time.time()
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--real", action="store_true"); ap.add_argument("--port", type=int)
    a = ap.parse_args()
    res = run(a.real, a.port)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"], f"({r['s']} s)")
    sys.exit(0 if all(r["ok"] for r in res) else 1)
