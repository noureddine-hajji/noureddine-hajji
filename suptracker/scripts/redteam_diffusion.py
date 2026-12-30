"""Red team of sprint 7, PR 7.1 (28 December 2026): what leaves the site, to Google, to an agenda and to a friend.

DF1 titles: every diploma page names the newest map's year, with the number of formations the page really links; that number plus the map's
    offers in apprenticeship only is the map's own (plain SQL, diploma by diploma), and « hors apprentissage » is said exactly when there are
    some; the description says the title's number; a fee-charging new formation has its badge; the list of diplomas names no year
DF2 agenda: each verified date carries the calendar page's address and one reminder, the day before; without an address, no empty link
DF3 « Partager » (the page's own code, run by Node): the phone's list when there is one; closed by the student = nothing copied; refused or
    absent = the link copied, else shown; the address only, never the profile; Mes vœux shares exactly the link its boxes describe
DF4 mutants: each seeded bug is caught
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
APP = ROOT / "suptracker" / "static" / "app.js"
DB = ROOT / "data" / "suptracker.duckdb"
CHECKS = []


def check(nom):
    def deco(f):
        CHECKS.append((nom, f))
        return f
    return deco


class Ctx:
    def __init__(self, db: Path = DB, real: bool = False):
        self.js = APP.read_text(encoding="utf-8")
        self.dp = (ROOT / "suptracker" / "diplomes.py").read_text(encoding="utf-8")
        self.cal = (ROOT / "suptracker" / "calendrier.py").read_text(encoding="utf-8")
        self.db, self.real = db, real and db.exists()


def module(nom: str, src: str):
    m = types.ModuleType(f"suptracker._{nom}_rt")
    m.__package__, m.__file__ = "suptracker", str(ROOT / "suptracker" / f"{nom}.py")
    sys.modules[m.__name__] = m
    exec(compile(src, m.__file__, "exec"), m.__dict__)  # noqa: S102 (our own source, or a seeded bug of it)
    return m


# ------------------------------------------------------------------------------------------------ DF1
def titres(src: str, con=None) -> list:
    D, bad = module("diplomes", src), []
    base = {"diplome": "BUT", "groupe": "Informatique", "dnom": "BUT", "nom": "Informatique", "session": 2025}
    for n, neuves, an, want in ((13, 0, 2027, ": 13 formations de la carte Parcoursup 2027"), (1, 0, 2027, ": 1 formation de la carte Parcoursup 2027"),
                                (3, 20, 2027, ": 23 formations de la carte Parcoursup 2027"), (13, 4, None, ": 13 formations Parcoursup 2025")):
        d = {**base, "n": n, "nouvelles": neuves, "carte_annee": an}
        t, app = D.title(d), D.title({**d, "apprentis": 5})
        if D.compte(d) not in D.description(d) or (" hors apprentissage de la carte" in app) != bool(an) or "apprentissage" in t:
            bad.append(("description or apprenticeship", n, an, D.description(d), app))
        if want not in t or "les 1" in t or t.count("Informatique") != 1:
            bad.append((n, an, t))
    if re.search(r"\d{4}", D.index_title({"session": 2025, "carte_annee": 2027})):      # the list is neither all of 2027 nor only of 2025
        bad.append(("index", D.index_title({"session": 2025, "carte_annee": 2027})))
    vide = {"session": 2025, "types": []}
    if "D&#x27;autres diplômes de la carte 2027 n&#x27;ont pas de chiffres 2025" not in D.index_body({**vide, "carte_annee": 2027}).replace("'", "&#x27;") or "D'autres" in D.index_body({**vide, "carte_annee": None}):
        bad.append("the diplomas without a page never said")
    # the map's newest formations: shown, linked, escaped, by académie; the number of the title is the number of links
    neuf = {"cod": "50001", "etablissement": "Lycée <b>X</b> (Pau - 64)", "ville": "Pau", "academie": "Bordeaux", "formation": "BUT - Informatique - Parcours & Co", "payant": True}
    p = {**base, "slug": ("but", "informatique"), "formations": [], "n": 0, "nouvelles": 2, "nouvelles_liste": [neuf, {**neuf, "cod": "50002", "etablissement": "IUT", "academie": None, "payant": False}],
         "carte_annee": 2027, "places": None, "places_n": 0, "academies": 0, "taux_median": None, "payants": 0, "voisins": [], "carte": "/#/recherche/x"}
    b = D.body(p)
    if b.count('<a href="/formation/') != 2 or '<a href="/formation/50001">Lycée &lt;b&gt;X&lt;/b&gt; (Pau - 64)</a> <span' not in b or "<b>X" in b or '<a href="/formation/50002">IUT</a> (Pau)' not in b \
            or "2 autres formations de la carte 2027, sans chiffres 2025" not in b or "Académie de Bordeaux" not in b or "Académie non publiée" not in b or "Parcours &amp; Co" not in b:
        bad.append(("the newest formations", b[-900:]))
    if b.count('class="badge warnb"') != 1 or D.ld(p, "u", "")["numberOfItems"] != 2:
        bad.append(("a fee-charging new formation not flagged, or the list Google reads", b.count('class="badge warnb"')))
    if con is not None:
        an = con.execute("SELECT max(carto_session) FROM core.carto_nouvelle").fetchone()[0]
        cat = D.catalogue(con)
        sur_carte = dict(con.execute("SELECT 'n', count(DISTINCT cod_aff_form) FROM core.carto_nouvelle").fetchall())["n"]
        total = 0
        lay, sur = D.CA._layer(con)[0], {r[0] for r in con.execute("SELECT cod_aff_form FROM core.carto_nouvelle").fetchall()}
        for t in cat["types"]:
            for g in t["groupes"]:
                p = D.page(con, *g["url"].split("/")[2:4])
                ti, lignes = re.sub(r"[\u202f\xa0]", "", D.title(p)), D.body(p).count('<a href="/formation/')
                total += lignes
                vus = {x["cod_aff_form"] for x in lay[t["diplome"]] if g["groupe"] in (x["groupe"], x.get("groupe2"))}
                carte = con.execute("SELECT count(DISTINCT cod_aff_form) FROM core.carto_nouvelle WHERE cod_aff_form IN (SELECT unnest(?))", [sorted(vus)]).fetchone()[0]
                # an apprenticeship formation with 2025 figures the CFA has not entered on the new map yet stays on the page (owner's rule; one today)
                carte += sum(1 for x in lay[t["diplome"]] if x["cod_aff_form"] in vus and x.get("stats") and x["apprentissage"] and x["cod_aff_form"] not in sur)
                if lignes + p["apprentis"] != carte or p["payants"] + sum(x["payant"] for x in p["nouvelles_liste"]) != D.body(p).count('class="badge warnb"'):
                    bad.append((g["url"], "the map has", carte, "page", lignes, "apprenticeship", p["apprentis"]))
                hors = " hors apprentissage" if p["apprentis"] else ""
                if f" : {lignes} formation{'s' if lignes > 1 else ''}{hors} de la carte Parcoursup {an} | " not in ti or D.compte(p) not in D.description(p):
                    bad.append((g["url"], ti, lignes))
        if total > sur_carte:
            bad.append(("more formations in the titles than on the map", total, sur_carte))
    return bad


@check("DF1 titles: the newest map's year and its own number of formations; the list of diplomas without a year")
def df1(c: Ctx):
    con = None
    if c.real:
        import duckdb
        con = duckdb.connect(str(c.db), read_only=True)
    bad = titres(c.dp, con)
    return not bad, f"real {c.real}; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------ DF2
BASE = "https://exemple.test"


def agenda(src: str) -> list:
    C, bad = module("calendrier", src), []
    ev = {"key": "voeux", "etape": 2, "libelle": "Formuler mes vœux; vite, bien", "sur_supcompass": "Construisez votre liste.", "debut": "2027-01-18",
          "fin": "2027-03-11", "verifie": True}
    cal = {"campagne": 2027, "lu_le": "2026-12-21", "evenements": [ev, {**ev, "key": "carte", "fin": None}, {**ev, "key": "x", "verifie": False}]}
    for base in (BASE, ""):
        txt = C.ics(cal, base)
        if any(len(x.encode()) > 75 for x in txt.split("\r\n")):
            bad.append((base, "a line over 75 octets"))
        plat = txt.replace("\r\n ", "").split("\r\n")
        evs = "\n".join(plat).split("BEGIN:VEVENT")[1:]
        if len(evs) != 2:
            bad.append((base, "events", len(evs)))
        for e in evs:
            if e.count("BEGIN:VALARM\nACTION:DISPLAY\nDESCRIPTION:Demain : Formuler mes vœux\\; vite\\, bien\nTRIGGER:-PT15H\nEND:VALARM\nEND:VEVENT") != 1 \
                    or e.count("BEGIN:VALARM") != 1:
                bad.append((base, "reminder", e[-160:]))
            if base and (e.count(f"\nURL:{BASE}/calendrier\n") != 1 or f"\\n{BASE}/calendrier\n" not in e):
                bad.append((base, "link", e[:300]))
            if not base and ("URL:" in e or "/calendrier" in e):
                bad.append((base, "a link without an address", e[:300]))
    return bad


@check("DF2 agenda: the calendar page's address and one reminder the day before, in each verified date; the route gives the site's address")
def df2(c: Ctx):
    bad = agenda(c.cal)
    api = apitext.API.read_text(encoding="utf-8")
    if "CALR.ics(cal, _base(request))" not in api:
        bad.append("the route gives no address")
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------ DF3
def coupe(js: str, debut: str, fin: str) -> str:
    i = js.index(debut)
    return js[i:js.index(fin, i)]


HARNAIS = r"""
const out = {};
const cas = { ouvre: { share: async (x) => { vu.push(x); } }, ferme: { share: async () => { const e = new Error("x"); e.name = "AbortError"; throw e; } },
  double: { share: async () => { const e = new Error("x"); e.name = "InvalidStateError"; throw e; } }, refuse: { share: async () => { throw new Error("NotAllowedError"); } }, absent: {}, sans: { clipboard: { writeText: async () => { throw new Error("non"); } } } };
