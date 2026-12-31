"""Red team of audit 8's eleventh pass (owner, 2026-12-18: « Lancer M et Y »: lot M quality with the three recommendations,
lot Y speed).

    python scripts/redteam_audit8k.py [--checks AK1,AK2] [--real]

  AK1 search by town: the town a card prints (the cartographie's commune) is searched like the SIES town; « Paris 12e »,
      « Lyon 1er », « … 12 arrondissement » read the arrondissement; a bare « Paris 1 » stays a university name; --real:
      « infirmier Avon » finds the IFSI whose card says Avon, « Paris 12e » finds formations
  AK2 the one-page sheet: the admits' share carries the estimation tag and « peu d'admis », the published bracket when wide;
      the QR caption and the parents' page say the link reads the mention only; a « Copier le lien » button beside the QR
  AK3 small cohorts on the search card: a route the ministry published NO proposal to says « 0 sur n campagnes » (carried
      by the map zones' `zeros`), a bac pro reads « toutes spécialités »; the formation page of a BUT (bac techno) or a BTS
      (bac pro) quotes the reserved places with its own fiche link
  AK4 wording: the formation type is not repeated before a label that starts with it; « 1 proposition », « 1 candidat »;
      the call card's places are their own sentence; the no-JS page says « académie d'Amiens »
  AK5 « Compléter ma liste »: the distance is to the nearest placed vœu of ANY filière, as its column says
  AK6 the owner's three decisions: a wide published bracket is THE figure with an average (« entre A et B »), the estimate
      second; without a keyword the formations absent from the latest map come last; a sécurité of medium or weak reliability
      is drawn dashed and lighter
  AK7 filters: a right-hand dropdown opens towards the left when it would leave the window
  AK8 speed: /api/communes and /api/jpo/agenda are built once per warehouse and sent as the build's brotli bodies
  AK9 mutation test: every seeded bug is caught by the check it targets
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
import apitext  # noqa: E402  (sprint 8.3: the server, whole)

from redteam_audit8j import node  # noqa: E402  (the page's own definitions, run in Node)

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
REAL = False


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
        self.search = over.get("search", (PKG / "search.py").read_text())
        self.carte = over.get("carte", (PKG / "carte.py").read_text())
        self.voeux = over.get("voeux", (PKG / "voeux.py").read_text())
        self.seo = over.get("seo", (PKG / "seo.py").read_text())
        self.api = over.get("api", apitext.API.read_text())
        self.precomp = over.get("precomp", (PKG / "precomp.py").read_text())

    def module(self, name: str, src: str):
        import importlib
        import types
        real = importlib.import_module(f"suptracker.{name}")
        if src == apitext.chemin(PKG / f"{name}.py").read_text():
            return real
        m = types.ModuleType(f"suptracker._mut_{name}")
        m.__package__ = "suptracker"
        m.__file__ = str(PKG / f"{name}.py")
        sys.modules[m.__name__] = m
        try:
            exec(compile(src, f"<mutant {name}>", "exec"), m.__dict__)  # noqa: S102 - our own source, one edit seeded
        finally:
            sys.modules.pop(m.__name__, None)
        return m


def body(text: str, name: str) -> str:
    m = re.search(rf"^(?:async )?(?:function|def) {re.escape(name)}\(", text, re.M)
    if not m:
        return ""
    end = text.find("\n}\n", m.start()) if text[m.start():].startswith(("function", "async")) else -1
    if end < 0:
        start = text.find("\n", m.end()) + 1
        nxt = re.search(r"^\S", text[start:], re.M)
        return text[m.start(): start + nxt.start()] if nxt else text[m.start():]
    return text[m.start(): end + 2]


def code(text: str) -> str:
    """The text without its comment lines (a rule quoted in a comment is not the rule)."""
    return "\n".join(x for x in text.splitlines() if not x.strip().startswith(("//", "#")))


# ------------------------------------------------------------------ AK1
@check("AK1 search by town: the card's commune is searched, « Paris 12e » reads the arrondissement, « Paris 1 » stays a name")
def ak1(c: Ctx):
    S = c.module("search", c.search)
    bad = []
    cases = {"bts paris 12e arrondissement": ["bts", "paris", "12e"], "paris 12 arrondissement": ["paris", "12e"],
             "lyon 1er": ["lyon", "1er"], "marseille 9eme": ["marseille", "9e"], "paris 1 sorbonne": ["paris", "1", "sorbonne"],
             "paris 12": ["paris", "12"], "bts 2e annee paris": ["bts", "2e", "annee", "paris"]}
    for q, want in cases.items():
        got = S._arr_tokens(q.split())
        if got != want:
            bad.append(f"{q!r} -> {got}")
    for name, want in (("Paris 12e  Arrondissement", "paris 12e"), ("Paris  1er Arrondissement", "paris 1er"),
                       ("Lyon 7e  Arrondissement", "lyon 7e"), ("Paris", ""), ("Pau", "")):
        if S._arr_key(name) != want:
            bad.append(f"key {name!r} -> {S._arr_key(name)!r}")
    src = code(body(c.search, "build_index"))
    if "communes.get(d[\"cod_aff_form\"])" not in src or "_carto_communes(cur)" not in src:
        bad.append("the cartographie's commune is not indexed")
    if "(_arr_key(v), 1.0) for v in (d[\"ville_etab\"], *lieu[\"villes\"])" not in src:
        bad.append("the arrondissement is not indexed")
    if "_extract_place(idx, _arr_tokens(" not in code(c.search):
        bad.append("the query's arrondissement is not read")
    if REAL:
        import duckdb
        con = duckdb.connect(str(ROOT / "data" / "suptracker.duckdb"), read_only=True)
        r = S.search(con, "infirmier Avon")
        if "23274" not in {str(x["cod_aff_form"]) for x in r["results"]}:
            bad.append("« infirmier Avon » misses the IFSI whose card says Avon")
        r = S.search(con, "Paris 12e")
        if not r["total"] or [i["value"] for i in r["interpretation"]] != ["paris 12e"]:
            bad.append(f"« Paris 12e »: {r['total']} {r['interpretation']}")
        r = S.search(con, "paris 1 pantheon sorbonne")
        if not r["total"]:
            bad.append("« paris 1 pantheon sorbonne » finds nothing")
    return not bad, bad or "ok"


# ------------------------------------------------------------------ AK2
@check("AK2 one-page sheet: the share's estimation tag, « peu d'admis », the link reads the mention only, a copy button")
def ak2(c: Ctx):
    bad = []
    z = code(body(c.js, "zoneShareLine"))
    if 'estimTag("", false, true)}${posFragile(pos)}</div>' not in z:
        bad.append("the one-page share has no estimation tag or no « peu d'admis »")
    if "pos.moyenne ? posMainTxt(pos)" not in z:
        bad.append("the one-page share ignores the wide published bracket")
    if "Scannez : la liste et votre profil, sans votre moyenne." not in c.js:      # pass 12: the caption follows the box
        bad.append("the printed QR caption does not say the link carries no average")
    # rule 5 (owner, 2026-12-19): the average travels only when ticked, and the parents' page says so
    if "Sa moyenne n'y est que s'il a coché la case « Joindre aussi ma moyenne » ; sans elle, les zones sont lues avec la mention seule et peuvent donc être plus favorables" not in c.js:
        bad.append("the parents' page still promises the same list")
    if "vous voyez la même liste, lue pour son profil s'il l'a joint. Vous pouvez" in c.js:
        bad.append("the old promise is back")
    up = code(body(c.js, "viewUnePage"))
    if 'id="up-copy"' not in c.js or 'document.getElementById("up-copy")' not in up or "shareLink(ids," not in up.split('getElementById("up-copy")')[-1]:
        bad.append("no « Copier le lien » beside the QR code, or not wired to the shared link")
    return not bad, bad or "ok"


# ------------------------------------------------------------------ AK3
@check("AK3 small cohorts: a published zero on the card, « toutes spécialités » for a bac pro, the reserved places quoted")
def ak3(c: Ctx):
    bad = []
    pre = "const SMALL_COHORT = 10; const isNum = (x) => typeof x === 'number' && isFinite(x);"
    out = node(c.js, ["SMALL_COHORT_COURT", "smallCohortCourt"], """[
      smallCohortCourt(null, "bt"), smallCohortCourt(null, "bp"), smallCohortCourt({}, null),
      smallCohortCourt({ zero_publie: { candidats: 63, session: 2025, campagnes: 4, sans: 4 } }, "bp"),
      smallCohortCourt({ zero_publie: { candidats: 63, session: 2025, campagnes: 4, sans: 2 } }, "bp"),
      smallCohortCourt({ zero_publie: { candidats: 0, session: 2025, campagnes: 4, sans: 4 } }, "bp")]""", pre)
    if "toutes séries" not in out[0] or "toutes spécialités" not in out[1] or "toutes séries" not in out[2]:
        bad.append(f"series word: {out[:3]}")
    if "0 sur 4 campagnes" not in out[3] or "moins de" in out[3] or "rare" not in out[3]:
        bad.append(f"published zero on every campaign: {out[3]}")
    if "en 2025" not in out[4] or "0 sur" in out[4]:
        bad.append(f"published zero on the latest campaign only: {out[4]}")
    if "moins de 10" not in out[5]:
        bad.append(f"no candidate is not a published zero: {out[5]}")
    if "smallCohortBadge(court, f, serie)" not in code(body(c.js, "zoneBadgeOf")):
        bad.append("the card's badge does not read the formation")
    cz = code(body(c.carte, "zones"))
    if 'zeros[f["cod_aff_form"]] = f["zero_publie"]' not in cz or '"zeros": zeros' not in cz:
        bad.append("the map zones do not carry the published zeros")
    if "f.zero_publie = f.small_cohort ? zeros[f.cod_aff_form] || null : null;" not in code(c.js):
        bad.append("the search page does not attach the published zero")
    pre2 = """let PROF = null; const store = { get: () => PROF }; const isReo = (p) => !!(p && p.reo);
      const esc = (s) => String(s); const PLACES_PRIO = { bp: { fili: "BTS", txt: "En BTS, X." }, bt: { fili: "BUT", txt: "En BUT, Y." } };"""
    out = node(c.js, ["placesPrioFiche"], """(() => { const u = "https://dossierappel.parcoursup.fr/x";
      const r = [];
      PROF = { serie: "bt" }; r.push(placesPrioFiche({ fili: "BUT", fiche_url: u }), placesPrioFiche({ fili: "BTS", fiche_url: u }),
        placesPrioFiche({ fili: "BUT", fiche_url: "http://evil.example/" }));
      PROF = { serie: "bp" }; r.push(placesPrioFiche({ fili: "BTS", fiche_url: u }));
      PROF = { serie: "bg" }; r.push(placesPrioFiche({ fili: "BUT", fiche_url: u }));
      PROF = { serie: "bt", reo: true }; r.push(placesPrioFiche({ fili: "BUT", fiche_url: u }));
      return r; })()""", pre2)
    if "En BUT, Y." not in out[0] or "dossierappel.parcoursup.fr/x" not in out[0] or any(out[i] for i in (1, 2, 4, 5)) or "En BTS, X." not in out[3]:
        bad.append(f"reserved places: {out}")
    # lot N part 2: the formation's own fiche rates (quotasCard) first; the generic sentence stays for a fiche printing none
    if not re.search(r"\$\{(?:quotasCard\(d\.quotas\) \|\| )?placesPrioFiche\(r\)\}", c.js):
        bad.append("the formation page does not quote the reserved places")
    return not bad, bad or "ok"


# ------------------------------------------------------------------ AK4
@check("AK4 wording: no « BUT · BUT », « 1 proposition », the call card's sentence, « académie d'Amiens » on the no-JS page")
def ak4(c: Ctx):
    bad = []
    pre = "const esc = (s) => String(s); const FILI_TXT = { Licence_Las: 'L.AS' };"
    out = node(c.js, ["filiTxt"], """[filiTxt({ fili: "BUT", filiere: "BUT - Carrières sociales" }),
      filiTxt({ fili: "BUT", filiere: "Carrières sociales" }), filiTxt({ fili: "Licence", formation: "Licence - Portail Psychologie" }),
      filiTxt({ fili: "Autre formation", filiere: "x" }), filiTxt({ fili: "Licence_Las", filiere: "Droit" }), filiTxt(null)]""", pre)
    if out != ["", "BUT · ", "", "", "L.AS · ", ""]:
        bad.append(f"formation type: {out}")
    if 'proposition${b.propositions > 1 ? "s" : ""} pour ${fmt(b.candidats)} candidat${b.candidats > 1 ? "s" : ""}' not in c.js:
        bad.append("« 1 propositions » is back")
    if "`. Pour ${fmt(last.places)} places, la liste descend" not in c.js or "`, pour ${fmt(last.places)} places : la liste" in c.js:
        bad.append("the call card glues the places to « ni le taux d'accès »")
    if "· {_academie(r['acad_mies'], r.get('academie_url'))} ·" not in c.seo or 'nom = f"académie {_acad_de(a)}"' not in c.seo:      # sprint 10: linked to its page
        bad.append("the no-JS page prints « Amiens · Amiens »")
    return not bad, bad or "ok"


# ------------------------------------------------------------------ AK5
@check("AK5 « Compléter ma liste »: the distance is to the nearest placed vœu of any filière")
def ak5(c: Ctx):
    bad = []
    src = code(body(c.voeux, "completer"))
    if src.count("for t in placed]") != 2 or "for t in targets]" in src:
        bad.append("the distance still measures the suggestion's filière only")
    if 'placed = [v for v in ev["voeux"] if v.get("status") in ("ok", "nouvelle") and v.get("lat") is not None' not in src:
        bad.append("the placed vœux are not every vœu of the list")
    if "vœux de cette filière" in c.js:
        bad.append("a help text still says « de cette filière »")
    return not bad, bad or "ok"


# ------------------------------------------------------------------ AK6
@check("AK6 owner's decisions: the wide published bracket is the figure, absent formations last, a medium sécurité lighter")
def ak6(c: Ctx):
    bad = []
    pre = """const isNum = (x) => typeof x === 'number' && isFinite(x); const pc1 = (x) => (Math.round(1000 * x) / 10).toString().replace('.', ',') + ' %';
      const mentionWho = () => 'bacs généraux admis, campagnes réunies'; const fmt = (x) => String(x); const esc = (s) => String(s);
      const estimTag = () => ' [estim]';"""
    out = node(c.js, ["mentionShareTxt", "POS_WIDE", "posWide", "posMainTxt", "posWhoTxt", "POS_FRAGILE_N", "posFragile", "cartePosFigure"],
               """(() => { const w = { lo: 0.40, hi: 0.411, moyenne: true, serie: true, n: 200, bornes: [0.125, 0.73] };
      const nw = { lo: 0.40, hi: 0.411, moyenne: true, serie: true, n: 200, bornes: [0.35, 0.45] };
      return [posMainTxt(w), posMainTxt(nw), cartePosFigure(w, true, "bg"), cartePosFigure(nw, true, "bg"), cartePosFigure(w, false, "bg")]; })()""", pre)
    if out[0] != "entre 12,5 % et 73 %" or out[1] != "40 % – 41,1 %":
        bad.append(f"main figure: {out[:2]}")
    if not out[2].startswith("entre 12,5 % et 73 %") or "40 % – 41,1 %" not in out[2] or "calculé" not in out[2] or "publié" in out[2] + out[4] \
            or "chiffres calculés" not in out[4] or "40 % – 41,1 %" not in out[4]:
        bad.append(f"wide card figure: {out[2]}")
    if not out[3].startswith("40 % – 41,1 %") or "entre" in out[3]:
        bad.append(f"narrow card figure: {out[3]}")
    if "pos.moyenne ? posMainTxt(pos) : mentionShareTxt(pos.lo, pos.hi)" not in code(body(c.js, "fillPosHalf")):
        bad.append("L'essentiel ignores the wide published bracket")
    s = code(c.js)
    if "(kw ? 0 : absLast(a) - absLast(b))" not in s:
        bad.append("absent formations are not last without a keyword")
    out = node(c.js, ["absLast"], """(() => { const r = []; r.push(absLast({ cod_aff_form: 5 }));
      ABS = { codes: new Set(["5"]) }; r.push(absLast({ cod_aff_form: 5 }), absLast({ cod_aff_form: 6 })); return r; })()""", "let ABS = null;")
    if out != [0, 1, 0]:
        bad.append(f"absLast: {out}")
    pre = """const ZONES = { securite: { label: "Vœu de sécurité", color: "x", unc: "Sécurité incertaine" } }; const esc = (s) => String(s);
      const isLargeShown = () => false; const zoneHelp = () => ""; const zoneSerie = () => "bg"; const zoneMark = () => "";
      const fiabChip = (l) => (l ? ` [${l}]` : "");"""
    out = node(c.js, ["zoneBadge"], """[zoneBadge("securite", false, false, "bg", "forte"), zoneBadge("securite", false, false, "bg", "moyenne"),
      zoneBadge("securite", false, false, "bg", "faible")]""", pre)
    if "z-unc" in out[0] or "z-unc" not in out[1] or "z-fiab-moyenne" not in out[1] or "z-fiab-faible" not in out[2]:
        bad.append(f"reliability drawing: {out}")
    if ".badge.zbadge.z-fiab-moyenne, .badge.zbadge.z-fiab-faible { font-weight: 400; }" not in c.css:
        bad.append("a medium sécurité keeps the bold badge")
    return not bad, bad or "ok"


# ------------------------------------------------------------------ AK7
@check("AK7 filters: a right-hand dropdown opens towards the left when it would leave the window")
def ak7(c: Ctx):
    bad = []
    if 'pn.getBoundingClientRect().right > document.documentElement.clientWidth - 8) pn.classList.add("dd-right")' not in code(c.js):
        bad.append("the dropdown never flips")
    if ".dd-panel.dd-right { left: auto; right: 0; }" not in c.css:
        bad.append("no style for a flipped dropdown")
    return not bad, bad or "ok"


# ------------------------------------------------------------------ AK8
@check("AK8 speed: the communes and the open days are built once per warehouse and stored in brotli at build")
def ak8(c: Ctx):
    bad = []
    b = code(body(c.precomp, "bodies"))
    if '"communes": json_bytes(communes_payload(con), sort_keys=True)' not in b or '"jpo_agenda": json_bytes(' not in b:
        bad.append("the build does not compress the communes or the open days")
    a = code(c.api)
    if "_body(request, con, _bytes_body(_COMMUNES, con, lambda: PC.communes_payload(con)))" not in a:
        bad.append("/api/communes is not sent as stored bytes")
    if "_body(request, con, _bytes_body(_JPO_AGENDA, con, lambda: PC.jpo_agenda_payload(con) or JPO_EMPTY))" not in a:
        bad.append("/api/jpo/agenda is not sent as stored bytes")
    if "PC.json_bytes(make(), sort_keys=True)" not in code(body(c.api, "_bytes_body")):
        bad.append("the route's bytes differ from the build's (no brotli body would ever match)")
    return not bad, bad or "ok"


# ------------------------------------------------------------------ AK9
def mutants(c: Ctx):
    def m(text, a, b):
        assert a in text, a
        return text.replace(a, b, 1)
    js = c.js
    yield "AK1", "commune not indexed", {"search": m(c.search, '        names.append((communes.get(d["cod_aff_form"]), 1.0))\n', "")}
    yield "AK1", "bare number read as arrondissement", {"search": m(c.search, 'arr = m and (m.group(2) or toks[j + 1:j + 2] == ["arrondissement"])', "arr = m")}
    yield "AK1", "arrondissement word kept", {"search": m(c.search, 'if t == "arrondissement" and out', 'if t == "arrondissementX" and out')}
    yield "AK1", "query arrondissement unread", {"search": m(c.search, "_extract_place(idx, _arr_tokens(phrased.split()))", "_extract_place(idx, phrased.split())")}
    yield "AK2", "no estimation tag on paper", {"js": m(js, '${txt} ${estimTag("", false, true)}${posFragile(pos)}</div>', "${txt}</div>")}
    yield "AK2", "old promise", {"js": m(js, "lue pour son profil s'il l'a joint. Sa moyenne n'y est que s'il a coché la case « Joindre aussi ma moyenne » ; sans elle, les zones sont lues avec la mention seule et peuvent donc être plus favorables que celles qu'il voit.", "lue pour son profil s'il l'a joint.")}
    yield "AK2", "copy button unwired", {"js": m(js, 'const cp = document.getElementById("up-copy");', 'const cp = null;')}
    yield "AK3", "moins de 10 on a published zero", {"js": m(js, "  if (z && z.candidats > 0) return isNum(z.campagnes)", "  if (false) return isNum(z.campagnes)")}
    yield "AK3", "bac pro « toutes séries »", {"js": m(js, 'return serie === "bp" ? SMALL_COHORT_COURT.replace', 'return serie === "bpX" ? SMALL_COHORT_COURT.replace')}
    yield "AK3", "zeros dropped", {"carte": m(c.carte, '                zeros[f["cod_aff_form"]] = f["zero_publie"]', "                pass")}
    yield "AK3", "reserved places for any type", {"js": m(js, "if (!P || !r || r.fili !== P.fili ||", "if (!P || !r ||")}
    yield "AK4", "type repeated", {"js": m(js, "return lib.toLowerCase().startsWith(String(t).toLowerCase()) || lib.toLowerCase().startsWith(String(v.fili).toLowerCase()) ? \"\" :", "return false ? \"\" :")}
    yield "AK4", "places glued", {"js": m(js, "`. Pour ${fmt(last.places)} places, la liste descend", "`, pour ${fmt(last.places)} places : la liste descend")}
    yield "AK5", "filière only", {"voeux": c.voeux.replace("for t in placed]", "for t in targets]")}
    yield "AK6", "estimate as the figure", {"js": m(js, "return posWide(pos) ? `entre ${pc1(pos.bornes[0])} et ${pc1(pos.bornes[1])}` :", "return false ? `entre` :")}
    yield "AK6", "absent formations first", {"js": m(js, "(kw ? 0 : absLast(a) - absLast(b))", "(kw ? 0 : 0)")}
    yield "AK6", "medium sécurité solid-looking", {"js": m(js, '${uncertain || (fiab && fiab !== "forte") ? " z-unc" : ""}', '${uncertain ? " z-unc" : ""}')}
    yield "AK7", "never flips", {"js": m(js, 'pn.classList.add("dd-right")', 'pn.classList.add("dd-left")')}
    yield "AK8", "communes not stored", {"precomp": m(c.precomp, '"communes": json_bytes(communes_payload(con), sort_keys=True),', "")}
    yield "AK8", "unsorted bytes", {"api": m(c.api, "PC.json_bytes(make(), sort_keys=True)", "PC.json_bytes(make())")}


@check("AK9 mutation test: every seeded bug is caught by the check it targets")
def ak9(c: Ctx):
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


def run(checks: set | None = None, real: bool = False) -> list[dict]:
    global REAL
    REAL = real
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
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    res = run({x for x in a.checks.split(",") if x} or None, a.real)
    sys.exit(0 if all(r["ok"] for r in res) else 1)
