"""Red team of sprint 8.2: the page script is written by domain (front/) and still served as one file.

    python scripts/redteam_decoupe.py

DC1 front/ and static/app.js agree, re-derived without decoupe.py: the files in the order of their names, end to end, are the script byte for
    byte; a file starts at a line start; every top-level name is written once
DC2 the student still receives one script: the page asks for app.js once and for no file of front/, no address serves one, the deployment
    leaves front/ and the saved copies out and keeps app.js; git ignores the saved copies
DC3 the rule, on a copy kept in git: a side is written over without a question only when its bytes are those of the last agreement (the tool's last
    run if HEAD has not moved since, else HEAD). A table of scenarios in both directions, every loss three reviews found among them, then random histories;
    after each command an oracle that takes nothing from the tool says whether it had to write or to refuse, and that the version written over
    is an agreement or is saved in reports/decoupe/; one mutant for each clause; the command line on the real script
DC4 a script the table no longer fits is refused with the name of the domain, and nothing is written; a cut inside a text is refused by Node
DC5 every seeded difference is caught
"""
from __future__ import annotations

import contextlib
import hashlib
import io
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import types
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import decoupe as D  # noqa: E402
import jstext  # noqa: E402

CHECKS: list = []
for _k in [k for k in os.environ if k.startswith("GIT_")]:      # run from a git hook, the copies would be taken for the repository itself
    del os.environ[_k]


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


def copie(d: str) -> Path:
    root = Path(d) / "suptracker"
    (root / "suptracker" / "static").mkdir(parents=True)
    shutil.copy2(jstext.APP_JS, root / "suptracker" / "static" / "app.js")
    shutil.copytree(ROOT / "front", root / "front")
    return root


@check("DC1 the files of front/, in the order of their names, are app.js byte for byte; every top-level name is written once")
def dc1():
    files = sorted((ROOT / "front").iterdir())
    parts = [p.read_bytes() for p in files]
    app = jstext.APP_JS.read_bytes()
    same = hashlib.sha256(b"".join(parts)).hexdigest() == hashlib.sha256(app).hexdigest()
    lines = [p.name for p, b in zip(files, parts) if not b or not b.endswith(b"\n")]
    names = re.findall(rb"^(?:async )?(?:function|const|let|class) ([\w$]+)", b"".join(parts), re.M)
    twice = sorted({n.decode() for n in names if names.count(n) > 1})
    big = max(b.count(b"\n") for b in parts)
    bad = D.ecarts()
    return same and not lines and not twice and not bad and len(files) > 6 and big < 1500, \
        f"{len(files)} files, the longest {big} lines, {len(names)} top-level names; same {same}; cut in a line {lines}; twice {twice}; {bad}"


@check("DC2 one script for the student: nothing of front/ is asked for, served or deployed")
def dc2():
    import bundle
    from fastapi.testclient import TestClient
    from suptracker import api
    html = (ROOT / "suptracker" / "static" / "index.html").read_text(encoding="utf-8")
    asked = re.findall(r'<script src="([^"]+)"', html)
    names = [p.name for p in (ROOT / "front").iterdir()]
    cl = TestClient(api.app, raise_server_exceptions=False)
    served = [u for n in names[:3] for u in (f"/front/{n}", f"/static/front/{n}", f"/static/{n}", f"/static/../front/{n}", f"/static/%2e%2e/%2e%2e/front/{n}")
              if (r := cl.get(u)).status_code == 200 and "javascript" in r.headers.get("content-type", "")]
    one = cl.get("/static/app.js", headers={"accept-encoding": "identity"}).content == jstext.APP_JS.read_bytes()
    with tempfile.TemporaryDirectory() as d:            # what the deployment deletes before it packs the folder (bundle.py --elaguer)
        root = copie(d)
        for n in (".vercelignore", ".gitattributes"):
            shutil.copy(ROOT / n, root / n)
        (root / "reports" / "decoupe").mkdir(parents=True)
        (root / "reports" / "decoupe" / "app-x.js").write_text("x")
        bundle.prune(root)
        packed = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
    hors_git = git(ROOT, "check-ignore", "reports/decoupe/app-x.js") is not None
    ok = asked == ["/static/entree.js", "/static/app.js"] and not served and one and hors_git and packed == [".vercelignore", "suptracker/static/app.js"]
    return ok, f"asked {asked}; served {served}; one file {one}; packed {packed}; reports/decoupe/ ignored by git {hors_git}"


# ------------------------------------------------------------------------------------------------ DC3: the rule, on a small script of its own
TABLE = (("01-un", "", ""), ("02-deux", "DEUX", ""), ("03-trois", "TROIS", ""))


