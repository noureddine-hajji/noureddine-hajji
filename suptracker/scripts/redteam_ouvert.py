"""Red team of « Accès très ouvert » (owner, 2026-12-26, audit 12: « Accès très ouvert (Recommended) », « filet bac général seulement »).

A non-selective licence of the student's own secteur whose rate PUBLISHED for the profile reaches 90 %, over at least 20 candidates, reads
« Accès très ouvert » instead of « Hors-profil », « ambitieux » or « cible ». A sécurité stays a sécurité. In the reading of the list it is
a safety net for a bac général only, never a « sécurité solide ».

  OU1 server rule: re-derived on real rows of three bacs and several académies from the warehouse's own columns and the served rate; without
      an académie, or in another secteur, the zone is the one of before; the marker carries no reliability
  OU2 page twin: with an average, lire / relire read the server's marker; « Pourquoi cette zone ? » opens on it and says what decides
  OU3 the list: read_list and readList give the same reading of crafted lists; a net for a bac général only; never counted as solid
  OU4 the map: the light answer's `ouvertes` and the compact one's give, once the académie is compared in the page, stage 2's marker
  OU5 Plan B: a marked target asks for none; « Compléter ma liste » never proposes one as a sécurité
  OU6 wording: the numbers come from the rule, short sentences, the success said apart, never a chance
  OU7 the evidence: how many of these licences still called 70 % the next campaign, per bac (the reason for « bac général seulement »)
  OU8 mutation test: every seeded bug is caught
  OU9 the chart of « Où je me situe »: one closed shape per formation, side by side, whatever its zone (Codex, PR 353)

    python scripts/redteam_ouvert.py [--checks OU1,OU3] [--real]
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
import redteam_fiabilite as FB  # noqa: E402  (its Ctx: a mutated module is loaded in memory)
from redteam_audit8g import con, node  # noqa: E402

CHECKS: list = []
SEUIL, MIN_N, REMPLACE = 90.0, 20, ("cible", "ambitieux", "hors_profil")             # the owner's rule, typed here on purpose
IDF = {"Paris", "Créteil", "Versailles"}
PROFILS = (("bg", "HGGSP+SES", None, "sansmention"), ("bg", "MATHS+PC", None, "sansmention"), ("bt", None, None, "sansmention"), ("bp", None, None, "sansmention"))
VOEU = ("cod_aff_form", "zone", "uncertain", "large", "hesite", "small_cohort", "taux_zone", "taux_acces_ens", "taux_zone_source", "serie", "lec")
WHY = FB.PAGE + ("lectureOf", "parseMoyenne", "validMoyenne", "routeSolide", "ROUTE_SINON", "zoneWhyData")


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def meme_secteur(a, moi) -> bool:
    return bool(a) and bool(moi) and (moi == "Etranger" or a == moi or {a, moi} <= IDF)


def licences(k) -> dict:
    """{cod: (académie)} of the non-selective licences, from the warehouse's own columns."""
    return dict(k.execute("""SELECT cod_aff_form, acad_mies FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
        AND fili IN ('Licence', 'Licence_Las') AND select_form = 'formation non sélective'""").fetchall())


