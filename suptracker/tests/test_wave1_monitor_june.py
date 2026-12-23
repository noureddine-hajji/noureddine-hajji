"""Wave 1 PR C — SC-22: live monitor JSON validation, commit check, June-July admission peak, unset URL failure."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "scripts"))
import monitor as M  # noqa: E402


def _fake_fetch(overrides: dict | None = None):
    overrides = overrides or {}
    defaults = {
        "/readyz": (200, {}, b"ok", 0.05),
        "/api/version": (200, {"cache-control": "no-store"}, json.dumps({"commit": "abc1234", "assets": "deadbeef"}).encode(), 0.05),
        "/": (200, {}, b'<script src="/static/app.js?v=deadbeef"></script>', 0.05),
        "/static/app.js?v=deadbeef": (200, {"cache-control": "public, max-age=31536000, immutable"}, b"//js", 0.05),
        "/api/search?q=licence%20droit": (200, {}, json.dumps({"results": [{"cod_aff_form": "123"}]}).encode(), 0.05),
        "/api/formation/123": (200, {"x-vercel-cache": "HIT"}, json.dumps({"record": {"cod_aff_form": "123"}}).encode(), 0.05),
        "/api/voeux?serie=bt&ids=123": (200, {"cache-control": "no-store", "x-vercel-cache": "MISS"}, b'{"voeux": [{"cod_aff_form": "123"}]}', 0.05),
        "/api/voeux": (200, {"cache-control": "no-store", "x-vercel-cache": "MISS"}, b'{"voeux": [{"cod_aff_form": "123"}]}', 0.05),
        "/api/journey/stage2?spe1=MATHS&spe2=SES&mention=ab&type=licence%20sciences%20juridiques":
            (200, {}, json.dumps({"formations": [{"cod_aff_form": "1", "etablissement": "U"}]}).encode(), 0.05),
        "/api/carte/couche?partie=base": (200, {"etag": '"e1"'}, b"x" * 2048, 0.05),
        "/api/sante/vitesse": (200, {}, json.dumps({"degrade": False, "mesure": True}).encode(), 0.05),
    }
    defaults.update(overrides)

    def fetch(_base, path, _timeout, body=None):
        return defaults[path]

    return fetch


def test_monitor_fails_on_invalid_json_or_empty_payloads():
    ok_res = dict((n, ok) for n, ok, _ in M.checks("https://x.test", 8.0, fetch=_fake_fetch()))
    assert all(ok_res.values()), ok_res

    bad_ver = dict((n, ok) for n, ok, _ in M.checks(
        "https://x.test", 8.0, fetch=_fake_fetch({"/api/version": (200, {"cache-control": "no-store"}, b"not-json", 0.05)})
    ))
    assert bad_ver["version"] is False

    for expected in ("abc1234", "ABC1234" + "0" * 33):
        assert all(ok for _, ok, _ in M.checks("https://x.test", 8.0, fetch=_fake_fetch(), expected_commit=expected))

    bad_commit = dict((n, ok) for n, ok, _ in M.checks(
        "https://x.test", 8.0, fetch=_fake_fetch(), expected_commit="9999999"
    ))
    assert bad_commit["version"] is False

    bad_form = dict((n, ok) for n, ok, _ in M.checks(
        "https://x.test", 8.0, fetch=_fake_fetch({"/api/formation/123": (200, {"x-vercel-cache": "HIT"}, b"{}", 0.05)})
    ))
    assert bad_form["formation page (shared-cached)"] is False

    bad_vit = dict((n, ok) for n, ok, _ in M.checks(
        "https://x.test", 8.0, fetch=_fake_fetch({"/api/sante/vitesse": (200, {}, b"{}", 0.05)})
    ))
    assert bad_vit["speed lived by visitors"] is False


def test_monitor_in_peak_covers_jan_apr_and_may_jul():
    assert M.in_peak(dt.date(2027, 2, 10)) is True
    assert M.in_peak(dt.date(2027, 4, 15)) is False
    assert M.in_peak(dt.date(2027, 5, 25)) is True
    assert M.in_peak(dt.date(2027, 6, 15)) is True
    assert M.in_peak(dt.date(2027, 7, 15)) is True
    assert M.in_peak(dt.date(2027, 7, 16)) is False


def test_monitor_workflow_fails_loudly_when_url_unset():
    wf = (REPO / ".github" / "workflows" / "suptracker-monitor.yml").read_text()
    assert "::error::SUPTRACKER_URL is not set" in wf
    assert "exit 1" in wf


def test_malformed_nested_json_marks_the_affected_check_and_continues():
    for path, obj, check in (
        ("/api/search?q=licence%20droit", {"results": [None]}, "search"),
        ("/api/formation/123", {"record": {"cod_aff_form": "124"}}, "formation page (shared-cached)"),
        ("/api/sante/vitesse", {"mesure": True, "degrade": None}, "speed lived by visitors"),
        ("/api/sante/vitesse", {"mesure": True, "degrade": False, "appareils": {"mobile": []}}, "speed lived by visitors"),
    ):
        fetch = _fake_fetch({path: (200, {"x-vercel-cache": "HIT"}, json.dumps(obj).encode(), 0.05)})
        results = {name: ok for name, ok, _ in M.checks("https://x.test", 8.0, fetch=fetch)}
        assert "speed lived by visitors" in results and not results[check]


def test_after_a_deployment_the_lived_speed_is_left_out(monkeypatch, capsys):
    slow = {"/api/sante/vitesse": (200, {}, json.dumps({"mesure": True, "degrade": True}).encode(), 0.05)}
    checks = M.checks
    monkeypatch.setattr(M, "checks", lambda u, s, expected_commit=None: checks(u, s, fetch=_fake_fetch(slow), expected_commit=expected_commit))
    assert M.main(["https://x.test"]) == 1
    assert M.main(["https://x.test", "--deploiement", "--expected-commit", "abc1234"]) == 0
    assert M.main(["https://x.test", "--deploiement", "--expected-commit", "9999999"]) == 1
