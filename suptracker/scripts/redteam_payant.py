"""Red team of PR T5 (owner, 2026-12-03): fee-charging private establishments said everywhere, « Compléter ma liste » shorter
and honest about distance teaching and far suggestions.

    python scripts/redteam_payant.py [--db PATH] [--real] [--checks PC1,PC2] [--browser]

  PC1 ONE paid rule, re-derived from the published `contrat_etab` with the oracle's own two labels: planb.paid, carte.statut_of
      ("prive"), the Mes vœux rows (read AND non-situable ones), /api/reorientation/voeux, the job routes' formation rows (last
      value), Plan B's view and « Compléter »'s suggestions all agree, formation by formation, on every formation they return
  PC2 ONE badge: paidBadge (true only for a boolean true `paid` or `payant`, escaped help, the words « privé payant ») is drawn by
      Mes vœux (both situations), the shared list, the reorientation list, Plan B, « Compléter » and the job rows; no hand-written
      paid badge left (« frais possibles », « frais de scolarité » badges)
  PC3 a job route COUNTS its paid formations over its own listed rows (paPaidLine: none, some, all), the routes keep their order
      by places; on real data « Chef de rayon » (MET.299) names its business schools' paid count, equal to SQL
  PC4 « Compléter » order and flags, re-derived from the pool answer (every candidate, its distance teaching, académie,
      distance and tie-break): a sure safety, paid ones left out, distance teaching LAST, then académie, distance, tie-break, two
      per establishment; `loin` = farther than 150 km (audit 8 lot B; 200 until 2026-12-14) AND outside the student's académie (none stored = outside); the page's
      twins (pbOrder(…, true), loinDe, LOIN_KM) give the same on crafted rows; Plan B's order unchanged (no remote key)
  PC5 the page: one suggestion per filière, the others folded in « Voir les N autres suggestions »; « entièrement à distance »
      only for distance = "totale" (a partly remote formation is not), « loin de vos vœux » only for `loin`; the rule sentence
      says distance teaching comes last; harmonize decodes « partiellement à distance » as partielle, « à distance » as totale
  PC6 mutation test: every seeded bug in PC1-PC5 is caught by the check it targets
  PC7 (--browser) on an emulated phone, Mes vœux with no sure safety: the list's first row starts within 2.5 screens and the
      « Compléter » card shows one row per filière, the others folded; 0 JS errors
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import socket
import subprocess
import sys
import time
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402  (lot 1, PR 9: Node programs through a file)

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
MODS = {"voeux": "voeux.py", "planb": "planb.py", "parcours": "parcours.py", "carte": "carte.py", "harmonize": "harmonize.py"}
PAID_LABELS = ("Privé enseignement supérieur", "Privé hors contrat")     # the oracle's own copy of the rule (CLAUDE.md, Plan B)
LOIN = 150                                                               # the owner's threshold (2026-12-03: 200; audit 8 lot B, 2026-12-14: 150), typed on purpose
PER_ETAB = 2


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(name: str, src: str):
    m = types.ModuleType(f"suptracker.{name}_pc")
    m.__file__, m.__package__ = str(ROOT / "suptracker" / MODS[name]), "suptracker"
    sys.modules[m.__name__] = m
    try:
        exec(compile(src, m.__file__, "exec"), m.__dict__)
    finally:
        sys.modules.pop(m.__name__, None)
    return m


class Ctx:
    def __init__(self, db: Path, real: bool = False, browser: bool = False):
        self.db, self.real, self.browser = db, real, browser
        self.con = duckdb.connect(str(db), read_only=True)
        self.js = (STATIC / "app.js").read_text()
        self.src = {k: (ROOT / "suptracker" / f).read_text() for k, f in MODS.items()}
        self.api = apitext.API.read_text()
        self._memo = {}

    def mod(self, name):
        return load(name, self.src[name])

    def memo(self, key, fn):
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    def latest(self):
        return self.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]

    def contrat(self) -> dict:
        return self.memo("contrat", lambda: dict(self.con.execute(
            "SELECT cod_aff_form, contrat_etab FROM core.formation_year WHERE session = ?", [self.latest()]).fetchall()))


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def node(js: str, names, expr: str, prelude: str = ""):
    defs = "\n".join(top(js, n) for n in names)
    prog = prelude + defs + "\nprocess.stdout.write(JSON.stringify(" + expr + "));"
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def oracle_paid(contrat) -> bool:
    return contrat in PAID_LABELS


def sample_lists(c: Ctx, n: int = 6) -> list[list[str]]:
    """Lists with no sure safety: the three LEAST accessible formations of a filière, for the filières with the most formations
    (and, on real data, the tester's case: BTS NDRC in the académie of Lyon)."""
    def build():
        latest = c.latest()
        fils = [f for (f,) in c.con.execute("""SELECT fil_lib_voe_acc FROM core.formation_year WHERE session = ? AND taux_acces_ens IS NOT NULL
            GROUP BY 1 HAVING count(*) >= 12 ORDER BY count(*) DESC, 1 LIMIT ?""", [latest, n]).fetchall()]
        out = []
        for fil in fils:
            out.append([x for (x,) in c.con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = ? AND fil_lib_voe_acc = ?
                AND taux_acces_ens IS NOT NULL ORDER BY taux_acces_ens, cod_aff_form LIMIT 3""", [latest, fil]).fetchall()])
        if c.real:
            out.append([x for (x,) in c.con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = ?
                AND fil_lib_voe_acc ILIKE 'Négociation et digitalisation%' AND acad_mies = 'Lyon' ORDER BY taux_acces_ens, cod_aff_form
                LIMIT 3""", [latest]).fetchall()])
        return [x for x in out if x]
    return c.memo("lists", build)


