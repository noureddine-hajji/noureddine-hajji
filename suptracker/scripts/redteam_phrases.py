"""Red team: four sentences of the site that were false or contradicted another page (sprint 1 of January 2027; audit of 27 December
2026, data M4, M5 and m1, product M5).

    python scripts/redteam_phrases.py [--checks PH1,PH3]

  PH1 a shared exam (the eight Sciences Po of the concours commun publish the SAME 10,668 candidates) is divided by the places of the
      whole exam: formation page, evolution, selectivity, « Forte demande » in the lists; every other formation unchanged
  PH2 the last rank called is never told as proposals: on thousands of pages the ministry counts fewer proposals than ranked candidates
  PH3 the two 2026 publications of the whole bac: named for who they count, folded once « Pour votre profil » is answered, and the
      page says that they do not count the same candidates (measured on the warehouse); unfolded when they are the only answer
  PH4 « Admis sous votre moyenne »: a published range is said published, the estimate for the average is said an estimate, both named,
      the same way in the shared list, the card and « Où je me situe »
  PH5 « 1 vœu par place », wording, README, test, journal
  PH6 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402
from redteam_audit8g import con, top  # noqa: E402  (the same warehouse and extraction helpers)

CHECKS = []
PKG = ROOT / "suptracker"
X = '<img src=x onerror="a">'
nu = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h).replace("\u202f", " ").replace("\u00a0", " ").replace("&nbsp;", " ")).strip()  # noqa: E731


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, **over):
        self.over = over
        self.js = over.get("js", (PKG / "static" / "app.js").read_text(encoding="utf-8"))

    def src(self, name):
        return self.over.get(name, (PKG / f"{name}.py").read_text(encoding="utf-8"))

    def mod(self, name):
        """The package module, or the mutant's source run in memory; the readers of tension.py then use this context's."""
        import importlib
        real = importlib.import_module(f"suptracker.{name}")
        if not {"tension", name} & set(self.over):
            return real
        m = types.ModuleType(f"suptracker.{name}")
        m.__package__, m.__file__ = "suptracker", real.__file__
        exec(compile(self.src(name), real.__file__, "exec"), m.__dict__)  # noqa: S102  a mutant, in memory
        if name != "tension":
            m.TS = self.mod("tension")
        return m


def node(js, names, expr, data=None, pre=""):
    """`expr` in Node over the page's own definitions; `pre`: stand-ins for what the check does not test."""
    prog = f"const IN = {json.dumps(data)};\n{pre}\n" + "\n".join(top(js, n) for n in names) + "\nprocess.stdout.write(JSON.stringify(" + expr + "));"
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def pools(cn, session):
    """{code: (candidates, places of the exam, schools)}: own reading, the schools that publish the very same four candidate counts."""
    out = {}
    for fili, v, codes, places in cn.execute("""SELECT fili, nb_voe_pp, list(cod_aff_form), sum(capa_fin) FROM core.formation_year
            WHERE session = ? AND voe_tot >= 100 GROUP BY fili, voe_tot, voe_tot_f, nb_voe_pp, nb_voe_pc HAVING count(*) >= 3""", [session]).fetchall():
        for k in codes:
            out[k] = (v, places, len(codes))
    return out


