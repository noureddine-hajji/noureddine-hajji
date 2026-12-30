#!/usr/bin/env python3
"""Red team: a formation new on the newest Parcoursup map has a page and joins « Mes vœux », with no zone (audit 10, PR 2).

NV1 every new code of the map (plain SQL) is named with its town, and no other code is
NV2 in the list: no zone, no reliability, never counted as a safety nor in any zone; a figure only of a campaign AFTER the ministry's,
    equal to its own published counts; the other rows and their zones do not move
NV3 the routes: a page (never a 404), Plan B an answer, the project, the adult's list, the server page not indexed; an unknown code: 404
NV4 the page: readList says what the server says; the badge gives the reason, never a zone; hostile text escaped; every list draws it
NV5 the words: true of each of them (never « aucun chiffre publié »), 30 words at most, never « fermée », never a chance
NV6 browser (--browser): found by the search, added, read in Mes vœux and on the printed page; 0 JS errors
NV7 mutants, in memory
Usage: python scripts/redteam_nouvelle.py [--real] [--browser] [--db path]"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import socket
import subprocess
import sys
import time
import types
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import duckdb  # noqa: E402

import carte_ref as REF  # noqa: E402
import nodefile  # noqa: E402
from suptracker import nouvelle as NV  # noqa: E402

PY, VX_PY, APP = ROOT / "suptracker" / "nouvelle.py", ROOT / "suptracker" / "voeux.py", ROOT / "suptracker" / "static" / "app.js"
PROFILES = [("bg", "MATHS|PC", "ab", None), ("bt", None, "b", None), ("bp", None, "ab", None)]
ZONE_KEYS = ("zone", "uncertain", "large", "hesite", "fiabilite", "lec", "small_cohort")
FAUX = {"cod_aff_form": "990001", "etablissement": "Université d'Essai (Ville 7e  Arrondissement - 69)", "formation": "Licence Portail Santé - Droit",
        "ville": "Ville 7e", "academie": "Lyon", "lat": 45.7, "lon": 4.8, "statut": "public", "payant": False, "session_offre": 2027, "fiche": None}


def module(path: Path, src: str, name: str):
    m = types.ModuleType(f"suptracker.{name}")
    m.__package__, m.__file__ = "suptracker", str(path)
    exec(compile(src, str(path), "exec"), m.__dict__)  # noqa: S102
    return m


class planted:
    """nouvelle.vue / par_code of the module under test in the place every caller imports it from."""
    def __init__(self, N, faux: bool):
        self.N, self.faux = N, faux

    def __enter__(self):
        import suptracker
        self.orig, self.par = suptracker.nouvelle, self.N.par_code
        if self.faux:
            self.N.par_code = lambda con: {FAUX["cod_aff_form"]: FAUX}
        suptracker.nouvelle = sys.modules["suptracker.nouvelle"] = self.N

    def __exit__(self, *_):
        import suptracker
        self.N.par_code = self.par
        suptracker.nouvelle = sys.modules["suptracker.nouvelle"] = self.orig


def reference(con) -> dict:
    seconds = REF.seconds(con)        # owner, 2026-12-25: a second place of a formation is not listed (redteam_arrivee.py)
    return {r[0]: r[1:] for r in con.execute("""SELECT cod_aff_form, etab_nom, nom_long, commune FROM core.carto_nouvelle WHERE apprentissage IS NOT TRUE
        AND cod_aff_form NOT IN (SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year))""").fetchall() if r[0] not in seconds}


def nv1(con, N, real: bool) -> list:
    if not real:
        v = N.vue(con, "990001")
        return [] if v and v["etablissement"] == "Université d'Essai" and N.vue(con, "1") is None else [("crafted", v)]
    ref, bad = reference(con), []
    seen = {c: N.vue(con, c) for c in ref}
    for c, (etab, nom, ville) in ref.items():
        v = seen[c]
        squash = lambda s: re.sub(r"\s+", " ", s or "").strip()  # noqa: E731
        if not v or not v["etablissement"] or not squash(etab).startswith(v["etablissement"]) or v["formation"] != (nom or v["formation"]) or v["ville"] != (ville or ""):
            bad.append((c, v and v["etablissement"], etab))
        elif re.search(r"- ?\d{2,3} ?\)$|\(\d{2}\)$|\s{2}", v["etablissement"]):
            bad.append((c, "the place left in the name", v["etablissement"]))
        elif v["zone"] is not None or v["status"] != "nouvelle":
            bad.append((c, "read"))
    others = [r[0] for r in con.execute("""(SELECT cod_aff_form FROM core.formation_year WHERE session = (SELECT max(session) FROM core.formation_year) LIMIT 400)
        UNION ALL (SELECT cod_aff_form FROM core.carto_nouvelle WHERE apprentissage LIMIT 400)""").fetchall()] + ["99999998", "", "abc"]
    bad += [(c, "not a new formation") for c in others if N.vue(con, c) is not None]
    return bad if len(ref) > 500 else [("too few new formations", len(ref))]


def sample(con, real: bool) -> tuple[list, list]:
    latest = con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    camp = [r[0] for r in con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year WHERE session = ? ORDER BY 1", [latest]).fetchall()]
    kept = random.Random(5).sample(camp, min(5, len(camp)))
    if not real:
        return ["990001"], kept
    ref = sorted(reference(con))
    par = {b: {r[0] for r in con.execute("SELECT DISTINCT cod_aff_form FROM core.rapport_doublette WHERE session > ? AND bac = ?", [latest, b]).fetchall()} for b in ("bg", "bt", "bp")}
    fi = {r[0] for r in con.execute("SELECT DISTINCT cod_aff_form FROM core.fiche_profil WHERE annee > ?", [latest]).fetchall()}
    pick = [next(c for c in ref if c in par[b]) for b in ("bg", "bt", "bp")] + [next(c for c in ref if c in fi and c not in par["bt"]), next(c for c in ref if c not in fi)]
    return list(dict.fromkeys(pick)), kept


def nv2(con, V, new, kept) -> list:
    bad, latest = [], con.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    for serie, dkey, mention, voie in PROFILES:
        kw = dict(serie=serie, dkey=dkey, mention=mention, voie=voie)
        d, alone = V.evaluate(con, new + kept, **kw), V.evaluate(con, kept, **kw)
        z0 = {v["cod_aff_form"]: v["zone"] for v in alone["voeux"]}
        for v in d["voeux"]:
            c = v["cod_aff_form"]
            if c in kept:
                if v["zone"] != z0[c]:
                    bad.append((serie, c, "zone moved"))
                continue
            if v["status"] != "nouvelle" or any(v.get(k) is not None for k in ZONE_KEYS):
                bad.append((serie, c, v["status"], {k: v.get(k) for k in ZONE_KEYS}))
            if not v.get("etablissement") or not v.get("formation"):
                bad.append((serie, c, "no name"))
            r = v.get("rapport")
            if r and (r["session"] <= latest or abs(r["taux"] - 100 * r["en_position"] / r["confirmes"]) > 0.06):
                bad.append((serie, c, "report", r))
            f = v.get("fiche")
            if f and (f["annee"] <= latest or con.execute("SELECT taux FROM core.fiche_profil WHERE cod_aff_form = ? AND annee = ? AND bac = ?",
                                                          [c, f["annee"], serie]).fetchone()[0] != f["taux"]):
                bad.append((serie, c, "fiche", f))
        L, M = d["lecture"], alone["lecture"]
        if L["zones"].get("nouvelle") != len(new) or L["zones"]["non_situe"] != M["zones"]["non_situe"] or L["securite_sure"] != M["securite_sure"] or L["situes"] != M["situes"]:
            bad.append((serie, "counted", L["zones"]))
        codes, codes0 = ([m["code"] for m in x["messages"]] for x in (L, M))
        if codes != codes0 + ["nouvelle"]:
            bad.append((serie, "messages", codes, codes0))
    return bad


def nv3(db: Path, new, anciennes: set) -> list:
    from fastapi.testclient import TestClient

    from suptracker.api import app
    bad, c = [], TestClient(app)
    q = "mention=ab&spe1=MATHS&spe2=PC"
    for cod in new:
        d = c.get(f"/api/formation/{cod}")
        if d.status_code == 200 and "record" in d.json():       # back on the map after a gap (8 in 2026): the page of its last published campaign
            if cod in anciennes:
                continue
        if d.status_code != 200 or d.json().get("nouvelle", {}).get("cod_aff_form") != cod or "record" in d.json():
            bad.append((cod, "page", d.status_code))
        p = c.get(f"/api/planb/{cod}?{q}")
        if p.status_code != 200 or p.json()["status"] != "non_disponible" or p.json()["target"] is not None:
            bad.append((cod, "Plan B", p.status_code))
        if (j := c.get(f"/api/projet/{cod}")).status_code != 200 or not j.json()["etablissement"]:
            bad.append((cod, "projet"))
        h = c.get(f"/formation/{cod}")
        if h.status_code != 200 or not re.search(r'<meta name="robots" content="index', h.text) or "existe pas" in h.text:
            bad.append((cod, "server page", h.status_code))
    if all(x in anciennes for x in new):
        bad.append("no formation without a past campaign in the sample")
    r = c.get(f"/api/reorientation/voeux?ids={','.join(new)},99999998").json()["voeux"]
    if [v["status"] for v in r] != ["nouvelle"] * len(new) + ["absente"]:
        bad.append(("the adult's list", [v["status"] for v in r]))
    bad += [("unknown code", u) for u in ("/api/formation/99999998", f"/api/planb/99999998?{q}", "/formation/99999998", "/api/projet/99999998") if c.get(u).status_code != 404]
    return bad


def cut(js: str, a: str, b: str) -> str:
    i = js.index(a)
    return js[i:js.index(b, i)]


def nv45(V, js: str) -> list:
    bad, rng = [], random.Random(7)
    lists = [[{"status": (s := rng.choice(["ok", "ok", "nouvelle", "absente"])), "zone": rng.choice(["securite", "cible", "ambitieux", None]) if s == "ok" else None,
               "uncertain": rng.random() < .3, "serie": "bg"} for _ in range(rng.randint(0, 8))] for _ in range(150)]
    prog = f"""const VX_SITUATED = ["securite", "ouvert", "cible", "ambitieux", "hors_profil"], READ_ZONES = VX_SITUATED;
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";"), metaYears = () => [2024, 2025], pct = String, titreHtml = esc, acadDe = esc, narrow = () => false;
const zoneBadge = () => "ZONE", fiabiliteOf = () => null, smallCohortBadge = () => "", horsCarteHtml = () => "HC", STATUT_LABEL = {{}}, paidBadge = () => "", vmNote = () => "";
const campagneCard = (c) => c ? "C26" : "", ficheSuivanteCard = (c) => c ? "F26" : "", quotasCard = () => "", grilleCard = () => "", criteresCard = () => "", jpoCard = () => "", decouvrirCard = () => "", feedbackBox = () => "", reportLink = () => "", avantHtml = () => "AVANT";
const carteFiche = (o) => o.fiche && o.fiche.startsWith("https://") ? o.fiche : null, voeuButton = (c) => `[ADD ${{esc(c)}}]`, bindCriteres = () => {{}}, bindVoeuButton = () => {{}}, $view = {{ innerHTML: "" }};
{cut(js, "function readList(vx)", "function voeuxLocal(")}
{cut(js, "const NOUVELLE_TXT = ", "// owner, 2026-12-22 (step 4 of the plan)")}
{cut(js, "function zoneBadgeOf(", "// owner, 2026-12-16: the zone's reliability")}
{cut(js, "function viewNouvelle(d) {", "async function viewFormation(")}
const D = JSON.parse(require("fs").readFileSync(0, "utf8")), X = '<b onclick="x">', n = {{ cod_aff_form: "5", session: 2025, etablissement: X, formation: X, ville: X, academie: X, fiche_url: "javascript:x" }};
const page = (d) => {{ viewNouvelle(d); return $view.innerHTML; }};
console.log(JSON.stringify({{ lists: D.map(readList), badge: zoneBadgeOf({{ status: "nouvelle", zone: null }}), txt: NOUVELLE_TXT(2025),
  sans: page({{ nouvelle: n }}), avec: page({{ nouvelle: {{ ...n, fiche_url: "https://f" }}, campagne_suivante: {{ session: 2026 }}, avant: {{}} }}), ok: ["ok", "nouvelle", "absente"].map((s) => vxConnue({{ status: s }})) }}));"""
    r = nodefile.run(["node", "-e", prog], input=json.dumps(lists), capture_output=True, text=True)
    if r.returncode:
        return [("node", r.stderr[-300:])]
    o = json.loads(r.stdout)
    for vx, got in zip(lists, o["lists"]):
        want = json.loads(json.dumps(V.read_list(vx)))
        if got["messages"] != want["messages"] or any(got["zones"][k] != want["zones"][k] for k in want["zones"]) or got["securite_sure"] != want["securite_sure"]:
            bad.append(("NV4 readList", got, want))
            break
    b = o["badge"]
    if "ZONE" in b or "Pas de zone" not in b or "ne compte pas comme un vœu de sécurité" not in b:
        bad.append(("NV4 badge", b))
    if any(re.search(r"<b(?!utton\b)", o[k]) or "javascript:" in o[k] or "[ADD 5]" not in o[k] or "ZONE" in o[k] for k in ("sans", "avec")):
        bad.append(("NV4 page", o["sans"][:300]))
    if "ne publie encore aucun chiffre" not in o["sans"] or "chiffres 2026" not in o["avec"] or "C26" not in o["avec"] or "AVANT" not in o["avec"] or "ne publie encore" in o["avec"]:
        bad.append(("NV4 the figures' sentence",))
    if o["ok"] != [True, True, False]:
        bad.append(("NV4 vxConnue", o["ok"]))
    wires = {"Mes vœux": '<td data-label="Zone">${vxConnue(v) ? zoneBadgeOf(v) + filetTag(v, L) :', "printed page": '''<td data-label="Zone">${v.status === "nouvelle" ? `${arriveeBadge(v)}''',
             "shared list": '<td data-label="Zone pour ce profil">${v.status === "nouvelle" ? nouvelleHtml(v) :', "message": '\n  nouvelle: "Votre liste compte au moins une formation sans chiffres du ministère',
             "page": "if (d.nouvelle) return seq === routeSeq ? viewNouvelle(d) : undefined;",
             "search card": '${f.stats === false && f.nouvelle ? `${voeuButton(f.cod_aff_form, false, nom)}<a href="#/f/${esc(f.cod_aff_form)}"'}
    bad += [("NV4 wiring", k) for k, a in wires.items() if a not in js]
    if js.count("+ (z.nouvelle || 0)") != 3:
        bad.append(("NV4 « Autres » misses them",))
    text = " ".join([o["txt"], re.sub(r"<[^>]+>", " . ", b), re.sub(r"<[^>]+>", " . ", o["sans"]), re.search(r'\n  nouvelle: "([^"]+)"', js).group(1) if wires["message"] in js else ""])
    if re.search(r"fermée|chance|aucun chiffre d'admission n'est encore publié|\b(tu|ton|ta|tes)\b", text) or "2025" not in o["txt"] or any(len(s.split()) > 30 for s in re.split(r"(?<=[.!?])\s+", text)):
        bad.append(("NV5 words", text[:300]))
    return bad


BROWSER = r"""const { chromium } = require('playwright'); (async () => {
  const [base, cod, mot] = process.argv.slice(-3), b = await chromium.launch(), p = await (await b.newContext({ viewport: { width: 390, height: 844 } })).newPage(), errs = [], r = {};
  p.on('pageerror', (e) => errs.push(e.message)); p.setDefaultTimeout(40000);
  await p.goto(base + '/#/aide'); await p.waitForSelector('#view h1'); await p.evaluate(() => store.set('profile', { serie: 'bg', spe1: 'MATHS', spe2: 'PC', mention: 'ab' }));
  await p.goto(base + '/#/s/' + encodeURIComponent(mot)); const add = `[data-pick="${cod}"] [data-voeu="${cod}"]`;
  await p.waitForSelector(add); await p.click(add); r.liste = await p.evaluate(() => voeux.get());
  await p.click(`[data-pick="${cod}"] .rc-title`); await p.waitForSelector('#nv-txt'); r.titre = await p.evaluate(() => document.title); r.large = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  for (const [k, h, s] of [['voeux', '#/voeux', '.vx-table'], ['page', '#/une-page', '.up-table']]) { await p.goto(base + '/' + h); await p.waitForSelector(s); r[k] = (await p.innerText(s)).replace(/\s+/g, ' '); }
  r.errs = errs; process.stdout.write(JSON.stringify(r)); await b.close();
})().catch((e) => { console.error(e.message); process.exit(1); });"""


def check(name: str):
    def deco(f):
        f.check_name = name
        return f
    return deco


@check("NV6 browser: search, add, read, print")
def nv6(con, db: Path) -> list:
    """Skipped without --browser and the real warehouse: run() says so; the nightly and the CI's browser jobs fail on a skip."""
    cod, (etab, nom, ville) = next((c, v) for c, v in sorted(reference(con).items()) if (v[1] or "").startswith("Licence Portail Santé - Droit"))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "suptracker.api:app", "--port", str(port)], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           env={**os.environ, "SUPTRACKER_DB": str(db), "SUPTRACKER_ANALYTICS": "off"})
    try:
        for _ in range(240):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=2)
                break
            except OSError:
                time.sleep(0.5)
        r = nodefile.run(["node", "-e", BROWSER, f"http://127.0.0.1:{port}", cod, f"licence portail santé droit {ville.split()[0]}"], capture_output=True, text=True, timeout=300)
    finally:
        srv.terminate()
        srv.wait(timeout=20)
    if r.returncode:
        return [("browser", r.stderr[-300:])]
    o = json.loads(r.stdout)
    ok = o["liste"] == [cod] and "Licence Portail Santé" in o["titre"] and o["large"] <= 0 and "Pas de zone" in o["voeux"] and "pas de zone" in o["page"] and not o["errs"]
    return [] if ok else [o]


