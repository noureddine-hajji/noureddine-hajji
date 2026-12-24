"""Direct harvest of the Parcoursup public reports from the LIVE fiches (run by the `suptracker-rapports` workflow,
mode "live", and every day on its schedule).

Parcoursup publishes no list of its reports: each one is linked from its formation's fiche
(`afficherFicheFormation?g_ta_cod=<code>`, link id "lien-rapp-pub"), and only while the fiches are open (from the new
campaign's opening, in December). The archive covered a third of the formations; this harvest reads every fiche of the latest
cartographie session, follows its report link(s), and parses each PDF with rapports_parse, into the SAME harvest files as the
archive (pdf_index.csv rows with source "live"), so rapports.build applies the same verification (printed code + confirmed
candidates = SIES nb_voe_pp of that code and session).

  * Closed site: the first fiches answer 404 / "indisponible": the run records "closed" and stops (a daily run costs seconds).
  * Resumable: data/rapports/live/fiches.csv holds each code's state; each run stops after its time budget.
  * Polite: WORKERS fiches read at once (owner, 2026-12-20: the weekly re-reading of every fiche did not fit one at a time),
    each worker paced by its own pause between two requests (so at most WORKERS requests a second), back-off on 429/5xx,
    a generic User-Agent (never a person's address). The results are merged one fiche at a time, in the order they were due.
  * Saved along the way (owner, 2026-12-20, after a run's whole night of reading was refused at its final push): in the
    workflow, the files are committed and pushed every CHECKPOINT_MIN minutes, not only at the end.
  * A PDF already harvested (same content digest) is not stored twice.
  * Refreshed (owner's example, 2026-12-18: CPES Paris-Saclay): a report link keeps its address when Parcoursup puts the next
    session's report behind it, so a fiche already read is read again once its last reading is REFRESH_DAYS old, after the
    fiches never read; first those whose fiche already shows the newest campaign (data/fiches/etat.csv), whose link then
    serves the newest report. A failed re-reading keeps what the fiche had.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from rapports_harvest import INDEX_COLS, UA, call, store, write  # noqa: E402
import fiche_parse as FP  # noqa: E402
from rapports_parse import parse  # noqa: E402

# between campaigns the fiches (with the last session's reports) stay on dossier.parcoursup.fr while dossierappel answers 404
# (probe of 2026-11-09); during a campaign dossierappel serves them: each fiche is tried on both, in this order
FICHE_HOSTS = ("dossier.parcoursup.fr", "dossierappel.parcoursup.fr")
FICHE = "https://dossier.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod={cod}&typeBac=0&originePc=0"
LINK_RE = re.compile(r"""href=["']([^"']*telechargerRapportPublic\?[^"']+)["']""")
SESSION_RE = re.compile(r"rapport d'analyse des candidatures de la session (\d{4})", re.I)
STATE_COLS = ["cod_aff_form", "status", "fetched_at", "links", "digests", "error"]
CLOSED_MARKS = ("indisponible", "maintenance")
REFRESH_DAYS = 7          # a fiche read is read again after a week
WORKERS = 4               # fiches read at once (owner, 2026-12-20), as the criteria reader (suptracker-criteres) already does
CHECKPOINT_MIN = 30       # in the workflow, the files are committed and pushed this often (owner, 2026-12-20)
REFRESH_STATUSES = ("ok", "sans_rapport", "failed")


def report_links(page: str, base: str) -> list[str]:
    """The report links of a fiche page, absolute, unescaped, in page order, each once."""
    out = []
    for m in LINK_RE.finditer(page):
        u = urljoin(base, html.unescape(m.group(1)))
        if u.startswith("https://") and "parcoursup.fr/" in u and u not in out:
            out.append(u)
    return out


def digest(content: bytes) -> str:
    """The archive's digest form (base32 of the SHA-1), so a file already archived is recognised."""
    return base64.b32encode(hashlib.sha1(content).digest()).decode()


def is_closed(resp) -> bool:
    return resp is None or resp.status_code == 404 or any(k in resp.text.lower() for k in CLOSED_MARKS) and not LINK_RE.search(resp.text)


