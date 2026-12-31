"""Red team of PR T8 (owner, 2026-12-02 decision 5 and 2026-12-03): concrete landmarks before the map opens.

    python scripts/redteam_reperes.py [--db PATH] [--real] [--checks RC1,RC2] [--browser]

  RC1 the job page's « Salaire » tile, drawn by Node: private AND public (owner, 2026-12-03: « les deux »), each with its own year;
      the figures = the min and max of the professions' PUBLISHED means, re-derived here from the professions (never an average,
      never a figure the card does not have); one sector only = one line; no figure = « — » and the reason in words (à son compte,
      pas de salaire publié); no salary block = no tile; never « vous gagnerez »; the tile opens « Combien on gagne ». --real: every
      15th job of the warehouse
  RC2 the countdown (`calNext`, `calLine`) against an oracle written another way (the next step = the first step no later step has
      started) on hand cases and 4,000 random calendars: a step started or passed puts every earlier one behind; an unverified next
      step gets NO count, only « à vérifier sur parcoursup.gouv.fr »; « aujourd'hui », « demain », « dans N jours »; nothing when no
      date is verified (outside the calendar page); « terminée » after the last step
  RC3 where it shows: home (under the hero), Mes vœux (terminale and outside terminale, empty list included), the calendar page's
      heading and the kit, all through `calLine`; one request, `/api/calendrier` (no parameter, memoised `calLoad`); a slot is
      filled only while its page is still shown; nothing about the student is sent
  RC4 the kit by period: four sessions in the calendar's order, each 45 minutes and 5 in option (minutes summed), three actions and a check list for
      the students' sheet, own words (vouvoiement, no figure, chance always denied, sentences <= 30 words, no official rule
      rewritten); `kitPhase` against an interval oracle on 2,000 random calendars (an unverified date = no period, the first
      session shown and said); the teacher can pick any session
  RC5 mutation test: every seeded bug in RC1-RC4 is caught by the check it targets
  RC6 (--browser): a job with both sectors shows both lines; the home and Mes vœux show the countdown; the kit's four buttons
      switch the session and keep the focus; 0 JS errors, no horizontal scroll (Pixel 5, light and dark)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
CHANCE = re.compile(r"(?i)\bchances?\b")
TU = re.compile(r"(?i)\b(?:tu|ton|ta|tes|toi)\b")
KEYS = ["carte", "voeux", "fin_voeux", "confirmation", "admission", "classement", "complementaire", "fin_principale", "fin_complementaire"]


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False, browser: bool = False):
        self.db, self.real, self.browser = db, real, browser
        self.js = (STATIC / "app.js").read_text()
        self.css = (STATIC / "style.css").read_text()


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def node(prog: str, data=None):
    r = nodefile.run(["node", "-e", prog], input=json.dumps(data) if data is not None else None,
                     capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def defs(js: str, names) -> str:
    return "\n".join(top(js, n) for n in names)


READ_STDIN = "const IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"


# ------------------------------------------------------------------------------------------------------ RC1 salary tile
def prof(pcs, prive=None, public=None, eqtp=100, jeunes=None):
    p = {"pcs": pcs, "libelle": f"Profession {pcs}", "familles": ["X"]}
    if prive is not None:
        p["prive"] = {"annee": 2025, "moyenne": prive, "moins_30": prive * 0.8, "eqtp": eqtp}
    if public is not None:
        p["public"] = {"annee": 2024, "moyenne": public, "moins_30": jeunes, "eqtp": None}
    return p


def sous_30(profs, s):
    """The under-30 means of one sector, lowest and highest; none when a single one of several professions has it (31 December 2026)."""
    v = [p[s].get("moins_30") for p in profs if p.get(s)]
    u = [x for x in v if x is not None]
    return [min(u), max(u)] if u and not (len(u) == 1 and len(v) > 1) else None


def block(profs, status="ok", moins_sur=False):
    """A salary block the way salaires_metier.for_codes builds it (its range = min-max of the professions' means)."""
    def span(s):
        v = [p[s]["moyenne"] for p in profs if p.get(s)]
        return [min(v), max(v)] if v else None
    return {"status": status, "moins_sur": moins_sur, "professions": profs, "a_son_compte": [], "sans_chiffre": [],
            "fourchette": {"prive": span("prive"), "public": span("public")},
            "fourchette_moins_30": sous_30(profs, "prive"), "fourchette_moins_30_public": sous_30(profs, "public"),
            "annees": {"prive": 2025 if any(p.get("prive") for p in profs) else None, "public": 2024 if any(p.get("public") for p in profs) else None}}


TILE_PROG = r"""
const tile = (tab, label, value, note) => `<button type="button" class="sum-tile" data-goto="${tab}"><span class="sum-label">${label}</span><span class="sum-value">${value}</span><span class="sum-note">${note}</span></button>`;
process.stdout.write(JSON.stringify(IN.map((x) => metierSalaireTile({ salaires: x }, tile))));
"""


def euros(x: float) -> int:
    return math.floor(x + 0.5)                                         # toLocaleString rounds half away from zero (x > 0)


def nums(txt: str) -> list[int]:
    return [int(re.sub(r"\D", "", m)) for m in re.findall(r"\d[\d\s  ]*\d|\d", txt)]


def solde(ensemble, annee, *cats):
    return {"status": "solde", "ensemble": ensemble, "annee": annee, "categories": [{"nom": n, "voie": v, "moyenne": m} for n, v, m in cats]}


def tile_cases():
    return [
        ("both", block([prof("A", 2100.4, 2500.5), prof("B", 2900.5, None), prof("C", None, 3100.2)])),
        ("under-30s in both sectors", block([prof("A", 2100.4, 2500.5, jeunes=2001.4), prof("B", 2900.5, 2600.0, jeunes=2100.6)])),
        ("one profession's public under-30s among two", block([prof("A", None, 3008.2, jeunes=2343.2), prof("B", None, 2997.0)])),
        ("a public profession and its under-30s", block([prof("A", None, 3672.2, jeunes=3027.9)])),
        ("private only", block([prof("A", 1800.0), prof("B", 2400.49)])),
        ("public only", block([prof("A", None, 1846.9), prof("B", None, 4317.3)])),
        ("one profession", block([prof("A", 2000.0, 2000.0)])),
        ("name link", block([prof("A", 2000.0)], moins_sur=True)),
        ("à son compte", {"status": "a_son_compte", "professions": [], "a_son_compte": [{"pcs": "211A"}]}),
        ("sans salaire", {"status": "sans_salaire", "professions": [], "a_son_compte": [], "sans_chiffre": [{"pcs": "342E"}]}),
        ("sans famille", {"status": "sans_famille", "professions": []}),
        # sprint 12: every profession reached is another job (a greffier's « Avocats », a gendarme's three): no figure, the reason said
        ("autres professions", {**block([prof("A", 2600.0), prof("B", 2800.0)], status="autre_profession"), "fourchette": {"prive": None, "public": None}, "fourchette_moins_30": None, "fourchette_moins_30_public": None}),
        ("autre profession", {**block([prof("A", 5165.0, None, 1642.0)] , status="autre_profession"), "fourchette": {"prive": None, "public": None}, "fourchette_moins_30": None, "fourchette_moins_30_public": None}),
        # 31 December 2026: one private figure among several professions: the closest profession's sector first, its own mean, the other sector's after
        ("public first", {**block([prof("A", 1845.0, 1565.0, jeunes=1551.0), prof("B", None, 3146.0, jeunes=2508.4)]), "ouverture": [{"secteur": "public", "pcs": ["B"]}, {"secteur": "prive", "pcs": ["A"]}]}),
        ("public range first", {**block([prof("A", 2504.0, 2558.0), prof("B", None, 2392.0), prof("C", None, 3437.0)]), "ouverture": [{"secteur": "public", "pcs": ["B", "C"]}, {"secteur": "prive", "pcs": ["A"]}]}),
        ("private first", {**block([prof("A", 3701.0), prof("B", None, 2299.0)]), "ouverture": [{"secteur": "prive", "pcs": ["A"]}, {"secteur": "public", "pcs": ["B"]}]}),
        # 31 December 2026: the ministries' figures (red team SM18, SM19 of redteam_salaires_metier hold them): one category, two of them, none, an income per year
        ("one category", solde("armees", 2023, ("Officiers", None, 4943))),
        ("two categories", solde("armees", 2023, ("Militaires du rang", "Matelot (militaire du rang)", 2195), ("Sous-officiers", "Officier marinier (sous-officier)", 2744))),
        ("gendarmes", solde("gendarmerie", 2022, ("Sous-officiers", None, 2788))),
        ("no rank", {"status": "sans_grade"}),
        ("legal income", {"status": "revenu", "annee": 2024, "mediane_k": 132, "moyenne_k": 190, "quartiles_k": [63, 221], "reponses": None}),
        ("fragile legal income", {"status": "revenu", "annee": 2024, "mediane_k": 294, "moyenne_k": None, "quartiles_k": [64, 479], "reponses": "Chiffre fragile : 65 études."}),
        ("none", None),
    ]


def read_tiles(c: Ctx, cases) -> list[str]:
    prog = READ_STDIN + defs(c.js, ("fmt", "esc", "salEur", "salNom", "salOuvert", "salCouvre", "salDeux", "salMille", "metierSalaireTile")) + TILE_PROG
    return node(prog, [b for _n, b in cases])


def tile_problems(name, b, h) -> list:
    bad = []
    txt = re.sub(r"<[^>]+>", " ", h or "")
    if b is None:
        return [] if not h else [(name, "a tile without a salary block")]
    if 'data-goto="salaires"' not in h or ">Salaire<" not in h:
        return [(name, "not a « Salaire » tile opening « Combien on gagne »", h[:120])]
    if re.search(r"(?i)vous gagnerez|moyenne des moyennes|en moyenne pour ce métier", txt):
        bad.append((name, "a promise or an average", txt))
    if b["status"] in ("solde", "revenu"):                                              # a ministry's figure: nothing of Insee, nothing mixed, the year and what it is said
        got = nums(re.search(r'<span class="sum-value">(.*?)</span><span class="sum-note">', h).group(1))
        want = [x for k in b["categories"] for x in (b["annee"], k["moyenne"])] if b["status"] == "solde" else [b["mediane_k"] * 1000]
        dits = ["net par mois en moyenne, primes comprises", "ministère des Armées", *(k["nom"] for k in b["categories"])] \
            if b["status"] == "solde" else ["À son compte", "par an", f"revenu médian estimé ({b['annee']})", "Ce n'est pas un salaire."]
        if b.get("ensemble") == "gendarmerie":
            dits.append("gendarmerie")
        if (b.get("reponses") or "").startswith("Chiffre fragile"):
            dits.append("Chiffre fragile.")
        if got != want or "Insee" in txt:
            bad.append((name, "figures != the ministry's, one line each", got, want))
        return bad + [(name, "not said", x) for x in dits if x not in txt]
    if b["status"] != "ok":
        if not re.search(r'<span class="sum-value">—</span>', h):
            bad.append((name, "a figure without a published salary", txt))
        want = {"a_son_compte": "à son compte", "sans_grade": "la solde dépend du grade",
                "autre_profession": "celui d'un autre métier" if len(b.get("professions") or []) == 1 else "ceux d'autres métiers"}.get(b["status"], "pas de salaire publié")
        if want not in txt:
            bad.append((name, "the reason not said", want, txt))
        return bad
    profs = b["professions"]
    got = nums(re.search(r'<span class="sum-value">(.*?)</span><span class="sum-note">', h).group(1))
    want = []
    dits = {o["secteur"]: o["pcs"] for o in b.get("ouverture") or []}                 # the tab's figures and its order (SM12 holds which)
    for s, label, year in sorted((("prive", "Privé", 2025), ("public", "Fonction publique", 2024)), key=lambda x: list(dits).index(x[0]) if dits else 0):
        v = [p[s]["moyenne"] for p in profs if p.get(s) and p[s].get("moyenne") is not None and (not dits or p["pcs"] in dits[s])]
        if not v:
            if label in txt:
                bad.append((name, "a line for a sector with no figure", label))
            continue
        lo, hi = euros(min(v)), euros(max(v))
        want += [year] + ([lo] if lo == hi else [lo, hi])
        if f"{label} {year}" not in txt:
            bad.append((name, "the sector or its own year missing", label, year))
        # audit 8 seventh pass, then 31 December 2026 for the civil service: the PUBLISHED under-30 means, a line under their own sector, never computed
        siens = [p for p in profs if p.get(s) and p["pcs"] in dits[s]] if dits.get(s) and len(dits[s]) == 1 else profs
        sans = b.get("moins_30_absent") or s in (b.get("moins_30_retire") or {})         # the job's own profession has none: no other's
        if u := None if sans else sous_30(siens, s):
            ulo, uhi = euros(u[0]), euros(u[1])
            want += [30, year] + ([ulo] if ulo == uhi else [ulo, uhi])
            if f"{label}, moins de 30 ans {year}" not in txt:
                bad.append((name, "the under-30 line or its year missing", label))
        elif f"{label}, moins de 30 ans" in txt:
            bad.append((name, "an under-30 line without a published under-30 mean of its own", label))
    if got != want:
        bad.append((name, "figures != min / max of the published means", got, want))
    if "Insee" not in txt or "net par mois" not in txt or "temps plein" not in txt:
        bad.append((name, "what the figure is (net, monthly, full time, Insee) not said", txt))
    if b.get("moins_sur") != ("moins sûr" in txt):
        bad.append((name, "the name link's warning", b.get("moins_sur")))
    return bad


@check("RC1 the « Salaire » tile: private and public, each its year, min-max of the published means, reasons in words")
def rc1(c: Ctx):
    cases = tile_cases()
    bad = [p for (n, b), h in zip(cases, read_tiles(c, cases)) for p in tile_problems(n, b, h)]
    vm = top(c.js, "viewMetier")
    if "${metierSalaireTile(d, tile)}" not in vm or vm.index("${metierSalaireTile(d, tile)}") > vm.index("</div></section>`;"):
        bad.append("the tile is not in L'essentiel")
    if '["salaires", "Combien on gagne", metierSalairesCard(d.salaires, d.salaire_debutant) + metierDebutantCard(d)]' not in vm:
        bad.append("the tab the tile opens is gone")
    n = len(cases)
    if c.real and c.db.exists():
        from suptracker import metiers as MT
        con = duckdb.connect(str(c.db), read_only=True)
        try:
            ids = [m for (m,) in con.execute("SELECT met_id FROM core.onisep_metier ORDER BY met_id").fetchall()][::15]
            real = [(mid, (MT.detail(con, mid) or {}).get("salaires")) for mid in ids]
        finally:
            con.close()
        both = sum(1 for _m, b in real if b and b.get("status") == "ok" and all((b.get("fourchette") or {}).get(s) for s in ("prive", "public")))
        bad += [p for (mid, b), h in zip(real, read_tiles(c, real)) for p in tile_problems(mid, b, h)]
        n += len(real)
        if not both:
            bad.append("no real job with both sectors: the case is not exercised")
    return not bad, f"{n} tiles; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ RC2 countdown
def state(e, today):
    if not e["verifie"]:
        return "inconnu"
    if (e["fin"] or e["debut"]) < today:
        return "passe"
    return "en_cours" if e["debut"] <= today else "a_venir"


def oracle(ev, today):
    """The next step = the first step that no LATER step has overtaken (started or passed); written apart from calNext."""
    started = [state(e, today) in ("passe", "en_cours") for e in ev]
    if not any(e["verifie"] for e in ev):
        return {"status": "illisible", "next": None, "jours": None}
    cand = [i for i in range(len(ev)) if not started[i] and not any(started[i + 1:])]
    if not cand:
        return {"status": "fini" if not any(state(e, today) == "en_cours" for e in ev) or state(ev[-1], today) == "passe" else "en_cours",
                "next": None, "jours": None}
    e = ev[cand[0]]
    if not e["verifie"]:
        return {"status": "a_verifier", "next": e["key"], "jours": None}
    j = (dt.date.fromisoformat(e["debut"]) - dt.date.fromisoformat(today)).days
    return {"status": "compte", "next": e["key"], "jours": j}


def calendar(days: list[tuple[int, int | None]], verified: list[bool], start=dt.date(2026, 12, 17)):
    ev = []
    for k, (d0, d1), v in zip(KEYS, days, verified):
        a = start + dt.timedelta(days=d0)
        ev.append({"key": k, "etape": 1, "libelle": f"Étape {k}", "verifie": v, "debut": a.isoformat(),
                   "fin": (start + dt.timedelta(days=d1)).isoformat() if d1 is not None else None})
    return {"campagne": 2027, "evenements": ev}


OFFICIAL = [(0, None), (32, 84), (84, None), (105, None), (166, None), (169, 172), (175, None), (205, None), (266, None)]


def hand_cases():
    allv = [True] * 9
    unv = lambda i: [j != i for j in range(9)]                          # noqa: E731
    C = calendar
    return [
        ("before everything", C(OFFICIAL, allv), "2026-12-03", "compte", "carte", 14),
        ("the day before", C(OFFICIAL, allv), "2026-12-16", "compte", "carte", 1),
        ("the day itself", C(OFFICIAL, allv), "2027-01-18", "compte", "fin_voeux", 52),
        ("during the vœux", C(OFFICIAL, allv), "2027-02-01", "compte", "fin_voeux", 38),
        ("last day of the vœux", C(OFFICIAL, allv), "2027-03-11", "compte", "confirmation", 21),
        ("next unverified: no count", C(OFFICIAL, unv(3)), "2027-03-20", "a_verifier", "confirmation", None),
        ("an earlier unverified step is behind", C(OFFICIAL, unv(0)), "2027-02-01", "compte", "fin_voeux", 38),
        ("the first step unverified", C(OFFICIAL, unv(0)), "2026-12-03", "a_verifier", "carte", None),
        ("after the campaign", C(OFFICIAL, allv), "2027-10-01", "fini", None, None),
        ("nothing verified", C(OFFICIAL, [False] * 9), "2027-02-01", "illisible", None, None),
        ("today = the next step", C(OFFICIAL, allv), "2026-12-17", "compte", "voeux", 32),
    ]


CAL_PROG = r"""
const out = IN.map(([d, today]) => { const c = calNext(d, today); return { status: c.status, next: c.next ? c.next.key : null,
  jours: c.jours === undefined ? null : c.jours, line: calLine(d, today), page: calLine(d, today, false) }; });
process.stdout.write(JSON.stringify(out));
"""
CAL_DEFS = ("fmt", "esc", "fr1er", "frDate", "daysBetween", "calState", "calNext", "calJours", "calLine")


@check("RC2 the countdown = an oracle written apart; an unverified next step has no count; words for 0, 1, N days")
def rc2(c: Ctx):
    rnd = random.Random(20261203)
    cases = [(d, t) for _n, d, t, *_ in hand_cases()]
    for _ in range(4000):
        cuts = sorted(rnd.sample(range(0, 300), 9))
        days = [(x, x + rnd.choice([0, 3, 40]) if rnd.random() < 0.3 else None) for x in cuts]
        ver = [rnd.random() > 0.15 for _ in range(9)]
        today = (dt.date(2026, 12, 1) + dt.timedelta(days=rnd.randrange(0, 330))).isoformat()
        cases.append((calendar(days, ver), today))
    out = node(READ_STDIN + defs(c.js, CAL_DEFS) + CAL_PROG, cases)
    bad = []
    for i, ((d, today), o) in enumerate(zip(cases, out)):
        w = oracle(d["evenements"], today)
        if (o["status"], o["next"], o["jours"]) != (w["status"], w["next"], w["jours"]):
            bad.append(("oracle", today, (o["status"], o["next"], o["jours"]), w))
            continue
        line = re.sub(r"<[^>]+>", "", o["line"])
        if w["status"] == "compte":
            j = w["jours"]
            words = "aujourd'hui" if j == 0 else "demain" if j == 1 else f"dans {j} jours"
            if f"Prochaine étape {words} :" not in line.replace(" ", " ").replace(" ", " "):
                bad.append(("count words", today, j, line))
        if w["status"] == "a_verifier" and (re.search(r"\bdans \d|demain|aujourd'hui", line) or "à vérifier sur parcoursup.gouv.fr" not in line):
            bad.append(("an unverified step counted or not said", today, line))
        if w["status"] == "illisible" and (o["line"] or "n'ont pas pu être lues" not in o["page"]):
            bad.append(("nothing verified: a line outside the calendar, or nothing said on it", o["line"], o["page"]))
        if w["status"] == "fini" and "terminée" not in line:
            bad.append(("the end not said", today, line))
        if o["line"] and 'href="#/calendrier"' not in o["line"] or 'href="#/calendrier"' in o["page"]:
            bad.append(("the calendar link (outside the calendar page only)", o["line"], o["page"]))
        if i < len(hand_cases()):
            n, _d, _t, st, nx, j = hand_cases()[i]
            if (o["status"], o["next"], o["jours"]) != (st, nx, j):
                bad.append(("hand case", n, (o["status"], o["next"], o["jours"]), (st, nx, j)))
    return not bad, f"{len(cases)} calendars ({len(hand_cases())} by hand); problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ RC3 placement
@check("RC3 home, Mes vœux (both situations), calendar page and kit read ONE countdown from /api/calendrier, nothing sent")
def rc3(c: Ctx):
    bad = []
    slot = '<p class="cal-next small no-print" data-cal-next hidden></p>'
    home, vx, reo = top(c.js, "viewHome"), top(c.js, "viewVoeux"), top(c.js, "viewVoeuxReo")
    if '<p class="cal-next small home-cal" data-cal-next hidden></p>' not in home or 'calFill("home")' not in home \
            or home.index("data-cal-next") < home.index("${homeCta()}"):
        bad.append("home: no slot under the hero, or not filled")
    # an empty list: the slot under the explanation; a list: the line opens « Avant de confirmer » (PC7: the list itself starts
    # within 2.5 phone screens, so never in the heading)
    for name, body in (("viewVoeux", vx), ("viewVoeuxReo", reo)):
        empty = body[body.index("Votre liste est vide."):]
        if body.count(slot) != 1 or slot not in empty[:400] or body.count('calFill("voeux:0")') != 1:
            bad.append((name, "no slot for an empty list, or not filled"))
        head = body[body.index("<h1"):body.index("</div>", body.index("<h1"))]
        if "data-cal-next" in head:
            bad.append((name, "the countdown in the heading pushes the list down"))
        if "loadVerifier(" not in body:
            bad.append((name, "no « Avant de confirmer » for a list"))
    ver, lv = top(c.js, "verifierCard"), top(c.js, "loadVerifier")
    if "calLine(cal, today)" not in ver or 'data-cal-next>${next}' not in ver \
            or ver.index("calLine(cal, today)") > ver.index("<h2>Avant de confirmer sur Parcoursup</h2>") + 10_000 \
            or ver.index("data-cal-next") > ver.index('<ul class="vf-list">'):
        bad.append("« Avant de confirmer » does not open on the countdown")
    if "calLoad()" not in lv:
        bad.append("« Avant de confirmer » reads its own calendar request")
    cal = top(c.js, "viewCalendrier")
    if "calLine(d, today, false)" not in cal or "daysBetween(" in cal:
        bad.append("the calendar page counts on its own")
    kit = top(c.js, "viewKit")
    if "calLoad()" not in kit or "calLine(cal, today)" not in kit:
        bad.append("the kit does not read the same countdown")
    fill, load = top(c.js, "calFill"), top(c.js, "calLoad")
    if "if ($view.dataset.rendered !== marker) return;" not in fill:
        bad.append("a slot filled after the student left the page")
    if 'api("/api/calendrier")' not in load or "calP = calP ||" not in load or "calP = null" not in load:
        bad.append("not one memoised parameter-less request (retried after a failure)")
    calls = re.findall(r'api\("/api/calendrier[^"]*"\)', c.js)
    if any(x != 'api("/api/calendrier")' for x in calls):
        bad.append(("a parameter sent with the calendar", calls))
    for fn in ("calNext", "calLine", "calFill"):
        if re.search(r"store\.get|lsStore|profile|voeux\.get", top(c.js, fn)):
            bad.append((fn, "reads the student's data"))
    return not bad, f"{len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ RC4 kit
def kit_oracle(ev, today):
    v = {e["key"]: e for e in ev if e["verifie"]}
    if "voeux" not in v:
        return None
    bounds = [("decouvrir", None, v["voeux"]["debut"])]
    end_v = v["fin_voeux"]["debut"] if "fin_voeux" in v else v["voeux"]["fin"]
    if today < v["voeux"]["debut"]:
        return "decouvrir"
    if end_v is None:
        return None
    if today <= end_v:
        return "voeux"
    if "confirmation" not in v:
        return None
    del bounds
    return "confirmer" if today <= v["confirmation"]["debut"] else "reponses"


KIT_PROG = r"""
const phases = IN.map(([d, t]) => kitPhase(d, t));
process.stdout.write(JSON.stringify({ sessions: KIT_SESSIONS, order: KIT_ORDER, phases, steps: KIT_STEPS, check: KIT_CHECK }));
"""
# official rules the kit must never write in its own words (the after-June page and the calendar QUOTE them)
RULE_WORDS = re.compile(r"(?i)perd(?:re)? (?:la|sa) proposition|n'est pas examiné|délai de \d|\bsous \d+ jours|automatiquement")


@check("RC4 the kit: four sessions of 45 minutes and 5 in option, three actions and a check list each, own words; the period = an interval oracle")
def rc4(c: Ctx):
    rnd = random.Random(1203)
    cals = [(calendar(OFFICIAL, [True] * 9), t) for t in ("2026-12-03", "2027-01-17", "2027-01-18", "2027-03-11", "2027-03-12",
                                                          "2027-04-01", "2027-04-02", "2027-09-30")]
    cals.append((calendar(OFFICIAL, [j != 1 for j in range(9)]), "2027-02-01"))
    cals.append((calendar(OFFICIAL, [j != 3 for j in range(9)]), "2027-03-20"))
    cals.append((None, "2027-02-01"))
    for _ in range(2000):
        cuts = sorted(rnd.sample(range(0, 300), 9))
        days = [(x, x + rnd.choice([3, 40]) if i == 1 or rnd.random() < 0.2 else None) for i, x in enumerate(cuts)]
        cals.append((calendar(days, [rnd.random() > 0.2 for _ in range(9)]), (dt.date(2026, 12, 1) + dt.timedelta(days=rnd.randrange(330))).isoformat()))
    o = node(READ_STDIN + defs(c.js, ("KIT_SESSIONS", "KIT_ORDER", "kitPhase", "KIT_STEPS", "KIT_CHECK")) + KIT_PROG, cals)
    bad = []
    want_fixed = ["decouvrir", "decouvrir", "voeux", "voeux", "confirmer", "confirmer", "reponses", "reponses", None, None, None]
    if o["phases"][:len(want_fixed)] != want_fixed:
        bad.append(("fixed dates", o["phases"][:len(want_fixed)], want_fixed))
    for (d, t), got in list(zip(cals, o["phases"]))[len(want_fixed):]:
        w = kit_oracle(d["evenements"], t)
        if got != w:
            bad.append(("period", t, got, w))
            break
    S = o["sessions"]
    if o["order"] != ["decouvrir", "voeux", "confirmer", "reponses"] or sorted(S) != sorted(o["order"]):
        bad.append(("the four sessions, in the calendar's order", o["order"]))
    if o["steps"] != S["decouvrir"]["steps"]:
        bad.append("PR 17's session (KIT_STEPS) is not the first one")
    for k, s in S.items():
        # audit 11, PR 6: a class period is 55 minutes at best: 45 firm, and one step of 5 in option (red team TX4)
        mins = sum(int(re.match(r"(\d+) min$", st[0]).group(1)) for st in s["steps"] if st[0] != "5 min en option")
        if mins != 45:
            bad.append((k, "not 45 minutes", mins))
        if len(s["actions"]) != 3 or len(s["check"]) < 3 or not s["titre"] or not s["quand"]:
            bad.append((k, "not three actions and a check list"))
        words = [x for st in s["steps"] for x in st[1:]] + s["actions"] + s["check"] + [s["titre"], s["quand"]]
        txt = " . ".join(words)
        if re.search(r"\b\d+\b", txt.replace("1er juin", "")):
            bad.append((k, "a figure", re.findall(r"\b\d+\b", txt)[:3]))
        if TU.search(txt):
            bad.append((k, "tutoiement", TU.search(txt).group(0)))
        for m in CHANCE.finditer(txt):
            if not re.search(r"jamais|pas des|n'est jamais", txt[max(0, m.start() - 40): m.end()]):
                bad.append((k, "a chance not denied", txt[max(0, m.start() - 40): m.end()]))
        long = [x for w in words for x in re.split(r"(?<=[.!?])\s+", w) if len(x.split()) > 30]
        if long:
            bad.append((k, "a sentence over 30 words", long[0][:60]))
        if RULE_WORDS.search(txt):
            bad.append((k, "an official rule written in our words", RULE_WORDS.search(txt).group(0)))
    kit = top(c.js, "viewKit")
    if "data-kit=" not in kit or "aria-pressed" not in kit or "viewKit(b.dataset.kit)" not in kit or ".focus()" not in kit:
        bad.append("the teacher cannot pick a session, or the focus is lost")
    if "n'ont pas pu être lues : choisissez la séance" not in kit:
        bad.append("an unread calendar is not said")
    if "S.actions.map" not in kit or "<h3>Trois choses à faire</h3>" not in kit or 'qrSvg(site, "QR code de l\'adresse de SupCompass")' not in kit:
        bad.append("the students' sheet lacks the QR code or the three actions")
    return not bad, f"{len(cals)} calendars, {len(S)} sessions; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ RC5 mutants
def mutants():
    return [
        ("tile: average of the two bounds", "js", "const span = (r) => (r[0] === r[1] ? salEur(r[0]) : `${fmt(r[0])} à ${salEur(r[1])}`);\n  const line = (k, label, r = fr[k])",
         "const span = (r) => salEur((r[0] + r[1]) / 2);\n  const line = (k, label, r = fr[k])", "RC1"),
        ("tile: private only", "js", ', { s: "public", j: x.fourchette_moins_30_public }]', "]", "RC1"),
        ("tile: the private figure first again", "js", "(ouv.length ? ouv : [", "(false ? ouv : [", "RC1"),
        ("tile: under-30 lines dropped", "js", '+ jeunes(o.s, o.j)).join("")', ').join("")', "RC1"),
        ("tile: the civil service's under-30s dropped", "js", '{ s: "public", j: x.fourchette_moins_30_public }', '{ s: "public" }', "RC1"),
        ("tile: under-30 line on all-ages means", "js", "(o.s, o.j)).join", "(o.s, o.j && fr[o.s])).join", "RC1"),
        ("tile: one year for both", "js", '${label}${an[k] ? ` ${esc(an[k])}` : ""}', '${label}${an.prive ? ` ${esc(an.prive)}` : ""}', "RC1"),
        ("tile: no reason for a self-employed job", "js", '"surtout exercé à son compte : pas de salaire publié"', '"—"', "RC1"),
        ("tile: two military categories, the first alone", "js", "${x.categories.map((c) => `<span class=\"sal-tl\">", "${x.categories.slice(0, 1).map((c) => `<span class=\"sal-tl\">", "RC1"),
        ("tile: a yearly income given per month", "js", "${salMille(x.mediane_k)} par an</span>", "${salMille(x.mediane_k)} par mois</span>", "RC1"),
        ("tile: left out of L'essentiel", "js", "      ${metierSalaireTile(d, tile)}\n", "", "RC1"),
        ("countdown: an unverified step counted", "js", 'return { status: e.verifie ? "compte" : "a_verifier", now, next: e, jours: e.verifie ? daysBetween(today, e.debut) : null };',
         'return { status: "compte", now, next: e, jours: daysBetween(today, e.debut) };', "RC2"),
        ("countdown: started steps not pushed behind", "js", 'if (st === "passe" || st === "en_cours") last = i;', 'if (st === "passe") last = i;', "RC2"),
        ("countdown: « demain » lost", "js", '(n === 0 ? "aujourd\'hui" : n === 1 ? "demain" : `dans ${fmt(n)} jours`)', '(`dans ${fmt(n)} jours`)', "RC2"),
        ("countdown: link on the calendar page itself", "js", "const all = link ? ' <a href=\"#/calendrier\">Tout le calendrier</a>' : \"\";",
         "const all = ' <a href=\"#/calendrier\">Tout le calendrier</a>';", "RC2"),
        ("slot filled after leaving", "js", "  if ($view.dataset.rendered !== marker) return;\n  const line = calLine(d, localIso());", "  const line = calLine(d, localIso());", "RC3"),
        ("home without the countdown", "js", '  calFill("home");', "", "RC3"),
        ("countdown back in the Mes vœux heading", "js", '<h1 data-title="Mes vœux">Mes vœux ${tip("voeux")}</h1>\n    <p class="small no-print">Lue pour votre profil',
         '<h1 data-title="Mes vœux">Mes vœux ${tip("voeux")}</h1>\n    <p class="cal-next small no-print" data-cal-next hidden></p><p class="small no-print">Lue pour votre profil', "RC3"),
        ("« Avant de confirmer » without the countdown", "js", '    ${next ? `<p class="cal-next small no-print" data-cal-next>${next}</p>` : ""}\n', "", "RC3"),
        ("calendar page counts on its own", "js", 'const head = calLine(d, today, false)', 'const head = daysBetween(today, today) + calLine(d, today, false)', "RC3"),
        ("kit: a session of 60 minutes", "js", '["5 min", "Commencer ses projets motivés"', '["20 min", "Commencer ses projets motivés"', "RC4"),
        ("kit: an official rule rewritten", "js", "Les délais pour répondre sont affichés sur Parcoursup : il les note aussi.",
         "Un délai de réponse manqué fait perdre la proposition.", "RC4"),
        ("kit: the confirmation period lost", "js", 'return today <= c.debut ? "confirmer" : "reponses";', 'return "reponses";', "RC4"),
        ("kit: an unread date guessed", "js", "  if (!v) return null;\n  if (today < v.debut)", "  if (!v) return \"decouvrir\";\n  if (today < v.debut)", "RC4"),
        ("kit: two actions only", "js", '"Noter les portes ouvertes de ma liste"],\n', '],\n', "RC4"),
    ]


@check("RC5 mutation test: every seeded bug in RC1-RC4 is caught by the check it targets")
def rc5(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, unused = [], []
    real = c.real
    c.real = False                                                   # the mutants run on the crafted cases
    try:
        for name, where, old, new, target in mutants():
            src = getattr(c, where)
            if src.count(old) != 1:
                unused.append(name)
                continue
            setattr(c, where, src.replace(old, new, 1))
            try:
                ok, _ = by[target](c)
            except Exception:  # noqa: BLE001 - a crash is a catch
                ok = False
            finally:
                setattr(c, where, src)
            if ok:
                missed.append(name)
    finally:
        c.real = real
    n = len(mutants())
    return not missed and not unused, f"{n - len(missed) - len(unused)}/{n} caught; missed {missed}; not applied {unused}"


# ------------------------------------------------------------------------------------------------------ RC6 browser
BROWSER = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const [base, met, ids, prof] = process.argv.slice(2);
  const browser = await chromium.launch(); const errs = []; const out = {};
  for (const cs of ['light', 'dark']) {
    const ctx = await browser.newContext({ ...devices['Pixel 5'], colorScheme: cs });
    await ctx.addInitScript(([i, p]) => { localStorage.setItem('voeux', i); localStorage.setItem('profile', p); }, [ids, prof]);
    const page = await ctx.newPage(); page.on('pageerror', (e) => errs.push(cs + ' ' + String(e)));
    const o = out[cs] = {};
    await page.goto(base + '/#/metiers/' + met); await page.waitForSelector('[data-goto="salaires"]', { timeout: 90000 });
    o.tile = await page.$eval('[data-goto="salaires"]', (b) => [...b.querySelectorAll('.sal-tk')].map((x) => x.textContent));
    await page.click('[data-goto="salaires"]');
    o.tab = await page.evaluate(() => { const c = document.getElementById('salaires'); return !!c && c.getBoundingClientRect().height > 0; });
    o.hs1 = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    await page.goto(base + '/#/'); await page.waitForFunction(() => { const p = document.querySelector('[data-cal-next]'); return p && !p.hidden; }, null, { timeout: 30000 }).catch(() => {});
    o.home = await page.evaluate(() => { const p = document.querySelector('[data-cal-next]'); return p && !p.hidden ? p.textContent : null; });
    await page.goto(base + '/#/voeux'); await page.waitForFunction(() => { const p = document.querySelector('[data-cal-next]'); return p && !p.hidden; }, null, { timeout: 90000 }).catch(() => {});
    o.voeux = await page.evaluate(() => { const p = document.querySelector('[data-cal-next]'); return p && !p.hidden ? p.textContent : null; });
    await page.goto(base + '/#/kit'); await page.waitForSelector('[data-kit]', { timeout: 30000 });
    o.first = await page.$eval('[data-kit][aria-pressed="true"]', (b) => b.dataset.kit);
    await page.click('[data-kit="reponses"]');
    o.after = await page.evaluate(() => [document.querySelector('[data-kit][aria-pressed="true"]').dataset.kit, document.activeElement && document.activeElement.dataset.kit,
      document.querySelector('.kit-steps').closest('section').querySelector('h2').textContent, document.querySelectorAll('.kit-actions li').length]);
    o.hs2 = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    await ctx.close();
  }
  out.errs = errs; console.log(JSON.stringify(out)); await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def both_sectors_job(db: Path) -> str | None:
    from suptracker import metiers as MT
    con = duckdb.connect(str(db), read_only=True)
    try:
        for (mid,) in con.execute("SELECT met_id FROM core.onisep_metier ORDER BY met_id").fetchall()[::7]:
            b = (MT.detail(con, mid) or {}).get("salaires") or {}
            if b.get("status") == "ok" and all((b.get("fourchette") or {}).get(s) for s in ("prive", "public")):
                return mid
    finally:
        con.close()
    return None


@check("RC6 browser (--browser): both sectors in a job's tile, the countdown on the home and in Mes vœux, the kit's sessions switch")
def rc6(c: Ctx):
    node_ = shutil.which("node")
    if not c.browser or not node_:
        return True, "skipped (no --browser)"
    met = both_sectors_job(c.db)
    if not met:
        return False, "no job with both sectors in the warehouse"
    con = duckdb.connect(str(c.db), read_only=True)
    try:
        latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        ids = [x for (x,) in con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND acc_tot >= 20
            ORDER BY hash(cod_aff_form), cod_aff_form LIMIT 3""", [latest]).fetchall()]
    finally:
        con.close()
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
        tmp = Path(__file__).with_name(f".rc6_{port}.js")
        tmp.write_text(BROWSER)
        prof = {"serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab", "academie": "Lyon", "statut": "terminale"}
        try:
            r = subprocess.run([node_, str(tmp), f"http://127.0.0.1:{port}", met, json.dumps(ids), json.dumps(prof)],
                               capture_output=True, text=True, timeout=400, cwd=str(ROOT))
        finally:
            tmp.unlink(missing_ok=True)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-300:]
    m = json.loads(r.stdout.strip().splitlines()[-1])
    bad = []
    for cs in ("light", "dark"):
        o = m[cs]
        # audit 8 seventh pass, 31 December 2026: each sector's published under-30 line may sit under its own
        t = [y for y in (x.replace("\u00a0", " ").replace("\u202f", " ") for x in o["tile"]) if ", moins de 30 ans" not in y]
        if sorted(x.rsplit(" ", 1)[0] for x in t) != ["Fonction publique", "Privé"] or not o["tab"] or len(o["tile"]) > 4:
            bad.append((cs, "tile", o["tile"], o["tab"]))
        # the calendar may lack verified dates in a crafted warehouse's data dir: then nothing shows, said by the page
        for k in ("home", "voeux"):
            if o[k] is not None and "Prochaine étape" not in o[k] and "En ce moment" not in o[k] and "terminée" not in o[k]:
                bad.append((cs, k, o[k]))
        if o["home"] is None or o["voeux"] is None:
            bad.append((cs, "no countdown", o["home"], o["voeux"]))
        if o["after"][0] != "reponses" or o["after"][1] != "reponses" or not o["after"][2].startswith("Pendant les réponses") or o["after"][3] != 3:
            bad.append((cs, "kit switch", o["after"]))
        if o["hs1"] or o["hs2"]:
            bad.append((cs, "horizontal scroll"))
    if m["errs"]:
        bad.append(("errors", m["errs"][:2]))
    return not bad, f"job {met}; {json.dumps({k: m[k] for k in ('light',)}, ensure_ascii=False)[:220]}; problems {bad[:3]}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None, browser: bool = False) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real, browser)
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
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None, a.browser)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
