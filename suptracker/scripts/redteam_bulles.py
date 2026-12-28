"""Red team of option A (owner, 2026-12-13): two key figures side by side, on the search card and in L'essentiel.

    python scripts/redteam_bulles.py [--checks BB1,BB2]

The owner asked for two bubbles: on the left the profile's figure (« Vos deux spécialités », « Pour votre profil ») with its counts
and, in small type under it, the official rate; on the right the admits at or below the student's level (« Admis avec votre mention
ou moins », or « sous votre moyenne »), the zone's own reading. Both are parts of admits, never a chance: one line says so. It
reverses sprint A4's fold of the position (2026-12-06). The card's other facts (statut, selectivity, labels, demand, fees) become
one line of small text; the zone badges stay on top.

  BB1 search card: carteFigures draws the position once, as the second bubble, never for a student outside terminale nor without a
      profile; the official rate sits in the profile's bubble, said official; « pas vos chances » under both; carteCard no longer
      folds the position (carteMore without it); a share keeps its « % » with its number (nbspPct); stored strings stay escaped
  BB2 L'essentiel: the access cell is two bubbles exactly for a terminale profile with a figure (accesDuo truth table): the
      profile's bubble carries the official rate, the second bubble (#sum-pos) waits for the zone, « pas vos chances » under both,
      the explanation names both figures; without a profile, outside terminale or with an incomplete profile, the cell is as before
  BB3 the second bubble is filled from the SAME row as the zone (Plan B's target: its lec and official rate) with the search card's
      functions (cartePosition, mentionShareTxt, mentionWho); an average reads « sous votre moyenne » and is labelled estimation; an
      ambitious zone adds the short « parmi les admis » note; no target = « — », never a stale « … »
  BB4 the card's facts line: statut, selectivity, L.AS, State label, demand and fees leave the badge row for one line of small text
      (their tap-readable « i » kept); the zone badges, the bac routes, the « majorité » label and the absent warning stay on top;
      the line's CSS strips the badge look only inside it (never the zone badges' tilt)
  BB5 mutation test: every seeded bug is caught by the check it targets

The browser half (bubbles side by side, one small type for their notes, the same admits' share on the card and in L'essentiel for
the same formation and profile) is in red team allege AL8, which already opens both pages on a phone.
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
import nodefile  # noqa: E402

CHECKS = []
STATIC = ROOT / "suptracker" / "static"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, js: str | None = None, css: str | None = None):
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.css = css if css is not None else (STATIC / "style.css").read_text()


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def node(prog: str, data=None):
    r = nodefile.run(["node", "-e", "const IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog],
                     input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


HOSTILE = '<img src=x onerror=alert(1)>'


# ------------------------------------------------------------------------------------------------------------- BB1 search card
@check("BB1 search card: the position is the second bubble (terminale profile only), the official rate in the first, « pas vos chances » under both")
def bb1(c: Ctx):
    import redteam_clair as C
    bad = []
    fns = list(dict.fromkeys([n for n in C.CARD_FNS if n != "cartePosLine"] + ["POS_AMB", "posAmb", "CARTE_NOT_CHANCE", "nbspPct", "cartePosLine"]))
    stubs = C.CARD_STUBS.replace('const cartePosFigure = (pos) => (pos ? `${pos.lo}-${pos.hi}` : "—");',
                                 'const cartePosFigure = (pos) => (pos ? `${pos.lo} % – ${pos.hi} % <span class="muted small">(QUI)</span>` : "—");')
    prog = "\n".join(top(c.js, n) for n in fns) + stubs + """
