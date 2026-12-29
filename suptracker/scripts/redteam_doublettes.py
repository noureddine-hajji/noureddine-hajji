"""Red team of the "Doublettes" sprint: proposal rates by doublette (group, national) and by bac route (formation).

    python scripts/redteam_doublettes.py [--db data/suptracker.duckdb] [--real]

  D1 units: the SIES column named "voeux" counts CANDIDATES. Its acceptations equal the formations' admits from the bac
     général (summed over the formations of the group), while it stays below the formations' bac général vœux; the
     audit maps it to n_candidats (no more "missing")
  D2 re-derivation: every figure of a group (each doublette, all candidates, the "Autres doublettes" bucket, pooled and
     per campaign) recomputed from core.specialites with an independent reading (levels 0-1, both spelling orders pooled,
     the counting-break campaigns left out by an independent re-implementation of the rule)
  D3 rules: rare = fewer than 20 candidates over the campaigns; the bucket is the exact sum of the rare doublettes; a
     doublette with enough candidates is never replaced; the bucket is always flagged as an estimation (Python twin and
     page twin agree on crafted cases)
  D4 per-route rates of a formation re-derived from its published counts (candidates with a proposal / candidates of
     the series, main + complementary phase), each campaign of its lineage; fewer than 20 candidates = fragile
  D5 colours: --voie-bg / --voie-bt / --voie-bp in every theme, far from each zone colour, the accent and each other;
     the page draws a route only with its name
  D6 one figure everywhere: stage 1 of "Mon parcours", the formation page, the vœux list and the 4-year curves give the
     same rate for the same group and doublette; a formation without a group shows no doublette figure
  D7 wording: national, per group, "pas des chances", never a probability; vouvoiement
  D8 page run with Node on hostile data: escaped, every stacked figure labelled, a rare doublette shows the bucket
  D12 more proposals than candidates in the ministry's counts (2023, 2024): up to a tenth more, the rate reads 100 %;
     beyond, no rate and no estimated access that campaign (both come from these counts); the candidates kept, the campaign marked; the page says why, naming the bac and the years (owner, 2026-12-27)
  D9 mutation test (each mutant must fail a check; mutants are built in memory, no source file is written)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import jstext  # noqa: E402  (sprint Q4: the page helpers the Node harnesses need)
sys.path.insert(0, str(ROOT))

from suptracker import doublettes as DB  # noqa: E402
from suptracker import journey as J  # noqa: E402

STATIC = ROOT / "suptracker" / "static"
CHECKS = []
CHANCE = re.compile(r"(?i)\bprobabilit|\d+\s*%\s*de chances|chances? d'[eê]tre (?:admis|pris)|vous serez admis|garanti")
FORMAL = re.compile(r"\b(?:[Tt]u|[Tt]on|[Tt]a|[Tt]es|[Tt]oi)\b")
M = {"DB": DB, "J": J}          # the modules the checks call (the mutation test swaps in mutated copies, in memory)



def _node_run(node: str, prog: str, **kw):
    """The program goes through a file: the page code it carries grew past the kernel's 128 KB limit for one argument
    (audit PR 4: « Argument list too long »)."""
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as fh:
        fh.write(prog)
    try:
        return subprocess.run([node, fh.name], **kw)
    finally:
        os.unlink(fh.name)

def check(name):
    def deco(fn):
        fn.check_name = name
        CHECKS.append(fn)
        return fn
    return deco


class Ctx:
    def __init__(self, db: Path, real: bool = False):
        self.db, self.real = db, real
        self.con = duckdb.connect(str(db), read_only=True)
        self.js = (STATIC / "app.js").read_text()
        self.css = (STATIC / "style.css").read_text()
        self.types = [t for (t,) in self.con.execute("SELECT DISTINCT type_key FROM mart.spe_group ORDER BY 1").fetchall()]
        self.sample_types = self.types if not real else self.types[:: max(1, len(self.types) // 15)] + [
            t for t in ("licence l as", "licence sciences juridiques") if t in self.types]


# ------------------------------------------------------------------ independent reading
def independent(con) -> dict:
    """{type_key: {session: {doublette_key: [cand, prop, acc]}}} from core.specialites, levels 0-1, national row apart."""
    key_of = dict(con.execute("SELECT doublette, doublette_key FROM core.spe_doublette").fetchall())
    out = {}
    for ft, d, s, c, p, a, lvl in con.execute("""SELECT formation_type, doublette, session, n_candidats, n_proposition, n_accepte,
                                                        aggregation_level FROM core.specialites""").fetchall():
        if lvl not in (None, "0", "1") or d not in key_of or ft is None:
            continue
        tk = J.type_key(ft)
        if tk == J.NATIONAL_TYPE:
            continue
        x = out.setdefault(tk, {}).setdefault(s, {}).setdefault(key_of[d], [0, 0, 0])
        x[0] += c or 0
        x[1] += p or 0
        x[2] += a or 0
    return out


def breaks_of(ind: dict) -> dict:
    """The counting-break rule, written again: {type_key: [sessions left out]}."""
    res = {}
    for tk, by in ind.items():
        tot = {s: (sum(v[0] for v in d.values()), sum(v[1] for v in d.values())) for s, d in by.items()}
        mc, mp = min(c for c, _ in tot.values()), min(p for _, p in tot.values())
        if mp >= 2000:
            res[tk] = sorted(s for s, (c, p) in tot.items() if c > 2 * mc and p < 1.5 * mp)
    return res


def pct(p, c):
    return None if not c else round(100.0 * p / c, 1)


def official_check(con) -> tuple[bool, str]:
    import csv
    files = sorted((ROOT / "data" / "sources").glob("fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux*.csv"))
    if not files:
        return True, "no official CSV committed"
    with open(files[-1], encoding="utf-8-sig") as fh:
        rows = list(csv.reader(fh, delimiter=";"))
    head, body = rows[0], rows[1:]
    label = "Nombre de candidats bacheliers ayant confirmé au moins un vœu" in head
    # the export joins a pair with « & » since 2026-11-26 (« , » before, as in the committed CSV): the separator is format only
    sep = lambda d: (d or "").replace("&", ",")  # noqa: E731
    db = {(str(s), sep(d), f): (c, p, a) for s, f, d, c, p, a in con.execute(
        "SELECT session, formation_type, doublette, n_candidats, n_proposition, n_accepte FROM core.specialites WHERE source = 'specialites_2021_2024'").fetchall()}
    seen = [r for r in body if (r[0], r[1], r[2]) in db]
    diff = [r[:3] for r in seen if db[(r[0], r[1], r[2])] != (int(r[3]), int(float(r[4])), int(r[5]))]
    years = {r[0] for r in seen}
    ok = label and len(seen) > 0 and not diff and years >= {"2022", "2023", "2024"} - {y for y in ("2022", "2023", "2024") if not any(k[0] == y for k in db)}
    return ok, f"label says candidates {label}; {len(seen)} rows compared, {len(diff)} different {diff[:2]}"


# ------------------------------------------------------------------ checks


def reo_defs(js: str) -> str:
    """Sprint 21: the page's own isReo / bacProfile / REO_LABEL, for harnesses that render profile-reading cards."""
    one = [ln for ln in js.splitlines() if ln.startswith(("const isReo = ", "const REO_LABEL = "))]
    fn = re.search(r"^function bacProfile\(\) \{.*?^\}", js, re.M | re.S).group(0)
    return "\n".join(one) + "\n" + fn + "\n"



