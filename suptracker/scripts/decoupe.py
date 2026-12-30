"""The page script, one file per domain to write in (`front/`), one file for the student (`static/app.js`). Sprint 8.2.

    python scripts/decoupe.py              says whether the two agree (exit 1 when they do not), with the size of each file
    python scripts/decoupe.py assembler    after an edit in front/: writes static/app.js
    python scripts/decoupe.py decouper     after an edit in static/app.js: writes front/

`static/app.js` is the files of `front/` put end to end in the order of DOMAINES, not a byte more: it stays committed, readable and
the only script the page asks for, so the checks, the server, the deployment and a merge see what they always saw. `front/` is never
deployed (.vercelignore). A domain starts at a top-level name (with the comment lines right above it) and ends where the next one
starts: a new function lands in the domain it is written in, and `decouper` can be run again on any later version of the script.

One rule keeps an edit from being lost in silence: a side is written over without a question only when its exact bytes are those of the last
agreement. The last agreement is what this command itself last wrote, or found the same on both sides, if HEAD has not moved since (a stamp in
the git directory, never committed); else HEAD, when both sides agree in HEAD. In every other case (one side committed alone, a merge, a
conflict, no git) nothing is written: the diff is shown, and --force writes after saving the whole side in reports/decoupe/. The command
reads no history and guesses nothing: what it writes over is at HEAD, is the text of its own last run, or is saved. A side with no file has nothing to lose.
Needs git to know the last agreement; Node, when present, checks each file alone. No other dependency.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import io
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from datetime import date
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = "suptracker/static/app.js"
# (file, the top-level name it starts at, what it holds); the first one starts with the script
DOMAINES = (
    ("01-textes", "", "words, short titles, figures, what a zone says and why"),
    ("02-serveur", "API_EN", "asking the server, « Ordinateur partagé »"),
    ("03-listes", "STOCKAGE_KO", "the lists kept in this browser: comparator, vœux, apprenticeship vœux"),
    ("04-zones", "MENTION_CODES", "the profile sent, zones read in the browser, Plan B read here, the profile bar"),
    ("05-graphiques", "COLORS", "line charts, bars, legends"),
    ("06-accueil", "INTERP_LABEL", "offer badges, « Construire ma liste », « Mon projet », the home"),
    ("07-recherche-filtres", "FI_TITLE", "filters and badges shared by the list and the map"),
    ("08-fiche-profils", "VOIES", "rates by bac route and by pair, the formation's report, its criteria"),
    ("09-carte-lecture", "CARTE_ZONES", "the search and map layer: decoding, places, filters, result cards"),
    ("10-carte-page", "carteLeaflet", "the search and map page"),
    ("11-fiche-resume", "fmt2", "the formation page's summary: rates, zone, new and absent formations, tuition"),
    ("12-portes-ouvertes", "jpoUrl", "open days, « Après le 1er juin »"),
    ("13-fiche-vie", "euros", "cost, aids, transport, apprenticeship"),
    ("14-fiche-page", "viewNouvelle", "the formation page itself"),
    ("15-fiche-suites", "WHY", "Plan B card, success, gateways, masters, jobs, salaries, offer"),
    ("16-comparateur", "SERIES", "evolution, comparator, specialities, data quality"),
    ("17-profil-parcours", "SPE_CODE", "profile form, lycée, averages, « Mon parcours », « Mon profil », glossary"),
    ("18-mesure", "PRIVACY_OFF", "audience and speed measures, errors, feedback"),
    ("19-voeux", "dblParts", "« Mes vœux », « Vérifier ma liste », suggestions"),
    ("20-metiers", "mfold", "jobs: search, page, Robustesse 2035, codes, recruitment"),
    ("21-chiffres", "APPEL_NOTE", "« Comprendre l'appel », observatory, selectivity"),
    ("22-reorientation", "REO_NO_ZONE", "« Je me réoriente »"),
    ("23-calendrier-interets", "pad2", "calendar, « Je ne sais pas quoi faire »"),
    ("24-metiers-apres", "AP_FIRST", "« Quels métiers après chaque parcours ? »"),
    ("25-accompagner", "CHIFFRES_PAGES", "adults, première, one-page summary, shared list, transfer, teachers' kit"),
    ("26-pages", "INFO_SLUGS", "information pages, diplomas, contact"),
    ("27-navigation", "TAB_OF", "menus, router, focus, bubbles, start"),
)
MARQUE = re.compile(r"^(?:<{7}|\|{7}|={7}|>{7})(?: .*)?\r?$", re.M)       # a merge conflict's marks
VU = 60                                                         # lines of a diff printed at most


class Ecart(Exception):
    """Why the command does not write, or why the two sides do not agree: said to the person who ran it."""


def pieces(js: str, domaines=DOMAINES) -> dict[str, str]:
    """{file name: its text}, in order; their concatenation is `js`."""
    starts = []
    for name, first, _ in domaines:
        if not first:
            starts.append(0)
            continue
        found = [m.start() for m in re.finditer(rf"^(?:async )?(?:function|const|let|class) {re.escape(first)}(?![\w$])", js, re.M)]
        if len(found) != 1:
            raise Ecart(f"{name}: « {first} » starts {len(found)} top-level lines of the script, not one: give this domain another first name in DOMAINES")
        a = found[0]
        while (above := js.rfind("\n", 0, a - 1) + 1) < a and js.startswith("//", above):      # the comment right above goes with it
            a = above
        if starts and a <= starts[-1]:
            raise Ecart(f"{name}: « {first} » comes before the domain above it: put DOMAINES in the script's order")
        starts.append(a)
    out = {f"front/{name}.js": js[a:b] for (name, _, _), a, b in zip(domaines, starts, [*starts[1:], len(js)])}
    if "".join(out.values()) != js:
        raise Ecart("the pieces put end to end are not the script")
    return out


def cote(root: Path, front: bool) -> dict[str, bytes]:
    """One side as it stands, {path: bytes} in the script's order; {} when it has no file."""
    if not front:
        return {APP: (root / APP).read_bytes()} if (root / APP).exists() else {}
    la, noms = {f"front/{p.name}": p for p in (root / "front").glob("[!.]*")}, [f"front/{n}.js" for n, _, _ in DOMAINES]
    if autres := sorted(n for n, p in la.items() if n not in noms or not p.is_file()):
        raise Ecart(f"not a file of DOMAINES: {', '.join(autres)}. Take it out of front/, or give it its line in DOMAINES")
    return {n: la[n].read_bytes() for n in noms if n in la}


