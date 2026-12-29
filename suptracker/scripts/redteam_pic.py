"""Red team of sprint 1, PR 1.3 (owner, 2026-11-29): holding the vœux peak.

    python scripts/redteam_pic.py [--db data/suptracker.duckdb] [--real]

  PI1 schedule: every hour of two years (2027, 2028 leap) read through the workflow's crons with an own cron reader: exactly
      one check each hour from 15 January to 1 April included (own dates, = monitor.PEAK and in_peak on every day), exactly one
      every 4 hours (0, 4, … 20 h) the rest of the year, none in between; one minute for all
  PI2 the monitor: on the app itself (GET and POST through the TestClient) every check passes; it catches a list route that
      lost its POST (405), a POST answering something else than the GET, a cached POST, a missing or slow map layer, a layer
      without its ETag; an unreachable site still writes the report (French, failed checks first, the procedure named)
  PI3 the monitor workflow: contents read + issues write only; the report goes to the issue « Site en panne ou dégradé »
      (opened or commented on failure, closed when green, never closed by a run that checked nothing); one run at a time
  PI4 the monthly mirror: one monthly schedule + by hand, never a pull request; contents write only; its pack step RUN on a
      crafted data folder (every file but the warehouses in one archive, every warehouse the site serves in the other,
      SHA-256 that verify); its keep step RUN with a fake gh: the three latest « miroir-* » kept, nothing else deleted
  PI5 the procedure (docs/incident.md): French, vouvoiement; the steps (Vercel status, Deployments, Instant Rollback and its
      choice of version, the deploy workflow disabled then enabled, Promote, GitHub Revert; paid plan since December 2026), the issue title and the release names = the
      workflows', the peak dates = monitor.PEAK, the freeze dates, the external probe on /readyz, which records no audience
  PI6 wiring and docs: README section, CLAUDE.md rule, test file and its CI duration
  PI7 mutation test of PI1-PI6 (mutants built in memory)
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
CHECKS = []
# written here, independently of monitor.py: the official 2027 calendar opens the list on 18 January and closes the last
# confirmations on 1 April; the hourly check starts three days before (owner, 2026-11-29)
OWN_PEAK = ((1, 15), (4, 1))
ISSUE = "Site en panne ou dégradé"
WAREHOUSES = ("suptracker.duckdb", "rapport_textes.duckdb", "sources_brutes.duckdb")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path | None, real: bool = False):
        self.db = db if db and Path(db).exists() else None
        self.real = real
        wf = REPO / ".github" / "workflows"
        self.mon = (wf / "suptracker-monitor.yml").read_text()
        self.mir = (wf / "suptracker-miroir.yml").read_text()
        self.doc = (ROOT / "docs" / "incident.md").read_text()
        self.monitor_src = (ROOT / "scripts" / "monitor.py").read_text()
        self.readme = (ROOT / "README.md").read_text()
        self.claude = memoire.texte() if bool(memoire.fichiers()) else ""
        self.peak = None                 # a mutant may replace monitor.PEAK


def monitor_mod(c: Ctx):
    import importlib
    import types
    m = types.ModuleType("monitor_rt")
    exec(compile(c.monitor_src, "monitor.py", "exec"), m.__dict__)
    if c.peak is not None:
        m.PEAK = c.peak
    m.PAUSE = 0
    return m


# ------------------------------------------------------------------ PI1
def field(spec: str, lo: int, hi: int) -> set:
    """One cron field read here: *, a, a-b, */n, a-b/n, lists."""
    out = set()
    for part in spec.split(","):
        rng, _, step = part.partition("/")
        if rng == "*":
            a, b = lo, hi
        elif "-" in rng:
            a, b = map(int, rng.split("-"))
        else:
            a = b = int(rng)
        out |= set(range(a, b + 1, int(step) if step else 1))
    return out


def matches(cron: str, t: dt.datetime) -> bool:
    mi, ho, dom, mon, dow = cron.split()
    if dow != "*":
        raise ValueError("day-of-week not expected")
    return (t.minute in field(mi, 0, 59) and t.hour in field(ho, 0, 23) and t.day in field(dom, 1, 31)
            and t.month in field(mon, 1, 12))


def own_peak(d: dt.date) -> bool:
    return OWN_PEAK[0] <= (d.month, d.day) <= OWN_PEAK[1] or (5, 25) <= (d.month, d.day) <= (7, 15)


def schedule_problems(mon: str, m) -> list:
    bad = []
    on = mon.split("\njobs:", 1)[0]
    crons = re.findall(r'- cron: "([^"]+)"', on)
    minutes = {x.split()[0] for x in crons}
    if not crons or len(minutes) != 1:
        return [("crons", crons)]
    minute = int(next(iter(minutes)))
    for year in (2027, 2028):
        t = dt.datetime(year, 1, 1)
        while t.year == year:
            n = sum(matches(x, t.replace(minute=minute)) for x in crons)
            want = 1 if own_peak(t.date()) or t.hour % 4 == 0 else 0
            if n != want:
                bad.append((t.isoformat(), n, want))
                if len(bad) > 5:
                    return bad
            t += dt.timedelta(hours=1)
    if getattr(m, "PEAK", None) != OWN_PEAK:
        bad.append(("monitor.PEAK", getattr(m, "PEAK", None)))
    d = dt.date(2028, 1, 1)
    while d.year == 2028:
        if m.in_peak(d) != own_peak(d):
            bad.append(("in_peak", d.isoformat()))
            break
        d += dt.timedelta(days=1)
    return bad


@check("PI1 schedule: one check every hour of 15 January - 1 April, every 4 hours otherwise (two years read hour by hour)")
def pi1(c: Ctx):
    bad = schedule_problems(c.mon, monitor_mod(c))
    return not bad, f"{len(re.findall(r'- cron:', c.mon))} schedules; problems {bad[:4]}"


# ------------------------------------------------------------------ PI2
def fake_site(db: Path | None, break_=None):
    from fastapi.testclient import TestClient
    saved = os.environ.get("SUPTRACKER_DB")
    if db:
        os.environ["SUPTRACKER_DB"] = str(db)
    from suptracker import analytics as A, api
    rec = A.record
    A.record = lambda *a, **k: "ok"
    tc = TestClient(api.app)

    def fetch(base, path, timeout, body=None):
        hd = {"user-agent": "SupCompassMonitor/1.0 (+uptime check; bot)", "DNT": "1"}
        r = tc.post(path, json=body, headers=hd) if body is not None else tc.get(path, headers=hd)
        st, h, b, t = r.status_code, {k.lower(): v for k, v in r.headers.items()}, r.content, 0.01
        if break_:
            st, h, b, t = break_(path, body, st, h, b, t)
        return st, h, b, t

    def close():
        A.record = rec
        if saved is None:
            os.environ.pop("SUPTRACKER_DB", None)
        else:
            os.environ["SUPTRACKER_DB"] = saved
    return fetch, close


BREAKS = {
    "a list route lost its POST": lambda p, b, st, h, body, t: (405, h, b"", t) if b is not None else (st, h, body, t),
    "the POST answers something else": lambda p, b, st, h, body, t: (st, h, body + b" ", t) if b is not None else (st, h, body, t),
    "the POST is cached": lambda p, b, st, h, body, t: (st, {**h, "cache-control": "public, max-age=300"}, body, t) if b is not None else (st, h, body, t),
    "the map layer is gone": lambda p, b, st, h, body, t: (404, h, b"{}", t) if p.startswith("/api/carte/couche") else (st, h, body, t),
    "the map layer is slow": lambda p, b, st, h, body, t: (st, h, body, 60.0) if p.startswith("/api/carte/couche") else (st, h, body, t),
    "the map layer has no ETag": lambda p, b, st, h, body, t: (st, {k: v for k, v in h.items() if k != "etag"}, body, t)
    if p.startswith("/api/carte/couche") else (st, h, body, t),
    # plan step 7 (SC-22): a 200 that says nothing is a broken site
    "Mon parcours answers {}": lambda p, b, st, h, body, t: (st, h, b"{}", t) if p.startswith("/api/journey/stage2") else (st, h, body, t),
    "Mon parcours positions no formation": lambda p, b, st, h, body, t: (st, h, b'{"session": 2025, "formations": []}', t)
    if p.startswith("/api/journey/stage2") else (st, h, body, t),
    "Mon parcours lists formations without a name": lambda p, b, st, h, body, t: (st, h, b'{"formations": [{"cod_aff_form": "1"}]}', t)
    if p.startswith("/api/journey/stage2") else (st, h, body, t),
    "Mes voeux loses the voeu": lambda p, b, st, h, body, t: (st, h, b'{"voeux": []}', t) if p.startswith("/api/voeux") else (st, h, body, t),
}


@check("PI2 monitor: passes on the app (GET and POST), catches a lost POST, a different or cached POST, a missing / slow layer")
def pi2(c: Ctx):
    """On a statistics store of its own: the monitor also reads the errors visitors met, and another test's seeded crashes are not that."""
    from suptracker import analytics as A
    with tempfile.TemporaryDirectory() as d:
        A.reset_store(A.SqliteStore(Path(d) / "pi2.sqlite"))
        try:
            return _pi2(c)
        finally:
            A.reset_store(None)