@check("D1 units: the SIES 'voeux' column counts candidates (acceptations = formations' bac général admits, below their vœux)")
def d1(c: Ctx):
    last = c.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    spe = dict((t, (cand, acc)) for t, cand, acc in c.con.execute(
        "SELECT type_key, sum(candidats), sum(acceptations) FROM mart.spe_filiere WHERE session = ? GROUP BY 1", [last]).fetchall())
    fy = dict((t, (v, a)) for t, v, a in c.con.execute(f"""
        SELECT r.spe_type_key, sum({J.series_candidates_sql('bg')}), sum(fy.acc_bg) FROM core.formation_year fy
        JOIN core.taxonomy_link t USING (session, cod_aff_form) JOIN core.taxonomy_rule r USING (rule_id)
        WHERE fy.session = ? GROUP BY 1""", [last]).fetchall())
    both = [t for t in spe if t in fy and t != J.NATIONAL_TYPE and (spe[t][1] or 0) >= (200 if c.real else 1)]
    close = [t for t in both if abs((spe[t][1] or 0) - (fy[t][1] or 0)) <= max(5, 0.05 * (fy[t][1] or 0))]
    # where the site's formation groups match SIES's (acceptations within 5 %), people stay below the vœux; elsewhere the
    # gap comes from the group mapping (e.g. archéologie: 307 SIES admits vs 2 431 in the mapped formations), not the units
    below = [t for t in close if (spe[t][0] or 0) <= (fy[t][0] or 0)]
    audit = dict(c.con.execute("SELECT canonical, upstream FROM meta.schema_audit WHERE canonical LIKE 'specialites%n_candidats'").fetchall())
    missing = [k for (k,) in c.con.execute("SELECT canonical FROM meta.schema_audit WHERE canonical LIKE 'specialites%' AND status = 'missing'").fetchall()]
    audit_ok = bool(audit) and all(v == "voeux" for v in audit.values()) and not missing
    share = len(close) / max(1, len(both))
    order = c.con.execute("SELECT count(*) FROM core.specialites WHERE n_candidats < n_proposition OR n_proposition < n_accepte").fetchone()[0]
    # the owner's CSV export of the same SIES dataset names the column "Nombre de candidats bacheliers ayant confirmé au moins
    # un vœu": its counts must equal the ingested rows, row by row (2022-2024)
    official = official_check(c.con)
    if not c.real:      # the synthetic fixture's specialty counts are not built from its formations: units on real data only
        return audit_ok and order == 0, f"synthetic: audit {audit}, still missing {missing}; rows with candidates < proposals < acceptations broken: {order}"
    ok = both and share >= 0.75 and len(below) == len(close) and audit_ok and order == 0 and official[0]
    return ok, (f"{len(both)} groups; acceptations = formations' bac général admits (±5 %) in {len(close)} ({share:.0%}); "
                f"candidates ≤ formations' vœux in {len(below)}/{len(close)} of them; audit {audit}, still missing {missing}; order broken in {order} rows; official CSV {official[1]}")


@check("D2 every figure of a group re-derived independently (doublettes, all, 'Autres doublettes', pooled and per campaign, breaks left out)")
def d2(c: Ctx):
    ind = independent(c.con)
    brk = breaks_of(ind)
    bad = []
    for tk in c.sample_types:
        g = M["DB"].for_group(c.con, tk)
        by = {s: d for s, d in ind.get(tk, {}).items() if s not in brk.get(tk, [])}
        pooled = {}
        for s, d in by.items():
            for k, v in d.items():
                x = pooled.setdefault(k, [0, 0, 0])
                for i in range(3):
                    x[i] += v[i]
        rare = {k for k, v in pooled.items() if v[0] < 20}
        if g is None:
            bad.append((tk, "missing"))
            continue
        if sorted(g.get("campagnes_ecartees", [])) != brk.get(tk, []):
            bad.append((tk, "breaks", g.get("campagnes_ecartees"), brk.get(tk)))
        for d in g["doublettes"]:
            v = pooled.get(d["key"], [0, 0, 0])
            if (d["candidats"], d["propositions"], d["acceptations"]) != tuple(v) or d["taux"] != pct(v[1], v[0]) or d["rare"] != (d["key"] in rare):
                bad.append((tk, d["key"], "pooled"))
            for tr in d["trend"]:
                vv = by.get(tr["session"], {}).get(d["key"], [0, 0, 0])
                if tr["candidats"] != vv[0] or tr["taux"] != pct(vv[1], vv[0]):
                    bad.append((tk, d["key"], tr["session"]))
        tot = [sum(v[i] for v in pooled.values()) for i in range(3)]
        aut = [sum(pooled[k][i] for k in rare) for i in range(3)]
        if (g["tous"]["candidats"], g["tous"]["taux"]) != (tot[0], pct(tot[1], tot[0])):
            bad.append((tk, "tous"))
        if (g["autres"]["candidats"], g["autres"]["taux"], g["autres"]["n_doublettes"]) != (aut[0], pct(aut[1], aut[0]), len(rare)):
            bad.append((tk, "autres", g["autres"]["candidats"], aut[0]))
    # the build itself, re-run on a scratch copy: the stored break table must be what the rule gives
    mem = duckdb.connect(":memory:")
    mem.execute("CREATE SCHEMA mart")
    cols = [r[0] for r in c.con.execute("DESCRIBE mart.spe_filiere").fetchall()]
    mem.execute(f"CREATE TABLE mart.spe_filiere ({', '.join(f'{x} {t}' for x, t in c.con.execute('SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position', ['mart', 'spe_filiere']).fetchall())})")
    mem.executemany(f"INSERT INTO mart.spe_filiere VALUES ({', '.join('?' for _ in cols)})", c.con.execute("SELECT * FROM mart.spe_filiere").fetchall())
    # plus a crafted group with the Licence L.AS counting break, so the rule is exercised on any warehouse
    for s, cc, pp in ((2022, 96307, 53522), (2023, 272454, 55246), (2024, 262625, 56058), (2025, 103979, 53442)):
        mem.execute("INSERT INTO mart.spe_filiere (session, type_key, type_label, doublette_key, candidats, propositions, acceptations) "
                    "VALUES (?, 'zz rupture', 'ZZ', 'A+B', ?, ?, 1)", [s, cc, pp])
    M["DB"].build(mem)
    rebuilt = {}
    for tk, s in mem.execute("SELECT type_key, session FROM mart.spe_break ORDER BY 1, 2").fetchall():
        rebuilt.setdefault(tk, []).append(s)
    want = {k: v for k, v in brk.items() if v}
    if rebuilt != {**want, "zz rupture": [2023, 2024]}:
        bad.append(("build break rule", rebuilt, want))
    mem.close()
    return not bad, f"{len(c.sample_types)} groups; breaks {want}; problems {bad[:3]}"


