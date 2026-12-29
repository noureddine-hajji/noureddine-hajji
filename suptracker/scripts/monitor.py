"""Sprint 10: check the LIVE site (.github/workflows/suptracker-monitor.yml): every 4 hours, and every hour of the vœux
peak (sprint 1, PR 1.3, owner 2026-11-29: from 15 January to 1 April included, `PEAK`).

    python scripts/monitor.py https://<production domain> [--max-seconds 8] [--report report.md]

Exit code 1 (the workflow turns red and GitHub e-mails the owner) when the site is down, slow, serves an
old front-end, or breaks one of its promises: versioned assets immutable, personal answers never cached.
The monitor sends `DNT: 1` and a robot user agent: it is never counted in the audience.
"""
from __future__ import annotations

import argparse
import datetime as dt_
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "SupCompassMonitor/1.0 (+uptime check; bot)"
RETRIES, PAUSE = 2, 2.0
# the vœux peak, (month, day) to (month, day) included, UTC: the official 2027 calendar's list opens on 18 January and the last
# confirmations close on 1 April; the hourly check starts three days before (owner, 2026-11-29)
PEAK = ((1, 15), (4, 1))
# Wave 1 PR C (SC-22): admission-phase peak (late May through mid-July, when Parcoursup admission answers open)
PEAK_JUIN = ((5, 25), (7, 15))
PEAKS = (PEAK, PEAK_JUIN)
# headers added to every request of this site only (scripts/apercu.py: Vercel's protection-bypass header for a preview; empty here)
EXTRA: dict[str, str] = {}