def loin(n: str) -> str:
    return "".join(f"const {n}{k} = {k};\n" for k in range(7))                  # git keeps two edits apart when enough lines stand between


PETIT = {"01-un.js": loin("a") + "const un = 0;\n" + loin("b"),
         "02-deux.js": "const DEUX = 2;\n" + loin("c") + "const val = 0;\n" + loin("d") + "const repere = 0;\n" + loin("e") + "f({\n});\nconst proche = 0;\n" + loin("g"),
         "03-trois.js": "const TROIS = 3;\n" + loin("h") + "const autre = 0;\n" + loin("i")}
BLOC = re.compile(rb"<{7} .*?>{7} [^\n]*\n", re.S)


def git(root: Path, *a: str) -> bytes | None:
    r = subprocess.run(["git", "-c", "user.email=rt@example.invalid", "-c", "user.name=rt", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *a], cwd=root, capture_output=True)
    return None if r.returncode else r.stdout


def modele(d: Path) -> Path:
    """The repository every scenario starts from: app.js alone, then both sides in agreement."""
    root = d / "modele"
    (root / "suptracker" / "static").mkdir(parents=True)
    (root / D.APP).write_bytes("".join(PETIT.values()).encode())
    (root / ".gitignore").write_text("reports/\n")
    git(root, "init", "-q", "-b", "main", "--template=")
    for k, v in (("user.email", "rt@example.invalid"), ("user.name", "rt"), ("commit.gpgsign", "false"), ("core.autocrlf", "false"), ("gc.auto", "0"), ("core.logAllRefUpdates", "true")):
        git(root, "config", k, v)
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "app.js alone")
    (root / "front").mkdir()
    for n, s in PETIT.items():
        (root / "front" / n).write_bytes(s.encode())
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "agreed")
    return root


