"""Load test before the January-March peak (sprint 3 « Solidité avant le pic », owner 2026-11-21).

Hundreds of virtual visitors at once, each running a real student's visit against ONE server process on the committed
warehouse (a Vercel instance runs one such process; the CDN serves the shared-cached answers before they reach it, so this
measures the worst case: every request reaches the server). Each visitor, after a short random pause:
  home page -> /api/meta -> the search page's layer, both parts (/api/carte/couche) -> a keyword search -> a formation page
  (/api/formation + its indexable page + its Plan B) -> its zones for a profile (/api/journey/stage2) -> Mes vœux (/api/voeux
  and « Compléter ma liste ») -> the comparator -> the motivation-letter page (/api/projet) -> a job page (/api/metier).
Plan step 7 (SC-24): the routes that carry a student's list are asked as the page asks them, by POST with the list in the body
(api.PRIVE_ROUTES); they were asked by GET, a path no browser takes. These posts read, they never write.
Codes, profiles and words are drawn at random (seeded) among the latest campaign's formations, real specialty pairs and
common words. Nothing is sent outside this machine: the server runs here (127.0.0.1), with no analytics store (fail-open).

Prints, per route: requests, errors, median, 95th percentile and slowest time; the throughput; exits 1 on any error (an
answer >= 400, a timeout, a refused connection). The server's own « très demandé, réessayez » (503 with Retry-After, its protection at the
peak) is counted apart (« occupé »): the page asks once more by itself, so does the visitor here; refused twice, it is an error. Usage:
  python scripts/charge.py [--visiteurs 50 | --paliers 10,25,50,100,200] [--pause 15] [--seed 1] [--db data/suptracker.duckdb] [--json out.json]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import socket
import statistics
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
WORDS = ("licence droit", "bts", "infirmier", "informatique", "psychologie", "cpge", "but gea", "commerce", "staps", "médecine",
         "architecture", "langues", "biologie", "économie", "design", "comptabilité", "mathématiques", "histoire")
PAIRS = (("MATHS", "PC"), ("MATHS", "SES"), ("SES", "HGGSP"), ("SVT", "PC"), ("MATHS", "NSI"), ("HLP", "LLCER"), ("SVT", "SES"))
MENTIONS = ("sansmention", "ab", "b", "tb")
# where a student opens another page or types: with --pause, the visitor reads before these requests
LECTURE = frozenset(("/api/search/codes", "/api/formation/{cod}", "/api/journey/stage2", "/api/voeux", "/api/compare", "/api/projet/{cod}", "/api/metier/{id}"))


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def sample(db: Path, n: int, seed: int) -> dict:
    import duckdb
    con = duckdb.connect(str(db), read_only=True)
    try:
        latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        rows = con.execute("""SELECT fy.cod_aff_form, r.spe_type_key FROM core.formation_year fy
            JOIN core.taxonomy_link t USING (session, cod_aff_form) JOIN core.taxonomy_rule r USING (rule_id)
            WHERE fy.session = ? ORDER BY fy.cod_aff_form""", [latest]).fetchall()
        mets = [m for (m,) in con.execute("SELECT met_id FROM core.onisep_metier ORDER BY met_id").fetchall()]
    finally:
        con.close()
    rnd = random.Random(seed)
    return {"forms": rnd.sample(rows, min(n, len(rows))), "mets": rnd.sample(mets, min(n, len(mets))) if mets else []}


def visit(rnd: random.Random, s: dict) -> list[tuple[str, str, dict | None]]:
    """One visitor's requests, in order: (route name, path, the JSON body of a POST or None for a GET)."""
    cod, typ = rnd.choice(s["forms"])
    codes = ",".join(c for c, _t in rnd.sample(s["forms"], rnd.randint(1, 8)))
    a, b = rnd.choice(PAIRS)
    bg = f"serie=bg&spe1={a}&spe2={b}&mention={rnd.choice(MENTIONS)}"
    liste = {"params": f"{bg}&ids={codes}"}
    # audit 10, PR 13: what the search page asks for a profile: the zones of one type of formation, and the figures of one page of cards
    band = rnd.choice(MENTIONS)
    page = ",".join(c for c, _t in rnd.sample(s["forms"], min(40, len(s["forms"]))))
    out = [("/", "/"), ("/api/meta", "/api/meta"), ("/api/carte/couche", "/api/carte/couche?partie=base"),
           ("/api/carte/couche", "/api/carte/couche?partie=details"),
           ("/api/carte/zones", f"/api/carte/zones?diplome=*&mention_bac={band}&serie=bg&spe1={a}&spe2={b}&lecture=colonnes"),
           ("/api/carte/chiffres", "/api/carte/chiffres", {"params": f"codes={page}&serie=bg&spe1={a}&spe2={b}&mention_bac={band}"}),
           ("/api/search/codes", "/api/search/codes", {"params": urlencode({"q": rnd.choice(WORDS)})}),
           ("/api/formation/{cod}", f"/api/formation/{cod}"), ("/formation/{cod}", f"/formation/{cod}"),
           ("/api/journey/stage2", f"/api/journey/stage2?{bg}&type={typ}"),
           ("/api/planb", "/api/planb", {"params": f"cod={cod}&{bg}"}), ("/api/voeux", "/api/voeux", liste),
           ("/api/voeux/completer", "/api/voeux/completer", liste),
           ("/api/compare", "/api/compare", {"params": "ids=" + ",".join(codes.split(",")[:4]) + f"&{bg}"}),
           ("/api/projet/{cod}", f"/api/projet/{cod}")]
    if s["mets"]:
        out.append(("/api/metier/{id}", f"/api/metier/{rnd.choice(s['mets'])}"))
    return [(x[0], x[1], x[2] if len(x) > 2 else None) for x in out]


