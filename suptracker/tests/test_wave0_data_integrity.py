"""Wave 0 PR 1: data fingerprint parity, degraded live verification, and post-rebase push precheck (P0-1 + SC-23)."""
from __future__ import annotations

import importlib
import os
import re
import subprocess
import sys
from pathlib import Path

import duckdb
import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

verify = importlib.import_module("verify_ground_truth")


def _harvest_paths(script_text: str) -> list[str]:
    block = script_text.split("git ls-files -s --", 1)[1].split("cut ", 1)[0]
    return [tok for tok in block.replace("\\", " ").split() if tok.startswith("data/")]


def _mini_db(path: Path) -> Path:
    con = duckdb.connect(str(path))
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.formation_year (session INT, cod_aff_form VARCHAR, taux_acces_ens DOUBLE)")
    for y in verify.config.YEARS:
        con.execute("INSERT INTO core.formation_year VALUES (?, '1100', 55.0), (?, '1101', 72.0)", [y, y])
    con.close()
    return path


def _stub_non_live(monkeypatch):
    monkeypatch.setattr(verify, "check_identities", lambda con, raw: [])
    monkeypatch.setattr(verify, "check_taux_raw", lambda con, raw: [])
    monkeypatch.setattr(verify, "check_bounds", lambda con: [])
    monkeypatch.setattr(verify, "check_structure", lambda con: [])
    monkeypatch.setattr(verify, "continuity_report", lambda con: [])
    monkeypatch.setattr(verify, "check_timing", lambda con: [])
    monkeypatch.setattr(verify, "check_offer_attributes", lambda con: [])
    monkeypatch.setattr(verify.time, "sleep", lambda s: None)          # the pauses between two rounds of calls (their length: DS9)


def test_data_workflow_fingerprint_covers_every_harvest_input():
    """Every path hashed by scripts/harvest_fingerprint.sh must also be hashed by suptracker-data.yml's fp= line."""
    hfp = (ROOT / "scripts" / "harvest_fingerprint.sh").read_text(encoding="utf-8")
    wf = (REPO / ".github" / "workflows" / "suptracker-data.yml").read_text(encoding="utf-8")
    fp_line = next((line for line in wf.splitlines() if "git ls-files -s -- $inputs" in line and "data/sources" in line), "")
    assert fp_line, "fp= git ls-files line not found in suptracker-data.yml"

    harvest_paths = _harvest_paths(hfp)
    assert len(harvest_paths) >= 15
    missing = [p for p in harvest_paths if p not in fp_line]
    assert not missing, f"harvest inputs missing from suptracker-data.yml fp=: {missing}"

    for cut_line in re.findall(r"cut -d, -f[\d,]+ data/\S+ 2>/dev/null \|\| true", hfp):
        assert cut_line in fp_line, f"status projection missing from suptracker-data.yml fp=: {cut_line}"

    assert "GIT_PUSH_PRECHECK" in wf
    assert 'bash scripts/git_push_retry.sh "$GITHUB_REF_NAME"' in wf


def test_verify_ground_truth_all_live_timeouts_degraded_and_strict_fails(tmp_path, monkeypatch):
    """Simulated live timeouts must yield overall=DEGRADED and exit 1 under --strict (SC-23)."""
    db = _mini_db(tmp_path / "w.duckdb")
    _stub_non_live(monkeypatch)

    def always_timeout(*args, **kwargs):
        raise httpx.ReadTimeout("simulated upstream timeout")

    monkeypatch.setattr(httpx, "get", always_timeout)
    rep = verify.run(db, tmp_path, live=2)
    assert rep["taux_live"] and all(r["status"] == "not_evaluable" for r in rep["taux_live"])
    assert rep["overall"] == "DEGRADED"
    assert rep["n_degraded_checks"] == len(rep["taux_live"])
    assert verify.main(["--db", str(db), "--raw-dir", str(tmp_path), "--out", str(tmp_path / "v"), "--live", "2", "--strict"]) == 1


def test_verify_ground_truth_transient_timeout_recovers_on_retry(tmp_path, monkeypatch):
    """A single transient network timeout retries once and passes when the second attempt matches."""
    db = _mini_db(tmp_path / "w.duckdb")
    _stub_non_live(monkeypatch)
    seen = set()

    class FakeResp:
        def __init__(self, payload):
            self._payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self._payload

    def flaky_get(url, timeout=30, params=None):
        cod = re.search(r'"([^"]+)"', params["where"]).group(1)
        key = (url, cod)
        if key not in seen:
            seen.add(key)
            raise httpx.ReadTimeout("first attempt blip")
        val = 55.0 if cod == "1100" else 72.0
        return FakeResp({"results": [{"cod_aff_form": cod, "taux_acces_ens": val}]})

    monkeypatch.setattr(httpx, "get", flaky_get)
    rep = verify.run(db, tmp_path, live=1)
    assert rep["overall"] == "PASS"
    assert rep["n_degraded_checks"] == 0
    assert all(r["status"] == "pass" for r in rep["taux_live"])


def test_verify_ground_truth_mismatch_stays_fail(tmp_path, monkeypatch):
    """An actual live mismatch yields overall=FAIL (never downgraded to DEGRADED)."""
    db = _mini_db(tmp_path / "w.duckdb")
    _stub_non_live(monkeypatch)

    class FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {"results": [{"cod_aff_form": "1100", "taux_acces_ens": 99.0}]}

    monkeypatch.setattr(httpx, "get", lambda *a, **kw: FakeResp())
    rep = verify.run(db, tmp_path, live=1)
    assert rep["overall"] == "FAIL"
    assert verify.main(["--db", str(db), "--raw-dir", str(tmp_path), "--out", str(tmp_path / "v"), "--live", "1", "--strict"]) == 1


