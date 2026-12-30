"""Is the published warehouse WRONG, or only waiting for the day's build? (red teams J9 and VM6, 2026-12-30)

The open days are fetched on Monday, Wednesday and Friday, a few fiches are read again every day, and the warehouse is built
once a day at most, some hours later (owner, 2026-11-27). In between, data/jpo and data/fiches are ahead of the warehouse: a
plain comparison is red on main and on every pull request, without any defect.

Nothing is guessed here, and there is no tolerated share of differences:
  - `attend()`: waiting is possible only for the PUBLISHED warehouse (its files are the ones of data/entrepot.json) and when the
    fetched files changed since it (scripts/harvest_fingerprint.sh differs from data/harvest_fingerprint.txt). A warehouse just
    built (scripts/data_gate.py) is not published yet, whatever its name: it is compared whole;
  - `comparer()`: the kept files of data/jpo are only ever added to (jpo_fetch.merge_extracts, store_version) and every reading
    carries its day. The readings later than the newest one the warehouse holds are set aside, the rest is read again as the
    build did, and it must equal the warehouse ROW FOR ROW;
  - two fetches on one day, one on each side of a build: a page of an establishment the warehouse did not check on that day must
    equal its reading before that day;
  - a fiche replaces its older reading: the rows of a formation may differ only when its fiche was read again since the build, and
    the formations are counted;
  - `delai()`: a reading set aside must be later than the build (less FETCH_HOURS, a fetch longer than that does not exist): an
    older one was there when the warehouse was built, which is a defect. None is dated after today, and none may have waited more
    than fraicheur.WAIT_DAYS days, the limit of the issue « Données pas à jour »;
  - `groupes_au_build()`: the same for the vœux multiples (one name per fiche): a fiche read again since the build counts with
    the name the warehouse holds, every other one with its name of today, and the groups must be equal.

What it does not see:
  - the rows of a fiche read again since the build are not compared, whatever they say, even when its text did not change: 6,552
    fiches on 26 December 2026, a third of those with an open day. The build's gate compared the open days before it published. For
    the vœux multiples no gate does: a wrong group on fiches read again since passes until the next build;
  - a fiche keeps only its last reading day (etat.csv): one that changed a week ago and was read again today counts 0 days. The
    site pages, the other fiches and fraicheur.py keep the alarm;
  - sites and Onisep versions carry a day, not an hour: for them « later than the build less 6 h » is judged by day, so the real
    margin is 6 to 30 hours. A fiche carries its time.
And one false alarm that stays: a fiche read again with the same text changes the day of its rows but not the fingerprint. If a
fetch brings nothing else, J9 is red until the next build.
"""
from __future__ import annotations

import collections
import csv
import datetime as dt
import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import entrepot  # noqa: E402
from fraicheur import WAIT_DAYS  # noqa: E402

FETCH_HOURS = 6             # a fetch pushes what it read up to 6 hours earlier (GitHub's limit for one job)
COLS = "uai, debut, fin, heures, remarque, virtuel, ref_url, source, as_of, latest"


def attend(db: Path, data: Path = ROOT / "data", empreinte: str | None = None) -> tuple[bool, str]:
    """(may this warehouse be waiting for a build?, why)."""
    if db.name != "suptracker.duckdb":                            # the digests below are read beside it: another name is not the published one
        return False, f"{db.name} is not the published warehouse: a new build is compared whole"
    try:
        for nom, info in entrepot.lire_pointeur(data / "entrepot.json")["fichiers"].items():
            f = db.parent / nom
            if nom != "sources_brutes.duckdb" and (not f.exists() or entrepot.sha256(f) != info["sha256"]):
                return False, f"{nom} is not the one data/entrepot.json names: a new build is compared whole, an old copy is " \
                              "replaced by « python scripts/entrepot.py recuperer »"
    except entrepot.Erreur as e:
        return False, f"no published warehouse to wait from ({e})"
    if empreinte is None:
        r = subprocess.run(["bash", "scripts/harvest_fingerprint.sh"], cwd=ROOT, capture_output=True, text=True)
        empreinte = r.stdout.strip() if r.returncode == 0 else ""
    pub = data / "harvest_fingerprint.txt"
    if not empreinte or not pub.exists():
        return False, "the fetched files cannot be told from the published build's"
    if pub.read_text(encoding="utf-8").strip() == empreinte:
        return False, "no fetched file changed since the published build"
    return True, "fetched files changed since the published build"


