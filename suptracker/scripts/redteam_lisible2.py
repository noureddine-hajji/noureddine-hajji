"""Red team of the audit 7 round 2 fixes (2026-12-04): what the four testers still found contradictory or hard to read.

    python scripts/redteam_lisible2.py [--db PATH] [--real] [--checks RL1,RL2]

  RL1 Mes vœux's sécurité tile says how many are SOLID (« dont 0 solide », « dont 2 solides »), from the server's
      `securite_sure` (voeux.read_list), never when the list has no sécurité or the count is unknown; a list WITH a solid safety says
      so in one line (a count, « pas une garantie d'admission », never « sûre »); viewVoeux passes the count and prints the line
  RL2 Plan B's table is `table.stack`, every figure cell and the zone cell carry their `data-label` (the column's own head), and
      the rate head of a bac techno / pro says « estimation »
  RL3 a search card whose zone is « sécurité » beside an official rate under the sécurité threshold says which rate the zone was
      read on (the pair's report line for a bac général, the bac's estimate otherwise); no line for another zone, a rate at or
      above the threshold or without a profile; the card calls it inside the official rate's block
  RL4 the masters' jobs line sits right ABOVE the jobs card and says the jobs below are the licence's alone
  RL5 one point per formation: the cost card's point (vie.for_formation, which the page's distance line reads) is the latest
      campaign's own point, the one the list rows carry (voeux) — never rounded so the same formation reads 3 km and 4 km
  RL6 open days: a date read on the page of ANOTHER BUT specialty (address with the BUT marker and a specialty word) is not the
      formation's (jpo.other_specialty_page on crafted addresses; --real, no served site date of a BUT cites another specialty's page)
  RL7 the year's total says which fee it counts when the fiche also prints a formation continue fee (no second amount)
  RL8 mutation test: every seeded bug is caught by the check it targets
Round 3 (audit 7, 88.4 / 100):
  RL9  an uncertain zone is ONE badge named for it (« Sécurité incertaine », pill and table badge), never « Vœu de sécurité » beside
       a separate « incertain »; a certain zone keeps its name
  RL10 the masters' jobs line NAMES up to 6 of their jobs (each once, escaped, linked to its job page, « par exemple »), the masters'
       fold says « Voir l'autre master » for one, the 2030 counts speak of « jeunes diplômés » (never « débutants »)
  RL11 a jobs list past 10 shows 8 and folds the others under a counted summary: every job is still there, once
  RL12 plain words: the tile reads « dont N solides (M avec encore plus de marge : « sécurité large ») », the header names the académie (« académie de … »),
       the card's fold says « Voir le détail », the year's total for a student outside terminale says the formation continue fee
       may be hers (no amount)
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
    def __init__(self, db: Path, real: bool = False, js: str | None = None, vie_round=None, jpo_rule=None):
        self.db, self.real = db, real
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.vie_round = vie_round            # a mutant's rounding of the cost card's point (None = the module's)
        self.jpo_rule = jpo_rule              # a mutant's page rule (None = jpo.other_specialty_page)


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def defs(js: str, names) -> str:
    return "\n".join(top(js, n) for n in names)


def node(prog: str, data=None):
    r = nodefile.run(["node", "-e", "const IN = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + prog],
                     input=json.dumps(data), capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(r.stderr[-600:])
    return json.loads(r.stdout)


# ------------------------------------------------------------------------------------------------------------- RL1 solid count
@check("RL1 the sécurité tile counts the solid ones; a solid safety is said")
def rl1(c: Ctx):
    bad = []
    cases = [[{"securite": 1, "cible": 0, "ambitieux": 2}, 0, 0, "vœu", 0], [{"securite": 3, "cible": 1, "ambitieux": 0}, 0, 0, "vœu", 2],
             [{"securite": 2, "cible": 0, "ambitieux": 0}, 0, 1, "vœu", 1], [{"securite": 0, "cible": 2, "ambitieux": 0}, 0, 0, "vœu", 0],
             [{"securite": 1, "cible": 0, "ambitieux": 0}, 0, 0, "vœu", None]]
    try:
        o = node("const zonePillHtml = (z) => `<span>${z}</span>`;\n" + defs(c.js, ["esc", "fmt", "ZONES", "zoneTiles", "solideCountTxt"])
            + "\nprocess.stdout.write(JSON.stringify({t: IN.map((a) => zoneTiles(...a)), s: [solideCountTxt(1), solideCountTxt(3)]}));", cases)
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    t, s = o["t"], o["s"]
    if "dont 0 solide<" not in t[0].replace("</span>", "<") and "dont 0 solide" not in t[0]:
        bad.append(("one non-solid sécurité", t[0][-200:]))
    if "dont 2 solides" not in t[1]:
        bad.append(("plural", t[1][-200:]))
    if "dont 1 solide" not in t[2] or "« sécurité large »" not in t[2]:
        bad.append(("with large", t[2][-200:]))
    if "solide" in t[3] or "solide" in t[4]:
        bad.append("a count shown with no sécurité or no count")
    if "1 vœu de sécurité solide :" not in s[0] or "3 vœux de sécurité solides" not in s[1] or "pas une garantie d'admission" not in s[0]:
        bad.append(("line", s))
    if any(re.search(r"\bs[ûu]re?s?\b", x) for x in t + s):
        bad.append("« sûre » in what a student reads")
    vx = top(c.js, "viewVoeux")
    if ', L.securite_sure)}' not in vx or '${L.securite_sure > 0 ? `<div class="info">${solideCountTxt(L.securite_sure)}</div>` : ""}' not in vx:
        bad.append("viewVoeux does not pass the count or print the line")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RL2 Plan B table
@check("RL2 Plan B's table stacked, every cell named, the estimate said")
def rl2(c: Ctx):
    bad = []
    pb = top(c.js, "loadPlanB")
    # owner, 2026-12-04 (phone-light version): one head and one row template (pbHead, pbRow), shared by the rows in sight and
    # the plans B folded on a phone
    if 'const pbHead = `<tr class="stack-head">' not in pb or pb.count('table = (l) => `<div class="scroll"><table class="stack">${pbHead}') != 1 or pb.count("<table") != 1:   # one table function (2027, sprint 9)
        bad.append("not a stacked table")
    m = re.search(r"const pbRow = \(a\) => `<tr>(.*?)</tr>`;", pb, re.S)
    if not m:
        return False, "no alternative row found"
    cells = re.findall(r"<td([^>]*)>", m.group(1))
    named = [x for x in cells if "data-label=" in x]
    # the first cell (the formation's name) and the action cell need no label; every other one does
    if len(cells) < 5 or len(named) < 4 or any("data-label" not in x for x in cells[1:5]):
        bad.append(("cells", cells))
    # audit 8: one head (the zone's rate); a bac techno / pro row whose rate has no published source says « estimation » itself
    if ('const pbEstim = (a) => (serie !== "bg" && !(a.taux_zone_source && zonePublie(a.taux_zone_source)) ? estimTag("", true, true) : "");' not in pb
            or "${a.taux_zone_source && isNum(a.taux_zone_source.propositions) ? ficheTxt(a.taux_zone_source) : pct1(tauxZone(a))}${pbEstim(a)}</td>" not in pb):
        bad.append("the bac techno / pro rate head does not say estimation")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RL3 card axis
@check("RL3 a sécurité under the official threshold says which rate it was read on")
def rl3(c: Ctx):
    bad = []
    cases = [[{"taux_acces_ens": 34}, "securite", {"ok": True, "serie": "bg"}], [{"taux_acces_ens": 34}, "securite", {"ok": True, "serie": "bt"}],
             [{"taux_acces_ens": 75}, "securite", {"ok": True, "serie": "bg"}], [{"taux_acces_ens": 34}, "cible", {"ok": True, "serie": "bg"}],
             [{"taux_acces_ens": 34}, "securite", {"ok": False, "serie": "bg"}], [{"taux_acces_ens": None}, "securite", {"ok": True, "serie": "bg"}],
             [{"taux_acces_ens": 69.9}, "securite", {"ok": True, "serie": "bp"}]]
    try:
        o = node(defs(c.js, ["ZONE_RULES", "speAxisTxt", "carteZaxis"]) + "\nconst esc = (s) => s; const isNum = (v) => typeof v === 'number'; const tauxZone = (f) => f.taux_acces_ens; const pct1 = (v) => v + ' %';" + "\nprocess.stdout.write(JSON.stringify(IN.map((a) => carteZaxis(...a))));", cases)
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    if "deux spécialités" not in o[0] or "pas sur ce taux officiel" not in o[0]:
        bad.append(("bg", o[0]))
    if any("taux de votre bac, publié sinon estimé" not in o[k] or "pas sur ce taux officiel" not in o[k] for k in (1, 6)):
        bad.append(("techno / pro", o[1], o[6]))
    if any(o[k] for k in (2, 3, 4, 5)):
        bad.append(("a line where nothing contradicts", o[2:6]))
    card = top(c.js, "carteFigures")                              # sprint A4: the figures block of the card
    if "${pos}</div>${carteZvue(carteZaxis(f, z, ctx))}" not in card or '${carteZvue(zx) === zx ? "" : zx}' not in top(c.js, "carteDetail"):   # option A (2026-12-13): under the two bubbles, full width
        bad.append("the card does not print it in the official rate's block")
    return not bad, f"{len(bad)} problems {bad}"


# ------------------------------------------------------------------------------------------------------------- RL4 jobs line
@check("RL4 the masters' jobs line above the jobs card")
def rl4(c: Ctx):
    tabs = re.search(r'\["emploi", "Emploi et métiers", `(.*?)`\]', c.js, re.S)
    ok = bool(tabs and re.search(r"\$\{lmJobsHint\(d\.licence_master\)\}\s*\$\{metiersCard\(d\.metiers\)\}", tabs.group(1)))
    said = "Les métiers ci-dessous sont ceux de la licence seule." in top(c.js, "lmJobsHint")
    return ok and said, f"above the jobs card {ok}, says the licence alone {said}"


# ------------------------------------------------------------------------------------------------------------- RL5 one point
def _cost_point(c: Ctx, con, cod):
    from suptracker import vie
    v = vie.for_formation(con, cod)
    if v is None:
        return None
    if c.vie_round is not None:
        return (round(v["lat"], c.vie_round), round(v["lon"], c.vie_round)) if v["lat"] is not None else None
    return (v["lat"], v["lon"]) if v["lat"] is not None else None


@check("RL5 the cost card's point is the list rows' point")
def rl5(c: Ctx):
    import duckdb
    if not c.db.exists():
        return True, "no warehouse"
    con = duckdb.connect(str(c.db), read_only=True)
    try:
        latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        n = 300 if c.real else 60
        rows = con.execute("""SELECT cod_aff_form, lat, lon FROM core.formation_year WHERE session = ? AND lat IS NOT NULL
                              ORDER BY hash(cod_aff_form) LIMIT ?""", [latest, n]).fetchall()
        bad, seen = [], 0
        for cod, lat, lon in rows:
            p = _cost_point(c, con, cod)
            if p is None:
                continue
            seen += 1
            if abs(p[0] - float(lat)) > 1e-6 or abs(p[1] - float(lon)) > 1e-6:
                bad.append((cod, p, (lat, lon)))
        return not bad and seen > 0, f"{seen} points compared; {len(bad)} differ {bad[:3]}"
    finally:
        con.close()


# ------------------------------------------------------------------------------------------------------------- RL6 BUT pages
PAGES = [("https://iut.example.fr/fr/accueil/portes-ouvertes-2027-b-u-t-gaco", "BUT - Informatique", True),
         ("https://iut.example.fr/fr/accueil/portes-ouvertes-2027-b-u-t-gaco", "BUT - Gestion administrative et commerciale des organisations", False),
         ("https://iut.example.fr/fr/accueil/orientation-venez-rencontrer-liut", "BUT - Informatique", False),
         ("https://iut.example.fr/jpo/but-gea", "BUT - Techniques de commercialisation", True),
         ("https://iut.example.fr/jpo/but-gea", "BUT - Gestion des entreprises et des administrations", False),
         ("https://iut.example.fr/jpo/but-info", "BUT - Informatique", False),
         ("https://iut.example.fr/jpo/infos-pratiques", "BUT - Informatique", False),
         ("https://lycee.example.fr/presentation-du-but-le-lundi", "BTS - Comptabilité et gestion", False),
         ("https://iut.example.fr/jpo/but-mt2e", "Métiers de la Transition et de l'Efficacité Énergétiques", False),   # plural (Codex)
         ("https://iut.example.fr/gea", "BUT - Informatique", False),                  # no BUT marker: not a specialty page
         (None, "BUT - Informatique", False), ("https://iut.example.fr/but-mmi", None, False)]


def _singular_mt2e(u, lab):
    from suptracker import jpo
    keep = jpo.BUT_PAGE["mt2e"]
    jpo.BUT_PAGE["mt2e"] = "metiers de la transition et de l efficacite energetique"
    try:
        return jpo.other_specialty_page(u, lab)
    finally:
        jpo.BUT_PAGE["mt2e"] = keep


@check("RL6 open days: another BUT specialty's page is not this formation's")
def rl6(c: Ctx):
    from suptracker import jpo
    rule = c.jpo_rule or jpo.other_specialty_page
    bad = [(u, lab, exp) for u, lab, exp in PAGES if rule(u, lab) != exp]
    if c.jpo_rule is None and "other_specialty_page(ref_url, label)" not in Path(jpo.__file__).read_text():
        bad.append("for_uais does not apply the rule")
    if c.real and c.db.exists() and not bad:
        import duckdb
        from datetime import date
        con = duckdb.connect(str(c.db), read_only=True)
        try:
            # every page name is spelt as SIES publishes a BUT label: its own page is never "another specialty's" (Codex: MT2E plural)
            labs = [r[0] for r in con.execute("SELECT DISTINCT fil_lib_voe_acc FROM core.formation_year WHERE fili = 'BUT'").fetchall() if r[0]]
            for k in jpo.BUT_PAGE:
                if all(rule(f"https://iut.example.fr/jpo/but-{k}", lab) for lab in labs):
                    bad.append(("no published label for the page", k))
            cs, p = jpo._src(con)
            if cs is not None:
                urls = [u for (u,) in cs.execute(f"SELECT DISTINCT ref_url FROM {p}jpo_date WHERE source IN ('site', 'site_agenda')").fetchall()
                        if u and re.search(r"(^|[^a-z])(but|b-u-t)([^a-z]|$)", u.lower())]
                for u in urls:
                    uais = [r[0] for r in cs.execute(f"SELECT DISTINCT uai FROM {p}jpo_date WHERE ref_url = ?", [u]).fetchall()]
                    for uai in uais:
                        cods = [r[0] for r in con.execute("""SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE cod_uai = ?
                                AND fili = 'BUT' AND session = (SELECT max(session) FROM core.formation_year)""", [uai]).fetchall()]
                        for cod in cods[:20]:
                            b = jpo.for_formation(con, cod, date.today()) or {}
                            lab = con.execute("SELECT fil_lib_voe_acc FROM core.formation_year WHERE cod_aff_form = ? ORDER BY session DESC LIMIT 1",
                                              [cod]).fetchone()[0]
                            for e in b.get("dates") or []:
                                if e.get("site") and rule(e["site"], lab):
                                    bad.append((cod, e["date"], e["site"]))
        finally:
            con.close()
    return not bad, f"{len(PAGES)} crafted addresses; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------------- RL7 FC total
@check("RL7 the year's total says which fee it counts")
def rl7(c: Ctx):
    cc = top(c.js, "coutCard")
    m = re.search(r'const FC_TOTAL = "([^"]*)";', c.js)
    ok_call = '${hasFc(fr) ? (isReo(store.get("profile", null)) ? `${FC_TOTAL_REO}.${fcQuote(fr)}` : FC_TOTAL) : ""}' in cc
    ok_text = bool(m and "formation initiale" in m.group(1) and "formation continue" in m.group(1) and not re.search(r"\d", m.group(1)))
    try:
        o = node(defs(c.js, ["FC_RE", "hasFc"]) + "\nprocess.stdout.write(JSON.stringify(IN.map(hasFc)));",
                 [{"lignes": [{"rubrique": "Formation continue", "texte": "9 000 €"}]}, {"lignes": [{"rubrique": "Droits", "texte": "175 €"}]}, None])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    ok_fn = o == [True, False, False]
    return ok_call and ok_text and ok_fn, f"total calls it {ok_call}, text names both fees without an amount {ok_text}, hasFc {o}"


# ------------------------------------------------------------------------------------------------------------- RL9 one badge
@check("RL9 an uncertain zone is one badge named for it")
def rl9(c: Ctx):
    bad = []
    stub = "const zoneMark = () => ''; const isLargeShown = () => false; const zoneHelp = () => ''; const zoneSerie = () => 'bg';\n"
    try:
        o = node(stub + defs(c.js, ["esc", "ZONES", "zonePillHtml", "zoneBadge", "fiabChip", "FIAB_HELP"]) + """
