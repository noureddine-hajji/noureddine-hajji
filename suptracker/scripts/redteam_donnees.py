"""Red team of PR T2 (owner's answers to the red team of 2 Dec 2026): data that stay safe before the map opens.

    python scripts/redteam_donnees.py [--db data/suptracker.duckdb] [--real]

  DS1 2027 map guard: on crafted cartographie exports (2,000 formations), a NEW session (>= CARTO_GUARD_FROM) listing fewer than
      CARTO_GUARD_SHARE (80 %) of the session before it is HELD (core.cartographie keeps the previous session whole,
      meta.carto_garde says it, with the counts re-derived here); at or above the share it is served; a session served before
      the guard existed (2026) is never held; one session alone is never held; the threshold's edge is exact
  DS2 « Données pas à jour »: each problem ALONE flips its own check and no other (a failed data build, inputs waiting more
      than WAIT_DAYS days, unread fiches above FICHES_MAX, an aid whose rule stopped matching, a held map, an archive near
      4 GB); the edges are exact (3.0 days and 10.0 % pass); an aid waiting for the owner's copy (aides.EN_ATTENTE) is named,
      never an alarm; an unreachable GitHub API is said, never an alarm; the fiches gone from the cartographie are not counted
  DS3 decision 9: below ARCHIVE_ALERT every day may build; at or above, Monday, Wednesday and Friday only; an unknown size never
      skips a build; the data workflow asks it BEFORE its fingerprint on the daily and fetch-triggered runs only (the weekly
      Monday build and a manual run never ask)
  DS4 the build's gate: suptracker-data runs scripts/data_gate.py on the NEW warehouse after the build and BEFORE the commit
      step, with a timeout of at least 90 min; every GATE module exists and has run(); a red check of one of them makes the
      gate exit 1 (a red team swapped in memory), a red team that cannot run too
  DS5 the freshness workflow: daily after the 10:37 build, the issue « Données pas à jour » opened or commented on failure and
      closed when green, contents read-only, no pull_request trigger, no commit
  DS6 real (--real): the measures read the repository's own files (fiches, aids) and the warehouse; the served cartographie
      session, when HELD (owner, 2026-12-20: expected while a new campaign's map fills), is one the guard may hold, leaves
      the previous session served whole and is reported (fraicheur.carte_retenue_problems); when served, a NORMAL year passes the guard with at least 5 points of margin (the complete 2026 map lists 89.5 %
      of the 2025 formations: a 90 % threshold would have held it)
  DS8 a held map judged on crafted cases: held as designed (2027, 72.7 %, 2026 served whole, reported) passes; held at
      85 %, held for 2026, 2026 served with a formation missing, 2027 served, or a report that says nothing each fail
  DS9 the live sample of verify_ground_truth.py (30 December 2026: one call of 40 without an answer lost an hour of build),
      against a fake API with a fake clock: one lost call passes and is printed; a year under half of its answers, or an API
      down, is not evaluable and stops --strict; one mismatch fails, alone or among lost calls; slow recoveries pass; a dead,
      a slow and a hanging API all end within LIVE_BUDGET + one call (an API slower than 9 s a call is not evaluable)
  DS10 the page « Qualité »: « Évaluables » of the live sample is the number of values really compared, lost calls taken out
  DS7 mutation test of DS1-DS5 and DS8-DS10 (mutants built in memory)
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt_
import importlib
import io
import json
import re
import sys
import tempfile
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
CHECKS = []

import data_gate as DG  # noqa: E402
import nodefile  # noqa: E402
import verify_ground_truth as VG  # noqa: E402
import fraicheur as F  # noqa: E402
from suptracker import harmonize as HZ  # noqa: E402

DATA_WF = REPO / ".github" / "workflows" / "suptracker-data.yml"
FRESH_WF = REPO / ".github" / "workflows" / "suptracker-fraicheur.yml"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path | None = None, real: bool = False):
        self.db, self.real = db, real
        self.reload()

    def reload(self):
        self.data_wf = DATA_WF.read_text()
        self.fresh_wf = FRESH_WF.read_text() if FRESH_WF.exists() else ""
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text(encoding="utf-8")


# ------------------------------------------------------------------ DS1 the 2027 map guard
def crafted_carto(d: Path, prev: int, new: int, n_prev: int, found: int, n_extra: int = 0) -> Path:
    """An export of two sessions: `prev` lists n_prev formations; `new` lists `found` of them plus n_extra new ones."""
    import pandas as pd
    rows = [{"gta": str(10000 + i), "annee": prev, "etab_gps": "45.0, 4.0", "fiche": f"https://x/{i}", "app": "", "int": "",
             "amg": "Enseignement en présentiel", "tf": "BTS - BTSA - BTSM", "fl": f"BTS - M{i}", "nm": f"BTS - M{i}",
             "tc": "Publics", "etab_uai": "0751234A", "etab_nom": "E", "commune": "Paris", "departement": "Paris"} for i in range(n_prev)]
    rows += [{**rows[i], "annee": new, "fiche": f"https://y/{i}"} for i in range(found)]
    rows += [{**rows[0], "gta": str(90000 + j), "annee": new, "fiche": f"https://z/{j}"} for j in range(n_extra)]
    d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_parquet(d / "cartographie.parquet", index=False)
    return d


def run_carto(raw: Path) -> tuple[dict, int, int]:
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core; CREATE SCHEMA meta")
    con.execute("CREATE TABLE meta.schema_audit (upstream VARCHAR, canonical VARCHAR, status VARCHAR, extra VARCHAR)")
    HZ.build_cartographie(con, raw)
    r = con.execute("SELECT * FROM meta.carto_garde").fetchone()
    g = dict(zip([d[0] for d in con.description], r))
    served, rows = con.execute("SELECT max(carto_session), count(*) FILTER (WHERE fiche_url LIKE 'https://y/%') FROM core.cartographie").fetchone()
    return g, served, rows


@check("DS1 2027 map guard: a new session under 80 % of the known formations is held, at or above it is served; 2026 never held")
def ds1(c: Ctx):
    bad, seen = [], []
    edge = round(HZ.CARTO_GUARD_SHARE * 2000)
    cases = [  # (prev, new, n_prev, found, extra, held?)
        (2026, 2027, 2000, edge - 100, 300, True),  # 5 points under: held, even with more formations in all
        (2026, 2027, 2000, edge, 0, False),         # exactly the threshold: served
        (2026, 2027, 2000, edge - 1, 900, True),    # 0.05 point under: held
        (2026, 2027, 2000, 1950, 50, False),        # 97.5 %: served
        (2025, 2026, 2000, 1000, 0, False),         # 2026 was served before the guard: never held
        (2027, 2028, 2000, 100, 0, True),           # the guard holds every later session too
    ]
    if not 0.70 <= HZ.CARTO_GUARD_SHARE <= 0.85:  # a partial publication is caught; a normal year (~89.5 %) passes with margin
        bad.append(("threshold", HZ.CARTO_GUARD_SHARE))
    with tempfile.TemporaryDirectory() as t:
        for k, (prev, new, n, found, extra, held) in enumerate(cases):
            g, served, new_rows = run_carto(crafted_carto(Path(t) / str(k), prev, new, n, found, extra))
            want_cov = found / n
            ok = (bool(g["retenue"]) is held and g["connues"] == n and g["retrouvees"] == found
                  and abs(g["couverture"] - want_cov) < 1e-12 and g["session_nouvelle"] == new and g["session_precedente"] == prev
                  and served == (prev if held else new) and new_rows == (0 if held else found))
            seen.append((new, round(100 * want_cov, 2), bool(g["retenue"]), served))
            if not ok:
                bad.append((k, g, served, new_rows))
        g, served, _ = run_carto(crafted_carto(Path(t) / "one", 2027, 2027, 2000, 0, 0))   # one session only
        if g["retenue"] or served != 2027:
            bad.append(("one session held", g))
    return not bad, f"cases (new, coverage %, held, served) {seen}; problems {bad[:2]}"


# ------------------------------------------------------------------ DS2 the freshness verdicts
NOW = dt_.datetime(2027, 1, 20, 13, 23, tzinfo=dt_.timezone.utc)


def base_measures() -> dict:
    return {"last_build": {"conclusion": "success", "date": NOW - dt_.timedelta(hours=2), "url": "https://x/run"},
            "built_at": NOW - dt_.timedelta(days=5), "fingerprint_changed": False, "waiting_since": None,
            "fiches": (10, 1000), "aides": ([], ["ifsi_fpc"]),
            "carto_garde": {"session_nouvelle": 2027, "session_precedente": 2026, "connues": 100, "retrouvees": 95,
                            "couverture": 0.95, "seuil": 0.9, "retenue": False},
            "archive": 2_000_000_000, "annees": (2022, 2023, 2024, 2025), "sies": [2025]}


PROBLEMS = {
    "dernière mise à jour des données": {"last_build": {"conclusion": "failure", "date": NOW, "url": "https://x/run"}},
    "nouvelles données en attente": {"fingerprint_changed": True, "waiting_since": NOW - dt_.timedelta(days=3, minutes=5)},
    "fiches Parcoursup lues": {"fiches": (101, 1000)},
    "lecteur des fiches Parcoursup": {"lecteur": {"status": "lecteur_a_revoir", "raison": ["grille"],
                                                   "perdus": {"grille": {"relues": 50, "perdues": 40}, "labels": {"relues": 48, "perdues": 0}}}},
    "aides officielles": {"aides": (["bourse"], ["ifsi_fpc"])},
    "carte Parcoursup": {"carto_garde": {"session_nouvelle": 2027, "session_precedente": 2026, "connues": 100, "retrouvees": 80,
                                         "couverture": 0.8, "seuil": 0.9, "retenue": True}},
    "taille de l'archive du code": {"archive": F.ARCHIVE_ALERT},
    "nouvelle campagne SIES": {"sies": [2026]},       # owner, 2026-12-19: decision 7 amended, switch as soon as SIES publishes
}


RETENUE = PROBLEMS["carte Parcoursup"]["carto_garde"]
SUIVIE = {"session": 2027, "codes": {"1", "2", "3"}, "connues": 100, "retrouvees": 90}


def failing(m: dict) -> set:
    return {n for n, ok, _ in F.verdicts(m, NOW) if not ok}


@check("DS2 « Données pas à jour »: each problem alone flips its own check, edges exact, waiting aids and API outages never alarm")
def ds2(c: Ctx):
    bad = []
    if failing(base_measures()):
        bad.append(("base not green", failing(base_measures())))
    for name, patch in PROBLEMS.items():
        got = failing({**base_measures(), **patch})
        if got != {name}:
            bad.append((name, sorted(got)))
    edges = {"3.0 days waiting": {"fingerprint_changed": True, "waiting_since": NOW - dt_.timedelta(days=F.WAIT_DAYS)},
             "inputs older but fingerprint unchanged": {"fingerprint_changed": False, "waiting_since": NOW - dt_.timedelta(days=9)},
             "10.0 % unread": {"fiches": (100, 1000)}, "no fiche file": {"fiches": (0, 0)},
             "API unreachable": {"last_build": None, "archive": None},
             "skipped build": {"last_build": {"conclusion": "skipped", "date": NOW, "url": "u"}},
             "archive just under": {"archive": F.ARCHIVE_ALERT - 1},
             # owner, 2026-12-26: held, but the site's list follows the new map and holds enough of the initial formations
             "held map the site follows": {"carto_garde": RETENUE, "carte_suivie": SUIVIE},
             "SIES unreachable": {"sies": None}, "SIES on the site's latest campaign": {"sies": [2024, 2025]}}
    for name, patch in edges.items():
        got = failing({**base_measures(), **patch})
        if got:
            bad.append((name, sorted(got)))
    txt = {n: d for n, _, d in F.verdicts({**base_measures(), "last_build": None, "archive": None}, NOW)}
    if "non lue" not in txt["dernière mise à jour des données"] or "non lue" not in txt["taille de l'archive du code"]:
        bad.append("an API outage not said")
    if "ifsi_fpc" not in txt["aides officielles"]:
        bad.append("waiting aid not named")
    with tempfile.TemporaryDirectory() as t:     # the fiches gone from the cartographie are not counted
        p = Path(t) / "etat.csv"
        p.write_text("cod_aff_form,status\n1,ok\n2,failed\n3,hors_campagne\n4,hors_campagne\n5,sans_grille\n")
        if F.fiches_unread(p) != (1, 3) or F.fiches_unread(p, None) != (1, 3):
            bad.append(("fiches_unread", F.fiches_unread(p)))
        got = [F.fiches_unread(p, {"1", "5"}), F.fiches_unread(p, {"1", "2", "3"})]     # off the newest map: neither failed nor counted
        if got != [(0, 2), (1, 2)]:
            bad.append(("fiches off the newest map", got))
    # a held map keeps alarming when the site's list does not follow it: another session, a thin list, no list, nothing known
    for name, s in {"the list is another session's": {**SUIVIE, "session": 2026}, "a thin list": {**SUIVIE, "retrouvees": 89},
                    "no list": None, "nothing known": {**SUIVIE, "connues": 0, "retrouvees": 0}}.items():
        if failing({**base_measures(), "carto_garde": RETENUE, "carte_suivie": s}) != {"carte Parcoursup"}:
            bad.append(("held map silent", name))
    dit = {n: d for n, _, d in F.verdicts({**base_measures(), "carto_garde": RETENUE, "carte_suivie": SUIVIE}, NOW)}["carte Parcoursup"]
    if "RETENUE pour l'apprentissage" not in dit or "3 formations de 2027" not in dit or "90.0 %" not in dit or "80.0 %" not in dit:
        bad.append(("the held part not said", dit))
    with tempfile.TemporaryDirectory() as t:     # the breaker's status is read from the harvest's own log; any other log is fine
        p = Path(t) / "last_run.json"
        got = [F.reader_broken(p)]
        for body in ('{"status": "open", "lues": 3}', '{"status": "closed"}', "not json", '["lecteur_a_revoir"]'):
            p.write_text(body)
            got.append(F.reader_broken(p))
        p.write_text('{"status": "lecteur_a_revoir", "perdus": {"grille": {"relues": 50, "perdues": 40}}}')
        hit = F.reader_broken(p)
        if any(g is not None for g in got) or not hit or hit["perdus"]["grille"]["perdues"] != 40:
            bad.append(("reader_broken", got, hit))
    said = {n: d for n, _, d in F.verdicts({**base_measures(), **PROBLEMS["lecteur des fiches Parcoursup"]}, NOW)}
    if "40 sur 50" not in said["lecteur des fiches Parcoursup"] or "grille" not in said["lecteur des fiches Parcoursup"]:
        bad.append(("breaker counts not said", said["lecteur des fiches Parcoursup"]))
    since = F.waiting_since(NOW - dt_.timedelta(days=5), [NOW - dt_.timedelta(days=6), NOW - dt_.timedelta(days=2), NOW - dt_.timedelta(days=1)])
    if since != NOW - dt_.timedelta(days=2):
        bad.append(("waiting_since", since))
    # the waiting timer starts at the first CONTENT input commit, never at a date-only refresh (Codex, PR #152)
    script = (ROOT / "scripts" / "harvest_fingerprint.sh").read_text()
    block = script.split("git ls-files -s --", 1)[1].split("cut ", 1)[0] if "git ls-files -s --" in script else ""
    own = [t for t in block.replace("\\", " ").split() if t.startswith("data/")]
    if list(F.INPUT_PATHS) != own or len(own) < 10:
        bad.append(("input paths are not the fingerprint's content paths", F.INPUT_PATHS[:3], own[:3]))
    if any(x.endswith(("etat.csv", "last_run.json")) or x.rstrip("/") in ("data/fiches", "data/jpo", "data/transports", "data/rncp")
           for x in F.INPUT_PATHS):
        bad.append("a status, log or whole folder counted as an input")
    built = NOW - dt_.timedelta(days=6)
    fake = [("data/fiches/last_run.json", NOW - dt_.timedelta(days=5)), ("data/fiches/etat.csv", NOW - dt_.timedelta(days=4)),
            ("data/jpo/sites/etat.csv", NOW - dt_.timedelta(days=4, hours=2)), ("data/fiches/champs.csv", NOW - dt_.timedelta(hours=3))]
    asked = []

    def fake_gh(path, token=None):
        q = path.split("path=suptracker/", 1)[1]
        asked.append(q)
        return [{"commit": {"committer": {"date": d.strftime("%Y-%m-%dT%H:%M:%SZ")}}} for f, d in fake if f == q or f.startswith(q + "/")]
    real_gh = F.gh
    F.gh = fake_gh
    try:
        since = F.pending_since("o/r", None, built)
    finally:
        F.gh = real_gh
    if since is None or abs((since - (NOW - dt_.timedelta(hours=3))).total_seconds()) > 1:
        bad.append(("timer started at a date-only refresh", since))
    if any(q.endswith(("etat.csv", "last_run.json")) for q in asked):
        bad.append(("a status file asked", [q for q in asked if q.endswith(("etat.csv", "last_run.json"))]))
    rep = F.report(F.verdicts({**base_measures(), **PROBLEMS["fiches Parcoursup lues"]}, NOW), NOW)
    if "**PROBLÈME** fiches Parcoursup lues" not in rep or "Que faire" not in rep:
        bad.append("report wording")
    return not bad, f"{len(PROBLEMS)} problems, {len(edges)} edges; problems {bad[:3]}"


# ------------------------------------------------------------------ DS3 decision 9
def wf_step(text: str, name: str) -> str:
    i = text.find(f"- name: {name}")
    if i < 0:
        return ""
    j = text.find("\n      - ", i + 1)
    return text[i: j if j > 0 else len(text)]


@check("DS3 decision 9: near 4 GB the scheduled builds run Monday, Wednesday, Friday; an unknown size never skips; manual/weekly never ask")
def ds3(c: Ctx):
    import yaml
    bad = []
    week = [dt_.date(2027, 1, 18) + dt_.timedelta(days=i) for i in range(7)]      # Monday 18 January ... Sunday 24
    under = [F.rythme(F.ARCHIVE_ALERT - 1, d) for d in week]
    over = [F.rythme(F.ARCHIVE_ALERT, d) for d in week]
    unknown = [F.rythme(None, d) for d in week]
    if not all(under) or not all(unknown):
        bad.append(("under/unknown", under, unknown))
    if not 3_000_000_000 <= F.ARCHIVE_ALERT < 4_000_000_000:        # « approaching 4 GB » (decision 9)
        bad.append(("alert threshold", F.ARCHIVE_ALERT))
    if over != [True, False, True, False, True, False, False]:
        bad.append(("over", over))
    wf = yaml.safe_load(c.data_wf)
    hc = wf["jobs"]["harvest-changed"]
    script = "\n".join(s.get("run", "") for s in hc["steps"])
    import re
    m = re.search(r'\$\(python3? scripts/fraicheur\.py --rythme --repo "\$GITHUB_REPOSITORY"\)', script)
    i_r, i_f = (m.start() if m else -1), script.find("harvest_fingerprint.sh")
    if not (0 <= i_r < i_f) or 'changed=false' not in script[i_r:i_f]:
        bad.append("rhythm not asked before the fingerprint")
    cond = str(wf["jobs"]["build-data"]["if"])
    if "needs.harvest-changed.outputs.changed == 'true'" not in cond or "github.event_name != 'workflow_run'" not in cond:
        bad.append("build-data condition changed (manual and weekly builds must not ask)")
    if "schedule == '37 10 * * *'" not in str(hc["if"]):
        bad.append("harvest-changed no longer the daily run's")
    return not bad, f"over 4 GB {['LMMJVSD'[i] for i, ok in enumerate(over) if ok]}; problems {bad[:3]}"


# ------------------------------------------------------------------ DS4 the build's gate
@check("DS4 the build's gate: data_gate.py runs on the new warehouse before the commit step; a red check or a crash closes it")
def ds4(c: Ctx):
    import yaml
    bad = []
    job = yaml.safe_load(c.data_wf)["jobs"]["build-data"]
    names = [s.get("name") or s.get("uses") or s.get("run", "")[:30] for s in job["steps"]]
    runs = [s.get("run", "") for s in job["steps"]]
    gate = [i for i, r in enumerate(runs) if "scripts/data_gate.py" in r]
    build = [i for i, r in enumerate(runs) if "suptracker.build" in r]
    commit = [i for i, n in enumerate(names) if n == "Keep what was built for the job that publishes"]      # audit 14: another job commits
    if yaml.safe_load(c.data_wf)["jobs"]["publier"].get("needs") != "build-data":
        bad.append("published without the build's gate")
    if not (gate and build and commit and build[0] < gate[0] < commit[0]):
        bad.append(("order", gate, build, commit))
    if gate and "data/suptracker.duckdb" not in runs[gate[0]]:
        bad.append("not on the new warehouse")
    if gate and job["steps"][gate[0]].get("continue-on-error") or (gate and job["steps"][gate[0]].get("if")):
        bad.append("gate may be skipped")
    if int(job.get("timeout-minutes", 0)) < 90:
        bad.append(("timeout", job.get("timeout-minutes")))
    for name, _ in DG.GATE:
        mod = importlib.import_module(name)
        if not callable(getattr(mod, "run", None)):
            bad.append(("no run()", name))
    if not {"redteam_rapports", "redteam_grilles", "redteam_jpo", "redteam_carte_entiere"} <= {n for n, _ in DG.GATE}:
        bad.append(("gate list", DG.GATE))
    # behaviour: a red team swapped in memory
    saved = {n: sys.modules.get(n) for n, _ in DG.GATE}
    try:
        def fake(ok_all, crash=False):
            m = types.ModuleType("fake")

            def run(db=None, real=False):
                if crash:
                    raise RuntimeError("boom")
                return [{"check": "X1 crafted", "ok": ok_all, "detail": f"real={real} db={db}"}]
            m.run = run
            return m
        first = DG.GATE[0][0]
        for n, _ in DG.GATE:
            sys.modules[n] = fake(True)
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            green = DG.main(["--db", "x.duckdb"])
            sys.modules[first] = fake(False)
            red = DG.main(["--db", "x.duckdb"])
            sys.modules[first] = fake(True, crash=True)
            crash = DG.main(["--db", "x.duckdb"])
        if (green, red, crash) != (0, 1, 1):
            bad.append(("gate behaviour", green, red, crash))
    finally:
        for n, m in saved.items():
            if m is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = m
    return not bad, f"gate {[n for n, _ in DG.GATE]}; problems {bad[:3]}"


# ------------------------------------------------------------------ DS5 the freshness workflow
@check("DS5 the freshness workflow: daily after the build, issue « Données pas à jour » opened on failure and closed when green")
def ds5(c: Ctx):
    import yaml
    bad = []
    if not c.fresh_wf:
        return False, "suptracker-fraicheur.yml missing"
    wf = yaml.safe_load(c.fresh_wf)
    on = wf.get(True, wf.get("on")) or {}
    crons = [s["cron"] for s in on.get("schedule", [])]
    if len(crons) != 1 or crons[0].split()[2:] != ["*", "*", "*"]:
        bad.append(("not daily", crons))
    else:
        mi, hr = int(crons[0].split()[0]), int(crons[0].split()[1])
        if (hr, mi) <= (11, 37):
            bad.append(("before the daily build has ended", crons))
    if "pull_request" in on or "pull_request_target" in on:
        bad.append("pull_request trigger")
    if (wf.get("permissions") or {}).get("contents") != "read":
        bad.append("contents not read-only")
    steps = wf["jobs"]["fraicheur"]["steps"]
    by = {s.get("name"): s for s in steps}
    chk = by.get("Check the data", {})
    if "scripts/fraicheur.py" not in chk.get("run", "") or "--report" not in chk.get("run", ""):
        bad.append("check step")
    op, cl = by.get("Open or update the issue", {}), by.get("Close the issue when green again", {})
    if op.get("if") != "failure()" or "Données pas à jour" not in op.get("run", "") or "gh issue create" not in op.get("run", ""):
        bad.append("open step")
    if cl.get("if") != "success()" or "Données pas à jour" not in cl.get("run", "") or "gh issue close" not in cl.get("run", ""):
        bad.append("close step")
    if "git push" in c.fresh_wf or "git_push_retry" in c.fresh_wf or "git commit" in c.fresh_wf:
        bad.append("commits")
    return not bad, f"schedule {crons}; problems {bad[:3]}"


# ------------------------------------------------------------------ DS6 real data
@check("DS6 real: the measures read the repository's fiches, aids and warehouse; a held cartographie session leaves the previous one served whole and is said")
def ds6(c: Ctx):
    if not c.real:
        return True, "skipped (--real)"
    db = c.db or ROOT / "data" / "suptracker.duckdb"
    meta = F.warehouse_meta(db)
    suivie = meta.get("carte_suivie")
    failed, total = F.fiches_unread(ROOT / "data" / "fiches" / "etat.csv", (suivie or {}).get("codes"))
    missing, waiting = F.aid_problems(ROOT / "data" / "aides")
    g = meta.get("carto_garde")
    bad = []
    if not meta.get("built_at"):
        bad.append("no built_at")
    if total < 1000:
        bad.append(("fiches", failed, total))
    if g is not None and g.get("retenue"):
        # Owner, 2026-12-20: a new campaign's map held by the guard while Parcoursup fills it is expected, not a failure.
        # What must hold: a held session is one the guard may hold, the site serves the session before it WHOLE (every
        # formation the guard counted), and the freshness report says it. The « Données pas à jour » issue opens unless the site's
        # list of formations follows the new map (owner, 2026-12-26), re-derived here from the tables.
        con = duckdb.connect(str(db), read_only=True)
        try:
            served, n_prev = con.execute("SELECT max(carto_session), count(DISTINCT cod_aff_form) FILTER (WHERE carto_session = ?) "
                                         "FROM core.cartographie", [g.get("session_precedente")]).fetchone()
        finally:
            con.close()
        bad += F.carte_retenue_problems(g, served, n_prev, HZ.CARTO_GUARD_FROM, HZ.CARTO_GUARD_SHARE)
        con = duckdb.connect(str(db), read_only=True)
        try:
            n_new, s_new = con.execute("SELECT count(DISTINCT cod_aff_form), max(carto_session) FROM core.carto_nouvelle").fetchone()
            known, found = con.execute("""SELECT count(*), count(*) FILTER (WHERE cod_aff_form IN (SELECT cod_aff_form FROM core.carto_nouvelle))
                FROM core.cartographie WHERE carto_session = ? AND apprentissage IS NOT TRUE""", [g["session_precedente"]]).fetchone()
        finally:
            con.close()
        want = s_new == g["session_nouvelle"] and known and found / known >= HZ.CARTO_GUARD_SHARE
        said = [v for v in F.verdicts({"carto_garde": g, "carte_suivie": suivie}, dt_.datetime.now(dt_.timezone.utc)) if v[0] == "carte Parcoursup"]
        if not said or said[0][1] != bool(want) or "RETENUE" not in said[0][2] or (want and len(suivie["codes"]) != n_new):
            bad.append(("the alert and the served list disagree", said, n_new, s_new, known, found))
    elif g is not None and g.get("couverture") is not None and g["couverture"] < HZ.CARTO_GUARD_SHARE + 0.05:
        bad.append(("a normal year would be held or nearly", round(g["couverture"], 4), HZ.CARTO_GUARD_SHARE))
    return not bad, (f"built {meta.get('built_at')}; fiches unread {failed}/{total}; aids missing {missing}, waiting {waiting}; "
                     f"map guard {g if g is not None else 'not in this warehouse yet'}; problems {bad}")


# ------------------------------------------------------------------ DS8 held map, crafted
@check("DS8 a held map is judged on crafted cases: as designed passes, every way it can go wrong fails")
def ds8(c: Ctx):
    g = {"session_nouvelle": 2027, "session_precedente": 2026, "connues": 25793, "retrouvees": 18751,
         "couverture": 18751 / 25793, "seuil": 0.80, "retenue": True}
    cases = {"as designed": (g, 2026, 25793, True),
             "held at 85 %": ({**g, "couverture": 0.85}, 2026, 25793, False),
             "held for 2026": ({**g, "session_nouvelle": 2026, "session_precedente": 2025}, 2025, 25793, False),
             "a formation missing": (g, 2026, 25792, False),
             "2027 served": (g, 2027, 25793, False),
             "no coverage": ({**g, "couverture": None}, 2026, 25793, False)}
    wrong = []
    for name, (gg, served, n, want_ok) in cases.items():
        if (not F.carte_retenue_problems(gg, served, n, HZ.CARTO_GUARD_FROM, HZ.CARTO_GUARD_SHARE)) != want_ok:
            wrong.append(name)
    orig = F.verdicts
    F.verdicts = lambda m, now: [(n, True if n == "carte Parcoursup" else ok, d) for n, ok, d in orig(m, now)]
    try:
        if not F.carte_retenue_problems(g, 2026, 25793, HZ.CARTO_GUARD_FROM, HZ.CARTO_GUARD_SHARE):
            wrong.append("silent report")
    finally:
        F.verdicts = orig
    return not wrong, f"{len(cases) + 1} cases; wrong {wrong}"


# ------------------------------------------------------------------ DS9 the live sample
class FauxTemps:
    """A clock that moves only when the code under test waits or a call lasts."""
    def __init__(self):
        self.t = 0.0

    def monotonic(self):
        return self.t

    def sleep(self, s):
        self.t += s


def live(answer, n: int = 10):
    """run() on a crafted warehouse (20 formations a year) whose public API is `answer(clock, year index, key, nth try)`: None =
    no answer, else the rate it gives; the other checks are left out. (report, exit code of --strict, seconds, calls)."""
    import types as T

    import httpx
    clock, tries = FauxTemps(), {}
    years = list(VG.config.YEARS)

    def get(url, timeout=None, params=None):
        k = params["where"].split('"')[1]
        y = int(k[:4])
        tries[k] = tries.get(k, 0) + 1
        a = answer(clock, years.index(y), k, tries[k])
        if isinstance(a, tuple):                             # (seconds the server takes, rate)
            clock.t += min(a[0], timeout)
            a = None if a[0] > timeout else a[1]
        if a is None:
            raise httpx.ReadTimeout("no answer")
        return T.SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"results": [{"cod_aff_form": k, "taux_acces_ens": a}]})

    zero = {k: (lambda *a: []) for k in ("check_identities", "check_taux_raw", "check_bounds", "check_structure", "continuity_report",
                                         "check_timing", "check_offer_attributes")}
    kept = {k: getattr(VG, k) for k in (*zero, "time")}
    real_get = httpx.get
    with tempfile.TemporaryDirectory() as d:
        db = Path(d) / "w.duckdb"
        con = duckdb.connect(str(db))
        con.execute("CREATE SCHEMA core")
        con.execute("CREATE TABLE core.formation_year AS SELECT y AS session, y || '-' || i AS cod_aff_form, 50.0::DOUBLE AS taux_acces_ens "
                    f"FROM (SELECT unnest({years}) AS y), range(20) t(i)")
        con.close()
        try:
            httpx.get, VG.time = get, clock
            for k, f in zero.items():
                setattr(VG, k, f)
            rep = VG.run(db, Path(d), live=n)
            spent, calls = clock.t, sum(tries.values())
            tries.clear()
            with contextlib.redirect_stdout(io.StringIO()):
                code = VG.main(["--db", str(db), "--raw-dir", d, "--out", d + "/v", "--live", str(n), "--strict"])
            md = (Path(d) / "v" / "verification.md").read_text()
        finally:
            httpx.get = real_get
            for k, f in kept.items():
                setattr(VG, k, f)
    return rep, code, spent, calls, md


@check("DS9 live sample: a lost call is said and passes, a mismatch always fails, under half of a year's answers stops, time bounded")
def ds9(c: Ctx):
    seen = {}

    def lost(first, per_year):                               # the `per_year` first keys asked of the years `first` never answer
        seen.clear()

        def f(_t, y, k, _n):
            mine = seen.setdefault(y, [])
            if k not in mine:
                mine.append(k)
            return None if y in first and mine.index(k) < per_year else 50.0
        return f

    def wrong_among(per_year):
        g = lost({0}, per_year)
        return lambda t, y, k, n: 51.0 if g(t, y, k, n) is not None and y == 0 and seen[0].index(k) == 9 else g(t, y, k, n)

    def hang(y, k):                                          # the first key asked of the first year
        first.setdefault(y, k)
        return first[y] if y == 0 else None

    first: dict = {}
    n_years = len(VG.config.YEARS)                           # the numbers follow the campaigns: 2026 joins config.YEARS one day
    asked, every, last = 10 * n_years, set(range(n_years)), n_years - 1
    in_time = lambda s: 180 // s                             # calls answered within 180 s when each one takes `s` seconds
    slow = max(s for s in range(1, 60) if in_time(s) >= asked // 2)
    # name -> (the API, overall, exit code of --strict, lost calls of the report)
    cases = {"every call answers": (lambda t, y, k, n: 50.0, "PASS", 0, 0),
             "one call lost": (lost({0}, 1), "PASS", 0, 1),
             "half of a year lost": (lost({0}, 5), "PASS", 0, 5),
             "six of ten lost in one year": (lost({0}, 6), "DEGRADED", 1, 6),
             "a whole year lost": (lost({last}, 10), "DEGRADED", 1, 10),
             "every call lost": (lost(every, 10), "DEGRADED", 1, asked),
             "one mismatch": (wrong_among(0), "FAIL", 1, 0),
             "one mismatch and one lost call": (wrong_among(1), "FAIL", 1, 1),
             "one mismatch and nine lost calls": (wrong_among(9), "FAIL", 1, 9),
             "no answer before the last round": (lambda t, y, k, n: 50.0 if n >= len(VG.LIVE_PAUSES) else None, "PASS", 0, 0),
             "back after half a minute": (lambda t, y, k, n: 50.0 if t.t >= 30 else None, "PASS", 0, 0),
             "a slow API (3 s a call)": (lambda t, y, k, n: (3, 50.0), "PASS", 0, 0),
             "the slowest API that passes: half of each year asked in time": (lambda t, y, k, n: (slow, 50.0), "PASS", 0, asked - in_time(slow)),
             "one second slower: too few asked in time": (lambda t, y, k, n: (slow + 1, 50.0), "DEGRADED", 1, asked - in_time(slow + 1)),
             "one call that always hangs": (lambda t, y, k, n: (999, 50.0) if k == hang(y, k) else 50.0, "PASS", 0, 1),
             "a dead API that hangs": (lambda t, y, k, n: (999, 50.0), "DEGRADED", 1, asked)}
    bad = []
    for name, (api, overall, code, n_lost) in cases.items():
        first.clear()
        rep, got_code, spent, calls, md = live(api)
        got_lost = sum(r["n_errors"] for r in rep["taux_live"])
        if (rep["overall"], got_code, got_lost) != (overall, code, n_lost):
            bad.append((name, rep["overall"], got_code, got_lost))
        if spent > 180 + 15:                                 # the promise, written here: about three minutes, whatever the API does
            bad.append((name, f"{spent:.0f} s"))
        if (f"{n_lost} of {asked} calls got no answer in the time allowed" in md) != bool(n_lost) or (rep["n_degraded_checks"] > 0) != bool(n_lost):
            bad.append((name, "the lost calls are not said or not counted"))
        if {r["n_sampled"] for r in rep["taux_live"]} != {10} or calls > 4 * asked:
            bad.append((name, "sample or calls", calls))
    return not bad, f"{len(cases)} cases; {bad[:4]}"


# ------------------------------------------------------------------ DS10 the page « Qualité »
def top(js: str, name: str) -> str:
    """A top-level function or const of the page script: one line, or up to the line that closes it."""
    m = re.search(rf"^(?:function {name}\(|const {name} = ).*", js, re.M)
    if not m:
        raise AssertionError(f"{name} not found in app.js")
    return m.group(0) if m.group(0).endswith(";") else js[m.start(): js.index("\n}", m.start()) + 2]


@check("DS10 page « Qualité »: a year with lost calls shows the values compared, not the values asked")
def ds10(c: Ctx):
    asked: list = []

    def half(_t, y, k, _n):                                  # five calls of the first year never answer
        if y == 0 and k not in asked:
            asked.append(k)
        return None if y == 0 and asked.index(k) < 5 else 50.0

    rep = live(half)[0]
    older = [{k: v for k, v in r.items() if k != "n_errors"} for r in rep["taux_live"]]       # a report that says nothing of lost calls
    whole = [{**r, "n_errors": 0} for r in rep["taux_live"]]
    program = "\n".join(top(c.js, n) for n in ("esc", "fmt", "QUAL_CHECK", "QUAL_STATUS", "frStamp", "verificationCard")) + """