let vu, copie, dit;
const $doc = {};
globalThis.document = { title: "BUT Informatique | SupCompass", addEventListener: (t, f) => { $doc[t] = f; }, getElementById: (id) => els[id] || null };
globalThis.location = { origin: "https://exemple.test", hash: "" };
const els = {};
const poser = (n) => Object.defineProperty(globalThis, "navigator", { configurable: true, value: n });
const store = { get: () => null, set: (k, v) => { gardes.push([k, v]); } }, gardes = [];
const shareLink = (ids, prof, moy) => `https://exemple.test/#/liste/${ids.join("-")}${prof ? "/profil" : ""}${moy ? "/moyenne" : ""}`;
__CODE__
(async () => {
  for (const [k, n] of Object.entries(cas)) {
    vu = []; copie = []; dit = [];
    poser({ clipboard: { writeText: async (x) => { copie.push(x); } }, ...n });
    const m = {}, b = { dataset: { partager: "/formation/4157" }, parentElement: { querySelector: () => m } };
    $doc.click({ target: { closest: (s) => (s === "[data-partager]" ? b : null) } });
    await new Promise((r) => setTimeout(r, 5));
    out[k] = { vu, copie, dit: m.textContent || "" };
  }
  poser({ share: async (x) => { vu.push(x); }, clipboard: { writeText: async (x) => { copie.push(x); } } });
  for (const [k, prof, moy] of [["nu", false, false], ["profil", true, false], ["moyenne", true, true], ["moyenne seule", false, true]]) {
    vu = []; copie = [];
    for (const id of ["share-url", "share-msg", "share-copy", "share-print", "share-tel"]) els[id] = {};
    els["share-prof"] = { checked: false }; els["share-moy"] = { checked: false };      // ticked after the page is drawn, as a student does
    bindShare([4157, 10450], { bac: "bg" });
    els["share-prof"].checked = prof; els["share-moy"].checked = moy;
    els["share-tel"].onclick();
    await new Promise((r) => setTimeout(r, 5));
    out["liste " + k] = { vu, copie };
  }
  poser({ share: async () => { const e = new Error("x"); e.name = "AbortError"; throw e; }, clipboard: { writeText: async (x) => { copie.push(x); } } });
  els["share-tel"].onclick(); await new Promise((r) => setTimeout(r, 5));
  out.gardes = gardes;
  console.log(JSON.stringify(out));
})();
"""


def partage(js: str) -> list:
    code = coupe(js, "async function partager(", "// audit 8, eighth pass (speed)") + coupe(js, "function bindShare(", "// audit 11, PR 7: on a shared computer")
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "h.js"
        f.write_text(HARNAIS.replace("__CODE__", code), encoding="utf-8")
        r = subprocess.run(["node", str(f)], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return [r.stderr[-400:]]
    o, bad, lien = json.loads(r.stdout), [], f"{BASE}/formation/4157"
    want = {"ouvre": ([{"title": "BUT Informatique | SupCompass", "url": lien}], [], ""), "ferme": ([], [], ""), "double": ([], [], ""), "refuse": ([], [lien], "Lien copié."),
            "absent": ([], [lien], "Lien copié."), "sans": ([], [], f"Copiez ce lien : {lien}")}
    for k, (vu, copie, dit) in want.items():
        if (o[k]["vu"], o[k]["copie"], o[k]["dit"]) != (vu, copie, dit):
            bad.append((k, o[k]))
    for k, suite in (("nu", ""), ("profil", "/profil"), ("moyenne", "/profil/moyenne"), ("moyenne seule", "")):
        got = o["liste " + k]
        if got != {"vu": [{"title": "Ma liste de vœux sur SupCompass", "url": f"{BASE}/#/liste/4157-10450{suite}"}], "copie": []}:
            bad.append((k, got))
    if o["gardes"] != [["guidePartage", True]] * 4:
        bad.append(("the guide's step: ticked four times, never when the student closed the list", o["gardes"]))
    # the pages: the button on both formation pages, the list's one only where the phone can open its list; the copy button stays
    for need in ('data-partager="/formation/${esc(r.cod_aff_form)}"', 'data-partager="/formation/${esc(n.cod_aff_form)}"',
                 'typeof navigator.share === "function" ? `<button type="button" id="share-tel">Partager</button>` : ""}<button type="button" id="share-copy">'):
        if js.count(need) != 1:
            bad.append(("page", need[:60], js.count(need)))
    if js.count("data-partager=") != js.count("data-partage-dit role=\"status\""):
        bad.append("a button without its message")
    return bad


@check("DF3 « Partager »: the phone's list, closed = nothing, refused or absent = copied, else shown; the address only")
def df3(c: Ctx):
    bad = partage(c.js)
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------ DF4
MUTANTS = [
    ("new formations counted, not shown", "dp", "{_neuves(d)}\n", ""),
    ("a new formation without its link", "dp", '<li><a href="/formation/{e(r["cod"])}">{e(r["etablissement"])}</a>{ville}', '<li>{e(r["etablissement"])}{ville}'),
    ("the figures' year in the titles", "dp", "(f\" de la carte Parcoursup {y}\" if y else", "(f\" de la carte Parcoursup {y}\" if False else"),
    ("the map's newest formations left out", "dp", 'n = d["n"] + (', 'n = d["n"] + 0 * ('),
    ("no plural", "dp", """return (f"{SEO.num(n)} formation{'s' if n > 1 else ''}\"""", """return (f"{SEO.num(n)} formations\""""),
    ("the list of diplomas dated", "dp", "Les diplômes de Parcoursup : licences", "Les diplômes de Parcoursup 2027 : licences"),
    ("the diplomas without a page never said", "dp", "{neufs}</p>", "</p>"),
    ("no reminder", "cal", '"TRIGGER:-PT15H"', '"TRIGGER:-P1D"'),
    ("the reminder not escaped", "cal", "{_ics_text('Demain : ' + e['libelle'])}", "{'Demain : ' + e['libelle']}"),
    ("an empty link", "cal", 'lien = f"{base}/calendrier" if base else ""', 'lien = f"{base}/calendrier"'),
    ("no link", "cal", '*([f"URL:{lien}"] if lien else []),', ""),
    ("a closed list copies the link", "js", '(e.name === "AbortError" || e.name === "Inv', '(e.name === "Inv'),
    ("a second tap copies the link", "js", ' || e.name === "InvalidStateError"', ""),
    ("a refusal says nothing", "js", 'catch (e) { if (e && (e.name === "AbortError" || e.name === "InvalidStateError")) return false; }', "catch (e) { return false; }"),
    ("the step done though the list was closed", "js", 'e.name === "InvalidStateError")) return false;', 'e.name === "InvalidStateError")) return true;'),
    ("apprenticeship left out without a word", "dp", 'if y and d.get("apprentis") else ""', 'if False else ""'),
    ("another number in the description", "dp", "{name(d)} : {compte(d)}, {dont}", "{name(d)} : {d['n']} formations, {dont}"),
    ("a fee-charging new school not flagged", "dp", ' if r.get("payant") else ""}</li>', ' if False else ""}</li>'),
    ("a failed copy says « copié »", "js", 'dire("Lien copié."); } catch (_) { dire(`Copiez ce lien : ${url}`); }', 'dire("Lien copié."); } catch (_) { dire("Lien copié."); }'),
    ("the app's address with its fragment", "js", "partager(location.origin + b.dataset.partager,", "partager(location.href,"),
    ("the list shared before its boxes are read", "js", "tel.onclick = async () => { refresh(); if", "tel.onclick = async () => { if"),
    ("the copy button gone", "js", ': ""}<button type="button" id="share-copy">Copier le lien</button>', ': ""}'),
]