def source(root: Path, front: bool) -> str:
    """The text of the side that is read, end to end; refused, --force or not, when it is not a script to copy."""
    lu, noms = cote(root, front), [f"front/{n}.js" for n, _, _ in DOMAINES] if front else [APP]
    if absents := [n for n in noms if n not in lu]:
        raise Ecart(f"missing: {', '.join(absents)}" + " (without any file in front/, `decouper` writes them all)" * front)
    for n, b in lu.items():
        t = b.decode("utf-8", errors="replace")
        for faux, quoi in ((MARQUE.search(t), "still holds the marks of a merge conflict: settle it first"), ("\r" in t, "holds Windows line ends (CRLF): save it with LF line ends"),
                           (not t.endswith("\n"), "does not end with a line end: add it"), (t.encode("utf-8") != b, "is not UTF-8 text")):
            if faux:
                raise Ecart(f"{n} {quoi}")
    return b"".join(lu.values()).decode("utf-8")


def illisibles(files: dict[str, str]) -> list[str]:
    """The files Node cannot parse alone: a cut inside a function or a text. Without Node, nothing is said."""
    if not shutil.which("node"):
        return []
    with tempfile.TemporaryDirectory() as d:
        (seul := Path(d, "seul.js")).touch()
        return [n for n, s in files.items() if seul.write_bytes(s.encode("utf-8")) and subprocess.run(["node", "--check", str(seul)], capture_output=True, timeout=60).returncode]


def ecarts(root: Path = ROOT) -> list[str]:
    """Why front/ and static/app.js do not agree; [] when they do."""
    try:
        js, front = source(root, False), source(root, True)
        if front != js:
            return ["front/ put end to end is not static/app.js: `python scripts/decoupe.py assembler` after an edit in front/, `decouper` after an edit in static/app.js"]
        files = pieces(js)
        if {n: s.encode("utf-8") for n, s in files.items()} != cote(root, True):
            return ["front/ is not cut where DOMAINES says: `python scripts/decoupe.py decouper`"]
    except Ecart as e:
        return [str(e)]
    return [f"{n}: Node cannot read this file alone" for n in illisibles(files)]


# ------------------------------------------------------------------------------------------------ the last agreement
def git(root: Path, *args: str) -> bytes | None:
    """What git answers; None when it refuses (no repository, no commit, no such file) or is not there."""
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=120) if shutil.which("git") else None
    return r.stdout if r and not r.returncode else None


def empreintes(files: dict[str, bytes]) -> dict[str, str]:
    return {n: hashlib.sha256(b).hexdigest() for n, b in files.items()}


def tampon(root: Path) -> tuple[Path, str] | None:
    """(the file of the stamp, in the git directory of this worktree; the commit HEAD is on, and how many times HEAD has moved: a run made
    before leaving this commit and coming back does not count, a new branch on the same commit is not a move); None without a commit."""
    if not (r := git(root, "rev-parse", "--absolute-git-dir", "HEAD")):
        return None
    dossier, tete = r.decode("utf-8").splitlines()
    vus = (git(root, "rev-list", "--walk-reflogs", "HEAD") or b"").split()
    return Path(dossier) / "decoupe-accord", f"{tete} {len([*groupby(vus)])}"


def noter(root: Path, files: dict[str, bytes]) -> None:
    """Both sides hold these files, on this commit. Given by the caller, not read again: an edit saved since is not agreed on."""
    if t := tampon(root):
        t[0].write_text("\n".join([t[1], *(f"{h} {n}" for n, h in empreintes(files).items())]), encoding="utf-8")


