"""PR T2 (owner's answers to the red team of 2 Dec 2026): are the site's data up to date? Run daily by
.github/workflows/suptracker-fraicheur.yml on main's checkout (and by hand), it opens the issue « Données pas à jour » when:

  - the last data build on main failed (GitHub Actions: suptracker-data);
  - new build inputs (reports, grids, open days, aids, fares, RNCP) have waited more than WAIT_DAYS days for a published
    warehouse: data/harvest_fingerprint.txt (the published value) differs from scripts/harvest_fingerprint.sh (main now) and the
    first commit after the warehouse's `built_at` on a CONTENT path the fingerprint hashes (`input_paths`, read from the script;
    never a date-only refresh of etat.csv or last_run.json: Codex) is older than WAIT_DAYS;
  - more than FICHES_MAX of the fiches of the newest map's formations could not be read (data/fiches/etat.csv « failed »): the
    fiche of a formation gone from that map no longer exists on Parcoursup, its failure is expected (owner, 2026-12-26);
  - the grids harvest stopped itself (fiches_grilles' circuit breaker, data/fiches/last_run.json « lecteur_a_revoir »): the
    fiches read again were losing their grid or their State label, as a layout the reader does not know makes them do;
  - an official aid stopped matching its rule (aides.read audit; the items waiting for the owner's copy, aides.EN_ATTENTE, are
    named but never alarm: they are a known, documented wait);
  - the new cartographie session is held back by the 2027 map guard (meta.carto_garde: under 80 % of the formations known) AND the
    site's list of formations does not follow it. Since 22 December 2026 the site lists the newest map (core.carto_nouvelle) while
    the guard waits for the apprenticeship offers: that is said, it does not alarm, as long as that list holds 80 % of the
    initial formations known the year before;
  - the repository's archive nears 4 GB (ARCHIVE_ALERT): the data builds then run three days a week only (decision 9, `rythme`).
  - a scheduled task did not run when it should have (sprint A2, 2026-12-05: GitHub started 34 % of the monitor's scheduled
    runs, some 8 to 12 hours late, and nothing said so): the last run of each workflow of `VEILLE` on main, whatever its
    result, is older than its limit (`veille_limit`: the monitor 13 hours, 6 in the vœux peak; a daily fetch 2 days; a weekly
    one 9; a monthly one 35). A workflow never run, or an unreachable API, is said and never alarms.

    python scripts/fraicheur.py [--repo owner/name] [--report report.md] [--summary summary.md]
    python scripts/fraicheur.py --rythme          # prints build=true|false: may a scheduled data build run today?

GitHub's API is read with $GITHUB_TOKEN when set; an unreachable API is said, never counted as stale data.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt_
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WAIT_DAYS = 3
FICHES_MAX = 0.10
ARCHIVE_ALERT = 3_500_000_000            # bytes: « approaching 4 GB » (decision 9)
BUILD_DAYS = (0, 2, 4)                   # Monday, Wednesday, Friday (UTC) once the archive nears 4 GB
# sprint A2: the scheduled workflows whose silence must be noticed -> (what it does, hours allowed between two runs on main).
# The limits are well above each schedule (4 h, a day, a week, a month): GitHub starts scheduled runs late, an alarm is for a
# task that has stopped, not for a late one. The data build is watched above (its last result), this file by the owner's e-mail.
H, D = 1, 24
VEILLE = {
    # measured on 62 runs of November 2026 (red team of A2): GitHub delivers the 4-hourly cron every 11 hours at the median,
    # 27 hours at worst. A limit near the schedule alarmed two days in thirty (thirteen with a 6-hour peak limit): the limit
    # says « dead for more than a day », the minute-level watch is the external probe of docs/incident.md.
    "suptracker-monitor.yml": ("surveillance du site", 30 * H),
    "suptracker-enligne.yml": ("vitesse du site en ligne", 2 * D),
    "suptracker-browser.yml": ("contrôles navigateur de la nuit", 2 * D),
    # owner, 2026-12-27: the only run of the heavy test files a pull request leaves out. suptracker-nuit.yml says a red or a
    # cancelled night; a night GitHub never started ends no run, so only this limit says it
    "suptracker.yml": ("suite complète des tests de la nuit", 2 * D),
    "suptracker-jpo.yml": ("récolte des portes ouvertes", 4 * D),     # Mon, Wed, Fri: 72 h at most between two runs
    "suptracker-rapports.yml": ("récolte des rapports et des fiches", 9 * D),
    "suptracker-aides.yml": ("récolte des aides officielles", 9 * D),
    "suptracker-calendrier.yml": ("récolte du calendrier officiel", 9 * D),
    "suptracker-versions.yml": ("essai des bibliothèques", 9 * D),
    "suptracker-transports.yml": ("récolte des tarifs de transport", 35 * D),
    "suptracker-salaires.yml": ("récolte des salaires", 35 * D),
    "suptracker-miroir.yml": ("copie de secours mensuelle", 35 * D),
}
VEILLE_RAPPORTS_DAILY = (12, 1, 2, 3)    # months of the daily report harvest (suptracker-rapports.yml)
API = "https://api.github.com"
# owner, 2026-12-19 (decision 7 amended): the site moves to a new SIES campaign as soon as SIES publishes it, freeze or not. SIES's
# rolling dataset holds the latest campaign; its `session` values say which one. A campaign newer than config.YEARS alarms.
SIES_SESSIONS = ("https://data.enseignementsup-recherche.gouv.fr/api/explore/v2.1/catalog/datasets/fr-esr-parcoursup/records"
                 "?select=session&group_by=session")


def sies_sessions(url: str = SIES_SESSIONS) -> list[int] | None:
    """The campaigns SIES's rolling Parcoursup dataset holds, or None when it cannot be read (never an alarm)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "suptracker-fraicheur"}), timeout=30) as r:
            rows = json.load(r).get("results") or []
        return sorted({int(x["session"]) for x in rows if str(x.get("session", "")).isdigit()})
    except Exception as e:  # noqa: BLE001
        print(f"SIES: {type(e).__name__}: {e}", file=sys.stderr)
        return None