@check("DF4 mutants: each seeded bug is caught")
def df4(c: Ctx):
    manque = []
    for nom, quoi, a, b in MUTANTS:
        src = {"dp": c.dp, "cal": c.cal, "js": c.js}[quoi]
        if src.count(a) != 1:
            manque.append(f"{nom} (anchor {src.count(a)})")
            continue
        try:
            bad = {"dp": titres, "cal": agenda, "js": partage}[quoi](src.replace(a, b))
        except Exception as e:  # noqa: BLE001
            bad = [repr(e)]
        if not bad:
            manque.append(nom)
    return not manque, f"{len(MUTANTS) - len(manque)}/{len(MUTANTS)} caught; missed {manque}"


def run(db: Path = DB, real: bool = False) -> list[dict]:
    c, out = Ctx(db, real), []
    for nom, f in CHECKS:
        try:
            ok, d = f(c)
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"crash {type(e).__name__}: {e}"
        out.append({"check": nom, "ok": bool(ok), "detail": d})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--db", type=Path, default=DB)
    a = ap.parse_args()
    res = run(a.db, a.real)
    for x in res:
        print("PASS" if x["ok"] else "FAIL", x["check"], "\n      ", str(x["detail"])[:900])
    sys.exit(0 if all(x["ok"] for x in res) else 1)
