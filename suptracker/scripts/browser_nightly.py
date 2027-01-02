"""The browser checks of every red team, in one run (owner, 2026-11-19).

The CI runners have no browser: every check that opens the site in Chromium (phone screens, dark mode, headings, page
lengths, the map, the speed budgets...) SKIPS itself there, silently. Three of them failed on main for days without anyone
seeing it. This script runs them all, on the committed warehouse, and FAILS on any skip: in the nightly workflow
(.github/workflows/suptracker-browser.yml) a skipped browser check is a broken check.

    python scripts/browser_nightly.py [--db data/suptracker.duckdb] [--only a11y,mobile] [--shard 1/3] [--report out.md]

Sprint « fiabilité et vitesse », PR A (owner, 2026-11-30): the same checks also run on every pull request, BEFORE the merge
(.github/workflows/suptracker.yml, job « browser »), split over SHARDS runners by `--shard i/n` (each red team in exactly one
shard, balanced by its measured seconds `SECONDS`): the nightly alone let a regression reach the live site (6 red nights).

Exit 0 when every red team passes with its browser checks really run; 1 otherwise. The report (Markdown) lists each red
team, its browser checks, their verdict and the first line of every failure: the workflow posts it in an issue.
"""
from __future__ import annotations

import argparse
import re
import importlib
import inspect
import shutil
import subprocess
import sys
import time
from pathlib import Path
import os as _os_nf, sys as _sys_nf  # noqa: E401,E402  lot 1, PR 9: Node programs through a file (nodefile.py)
_sys_nf.path.insert(0, _os_nf.path.dirname(_os_nf.path.abspath(__file__)))
import nodefile  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

