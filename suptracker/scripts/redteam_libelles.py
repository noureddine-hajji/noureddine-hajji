"""Red team of two sentences that were false (31 December 2026): « Admis issus de terminale », and the boursiers' minimum rates « pas publiés
formation par formation ».

    python scripts/redteam_libelles.py [--db data/suptracker.duckdb] [--real] [--browser]

LI1 the label of a count of admits says what the ministry counts: its own words for the field, written here apart from the code
LI2 no string of the page script nor of the server (method, glossary, bubbles, labels, messages: every module) gives `acc_term` the meaning
    « terminale »; the method names what the ministry counts; the table that shows the field reads the label
LI3 the profile and « Où je me situe » say where the boursiers' minimum rate is read; the place named is the card's own title; short and plain
LI4 real: each count over the new bacheliers is the share the ministry publishes under the same words, every campaign; `acc_term` is not the
    number of new bacheliers
LI5 real: the boursiers' minimum is on the page of the formations whose fiche prints one, and only on those (« quand la fiche en publie un »)
LI6 browser: the formation page, the evolution, the glossary, the profile and « Où je me situe », wide and phone
LI7 mutants, in memory
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from jstext import app_js, strings  # noqa: E402
from suptracker import schema as S  # noqa: E402

CHECKS: list = []
LUS: dict = {}
# the ministry's own label of each field on its open data portal, and the words a label of the site must hold to say the same thing. `acc_term`
# is « Dont effectif des admis issus du même établissement (BTS/CPGE) », beside « Dont % d'admis néo bacheliers issus du même établissement »
MOTS = {"acc_neobac": ("nouveaux bacheliers",), "acc_term": ("admis", "même établissement"), "acc_term_f": ("admises", "même établissement"),
        "acc_brs": ("boursiers",), "acc_aca_orig": ("même académie",), "acc_bg": ("bac général",), "acc_bt": ("bac technologique",),
        "acc_bp": ("bac professionnel",), "pct_etab_orig": ("même établissement",), "pct_aca_orig": ("même académie",), "pct_bours": ("boursiers",)}
# count, what it is counted among, the share the ministry publishes under the same words
PARTS = (("acc_term", "acc_neobac", "pct_etab_orig"), ("acc_brs", "acc_neobac", "pct_bours"), ("acc_bg", "acc_neobac", "pct_bg"),
         ("acc_bt", "acc_neobac", "pct_bt"), ("acc_bp", "acc_neobac", "pct_bp"), ("acc_aca_orig", "acc_neobac", "pct_aca_orig"))


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, db=None, real=False, browser=False):
        self.db, self.real, self.browser = db, real, browser
        self.js, self.labels = app_js(), {f.name: f.label for f in S.VOEUX_FIELDS}
        self.py = {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "suptracker").glob("*.py"))}


def corps(js: str, nom: str) -> str:
    m = re.search(r"^(?:async )?function " + nom + r"\(|^const " + nom + r" = ", js, re.M)
    if not m:
        raise LookupError(nom)
    fin = re.search(r"^(?:async )?function |^const |^let |^// ", js[m.end():], re.M)
    return js[m.start():m.end() + (fin.start() if fin else 0)]


# admits « de terminale »: the old meaning. « Venant de terminale générale / technologique / professionnelle » is another figure, published
FAUX = re.compile(r"\badmise?s?\b[^.;:?!]{0,40}?\b(?:issu|venant|venu|arriv|sorta|sorti|proven)\w*\s+(?:tout\s+)?(?:droit\s+)?(?:directement\s+)?d(?:e\s+(?:la\s+)?|')"
                  r"(?:(?:une|leur)\s+)?(?:classes?\s+de\s+)?terminales?\b(?!\s+(?:générale|technologique|professionnelle|techno|pro)s?\b)", re.I)


def textes(source: str) -> list[str]:
    """The strings of a server module, as they are served: pieces put end to end, an f-string's values left out, comments and docstrings not read."""
    arbre = ast.parse(source)
    docs = {id(n.value) for n in ast.walk(arbre) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    out = []

    def lire(n):
        if isinstance(n, ast.Constant):
            return n.value if isinstance(n.value, str) else None
        if isinstance(n, ast.JoinedStr):
            return "".join(v.value if isinstance(v, ast.Constant) else "…" for v in n.values)
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            a, b = lire(n.left), lire(n.right)
            return None if a is None and b is None else (a if a is not None else "…") + (b if b is not None else "…")
        return None

    for n in ast.walk(arbre):
        t = None if id(n) in docs else lire(n)
        if t:
            out.append(t)
    return out


@check("LI1 each label says what the ministry counts under that field")
def li1(c):
    bad = [(k, c.labels.get(k)) for k, mots in MOTS.items() if not all(m in (c.labels.get(k) or "").lower() for m in mots)]
    bad += [(k, "terminale") for k in ("acc_term", "acc_term_f") if "terminale" in (c.labels.get(k) or "").lower()]
    return not bad, bad


@check("LI2 no text gives the field the meaning « terminale »; the pages read the label")
def li2(c):
    bad = [m.group(0) for _, t in strings(c.js) if (m := FAUX.search(t))]
    # one reading per version of a module (the mutants change one at a time)
    for nom, src in c.py.items():
        if src not in LUS:
            LUS[src] = [m.group(0) for t in textes(src) if (m := FAUX.search(t))]
        bad += [(nom, x) for x in dict.fromkeys(LUS[src])]
    if not any("admis nouveaux bacheliers, le dénominateur que SIES" in t and "et non au nombre d'admis venant du même établissement" in t for t in textes(c.py["api_methode.py"])):
        bad.append(("api_methode.py", "the method of the mentions no longer says what the ministry counts"))
    controle = corps(c.js, "QUAL_CHECK")
    for k in ("series_eq_acc_term", "mentions_eq_acc_term"):
        m = re.search(k + r': "([^"]+)"', controle)
        if not m or "même établissement" not in m.group(1) or "terminale" in m.group(1):
            bad.append((k, m and m.group(1)))
    if '"acc_neobac", "acc_term", "acc_brs"], r)' not in corps(c.js, "viewFiche" if re.search(r"^async function viewFiche\(", c.js, re.M) else "viewFormation"):
        bad.append("the formation page no longer lists the field beside its label")
    if "esc(label(k))" not in corps(c.js, "stageCard"):
        bad.append("the card of the admits no longer reads the label")
    return not bad, bad


def phrase(c) -> str:
    """The sentence as the profile prints it, beside the box « Je suis boursier ou boursière »."""
    return json.loads(re.search(r'la part de boursiers parmi les admis s\'affiche, pour information\.\$\{more\(("[^\n]*?")\)\}', corps(c.js, "profileForm")).group(1))


@check("LI3 the sentence for boursiers: true, says where, in the card's own words, 30 words at most, on both pages")
def li3(c):
    bad, p = [], phrase(c)
    # on the pages and in the method: the minimum rates (their absence for one formation may be said, never for all of them)
    if any(re.search(r"bours\w+[^.]*pas publi|pas publi[^.]*formation par formation[^.]*bours", t) for t in [t for _, t in strings(c.js)] + textes(c.py["api_methode.py"]) + textes(c.py["glossary.py"])):
        bad.append("the false sentence is still there")
    if len(re.findall(r"[\w'’%-]+", p)) > 30 or p.count(".") != 1 or not p.endswith("."):
        bad.append(("length", p))
    titre = re.search(r'<div class="card quotas"><h2>([^<]+)</h2>', corps(c.js, "quotasCard")).group(1)
    pli = re.search(r'pli\(places, "([^"]+)"', c.js).group(1)
    lieu = re.search(r"« ([^»]+) »", p)
    if not lieu or not titre.startswith(lieu.group(1)) or lieu.group(1) != pli:
        bad.append(("the place named is not the card's title", titre, pli, p))
    for mot in ("minimum", "boursiers", "page de la formation", "quand la fiche Parcoursup"):
        if mot not in p:
            bad.append(("missing", mot))
    if re.search(r"chance|probab|garanti|priorit", p, re.I) or re.search(r"\b(tu|ton|ta|tes)\b", p):
        bad.append(("a promise or a tutoiement", p))
    # the same words on both pages (typed twice: the red teams that run the form alone read no name outside it)
    if c.js.count(p) != 2 or not re.search(r"p\.boursier \? `[^`]*aucun ajustement n'est appliqué\. " + re.escape(p) + "</p>`", corps(c.js, "viewParcours")):
        bad.append("« Où je me situe » does not print it, says it in other words, or no longer says that nothing is adjusted")
    return not bad, bad


@check("LI4 real: each count is the published share under the same words, every campaign")
def li4(c):
    if not c.real:
        return True, "skipped (run with --real)"
    import duckdb
    con, bad, vu = duckdb.connect(str(c.db), read_only=True), [], {}
    for n, base, pct in PARTS:
        for session, k, ok in con.execute(f"""SELECT session, count(*), count(CASE WHEN abs(100.0 * {n} / {base} - {pct}) <= 1 THEN 1 END) FROM core.formation_year
                WHERE {base} > 0 AND {n} IS NOT NULL AND {pct} IS NOT NULL GROUP BY 1 ORDER BY 1""").fetchall():
            vu[f"{n} {session}"] = (k, ok)
            if k < 5000 or ok < 0.99 * k:
                bad.append((n, session, k, ok))
    # the old meaning, tried on the same rows: the admits straight from terminale are the new bacheliers, and they are not this number
    n, egal, somme, neo, ailleurs = con.execute("""SELECT count(*), count(CASE WHEN acc_term = acc_neobac THEN 1 END), sum(acc_term), sum(acc_neobac),
        (SELECT count(*) FROM core.formation_year WHERE acc_term IS NOT NULL AND fili NOT IN ('BTS', 'CPGE')) FROM core.formation_year
        WHERE acc_term IS NOT NULL AND acc_neobac > 0 AND session = (SELECT max(session) FROM core.formation_year)""").fetchone()
    if egal > 0.05 * n or somme > 0.5 * neo or ailleurs:
        bad.append(("the field would be the new bacheliers", n, egal, somme, neo, ailleurs))
    return not bad, bad or {**vu, "dernière campagne": {"formations": n, "admis du même établissement": int(somme), "nouveaux bacheliers": int(neo)}}


@check("LI5 real: the boursiers' minimum is on the page of the formations whose fiche prints one, and only there")
def li5(c):
    if not c.real:
        return True, "skipped (run with --real)"
    from suptracker import api as A
    con = A._con().cursor()
    rows = con.execute("""SELECT f.cod_aff_form, max(CASE WHEN q.sens = 'minimum' AND q.qui ILIKE '%boursiers%' THEN q.taux END) FROM core.formation_year f
        LEFT JOIN core.fiche_quota q USING (cod_aff_form) WHERE f.session = (SELECT max(session) FROM core.formation_year) GROUP BY 1 ORDER BY hash(f.cod_aff_form)""").fetchall()
    avec, sans = [r for r in rows if r[1] is not None], [r for r in rows if r[1] is None]
    bad = [] if len(avec) > 9000 and len(sans) > 1000 else [("coverage", len(avec), len(sans))]
    for cod, taux in avec[:40] + sans[:40]:
        r = A.formation(cod)
        d = (json.loads(r.body) if hasattr(r, "body") else r).get("quotas")
        lu = [x["taux"] for x in (d or {}).get("lignes") or [] if "boursiers" in (x.get("qui") or "") and x.get("sens") == "minimum"]
        if lu != ([taux] if taux is not None else []):
            bad.append((cod, taux, lu))
    return not bad, bad or {"avec un taux": len(avec), "sans": len(sans), "pages lues": 80}


BROWSER = r"""
const { chromium } = require("playwright");
(async () => {
  const base = process.argv[1], b = await chromium.launch(), out = [], errs = [];
  for (const large of [390, 1280]) {
    const p = await (await b.newContext({ viewport: { width: large, height: 844 } })).newPage();
    p.on("pageerror", (e) => errs.push(String(e)));
    await p.goto(`${base}/#/aide`, { waitUntil: "domcontentloaded" });
    await p.waitForSelector("h1");
    await p.evaluate(() => { store.set("profile", { serie: "bg", spe1: "SES", spe2: "HGGSP", mention: "ab", academie: "Lille", boursier: true, statut: "terminale" }); store.set("drill", { type: "bts agricole", label: "BTS" }); });
    const lis = async (hash, quand) => { await p.evaluate((h) => { location.hash = h; }, hash); await p.waitForFunction(quand, null, { timeout: 60000 }); await p.waitForTimeout(400);
      return p.evaluate(() => ({ t: $view.textContent.replace(/\s+/g, " "), d: document.documentElement.scrollWidth - document.documentElement.clientWidth })); };
    out.push({ large, fiche: await lis("#/f/7768", () => /Admis nouveaux bacheliers/.test($view.textContent)), quota: await lis("#/f/11159", () => /Places réservées/.test($view.textContent)),
      evolution: await lis("#/evolution/7768", () => /Admis nouveaux bacheliers/.test($view.textContent)),
      glossaire: await lis("#/glossaire", () => /Nouveau bachelier/.test($view.textContent) && /dénominateur que SIES/.test($view.textContent)),
      profil: await lis("#/profil", () => /Je suis boursier/.test($view.textContent)), situe: await lis("#/parcours", () => !!document.querySelector("#stage3 table")) });
  }
  console.log(JSON.stringify({ out, errs }));
  await b.close();
})();
"""


@check("LI6 browser: the five pages say it, on a phone and on a computer")
def li6(c):
    if not c.browser:
        return True, "skipped (run with --browser)"
    import os
    import socket
    import subprocess
    import time
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"], cwd=str(ROOT), env=dict(os.environ))
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}"], capture_output=True, text=True, timeout=300)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-400:]
    d, bad, p = json.loads(r.stdout), [], phrase(c)
    for x in d["out"]:
        bad += [(x["large"], k) for k in ("fiche", "evolution") if "Admis venant du même établissement" not in x[k]["t"] or "issus de terminale" in x[k]["t"]]
        if "admis venant du même établissement" not in x["glossaire"]["t"] or FAUX.search(x["glossaire"]["t"]):
            bad.append((x["large"], "glossaire"))
        if not re.search(r"Places réservées.*boursiers", x["quota"]["t"]):
            bad.append((x["large"], "quota"))
        for k in ("profil", "situe"):
            if p not in x[k]["t"]:
                bad.append((x["large"], k))
        bad += [(x["large"], k, "wider than the screen") for k in ("fiche", "glossaire", "profil", "situe") if x[k]["d"] > 0]
    return not bad and not d["errs"], bad or d["errs"][:3]


