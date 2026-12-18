"""Red team of PR T4 (owner's answers to the red team of 2 Dec 2026, decision 2): one zone, one answer.

    python scripts/redteam_zone_unique.py [--db PATH] [--real] [--checks ZU1,ZU2]

  ZU1 « sécurité solide », never « sûre »: no « sécurité(s) sûr(e)(s) » in a page string (app.js, stats.js) or a package
      string (method texts, privacy page, messages); the alert, the guide, « Avant de confirmer » and the privacy page say
      « solide »; the definition reads ZONE_RULES and SMALL_COHORT (no typed 70 % or « la moitié »)
  ZU2 the stability of a « sécurité solide » is MEASURED: an independent re-derivation (bac-général sécurités, not uncertain, at
      least 10 bac général admits the campaign before, still a sécurité the next campaign alone) equals
      calibration.solide_persistence and mart.solide_persistence; /api/meta serves it (calibration.solide); the page prints
      round(rate x 10) sur 10 with the transitions, nothing for a bac techno / pro or without a measure, no typed figure
  ZU3 the small-cohort badge everywhere a zone is drawn: /api/carte/zones carries `petites` (= latest acc of the route < 10,
      re-read in SQL) and `incertaines` (= the rows' uncertain flags); the search cards, « Où je me situe », Mes vœux and
      L'essentiel draw the zone through zoneBadgeOf / SMALL_COHORT_TXT; a small-cohort sécurité is drawn uncertain, never
      « large »; Plan B's target carries small_cohort; the page's SMALL_COHORT = journey.SMALL_COHORT = calibration's
  ZU4 zone texts follow the bac: zoneHelp and zoneAxis never say « spécialités » to a bac techno / pro, and say « vos deux
      spécialités » to a bac général; the legend reads zoneAxis(); without a profile store, bac général
  ZU5 published zeros: a route whose candidates got NO proposal (latest campaign, published counts) is `zero_publie` in stage 2
      and `zero` in the search card's bac lines (no report only), re-derived in SQL; the page prints « aucune proposition »,
      the count and « rare », never « 0 % » and never « fermé » (bacAccesHtml, Mes vœux, « Où je me situe », L'essentiel)
  ZU6 « Filière accessible » for a bac techno / pro is « On y trouve des bacs technos / pros » (gateLabel), on the route
      table's rows and legend; the bac général labels unchanged
  ZU7 mutation test: every seeded bug (server, page, texts) is caught by the check it targets
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import nodefile  # noqa: E402  (lot 1, PR 9: Node programs through a file)
from suptracker import journey as JR  # noqa: E402  the REAL journey: oracles never read a mutant

CHECKS = []
STATIC = ROOT / "suptracker" / "static"
MODS = {"calibration": "calibration.py", "carte": "carte.py", "journey": "journey.py", "planb": "planb.py", "voeux": "voeux.py"}
SMALL = 10                       # the stated rule (« moins de 10 admis de votre bac »), typed here on purpose: the oracle's own
SURE = re.compile(r"sécurités?\s+sûre?s?\b", re.I)


def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


def load(name: str, src: str):
    m = types.ModuleType(f"suptracker.{name}_zu")
    m.__file__, m.__package__ = str(ROOT / "suptracker" / MODS[name]), "suptracker"
    sys.modules[m.__name__] = m
    try:
        exec(compile(src, m.__file__, "exec"), m.__dict__)
    finally:
        sys.modules.pop(m.__name__, None)
    return m


class Ctx:
    def __init__(self, db: Path, real: bool = False):
        self.db, self.real = db, real
        self.con = duckdb.connect(str(db), read_only=True)
        self.reload()
        self._memo = {}

    def reload(self):
        self.js = (STATIC / "app.js").read_text()
        self.stats = (STATIC / "stats.js").read_text()
        self.src = {k: (ROOT / "suptracker" / f).read_text() for k, f in MODS.items()}
        self.py = {p.name: p.read_text() for p in sorted((ROOT / "suptracker").glob("*.py"))}

    def mod(self, name):
        return load(name, self.src[name])

    def memo(self, key, fn):
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    def latest(self):
        return self.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]


def top(js: str, name: str) -> str:
    import redteam_lecture as RL
    return RL.top(js, name)


def node(js: str, names, expr: str, meta=None, prelude: str = ""):
    defs = "\n".join(top(js, n) for n in names)
    prog = ("const META = " + json.dumps(meta) + ";\n" + prelude + defs + "\nprocess.stdout.write(JSON.stringify(" + expr + "));")
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


BASE = ("esc", "fmt", "isNum")


# ------------------------------------------------------------------------------------------------------ ZU1 « solide »
def code_lines(text: str, comment: str = "//"):
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if s.startswith(comment) or s.startswith("*") or s.startswith("#"):
            continue
        yield i, line


@check("ZU1 « sécurité solide », never « sûre », in what a student reads; the definition reads ZONE_RULES and SMALL_COHORT")
def zu1(c: Ctx):
    bad = []
    for name, text in (("app.js", c.js), ("stats.js", c.stats)):
        bad += [(name, i) for i, line in code_lines(text) if SURE.search(line)]
    for name, text in c.py.items():
        bad += [(name, i) for i, line in code_lines(text, "#") if SURE.search(line)]
    need = {"profile bar alert": 'href="#/voeux">Aucun vœu de sécurité solide</a>',
            "Mes vœux message": 'aucune_securite: "Aucun vœu de sécurité solide dans votre liste',
            "guide step": 'titre: "Garder au moins un vœu de sécurité solide"',
            "Avant de confirmer": "n'est une sécurité solide pour votre profil",
            "beacon sentence": "si votre liste compte au moins un vœu de sécurité solide (oui ou non)"}
    bad += [f"{k}: not « solide »" for k, v in need.items() if v not in c.js]
    if "au moins un vœu de sécurité solide" not in c.py.get("legal.py", ""):
        bad.append("privacy page: not « solide »")
    d = top(c.js, "solideDef")
    if re.search(r"70 %|la moitié", d) or "R.securite_access" not in d or "SMALL_COHORT" not in d:
        bad.append("solideDef typed")
    if "${esc(solideDef(c.serie))}" not in top(c.js, "guideHtml"):   # audit 8 ninth pass: the bac's own definition
        bad.append("the guide does not print solideDef")
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ ZU2 measured stability
def ref_solide(data: dict, targets) -> tuple[int, int]:
    from suptracker import calibration as CAL       # zone_of IS the displayed zone (red team K5 checks it against the page)
    n = hit = 0
    for t in targets:
        for years in data.values():
            if t not in years or (t - 1) not in years:
                continue
            before = years[t - 1]
            if (before["margins"].get("acc_bg") or 0) < SMALL:
                continue
            hist = [s for s in sorted(years) if s < t]
            for m in ("sansmention", "ab", "b", "tb"):
                z = CAL.zone_of(years, hist, m, before["taux"])
                if not z or z["zone"] != "securite" or z["uncertain"]:
                    continue
                o = CAL.zone_of(years, [t], m, years[t]["taux"])
                if o is None:
                    continue
                n += 1
                hit += o["zone"] == "securite"
    return n, hit


STAB_NAMES = BASE + ("ZONE_RULES", "SMALL_COHORT", "solideDef", "solideStab", "STRATE_VOIE", "solideStrates", "solideNote")


@check("ZU2 the stability of a « sécurité solide » is measured (re-derived), stored, served in META and printed, never typed")
def zu2(c: Ctx):
    from suptracker import calibration as REAL
    bad = []
    data = c.memo("data", lambda: REAL.load(c.con))
    targets = REAL.PERSISTENCE_TARGETS
    n, hit = ref_solide(data, targets)
    M = c.mod("calibration")
    got = M.solide_persistence(data, targets)
    if (got is None) != (n == 0) or (got and (got[0] != n or abs(got[1] - hit / n) > 1e-12)):
        bad.append(("measure", got, (n, hit)))
    served = M.solide(c.con)
    has = c.con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'mart' AND table_name = 'solide_persistence'").fetchone()[0]
    if has:
        row = c.con.execute("SELECT n, rate, transitions FROM mart.solide_persistence").fetchall()
        same = (not n and not row) or (len(row) == 1 and row[0][0] == n and abs(row[0][1] - hit / n) <= 1e-12
                                      and json.loads(row[0][2]) == [[t - 1, t] for t in targets])
        if not same:
            bad.append(("table", row, n, hit))
        if n and (not served or served["n"] != n or abs(served["taux"] - hit / n) > 1e-12 or served["transitions"] != [[t - 1, t] for t in targets]):
            bad.append(("served", served))
    elif c.real:
        bad.append("mart.solide_persistence missing: run the data workflow on the branch")
    if "CAL.solide(" not in c.py["api.py"].split("def meta(")[1].split("\n\n\n")[0]:
        bad.append("/api/meta does not serve calibration.solide")
    meta = {"solide": {"n": 11666, "taux": 0.822, "transitions": [[2023, 2024], [2024, 2025]]}}
    out = node(c.js, STAB_NAMES, '{bg: solideStab("bg"), bp: solideStab("bp"), bt: solideStab("bt"), def: solideDef(), note: solideNote("bg"), only: solideNote("bg", true)}', meta)
    if "environ 8 sécurités solides sur 10" not in out["bg"] or "2023 → 2024 et 2024 → 2025" not in out["bg"] or out["bp"] or out["bt"]:
        bad.append(("printed", out["bg"], out["bp"]))
    if out["def"] not in out["note"].replace("&#39;", "'") or "solides sur 10" not in out["only"]:
        bad.append(("note", out["note"][:120]))
    other = node(c.js, STAB_NAMES, '[solideStab("bg"), solideStab()]', {"solide": {"n": 50, "taux": 0.61, "transitions": [[2025, 2026]]}})
    if "environ 6 sécurités solides sur 10" not in other[0] or "2025 → 2026" not in other[0] or other[0] != other[1]:
        bad.append(("follows META", other))
    for meta2 in (None, {}, {"solide": None}, {"solide": {"n": 0, "taux": 0.8}}, {"solide": {"n": 10, "taux": "x"}}):
        if node(c.js, STAB_NAMES, 'solideStab("bg")', meta2):
            bad.append(("printed without a measure", meta2))
    if re.search(r"\b[5-9] (?:sécurités solides )?sur 10\b", "\n".join(line for _, line in code_lines(c.js))):
        bad.append("a stability figure typed in app.js")
    return not bad, f"measured {n} sécurités solides, {hit} confirmed; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ ZU3 small cohort badge
def zones_case(c: Ctx, M, serie: str):
    from suptracker import carte as REAL
    dips = sorted((d for d in REAL.facets(c.con)["diplomes"] if d["n"] >= 5), key=lambda d: d["n"])
    dip = next((d["label"] for d in dips if d["label"] == "BUT"), dips[0]["label"] if dips else None)
    dkey = "MATHS+SES" if serie == "bg" else None
    z = M.zones(c.con, dip, None, dkey, "ab", serie)
    oracle = REAL.zones(c.con, dip, None, dkey, "ab", serie, lecture=True)
    return dip, z, oracle


PAGE_NAMES = BASE + ("ZONE_RULES", "zoneSerie", "ZONE_TAUX", "zoneHelp", "ZONES", "zoneShape", "ZONE_FILLED", "zoneMark",
                     "isLargeShown", "SMALL_COHORT", "SMALL_COHORT_TXT", "SMALL_COHORT_HELP", "SMALL_COHORT_COURT", "ZERO_RARE", "zeroCampsTxt", "zeroPublieTxt", "smallCohortTxt", "smallCohortBadge", "READ_ZONES", "zoneBadgeOf", "fiabiliteOf", "FIAB_ZONES", "fiabChip", "FIAB_HELP",
                     "zoneBadge")


@check("ZU3 the small-cohort badge everywhere a zone is drawn: /api/carte/zones carries it, every renderer draws zoneBadgeOf")
def zu3(c: Ctx):
    bad = []
    M = c.mod("carte")
    latest = c.latest()
    for serie in ("bg", "bp"):
        dip, z, oracle = zones_case(c, M, serie)
        codes = list(z.get("zones", {}))
        if not codes:
            bad.append((serie, "no zone read"))
            continue
        acc = dict(c.con.execute(f"SELECT cod_aff_form, coalesce(acc_{serie}, 0) FROM core.formation_year WHERE session = ? "
                                 "AND list_contains(?, cod_aff_form)", [latest, codes]).fetchall())
        want_small = sorted(k for k in codes if acc.get(k, 0) < SMALL)
        want_unc = sorted(k for k, x in oracle["lectures"].items() if x["uncertain"])
        if z.get("petites") != want_small:
            bad.append((serie, dip, "petites", len(z.get("petites") or []), len(want_small)))
        if z.get("incertaines") != want_unc:
            bad.append((serie, dip, "incertaines", len(z.get("incertaines") or []), len(want_unc)))
    P = c.mod("planb")
    if "small_cohort" not in P._view({"small_cohort": True, "zone": "securite"}, None):
        bad.append("Plan B's target view drops small_cohort")
    if P._view({"small_cohort": True}, None).get("small_cohort") is not True:
        bad.append("Plan B's target view: small_cohort not carried")
    out = node(c.js, PAGE_NAMES, """{
      s: zoneBadgeOf({ zone: "securite", small_cohort: true, large: true }), c: zoneBadgeOf({ zone: "cible", small_cohort: true }),
      plain: zoneBadgeOf({ zone: "securite", large: true }), none: zoneBadgeOf({ zone: null, small_cohort: true }),
      ind: zoneBadgeOf({ zone: "indetermine", small_cohort: true }), n: SMALL_COHORT }""")
    # owner, 2026-12-16: the small sécurité is drawn uncertain (dashed) and its reliability says « moyenne »
    if "z-unc" not in out["s"] or "fiabilité&nbsp;: moyenne" not in out["s"] or " large" in out["s"] or "moins de 10 élèves de votre bac y sont finalement entrés" not in out["s"]:
        bad.append(("small sécurité", out["s"][-160:]))
    if "incertain" in out["c"] or "moins de 10 élèves de votre bac y sont finalement entrés" not in out["c"]:
        bad.append(("small cible", out["c"][-160:]))
    if "moins de 10" in out["plain"] or " large" not in out["plain"] or "moins de 10" in out["none"] or "moins de 10" in out["ind"]:
        bad.append(("plain", out["plain"][-120:], out["none"]))
    if out["n"] != JR.SMALL_COHORT or JR.SMALL_COHORT != SMALL or c.mod("calibration").SOLIDE_MIN_ADMIS != JR.SMALL_COHORT:
        bad.append(("threshold", out["n"], JR.SMALL_COHORT))
    renderers = {"search card": (top(c.js, "carteCard"), "zoneBadgeOf({ zone: z, uncertain: f.uncertain, large: f.large, small_cohort: f.small_cohort, hesite: f.hesite }, true)"),
                 "Où je me situe": (c.js, '<td data-label="Zone">${zoneBadgeOf(f)}${zoneAxisNote(f)}'),
                 "Mes vœux": (c.js, '<td data-label="Zone">${v.status === "ok" ? zoneBadgeOf(v) :'),
                 "L'essentiel": (top(c.js, "fillZoneTile"), "${smallCohortTxt(target)} : lecture moins solide"),
                 "map rows": (c.js, "f.small_cohort = ok && !!f.zone && petites.has(f.cod_aff_form)"),
                 "average reading keeps the list": (top(c.js, "carteZonesLocal"), "petites: z.petites || []")}
    bad += [f"{k}: no small-cohort badge" for k, (where, s) in renderers.items() if s not in where]
    if re.search(r"moins de 10 admis (?:en bac|de votre bac : lecture)", c.js):
        bad.append("a hand-written small-cohort badge left")
    tile = node(c.js, PAGE_NAMES + ("zonePublie", "zonePillHtml", "fillZoneTile"), """[
      { zone: "securite", large: true, small_cohort: true }, { zone: "cible", small_cohort: true, uncertain: true },
      { zone: "securite", large: true }].map((t) => { EL.v.innerHTML = ""; EL.n.textContent = ""; fillZoneTile(t); return [EL.v.innerHTML, EL.n.textContent]; })""",
               prelude="""const EL = { v: { innerHTML: "" }, n: { textContent: "" } };
