"""Red team of PR T1 (owner's answers to the red team of 2 Dec 2026): trust before the map opens.

    python scripts/redteam_confiance.py

  CF1 no API documentation in production (owner, decision 10): /docs, /redoc, /openapi.json and /docs/oauth2-redirect answer
      404 with the site's ordinary security policy, never Swagger or ReDoc; the app declares none of them; no wider CSP and
      no cache rule is kept for them
  CF2 the privacy page says what the analytics code does, read from the code, never typed: the pseudonym changes each day
      (it never says « relier deux visites », which is false within a day); a typed search is shown only when K_ANON distinct
      visitors typed it on ONE same day (run here on a real local store; a fiche keeps the visitor-days sum); the
      day's pseudonym stays beside what it was counted for for SEEN_TTL seconds, the number of days printed being
      SEEN_TTL / 86400 and the store's Lua script (Redis) and its SQLite twin both using SEEN_TTL
      (Codex, PR #151): the Redis `seen` set's expiry is set once, never pushed back by later events; the SQLite store, run
      with a moved clock, keeps no pseudonym after SEEN_TTL while its distinct-visitor counts stay, and cuts back a file of
      the old layout (members kept RETENTION_DAYS)
  CF3 the Prévision card never claims the official figures of its target year are « pas encore publiés » (the fiche may already
      show them): it says the official figure prevails (« fait foi »)
  CF4 DATA-LICENSE.md at the repository root is the register's own text (sources.data_license_md), and its ODbL list is every
      online source whose licence an INDEPENDENT rule here reads as ODbL, no other
  CF5 mutation test of CF1-CF4 (mutants built in memory)
"""
from __future__ import annotations

import argparse
import contextlib
import inspect
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
STATIC = ROOT / "suptracker" / "static"
CHECKS = []

from suptracker import analytics as A  # noqa: E402
from suptracker import cache as CACHE  # noqa: E402
from suptracker import legal as LG  # noqa: E402
from suptracker import securite as SEC  # noqa: E402
from suptracker import sources as SRC  # noqa: E402

DOC_PATHS = ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self):
        self.reload()

    def reload(self):
        self.js = (STATIC / "app.js").read_text()
        self.license = (REPO / "DATA-LICENSE.md").read_text() if (REPO / "DATA-LICENSE.md").exists() else ""


def text_of(fragment: str) -> str:
    import html as H
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


# ------------------------------------------------------------------ CF1 documentation off
@check("CF1 /docs, /redoc, /openapi.json answer 404 with the ordinary policy; no documentation route, CSP or cache rule kept")
def cf1(c: Ctx):
    from fastapi.testclient import TestClient
    from suptracker import api
    bad = []
    cl = TestClient(api.app, base_url="http://supcompass.test")
    for p in DOC_PATHS:
        r = cl.get(p)
        body = r.text.lower()
        if r.status_code != 404 or "swagger" in body or "redoc" in body or '"openapi"' in body:
            bad.append(("served", p, r.status_code))
        if r.headers.get("content-security-policy") != SEC.CSP:
            bad.append(("policy", p))
    declared = [getattr(api.app, k) for k in ("docs_url", "redoc_url", "openapi_url")]
    if any(declared):
        bad.append(("declared", declared))
    routes = sorted(r.path for r in api.app.routes if getattr(r, "path", "") in DOC_PATHS)
    if routes:
        bad.append(("routes", routes))
    if any(hasattr(SEC, k) for k in ("CSP_DOCS", "DOCS_PATHS")) or "jsdelivr" in inspect.getsource(SEC):
        bad.append("a documentation policy kept in securite.py")
    rules = [why for pat, _pol, why in CACHE.POLICY if any(re.fullmatch(pat, p) for p in DOC_PATHS)]
    if rules:
        bad.append(("cache rules", rules))
    return not bad, f"documentation paths {DOC_PATHS}; problems {bad[:4]}"


# ------------------------------------------------------------------ CF2 privacy page = the code
def lua_ttls(lua: str) -> list[int]:
    return [int(x) for x in re.findall(r"EXPIRE',\s*ARGV\[(?:1|i\+3)\],\s*(\d+)", lua)]


def lua_seen_expiry_fixed(lua: str) -> bool:
    """The day's `seen` set gets its expiry once (TTL < 0), never pushed back by a later event (Codex, PR #151)."""
    lines = [ln for ln in lua.splitlines() if "ARGV[i+3]" in ln and "EXPIRE" in ln]
    return len(lines) == 1 and re.search(r"if redis\.call\('TTL', ARGV\[i\+3\]\) < 0 then redis\.call\('EXPIRE'", lines[0]) is not None