def serveur(c, nom: str, a: str, b: str) -> None:
    """One module of the server with a seeded bug; an anchor that is gone makes the mutant survive (see li7)."""
    if c.py[nom].count(a) != 1:
        raise AssertionError(f"anchor of {nom}: {c.py[nom].count(a)}")
    c.py = {**c.py, nom: c.py[nom].replace(a, b)}


MUTANTS = (
    ("LI1", "the old label", lambda c: c.labels.update(acc_term="Admis issus de terminale")),
    ("LI1", "the old label, girls", lambda c: c.labels.update(acc_term_f="Admises issues de terminale")),
    ("LI1", "another field's words", lambda c: c.labels.update(acc_term="Admis de la même académie")),
    ("LI1", "the share relabelled alone", lambda c: c.labels.update(pct_etab_orig="% admis de terminale")),
    ("LI2", "the check of the quality page", ("Bacs = admis venant du même établissement", "Bacs = admis venant de terminale")),
    ("LI2", "the second check", ("Mentions = admis venant du même établissement", "Mentions = admis venus de terminale")),
    ("LI2", "a label typed on the page", ("esc(label(k))}</span><strong>${fmt(rec[k])}", 'k === "acc_term" ? "Admis issus de terminale" : esc(label(k))}</span><strong>${fmt(rec[k])}')),
    ("LI2", "the method of the glossary page", lambda c: serveur(c, "api_methode.py", "venant du même établissement. Les parts", "venant de terminale. Les parts")),
    ("LI2", "the same, cut between two pieces", lambda c: serveur(c, "api_methode.py", "venant du même établissement. Les parts", 'venant "\n        "de terminale. Les parts')),
    ("LI2", "the comparison dropped from the method", lambda c: serveur(c, "api_methode.py", ", et non au nombre d'admis venant du même établissement", "")),
    ("LI2", "a word of the glossary", lambda c: serveur(c, "glossary.py", "Les deux enseignements de spécialité gardés en terminale", "Les admis issus de terminale")),
    ("LI2", "the label of the schema, read as a text", lambda c: serveur(c, "schema.py", "Admises venant du même établissement", "Admises issues de terminale")),
    ("LI3", "the false sentence back", ("Le taux minimum de boursiers, quand la fiche Parcoursup en publie un, est", "Les taux minimaux de boursiers ne sont pas publiés formation par formation ; ils sont")),
    ("LI3", "the condition forgotten", (", quand la fiche Parcoursup en publie un,", "")),
    ("LI3", "a place that does not exist", ("la page de la formation, dans « Places réservées »", "la page de la formation, dans « Bourses »")),
    ("LI3", "a promise", ("en publie un, est sur la page", "en publie un, vous garantit une place : il est sur la page")),
    ("LI3", "the profile forgets it", ('s\'affiche, pour information.${more("Le taux', 's\'affiche, pour information.${esc("Le taux')),
    ("LI3", "« Où je me situe » forgets it", ("aucun ajustement n'est appliqué. Le taux minimum", "aucun ajustement n'est appliqué. Un taux minimum")),
    ("LI3", "« Où je me situe » no longer says that nothing is adjusted", ("aucun ajustement n'est appliqué. Le taux", "Le taux")),
    ("LI3", "the card renamed alone", ("<h2>Places réservées à certains candidats</h2>", "<h2>Égalité d'accès</h2>")),
)


@check("LI7 mutants")
def li7(c):
    survivent, js, labels, py = [], c.js, dict(c.labels), c.py
    par = {n.split()[0]: f for n, f in CHECKS}
    for code, nom, faute in MUTANTS:
        try:
            if callable(faute):
                faute(c)
            elif js.count(faute[0]) not in (1, 2):
                survivent.append((nom, "anchor", js.count(faute[0])))
                continue
            else:
                c.js = js.replace(*faute)
            if par[code](c)[0]:
                survivent.append(nom)
        except AssertionError as exc:
            survivent.append((nom, str(exc)))
        except (AttributeError, LookupError):
            pass
        finally:
            c.js, c.labels, c.py = js, dict(labels), py
    return not survivent, {"mutants": len(MUTANTS), "survive": survivent}


def run(db=None, real=False, browser=False):
    c, out = Ctx(db, real, browser), []
    for name, fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append({"check": name, "ok": bool(ok), "detail": detail})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(a.db, a.real, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "" if r["detail"] in ([], "") else r["detail"])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    sys.exit(0 if all(r["ok"] for r in res) else 1)
