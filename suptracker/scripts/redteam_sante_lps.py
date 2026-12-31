"""Red team: a page never sends a student to a PASS or an L.AS that Parcoursup no longer lists (owner, 2026-12-27: « oui, prépare les
trois corrections »; the sentence is the owner's of 2026-12-22).

  SP1 the rule (lps.sante_remplacee) on crafted warehouses, the expected answer worked out from the sets: true only when the
      newest map leads, holds a Licence Portail Santé and none of the latest campaign's PASS and L.AS
  SP2 « Où je me situe »: both tables (bac général, bac techno / pro) drawn by the page's own code: the two rows carry the sentence, one
      link and no button; every other row keeps its button; without the rule, nothing changes; the figures of the rows are untouched
  SP3 where the sentence stands: the card of a filière chosen earlier, a list (once, whatever the number of PASS), the sheet to
      print (no link), the shared list, the list of an adult, the page of a retired formation
  SP4 --real: the routes carry the mark, on every PASS and L.AS and on nothing else
  SP5 --real: no button of « Où je me situe » opens an empty list, for the 78 pairs and the two other bacs
  SP6 wording: the owner's words, one constant, the server's twin, sentences of at most 30 words, never a chance
  SP7 mutation test
  SP8 docs

    python scripts/redteam_sante_lps.py [--real]
"""
from __future__ import annotations

import argparse
import re
import sys
import types
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import memoire  # noqa: E402
import nodefile  # noqa: E402,F401
from redteam_audit8g import node  # noqa: E402
from redteam_liste import top  # noqa: E402

DB = ROOT / "data" / "suptracker.duckdb"
PHRASE = "À la rentrée 2027, la Licence Portail Santé (LPS) remplace le PASS et les L.AS."      # the owner's, typed here on purpose
TYPES = ["pass", "licence l as"]
CHECKS: list = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, real=False, **src):
        self.real = real and DB.exists()
        self.js = src.get("js") or (ROOT / "suptracker/static/app.js").read_text(encoding="utf-8")
        self.cs = src.get("cs") or (ROOT / "suptracker/lps.py").read_text(encoding="utf-8")
        self.api = src.get("api") or apitext.API.read_text(encoding="utf-8")


# ------------------------------------------------------------------ SP1
def entrepot(sies, carte, session=2027, tables=True):
    """sies: [(code, fili, session)]; carte: [(code, name, apprenticeship)] of the newest map."""
    con = duckdb.connect()
    con.execute("CREATE SCHEMA core; CREATE SCHEMA meta; CREATE TABLE core.formation_year (session INT, cod_aff_form VARCHAR, fili VARCHAR)")
    if sies:
        con.executemany("INSERT INTO core.formation_year VALUES (?, ?, ?)", [(s, c, f) for c, f, s in sies])
    if tables:
        con.execute("CREATE TABLE core.carto_nouvelle (cod_aff_form VARCHAR, nom_long VARCHAR, apprentissage BOOLEAN, carto_session INT)")
        con.executemany("INSERT INTO core.carto_nouvelle VALUES (?, ?, ?, ?)", [(*x, session) for x in carte])
        con.execute(f"CREATE TABLE meta.carto_suivi AS SELECT {session} a, {session - 1} b, 10 c, 8 d, 10 e, 5 f")
    return con


SIES = [("1", "PASS", 2025), ("2", "Licence_Las", 2025), ("3", "Licence", 2025), ("9", "PASS", 2024)]
LPS = ("7", "Licence Portail Santé - Droit", False)
CAS = [("all gone, an LPS", SIES, [("3", "Licence - Droit", False), LPS], True, True),
       ("one PASS stays", SIES, [("1", "Licence - PASS", False), LPS], True, False),
       ("one L.AS stays", SIES, [("2", "Licence - Droit", False), LPS], True, False),
       ("an old PASS only", SIES, [("9", "Licence - PASS", False), LPS], True, True),          # not of the latest campaign
       ("no LPS", SIES, [("3", "Licence - Droit", False)], True, False),
       ("an LPS in apprenticeship only", SIES, [("7", "Licence Portail Santé - Droit", True)], True, False),
       ("no PASS nor L.AS published", [("3", "Licence", 2025)], [LPS], True, False),
       ("no map", SIES, [LPS], False, False)]