@check("D11 stage 1 destination share and index: national denominators over the SAME campaigns as the group (breaks left out of both)")
def d11(c: Ctx):
    rows = c.con.execute("SELECT type_key, session, doublette_key, acceptations FROM mart.spe_filiere").fetchall()
    brk = {}
    for tk, s in c.con.execute("SELECT type_key, session FROM mart.spe_break").fetchall():
        brk.setdefault(tk, set()).add(s)
    nat = M["J"].NATIONAL_TYPE
    acc = {}
    for tk, s, dk, a in rows:
        x = acc.setdefault((tk, s), {})
        x[dk] = x.get(dk, 0) + (a or 0)
    keys = [k for (k,) in c.con.execute("""SELECT doublette_key FROM mart.spe_filiere WHERE type_key IN (SELECT type_key FROM mart.spe_break)
                                           GROUP BY 1 ORDER BY sum(acceptations) DESC LIMIT 2""").fetchall()]
    keys += [k for (k,) in c.con.execute("SELECT doublette_key FROM core.spe_doublette GROUP BY 1 ORDER BY 1 LIMIT 1").fetchall()]
    bad, n = [], 0
    for dk in keys:
        for f in M["J"].stage1(c.con, dk)["filieres"]:
            tk = f["type_key"]
            sess = {s for (t, s) in acc if t == tk and s not in brk.get(tk, set())}
            num = sum(acc[(tk, s)].get(dk, 0) for s in sess)
            num_all = sum(sum(acc[(tk, s)].values()) for s in sess)
            nsess = {s for (t, s) in acc if t == nat and s not in brk.get(tk, set())}
            den = sum(acc[(nat, s)].get(dk, 0) for s in nsess)
            den_all = sum(sum(acc[(nat, s)].values()) for s in nsess)
            want = num / den if den else None
            lift = (num / num_all) / (den / den_all) if num_all and den and den_all else None
            n += 1
            if (want is None) != (f["destination_share"] is None) or (want is not None and abs(want - f["destination_share"]) > 1e-9):
                bad.append((dk, tk, "share", f["destination_share"], want))
            if lift is not None and (f["lift"] is None or abs(lift - f["lift"]) > 1e-9):
                bad.append((dk, tk, "lift", f["lift"], lift))
    return not bad, f"{n} filière rows over {len(keys)} doublettes; break groups {sorted(brk)}; problems {bad[:3]}"


def _crafted():
    mk = lambda k, cand, rare, taux: {"key": k, "label": k, "rare": rare, "candidats": cand, "taux": taux, "trend": []}  # noqa: E731
    return {"doublettes": [mk("A+B", 500, False, 70.0), mk("C+D", 20, False, 50.0), mk("E+F", 19, True, 10.0), mk("G+H", 0, True, None)],
            "autres": {"candidats": 19, "taux": 10.0, "n_doublettes": 2, "trend": []}, "tous": {"candidats": 539, "taux": 66.0, "trend": []}}


PICK_CASES = [("A+B", ("doublette", 70.0)), ("C+D", ("doublette", 50.0)), ("E+F", ("autres", 10.0)), ("G+H", ("autres", 10.0)),
              ("X+Y", ("autres", 10.0)), (None, None)]


def page_pick(js: str):
    m = re.search(r"function pickDoublette\(g, dkey\) \{.*?\n\}", js, re.S)
    node = shutil.which("node")
    if not m or not node:
        return None if m else "missing"
    prog = m.group(0) + """
const [g, keys] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(keys.map((k) => { const x = pickDoublette(g, k); return x ? [x.source, x.taux, !!x.estimation] : null; })));"""
    r = _node_run(node, prog, input=json.dumps([_crafted(), [k for k, _ in PICK_CASES]]), capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout) if r.returncode == 0 else "error: " + r.stderr[-200:]


@check("D3 rules: rare below 20 candidates; the bucket = exact sum of the rare ones; never replaces a doublette with enough candidates")
def d3(c: Ctx):
    py = [M["DB"].pick(_crafted(), k) for k, _ in PICK_CASES]
    py_ok = all((x is None and w is None) or (x and w and (x["source"], x["taux"]) == w and (x["source"] == "autres") == bool(x.get("estimation")))
                for x, (_, w) in zip(py, PICK_CASES))
    js = page_pick(c.js)
    js_ok = js is None or (js != "missing" and not str(js).startswith("error") and all(
        (x is None and w is None) or (x and w and (x[0], x[1]) == w and (x[0] == "autres") == x[2]) for x, (_, w) in zip(js, PICK_CASES)))
    seuil = M["DB"].THRESHOLD == 20 and "const DBL_SEUIL = 20;" in c.js
    real_ok = True
    for tk in c.sample_types[:8]:
        g = M["DB"].for_group(c.con, tk)
        if g and any(d["rare"] != (d["candidats"] < 20) for d in g["doublettes"]):
            real_ok = False
    return py_ok and js_ok and seuil and real_ok, f"Python twin {py_ok}; page twin {js_ok} ({js}); threshold 20 {seuil}; rare flags {real_ok}"