def verdict(J, src, db: Path, d: Path, built_at: str, today: dt.date, empreinte: str | None = None) -> tuple[bool, str]:
    """For a warehouse that differs from data/jpo or data/fiches as they are now: (it only waits for its build, the sentence)."""
    ok, why = attend(db, d.parent, empreinte)
    return comparer(J, src, d, built_at, today) if ok else (False, why)


def _csv(p: Path) -> list[dict]:
    if not p.exists():
        return []
    with (gzip.open if p.suffix == ".gz" else open)(p, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _ecrire(p: Path, rows: list[dict]) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with (gzip.open if p.suffix == ".gz" else open)(p, "wt", encoding="utf-8", newline="") as f:
        if rows:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


def contenu(src) -> tuple[str, set[str]]:
    """(the newest day of a site's reading the warehouse holds, its Onisep versions). Every fetch writes its day on the sites
    it checks, changed or not."""
    fin = src.execute("SELECT max(checked) FROM jpo_site").fetchone()[0] or ""
    return fin[:10], {v["file"] for v in json.loads(src.execute("SELECT data FROM jpo_meta").fetchone()[0])["versions"]}


def relire(J, d: Path, versions: set[str], garder) -> tuple[collections.Counter, set[str]]:
    """The rows of jpo_date built from data/jpo with these Onisep versions and the site readings whose day `garder` keeps only,
    and the days set aside."""
    import duckdb
    ecartes = set()
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "fiches").symlink_to((d.parent / "fiches").resolve())
        gardees = []
        for v in _csv(d / "onisep" / "versions.csv"):
            if v["file"] not in versions:
                ecartes.add(v["as_of"][:10])
                continue
            gardees.append(v)
            lien = t / "jpo" / "onisep" / v["file"]
            lien.parent.mkdir(parents=True, exist_ok=True)
            if (d / "onisep" / v["file"]).exists() and not lien.exists():
                lien.symlink_to((d / "onisep" / v["file"]).resolve())
        _ecrire(t / "jpo" / "onisep" / "versions.csv", gardees)
        lus = _csv(d / "sites" / "extraits.csv.gz")
        ecartes |= {r["fetched"][:10] for r in lus if not garder(r["fetched"][:10])}
        _ecrire(t / "jpo" / "sites" / "extraits.csv.gz", [r for r in lus if garder(r["fetched"][:10])])
        mem = duckdb.connect()
        mem.execute("CREATE SCHEMA core")
        J.build(mem, t / "jpo")
        return collections.Counter(mem.execute(f"SELECT {COLS} FROM core.jpo_date").fetchall()), ecartes


def _seuil(built_at: str) -> dt.datetime:
    return dt.datetime.fromisoformat(built_at.replace("Z", "+00:00")) - dt.timedelta(hours=FETCH_HOURS)


def relues(fiches: Path, built_at: str) -> dict[str, str]:
    """{formation: day} of the fiches read again since the build."""
    seuil = _seuil(built_at).strftime("%Y%m%d%H%M%S")
    return {r["cod_aff_form"]: f"{r['lu_le'][:4]}-{r['lu_le'][4:6]}-{r['lu_le'][6:8]}"
            for r in _csv(fiches / "etat.csv") if (r.get("lu_le") or "") >= seuil}