class SameOrigin(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only within the same origin (scheme, host, port); a redirect elsewhere is answered as it came (its 3xx).
    Codex (PR #140): urllib follows redirects to any host with the request's own headers, so a preview redirecting /readyz to
    another host received Vercel's bypass secret. Used whenever EXTRA carries a header."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        a = urllib.parse.urlsplit(req.full_url)
        b = urllib.parse.urlsplit(urllib.parse.urljoin(req.full_url, newurl))
        if (a.scheme, a.netloc.lower()) != (b.scheme, b.netloc.lower()):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


SAME_ORIGIN = urllib.request.build_opener(SameOrigin)
ONLY_SAME_ORIGIN = False        # apercu.py: never follow a preview elsewhere (Vercel's SSO redirect is then read as « protected »)


def in_peak(d: dt_.date) -> bool:
    return any(a <= (d.month, d.day) <= b for a, b in PEAKS)


def _json_obj(body: bytes | None) -> dict | None:
    if not body:
        return None
    try:
        obj = json.loads(body)
        return obj if isinstance(obj, dict) else None
    except (ValueError, TypeError):
        return None


def get(base: str, path: str, timeout: float, body: dict | None = None) -> tuple[int, dict, bytes, float]:
    """A GET, or with `body` a POST of that JSON (how the page asks the list routes since sprint 1, PR 1.2)."""
    headers = {"User-Agent": UA, "DNT": "1", "Accept-Encoding": "identity", **EXTRA}
    data = None
    if body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    req = urllib.request.Request(base.rstrip("/") + path, data=data, headers=headers, method="POST" if body is not None else "GET")
    t = time.monotonic()
    try:
        with (SAME_ORIGIN.open if EXTRA or ONLY_SAME_ORIGIN else urllib.request.urlopen)(req, timeout=timeout) as r:
            body = r.read()
            return r.status, {k.lower(): v for k, v in r.headers.items()}, body, time.monotonic() - t
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read(), time.monotonic() - t


def positioned(body: bytes | None) -> int:
    """Plan step 7 (SC-22): how many formations « Mon parcours » positions. A 200 with an empty list, or formations without a code
    or a name, is a broken warehouse, not a healthy site: 0."""
    rows = (_json_obj(body) or {}).get("formations")
    if not isinstance(rows, list) or not rows:
        return 0
    return len(rows) if all(isinstance(r, dict) and r.get("cod_aff_form") and r.get("etablissement") for r in rows) else 0


def listed(body: bytes | None, cod) -> bool:
    """Mes vœux answers with the vœu it was asked about."""
    rows = (_json_obj(body) or {}).get("voeux")
    return isinstance(rows, list) and any(isinstance(r, dict) and str(r.get("cod_aff_form")) == str(cod) for r in rows)


# read of the last two days or of a service beside the site: they say nothing of the version just put online
VECU = ("speed lived by visitors", "statistics and contact store", "errors met by visitors", "new server error")


def checks(base: str, max_s: float, fetch=get, expected_commit: str | None = None) -> list[tuple[str, bool, str]]:
    out = []

    def add(name, ok, detail):
        out.append((name, bool(ok), detail))

    st, h, body, dt = fetch(base, "/readyz", 30)
    add("readyz", st == 200 and dt < max_s * 3, f"{st} in {dt:.1f}s")
    st, h, body, dt = fetch(base, "/api/version", 30)
    ver = _json_obj(body) if st == 200 else None
    ver_assets = (ver or {}).get("assets")
    ver_commit = (ver or {}).get("commit")
    # /api/version publishes the first seven hex digits, CI generally supplies all forty.
    commit_ok = expected_commit is None or (
        isinstance(ver_commit, str) and re.fullmatch(r"[a-fA-F0-9]{7}", ver_commit) is not None
        and re.fullmatch(r"[a-fA-F0-9]{7,40}", expected_commit) is not None
        and expected_commit.lower().startswith(ver_commit.lower())
    )
    add("version", st == 200 and ver is not None and isinstance(ver_assets, str) and bool(ver_assets) and commit_ok and "no-store" in h.get("cache-control", ""),
        f"{st}, commit {ver_commit}, assets {ver_assets}, cache {h.get('cache-control')}"
        + ("" if commit_ok else f" (expected {expected_commit})"))
    st, h, page, dt = fetch(base, "/", 30)
    v = re.search(rb'/static/app\.js\?v=([0-9a-f]+)', page or b"")
    add("page points to the live assets", st == 200 and v and v.group(1).decode() == ver_assets,
        f"{st}, page v={v.group(1).decode() if v else None}")
    if v:
        st, h, _, dt = fetch(base, f"/static/app.js?v={v.group(1).decode()}", 30)
        add("versioned app.js immutable", st == 200 and "immutable" in h.get("cache-control", ""), f"{st}, {h.get('cache-control')}")
    st, h, body, dt = fetch(base, "/api/search?q=licence%20droit", 30)
    s_obj = _json_obj(body) if st == 200 else None
    res = (s_obj.get("results") or []) if s_obj and isinstance(s_obj.get("results"), list) else []
    cod = res[0].get("cod_aff_form") if res and isinstance(res[0], dict) else None
    valid_cod = isinstance(cod, (str, int)) and str(cod).isascii() and str(cod).isdigit()
    add("search", st == 200 and valid_cod and dt < max_s, f"{st}, {len(res)} results in {dt:.1f}s")
    if valid_cod:
        # Vercel's CDN consumes s-maxage and strips it from what the client sees (Codex review): ask twice and read its
        # client-visible verdict (x-vercel-cache: HIT / STALE on the second answer); off Vercel, read Cache-Control.
        # right after a deployment the CDN may still be filling: up to RETRIES more asks, PAUSE seconds apart; an answer
        # that is never served from the cache stays red (sprint 12, first live run after PR #28)
        fetch(base, f"/api/formation/{cod}", 30)
        for attempt in range(RETRIES + 1):
            st, h, body, dt = fetch(base, f"/api/formation/{cod}", 30)
            shared = h.get("x-vercel-cache", "").upper() in ("HIT", "STALE") if "x-vercel-cache" in h else "s-maxage" in h.get("cache-control", "")
            if shared or st != 200 or attempt == RETRIES:
                break
            time.sleep(PAUSE)
        f_obj = _json_obj(body) if st == 200 else None
        add("formation page (shared-cached)", st == 200 and f_obj is not None and isinstance(f_obj.get("record"), dict) and str(f_obj["record"].get("cod_aff_form")) == str(cod) and dt < max_s and shared,
            f"{st} in {dt:.1f}s, x-vercel-cache {h.get('x-vercel-cache')}, {h.get('cache-control')}")
        fetch(base, f"/api/voeux?serie=bt&ids={cod}", 30)
        st, h, body, dt = fetch(base, f"/api/voeux?serie=bt&ids={cod}", 30)
        add("Mes vœux never shared-cached", st == 200 and h.get("cache-control") == "no-store"
            and h.get("x-vercel-cache", "").upper() not in ("HIT", "STALE"), f"{st}, {h.get('cache-control')}, x-vercel-cache {h.get('x-vercel-cache')}")
        # the page's own way since PR 1.2: the list in the body of a POST, the same answer, never cached
        st2, h2, body2, dt2 = fetch(base, "/api/voeux", 30, body={"params": f"serie=bt&ids={cod}"})
        add("Mes vœux asked in the body (POST)", st2 == 200 and listed(body2, cod) and body2 == body and h2.get("cache-control") == "no-store" and dt2 < max_s,
            f"{st2} in {dt2:.1f}s, lists the vœu {listed(body2, cod)}, same answer as the GET {body2 == body}, {h2.get('cache-control')}")
    st, h, body, dt = fetch(base, "/api/journey/stage2?spe1=MATHS&spe2=SES&mention=ab&type=licence%20sciences%20juridiques", 60)
    n = positioned(body) if st == 200 else 0
    add("Mon parcours positioning", st == 200 and n > 0 and dt < max_s * 2, f"{st}, {n} formations in {dt:.1f}s")
    # the search page's whole layer (the heaviest answer a student's phone asks): served, in time, with its ETag
    st, h, body, dt = fetch(base, "/api/carte/couche?partie=base", 60)
    add("search page layer", st == 200 and len(body or b"") > 1000 and dt < max_s * 2 and bool(h.get("etag")),
        f"{st}, {len(body or b'') // 1024} KiB in {dt:.1f}s, ETag {bool(h.get('etag'))}")
    # sprint « fiabilité et vitesse », PR B: the speed REAL visitors lived these two days, against the seven days before (verdicts
    # from the page's own measures, /api/sante/vitesse): a page that got slower for students turns the check red
    st, h, body, dt = fetch(base, "/api/sante/vitesse", 30)
    v = _json_obj(body) if st == 200 else None
    worse = []
    devices = (v or {}).get("appareils", {})
    # audit 10, PR 13: « store off » by choice is green, a store that does not answer is not: visits and contact messages are lost meanwhile
    perdu = v is not None and v.get("magasin") == "injoignable"
    err = [k for k, x in ((v or {}).get("erreurs") or {}).items() if x is True] if isinstance((v or {}).get("erreurs"), dict) else []
    valid_vitesse = v is not None and (v.get("mesure") is False or
                                      (v.get("mesure") is True and isinstance(v.get("degrade"), bool)))
    if not isinstance(devices, dict):
        valid_vitesse = False
    else:
        for dev, row in devices.items():
            if not isinstance(row, dict):
                valid_vitesse = False
                continue
            for metric, x in row.items():
                if not isinstance(x, dict) or not isinstance(x.get("degrade"), bool):
                    valid_vitesse = False
                elif x["degrade"]:
                    worse.append(f"{dev} {metric} {x.get('reference')} → {x.get('recent')}")
    add("speed lived by visitors", st == 200 and valid_vitesse and not v.get("degrade") and not worse,
        f"{st}, " + ("invalid JSON payload" if not valid_vitesse else "no measure (audience store off)" if v.get("mesure") is False else f"degraded {worse}" if v.get("degrade") or worse else "not degraded"))
    add("statistics and contact store", not perdu, "the store (Upstash) does not answer: visits not counted, contact form closed" if perdu else "answers, or off by choice")
    add("errors met by visitors", not err, f"three times the week before, or many visitors turned away (occupe): {', '.join(err)}" if err else "not more than the week before")
    neuves = (v or {}).get("nouvelles") or []
    neuves = [re.sub(r"[^A-Za-z0-9_.,/{} -]", "", str(x))[:120] for x in neuves[:5]] if isinstance(neuves, list) else ["unreadable list"]
    add("new server error", not neuves, "Erreur nouvelle du serveur : " + " ; ".join(f"`{x}`" for x in neuves) if neuves else "none")
    return out


def report(res: list[tuple[str, bool, str]], url: str, when: dt_.datetime) -> str:
    """The issue's text (French, for the owner): every check, the failed ones first, and what to do."""
    bad = [x for x in res if not x[1]]
    lines = [f"Contrôle du site {url} le {when:%d/%m/%Y à %H:%M} UTC : {len(bad)} contrôle(s) en échec sur {len(res)}.", ""]
    lines += [f"- **ÉCHEC** {n} : {d}" for n, ok, d in bad] + [f"- ok {n} : {d}" for n, ok, d in res if ok]
    lines += ["", "Que faire : suivre la procédure « Incident pendant le pic » (suptracker/docs/incident.md), étape 1."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--max-seconds", type=float, default=8.0)
    ap.add_argument("--report", default=None, help="write the issue's text here (French)")
    ap.add_argument("--expected-commit", default=None, help="fail if /api/version commit differs")
    ap.add_argument("--deploiement", action="store_true",
                    help="right after a deployment: without the speed visitors lived these two days, which says nothing of it")
    a = ap.parse_args(argv)
    try:
        res = checks(a.url, a.max_seconds, expected_commit=a.expected_commit)
    except Exception as e:  # noqa: BLE001 - an unreachable site is a failure, reported plainly
        res = [("site reachable", False, f"{type(e).__name__}: {e}")]
    if a.deploiement:
        res = [x for x in res if x[0] not in VECU]
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.write(report(res, a.url, dt_.datetime.now(dt_.timezone.utc)))
    for name, ok, detail in res:
        print(("PASS " if ok else "FAIL ") + name + " - " + detail)
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