def rows(J, k, p, academie=None, cods=None, **kw) -> list:
    types = [r[0] for r in k.execute("SELECT DISTINCT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL ORDER BY 1").fetchall()]
    cods = cods or [r[0] for r in k.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
        AND (fili IN ('Licence', 'Licence_Las', 'PASS') OR hash(cod_aff_form) % 6 = 0)""").fetchall()]
    return J.stage2(k, p[1], p[3], types[0], academie, serie=p[0], voie=p[2], only=cods, types=[*types, J.SANS_TYPE], limit=40000,
                    villes=False, **kw)["formations"]


def attendu(f, lic) -> bool:
    """The licence's own part of the rule, from the served source of the rate."""
    s = f["taux_zone_source"]
    if f["cod_aff_form"] not in lic or not s or s["source"] == "tous":
        return False
    n = s["confirmes"] if s.get("confirmes") is not None else s.get("candidats") or 0
    return s["taux"] >= SEUIL and n >= MIN_N


def tout_bac(k, f) -> bool:
    """The whole bac général's own rate at the threshold, for the campaign the zone is read on: the fiche's row, else the report's total."""
    s = f["taux_zone_source"]
    if s["source"] in ("fiche", "rapport_bac"):
        return True
    r = k.execute("""SELECT p.taux FROM core.fiche_profil p WHERE p.cod_aff_form = ? AND p.annee = ? AND p.bac = 'bg' AND p.taux IS NOT NULL AND (p.concorde OR p.annee > (SELECT max(session) FROM core.formation_year))
        AND p.candidats >= 20 AND NOT EXISTS (SELECT 1 FROM core.formation_year m WHERE m.session = p.annee AND m.cod_aff_form = p.cod_aff_form AND m.prop_tot_bg = 0)""",
                  [f["cod_aff_form"], s["session"]]).fetchone()
    if r:
        return r[0] >= SEUIL
    from suptracker import carte as CA, config
    if s["session"] > config.YEARS[-1]:
        n, pos, trou = k.execute("""SELECT sum(confirmes), sum(en_position), count(*) FILTER (WHERE confirmes IS NULL OR en_position IS NULL) FROM core.rapport_doublette
            WHERE cod_aff_form = ? AND session = ? AND bac = 'bg'""", [f["cod_aff_form"], s["session"]]).fetchone()
        return bool(n and n >= MIN_N and not trou and pos <= n and 100 * pos / n >= SEUIL)
    b = ((CA.bac_lines(k).get(f["cod_aff_form"]) or {}).get("bacs") or {}).get("bg") if s["session"] == config.YEARS[-1] else None
    return bool(b and b.get("source") == "rapport" and not b.get("masque") and (b.get("taux") or 0) >= SEUIL and (b.get("n") or 0) >= MIN_N)


@check("OU1 server rule: re-derived on real rows; the zone of before without the student's secteur")
def ou1(c: FB.Ctx):
    J, k, bad, seen, bac, cites = c.mod("journey"), con(), [], {}, {}, 0
    if J.ZONE_RULES.get("ouvert_access") != SEUIL:
        bad.append(("threshold", J.ZONE_RULES.get("ouvert_access")))
    src = {"source": "fiche", "taux": 95.0, "candidats": 20}
    ok = ("Licence", "formation non sélective")
    for a, want in (((*ok, src), True), ((*ok, {**src, "taux": 90.0}), True), ((*ok, {**src, "taux": 89.9}), False), ((*ok, {**src, "candidats": 19}), False),
                    ((*ok, {**src, "source": "tous", "avant": {}}), False), ((*ok, None), False), (("Licence", "formation sélective", src), False),
                    (("PASS", "formation non sélective", src), False), (("Licence_Las", "formation non sélective", src), True), ((None, None, src), False),
                    ((*ok, {"source": "voie", "taux": 99.0, "confirmes": 20}), True), ((*ok, {"source": "voie", "taux": None, "confirmes": 200}), False)):
        if J.tres_ouvert(*a) is not want:
            bad.append(("rule", a))
    if k is None or bad:
        return not bad, f"rule only; problems {bad[:3]}"
    try:
        lic = licences(k)
        for p in PROFILS:
            avant = {f["cod_aff_form"]: f for f in rows(J, k, p)}
            if any(f["zone"] == "ouvert" for f in avant.values()):
                bad.append(("marked without an académie", p[0]))
            for ac in ("Lille", "Créteil"):
                for f in rows(J, k, p, ac):
                    b, o = avant[f["cod_aff_form"]], attendu(f, lic)
                    chez = meme_secteur(f["academie"], ac)
                    want = "ouvert" if o and chez and b["zone"] in REMPLACE else b["zone"]
                    if f["zone"] != want or bool(f["lec"]["ouv"]) != o or f["lec"]["chez"] != chez:
                        bad.append((p[0], ac, f["cod_aff_form"], f["zone"], want))
                    tb = o and p[0] == "bg" and tout_bac(k, f)
                    if f["lec"]["bac"] is not tb:
                        bad.append((p[0], f["cod_aff_form"], "the whole bac's rate", f["lec"]["bac"], tb))
                    if ("tout_bac" in (f["taux_zone_source"] or {})) and (tb or f["taux_zone_source"]["tout_bac"] >= SEUIL):
                        bad.append((f["cod_aff_form"], "a low rate quoted on a net"))
                    cites += "tout_bac" in (f["taux_zone_source"] or {})
                    if o and p[0] == "bg":
                        bac[tb] = bac.get(tb, 0) + 1
                    if want == "ouvert":
                        seen[(p[0], b["zone"])] = seen.get((p[0], b["zone"]), 0) + 1
                        if f["uncertain"] or f["hesite"] or f["large"] or f["fiabilite"] is not None:
                            bad.append(("a reliability on the marker", f["cod_aff_form"]))
    finally:
        k.close()
    vide = {s for s, _ in seen} != {"bg", "bt", "bp"}
    return not bad and not vide and len(bac) == 2 and cites > 0, f"{cites} low rates quoted; marked instead of: {seen}; whole bac at the threshold too {bac}; problems {bad[:3]}"


@check("OU2 page twin: the marker with an average, and « Pourquoi cette zone ? »")
def ou2(c: FB.Ctx):
    J, k = c.mod("journey"), con()
    if k is None:
        return True, "no warehouse"
    cases, want = [], []
    try:
        lic = list(licences(k))
        for p in ((*PROFILS[0][:3], "ab"), (*PROFILS[3][:3], "ab")):
            band = {f["cod_aff_form"]: f for f in rows(J, k, p, "Lille", lic)}
            for f in rows(J, k, p, "Lille", lic, moyenne=12.1):
                b = band[f["cod_aff_form"]]
                if b["home_academie"]:
                    cases.append({x: b[x] for x in VOEU})
                    want.append([f["zone"], f["uncertain"], f["fiabilite"], f["zone"] in ("ouvert", "cible", "ambitieux")])
    finally:
        k.close()
    out = node(c.js, WHY, "IN.map((b) => { const r = relire(b, 'ab', 12.1), w = zoneWhyData(b, null); return [r.zone, r.uncertain, r.fiabilite, w && w.zone === b.zone]; })", cases)
    bad = [(b["cod_aff_form"], w[:3], o[:3]) for b, w, o in zip(cases, want, out) if o[:3] != w[:3]]
    bad += [("why", b["cod_aff_form"], b["zone"]) for b, o in zip(cases, out) if b["zone"] in FB.ZS + ("ouvert",) and not o[3]]
    n, m = sum(w[0] == "ouvert" for w in want), sum(b["zone"] == "ouvert" for b in cases)
    return not bad and n > 0 and m > 0, f"{len(cases)} rows of the académie, {n} marked with the average, {m} without; problems {bad[:3]}"


def voeu(zone, serie="bg", ouv=True, chez=True, une=False, bac=True, **kw) -> dict:
    return {"status": "ok", "zone": zone, "serie": serie, "uncertain": False, "large": False, "small_cohort": False, "absente_carte": False,
            "lec": {"ouv": ouv, "chez": chez, "une": une, "bac": bac}, **kw}


LISTES = {      # name -> (list, nets, code expected about the safety)
    "a net for a bac général": ([voeu("ouvert"), voeu("ambitieux", ouv=False)], 1, "filet_ouvert"),
    "two nets": ([voeu("ouvert"), voeu("ouvert")], 2, "filet_ouvert"),
    "a bac techno keeps the alert": ([voeu("ouvert", "bt")], 0, "aucune_securite"),
    "a bac pro keeps the alert": ([voeu("ouvert", "bp")], 0, "aucune_securite"),
    "an unsure sécurité as open": ([voeu("securite", uncertain=True)], 1, "filet_ouvert"),
    "an unsure sécurité, not open": ([voeu("securite", uncertain=True, ouv=False)], 0, "aucune_securite"),
    "another secteur": ([voeu("securite", uncertain=True, chez=False)], 0, "aucune_securite"),
    "the campaign before was low": ([voeu("ouvert", une=True)], 0, "aucune_securite"),
    "open for the pair, not for the whole bac": ([voeu("ouvert", bac=False)], 0, "aucune_securite"),
    "a small cohort": ([voeu("ouvert", small_cohort=True)], 0, "aucune_securite"),
    "off the newest map": ([voeu("ouvert", absente_carte=True)], 0, "aucune_securite"),
    "a solid sécurité and a net": ([voeu("securite", ouv=False), voeu("ouvert")], 1, None),
    "nothing readable": ([{"status": "absente", "zone": None}, {"status": "ok", "zone": "ouvert", "serie": "bg", "lec": None}], 0, "aucune_securite"),
    "an empty list": ([], 0, None),
}


@check("OU3 the list: one reading in the server and the page; a net for a bac général only, never solid")
def ou3(c: FB.Ctx):
    V, bad = c.mod("voeux"), []
    page = node(c.js, ("VX_SITUATED", "readList"), "IN.map(readList)", [x[0] for x in LISTES.values()])
    for (nom, (vx, nets, code)), pg in zip(LISTES.items(), page):
        r = V.read_list(vx)
        codes = [m["code"] for m in r["messages"]]
        if pg != r:
            bad.append((nom, "page and server", {x for x in r if pg.get(x) != r[x]}))
        if r["filets"] != nets or [x for x in codes if x in ("filet_ouvert", "aucune_securite")] != ([code] if code else []):
            bad.append((nom, r["filets"], codes))
        if r["securite_sure"] != sum(v["zone"] == "securite" and not v["uncertain"] for v in vx if v.get("zone")):
            bad.append((nom, "counted as solid", r["securite_sure"]))
        if len(r["filets_codes"]) != r["filets"]:
            bad.append((nom, "codes of the nets", r["filets_codes"]))
        if "aucune_cible" in codes and r["zones"]["ouvert"]:
            bad.append((nom, "« aucun vœu cible » beside the marker"))
        if r["zones"]["ouvert"] != sum(v.get("zone") == "ouvert" for v in vx) or "equilibree" in codes and not r["securite_sure"]:
            bad.append((nom, r["zones"], codes))
    r = V.read_list([voeu("ouvert")] * 3 + [voeu("ambitieux", ouv=False)] * 2)
    if "majorite_ambitieuse" in [m["code"] for m in r["messages"]] or r["situes"] != 5:
        bad.append(("the marker is situated, never ambitious", r))
    # what the page does of it: the suggestions stay open and the site's own count says no solid sécurité
    for bout in ("if (!L.securite_sure && d.voeux.length) {", 'track("liste", { sure: L.securite_sure > 0 });', "securite: verifSecurite(L), tache: () => tacheAire(L, d.voeux, vxProfile(prof)) });",
                 'm.niveau === "warn" || m.code === "aucune_securite" || m.code === "filet_ouvert")'):
        if bout not in c.js:
            bad.append(("page", bout))
    return not bad, f"{len(LISTES)} lists read twice; problems {bad[:3]}"


@check("OU4 the map: light and compact answers, the académie compared in the page")
def ou4(c: FB.Ctx):
    J, CA, k, bad, n = c.mod("journey"), c.mod("carte"), con(), [], 0
    line = next((x for x in c.js.splitlines() if "ouvertes.has(f.cod_aff_form)" in x), "")
    if k is None:
        return bool(line), "no warehouse"
    try:
        lic = licences(k)
        for p in (PROFILS[0], PROFILS[3]):
            a = CA.zones(k, CA.TOUS, None, p[1], p[3], p[0], codes=list(lic))
            z = CA.zones(k, CA.TOUS, None, p[1], p[3], p[0], codes=list(lic), lecture=True)
            col = CA.colonnes(z)
            fs = [{"cod_aff_form": x, "academie": ac, "zone": a["zones"].get(x), "uncertain": x in a["incertaines"], "hesite": x in a["hesitantes"]} for x, ac in lic.items()]
            js = ("""(() => { const ok = true, out = [], Z = lecturesDe(IN.col), R = Object.entries(Z.lectures).filter(([, x]) => x.lec.ouv).map(([q]) => q).sort();
              for (const moi of ["Lille", "Versailles", "", "Etranger"]) { const VP = { academie: moi }, ouvertes = new Set(IN.ouvertes);
                out.push(IN.fs.map((f0) => { const f = { ...f0 }; """ + line + """ return f; }).filter((f) => f.zone === "ouvert" ).map((f) => [f.cod_aff_form, f.uncertain, f.hesite])); }
              return [out, R, Object.entries(Z.lectures).filter(([, x]) => x.lec.bac).map(([q]) => q).sort(), carteZonesLocal({ ...Z }, { serie: IN.serie, mention: "ab", moyenne: 12.1 }).ouvertes, Object.values(Z.lectures).some((x) => x.lec.chez)]; })()""")
            got, raws, bacs, moy, chez = node(c.js, ("LEC_DRAPEAUX", "lecturesDe", "IDF_ACADS", "ailleurs", *(x for x in FB.PAGE if x != "relire"), "lectureOf", "parseMoyenne",
                                               "validMoyenne", "vxProfile", "bandParam", "localAverage", "MENTION_CODES", "bandOf", "carteZonesLocal"), js,
                                    {"col": {k2: col[k2] for k2 in col}, "ouvertes": a["ouvertes"], "fs": fs, "serie": p[0]})
            for moi, g in zip(("Lille", "Versailles", None, "Etranger"), got):
                want = {f["cod_aff_form"] for f in rows(J, k, p, moi, list(lic)) if f["zone"] == "ouvert" and f["cod_aff_form"] in a["zones"]}
                n += len(want)
                if {x[0] for x in g} != want or any(x[1] or x[2] for x in g):
                    bad.append((p[0], moi, len(g), len(want)))
            if chez or a["ouvertes"] != z["ouvertes"] or raws != sorted(x for x, r in z["lectures"].items() if r["lec"]["ouv"]) \
                    or bacs != sorted(x for x, r in z["lectures"].items() if r["lec"]["bac"]):
                bad.append((p[0], "compact answer", len(raws), chez))
            if not set(moy) <= set(raws):
                bad.append((p[0], "with an average", len(moy)))
    finally:
        k.close()
    return not bad and n > 0, f"{n} markers of the map equal to stage 2's; problems {bad[:3]}"


@check("OU5 Plan B asks for none on a marked target; « Compléter » proposes sécurités only")
def ou5(c: FB.Ctx):
    J, PB, V, k, bad = c.mod("journey"), c.mod("planb"), c.mod("voeux"), con(), []
    rang = node(c.js, ("ZONE_RANK",), "ZONE_RANK")
    if rang != PB.ZONE_RANK or not PB.ZONE_RANK["cible"] < PB.ZONE_RANK["ouvert"] < PB.ZONE_RANK["securite"]:
        bad.append(("rank", rang, PB.ZONE_RANK))
    if node(c.js, ("OUVERT_DEJA",), "OUVERT_DEJA") != PB.OUVERT_DEJA:
        bad.append("two sentences")
    if 'if (t.zone === "ouvert") return { ...head, status: "deja_accessible"' not in c.js:
        bad.append("page Plan B")
    if k is None:
        return not bad, f"no warehouse; {bad}"
    try:
        p = PROFILS[0]
        cods = [f["cod_aff_form"] for f in rows(J, k, p, "Lille", list(licences(k))) if f["zone"] == "ouvert" and f["lec"]["bac"] and not f["lec"]["une"] and not f["small_cohort"]
                and not (V.evaluate(k, [f["cod_aff_form"]], serie=p[0], dkey=p[1], mention=p[3], academie="Lille")["voeux"][0].get("hors_carte"))][:6]
        for cod in cods[:4]:
            d = PB.plan_b(k, cod, serie=p[0], dkey=p[1], mention=p[3], academie="Lille")
            if d["status"] != "deja_accessible" or d["alternatives"] or d["target"]["zone"] != "ouvert":
                bad.append((cod, d["status"]))
        d = V.completer(k, cods[:4], serie=p[0], dkey=p[1], mention=p[3], academie="Lille")
        props = [x for fl in d.get("filieres", []) for x in fl["formations"]]
        if d["needed"] is not True:
            bad.append("a list of nets asks for no sécurité any more")
        if any(x["zone"] != "securite" for x in props):
            bad.append(("completer", [x["zone"] for x in props]))
    finally:
        k.close()
    return not bad and len(cods) > 0, f"{len(cods)} marked near Lille, {len(props)} suggestions; problems {bad[:3]}"


@check("OU6 wording: numbers from the rule, short sentences, the success apart, never a chance")
def ou6(c: FB.Ctx):
    from suptracker import glossary as GL
    bad = []
    noms = ("esc", "fmt", "isNum", "ZONE_RULES", "ZONE_BAC_NOM", "zonePublie", "zonePublieTxt", "zwNum", "pc1", "OUVERT_REUSSITE", "SMALL_COHORT", "SMALL_COHORT_TXT", "ouvertHors", "ouvertWhy", "filetTxt", "zoneHelp", "ZONE_TAUX")
    x = {"taux": 95.2, "share": 0.012, "avg": False, "src": {"source": "fiche", "taux": 95.2, "session": 2026}, "une": False, "bac": True, "small": False}
    ov = lambda cod, zone="ouvert", paid=False: {"cod_aff_form": cod, "zone": zone, "paid": paid}  # noqa: E731
    f = [[{"filets": 1, "filets_codes": ["1"], "zones": {"ouvert": 1}}, [ov("1", paid=True)]],
         [{"filets": 3, "filets_codes": ["1", "2", "3"], "zones": {"ouvert": 4}}, [ov("1", paid=True), ov("2", paid=True), ov("3", "securite"), ov("4"), ov("5", paid=True)]]]
    bg, bt, une, f1, f2, aide, seuil, hostile, paire, petit, cite = node(c.js, noms, "[ouvertWhy({ ...IN.x, serie: 'bg' }), ouvertWhy({ ...IN.x, serie: 'bt' }), ouvertWhy({ ...IN.x, serie: 'bg', une: true }), filetTxt(...IN.f[0]), filetTxt(...IN.f[1]),"
                                              " zoneHelp('ouvert', 'bg'), ouvertWhy({ ...IN.x, serie: 'bg', taux: 89.96 }), ouvertWhy({ ...IN.x, serie: 'bg', src: { source: 'paire', session: '<img src=x>' } }),"
                                              " ouvertWhy({ ...IN.x, serie: 'bg', bac: false }), ouvertWhy({ ...IN.x, serie: 'bg', small: true }), ouvertWhy({ ...IN.x, serie: 'bg', bac: false, src: { ...IN.x.src, tout_bac: 63.9 } })]", {"x": x, "f": f})
    plat = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h.replace("</li>", ". ").replace("</strong>", ". ")))  # noqa: E731
    for t in (bg, bt, une, f1, f2, aide, paire, petit, cite):
        t = plat(t)
        if re.search(r"chances? d'admission|probabilit|garanti|\btu\b|\bton\b", t):
            bad.append(("a chance", t))
        bad += [("long", s) for s in re.split(r"[.!?:] ", t) if len(s.split()) > 30]
    if "compte comme un filet de sécurité, mais pas comme une sécurité solide" not in bg or "ne suffit pas comme filet" not in bt or "ne compte pas comme filet" not in une:
        bad.append("the net is not said right")
    if any("première année" not in t for t in (bg, bt, f1, f2, aide)) or any("professeur principal" not in t for t in (bg, bt, f1, f2)):
        bad.append("the success is not said")
    if f"{SEUIL:.0f} % ou plus" not in plat(bg) or f"{SEUIL:.0f} %" not in aide or "95,2 %" not in bg or "Pas de vœu de sécurité solide" not in f1:
        bad.append(("figures", aide))
    if "90 %</strong>" in seuil or "<img" in hostile:
        bad.append("a rate rounded over the threshold, or an unescaped source")
    # each reason is the real one, and the « oui, si » is said
    if "son taux sur tout le bac général n&#39;est pas publié" not in paire or "son taux était de 63 % en 2026, sous 90 %" not in cite or "le taux de votre bac y était sous 70 %" not in une or "finalement entrés" not in petit or GL.OUI_SI not in bg:
        bad.append(("the reason", paire[-400:]))
    # a list whose open licences are no net says why; a list read without the académie says what is missing, on the row too
    L0, vs = {"zones": {"ouvert": 2}, "filets_codes": ["1"]}, [{**voeu("ouvert", sr), "cod_aff_form": "9"} for sr in ("bt", "bg")]
    pas = node(c.js, ("esc", "fmt", "isNum", "ouvertSiSecteur", "filetSiSecteur", "filetTag", "ouvertPasFilet", "ZONE_RULES", "SMALL_COHORT", "SMALL_COHORT_TXT", "ouvertHors", "planbHors"), "[ouvertPasFilet(IN.L, [IN.v[0]]), ouvertPasFilet(IN.L, [IN.v[1]]), ouvertPasFilet(IN.L, [IN.v[0]], true), ouvertPasFilet({ zones: {} }, []),"
               " filetTag(IN.v[1], IN.L), filetTag({ ...IN.v[1], cod_aff_form: '1' }, IN.L), filetTag(IN.s, IN.L, true), filetTag(IN.s, IN.L),"
               " filetTag(IN.f, IN.L, true), filetTag({ ...IN.f, serie: 'bt' }, IN.L, true), planbHors(IN.v[1]), planbHors({ lec: { bac: false } })]",
               {"L": L0, "v": vs, "s": voeu("cible", chez=False), "f": voeu("securite", chez=False, uncertain=True)})
    if "Pour votre bac" not in pas[0] or "ne comptent pas comme filet" not in pas[1] or "Pour ce bac" not in pas[2] or pas[3] or "Ne compte pas comme filet" not in pas[4] or pas[5] or "si l'élève vit dans ce secteur" not in pas[6] or pas[7] or "Peut servir de filet" not in pas[8] or pas[9] or pas[10] or "ne compte pourtant pas" not in pas[11]:
        bad.append(("no net, unsaid", pas))
    for bout, k_ in (("ouvertPasFilet(L, vx", 2),      # sprint 13.1: one fold for the two wordings of Mes vœux, one list to share
                     ("filetTag(v, L)", 1), ("filetTag(v, L, !prof.academie)", 1), ("filetTag(v, d.lecture, true)", 1), ("ouvertSiSecteur(v) || filetSiSecteur(v)", 1), ("planbHors(d.target)", 1), ('id="sum-acad"', 1),
                     ("les mêmes zones que vous", 0), ("Pour votre bac, cela ne suffit pas comme filet", 1), ("ou de vos deux spécialités. Ce ne sont pas", 0)):
        if c.js.count(bout) - (bout == "ouvertPasFilet(L, vx" and 1) != k_:
            bad.append(("page", bout, c.js.count(bout)))
    # the sentence and the tiles tell the same numbers: what is shown as a sécurité, what is paid, what is left out
    if "mais 1 licence à l'accès très ouvert sert de filet. Elle est dans un établissement privé payant." not in f1 or "Une autre" in f1:
        bad.append(("one net", f1))
    if "3 licences à l'accès très ouvert servent de filet. Parmi elles : 1 affichée « Vœu de sécurité », 2 dans un établissement privé payant. 2 autres ne comptent pas : c'est écrit à côté de leur zone." not in f2:
        bad.append(("three nets", f2))
    sans = node(c.js, ("fmt", "vxSansAcad"), "[vxSansAcad(IN, {}), vxSansAcad(IN, { academie: 'Lille' }), vxSansAcad([], null)]",
                [voeu("cible", chez=False), voeu("hors_profil", chez=False), voeu("securite"), voeu("cible", ouv=False), {"zone": None}])
    if "Pour 2 licences de votre liste" not in sans[0] or sans[1:] != ["", ""] or "vxSansAcad(d.voeux, prof)" not in c.js:
        bad.append(("no académie", sans))
    if "elle les classe et les appelle dans l'ordre" not in bg or "comme dans sa liste" in c.js or "Son académie n'est pas dans le lien" not in c.js:
        bad.append("a promise, or a shared list said to be the student's own")
    if 'id="sum-ouvert"' not in c.js:
        bad.append("L'essentiel says nothing of the success")
    return not bad, f"6 texts; problems {bad[:3]}"