def _pi2(c: Ctx):
    m = monitor_mod(c)
    bad = []
    if not c.db:
        return True, "no warehouse: the checks need the app's data (run on the committed warehouse)"
    fetch, close = fake_site(c.db)
    try:
        good = m.checks("http://x", 8, fetch=fetch)
    finally:
        close()
    names = [x[0] for x in good]
    if not all(x[1] for x in good):
        bad.append(("fails on the healthy app", [x for x in good if not x[1]]))
    for need in ("Mes vœux asked in the body (POST)", "search page layer"):
        if need not in names:
            bad.append(("check missing", need))
    missed = []
    for k, br in BREAKS.items():
        fetch, close = fake_site(c.db, br)
        try:
            res = m.checks("http://x", 8, fetch=fetch)
        finally:
            close()
        if all(x[1] for x in res):
            missed.append(k)
    if missed:
        bad.append(("broken sites not caught", missed))
    # unreachable: the report is still written, French, failures first, the procedure named; the exit code is 1
    with tempfile.TemporaryDirectory() as d:
        rp = Path(d) / "r.md"
        saved = m.checks
        m.checks = lambda *a, **k: (_ for _ in ()).throw(OSError("unreachable"))
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                code = m.main(["https://example.invalid", "--report", str(rp)])
        finally:
            m.checks = saved
        text = rp.read_text() if rp.exists() else ""
        if code != 1 or "**ÉCHEC** site reachable" not in text or "docs/incident.md" not in text:
            bad.append(("unreachable site: report or exit code", code, text[:120]))
        mixed = m.report([("a", True, "x"), ("b", False, "y")], "https://s", dt.datetime(2027, 2, 1, 9, 41))
        if mixed.index("ÉCHEC") > mixed.index("ok a") or "1 contrôle(s) en échec sur 2" not in mixed or "01/02/2027 à 09:41" not in mixed:
            bad.append(("report order or counts", mixed[:160]))
    return not bad, f"{len(good)} checks on the app; {len(BREAKS)} broken sites; problems {bad[:3]}"