PROFILES = [("bg", "ab", "Lyon"), ("bt", "ab", "Lyon"), ("bp", "ab", None), ("bg", "b", "Rennes")]


def dkey_of(c: Ctx, serie):
    from suptracker import journey as J
    return J.doublette_key("MATHS", "SES") if serie == "bg" else None      # the page's default pair (vxQuery)


# ------------------------------------------------------------------------------------------------------ PC1 one paid rule
@check("PC1 one paid rule: planb.paid, statut_of, Mes vœux, reorientation list, job rows, Plan B and Compléter = contrat_etab")
def pc1(c: Ctx):
    bad = []
    PB, CA, VX, PA = c.mod("planb"), c.mod("carte"), c.mod("voeux"), c.mod("parcours")
    contrat = c.contrat()
    for lab in set(contrat.values()) | {None, "Public", "Privé sous contrat d'association"}:
        if PB.paid({"contrat_etab": lab}) != oracle_paid(lab) or (CA.statut_of(lab) == "prive") != oracle_paid(lab):
            bad.append(("rule", lab))
    n_rows = 0
    for ids in sample_lists(c):
        paid_ids = [k for k, v in contrat.items() if oracle_paid(v)][:2]
        ids2 = list(dict.fromkeys(ids + paid_ids))[:10]
        for serie, mention, acad in PROFILES[:2]:
            ev = VX.evaluate(c.con, ids2, serie=serie, dkey=dkey_of(c, serie), mention=mention, academie=acad)
            for v in ev["voeux"]:
                if v["status"] == "absente":
                    continue
                n_rows += 1
                if v.get("paid") is not oracle_paid(contrat.get(v["cod_aff_form"])):
                    bad.append(("vœux", v["status"], v["cod_aff_form"], v.get("paid")))
            # a vœu stage 2 cannot place (« non situable ») keeps its badge: the same list with stage 2 answering nothing
            real_j = VX.J

            class NoRows:
                def __getattr__(self, k):
                    return getattr(real_j, k)

                def stage2(self, *a, **k):
                    return {"formations": []}
            VX.J = NoRows()
            try:
                ns = VX.evaluate(c.con, ids2, serie=serie, dkey=dkey_of(c, serie), mention=mention, academie=acad)["voeux"]
            finally:
                VX.J = real_j
            for v in ns:
                if v["status"] != "non_situable":
                    continue
                n_rows += 1
                if v.get("paid") is not oracle_paid(contrat.get(v["cod_aff_form"])):
                    bad.append(("non situable", v["cod_aff_form"], v.get("paid")))
            if not any(v["status"] == "non_situable" for v in ns):
                bad.append("no non-situable row read")
            d = VX.completer(c.con, ids, serie=serie, dkey=dkey_of(c, serie), mention=mention, academie=acad, include_paid=True)
            for g in d["filieres"]:
                for f in g["formations"]:
                    n_rows += 1
                    if f["paid"] is not oracle_paid(contrat.get(f["cod_aff_form"])):
                        bad.append(("compléter", f["cod_aff_form"]))
    # the reorientation list: the api's own query, on THIS warehouse (SUPTRACKER_DB is read per connection)
    import os
    from fastapi.testclient import TestClient
    import suptracker.api as API
    some = [k for k, v in contrat.items() if oracle_paid(v)][:4] + [k for k, v in contrat.items() if not oracle_paid(v)][:4]
    old_env = os.environ.get("SUPTRACKER_DB")
    os.environ["SUPTRACKER_DB"] = str(c.db)
    API._con.cache_clear()
    try:
        r = TestClient(API.app).get("/api/reorientation/voeux", params={"ids": ",".join(some)})
        if r.status_code != 200:
            bad.append(("reorientation route", r.status_code))
        else:
            for v in r.json()["voeux"]:
                n_rows += 1
                if v.get("status") == "ok" and v.get("paid") is not oracle_paid(contrat.get(v["cod_aff_form"])):
                    bad.append(("reorientation", v["cod_aff_form"], v.get("paid")))
    finally:
        if old_env is None:
            os.environ.pop("SUPTRACKER_DB", None)
        else:
            os.environ["SUPTRACKER_DB"] = old_env
        API._con.cache_clear()
    if "r[\"paid\"] = PB.paid({\"contrat_etab\": r.pop(\"contrat_etab\")})" not in c.api:
        bad.append("reorientation rows without Plan B's rule")
    latest = c.latest()
    keys = [k for (k,) in c.con.execute("SELECT entree FROM core.parcours_entree ORDER BY n_formations DESC, entree LIMIT 4").fetchall()] \
        if c.con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'parcours_entree'").fetchone()[0] else []
    for k in keys:
        for row in PA.entry_formations(c.con, k, latest):
            n_rows += 1
            if len(row) != 10 or row[9] is not oracle_paid(contrat.get(row[0])):
                bad.append(("job row", k, row[0], row[9:]))
                break
    return not bad, f"{n_rows} rows compared; problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ PC2 one badge
