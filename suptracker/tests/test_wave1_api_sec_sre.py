"""Wave 1 PR A — API security, concurrency guard, shell cache, and client fetch timeout/retry."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
from unittest.mock import patch

from fastapi.testclient import TestClient

from suptracker import api, garde as GD

ROOT = Path(__file__).resolve().parents[1]
APP_JS = (ROOT / "suptracker" / "static" / "app.js").read_text()


def _extract_fn(src: str, name: str) -> str:
    m = re.search(rf"(?:async\s+)?function\s+{re.escape(name)}\s*\(", src)
    assert m, f"function {name} not found"
    i = src.index("{", m.start())
    depth = 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():j + 1]
    raise AssertionError(f"unclosed {name}")


def test_api_e_blocks_cross_site_and_allows_same_origin(monkeypatch):
    monkeypatch.setattr(api.A, "record", lambda *a, **k: None)
    monkeypatch.setattr(api.A, "record_invalid", lambda *a, **k: None)
    cl = TestClient(api.app)

    r_origin = cl.post(
        "/api/e",
        json={"t": "view", "route": "home", "device": "desktop"},
        headers={"Host": "supcompass.fr", "Origin": "https://evil.example"},
    )
    assert r_origin.status_code == 403

    r_fetch_site = cl.post(
        "/api/e",
        json={"t": "view", "route": "home", "device": "desktop"},
        headers={"Host": "supcompass.fr", "Sec-Fetch-Site": "cross-site"},
    )
    assert r_fetch_site.status_code == 403

    r_same = cl.post(
        "/api/e",
        json={"t": "view", "route": "home", "device": "desktop"},
        headers={"Host": "supcompass.fr", "Origin": "https://supcompass.fr", "Sec-Fetch-Site": "same-origin"},
    )
    assert r_same.status_code == 204


def test_compare_matches_formation_payload_and_respects_garde(monkeypatch):
    from suptracker import rapports as RP
    con = api._con().cursor()
    cods = [
        r[0]
        for r in con.execute(
            "SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) LIMIT 2"
        ).fetchall()
    ]
    assert len(cods) == 2

    cl = TestClient(api.app)
    r = cl.get("/api/compare", params={"ids": ",".join(cods)})
    assert r.status_code == 200
    got = r.json()["formations"]
    assert len(got) == 2

    rec_keys = (
        "session", "cod_aff_form", "g_ea_lib_vx", "ville_etab", "fil_lib_voe_acc",
        "lib_for_voe_ins", "lib_comp_voe_ins", "detail_forma", "lineage_id", "lineage_confidence", "fiche_url",
        *api.DECOMP, *api.OFFER,
    )
    for item, cod in zip(got, cods):
        full = api.formation(cod)
        expected = {
            "record": {k: full["record"].get(k) for k in rec_keys},
            "complement": full.get("complement"),
            "carto_nom": api._carto_nom(cod),
            "admis": full["admis"],
            "peers": full["peers"],
            "history": full["history"],
            "warnings": full["warnings"],
            # audit 10, PR 4: the 2026 rate and « off the newest map » of the comparator (redteam_memes_chiffres MC2 re-derives them)
            "taux_suivant": RP.taux_suivants(con, [cod]).get(cod),
            "hors_carte": api._hors_carte(con, cod),
            "reconnaissance": full.get("reconnaissance"),
            "vie": full.get("vie"),
            "tension": full.get("tension"),
            "apprenti": full.get("apprenti"),
        }
        assert json.loads(json.dumps(item, sort_keys=True)) == json.loads(json.dumps(expected, sort_keys=True))

    def _busy(_fn):
        raise GD.Occupe("busy")

    monkeypatch.setattr(api.COMPARE_GARDE, "run", _busy)
    assert cl.get("/api/compare", params={"ids": cods[0]}).status_code == 200      # already known: no turn needed (2026-12-23)
    api.COMPARE_GARDE.clear()
    r_busy = cl.get("/api/compare", params={"ids": cods[0]})
    assert r_busy.status_code == 503
    assert r_busy.headers.get("retry-after") == "5"


def test_shell_caches_index_html_reads():
    api._shell_cached.cache_clear()
    h1 = api._shell()
    h2 = api._shell()
    assert h1 == h2
    info = api._shell_cached.cache_info()
    assert info.misses == 1
    assert info.hits == 1


def test_apifetch_timeout_and_showerror_retry_in_node():
    m_prive = re.search(r"const API_PRIVE\s*=\s*\[.*?\];", APP_JS, re.S)
    m_err = re.search(r"const API_TIMEOUT_ERR\s*=\s*.*?API_BODY_MS = \d+;", APP_JS, re.S)
    assert m_prive and m_err
    snippet = (
        m_prive.group(0)
        + "\n"
        + m_err.group(0)
        + "\n"
        + _extract_fn(APP_JS, "apiAbortErr")
        + "\n"
        + _extract_fn(APP_JS, "apiFetch")
        + "\n"
        + _extract_fn(APP_JS, "showError")
    )
    script = snippet + r"""