def newest_map(con) -> set[str]:
    """The formations of the NEWEST cartographie session. core.cartographie stays at the previous session while the 2027 map guard
    holds the new one back; core.carto_nouvelle is the new one even then (2026-12-24: 1,573 formations of the 2027 map, 334
    « Licence Portail Santé » among them, were never asked for)."""
    has = con.execute("""SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core'
                         AND table_name = 'carto_nouvelle'""").fetchone()[0]
    table = "carto_nouvelle" if has and con.execute("SELECT count(*) FROM core.carto_nouvelle").fetchone()[0] else "cartographie"
    return {c for (c,) in con.execute(f"""SELECT cod_aff_form FROM core.{table}
        WHERE carto_session = (SELECT max(carto_session) FROM core.{table})""").fetchall()}


def codes(db: str) -> list[str]:
    """Every formation of the latest SIES campaign and of the latest cartographie sessions (the one served and the newest): first those with no report of
    the NEWEST report session already read (the owner's priority), then the others (refreshed). Campaign 2027: the fiches
    then link the 2026 reports, SIES still stops at 2025, so the newest session read is the one to complete."""
    import duckdb
    con = duckdb.connect(db, read_only=True)
    try:
        has_rap = bool(con.execute("""SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core'
                                      AND table_name = 'rapport'""").fetchone()[0])
        done = {c for (c,) in con.execute("""SELECT cod_aff_form FROM core.rapport
            WHERE session = (SELECT max(session) FROM core.rapport)""").fetchall()} if has_rap else set()
        allc = {c for (c,) in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
            UNION SELECT cod_aff_form FROM core.cartographie WHERE carto_session = (SELECT max(carto_session) FROM core.cartographie)""").fetchall()} | newest_map(con)
        return sorted(allc - done, key=_num) + sorted(allc & done, key=_num)
    finally:
        con.close()


def _num(c: str):
    return (0, int(c)) if c.isdigit() else (1, c)


def fetch_fiche(http, cod: str, pause: float):
    """The fiche of a formation from the first host that serves it (url, response); (None, last response) if none does."""
    last = None
    for h in FICHE_HOSTS:
        url = FICHE.replace("dossier.parcoursup.fr", h).format(cod=cod)
        resp = call(http, url, pause=pause)
        if resp is not None and resp.status_code == 200 and not is_closed(resp):
            return url, resp
        last = resp
    return None, last


def read_state(path: Path, all_codes: list[str]) -> dict:
    st = {r["cod_aff_form"]: r for r in csv.DictReader(open(path, encoding="utf-8"))} if path.exists() else {}
    for c in all_codes:
        st.setdefault(c, {"cod_aff_form": c, "status": "todo", "fetched_at": "", "links": "", "digests": "", "error": ""})
    return st


def harvest(http, db: str, out: Path, live: Path, budget_s: float, pause: float = 1.5, probe_codes: int = 3,
            etat: Path | None = None, workers: int = 1, checkpoint=None, checkpoint_s: float = CHECKPOINT_MIN * 60) -> dict:
    """Read the due fiches, `workers` at once. `checkpoint` (the workflow's commit and push) is called every `checkpoint_s`
    seconds, right after the files are saved, so what it commits always holds together; it returns False to be called no more
    (a refused push: the job's final commit step tries again with everything)."""
    from concurrent.futures import ThreadPoolExecutor
    t0 = time.time()
    live.mkdir(parents=True, exist_ok=True)
    order = codes(db)
    state = read_state(live / "fiches.csv", order)
    todo = [state[c] for c in order if state[c]["status"] in ("todo", "retry")]
    now = datetime.now(timezone.utc)
    fresh = newest_campaign(etat if etat is not None else live.parent.parent / "fiches" / "etat.csv")
    # oldest reading first within each group (Codex, PR #251): a fixed code order starved the tail when one day's budget
    # cannot re-read every due fiche, and harvest keeps no cursor
    due = sorted((state[c] for c in order if refresh_due(state[c], now)), key=lambda r: r["fetched_at"] or "")
    refresh = [r for r in due if r["cod_aff_form"] in fresh] + [r for r in due if r["cod_aff_form"] not in fresh]
    idx = list(csv.DictReader(open(out / "pdf_index.csv", encoding="utf-8"))) if (out / "pdf_index.csv").exists() else []
    known = {r["digest"] for r in idx}
    # is the site open? a few fiches first
    closed = 0
    # probe fiches that already answered (a fiche left "retry" may be a formation gone for good, not a closed site)
    probes = ([r for r in state.values() if r["status"] == "ok"] or [r for r in todo if r["status"] == "todo"] or todo)[:probe_codes]
    for r in probes:
        url, _ = fetch_fiche(http, r["cod_aff_form"], pause)
        closed += url is None
    if (todo or refresh) and probes and closed == len(probes):
        res = {"status": "closed", "checked_at": _now(), "todo": len(todo), "total": len(state)}
        prev = live / "last_run.json"
        # a closed site changes nothing: no commit (hence no deployment) every day; only the first closed run is written
        if not prev.exists() or json.loads(prev.read_text(encoding="utf-8")).get("status") != "closed":
            prev.write_text(json.dumps(res, indent=1), encoding="utf-8")
        return res
    n_pdf, n_refresh = 0, 0

    def read(cod: str) -> dict:
        """The network and PDF work of one fiche, done in a worker: nothing shared is written here (`known` is only read: a
        PDF two workers fetch at once is parsed twice and stored once, by merge)."""
        url, resp = fetch_fiche(http, cod, pause)
        if url is None:
            return {"url": None, "code": resp.status_code if resp is not None else "none"}
        links = report_links(resp.text, url)
        pdfs = []
        for link in links:
            pdf = call(http, link, pause=pause)
            if pdf is None or pdf.status_code != 200 or not pdf.content.startswith(b"%PDF"):
                pdfs.append({"link": link, "error": f"pdf {pdf.status_code if pdf is not None else 'none'}"})
                continue
            dg = digest(pdf.content)
            got = {"link": link, "digest": dg, "length": len(pdf.content)}
            if dg not in known:
                try:
                    got["parsed"] = parse(pdf.content)
                except Exception as e:  # noqa: BLE001
                    got["parse_error"] = f"{type(e).__name__}: {e}"[:200]
            pdfs.append(got)
        return {"url": url, "links": links, "pdfs": pdfs}

    def merge(r: dict, res: dict) -> None:
        nonlocal n_pdf, n_refresh
        prev = dict(r) if r["status"] in REFRESH_STATUSES else None    # a re-reading that fails keeps what the fiche had
        url = res["url"]
        r["fetched_at"] = _now()
        n_refresh += prev is not None
        if url is None and prev is not None:
            r.update(prev)
            return
        if url is None:
            r["status"] = "retry" if r["status"] == "todo" else "failed"
            r["error"] = f"fiche {res['code']}"
            return
        links = res["links"]
        r["links"] = ";".join(links)
        if not links:
            r["status"], r["error"] = "sans_rapport", ""
            return
        digs, errs = [], []
        for got in res["pdfs"]:
            if "error" in got:
                errs.append(got["error"])
                continue
            dg = got["digest"]
            digs.append(dg)
            if dg in known:
                continue
            row = {"timestamp": r["fetched_at"], "original": got["link"], "digest": dg, "length": str(got["length"]),
                   "status": "todo", "source": "live"}
            try:
                if "parse_error" in got:
                    raise ValueError(got["parse_error"])
                store(out, row, got["parsed"])
            except Exception as e:  # noqa: BLE001
                row.update(status="parse_error", error=got.get("parse_error") or f"{type(e).__name__}: {e}"[:200])
            idx.append(row)
            known.add(dg)
            n_pdf += 1
        if errs and prev is not None and prev["status"] == "ok":
            r.update(prev)
            return
        r["digests"], r["error"] = ";".join(digs), "; ".join(errs)
        r["status"] = "ok" if digs and not errs else "retry" if r["status"] == "todo" else "failed"
        seen = sum(1 for x in state.values() if x["status"] not in ("todo",))
        if seen % 100 == 0:                     # progress in the run log (read by the owner's questions)
            print(f"{seen} fiches lues sur {len(state)}, {n_pdf} nouveaux PDF, {time.time() - t0:.0f} s", flush=True)
        if n_pdf and n_pdf % 200 == 0:
            _save(out, live, idx, state)

    # a fiche is started only while the budget lasts; the fiches already started are finished and merged in order
    last_cp = time.time()
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        queue, due_rows = [], iter(todo + refresh)
        while True:
            while len(queue) < max(1, workers) * 2 and time.time() - t0 <= budget_s:
                r = next(due_rows, None)
                if r is None:
                    break
                queue.append((r, pool.submit(read, r["cod_aff_form"])))
            if not queue:
                break
            r, fut = queue.pop(0)
            merge(r, fut.result())
            if checkpoint is not None and time.time() - last_cp >= checkpoint_s:
                _save(out, live, idx, state)
                if checkpoint() is False:
                    checkpoint = None
                last_cp = time.time()
    _save(out, live, idx, state)
    by = {}
    for r in state.values():
        by[r["status"]] = by.get(r["status"], 0) + 1
    res = {"status": "open", "checked_at": _now(), "new_pdfs": n_pdf, "relues": n_refresh, "a_relire": len(refresh),
           "total": len(state), "by_status": by}
    (live / "last_run.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def refresh_due(r: dict, now: datetime) -> bool:
    """A fiche read before (any end) whose last reading is REFRESH_DAYS old or undated."""
    if r["status"] not in REFRESH_STATUSES:
        return False
    try:
        t = datetime.strptime(r["fetched_at"], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return True
    return (now - t).days >= REFRESH_DAYS


def newest_campaign(etat: Path) -> set:
    """Codes whose fiche already shows the newest campaign read by the grids reader (their link serves the newest report)."""
    if not etat.exists():
        return set()
    rows = list(csv.DictReader(open(etat, encoding="utf-8")))
    sess = [r["session"] for r in rows if (r.get("session") or "").isdigit()]
    if not sess:
        return set()
    top = max(sess, key=int)
    return {r["cod_aff_form"] for r in rows if r.get("session") == top}


def _save(out: Path, live: Path, idx: list, state: dict) -> None:
    write(out / "pdf_index.csv", INDEX_COLS, idx)
    write(live / "fiches.csv", STATE_COLS, sorted(state.values(), key=lambda r: r["cod_aff_form"]))


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")


def git_checkpoint(branch: str, paths: list[str]):
    """The workflow's commit and push of the harvest files, made while the run goes on (through git_push_retry.sh: fetch,
    rebase, push; a real conflict fails, never a force-push). False once a push failed: the final commit step tries again."""
    def checkpoint() -> bool:
        subprocess.run(["git", "add", *paths], check=False)
        if subprocess.run(["git", "diff", "--cached", "--quiet"], check=False).returncode == 0:
            return True
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if subprocess.run(["git", "commit", "-q", "-m", f"Parcoursup public reports: live, in progress ({day})"], check=False).returncode:
            return False
        # rebase.autoStash: other files the job changed (not committed here) must not stop the rebase onto what others pushed
        env = {**os.environ, "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "rebase.autoStash", "GIT_CONFIG_VALUE_0": "true"}
        ok = subprocess.run(["bash", str(Path(__file__).parent / "git_push_retry.sh"), branch], check=False, env=env).returncode == 0
        print(f"enregistrement en cours de lecture : {'poussé' if ok else 'refusé, le commit final réessaiera'}", flush=True)
        return ok
    return checkpoint


def main(db: str, out: str, live: str, budget_min: float) -> None:
    # RAPPORTS_CHECKPOINT_BRANCH: set by the workflow only (a run on a laptop never commits)
    branch = os.environ.get("RAPPORTS_CHECKPOINT_BRANCH", "")
    cp = git_checkpoint(branch, [out, live]) if branch else None
    with httpx.Client(follow_redirects=True, timeout=120, headers={"User-Agent": UA}) as http:
        res = harvest(http, db, Path(out), Path(live), budget_min * 60, pause=1.0, workers=WORKERS, checkpoint=cp)
    print(json.dumps(res), flush=True)





# ------------------------------------------------------------------ probe (mode "liveprobe"): what Parcoursup serves today
PROBE_REPORTS = [("0160006V", "2986", "1833"), ("0720083Z", "8710", "7269"), ("0670080Y", "31389", "24273")]   # owner's examples
# fiche pages saved whole (design material for the evaluation grids, weights and expectations, owner 2026-11-13): the owner's
# CPGE ECG Kléber, then one formation of each kind (BTS, BUT, licence, IFSI, PASS, EFTS) with the most admits in 2025
PROBE_FICHES = ["31389", "20772", "4100", "22938", "23193", "28451", "24991", "2986", "8710"]
HOSTS = ("dossier.parcoursup.fr", "dossierappel.parcoursup.fr")


def probe(http, out: Path, pause: float = 1.5) -> dict:
    """Each owner's example as given, without its jury code, and on the other host; the fiche pages on both hosts."""
    res = []
    rap = "https://{h}/Candidats/public/fiches/telechargerRapportPublic?g_ea_cod={u}&g_ti_cod={t}{j}"
    for u, t, j in PROBE_REPORTS:
        for h in HOSTS:
            for jj in (f"&c_ja_cod={j}", ""):
                url = rap.format(h=h, u=u, t=t, j=jj)
                r = call(http, url, pause=pause)
                row = {"url": url, "status": None if r is None else r.status_code, "pdf": bool(r is not None and r.content.startswith(b"%PDF")),
                       "bytes": None if r is None else len(r.content), "type": None if r is None else r.headers.get("content-type")}
                if row["pdf"]:
                    try:
                        p = parse(r.content)
                        row.update(session=p["session"], codes=p["codes"], n_doublettes=len(p["doublettes"]))
                    except Exception as e:  # noqa: BLE001
                        row["parse_error"] = f"{type(e).__name__}: {e}"[:120]
                res.append(row)
            fiche = f"https://{h}/Candidats/public/fiches/afficherFicheFormation?g_ta_cod={t}&typeBac=0&originePc=0"
            r = call(http, fiche, pause=pause)
            res.append({"url": fiche, "status": None if r is None else r.status_code, "closed": is_closed(r),
                        "links": report_links(r.text, fiche) if r is not None else [],
                        "sessions": SESSION_RE.findall(r.text) if r is not None else []})
    # the whole fiche pages, with every script and data address they name (the grids may be loaded by the page's own code)
    pages = out / "fiches_live"
    pages.mkdir(parents=True, exist_ok=True)
    for t in PROBE_FICHES:
        url = f"https://dossier.parcoursup.fr/Candidats/public/fiches/afficherFicheFormation?g_ta_cod={t}&typeBac=0&originePc=0"
        r = call(http, url, pause=pause)
        if r is None or r.status_code != 200 or is_closed(r):
            res.append({"url": url, "saved": False, "status": None if r is None else r.status_code})
            continue
        (pages / f"{t}.html").write_text(r.text, encoding="utf-8")
        refs = sorted(set(re.findall(r'(?:src|href|url)\s*[=:]\s*["\']([^"\']+)["\']', r.text)))
        res.append({"url": url, "saved": True, "bytes": len(r.content), "refs": [x for x in refs if not x.startswith("#")][:200]})
    summary = {"checked_at": _now(), "results": res}
    out.mkdir(parents=True, exist_ok=True)
    (out / "probe.json").write_text(FP.mask(json.dumps(summary, indent=1, ensure_ascii=False)), encoding="utf-8")
    return summary


if __name__ == "__main__":
    if sys.argv[1] == "--probe":
        with httpx.Client(follow_redirects=True, timeout=120, headers={"User-Agent": UA}) as http:
            print(json.dumps(probe(http, Path(sys.argv[2])), ensure_ascii=False)[:4000], flush=True)
    else:
        main(sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 300)