class Jeu:
    """A scenario played step by step. C is the side the command writes over, L the side it reads: the same steps serve both directions.
    After every command, `juge` says what the rule asks, with nothing taken from the tool: it reads the files, git and reports/decoupe/ itself."""

    def __init__(self, depart: Path, d: str, M, sens: str):
        self.M, self.sens, self.root, self.bad, self.dernier, self.edit = M, sens, Path(d) / "copie", [], {}, None
        shutil.copytree(depart, self.root)
        M.illisibles = lambda files: self.pendant()

    def pendant(self) -> list:
        """What the person saves in an editor while Node reads."""
        fait, self.edit = self.edit, None
        if fait:
            self.pas(fait)
        return []

    def fichiers(self, qui: str) -> list[Path]:
        front = (qui == "C") == (self.sens == "decouper")
        return sorted((self.root / "front").glob("*.js")) if front else [self.root / D.APP]

    def texte(self, qui: str) -> bytes:
        return b"".join(p.read_bytes() for p in self.fichiers(qui) if p.exists())

    def entier(self, qui: str) -> bool:
        files = self.fichiers(qui)
        return len(files) == (1 if files == [self.root / D.APP] else len(TABLE)) and files[0].exists()

    def etat(self) -> dict:
        return {p: p.read_bytes() for p in [self.root / D.APP, *(self.root / "front").rglob("*")] if p.is_file()}

    def tete(self) -> bytes | None:
        """The commit HEAD is on and the moves that led there, read in git's own journal."""
        if not (self.root / ".git").exists() or not (t := git(self.root, "rev-parse", "HEAD", "--git-path", "logs/HEAD")):
            return None
        journal = (self.root / t.split(b"\n")[1].decode()).read_bytes().splitlines()
        return b" ".join([t[:40], *(m for m in journal if m[:40] != m[41:81])])

    def convenu(self) -> bytes | None:
        """The last agreement: the last command that left both sides the same, if HEAD has not moved since; else HEAD, if both agree in it."""
        tete = self.tete()
        if tete is None:
            return None
        if self.dernier.get(self.root, (b"",))[0] == tete:
            return self.dernier[self.root][1]
        front = b"".join(git(self.root, "show", f"HEAD:{n}") for n in sorted(git(self.root, "ls-tree", "-r", "--name-only", "HEAD", "front/").decode().split()))
        return front if front and front == git(self.root, "show", f"HEAD:{D.APP}") else None

    def note(self) -> None:
        if (tete := self.tete()) and self.texte("C") == self.texte("L"):
            self.dernier[self.root] = tete, self.texte("L")

    def lance(self, force: bool = False, attendu: str = "", mot: str = "") -> None:
        edite, sorti, refus = self.edit, io.StringIO(), ""
        avant, cible, lu, convenu = self.etat(), self.texte("C"), self.texte("L"), self.convenu()
        try:
            with contextlib.redirect_stdout(sorti):
                self.M.accorder(self.sens, self.root, force)
        except self.M.Ecart as e:
            refus = str(e)
        self.issue = "refused" if refus else "same" if avant == self.etat() else "written"
        qui, apres = f"{self.sens}{' --force' * force}", self.etat()
        gardes = {p.read_bytes(): p for p in (self.root / "reports" / "decoupe").glob("*")}
        libre = not cible or cible == lu or cible == convenu and b"<<<<<<<" not in cible
        dire = lambda quoi: self.bad.append(f"{qui}: {quoi}")  # noqa: E731
        if refus and apres != avant and not edite:
            dire("written in spite of the refusal")
        if not refus:
            if self.texte("L") != lu or self.texte("C") != lu:
                dire("the side that was read did not reach the other, or changed")
            if not libre and cible not in gardes:
                dire("LOST: a version that is no agreement was written over and not saved")
            if not libre and not force:
                dire("a version that is no agreement was written over without a question")
            if cible not in (b"", lu) and not (cible in gardes and str(gardes[cible]) in sorti.getvalue()):
                dire("the side written over is not saved, or the place not said")
        if refus and not mot and not edite:
            la, ici = (t.decode().split("\n") for t in (cible, lu))
            seules = [f"-{n}" for n in la if n and n not in ici][:9] + [f"+{n}" for n in ici if n and n not in la][:9]
            if "not shown" in refus:                # cut: the first lines alone, and only in the table, where the side is whole
                seules = seules[:9] if self.exige else []
            if m := [n for n in (*seules, "--force") if n.replace("\r", "<CR>") not in refus]:
                dire(f"the refusal does not say {m}")
            if libre or force:
                dire(f"a needless refusal: {refus[:80]}")
        if mot and mot not in refus:
            dire(f"not refused with « {mot} »: {refus[:120] or 'written'}")
        if attendu and attendu != ("refuse" if refus else "run"):
            dire(f"{attendu} expected, {refus[:120] or 'written'}")
        if not refus:
            self.note()

    def pas(self, etape: str) -> None:
        verbe, _, suite = etape.partition(" ")
        if verbe in ("C", "L", "CL"):
            for qui in verbe:
                self.change(qui, suite)
        elif verbe in ("run", "refuse", "force", "command"):
            self.lance(verbe == "force", {"force": "run", "command": ""}.get(verbe, verbe))
        elif verbe == "stop":                       # refused with this word, --force or not
            self.lance(False, "refuse", suite)
            self.lance(True, "refuse", suite)
        elif verbe in ("check", "badcheck"):
            self.M.ROOT, self.M.ecarts.__defaults__ = self.root, (self.root,)
            avant = self.convenu(), self.texte("C") == self.texte("L"), self.texte("L")
            with contextlib.redirect_stdout(io.StringIO()):
                code = self.M.main([])
            if code != (verbe == "badcheck"):
                self.bad.append(f"the plain check answers {code}")
            if not code and avant[1]:
                self.dernier[self.root] = self.tete(), avant[2]
        elif verbe == "during":
            self.edit = suite
        elif verbe == "commit":
            git(self.root, "add", "-A")
            git(self.root, "commit", "-q", "--allow-empty", "-m", "x", *suite.split())
        elif verbe == "elsewhere":                  # a commit that leaves this work out
            git(self.root, "commit", "-q", "--allow-empty", "-m", "something else")
        elif verbe == "merge":
            git(self.root, "merge", "-q", "--no-ff", "--no-edit", *suite.split())
        elif verbe == "branch":
            git(self.root, "checkout", "-q", "-b", *suite.split())
        elif verbe == "on":
            git(self.root, "checkout", "-q", suite)
        elif verbe == "git":
            git(self.root, *suite.split())
        elif verbe in ("clone", "worktree"):
            neuf = self.root.parent / verbe
            git(self.root, *(("clone", "-q", "--depth", "1", f"file://{self.root}", str(neuf)) if verbe == "clone" else ("worktree", "add", "-q", "--detach", str(neuf))))
            self.root = neuf
        elif verbe == "nogit":
            shutil.rmtree(self.root / ".git")
            if suite:
                git(self.root, "init", "-q")
        elif verbe == "unknown":
            p = self.root / "front" / suite
            p.parent.mkdir(exist_ok=True)
            p.write_text("let y;\n")
        else:
            raise ValueError(etape)

    def change(self, qui: str, quoi: str) -> None:
        """`val=3`: another value; `+x`: a new line; `-x`: that line taken out; the rest by name."""
        files = self.fichiers(qui)
        if quoi in ("absent", "one file less"):
            for p in files if quoi == "absent" else files[-1:]:
                p.unlink()
            if quoi == "absent":                    # git takes an empty folder away
                files[0].parent.rmdir()
            return
        files = files[-1:] if quoi == "no line end" else files
        nom, _, n = quoi.partition("=")
        cle = nom if nom == "settled" else "=" if n else quoi[0] if quoi[0] in "+-" else quoi
        ou, par = {"-": (rb"^const %s = \d+;\n" % nom[1:].encode(), b""), "+": (rb"^const repere = \d+;\n", rb"\g<0>const %s = 1;\n" % quoi[1:].encode()), "=": (rb"^const %s = \d+;" % nom.encode(), f"const {nom} = {n};".encode()),
                   "crlf": (rb"\n", rb"\r\n"), "no line end": (rb"\n\Z", b""), "neighbour twice": (rb"^\}\);\n", rb"\g<0>\g<0>"),
                   "settled": (BLOC, b"const val = %s;\n" % n.encode())}[cle]
        faits = 0
        for p in files:
            s, k = re.subn(ou, par, p.read_bytes(), flags=0 if cle == "settled" else re.M)
            p.write_bytes(s)
            faits += k
        if not faits and self.exige:
            raise LookupError(f"{quoi}: nothing to change, the scenario proves nothing")

    exige = True


