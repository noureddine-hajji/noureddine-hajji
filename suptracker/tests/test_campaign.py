"""Campaign 2027 readiness: the SIES rollover, the live harvest's order, and the rebuild after a harvest."""
import re
import sys
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from suptracker import config, ingest  # noqa: E402

DATA_WF = ROOT.parent / ".github" / "workflows" / "suptracker-data.yml"


def fake_portal(monkeypatch, served: dict):
    """ods id -> session held (None = the id does not exist yet). Every other dataset is skipped (--only)."""
    calls = []

    def download(url, dest, retries=4):
        ods = re.search(r"/datasets/([^/]+)/exports", url).group(1)
        calls.append(ods)
        if served.get(ods) is None:
            raise RuntimeError("404")
        pq.write_table(pa.table({"session": [served[ods]] * 3, "cod_aff_form": ["1", "2", "3"]}), dest)

    monkeypatch.setattr(ingest, "_download", download)
    monkeypatch.setattr(ingest, "official_rows", lambda ods_id, base=None, tries=3: 3)   # never the network in a test
    return calls


VOEUX = {f"parcoursup_{y}" for y in (2025, config.NEXT_YEAR)}


def test_today_rolling_id_holds_2025(tmp_path, monkeypatch, capsys):
    calls = fake_portal(monkeypatch, {"fr-esr-parcoursup": 2025})
    man = ingest.ingest(tmp_path, only=VOEUX, force=True)
    assert man["parcoursup_2025"]["ods_id"] == "fr-esr-parcoursup"
    assert "parcoursup_2026" not in man and not (tmp_path / "parcoursup_2026.parquet").exists()   # optional: not fatal
    assert ingest.sessions(tmp_path / "parcoursup_2025.parquet") == {2025}
    assert "Nouvelle campagne" not in capsys.readouterr().out
    assert calls.count("fr-esr-parcoursup") == 2                                                    # tried for both years


def test_rollover_never_loads_2026_as_2025(tmp_path, monkeypatch, capsys):
    """SIES publishes 2026: the rolling id moves to 2026, 2025 gets its frozen id."""
    fake_portal(monkeypatch, {"fr-esr-parcoursup": 2026, "fr-esr-parcoursup_2025": 2025})
    man = ingest.ingest(tmp_path, only=VOEUX, force=True)
    assert man["parcoursup_2025"]["ods_id"] == "fr-esr-parcoursup_2025"
    assert man["parcoursup_2026"]["ods_id"] == "fr-esr-parcoursup"
    assert ingest.sessions(tmp_path / "parcoursup_2025.parquet") == {2025}
    assert ingest.sessions(tmp_path / "parcoursup_2026.parquet") == {2026}
    assert "::warning title=Nouvelle campagne SIES::SIES a publié la session 2026" in capsys.readouterr().out


def test_rollover_before_the_frozen_id_exists_fails_loudly(tmp_path, monkeypatch):
    """The rolling id already holds 2026 but the 2025 copy is not out yet: never 2026 under 2025, the refresh stops."""
    fake_portal(monkeypatch, {"fr-esr-parcoursup": 2026})
    with pytest.raises(RuntimeError, match="holds session"):
        ingest.ingest(tmp_path, only=VOEUX, force=True)
    assert not (tmp_path / "parcoursup_2025.parquet").exists()


def test_session_check(tmp_path):
    f = tmp_path / "x.parquet"
    pq.write_table(pa.table({"annee": ["2026", "2026"]}), f)                          # the SIES alias, as text
    voeux25 = next(d for d in config.DATASETS if d.key == "parcoursup_2025")
    voeux26 = next(d for d in config.DATASETS if d.key == f"parcoursup_{config.NEXT_YEAR}")
    assert ingest.check_session(voeux25, f) == "holds session(s) [2026], not 2025"
    assert ingest.check_session(voeux26, f) is None
    other = next(d for d in config.DATASETS if d.kind != "voeux")
    assert ingest.check_session(other, f) is None


def test_live_harvest_reads_first_the_fiches_without_the_newest_report(tmp_path):
    """Campaign 2027: SIES stops at 2025, the fiches link 2026 reports. A formation with a 2025 report but no 2026 one
    comes before one that already has its 2026 report."""
    import rapports_live as L
    db = tmp_path / "w.duckdb"
    con = duckdb.connect(str(db))
    con.execute("CREATE SCHEMA core")
    con.execute("CREATE TABLE core.formation_year (cod_aff_form VARCHAR, session INTEGER)")
    con.execute("INSERT INTO core.formation_year VALUES ('1', 2025), ('2', 2025), ('3', 2025)")
    con.execute("CREATE TABLE core.cartographie (cod_aff_form VARCHAR, carto_session INTEGER)")
    con.execute("INSERT INTO core.cartographie VALUES ('4', 2027)")
    con.execute("CREATE TABLE core.rapport (cod_aff_form VARCHAR, session INTEGER)")
    con.execute("INSERT INTO core.rapport VALUES ('1', 2025), ('2', 2025), ('2', 2026), ('3', 2026)")
    con.close()
    order = L.codes(str(db))
    assert order == ["1", "4", "2", "3"], order


