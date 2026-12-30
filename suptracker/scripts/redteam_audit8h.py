"""Red team of audit 8's eighth pass (owner, 2026-12-16: « Lancer J et V »: lot J quality, lot V speed, four decisions).

    python scripts/redteam_audit8h.py [--checks AH1,AH9]

  AH1 words of the profile's figure: the source says where it was read (« fiche Parcoursup <year> » / « rapport du jury <year> »,
      an estimate labelled by estimTag), the official rate standing in for a profile is named « Pas de chiffre publié pour votre
      profil »; the zone pill with a reliability carries the zone's full name and the chip, never « incertaine »; the route table
      names who it counts (« tous les bacs … dont le vôtre ») and the short small-cohort text says « toutes séries »
  AH2 owner decisions 1-3: « pas vos chances » once per list of search cards (the stylesheet hides the repeats, the text stays in
      every card for a screen reader), the zone chip on the same tile as the profile's figure on a phone, « Je me réoriente » in
      « Plus »
  AH3 adults: the IFSI working-adults box shows without a profile (in sight, never folded) and leads to the help page's
      transition block in its own words; a non-numeric formation address is « Page introuvable » before any request
  AH4 the indexable formation page prints the fiche's per-bac rates with their candidates, and a masked report bac points to them
  AH5 search: a school name read as a town (« INSA Rouen ») finds the school by its words, never nothing
  AH6 speed, page: stats.js loads on #/stats only (no tag in the shell, the loader carries the ?v= fingerprint), /api/meta is
      preloaded with app.js's own request mode, the Intl formatters are kept and give the same text, the phone's filter counts
      wait for « Filtrer », Mes vœux's slow answers are kept in the tab only, Plan B starts beside the fiche and is taken once
  AH7 speed, server: Mes vœux reads its list in ONE stage 2 query and gives the same answer as one query per type (real lists);
      « Compléter » reads all it needs once per request (nothing kept across requests)
  AH8 decision 4: the layer's finished answers are stored under the warehouse's own stamp: equal bytes and ETag to the built ones,
      never served under another stamp, built as before without one
  AH9 mutation test: every seeded bug is caught by the check it targets
"""
from __future__ import annotations

import argparse
import gzip
import json
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
from redteam_audit8g import con, node  # noqa: E402  (the same Node and warehouse helpers)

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
        self.html = over.get("html", (STATIC / "index.html").read_text())
        self.voeux = over.get("voeux", (PKG / "voeux.py").read_text())
        self.precomp = over.get("precomp", (PKG / "precomp.py").read_text())
        self.api = over.get("api", apitext.API.read_text())
        self.seo = over.get("seo", (PKG / "seo.py").read_text())
        self.search = over.get("search", (PKG / "search.py").read_text())

    def mod(self, name: str):
        import importlib
        import types
        real = importlib.import_module(f"suptracker.{name}")
        src = getattr(self, name)
        if src == apitext.chemin(PKG / f"{name}.py").read_text():
            return real
        m = types.ModuleType(f"suptracker._mut_{name}")
        m.__package__ = "suptracker"
        sys.modules[m.__name__] = m
        try:
            exec(compile(src, f"<mutant {name}>", "exec"), m.__dict__)  # noqa: S102 - our own source, one edit seeded
        finally:
            sys.modules.pop(m.__name__, None)
        return m


def body(js: str, name: str) -> str:
    m = re.search(rf"^(?:async )?function {re.escape(name)}\(", js, re.M)
    return js[m.start(): js.find("\n}\n", m.start()) + 2] if m else ""