def sqlite_forgets(ttl: int) -> tuple[bool, str]:
    """Runs the SQLite store with a moved clock: two days of events, then SEEN_TTL later no stored row holds a pseudonym, while
    the distinct-visitor counts stay; a file written by the old code (members kept RETENTION_DAYS) is cut back on opening."""
    import sqlite3
    import tempfile
    from datetime import date
    real = A.time.time
    clock = [1_800_000_000.0]
    A.time.time = lambda: clock[0]
    try:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "c.sqlite"
            st = A.SqliteStore(path)
            days = [date(2027, 1, 20), date(2027, 1, 21)]
            vids = {}
            for i, day in enumerate(days):
                vids[day] = [f"VID{i}{j}" for j in range(4)]
                for v in vids[day]:
                    st.apply(f"rl:{day}:{v}", A._day_keys(day)["d"], A.ops_for("view", {"route": "fiche", "cod": "123", "device": "mobile",
                                                                                        "source": None}, v, day))
                    st.apply(f"rl:{day}:{v}", A._day_keys(day)["d"], A.ops_for("search", {"q": "bts", "partial": False, "total": 3}, v, day))
                clock[0] += 3600
            groups = [[A._day_keys(d)["u"] for d in days], [A._day_keys(days[0])["u"]]]
            before = st.pfcount_many(groups)
            clock[0] += ttl + 1
            st.apply("rl:x:other", A._day_keys(days[1])["d"], [("h", A._day_keys(days[1])["d"], "pv")])   # a later write purges
            dump = "\n".join(" ".join(map(str, r)) for t in ("h", "s", "c") for r in sqlite3.connect(path).execute(f"SELECT * FROM {t}"))
            left = sorted({v for vs in vids.values() for v in vs if v in dump})
            after = st.pfcount_many(groups)
            # a file of the old layout: a member kept a year is cut back to SEEN_TTL and counted
            con = sqlite3.connect(path)
            con.execute("INSERT INTO s VALUES (?, ?, ?)", ["u:legacy", "OLDVID", clock[0] + 365 * 86400])
            con.commit()
            con.close()
            st2 = A.SqliteStore(path)
            legacy = st2.pfcount_many([["u:legacy"]])[0]
            exp = sqlite3.connect(path).execute("SELECT exp FROM s WHERE m = 'OLDVID'").fetchone()[0]
            ok = not left and before == after == [8, 4] and legacy == 1 and exp <= clock[0] + ttl + 1
            return ok, f"counts {before} -> {after}; pseudonyms left {left[:3]}; legacy count {legacy}, its expiry cut {exp <= clock[0] + ttl + 1}"
    finally:
        A.time.time = real


def one_day_rule() -> tuple:
    """Behaviour, on a real local store (SC-12): (one visitor typing a search on K days is shown, K visitors on one day are shown,
    a fiche seen by one visitor on K days is shown)."""
    import tempfile
    from datetime import date, timedelta
    saved, today = A._STORE, A.today
    d0 = date(2026, 12, 10)
    h = lambda ip: {"x-real-ip": ip, "user-agent": "Mozilla/5.0 Chrome/120.0"}  # noqa: E731
    with tempfile.TemporaryDirectory() as tmp:
        A.reset_store(A.SqliteStore(Path(tmp) / "k.sqlite"))
        try:
            for i in range(A.K_ANON):
                A.today = lambda d=d0 + timedelta(days=i): d
                A.record("search", {"q": "une personne plusieurs jours", "total": 5, "partial": False}, h("192.0.2.9"))
                A.record("view", {"route": "fiche", "device": "mobile", "cod": "12345"}, h("192.0.2.9"))
            for i in range(A.K_ANON):
                A.record("search", {"q": "plusieurs personnes un jour", "total": 5, "partial": False}, h(f"192.0.2.{20 + i}"))
            s = A.summarize(days=7, end=d0 + timedelta(days=A.K_ANON - 1))
        finally:
            A.today = today
            A.reset_store(saved)
    q, f = {x["key"] for x in s["top_queries"]}, {x["key"] for x in s["top_fiches"]}
    return "une personne plusieurs jours" in q, "plusieurs personnes un jour" in q, "12345" in f