RENDERERS = {
    "Mes vœux": "${kmFromHome(v.lat, v.lon) ? ` · ${esc(kmFromHome(v.lat, v.lon))}` : \"\"}${paidBadge(v, \" · \")}${v.capa_fin != null ? `<span class=\"vx-pl\">",
    "Mes vœux outside terminale": "${v.academie ? ` (${esc(acadLabel(v.academie))})` : \"\"}${paidBadge(v, \" · \")}</div>${v.reorientation",
    "shared list": "${titreHtml(v.filiere || v.formation || \"\")}${v.complement ? ` · ${esc(v.complement)}` : \"\"} · ${esc(v.ville)}${v.academie ? ` (${esc(acadLabel(v.academie))})` : \"\"}${paidBadge(v, \" · \")}</div>",
    "reorientation list": "${f.academie ? ` (${esc(acadLabel(f.academie))})` : \"\"}${paidBadge(f, \" · \")}</div>",
    "Plan B": "${paidBadge(a)}",
    "Compléter": "${paidBadge(f, \" · \")}${cpRemote(f)}${cpLoin(f)}</div>",
    "job rows": "${paidBadge({ paid, cod_aff_form: cod }, \" \")}",
}


@check("PC2 one badge: paidBadge on Mes vœux (both), the shared list, the reorientation list, Plan B, Compléter, the job rows")
def pc2(c: Ctx):
    bad = [k for k, s in RENDERERS.items() if c.js.count(s) != 1]
    if "const [cod, etab, ville, acad, places, lib, taux, , , paid] = f;" not in top(c.js, "paFormRow"):
        bad.append("job row reads another value than the last one")
    for hand in ("frais possibles</span>", "frais de scolarité</span>", ">privé payant</span>"):
        if hand in c.js:
            bad.append(("hand-written badge", hand))
    out = node(c.js, ("esc", "tipTxt", "PAID_TXT", "PAID_HELP", "paidBadge"), """[paidBadge({ paid: true }), paidBadge({ payant: true }, " · "),
      paidBadge({ paid: false }), paidBadge({ paid: "true" }), paidBadge(null), paidBadge({}), PAID_HELP]""")
    yes, yes2, no1, no2, no3, no4, hlp = out
    if "privé payant" not in yes or "badge warnb" not in yes or not yes2.startswith(" · ") or "privé payant" not in yes2:
        bad.append(("drawn", yes, yes2))
    if any([no1, no2, no3, no4]):
        bad.append(("drawn without a boolean true", [no1, no2, no3, no4]))
    if "frais" not in hlp or "fiche Parcoursup" not in hlp or "<" in hlp:
        bad.append(("help", hlp))
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ PC3 job routes count
@check("PC3 a job route counts its paid formations over its listed rows; routes keep their order; « Chef de rayon » on real data")
def pc3(c: Ctx):
    bad = []
    row = lambda p: ["1", "E", "V", "A", 10, "L", 50, None, None, p]  # noqa: E731
    out = node(c.js, ("fmt", "paPaidLine"), """[paPaidLine([]), paPaidLine(R([false, false])), paPaidLine(R([true, false, false])),
      paPaidLine(R([true, true])), paPaidLine(R([true])), paPaidLine(null)]""",
               prelude="const R = (ps) => ps.map((p) => " + json.dumps(row(False)).replace("false]", "p]") + ");\n")
    none0, none1, some, both, one, nul = out
    if none0 or none1 or nul:
        bad.append(("printed with no paid one", none0, none1))
    if "1 formation sur 3 est dans des établissements privés payants" not in some:
        bad.append(("some", some))
    if "Les 2 formations sont dans des établissements privés payants" not in both or "Cette formation est" not in one:
        bad.append(("all", both, one))
    if "${paPaidLine(r.formations)}" not in top(c.js, "paRoute"):
        bad.append("paRoute does not print the count")
    PA = c.mod("parcours")
    if "paid" in PA.merge_routes.__code__.co_names:
        bad.append("routes re-ranked by the paid share")
    if c.real:
        d = PA.for_metier(c.con, "MET.299")
        routes = (d or {}).get("routes") or []
        if not routes:
            bad.append("MET.299: no route")
        else:
            contrat = c.contrat()
            r0 = routes[0]
            n = sum(1 for x in r0["formations"] if x[9])
            want = sum(1 for x in r0["formations"] if oracle_paid(contrat.get(x[0])))
            if n != want or n == 0:
                bad.append(("MET.299 first route", n, want, len(r0["formations"])))
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ PC4 Compléter order
def oracle_completer(pool_answer: dict, academie, per_filiere: int) -> dict:
    out = {}
    for g in pool_answer["filieres"]:
        keep = [x for x in g["candidates"] if x["zone"] == "securite" and not x["uncertain"] and not x["paid"]
                and not x.get("rate_fragile") and not x.get("small_cohort") and x.get("taux_acces_ens") is not None
                and x.get("position") is not None]
        keep.sort(key=lambda x: (x.get("distance") == "totale", not (academie and x["academie"] == academie),
                                 x["dist"] if x["dist"] is not None else float("inf"), x["tb"]))
        res, per = [], {}
        for x in keep:
            k = (x["etablissement"], x["ville"])
            if per.get(k, 0) >= PER_ETAB:
                continue
            per[k] = per.get(k, 0) + 1
            res.append((x["cod_aff_form"], x["dist"] is not None and x["dist"] > LOIN and not (academie and x["academie"] == academie)))
            if len(res) >= per_filiere:
                break
        out[g["filiere"]] = res
    return out