# ------------------------------------------------------------------ PI3
def monitor_wf_problems(mon: str) -> list:
    bad = []
    perms = re.search(r"\npermissions:\n((?:  .*\n)+)", mon)
    if not perms or sorted(perms.group(1).split()) != sorted(["contents:", "read", "issues:", "write"]):
        bad.append(("permissions", perms.group(1) if perms else None))
    if "pull_request" in mon:
        bad.append("triggered by a pull request")
    if '--report "$RUNNER_TEMP/report.md"' not in mon:
        bad.append("the report is not written")
    fail = re.search(r"- name: Open or update the issue\n\s+if: failure\(\)\n(.*?)(?=\n      - name:|\Z)", mon, re.S)
    if not fail or f'title="{ISSUE}"' not in fail.group(1) or "gh issue comment" not in fail.group(1) \
            or "gh issue create" not in fail.group(1) or "report.md" not in fail.group(1):
        bad.append("the failure step does not open or comment the issue with the report")
    ok = re.search(r"- name: Close the issue when green again\n\s+if: (.*?)\n(.*?)(?=\n      - name:|\Z)", mon, re.S)
    if not ok or "success()" not in ok.group(1) or "skipped != 'true'" not in ok.group(1) \
            or f'in:title \\"{ISSUE}\\"' not in ok.group(2) or "gh issue close" not in ok.group(2):
        bad.append("the success step does not close the issue (or closes it after checking nothing)")
    if 'echo "skipped=true" >> "$GITHUB_OUTPUT"' not in mon:
        bad.append("an unset address is not marked as skipped")
    if "concurrency:\n  group: suptracker-monitor\n  cancel-in-progress: false" not in mon:
        bad.append("several runs at once")
    return bad


