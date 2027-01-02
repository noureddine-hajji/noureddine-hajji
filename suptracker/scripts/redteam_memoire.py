"""Red team of the split project memory (A5.3, owner 2026-12-13: « allège la mémoire du projet »).

CLAUDE.md (loaded at every launch) keeps what every session needs; `.claude/rules/*.md` keep each domain's rules and load only
when Claude Code reads or edits a file their `paths` frontmatter names. Red teams read the whole memory through `memoire.texte()`.

  MM1 the launch-loaded memory stays under 40,000 characters and names every domain index; each index names every file of its folder
  MM2 every rule file has a `paths` frontmatter that parses, and every pattern matches a tracked file
  MM3 every rule (a top-level « - ** » bullet) is written exactly once across the memory
  MM4 no red team or test reads CLAUDE.md directly: every reader goes through `memoire`
  MM5 `memoire.texte()` = CLAUDE.md then every rule file (independent re-read), and every package module a rule file names is in
      its `paths` (the rule loads with the module it is about); a module of an index comes with a subject file that names it
  MM6 mutation test: each seeded bug is caught
  MM7 the constitution (owner 2026-12-19): CLAUDE.md is short (< 15,000 characters), names the decisions journal and keeps the
      working rules every session needs (one subject per PR, at most two Codex rounds, a rule that matters is a test); the
      journal exists and is read by `memoire`
  MM8 what reading ONE file of the repository loads stays under 40,000 characters (owner 2 January 2027: it was 116,000 to 201,000),
      the index of its domain always with it, and every subject file covers code its index covers too
"""
from __future__ import annotations

import argparse
import functools
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402

LIMIT = 40_000          # Claude Code warns at launch above this size (200K window)
LOADED = 40_000         # the rules one file of the repository brings with it (owner, 2 January 2027)
SHORT = 15_000          # the constitution's own budget (owner 2026-12-19: « Oui » to the lighter rules)
CORE_RULES = ("One PR = one subject", "At most two Codex rounds per PR", "A rule that matters is a test",
              "Never a probability of admission", "Official figures are quoted, never recomputed", "`.claude/decisions.md`")
DIRECT = re.compile(r'"CLAUDE\.md"\)\s*\.\s*(read_text|exists)|/ "CLAUDE\.md"\s*$', re.M)

CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    """The memory as files (name -> text) and the readers' texts; mutants replace either."""

    def __init__(self, repo: Path = REPO):
        self.repo = repo
        self.core = (repo / "CLAUDE.md").read_text(encoding="utf-8")
        self.rules = {p.relative_to(repo).as_posix(): p.read_text(encoding="utf-8")
                      for p in sorted((repo / ".claude" / "rules").rglob("*.md"))}
        self.readers = {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8")
                        for p in sorted(list((ROOT / "scripts").glob("*.py")) + list((ROOT / "tests").glob("*.py")))
                        if p.name not in ("memoire.py", "redteam_memoire.py")}
        self.tracked = subprocess.run(["git", "ls-files"], cwd=repo, capture_output=True, text=True).stdout.split("\n")
        jp = repo / memoire.JOURNAL
        self.journal = jp.read_text(encoding="utf-8") if jp.exists() else None
        self.texte = memoire.texte(repo)
        self.modules = {p.stem for p in (ROOT / "suptracker").glob("*.py")}


def frontmatter(text: str) -> tuple[dict | None, str]:
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None, text
    try:
        return yaml.safe_load(m.group(1)), text[m.end():]
    except yaml.YAMLError:
        return None, text


@functools.lru_cache(maxsize=None)
def glob_match(pattern: str, path: str) -> bool:
    """Claude Code's glob, relative to the repository root: « ** » crosses folders, « * » does not."""
    rx = re.escape(pattern).replace(r"\*\*/", "(?:.*/)?").replace(r"\*\*", ".*").replace(r"\*", "[^/]*").replace(r"\?", "[^/]")
    return re.fullmatch(rx, path) is not None


def index_of(name: str) -> str | None:
    """The domain index of a subject file (.claude/rules/site/site-fiche.md -> .claude/rules/site.md); None for an index."""
    p = Path(name)
    return None if p.parent.name == "rules" else f"{p.parent.as_posix()}.md"


@check("MM1 the launch-loaded memory stays under 40,000 characters and names every domain index; each index names its files")
def mm1(c: Ctx):
    missing = [k for k in c.rules if f"`{Path(k).name}`" not in (c.core if index_of(k) is None else c.rules.get(index_of(k), ""))]
    return len(c.core) < LIMIT and c.rules and not missing, f"{len(c.core)} characters (limit {LIMIT}); {len(c.rules)} rule files; not named {missing}"


