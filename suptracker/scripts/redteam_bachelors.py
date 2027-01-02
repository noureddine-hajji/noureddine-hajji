#!/usr/bin/env python3
"""Red team: a school bachelor never shows the employment of bac + 5 graduates as its own (PR 17.3, owner 1 January 2027).

    python scripts/redteam_bachelors.py [--real] [--db data/suptracker.duckdb]

BA1 on every formation of the schools, the title read by another expression than the site's: a bachelor carries no estimate and no Céreq
    figure; another diploma is answered as before, without the bachelor block
BA2 every rate printed is the one InserSup publishes for the school at that level, read by a query written apart; the official figure the page
    showed before is kept
BA3 the card: the bachelor's own level first, the bac + 5 after it with whose figure it is; hostile names escaped; the sentence when nothing is published
BA4 every seeded bug is caught
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import duckdb  # noqa: E402

from redteam_accompagnement import top  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"
APP = ROOT / "suptracker" / "static" / "app.js"
SRC = ROOT / "suptracker" / "bachelor.py"
ECOLES = ("Ecole de Commerce", "Ecole d'Ingénieur")
TITRE = re.compile(r"bac\s*\+\s*([34])\b", re.I)


def ecoles(con) -> list[tuple]:
    return con.execute("""SELECT cod_aff_form, fili, fil_lib_voe_acc, form_lib_voe_acc FROM core.formation_year
        WHERE session = (SELECT max(session) FROM core.formation_year) AND fili IN (?, ?) ORDER BY 1""", list(ECOLES)).fetchall()


def publies(con) -> dict:
    """{(formation, level): (rate, leavers, cohort)}: InserSup's newest line of the school, in SQL written apart from the site's.
    Where InserSup prints several lines for the same school, level and cohort, nothing says which one: no rate is expected."""
    out = {}
    for cod, typ, tx, n, promo, seule in con.execute("""
        WITH e AS (SELECT cod_aff_form, any_value(id_resolu) id, count(DISTINCT id_resolu) k FROM ref.formation_etablissement f
                   WHERE session = (SELECT max(session) FROM ref.formation_etablissement g WHERE g.cod_aff_form = f.cod_aff_form) GROUP BY 1)
        SELECT e.cod_aff_form, i.type_diplome, i.tx_sortants_en_emploi_sal_fr_30, i.nb_sortants_30, i.promo, i.seules FROM e JOIN
          (SELECT *, count(*) OVER (PARTITION BY id_paysage, type_diplome, promo) = 1 AS seules FROM core.insersup WHERE diplome = 'all') i
          ON i.id_paysage = e.id AND e.k = 1 AND i.nb_sortants_30 > 0 AND i.tx_sortants_en_emploi_sal_fr_30 IS NOT NULL
        QUALIFY row_number() OVER (PARTITION BY e.cod_aff_form, i.type_diplome ORDER BY i.last_year DESC, i.promo DESC) = 1""").fetchall():
        niv = 5 if typ in ("Diplôme visé niveau bac + 5 grade master", "Diplôme d'ingénieurs") else {"Diplôme visé niveau bac + 3": 3, "Diplôme visé niveau bac + 4": 4}.get(typ)
        if niv and seule:
            out[cod, niv, typ] = (tx, n, promo)
    return out


def module(src: str):
    m = types.ModuleType("suptracker.bachelor_rt")
    m.__package__ = "suptracker"
    exec(compile(src, str(SRC), "exec"), m.__dict__)  # noqa: S102
    return m


def ba2(con, rows, B) -> list:
    from suptracker import observee as O
    pub, bad, vus = publies(con), [], 0
    for cod, fili, titre, type_ in rows:
        t = TITRE.search(titre or "")
        n = B.niveau(fili, titre)
        if n != (int(t.group(1)) if t else None):
            bad.append((cod, titre, "level", n))
            continue
        if not n:
            continue
        avant = (O.for_formation(con, cod, fili, titre, type_) or {}).get("emploi") or {}
        r = B.for_formation(con, cod, fili, n, {"emploi": avant})
        if (avant if avant.get("kind") == "publie" else None) != r["emploi_observe"]:
            bad.append((cod, "the official figure of before is lost, or an estimate kept", r["emploi_observe"]))
        for cle, typ, niv in (("emploi_publie", f"Diplôme visé niveau bac + {n}", n),
                              ("bac5", "Diplôme d'ingénieurs" if "Ing" in fili else "Diplôme visé niveau bac + 5 grade master", 5)):
            x, y = r[cle], pub.get((cod, niv, typ))
            vus += bool(x)
            if (x and (x["taux"], x["sortants"], x["promotion"])) != (y and (y[0], int(y[1]), y[2])) and (x or y):
                bad.append((cod, cle, x, y))
    return bad if vus > 100 else [*bad, ("too few figures read", vus)]


def ba1(rows, lire) -> list:
    bad, autres = [], 0
    for cod, _, titre, _ in rows:
        bach = bool(TITRE.search(titre or ""))
        if not bach and autres >= 25:
            continue
        autres += not bach
        d = lire(cod)
        if bach and (d.get("observee") or d.get("cereq") or not d.get("bachelor")):
            bad.append((cod, "an estimate or a Céreq figure on a bachelor"))
        if not bach and "bachelor" in d:
            bad.append((cod, titre, "treated as a bachelor"))
    return bad


PROG = r"""
const fmt = (x) => String(x).replace('.', ','), esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'), nbspPct = (s) => s;
const obsValue = (e) => e.valeur + ' %', obsWhen = () => '30 mois après la sortie', obsOrigin = () => "publié, promotion 2023", obsLabel = () => 'Emploi stable';
const f = (t, n) => ({ ecole: '<img src=x>"', promotion: '2023', sortants: n, taux: t, source: 'https://data.example/' });
const cas = [{ niveau: 3, emploi_publie: f(41.98, 81), emploi_observe: null, bac5: f(66.98, 848), poursuites: [] },
  { niveau: 4, emploi_publie: null, emploi_observe: { valeur: 48 }, bac5: null, poursuites: [] }, { niveau: 3, emploi_publie: null, emploi_observe: null, bac5: null, poursuites: [] }];