async def run(base: str, n: int, s: dict, seed: int, timeout: float, pause: float = 0.0) -> tuple[dict, float]:
    import httpx
    times: dict[str, list] = {}
    errors: dict[str, list] = {}
    occupe: dict[str, int] = {}
    limits = httpx.Limits(max_connections=n, max_keepalive_connections=n, keepalive_expiry=4.0)   # the server closes an idle connection after 5 s
    async with httpx.AsyncClient(base_url=base, timeout=timeout, limits=limits,
                                 headers={"user-agent": "SupCompass-charge/1.0 (test local)", "dnt": "1"}) as cl:
        async def one(i: int):
            rnd = random.Random(seed * 100_003 + i)
            await asyncio.sleep(rnd.random() * max(2.0, pause))          # visitors arrive over two seconds, or over one pause
            for name, path, body in visit(rnd, s):
                if pause and name in LECTURE:
                    await asyncio.sleep(pause * (0.5 + rnd.random()))
                t = time.perf_counter()
                try:
                    ask = lambda: cl.get(path) if body is None else cl.post(path, json=body)  # noqa: E731, B023
                    r = await ask()
                    if r.status_code == 503 and r.headers.get("retry-after"):
                        occupe[name] = occupe.get(name, 0) + 1
                        await asyncio.sleep(float(r.headers["retry-after"]) + 2 * rnd.random())
                        r = await ask()
                    bad = r.status_code >= 400
                    info = r.status_code
                except Exception as e:  # noqa: BLE001  a timeout or a refused connection is an error
                    bad, info = True, type(e).__name__
                times.setdefault(name, []).append(time.perf_counter() - t)
                if bad:
                    errors.setdefault(name, []).append(info)
        t0 = time.perf_counter()
        await asyncio.gather(*(one(i) for i in range(n)))
        wall = time.perf_counter() - t0
    rep = {}
    for name, ts in times.items():
        ts = sorted(ts)
        rep[name] = {"n": len(ts), "erreurs": len(errors.get(name, [])), "occupe": occupe.get(name, 0), "exemples_erreurs": errors.get(name, [])[:3],
                     "median_s": round(statistics.median(ts), 3), "p95_s": round(ts[min(len(ts) - 1, int(0.95 * len(ts)))], 3),
                     "max_s": round(ts[-1], 3)}
    return rep, wall


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--visiteurs", type=int, default=50)
    ap.add_argument("--paliers", help="growing steps on ONE server, e.g. 10,25,50 (the first one meets a cold server); stops at the first step with an error")
    ap.add_argument("--pause", type=float, default=0.0, help="seconds a visitor reads before each new page (half to one and a half times)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    db = Path(a.db)
    s = sample(db, 400, a.seed)
    port = free_port()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("KV_", "UPSTASH", "SUPTRACKER_STATS"))}
    env.update({"SUPTRACKER_DATA": str(db.parent), "PYTHONPATH": str(ROOT)})
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--host", "127.0.0.1", "--port", str(port),
                            "--log-level", "warning"], cwd=ROOT, env=env)
    try:
        import httpx
        base = f"http://127.0.0.1:{port}"
        for _ in range(120):                                  # the server is ready when /readyz answers
            try:
                if httpx.get(base + "/readyz", timeout=2).status_code == 200:
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.5)
        else:
            print("server did not start", flush=True)
            return 1
        paliers = [int(x) for x in a.paliers.split(",")] if a.paliers else [a.visiteurs]
        out, errs = [], 0
        for k, n in enumerate(paliers):
            rep, wall = asyncio.run(run(base, n, s, a.seed + k, a.timeout, a.pause))
            errs = montre(n, rep, wall, out)
            if a.json:
                Path(a.json).write_text(json.dumps(out if a.paliers else out[0], ensure_ascii=False, indent=1), encoding="utf-8")
            if errs:
                break
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    return 1 if errs else 0


def montre(n: int, rep: dict, wall: float, out: list) -> int:
    """One step's table, printed and kept in `out`; its number of errors."""
    total = sum(r["n"] for r in rep.values())
    errs = sum(r["erreurs"] for r in rep.values())
    print(f"{n} visiteurs simultanés, {total} requêtes en {wall:.1f} s ({total / wall:.0f} requêtes/s), {errs} erreur(s)")
    print(f"{'route':28} {'n':>5} {'err':>4} {'occupé':>6} {'médiane':>8} {'p95':>8} {'max':>8}")
    for name, r in sorted(rep.items(), key=lambda kv: -kv[1]["p95_s"]):
        print(f"{name:28} {r['n']:>5} {r['erreurs']:>4} {r['occupe']:>6} {r['median_s']:>7.2f}s {r['p95_s']:>7.2f}s {r['max_s']:>7.2f}s"
              + (f"  {r['exemples_erreurs']}" if r["erreurs"] else ""))
    out.append({"visiteurs": n, "requetes": total, "duree_s": round(wall, 1), "erreurs": errs, "routes": rep})
    return errs


if __name__ == "__main__":
    sys.exit(main())