@check("SP1 the rule: only once the newest map holds an LPS and none of the latest PASS and L.AS")
def sp1(c):
    m = types.ModuleType("suptracker.cs_lps")
    m.__package__ = "suptracker"
    exec(compile(c.cs, "lps.py", "exec"), m.__dict__)  # noqa: S102
    bad = []
    for nom, sies, carte, tables, want in CAS:
        m.CS._KEPT.clear()
        con = entrepot(sies, carte, tables=tables)
        if m.sante_remplacee(con) is not want:
            bad.append(nom)
        con.close()
    if list(m.SANTE_TYPES) != TYPES or set(m.SANTE_FILI) != {"PASS", "Licence_Las"}:
        bad.append("names")
    return not bad, f"{len(CAS)} warehouses; wrong {bad}"


# ------------------------------------------------------------------ SP2
STUB = """
const GATES = {predilection:{label:'P',color:'a'},accessible:{label:'A',color:'b'},atypique:{label:'T',color:'c'},insuffisant:{label:'I',color:'d'}};
const DBL_SEUIL = 20, GATE_MIN = 100, SERIE_SHORT = {bt:'bacs technos', bp:'bacs pros'}, S1_PLUSIEURS = '';
const pct1 = (x) => x + ' %', pc1 = (x) => (x == null ? '—' : 100 * x + ' %'), rateBar = () => '', estimTag = (x) => x, typeName = (x) => x, isNum = (x) => typeof x === 'number';
const yearsSpan = () => '2022-2025', gateLabel = (k) => k, tip = () => '', narrow = () => false;
"""


def lignes(html: str) -> list[str]:
    return re.findall(r"<tr><td>.*?</tr>", html, re.S)


@check("SP2 « Où je me situe »: the two rows carry the sentence and one link, no button; the others and the figures unchanged")
def sp2(c):
    # « passerelle » and « licence » begin like the two names: a key is compared whole
    fil = [{"type_key": k, "label": lab, "gate": g, "n_formations": n, "candidates": 500, "years": 4, "offer_rate": 0.5, "offer_rate_all": 0.4,
            "destination_share": 0.1, "share": 0.2, "lift": 1.5, "accepted": 90, "access_median": 60}
           for k, lab, g, n in (("pass", "PASS", "predilection", 287), ("licence l as", "Licence L.AS", "accessible", 513),
                                ("licence", "Licence <b>", "accessible", 40), ("passerelle", "Passerelle", "accessible", 3),
                                ("cpge", "CPGE", "accessible", 0))]
    data = {"on": {"serie": "bt", "filieres": fil, "lps": TYPES}, "off": {"serie": "bt", "filieres": fil, "lps": []},
            "vieux": {"serie": "bt", "filieres": fil}}
    corps = "\n".join(top(c.js, n) for n in ("esc", "fmt", "LPS_PHRASE", "lpsPhrase", "PAS_GARDE", "pasDeListe", "pasCompte", "pasBouton", "stage1Matrix", "stage1SeriesMatrix"))
    out = node(c.js, (), f"(() => {{ {STUB}\n{corps}\nconst S = new Set(['predilection', 'accessible']); return Object.fromEntries(Object.entries(IN).map(([k, s]) => "
                       "[k, [stage1Matrix(s, S, true), stage1SeriesMatrix(s, S, true)]])); })()", data)
    bad = []
    for i, table in enumerate(("bac général", "bac techno")):
        on, off, vieux = (lignes(out[k][i]) for k in ("on", "off", "vieux"))
        if len(on) != 5 or off != vieux:
            bad.append((table, "rows", len(on)))
            continue
        for f, a, b in zip(fil, on, off):
            sante = f["type_key"] in TYPES
            if (PHRASE in a) is not sante or a.count('href="#/lps"') != int(sante) or ("<button" in a) is not (not sante and f["n_formations"] > 0):
                bad.append((table, f["type_key"]))
            if a.split('<td class="acts">')[0] != b.split('<td class="acts">')[0] or (not sante and a != b):
                bad.append((table, f["type_key"], "figures"))
            if PHRASE in b or ("<button" in b) is not (f["n_formations"] > 0):
                bad.append((table, f["type_key"], "said without the rule"))
        if "Licence <b>" in "".join(on):
            bad.append((table, "not escaped"))
    return not bad, f"2 tables, 5 rows, with and without the rule; wrong {bad[:4]}"


# ------------------------------------------------------------------ SP3
def fonction(js: str, nom: str) -> str:
    i = js.index(nom)
    return js[i:js.index("\n}\n", i)]


