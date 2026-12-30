"""Red team of the vœux multiples (audit PR 7, owner 2026-11-25): multiples.py, the fiche reader's heading (fiche_parse version 5),
the Mes vœux card « Avant de confirmer sur Parcoursup » and the formation page's note.

    python scripts/redteam_multiples.py [--db data/suptracker.duckdb] [--real]

  VM1 reader: on every saved fiche (masked samples, archived fiches), the vœu multiple = an independent BeautifulSoup reading of
      the heading: its first line when that line does not end with the department of an establishment, verbatim with the
      formation line; crafted headings (hostile, one line, an establishment with its town) give None.
  VM2 groups: core.voeu_multiple re-derived independently on crafted rows: same campaign AND same name AND same formation line,
      at least two formations; a name printed on one fiche alone, another campaign or another formation line is another group.
  VM3 count: multiples.compte and its page twin vxCompte = an independent count (each group once) on 300 random lists.
  VM4 card (Node): « N formations, soit M vœux », one line per group naming its formations, the group name escaped, a formation
      alone in its group said so, the concours hedge never repeated for a grouped formation, no « liste valide », vouvoiement.
  VM5 page: the note on the formation page (escaped, absent without a group), the API keys, the counter of the guide in
      formations, the list route unchanged (codes only, no-store).
  VM6 real data (--real, a warehouse built with reader version 5): every stored group re-derived from data/fiches/identite.csv,
      at least two formations each; the IFSI coverage measured and printed. The published warehouse may wait for its build
      (scripts/attente.py): the fiches read again since count with the name it holds, and the groups must be equal.
  VM13 that wait, crafted: a fiche read again waits, 3 days at most; a wrong group, a wrong count, a fiche not read again fail.
  VM7 plumbing: build order, reader version, harvest columns, README, CLAUDE.md, durations.json, the test file.
  VM8 mutation test of every other check (mutants built in memory).
  The rule of the seven families (owner, 2026-12-27):
  VM9 rule: 10 vœux, 10 sous-vœux per vœu, 20 in all, the seven families and the address = Parcoursup's page kept word for word in
     data/regles/sous_voeux_2027.txt; multiples.py and app.js carry the same numbers.
  VM10 families: `familles` on a crafted map = a table written by hand (renamed BTS, a BUT after its parcours, ECG per lycée,
     apprenticeship apart, an older map ignored); --real: on every formation of SIES that is on the map, in a family if and only if
     SIES files it there, and one SIES speciality = one group.
  VM11 sub-wishes: multiples.sous_voeux and vxSous = an independent count on random lists; vxLimites speaks only past 10 / 10 / 20.
  VM12 page: the note, the card and the limits rendered (escaped, never « Fait » past a limit, vouvoiement, sentences of 30 words).
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import random
import re
import shutil
import subprocess
import sys
import types
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb
import os as _os_nf, sys as _sys_nf  # noqa: E401,E402  lot 1, PR 9: Node programs through a file (nodefile.py)
_sys_nf.path.insert(0, _os_nf.path.dirname(_os_nf.path.abspath(__file__)))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)

CHECKS = []
HOSTILE = '<img src=x onerror=alert(1)>"\''
TU = re.compile(r"(?i)\b(tu|ton|ta|tes|toi)\b")
BAN = re.compile(r"(?i)liste (?:est )?valide|vos chances|probabilit|garanti|vous serez admis")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(name: str, src: str, pkg: bool = True):
    import suptracker  # noqa: F401
    m = types.ModuleType(f"suptracker.{name}_rt" if pkg else f"{name}_rt")
    m.__package__ = "suptracker" if pkg else ""
    m.__file__ = str(ROOT / ("suptracker" if pkg else "scripts") / f"{name}.py")
    exec(compile(src, m.__file__, "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, db: Path, real: bool = False):
        self.db = db if db and db.exists() else None
        self.real = real and self.db is not None
        self.src = {k: apitext.chemin(ROOT / "suptracker" / f"{k}.py").read_text() for k in ("multiples", "liste", "api", "build", "reconnaissance")}
        self.src["attente"] = (ROOT / "scripts" / "attente.py").read_text()
        self.src["fiche_parse"] = (ROOT / "scripts" / "fiche_parse.py").read_text()
        self.src["fiches_grilles"] = (ROOT / "scripts" / "fiches_grilles.py").read_text()
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text()

    def mod(self, k):
        return load(k, self.src[k], pkg=k not in ("fiche_parse",))

    def attente(self):
        return load("attente", self.src["attente"], pkg=False)


def top(js: str, name: str) -> str:
    import redteam_liste as RL
    return RL.top(js, name)


# ------------------------------------------------------------------ VM1 reader
DEP = re.compile(r"\(\s*(?:\d{2,3}|2[AB])\s*\)\s*$|\s-\s*(?:\d{2,3}|2[AB])\s*\)\s*$")


def rt_heading(page: str):
    from bs4 import BeautifulSoup
    h = BeautifulSoup(page, "html.parser").find("h2", id="libelle-etab-ff")
    if h is None:
        return None
    lines, cur = [], []
    for el in h.children:
        if getattr(el, "name", None) == "br":
            lines.append("".join(cur))
            cur = []
        else:
            cur.append(el.get_text() if hasattr(el, "get_text") else str(el))
    lines.append("".join(cur))
    lines = [re.sub(r"\s+", " ", x.replace("\xa0", " ")).strip() for x in lines]
    lines = [x for x in lines if x]
    if len(lines) < 2:
        return None
    first, rest = lines[0], " ".join(lines[1:])
    if DEP.search(first):
        return None
    return {"nom": first, "formation": rest}


CRAFTED = [
    ('<h2 id="libelle-etab-ff" class="x">\n Regroupement IFSI Université de Lille<br>D.E Infirmier\n</h2>',
     {"nom": "Regroupement IFSI Université de Lille", "formation": "D.E Infirmier"}),
    ('<h2 id="libelle-etab-ff">Lycée Descartes (Tours - 37)<br><span class="fr-h4">CPGE - BCPST</span></h2>', None),
    ('<h2 id="libelle-etab-ff">Université de Brest (EPE) (29)<br>Licence</h2>', None),
    ('<h2 id="libelle-etab-ff">Lycée A (Ajaccio - 2A)<br>BTS</h2>', None),
    ('<h2 id="libelle-etab-ff">Lycée F. Mitterrand (Château-Chinon (Ville) - 58)<br>BTS - Tourisme</h2>', None),
    ('<h2 id="libelle-etab-ff">Concours ' + HOSTILE.replace("<", "&lt;").replace(">", "&gt;") + '<br>Formation</h2>',
     {"nom": "Concours " + HOSTILE, "formation": "Formation"}),
    ('<h2 id="libelle-etab-ff">Réseau ScPo – concours commun</h2>', None),
    ('<h2 id="libelle-etab">Réseau<br>X</h2>', None),
    ('<h2 id="libelle-etab-ff">Regroupement contact x.y@ifsi.fr<br>D.E Infirmier</h2>',
     {"nom": "Regroupement contact x.y@ifsi.fr", "formation": "D.E Infirmier"}),     # contacts kept (owner 2026-12-18)
]


def saved_pages() -> list[Path]:
    out = sorted((ROOT / "data" / "fiches" / "echantillon").glob("*.html"))
    out += sorted((ROOT / "data" / "rapports" / "probe" / "wayback_fiches").glob("*.html"))
    return out


@check("VM1 reader: the heading's vœu multiple = an independent BeautifulSoup reading on every saved fiche and crafted headings")
def vm1(c: Ctx):
    fp = c.mod("fiche_parse")
    bad, n, named = [], 0, 0
    for page, want in CRAFTED:
        mine = rt_heading(page)
        mine = mine and {k: fp.mask(v) for k, v in mine.items()}
        if fp.voeu_multiple(page) != want or mine != want:
            bad.append(f"crafted {page[:50]!r}: {fp.voeu_multiple(page)} / {rt_heading(page)} != {want}")
    for p in saved_pages():
        t = p.read_text(encoding="utf-8", errors="replace")
        got, want = fp.voeu_multiple(t), rt_heading(t)
        want = want and {k: fp.mask(v) for k, v in want.items()}
        n += 1
        named += got is not None
        if got != want:
            bad.append(f"{p.name}: {got} != {want}")
        if got is not None and fp.parse(t).get("voeu_multiple") != got:
            bad.append(f"{p.name}: parse() does not carry it")
    # a contact removed at its owner's request (coordonnees.RETIRES) is masked in the heading too (owner 2026-12-18)
    from suptracker import coordonnees as CO
    old = CO.RETIRES
    CO.RETIRES = frozenset({"x.y@ifsi.fr"})
    try:
        r = fp.voeu_multiple('<h2 id="libelle-etab-ff">Regroupement contact x.y@ifsi.fr<br>D.E Infirmier</h2>')
    finally:
        CO.RETIRES = old
    if not r or "x.y@" in r["nom"] or CO.RETIRE_MASK not in r["nom"]:
        bad.append(f"a removed contact kept in the heading: {r}")
    lille = ROOT / "data" / "fiches" / "echantillon" / "code_23130.html"
    if lille.exists() and (fp.voeu_multiple(lille.read_text(encoding="utf-8")) or {}).get("nom") != "Regroupement IFSI Université de Lille":
        bad.append("the Lille IFSI regroupement is not read")
    return not bad, f"{len(CRAFTED)} crafted, {n} saved fiches, {named} name a vœu multiple; {bad[:4]}"


# ------------------------------------------------------------------ VM2 groups
ROWS = [  # (code, session, nom, formation)
    ("1", 2026, "Regroupement IFSI Université de Lille", "D.E Infirmier"),
    ("2", 2026, "Regroupement IFSI Université de Lille", "D.E Infirmier"),
    ("3", 2026, "Regroupement IFSI Université de Lille", "D.E Infirmier"),
    ("4", 2026, "Concours Geipi Polytech", "Formation d'ingénieur Bac + 5 - Bac général"),
    ("5", 2026, "Concours Geipi Polytech", "Formation d'ingénieur Bac + 5 - Bac technologique"),
    ("6", 2026, "Concours Geipi Polytech", "Formation d'ingénieur Bac + 5 - Bac général"),
    ("7", 2026, "ASKORIA", "D.E Educateur Spécialisé"),                    # alone: no group
    ("8", 2025, "Regroupement IFSI Université de Lille", "D.E Infirmier"),  # another campaign, alone
    ("9", 2026, None, None),
    ("10", 2026, "Concours " + HOSTILE, "X"), ("11", 2026, "Concours " + HOSTILE, "X"),
    ("12", None, "Regroupement IFSI Université de Lille", "D.E Infirmier"),
    # a row stored before the reader handled bracketed towns: an establishment, never a group
    ("13", 2026, "Lycée F. Mitterrand (Château-Chinon (Ville) - 58)", "BTS - Tourisme"),
    ("14", 2026, "Lycée F. Mitterrand (Château-Chinon (Ville) - 58)", "BTS - Tourisme"),
]


def rt_groups(rows) -> dict:
    by: dict = {}
    for cod, s, nom, f in rows:
        if nom and f and s is not None and not DEP.search(nom):
            by.setdefault((s, nom, f), []).append(cod)
    return {cod: {"nom": k[1], "formation": k[2], "session": k[0], "n_formations": len(v)} for k, v in by.items() if len(v) >= 2 for cod in v}


def crafted_con(mu, rows=ROWS):
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("""CREATE TABLE core.fiche_identite (cod_aff_form VARCHAR, session INTEGER, etab_type VARCHAR, bourses BOOLEAN,
        labels_codes VARCHAR, labels_textes VARCHAR, categorie VARCHAR, source VARCHAR, voeu_multiple VARCHAR, voeu_multiple_formation VARCHAR)""")
    con.executemany("INSERT INTO core.fiche_identite VALUES (?, ?, NULL, NULL, NULL, NULL, 'aucun', 'label', ?, ?)", rows)
    mu.build(con)
    return con


@check("VM2 groups: same campaign, name and formation line, at least two formations, re-derived independently")
def vm2(c: Ctx):
    mu = c.mod("multiples")
    con = crafted_con(mu)
    codes = [r[0] for r in ROWS] + ["404"]
    got, want = mu.of_codes(con, codes), rt_groups(ROWS)
    bad = [] if got == want else [f"{got} != {want}"]
    if set(want) != {"1", "2", "3", "4", "6", "10", "11"}:
        bad.append(f"the oracle itself: {sorted(want)}")
    if mu.for_formation(con, "7") is not None or mu.for_formation(con, "1") != want["1"]:
        bad.append("for_formation")
    old = duckdb.connect()
    old.execute("CREATE SCHEMA core")
    old.execute("CREATE TABLE core.fiche_identite (cod_aff_form VARCHAR, session INTEGER)")
    if mu.build(old) != 0 or mu.of_codes(old, ["1"]) != {}:
        bad.append("a warehouse read by an older reader must give no group")
    if mu.of_codes(duckdb.connect(), ["1"]) != {}:
        bad.append("a warehouse without the table must give no group")
    return not bad, f"{len(want)} grouped codes; {bad[:3]}"


# ------------------------------------------------------------------ VM3 count
def rt_count(voeux) -> int:
    keys = [(v["voeu_multiple"]["session"], v["voeu_multiple"]["nom"], v["voeu_multiple"]["formation"]) if v.get("voeu_multiple") else None
            for v in voeux]
    return sum(1 for k in keys if k is None) + len({k for k in keys if k is not None})


def node(prog: str, data):
    exe = shutil.which("node")
    if not exe:
        return None
    r = nodefile.run([exe, "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def random_lists(n=300):
    rnd = random.Random(20261125)
    groups = [{"nom": "Regroupement IFSI " + x, "formation": "D.E Infirmier", "session": 2026, "n_formations": 5} for x in "ABC"]
    groups.append({"nom": "Regroupement IFSI A", "formation": "D.E Infirmier", "session": 2025, "n_formations": 3})
    groups.append({"nom": "Regroupement IFSI A", "formation": "Autre ligne", "session": 2026, "n_formations": 2})
    out = []
    for _ in range(n):
        k = rnd.randint(0, 10)
        out.append([{"cod_aff_form": str(i), "voeu_multiple": rnd.choice(groups + [None, None, None])} for i in range(k)])
    return out


@check("VM3 count: multiples.compte and the page twin vxCompte = an independent count on 300 random lists")
def vm3(c: Ctx):
    mu = c.mod("multiples")
    lists = random_lists()
    bad = [i for i, L in enumerate(lists) if mu.compte(L) != rt_count(L)]
    prog = "\n".join(top(c.js, n) for n in ("vmKey", "vxCompte")) + """