FINGERPRINT_SH = ROOT / "scripts" / "harvest_fingerprint.sh"


def input_paths(script: str | None = None) -> tuple[str, ...]:
    """The CONTENT paths scripts/harvest_fingerprint.sh hashes whole (`git ls-files -s -- …`), read from the script itself
    (Codex, PR #152): a commit on one of them changes the fingerprint. The status files it reads through `cut` (etat.csv:
    their dates change on every reading) and the fetches' own logs (last_run.json) are NOT build inputs: a date-only
    refresh never starts the waiting timer."""
    text = script if script is not None else FINGERPRINT_SH.read_text()
    m = re.search(r"git ls-files -s --(.*?)\n\s*cut ", text, flags=re.S)
    if not m:
        return ()
    return tuple(t for t in re.split(r"[\s\\]+", m.group(1)) if t)


INPUT_PATHS = input_paths()


def gh(path: str, token: str | None = None):
    req = urllib.request.Request(API + path, headers={"Accept": "application/vnd.github+json", "User-Agent": "SupCompass-fraicheur"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


# ------------------------------------------------------------------ the measures (pure: the red team feeds them crafted inputs)
def fiches_unread(etat_csv: Path, carte: set | None = None) -> tuple[int, int]:
    """(failed, fiches of the current campaign): the fiches gone from the cartographie (hors_campagne) are not counted, nor,
    when the newest map's codes are given, the formations off that map."""
    if not etat_csv.exists():
        return 0, 0
    rows = list(csv.DictReader(open(etat_csv, encoding="utf-8")))
    cur = [r for r in rows if r.get("status") != "hors_campagne" and (not carte or r.get("cod_aff_form") in carte)]
    return sum(r.get("status") == "failed" for r in cur), len(cur)


def reader_broken(last_run: Path) -> dict | None:
    """The grids harvest's circuit breaker (fiches_grilles.BREAK_*): its last run stopped because the fiches read again were
    losing their grid or their State label (a layout the reader does not know). None when the last run did not stop so."""
    try:
        res = json.loads(last_run.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return res if isinstance(res, dict) and res.get("status") == "lecteur_a_revoir" else None


def aid_problems(aides_dir: Path) -> tuple[list[str], list[str]]:
    """(items whose rule stopped matching, items waiting for the owner's copy)."""
    from suptracker import aides
    audit = aides.read(aides_dir).get("audit") or []
    waiting = sorted(getattr(aides, "EN_ATTENTE", {}) or {})
    return [str(a) for a in audit if not any(str(a).startswith(f"{w}:") or str(a) == w for w in waiting)], waiting


def warehouse_meta(db: Path) -> dict:
    import duckdb
    con = duckdb.connect(str(db), read_only=True)
    try:
        out = {"built_at": dict(con.execute("SELECT key, value FROM meta.build").fetchall()).get("built_at")}
        has = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'meta' AND table_name = 'carto_garde'").fetchone()[0]
        if has:
            r = con.execute("SELECT * FROM meta.carto_garde").fetchone()
            cols = [d[0] for d in con.description]
            out["carto_garde"] = dict(zip(cols, r)) if r else None
        tables = {t for (t,) in con.execute("SELECT table_schema || '.' || table_name FROM information_schema.tables").fetchall()}
        if {"core.carto_nouvelle", "meta.carto_suivi"} <= tables:       # the map the site's list of formations follows
            codes = con.execute("SELECT cod_aff_form, carto_session FROM core.carto_nouvelle").fetchall()
            known = con.execute("SELECT initiales_connues, initiales_retrouvees FROM meta.carto_suivi").fetchone()
            if codes:
                out["carte_suivie"] = {"session": max(s for _, s in codes), "codes": {c for c, _ in codes},
                                       "connues": (known or (0, 0))[0], "retrouvees": (known or (0, 0))[1]}
        return out
    finally:
        con.close()


def waiting_since(built_at: dt_.datetime, commit_dates: list[dt_.datetime]) -> dt_.datetime | None:
    """The first input commit after the warehouse was built (None: nothing waits)."""
    after = [d for d in commit_dates if d > built_at]
    return min(after) if after else None


def pending_since(repo: str, token: str | None, built: dt_.datetime) -> dt_.datetime | None:
    """The first commit on main after `built` that touched a CONTENT input (input_paths), read from GitHub's API."""
    since = built.strftime("%Y-%m-%dT%H:%M:%SZ")
    dates = []
    for p in INPUT_PATHS:
        for c in gh(f"/repos/{repo}/commits?sha=main&since={since}&per_page=100&path=suptracker/{p}", token):
            dates.append(_iso(c["commit"]["committer"]["date"]))
    return waiting_since(built, dates)


def rythme(size_bytes: int | None, today: dt_.date) -> bool:
    """May a scheduled data build run today? Always, until the archive nears 4 GB; then on BUILD_DAYS only (decision 9)."""
    return size_bytes is None or size_bytes < ARCHIVE_ALERT or today.weekday() in BUILD_DAYS


def veille_limit(workflow: str, now: dt_.datetime) -> int:
    """Hours allowed since the last run of `workflow` on main, at `now` (UTC)."""
    if workflow == "suptracker-rapports.yml" and now.month in VEILLE_RAPPORTS_DAILY:
        return 2 * D
    return VEILLE[workflow][1]


def veille_late(last_runs: dict, now: dt_.datetime) -> tuple[list[str], list[str]]:
    """(late, unread): the watched workflows whose last run on main is older than its limit, in words; the ones whose last
    run could not be read (never run, API down), which never alarm."""
    late, unread = [], []
    for wf, (label, _) in VEILLE.items():
        last = last_runs.get(wf)
        if last is None:
            unread.append(wf.removesuffix(".yml"))
            continue
        hours, lim = (now - last).total_seconds() / 3600, veille_limit(wf, now)
        if hours > lim:
            span = lambda h: f"{h:.0f} h" if h < 72 else f"{h / 24:.0f} jours"  # noqa: E731
            late.append(f"{label} ({wf.removesuffix('.yml')}) : dernière exécution il y a {span(hours)}, le "
                        f"{last:%d/%m/%Y à %H:%M} UTC (limite {span(lim)})")
    return late, unread


def carte_retenue_problems(g: dict, served, n_prev, guard_from: int, share: float) -> list:
    """What is wrong with a HELD cartographie session (owner, 2026-12-20: a new campaign's map held while Parcoursup fills
    it is expected): the guard may hold it (session >= guard_from, coverage under the share), the previous session is
    served whole (every formation the guard counted) and the freshness report says it. [] = as designed."""
    bad = []
    cov = g.get("couverture")
    if (g.get("session_nouvelle") or 0) < guard_from or cov is None or cov >= share:
        bad.append(("map held when it should not be", g.get("session_nouvelle"), cov))
    if served != g.get("session_precedente") or n_prev != g.get("connues"):
        bad.append(("previous session not served whole", served, n_prev, g.get("connues")))
    said = [v for v in verdicts({"carto_garde": g}, dt_.datetime.now(dt_.timezone.utc)) if v[0] == "carte Parcoursup"]
    if not said or said[0][1] or "RETENUE" not in said[0][2]:
        bad.append(("held map not reported", said))
    return bad


def carte_suivie_ok(g: dict, s: dict | None) -> bool:
    """Does the site's list of formations follow the new map the guard holds, and is that list complete enough? The guard counts
    every offer; the list waits for the initial formations only, by the guard's own share."""
    return bool(s and s.get("session") == g.get("session_nouvelle") and s.get("connues")
                and s["retrouvees"] / s["connues"] >= (g.get("seuil") or 1))


def verdicts(m: dict, now: dt_.datetime) -> list[tuple[str, bool, str]]:
    """The checks, from the measures `m` (one dict, so the red team can craft each case)."""
    out = []
    run = m.get("last_build")
    if run is None:
        out.append(("dernière mise à jour des données", True, "non lue (API GitHub indisponible)"))
    else:
        out.append(("dernière mise à jour des données", run["conclusion"] in ("success", "skipped"),
                    f"{run['conclusion']} le {run['date']:%d/%m/%Y à %H:%M} UTC ({run['url']})"))
    built = m.get("built_at")
    since = m.get("waiting_since")
    if m.get("fingerprint_changed") and since is not None:
        days = (now - since).total_seconds() / 86400
        out.append(("nouvelles données en attente", days <= WAIT_DAYS,
                    f"en attente depuis {days:.1f} jours (limite {WAIT_DAYS}) ; base construite le {built:%d/%m/%Y à %H:%M} UTC"))
    else:
        out.append(("nouvelles données en attente", True,
                    "aucune" + (f" ; base construite le {built:%d/%m/%Y à %H:%M} UTC" if built else "")))
    failed, total = m.get("fiches", (0, 0))
    share = failed / total if total else 0.0
    out.append(("fiches Parcoursup lues", share <= FICHES_MAX,
                f"{failed} non lues sur {total}{' de la carte la plus récente' if m.get('carte_suivie') else ''} "
                f"({100 * share:.1f} %, limite {100 * FICHES_MAX:.0f} %)"))
    rb = m.get("lecteur")
    if rb:
        parts = [f"{v.get('perdues')} sur {v.get('relues')} fiches relues ont perdu leur {'grille' if k == 'grille' else 'label'}"
                 for k, v in sorted((rb.get("perdus") or {}).items())]
        out.append(("lecteur des fiches Parcoursup", False,
                    "la récolte s'est arrêtée sans rien écrire : " + " ; ".join(parts) + " (les fiches ont sans doute changé de forme)"))
    else:
        out.append(("lecteur des fiches Parcoursup", True, "les fiches relues gardent leur grille et leurs labels"))
    missing, waiting = m.get("aides", ([], []))
    out.append(("aides officielles", not missing,
                ("manquent : " + ", ".join(missing) if missing else "toutes lues")
                + (f" ; en attente de votre copie : {', '.join(waiting)}" if waiting else "")))
    g = m.get("carto_garde")
    if g and g.get("session_nouvelle"):
        cov = g.get("couverture")
        txt = (f"session {g['session_nouvelle']} : {g['retrouvees']} formations de {g['session_precedente']} retrouvées sur "
               f"{g['connues']}" + (f" ({100 * cov:.1f} %, seuil {100 * g['seuil']:.0f} %)" if cov is not None else ""))
        s = m.get("carte_suivie")
        if g.get("retenue") and carte_suivie_ok(g, s):
            txt = (f"le site liste bien les {len(s['codes'])} formations de {s['session']} ({100 * s['retrouvees'] / s['connues']:.1f} % des "
                   f"formations initiales de {g['session_precedente']} y sont) ; carte RETENUE pour l'apprentissage seulement, en "
                   f"attendant toutes les offres. {txt[0].upper() + txt[1:]}")
            out.append(("carte Parcoursup", True, txt))
        else:
            out.append(("carte Parcoursup", not g.get("retenue"),
                        ("RETENUE, le site garde la session précédente : " if g.get("retenue") else "") + txt))
    pub, years = m.get("sies"), m.get("annees") or ()
    if pub is None or not years:
        out.append(("nouvelle campagne SIES", True, "non lue (site du ministère indisponible)"))
    else:
        new = [y for y in pub if y > max(years)]
        out.append(("nouvelle campagne SIES", not new,
                    (f"SIES a publié la campagne {max(new)} : passer le site à {max(new)} (décision 7 : dès sa publication, même pendant "
                     f"le gel), le site affiche encore {min(years)}-{max(years)}") if new else f"dernière campagne publiée : {max(pub) if pub else '?'}"))
    size = m.get("archive")
    if size is None:
        out.append(("taille de l'archive du code", True, "non lue (API GitHub indisponible)"))
    else:
        out.append(("taille de l'archive du code", size < ARCHIVE_ALERT,
                    f"{size / 1e9:.2f} Go (alerte à {ARCHIVE_ALERT / 1e9:.1f} Go : les mises à jour des données passent alors à "
                    "3 par semaine, lundi, mercredi et vendredi)"))
    runs = m.get("veille")
    if runs is None:
        out.append(("tâches planifiées", True, "non lues (API GitHub indisponible)"))
    else:
        late, unread = veille_late(runs, now)
        out.append(("tâches planifiées", not late,
                    ("en retard : " + " ; ".join(late) if late else f"les {len(VEILLE) - len(unread)} tâches lues ont tourné à temps")
                    + (f" ; non lues : {', '.join(unread)}" if unread else "")))
    return out


def report(res: list[tuple[str, bool, str]], when: dt_.datetime) -> str:
    bad = [x for x in res if not x[1]]
    lines = [f"Fraîcheur des données le {when:%d/%m/%Y à %H:%M} UTC : {len(bad)} problème(s) sur {len(res)} contrôles.", ""]
    lines += [f"- **PROBLÈME** {n} : {d}" for n, ok, d in bad] + [f"- ok {n} : {d}" for n, ok, d in res if ok]
    lines += ["", "Que faire : ouvrir l'onglet Actions du dépôt, regarder la dernière exécution en rouge (suptracker-data, ou la "
              "récolte concernée) et relancer « Run workflow » ; si elle échoue encore, me transmettre ce message.",
              "Tâche planifiée en retard : onglet Actions, choisir la tâche nommée dans la colonne de gauche, puis « Run workflow » "
              "(branche main). GitHub démarre parfois ses tâches planifiées avec retard : une seule alerte isolée n'est pas grave."]
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ reading the repository and GitHub
def _iso(s: str) -> dt_.datetime:
    return dt_.datetime.fromisoformat(s.replace("Z", "+00:00"))


def measure(repo: str | None, token: str | None) -> dict:
    m: dict = {}
    meta = warehouse_meta(ROOT / "data" / "suptracker.duckdb")
    built = _iso(meta["built_at"]) if meta.get("built_at") else None
    m["built_at"], m["carto_garde"] = built, meta.get("carto_garde")
    fp_now = subprocess.run(["bash", "scripts/harvest_fingerprint.sh"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    pub = ROOT / "data" / "harvest_fingerprint.txt"
    m["fingerprint_changed"] = bool(fp_now) and (not pub.exists() or pub.read_text().strip() != fp_now)
    m["carte_suivie"] = meta.get("carte_suivie")
    m["fiches"] = fiches_unread(ROOT / "data" / "fiches" / "etat.csv", (meta.get("carte_suivie") or {}).get("codes"))
    m["lecteur"] = reader_broken(ROOT / "data" / "fiches" / "last_run.json")
    m["aides"] = aid_problems(ROOT / "data" / "aides")
    sys.path.insert(0, str(ROOT))
    from suptracker import config as CF
    m["annees"], m["sies"] = tuple(CF.YEARS), sies_sessions()
    m["last_build"] = m["archive"] = m["waiting_since"] = m["veille"] = None
    if repo:
        try:
            runs = gh(f"/repos/{repo}/actions/workflows/suptracker-data.yml/runs?branch=main&status=completed&per_page=1", token)
            if runs.get("workflow_runs"):
                r = runs["workflow_runs"][0]
                m["last_build"] = {"conclusion": r["conclusion"], "date": _iso(r["updated_at"]), "url": r["html_url"]}
            m["archive"] = int(gh(f"/repos/{repo}", token)["size"]) * 1024
            if m["fingerprint_changed"] and built:
                m["waiting_since"] = pending_since(repo, token, built)
        except Exception as e:  # noqa: BLE001 - an unreachable API is said in the report, never counted as stale data
            print(f"GitHub API: {type(e).__name__}: {e}", file=sys.stderr)
        m["veille"] = last_runs(repo, token)
    return m


def last_runs(repo: str, token: str | None) -> dict:
    """{workflow file: start of its last SCHEDULED run on main, or None when it cannot be read} for the workflows of VEILLE
    (event=schedule: a run a deployment or a person started says nothing about the schedule; red team of A2). One failed
    read leaves that workflow unread; it never fails the others."""
    out: dict = {}
    for wf in VEILLE:
        try:
            runs = gh(f"/repos/{repo}/actions/workflows/{wf}/runs?branch=main&event=schedule&per_page=1", token).get("workflow_runs") or []
            out[wf] = _iso(runs[0]["run_started_at"] or runs[0]["created_at"]) if runs else None
        except Exception as e:  # noqa: BLE001
            print(f"GitHub API ({wf}): {type(e).__name__}: {e}", file=sys.stderr)
            out[wf] = None
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY"))
    ap.add_argument("--report", default=None)
    ap.add_argument("--summary", default=None)
    ap.add_argument("--rythme", action="store_true")
    a = ap.parse_args(argv)
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    now = dt_.datetime.now(dt_.timezone.utc)
    if a.rythme:
        size = None
        if a.repo:
            try:
                size = int(gh(f"/repos/{a.repo}", token)["size"]) * 1024
            except Exception as e:  # noqa: BLE001 - unknown size: the build runs (never skip on a failed read)
                print(f"GitHub API: {type(e).__name__}: {e}", file=sys.stderr)
        ok = rythme(size, now.date())
        print(f"archive {size if size is not None else 'inconnue'} octets ; build={'true' if ok else 'false'}", file=sys.stderr)
        print(f"build={'true' if ok else 'false'}")
        return 0
    res = verdicts(measure(a.repo, token), now)
    text = report(res, now)
    for path in (a.report, a.summary):
        if path:
            with open(path, "a" if path == a.summary else "w", encoding="utf-8") as f:
                f.write(text)
    for name, ok, detail in res:
        print(("PASS " if ok else "FAIL ") + name + " - " + detail)
    return 0 if all(ok for _, ok, _ in res) else 1


if __name__ == "__main__":
    sys.exit(main())