def test_a_harvest_reaches_the_site():
    wf = DATA_WF.read_text()
    m = re.search(r"workflow_run:\n\s+workflows: \[([^\]]+)\]\n\s+types: \[completed\]\n\s+branches: \[main\]", wf)
    assert m, "the data workflow must rebuild after the scheduled fetches"
    rebuilt_after = {w.strip() for w in m.group(1).split(",")}
    # owner, 2026-11-27: the two daily fetches are checked ONCE a day by the data workflow's own schedule (one build a day at
    # most), which must come after both have ended: the fetch's start + its timeout, every one of its schedules
    assert '- cron: "37 10 * * *"' in wf and "github.event.schedule == '37 10 * * *'" in wf
    assert "github.event.schedule != '37 10 * * *'" in wf                 # the daily check builds only when a fetch changed
    for name in ("suptracker-rapports", "suptracker-jpo"):
        assert name not in rebuilt_after, name                            # never a second build the same day
        fw = (DATA_WF.parent / f"{name}.yml").read_text()
        crons = re.findall(r'- cron: "(\d+) (\d+) ', fw)
        timeout = int(re.search(r"timeout-minutes: (\d+)", fw).group(1))
        assert crons and all(int(h) * 60 + int(mi) + timeout < 10 * 60 + 37 for mi, h in crons), (name, crons, timeout)
        rebuilt_after.add(name)
    hfp = (ROOT / "scripts" / "harvest_fingerprint.sh").read_text()
    # the ranking-criteria reading (owner, 2026-12-19: « au plus vite ») runs in chained runs started by hand or by the reports'
    # 00:47 line, never on a schedule of its own nor followed by a rebuild: the data workflow's daily check builds what it
    # committed (its files are in the harvest fingerprint), so it never adds a build to the day
    cw = (DATA_WF.parent / "suptracker-criteres.yml").read_text()
    assert "suptracker-criteres" not in rebuilt_after and "schedule:" not in cw and "workflow_run:" not in cw
    assert re.search(r"on:\n  workflow_dispatch:", cw) and "git add data/criteres\n" in cw
    assert all(p in hfp for p in ("data/criteres/documents.csv", "data/criteres/matieres", "data/criteres/libre.csv"))
    rebuilt_after.add("suptracker-criteres")
    # every workflow that pushes a BUILD input to main is followed by a rebuild (open days were not: J9 red on every PR),
    # and the harvest fingerprint covers what each one writes (else its fetch never triggers the build)
    hfp = (ROOT / "scripts" / "harvest_fingerprint.sh").read_text()
    for name, paths in {"suptracker-rapports": ["data/rapports/harvest", "data/fiches/criteres.csv", "data/criteres/documents.csv",
                                                "data/criteres/matieres", "data/criteres/libre.csv"],
                        "suptracker-jpo": ["data/jpo/onisep", "data/jpo/sites/extraits.csv.gz", "data/jpo/concours/extraits.csv.gz"],
                        "suptracker-aides": ["data/aides"], "suptracker-transports": ["data/transports/tarifs_tgv.csv.gz"],
                        "suptracker-rncp": ["data/rncp/export-fiches-csv.zip"]}.items():
        assert name in rebuilt_after, name
        assert all(p in hfp for p in paths), name
    # a workflow whose files are FROZEN inputs of one-shot scripts (their digest in the code, never read by the build) needs no
    # rebuild: it never runs on a schedule nor on a push to main, and the build reads none of its files (v40, France Travail)
    one_shot = {"suptracker-francetravail": "data/francetravail"}
    for name, path in one_shot.items():
        text = (DATA_WF.parent / f"{name}.yml").read_text()
        assert "schedule:" not in text and "workflow_run:" not in text, name
        assert re.search(r'push:\n\s+branches: \["claude/\*\*"\]', text), name
        assert path not in (ROOT / "suptracker" / "build.py").read_text() and path not in hfp, name
    for f in DATA_WF.parent.glob("suptracker-*.yml"):
        text = f.read_text()                                              # audit PR A: pushes go through the retry script
        if ("git push" in text or "git_push_retry.sh" in text) and f.stem not in ("suptracker-data", "suptracker-calendrier", "suptracker-lecture", *one_shot):   # lecture: called by rapports
            assert f.stem in rebuilt_after, f"{f.stem} pushes to main but no rebuild follows it"
    # audit 11, PR 9: the reading workflow only runs inside suptracker-rapports, which the rebuild follows
    assert "uses: ./.github/workflows/suptracker-lecture.yml" in (DATA_WF.parent / "suptracker-rapports.yml").read_text()
    assert "suptracker-rapports" in rebuilt_after
    assert wf.count("bash scripts/harvest_fingerprint.sh") == 4            # the check, the build, the job that publishes and the value written read ONE list
    assert "github.event.workflow_run.conclusion == 'success'" in wf
    fp = re.search(r"fp=\$\( \{ jq.*?\| sha256sum", wf, re.S).group(0)
    assert "data/rapports/harvest" in fp                                  # new reports alone publish a new warehouse
    assert "data/harvest_fingerprint.txt" in wf.split("git add", 1)[1]
    assert "needs.harvest-changed.outputs.changed == 'true'" in wf
    assert '- cron: "17 3 * * 1"' in wf                                   # weekly: a new cartographie or SIES campaign
