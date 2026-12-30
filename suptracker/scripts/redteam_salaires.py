"""Red team of PR S1 (owner, 2026-12-01): « Combien gagnent les diplômés ? » on a formation page.

    python scripts/redteam_salaires.py [--db data/suptracker.duckdb] [--real]

Always run on a CRAFTED warehouse (every edge case: a masked median, a diploma published in two parts, a pooled class, a
salary class older than the employment class, a closed master, a school with no Paysage id, the BUT); with --real, also
on the committed warehouse.

  SA1 independent re-derivation (own SQL): the salary class per diploma type, the university's masters of the discipline
      with their three published values, the totals, « toute licence générale », the school totals; nothing else served
  SA2 invariants: q1 <= median <= q3 on every served row; a masked value is never a number; the masters are never sorted
      by a salary (leavers, then label); every row's class is its type's salary class; the BUT says « non publié »
  SA3 page (Node): hostile labels escaped, the three values printed as published (« € »), a masked row says so, the
      Céreq block (3 and 6 years) with « pas ramené à un temps plein », the Céreq card no longer prints the income
      (one figure, one place), every figure cell has a data-label, never « vous gagnerez » outside its negation, vouvoiement
  SA4 wiring: the API serves `salaires`, the card sits in « Emploi et métiers » after the insertion card, the method text
      says the horizon, full time, France, the older classes and the BUT
  SA5 mutation test: seeded bugs, each caught
"""
from __future__ import annotations

import argparse
import inspect
import json
import re
import shutil
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)

from suptracker import salaires as S  # noqa: E402
from suptracker import success as SU  # noqa: E402
import nodefile  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
HOSTILE = "<img src=x onerror=alert(1)>"
CHECKS = []
PAYSAGE = {"UNIV A": "PA", "UNIV B": "PB"}


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


# ---------------------------------------------------------------------------------------------------- crafted warehouse
COLS = ("id_paysage", "uo_lib", "type_diplome", "diplome", "libelle", "sectdis_lib", "discipline", "promo", "last_year", "pooled",
        "nb_sortants_18", "nb_sortants_en_emploi_sal_fr_18", "salaire_q1_18", "salaire_q2_18", "salaire_q3_18", "masked")


def _r(pid, typ, dip, lib, year, q2, disc="droit", n=100, sect="S", pooled=False, masked=None, promo=None):
    q = (None, None, None) if q2 is None else (q2 - 300, q2, q2 + 400)
    return (pid, pid, typ, dip, lib, sect, disc, promo or str(year), year, pooled, n, int(n * 0.7), *q, json.dumps(masked or {}))