DEUX = "branch autre; CL val=1; commit; on main; CL val=2; commit; merge autre"           # a conflict on both sides
OUBLI = "branch autre; CL +neuve; commit; on main; C +oubliee; commit; merge autre"        # git's marks on C only, around a forgotten line
SCENARIOS = {
    # the usual days: what the person types is « run », nothing to force
    "the command after each edit": "L val=1; run; L val=2; run; L val=1; run; commit; L val=5; run; run",
    "the edit undone": "L val=1; run; L val=0; run; L val=1; run",
    "both branches touched both sides, no conflict": "branch autre; CL autre=1; commit; on main; CL val=1; commit; merge autre; run; L val=2; run",
    "a branch that touched one side is merged in, --no-commit": "branch autre; L autre=1; commit; on main; CL val=1; commit; merge --no-commit autre; run; commit; L val=2; run",
    "a clone without its history, HEAD in agreement": "CL val=1; commit; clone; L val=2; run",
    "a branch for the work, back on main": "branch b; L val=1; run; commit; on main; L val=2; run",
    "a new branch in the middle of the work": "L val=1; run; branch b; L val=2; run",
    "a side without any file": "C absent; run; L val=1; run",
    "taken back from git, checked, edited": "L val=1; run; git checkout -q -- .; check; L val=2; run",
    # a forgotten edit
    "an edit on the other side": "C val=1; L autre=1; refuse; force; L val=2; run",
    "an edit committed on one side only": "C +oubliee; commit; L autre=1; refuse; force; commit; L val=2; run",
    "a line taken out of one side": "CL +x; commit; C -x; commit; refuse; L -x; run",
    "forgotten, then a merge": "branch autre; CL autre=1; commit; on main; C +oubliee; commit; merge autre; refuse; L +oubliee; run",
    "forgotten, a merge under way": "branch autre; CL autre=1; commit; on main; C +oubliee; commit; merge --no-commit autre; refuse; force",
    "forgotten on the branch merged in": "branch autre; C +oubliee; commit; on main; CL autre=1; commit; merge autre; refuse",
    "forgotten on the branch, a merge under way": "branch autre; C +oubliee; commit; on main; CL autre=1; commit; merge --no-commit autre; refuse",
    "one file of the side is gone": "C one file less; L val=1; command",
    "saved while Node reads: the side written over": "L val=1; during C autre=9; refuse; force",
    "saved while Node reads: the side read": "L val=1; during L autre=9; refuse; run",
    "saved while the plain check runs": "during C autre=9; check; L val=1; refuse",
    # a value put back
    "a value put back": "CL val=6; commit; C val=0; refuse; commit; refuse",
    "a value put back after a run": "L val=6; run; C val=0; refuse; git add -A; refuse; commit; refuse",
    "agreed by hand, run, put back": "CL val=6; run; C val=0; refuse",
    "a value put back after a run, stash and pop": "L val=6; run; C val=0; git stash -q; git stash pop -q; refuse",
    "a value put back, then a merge": "branch autre; CL autre=1; commit; on main; CL val=6; commit; C val=0; commit; merge autre; refuse",
    "a value put back, a merge under way": "branch autre; CL autre=1; commit; on main; CL val=6; commit; C val=0; commit; merge --no-commit autre; refuse",
    "a value put back by the branch merged in": "branch autre; CL val=6; commit; C val=0; commit; on main; CL autre=1; commit; merge autre; refuse",
    "a value put back to that of an older run": "L val=6; run; commit; CL val=7; commit; C val=6; refuse",
    "a value put back to that of a run made before leaving": "branch b; L val=6; run; commit; on main; C val=6; refuse",
    "amend over the agreement": "CL val=6; commit; C val=0; commit --amend; refuse",
    "amend after a run": "L val=6; run; commit; C val=0; commit --amend; refuse",
    "squash over the agreement": "branch autre; CL val=6; commit; C val=0; commit; on main; git merge -q --squash autre; commit; refuse",
    # a conflict
    "a forgotten edit inside git's marks": f"{OUBLI}; refuse; commit; refuse; force",
    "a forgotten value inside git's marks": "branch autre; CL val=1; commit; on main; C val=2; commit; merge autre; refuse; commit; refuse",
    "forgotten by the branch merged in, inside the marks": "branch autre; C +oubliee; commit; on main; CL +neuve; commit; merge autre; refuse",
    "a conflict on both sides": f"{DEUX}; badcheck; stop merge conflict; L settled=3; refuse; force; commit; L val=4; run",
    "settled differently on each side": f"{DEUX}; C settled=1; L settled=2; refuse; commit; refuse",
    "settled differently, ours kept, committed": f"{DEUX}; C settled=2; L settled=1; commit; refuse",
    "the marks committed on both sides": f"{DEUX}; commit; L settled=3; refuse; force",
    # the bytes themselves
    "a repeated neighbour line": "C neighbour twice; L proche=1; refuse; force",
    "a repeated neighbour line, committed": "C neighbour twice; commit; L proche=1; refuse",
    "Windows line ends in the side written over": "C crlf; L val=1; refuse; force",
    "Windows line ends in the side read": "L crlf; stop CRLF",
    "the last line end gone in the side written over": "C no line end; refuse; L val=1; refuse",
    "the last line end gone in the side read": "L no line end; stop line end",
    # what git no longer says
    "a clone without its history, one side committed alone": "C +oubliee; commit; clone; L autre=1; refuse",
    "a clone without its history, a merge": "branch autre; CL autre=1; commit; on main; C +oubliee; commit; merge autre; clone; refuse",
    "no git": "nogit; L val=1; refuse; force; run",
    "no commit yet": "nogit init; L val=1; refuse; force",
    "another commit since the run": "L val=6; run; elsewhere; L val=7; refuse",
    "the work put aside since the run": "L val=6; run; git stash -q; L val=7; refuse",
    "the run of another worktree": "CL autre=1; commit; L val=6; run; worktree; elsewhere; git reset -q --hard HEAD~1; C val=6; refuse",      # HEAD has moved as often in both
    # what is in no table
    "an unknown file": "unknown 28-suite.js; stop front/28-suite.js",
    "a subfolder": "unknown sous/x.js; stop front/sous",
    "the hidden file of an open editor": "unknown .02-b.js.swp; L val=6; run",
    # the rule's own limits: written, because the bytes written over are an agreement (HEAD's, or the last run's)
    "LIMIT, a value put back to HEAD's by a merge not committed": "branch autre; CL val=6; commit; C val=0; commit; on main; merge --no-commit autre; run",
    "LIMIT, a conflict where C keeps exactly HEAD's text": f"{DEUX}; C settled=2; L settled=1; run",
    "LIMIT, L taken back from git after a run": "L val=6; run; git checkout -q -- .; C val=6; L autre=1; run",
}
SCENARIOS["an open branch that knows only app.js"] = "branch vieille HEAD~1; L val=9; commit; on main; CL autre=1; commit; on vieille; merge main; refuse; force; commit; L val=1; run"
SENS = {"an open branch that knows only app.js": ("decouper",)}                          # it never had front/


