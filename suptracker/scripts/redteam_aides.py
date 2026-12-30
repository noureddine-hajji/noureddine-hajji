"""Red team, sprint F "Financer ses études" (owner, 2026-11-15): student aids read from the official pages, in the cost tab.

  AI1 official pages (data/aides, always committed): every item is read (empty audit) and equals an INDEPENDENT re-reading
      written here (own patterns over the whole text: the 8 échelons, the overseas majoration, the instalments, the mérite's
      900 = 10 x 90, the mobility's 500, the year's national tariffs, the CVEC, the Crous meal); the two official sources
      agree (service-public and etudiant.gouv.fr: mérite and mobility amounts); every link is https on an official host.
  AI2 changed pages: a page whose table loses a row, whose amounts stop increasing, whose mérite no longer multiplies, whose
      two mobility amounts disagree, whose simulator link points elsewhere, or that is missing, leaves its item out and names
      it in the audit (never a typed fallback). The fetcher keeps official hosts only and refuses a redirect elsewhere.
  AI3 per formation (fixture warehouse): the fixed rules re-derived: fees exempt only for a PUBLIC establishment whose fee is 0
      or a national tariff of the year; private and unknown fees kept; IFSI/EFTS get the Region's statement and no Crous table;
      an overseas formation gets the majoration on every échelon; the boursier's year = round10(10 x monthly + kept fee), the
      CVEC never counted, none without the cost card's year.
  AI4 page (node): aidesCard and aidesHint escape every stored string, label the computed year, keep links https + noopener,
      never compute an échelon or promise an aid, send nothing (no api call), and read the profile only in the browser
      (mention très bien, same / other académie, bac pro from Île-de-France).
  AI5 cost card coherence: vie.py's CVEC amount and year and its Crous meal (price, date, link) equal the official pages; the
      cost card no longer links the gone meal page or an unverified CAF address.
  AI6 real warehouse (--real, when built): core.aides equals the reading of data/aides (no stale warehouse), and the rules hold
      on a sample of real formations.
  AI7 plumbing: workflow (official hosts, request on a claude/ branch), build, API, fingerprint, source register, docs, tests.
  AI8 mutation test.
  AI10 the fetcher run on a fake network: an official PDF is read page by page; an address in .pdf answering a web page, a
      damaged, locked or empty PDF writes nothing, keeps the text read before and never stops the run. An answer without text, of
      another type, cut short or under half as long as the text kept does not replace it; with no text kept, the shorter page is
      accepted. No address elsewhere of a chain of redirects is requested, the sign-in page first. The owner's copy serves a refusal only.
      Hostile answers: too big, slow to start or to arrive, a page that keeps the regular expressions busy, a charset Python cannot
      decode, half a character, a PDF of too many pages, too long to read or too heavy for the memory, a reader that dies: one
      named row each, the page asked for after them is still read. A run out of time writes what it read and names the rest.
"""
from __future__ import annotations

import argparse
import copy
import functools
import gzip
import json
import os
import re
import resource
import shutil
import signal
import sys
import tempfile
import time
import types
import zlib
from pathlib import Path
import os as _os_nf, sys as _sys_nf  # noqa: E401,E402  lot 1, PR 9: Node programs through a file (nodefile.py)
_sys_nf.path.insert(0, _os_nf.path.dirname(_os_nf.path.abspath(__file__)))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
CHECKS = []
HOSTILE = "<img src=x onerror=alert(1)>"
DIR = ROOT / "data" / "aides"
OFFICIAL = re.compile(r"^https://(www\.)?(service-public\.gouv\.fr|etudiant\.gouv\.fr|cvec\.etudiant\.gouv\.fr|messervices\.etudiant\.gouv\.fr|"
                      r"legifrance\.gouv\.fr|parcoursup\.gouv\.fr|enseignementsup-recherche\.gouv\.fr)/")


def has_lycee_aids(a):
    return bool(a and a.get("merite"))


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(path: Path, name: str, src: str):
    m = types.ModuleType(name)
    m.__file__, m.__package__ = str(path), "suptracker"
    exec(compile(src, str(path), "exec"), m.__dict__)
    return m


class Ctx:
    def __init__(self, db: Path | None = None, real: bool = False):
        self.db = db if db and db.exists() else None
        self.real = real
        self.held = {}                      # {check: held on the unmutated code}: AI8 does not run them a second time
        self.src = {k: (ROOT / "suptracker" / f"{f}.py").read_text() for k, f in (("ai", "aides"), ("vie", "vie"), ("build", "build"))}
        self.src["fetch"] = (ROOT / "scripts" / "aides_fetch.py").read_text()
        self.js = (ROOT / "suptracker" / "static" / "app.js").read_text()

    def mod(self, k: str = "ai"):
        import suptracker  # noqa: F401  (the package, for the relative imports)
        if k == "fetch":
            return load(ROOT / "scripts" / "aides_fetch.py", "aides_fetch_rt", self.src["fetch"])
        name = {"ai": "aides", "vie": "vie"}[k]
        return load(ROOT / "suptracker" / f"{name}.py", f"suptracker.{name}_rt", self.src[k])


def page(url_key: str, ext: str = ".txt") -> Path:
    from suptracker import aides
    return DIR / aides._file(aides.PAGES[url_key], ext)


def num(s: str) -> int:
    return int(re.sub(r"\s", "", s))


def reread() -> dict:
    """An independent reading of the official pages (own patterns, whole-text searches)."""
    out = {}
    t = page("bourse").read_text()
    blk = t[t.index("Tableau - Montant "): t.index("À savoir", t.index("Tableau - Montant "))]
    out["annee"] = re.search(r"Montant (\d{4}-\d{4})", blk).group(1)
    out["echelons"] = [(e, num(v)) for e, v in re.findall(r"^(0 bis|[1-7])\n([\d ]+) €$", blk, flags=re.M)]
    out["outre_mer"] = num(re.search(r"majorés de ([\d ]+) €", t).group(1))
    out["mensualites"] = int(re.search(r"en (\d+) mensualités", t).group(1))
    t = page("merite").read_text()
    out["merite"] = (num(re.search(r"annuel de l'aide est de ([\d ]+) €", t).group(1)),
                     *map(int, re.search(r"en (\d+) mensualités de (\d+) €", t).groups()))
    t = page("mobilite").read_text()
    out["mobilite"] = {num(x) for x in re.findall(r"montant (?:de l'aide )?est de ([\d ]+) €", t)}
    t = page("mobilite_mesr").read_text()
    out["mobilite_mesr"] = num(re.search(r"aide financière de ([\d ]+) €", t).group(1))
    t = (DIR / "www.etudiant.gouv.fr_fr_aide-au-merite-1291.txt").read_text()          # the ministry's own page
    out["merite_mesr"] = num(re.search(r"Son montant, pour l'année [\d/]+ est de ([\d ]+) €", t).group(1))
    t = page("droits").read_text()
    tables = re.findall(r"Tableau - Montant des droits d'inscription.*?(?=\nTableau - |\nÀ savoir|\nExonération)", t, flags=re.S)
    out["tarifs"] = sorted({num(x) for b in tables for x in re.findall(r"^([\d ]+) €$", b, flags=re.M)})
    out["droits_annee"] = re.search(r"Frais d'inscription pour l'année (\S+)", t).group(1)
    t = page("cvec").read_text()
    m = re.search(r"année universitaire (\d{4}-\d{4})\. Elle est de (\d+) €", t)
    out["cvec"] = (m.group(1), int(m.group(2)))
    t = page("repas").read_text()
    m = re.search(r"À partir du ([^,]+), l.Etat propose un repas[^\n]*?à hauteur de (\d+) €", t)
    out["repas"] = (m.group(1), int(m.group(2)))
    return out


# ---------------------------------------------------------------- AI1