@check("MM2 every rule file has a `paths` frontmatter that parses, and every pattern matches a tracked file")
def mm2(c: Ctx):
    bad, stale = [], []
    for name, text in c.rules.items():
        fm, _ = frontmatter(text)
        if not isinstance(fm, dict) or not isinstance(fm.get("paths"), list) or not fm["paths"]:
            bad.append(name)
            continue
        for p in fm["paths"]:
            if not any(glob_match(p, t) for t in c.tracked if t):
                stale.append((name, p))
    return not bad and not stale, f"{len(c.rules)} rule files; no valid paths {bad}; patterns matching no file {stale[:5]}"


@check("MM3 every rule (a top-level « - ** » bullet) is written exactly once across the memory")
def mm3(c: Ctx):
    heads = re.findall(r"^- \*\*[^\n]{0,80}", c.core + "\n" + "\n".join(frontmatter(t)[1] for t in c.rules.values()) + "\n" + (c.journal or ""), re.M)
    from collections import Counter
    dup = [h for h, n in Counter(heads).items() if n > 1]
    return len(heads) > 100 and not dup, f"{len(heads)} rules; written twice {dup[:3]}"


@check("MM4 no red team or test reads CLAUDE.md directly: every reader goes through `memoire`")
def mm4(c: Ctx):
    direct = [k for k, t in c.readers.items() if DIRECT.search(t)]
    users = [k for k, t in c.readers.items() if "memoire.texte()" in t or "memoire.fichiers()" in t]
    unimported = [k for k in users if not re.search(r"^import memoire\b", c.readers[k], re.M)]
    return not direct and len(users) > 50 and not unimported, f"{len(users)} readers through memoire; direct reads {direct[:5]}; not imported {unimported[:3]}"


@check("MM5 memoire.texte() = CLAUDE.md then every rule file; every module a rule file names is in its paths")
def mm5(c: Ctx):
    own = "\n".join([c.core] + [c.rules[k] for k in sorted(c.rules, key=Path)] + ([c.journal] if c.journal is not None else []))
    orphan = []
    for name, text in c.rules.items():
        fm, body = frontmatter(text)
        paths = (fm or {}).get("paths") or []
        named = {m for m in re.findall(r"\b([a-z_0-9]+)\.py\b", body) if m in c.modules}
        for m in sorted(named):
            if not any(glob_match(p, f"suptracker/suptracker/{m}.py") for p in paths):
                orphan.append((Path(name).name, m))
    # a module named by robustesse rules only as a neighbour (carte, parcours, poursuite) has its own domain file
    orphan = [o for o in orphan if not (o[0].startswith("robustesse") and o[1] in {"carte", "parcours", "poursuite"})]
    orphan += non_charges(c)
    return c.texte == own and not orphan, f"texte equal to the files: {c.texte == own}; named modules outside paths {orphan[:5]}"


def nomme(stem: str, body: str) -> bool:
    """A rule names a module by its file (`voies.py`) or by something in it (`voies.ligne`), not as a piece of a path."""
    return bool(re.search(rf"(?<![\w/.]){stem}\.(?!md\b)[a-zA-Z_]", body))


def non_charges(c: Ctx) -> list:
    """Codex, PR #459: a module of an index that subject files of its domain write about, and that none of them loads with."""
    out = []
    for idx, text in c.rules.items():
        if index_of(idx):
            continue
        sujets = [(frontmatter(t)[0] or {}, frontmatter(t)[1]) for k, t in c.rules.items() if index_of(k) == idx]
        for f in (frontmatter(text)[0] or {}).get("paths") or []:
            if "*" in f or not f.endswith(".py") or "/redteam_" in f or "/tests/" in f:
                continue
            parlent = [fm.get("paths") or [] for fm, body in sujets if nomme(Path(f).stem, body)]
            if parlent and not any(glob_match(g, f) for paths in parlent for g in paths):
                out.append((Path(idx).name, Path(f).name))
    return out


@check("MM7 the constitution: CLAUDE.md short, names the journal, keeps the working rules; the journal exists and is read")
def mm7(c: Ctx):
    missing = [k for k in CORE_RULES if k not in c.core]
    read = c.journal is not None and c.journal in c.texte
    return len(c.core) < SHORT and not missing and read, f"{len(c.core)} characters (budget {SHORT}); missing {missing}; journal read {read}"


@check("MM8 what one file loads stays under 40,000 characters, the index of its domain always with it")
def mm8(c: Ctx):
    rules = {k: ((frontmatter(t)[0] or {}).get("paths") or [], len(frontmatter(t)[1])) for k, t in c.rules.items()}
    lourds, seuls = [], []
    for f in c.tracked:
        if not f.startswith("suptracker/"):
            continue
        lus = [k for k, (paths, _) in rules.items() if any(p == f or "*" in p and glob_match(p, f) for p in paths)]
        if (n := sum(rules[k][1] for k in lus)) > LOADED:
            lourds.append((f, n))
        seuls += [(f, k) for k in lus if index_of(k) and index_of(k) not in lus]
    return not lourds and not seuls, f"over {LOADED}: {lourds[:4]}; a subject without its index: {len(seuls)} {seuls[:4]}"


