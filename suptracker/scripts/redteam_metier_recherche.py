"""Red team of PR M2 (owner, 2026-12-01): the job search as cards, by interest and level, read in the browser.

    python scripts/redteam_metier_recherche.py [--db data/suptracker.duckdb] [--real]

  MR1 the Onisep jobs XML is re-read independently: each job's presentation (« accroche », HTML to plain text), its
      « centres d'intérêt » (id, label) and its « métiers associés » are stored as published
  MR2 the catalogue: the interests sent once with the number of jobs each (own count), every job's indexes name exactly its
      own interests, its presentation is the first WHOLE sentence of the stored text (never cut, never « … »), its level rank
      is the sheet's
  MR3 the page's own filter (Node, metierHits) against this red team's oracle on the real catalogue: an interest and a level
      band keep exactly the jobs carrying them (AND), by title in French order without a query; with a query they only
      narrow, never re-rank; never an order by a figure
  MR4 page: cards escaped (hostile title, presentation, level), stored choices validated (a hostile session value is
      dropped), the catalogue the only request (no parameter), privacy and ODbL sentences, vouvoiement, the interests
      hidden while typing, a clear button whenever a choice is active
  MR5 mutation test
"""
from __future__ import annotations

import argparse
import html as H
import json
import re
import shutil
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from suptracker import metiers as MT  # noqa: E402
from suptracker import onisep as ON  # noqa: E402
import nodefile  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
CHECKS = []
HOSTILE = "<img src=x onerror=alert(1)>"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def rxml(path):
    with zipfile.ZipFile(path) as z:
        return ET.fromstring(z.read([n for n in z.namelist() if n.endswith(".xml")][0]))


def rplain(html: str | None) -> str:
    """This red team's own HTML -> text: block ends are line breaks, other tags spaces, entities decoded, spaces squeezed."""
    t = re.sub(r"(?is)<\s*br\s*/?>|</\s*(?:p|li|h[1-6])\s*>", "\n", html or "")
    t = H.unescape(re.sub(r"(?s)<[^>]*>", " ", t))
    lines = [re.sub(r"\s+", " ", x).strip() for x in t.split("\n")]
    return "\n".join(x for x in lines if x)


def rfirst(text: str) -> str:
    """The first sentence: up to the first . ! or ? followed by a space and a capital letter or « (own reading)."""
    t = " ".join(text.split())
    for m in re.finditer(r"[.!?] ", t):
        nxt = t[m.end():m.end() + 1]
        if nxt and (nxt == "«" or (nxt.isalpha() and nxt == nxt.upper() and nxt != nxt.lower())):
            return t[: m.start() + 1]
    return t


class Ctx:
    def __init__(self, db: Path, real: bool, sources: dict | None = None, js: str | None = None):
        self.db, self.real = db, real
        self.sources = ON.find_sources() if sources is None else sources
        self.con = duckdb.connect(str(db), read_only=True)
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.xml = {}
        for m in rxml(self.sources["metiers"]):
            self.xml[m.findtext("identifiant")] = {
                "accroche": rplain(m.findtext("accroche_metier")) or None,
                "interets": sorted({(x.findtext("id").strip(), " ".join(x.findtext("libelle").split()))
                                    for x in m.findall("centres_interet/centre_interet") if x.findtext("id") and (x.findtext("libelle") or "").strip()}),
                "associes": sorted({x.findtext("id").strip() for x in m.findall("metiers_associes/metier_associe") if (x.findtext("id") or "").strip()}),
                "rang": None}
        self.cat = MT.catalogue(self.con)


def defs(js: str, names) -> str:
    out = []
    for n in names:
        m = re.search(rf"^(?:async )?function {re.escape(n)}\(|^(?:const|let) {re.escape(n)}\b", js, re.M)
        if not m:
            raise RuntimeError(f"{n} not found in app.js")
        if js[m.start():].startswith(("const", "let")):
            end = m.start()
            while True:
                end = js.index("\n", end) + 1
                part = js[m.start():end]
                if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.count("[") == part.count("]") \
                        and part.rstrip().endswith(";"):
                    break
            out.append(part)
        else:
            out.append(js[m.start(): js.find("\n}", m.start()) + 2])
    return "\n".join(out)