@check("AI1 official pages: every item read, equal to an independent re-reading, two official sources agree, official links only")
def ai1(c: Ctx):
    ai = c.mod()
    A = ai.read(DIR)
    # an item whose host refuses robots may wait for its page (EN_ATTENTE: the two parcoursup.gouv.fr pages, their page absent); every other must be read
    waiting = [k for k in ai.EN_ATTENTE if not (DIR / ai._file(ai.PAGES[k])).exists()]
    bad = [x for x in A["audit"] if not any(x == f"{k}: waiting ({ai.EN_ATTENTE[k]})" for k in waiting)]
    if not set(ai.EN_ATTENTE) <= {"ifsi_fpc", "ifsi_3ans", "ifsi_test", "ifsi_max"}:          # rule 8: Parcoursup's FAQ is refused to robots too
        bad.append(f"waiting items {sorted(ai.EN_ATTENTE)}: only the two parcoursup.gouv.fr pages are refused to robots")
    try:
        R = reread()
    except Exception as e:  # noqa: BLE001
        return False, f"the independent re-reading fails: {type(e).__name__} {e}"
    b = A.get("bourse") or {}
    if [(e["echelon"], e["annuel"]) for e in b.get("echelons", [])] != R["echelons"] or len(R["echelons"]) != 8:
        bad.append(f"échelons {b.get('echelons')} vs {R['echelons']}")
    if b.get("annee") != R["annee"] or b.get("outre_mer") != R["outre_mer"] or b.get("mensualites") != R["mensualites"]:
        bad.append("bourse year, majoration or instalments differ")
    if any(abs(e["mensuel"] - e["annuel"] / R["mensualites"]) > 0.005 for e in b.get("echelons", [])):
        bad.append("monthly amount is not annual / instalments")
    m = A.get("merite") or {}
    if (m.get("montant"), m.get("mensualites"), m.get("par_mois")) != R["merite"] or R["merite"][0] != R["merite"][1] * R["merite"][2]:
        bad.append(f"mérite {m} vs {R['merite']}")
    if m.get("montant") != R["merite_mesr"]:
        bad.append("service-public and etudiant.gouv.fr disagree on the mérite amount")
    mo = A.get("mobilite") or {}
    if {mo.get("montant")} != R["mobilite"] or mo.get("montant") != R["mobilite_mesr"]:
        bad.append(f"mobility {mo.get('montant')} vs {R['mobilite']} / {R['mobilite_mesr']}")
    d = A.get("droits") or {}
    if d.get("tarifs") != R["tarifs"] or d.get("annee") != R["droits_annee"] or 178 not in R["tarifs"]:
        bad.append(f"national tariffs {d.get('tarifs')} vs {R['tarifs']}")
    cv = A.get("cvec") or {}
    if (cv.get("annee"), cv.get("montant")) != R["cvec"]:
        bad.append(f"CVEC {cv} vs {R['cvec']}")
    rp = A.get("repas") or {}
    if (rp.get("depuis"), rp.get("prix")) != R["repas"]:
        bad.append(f"meal {rp} vs {R['repas']}")
    links = [b.get("liens", {}).get("simulateur"), b.get("liens", {}).get("dse"), mo.get("lien"), cv.get("lien"),
             (A.get("logement") or {}).get("simulateur")] + [v.get("source") for v in A.values() if isinstance(v, dict) and v.get("source")]
    for u in links:
        if not u or not OFFICIAL.match(u):
            bad.append(f"link not official: {u}")
    for k in ("bourse", "merite", "mobilite", "droits", "logement"):
        if not re.fullmatch(r"\d{1,2} \w+ \d{4}", str((A.get(k) or {}).get("verifie"))):
            bad.append(f"{k}: no 'vérifié le' date")
    return not bad, f"{sum(1 for k in c.mod().RULES if A.get(k))} items; {bad[:4]}"


# ---------------------------------------------------------------- AI2

def tamper(d: Path, key: str, fn) -> None:
    from suptracker import aides
    f = d / aides._file(aides.PAGES[key])
    f.write_text(fn(f.read_text()))


@check("AI2 changed pages: a broken table, amount or link leaves the item out and names it; the fetcher keeps official hosts")
def ai2(c: Ctx):
    ai = c.mod()
    bad = []
    cases = [
        ("bourse", lambda t: t.replace("\n7\n6 335 €", "", 1), "a row lost"),
        ("bourse", lambda t: t.replace("\n5 506 €", "\n5 000 €", 1), "amounts no longer increase"),
        ("merite", lambda t: t.replace("10 mensualités de 90 €", "10 mensualités de 80 €"), "mérite no longer multiplies"),
        ("mobilite", lambda t: t.replace("Le montant de l'aide est de 500 €", "Le montant de l'aide est de 600 €"), "two mobility amounts"),
        ("droits", lambda t: t.replace("vous êtes exonérés des droits d'inscription", "vous pouvez demander"), "no exemption sentence"),
        ("cvec", lambda t: t.replace("Elle est de 105 €", "Elle est de"), "no CVEC amount"),
        ("regions", lambda t: t.replace("sont gérés par les régions", "sont gérés"), "no regions sentence"),
    ]
    for key, fn, why in cases:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for f in (x for x in DIR.iterdir() if x.is_file()):
                shutil.copy(f, d / f.name)
            tamper(d, key, fn)
            A = ai.read(d)
            if A.get(key) is not None or not any(x.startswith(key + ":") for x in A["audit"]):
                bad.append(f"{key} ({why}): still read")
            if sum(1 for k in ai.RULES if A.get(k) is None and not (k in ai.EN_ATTENTE and not (DIR / ai._file(ai.PAGES[k])).exists())) != 1:
                bad.append(f"{key} ({why}): another item was lost too")
    with tempfile.TemporaryDirectory() as tmp:          # the simulator link moved to a foreign host
        d = Path(tmp)
        for f in (x for x in DIR.iterdir() if x.is_file()):
            shutil.copy(f, d / f.name)
        lf = d / ai._file(ai.PAGES["bourse"], ".links.json")
        lf.write_text(lf.read_text().replace("https://www.service-public.gouv.fr/particuliers/vosdroits/R18296", "https://simulateur.example.com/"))
        if ai.read(d).get("bourse") is not None:
            bad.append("a simulator link on a foreign host is kept")
        (d / ai._file(ai.PAGES["merite"])).unlink()
        A = ai.read(d)
        if A.get("merite") is not None or "merite: page not fetched" not in A["audit"]:
            bad.append("a missing page is not said")
    with tempfile.TemporaryDirectory() as tmp:          # a waiting item whose page arrives is read by its rule, a changed one said
        d = Path(tmp)
        for f in (x for x in DIR.iterdir() if x.is_file()):
            shutil.copy(f, d / f.name)
        for k in ai.EN_ATTENTE:
            (d / ai._file(ai.PAGES[k])).write_text("Une page officielle sans la phrase attendue.\n")
            A = ai.read(d)
            if A.get(k) is not None or f"{k}: the rule no longer matches the official page" not in A["audit"]:
                bad.append(f"{k}: a page that arrived without the sentence is not said")
    fe = c.mod("fetch")
    # the owner's saved copy of a page the host refuses to robots (data/aides/depot): used only for ITS canonical URL, an official one
    url = ai.PAGES["ifsi_fpc"]
    page = lambda canon: f'<html><head><link rel="canonical" href="{canon}"></head><body><p>Texte officiel.</p><a href="/x">x</a></body></html>'  # noqa: E731
    for canon, want in ((url, True), (url + "-autre", False), ("https://www.parcoursup.example/" + url.split("/", 3)[3], False)):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / fe.DEPOT).mkdir()
            (d / fe.DEPOT / "copie.html").write_text(page(canon))
            got = fe.depot_answer(d, url, 403)
            if bool(got) != want:
                bad.append(f"owner copy with canonical {canon}: used = {bool(got)}")
            if got and (got.get("via") != "depot" or got.get("live_status") != 403 or got.get("text") != fe.page_text(page(canon))):
                bad.append(f"owner copy answer {got}")
            if [f.name for f in d.iterdir()] != [fe.DEPOT]:
                bad.append("reading an owner copy wrote a file")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d / fe.DEPOT).mkdir()
        (d / fe.DEPOT / "copie.html").write_text(page("https://example.com/x"))
        if fe.depot_answer(d, "https://example.com/x", 403):
            bad.append("an owner copy of a non-official page is used")
    for r in json.loads((DIR / "fetch_log.json").read_text()):
        if r.get("via") == "depot":
            f = DIR / fe.DEPOT / str(r.get("depot"))
            if not f.exists() or fe.canonical(f.read_text(encoding="utf-8", errors="replace")) != r["url"]:
                bad.append(f"logged owner copy {r.get('depot')} missing or of another page")
            elif (DIR / r["file"]).read_text() != fe.page_text(f.read_text(encoding="utf-8", errors="replace")):
                bad.append(f"{r['file']}: not the owner copy's text")
    if not all(u.startswith("https://") and u.endswith(".gouv.fr/") for u in fe.ALLOWED) or any("example" in u for u in fe.ALLOWED):
        bad.append(f"fetcher hosts {fe.ALLOWED}")
    req = json.loads((DIR / "request.json").read_text())["urls"]
    if any(not u.startswith(fe.ALLOWED) for u in req):
        bad.append("a requested page is not on an official host")
    t = fe.page_text(f"<p>a&nbsp;b</p><script>alert(1)</script><style>x{{}}</style><div>c {HOSTILE}</div>")
    if "alert(1)" in t.split("img")[0] or "x{}" in t or "a b" not in t:
        bad.append(f"page_text: {t!r}")
    L = fe.page_links('<a href="/R1">Calc</a><a href="javascript:x">j</a><a href="http://x.fr/">h</a>'
                      '<a href="https://MesServicesEtudiant.gouv.fr&nbsp;">bad host</a>', "https://www.service-public.gouv.fr/p")
    if L != [["Calc", "https://www.service-public.gouv.fr/R1"]]:
        bad.append(f"page_links: {L}")
    return not bad, f"{len(cases) + 2} tampered pages; {bad[:4]}"