@check("D4 per-route rates of a formation re-derived from its published counts, each campaign; < 20 candidates = fragile")
def d4(c: Ctx):
    cods = [x for (x,) in c.con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year)
                                            ORDER BY hash(cod_aff_form) LIMIT ?""", [20 if c.real else 6]).fetchall()]
    bad = []
    # Codex (PR #37): codes that belong to several lineages, read at EACH of their campaigns (the page of an older session)
    multi = c.con.execute("""SELECT cod_aff_form, session FROM core.lineage WHERE cod_aff_form IN (
                               SELECT cod_aff_form FROM core.lineage GROUP BY 1 HAVING count(DISTINCT lineage_id) > 1 ORDER BY hash(cod_aff_form) LIMIT 4)
                             ORDER BY 1, 2""").fetchall()
    for cod, ses in [(x, None) for x in cods] + multi:
        s = M["DB"].series(c.con, cod, ses) if ses is not None else M["DB"].series(c.con, cod)
        lin = c.con.execute("""SELECT lineage_id FROM core.lineage WHERE cod_aff_form = ? AND (? IS NULL OR session = ?)
                               ORDER BY session DESC LIMIT 1""", [cod, ses, ses]).fetchone()[0]
        if ses is not None and M["DB"].for_formation(c.con, cod, ses)["series"] != s:
            bad.append((cod, ses, "page block not from this session's lineage"))
        rows = c.con.execute("""SELECT fy.session, nb_voe_pp_bg, nb_voe_pc_bg, prop_tot_bg, nb_voe_pp_bt, nb_voe_pc_bt, prop_tot_bt,
                                       nb_voe_pp_bp, nb_voe_pc_bp, prop_tot_bp FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)
                                WHERE l.lineage_id = ? ORDER BY 1""", [lin]).fetchall()
        for i, v in enumerate(("bg", "bt", "bp")):
            want = [(r[0], (r[1 + 3 * i] or 0) + (r[2 + 3 * i] or 0) if r[1 + 3 * i] is not None else None, r[3 + 3 * i]) for r in rows]
            got = [(t["session"], t["candidats"], t["taux"]) for t in s[v]["trend"]]
            exp = [(y, cand, pct(p or 0, cand) if cand and (p or 0) <= cand else 100.0 if cand and p <= 1.1 * cand else None) for y, cand, p in want]    # D12
            if got != exp:
                bad.append((cod, v, got[-1:], exp[-1:]))
            if s[v]["fragile"] != ((s[v]["candidats"] or 0) < 20):
                bad.append((cod, v, "fragile"))
    return not bad, f"{len(cods)} formations + {len(multi)} (code, campaign) pairs of codes in several lineages; problems {bad[:3]}"


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def colours_ok(css: str, js: str) -> tuple[bool, str]:
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    blocks = [m.group(0) for m in re.finditer(r"--zone-securite:[^;]+;[^}]*", body)]
    bad = []
    for b in blocks[:3]:
        tok = dict(re.findall(r"--((?:voie|zone)-[a-z]+|accent):\s*(#[0-9a-fA-F]{6})", b))
        names = [f"voie-{v}" for v in ("bg", "bt", "bp")]
        if any(n not in tok for n in names):
            bad.append("missing voie token")
            continue
        for n in names:                                   # by token NAME: two equal colours are a failure, not "itself"
            for o in names + ["zone-securite", "zone-cible", "zone-ambitieux"]:
                if o != n and o in tok and sum((x - y) ** 2 for x, y in zip(_rgb(tok[n]), _rgb(tok[o]))) ** 0.5 < 60:
                    bad.append((n, tok[n], o, tok[o]))
    decl = re.search(r"const VOIES = \{(.*?)\};", js, re.S)
    js_ok = bool(decl) and all(re.search(rf'{v}: \{{ label: "[^"]+", color: "var\(--voie-{v}\)" \}}', decl.group(1)) for v in ("bg", "bt", "bp")) and \
        'const voiePill = (s) => `<span class="voie-pill" style="color:${VOIES[s].color}">${VOIES[s].label}</span>`;' in js
    acc = [m.group(1) for m in re.finditer(r"--accent:\s*(#[0-9a-fA-F]{6})", body)][:3]
    vo = [m.group(1) for m in re.finditer(r"--voie-(?:bg|bt|bp):\s*(#[0-9a-fA-F]{6})", body)]
    acc_far = all(sum((x - y) ** 2 for x, y in zip(_rgb(v), _rgb(a))) ** 0.5 >= 60 for v in vo for a in acc)
    ok = len(blocks) >= 3 and not bad and js_ok and acc_far
    return ok, f"{len(blocks)} themes; too close {bad[:3]}; page uses tokens with the route name {js_ok}; far from the accent {acc_far}"


@check("D5 route colours: own tokens in every theme, far from the zones, the accent and each other; always with the route's name")
def d5(c: Ctx):
    return colours_ok(c.css, c.js)


@check("D6 one figure everywhere: stage 1, formation page, vœux list and curves agree; no group = no doublette figure")
def d6(c: Ctx):
    bad = []
    keys = [k for (k,) in c.con.execute("SELECT doublette_key FROM core.spe_doublette GROUP BY 1 ORDER BY 1 LIMIT ?", [4 if c.real else 3]).fetchall()]
    for dkey in keys:
        s1 = {f["type_key"]: f for f in M["J"].stage1(c.con, dkey)["filieres"]}
        for tk in c.sample_types[:8] + [t for t in c.sample_types[8:] if t in ("licence l as",)]:
            g = M["DB"].for_group(c.con, tk)
            f = s1.get(tk)
            if not g or not f:
                continue
            mine = next((d for d in g["doublettes"] if d["key"] == dkey), None)
            if mine and mine["candidats"] and (f["offer_rate"] is None or abs(100 * f["offer_rate"] - mine["taux"]) > 0.051
                                               or f["candidates"] != mine["candidats"]):
                bad.append(("stage1", dkey, tk, f["offer_rate"], mine["taux"]))
            if f["rare"] != ((f["candidates"] or 0) < 20) or (f["rare"] and f["autres"] and f["autres"]["taux"] != g["autres"]["taux"]):
                bad.append(("stage1 bucket", dkey, tk))
    from suptracker import voeux as VX
    cods = [x for (x,) in c.con.execute("""SELECT t.cod_aff_form FROM core.taxonomy_link t WHERE t.session = (SELECT max(session) FROM core.formation_year)
                                            ORDER BY hash(t.cod_aff_form) LIMIT 4""").fetchall()]
    if keys and cods:
        a, b = keys[0].split("+")
        v = VX.evaluate(c.con, cods, serie="bg", dkey=keys[0], mention="ab")
        for x in v["voeux"]:
            if x["status"] != "ok":
                continue
            want = M["DB"].pick(M["DB"].for_group(c.con, x["type_key"]), keys[0])
            want = {k: w for k, w in want.items() if k != "trend"} if want else None
            if {k: w for k, w in (x.get("doublette") or {}).items() } != (want or {}):   # D10: no per-formation key any more
                bad.append(("voeux", x["cod_aff_form"]))
        f = M["DB"].for_formation(c.con, cods[0])
        if f["groupe"] != M["DB"].for_group(c.con, M["DB"].type_of(c.con, cods[0])):
            bad.append(("formation", cods[0]))
    orphan = c.con.execute("""SELECT cod_aff_form FROM core.formation_year WHERE cod_aff_form NOT IN (SELECT cod_aff_form FROM core.taxonomy_link)
                              ORDER BY 1 LIMIT 1""").fetchone()
    if orphan and M["DB"].for_formation(c.con, orphan[0])["status"] != "sans_groupe":
        bad.append(("orphan has a group", orphan[0]))
    curves = "values: at(mine.trend, \"taux\")" in c.js and "values: at(g.tous.trend, \"taux\")" in c.js and "const dk = profileDkey(bp0), g = d.status === \"ok\" ? d.groupe : null" in c.js and "g ? pickDoublette(g, dk) : null" in c.js
    return not bad and curves, f"{len(keys)} doublettes × {min(10, len(c.sample_types))} groups; curves read the same rows {curves}; problems {bad[:3]}"


@check("D7 wording: national, per group, 'pas des chances', never a probability; vouvoiement")
def d7(c: Ctx):
    blk = c.js[c.js.index("// ---- Sprint \"Doublettes\""):c.js.index("// ---- lot 2 (Claude design guidelines)")]
    s1 = c.js[c.js.index("function stage1Matrix("):c.js.index("function stage1SeriesMatrix(")]
    text = re.sub(r"(?m)^\s*//.*$", "", blk + s1)
    words = all(w in blk for w in ("Chiffre national du groupe, pas propre à cet établissement", "pas des chances d'admission.\";",
                                   "estimation")) and "Pas des chances d'admission" in s1
    chance = CHANCE.search(text)
    tu = FORMAL.search(re.sub(r"\$\{[^}]*\}", "", text))
    doc = "pas des chances" in (DB.__doc__ or "").lower() or "never a chance" in (DB.__doc__ or "").lower()
    return words and not chance and not tu and doc, f"caveats {words}; probability wording {chance and chance.group(0)}; tutoiement {tu and tu.group(0)}"


def _span() -> str:
    from suptracker import config as _CFG
    return _CFG.years_span()


def node_card(js: str):
    node = shutil.which("node")
    if not node:
        return None
    blk = js[js.index("// ---- Sprint \"Doublettes\""):js.index("// ---- lot 2 (Claude design guidelines)")]
    blk += js[js.index("function stage1Matrix("):js.index("function stage1SeriesMatrix(")]
    helpers = "\n".join(ln for ln in js.splitlines() if ln.startswith(("const esc = ", "const ACAD_LABEL = ", "const acadLabel = ", "const acadDe = ", "const fmt = ", "const pc1 = ", "const isNum = ", "const S1_PLUSIEURS = ")))
    g0 = re.search(r"const GATES = \{.*?\n\};", js, re.S)
    helpers += "\n" + (g0.group(0) if g0 else "")
    # audit 3 (PR 22): the ministry's group names are displayed through typeName
    tw = re.search(r"^const TYPE_WORDS = \{.*?\};$", js, re.S | re.M)
    helpers += "\n" + (tw.group(0) if tw else "") + "\n" + "\n".join(ln for ln in js.splitlines() if ln.startswith("const typeName = "))
    hostile = '<img src=x onerror=alert(1)>'
    g = {"label": hostile, "seuil": 20, "tous": {"candidats": 100, "taux": 50, "trend": []},
         "autres": {"candidats": 19, "taux": 10, "n_doublettes": 3, "trend": []},
         "doublettes": [{"key": "A+B", "label": hostile, "rare": False, "candidats": 81, "taux": 60, "trend": []},
                        {"key": "ART+EPPCS", "label": "Arts + EPPCS", "rare": True, "candidats": 2, "taux": 0, "trend": []}]}
    ser = {s: {"label": s, "candidats": 10, "taux": 40, "fragile": True, "trend": [{"session": 2025, "candidats": 10, "taux": 40}]} for s in ("bg", "bt", "bp")}
    from suptracker import config as _CFG   # PR T3: the page reads the campaigns' span from META.years (/api/meta)
    prog = helpers + f"\nvar META = {{ years: {list(_CFG.YEARS)} }};" + """