@check("OU7 the evidence: the next campaign of these licences, per bac")
def ou7(c: FB.Ctx):
    k = con()
    if k is None:
        return True, "no warehouse"
    try:
        out, bad = {}, []
        for bac in ("bg", "bt", "bp"):
            rs = [r[0] for r in k.execute("""SELECT b.taux FROM core.fiche_profil a JOIN core.fiche_profil b ON b.cod_aff_form = a.cod_aff_form AND b.bac = a.bac AND b.annee = a.annee + 1
                JOIN core.formation_year m ON m.cod_aff_form = a.cod_aff_form AND m.session = a.annee
                WHERE a.bac = ? AND a.taux >= 90 AND a.candidats >= 20 AND b.taux IS NOT NULL AND b.candidats >= 20
                  AND m.fili IN ('Licence', 'Licence_Las') AND m.select_form = 'formation non sélective'""", [bac]).fetchall()]
            out[bac] = (len(rs), round(100 * sum(t >= 70 for t in rs) / len(rs), 1) if rs else None)
        # read on the pair while the whole bac was under the threshold: held far less often, the reason of `lec.bac`
        q = """SELECT count(*), avg((b.taux >= 70)::INT) * 100 FROM core.fiche_profil a JOIN core.fiche_profil b ON b.cod_aff_form = a.cod_aff_form AND b.bac = a.bac AND b.annee = a.annee + 1
            JOIN core.formation_year m ON m.cod_aff_form = a.cod_aff_form AND m.session = a.annee WHERE a.bac = 'bg' AND a.taux >= 70 AND a.taux < 90 AND a.candidats >= 20 AND b.taux IS NOT NULL
            AND b.candidats >= 20 AND m.fili IN ('Licence', 'Licence_Las') AND m.select_form = 'formation non sélective'"""
        n0, tenu = k.execute(q).fetchone()
        out["bg, 70 to 89 %"] = (n0, round(tenu, 1) if n0 else None)
        if n0 and tenu > 80:
            bad.append("the whole bac's 90 % protects no one any more")
        if out["bg"][1] is not None and (out["bg"][1] < 94 or max(out["bt"][1] or 0, out["bp"][1] or 0) > 92):
            bad.append("the choice « bac général seulement » is to be looked at again")
        return not bad, f"(licences, % still at 70 % or more) {out}; {bad}"
    finally:
        k.close()