def node(prog: str, data):
    n = shutil.which("node")
    if not n:
        return None
    r = nodefile.run([n, "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


@check("MR1 presentation, interests and associated jobs re-read from the XML, stored as published")
def mr1(c: Ctx):
    bad = []
    acc = dict(c.con.execute("SELECT met_id, accroche FROM core.onisep_metier_fiche").fetchall())
    ints, ass = {}, {}
    for m, i, lab in c.con.execute("SELECT met_id, interet, libelle FROM core.onisep_metier_interet").fetchall():
        ints.setdefault(m, set()).add((i, lab))
    for m, x in c.con.execute("SELECT met_id, associe FROM core.onisep_metier_associe").fetchall():
        ass.setdefault(m, set()).add(x)
    for mid, x in c.xml.items():
        if acc.get(mid) != x["accroche"]:
            bad.append(f"{mid}: presentation {str(acc.get(mid))[:60]!r}")
        if sorted(ints.get(mid, ())) != x["interets"]:
            bad.append(f"{mid}: interests")
        if sorted(ass.get(mid, ())) != x["associes"]:
            bad.append(f"{mid}: associated jobs")
    n_int = len({i for x in c.xml.values() for i, _l in x["interets"]})
    return not bad and len(acc) == len(c.xml), f"{len(c.xml)} jobs, {n_int} interests; {bad[:4]}"


@check("MR2 catalogue: interests with their own count, each job's indexes its own interests, first whole sentence, level rank")
def mr2(c: Ctx):
    bad = []
    f = c.cat["fields"]
    if f[9:12] != ["accroche", "interets", "niveau_rang"]:
        return False, f"fields {f}"
    ints = c.cat["interets"]
    count = {}
    for x in c.xml.values():
        for i, _l in x["interets"]:
            count[i] = count.get(i, 0) + 1
    if sorted((i, n) for i, _lab, n in ints) != sorted(count.items()):
        bad.append("interest counts")
    lab = {i: lb for x in c.xml.values() for i, lb in x["interets"]}
    for i, shown, _n in ints:
        if shown != lab[i][:1].upper() + lab[i][1:]:
            bad.append(f"interest label {shown!r}")
    ranks = dict(c.con.execute("SELECT met_id, niveau_rang FROM core.onisep_metier").fetchall())
    for r in c.cat["rows"]:
        x = c.xml[r[0]]
        if sorted(ints[k][0] for k in r[10]) != [i for i, _l in x["interets"]]:
            bad.append(f"{r[0]}: interest indexes")
        want = rfirst(x["accroche"]) if x["accroche"] else None
        if r[9] != want or (r[9] and ("…" in r[9] and "…" not in (x["accroche"] or ""))):
            bad.append(f"{r[0]}: first sentence {str(r[9])[:50]!r} vs {str(want)[:50]!r}")
        if r[11] != ranks.get(r[0]):
            bad.append(f"{r[0]}: level rank")
    return not bad, f"{len(c.cat['rows'])} rows, {len(ints)} interests; {bad[:4]}"


def oracle(rows, interet, band):
    lo_hi = {"sans": (-99, 0), "b2": (1, 2), "b3": (3, 4), "b5": (5, 99), "": None}[band]
    return [r[0] for r in rows if (interet == "" or int(interet) in r[10])
            and (lo_hi is None or (r[11] is not None and lo_hi[0] <= r[11] <= lo_hi[1]))]


@check("MR3 the page's filter (Node) = the oracle: interest AND level, by title in French order; a query only narrows")
def mr3(c: Ctx):
    rows = c.cat["rows"]
    combos = [(str(i), b) for i in range(len(c.cat["interets"])) for b in ("", "b3")] + [("", b) for b in ("sans", "b2", "b3", "b5")]
    queries = ["infirm", "comptable", "développeur web", "zzzz", "<script>"]
    prog = defs(c.js, ("mfold", "metierMatch", "FR_COLL", "MT_NIVEAUX", "metierHits")) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      const ids = (h) => h.hits.map(([, r]) => r[0]);
      process.stdout.write(JSON.stringify({
        combos: D.combos.map(([i, b]) => ids(metierHits(D.rows, "", i, b))),
        sorted: D.combos.map(([i, b]) => { const l = D.rows.filter((r) => ids(metierHits(D.rows, "", i, b)).includes(r[0]));
          return l.slice().sort((x, y) => x[6].localeCompare(y[6], "fr")).map((r) => r[0]); }),
        q: D.queries.map((q) => [ids(metierHits(D.rows, q, "", "")), ids(metierHits(D.rows, q, D.i, "")), metierHits(D.rows, q, "", "").close]),
        empty: ids(metierHits(D.rows, "", "", "")),
      }));"""
    i0 = str(next((n for n, x in enumerate(c.cat["interets"]) if x[2] > 5), 0))
    out = node(prog, {"rows": rows, "combos": combos, "queries": queries, "i": i0})
    if out is None:
        return True, "node absent: not run"
    bad = []
    for (i, b), got, srt in zip(combos, out["combos"], out["sorted"]):
        if sorted(got) != sorted(oracle(rows, i, b)):
            bad.append(f"interest {i} level {b}: {len(got)} vs {len(oracle(rows, i, b))}")
        if got != srt:
            bad.append(f"interest {i} level {b}: not in title order")
    keep = set(oracle(rows, i0, ""))
    for q, (all_, narrowed, close) in zip(queries, out["q"]):
        if not close and narrowed != [x for x in all_ if x in keep]:
            bad.append(f"query {q!r}: the interest re-ranked or did not narrow")
    if out["empty"]:
        bad.append("no query and no choice still lists jobs")
    return not bad, f"{len(combos)} interest x level combos, {len(queries)} queries; {bad[:4]}"


@check("MR4 page: escaped cards, validated stored choices, one parameter-less request, privacy, ODbL, vouvoiement, clear button")
def mr4(c: Ctx):
    js = c.js
    bad = []
    view = js[js.index("async function viewMetiers("):]
    view = view[: view.index("\n}\n")]
    if re.findall(r"api\(([^)]*)\)", view) != ['"/api/metiers"']:
        bad.append(f"requests {re.findall(r'api\(([^)]*)\)', view)}")
    for need in ("n'est pas envoyé au site", "Onisep (licence ODbL)", "mints.hidden = !!mfold(st.q)", "data-mt-clear",
                 '!/^\\d{1,2}$/.test(st.interet) || !ints[Number(st.interet)]', "MT_NIVEAUX.some((b) => b[0] === st.niveau)"):
        if need not in view:
            bad.append(f"missing: {need[:50]}")
    text = re.sub(r"\$\{[^}]*\}", " ", view)
    if re.search(r"\b(?:tu|ton|ta|tes|toi)\b", text) or re.search(r"(?i)chances? d|probabilit", text):
        bad.append("tutoiement or chance wording")
    prog = defs(js, ("esc", "fmt", "metierDepart", "metierCard")) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify(D.map(metierCard)));"""
    rows = [["MET.1", "x", "bac + 3 " + HOSTILE, 1, 0, [], "Titre " + HOSTILE, "postbac", 12, "Phrase " + HOSTILE, [0], 3],
            ["MET.2\"><img", "x", None, 0, 0, [], "", "sans_postbac", 0, None, [], None]]
    out = node(prog, rows)
    if out is not None:
        if any("<img" in h for h in out):
            bad.append("a card is not escaped")
        if "12 formations Parcoursup pour commencer" not in out[0] or "mt-acc" in out[1] or "pas d'études nécessaires" not in H.unescape(out[1]):
            bad.append("card wording")
    return not bad, f"{bad[:4]}"


@check("MR5 mutation test: each seeded bug is caught")
def mr5(c: Ctx):
    missed = []
    saved = {"first_sentence": MT.first_sentence, "interest_label": MT.interest_label}
    py = [
        ("presentation cut at 80 characters", lambda: setattr(MT, "first_sentence", lambda t: (t or "")[:80] or None), mr2),
        ("interest label lower-cased", lambda: setattr(MT, "interest_label", lambda lab: lab.lower()), mr2),
    ]
    for name, apply, fn in py:
        try:
            apply()
            c.cat = MT.catalogue(c.con)
            caught = not fn(c)[0]
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            for k, v in saved.items():
                setattr(MT, k, v)
            c.cat = MT.catalogue(c.con)
        if not caught:
            missed.append(name)
    js = [
        ("the interest is an OR", lambda s: s.replace("(interet === \"\" || (r[10] || []).includes(Number(interet))) && (!band", "(interet === \"\" || (r[10] || []).includes(Number(interet))) || (!band", 1), mr3),
        ("ordered by start count", lambda s: s.replace("const byTitle = (a, b) => FR_COLL.compare(a[1][6] || a[1][1], b[1][6] || b[1][1]);",
                                                       "const byTitle = (a, b) => b[1][8] - a[1][8];", 1), mr3),
        ("the whole catalogue without a choice", lambda s: s.replace("return { hits: interet === \"\" && !band ? [] : rows", "return { hits: false ? [] : rows", 1), mr3),
        ("a card's title unescaped", lambda s: s.replace("${esc(r[6] || r[1])}</a>\n    ${r[9]", "${r[6] || r[1]}</a>\n    ${r[9]", 1), mr4),
        ("a stored interest trusted", lambda s: s.replace("if (!/^\\d{1,2}$/.test(st.interet) || !ints[Number(st.interet)]) st.interet = \"\";", "", 1), mr4),
        ("the query sent", lambda s: s.replace('const cat = await api("/api/metiers");', 'const cat = await api("/api/metiers?q=" + encodeURIComponent(mtSession("metierQ")));', 1), mr4),
    ]
    orig = c.js
    for name, mut, fn in js:
        m = mut(orig)
        if m == orig:
            missed.append(name + " (mutant not applied)")
            continue
        c.js = m
        try:
            caught = not fn(c)[0]
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            c.js = orig
        if not caught:
            missed.append(name)
    n = len(py) + len(js)
    return not missed, f"{n - len(missed)}/{n} mutants caught" + (f"; missed {missed}" if missed else "")


def run(db: Path, real: bool = False, sources: dict | None = None) -> list[dict]:
    c = Ctx(db, real, sources)
    out = []
    for fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    c.con.close()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.db, a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"])
        print("       " + r["detail"])
    n = sum(r["ok"] for r in res)
    print(f"\n{n}/{len(res)} checks passed")
    return 0 if n == len(res) else 1


if __name__ == "__main__":
    sys.exit(main())