PY_M = [("nouvelle", "the place stays in the name", 'return re.sub(r"\\s+", " ", _LIEU.sub("", etab or "")).strip()', 'return etab or ""'),
        ("nouvelle", "a zone given", '"status": "nouvelle", "zone": None,', '"status": "nouvelle", "zone": "securite",'),
        ("nouvelle", "any code is new", "    if not x:\n        return None\n    return {\"arrivee\"", "    x = x or next(iter(par_code(con).values()))\n    return {\"arrivee\""),
        ("voeux", "counted as not placed", 'if v["status"] not in ("ok", "nouvelle"))', 'if v["status"] != "ok")'),
        ("voeux", "not said", 'msgs.append(("info", "nouvelle"))', "pass"),
        ("voeux", "said absent", "        if c in neuves:\n", "        if False:\n")]
JS_M = [("the browser does not count them", 'n.nouvelle = vx.filter((v) => v.status === "nouvelle").length;', "n.nouvelle = 0;"),
        ("the browser says nothing", 'if (n.nouvelle) msgs.push(["info", "nouvelle"]);', ""),
        ("badge of a zone", 'if (f && f.status === "nouvelle") return nouvelleHtml(f);', ""),
        ("name unescaped", "<h1 data-title=\"${esc(`${n.formation} · ${n.etablissement}`)}\">${esc(n.etablissement)}</h1>", "<h1>${n.etablissement}</h1>"),
        ("the old untrue sentence", "`Formation nouvelle : elle n'est pas dans les chiffres ${session} du ministère.", "`Formation nouvelle : aucun chiffre d'admission n'est encore publié pour elle (${session})."),
        ("no figure said while one is printed", "chiffres && an ?", "false ?"),
        ("page not drawn", "if (d.nouvelle) return seq === routeSeq ? viewNouvelle(d) : undefined;", ""),
        ("one « Autres » forgets them", "z.non_situe + (z.hors_carte || 0) + (z.nouvelle || 0), sure", "z.non_situe + (z.hors_carte || 0), sure")]


