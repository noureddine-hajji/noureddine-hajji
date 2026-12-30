"""Red team of the zone's reliability (owner, 2026-12-16: « fiabilité : forte / moyenne / faible », beside the zone's category).

    python scripts/redteam_fiabilite.py [--checks FB1,FB5]

  FB1 server rule: every stage-2 row's `fiabilite` re-derived independently: « faible » when the reading itself hesitates (the
      zone re-read from its ingredients, without an average, is uncertain), « moyenne » for every other uncertain or small-cohort
      zone, « forte » otherwise, none outside a reading zone; since 2026-12-27 « moyenne » too for a « cible » or « ambitieux » whose
      rate is under 5 points from the threshold that holds it (written here again, on its own numbers); a « forte » sécurité is EXACTLY a « sécurité solide » (the alert's
      rule, unchanged); the three levels all occur on the real warehouse for a bac général and a STI2D student
  FB2 page twin: fiabiliteOf / lire / relire read the same level as the server for an average (stage 2 with that average)
  FB3 wiring: zoneBadgeOf and the search card print the category then « fiabilité : … », never « incertaine » in the name beside
      it; the map carries `hesitantes` (carte.zones); Plan B and Mes vœux views carry hesite and fiabilite; the one-page list
      counts its sécurités by reliability, « forte » being the server's sure count
  FB4 wording: the three help texts are short, vouvoyés, never a chance of admission; « forte » says it is a « sécurité solide »
  FB6 near a threshold (owner, 2026-12-27): the edges, the side where the share decides, server = page; a search card reads the map's
      `proches` (stage 2's own rows, with and without an average); « Pourquoi cette zone ? » and the tile say the reason; the solid
      sécurité is untouched. Since sprint 12 a zone the share of admits holds is
      not lowered: the share is read again from the counts, server, page (with an average too) and map; the answer is served (`pres_seuil`)
  FB7 the evidence, re-measured: on the rates the fiches publish for each bac, a rate near a threshold crosses it at the next campaign
      clearly more often than a rate ten points away or more
  FB5 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from redteam_audit8g import con, node, top  # noqa: E402  (the same Node and warehouse helpers)

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
ZS = ("securite", "cible", "ambitieux", "hors_profil")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, **over):
        self.js = over.get("js", (STATIC / "app.js").read_text())
        self.journey = over.get("journey", (PKG / "journey.py").read_text())
        self.carte = over.get("carte", (PKG / "carte.py").read_text())
        self.planb = over.get("planb", (PKG / "planb.py").read_text())
        self.voeux = over.get("voeux", (PKG / "voeux.py").read_text())
        self.calibration = over.get("calibration", (PKG / "calibration.py").read_text())

    def mod(self, name: str):
        import importlib
        import types
        real = importlib.import_module(f"suptracker.{name}")
        src = getattr(self, name)
        if src == (PKG / f"{name}.py").read_text():
            return real
        m = types.ModuleType(f"suptracker._mut_{name}")
        m.__package__ = "suptracker"
        sys.modules[m.__name__] = m
        try:
            exec(compile(src, f"<mutant {name}>", "exec"), m.__dict__)  # noqa: S102 - our own source, one edit seeded
        finally:
            sys.modules.pop(m.__name__, None)
        return m


def near(z, t, part, spe=False) -> bool:
    """The owner's rule of 2026-12-27, written again on its own numbers: 25-30 % for an ambitieux, 30-35 and 65-70 % for a cible; and (sprint 12) only
    where the rate decides: the share the zone is read on lets the zone change on the other side of the limit. An ambitieux needs 15 % of the admits to
    become a cible, a cible half of them to become a sécurité (none on the student's own bac pro specialty row)."""
    if t is None or part is None:
        return False
    if z == "ambitieux":
        return 25 < t < 30 and part >= 0.15
    return z == "cible" and (30 <= t < 35 or (65 < t < 70 and (spe or part >= 0.5)))


def part_lue(f):
    """The share of admits a stage-2 row's zone is read on: its own bac's when its bounds are usable, else every bac's."""
    return f["spos"]["cdf_used"] if f.get("spos") else f.get("cdf")


def rows(c: Ctx, J, k):
    """(profile, row) for a bac général Maths + SES and a STI2D student, mention assez bien, on four types."""
    tks = [r[0] for r in k.execute("""SELECT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL
                                       GROUP BY 1 ORDER BY count(*) DESC LIMIT 4""").fetchall()]
    out = []
    for tk in tks:
        for serie, dkey, voie in (("bg", J.doublette_key("MATHS", "SES"), None), ("bt", None, "sti2d")):
            for f in J.stage2(k, dkey, "ab", tk, None, serie=serie, voie=voie)["formations"]:
                out.append((serie, f))
    return out + [("bg", f) for f in sans_mention(J, k)]


def sans_mention(J, k, moyenne=None) -> list:
    """A student without a mention, a quarter of the formations: where the share of the admits of the student's bac and that of every bac fall on two
    sides of a limit, near a threshold of the rate (10414: 31 % of all, 65 % of the bac général)."""
    cods = [r[0] for r in k.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
                                       AND (hash(cod_aff_form) % 4 = 0 OR cod_aff_form = '10414')""").fetchall()]
    types_ = [r[0] for r in k.execute("SELECT DISTINCT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL").fetchall()] + [J.SANS_TYPE]
    return J.stage2(k, J.doublette_key("HGGSP", "SES"), "sansmention", J.SANS_TYPE, serie="bg", only=cods, types=types_, limit=99999, villes=False,
                    moyenne=moyenne)["formations"]


def saute(z, lec) -> bool:
    """Owner, 28 December 2026: the bac's published rate changed band in one year (the flag itself is re-derived by redteam_saut SA1)."""
    return z in ("cible", "ambitieux") and bool(lec["saut"])


@check("FB1 server rule: forte / moyenne / faible re-derived; a forte sécurité is exactly a sécurité solide")
def fb1(c: Ctx):
    J = c.mod("journey")
    import suptracker.journey as JR
    bad = []
    table = [(("securite", False, False, False), "forte"), (("securite", False, True, False), "moyenne"),
             (("securite", False, False, True), "moyenne"), (("securite", True, True, False), "faible"),
             (("cible", True, True, True), "faible"), (("hors_profil", False, False, False), "forte"),
             (("cible", False, False, False, False, True), "moyenne"), (("ambitieux", True, False, False, False, True), "faible"),
             (("indetermine", False, False, False, False, True), None),
             (("indetermine", True, True, False), None), (("non_ouvert", False, False, False), None), ((None, False, False, False), None)]
    bad += [("fiabilite", a, J.fiabilite(*a), w) for a, w in table if J.fiabilite(*a) != w]
    k = con()
    if k is None or bad:
        return not bad, f"rule only (no warehouse); problems {bad[:3]}" if not bad else str(bad[:3])
    try:
        R = rows(c, J, k)
        seen, tenu = {}, {}
        for serie, f in R:
            z = f["zone"]
            if z not in ZS:
                if f.get("fiabilite") is not None:
                    bad.append((f["cod_aff_form"], z, f.get("fiabilite")))
                continue
            L = f["lec"]
            rd = JR.zone_reading(serie, "ab", L["kt"], L["n"], [], 1.0, L["s"])
            hes = JR.classify_zone(f["taux_zone"], rd["cdf_zone"], *rd["ci_zone"])["uncertain"]
            want = "faible" if hes else "moyenne" if f["uncertain"] or f["small_cohort"] or near(z, f["taux_zone"], part_lue(f), L["spe"]) or saute(z, L) else "forte"
            if f.get("fiabilite") != want or bool(f.get("hesite")) != hes:
                bad.append((serie, f["cod_aff_form"], z, f.get("fiabilite"), want))
            if f["pres_seuil"] != near(z, f["taux_zone"], part_lue(f), L["spe"]):
                bad.append(("pres_seuil", serie, f["cod_aff_form"], z, f["taux_zone"], part_lue(f)))
            tenu[serie] = tenu.get(serie, 0) + (near(z, f["taux_zone"], 1.0) and not f["pres_seuil"])
            solid = z == "securite" and not f["uncertain"] and not f["small_cohort"]
            if solid != (z == "securite" and f.get("fiabilite") == "forte"):
                bad.append(("solide≠forte", f["cod_aff_form"]))
            seen.setdefault(serie, set()).add(f.get("fiabilite"))
        vacuous = any(seen.get(s, set()) != {"forte", "moyenne", "faible"} for s in ("bg", "bt")) or not tenu.get("bg")
        return not bad and not vacuous, f"{len(R)} rows; near a limit but held by the share of admits {tenu}; levels seen {({s: sorted(v) for s, v in seen.items()})}; problems {bad[:3]}"
    finally:
        k.close()


PAGE = ("esc", "fmt", "isNum", "ZONES", "ZONE_RULES", "MIN_BOUNDS_N", "BANDS", "BAND_SIGMA", "erf", "wilsonCI", "seriesPos", "lecAt",
        "zoneOf", "classifyZone", "withinBand", "isLarge", "READ_ZONES", "FIAB_ZONES", "presSeuil", "presSeuilDe", "sautDe", "fiabiliteOf", "tauxZone", "lire", "relire", "relireVue")


@check("FB2 page twin: the page reads the server's level for an average")
def fb2(c: Ctx):
    J = c.mod("journey")
    k = con()
    if k is None:
        return True, "no warehouse"
    try:
        tk = k.execute("""SELECT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL
                          GROUP BY 1 ORDER BY count(*) DESC LIMIT 1""").fetchone()[0]
        dk = J.doublette_key("MATHS", "SES")
        cases, want = [], []
        # a bac général student and a STI2D one (the two-campaign and own-series rules make a sécurité « moyenne », never « faible »)
        for serie, d, voie in (("bg", dk, None), ("bt", None, "sti2d")):
            band = {f["cod_aff_form"]: f for f in J.stage2(k, d, "ab", tk, None, serie=serie, voie=voie)["formations"]}
            for g in (12.4, 13.6):
                got = []
                for f in J.stage2(k, d, "ab", tk, None, serie=serie, voie=voie, moyenne=g)["formations"]:
                    b = band.get(f["cod_aff_form"])
                    if b and b.get("lec") and f["zone"] in ZS:
                        got.append(([{**b, "serie": serie}, g], [f["zone"], f["fiabilite"], f["pres_seuil"]]))
                cases += [[*x, "ab"] for x, _ in got[:300]]
                want += [y for _, y in got[:300]]
        band = {f["cod_aff_form"]: f for f in sans_mention(J, k)}
        for f in sans_mention(J, k, 11.2):          # those near a limit: the share read with the average decides
            if f["zone"] in ("cible", "ambitieux") and near(f["zone"], f["taux_zone"], 1.0):
                cases.append([{**band[f["cod_aff_form"]], "serie": "bg"}, 11.2, "sansmention"])
                want.append([f["zone"], f["fiabilite"], f["pres_seuil"]])
        # relire (a formation's row) and relireVue (Mes vœux, a shared list, Plan B): the flag each returns must be the one read with the average, so the
        # row comes with the opposite flag
        out = node(c.js, PAGE, "IN.map(([b, g, m]) => [relire, relireVue].map((lu) => { const r = lu({ ...b, pres_seuil: !b.pres_seuil }, m, g); return [r.zone, r.fiabilite, r.pres_seuil]; }))", cases)
        bad = [(fn, w, o) for x, w in zip(out, want) for fn, o in zip(("relire", "relireVue"), x) if o != w]
        levels = {w[1] for w in want}
        return not bad and len(levels) == 3, f"{len(cases)} readings with an average, levels {sorted(levels)}; problems {bad[:3]}"
    finally:
        k.close()


@check("FB3 wiring: badges, the search card, the map, Plan B, Mes vœux, the one-page count")
def fb3(c: Ctx):
    bad = []
    try:
        o = node(c.js, ("esc", "ZONES", "READ_ZONES", "FIAB_ZONES", "presSeuil", "sautDe", "fiabiliteOf", "FIAB_HELP", "fiabChip", "isLargeShown", "zoneMark",
                        "zoneShape", "ZONE_FILLED", "zoneHelp", "zoneSerie", "ZONE_TAUX", "SMALL_COHORT", "SMALL_COHORT_TXT", "SMALL_COHORT_HELP",
                        "SMALL_COHORT_COURT", "smallCohortBadge", "ZONE_RULES", "zoneBadge", "zoneBadgeOf"),
                 "[zoneBadgeOf({zone:'securite',uncertain:true,hesite:true}), zoneBadgeOf({zone:'cible',uncertain:true}), "
                 "zoneBadgeOf({zone:'securite'}), zoneBadgeOf({zone:'ambitieux',small_cohort:true}), zoneBadgeOf({zone:'indetermine',uncertain:true})]")
        want = ["faible", "moyenne", "forte", "moyenne", None]
        for html, w in zip(o, want):
            got = re.search(r"fiabilité&nbsp;: (\w+)", re.sub(r"<[^>]+>", "", html))
            if (got.group(1) if got else None) != w or (w and "incertain" in html):
                bad.append((w, html[:160]))
    except RuntimeError as e:
        bad.append(f"node: {str(e)[:200]}")
    card = re.search(r"zoneBadgeOf\(\{ zone: z, uncertain: f\.uncertain, large: f\.large, small_cohort: f\.small_cohort(, hesite: f\.hesite)?(?:, pres_seuil: !!f\.pres_seuil)?, hors_secteur: f\.hors_secteur, plafond: f\.plafond \}, true\)", c.js)
    if not card or not card.group(1):
        bad.append("the search card does not carry hesite")
    if "carteZoneBadge(f.zone, CARTE_OTHER.label, f.uncertain, f.fiabilite)" not in c.js:
        bad.append("the card's hors-profil badge has no reliability")
    if 'f.hesite = ok && !!f.zone && hesitantes.has(f.cod_aff_form)' not in c.js or "if (r.hesite) hesitantes.push(cod);" not in c.js:
        bad.append("the map's cards lose hesite")
    if 'if f.get("hesite"):' not in c.carte or '"hesitantes": sorted(hesitantes)' not in c.carte:
        bad.append("carte.zones does not carry hesitantes")
    for name, src in (("planb", c.planb), ("voeux", c.voeux)):
        if '"hesite", "fiabilite",' not in src:
            bad.append(f"{name} drops the level")
    up = top(c.js, "upZonesHtml")
    if '(dont ${fmt(sure)} solide${sure > 1 ? "s" : ""})' not in up or "sure = L.securite_sure" not in up:
        bad.append("the one-page list does not count its solid sécurités (the server's sure count, audit 8 ninth pass: one name, « solide »)")
    for fn in ("relire", "relireVue"):
        if "fiabilite: fiabiliteOf(" not in top(c.js, fn):
            bad.append(f"{fn} drops the level")
    return not bad, f"problems {bad[:4]}"


@check("FB4 wording: short, vouvoyé, no chance; forte names the sécurité solide")
def fb4(c: Ctx):
    bad = []
    try:
        h = node(c.js, ("FIAB_HELP",), "FIAB_HELP")
    except RuntimeError as e:
        return False, f"node: {str(e)[:200]}"
    if set(h) != {"forte", "moyenne", "faible"}:
        bad.append(sorted(h))
    for k, t in h.items():
        for s in re.split(r"(?<=[.:]) ", t):
            if len(s.split()) > 30:
                bad.append((k, "long sentence"))
        if re.search(r"\b(tu|ton|ta|tes|toi)\b", t) or re.search(r"chances?\b", t, re.I) or "probabilit" in t:
            bad.append((k, t))
    if "sécurité solide" not in h.get("forte", ""):
        bad.append("forte does not name the sécurité solide")
    if "hésitent entre deux zones" not in h.get("faible", ""):
        bad.append("faible does not say the figures hesitate")
    return not bad, f"problems {bad[:3]}"


@check("FB6 near a threshold: never « forte », on the side where the rate decides, said, the same on every page")
def fb6(c: Ctx):
    J, bad = c.mod("journey"), []
    taux = [None, 0, 24.9, 25, 25.1, 29.9, 30, 34.9, 35, 35.1, 50, 65, 65.1, 69.9, 70, 74, 80, 100]
    cas = [(z, t, p, s) for z in (*ZS, "ouvert", "indetermine", "non_ouvert", None) for t in taux for p in (None, 0.02, 0.1499, 0.15, 0.3, 0.4999, 0.5, 0.9) for s in (False, True)
           if not (z == "cible" and p is not None and p < 0.15)]          # no cible under 15 % of the admits: it is ambitieux
    want = [near(*x) for x in cas]
    if [J.pres_seuil(*x) for x in cas] != want:
        bad.append(("server", [x for x, w in zip(cas, want) if J.pres_seuil(*x) != w][:4]))
    noms = ("isNum", "ZONE_RULES", "zoneOf", "FIAB_ZONES", "presSeuilDe", "presSeuil", "sautDe", "fiabiliteOf")
    out = node(c.js, noms, "[IN.map((x) => presSeuilDe(...x)), IN.map((x) => fiabiliteOf({ zone: x[0], pres_seuil: presSeuilDe(...x) })), "
               "[presSeuil({ zone: 'cible', pres_seuil: true }), presSeuil({ zone: 'cible', taux_acces_ens: 68, pres_seuil: false }), "
               "presSeuil({ zone: 'securite', pres_seuil: true }), presSeuil(null)]]", cas)
    if out[0] != want:
        bad.append(("page", [x for x, w, a in zip(cas, want, out[0]) if a != w][:4]))
    if out[1] != [J.fiabilite(x[0], False, False, False, False, near(*x)) for x in cas]:
        bad.append("the page's level is not the server's")
    if out[2] != [True, False, False, False]:
        bad.append(("a row's flag", out[2]))
    for name, src in (("planb", c.planb), ("voeux", c.voeux)):        # a view without `lec` in hand: the server's answer travels
        if '"fiabilite", "pres_seuil",' not in src:
            bad.append(f"{name} loses the flag")
    w = top(c.js, "zoneWhyHtml")
    if "if (!x.unc && presSeuil(f)) more.push(`Taux proche d'une limite de zone" not in w or "(target.uncertain || presSeuil(target) || sautDe(target)) && fiab" not in top(c.js, "fillZoneTile"):
        bad.append("the reason is not said")
    if "Pour un vœu cible ou ambitieux, le taux est à moins de 5 points d'une limite de zone, ou il était de l'autre côté l'année d'avant." not in c.js:
        bad.append("the chip's help forgets the rule")
    if ("f.pres_seuil = ok && proches.has(f.cod_aff_form);" not in c.js or "(Z.proches || []).forEach((c) => proches.add(c));" not in c.js
            or "hesite: f.hesite, pres_seuil: !!f.pres_seuil, hors_secteur" not in c.js):
        bad.append("the search card loses the flag")
    k = con()
    n = 0
    if k is not None and not bad:
        try:
            import suptracker.journey as JR
            CA, dk = c.mod("carte"), J.doublette_key("MATHS", "SES")

            def lue(L, m, g):          # the share read, from the map's own ingredients (the server's reading, never its flag)
                w = JR.within(g, m)
                rd = JR.zone_reading("bg", m, L["kt"] - (1 - w) * L["kb"], L["n"], [], w, L["s"])
                return rd["cdf_zone"], L["spe"]
            cods = [r[0] for r in k.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
                                               ORDER BY hash(cod_aff_form) LIMIT 1500""").fetchall()]
            for m, g in (("ab", None), ("ab", 12.4)):
                d = CA.zones(k, CA.TOUS, None, dk, m, "bg", g, lecture=True, codes=cods)
                proches = sorted(x for x, z in d["zones"].items() if near(z, d["lectures"][x]["taux_zone"], *lue(d["lectures"][x]["lec"], m, g)) or saute(z, d["lectures"][x]["lec"]))
                n += len(proches)
                if d.get("proches") != proches:
                    bad.append(("map", m, g, len(d.get("proches") or []), len(proches)))
                if g is None:
                    L = {x: {a: d["lectures"][x][a] for a in ("lec", "taux_zone", "taux_acces_ens")} for x in d["lectures"]}
                else:
                    o = node(c.js, (*PAGE, "MENTION_CODES", "validMoyenne", "bandOf", "bandParam", "localAverage", "vxProfile", "lectureOf", "carteZonesLocal"),
                             "carteZonesLocal({ lectures: IN }, { serie: 'bg', spe1: 'MATHS', spe2: 'SES', moyenne: 12.4 }).proches", L)
                    if o != proches:
                        bad.append(("the page's own map", len(o), len(proches)))
            if not n:
                bad.append("vacuous: no formation near a threshold")
        finally:
            k.close()
    return not bad, f"{len(cas)} cases, {n} near on the map; problems {bad[:3]}"


def cote(t) -> int:
    return 0 if t < 30 else 1 if t < 70 else 2


@check("FB7 the evidence: near a threshold, a published rate crosses it more often at the next campaign")
def fb7(c: Ctx):
    k = con()
    if k is None:
        return True, "no warehouse"
    out, bad = {}, []
    try:
        for bac in ("bg", "bt", "bp"):
            rs = k.execute("""SELECT a.taux, b.taux FROM core.fiche_profil a JOIN core.fiche_profil b
                ON a.cod_aff_form = b.cod_aff_form AND a.bac = b.bac AND b.annee = a.annee + 1
                WHERE a.bac = ? AND a.annee = (SELECT max(annee) - 1 FROM core.fiche_profil) AND a.candidats >= 20 AND b.candidats >= 20
                  AND a.taux < 70 AND b.taux IS NOT NULL""", [bac]).fetchall()
            for z, pres, loin in (("ambitieux", lambda t: 25 < t < 30, lambda t: t <= 20),
                                  ("cible", lambda t: 30 <= t < 35 or 65 < t < 70, lambda t: 40 <= t <= 60)):
                p, l = ([r for r in rs if f(r[0])] for f in (pres, loin))
                a, b = (100 * sum(cote(x) == cote(y) for x, y in g) / max(1, len(g)) for g in (p, l))
                out[f"{bac} {z}"] = (len(p), round(a), len(l), round(b))
                if len(p) < 100 or b - a < 10:
                    bad.append(f"{bac} {z}")
        return not bad, f"(near: lines, % staying on their side; far: lines, %) {out}; to revise {bad}"
    finally:
        k.close()


def mutants(c: Ctx):
    def m(text, a, b):
        assert a in text, a
        return text.replace(a, b, 1)
    js, jy = c.js, c.journey
    yield "FB1", "faible swapped", {"journey": m(jy, '        return "faible"\n    return "moyenne" if', '        return "moyenne"\n    return "moyenne" if')}
    yield "FB1", "small cohort ignored", {"journey": m(jy, 'return "moyenne" if uncertain or small_cohort or hors_secteur or pres else "forte"', 'return "moyenne" if uncertain or pres else "forte"')}
    yield "FB1", "hesite after the route rule", {"journey": m(jy, 'x["hesite"] = hesite and', 'x["hesite"] = x["uncertain"] and')}
    yield "FB1", "level outside zones", {"journey": m(jy, "    if zone not in RELIABILITY_ZONES:\n        return None\n", "")}
    yield "FB2", "page ignores hesite", {"js": m(js, '  if (f.hesite) return "faible";\n', "")}
    yield "FB2", "page hesite after route", {"js": m(js, "hesite: hesite0 && FIAB_ZONES.includes(zone),", "hesite: uncertain && FIAB_ZONES.includes(zone),")}
    for fn, suite in (("relire", "fiabilite: fiabiliteOf({ ...f"), ("relireVue", "fiabilite: fiabiliteOf({ ...v")):
        yield "FB2", f"{fn} keeps the band's flag", {"js": m(js, "pres_seuil: r.pres_seuil, " + suite, suite)}
    yield "FB3", "badge keeps incertaine", {"js": m(js, "const name = fiab ? zz.label : (uncertain && zz.unc) || zz.label;", "const name = (uncertain && zz.unc) || zz.label;")}
    yield "FB3", "badge without chip", {"js": m(js, 'style="--zc:${zz.color}"${h ? ` title="${esc(h)}"` : ""}>${zoneMark(z, L)}${esc(name)}${L ? " large" : ""}</span>${fiabChip(fiab)}`;', 'style="--zc:${zz.color}"${h ? ` title="${esc(h)}"` : ""}>${zoneMark(z, L)}${esc(name)}${L ? " large" : ""}</span>`;')}
    yield "FB3", "card loses hesite", {"js": m(js, "small_cohort: f.small_cohort, hesite: f.hesite, pres_seuil: !!f.pres_seuil, hors_secteur", "small_cohort: f.small_cohort, pres_seuil: !!f.pres_seuil, hors_secteur")}
    yield "FB3", "map list dropped", {"carte": m(c.carte, '"hesitantes": sorted(hesitantes),', "")}
    yield "FB3", "Plan B view", {"planb": m(c.planb, '"hesite", "fiabilite",', "")}
    yield "FB3", "Mes vœux rows", {"voeux": m(c.voeux, '"hesite", "fiabilite",', "")}
    yield "FB3", "one-page count", {"js": m(js, '(dont ${fmt(sure)} solide${sure > 1 ? "s" : ""})', "(dont ${fmt(sure)})")}
    yield "FB1", "the rule not wired", {"journey": m(jy, 'x["pres_seuil"] or (x["lec"]["saut"]', 'False or (x["lec"]["saut"]')}
    yield "FB1", "the official rate read", {"journey": m(jy, 'pres_seuil(x["zone"], x["taux_zone"], cdf_zone', 'pres_seuil(x["zone"], x["taux_acces_ens"], cdf_zone')}
    yield "FB1", "every bac's share read", {"journey": m(jy, 'pres_seuil(x["zone"], x["taux_zone"], cdf_zone', 'pres_seuil(x["zone"], x["taux_zone"], cdf')}
    yield "FB6", "a cible held by the share lowered", {"journey": m(jy, "taux < haut and _zone(haut, part, spe) != zone)", "taux < haut)")}
    yield "FB6", "an ambitieux held by the share lowered", {"journey": m(jy, "taux < bas and _zone(bas, part, spe) != zone", "taux < bas")}
    yield "FB6", "the bac pro's own row forgotten", {"journey": m(jy, "_zone(haut, part, spe) != zone)", "_zone(haut, part) != zone)")}
    yield "FB6", "the page lowers a cible held by the share", {"js": m(js, "t < haut && zoneOf(haut, part, spe) !== zone)", "t < haut)")}
    yield "FB6", "the page lowers an ambitieux held by the share", {"js": m(js, "t < bas && zoneOf(bas, part, spe) !== zone;", "t < bas;")}
    yield "FB2", "the average's own share forgotten", {"js": m(js, "pres_seuil: presSeuilDe(zone, taux, r.cz, L.spe)", "pres_seuil: presSeuilDe(zone, taux, r.cdf, L.spe)")}
    yield "FB2", "the band's flag kept for an average", {"js": m(js, "hesite: r.hesite, pres_seuil: r.pres_seuil, fiabilite: fiabiliteOf({ ...f, ...r })", "hesite: r.hesite, fiabilite: fiabiliteOf({ ...f, ...r })")}
    yield "FB6", "Plan B loses the flag", {"planb": m(c.planb, '"fiabilite", "pres_seuil",', '"fiabilite",')}
    yield "FB6", "Mes vœux loses the flag", {"voeux": m(c.voeux, '"fiabilite", "pres_seuil",', '"fiabilite",')}
    yield "FB6", "wider on the server", {"journey": m(jy, '"pres_seuil": 5.0', '"pres_seuil": 6.0')}
    yield "FB6", "an ambitieux held by the share", {"journey": m(jy, "return bas - d < taux < bas and", "return bas - d < taux < bas + d and")}
    yield "FB6", "30 % itself forgotten", {"journey": m(jy, "(bas <= taux < bas + d or", "(bas < taux < bas + d or")}
    yield "FB6", "wider in the page", {"js": m(js, "pres_seuil: 5.0,", "pres_seuil: 10.0,")}
    yield "FB6", "the page forgets the level", {"js": m(js, "|| f.hors_secteur || presSeuil(f) ||", "|| f.hors_secteur ||")}
    yield "FB6", "the page forgets 65-70 %", {"js": m(js, "((bas <= t && t < bas + d) || (haut - d < t && t < haut && zoneOf(haut, part, spe) !== zone))", "(bas <= t && t < bas + d)")}
    yield "FB6", "a row's flag ignored", {"js": m(js, '(f.zone === "cible" || f.zone === "ambitieux") && !!f.pres_seuil;', "false;")}
    yield "FB6", "the reason unsaid", {"js": m(js, "  if (!x.unc && presSeuil(f)) more.push(", "  if (false) more.push(")}
    yield "FB6", "the tile silent", {"js": m(js, "(target.uncertain || presSeuil(target) || sautDe(target)) && fiab", "target.uncertain && fiab")}
    yield "FB6", "the card loses it", {"js": m(js, "hesite: f.hesite, pres_seuil: !!f.pres_seuil, hors_secteur", "hesite: f.hesite, hors_secteur")}
    yield "FB6", "the map's list wrong", {"carte": m(c.carte, 'if f["pres_seuil"] or', 'if J.pres_seuil(f["zone"], f["taux_acces_ens"], f["cdf"]) or')}
    yield "FB6", "the map's list dropped", {"carte": m(c.carte, ', "proches": sorted(proches),', ",")}
    yield "FB6", "with an average, the page's list wrong", {"js": m(js, "if (r.pres_seuil || sautDe", "if (sautDe")}
    yield "FB4", "forte unnamed", {"js": m(js, " Pour un vœu de sécurité, c'est une « sécurité solide ».", "")}
    yield "FB4", "chance said", {"js": m(js, "les chiffres hésitent entre deux zones.", "vos chances hésitent entre deux zones.")}


@check("FB5 mutation test: every seeded bug is caught by the check it targets")
def fb5(c: Ctx):
    missed, n = [], 0
    for target, name, over in mutants(c):
        n += 1
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(Ctx(**over))
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(checks: set | None = None) -> list[dict]:
    c = Ctx()
    out = []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"error {type(exc).__name__}: {exc}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t0, 1)})
        print(f"{'PASS' if ok else 'FAIL'} {fn.check_name} — {detail} ({out[-1]['s']} s)", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run({x for x in a.checks.split(",") if x} or None)
    sys.exit(0 if all(r["ok"] for r in res) else 1)