@check("OU9 the chart: one closed shape per formation, side by side, whatever its zone")
def ou9(c: FB.Ctx):
    import xml.etree.ElementTree as ET
    import redteam_situe_noms as SN                                                      # what the label of a point reads (sprint 12.1)
    zs = ("ouvert", "securite", "cible", "ambitieux", "hors_profil", "indetermine", "non_ouvert", "ouvert", "cible")
    pts = [{"cod_aff_form": str(i), "etablissement": "Université d'É & <b>", "filiere": "Licence", "zone": z, "uncertain": False, "taux_acces_ens": 95.0,
            "taux_zone": 95.0, "cdf": 0.2 + i / 20, "spos": None, "serie": "bg", "home_academie": i % 2 == 0} for i, z in enumerate(zs)]
    names = [n for n in FB.PAGE] + ["scatter", "zoneShape", "ZONE_FILLED", "SERIE_SHORT", "pos", "pc1", "zonePublie", "ficheTxt", *SN.SOCLE, *SN.FONCTIONS]
    svg = node(c.js, list(dict.fromkeys(names)), """(() => { Object.assign(globalThis, { store: { get: () => ({}) }, vxProfile: () => ({ moyenne: null }),
        JV: { zone_rules: ZONE_RULES }, setTimeout: () => 0 }); return scatter(IN, () => 0, situeMemes(IN)); })()""", pts)
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as e:
        return False, f"the drawing is not well formed: {e}"
    got = [e.get("data-i") for e in root if e.get("data-i") is not None]                                # direct children only: none inside another
    forme = {"ouvert": "path", "ambitieux": "path", "cible": "rect"}
    bad = [(z, e.tag) for z, e in zip(zs, [e for e in root if e.get("data-i") is not None]) if e.tag != forme.get(z, "circle") or len(e) != 1]
    return got == [str(i) for i in range(len(zs))] and not bad, f"{len(got)}/{len(zs)} shapes side by side; {bad}"