(async () => {
  const calls = [];
  let clearedCount = 0;
  const origClear = global.clearTimeout;
  global.clearTimeout = (t) => { clearedCount += 1; return origClear(t); };
  global.fetch = (url, opt) => {
    calls.push({ url, opt });
    if (url === "/api/slow") {
      const err = new Error("aborted");
      err.name = "AbortError";
      return Promise.reject(err);
    }
    if (url === "/api/slow-body") {
      return Promise.resolve({
        ok: true,
        status: 200,
        json() {
          const err = new Error("body aborted");
          err.name = "AbortError";
          return Promise.reject(err);
        },
      });
    }
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ ok: 1 }) });
  };
  const origTimeout = global.AbortSignal && global.AbortSignal.timeout;
  let setTimeoutCalls = 0;
  const origSetTimeout = global.setTimeout;
  global.setTimeout = (...a) => { setTimeoutCalls += 1; return origSetTimeout(...a); };
  const rNative = await apiFetch("/api/meta");
  await rNative.json();
  const nativeSetTimeoutCalls = setTimeoutCalls;
  if (global.AbortSignal) global.AbortSignal.timeout = undefined;
  const rMeta = await apiFetch("/api/meta");
  const clearedBeforeJson = clearedCount;
  await rMeta.json();
  const clearedAfterJson = clearedCount;
  if (global.AbortSignal) global.AbortSignal.timeout = origTimeout;
  const rVoeux = await apiFetch("/api/voeux?bac=G");
  await rVoeux.json();
  let timeoutMsg = "";
  try { await apiFetch("/api/slow"); } catch (e) { timeoutMsg = e.message; }
  let bodyTimeoutMsg = "";
  try {
    const rSlow = await apiFetch("/api/slow-body");
    await rSlow.json();
  } catch (e) { bodyTimeoutMsg = e.message; }

  let routed = 0, booted = 0;
  let btnHandler = null;
  global.NF_WHAT = {};
  global.nfServer = "";
  global.META = null;
  global.esc = (s) => String(s);
  global.route = () => { routed += 1; };
  global.boot = () => { booted += 1; };
  global.$view = {
    innerHTML: "",
    querySelector: () => null,
    querySelectorAll: () => [],
  };
  global.document = {
    getElementById: (id) => (id === "err-retry" ? { set onclick(fn) { btnHandler = fn; } } : null),
  };
  showError(new Error("boom"), "home");
  if (btnHandler) btnHandler();
  global.META = { years: [2025] };
  showError(new Error("boom"), "home");
  if (btnHandler) btnHandler();

  console.log(JSON.stringify({
    metaHasSignal: Boolean(calls[0].opt && calls[0].opt.signal),
    nativeSetTimeoutCalls,
    clearedBeforeJson,
    clearedAfterJson,
    voeuxMethod: calls[2].opt.method,
    voeuxBody: calls[2].opt.body,
    timeoutMsg,
    bodyTimeoutMsg,
    hasRetryBtn: global.$view.innerHTML.includes('id="err-retry"'),
    booted,
    routed,
  }));
})();
"""
    out = subprocess.check_output(["node", "-e", script], text=True).strip()
    res = json.loads(out)
    assert res["metaHasSignal"] is True
    assert res["nativeSetTimeoutCalls"] == 2                 # one limit to start answering, one for the body (plan, step 5)
    assert res["clearedAfterJson"] == res["clearedBeforeJson"] + 1    # the body's limit is cleared once it is read
    assert res["voeuxMethod"] == "POST"
    assert json.loads(res["voeuxBody"]) == {"params": "bac=G"}
    assert "trop de temps" in res["timeoutMsg"]
    assert "trop de temps" in res["bodyTimeoutMsg"]
    assert res["hasRetryBtn"] is True
    assert res["booted"] == 1
    assert res["routed"] == 1