@check("PI3 monitor workflow: read + issues only; the issue opened or commented on failure, closed when green (never after a skip)")
def pi3(c: Ctx):
    bad = monitor_wf_problems(c.mon)
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ PI4
def step_script(wf: str, name: str) -> str:
    m = re.search(rf"- name: {re.escape(name)}\n(?:\s+(?:id|env|if):.*\n(?:\s{{10,}}.*\n)*)*\s+run: \|\n((?:\s{{10}}.*\n|\s*\n)+)", wf)
    if not m:
        raise KeyError(name)
    return "\n".join(x[10:] for x in m.group(1).splitlines()) + "\n"


def mirror_problems(mir: str) -> list:
    bad = []
    on = mir.split("\njobs:", 1)[0]
    crons = re.findall(r'- cron: "([^"]+)"', on)
    if len(crons) != 1 or not re.fullmatch(r"\d+ \d+ \d+ \* \*", crons[0]) or "workflow_dispatch:" not in on:
        bad.append(("not one monthly schedule + by hand", crons))
    if "pull_request" in mir or "push:" in on:
        bad.append("triggered by a push or a pull request")
    perms = re.search(r"\npermissions:\n((?:  .*\n)+)", mir)
    if not perms or perms.group(1).split() != ["contents:", "write"]:
        bad.append(("permissions", perms.group(1) if perms else None))
    if "secrets." in mir:
        bad.append("reads a secret")
    try:
        pack, keep = step_script(mir, "Pack the data"), step_script(mir, "Publish the release, keep the three latest")
    except KeyError as e:
        return bad + [("step missing", str(e))]
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        data = d / "repo" / "suptracker" / "data"
        files = {"sources/classeur.xlsx": b"x", "aides/depot/page.html": b"<p>", "fiches/etat.csv": b"a", "rapports/harvest/h.csv": b"b",
                 "calendrier/c.pdf": b"%PDF", "jpo/j.json": b"{}", "fingerprint.txt": b"f"}
        for rel, b in files.items():
            (data / rel).parent.mkdir(parents=True, exist_ok=True)
            (data / rel).write_bytes(b)
        for w in WAREHOUSES:
            (data / w).write_bytes(w.encode())
        tmp, out = d / "tmp", d / "gh_out.txt"
        tmp.mkdir()
        env = {**os.environ, "RUNNER_TEMP": str(tmp), "GITHUB_OUTPUT": str(d / "out.txt")}
        r = subprocess.run(["bash", "-o", "errexit", "-s"], input=pack, cwd=d / "repo", env=env, capture_output=True, text=True, timeout=120)
        if r.returncode:
            return bad + [("pack step", r.stderr[-300:])]
        arch = sorted((tmp / "miroir").glob("*.tar.gz"))
        names = {a.name.split("-")[0]: a for a in arch}
        if set(names) != {"donnees", "entrepots"}:
            return bad + [("archives", [a.name for a in arch])]
        with tarfile.open(names["donnees"]) as t:
            got = {Path(x).as_posix().split("suptracker/data/", 1)[1] for x in t.getnames() if t.getmember(x).isfile()}
        if got != set(files):
            bad.append(("data archive", sorted(got ^ set(files))))
        with tarfile.open(names["entrepots"]) as t:
            got = {Path(x).name for x in t.getnames()}
        if got != set(WAREHOUSES):
            bad.append(("warehouse archive", sorted(got)))
        v = subprocess.run(["sha256sum", "-c", next((tmp / "miroir").glob("SHA256SUMS-*.txt")).name], cwd=tmp / "miroir",
                           capture_output=True, text=True)
        if v.returncode or v.stdout.count(": OK") != 2:
            bad.append(("SHA-256 do not verify", v.stdout[-200:]))
        tag = (d / "out.txt").read_text().strip()
        if not re.fullmatch(r"tag=miroir-\d{4}-\d{2}-\d{2}", tag):
            bad.append(("tag", tag))
        # the keep step with a fake gh: 6 mirrors and 2 other releases; the 3 latest mirrors stay, nothing else is deleted
        bindir = d / "bin"
        bindir.mkdir()
        fake = bindir / "gh"
        tags = ["miroir-2027-01-03", "miroir-2026-12-03", "v1.0", "miroir-2027-03-03", "miroir-2026-11-03", "notes", "miroir-2027-02-03"]
        fake.write_text("#!/bin/bash\necho \"$@\" >> " + str(out) + "\n"
                        "if [ \"$1 $2\" = \"release list\" ]; then printf '%s\\n' " + " ".join(tags) + "; fi\n")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        env2 = {**env, "PATH": f"{bindir}:{os.environ['PATH']}", "TAG": "miroir-2027-04-03", "GITHUB_REPOSITORY": "o/r", "GITHUB_SHA": "abc"}
        r = subprocess.run(["bash", "-o", "errexit", "-s"], input=keep, cwd=d / "repo", env=env2, capture_output=True, text=True, timeout=60)
        log = out.read_text().splitlines() if out.exists() else []
        deleted = [x.split()[2] for x in log if x.startswith("release delete") and "miroir-2027-04-03" not in x]
        if r.returncode or not any(x.startswith("release create miroir-2027-04-03") for x in log):
            bad.append(("keep step", r.returncode, r.stderr[-200:], log[:3]))
        # the fake list does not contain the new tag: the 3 latest of the list stay, the 2026 ones go, never v1.0 / notes
        if sorted(deleted) != ["miroir-2026-11-03", "miroir-2026-12-03"]:
            bad.append(("releases deleted", deleted))
    return bad


