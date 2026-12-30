"""Red team of the owner's rule 3 (2026-12-18, « Oui, applique la règle 3 »): a bac pro zone read on the student's OWN specialty
row of the formation's cross-checked jury report (journey.voie_rates) is a sécurité on the access threshold alone; the share of
admits with the student's mention or less is not asked (that row already says how far candidates like the student were called).
Every other zone keeps both thresholds: bac général, bac techno, and a bac pro zone read on the route's published rate.

    python scripts/redteam_regle3.py [--checks R31,R32]

  R31 the server's rule, re-derived independently on a grid of (rate, share, own row), classify_zone included
  R32 the page's twin (zoneOf, classifyZone) gives the same zone on the same grid
  R33 wiring on the real warehouse: lec.spe is set exactly for a bac pro row read on its specialty row; such a row at or above
      the access threshold is never a « cible »; a bac techno / général row never carries it; some zones did move
  R34 wording: the bac pro solid definition and the « aucune sécurité » note no longer ask for a mention share; « Pourquoi »
      says why the share is not asked; the page's readers pass lec.spe
  R36 the bac pro axis line (global audit 2026-12-20, V6-01): an own-row bac pro sécurité says, unfolded, on the search card and in
      L'essentiel, that the zone is read on the specialty's rate and not on the admits share beside it; re-derived on a grid of
      (zone, own row, average, official rate), escaped, never folded, <= 30 words; Plan B names the badge, never the retired
      « Sécurité incertaine » (V6-02)
  R35 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from redteam_audit8j import node  # noqa: E402
from redteam_audit8k import body, code  # noqa: E402

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
DB = ROOT / "data" / "suptracker.duckdb"

RATES = [0, 29.9, 30, 50, 69.9, 70, 84.9, 85, 100]
SHARES = [0, 0.019, 0.02, 0.1, 0.149, 0.15, 0.3, 0.499, 0.5, 0.6, 1]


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
        self._j = None

    def J(self):
        if self._j is None:
            m = types.ModuleType("suptracker.journey_r3")
            m.__package__ = "suptracker"
            m.__file__ = str(PKG / "journey.py")
            sys.modules["suptracker.journey_r3"] = m
            exec(compile(self.journey, str(PKG / "journey.py"), "exec"), m.__dict__)  # noqa: S102
            self._j = m
        return self._j


def ref(taux, cdf, spe):
    """The rule as the owner decided it, written from the thresholds only: an own-row bac pro reading at or above 70 % is a
    sécurité whatever the mention share (Codex, PR 256: no mention cutoff before it)."""
    if spe and taux >= 70:
        return "securite"
    if cdf < 0.02:
        return "hors_profil"
    if taux < 30 or cdf < 0.15:
        return "ambitieux"
    if taux >= 70 and cdf >= 0.50:
        return "securite"
    return "cible"


def grid():
    return [(t, s, e) for t in RATES for s in SHARES for e in (False, True)]


@check("R31 the server's zone rule, re-derived on a grid of rates, shares and own-row readings")
def r31(c: Ctx):
    J = c.J()
    bad = [(t, s, e, J._zone(t, s, e)) for t, s, e in grid() if J._zone(t, s, e) != ref(t, s, e)]
    bad += [(t, s, e, "classify") for t, s, e in grid() if J.classify_zone(t, s, s, s, e)["zone"] != ref(t, s, e)]
    bad += [(t, s, "default") for t, s, _ in grid() if J._zone(t, s) != ref(t, s, False)]
    # a sécurité read on the own row is not made uncertain by the mention threshold inside its interval
    # Codex (PR 256): an own-row reading at 70 % or more needs no mention data at all
    if J.classify_zone(80, None, None, None, True) != {"zone": "securite", "uncertain": False}:
        bad.append("own-row sécurité lost without mention data")
    if J.classify_zone(60, None, None, None, True)["zone"] != "indetermine" or J.classify_zone(80, None, None, None)["zone"] != "indetermine":
        bad.append("a reading without mention data is no longer « indéterminé » where the rule does not apply")
    for ci in ((0.2, 0.6), (0.1, 0.2), (0.0, 0.03)):
        if J.classify_zone(80, sum(ci) / 2, *ci, True) != {"zone": "securite", "uncertain": False}:
            bad.append(f"own-row sécurité made uncertain by a mention probe {ci}")
    return not bad, bad[:8] or f"{len(grid())} cases"


@check("R32 the page's zoneOf and classifyZone give the server's zone on the same grid")
def r32(c: Ctx):
    cases = [[t, s, e] for t, s, e in grid()]
    out = node(c.js, ("ZONE_RULES", "zoneOf", "isNum", "classifyZone"),
               f"{cases}.map(([t, s, e]) => [zoneOf(t, s, e), classifyZone(t, s, s, s, e).zone, classifyZone(80, 0.15, 0.1, 0.2, true), classifyZone(80, null, null, null, true), classifyZone(60, null, null, null, true).zone, classifyZone(80, null, null, null, false).zone])"
               .replace("True", "true").replace("False", "false"))
    bad = [(t, s, e, o[0], o[1]) for (t, s, e), o in zip(cases, out) if o[0] != ref(t, s, e) or o[1] != ref(t, s, e)]
    if out and out[0][2] != {"zone": "securite", "uncertain": False}:
        bad.append(f"own-row sécurité uncertain on the page: {out[0][2]}")
    if out and (out[0][3] != {"zone": "securite", "uncertain": False} or out[0][4] != "indetermine" or out[0][5] != "indetermine"):
        bad.append(f"page without mention data: {out[0][3:]}")
    return not bad, bad[:8] or f"{len(cases)} cases"


@check("R33 wiring on the real warehouse: lec.spe marks exactly a bac pro row read on its specialty row")
def r33(c: Ctx):
    if not DB.exists():
        return True, "no warehouse: skipped"
    import duckdb
    from suptracker import voies as VO
    J = c.J()
    con = duckdb.connect(str(DB), read_only=True)
    latest = con.execute("SELECT max(session) FROM core.rapport_doublette").fetchone()[0]
    from suptracker import carte as CA
    by_type: dict = {}
    for fs in CA._layer(con)[0].values():
        for f in fs:
            by_type.setdefault(f["type_key"] or J.SANS_TYPE, []).append(f["cod_aff_form"])
    cods = [x for v in by_type.values() for x in v]
    bad, moved, seen = [], 0, 0
    for serie in ("bp", "bt"):
        labs = con.execute("""SELECT libelle FROM core.rapport_doublette WHERE session = ? AND bac = ? AND NOT autres
                              GROUP BY 1 ORDER BY count(*) DESC LIMIT 2""", [latest, serie]).fetchall()
        for (lab,) in labs:
            key = VO.voie_key(serie, lab, False)
            if not key:
                continue
            rows = J.stage2(con, None, "sansmention", next(iter(by_type)), None, serie=serie, only=cods, types=list(by_type),
                            limit=len(cods) + 1, voie=key)["formations"]
            for r in rows:
                own = (r.get("taux_zone_source") or {}).get("source") == "voie"
                spe = bool((r.get("lec") or {}).get("spe"))
                seen += 1
                if spe != (serie == "bp" and own):
                    bad.append(f"{serie} {r['cod_aff_form']}: spe {spe}, own row {own}")
                if spe and r["zone"] in ("cible", "ambitieux", "hors_profil") and (r.get("taux_zone") or 0) >= 70:
                    bad.append(f"{r['cod_aff_form']}: own-row rate {r['taux_zone']} still « {r['zone']} »")
                if spe and r["zone"] == "securite" and r["cdf"] is not None and r["cdf"] < 0.5:
                    moved += 1
    if seen and not moved:
        bad.append("no bac pro zone moved: the rule is not applied")
    return not bad, bad[:6] or f"{seen} rows read, {moved} own-row sécurités under the 50 % share"


@check("R34 wording and readers: no mention share asked of a bac pro sécurité; « Pourquoi » says why; lire passes lec.spe")
def r34(c: Ctx):
    bad = []
    pre = "const SMALL_COHORT = 10;"
    out = node(c.js, ("ZONE_RULES", "solideDef"), '[solideDef("bp"), solideDef("bt"), solideDef("bg")]', pre)
    propre, _, route = out[0].partition("Si le rapport ne publie pas ce taux")      # owner, 2026-12-26: read on every bac pro's rate, the share is asked
    if "admis sur 100" in propre or "ligne de votre spécialité" not in propre or "admis sur 100 avaient votre mention" not in route:
        bad.append(f"bac pro definition: {out[0][:200]}")
    if "admis sur 100" not in out[1] or "admis sur 100" not in out[2]:
        bad.append("bac techno / général definition lost its mention share")
    # Codex (PR 256): the badge help and « Pourquoi » never claim the mention share for an own-row bac pro sécurité
    hp = node(c.js, ("ZONE_RULES", "ZONE_TAUX", "zoneHelp"), '[zoneHelp("securite", "bp"), zoneHelp("securite", "bg"), zoneHelp("securite", "bt")]',
              "function zoneSerie() { return 'bg'; }")
    # « votre bac exact », ZONE_TAUX.voie's words: zone texts never say « spécialité » to a bac techno / pro (red team ZU4)
    if "votre bac exact dans le rapport du jury, il suffit seul" not in hp[0] or "n'est pas demandée" not in hp[0] or "spécialité" in hp[0]:
        bad.append(f"bac pro badge help still promises the mention share only: {hp[0][:200]}")
    if any("il suffit seul" in h for h in hp[1:]):
        bad.append("the bac pro sentence reaches bac général / techno help")
    why = code(body(c.js, "zoneWhyHtml"))
    if "securite: x.spe && x.taux >= R.securite_access ? ZW_SPE_CONCL" not in why or "const ZW_SPE_CONCL" not in c.js:
        bad.append("« Pourquoi » still concludes « les deux repères de la sécurité » for an own-row sécurité")
    if "...(isNum(x.share) ? [`<li>" not in why:
        bad.append("« Pourquoi » prints a share line without a share")
    note = body(c.js, "vxSansMentionNote")
    i, j = note.find('p.serie === "bp"'), note.find("Avec un bac sans mention")
    if i < 0 or j < 0 or i > j:
        bad.append("the « aucune sécurité » note still asks a bac pro for a mention share")
    if "const shareV = x.spe && x.taux >= R.securite_access ? ZW_SPE" not in code(body(c.js, "zoneWhyHtml")) or "const ZW_SPE" not in c.js:
        bad.append("« Pourquoi » does not say why the share is not asked")
    lire = code(body(c.js, "lire"))
    if lire.count("L.spe)") < 3:                       # the third since sprint 12: the rate near a limit (presSeuilDe)
        bad.append("lire does not pass lec.spe to its three readings")
    why = code(body(c.js, "zoneWhyData"))
    if why.count("L.spe)") < 3 or "spe: !!L.spe" not in why:
        bad.append("zoneWhyData does not read lec.spe")
    j = code(c.journey)
    if 'own_spe = serie == "bp" and own_line' not in j or '"spe": own_spe,' not in j:
        bad.append("stage2 does not set lec.spe from the specialty row")
    return not bad, bad or "ok"


def axis_ref(zone, spe, avg, off, rate):
    """V6-01, written from the wording decided for this PR, not from the page: the line exists only for an own-row sécurité."""
    if zone != "securite" or not spe:
        return ""
    r = f" ({rate})" if rate else ""
    who = "les admis sous votre moyenne" if avg else "les admis avec votre mention ou moins"
    return f"Bac pro : la zone se lit sur le taux de votre spécialité{r}, {'ni sur le taux officiel ni' if off else 'pas'} sur {who}."


@check("R36 the bac pro axis line: card and L'essentiel say, unfolded, which rate an own-row sécurité is read on; Plan B names the badge")
def r36(c: Ctx):
    bad = []
    cases, exprs = [], []
    for zone in ("securite", "cible", "ambitieux"):
        for spe in (True, False, None):
            for avg in (True, False):
                for off_rate in (57, 70, 92, None):
                    for with_rate in (True, False):
                        lec = "null" if spe is None else f"{{spe: {str(spe).lower()}}}"
                        exprs.append(f'speAxisTxt({{lec: {lec}, taux_zone: 96.8, taux_acces_ens: {"null" if off_rate is None else off_rate}}}, "{zone}", {str(avg).lower()}, {str(with_rate).lower()})')
                        cases.append((zone, bool(spe), avg, off_rate is not None and off_rate < 70, "96,8 %" if with_rate else ""))
    pre = "const ZONE_RULES = {securite_access: 70}; const isNum = (v) => typeof v === 'number' && isFinite(v);"
    out = node(c.js, ("fmt", "pct1", "tauxZone", "speAxisTxt"), "[" + ",".join(exprs) + "]", pre)
    for case, got in zip(cases, out):
        want = axis_ref(*case)
        if got.replace("\u00a0", " ").replace("\u202f", " ").replace(" ", " ").replace(" ", " ") != want:
            bad.append(f"{case}: page {got!r} != {want!r}")
            break
    longest = max((len(x.split()) for x in out if x), default=0)
    if longest > 30:
        bad.append(f"the line has {longest} words (> 30)")
    if any(" tu " in f" {x} " or " ta " in f" {x} " for x in out):
        bad.append("the line says « tu »")
    za = code(body(c.js, "carteZaxis"))
    if "speAxisTxt({ ...f, lec: (ctx.lec || {})[f.cod_aff_form] }" not in za:
        bad.append("the search card does not pass its lec to the axis line")
    if "${esc(spe)}" not in za or 'class="small zaxis zaxis-spe"' not in za or za.find("if (spe) return") > za.find("typeof f.taux_acces_ens"):
        bad.append("the card's axis line is not escaped, not first, or folded")
    if "<details" in za:
        bad.append("the card's axis line sits in a fold")
    ft = code(body(c.js, "fillZoneTile"))
    if 'insertAdjacentHTML("afterend", `<p class="small zaxis zaxis-spe" id="sum-spe-ax">${esc(ax)}</p>`)' not in ft or '&& !document.getElementById("sum-spe-ax")) {' not in ft:
        bad.append("L'essentiel does not insert the axis line once, escaped, outside the fold")
    if "speAxisTxt(target, target.zone, !!p0 && isNum(lectureOf(p0).g), true)" not in ft:
        bad.append("L'essentiel does not name the rate the zone was read on")
    i = c.js.find('if (d.status === "deja_accessible") body = d.target && d.target.small_cohort')
    seg = c.js[i:i + 700] if i >= 0 else ""
    if not seg or "ZONES.securite.unc" in seg or "ZONES.securite.label" not in seg or "fiabiliteOf(d.target)" not in seg:
        bad.append("Plan B still prints « Sécurité incertaine » or not the badge's name")
    return not bad, bad or f"ok: {len(out)} cases"


def mutants(c: Ctx):
    def m(t, a, b):
        assert a in t, a
        return t.replace(a, b, 1)
    js, jy = c.js, c.journey
    yield "R31", "server ignores the own row", {"journey": m(jy, '    if spe and taux >= z["securite_access"]:\n        return "securite"', '    if False:\n        return "securite"')}
    yield "R31", "server drops the share for everyone", {"journey": m(jy, '    if spe and taux >= z["securite_access"]:', '    if taux >= z["securite_access"]:')}
    yield "R31", "own row checked after the mention cutoffs", {"journey": m(m(jy, '    if spe and taux >= z["securite_access"]:\n        return "securite"                            # before every mention cutoff (Codex, PR 256)\n', ''), '    if taux >= z["securite_access"] and cdf >= z["securite_cdf"]:', '    if taux >= z["securite_access"] and (spe or cdf >= z["securite_cdf"]):')}
    yield "R32", "page ignores the own row", {"js": m(js, '  if (spe && taux >= z.securite_access) return "securite";', '  if (false) return "securite";')}
    yield "R32", "page own row after the mention cutoffs", {"js": m(m(js, '  if (spe && taux >= z.securite_access) return "securite";        // before every mention cutoff (Codex, PR 256)\n', ''), "if (taux >= z.securite_access && cdf >= z.securite_cdf)", "if (taux >= z.securite_access && (spe || cdf >= z.securite_cdf))")}
    yield "R31", "own row needs mention data", {"journey": m(jy, '    if spe and taux is not None and taux >= ZONE_RULES["securite_access"]:\n        return {"zone": "securite", "uncertain": False}', '    if False:\n        return {"zone": "securite", "uncertain": False}')}
    yield "R32", "page own row needs mention data", {"js": m(js, '  if (spe && isNum(taux) && taux >= ZONE_RULES.securite_access) return { zone: "securite", uncertain: false };', '  if (false) return { zone: "securite", uncertain: false };')}
    yield "R33", "bac techno gets the rule", {"journey": m(jy, 'own_spe = serie == "bp" and own_line', 'own_spe = serie != "bg" and own_line')}
    yield "R33", "the rule never applied", {"journey": m(jy, 'own_spe = serie == "bp" and own_line', 'own_spe = False')}
    yield "R33", "classify not told", {"journey": m(jy, 'classify_zone(x["taux_zone"], cdf_zone, lo_zone, hi_zone, own_spe)', 'classify_zone(x["taux_zone"], cdf_zone, lo_zone, hi_zone)')}
    yield "R34", "bac pro definition asks the share", {"js": m(js, '${serie === "bp" ? `. La part', '${false ? `. La part')}
    yield "R34", "lire forgets lec.spe", {"js": m(js, "classifyZone(taux, r.cz, r.ciz[0], r.ciz[1], L.spe);\n  let loU", "classifyZone(taux, r.cz, r.ciz[0], r.ciz[1]);\n  let loU")}
    yield "R34", "help promises the share", {"js": m(js, '${serie === "bp" ? ` Pour un bac professionnel', '${false ? ` Pour un bac professionnel')}
    yield "R34", "help sentence for every bac", {"js": m(js, '${serie === "bp" ? ` Pour un bac professionnel', '${true ? ` Pour un bac professionnel')}
    yield "R34", "two-threshold conclusion", {"js": m(js, "securite: x.spe && x.taux >= R.securite_access ? ZW_SPE_CONCL : ", "securite: ")}
    yield "R34", "share line without a share", {"js": m(js, "...(isNum(x.share) ? [`<li>", "...(true ? [`<li>")}
    yield "R34", "no « Pourquoi » sentence", {"js": m(js, "const shareV = x.spe && x.taux >= R.securite_access ? ZW_SPE\n    : ", "const shareV = ")}
    yield "R36", "line for every zone", {"js": m(js, 'if (!f || z !== "securite" || !f.lec || !f.lec.spe) return "";', 'if (!f || !f.lec || !f.lec.spe) return "";')}
    yield "R36", "line without the own row", {"js": m(js, 'if (!f || z !== "securite" || !f.lec || !f.lec.spe) return "";', 'if (!f || z !== "securite") return "";')}
    yield "R36", "official rate never named", {"js": m(js, '${off ? "ni sur le taux officiel ni" : "pas"} sur ${avg', '${"pas"} sur ${avg')}
    yield "R36", "average ignored", {"js": m(js, 'sur ${avg ? "les admis sous votre moyenne" : "les admis avec votre mention ou moins"}.`;', 'sur ${"les admis avec votre mention ou moins"}.`;')}
    yield "R36", "rate always printed", {"js": m(js, "const rate = withRate && isNum(tauxZone(f))", "const rate = isNum(tauxZone(f))")}
    yield "R36", "card without its lec", {"js": m(js, "speAxisTxt({ ...f, lec: (ctx.lec || {})[f.cod_aff_form] }, z,", "speAxisTxt(f, z,")}
    yield "R36", "card line unescaped", {"js": m(js, '<div class="small zaxis zaxis-spe">${esc(spe)}</div>', '<div class="small zaxis zaxis-spe">${spe}</div>')}
    yield "R36", "fiche line inserted twice", {"js": m(js, 'target.lec.spe && !document.getElementById("sum-spe-ax")) {', 'target.lec.spe) {')}
    yield "R36", "fiche line without its rate", {"js": m(js, "speAxisTxt(target, target.zone, !!p0 && isNum(lectureOf(p0).g), true)", "speAxisTxt(target, target.zone, !!p0 && isNum(lectureOf(p0).g), false)")}
    yield "R36", "Plan B back to the retired name", {"js": m(js, 'cette formation est un « ${esc(ZONES.securite.label)} »', 'cette formation est lue « ${esc(ZONES.securite.unc)} »')}


@check("R35 mutation test: every seeded bug is caught by the check it targets")
def r35(c: Ctx):
    missed, n = [], 0
    for target, name, over in mutants(c):
        if target == "R33" and not DB.exists():
            continue                                 # R33 skips without the warehouse: its mutants cannot be judged (Codex)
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