# red team -> the checks that open the browser (they are the ones that skip without one). The other checks of a red team
# run too when its run() cannot be restricted: they are the same as in CI, a failure there is still a failure.
SUITE = {
    "a11y": ("A4", "A7"),
    "alerte_voeux": ("AV7", "AV10"),
    "insecables": ("IN3", "IN4", "IN5", "IN6", "IN7"),
    "lecteur": ("LE3", "LE4"),
    "petits": ("PT3", "PT4"),
    "kit": ("KC7",),
    "pistes": ("PI5",),
    "tableaux": ("TB3", "TB4", "TB5"),
    "saisie": ("SA4",),
    "carte_clavier": ("CK3",),
    "comparer_moi": ("CX4",),
    "nouvelle": ("NV6",),
    "memes_chiffres": ("MC5",),
    "interets": ("IN11",),
    "carterecherche": ("CR8",),
    "cartes_courtes": ("CC4",),
    "chiffres": ("CH4",),
    "coherence": ("CO6",),
    "conformite": ("QC10",),
    "design": ("DE8",),
    "evolution": ("EV9",),
    "fiche_telephone": ("FT4",),
    "filtres": ("FI7",),
    "guide": ("GU6",),
    "langage": ("LA7", "LA10", "LA12"),
    "unchiffre": ("UC8",),
    "adulte": ("AD7",),
    "compris": ("SC4",),
    "jury": ("JU6",),
    "portes": ("PO6",), "portes_ui": ("PU5",), "transfert": ("TF7",),
    "prive": ("PV6",),
    "apercu": ("AP5",),
    "vitesse_vecue": ("VV7",),
    "partage": ("PT3",),
    "refus11": ("RE6",),
    "google11": ("GO7",),
    "academies": ("AC11",),
    "sources": ("SO10",),
    "vite11": ("VI3", "VI4"),
    "payant": ("PC7",),
    "rayon": ("RA2",),
    "estimation": ("ES7", "ES11"),
    "clavier_tel": ("KT2", "KT3"),
    "embauches": ("EM6",),
    "apres": ("MA6",),
    "ouisi": ("OS6", "OS8"),
    "pouce": ("PO2", "PO3", "PO4"),
    "vers_carte": ("VC2", "VC3", "VC4"),
    "liste_carte2027": ("LL2", "LL3"),
    "veto_reorientation": ("VE6", "VE7"),
    "fiche_courte": ("FC2", "FC3", "FC5", "FC7"),
    "retour": ("RB1", "RB2", "RB3", "RB5", "RB7", "RB8", "RB9"),
    "pages_courtes": ("PG6",),
    "unepage": ("UP6",),
    "allege": ("AL8",),
    "zone_pourquoi": ("ZW7",),
    "debloques": ("PD8",),
    "ouverts": ("OV6",),
    "clair": ("MC11",),
    "reperes": ("RC6",),
    "pages_publiques": ("PP6",),
    "diplomes": ("DP9",),
    "lecture": ("LE8",),
    "masque": ("MQ6",),
    "reprise": ("RP6",),
    "mobile": ("MB5", "MB6"),
    "moyenne": ("MO7",),
    "navigation": ("U6",),
    "observee": ("OB6",),
    "recherche": ("RS6",),
    "situe_leger": ("SL4",),
    "situe_noms": ("SN5",),
    "libelles": ("LI6",),
    "focus_page": ("FP3", "FP4"),
    "focus_listes": ("FL2", "FL3", "FL4", "FL5", "FL6"),
    "trois_pas": ("TP4", "TP5"),
    "methode_courte": ("MC6", "MC7"),
    "securite": ("SE9",),
    "seo": ("G11",),
    "coordonnees": ("CO4",),
    "criteres": ("CR7",),
    "tauxprofil": ("Z5",),
    "ux": ("X7",),
    "visuel": ("VI8",),
    "vitesse": ("VT6",),
    "urgence": ("UR6",),
}
SKIP_WORDS = ("skipped", "skip (", "not installed", "non installé")
# seconds each red team took on a GitHub runner (the longer of two full suites of 2026-12-31): the shard plan only, never a budget. A
# red team missing here counts SECONDS_DEFAULT. Out of date, they cost a run: methode_courte noted 320 s and taking 668, one runner of the
# three carried 44 minutes and was cut at its 45. Copy the « PASS name (n s) » lines of the four jobs again when one passes 40 minutes
# (alerte_voeux: an estimate since AV10 joined it, 1 January 2027).
SECONDS = {"a11y": 358, "academies": 12, "adulte": 93, "alerte_voeux": 320, "allege": 38, "apercu": 30, "apres": 29, "carte_clavier": 32, "carterecherche": 82, "cartes_courtes": 40,
           "chiffres": 52, "clair": 31, "clavier_tel": 177, "coherence": 42, "comparer_moi": 14, "compris": 18, "conformite": 37, "coordonnees": 1,
           "criteres": 120, "debloques": 13, "design": 67, "diplomes": 10, "embauches": 70, "estimation": 58, "evolution": 24, "fiche_courte": 187,
           "fiche_telephone": 19, "filtres": 27, "focus_listes": 660, "focus_page": 350, "google11": 129, "guide": 32, "insecables": 112, "interets": 12, "jury": 108, "kit": 4,
           "langage": 250, "lecteur": 546, "lecture": 22, "libelles": 28, "masque": 39, "memes_chiffres": 15, "methode_courte": 668, "mobile": 13,
           "moyenne": 28, "navigation": 35, "nouvelle": 52, "observee": 19, "ouisi": 26, "ouverts": 18, "pages_courtes": 8, "pages_publiques": 6, "partage": 4,
           "payant": 7, "petits": 187, "pistes": 17, "portes": 220, "portes_ui": 41, "pouce": 173, "prive": 8, "rayon": 28, "recherche": 39, "refus11": 10,
           "reperes": 8, "reprise": 16, "retour": 378, "saisie": 13, "securite": 43, "seo": 242, "situe_leger": 11, "situe_noms": 47, "sources": 15,
           "tableaux": 61, "tauxprofil": 40, "transfert": 13, "trois_pas": 103, "unchiffre": 49, "unepage": 10, "urgence": 15, "ux": 90, "vers_carte": 445, "liste_carte2027": 25, "veto_reorientation": 90, "visuel": 37,
           "vite11": 136, "vitesse": 63, "vitesse_vecue": 8, "zone_pourquoi": 11}
SECONDS_DEFAULT = 40
DETAIL_MAX = 2000  # characters of a failure kept in the report (240 until 2026-11-30 cut MB5's reason off)
SHARDS = 4        # the pull-request job's runners (suptracker.yml); ~31 minutes of checks each, cut at 45 (three would carry 41 with focus_listes)


def shard_plan(names: list[str], n: int) -> list[list[str]]:
    """The red teams in n groups of about equal measured time (longest first, each to the lightest group): every red team in
    exactly one group, the same plan on every runner (deterministic: ties by name)."""
    groups = [[] for _ in range(n)]
    load = [0] * n
    for name in sorted(names, key=lambda x: (-SECONDS.get(x, SECONDS_DEFAULT), x)):
        i = min(range(n), key=lambda k: (load[k], k))
        groups[i].append(name)
        load[i] += SECONDS.get(name, SECONDS_DEFAULT)
    return groups