@pytest.mark.parametrize("lost,wrong,overall,code,errors", [
    ({"1100"}, set(), "PASS", 0, [1, 0, 0, 0]),                        # 30 December 2026: one call of the sample without an answer
    ({"1100", "1101"}, set(), "DEGRADED", 1, [2, 0, 0, 0]),            # a year without any answer proves nothing
    (set(), {"1101"}, "FAIL", 1, [0, 0, 0, 0]),
    ({"1100"}, {"1101"}, "FAIL", 1, [1, 0, 0, 0]),                     # a lost call never hides a mismatch
])
def test_verify_ground_truth_lost_calls_and_mismatches_of_one_year(tmp_path, monkeypatch, lost, wrong, overall, code, errors):
    """What happens to the calls of the first year, the three others answering right: the report says and counts every lost call."""
    db = _mini_db(tmp_path / "w.duckdb")
    _stub_non_live(monkeypatch)
    first = verify.config.records_url("premiere")
    ids = {y: "premiere" if y == verify.config.YEARS[0] else f"annee-{y}" for y in verify.config.YEARS}
    from suptracker import ingest
    monkeypatch.setattr(ingest, "load_manifest", lambda: {d.key: {"ods_id": ids[d.year]} for d in verify.config.DATASETS if d.kind == "voeux" and d.year in ids})

    class FakeResp:
        def __init__(self, rows):
            self.rows = rows

        def raise_for_status(self):
            return None

        def json(self):
            return {"results": self.rows}

    def get(url, timeout=None, params=None):
        cod = re.search(r'"([^"]+)"', params["where"]).group(1)
        if url == first and cod in lost:
            raise httpx.ConnectTimeout("no answer")
        good = 55.0 if cod == "1100" else 72.0
        return FakeResp([{"cod_aff_form": cod, "taux_acces_ens": good + (1 if url == first and cod in wrong else 0)}])

    monkeypatch.setattr(httpx, "get", get)
    rep = verify.run(db, tmp_path, live=2)
    assert (rep["overall"], [r["n_errors"] for r in rep["taux_live"]]) == (overall, errors)
    assert (rep["n_degraded_checks"] > 0) == bool(lost)
    out = tmp_path / "v"
    assert verify.main(["--db", str(db), "--raw-dir", str(tmp_path), "--out", str(out), "--live", "2", "--strict"]) == code
    assert (f"{len(lost)} of 8 calls got no answer" in (out / "verification.md").read_text()) == bool(lost)


def _git(cwd: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@e", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@e"}
    return subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, check=True).stdout.strip()


def test_git_push_retry_aborts_when_precheck_fails_after_rebase(tmp_path):
    """If another workflow changed build inputs before rebase, GIT_PUSH_PRECHECK blocks the stale push (SC-23)."""
    origin = tmp_path / "origin.git"
    origin.mkdir()
    _git(origin, "init", "--bare", "-q", "-b", "main")
    a, b = tmp_path / "a", tmp_path / "b"
    _git(tmp_path, "clone", "-q", str(origin), str(a))
    (a / "input.txt").write_text("v1\n")
    _git(a, "add", "input.txt")
    _git(a, "commit", "-q", "-m", "init")
    _git(a, "push", "-q", "origin", "main")
    _git(tmp_path, "clone", "-q", str(origin), str(b))

    # The shell script runs git rebase outside _git's temporary environment.
    # Give only this disposable clone an identity, as in the actual data workflow.
    _git(b, "config", "--local", "user.name", "Warehouse test")
    _git(b, "config", "--local", "user.email", "warehouse@example.invalid")

    # Concurrent workflow updates input.txt on origin
    (a / "input.txt").write_text("v2\n")
    _git(a, "add", "input.txt")
    _git(a, "commit", "-q", "-m", "new harvest")
    _git(a, "push", "-q", "origin", "main")
    head_before = _git(origin, "rev-parse", "main")

    # Build job commits warehouse built from v1, with precheck expecting v1
    (b / "entrepot.json").write_text('{"v": 1}\n')
    _git(b, "add", "entrepot.json")
    _git(b, "commit", "-q", "-m", "stale warehouse")

    script = ROOT / "scripts" / "git_push_retry.sh"
    env = {**os.environ, "GIT_PUSH_ATTEMPTS": "2", "GIT_PUSH_WAIT": "1",
           "GIT_PUSH_PRECHECK": '[ "$(cat input.txt)" = "v1" ]'}
    res = subprocess.run(["bash", str(script), "main"], cwd=b, env=env, capture_output=True, text=True)
    assert res.returncode == 1
    assert "::error::pre-push check failed after rebase" in res.stdout, (res.stdout, res.stderr)
    assert _git(origin, "rev-parse", "main") == head_before

    # When precheck passes (disjoint commit did not touch input.txt), push succeeds
    env_ok = {**os.environ, "GIT_PUSH_ATTEMPTS": "2", "GIT_PUSH_WAIT": "1",
              "GIT_PUSH_PRECHECK": '[ "$(cat input.txt)" = "v2" ]'}
    res_ok = subprocess.run(["bash", str(script), "main"], cwd=b, env=env_ok, capture_output=True, text=True)
    assert res_ok.returncode == 0, (res_ok.stdout, res_ok.stderr)
    assert "stale warehouse" in _git(origin, "log", "--format=%s", "main")