# ------------------------------------------------------------------ AH1
@check("AH1 words: the figure's source, the reliability pill, who the route table and the short badge count")
def ah1(c: Ctx):
    bad = []
    names = ("esc", "isNum", "ESTIM_DEF", "estimTag", "prSrcShort")
    out = node(c.js, names, """[
      prSrcShort({kind: "publie", source: "fiche", annee: 2025}),
      prSrcShort({kind: "publie", source: "rapport", session: 2025}),
      prSrcShort({kind: "publie", source: "rapport_bac", session: 2026, recoupe: false}),
      prSrcShort({kind: "serie", source: "voie"})]""")
    if out[0] != "publié, fiche Parcoursup 2025":
        bad.append(("fiche", out[0]))
    if out[1] != "publié, rapport du jury 2025":
        bad.append(("rapport", out[1]))
    if "pas encore recoupé" not in out[2]:
        bad.append(("recoupe", out[2]))
    if "estim" not in out[3] or "publié" in out[3]:
        bad.append(("estimate", out[3]))
    fa = body(c.js, "ficheAnswers")
    if "const src = `${prSrcShort(pr)}" not in fa or "Pas de chiffre publié pour votre profil : ${off}." not in fa \
            or 'pr.source === "officiel"' not in fa:
        bad.append("ficheAnswers")
    pill = body(c.js, "zonePillHtml")
    if "const name = fiab ? zz.label :" not in pill or "${fiabChip(fiab)}" not in pill:
        bad.append("pill")
    tile = body(c.js, "fillZoneTile")
    if "fiabiliteOf(target)" not in tile or "lecture incertaine" in tile or "fiabilité ${fiab}" not in tile:
        bad.append("zone tile")
    vt = re.search(r"^const VOIE_TOUS = (\{.*\});$", c.js, re.M)
    if not vt or any(f"tous les bacs {w}, dont le vôtre" not in vt.group(1) for w in ("généraux", "technos", "pros")):
        bad.append("VOIE_TOUS")
    if '<span class="estim">${VOIE_TOUS[s]}</span>' not in body(c.js, "doubletteCard") \
            or '<span class="estim">votre bac</span>' in body(c.js, "doubletteCard"):
        bad.append("route table label")
    m = re.search(r"^const SMALL_COHORT_COURT = `(.*)`;", c.js, re.M)
    if not m or "toutes séries" not in m.group(1) or "y sont entrés" not in m.group(1):
        bad.append(("short badge", m and m.group(1)))
    return not bad, f"problems {bad[:4]}"


# ------------------------------------------------------------------ AH2
@check("AH2 owner decisions 1-3: one « pas vos chances » per list, the zone beside the figure on a phone, « Je me réoriente » in « Plus »")
def ah2(c: Ctx):
    bad = []
    if '<span class="cnc-nc">${CARTE_NOT_CHANCE}</span>' not in c.js:
        bad.append("card sentence unwrapped")
    if '.carte-rc:has(.cnc-nc) ~ .carte-rc .cnc-nc { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; border: 0; }' not in c.css:
        bad.append("repeats not hidden")
    # Codex (PR 243): the repeats stay in the accessibility tree: visually hidden, never display:none / visibility:hidden
    if re.search(r"\.cnc-nc[^{]*\{[^}]*(display:\s*none|visibility:\s*hidden)", c.css):
        bad.append("caveat removed for screen readers")
    if re.search(r"^\.cnc-nc\s*\{[^}]*(position:\s*absolute|clip:)", c.css, re.M):
        bad.append("first sentence hidden too")
    if "const ZONE_MINI = '<div class=\"sum-zone-mini small\" id=\"sum-zone-mini\" hidden>" not in c.js \
            or '${narrow() ? ZONE_MINI : `<p class="sum-nc">${CARTE_NOT_CHANCE}</p>`}' not in c.js or 'document.getElementById("sum-zone-mini")' not in body(c.js, "fillZoneTile"):
        bad.append("phone zone chip")
    if '<a href="#/reorientation">Je me réoriente</a>' not in c.html:
        bad.append("Plus entry")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ AH3
@check("AH3 adults: the working-adults box without a profile, the transition line, a bad address answered at once")
def ah3(c: Ctx):
    bad = []
    if '(store.get("profile", null) ? "" : ifsiFpcCard(d.aides))' not in c.js \
            or '(store.get("profile", null) ? ifsiFpcCard(d.aides) : "")' not in c.js:
        bad.append("box without profile")
    if '(reo || !store.get("profile", null)) && ifsiFpcCard(d.aides)' not in body(c.js, "ficheAnswers"):
        bad.append("L'essentiel link")
    m = re.search(r'^const IFSI_PTP = "(.*)";$', c.js, re.M)
    aide = (PKG / "aide.py").read_text()
    if not m or "projet de transition professionnelle" not in m.group(1) or "rémunéré" not in m.group(1) \
            or "Transitions Pro" not in aide or "${esc(IFSI_PTP)}" not in body(c.js, "ifsiFpcCard"):
        bad.append("PTP line")
    if m and (len(m.group(1).split()) > 30 or re.search(r"\b(tu|ton|ta|tes)\b", m.group(1))):
        bad.append("PTP wording")
    if 'if (a === "f") return /^\\d{1,9}$/.test(b || "") ? await viewFormation(b, c) : viewIntrouvable();' not in c.js:
        bad.append("non-numeric address")
    if "après la terminale, la part des candidats comme vous" not in body(c.js, "profileRateTile"):
        bad.append("no-profile tile")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ AH4
