"""Red team of audit 11, PR 9 (owner, 2026-12-25): a harvest that opens outside files cannot write in the repository.

    python scripts/redteam_moisson.py

MO1 the workflows: every job that installs a package or runs a harvest has no write permission on the contents and keeps no key; the job that
    writes installs nothing, runs no harvest, and unpacks through moisson.py the very folders it commits
MO2 moisson.py on a real repository: new, changed and deleted files arrive byte for byte, nothing else moves, an empty harvest is empty
MO3 hostile archives are refused whole, nothing written: outside paths, hidden names, code, links, sizes, doubles, wrong digests
MO4 a file changed on the branch during the reading stops the writing (what the rebase conflict did)
MO5 the daily reading: five live parts, one after the other, each written by its own job; the packages come from the hashed list
MO6 every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import types
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT.parent / ".github" / "workflows"
MOISSONS = ("aides", "calendrier", "criteres", "francetravail", "jpo", "lecture", "rncp", "salaires", "transports")
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, moisson=None, **wf):
        self.src = moisson or (ROOT / "scripts" / "moisson.py").read_text(encoding="utf-8")
        self.M = types.ModuleType("moisson_sous_test")
        exec(compile(self.src, "moisson.py", "exec"), self.M.__dict__)  # noqa: S102 - the repository's own code
        self.wf = {**{p.stem.removeprefix("suptracker-"): p.read_text(encoding="utf-8") for p in WF.glob("suptracker-*.yml")}, **wf}


def droits(d: dict, job: dict) -> dict:
    p = job.get("permissions", d.get("permissions"))
    return p if isinstance(p, dict) else {"contents": str(p)}


def commandes(job: dict) -> str:
    return "\n".join(str(e.get("run") or "") for e in job.get("steps") or [])


@check("MO1 the job that opens outside files has no key; the job that writes opens none")
def mo1(c: Ctx):
    bad, ecrivains = [], 0
    for f in MOISSONS:
        d = yaml.safe_load(c.wf[f])
        ecrit = {n: j for n, j in d["jobs"].items() if droits(d, j).get("contents") != "read"}
        if set(ecrit) != {"ecrire"}:
            bad.append((f, "jobs that can write", sorted(ecrit)))
            continue
        for n, j in d["jobs"].items():
            cmd, etapes = commandes(j), j["steps"]
            uses = [str(e.get("uses", "")).split("@")[0] for e in etapes]
            co = next(e for e in etapes if str(e.get("uses", "")).startswith("actions/checkout"))
            if n != "ecrire":
                if (co.get("with") or {}).get("persist-credentials") is not False or re.search(r"git (commit|push)|git_push_retry", cmd):
                    bad.append((f, n, "keeps the key, or commits"))
                if re.search(r"pip install (?!--require-hashes -r requirements-pipeline\.lock)", cmd):
                    bad.append((f, n, "a package without its digest"))
                if set(droits(d, j).values()) - {"read"}:
                    bad.append((f, n, "a right to write", droits(d, j)))
                emb = re.search(r'moisson\.py emballer "\$RUNNER_TEMP/moisson\.zip" (.+)', cmd)
                continue
            ecrivains += 1
            if set(uses) - {"", "actions/checkout", "actions/download-artifact"} or re.search(r"\b(pip|npm|python) ", cmd):
                bad.append((f, "the writing job installs or runs something", uses))
            prog = set(re.findall(r"scripts/([\w.]+)", cmd))
            deb = re.search(r'moisson\.py deballer "\$RUNNER_TEMP/moisson\.zip" (.+)', cmd)
            add = re.findall(r"git add (.+)", cmd)
            if prog != {"moisson.py", "git_push_retry.sh"} or not deb or add != [deb.group(1)] or not emb or emb.group(1) != deb.group(1) \
                    or cmd.index("deballer") > cmd.index("git add"):
                bad.append((f, "not the folders checked, or another program", sorted(prog), add))
            if "secrets." in json.dumps(etapes):
                bad.append((f, "a secret in the writing job"))
    rap = yaml.safe_load(c.wf["rapports"])
    for n, j in rap["jobs"].items():
        if "uses" in j:
            if j["uses"] != "./.github/workflows/suptracker-lecture.yml":
                bad.append(("rapports", n, j["uses"]))
        elif droits(rap, j).get("contents", "none") not in ("read", "none") or re.search(r"pip install|scripts/", commandes(j)):
            bad.append(("rapports", n, "writes, or runs a harvest"))
    taches = yaml.safe_load(c.wf["data"])["jobs"]
    son, ecr = taches["probe"]["steps"], taches["probe-ecrire"]["steps"][-1]["run"]     # split in two since audit 14: one reads, the other writes
    if (son[0].get("with") or {}).get("persist-credentials") is not False or any("token" in json.dumps(e.get("env") or {}) for e in son) \
            or not 0 <= ecr.find("scripts/moisson.py deballer") < ecr.find("git add"):
        bad.append("the data workflow's probe keeps the key")
    return not bad and ecrivains == len(MOISSONS), f"{ecrivains} harvests; {bad[:4]}"


def depot(d: Path) -> Path:
    r = d / "r"
    for x, t in (("s/data/jpo/a.csv", "a\n1\n"), ("s/data/jpo/sites/b.csv.gz", "b"), ("s/data/jpo/vieux.txt", "v"), ("s/data/rncp/x.json", "{}"), ("s/code.py", "1")):
        (r / x).parent.mkdir(parents=True, exist_ok=True)
        (r / x).write_text(t)
    for a in (("init", "-q", "-b", "main"), ("config", "user.name", "t"), ("config", "user.email", "t@example.invalid"), ("config", "commit.gpgsign", "false"),
              ("add", "."), ("commit", "-q", "-m", "i")):
        subprocess.run(["git", *a], cwd=r, check=True, capture_output=True)
    return r / "s"


def etat(s: Path) -> dict:
    return {str(p.relative_to(s)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(s.rglob("*")) if p.is_file()}


@check("MO2 what was read arrives byte for byte, and nothing else moves")
def mo2(c: Ctx):
    bad = []
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "1").mkdir(), (Path(t) / "2").mkdir()
        lit, ecrit, z = depot(Path(t) / "1"), depot(Path(t) / "2"), Path(t) / "m.zip"
        if c.M.emballer(z, ["data/jpo"], lit) != 0 or c.M.deballer(z, ["data/jpo"], ecrit) != 0:
            bad.append("an empty harvest is not empty")
        (lit / "data/jpo/a.csv").write_text("a\n2\n")
        (lit / "data/jpo/neuf").mkdir()
        (lit / "data/jpo/neuf/www.site.fr_page.links.json").write_bytes(b"\x00\xff{}")
        (lit / "data/jpo/vieux.txt").unlink()
        (lit / "code.py").write_text("pwned")                              # a hostile reader changes more than its folder
        (lit / "data/rncp/x.json").write_text("pwned")
        avant = etat(ecrit)
        for _ in range(2):                                                 # kept twice (each part, then the end): the same archive
            n = c.M.emballer(z, ["data/jpo"], lit)
        if n != 3 or c.M.deballer(z, ["data/jpo"], ecrit) != 3:
            bad.append(("files", n))
        voulu = {**avant, **{k: v for k, v in etat(lit).items() if k.startswith("data/jpo/")}}
        voulu.pop("data/jpo/vieux.txt")
        if etat(ecrit) != voulu:
            bad.append("the written folder is not the one read")
    return not bad, str(bad or "3 files of 3")


def hostile(z: Path, chemin="data/jpo/a.csv", octets=b"x", avant=None, sha=None, noms=None, suppr=None, manifeste=None, lien=False):
    m = manifeste if manifeste is not None else {"fichiers": [] if suppr else [{"chemin": chemin, "avant": avant, "sha256": sha or hashlib.sha256(octets).hexdigest()}],
                                                 "supprimes": [{"chemin": suppr, "avant": avant}] if suppr else []}
    with zipfile.ZipFile(z, "w") as f:
        for n in noms if noms is not None else ([] if suppr else ["f/" + chemin]):
            i = zipfile.ZipInfo(n)
            if lien:
                i.external_attr = 0o120777 << 16
            f.writestr(i, octets)
        f.writestr("moisson.json", json.dumps(m))


@check("MO3 a hostile archive is refused whole, nothing is written")
def mo3(c: Ctx):
    bad, n = [], 0
    chemins = ["../x.csv", "/etc/x.csv", "data/jpo/../../code.csv", "data/jpo/../rncp/x.json", "data/rncp/x.json", "data/jpoo/x.csv", "code.py", "data/jpo/x.py",
               "data/jpo/x.sh", "data/jpo/x.yml", "data/jpo/x.duckdb", "data/jpo/.gitattributes", "data/jpo/.git/config.txt", "data/jpo/a b.csv", "data/jpo/a\n.csv",
               "data/jpo/\u202e.csv", "data\\jpo\\x.csv", "data/jpo/x", "data/jpo//x.csv", "data/entrepot.json", ".github/workflows/x.json", "data/jpo/-x.csv", 7, None]
    with tempfile.TemporaryDirectory() as t:
        s, z = depot(Path(t)), Path(t) / "m.zip"
        avant = etat(s)
        garde = c.M.empreinte_git(s, "data/jpo/a.csv")
        cas = [(repr(x), dict(chemin=x)) for x in chemins if isinstance(x, str)] + [(f"deleted {x!r}", dict(suppr=x)) for x in ("code.py", "data/rncp/x.json", "../x.csv")]
        cas += [(repr(x), dict(manifeste={"fichiers": [{"chemin": x, "avant": None, "sha256": ""}], "supprimes": []}, noms=[])) for x in (7, None)]
        cas += [("a wrong digest", dict(avant=garde, sha="0" * 64)), ("an unlisted file", dict(avant=garde, noms=["f/data/jpo/a.csv", "f/data/jpo/z.csv"])),
                ("a listed file missing", dict(avant=garde, noms=[])), ("no list", dict(manifeste={})), ("a list that is not one", dict(manifeste=[1]))]
        for nom, kw in cas:
            hostile(z, **kw)
            n += 1
            try:
                c.M.deballer(z, ["data/jpo"], s)
                bad.append(("accepted", nom))
            except (ValueError, KeyError, TypeError):
                pass
            if etat(s) != avant:
                return False, f"written: {nom}"
        with zipfile.ZipFile(z, "w") as f:                                 # one good file first, one bad after: nothing written
            f.writestr("f/data/jpo/bon.csv", "x"), f.writestr("f/code.py", "x")
            f.writestr("moisson.json", json.dumps({"fichiers": [{"chemin": x, "avant": None, "sha256": hashlib.sha256(b"x").hexdigest()} for x in ("data/jpo/bon.csv", "code.py")], "supprimes": []}))
        # a link already in the branch would send the write elsewhere; a link in the archive is written as a plain file
        (s / "data/jpo/lien").symlink_to(s / "data/rncp")
        for nom, faire in (("good then bad", None), ("through a link", dict(chemin="data/jpo/lien/x.json")), ("onto a link", "f")):
            if faire == "f":
                (s / "data/jpo/l.csv").symlink_to(s / "code.py")
                faire = dict(chemin="data/jpo/l.csv")
            if faire:
                hostile(z, **faire)
            n += 1
            try:
                c.M.deballer(z, ["data/jpo"], s)
                bad.append(("accepted", nom))
            except ValueError:
                pass
        (s / "data/jpo/l.csv").unlink(), (s / "data/jpo/lien").unlink()
        if etat(s) != avant:
            bad.append("something was written")
        hostile(z, chemin="data/jpo/l2.csv", octets=b"/etc/passwd", lien=True)
        if c.M.deballer(z, ["data/jpo"], s) != 1 or (s / "data/jpo/l2.csv").is_symlink():
            bad.append("a link of the archive became a link")
        for attr, v in (("MAX_FICHIER", 5), ("MAX_TOTAL", 5), ("MAX_NOMBRE", 1)):
            vrai = getattr(c.M, attr)
            setattr(c.M, attr, v)
            hostile(z, chemin="data/jpo/gros.csv", octets=b"0123456789")
            try:
                c.M.deballer(z, ["data/jpo"], s)
                bad.append(("accepted", attr))
            except ValueError:
                pass
            setattr(c.M, attr, vrai)
        for dossiers in ([], ["data"], ["."], ["../x"], ["data/jpo", ".github"], ["data/../x"]):
            try:
                c.M.deballer(z, dossiers, s)
                bad.append(("folders", dossiers))
            except ValueError:
                pass
    return not bad, f"{n} archives; {bad[:4]}"


@check("MO4 a file changed on the branch meanwhile is never overwritten")
def mo4(c: Ctx):
    bad = []
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "1").mkdir(), (Path(t) / "2").mkdir()
        lit, ecrit, z = depot(Path(t) / "1"), depot(Path(t) / "2"), Path(t) / "m.zip"
        (lit / "data/jpo/a.csv").write_text("read\n")
        (lit / "data/jpo/vieux.txt").unlink()
        c.M.emballer(z, ["data/jpo"], lit)
        for f in ("data/jpo/a.csv", "data/jpo/vieux.txt"):
            (ecrit / f).write_text("another run\n")
            subprocess.run(["git", "commit", "-qam", "x"], cwd=ecrit, check=True)
            try:
                c.M.deballer(z, ["data/jpo"], ecrit)
                bad.append(("overwritten", f))
            except ValueError as e:
                if "a changé sur la branche" not in str(e):
                    bad.append(str(e))
            if (ecrit / f).read_text() != "another run\n":
                bad.append(("lost", f))
            subprocess.run(["git", "revert", "--no-edit", "HEAD"], cwd=ecrit, check=True, capture_output=True)
    return not bad, str(bad or "the other run's file stays")


@check("MO5 the daily reading is written every 30 minutes, one part at a time")
def mo5(c: Ctx):
    rap, bad = yaml.safe_load(c.wf["rapports"]), []
    j = rap["jobs"]
    st = j["live"].get("strategy") or {}
    if st.get("max-parallel") != 1 or st.get("fail-fast") is not False or len(st["matrix"]["partie"]) != 5 or "budget_part" not in j["live"]["with"]["budget"]:
        bad.append("five parts, one after the other")
    if "live" not in j["grilles"]["needs"] or "grilles" not in j["profil"]["needs"] or any("!cancelled()" not in j[x]["if"] for x in ("grilles", "profil")):
        bad.append("the grids after the reports, the profile after the grids, even when one failed")
    prog = re.search(r"python3 - <<'EOF'.*?\n(.*?)\n\s*EOF", c.wf["rapports"], re.S).group(1)
    import textwrap
    with tempfile.TemporaryDirectory() as d:
        out = subprocess.run([sys.executable, "-c", textwrap.dedent(prog)], cwd=d, capture_output=True, text=True, env={"EVENT": "schedule", "SCHEDULE": "17 4 * 12,1-3 *", "PATH": "/usr/bin:/bin"}).stdout
    if "mode=quotidien" not in out or "budget_part=30\n" not in out:
        bad.append(("the daily part is not 30 minutes", out[:120]))
    lec = yaml.safe_load(c.wf["lecture"])
    if list(lec[True]) != ["workflow_call"] or lec.get("concurrency"):
        bad.append("the reading starts by itself, or waits for its own caller")
    noms = re.findall(r"name: (moisson\S.*)", c.wf["lecture"])
    if len(noms) != 2 or len(set(noms)) != 1 or "inputs.partie" not in noms[0] or "inputs.mode" not in noms[0]:
        bad.append(("one archive per part", noms))
    if any("if: always()" not in c.wf[f].split("\n  ecrire:\n")[1].split("steps:")[0] for f in ("lecture", "criteres", "francetravail")):
        bad.append("what was read before a stop is lost")
    return not bad, str(bad or "5 × 30 minutes, then the grids, then the profile")


def mutants(c: Ctx):
    def m_(s, a, b):
        assert a in s, a
        return s.replace(a, b, 1)
    j, lec, rap, s = c.wf["jpo"], c.wf["lecture"], c.wf["rapports"], c.src
    yield "MO1", "the reader keeps the key", {"jpo": m_(j, "persist-credentials: false", "persist-credentials: true")}
    yield "MO1", "every job can write", {"lecture": m_(lec, "permissions:\n  contents: read", "permissions:\n  contents: write")}
    yield "MO1", "the writer installs a package", {"jpo": j.replace("          python3 scripts/moisson.py deballer", "          pip install httpx\n          python3 scripts/moisson.py deballer")}
    yield "MO1", "the writer commits more", {"jpo": m_(j, "git add data/jpo", "git add data")}
    yield "MO1", "another folder accepted", {"jpo": m_(j, 'deballer "$RUNNER_TEMP/moisson.zip" data/jpo', 'deballer "$RUNNER_TEMP/moisson.zip" data/jpo data/rncp')}
    yield "MO1", "a package without its digest", {"jpo": m_(j, "pip install --require-hashes -r requirements-pipeline.lock", "pip install httpx==0.29.0")}
    yield "MO2", "deletions forgotten", {"moisson": m_(s, '(base / x["chemin"]).unlink(missing_ok=True)', "pass")}
    yield "MO2", "everything packed", {"moisson": m_(s, '"HEAD", "--", *dossiers', '"HEAD", "--"').replace('_git("add", "-A", "--", *dossiers, cwd=racine)', '_git("add", "-A", cwd=racine)')}
    yield "MO3", "any folder", {"moisson": m_(s, 'any(chemin.startswith(d + "/") for d in dossiers) and ', "")}
    yield "MO3", "a neighbour's name", {"moisson": m_(s, 'chemin.startswith(d + "/")', "chemin.startswith(d)")}
    yield "MO3", "any kind of file", {"moisson": m_(s, " and chemin.lower().endswith(SUFFIXES)", "")}
    yield "MO3", "digest not read", {"moisson": m_(s, 'if hashlib.sha256(octets).hexdigest() != x["sha256"]:', "if False:")}
    yield "MO3", "links followed", {"moisson": m_(s, "if cible.is_symlink() or cible.resolve() != cible or cible.is_dir():", "if False:")}
    yield "MO3", "no size limit", {"moisson": m_(s, "if any(i.file_size > MAX_FICHIER for i in infos) or sum(i.file_size for i in infos) > MAX_TOTAL:", "if False:")}
    yield "MO3", "unlisted files let through", {"moisson": m_(s, 'set(noms) != {MANIFESTE} | {"f/" + x["chemin"] for x in fichiers}', "False")}
    yield "MO4", "the branch not looked at", {"moisson": m_(s, 'if empreinte_git(base, x["chemin"]) != x["avant"]:', "if False:")}
    yield "MO5", "the parts at the same time", {"rapports": m_(rap, "max-parallel: 1", "max-parallel: 5")}
    yield "MO5", "one part of 150 minutes", {"rapports": m_(rap, "// 5)}", "// 1)}")}
    yield "MO5", "a stopped reading lost", {"lecture": m_(lec, "    if: always()          # what was read before a stop is kept\n", "")}


@check("MO6 every seeded bug is caught by the check it targets")
def mo6(c: Ctx):
    fns, n, rates = {x.split()[0]: f for x, f in CHECKS}, 0, []
    for cible, nom, over in mutants(c):
        try:
            ok = fns[cible](Ctx(**over))[0]
        except Exception:  # noqa: BLE001  (a mutant that breaks the code is caught)
            ok = False
        n += 1
        if ok:
            rates.append((cible, nom))
    return not rates, f"{n} mutants; survivors {rates}"


def run() -> list[dict]:
    out, c = [], Ctx()
    for name, fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": detail})
    return out


if __name__ == "__main__":
    res = run()
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"])
    sys.exit(any(not r["ok"] for r in res))
