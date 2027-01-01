"""Sprint « fiabilité et vitesse », PR A (owner, 2026-11-30): check a Vercel PREVIEW before the merge.

Vercel builds every pull request into its own deployment (« aperçu »). When it is ready, Vercel sends the repository a
`vercel.deployment.success` event; .github/workflows/suptracker-apercu.yml then runs this script ON MAIN'S CODE against that
deployment's address, and posts the verdict as a check « Aperçu Vercel » on the pull request's commit. What only a real
deployment shows is checked here: the bundle builds and boots on Vercel (the 225 MB limit, .vercelignore), the deployed commit is
the pull request's, the live monitor's promises hold (scripts/monitor.py: assets, caches, Mes vœux never cached), no answer the pages
load first (chauffe.WARM) is an error 500 or more, and the key pages open in Chromium on a phone and a wide screen with no JavaScript
error, a title and no horizontal scroll.

    python scripts/apercu.py https://<deployment>.vercel.app [--sha <commit>] [--report report.md] [--no-browser]

The address must be a Vercel deployment (`https://<name>.vercel.app`, nothing else): the event's payload is outside data.
A preview behind Vercel Authentication answers 401: with the secret VERCEL_AUTOMATION_BYPASS_SECRET (environment variable)
the header `x-vercel-protection-bypass` is sent, to THIS deployment's host only, and a redirect to another host is never followed
(monitor.SameOrigin; Codex, PR #140). The browser never receives the secret: Vercel's bypass cookie, asked once here and scoped to
the deployment's host, is all it gets (and every request to another host is aborted). Without the secret the run says so (exit 3,
a neutral check) instead of failing the pull request.
Exit 0 = every check passed, 1 = a check failed, 3 = the preview is protected and no bypass secret is set.
"""
from __future__ import annotations

import argparse
import http.client
import http.cookiejar
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import chauffe  # noqa: E402
import monitor  # noqa: E402
import nodefile  # noqa: E402

HOST_RX = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,98}[a-z0-9])?\.vercel\.app")
BYPASS_ENV = "VERCEL_AUTOMATION_BYPASS_SECRET"
BYPASS_HEADER = "x-vercel-protection-bypass"
PROTECTED = 3
# a preview is a cold deployment: every page gets this long to draw (the phone budgets are the nightly's, red team VT6)
PAGE_TIMEOUT_MS = 60000
WARM_TIMEOUT = 30


def deployment_url(raw: str) -> str | None:
    """`https://<name>.vercel.app` from the event's `url` (Vercel sends it with or without the scheme); None for anything
    else: another host, a user name, a port, a path, a query, a fragment."""
    raw = (raw or "").strip()
    if not raw:
        return None
    if "://" not in raw:
        raw = "https://" + raw
    try:
        u = urllib.parse.urlsplit(raw)
        port = u.port
    except ValueError:
        return None
    if u.scheme != "https" or u.username or u.password or port or u.path not in ("", "/") or u.query or u.fragment:
        return None
    host = (u.hostname or "").lower()
    if not HOST_RX.fullmatch(host) or host != u.netloc.lower():
        return None
    return f"https://{host}"


def bypass_cookies(base: str, secret: str, path: str = "/readyz") -> list[dict]:
    """Vercel's bypass cookie for this deployment (`x-vercel-set-bypass-cookie`), asked with the secret through the same-origin
    opener, as Playwright cookies scoped to the deployment's host: the browser gets the cookie, never the secret."""
    if not secret:
        return []
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(monitor.SameOrigin, urllib.request.HTTPCookieProcessor(jar))
    req = urllib.request.Request(base + path, headers={"User-Agent": monitor.UA, "DNT": "1", BYPASS_HEADER: secret,
                                                             "x-vercel-set-bypass-cookie": "true"})
    try:
        opener.open(req, timeout=60).read()
    except (urllib.error.URLError, OSError):
        pass
    host = urllib.parse.urlsplit(base).hostname
    return [{"name": c.name, "value": c.value, "domain": host, "path": "/", "secure": base.startswith("https://"), "httpOnly": True}
            for c in jar if c.domain.lstrip(".").lower() == host]


def protected(st: int, h: dict, body: bytes) -> bool:
    """Vercel Authentication: a 401 (or a redirect to vercel.com/sso) instead of the site."""
    loc = h.get("location", "")
    return st == 401 or (st in (302, 303, 307, 308) and "vercel.com" in loc)


