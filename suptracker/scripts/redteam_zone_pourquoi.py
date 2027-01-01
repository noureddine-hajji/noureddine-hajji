"""Red team of « Pourquoi cette zone ? » (owner, 2026-12-04): each zone explained by the very rule that set it.

    python scripts/redteam_zone_pourquoi.py [--db PATH] [--real] [--browser] [--checks ZW1,ZW2]

The explanation re-reads the zone in the browser from the row's `lec` (the ingredients the map and Mes vœux already carry) with the
functions that set it (lecAt, classifyZone, zoneOf, withinBand): the rate the zone was read on, the share of admits at or below the
student's level, each beside the thresholds of ZONE_RULES, then the rule that decided, why the zone is uncertain, a small cohort, a
« large » sécurité. It is shown only when the re-reading gives the zone the page shows: never a second answer, never a chance.

  ZW1 crafted rows: every zone, an uncertain one (interval, then the average's other hypothesis), a small cohort, a large sécurité,
      a closed or fragile row, a missing share or rate: the right reason, the badge's own name (« Sécurité incertaine » on a small
      cohort), the verdict of each axis from its true value, a printed value never on the wrong side of a threshold, escaped
  ZW2 a row whose zone or uncertainty the page did not read this way gets NO explanation (never a second answer)
  ZW3 the warehouse (independent oracle: journey.stage2 in Python): every row of sampled types, bac général / techno / pro, with and
      without an average, gets an explanation whose zone, share and rate are the server's, and whose verdicts follow ZONE_RULES
  ZW4 the page: Mes vœux's zone cell, the formation page's Plan B card (id « zone-why », not inline, only with a stored profile), the
      zone tile opens it (data-goto-card, a folded <details> opens), the Plan B target carries `lec` (server and the local twin), the
      « bonne nouvelle » sentence is never said of a small-cohort sécurité; 44 px summary; the stacked cell left-aligned
  ZW5 the words: vouvoiement, no chance or probability, ZONE_NOT_CHANCE closes it, sentences of at most 30 words, no internal name
  ZW6 docs and wiring: test file and CI duration, README section, CLAUDE.md rule, nightly browser suite
  ZW7 browser (--browser or --real with a server): a bac général profile with an average on Mes vœux and on a formation page (the zone
      tile opens the explanation), a bac techno profile; one explanation per situated vœu; 0 JS error
  ZW8 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
import nodefile  # noqa: E402

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
HOSTILE = '<img src=x onerror="alert(1)">'


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False, js: str | None = None, css: str | None = None, py: dict | None = None,
                 browser: bool = False):
        self.db, self.real, self.browser = db, real, browser
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.css = css if css is not None else (STATIC / "style.css").read_text()
        self.py = py if py is not None else {"planb": (ROOT / "suptracker" / "planb.py").read_text()}


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


NAMES = ("esc", "fmt", "isNum", "pct1", "POS_WIDE", "posWide", "ZONES", "ZONE_RULES", "MIN_BOUNDS_N", "BANDS", "BAND_SIGMA", "erf", "wilsonCI", "seriesPos", "lecAt",
         "zoneOf", "classifyZone", "withinBand", "tauxZone", "mentionWho", "SMALL_COHORT", "SMALL_COHORT_TXT", "ZONE_NOT_CHANCE",
         "zwNum", "zoneSerie", "routeSolide", "ROUTE_SINON", "zoneWhyData", "ZW_NO_ZONE", "zonePublie", "ZONE_BAC_NOM", "zonePublieTxt", "ficheTxt", "avantTxt", "FIAB_ZONES", "presSeuil", "sautDe", "fiabiliteOf", "isLarge", "lire", "presSeuilDe", "mentionShareOf", "cartePosition", "ZERO_RARE", "zeroCampsTxt", "zeroPublieTxt",
         "smallCohortTxt", "plafondTxt", "TENUE_FAM", "TENUE_TAUX", "tenueOf", "sautTxt", "zoneWhyHtml")


def node(js: str, prog: str, data):
    # the page's lectureOf reads the stored profile: here the profile IS the reading ({band, g}); the page's call is checked in ZW4
    src = "\n".join(top(js, n) for n in NAMES) + "\nconst lectureOf = (p) => p, lastYear = () => 2025;\nconst IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog
    r = nodefile.run(["node", "-e", src], input=json.dumps(data), capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


RUN = """process.stdout.write(JSON.stringify(IN.map(([f, p]) => {
  const d = zoneWhyData(f, p);
  return [d, zoneWhyHtml(f, p, "zone-why")];
})));"""

R_ = {"hors_profil_cdf": 0.02, "ambitieux_access": 30.0, "ambitieux_cdf": 0.15, "securite_access": 70.0, "securite_cdf": 0.50,
      "large_access": 85.0, "large_cdf_lo": 0.60}
LABEL = {"securite": "Vœu de sécurité", "cible": "Vœu cible", "ambitieux": "Vœu ambitieux", "hors_profil": "Hors-profil"}
UNC = {"securite": "Sécurité incertaine", "cible": "Cible incertaine", "ambitieux": "Ambitieux incertain",
       "hors_profil": "Hors-profil incertain"}   # audit 8 sixth pass (AF3)


def lec(n, kt, kb=0, s=None, ferme=False, fragile=False):
    return {"n": n, "kt": kt, "kb": kb, "s": s or [], "ferme": ferme, "fragile": fragile}


def text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("&#39;", "'").replace("&quot;", '"').strip()


def num(s: str) -> float:
    return float(s.replace(" ", "").replace(" ", "").replace(",", "."))


def verify(html: str, zone: str, taux: float, share: float, unc: bool, small: bool, avg: bool, saut: bool = False, spe: bool = False) -> list:
    """The explanation's text against the TRUE values (an independent reading of ZONE_RULES)."""
    bad = []
    t = text(html)
    m = re.search(r"Taux retenu : ([\d\s,. ]+) %", t)
    rare = re.search(r"Taux retenu : (aucune|une seule) proposition \(fiche Parcoursup \d{4}, pour (\d+) candidats", t)      # audit 11, PR 1: no printed rate
    if rare:                                                          # the count in words, against the true rate (0 or 1 over the candidates)
        m = re.match(r"([\d]+) %", ("0" if rare[1] == "aucune" else str(100 // int(rare[2]))) + " %")
    m2 = re.search(r"(?:Admis avec votre mention ou moins|Admis sous votre moyenne, valeur retenue pour la zone) : ([\d\s,. ]+) %", t)
    if not m or not m2:
        return [("no figures", t[:200])]
    pt, ps = num(m.group(1)), num(m2.group(1))
    for v, p, thr in ((taux, pt, (30, 70, 85)), (100 * share, ps, (2, 15, 50, 60))):
        if any((v < x) != (p < x) for x in thr):
            bad.append(("printed across a threshold", v, p))
        if abs(v - p) > 0.51:
            bad.append(("printed value", v, p))
    rv = ("Sous 30 %" if taux < 30 else "70 % ou plus" if taux >= 70 else "Entre 30 % et 70 %")
    sv = ("Moins de 2 %" if share < 0.02 else "Moins de 15 %" if share < 0.15 else "50 % ou plus" if share >= 0.5 else "Entre 15 % et 50 %")
    if rv not in t or sv not in t:
        bad.append(("axis verdicts", rv, sv, t[:300]))
    # audit 8 ninth pass: the conclusion names the badge as printed since 2026-12-16 (category, then « fiabilité : … »), never the
    # retired « Sécurité incertaine »: a weak reading is « moyenne » or « faible », a plain one « forte »
    # owner, 2026-12-27: under 5 points from the threshold that holds a cible or an ambitieux, « moyenne » too, and the text says why
    # sprint 12: only where the rate decides: never where the share of admits holds the zone on the other side of the limit too
    pres = (30 if (zone == "ambitieux" and 25 < taux < 30 and share >= 0.15) or (zone == "cible" and 30 <= taux < 35)
            else 70 if zone == "cible" and 65 < taux < 70 and (share >= 0.5 or spe) else None)
    said = re.search(r"Taux proche d'une limite de zone : il est à moins de 5 points du repère de (\d+) %", t)
    if (int(said[1]) if said else None) != (None if unc else pres):
        bad.append(("near a threshold", zone, taux, pres, said and said[0]))
    # owner, 28 December 2026: the bac's published rate changed band in one year: « moyenne » too, with the two rates (red team saut)
    saut = saut and zone in ("cible", "ambitieux")
    if bool(re.search(r"Le taux publié pour les bacs .*? est passé de|En \d{4}, le taux publié pour les bacs", t)) != (saut and not unc):
        bad.append(("the change of band", zone, taux, saut))
    weak = unc or small or pres is not None or saut
    m3 = re.search(r"Donc « (.*?) »", t)
    got = m3.group(1) if m3 else None
    if not got or not got.startswith(LABEL[zone]) or any(u in got for u in UNC.values()) \
            or (weak and not re.search(r"fiabilité : (moyenne|faible)$", got)) or (not weak and not got.endswith("fiabilité : forte")):
        bad.append(("conclusion", LABEL[zone], weak, got, t[:300]))
    if ("Admis sous votre moyenne" in t) != avg:
        bad.append("average label")
    if "jamais une chance d'admission" not in t:
        bad.append("not-a-chance line")
    return bad


# --------------------------------------------------------------------------------------------------- ZW1 crafted rows
def crafted():
    """(row, profile, expected zone or None for no explanation, expected reason words)."""
    rows = []
    base = {"serie": "bg", "uncertain": False, "large": False, "small_cohort": False, "taux_zone": None, "taux_zone_source": None}
    def R(z, taux, L, **kw):
        return {**base, "zone": z, "taux_acces_ens": taux, "lec": L, **kw}
    rows.append((R("securite", 80, lec(4000, 2400)), None, "securite", ["les deux repères de la sécurité"]))
    rows.append((R("cible", 50, lec(4000, 2400)), None, "cible", ["pas les deux repères"]))
    rows.append((R("cible", 80, lec(4000, 1600)), None, "cible", ["Entre 15 % et 50 %"]))
    rows.append((R("ambitieux", 20, lec(4000, 2400)), None, "ambitieux", ["Sous 30 %"]))
    rows.append((R("ambitieux", 80, lec(4000, 400)), None, "ambitieux", ["Moins de 15 %"]))
    rows.append((R("hors_profil", 80, lec(4000, 40)), None, "hors_profil", ["passe avant le taux"]))
    # interval: 9 admits of 18, share 0.5 exactly on the sécurité threshold: the interval crosses it
    rows.append((R("securite", 80, lec(18, 9), uncertain=True), None, "securite", ["Incertaine : avec ce nombre d'admis", "Vœu cible"]))
    rows.append((R("securite", 80, lec(4000, 2400), small_cohort=True), None, "securite", ["Lecture moins solide", "jamais comptée comme sécurité solide"]))
    rows.append((R("securite", 90, lec(4000, 3200), large=True), None, "securite", ["Sécurité large"]))
    # the average's other hypothesis: a band's own admits swing the share across 50 %
    # (13.5 in AB: normal w = 0.78, uniform w = 0.75; a large cohort keeps the interval off the threshold)
    rows.append((R("securite", 80, lec(400000, 219000, 80000), uncertain=True), {"band": "ab", "g": 13.5}, "securite", ["votre moyenne peut se placer", "Vœu cible"]))
    rows.append((R("non_ouvert", 80, lec(4000, 2400, ferme=True)), None, "non_ouvert", ["Pas de zone", "bac général"]))
    rows.append((R("indetermine", 80, lec(4000, 2400, fragile=True), serie="bt", uncertain=True), None, "indetermine", ["moins de 20 candidats"]))
    rows.append((R("indetermine", 80, lec(0, 0), uncertain=True), None, "indetermine", ["mentions au bac des admis ne sont pas publiées"]))
    rows.append((R("indetermine", None, lec(4000, 2400), uncertain=True), None, "indetermine", ["taux d'accès de cette formation n'est pas publié"]))
    # the pair rate, its session hostile: escaped; the official rate is not the one the zone read
    rows.append((R("securite", 40, lec(4000, 2400), taux_zone=75, uncertain=True, taux_zone_source={"source": "paire", "taux": 75, "session": HOSTILE}),
                 None, "securite", ["taux de vos deux spécialités", "moins de 10 points du repère", "Sous 80 %, une sécurité n'est jamais comptée solide"]))   # owner, 2026-12-24
    rows.append((R("cible", 69.6, lec(4000, 2400), pres_seuil=True), None, "cible", ["Entre 30 % et 70 %"]))      # never printed « 70 % »
    for z, x, w in (("cible", 30, 30), ("cible", 34.9, 30), ("cible", 65.1, 70), ("ambitieux", 25.1, 30)):      # owner, 2026-12-27
        rows.append((R(z, x, lec(4000, 2400), pres_seuil=True), None, z, [f"du repère de {w} %", "au mieux moyenne"]))
    rows.append((R("cible", 65, lec(4000, 2400)), None, "cible", ["fiabilité : forte"]))
    for z, x, k in (("cible", 68, 1600), ("ambitieux", 28, 400)):              # sprint 12: near a limit of the rate, held by the share of admits
        rows.append((R(z, x, lec(4000, k), pres_seuil=False), None, z, ["fiabilité : forte"]))
    rows.append((R("cible", 69.96, lec(4000, 2400), pres_seuil=True), None, "cible", ["Entre 30 % et 70 %"]))     # one decimal: never « 70,0 % »
    rows.append((R("securite", 70, lec(4000, 2400), uncertain=True), None, "securite", ["70 % ou plus"]))        # the threshold itself is in
    rows.append((R("securite", 80, lec(4000, 2400), serie="bt"), None, "securite", ["accès estimé de votre bac"]))
    return rows


BANDS = {"sansmention": (8, 12, 11), "ab": (12, 14, 13), "b": (14, 16, 15), "tb": (16, 18, 17), "tbf": (18, 20, 19)}


def w_normal(g, band):
    """withinBand, written again: the truncated normal (sigma 1) centred on the band, its cumulative share at g."""
    import math
    lo, hi, mid = BANDS[band]
    phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))  # noqa: E731
    x = min(max(g, lo), hi)
    return (phi(x - mid) - phi(lo - mid)) / (phi(hi - mid) - phi(lo - mid))


def _expect(js, rows):
    out = node(js, RUN, [[r, p] for r, p, _, _ in rows])
    bad = []
    for (f, p, want, words), (d, html) in zip(rows, out):
        if want is None:
            if html:
                bad.append(("an explanation where none is due", f["zone"]))
            continue
        if not d or d["zone"] != want or not html:
            bad.append(("zone", want, d and d["zone"]))
            continue
        t = text(html)
        for w in words:
            if w not in t:
                bad.append(("reason", want, w, t[:260]))
        if "<img" in html or "onerror" in html.replace("onerror=&quot;", ""):
            bad.append("unescaped")
        if want in LABEL:
            L = f["lec"]
            w = w_normal(p["g"], p["band"]) if p else 1.0
            share = (L["kt"] - (1 - w) * L["kb"]) / L["n"]                    # no series bounds in these rows: the all-bacs share
            if abs(share - d["share"]) > 1e-9:
                bad.append(("not the zone's share", share, d["share"]))
            bad += verify(html, want, d["taux"], share, f["uncertain"], f["small_cohort"], bool(p))
    return bad


@check("ZW1 crafted rows: every zone and reason, the badge's own name, verdicts from the true values, thresholds never crossed by rounding, escaped")
def zw1(c: Ctx):
    rows = crafted()
    bad = _expect(c.js, rows)
    return not bad, f"{len(rows)} rows; problems {bad[:4]}"


@check("ZW2 a row the page did not read this way gets no explanation (never a second answer)")
def zw2(c: Ctx):
    base = {"serie": "bg", "large": False, "small_cohort": False, "taux_zone": None, "taux_zone_source": None, "taux_acces_ens": 80}
    rows = [({**base, "zone": "cible", "uncertain": False, "lec": lec(4000, 2400)}, None, None, []),          # the re-reading says sécurité
            ({**base, "zone": "securite", "uncertain": True, "lec": lec(4000, 2400)}, None, None, []),       # not uncertain here
            ({**base, "zone": "securite", "uncertain": False, "lec": lec(18, 9)}, None, None, []),           # uncertain here
            ({**base, "zone": "securite", "uncertain": False}, None, None, []),                              # no ingredients
            ({**base, "zone": "cible", "uncertain": False, "lec": lec(4000, 2400, ferme=True)}, None, None, [])]
    bad = _expect(c.js, rows)
    return not bad, f"problems {bad[:4]}"


# --------------------------------------------------------------------------------------------------- ZW3 the warehouse
def sample(con, latest, k):
    return [r[0] for r in con.execute("""SELECT r.spe_type_key FROM core.taxonomy_link t JOIN core.taxonomy_rule r USING (rule_id)
        WHERE t.session = ? AND r.spe_type_key IS NOT NULL GROUP BY 1 HAVING count(*) BETWEEN 5 AND 600 ORDER BY hash(r.spe_type_key || 'zw') LIMIT ?""",
        [latest, k]).fetchall()]


@check("ZW3 the warehouse: every row of sampled types (3 bacs, with and without an average) explained with the server's zone, share and rate")
def zw3(c: Ctx):
    import duckdb
    from suptracker import journey as J
    if not Path(c.db).exists():
        return True, "skipped (no warehouse)"
    con = duckdb.connect(str(c.db), read_only=True)
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    tks = sample(con, latest, 8 if c.real else 6)
    cases, want = [], []
    for serie, dkey in (("bg", "MATHS+SES"), ("bt", None), ("bp", None)):
        for tk in tks:
            for band, g in ((("ab", None), ("b", 15.3)) if serie == "bg" else (("ab", None),)):
                res = J.stage2(con, dkey, band, tk, None, serie=serie, moyenne=g)
                for f in res["formations"]:
                    f = json.loads(json.dumps(f, default=float))
                    cases.append([f, {"band": band, "g": g} if g is not None else None])
                    sp = f.get("spos")
                    want.append((f["zone"], f.get("taux_zone"), sp["cdf_used"] if sp else f.get("cdf"), f["uncertain"],
                                 bool(f.get("small_cohort")), g is not None, bool(f["lec"]["saut"]), bool(f["lec"]["spe"])))
    con.close()
    if not cases:
        return False, "no rows sampled"
    out = node(c.js, RUN, cases)
    bad, n_read = [], 0
    for (z, tz, share, unc, small, avg, saut, spe), (d, html) in zip(want, out):
        if not d or d["zone"] != z or not html:
            bad.append(("no or another explanation", z, d and d["zone"]))
            continue
        if z in LABEL:
            n_read += 1
            if abs(d["taux"] - tz) > 1e-9 or abs(d["share"] - share) > 1e-9:
                bad.append(("not the server's figures", z, tz, d["taux"], share, d["share"]))
            bad += verify(html, z, tz, share, unc, small, avg, saut, spe)
    return not bad, f"{len(cases)} rows ({n_read} situated) of {len(tks)} types; problems {bad[:4]}"


# --------------------------------------------------------------------------------------------------- ZW4 the page
@check("ZW4 the page: Mes vœux's zone cell, the Plan B card (id zone-why, profile only, not inline), the tile opens it, `lec` on the target, small cohort never « bonne nouvelle »")
def zw4(c: Ctx):
    js, bad = c.js, []
    vx = top(js, "viewVoeux")
    if '${v.status === "ok" ? zoneWhyHtml(v, prof) : ""}${v.status === "ok" ? zoneAxisNote(' not in vx:
        bad.append("Mes vœux's zone cell")
    pb = top(js, "loadPlanB")
    if 'const why = !opts.inline && p ? zoneWhyHtml(d.target, pbProf, "zone-why") : "";' not in pb or "${head}${why}${body}" not in pb:
        bad.append("the Plan B card")
    if "d.target && d.target.small_cohort" not in pb or pb.index("d.target && d.target.small_cohort") > pb.index("Bonne nouvelle"):
        bad.append("a small-cohort sécurité called « bonne nouvelle »")
    if '` id="sum-zone" data-goto-card="zone-why"${ficheLic(d, prof)}`' not in top(js, "summaryBand"):
        bad.append("the zone tile does not lead to the explanation")
    if 'if (card && card.tagName === "DETAILS") card.open = true;' not in top(js, "bindTabs"):
        bad.append("the explanation stays folded when the tile is tapped")
    if "target: { ...unpool(t), lec: d.target.lec }" not in top(js, "planBLocal"):
        bad.append("the local Plan B twin drops the target's lec")
    if 't_view = {**_view(target, None), "lec": target["lec"]}' not in c.py["planb"]:
        bad.append("the server's Plan B target carries no lec")
    if "function lire(L, taux, band, g, bg) {\n  const w = withinBand(g, band), wu = withinBand(g, band, \"uniforme\");\n  const at = (ww) => lecAt(L, ww);" not in js:
        bad.append("the zone and its explanation do not share lecAt")
    css = re.sub(r"\s+", " ", c.css)
    if ".zwhy > summary { cursor: pointer; min-height: 44px;" not in css or "table.stack td[data-label] .zwhy { clear: both; }" not in css \
            or ".zwhy { margin: 6px 0 0; font-size: var(--fs-sm); text-align: left; }" not in css:
        bad.append("the summary's 44 px or the stacked cell's alignment")
    return not bad, f"problems {bad}"


# --------------------------------------------------------------------------------------------------- ZW5 the words
BANNED = (r"\btu\b", r"\bton\b", r"\btes\b", r"\bta\b", r"\btoi\b", r"probabilit", r"chances? d'(?:être|etre) admis", r"\bdoublette",
          r"cdf", r"taux_zone", r"lec\b", r"\bReconnu\b", r"néo-bachelier")


@check("ZW5 the words: vouvoiement, no chance or probability, ZONE_NOT_CHANCE closes it, sentences of at most 30 words, no internal name")
def zw5(c: Ctx):
    rows = crafted()
    out = node(c.js, RUN, [[r, p] for r, p, _, _ in rows])
    bad = []
    for (_, html) in out:
        t = text(html)
        if not t:
            continue
        if not t.endswith("ce n'est jamais une chance d'admission."):
            bad.append(("the closing line", t[-80:]))
        for pat in BANNED:
            if re.search(pat, t.replace("Taux retenu", ""), re.I):
                bad.append((pat, t[:120]))
        for sent in re.split(r"(?<=[.!?])\s+", t):
            if len(sent.split()) > 30:
                bad.append(("long sentence", sent[:120]))
    return not bad, f"problems {bad[:4]}"


# --------------------------------------------------------------------------------------------------- ZW6 docs
@check("ZW6 docs and wiring: test file and CI duration, README section, CLAUDE.md rule, nightly browser suite")
def zw6(c: Ctx):
    bad = []
    if not (ROOT / "tests" / "test_zone_pourquoi.py").exists():
        bad.append("test file")
    if "tests/test_zone_pourquoi.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()):
        bad.append("CI duration")
    if "Pourquoi cette zone" not in (ROOT / "README.md").read_text():
        bad.append("README")
    if "Pourquoi cette zone" not in memoire.texte():
        bad.append("CLAUDE.md")
    import browser_nightly as BN
    if not any("zone_pourquoi" in str(s) for s in BN.SUITE):
        bad.append("nightly browser suite")
    if "zone_pourquoi" not in BN.SECONDS:
        bad.append("browser seconds")
    return not bad, f"problems {bad}"


# --------------------------------------------------------------------------------------------------- ZW7 browser
BROWSER = r"""
const { chromium } = require('playwright');
const base = process.argv[1], P = JSON.parse(process.argv[2]);
(async () => {
  const b = await chromium.launch(); const errs = []; const out = {};
  for (const [name, profile, codes] of P) {
    const ctx = await b.newContext({ viewport: { width: 393, height: 851 }, isMobile: true, hasTouch: true });
    await ctx.addInitScript(([pr, cs]) => { try { localStorage.setItem('profile', JSON.stringify(pr)); localStorage.setItem('voeux', JSON.stringify(cs)); } catch (e) {} }, [profile, codes]);
    const p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(name + ': ' + e.message));
    await p.goto(base + '/#/voeux');
    await p.waitForSelector('table.vx-table td[data-label="Zone"]', { timeout: 90000 }).catch(() => {});
    await p.waitForTimeout(1500);
    const cells = await p.$$eval('table.vx-table td[data-label="Zone"]', (tds) => tds.map((td) => ({ badge: !!td.querySelector('.zbadge'), why: !!td.querySelector('details.zwhy'),
      text: (td.querySelector('details.zwhy') || { textContent: '' }).textContent })));
    await p.goto(base + '/#/f/' + codes[0]);
    await p.waitForSelector('#zone-why', { timeout: 90000 }).catch(() => {});
    const before = await p.$eval('#zone-why', (d) => d.open).catch(() => null);
    await p.click('#sum-zone').catch(() => {});
    await p.waitForTimeout(600);
    const after = await p.$eval('#zone-why', (d) => d.open).catch(() => null);
    const inView = await p.$eval('#zone-why', (d) => { const r = d.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight; }).catch(() => false);
    const sumH = await p.$eval('#zone-why > summary', (s) => s.getBoundingClientRect().height).catch(() => 0);
    out[name] = { cells, before, after, inView, sumH };
    await ctx.close();
  }
  await b.close();
  process.stdout.write(JSON.stringify({ out, errs }));
})();
"""


def browser_codes(db: Path, serie: str) -> list[str]:
    import duckdb
    from suptracker import journey as J
    con = duckdb.connect(str(db), read_only=True)
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    from suptracker import liste as LI
    absent = set(LI.absentes(con)["codes"])               # audit 11: a formation off the newest map has no zone, so nothing to explain
    codes = []
    for tk in sample(con, latest, 12):
        res = J.stage2(con, "MATHS+SES" if serie == "bg" else None, "b", tk, None, serie=serie)
        codes += [f["cod_aff_form"] for f in res["formations"] if f["zone"] in LABEL and f["cod_aff_form"] not in absent][:2]
        if len(codes) >= 4:
            break
    con.close()
    return codes[:4]


@check("ZW7 browser (--browser): bac général with an average and bac techno, Mes vœux and the formation page; the tile opens the explanation; 0 JS error")
def zw7(c: Ctx):
    import os
    import socket
    import subprocess
    if not c.browser:
        return True, "skipped (run with --browser)"
    P = [["bg", {"statut": "terminale", "serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "b", "moyenne": 15.3, "academie": ""}, browser_codes(c.db, "bg")],
         ["bt", {"statut": "terminale", "serie": "bt", "mention": "b", "academie": ""}, browser_codes(c.db, "bt")]]
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                           cwd=str(ROOT), env={**os.environ, "SUPTRACKER_DB": str(c.db)})
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}", json.dumps(P)], capture_output=True, text=True, timeout=600)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-400:]
    o = json.loads(r.stdout)
    bad = list(o["errs"])
    for name, v in o["out"].items():
        if not v["cells"] or not all(x["why"] for x in v["cells"] if x["badge"]):
            bad.append((name, "a situated vœu without its explanation", len(v["cells"])))
        if any("jamais une chance d'admission" not in x["text"] for x in v["cells"] if x["why"]):
            bad.append((name, "the not-a-chance line"))
        if v["before"] is not False or v["after"] is not True or not v["inView"]:
            bad.append((name, "the tile does not open the explanation in sight", v["before"], v["after"], v["inView"]))
        if v["sumH"] < 44:
            bad.append((name, "summary under 44 px", v["sumH"]))
    n = sum(len(v["cells"]) for v in o["out"].values())
    return not bad, f"{n} vœux read in two profiles; problems {bad[:4]}"


# --------------------------------------------------------------------------------------------------- ZW8 mutation test
def _mut(s: str, old: str, new: str) -> str:
    assert s.count(old) >= 1, old
    return s.replace(old, new, 1)


def mutants(js: str, css: str, py: dict):
    yield "ZW1", "the near threshold unsaid", dict(js=_mut(js, "  if (!x.unc && presSeuil(f)) more.push(", "  if (false) more.push("))
    yield "ZW1", "the wrong threshold named", dict(js=_mut(js, "x.taux < R.ambitieux_access + R.pres_seuil ? R.ambitieux_access : R.securite_access", "R.securite_access"))
    yield "ZW1", "the badge's name dropped", dict(js=_mut(js, 'const label = `${ZONES[x.zone].label}${fl ? ` · fiabilité : ${fl}` : ""}`;', "const label = ZONES[x.zone].label;"))
    yield "ZW1", "the retired uncertain name", dict(js=_mut(js, 'const label = `${ZONES[x.zone].label}${fl ? ` · fiabilité : ${fl}` : ""}`;', "const label = weak && ZONES[x.zone].unc ? ZONES[x.zone].unc : ZONES[x.zone].label;"))
    yield "ZW1", "rounding across a threshold", dict(js=_mut(js, "if (thr.every((t) => (v < t) === (r < t))) return", "if (true) return"))
    yield "ZW1", "the rate's verdict at >", dict(js=_mut(js, "x.taux >= R.securite_access ? `${fmt(R.securite_access)} % ou plus", "x.taux > R.securite_access ? `${fmt(R.securite_access)} % ou plus"))
    yield "ZW1", "the share's verdict wrong", dict(js=_mut(js, "x.share < R.ambitieux_cdf ? `Moins de ${P(R.ambitieux_cdf)}", "x.share < R.hors_profil_cdf ? `Moins de ${P(R.ambitieux_cdf)}"))
    yield "ZW1", "the official rate read", dict(js=_mut(js, "const taux = tauxZone(f), w = avg", "const taux = f.taux_acces_ens, w = avg"))
    yield "ZW1", "the session unescaped", dict(js=_mut(js, "return open(`<ul class=\"zwhy-list\">${lines.join(\"\")}</ul>", "return open(`<ul class=\"zwhy-list\">${lines.join(\"\").replace(/&lt;/g, \"<\")}</ul>"))
    yield "ZW1", "small cohort unsaid", dict(js=_mut(js, "  if (x.small) more.push(", "  if (false) more.push("))
    yield "ZW1", "the average's uncertainty unsaid", dict(js=_mut(js, "if (cu.zone !== c.zone) { unc = \"moyenne\"; alt = cu.zone; altShare = u.cz; }", "if (false) { unc = \"moyenne\"; alt = cu.zone; altShare = u.cz; }"))
    yield "ZW1", "fragile read as a zone", dict(js=_mut(js, "  if (L.fragile) return f.zone === \"indetermine\" ? { zone: \"indetermine\", why: \"fragile\" } : null;\n", ""))
    yield "ZW1", "the band's top always", dict(js=_mut(js, "w = avg ? withinBand(lc.g, lc.band) : 1", "w = 1"))
    yield "ZW2", "a second answer", dict(js=_mut(js, "  if (c.zone !== f.zone || !!unc !== !!f.uncertain) return null;\n", ""))
    yield "ZW4", "not in Mes vœux", dict(js=_mut(js, '${v.status === "ok" ? zoneWhyHtml(v, prof) : ""}${v.status === "ok" ? zoneAxisNote(', '${v.status === "ok" ? zoneAxisNote('))
    yield "ZW4", "on the default profile", dict(js=_mut(js, 'const why = !opts.inline && p ? zoneWhyHtml', 'const why = !opts.inline ? zoneWhyHtml'))
    yield "ZW4", "the tile leads nowhere", dict(js=_mut(js, '` id="sum-zone" data-goto-card="zone-why"${', '` id="sum-zone"${'))
    yield "ZW4", "stays folded", dict(js=_mut(js, 'if (card && card.tagName === "DETAILS") card.open = true;', ""))
    yield "ZW4", "local twin drops lec", dict(js=_mut(js, "target: { ...unpool(t), lec: d.target.lec }", "target: unpool(t)"))
    yield "ZW4", "server target without lec", dict(py={**py, "planb": _mut(py["planb"], 't_view = {**_view(target, None), "lec": target["lec"]}', "t_view = _view(target, None)")})
    yield "ZW4", "bonne nouvelle on a small cohort", dict(js=_mut(js, "body = d.target && d.target.small_cohort", "body = false"))
    yield "ZW4", "summary under 44 px", dict(css=_mut(css, ".zwhy > summary { cursor: pointer; min-height: 44px;", ".zwhy > summary { cursor: pointer;"))
    yield "ZW5", "a chance said", dict(js=_mut(js, '"Pas de zone : moins de 20 candidats de votre bac, trop peu pour lire un taux."', '"Pas de zone : tu as peu de chances, trop peu pour lire un taux."'))
    yield "ZW5", "the closing line dropped", dict(js=_mut(js, '<p class="muted small">${esc(ZONE_NOT_CHANCE)}</p></details>`;', "</details>`;"))


@check("ZW8 mutation test: every seeded bug is caught by the check it targets")
def zw8(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    base = [k for k in ("ZW1", "ZW2", "ZW4", "ZW5") if not by[k](c)[0]]
    if base:
        return False, f"the unmutated code fails {base}"
    missed, n = [], 0
    for k, name, kw in mutants(c.js, c.css, c.py):
        n += 1
        m = Ctx(c.db, False, js=kw.get("js", c.js), css=kw.get("css", c.css), py=kw.get("py", c.py))
        try:
            ok = by[k](m)[0]
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(name)
    return not missed, f"{n - len(missed)}/{n} caught; missed {missed}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None, browser: bool = False) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real, browser=browser)
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t, 1)})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None, browser=a.browser)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
