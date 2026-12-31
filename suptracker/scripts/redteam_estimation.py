"""Red team: an estimate is never the large figure (audit 14, 28 December 2026).

A bac pro student read « 99,7 % » in large type on the search card (9 candidates) and « 18,2 % » on the formation page. The owner's rule
(18 and 24 December): one large figure, the newest all-candidates rate; the site's own estimate stays small and labelled.

  ES1 search card: with only an estimate, the large figure is the formation's rate (newest campaign, else the ministry's), the reason in sight
  ES2 Mes vœux, the comparator, the printed and shared lists: the estimate follows « pas de chiffre publié pour votre bac », labelled
  ES3 « zone lue sur une estimation » exactly when the zone read it: a rate zone, no published figure or all-candidates rate read instead
  ES4 the checklist names the net of a list without a solid sécurité (« filet_ouvert »), and never calls it a sécurité
  ES5 no text still says « moins de 10 admis »: the limit is SMALL_COHORT, for the three bacs
  ES6 (--real) the served rows: over real vœux of bac techno and pro, the cells print the estimate only behind its reason
  ES7 (--browser) phone: the search card and the formation page show the same large figure; no JS error, no horizontal scroll
  ES8 mutation test
  ES9 how wrong the estimate can be (owner, 29 December 2026): one sentence, by the number of candidates of the student's bac (under 20,
      20 to 49, 50 or more), in the closed fold of the formation page only; bac techno and pro only; nothing for an estimate of 100 %,
      nor when the number is unknown
  ES10 (--real) each sentence is TRUE for those who read it: the site's estimate rebuilt from the ministry's counts, set against the rate
      the fiche publishes for the bac, techno and pro apart, each comparison under the sentence the page itself writes for it. Two
      readings: every comparison, then the same weighted like the folds really shown (their candidates of the main phase, which the fiche
      counts). « Une fois sur K » holds while the share measured stays between 0.7 and 1.4 times 1/K: the daily harvest moves it by
      tenths of a point. Where the page says nothing (100 %), the gap must stay rarer than one time in ten
  ES11 (--browser) 320, 360, 390 px and a computer, light and dark: the fold of each size, of an estimate of 100 %, of a bac général student

Run: python scripts/redteam_estimation.py [--real] [--browser]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import nodefile  # noqa: E402
from redteam_chiffres import top  # noqa: E402
from redteam_taux_tous import RATE  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"
JS = ROOT / "suptracker" / "static" / "app.js"
SANS = "pas de chiffre publié pour votre bac"
NOMS = ("esc", "fmt", "pct", "isNum", "pct1", "ESTIM_DEF", "estimTag", "ESTIM_SANS", "zoneEstimee", "rpNonRecoupe", "suivAttente", "suivPeu", "nbspPct", "carteTous", "CARTE_AN",
        "carteQui", "carteSrcCourt", "carteFigures", "vxVoieFigure", "upFig", "verifSecurite", "DBL_SEUIL", "estimEcart", "estimLeadTile")
STUBS = r"""
const ZONE_RULES = { securite_access: 70 }, PR_SOURCE = { voie: () => "estimation" }, REO_VOIE_SCOLAIRE = "~", CARTE_NOT_CHANCE = "";
const zoneRatePick = () => null, carteZone = (f) => f.zone, cartePosLine = () => "", carteZvue = (h) => h, carteZaxis = () => "", zeroPublieTxt = () => "zero";
const carteProfil = (f) => f.P;
"""


def node(js: str, corps: str, data=None):
    prog = STUBS + "\n".join(top(js, n) for n in NOMS) + "\nconst D = JSON.parse(require('fs').readFileSync(0, 'utf8'));\nprocess.stdout.write(JSON.stringify(" + corps + "));"
    r = nodefile.run(["node", "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def nu(h: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", h)).replace("\u00a0", " ").replace("\u202f", " ").strip()


def es1(js):
    est = {"kind": "estimation", "k": "Votre bac", "v": "99,7 %", "src": "x"}
    f = {"cod_aff_form": "1", "zone": "cible", "taux_acces_ens": 81, "P": est}
    pub = {"kind": "publie", "k": "Votre bac", "v": "42 %", "src": "publié · rapport public 2025"}
    a, b, c, d = node(js, "D.map((f) => carteFigures(f, { session: 2025, ok: true }))", [
        {**f, "taux_suivant": {"taux": 18.2, "session": 2026, "peu": 11}}, f, {**f, "zone": "autre"}, {**f, "P": pub}])
    big = lambda h: nu(re.search(r'class="cf-big">(.*?)</strong>', h).group(1))  # noqa: E731
    bad = [k for k, ok in (("2026 large", big(a).startswith("18,2") and "Taux d'accès 2026" in nu(a).replace("&#39;", "'")), ("few candidates said", "11 candidats seulement" in a),
                           ("the ministry's when no 2026", big(b).startswith("81") and "officiel 2025" in b), ("a published figure stays large", big(d).startswith("42") and SANS not in d)) if not ok]
    bad += [("the estimate in sight", i) for i, h in enumerate((a, b, c)) if "99,7" in h or not re.search("tous candidats[^<]* · (?:pas votre bac|zone estimée)", nu(h))]
    return bad


def es2(js):
    v = {"status": "ok", "taux_acces_ens": 99.7, "zone": "cible"}
    o = node(js, "D.map((v) => [vxVoieFigure(v, { serie: 'bp' }), upFig(v, { serie: 'bp' }, false)])", [v, {**v, "rate_fragile": True}, {**v, "taux_acces_ens": None}])
    papier = nu(node(js, "upFig(D, { serie: 'bp' }, false, true)", v))
    bad = [] if papier.startswith("non publié") and "estimation" in papier and "99,7" in papier and "zone" not in papier else [("the printed sheet's two words", papier[:90])]
    for i, cells in enumerate(o):
        for j, h in enumerate(cells):
            t = nu(h)
            if not t.startswith(SANS):
                bad.append((i, j, "the reason first", t[:80]))
            if i < 2 and not ("estim-tag" in h and "99,7" in t and t.index("estimation") < t.index("99,7")):
                bad.append((i, j, "labelled before its value", t[:80]))
            if i == 1 and "peu de candidats" not in t:
                bad.append((i, j, "few candidates", t[:80]))
            if i == 2 and "estim" in h:
                bad.append((i, j, "no estimate to show", t[:80]))
    return bad


def es3(js):
    cas = []
    for z in ("securite", "cible", "ambitieux", "hors_profil", "ouvert", "autre", "indetermine", None):
        for extra in ({}, {"taux_zone_source": {"source": "tous"}}, {"zone_tous": True}, {"hors_carte": 2027}):
            cas.append(({"zone": z, **extra}, z in ("securite", "cible", "ambitieux") and not extra))
    P = {"kind": "estimation", "k": "Votre bac", "v": "75 %", "src": "x"}
    o = node(js, """D.map((f) => [/· zone estimée</.test(carteFigures({ ...f, taux_acces_ens: 50, P: f.P }, { session: 2025, ok: true })),
      /votre zone est lue sur ce chiffre/.test(vxVoieFigure({ ...f, status: "ok", taux_acces_ens: 75 }, { serie: "bt" })),
      /zone lue sur ce chiffre/.test(upFig({ ...f, status: "ok", taux_acces_ens: 75 }, { serie: "bt" }, false))])""", [{**f, "P": P} for f, _ in cas])
    bad = [(f, w, r) for (f, w), r in zip(cas, o) if r != [w, w, w]]
    tuile = node(js, "estimLeadTile({ session: 2025, taux_acces_ens: 50 }, { source: 'voie', taux: 75, what: 'x' }, null)")
    if '<span id="est-zone" hidden>' not in tuile:
        bad.append("the formation page's sentence starts shown")
    if "if (lue) lue.hidden = !(target && zoneEstimee(target, target.zone));" not in top(js, "fillZoneTile"):
        bad.append("the formation page's sentence does not follow the zone")
    return bad


def es4(js):
    o = node(js, "D.map(verifSecurite)", [{"securite_sure": True, "messages": [{"code": "filet_ouvert"}]}, {"messages": [{"code": "filet_ouvert"}]}, {"messages": [{"code": "x"}]}, {}])
    bad = [] if o == ["ok", "filet", "aucune", "aucune"] else [o]
    m = re.search(r'opts\.securite === "filet"\) items\.push\(li\((\w+), "([^"]+)"', js)
    if not m or m.group(1) != "look" or "filet" not in m.group(2) or "pas la réussite" not in m.group(2) or not m.group(2).startswith("Aucune sécurité solide"):
        bad.append("the net's sentence")
    if js.count("verifSecurite(L)") != 2:
        bad.append("Mes vœux and the one-page list both ask it")
    return bad


def es5(js):
    code = "\n".join(l for l in js.splitlines() if not l.lstrip().startswith("//"))  # noqa: E741
    return re.findall(r".{30}moins de 10 (?:admis|\$\{SERIE).{20}", code)


def es6():
    from fastapi.testclient import TestClient
    from suptracker.api import app
    import duckdb
    con = duckdb.connect(str(DB), read_only=True)
    codes = [r[0] for r in con.execute("select distinct cod_aff_form from core.formation_year where session = (select max(session) from core.formation_year) order by hash(cod_aff_form) limit 200").fetchall()]
    con.close()
    js, bad, n = JS.read_text(encoding="utf-8"), [], 0
    with TestClient(app) as cl:
        for serie in ("bt", "bp"):
            for i in range(0, len(codes), 10):
                r = cl.post("/api/voeux", json={"params": f"ids={','.join(codes[i:i + 10])}&serie={serie}&mention=ab"})
                if r.status_code != 200:
                    return [("api", r.status_code, r.text[:120])], ""
                # the rows with no published figure of the bac: the page's own order, by an oracle that reads the row alone
                rows = [v for v in r.json()["voeux"] if v.get("status") == "ok" and not v.get("rapport") and not v.get("fiche") and not v.get("rapport_bac") and not v.get("zero_publie") and v.get("taux_acces_ens") is not None]
                n += len(rows)
                for v, h in zip(rows, node(js, "D.map((v) => vxVoieFigure(v, { serie: '" + serie + "' }))", rows)):
                    if not nu(h).startswith(SANS) or "estim-tag" not in h:
                        bad.append((serie, v["cod_aff_form"], nu(h)[:80]))
    return bad if n > 20 else ["too few rows: " + str(n)], f"{n} rows without a published figure"


def tuile(js, prs):
    return node(js, "D.map((p) => estimLeadTile({ session: 2025, taux_acces_ens: 50 }, p, null))", prs)


CONDITION = "Là où Parcoursup publie le chiffre, "
QUI = {"petit": "(moins de 20 candidats de votre bac)", "moyen": "(20 à 49 candidats de votre bac)", "grand": "(50 candidats de votre bac ou plus)"}


def taille(n: int, e: float) -> str:
    """The group of a fold, written again: the page's own rule is never read here."""
    return "plein" if round(e, 1) >= 100 else "petit" if n < 20 else "moyen" if n < 50 else "grand"


