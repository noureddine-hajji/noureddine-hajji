#!/usr/bin/env python3
"""Red team: the figures of the campaign after the ministry's latest one come first, everywhere (owner, 2026-12-22: « présenter
proprement les taux 2026 », « passe les zones sur les taux 2026 »).

TS1 journey.rates_next on crafted tables: own report line, else the fiche, else the report's total; 20 candidates; no masked table
TS2 real warehouse: every zone's rate, source and campaign re-derived in plain SQL; the ministry's campaign only where 2026 is missing
TS3 real warehouse: Mes voeux (voeux.figures), the search card (carte.suivants) and the formation page (rapports.profil_suivant) hold the
    very figure the zone reads; the ratio re-computed on the ministry's own campaign equals the official rate within a point
TS4 the page: the figure and its year on the tile, the card, the per-bac table; the all-candidates rate reads « 2026 », never « estimation »
    (owner, 2026-12-24, once TS6 had proved it), and a sentence says who counted and who divided; stored text escaped
TS5 mutants, in memory
TS7 audit 11, PR 1: a fiche with 0 or 1 proposal is read (never skipped for last year's rate), and said in words, never as a percentage; a
    sécurité read on last year's figure falls when this year's all-candidates rate is under 70 %, and that rule never raises a zone;
    a formation off the newest map has no zone in Plan B's answer; the measure behind the rule re-derived (false sécurités)
TS6 real warehouse: the all-candidates 2026 rate served equals the one of the counts 292 Parcoursup fiches print (300 drawn at random, read live
    on 24 December 2026: data/fiches/verification_2026.csv)
TS8 audit 12: an all-candidates rate read on fewer than 20 candidates says how many and « chiffre fragile » wherever it is printed (tile, card,
    lists, comparator, the indexable page), and never beside a rate read on 20 or more
Usage: python scripts/redteam_taux_suivant.py [--real] [--db path]"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import duckdb  # noqa: E402

from redteam_zone_unique import node, top  # noqa: E402

APP = ROOT / "suptracker" / "static" / "app.js"
SEUIL, MIN = 70, 20                       # the owner's rule, written here on purpose (never read from the code under test)


def crafted():
    con = duckdb.connect(":memory:")
    con.execute("CREATE SCHEMA core")
    con.execute("""CREATE TABLE core.rapport_doublette (cod_aff_form VARCHAR, session INT, bac VARCHAR, rang INT, libelle VARCHAR,
        doublette_key VARCHAR, autres BOOLEAN, confirmes INT, classes INT, en_position INT, acceptes INT)""")
    con.execute("""CREATE TABLE core.fiche_profil (cod_aff_form VARCHAR, annee INT, bac VARCHAR, candidats INT, classes INT,
        propositions INT, taux INT, integres INT, ministere INT, concorde BOOLEAN)""")
    rows = [("mine", 2026, "A+B", False, 100, 40), ("mine", 2026, None, True, 100, 90), ("mine", 2025, "A+B", False, 100, 99),
            ("other", 2026, "C+D", False, 100, 90), ("other", 2026, None, True, 200, 100),
            ("thin", 2026, "A+B", False, 19, 1), ("thin", 2026, None, True, 100, 90),
            ("mask", 2026, "C+D", False, 100, 10), ("mask", 2026, None, True, None, None),
            ("old", 2025, "A+B", False, 100, 10), ("named", 2026, "A+B", False, 100, 30), ("named", 2026, None, True, 100, 80),
            ("fpair", 2026, "C+D", False, 100, 80), ("few", 2026, "C+D", False, 10, 5), ("few", 2026, None, True, 9, 5)]
    con.execute("CREATE TABLE core.rapport (cod_aff_form VARCHAR, session INT, recoupe BOOLEAN)")
    con.executemany("INSERT INTO core.rapport VALUES (?, ?, false)", sorted({r[:2] for r in rows}))      # never cross-checked yet
    con.executemany("INSERT INTO core.fiche_profil VALUES (?, 2026, 'bg', ?, NULL, ?, NULL, NULL, NULL, true)",
                    [("zero", 83, 0), ("one", 45, 1), ("zfew", 19, 0), ("two", 45, 2)])      # no printed rate, the counts only
    con.executemany("INSERT INTO core.rapport_doublette VALUES (?, ?, 'bg', 1, 'x', ?, ?, ?, NULL, ?, NULL)", rows)
    con.executemany("INSERT INTO core.fiche_profil VALUES (?, ?, ?, ?, NULL, NULL, ?, NULL, NULL, true)",
                    [("fpair", 2026, "bg", 50, 55), ("ffew", 2026, "bg", 19, 5), ("fbt", 2026, "bt", 50, 5), ("fold", 2025, "bg", 50, 5),
                     ("mine", 2026, "bg", 500, 88), ("named", 2026, "bg", 500, 88)])
    return con


# code -> (rate, source) expected from the tables above, reasoned by hand
CAS = [("few", None), ("mine", (40.0, "paire")), ("other", (50.0, "autres")), ("thin", (round(100 * 91 / 119, 6), "rapport_bac")), ("mask", None),
       ("old", None), ("named", (30.0, "paire")), ("fpair", (55.0, "fiche")), ("ffew", None), ("fbt", None), ("fold", None),
       ("zero", (0.0, "fiche")), ("one", (2.0, "fiche")), ("zfew", None), ("two", None)]


def ts1(J) -> list:
    con, bad = crafted(), []
    got = J.rates_next(con, [c for c, _ in CAS], 2025, "bg", "A+B", None)
    for cod, want in CAS:
        g = got.get(cod)
        if (g and (g["taux"], g["source"])) != want or (g and g["session"] != 2026):
            bad.append((cod, g, want))
        if (g or {}).get("propositions") != {"zero": 0, "one": 1}.get(cod):
            bad.append((cod, "the count of proposals travels on the unprinted rows only", g))
    if J.rates_next(con, [], 2025, "bg", "A+B", None) or J.rates_next(duckdb.connect(":memory:"), ["mine"], 2025, "bg", "A+B", None):
        bad.append("something without a code or a table")
    return bad


PROFILS = [("bg", "MATHS|PC", None, "ab"), ("bg", "HGGSP|SES", None, "b"), ("bt", None, "sti2d", "ab")]


def reference(con, serie: str, key: str | None, voie: str | None, y: int) -> dict:
    """{code: (rate, source)} of campaign `y` in plain SQL and Python, never through journey."""
    from suptracker import voies as VO
    rep: dict = {}
    for c, lab, k, a, n, p in con.execute("SELECT cod_aff_form, libelle, doublette_key, autres, confirmes, en_position FROM core.rapport_doublette WHERE session = ? AND bac = ?", [y, serie]).fetchall():
        rep.setdefault(c, []).append((k if serie == "bg" else VO.voie_key(serie, lab, bool(a)), bool(a), n, p))
    fic = {c: t if t is not None else 100 * p // n for c, t, p, n in con.execute("""SELECT cod_aff_form, taux, propositions, candidats FROM core.fiche_profil
        WHERE annee = ? AND bac = ? AND candidats >= ? AND (taux IS NOT NULL OR propositions IN (0, 1))""", [y, serie, MIN]).fetchall()}
    mine, out = key or voie, {}
    for c in set(rep) | set(fic):
        rs = rep.get(c, [])
        own = [r for r in rs if not r[1] and r[0] == mine]
        unknown = any(not r[1] and r[0] is None for r in rs)
        r, src = (own[0], "paire" if serie == "bg" else "voie") if own and not (serie != "bg" and unknown) else (None, None)
        if r is None and serie == "bg" and not own and not unknown:
            r, src = next((x for x in rs if x[1]), None), "autres"
        if r and r[2] and r[2] >= MIN and r[3] is not None and r[3] <= r[2]:
            out[c] = (100 * r[3] / r[2], src)
        elif c in fic:
            out[c] = (float(fic[c]), "fiche")
        elif rs and all(x[2] is not None and x[3] is not None for x in rs) and sum(x[2] for x in rs) >= MIN:
            out[c] = (100 * sum(x[3] for x in rs) / sum(x[2] for x in rs), "rapport_bac")
    return out


def ts2(con, J, step: int = 9) -> tuple[list, str]:
    from suptracker import journey as REAL
    bad, seen, new = [], 0, 0
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    codes = [c for (c,) in con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = ? ORDER BY 1", [latest]).fetchall()][::step]
    types_ = [t for (t,) in con.execute("""SELECT DISTINCT r.spe_type_key FROM core.formation_year f JOIN core.taxonomy_link t USING (session, cod_aff_form)
        JOIN core.taxonomy_rule r USING (rule_id) WHERE f.session = ? AND r.spe_type_key IS NOT NULL ORDER BY 1""", [latest]).fetchall()]
    neufs = tous(con, latest + 1)
    otees = 0
    for serie, pair, voie, m in PROFILS:
        d = REAL.doublette_key(*pair.split("|")) if pair else None
        fs = J.stage2(con, d, m, types_[0], None, serie=serie, types=types_, only=codes, limit=len(codes) + 1, voie=voie, villes=False)["formations"]
        ref = reference(con, serie, d, voie, latest + 1)
        for f in fs:
            s, x = f.get("taux_zone_source"), ref.get(f["cod_aff_form"])
            seen += 1
            if x is None:
                t = neufs.get(f["cod_aff_form"])
                av = (s or {}).get("avant", {}).get("taux") if s and s["source"] == "tous" else f["taux_zone"]
                if (bool(s) and s["source"] == "tous") != (t is not None and t < SEUIL and av is not None and av >= SEUIL):
                    bad.append((serie, f["cod_aff_form"], "last year's sécurité against this year's all-candidates rate", s, t))
                if s and s["source"] == "tous":
                    otees += 1
                    if abs(f["taux_zone"] - t) > 1e-4 or f["zone"] == "securite" or s["avant"]["session"] != latest:
                        bad.append((serie, f["cod_aff_form"], "the rate that replaces it", s, t, f["zone"]))
                elif s and s["session"] > latest:
                    bad.append((serie, f["cod_aff_form"], "a figure from nowhere", s))
                continue
            new += 1
            if not s or s["session"] != latest + 1 or s["source"] != x[1] or abs(f["taux_zone"] - x[0]) > 1e-4:
                bad.append((serie, f["cod_aff_form"], s, x))
            elif f["zone"] == "securite" and x[0] < SEUIL:
                bad.append((serie, f["cod_aff_form"], "sécurité under the threshold", x))
    if not new or new == seen:
        bad.append(("one campaign only: the fallback or the new figures are never read", new, seen))
    if not otees:
        bad.append("no sécurité of last year taken away: the rule is never read")
    return bad, f"{seen} rows, {new} read on {latest + 1}, {otees} on its all-candidates rate, the others on {latest} or its estimate"


def ts3(con, VX, CA, RP, step: int = 90) -> tuple[list, str]:
    from suptracker import journey as REAL
    bad, n = [], 0
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    codes = [c for (c,) in con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = ? ORDER BY 1", [latest]).fetchall()][::step]
    # and the rare case: a report's total for the next campaign beside a fiche of the latest one
    codes = sorted({*codes, *[c for (c,) in con.execute("""SELECT d.cod_aff_form FROM core.rapport_doublette d JOIN core.fiche_profil o ON o.cod_aff_form = d.cod_aff_form
        AND o.annee = d.session - 1 AND o.bac = 'bg' AND o.concorde AND o.candidats >= 20 WHERE d.session = ? AND d.bac = 'bg' AND d.cod_aff_form NOT IN
        (SELECT cod_aff_form FROM core.fiche_profil WHERE annee = ? AND bac = 'bg' AND taux IS NOT NULL) GROUP BY 1 HAVING sum(d.confirmes) >= 20 ORDER BY 1 LIMIT 40""",
        [latest + 1, latest + 1]).fetchall()]})
    nxt, page = CA.suivants(con), {c: RP.profil_suivant(con, c, latest) for c in codes}
    bad += [(c, "the page is not told that the ministry has no figure of that year") for c, p in page.items()
            if p and p["rapport"] and (p["rapport"].get("a_venir") is not True or "recoupe" in p["rapport"])]
    for serie, pair, voie, _m in PROFILS:
        d = REAL.doublette_key(*pair.split("|")) if pair else None
        ref = reference(con, serie, d, voie, latest + 1)
        figs = VX.figures(con, codes, {}, serie=serie, dkey=d, voie=voie)
        for c in codes:
            x, v = ref.get(c), figs[c]
            if x:
                n += 1
                k = {"fiche": "fiche", "rapport_bac": "rapport_bac"}.get(x[1], "rapport")
                g = v[k]
                if not g or abs(g["taux"] - x[0]) > 0.051 or (g.get("annee") or g.get("session")) != latest + 1:
                    bad.append((serie, c, "Mes voeux", g, x))
                if k != "rapport" and v["rapport"] or k == "rapport_bac" and v["fiche"]:
                    bad.append((serie, c, "an older figure would win on the page", v))
            # the plain route's figure: the fiche, else the total (a bac général « Autres » line is a pair's, not the route's)
            rs = con.execute("SELECT confirmes, en_position FROM core.rapport_doublette WHERE session = ? AND bac = ? AND cod_aff_form = ?", [latest + 1, serie, c]).fetchall()
            tot = 100 * sum(b for _, b in rs) / sum(a for a, _ in rs) if rs and all(a is not None and b is not None for a, b in rs) and sum(a for a, _ in rs) >= MIN else None
            fic = con.execute("SELECT coalesce(taux, 100 * propositions // candidats) FROM core.fiche_profil WHERE annee = ? AND bac = ? AND cod_aff_form = ? AND candidats >= ? AND (taux IS NOT NULL OR propositions <= 1)", [latest + 1, serie, c, MIN]).fetchone()
            want = fic[0] if fic else tot
            card = ((nxt.get(c) or {}).get("bacs") or {}).get(serie)
            if (card is None) != (want is None) or (card and (abs(card["taux"] - want) > 0.051 or card["session"] != latest + 1 or (card["source"] == "fiche") != bool(fic))):
                bad.append((serie, c, "search card", card, want))
            p = page[c] or {}
            pf = (p.get("fiche") or {}).get(serie) or (p.get("bacs") or {}).get(serie)
            if want is not None and (not pf or abs(pf["taux"] - want) > 0.051):
                bad.append((serie, c, "formation page", pf, want))
    off = con.execute("""SELECT count(*), count(*) FILTER (abs(100.0 * r.en_position / r.confirmes - f.taux_acces_ens) <= 1) FROM core.rapport r
        JOIN core.formation_year f USING (cod_aff_form, session) WHERE r.session = ? AND r.confirmes > 0 AND r.recoupe AND f.taux_acces_ens IS NOT NULL""", [latest]).fetchone()
    if not off[0] or off[1] / off[0] < 0.99:
        bad.append(("the ratio is not the ministry's", off))
    return bad, f"{n} figures compared; the same ratio gives the official {latest} rate within a point for {off[1]} of {off[0]} reports"


NAMES = ["esc", "fmt", "pct", "nbspPct", "bacsRecents", "SUIV_EXPLAIN", "suivPeu", "tauxTousLigne", "rpNonRecoupe", "rpPending", "rapportSource"]


def ts4(js: str) -> list:
    bad = []
    pre = """const DBL_SEUIL = 20, isNum = (x) => typeof x === "number" && Number.isFinite(x);
      const estimTag = (t) => `[ESTIM ${t}]`;\n"""
    d = {"bacs": {"bg": {"taux": 50, "source": "fiche", "n": 40}, "bt": {"taux": 60, "source": "rapport", "n": 40}, "bp": {"taux": 70, "source": "rapport", "n": 40}},
         "suivant": {"session": 2026, "fiche": {"bg": {"taux": 41, "candidats": 99}}, "bacs": {"bg": {"taux": 1, "n": 90, "source": "rapport"}, "bt": {"taux": 2, "n": 19, "source": "rapport"}, "bp": {"taux": 33, "n": 20, "source": "rapport"}}}}
    evil = {"taux": 30.1, "session": '2026"><img>'}
    out = node(js, NAMES, f"""[bacsRecents({json.dumps(d)}), bacsRecents({{bacs: {{bg: {{taux: 5}}}}}}), tauxTousLigne(28, 2025, {json.dumps(evil)}), tauxTousLigne(28, 2025, null),
        SUIV_EXPLAIN('<img>'), [{{ session: 2026, a_venir: true }}, {{ session: 2026, recoupe: false }}, {{ session: 2025, recoupe: true }}].map((r) => rpPending(r) + rapportSource(r))]""", prelude=pre)
    for i, pending in enumerate((True, True, False)):          # never said to equal figures the ministry has not published (Codex, PR 295)
        t = out[5][i]
        if ("pas encore recoupé" in t, "Pas encore recoupé" in t, "égalent ceux publiés" in t) != (pending, pending, not pending):
            bad.append(("the report's verification status", i, t[:200]))
    r = out[0]
    if (r["bg"]["taux"], r["bg"].get("session")) != (41, 2026) or r["bt"] != d["bacs"]["bt"] or (r["bp"]["taux"], r["bp"].get("session")) != (33, 2026) or out[1] != {"bg": {"taux": 5}}:
        bad.append(("per bac", out[:2]))
    line = re.sub(r"[\u202f\xa0]", " ", out[2])
    if "30,1 %" not in line or "ESTIM" in line or "<img>" in line or "28 %" not in line or "en 2025 (officiel)" not in line:
        bad.append(("line", line))
    if "officiel 2025" not in out[3] or "ESTIM" in out[3] or "<img>" in out[4] or "calculé sur les nombres de candidats et de propositions publiés par Parcoursup" not in out[4]:
        bad.append(("line without the next campaign", out[3:]))
    tile, card, prof, cp = top(js, "accesTile"), top(js, "carteFigures"), top(js, "profileRate"), top(js, "carteProfil")
    for what, ok in (("tile: year", "Taux d'accès ${esc(sv.session)}" in tile), ("tile: no estimate word", '<span class="sum-note">tous candidats · officiel' in tile and "estimTag" not in tile + top(js, "estimLeadTile")),
                     ("tile: last year's figure", "en ${esc(pr.avant.session)}" in tile), ("card: year", "Taux d'accès ${esc(f.taux_suivant.session)}" in card),
                     ("card: no estimate word", '<span class="muted small">officiel ${esc(ctx.session)}' in card and "estimTag" not in card), ("page: published only", 'now.kind !== "publie"' in prof),
                     ("card: the older line never wins", "!suiv && ch.voies" in cp), ("per-bac cards dated", "${esc(f.bacs[b].session)}" in top(js, "carteBacs")),
                     ("the cards say what the zones read", "Les zones de SupCompass se lisent sur ces chiffres" in top(js, "campagneCard") and "restent calculées sur" not in top(js, "ficheSuivanteCard")),
                     ("page table", "acces: bacsRecents(d)" in js),
                     ("Mes vœux and the one-page list date the official rate beside a 2026 figure",
                      # audit 10, PR 4: one cell in every list, the two campaigns dated in it (redteam_memes_chiffres.py)
                      top(js, "tauxTousCell").count("${esc(session)} (officiel)") == 2 and """data-label="Taux d'accès officiel">""" not in js)):
        if not ok:
            bad.append(what)
    return bad


def tous(con, y: int) -> dict:
    """{cod: rate}: the all-candidates rate of the reports of campaign `y`, over at least MIN candidates."""
    return {c: 100 * k / n for c, n, k in con.execute("SELECT cod_aff_form, confirmes, en_position FROM core.rapport WHERE session = ? AND confirmes >= ?",
                                                      [y, MIN]).fetchall()}


def ts7(js: str, J=None) -> list:
    """The words of an unprinted rate, and the rule that takes a sécurité away, on crafted rows."""
    from suptracker import journey as REAL
    J, bad = J or REAL, []
    T = lambda t, y=2026: {"taux": t, "session": y, "confirmes": 100, "en_position": int(t)}      # noqa: E731
    P = lambda t, y=2025: {"taux": t, "session": y, "source": "fiche"}      # noqa: E731
    for nom, pr, off, tous, want in (("a sécurité falls", P(90), 90, T(31.7), "tous"), ("on the threshold it holds", P(90), 90, T(70.0), "fiche"),
                                     ("never raised", P(40), 90, T(95), "fiche"), ("nothing new", P(90), 90, None, "fiche"),
                                     ("the new figure of the profile wins", P(90, 2026), 90, T(10), "fiche"), ("the official rate alone", None, 88, T(20), "tous"),
                                     ("no rate at all", None, None, T(20), None), ("a cible is not touched", P(69.9), 90, T(10), "fiche")):
        got = J.zone_rate(pr, off, tous)
        if (got or {}).get("source") != want or (want == "tous" and (got["taux"], got["avant"]) != (tous["taux"], {"taux": pr["taux"] if pr else off, "session": 2025, "estime": False})):
            bad.append((nom, got))
    # independent review: the figure left aside is said to be an estimate when it is ours, never when it is published
    est = [J.zone_rate(p, 88, T(20), True)["avant"]["estime"] for p in (None, P(90))]
    if est != [True, False]:
        bad.append(("our estimate shown as a published figure", est))
    if node(js, ["fmt", "pct", "pct1", "nbspPct", "avantTxt"], '[avantTxt({avant:{taux:73.5,estime:true}}).includes("estimation"), avantTxt({avant:{taux:73.5}}).includes("estimation")]', prelude='const isNum = (x) => typeof x === "number";\n') != [True, False]:
        bad.append("the estimate's word")
    if "aurait donné un vœu de sécurité" in js or 'isNum(a.taux_zone_source.propositions) ? ficheTxt(a.taux_zone_source)' not in js \
            or 'f.zone_tous = ok && ["cible", "ambitieux", "hors_profil"].includes(f.zone) && tous.has(f.cod_aff_form);' not in js:
        bad.append("a sentence false for a « rare » formation, or a « 0 % » in Plan B")
    fp = [{"annee": 2026, "candidats": 83, "taux": 0, "propositions": 0}, {"annee": 2026, "candidats": 45, "taux": 2, "propositions": 1}, {"annee": 2026, "candidats": 45, "taux": 12}]
    pre = """const DBL_SEUIL = 20, isNum = (x) => typeof x === "number" && Number.isFinite(x), ZERO_RARE = "rare pour ce bac";
      const estimTag = (t) => `[ESTIM ${t}]`, tipTxt = () => "", ruptureNote = () => ""; const ligneForte = () => false;\n"""
    noms = ["esc", "fmt", "pct", "pct1", "nbspPct", "ficheTxt", "ZONE_BAC_NOM", "zonePublieTxt", "FICHE_BAC", "ficheWho", "ficheSrc", "dblParts", "bacAccesHtml"]
    out = node(js, noms, f"""{json.dumps(fp)}.map((x) => [dblParts({{ fiche: x }}).v, bacAccesHtml({{ ...x, source: "fiche", n: x.candidats }}),
        zonePublieTxt({{ ...x, source: "fiche", session: 2026 }}, "bp"), dblParts({{ fiche: x }}).src])""", prelude=pre)
    mots = [[re.sub(r"<[^>]+>|\s+", " ", re.sub(r"[\u202f\xa0]", " ", str(y))).strip() for y in r] for r in out]
    for r, dit in zip(mots, ("aucune proposition", "une seule proposition", None)):
        if dit and (r[0] != dit or dit not in r[1] or "%" in r[0] + r[1] or "candidats des bacs professionnels" not in r[2] or "2026" not in r[3]):
            bad.append(("the count in words", r))
        if not dit and ("12" not in r[0] or "publié sur la fiche" not in r[2]):
            bad.append(("a printed rate stays printed", r))
    for f, a in (("vxVoieFigure", "ficheTxt(v.fiche)"), ("carteProfil", "ficheTxt(ch.fiche)"), ("profileRateTile", "isNum(pr.propositions)"), ("profileLead", "isNum(pr.propositions)"),
                 ("ficheAnswers", "isNum(pr.propositions)"), ("zoneAxisNote", "ficheTxt(s)"), ("carteZaxis", "f.zone_tous"), ("fillZoneTile", "if (target && target.hors_carte) {")):
        if a not in top(js, f):
            bad.append((f, "does not say it", a))
    if 'd.status === "hors_carte"' not in top(js, "loadPlanB"):
        bad.append("Plan B's card for a formation off the map")
    return bad


def ts7_reel(con, J, PB) -> tuple[list, str]:
    """Real warehouse: Plan B's target off the map; the measure the rule was chosen on, in plain SQL."""
    from suptracker import liste as LI
    bad, faux = [], []
    a = LI.absentes(con)
    d = J.doublette_key("MATHS", "PC")
    for c in sorted(a["codes"])[::max(1, len(a["codes"]) // 6)] if a.get("retirees") else []:
        for pool in (False, True):
            try:
                r = PB.plan_b(con, c, serie="bg", dkey=d, mention="ab", pool=pool)
            except LookupError:
                continue
            if r["target"] and (r["status"] != "hors_carte" or r["target"]["zone"] is not None or r["target"]["hors_carte"] != a["carte_session"] or r["alternatives"]):
                bad.append((c, pool, r["status"], r["target"]["zone"]))
    # independent review: a diploma with no past figures (LPS, Bachelor Agro…) must answer too, in columns as the page asks
    from suptracker import carte as CA
    for nom in ("Licence Portail Santé (LPS)", "Bachelor Agro", "BUT"):
        z = CA.zones(con, nom, None, None, "ab", "bt", None, True)
        if not isinstance(CA.colonnes(z, "bt").get("tous") if CA.colonnes.__code__.co_argcount > 1 else CA.colonnes(z).get("tous"), list):
            bad.append((nom, "no answer in columns"))
    for b in ("bg", "bt", "bp"):
        n, avant, apres = con.execute("""WITH t AS (SELECT 100.0 * a.propositions / a.candidats y, 100.0 * p.propositions / p.candidats av, 100.0 * r.en_position / r.confirmes tous
            FROM core.fiche_profil a JOIN core.fiche_profil p ON p.cod_aff_form = a.cod_aff_form AND p.bac = a.bac AND p.annee = a.annee - 1
            JOIN core.rapport r ON r.cod_aff_form = a.cod_aff_form AND r.session = a.annee AND r.confirmes > 0
            WHERE a.annee = (SELECT max(session) + 1 FROM core.formation_year) AND a.bac = ? AND a.candidats >= 20 AND p.candidats >= 20 AND a.propositions IS NOT NULL AND p.propositions IS NOT NULL)
            SELECT count(*), avg((y < 70)::INT) FILTER (av >= 70), avg((y < 70)::INT) FILTER (av >= 70 AND tous >= 70) FROM t""", [b]).fetchone()
        faux.append(f"{b} {100 * avant:.0f} % -> {100 * apres:.0f} % ({n})")
        if n < 1000 or avant < 2 * apres:
            bad.append((b, "the rule no longer earns its place", avant, apres))
    return bad, "false sécurités: " + ", ".join(faux)


def ts8(js: str) -> list:
    """The words, and every place that prints the rate."""
    bad = []
    sv = lambda **k: json.dumps({"taux": 18.2, "session": 2026, **k})      # noqa: E731
    out = node(js, ["esc", "fmt", "pct", "nbspPct", "suivPeu", "tauxTousLigne", "tauxTousCell"],
               f"""[{sv(peu=11)}, {sv(peu=1)}, {sv()}, {sv(peu="<img>")}].map((v) => [suivPeu(v), tauxTousLigne(81, 2025, v), tauxTousCell(81, 2025, v)]).concat([[suivPeu(null), suivPeu(undefined), ""]])""",
               prelude='const isNum = (x) => typeof x === "number" && Number.isFinite(x);\n')
    for i, want in enumerate((" · 11 candidats seulement : chiffre fragile", " · 1 candidat seulement : chiffre fragile", "", "", "")):
        txt = [re.sub(r"[\u202f\xa0]", " ", t) for t in out[i]]
        if txt[0] != want or (want and not all(want in t for t in txt)) or (not want and any("fragile" in t or "<img>" in t for t in txt)):
            bad.append(("words", i, txt))
    for f, a in (("accesTile", "${suivPeu(sv)}</span></button>"), ("estimLeadTile", "${suivPeu(sv)}</span>"), ("carteFigures", "${nonSel}${suivPeu(f.taux_suivant)}"),
                 ("viewCompare", "suivPeu(f.taux_suivant)"), ("campagneCard", 'isNum(c.peu) ? " · moins de 20 candidats : chiffre fragile"')):
        if a not in top(js, f):
            bad.append((f, "prints the rate without the count"))
    if "tous candidats${suivPeu(f.taux_suivant)}</span>" not in js:
        bad.append("the card of a new formation")
    return bad


def ts8_reel(con, CA, RP, step: int = 25) -> tuple[list, str]:
    """Every formation under 20 candidates carries its count, and no other, from the counts themselves."""
    from suptracker import seo
    bad, latest = [], con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    n = dict(con.execute("SELECT cod_aff_form, confirmes FROM core.rapport WHERE session = ? AND confirmes > 0 AND en_position <= confirmes", [latest + 1]).fetchall())
    want = {c: k for c, k in n.items() if k < MIN}
    if not want or not {18, 19} & set(want.values()):
        bad.append("no thin formation to read")
    for nom, got in (("card", {c: x["taux"] for c, x in CA.suivants(con).items() if x["taux"]}), ("lists", RP.taux_suivants(con, sorted(n)))):
        if {c: x["peu"] for c, x in got.items() if "peu" in x} != {c: k for c, k in want.items() if c in got} or set(got) != set(n):
            bad.append((nom, "not the formations under 20 candidates"))
    old = [c for (c,) in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? ORDER BY 1", [latest]).fetchall() if c in n]
    vus = [c for c in old if c in want][::4] + [c for c in old if c not in want][::step * 20]
    for c in vus:
        x = RP.campagne_suivante(con, c, latest)
        if (x or {}).get("peu") != want.get(c):
            bad.append((c, "formation page", (x or {}).get("peu"), want.get(c)))
    for k, w in ((11, " · 11 candidats seulement : chiffre fragile"), (1, " · 1 candidat seulement : chiffre fragile"), (None, "")):
        if seo.suivant_peu({"peu": k} if k else {}) != w:
            bad.append(("the indexable page's words", k))
    page = Path(seo.__file__).read_text(encoding="utf-8")
    # the report's total is every candidate (nb_voe_pp), former terminale students and reorientations included: never « de terminale »
    if '"tous les candidats, phase principale" + suivant_peu(r["suivant"])' not in page or "tous les candidats de terminale" in page:
        bad.append("the indexable page does not say it")
    return bad, f"{len(want)} formations under {MIN} candidates of {len(n)}, {len(vus)} pages read"


MPY = [("rapports", "the thin rate printed bare", 'return {"peu": int(confirmes)} if', "return {} if"),
       ("rapports", "twenty candidates called fragile", "if confirmes and confirmes < SEUIL_LIGNE else {}", "if confirmes and confirmes <= SEUIL_LIGNE else {}"),
       ("rapports", "the formation page forgets it", '**peu(b["confirmes"]), ', ""),
       ("carte", "the search card forgets it", ', **RP.peu(n)}', "}"),
       ("rapports", "the next report not marked", 'rp["a_venir"] = True', "pass"),
       ("journey", "the same campaign read twice", "y, cods, out = int(latest) + 1,", "y, cods, out = int(latest),"),
       ("journey", "a total from fewer than 20", "if n >= PAIR_MIN_CONFIRMED and k <= n:", "if k <= n:"),
       ("journey", "a masked table summed", "HAVING count(confirmes) = count(*) AND count(en_position) = count(*)", "HAVING count(confirmes) > 0"),
       ("journey", "0 or 1 proposal skipped", "(taux IS NOT NULL OR propositions <= 1)", "taux IS NOT NULL"),
       ("journey", "the count of proposals lost", '**({"propositions": p} if t is None else {})}', "}"),
       ("journey", "a sécurité kept against the new rate", "or lu < seuil or tous", "or lu < 1000 or tous"),
       ("journey", "a cible lowered too", "or lu < seuil or tous", "or tous"),
       ("journey", "the profile's new figure set aside", '(pr and pr["session"] >= tous["session"])', "False"),
       ("journey", "our estimate not said", '"estime": bool(estime and not pr)', '"estime": False'),
       ("journey", "the threshold itself falls", 'tous["taux"] >= seuil', 'tous["taux"] > seuil'),
       ("journey", "a thin fiche", "y, serie, PO.MIN_CANDIDATS, cods]", "y, serie, 0, cods]"),
       ("journey", "the zone back on last year", "**rates_next(con, [r[0] for r in rows], latest, serie, dkey, voie)}", "}"),
       ("journey", "last year wins", "pub = {**orates, **prates, **rates_next(con, [r[0] for r in rows], latest, serie, dkey, voie)}",
        "pub = {**rates_next(con, [r[0] for r in rows], latest, serie, dkey, voie), **orates, **prates}"),
       ("voeux", "Mes voeux on last year", '"route": route(c), **suivant(c)}', '"route": route(c)}'),
       ("voeux", "an older fiche left beside", '{"rapport": None, "fiche": None,', '{"rapport": None,'),
       ("carte", "the card's year wrong", 'x["confirmes"], "session": y,', 'x["confirmes"], "session": y - 1,'),
       ("planb", "a zone for a formation off the map", 'if ab.get("retirees") and cod in absent:', "if False:"),
       ("rapports", "the page's fiche forgotten", 'fiche[bac] = {"taux": r["taux"],', 'fiche["x"] = {"taux": r["taux"],')]
MJS = [("the thin rate bare in the lists", '<div class="muted small tous-src">${esc(sv.session)}${suivPeu(sv)}</div>', '<div class="muted small tous-src">${esc(sv.session)}</div>'),
       ("the thin rate bare on the tile", '${nbspPct(pct(r.taux_acces_ens))}${suivPeu(sv)}</span></button>', '${nbspPct(pct(r.taux_acces_ens))}</span></button>'),
       ("« 1 candidats »", '(sv && isNum(sv.peu) ? ` · ${fmt(sv.peu)} candidat${sv.peu > 1 ? "s" : ""} seulement', '(sv && isNum(sv.peu) ? ` · ${fmt(sv.peu)} candidats seulement'),
       ("0 % instead of words", 'x && x.propositions === 0 ? "aucune proposition"', 'x && x.propositions === -1 ? "aucune proposition"'),
       ("one proposal as a rate", 'x && x.propositions === 1 ? "une seule proposition"', 'x && x.propositions === -1 ? "une seule proposition"'),
       ("the card silent on the rate read", "ctx.ok && f.zone_tous && f.taux_suivant", "false"),
       ("the figure left aside not said to be ours", 's.avant.estime ? ", estimation" : ""', '""'),
       ("« zone lue » on a formation without a zone", '["cible", "ambitieux", "hors_profil"].includes(f.zone) && tous', "!!f.zone && tous"),
       ("the zone tile silent off the map", "if (target && target.hors_carte) {", "if (false) {"),
       ("the next report said verified", " || rp.a_venir === true", ""),
       ("per-bac: the thin total", "isNum(x.taux) && x.n >= DBL_SEUIL", "isNum(x.taux)"),
       ("per-bac: undated", 'n: f.candidats, session: n.session, ...', "n: f.candidats, ..."),
       ("« estimation » back on the line", '<span class="muted">en ${esc(sv.session)}, ', '${estimTag("", false, true)} <span class="muted">en ${esc(sv.session)}, '),
       ("« estimation » back on the tile", '<span class="sum-note">tous candidats · officiel', '<span class="sum-note">${estimTag("", false, true)}, tous candidats · officiel'),
       ("who counted left out", "publiés par Parcoursup : le ministère", ": le ministère"),
       ("unescaped year", '<span class="muted">en ${esc(sv.session)}, ', '<span class="muted">en ${sv.session}, '),
       ("an estimate of the next campaign wins", 'if (!now || now.kind !== "publie"', "if (!now"),
       ("the older line wins on the card", "!suiv && ch.voies", "ch.voies"),
       ("the one-page list's official rate undated", "${esc(session)} (officiel) : ", "officiel : "),
       ("table on last year", "acces: bacsRecents(d)", "acces: d.bacs")]
FILES = {k: ROOT / "suptracker" / f"{k}.py" for k in ("journey", "voeux", "carte", "rapports", "planb")}


def patched(name: str, src: str):
    """The module `name` built from `src`, in memory only."""
    m = types.ModuleType(f"suptracker.{name}_ts")
    m.__package__, m.__file__ = "suptracker", str(FILES[name])
    sys.modules[m.__name__] = m
    try:
        exec(compile(src, str(FILES[name]), "exec"), m.__dict__)  # noqa: S102
    finally:
        del sys.modules[m.__name__]
    return m


FICHES = ROOT / "data" / "fiches" / "verification_2026.csv"


def ts6(con, CA) -> tuple[list, str]:
    """The counts printed on the live fiches against the rate the site serves. A formation the warehouse lost since is left out, and said."""
    rows = list(csv.DictReader(FICHES.open(encoding="utf-8")))
    served = CA.suivants(con)
    bad, n = [], 0
    for r in rows:
        got = (served.get(r["cod_aff_form"]) or {}).get("taux")
        if not got or got["session"] != int(r["annee"]):
            continue
        n += 1
        want = 100 * int(r["propositions"]) / int(r["candidats"])
        if abs(got["taux"] - want) > 0.3:                  # one candidate more or less on the fiche, never another formation's figures
            bad.append((r["cod_aff_form"], got["taux"], round(want, 1)))
    later = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0] >= 2026      # the ministry's own 2026 is then the figure
    if len(rows) < 290 or (n < 280 and not later):
        bad.append(("too few fiches compared", n, len(rows)))
    return bad, f"{n} fiches compared"


def run(db: Path, real: bool) -> list[dict]:
    src, js = {k: p.read_text(encoding="utf-8") for k, p in FILES.items()}, APP.read_text(encoding="utf-8")
    con = duckdb.connect(str(db), read_only=True) if real else None
    try:
        M = {k: patched(k, s) for k, s in src.items()}
        out = [{"check": k, "ok": not v, "detail": str(v[:3])} for k, v in (("TS1", ts1(M["journey"])), ("TS4", ts4(js)), ("TS7", ts7(js, M["journey"])), ("TS8", ts8(js)))]
        if real:
            for k, (bad, txt) in (("TS2", ts2(con, M["journey"])), ("TS3", ts3(con, M["voeux"], M["carte"], M["rapports"])), ("TS6", ts6(con, M["carte"])), ("TS8 real", ts8_reel(con, M["carte"], M["rapports"])),
                                 ("TS7 real", ts7_reel(con, M["journey"], M["planb"]))):
                out.append({"check": k, "ok": not bad, "detail": f"{txt}; {bad[:3]}"})
        missed, n = [], 0
        for mod, name, a, b in MPY:
            if src[mod].count(a) != 1:
                missed.append((name, f"anchor ×{src[mod].count(a)}"))
                continue
            if not real and (mod != "journey" or "last year" in name):
                continue                                       # only the real rows exercise these lines
            n += 1
            try:
                m = patched(mod, src[mod].replace(a, b))
                caught = bool(ts7_reel(con, M["journey"], m)[0]) if mod == "planb" else (bool(ts1(m)) or bool(ts7(js, m)) or (real and bool(ts2(con, m, 90)[0]))) if mod == "journey" else bool(ts3(con, *[m if k == mod else M[k] for k in ("voeux", "carte", "rapports")], 400)[0]) or bool(
                    ts8_reel(con, *[m if k == mod else M[k] for k in ("carte", "rapports")])[0])
            except Exception:  # noqa: BLE001 - a crash is a catch
                caught = True
            if not caught:
                missed.append((name, "missed"))
        for name, a, b in MJS:
            n += 1
            if js.count(a) != 1:
                missed.append((name, f"anchor ×{js.count(a)}"))
            elif not (ts4(js.replace(a, b)) or ts7(js.replace(a, b)) or ts8(js.replace(a, b))):
                missed.append((name, "missed"))
        out.append({"check": "TS5 mutants", "ok": not missed, "detail": f"{n} tried, missed {missed}"})
        return out
    finally:
        if con:
            con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = ap.parse_args()
    res = run(a.db, a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