BROWSER = r"""
const { chromium, devices } = require('playwright');
const base = process.argv[process.argv.length - 3], cod = process.argv[process.argv.length - 2];
const cookies = JSON.parse(process.argv[process.argv.length - 1]);      // Vercel's bypass cookie, this host only (never the secret)
const PROFILE = { statut: 'terminale', serie: 'bg', spe1: 'MATHS', spe2: 'SES', mention: 'b', moyenne: 14.6 };
const PAGES = [
  ['accueil', '/', '#view h1'],
  ['recherche', '/#/carte', '.carte-results .carte-rc'],
  ['mot-clé', '/#/s/' + encodeURIComponent('licence droit'), '#view .result'],
  ['formation', '/#/f/' + cod, '#view .summary'],
  ['mes vœux', '/#/voeux', '#view .sum-grid'],
  ['où je me situe', '/#/parcours', '#view h1'],
  ['mon profil', '/#/profil', '#pf'],
  ['indexable', '/formation/' + cod, '#view h1'],
];
const VERCEL_TOOLBAR = /^Refused to load the script 'https:\/\/vercel\.live\/_next-live\/[^']*' because it violates the following Content Security Policy directive/;
(async () => {
  const b = await chromium.launch(); const out = [];
  for (const [screen, dev] of [['téléphone', devices['Pixel 5']], ['grand écran', { viewport: { width: 1280, height: 900 } }]]) {
    // never counted as a visitor: a robot's name (the server's filter) and doNotTrack (the page then sends nothing)
    const ctx = await b.newContext({ ...dev, userAgent: (dev.userAgent || devices['Desktop Chrome'].userAgent) + ' SupCompassMonitor/1.0 (+preview check; bot)' });
    await ctx.addInitScript(() => Object.defineProperty(navigator, 'doNotTrack', { get: () => '1' }));
    // only the deployment itself is reached: the map tiles and any other host aborted; the bypass cookie is scoped to its host
    if (cookies.length) await ctx.addCookies(cookies);
    await ctx.route('**/*', (r) => (new URL(r.request().url()).origin === base ? r.continue() : r.abort()));
    await ctx.addInitScript(([p, c]) => { if (!localStorage.getItem('profile')) { localStorage.setItem('profile', JSON.stringify(p));
      localStorage.setItem('voeux', JSON.stringify([c])); } }, [PROFILE, cod]);
    const p = await ctx.newPage(); let errs = [];
    p.on('pageerror', (e) => errs.push(e.message));
    // Vercel injects its own toolbar into previews; the site's CSP refuses it, as it should: that one refusal is not the site's
    p.on('console', (m) => { if (m.type() === 'error' && !/openstreetmap|ERR_FAILED|net::ERR_ABORTED/.test(m.text()) && !VERCEL_TOOLBAR.test(m.text())) errs.push('console: ' + m.text()); });
    for (const [name, path, ready] of PAGES) {
      // a fresh document each time: a hash change alone keeps the previous page's elements (they would count as drawn)
      await p.goto('about:blank'); errs = []; const t = Date.now(); let drawn = true;
      try { await p.goto(base + path, { timeout: 60000 }); } catch (e) { errs.push('navigation: ' + e.message.split('\n')[0]); }
      await p.waitForSelector(ready, { timeout: %(timeout)d }).catch(() => { drawn = false; });
      const ms = Date.now() - t;
      await p.waitForTimeout(800);
      const st = await p.evaluate(() => ({ h1: ((document.querySelector('h1') || {}).textContent || '').trim().slice(0, 80),
        hscroll: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1 })).catch(() => ({ h1: '', hscroll: false }));
      out.push({ screen, name, path, drawn, ms, errs: errs.slice(0, 3), ...st });
    }
    await ctx.close();
  }
  process.stdout.write(JSON.stringify(out)); await b.close();
})();
""".replace("%(timeout)d", str(PAGE_TIMEOUT_MS))


def browser_checks(base: str, cod: str, cookies: list[dict]) -> list[tuple[str, bool, str]]:
    node = shutil.which("node")
    if not node:
        return [("navigateur", False, "node n'est pas installé")]
    r = nodefile.run([node, "-e", BROWSER, base, cod, json.dumps(cookies)], capture_output=True, text=True, timeout=900)
    if r.returncode:
        return [("navigateur", False, (r.stderr or r.stdout).strip()[-400:])]
    res = []
    for x in json.loads(r.stdout):
        ok = x["drawn"] and not x["errs"] and bool(x["h1"]) and not x["hscroll"]
        why = [] if x["drawn"] else [f"pas dessinée en {PAGE_TIMEOUT_MS // 1000} s"]
        why += [f"erreurs JavaScript {x['errs']}"] if x["errs"] else []
        why += [] if x["h1"] else ["sans titre h1"]
        why += ["défilement horizontal"] if x["hscroll"] else []
        res.append((f"page {x['name']} ({x['screen']})", ok, f"{x['ms'] / 1000:.1f} s" + (" ; " + " ; ".join(why) if why else "")))
    return res