PHRASE = "Là où Parcoursup publie le chiffre, une estimation comme celle-ci ({}) s'en écarte de plus de 13 points environ une fois sur {}."
ATTENDU = {"petit": ("moins de 20 candidats de votre bac", "trois"), "moyen": ("20 à 49 candidats de votre bac", "quatre"), "grand": ("50 candidats de votre bac ou plus", "dix")}


def es9(js):
    """The sentence of each size, where it stands, and who never reads it."""
    pr = {"source": "voie", "taux": 75, "what": "votre bac"}
    cas = [(n, e) for n in (1, 9, 19, 20, 21, 49, 50, 51, 4000) for e in (0.1, 75, 99.9, 100)]
    bad = []
    for (n, e), h in zip(cas, tuile(js, [{**pr, "candidats": n, "taux": e} for n, e in cas])):
        m, t = re.search(r"<details(.*?)>.*?</details>", h, re.S), taille(n, e)
        if not m or "open" in m.group(1):
            bad.append((n, e, "the fold is not there, or not closed"))
            continue
        plie, hors = nu(m.group(0)), nu(h.replace(m.group(0), ""))
        if re.search("une fois sur|points|" + CONDITION.strip(), hors):
            bad.append((n, e, "a margin beside the figures"))
        phrases = re.findall(r'<p class="est-ecart">(.*?)</p>', m.group(0))
        if t == "plein":
            if phrases or re.search("une fois sur|points", plie):
                bad.append((n, e, "an estimate of 100 % says a gap"))
            continue
        if len(phrases) != 1 or not nu(phrases[0]).startswith(CONDITION) or QUI[t] not in phrases[0] or plie.count("une fois sur") != 1:
            bad.append((n, e, "its sentence", phrases))
        if phrases and nu(phrases[0]) != PHRASE.format(*ATTENDU[t]):         # word for word: « le dépasse de » would be false, and no measure would see it
            bad.append((n, e, "not the sentence measured", phrases))
        if any(len(p.split()) > 30 or p.count(".") != 1 or re.search(r"chances?|probabilit|marge|±|\btu\b", p) for p in phrases):
            bad.append((n, e, "wording", phrases))
    # no size, or no estimate of the bac: nothing is claimed (a hostile value is never printed)
    for x in ({}, {"candidats": None}, {"candidats": 0}, {"candidats": -3}, {"candidats": 12.5}, {"candidats": "<img src=x>"}, {"candidats": 12, "source": "semblables"}, {"candidats": 12, "source": "fiche"},
              {"candidats": 12, "taux": None}, {"candidats": 12, "taux": "<img src=x>"}):
        h = node(js, "estimEcart(D)", {**pr, **x})
        if h != "":
            bad.append((x, h))
    if node(js, "[estimEcart(null), estimEcart(undefined)]") != ["", ""]:
        bad.append("no figure at all")
    corps = "\n".join(l for l in js.splitlines() if not l.lstrip().startswith("//"))  # noqa: E741
    if corps.count("estimEcart(") != 2 or corps.count("est-ecart") != 1 or "estimEcart(pr)" not in top(js, "estimLeadTile"):
        bad.append("said elsewhere than in the fold")
    return bad


