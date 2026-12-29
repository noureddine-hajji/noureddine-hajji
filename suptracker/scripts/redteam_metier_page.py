"""Red team of PR M1 (owner, 2026-12-01): the job pages say the same thing everywhere.

    python scripts/redteam_metier_page.py [--db data/suptracker.duckdb] [--real]

  MP1 every internal link of the page code and of the server pages opens a page the router knows (two links went to
      `#/metier/…`, which the router does not have: they landed on the home)
  MP2 the title is the sheet's own masculine and feminine forms (re-read from the Onisep XML): « Infirmier / Infirmière »,
      words both forms end with written once, one form when they are the same word, never the slashed « infirmier/ère »
  MP3 « formations pour commencer » = the DISTINCT formations of the job's routes, re-derived by SQL from the stored entry
      keys, for every job: the catalogue (search list), the job page (L'essentiel) and its status agree
  MP4 merged routes: no two routes left with the same formations and the same steps, every stored entry kept, a merged label
      rebuilds each original label (diploma + parcours / option + variant), routes by places, open = the 80 % prefix of the
      SERVED routes (a formation never counted twice); crafted BUT parcours + an unrelated route + same codes other steps
  MP5 a school's diploma reached by a family rule is printed under its generic name with the school « par exemple »; any
      other step is printed as stored (crafted: « ingénieur du son » kept, « diplôme d'ingénieur de l'École X » generic)
  MP6 page (Node): variants and examples escaped, the start count worded per status on the list and in L'essentiel, the
      title escaped, the minimum level no longer repeated under the title
  MP7 mutation test
"""
from __future__ import annotations

import argparse
import json
import random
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
from suptracker import parcours as PA  # noqa: E402
import nodefile  # noqa: E402
import carte_ref  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
CHECKS = []
HOSTILE = "<img src=x onerror=alert(1)>"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def rfold(s):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()))


def rxml(path):
    with zipfile.ZipFile(path) as z:
        return ET.fromstring(z.read([n for n in z.namelist() if n.endswith(".xml")][0]))


LPS = "carte:LPS"
LPE = "carte:LPE"      # audit 10, PR 3: the teaching licence of the newest map, first for a job whose own access text names it