@check("AH4 indexable page: the fiche's per-bac rates with their candidates")
def ah4(c: Ctx):
    bad = []
    S = c.mod("seo")
    fh = getattr(S, "fiche_html", lambda r: "")
    html = fh({"fiche_profil": {"bg": {"taux": 94.0, "candidats": 38, "annee": 2025}, "bt": {"taux": 97.0, "candidats": 74, "annee": 2025},
                                "bp": None}})
    if "fiche Parcoursup 2025" not in html or "94" not in html or "38 candidats" not in html or "Bac pro" in html:
        bad.append(("section", html[:200]))
    if "<script" in fh({"fiche_profil": {"bg": {"taux": 50.0, "candidats": 30, "annee": "<script>"}}}):
        bad.append("not escaped")
    if fh({"fiche_profil": None}) != "":
        bad.append("empty section")
    if "{fiche_html(r)}" not in c.seo or 'rec["fiche_profil"] = fiche_profil_of(' not in c.seo:
        bad.append("wiring")
    if "le taux publié sur la fiche Parcoursup est donné plus haut" not in c.seo:
        bad.append("masked bac pointer")
    k = con()
    if k is not None:
        latest = k.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
        cod = None
        has = k.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='core' AND table_name='fiche_profil'").fetchone()[0]
        for (x,) in (k.execute("""SELECT DISTINCT cod_aff_form FROM core.fiche_profil WHERE taux IS NOT NULL ORDER BY 1 LIMIT 200""").fetchall()
                     if has else []):
            if S.fiche_profil_of(k, x, latest):
                cod = (x,)
                break
        if cod:
            from fastapi.testclient import TestClient
            from suptracker import api
            with TestClient(api.app) as cl:
                r = cl.get(f"/formation/{cod[0]}")
            if r.status_code != 200 or "Taux d’accès par bac" not in r.text:
                bad.append(("real page", cod[0], r.status_code))
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ AH5
@check("AH5 search: a school name read as a town finds the school")
def ah5(c: Ctx):
    bad = []
    if "if place and not ranked and places:" not in c.search:
        bad.append("retry rule")
    k = con()
    if k is not None and c.search == (PKG / "search.py").read_text():
        from suptracker import search as S
        for q, word in (("INSA Rouen", "insa"), ("lycée Saint-Louis prépa", "saint")):
            res = S.search(k, q, limit=20) if hasattr(S, "search") else None
            hits = res.get("results", res) if isinstance(res, dict) else res
            if not hits:
                bad.append(("nothing", q))
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ AH6
@check("AH6 speed, page: stats.js on its page, meta preloaded, formatters kept, filter counts deferred, answers kept in the tab, Plan B early")
def ah6(c: Ctx):
    bad = []
    if "/static/stats.js" in c.html or '<script src="/static/app.js"></script>' not in c.html:
        bad.append("stats tag in the shell")
    lo = body(c.js, "loadStatsJs")
    if "/static/stats.js${v ? `?v=${v}` : \"\"}" not in lo or "statsJsP = null" not in lo \
            or 'if (a === "stats") { const seq = routeSeq; await loadStatsJs(); if (seq !== routeSeq) return; return await viewStats(b); }' not in c.js:
        bad.append("stats loader")
    if '<link rel="preload" href="/api/meta" as="fetch" crossorigin="anonymous">' not in c.html \
            or 'META = await api("/api/meta")' not in c.js or "if (!API_PRIVE.includes(route)) return ctrl ? fetch(path, sig) : fetch(path);" not in c.js:
        bad.append("meta preload")
    try:
        out = node(c.js, ("fmt", "fmt2"), """[
          [0, 1.25, 12345.678, -3.5, "7.04", 1e9, 0.05, 99.95].flatMap((v) => [0, 1, 2].map((d) =>
            fmt(v, d) === Number(v).toLocaleString("fr-FR", { maximumFractionDigits: d }))).every(Boolean),
          fmt(null) === "—" && fmt(undefined) === "—" && fmt(NaN) === "—",
          fmt2(3) === Number(3).toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })]""")
        if not all(out):
            bad.append(("formatters", out))
    except Exception as e:  # noqa: BLE001
        bad.append(("formatters run", str(e)[-200:]))
    if not re.search(r"^const fmt = \(\(nf\) =>", c.js, re.M):
        bad.append("fmt not kept")
    view = c.js[c.js.index("async function viewCarte("): c.js.index("\n// ---- lot 2 (Claude design guidelines)")]
    pan = view[view.index("function panel() {"): view.index("function panel() {") + 900]
    if "if (narrow() && ddFold && !ddFold.open) {" not in pan or "carteUI.panelDue = true;" not in pan \
            or "carteUI.panelDue = false;" not in pan or "if (e.target.open && carteUI.panelDue) panel();" not in view \
            or "const active = foldActive();" not in view:
        bad.append("filter counts")
    kept = body(c.js, "apiKept")
    if "API_KEPT.size > 8" not in kept or "API_KEPT.delete(path)" not in kept or "localStorage" in kept or "lsStore" in kept:
        bad.append("kept answers")
    for p in ("apiKept(`/api/jpo/liste?${", "apiKept(`/api/liste/verifier?${", "apiKept(`/api/voeux/completer?${q}`)"):
        if p not in c.js:
            bad.append(("not kept", p))
    pb = body(c.js, "loadPlanB")
    ask = body(c.js, "planbAsk")
    if 'if (opts.early) { qs.set("cod", cod); planbAsk(`/api/planb?${qs}`, true); return; }' not in pb \
            or "d = await planbAsk(`/api/planb?${qs}`)" not in pb or "planbEarly = null" not in ask \
            or 'loadPlanB(cod, { early: true });' not in body(c.js, "viewFormation"):
        bad.append("Plan B early")
    if pb.count("if (opts.early) return;") != 2:
        bad.append("Plan B early draws a box")
    return not bad, f"problems {bad}"