const out = IN.map(([f, x]) => {
  const ctx = { ok: x.ok !== false, reo: !!x.reo, serie: "bg", session: 2025, prof: {}, chiffres: new Map([[f.cod_aff_form, x.ch]]),
    lec: { [f.cod_aff_form]: x.lec }, band: "ab", g: x.g === undefined ? null : x.g };
  return [carteFigures(f, ctx), carteDetail(f, ctx)];
});
process.stdout.write(JSON.stringify(out));"""
    f = {"cod_aff_form": "100", "taux_acces_ens": 40, "stats": True, "select_form": "formation sélective", "zone": "ambitieux", "bacs": {}}
    rap = {"taux": 58.1, "session": 2025, "source": "doublette", "en_position": 25, "confirmes": 43}
    cases = [[f, {"ch": {"rapport": rap}, "lec": {"lo": 65.2, "hi": 100}}],                       # terminale, bac général
             [{**f, "reo": {"acces_estime": 27.5, "propositions": 11, "candidats": 40}}, {"reo": True, "lec": {"lo": 1, "hi": 2}}],
             [f, {"ok": False, "lec": {"lo": 1, "hi": 2}}],                                       # no profile
             [{**f, "cod_aff_form": HOSTILE}, {"ch": {"rapport": {**rap, "session": HOSTILE}}, "lec": {"lo": 3, "hi": 4}}]]
    # owner, 2026-12-27 (cards seen whole on a phone): the official rate and the notes moved from the bubbles to « Détail »
    (a, det), (reo, _), (none, _), hostile = node(prog, cases)
    hostile = "".join(hostile)
    i_big, i_pos, i_nc = a.find('class="cf-big"'), a.find('<div class="cpos">'), a.find("pas vos chances d'admission")
    if "cduo" not in a or not (0 <= i_big < i_pos < i_nc) or a.count('<div class="cpos">') != 1:
        bad.append(("terminale card: profile bubble (figure and its source) then the position then « pas vos chances »", a[:400]))
    seg = a[a.find('<div class="cprof"'):i_pos]
    if seg.count("<div") != seg.count("</div>") or "publié, 2025" not in seg or "Taux d'accès officiel" in a:
        bad.append(("the figure without its campaign, or the official rate still in the bubbles", seg[:300]))
    if "Taux d'accès officiel 2025 :" not in det or "25" not in det or "43" not in det:
        bad.append(("the official rate or the figure's counts are not in the detail", det[:300]))
    if "Admis avec votre mention ou moins" not in a or "parmi les admis, pas parmi les candidats" not in det:
        bad.append("the position's label or its ambitious note is missing")
    if "65,2" not in a.replace(".", ",") or "65,2" not in det.replace(".", ","):
        bad.append("the position's value is missing")
    if '<div class="cpos">' in reo or "cduo" in reo or '<div class="cpos">' in none or "cduo" in none:
        bad.append("a position drawn outside terminale or without a profile")
    if "<img" in hostile:
        bad.append("a stored string unescaped")
    if node(top(c.js, "nbspPct") + "\nprocess.stdout.write(JSON.stringify([nbspPct('65,2 % – 100 %'), nbspPct('a % b')]));") \
            != ["65,2 % – 100 %", "a % b"]:
        bad.append("nbspPct does not keep « % » with its number only")
    card, fig = top(c.js, "carteCard"), top(c.js, "carteFigures")
    if "cartePosLine(" in card or 'carteMore(f, ctx.reo, ctx.fold ? robCardLine(f.cod_aff_form) : "", carteDetail(f, ctx) + carteSens(f, z, ctx))' not in card:
        bad.append("carteCard still folds the position")
    if "cartePosFigure(pos, true, ctx.serie)" not in top(c.js, "carteDetail") or "nbspPct(v)" not in top(c.js, "cartePosLine"):
        bad.append("the card's position is not drawn by the shared formatter")
    if not re.search(r"\.cprofil\.cduo\s*\{[^}]*grid-template-columns:\s*minmax\(0, 1fr\) minmax\(0, 1fr\)", c.css):
        bad.append("the card's bubbles are not two equal columns")
    if "CARTE_NOT_CHANCE" not in fig:
        bad.append("carteFigures lost its « pas vos chances » line")
    return not bad, f"{len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------------- BB2 L'essentiel
BAND_PROG = r"""
const ICONS = new Proxy({}, { get: () => "" });
const r = { session: 2025, taux_acces_ens: 76, acc_tot: 30, capa_fin: 32 };
const d = { metiers: null, admis: null, reorientation: { acces_estime: 33.3, plafonne: false, candidats: 40, propositions: 12 },
  doublettes: { status: "sans_groupe", series: { bg: { taux: 40, candidats: 100, fragile: false, trend: [] } } }, rapport: null, semblables: null };