def module(ancien: str = "", nouveau: str = "") -> types.ModuleType:
    """decoupe.py on the small table, with one line changed for a mutant."""
    src = Path(D.__file__).read_text(encoding="utf-8")
    for a, b in zip(ancien.split(" ;; "), nouveau.split(" ;; ")) if ancien else ():
        if src.count(a) != 1:
            raise LookupError(f"{a!r} x{src.count(a)}")
        src = src.replace(a, b)
    m = types.ModuleType("decoupe_essai")
    m.__file__ = D.__file__
    exec(compile(src, "decoupe_essai", "exec"), m.__dict__)  # noqa: S102 - our own source
    m.DOMAINES = TABLE
    m.pieces.__defaults__ = (TABLE,)
    return m


def joue(depart: Path, M, titre: str) -> list[str]:
    bad = []
    for s in SENS.get(titre, ("decouper", "assembler")):
        with tempfile.TemporaryDirectory() as d:
            x = Jeu(depart, d, M, s)
            try:
                for etape in SCENARIOS[titre].split("; "):
                    x.pas(etape)
            except Exception as e:  # noqa: BLE001 - a mutant that breaks the scenario is seen
                x.bad.append(f"{etape}: {type(e).__name__}: {e}")
            bad += [f"{titre} / {b}" for b in x.bad]
    return bad


