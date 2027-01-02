"""Red team of sprint A4 « Moins de chiffres, plus clair » (owner, 2026-12-06).

    python scripts/redteam_clair.py [--db PATH] [--real] [--browser] [--checks MC1,MC2]

  MC1 search card, ONE figure: the profile's figure big with its source in words, the official rate small; an independent oracle
      of the figure's order (bac général: own report line, similar formations, then the bac général route figure (no national-ratio estimate since 2026-12-13), then
      the route's figure; bac techno / pro: the student's report line, else the route's figure; outside terminale: the estimated
      access) on crafted rows; a computed figure always carries « estimation », a published one « publié »; exactly one big figure;
      no profile = the official rate big + the prompt; nothing loaded yet = « … », never a figure of another rule
  MC2 the card's structure (owner, 2026-12-13, option A): the admits' position is the second bubble beside the profile's figure,
      with « pas vos chances » under both; the per-bac rates and the most represented line live in the card's fold (carteMore)
  MC3 the formation page's tab answers (ficheAnswers): the admission answer carries the official rate and says « pas vos chances
      d'admission »; a computed profile figure is labelled; the jury answer names the field(s) of the HIGHEST published weight; costs
      are the vie ranges; the history counts the campaigns; every stored string escaped; tabbed() writes the answer first in its
      panel and an empty tab stays out
  MC4 the search default: from the stored profile's académie (else its town, CARTE_KM_DEFAULT km), only on a first visit with no
      shared or old link and no saved filters; said in one line with « Chercher dans toute la France »; a kept « Votre zone »
      filter is said with its clear button; the default radius is 50 km everywhere
  MC5 « Mon profil »: every field says « Ce que ça change : » in one sentence, the longer text folded; the average and the lycée /
      bourse folded (opened when filled)
  MC6 « Page introuvable »: an unknown route, a 404 answer and the server's unknown addresses draw it (h1, the search, data
      introuvable), the server answers 404 with it; the formation and job pages that do not exist too; a real page never does
  MC7 link preview: og:image (absolute, the canonical's own origin, never the Host header, the file's digest as key), its size and
      type tags, twitter:card; static/og.png is a 1200 x 630 PNG under 300 KB
  MC8 « D'où viennent ces chiffres ? »: one aside in the shell after <main>, hidden by default; shown only on the figure pages
      (never home, info, job pages or an unknown page); names the ministry, the campaigns from META, « estimation », « fait foi »
      and the page « Nos chiffres »
  MC9 privacy: typed search words expire after QUERY_RETENTION_DAYS (<= 90; the other counters keep RETENTION_DAYS), in the
      SQLite store AND the Lua script; the comparator and the projets' list are POSTed (PRIVE_ROUTES = API_PRIVE), no-store; the
      page never asks /api/projet/<code> per vœu; the privacy page says both
  MC10 docs and wiring: test file and CI duration, README section, CLAUDE.md rule, nightly browser suite
  MC11 browser (--browser): a phone (bac général, then bac techno) search card with one big figure, the tab answers first in their
      panels, « Page introuvable » for /nimporte and #/nimporte, the trust block on a formation page and not on the home, the
      search default and « toute la France », 0 JS error, no horizontal scroll at 393 and 320 px
  MC12 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402  (A5.3: CLAUDE.md + .claude/rules)
import nodefile  # noqa: E402

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
PKG = ROOT / "suptracker"
HOSTILE = '<img src=x onerror="alert(1)">'


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    """`py`: sources of the modules a mutant changes; the checks load them in memory (never a source file written from a test)."""

    def __init__(self, db: Path, real: bool = False, js: str | None = None, py: dict | None = None, browser: bool = False,
                 html: str | None = None):
        self.db, self.real, self.browser = db, real, browser
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.html = html if html is not None else (STATIC / "index.html").read_text()
        self.py = py or {}

    def src(self, name: str) -> str:
        return self.py.get(name) or apitext.chemin(PKG / f"{name}.py").read_text()

    def module(self, name: str):
        import importlib
        real = importlib.import_module(f"suptracker.{name}")
        if name not in self.py:
            return real
        import types
        m = types.ModuleType(f"suptracker.{name}")
        m.__package__ = "suptracker"
        m.__file__ = real.__file__
        exec(compile(self.py[name], real.__file__, "exec"), m.__dict__)  # noqa: S102  a mutant, in memory
        return m


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def top1(js: str, name: str) -> str:
    """A function or constant written on ONE line (top() would run to the next closing brace of the file)."""
    m = re.search(rf"^(?:function {re.escape(name)}\(|const {re.escape(name)} = ).*$", js, re.M)
    if not m:
        raise KeyError(name)
    return m.group(0)


ONE_LINE = {"metaYears", "yearsSpan", "DBL_SEUIL", "isReo", "ownHasBg", "FC_RE", "hasFc", "FC_TOTAL", "FC_TOTAL_REO"}


def defs(js: str, names) -> str:
    return "\n".join(top1(js, n) if n in ONE_LINE else top(js, n) for n in names)


def node_file(prog: str, data) -> object:
    """node() for a large input: the JSON is written to a temporary file, never piped (MC13)."""
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
        json.dump(data, fh)
        path = fh.name
    try:
        r = nodefile.run(["node", "-e", f"const IN = JSON.parse(require('fs').readFileSync({json.dumps(path)}, 'utf8'));\n" + prog],
                         capture_output=True, text=True, timeout=300)
    finally:
        os.unlink(path)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


def node(prog: str, data=None):
    r = nodefile.run(["node", "-e", "const IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog],
                     input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


def fr1(v) -> str:
    """fmt(v, 1) of the page: one decimal at most, French comma (the crafted values avoid half-way roundings)."""
    s = f"{round(float(v), 1):.1f}".rstrip("0").rstrip(".")
    return s.replace(".", ",") + " %"


# ------------------------------------------------------------------------------------------------------- MC1 the card's figure
CARD_FNS = ["carteQui", "esc", "fmt", "pct", "pct1", "isNum", "ESTIM_DEF", "estimTag", "pickVoie", "rpLabel", "zeroCampsTxt", "zeroPublieTxt", "DBL_SEUIL", "ligneForte", "FICHE_BAC", "ficheWho", "ficheSrc", "ficheTxt", "avantTxt", "dblParts",
            "reoShare", "reoParts", "REO_FAR", "reoFar", "REO_FAR_TXT", "WAIT_SRC", "zoneRatePick", "rpRowLabel", "BT_SERIES", "carteProfil", "suivPeu", "tauxTousLigne", "ESTIM_SANS", "zoneEstimee", "carteTous", "carteFigures", "cartePosLine", "CARTE_NOT_CHANCE", "nbspPct", "POS_AMB", "posAmb", "REO_VOIE_SCOLAIRE", "CARTE_AN", "carteSrcCourt", "carteZvue", "carteDetail"]
CARD_STUBS = """
const ZERO_RARE = "rare";
const carteZone = (f) => f.zone || "autre";
const carteZaxis = () => "";
const reoWhy = () => "pas assez de candidats";

