"""Red team of the audit 8 sixth pass (owner, 2026-12-15: « Ok » to lot H and its two decisions).

    python scripts/redteam_audit8f.py [--checks AF1,AF9]

  AF1 decision 1: the reserved places of a bac pro in BTS and a bac techno in BUT are QUOTED from the Parcoursup fiches' own
      sentence (PLACES_PRIO), with the link to a fiche of the list (a parcoursup.fr address), never for a bac général or a list
      without such a vœu; said in the « aucune sécurité » alert of Mes vœux, the one-page and shared lists, and Compléter
  AF2 decision 2: a bac techno / pro sécurité is uncertain unless the previous campaign's route access also reached the sécurité
      threshold (journey._prev_route_ok, lec.une): the rate its fiche published, our estimate only without one (sprint 12); the page's twin (lire, zoneWhyData) reads the same flag and says why;
      on the real warehouse no « sure » techno / pro sécurité has lec.une
  AF3 one name per figure: the official rate as the profile's figure is « Taux d'accès officiel » on L'essentiel, never repeated
      under it; hors-profil has an uncertain name; the small-cohort note only on reading zones
  AF4 the bac-sans-mention « why » is printed under the alert of the one-page and shared lists (vxSansMentionNote with the list's
      profile)
  AF5 « Avant de confirmer »: once the next campaign's map is open (official calendar), the older map's check is « à vérifier »
  AF6 search: the profile's académie before the share of typed words when no place is typed; a stored place or words fit the map
      on a fresh page; adult words point to the help page; adults get the adult reading help
  AF7 Compléter reads a double licence under each discipline its name gives (« Double licence - A / B - »)
  AF8 privacy and adults: the outbound click sends no formation code and the privacy page names it; an adult's Mes vœux gets one
      factual line from published shares; « sans objet » steps are said apart; the one-page caption says « candidats » outside
      terminale and prints the next step once; focus back after « Ajouter à mes vœux »; job page badges wrap
  AF9 mutation test: every seeded bug is caught by the check it targets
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
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402  (lot 1, PR 9: Node programs through a file)

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
DB = ROOT / "data" / "suptracker.duckdb"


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
        self.search = over.get("search", (PKG / "search.py").read_text())
        self.api = over.get("api", apitext.API.read_text())
        self.tension = over.get("tension", (PKG / "tension.py").read_text())
        self.kit = over.get("kit", (PKG / "kit.py").read_text())
        self.voeux = over.get("voeux", (PKG / "voeux.py").read_text())
        self.liste = over.get("liste", (PKG / "liste.py").read_text())
        self.legal = over.get("legal", (PKG / "legal.py").read_text())
        self.css = over.get("css", (STATIC / "style.css").read_text())

    def mod(self, name: str):
        """The package module, or (a mutant) the module built from the text held here."""
        import importlib
        import types
        real = importlib.import_module(f"suptracker.{name}")
        src = getattr(self, name)
        if src == apitext.chemin(PKG / f"{name}.py").read_text():
            return real
        m = types.ModuleType(f"suptracker._mut_{name}")
        m.__package__ = "suptracker"
        sys.modules[m.__name__] = m
        try:
            exec(compile(src, f"<mutant {name}>", "exec"), m.__dict__)  # noqa: S102 - our own source, one edit seeded
        finally:
            sys.modules.pop(m.__name__, None)
        return m


def top(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(|^(?:const|let) {re.escape(name)}\b", js, re.M)
    if not m:
        return ""
    if re.match(r"(?:const|let) ", js[m.start():]):
        end = m.start()
        while True:
            end = js.index("\n", end) + 1
            part = js[m.start():end]
            if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.count("[") == part.count("]") \
                    and part.rstrip().endswith(";"):
                return part
    return js[m.start(): js.find("\n}", m.start()) + 2]


def node(js: str, names, expr: str, data=None):
    defs = "\n".join(top(js, n) for n in names)
    prog = ("const IN = " + json.dumps(data) + ";\n" if data is not None else "") + defs \
        + "\nprocess.stdout.write(JSON.stringify(" + expr + "));"
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


def con():
    if not DB.exists():
        return None
    import duckdb
    return duckdb.connect(str(DB), read_only=True)



# ------------------------------------------------------------------ AF1
@check("AF1 decision 1: reserved places quoted from the fiches, with a fiche link, for bac pro BTS / bac techno BUT")
def af1(c: Ctx):
    bad = []
    if "En BTS, un nombre de places est priorisé pour les bacheliers professionnels." not in top(c.js, "PLACES_PRIO"):
        bad.append("the BTS sentence is not the fiche's")
    if "En BUT, un nombre de places est priorisé pour les bacheliers technologiques avec un objectif de 50 % par établissement." not in top(c.js, "PLACES_PRIO"):
        bad.append("the BUT sentence is not the fiche's")
    names = ["PLACES_PRIO", "placesPrioNote", "isReo", "esc"]
    stub = "const store = { get: () => null }; const vxProfile = (p) => p;\n"
    ok = lambda s, f, u: {"status": "ok", "fili": f, "fiche_url": u, "etablissement": "Lycée X"}
    U = "https://dossier.parcoursup.fr/Candidat/carte?g_ta_cod=2608"
    cases = [("bp", [ok(1, "BTS", U)], True), ("bt", [ok(1, "BUT", U)], True), ("bg", [ok(1, "BTS", U)], False),
             ("bp", [ok(1, "BUT", U)], False), ("bp", [ok(1, "BTS", "https://evil.example/x")], False),
             ("bt", [ok(1, "BTS", U)], False), ("bp", [{**ok(1, "BTS", U), "status": "absente"}], False)]
    try:
        defs = "\n".join(top(c.js, n) for n in names)
        out = []
        for serie, vx, want in cases:
            prog = stub + defs + f"\nprocess.stdout.write(JSON.stringify(placesPrioNote({json.dumps(vx)}, {{serie: {json.dumps(serie)}}})));"
            r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
            if r.returncode:
                raise RuntimeError(r.stderr[-400:])
            got = json.loads(r.stdout)
            if bool(got) != want or (want and (U not in got or "Les fiches Parcoursup le disent" not in got)):
                out.append((serie, vx[0]["fili"], vx[0]["fiche_url"][:20], want))
        if out:
            bad.append(f"wrong note for {out}")
    except Exception as e:  # noqa: BLE001
        bad.append(f"node: {e}")
    # sprint 13.1: one fold for the alert's two wordings (audit 10, PR 5), so one call, and the alert always has the fold
    if top(c.js, "vxPourquoi").count("placesPrioNote(vx)") != 1 or "${vxPourquoi(L, vx, true)}" not in top(c.js, "vxAlerte") \
            or 'm.code === "aucune_securite" ? vxAlerte(L, vx, peu)' not in top(c.js, "vxMessages"):
        bad.append("Mes vœux's alert does not quote it")
    if "placesPrioNote(vx, prof, true)" not in top(c.js, "upZonesHtml"):
        bad.append("the one-page / shared list alert does not quote it")
    if "placesPrioNote(vxLastRows)" not in top(c.js, "loadCompleter"):
        bad.append("Compléter does not quote it")
    return not bad, "; ".join(bad) or f"{len(cases)} cases; alert, lists and Compléter"


# ------------------------------------------------------------------ AF2
def une_de(con):
    """(row of stage 2, série) -> lec.une of a bac techno or pro, written again from the raw figures: the campaign before the one the zone is read
    on, the rate its fiche published for the bac (counted by the ministry, 20 candidates, a proposal), else our estimate of the trend; under
    70 % or without either = true. Read by redteam_lecture, redteam_zone_paire and redteam_zone_profil too."""
    ici = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
    publie = {}
    if "fiche_profil" in ici:
        for b in ("bt", "bp"):
            for cod, y, t in con.execute(f"""SELECT p.cod_aff_form, p.annee, p.taux FROM core.fiche_profil p LEFT JOIN core.formation_year m
                    ON m.session = p.annee AND m.cod_aff_form = p.cod_aff_form WHERE p.bac = '{b}' AND p.concorde AND p.candidats >= 20
                    AND p.taux IS NOT NULL AND coalesce(m.prop_tot_{b}, 1) > 0""").fetchall():
                publie[b, cod, y] = t
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]

    def une(f: dict, serie: str) -> bool:
        z = f.get("taux_zone_source") or {}
        y = (latest if z.get("source") in (None, "tous") else z["session"]) - 1
        t = publie.get((serie, f["cod_aff_form"], y))
        if t is None:
            t = next((x["taux_acces_ens"] for x in f.get("trend") or [] if x and x["session"] == y), None)
        return t is None or t < 70
    une.publie, une.latest = publie, latest
    return une


UNE_SERVEUR = '''"une": (avant.get(x["cod_aff_form"], 100.0) < ZONE_RULES["securite_access"] if serie == "bg"
                            else not _prev_route_ok('''


@check("AF2 decision 2: a bac techno / pro sécurité needs two campaigns (server and page twin)")
def af2(c: Ctx):
    J = c.mod("journey")
    bad = []
    f = J._prev_route_ok
    for trend, want in (([{"session": 2024, "taux_acces_ens": 70.0}, {"session": 2025, "taux_acces_ens": 90}], True),
                        ([{"session": 2024, "taux_acces_ens": 69.9}, {"session": 2025, "taux_acces_ens": 90}], False),
                        ([{"session": 2025, "taux_acces_ens": 90}], False), ([{"session": 2023, "taux_acces_ens": 99}], False),
                        ([{"session": 2024, "taux_acces_ens": None}], False), (None, False)):
        if f(trend, 2025) != want:
            bad.append(f"_prev_route_ok({trend}) != {want}")
    # sprint 12: the rate the fiche published decides, both ways; the estimate only without one
    bas, haut = ([{"session": 2025, "taux_acces_ens": v}] for v in (59.0, 98.0))
    if [f(bas, 2026, 100.0), f(haut, 2026, 49.0), f(haut, 2026, 0.0), f(None, 2026, 70.0), f(haut, 2026, 69.9), f(haut, 2026, None), f(bas, 2026, None)] != [
            True, False, False, True, False, True, False]:
        bad.append("the published rate does not decide")
    # owner, 2026-12-24 (audit 10, PR 5): bac général too, on the campaign before its fiche publishes (redteam_solide80 SO8)
    if UNE_SERVEUR not in c.journey:
        bad.append("lec.une is not the two-campaign rule")
    if 'if (x["lec"]["une"] or x["lec"]["route"] or x["hors_secteur"]) and x["zone"] == "securite":\n            x["uncertain"] = True' not in c.journey:
        bad.append("the server does not make the sécurité uncertain")
    lire = top(c.js, "lire")
    if 'if ((L.une || L.route || L.sect) && zone === "securite") uncertain = true;' not in lire:
        bad.append("the page twin (lire) ignores lec.une")
    zw = top(c.js, "zoneWhyData")
    if 'L.une && c.zone === "securite") unc = "une"' not in zw or 'x.unc === "une"' not in top(c.js, "zoneWhyHtml") + c.js:
        bad.append("« Pourquoi cette zone ? » does not say why")
    # sprint 12: the sentences name the figure read (the fiche's, else our estimate): the page may show our estimate on the other side of 70 %
    lu = "Pour cette campagne, nous lisons le taux publié sur la fiche Parcoursup pour au moins 20 candidats, sinon notre estimation."
    zh = top(c.js, "zoneWhyHtml")
    if f'const avantLu = "{lu}";' not in zh or "n'atteignait pas ${fmt(R.securite_access)} %, ou n'est pas connu. ${avantLu} Une" not in zh or '${x.prevRoute ? "" : ` ${avantLu}`}' not in zh:
        bad.append("the figure read for the campaign before is not named")
    if "accès de votre bac" in zh or "accès de votre bac" in top(c.js, "zoneStabTxt"):
        bad.append("a published rate under the name of our estimate")
    k = None if bad else con()
    if k is None:
        return not bad, "; ".join(bad) or "rule only (no warehouse)"
    try:
        n = sure = 0
        for serie in ("bt", "bp"):
            for t in ("BTS", "BUT"):
                tk = k.execute("select spe_type_key from core.taxonomy_rule where spe_type_key ilike ? limit 1", [f"%{t}%"]).fetchone()
                if not tk:
                    continue
                for x in J.stage2(k, None, "b", tk[0], serie=serie)["formations"]:
                    n += 1
                    if x["zone"] == "securite" and not x["uncertain"]:
                        sure += 1
                        if x["lec"]["une"]:
                            bad.append(f"{x['cod_aff_form']} sure on one campaign")
                            break
        # sprint 12: every formation of two profiles, the flag written again; the published rate corrects our estimate both ways
        une, sens = une_de(k), {True: 0, False: 0}
        cods = [r[0] for r in k.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ?", [une.latest]).fetchall()]
        types_ = [r[0] for r in k.execute("SELECT DISTINCT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL").fetchall()] + [J.SANS_TYPE]
        for serie in ("bt", "bp"):
            for x in J.stage2(k, None, "ab", J.SANS_TYPE, serie=serie, only=cods, types=types_, limit=99999, villes=False)["formations"]:
                w = une(x, serie)
                if x["lec"]["une"] != w:
                    bad.append(f"{serie} {x['cod_aff_form']} une {x['lec']['une']}, not {w}")
                z = x.get("taux_zone_source") or {}
                y = (une.latest if z.get("source") in (None, "tous") else z["session"]) - 1
                est = next((t["taux_acces_ens"] for t in x["trend"] if t["session"] == y), None)
                if (serie, x["cod_aff_form"], y) in une.publie and (est is None or est < 70) != w:
                    sens[w] += 1
        if len(cods) > 5000 and not (sens[True] and sens[False]):
            bad.append(f"vacuous: the published rate never corrects the estimate one way {sens}")
        return not bad, "; ".join(bad[:4]) or f"{n} rows, {sure} sure sécurités all on two campaigns; estimate corrected: {sens[False]} up, {sens[True]} down"
    finally:
        k.close()


# ------------------------------------------------------------------ AF3
@check("AF3 one name per figure: official rate named, hors-profil uncertain, small-cohort note on reading zones only")
def af3(c: Ctx):
    bad = []
    t = top(c.js, "profileRateTile")
    # sprint 1 of January 2027: the label carries the year of the rate it names
    if 'pr.source === "officiel" ? (pr.suiv ? `Taux d\'accès ${esc(pr.session)}` : `Taux d\'accès officiel${pr.session ? ` ${esc(pr.session)}` : ""}`) : "Pour votre profil"' not in t or "${head}" not in t:
        bad.append("L'essentiel names the official rate « Pour votre profil »")
    if 'duo && !(pr && pr.source === "officiel") ? offLine : ""' not in top(c.js, "accesTile"):
        bad.append("the official rate is printed twice")
    if 'unc: "Hors-profil incertain"' not in top(c.js, "ZONES"):
        bad.append("hors-profil has no uncertain name")
    if "target.small_cohort && READ_ZONES.includes(target.zone)" not in top(c.js, "fillZoneTile"):
        bad.append("the small-cohort note under non-reading zones")
    if "nbspPct(" not in top(c.js, "upJuryTop"):
        bad.append("the jury share's percent can wrap")
    return not bad, "; ".join(bad) or "names and notes"


# ------------------------------------------------------------------ AF4
@check("AF4 the one-page and shared lists say why a solid sécurité is rare without a mention")
def af4(c: Ctx):
    bad = []
    if "vxSansMentionNote(prof || null)" not in top(c.js, "upZonesHtml"):
        bad.append("the lists' alert lacks the sans-mention note")
    if "given !== undefined ? given :" not in top(c.js, "vxSansMentionNote"):
        bad.append("the note reads the stored profile only")
    if c.js.count("upZonesHtml(L, d.voeux, prof, seules)") != 1 or c.js.count("upZonesHtml(d.lecture, d.voeux, prof)") != 1:
        bad.append("a list does not pass its profile")
    return not bad, "; ".join(bad) or "one-page and shared lists"


# ------------------------------------------------------------------ AF5
@check("AF5 « Avant de confirmer »: the older map's check is « à vérifier » once the next map is open")
def af5(c: Ctx):
    L = c.mod("liste")
    bad = []
    nx = L.carte_suivante(2026)
    if not nx or nx.get("campagne") != 2027 or not re.match(r"^\d{4}-\d{2}-\d{2}$", nx.get("debut") or ""):
        bad.append(f"carte_suivante(2026) = {nx}")
    if L.carte_suivante(2027) is not None or L.carte_suivante(None) is not None:
        bad.append("a current map is flagged")
    if '"carte_suivante": carte_suivante(carte)' not in c.liste:
        bad.append("verifier does not serve it")
    if "Vérifiez-les sur la carte ${esc(nx.campagne)}" not in c.js or "new Date().toISOString().slice(0, 10) >= nx.debut" not in c.js:
        bad.append("the page does not say « à vérifier » once it is open")
    return not bad, "; ".join(bad) or f"next map {nx and nx.get('debut')}"


# ------------------------------------------------------------------ AF6
@check("AF6 search: académie before typed words, stored search fits the map, adult words and adult help")
def af6(c: Ctx):
    bad = []
    if "|| (myAcad ? (b.academie === myAcad) - (a.academie === myAcad) : 0)\n        || (kw ? kwFit(b, typed) - kwFit(a, typed) : 0)" not in c.js:
        bad.append("the académie does not come before kwFit")
    if "kw && !F.autour && !F.lieu && !kt ? storedAcad() : null" not in c.js:
        bad.append("the académie overrides a typed place")
    if "if (fresh && !share && !Array.isArray(carteUI.bounds) && (F.autour || F.lieu || F.q)) carteUI.fit = true;" not in c.js:
        bad.append("a stored search opens on metropolitan France")
    w = re.search(r"^const ADULT_WORDS = (/.*/iu);", c.js, re.M)
    try:
        hits = node(c.js, [], f"['vae', 'BTS reconversion', 'formation continue IFSI', 'CPF', 'BTS NDRC', 'kinésithérapie', 'avaeux'].map((q) => {w.group(1) if w else '/$^/'}.test(q))")
        if hits != [True, True, True, True, False, False, False]:
            bad.append(f"ADULT_WORDS {hits}")
    except Exception as e:  # noqa: BLE001
        bad.append(f"node: {e}")
    if "kw && ADULT_WORDS.test(F.q || \"\")" not in c.js or 'href="#/info/aide"' not in top(c.js, "ADULT_NOTE"):
        bad.append("adult words do not point to the help page")
    if '${isReo(store.get("profile", null)) ? `Taux d\'accès : officiel (Parcoursup). ${REO_METHOD} `' not in c.js:
        bad.append("an adult gets the lycéen reading help")
    return not bad, "; ".join(bad) or "order, fit, adult words, adult help"


# ------------------------------------------------------------------ AF7
@check("AF7 Compléter reads a double licence under each discipline its name gives")
def af7(c: Ctx):
    V = c.mod("voeux")
    bad = []
    for s, want in (("Double licence - Mathématiques / Economie -", ["Mathématiques", "Economie"]),
                    ("Université Lyon 1 - Double licence - Physique / Mathématiques -", ["Physique", "Mathématiques"]),
                    ("Portail Mathématiques", []), (None, [])):
        if V.double_parts(s) != want:
            bad.append(f"double_parts({s!r}) = {V.double_parts(s)}")
    if "double_parts(v.get(\"complement\"))" not in c.voeux:
        bad.append("completer ignores the parts")
    k = con()
    if k is None or bad:
        return not bad, "; ".join(bad) or "parser only (no warehouse)"
    try:
        r = V.completer(k, ["36114"], serie="bg", dkey="MATHS+SES", mention="ab", academie="Lyon")
        noms = [f"{f.get('filiere') or ''} {f.get('complement') or ''}" for g in r["filieres"] for f in g["formations"]]
        if not any("conomie" in x for x in noms):
            bad.append(f"no economics suggestion for the Lyon 1 maths / economics double licence: {noms[:4]}")
        return not bad, "; ".join(bad) or f"{len(noms)} suggestions, economics among them"
    finally:
        k.close()


# ------------------------------------------------------------------ AF8
@check("AF8 privacy, adults, steps, one-page, focus, job badges")
def af8(c: Ctx):
    bad = []
    if 'track("out", {});' not in c.js or re.search(r'track\("out", [^)]*cod', c.js):
        bad.append("the outbound click sends a formation code")
    flat = " ".join(c.legal.split())          # the sentence may wrap (seventh pass: « une étape de « Où je me situe » » added)
    if "un clic vers le site Parcoursup," not in flat or "un vote « Cette page vous a aidé ? »" not in flat:
        bad.append("the privacy page does not name the click, the vote and the errors")
    r = top(c.js, "reoListLine")
    if "reoShare(v.reorientation)" not in r or "sécurité" in r or "acces_estime" in r or "reoListLine(ok, d.session)" not in top(c.js, "viewVoeuxReo"):
        bad.append("the adult's reading line is not from published shares only")
    gc = top(c.js, "guideCount")
    if "G.faites - (G.sans || 0)" not in gc or "sans objet" not in gc:
        bad.append("a « sans objet » step is counted as done")
    if "${reo ? \"Des parts de candidats des campagnes passées\" : \"Des parts d'admis des campagnes passées\"}" not in c.js:
        bad.append("the one-page caption says « admis » to an adult")
    up = top(c.js, "viewUnePage")
    if up and up.count("data-cal-next") > 0:
        bad.append("the one-page prints the next step twice")
    if 'bindVoeuButton(refocus(`[data-voeu="${r.cod_aff_form}"]`));' not in c.js or 'refocus("#bask")()' not in c.js:
        bad.append("the focus is lost after « Ajouter à mes vœux »")
    if ".mt-tags .badge { white-space: normal;" not in c.css:
        bad.append("job page badges do not wrap")
    return not bad, "; ".join(bad) or "all"


# ------------------------------------------------------------------ AF9
def mutants(c: Ctx):
    js = c.js

    def m(src, a, b):
        assert a in src, a
        return src.replace(a, b, 1)
    yield "AF1", "BTS sentence reworded", {"js": m(js, "En BTS, un nombre de places est priorisé", "En BTS, des places sont réservées")}
    yield "AF1", "any link", {"js": m(js, "/^https:\\/\\/[a-z.]*parcoursup\\.fr\\//.test(x.fiche_url", "/./.test(x.fiche_url")}
    yield "AF1", "any type", {"js": m(js, "x.fili === P.fili &&", "")}
    yield "AF1", "bac général too", {"js": m(js, "P = p && PLACES_PRIO[p.serie]", "P = p && (PLACES_PRIO[p.serie] || PLACES_PRIO.bp)")}
    yield "AF1", "alert without it", {"js": m(js, "esc(ouvertPasFilet(L, vx)), placesPrioNote(vx), ", "")}
    yield "AF1", "Compléter without it", {"js": m(js, "${placesPrioNote(vxLastRows)}", "")}
    yield "AF2", "threshold strict", {"journey": m(c.journey, 'return v is not None and v >= ZONE_RULES["securite_access"]', 'return v is not None and v > ZONE_RULES["securite_access"]')}
    yield "AF2", "any campaign", {"journey": m(c.journey, 't.get("session") == latest - 1', 't.get("session") <= latest')}
    yield "AF2", "server ignores", {"journey": m(c.journey, 'if (x["lec"]["une"] or x["lec"]["route"] or x["hors_secteur"]) and x["zone"] == "securite":\n            x["uncertain"] = True', 'if False:\n            pass')}
    yield "AF2", "page ignores", {"js": m(js, '  if ((L.une || L.route || L.sect) && zone === "securite") uncertain = true;', "")}
    yield "AF2", "techno and pro no longer judged", {"journey": m(c.journey, UNE_SERVEUR, UNE_SERVEUR.replace("else not _prev_route_ok(", "else False and _prev_route_ok("))}
    yield "AF2", "the figure read not named", {"js": m(js, "ou n'est pas connu. ${avantLu} Une", "ou n'est pas connu. Une")}
    yield "AF2", "held two campaigns, the figure not named", {"js": m(js, '${x.prevRoute ? "" : ` ${avantLu}`}', "")}
    yield "AF2", "our estimate read first", {"journey": m(c.journey, 'latest, avant.get(x["cod_aff_form"]))),', "latest)),")}
    yield "AF2", "a published rate that only helps", {"journey": m(c.journey, "    if publie is not None:\n        return publie", '    if publie is not None and publie >= ZONE_RULES["securite_access"]:\n        return publie')}
    yield "AF2", "a published rate that only withdraws", {"journey": m(c.journey, "    if publie is not None:\n        return publie", '    if publie is not None and publie < ZONE_RULES["securite_access"]:\n        return publie')}
    yield "AF2", "a published zero read as missing", {"journey": m(c.journey, "    if publie is not None:\n        return publie", "    if publie:\n        return publie")}
    yield "AF3", "profile name back", {"js": m(js, 'const head = pr && pr.source === "officiel" ? (', 'const head = false ? (')}
    yield "AF3", "official twice", {"js": m(js, 'duo && !(pr && pr.source === "officiel") ? offLine : ""', 'duo ? offLine : ""')}
    yield "AF3", "hors-profil sure", {"js": m(js, 'unc: "Hors-profil incertain", ', "")}
    yield "AF3", "small everywhere", {"js": m(js, "target.small_cohort && READ_ZONES.includes(target.zone)", "target.small_cohort")}
    yield "AF4", "lists without the note", {"js": m(js, "${esc(vxSansMentionNote(prof || null))}", "")}
    yield "AF4", "shared list without its profile", {"js": m(js, "upZonesHtml(d.lecture, d.voeux, prof)", "upZonesHtml(d.lecture, d.voeux)")}
    yield "AF5", "never flagged", {"liste": m(c.liste, "int(carte) >= int(cal[\"campagne\"])", "True")}
    yield "AF5", "always ok", {"js": m(js, "new Date().toISOString().slice(0, 10) >= nx.debut", "false")}
    yield "AF6", "kwFit first", {"js": m(js, "        || (myAcad ? (b.academie === myAcad) - (a.academie === myAcad) : 0)\n        || (kw ? kwFit(b, typed) - kwFit(a, typed) : 0)",
                                       "        || (kw ? kwFit(b, typed) - kwFit(a, typed) : 0)\n        || (myAcad ? (b.academie === myAcad) - (a.academie === myAcad) : 0)")}
    yield "AF6", "no fit", {"js": m(js, "(F.autour || F.lieu || F.q)) carteUI.fit = true;", "false) carteUI.fit = true;")}
    yield "AF6", "loose adult words", {"js": m(js, "(vae|reconversion|cpf|", "(vae|bts|reconversion|cpf|")}
    yield "AF7", "parts ignored", {"voeux": m(c.voeux, "for x in double_parts(v.get(\"complement\"))}", "for x in []}")}
    yield "AF8", "code back", {"js": m(js, 'track("out", {});', 'track("out", a.dataset.cod ? { cod: a.dataset.cod } : {});')}
    yield "AF8", "estimate in the adult line", {"js": m(js, "const pub = ok.filter((v) => reoShare(v.reorientation) !== \"—\");", "const pub = ok.filter((v) => v.reorientation && v.reorientation.acces_estime != null);")}
    yield "AF8", "sans objet counted", {"js": m(js, "const f = G.faites - (G.sans || 0);", "const f = G.faites;")}
    yield "AF8", "focus lost", {"js": m(js, 'refocus("#bask")()', "refreshFiche()")}


@check("AF9 mutation test: every seeded bug is caught by the check it targets")
def af9(c: Ctx):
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