const P = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(P.map((L) => vxCompte(L))));"""
    js = node(prog, lists)
    if js is not None:
        bad += [f"js {i}" for i, (L, n) in enumerate(zip(lists, js)) if n != rt_count(L)]
    return not bad, f"{len(lists)} lists{'' if js is not None else ' (node absent: Python only)'}; {bad[:5]}"


# ------------------------------------------------------------------ VM4 card
def _cal():
    ev = [{"key": "fin_voeux", "debut": "2027-03-11", "verifie": True}, {"key": "confirmation", "debut": "2027-04-01", "verifie": True}]
    return {"campagne": 2027, "evenements": ev, "regles": {"voeux_max": 10, "apprentissage_max": 10, "sous_voeux": True, "apprentissage_apres": True}}


def card_renders(js: str, cases):
    import redteam_liste as RL
    names = RL.NAMES
    prog = """let STORE = {};
const store = { get: (k, d) => (k in STORE ? STORE[k] : d), set: (k, v) => { STORE[k] = v; } };
const localIso = () => "2027-02-01";
""" + "\n".join(top(js, n) for n in names) + """
const P = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(P.map(([ids, f, opts]) => verifierCard(ids, f, P.cal, opts))));"""
    prog = prog.replace("P.cal", json.dumps(_cal()))
    return node(prog, cases)


@check("VM4 card: « N formations, soit M vœux », one line per group, escaped, a lone sub-wish said, no concours hedge repeated")
def vm4(c: Ctx):
    lille = {"nom": "Regroupement IFSI Université de Lille", "formation": "D.E Infirmier", "session": 2026, "n_formations": 12}
    host = {"nom": "Réseau " + HOSTILE, "formation": "IEP", "session": 2026, "n_formations": 7}
    v = lambda cod, g=None, conc=None: {"cod_aff_form": cod, "connu": True, "dans_carte": True, "concours": conc,  # noqa: E731
                                         "apprentissage": False, "voeu_multiple": g}
    f1 = {"session": 2025, "carte_session": 2026, "voeux": [v("1", lille), v("2", lille), v("3", lille), v("4"), v("5", host, "Concours commun"),
                                                            v("6", None, "Concours SESAME"), v("8", host, "Concours commun")]}
    f2 = {"session": 2025, "carte_session": 2026, "voeux": [v("1", lille), v("4")]}
    f3 = {"session": 2025, "carte_session": 2026, "voeux": [v("4"), v("7")]}
    noms = {"1": "IFSI A", "2": "IFSI B", "3": "IFSI C", "4": "Lycée D", "5": "IEP E", "6": "École F", "7": "Lycée G", "8": "IEP H"}
    opts = {"noms": noms, "securite": "ok", "today": "2027-02-01"}
    r = card_renders(c.js, [[list("1234568"), f1, opts], [["1", "4"], f2, opts], [["4", "7"], f3, opts]])
    if r is None:
        return True, "node not installed"
    full, lone, plain_ = r
    txt = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).replace("\xa0", " ")  # noqa: E731
    bad = []
    t = txt(full)
    if "Votre liste compte 7 formations, soit 4 vœux sur Parcoursup" not in t:
        bad.append("the count of vœux")
    lines = [txt(x) for x in re.findall(r"<li[^>]*>(.*?)</li>", full, re.S)]
    g = [x for x in lines if "Regroupement IFSI Université de Lille" in x]
    if len(g) != 1 or not all(n in g[0] for n in ("IFSI A", "IFSI B", "IFSI C")) or "un seul vœu" not in g[0] or "Lycée D" in g[0]:
        bad.append(f"the group line {g}")
    if "<img" in full or "onerror=alert(1)>" in full:
        bad.append("a group name unescaped")
    if any("IEP E" in x and "concours commun. Sur Parcoursup, elle peut compter" in x for x in lines):
        bad.append("the concours hedge repeated for a formation the fiche groups")
    if not any("École F" in x and "concours" in x for x in lines):
        bad.append("a concours formation without a fiche group lost its line")
    if "compteraient avec elle pour un seul vœu" not in txt(lone) or "12 formations" not in txt(lone) or "soit" in txt(lone).split("Votre liste compte")[1][:40]:
        bad.append("a formation alone in its group")
    if "Votre liste compte 2 vœux." not in txt(plain_) or "vœu multiple" in txt(plain_) or "sous-vœux" not in txt(plain_):
        bad.append("a list without a group changed")
    for h in (full, lone, plain_):
        if BAN.search(txt(h)) or TU.search(txt(h)):
            bad.append("wording")
    return not bad, f"3 renders; {bad[:4]}"


# ------------------------------------------------------------------ VM5 page and API
@check("VM5 page: the formation page note (escaped, absent without a group), the API keys, the guide's counter in formations")
def vm5(c: Ctx):
    bad = []
    prog = "\n".join(top(c.js, n) for n in ("esc", "fmt", "vmKey", "vmNote")) + """