console.log(JSON.stringify(cas.map((c) => [bachelorCard(c), bachelorTile(c)])));
"""


def ba3(js: str) -> list:
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "p.js"
        p.write_text("\n".join(top(js, n) for n in ("bachelorTaux", "bachelorTile", "bachelorCard")) + PROG, encoding="utf-8")
        r = subprocess.run(["node", str(p)], capture_output=True, text=True, timeout=30)
    if r.returncode:
        return [r.stderr[-300:]]
    (a, ta), (b, tb), (c, tc) = json.loads(r.stdout)
    faux = {"order": not 0 < a.find("41,98") < a.find("Si vous poursuivez vos études") < a.find("66,98") < a.find("Il ne mesure pas l'emploi des anciens élèves de ce bachelor"),
            "escaping": "<img" in a + ta, "tile": "41,98" not in ta or "66,98" in ta, "observed": "48 %" not in b or "48 %" not in tb or "bac + 5" in b,
            "nothing": "Nous n’affichons pas d’estimation d’emploi pour ce bachelor" not in c or "%" in c or tc != ""}
    return [k for k, v in faux.items() if v]


def run(db: Path = DB, tout: bool = False) -> list[dict]:
    out, js, src = [], APP.read_text(encoding="utf-8"), SRC.read_text(encoding="utf-8")
    os.environ["SUPTRACKER_DB"] = str(db)
    from suptracker import api  # noqa: F401 - first: the routes are declared in the order of its parts
    from suptracker import api_formations as AF, observee as O
    from suptracker.api_socle import _con
    O.reset()
    _con.cache_clear()
    with duckdb.connect(str(db), read_only=True) as con:
        rows = ecoles(con)
        lus: dict = {}

        def lire(cod):
            if cod not in lus:
                lus[cod] = AF._formation(cod, None)
            return lus[cod]
        try:
            b1 = ba1(rows if tout else rows[::6], lire)        # the whole answer of a page is slow: every sixth, all of them with --real;
            # the level, which decides, is checked on every formation by BA2
            b2, b3 = ba2(con, rows, module(src)), ba3(js)
            n = sum(bool(TITRE.search(r[2] or "")) for r in rows)
            out += [{"check": "BA1 no estimate and no Céreq figure on a bachelor, nothing moved elsewhere", "ok": not b1 and n > 200, "detail": f"{n} bachelors; {b1[:4]}"},
                    {"check": "BA2 the rates are InserSup's, at the right level", "ok": not b2, "detail": str(b2[:4])},
                    {"check": "BA3 the bachelor first, then the bac + 5 and whose figure it is", "ok": not b3, "detail": str(b3)}]
            rates = []

            def seme(nom, a, b, juge, texte):
                assert texte.count(a) >= 1, nom
                if not juge(texte.replace(a, b)):
                    rates.append(nom)
            py, pg = (lambda s: ba2(con, rows, module(s))), ba3
            seme("« Bac + 4 » forgotten", '    4: "Diplôme visé niveau bac + 4",\n', "", py, src)
            seme("bac + 5 treated as a bachelor", "return n if n in DIRECT_TYPES else None", "return n", py, src)
            seme("one of several lines taken at random", "if not promotion or sum(r[2] == promotion for r in eligible) != 1:", "if not promotion:", py, src)
            seme("the published figure erased", '"emploi_observe": own', '"emploi_observe": None', py, src)
            seme("an estimate kept", 'if observed_job.get("kind") == "publie" and observed_job.get("source") == "insersup" else None', "or None", py, src)
            seme("the bac + 5 rate as the bachelor's", '_published(rows, DIRECT_TYPES[n])', "_published(rows, BAC5_TYPES[fili])", py, src)
            seme("whose figure it is, dropped", " Il ne mesure pas l'emploi des anciens élèves de ce bachelor.", "", pg, js)
            seme("the school's name unescaped", '<p class="small muted">${esc(d.ecole)}, promotion', '<p class="small muted">${d.ecole}, promotion', pg, js)
            seme("the tile on the bac + 5", "const value = d ? bachelorTaux(d) : obsValue(e);", "const value = d ? bachelorTaux(b.bac5) : obsValue(e);", pg, js)
            un = next(r for r in rows if TITRE.search(r[2] or ""))
            if not ba1([un], lambda c: {**lire(c), "cereq": {"x": 1}}):
                rates.append("the Céreq table left alone")
            out.append({"check": "BA4 every seeded bug is caught", "ok": not rates, "detail": f"10 mutants; survivors {rates}"})
        finally:
            _con.cache_clear()
            O.reset()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true", help="the whole answer of every formation, not of one in six")
    ap.add_argument("--db", default=str(DB))
    a = ap.parse_args()
    res = run(Path(a.db), a.real)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "|", r["detail"][:900])
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
