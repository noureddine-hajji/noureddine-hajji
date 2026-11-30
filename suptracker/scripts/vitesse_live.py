"""Sprint « fiabilité et vitesse », PR B, part D (owner, 2026-11-30): the phone speed check against the LIVE site.

Red team VT6 measures a mid-range phone on slow 4G (Pixel 5, CPU x4, 150 ms, 1.6 Mbit/s) against the app served on 127.0.0.1.
This script runs the SAME browser program with the SAME budgets (redteam_vitesse.PHONE_JS / PHONE_BUDGET_MS) against the
production address, so what is measured includes Vercel: its CDN, its compression, a cold function. It runs every day and after
each production deployment (.github/workflows/suptracker-enligne.yml); a budget missed opens the issue « Site lent sur téléphone ».

    python scripts/vitesse_live.py https://<production domain> [--report report.md] [--tries 2]

It is never counted in the audience: a robot user agent (the server's bot filter), `DNT: 1`, navigator.doNotTrack = "1" (the page
then sends no beacon at all) and every /api/e request aborted. A budget missed on the first try is measured once more (a cold
function, a slow runner): only a page slow twice in a row is reported.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import nodefile  # noqa: E402
import redteam_vitesse as RV  # noqa: E402

UA_TAG = "SupCompassMonitor/1.0 (+phone speed check; bot)"
CTX_ANCHOR = "const ctx = await b.newContext({ ...devices['Pixel 5'] });"
# the program's context, made invisible to the audience (robot UA, DNT, no beacon)
CTX_LIVE = ("const ctx = await b.newContext({ ...devices['Pixel 5'], userAgent: devices['Pixel 5'].userAgent + ' " + UA_TAG + "', "
            "extraHTTPHeaders: { DNT: '1' } });\n"
            "    await ctx.addInitScript(() => Object.defineProperty(navigator, 'doNotTrack', { get: () => '1' }));\n"
            "    await ctx.route('**/api/e', (r) => r.abort());")
LABELS = {"list": "liste de recherche", "zones": "zones de la liste", "home": "accueil", "formation": "page formation",
          "keyword": "recherche par mot-clé", "filter": "filtre", "parcours": "Où je me situe", "metiers_results": "recherche de métiers",
          "metier": "page métier"}


def site_url(raw: str) -> str | None:
    """https://<host> only (the repository variable SUPTRACKER_URL): no path, query, user name or port."""
    try:
        u = urllib.parse.urlsplit((raw or "").strip().rstrip("/"))
        port = u.port
    except ValueError:
        return None
    host = (u.hostname or "").lower()
    if u.scheme != "https" or u.username or u.password or port or u.path or u.query or u.fragment \
            or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}", host) or host != u.netloc.lower():
        return None
    return f"https://{host}"


def program(base: str, cod: str, ids: list[str], job: str) -> str:
    js = RV.PHONE_JS
    if CTX_ANCHOR not in js:
        raise RuntimeError("the phone program changed: its context line is gone")
    return (js.replace(CTX_ANCHOR, CTX_LIVE).replace("__BASE__", base).replace("__COD__", cod)
            .replace("__IDS__", json.dumps(ids)).replace("__JOB__", job))


def get_json(base: str, path: str):
    req = urllib.request.Request(base + path, headers={"User-Agent": UA_TAG, "DNT": "1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def inputs(base: str, fetch=get_json) -> tuple[str, list[str], str]:
    """The program's formation, list and job, read from the site itself (what it serves today)."""
    res = fetch(base, "/api/search?q=licence%20droit").get("results", [])
    ids = [str(r["cod_aff_form"]) for r in res[:4]]
    jobs = fetch(base, "/api/metiers")["rows"]
    job = next((r[0] for r in jobs if str(r[1]).lower().startswith("infirmier")), jobs[0][0])
    if not ids:
        raise RuntimeError("the search answered no formation")
    return ids[0], ids, str(job)


def measure(base: str) -> dict:
    node = shutil.which("node")
    if not node:
        return {"errors": ["node n'est pas installé"]}
    cod, ids, job = inputs(base)
    r = nodefile.run([node, "-e", program(base, cod, ids, job)], capture_output=True, text=True, timeout=900)
    out = (r.stdout or "").strip().splitlines()
    return json.loads(out[-1]) if out and out[-1].startswith("{") else {"errors": [(r.stderr or "")[-300:]]}


def verdict(runs: list[dict]) -> list[tuple[str, bool, str]]:
    """Per page: slow only when EVERY try missed its budget (a cold start or a slow runner is measured again)."""
    res = []
    for k, budget in RV.PHONE_BUDGET_MS.items():
        vals = [x.get(k) for x in runs]
        ok = any(v is not None and v <= budget for v in vals)
        shown = ", ".join("—" if v is None else f"{v / 1000:.1f} s" for v in vals)
        res.append((LABELS.get(k, k), ok, f"{shown} (budget {budget / 1000:.1f} s)"))
    errs = [e for x in runs for e in (x.get("errors") or [])]
    if errs:
        res.append(("erreurs JavaScript", False, "; ".join(errs[:3])))
    return res


def report(res: list[tuple[str, bool, str]], url: str, tries: int = 2) -> str:
    bad = [x for x in res if not x[1]]
    lines = [f"Vitesse du site {url} sur un téléphone moyen en 4G lente : {len(bad)} page(s) au-delà du budget sur {len(res)}.", ""]
    lines += [f"- **LENT** {n} : {d}" for n, ok, d in bad] + [f"- ok {n} : {d}" for n, ok, d in res if ok]
    if bad:
        lines += ["", ("Mesuré deux fois de suite" if tries > 1 else "Mesuré une fois") + " (téléphone Pixel 5 simulé, processeur 4 fois "
                      "plus lent, 4G lente), comme le contrôle VT6 sur la PR. Ce n'est pas une panne : demandez à Claude de regarder ce qui a ralenti."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("url")
    ap.add_argument("--report", default=None)
    ap.add_argument("--tries", type=int, default=2)
    ap.add_argument("--local", action="store_true", help="accept http://127.0.0.1:<port> (red team only)")
    a = ap.parse_args(argv)
    base = site_url(a.url)
    if a.local and re.fullmatch(r"http://127\.0\.0\.1:\d{2,5}", a.url):
        base = a.url
    if not base:
        print(f"refusé : {a.url!r} n'est pas une adresse https://<domaine>")
        return 2
    runs = []
    for _ in range(max(1, a.tries)):
        try:
            runs.append(measure(base))
        except Exception as e:  # noqa: BLE001 - an unreachable site is a failure, said plainly
            runs.append({"errors": [f"{type(e).__name__}: {e}"]})
        if all(runs[-1].get(k) is not None and runs[-1][k] <= b for k, b in RV.PHONE_BUDGET_MS.items()) and not runs[-1].get("errors"):
            break
    res = verdict(runs)
    text = report(res, base, len(runs))
    if a.report:
        Path(a.report).write_text(text, encoding="utf-8")
    print(text)
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