class Ctx:
    def __init__(self, db: Path, real: bool, sources: dict | None = None, js: str | None = None):
        self.db, self.real = db, real
        self.sources = ON.find_sources() if sources is None else sources
        self.con = duckdb.connect(str(db), read_only=True)
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.latest = self.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        self.forms = {}
        for m in rxml(self.sources["metiers"]):
            self.forms[m.findtext("identifiant")] = ((m.findtext("nom_metier") or "").strip(), (m.findtext("libelle_masculin") or "").strip(),
                                                     (m.findtext("libelle_feminin") or "").strip())
        self.stored = {mid: (st, json.loads(d)) for mid, st, d in self.con.execute("SELECT met_id, statut, data FROM core.parcours_metier").fetchall()}
        self._codes = {}
        ids = sorted(self.stored)
        rng = random.Random(41)
        busy = [m for m in ids if len(self.stored[m][1]["routes"]) > 1]
        self.sample = sorted(set(rng.sample(busy, min(len(busy), 120)) + rng.sample(ids, min(len(ids), 40)))) if real else ids
        for must in ("MET.12", "MET.38", "MET.33"):                    # développeur, infirmier, avocat: the pages the owner saw
            if real and must in self.stored and must not in self.sample:
                self.sample.append(must)

    def codes(self, key: str) -> frozenset:
        """An entry's formations, by this red team's own SQL on the stored key (onisep:<sheet> | ps:<fili>[:<fil>[:<form>]])."""
        if key not in self._codes:
            if key == LPS:                                 # owner, 2026-12-22: the 2027 map's Licence Portail Santé, own SQL
                rows = self.con.execute("""SELECT DISTINCT cod_aff_form FROM core.carto_nouvelle
                    WHERE apprentissage IS NOT TRUE AND nom_long ILIKE 'licence portail santé%'""").fetchall()
            elif key == LPE:
                rows = [(x,) for x in self.lpe()]
            elif key.startswith("onisep:"):
                rows = self.con.execute("""SELECT DISTINCT l.cod_aff_form FROM core.onisep_link l JOIN core.formation_year y
                    ON y.cod_aff_form = l.cod_aff_form AND y.session = l.session WHERE l.session = ? AND l.for_id = ?""",
                                        [self.latest, key[len("onisep:"):]]).fetchall()
            else:
                parts = key.split(":", 3)
                cols = ["fili", "coalesce(fil_lib_voe_acc, '')", "coalesce(form_lib_voe_acc, '')"][: len(parts) - 1]
                rows = self.con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND "
                                        + " AND ".join(f"{c} = ?" for c in cols), [self.latest, *parts[1:]]).fetchall()
            autres = carte_ref.seconds(self.con)           # owner, 2026-12-25: another number of a formation is not one more
            self._codes[key] = frozenset(c for (c,) in rows if c not in autres)
        return self._codes[key]

    def lpe(self) -> frozenset:
        """The newest map's initial « licence professorat des écoles », own reading of its names."""
        if not carte_ref._newest(self.con):
            return frozenset()
        autres = carte_ref.seconds(self.con)
        return frozenset(c for c, n in self.con.execute("SELECT cod_aff_form, nom_long FROM core.carto_nouvelle WHERE apprentissage IS NOT TRUE").fetchall()
                         if c not in autres and "licence professorat des ecoles" in rfold(n) and rfold(n).startswith("licence "))

    def attendues(self, d: dict) -> list[str]:
        """The entries the page must serve for a job's stored routes."""
        acces = rfold(d.get("acces") or "")
        lpe = any(f"{li} {de}professorat des ecoles" in acces for li in ("licence", "licences") for de in ("", "de ")) and bool(self.lpe())
        return ([LPE] if lpe else []) + [self.servi(r["entree"]) for r in d["routes"]]

    def servi(self, key: str) -> str:
        """The entry the page serves for a stored one: PASS and L.AS become the LPS once the 2027 map leads the lists."""
        if key in ("ps:PASS", "ps:Licence_Las") and carte_ref._newest(self.con) and self.codes(LPS):
            return LPS
        return key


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
                if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.rstrip().endswith(";"):
                    break
            out.append(part)
        else:
            out.append(js[m.start(): js.find("\n}", m.start()) + 2])
    return "\n".join(out)