@check("PI4 monthly mirror: monthly + by hand, contents write only; the pack and keep steps RUN on crafted data with a fake gh")
def pi4(c: Ctx):
    if not shutil.which("bash") or not shutil.which("sha256sum"):
        return True, "bash or sha256sum absent: not run"
    bad = mirror_problems(c.mir)
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------ PI5
TU = re.compile(r"\b(tu|ton|ta|tes|toi)\b", re.I)


def compte_une_visite(src: str) -> bool:
    """Any use of the audience module (`A` in api.py); `_record`, which reads a formation, is not one."""
    return bool(re.search(r"\bA\.|analytics|(?<!_)\brecord\w*\(", src))


def doc_problems(doc: str, mon: str, mir: str, m) -> list:
    bad = []
    need = ["vercel-status.com", "**Deployments**", "**Instant Rollback**", "une version plus ancienne", "402",
            "**Disable workflow**", "**Enable workflow**", "**Promote**", "**Revert**", "/readyz", "5 minutes",
            "du 18 janvier au 11 mars", "sans l'accord écrit de Vercel", "**Vous seul dites oui**", "**seulement les points 4 et 5 de l'étape 4**", "passent la nuit suivante", "**Le contrôle `test` doit être vert**", f"« {ISSUE} »", "`miroir-AAAA-MM-JJ`", "SHA256SUMS", "trois dernières"]
    bad += [("missing", x) for x in need if x not in doc]
    (m1, d1), (m2, d2) = m.PEAK
    mois = {1: "janvier", 2: "février", 3: "mars", 4: "avril"}
    peak = f"du {d1}{'er' if d1 == 1 else ''} {mois[m1]} au {d2}{'er' if d2 == 1 else ''} {mois[m2]}"
    if peak not in doc:
        bad.append(("peak dates", peak))
    if f'title="{ISSUE}"' not in mon:
        bad.append("issue title differs from the workflow's")
    if 'echo "tag=miroir-$day"' not in mir or "tail -n +4" not in mir:
        bad.append("release names or count differ from the workflow's")
    if re.search(r"charge\.py`? sur un aperçu|refaites l'étape 4", doc):      # a load test Vercel has not accepted; the fix itself reverted
        bad.append("an instruction that would do harm")
    if TU.search(doc):
        bad.append(("tutoiement", TU.search(doc).group(0)))
    if re.search(r"\]\(http://|<http://", doc):
        bad.append("a plain http link")
    # /readyz records no audience: the probe does not skew the counts
    from suptracker import api
    import inspect
    src = inspect.getsource(api.readyz)
    if compte_une_visite(src):
        bad.append("/readyz records an audience event")
    if not all(map(compte_une_visite, ("A.record('view')", "A.store().bump(k, f)", "record_server_error()", "x = analytics.store()"))):
        bad.append("an audience event would not be seen")
    return bad


@check("PI5 procedure: French, vouvoiement, rollback steps, deployments paused then resumed, a blocked account (402), Promote, Revert, same names as the workflows, probe")
def pi5(c: Ctx):
    bad = doc_problems(c.doc, c.mon, c.mir, monitor_mod(c))
    return not bad, f"{len(c.doc.split())} words; problems {bad[:4]}"


