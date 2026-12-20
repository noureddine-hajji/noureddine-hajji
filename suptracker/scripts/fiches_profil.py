"""Harvest of the « selon mon profil » block of the LIVE Parcoursup fiches (owner, 2026-12-10).

Run by the `suptracker-rapports` workflow: mode "profil" by hand, and every day with whatever time the "quotidien" run has
left after the reports and the grids. For each formation of the latest SIES campaign and cartographie session
(rapports_live.codes) the block is asked once per type of bac (three requests, the address the fiche's own page calls),
read by profil_parse.parse and stored in data/fiches/profil/:
  * etat.csv      one row per code: status (ok / sans_bloc: the site answers that the fiche has no such block / rejetee: a
                  block the reader refused, its reason kept / retry, failed: no answer), when it was read, the year the
                  block serves;
  * profil.csv    one row per (code, year, bac): the published counts, the access rate of that bac, the average bands of
                  those who joined, the combinations of specialties from the most to the least common (JSON), whether the
                  official simulator is offered. A new year's rows are ADDED: an older year is never erased by a newer one.
A code is read again when the site shows a newer year than the one stored, else after REFRESH_DAYS. Closed site (no probe
code answers a block): nothing is written. Polite: one request at a time, paced, the shared generic User-Agent, the fiches'
own hosts only. Nothing here is read by the build yet: the files are out of the data fingerprint until a page uses them.
"""
from __future__ import annotations

import csv
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).parent))
from profil_parse import BACS, NO_BLOCK, VERSION, parse  # noqa: E402
from rapports_harvest import UA, write  # noqa: E402
from rapports_live import FICHE_HOSTS, codes  # noqa: E402

REFRESH_DAYS = 60
PCA = "https://{host}/Candidats/public/fiches/afficherPCA"
ETAT_COLS = ["cod_aff_form", "status", "lu_le", "annee", "raison", "version"]
PROFIL_COLS = ["cod_aff_form", "annee", "bac", "candidats", "classes", "tous_classes", "propositions", "taux", "integres",
               "secteur", "simulateur", "base_ans", "moyennes", "combinaisons"]
PROBES = 40          # formations asked at most to see whether the site is open, spread over the whole list
WAIT = 4.0          # seconds before asking a busy server again (tripled each time)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")


def ask(http, cod: str, bac: int, pause: float, tries: int = 3):
    """One block: ("bloc", page) / ("sans_bloc", None) when the site says the fiche has none / ("echec", reason). A busy
    server (429, 502-504) or a cut connection is asked again, a little later each time, on the fiches' other host too.
    Any other answer (a 404 between campaigns, an error page) sends the question to the other host at once: between
    campaigns one host may be closed while the other still serves the fiches (rapports_live.fetch_fiche)."""
    wait, last, hosts, refused = WAIT, "aucune réponse", (FICHE_HOSTS[-1], FICHE_HOSTS[0]), set()
    for i in range(tries):
        host = hosts[i % 2]
        if host in refused:
            host = hosts[(i + 1) % 2]
        time.sleep(pause)
        try:
            r = http.get(PCA.format(host=host), params={"g_ta_cod_ff_pca": cod, "i_tc_cod_ff_pca": str(bac)})
        except httpx.HTTPError as e:
            last = type(e).__name__
            time.sleep(wait)
            wait *= 3
            continue
        body = r.text or ""
        if r.status_code == 200 and "<title>" not in body[:600]:
            return "bloc", body
        if r.status_code == 500 and NO_BLOCK in body and len(body) < 400:
            return "sans_bloc", None
        last = f"réponse {r.status_code}"
        if r.status_code not in (429, 502, 503, 504):
            refused.add(host)
            if len(refused) < len(set(hosts)):
                continue
            break
        time.sleep(wait)
        wait *= 3
    return "echec", last