def check_id(name: str) -> str:
    return name.split()[0]


def browser_ready() -> str | None:
    """None when node can require Playwright and launch Chromium; else the reason (the run fails on it)."""
    node = shutil.which("node")
    if not node:
        return "node is not installed"
    prog = "const { chromium } = require('playwright'); chromium.launch().then((b) => b.close()).then(() => process.exit(0), (e) => { console.error(e.message); process.exit(1); });"
    r = nodefile.run([node, "-e", prog], capture_output=True, text=True, timeout=120)
    return None if r.returncode == 0 else f"Playwright / Chromium unavailable: {(r.stderr or r.stdout).strip()[-300:]}"


def call_run(mod, db: Path, ids: tuple[str, ...]) -> list[dict]:
    """The red team's own run(), with its real warehouse, its browser checks on, restricted to them when it can be."""
    params = inspect.signature(mod.run).parameters
    kw = {}
    if "db" in params:
        kw["db"] = db
    if "real" in params:
        kw["real"] = True
    if "browser" in params:
        kw["browser"] = True
    if "checks" in params:
        kw["checks"] = set(ids)
    return mod.run(**kw)


def judge(name: str, results: list[dict], ids: tuple[str, ...]) -> list[str]:
    """The problems of one red team: a failed check, a browser check skipped, a browser check missing from the results."""
    problems = []
    seen = {check_id(r["check"]): r for r in results}
    for i in ids:
        r = seen.get(i)
        if r is None:
            problems.append(f"{i}: did not run")
        elif any(w in str(r.get("detail", "")).lower() for w in SKIP_WORDS):
            problems.append(f"{i}: skipped ({str(r.get('detail'))[:160]})")
    for r in results:
        if not r.get("ok"):
            problems.append(f"{check_id(r['check'])}: {str(r.get('detail', '')).splitlines()[0][:DETAIL_MAX] if r.get('detail') else 'failed'}")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--only", default="", help="comma-separated red teams (default: all)")
    ap.add_argument("--report", type=Path, default=None, help="write a Markdown report here")
    ap.add_argument("--shard", default="", help="i/n: only the i-th of n groups of red teams (pull-request runners)")
    a = ap.parse_args(argv)
    names = [n for n in (a.only.split(",") if a.only else SUITE) if n]
    unknown = [n for n in names if n not in SUITE]
    if unknown:
        print(f"unknown red teams: {unknown}")
        return 2
    if a.shard:
        m = re.fullmatch(r"(\d+)/(\d+)", a.shard)
        if not m or not 1 <= int(m.group(1)) <= int(m.group(2)):
            print(f"bad --shard {a.shard!r} (expected i/n)")
            return 2
        names = shard_plan(names, int(m.group(2)))[int(m.group(1)) - 1]
        print(f"shard {a.shard}: {', '.join(names)}", flush=True)
    lines, failed = ["| Red team | Browser checks | Result | Time |", "|---|---|---|---|"], {}
    why = browser_ready()
    if why or not a.db.exists():
        failed["(setup)"] = [why or f"no warehouse at {a.db}"]
    else:
        for n in names:
            t = time.time()
            try:
                problems = judge(n, call_run(importlib.import_module(f"redteam_{n}"), a.db, SUITE[n]), SUITE[n])
            except Exception as e:  # noqa: BLE001  a crash is a failure, never a skip
                problems = [f"crash: {type(e).__name__}: {str(e)[:240]}"]
            dt = round(time.time() - t)
            if problems:
                failed[n] = problems
            lines.append(f"| {n} | {', '.join(SUITE[n])} | {'OK' if not problems else 'ÉCHEC'} | {dt} s |")
            print(f"{'PASS' if not problems else 'FAIL'} {n} ({dt} s)" + "".join(f"\n     {p}" for p in problems), flush=True)
    if failed:
        lines += ["", "**Problèmes**", ""] + [f"- `{n}` : {p}" for n, ps in failed.items() for p in ps]
    if a.report:
        a.report.write_text("\n".join(lines) + "\n")
    if "(setup)" in failed:
        print("FAIL setup:", failed["(setup)"][0])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