const cartePosition = (L, taux) => (L ? { lo: L.lo, hi: L.hi } : null);
const cartePosFigure = (pos) => (pos ? `${pos.lo}-${pos.hi}` : "—");
const mentionShareTxt = (lo, hi) => `${lo}-${hi}`, posMainTxt = (p) => `${p.lo}-${p.hi}`, posFragile = () => "";
const acadDe = (a) => a, recoBadge = () => "", ICONS = { places: "" }, RECO = null;
"""


def card_cases():
    """(name, f, ctx extras, expected) — expected: ('none') = no profile figure; ('wait'); ('dash'); ('zero');
    (value, 'publie' | 'estimation')."""
    off = 61.0
    base = {"cod_aff_form": "100", "taux_acces_ens": off, "stats": True, "select_form": "formation sélective"}
    bacs = {"bg": {"taux": 44.0, "source": "rapport", "n": 120}, "bt": {"taux": 12.5, "source": "estimation", "n": 40},
            "bp": {"taux": None, "masque": True}}
    rap = {"taux": 37.5, "session": 2025, "source": "doublette", "en_position": 30, "confirmes": 80}
    out = [
        ("no profile", {**base}, {"ok": False}, ("none",)),
        ("bg own report line", {**base, "bacs": bacs}, {"ch": {"rapport": rap, "semblable": {"taux": 70, "n_rapports": 4}}}, (37.5, "publie")),
        ("bg report « Autres » line", {**base, "bacs": bacs}, {"ch": {"rapport": {**rap, "source": "autres", "taux": 22.5}}}, (22.5, "publie")),
        # audit 8 third pass (owner, D1): the zone's figure: the report's route total before any estimate, else the official rate
        ("bg similar formations: the report's route total first", {**base, "bacs": bacs}, {"ch": {"semblable": {"taux": 48.5, "n_rapports": 5}, "doublette": {"taux": 9}}}, (44.0, "publie")),
        ("bg no pair figure: the official rate, never an estimate", {**base, "bacs": {}}, {"ch": {"doublette": {"taux": 30, "formation": {"taux": 52.5}}, "route": {"acces": 41.5, "candidats": 60, "taux": 40.0}}}, (61.0, "officiel")),
        ("bg national group alone: the route, as L'essentiel", {**base, "bacs": bacs}, {"ch": {"doublette": {"taux": 33.5}}}, (44.0, "publie")),
        ("bg own table, no pair line: the route total", {**base, "bacs": bacs}, {"ch": {"bg_table": 2025, "doublette": {"taux": 30, "formation": {"taux": 52.5}}}}, (44.0, "publie")),
        ("bg nothing: the route's report total", {**base, "bacs": bacs}, {"ch": {}}, (44.0, "publie")),
        ("bg nothing, no bac line: the official rate", {**base, "bacs": {}}, {"ch": {}}, (61.0, "officiel")),
        ("bg figures not loaded", {**base, "bacs": bacs}, {"ch": None}, ("wait",)),
        ("bg figures failed", {**base, "bacs": bacs}, {"ch": False}, ("dash", "indisponible")),
        ("bg details failed", {**base, "bacs": None, "bacsKo": True}, {"ch": {}}, ("dash", "indisponible")),
        ("bt own line", {**base, "bacs": bacs}, {"serie": "bt", "voie": "STMG-MER", "ch": {"voies": {"session": 2025, "doublettes": {"bt": [
            {"voie": "STMG-MER", "libelle": "STMG Msgn/ Mercatique", "taux": 17.5, "en_position": 7, "confirmes": 40}]}}}}, (17.5, "publie")),
        ("bt no line: the route's estimation", {**base, "bacs": bacs}, {"serie": "bt", "voie": "STMG-MER", "ch": {"route": {"acces": 12.5, "candidats": 40, "taux": 10}}}, (12.5, "estimation")),
        ("bp masked: the route's estimation", {**base, "bacs": bacs}, {"serie": "bp", "ch": {"route": {"acces": 23.5, "candidats": 30, "taux": 20}}}, (23.5, "estimation")),
        ("bp masked, no estimate", {**base, "bacs": bacs}, {"serie": "bp", "ch": {"route": {"acces": None, "candidats": 0, "taux": None}}}, ("dash",)),
        ("bp published zero", {**base, "bacs": {"bp": {"taux": None, "zero": True, "n": 7, "source": "publie"}}}, {"serie": "bp", "ch": {"route": {"acces": 0, "candidats": 7, "taux": 0}}}, ("zero",)),
        # D4: outside terminale the published share (11 / 40) leads, the estimate under it
        ("reo share then estimate", {**base, "reo": {"acces_estime": 31.5, "propositions": 11, "candidats": 40}}, {"reo": True}, (27.5, "reo")),
        ("reo not loaded", {**base}, {"reo": True}, ("wait",)),
        ("reo too few", {**base, "reo": {"acces_estime": None}}, {"reo": True}, ("dash",)),
    ]
    return out


@check("MC1 search card: ONE figure, the profile's, big with its source; official small; an independent oracle of the order")
def mc1(c: Ctx):
    bad = []
    prog = defs(c.js, CARD_FNS) + CARD_STUBS + """
const out = IN.cases.map(([name, f, x]) => {
  const ctx = { ok: x.ok !== false, reo: !!x.reo, serie: x.serie || "bg", session: 2025, prof: { voie: x.voie || null },
    chiffres: new Map(x.ch === undefined ? [] : [[f.cod_aff_form, x.ch]]), lec: {}, band: "ab", g: null };
  const P = carteProfil(f, ctx);
  return { name, P, html: carteFigures(f, ctx), det: carteDetail(f, ctx) };
});
process.stdout.write(JSON.stringify(out));"""
    cases = card_cases()
    res = node(prog, {"cases": [[n, f, x] for n, f, x, _ in cases]})
    for (name, f, x, exp), r in zip(cases, res):
        # owner, 2026-12-27 (cards seen whole on a phone): in sight, the figure and whether it is published or estimated; the source's
        # words, the counts and the all-candidates rate in « Détail » (`det`)
        html, P, det = r["html"], r["P"], r["det"]
        bigs = re.findall(r'class="cf-big">(.*?)</strong>', html)
        if len(bigs) != 1:
            bad.append((name, "big figures", len(bigs)))
            continue
        if exp[0] == "none":
            if P is not None or fr1(f["taux_acces_ens"]) != bigs[0] or 'href="#/profil"' not in html or "cprof" in html:
                bad.append((name, "no profile: the official rate big and the prompt", bigs[0]))
            continue
        if exp[-1] != "officiel" and ("cprof" not in html or f"<strong>{fr1(f['taux_acces_ens'])}</strong>" not in det or "officiel" not in det):
            bad.append((name, "the official rate in the detail"))
        if exp[0] == "wait":
            if "…" not in bigs[0] or "chargement" not in html:
                bad.append((name, "not loaded must say « … » and « chargement »", bigs[0]))
        elif exp[0] == "dash":
            if bigs[0] != "—":
                bad.append((name, "no figure must be « — »", bigs[0]))
            if len(exp) > 1 and exp[1] not in html:
                bad.append((name, f"« — » must say « {exp[1]} »"))
        elif exp[0] == "zero":
            if "aucune proposition" not in bigs[0]:
                bad.append((name, "a published zero", bigs[0]))
        else:
            v, kind = exp
            # audit 14: the estimate is never the large figure: the formation's own rate is, and « Détail » keeps the labelled estimate
            if kind == "estimation":
                if bigs[0] != fr1(f["taux_acces_ens"]) or fr1(v) in html or "estim-tag" in html:
                    bad.append((name, "the estimate in the card's figures", bigs[0]))
                if not re.search("· (?:pas votre bac|zone estimée)", html) or fr1(v) not in det or "estim-tag" not in det or "pas de chiffre publié pour votre bac" not in det:
                    bad.append((name, "the reason in sight, the labelled estimate in « Détail »"))
                continue
            if bigs[0] != fr1(v):
                bad.append((name, "figure", bigs[0], fr1(v)))
            src = html.split('class="cprof-src', 1)[1].split('class="cnc', 1)[0] if 'class="cprof-src' in html else ""
            if P["src"] not in det or P["k"] not in det.replace("&#39;", "'"):
                bad.append((name, "the source's full words are not in the detail"))
            if kind == "publie" and ("publié" not in src or "estim-tag" in src):
                bad.append((name, "a published figure must say « publié » and not « estimation »"))
            if kind == "officiel" and ("officiel" not in P["k"] or "officiel" not in P["src"] or "tous candidats" not in src or "estim-tag" in src or html.count(fr1(v)) != 1):
                bad.append((name, "the official rate as the figure: said official, once, no estimate"))
            if kind == "reo" and ("publié" not in src or "estim-tag" in src or "31,5" in html or "estim-tag" not in det or "31,5" not in det or det.find("publié") > det.find("31,5")):
                bad.append((name, "outside terminale: the published share, then the labelled estimate"))
        if re.search(r"chances? d'admission|probabilit", html, re.I) and "pas" not in html:
            bad.append((name, "a chance"))
    # hostile strings stay text
    o = node(prog, {"cases": [["hostile", {"cod_aff_form": HOSTILE, "taux_acces_ens": 50, "stats": True, "bacs": {}},
                                {"serie": "bt", "voie": "X", "ch": {"voies": {"session": HOSTILE, "doublettes": {"bt": [
                                    {"voie": "X", "libelle": HOSTILE, "taux": 10, "en_position": 3, "confirmes": 30}]}}}}]]})   # D1: a strong line is the one printed
    if "<img" in o[0]["html"] + o[0]["det"]:
        bad.append("a stored string unescaped in the card")
    return not bad, f"{len(cases)} crafted cards; problems {bad[:5]}"


# ------------------------------------------------------------------------------------------------------- MC2 the card's fold
# owner, 2026-12-13 (option A, reverses sprint A4's fold of the position): the admits' position is the card's second bubble, beside
# the profile's figure (cartePosLine called once, from carteFigures, never for a student outside terminale); the per-bac rates and the
# most represented line stay in the fold, which no longer carries the position
@check("MC2 card structure: the position beside the profile's figure (second bubble); per-bac rates and most represented line folded")
def mc2(c: Ctx):
    bad = []
    fig, card, more = top(c.js, "carteFigures"), top(c.js, "carteCard"), top(c.js, "carteMore")
    for fn in ("carteBacs", "carteMajo"):
        if fn + "(" in fig:
            bad.append(f"carteFigures calls {fn}: it belongs in the fold")
    if fig.count("cartePosLine(f, ctx)") != 1 or 'const pos = ctx.reo ? "" : cartePosLine(f, ctx);' not in fig or "${pos}</div>" not in fig:
        bad.append("carteFigures does not draw the position as the second bubble")
    if "cartePosLine(" in card or not re.search(r"\$\{carteMore\(f, ctx\.reo, carteDetail\(f, ctx\) \+ carteSens\(f, z, ctx\)\)", card):
        bad.append("carteCard still folds the position, or lost its fold")
    if "carteBacs(f)" not in more or "carteMajo(f)" not in more:
        bad.append("carteMore lost a block")
    if "CARTE_NOT_CHANCE" not in fig or "pas vos chances" not in c.js[c.js.find("const CARTE_NOT_CHANCE"):][:120]:
        bad.append("the two figures without the « pas vos chances » line")
    if card.count("carteFigures(") != 1:
        bad.append("carteFigures drawn more than once in a card")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------- MC3 tab answers
ANS_STUBS = """
const store = { get: (k, d) => (k === "profile" ? IN.profile : d) };
const isReo = (p) => !!(p && p.statut === "reorientation");
const bacProfile = () => IN.profile;
const profileRate = () => IN.pr;
const eurosRange = (a, b) => `${a}-${b} €`;
"""


@check("MC3 formation tabs open on an answer: official rate + « pas vos chances », labelled estimates, top jury field, escaped")
def mc3(c: Ctx):
    bad = []
    prog = defs(c.js, ["esc", "fmt", "pct", "pct1", "isNum", "pc1d", "ESTIM_DEF", "estimTag", "FC_RE", "hasFc", "FC_TOTAL", "FC_TOTAL_REO", "prSrcShort", "ficheAnswers", "reoWhy", "reoShare", "REO_FAR", "reoFar", "REO_FAR_TXT", "ifsiFpcCard", "tabbed"]) + ANS_STUBS + """