def node(prog: str, data):
    n = shutil.which("node")
    if not n:
        return None
    r = nodefile.run([n, "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


# ---------------------------------------------------------------- MP1
def routes_known(js: str) -> set:
    body = js[js.index("async function routeView("):]
    body = body[: body.index("\n}\n")]
    return set(re.findall(r'a === "([a-z0-9-]+)"', body)) | {""}


def internal_links(text: str) -> list[str]:
    """The first segment of every literal internal link: href="#/x…", '#/x…', `#/x…`, "/#/x…"."""
    return [m.group(1) for m in re.finditer(r"""(?:href=["'`]|["'`(]|/)#/([a-z0-9-]*)(?=[/"'`?)$]|\$\{)""", text)]


@check("MP1 every internal link of the page code and the server pages opens a page the router knows (#/metier/ landed on the home)")
def mp1(c: Ctx):
    known = routes_known(c.js)
    bad, n = [], 0
    files = [("app.js", c.js), ("stats.js", (STATIC / "stats.js").read_text())] + \
        [(p.name, p.read_text()) for p in sorted((ROOT / "suptracker").glob("*.py"))]
    for name, text in files:
        for seg in internal_links(text):
            n += 1
            if seg not in known:
                bad.append(f"{name}: #/{seg}")
    return not bad and n > 50, f"{n} internal links, {len(known)} routes; unknown: {sorted(set(bad))[:6]}"


# ---------------------------------------------------------------- MP2
def title_ok(t: str, nom: str, m: str, f: str) -> bool:
    """This red team's own reading of the title: one form when both are the same word (or only one is printed), the form
    already written as both when only one of them carries « / », else masculine / feminine with the LONGEST shared word
    tail written once (never the whole form: a head is never empty). A synonym in brackets that has two forms is read apart from
    the name before it: « Webmestre (administrateur / administratrice de site) », each bracket opened and closed once."""
    cap = lambda x: x[:1].upper() + x[1:]
    if m and f and m != f and all(x.endswith(")") and x.count("(") == 1 for x in (m, f)):
        (ma, mb), (fa, fb) = (x[:-1].split(" (") for x in (m, f))
        if mb != fb and " / " not in mb + fb:
            tete, _, reste = t.partition(" (")
            return t.count("(") == t.count(")") == 1 and title_ok(tete, "", ma, fa) and reste.startswith(mb.split()[0]) and f" / {fb.split()[0]}" in reste \
                and title_ok(" / ".join(map(cap, reste[:-1].split(" / "))), "", mb, fb)
    if not m and not f:
        return t == cap(nom)
    if not m or not f or rfold(m) == rfold(f):
        return t == cap(m or f)
    if (" / " in m) != (" / " in f):
        return t == cap(m if " / " in m else f)
    mw, fw = m.split(), f.split()
    k = max([j for j in range(min(len(mw), len(fw))) if mw[len(mw) - j:] == fw[len(fw) - j:]], default=0)
    tail = (" " + " ".join(mw[len(mw) - k:])) if k else ""
    return t == f"{cap(' '.join(mw[:len(mw) - k]))} / {cap(' '.join(fw[:len(fw) - k]))}{tail}"


@check("MP2 the title is the sheet's masculine / feminine forms (XML re-read), shared tail written once, never « x/ère »")
def mp2(c: Ctx):
    rows = {r[0]: r for r in MT.catalogue(c.con)["rows"]}
    bad = []
    crafted = [("développeur/euse informatique", "développeur informatique", "développeuse informatique"),
               ("contrôleur/euse aérien/ne", "contrôleur aérien", "contrôleuse aérienne"),
               ("x", "collaborateur de cabinet d'expertise comptable", "collaboratrice de cabinet d'expertise comptable"),
               ("x", "ingénieur d'exploitation", "ingénieur / ingénieure d'exploitation"),
               ("webmestre", "webmestre (administrateur de site)", "webmestre (administratrice de site)"),
               ("x", "vendeur (conseiller)", "vendeuse (conseillère)"), ("comptable", "comptable", "comptable"), ("nom/e " + HOSTILE, "", ""), ("x", "expert", "experte")]
    for nom, m, f in crafted:                                  # every rule, whatever the fixture holds
        if not title_ok(MT.titre(nom, m, f), nom, m, f):
            bad.append(f"crafted {m!r} / {f!r}: {MT.titre(nom, m, f)!r}")
    for mid, (nom, m, f) in c.forms.items():
        t = rows.get(mid, [None] * 7)[6]
        slashed = [w for w in t.replace(" / ", " ").split() if "/" in w] if t else []
        if not t or not title_ok(t, nom, m, f) or (m and f and any(w not in (m + " " + f).split() for w in slashed)):
            bad.append(f"{mid}: {t!r} for {m!r} / {f!r}")
    for mid in c.sample[:30]:
        d = MT.detail(c.con, mid)
        if d and d["titre"] != rows[mid][6]:
            bad.append(f"{mid}: page title {d['titre']!r} differs from the list's")
    return not bad, f"{len(c.forms)} titles; {bad[:4]}"


# ---------------------------------------------------------------- MP3
@check("MP3 « formations pour commencer » = distinct formations of the routes (own SQL), same on the list, the page and its status")
def mp3(c: Ctx):
    cat = {r[0]: r for r in MT.catalogue(c.con)["rows"]}
    bad = []
    for mid, (st, d) in c.stored.items():
        lpe = c.lpe() if "licence professorat des ecoles" in rfold(d.get("acces") or "") else frozenset()      # audit 10, PR 3
        want = len(lpe.union(*[c.codes(c.servi(r["entree"])) for r in d["routes"]]))
        st = "postbac" if lpe else st
        row = cat.get(mid)
        if row is None or row[7] != st or row[8] != want:
            bad.append(f"{mid}: list {row and row[7:9]} vs {st} {want}")
    for mid in c.sample[:60]:
        p = PA.for_metier(c.con, mid)
        if p["n_depart"] != cat[mid][8]:
            bad.append(f"{mid}: page {p['n_depart']} vs list {cat[mid][8]}")
    both = [m for m in cat if cat[m][4] == 0 and cat[m][8] > 0]
    return not bad, f"{len(c.stored)} jobs re-derived; {len(both)} had no direct formation but a start; {bad[:4]}"


# ---------------------------------------------------------------- MP4
def merged_labels_ok(info: dict, originals: list[str]) -> bool:
    lab, var, mot = info["libelle"], info.get("variantes") or [], info.get("mot")
    if mot:
        return sorted(f"{lab} {mot} {v}" for v in var) == sorted(set(originals))
    return sorted([lab] + list(var)) == sorted(set(originals))


def served_ok(c: Ctx, mid: str, p: dict) -> list[str]:
    st, d = c.stored[mid]
    bad = []
    stored_keys = c.attendues(d)
    label = dict(c.con.execute("SELECT entree, libelle FROM core.parcours_entree").fetchall()) if not hasattr(c, "_lab") else c._lab
    c._lab = label = {**label, LPS: "Licence Portail Santé (LPS)", LPE: "Licence Professorat des Écoles (LPE)"}
    served_keys, seen = [], set()
    for r in p["routes"]:
        keys = r.get("entrees") or [r["entree"]]
        served_keys += keys
        if r["entree"] not in keys:
            bad.append(f"{mid}: merged route's entry missing from its list")
        codes = {c.codes(k) for k in keys}
        if len(codes) != 1:
            bad.append(f"{mid}: merged entries with different formations {keys}")
        sig = (next(iter(codes)), tuple(rfold(x["libelle"]) for x in r["etapes"]))
        if sig in seen:
            bad.append(f"{mid}: two routes with the same formations and steps")
        seen.add(sig)
        if len(keys) > 1 and not merged_labels_ok(r["entree_info"], [label[k] for k in keys]):
            bad.append(f"{mid}: merged label {r['entree_info']['libelle']!r} {r['entree_info'].get('variantes')}")
        if r["entree_info"]["n_formations"] != len(next(iter(codes))):
            bad.append(f"{mid}: count {r['entree_info']['n_formations']} vs {len(next(iter(codes)))}")
    if sorted(served_keys) != sorted(stored_keys):
        bad.append(f"{mid}: entries lost or added")
    # the newest map's routes come first, open, with no places (none published); the 80 % rule reads the others
    lps = [r for r in p["routes"] if r["entree"] in (LPS, LPE)]
    if p["routes"][:len(lps)] != lps or any(not r["principale"] or r["entree_info"]["places"] is not None or r["formations"] for r in lps):
        bad.append(f"{mid}: LPS route not first, open and without a figure")
    comptees = p["routes"][len(lps):]
    pl = [r["entree_info"]["places"] or 0 for r in comptees]
    if pl != sorted(pl, reverse=True):
        bad.append(f"{mid}: not by places")
    tot, cum, want = sum(pl), 0, []
    for x in pl:
        want.append(tot == 0 or cum < 0.8 * tot)
        cum += x
    if [r["principale"] for r in comptees] != want:
        bad.append(f"{mid}: open routes are not the 80 % prefix of the served routes")
    return bad


def crafted_merge() -> list[str]:
    e = lambda lab, n, places: {"libelle": lab, "kind": "diplome", "fili": None, "n_formations": n, "places": places, "recherche": ""}
    rs = [{"entree": "onisep:A", "etapes": [], "comment": "direct", "regle": None, "entree_info": e("BUT x parcours a", 2, 50)},
          {"entree": "onisep:B", "etapes": [], "comment": "direct", "regle": None, "entree_info": e("BUT x parcours b " + HOSTILE, 2, 50)},
          {"entree": "onisep:C", "etapes": [], "comment": "direct", "regle": None, "entree_info": e("BUT x parcours c", 2, 50)},
          {"entree": "ps:L", "etapes": [], "comment": "regle", "regle": None, "entree_info": e("Licence y", 3, 30)},
          {"entree": "onisep:D", "etapes": [{"id": "F", "libelle": "master z", "niveau": "bac + 5"}], "comment": "graphe", "regle": None,
           "entree_info": e("BUT x parcours a", 2, 50)},
          {"entree": "ps:M", "etapes": [], "comment": "regle", "regle": None, "entree_info": e("Licence w", 1, 400)}]
    codes = {"onisep:A": frozenset({"1", "2"}), "onisep:B": frozenset({"1", "2"}), "onisep:C": frozenset({"1", "2"}),
             "ps:L": frozenset({"3", "4", "5"}), "onisep:D": frozenset({"1", "2"}), "ps:M": frozenset({"9"})}
    out = PA.merge_routes([dict(r) for r in rs], codes)
    bad = []
    labs = [r["entree_info"]["libelle"] for r in out]
    if len(out) != 4 or "BUT x" not in labs:
        bad.append(f"crafted: {labs}")
    but = next((r for r in out if r["entree_info"]["libelle"] == "BUT x"), None)
    if not but or but["entree_info"]["mot"] != "parcours" or sorted(but["entree_info"]["variantes"]) != ["a", "b " + HOSTILE, "c"]:
        bad.append("crafted: the parcours are not the variants")
    if [r["principale"] for r in out] != [True, True, False, False]:   # 400, 50, 50, 30 of 530: 80 % reached after the second
        bad.append(f"crafted: open routes {[r['principale'] for r in out]}")
    if PA.merged_label(["BTS q option A r", "BTS q option B s"]) != ("BTS q", ["A r", "B s"], "option") or \
            PA.merged_label(["Licence a", "CPGE b"]) != ("Licence a", ["CPGE b"], None):
        bad.append("crafted: merged_label")
    return bad


@check("MP4 merged routes: one route per (formations, steps), every entry kept, labels rebuilt, 80 % prefix of the served routes")
def mp4(c: Ctx):
    bad = crafted_merge()
    merged = 0
    for mid in c.sample:
        p = PA.for_metier(c.con, mid)
        bad += served_ok(c, mid, p)
        merged += sum(1 for r in p["routes"] if r.get("entrees"))
    return not bad and (merged > 0 or not c.real), f"{len(c.sample)} jobs, {merged} merged routes; {bad[:4]}"


# ---------------------------------------------------------------- MP5
GENERIC = {  # this red team's own reading: the family, the folded label start, the name printed
    "ingenieur": ("diplome d ingenieur", "diplôme d'ingénieur"),
    "commerce": ("diplome", "diplôme d'école de commerce"),
    "iep": ("diplome de l institut d etudes politiques", "diplôme d'institut d'études politiques (IEP)"),
}


def want_steps(r: dict) -> list:
    st = [dict(x) for x in r["etapes"]]
    g = GENERIC.get(r.get("regle"))
    if g and st:
        f = rfold(st[-1]["libelle"])
        if (f == g[0] or f.startswith(g[0] + " ")) and f != rfold(g[1]):
            st[-1] = dict(st[-1], libelle=g[1], exemple=st[-1]["libelle"])
    return st


@check("MP5 a school's diploma reached by a family rule is named generically, the school « par exemple »; other steps as stored")
def mp5(c: Ctx):
    bad, n = [], 0
    for mid in c.sample:
        st, d = c.stored[mid]
        stored = {c.servi(r["entree"]): r for r in d["routes"]}
        for r in PA.for_metier(c.con, mid)["routes"]:
            if r["entree"] == LPE:                         # not a stored route: its one step is the job's first diploma
                want = [{"libelle": x["libelle"], "niveau": x.get("niveau")} for x in d["cibles"][:1]]
            else:
                want = want_steps(stored[r["entree"]])
            n += any("exemple" in x for x in want)
            if r["etapes"] != want:
                bad.append(f"{mid} {r['entree']}: {[x['libelle'] for x in r['etapes']]}")
    son = {"entree": "x", "regle": "ingenieur", "etapes": [{"id": "F", "libelle": "ingénieur du son", "niveau": None}]}
    ecole = {"entree": "y", "regle": "ingenieur", "etapes": [{"id": "G", "libelle": "diplôme d'ingénieur de l'École X", "niveau": "bac + 5"}]}
    droit = {"entree": "z", "regle": "droit", "etapes": [{"id": "H", "libelle": "diplôme de l'école de la magistrature", "niveau": None}]}
    if PA.generic_step(son)["etapes"] != son["etapes"] or PA.generic_step(droit)["etapes"] != droit["etapes"]:
        bad.append("crafted: a step that names no school's diploma changed")
    g = PA.generic_step(ecole)["etapes"][-1]
    if g["libelle"] != "diplôme d'ingénieur" or g.get("exemple") != "diplôme d'ingénieur de l'École X":
        bad.append("crafted: a school's diploma kept its own name")
    return not bad and (n > 0 or not c.real), f"{n} steps named generically; {bad[:4]}"


# ---------------------------------------------------------------- MP6
@check("MP6 page (Node): variants and examples escaped, the start count worded per status, title escaped, level not repeated")
def mp6(c: Ctx):
    js = c.js
    bad = []
    view = js[js.index("async function viewMetier("):]
    view = view[: view.index("\n}\n")]
    if "<h1>${esc(d.titre || d.nom)}</h1>" not in view:
        bad.append("the page title is not the escaped sheet title")
    if "Niveau d'études minimum (Onisep)" in view:
        bad.append("the minimum level is repeated under the title")
    if "metierDepartTile(d, tile, nForm)" not in view:
        bad.append("L'essentiel does not use the start count")
    # PR M2: the search list draws each job as a card (metierCard)
    lst = js[js.index("function metierCard("):]
    lst = lst[: lst.index("\n}\n")]
    if "esc(metierDepart(r))" not in lst or "esc(r[6] || r[1])" not in lst:
        bad.append("the search list does not print the start count or the title")
    prog = "const store = { get: (k, d) => d };\nconst voeux = { has: () => false, get: () => [], MAX: 10 };\n" + \
        defs(js, ("esc", "ACAD_LABEL", "acadLabel", "acadDe", "fmt", "PA_HOW", "PA_FIRST", "haversineKm", "villeLabel", "villeDepart",
                  "voeuButton", "paOrder", "tipTxt", "FRAIS", "FRAIS_HELP", "FRAIS_LIRE_HELP", "fraisBadge", "PAID_TXT", "PAID_HELP", "paidBadge", "paPaidLine", "paFormRow", "paRoute", "metierDepart", "metierDepartTile")) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      const tile = (tab, label, value, note) => `[${label}|${value}|${note}]`;
      process.stdout.write(JSON.stringify({
        route: paRoute(D.route, { session: 2025 }),
        list: D.rows.map(metierDepart),
        tiles: D.pages.map((d) => metierDepartTile(d, tile, 3)),
      }));"""
    route = {"entree": "onisep:A", "entrees": ["onisep:A", "onisep:B"], "comment": "regle", "regle": "ingenieur", "principale": True,
             "etapes": [{"id": "F", "libelle": "diplôme d'ingénieur", "niveau": "bac + 5", "exemple": "École " + HOSTILE}],
             "entree_info": {"libelle": "BUT " + HOSTILE, "variantes": ["a " + HOSTILE, "b"], "mot": "parcours", "n_formations": 49,
                             "places": 4396}, "formations": []}
    rows = [["MET.1", "x", None, 2, 0, [], "X", "postbac", 273], ["MET.2", "x", None, 2, 0, [], "X", "sans_postbac", 0],
            ["MET.3", "x", None, 2, 0, [], "X", "hors_parcoursup", 0], ["MET.4", "x", None, 1, 5, [], "X", "postbac", 1]]
    pages = [{"diplomes": [1], "parcours": {"statut": "postbac", "n_depart": 1340, "routes": [1, 2, 3]}},
             {"diplomes": [1], "parcours": {"statut": "sans_postbac", "n_depart": 0, "routes": []}},
             {"diplomes": [1], "parcours": {"statut": "hors_parcoursup", "n_depart": 0, "routes": []}},
             {"diplomes": [1, 2], "parcours": None}]
    out = node(prog, {"route": route, "rows": rows, "pages": pages})
    if out is None:
        return not bad, "node absent: page run skipped; " + str(bad[:4])
    h = out["route"]
    if "<img" in h or "par exemple : École &lt;img" not in h or "2 parcours : a &lt;img" not in h:
        bad.append("route: variants or example unescaped or missing")
    want_list = ["273 formations Parcoursup pour commencer", "pas d'études nécessaires après le bac",
                 "pas de voie Parcoursup trouvée (concours, école après un premier diplôme)", "1 formation Parcoursup pour commencer"]
    if out["list"] != want_list:
        bad.append(f"list wording {out['list']}")
    t = out["tiles"]
    if not t[0].startswith("[Pour commencer|1") or "3 voies" not in t[0] or "pas d'études nécessaires" not in t[1] or \
            "pas de voie Parcoursup" not in t[2] or not t[3].startswith("[Diplômes|2|3 formations Parcoursup"):
        bad.append(f"tiles {t}")
    if any(re.search(r"\b(?:tu|ton|ta|tes|toi)\b|chances? d", x) for x in out["list"] + t):
        bad.append("tutoiement or chance wording")
    return not bad, f"{bad[:4]}"


# ---------------------------------------------------------------- MP7
@check("MP7 mutation test: each seeded bug is caught")
def mp7(c: Ctx):
    missed = []
    saved_pa = {k: getattr(PA, k) for k in ("merge_routes", "generic_step", "start_counts")}
    saved_mt = {"titre": MT.titre}

    def sum_counts(con):
        out = {}
        for mid, st, data in con.execute("SELECT met_id, statut, data FROM core.parcours_metier").fetchall():
            out[mid] = (st, sum(len(c.codes(r["entree"])) for r in json.loads(data)["routes"]))
        return out

    def no_rerank(routes, codes):
        out = saved_pa["merge_routes"](routes, codes)
        for r in out:
            r["principale"] = True
        return out
    py = [
        ("routes not merged", lambda: setattr(PA, "merge_routes", lambda routes, codes: routes), (mp4,)),
        ("open routes not recomputed after the merge", lambda: setattr(PA, "merge_routes", no_rerank), (mp4,)),
        ("a school's diploma printed as is", lambda: setattr(PA, "generic_step", lambda r: r), (mp5,)),
        ("a formation counted once per route", lambda: (PA._START.clear(), setattr(PA, "start_counts", sum_counts)), (mp3,)),
        ("title = the slashed sheet name", lambda: setattr(MT, "titre", lambda nom, m, f: nom), (mp2,)),
        ("title without the shared tail", lambda: setattr(MT, "titre", lambda nom, m, f: f"{m} / {f}" if m and f and m != f else saved_mt["titre"](nom, m, f)), (mp2,)),
        ("the name written twice around a synonym in brackets", lambda: setattr(MT, "titre", lambda nom, m, f: MT._deux(*(x[:1].upper() + x[1:] for x in (m, f))) if m and f and "(" in m else saved_mt["titre"](nom, m, f)), (mp2,)),
    ]
    for name, apply, fns in py:
        try:
            apply()
            caught = any(not fn(c)[0] for fn in fns)
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            for k, v in saved_pa.items():
                setattr(PA, k, v)
            for k, v in saved_mt.items():
                setattr(MT, k, v)
            PA._START.clear()
        if not caught:
            missed.append(name)
    js = [
        ("a link to #/metier/ again", lambda s: s.replace('<a href="#/metiers/${esc(v.id)}">', '<a href="#/metier/${esc(v.id)}">', 1), mp1),
        ("the list ignores the start count", lambda s: s.replace('if (statut === "postbac" && n)', 'if (false)', 1), mp6),
        ("a variant unescaped", lambda s: s.replace("e.variantes.map(esc)", "e.variantes", 1), mp6),
        ("the example dropped", lambda s: s.replace("${s.exemple ? ", "${false ? ", 1), mp6),
        ("the title unescaped", lambda s: s.replace("<h1>${esc(d.titre || d.nom)}</h1>", "<h1>${d.titre || d.nom}</h1>", 1), mp6),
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