const duo = [[null, { kind: "publie", taux: 2 }], [{ statut: "reorientation" }, { kind: "publie", taux: 1 }], [{ serie: "bg" }, null], [{ serie: "bg" }, { kind: "incomplet" }],
  [{ serie: "bg" }, { kind: "publie", taux: 3 }], [{ serie: "bt" }, { kind: "aucun" }]].map(([p, pr]) => accesDuo(p, pr));
const out = { duo };
for (const [k, p] of [["none", null], ["bg", { serie: "bg", spe1: "MATHS", spe2: "SES", mention: "b" }], ["reo", { statut: "reorientation", academie: "Lyon" }],
                      ["inc", { serie: "bg", spe1: "MATHS", spe2: "MATHS", mention: "b" }]]) {
  PROFILE = p; const pr = profileRate(d, bacProfile()); out[k] = accesTile(r, d, p, pr);
}
process.stdout.write(JSON.stringify(out));
"""


def band_prog(js: str) -> str:
    import redteam_tauxprofil as T
    h = T.harness(js)
    extra = "\n".join(top(js, n) for n in ("reoWhy", "reoShare", "POS_AMB", "CARTE_NOT_CHANCE", "REO_FAR", "reoFar", "REO_FAR_TXT", "ROB_PAS_RISQUE", "ROB_PAS_RISQUE_COURT")
                       if re.search(rf"^(?:function|const) {n}\b", js, re.M) and not re.search(rf"^(?:function|const) {n}\b", h, re.M))
    return h + "\n" + extra + "\n" + BAND_PROG


@check("BB2 L'essentiel: two bubbles exactly for a terminale profile with a figure; the official rate in the profile's bubble; as before otherwise")
def bb2(c: Ctx):
    bad = []
    o = node(band_prog(c.js))
    if o["duo"] != [False, False, False, False, True, True]:
        bad.append(("accesDuo", o["duo"]))
    bg = o["bg"].replace("\xa0", " ")                    # audit 8: the percent sign is held to its number by a nbsp
    i_prof, i_off, i_pos, i_nc = (bg.find("Pour votre profil"), bg.find("Taux d'accès officiel 2025 : 76 %"), bg.find('id="sum-pos"'),
                                  bg.find("pas vos chances d'admission"))
    if "sum-duo" not in bg or not (0 <= i_prof < i_off < i_pos < i_nc):
        bad.append(("bac général: profile bubble with the official rate, then the second bubble, then « pas vos chances »", bg[:500]))
    if bg.count('class="sum-part') != 2 or "Taux d'accès 2025</span>" in bg:
        bad.append("the official rate kept its own half beside the two bubbles")
    if "Admis avec votre mention ou moins :" not in bg:
        bad.append("the explanation does not say what the second figure counts")
    # audit 8 D4 / fourth pass: outside terminale the published share of proposals leads, the official rate next; no second bubble
    for k, first in (("none", "Taux d'accès 2025"), ("reo", "Propositions reçues hors terminale")):
        if "sum-duo" in o[k] or 'id="sum-pos"' in o[k] or not o[k].split('class="sum-label">', 1)[1].startswith(first) \
                or (k == "reo" and "Taux d'accès 2025" not in o[k]):
            bad.append((k, f"not as before: {first} first, no second bubble", o[k][:200]))
    if "sum-duo" in o["inc"] or 'id="sum-pos"' in o["inc"]:
        bad.append("an incomplete profile reads two bubbles")
    if not re.search(r"\.summary \.sum-tile\.sum-acces\.sum-duo\s*\{\s*grid-template-columns:\s*minmax\(0, 1fr\) minmax\(0, 1fr\)", c.css):
        bad.append("L'essentiel's bubbles are not two equal columns on every width")
    return not bad, f"{len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------- BB3 the second bubble
FILL_PROG = r"""
const ZONE_RULES = {};
let CALLS = [];
const cartePosition = (L, taux, band, g) => { CALLS.push([L, taux, band, g]); return L ? { lo: L.lo, hi: L.hi, serie: L.serie, moyenne: g !== null && g !== undefined } : null; };
const mentionShareTxt = (lo, hi) => (hi - lo < 0.005 ? `${lo} %` : `${lo} % – ${hi} %`);
const mentionWho = (s, serie) => (s ? `${serie} admis` : "tous bacs");
const estimTag = () => '<span class="estim-tag">estimation</span>';
const esc = (s) => String(s).replace(/</g, "&lt;");
const nbspPct = (h) => String(h).replace(/(\d) %/g, "$1 %");
const POS_AMB = "parmi les admis, pas parmi les candidats";
const posFragile = () => "";
// audit 8 eleventh pass (owner, 2026-12-18): a wide published bracket is the figure (posMainTxt) and its label (posWhoTxt); these
// stubs keep the narrow case, the one the bubble's own checks read
const posMainTxt = (pos) => mentionShareTxt(pos.lo, pos.hi);
const posWhoTxt = (pos, serie) => mentionWho(pos.serie, serie);
let PROF = null;
const bacProfile = () => PROF, vxProfile = (p) => ({ serie: p.serie }), lectureOf = (p) => ({ band: "ab", g: p.moyenne === undefined ? null : p.moyenne });
const el = () => { const parts = {}; return { parts, querySelector: (s) => (parts[s] = parts[s] || { textContent: "", innerHTML: "" }) }; };
let E = null;
const document = { getElementById: (id) => (id === "sum-pos" ? E : null) };
""" + "%s" + r"""
const out = IN.map(([prof, target]) => { PROF = prof; E = el(); CALLS = []; fillPosHalf(target);
  return { label: E.parts[".sum-label"].textContent, value: E.parts[".sum-value"].innerHTML, note: E.parts[".sum-note"].innerHTML, calls: CALLS }; });