# ---------------------------------------------------------------- AI3

def fixture():
    import duckdb

    from suptracker import aides
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core")
    con.execute("""CREATE TABLE core.formation_year (cod_aff_form VARCHAR, session INTEGER, fili VARCHAR, contrat_etab VARCHAR,
        dep VARCHAR, acad_mies VARCHAR)""")
    con.executemany("INSERT INTO core.formation_year VALUES (?, 2025, ?, ?, ?, ?)", [
        ("1", "Licence", "Public", "59", "Lille"), ("2", "Licence", "Public", "59", "Lille"),
        ("3", "BTS", "Privé sous contrat d'association", "69", "Lyon"), ("4", "Ecole de Commerce", "Privé enseignement supérieur", "75", "Paris"),
        ("5", "IFSI", "Public", "33", "Bordeaux"), ("6", "BUT", "Public", "974", "La Réunion"), ("7", "BTS", "Public", "62", "Lille"),
        ("8", "Licence", "Public", "59", "Lille"), ("9", "CPGE", "Privé sous contrat d'association", "59", "Lille")])
    aides.build(con, DIR)
    return con


def vie_of(fee, cvec=105, mmin=600, mmax=900, annuel=True):
    from suptracker.vie import MOIS_PAR_AN, _arrondi
    v = {"frais": {"montant": fee, "cvec": bool(cvec)}, "mensuel": {"min": mmin, "max": mmax}}
    v["annuel"] = {"min": _arrondi(MOIS_PAR_AN * mmin + (fee or 0) + cvec), "max": _arrondi(MOIS_PAR_AN * mmax + (fee or 0) + cvec),
                   "frais": fee or 0, "cvec": cvec} if annuel and fee is not None else None
    return v


@check("AI3 per formation: exemption only for a public establishment at a national tariff, Region for IFSI/EFTS, overseas majoration, boursier year")
def ai3(c: Ctx):
    ai = c.mod()
    con = fixture()
    nat = ai.national(con)
    tarifs = set(nat["droits"]["tarifs"])
    bad = []
    cases = {"1": (vie_of(178), True), "2": (vie_of(175), None), "3": (vie_of(1625, cvec=0), None), "4": (vie_of(9500, cvec=0), None),
             "6": (vie_of(178), True), "7": (vie_of(0, cvec=0), True), "8": (vie_of(178, annuel=False), True),
             "9": (vie_of(178), None)}                   # a PRIVATE establishment at a national-looking fee: kept
    for cod, (v, want) in cases.items():
        a = ai.for_formation(con, cod, v)
        if a["droits_exoneres"] is not want:
            bad.append(f"{cod}: exemption {a['droits_exoneres']} (want {want})")
        an, m = v["annuel"], v["mensuel"]
        if an:
            fee = 0 if want else v["frais"]["montant"]
            exp = {"min": round((10 * m["min"] + fee) / 10) * 10, "max": round((10 * m["max"] + fee) / 10) * 10}
            ab = a["annuel_boursier"] or {}
            if (ab.get("min"), ab.get("max")) != (exp["min"], exp["max"]):
                bad.append(f"{cod}: boursier year {ab} vs {exp}")
            if ab and (ab["min"] > an["min"] or ab["max"] > an["max"]):
                bad.append(f"{cod}: a boursier pays more than the cost card")
        elif a["annuel_boursier"] is not None:
            bad.append(f"{cod}: a boursier year without the cost card's year")
        if want and v["frais"]["montant"] not in tarifs | {0}:
            bad.append(f"{cod}: exempt with a fee that is no national tariff")
    a5 = ai.for_formation(con, "5", vie_of(178))
    if a5["bourse"] is not None or not a5["sanitaire_social"] or "régions" not in a5["sanitaire_social"]["texte"]:
        bad.append("IFSI: the Crous table is shown or the Region is not said")
    a6, a1 = ai.for_formation(con, "6", vie_of(178)), ai.for_formation(con, "1", vie_of(178))
    maj = nat["bourse"]["outre_mer"]
    if not a6["outre_mer"] or [e["annuel"] for e in a6["bourse"]["echelons"]] != [e["annuel"] + maj for e in a1["bourse"]["echelons"]]:
        bad.append("overseas: the majoration is not on every échelon")
    if a1["outre_mer"] or a1["bourse"]["echelons"] != nat["bourse"]["echelons"]:
        bad.append("mainland: the national table is changed")
    if a1["academie"] != "Lille" or ai.for_formation(con, "4", vie_of(9500))["statut"] != "prive":
        bad.append("académie or statut wrong")
    if ai.for_formation(con, "999", vie_of(178)) is not None:
        bad.append("a block for an unknown formation")
    return not bad, f"{len(cases) + 2} formations; {bad[:4]}"


# ---------------------------------------------------------------- AI4