let PROFILE = null; const store = { get: (k, d) => (k === "profile" ? PROFILE : d) };
const tip = () => ""; const narrow = () => false; const legend = () => ""; const lineChart = () => "";
""" + jstext.q4_defs(js, True) + reo_defs(js) + blk + """
const [d, prof] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = {}; PROFILE = prof; out.rare = doubletteCard(d); PROFILE = null; out.none = doubletteCard(d);
out.nogroup = doubletteCard({ ...d, status: "sans_groupe", groupe: null });
// Codex (PR #37): a group with a counting break names its retained and left-out campaigns next to the pooled figures
out.brk = doubletteCard({ ...d, groupe: { ...d.groupe, campagnes_ecartees: [2024, 2023],
  tous: { ...d.groupe.tous, trend: [{ session: 2022, taux: 50 }, { session: 2025, taux: 50 }] } } });
const DEF = new Set(["predilection", "accessible"]);
out.stage1 = stage1Matrix({ filieres: [
  { type_key: "a", label: "Licence A", gate: "insuffisant", candidates: 3, years: 4, offer_rate: null, offer_rate_all: 0.5, share: 0, lift: 0,
    destination_share: 0, n_formations: 2, rare: true, autres: { taux: 44.7, candidats: 85, n_doublettes: 16 } }] }, DEF, false);
// Codex (PR #37): few candidates but NOT rare (between 20 and 99): shown, own rate, never called rare
out.few = stage1Matrix({ filieres: [
  { type_key: "b", label: "Licence B", gate: "insuffisant", candidates: 98, years: 4, offer_rate: 0.613, offer_rate_all: 0.5, share: 0.01, lift: 1,
    destination_share: 0.01, n_formations: 2, rare: false, autres: null }] }, DEF, false);
// a common doublette whose filières are all filtered out by the student: the filter is honoured
out.filtered = stage1Matrix({ filieres: [
  { type_key: "c", label: "Licence C", gate: "accessible", candidates: 900, years: 4, offer_rate: 0.7, offer_rate_all: 0.5, share: 0.1, lift: 1,
    destination_share: 0.2, n_formations: 2, rare: false, autres: null },
  { type_key: "d", label: "Licence D", gate: "insuffisant", candidates: 40, years: 4, offer_rate: 0.7, offer_rate_all: 0.5, share: 0.1, lift: 1,
    destination_share: 0.01, n_formations: 2, rare: false, autres: null }] }, new Set(), false);