J_, A_, V_, C_, P_ = "journey", "js", "voeux", "carte", "planb"
MUTANTS = [
    ("a lower threshold", J_, '"ouvert_access": 90.0', '"ouvert_access": 85.0', "OU1"),
    ("90 % itself refused", J_, 'lu["taux"] >= ZONE_RULES["ouvert_access"]', 'lu["taux"] > ZONE_RULES["ouvert_access"]', "OU1"),
    ("a handful of candidates", J_, "and (n or 0) >= PAIR_MIN_CONFIRMED", "", "OU1"),
    ("the all-candidates rate read", J_, ' or lu.get("source") == "tous":', ":", "OU1"),
    ("a selective licence", J_, ' or select_form != "formation non sélective"', "", "OU1"),
    ("PASS too", J_, 'OUVERT_FILI = ("Licence", "Licence_Las")', 'OUVERT_FILI = ("Licence", "Licence_Las", "PASS")', "OU1"),
    ("another secteur marked", J_, 'if x["lec"]["ouv"] and x["lec"]["chez"] and', 'if x["lec"]["ouv"] and', "OU1"),
    ("a sécurité replaced", J_, 'OUVERT_REMPLACE = ("cible",', 'OUVERT_REMPLACE = ("securite", "cible",', "OU1"),
    ("a cible left", J_, 'OUVERT_REMPLACE = ("cible",', "OUVERT_REMPLACE = (", "OU1"),
    ("a reliability on the marker", J_, 'RELIABILITY_ZONES = (', 'RELIABILITY_ZONES = ("ouvert", ', "OU1"),
    ("a shape of the chart closed as another", A_, '}</title></${tag}>', '}</title></${f.zone === "cible" ? "rect" : f.zone === "ambitieux" ? "path" : "circle"}>', "OU9"),
    ("the page forgets it with an average", A_, 'zone = "ouvert"; uncertain = false; }\n  const large', '}\n  const large', "OU2"),
    ("the page forgets the secteur", A_, 'if (L.ouv && L.chez && ["cible"', 'if (L.ouv && ["cible"', "OU4x"),
    ("« Pourquoi » never opens on it", A_, 'if (f.zone === "ouvert") return L.ouv', 'if (f.zone === "zz") return L.ouv', "OU2"),
    ("a net for every bac (server)", V_, 'v.get("serie") == "bg" and v.get("zone") in', 'v.get("zone") in', "OU3"),
    ("a net for every bac (page)", A_, 'v.serie === "bg" && (v.zone === "ouvert"', '(v.zone === "ouvert"', "OU3"),
    ("counted as solid (server)", V_, 'if v.get("zone") == "securite" and not v.get("uncertain")', 'if v.get("zone") in ("securite", "ouvert") and not v.get("uncertain")', "OU3"),
    ("counted as solid (page)", A_, 'v.zone === "securite" && !v.uncertain && !v.small_cohort && !v.absente_carte);', '(v.zone === "securite" || v.zone === "ouvert") && !v.uncertain && !v.small_cohort && !v.absente_carte);', "OU3"),
    ("the campaign before forgotten", V_, 'and not L.get("une") ', "", "OU3"),
    ("a net on two specialties alone (server)", V_, ' and L.get("bac")', "", "OU3"),
    ("a net on two specialties alone (page)", A_, "v.lec.chez && v.lec.bac && ", "v.lec.chez && ", "OU3"),
    ("the whole bac read at 70 %", J_, '0) >= ZONE_RULES["ouvert_access"])', '0) >= ZONE_RULES["securite_access"])', "OU1"),
    ("the low rate not quoted", J_, '"tout_bac": confirme[', '"tout_bac_": confirme[', "OU1"),
    ("a shared net unsaid", A_, "sansAcad && filetSiSecteur(v) ?", "false ?", "OU6"),
    ("the new campaign's fiche never read", J_, 'rates_next(con, cs, latest, "bg", None, None) if y > latest else ', "", "OU1"),
    ("the whole bac never asked", J_, 'or confirme.get(x["cod_aff_form"], 0) >= ZONE_RULES["ouvert_access"])', "or True)", "OU1"),
    ("the whole bac's bit shifted", A_, "bac: !!(f & 128)", "bac: !!(f & 64)", "OU4"),
    ("a wrong reason", A_, ": !x.bac ? (x.src", ": x.bac ? (x.src", "OU6"),
    ("the row says nothing", A_, "v && v.zone === \"ouvert\" && !(L.filets_codes", "v && v.zone === \"zz\" && !(L.filets_codes", "OU6"),
    ("a small cohort is a net", V_, 'and not v.get("small_cohort") and not v.get("absente_carte"))', 'and not v.get("absente_carte"))', "OU3"),
    ("the suggestions close", A_, "if (!L.securite_sure && d.voeux.length) {", 'if (L.messages.some((m) => m.code === "aucune_securite")) {', "OU3"),
    ("the count says solid", A_, 'track("liste", { sure: L.securite_sure > 0 });', 'track("liste", { sure: !L.messages.some((m) => m.code === "aucune_securite") });', "OU3"),
    ("the net hidden in the folded lines", A_, ' || m.code === "filet_ouvert"), info', "), info", "OU3"),
    ("the map marks every secteur", A_, "&& VP.academie && !ailleurs(f.academie, VP.academie)) { f.zone", ") { f.zone", "OU4"),
    ("the map's light list lost", C_, 'if f["lec"]["ouv"] and f["zone"] in J.OUVERT_REMPLACE:', "if False:", "OU4"),
    ("the compact answer shifted", A_, "ouv: !!(f & 64)", "ouv: !!(f & 32)", "OU4"),
    ("a Plan B for a marked target", P_, 'if target["zone"] == "ouvert":', 'if target["zone"] == "zz":', "OU5"),
    ("a net closes the search", V_, 'else bool(ev["voeux"]) and not ev["lecture"]["securite_sure"]', 'else any(m["code"] == "aucune_securite" for m in ev["lecture"]["messages"])', "OU5"),
    ("above the sécurité", A_, "ouvert: 3, securite: 4", "ouvert: 4, securite: 3", "OU5"),
    ("the net said to every bac", A_, 'const filet = x.serie !== "bg" ?', 'const filet = x.serie === "zz" ?', "OU6"),
    ("the success forgotten", A_, "ce repère ne dit rien de la première année. Parlez-en", "voilà. Parlez-en", "OU6"),
    ("the fees left unsaid", A_, "v.paid === true || v.payant === true).length;\n  const hors", "false).length;\n  const hors", "OU6"),
    ("the ones left out unsaid", A_, "const hors = (L.zones.ouvert || 0) - (n - sec)", "const hors = 0 * (n - sec)", "OU6"),
    ("the académie never asked for", A_, 'return n ? `<p class="small vx-acad">', 'return n < 0 ? `<p class="small vx-acad">', "OU6"),
    ("« aucun vœu cible » beside the marker", V_, 'and not n["cible"] and not n["ouvert"]:', 'and not n["cible"]:', "OU3"),
    ("the source unescaped", A_, "(${esc(src)})</span><div class=\"small\">${seuil}", "(${src})</span><div class=\"small\">${seuil}", "OU6"),
]