GESTES = ("L val=%d", "C val=%d", "CL val=%d", "L autre=%d", "C autre=%d", "CL autre=%d", "L val=%d", "commit", "commit", "commit --amend", "elsewhere",
          "on main", "on autre", "merge autre", "merge main", "merge --no-commit autre", "git merge -q --squash autre", "git reset -q --soft HEAD~1", "git reset -q --hard", "git stash -q",
          "git stash pop -q", "git checkout -q -- .", "git add -A", "git revert --no-edit HEAD", "git cherry-pick autre", "git rebase -q autre", "L settled=7", "C settled=8", "L neighbour twice", "C neighbour twice")


def au_hasard(depart: Path, M, graine: int, pas: int = 16) -> tuple[list[str], Counter]:
    """A history nobody chose: after every command, the oracle alone says whether it had to write or to refuse."""
    r, faits, n = random.Random(graine), [], Counter()
    with tempfile.TemporaryDirectory() as d:
        x = Jeu(depart, d, M, r.choice(("decouper", "assembler")))
        x.exige = False
        x.pas("git branch autre")
        while len(faits) < pas and not x.bad:
            g = r.choice(GESTES) if r.random() < 0.65 else "force" if r.random() < 0.15 else "command"
            faits.append(g % r.randrange(4) if "%d" in g else g)
            if g in ("command", "force"):
                mot = "missing" if not x.entier("L") else "merge conflict" if re.search(rb"^(<{7}|={7}|>{7})", x.texte("L"), re.M) else ""
                x.lance(g == "force", "refuse" if mot else "", mot)
                n[x.issue] += 1
            elif g[0] not in "LC" or x.texte("C") and x.texte("L"):
                x.pas(faits[-1])
        return [f"seed {graine}, {'; '.join(faits)}: {b}" for b in x.bad], n


def ligne_de_commande() -> list[str]:
    """The real script through the command line: exit codes, what is printed, the diff cut to a readable length."""
    bad = []
    with tempfile.TemporaryDirectory() as d:
        root = copie(d)
        (root / "scripts").mkdir()
        shutil.copy(D.__file__, root / "scripts" / "decoupe.py")
        git(root, "init", "-q", "--template=")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "agreed")
        app, vx = root / D.APP, root / "front" / "19-voeux.js"

        def tape(*a: str) -> tuple[int, str]:
            r = subprocess.run([sys.executable, str(root / "scripts" / "decoupe.py"), *a], capture_output=True, encoding="utf-8")
            return r.returncode, r.stdout + r.stderr
        vx.write_bytes(vx.read_bytes() + b"".join(b"const essai%d = 1;\n" % k for k in range(100)))
        avant = app.read_bytes()
        code, dit = tape("decouper")
        if code != 1 or "0 in" not in dit or "100 line(s) out" not in dit or "more lines of this diff are not shown" not in dit or not 50 < dit.count("\n") < 80 or app.read_bytes() != avant:
            bad.append(f"the wrong command: {code}, {dit[:300]}")
        code, dit = tape("assembler")
        if code or app.read_bytes().count(b"const essai") != 100 or "OK" not in dit:
            bad.append(f"the right command: {code}, {dit[:300]}")
    return bad