process.stdout.write(JSON.stringify(out));"""
    r = _node_run(node, prog, input=json.dumps([{"series": ser, "groupe": g, "status": "ok"},
                                                            {"serie": "bg", "spe1": "ART", "spe2": "EPPCS"}]), capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout) if r.returncode == 0 else {"error": r.stderr[:900]}


@check("D8 page on hostile data: escaped, every stacked figure labelled, a rare doublette shows the bucket as an estimation")
def d8(c: Ctx):
    o = node_card(c.js)
    if o is None:
        return True, "node not installed"
    if "error" in o:
        return False, o["error"]
    raw = any("<img" in v for v in o.values())
    rare = "Vos spécialités : Arts + EPPCS" in o["rare"] and "« Autres paires de spécialités »" in o["rare"] and "estimation" in o["rare"]
    invite = "Indiquez vos spécialités" in o["none"]
    nogroup = "Pas de donnée par paire de spécialités" in o["nogroup"] and "Vos spécialités" not in o["nogroup"]
    unlabelled = [len(re.findall(r'<td class="num"(?![^>]*data-label)', v)) for v in o.values()]
    pills = all(o[k].count('class="voie-pill"') == 3 for k in ("rare", "none", "nogroup", "brk"))
    s1 = o.get("stage1", "")
    rare_s1 = "Votre paire de spécialités est rare" in s1 and "44,7 %" in s1 and "« Autres paires de spécialités » :" in s1 and "estim-tag" in s1 and "Licence A" in s1
    few = o.get("few", "")
    few_ok = ("Licence B" in few and "61,3 %" in few and "Votre paire de spécialités est rare" not in few and "Peu de candidats" in few
              and "« Autres paires de spécialités » :" not in few)
    filt = o.get("filtered", "")
    filt_ok = "Licence C" not in filt and "Licence D" not in filt and "Peu de candidats" not in filt and "est rare" not in filt
    brk = o.get("brk", "")
    brk_ok = ("campagnes 2022, 2025 cumulées" in brk and "2023 et 2024 écartées" in brk and "rupture de comptage" in brk
              and f"{_span()} cumulées" not in brk and f"campagnes {_span()} cumulées" in o["rare"] and "écartée" not in o["rare"])
    gm = re.search(r"^const GATE_MIN = (\d+);", c.js, re.M)
    gate_min = bool(gm) and int(gm.group(1)) == M["J"].GATE_RULES["min_candidates"]
    ok = not raw and rare and invite and nogroup and not any(unlabelled) and pills and rare_s1 and few_ok and filt_ok and gate_min and brk_ok
    return ok, (f"raw tag {raw}; rare shows the bucket {rare}; invites a profile {invite}; no group {nogroup}; unlabelled cells {unlabelled}; "
                f"route pills {pills}; a rare doublette's filières shown with the bucket in Mon parcours {rare_s1}; "
                f"20-99 candidates shown with their own rate, not called rare {few_ok}; a student's filter honoured {filt_ok}; "
                f"page gate threshold = server {gate_min}; left-out campaigns named next to the pooled figures {brk_ok}")




@check("D10 no per-formation estimate from the national ratio (owner, 2026-12-13): gone from the page and the server; the fallback is the bac général figure, named")
def d10(c: Ctx):
    """Until 2026-12-13 the site printed « this formation's bac général access x the pair's NATIONAL ratio ». Measured on 2025's
    published pair lines it was no nearer than the bac général access alone and moved the figure by up to 20 points: removed.
    This check keeps it removed, and re-derives what takes its place (the route's estimated access of the latest campaign)."""
    bad = []
    DB = M["DB"]
    if hasattr(DB, "estimate") or hasattr(DB, "_ratio"):
        bad.append("doublettes.py still estimates a formation from the national ratio")
    for gone in ("estimateDoublette", "doublette.formation", "écart national de vos deux spécialités", "groupe national ${pct1(v.doublette.taux)}",
                 "ce chiffre suppose que l'écart national vaut aussi ici"):
        if gone in c.js:
            bad.append(f"page still carries «{gone}»")
    # what replaces it: voeux.figures' `route` = doublettes.series of the latest campaign, re-read here; no `formation` key
    from suptracker import voeux as VX
    latest = c.con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    cods = [x for (x,) in c.con.execute("""SELECT t.cod_aff_form FROM core.taxonomy_link t WHERE t.session = (SELECT max(session) FROM core.formation_year)
                                            ORDER BY hash(t.cod_aff_form) LIMIT ?""", [12 if c.real else 5]).fetchall()]
    keys = [k for (k,) in c.con.execute("SELECT doublette_key FROM core.spe_doublette GROUP BY 1 ORDER BY 1").fetchall()][:2]
    n = 0
    for k in keys:
        types = {cod: DB.type_of(c.con, cod) for cod in cods}
        figs = VX.figures(c.con, cods, types, serie="bg", dkey=k)
        for cod in cods:
            v = figs[cod]
            if "formation" in (v.get("doublette") or {}):
                bad.append((cod, k, "a per-formation estimate is served"))
            t = next((x for x in DB.series(c.con, cod)["bg"]["trend"] if x["session"] == latest), {})
            if v.get("route") != {"acces": t.get("acces"), "candidats": t.get("candidats"), "taux": t.get("taux")}:
                bad.append((cod, k, "route", v.get("route")))
            n += 1
    # the page's fallback (audit 8 third pass, D1): the rate the zone reads, last of all the formation's official rate, named as
    # such, never « Vos deux spécialités » nor an estimate dressed as the pair's figure
    parts = _top(c.js, "dblParts")
    # January 2027: said by both all-candidates sentences, the newest campaign's (`none`) and the undated official one
    words = parts.count("pas de chiffre publié pour vos deux spécialités ni pour le bac général") == 2 and 'source: "officiel"' in parts \
        and 'd.source === "officiel" ? d.tete || "Taux d\'accès officiel"' in c.js \
        and '["fiche", "rapport_bac"].includes(d.source) ? "Votre bac général" : d.titre || k' in c.js \
        and "const est = sEst;" in c.js and "v.semblable" not in parts and "v.route" not in parts
    order = [parts.find(x) for x in ('if (pick === "ligne")', 'if (pick === "fiche")', 'if (pick === "rapport_bac")', 'kind: "officiel"')]
    if -1 in order or order != sorted(order):
        bad.append(("the official rate must come last, after the pair line, the fiche and the report's total", order))
    ok = not bad and words
    return ok, f"{n} formation × pair cases; {bad[:3]}; fallback named and labelled {words}"


@check("D12 no rate above 100 %: close, 100 %; beyond a tenth, no point; the campaign marked, and the page's sentence names the bac and the years")
def d12(c: Ctx):
    bad = []
    # (session, then candidates, proposals, estimated access for bg, bt, bp): a tenth above, just over, equal, none, no candidate
    rows = [(2022, 10, 10, 50.0, 8, 3, 40.0, 0, 0, None), (2023, 10, 11, 50.0, 4, 14, 90.0, 0, 2, None),
            (2024, 10, 5, 50.0, 4, 5, 90.0, 5, 9, 12.0), (2025, 10, None, None, 4, 4, 80.0, 19, 21, 70.0)]
    v = M["DB"]._voies(rows)
    got = {s: [(t["taux"], bool(t.get("cale")) - bool(t.get("trop")), t["acces"]) for t in v[s]["trend"]] for s in v}
    want = {"bg": [(100.0, 0, 50.0), (100.0, 1, 50.0), (50.0, 0, 50.0), (0.0, 0, None)],
            "bt": [(37.5, 0, 40.0), (None, -1, None), (None, -1, None), (100.0, 0, 80.0)],
            "bp": [(None, 0, None), (None, -1, None), (None, -1, None), (None, -1, None)]}
    if got != want or [t["candidats"] for t in v["bt"]["trend"]] != [8, 4, 4, 4]:
        bad.append(("server", got))
    # the estimate: official 40 %, 100 proposals for 200 candidates; the bac 11 for 10 (as 100 %), 5 for 10, nothing published; then 210 proposals for 200 candidates
    est = duckdb.connect().execute(f"""SELECT {M["DB"]._acces_sql("bp")} FROM (VALUES (40.0, 100, 200, 0, 11, 10, 0), (40.0, 100, 200, 0, 5, 10, 0),
        (40.0, 100, 200, 0, NULL, 10, 0), (40.0, 210, 200, 0, 5, 10, 0)) fy(taux_acces_ens, prop_tot, nb_voe_pp, nb_voe_pc, prop_tot_bp, nb_voe_pp_bp, nb_voe_pc_bp)""").fetchall()
    if [x if x is None else round(x, 6) for (x,) in est] != [80.0, 40.0, None, 20.0]:
        bad.append(("estimate", est))
    from redteam_audit8g import node
    r = node(c.js, ("esc", "VOIES", "voiesTrop"), "IN.map(([s, y]) => voiesTrop(s, y))",
             [[v, [2022, 2023, 2024, 2025]], [{**v, "bg": v["bp"]}, [2024]], [{s: {"trend": []} for s in v}, [2024]], [{s: {} for s in v}, [2024]],
              [{**v, "bt": {"trend": []}}, [2024]]])
    txt = [re.sub(r"<[^>]+>", "", x) for x in r]
    cale = " : le ministère publie un peu plus de propositions que de candidats. Nous affichons donc 100 %."
    fin = " : le ministère publie plus de propositions que de candidats. Ces chiffres se contredisent : nous n'affichons donc pas "
    if txt != [f"Bac général, 2023{cale}Bac techno, 2023 et 2024 ; Bac pro, 2023, 2024 et 2025{fin}ces taux.",
               f"Bac général, 2024 ; Bac techno, 2024 ; Bac pro, 2024{fin}ces taux.", "", "", f"Bac pro, 2024{fin}ce taux."]:
        bad.append(("page", txt))
    if max(len(re.findall(r"[^\s;:]+", s)) for s in re.split(r"(?<=[.])\s", txt[0].replace("2023 ;", "2023 et 2024 ;").replace("Bac techno", ". Bac techno"))) > 30:
        bad.append("a sentence over 30 words")
    if "${lineChart(years, series)}${voiesTrop(d.series, years)}" not in c.js:
        bad.append("not under the chart")
    if "${voies}</table></div>${last ? voiesTrop(d.series, [last.session]) : \"\"}" not in c.js:
        bad.append("a dash without its reason under the table of a formation that ended with such a campaign")
    if "[vp.serie]: { trend: route.filter((t, i) => t && t.trop && !own[i]) } }, years);" not in c.js or "${trop}${absent.length" not in c.js:
        bad.append("« Votre bac, année par année » does not say why a year has no point")
    n = k = 0
    if c.real:                      # every code of every campaign, ended formations included: marks, rates and estimates by SQL alone
        voie = lambda v: f"""SELECT l.lineage_id, fy.session, '{v}', fy.nb_voe_pp_{v} + coalesce(fy.nb_voe_pc_{v}, 0), fy.prop_tot_{v}, fy.taux_acces_ens,
            fy.prop_tot, fy.nb_voe_pp + coalesce(fy.nb_voe_pc, 0) FROM core.formation_year fy JOIN core.lineage l USING (session, cod_aff_form)"""  # noqa: E731
        ref = {}
        for lid, y, v, cand, prop, off, pt, ct in c.con.execute(" UNION ALL ".join(voie(v) for v in ("bg", "bt", "bp"))).fetchall():
            marque = None if cand is None or prop is None or prop <= cand else "cale" if cand and round(prop / cand, 9) <= 1.1 else "trop"
            est = None
            if marque != "trop" and off is not None and cand and prop is not None and pt and ct:
                est = 100.0 if off >= 100 else min(100.0, off * min(1.0, prop / cand) / min(1.0, pt / ct))
            ref.setdefault((lid, v), []).append((y, marque, est))
        lin = dict(c.con.execute("SELECT cod_aff_form, arg_max(lineage_id, session) FROM core.lineage GROUP BY 1").fetchall())
        cods = sorted(lin)
        for i in range(0, len(cods), 1500):
            for cod, s in M["DB"].series_many(c.con, cods[i:i + 1500]).items():
                for v, b in s.items():
                    got = sorted((t["session"], "cale" if t.get("cale") else "trop" if t.get("trop") else None, -1 if t["acces"] is None else t["acces"]) for t in b["trend"])
                    exp = sorted((y, m, -1 if e is None else e) for y, m, e in ref.get((lin[cod], v), []))
                    if [g[:2] for g in got] != [e[:2] for e in exp] or any(abs(g[2] - e[2]) > 0.051 for g, e in zip(got, exp)):
                        bad.append((cod, v, got, exp))
                    if any((t["taux"] or 0) > 100 or (t.get("cale") and t["taux"] != 100) or (t.get("trop") and t["taux"] is not None) for t in b["trend"]):
                        bad.append((cod, v, "a rate above 100 %"))
                    n, k = n + sum(g[1] == "trop" for g in got), k + sum(g[1] == "cale" for g in got)
        bad += [] if n and k else ["nothing marked on the real warehouse"]
    return not bad, f"crafted counts and sentence; {k} real campaigns at 100 %, {n} without a rate; problems {bad[:2]}"


def _top(js: str, name: str) -> str:
    m = re.search(r"^function " + re.escape(name) + r"\(.*?\n\}\n", js, re.S | re.M)
    return m.group(0) if m else ""


# ------------------------------------------------------------------ mutation test
DBL_PY = ROOT / "suptracker" / "doublettes.py"
JOURNEY_PY = ROOT / "suptracker" / "journey.py"
PY_MUTANTS = [
    ("threshold lowered", "THRESHOLD = 20 ", "THRESHOLD = 5 "),
    ("bucket used for a doublette with enough candidates", '    if mine and not mine["rare"]:\n', "    if False:\n"),
    ("bucket mixes every doublette", "autres = _pack([r for d, rs in per.items() if rare[d] for r in rs])", "autres = _pack([r for d, rs in per.items() for r in rs])"),
    ("bucket not flagged", '"n_doublettes": a["n_doublettes"], "trend": a["trend"], "estimation": True}', '"n_doublettes": a["n_doublettes"], "trend": a["trend"]}'),
    ("route rate over vœux", 'cols = ", ".join(f"{J.series_candidates_sql(s)} AS c_{s}', 'cols = ", ".join(f"fy.voe_tot AS c_{s}'),
    ("fragile threshold dropped", '"fragile": (last["candidats"] or 0) < THRESHOLD', '"fragile": False'),
    ("break rule disabled", "BREAK_CAND, BREAK_PROP, BREAK_MIN_PROP = 2.0, 1.5, 2000", "BREAK_CAND, BREAK_PROP, BREAK_MIN_PROP = 99.0, 1.5, 2000"),
    ("a rate of 350 % drawn", "    if cand is None or prop is None or prop <= cand:\n", "    if True:\n"),
    ("a rate of 100 % marked", "prop is None or prop <= cand", "prop is None or prop < cand"),
    ("350 % read as 100 %", "PROCHE = 11 ", "PROCHE = 99 "),
    ("55 proposals for 53 candidates hidden", "PROCHE = 11 ", "PROCHE = 10 "),
    ("proposals without any candidate unmarked", "if cand is None or prop is None", "if not cand or prop is None"),
    ("the estimate divided by 105 %", "CASE WHEN {tous} > 1 THEN 1.0 ELSE {tous} END", "{tous}"),
    ("the estimate scaled by 104 %", "CASE WHEN {part} > 100 THEN 100.0 ELSE {part} END", "{part}"),
    ("a tenth above, exactly, hidden", "10 * prop <= PROCHE", "10 * prop < PROCHE"),
    ("the campaign without a rate not marked", "**({m: True} if m else {})", "**{}"),
    ("the estimate of 100 % kept from the same counts", "is None or m == \"trop\" else round", "is None else round"),
    ("rate on acceptations", 'return {"candidats": cand, "propositions": prop, "acceptations": acc, "taux": rate(prop, cand),',
     'return {"candidats": cand, "propositions": prop, "acceptations": acc, "taux": rate(acc, cand),'),
]
# only meaningful when the warehouse has codes in several lineages (the real one has 812; the synthetic fixture none)
LINEAGE_MUTANTS = [
    ("route figures from the code's latest lineage", "        AND (? IS NULL OR session = ?) QUALIFY", "        AND (? IS NULL OR coalesce(session = ?, true) IS NOT NULL) QUALIFY"),
    ("page block ignores the session", '    return {"series": series(con, cod, session), "groupe": g,', '    return {"series": series(con, cod), "groupe": g,'),
]
JOURNEY_MUTANTS = [
    ("stage 1 keeps the break campaigns", "         OR (type_key, session) NOT IN (SELECT (type_key, session) FROM mart.spe_break)", "         OR TRUE"),
    ("destination share over every campaign", "p.a_d / nullif(p.den_d, 0) AS destination_share", "p.a_d / nullif(p.nat_a_d, 0) AS destination_share"),
    ("index over every campaign", "nullif(p.den_d / nullif(p.den_all, 0), 0) AS lift", "nullif(p.nat_a_d / nullif(p.nat_a_all, 0), 0) AS lift"),
]
JS_MUTANTS = [
    ("the national-ratio estimate is back in the evolution chart", "    const est = sEst;", "    const est = sEst || (g ? estimateDoublette(d.series, g, dk) : null);"),
    ("the official fallback called « Votre bac général » on the search card", 'd.source === "officiel" ? d.tete || "Taux d\'accès officiel"', 'd.source === "nope" ? "Taux d\'accès officiel"'),
    ("the official fallback without its words", "tous candidats : pas de chiffre publié pour vos deux spécialités ni pour le bac général</div>' };\n}", "tous candidats</div>' };\n}"),
    ("the official rate before the fiche", 'if (pick === "fiche") return { v: ficheTxt(v.fiche), kind: "publie", source: "fiche"', 'if (pick === "fiche" && false) return { v: ficheTxt(v.fiche), kind: "publie", source: "fiche"'),
    ("page uses the bucket for a common doublette", "if (mine && !mine.rare) return", "if (mine && false) return"),
    ("route coloured like a zone", 'bg: { label: "Bac général", color: "var(--voie-bg)" }', 'bg: { label: "Bac général", color: "var(--zone-cible)" }'),
    ("national caveat dropped", "Chiffre national du groupe, pas propre à cet établissement. ", ""),
    ("group label unescaped", "« <strong>${esc(g.label)}</strong> »", "« <strong>${g.label}</strong> »"),
    ("doublette label unescaped", "top.map((x) => row(esc(x.label), x,", "top.map((x) => row(x.label, x,"),
    ("figure without its label", '<td class="num" data-label="${acc ? "Candidats, toutes phases" : "Candidats"}">${fmt(v.candidats)}', '<td class="num">${fmt(v.candidats)}'),
    ("stage 1 hides the rare doublette's filières", "const fewOnly = s1.filieres.length > 0", "const fewOnly = false && s1.filieres.length > 0"),
    ("rare note read from the gate, not the rare flags", "const allRare = fewOnly && s1.filieres.every((f) => f.rare);", "const allRare = fewOnly;"),
    ("fallback overrides the student's filters", 's1.filieres.every((f) => f.gate === "insuffisant") && !show.has("insuffisant")',
     '!s1.filieres.some((f) => show.has(f.gate)) && s1.filieres.some((f) => f.gate === "insuffisant")'),
    ("left-out campaigns not disclosed", "const out = (g.campagnes_ecartees || []).slice().sort();", "const out = [];"),
    ("pooled span hard-coded", "« <strong>${esc(g.label)}</strong> » · ${dblCampagnes(g)}</p>", "« <strong>${esc(g.label)}</strong> » · campagnes 2022–2025 cumulées</p>"),
    ("the hidden rates not explained", "${voiesTrop(d.series, years)}", ""),
    ("the dash of an ended formation not explained", "${last ? voiesTrop(d.series, [last.session]) : \"\"}", ""),
    ("the year without an estimate not explained", "${trop}${absent.length", "${absent.length"),
    ("the years without a rate not named", "t[k] && t.session === y", "t[k]"),
    ("page gate threshold drifts", "const GATE_MIN = 100;", "const GATE_MIN = 50;"),
]
CSS_MUTANTS = [
    ("route colour equal to a zone", "--voie-bt: #8a6d00;", "--voie-bt: #b9460f;"),
]


def mutated(modname: str, path: Path, old: str, new: str):
    src = path.read_text()
    if old not in src:
        return None
    m = types.ModuleType(modname)
    m.__package__, m.__file__ = "suptracker", str(path)
    sys.modules[modname] = m
    exec(compile(src.replace(old, new, 1), str(path), "exec"), m.__dict__)
    return m


@check("D9 mutation test: threshold, bucket, units, breaks, colours, escaping, labels and wording bugs are each caught")
def d9(c: Ctx):
    fns = [d1, d2, d3, d4, d5, d6, d7, d8, d10, d11, d12]
    missed = []

    def caught():
        for fn in fns:
            try:
                if not fn(c)[0]:
                    return True
            except Exception:  # noqa: BLE001  (a crash is not a catch)
                pass
        return False
    has_break = c.con.execute("SELECT count(*) FROM mart.spe_break").fetchone()[0] > 0
    has_multi = c.con.execute("""SELECT count(*) FROM (SELECT cod_aff_form FROM core.lineage GROUP BY 1
                                                     HAVING count(DISTINCT lineage_id) > 1)""").fetchone()[0] > 0
    for group, path, slot in ((PY_MUTANTS + (LINEAGE_MUTANTS if has_multi else []), DBL_PY, "DB"),
                              (JOURNEY_MUTANTS if has_break else [], JOURNEY_PY, "J")):
        for name, old, new in group:
            m = mutated(f"suptracker._mut_{slot}", path, old, new)
            if m is None:
                missed.append(f"{name} (anchor gone)")
                continue
            saved = M[slot]
            M[slot] = m
            if slot == "J":                      # the journey copy must call the same doublettes module
                m.DB = DB
            try:
                if not caught():
                    missed.append(name)
            finally:
                M[slot] = saved
                sys.modules.pop(f"suptracker._mut_{slot}", None)
    for group, attr in ((JS_MUTANTS, "js"), (CSS_MUTANTS, "css")):
        for name, old, new in group:
            src = getattr(c, attr)
            if old not in src:
                missed.append(f"{name} (anchor gone)")
                continue
            setattr(c, attr, src.replace(old, new, 1))
            try:
                if not caught():
                    missed.append(name)
            finally:
                setattr(c, attr, src)
    n = len(PY_MUTANTS) + (len(LINEAGE_MUTANTS) if has_multi else 0) + (len(JOURNEY_MUTANTS) if has_break else 0) + len(JS_MUTANTS) + len(CSS_MUTANTS)
    return not missed, f"{n - len(missed)}/{n} mutants caught by a failing check" + (f"; missed {missed}" if missed else "")


def run(db: Path, real: bool = False) -> list[dict]:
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
        print("       " + str(r["detail"]))
    n = sum(r["ok"] for r in res)
    print(f"\n{n}/{len(res)} checks passed")
    return 0 if n == len(res) else 1


if __name__ == "__main__":
    sys.exit(main())