# ------------------------------------------------------------------ AH7
@check("AH7 speed, server: Mes vœux in one stage 2 query, the same answer as one per type; one reading per Compléter request")
def ah7(c: Ctx):
    bad = []
    if "types=tks)" not in c.voeux or "par_type = _lues(con, plan, listed," not in c.voeux \
            or c.voeux.count("J.stage2(") != 2:              # the list, and the card's one reading (redteam_liste_legere LL2)
        bad.append("wiring")
    k = con()
    if k is None:
        return not bad, f"problems {bad} (no warehouse: wiring only)"
    V = c.mod("voeux")
    from suptracker import journey as J
    latest = k.execute("SELECT max(session) FROM core.formation_year").fetchone()[0]
    codes = [r[0] for r in k.execute("SELECT cod_aff_form FROM core.formation_year WHERE session = ? ORDER BY 1", [latest]).fetchall()]
    rnd = random.Random(8)
    lists = [rnd.sample(codes, n) for n in (4, 10)]
    tk_of = dict(k.execute("""SELECT fy.cod_aff_form, r.spe_type_key FROM core.formation_year fy
        LEFT JOIN core.taxonomy_link t USING (session, cod_aff_form) LEFT JOIN core.taxonomy_rule r USING (rule_id)
        WHERE fy.session = ?""", [latest]).fetchall())
    for L in lists:
        for p in (dict(serie="bg", dkey=J.doublette_key("MATHS", "SES"), mention="ab"), dict(serie="bt", mention="b", voie="STI2D")):
            ev = V.evaluate(k, L, **p)
            by = {}
            for cd in L:
                if cd in tk_of:
                    by.setdefault(tk_of[cd] or J.SANS_TYPE, []).append(cd)
            ref = {}
            for t, cs in by.items():
                for f in J.stage2(k, p.get("dkey"), p["mention"], t, None, serie=p["serie"], only=cs, voie=p.get("voie"))["formations"]:
                    ref[f["cod_aff_form"]] = f
            for v in ev["voeux"]:
                if v["status"] != "ok":
                    if v["cod_aff_form"] in ref:
                        bad.append(("lost", v["cod_aff_form"]))
                    continue
                f = ref.get(v["cod_aff_form"])
                if v.get("hors_carte"):              # owner, 2026-12-22: off the newest map = no zone, its past figure kept
                    if v.get("zone") is not None or f is None or f.get("taux_zone") != v.get("taux_zone"):
                        bad.append(("off the map", v["cod_aff_form"]))
                    continue
                if f is None or (f["zone"], f.get("uncertain"), f.get("taux_zone")) != (v["zone"], v.get("uncertain"), v.get("taux_zone")):
                    bad.append(("row", v["cod_aff_form"]))
    return not bad, f"{len(lists) * 2} lists compared; problems {bad[:4]}"