def top(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(|^(?:const|let) {re.escape(name)}\b", js, re.M)
    if not m:
        return ""
    if re.match(r"(?:const|let) ", js[m.start():]):
        end = m.start()
        while True:
            end = js.index("\n", end) + 1
            part = js[m.start():end]
            if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.rstrip().endswith(";"):
                return part
    return js[m.start(): js.find("\n}", m.start()) + 2]


def node(prog: str, data):
    import subprocess
    n = shutil.which("node")
    if not n:
        return None
    r = nodefile.run([n, "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


STUB = """const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (x) => (x === null || x === undefined ? "—" : Number(x).toLocaleString("fr-FR"));
const estimTag = (d) => `<span class="estim">estimation</span> ${esc(d || "")}`;
let PROFILE = null; let CALLS = 0;
const api = () => { CALLS++; return Promise.resolve({}); };
const bacProfile = () => PROFILE;
const isReo = (p) => !!p && p.statut === "reorientation";                 // lot 1, PR 12: aidesCard folds the lycée aids outside terminale
const store = { get: (k, d) => (k === "profile" ? PROFILE : d) };
"""


@check("AI4 page: the card escapes, labels the computed year, safe official links, no échelon or promise, nothing sent, profile read here")
def ai4(c: Ctx):
    names = ("ACAD_LABEL", "acadLabel", "acadDe", "euros", "eurosRange", "euroMois", "aidesHint", "FR_MOIS", "frDerniereDate", "dseDemande", "aidesCard")
    if not all(top(c.js, n) for n in names):
        return False, "a renderer is missing from app.js"
    defs = "\n".join(top(c.js, n) for n in names)
    con = fixture()
    ai = c.mod()
    a = ai.for_formation(con, "1", vie_of(178))
    a = json.loads(json.dumps(a).replace("Lille", "Lille " + HOSTILE))
    a["merite"]["conditions"][0] += " " + HOSTILE
    a["mobilite"]["complement_texte"] = (a["mobilite"].get("complement_texte") or "") + HOSTILE
    a["bourse"]["liens"]["simulateur"] = "javascript:alert(1)"
    prog = STUB + defs + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      const out = [];
      out.push(aidesCard(D.a, D.v));
      PROFILE = { serie: "bg", mention: "tb", academie: "Paris " + D.h }; out.push(aidesCard(D.a, D.v));
      PROFILE = { serie: "bg", mention: "b", academie: D.a.academie }; out.push(aidesCard(D.a, D.v));
      PROFILE = { serie: "bp", mention: "ab", academie: "Créteil" }; out.push(aidesCard(D.a, D.v));
      PROFILE = { serie: "bp", mention: "ab", academie: "Créteil" }; out.push(aidesCard({ ...D.a, academie: "Versailles" }, D.v));
      PROFILE = null; out.push(aidesCard(D.ifsi, D.v)); out.push(aidesCard(null, D.v));
      PROFILE = { serie: "bg", mention: "ab", academie: "Créteil" }; out.push(aidesCard(D.a, D.v));
      PROFILE = { statut: "reorientation" }; out.push(aidesCard(D.a, D.v));
      out.push(String(CALLS));
      process.stdout.write(JSON.stringify(out));"""
    out = node(prog, {"a": a, "v": vie_of(178), "ifsi": ai.for_formation(con, "5", vie_of(178)), "h": HOSTILE})
    if out is None:
        return True, "node absent: not run"
    bad = []
    *cards, calls = out
    for i, h in enumerate(cards):
        if "<img" in h:
            bad.append(f"card {i}: unescaped")
        txt = re.sub(r"<[^>]+>", " ", h)
        if re.search(r"\b(?:tu|ton|ta|tes|toi)\b", txt):
            bad.append(f"card {i}: tutoiement")
        if re.search(r"(?i)vous (?:aurez|recevrez|toucherez)|garanti(?!e? :)|votre échelon est|vos chances", txt):
            bad.append(f"card {i}: a promise or a computed échelon")
        for tag in re.findall(r"<a [^>]*>", h):
            href = re.search(r'href="([^"]*)"', tag)
            if href and not (OFFICIAL.match(href.group(1)) or href.group(1) == "#/info/aide"):   # audit 3: the help page, outside terminale
                bad.append(f"card {i}: link {href.group(1)[:30]}")
            if 'target="_blank"' in tag and "noopener" not in tag:
                bad.append(f"card {i}: no noopener")
    base, tb, same, bp_out, bp_in, ifsi, none, bg_idf, reo = cards
    # audit 3 (Dubois): outside terminale the lycée aids are folded (tiles AND sections) and the adults' help page is linked
    if has_lycee_aids(a) and not re.search(r'<details class="more-card"><summary>Aides réservées aux lycéens[^<]*</summary><h3>L\'aide au', reo):
        bad.append("outside terminale: the lycée aids are not folded")
    if '<a href="#/info/aide">' not in reo or '<a href="#/info/aide">' in base:
        bad.append("outside terminale: the adults' help page is not linked (or linked in terminale)")
    if calls != "0":
        bad.append("the card calls the site")
    if none:
        bad.append("a card with nothing to show")
    if 'class="estim"' not in base or "pas déduite" not in base:
        bad.append("the boursier year is not labelled as an estimation without the bourse")
    if "Rien n'est garanti" not in base or "simulateur officiel le calcule, pas ce site" not in base:
        bad.append("the card does not say aids are requested and the échelon is not computed here")
    hints = lambda h: h.split("aides-hints")[1].split("</ul>")[0] if "aides-hints" in h else ""      # noqa: E731
    if "mention très bien" not in hints(tb):
        bad.append("profile mention très bien: no hint")
    if "aides-hints" in base:
        bad.append("a profile hint without a profile")
    if "pas la vôtre" not in tb or "ne s'applique pas" not in same:
        bad.append("the académie hint is wrong")
    if "complément" not in hints(bp_out) or "complément de" in hints(bp_in) or "complément de" in hints(bg_idf):
        bad.append("the bac pro Île-de-France complement hint is wrong")
    if "Échelon 0 bis" in ifsi or "régions" not in ifsi:
        bad.append("IFSI: the Crous table is shown or the Region is not said")
    if "Échelon 7" not in base or "6 335 €" not in base.replace(" ", " ").replace("\xa0", " "):
        bad.append("the échelon table is not shown")
    if "sont un tarif national" not in base:
        bad.append("the exemption of this formation's fee is not said")
    return not bad, f"{len(cards)} renders; {bad[:4]}"


# ---------------------------------------------------------------- AI5

@check("AI5 cost card coherence: vie.py's CVEC and Crous meal equal the official pages; no gone or unverified link")
def ai5(c: Ctx):
    vie = c.mod("vie")
    A = c.mod().read(DIR)
    bad = []
    if not A.get("cvec") or (vie.CVEC["montant"], vie.CVEC["annee"]) != (A["cvec"]["montant"], A["cvec"]["annee"]):
        bad.append(f"vie.CVEC {vie.CVEC.get('montant')} {vie.CVEC.get('annee')} vs the CVEC page")
    if str(A["cvec"]["montant"]) + " €" not in vie.CVEC["texte"]:
        bad.append("the CVEC sentence does not print the official amount")
    rp = A.get("repas") or {}
    if (vie.REPAS_RU["prix"], vie.REPAS_RU["depuis"], vie.REPAS_RU["url"]) != (rp.get("prix"), rp.get("depuis"), rp.get("source")):
        bad.append(f"vie.REPAS_RU {vie.REPAS_RU} vs the meal page {rp}")
    for gone in ("etudiant.gouv.fr/fr/se-restaurer", "caf.fr/allocataires/aides-et-demarches/mes-demarches/faire-une-simulation"):
        if gone in c.js or gone in c.src["vie"]:
            bad.append(f"a gone or unverified link is still there: {gone}")
    return not bad, f"{bad[:4]}"


# ---------------------------------------------------------------- AI6

@check("AI6 real warehouse: core.aides equals the official pages' reading; the rules hold on real formations (skipped until built)")
def ai6(c: Ctx):
    if not (c.real and c.db):
        return True, "fixture mode"
    import duckdb

    from suptracker import vie as V
    con = duckdb.connect(str(c.db), read_only=True)
    if not con.execute("SELECT count(*) FROM duckdb_tables() WHERE schema_name = 'core' AND table_name = 'aides'").fetchone()[0]:
        return True, "core.aides not built yet (the data workflow builds it)"
    ai = c.mod()
    stored, now = ai.national(con), ai.read(DIR)
    bad = []
    if {k: v for k, v in stored.items() if k != "lu_le"} != {k: v for k, v in now.items() if k != "lu_le"}:
        bad.append("the warehouse's aids differ from data/aides: rebuild the warehouse")
    tarifs = set(stored["droits"]["tarifs"])
    n = 0
    for cod, fili, contrat, dep in con.execute("""SELECT cod_aff_form, fili, contrat_etab, dep FROM core.formation_year
            WHERE session = (SELECT max(session) FROM core.formation_year) ORDER BY hash(cod_aff_form) LIMIT 400""").fetchall():
        v = V.for_formation(con, cod)
        a = ai.for_formation(con, cod, v)
        n += 1
        fee = ((v or {}).get("frais") or {}).get("montant")
        if a["droits_exoneres"] and not (contrat == "Public" and (fee == 0 or fee in tarifs)):
            bad.append(f"{cod}: exempt ({contrat}, {fee})")
        if fili in ("IFSI", "EFTS") and a["bourse"] is not None:
            bad.append(f"{cod}: Crous table for {fili}")
        if a["annuel_boursier"] and v["annuel"] and a["annuel_boursier"]["max"] > v["annuel"]["max"]:
            bad.append(f"{cod}: boursier pays more")
        if a["bourse"] and str(dep).startswith(("97", "98")) != bool(a["bourse"].get("majoree")):
            bad.append(f"{cod}: overseas majoration wrong")
    return not bad, f"{n} real formations; {bad[:4]}"


# ---------------------------------------------------------------- AI7

@check("AI7 plumbing: workflow, build, API, fingerprint, source register, docs, tests and durations")
def ai7(c: Ctx):
    bad = []
    wf = (REPO / ".github" / "workflows" / "suptracker-aides.yml").read_text()
    for need in ("python scripts/aides_fetch.py data/aides", 'paths: ["suptracker/data/aides/request.json"]', "git add data/aides", 'bash scripts/git_push_retry.sh "$GITHUB_REF_NAME"'):
        if need not in wf:
            bad.append(f"workflow: {need} missing")
    data = (REPO / ".github" / "workflows" / "suptracker-data.yml").read_text()
    if "data/sources data/aides" not in data:
        bad.append("the warehouse fingerprint ignores data/aides")
    if "aides.build(con)" not in c.src["build"] or "from . import aides," not in c.src["build"]:
        bad.append("build: aides.build missing")
    api = apitext.API.read_text()
    for need in ('"aides": AID.for_formation(_con().cursor(), rec["cod_aff_form"], vie)', '"financer_etudes"'):
        if need not in api:
            bad.append(f"api: {need} missing")
    if "aidesCard(d.aides, d.vie)" not in c.js:
        bad.append("the cost tab does not show the card")
    from suptracker import sources
    if "aides_etudiantes" not in {s["key"] for s in sources.SOURCES}:
        bad.append("not in the source register")
    readme = (ROOT / "README.md").read_text()
    if "redteam_aides.py" not in readme or "Financer vos études" not in readme:
        bad.append("README section missing")
    if "redteam_aides.py" not in memoire.texte():
        bad.append("CLAUDE.md rule missing")
    if not (ROOT / "tests" / "test_aides.py").exists() or "tests/test_aides.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()):
        bad.append("test file or its duration missing")
    if '"financer_etudes"' not in (ROOT / "tests" / "test_release.py").read_text():
        bad.append("release guard missing")
    return not bad, f"{bad[:4]}"


# ---------------------------------------------------------------- AI10

@functools.lru_cache(maxsize=None)
def raw_page(program: bytes, times: int) -> bytes:
    return zlib.compress(program * times, 6)


def small_pdf(pages: list) -> bytes:
    """A real PDF written by hand here (one line of text per page), so the fetcher's library is tested on a known text.
    A page given as bytes is a drawing program already compressed (`raw_page`): how a small file asks for a long reading."""
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Count %d /Kids [%s] >>" % (len(pages), b" ".join(b"%d 0 R" % (4 + 2 * i) for i in range(len(pages)))),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
    for i, t in enumerate(pages):
        raw = isinstance(t, bytes)
        body = t if raw else b"BT /F1 12 Tf 40 700 Td (" + t.encode("cp1252") + b") Tj ET" if t else b""
        objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (5 + 2 * i))
        objs.append(b"<< /Length %d%s >>\nstream\n%s\nendstream" % (len(body), b" /Filter /FlateDecode" if raw else b"", body))
    out, at = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        at.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, o)
    xref = len(out)
    return out + b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % x for x in at) \
        + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)


def fake_run(fe, answers: dict, arrivals: dict, depot: dict, before: dict) -> tuple[int, dict, dict, list]:
    """The fetcher's `main` on a network that knows only `answers` ({url: (status, headers, body)}, all asked for)
    and `arrivals` (the same, where redirects lead): (code, {url: log row}, {file: text}, [address requested]). A header given as
    None is not sent. An answer may be a function, called
    when the address is asked for; so may its body, which then returns an iterator (a body that arrives in pieces). The fetcher reads
    each address in a fork of this process: the fake network is there too, and the memory limit is counted above what we hold."""
    import httpx
    import pdfplumber  # noqa: F401  (loaded once here, not again in each child process)

    asked = tempfile.TemporaryFile()            # shared with the child processes

    class Body(httpx.SyncByteStream):           # as it comes from a network: not read nor decompressed before the fetcher does it
        def __init__(self, pieces):
            self.pieces = pieces

        def __iter__(self):
            yield from self.pieces

    def handler(request):
        u = str(request.url)
        os.write(asked.fileno(), u.encode() + b"\n")
        if request.headers["accept-encoding"] != "gzip":
            raise AssertionError("a compression the fetcher does not read is asked for")
        a = answers.get(u) or arrivals[u]
        st, headers, body = a() if callable(a) else a
        end = {"transfer-encoding": "chunked"} if callable(body) else {"content-length": str(len(body))}
        return httpx.Response(st, headers={k: v for k, v in {**end, **headers}.items() if v is not None},
                              stream=Body(body() if callable(body) else [body]))
    real, mem = fe.httpx, fe.MAX_MEM
    def client(**k):
        if k.get("timeout") is not fe.TIMEOUT:
            raise AssertionError("the client does not use the timeouts")
        return httpx.Client(transport=httpx.MockTransport(handler), **k)
    fe.httpx = types.SimpleNamespace(Client=client, URL=httpx.URL, InvalidURL=httpx.InvalidURL)
    fe.MAX_MEM = mem + int(Path("/proc/self/statm").read_text().split()[0]) * resource.getpagesize()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "request.json").write_text(json.dumps({"urls": list(answers)}))
            (d / "depot").mkdir()
            for f, t in depot.items():
                (d / "depot" / f).write_text(t)
            for u, t in before.items():
                (d / fe.name_of(u)).write_text(t)
            code = fe.main(tmp)
            log = d / "fetch_log.json"
            return code, {r["url"]: r for r in json.loads(log.read_text())} if log.exists() else {}, \
                {f.name: f.read_text() for f in d.iterdir() if f.is_file()}, (asked.seek(0), asked.read().decode().split())[1]
    finally:
        fe.httpx, fe.MAX_MEM = real, mem


def limits(fe) -> list:
    """The hostile answers, each before an ordinary page: one named row each, their text read before kept, and the last page read. The
    limits are lowered here so the run is short; the real ones are checked against the workflow's ten minutes. A failure returns at
    once, and every slow answer ends by itself: the mutation test stays short."""
    import httpx
    import moisson
    bad, www, H, P = [], "https://www.parcoursup.gouv.fr/", {"content-type": "text/html; charset=utf-8"}, {"content-type": "application/pdf"}
    urls = json.loads((DIR / "request.json").read_text())["urls"]
    connect = getattr(fe.TIMEOUT, "connect", None) or 999
    job = 60 * int(re.search(r"timeout-minutes: (\d+)", (REPO / ".github" / "workflows" / "suptracker-aides.yml").read_text()).group(1))
    if not 4 * fe.MAX_URL_S <= fe.MAX_RUN_S <= job - 180 or len(urls) * connect > fe.MAX_RUN_S:
        bad.append("the run's time leaves under 3 minutes to the workflow, or is spent by a few slow addresses or by silent hosts")
    if len(urls) * 2 * fe.MAX_KEPT > moisson.MAX_TOTAL or 2 * fe.MAX_KEPT > moisson.MAX_FICHIER or fe.MAX_KEPT < 1_000_000:
        bad.append("what is kept could pass moisson.py's own limits, or a real page would not be kept")
    if fe.MAX_BYTES < 10_000_000 or not 100 <= fe.MAX_PAGES <= 1000 or not 10 * fe.MAX_BYTES <= fe.MAX_MEM <= 4_000_000_000:
        bad.append("a limit is too low for a real presentation, or too high for the workflow's machine")
    here, seen = os.getpid(), tempfile.TemporaryFile()          # `seen` is shared with the child processes: a byte for each piece sent
    page = lambda charset, body: (200, {"content-type": "text/html; charset=" + charset}, body)  # noqa: E731

    def pieces(n, size, wait=0.0):
        def gen():
            for _ in range(n):
                os.write(seen.fileno(), b".")
                time.sleep(wait)
                yield b"a" * size
        return gen

    def silent():
        raise httpx.ConnectTimeout("silent host")

    def late():
        time.sleep(8)
        return 200, H, b"<p>Trop tard.</p>"

    def killed():                               # as when the system stops a process for its memory; never this one
        if os.getpid() != here:
            os.kill(os.getpid(), signal.SIGKILL)
        raise RuntimeError("read outside a child process")
    apres = {"apres.pdf": ((200, P, small_pdf(["Texte officiel"])), 200), "apres": ((200, H, b"<p>Texte officiel.</p>"), 200)}

    def case(want: dict, url_s: float, run_s: float = 600) -> bool:
        fe.MAX_URL_S, fe.MAX_RUN_S = url_s, run_s
        code, log, files, _ = fake_run(fe, {www + k: a for k, (a, _) in want.items()}, {www + "suite": (200, H, b"<p>La suite.</p>")}, {},
                                    {www + k: "Texte lu avant.\n" for k in want})
        if code != 0 or len(log) != len(want):
            bad.append(f"limits: the run stopped, code {code}, {len(log)} rows for {len(want)}")
            return False
        for k, (_, status) in want.items():
            got, text = log[www + k].get("status"), files[fe.name_of(www + k)]
            if isinstance(status, str):
                ok = str(got).startswith(status) and text == "Texte lu avant.\n" and "file" not in log[www + k]
            else:
                ok = got == 200 and text != "Texte lu avant.\n" and (status == 200 or text == status[1])
            if not ok:
                bad.append(f"limits: {k}: {got!r}")
        return not bad
    fe.MAX_BYTES, fe.MAX_PAGES, fe.MAX_KEPT, fe.MAX_MEM = 3_000_000, 4, 1000, 200_000_000
    if bad or not case({
            "gros": ((200, H, pieces(12, 1_000_000)), "refused: body over 3000000 bytes"),
            "renvoi": ((302, {"location": www + "suite"}, pieces(12, 1_000_000)), 200),
            "boucle": ((302, {"location": www + "boucle"}, b""), "refused: over 5 redirects"),
            "muet": (silent, "error ConnectTimeout"), "tue": (killed, "error reader stopped (code -9)"),
            "hex": (page("hex", b"<p>ab</p>"), "error "), "idna": (page("idna", b"<p>\xff</p>"), "error "),
            "moitie": (page("utf-7", b"<p>demi a+2AA-b</p>"), (200, "demi a?b\n")),
            "moitie-lien": (page("unicode_escape", b'<p>demi a\\ud800b</p><a href="/x">\\udfff</a>'), (200, "demi a?b\n?\n")),
            "bavard": ((200, H, b"<p>" + b"mot " * 400 + b"</p>"), "refused: text over 1000 bytes"),
            "bavard.pdf": ((200, P, small_pdf(["mot " * 100] * 3)), "refused: text over 1000 bytes"),
            "liens": ((200, H, b"".join(b'<a href="/%d">x</a>' % i for i in range(40))), "refused: text over 1000 bytes"),
            "epais.pdf": ((200, P, small_pdf(["x"] * 5)), "refused: PDF of 5 pages, over 4"), **apres}, 30):
        return bad
    if (n := seen.seek(0, 2)) > 5:
        return bad + [f"limits: {n} pieces of a big body, or of a redirect's body, were read"]
    # out of time: the page read is written, the address in progress is stopped, the next one is not asked for
    if not case({"avant": apres["apres"], "lent": ((200, H, pieces(12, 10, 0.4)), "error too long: over "),
                 "jamais": ((200, H, b"<p>Pas demande.</p>"), "error not asked: the run took over 3 s")}, 30, 3):
        return bad
    if not case({"enorme.pdf": ((200, P, small_pdf([raw_page(b" ", 300_000_000)])), "error PdfminerException"), **apres}, 15):
        return bad
    for k, a in (("lent", (200, H, pieces(12, 10, 0.4))), ("debut", late), ("balises", (200, H, b"<script" * 25_000)),
                 ("lourd.pdf", (200, P, small_pdf([raw_page(b"q Q ", 1_200_000)])))):
        if not case({k: (a, "error too long: over 2 s"), **apres}, 2):
            return bad
    return bad


@check("AI10 the fetcher on a fake network: an official PDF read, a false or damaged one refused, no address elsewhere requested, a good text never replaced by a bad answer, no answer ends or hangs the run")
def ai10(c: Ctx):
    fe, bad = c.mod("fetch"), []
    www, sso = "https://www.parcoursup.gouv.fr/", "https://dossier.parcoursup.fr/Candidat/authentification"
    pdf, page_ok = small_pdf(["Première page officielle", "Deuxième page"]), "<p>Texte officiel.</p>".encode()
    P = {"content-type": "application/pdf"}
    H = {"content-type": "text/html; charset=utf-8"}
    to = lambda u: (302, {"location": u}, b"")  # noqa: E731
    locked = pdf.replace(b"/Root 1 0 R", b"/Root 1 0 R /Encrypt << /Filter /Standard /V 1 /R 2 /O (" + b"a" * 32 + b") /U (" + b"b" * 32 + b") /P -4 >> /ID [(a) (a)]")
    copy_of = lambda k, t="Copie gardée.": f'<html><head><link rel="canonical" href="{www}{k}"></head><body><p>{t}</p></body></html>'  # noqa: E731
    saved, sp, gz = copy_of("faq/x"), "https://www.service-public.gouv.fr/", {**H, "content-encoding": "gzip"}
    zipped = gzip.compress(page_ok)
    answers = {
        www + "a.pdf": (200, P, pdf), www + "sans-extension": (200, P, pdf), www + "page.pdf": (200, H, b"<p>Connectez-vous</p>"),
        www + "menteur.pdf": (200, P, b"<p>Connectez-vous</p>"), www + "abime.pdf": (200, P, b"%PDF-1.4 reste perdu"),
        www + "verrou.pdf": (200, P, locked), www + "images.pdf": (200, P, small_pdf(["", ""])), www + "absent.pdf": (404, H, b"non"),
        www + "court.pdf": to("https://parcoursup.gouv.fr/court.pdf"), www + "session.pdf": to(sso), www + "faq/x": to(sso), www + "faq/y": to(sso),
        www + "faux.pdf": to("https://parcoursup.gouv.fr.example.com/x.pdf"), www + "clair.pdf": to("http://parcoursup.gouv.fr/x.pdf"),
        sp + "z": to("https://parcoursup.gouv.fr/z"), sp + "ok": (200, H, page_ok),
        # an answer that must not replace the text kept (15 characters), and those that may
        www + "vide": (200, H, b""), www + "script": (200, H, b"<html><script>defi()</script></html>"), www + "image": (200, {"content-type": "image/png"}, page_ok),
        www + "sans-type": (200, {}, page_ok), www + "br": (200, {**H, "content-encoding": "br"}, page_ok),
        www + "coupe": (200, gz, gzip.compress(page_ok * 50)[:-12]), www + "gz-abime": (200, gz, page_ok), www + "sans-fin": (200, {**H, "content-length": None}, page_ok),
        www + "raccourci": (200, H, b"<p>Sept ca</p>"), www + "moitie": (200, H, b"<p>Huit car</p>"), www + "gz": (200, gz, zipped),
        www + "gz-ferme": (200, {**gz, "content-length": None}, zipped), sp + "raccourci": (200, H, b"<p>Sept ca</p>"), sp + "vide": (200, H, b""),
        # chains: each address is checked before it is asked for
        www + "faq/retour": to(sso + "?r=1"), www + "faq/ticket": to(sso + "?r=2"), www + "interne": to("http://169.254.169.254/latest"),
        www + "faq/accueil": to(www), www + "faq/dossier/page": to(www + "faq"), www + "faq/session": to("https://parcoursup.gouv.fr/authentification"), www + "deplacee": to(www + "nouvelle"),
        "https://cvec.etudiant.gouv.fr/": to(sp),
        # the owner's copy: after a refusal only, and never an empty one
        www + "faq/403": (403, H, b"non"), www + "faq/503": (503, H, b"panne"), www + "faq/copie-vide": (403, H, b"non")}
    ends = {"https://parcoursup.gouv.fr/court.pdf": (200, P, pdf), sso: (200, H, b"<p>Connexion candidat</p>"), "https://parcoursup.gouv.fr.example.com/x.pdf": (200, P, pdf),
            "http://parcoursup.gouv.fr/x.pdf": (200, P, pdf), "https://parcoursup.gouv.fr/z": (200, H, page_ok), sso + "?r=1": to(www + "nouvelle"),
            sso + "?r=2": to(www + "faq/ticket?ticket=ST-1"), www + "faq/ticket?ticket=ST-1": (200, H, page_ok), "http://169.254.169.254/latest": to(www + "nouvelle"),
            www: (200, H, page_ok), "https://parcoursup.gouv.fr/authentification": (200, H, b"<p>Connectez-vous</p>"), www + "nouvelle": (200, H, page_ok), sp: (200, H, page_ok)}
    copies = {"copie.html": saved, "403.html": copy_of("faq/403"), "503.html": copy_of("faq/503"), "vide.html": copy_of("faq/copie-vide", "")}
    code, log, files, asked = fake_run(fe, answers, ends, copies, {u: "Texte lu avant.\n" for u in answers if u.startswith(www)})
    if code != 0 or len(log) != len(answers):
        return False, f"the run stopped: code {code}, {len(log)} rows for {len(answers)} pages"
    want_pdf = "--- page 1 ---\nPremière page officielle\n\n--- page 2 ---\nDeuxième page\n"
    for u in (www + "a.pdf", www + "sans-extension", www + "court.pdf"):
        r = log[u]
        if r.get("status") != 200 or r.get("kind") != "pdf" or r.get("pages") != 2 or files[fe.name_of(u)] != want_pdf:
            bad.append(f"{u}: PDF not read ({r}, {files[fe.name_of(u)]!r})")
    refused = {"page.pdf": "refused: not a PDF", "menteur.pdf": "refused: not a PDF", "abime.pdf": "error Pdf", "verrou.pdf": "error Pdf",
               "images.pdf": "error PDF without text", "session.pdf": "refused: redirected to dossier.parcoursup.fr",
               "faq/y": "refused: redirected to dossier.parcoursup.fr", "faux.pdf": "refused: redirected to parcoursup.gouv.fr.example.com",
               "clair.pdf": "refused: redirected to parcoursup.gouv.fr", "vide": "error page without text", "script": "error page without text",
               "image": "refused: neither a web page nor a PDF", "sans-type": "refused: neither a web page nor a PDF", "br": "refused: a compression not asked for",
               "coupe": "refused: incomplete answer", "gz-abime": "refused: damaged compression", "sans-fin": "refused: nothing says where the answer ends",
               "raccourci": f"refused: 7 characters, under half of the 15 kept (delete {fe.name_of(www + 'raccourci')} to accept)",
               "faq/retour": "refused: redirected to dossier.parcoursup.fr", "faq/ticket": "refused: redirected to dossier.parcoursup.fr",
               "interne": "refused: redirected to 169.254.169.254", "faq/accueil": "refused: redirected to www.parcoursup.gouv.fr (home page)",
               "faq/dossier/page": "refused: redirected to www.parcoursup.gouv.fr (home page)",
               "faq/session": "refused: redirected to parcoursup.gouv.fr", "faq/503": "503", "faq/copie-vide": "error page without text"}
    for k, start in refused.items():
        r = log[www + k]
        if not str(r.get("status")).startswith(start) or "file" in r or "stopped" in str(r.get("status")):
            bad.append(f"{k}: {r}")
        if files[fe.name_of(www + k)] != "Texte lu avant.\n":
            bad.append(f"{k}: the text read before was replaced")
    if log[www + "absent.pdf"].get("status") != 404 or files[fe.name_of(www + "absent.pdf")] != "Texte lu avant.\n":
        bad.append("a missing PDF is not said")
    if not str(log[sp + "z"]["status"]).startswith("refused: redirected"):
        bad.append("another official site may redirect to Parcoursup")
    for u, t in ((www + "moitie", "Huit car\n"), (www + "gz", "Texte officiel.\n"), (www + "gz-ferme", "Texte officiel.\n"), (www + "deplacee", "Texte officiel.\n"),
                 ("https://cvec.etudiant.gouv.fr/", "Texte officiel.\n"), (sp + "raccourci", "Sept ca\n"), (www + "faq/403", "Copie gardée.\n")):
        if log[u].get("status") != 200 or files.get(fe.name_of(u)) != t:         # sp + "raccourci": no text kept any more, so it is accepted
            bad.append(f"{u}: a good answer is not kept ({log[u]})")
    if log[sp + "vide"].get("status") != "error page without text" or fe.name_of(sp + "vide") in files:
        bad.append("an empty page is written as a first text")
    if log[www + "faq/403"].get("live_status") != 403:
        bad.append("the copy read after a 403 does not say so")
    if elsewhere := [u for u in asked if not (u in answers or u in (www + "nouvelle", sp, "https://parcoursup.gouv.fr/court.pdf"))]:
        bad.append(f"addresses requested that had to be refused first: {elsewhere}")
    r = log[www + "faq/x"]
    if (r.get("status"), r.get("via"), r.get("live_status")) != (200, "depot", "redirected to dossier.parcoursup.fr") or files[fe.name_of(www + "faq/x")] != fe.page_text(saved):
        bad.append(f"the owner's copy of a redirected page is not used: {r}")
    if any("Connexion candidat" in t or "Connectez-vous" in t for t in files.values()):
        bad.append("a sign-in page was kept as an official text")
    if any(f.endswith(".pdf") for f in files):
        bad.append("the PDF itself is kept")
    if fe.PARCOURSUP_REDIRECT != "https://parcoursup.gouv.fr/" or not (REPO / ".github" / "workflows" / "suptracker-aides.yml").read_text().count("pip install --require-hashes -r requirements-pipeline.lock"):
        bad.append("the redirect named, or the pinned library of the workflow")
    if not re.search(r"^pdfplumber==[\d.]+ ", (ROOT / "requirements-pipeline.lock").read_text(), re.M):
        bad.append("pdfplumber is not pinned for the workflow")
    names = [fe.name_of(u) for u in json.loads((DIR / "request.json").read_text())["urls"]]
    if len(set(names)) != len(names):
        bad.append("two requested pages share one file")
    bad = bad or limits(fe)                    # slow on purpose (answers read until their time is up): only when the rest holds
    return not bad, f"{len(answers)} answers; {bad[:4]}"


# ---------------------------------------------------------------- AI8

SOURCE_MUTANTS = [
    ("js", "the DSE always in the past (sprint 1)", "  return fin && fin < today", "  return true", "AI9"),
    ("js", "the DSE never in the past (sprint 1)", "  return fin && fin < today", "  return false && fin", "AI9"),
    ("js", "the first date read instead of the last", "  const m = all[all.length - 1];", "  const m = all[0];", "AI9"),
    ("js", "the DSE sentence unescaped", "${esc(dseDemande(b.annee, b.demande, new Date()))}", "${dseDemande(b.annee, b.demande, new Date())}", "AI9"),
    ("ai", "a row of the table skipped", "        if L[i] == ECHELONS[len(rows)] and", "        if L[i] in ECHELONS and L[i] != \"3\" and", "AI1"),
    ("ai", "monthly = annual / 12", '        r["mensuel"] = round(r["annuel"] / n, 2)', '        r["mensuel"] = round(r["annuel"] / 12, 2)', "AI1"),
    ("ai", "increasing order not checked", 'any(a["annuel"] >= b["annuel"] for a, b in zip(rows, rows[1:]))', "False", "AI2"),
    ("ai", "mérite product not checked", "    if n * par != montant:\n        return None", "", "AI2"),
    ("ai", "mobility amounts not compared", 'or a.group(1) != b.group(1)', "", "AI2"),
    ("ai", "simulator on any host", r'and re.match(r"https://(www\.)?[a-z.-]+\.(gouv\.fr|fr)/", url)', "", "AI2"),
    ("ai", "exemption for any public fee", "    return True if frais == 0 or frais in set(tarifs or ()) else None", "    return True", "AI3"),
    ("ai", "exemption for private establishments", '    if frais is None or statut != "public":', "    if frais is None:", "AI3"),
    ("ai", "CVEC counted for boursiers", '"min": _arrondi(MOIS_PAR_AN * m["min"] + frais)', '"min": _arrondi(MOIS_PAR_AN * m["min"] + frais + 105)', "AI3"),
    ("ai", "IFSI gets the Crous table", "    if fili in SANITAIRE_SOCIAL:", "    if fili in ():", "AI3"),
    ("ai", "overseas majoration dropped", "        if out[\"outre_mer\"]:\n            maj", "        if False:\n            maj", "AI3"),
    ("js", "lycée aids unfolded outside terminale", "${reo && (merite || mobilite) ? `<details", "${false && (merite || mobilite) ? `<details", "AI4"),
    ("js", "condition unescaped", "a.merite.conditions.map((c) => `<li>${esc(c)}</li>`)", "a.merite.conditions.map((c) => `<li>${c}</li>`)", "AI4"),
    ("js", "académie unescaped", "pas la vôtre (${esc(acadLabel(p.academie))})", "pas la vôtre (${p.academie})", "AI4"),
    ("js", "boursier year not labelled", '${estimTag("même calcul que ci-dessus, sans ce dont les boursiers sont exonérés ; la bourse n\'est pas déduite")}', "", "AI4"),
    ("js", "unsafe link kept", "  const lien = (url, texte) => /^https:\\/\\/[a-z0-9.-]+\\.gouv\\.fr\\//.test(url || \"\") ? ", "  const lien = (url, texte) => url ? ", "AI4"),
    ("ai", "the tariff table cut short", '        if x in ("Transfert d\'inscription", "Règlement", "Exonération des droits d\'inscription"):',
     '        if len(x) > 120 or x in ("Transfert d\'inscription",):', "AI1"),
    ("js", "profile sent to the site", "  const p = bacProfile(), hints = [];", "  const p = bacProfile(), hints = []; api(\"/api/aides?academie=\" + ((bacProfile() || {}).academie || \"\"));", "AI4"),
    ("js", "IdF complement for every bac", 'p.serie === "bp" && idf.includes(p.academie)', "idf.includes(p.academie)", "AI4"),
    ("vie", "CVEC typed differently", '"montant": 105, "annee": "2026-2027"', '"montant": 103, "annee": "2026-2027"', "AI5"),
    ("vie", "meal link reverted", '"url": "https://www.etudiant.gouv.fr/fr/comment-beneficier-du-repas-crous-1-eu-3123"', '"url": "https://www.etudiant.gouv.fr/fr/se-restaurer"', "AI5"),
    ("build", "aids not built", "        aides.build(con)", "        pass", "AI7"),
    ("ai", "a fetched page waits too", 'EN_ATTENTE = {"ifsi_fpc": ', 'EN_ATTENTE = {"bourse": "x", "ifsi_fpc": ', "AI1"),
    ("ai", "a waiting page that arrived is not read", '            audit.append(f"{key}: waiting ({EN_ATTENTE[key]})" if key in EN_ATTENTE else f"{key}: page not fetched")\n            continue',
     '            audit.append(f"{key}: waiting ({EN_ATTENTE[key]})" if key in EN_ATTENTE else f"{key}: page not fetched")\n            continue\n        if key in EN_ATTENTE:\n            out[key] = None\n            continue', "AI2"),
    ("fetch", "owner copy of any page", "        if canonical(html) != url or not url.startswith(ALLOWED):", "        if not url.startswith(ALLOWED):", "AI2"),
    ("fetch", "owner copy of any host", "        if canonical(html) != url or not url.startswith(ALLOWED):", "        if canonical(html) != url:", "AI2"),
    ("fetch", "any host fetched", '    "https://www.messervices.etudiant.gouv.fr/")', '    "https://www.messervices.etudiant.gouv.fr/", "https://example.com/")', "AI2"),
    ("fetch", "the sign-in host accepted", "(to.startswith(ALLOWED) and", '(to.startswith(ALLOWED + ("https://dossier.parcoursup.fr/",)) and', "AI10"),
    ("fetch", "any redirect accepted", "        if not redirect_ok(url, str(req.url)):", "        if False:", "AI10"),
    ("fetch", "only the last address of a chain checked", "            return r\n        r.close()\n        req = r.next_request\n        if not redirect_ok(url, str(req.url)):",
     "            if redirect_ok(url, str(r.url)):\n                return r\n        r.close()\n        req = r.next_request or r.request\n        if r.next_request is None:", "AI10"),
    ("fetch", "the named redirect to any page, from any site", "to == url.replace(PARCOURSUP, PARCOURSUP_REDIRECT, 1)", "to.startswith(PARCOURSUP_REDIRECT)", "AI10"),
    ("fetch", "the named redirect refused", "to == url.replace(PARCOURSUP, PARCOURSUP_REDIRECT, 1) or ", "", "AI10"),
    ("fetch", "a home page kept as the page", " and not above(url, to))", ")", "AI10"),
    ("fetch", "a page without text kept", '    if not text.strip():\n        return "error page', '    if False:\n        return "error page', "AI10"),
    ("fetch", "a text far shorter kept", "    if 2 * len(text.strip()) < old:", "    if False:", "AI10"),
    ("fetch", "any shorter text refused", "    if 2 * len(text.strip()) < old:", "    if len(text.strip()) < old:", "AI10"),
    ("fetch", "how to accept a shorter page not said", " (delete {kept.name} to accept)", "", "AI10"),
    ("fetch", "any type of content read", '    if not re.match(r"(text/html|', '    if False and not re.match(r"(text/html|', "AI10"),
    ("fetch", "a compressed answer cut short read", "    if gz and (not gz.eof or gz.unused_data):", "    if False:", "AI10"),
    ("fetch", "an answer without an announced end read", '    if not gz and "content-length" not in', '    if False and "content-length" not in', "AI10"),
    ("fetch", "any compression read as text", '    if coding not in ("", "identity", "gzip"):', "    if False:", "AI10"),
    ("fetch", "a compression asked for and not read", '"Accept-Encoding": "gzip"', '"Accept-Encoding": "gzip, br"', "AI10"),
    ("fetch", "the owner's copy read after a passing failure", "(r.status_code == 403 and depot_answer(d, url, 403))", "depot_answer(d, url, r.status_code)", "AI10"),
    ("fetch", "a web page kept as a PDF", '    if not content.startswith(b"%PDF"):\n        raise Limit("refused: not a PDF")\n', "", "AI10"),
    ("fetch", "a .pdf address read as a page", ' or httpx.URL(url).path.lower().endswith(".pdf"):', ":", "AI10"),
    ("fetch", "a PDF read as a web page", '    if content.startswith(b"%PDF") or httpx.URL(url).path.lower().endswith(".pdf"):', "    if False:", "AI10"),
    ("fetch", "a PDF of images read as empty", '    if not re.sub(r"--- page \\d+ ---", "", text).strip():', "    if False:", "AI10"),
    ("fetch", "the first page only", "        for p in pdf.pages:", "        for p in pdf.pages[:1]:", "AI10"),
    ("fetch", "owner copy forgotten on a redirect", "return depot_answer(d, url, str(e)) or {", "return {", "AI10"),
    ("fetch", "a failure replaces the text read before", '    if row["status"] == 200:\n        (d / name_of(url)).write_text(text)\n',
     '    (d / name_of(url)).write_text(text or "")\n    if row["status"] == 200:\n', "AI10"),
    ("fetch", "no limit on the body's size", "        if len(out) > MAX_BYTES:", "        if False:", "AI10"),
    ("fetch", "the body of a redirect read", "stream=True, follow_redirects=False", "stream=True, follow_redirects=True", "AI10"),
    ("fetch", "a silent host waited for a minute", "connect=8)", "connect=60)", "AI10"),
    ("fetch", "the timeouts not used", "httpx.Client(timeout=TIMEOUT,", "httpx.Client(timeout=30,", "AI10"),
    ("fetch", "no limit on the pages of a PDF", "        if len(pdf.pages) > MAX_PAGES:", "        if False:", "AI10"),
    ("fetch", "no limit on the text kept", "    if len(raw) > MAX_KEPT:", "    if False:", "AI10"),
    ("fetch", "no limit on the memory", "    resource.setrlimit(resource.RLIMIT_AS, (MAX_MEM, MAX_MEM))\n", "", "AI10"),
    ("fetch", "no limit on the time of an address", "        p.join(seconds)\n", "        p.join()\n", "AI10"),
    ("fetch", "the time of the run forgotten by an address", "min(MAX_URL_S, left)", "MAX_URL_S", "AI10"),
    ("fetch", "an address asked for past the run's time", "        elif left <= 0:", "        elif False:", "AI10"),
    ("fetch", "a run longer than the workflow", "MAX_RUN_S = 420 ", "MAX_RUN_S = 570 ", "AI10"),
    ("fetch", "one address takes the whole run", "MAX_URL_S, MAX_MEM = 90,", "MAX_URL_S, MAX_MEM = 400,", "AI10"),
    ("fetch", "only the network's errors named", "    except Exception as e:  # noqa: BLE001", "    except httpx.InvalidURL as e:  # noqa: BLE001", "AI10"),
    ("fetch", "half a character stops the reader", '.encode("utf-8", "replace")', '.encode("utf-8")', "AI10"),
    ("fetch", "a reader that dies stops the run", "        if p.exitcode != 0:", "        if False:", "AI10"),
]


# ---------------------------------------------------------------- AI9
# Sprint 1 (owner, 2026-11-29): the official page prints the window of ITS year (« le 1er mars et le 31 mai 2026 »): read in
# November 2026 the sentence said « se faisait » with no word on the next year (the testers: « au passé »). The tense now follows the
# last date printed; past it, the sentence says the next dates are not published yet; never a date typed or guessed.
OWN_MOIS = {m: i + 1 for i, m in enumerate(("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
                                             "octobre", "novembre", "décembre"))}
DSE_CASES = [  # (window, today y-m-d, expected past)
    ("le 1er mars et le 31 mai 2026", (2026, 11, 29), True), ("le 1er mars et le 31 mai 2027", (2026, 11, 29), False),
    ("le 1er mars et le 31 mai 2026", (2026, 5, 31), False), ("le 1er mars et le 31 mai 2026", (2026, 6, 1), True),
    ("du 15 décembre 2026 au 31 mai 2027", (2027, 1, 10), False), ("texte sans date", (2026, 11, 29), False)]


def own_dse_past(window: str, today: tuple) -> bool:
    dates = re.findall(r"(\d{1,2})(?:er)? (" + "|".join(OWN_MOIS) + r") (\d{4})", window)
    if not dates:
        return False
    d, m, y = dates[-1]
    return (int(y), OWN_MOIS[m], int(d)) < today


@check("AI9 DSE window (sprint 1): the tense follows the last date the official page prints; past it, the next dates are said unpublished")
def ai9(c: Ctx):
    names = ("FR_MOIS", "frDerniereDate", "dseDemande")
    if not all(top(c.js, n) for n in names):
        return False, "a helper is missing from app.js"
    prog = "\n".join(top(c.js, n) for n in names) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      process.stdout.write(JSON.stringify(D.map(([w, t]) => dseDemande("2026-2027", w, new Date(t[0], t[1] - 1, t[2], 12)))));"""
    out = node(prog, [[w, t] for w, t, _ in DSE_CASES])
    bad = []
    if out is not None:
        for (w, t, past), txt in zip(DSE_CASES, out):
            if own_dse_past(w, t) != past:
                bad.append(("own reading", w, t))
            said_past = "se faisait" in txt and "ne sont pas encore publiées" in txt
            if said_past != past or (not past and "se fait entre" not in txt) or w not in txt:
                bad.append((w, t, txt))
            if re.search(r"\b(20\d\d)\b", txt.replace(w, "").replace("2026-2027", "")):
                bad.append(("a year typed by the site", txt))
    body = top(c.js, "aidesCard")
    if "${esc(dseDemande(b.annee, b.demande, new Date()))}" not in body or "la demande se faisait entre ${esc(b.demande)}" in body:
        bad.append("the card does not read the tense from the date, or prints it unescaped")
    return not bad, f"{len(DSE_CASES)} windows; problems {bad[:3]}"


@check("AI8 mutation test: reading, rules, page, coherence and plumbing mutants each caught")
def ai8(c: Ctx):
    base_bad = [fn.check_name.split()[0] for fn in CHECKS if fn.check_name[:3] != "AI8" and not (c.held[fn] if fn in c.held else fn(c)[0])]
    if base_bad:
        return False, f"the unmutated code fails {base_bad}: mutants not counted"
    caught, missed = 0, []
    for kind, name, old, new, target in SOURCE_MUTANTS:
        m = copy.copy(c)
        src = c.js if kind == "js" else c.src[kind]
        if old not in src:
            missed.append(f"{name} (anchor gone)")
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
    return not missed, f"{caught}/{len(SOURCE_MUTANTS)} caught; missed {missed}"


def run(db: Path | None = None, real: bool = False) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real)
    out = []
    for fn in CHECKS:
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        c.held[fn] = ok
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--real", action="store_true", help="also check the committed warehouse")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = ap.parse_args(argv)
    res = run(db=a.db, real=a.real)
    for r in res:
        print(f"{'PASS' if r['ok'] else 'FAIL'} {r['check']} ({r['s']} s)\n     {r['detail']}")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
