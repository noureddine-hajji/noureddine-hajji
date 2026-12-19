"""Red team: the short formation titles (owner, 2026-12-19: « un titre de formation clair, qui peut être raccourci mais doit
être vite compris, et que l'utilisateur puisse relier au titre original »).

`titreCourt` (app.js) shortens the official title (`lib_for_voe_ins`) for display only; rules read the official title.

  TI1 fixed examples: the BTS category dropped, a general part said again later dropped, options and parcours kept, the
      licence acronyms (LLCER, LEA, STAPS, MIASHS), the three school prefixes, an unknown shape unchanged; hostile text escaped
      by titreHtml, its hover title naming the official title
  TI2 every title of the warehouse (or of the built-in list without it): never longer, never empty, idempotent, and every
      word of the short title is a word of the official one or of the closed list of words the rules add (TITRE_AJOUTS)
  TI3 two different official titles of one establishment and campaign never get the same short title (offers stay apart)
  TI4 wiring: every place that names a formation prints titreHtml / titreCourt (never esc(x.formation) left); the formation
      page prints « Intitulé officiel : » under a shortened title; the search engine and the rules never read the short title
  TI5 mutation test: every seeded bug is caught by TI1-TI4
  TI6 wiring and docs: test file and CI duration, README section, project rule
"""
from __future__ import annotations

import argparse
import re
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402
import redteam_robustesse as RB  # noqa: E402

top = RB.top
CHECKS = []
HOSTILE = '<img src=x onerror=alert(1)>'
TWINS = ("TITRE_PREFIXES", "TITRE_SIGLES", "TITRE_DOMAINES", "TITRE_VIDES", "titreMots", "titreCourt", "titreHtml")
STUB = 'const foldText = (x) => String(x || "").normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase();\n'
# the only words a rule may add (they rename a prefix or say a known name by its acronym), folded
TITRE_AJOUTS = {"ecole", "commerce", "ingenieurs", "art", "llcer", "lea", "staps", "miashs"}

EXAMPLES = [
    ("BTS - Services - Comptabilité et gestion", "BTS - Comptabilité et gestion"),
    ("BTS - Production - Cybersécurité, Informatique et réseaux, ELectronique - Option A : Informatique et réseaux",
     "BTS - Cybersécurité, Informatique et réseaux, ELectronique - Option A : Informatique et réseaux"),
    ("Licence - Théologie - Parcours Théologie protestante", "Licence - Parcours Théologie protestante"),
    ("Licence - Cinéma et Audiovisuel - Parcours Cinéma et Audiovisuel - Mineure Arts et Médias", "Licence - Cinéma et Audiovisuel - Mineure Arts et Médias"),
    ("Double licence - Mathématiques / Physique - Mathématiques et Physique", "Double licence - Mathématiques / Physique"),
    ("Double licence - Langues, littératures et civilisations étrangères et régionales / Langues, littératures et civilisations étrangères et régionales - Double Licence mention Langues, littératures et civilisations étrangères et régionales (LLCER) [Espagnol] - mention LLCER [Portugais]",
     "Double Licence mention LLCER [Espagnol] - mention LLCER [Portugais]"),
    ("Licence - Sciences et Techniques des Activités Physiques et Sportives", "Licence - STAPS"),
    ("Formation des écoles de commerce et de management Bac + 3 - Bachelor Affaires internationales", "École de commerce, Bac + 3 - Bachelor Affaires internationales"),
    ("Formation d'ingénieur Bac + 5 - Bacs technologiques", "École d'ingénieurs, Bac + 5 - Bacs technologiques"),
    ("Formation des écoles supérieure d'art Bac + 3 - Design", "École d'art, Bac + 3 - Design"),
    ("CPGE - MPSI", "CPGE - MPSI"),
    ("D.E Infirmier", "D.E Infirmier"),
    ("BUT - Génie électrique et informatique industrielle", "BUT - Génie électrique et informatique industrielle"),
    ("  BTS  -  Services -  Tourisme ", "BTS - Tourisme"),
    ("BTS - Services - Gestion  de la  PME", "BTS - Gestion de la PME"),
    ("", ""),
]


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path):
        self.db = Path(db)
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text()