const A = ficheAnswers(IN.r, IN.d);
const T = tabbed("t", [["a", "A", "<p>x</p>", A.admission], ["b", "B", "", "lonely answer"], ["c", "C", "<p>y</p>", ""]]);
process.stdout.write(JSON.stringify({ A, T }));"""
    r = {"session": 2025, "taux_acces_ens": 61.5, "acc_tot": 120, "capa_fin": 100}
    d = {"grille": {"grille": True, "session": 2026, "champs": [{"champ": "Résultats académiques", "poids": 50},
                                                                   {"champ": HOSTILE, "poids": 10}, {"champ": "Motivation", "poids": 40}]},
         "vie": {"mensuel": {"min": 700, "max": 900}, "annuel": {"min": 8000, "max": 9500}, "mois": 10},
         "success": {"etab_label": "Univ X", "discipline_label": "Droit", "kinds": {"passage": {"taux": 43.25, "cohort": 2022}}},
         "metiers": {"status": "ok", "metiers": [{"nom": HOSTILE}, {"nom": "Avocat"}]},
         "history": [{"session": 2024}, {"session": 2022}, {"session": 2025}]}
    o = node(prog, {"r": r, "d": d, "profile": None, "pr": None})
    A = o["A"]
    if fr1(61.5) not in A["admission"] or "pas vos chances d'admission" not in A["admission"] or "120 admis pour 100 places" not in A["admission"]:
        bad.append(("admission without a profile", A["admission"][:160]))
    if "« <strong>Résultats académiques</strong> »" not in A["jury"] or "Motivation" in A["jury"] or "50 %" not in A["jury"]:
        bad.append(("jury: the field of the highest weight", A["jury"][:160]))
    if "700-900 €" not in A["cout"] or "estim-tag" not in A["cout"]:
        bad.append(("costs", A["cout"][:160]))
    if "43,3 %" not in A["reussite"] and "43,2 %" not in A["reussite"]:
        bad.append(("success", A["reussite"][:160]))
    if "3 campagnes" not in A["historique"] or "2022–2025" not in A["historique"]:
        bad.append(("history", A["historique"]))
    if "<img" in json.dumps(A):
        bad.append("an answer prints a stored string unescaped")
    if not re.search(r'id="panel-t-a"[^>]*><p class="tab-answer">', o["T"]) or "lonely answer" in o["T"] or "tab-c" in o["T"] and 'id="panel-t-c"' not in o["T"]:
        bad.append(("tabbed: the answer first, an empty tab stays out", o["T"][:200]))
    # a tie of the highest weight names both; a profile figure that is an estimate is labelled; one published names its report
    d2 = {**d, "grille": {"grille": True, "champs": [{"champ": "A1", "poids": 40}, {"champ": "B1", "poids": 40}, {"champ": "C1", "poids": 20}]}}
    o2 = node(prog, {"r": r, "d": d2, "profile": {"serie": "bg"}, "pr": {"taux": 33.5, "kind": "estimation", "what": "vos deux spécialités"}})
    A2 = o2["A"]
    if "« <strong>A1</strong> » et « <strong>B1</strong> »" not in A2["jury"] or "chacun" not in A2["jury"]:
        bad.append(("jury tie", A2["jury"][:160]))
    if fr1(33.5) not in A2["admission"] or "estim-tag" not in A2["admission"] or fr1(61.5) not in A2["admission"]:
        bad.append(("an estimated profile figure must be labelled, the official rate kept", A2["admission"][:200]))
    o3 = node(prog, {"r": r, "d": d, "profile": {"serie": "bg"}, "pr": {"taux": 41, "kind": "publie", "session": 2025, "what": "vos deux spécialités"}})
    if "publié, rapport du jury 2025" not in o3["A"]["admission"] or "estim-tag" in o3["A"]["admission"]:
        bad.append(("a published profile figure", o3["A"]["admission"][:200]))
    d5 = {**d, "grille": {"grille": True, "champs": [{"champ": HOSTILE, "poids": 60}, {"champ": "B", "poids": 40}]}}
    if "<img" in node(prog, {"r": r, "d": d5, "profile": None, "pr": None})["A"]["jury"]:
        bad.append("the top field unescaped")
    o4 = node(prog, {"r": r, "d": {**d, "reorientation": {"acces_estime": 18.5}}, "profile": {"statut": "reorientation"}, "pr": None})
    if fr1(18.5) not in o4["A"]["admission"] or "estim-tag" not in o4["A"]["admission"]:
        bad.append(("outside terminale", o4["A"]["admission"][:160]))
    for a in (A, A2, o3["A"], o4["A"]):
        for k, v in a.items():
            if re.search(r"vos chances (sont|de)|probabilit|vous serez admis", v, re.I):
                bad.append(("a chance", k))
    return not bad, f"problems {bad[:5]}"


# ------------------------------------------------------------------------------------------------------- MC4 search default
@check("MC4 search default: the profile's académie (else town) on a first visit only, said with « toute la France »; zone filter said; 50 km")
def mc4(c: Ctx):
    bad = []
    js = c.js
    m = re.search(r"const CARTE_KM_DEFAULT = (\d+);", js)
    if not m or m.group(1) != "50":
        bad.append("CARTE_KM_DEFAULT is not 50")
    if re.search(r"km: 25\b|\|\| 25\b|: 25\)", js):
        bad.append("a 25 km default left")
    vc = top(js, "viewCarte")
    cond = re.search(r"if \(!procheOu && \(proche \|\| \(fresh && !share && !fromOldLink && !firstStore\)\) && !F\.lieu && !F\.autour\)", vc)
    if not cond:
        bad.append("the default is not limited to a first visit with no link and no saved filters")
    if 'store.get("carteFiltres2", null) !== null' not in vc or "carteUI.pendingQ != null" not in vc:
        bad.append("the first-visit guards read nothing")
    if "carteNear(CARTE_ACADS)" not in vc or 'F.lieu = { t: "acad"' not in vc.replace("F.lieu = {t:", "F.lieu = { t:"):
        bad.append("not the profile's académie")
    if "km: CARTE_KM_DEFAULT" not in vc:
        bad.append("the town's radius")
    if "data-toute-france>Chercher dans toute la France</button>" not in vc:
        bad.append("no way back to the whole country")
    if "indiquée dans « Mon profil »" not in vc:
        bad.append("the line does not say where the place comes from")
    if "data-clear-zones" not in vc or "Votre zone" not in vc:
        bad.append("a kept zone filter is not said with its clear button")
    tf = vc[vc.find("data-toute-france]"):][:900] if "data-toute-france]" in vc else ""
    if not tf or "F.lieu = null" not in tf or "F.autour = null" not in tf or "save(" not in tf:
        bad.append("« toute la France » does not clear and save the place")
    # Codex: the list keeps what the map shows; the map must go back to the whole country, not stay on the académie
    if "fitBounds(CARTE_FRANCE" not in tf or tf.find("fitBounds(CARTE_FRANCE") > tf.find("save("):
        bad.append("« toute la France » leaves the map on the automatic place (the list stays limited to it)")
    if "isReo(" not in vc[:vc.find("if (fresh && !share")] and "bacProfile" not in vc[:vc.find("if (fresh && !share")]:
        pass                                                                 # an académie of a reorientation profile is kept too (reoAcademie is never read)
    if "reoAcademie" in vc[vc.find("if (fresh && !share"):vc.find("if (fresh && !share") + 900]:
        bad.append("the default reads the reorientation académie kept apart")
    # CI of A4 (AD7): an old « #/s/ » link after the automatic place drops it and fits the map to the words; the map never
    # restores the earlier view when a fit is pending (Leaflet ignores a fit during that zoom animation: « 0 dans la partie visible »)
    pq = re.search(r"if \(carteUI\.pendingQ != null\) \{[^\n]*\}", vc)
    if not pq or not all(x in pq.group(0) for x in ('F.auto = ""', 'carteUI.lieuAuto = ""', "carteUI.fit = true", "F.lieu = null", "F.autour = null")):
        bad.append("an old link keeps the automatic place or the map's earlier view")
    if not re.search(r"if \(!carteUI\.fit && carteUI\.type === type && [^\n]*carteUI\.map\.fitBounds\(carteUI\.bounds, \{ animate: false \}\)", vc):
        bad.append("the earlier view is restored over a pending fit, or animated")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------- MC5 profile form
@check("MC5 « Mon profil »: one « Ce que ça change » sentence per field, longer text folded; average and lycée folded")
def mc5(c: Ctx):
    bad = []
    pf = top(c.js, "profileForm")
    prog = top(c.js, "esc") + top(c.js, "fmt") + """
const JV = { academies: ["Lyon", "Créteil"], series: [{ code: "bg", label: "bac général" }, { code: "bt", label: "bac techno" }],
  specialties: [{ code: "MATHS", short: "Maths" }, { code: "SES", short: "SES" }, { code: "PC", short: "PC" }],
  mentions: [{ code: "ab", label: "Assez bien", min: 12, max: 14 }], voies: { bt: [{ code: "STMG", label: "STMG" }] } };