def delai(jours, built_at: str, today: dt.date) -> tuple[bool, str]:
    """May the readings of these days still be missing from the warehouse? The oldest says how long it waits; the newest is not after today."""
    vieux, neuf = min(jours), max(jours)
    if neuf > today.isoformat():
        return False, f"a reading is dated {neuf}, after today ({today})"
    if vieux < _seuil(built_at).date().isoformat():
        return False, f"a reading of {vieux} is missing from the warehouse built after it, at {built_at}"
    attente = (today - dt.date.fromisoformat(vieux)).days
    if attente > WAIT_DAYS:
        return False, f"a reading of {vieux} has waited {attente} days for a build (at most {WAIT_DAYS}): rebuild the warehouse"
    return True, f"{attente} of {WAIT_DAYS} days"


def groupes_au_build(rows: list[tuple], tenus: dict[str, dict], relu: dict[str, str], built_at: str, today: dt.date) -> tuple[list[tuple], bool, str]:
    """(the rows (code, session, name, formation line) as the build read them, may they wait?, why)."""
    out, jours = [], []
    for c, s, nom, f in rows:
        t = tenus.get(c)
        ancien = (c, t["session"], t["nom"], t["formation"]) if t else (c, s, None, None)
        if c in relu and ancien != (c, s, nom, f):
            jours.append(relu[c])
            out.append(ancien)
        else:
            out.append((c, s, nom, f))
    ok, why = delai(jours, built_at, today) if jours else (False, "no fiche read again since the build explains it")
    return out, ok, f"{len(jours)} fiches read again since the build: {why}" if jours else why


def comparer(J, src, d: Path, built_at: str, today: dt.date) -> tuple[bool, str]:
    """(the warehouse equals data/jpo and data/fiches as they were at its build, the sentence). `src`: a cursor on the
    warehouse's open days."""
    csv.field_size_limit(1 << 30)
    fin, versions = contenu(src)
    alors, jours = relire(J, d, versions, lambda j: j <= fin)
    bati = collections.Counter(src.execute(f"SELECT {COLS} FROM jpo_date").fetchall())
    ecarts = list(((bati - alors) + (alors - bati)).elements())
    faux = [r for r in ecarts if r[7] != "fiche"]
    if faux:                                                      # a second fetch on the day `fin`, after the build?
        veille, _ = relire(J, d, versions, lambda j: j < fin)
        ici, avant = _pages(bati), _pages(veille)
        deja = {u for (u,) in src.execute("SELECT uai FROM jpo_site WHERE checked >= ?", [fin]).fetchall()}
        for r in faux:
            if not r[7].startswith("site") or r[0] in deja or ici.get((r[0], r[6])) != avant.get((r[0], r[6])):
                return False, f"{len(faux)} rows differ on readings the warehouse holds (up to {fin}), e.g. {_dire(r)}"
        jours.add(fin)
    relu = relues(d.parent / "fiches", built_at)
    fiches = {r[0].split(":", 1)[1] for r in ecarts if r[7] == "fiche"}
    tenus = collections.defaultdict(str)                          # the day of the reading the warehouse holds, per formation
    for r in bati:
        if r[7] == "fiche":
            tenus[r[0].split(":", 1)[1]] = max(tenus[r[0].split(":", 1)[1]], r[8])
    for c in sorted(fiches):
        if c not in relu or tenus[c] == relu[c]:
            return False, f"the open days of the fiche {c} differ and it was not read again since the build of {built_at}"
        jours.add(relu[c])
    if not jours:
        return True, "nothing waits"
    ok, why = delai(jours, built_at, today)
    return ok, why if not ok else (
        f"the warehouse WAITS for the next build: equal, row for row, to the readings up to {fin}; the readings from {min(jours)} on "
        f"and {len(fiches)} fiches read again since are not in it yet ({why})")


def _pages(rows: collections.Counter) -> dict[tuple, set]:
    """{(establishment, page): the rows read on that page}."""
    out = collections.defaultdict(set)
    for r in rows:
        if r[7].startswith("site"):
            out[r[0], r[6]].add(r)
    return out


def _dire(r: tuple) -> str:
    return f"{r[0]} {r[1]} {r[7]} read {r[8]}"