def crafted() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core; CREATE SCHEMA ref")
    con.execute(f"""CREATE TABLE core.insersup ({', '.join(f'{c} ' + ('INTEGER' if c == 'last_year' else 'BOOLEAN' if c == 'pooled'
                 else 'DOUBLE' if c.startswith(('nb_', 'salaire')) else 'VARCHAR') for c in COLS)})""")
    M, L, I, V = S.MASTER, S.LICENCE, S.INGE, S.VISE[4]
    rows = [
        # national rows: the salary class is 2022 (2024 has employment only)
        _r("all", M, "all", "Tout master LMD", 2022, 2250, n=80000), _r("all", M, "all", "Tout master LMD", 2024, None, n=80000),
        _r("all", L, "all", "Toute licence générale", 2022, 1690, n=25000), _r("all", I, "all", "Tout diplôme d'ingénieur", 2022, 2630, n=38000),
        _r("all", V, "all", "Tout diplôme visé", 2022, 2670, n=30000),
        # university A, droit: two masters with salaries (one hostile label), one masked, one in two parts, one closed (2019),
        # one of another discipline, one pooled; its totals
        _r("PA", M, "M1", f"DROIT PRIVE {HOSTILE}", 2022, 2100, n=40), _r("PA", M, "M2", "DROIT PUBLIC", 2022, 2300, n=120),
        _r("PA", M, "M3", "DROIT SOCIAL", 2022, None, n=15, masked={"salaire_q2_18": "nd"}),
        _r("PA", M, "M4", "DROIT DES AFFAIRES", 2022, 2400, n=30), _r("PA", M, "M4", "DROIT DES AFFAIRES", 2022, 2500, n=25),
        _r("PA", M, "M5", "DROIT NOTARIAL", 2019, 2000, n=60), _r("PA", M, "M6", "MATHEMATIQUES", 2022, 2600, disc="sciences"),
        _r("PA", M, "M7", "DROIT PENAL", 2022, 2700, n=12, pooled=True, promo="2021&2022"),
        _r("PA", M, "M1", f"DROIT PRIVE {HOSTILE}", 2024, None, n=45),     # the employment class: never the salary row
        _r("PA", M, "all", "Tout master LMD", 2022, 2200, n=600), _r("PA", L, "all", "Toute licence générale", 2022, 1650, n=300),
        # university B: no salary at all (the masters exist, masked)
        _r("PB", M, "M1", "DROIT", 2022, None, masked={"salaire_q2_18": "nd"}),
        # schools: E1 has an engineering total, E2 a visé total, E3 none
        _r("E1", I, "all", "Tout diplôme d'ingénieur", 2022, 2700, n=130), _r("E2", V, "all", "Tout diplôme visé", 2022, 2800, n=78),
        _r("E3", I, "all", "Tout diplôme d'ingénieur", 2022, None, masked={"salaire_q2_18": "nd"}),
    ]
    con.executemany(f"INSERT INTO core.insersup VALUES ({', '.join('?' * len(COLS))})", rows)
    con.execute("CREATE TABLE core.licence_success_link (session INTEGER, cod_aff_form VARCHAR, etab VARCHAR, discipline VARCHAR, lien VARCHAR)")
    con.executemany("INSERT INTO core.licence_success_link (session, cod_aff_form, etab, discipline) VALUES (?, ?, ?, ?)",
                    [(2025, "L1", "UNIV A", "droit"), (2025, "L2", "UNIV B", "droit"), (2025, "L3", "UNIV Z", "droit")])
    con.execute("CREATE TABLE ref.formation_etablissement (session INTEGER, cod_aff_form VARCHAR, id_resolu VARCHAR)")
    con.executemany("INSERT INTO ref.formation_etablissement VALUES (?, ?, ?)",
                    [(2025, "I1", "E1"), (2025, "C1", "E2"), (2025, "I3", "E3"), (2025, "I4", None)])
    con.execute("CREATE TABLE core.formation_year (session INTEGER, cod_aff_form VARCHAR, fili VARCHAR, contrat_etab VARCHAR)")
    con.executemany("INSERT INTO core.formation_year VALUES (2025, ?, ?, ?)",
                    [("L1", "Licence", "Public"), ("L2", "Licence", "Public"), ("L3", "Licence", "Public"), ("L4", "Licence", "Privé"),
                     ("I1", "Ecole d'Ingénieur", "Public"), ("C1", "Ecole de Commerce", "Privé"), ("I3", "Ecole d'Ingénieur", "Public"),
                     ("I4", "Ecole d'Ingénieur", "Public"), ("B1", "BUT", "Public"), ("T1", "BTS", "Public")])
    return con


