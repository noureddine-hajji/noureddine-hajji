"""Red team of audit 14, false or outdated texts (29 December 2026).

TF1 the glossary agrees with the official calendar (the main phase) and says what the figures by série can and cannot tell
TF2 a BTS's employment figure says the two years the ministry pools and that it counts the leavers only, never « une seule promotion »
TF3 (--real) Google's page of a new formation prints the 2026 rate its report gives and the fees its fiche prints, escaped; no rate where none is
TF4 the pages « portes ouvertes » and « première » promise only what the site does
TF5 one vœu is « Mon vœu »; the offer's source no longer says « aujourd'hui »; a keyboard sees the title it lands on
TF6 mutants: each seeded bug is caught
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import apitext  # noqa: E402  (sprint 8.3: the server, whole)
import nodefile  # noqa: E402
from redteam_chiffres import top  # noqa: E402

FILES = {"js": "static/app.js", "css": "static/style.css", "seo": "seo.py", "glo": "glossary.py", "obs": "observee.py", "api": "api.py"}
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
CHECKS = []


def check(name):
    return lambda fn: CHECKS.append((name, fn)) or fn


class Ctx:
    def __init__(self, db: str | None = None, src: dict | None = None):
        self.db, self.over = db, src or {}

    def src(self, k):
        return self.over.get(k) or apitext.chemin(ROOT / "suptracker" / FILES[k]).read_text(encoding="utf-8")

    def mod(self, k):
        nom = FILES[k][:-3]
        if k not in self.over:
            return __import__(f"suptracker.{nom}", fromlist=["x"])
        m = types.ModuleType(f"suptracker.{nom}_essai")
        m.__package__, m.__file__ = "suptracker", str(ROOT / "suptracker" / FILES[k])
        exec(compile(self.src(k), FILES[k], "exec"), m.__dict__)  # noqa: S102 (our own file, or a seeded bug of it)
        return m


@check("TF1 the glossary: the main phase is in the calendar's months; the séries told as the figures tell them")
def tf1(c):
    from suptracker import calendrier as CAL
    g, bad = c.mod("glo"), []
    termes = next(v for v in vars(g).values() if isinstance(v, dict) and "phase_principale" in v)
    ev = {e["key"]: e["debut"] for e in CAL.calendar()["evenements"]}
    mois = [MOIS[int(ev[k][5:7]) - 1] for k in ("admission", "fin_principale") if ev.get(k)]
    dits = [m for m in MOIS if re.search(rf"\b{m}\b", termes["phase_principale"][1])]
    if "ensuite" in termes["phase_principale"][1].lower() or not (ev["admission"] < ev["complementaire"] < ev["fin_principale"]):
        bad.append("the complementary phase said to follow the main one, while the calendar opens it during it")
    if len(mois) != 2 or dits != mois:
        bad.append(("main phase", dits, mois))
    s = termes["serie"][1]
    if "Les données ne distinguent" in s or "rapport du jury" not in s or "bac pro" not in s:
        bad.append(("série", s[-160:]))
    if "le site ne peut pas les distinguer" in c.src("js"):
        bad.append("« Où je me situe » says the site cannot tell the séries apart")
    return not bad, bad


@check("TF2 a BTS: the leavers of the two years pooled, never one promotion; the other diplomas unchanged")
def tf2(c):
    js, bad = c.src("js"), []
    consts = "\n".join(re.search(rf"^const {n} = .*?;(?=\n)", js, re.S | re.M).group(0) for n in ("obsApres", "OBS_ARRET", "OBS_PORTEE", "OBS_SRC", "obsSrc"))
    e = {"stable": False, "h": 12, "niveau": "A", "kind": "publie", "valeur": 50, "promo": None, "sortants": "bts", "cumul": "2023-2024"}
    cas = [e, {**e, "plage": [40, 50], "cumul_avant": "2021-2022"}, {**e, "sortants": "but", "cumul": None, "promo": "2025", "une_seule": True, "provisoire": True}]
    prog = ("const esc = (s) => String(s), fmt = (x) => String(x), nbspPct = (s) => s, estimTag = (t) => `[estimation ${t}]`;\n" + consts + "\n"
            + "\n".join(top(js, n) for n in ("obsWhen", "obsOrigin", "obsNote")) + f"\nconsole.log(JSON.stringify({json.dumps(cas)}.map((e) => [obsOrigin(e), obsNote(e)])));")
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return False, r.stderr[-300:]
    (a, na), (b, nb), (d, nd) = json.loads(r.stdout)
    if "sorties de 2023 et 2024 réunies" not in a or "après le BTS" not in na or "promotion" in a + na or "promotion" in b + nb or "(2021 et 2022 réunies, ou 2023 et 2024 réunies)" not in b or "dernières" in b:
        bad.append(("BTS", na, nb))
    if "promotion 2025" not in d or "une seule promotion" not in d or "après le BUT" not in nd:
        bad.append(("BUT", nd))
    if c.db:
        import duckdb
        con = duckdb.connect(c.db, read_only=True)
        obs, an = c.mod("obs"), con.execute("SELECT max(annee) FROM core.inserjeunes_bts").fetchone()[0]
        obs.reset()
        n = 0
        for (cod,) in con.execute("SELECT DISTINCT cod_aff_form FROM core.bts_insertion_link WHERE status = 'ok' ORDER BY 1 LIMIT 400").fetchall():
            o = (obs.for_formation(con, cod, "BTS") or {}).get("emploi")
            if o and o.get("sortants") != "bts":
                bad.append((cod, "the leavers not said", o))
            if o and o.get("plage") and o.get("cumul_avant") != (obs.resultat() or {})["inserjeunes"]["precedent"].replace("cumul ", ""):
                bad.append((cod, "the years compared", o))
            if o and o.get("kind") == "publie":
                n += 1
                if o.get("cumul") != an.replace("cumul ", "") or o.get("une_seule"):
                    bad.append((cod, o))
        if n < 50:
            bad.append(("too few BTS read", n))
    return not bad, bad[:3]


@check("TF3 (--real) a new formation's page for Google: its 2026 rate and its fees, as published, escaped; none invented")
def tf3(c):
    s, bad = c.mod("seo"), []
    n = {"cod_aff_form": "1", "etablissement": "École <b>", "formation": "BTS", "ville": "X", "academie": "Lyon", "session_carte": 2027, "arrivee": "nouvelle", "fiche_url": None}
    vide = s.nouvelle_body(n)
    if "Taux d'accès" in html.unescape(vide) or "Frais" in vide:
        bad.append("a rate or fees where nothing is published")
    plein = html.unescape(s.nouvelle_body({**n, "taux_suivant": {"taux": 41.5, "session": 2026, "peu": 12}}, frais={"titre": "Frais", "lignes": [{"rubrique": "Par année", "texte": "10 <script>x"}]}))
    if "Taux d'accès 2026" not in plein or "41,5 %" not in plein.replace("\u00a0", " ") or "chiffre fragile" not in plein or "&lt;script" not in s.nouvelle_body(n, frais={"titre": "F", "lignes": [{"rubrique": "a", "texte": "<script>"}]}):
        bad.append(("rate, few candidates, escaping", plein[:200]))
    if "SEO.nouvelle_body(n, voisines, est_lps, VIE.frais_de(" not in c.src("api"):
        bad.append("the route gives no fees")
    vus, plat = [0, 0], lambda x: re.sub(r"\s+", " ", x.replace("\u00a0", " ").replace("\u202f", " ")).strip()
    if c.db and not c.over:
        import duckdb
        from fastapi.testclient import TestClient
        from suptracker import api, nouvelle as NV, rapports as RP
        con = duckdb.connect(c.db, read_only=True)
        frais = {x for (x,) in con.execute("SELECT DISTINCT cod_aff_form FROM core.vie_frais WHERE rang > 0").fetchall()}
        tous = sorted(NV.par_code(con), key=lambda k: hashlib.sha256(k.encode()).hexdigest())
        tx = RP.taux_suivants(con, tous)
        cods = tous[:60] + [k for k in tous if (tx.get(k) or {}).get("peu")][:5] + [k for k in tous if k not in frais][:5]      # few candidates; no fees read
        lus = {k: [t for (t,) in con.execute("SELECT texte FROM core.vie_frais WHERE cod_aff_form = ? AND rang > 0", [k]).fetchall()] for k in cods}
        with TestClient(api.app) as cl:
            for k in cods:
                r = cl.get(f"/formation/{k}", follow_redirects=False)
                if r.status_code != 200:
                    bad.append((k, r.status_code))
                    continue
                if api.SEO.formation(con, k):               # a formation with an older record keeps the ordinary page
                    continue
                t = html.unescape(re.sub(r"<[^>]+>", " ", r.text[r.text.index("<article"):r.text.index("</article>")])).replace("\u00a0", " ")
                if ("Taux d'accès" in t) != (k in tx) or k in tx and f"{tx[k]['taux']:.1f}".replace(".", ",").replace(",0", "") not in t:
                    bad.append((k, "rate", tx.get(k)))
                if ("Source : la fiche Parcoursup." in t) != (k in frais):
                    bad.append((k, "fees", k in frais))
                if any(plat(x) not in plat(t) for x in lus[k]):
                    bad.append((k, "not the fees its own fiche prints"))
                if ("chiffre fragile" in t) != bool((tx.get(k) or {}).get("peu")):
                    bad.append((k, "few candidates"))
                vus[0] += k in tx
                vus[1] += k in frais
        if min(vus) < 5:
            bad.append(("too few read", vus))
    return not bad, f"{vus} with a rate, with fees; problems {bad[:3]}"


@check("TF4 the seasonal pages promise only what the app does")
def tf4(c):
    p, js, bad = c.mod("seo").SEASONAL_PAGES, c.src("js"), []
    jpo, pre = (" ".join([p[k]["intro"], p[k]["description"], *p[k]["points"]]) for k in ("portes-ouvertes", "premiere"))
    for mot in ("Conseils", "par académie", "Onisep"):
        if mot in jpo:
            bad.append(("open days", mot))
    for mot in ("attendus", "PASS", "débouchés", "taux de réussite"):
        if mot in pre:
            bad.append(("première", mot))
    if "webinaires" not in jpo or "/api/jpo/liste.ics" not in js or "premiereDoublettes(" not in js:
        bad.append("a promise the app no longer keeps")
    return not bad, bad


@check("TF5 small words: one vœu, the offer's year, the title a keyboard lands on")
def tf5(c):
    js, bad = c.src("js"), []
    prog = "const fmt = String, vxCompte = (v) => v.length;\n" + top(js, "vxTitre") + "\nconsole.log(JSON.stringify([1, 2].map((n) => vxTitre(Array(n).fill({})))));"
    r = nodefile.run(["node", "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode or json.loads(r.stdout) != ["Mon vœu", "Mes 2 vœux"]:
        bad.append((r.stdout, r.stderr[-200:]))
    from suptracker import lps as L
    n = len(L.REGLES)
    if f"en {n} règles</h2>" not in L.regles_html() or L.regles_html().count("<li>") != n or f"en {n} règles" not in js or re.search(r"\b\d règles à connaître", c.src("seo")):
        bad.append("the number of LPS rules")
    if "telle qu'elle est publiée aujourd'hui" in js:
        bad.append("last year's offer said to be today's")
    if "#view h1:focus:not(:focus-visible) { outline: none; }" not in c.src("css") or "#view h1:focus { outline: none" in c.src("css"):
        bad.append("the title's frame hidden from a keyboard")
    return not bad, bad


MUTANTS = [
    ("TF1", "the old months", "glo", "juin et au début de juillet", "mai à mi-juillet"),
    ("TF1", "the site cannot", "js", "ces chiffres nationaux ne peuvent pas les distinguer", "le site ne peut pas les distinguer"),
    ("TF2", "one promotion again", "js", "const promo = e.cumul ?", "const promo = false ?"),
    ("TF2", "the years compared unsaid", "js", "e.cumul_avant ? ` (", "false ? ` ("),
    ("TF1", "the other phase « ensuite »", "glo", "Dès juin aussi, la phase complémentaire propose", "Ensuite, la phase complémentaire propose"),
    ("TF5", "a wrong number of rules", "js", "Licence Portail Santé en 6 règles", "Licence Portail Santé en 5 règles"),
    ("TF2", "the leavers forgotten", "js", 'e.sortants === "bts" ? "le BTS"', 'false ? "le BTS"'),
    ("TF3", "the rate forgotten", "seo", "{esc(nouvelle_text(n))}</p>{taux}", "{esc(nouvelle_text(n))}</p>"),
    ("TF3", "raw fees", "seo", '{esc(x["rubrique"])} : {esc(x["texte"])}', '{esc(x["rubrique"])} : {x["texte"]}'),
    ("TF3", "the route without fees", "api", ", VIE.frais_de(_con().cursor(), cod))", ")"),
    ("TF4", "advice promised", "seo", "Les webinaires et les visites en ligne, à suivre de chez vous.", "Conseils pour la visite, webinaires."),
    ("TF4", "the attendus promised", "seo", "Choisir trois spécialités de première", "Repérer les attendus et trois spécialités de première"),
    ("TF5", "« Mes 1 vœu »", "js", '(n === 1 ? "Mon vœu" :', '(n === 0 ? "Mon vœu" :'),
    ("TF5", "the frame hidden", "css", "#view h1:focus:not(:focus-visible) {", "#view h1:focus {"),
]


@check("TF6 mutants: each seeded bug is caught by the check it targets")
def tf6(c):
    par, manque = {n.split()[0]: f for n, f in CHECKS}, []
    for cible, nom, k, a, z in MUTANTS:
        t = Ctx().src(k)
        if t.count(a) != 1 or par[cible](Ctx(src={k: t.replace(a, z)}))[0]:
            manque.append(f"{nom} ({t.count(a)})")
    return not manque, f"{len(MUTANTS) - len(manque)}/{len(MUTANTS)} caught; missed {manque}"


def run(db: str | None = None, checks: set | None = None) -> list[dict]:
    out = []
    for name, fn in CHECKS:
        if checks and name.split()[0] not in checks:
            continue
        try:
            ok, d = fn(Ctx(db=db))
        except Exception as e:  # noqa: BLE001
            ok, d = False, f"{type(e).__name__}: {e}"
        out.append({"check": name, "ok": bool(ok), "detail": str(d)})
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--db", default=str(ROOT / "data" / "suptracker.duckdb"))
    a = ap.parse_args()
    res = run(a.db if a.real else None)
    for r in res:
        print("PASS" if r["ok"] else "FAIL", r["check"], "\n      ", r["detail"][:900])
    sys.exit(0 if all(r["ok"] for r in res) else 1)
