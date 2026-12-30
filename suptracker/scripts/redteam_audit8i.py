"""Red team of audit 8's ninth pass (owner, 2026-12-17: « Lancer K et W »: lot K quality, lot W speed).

    python scripts/redteam_audit8i.py [--checks AI1,AI6]

  AI1 sécurité solide: one name for the count (« dont N solide(s) »), the legend says a solid sécurité is a « Vœu de sécurité »
      badge with « fiabilité : forte »; « Pourquoi cette zone ? » concludes on the badge's own name (category · fiabilité), never
      « Sécurité incertaine »; a bac techno / pro reads ITS definition (own series row, two campaigns, stability not measured) and
      no stratum measured on the old rule
  AI2 the admits' share: a wide published interval for the student's bac is said (« bacs généraux, campagnes réunies : estimation (fourchette publiée large) », the range itself in « Pourquoi cette zone ? » only (pass 10, Léa M1), never « tous bacs »: Codex), a narrow one keeps the bac's own label; Compléter prints each
      suggestion's own title when it is not the searched filière
  AI3 adults and the kit: the all-candidates share beside the published share outside terminale, the list counts formations, no
      « vœu de sécurité » clause for an adult's apprenticeship offers, « Discipline (mention du diplôme) », a student pointed
      to the university's orientation service or a CIO first, the teachers' page says what leaves the browser (never « tout
      reste dans le navigateur »)
  AI4 print and small words: a countdown is never printed (.rel-jour hidden in print, the date stays), « académie d'Amiens »,
      a space before the share line, the why-zone rate with one decimal, every « i » button named with its « i », « 1 recrutement
      sur 10 est jugé », « BTS », the job tile says what « 23 » counts, the count under its pill at 320 px, the search counts its
      apprenticeship offers apart, the one-page sheet says the zones read the hidden average
  AI5 speed: brotli copies of the front-end files written at deploy and served only when their digest names the file; the
      diploma catalogue (map layer) warmed after the search index; « does this table exist » and the warehouse fingerprint once
      per warehouse file (a table created later still seen, an in-memory database never kept)
  AI6 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
from redteam_audit8g import node  # noqa: E402  (the same Node helper)

CHECKS = []
PKG = ROOT / "suptracker"
STATIC = PKG / "static"
WORKFLOW = ROOT.parent / ".github" / "workflows" / "suptracker-deploiement.yml"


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
        self.api = over.get("api", apitext.API.read_text())
        self.seo = over.get("seo", (PKG / "seo.py").read_text())
        self.tables = over.get("tables", (PKG / "tables.py").read_text())
        self.carte = over.get("carte", (PKG / "carte.py").read_text())
        self.assets = over.get("assets", (ROOT / "scripts" / "assets_br.py").read_text())
        self.workflow = over.get("workflow", WORKFLOW.read_text() if WORKFLOW.exists() else "")

    def module(self, name: str, src: str):
        import importlib
        import types
        if name == "assets_br":
            path = ROOT / "scripts" / "assets_br.py"
            if src == path.read_text():
                return importlib.import_module("assets_br")
        else:
            real = importlib.import_module(f"suptracker.{name}")
            if src == apitext.chemin(PKG / f"{name}.py").read_text():
                return real
        m = types.ModuleType(f"suptracker._mut_{name}")
        m.__package__ = "suptracker"
        m.__file__ = str(ROOT / "scripts" / "assets_br.py") if name == "assets_br" else str(PKG / f"{name}.py")
        sys.modules[m.__name__] = m
        try:
            exec(compile(src, f"<mutant {name}>", "exec"), m.__dict__)  # noqa: S102 - our own source, one edit seeded
        finally:
            sys.modules.pop(m.__name__, None)
        return m


def body(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(", js, re.M)
    return js[m.start(): js.find("\n}\n", m.start()) + 2] if m else ""


# ------------------------------------------------------------------ AI1
@check("AI1 sécurité solide: one count name, the legend, the why-zone conclusion, the techno / pro definition")
def ai1(c: Ctx):
    bad = []
    js = c.js
    if "(dont ${fmt(sure)} solide${sure > 1 ? \"s\" : \"\"})" not in body(js, "upZonesHtml") or "de fiabilité forte" in js:
        bad.append("the one-page count is not « dont N solide(s) »")
    leg = re.search(r'Sécurité solide : un badge « Vœu de sécurité »[^"]*', js)
    if not leg or "fiabilité : forte" not in leg.group(0) or "« fiabilité : moyenne » ou « faible »" not in leg.group(0):
        bad.append("the legend does not define a solid sécurité by its badge and reliability")
    zw = "\n".join(x for x in body(js, "zoneWhyHtml").splitlines() if not x.strip().startswith("//"))   # code, not comments
    if "fiabilité : ${fl}" not in zw or "Sécurité incertaine" in zw:
        bad.append("the why-zone conclusion does not print the badge's own name")
    try:
        out = node(js, ["fmt", "ZONE_RULES", "SMALL_COHORT", "solideDef"], "['bt','bp','bg'].map(solideDef)") if "const ZONE_RULES" in js else None
    except Exception:  # noqa: BLE001
        out = None
    if out is None:
        # ZONE_RULES comes from META at run time: give it the shape the page reads
        out = node("const ZONE_RULES = { securite_access: 70, solide_access: 80, securite_cdf: 0.8 };\n" + js, ["fmt", "ZONE_RULES", "SMALL_COHORT", "solideDef"],
                   "['bt','bp','bg'].map(solideDef)")
    bt, bp, bg = out
    for t, w in ((bt, "technologique"), (bp, "professionnel")):
        if f"Pour un bac {w}" not in t or "% à la précédente" not in t or "est écrit à côté de la zone, quand au moins 50 formations comparables" not in t:
            bad.append(f"the bac {w} definition is not its own: {t[:90]}")
    if "Pour un bac" in bg or "à la précédente" in bg:
        bad.append("the bac général definition changed")
    if "function solideStrates(" in js or "function solideStab(" in js:      # owner, 2026-12-22: withdrawn for every bac
        bad.append("a stability measured on the old rule is printed again")
    if "${esc(solideDef(c.serie))}" not in js:
        bad.append("the guide does not read the student's own definition")
    return not bad, bad or "count, legend, conclusion and the three definitions"


# ------------------------------------------------------------------ AI2
@check("AI2 admits' share: a wide published interval said; Compléter's own title")
def ai2(c: Ctx):
    bad = []
    names = ["fmt", "isNum", "pc1", "mentionShareTxt", "mentionWho", "POS_WIDE", "posWide", "posWhoTxt"]
    out = node(c.js, names, """[posWhoTxt({moyenne: 13, serie: true, lo: 0.4, hi: 0.411, bornes: [0.30, 0.62]}, 'bg'),
        posWhoTxt({moyenne: 13, serie: true, bornes: [0.40, 0.45]}, 'bg'),
        posWhoTxt({moyenne: 13, serie: true, lo: 0.4, hi: 0.4, bornes: [0.20, 0.50]}, 'bt'),
        posWhoTxt({moyenne: null, serie: true, bornes: [0.1, 0.9]}, 'bg')]""")
    wide, narrow, wide_bt, nomoy = out
    # audit 8 tenth pass (Léa M1): the wide interval is SAID; eleventh pass (owner, 2026-12-18): the published bracket is the figure
    # (posMainTxt), its label says « chiffres calculés » (owner, 2026-12-30) and gives the narrow estimate second
    if wide != "bacs généraux, campagnes réunies, chiffres calculés ; avec votre moyenne, estimation 40 % – 41,1 %":
        bad.append(f"wide interval not said, or printed as a second figure: {wide}")
    if "bacs généraux admis" not in narrow or "fourchette large" in narrow:
        bad.append(f"narrow interval relabelled: {narrow}")
    if not wide_bt.startswith("bacs technos, campagnes réunies, chiffres calculés ; avec votre moyenne, estimation"):
        bad.append(f"bac techno wide interval: {wide_bt}")
    if "fourchette large" in nomoy:
        bad.append("no average, yet the wide label")
    if "${posWhoTxt(pos, serie, compact)}" not in body(c.js, "cartePosFigure"):
        bad.append("the figure does not use posWhoTxt")
    if "bornes: r.sp.bounds || null" not in c.js:
        bad.append("the page loses the bac's published bounds")
    if 'class="small cp-titre"' not in c.js or "foldTxt(f.filiere) !== foldTxt(g.filiere" not in c.js:
        bad.append("Compléter does not print a suggestion's own title")
    return not bad, bad or "wide / narrow / techno / no average; Compléter titles"


# ------------------------------------------------------------------ AI3
@check("AI3 adults and the kit: comparable share, counts, clauses, filter label, services, the privacy sentence")
def ai3(c: Ctx):
    bad = []
    js = c.js
    if "taux_proposition_tous" not in body(js, "reoParts") or "de l'ensemble des candidats ont reçu une proposition" not in js:
        bad.append("no all-candidates share beside the published one")
    if "de vos ${fmt(pub.length)} ${fo(pub.length)} dont la part est publiée" not in js:
        bad.append("the reorientation list does not count formations")
    if '${adulte ? "" : ", et ne comptent jamais comme vœu de sécurité' not in js:
        bad.append("an adult's apprenticeship offers still speak of a vœu de sécurité")
    if "Discipline (mention du diplôme) <select id=\"rmen\">" not in js:
        bad.append("« Mention » still names the reorientation filter")
    if "le service d'orientation de votre université ou un CIO" not in js:
        bad.append("a student is not pointed to the university's service or a CIO")
    if "tout reste dans le navigateur" in js or "sont envoyés sans identifiant pour lire les formations" not in js:
        bad.append("the teachers' page does not say what leaves the browser")
    return not bad, bad or "comparable share, counts, clause, label, services, privacy"


# ------------------------------------------------------------------ AI4
@check("AI4 print and small words")
def ai4(c: Ctx):
    bad = []
    js, css = c.js, c.css
    if 'const calJours = (n) => `<span class="rel-jour">' not in js or '<span class="rel-jour"> (${esc(listeJours(iso, today))})</span>' not in js:
        bad.append("a countdown is not marked")
    pm = re.search(r"@media print\s*\{(.*?)\n\}", css, re.S)
    if not pm or not re.search(r"\.rel-jour[^{]*\{\s*display:\s*none", pm.group(1)):
        bad.append("a countdown is printed")
    from importlib import import_module
    seo = c.module("seo", c.seo)
    if seo._acad_de("Amiens") != "d’Amiens" or seo._acad_de("Lyon") != "de Lyon" or "&lt;" not in seo._acad_de("<x>"):
        bad.append("académie preposition or escaping")
    if "l’académie {_acad_de(" not in c.seo:
        bad.append("the public page does not use the preposition")
    if 'return ` <div class="small muted zs-line">' not in js:
        bad.append("the share line runs into the chip")
    if "const T = (v) => zwNum(v, thrT, 1)" not in js:
        bad.append("the why-zone rate is rounded to the unit")
    if 'class="tip" aria-label="' in js.replace('class="tip" aria-label="i : ', ""):
        bad.append("an « i » button's name does not contain « i »")
    if "En 2026 : $1 recrutement sur 10 est jugé" not in js:
        bad.append("« 1 recrutements »")
    if '.replace(/^BTS - BTSA - BTSM\\b/, "BTS")' not in js:
        bad.append("the BTS family label")
    if "Parcoursup possible${n > 1 ? \"s\" : \"\"}, mais pas d'études nécessaires après le bac" not in body(js, "metierDepartTile"):
        bad.append("the job tile's count has no unit")
    if not re.search(r"@media \(max-width: 359px\)\s*\{\s*\.vx-read \.sum-grid > \.sum-tile \{ grid-template-columns: minmax\(0, 1fr\)", css):
        bad.append("the 320 px count still beside its pill")
    if "nNoStat ? ` (${fmt(kept.length - nNoStat)} avec des chiffres d'admission" not in js \
            or js.count("Votre recherche en montre ${fmt(shown)} avec des chiffres d'admission") != 2:
        bad.append("the search counts are not on the same footing")
    if "zones lues avec la moyenne (non affichée)" not in js:
        bad.append("the one-page sheet hides that the zones read the average")
    return not bad, bad or "every print and small-word fix in place"


# ------------------------------------------------------------------ AI5
@check("AI5 speed: brotli copies served only when they match, the index warmed alone, table checks once per warehouse file")
def ai5(c: Ctx):
    bad = []
    try:
        import brotli
    except ImportError:
        brotli = None
    AB = c.module("assets_br", c.assets)
    with tempfile.TemporaryDirectory() as d:
        st = Path(d)
        for n in AB.ASSETS:
            (st / n).write_text(f"/* {n} */ " + "x" * 3000)
        for n in ("index.html", "entree.js"):                                   # the shell's fingerprint reads them
            (st / n).write_text((STATIC / n).read_text())
        if brotli is not None:
            AB.write(st)
            if AB.verifier(st):
                bad.append("fresh copies refused")
            for n in AB.ASSETS:
                if brotli.decompress((st / f"{n}.br").read_bytes()) != AB.allege(n, (st / n).read_bytes()):
                    bad.append(f"{n}: the copy is not the file")
            (st / "app.js").write_text("changed")
            if not AB.verifier(st):
                bad.append("a stale copy passes the check")
            # the server: br only for a matching digest and a browser that accepts it
            from fastapi.testclient import TestClient
            api = c.module("api", c.api)
            old = api.STATIC
            try:
                api.STATIC = st
                api._asset_br.cache_clear()
                cl = TestClient(api.app)
                r = cl.get("/static/app.js", headers={"accept-encoding": "br"})
                if r.headers.get("content-encoding") == "br" or r.content != b"changed":
                    bad.append("a stale copy is served")
                AB.write(st)
                api._asset_br.cache_clear()
                r = cl.get("/static/app.js", headers={"accept-encoding": "br, gzip"})
                if r.headers.get("content-encoding") != "br" or r.content != b"changed" or "Accept-Encoding" not in (r.headers.get("vary") or ""):
                    bad.append("a matching copy is not served in brotli")
                r = cl.get("/static/style.css", headers={"accept-encoding": "gzip"})
                if r.headers.get("content-encoding") == "br" or not r.headers.get("content-type", "").startswith("text/css"):
                    bad.append("brotli sent to a browser that did not ask")
            finally:
                api.STATIC = old
                api._asset_br.cache_clear()
    wf = c.workflow
    i, j = wf.find("python scripts/assets_br.py\n"), wf.find("python scripts/bundle.py --elaguer")
    if i < 0 or j < 0 or i > j or "python scripts/assets_br.py --verifier" not in wf:
        bad.append("the deploy does not write and check the copies before the build")
    warm = re.search(r"def _warm_search_index\(\):.*?threading\.Thread", c.api, re.S)
    # the catalogue is never warmed beside the first page's requests (CI, a11y A4: the home had no h1 after 2.5 s)
    if not warm or "S.get_index" not in warm.group(0) or "DIP._cat(" in warm.group(0):
        bad.append("the warm thread builds the diploma catalogue beside the first page (or no longer warms the index)")
    # tables: once per file, a later table still seen, memory never kept
    import duckdb
    TB = c.module("tables", c.tables)
    TB.forget()
    with tempfile.TemporaryDirectory() as d:
        p = str(Path(d) / "w.duckdb")
        w = duckdb.connect(p)
        w.execute("CREATE SCHEMA core; CREATE TABLE core.a(x INT)")
        if not TB.has(w, "core", "a") or TB.has(w, "core", "b") or TB.has(w, "core", "b"):
            bad.append("has(): wrong on a fresh file (an absent table must stay absent when asked again)")
        w.execute("CREATE TABLE core.b(x INT)")
        if not TB.has(w, "core", "b"):
            bad.append("has(): a table created later is missed")
        calls = []
        fp1 = TB.fingerprint(w, lambda con: calls.append(1) or ("fp", len(calls)))
        fp2 = TB.fingerprint(w, lambda con: calls.append(1) or ("fp", len(calls)))
        if fp1 != fp2 or len(calls) != 1:
            bad.append("fingerprint computed again for the same file")
        w.execute("CHECKPOINT")
        w.close()
        r1 = duckdb.connect(p, read_only=True)
        fa = TB.fingerprint(r1, lambda con: calls.append(1) or ("fp", len(calls)))
        r1.close()
        w = duckdb.connect(p)
        w.execute("CREATE TABLE core.c AS SELECT range AS x FROM range(50000)")
        w.execute("CHECKPOINT")
        w.close()
        r2 = duckdb.connect(p, read_only=True)
        fb = TB.fingerprint(r2, lambda con: calls.append(1) or ("fp", len(calls)))
        r2.close()
        if fa == fb:
            bad.append("a rewritten file keeps the old fingerprint")
    m = duckdb.connect(":memory:")
    if TB.stamp(m) is not None:
        bad.append("an in-memory database is stamped")
    if "return TB.fingerprint(con, _fingerprint_now)" not in c.carte:
        bad.append("carte._fingerprint does not go through the cache")
    for mod in ("rapports", "doublettes", "cereq", "semblables", "vie", "profil_officiel", "licence_master", "onisep",
                "multiples", "reconnaissance", "tension", "apprentissage"):
        src = apitext.chemin(PKG / f"{mod}.py").read_text()
        hm = re.search(r"^def _has\(.*?(?=\n\n\n)", src, re.M | re.S)
        if not hm or "TB.has(" not in hm.group(0) or "information_schema" in hm.group(0):
            bad.append(f"{mod}._has asks the catalogue every time")
    return not bad, bad or "copies, warm thread and table cache"


def mutants(c: Ctx):
    def m(text, a, b):
        assert a in text, a
        return text.replace(a, b, 1)
    js, css = c.js, c.css
    yield "AI1", "count named fiabilité forte", {"js": m(js, "(dont ${fmt(sure)} solide${sure > 1 ? \"s\" : \"\"})", "(dont ${fmt(sure)} de fiabilité forte)")}
    yield "AI1", "legend without reliability", {"js": m(js, "suivi de « fiabilité : forte »", "suivi de « Sécurité »")}
    yield "AI1", "conclusion name lost", {"js": m(js, "const label = `${ZONES[x.zone].label}${fl ? ` · fiabilité : ${fl}` : \"\"}`;", "const label = ZONES[x.zone].label;")}
    yield "AI1", "techno reads the général definition", {"js": m(js, '  if (serie === "bt" || serie === "bp") return `Pour un bac', '  if (false) return `Pour un bac')}
    yield "AI1", "old strata printed", {"js": m(js, "function solideNote(serie) {", "function solideStrates(serie) { return ''; }\nfunction solideNote(serie) {")}
    yield "AI2", "wide never said", {"js": m(js, "pos.bornes[1] - pos.bornes[0] >= POS_WIDE", "pos.bornes[1] - pos.bornes[0] >= 9")}
    yield "AI2", "always wide", {"js": m(js, "const POS_WIDE = 0.15;", "const POS_WIDE = 0;")}
    yield "AI2", "clamped figure called all bacs (Codex)", {"js": m(js, "return `${nom}, campagnes réunies, chiffres calculés", "return `tous bacs, campagnes réunies, chiffres calculés")}
    yield "AI2", "Compléter title gone", {"js": m(js, 'class="small cp-titre"', 'class="small"')}
    yield "AI3", "no comparable share", {"js": m(js, "de l'ensemble des candidats ont reçu une proposition", "des candidats")}
    yield "AI3", "adult clause back", {"js": m(js, '${adulte ? "" : ", et ne comptent jamais comme vœu de sécurité', '${", et ne comptent jamais comme vœu de sécurité')}
    yield "AI3", "filter Mention", {"js": m(js, "Discipline (mention du diplôme) <select id=\"rmen\">", "Mention <select id=\"rmen\">")}
    yield "AI3", "no CIO", {"js": m(js, "le service d'orientation de votre université ou un CIO", "votre université")}
    yield "AI3", "browser claim back", {"js": m(js, "sont envoyés sans identifiant pour lire les formations", "restent aussi, tout reste dans le navigateur")}
    yield "AI4", "countdown printed", {"css": m(css, ".no-print, .rel-jour, .chart-vals,", ".no-print, .chart-vals,")}
    yield "AI4", "countdown unmarked", {"js": m(js, '<span class="rel-jour"> (${esc(listeJours(iso, today))})</span>', ' (${esc(listeJours(iso, today))})')}
    yield "AI4", "de Amiens", {"seo": m(c.seo, 're.match(r"[AEIOUYÀÂÉÈÊÎÔ]", a, re.I)', "False")}
    yield "AI4", "run-together line", {"js": m(js, 'return ` <div class="small muted zs-line">', 'return `<div class="small muted zs-line">')}
    yield "AI4", "unit rounding", {"js": m(js, "const T = (v) => zwNum(v, thrT, 1)", "const T = (v) => zwNum(v, thrT)")}
    yield "AI4", "tip without i", {"js": m(js, 'class="tip" aria-label="i : explication" aria-description="Méthodologie', 'class="tip" aria-label="explication" aria-description="Méthodologie')}
    yield "AI4", "search counts mixed", {"js": m(js, "nNoStat ? ` (", "false ? ` (")}
    yield "AI4", "hidden average unsaid", {"js": m(js, " · zones lues avec la moyenne (non affichée)", "")}
    yield "AI5", "stale copy served", {"api": m(c.api, '        if (STATIC / f"{name}.br.sha256").read_text().strip() != sha:\n            return None\n', "")}
    yield "AI5", "br to anyone", {"api": m(c.api, "hit = _asset_br(name) if PC.accepts_br(request) else None", "hit = _asset_br(name)")}
    yield "AI5", "verifier blind", {"assets": m(c.assets, "        if sha != hashlib.sha256(raw).hexdigest() or brotli.decompress(br) != allege(name, raw):", "        if False:")}
    yield "AI5", "catalogue warmed", {"api": m(c.api, "            S.get_index(_con().cursor())\n", "            S.get_index(_con().cursor()); DIP._cat(_con().cursor())\n")}
    yield "AI5", "absent kept", {"tables": m(c.tables, "    if ok and s is not None:", "    if s is not None:")}
    yield "AI5", "memory stamped", {"tables": m(c.tables, "            return None                                   # an in-memory database: never kept", "            return ((\"memory\", 0, 0),)")}
    yield "AI5", "stamp ignores size", {"tables": m(c.tables, "        out.append((f, st.st_mtime_ns, st.st_size))", "        out.append((f,))")}
    yield "AI5", "deploy skips copies", {"workflow": m(c.workflow, "          python scripts/assets_br.py --verifier\n", "")}


@check("AI6 mutation test: every seeded bug is caught by the check it targets")
def ai6(c: Ctx):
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
