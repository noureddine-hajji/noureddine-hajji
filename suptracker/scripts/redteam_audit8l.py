"""Red team of audit 8's twelfth pass (owner, 2026-12-18: « Lancer le lot N ainsi que tes recommandations sauf le 9, il faut que
les zones soient affichées »): lot N part 1 and the owner's rule changes 1, 2, 4 and 7.

    python scripts/redteam_audit8l.py [--checks AL1,AL2]

  AL1 search by a town word: the town becomes the place only when the engine's best match lies in its circle (« I.U.T de Dijon -
      Antenne de Nevers » stays words); a town the page moved is dropped at the next search whose words changed; an empty list
      names the place
  AL2 a zero profile figure is said in words (« aucune proposition », « rare »), never a bold « 0 % » (« Selon votre bac » and
      L'essentiel)
  AL3 job pages: the routes Onisep links come before the family rules; each formation's rate says « tous candidats »
  AL4 nursing pages: no VAE card (the state diploma is not obtained through VAE)
  AL5 the one-page sheet prints the next official dates; the printed QR caption follows the profile box
  AL6 owner's rules: L'essentiel's large figure is published (an estimate is folded under the official rate); Robustesse
      left L'essentiel; Plan B by distance first; paid private establishments shown by default on the search page; the zones
      are still shown (rule 9 refused)
  AL7 small fixes: the « i » reaches 44 px on a phone, the card's fiche link names its establishment, « Pour votre profil »
  AL8 mutation test: every seeded bug is caught by the check it targets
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

from redteam_audit8j import node  # noqa: E402
from redteam_audit8k import body, code  # noqa: E402

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, **over):
        self.js = over.get("js", (STATIC / "app.js").read_text())
        self.css = over.get("css", (STATIC / "style.css").read_text())
        self.planb = over.get("planb", (PKG / "planb.py").read_text())


PRE = """const CARTE_KM_DEFAULT = 50; const lieuKey = (s) => String(s).toLowerCase();
function haversineKm(a, b, c, d) { const R = 6371, r = Math.PI / 180, x = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(x)); }
const LIEUX = new Map([["Dijon", { t: "ville", lat: 47.32, lon: 5.04 }], ["Grenoble", { t: "ville", lat: 45.19, lon: 5.72 }]]);
function carteLieu(l, v) { return l.get(v.charAt(0).toUpperCase() + v.slice(1)) || null; }
"""


@check("AL1 search: a town moves only when the best match is in its circle; a moved town is dropped; the empty list names the place")
def al1(c: Ctx):
    bad = []
    out = node(c.js, ("autresLieux", "carteKm", "kwTownMove"), """[
      kwTownMove({ interp: [{ type: "lieu", value: "dijon" }], rank: new Map([["N", 0], ["D", 1]]) }, "I.U.T de Dijon - Antenne de Nevers", LIEUX,
        [{ cod_aff_form: "N", lat: 46.99, lon: 3.16 }, { cod_aff_form: "D", lat: 47.32, lon: 5.04 }], 50),
      kwTownMove({ interp: [{ type: "lieu", value: "grenoble" }], rank: new Map([["G", 0]]) }, "licence economie Grenoble", LIEUX,
        [{ cod_aff_form: "G", lat: 45.19, lon: 5.73 }], 50)]""", PRE)
    if out[0] is not None:
        bad.append("an establishment's town name moved to the place although its formation is outside the circle")
    if not out[1] or out[1]["q"] != "licence economie":
        bad.append(f"« licence economie Grenoble » no longer moves Grenoble: {out[1]}")
    d = code(body(c.js, "viewCarte"))
    if "if (autoTownStep(F, lieuEl.value.trim(), q))" not in d or "F.autoTown = kt.label; F.autoQ = kt.q;" not in d:
        bad.append("a town the page moved stays for the next searches")
    # Codex (PR 254): the same words sent again keep the memory; new words then empty the field; a typed place ends the memory
    seq = node(c.js, ("autoTownStep",), """(() => { const F = { autoTown: "Grenoble", autoQ: "licence economie" }, r = [];
      r.push(autoTownStep(F, "Grenoble", "licence economie"), F.autoTown);
      r.push(autoTownStep(F, "Grenoble", "licence droit"), F.autoTown);
      const G = { autoTown: "Grenoble", autoQ: "licence economie" };
      r.push(autoTownStep(G, "Lyon", "licence droit"), G.autoTown);
      return r; })()""", PRE)
    if seq != [False, "Grenoble", True, "", False, ""]:
        bad.append(f"the moved town's memory: same words, new words, a typed place {seq}")
    if "kwTownMove(kw, q, lieux, C.rows, ktKm)" not in d:
        bad.append("the move is not checked against the rows")
    if "Aucune formation ne correspond à ces filtres autour de « ${lieuDit} »" not in d:
        bad.append("the empty list does not name the place")
    return not bad, bad or "ok"


@check("AL2 a zero profile figure is « aucune proposition … rare », never a bold « 0 % »")
def al2(c: Ctx):
    pre = 'const ZERO_RARE = "rare pour ce bac"; const esc = (s) => String(s); const pct1 = (x) => `${x} %`; const PR_SOURCE = { voie: () => "estimation" }; const isNum = (x) => typeof x === "number";'
    out = node(c.js, ("profileLead",), '[profileLead({ taux: 0, source: "voie", what: "Bac professionnel" }), profileLead({ taux: 40, source: "voie", what: "Bac professionnel" })]', pre)
    bad = []
    if "aucune proposition" not in out[0] or "0 %" in out[0] or "rare pour ce bac" not in out[0]:
        bad.append(f"« Selon votre bac » prints a zero as a figure: {out[0][:160]}")
    if "40 %" not in out[1]:
        bad.append("a non-zero figure is no longer printed")
    if "if (pr.taux === 0) return tile(\"aucune proposition\"" not in body(c.js, "profileRateTile"):
        bad.append("L'essentiel prints a zero as a figure")
    return not bad, bad or "ok"


@check("AL3 job pages: Onisep's own routes before the family rules; « tous candidats » beside each rate")
def al3(c: Ctx):
    bad = []
    d = code(body(c.js, "viewParcours")) or c.js
    if 'const famille = (r) => (r.regle && !String(r.regle).startsWith("master") ? 1 : 0);' not in c.js \
            or ".sort((a, b) => famille(a[0]) - famille(b[0]) || a[1] - b[1])" not in c.js:
        bad.append("the main routes are not ordered Onisep first")
    if "Taux d'accès officiel ${taux != null ? `${fmt(taux)} %, tous candidats`" not in body(c.js, "paFormRow"):
        bad.append("a job page's rate does not say « tous candidats »")
    if "le chiffre de votre bac et votre zone sont sur sa page" not in c.js:
        bad.append("the job page does not say where the student's own figure is")
    return not bad, bad or (d and "ok")


@check("AL4 nursing pages: no VAE card where the IFSI route is shown")
def al4(c: Ctx):
    ok = '+ ifsiFpcCard(d.aides) + (ifsiFpcCard(d.aides) ? "" : reoVaeCard())' in c.js
    return ok, "ok" if ok else "the VAE card is shown on a nursing page"


@check("AL5 one-page sheet: the next official dates are printed; the QR caption follows the profile box")
def al5(c: Ctx):
    bad = []
    up = code(body(c.js, "viewUnePage"))
    if "upDates(marker);" not in up or "data-up-dates" not in up:
        bad.append("no dates on the one-page sheet")
    u = code(body(c.js, "upDates"))
    if 'calState(e, today) !== "passe"' not in u or "frDate(e.debut)" not in u or "calJours" in u:
        bad.append("the printed dates are not the coming official ones (or carry a countdown)")
    if 'if (cap && !reo) cap.textContent = withAvg ? ' not in up or ': pb && pb.checked ? "Scannez : la liste et votre profil' not in up:   # rule 5
        bad.append("the QR caption ignores the profile box")
    return not bad, bad or "ok"


@check("AL6 owner's rules: one large published figure, Robustesse out of L'essentiel, Plan B nearest first, paid shown, zones kept")
def al6(c: Ctx):
    bad = []
    pre = 'const esc = (s) => String(s); const pct = (x) => `${x} %`; const pct1 = (x) => `${x} %`; const isNum = (x) => typeof x === "number"; const PR_SOURCE = { voie: () => "estimation" };'
    out = node(c.js, ("ESTIM_SOURCES", "estimLead", "rpNonRecoupe", "suivAttente", "suivPeu", "DBL_SEUIL", "estimEcart", "estimLeadTile"), """[estimLead({ source: "voie", taux: 40 }, true), estimLead({ source: "rapport", taux: 40 }, true),
      estimLeadTile({ session: "2025", taux_acces_ens: 61 }, { source: "voie", taux: 40, what: "votre bac" })]""", pre)
    if out[0] is not True or out[1] is not False:
        bad.append("the estimate's sources are not the folded ones")
    if '<span class="sum-value">61 %</span>' not in out[2] or "<details" not in out[2] or '<span class="sum-value">40 %' in out[2]:
        bad.append("L'essentiel's large figure is still the estimate")
    if ": estimLead(pr, duo) ? estimLeadTile(r, pr, sv)" not in body(c.js, "accesTile"):
        bad.append("the access tile does not fold the estimate")
    if re.search(r"\brob[A-Z]\w*\(|formationRob", code(body(c.js, "summaryBand"))):
        bad.append("Robustesse is back in L'essentiel")
    if 'pool.sort(key=lambda x: (x[2] if x[2] is not None else float("inf"),' not in c.planb:
        bad.append("Plan B is not ordered by distance first")
    if "pool.sort(pbOrder(null, true));" not in body(c.js, "planBLocal"):
        bad.append("the page's Plan B twin keeps the académie first")
    if 'const CARTE_DEFAULT = { statut: ["public", "contrat", "prive_app", "prive"] };' not in c.js:
        bad.append("paid private establishments hidden by default")
    if "zoneBadgeOf(" not in c.js or 'tile("admission", "Votre zone"' not in c.js:
        bad.append("the zones are no longer shown (rule 9 was refused)")
    return not bad, bad or "ok"


@check("AL7 small fixes: the « i » reaches 44 px on a phone, the fiche link names its establishment, « Pour votre profil »")
def al7(c: Ctx):
    bad = []
    # the phone's « i »: a 24 px glyph (audit 3) and an invisible zone of 24 + 2 x 14 px around it (FT4 taps it at 20 px)
    if ".tip { width: 24px; height: 24px; }" not in c.css or ".tip::before { content: \"\"; position: absolute; inset: -14px; }" not in c.css:
        bad.append("the « i » keeps a 24 px touch area")
    if 'aria-label="Fiche : ${esc(f.etablissement || "")}"' not in c.js:
        bad.append("the card's fiche link does not name its establishment")
    if '<th class="num">Pour votre profil</th>' not in c.js or 'serie === "bg" ? "Pour votre profil" : "Pour votre bac"' not in c.js:
        bad.append("the profile column is still « Vos deux spécialités »")
    return not bad, bad or "ok"


def mutants(c: Ctx):
    def m(text, a, b):
        assert a in text, a
        return text.replace(a, b, 1)
    js = c.js
    yield "AL1", "no circle check", {"js": m(js, "if (best && (best.lat == null || carteKm(L, best) > (km || CARTE_KM_DEFAULT))) return null;", "")}
    yield "AL1", "sticky town", {"js": m(js, "if (autoTownStep(F, lieuEl.value.trim(), q))", "if (false)")}
    yield "AL1", "memory lost on the same words (Codex)", {"js": m(js, "  if (q === F.autoQ) return false;\n", "  if (q === F.autoQ) { F.autoTown = \"\"; F.autoQ = \"\"; return false; }\n")}
    yield "AL1", "a typed place emptied", {"js": m(js, "  if (place !== F.autoTown) { F.autoTown = \"\"; F.autoQ = \"\"; return false; }", "  if (place !== F.autoTown) { F.autoTown = \"\"; F.autoQ = \"\"; return true; }")}
    yield "AL1", "silent empty list", {"js": m(js, "Aucune formation ne correspond à ces filtres autour de « ${lieuDit} »", "Aucune formation ne correspond à ces filtres")}
    yield "AL2", "bold zero", {"js": m(js, "  if (pr.taux === 0) return `<div class=\"pr-lead\">", "  if (false) return `<div class=\"pr-lead\">")}
    yield "AL2", "zero tile", {"js": m(js, '  if (pr.taux === 0) return tile("aucune proposition"', '  if (false) return tile("aucune proposition"')}
    yield "AL3", "places order", {"js": m(js, ".sort((a, b) => famille(a[0]) - famille(b[0]) || a[1] - b[1])", ".sort((a, b) => a[1] - b[1])")}
    yield "AL3", "unlabelled rate", {"js": m(js, "${fmt(taux)} %, tous candidats`", "${fmt(taux)} %`")}
    yield "AL4", "VAE on IFSI", {"js": m(js, '(ifsiFpcCard(d.aides) ? "" : reoVaeCard())', "reoVaeCard()")}
    yield "AL5", "no dates", {"js": m(js, "  upDates(marker);\n", "\n")}
    yield "AL5", "fixed caption", {"js": m(js, "if (cap && !reo) cap.textContent", "if (false) cap.textContent")}
    yield "AL6", "estimate large", {"js": m(js, "    : estimLead(pr, duo) ? estimLeadTile(r, pr, sv)\n", "")}
    yield "AL6", "Plan B académie first", {"planb": m(c.planb, 'pool.sort(key=lambda x: (x[2] if x[2] is not None else float("inf"),', 'pool.sort(key=lambda x: (0 if academie and x[0]["academie"] == academie else 1, x[2] if x[2] is not None else float("inf"),')}
    yield "AL6", "paid hidden", {"js": m(js, '{ statut: ["public", "contrat", "prive_app", "prive"] };', '{ statut: ["public", "contrat", "prive_app"] };')}
    yield "AL7", "small i", {"css": m(c.css, ".tip::before { content: \"\"; position: absolute; inset: -14px; }", "")}
    yield "AL7", "old column", {"js": m(js, '<th class="num">Pour votre profil</th>', '<th class="num">Vos deux spécialités</th>')}


@check("AL8 mutation test: every seeded bug is caught by the check it targets")
def al8(c: Ctx):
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