MOTS = {"deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "huit": 8, "dix": 10, "quinze": 15, "vingt": 20}
BORNES = (0.7, 1.4)                       # « environ une fois sur K »: the share measured, times K
MIN_MESURE = 400                          # below: the comparison says nothing, the check fails rather than passes
MIN_PLIS = 100                            # fewer folds shown: their share is reported, not judged (each new report moves it)
CASES = (0, 10, 20, 30, 50, 100, 200)     # candidates of the main phase: the cells that weight the comparisons like the folds shown


def dites(js, cles: list) -> dict:
    """{(candidates, estimate): (points, K) | None}: what the page SAYS to each reader, read in its own text, never typed here."""
    out = {}
    for c, t in zip(cles, node(js, "D.map(([n, e]) => estimEcart({ source: 'voie', candidats: n, taux: e }))", cles)):
        m = re.search(r"plus de (\d+) points environ une fois sur (\w+)", t)
        out[c] = (int(m.group(1)), MOTS[m.group(2)]) if m else None
    return out


def estime(off, cand, prop, cand_b, prop_b):
    """The site's estimate for a bac, written again from its definition: the ministry's rate of the formation, times the share of the
    bac's candidates who received a proposal over that share for all candidates, at most 100. It reads no published figure of the bac."""
    if None in (off, cand, prop, cand_b, prop_b) or not cand or not cand_b or not prop:
        return None
    if prop_b > 1.1 * cand_b:
        return None
    if off >= 100:
        return 100.0
    return min(100.0, off * min(1.0, prop_b / cand_b) / min(1.0, prop / cand))


def mesure() -> dict:
    """{"annee", bac: [(estimate, rate published by the fiche, candidates of the bac here, those of the main phase)], "rapports": the same
    against the reports' own counts, "plis": {bac: [(code, estimate, candidates, main phase)]} the folds really shown, "servi": estimates
    that differ from the served ones, "sans_taille": estimates without a number of candidates}."""
    import duckdb
    from suptracker import doublettes as DBL
    con = duckdb.connect(str(DB), read_only=True)
    an = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    fiches = {}
    with open(ROOT / "data" / "fiches" / "profil" / "profil.csv", encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            if x["annee"] == str(an) and x["bac"] in ("bt", "bp") and x["taux"].isdigit():
                fiches[(x["cod_aff_form"], x["bac"])] = (int(x["taux"]), int(x["candidats"]))
    rap = {(c, b): (n, k) for c, b, n, k in con.execute("""SELECT cod_aff_form, bac, sum(confirmes), sum(en_position) FROM core.rapport_doublette d
        WHERE session = ? AND bac IN ('bt', 'bp') AND NOT EXISTS (SELECT 1 FROM core.rapport_masque m WHERE m.cod_aff_form = d.cod_aff_form AND m.session = d.session AND m.bac = d.bac)
        GROUP BY ALL""", [an]).fetchall()}
    # the bacs whose page puts a published figure forward: the fiche's usable rate, or the report's total, of the ministry's campaign or a newer
    vus = {(c, b) for c, b in con.execute("""SELECT cod_aff_form, bac FROM core.fiche_profil WHERE candidats >= 20
            AND ((annee = ? AND concorde AND taux IS NOT NULL) OR (annee > ? AND (taux IS NOT NULL OR propositions <= 1)))
        UNION SELECT cod_aff_form, bac FROM core.rapport_doublette d WHERE session >= ? AND NOT EXISTS (SELECT 1 FROM core.rapport_masque m
            WHERE m.cod_aff_form = d.cod_aff_form AND m.session = d.session AND m.bac = d.bac)
        GROUP BY cod_aff_form, bac, session HAVING sum(confirmes) >= 20 AND count(confirmes) = count(*) AND count(en_position) = count(*)""",
                                   [an, an, an]).fetchall()}
    out = {"annee": an, "bt": [], "bp": [], "plis": {"bt": [], "bp": []}, "rapports": {"bt": [], "bp": []}, "servi": [], "sans_taille": []}
    rows = con.execute("""SELECT cod_aff_form, taux_acces_ens, nb_voe_pp, nb_voe_pc, prop_tot, nb_voe_pp_bt, nb_voe_pc_bt, prop_tot_bt,
        nb_voe_pp_bp, nb_voe_pc_bp, prop_tot_bp FROM core.formation_year WHERE session = ?""", [an]).fetchall()
    servi = DBL.series_many(con, [r[0] for r in rows], an)
    con.close()
    for cod, off, pp, pc, prop, *b in rows:
        for bac, (ppb, pcb, prb) in (("bt", b[:3]), ("bp", b[3:])):
            n = None if ppb is None else ppb + (pcb or 0)
            e = estime(off, None if pp is None else pp + (pc or 0), prop, n, prb)
            t = next((x for x in servi[cod][bac]["trend"] if x["session"] == an), {})
            if (e is None) != (t.get("acces") is None) or (e is not None and abs(e - t["acces"]) > 0.051):
                out["servi"].append((cod, bac, e, t.get("acces")))
            if t.get("acces") and not (isinstance(t.get("candidats"), int) and t["candidats"] > 0):
                out["sans_taille"].append((cod, bac, t))
            if not e or not prb:
                continue                      # no estimate, or no proposal at all: the page shows no fold
            if (cod, bac) not in vus:
                out["plis"][bac].append((cod, e, n, ppb or 0))
            if (cod, bac) in fiches and ppb is not None:
                taux, cand = fiches[(cod, bac)]
                if abs(cand - ppb) <= 0.05 * max(cand, ppb):      # the fiche counts the ministry's candidates
                    out[bac].append((e, taux, n, ppb))
            if (cod, bac) in rap and rap[(cod, bac)][0] and rap[(cod, bac)][1] <= rap[(cod, bac)][0]:
                c, k = rap[(cod, bac)]
                out["rapports"][bac].append((e, 100 * k / c, n, ppb or 0))
    return out


def part(rows, points) -> float:
    return sum(abs(x[0] - x[1]) > points for x in rows) / len(rows) if rows else float("nan")


def comme_affiches(rows: list, plis: list, points: int) -> float:
    """The share beyond `points` for the folds shown: each takes the share of the comparisons (under 100 %) with as many candidates in the
    main phase. The fiche counts those alone; a fold may add candidates of the complementary phase, and then misses more often."""
    case = lambda pp: max(i for i, lo in enumerate(CASES) if (pp or 0) >= lo)      # noqa: E731
    par: dict = {}
    for x in rows:
        if round(x[0], 1) < 100:
            par.setdefault(case(x[3]), []).append(x)
    lus = [part(par[case(p[3])], points) for p in plis if case(p[3]) in par]
    return sum(lus) / len(lus) if lus else float("nan")


def tient(js, m: dict) -> tuple[list, str]:
    """Is each sentence true for its readers? Each comparison goes under the sentence the page writes for it; the two bacs apart, the
    estimates under 100 % and at 100 % apart; the reports are a second source where they are numerous enough."""
    bad, lu = [], []
    cle = lambda x: (x[2], round(x[0], 1))                                          # noqa: E731
    dit = dites(js, sorted({cle(x) for b in ("bt", "bp") for x in m[b] + m["rapports"][b]} | {(p[2], round(p[1], 1)) for b in ("bt", "bp") for p in m["plis"][b]}))
    for bac in ("bt", "bp"):
        plis = m["plis"][bac]
        for t in ("petit", "moyen", "grand", "plein"):
            rows, rap = ([x for x in r if taille(x[2], x[0]) == t] for r in (m[bac], m["rapports"][bac]))
            mine = [p for p in plis if taille(p[2], p[1]) == t]
            mots = {dit[cle(x)] for x in rows + rap} | {dit[p[2], round(p[1], 1)] for p in mine}
            if len(mots) != 1:
                bad.append((bac, t, "several sentences in one group", sorted(map(str, mots))))
                continue
            points, k = mots.pop() or (13, None)
            lus = [("", part(rows, points), len(rows)), (" like the folds shown", comme_affiches(m[bac], mine, points), len(mine))] if k else [("", part(rows, points), len(rows))]
            if len(rap) >= MIN_MESURE:
                lus.append((" reports", part(rap, points), len(rap)))
            if len(rows) < MIN_MESURE or not mine or (t == "grand" and len(rap) < MIN_MESURE):
                bad.append((bac, t, "too few comparisons", len(rows), len(mine), len(rap)))
            for nom, p, n in lus:
                lu.append(f"{bac} {t}{nom} {100 * p:.1f} % of {n}")
                if k and n >= MIN_PLIS and not BORNES[0] <= p * k <= BORNES[1]:
                    bad.append((bac, t + nom, f"beyond {points} points {100 * p:.1f} % of the time, the page says one in {k}"))
                if not k and t != "plein":
                    bad.append((bac, t, "nothing is said"))
                if not k and not nom and not p < 0.1:
                    bad.append((bac, t, f"nothing is said, and the gap is beyond 13 points {100 * p:.1f} % of the time"))
    return bad, "; ".join(lu)


_MES: dict = {}


def es10(js):
    m = _MES.get("m") or mesure()
    _MES["m"] = m
    bad, lu = tient(js, m)
    if m["servi"]:
        bad.append(("not the estimate the site serves", len(m["servi"]), m["servi"][:3]))
    if m["sans_taille"]:
        bad.append(("an estimate without a number of candidates", m["sans_taille"][:3]))
    return bad, f"{m['annee']}: {lu}"


def cas_reels(js):
    """Real folds, through the page's own choice (profileRate) on the answer of the API: ({(bac, size): code}, faults, folds seen). Three
    formations for each bac and size among those the measure takes for folds shown; a bac général student never gets one on them."""
    from fastapi.testclient import TestClient
    from suptracker.api import app
    m = _MES.get("m") or mesure()
    _MES["m"] = m
    noms = [n for n in dict.fromkeys(RATE + ("accesDuo", "ESTIM_SOURCES", "estimLead", "estimEcart")) if re.search(rf"^(?:function {n}\(|const {n} = )", js, re.M)]
    prog = "\n".join(top(js, n) for n in noms) + """
const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const un = (d, p) => { const pr = profileRate(d, p); return [estimLead(pr, accesDuo(p, pr)), pr && pr.candidats, estimEcart(pr), pr && pr.source]; };
process.stdout.write(JSON.stringify(D.map((d) => [un(d, { serie: 'bt', mention: 'b', statut: 'terminale' }), un(d, { serie: 'bp', mention: 'b', statut: 'terminale' }),
  un(d, { serie: 'bg', spe1: 'SVT', spe2: 'HGGSP', mention: 'b', statut: 'terminale' })])));"""
    trouve, bad, vus = {}, [], 0
    pris = [(bac, t, p) for bac in ("bt", "bp") for t in ("petit", "moyen", "grand", "plein")
            for p in sorted((p for p in m["plis"][bac] if taille(p[2], p[1]) == t), key=lambda p: hashlib.md5(p[0].encode()).digest())[:3]]
    with TestClient(app) as cl:
        pages = [cl.get(f"/api/formation/{p[0]}").json() for _, _, p in pris]
    r = nodefile.run(["node", "-e", prog], input=json.dumps(pages), capture_output=True, text=True, timeout=90)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    for (bac, t, (cod, e, n, _pp)), (bt, bp, bg) in zip(pris, json.loads(r.stdout)):
        if bg[0] or bg[2]:
            bad.append((cod, "a bac général student reads an estimate", bg))
        plie, cand, dit, _src = bt if bac == "bt" else bp
        if not plie or cand != n or (dit != "" if t == "plein" else QUI[t] not in dit):
            bad.append((cod, bac, t, n, round(e, 1), plie, cand, dit))
            continue
        vus += 1
        trouve.setdefault((bac, t), cod)
    if len(trouve) < 8:
        bad.append(("a size without a real page", vus, sorted(trouve)))
    return bad, trouve, vus


BROWSER11 = r"""
const { chromium } = require('playwright');
(async () => {
  const [base, brut, dossier] = process.argv.slice(1), cas = JSON.parse(brut), b = await chromium.launch(), out = [], errs = [];
  for (const [w, h] of [[320, 640], [360, 740], [390, 844], [1280, 900]]) for (const colorScheme of ['light', 'dark']) {
    const c = await b.newContext({ viewport: { width: w, height: h }, locale: 'fr-FR', colorScheme, hasTouch: w < 700, isMobile: w < 700 });
    await c.route(/tile\.openstreetmap/, (r) => r.abort());
    for (const [serie, taille, cod] of cas) {
      const p = await c.newPage(); p.on('pageerror', (e) => errs.push(String(e)));
      await p.addInitScript((s) => localStorage.setItem('profile', JSON.stringify({ serie: s, mention: 'b', statut: 'terminale', academie: 'Lille', ...(s === 'bg' ? { spe1: 'SVT', spe2: 'HGGSP' } : {}) })), serie);
      await p.goto(base + '/#/f/' + cod); await p.waitForSelector('.sum-acces .sum-value', { timeout: 60000 });
      const o = { w, colorScheme, serie, taille, cod, plis: await p.locator('.sum-est').count(), ouvert: await p.locator('.sum-est[open]').count(), avant: await p.evaluate(() => [...document.querySelectorAll('.est-ecart')].some((x) => x.checkVisibility({ contentVisibilityAuto: true }))) };
      if (o.plis) {
        o.cible = await p.evaluate(() => document.querySelector('.sum-est summary').getBoundingClientRect().height);
        await p.locator('.sum-est summary').click();
        Object.assign(o, await p.evaluate(() => { const x = document.querySelector('.est-ecart'), t = document.querySelector('.sum-estlead'), r = x && x.getBoundingClientRect(), k = t.getBoundingClientRect();
          return { texte: x ? x.textContent : '', visible: !!x && x.checkVisibility() && r.height > 0, dedans: !!x && r.left >= k.left - 1 && r.right <= k.right + 1, fois: document.body.innerText.split('une fois sur').length - 1 }; }));
        if (dossier) await p.locator('.sum-acces').screenshot({ path: `${dossier}/ecart-${serie}-${taille}-${w}-${colorScheme}.png` });
      }
      o.large = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
      out.push(o); await p.close();
    }
    await c.close();
  }
  await b.close(); process.stdout.write(JSON.stringify({ out, errs }));
})().catch((e) => { console.error(e); process.exit(1); });
"""


def es11(js):
    bad, t, _ = cas_reels(js)
    if bad:
        return bad, ""
    cas = [["bp", "petit", t["bp", "petit"]], ["bt", "moyen", t["bt", "moyen"]], ["bt", "grand", t["bt", "grand"]], ["bp", "plein", t["bp", "plein"]], ["bg", "petit", t["bp", "petit"]]]
    import os
    o = serveur(BROWSER11, json.dumps(cas), os.environ.get("ES11_IMAGES", ""), attente=600)
    if isinstance(o, str):
        return [o], ""
    bad = [("errors", o["errs"])] if o["errs"] else []
    for x in o["out"]:
        qui = tuple(x[k] for k in ("w", "colorScheme", "serie", "cod"))
        if x["large"] or x["avant"] or x["ouvert"]:
            bad.append((qui, "horizontal scroll" if x["large"] else "said before the fold is opened"))
        if x["serie"] == "bg":
            if x["plis"]:
                bad.append((qui, "a bac général student has the fold"))
        elif x["taille"] == "plein":
            if not (x["plis"] == 1 and x["texte"] == "" and x["fois"] == 0):
                bad.append((qui, x))
        elif not (x["plis"] == 1 and x["cible"] >= 44 and x["visible"] and x["dedans"] and x["fois"] == 1 and QUI[x["taille"]] in x["texte"].replace("\u00a0", " ")):      # the page glues its French spaces (redteam_insecables)
            bad.append((qui, x))
    return bad, f"{len(o['out'])} screens, formations {', '.join(c[2] for c in cas[:4])}"


BROWSER = r"""
const { chromium } = require('playwright');
(async () => {
  const base = process.argv[1], b = await chromium.launch(), out = {}, errs = [];
  const c = await b.newContext({ viewport: { width: 393, height: 851 }, locale: 'fr-FR' });
  await c.route(/tile\.openstreetmap/, (r) => r.abort());
  await c.addInitScript(() => localStorage.setItem('profile', JSON.stringify({ serie: 'bp', voie: 'accompagnement soins et services a la personne', mention: 'b', statut: 'terminale', academie: 'Nancy-Metz' })));
  const p = await c.newPage(); p.on('pageerror', (e) => errs.push(String(e)));
  for (const cod of ['39932', '42989']) {
    await p.goto(base + '/#/s/' + cod);
    await p.waitForFunction((v) => { const k = document.querySelector('#carte-items [data-pick="' + v + '"] .cf-big'); return k && /\d/.test(k.textContent); }, cod, { timeout: 60000 });
    const carte = await p.evaluate((v) => document.querySelector('#carte-items [data-pick="' + v + '"] .cf-big').textContent, cod);
    const large = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    await p.goto(base + '/#/f/' + cod); await p.waitForSelector('.sum-estlead .sum-value', { timeout: 60000 });
    out[cod] = [carte, await p.evaluate(() => document.querySelector('.sum-estlead .sum-value').textContent), large];
  }
  await b.close(); process.stdout.write(JSON.stringify({ out, errs }));
})().catch((e) => { console.error(e); process.exit(1); });
"""


def serveur(prog, *args, attente=200):
    """The answer of a Playwright program run against the site served for it, or what went wrong."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"], cwd=ROOT)
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", prog, f"http://127.0.0.1:{port}", *args], capture_output=True, text=True, timeout=attente, cwd=ROOT)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    return r.stderr[-500:] or "failed" if r.returncode else json.loads(r.stdout)


def es7():
    o = serveur(BROWSER)
    if isinstance(o, str):
        return [o]
    return ([("errors", o["errs"])] if o["errs"] else []) + [(k, v) for k, v in o["out"].items() if nu(v[0]) != nu(v[1]) or v[2]]


MUTANTS = [
    ("ES1", "the estimate large again", 'P.kind === "estimation" ? carteTous(f, ctx, z) : P', "P"),
    ("ES1", "the 2025 rate before the 2026 one", "v: pct(sv ? sv.taux : f.taux_acces_ens), kind", "v: pct(f.taux_acces_ens), kind"),
    ("ES1", "few candidates unsaid", "tous candidats${suivPeu(sv)} ·", "tous candidats ·"),
    ("ES2", "the long reason on the printed sheet", 'papier ? "non publié" : ESTIM_SANS', "ESTIM_SANS"),
    ("ES3", "the shared list silent on the zone", ' ? " · zone lue sur ce chiffre" : ""', ' ? "" : ""'),
    ("ES2", "the value before its reason", 'return `<span class="muted small">${ESTIM_SANS}</span>${estimTag(`${pct1(v.taux_acces_ens)}${v.rate_fragile ? " · peu de candidats de', 'return `${pct1(v.taux_acces_ens)}${estimTag(`${pct1(v.taux_acces_ens)}${v.rate_fragile ? " · peu de candidats de'),
    ("ES3", "a zone read elsewhere still names the estimate", " && !f.zone_tous && !f.taux_zone_source", ""),
    ("ES3", "every zone reads the estimate", '["securite", "cible", "ambitieux"].includes(zone)', "!!zone"),
    ("ES3", "the page's sentence always shown", '<span id="est-zone" hidden>', '<span id="est-zone">'),
    ("ES4", "the net forgotten", '? "ok" : (L.messages || []).some((m) => m.code === "filet_ouvert")', '? "ok" : [].some(() => false)'),
    ("ES5", "ten again", "ou ont fait entrer moins de ${SMALL_COHORT} élèves de votre bac ;", "ou ont moins de 10 ${SERIE_SHORT[serie]} admis ;"),
    ("ES9", "20 candidates read as a small group", "n < DBL_SEUIL ? [`moins de", "n <= DBL_SEUIL ? [`moins de"),
    ("ES9", "50 candidates read as 20 to 49", ": n < 50 ?", ": n <= 50 ?"),
    ("ES9", "an estimate of 100 % read as the others", " || !(pr.taux < 100)) return", ") return"),
    ("ES9", "an unknown number read as a small group", "!Number.isInteger(n) || n <= 0", "!n"),
    ("ES9", "the condition lost", "`Là où Parcoursup publie le chiffre, une estimation", "`Ici, une estimation"),
    ("ES9", "the gap said on one side only", "s'en écarte de plus de 13 points", "le dépasse de plus de 13 points"),
    ("ES9", "the size unsaid", "comme celle-ci (${qui})", "comme celle-ci"),
    ("ES9", "the fold open", '<details class="sum-est small">', '<details open class="sum-est small">'),
    ("ES9", "another estimate gets the sentence", 'pr && pr.source === "voie" ? pr.candidats : null', "pr ? pr.candidats : null"),
    ("ES9", "the sentence out of the fold", '${ecart ? `<p class="est-ecart">${ecart}</p>` : ""}</details></div>`', '</details>${ecart ? `<p class="est-ecart">${ecart}</p>` : ""}</div>`'),
    ("ES9", "the sentence dropped", "const ecart = estimEcart(pr);", 'const ecart = "";'),
]
P13, PETIT, MOYEN, GRAND = "de plus de 13 points", 'candidats de votre bac`, "trois"]', 'candidats de votre bac`, "quatre"]', 'votre bac ou plus", "dix"]'
MUTANTS_REELS = [                         # a sentence says better or worse than what the data show
    ("a smaller gap", P13, "de plus de 5 points"), ("a larger gap", P13, "de plus de 25 points"),
    ("the small groups as good as the middle ones", PETIT, PETIT.replace("trois", "cinq")), ("the small groups worse", PETIT, PETIT.replace("trois", "deux")),
    ("the middle groups as good as the large ones", MOYEN, MOYEN.replace("quatre", "dix")), ("the middle groups worse", MOYEN, MOYEN.replace("quatre", "deux")),
    ("a rarer gap in the large groups", GRAND, GRAND.replace("dix", "vingt")), ("the large groups worse", GRAND, GRAND.replace("dix", "cinq")),
    ("the 100 % estimates under the small groups' sentence", " || !(pr.taux < 100)) return", ") return"),
    ("one threshold for all", "n < DBL_SEUIL ? [`moins de", "n < 100 ? [`moins de"),
]
PURS = {"ES1": es1, "ES2": es2, "ES3": es3, "ES4": es4, "ES5": es5, "ES9": es9}
CHECKS = []


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


@check("ES1 search card: the large figure is the formation's rate, the reason in sight, the estimate in « Détail »")
def c1(js, real, browser):
    return es1(js), ""


@check("ES2 Mes vœux, comparator, printed and shared lists: the reason first, the estimate small and labelled")
def c2(js, real, browser):
    return es2(js), ""


@check("ES3 « zone lue sur une estimation » exactly when the zone read it")
def c3(js, real, browser):
    return es3(js), "32 cases"


@check("ES4 the checklist names the net, never as a sécurité")
def c4(js, real, browser):
    return es4(js), ""


@check("ES5 no text says « moins de 10 admis »")
def c5(js, real, browser):
    return es5(js), ""


@check("ES6 (--real) real rows of bac techno and pro")
def c6(js, real, browser):
    return es6() if real else ([], "skipped: --real")


@check("ES7 (--browser) phone: the card and the formation page show the same large figure")
def c7(js, real, browser):
    if not browser:
        return [], "skipped: --browser"
    if not DB.is_file() or not shutil.which("node"):
        return ["Playwright, node or the warehouse is missing"], ""
    return es7(), "two formations"


@check("ES8 mutation test: every seeded bug is caught by the check it targets")
def c8(js, real, browser):
    manque = []
    for cible, nom, a, b in MUTANTS:
        if js.count(a) != 1:
            manque.append((nom, "anchor", js.count(a)))
        elif not PURS[cible](js.replace(a, b)):
            manque.append(nom)
    n = len(MUTANTS)
    if real:
        m = _MES.get("m") or mesure()
        _MES["m"] = m
        for nom, a, b in MUTANTS_REELS:
            n += 1
            if js.count(a) != 1 or not tient(js.replace(a, b), m)[0]:
                manque.append((nom, js.count(a)))
        # an estimator that degrades (every estimate a fifth lower), and a year with almost nothing published
        for nom, faux in (("a worse estimator", {**m, "bt": [(0.8 * x[0], *x[1:]) for x in m["bt"]]}), ("nothing to compare with", {**m, "bp": m["bp"][:50]}),
                          ("the 100 % estimates often wrong", {**m, "bt": [(x[0], 60, *x[2:]) if x[0] >= 100 else x for x in m["bt"]]})):
            n += 1
            if not tient(js, faux)[0]:
                manque.append(nom)
    return manque, f"{n - len(manque)}/{n} caught"


@check("ES9 how wrong the estimate can be: one sentence by the number of candidates, in the closed fold only, never at 100 % nor for a bac général")
def c9(js, real, browser):
    return es9(js), ""


@check("ES10 (--real) each sentence is true for its readers: the estimate against the published rate of the bac, techno and pro apart")
def c10(js, real, browser):
    if not real:
        return [], "skipped: --real"
    bad, lu = es10(js)
    bad2, _, vus = cas_reels(js)
    return bad + bad2, f"{lu}; {vus} real folds carry the sentence of their size, no bac général reader has one"


@check("ES11 (--browser) 320, 360, 390 px and a computer, light and dark: the fold of each size, of an estimate of 100 %, of a bac général student")
def c11(js, real, browser):
    if not browser:
        return [], "skipped: --browser"
    if not DB.is_file() or not shutil.which("node"):
        return ["Playwright, node or the warehouse is missing"], ""
    return es11(js)


def run(real: bool = False, browser: bool = False, checks: set | None = None) -> list[dict]:
    js, out = JS.read_text(encoding="utf-8"), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        try:
            bad, dit = fn(js, real, browser)
        except Exception as e:                                   # noqa: BLE001  a crash is a failure, named
            bad, dit = [f"{type(e).__name__}: {str(e)[-400:]}"], ""
        out.append({"check": fn.check_name, "ok": not bad, "detail": str(bad)[:900] if bad else dit})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    a = ap.parse_args()
    res = run(a.real, a.browser)
    for x in res:
        print("PASS" if x["ok"] else "FAIL", x["check"], "·" if x["ok"] else "\n       ", x["detail"])
    sys.exit(0 if all(x["ok"] for x in res) else 1)