def warm_check(url: str, fetch) -> tuple[str, bool, str]:
    """The heavy answers the pages load first: an error 500 or more fails. A slow one never does (owner, 30 November 2026): without an
    answer in time it is named, no more."""
    bad, slow = [], []
    for path in chauffe.WARM:
        try:
            st = fetch(url, path, WARM_TIMEOUT)[0]
        except (OSError, http.client.HTTPException) as e:
            if isinstance(getattr(e, "reason", e), TimeoutError):       # urllib wraps a connection that times out in a URLError
                slow.append(path)
            else:                                                       # refused or cut: not a slow answer
                bad.append(f"{type(e).__name__} sur {path}")
            continue
        if st >= 500:
            bad.append(f"erreur {st} sur {path}")
    lents = f" ; sans réponse en {WARM_TIMEOUT} s, ce qui ne bloque pas : {', '.join(slow)}" if slow else ""
    return "réponses préchauffées", not bad, (", ".join(bad) or f"aucune erreur 500 sur {len(chauffe.WARM) - len(slow)} adresses") + lents


def run(url: str, sha: str | None, bypass: str, browser: bool, fetch=None) -> tuple[int, list[tuple[str, bool, str]]]:
    """(exit code, checks). `fetch` = monitor.get's signature (red team: the app itself)."""
    fetch = fetch or monitor.get
    monitor.EXTRA.clear()
    monitor.ONLY_SAME_ORIGIN = True
    if bypass:
        monitor.EXTRA[BYPASS_HEADER] = bypass
    st, h, body, _ = fetch(url, "/readyz", 60)
    if protected(st, h, body):
        return PROTECTED, [("aperçu accessible", False, f"{st} : l'aperçu est protégé par Vercel Authentication"
                                                         + (" et le secret de contournement est refusé" if bypass else ""))]
    res = []
    st, h, body, _ = fetch(url, "/api/version", 30)
    ver = json.loads(body) if st == 200 else {}
    if sha:
        res.append(("commit déployé = commit de la PR", st == 200 and bool(ver.get("commit")) and sha.lower().startswith(str(ver.get("commit")).lower()),
                    f"déployé {ver.get('commit')}, attendu {sha[:7]}"))
    res += [(f"contrôle du site : {n}", ok, d) for n, ok, d in monitor.checks(url, 12.0, fetch=fetch) if n not in monitor.VECU]
    res.append(warm_check(url, fetch))
    if browser:
        st, h, body, _ = fetch(url, "/api/search?q=licence%20droit", 60)
        hits = json.loads(body).get("results", []) if st == 200 else []
        if hits:
            res += browser_checks(url, str(hits[0]["cod_aff_form"]), bypass_cookies(url, bypass))
        else:
            res.append(("navigateur", False, "la recherche « licence droit » ne répond pas : pas de formation à ouvrir"))
    return (0 if all(ok for _, ok, _ in res) else 1), res


def report(code: int, res: list[tuple[str, bool, str]], url: str, sha: str | None) -> str:
    """The check's text (French, for the owner): the failed checks first, and what to do."""
    head = f"Aperçu {url}" + (f" (commit {sha[:7]})" if sha else "")
    if code == PROTECTED:
        return (f"{head} : contrôle impossible, l'aperçu est protégé par Vercel Authentication.\n\n"
                "Pour que GitHub puisse l'ouvrir : Vercel > le projet > Settings > Deployment Protection > « Protection Bypass for "
                "Automation » > Add Secret, copiez la valeur, puis GitHub > Settings > Secrets and variables > Actions > New repository "
                f"secret, nom `{BYPASS_ENV}`, collez la valeur. Le prochain aperçu sera contrôlé.\n")
    bad = [x for x in res if not x[1]]
    lines = [f"{head} : {len(bad)} contrôle(s) en échec sur {len(res)}.", ""]
    lines += [f"- **ÉCHEC** {n} : {d}" for n, ok, d in bad] + [f"- ok {n} : {d}" for n, ok, d in res if ok]
    if bad:
        lines += ["", "Ne fusionnez pas : ce qui casse sur l'aperçu casserait sur le site en ligne. Demandez à Claude de corriger la PR."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("url")
    ap.add_argument("--sha", default=None, help="the pull request's commit the deployment must serve")
    ap.add_argument("--report", default=None)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--local", action="store_true", help="accept http://127.0.0.1:<port> (red team and nightly only)")
    a = ap.parse_args(argv)
    url = deployment_url(a.url)
    if a.local and re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}", a.url):
        url = a.url
    if not url:
        print(f"refusé : {a.url!r} n'est pas une adresse de déploiement Vercel (https://<nom>.vercel.app)")
        return 2
    sha = a.sha if a.sha and re.fullmatch(r"[0-9a-f]{7,40}", a.sha) else None
    try:
        code, res = run(url, sha, os.environ.get(BYPASS_ENV, ""), not a.no_browser)
    except Exception as e:  # noqa: BLE001 - an unreachable preview is a failure, reported plainly
        code, res = 1, [("aperçu joignable", False, f"{type(e).__name__}: {e}")]
    text = report(code, res, url, sha)
    if a.report:
        Path(a.report).write_text(text, encoding="utf-8")
    print(text)
    return code


if __name__ == "__main__":
    sys.exit(main())