const P = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify([vmNote(P.g), vmNote(null), vmNote({ nom: 1 })]));"""
    r = node(prog, {"g": {"nom": "Regroupement " + HOSTILE, "formation": "D.E", "session": 2026, "n_formations": 4}})
    if r is not None:
        note, none, broken = r
        if "<img" in note or "4 formations" not in note or "un seul vœu" not in note or none != "" or broken != "":
            bad.append(f"note {note[:80]!r} / {none!r} / {broken!r}")
    if "</div>${vmNote(d.voeu_multiple)}\n  </div>" not in c.js:
        bad.append("the note is not on the formation page")
    if '"voeu_multiple": MU.for_formation(_con().cursor(), rec["cod_aff_form"]),' not in c.src["api"]:
        bad.append("/api/formation does not carry the group")
    if '"voeu_multiple": groupes.get(cod)' not in c.src["liste"] or '"n_voeux": MU.compte(out)' not in c.src["liste"]:
        bad.append("/api/liste/verifier does not carry the groups")
    if '"paramedical": para.get(cod)}' not in c.src["liste"] or '"paramedical": para.get(v["cod_aff_form"]),' not in c.src["api"]:
        bad.append("the paramedical filière is not sent")
    if "dans votre liste (les sous-vœux d'un même vœu multiple comptent pour un seul vœu)" not in c.js:
        bad.append("the guide counts formations as vœux")
    return not bad, f"{bad}"


# ------------------------------------------------------------------ VM6 real data
@check("VM6 real data: every stored group re-derived from data/fiches/identite.csv, IFSI coverage measured")
def vm6(c: Ctx):
    if not c.real:
        return True, "not --real"
    con = duckdb.connect(str(c.db), read_only=True)
    has = con.execute("""SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'voeu_multiple'""").fetchone()[0]
    path = ROOT / "data" / "fiches" / "identite.csv"
    rows = list(csv.DictReader(open(path, encoding="utf-8"))) if path.exists() else []
    if not has or not rows or "voeu_multiple" not in rows[0]:
        return True, "warehouse or fiches not read by reader version 5 yet (the harvest, then the data workflow)"
    want = rt_groups([(r["cod_aff_form"], int(r["session"]) if r["session"].isdigit() else None, r["voeu_multiple"] or None,
                       r["voeu_multiple_formation"] or None) for r in rows])
    got = {c_: {"nom": n, "formation": f, "session": s, "n_formations": k}
           for c_, n, f, s, k in con.execute("SELECT cod_aff_form, nom, formation, session, n_formations FROM core.voeu_multiple").fetchall()}
    note = ""
    if got != want:
        built = con.execute("SELECT value FROM meta.build WHERE key = 'built_at'").fetchone()[0]
        AT = c.attente()
        ok, note = AT.attend(c.db)
        if ok:
            ok, note = groupes_ok(AT, [(r["cod_aff_form"], int(r["session"]) if r["session"].isdigit() else None, r["voeu_multiple"] or None,
                                        r["voeu_multiple_formation"] or None) for r in rows], got, AT.relues(path.parent, built), built,
                                  datetime.now(timezone.utc).date())
    bad = [] if got == want or ok else [f"{len(set(got) ^ set(want))} codes differ, e.g. {sorted(set(got) ^ set(want))[:5]} ({note})"]
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    ifsi = [x for (x,) in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND fili = 'IFSI'", [latest]).fetchall()]
    cov = sum(x in got for x in ifsi)
    groups = {(v["session"], v["nom"], v["formation"]) for v in got.values()}
    if ifsi and cov / len(ifsi) < 0.5:
        bad.append(f"only {cov} of {len(ifsi)} IFSI in a group: the heading rule may have stopped matching")
    return not bad, f"{len(got)} formations in {len(groups)} groups; IFSI {cov}/{len(ifsi)}; {note} {bad[:3]}"


def groupes_ok(AT, rows, got, relu, built_at, today) -> tuple[bool, str]:
    alors, ok, why = AT.groupes_au_build(rows, got, relu, built_at, today)
    if ok and rt_groups(alors) != got:
        return False, "the groups differ on fiches not read again since the build"
    return ok, f"the warehouse waits for the next build ({why})" if ok else why


@check("VM13 a fiche read again since the build waits, 3 days at most; a wrong group, count or name still fails")
def vm13(c: Ctx):
    AT = c.attente()
    before = [("1", 2027, "IFSI A", "Soins"), ("2", 2027, "IFSI A", "Soins"), ("3", 2027, "IFSI A", "Soins"), ("4", 2027, "IFSI B", "Soins"),
              ("5", 2027, "IFSI B", "Soins"), ("6", 2027, None, None)]
    held, built, day = rt_groups(before), "2026-12-30T01:00:00+00:00", date(2026, 12, 30)
    after = [("1", 2027, "IFSI B", "Soins"), *before[1:5], ("6", 2027, "IFSI B", "Soins"), ("7", 2027, "IFSI A", "Soins")]     # 1 moves, 6 and 7 join
    relu = {"1": "2026-12-30", "6": "2026-12-30", "7": "2026-12-30"}
    wrong_count = {k: dict(v, n_formations=v["n_formations"] + 1) if k == "4" else v for k, v in held.items()}
    cases = {"three fiches read again": (after, held, relu, day, True), "the third day": (after, held, relu, date(2027, 1, 2), True),
             "the fourth day": (after, held, relu, date(2027, 1, 3), False),
             "one waits since the fourth day, another read today": (after, held, {**relu, "6": "2027-01-03"}, date(2027, 1, 3), False),
             "one dated next June": (after, held, {**relu, "6": "2027-06-01"}, day, False),
             "one of them not read again": (after, held, {k: v for k, v in relu.items() if k != "6"}, day, False),
             "a fiche the build should have had": (after, held, {**relu, "7": "2026-12-28"}, day, False),
             "a group lost": (after, {k: v for k, v in held.items() if v["nom"] != "IFSI B"}, relu, day, False),
             "a wrong count": (after, wrong_count, relu, day, False),
             "a wrong name": (after, {**held, "2": dict(held["2"], nom="IFSI C")}, relu, day, False),
             "a code of no fiche": (after, {**held, "9": held["2"]}, relu, day, False),
             "no fiche read again": (before, wrong_count, {}, day, False)}
    bad = [(n, r) for n, (rows, got, re_, d, exp) in cases.items() if (r := groupes_ok(AT, rows, got, re_, built, d))[0] != exp]
    return not bad, f"{len(cases)} cases; {bad[:3]}"


# ------------------------------------------------------------------ VM7 plumbing
@check("VM7 plumbing: build order, reader version 5, harvest columns, docs, durations, test file")
def vm7(c: Ctx):
    b = c.src["build"]
    bad = []
    i, j = b.find("reconnaissance.build(con)"), b.find("multiples.build(con)")
    if i < 0 or j < i:
        bad.append("multiples.build must run after reconnaissance.build")
    if not re.search(r"^VERSION = ([5-9]|\d\d)\b", c.src["fiche_parse"], re.M) or 'out["voeu_multiple"] = voeu_multiple(page)' not in c.src["fiche_parse"]:
        bad.append("reader version")
    ids = re.search(r"^ID_COLS = \[(.*?)\]", c.src["fiches_grilles"], re.M | re.S)   # later readers add columns after them
    if not ids or '"voeu_multiple", "voeu_multiple_formation"' not in ids.group(1):
        bad.append("harvest columns")
    if 'r.get("voeu_multiple") or None, r.get("voeu_multiple_formation") or None' not in c.src["reconnaissance"]:
        bad.append("fiche_identite columns")
    readme = (ROOT / "README.md").read_text()
    claude = memoire.texte()
    dur = json.loads((ROOT / "tests" / "durations.json").read_text())
    for x, ok in (("README", "multiples.py" in readme and "vœu multiple" in readme), ("CLAUDE.md", "redteam_multiples.py" in claude),
                  ("durations", "tests/test_multiples.py" in dur), ("test", (ROOT / "tests" / "test_multiples.py").exists())):
        if not ok:
            bad.append(x)
    return not bad, f"{bad}"


# ------------------------------------------------------------------ VM9 rule
def regle() -> str:
    return re.sub(r"\s+", " ", (ROOT / "data" / "regles" / "sous_voeux_2027.txt").read_text(encoding="utf-8").replace("\xa0", " "))


@check("VM9 rule: the numbers, the families and the address = Parcoursup's own page, in Python and in the page")
def vm9(c: Ctx):
    t, mu, bad = regle(), c.mod("multiples"), []
    par, total = map(int, re.search(r"sous-vœux est limité à (\d+) par vœu,? dans la limite de (\d+) sous-vœux au total", t).groups())
    maxi = int(re.search(r"Vous pouvez formuler jusqu’à (\d+) vœux pour des formations sélectives", t).group(1))
    para = int(re.search(r"Pour les formations paramédicales \(diplômes d'État et certificats de capacité\), vous êtes limité à (\d+) vœux par filière", t).group(1))
    if (mu.SOUS_PAR_VOEU, mu.SOUS_TOTAL, mu.PARAMEDICAL_MAX) != (par, total, para):
        bad.append("multiples.py")
    js = re.search(r"const SOUS_VOEUX = \{ parVoeu: (\d+), total: (\d+), paramedical: (\d+), campagne: (\d+), url: \"([^\"]+)\",\s+familles: \"BTS, BUT, prépas, DCG, DN MADE, travail social ou DNA\" \};", c.js)
    if not js or tuple(map(int, js.groups()[:4])) != (par, total, para, 2027) or js.group(5) not in t:
        bad.append("app.js")
    if f"const VOEUX_PARCOURSUP_MAX = {maxi};" not in c.js:
        bad.append("vœux")
    listed = t[t.index("1/ Les formations"):t.index("2/ Les formations")]
    for w in ("BTS", "BUT", "DN MADE", "DCG", "CPGE", "EFTS", "DNA"):
        if w not in listed:
            bad.append(f"{w} is not in the official list")
    if "Pour demander une LPS en Ile-de-France, vous formulez un vœu \"LPS\" qui compte pour un vœu" not in t:
        bad.append("LPS")
    if "19 ENSA" not in t or "ne sont pas décomptés" not in t:
        bad.append("ENSA")
    return not bad, f"{maxi} / {par} / {total}; {bad}"


# ------------------------------------------------------------------ VM10 families
CARTE = [  # (code, map, mention_lib, uai, apprenticeship) and, by hand, the expected (name, sous-vœu)
    ("1", 2027, "BTS - Administration, management et ressources humaines", "A", False, ("BTS - Administration, management et ressources humaines", "1")),
    ("2", 2027, "BTS - Administration, management et ressources humaines", "B", False, ("BTS - Administration, management et ressources humaines", "2")),
    ("3", 2027, "BUT - Cybersécurité,BUT - Réseaux informatiques et Télécommunications", "A", False, ("BUT - Réseaux informatiques et Télécommunications", "3")),
    ("4", 2027, "BUT - Qualité, logistique industrielle et organisation", "A", False, ("BUT - Qualité, logistique industrielle et organisation", "4")),
    ("5", 2027, "CPGE - ECG - Mathématiques appliquées + ESH", "L1", False, ("CPGE - ECG", "CPGE - ECG L1")),
    ("6", 2027, "CPGE - ECG - Mathématiques approfondies + HGG", "L1", False, ("CPGE - ECG", "CPGE - ECG L1")),
    ("7", 2027, "CPGE - ECG - Mathématiques approfondies + HGG", "L2", False, ("CPGE - ECG", "CPGE - ECG L2")),
    ("8", 2027, "CPGE - ECT - Option technologique", "L1", False, ("CPGE - ECT - Option technologique", "8")),
    ("9", 2027, "D.E Educateur Spécialisé", "S", False, ("D.E Educateur Spécialisé", "9")),
    ("10", 2027, "D.E Infirmier", "S", False, None), ("11", 2027, "L1 - Droit", "U", False, None),
    ("12", 2027, "BTS - Tourisme", "A", True, None),                                       # apprenticeship: counted apart
    ("13", 2026, "BTS - Tourisme", "A", False, None),                                      # an older map
    ("14", 2027, "DCG - Diplôme de Comptabilité et de Gestion", "A", False, ("DCG - Diplôme de Comptabilité et de Gestion", "14")),
    ("15", 2027, "Diplôme National d'Art", "A", False, ("Diplôme National d'Art", "15")),
    ("16", 2027, "Formation des écoles supérieures d'art Bac + 3", "A", False, None), ("17", 2027, None, "A", False, None),
    ("18", 2027, "BTSA - Viticulture-oenologie", "A", False, ("BTSA - Viticulture-oenologie", "18")),
    ("19", 2027, "CPGE - ECG - Mathématiques appliquées + ESH", None, False, ("CPGE - ECG", "19")),
    ("20", 2027, "DN MADE - Graphisme", "A", False, ("DN MADE - Graphisme", "20")),
    ("21", 2027, "Classe de mise à niveau - BTS Hôtellerie", "A", False, None),
    ("23", 2027, "BTSM - Pêche et gestion", "A", False, ("BTSM - Pêche et gestion", "23")),
    ("24", 2027, "D.E Assistant de Service Social", "A", False, ("D.E Assistant de Service Social", "24")),
    ("25", 2027, "D.E Educateur de Jeunes Enfants", "A", False, ("D.E Educateur de Jeunes Enfants", "25")),
    ("26", 2027, "D.E Educateur Technique Spécialisé", "A", False, ("D.E Educateur Technique Spécialisé", "26")),
    ("22", 2027, "BUT - Cybersécurité,BTS - Comptabilité et gestion", "A", False, ("BTS - Comptabilité et gestion", "22")),
]


IDF = ("Paris", "Seine-et-Marne", "Yvelines", "Essonne", "Hauts-de-Seine", "Seine-Saint-Denis", "Val-de-Marne", "Val-d'Oise")
SANTE = [(f"P{i}", d) for i, d in enumerate((*IDF, "Rhône", "Oise", None))]          # a Licence Portail Santé per département
PARA = {"D.E Infirmier": "soins infirmiers", "Certificat de capacité d'Orthophoniste": "orthophonie", "DTS Imagerie médicale et radiologie thérapeutique": None,
        "D.E manipulateur/trice en électroradiologie médicale": "électroradiologie médicale", "D.E Audioprothésiste": "audioprothèse",
        "Certificat de capacité d'Orthoptiste": "orthoptie", "D.E Psychomotricien": "psychomotricité", "D.E Ergothérapeute": "ergothérapie",
        "D.E Pédicure-Podologue": "pédicurie-podologie", "D.E Technicien de Laboratoire Médical": "technique de laboratoire médical", "BTS - Tourisme": None}


@check("VM10 families: the speciality the newest map prints = one vœu, an ECG lycée = one sous-vœu, apprenticeship apart")
def vm10(c: Ctx):
    mu, bad = c.mod("multiples"), []
    con = crafted_con(mu, [("9", 2027, "OCELLIA", "D.E Educateur Spécialisé"), ("30", 2027, "OCELLIA", "D.E Educateur Spécialisé")])
    con.execute("CREATE TABLE core.carto_nouvelle (cod_aff_form VARCHAR, carto_session INTEGER, mention_lib VARCHAR, etab_uai VARCHAR, apprentissage BOOLEAN, departement VARCHAR)")
    con.executemany("INSERT INTO core.carto_nouvelle VALUES (?, ?, ?, ?, ?, ?)", [(*r[:5], "Paris") for r in CARTE]
                    + [(k, 2027, "L1 - Licence Portail Santé", "U", False, d) for k, d in SANTE] + [(f"M{i}", 2027, m, "U", False, "Nord") for i, m in enumerate(PARA)])
    lps = mu.of_codes(con, [k for k, _ in SANTE])
    if {k for k, _ in SANTE[:8]} != set(lps) or any(g["limite"] or not g["regle"] for g in lps.values()) or mu.compte([{"voeu_multiple": lps.get(k)} for k, _ in SANTE]) != 4:
        bad.append(("LPS of Île-de-France: one vœu, no limit; elsewhere one by one", lps))
    if mu.paramedical(con, [f"M{i}" for i in range(len(PARA))]) != {f"M{i}": w for i, w in enumerate(PARA.values()) if w}:
        bad.append("paramedical filières")
    got = mu.of_codes(con, [r[0] for r in CARTE] + ["30", "404"])
    for r in CARTE:
        g, want = got.get(r[0]), r[5]
        if (g and (g["nom"], g["sous_voeu"], g["formation"], g["session"], g["limite"])) != (want and (want[0], want[1], want[0], 2027, True)):
            bad.append((r[0], g))
    if got.get("30", {}).get("nom") != "OCELLIA" or "limite" in got["30"] or "404" in got:
        bad.append("the fiche's name where no rule applies")
    detail = f"{len(CARTE)} crafted"
    if c.real:
        w = duckdb.connect(str(c.db), read_only=True)
        rows = w.execute("""SELECT f.cod_aff_form, f.fili, f.form_lib_voe_acc, f.fil_lib_voe_acc FROM core.formation_year f JOIN core.carto_nouvelle k
            USING (cod_aff_form) WHERE f.session = (SELECT max(session) FROM core.formation_year) AND k.apprentissage IS NOT TRUE
            AND k.carto_session = (SELECT max(carto_session) FROM core.carto_nouvelle)""").fetchall()
        fam = {k: g for k, g in mu.familles(w, [r[0] for r in rows]).items() if g["limite"]}
        from suptracker import liste as LI                                 # end to end: the filière sent, the IFSI sentences for an IFSI alone
        for m, para, ifsi in (("Certificat de capacité d'Orthophoniste", "orthophonie", False), ("D.E Ergothérapeute", "ergothérapie", False),
                              ("D.E Infirmier", "soins infirmiers", True), ("BTS - Tourisme", None, False)):
            ids = [x for (x,) in w.execute("SELECT cod_aff_form FROM core.carto_nouvelle WHERE mention_lib = ? AND apprentissage IS NOT TRUE ORDER BY 1", [m]).fetchall()][:30]
            v = LI.verifier(w, ids)
            if {x["paramedical"] for x in v["voeux"]} != {para} or (v["ifsi"] is not None) != ifsi:
                bad.append((m, {x["paramedical"] for x in v["voeux"]}, v["ifsi"]))
        idf = w.execute("""SELECT cod_aff_form FROM core.carto_nouvelle WHERE nom_long ILIKE 'Licence Portail Sant%' AND apprentissage IS NOT TRUE
            AND (departement LIKE 'Paris%' OR departement IN ('Seine-et-Marne', 'Yvelines', 'Essonne', 'Hauts-de-Seine', 'Seine-Saint-Denis', 'Val-de-Marne', 'Val-d''Oise'))
            AND carto_session = (SELECT max(carto_session) FROM core.carto_nouvelle)""").fetchall()
        one = {(g or {}).get("nom") for g in map(mu.of_codes(w, [x for (x,) in idf]).get, [x for (x,) in idf])}
        if idf and (len(idf) < 40 or one != {"Licence Portail Santé en Île-de-France"}):
            bad.append(("LPS of Île-de-France", len(idf), one))
        by: dict = {}
        for cod, fili, form, fil in rows:
            want = fili in ("BTS", "BUT", "CPGE", "EFTS") or form in ("DN MADE", "DCG", "Diplôme National d'Art")
            if (cod in fam) != want:
                bad.append(("SIES family", cod, fili, form))
            elif want:
                by.setdefault((form, "ECG" if fil.startswith("ECG") else fil), set()).add(fam[cod]["nom"])
        bad += [("one speciality, several groups", k, sorted(v)) for k, v in by.items() if len(v) > 1]
        if rows and len(fam) < 7000:
            bad.append(f"only {len(fam)} formations in a family")
        detail += f"; {len(fam)} of {len(rows)} real formations in {len({g['nom'] for g in fam.values()})} vœux"
    return not bad, f"{detail}; {bad[:4]}"


# ------------------------------------------------------------------ VM11 sub-wishes
def grp(nom, sv, etab=None):
    return {"nom": nom, "formation": nom, "session": 2027, "n_formations": None, "regle": True, "limite": True, "sous_voeu": sv, "etab": etab or sv}


def limited_lists(n=300):
    rnd = random.Random(20261227)
    fiche = {"nom": "Regroupement IFSI A", "formation": "D.E Infirmier", "session": 2027, "n_formations": 5}
    out = []
    for _ in range(n):
        L, dense = [], rnd.random() < 0.5                   # half the lists are full of BTS: they pass the limits
        for i in range(rnd.randint(0, 30)):
            k = rnd.randint(0, 25 if dense else 5)
            g = None if k == 0 else fiche if k == 1 else grp("CPGE - ECG", f"CPGE - ECG L{rnd.randint(1, 4)}") if k == 2 else grp(rnd.choice(["BTS - A", "BTS - B"]), str(i))
            L.append({"cod_aff_form": str(i), "voeu_multiple": g})
        out.append(L)
    return out


PAGE = ("esc", "fmt", "VOEUX_PARCOURSUP_MAX", "SOUS_VOEUX", "SOUS_VOEUX_LIEN", "vmKey", "vxCompte", "vxSous", "vxSousTxt", "vxParamedical", "vxParamedicalTxt", "vxLimitesFill", "vxLimites", "vmNote")


@check("VM11 sub-wishes: sous_voeux and vxSous = an independent count; vxLimites speaks only past 10 vœux, 10 per vœu, 20 in all")
def vm11(c: Ctx):
    mu, lists = c.mod("multiples"), limited_lists()

    def want(L):
        pairs = {(v["voeu_multiple"]["nom"], v["voeu_multiple"]["sous_voeu"]) for v in L if (v["voeu_multiple"] or {}).get("limite")}
        return {n: sum(1 for m, _ in pairs if m == n) for n in {m for m, _ in pairs}}
    bad = [i for i, L in enumerate(lists) if mu.sous_voeux(L) != want(L)]
    over = 0
    r = node("\n".join(top(c.js, n) for n in PAGE) + """