@check("PC4 Compléter: distance teaching last, then académie, distance, tie-break; `loin` > 150 km and outside the académie")
def pc4(c: Ctx):
    bad = []
    VX = c.mod("voeux")
    if VX.LOIN_KM != LOIN:
        bad.append(("threshold", VX.LOIN_KM))
    # said directly: since « solide » starts at 80 % (owner, 2026-12-24) the sampled lists may meet no partly remote suggestion
    if [bool(VX.remote({"distance": d})) for d in ("totale", "partielle", "aucune", None)] != [True, False, False, False]:
        bad.append("remote() is not « entièrement à distance » only")
    n_cmp = remote_seen = loin_seen = 0
    for ids in sample_lists(c):
        for serie, mention, acad in PROFILES:
            kw = dict(serie=serie, dkey=dkey_of(c, serie), mention=mention, academie=acad)
            for per in (VX.SUGG_PER_FILIERE, 60):
                d = VX.completer(c.con, ids, per_filiere=per, **kw)
                if not d["needed"]:
                    continue
                pool = VX.completer(c.con, ids, pool=True, per_filiere=per, **kw)
                want = oracle_completer(pool, acad, per)
                for g in d["filieres"]:
                    got = [(f["cod_aff_form"], f["loin"]) for f in g["formations"]]
                    n_cmp += 1
                    if got != want.get(g["filiere"]):
                        bad.append((ids[0], serie, per, g["filiere"][:30], got[:3], (want.get(g["filiere"]) or [])[:3]))
                    rem = [f.get("distance") == "totale" for f in g["formations"]]
                    remote_seen += sum(rem)
                    loin_seen += sum(1 for f in g["formations"] if f["loin"])
                    if rem != sorted(rem):
                        bad.append(("remote before a non-remote", g["filiere"][:30]))
    if c.real and not remote_seen:
        bad.append("no distance-teaching suggestion met on real data (the tester's case)")
    # the page's twins on crafted rows
    rows = [{"cod_aff_form": "1", "distance": "totale", "academie": "Lyon", "dist": 0, "tb": "a"},
            {"cod_aff_form": "2", "distance": "aucune", "academie": "Rennes", "dist": 500, "tb": "b"},
            {"cod_aff_form": "3", "distance": "partielle", "academie": "Lyon", "dist": 300, "tb": "c"},
            {"cod_aff_form": "4", "distance": None, "academie": "Lyon", "dist": 10, "tb": "d"}]
    out = node(c.js, ("isNum", "ZONE_RANK", "pbOrder", "LOIN_KM", "loinDe"), f"""{{
      cp: R.slice().sort(pbOrder("Lyon", false, true)).map((x) => x.cod_aff_form),
      pb: R.slice().sort(pbOrder("Lyon", false)).map((x) => x.cod_aff_form),
      loin: R.map((x) => loinDe(x.dist, x.academie, "Lyon")), loin0: R.map((x) => loinDe(x.dist, x.academie, null)),
      edge: [loinDe(150, "X", "Lyon"), loinDe(150.5, "X", "Lyon"), loinDe(null, "X", "Lyon")], k: LOIN_KM }}""",
               prelude="const R = " + json.dumps(rows) + ";\n")
    if out["cp"] != ["4", "3", "2", "1"]:
        bad.append(("page order", out["cp"]))
    if out["pb"] != ["1", "4", "3", "2"]:
        bad.append(("Plan B order changed", out["pb"]))
    if out["loin"] != [False, True, False, False] or out["loin0"] != [False, True, True, False] or out["edge"] != [False, True, False] \
            or out["k"] != LOIN:
        bad.append(("page loin", out["loin"], out["loin0"], out["edge"]))
    if "pool.sort(pbOrder(academie, false, true));" not in top(c.js, "completerLocal") or \
            "far = loinDe(c.dist, c.academie, academie);" not in top(c.js, "completerLocal") or "loin: far })" not in top(c.js, "completerLocal"):
        bad.append("completerLocal without the order or the flag")
    if "pool.sort(pbOrder(null, true));" not in top(c.js, "planBLocal"):
        bad.append("Plan B's twin order changed")
    return not bad, f"{n_cmp} filières compared, {remote_seen} distance-teaching and {loin_seen} far suggestions met; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ PC5 page