process.stdout.write(JSON.stringify(out));
"""


@check("BB3 the second bubble reads the zone's own row (Plan B's target) with the search card's functions; average and ambitious said")
def bb3(c: Ctx):
    bad = []
    t = {"zone": "cible", "taux_acces_ens": 41, "lec": {"lo": 65.2, "hi": 100, "serie": True}}
    cases = [[{"serie": "bg"}, t], [{"serie": "bg", "moyenne": 13.8}, {**t, "zone": "ambitieux"}], [{"serie": "bg"}, None],
             [{"serie": "bg"}, {**t, "lec": None}], [None, t]]
    a, avg, none, nolec, noprof = node(FILL_PROG.replace("%s", top(c.js, "fillPosHalf"), 1), cases)
    if a["calls"] != [[t["lec"], 41, "ab", None]] or a["label"] != "Admis avec votre mention ou moins" \
            or a["value"] != "65.2 % – 100 %" or a["note"] != "bg admis":
        bad.append(("the zone's row read with the card's functions", a))
    if avg["label"] != "Admis sous votre moyenne" or "estimation" not in avg["note"] or "parmi les admis, pas parmi les candidats" not in avg["note"] \
            or avg["calls"][0][3] != 13.8:
        bad.append(("an average, an ambitious zone", avg))
    for k, v in (("no target", none), ("no lec", nolec), ("no profile", noprof)):
        if v["value"] != "—" or "…" in v["value"] + v["note"]:
            bad.append((k, v))
    zt = top(c.js, "fillZoneTile")
    if "fillPosHalf(target, panne);" not in zt or zt.find("fillPosHalf(target, panne);") > zt.find('const el = document.getElementById("sum-zone");') \
            and zt.count("fillPosHalf(target, panne);") < 2:
        bad.append("fillZoneTile does not fill the second bubble (errors included)")
    return not bad, f"{len(bad)} problems {bad[:3]}"


# -------------------------------------------------------------------------------------------------------- BB4 the facts line
TOP_KEEP = ("zoneBadgeOf(", "voieBadges(f)", "autresBadge(f)", "absBadge(f.cod_aff_form)", "en apprentissage</span>")
LINE = ('class="badge statut', "${sel}", "lasBadge(", "recoBadge(f.cod_aff_form)", "tensionBadge(f.cod_aff_form)", "fraisBadge(f.cod_aff_form)")


@check("BB4 the card's facts line: statut, selectivity, labels, demand and fees as small text (« i » kept); zone badges stay on top")
def bb4(c: Ctx):
    bad = []
    card = top(c.js, "carteCard")
    m1, m2 = re.search(r'<div class="rc-badges">(.*?)</div>\n', card), re.search(r'<div class="rc-tags small">(.*?)</div>\n', card)
    if not m1 or not m2:
        return False, "no badge row or no facts line"
    row, line = m1.group(1), m2.group(1)
    for k in TOP_KEEP:
        if k not in row:
            bad.append(f"{k} left the badge row")
    for k in LINE:
        if k not in line or k in row:
            bad.append(f"{k} not in the facts line")
    if "tipTxt(" not in top(c.js, "fraisBadge") or "tipTxt(" not in c.js[c.js.find("const lasBadge"):][:300]:
        bad.append("a fee or L.AS fact lost its tap-readable « i »")
    rule = re.search(r"\.carte-rc \.rc-tags \.badge, \.carte-rc \.rc-tags \.badge\.statut, \.carte-rc \.rc-tags \.badge\.sel \{([^}]*)\}", c.css)
    if not rule or not all(w in rule.group(1) for w in ("border: 0", "background: none", "transform: none", "text-transform: none")):
        bad.append("the facts line keeps the badge look")
    if re.search(r"\.rc-badges[^{]*\{[^}]*transform:\s*none", c.css):
        bad.append("the zone badges lost their tilt")
    return not bad, f"{len(bad)} problems {bad[:4]}"


# ----------------------------------------------------------------------------------------------------------- BB5 mutation test
def _mut(text: str, old: str, new: str) -> str:
    assert text.count(old) >= 1, old[:80]
    return text.replace(old, new, 1)


def mutants(js: str, css: str):
    yield "BB1", "position folded again", dict(js=_mut(js, 'const pos = ctx.reo ? "" : cartePosLine(f, ctx);', 'const pos = "";'))
    yield "BB1", "no « pas vos chances »", dict(js=_mut(js, '<span class="cnc-nc">${CARTE_NOT_CHANCE}</span></p>` : nonSel', '</p>` : nonSel'))
    yield "BB1", "official rate lost from the detail", dict(js=_mut(js, '<div class="cof-petit small">${tauxTousLigne(f.taux_acces_ens, ctx.session, f.taux_suivant)}</div>', ""))
    yield "BB1", "a published figure without its campaign", dict(js=_mut(js, "`publié${/^\\d{4}$/.test(quand) ? `, ${quand}` : \"\"}`", '"publié"'))
    yield "BB1", "« % » may wrap alone", dict(js=_mut(js, 'replace(/(\\d) %/g, "$1\\u00a0%")', 'replace(/(\\d) %/g, "$1 %")'))
    yield "BB1", "bubbles unequal", dict(css=_mut(css, ".cprofil.cduo { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);", ".cprofil.cduo { display: grid; grid-template-columns: auto 1fr;"))
    yield "BB2", "two bubbles without a profile", dict(js=_mut(js, "const accesDuo = (prof, pr) => !!prof && !isReo(prof)", "const accesDuo = (prof, pr) => !isReo(prof)"))
    yield "BB2", "two bubbles outside terminale", dict(js=_mut(js, "const accesDuo = (prof, pr) => !!prof && !isReo(prof)", "const accesDuo = (prof, pr) => !!prof"))
    yield "BB2", "official rate dropped", dict(js=_mut(js, '    : profileRateTile(pr, duo && !(pr && pr.source === "officiel") ? offLine : "", duo);', '    : profileRateTile(pr, "", duo);'))
    yield "BB2", "official half kept beside", dict(js=_mut(js, "${duo ? `${second}${POS_HALF}", "${duo ? `${off}${second}${POS_HALF}"))
    yield "BB2", "second figure unexplained", dict(js=_mut(js, '${duo ? ` ${posTxt}` : ""}', ""))
    yield "BB3", "another row read", dict(js=_mut(js, "cartePosition(target.lec, target.taux_acces_ens, band, g)", "cartePosition(target.lec, target.taux_zone, band, g)"))
    yield "BB3", "average ignored", dict(js=_mut(js, "cartePosition(target.lec, target.taux_acces_ens, band, g)", "cartePosition(target.lec, target.taux_acces_ens, band, null)"))
    yield "BB3", "ambitious note dropped", dict(js=_mut(js, '${target.zone === "ambitieux" ? ` · ${POS_AMB}` : ""}', ""))
    yield "BB3", "left waiting on failure", dict(js=_mut(js, '  if (!document.getElementById("sum-zone")) fillPosHalf(target, panne);\n', "")
                                                 .replace('  el.querySelector(".sum-value").innerHTML = z ? zonePillHtml(target.zone, weak, target.large && !weak, fiab) : "—";\n  const mini = document.getElementById("sum-zone-mini");',
                                                          '  el.querySelector(".sum-value").innerHTML = z ? zonePillHtml(target.zone, weak, target.large && !weak, fiab) : "—";'))
    yield "BB4", "fees back in the badge row", dict(js=_mut(js, "recoBadge(f.cod_aff_form)) + tensionBadge(f.cod_aff_form) + fraisBadge(f.cod_aff_form)}${f.lat == null",
                                                            "recoBadge(f.cod_aff_form)) + tensionBadge(f.cod_aff_form)}${f.lat == null").replace("${autresBadge(f)}${absBadge(f.cod_aff_form)}`}",
                                                                                                                                          "${autresBadge(f)}${absBadge(f.cod_aff_form)}${fraisBadge(f.cod_aff_form)}`}"))
    yield "BB4", "absent warning in the line", dict(js=_mut(js, "${autresBadge(f)}${absBadge(f.cod_aff_form)}`}", "${autresBadge(f)}`}"))
    yield "BB4", "facts line keeps the badge look", dict(css=_mut(css, "border: 0; background: none; padding: 0; margin: 0;\n  font-size: var(--fs-xs); font-weight: 400; color: var(--muted); text-transform: none;",
                                                                    "padding: 0; margin: 0;\n  font-size: var(--fs-xs); font-weight: 400; color: var(--muted); text-transform: none;"))


@check("BB5 mutation test: every seeded bug is caught by the check it targets")
def bb5(c: Ctx):
    fns = {f.check_name.split()[0]: f for f in CHECKS if f.check_name.split()[0] != "BB5"}
    base = [k for k, f in fns.items() if not f(c)[0]]
    if base:
        return False, f"baseline fails: {base}"
    missed, n = [], 0
    for chk, name, kw in mutants(c.js, c.css):
        n += 1
        m = Ctx(kw.get("js", c.js), kw.get("css", c.css))
        try:
            caught = not fns[chk](m)[0]
        except Exception:  # noqa: BLE001
            caught = True
        if not caught:
            missed.append(f"{chk} {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(checks: set | None = None) -> list[dict]:
    c = Ctx()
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
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(set(filter(None, a.checks.split(","))) or None)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    print(f"\n{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