const P = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(P.map((L) => [Object.fromEntries(vxSous(L).map((x) => x.slice(0, 2))), vxLimites(L)])));""", lists)
    for i, (L, (sous, html)) in enumerate(zip(lists, r or [])):
        w, n = want(L), rt_count(L)
        exp = [n > 10, *(w.get(k, 0) > 10 for k in ("BTS - A", "BTS - B")), sum(w.values()) > 20]
        said = [f"compte {n} vœux" in html, *(f"{k}&nbsp;»" in html for k in ("BTS - A", "BTS - B")), f"compte {sum(w.values())} sous-vœux en" in html]
        over += any(exp)
        if sous != w or said != exp or bool(html) != any(exp):
            bad.append(f"js {i}: {said} != {exp}")
    if r is not None and not 20 < over < 280:
        bad.append(f"the lists do not test both sides: {over}")
    return not bad, f"{len(lists)} lists, {over} past a limit; {bad[:4]}"


# ------------------------------------------------------------------ VM12 page
@check("VM12 page: the note, the card and the limits of the seven families, escaped, never « Fait » past a limit, plain French")
def vm12(c: Ctx):
    host = "BTS - " + HOSTILE
    v = lambda cod, g=None: {"cod_aff_form": cod, "connu": True, "dans_carte": True, "concours": None, "apprentissage": False, "voeu_multiple": g}  # noqa: E731
    mk = lambda vs: {"session": 2025, "carte_session": 2027, "voeux": vs}  # noqa: E731
    noms = {str(i): f"Lycée {i}" for i in range(40)}
    lps = {"nom": "Licence Portail Santé en Île-de-France", "formation": "LPS", "session": 2027, "n_formations": None, "regle": True, "limite": False}
    opts = {"noms": noms, "securite": "ok", "today": "2027-02-01"}
    cases = [mk([v("1", grp(host, "1")), v("2", grp(host, "2")), v("3", grp("CPGE - ECG", "L")), v("4", grp("CPGE - ECG", "L")), v("5")]),
             mk([v(str(i), grp("BTS - A", str(i))) for i in range(11)]),
             mk([v(str(i), grp(f"BTS - {i % 3}", str(i))) for i in range(21)]),
             mk([v("1", grp("BTS - A", "1"))]), mk([v("1"), v("2")]),
             mk([v(str(i), grp(f"BTS - {i % 2}", str(i))) for i in range(20)]),                          # exactly 10, 10 and 20: no alarm
             mk([v(str(i), grp("DNA", str(i), "X" if i < 3 else None)) for i in range(11)]),             # one school, three formations
             mk([dict(v(str(i)), paramedical="orthophonie") for i in range(6)]), mk([dict(v(str(i)), paramedical="orthophonie") for i in range(5)]),
             mk([v(str(i), lps) for i in range(11)]), mk([v(str(i)) for i in range(11)]), mk([dict(v("1"), paramedical="soins infirmiers")])]
    r = card_renders(c.js, [[[x["cod_aff_form"] for x in f["voeux"]], f, opts] for f in cases])
    lim = node("\n".join(top(c.js, n) for n in PAGE) + """
