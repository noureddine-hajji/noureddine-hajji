"""Sprint « fiabilité et vitesse », PR B, part C (owner, 2026-11-30): warm the live site right after a production deployment.

A new deployment starts with an empty CDN cache and cold functions: the first student to open the search page waits for the
function to start, read the warehouse and build the map layer. Right after Vercel reports a production deployment
(.github/workflows/suptracker-enligne.yml), this script asks the heavy, parameter-less answers the pages load (`WARM`), each
with the two Accept-Encoding headers browsers send (Chrome / Android, Safari / iPhone: the CDN keeps one copy per encoding), twice:
the first fills, the second must come from the CDN (`x-vercel-cache` HIT or STALE). It also asks the page itself and its
versioned assets.

    python scripts/chauffe.py https://<production domain> [--report report.md]

What it proves, and what it does not: the second ask shows the CDN keeps each answer (a broken cache policy turns it red) and
the function instance is warm; Vercel's `x-vercel-id` names the edge region that answered. The GitHub runner reaches Vercel from
the United States: a French edge may still fill at its first visitor. The robot user agent and `DNT: 1` keep it out of the audience
(these routes record no event anyway).
Exit 0 = every answer 200 and served by the CDN on the second ask; 1 otherwise.
"""
from __future__ import annotations

import argparse
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

UA = "SupCompassMonitor/1.0 (+cache warm-up; bot)"
# the heavy, parameter-less answers the pages load first (each a PUBLIC route of cache.py: red team EL1)
WARM = ("/api/meta", "/api/carte", "/api/carte/couche", "/api/carte/couche?partie=details", "/api/carte/absentes",
        "/api/reconnaissance", "/api/journey/vocab", "/api/metiers", "/api/calendrier", "/api/jpo/agenda", "/api/observatoire",
        "/api/communes", "/api/transports", "/api/comprendre", "/api/apres-juin", "/api/frais",
        "/api/metiers-apres", "/api/metiers-apres/codes",
        "/api/interets")                # audit 8, eighth pass: « Je ne sais pas quoi faire » (2-3 s on a cold instance)
ENCODINGS = ("gzip, deflate, br, zstd", "gzip, deflate, br")      # Chrome / Android, Safari / iPhone
SERVED = ("HIT", "STALE", "PRERENDER")
RETRIES, PAUSE = 2, 2.0


def get(base: str, path: str, enc: str, timeout: float = 60) -> tuple[int, dict, bytes, float]:
    """(status, headers, body as received, seconds). The body stays encoded: only its size is reported."""
    req = urllib.request.Request(base + path, headers={"User-Agent": UA, "DNT": "1", "Accept-Encoding": enc})
    t = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read(), time.monotonic() - t
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, b"", time.monotonic() - t


def warm(base: str, fetch=get) -> list[tuple[str, bool, str]]:
    res = []
    st, h, page, _ = fetch(base, "/", "identity")
    html = page.decode("utf-8", "replace") if st == 200 else ""
    # the page's versioned assets (?v= = the live fingerprint): immutable, kept a year
    assets = sorted(set(re.findall(r'"(/static/[\w./-]+\?v=[0-9a-f]+)"', html)))
    for path in ["/", *WARM, *assets]:
        for enc in ENCODINGS:
            st1, h1, _, dt1 = fetch(base, path, enc)
            for _ in range(RETRIES + 1):
                st2, h2, b2, dt2 = fetch(base, path, enc)
                if st2 != 200 or "x-vercel-cache" not in h2 or h2["x-vercel-cache"].upper() in SERVED:
                    break
                time.sleep(PAUSE)
            cc = h2.get("cache-control", "")
            # on Vercel the CDN's own verdict; elsewhere (red team: the app itself) the policy that lets a CDN keep it
            # the page itself is never kept by the CDN (it points to the current fingerprint: cache.py), only asked
            cached = path == "/" or (h2["x-vercel-cache"].upper() in SERVED if "x-vercel-cache" in h2
                                     else ("s-maxage" in cc or "immutable" in cc))
            region = (h2.get("x-vercel-id") or "").split("::")[0] or "—"
            short = "Chrome" if "zstd" in enc else "Safari"
            res.append((f"{path} ({short})", st1 == 200 and st2 == 200 and cached,
                        f"{st1} en {dt1:.1f} s ({h1.get('x-vercel-cache', '—')}), puis {st2} en {dt2:.1f} s "
                        f"({h2.get('x-vercel-cache', '—')}), {len(b2) // 1024} Kio {h2.get('content-encoding', 'brut')}, région {region}"))
    if not assets:
        res.append(("ressources versionnées de la page", False, f"{st} : aucune adresse /static/…?v= trouvée dans la page"))
    return res


def report(res: list[tuple[str, bool, str]], url: str) -> str:
    bad = [x for x in res if not x[1]]
    lines = [f"Préchauffage de {url} après la mise en ligne : {len(bad)} réponse(s) en échec sur {len(res)}.", ""]
    lines += [f"- **ÉCHEC** {n} : {d}" for n, ok, d in bad] + [f"- ok {n} : {d}" for n, ok, d in res if ok]
    if bad:
        lines += ["", "Une réponse qui n'est pas gardée par le cache de Vercel à la deuxième demande coûte du temps à chaque élève. "
                      "Demandez à Claude de regarder la règle de cache de cette adresse (suptracker/cache.py)."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    import vitesse_live as VL  # the same address guard; here and not above: apercu.py reads WARM where that script is not kept
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("url")
    ap.add_argument("--report", default=None)
    a = ap.parse_args(argv)
    base = VL.site_url(a.url)
    if not base:
        print(f"refusé : {a.url!r} n'est pas une adresse https://<domaine>")
        return 2
    try:
        res = warm(base)
    except Exception as e:  # noqa: BLE001
        res = [("site joignable", False, f"{type(e).__name__}: {e}")]
    text = report(res, base)
    if a.report:
        Path(a.report).write_text(text, encoding="utf-8")
    print(text)
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
