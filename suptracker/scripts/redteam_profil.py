"""Red team of the harvest of the fiches' « selon mon profil » block (owner, 2026-12-10).

    python scripts/redteam_profil.py [--real] [--checks PR1,PR2]

The Parcoursup fiche publishes, per type of bac, the access rate of the lycéens of that bac, the terminale averages of those
who joined and their combinations of specialties. scripts/profil_parse.py reads a block, scripts/fiches_profil.py harvests
them into data/fiches/profil/. Nothing a student reads uses them yet: this red team guards the reading and the harvest.

  PR1 the reader against an INDEPENDENT reading (BeautifulSoup on the page's structure, its own word rules) of the frozen
      test set (data/fiches/profil/echantillon, 18 real blocks of 2026-12-10, every sentence shape seen)
  PR2 hostile and doctored pages: an error page, an empty answer, a block asked as another bac, a cut page, a rate that is not
      the truncated ratio, counts that contradict one another, two years, an unknown sentence, a fourth average band are all
      REJECTED with a reason; markup in a label never leaves the text reading
  PR3 the harvester on an in-memory site: a closed site writes nothing; « pas de bloc » is kept as such; a formation is never
      stored with a bac missing; a refused block keeps the stored rows; a NEW year adds its rows and keeps the older year's;
      the queue's order; the time budget; only the fiches' hosts are asked, with the shared generic User-Agent
  PR4 the stored harvest (when there is one): every row re-checked by its own rules (counts, truncated rate, bands, pairs,
      one row per code x year x bac, three bacs per code x year); with --real and the warehouse, the share of rows whose
      candidates equal the ministry's published count for that bac and campaign is MEASURED and printed
  PR5 wiring: the workflow's « profil » mode and its commit through git_push_retry.sh, the folder out of the Vercel bundle,
      the data fingerprint and the package agree (both read the files, or neither), the source register, no e-mail address
      or phone number in the frozen pages
  PR6 mutation test: each seeded bug of the reader and of the harvester (built in memory) is caught by PR1-PR3
  PR7 docs: README section, CLAUDE.md rule, test file and its CI duration
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import tempfile
import time
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)

SAMPLES = ROOT / "data" / "fiches" / "profil" / "echantillon"
STORE = ROOT / "data" / "fiches" / "profil"
CHECKS = []
MIN_ACCORD = 0.70      # share of stored rows whose candidates equal the ministry's published count (measured 82-90 %)


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(name: str, src: str | None = None):
    """A module of scripts/ built IN MEMORY from its source (or a doctored copy of it): never a file written."""
    text = (ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8") if src is None else src
    mod = types.ModuleType(f"rt_{name}")
    mod.__file__ = str(ROOT / "scripts" / f"{name}.py")
    exec(compile(text, mod.__file__, "exec"), mod.__dict__)  # noqa: S102
    return mod


def samples() -> dict:
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(SAMPLES.glob("*.html"))}


# ------------------------------------------------------------------ PR1 independent reading
WORDS = {"aucun": 0, "un": 1}
FEM = {1: "générale", 2: "technologique", 3: "professionnelle"}


def independent(page: str, bac: int) -> dict | None:
    """Another reading of a block, from the page's STRUCTURE: None when it is not a block of that bac."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(page, "html.parser")
    for t in soup(["script", "style", "dialog"]):
        t.decompose()
    flat = re.sub(r"\s+", " ", soup.get_text(" ")).replace("\u2019", "'")
    if f"Aucun lycéen de terminale {FEM[bac]} n'a confirmé de vœu" in flat:
        return {"vide": True}
    root = soup.find("div", class_="pca-chiffres-type-bac")
    if root is None or root.get("data-type-bac") != str(bac):
        return None
    cells = soup.find_all("div", class_="pca-timeline-cadre-texte")
    if len(cells) != 3:
        return None
    nums = []
    for c in cells:
        s = re.sub(r"\s+", " ", c.get_text(" ")).strip()
        m = re.match(r"(\d+)\b", s)
        nums.append(int(m.group(1)) if m else WORDS[s.split()[0].lower()])
    badge = [re.sub(r"\s+", " ", b.get_text(" ")) for b in cells[1].find_all("span", class_="fr-badge")]
    taux = [int(re.search(r"(\d+) %", b).group(1)) for b in badge if "taux d'accès" in b]
    title = soup.find("div", class_="pca-infographie").find(re.compile(r"^h[3-6]$"))   # h4 or h5 from fiche to fiche
    year = int(re.search(r"en (\d{4})", title.get_text(" ")).group(1))
    moy = []
    for li in soup.find_all("li"):
        s = re.sub(r"\s+", " ", li.get_text(" ")).strip()
        if "sur 10" in s and li.find("span", class_="pca-badge-custom"):
            a, z = re.findall(r"\d+(?:,\d+)?", li.find("span", class_="pca-badge-custom").get_text(" "))
            moy.append((int(s.split()[0]), float(a.replace(",", ".")), float(z.replace(",", "."))))
    combos = []
    ul = soup.find("ul", id="eds-doublette")
    for li in ul.find_all("li", recursive=False) if ul else []:
        ab = [re.sub(r"\s+", " ", a.get_text(" ")).strip() for a in li.find_all("div", class_="pca-liste-combinaisons-item")]
        ab = [x for x in ab if not (x.endswith("%") and x.split()[0] == "soit")]   # 2027 map: each pair's share of the joined
        combos.append(ab or [re.sub(r"\s+", " ", li.get_text(" ")).strip()])
    yrs = re.findall(r"(?:Calculé à partir des données des|Parmi les élèves qui ont intégré cette formation les) (\d) "
                     r"dernières années|(de l'année précédente|l'année dernière)", flat)
    base = (int(yrs[0][0]) if yrs[0][0] else 1) if yrs and (moy or combos) else None
    return {"vide": False, "annee": year, "candidats": nums[0], "propositions": nums[1], "integres": nums[2],
            "taux": taux[0] if taux else None, "moyennes": moy or None, "combinaisons": combos, "base_ans": base,
            "secteur": "issus du secteur géographique de référence" in flat, "simulateur": "Calculer le résultat" in flat}