@check("PH1 a shared exam's candidates over the places of the whole exam, on every page; the other formations unchanged")
def ph1(c: Ctx):
    cn = con()
    if cn is None:
        return True, "no warehouse"
    T, E, S, bad = c.mod("tension"), c.mod("evolution"), c.mod("selectivite"), []
    ses = [s for (s,) in cn.execute("SELECT DISTINCT session FROM core.formation_year ORDER BY 1").fetchall()]
    n, last = 0, ses[-1]
    for s in ses:
        for cod, (v, places, k) in pools(cn, s).items():
            n += 1
            t = T.for_formation(cn, cod, s)
            if not t or (t["voeux"], t["places"], t["concours"], t["par_place"]) != (v, places, k, round(v / places, 1)):
                bad.append((cod, s, t and (t["places"], t["par_place"]), (places, k)))
            d = E.contexte(cn, [{"session": s, "cod_aff_form": cod}])[0]["demande"]
            if d["places"] != places or d["concours"] != k or abs(d["par_place"] - v / places) > 1e-9:
                bad.append((cod, s, "evolution", d["par_place"]))
    p = pools(cn, last)
    if n < 8 or "25824" not in p:
        bad.append(("vacuous", n))
    tres = set(T.compact(cn)["tres"].split(","))
    want = {r[0] for r in T.ratios(cn) if r[1] == last and r[9] == "tres"}
    stored = {k for (k,) in cn.execute("SELECT cod_aff_form FROM mart.tension WHERE session = ? AND classe = 'tres'", [last]).fetchall()}
    if tres & (set(p) - want) or stored - set(p) - tres or tres - stored:
        bad.append(("« Forte demande » in the lists", sorted(tres & (set(p) - want))[:3], len(stored - set(p) - tres)))
    for cod, v, pl in cn.execute("""SELECT cod_aff_form, nb_voe_pp, capa_fin FROM core.formation_year WHERE session = ? AND capa_fin > 0
            AND nb_voe_pp IS NOT NULL ORDER BY hash(cod_aff_form) LIMIT 40""", [last]).fetchall():
        t = T.for_formation(cn, cod, last)
        if cod not in p and (t["places"] != pl or t["concours"] is not None or t["par_place"] != round(v / pl, 1)):
            bad.append((cod, "changed", t["places"], pl))
    x = cn.execute("SELECT fili, form_lib_voe_acc, fil_lib_voe_acc, lib_for_voe_ins FROM core.formation_year WHERE session = ? AND cod_aff_form = '25824'", [last]).fetchone()
    from suptracker import carte as CA
    dip = CA.diplome_of(*x)[0]
    r = S.points(cn, dip)
    got = {f["cod_aff_form"]: f["candidats_par_place"] for k in ("formations", "non_placees", "non_places", "apart") for f in (r.get(k) or []) if isinstance(f, dict)}
    if got.get("25824") not in (None, 9.2) or ("25824" not in got and "PLACES_SQL" not in c.src("selectivite")):
        bad.append(("selectivity", got.get("25824")))
    js = node(c.js, ("esc", "fmt", "ESTIM_DEF", "estimTag", "tensionCard"), "[tensionCard(IN.a, 2025), tensionCard(IN.b, 2025), tensionCard({ ...IN.b, libelle: IN.x, explication: IN.x }, IN.x)]", {
        "a": {"voeux": 10668, "places": 1163, "par_place": 9.2, "n_type": 1812, "concours": 8, "prudence": "P"},
        "b": {"voeux": 30, "places": 30, "par_place": 1.0, "n_type": 40, "concours": None, "prudence": "P"}, "x": X})
    a, b = nu(js[0]), nu(js[1])
    if "les 1 163 places de tout le concours commun (8 formations) : 9 vœux par place" not in a:
        bad.append(("the card of a shared exam", a[:200]))
    if "pour 30 places : 1 vœu par place" not in b or "concours" in b or "<img" in js[2]:
        bad.append(("the card of another formation", b[:160]))
    for w in ('dans tout le concours', '(tout le concours)'):
        if w not in c.js:
            bad.append(("not said beside the figure", w))
    return not bad, f"{n} shared-exam rows over {len(ses)} campaigns, 40 others; {len(bad)} problems {str(bad[:3])[:300]}"