@check("SP3 where it stands: the card of an earlier choice, each list once, no link on paper, the retired page")
def sp3(c):
    bad, v = [], [{"lps": True}, {"lps": True}, {}, None]
    r = node(c.js, ("LPS_PHRASE", "lpsPhrase", "lpsListe"), "[lpsListe(IN), lpsListe(IN, false), lpsListe([{}, {lps: false}]), lpsListe(null)]", v)
    if r[0].count(PHRASE) != 1 or r[0].count("#/lps") != 1 or r[1] != PHRASE or r[2] or r[3]:
        bad.append("lpsListe")
    want = {"async function viewParcours()": ["const lps = !!(s1 && drill && (s1.lps || []).includes(drill.type));", "s1 && s2raw && !lps ? stage2Local",
                                              ': lps ? `<div class="card" id="stage3"><h2>3 · Positionnement : ${esc(typeName(drill.label))}</h2><p>${lpsPhrase()}</p></div>`'],
            "function vxMessages(": ['m.code === "hors_carte" && lpsListe(vx) ?'],
            "async function viewVoeuxReo(": ["lpsListe(d.voeux) ? `<p class=\"small\">${lpsListe(d.voeux)}</p>`"],
            "async function viewUnePage()": ["${lpsListe(d.voeux) ? `${lpsListe(d.voeux, false)} ` : \"\"}"],
            "async function viewListe(": ["lpsListe(d.voeux) ? `<p class=\"small\">${lpsListe(d.voeux)}</p>`"]}
    want["async function loadCompleter("] = ['if (!g.formations.length && g.lps) return `<h3>${title}</h3><p class="small">${lpsPhrase()}</p>${acces}`;',
                                             "esc(FILI_TXT[g.fili] || g.fili)", "${g.lps ? `<p class=\"small\">${LPS_PHRASE} Voici d'autres formations.</p>` : \"\"}${head}",
                                             '${d.filieres.every((g) => g.lps) ? "" : ` Ce n\'est pas un jugement']
    for f, textes in want.items():
        corps = fonction(c.js, f)
        bad += [(f, t[:40]) for t in textes if corps.count(t) != 1]
    if c.js.count('${d.carte.lps ? ` ${lpsPhrase()} ${SANTE_SUITE}` : ""}${apresHtml(d.carte.apres)}') != 1 or \
            c.js.count('d.carte.retiree ? (d.carte.lps ? PARTIE_TXT : RETIREE_TXT)(d.carte.session) :') != 1 or \
            c.js.count('const PARTIE_TXT = (session) => `Absente de la carte des formations Parcoursup ${session}.`;') != 1 or \
            c.js.count('const SANTE_SUITE = "Demandez à votre université comment entrer dans ces études.";') != 1:
        bad.append("retired page")
    return not bad, f"6 pages and the retired one; wrong {bad}"