def compare(P, pages: dict) -> list[str]:
    bad = []
    for name, page in pages.items():
        bac = int(name.rsplit("_", 1)[1])
        got, ref = P.parse(page, bac), independent(page, bac)
        if ref is None:
            if got["ok"]:
                bad.append(f"{name}: accepted, not a block")
            continue
        if not got["ok"]:
            bad.append(f"{name}: rejected ({got['reason']})")
            continue
        for k, v in ref.items():
            g = got[k]
            if k == "moyennes" and g is not None:
                g = [tuple(x) for x in g]
            if g != v:
                bad.append(f"{name}.{k}: {g!r} != {v!r}")
    return bad


@check("PR1 the reader equals an independent reading of the frozen blocks")
def pr1(c):
    pages = samples()
    if len(pages) < 18:
        return False, f"{len(pages)} frozen blocks, 18 expected"
    bad = compare(c.P, pages)
    shapes = {(r["tous_classes"], r["taux"] is None, bool(r["moyennes"]), r["vide"]) for n, p in pages.items()
              if (r := c.P.parse(p, int(n[-1])))["ok"]}
    if len(shapes) < 7:
        bad.append(f"only {len(shapes)} shapes covered")
    return not bad, f"{len(pages)} blocks, {len(shapes)} shapes; " + "; ".join(bad[:6])


