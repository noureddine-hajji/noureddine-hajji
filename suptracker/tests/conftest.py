"""CI sharding: `--shard i/n` keeps the test FILES of shard i (1-based) of n.

Files are spread by their measured duration (tests/durations.json, seconds per file), heaviest first onto the
lightest shard. A file missing from durations.json still runs: it gets DEFAULT seconds and a shard like any other.
Every shard collects the same files (same command), so the plan is the same on every runner and each file runs in
exactly one shard (tests/test_shards.py checks it). Each CI shard prints a "measured-durations {...}" line (seconds per
file, every phase summed, workers together): the table is refreshed from those lines, each file's MEDIAN over several green runs
(the first file of a shard to need the shared synthetic warehouse also carries its build, a different file each run).
With --shard the controller also prints a "shard-progress <seconds>s start|done <test>" line per test, so a shard the CI
cuts at its time limit says which tests were running. Inside a shard the longest files start first (start_order).
"""
from __future__ import annotations

import json
import re
import os
import sys
import time
from pathlib import Path

try:
    import pytest
except ImportError:   # scripts/tiers.py reads weights() from this file on the CI's plan runner, which has no pytest
    pytest = None

# audit 11, PR 7: a pull request reads no secret, so the tests never have the key of the removed contacts' digests. This one, public,
# matches none of them; the data build checks the real ones (suptracker-data.yml, redteam_public.py --only PB1)
os.environ.setdefault("SUPTRACKER_RETIRES_CLE", "public-key-of-the-tests-never-the-real-one")



def reglages_rendus():
    """One test file at a time: the SUPTRACKER_* settings a red team changes in this process are put back after the file. The files
    share a process in an order that changes with the durations: redteam_offer left the audience count off, and the count's own
    tests then failed or passed with the order (2026-12-26)."""
    avant = {k: v for k, v in os.environ.items() if k.startswith("SUPTRACKER_")}
    yield
    for k in [k for k in os.environ if k.startswith("SUPTRACKER_")]:
        if k not in avant:
            del os.environ[k]
    os.environ.update(avant)


if pytest is not None:
    _reglages = pytest.fixture(scope="module", autouse=True)(reglages_rendus)

DURATIONS = Path(__file__).with_name("durations.json")
DEFAULT = 120.0


_SECONDS: dict[str, float] = {}


def pytest_runtest_logreport(report):
    """Every phase's duration (setup with its module fixtures, call, teardown), summed per test file."""
    f = report.nodeid.split("::")[0]
    _SECONDS[f] = _SECONDS.get(f, 0.0) + (report.duration or 0.0)


_T0 = time.monotonic()
_PROGRESS = {"on": False}


def pytest_configure(config):
    """Progress lines only on the CI's controller process (--shard, not an xdist worker, whose output is captured)."""
    _PROGRESS["on"] = bool(config.getoption("--shard", None)) and not hasattr(config, "workerinput")
    if config.getoption("--shard", None) and hasattr(config.option, "loadscopereorder"):
        config.option.loadscopereorder = False      # xdist hands out the files with the MOST TESTS first: our order stands instead


def _progress(word: str, nodeid: str) -> None:
    """One whole line per test start and end (2026-12-12: shards cut at 45 min had printed nothing, pytest's dots reach the
    CI log only with their newline, so a cut shard never said which file was running). Written to stderr and flushed."""
    if _PROGRESS["on"]:
        sys.stderr.write(f"shard-progress {int(time.monotonic() - _T0):5d}s {word} {nodeid}\n")
        sys.stderr.flush()


def pytest_runtest_logstart(nodeid, location):
    _progress("start", nodeid)


def pytest_runtest_logfinish(nodeid, location):
    _progress("done ", nodeid)


def pytest_terminal_summary(terminalreporter, config):
    """With --shard (the CI): one line of measured seconds per file, read back to refresh tests/durations.json."""
    if config.getoption("--shard", None) and _SECONDS:
        terminalreporter.write_line("measured-durations " + json.dumps({k: round(v) for k, v in sorted(_SECONDS.items())}))