def read_code(http, cod: str, pause: float) -> dict:
    """The three blocks of a formation: {"status", "raison", "annee", "rows"} (rows = one dict per bac, PROFIL_COLS).
    All three must be read and accepted: a formation is never stored with a bac missing."""
    got = []
    for bac in BACS:
        kind, body = ask(http, cod, bac, pause)
        if kind == "echec":
            return {"status": "failed", "raison": f"{BACS[bac]} : {body}", "annee": "", "rows": []}
        got.append((bac, kind, body))
    if all(k == "sans_bloc" for _b, k, _p in got):
        return {"status": "sans_bloc", "raison": "", "annee": "", "rows": []}
    if any(k == "sans_bloc" for _b, k, _p in got):
        return {"status": "rejetee", "raison": "bloc absent pour un seul bac", "annee": "", "rows": []}
    parsed = []
    for bac, _k, page in got:
        p = parse(page, bac)
        if not p["ok"]:
            return {"status": "rejetee", "raison": f"{BACS[bac]} : {p['reason']}", "annee": "", "rows": []}
        parsed.append((bac, p))
    years = {p["annee"] for _b, p in parsed if not p["vide"]}
    if len(years) > 1:
        return {"status": "rejetee", "raison": "années différentes selon le bac", "annee": "", "rows": []}
    if not years:           # no lycéen of any bac applied: nothing to store, and no year printed
        return {"status": "ok", "raison": "aucun lycéen candidat", "annee": "", "rows": []}
    annee = years.pop()
    return {"status": "ok", "raison": "", "annee": str(annee), "rows": [row(cod, annee, bac, p) for bac, p in parsed]}


def _s(v) -> str:
    return "" if v is None else str(v)


def row(cod: str, annee: int, bac: int, p: dict) -> dict:
    yn = {True: "oui", False: "non"}
    moy = "" if not p["moyennes"] else json.dumps([[n, a, z] for n, a, z in p["moyennes"]])
    return {"cod_aff_form": cod, "annee": str(annee), "bac": BACS[bac], "candidats": _s(p["candidats"]), "classes": _s(p["classes"]),
            "tous_classes": p["tous_classes"], "propositions": _s(p["propositions"]), "taux": _s(p["taux"]),
            "integres": _s(p["integres"]), "secteur": "" if p["vide"] else yn[p["secteur"]],
            "simulateur": "" if p["vide"] else yn[p["simulateur"]], "base_ans": _s(p["base_ans"]), "moyennes": moy,
            "combinaisons": "" if not p["combinaisons"] else json.dumps(p["combinaisons"], ensure_ascii=False)}


def read_rows(path: Path) -> list[dict]:
    return list(csv.DictReader(open(path, encoding="utf-8"))) if path.exists() else []


def queue_of(order: list[str], etat: dict, newest: int | None, now: datetime, refresh_days: int = REFRESH_DAYS) -> list[str]:
    """The codes to read, in order: never read, then failed (at most twice a day), then those read by an older reader or
    for a year older than the newest the site shows (oldest reading first, once a day), then readings older than the refresh."""
    half = (now - timedelta(hours=12)).strftime("%Y%m%d%H%M%S")
    old = (now - timedelta(days=refresh_days)).strftime("%Y%m%d%H%M%S")
    done = ("ok", "sans_bloc", "rejetee")
    first = [c for c in order if etat[c]["status"] in ("todo", "retry")]
    first += [c for c in order if etat[c]["status"] == "failed" and etat[c]["lu_le"] < half]

    def stale(c: str) -> bool:
        r = etat[c]
        if r["status"] not in done or r["lu_le"] >= half:
            return False
        older = newest is not None and r["status"] == "ok" and r["annee"].isdigit() and int(r["annee"]) < newest
        return older or r.get("version") != str(VERSION)

    second = sorted((c for c in order if stale(c)), key=lambda c: etat[c]["lu_le"])
    seen = set(first) | set(second)
    again = sorted((c for c in order if c not in seen and etat[c]["status"] in done + ("failed",) and etat[c]["lu_le"] < old),
                   key=lambda c: etat[c]["lu_le"])
    return first + second + again