@check("PC5 page: one suggestion per filière, the rest folded; « entièrement à distance » for totale only; « loin de vos vœux »")
def pc5(c: Ctx):
    bad = []
    f = top(c.js, "loadCompleter")
    for s in ("const { proches, loin } = cpSplit(g.formations);", "const [first, ...others] = proches;", "table([first])", '<details class="cp-more"><summary>Voir ',
              "autres suggestions", "les formations entièrement à distance viennent en dernier"):
        if s not in f:
            bad.append(("missing", s))
    out = node(c.js, ("esc", "fmt", "LOIN_KM", "CP_REMOTE_HELP", "cpRemote", "cpLoin"), """[cpRemote({ distance: "totale" }),
      cpRemote({ distance: "partielle" }), cpRemote({ distance: "aucune" }), cpRemote({}), cpLoin({ loin: true }), cpLoin({ loin: false }),
      cpLoin({})]""")
    tot, part, auc, none_, far, near, empty = out
    if "entièrement à distance" not in tot or any([part, auc, none_]):
        bad.append(("remote badge", tot, part))
    if "loin de vos vœux" not in far or "150 km" not in far or near or empty:
        bad.append(("far badge", far, near))
    H = c.mod("harmonize")
    dec = {s: H.carto_flags(None, None, s)["distance"] for s in
           ("Formation partiellement à distance", "Formation à distance", "Aménagements pour sportifs de haut niveau", None)}
    if dec != {"Formation partiellement à distance": "partielle", "Formation à distance": "totale",
               "Aménagements pour sportifs de haut niveau": "aucune", None: None}:
        bad.append(("decoding", dec))
    VX = c.mod("voeux")
    if not (VX.remote({"distance": "totale"}) and not VX.remote({"distance": "partielle"}) and not VX.remote({})):
        bad.append("voeux.remote")
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ PC6 mutants
def mutants():
    js = "js"
    return [
        ("paid rule widened", ("src", "planb"), 'PAID_CONTRACTS = ("Privé enseignement supérieur", "Privé hors contrat")',
         'PAID_CONTRACTS = ("Privé enseignement supérieur", "Privé hors contrat", "Privé sous contrat d\'association")', "PC1"),
        ("vœux rows without paid", ("src", "voeux"), '"position": position(f), "paid": meta[c]["paid"],', '"position": position(f),', "PC1"),
        ("non-situable rows without paid", ("src", "voeux"), '("filiere", "etablissement", "ville", "capa_fin", "paid")',
         '("filiere", "etablissement", "ville", "capa_fin")', "PC1"),
        ("job rows without paid", ("src", "parcours"), '*r[3:9], PB.paid({"contrat_etab": r[9]})]', "*r[3:9], False]", "PC1"),
        ("Mes vœux without the badge", js, '${kmFromHome(v.lat, v.lon) ? ` · ${esc(kmFromHome(v.lat, v.lon))}` : ""}${paidBadge(v, " · ")}${v.capa_fin != null',
         '${kmFromHome(v.lat, v.lon) ? ` · ${esc(kmFromHome(v.lat, v.lon))}` : ""}${v.capa_fin != null', "PC2"),
        ("job rows without the badge", js, '${paidBadge({ paid, cod_aff_form: cod }, " ")}', "", "PC2"),
        ("Plan B's own words back", js, "${paidBadge(a)}", '${a.paid ? \'<span class="badge warnb">privé : frais possibles</span>\' : ""}', "PC2"),
        ("badge on a string", js, "x.paid === true || x.payant === true", "x.paid || x.payant", "PC2"),
        ("count on every row", js, "n = all.filter((x) => x[9]).length;", "n = all.length;", "PC3"),
        ("count not printed", js, "${paPaidLine(r.formations)}", "", "PC3"),
        ("remote not last (server)", ("src", "voeux"), "pool_.sort(key=lambda x: (1 if remote(x[0]) else 0, ", "pool_.sort(key=lambda x: (", "PC4"),
        ("partly remote last", ("src", "voeux"), 'return f.get("distance") == "totale"', 'return f.get("distance") in ("totale", "partielle")', "PC4"),
        ("loin in the académie", ("src", "voeux"), "and not (academie and f_academie == academie)", "", "PC4"),
        ("loin threshold", ("src", "voeux"), "LOIN_KM = 150", "LOIN_KM = 100", "PC4"),
        ("page twin not last", js, 'remoteLast && c.distance === "totale" ? 1 : 0', "0", "PC4"),
        ("Plan B made remote-last", js, "pool.sort(pbOrder(null, true));", "pool.sort(pbOrder(null, true, true));", "PC4"),
        ("page loin without académie", js, "km > LOIN_KM && !(academie && fAcademie === academie)", "km > LOIN_KM", "PC4"),
        ("every suggestion shown", js, "const [first, ...others] = proches;", "const [first, ...others] = [proches[0]];", "PC5"),
        ("partly remote badged", js, 'f && f.distance === "totale" ?', 'f && f.distance && f.distance !== "aucune" ?', "PC5"),
        ("rule sentence dropped", js, " ; les formations entièrement à distance viennent en dernier", "", "PC5"),
    ]