@check("PH2 the last rank called is never told as proposals")
def ph2(c: Ctx):
    bad = []
    rows = [{"session": 2025, "candidats": 9390, "classes": 6039, "places": 120, "toute_la_liste": True, "profondeur": 100.0, "groupes": [{"label": X, "rang": 6039}]}]
    h = node(c.js, ("esc", "fmt", "pct", "APPEL_NOTE", "appelCard"), "appelCard(IN)", rows,
             pre='const narrow = () => false, ruptureNote = () => "", RUPT_RANGS = [];')
    t = nu(h)
    if "la liste a été appelée jusqu'au dernier des 6 039 candidats classés" not in t or "ni le nombre de propositions" not in t:
        bad.append(("lead", t[200:420]))
    if re.search(r"class[ée]+s a reçu une proposition|qui ont reçu une proposition", t + top(c.js, "appelEvolutionCard")) or "<img" in h:
        bad.append("proposals said from a rank, or unescaped")
    if "sans avoir reçu de proposition" not in top(c.js, "appelEvolutionCard"):
        bad.append("the chart does not say what it counts")
    cn, k = con(), 0
    if cn is not None:
        k = cn.execute("""SELECT count(*) FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) AND nb_cla_pp > 0
            AND coalesce(ran_grp1, 0) + coalesce(ran_grp2, 0) + coalesce(ran_grp3, 0) >= nb_cla_pp AND prop_tot < nb_cla_pp""").fetchone()[0]
        if k < 500:
            bad.append(("the reason of the sentence is gone from the data", k))
    return not bad, f"{k} pages where the ministry counts fewer proposals than ranked candidates; {len(bad)} problems {str(bad[:2])[:300]}"


@check("PH3 the two 2026 publications: named for who they count, folded once the profile's figure is answered, the gap explained")
def ph3(c: Ctx):
    bad = []
    m = re.search(r"  const pr26 = .*?\n  const plie26 = .*?</p>` : html\);\n", c.js, re.S)
    if not m or "${plie26(`${campagneCard(d.campagne_suivante, r)}${ficheSuivanteCard(d.fiche_suivante, r)}`)}" not in c.js:
        return False, "the page does not fold the two publications"
    f = "(d, pr, reo) => { const isReo = () => reo, profileRate = () => pr, bacProfile = () => null, store = { get: () => null };\n" + m.group(0) + "return plie26('<b>CARDS</b>'); }"
    both = {"campagne_suivante": {"session": 2026, "taux": 47}, "fiche_suivante": {"annee": 2026}}
    voie, off = {"kind": "publie", "source": "rapport", "taux": 50.3}, {"kind": "publie", "source": "officiel", "taux": 47}
    cases = [[both, voie, False], [both, off, False], [both, None, False], [both, voie, True], [{"campagne_suivante": both["campagne_suivante"]}, voie, False],
             [{"fiche_suivante": {"annee": X}}, voie, False]]
    o = node(c.js, ("esc", "isNum"), f"IN.map((x) => ({f})(...x))", cases)
    # independent review: 35711 without two specialties, 9207 / 7186 read by an estimate or by nothing: the published rate stays open
    ouverts = node(c.js, ("esc", "isNum"), f"IN.map((x) => ({f})(...x))", [[both, pr, False] for pr in (
        {"kind": "incomplet"}, {"kind": "aucun", "what": "x"}, {"kind": "serie", "source": "voie", "taux": 12})])
    if any(x.startswith("<details") for x in ouverts):
        bad.append("folded though the profile has no published figure")
    empty = node(c.js, ("esc", "isNum"), "(" + f.replace("'<b>CARDS</b>'", "''") + ")({}, IN, false)", voie)
    if not o[0].startswith("<details") or "ne comptent pas les mêmes candidats" not in o[0] or "« Pour votre profil »" not in o[0] or "Campagne 2026 : le rapport du jury et la fiche Parcoursup, pour comparer" not in o[0]:
        bad.append(("not folded, or the gap not explained", nu(o[0])[:200]))
    if any(not x.startswith("<b>CARDS</b><p") or "ne comptent pas les mêmes candidats" not in x for x in o[1:4]):
        bad.append("the only 2026 answer is folded away, or the gap is not explained under it")
    vn = top(c.js, "viewNouvelle")                               # 50612, the audit's case: a page with no « Pour votre profil »
    if "(c26 && f26 ? `<p" not in vn or "ne comptent pas les mêmes candidats : leurs taux peuvent différer, et les deux sont justes." not in vn:
        bad.append("the page of a formation without 2025 figures does not explain the gap")
    if "ne comptent pas" in o[4] or "le rapport du jury, pour comparer" not in o[4] or "<img" in o[5] or "la fiche Parcoursup, pour comparer" not in o[5]:
        bad.append("one publication only: the wrong words, or unescaped")
    if empty != "":
        bad.append("an empty fold")
    if any("<details open" in x for x in o) or c.js.count("(votre bac)</span>") or not all(top(c.js, n).count("toutes séries confondues") == 1 for n in ("campagneCard", "ficheSuivanteCard")):
        bad.append("a figure of the whole bac still named « votre bac »")
    cn, n, plus = con(), 0, 0
    if cn is not None:
        from suptracker import profil_officiel as PO, rapports as RP
        last = cn.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        for (cod,) in cn.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? ORDER BY hash(cod_aff_form) LIMIT 300", [last]).fetchall():
            a, b = (RP.campagne_suivante(cn, cod, last) or {}).get("bacs") or {}, (PO.suivante(cn, cod, last) or {}).get("bacs") or {}
            for s in set(a) & set(b):
                if a[s].get("taux") is not None and b[s].get("taux") is not None:
                    n += 1
                    plus += a[s]["confirmes"] != b[s]["candidats"]
        if n and plus < .8 * n:
            bad.append(("« pas les mêmes candidats » is no longer true", plus, n))
    return not bad, f"6 cases; {plus} of {n} pairs count other candidates; {len(bad)} problems {str(bad[:2])[:300]}"