# ------------------------------------------------------------------ PR2 hostile and doctored pages
def doctored(pages: dict) -> list[tuple[str, str, int]]:
    """(name, page, bac) each of which MUST be rejected."""
    full, tech, un, y26 = pages["39124_1"], pages["3763_2"], pages["31595_1"], pages["3_1"]
    out = [("empty", "", 1), ("error page", "<!DOCTYPE html><html><head><title>Parcoursup</title></head><body></body></html>", 1),
           ("no block", pages["29985_1"], 1), ("another bac asked", full, 2), ("another bac asked (bt as bp)", tech, 3),
           ("cut page", full[: len(full) // 3], 1), ("not a string", None, 1), ("unknown bac", full, 4)]

    def sub(page, a, b, n=1):
        assert a in page, a
        return page.replace(a, b, n)
    out += [
        ("rate changed", sub(full, "taux d'accès de 85 %", "taux d'accès de 86 %"), 1),
        ("rate above 100", sub(full, "taux d'accès de 85 %", "taux d'accès de 185 %"), 1),
        ("candidates changed", sub(full, '<p class="pca-element-cle fr-mb-0">1477</p>', '<p class="pca-element-cle fr-mb-0">1000</p>'), 1),
        ("two years", sub(full, "pour les bacs généraux en 2025", "pour les bacs généraux en 2024"), 1),
        ("unknown sentence", sub(full, "ont choisi d'intégrer", "ont peut-être choisi d'intégrer"), 1),
        ("unknown ranked sentence", sub(full, "La <span class=\"fr-text--bold\">formation</span> a classé", "La <span class=\"fr-text--bold\">formation</span> a écarté"), 1),
        ("fourth band", sub(un, "<li>1 élève sur 10 avait entre", "<li>3 élèves sur 10 avaient entre <span>1 et 2</span> de moyenne générale</li><li>1 élève sur 10 avait entre"), 1),
        ("bands out of order", sub(un, ">12 et 14<", ">19 et 14<"), 1),
        ("average above 20", sub(un, "14 et 17,99", "14 et 27,99"), 1),
        ("unknown average line", sub(un, "avait entre", "aurait eu entre"), 1),
        ("more joined than proposals", sub(full, 'class="pca-element-cle fr-mb-0">60</p>', 'class="pca-element-cle fr-mb-0">2000</p>'), 1),
        ("refused do not add up", sub(full, "219 ont donc été refusés", "200 ont donc été refusés"), 1),
        ("an average line of another shape", sub(un, "<li>1 élève sur 10 avait entre", "<li>2 élèves sur 10 étaient ailleurs</li><li>1 élève sur 10 avait entre"), 1),
        ("empty block of another bac", sub(pages["35160_1"], "Lycéens bac général", "Lycéens bac technologique", 9), 1),
        ("unknown step 3", sub(full, "Quelles ont été les possibilités d'accès", "Quelles seront les possibilités d'accès"), 1),
        # the 2027 map's wording (campaign 2026): the weighting sentence names the block's own three campaigns
        ("weighting of other years", sub(y26, "que l'année 2025, qui", "que l'année 2023, qui", 9), 1),
        ("averages without their years", sub(y26, "Parmi les élèves qui ont intégré cette formation les 3 dernières années",
                                             "Parmi les élèves qui ont intégré cette formation récemment", 9), 1),
        ("four years", sub(y26, "Parmi les élèves qui ont intégré cette formation les 3 dernières années",
                           "Parmi les élèves qui ont intégré cette formation les 4 dernières années", 9), 1),
    ]
    return out


CLASSES = {"32051_1": (None, "sauf_diplome"), "39124_1": (1258, ""), "26985_1": (22, "oui"), "18844_2": (0, ""),
           "24468_3": (1, ""), "2356_1": (1, ""), "7680_1": (28, ""), "35926_3": (0, ""), "41087_3": (1, "")}


def hostile(P, pages: dict) -> list[str]:
    bad = []
    for name, page, bac in doctored(pages):
        try:
            r = P.parse(page, bac)
        except Exception as e:  # noqa: BLE001
            bad.append(f"{name}: crashed {type(e).__name__}")
            continue
        if r["ok"] or not r.get("reason"):
            bad.append(f"{name}: accepted")
    # markup inside a label stays text: the reading carries no tag
    evil = pages["3763_3"].replace("Logistique", "Logistique<script>alert(1)</script><img src=x onerror=1>")
    r = P.parse(evil, 3)
    if r["ok"] and any("<" in x or "alert" in x for it in r["combinaisons"] for x in it):
        bad.append("markup kept in a label")
    # the ranked count, read by hand on the pages (None: « tous les candidats (*) » leaves it unknown)
    for name, want in CLASSES.items():
        r = P.parse(pages[name], int(name[-1]))
        if not r["ok"] or (r["classes"], r["tous_classes"]) != want:
            bad.append(f"{name}: ranked {r.get('classes')!r}, {r.get('tous_classes')!r}")
    # the whole chain holds on every accepted block
    for name, page in pages.items():
        r = P.parse(page, int(name[-1]))
        if r["ok"] and not r["vide"]:
            top = r["candidats"] if r["classes"] is None else r["classes"]
            if not (0 <= r["integres"] <= r["propositions"] <= top <= r["candidats"]):
                bad.append(f"{name}: chain")
            if r["taux"] is not None and r["taux"] != 100 * r["propositions"] // r["candidats"]:
                bad.append(f"{name}: rate")
            if r["moyennes"] and sum(x[0] for x in r["moyennes"]) != 10:
                bad.append(f"{name}: bands do not add to 10")
    return bad


@check("PR2 hostile and doctored pages are rejected with a reason")
def pr2(c):
    bad = hostile(c.P, samples())
    return not bad, f"{len(doctored(samples()))} doctored pages; " + "; ".join(bad[:6])


# ------------------------------------------------------------------ PR3 the harvester on an in-memory site
class Resp:
    def __init__(self, status, text):
        self.status_code, self.text = status, text


class Site:
    """An in-memory Parcoursup: blocks[(code, bac)] = page | "sans" | "panne"; every call is recorded."""

    def __init__(self, blocks, closed=False, down=()):
        self.blocks, self.closed, self.calls, self.headers, self.down = blocks, closed, [], {}, set(down)

    def get(self, url, params=None):
        self.calls.append((url, dict(params or {})))
        if re.match(r"https://([^/]+)/", url).group(1) in self.down:     # a host closed between campaigns
            return Resp(404, "Not Found")
        if self.closed:
            return Resp(200, "<!DOCTYPE html><html><head><title>Parcoursup</title></head><body>maintenance</body></html>")
        v = self.blocks.get((params["g_ta_cod_ff_pca"], int(params["i_tc_cod_ff_pca"])), "sans")
        if v == "sans":
            return Resp(500, "\n\nCette action n'est pas possible pour le moment, veuillez réessayer ultérieurement.\n")
        if v == "panne":
            return Resp(503, "busy")
        if v == "erreur":
            return Resp(200, "<!DOCTYPE html><html><head><title>Parcoursup</title></head><body>erreur</body></html>")
        return Resp(200, v)


def site_blocks(pages: dict, year: str | None = None) -> dict:
    def y(p):
        return p if year is None else p.replace("en 2025", f"en {year}")
    return {("100", 1): y(pages["39124_1"]), ("100", 2): y(pages["3763_2"]), ("100", 3): y(pages["3763_3"]),
            ("200", 1): y(pages["26985_1"]), ("200", 2): y(pages["48363_2"]), ("200", 3): y(pages["35926_3"]),
            ("300", 1): y(pages["35160_1"]), ("300", 2): y(pages["8298_2"]), ("300", 3): y(pages["41087_3"])}


def rows_of(d: Path) -> list[dict]:
    p = d / "profil.csv"
    return list(csv.DictReader(open(p, encoding="utf-8"))) if p.exists() else []


def etat_of(d: Path) -> dict:
    p = d / "etat.csv"
    return {r["cod_aff_form"]: r for r in csv.DictReader(open(p, encoding="utf-8"))} if p.exists() else {}


def harvester(F, pages: dict) -> list[str]:
    bad = []
    F.WAIT = 0.0
    order = ["100", "200", "300", "400"]
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "profil"
        # closed site: nothing written
        res = F.harvest(Site({}, closed=True), order, d, 60, pause=0)
        if res["status"] != "closed" or (d / "etat.csv").exists() or (d / "profil.csv").exists():
            bad.append("closed site wrote files")
        # a site where no fiche has a block is not taken for an open one either
        res = F.harvest(Site({}), order, d, 60, pause=0)
        if res["status"] != "closed" or (d / "profil.csv").exists():
            bad.append("a site without any block was read as open")
        site = Site(site_blocks(pages))
        res = F.harvest(site, order, d, 60, pause=0)
        et, rows = etat_of(d), rows_of(d)
        if res["status"] != "open" or [et[c]["status"] for c in order] != ["ok", "ok", "ok", "sans_bloc"]:
            bad.append(f"statuses {[et.get(c, {}).get('status') for c in order]}")
        if sorted((r["cod_aff_form"], r["bac"]) for r in rows) != sorted((c, b) for c in ("100", "200", "300") for b in ("bg", "bt", "bp")):
            bad.append("rows are not three bacs per formation")
        r = {(x["cod_aff_form"], x["bac"]): x for x in rows}
        if r and (r[("100", "bg")]["taux"], r[("100", "bg")]["candidats"], r[("300", "bg")]["candidats"], r[("300", "bg")]["taux"]) != ("85", "1477", "0", ""):
            bad.append("stored values")
        if r and json.loads(r[("100", "bp")]["combinaisons"])[2] != ["Métiers de l'accueil"]:
            bad.append("stored combinations")
        hosts = {re.match(r"https://([^/]+)/", u).group(1) for u, _p in site.calls}
        if not hosts or not hosts <= set(F.FICHE_HOSTS) or any(not u.endswith("/Candidats/public/fiches/afficherPCA") for u, _p in site.calls):
            bad.append(f"hosts asked {hosts}")
        if any(set(p) != {"g_ta_cod_ff_pca", "i_tc_cod_ff_pca"} for _u, p in site.calls):
            bad.append("another parameter was sent")
        before = (d / "profil.csv").read_text(encoding="utf-8")
        # read again at once: nothing is due except the probes; the content does not change
        site2 = Site(site_blocks(pages))
        F.harvest(site2, order, d, 60, pause=0)
        if (d / "profil.csv").read_text(encoding="utf-8") != before:
            bad.append("a second reading changed the content")
        if len(site2.calls) > 9:
            bad.append(f"second run asked {len(site2.calls)} blocks (only the probes are due)")
        # one bac down: the formation is not stored half, its stored rows are kept; a refused block keeps them too
        old = (datetime.now(timezone.utc) - timedelta(days=400)).strftime("%Y%m%d%H%M%S")

        def age():
            et = etat_of(d)
            for x in et.values():
                x["lu_le"] = old
            F.write(d / "etat.csv", F.ETAT_COLS, list(et.values()))
        age()
        b = site_blocks(pages)
        b[("100", 2)] = "panne"
        b[("200", 1)] = pages["26985_1"].replace("taux d'accès de 100 %", "taux d'accès de 99 %")
        b[("400", 1)] = "erreur"
        F.harvest(Site(b), order, d, 60, pause=0)
        et, rows = etat_of(d), rows_of(d)
        if et["400"]["status"] != "failed" or "réponse 200" not in et["400"]["raison"]:
            bad.append("an error page was read as a block")
        if et["100"]["status"] != "failed" or sum(x["cod_aff_form"] == "100" for x in rows) != 3:
            bad.append("a formation with one bac down lost or changed its rows")
        if et["200"]["status"] != "ok" or "taux" not in et["200"]["raison"] or {x["taux"] for x in rows if x["cod_aff_form"] == "200" and x["bac"] == "bg"} != {"100"}:
            bad.append("a refused block replaced the stored rows")
        # a new year: its rows are added, the older year's kept, and every formation of the older year is read again
        age()
        site3 = Site(site_blocks(pages, "2026"))
        res = F.harvest(site3, order, d, 60, pause=0)
        rows = rows_of(d)
        years = {(x["cod_aff_form"], x["annee"]) for x in rows}
        if years != {(c, y) for c in ("100", "200", "300") for y in ("2025", "2026")} or len(rows) != 18 or res.get("annee") != 2026:
            bad.append(f"new year: {sorted(years)}, {len(rows)} rows")
        # the time budget stops the run after the probes; what was read is saved
        with tempfile.TemporaryDirectory() as tmp2:
            d2 = Path(tmp2) / "p"
            big = {(str(i), b): pages[n] for i in range(1000, 1120) for b, n in ((1, "26985_1"), (2, "48363_2"), (3, "35926_3"))}
            s = Site(big)
            res = F.harvest(s, [str(i) for i in range(1000, 1120)], d2, 0, pause=0)
            if not (3 <= res["lues"] <= F.PROBES) or len(etat_of(d2)) != 120 or sum(x["status"] == "ok" for x in etat_of(d2).values()) != res["lues"]:
                bad.append(f"budget: {res}")
        # the head of the list without a block, the rest with one (the 2027 map, 20 December 2026): the site is open
        with tempfile.TemporaryDirectory() as tmp4:
            d4 = Path(tmp4) / "p"
            tail = {(str(i), b): pages[n] for i in range(1060, 1120) for b, n in ((1, "26985_1"), (2, "48363_2"), (3, "35926_3"))}
            res = F.harvest(Site(tail), [str(i) for i in range(1000, 1120)], d4, 0, pause=0)
            if res.get("status") != "open":
                bad.append(f"probes from the head of the list only: {res}")
    # one host closed between campaigns (404), the other serving: the harvest reads from the one that serves (Codex)
    for h in F.FICHE_HOSTS:
        with tempfile.TemporaryDirectory() as tmp3:
            d3 = Path(tmp3) / "p"
            s = Site(site_blocks(pages), down={h})
            res = F.harvest(s, order, d3, 60, pause=0)
            et = etat_of(d3)
            if res.get("status") != "open" or [et.get(c, {}).get("status") for c in order] != ["ok", "ok", "ok", "sans_bloc"] or len(rows_of(d3)) != 9:
                bad.append(f"host {h} closed, the other serving: {res.get('status')}")
    with tempfile.TemporaryDirectory() as tmp3:      # both closed: a closed site, nothing written
        d3 = Path(tmp3) / "p"
        res = F.harvest(Site(site_blocks(pages), down=set(F.FICHE_HOSTS)), order, d3, 60, pause=0)
        if res.get("status") != "closed" or rows_of(d3) or etat_of(d3):
            bad.append(f"both hosts closed: {res.get('status')}")
    # the queue: never read, failed, older year, then old readings; a fresh reading is not asked again
    now = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
    ts = lambda **k: (now - timedelta(**k)).strftime("%Y%m%d%H%M%S")  # noqa: E731
    v = str(F.VERSION)
    et = {"a": {"status": "ok", "lu_le": ts(days=2), "annee": "2025", "version": v},
          "b": {"status": "todo", "lu_le": "", "annee": "", "version": ""},
          "c": {"status": "failed", "lu_le": ts(days=1), "annee": "", "version": ""},
          "d": {"status": "ok", "lu_le": ts(days=3), "annee": "2024", "version": v},
          "e": {"status": "sans_bloc", "lu_le": ts(days=90), "annee": "", "version": v},
          "f": {"status": "failed", "lu_le": ts(hours=1), "annee": "", "version": ""},
          "g": {"status": "ok", "lu_le": ts(hours=2), "annee": "2024", "version": v},
          "h": {"status": "ok", "lu_le": ts(days=5), "annee": "2025", "version": "0"}}
    q = F.queue_of(list("abcdefgh"), et, 2025, now)
    if q != ["b", "c", "h", "d", "e"]:
        bad.append(f"queue {q}")
    if F.UA.count("@") or "SupCompass" not in F.UA:
        bad.append("user agent")
    return bad


@check("PR3 the harvester on an in-memory site")
def pr3(c):
    bad = harvester(c.F, samples())
    return not bad, "; ".join(bad[:6]) or "closed site, missing block, one bac down, refused block, new year, budget, one host closed, queue, hosts"


# ------------------------------------------------------------------ PR4 the stored harvest
def stored_rows_ok(rows: list[dict]) -> list[str]:
    bad, seen, per = [], set(), {}
    num = lambda s: int(s) if s != "" else None  # noqa: E731
    for r in rows:
        k = (r["cod_aff_form"], r["annee"], r["bac"])
        if k in seen or r["bac"] not in ("bg", "bt", "bp") or not r["cod_aff_form"].isdigit() or not re.fullmatch(r"20\d\d", r["annee"]):
            bad.append(f"{k}: key")
            continue
        seen.add(k)
        per.setdefault(k[:2], set()).add(r["bac"])
        cand, cla, prop, taux, integ = (num(r[x]) for x in ("candidats", "classes", "propositions", "taux", "integres"))
        if cand == 0:
            if any(r[x] for x in ("classes", "propositions", "taux", "integres", "moyennes", "combinaisons", "secteur", "simulateur")):
                bad.append(f"{k}: an empty bac carries values")
            continue
        if cand is None or prop is None or integ is None or not (0 <= integ <= prop <= (cand if cla is None else cla) <= cand):
            bad.append(f"{k}: counts")
            continue
        if (taux is None) != (prop < 2) or (taux is not None and taux != 100 * prop // cand):
            bad.append(f"{k}: rate {taux} for {prop}/{cand}")
        if (cla is None) != (r["tous_classes"] == "sauf_diplome") or r["secteur"] not in ("oui", "non") or r["simulateur"] not in ("oui", "non"):
            bad.append(f"{k}: flags")
        if r["moyennes"]:
            m = json.loads(r["moyennes"])
            flat = [v for b in m for v in b[1:]]
            if sum(b[0] for b in m) != 10 or flat != sorted(flat) or flat[0] < 0 or flat[-1] > 20 or r["base_ans"] not in ("1", "2", "3"):
                bad.append(f"{k}: bands")
        if r["combinaisons"]:
            cb = json.loads(r["combinaisons"])
            if not cb or any(not it or any(not isinstance(x, str) or "<" in x for x in it) for it in cb) or (r["bac"] == "bg" and any(len(it) != 2 for it in cb)):
                bad.append(f"{k}: combinations")
        if re.search(r"soit \d", r["combinaisons"] or ""):
            bad.append(f"{k}: a pair's share stored as a specialty")
        if "@" in r["combinaisons"]:
            bad.append(f"{k}: an address in a label")
    bad += [f"{k}: {sorted(v)} only" for k, v in per.items() if v != {"bg", "bt", "bp"}]
    return bad


@check("PR4 the stored harvest keeps its own rules; agreement with the ministry's counts measured")
def pr4(c):
    rows = rows_of(STORE)
    if not rows:
        return True, "no harvest stored yet (nothing to check)"
    bad = stored_rows_ok(rows)
    et = etat_of(STORE)
    have = {r["cod_aff_form"] for r in rows}
    bad += [f"{k}: ok without rows" for k, r in et.items() if r["status"] == "ok" and not r["raison"] and k not in have][:3]
    note = f"{len(rows)} rows, {len(have)} formations"
    db = ROOT / "data" / "suptracker.duckdb"
    if c.real and db.exists():
        import duckdb
        con = duckdb.connect(str(db), read_only=True)
        try:
            sies = {(str(a), str(b)): v for a, b, *v in con.execute(
                "SELECT cod_aff_form, session, nb_voe_pp_bg, nb_voe_pp_bt, nb_voe_pp_bp FROM core.formation_year").fetchall()}
        finally:
            con.close()
        n = same = 0
        for r in rows:
            v = sies.get((r["cod_aff_form"], r["annee"]))
            if v is None or r["candidats"] in ("", "0"):
                continue
            pub = v[("bg", "bt", "bp").index(r["bac"])]
            if pub is None:
                continue
            n += 1
            same += int(pub) == int(r["candidats"])
        if n >= 200:
            note += f"; candidates equal to the ministry's published count on {same}/{n} rows ({100 * same / n:.1f} %)"
            if same / n < MIN_ACCORD:
                bad.append(f"agreement {same}/{n} under {MIN_ACCORD:.0%}")
        else:
            note += f"; {n} rows of a published campaign (no agreement measured under 200)"
    return not bad, note + ("; " + "; ".join(bad[:6]) if bad else "")


# ------------------------------------------------------------------ PR5 wiring
def wiring(c) -> list[str]:
    bad = []
    wf = (REPO / ".github" / "workflows" / "suptracker-rapports.yml").read_text(encoding="utf-8")
    wf += (REPO / ".github" / "workflows" / "suptracker-lecture.yml").read_text(encoding="utf-8")      # audit 11, PR 9
    if "scripts/fiches_profil.py data/suptracker.duckdb data/fiches/profil" not in wf:
        bad.append("the workflow does not run the harvest")
    if not re.search(r"mode == 'profil' \|\| needs\.demande\.outputs\.mode == 'quotidien'", wf):
        bad.append("the workflow has no « profil » mode beside the daily one")
    if "git add" not in wf or "data/fiches" not in wf.split("git add", 1)[1].split("\n", 1)[0] or 'git_push_retry.sh "$GITHUB_REF_NAME"' not in wf:
        bad.append("the workflow does not commit data/fiches through git_push_retry.sh")
    if "pull_request" in wf:
        bad.append("the harvest workflow runs on a pull request")
    vi = (ROOT / ".vercelignore").read_text(encoding="utf-8")
    if "**/data/fiches/" not in vi.split():
        bad.append("data/fiches is not out of the Vercel bundle")
    fp = (ROOT / "scripts" / "harvest_fingerprint.sh").read_text(encoding="utf-8")
    readers = [p.name for p in (ROOT / "suptracker").glob("*.py") if "fiches/profil" in p.read_text(encoding="utf-8")
               or "profil.csv" in p.read_text(encoding="utf-8")]
    readers = [r for r in readers if r != "sources.py"]
    if bool(readers) != ("data/fiches/profil/profil.csv" in fp):
        bad.append(f"fingerprint and package disagree (readers {readers})")
    import importlib
    S = importlib.import_module("suptracker.sources")
    reg = [s for s in S.SOURCES if s.get("key") == "fiches_parcoursup_profil"]
    if len(reg) != 1 or "afficherFicheFormation" not in reg[0].get("url", "") or not reg[0].get("licence"):
        bad.append("the source is not in the register")
    from fiche_parse import EMAIL, PHONE
    for name, page in samples().items():
        if EMAIL.search(page) or PHONE.search(c.P.text(page)):
            bad.append(f"{name}: a contact in a frozen page")
    if c.F.REFRESH_DAYS < 20 or c.F.PROBES < 3:
        bad.append("harvest constants")
    src = (ROOT / "scripts" / "fiches_profil.py").read_text(encoding="utf-8")
    if "follow_redirects=False" not in src or "headers={\"User-Agent\": UA}" not in src:
        bad.append("the client follows redirects or names another agent")
    return bad


@check("PR5 wiring: workflow mode, commit, bundle, fingerprint, register, no contact kept")
def pr5(c):
    bad = wiring(c)
    return not bad, "; ".join(bad[:6]) or "workflow, bundle, fingerprint, register, frozen pages"


# ------------------------------------------------------------------ PR6 mutation test
PARSE_MUTANTS = [
    ("rate rounded, not truncated", "taux != 100 * prop // cand", "taux != round(100 * prop / cand)"),
    ("rate not checked", "if taux is not None and (prop < 2 or taux != 100 * prop // cand):", "if False:"),
    ("counts not checked", "if not integ <= prop <= (cand if classes is None else classes) <= cand:", "if False:"),
    ("refused not checked", "if refuses is not None and classes + refuses != cand:", "if False:"),
    ("years not compared", "if m.group(1) != m.group(2):", "if False:"),
    ("« un seul » read as none", "prop, taux = (1 if g.group(6) else 0), None", "prop, taux = 0, None"),
    ("joined: « un seul » read as none", "(1 if g.group(9) else 0)", "0"),
    ("bands not checked", "not in ([1, 8, 1], [1, 9], [9, 1], [10]):", "not in ([1, 8, 1], [1, 9], [9, 1], [10], [3, 1, 9]):"),
    ("band order not checked", "if flat != sorted(flat) or flat[0] < 0 or flat[-1] > 20:", "if False:"),
    ("unknown average line accepted", "if len(lines) != len(re.findall(r\"sur 10\\b\", p)):", "if False:"),
    ("decimal comma dropped", 'return float(s.replace(",", "."))', 'return float(s.split(",")[0])'),
    ("list read without its single labels", "labels = [text(c) for c in cells] if cells else [text(li)]", "labels = [text(c) for c in cells]"),
    ("2026 step 4 refused", "    elif hdr:\n", "    elif False:\n"),
    ("2026 weighting years not checked", "if [int(y) for y in hdr.groups()] != [annee, annee - 1, annee - 2]:", "if False:"),
    ("2026 profile years not required", "    elif base is None:\n        return _reject(\"période du profil inconnue\")\n", ""),
    ("2026 years outside 1-3 kept", "if base is not None and not 1 <= base <= 3:", "if False:"),
    ("2026 pair share kept as a specialty", "            labels = labels[:-1]", "            labels = labels"),
    ("pairs reversed", "labels = [x for x in labels if x and x != \"&\"]", "labels = [x for x in labels if x and x != \"&\"][::-1]"),
    ("sector flag lost", "        secteur = True\n", "        secteur = False\n"),
    ("simulator always there", "simulateur = \"Calculer le résultat\" in rest", "simulateur = True"),
    ("empty bac of another bac", "        if not re.search(rf\"Lycéens bac {sg}\\b\", t):\n            return _reject(\"bloc vide d'un autre bac\")\n", ""),
    ("step 3 not checked", "        return _reject(\"étape 3 inconnue\")", "        secteur = False"),
    ("ranked: all read as known", "classes, tous = None, \"sauf_diplome\"", "classes, tous = cand, \"sauf_diplome\""),
]
HARVEST_MUTANTS = [
    ("closed site written", "        if res[\"status\"] == \"ok\" and res[\"annee\"]:\n            probed.append(int(res[\"annee\"]))",
     "        if True:\n            probed.append(int(res[\"annee\"] or 0))"),
    ("half a formation stored", "            return {\"status\": \"failed\", \"raison\": f\"{BACS[bac]} : {body}\", \"annee\": \"\", \"rows\": []}", "            continue"),
    ("a refused block erases the rows", "if res[\"status\"] == \"rejetee\" and r[\"status\"] == \"ok\":", "if False:"),
    ("a new year replaces the older", "rows[(c, res[\"annee\"])] = res[\"rows\"]", "[rows.pop(k) for k in [k for k in rows if k[0] == c]]; rows[(c, res[\"annee\"])] = res[\"rows\"]"),
    ("older year never read again", "return older or r.get(\"version\") != str(VERSION)", "return r.get(\"version\") != str(VERSION)"),
    ("probes from the head of the list", "    probe = pool[::step][:PROBES]", "    probe = pool[:PROBES]"),
    ("budget ignored", "        if time.time() - t0 > budget_s:\n            break\n", ""),
    ("failed asked at every run", "etat[c][\"status\"] == \"failed\" and etat[c][\"lu_le\"] < half", "etat[c][\"status\"] == \"failed\""),
    ("fresh readings asked again", "if r[\"status\"] not in done or r[\"lu_le\"] >= half:", "if r[\"status\"] not in done:"),
    ("no block read as a failure", "            return \"sans_bloc\", None", "            return \"echec\", \"x\""),
    ("an error page read as a block", "if r.status_code == 200 and \"<title>\" not in body[:600]:", "if r.status_code == 200:"),
    ("a closed host ends the question", "            if len(refused) < len(set(hosts)):\n                continue\n", ""),
    ("another host", "PCA = \"https://{host}/Candidats", "PCA = \"https://www.{host}/Candidats"),
    ("a third parameter sent", "\"i_tc_cod_ff_pca\": str(bac)}", "\"i_tc_cod_ff_pca\": str(bac), \"typeBac\": \"0\"}"),
]


@check("PR6 mutation test: every seeded bug of the reader and of the harvester is caught")
def pr6(c):
    pages = samples()
    missed, n = [], 0
    src = (ROOT / "scripts" / "profil_parse.py").read_text(encoding="utf-8")
    for name, a, b in PARSE_MUTANTS:
        n += 1
        if a not in src:
            missed.append(f"{name} (text gone)")
            continue
        try:
            M = load("profil_parse", src.replace(a, b, 1))
            if not (compare(M, pages) or hostile(M, pages)):
                missed.append(name)
        except Exception as e:  # noqa: BLE001  (a finding is wanted, never a crash of the red team itself)
            missed.append(f"{name} (crashed: {type(e).__name__})")
    src = (ROOT / "scripts" / "fiches_profil.py").read_text(encoding="utf-8")
    for name, a, b in HARVEST_MUTANTS:
        n += 1
        if a not in src:
            missed.append(f"{name} (text gone)")
            continue
        try:
            M = load("fiches_profil", src.replace(a, b, 1))
            if not harvester(M, pages):
                missed.append(name)
        except Exception as e:  # noqa: BLE001
            missed.append(f"{name} (crashed: {type(e).__name__})")
    return not missed, f"mutants caught {n - len(missed)}/{n}; missed {missed}"


# ------------------------------------------------------------------ PR7 docs
@check("PR7 docs: README, CLAUDE.md, test file and its CI duration")
def pr7(c):
    bad = []
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    claude = memoire.texte()
    if "redteam_profil.py" not in readme or "selon mon profil" not in readme:
        bad.append("README")
    if "redteam_profil.py" not in claude or "PR1-PR7" not in claude:
        bad.append("CLAUDE.md")
    if not (ROOT / "tests" / "test_profil.py").exists():
        bad.append("test file")
    if '"tests/test_profil.py"' not in (ROOT / "tests" / "durations.json").read_text(encoding="utf-8"):
        bad.append("durations.json")
    return not bad, "; ".join(bad) or "README, CLAUDE.md, test, duration"


class Ctx:
    def __init__(self, real: bool):
        self.real = real
        self.P = load("profil_parse")
        self.F = load("fiches_profil")


def run(real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(real)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail, "s": round(time.time() - t0, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.real, set(a.checks.split(",")) - {""} or None)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"] + f" ({r['s']} s)\n       " + str(r["detail"])[:1500])
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