# (what is wrong, the line, the line instead, the scenario that must see it)
MUTANTS_DC3 = (
    ("every side may be written over", "empreintes(cible) != convenu or", "", "an edit on the other side"),
    ("a file missing from the side does not count", "empreintes(cible) != convenu or", "not empreintes(cible).items() <= convenu.items() or", "one file of the side is gone"),
    ("a side full of marks may be an agreement", " or MARQUE.search(avant.decode(\"utf-8\", errors=\"replace\")))", ")", "the marks committed on both sides"),
    ("HEAD is trusted when its sides differ", "if b\"\".join(files[n] for n in sorted(files) if n != APP) == files.get(APP) else {}", "", "an edit committed on one side only"),
    ("HEAD is not trusted when its sides agree", "if b\"\".join(files[n] for n in sorted(files) if n != APP) == files.get(APP) else {}", "if not files else {}", "a clone without its history, HEAD in agreement"),
    ("the stamp counts whatever the commit", "if tete == t[1]:", "if tete:", "another commit since the run"),
    ("a run made before the last commit counts", "if tete == t[1]:", "if tete:", "a value put back to that of an older run"),
    ("HEAD may leave and come back", "f\"{tete} {len([*groupby(vus)])}\"", "tete", "a value put back to that of a run made before leaving"),
    ("a new branch counts as a move", "len([*groupby(vus)])", "len(vus)", "a new branch in the middle of the work"),
    ("the stamp is not read", "if tete == t[1]:", "if False:", "a value put back after a run"),
    ("HEAD counts as well as the stamp", "empreintes(cible) != convenu or",
     "empreintes(cible) != convenu and git(root, 'diff', '--quiet', 'HEAD', '--', *cible) is None or", "a value put back after a run"),
    ("the stamp is not written", "    if t := tampon(root):", "    if t := None:", "the command after each edit"),
    ("no stamp when nothing had to be written", "    for n, b in files.items():", "    if avant == files[APP]:\n        return\n    for n, b in files.items():", "agreed by hand, run, put back"),
    ("the stamp is shared by the worktrees", "\"--absolute-git-dir\"", "\"--path-format=absolute\", \"--git-common-dir\"", "the run of another worktree"),
    ("the plain check leaves no stamp", "    noter(ROOT, lus | coupe)\n", "", "taken back from git, checked, edited"),
    ("the plain check stamps what it reads afterwards", "noter(ROOT, lus | coupe)", "noter(ROOT, cote(ROOT, True) | cote(ROOT, False))", "saved while the plain check runs"),
    ("nothing is saved", "ou = garder(root, avant, \"front\" if vers_front else \"app\", force)", "ou = ''", "an edit on the other side"),
    ("a run without --force saves nothing", "ou = garder(root, avant, \"front\" if vers_front else \"app\", force)", "ou = garder(root, avant if force else b'', 'x', force)",
     "LIMIT, L taken back from git after a run"),
    ("--force saves the side it reads", "garder(root, avant,", "garder(root, files[APP],", "an edit on the other side"),
    ("--force saves one file of the side", "garder(root, avant,", "garder(root, [*cible.values()][0],", "forgotten, a merge under way"),
    ("the place of the copy is not said", "{ou}\")", "\")", "an edit on the other side"),
    ("--force is asked for on a usual day", "        if not force and (empreintes", "        if not force:\n            raise Ecart('--force')\n        if not force and (empreintes", "the command after each edit"),
    ("the marks in the side read are copied", "(MARQUE.search(t), ", "(False, ", "a conflict on both sides"),
    ("Windows line ends are copied", "(\"\\r\" in t, ", "(False, ", "Windows line ends in the side read"),
    ("a missing line end is copied", "(not t.endswith(\"\\n\"), ", "(False, ", "the last line end gone in the side read"),
    ("line ends do not count in the side written over", "empreintes(cible) != convenu or", "empreintes({n: b.replace(b'\\r', b'') for n, b in cible.items()}) != convenu or",
     "Windows line ends in the side written over"),
    ("spaces at the end do not count", "    return {n: hashlib.sha256(b).hexdigest()", "    return {n: hashlib.sha256(b.rstrip()).hexdigest()", "the last line end gone in the side written over"),
    ("a subfolder is ignored", "if n not in noms or not p.is_file())", "if n not in noms and p.is_file())", "a subfolder"),
    ("a hidden file stops everything", "glob(\"[!.]*\")", "glob(\"*\")", "the hidden file of an open editor"),
    ("an unknown file is ignored", "if n not in noms or not p.is_file())", "if not p.is_file())", "an unknown file"),
    ("a refusal shows nothing", "f\"{change}\\n\"", "''", "an edit on the other side"),
    ("the diff is upside down", "for d in (avant, apres))", "for d in (apres, avant))", "an edit on the other side"),
    ("the side written over is read before Node", "    if bad := illisibles(coupe := pieces(js)): ;; \n    cible = cote(root, vers_front)\n    avant",
     "    cible = cote(root, vers_front)\n    if bad := illisibles(coupe := pieces(js)): ;; \n    avant", "saved while Node reads: the side written over"),
    ("the side read is not read again after Node", "if source(root, not vers_front) != js:", "if False:", "saved while Node reads: the side read"),
)


HISTOIRES = 60