@check("PH4 « Admis sous votre moyenne »: published said published, estimate said estimate, both named, on every page")
def ph4(c: Ctx):
    bad = []
    noms = tuple(n for n in ("isNum", "esc", "fmt", "pc1", "nbspPct", "ESTIM_DEF", "estimTag", "POS_FRAGILE_N", "POS_WIDE", "posWide", "mentionShareTxt", "posMainTxt", "mentionWho", "posWhoTxt",
                             "posFragile", "cartePosFigure", "SHARE_WIDE", "zoneShareLine", "moyRange") if top(c.js, n))
    pre = ("const lectureOf = () => ({}), zoneWhyData = () => ({ share: .41, avg: IN.moyenne }), cartePosition = () => IN;")
    pos = {"lo": .40, "hi": .411, "moyenne": True, "serie": True, "n": 200, "bornes": [.125, .73], "normale": .40, "uniforme": .411}
    ligne, carte, situe = (nu(x) for x in node(c.js, noms, '[zoneShareLine({}, {}), cartePosFigure(IN, true, "bg"), moyRange(IN)]', pos, pre=pre))
    for nom, t in (("shared list", ligne), ("card", carte)):
        if not re.search(r"entre 12,5 % et 73 % \(publié\)? ?;? ?", t) or "avec votre moyenne : 40 % – 41,1 %" not in t or "estimation" not in t:
            bad.append((nom, t[:200]))
    if re.search(r"\(publié\)\s*estimation", ligne):
        bad.append("published and estimation on one figure")
    if "avec votre moyenne : 40 % – 41,1 %" not in situe or "estimation" not in situe:
        bad.append(("Où je me situe", situe[:160]))
    if re.search(r"votre moyenne \(estimation\)|dans la mention : ", c.js):
        bad.append("a published range under the word « estimation »")
    etroit = nu(node(c.js, noms, "zoneShareLine({}, {})", {**pos, "bornes": [.40, .42]}, pre=pre))
    if "publié" in etroit or "estimation" not in etroit:
        bad.append(("a narrow estimate", etroit[:160]))
    return not bad, f"{len(bad)} problems {str(bad[:2])[:400]}"


@check("PH5 wording, README, test, journal")
def ph5(c: Ctx):
    bad = []
    words = "".join(top(c.js, n) for n in ("tensionCard", "appelCard", "appelEvolutionCard", "campagneCard", "ficheSuivanteCard"))
    if re.search(r"de chances d'être|chances d'être|probabilit|\btu\b|\btes\b", words):
        bad.append("a forbidden word")
    if "redteam_phrases.py" not in (ROOT / "README.md").read_text(encoding="utf-8"):
        bad.append("README section")
    if not (ROOT / "tests" / "test_phrases.py").exists() or '"tests/test_phrases.py"' not in (ROOT / "tests" / "durations.json").read_text():
        bad.append("test file or its duration")
    if "redteam_phrases" not in (REPO / ".claude" / "decisions.md").read_text(encoding="utf-8"):
        bad.append("journal entry")
    return not bad, f"{len(bad)} problems {bad}"