@check("PC6 mutation test: every seeded bug in PC1-PC5 is caught by the check it targets")
def pc6(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, unused = [], []
    for name, where, old, new, target in mutants():
        saved = (c.js, dict(c.src))
        if where == "js":
            if c.js.count(old) != 1:
                unused.append(name)
                continue
            c.js = c.js.replace(old, new)
        else:
            if c.src[where[1]].count(old) != 1:
                unused.append(name)
                continue
            c.src[where[1]] = c.src[where[1]].replace(old, new)
        c._memo.pop("lists", None)
        try:
            ok, _ = by[target](c)
        except Exception:  # noqa: BLE001 - a crash is a catch
            ok = False
        finally:
            c.js, c.src = saved
        if ok:
            missed.append(name)
    n = len(mutants())
    return not missed and not unused, f"{n - len(missed) - len(unused)}/{n} caught; missed {missed}; not applied {unused}"


# ------------------------------------------------------------------------------------------------------ PC7 phone (browser)
BROWSER = r"""
const { chromium, devices } = require('playwright');
(async () => {
  const [base, ids, prof] = process.argv.slice(2);
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ ...devices['Pixel 5'] });
  const errs = [];
  const page = await ctx.newPage();
  page.on('pageerror', (e) => errs.push(String(e)));
  await page.goto(base + '/#/');
  await page.evaluate(([i, p]) => { localStorage.setItem('voeux', i); localStorage.setItem('profile', p); }, [ids, prof]);
  await page.goto(base + '/#/voeux');
  await page.reload();
  await page.waitForSelector('#vx-completer h2', { timeout: 60000 });
  await page.waitForTimeout(500);
  const m = await page.evaluate(() => {
    const H = window.innerHeight, box = document.getElementById('vx-completer');
    const lists = [...document.querySelectorAll('table.stack')].filter((t) => !box.contains(t));
    // the student's own list starts with its card (title « Mes N vœux », then its rows); a screen = the visible height
    const first = lists.length ? lists[0].closest('.card') : null;
    const shown = [...box.querySelectorAll(':scope > div.scroll table tr:not(.stack-head)')].length;
    const h3 = box.querySelectorAll('h3').length, folded = box.querySelectorAll('details.cp-more').length;
    return { listStart: first ? (first.getBoundingClientRect().top + window.scrollY) / H : null, shown, h3, folded,
             hscroll: document.documentElement.scrollWidth > window.innerWidth + 1 };
  });
  console.log(JSON.stringify({ ...m, errs }));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


@check("PC7 phone (--browser): the list's card within 2.5 screens, one Compléter row per filière, the rest folded, 0 JS errors")
def pc7(c: Ctx):
    node_ = shutil.which("node")
    if not c.browser or not node_:
        return True, "skipped (no --browser)"
    ids = None
    VX = c.mod("voeux")
    for cand in sample_lists(c):
        d = VX.completer(c.con, cand, serie="bg", dkey=dkey_of(c, "bg"), mention="ab", academie="Lyon")
        if d["needed"] and sum(1 for g in d["filieres"] if len(g["formations"]) > 1):
            ids = cand
            break
    if not ids:
        return False, "no list with suggestions to fold"
    import os
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    env = {**os.environ, "SUPTRACKER_DB": str(c.db)}
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port), "--log-level", "warning"],
                           cwd=str(ROOT), env=env)
    try:
        for _ in range(120):
            try:
                socket.create_connection(("127.0.0.1", port), 0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        prof = {"serie": "bg", "spe1": "MATHS", "spe2": "SES", "mention": "ab", "academie": "Lyon", "statut": "terminale"}
        tmp = Path(__file__).with_name(f".pc7_{port}.js")
        tmp.write_text(BROWSER)
        try:
            r = subprocess.run([node_, str(tmp), f"http://127.0.0.1:{port}", json.dumps(ids), json.dumps(prof)],
                               capture_output=True, text=True, timeout=240, cwd=str(ROOT))
        finally:
            tmp.unlink(missing_ok=True)
    finally:
        srv.terminate()
    if r.returncode:
        return False, r.stderr[-300:]
    m = json.loads(r.stdout.strip().splitlines()[-1])
    ok = (m["listStart"] is not None and m["listStart"] <= 2.5 and m["shown"] == m["h3"] and m["folded"] >= 1
          and not m["errs"] and not m["hscroll"])
    return ok, f"list starts at {m['listStart'] and round(m['listStart'], 2)} screens; {m['shown']} rows shown for {m['h3']} filières, {m['folded']} folded; errors {m['errs'][:2]}"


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