@check("CF2 privacy page: daily pseudonym, a typed search at K visitors on one same day, the 48-hour link, all read from the analytics code")
def cf2(c: Ctx):
    t = text_of(LG.page("confidentialite")["html"])
    days = A.SEEN_TTL // 86400
    ttls = lua_ttls(A.lua_script())
    sqlite_src = inspect.getsource(A)
    forgets = sqlite_forgets(A.SEEN_TTL)
    facts = {
        "no false 'two visits' claim": "relier deux visites" not in t,
        "changes each day": "change chaque jour" in t and "relier deux jours" in t,
        "one-day threshold said (SC-12)": f"au moins {A.K_ANON} visiteurs différents les ont tapées le même jour" in t,
        "the old sentence is gone": "jours différents" not in t,
        "the dashboard does what the page says": one_day_rule() == (False, True, True),
        "link duration said": f"Pendant {days} jours au plus" in t and "uniquement pour compter chaque visiteur une seule fois" in t,
        "whole days": A.SEEN_TTL % 86400 == 0 and days >= 1,
        "Lua uses SEEN_TTL": len(ttls) == 2 and set(ttls) == {A.SEEN_TTL},
        "seen set expiry never pushed back": lua_seen_expiry_fixed(A.lua_script()),
        "SQLite forgets after SEEN_TTL": forgets[0],
        "SQLite uses SEEN_TTL": sqlite_src.count("now + SEEN_TTL") >= 2 and "172800" not in sqlite_src.replace(f"SEEN_TTL = {A.SEEN_TTL}", ""),
        "what is linked is named": all(w in t for w in ("fiches vues", "recherches tapées", "réponse sur la liste")),
    }
    bad = [k for k, v in facts.items() if not v]
    return not bad, f"SEEN_TTL {A.SEEN_TTL} s = {days} days; Lua TTLs {ttls}; SQLite: {forgets[1]}; failed {bad}"


# ------------------------------------------------------------------ CF3 Prévision
def fn_body(js: str, head: str) -> str:
    i = js.index(head)
    j = min(k for k in (js.find("\nfunction ", i + 1), js.find("\nconst ", i + 1)) if k > 0)
    return js[i:j]


@check("CF3 the Prévision card never says the target year's official figures are unpublished; the official figure prevails")
def cf3(c: Ctx):
    card = fn_body(c.js, "function previsionCard(")
    code = re.sub(r"(?m)^\s*//.*$", "", card)
    claims = re.findall(r"(?i)pas encore publi|en tiennent lieu|en attendant", code)
    prevails = "fait foi" in code and "fiche Parcoursup" in code
    return not claims and prevails, f"claims {claims}; « fait foi » with the fiche {prevails}"


# ------------------------------------------------------------------ CF4 DATA-LICENSE.md
def own_odbl(lic: str) -> bool:
    low = (lic or "").lower()
    return "odbl" in low or "open database" in low


@check("CF4 DATA-LICENSE.md = the register's text; its ODbL list = every online ODbL source by an independent rule")
def cf4(c: Ctx):
    live = [s for s in SRC.SOURCES if s["status"] == "en_ligne"]
    want = {s["title"] for s in live if own_odbl(s.get("licence"))}
    t = c.license
    part = t.split("## Every other source")[0] if "## Every other source" in t else ""
    listed = set(re.findall(r"^- \*\*(.+?)\*\* \(", part, flags=re.M))
    table = t.split("## Every other source")[1] if "## Every other source" in t else ""
    rows = set(re.findall(r"^\| (.+?) \| .+? \| .+? \|$", table, flags=re.M)) - {"Source", "---"}
    others = {s["title"].replace("|", "/") for s in live if not own_odbl(s.get("licence"))}
    facts = {
        "file present": bool(t),
        "generated text": t == SRC.data_license_md(),
        "ODbL list": listed == want and len(want) >= 1,
        "every other source listed": others <= rows and not (rows & {w.replace("|", "/") for w in want}),
        "share-alike said": "ODbL 1.0" in part and "share" in part,
    }
    bad = [k for k, v in facts.items() if not v]
    return not bad, f"ODbL sources {len(want)}, listed {len(listed)}; other rows {len(rows)} for {len(others)}; failed {bad}"