@check("DC3 a side is written over without a question only when its bytes are those of the last agreement; else refused with its diff, or saved")
def dc3(histoires: int = HISTOIRES):
    with tempfile.TemporaryDirectory() as d:
        depart, M = modele(Path(d)), module()
        bad = [b for titre in SCENARIOS for b in joue(depart, M, titre)]
        tirages = [au_hasard(depart, M, g) for g in range(histoires)]
        bad += [b for faux, _ in tirages for b in faux]
        vivants = []
        for nom, a, b, titre in MUTANTS_DC3:
            try:
                m = module(a, b)
            except LookupError as e:
                vivants.append(f"{nom}: anchor gone, {e}")
                continue
            if not joue(depart, m, titre):
                vivants.append(nom)
    bad += ligne_de_commande()
    return not bad and not vivants, (f"{len(SCENARIOS)} scenarios, {histoires} random histories ({dict(sum((n for _, n in tirages), Counter()))}), {bad[:9]}; "
                                     f"{len(MUTANTS_DC3) - len(vivants)}/{len(MUTANTS_DC3)} mutants caught, survivors {vivants}")


@check("DC4 a script the table does not fit is refused by the domain's name, and nothing is written")
def dc4():
    js, bad = jstext.app_js(), []
    cases = {
        "a first name gone": (js.replace("\nconst COLORS = ", "\nconst COULEURS = "), D.DOMAINES, "05-graphiques"),
        "a first name written twice": (js + "const COLORS = 1;\n", D.DOMAINES, "05-graphiques"),
        "domains out of order": (js, (*D.DOMAINES[:4], D.DOMAINES[5], D.DOMAINES[4], *D.DOMAINES[6:]), "05-graphiques"),
    }
    for nom, (src, table, dit) in cases.items():
        try:
            D.pieces(src, table)
            bad.append(nom)
        except D.Ecart as e:
            if dit not in str(e):
                bad.append(f"{nom}: {e}")
    if shutil.which("node"):
        piege = js.replace("\nconst COLORS = ", "\nconst PIEGE = `\nconst COULEURS = `;\nconst COLORS = ", 1)
        table = tuple((n, "COULEURS" if f == "COLORS" else f, w) for n, f, w in D.DOMAINES)
        if not D.illisibles(D.pieces(piege, table)):
            bad.append("a cut inside a text")
    with tempfile.TemporaryDirectory() as d:
        root = copie(d)
        app = root / "suptracker" / "static" / "app.js"
        before = {p.name: p.read_bytes() for p in (root / "front").iterdir()}
        app.write_bytes(cases["a first name gone"][0].encode())
        try:
            D.accorder("decouper", root)
            bad.append("written")
        except D.Ecart:
            pass
        if before != {p.name: p.read_bytes() for p in (root / "front").iterdir()}:
            bad.append("front/ written in spite of the refusal")
    return not bad, f"{bad}"


@check("DC5 every seeded difference is caught")
def dc5():
    def octet(r):
        p = r / "front" / "04-zones.js"
        p.write_bytes(p.read_bytes().replace(b";", b" ;", 1))

    def app(r):
        p = r / "suptracker" / "static" / "app.js"
        p.write_bytes(p.read_bytes() + b"// x\n")

    def fin(r):
        p = r / "front" / "27-navigation.js"
        p.write_bytes(p.read_bytes()[:-1])

    def crlf(r):
        p = r / "front" / "05-graphiques.js"
        p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))

    def deplace(r):                                     # the concatenation is the same, the cut is not the table's
        a, b = r / "front" / "05-graphiques.js", r / "front" / "06-accueil.js"
        tete, reste = b.read_bytes().split(b"\n", 1)
        a.write_bytes(a.read_bytes() + tete + b"\n")
        b.write_bytes(reste)

    def echange(r):
        a, b = r / "front" / "05-graphiques.js", r / "front" / "06-accueil.js"
        x, y = a.read_bytes(), b.read_bytes()
        a.write_bytes(y)
        b.write_bytes(x)

    mutants = {"one byte of a file": octet, "app.js edited alone": app, "the last line end lost": fin, "Windows line ends": crlf,
               "a line on the wrong side of a cut": deplace, "two files exchanged": echange,
               "a file missing": lambda r: (r / "front" / "18-mesure.js").unlink(),
               "a file of front/ in no domain": lambda r: (r / "front" / "28-suite.js").write_text("let y;\n"),
               "front/ empty": lambda r: [p.unlink() for p in (r / "front").iterdir()]}
    missed = []
    for nom, m in mutants.items():
        with tempfile.TemporaryDirectory() as d:
            root = copie(d)
            m(root)
            if not D.ecarts(root):
                missed.append(nom)
    return not missed, f"{len(mutants)} mutants; survivors {missed}"


def run() -> list[dict]:
    out = []
    for name, fn in CHECKS:
        try:
            ok, detail = fn()
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": detail})
    return out


if __name__ == "__main__":
    res = run()
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"])
    sys.exit(any(not r["ok"] for r in res))