process.stdout.write(JSON.stringify({p: IN.map(([z, u]) => zonePillHtml(z, u, false)), b: IN.map(([z, u]) => zoneBadge(z, u, false, "bg"))}));""",
                 [["securite", True], ["cible", True], ["ambitieux", True], ["securite", False], ["cible", False]])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    want = ["Sécurité incertaine", "Cible incertaine", "Ambitieux incertain"]
    for k, w in enumerate(want):
        for kind in ("p", "b"):
            h = o[kind][k]
            if w not in h or h.count("<span") != 1 or "Vœu" in h or ">incertain<" in h:
                bad.append((kind, w, h[-160:]))
    if "sécurité<" not in o["p"][3] or "Vœu de sécurité<" not in o["b"][3] or "Vœu cible<" not in o["b"][4] or any("incertain" in o[k][i] for k in "pb" for i in (3, 4)):
        bad.append(("certain zone", o["p"][3], o["b"][3]))
    return not bad, f"{len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------------- RL10 masters' jobs
@check("RL10 the masters' jobs line names some of them; singular master; plain 2030 words")
def rl10(c: Ctx):
    bad = []
    job = lambda i, nom=None: {"id": f"MET.{i}", "nom": nom or f"métier {i}"}
    x = {"status": "ok", "mentions": [{"metiers": {"metiers": [job(1, "<img src=x>"), job(2), job(3)]}}, {"metiers": {"metiers": [job(2), job(4), job(5), job(6), job(7), job(8)]}},
                                      {"metiers": None}]}
    one = {"status": "ok", "mentions": [{"metiers": {"metiers": [job(9)]}}]}
    try:
        o = node(defs(c.js, ["esc", "fmt", "lmJobsHint"]) + "\nprocess.stdout.write(JSON.stringify(IN.map(lmJobsHint)));", [x, one, {"status": "ok", "mentions": []}])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    h = o[0]
    links = re.findall(r'href="#/metiers/(MET\.\d+)"', h)
    if links != ["MET.1", "MET.2", "MET.3", "MET.4", "MET.5", "MET.6"] or "par exemple" not in h or "…" not in h:
        bad.append(("examples", links, h[-300:]))
    if "<img" in h or "&lt;img src=x&gt;" not in h:
        bad.append("a job name unescaped")
    if ">8 métiers visés par ses 3 masters<" not in h:
        bad.append(("count", re.findall(r">([^<]*masters?)<", h)))
    if 'href="#/metiers/MET.9"' not in o[1] or "par exemple" in o[1] or o[2]:
        bad.append(("one job / none", o[1][-200:], o[2]))
    lm = top(c.js, "licenceMasterCard")
    if "débutants" in lm or "jeunes diplômés" not in lm:
        bad.append("2030 counts speak of « débutants »")
    if '"Voir l\'autre master"' not in lm or "rest.length > 1 ?" not in lm:
        bad.append("« Voir les 1 autres masters »")
    return not bad, f"{len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------------- RL11 jobs fold
@check("RL11 a long jobs list shows 8 and folds the others, every job kept once")
def rl11(c: Ctx):
    bad = []
    def card(n):
        return {"status": "ok", "cod": "1", "diplomes": [{"url": "https://www.onisep.fr/x", "libelle": "BTS X"}],
                "metiers": [{"id": f"MET.{i}", "nom": f"métier {i}", "url": "https://www.onisep.fr/m"} for i in range(n)]}
    try:
        o = node("const tip = () => ''; const ON_ACCES = {};\n" + defs(c.js, ["esc", "fmt", "metiersCard"])
                 + "\nprocess.stdout.write(JSON.stringify(IN.map(metiersCard)));", [card(26), card(10), card(11)])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    for h, n in zip(o, (26, 10, 11)):
        names = re.findall(r">métier (\d+)</a>", h)
        if sorted(map(int, names)) != list(range(n)):
            bad.append((n, "jobs lost or doubled", len(names)))
        folded = re.search(r'<details class="jobs-more"><summary class="small">Voir les (\d+) autres métiers</summary>(.*?)</details>', h, re.S)
        if n > 10:
            if not folded or int(folded.group(1)) != n - 8 or len(re.findall(r"<li>", folded.group(2))) != n - 8:
                bad.append((n, "fold", folded and folded.group(1)))
        elif "jobs-more" in h:
            bad.append((n, "folded a short list"))
    return not bad, f"{len(bad)} problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------------- RL12 plain words
@check("RL12 tile wording, académie named, fold labelled, adult fee note")
def rl12(c: Ctx):
    bad = []
    try:
        o = node("const zonePillHtml = (z) => `<span>${z}</span>`;\n" + defs(c.js, ["esc", "fmt", "ZONES", "zoneTiles"])
                 + "\nprocess.stdout.write(JSON.stringify(IN.map((a) => zoneTiles(...a))));",
                 [[{"securite": 2}, 0, 2, "vœu", 2], [{"securite": 2}, 0, 1, "vœu", None]])
    except Exception as e:  # noqa: BLE001
        return False, f"does not run: {str(e)[-300:]}"
    if "dont 2 solides (toutes avec encore plus de marge : « sécurité large »)" not in o[0] or "dont 2 solides, dont" in o[0] or " et 2 « sécurité large »" in o[0]:
        bad.append(("solid + large", o[0][-200:]))
    if ", dont 1 « sécurité large »" not in o[1]:
        bad.append(("large alone", o[1][-200:]))
    vf = top(c.js, "viewFormation")
    if " : esc(r.ville_etab)}${lieuxTxt(d.lieux)} · académie ${acadDe(r.acad_mies)} · " not in vf:
        bad.append("the header prints the académie bare (« Nantes · Nantes »)")
    if 'summary class="small">Détail<span class="sr-only"> : ' not in top(c.js, "carteMore"):
        bad.append("the card's fold does not say it opens")
    m = re.search(r'const FC_TOTAL_REO = "([^"]*)";', c.js)
    if not m or "reprenez vos études" not in m.group(1) or "formation continue" not in m.group(1) or re.search(r"\d", m.group(1)):
        bad.append(("adult fee note", m and m.group(1)))
    return not bad, f"{len(bad)} problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------------- RL8 mutation test
def _js_mut(js: str, old: str, new: str) -> str:
    assert js.count(old) >= 1, old
    return js.replace(old, new, 1)


def mutants(js: str):
    yield "RL1", "solid count dropped", dict(js=_js_mut(js, "const so = typeof sure", "const so = false && typeof sure"))
    yield "RL1", "plural lost", dict(js=_js_mut(js, ', dont ${fmt(sure)} solide${sure > 1 ? "s" : ""}', ", dont ${fmt(sure)} solide"))
    yield "RL1", "count not passed", dict(js=_js_mut(js, ', L.securite_sure)}', ")}"))
    yield "RL1", "« sûre » again", dict(js=_js_mut(js, "de sécurité solide${n > 1", "de sécurité sûre${n > 1"))
    yield "RL2", "table back to plain", dict(js=_js_mut(js, 'const pbHead = `<tr class="stack-head"><th>Formation</th><th>Zone</th><th class="num">${pbRateHead}',
                                                       'const pbHead = `<tr><th>Formation</th><th>Zone</th><th class="num">${pbRateHead}'))
    yield "RL2", "a figure cell unnamed", dict(js=_js_mut(js, '<td class="num" data-label="${pbRateHead}">', '<td class="num">'))
    yield "RL2", "estimate unsaid", dict(js=_js_mut(js, ": pct1(tauxZone(a))}${pbEstim(a)}</td>", ": pct1(tauxZone(a))}</td>"))
    yield "RL2", "estimate said on a published rate", dict(js=_js_mut(js, '!(a.taux_zone_source && zonePublie(a.taux_zone_source))', "true"))
    yield "RL3", "line on every sécurité", dict(js=_js_mut(js, ' || !(f.taux_acces_ens < ZONE_RULES.securite_access)) return "";', ') return "";'))
    yield "RL3", "line with no official rate", dict(js=_js_mut(js, ' || typeof f.taux_acces_ens !== "number"', ""))
    yield "RL3", "line without a profile", dict(js=_js_mut(js, 'if (!ctx.ok || z !== "securite"', 'if (z !== "securite"'))
    yield "RL3", "card does not call it", dict(js=_js_mut(js, "${pos}</div>${carteZvue(carteZaxis(f, z, ctx))}", "${pos}</div>"))
    yield "RL3", "the axis said nowhere when it only explains", dict(js=_js_mut(js, '${carteZvue(zx) === zx ? "" : zx}', ""))
    yield "RL4", "line back under the cards", dict(js=_js_mut(js, "  ${lmJobsHint(d.licence_master)}\n  ${metiersCard(d.metiers)}\n  ${apresCard(d.observee, d.robustesse)}\n  ${insertionCard(d.insertion)}\n",
                                                               "  ${metiersCard(d.metiers)}\n  ${apresCard(d.observee, d.robustesse)}\n  ${insertionCard(d.insertion)}\n  ${lmJobsHint(d.licence_master)}\n"))
    yield "RL5", "point rounded to 4 decimals", dict(vie_round=4)
    yield "RL6", "every BUT page kept", dict(jpo_rule=lambda u, lab: False)
    yield "RL6", "MT2E spelt in the singular", dict(jpo_rule=_singular_mt2e)
    yield "RL6", "every BUT-marked page dropped", dict(jpo_rule=lambda u, lab: bool(u and lab and re.search(r"b-u-t|(^|[^a-z])but([^a-z]|$)", u.lower())))
    yield "RL7", "total silent", dict(js=_js_mut(js, '${hasFc(fr) ? (isReo(store.get("profile", null)) ? `${FC_TOTAL_REO}.${fcQuote(fr)}` : FC_TOTAL) : ""}', ""))
    yield "RL9", "« incertain » back beside the zone", dict(js=_js_mut(js, '${esc(name)}${L ? " large" : ""}</span>${fiabChip(fiab)}`;',
                                                                     '${esc(zz.label)}${L ? " large" : ""}</span>${uncertain ? \' <span class="badge">incertain</span>\' : ""}`;'))
    yield "RL9", "pill ignores the uncertain name", dict(js=_js_mut(js, "(uncertain && zz.unc) || zz.label.replace(/^Vœu /", "(false && zz.unc) || zz.label.replace(/^Vœu /"))
    yield "RL10", "job names unescaped", dict(js=_js_mut(js, ">${esc(e.nom)}</a>`).join", ">${e.nom}</a>`).join"))
    yield "RL10", "a job named twice", dict(js=_js_mut(js, "if (e && e.id && !seen.has(e.id)) seen.set(e.id, e);", "if (e && e.id) seen.set(e.id + \"#\" + seen.size, e);"))
    yield "RL10", "no example", dict(js=_js_mut(js, '${n > 1 ? `, par exemple : ${ex}', '${n > 1 ? `${""}'))
    yield "RL10", "« les 1 autres masters »", dict(js=_js_mut(js, '${rest.length > 1 ? `Voir les ${fmt(rest.length)} autres masters` : "Voir l\'autre master"}', "Voir les ${fmt(rest.length)} autres masters"))
    yield "RL10", "« débutants » again", dict(js=_js_mut(js, '"où les jeunes diplômés ne suffiraient pas à pourvoir les postes"', '"où les débutants ne suffiraient pas"'))
    yield "RL11", "folded jobs dropped", dict(js=_js_mut(js, 'autres métiers</summary><ul class="small">${li.slice(8).join("")}</ul>', 'autres métiers</summary><ul class="small"></ul>'))
    yield "RL11", "short list folded", dict(js=_js_mut(js, "${li.length <= 10 ?", "${li.length <= 0 ?"))
    yield "RL12", "two « dont »", dict(js=_js_mut(js, '(so ? ` (${large === sure', '(false ? ` (${large === sure'))
    yield "RL12", "académie bare", dict(js=_js_mut(js, " : esc(r.ville_etab)}${lieuxTxt(d.lieux)} · académie ${acadDe(r.acad_mies)} · ", " : esc(r.ville_etab)}${lieuxTxt(d.lieux)} · ${esc(acadLabel(r.acad_mies))} · "))
    yield "RL12", "fold unlabelled", dict(js=_js_mut(js, 'summary class="small">Détail<span class="sr-only"> : ', 'summary class="small">'))
    yield "RL12", "adult note with an amount", dict(js=_js_mut(js, "souvent plus élevé) peut être celui qui vous concerne", "souvent plus élevé) de 9 000 € peut être celui qui vous concerne"))
    yield "RL7", "an amount typed", dict(js=_js_mut(js, '(le tarif de formation continue, souvent plus élevé, est indiqué plus loin)"', '(le tarif de formation continue est de 9 000 €)"'))


@check("RL8 mutation test")
def rl8(c: Ctx):
    missed, n = [], 0
    for target, name, kw in mutants(c.js):
        n += 1
        m = Ctx(c.db, False, js=kw.get("js", c.js), vie_round=kw.get("vie_round"), jpo_rule=kw.get("jpo_rule"))
        fn = next(f for f in CHECKS if f.check_name.split()[0] == target)
        try:
            ok, _ = fn(m)
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            missed.append(f"{target}: {name}")
    return not missed, f"{n - len(missed)}/{n} mutants caught; missed {missed}"


def run(db: Path | None = None, real: bool = False, checks: set | None = None) -> list[dict]:
    c = Ctx(db or ROOT / "data" / "suptracker.duckdb", real)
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
    ap.add_argument("--checks", default="")
    a = ap.parse_args(argv)
    res = run(a.db, a.real, set(filter(None, a.checks.split(","))) or None)
    for r in res:
        print(("PASS" if r["ok"] else "FAIL"), r["check"], "—", r["detail"], f"({r['s']} s)")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