const reps = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify(reps.map((v) => verificationCard(v))));"""
    r = nodefile.run(["node", "-e", program], input=json.dumps([{**rep, "taux_live": t} for t in (rep["taux_live"], older, whole)]),
                     capture_output=True, text=True, timeout=60)
    if r.returncode:
        return False, r.stderr[-300:]
    got = [re.findall(r'échantillon\)</td><td>\d+</td><td class="num">([^<]*)</td><td class="num">([^<]*)</td>', h) for h in json.loads(r.stdout)]
    n = len(VG.config.YEARS)
    want = [[("5", "0")] + [("10", "0")] * (n - 1), [("10", "0")] * n, [("10", "0")] * n]
    return got == want and rep["overall"] == "PASS", f"{rep['overall']}; (compared, gaps) per year {got}"


# ------------------------------------------------------------------ DS7 mutation test
def mutants():
    out = []

    def attr(name, target, key, value, checks):
        state = {}

        def apply(_c):
            state["v"] = getattr(target, key)
            setattr(target, key, value(state["v"]) if callable(value) and not isinstance(value, (int, float)) else value)

        def restore(_c):
            setattr(target, key, state["v"])
        out.append((name, apply, restore, checks))

    def text(name, field, old, new, checks):
        def apply(c):
            src = getattr(c, field)
            if old not in src:
                raise AssertionError(f"anchor not found: {old[:40]}")
            setattr(c, field, src.replace(old, new, 1))
        out.append((name, apply, lambda c: c.reload(), checks))

    attr("guard share 90 % (holds a normal year)", HZ, "CARTO_GUARD_SHARE", 0.90, {"DS1"})
    attr("guard share 60 %", HZ, "CARTO_GUARD_SHARE", 0.60, {"DS1"})
    attr("guard from 2026", HZ, "CARTO_GUARD_FROM", 2026, {"DS1"})
    attr("guard never holds", HZ, "carto_guard", lambda f: (lambda *a, **k: {**f(*a, **k), "retenue": False}), {"DS1"})
    attr("coverage over the new session", HZ, "carto_guard",
         lambda f: (lambda *a, **k: (lambda g: {**g, "couverture": g["retrouvees"] / max(1, g["connues"] + 1)})(f(*a, **k))), {"DS1"})
    attr("wait 5 days", F, "WAIT_DAYS", 5, {"DS2"})
    attr("unread limit 20 %", F, "FICHES_MAX", 0.20, {"DS2"})
    attr("breaker status never read", F, "reader_broken", lambda f: (lambda p: None), {"DS2"})
    attr("any last run is a broken reader", F, "reader_broken", lambda f: (lambda p: {"status": "lecteur_a_revoir", "perdus": {}}), {"DS2"})
    attr("breaker stop never alarms", F, "verdicts",
         lambda f: (lambda m, now: [(n, True if n == "lecteur des fiches Parcoursup" else ok, d) for n, ok, d in f(m, now)]), {"DS2"})
    attr("waiting aids alarm", F, "verdicts",
         lambda f: (lambda m, now: [(n, ok and not (n == "aides officielles" and m.get("aides", ([], []))[1]), d) for n, ok, d in f(m, now)]),
         {"DS2"})
    attr("an API outage alarms", F, "verdicts",
         lambda f: (lambda m, now: [(n, ok and not (m.get("archive") is None and n.startswith("taille")), d) for n, ok, d in f(m, now)]),
         {"DS2"})
    attr("whole input folders again", F, "INPUT_PATHS", ("data/rapports/harvest", "data/fiches", "data/jpo", "data/transports",
                                                       "data/aides", "data/rncp"), {"DS2"})
    attr("etat.csv counted as an input", F, "INPUT_PATHS", lambda v: v + ("data/fiches/etat.csv",), {"DS2"})
    attr("timer at the first commit of any kind", F, "waiting_since",
         lambda f: (lambda built, dates: (lambda a: min(a) if a else None)([d for d in dates if d > built] + [built + dt_.timedelta(hours=1)])),
         {"DS2"})
    attr("hors campagne counted", F, "fiches_unread", lambda f: (lambda p, carte=None: (f(p, carte)[0], f(p, carte)[1] + 2)), {"DS2"})
    attr("fiches off the map counted", F, "fiches_unread", lambda f: (lambda p, carte=None: f(p)), {"DS2"})
    attr("a held map never alarms", F, "carte_suivie_ok", lambda f: (lambda g, s: True), {"DS2"})
    attr("a held map always alarms", F, "carte_suivie_ok", lambda f: (lambda g, s: False), {"DS2"})
    attr("the list's session not compared", F, "carte_suivie_ok", lambda f: (lambda g, s: f(g, s and {**s, "session": g["session_nouvelle"]})), {"DS2"})
    attr("a thin list passes", F, "carte_suivie_ok", lambda f: (lambda g, s: f({**g, "seuil": 0.5}, s)), {"DS2"})
    attr("archive alert 5 GB", F, "ARCHIVE_ALERT", 5_000_000_000, {"DS2", "DS3"})
    attr("a new SIES campaign never alarms", F, "verdicts",
         lambda f: (lambda m, now: [(n, True if n == "nouvelle campagne SIES" else ok, d) for n, ok, d in f(m, now)]), {"DS2"})
    attr("SIES unreachable alarms", F, "verdicts",
         lambda f: (lambda m, now: [(n, ok and not (n == "nouvelle campagne SIES" and m.get("sies") is None), d) for n, ok, d in f(m, now)]),
         {"DS2"})
    attr("builds every weekday near 4 GB", F, "BUILD_DAYS", (0, 1, 2, 3, 4), {"DS3"})
    attr("unknown size skips", F, "rythme", lambda f: (lambda size, today: False if size is None else f(size, today)), {"DS3"})
    text("rhythm asked after the fingerprint", "data_wf", "          if [ \"$(python3 scripts/fraicheur.py --rythme",
         "          true\n          if [ \"$(echo build=true # scripts/fraicheur.py --rythme", {"DS3"})
    text("gate after the commit", "data_wf", "      - name: Check the reports, grids and open days on the new warehouse\n        run: python scripts/data_gate.py --db data/suptracker.duckdb\n",
         "", {"DS4"})
    text("gate may fail silently", "data_wf", "        run: python scripts/data_gate.py --db data/suptracker.duckdb",
         "        continue-on-error: true\n        run: python scripts/data_gate.py --db data/suptracker.duckdb", {"DS4"})
    text("timeout 60", "data_wf", "    timeout-minutes: 120", "    timeout-minutes: 60", {"DS4"})
    attr("a red check passes the gate", DG, "run_one",
         lambda f: (lambda name, db: [dict(r, ok=True) for r in f(name, db)]), {"DS4"})
    attr("jpo out of the gate", DG, "GATE", lambda g: tuple(x for x in g if x[0] != "redteam_jpo"), {"DS4"})
    attr("the map out of the gate", DG, "GATE", lambda g: tuple(x for x in g if x[0] != "redteam_carte_entiere"), {"DS4"})
    attr("a held map is never a problem", F, "carte_retenue_problems", lambda f: (lambda *a, **k: []), {"DS8"})
    attr("held map: served count not compared", F, "carte_retenue_problems",
         lambda f: (lambda g, served, n, gf, sh: f(g, served, g.get("connues"), gf, sh)), {"DS8"})
    attr("held map: served session not compared", F, "carte_retenue_problems",
         lambda f: (lambda g, served, n, gf, sh: f(g, g.get("session_precedente"), n, gf, sh)), {"DS8"})
    attr("held map: any coverage may be held", F, "carte_retenue_problems",
         lambda f: (lambda g, served, n, gf, sh: f(g, served, n, gf, 2.0)), {"DS8"})
    attr("held map: any session may be held", F, "carte_retenue_problems",
         lambda f: (lambda g, served, n, gf, sh: f(g, served, n, 0, sh)), {"DS8"})
    attr("one lost call fails again", VG, "live_status", lambda f: (lambda n, e, m: "fail" if e and e < n else f(n, e, m)), {"DS9"})
    attr("a mismatch hidden by lost calls", VG, "live_status", lambda f: (lambda n, e, m: "pass" if m and e else f(n, e, m)), {"DS9"})
    attr("a mismatch under the floor is only « not evaluable »", VG, "live_status",
         lambda f: (lambda n, e, m: f(n, e, 0) if n - e < n / 2 else f(n, e, m)), {"DS9"})
    attr("one mismatch tolerated", VG, "live_status", lambda f: (lambda n, e, m: f(n, e, m if m > 1 else 0)), {"DS9"})
    attr("no floor", VG, "LIVE_FLOOR", 0, {"DS9"})
    attr("floor above what a bad day gives", VG, "LIVE_FLOOR", 0.95, {"DS9"})
    attr("lost calls not counted", VG, "check_taux_live", lambda f: (lambda *a, **k: [{**r, "n_errors": 0} for r in f(*a, **k)]), {"DS9"})
    attr("one round only", VG, "LIVE_PAUSES", (0,), {"DS9"})
    attr("rounds without a pause", VG, "LIVE_PAUSES", (0, 0, 0, 0), {"DS9"})
    attr("no time limit", VG, "LIVE_BUDGET", 10 ** 6, {"DS9"})
    attr("a call may last ten minutes", VG, "LIVE_TIMEOUT", 600, {"DS9"})
    text("lost calls shown as compared", "js", "fmt(r.n_sampled - (r.n_errors || 0))", "fmt(r.n_sampled)", {"DS10"})
    text("a report without lost calls shows no figure", "js", "r.n_sampled - (r.n_errors || 0)", "r.n_sampled - r.n_errors", {"DS10"})
    text("issue never closed", "fresh_wf", "gh issue close", "gh issue view", {"DS5"})
    text("checked before the build", "fresh_wf", 'cron: "23 13 * * *"', 'cron: "23 9 * * *"', {"DS5"})
    text("the workflow commits", "fresh_wf", "      - name: Close the issue when green again",
         "      - name: Record\n        run: git commit -m x\n      - name: Close the issue when green again", {"DS5"})
    return out


@check("DS7 mutation test: every seeded bug in DS1-DS5 and DS8-DS10 is caught by the check it targets")
def ds7(c: Ctx):
    missed, n = [], 0
    for name, apply, restore, targets in mutants():
        n += 1
        try:
            apply(c)
            caught = set()
            for fn in CHECKS:
                key = fn.check_name.split()[0]
                if key in targets:
                    try:
                        ok, _ = fn(c)
                    except Exception:  # noqa: BLE001 - a crash under a mutant counts as caught
                        ok = False
                    if not ok:
                        caught.add(key)
            if caught != targets:
                missed.append((name, sorted(targets - caught)))
        finally:
            restore(c)
    return not missed, f"{n} mutants; missed {missed}"


def run(db: Path | None = None, real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db, real)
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
    a = ap.parse_args()
    res = run(Path(a.db), a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"]))
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        main()