class Ctx:
    def __init__(self, db: Path | None, real: bool, js: str | None = None, api: str | None = None):
        self.real = real
        self.con = duckdb.connect(str(db), read_only=True) if real else crafted()
        self.paysage = SU.SIES_PAYSAGE if real else PAYSAGE
        self.js = js if js is not None else (STATIC / "app.js").read_text()
        self.api = api if api is not None else apitext.API.read_text()
        self.latest = self.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        q = f"""SELECT cod_aff_form, fili, contrat_etab FROM core.formation_year WHERE session = {self.latest}
                AND fili IN ('Licence', 'Licence_Las', 'Ecole d''Ingénieur', 'Ecole de Commerce', 'BUT', 'BTS') ORDER BY cod_aff_form"""
        rows = self.con.execute(q).fetchall()
        self.forms = rows[:: max(1, len(rows) // 400)] if real else rows

    def block(self, cod, fili, contrat):
        if fili in SU.LICENCE_FILI:
            return S.for_licence(self.con, cod, contrat, paysage=self.paysage)
        return S.for_formation(self.con, cod, fili, contrat)


# ------------------------------------------------------------------------------------- the red team's own reading
def own_year(con, typ):
    r = con.execute("""SELECT max(last_year) FROM core.insersup WHERE id_paysage = 'all' AND diplome = 'all' AND type_diplome = ?
                       AND salaire_q2_18 IS NOT NULL""", [typ]).fetchone()
    return r[0]


def own_values(con, pid, typ, year, dip_all: bool, disc=None):
    """{(diplome, label, sector): (q1, q2, q3, n)} of the rows published ONCE in class `year` (several = no figure)."""
    sql = """SELECT diplome, libelle, sectdis_lib, salaire_q1_18, salaire_q2_18, salaire_q3_18, nb_sortants_18 FROM core.insersup
             WHERE id_paysage = ? AND type_diplome = ? AND last_year = ? AND """ + ("diplome = 'all'" if dip_all else "diplome <> 'all' AND discipline = ?")
    args = [pid, typ, year] + ([] if dip_all else [disc])
    seen: dict = {}
    for d, lib, sect, a, b, c, n in con.execute(sql, args).fetchall():
        seen.setdefault((d, lib, sect), []).append((a, b, c, n))
    return {k: v[0] for k, v in seen.items() if len(v) == 1}, {k for k, v in seen.items() if len(v) > 1}


def triple(x):
    return None if x is None else (x["q1"], x["mediane"], x["q3"])


@check("SA1 independent re-derivation: salary class, the university's masters of the discipline, totals, licence, schools")
def sa1(c: Ctx):
    bad, n = [], 0
    ym, yl = own_year(c.con, S.MASTER), own_year(c.con, S.LICENCE)
    for cod, fili, contrat in c.forms:
        b = c.block(cod, fili, contrat)
        n += 1
        if fili in SU.LICENCE_FILI:
            link = c.con.execute("SELECT etab, discipline FROM core.licence_success_link WHERE cod_aff_form = ? ORDER BY session DESC LIMIT 1",
                                 [cod]).fetchone()
            pid = c.paysage.get(link[0]) if link else None
            fr = own_values(c.con, "all", S.MASTER, ym, True)[0].get(("all", "Tout master LMD", "Tous secteurs disciplinaires" if c.real else "S"))
            if b["annee"] != ym:
                bad.append(f"{cod}: class {b['annee']} vs {ym}")
            if fr and triple(b["france"]) != fr[:3]:
                bad.append(f"{cod}: France {triple(b['france'])} vs {fr[:3]}")
            if contrat != "Public" or pid is None or not link:
                if b["status"] != "non_rattachee" or b["masters"]:
                    bad.append(f"{cod}: not linked yet served {b['status']}")
                continue
            vals, parts = own_values(c.con, pid, S.MASTER, ym, False, link[1]) if link[1] else ({}, set())
            want = {(k[1]): v[:3] for k, v in vals.items() if v[1] is not None}
            got = {m["libelle"]: triple(m) for m in b["masters"]}
            if got != want:
                bad.append(f"{cod}: masters {sorted(got)[:3]} vs {sorted(want)[:3]}")
            if b["sans_salaire"] != sum(1 for v in vals.values() if v[1] is None):
                bad.append(f"{cod}: {b['sans_salaire']} without salary")
            if set(b["en_parties"]) != {k[1] for k in parts}:
                bad.append(f"{cod}: parts {b['en_parties']}")
            tot = own_values(c.con, pid, S.MASTER, ym, True)[0]
            if (triple(b["total"]) if b["total"] else None) != (next(iter(tot.values()))[:3] if len(tot) == 1 else None):
                bad.append(f"{cod}: university total")
            lic = own_values(c.con, pid, S.LICENCE, yl, True)[0]
            lv = next(iter(lic.values()))[:3] if len(lic) == 1 else None
            if (triple(b["licence"]) if b["licence"] else None) != (lv if lv and lv[1] is not None else None):
                bad.append(f"{cod}: university licence {triple(b['licence'])} vs {lv}")
        elif fili in S.FILI_ECOLE:
            r = c.con.execute("""SELECT id_resolu FROM ref.formation_etablissement WHERE cod_aff_form = ? AND id_resolu IS NOT NULL
                                 ORDER BY session DESC LIMIT 1""", [cod]).fetchone()
            pid = r[0] if r else None
            want = []
            for t in S.FILI_ECOLE[fili]:
                y = own_year(c.con, t)
                own = own_values(c.con, pid, t, y, True)[0] if pid else {}
                if len(own) == 1 and next(iter(own.values()))[1] is not None:
                    want.append((t, next(iter(own.values()))[:3]))
            got = [(l["type_diplome"], triple(l["ecole"])) for l in b["lignes"]]
            if got != want:
                bad.append(f"{cod}: school lines {got} vs {want}")
            if b["status"] != ("ok" if want else "non_rattachee" if pid is None else "non_publie"):
                bad.append(f"{cod}: status {b['status']}")
        elif fili == "BUT":
            if b != {"kind": "but", "status": "non_publie"}:
                bad.append(f"{cod}: BUT {b}")
        elif b is not None:
            bad.append(f"{cod}: {fili} served {b}")
    if not c.real:
        b = c.block("L1", "Licence", "Public")
        if [m["libelle"] for m in b["masters"]] != ["DROIT PUBLIC", f"DROIT PRIVE {HOSTILE}", "DROIT PENAL"] or b["en_parties"] != ["DROIT DES AFFAIRES"]:
            bad.append(f"crafted L1: {[m['libelle'] for m in b['masters']]} {b['en_parties']}")
    return not bad and n > 0, f"{n} formations; {bad[:3]}"


@check("SA2 invariants: q1 <= median <= q3, masked never a number, never sorted by salary, one salary class, BUT said")
def sa2(c: Ctx):
    bad, rows = [], 0
    for cod, fili, contrat in c.forms:
        b = c.block(cod, fili, contrat)
        if not b:
            continue
        served = []
        if b.get("kind") == "licence":
            served = [*b["masters"], b["total"], b["france"], b["licence"], b["licence_france"]]
            order = [(-(m["sortants"] or 0), m["libelle"] or "") for m in b["masters"]]
            if order != sorted(order):
                bad.append(f"{cod}: masters not in leavers order")
            if any(m["annee"] != b["annee"] for m in b["masters"]):
                bad.append(f"{cod}: a master of another class")
        elif b.get("kind") == "ecole":
            served = [x for l in b["lignes"] for x in (l["ecole"], l["france"])]
        for x in filter(None, served):
            rows += 1
            q = [x["q1"], x["mediane"], x["q3"]]
            if x["mediane"] is not None and not (q[0] is None or q[0] <= q[1]) or (x["mediane"] is not None and q[2] is not None and q[2] < q[1]):
                bad.append(f"{cod}: {x['libelle']} {q}")
            if x["masque"] and x["mediane"] is not None:
                bad.append(f"{cod}: masked yet {x['mediane']}")
    return not bad and rows > 0, f"{rows} served rows; {bad[:3]}"


SAL_NAMES = ("esc", "fmt", "tip", "SAL_H", "salEur", "salRow", "SAL_HEAD", "SAL_NOTE", "SAL_SRC", "salCereq", "salairesCard")


def defs(js: str, names) -> str:
    out = []
    for n in names:
        m = re.search(rf"^(?:async )?function {re.escape(n)}\(|^(?:const|let) {re.escape(n)}\b", js, re.M)
        if not m:
            raise RuntimeError(f"{n} not found in app.js")
        if js[m.start():].startswith(("const", "let")):
            end = m.start()
            while True:
                end = js.index("\n", end) + 1
                part = js[m.start():end]
                if part.count("{") == part.count("}") and part.count("(") == part.count(")") and part.count("[") == part.count("]") \
                        and part.rstrip().endswith(";"):
                    break
            out.append(part)
        else:
            out.append(js[m.start(): js.find("\n}", m.start()) + 2])
    return "\n".join(out)


def node(prog: str, data):
    n = shutil.which("node")
    if not n:
        return None
    r = nodefile.run([n, "-e", prog], input=json.dumps(data), capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise RuntimeError(r.stderr[-800:])
    return json.loads(r.stdout)


CEREQ = {"status": "ok", "generation": "2017", "enquetes": {"3": "2020", "6": "2023"},
         "groupe": {"label": f"Licence {HOSTILE}", "valeurs": {"a3ans": {"revenu_travail": 1510}, "a6ans": {"revenu_travail": 1830}}},
         "suite": None, "ensemble": {"label": "tous", "valeurs": {"a3ans": {"revenu_travail": 1600}, "a6ans": {"revenu_travail": 1900}}}}


@check("SA3 page (Node): escaped, values as published, masked said, Céreq 3/6 years not full time, one figure one place, labels")
def sa3(c: Ctx):
    con = crafted()
    cases = {"licence": S.for_licence(con, "L1", "Public", paysage=PAYSAGE), "nolink": S.for_licence(con, "L3", "Public", paysage=PAYSAGE),
             "ecole": S.for_ecole(con, "I1", "Ecole d'Ingénieur"), "but": {"kind": "but", "status": "non_publie"}}
    prog = "var META = { methodology: { salaires: 'méthode' } };\n" + defs(c.js, SAL_NAMES) + """
      const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
      const out = {};
      for (const k of Object.keys(D.cases)) out[k] = salairesCard(D.cases[k], D.cereq);
      out.cereqOnly = salairesCard(null, D.cereq);
      out.none = salairesCard(null, null);
      out.masked = salRow("Master X", { mediane: null, masque: true, annee: 2022, pooled: false });
      process.stdout.write(JSON.stringify(out));"""
    out = node(prog, {"cases": cases, "cereq": CEREQ})
    if out is None:
        return True, "node absent: not run"
    out = {k: v.replace("\u202f", "\u00a0") for k, v in out.items()}     # fr-FR groups thousands with a narrow space
    bad = []
    allh = "".join(out.values())
    if "<img" in allh:
        bad.append("a hostile label printed raw")
    lic = out["licence"]
    for v in ("1 800 €", "2 100 €", "2 500 €", "2 250 €", "1 690 €"):
        if v not in lic:
            bad.append(f"value {v!r} not printed")
    if "DROIT DES AFFAIRES" not in lic or "plusieurs parties" not in lic:
        bad.append("the diploma in parts is not named")
    if "sans salaire publié" not in lic:
        bad.append("the masked master is not counted")
    if "deux promotions réunies" not in lic:
        bad.append("the pooled class is not said")
    if "Si vous vous arrêtez après la licence" not in lic:
        bad.append("the licence rows are missing")
    if "1 510 €" not in out["cereqOnly"] or "1 830 €" not in out["cereqOnly"] or "pas ramené à un temps plein" not in out["cereqOnly"]:
        bad.append("Céreq 3/6 years or its full-time caveat missing")
    if "ramené à un temps plein" not in lic or "en emploi salarié en France 18 mois" not in lic or "pas ce que vous gagnerez" not in lic:
        bad.append("InserSup caveats missing")
    if "ne publie pas de salaire pour le BUT" not in out["but"]:
        bad.append("the BUT sentence is missing")
    if "toutes voies d'entrée confondues" not in out["ecole"] or "2 700 €" not in out["ecole"]:
        bad.append("school line or its caveat missing")
    if "France entière" not in out["nolink"]:
        bad.append("an unlinked licence does not say France")
    if "masqué par le ministère" not in out["masked"]:
        bad.append("a masked value is not said masked")
    if out["none"] != "":
        bad.append("an empty card is drawn")
    for k, h in out.items():
        for td in re.findall(r"<td[^>]*>", h):
            if "data-label" not in td:
                bad.append(f"{k}: a cell without data-label")
                break
        txt = re.sub(r"pas ce que vous gagnerez", "", h)
        if re.search(r"vous gagnerez|\btu\b|\bton\b|\bta\b|\btes\b", txt):
            bad.append(f"{k}: a promise or tutoiement")
    cq = c.js[c.js.index("const CQ_ROWS = ["): c.js.index("];", c.js.index("const CQ_ROWS = ["))]
    if "revenu_travail" in cq:
        bad.append("the Céreq card still prints the income (two places)")
    return not bad, f"{len(out)} renders; {bad[:4]}"


@check("SA4 wiring: API serves `salaires`, card in « Emploi et métiers » after the insertion card, method text complete")
def sa4(c: Ctx):
    bad = []
    if '"salaires": SAL.for_formation(' not in c.api:
        bad.append("the API does not serve salaires")
    tab = c.js[c.js.index('["emploi", "Emploi et métiers"'):]
    tab = tab[: tab.index("`]")]
    if not re.search(r"insertionCard\(d\.insertion\)[\s\S]*salairesCard\(d\.salaires, d\.cereq\)", tab):
        bad.append("the card is not after the insertion card in « Emploi et métiers »")
    i = c.api.find('    "salaires": (\n')
    block = c.api[i: c.api.index("),\n", i)] if i >= 0 else ""
    text = "".join(re.findall(r'"(.*)"', block.split("\n", 1)[1])) if block else ""
    for w in ("18 mois", "temps plein", "en France", "promotions plus anciennes", "BUT", "Céreq", "pas ce que vous gagnerez"):
        if w not in text:
            bad.append(f"method text lacks {w!r}")
    return not bad, f"{bad[:4]}"


def _py_mutant(fn_name: str, old: str, new: str):
    src = inspect.getsource(getattr(S, fn_name))
    if old not in src:
        return None
    ns = dict(vars(S))
    exec(src.replace(old, new, 1), ns)  # noqa: S102 - the module's own source, one line changed
    return ns[fn_name]


@check("SA5 mutation test: each seeded bug is caught")
def sa5(c: Ctx):
    missed = []
    py = [
        ("salary class = the employment class", "view", None, None),
        ("masters sorted by salary", "for_licence", "shown.sort(key=lambda m: (-(m[\"sortants\"] or 0), m[\"libelle\"] or \"\"))",
         "shown.sort(key=lambda m: -(m[\"mediane\"] or 0))"),
        ("a diploma in parts served", "_one", "(one if len(g) == 1 else parts).append(g[0])", "one.append(g[0])"),
        ("masked masters shown", "for_licence", 'shown = [m for m in ms if m["mediane"] is not None]', "shown = ms"),
        ("another discipline's masters", "for_licence", "diplome <> 'all' AND discipline = ?\", [pid, MASTER, disc]",
         "diplome <> 'all' AND discipline <> ?\", [pid, MASTER, disc]"),
        ("q1 and q3 swapped", "view", '"q1": vals["salaire_q1"], "mediane": vals["salaire_q2"], "q3": vals["salaire_q3"]',
         '"q1": vals["salaire_q3"], "mediane": vals["salaire_q2"], "q3": vals["salaire_q1"]'),
        ("school without its own id served France", "for_ecole", "own = _total(con, pid, t, year) if pid else None", "own = _total(con, pid or 'all', t, year)"),
        ("BUT given a figure", "for_formation", 'return {"kind": "but", "status": "non_publie"}', "return for_ecole(con, cod, \"Ecole d'Ingénieur\")"),
    ]
    for name, fn, old, new in py:
        if fn == "view" and old is None:            # the salary class read without « salaire_q2 IS NOT NULL »
            saved = S.salary_year
            S.salary_year = lambda con, t: con.execute("SELECT max(last_year) FROM core.insersup WHERE id_paysage = 'all' AND diplome = 'all' AND type_diplome = ?", [t]).fetchone()[0]
            try:
                caught = not sa1(c)[0]
            except Exception:  # noqa: BLE001
                caught = True
            finally:
                S.salary_year = saved
            if not caught:
                missed.append(name)
            continue
        m = _py_mutant(fn, old, new)
        if m is None:
            missed.append(name + " (mutant not applied)")
            continue
        saved = getattr(S, fn)
        setattr(S, fn, m)
        try:
            caught = not (sa1(c)[0] and sa2(c)[0])
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            setattr(S, fn, saved)
        if not caught:
            missed.append(name)
    js = [
        ("a label unescaped", lambda s: s.replace("salRow(`Master ${esc(m.libelle)}`, m)", "salRow(`Master ${m.libelle}`, m)", 1)),
        ("the median dropped", lambda s: s.replace("<strong>${salEur(x.mediane)}</strong>", "<strong>—</strong>", 1)),
        ("masked shown as non publié", lambda s: s.replace('x.masque ? "masqué par le ministère (trop peu de diplômés)" : "non publié"', '"non publié"', 1)),
        ("Céreq full-time caveat dropped", lambda s: s.replace(" (temps partiel compris : il n'est pas ramené à un temps plein)", "", 1)),
        ("the promise", lambda s: s.replace("pas ce que vous gagnerez", "ce que vous gagnerez", 1)),
        ("income back in the Céreq card", lambda s: s.replace('const CQ_ROWS = [   // [horizon, indicator, label, denominator]\n',
                                                             'const CQ_ROWS = [   // [horizon, indicator, label, denominator]\n  ["a6ans", "revenu_travail", "Revenu", "x"],\n', 1)),
        ("a cell without data-label", lambda s: s.replace('<td class="num" data-label="Un quart gagnait plus de">', '<td class="num">', 1)),
        ("card out of its tab", lambda s: s.replace("  ${salairesCard(d.salaires, d.cereq)}\n", "", 1)),
    ]
    orig = c.js
    for name, mut in js:
        m = mut(orig)
        if m == orig:
            missed.append(name + " (mutant not applied)")
            continue
        c.js = m
        try:
            caught = not (sa3(c)[0] and sa4(c)[0])
        except Exception:  # noqa: BLE001
            caught = True
        finally:
            c.js = orig
        if not caught:
            missed.append(name)
    n = len(py) + len(js)
    return not missed, f"{n - len(missed)}/{n} mutants caught" + (f"; missed {missed}" if missed else "")


def run(db: Path | None = None, real: bool = False) -> list[dict]:
    c = Ctx(db, real)
    out = []
    for fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"check": fn.check_name, "ok": bool(ok), "detail": detail})
    c.con.close()
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.db, a.real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["check"])
        print("       " + r["detail"])
    n = sum(r["ok"] for r in res)
    print(f"\n{n}/{len(res)} checks passed")
    return 0 if n == len(res) else 1


if __name__ == "__main__":
    sys.exit(main())
