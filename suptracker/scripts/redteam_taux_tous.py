"""Red team: with no figure published for the profile, the big figure is the newest campaign's all-candidates rate, dated
(sprint 1 of January 2027, audit of 27 December 2026; owner, 24 December 2026: « mets le taux 2026 en grand »).

A bac général student whose pair of specialties has no line in the formation's report, and whose bac has no published total,
read the ministry's rate of the last official campaign as the headline, with no year (9641: « 99 % » while Mes vœux, the zone and
the page without a profile read the 2026 rate, 51 %). The formation page, the search card, Mes vœux, the comparator and the
printed list now print the same figure with its year, the ministry's own beside it with its year.

    python scripts/redteam_taux_tous.py [--real] [--checks TT1,TT4]

  TT1 the rule (Node, profileRate): source « officiel » + a next campaign = that campaign's rate, its year, the ministry's kept
      beside it; no next campaign = the ministry's rate with its year; every other source is returned untouched
  TT2 the formation page (profileRateTile, profileLead): the label carries the year (« Taux d'accès 2026 », never « officiel »
      for it; « Taux d'accès officiel 2025 » otherwise), the note quotes the ministry's rate with its year, few candidates said,
      a hostile year escaped
  TT3 the lists (dblParts, dblFigure): same figure, same year, same words on few candidates as suivPeu; a published line of the
      profile is untouched
  TT4 --real: on real answers of /api/voeux and /api/formation, every formation in that case shows the SAME figure and year on
      the formation page and in the list, equal to the rate the next column and the zone read (non-vacuous)
  TT5 wiring and wording: the search card, Mes vœux, the comparator and the printed list pass the rate and the year; the tab's
      answer names it; no chance of admission, vouvoiement; README, tests, journal
  TT6 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from redteam_audit8g import node, top  # noqa: E402  (the same Node helpers: a top-level declaration of app.js, run apart)

CHECKS = []
DB = ROOT / "data" / "suptracker.duckdb"
APP = ROOT / "suptracker" / "static" / "app.js"
NONE = "pas de chiffre publié pour vos deux spécialités ni pour le bac général"
BASE = ("isNum", "fmt", "pct1", "esc", "DBL_SEUIL")
RATE = BASE + ("isReo", "profileDkey", "ownHasBg", "pickRapport", "pickVoie", "ligneForte", "zoneRatePick", "VOIE_WORD", "RP_VOIE", "rpLabel",
               "rpRowLabel", "profileRate", "profileRateAn")
TILE = RATE + ("estimTag", "FICHE_BAC", "ficheWho", "ficheSrc", "ficheTxt", "avantTxt", "ZERO_RARE", "zeroCampsTxt", "zeroPublieTxt", "PR_SOURCE", "PR_COUNTS",
               "profileRateTile", "profileLead")
LIST = BASE + ("ligneForte", "FICHE_BAC", "ficheWho", "ficheSrc", "ficheTxt", "avantTxt", "suivPeu", "dblParts", "dblFigure")
PROF = {"serie": "bg", "spe1": "SVT", "spe2": "HGGSP", "mention": "b", "statut": "terminale"}


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, real: bool = False, **over):
        self.real = real
        self.js = over.get("js", APP.read_text(encoding="utf-8"))

    def names(self, wanted):
        """The declarations that exist (a helper renamed later fails its own check, not this list)."""
        return tuple(n for n in wanted if top(self.js, n))


def fiche(taux=99, session=2025, sv=None):
    return {"record": {"session": session, "taux_acces_ens": taux}, "rapport": None, "doublettes": None, "suivant": None, "campagne_suivante": sv}


# ------------------------------------------------------------------------------------------------------------------ TT1
@check("TT1 the rule: no figure for the profile = the newest campaign's all-candidates rate, dated; other sources untouched")
def tt1(c: Ctx):
    cas = [fiche(sv={"session": 2026, "taux": 51}), fiche(), fiche(sv={"session": 2026, "taux": 51, "peu": 7}), fiche(sv={"session": 2026, "taux": None}),
           fiche(taux=None, sv={"session": 2026, "taux": 51}),
           {**fiche(sv={"session": 2026, "taux": 51}), "doublettes": {"series": {"bt": {"trend": [{"session": 2025, "acces": 30, "taux": 30, "candidats": 50}]}}}}]
    out = node(c.js, c.names(RATE), "[IN.d.map((d) => profileRate(d, IN.p)), IN.d.map((d) => profileRateAn(d, IN.p)), "
               "IN.d.map((d) => [profileRate(d, IN.t), profileRateAn(d, IN.t)]), profileRate(IN.d[0], null), profileRate(IN.d[0], { serie: 'bg', spe1: 'SVT', spe2: 'SVT' })]",
               {"d": cas, "p": PROF, "t": {"serie": "bt", "statut": "terminale"}})
    got, plain, techno, none, incomplete = out
    bad = []
    a = got[0]
    if (a.get("taux"), a.get("session"), a.get("suiv"), a.get("officiel"), a.get("source")) != (51, 2026, True, {"taux": 99, "session": 2025}, "officiel"):
        bad.append(f"next campaign not the figure: {a}")
    b = got[1]
    if (b.get("taux"), b.get("session"), b.get("suiv"), b.get("officiel")) != (99, 2025, None, None):
        bad.append(f"no next campaign: {b}")
    if got[2].get("peu") != 7 or "peu" in got[0]:
        bad.append("few candidates not carried, or invented")
    if (got[3].get("taux"), got[3].get("suiv")) != (99, None):
        bad.append(f"a next campaign without a rate replaced the ministry's: {got[3]}")
    # independent review of this PR: 50172 read « — » on its page and « 65,5 % » on its card
    if (got[4].get("taux"), got[4].get("session"), got[4].get("officiel"), got[4].get("kind")) != (51, 2026, None, "publie") or plain[4].get("kind") != "aucun":
        bad.append(f"no 2025 rate but a 2026 one: {got[4]}")
    if techno[4][0].get("kind") != "aucun" or a.get("haut") is not False:
        bad.append(f"a techno profile given the all-candidates rate, or a lower rate said higher: {techno[4][0]}")
    if any(x != y for x, y in techno) or (techno[5][0].get("source"), techno[5][0].get("taux")) != ("voie", 30):
        bad.append(f"a bac techno profile's figure was touched: {techno[5][0]}")
    if none is not None or incomplete != {"kind": "incomplet"}:
        bad.append(f"no profile / an incomplete one: {none} {incomplete}")
    if plain[0].get("taux") != 99 or plain[0].get("source") != "officiel":
        bad.append("the campaign's own reading (profileRateAn) no longer returns the ministry's rate")
    return not bad, f"6 pages x 2 profiles, {len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------------------ TT2
@check("TT2 the formation page: the label carries the year, the ministry's rate is quoted with its year, few candidates said, escaped")
def tt2(c: Ctx):
    cas = [fiche(sv={"session": 2026, "taux": 51}), fiche(), fiche(sv={"session": 2026, "taux": 51, "peu": 7}),
           fiche(session="<b>25", sv={"session": "<i>26", "taux": 51})]
    out = node(c.js, c.names(TILE), "IN.d.map((d) => { const pr = profileRate(d, IN.p); return [profileRateTile(pr, '', true), profileRateTile(pr), profileLead(pr)]; })",
               {"d": cas, "p": PROF})
    bad = []
    zero, haut, seul = node(c.js, c.names(TILE), "IN.d.map((d) => { const pr = profileRate(d, IN.p); return [profileRateTile(pr, '', true), profileLead(pr)]; })",
                            {"d": [fiche(taux=40, sv={"session": 2026, "taux": 0, "peu": 5}), fiche(taux=20, sv={"session": 2026, "taux": 80}), fiche(taux=None, sv={"session": 2026, "taux": 65.5})], "p": PROF})
    zero, haut, seul = ([re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h).replace("\u00a0", " ")) for h in x] for x in (zero, haut, seul))
    for h in zero:                                        # 28363: 0 of 5 candidates of every bac, worded « rare pour ce bac »
        if "aucune proposition" not in h or "Taux d'accès 2026" not in h or "tous les candidats" not in h or "5 candidats seulement" not in h or "officiel 2025 : 40 %" not in h or "ce bac" in h or " 0 %" in h:
            bad.append(f"a 0 % of all candidates told as the student's bac: {h[:160]}")
    if any("officiel 2025 : 20 %, lu par votre zone" not in h for h in haut) or any("lu par votre zone" in h for h in zero + seul):
        bad.append(f"a newer rate above the one the zone reads is not said: {haut[0][:160]}")
    if any("65,5 %" not in h or "officiel" in h for h in seul):
        bad.append(f"no 2025 rate: {seul[0][:160]}")
    txt = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h).replace("\u00a0", " ")).strip()  # noqa: E731
    for i, (short, long, lead) in enumerate(out[:3]):
        for nom, h in (("tile", short), ("tile, long", long), ("lead", lead)):
            t = txt(h)
            if i == 1:
                if "Taux d'accès officiel 2025" not in t or "2026" in t or "99 %" not in t or NONE not in t:
                    bad.append(f"{nom} without a next campaign: {t[:140]}")
                continue
            if "Taux d'accès 2026" not in t or "Taux d'accès officiel" in t or "51 %" not in t:
                bad.append(f"{nom}: the label or the figure {t[:140]}")
            if "officiel 2025 : 99 %" not in t or NONE not in t:
                bad.append(f"{nom}: the ministry's rate or the reason is missing {t[:160]}")
            if ("7 candidats seulement : chiffre fragile" in t) != (i == 2):
                bad.append(f"{nom}: few candidates {t[-90:]}")
            if "Pour votre profil" in t:
                bad.append(f"{nom}: an all-candidates rate titled « Pour votre profil »")
    if any("<b>25" in h or "<i>26" in h for h in out[3]) or not all("&lt;i&gt;26" in h for h in out[3]):
        bad.append("a year is printed unescaped")
    return not bad, f"3 pages x 3 blocks + 1 hostile, {len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------------------ TT3
@check("TT3 the lists: same figure, same year, the ministry's rate beside it, suivPeu's words; a published line untouched")
def tt3(c: Ctx):
    line = {"taux": 40, "en_position": 20, "confirmes": 50, "source": "paire", "recoupe": True}
    rows = [{"taux_acces_ens": 99, "taux_suivant": {"session": 2026, "taux": 51}},
            {"taux_acces_ens": 99},
            {"taux_acces_ens": 99, "taux_suivant": {"session": 2026, "taux": 51, "peu": 7}},
            {"taux_acces_ens": 99, "taux_suivant": {"session": 2026, "taux": 51}, "rapport": line},
            {"taux_acces_ens": None, "taux_suivant": {"session": 2026, "taux": 51}},
            {"taux_acces_ens": None},
            {"taux_acces_ens": 99, "taux_suivant": {"session": "<i>26", "taux": 51}},
            {"taux_acces_ens": 40, "taux_suivant": {"session": 2026, "taux": 0, "peu": 5}}, {"taux_acces_ens": 0}, {"taux_acces_ens": 0.4}]
    out = node(c.js, c.names(LIST), "[IN.map((v) => dblParts({ ...v, an: 2025 })), IN.map((v) => dblParts(v)), IN.map((v) => dblFigure({ ...v, an: 2025 })), suivPeu({ peu: 7 }), suivPeu({ peu: 1 }),"
               " dblParts({ taux_acces_ens: 9, taux_suivant: { session: 2026, taux: 5, peu: 1 }, an: 2025 }).src]", rows)
    dated, bare, fig, peu7, peu1, one = out
    bad = []
    txt = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h or "").replace("\u00a0", " ")).strip()  # noqa: E731
    a = dated[0]
    if (a["v"], a["source"], a.get("session"), a.get("tete")) != ("51 %", "officiel", 2026, "Taux d'accès 2026"):
        bad.append(f"the list's figure: {a}")
    if "campagne 2026, tous candidats · officiel 2025 : 99 % · " + NONE not in txt(a["src"]) or "campagne 2026" in txt(a["court"]) or "officiel 2025 : 99 %" not in txt(a["court"]):
        bad.append(f"its source sentence: {txt(a['src'])} | {txt(a['court'])}")
    b = dated[1]
    if (b["v"], b.get("tete"), b.get("suiv")) != ("99 %", "Taux d'accès officiel 2025", None) or "taux d'accès officiel 2025 de la formation, tous candidats : " + NONE not in txt(b["src"]):
        bad.append(f"no next campaign: {b}")
    if bare[1].get("tete") or "taux d'accès officiel de la formation, tous candidats : " + NONE not in txt(bare[1]["src"]) or "officiel 2025" in txt(bare[0]["src"]) or "campagne 2026, tous candidats · " + NONE not in txt(bare[0]["src"]):
        bad.append("without the page's year, an invented year or a missing sentence")
    if not txt(dated[2]["src"]).endswith(peu7.strip(" ·")) or not txt(one).endswith(peu1.strip(" ·")) or "chiffre fragile" not in peu7:
        bad.append(f"few candidates: not suivPeu's words ({txt(dated[2]['src'])[-70:]} / {peu7})")
    if dated[3].get("source") == "officiel" or dated[3]["v"] != "40 %" or dated[3].get("tete"):
        bad.append(f"a published line of the profile was replaced: {dated[3]}")
    if dated[4] is None or dated[4]["v"] != "51 %" or "officiel" in txt(dated[4]["src"]).replace(NONE, ""):
        bad.append(f"a new formation with a 2026 rate only: {dated[4]}")
    # Codex on PR 358: a zero is « aucune proposition » in the lists too, as on the formation page (profileRateTile)
    if [x["v"] for x in (dated[7], dated[8], bare[8], dated[9])] != ["aucune proposition"] * 3 + ["0,4 %"] or "5 candidats seulement" not in txt(fig[7]):
        bad.append(f"a zero rate: {[x['v'] for x in (dated[7], dated[8], bare[8], dated[9])]}")
    if dated[5] is not None or fig[5] != "—":
        bad.append("no rate at all is not a dash")
    if "<i>26" in dated[6]["src"] + dated[6]["tete"] + fig[6]:
        bad.append("a year is printed unescaped")
    if not fig[0].startswith("51 %") or "campagne 2026" not in fig[0]:
        bad.append(f"the cell: {fig[0][:120]}")
    return not bad, f"7 rows x 3 renderings, {len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------------------ TT4
def real_rows(n_codes: int = 480, n_pages: int = 45):
    """(list rows in the case, {cod: /api/formation answer}) read through the real API on the real warehouse."""
    import duckdb
    from fastapi.testclient import TestClient

    from suptracker import api
    con = duckdb.connect(str(DB), read_only=True)
    last = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    cods = [r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND taux_acces_ens IS NOT NULL "
                                      "ORDER BY hash(cod_aff_form) LIMIT ?", [last, n_codes]).fetchall()]
    # and formations the ministry gives no rate for: the page and the card must agree there too (independent review of this PR)
    cods = [r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND taux_acces_ens IS NULL "
                                      "ORDER BY hash(cod_aff_form) LIMIT 90", [last]).fetchall()] + cods
    con.close()
    old = os.environ.get("SUPTRACKER_DB")
    os.environ["SUPTRACKER_DB"] = str(DB)
    api._con.cache_clear()
    try:
        tc = TestClient(api.app)
        rows, session = [], None
        for i in range(0, len(cods), 30):
            r = tc.get("/api/voeux", params={"serie": "bg", "spe1": PROF["spe1"], "spe2": PROF["spe2"], "mention": "b", "ids": ",".join(cods[i:i + 30])})
            if r.status_code != 200:
                raise RuntimeError(f"/api/voeux {r.status_code} {r.text[:120]}")
            d = r.json()
            session = d["session"]
            rows += [v for v in d["voeux"] if v.get("status") == "ok"]
        pick = [v for v in rows if not v.get("rapport") and not v.get("fiche") and not v.get("rapport_bac") and v.get("taux_suivant")][:n_pages]
        pages = {}
        for v in pick:
            r = tc.get(f"/api/formation/{v['cod_aff_form']}")
            if r.status_code == 200:
                pages[v["cod_aff_form"]] = r.json()
        return rows, pages, session
    finally:
        api._con.cache_clear()
        if old is None:
            os.environ.pop("SUPTRACKER_DB", None)
        else:
            os.environ["SUPTRACKER_DB"] = old


@check("TT4 --real: the formation page and the list show the same figure and year, the rate the next column and the zone read")
def tt4(c: Ctx):
    if not c.real:
        return True, "skipped without --real"
    if not DB.exists():
        return False, "no warehouse"
    rows, pages, session = real_rows()
    lst = node(c.js, c.names(LIST), "IN.rows.map((v) => { const p = dblParts({ ...v, an: IN.s }); return p && [p.source || '', p.v, p.session || null, p.suiv || false]; })",
               {"rows": rows, "s": session})
    off = [(v, p) for v, p in zip(rows, lst) if p and p[0] == "officiel"]
    bad, with_next = [], 0
    dit = lambda t: "aucune proposition" if t == 0 else f"{t:g} %".replace(".", ",")  # noqa: E731  (three real formations have a zero, 27 December 2026)
    for v, p in off:
        sv = v.get("taux_suivant")
        if sv and sv.get("taux") is not None:
            with_next += 1
            if p[2] != sv["session"] or not p[3] or p[1].replace("\u00a0", " ") != dit(sv["taux"]):
                bad.append(f"{v['cod_aff_form']}: list {p} vs next campaign {sv}")
        elif p[3] or p[1].replace("\u00a0", " ") != dit(v["taux_acces_ens"]):
            bad.append(f"{v['cod_aff_form']}: no next campaign, list {p} vs {v['taux_acces_ens']}")
    by = {v["cod_aff_form"]: (v, p) for v, p in off}
    cods = [k for k in pages if k in by]
    prs = node(c.js, c.names(RATE), "IN.d.map((d) => { const pr = profileRate(d, IN.p); return pr && [pr.source || '', pr.taux, pr.session || null, pr.suiv || false, pr.officiel || null]; })",
               {"d": [pages[k] for k in cods], "p": PROF})
    same = 0
    for k, pr in zip(cods, prs):
        v, p = by[k]
        d = pages[k]
        sv = d.get("campagne_suivante") or {}
        if not pr or pr[0] != "officiel":
            bad.append(f"{k}: the page reads {pr and pr[0]} where the list reads the all-candidates rate")
            continue
        if sv.get("taux") != v["taux_suivant"]["taux"] or sv.get("session") != v["taux_suivant"]["session"]:
            bad.append(f"{k}: the page's next campaign {sv.get('taux')} is not the list's {v['taux_suivant']}")
        if pr[1] != v["taux_suivant"]["taux"] or pr[2] != p[2] or not pr[3] or (pr[4] or {}).get("taux") != d["record"]["taux_acces_ens"] or (pr[4] or {"session": session})["session"] != session:
            bad.append(f"{k}: page {pr} vs list {p}")
        else:
            same += 1
    if with_next < 30 or same < 20:
        bad.append(f"vacuous: {with_next} list rows and {same} pages in the case")
    return not bad, f"{len(rows)} real rows, {len(off)} with no figure for the profile ({with_next} with a next campaign); {same}/{len(cods)} pages = their list row; {len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------------------ TT5
@check("TT5 wiring and wording: every list passes the rate and the year; the tab's answer; no chance; README, test, journal")
def tt5(c: Ctx):
    js, bad = c.js, []
    if "taux_suivant: f.taux_suivant, an: ctx.session });" not in top(js, "carteProfil"):
        bad.append("the search card does not pass the next campaign's rate and the page's year")
    if 'd.source === "officiel" ? d.tete || "Taux d\'accès officiel" :' not in top(js, "carteProfil") or "...(d.court ? { src: d.court } : {})" not in top(js, "carteProfil"):
        bad.append("the search card's label or its short sentence")
    if '(dblParts({ ...v, an: d.session }) || {}).tete || "Pour votre profil"' not in js or "${dblFigure({ ...v, an: d.session })}</td>" not in js \
            or "{ ...v, an: d.session }]));" not in top(js, "cmpMoi"):
        bad.append("Mes vœux does not pass its year")
    if 'p.suiv ? `tous candidats, ${esc(p.session)}` : "taux d\'accès officiel"' not in top(js, "upFig"):
        bad.append("the printed list does not date the figure")
    if '''Pas de chiffre publié pour votre profil. Taux d'accès ${esc(pr.session)}, tous candidats : <strong>${pr.taux === 0 ? "aucune proposition" : pct1(pr.taux)}</strong>${isNum(pr.peu) ? ` (${fmt(pr.peu)} candidat''' not in top(js, "ficheAnswers") \
            or "Votre zone se lit sur le taux officiel, plus bas." not in top(js, "ficheAnswers"):
        bad.append("the tab's answer does not lead with the newest campaign")
    if 'profileRateTile(pr, duo && !(pr && pr.source === "officiel") ? offLine : "", duo)' not in top(js, "accesTile"):
        bad.append("the tile would print the ministry's rate twice")
    words = top(js, "dblParts") + top(js, "PR_SOURCE") + top(js, "profileRateTile") + top(js, "profileLead")
    if re.search(r"de chances|chances d'être|probabilit|garanti|\btu\b|\bton\b|\btes\b", words):
        bad.append("a forbidden word")
    if re.search(r"Taux d'accès officiel \$\{esc\((sv|pr)\.session\)\}", words.replace("officiel${pr.session ? ` ${esc(pr.session)}` : \"\"}", "")):
        bad.append("the newest campaign's rate is called official")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    if "redteam_taux_tous.py" not in readme or "Taux d'accès 2026" not in readme:
        bad.append("README section")
    if not (ROOT / "tests" / "test_taux_tous.py").exists() or '"tests/test_taux_tous.py"' not in (ROOT / "tests" / "durations.json").read_text():
        bad.append("test file or its duration")
    if "redteam_taux_tous" not in (REPO / ".claude" / "decisions.md").read_text(encoding="utf-8"):
        bad.append("journal entry")
    return not bad, f"{len(bad)} problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------------------ TT6
def mutants(c: Ctx):
    def m(text, a, b):
        assert a in text, a
        return text.replace(a, b, 1)
    js = c.js
    yield "TT1", "the ministry's rate kept as the figure", {"js": m(js, "source: \"officiel\", taux: sv.taux, session: sv.session, suiv: true,", "source: \"officiel\", taux: was0.taux, session: sv.session, suiv: true,")}
    yield "TT1", "the year of the wrong campaign", {"js": m(js, "taux: sv.taux, session: sv.session, suiv: true, haut:", "taux: sv.taux, session: d.record.session, suiv: true, haut:")}
    yield "TT1", "a next campaign without a rate used", {"js": m(js, "const sv = d && d.campagne_suivante && isNum(d.campagne_suivante.taux) ? d.campagne_suivante : null;", "const sv = d && d.campagne_suivante ? d.campagne_suivante : null;")}
    yield "TT1", "every source replaced", {"js": m(js, 'const seul = !!was0 && (was0.source === "officiel" || ', 'const seul = !!was0 && (!!was0.source || ')}
    yield "TT2", "no year on the ministry's rate", {"js": m(js, "`Taux d'accès officiel${pr.session ? ` ${esc(pr.session)}` : \"\"}`) : \"Pour votre profil\";", "`Taux d'accès officiel`) : \"Pour votre profil\";")}
    yield "TT2", "the newest rate called official", {"js": m(js, "(pr.suiv ? `Taux d'accès ${esc(pr.session)}` : `Taux d'accès officiel${pr.session ? ` ${esc(pr.session)}` : \"\"}`) : \"Pour votre profil\";", "(`Taux d'accès officiel ${esc(pr.session)}`) : \"Pour votre profil\";")}
    yield "TT2", "the ministry's rate dropped from the note", {"js": m(js, "${pr && pr.officiel ? `officiel ${esc(pr.officiel.session)} : ${fmt(pr.officiel.taux, 1)}\\u00a0%${pr.haut ? \", lu par votre zone\" : \"\"} · `", "${pr && pr.officiel ? ``")}
    yield "TT2", "few candidates unsaid", {"js": m(js, "${pr && Number.isFinite(pr.peu) ? ` · ${fmt(pr.peu)} candidat", "${pr && false ? ` · ${fmt(pr.peu)} candidat")}
    yield "TT2", "year unescaped", {"js": m(js, "(pr.suiv ? `Taux d'accès ${esc(pr.session)}` : `Taux d'accès officiel${pr.session ? ` ${esc(pr.session)}` : \"\"}`) : \"Pour votre profil\";", "(pr.suiv ? `Taux d'accès ${pr.session}` : `Taux d'accès officiel${pr.session ? ` ${esc(pr.session)}` : \"\"}`) : \"Pour votre profil\";")}
    yield "TT2", "« Y entrer » keeps « Pour votre profil »", {"js": m(js, '<span class="sum-label">${pr.source === "officiel" ? (pr.suiv', '<span class="sum-label">${pr.source === "none" ? (pr.suiv')}
    yield "TT3", "the list keeps the ministry's rate", {"js": m(js, "return { v: dit(sv.taux), kind: \"officiel\", source: \"officiel\", suiv: true,", "return { v: dit(off), kind: \"officiel\", source: \"officiel\", suiv: true,")}
    yield "TT3", "the list's sentence without the year", {"js": m(js, "src: `<div class=\"estim\">campagne ${esc(sv.session)}, ${court}</div>` };", "src: `<div class=\"estim\">${court}</div>` };")}
    yield "TT3", "the next campaign replaces a published line", {"js": m(js, "const pick = L && ligneForte(L) && L.recoupe !== false ? \"ligne\" : v.fiche", "const pick = L && ligneForte(L) && L.recoupe !== false && !v.taux_suivant ? \"ligne\" : v.fiche")}
    yield "TT3", "other words on few candidates", {"js": m(js, "` · ${fmt(sv.peu)} candidat${sv.peu > 1 ? \"s\" : \"\"} seulement : chiffre fragile` : \"\"}`;\n    return { v: dit(sv.taux)", "` · peu de candidats (${fmt(sv.peu)})` : \"\"}`;\n    return { v: dit(sv.taux)")}
    yield "TT3", "a zero in big", {"js": m(js, '(t === 0 ? "aucune proposition" : pct1(t))', "pct1(t)")}
    yield "TT3", "an invented year", {"js": m(js, "${isNum(off) && session ? ` · officiel ${esc(session)} : ", "${isNum(off) ? ` · officiel ${esc(session || 2025)} : ")}
    yield "TT3", "the ministry's rate without its year in a dated list", {"js": m(js, "  if (session) return { v: dit(off), kind: \"officiel\", source: \"officiel\", tete:", "  if (false) return { v: dit(off), kind: \"officiel\", source: \"officiel\", tete:")}
    yield "TT5", "the search card forgets the rate", {"js": m(js, "taux_acces_ens: f.taux_acces_ens, taux_suivant: f.taux_suivant, an: ctx.session });", "taux_acces_ens: f.taux_acces_ens, an: ctx.session });")}
    yield "TT1", "no 2025 rate: the page stays silent", {"js": m(js, '|| (was0.kind === "aucun" && !["bt", "bp"].includes(prof.serie))', "|| false")}
    yield "TT2", "0 % of all candidates told as the bac's", {"js": m(js, 'return tile("aucune proposition", pr.source === "officiel" ?', 'return tile("aucune proposition", false ?')}
    yield "TT2", "the zone's rate not named", {"js": m(js, '${pr.haut ? ", lu par votre zone" : ""}', "")}
    yield "TT5", "the comparator forgets its year", {"js": m(js, "{ ...v, an: d.session }]));", "v]));")}
    yield "TT5", "Mes vœux forgets its year", {"js": m(js, "${dblFigure({ ...v, an: d.session })}</td>", "${dblFigure(v)}</td>")}
    yield "TT5", "a chance", {"js": m(js, "const none = \"pas de chiffre publié pour vos deux spécialités ni pour le bac général\";", "const none = \"vos chances d'être pris ne sont pas publiées\";")}
    if c.real:
        yield "TT4", "the page keeps the ministry's rate (real data)", {"js": m(js, "source: \"officiel\", taux: sv.taux, session: sv.session, suiv: true,", "source: \"officiel\", taux: was0.taux, session: sv.session, suiv: true,")}
        yield "TT4", "the list keeps the ministry's rate (real data)", {"js": m(js, "return { v: dit(sv.taux), kind: \"officiel\", source: \"officiel\", suiv: true,", "return { v: dit(off), kind: \"officiel\", source: \"officiel\", suiv: true,")}


@check("TT6 mutation test: every seeded bug is caught by the check it targets")
def tt6(c: Ctx):
    missed, n = [], 0
    for target, name, over in mutants(c):
        n += 1
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(Ctx(real=c.real, **over))
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(real=real)
    out = []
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
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--checks", default="")
    a = ap.parse_args()
    res = run(a.real, {x for x in a.checks.split(",") if x} or None)
    sys.exit(0 if all(r["ok"] for r in res) else 1)