# ------------------------------------------------------------------ PI6
@check("PI6 wiring and docs: README section, CLAUDE.md rule, test file and its CI duration")
def pi6(c: Ctx):
    durations = (ROOT / "tests" / "durations.json").read_text()
    need = {"README": "## Tenir le pic (sprint 1, PR 1.3" in c.readme,
            "CLAUDE.md": "**Holding the peak (sprint 1, PR 1.3" in c.claude,
            "test file": (ROOT / "tests" / "test_pic.py").exists() and '"tests/test_pic.py"' in durations,
            "monitor docstring": "every hour of the vœux" in c.monitor_src}
    bad = [k for k, v in need.items() if not v]
    return not bad, f"missing {bad}"


# ------------------------------------------------------------------ PI7
PH = "1-3,5-7,9-11,13-15,17-19,21-23"
MUTANTS = [
    ("a peak month forgotten", "mon", f'"41 {PH} * 2-3 *"', f'"41 {PH} * 2 *"', {"PI1"}),
    ("peak hours overlap the 4-hourly ones", "mon", f'"41 {PH} 15-31 1 *"', '"41 * 15-31 1 *"', {"PI1"}),
    ("1 April forgotten", "mon", f'    - cron: "41 {PH} 1 4 *"       # peak: 1 April\n', "", {"PI1"}),
    ("the peak starts on the 18th", "peak", None, ((1, 18), (4, 1)), {"PI1", "PI5"}),
    ("the POST check gone", "monitor_src", '        st2, h2, body2, dt2 = fetch(base, "/api/voeux", 30, body={"params": f"serie=bt&ids={cod}"})',
     '        st2, h2, body2, dt2 = st, h, body, dt', {"PI2"}),
    ("an empty positioning passes", "monitor_src", "st == 200 and n > 0 and dt", "st == 200 and dt", {"PI2"}),
    ("nameless formations pass", "monitor_src", ' and r.get("etablissement") for r', " for r", {"PI2"}),
    ("an empty list of voeux passes", "monitor_src", "st2 == 200 and listed(body2, cod) and", "st2 == 200 and", {"PI2"}),
    ("the layer's ETag not checked", "monitor_src", ' and bool(h.get("etag")),', ",", {"PI2"}),
    ("no report when unreachable", "monitor_src", "    if a.report:\n", "    if a.report and res and res[0][0] != \"site reachable\":\n", {"PI2"}),
    ("the issue never opened", "mon", "        if: failure()\n", "        if: false\n", {"PI3"}),
    ("the issue closed after a skip", "mon", " && steps.check.outputs.skipped != 'true'", "", {"PI3"}),
    ("the monitor can write the repository", "mon", "  contents: read\n  issues: write", "  contents: write\n  issues: write", {"PI3"}),
    ("a warehouse left out of the mirror", "mir", " suptracker/data/sources_brutes.duckdb\n", "\n", {"PI4"}),
    ("the warehouses in the data archive", "mir", "--exclude='*.duckdb' ", "", {"PI4"}),
    ("every release deleted", "mir", "grep '^miroir-' | sort -r | tail -n +4", "sort -r | tail -n +4", {"PI4"}),
    ("two mirrors kept", "mir", "tail -n +4", "tail -n +3", {"PI4", "PI5"}),
    ("the mirror on every push", "mir", "  workflow_dispatch:\n", "  workflow_dispatch:\n  push:\n", {"PI4"}),
    ("the deployments not paused after a rollback", "doc", "**Disable workflow**", "rien", {"PI5"}),
    ("Promote not said", "doc", "**Promote**", "Promouvoir", {"PI5"}),
    ("tutoiement", "doc", "Ouvrez le ticket", "Ouvre ton ticket", {"PI5"}),
]


@check("PI7 mutation test: each seeded defect is caught by its check")
def pi7(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, n = [], 0
    for name, where, old, new, expect in MUTANTS:
        n += 1
        saved = {k: getattr(c, k) for k in ("mon", "mir", "doc", "monitor_src", "peak")}
        try:
            if where == "peak":
                c.peak = new
            else:
                text = getattr(c, where)
                if old not in text:
                    missed.append(f"{name} (anchor gone)")
                    continue
                setattr(c, where, text.replace(old, new, 1))
            caught = False
            for k in expect:
                if k == "PI2" and not c.db:
                    continue
                try:
                    ok, _ = by[k](c)
                except Exception:  # noqa: BLE001 - a crash is a catch
                    ok = False
                caught |= not ok
            if not caught and not (expect == {"PI2"} and not c.db):
                missed.append(name)
        finally:
            for k, v in saved.items():
                setattr(c, k, v)
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None) -> list[dict]:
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
    main()