def mutants(c: Ctx):
    def m(text, a, b):
        assert a in text, a
        return text.replace(a, b, 1)
    js, ten, evo, sel = c.js, c.src("tension"), c.src("evolution"), c.src("selectivite")
    yield "PH1", "one school's places again", {"tension": m(ten, "places, cl = pool[0], classe(*x)", "cl = classe(*x)")}
    yield "PH1", "« Forte demande » kept in the lists", {"tension": m(ten, "        if c not in pool or ", "        if True or ")}
    yield "PH1", "the pool across campaigns", {"tension": m(ten, "WHERE session = ? AND subwish_pool_flag AND subwish_group_id =", "WHERE session >= ? - 3 AND subwish_pool_flag OR subwish_group_id =")}
    yield "PH1", "the evolution page left out", {"evolution": m(evo, "places = pool[0] if pool else places", "places = places")}
    yield "PH1", "the selectivity page left out", {"selectivite": m(sel, "TS.PLACES_SQL", '"capa_fin"')}
    yield "PH1", "the exam not named", {"js": m(js, "les ${fmt(t.places)} places de tout le concours commun", "${fmt(t.places)} places")}
    yield "PH1", "« 1 vœux »", {"js": m(js, '${fmt(t.par_place)} ${Math.round(t.par_place) > 1 ? "vœux" : "vœu"} par place', "${fmt(t.par_place)} vœux par place")}
    yield "PH2", "the false sentence back", {"js": m(js, "la liste a été appelée <strong>jusqu'au dernier</strong> des ${fmt(last.classes)} candidats classés.", "<strong>toute la liste</strong> des ${fmt(last.classes)} candidats classés a reçu une proposition.")}
    yield "PH2", "the chart's legend", {"js": m(js, "Part de la liste des candidats classés qui a été appelée", "Part des candidats classés qui ont reçu une proposition")}
    yield "PH3", "never folded", {"js": m(js, "(html && pr26 && pr26.kind", "(html && false && pr26.kind")}
    yield "PH3", "folded under an estimate", {"js": m(js, 'pr26 && pr26.kind === "publie" && ', "pr26 && ")}
    yield "PH3", "the only answer folded", {"js": m(js, ' && pr26.source !== "officiel"\n', "\n")}
    yield "PH3", "the gap not explained", {"js": m(js, "ne comptent pas les mêmes candidats : leurs taux peuvent différer, et les deux sont justes.\" : \"\";", "sont là.\" : \"\";")}
    yield "PH3", "not explained on a page without 2025 figures", {"js": m(js, "(c26 && f26 ? `<p", "(false ? `<p")}
    yield "PH3", "« votre bac » back", {"js": m(js, 'b === mine ? ` <span class="muted small">(${{ bg: "toutes spécialités confondues", bt: "toutes séries confondues", bp: "toutes spécialités confondues" }[b]})</span>` : ""} ${val}', 'b === mine ? \' <span class="muted small">(votre bac)</span>\' : ""} ${val}')}
    yield "PH4", "published and estimation at once", {"js": m(js, " ; avec votre moyenne : ${nbspPct(mentionShareTxt(pos.lo, pos.hi))}` : wideM", "` : wideM")}
    yield "PH4", "the old label", {"js": m(js, "estimTag(`avec votre moyenne : ${", "estimTag(`dans la mention : ${")}


@check("PH6 mutation test: every seeded bug is caught by the check it targets")
def ph6(c: Ctx):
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
    c, out = Ctx(), []
    for fn in CHECKS:
        if checks and fn.check_name.split()[0] not in checks:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"error {type(exc).__name__}: {str(exc)[:500]}"
        out.append({"check": fn.check_name, "ok": ok, "detail": detail, "s": round(time.time() - t0, 1)})
        print(f"{'PASS' if ok else 'FAIL'} {fn.check_name} — {detail} ({out[-1]['s']} s)", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run({x for x in a.checks.split(",") if x} or None)
    sys.exit(0 if all(r["ok"] for r in res) else 1)