def accord(root: Path) -> dict[str, str]:
    """{path: sha256} of both sides when they last agreed; {} when nothing says so."""
    if not (t := tampon(root)):
        return {}
    tete, _, suite = (t[0].read_text(encoding="utf-8", errors="replace") if t[0].exists() else "").partition("\n")
    if tete == t[1]:
        return {n: h for h, _, n in (ligne.partition(" ") for ligne in suite.split("\n"))}
    if not (tar := git(root, "-c", "core.autocrlf=false", "archive", "HEAD", "front", APP)):      # refused when HEAD does not hold both
        return {}
    with tarfile.open(fileobj=io.BytesIO(tar)) as a:
        files = {m.name: a.extractfile(m).read() for m in a if m.isfile()}
    return empreintes(files) if b"".join(files[n] for n in sorted(files) if n != APP) == files.get(APP) else {}


def difference(avant: dict[str, bytes], apres: dict[str, bytes]) -> str:
    """What writing `apres` over `avant` changes: how many lines, then a plain unified diff cut to VU lines."""
    out, n = [], {"-": 0, "+": 0, " ": 0, "@": 0}
    for f in {**apres, **avant}:
        x, y = (list(io.StringIO(d.get(f, b"").decode("utf-8", errors="replace"), newline="\n")) for d in (avant, apres))
        out += (d := list(difflib.unified_diff(x, y, f"{f} (now)", f"{f} (after)")))
        for s in d[2:]:                             # after the two names
            n[s[0]] += 1
    lus = [s.rstrip("\n").replace("\r", "<CR>") + ("" if s.endswith("\n") else "<no line end>") for s in out[:VU]]
    lus = [s if len(s) <= 240 else f"{s[:240]} [... {len(s) - 240} more characters]" for s in lus]
    return "\n".join([f"{n['-']} line(s) out, {n['+']} in", *lus, *([f"... {len(out) - VU} more lines of this diff are not shown"] if len(out) > VU else [])])


def garder(root: Path, texte: bytes, nom: str, force: bool) -> Path:
    """The side written over, whole and end to end, where git and the deployment do not look: one file for each --force, one for the last run."""
    p = root / "reports" / "decoupe" / f"{nom}-{f'{date.today()}-{hashlib.sha256(texte).hexdigest()[:10]}' if force else 'avant'}.js"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(texte)
    return p


def accorder(sens: str, root: Path = ROOT, force: bool = False) -> None:
    vers_front = sens == "decouper"
    nom, autre, inverse = ("front/", "static/app.js", "assembler") if vers_front else ("static/app.js", "front/", "decouper")
    js = source(root, not vers_front)
    if bad := illisibles(coupe := pieces(js)):
        raise Ecart(f"Node cannot read alone: {', '.join(bad)}")
    files = {APP: js.encode("utf-8"), **{n: s.encode("utf-8") for n, s in coupe.items()}}
    if source(root, not vers_front) != js:          # Node takes a second: a file saved meanwhile is neither copied nor written over
        raise Ecart(f"{autre} changed while it was read: run this again")
    cible = cote(root, vers_front)
    avant = b"".join(cible.values())
    if cible and avant != files[APP]:
        convenu = {n: h for n, h in accord(root).items() if (n != APP) == vers_front}
        change = difference(cible, {n: b for n, b in files.items() if (n != APP) == vers_front})
        if not force and (empreintes(cible) != convenu or MARQUE.search(avant.decode("utf-8", errors="replace"))):
            raise Ecart(f"{nom} is not what both sides last agreed on: it may hold an edit that {autre} does not. `{sens}` would change it so: "
                        f"{change}\n"
                        f"If the edit to keep is in {nom}, run `{inverse}`. Else copy into {autre} the lines to keep, then\n"
                        f"    python scripts/decoupe.py {sens} --force        (it first saves {nom} in reports/decoupe/)")
        ou = garder(root, avant, "front" if vers_front else "app", force)
        print(f"{nom}: {change.partition(chr(10))[0]}. As it was, end to end: {ou}")
    for n, b in files.items():
        (root / n).parent.mkdir(parents=True, exist_ok=True)
        if not (root / n).exists() or (root / n).read_bytes() != b:
            (root / n).write_bytes(b)
    noter(root, files)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sens", nargs="?", choices=("assembler", "decouper"))
    ap.add_argument("--force", action="store_true", help="write over the other side after saving it in reports/decoupe/")
    a = ap.parse_args(argv)
    if a.sens:
        try:
            accorder(a.sens, force=a.force)
        except Ecart as e:
            print(f"Nothing written. {e}")
            return 1
    lus = cote(ROOT, False)                         # read before the check, which would say so if it changed since
    if bad := ecarts():
        print("\n".join(bad))
        return 1
    coupe = {n: s.encode("utf-8") for n, s in pieces(lus[APP].decode("utf-8")).items()}
    noter(ROOT, lus | coupe)
    for (n, b), (_, _, what) in zip(coupe.items(), DOMAINES):
        print(f"{b.count(10):>6} lines {len(b) / 1000:>7.1f} KB  {n:<34} {what}")
    print("front/ put end to end is static/app.js: OK")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")       # a diff may hold a sign the console cannot print
    sys.exit(main())