def twins(c: Ctx, prog: str, data):
    missing = [n for n in TWINS if not top(c.js, n)]
    if missing:
        raise AssertionError(f"missing {missing}")
    out = RB.node(RB.STUB + STUB + "\n".join(top(c.js, n) for n in TWINS) + "\nconst D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog, data)
    if out is None:
        raise AssertionError("node absent")
    return out


def fold(t: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", t) if unicodedata.category(ch) != "Mn").lower()


def words(t: str) -> set[str]:
    return {w for w in re.split(r"[^a-z0-9]+", fold(t).replace(".", "")) if w}


def titles(c: Ctx) -> tuple[list[tuple[str, int, str]], str]:
    """(uai, session, official title) of the warehouse, or the built-in list without it."""
    if c.db.exists():
        import duckdb
        con = duckdb.connect(str(c.db), read_only=True)
        try:
            rows = con.execute("SELECT DISTINCT cod_uai, session, lib_for_voe_ins FROM core.formation_year WHERE lib_for_voe_ins IS NOT NULL").fetchall()
        finally:
            con.close()
        if rows:
            return [(u or "", s, t) for u, s, t in rows], "warehouse"
    return [("X", 2025, a) for a, _ in EXAMPLES], "built-in list"


# ------------------------------------------------------------------ TI1
@check("TI1 fixed examples: BTS category, repeated part, options kept, acronyms, school prefixes, unknown shape unchanged; escaped")
def ti1(c: Ctx):
    got = twins(c, "process.stdout.write(JSON.stringify(D.map(titreCourt)));", [a for a, _ in EXAMPLES])
    bad = [(a, g, w) for (a, w), g in zip(EXAMPLES, got) if g != w]
    h = twins(c, "process.stdout.write(JSON.stringify(D.map(titreHtml)));", [f"BTS - Services - {HOSTILE}", HOSTILE, "CPGE - MPSI"])
    if "<img" in "".join(h) or 'title="Intitulé officiel : BTS - Services - &lt;img' not in h[0] or h[2] != "CPGE - MPSI" or "title=" in h[1]:
        bad.append(("titreHtml", h))
    return not bad, f"{len(EXAMPLES)} examples; problems {bad[:3]}"


# ------------------------------------------------------------------ TI2
@check("TI2 every title: never longer, never empty, idempotent, only the official title's words (or the closed list a rule adds)")
def ti2(c: Ctx):
    rows, where = titles(c)
    names = sorted({t for _, _, t in rows})
    got = twins(c, "process.stdout.write(JSON.stringify(D.map((t) => [titreCourt(t), titreCourt(titreCourt(t))])));", names)
    bad = []
    for t, (s, s2) in zip(names, got):
        norm = re.sub(r"\s+", " ", t).strip()
        if len(s) > len(norm) or (norm and not s.strip()):
            bad.append(("longer or empty", t, s))
        elif s != s2:
            bad.append(("not idempotent", t, s, s2))
        elif words(s) - words(t) - TITRE_AJOUTS:
            bad.append(("a word not in the official title", t, s, sorted(words(s) - words(t) - TITRE_AJOUTS)))
    shorter = sum(len(s) < len(re.sub(r"\s+", " ", t).strip()) for t, (s, _) in zip(names, got))
    return not bad, f"{len(names)} titles ({where}), {shorter} shortened; problems {bad[:3]}"


# ------------------------------------------------------------------ TI3
@check("TI3 two official titles of one establishment and campaign never share a short title")
def ti3(c: Ctx):
    rows, where = titles(c)
    rows = rows + [("Y", 2025, "BTS - Production - CIEL - Option A : Informatique et réseaux"), ("Y", 2025, "BTS - Production - CIEL - Option B : Electronique et réseaux"),
                   ("Y", 2025, "Double licence - Mathématiques / Physique - Mathématiques et Physique"), ("Y", 2025, "Double licence - Mathématiques / Informatique - Mathématiques et Informatique"),
                   # Codex, PR 258: a hyphenated word is one word (split, « Informatique » would read as a part of the later one)
                   ("Y", 2025, "Licence - Informatique - Mathématiques-Informatique"), ("Y", 2025, "Licence - Mathématiques - Mathématiques-Informatique")]
    got = twins(c, "process.stdout.write(JSON.stringify(D.map(titreCourt)));", [t for _, _, t in rows])
    seen, bad = {}, []
    for (u, s, t), short in zip(rows, got):
        k = (u, s, short)
        if k in seen and seen[k] != re.sub(r"\s+", " ", t).strip():
            bad.append((u, s, seen[k], t, short))
        seen.setdefault(k, re.sub(r"\s+", " ", t).strip())
    return not bad, f"{len(rows)} (establishment, campaign, title) rows ({where}); collisions {len(bad)} {bad[:2]}"


# ------------------------------------------------------------------ TI4
# where a formation is named: the function (or the line's start) and the short title it must print
SITES = [
    ("carteCard", "titreHtml(f.formation)"), ("viewPortesOuvertes", "titreHtml(name)"), ("jpoListeCard", "titreHtml(f.formation)"),
    ("viewFormation", "esc(titreCourt(r.lib_for_voe_ins))"), ("viewFormation", "Intitulé officiel : ${esc(r.lib_for_voe_ins)}"),
]


@check("TI4 wiring: every name printed short (titreHtml / titreCourt), the official title on the formation page, rules unchanged")
def ti4(c: Ctx):
    bad = []
    left = [m.group(0) for m in re.finditer(r"esc\((?:[a-z]+\.)+(?:formation|lib_for_voe_ins)\)", c.js)]
    # allowed: the formation page's own « Intitulé officiel » line and its history table (one row per campaign, the official title)
    allowed = {"esc(r.lib_for_voe_ins)": 1, "esc(h.lib_for_voe_ins)": 1}
    for k in set(left):
        if left.count(k) > allowed.get(k, 0):
            bad.append(("an official title printed raw", k, left.count(k)))
    for fn, want in SITES:
        body = top(c.js, fn) or ""
        if want not in body:
            bad.append((fn, want))
    if (top(c.js, "viewPortesOuvertes") or "").count("${titreHtml(name)}") < 3:
        bad.append("the portes ouvertes page prints an official name (its three ways of naming a formation)")
    v = top(c.js, "viewFormation") or ""
    if '!== String(r.lib_for_voe_ins || "").replace(/\\s+/g, " ").trim() ? `<details class="small fhead-off"><summary>Voir l\'intitulé officiel</summary><span class="muted">Intitulé officiel : ' not in v:
        bad.append("the formation page does not print the official title under a shortened one")
    if c.js.count("titreHtml(") < 13:
        bad.append(("fewer places print the short title", c.js.count("titreHtml(")))
    # rules and search read the official title: the short one is display only
    for fn in ("carteText", "carteOfferMatch", "zoneOf", "zoneRatePick", "profileOk"):
        if "titreCourt" in (top(c.js, fn) or ""):
            bad.append(("a rule reads the short title", fn))
    if any("titreCourt" in p.read_text() for p in (ROOT / "suptracker").glob("*.py")):
        bad.append("the server reads the short title")
    return not bad, f"{len(left)} raw names left; problems {bad[:4]}"


# ------------------------------------------------------------------ TI5
MUTANTS = [
    ("TI1", "the BTS category kept", 'if (seg[0] === "BTS" && seg.length > 2 && TITRE_DOMAINES.has(seg[1])) seg.splice(1, 1);', ""),
    ("TI3", "a later option dropped", "(j > i ? m.size > mots[i].size : m.size === mots[i].size)", "(m.size >= mots[i].size)"),
    ("TI1", "two equal parts both dropped", "(j > i ? m.size > mots[i].size : m.size === mots[i].size)", "(j > i ? m.size >= mots[i].size : m.size === mots[i].size)"),
    ("TI3", "a hyphenated word split", 'split(/[^a-z0-9-]+/)', 'split(/[^a-z0-9]+/)'),
    ("TI1", "no acronym", "for (const [re, ac] of TITRE_SIGLES) t = t.replace(re, ac);", ""),
    ("TI1", "no school prefix", "if (m) { seg[0] = f(m); break; }", "if (m) break;"),
    ("TI2", "a word invented", '(m) => `École de commerce${m[1] ? `, ${m[1]}` : ""}`', '(m) => `Grande école de commerce${m[1] ? `, ${m[1]}` : ""}`'),
    ("TI2", "a title cut", 'return seg.join(" - ") || t;', 'return seg.join(" - ").slice(0, 60) || t;'),
    ("TI1", "spaces kept as typed", 'let t = String(s || "").replace(/\\s+/g, " ").trim();', 'let t = String(s || "");'),
    ("TI1", "the short title unescaped", "${esc(c)}</span>", "${c}</span>"),
    ("TI1", "no hover title", 'title="${esc(`Intitulé officiel : ${t}`)}"', ""),
    ("TI4", "the map card prints the official title", '<div class="rc-sub">${titreHtml(f.formation)}', '<div class="rc-sub">${esc(f.formation)}'),
    ("TI4", "no official title on the formation page", '<span class="muted">Intitulé officiel : ${esc(r.lib_for_voe_ins)}</span>', ""),
    ("TI4", "the portes ouvertes names official", "${titreHtml(name)}</a>`", "${esc(name)}</a>`"),
]


@check("TI5 mutation test: every seeded bug is caught by TI1-TI4")
def ti5(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    base = [k for k in ("TI1", "TI2", "TI3", "TI4") if not by[k](c)[0]]
    if base:
        return False, f"the unmutated code fails {base}"
    missed = []
    for target, name, old, new in MUTANTS:
        if c.js.count(old) != 1:
            missed.append(f"{name} (anchor {c.js.count(old)})")
            continue
        m = Ctx.__new__(Ctx)
        m.db, m.js = c.db, c.js.replace(old, new, 1)
        try:
            ok = by[target](m)[0]
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(name)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


# ------------------------------------------------------------------ TI6
@check("TI6 wiring and docs: test file and CI duration, README section, project rule")
def ti6(c: Ctx):
    bad = []
    if not (ROOT / "tests" / "test_titres.py").exists() or '"tests/test_titres.py"' not in (ROOT / "tests" / "durations.json").read_text():
        bad.append("test file / CI duration")
    if "## Titres courts des formations (owner, 2026-12-19)" not in (ROOT / "README.md").read_text():
        bad.append("README section")
    if "**Short formation titles (owner, 2026-12-19).**" not in memoire.texte():
        bad.append("project rule")
    return not bad, f"problems {bad}"


def run(db: Path = ROOT / "data" / "suptracker.duckdb", checks: set | None = None) -> list[dict]:
    c = Ctx(db)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": f"{detail} ({time.time() - t0:.1f} s)"})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true", help="the real warehouse (the default path); kept for the red teams' common call")
    a = ap.parse_args(argv)
    res = run(Path(a.db))
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"])[:1500])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