@check("OU8 mutation test: every seeded bug is caught")
def ou8(c: FB.Ctx):
    par = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed = []
    for nom, where, a, b, code in MUTANTS:
        src = getattr(c, where)
        if src.count(a) != 1:
            missed.append(f"{nom} (anchor {src.count(a)})")
            continue
        m = FB.Ctx(**{where: src.replace(a, b)})
        try:
            ok = secteur_page(m) if code == "OU4x" else par[code](m)[0]
        except Exception:                      # noqa: BLE001 - a mutant that breaks the code is caught
            ok = False
        if ok:
            missed.append(nom)
    return not missed, f"{len(MUTANTS) - len(missed)}/{len(MUTANTS)} caught; missed {missed}"


def secteur_page(c: FB.Ctx) -> bool:
    """A licence open to everyone, read by the page for a student of another secteur: the zone of before."""
    lec = {"n": 1000, "kt": 5, "kb": 5, "s": [], "ferme": False, "rare": False, "une": False, "route": False, "spe": False, "sect": False, "ouv": True, "chez": False, "fragile": False}
    a, b = node(c.js, FB.PAGE, "[lire(IN, 97, null, null, true).zone, lire({ ...IN, chez: true }, 97, null, null, true).zone]", lec)
    return (a, b) == ("hors_profil", "ouvert")


def run(only: set | None = None, **over) -> list:
    c, out = FB.Ctx(**over), []
    for fn in CHECKS:
        if only and fn.check_name.split()[0] not in only:
            continue
        t0 = time.time()
        try:
            ok, detail = fn(c)
        except Exception as e:                 # noqa: BLE001
            ok, detail = False, f"{type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail, "s": round(time.time() - t0, 1)})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--checks")
    ap.add_argument("--real", action="store_true", help="kept for the common call: the checks read the warehouse when it is there")
    a = ap.parse_args()
    res = run(set(a.checks.split(",")) if a.checks else None)
    for r in res:
        print(f"{'PASS' if r['ok'] else 'FAIL'} {r['check']} — {r['detail']} ({r['s']} s)")
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