def harvest(http, order: list[str], out: Path, budget_s: float, pause: float = 0.5, refresh_days: int = REFRESH_DAYS) -> dict:
    t0 = time.time()
    out.mkdir(parents=True, exist_ok=True)
    etat = {r["cod_aff_form"]: r for r in read_rows(out / "etat.csv")}
    for c in order:
        etat.setdefault(c, {"cod_aff_form": c, "status": "todo", "lu_le": "", "annee": "", "raison": "", "version": ""})
    rows: dict = {}
    for r in read_rows(out / "profil.csv"):
        rows.setdefault((r["cod_aff_form"], r["annee"]), []).append(r)
    # is the site open, and which year does it show? codes already read first; no block from any probe = closed, no write
    # spread over the whole list: on 20 December 2026 the first formations of the list had no block on the 2027 map while the
    # others had one, and ten probes taken from the head of the list saw the site « closed »
    pool = [c for c in order if etat[c]["status"] == "ok" and etat[c]["annee"]] or order
    step = max(1, len(pool) // PROBES)
    probe = pool[::step][:PROBES]
    probed, read = [], {}
    for c in probe:
        res = read_code(http, c, pause)
        read[c] = res
        if res["status"] == "ok" and res["annee"]:
            probed.append(int(res["annee"]))
            if len(probed) >= 3:
                break
    if not probed:
        return {"status": "closed", "checked_at": _now(), "todo": sum(etat[c]["status"] in ("todo", "retry") for c in order)}
    stored = [int(etat[c]["annee"]) for c in order if etat[c]["annee"].isdigit()]
    newest = max(probed + stored)
    n = 0

    def keep(c: str, res: dict) -> None:
        r = etat[c]
        r["lu_le"] = _now()
        if res["status"] == "failed":
            r["status"], r["raison"] = ("retry" if r["status"] == "todo" else "failed"), res["raison"]
            return
        r["version"] = str(VERSION)
        if res["status"] == "rejetee" and r["status"] == "ok":   # a block the reader refuses: the stored rows are kept
            r["raison"] = res["raison"]
            return
        r["status"], r["raison"] = res["status"], res["raison"]
        if res["rows"]:
            r["annee"] = res["annee"]
            rows[(c, res["annee"])] = res["rows"]

    for c, res in read.items():
        keep(c, res)
        n += 1
    for c in queue_of(order, etat, newest, datetime.now(timezone.utc), refresh_days):
        if time.time() - t0 > budget_s:
            break
        if c in read:
            continue
        keep(c, read_code(http, c, pause))
        n += 1
        if n % 1000 == 0:
            print(f"{n} formations lues, {time.time() - t0:.0f} s", flush=True)
            save(out, etat, rows)
    save(out, etat, rows)
    by: dict = {}
    for r in etat.values():
        by[r["status"]] = by.get(r["status"], 0) + 1
    res = {"status": "open", "checked_at": _now(), "lues": n, "total": len(etat), "annee": newest, "by_status": by}
    (out / "last_run.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def save(out: Path, etat: dict, rows: dict) -> None:
    key = lambda c: (len(c), c)  # noqa: E731  numeric order of the codes
    write(out / "etat.csv", ETAT_COLS, [etat[c] for c in sorted(etat, key=key)])
    write(out / "profil.csv", PROFIL_COLS, [x for k in sorted(rows, key=lambda k: (key(k[0]), k[1])) for x in rows[k]])


def main(db: str, out: str, budget_min: float) -> None:
    if budget_min <= 0:
        print(json.dumps({"status": "pas de temps", "budget_min": budget_min}), flush=True)
        return
    with httpx.Client(follow_redirects=False, timeout=60, headers={"User-Agent": UA}) as http:
        res = harvest(http, codes(db), Path(out), budget_min * 60)
    print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 300)