# ------------------------------------------------------------------ SP4, SP5
@check("SP4 the routes: every PASS and L.AS marked, nothing else (real)")
def sp4(c):
    bad = [t for t in ('"lps": list(LPSP.SANTE_TYPES) if LPSP.sante_remplacee(_con().cursor()) else []', "return _sante(J.stage1_series(", "return _sante(res)",
                       "return _sante_completer(LISTE_GARDE.run(",
                       '**({"lps": True} if sante and v.get("fili") in LPSP.SANTE_FILI else {})',
                       '"lps": ici["retiree"] and rec.get("fili") in LPSP.SANTE_FILI and LPSP.sante_remplacee(') if c.api.count(t) != 1]
    if not c.real or bad:
        return not bad, f"wiring only; missing {bad}"
    from fastapi.testclient import TestClient
    from suptracker import api, lps as CS
    t, k = TestClient(api.app), duckdb.connect(str(DB), read_only=True)
    on = CS.sante_remplacee(k)
    codes = dict(k.execute("""SELECT fili, list(cod_aff_form ORDER BY cod_aff_form)[1:3] FROM core.formation_year
        WHERE session = (SELECT max(session) FROM core.formation_year) AND fili IN ('PASS', 'Licence_Las', 'Licence', 'BTS') GROUP BY 1""").fetchall())
    ids = [x for v in codes.values() for x in v]
    sante = {x for f in ("PASS", "Licence_Las") for x in codes.get(f, [])} if on else set()
    q = {"ids": ",".join(ids)}
    for url, p in (("/api/voeux", {**q, "serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "ab"}), ("/api/reorientation/voeux", q)):
        got = {v["cod_aff_form"] for v in t.get(url, params=p).json()["voeux"] if v.get("lps")}
        if got != sante:
            bad.append((url, sorted(got ^ sante)[:4]))
    for p in ({"spe1": "MATHS", "spe2": "PC"}, {"serie": "bt"}, {"serie": "bp"}):
        if t.get("/api/journey/stage1", params=p).json()["lps"] != (TYPES if on else []):
            bad.append(p)
    r = t.get("/api/voeux/completer", params={**q, "serie": "bg", "spe1": "MATHS", "spe2": "PC", "mention": "ab", "plus": True}).json()["filieres"]
    if {g["fili"] for g in r if g.get("lps")} != ({"PASS", "Licence_Las"} if on else set()) or len(r) < 5:
        bad.append(("completer", [(g["fili"], g.get("lps")) for g in r]))
    for x in ids[:8]:
        if bool(t.get(f"/api/formation/{x}").json()["carte"]["lps"]) != (x in sante):
            bad.append(x)
    return not bad, f"rule {'on' if on else 'off'}, {len(ids)} formations on 2 lists, 3 bacs; wrong {bad[:3]}"


@check("SP5 no button opens an empty list: every filière still linked to a formation of the map, except the two (real)")
def sp5(c):
    if not c.real:
        return True, "skipped (no --real)"
    k = duckdb.connect(str(DB), read_only=True)
    if not k.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = 'carto_nouvelle'").fetchone()[0]:
        return True, "no newest map"
    par = k.execute("""SELECT r.spe_type_key, count(*), count(*) FILTER (WHERE fy.cod_aff_form IN (SELECT cod_aff_form FROM core.carto_nouvelle)
            OR fy.apprentissage OR fy.lib_for_voe_ins ILIKE '%apprentissage%')
        FROM core.formation_year fy JOIN core.taxonomy_link USING (session, cod_aff_form) JOIN core.taxonomy_rule r USING (rule_id)
        WHERE fy.session = (SELECT max(session) FROM core.formation_year) AND r.spe_type_key IS NOT NULL GROUP BY 1""").fetchall()
    vides = sorted(t for t, _, reste in par if not reste)
    from suptracker import lps as CS
    return vides == (sorted(TYPES) if CS.sante_remplacee(k) else vides), f"{len(par)} filières, empty on the map: {vides}"


# ------------------------------------------------------------------ SP6
@check("SP6 wording: one constant, the server's twin, short sentences, no chance")
def sp6(c):
    from suptracker import search as S
    r = node(c.js, ("LPS_PHRASE", "lpsPhrase"), "[LPS_PHRASE, lpsPhrase()]")
    texte = re.sub(r"<[^>]+>", "", r[1])
    bad = [n for n, ok in {"the owner's sentence": r[0] == PHRASE == S.LPS_REMPLACE, "said": texte == f"{PHRASE} Voir les Licences Portail Santé.",
                           "one constant": c.js.count(f'LPS_PHRASE = "{PHRASE}"') == 1 and c.js.count(PHRASE) == 2      # and the help of the L.AS badge
                           , "length": all(len(s.split()) <= 30 for s in re.split(r"(?<=[.])\s", texte)),
                           "no chance": "chance" not in texte}.items() if not ok]
    return not bad, f"wrong {bad}"


# ------------------------------------------------------------------ SP7
MUTANTS = [
    ("js", "the reachable formations hidden by the sentence", "${lpsPhrase()}</p>${acces}`", "${lpsPhrase()}</p>`", "SP3"),
    ("js", "« Compléter ma liste » calls a PASS too selective again", "if (!g.formations.length && g.lps) return", "if (false) return", "SP3"),
    ("js", "an internal label shown", "esc(FILI_TXT[g.fili] || g.fili)", "esc(g.fili)", "SP3"),
    ("api", "« Compléter ma liste » no longer told", "return _sante_completer(LISTE_GARDE.run(TB", "return (LISTE_GARDE.run(TB", "SP4"),
    ("cs", "one PASS left ignored", "return bool(n and lps and not reste)", "return bool(n and lps)", "SP1"),
    ("cs", "said without an LPS", "return bool(n and lps and not reste)", "return bool(n and not reste)", "SP1"),
    ("cs", "said without any PASS published", "return bool(n and lps and not reste)", "return bool(lps and not reste)", "SP1"),
    ("cs", "every campaign's PASS counted", "WHERE session = ? AND list_contains(?, fili))", "WHERE session <= ? AND list_contains(?, fili))", "SP1"),
    ("cs", "an apprenticeship LPS counted", " AND NOT coalesce(apprentissage, false)\").fetchone()[0]\n        return bool(n", "\").fetchone()[0]\n        return bool(n", "SP1"),
    ("cs", "the L.AS forgotten", 'SANTE_TYPES = ("pass", "licence l as")', 'SANTE_TYPES = ("pass",)', "SP1"),
    ("js", "the button back for a bac général", 0, None, "SP2"),
    ("js", "the button back for a bac techno", 1, None, "SP2"),
    ("js", "the link lost", ' <a href="#/lps">Voir les Licences Portail Santé</a>.', "", "SP2"),
    ("js", "said on every line of a list", "(vs || []).some((v) => v && v.lps) ? lpsPhrase(lien) : \"\"", "(vs || []).filter((v) => v && v.lps).map(() => lpsPhrase(lien)).join(\"\")", "SP3"),
    ("js", "a link on paper", "lpsListe(d.voeux, false)", "lpsListe(d.voeux)", "SP3"),
    ("js", "the empty card back", "s1 && s2raw && !lps ? stage2Local", "s1 && s2raw ? stage2Local", "SP3"),
    ("js", "Mes vœux silent", 'm.code === "hors_carte" && lpsListe(vx)', "false && lpsListe(vx)", "SP3"),
    ("js", "the retired page silent", "d.carte.lps ? ` ${lpsPhrase()} ${SANTE_SUITE}`", "false ? ` ${lpsPhrase()} ${SANTE_SUITE}`", "SP3"),
    ("js", "its reason and the doubt together", "(d.carte.lps ? PARTIE_TXT : RETIREE_TXT)", "RETIREE_TXT", "SP3"),
    ("js", "the sentence reworded", f'LPS_PHRASE = "{PHRASE}"', f'LPS_PHRASE = "{PHRASE.replace("remplace", "remplacera")}"', "SP6"),
    ("api", "every licence marked", 'if sante and v.get("fili") in LPSP.SANTE_FILI', "if sante", "SP4"),
    ("api", "the bac techno rows unmarked", "return _sante(J.stage1_series(_con().cursor(), serie))", "return J.stage1_series(_con().cursor(), serie)", "SP4"),
]


@check("SP7 mutants")
def sp7(c):
    tests, rate = {n.split()[0]: f for n, f in CHECKS}, []
    for ou, nom, a, b, cible in MUTANTS:
        src = getattr(c, ou)
        if isinstance(a, int):
            cond = "(s1.lps || []).includes(f.type_key) ?"
            parts = src.split(cond)
            m = src if len(parts) != 3 else parts[0] + ("false ?" if a == 0 else cond) + parts[1] + ("false ?" if a == 1 else cond) + parts[2]
        else:
            m = src.replace(a, b) if src.count(a) == 1 else src
        if m == src:
            rate.append(f"{nom} (anchor)")
            continue
        try:
            ok = tests[cible](Ctx(False, **{ou: m}))[0]
        except Exception:  # noqa: BLE001
            ok = False
        if ok:
            rate.append(nom)
    return not rate, f"{len(MUTANTS)} mutants, missed {rate}"


@check("SP8 docs")
def sp8(c):
    nom = "redteam_sante_lps.py"
    bad = [k for k, ok in {"README": nom in (ROOT / "README.md").read_text(encoding="utf-8"), "memory": nom in memoire.texte(),
                           "decision": "PASS et L.AS vers la LPS" in (ROOT.parent / ".claude/decisions.md").read_text(encoding="utf-8"),
                           "duration": '"tests/test_sante_lps.py"' in (ROOT / "tests/durations.json").read_text(encoding="utf-8")}.items() if not ok]
    return not bad, f"missing {bad}"


def run(real=False) -> list[dict]:
    c, out = Ctx(real), []
    for nom, fn in CHECKS:
        try:
            ok, detail = fn(c)
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"crashed: {type(e).__name__}: {e}"
        out.append({"name": nom, "ok": bool(ok), "detail": detail})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    res = run(ap.parse_args(argv).real)
    for r in res:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"] + " : " + r["detail"][:700])
    print(f"{sum(r['ok'] for r in res)}/{len(res)} checks passed")
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