# ------------------------------------------------------------------ AH8
@check("AH8 decision 4: stored layer answers = built ones, only under the warehouse's own stamp")
def ah8(c: Ctx):
    bad = []
    PC = c.mod("precomp")
    if "st = PC.stored(con, f\"carte_couche_{partie}\")" not in c.api or 'elif "br" in c:' not in c.api \
            or 'if c["json"] is None:' not in c.api:
        bad.append("route wiring")
    import duckdb
    k = duckdb.connect(":memory:")
    k.execute("CREATE SCHEMA core; CREATE SCHEMA meta; CREATE TABLE meta.build (key VARCHAR, value VARCHAR)")
    raw = {"carte_couche_base": json.dumps({"rows": list(range(3000))}).encode(), "carte_couche_details": b'{"rows":[]}'}
    if PC.stored(k, "carte_couche_base") is not None:
        bad.append("served without a stamp")
    st = PC.new_stamp()
    PC.build(k, None, raw)                               # the brotli bodies, once, keyed by digest (as build.py does first)
    PC.build_corps(k, None, st, raw)
    cols = [r[0] for r in k.execute(f"SELECT column_name FROM information_schema.columns WHERE table_name = '{PC.CORPS}'").fetchall()]
    if "br" in cols or "digest" not in cols:
        bad.append(("second brotli copy stored", cols))   # TP7: the Vercel function at its limit with a duplicate
    if PC.stored(k, "carte_couche_base") is not None:
        bad.append("served with no stamp in the warehouse")
    k.execute("INSERT INTO meta.build VALUES ('corps_stamp', ?)", [st])
    PC._CORPS.clear()
    for name, r in raw.items():
        x = PC.stored(k, name)
        import hashlib
        if x is None or gzip.decompress(x["gzip"]) != r or x["etag"] != '"' + hashlib.sha256(r).hexdigest()[:20] + '"':
            bad.append(("bytes", name))
            continue
        try:
            import brotli
            if x["br"] is None or brotli.decompress(x["br"]) != r:
                bad.append(("br", name))                 # served by digest from the build's own brotli table
        except ImportError:
            pass
    k.execute("UPDATE meta.build SET value = 'autre' WHERE key = 'corps_stamp'")
    PC._CORPS.clear()
    if PC.stored(k, "carte_couche_base") is not None:
        bad.append("served under another stamp")
    bsrc = (PKG / "build.py").read_text()
    if "precomp.build_corps(con, rapports.textes_path(db_path), stamp, corps)" not in bsrc \
            or "INSERT INTO meta.build VALUES ('corps_stamp', ?)" not in bsrc:
        bad.append("build wiring")
    return not bad, f"problems {bad}"