const isReo = (p) => p.statut === "reorientation";
const acadLabel = (a) => a;
const REO_LABEL = "Je me réoriente";
const villeField = () => '<div class="pf-field">VILLE<div class="pf-why">Ce que ça change : la distance.</div></div>';
const PF_SAVE = "<p>SAVE</p>";
const validMoyenne = (m) => (typeof m === "number" ? m : null);
const bandOf = () => "ab";
""" + pf + """
process.stdout.write(JSON.stringify(IN.profiles.map((p) => profileForm(p, false))));"""
    profs = [{"serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab"}, {"serie": "bt", "mention": "ab"},
             {"serie": "bg", "spe1": "MATHS", "spe2": "PC", "moyenne": 13.4, "lycee": {"nom": "L"}, "boursier": True}]
    out = node(prog, {"profiles": profs})
    for p, h in zip(profs, out):
        whys = re.findall(r'<div class="pf-why">(.*?)</div></div>', h, re.S)
        if len(whys) < 4:
            bad.append(("fields", len(whys)))
        for w in whys:
            plain = re.sub(r"<details.*?</details>", "", w, flags=re.S)
            plain = re.sub(r"<[^>]+>", "", plain).strip()
            if "Ce que ça change" not in plain:
                bad.append(("a field without « Ce que ça change »", plain[:60]))
            sentences = [s for s in re.split(r"(?<=[.!?])\s+", re.sub(r"Votre profil a deux fois.*?avant\.", "", plain)) if s.strip()]
            if len(sentences) > 2 or len(plain) > 260:
                bad.append(("more than one short sentence in sight", plain[:80]))
        folds = re.findall(r'<details class="pf-fold"( open)?>', h)
        if len(folds) != 2:
            bad.append(("two folded groups", len(folds)))
        moy, lyc = 'name="moyenne"', 'id="lyc-q"'
        for name, tag in (("average", moy), ("lycée", lyc)):
            i = h.find(tag)
            j = h.rfind('<details class="pf-fold"', 0, i)
            if i < 0 or j < 0 or h.find("</details>", j) < i and h[j:i].count("</details>") > h[j:i].count("<details class=\"pf-more\""):
                bad.append((name, "not folded"))
        opened = [bool(x) for x in folds]
        want = bool(p.get("moyenne")), bool(p.get("lycee") or p.get("boursier"))
        if len(opened) == 2 and tuple(opened) != want:
            bad.append(("a filled group must open, an empty one stay folded", opened, want))
    return not bad, f"{len(profs)} profiles; problems {bad[:5]}"


# ------------------------------------------------------------------------------------------------------- MC6 not found
@check("MC6 « Page introuvable »: unknown route, a 404 answer, the server's unknown addresses (404); real pages never")
def mc6(c: Ctx):
    bad = []
    js = c.js
    vi = top(js, "viewIntrouvable")
    for need in ("<h1>Page introuvable</h1>", "data-introuvable", 'role="search"', "#/s/${encodeURIComponent(q)}", "esc(what"):
        if need not in vi:
            bad.append(("viewIntrouvable", need))
    if 'dataset.rendered = "introuvable"' not in vi:
        bad.append("the view does not mark itself (no trust block, U checks)")
    se = top(js, "showError")
    if not re.search(r"e\.status === 404 \|\| e\.status === 422\) && NF_WHAT\[a\]\) return viewIntrouvable", se) or "<h1>Page indisponible</h1>" not in se:
        bad.append("a 404 answer does not draw the view")
    ae = top(js, "apiError")
    if "e.status = r.status" not in ae:
        bad.append("an API error loses its status")
    rv = top(js, "routeView")
    if not re.search(r"if \(a\) return viewIntrouvable\(\);", rv):
        bad.append("an unknown route draws something else")
    # every route the router names is reached before the fallback
    fallback = rv.find("if (a) return viewIntrouvable();")
    names = set(re.findall(r'a === "([\w-]+)"', rv[:fallback]))
    for want in ("f", "carte", "voeux", "profil", "metiers", "info", "diplome", "chiffres", "compare", "projet"):
        if want not in names:
            bad.append(("a route missing before the fallback", want))
    # the server
    from fastapi.testclient import TestClient
    import os
    os.environ.setdefault("SUPTRACKER_DB", str(c.db))
    api = c.module("api") if "api" in c.py else __import__("suptracker.api", fromlist=["app"])
    seo = c.module("seo")
    body = seo.not_found_body(HOSTILE)
    if "<img" in body or "data-introuvable" not in body or "Page introuvable" not in body or "/#/carte" not in body:
        bad.append(("not_found_body", body[:200]))
    if c.db.exists():
        cl = TestClient(api.app)
        for path in ("/nimporte", "/formation/999999999", "/metier/MET.99999999"):
            r = cl.get(path)
            if r.status_code != 404 or "data-introuvable" not in r.text or "Page introuvable" not in r.text:
                bad.append((path, r.status_code))
        r = cl.get("/aide")
        if r.status_code != 200 or "data-introuvable" in r.text:
            bad.append(("a real page", r.status_code))
    return not bad, f"problems {bad[:6]}"


# ------------------------------------------------------------------------------------------------------- MC7 link preview
def png_size(b: bytes):
    if b[:8] != b"\x89PNG\r\n\x1a\n" or b[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", b[16:24])


@check("MC7 link preview: og:image absolute on the canonical's origin with the file digest, size tags, twitter card; 1200x630 PNG")
def mc7(c: Ctx):
    import hashlib
    bad = []
    seo = c.module("seo")
    f = STATIC / "og.png"
    raw = f.read_bytes() if f.exists() else b""
    if png_size(raw) != (1200, 630):
        bad.append(("og.png size", png_size(raw)))
    if not raw or len(raw) > 300_000:
        bad.append(("og.png weight", len(raw)))
    digest = hashlib.sha256(raw).hexdigest()[:12]
    head = seo.head_tags("T", "D", "https://example.org/formation/1", True, None)
    m = re.search(r'<meta property="og:image" content="([^"]+)">', head)
    if not m or m.group(1) != f"https://example.org/static/og.png?v={digest}":
        bad.append(("og:image", m.group(1) if m else None))
    for t in ('property="og:image:width" content="1200"', 'property="og:image:height" content="630"',
              'property="og:image:type" content="image/png"', 'property="og:image:alt"', 'name="twitter:card" content="summary_large_image"'):
        if t not in head:
            bad.append(("tag", t))
    h2 = seo.head_tags("T", "D", "https://evil.example/x?h=1", True, None)
    if 'content="https://evil.example/static/og.png' not in h2:
        bad.append("not the canonical's own origin")
    h3 = seo.head_tags("T", "D", 'https://a.example/"><script>', True, None)
    if "<script>" in h3.split('og:image" content="')[1].split(">")[0]:
        bad.append("og:image unescaped")
    if c.db.exists():
        import os
        from fastapi.testclient import TestClient
        import suptracker.api as API
        cl = TestClient(API.app)
        old = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")
        os.environ["VERCEL_PROJECT_PRODUCTION_URL"] = "supcompass.example"          # the canonical origin of production
        try:
            r = cl.get("/aide", headers={"host": "attaquant.example"})
        finally:
            if old is None:
                os.environ.pop("VERCEL_PROJECT_PRODUCTION_URL", None)
            else:
                os.environ["VERCEL_PROJECT_PRODUCTION_URL"] = old
        if "attaquant.example/static/og.png" in r.text or "https://supcompass.example/static/og.png?v=" not in r.text:
            bad.append("the Host header names the image's origin")
        r2 = cl.get("/static/og.png")
        if r2.status_code != 200 or r2.headers.get("content-type") != "image/png":
            bad.append(("served", r2.status_code))
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------- MC8 trust block
@check("MC8 « D'où viennent ces chiffres ? »: one aside after <main>, hidden by default, figure pages only, the right words")
def mc8(c: Ctx):
    bad = []
    h = c.html
    i, j = h.find('<main id="view"'), h.find('<aside id="trust"')
    if i < 0 or j < i or h.count('id="trust"') != 1 or not re.search(r'<aside id="trust"[^>]*\bhidden\b', h):
        bad.append("the shell's aside")
    if h.find("</main>") > j:
        bad.append("the aside sits inside <main>")
    prog = defs(c.js, ["esc", "metaYears", "yearsSpan", "TRUST_PAGES", "trustHtml"]) + """
