"""Red team of the audit 8 second pass, lot B (owner, 2026-12-14: « Oui lance les lots A et B »): the five decisions.

    python scripts/redteam_audit8b.py [--checks AB5,AB9]

  AB1 a bac techno / pro zone reads the student's own series / specialty row (journey.voie_rates: cross-checked report, >= 20
      confirmed, never « Autres », never beside an unknown label), re-derived from the raw table; formations without it are
      unchanged; every zone route passes the key (VO.valid), the map's memo keys on it, the page sends it and names the row
      (« la ligne de votre série »); the zone has no measured stability (calibration « publie: »)
  AB3 « Compléter ma liste »: a suggestion farther than 150 km from the vœux of its filière and outside the académie waits
      behind « Voir quand même » (cpSplit), never first; the page and voeux.LOIN_KM share the distance
  AB4 adults: the IFSI card adds the official sentence on who resumes studies on Parcoursup (aides.r_ifsi_fpc « reprise »,
      verbatim); outside terminale the formation page names the VAE and the CPF in the help page's own words (aide.ADULTES);
      « Je me réoriente » offers each formation's apprenticeship offer and its button (reorientation.listing « app »)
  AB5 apprentice pay to an adult: the summary quotes BOTH the 18-20 column and the table's last one (« 26 ans et plus »),
      each with its own age, verbatim from the official table (run on the stored service-public page); a student in terminale
      still reads the 18-20 cell alone; a cell is quoted only when it is one euro line or a short « … du Smic » line
  AB9 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import glob
import html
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
        self.voeux = over.get("voeux", (PKG / "voeux.py").read_text())
        self.journey = over.get("journey", (PKG / "journey.py").read_text())
        self.real = over.get("real", True)

    def mod(self, name: str):
        """The package module, or (a mutant) the module built from the text held here."""
        import importlib
        import types
        real = importlib.import_module(f"suptracker.{name}")
        src = getattr(self, name)
        if src == (PKG / f"{name}.py").read_text():
            return real
        m = types.ModuleType(f"suptracker._mut_{name}")
        m.__package__ = "suptracker"
        sys.modules[m.__name__] = m                       # dataclasses read their module back from sys.modules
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
            if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.rstrip().endswith(";"):
                return part
    return js[m.start(): js.find("\n}", m.start()) + 2]


def node(js: str, names, expr: str, prelude: str = ""):
    defs = "\n".join(top(js, n) for n in names)
    prog = prelude + defs + "\nprocess.stdout.write(JSON.stringify(" + expr + "));"
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def pay_table() -> dict:
    """The official table as the aids workflow stores it (service-public F2918); a frozen copy when the page is absent."""
    from suptracker import aides as A
    f = sorted(glob.glob(str(ROOT / "data" / "aides" / "*F2918*.txt")))
    if f:
        o = A.r_apprenti(Path(f[0]).read_text(), json.loads(Path(f[0].replace(".txt", ".links.json")).read_text()))
        if o:
            return o
    return {"titre": "Rémunération brute mensuelle minimale d'un apprenti", "source": "https://www.service-public.gouv.fr/particuliers/vosdroits/F2918",
            "ages": ["16 à 17 ans", "18-20 ans", "21-25 ans", "26 ans et plus"],
            "annees": [{"annee": "1re année", "cellules": [["27 % du Smic, soit 512,28 €"], ["43 % du Smic, soit 815,86 €"],
                        ["Salaire le + élevé entre 53 % du Smic, soit 1 005,60 € et 53 % du salaire minimum conventionnel."],
                        ["100 % du Smic", "Salaire le + élevé entre le Smic (1 897,35 €) et le salaire minimum conventionnel."]]}]}


SUMMARY = "(h) => (h.match(/<summary>([\\s\\S]*?)<\\/summary>/) || [])[1] || ''"


@check("AB5 apprentice pay: an adult reads the 18-20 AND the 26+ cells, each with its age, verbatim; a lycéen the 18-20 cell")
def ab5(c: Ctx):
    o = pay_table()
    out = node(c.js, ("esc", "appOfficiel"), f"""(() => {{ const S = {SUMMARY}; const o = {json.dumps(o, ensure_ascii=False)};
      return {{ adulte: S(appOfficiel(o, false, true)), lyceen: S(appOfficiel(o, false, false)),
        long: S(appOfficiel({{ ...o, annees: [{{ annee: "1re année", cellules: o.annees[0].cellules.map(() => ["Salaire le + élevé entre 53 % du Smic et le salaire minimum conventionnel correspondant à l'emploi occupé"]) }}] }}, false, true)) }}; }})()""",
               prelude="const SP_HOST = /^https:\\/\\/www\\.service-public\\.gouv\\.fr\\//;\n")
    cells = o["annees"][0]["cellules"]
    i18 = next(i for i, a in enumerate(o["ages"]) if a.startswith("18"))
    q18 = f"à {o['ages'][i18]}, « {cells[i18][0]} »"
    qlast = f"à {o['ages'][-1]}, « {cells[-1][0]} »"
    bad = []
    if q18 not in out["adulte"] or qlast not in out["adulte"]:
        bad.append(("adult summary misses a column", out["adulte"]))
    elif out["adulte"].index(q18) > out["adulte"].index(qlast):
        bad.append(("columns out of the table's order", out["adulte"]))
    if q18 not in out["lyceen"] or qlast in out["lyceen"]:
        bad.append(("lycéen summary", out["lyceen"]))
    # audit 8 fourth pass: an adult's summary also quotes the official age limit (aides.r_apprenti « age »), word for word
    age = (o.get("age") or {}).get("maximum")
    age_q = f"Âge : « {age} »" if age else None
    if "«" in html.unescape(out["long"]).replace(age_q or "\0", ""):
        bad.append(("a long cell quoted", out["long"]))
    for k in ("adulte", "lyceen"):
        for q in re.findall(r"« ([^»]+) »", html.unescape(out[k])):
            if not any(q == x[0] for x in cells) and not (k == "adulte" and q == age):
                bad.append(("a quote not in the table", q))
    return not bad, f"{len(bad)} problems {bad}"


@check("AB3 « Compléter ma liste »: a suggestion farther than 150 km from the student's vœux of its filière and outside the "
       "académie is never shown first: it waits behind « Voir quand même », in the order served; the page and the server share "
       "the distance")
def ab3(c: Ctx):
    bad = []
    rows = [{"c": "1", "loin": False}, {"c": "2", "loin": True}, {"c": "3", "loin": False}, {"c": "4", "loin": True}, {"c": "5"}]
    out = node(c.js, ("cpSplit", "LOIN_KM"), f"(() => {{ const r = cpSplit({json.dumps(rows)}); return {{ p: r.proches.map((x) => x.c), l: r.loin.map((x) => x.c), k: LOIN_KM }}; }})()")
    if out["p"] != ["1", "3", "5"] or out["l"] != ["2", "4"]:
        bad.append(("split", out))
    m = re.search(r"^LOIN_KM = (\d+)", c.voeux, re.M)
    if out["k"] != 150 or not m or int(m.group(1)) != 150:
        bad.append(("distance", out["k"], m and m.group(1)))
    f = top(c.js, "loadCompleter")
    for s in ("const [first, ...others] = proches;", '<details class="cp-loin"><summary>Voir quand même ', "${table(loin)}",
              "const head = first ? table([first])"):
        if s not in f:
            bad.append(("render", s))
    if "${table([first])}" in f or "= g.formations;" in f:
        bad.append("a far suggestion can come first")
    return not bad, f"{len(bad)} problems {bad}"


IFSI_PAGE = ("Vous recherchez une formation professionnelle continue : Parcours+\n"
             "Les titulaires du baccalauréat qui souhaitent reprendre des études peuvent candidater sur Parcoursup si leur entrée en "
             "formation ne s’inscrit pas déjà dans le cadre de la formation professionnelle continue ; organisée pour les salariés, "
             "demandeurs d’emploi, etc.\n"
             "Les professionnels en particulier les détenteurs du diplôme d’aide-soignant qui sont en exercice, relèvent du recrutement "
             "de la formation professionnelle continue et font l’objet de modalités d’admission spécifiques, hors Parcoursup.\n")


@check("AB4 adults: the IFSI card adds the page's own sentence on who resumes studies on Parcoursup (verbatim, escaped); the "
       "formation page shows an adult the VAE and the CPF in the help page's own words; « Je me réoriente » offers each "
       "formation's apprenticeship offer with its own button")
def ab4(c: Ctx):
    from suptracker import aides as AI, aide as AD, reorientation as RO
    bad = []
    stored = sorted(glob.glob(str(ROOT / "data" / "aides" / "*les-formations-en-soins*.txt")))
    for page in [IFSI_PAGE] + [Path(f).read_text() for f in stored]:
        x = AI.r_ifsi_fpc(page, [])
        flat = re.sub(r"\s+", " ", page)
        if not x or not x.get("reprise") or x["reprise"] not in flat or "reprendre des études" not in x["reprise"] \
                or not x["reprise"].endswith("etc."):
            bad.append(("reprise not read verbatim", x and x.get("reprise")))
    if AI.r_ifsi_fpc(IFSI_PAGE.split("\n", 2)[2], []).get("reprise") is not None:
        bad.append("a reprise invented without the sentence")
    hostile = "<img src=x onerror=alert(1)>"
    out = node(c.js, ("esc", "IFSI_PTP", "ifsi3ansQuote", "ifsiFpcCard"), f"""[ifsiFpcCard({{ ifsi_fpc: {{ texte: "T", reprise: "R{hostile}", source: "https://www.parcoursup.gouv.fr/x" }} }}),
      ifsiFpcCard({{ ifsi_fpc: {{ texte: "T", reprise: 3, source: "https://www.parcoursup.gouv.fr/x" }} }}),
      ifsiFpcCard({{ ifsi_fpc: {{ texte: "T", source: "https://www.parcoursup.gouv.fr/x" }} }})]""")
    if "« R&lt;img" not in out[0] or "<img" in out[0] or out[0].index("« R") > out[0].index("« T"):
        bad.append(("reprise card", out[0][:200]))
    if "ifsi-reprise" in out[1] or "ifsi-reprise" in out[2] or "Phrase recopiée" not in out[2] or "Phrases recopiées" not in out[0]:
        bad.append("a missing reprise drawn")
    by = {x["id"]: x["comment"] for x in AD.ADULTES}
    vae = node(c.js, ("esc", "REO_VAE", "REO_CPF", "reoVaeCard"), "reoVaeCard()")
    if f"« {by['vae']} »" not in vae or f"« {by['cpf'].split('. ')[0]}. »" not in vae or 'href="#/info/aide"' not in vae:
        bad.append(("VAE card not in the help page's words", vae[:200]))
    if 'reoCard(d.reorientation) + ifsiFpcCard(d.aides) + (ifsiFpcCard(d.aides) ? "" : reoVaeCard())' not in c.js or c.js.count("reoVaeCard()") != 2:
        bad.append("the VAE card outside the adults' formation page")
    rows = [{"app": [{"cod_aff_form": "123", "etablissement": "CFA <b>"}]}, {"app": [{"cod_aff_form": "x1", "etablissement": "E"}]},
            {}, {"app": [{"cod_aff_form": "1", "etablissement": "A"}, {"cod_aff_form": "2", "etablissement": "B"}]}]
    tools = node(c.js, ("esc", "fmt", "isNum", "appVoeuLabel", "appVoeuButton", "appNom", "reoAppTool"), f"{json.dumps(rows)}.map(reoAppTool)",
                 prelude="const titreCourt = (s) => s, voeuxApp = { MAX: 10, get: () => [], has: () => false };\n")
    if 'data-appvoeu="123"' not in tools[0] or "CFA &lt;b&gt;" not in tools[0] or tools[1] or tools[2] \
            or 'data-appvoeu="1"' not in tools[3] or "2 offres" not in tools[3]:
        bad.append(("apprenticeship tool", tools))
    if "${reoAppTool(f)}" not in top(c.js, "viewReorientation"):
        bad.append("the tool is not on the page")
    if c.real:
        import duckdb
        db = ROOT / "data" / "suptracker.duckdb"
        if db.exists():
            con = duckdb.connect(str(db), read_only=True)
            L = RO.listing(con, "BTS - BTSA - BTSM")
            withapp = [f for f in L["formations"] if f.get("app")]
            if not withapp or any(not str(o["cod_aff_form"]).isdigit() for f in withapp for o in f["app"]):
                bad.append(("real listing", len(withapp)))
    return not bad, f"{len(bad)} problems {bad}"


@check("AB1 a bac techno / pro zone reads the student's OWN series / specialty row of the formation's cross-checked report "
       "(at least 20 confirmed candidates, never the « Autres » bucket, never a table with an unknown label), re-derived here; "
       "every route that reads zones passes the route key; the page sends it and names the row; no measured stability")
def ab1(c: Ctx):
    from suptracker import journey as J, voies as VO, calibration as CAL
    JM = c.mod("journey")                                 # voie_rates as written (a mutant's, in the mutation test)
    bad, n_seen = [], 0
    api = apitext.API.read_text()
    for s_ in ("voie=VO.valid(_con().cursor(), serie, voie))        # audit 8 lot B",
               "voie=VO.valid(_con().cursor(), serie, voie), moyenne=moy))", "voie=VO.valid(_con().cursor(), serie, voie)))),", "(*key, dkey, band, serie, lecture, vk), build)",
               "lecture=bool(lecture), voie=vk)", '|colonnes|prete)$"), voie: str | None = Query(None, max_length=120)):\n    """Sprint "Carte"'):      # the zones' own parameter (api._adresse_connue reads the signature)
        if s_ not in api:
            bad.append(("route", s_[:50]))
    # the figures endpoint stays a coarse profile (no route key): the cards read only `lec` from its ingredients
    ch = api[api.index("def carte_chiffres("):api.index("def carte_chiffres(") + 2500]
    if "voie" in ch[:ch.index("except ValueError")]:
        bad.append("the figures endpoint takes the route key")
    if api.count("voie=VO.valid(_con().cursor(), serie, voie)") < 4:
        bad.append("a zone route without the route key")
    for mod, s_ in (("planb", "[cod], dkey, mention, academie, serie=serie, moyenne=moyenne, voie=voie)"), ("voeux", "moyenne=moyenne, voie=voie, types=tks)"),
                    ("voeux", "moyenne=moyenne, voie=voie)"), ("voeux", "_lues(con, plan, listed, dkey, mention, academie, serie=serie, moyenne=moyenne, voie=voie)"), ("carte", "limit=len(cods) + 1, voie=voie, villes=False)"),
                    ):
        if s_ not in (PKG / f"{mod}.py").read_text():
            bad.append((mod, s_))
    if CAL.persistence_key({"zone": "securite", "uncertain": False, "taux_zone_source": {"source": "voie"}})[0] != "publie:securite":
        bad.append("a series-read zone reads a measured stability")
    js = c.js
    if "const vq = ok ? voieParam(P) : \"\";" not in js or "&${sq}${vq}&mention" not in js or "${sq}${voieParam(p)}&" not in js or 'else if (voieParam(prof)) qs.set("voie"' not in js:
        bad.append("the page does not send the route key with its zones")
    out = node(js, ("esc", "ZONE_BAC_NOM", "zonePublie", "zonePublieTxt", "ficheTxt", "avantTxt"), """[zonePublie({ source: "voie" }), zonePublieTxt({ source: "voie", session: 2025 }, "bt"),
      zonePublieTxt({ source: "voie", session: 2025 }, "bp"), zonePublie({ source: "autres" })]""")
    if out != [True, "le chiffre de votre série dans le rapport public 2025", "le chiffre de votre spécialité dans le rapport public 2025", False]:
        bad.append(("page names", out))
    # crafted reports: every guard of the reader, on rows built here (real or synthetic data alike)
    import duckdb
    m = duckdb.connect()
    m.execute("CREATE SCHEMA core")
    m.execute("CREATE TABLE core.rapport (cod_aff_form VARCHAR, session INTEGER, recoupe BOOLEAN)")
    m.execute("""CREATE TABLE core.rapport_doublette (cod_aff_form VARCHAR, session INTEGER, bac VARCHAR, libelle VARCHAR,
        autres BOOLEAN, confirmes INTEGER, en_position INTEGER)""")
    L = "Physique-Chimie et Mathématiques & Ingénierie, innovation et développement durable"
    M = "Msgn/ Mercatique & Droit et Economie"
    rep = {"1": (True, [(L, False, 40, 31), (M, False, 50, 10), ("Autres doublettes", True, 60, 50)]),   # own row: 77.5 %
           "2": (True, [(L, False, 19, 19), ("Autres doublettes", True, 60, 50)]),                         # under 20 confirmed
           "3": (True, [(L, False, 40, 30), ("Une série inconnue", False, 30, 3)]),                        # an unknown label
           "4": (True, [(M, False, 40, 30), ("Autres doublettes", True, 60, 50)]),                         # no own row
           "5": (False, [(L, False, 40, 30)]),                                                              # not cross-checked
           "6": (True, [(L, False, 40, 41)])}                                                               # more placed than confirmed
    for cod, (rec, rows) in rep.items():
        m.execute("INSERT INTO core.rapport VALUES (?, 2025, ?)", [cod, rec])
        for lab, au, conf, pos in rows:
            m.execute("INSERT INTO core.rapport_doublette VALUES (?, 2025, 'bt', ?, ?, ?, ?)", [cod, lab, au, conf, pos])
    got = JM.voie_rates(m, list(rep), 2025, "bt", "sti2d")
    if {k: round(v["taux"], 3) for k, v in got.items()} != {"1": 77.5} or (got.get("1") or {}).get("source") != "voie":
        bad.append(("crafted", {k: v["taux"] for k, v in got.items()}))
    if JM.voie_rates(m, list(rep), 2025, "bt", "autre") or JM.voie_rates(m, list(rep), 2025, "bt", None) \
            or JM.voie_rates(m, list(rep), 2025, "bg", "sti2d"):
        bad.append("crafted: a row read without a known key")
    # the oracle: the student's own row, re-read from the raw table
    db = ROOT / "data" / "suptracker.duckdb"
    if c.real and db.exists():
        con = duckdb.connect(str(db), read_only=True)
        latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        try:
            raw = con.execute("""SELECT d.cod_aff_form, d.bac, d.libelle, d.autres, d.confirmes, d.en_position FROM core.rapport_doublette d
                JOIN core.rapport r USING (cod_aff_form, session) WHERE d.session = ? AND d.bac IN ('bt', 'bp') AND r.recoupe""", [latest]).fetchall()
        except duckdb.CatalogException:
            raw = []
        STI2D = "physique chimie et mathematiques ingenierie innovation et developpement durable"
        tests = [("bt", "sti2d", lambda lab: VO.norm(lab) == STI2D)]
        bp = sorted(VO.choices(con)["bp"], key=lambda x: -x["n"])
        if bp:
            k = bp[0]["code"]
            tests.append(("bp", k, lambda lab, k=k: re.sub(r"^bac pro ?", "", VO.norm(lab)).replace(" opt ", " option ") == k))
        for serie, key, mine in tests:
            want, tables = {}, {}
            for cod, bac, lab, autres, conf, pos in raw:
                if bac == serie:
                    tables.setdefault(cod, []).append((lab, autres, conf, pos))
            for cod, rows in tables.items():
                if any(not a and VO.voie_key(serie, lab) is None for lab, a, _, _ in rows):
                    continue
                own = [r for r in rows if not r[1] and mine(r[0])]
                if own and own[0][2] and own[0][2] >= 20 and own[0][3] is not None and own[0][3] <= own[0][2]:
                    want[cod] = (own[0][2], own[0][3])
            codes = [r[0] for r in con.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ?", [latest]).fetchall()]
            got = JM.voie_rates(con, codes, latest, serie, key)
            if {k_: (v["confirmes"], v["en_position"]) for k_, v in got.items()} != want:
                bad.append((serie, "voie_rates differs", len(got), len(want)))
            if JM.voie_rates(con, codes, latest, serie, "autre") or JM.voie_rates(con, codes, latest, serie, None) \
                    or JM.voie_rates(con, codes, latest, "bg", key):
                bad.append((serie, "a row read without a known key"))
            # the served zone: a sample of the type with the most series rows, read with and without the key
            tk = con.execute("""SELECT r.spe_type_key FROM core.formation_year fy JOIN core.taxonomy_link t USING (session, cod_aff_form)
                JOIN core.taxonomy_rule r USING (rule_id) WHERE fy.session = ? AND list_contains(?, fy.cod_aff_form)
                GROUP BY 1 ORDER BY count(*) DESC LIMIT 1""", [latest, list(want)]).fetchone()
            if not tk:
                continue
            on = {f["cod_aff_form"]: f for f in J.stage2(con, None, "ab", tk[0], None, serie=serie, voie=key)["formations"]}
            off = {f["cod_aff_form"]: f for f in J.stage2(con, None, "ab", tk[0], None, serie=serie)["formations"]}
            # owner, 2026-12-22: the next campaign's figure first (re-derived in plain SQL), the ministry's campaign where it is missing
            import redteam_taux_suivant as TS
            nx, nx0 = TS.reference(con, serie, None, key, latest + 1), TS.reference(con, serie, None, None, latest + 1)
            tous = TS.tous(con, latest + 1)
            for cod, f in on.items():
                n_seen += 1
                src = f.get("taux_zone_source") or {}
                if cod in nx or cod in nx0:
                    if cod not in nx or (src.get("source"), src.get("session")) != (nx[cod][1], latest + 1) or abs(f["taux_zone"] - nx[cod][0]) > 1e-4:
                        bad.append((serie, cod, "the zone does not read the next campaign's figure", src))
                    continue
                if src.get("source") == "tous":        # audit 11, PR 1: that row would give a sécurité the new all-candidates rate denies
                    t = tous.get(cod)
                    av = 100.0 * want[cod][1] / want[cod][0] if cod in want else src["avant"]["taux"]
                    if t is None or not av >= 70 > t or abs(f["taux_zone"] - t) > 1e-4:
                        bad.append((serie, cod, "the new all-candidates rate", src, av, t))
                    continue
                if cod in want:
                    conf, pos = want[cod]
                    if src.get("source") != "voie" or abs(f["taux_zone"] - 100.0 * pos / conf) > 1e-4:
                        bad.append((serie, cod, "the zone does not read the series row", src.get("source")))
                elif (src.get("source"), f["taux_zone"]) != ((off[cod].get("taux_zone_source") or {}).get("source"), off[cod]["taux_zone"]):
                    bad.append((serie, cod, "a formation without the row changed"))
    return not bad, f"{n_seen} zones compared; {len(bad)} problems {bad[:4]}"


def _mut(s: str, a: str, b: str) -> str:
    if a not in s:
        raise ValueError(f"mutant anchor not found: {a[:60]}")
    return s.replace(a, b, 1)


def mutants(c: Ctx):
    js = c.js
    jr = c.journey
    yield "AB1", "Autres read", dict(journey=_mut(jr, "mine = next((r for r in rs if not r[1] and r[0] == voie), None)", "mine = next((r for r in rs if r[1] or r[0] == voie), None)"))
    yield "AB1", "no minimum", dict(journey=_mut(jr, "if not conf or conf < PAIR_MIN_CONFIRMED or pos is None or pos > conf:\n            continue\n        out[cod] = {\"taux\": round(100.0 * pos / conf, 6), \"source\": \"voie\"", "if not conf or pos is None or pos > conf:\n            continue\n        out[cod] = {\"taux\": round(100.0 * pos / conf, 6), \"source\": \"voie\""))
    yield "AB1", "unknown label ignored", dict(journey=_mut(jr, "        if any(k is None and not a for k, a, _, _ in rs):\n            continue                                 # an unknown label may be the student's row: never claim another\n", ""))
    yield "AB1", "rate rounded", dict(journey=_mut(jr, 'out[cod] = {"taux": round(100.0 * pos / conf, 6), "source": "voie"', 'out[cod] = {"taux": round(100.0 * pos / conf), "source": "voie"'))
    yield "AB1", "page sends no key to the map", dict(js=_mut(js, "const vq = ok ? voieParam(P) : \"\";", "const vq = \"\";"))
    yield "AB1", "Plan B without the key", dict(js=_mut(js, 'else if (voieParam(prof)) qs.set("voie"', 'else if (false) qs.set("voie"'))
    yield "AB1", "row named as the route", dict(js=_mut(js, 'if (s.source === "voie") return `le chiffre de votre', 'if (false) return `le chiffre de votre'))
    yield "AB1", "not published", dict(js=_mut(js, '|| s.source === "rapport_bac" || s.source === "voie" || s.source === "tous");', '|| s.source === "rapport_bac" || s.source === "tous");'))
    yield "AB3", "far shown first", dict(js=_mut(js, "const [first, ...others] = proches;", "const [first, ...others] = g.formations;"))
    yield "AB3", "far dropped", dict(js=_mut(js, "${table(loin)}", ""))
    yield "AB3", "split inverted", dict(js=_mut(js, "proches: fs.filter((f) => !f.loin)", "proches: fs.filter((f) => f.loin)"))
    yield "AB3", "page 200 km", dict(js=_mut(js, "const LOIN_KM = 150;", "const LOIN_KM = 200;"))
    yield "AB3", "server 200 km", dict(voeux=re.sub(r"^LOIN_KM = 150", "LOIN_KM = 200", c.voeux, count=1, flags=re.M))
    yield "AB4", "reprise dropped", dict(js=_mut(js, '<blockquote class="small ifsi-reprise">« ${esc(x.reprise)} »</blockquote>', ""))
    yield "AB4", "reprise unescaped", dict(js=_mut(js, "« ${esc(x.reprise)} »", "« ${x.reprise} »"))
    yield "AB4", "VAE words of ours", dict(js=_mut(js, '"Votre expérience peut être reconnue par un diplôme ou par un titre professionnel."', '"La VAE vous donne ce diplôme."'))
    yield "AB4", "VAE card for everyone", dict(js=_mut(js, '${reoFirst ? "" : reoCard(d.reorientation) + (store.get("profile", null) ? ifsiFpcCard(d.aides) : "")}', '${reoFirst ? "" : reoCard(d.reorientation) + (store.get("profile", null) ? ifsiFpcCard(d.aides) : "") + reoVaeCard()}'))
    yield "AB4", "no tool", dict(js=_mut(js, "${reoAppTool(f)}", ""))
    yield "AB4", "hostile code kept", dict(js=_mut(js, '.filter((x) => /^\\d{1,9}$/.test(x.cod_aff_form || ""));\n  if (!o.length) return "";\n  return `<div class="capp-tool small"><span class="muted">Aussi', '.filter(Boolean);\n  if (!o.length) return "";\n  return `<div class="capp-tool small"><span class="muted">Aussi'))
    yield "AB5", "26+ dropped", dict(js=_mut(js, "[...new Set([i18, iLast])]", "[i18]"))
    yield "AB5", "18-20 dropped", dict(js=_mut(js, "[...new Set([i18, iLast])]", "[iLast]"))
    yield "AB5", "order swapped", dict(js=_mut(js, "[...new Set([i18, iLast])]", "[iLast, i18]"))
    yield "AB5", "long cell quoted", dict(js=_mut(js, "c[0].length <= 60 ?", "c[0].length <= 600 ?"))
    yield "AB5", "lycéen reads 26+", dict(js=_mut(js, "const parts = adulte ?", "const parts = true ?"))


@check("AB9 mutation test: every seeded bug is caught by the check it targets")
def ab9(c: Ctx):
    missed, n = [], 0
    for target, name, over in mutants(c):
        n += 1
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(Ctx(**{"real": False, **over}))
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