def mutants(c: Ctx):
    def m(text, a, b):
        assert a in text, a
        return text.replace(a, b, 1)
    js = c.js
    yield "AH1", "fiche year lost", {"js": m(js, 'return `publié, fiche Parcoursup${pr.annee ? ` ${esc(pr.annee)}` : ""}`;', 'return `publié, rapport du jury`;')}
    yield "AH1", "every source a report", {"js": m(js, '  if (pr.source === "fiche") return', '  if (false) return')}
    yield "AH1", "official named profile", {"js": m(js, "Pas de chiffre publié pour votre profil : ${off}.", "Pour votre profil : ${off}.")}
    yield "AH1", "pill incertaine", {"js": m(js, "const name = fiab ? zz.label :", "const name = fiab ? (uncertain && zz.unc) || zz.label :")}
    yield "AH1", "route table votre bac", {"js": m(js, '<span class="estim">${VOIE_TOUS[s]}</span>', '<span class="estim">votre bac</span>')}
    yield "AH1", "short badge vague", {"js": m(js, "de votre bac (toutes séries) y sont entrés`;", "de votre bac y sont entrés`;")}
    yield "AH2", "sentence once dropped", {"css": m(c.css, '.carte-rc:has(.cnc-nc) ~ .carte-rc .cnc-nc { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; border: 0; }', "")}
    yield "AH2", "every sentence hidden", {"css": c.css + "\n.cnc-nc { position: absolute; clip: rect(0 0 0 0); }\n"}
    yield "AH2", "repeats removed for screen readers", {"css": m(c.css, '.carte-rc:has(.cnc-nc) ~ .carte-rc .cnc-nc { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; border: 0; }', ".carte-rc:has(.cnc-nc) ~ .carte-rc .cnc-nc { display: none; }")}
    yield "AH6", "stats view drawn after navigation", {"js": m(c.js, "await loadStatsJs(); if (seq !== routeSeq) return; return await viewStats(b);", "await loadStatsJs(); return await viewStats(b);")}
    yield "AH2", "phone chip gone", {"js": m(js, '${narrow() ? ZONE_MINI : `<p class="sum-nc">', '${narrow() ? "" : `<p class="sum-nc">')}
    yield "AH2", "Plus entry gone", {"html": m(c.html, '<a href="#/reorientation">Je me réoriente</a>', "")}
    yield "AH3", "box only with profile", {"js": m(js, '(store.get("profile", null) ? "" : ifsiFpcCard(d.aides))', '""')}
    yield "AH3", "PTP line gone", {"js": m(js, '<p class="small">${esc(IFSI_PTP)} <a href="#/info/aide">« Se faire aider »</a>.</p>', "")}
    yield "AH3", "bad address asks", {"js": m(js, '/^\\d{1,9}$/.test(b || "") ? await viewFormation(b, c) : viewIntrouvable();', "await viewFormation(b, c);")}
    yield "AH4", "section dropped", {"seo": m(c.seo, "{fiche_html(r)}", "")}
    yield "AH5", "retry needs a saint", {"search": m(c.search, "if place and not ranked and places:", "if place and not ranked and places and False:")}
    yield "AH6", "stats tag back", {"html": m(c.html, '<script src="/static/app.js"></script>', '<script src="/static/app.js"></script>\n<script src="/static/stats.js"></script>')}
    yield "AH6", "meta not preloaded", {"html": m(c.html, '<link rel="preload" href="/api/meta" as="fetch" crossorigin="anonymous">', "")}
    yield "AH6", "formatter wrong", {"js": m(js, 'new Intl.NumberFormat("fr-FR", { maximumFractionDigits: d })', 'new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 })')}
    yield "AH6", "counts always", {"js": m(js, "    if (narrow() && ddFold && !ddFold.open) {", "    if (false) {")}
    yield "AH6", "kept on disk", {"js": m(js, "    API_KEPT.set(path, p);", "    API_KEPT.set(path, p); lsStore();")}
    yield "AH6", "Plan B late", {"js": m(js, "if (!refresh && /^\\d{1,6}$/.test(String(cod))) loadPlanB(cod, { early: true });", "")}
    yield "AH7", "one query per type", {"voeux": m(c.voeux, "moyenne=moyenne, voie=voie, types=tks)", "moyenne=moyenne, voie=voie)")}
    yield "AH7", "a reading per filière again", {"voeux": m(c.voeux, "par_type = _lues(con, plan, listed,", "par_type = _une_par_une(con, plan, listed,")}
    yield "AH8", "brotli stored twice", {"precomp": m(c.precomp, "n_json BIGINT, gz BLOB, digest VARCHAR)", "n_json BIGINT, gz BLOB, digest VARCHAR, br BLOB)")}
    yield "AH8", "any stamp served", {"precomp": m(c.precomp, 'WHERE stamp = ? AND name = ?", [st, name]', 'WHERE name = ? OR stamp = ?", [name, st]')}
    yield "AH8", "route ignores store", {"api": m(c.api, "st = PC.stored(con, f\"carte_couche_{partie}\")", "st = None")}


@check("AH9 mutation test: every seeded bug is caught by the check it targets")
def ah9(c: Ctx):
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