const document = { getElementById: () => ({ querySelector: (q) => (q === ".sum-value" ? EL.v : EL.n) }) };
const fillPosHalf = () => {};   // option A (2026-12-13): L'essentiel's second bubble, red team bulles BB3
""")
    (s_pill, s_note), (c_pill, c_note), (l_pill, l_note) = tile
    if "moins de 10 élèves de votre bac y sont finalement entrés" not in s_note or " large" in s_pill or "moins de 10 élèves de votre bac y sont finalement entrés" not in c_note \
            or "incertaine" not in c_note or " large" not in l_pill or "moins de 10" in l_note:
        bad.append(("L'essentiel", tile))
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------------------------------------------ ZU4 texts per bac
@check("ZU4 zone texts follow the bac: never « spécialités » to a bac techno / pro, « vos deux spécialités » to a bac général")
def zu4(c: Ctx):
    bad = []
    names = BASE + ("ZONE_RULES", "zoneSerie", "ZONE_TAUX", "zoneHelp", "ZONE_AXIS", "ZONE_AXIS_VOIE", "zoneAxis")
    zs = ["securite", "securite_large", "cible", "ambitieux", "hors_profil"]
    out = node(c.js, names, "{ " + ", ".join(f'{s}: [...ZS.map((z) => zoneHelp(z, "{s}")), zoneAxis("{s}")]' for s in ("bg", "bt", "bp"))
               + ", none: [...ZS.map((z) => zoneHelp(z)), zoneAxis()] }", prelude="const ZS = " + json.dumps(zs) + ";\n")
    for s in ("bt", "bp"):
        if any("spécialité" in t for t in out[s]) or "estimé" not in out[s][0] or "estimé" not in out[s][-1]:
            bad.append((s, [t[-80:] for t in out[s] if "spécialité" in t][:2]))
    if "vos deux spécialités" not in out["bg"][0] or "vos deux spécialités" not in out["bg"][-1]:
        bad.append(("bg", out["bg"][0][-80:]))
    if out["none"] != out["bg"]:
        bad.append("without a profile store, not the bac général texts")
    if "${esc(zoneAxis())}" not in top(c.js, "zoneLegend"):
        bad.append("the legend does not read zoneAxis()")
    if "bacProfile()" not in top(c.js, "zoneSerie"):
        bad.append("zoneSerie does not read the profile")
    # Codex (PR T4): a zone read for another profile than the stored one (a shared list read for its joined profile) is explained
    # for THAT profile's bac: the reader's own bac techno never turns a bac général zone into an « accès estimé » sentence
    seen = node(c.js, PAGE_NAMES, """{ bg_read_by_bt: zoneBadgeOf({ zone: "securite" }, false, "bg"), bt_read_by_bt: zoneBadgeOf({ zone: "securite" }),
      bt_read_by_bg: zoneBadgeOf({ zone: "ambitieux" }, false, "bp") }""", prelude='function bacProfile() { return { serie: "bt" }; }\n')
    if "vos deux spécialités" not in seen["bg_read_by_bt"] or "estimé" in seen["bg_read_by_bt"]:
        bad.append(("bac général list read by a bac techno", seen["bg_read_by_bt"][-120:]))
    if "estimé" not in seen["bt_read_by_bt"] or "spécialité" in seen["bt_read_by_bt"]:
        bad.append(("own bac techno", seen["bt_read_by_bt"][-120:]))
    if "estimé" not in seen["bt_read_by_bg"] or "spécialité" in seen["bt_read_by_bg"]:
        bad.append(("bac pro list", seen["bt_read_by_bg"][-120:]))
    if "zoneBadgeOf(v, false, prof.serie)" not in top(c.js, "viewListe"):
        bad.append("the shared list explains its zones for the reader's bac, not the joined profile's")
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ ZU5 published zeros
def zero_codes(c: Ctx, b: str) -> dict:
    latest = c.latest()
    return dict(c.con.execute(f"""SELECT cod_aff_form, nb_voe_pp_{b} + coalesce(nb_voe_pc_{b}, 0) FROM core.formation_year
        WHERE session = ? AND nb_voe_pp_{b} + coalesce(nb_voe_pc_{b}, 0) > 0 AND prop_tot_{b} = 0""", [latest]).fetchall())


@check("ZU5 published zeros: « aucune proposition », the count and « rare », never « 0 % » or « fermé » (stage 2, search card, pages)")
def zu5(c: Ctx):
    bad = []
    latest = c.latest()
    J = c.mod("journey")
    types_ = [r[0] for r in c.con.execute("SELECT DISTINCT spe_type_key FROM core.taxonomy_rule WHERE spe_type_key IS NOT NULL").fetchall()] + [JR.SANS_TYPE]
    for b in ("bt", "bp"):
        zero = zero_codes(c, b)
        others = [r[0] for r in c.con.execute(f"""SELECT cod_aff_form FROM core.formation_year WHERE session = ?
            AND prop_tot_{b} > 0 ORDER BY hash(cod_aff_form) LIMIT 40""", [latest]).fetchall()]
        sample = sorted(zero)[:40] + others
        if not sample:
            continue
        rows = J.stage2(c.con, None, "ab", types_[0], None, serie=b, only=sample, types=types_, limit=len(sample) + 1)["formations"]
        for f in rows:
            want = {"candidats": zero[f["cod_aff_form"]], "session": latest} if f["cod_aff_form"] in zero else None
            if want:
                # audit 8 lot L: the campaigns of the formation's lineage with candidates of the route, and those with none
                # proposed, re-read here from core.formation_year (never from journey's SQL)
                n, z = c.con.execute(f"""SELECT count(*) FILTER (WHERE fy.nb_voe_pp_{b} + coalesce(fy.nb_voe_pc_{b}, 0) > 0),
                    count(*) FILTER (WHERE fy.nb_voe_pp_{b} + coalesce(fy.nb_voe_pc_{b}, 0) > 0 AND fy.prop_tot_{b} = 0)
                    FROM core.lineage l JOIN core.formation_year fy USING (session, cod_aff_form)
                    WHERE l.lineage_id = (SELECT lineage_id FROM core.lineage WHERE cod_aff_form = ? AND session = ?)""",
                    [f["cod_aff_form"], latest]).fetchone()
                want = {**want, "campagnes": n, "sans": z}
            if f.get("zero_publie") != want:
                bad.append((b, f["cod_aff_form"], f.get("zero_publie"), want))
        if zero and not any(f.get("zero_publie") for f in rows):
            bad.append((b, "no zero row read"))
    V = c.mod("voeux")
    if "zero_publie" not in V.ROW_KEYS:
        bad.append("Mes vœux rows drop zero_publie")
    CA = c.mod("carte")
    lines = CA._bac_lines(c.con)
    rep = set()
    if c.con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'core' AND table_name = 'rapport'").fetchone()[0]:
        rec = " AND recoupe" if c.con.execute("SELECT count(*) FROM information_schema.columns WHERE table_schema = 'core' AND table_name = 'rapport' AND column_name = 'recoupe'").fetchone()[0] else ""
        rep = {r[0] for r in c.con.execute(f"SELECT DISTINCT cod_aff_form FROM core.rapport WHERE session = ?{rec}", [latest]).fetchall()}
    n_zero = 0
    for b in ("bg", "bt", "bp"):
        zero = zero_codes(c, b)
        for cod, x in lines.items():
            want = cod in zero and cod not in rep
            got = bool(x["bacs"][b].get("zero"))
            n_zero += got
            if got != want or (got and (x["bacs"][b]["n"] != zero[cod] or x["bacs"][b]["taux"] is not None)):
                bad.append(("bac line", cod, b, x["bacs"][b], want))
    names = BASE + ("ZERO_RARE", "zeroCampsTxt", "zeroPublieTxt", "bacAccesHtml")
    out = node(c.js, names, """{ a: bacAccesHtml({ zero: true, n: 348, source: "publie", taux: null }),
      one: bacAccesHtml({ zero: true, n: 1, source: "publie", taux: null }), t: zeroPublieTxt(348, 2025),
      t4: zeroPublieTxt(348, 2025, { campagnes: 4, sans: 4 }), t2: zeroPublieTxt(348, 2025, { campagnes: 4, sans: 1 }),
      t1: zeroPublieTxt(348, 2025, { campagnes: 1, sans: 1 }) }""",
               prelude='const pct1 = (v) => `${v} %`;\n')
    for k in ("a", "one", "t"):
        if "aucune proposition" not in out[k] or "%" in out[k] or "ferm" in out[k] or "rare" not in out[k]:
            bad.append((k, out[k]))
    # audit 8 lot L: « 0 sur 4 » when every published campaign had no proposal, the count of campaigns with one otherwise,
    # nothing for a single campaign
    if "0 sur 4" not in out["t4"] or "3 des 4 campagnes" not in out["t2"] or "campagne" in out["t1"] or "rare" not in out["t4"]:
        bad.append(("campaigns", out["t4"], out["t2"], out["t1"]))
    if "348" not in out["a"] or "348" not in out["t"] or "2025" not in out["t"]:
        bad.append(("count", out["a"], out["t"]))
    pages = node(c.js, BASE + ("pct1", "ESTIM_DEF", "estimTag", "ZERO_RARE", "zeroCampsTxt", "zeroPublieTxt", "DBL_SEUIL", "ligneForte", "FICHE_BAC", "ficheWho", "ficheSrc", "voieFigure", "zoneRatePick", "vxVoieFigure", "PR_SOURCE",
                               "PR_COUNTS", "profileRateTile"), """{
      vx: vxVoieFigure({ status: "ok", taux_acces_ens: 0, zero_publie: { candidats: 348, session: 2025 } }, {}),
      vxEst: vxVoieFigure({ status: "ok", taux_acces_ens: 12.5 }, {}),
      tile: profileRateTile({ kind: "serie", source: "voie", taux: 0, candidats: 348, what: "votre bac" }),
      tileRate: profileRateTile({ kind: "serie", source: "voie", taux: 12, candidats: 348, what: "votre bac" }) }""")
    for k in ("vx", "tile"):
        if "aucune proposition" not in pages[k] or "0 %" in pages[k] or "348" not in pages[k] or "ferm" in pages[k]:
            bad.append((k, pages[k][:160]))
    if "aucune proposition" in pages["vxEst"] or "aucune proposition" in pages["tileRate"]:
        bad.append("a published zero said for a positive rate")
    if "${f.zero_publie ? `aucune proposition" not in c.js and "if (f.zero_publie && !zonePublie(s)) return `aucune proposition" not in top(c.js, "situeTaux"):
        bad.append("Où je me situe: an estimated 0 % for a published zero")
    if "zero_publie" in JR.STAGE2_DROPPED:
        bad.append("public stage 2 drops zero_publie")
    return not bad, f"{n_zero} bac lines with a published zero; problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ ZU6 gate label
@check("ZU6 « Filière accessible » for a bac techno / pro is « On y trouve des bacs technos / pros », rows and legend")
def zu6(c: Ctx):
    bad = []
    out = node(c.js, ("GATES", "GATE_VOIE", "gateLabel"), """Object.fromEntries(Object.keys(GATES).map((g) =>
      [g, [gateLabel(g, false), gateLabel(g, true), gateLabel(g, "bt"), gateLabel(g, "bp"), gateLabel(g, "bg")]]))""")
    if out["accessible"][2:4] != ["On y trouve des bacs technos", "On y trouve des bacs pros"]:
        bad.append(("route", out["accessible"]))
    if out["accessible"][0] != "Filière accessible" or out["accessible"][4] != "Filière accessible":
        bad.append(("bac général", out["accessible"]))
    if any("accessible" in x for g, v in out.items() for x in v[2:4]):
        bad.append("« accessible » said to a bac techno / pro")
    m = top(c.js, "stage1SeriesMatrix")
    if "${gateLabel(f.gate, s1.serie)}</span>" not in m or "${gateLabel(k, s1.serie)} (" not in m:
        bad.append("the route table does not read the student's bac")
    return not bad, f"problems {bad[:3]}"


# ------------------------------------------------------------------------------------------------------ ZU7 mutation test
def mutants():
    js, py = "js", "py"
    return [
        ("« sûr » back in the alert", js, 'href="#/voeux">Aucun vœu de sécurité solide</a>', 'href="#/voeux">Aucun vœu de sécurité sûr</a>', "ZU1"),
        ("« sûre » back on the privacy page", ("py", "legal.py"), "au moins un vœu de sécurité solide ?", "au moins un vœu de sécurité sûr ?", "ZU1"),
        ("definition typed", js, "${R.securite_access} % et au moins ${Math.round(R.securite_cdf * 100)} admis sur 100 avaient votre mention", "70 % et au moins la moitié des admis avaient votre mention", "ZU1"),
        ("measure keeps small cohorts", ("src", "calibration"), 'if (prev["margins"].get("acc_bg") or 0) < SOLIDE_MIN_ADMIS:\n                continue\n', "", "ZU2"),
        ("measure counts uncertain sécurités", ("src", "calibration"), 'z = zone_of(years, hist, m, prev["taux"])\n                if z is None or z["zone"] != "securite" or z["uncertain"]:', 'z = zone_of(years, hist, m, prev["taux"])\n                if z is None or z["zone"] != "securite":', "ZU2"),
        ("measure on the same year", ("src", "calibration"), 'o = zone_of(years, [t], m, nxt["taux"])\n                if o is None:\n                    continue\n                n += 1',
         'o = zone_of(years, hist, m, prev["taux"])\n                if o is None:\n                    continue\n                n += 1', "ZU2"),
        ("stability printed for a bac pro", js, 'if ((serie || "bg") !== "bg" || !S || !Number', 'if (!S || !Number', "ZU2"),
        ("stability typed", js, "const sur10 = Math.round(S.taux * 10);", "const sur10 = 8;", "ZU2"),
        ("META without the measure", ("py", "api.py"), '"solide": CAL.solide(_con().cursor()),', '"solide": None,', "ZU2"),
        ("map zones without petites", ("src", "carte"), "        if f.get(\"small_cohort\"):\n            petites.append(f[\"cod_aff_form\"])\n", "", "ZU3"),
        ("map zones without incertaines", ("src", "carte"), "        if f.get(\"uncertain\"):\n            incertaines.append(f[\"cod_aff_form\"])\n", "", "ZU3"),
        ("small badge on « indéterminé »", js, "f.small_cohort && READ_ZONES.includes(f.zone)", "f.small_cohort && ZONES[f.zone]", "ZU3"),
        ("search card without the badge", js, "zoneBadgeOf({ zone: z, uncertain: f.uncertain, large: f.large, small_cohort: f.small_cohort, hesite: f.hesite }, true)", "zoneBadge(z, false, f.large)", "ZU3"),
        ("small sécurité drawn large", js, 'zoneBadge(f && f.zone, !!(f && f.uncertain) || (small && f.zone === "securite"), f && f.large, serie, fiabiliteOf(f))', "zoneBadge(f && f.zone, !!(f && f.uncertain), f && f.large, serie, fiabiliteOf(f))", "ZU3"),
        ("badge drops the bac read", js, 'f && f.large, serie, fiabiliteOf(f))}${small ?', 'f && f.large, undefined, fiabiliteOf(f))}${small ?', "ZU4"),
        ("badge help ignores the bac read", js, 'zoneHelp(L ? "securite_large" : z, serie || zoneSerie())', 'zoneHelp(L ? "securite_large" : z)', "ZU4"),
        ("shared list reads the reader's bac", js, "zoneBadgeOf(v, false, prof.serie)", "zoneBadgeOf(v)", "ZU4"),
        ("L'essentiel silent", js, "if (small) el.querySelector(\".sum-note\").textContent", "if (false) el.querySelector(\".sum-note\").textContent", "ZU3"),
        ("Plan B target drops it", ("src", "planb"), '    v["small_cohort"] = bool(f.get("small_cohort"))', "    pass", "ZU3"),
        ("page threshold typed apart", js, "const SMALL_COHORT = 10;", "const SMALL_COHORT = 20;", "ZU3"),
        ("pair sentence for every bac", js, 'tx = serie === "bt" || serie === "bp" ? ZONE_TAUX.voie : ZONE_TAUX.general', "tx = ZONE_TAUX.general", "ZU4"),
        ("axis for every bac", js, '(serie === "bt" || serie === "bp" ? ZONE_AXIS_VOIE : ZONE_AXIS)', "ZONE_AXIS", "ZU4"),
        ("legend typed", js, '<p class="small muted">${esc(zoneAxis())}</p>', '<p class="small muted">${esc(ZONE_AXIS)}</p>', "ZU4"),
        ("zero flag dropped", ("src", "journey"), 'and x["serie_proposal_rate"] == 0 else None)', "and False else None)", "ZU5"),
        ("zero on any small rate", ("src", "journey"), 'and x["serie_proposal_rate"] == 0 else None)', 'and (x["serie_proposal_rate"] or 0) < 5 else None)', "ZU5"),
        ("search card zero dropped", ("src", "carte"), "                if n > 0 and prop[b] == 0:", "                if False:", "ZU5"),
        ("0 % printed", js, 'if (x.zero && isNum(x.n) && x.n > 0) return `<strong>aucune proposition</strong>', 'if (x.zero && isNum(x.n) && x.n > 0) return `<strong>0 %</strong>', "ZU5"),
        ("« fermé »", js, 'const ZERO_RARE = "rare pour ce bac";', 'const ZERO_RARE = "formation fermée à ce bac";', "ZU5"),
        ("Mes vœux estimate 0 %", js, "  if (v.zero_publie) return `aucune proposition", "  if (false) return `aucune proposition", "ZU5"),
        ("vœux rows drop it", ("src", "voeux"), '"small_cohort", "zero_publie", "home_academie"', '"small_cohort", "home_academie"', "ZU5"),
        ("accessible to a bac pro", js, 'g === "accessible" && GATE_VOIE[serie] ? GATE_VOIE[serie] : GATES[g].label', "GATES[g].label", "ZU6"),
        ("route table reads « true »", js, "${gateLabel(f.gate, s1.serie)}</span>", "${gateLabel(f.gate, true)}</span>", "ZU6"),
    ]


@check("ZU7 mutation test: every seeded bug in ZU1-ZU6 is caught by the check it targets")
def zu7(c: Ctx):
    by = {fn.check_name.split()[0]: fn for fn in CHECKS}
    missed, unused = [], []
    for name, where, old, new, target in mutants():
        saved = (c.js, dict(c.src), dict(c.py))
        if where == "js":
            if c.js.count(old) != 1:
                unused.append(name)
                continue
            c.js = c.js.replace(old, new)
        elif where[0] == "src":
            if c.src[where[1]].count(old) != 1:
                unused.append(name)
                continue
            c.src[where[1]] = c.src[where[1]].replace(old, new)
        else:
            if c.py[where[1]].count(old) != 1:
                unused.append(name)
                continue
            c.py[where[1]] = c.py[where[1]].replace(old, new)
        try:
            ok, _ = by[target](c)
        except Exception:  # noqa: BLE001 - a crash is a catch
            ok = False
        finally:
            c.js, c.src, c.py = saved[0], saved[1], saved[2]
        if ok:
            missed.append(name)
    n = len(mutants())
    return not missed and not unused, f"{n - len(missed) - len(unused)}/{n} caught; missed {missed}; not applied {unused}"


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
    res = run(a.db, a.real, set(a.checks.split(",")) if a.checks else None)
    for r in res:
        print(f"{'PASS' if r['ok'] else 'FAIL'} {r['check']} ({r['s']} s)\n     {r['detail']}")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
