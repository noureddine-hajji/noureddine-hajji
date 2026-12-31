"""Red team: around a town, the list holds every formation of the chosen radius (audit 14, 28 December 2026).

On a phone the map was drawn at a fixed zoom: 73 km wide for a circle of 100. The list keeps what the map shows, so 3 of the 5 « infirmier »
within 50 km of Rennes were listed, and the student concluded the two others did not exist.

  RA1 the map's first view holds the whole circle: every formation the place filter keeps, for real towns and the five radii
  RA2 (--browser) phone and laptop: the list counts as many formations as the radius keeps; moving the map still narrows the list
  RA3 mutants

Run: python scripts/redteam_rayon.py [--real] [--browser]
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"
JS = ROOT / "suptracker" / "static" / "app.js"
RAYONS = (10, 25, 50, 100, 200)
VILLES = {"Rennes": (48.1173, -1.6778), "Lille": (50.6292, 3.0573), "Lyon": (45.764, 4.8357), "Cayenne": (4.9224, -52.3135),
          "Saint-Denis de La Réunion": (-20.8823, 55.4504), "Papeete": (-17.5516, -149.5585), "Saint-Pierre": (46.7811, -56.1764)}


def km(a, b) -> float:
    la, lb = math.radians(a[0]), math.radians(b[0])
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def points(centre, r) -> list:
    """The circle's own edge: 72 points at exactly r km."""
    la, lo, d, out = math.radians(centre[0]), math.radians(centre[1]), r / 6371, []
    for i in range(72):
        t = math.radians(5 * i)
        y = math.asin(math.sin(la) * math.cos(d) + math.cos(la) * math.sin(d) * math.cos(t))
        x = lo + math.atan2(math.sin(t) * math.sin(d) * math.cos(la), math.cos(d) - math.sin(la) * math.sin(y))
        out.append((math.degrees(y), math.degrees(x)))
    return out