def run(db: Path, real: bool, browser: bool = False) -> list[dict]:
    con = duckdb.connect(str(db), read_only=True)
    try:
        src = {"nouvelle": PY.read_text(encoding="utf-8"), "voeux": VX_PY.read_text(encoding="utf-8")}
        js, (new, kept) = APP.read_text(encoding="utf-8"), sample(con, real)

        def server(s: dict) -> list:
            N, V = module(PY, s["nouvelle"], "nouvelle"), module(VX_PY, s["voeux"], "voeux_nv")
            with planted(N, not real):
                return nv1(con, N, real) + nv2(con, V, new, kept)
        from suptracker import voeux as V0
        a, b = server(src), nv45(V0, js)
        out = [("NV1-2 named, no zone, never a safety, its own published figure", a), ("NV4-5 the page says what the server says, in true words", b)]
        if real:
            out.append(("NV3 routes", nv3(db, new, {r[0] for r in con.execute("SELECT DISTINCT cod_aff_form FROM core.formation_year").fetchall()})))
        if real and browser:
            out.append((nv6.check_name, nv6(con, db)))
        else:
            skip = {"check": nv6.check_name, "ok": True, "detail": "browser check skipped (--browser with the real warehouse)"}
        missed = []
        for which, lab, x, y in PY_M:
            if src[which].count(x) != 1:
                missed.append(f"{lab}: anchor found {src[which].count(x)} times")
                continue
            try:
                if not server({**src, which: src[which].replace(x, y)}):
                    missed.append(lab)
            except Exception:  # noqa: BLE001  a crash is a catch
                pass
        for lab, x, y in JS_M:
            if js.count(x) != 1:
                missed.append(f"{lab}: anchor found {js.count(x)} times")
            elif not nv45(V0, js.replace(x, y)):
                missed.append(lab)
        n = len(PY_M) + len(JS_M)
        out.append((f"NV7 mutants: {n - len(missed)}/{n} caught", missed))
        return [{"check": k, "ok": not v, "detail": str(v[:3])} for k, v in out] + ([] if real and browser else [skip])
    finally:
        con.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--db", type=Path, default=ROOT / "data" / "suptracker.duckdb")
    a = ap.parse_args()
    res = run(a.db, a.real, a.browser)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "" if r["ok"] else r["detail"][:900])
    sys.exit(any(not r["ok"] for r in res))


if __name__ == "__main__":
    main()
