"""Red team of the zone's reliability (owner, 2026-12-16: « fiabilité : forte / moyenne / faible », beside the zone's category).

    python scripts/redteam_fiabilite.py [--checks FB1,FB5]

  FB1 server rule: every stage-2 row's `fiabilite` re-derived independently: « faible » when the reading itself hesitates (the
      zone re-read from its ingredients, without an average, is uncertain), « moyenne » for every other uncertain or small-cohort
      zone, « forte » otherwise, none outside a reading zone; a « forte » sécurité is EXACTLY a « sécurité solide » (the alert's
      rule, unchanged); the three levels all occur on the real warehouse for a bac général and a STI2D student
  FB2 page twin: fiabiliteOf / lire / relire read the same level as the server for an average (stage 2 with that average)
  FB3 wiring: zoneBadgeOf and the search card print the category then « fiabilité : … », never « incertaine » in the name beside
      it; the map carries `hesitantes` (carte.zones); Plan B and Mes vœux views carry hesite and fiabilite; the one-page list
      counts its sécurités by reliability, « forte » being the server's sure count
  FB4 wording: the three help texts are short, vouvoyés, never a chance of admission; « forte » says it is a « sécurité solide »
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


def rows(c: Ctx, J, k):
    """(profile, row) for a bac général Maths + SES and a STI2D student, mention assez bien, on four types."""
    tks = [r[0] for r in k.execute("""SELECT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL
                                       GROUP BY 1 ORDER BY count(*) DESC LIMIT 4""").fetchall()]
    out = []
    for tk in tks:
        for serie, dkey, voie in (("bg", J.doublette_key("MATHS", "SES"), None), ("bt", None, "sti2d")):
            for f in J.stage2(k, dkey, "ab", tk, None, serie=serie, voie=voie)["formations"]:
                out.append((serie, f))
    return out


@check("FB1 server rule: forte / moyenne / faible re-derived; a forte sécurité is exactly a sécurité solide")
def fb1(c: Ctx):
    J = c.mod("journey")
    import suptracker.journey as JR
    bad = []
    table = [(("securite", False, False, False), "forte"), (("securite", False, True, False), "moyenne"),
             (("securite", False, False, True), "moyenne"), (("securite", True, True, False), "faible"),
             (("cible", True, True, True), "faible"), (("hors_profil", False, False, False), "forte"),
             (("indetermine", True, True, False), None), (("non_ouvert", False, False, False), None), ((None, False, False, False), None)]
    bad += [("fiabilite", a, J.fiabilite(*a), w) for a, w in table if J.fiabilite(*a) != w]
    k = con()
    if k is None or bad:
        return not bad, f"rule only (no warehouse); problems {bad[:3]}" if not bad else str(bad[:3])
    try:
        R = rows(c, J, k)
        seen = {}
        for serie, f in R:
            z = f["zone"]
            if z not in ZS:
                if f.get("fiabilite") is not None:
                    bad.append((f["cod_aff_form"], z, f.get("fiabilite")))
                continue
            L = f["lec"]
            rd = JR.zone_reading(serie, "ab", L["kt"], L["n"], [], 1.0, L["s"])
            hes = JR.classify_zone(f["taux_zone"], rd["cdf_zone"], *rd["ci_zone"])["uncertain"]
            want = "faible" if hes else "moyenne" if f["uncertain"] or f["small_cohort"] else "forte"
            if f.get("fiabilite") != want or bool(f.get("hesite")) != hes:
                bad.append((serie, f["cod_aff_form"], z, f.get("fiabilite"), want))
            solid = z == "securite" and not f["uncertain"] and not f["small_cohort"]
            if solid != (z == "securite" and f.get("fiabilite") == "forte"):
                bad.append(("solide≠forte", f["cod_aff_form"]))
            seen.setdefault(serie, set()).add(f.get("fiabilite"))
        vacuous = any(seen.get(s, set()) != {"forte", "moyenne", "faible"} for s in ("bg", "bt"))
        return not bad and not vacuous, f"{len(R)} rows; levels seen {({s: sorted(v) for s, v in seen.items()})}; problems {bad[:3]}"
    finally:
        k.close()


PAGE = ("esc", "fmt", "isNum", "ZONES", "ZONE_RULES", "MIN_BOUNDS_N", "BANDS", "BAND_SIGMA", "erf", "wilsonCI", "seriesPos", "lecAt",
        "zoneOf", "classifyZone", "withinBand", "isLarge", "READ_ZONES", "FIAB_ZONES", "fiabiliteOf", "tauxZone", "lire", "relire")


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
                        got.append(([{**b, "serie": serie}, g], [f["zone"], f["fiabilite"]]))
                cases += [x for x, _ in got[:300]]
                want += [y for _, y in got[:300]]
        out = node(c.js, PAGE, "IN.map(([b, g]) => { const r = relire(b, 'ab', g); return [r.zone, r.fiabilite]; })", cases)
        bad = [(w, o) for o, w in zip(out, want) if o != w]
        levels = {w[1] for w in want}
        return not bad and len(levels) == 3, f"{len(cases)} readings with an average, levels {sorted(levels)}; problems {bad[:3]}"
    finally:
        k.close()


@check("FB3 wiring: badges, the search card, the map, Plan B, Mes vœux, the one-page count")
def fb3(c: Ctx):
    bad = []
    try:
        o = node(c.js, ("esc", "ZONES", "READ_ZONES", "FIAB_ZONES", "fiabiliteOf", "FIAB_HELP", "fiabChip", "isLargeShown", "zoneMark",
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
    card = re.search(r"zoneBadgeOf\(\{ zone: z, uncertain: f\.uncertain, large: f\.large, small_cohort: f\.small_cohort(, hesite: f\.hesite)?, hors_secteur: f\.hors_secteur, plafond: f\.plafond \}, true\)", c.js)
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


def mutants(c: Ctx):
    def m(text, a, b):
        assert a in text, a
        return text.replace(a, b, 1)
    js, jy = c.js, c.journey
    yield "FB1", "faible swapped", {"journey": m(jy, '        return "faible"\n    return "moyenne" if', '        return "moyenne"\n    return "moyenne" if')}
    yield "FB1", "small cohort ignored", {"journey": m(jy, 'return "moyenne" if uncertain or small_cohort or hors_secteur else "forte"', 'return "moyenne" if uncertain else "forte"')}
    yield "FB1", "hesite after the route rule", {"journey": m(jy, 'x["hesite"] = hesite and', 'x["hesite"] = x["uncertain"] and')}
    yield "FB1", "level outside zones", {"journey": m(jy, "    if zone not in RELIABILITY_ZONES:\n        return None\n", "")}
    yield "FB2", "page ignores hesite", {"js": m(js, '  if (f.hesite) return "faible";\n', "")}
    yield "FB2", "page hesite after route", {"js": m(js, "hesite: hesite0 && FIAB_ZONES.includes(zone),", "hesite: uncertain && FIAB_ZONES.includes(zone),")}
    yield "FB3", "badge keeps incertaine", {"js": m(js, "const name = fiab ? zz.label : (uncertain && zz.unc) || zz.label;", "const name = (uncertain && zz.unc) || zz.label;")}
    yield "FB3", "badge without chip", {"js": m(js, 'style="--zc:${zz.color}"${h ? ` title="${esc(h)}"` : ""}>${zoneMark(z, L)}${esc(name)}${L ? " large" : ""}</span>${fiabChip(fiab)}`;', 'style="--zc:${zz.color}"${h ? ` title="${esc(h)}"` : ""}>${zoneMark(z, L)}${esc(name)}${L ? " large" : ""}</span>`;')}
    yield "FB3", "card loses hesite", {"js": m(js, "small_cohort: f.small_cohort, hesite: f.hesite, hors_secteur", "small_cohort: f.small_cohort, hors_secteur")}
    yield "FB3", "map list dropped", {"carte": m(c.carte, '"hesitantes": sorted(hesitantes),', "")}
    yield "FB3", "Plan B view", {"planb": m(c.planb, '"hesite", "fiabilite",', "")}
    yield "FB3", "Mes vœux rows", {"voeux": m(c.voeux, '"hesite", "fiabilite",', "")}
    yield "FB3", "one-page count", {"js": m(js, '(dont ${fmt(sure)} solide${sure > 1 ? "s" : ""})', "(dont ${fmt(sure)})")}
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