var META = { years: [2022, 2023, 2024, 2025] };
process.stdout.write(JSON.stringify({ html: trustHtml(), pages: [...TRUST_PAGES] }));"""
    o = node(prog, {})
    t = o["html"]
    for need in ("D'où viennent ces chiffres ?", "ministère", "2022–2025", "2025", "« estimation »", "fait foi", 'href="#/info/nos-chiffres"'):
        if need not in t:
            bad.append(("words", need))
    if re.search(r"\d+[,.]?\d* ?%", t):
        bad.append("the block prints a figure")
    pages = set(o["pages"])
    for must in ("f", "carte", "voeux", "parcours", "compare", "diplome"):
        if must not in pages:
            bad.append(("a figure page without the block", must))
    for never in ("", "info", "profil", "metier", "metiers", "stats", "aide", "calendrier", "kit", "transfert"):
        if never in pages:
            bad.append(("a page that must not carry it", never))
    rt = top(c.js, "route")
    if 'setTrust(a === "info" ? "" : a)' not in rt or 'dataset.rendered === "introuvable") { setTrust(""); markTab(""); }' not in rt:
        bad.append("route() does not set / clear the block")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------- MC9 privacy
@check("MC9 privacy: search words expire after QUERY_RETENTION_DAYS (SQLite and Lua); comparator and projets POSTed, no-store; said")
def mc9(c: Ctx):
    import tempfile
    bad = []
    A = c.module("analytics")
    q = getattr(A, "QUERY_RETENTION_DAYS", None)
    if not isinstance(q, int) or not 1 <= q <= 90 or q >= A.RETENTION_DAYS:
        bad.append(("QUERY_RETENTION_DAYS", q))
    # the SQLite store, re-read: the query keys' expiry vs a day counter's
    with tempfile.TemporaryDirectory() as d:
        s = A.SqliteStore(Path(d) / "c.sqlite")
        k = A._day_keys(A.today())
        now = time.time()
        s.apply("rl:x", k["d"], [("h", k["d"], "pv"), ("w", k["q"], "bts ndrc", k["seen"], "q|bts ndrc|v1"),
                                 ("w", k["q0"], "zzz", k["seen"], "q0|zzz|v1"), ("o", k["f"], "123", k["seen"], "f|123|v1")])
        import sqlite3
        con = sqlite3.connect(str(Path(d) / "c.sqlite"))
        rows = {kk: e for kk, f, n, e in con.execute("SELECT k, f, n, exp FROM h")}
        # elite red team: an expired word is never READ, even before the random sweep deletes it (a quiet self-hosted site)
        con.execute("UPDATE h SET exp = ? WHERE k = ?", [now - 60, k["q"]])
        con.commit()
        con.close()
        if s.hgetall_many([k["q"]])[0]:
            bad.append("an expired search word is still read from the SQLite store")
        days = {kk: (e - now) / 86400 for kk, e in rows.items()}
        if not (q - 1 <= days.get(k["q"], -1) <= q + 1) or not (q - 1 <= days.get(k["q0"], -1) <= q + 1):
            bad.append(("search words expiry (days)", round(days.get(k["q"], -1)), round(days.get(k["q0"], -1))))
        if not (A.RETENTION_DAYS - 1 <= days.get(k["d"], -1) <= A.RETENTION_DAYS + 1) or not (A.RETENTION_DAYS - 1 <= days.get(k["f"], -1)):
            bad.append("the other counters' retention changed")
        # Codex (PR #173): words written before the 62-day rule kept a 400-day expiry; reopening the store deletes them, a day
        # counter of the same old day stays
        from datetime import timedelta as _td
        oldk = A._day_keys(A.today() - _td(days=q + 40))
        con = sqlite3.connect(str(Path(d) / "c.sqlite"))
        for kk in (oldk["q"], oldk["q0"], oldk["d"]):
            con.execute("INSERT OR REPLACE INTO h VALUES (?, 'mot', 4, ?)", [kk, now + 300 * 86400])
        con.commit()
        con.close()
        s2 = A.SqliteStore(Path(d) / "c.sqlite")
        got = s2.hgetall_many([oldk["q"], oldk["q0"], oldk["d"]])
        if got[0] or got[1]:
            bad.append("typed words older than QUERY_RETENTION_DAYS kept by a store written before the rule (SQLite)")
        if not got[2]:
            bad.append("the purge of old typed words removed another counter")
    # the dashboard never reads a day's typed words past QUERY_RETENTION_DAYS (Redis keys of an earlier version keep 400 days),
    # and purges them (Upstash: SCAN + DEL of those keys only)
    class _Rec(A.UpstashStore):
        def __init__(self):
            self.calls, self.read = [], []
            self.url, self.token, self.timeout = "https://x", "t", 1

        def _call(self, path, body):
            self.calls.append(body)
            if body and body[0] == "SCAN":
                pat = body[3]
                kind = pat.split(":")[1]
                old_day = (A.today() - __import__("datetime").timedelta(days=q + 5)).isoformat()
                new_day = A.today().isoformat()
                return {"result": ["0", [f"st:{kind}:{old_day}", f"st:{kind}:{new_day}"]]}
            if path == "/pipeline":
                self.read += [c[1] for c in body if c and c[0] == "HGETALL"]
                return [{"result": []} for _ in body] if body and body[0][0] == "HGETALL" else [{"result": 0} for _ in body]
            return {"result": 1}

        def pfcount_many(self, groups):
            return [0 for _ in groups]
    rec = _Rec()
    saved = A._STORE
    A.reset_store(rec)
    try:
        A._PURGED_ON[:] = []
        A.summarize(days=180)
    except Exception as e:  # noqa: BLE001
        bad.append(("summarize on a recording store", repr(e)[:120]))
    finally:
        A.reset_store(saved)
    stale = [kk for kk in rec.read if A.old_query_key(kk)]
    if stale:
        bad.append(("the dashboard reads typed words past QUERY_RETENTION_DAYS", stale[:2]))
    if not any(kk.split(":")[1] in ("q", "q0") for kk in rec.read):
        bad.append("the dashboard no longer reads recent typed words")
    dels = [c[1] for b in rec.calls if isinstance(b, list) for c in b if isinstance(c, list) and c and c[0] == "DEL"]
    if len(dels) != 2 or not all(A.old_query_key(kk) for kk in dels):
        bad.append(("old typed words not purged from Redis (or a recent one deleted)", dels))
    # the event builder sends the words with the short-lived op
    src = c.src("analytics")
    if not re.search(r'\("w", k\["q"\], p\["q"\]', src) or not re.search(r'\("w", k\["q0"\], p\["q"\]', src) or re.search(r'\("o", k\["q0?"\]', src):
        bad.append("the search words are not written with the short-lived op")
    lua = A.lua_script()
    if f"if op == 'w' then kt = {q * 86400} end" not in lua or "redis.call('EXPIRE', k, kt)" not in lua:
        bad.append("the Lua script keeps the words RETENTION_DAYS")
    # private routes
    api_src, js = c.src("api"), c.js
    py_r = re.search(r"PRIVE_ROUTES = \((.*?)\)\s", api_src, re.S)
    js_r = re.search(r"const API_PRIVE = \[(.*?)\];", js, re.S)
    py_set = set(re.findall(r'"(/api/[^"]+)"', py_r.group(1))) if py_r else set()
    js_set = set(re.findall(r'"(/api/[^"]+)"', js_r.group(1))) if js_r else set()
    for r in ("/api/compare", "/api/projet/liste"):
        if r not in py_set or r not in js_set:
            bad.append(("not private", r))
    if py_set != js_set:
        bad.append(("PRIVE_ROUTES and API_PRIVE differ", py_set ^ js_set))
    cache = c.module("cache")
    for path in ("/api/compare", "/api/projet/liste"):
        if cache.policy(path)[0] != cache.NO_STORE:
            bad.append(("cache", path, cache.policy(path)))
    vp = top(js, "viewProjet")
    if "/api/projet/${" in vp or "/api/projet/liste?ids=" not in vp:
        bad.append("the projets page asks one address per vœu")
    vc = top(js, "viewCompare")
    if "fetch(" in vc or "/api/compare?ids=" not in vc:
        bad.append("the comparator bypasses api()")
    legal = c.src("legal")
    if "gardées {A.QUERY_RETENTION_DAYS} jours au plus" not in legal or "comparateur" not in legal or "Préparer mes projets" not in legal:
        bad.append("the privacy page does not say it")
    if c.db.exists():
        from fastapi.testclient import TestClient
        import suptracker.api as API
        cl = TestClient(API.app)
        con = __import__("duckdb").connect(str(c.db), read_only=True)
        cod = con.execute("SELECT max(cod_aff_form) FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)").fetchone()[0]
        con.close()
        r = cl.post("/api/projet/liste", json={"params": f"ids={cod},abc,{cod}"})
        j = r.json() if r.status_code == 200 else {}
        if r.status_code != 200 or len(j.get("formations", [])) != 3 or j["formations"][1] is not None or r.headers.get("cache-control") != "no-store":
            bad.append(("/api/projet/liste", r.status_code, str(j)[:80]))
        elif j["formations"][0] != cl.get(f"/api/projet/{cod}").json():
            bad.append("/api/projet/liste differs from /api/projet/<code>")
        r = cl.post("/api/compare", json={"params": f"ids={cod}"})
        if r.status_code != 200 or r.headers.get("cache-control") != "no-store":
            bad.append(("/api/compare by POST", r.status_code))
    return not bad, f"words kept {q} days; problems {bad[:6]}"


# ------------------------------------------------------------------------------------------------------- MC10 docs
@check("MC10 docs and wiring: test file and CI duration, README section, CLAUDE.md rule, nightly browser suite")
def mc10(c: Ctx):
    bad = []
    if not (ROOT / "tests" / "test_clair.py").exists():
        bad.append("test file")
    if "tests/test_clair.py" not in json.loads((ROOT / "tests" / "durations.json").read_text()):
        bad.append("CI duration")
    if "Moins de chiffres, plus clair" not in (ROOT / "README.md").read_text():
        bad.append("README")
    if "Moins de chiffres, plus clair" not in memoire.texte():
        bad.append("CLAUDE.md")
    import browser_nightly as BN
    if "clair" not in BN.SUITE or "MC11" not in BN.SUITE.get("clair", ()):
        bad.append("nightly browser suite")
    if "clair" not in BN.SECONDS:
        bad.append("browser seconds")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------------------------------------------- MC11 browser
BROWSER = r"""
const { chromium } = require('playwright');
const base = process.argv[1], P = JSON.parse(process.argv[2]);
(async () => {
  const b = await chromium.launch(); const errs = []; const out = {};
  const open = async (name, profile, hash, wait, vw = 393, extra = null) => {
    const ctx = await b.newContext({ viewport: { width: vw, height: 851 }, isMobile: true, hasTouch: true });
    await ctx.route(/tile\.openstreetmap\.org/, (r) => r.abort());
    await ctx.addInitScript(([pr, ex]) => { try { if (pr) localStorage.setItem('profile', JSON.stringify(pr)); if (ex) for (const [k, v] of Object.entries(ex)) localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }, [profile, extra]);
    const p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(name + ': ' + e.message));
    await p.goto(base + hash);
    if (wait) await p.waitForSelector(wait, { timeout: 90000 }).catch(() => {});
    await p.waitForTimeout(1200);
    return [ctx, p];
  };
  const width = (p) => p.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
  // 1. the search card for a bac général profile (académie by default), then « toute la France »
  let [ctx, p] = await open('carte', P.bg, '/#/carte', '.rc');
  // the figure of the very card read below: another card's (read off the zones) comes before the per-bac answer (PR 324)
  await p.waitForFunction(() => { const e = document.querySelector('.rc .cprof .cf-big'); return !!e && !/…/.test(e.textContent); }, null, { timeout: 90000 }).catch(() => {});
  out.carte = await p.evaluate(() => { const c = [...document.querySelectorAll('.rc')].find((x) => x.querySelector('.cprof')) || document.querySelector('.rc');
    return { bigs: c ? c.querySelectorAll('.cf-big').length : -1, big: c && c.querySelector('.cf-big') ? c.querySelector('.cf-big').textContent : '', small: !!(c && c.querySelector('.cof-petit')),
      posOut: c ? [...c.querySelectorAll('.cpos')].filter((e) => !e.closest('details')).length : -1, auto: (document.querySelector('.cs-auto') || { textContent: '' }).textContent,
      count: (document.querySelector('#cs-status') || { textContent: '' }).textContent.slice(0, 120) }; });
  out.carte.w = await width(p);
  const btn = await p.$('[data-toute-france]');
  if (btn) { await btn.click(); await p.waitForTimeout(2500); }
  out.carte.after = await p.evaluate(() => ({ auto: !!document.querySelector('.cs-auto'), lieu: (document.querySelector('#cs-lieu') || { value: '' }).value,
    count: (document.querySelector('#carte-count') || { textContent: '' }).textContent }));
  await p.reload(); await p.waitForSelector('.rc', { timeout: 90000 }).catch(() => {}); await p.waitForTimeout(1500);
  out.carte.reload = await p.evaluate(() => ({ auto: !!document.querySelector('.cs-auto'), lieu: (document.querySelector('#cs-lieu') || { value: '' }).value }));
  await ctx.close();
  // 2. a bac techno card
  [ctx, p] = await open('carte-bt', P.bt, '/#/carte', '.rc');
  await p.waitForTimeout(4000);
  out.bt = await p.evaluate(() => { const c = [...document.querySelectorAll('.rc')].find((x) => x.querySelector('.cprof')); return { k: c ? c.querySelector('.cf-k').textContent : '', bigs: c ? c.querySelectorAll('.cf-big').length : -1 }; });
  out.bt.w = await width(p);
  await ctx.close();
  // 3. the formation page: each tab's answer first; the trust block under it
  [ctx, p] = await open('fiche', P.bg, '/#/f/' + P.formation, '.tabpanel');
  await p.waitForTimeout(2500);
  out.fiche = await p.evaluate(() => ({ panels: [...document.querySelectorAll('.tabpanel')].map((x) => x.querySelector(':scope > :not(.warn)') && x.querySelector(':scope > :not(.warn)').matches('.tab-answer, #en-bref')),
    trust: !document.getElementById('trust').hidden && /D'où viennent ces chiffres/.test(document.getElementById('trust').textContent) }));
  out.fiche.w = await width(p);
  await p.goto(base + '/#/'); await p.waitForTimeout(1500);
  out.home = await p.evaluate(() => ({ trust: !document.getElementById('trust').hidden }));
  await ctx.close();
  // 4. not found, by the server and by the app; 320 px
  [ctx, p] = await open('nf-server', null, '/nimporte', 'h1', 320);
  out.nf = { server: await p.evaluate(() => [document.querySelector('h1').textContent, !!document.querySelector('[data-introuvable]'), document.title]) , w: await width(p) };
  await p.goto(base + '/#/nimporte'); await p.waitForTimeout(1500);
  out.nf.app = await p.evaluate(() => [document.querySelector('h1').textContent, !!document.querySelector('.nf-search'), document.getElementById('trust').hidden]);
  await p.goto(base + '/#/f/999999999'); await p.waitForTimeout(2500);
  out.nf.fiche = await p.evaluate(() => document.querySelector('h1') ? document.querySelector('h1').textContent : '');
  await ctx.close();
  // 5. the profile form at 320 px
  [ctx, p] = await open('profil', P.bg, '/#/profil', '#pf', 320);
  out.profil = { w: await width(p), folds: await p.$$eval('.pf-fold', (x) => x.length) };
  await ctx.close();
  await b.close();
  process.stdout.write(JSON.stringify({ out, errs }));
})();
"""


@check("MC11 browser (--browser): one figure per card, tab answers, « Page introuvable », trust block, search default; 0 JS error")
def mc11(c: Ctx):
    import os
    import socket
    import subprocess
    if not c.browser:
        return True, "skipped (run with --browser)"
    import duckdb
    con = duckdb.connect(str(c.db), read_only=True)
    last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    form = con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND fili = 'Licence' ORDER BY nb_voe_pp DESC LIMIT 1", [last]).fetchone()[0]
    con.close()
    P = {"bg": {"statut": "terminale", "serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab", "academie": "Lyon"},
         "bt": {"statut": "terminale", "serie": "bt", "mention": "ab", "academie": "Lyon"}, "formation": str(form)}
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
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}", json.dumps(P)], capture_output=True, text=True, timeout=900)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-400:]
    o = json.loads(r.stdout)
    v, bad = o["out"], [e for e in o["errs"] if "openstreetmap" not in e]
    for k in ("carte", "bt", "fiche", "nf", "profil"):
        w = v[k]["w"]
        if w[0] > w[1] + 1:
            bad.append((k, "horizontal scroll", w))
    ca = v["carte"]
    if ca["bigs"] != 1 or "…" in ca["big"] or not ca["small"] or ca["posOut"] != 1:   # option A: the position is the second bubble
        bad.append(("carte", ca))
    if "Lyon" not in ca["auto"] and "académie" not in ca["auto"]:
        bad.append(("the académie default is not said", ca["auto"][:80]))
    if ca["after"]["auto"] or ca["after"]["lieu"] or ca["reload"]["auto"] or ca["reload"]["lieu"]:
        bad.append(("« toute la France » does not stick", ca["after"], ca["reload"]))
    # Codex: after « toute la France » the visible part of the map is the country (most matching formations listed), not the académie
    nums = [int(x.replace("\u202f", "").replace("\xa0", "").replace(" ", "")) for x in re.findall(r"([\d\u202f\xa0 ]+?)\s(?:formations? correspondant|dans la partie visible)", ca["after"].get("count", ""))]
    if len(nums) != 2 or nums[1] < 0.8 * nums[0]:
        bad.append(("« toute la France » keeps the map on the automatic place", ca["after"].get("count", "")[:160]))
    # « Tous les bacs technos » when the report gives one rate for all of them (review of the short cards)
    if v["bt"]["k"] not in ("Votre bac", "Tous les bacs technos") or v["bt"]["bigs"] != 1:
        bad.append(("bt", v["bt"]))
    if not v["fiche"]["panels"] or not all(v["fiche"]["panels"]) or not v["fiche"]["trust"]:
        bad.append(("fiche", v["fiche"]))
    if v["home"]["trust"]:
        bad.append("the trust block on the home")
    nf = v["nf"]
    if nf["server"][0] != "Page introuvable" or not nf["server"][1] or nf["app"][0] != "Page introuvable" or not nf["app"][1] or not nf["app"][2] \
            or nf["fiche"] != "Page introuvable":
        bad.append(("introuvable", nf))
    if v["profil"]["folds"] != 2:
        bad.append(("profil", v["profil"]))
    return not bad, f"phone journeys; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------- MC12 mutation test
def _mut(s: str, old: str, new: str) -> str:
    assert s.count(old) >= 1, old
    return s.replace(old, new, 1)


def mutants(c: Ctx):
    js, html, an, seo, legal, api = c.js, c.html, c.src("analytics"), c.src("seo"), c.src("legal"), c.src("api")
    yield "MC1", "semblable estimate before the published figures (D1)", dict(js=_mut(js, "  const off = v.taux_acces_ens, L = v.rapport, B = v.rapport_bac;", "  const off = v.taux_acces_ens, L = v.rapport, B = v.rapport_bac;\n  if (v.semblable) return { v: pct1(v.semblable.taux), kind: \"estimation\", src: estimTag(\"x\", true) };"))
    yield "MC1", "national group alone shown again", dict(js=_mut(js, "  if (!isNum(off)) return null;\n", "  if (v.doublette) return { v: pct1(v.doublette.taux), kind: \"estimation\", src: estimTag(\"x\", true) };\n  if (!isNum(off)) return null;\n"))
    yield "MC1", "the report's route total skipped (D1)", dict(js=_mut(js, ': B && isNum(B.taux) && (isNum(B.n) ? B.n : B.confirmes || 0) >= DBL_SEUIL ? "rapport_bac" : "taux";', ': "taux";'))
    yield "MC1", "the official rate not said official (D1)", dict(js=_mut(js, """src: `<div class="estim">taux d'accès officiel ${esc(session)} de la formation, tous candidats""", """src: `<div class="estim">taux de la formation, tous candidats"""))
    yield "MC1", "the estimate large again", dict(js=_mut(js, 'P.kind === "estimation" ? carteTous(f, ctx, z) : P', "P"))
    yield "MC1", "the route's estimation said published", dict(js=_mut(js, '    return { k, v: pct1(r.acces), kind: "estimation", src: estimTag(', '    return { k, v: pct1(r.acces), kind: "publie", src: String('))
    yield "MC1", "an estimated route rate read as the report's", dict(js=_mut(js, '  const bac = b && b.source === "rapport" && !b.masque && isNum(b.taux)', '  const bac = b && isNum(b.taux)'))
    yield "MC1", "a failed load shown as loading", dict(js=_mut(js, "  if (ch === false) return { k, v: \"—\"", "  if (ch === 1) return { k, v: \"—\""))
    yield "MC1", "failed details read as no figure", dict(js=_mut(js, '  if (f.bacsKo) return { k, v: "—"', '  if (false) return { k, v: "—"'))
    yield "MC1", "not loaded = the route", dict(js=_mut(js, "  if (ch === undefined || ch === null) return { k, v: '<span class=\"muted\">…</span>', src: WAIT_SRC, wait: true };", "  if (ch === undefined || ch === null) return null;"))
    yield "MC1", "the official rate dropped", dict(js=_mut(js, "<span class=\"muted\">Taux d'accès officiel ${esc(session)} :</span> <strong>${pct(taux)}</strong>", "<span class=\"muted\">Taux d'accès officiel ${esc(session)}</span>"))
    yield "MC1", "two big figures", dict(js=_mut(js, "${esc(session)} :</span> <strong>${pct(taux)}</strong>", "${esc(session)} :</span> <strong class=\"cf-big\">${pct(taux)}</strong>"))
    yield "MC1", "bt line ignored", dict(js=_mut(js, '  if (pick === "ligne") return pub({ ...pv, session: ch.voies.session', '  if (false) return pub({ ...pv, session: ch.voies.session'))
    yield "MC1", "the reo estimate unlabelled", dict(js=_mut(js, ": estimTag(`accès estimé : ${pct1(b.acces_estime)}", ": String(`accès estimé : ${pct1(b.acces_estime)}"))
    yield "MC1", "a line label unescaped", dict(js=_mut(js, "`candidats « ${esc(rpRowLabel(pv, ctx.serie))} »`", "`candidats « ${rpRowLabel(pv, ctx.serie)} »`"))
    yield "MC2", "the position folded again", dict(js=_mut(js, 'const pos = ctx.reo ? "" : cartePosLine(f, ctx);', 'const pos = "";'))
    yield "MC2", "the position for a student outside terminale", dict(js=_mut(js, 'const pos = ctx.reo ? "" : cartePosLine(f, ctx);', 'const pos = cartePosLine(f, ctx);'))
    yield "MC2", "per-bac rates beside the figure", dict(js=_mut(js, '  return `<div class="crates cprofil${pos ? " cduo" : ""}">', '  return `${carteBacs(f)}<div class="crates cprofil${pos ? " cduo" : ""}">'))
    yield "MC2", "no « pas vos chances » under the two figures", dict(js=_mut(js, '<span class="cnc-nc">${CARTE_NOT_CHANCE}</span></p>` : nonSel', '</p>` : nonSel'))
    yield "MC3", "no chance caveat", dict(js=_mut(js, '  A.admission += " Des résultats passés, pas vos chances d\'admission.";', ""))
    yield "MC3", "the lowest weight", dict(js=_mut(js, "const top = Math.max(...champs.map((c) => c.poids))", "const top = Math.min(...champs.map((c) => c.poids))"))
    yield "MC3", "a field unescaped", dict(js=_mut(js, "`« <strong>${esc(c.champ)}</strong> »`", "`« <strong>${c.champ}</strong> »`"))
    yield "MC3", "an estimate unlabelled", dict(js=_mut(js, 'if (pr.kind !== "publie") return estimTag("", false, true);', 'if (pr.kind !== "publie") return "";'))
    yield "MC3", "the answer after the cards", dict(js=_mut(js, '${answer ? `<p class="tab-answer">${answer}</p>` : ""}${html}</div>`', '${html}${answer ? `<p class="tab-answer">${answer}</p>` : ""}</div>`'))
    yield "MC3", "the official rate dropped with a profile", dict(js=_mut(js, "recevoir une proposition, ${src}. Pour tous les candidats, ${off}.${places}`;", "recevoir une proposition, ${src}.${places}`;"))
    yield "MC4", "25 km again", dict(js=js.replace("const CARTE_KM_DEFAULT = 50;", "const CARTE_KM_DEFAULT = 25;", 1))
    yield "MC4", "overrides a shared link", dict(js=_mut(js, "if (!procheOu && (proche || (fresh && !share && !fromOldLink && !firstStore)) && !F.lieu && !F.autour)", "if (fresh && !F.lieu && !F.autour)"))
    yield "MC4", "silent default", dict(js=_mut(js, "data-toute-france>Chercher dans toute la France</button>", ">Chercher dans toute la France</button>"))
    yield "MC4", "map left on the académie (Codex)", dict(js=_mut(js, "carteUI.fit = false; if (carteUI.map) carteUI.map.fitBounds(CARTE_FRANCE, { animate: false }); save();", "carteUI.fit = true; save();"))
    yield "MC4", "the zone filter unsaid", dict(js=js.replace("data-clear-zones", "data-x-zones"))
    yield "MC4", "old link keeps the map's view", dict(js=_mut(js, 'F.auto = ""; carteUI.lieuAuto = ""; carteUI.fit = true; carteUI.pendingQ = null;', 'carteUI.pendingQ = null;'))
    yield "MC4", "restore over a pending fit", dict(js=_mut(js, "if (!carteUI.fit && carteUI.type === type", "if (carteUI.type === type"))
    yield "MC5", "a field without its sentence", dict(js=_mut(js, "`Ce que ça change : la part de boursiers parmi les admis s'affiche, pour information.", "`La part de boursiers parmi les admis s'affiche, pour information."))
    yield "MC5", "the average unfolded", dict(js=_mut(js, '<details class="pf-fold"${moy !== null ? " open" : ""}><summary>Préciser avec votre moyenne (facultatif)</summary>', "").replace("vous gardez", "vous gardez", 1).replace("Elles donnent les deux bornes de la fourchette.</details></span>`)}</details>", "Elles donnent les deux bornes de la fourchette.</details></span>`)}", 1))
    yield "MC5", "the long text in sight", dict(js=_mut(js, '`Ce que ça change : sans ville indiquée, la recherche part de votre académie à votre première visite, et ses formations viennent d\'abord. Elle sert aussi au repère « Accès très ouvert » des licences.${more("Pour une licence', '`Ce que ça change : sans ville indiquée, la recherche part de votre académie à votre première visite, et ses formations viennent d\'abord. Elle sert aussi au repère « Accès très ouvert » des licences. Pour une licence très demandée, le recteur fixe une part maximale de candidats. Votre académie compte donc beaucoup. ${more("Pour une licence'))
    yield "MC6", "a 404 as a bare line", dict(js=_mut(js, "  if (e && (e.status === 404 || e.status === 422) && NF_WHAT[a]) return viewIntrouvable(nfServer || NF_WHAT[a]);\n", ""))
    yield "MC6", "an unknown route draws the home", dict(js=_mut(js, "if (a) return viewIntrouvable();", "if (false) return viewIntrouvable();"))
    yield "MC6", "status lost", dict(js=_mut(js, "e.status = r.status;", ""))
    yield "MC6", "the server message unescaped", dict(py={"seo": _mut(seo, "<h1>Page introuvable</h1><p>{esc(what)}</p>", "<h1>Page introuvable</h1><p>{what}</p>")})
    yield "MC7", "the Host header's origin", dict(py={"seo": _mut(seo, '    m = re.match(r"^(https?://[^/?#]+)", canonical or "")\n    return f"{m.group(1) if m else \'\'}{OG_IMAGE}"', '    return f"https://attaquant.example{OG_IMAGE}"')})
    yield "MC7", "no fingerprint", dict(py={"seo": _mut(seo, '+ (f"?v={OG_V}" if OG_V else "")', "")})
    yield "MC7", "no twitter card", dict(py={"seo": _mut(seo, ",\n           '<meta name=\"twitter:card\" content=\"summary_large_image\">']", "]")})
    yield "MC8", "on the home", dict(js=_mut(js, 'const TRUST_PAGES = new Set(["f",', 'const TRUST_PAGES = new Set(["", "f",'))
    yield "MC8", "not hidden by default", dict(html=html.replace('class="trust" aria-label="D\'où viennent ces chiffres" hidden>', 'class="trust" aria-label="D\'où viennent ces chiffres">', 1))
    yield "MC8", "no « fait foi »", dict(js=_mut(js, "marqués « estimation ». La fiche Parcoursup de chaque formation fait foi.", "marqués « estimation »."))
    yield "MC8", "on an unknown page", dict(js=_mut(js, '  if (seq === routeSeq && $view.dataset.rendered === "introuvable") { setTrust(""); markTab(""); }\n', ""))
    yield "MC9", "words kept 400 days (SQLite)", dict(py={"analytics": _mut(an, 'kt = QUERY_RETENTION_DAYS * 86400 if op[0] == "w" else ttl', "kt = ttl")})
    yield "MC9", "words kept 400 days (Lua)", dict(py={"analytics": _mut(an, "    if op == 'w' then kt = %w end\n", "")})
    yield "MC9", "an expired row read (SQLite)", dict(py={"analytics": _mut(an, 'FROM h WHERE k = ? AND (exp IS NULL OR exp >= ?)", [k, time.time()]', 'FROM h WHERE k = ?", [k]')})
    yield "MC9", "words with the long op", dict(py={"analytics": _mut(an, '''ops.append(("w", k["q"], p["q"]''', '''ops.append(("o", k["q"], p["q"]''')})
    yield "MC9", "comparator in the address", dict(js=_mut(js, '  "/api/compare", "/api/projet/liste",', '  "/api/projet/liste",'), py={"api": _mut(api, '"/api/compare", "/api/projet/liste",', '"/api/projet/liste",')})
    yield "MC9", "one address per vœu", dict(js=_mut(js, "  const all = await api(`/api/projet/liste?ids=${ids.map(encodeURIComponent).join(\",\")}`).catch(() => null);", "  const all = { formations: await Promise.all(ids.map((c) => api(`/api/projet/${encodeURIComponent(c)}`).catch(() => null))) };"))
    yield "MC9", "old words read by the dashboard (Codex)", dict(py={"analytics": _mut(an, '+ ([K[d]["q"], K[d]["q0"]] if query_day_kept(d) else [])', '+ [K[d]["q"], K[d]["q0"]]').replace('        if not query_day_kept(d):\n            H[K[d]["q"]] = H[K[d]["q0"]] = {}\n', '')})
    yield "MC9", "old words never purged (SQLite, Codex)", dict(py={"analytics": _mut(an, "            self._forget_old_members(c)\n            self._purge_queries(c)\n", "            self._forget_old_members(c)\n")})
    yield "MC9", "old words never purged (Redis, Codex)", dict(py={"analytics": _mut(an, '            self._call("/pipeline", [["DEL", k] for k in old])', "            pass")})
    yield "MC9", "privacy page silent", dict(py={"legal": _mut(legal, "gardées {A.QUERY_RETENTION_DAYS} jours au plus", "gardées quelque temps")})


PR_FNS = ["isReo", "profileDkey", "ownHasBg", "pickDoublette", "estimateSemblable", "pickRapport", "RP_VOIE",
          "VOIE_WORD", "profileRate", "profileRateAn"]
MC13_PROFILES = [{"statut": "terminale", "serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab"},
                 {"statut": "terminale", "serie": "bg", "spe1": "HLP", "spe2": "LLCER", "mention": "ab"},
                 {"statut": "terminale", "serie": "bt", "mention": "ab"},
                 {"statut": "terminale", "serie": "bp", "mention": "ab"}]


@check("MC13 real (--real): the search card's big figure = L'essentiel's « Pour votre profil » (profileRate), every profile and source")
def mc13(c: Ctx):
    if not c.real or not c.db.exists():
        return True, "skipped (no --real)"
    import duckdb
    from fastapi.testclient import TestClient
    from suptracker import api as API
    from suptracker import carte as CA
    con = duckdb.connect(str(c.db), read_only=True)
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    # a fixed sample, every kind of source: own report with a bac général table, masked tables, similar formations, none
    codes = [r[0] for r in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND taux_acces_ens IS NOT NULL
                                          ORDER BY hash(cod_aff_form) LIMIT 160""", [latest]).fetchall()]
    # a formation without a 2025 rate must agree too (sprint 1 of January 2027: 50172 read « — » on its page, 65,5 % on its card)
    codes += [r[0] for r in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND taux_acces_ens IS NULL
                                           ORDER BY hash(cod_aff_form) LIMIT 25""", [latest]).fetchall()]
    codes += [x for x in ("50172", "2731", "9397", "2474", "30785", "18604", "23496", "29105", "31687") if x not in codes]
    lines, newer = CA.bac_lines(con), CA.suivants(con)      # the layer: the next campaign over the ministry's (owner, 2026-12-22)
    cl = TestClient(API.app)
    forms = {}
    for cod in codes:
        r = cl.get(f"/api/formation/{cod}")
        if r.status_code == 200:
            forms[cod] = r.json()
    cases = []
    for prof in MC13_PROFILES:
        sq = f"serie={prof['serie']}" + (f"&spe1={prof['spe1']}&spe2={prof['spe2']}" if prof["serie"] == "bg" else "")
        ks = list(forms)
        for i in range(0, len(ks), 40):
            r = cl.get(f"/api/carte/chiffres?codes={','.join(ks[i:i + 40])}&{sq}")
            if r.status_code != 200:
                return False, f"chiffres {r.status_code}"
            for cod, ch in r.json()["chiffres"].items():
                d = forms[cod]
                f = {"cod_aff_form": cod, "taux_acces_ens": d["record"]["taux_acces_ens"], "stats": True,
                     "taux_suivant": (newer.get(cod) or {}).get("taux"),      # the card's own source (carte.suivants), not the page's
                     "bacs": {**((lines.get(cod) or {}).get("bacs") or {}), **((newer.get(cod) or {}).get("bacs") or {})}}
                cases.append([prof, cod, f, ch])
    # CI, 2026-12-06: the formation answers once (not once per profile), read from a file: a 3 x 160-answer stdin made Node
    # abort with « free(): invalid next size » on a runner
    prog = defs(c.js, CARD_FNS + PR_FNS) + CARD_STUBS + """
const out = IN.cases.map(([prof, cod, f, ch]) => {
  const d = IN.forms[cod];
  const ctx = { ok: true, reo: false, serie: prof.serie, session: d.record.session, prof, chiffres: new Map([[f.cod_aff_form, ch]]), lec: {}, band: "ab", g: null };
  const P = carteProfil(f, ctx), pr = profileRate(d, prof);
  const want = !pr || pr.kind === "aucun" || pr.taux === null || pr.taux === undefined ? "—"
    : isNum(pr.propositions) ? ficheTxt(pr)                 // audit 11, PR 1: no or one proposal is written in words on both pages
    : pr.source === "voie" && (pr.taux === 0 || pr.zero) && Number.isFinite(pr.candidats) && pr.candidats > 0 ? "aucune proposition"
    : pr.taux === 0 ? "aucune proposition"                  // profileRateTile's words for any zero (sprint 1 of January 2027), never « 0 % » in big
    : pct1(pr.taux);
  const kind = !pr || want === "—" || (want === "aucune proposition" && !isNum(pr.propositions) && pr.source !== "officiel") ? null : pr.kind === "publie" ? "publie" : "estimation";
  return { cod: f.cod_aff_form, serie: prof.serie, spe: prof.spe1 || "", got: P && P.v, want, gk: P && P.kind || null, kind, ps: pr && pr.source || null };
});
process.stdout.write(JSON.stringify(out));"""
    res = node_file(prog, {"forms": forms, "cases": cases})
    # audit 8 third pass (D1): the card's « officiel » fallback is L'essentiel's published official rate (kind publie, source officiel)
    kind_of = lambda k: "publie" if k == "officiel" else k   # noqa: E731
    bad = [r for r in res if r["got"] != r["want"] or (r["kind"] and kind_of(r["gk"]) != r["kind"])
           or (r["gk"] == "officiel") != (r.get("ps") == "officiel" and r["kind"] is not None)]
    n = {k: sum(1 for r in res if r["serie"] == k) for k in ("bg", "bt", "bp")}
    srcs = {k: sum(1 for r in res if r["got"] == k) for k in ("—", "aucune proposition")}
    return len(res) > 400 and not bad, f"{len(res)} cards compared {n}, « — » {srcs['—']}, zero {srcs['aucune proposition']}; differ {len(bad)} {bad[:4]}"


@check("MC12 mutation test")
def mc12(c: Ctx):
    missed, n = [], 0
    for target, name, kw in mutants(c):
        n += 1
        m = Ctx(c.db, c.real, js=kw.get("js", c.js), py=kw.get("py"), html=kw.get("html", c.html))
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(m)
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None, browser: bool = False) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real, browser=browser)
    out = []
    with warehouse(c.db):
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


@contextlib.contextmanager
def warehouse(db: Path):
    """The app reads THIS warehouse while the checks run (CI, 2026-12-08: an earlier file of the same pytest worker left
    SUPTRACKER_DB on a synthetic warehouse and the cached connection on it, so every real /api/formation answered 404 and MC13
    compared 0 cards). The variable and the caches are put back after."""
    old = os.environ.get("SUPTRACKER_DB")
    os.environ["SUPTRACKER_DB"] = str(db)
    from suptracker import api
    from suptracker import carte as CA
    api._con.cache_clear()
    CA._COUCHE.clear()
    try:
        yield
    finally:
        api._con.cache_clear()
        CA._COUCHE.clear()
        if old is None:
            os.environ.pop("SUPTRACKER_DB", None)
        else:
            os.environ["SUPTRACKER_DB"] = old


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None, a.browser)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