def cercle(js: str, db: str | None) -> list:
    bad = []
    if "carteUI.map.fitBounds(carteCercle(F.autour), vif); return;" not in js or "F.autour.km <= 10 ? 11" in js:
        bad.append("the first view is not the circle")
    i = js.index("function carteCercle(a) {")
    code = js[i: js.index("\n}\n", i) + 3]
    villes, formations = dict(VILLES), []
    if db:
        import duckdb
        con = duckdb.connect(db, read_only=True)
        formations = con.execute("SELECT DISTINCT lat, lon FROM core.carto_nouvelle WHERE lat IS NOT NULL AND lon IS NOT NULL").fetchall()
        villes |= {f"{a:.3f},{b:.3f}": (a, b) for a, b in sorted(formations)[:: max(1, len(formations) // 200)]}
    cas = [(v, r) for v in villes.values() for r in RAYONS]
    p = nodefile.run(["node", "-e", code + f"process.stdout.write(JSON.stringify({json.dumps([{'lat': v[0], 'lon': v[1], 'km': r} for v, r in cas])}.map(carteCercle)))"],
                     capture_output=True, text=True, timeout=60)
    if p.returncode:
        return bad + [p.stderr[-300:]]
    for (v, r), ((s, w), (n, e)) in zip(cas, json.loads(p.stdout)):
        dedans = lambda q: s <= q[0] <= n and w <= q[1] <= e  # noqa: E731
        perdus = [q for q in points(v, r) if not dedans(q)] + [q for q in formations if km(v, q) <= r and not dedans(q)]
        if perdus:
            bad.append((v, r, len(perdus)))
        if (n - s) * 111.2 > 2.1 * r + 1:
            bad.append((v, r, "far wider than the circle", round((n - s) * 111.2)))
    return bad[:6]


BROWSER = r"""
const { chromium } = require('playwright');
(async () => {
  const base = process.argv[1], b = await chromium.launch(), out = {}, errs = [];
  for (const [nom, vp] of [['phone', { width: 393, height: 851 }], ['small', { width: 360, height: 640 }], ['laptop', { width: 1366, height: 768 }]]) {
    for (const [q, lieu, k] of [['infirmier', 'Rennes', 50], ['BTS', 'Lille', 50], ['licence', 'Lyon', 25]]) {
      const c = await b.newContext({ viewport: vp }), p = await c.newPage(); p.on('pageerror', (e) => errs.push(String(e)));
      await p.goto(`${base}/#/recherche/${encodeURIComponent(`q=${q}&lieu=${lieu}&km=${k}`)}`);
      await p.waitForSelector('#carte-items .result', { timeout: 60000 }); await p.waitForTimeout(1500);
      const lire = () => p.evaluate(() => document.getElementById('carte-count').textContent.replace(/[\u202f\u00a0]/g, ' '));
      const avant = await lire(); let apres = null;
      if (q === 'BTS') { await p.evaluate(() => carteUI.map.setZoom(12, { animate: false })); await p.waitForTimeout(1200); apres = await lire(); }
      out[`${nom} ${q}`] = [avant, apres]; await c.close();
    }
  }
  out.errs = errs; await b.close(); process.stdout.write(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""


def navigateur() -> list:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"], cwd=ROOT)
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}"], capture_output=True, text=True, timeout=200, cwd=ROOT)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    if r.returncode:
        return [r.stderr[-500:]]
    o = json.loads(r.stdout)
    import re
    lire = lambda t: [int(x.replace(" ", "")) for x in re.findall(r"(\d[\d ]*) formations? correspondant|(\d[\d ]*) dans la partie visible", t.replace("\u00a0", " ")) for x in x if x]  # noqa: E731
    errs = o.pop("errs")
    bad = [("errors", errs)] if errs else []
    for k, (avant, apres) in o.items():
        n = lire(avant)
        if len(n) != 2 or n[0] != n[1] or not n[0]:
            bad.append((k, avant))
        if apres is not None and not (len(lire(apres)) == 2 and lire(apres)[1] < lire(apres)[0]):
            bad.append((k, "moving the map no longer narrows the list", apres))
    return bad


MUTANTS = [
    ("the fixed zoom back", "carteUI.map.fitBounds(carteCercle(F.autour), vif); return;", "carteUI.map.setView([F.autour.lat, F.autour.lon], 9); return;"),
    ("half a circle", "const dLat = a.km * 1.02 / 111.2", "const dLat = a.km * 0.5 / 111.2"),
    ("degrees of longitude as wide as at the equator", ", dLon = dLat / Math.max(0.05, Math.cos(a.lat * Math.PI / 180));", ", dLon = dLat;"),
    ("no margin", "a.km * 1.02 / 111.2", "a.km * 0.99 / 111.2"),
    ("twice too wide", "a.km * 1.02 / 111.2", "a.km * 2.4 / 111.2"),
]


CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


@check("RA1 the first view holds every formation of the radius")
def ra1(js, db, browser):
    return cercle(js, db), "every circle whole"


@check("RA2 (--browser) phone, small phone, laptop: the list counts the whole radius")
def ra2(js, db, browser):
    if not browser:
        return [], "skipped: --browser"
    if not DB.is_file() or not shutil.which("node"):
        return ["Playwright, node or the warehouse is missing"], ""
    return navigateur(), "three screens, three searches"


@check("RA3 mutation test: every seeded bug is caught by RA1")
def ra3(js, db, browser):
    manque = [n for n, a, b in MUTANTS if js.count(a) != 1 or not cercle(js.replace(a, b), None)]
    return manque, f"{len(MUTANTS) - len(manque)}/{len(MUTANTS)} caught"


def run(real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    js, out = JS.read_text(encoding="utf-8"), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        bad, dit = fn(js, str(DB) if real else None, browser)
        out.append({"check": fn.check_name, "ok": not bad, "detail": str(bad)[:900] if bad else dit})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(a.real, a.browser)
    for x in res:
        print("PASS" if x["ok"] else "FAIL", x["check"], "·" if x["ok"] else "\n       ", x["detail"])
    sys.exit(0 if all(x["ok"] for x in res) else 1)