def run_on(c: Ctx, fns) -> dict:
    return {fn.check_name.split()[0]: fn(c)[0] for fn in fns}


@check("MM6 mutation test: each seeded bug is caught")
def mm6(c: Ctx):
    import copy
    mutants = []

    def m_big(x):
        x.core = x.core + "x" * LIMIT
    mutants.append(("core over the launch limit", m_big, "MM1"))

    def m_unnamed(x):
        k = sorted(x.rules)[0]
        x.core = x.core.replace(f"`{Path(k).name}`", "`?`")
    mutants.append(("a rule file not named in CLAUDE.md", m_unnamed, "MM1"))

    def m_unlisted(x):
        k = next(k for k in sorted(x.rules) if index_of(k))
        x.rules[index_of(k)] = x.rules[index_of(k)].replace(f"`{Path(k).name}`", "`?`")
    mutants.append(("a subject file its index does not name", m_unlisted, "MM1"))

    def m_lourd(x):
        k = next(k for k in sorted(x.rules) if k.endswith("site-fiche.md"))
        x.rules[k] = x.rules[k] + "z" * LOADED
    mutants.append(("a subject file grown past what one file may load", m_lourd, "MM8"))

    def m_seul(x):
        k = next(k for k in sorted(x.rules) if k.endswith("rules/site.md"))
        x.rules[k] = x.rules[k].replace('  - "suptracker/front/**"\n', "")
    mutants.append(("the pages no longer bring the index", m_seul, "MM8"))

    def m_stale(x):
        k = sorted(x.rules)[0]
        x.rules[k] = x.rules[k].replace("paths:\n", 'paths:\n  - "suptracker/nothing_here/*.py"\n', 1)
    mutants.append(("a pattern matching no file", m_stale, "MM2"))

    def m_nofm(x):
        k = sorted(x.rules)[0]
        x.rules[k] = frontmatter(x.rules[k])[1]
    mutants.append(("a rule file without frontmatter", m_nofm, "MM2"))

    def m_dup(x):
        k = sorted(x.rules)[-1]
        first = re.search(r"^- \*\*[^\n]+", frontmatter(x.rules[k])[1], re.M).group(0)
        x.core = x.core + "\n" + first
    mutants.append(("a rule written twice", m_dup, "MM3"))

    def m_direct(x):
        k = sorted(x.readers)[0]
        x.readers[k] = x.readers[k] + '\nclaude = (ROOT.parent / "CLAUDE.md").read_text()\n'
    mutants.append(("a red team reading CLAUDE.md alone", m_direct, "MM4"))

    def m_texte(x):
        x.texte = x.core
    mutants.append(("memoire.texte() reading CLAUDE.md only", m_texte, "MM5"))

    def m_orphan(x):
        k = next(k for k in sorted(x.rules) if k.endswith("donnees-jpo.md"))
        fm, body = frontmatter(x.rules[k])
        named = sorted(m for m in re.findall(r"\b([a-z_0-9]+)\.py\b", body) if m in x.modules)
        drop = f'  - "suptracker/suptracker/{named[0]}.py"\n'
        x.rules[k] = x.rules[k].replace(drop, "", 1)
    mutants.append(("a named module left out of its rule file's paths", m_orphan, "MM5"))

    def m_sans_regle(x):
        for k in x.rules:
            if index_of(k):
                x.rules[k] = x.rules[k].replace('  - "suptracker/suptracker/voies.py"\n', "", 1)
    mutants.append(("a module whose own rule no longer loads with it", m_sans_regle, "MM5"))

    def m_long(x):
        x.core = x.core + "y" * SHORT
    mutants.append(("the constitution grows back", m_long, "MM7"))

    def m_rounds(x):
        x.core = x.core.replace("At most two Codex rounds per PR", "Codex rounds until clean")
    mutants.append(("the two-round cap dropped", m_rounds, "MM7"))

    def m_nojournal(x):
        x.texte = x.texte.replace(x.journal, "") if x.journal else x.texte
    mutants.append(("the journal not read by memoire", m_nojournal, "MM7"))

    fns = [mm1, mm2, mm3, mm4, mm5, mm7, mm8]
    base = run_on(c, fns)
    missed = []
    for name, fn, want in mutants:
        x = copy.copy(c)
        x.rules, x.readers = dict(c.rules), dict(c.readers)
        fn(x)
        if run_on(x, fns)[want]:
            missed.append(name)
    return all(base.values()) and not missed, f"baseline {base}; {len(mutants)} mutants; missed {missed}"


def run(checks: set | None = None) -> list[dict]:
    c = Ctx()
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(set(a.checks.split(",")) - {""} or None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"])[:1200])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