const P = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify([vxLimites(P.L), vmNote(P.g), vmNote(P.lps), ...P.more.map(vxLimites), FILL]));""".replace("process.stdout", """const box = { innerHTML: "x" };
const $view = { querySelector: (s) => (s === "[data-vx-limites]" ? box : null) };
vxLimitesFill(P.L); const f1 = box.innerHTML; vxLimitesFill([]); const FILL = f1 === vxLimites(P.L) && f1 !== "" && box.innerHTML === "" ? "ok" : "fill";
process.stdout""", 1), {"L": [v(str(i), grp(host, str(i))) for i in range(12)], "g": grp(host, "1"), "lps": lps, "more": [x["voeux"] for x in cases[5:]]})
    if r is None or lim is None:
        return True, "node not installed"
    txt = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h).replace("&nbsp;", " ")).replace("\xa0", " ").strip()  # noqa: E731
    lines = [[txt(x) for x in re.findall(r"<li[^>]*>(.*?)</li>", h, re.S)] for h in r]
    pick = lambda i, w: next((x for x in lines[i] if w in x), "")  # noqa: E731
    bad = []
    if any("<img" in h for h in (*r, *lim)):
        bad.append("a speciality unescaped")
    if "5 formations, soit 3 vœux" not in txt(r[0]) or "un seul vœu et 2 sous-vœux." not in pick(0, "Lycée 1") or "et 1 sous-vœu. Les options d'un même lycée ne comptent qu'une fois." not in pick(0, "Lycée 3"):
        bad.append(("count", lines[0][:3]))
    if not pick(0, "compte 3 sous-vœux").startswith("Fait"):
        bad.append("within the limits")
    if not pick(1, "un seul vœu").startswith("À vérifier") or "Parcoursup en accepte 10 par vœu." not in pick(1, "un seul vœu") or not pick(1, "compte 11 sous-vœux").startswith("À vérifier"):
        bad.append("11 sub-wishes of one vœu")
    if not pick(2, "compte 21 sous-vœux").startswith("À vérifier") or not all(pick(2, f"BTS - {k}").startswith("À savoir") for k in range(3)):
        bad.append("21 sub-wishes in all")
    if pick(3, "un seul vœu") or pick(3, "sous-vœu en") or pick(4, "sous-vœu en") or pick(11, "sous-vœu en"):
        bad.append("a formation alone, or a list without the seven families")
    if any(x.startswith("À vérifier") for x in lines[5] if "vœu" in x) or not pick(5, "compte 20 sous-vœux").startswith("Fait") or lim[3]:
        bad.append(("exactly at the limits", lines[5][:4], lim[3]))
    if "jusqu'à 11 sous-vœux" not in pick(6, "« DNA »") or "jusqu'à 11 sous-vœux" not in txt(lim[4]) or "jusqu'à" in " ".join(lines[1]).replace("jusqu'à 10 vœux", ""):
        bad.append(("one school twice", lines[6][:3]))
    if not pick(7, "Filière orthophonie : 6 vœux").startswith("À vérifier") or "accepte 5 par filière" not in txt(lim[5]) or pick(8, "Filière") or lim[6]:
        bad.append(("paramedical", lines[7][:3], lim[5:7]))
    if "11 formations, soit 1 vœu" not in txt(r[9]) or lim[7] or not pick(9, "Licence Portail Santé en Île-de-France").startswith("À savoir") or "sans limite" not in txt(lim[2]):
        bad.append(("LPS", lines[9][:3]))
    if not pick(10, "Votre liste compte 11 vœux").startswith("À vérifier") or "11 vœux : Parcoursup en accepte 10" not in txt(lim[8]):
        bad.append(("11 vœux", lines[10][:2]))
    if any("Le compteur de votre dossier Parcoursup fait foi." not in pick(i, "sous-vœux en") for i in (0, 1, 2)):
        bad.append("the official counter prevails")
    pays = "si vous n'avez pas la nationalité d'un pays de l'Union européenne, de l'Espace économique européen, de la Suisse, de Monaco ou d'Andorre."
    if any(bool(pick(i, pays)) != yes for i, yes in ((0, True), (3, True), (4, False), (7, False), (11, True))):
        bad.append("nationality")
    if [x.startswith("À vérifier Filière") for x in lines[7][:2]] != [False, True]:
        bad.append(("the paramedical limit comes second", lines[7][:3]))
    if lim[-1] != "ok":
        bad.append("vxLimitesFill")
    note = txt(lim[1])
    if "hors apprentissage" not in note or "un seul vœu" not in note or "10 établissements au plus" not in note or "parcoursup.gouv.fr" not in lim[1]:
        bad.append(("note", note))
    for h in [note, *map(txt, (lim[0], lim[2], *lim[3:-1])), *(x for i in range(len(lines)) for x in lines[i] if "vœu" in x)]:
        if BAN.search(h) or TU.search(h) or any(len(re.sub(r"«[^»]*»|\([^)]*\)", "x", p).split()) > 30 for p in re.split(r"(?<=[.!?]) ", h)):
            bad.append(("wording", h[:90]))
    if c.js.count("\n  vxLimitesFill(d.voeux);\n") != 2 or "<div data-vx-limites>" not in c.js:
        bad.append("the two lists do not refresh the limits once read")
    return not bad, f"{len(r)} cards; {bad[:4]}"


MUTANTS = [
    ("fiche_parse", "department end not checked", "    if len(parts) != 2 or _DEP_END.search(parts[0]):", "    if len(parts) != 2:", "VM1"),
    ("fiche_parse", "unmasked name", '    return {"nom": mask(parts[0]), "formation": mask(parts[1])}', '    return {"nom": parts[0], "formation": mask(parts[1])}', "VM1"),
    ("fiche_parse", "parse does not carry it", '    out["voeu_multiple"] = voeu_multiple(page)', '    out["voeu_multiple"] = None', "VM1"),
    ("fiche_parse", "Corsica as a group", "(?:\\d{2,3}|2[AB])", "(?:\\d{2,3})", "VM1"),
    ("multiples", "an establishment line as a group", "AND NOT regexp_matches(voeu_multiple, '{DEP_END}')", "", "VM2"),
    ("multiples", "a lone name is a group", "MIN_FORMATIONS = 2", "MIN_FORMATIONS = 1", "VM2"),
    ("multiples", "formation line ignored", "PARTITION BY session, nom, formation", "PARTITION BY session, nom", "VM2"),
    ("multiples", "campaign ignored", "PARTITION BY session, nom, formation", "PARTITION BY nom, formation", "VM2"),
    ("multiples", "count by name only", '        key = (g["session"], g["nom"], g["formation"]) if g else None', '        key = g["nom"] if g else None', "VM3"),
    ("multiples", "every formation counted", "        if key is None or key not in seen:", "        if True:", "VM3"),
    ("js", "twin by name only", 'const vmKey = (g) => (g && typeof g.nom === "string" && typeof g.formation === "string" ? `${g.session}|${g.nom}|${g.formation}` : null);',
     'const vmKey = (g) => (g && typeof g.nom === "string" && typeof g.formation === "string" ? g.nom : null);', "VM3"),
    ("js", "count of formations shown as vœux", '  const compte = vxCompteTxt(n, nVx);', '  const compte = vxCompteTxt(n, n);', "VM4"),   # audit PR 8: ONE wording
    ("js", "group name unescaped", "sous-vœux du même vœu multiple «&nbsp;${esc(x.g.nom)}&nbsp;»", "sous-vœux du même vœu multiple «&nbsp;${x.g.nom}&nbsp;»", "VM4"),
    ("js", "concours hedge repeated", ' && v.concours && vmKey(v.voeu_multiple) === null);', " && v.concours);", "VM4"),
    ("js", "group line dropped", "  for (const x of vms) {\n    if (x.g.regle", "  for (const x of []) {\n    if (x.g.regle", "VM4"),
    ("js", "note unescaped", "vœu multiple «&nbsp;${esc(g.nom)}&nbsp;» (${fmt(g.n_formations)} formation",
     "vœu multiple «&nbsp;${g.nom}&nbsp;» (${fmt(g.n_formations)} formation", "VM5"),
    ("js", "note not on the page", "</div>${vmNote(d.voeu_multiple)}\n  </div>", "</div>\n  </div>", "VM5"),
    ("liste", "groups not sent", '"voeu_multiple": groupes.get(cod), "paramedical"', '"voeu_multiple": None, "paramedical"', "VM5"),
    ("multiples", "another limit", "SOUS_PAR_VOEU, SOUS_TOTAL = 10, 20", "SOUS_PAR_VOEU, SOUS_TOTAL = 10, 30", "VM9"),
    ("js", "another limit on the page", "const SOUS_VOEUX = { parVoeu: 10, total: 20,", "const SOUS_VOEUX = { parVoeu: 12, total: 20,", "VM9"),
    ("multiples", "a BUT read on its first parcours", '.split(mention or "")[-1]', '.split(mention or "")[0]', "VM10"),
    ("multiples", "ECG options apart", '    return ECG if s.startswith(ECG + " - ") else s', "    return s", "VM10"),
    ("multiples", "ECG options = several sous-vœux", 'f"{ECG} {uai}" if nom == ECG and uai else c,', "c,", "VM10"),
    ("multiples", "apprenticeship grouped", " AND apprentissage IS NOT TRUE", "", "VM10"),
    ("multiples", "every map read", "              AND carto_session = (SELECT max(carto_session) FROM core.carto_nouvelle)", "", "VM10"),
    ("multiples", "the fiche's name before the rule", "for c, n, f, s, k in rows}, **par_regle}", "for c, n, f, s, k in rows} | {}} if rows else par_regle", "VM10"),
    ("multiples", "social work forgotten", "D\\.E (?:Assistant de Service Social|", "D\\.F (?:Assistant de Service Social|", "VM10"),
    ("multiples", "sub-wishes counted by formation", 'set()).add(g["sous_voeu"])', 'set()).add(v["cod_aff_form"])', "VM11"),
    ("multiples", "unlimited groups counted", '        if g and g.get("limite"):', "        if g:", "VM11"),
    ("js", "twin counts formations", "seen.get(g.nom)[0].add(g.sous_voeu);", "seen.get(g.nom)[0].add(v.cod_aff_form);", "VM11"),
    ("js", "limit reached is past it", "if (k > SOUS_VOEUX.parVoeu) out.push", "if (k >= SOUS_VOEUX.parVoeu) out.push", "VM11"),
    ("js", "total never checked", "  if (total > SOUS_VOEUX.total) out.push", "  if (false) out.push", "VM11"),
    ("js", "« Fait » past a limit", "li(nSous > SOUS_VOEUX.total || sous.some((x) => x[1] > SOUS_VOEUX.parVoeu) ? look : ok,", "li(ok,", "VM12"),
    ("js", "speciality unescaped in the limits", "out.push(`«&nbsp;${esc(nom)}&nbsp;»", "out.push(`«&nbsp;${nom}&nbsp;»", "VM12"),
    ("js", "speciality unescaped in the card", "`«&nbsp;${esc(x.g.nom)}&nbsp;»&nbsp;: un seul vœu et", "`«&nbsp;${x.g.nom}&nbsp;»&nbsp;: un seul vœu et", "VM12"),
    ("js", "speciality unescaped in the note", "les formations «&nbsp;${esc(g.nom)}&nbsp;» (hors", "les formations «&nbsp;${g.nom}&nbsp;» (hors", "VM12"),
    ("multiples", "LPS everywhere one vœu", "elif mention == LPS and dep in IDF:", "elif mention == LPS:", "VM10"),
    ("multiples", "LPS one by one", "elif mention == LPS and dep in IDF:", "elif False:", "VM10"),
    ("multiples", "a paramedical filière forgotten", '"D.E Psychomotricien": "psychomotricité",', "", "VM10"),
    ("multiples", "BTSM lost", 'FAMILLES = re.compile(r"(?:BTS[AM]?|', 'FAMILLES = re.compile(r"(?:BTSA?|', "VM10"),
    ("multiples", "another paramedical limit", "PARAMEDICAL_MAX = 5", "PARAMEDICAL_MAX = 6", "VM9"),
    ("liste", "paramedical filière not sent", '"paramedical": para.get(cod)}', '"paramedical": None}', "VM5"),
    ("api", "paramedical filière not sent to the page", '"paramedical": para.get(v["cod_aff_form"]),', '"paramedical": None,', "VM5"),
    ("js", "nationality only for the seven families", 'if (nSous || f.voeux.some((v) => v.paramedical === "soins infirmiers"))', "if (nSous)", "VM12"),
    ("js", "the total said when it cannot matter", "if (sous.some((x) => x[1] > 1)) items.push(", "if (nSous) items.push(", "VM12"),
    ("js", "nationality unsaid", " de la Suisse, de Monaco ou d'Andorre.", "", "VM12"),
    ("js", "the limits never written", "  if (el) el.innerHTML = vxLimites(voeux);", "", "VM12"),
    ("js", "20 in all is an alarm", "li(nSous > SOUS_VOEUX.total ||", "li(nSous >= SOUS_VOEUX.total ||", "VM12"),
    ("js", "10 in one vœu is an alarm", "trop = k > SOUS_VOEUX.parVoeu;", "trop = k >= SOUS_VOEUX.parVoeu;", "VM12"),
    ("js", "10 in one vœu is an alarm in the total", "sous.some((x) => x[1] > SOUS_VOEUX.parVoeu)", "sous.some((x) => x[1] >= SOUS_VOEUX.parVoeu)", "VM12"),
    ("js", "the official counter unsaid", " Le compteur de votre dossier Parcoursup fait foi.", "", "VM12"),
    ("js", "5 paramedical vœux is an alarm", "n > SOUS_VOEUX.paramedical)", "n >= SOUS_VOEUX.paramedical)", "VM12"),
    ("js", "« jusqu'à » never said", '`${e < k ? "jusqu\'à " : ""}', '`${""}', "VM12"),
    ("js", "11 vœux only « À savoir »", "li(max === null ? info : nSco <= max ? ok : look,", "li(max !== null && nSco <= max ? ok : info,", "VM12"),
    ("attente", "waiting without limit", "    if attente > WAIT_DAYS:", "    if False:", "VM13"),
    ("attente", "a future reading hidden by an honest one", "    vieux, neuf = min(jours), max(jours)", "    vieux = neuf = min(jours)", "VM13"),
    ("attente", "the wait counted from the newest reading", "    vieux, neuf = min(jours), max(jours)", "    vieux = neuf = max(jours)", "VM13"),
    ("attente", "a build that missed a fiche tolerated", "    if vieux < _seuil(built_at).date().isoformat():", "    if False:", "VM13"),
    ("attente", "a fiche not read again tolerated", "        if c in relu and ancien != (c, s, nom, f):", "        if ancien != (c, s, nom, f):", "VM13"),
    ("attente", "today's names kept", "            out.append(ancien)", "            out.append((c, s, nom, f))", "VM13"),
    ("build", "groups never built", "        multiples.build(con)  ", "        pass  ", "VM7"),
]


@check("VM8 mutation test: every seeded reader, group, count, card and page bug is caught")
def vm8(c: Ctx):
    base = [fn.check_name.split()[0] for fn in CHECKS if not fn.check_name.startswith("VM8 ") and not fn(c)[0]]
    if base:
        return False, f"the unmutated code fails {base}: mutants not counted"
    missed, caught = [], 0
    for kind, name, old, new, target in MUTANTS:
        m = copy.copy(c)
        src = c.js if kind == "js" else c.src[kind]
        if src.count(old) != 1:
            missed.append(f"{name} (anchor found {src.count(old)} times)")
            continue
        if kind == "js":
            m.js = src.replace(old, new, 1)
        else:
            m.src = dict(c.src, **{kind: src.replace(old, new, 1)})
        fn = next(f for f in CHECKS if f.check_name.startswith(target + " "))
        try:
            ok = fn(m)[0]
        except Exception:  # noqa: BLE001  a crash is a catch
            ok = False
        caught += not ok
        if ok:
            missed.append(name)
    return not missed, f"{caught}/{len(MUTANTS)} caught; missed {missed}"


def run(db: Path, real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db, real)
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
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(Path(a.db), a.real, set(a.checks.split(",")) - {""} or None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + "\n       " + str(r["detail"])[:1500])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