def _forget_warehouse():
    """Drop the app's cached connection and map layer, if the app was imported: the next request reads SUPTRACKER_DB again."""
    api = sys.modules.get("suptracker.api")
    if api is not None:
        api._con.cache_clear()
    carte = sys.modules.get("suptracker.carte")
    if carte is not None:
        carte._COUCHE.clear()
    for nom, garde in (("lps", "_LIGNES"), ("observatoire", "_BUILD")):      # kept once per warehouse: computed again in each file
        module = sys.modules.get(f"suptracker.{nom}")
        if module is not None:
            getattr(module, garde).clear()


def _same_warehouse_per_file():
    """Each test FILE starts and ends with the warehouse it found (CI, 2026-12-08: several red teams set SUPTRACKER_DB and keep
    the app's connection on their warehouse; with --dist loadfile the next file of the same worker read a synthetic warehouse,
    and test_clair / test_lisible failed or passed by shard order)."""
    old = os.environ.get("SUPTRACKER_DB")
    _forget_warehouse()
    yield
    if old is None:
        os.environ.pop("SUPTRACKER_DB", None)
    else:
        os.environ["SUPTRACKER_DB"] = old
    _forget_warehouse()


if pytest is not None:
    _same_warehouse_per_file = pytest.fixture(autouse=True, scope="module")(_same_warehouse_per_file)


def pytest_addoption(parser):
    parser.addoption("--shard", default=None, help="i/n: run only the test files of shard i of n")


def weights() -> dict[str, float]:
    try:
        return {k: float(v) for k, v in json.loads(DURATIONS.read_text()).items()}
    except (OSError, ValueError):
        return {}


def split_group(f: str) -> str | None:
    """The parts of one split red team (test_<x>_mutants_<i>.py) vary together from run to run (robustesse_mutants_2: 564 to
    1,800 s): two on one runner sent shard 6 past 45 min on PR #212. They never share a shard while another shard is free."""
    m = re.match(r"(.*_mutants)_\d+\.py$", Path(f).name)
    return m.group(1) if m else None


def plan(files, n: int, w: dict[str, float] | None = None) -> dict[str, int]:
    """file -> shard index (0-based). Longest first onto the least loaded shard; ties broken by name and index. The parts
    of one split red team go to different shards (split_group)."""
    w = weights() if w is None else w
    loads, out, taken = [0.0] * n, {}, {}
    for f in sorted(set(files), key=lambda f: (-w.get(f, DEFAULT), f)):
        g = split_group(f)
        free = [i for i in range(n) if i not in taken.get(g, set())] if g else list(range(n))
        k = min(free or range(n), key=lambda i: (loads[i], i))
        out[f] = k
        loads[k] += w.get(f, DEFAULT)
        if g:
            taken.setdefault(g, set()).add(k)
    return out


def start_order(files, w: dict[str, float] | None = None, workers: int | None = None) -> list[str]:
    """The order a shard starts its files in: longest first, the shortest ones right behind the first of each worker. Without it
    xdist started the files with the most TESTS first (a 15-minute file of one test began at minute 35), and it always queues a
    second file behind the running one: the second longest waited behind the longest. Both cut PR #296 at 45 min (2026-12-23)."""
    w = weights() if w is None else w
    n = workers or os.cpu_count() or 1
    s = sorted(set(files), key=lambda f: (-w.get(f, DEFAULT), f))
    return s[:n] + s[-n:] + s[n:-n] if len(s) > 2 * n else s


def parse(spec: str) -> tuple[int, int]:
    i, n = (int(x) for x in spec.split("/"))
    if not 1 <= i <= n:
        raise ValueError(f"--shard {spec}: expected i/n with 1 <= i <= n")
    return i, n


def pytest_collection_modifyitems(config, items):
    spec = config.getoption("--shard")
    if not spec:
        return
    i, n = parse(spec)
    files = [it.nodeid.split("::")[0] for it in items]
    where = plan(files, n)
    keep = [it for it, f in zip(items, files) if where[f] == i - 1]
    drop = [it for it, f in zip(items, files) if where[f] != i - 1]
    rank = {f: k for k, f in enumerate(start_order(f for f in files if where[f] == i - 1))}
    keep.sort(key=lambda it: rank[it.nodeid.split("::")[0]])      # stable: a file's own order is kept
    if drop:
        config.hook.pytest_deselected(items=drop)
    items[:] = keep