# ------------------------------------------------------------------ CF5 mutation test
def mutants():
    from suptracker import api
    out = []

    def attr(name, target, key, value, checks):
        state = {}

        missing = object()

        def apply(_c):
            state["v"] = getattr(target, key, missing)
            setattr(target, key, value(state["v"]) if callable(value) else value)

        def restore(_c):
            if state.get("v", missing) is missing:
                with contextlib.suppress(AttributeError):
                    delattr(target, key)
            else:
                setattr(target, key, state["v"])
        out.append((name, apply, restore, checks))

    def text(name, field, old, new, checks):
        def apply(c):
            src = getattr(c, field)
            if old not in src:
                raise AssertionError(f"anchor not found: {old[:40]}")
            setattr(c, field, src.replace(old, new, 1))
        out.append((name, apply, lambda c: c.reload(), checks))

    def docs_on(_c):
        from fastapi.openapi.docs import get_swagger_ui_html
        n = len(api.app.router.routes)
        api.app.add_api_route("/docs", lambda: get_swagger_ui_html(openapi_url="/openapi.json", title="docs"), include_in_schema=False)
        new = api.app.router.routes[n:]
        del api.app.router.routes[n:]
        api.app.router.routes[0:0] = new

    def docs_off(_c):
        api.app.router.routes[:] = [r for r in api.app.router.routes if getattr(r, "path", "") != "/docs"]

    out.append(("Swagger served again", docs_on, docs_off, {"CF1"}))
    attr("openapi_url declared", api.app, "openapi_url", "/openapi.json", {"CF1"})
    attr("a documentation policy kept", SEC, "CSP_DOCS", "script-src https://cdn.jsdelivr.net", {"CF1"})
    attr("a cache rule kept for /docs", CACHE, "POLICY", lambda f: [(r"/docs|/redoc|/openapi\\.json", CACHE.SHORT, "docs")] + f, {"CF1"})
    attr("the link kept a week", A, "SEEN_TTL", 7 * 86400, {"CF2"})
    attr("the Lua script keeps its own TTL", A, "lua_script", lambda f: (lambda: f().replace(str(A.SEEN_TTL), "604800", 1)), {"CF2"})
    attr("the seen set's expiry pushed back", A, "lua_script",
         lambda f: (lambda: f().replace("if redis.call('TTL', ARGV[i+3]) < 0 then redis.call('EXPIRE', ARGV[i+3], %d) end" % A.SEEN_TTL,
                                        "redis.call('EXPIRE', ARGV[i+3], %d)" % A.SEEN_TTL)), {"CF2"})
    attr("members kept a year", A, "SEEN_TTL", 365 * 86400, {"CF2"})

    def keep_members(_c):                                   # the old SQLite store: members kept, counted by DISTINCT
        _c._saved = (A.SqliteStore.apply, A.SqliteStore.pfcount_many)
        old_apply = A.SqliteStore.apply

        def apply(self, rl_key, day_key, ops):
            out = old_apply(self, rl_key, day_key, ops)
            with self._db() as c:
                c.execute("UPDATE s SET exp = exp + 400 * 86400 WHERE k NOT LIKE '%seen%'")
            return out
        A.SqliteStore.apply = apply

    def restore_members(_c):
        A.SqliteStore.apply, A.SqliteStore.pfcount_many = _c._saved

    out.append(("SQLite keeps the members", keep_members, restore_members, {"CF2"}))
    real_page = LG.page

    def page_with(old, new):
        return lambda f: (lambda slug: {**real_page(slug), "html": re.sub(r"\s+", " ", real_page(slug)["html"]).replace(old, new)})

    attr("the old 'two visits' sentence", LG, "page", page_with("relier deux jours de visite", "relier deux visites"), {"CF2"})
    attr("the old threshold sentence", LG, "page",
         page_with(f"au moins {A.K_ANON} visiteurs différents les ont tapées le même jour",
                   f"au moins {A.K_ANON} fois, par des visiteurs différents ou des jours différents"), {"CF2"})
    attr("typed searches read on visitor-days (SC-12)", A, "QUERY_KINDS", lambda _v: (), {"CF2"})
    attr("the 48-hour link not said", LG, "page", page_with("Pendant ", "Après "), {"CF2"})
    text("the unpublished claim back", "js", "Ces fourchettes ne remplacent aucun chiffre officiel",
         "Les chiffres officiels ne sont pas encore publiés : ces fourchettes en tiennent lieu", {"CF3"})
    text("the fiche no longer prevails", "js", "c'est lui qui fait foi", "il complète ces fourchettes", {"CF3"})
    text("DATA-LICENSE edited by hand", "license", "## Every other source", "## Other sources", {"CF4"})
    attr("an ODbL source missed by the register", SRC, "is_odbl", lambda f: (lambda s: s.get("licence") == SRC.ODBL),
         {"CF4"})
    return out


@check("CF5 mutation test: every seeded bug in CF1-CF4 is caught by the check it targets")
def cf5(c: Ctx):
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
    c = Ctx()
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
    ap.add_argument("--db", default=None)
    ap.add_argument("--real", action="store_true")
    ap.parse_args()
    res = run()
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"]))
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        main()
